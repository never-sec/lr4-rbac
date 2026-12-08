"""Тесты регистрации: 3 обязательных сценария из методички."""

from sqlalchemy import select

from app.models import User
from tests.conftest import register_user

ARGON2ID_PREFIX = "$argon2id$"


def test_register_success_creates_user_with_hash_and_role(client, db):
    response = client.post(
        "/api/register",
        json={"login": "ivan.petrov", "password": "Strong#Pass1"},
    )

    assert response.status_code == 201, response.text
    payload = response.json()
    assert payload["message"] == "user создан"
    assert payload["user"]["login"] == "ivan.petrov"
    assert payload["user"]["roles"] == ["user"]
    assert "documents:read" in payload["user"]["permissions"]
    assert "password" not in response.text
    assert "Strong#Pass1" not in response.text

    user = db.scalar(select(User).where(User.login == "ivan.petrov"))
    assert user is not None
    assert user.password_hash.startswith(ARGON2ID_PREFIX)
    assert "Strong#Pass1" not in user.password_hash
    assert user.created_at is not None
    assert [role.name for role in user.roles] == ["user"]


def test_register_duplicate_login_returns_409(client, db):
    register_user(client, "dup.user")

    response = client.post(
        "/api/register",
        json={"login": "dup.user", "password": "Another#Pass2"},
    )

    assert response.status_code == 409, response.text
    assert "уже существует" in response.json()["detail"]
    users = db.scalars(select(User).where(User.login == "dup.user")).all()
    assert len(users) == 1


def test_register_weak_password_returns_422(client, db):
    response = client.post(
        "/api/register",
        json={"login": "weak.user", "password": "qwerty"},
    )

    assert response.status_code == 422, response.text
    body = response.json()
    messages = " | ".join(error["msg"] for error in body["detail"])
    assert "Пароль слишком простой" in messages
    assert "минимум 8 символов" in messages
    assert "заглавная буква" in messages
    assert "цифра" in messages
    assert "специальный символ" in messages
    # Значение пароля не возвращается в ответе и не попадает в логи.
    assert "qwerty" not in response.text

    user = db.scalar(select(User).where(User.login == "weak.user"))
    assert user is None
