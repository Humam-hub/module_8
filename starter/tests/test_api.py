"""API tests. They run offline: in-memory SQLite, a mock model and a temporary upload folder."""
import time

import pytest
from fastapi.testclient import TestClient

from aiapi.config import Settings
from aiapi.main import create_app
from aiapi.routers.deps import get_provider

READER = {"X-API-Key": "demo-key-123"}  # reader credentials
EDITOR = {"X-API-Key": "demo-key-456"}  # editor credentials
ADMIN = {"X-API-Key": "demo-key-789"}  # admin credentials


def make_settings(tmp_path, **extra) -> Settings:
    """Settings for tests: in-memory database, temp uploads, no waiting."""
    return Settings(database_url="sqlite://", upload_dir=tmp_path / "uploads", report_delay_seconds=0.0,
                    provider_timeout_seconds=0.3, provider_retries=2, **extra)


@pytest.fixture()
def client(tmp_path):
    """A client with a fresh app and database for every test."""
    app = create_app(make_settings(tmp_path))
    with TestClient(app) as c:  # 'with' runs the lifespan (creates tables)
        yield c


class SlowProvider:
    """Pretends to be a model that never answers in time."""

    name = "slow"

    def complete(self, question, passages):
        time.sleep(1)  # longer than the 0.3 second timeout
        return "late"


class BrokenProvider:
    """Pretends to be a model that crashes."""

    name = "broken"

    def complete(self, question, passages):
        raise RuntimeError("secret internal detail")


# ---------- health ----------
def test_health(client):
    r = client.get("/health")
    assert r.status_code == 200 and r.json()["status"] == "ok"


def test_ready(client):
    r = client.get("/ready")
    assert r.status_code == 200 and r.json()["checks"]["database"] is True


def test_request_id_header(client):
    assert len(client.get("/health").headers["X-Request-ID"]) == 8


# ---------- asking ----------
def test_ask_ok(client):
    r = client.post("/v1/questions", json={"text": "How many days of annual leave?"}, headers=READER)
    assert r.status_code == 201
    body = r.json()
    assert body["provider"] == "mock" and body["sources"] and "answer" in body


def test_ask_validation_error(client):
    r = client.post("/v1/questions", json={"text": ""}, headers=READER)
    assert r.status_code == 422
    assert r.json()["error"]["code"] == "VALIDATION_ERROR"


def test_history_is_private(client):
    client.post("/v1/questions", json={"text": "expense policy limit"}, headers=READER)
    mine = client.get("/v1/questions", headers=READER).json()
    other = client.get("/v1/questions", headers=EDITOR).json()
    assert len(mine) == 1 and other == []  # the editor does not see the reader's questions


def test_question_not_found(client):
    r = client.get("/v1/questions/999", headers=READER)
    assert r.status_code == 404 and r.json()["error"]["code"] == "QUESTION_NOT_FOUND"


def test_other_users_question_looks_missing(client):
    qid = client.post("/v1/questions", json={"text": "leave policy"}, headers=READER).json()["id"]
    assert client.get(f"/v1/questions/{qid}", headers=EDITOR).status_code == 404
    assert client.get(f"/v1/questions/{qid}", headers=ADMIN).status_code == 200  # admin sees all


def test_admin_can_delete(client):
    qid = client.post("/v1/questions", json={"text": "leave policy"}, headers=READER).json()["id"]
    assert client.delete(f"/v1/questions/{qid}", headers=READER).status_code == 403
    assert client.delete(f"/v1/questions/{qid}", headers=ADMIN).status_code == 204
    assert client.get(f"/v1/questions/{qid}", headers=ADMIN).status_code == 404


def test_stream(client):
    r = client.post("/v1/ask/stream", json={"text": "leave policy"}, headers=READER)
    assert r.status_code == 200 and "data: [DONE]" in r.text


# ---------- authentication and roles ----------
def test_missing_key_is_401(client):
    r = client.post("/v1/questions", json={"text": "hello"})
    assert r.status_code == 401 and r.json()["error"]["code"] == "NO_CREDENTIALS"


def test_wrong_key_is_401(client):
    r = client.post("/v1/questions", json={"text": "hello"}, headers={"X-API-Key": "nope"})
    assert r.status_code == 401 and r.json()["error"]["code"] == "BAD_API_KEY"


def test_reader_cannot_upload(client):
    r = client.post("/v1/documents", files={"file": ("a.md", b"hello", "text/markdown")}, headers=READER)
    assert r.status_code == 403


def test_jwt_flow(client):
    token = client.post("/v1/auth/token", headers=EDITOR).json()["access_token"]
    r = client.get("/v1/documents", headers={"Authorization": f"Bearer {token}"})
    assert r.status_code == 200


