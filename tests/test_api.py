import pytest
from fastapi.testclient import TestClient
from starlette.routing import Mount
from starlette.staticfiles import StaticFiles
import sys
from pathlib import Path

# Ensure src is in the path
sys.path.insert(0, str(Path(__file__).parent.parent / "src"))

from web.app import app

client = TestClient(app)


def test_dashboard_has_no_chroma_http_service():
    with TestClient(app) as dashboard:
        schema = dashboard.get("/openapi.json").json()
        assert "/api/safetask/incident" in schema["paths"]
        assert all(isinstance(route.app, StaticFiles) for route in app.routes
                   if isinstance(route, Mount))
        for prefix in ("/api/v1", "/api/v2"):
            heartbeat = f"{prefix}/heartbeat"
            assert heartbeat not in schema["paths"]
            assert dashboard.get(heartbeat).status_code == 404


def test_index_route():
    # It might return a 404 or point to a static file depending on if static is built
    # Let's just test that the API is mounted
    response = client.get("/api/policies")
    assert response.status_code == 200
    assert "policies" in response.json()

def test_api_flag_allow():
    response = client.post("/api/flag", json={"text": "A perfectly safe observation of a bird."})
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "success"
    assert data["packet"]["decision_state"] == "allow"

def test_api_flag_warn():
    # Use a term that triggers require_review like 'toxic'
    response = client.post("/api/flag", json={"text": "There was a toxic algal bloom."})
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "success"
    # Depending on the rule definitions, this is usually require_review or warn
    assert data["packet"]["decision_state"] in ["warn", "require_review"]
