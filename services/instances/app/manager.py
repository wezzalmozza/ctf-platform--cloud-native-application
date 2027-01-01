"""Creates and deletes challenge environments through the Kubernetes API.

Kubernetes is the only storage: labels and annotations on the pod hold
everything. The Service and the Ingress belong to the pod (ownerReferences),
so deleting the pod removes all three.
"""

import logging
import re
import secrets
import time
from collections.abc import Callable
from functools import lru_cache

from kubernetes import client, config
from kubernetes.client import ApiException
from pydantic import BaseModel
from pydantic_settings import BaseSettings

PORT = 8080
MANAGED = "app.kubernetes.io/managed-by=ctf-instances"
logger = logging.getLogger("instances")


class InstanceSettings(BaseSettings):
    namespace: str = "challenges"
    # JSON object: {"web-sqli": "registry/web-sqli:1.0"}. Only these can be launched.
    challenge_images: dict[str, str]
    # Separate from the platform's domain, so vulnerable pages cannot touch its cookies.
    instances_domain: str = "challenges.localhost"
    instances_url: str = "http://{host}"
    ingress_class: str = "traefik"
    max_per_team: int = 2
    ttl_seconds: int = 1800


class Instance(BaseModel):
    id: str
    challenge_id: int
    url: str
    expires_at: int
    ready: bool


class LimitReached(Exception):
    pass


class NoCapacity(Exception):
    pass


class UnknownImage(Exception):
    pass


@lru_cache
def get_settings() -> InstanceSettings:
    return InstanceSettings()


