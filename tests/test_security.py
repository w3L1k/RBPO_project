"""Security acceptance and regression checks against the real persistence layer."""
from datetime import UTC, datetime, timedelta
import os

import jwt
import pytest
from sqlalchemy import select

from app.database import SessionLocal
from app.models import Role, User
from test_app import auth, create_ticket, login


def test_disabled_account_cannot_login(client):
    with SessionLocal() as db:
        user = db.scalar(select(User).where(User.email == "user1@campus.local"))
        user.is_active = False
        db.commit()
    response = client.post("/auth/login", json={"email": "user1@campus.local", "password": "test-password"})
    assert response.status_code == 401
    assert response.json()["detail"] == "Invalid credentials"


@pytest.mark.parametrize("missing", ["exp", "iat"])
def test_signed_token_requires_lifetime_claims(client, missing):
    token = login(client, "user1@campus.local")
    claims = jwt.decode(token, os.environ["JWT_SECRET"], algorithms=["HS256"], issuer="campus-helpdesk")
    del claims[missing]
    token = jwt.encode(claims, os.environ["JWT_SECRET"], algorithm="HS256")
    assert client.get("/users/me", headers=auth(token)).status_code == 401


@pytest.mark.parametrize("kind", ["expired", "signature", "issuer", "role", "malformed"])
def test_invalid_tokens_rejected(client, kind):
    token = login(client, "user1@campus.local")
    claims = jwt.decode(token, os.environ["JWT_SECRET"], algorithms=["HS256"], issuer="campus-helpdesk")
    key = os.environ["JWT_SECRET"]
    if kind == "expired":
        claims["exp"] = datetime.now(UTC) - timedelta(seconds=1)
    elif kind == "signature":
        key = "a-different-key-with-at-least-thirty-two-characters"
    elif kind == "issuer":
        claims["iss"] = "other-service"
    elif kind == "role":
        claims["role"] = "specialist"
    token = "malformed" if kind == "malformed" else jwt.encode(claims, key, algorithm="HS256")
    assert client.get("/tickets", headers=auth(token)).status_code == 401


def test_revocation_checked_after_cryptographic_validation(client):
    """A valid signature/expiry alone does not prove current authorization."""
    token = login(client, "specialist@campus.local")
    assert client.get("/users/me", headers=auth(token)).status_code == 200
    with SessionLocal() as db:
        user = db.scalar(select(User).where(User.email == "specialist@campus.local"))
        user.role = Role.USER
        db.commit()
    # Signature, issuer and expiry remain valid: independent competing hypothesis.
    claims = jwt.decode(token, os.environ["JWT_SECRET"], algorithms=["HS256"], issuer="campus-helpdesk")
    assert claims["role"] == "specialist"
    assert client.get("/users/me", headers=auth(token)).status_code == 401
    with SessionLocal() as db:
        user = db.scalar(select(User).where(User.email == "specialist@campus.local"))
        user.role = Role.SPECIALIST
        user.is_active = False
        db.commit()
    assert client.get("/users/me", headers=auth(token)).status_code == 401


def test_foreign_writes_denied_without_side_effects(client):
    owner = login(client, "user1@campus.local")
    other = login(client, "user2@campus.local")
    ticket = create_ticket(client, owner)
    path = f"/tickets/{ticket['id']}"
    for action in ("messages", "reopen"):
        assert client.post(f"{path}/{action}", headers=auth(other), json={"body": "attack"}).status_code == 404
    assert client.get(path, headers=auth(owner)).json() == ticket
    assert client.get("/tickets", headers=auth(other)).json() == []


def test_notes_absent_from_list_and_detail(client):
    owner = login(client, "user1@campus.local")
    specialist = login(client, "specialist@campus.local")
    ticket = create_ticket(client, owner)
    path = f"/tickets/{ticket['id']}"
    assert client.post(f"{path}/accept", headers=auth(specialist)).status_code == 200
    note = client.post(f"{path}/internal-notes", headers=auth(specialist), json={"body": "INTERNAL-CANARY"})
    assert note.status_code == 201
    for endpoint in (path, "/tickets"):
        response = client.get(endpoint, headers=auth(owner))
        assert response.status_code == 200
        assert "INTERNAL-CANARY" not in response.text
    assert client.get(f"{path}/internal-notes", headers=auth(specialist)).json()[0]["body"] == "INTERNAL-CANARY"
    assert client.post(f"{path}/internal-notes", headers=auth(owner), json={"body": "attack"}).status_code == 403
