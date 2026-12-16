"""Settings and email behaviour that only matter on AWS (Stage 4)."""

import importlib

import pytest
from fastapi.testclient import TestClient

from app.config import Settings, get_settings
from app.emailer import Email, SesEmailSender


def test_database_url_built_from_parts_with_encoded_password():
    s = Settings(
        jwt_secret="x" * 32,
        db_host="db.example.internal",
        db_user="proplens",
        db_password="p@ss:w/rd#1",
        db_name="proplens",
    )
    assert s.database_url == (
        "postgresql+psycopg://proplens:p%40ss%3Aw%2Frd%231@db.example.internal:5432/proplens?sslmode=require"
    )


def test_db_host_without_password_fails_at_startup():
    with pytest.raises(ValueError, match="DB_PASSWORD"):
        Settings(jwt_secret="x" * 32, db_host="db.example.internal")


def test_database_url_untouched_without_db_host():
    s = Settings(jwt_secret="x" * 32, database_url="postgresql+psycopg://a:b@h/d")
    assert s.database_url == "postgresql+psycopg://a:b@h/d"


def test_routes_and_docs_move_under_api_prefix(monkeypatch):
    import app.main as main_module

    monkeypatch.setenv("API_PREFIX", "/api")
    get_settings.cache_clear()
    try:
        prefixed = importlib.reload(main_module)
        client = TestClient(prefixed.app)
        assert client.get("/api/health").status_code == 200
        assert client.get("/api/docs").status_code == 200
        assert client.get("/health").status_code == 404
    finally:
        monkeypatch.delenv("API_PREFIX")
        get_settings.cache_clear()
        importlib.reload(main_module)


class FakeSes:
    def __init__(self):
        self.calls = []

    def send_email(self, **kwargs):
        self.calls.append(kwargs)
        return {"MessageId": "fake"}


def test_ses_sender_builds_a_plain_text_message():
    fake = FakeSes()
    sender = SesEmailSender("alerts@proplens.dev", "us-east-1", client=fake)
    sender.send(Email(to="buyer@example.com", subject="2 new homes", body="See PropLens"))
    call = fake.calls[0]
    assert call["FromEmailAddress"] == "alerts@proplens.dev"
    assert call["Destination"] == {"ToAddresses": ["buyer@example.com"]}
    assert call["Content"]["Simple"]["Subject"]["Data"] == "2 new homes"
    assert call["Content"]["Simple"]["Body"]["Text"]["Data"] == "See PropLens"


def test_rate_limit_keys_on_cloudfront_viewer_address(client, monkeypatch):
    """Two viewers behind the same load balancer get separate login budgets."""
    monkeypatch.setenv("CLIENT_IP_HEADER", "cloudfront-viewer-address")
    get_settings.cache_clear()
    try:
        body = {"email": "nobody@example.com", "password": "wrong-password-1"}
        viewer_a = {"CloudFront-Viewer-Address": "203.0.113.9:51000"}
        first = [client.post("/auth/login", json=body, headers=viewer_a).status_code for _ in range(6)]
        other = client.post(
            "/auth/login", json=body, headers={"CloudFront-Viewer-Address": "2001:db8::7:443"}
        ).status_code
    finally:
        monkeypatch.delenv("CLIENT_IP_HEADER")
        get_settings.cache_clear()
    assert first[5] == 429
    assert other == 401
