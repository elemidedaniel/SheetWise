from tests.conftest import register


def test_register_login_and_me(client):
    headers = register(client)
    me = client.get("/api/auth/me", headers=headers)
    assert me.status_code == 200
    assert me.json()["email"] == "ada@example.com"

    login = client.post("/api/auth/login", json={"email": "ADA@example.com", "password": "secret123"})
    assert login.status_code == 200
    assert login.json()["user"]["full_name"] == "Ada Lovelace"


def test_password_is_hashed(client):
    from app.core.database import SessionLocal
    from app.models import User

    register(client)
    with SessionLocal() as db:
        user = db.query(User).one()
        assert user.hashed_password != "secret123"
        assert user.hashed_password.startswith("$2")


def test_duplicate_email_rejected(client):
    register(client)
    r = client.post("/api/auth/register", json={"email": "ada@example.com", "password": "another123", "full_name": "X"})
    assert r.status_code == 409
    assert r.json()["error"]["code"] == "email_taken"


def test_weak_password_and_bad_email(client):
    r = client.post("/api/auth/register", json={"email": "a@example.com", "password": "short", "full_name": "A"})
    assert r.status_code == 422
    assert r.json()["error"]["details"][0]["field"] == "password"
    r = client.post("/api/auth/register", json={"email": "a@example.com", "password": "onlyletters", "full_name": "A"})
    assert r.status_code == 422
    assert "letters and numbers" in r.json()["error"]["message"]
    r = client.post("/api/auth/register", json={"email": "not-an-email", "password": "secret123", "full_name": "A"})
    assert r.status_code == 422


def test_wrong_password(client):
    register(client)
    r = client.post("/api/auth/login", json={"email": "ada@example.com", "password": "wrong-pass1"})
    assert r.status_code == 401
    assert r.json()["error"]["message"] == "Email or password is incorrect."


def test_protected_routes_need_valid_token(client):
    assert client.get("/api/datasets").status_code == 401
    r = client.get("/api/datasets", headers={"Authorization": "Bearer not-a-token"})
    assert r.status_code == 401
    assert "expired" in r.json()["error"]["message"]


def test_update_profile_and_change_password(client):
    headers = register(client)
    r = client.patch("/api/auth/me", headers=headers, json={"full_name": "Ada King"})
    assert r.json()["full_name"] == "Ada King"
    r = client.post("/api/auth/change-password", headers=headers, json={"current_password": "nope12345", "new_password": "newpass123"})
    assert r.status_code == 400
    r = client.post("/api/auth/change-password", headers=headers, json={"current_password": "secret123", "new_password": "newpass123"})
    assert r.status_code == 204
    assert client.post("/api/auth/login", json={"email": "ada@example.com", "password": "newpass123"}).status_code == 200


def test_delete_account_removes_data(client, auth, small_dataset):
    assert client.delete("/api/auth/me", headers=auth).status_code == 204
    assert client.post("/api/auth/login", json={"email": "ada@example.com", "password": "secret123"}).status_code == 401