def test_bad_jwt(client):
    r = client.get("/v1/documents", headers={"Authorization": "Bearer not-a-token"})
    assert r.status_code == 401 and r.json()["error"]["code"] == "BAD_TOKEN"


def test_expired_jwt(tmp_path):
    app = create_app(make_settings(tmp_path, jwt_minutes=-1))  # tokens are already expired
    with TestClient(app) as c:
        token = c.post("/v1/auth/token", headers=EDITOR).json()["access_token"]
        r = c.get("/v1/documents", headers={"Authorization": f"Bearer {token}"})
        assert r.status_code == 401 and r.json()["error"]["code"] == "TOKEN_EXPIRED"


# ---------- uploads ----------
def test_upload_ok(client):
    r = client.post("/v1/documents", files={"file": ("../../evil name.md", b"# Parking\nParking is free.", "text/markdown")}, headers=EDITOR)
    assert r.status_code == 201
    assert r.json()["original_name"] == "evil name.md"  # path parts are stripped
    assert len(client.get("/v1/documents", headers=READER).json()) == 1


def test_uploaded_file_is_searchable(client):
    client.post("/v1/documents", files={"file": ("park.md", b"# Parking\nVisitors may park in lot zebra.", "text/markdown")}, headers=EDITOR)
    r = client.post("/v1/questions", json={"text": "where can visitors park zebra"}, headers=READER)
    assert "zebra" in r.json()["answer"]


def test_upload_wrong_type(client):
    r = client.post("/v1/documents", files={"file": ("run.exe", b"MZ", "application/octet-stream")}, headers=EDITOR)
    assert r.status_code == 415 and r.json()["error"]["code"] == "BAD_FILE_TYPE"


def test_upload_too_large(client):
    r = client.post("/v1/documents", files={"file": ("big.txt", b"x" * 200_010, "text/plain")}, headers=EDITOR)
    assert r.status_code == 413 and r.json()["error"]["code"] == "FILE_TOO_LARGE"


def test_upload_empty(client):
    r = client.post("/v1/documents", files={"file": ("empty.txt", b"", "text/plain")}, headers=EDITOR)
    assert r.status_code == 422


def test_body_too_large(tmp_path):
    app = create_app(make_settings(tmp_path, max_body_bytes=100))
    with TestClient(app) as c:
        r = c.post("/v1/questions", content=b"x" * 500, headers={**READER, "Content-Type": "application/json"})
        assert r.status_code == 413 and r.json()["error"]["code"] == "BODY_TOO_LARGE"


# ---------- jobs ----------
def test_report_job_flow(client):
    r = client.post("/v1/reports", json={"topic": "leave policy"}, headers=EDITOR)
    assert r.status_code == 202
    job_id = r.json()["id"]
    job = client.get(f"/v1/jobs/{job_id}", headers=READER).json()  # background task already ran in TestClient
    assert job["status"] == "complete" and job["result"]


def test_idempotency_key(client):
    h = {**EDITOR, "Idempotency-Key": "abc-1"}
    first = client.post("/v1/reports", json={"topic": "leave"}, headers=h).json()
    second = client.post("/v1/reports", json={"topic": "leave"}, headers=h).json()
    assert first["id"] == second["id"]  # same key -> same job


def test_job_not_found(client):
    assert client.get("/v1/jobs/999", headers=READER).status_code == 404


def test_reader_cannot_start_report(client):
    assert client.post("/v1/reports", json={"topic": "x"}, headers=READER).status_code == 403


def test_failed_job_hides_internal_details(client):
    client.app.dependency_overrides[get_provider] = lambda: BrokenProvider()
    job_id = client.post("/v1/reports", json={"topic": "leave"}, headers=EDITOR).json()["id"]
    job = client.get(f"/v1/jobs/{job_id}", headers=READER).json()
    assert job["status"] == "failed" and "secret" not in str(job)


# ---------- provider failures ----------
def test_provider_timeout_is_504(client):
    client.app.dependency_overrides[get_provider] = lambda: SlowProvider()
    r = client.post("/v1/questions", json={"text": "leave policy"}, headers=READER)
    assert r.status_code == 504 and r.json()["error"]["code"] == "PROVIDER_TIMEOUT"


def test_provider_crash_is_502_without_details(client):
    client.app.dependency_overrides[get_provider] = lambda: BrokenProvider()
    r = client.post("/v1/questions", json={"text": "leave policy"}, headers=READER)
    assert r.status_code == 502 and "secret" not in r.text


# ---------- rate limit ----------
def test_rate_limit(tmp_path):
    app = create_app(make_settings(tmp_path, rate_limit_per_minute=3))
    with TestClient(app) as c:
        codes = [c.get("/v1/questions", headers=READER).status_code for _ in range(5)]
        assert codes[:3] == [200, 200, 200] and codes[3] == 429