class InstanceManager:
    def __init__(self, core, networking, settings: InstanceSettings) -> None:
        self.core, self.networking, self.settings = core, networking, settings

    def list_for_team(self, team_id: int) -> list[Instance]:
        pods = self.core.list_namespaced_pod(
            self.settings.namespace, label_selector=f"{MANAGED},team={team_id}"
        ).items
        return [self._describe(pod) for pod in pods if pod.metadata.deletion_timestamp is None]

    def create(self, team_id: int, challenge_id: int, slug: str, flag: str) -> Instance:
        image = self.settings.challenge_images.get(slug)
        if image is None:
            raise UnknownImage(slug)
        # A fixed number of names per team: Kubernetes refuses duplicates, so
        # simultaneous requests cannot go over the limit.
        for slot in range(1, self.settings.max_per_team + 1):
            name = f"team-{team_id}-{slot}"
            try:
                pod = self.core.create_namespaced_pod(
                    self.settings.namespace, self._pod(name, team_id, challenge_id, slug, image, flag)
                )
                break
            except ApiException as exc:
                if exc.status == 403:  # ResourceQuota exceeded
                    raise NoCapacity from exc
                if exc.status != 409:
                    raise
        else:
            raise LimitReached

        try:
            self._expose(pod)
        except Exception:
            self._delete_pod(name)
            raise
        logger.info("created %s challenge=%s", name, challenge_id)
        return self._describe(pod)

    def delete(self, team_id: int, instance_id: str) -> bool:
        """Returns False if this team has no such instance."""
        # The name is checked against the team, never used as sent by the user.
        if not re.fullmatch(rf"team-{team_id}-\d{{1,3}}", instance_id):
            return False
        return self._delete_pod(instance_id)

    def delete_expired(self) -> None:
        pods = self.core.list_namespaced_pod(self.settings.namespace, label_selector=MANAGED).items
        for pod in pods:
            if int(pod.metadata.annotations["ctf/expires-at"]) <= time.time():
                self._delete_pod(pod.metadata.name)

    def ping(self) -> None:
        self.core.list_namespaced_pod(self.settings.namespace, limit=1)

    def _delete_pod(self, name: str) -> bool:
        try:
            self.core.delete_namespaced_pod(
                name, self.settings.namespace, grace_period_seconds=1
            )
        except ApiException as exc:
            if exc.status == 404:
                return False
            raise
        logger.info("deleted %s", name)
        return True

    def _describe(self, pod) -> Instance:
        annotations = pod.metadata.annotations
        statuses = (pod.status and pod.status.container_statuses) or []
        return Instance(
            id=pod.metadata.name,
            challenge_id=int(pod.metadata.labels["challenge"]),
            url=self.settings.instances_url.format(host=annotations["ctf/host"]),
            expires_at=int(annotations["ctf/expires-at"]),
            ready=bool(statuses) and all(status.ready for status in statuses),
        )

    def _pod(
        self, name: str, team_id: int, challenge_id: int, slug: str, image: str, flag: str
    ) -> client.V1Pod:
        ttl = self.settings.ttl_seconds
        return client.V1Pod(
            metadata=client.V1ObjectMeta(
                name=name,
                labels={
                    "app.kubernetes.io/managed-by": "ctf-instances",
                    "team": str(team_id),
                    "challenge": str(challenge_id),
                    "instance": name,
                },
                annotations={
                    # Random, so another team cannot guess the address.
                    "ctf/host": f"{secrets.token_hex(8)}.{self.settings.instances_domain}",
                    "ctf/expires-at": str(int(time.time()) + ttl),
                },
            ),
            spec=client.V1PodSpec(
                # Kubernetes stops the pod itself if this service is down at expiry.
                active_deadline_seconds=ttl,
                automount_service_account_token=False,
                enable_service_links=False,
                security_context=client.V1PodSecurityContext(
                    run_as_non_root=True,
                    run_as_user=10001,
                    run_as_group=10001,
                    seccomp_profile=client.V1SeccompProfile(type="RuntimeDefault"),
                ),
                containers=[
                    client.V1Container(
                        name="challenge",
                        image=image,
                        env=[
                            client.V1EnvVar(name="FLAG", value=flag),
                            # Several challenges can share one image: this selects one.
                            client.V1EnvVar(name="CHALLENGE", value=slug),
                        ],
                        ports=[client.V1ContainerPort(container_port=PORT)],
                        readiness_probe=client.V1Probe(
                            http_get=client.V1HTTPGetAction(path="/healthz", port=PORT),
                            period_seconds=2,
                        ),
                        security_context=client.V1SecurityContext(
                            allow_privilege_escalation=False,
                            read_only_root_filesystem=True,
                            capabilities=client.V1Capabilities(drop=["ALL"]),
                        ),
                        resources=client.V1ResourceRequirements(
                            requests={"cpu": "25m", "memory": "64Mi"},
                            limits={
                                "cpu": "250m",
                                "memory": "192Mi",
                                "ephemeral-storage": "32Mi",
                            },
                        ),
                        volume_mounts=[client.V1VolumeMount(name="tmp", mount_path="/tmp")],
                    )
                ],
                volumes=[
                    client.V1Volume(
                        name="tmp",
                        empty_dir=client.V1EmptyDirVolumeSource(size_limit="16Mi"),
                    )
                ],
            ),
        )

    def _expose(self, pod) -> None:
        name = pod.metadata.name
        metadata = client.V1ObjectMeta(
            name=name,
            labels=pod.metadata.labels,
            owner_references=[
                client.V1OwnerReference(
                    api_version="v1", kind="Pod", name=name, uid=pod.metadata.uid
                )
            ],
        )
        backend = client.V1IngressBackend(
            service=client.V1IngressServiceBackend(
                name=name, port=client.V1ServiceBackendPort(number=80)
            )
        )
        service = client.V1Service(
            metadata=metadata,
            spec=client.V1ServiceSpec(
                selector={"instance": name},
                ports=[client.V1ServicePort(port=80, target_port=PORT)],
            ),
        )
        ingress = client.V1Ingress(
            metadata=metadata,
            spec=client.V1IngressSpec(
                ingress_class_name=self.settings.ingress_class,
                rules=[
                    client.V1IngressRule(
                        host=pod.metadata.annotations["ctf/host"],
                        http=client.V1HTTPIngressRuleValue(
                            paths=[
                                client.V1HTTPIngressPath(
                                    path="/", path_type="Prefix", backend=backend
                                )
                            ]
                        ),
                    )
                ],
            ),
        )
        namespace = self.settings.namespace
        self._create_fresh(self.core.create_namespaced_service, namespace, service)
        self._create_fresh(self.networking.create_namespaced_ingress, namespace, ingress)

    @staticmethod
    def _create_fresh(create: Callable, namespace: str, body) -> None:
        """Retries while Kubernetes still cleans up the slot's previous instance."""
        for _ in range(20):
            try:
                create(namespace, body)
                return
            except ApiException as exc:
                if exc.status == 403:
                    raise NoCapacity from exc
                if exc.status != 409:
                    raise
            time.sleep(0.5)
        raise NoCapacity


@lru_cache
def get_manager() -> InstanceManager:
    try:
        config.load_incluster_config()
    except config.ConfigException:
        config.load_kube_config()  # outside the cluster, during development
    return InstanceManager(client.CoreV1Api(), client.NetworkingV1Api(), get_settings())
