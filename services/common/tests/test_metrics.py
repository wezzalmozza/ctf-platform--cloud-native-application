from ctf_common.health import add_health_routes
from ctf_common.metrics import add_metrics
from fastapi import FastAPI, HTTPException
from fastapi.testclient import TestClient


def test_requests_are_counted_by_route():
    app = FastAPI()
    add_health_routes(app)
    add_metrics(app)

    @app.get("/teams/{team_id}")
    def team(team_id: int):
        raise HTTPException(429)

    client = TestClient(app)
    for path in ("/teams/1", "/teams/2", "/health/live"):
        client.get(path)
    text = client.get("/metrics").text
    counts = [line for line in text.splitlines() if line.startswith("http_requests_total{")]
    assert counts == ['http_requests_total{handler="/teams/{team_id}",method="GET",status="429"} 2.0']
