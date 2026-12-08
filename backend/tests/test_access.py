"""Тесты ролевой модели доступа: разрешённый и запрещённый доступ (backend)."""

from sqlalchemy import select

from app.models import Document, User
from tests.conftest import create_document, login_headers, register_user, set_roles


def test_user_cannot_delete_document_403(client, db):
    register_user(client, "reader.user")
    headers = login_headers(client, "reader.user")
    document = create_document(client, headers, title="Чужой документ")

    response = client.delete(f"/api/documents/{document['id']}", headers=headers)

    assert response.status_code == 403, response.text
    assert "documents:delete" in response.json()["detail"]
    assert db.get(Document, document["id"]) is not None


def test_moderator_can_delete_document_204(client, db):
    register_user(client, "moder.user")
    set_roles(db, "moder.user", ["moderator"])
    headers = login_headers(client, "moder.user")
    document = create_document(client, headers, title="Документ модератора")

    response = client.delete(f"/api/documents/{document['id']}", headers=headers)

    assert response.status_code == 204, response.text
    assert db.get(Document, document["id"]) is None


def test_user_cannot_list_users_but_moderator_can(client, db):
    register_user(client, "plain.user")
    headers = login_headers(client, "plain.user")

    denied = client.get("/api/admin/users", headers=headers)
    assert denied.status_code == 403, denied.text
    assert "users:read" in denied.json()["detail"]

    set_roles(db, "plain.user", ["moderator"])
    allowed = client.get("/api/admin/users", headers=headers)
    assert allowed.status_code == 200, allowed.text
    logins = {item["login"] for item in allowed.json()}
    assert "plain.user" in logins


def test_only_admin_can_assign_roles(client, db):
    register_user(client, "victim.user")
    register_user(client, "admin.user")
    set_roles(db, "admin.user", ["admin"])
    register_user(client, "moderator2.user")
    set_roles(db, "moderator2.user", ["moderator"])

    moderator_headers = login_headers(client, "moderator2.user")
    users = client.get("/api/admin/users", headers=moderator_headers)
    assert users.status_code == 200, users.text
    ids = {item["login"]: item["id"] for item in users.json()}
    victim_id = ids["victim.user"]

    forbidden = client.post(
        f"/api/admin/users/{victim_id}/roles",
        json={"roles": ["moderator"]},
        headers=moderator_headers,
    )
    assert forbidden.status_code == 403, forbidden.text
    assert "users:manage" in forbidden.json()["detail"]

    admin_headers = login_headers(client, "admin.user")
    allowed = client.post(
        f"/api/admin/users/{victim_id}/roles",
        json={"roles": ["moderator"]},
        headers=admin_headers,
    )
    assert allowed.status_code == 200, allowed.text
    assert allowed.json()["roles"] == ["moderator"]

    victim = db.scalar(select(User).where(User.login == "victim.user"))
    assert victim is not None
    assert [role.name for role in victim.roles] == ["moderator"]


def test_anonymous_request_without_token_gets_401(client):
    response = client.get("/api/documents")
    assert response.status_code == 401
