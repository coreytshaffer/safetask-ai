import hashlib
from io import BytesIO
from types import SimpleNamespace

import pytest
from PIL import Image
from fastapi.testclient import TestClient
from starlette.routing import Mount
from starlette.staticfiles import StaticFiles
import sys
from pathlib import Path

# Ensure src is in the path
sys.path.insert(0, str(Path(__file__).parent.parent / "src"))

from safetask.core import db
from web import app as dashboard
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


AUTH_HEADER = {"Authorization": "mock-jwt-test"}
SAFETASK_PREFIX = "/api/safetask"
EVIDENCE_FIELDS = {"incident_id": "INC-test", "officer": "Test Officer"}
EVIDENCE_BYTES = b"synthetic field note\n"
EVIDENCE_FILE = ("note.txt", EVIDENCE_BYTES, "text/plain")


@pytest.fixture
def isolated_client(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    db.init_db()
    with TestClient(app) as test_client:
        yield test_client


@pytest.mark.parametrize("headers", [{}, {"Authorization": "invalid"}], ids=["missing", "invalid"])
@pytest.mark.parametrize(("method", "path", "request_args"), [
    ("POST", "/incident", {"json": {
        "title": "Test", "description": "Inspection", "reporter": "Staff", "location": "Lab",
    }}),
    ("GET", "/dispatch", {}),
    ("POST", "/dispatch", {"json": {"title": "Inspection", "officer": "Staff"}}),
    ("PATCH", "/dispatch/TSK-test/complete", {}),
    ("GET", "/lostandfound", {}),
    ("POST", "/lostandfound", {"json": {"description": "Notebook", "location_found": "Lab"}}),
    ("GET", "/evidence", {}),
    ("POST", "/evidence/upload", {"data": EVIDENCE_FIELDS, "files": {"file": EVIDENCE_FILE}}),
    ("GET", "/evacuation/roster", {}),
    ("PATCH", "/evacuation/roster/P-test/status", {"json": {"status": "Safe"}}),
])
def test_protected_routes_require_authorization(isolated_client, method, path, request_args, headers):
    response = isolated_client.request(method, SAFETASK_PREFIX + path, headers=headers, **request_args)
    assert response.status_code == 401


def test_dispatch_accepts_authorization_header(isolated_client):
    response = isolated_client.get(SAFETASK_PREFIX + "/dispatch", headers=AUTH_HEADER)
    assert response.status_code == 200
    assert isinstance(response.json()["tasks"], list)


def test_evidence_upload_preserves_file_and_metadata(isolated_client, tmp_path):
    response = isolated_client.post(
        SAFETASK_PREFIX + "/evidence/upload", headers=AUTH_HEADER,
        data=EVIDENCE_FIELDS, files={"file": EVIDENCE_FILE},
    )
    assert response.status_code == 200
    saved_file, = (tmp_path / "data" / "evidence").iterdir()
    assert saved_file.read_bytes() == EVIDENCE_BYTES

    listing = isolated_client.get(SAFETASK_PREFIX + "/evidence", headers=AUTH_HEADER)
    assert listing.status_code == 200
    record, = listing.json()["evidence"]
    assert record["id"] == response.json()["evidence"]["id"]
    assert record["file_hash"] == hashlib.sha256(EVIDENCE_BYTES).hexdigest()
    assert record["filename"] == "note.txt"
    assert record["incident_id"] == EVIDENCE_FIELDS["incident_id"]
    assert record["uploaded_by"] == EVIDENCE_FIELDS["officer"]


@pytest.mark.parametrize("missing", ["incident_id", "officer", "file"])
def test_evidence_upload_identifies_missing_part(isolated_client, missing):
    parts = {name: (None, value) for name, value in EVIDENCE_FIELDS.items()}
    parts["file"] = EVIDENCE_FILE
    del parts[missing]
    response = isolated_client.post(SAFETASK_PREFIX + "/evidence/upload", headers=AUTH_HEADER, files=parts)
    assert response.status_code == 422
    assert ["body", missing] in [error["loc"] for error in response.json()["detail"]]


def test_identify_upload_returns_predictions_and_removes_file(isolated_client, tmp_path, monkeypatch):
    (tmp_path / "data" / "samples").mkdir()
    image = BytesIO()
    Image.new("RGB", (1, 1)).save(image, format="PNG")
    image_bytes = image.getvalue()
    predictions = [{"label": "fixture", "score": 1.0}]
    received_paths = []

    def identify_species(filename):
        path = Path(filename).resolve()
        assert path.read_bytes() == image_bytes
        received_paths.append(path)
        return predictions

    monkeypatch.setattr(dashboard, "vision_analyzer", SimpleNamespace(identify_species=identify_species))
    response = isolated_client.post("/api/identify", files={"file": ("pixel.png", image_bytes, "image/png")})
    assert response.status_code == 200
    assert response.json() == {"predictions": predictions}
    received_path, = received_paths
    assert not received_path.exists()


def test_identify_upload_requires_file(isolated_client):
    response = isolated_client.post("/api/identify")
    assert response.status_code == 422
    assert ["body", "file"] in [error["loc"] for error in response.json()["detail"]]
