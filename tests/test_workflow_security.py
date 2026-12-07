from concurrent.futures import ThreadPoolExecutor
from threading import Barrier

import pytest
from sqlalchemy import select

from app.database import SessionLocal
from app.models import AuditEvent, Role, User
from app.security import hash_password
from test_app import auth, create_ticket, login


def test_competing_specialists_only_one_accepts(client):
    owner = login(client, "user1@campus.local")
    specialist = login(client, "specialist@campus.local")
    with SessionLocal() as db:
        db.add(User(email="second@campus.local", role=Role.SPECIALIST, password_hash=hash_password("test-password")))
        db.commit()
    second = login(client, "second@campus.local")
    path = f"/tickets/{create_ticket(client, owner)['id']}"
    barrier = Barrier(2)

    def accept(token):
        barrier.wait(timeout=10)
        return client.post(f"{path}/accept", headers=auth(token))

    with ThreadPoolExecutor(max_workers=2) as pool:
        results = list(pool.map(accept, (specialist, second)))
    assert sorted(r.status_code for r in results) == [200, 409]
    loser = second if results[0].status_code == 200 else specialist
    assert client.post(f"{path}/close", headers=auth(loser), json={"resolution": "attack"}).status_code == 403
    with SessionLocal() as db:
        events = db.scalars(select(AuditEvent).where(AuditEvent.action == "ticket_accepted")).all()
        assert len(events) == 1
        assert events[0].actor_id == next(r for r in results if r.status_code == 200).json()["assignee_id"]


@pytest.mark.parametrize("field,value", [("title", ""), ("title", "x" * 121), ("description", "x" * 4001), ("title", 42)])
def test_invalid_input_does_not_create_records(client, field, value):
    token = login(client, "user1@campus.local")
    payload = {"title": "Valid title", "description": "Valid description", field: value}
    assert client.post("/tickets", headers=auth(token), json=payload).status_code == 422
    assert client.get("/tickets", headers=auth(token)).json() == []


def test_boundary_sql_text_and_audit(client):
    token = login(client, "user1@campus.local")
    specialist = login(client, "specialist@campus.local")
    text = "'; DROP TABLE users; --"
    response = client.post("/tickets", headers=auth(token), json={"title": "x" * 120, "description": text + "x" * (4000-len(text))})
    assert response.status_code == 201
    ticket = response.json()
    assert ticket["description"].startswith(text)
    path = f"/tickets/{ticket['id']}"
    assert client.post(f"{path}/close", headers=auth(specialist), json={"resolution": "Done"}).status_code == 403
    for action, payload in (("accept", None), ("close", {"resolution": "Done"})):
        assert client.post(f"{path}/{action}", headers=auth(specialist), json=payload).status_code == 200
    assert client.post(f"{path}/reopen", headers=auth(token), json={"body": "Again"}).status_code == 200
    with SessionLocal() as db:
        events = db.scalars(select(AuditEvent).where(AuditEvent.ticket_id == ticket["id"]).order_by(AuditEvent.id)).all()
        assert [e.action for e in events] == ["ticket_created", "ticket_accepted", "ticket_closed", "ticket_reopened"]
        assert all(e.actor_id and e.created_at for e in events)
        users = db.scalars(select(User)).all()
        assert len(users) == 3
        assert all(u.password_hash.startswith("$argon2id$") and "test-password" not in u.password_hash for u in users)
