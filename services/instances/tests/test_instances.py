import secrets
import time
from types import SimpleNamespace

import pytest
from app import main
from app.manager import InstanceManager, InstanceSettings, get_manager
from ctf_common import flags
from ctf_common.clients import Challenge, Team
from ctf_common.testing import login_as
from fastapi.testclient import TestClient
from kubernetes.client import ApiException

TEAMS = {"alice": Team(id=1, name="Red"), "bob": Team(id=11, name="Blue")}


class FakeKubernetes:
    """Keeps objects in memory and refuses duplicate names, like the real API."""

    def __init__(self):
        self.pods, self.services, self.ingresses = {}, {}, {}
        self.ingress_error = None

    def create_namespaced_pod(self, namespace, pod):
        if pod.metadata.name in self.pods:
            raise ApiException(status=409)
        pod.metadata.uid = secrets.token_hex(4)
        self.pods[pod.metadata.name] = pod
        return pod

    def delete_namespaced_pod(self, name, namespace, **_):
        if name not in self.pods:
            raise ApiException(status=404)
        for store in (self.pods, self.services, self.ingresses):
            store.pop(name, None)

    def list_namespaced_pod(self, namespace, label_selector="", **_):
        wanted = dict(part.split("=") for part in label_selector.split(",") if part)
        items = [p for p in self.pods.values() if wanted.items() <= p.metadata.labels.items()]
        return SimpleNamespace(items=items)

    def create_namespaced_service(self, namespace, service):
        self.services[service.metadata.name] = service

    def create_namespaced_ingress(self, namespace, ingress):
        if self.ingress_error:
            raise self.ingress_error
        self.ingresses[ingress.metadata.name] = ingress


@pytest.fixture
def kube():
    return FakeKubernetes()


@pytest.fixture
def client(kube, monkeypatch):
    monkeypatch.setenv("FLAG_SECRET", secrets.token_hex(32))
    flags.get_flag_settings.cache_clear()
    settings = InstanceSettings(challenge_images={"web-sqli": "ctf/web-sqli:1"})
    manager = InstanceManager(kube, kube, settings)
    main.app.dependency_overrides[get_manager] = lambda: manager
    slugs = {1: "web-sqli", 2: None, 3: "not-allowed"}
    monkeypatch.setattr(main, "fetch_team", lambda user: TEAMS[user.username])
    monkeypatch.setattr(
        main, "fetch_challenge", lambda user, id: Challenge(id=id, slug=slugs[id], points=1)
    )
    login_as(main.app)("alice")
    client = TestClient(main.app)
    client.manager = manager
    yield client
    main.app.dependency_overrides.clear()


def launch(client, challenge_id=1):
    return client.post("/instances", json={"challenge_id": challenge_id})


def test_create_list_delete(client, kube):
    created = launch(client)
    assert created.status_code == 201
    body = created.json()
    assert [i["id"] for i in client.get("/instances").json()] == [body["id"]]
    host = kube.ingresses[body["id"]].spec.rules[0].host
    assert body["url"] == f"http://{host}"
    owner = kube.services[body["id"]].metadata.owner_references[0]
    assert owner.uid == kube.pods[body["id"]].metadata.uid
    assert client.delete(f"/instances/{body['id']}").status_code == 204
    assert client.get("/instances").json() == []


def test_pod_is_locked_down(client, kube):
    launch(client)
    spec = kube.pods["team-1-1"].spec
    container = spec.containers[0]
    assert spec.automount_service_account_token is False
    assert spec.active_deadline_seconds == 1800
    assert spec.security_context.run_as_non_root is True
    assert container.security_context.allow_privilege_escalation is False
    assert container.security_context.read_only_root_filesystem is True
    assert container.security_context.capabilities.drop == ["ALL"]
    assert {"cpu", "memory", "ephemeral-storage"} <= container.resources.limits.keys()
    env = {variable.name: variable.value for variable in container.env}
    assert env == {"FLAG": flags.derive_flag(1, 1), "CHALLENGE": "web-sqli"}


def test_limit_per_team(client):
    assert [launch(client).status_code for _ in range(3)] == [201, 201, 409]
    login_as(main.app)("bob")
    assert launch(client).status_code == 201


def test_teams_are_isolated(client, kube):
    launch(client)
    login_as(main.app)("bob")
    assert client.get("/instances").json() == []
    assert client.delete("/instances/team-1-1").status_code == 404
    assert "team-1-1" in kube.pods


def test_only_listed_images_can_run(client, kube):
    assert launch(client, 2).status_code == 409
    assert launch(client, 3).status_code == 409
    assert kube.pods == {}


def test_quota_error_leaves_nothing_behind(client, kube):
    kube.ingress_error = ApiException(status=403)
    assert launch(client).status_code == 503
    assert kube.pods == {}


def test_expired_instances_are_deleted(client, kube):
    launch(client)
    launch(client)
    kube.pods["team-1-1"].metadata.annotations["ctf/expires-at"] = str(int(time.time()) - 1)
    client.manager.delete_expired()
    assert list(kube.pods) == ["team-1-2"]


def test_login_required(client):
    main.app.dependency_overrides.pop(main.Player.__metadata__[0].dependency, None)
    from ctf_common.auth import current_user

    main.app.dependency_overrides.pop(current_user)
    assert client.get("/instances").status_code == 401
