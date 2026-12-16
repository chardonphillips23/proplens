from tests.conftest import auth_header, register


def test_health_reports_database_ok(client):
    res = client.get("/health")
    assert res.status_code == 200
    assert res.json() == {"status": "ok", "database": "ok"}


def test_register_returns_token_and_me_works(client):
    token = register(client, email="New.User@Example.com")
    res = client.get("/auth/me", headers=auth_header(token))
    assert res.status_code == 200
    assert res.json()["email"] == "new.user@example.com"


def test_register_rejects_duplicate_email_case_insensitive(client):
    register(client, email="dup@example.com")
    res = client.post("/auth/register", json={"email": "DUP@example.com", "password": "another-long-pass"})
    assert res.status_code == 409


def test_register_rejects_short_password(client):
    res = client.post("/auth/register", json={"email": "a@example.com", "password": "short"})
    assert res.status_code == 422


def test_password_is_hashed_not_stored_plain(client, db):
    from app.models import User

    register(client, email="hash@example.com", password="plain-text-secret")
    stored = db.query(User).filter_by(email="hash@example.com").one().password_hash
    assert "plain-text-secret" not in stored
    assert stored.startswith("$argon2id$")


def test_login_success(client):
    register(client, email="login@example.com", password="correct-horse-battery")
    res = client.post("/auth/login", json={"email": "login@example.com", "password": "correct-horse-battery"})
    assert res.status_code == 200
    assert res.json()["token_type"] == "bearer"


def test_login_wrong_password_and_unknown_email_give_same_error(client):
    register(client, email="login@example.com", password="correct-horse-battery")
    wrong_pw = client.post("/auth/login", json={"email": "login@example.com", "password": "nope-nope-nope"})
    unknown = client.post("/auth/login", json={"email": "ghost@example.com", "password": "nope-nope-nope"})
    assert wrong_pw.status_code == unknown.status_code == 401
    assert wrong_pw.json() == unknown.json()


def test_login_is_rate_limited(client):
    body = {"email": "x@example.com", "password": "wrong-password"}
    codes = [client.post("/auth/login", json=body).status_code for _ in range(6)]
    assert codes[:5] == [401] * 5
    assert codes[5] == 429


def test_me_requires_valid_token(client):
    assert client.get("/auth/me").status_code == 401
    assert client.get("/auth/me", headers=auth_header("not-a-real-token")).status_code == 401


def test_demo_login_disabled_by_default(client):
    assert client.post("/auth/demo").status_code == 404


def test_demo_login_when_enabled(client, db, monkeypatch):
    from app.config import get_settings
    from app.seed import ensure_demo_user

    monkeypatch.setattr(get_settings(), "demo_login_enabled", True)
    assert client.post("/auth/demo").status_code == 503  # demo account not created yet

    ensure_demo_user(db)
    db.commit()
    res = client.post("/auth/demo")
    assert res.status_code == 200
    me = client.get("/auth/me", headers=auth_header(res.json()["access_token"]))
    assert me.json()["email"] == "demo@proplens.dev"
