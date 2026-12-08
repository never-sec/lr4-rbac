"""Общие фикстуры pytest.

По умолчанию тесты используют SQLite в памяти, чтобы их можно было запустить без
Docker. Если задан TEST_DATABASE_URL (например,
postgresql+psycopg://rbac:rbac@localhost:5432/rbac_test), тесты идут в PostgreSQL.
"""

import os

os.environ.setdefault("SECRET_KEY", "test-secret-key-0123456789abcdef-32bytes")
os.environ.setdefault("APP_ENV", "test")
os.environ.setdefault("ARGON2_TIME_COST", "1")
os.environ.setdefault("ARGON2_MEMORY_COST", "8192")
os.environ.setdefault("ARGON2_PARALLELISM", "1")

from collections.abc import Iterator  # noqa: E402

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402
from sqlalchemy import create_engine, select  # noqa: E402
from sqlalchemy.orm import Session, sessionmaker  # noqa: E402
from sqlalchemy.pool import StaticPool  # noqa: E402

from app.db import Base, get_db  # noqa: E402
from app.main import app  # noqa: E402
from app.models import Permission, Role, User  # noqa: E402
from app.rbac import PERMISSIONS, ROLE_PERMISSIONS, ROLES  # noqa: E402

TEST_DATABASE_URL = os.environ.get("TEST_DATABASE_URL", "")

if TEST_DATABASE_URL:
    engine = create_engine(TEST_DATABASE_URL, future=True)
else:
    engine = create_engine(
        "sqlite+pysqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
        future=True,
    )

TestingSessionLocal = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False, future=True)


def _seed_rbac(db: Session) -> None:
    permissions = {
        code: Permission(code=code, description=description)
        for code, description in PERMISSIONS.items()
    }
    db.add_all(permissions.values())
    db.flush()

    roles = {name: Role(name=name, description=description) for name, description in ROLES.items()}
    for name, role in roles.items():
        role.permissions = [permissions[code] for code in ROLE_PERMISSIONS[name]]
    db.add_all(roles.values())
    db.commit()


@pytest.fixture()
def db() -> Iterator[Session]:
    Base.metadata.drop_all(bind=engine)
    Base.metadata.create_all(bind=engine)
    session = TestingSessionLocal()
    _seed_rbac(session)
    try:
        yield session
    finally:
        session.close()


@pytest.fixture()
def client(db: Session) -> Iterator[TestClient]:
    def override_get_db() -> Iterator[Session]:
        yield db

    app.dependency_overrides[get_db] = override_get_db
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()


def register_user(client: TestClient, login: str, password: str = "Strong#Pass1") -> dict:
    response = client.post("/api/register", json={"login": login, "password": password})
    assert response.status_code == 201, response.text
    return response.json()


def login_headers(client: TestClient, login: str, password: str = "Strong#Pass1") -> dict[str, str]:
    response = client.post("/api/login", json={"login": login, "password": password})
    assert response.status_code == 200, response.text
    return {"Authorization": f"Bearer {response.json()['access_token']}"}


def set_roles(db: Session, login: str, role_names: list[str]) -> None:
    user = db.scalar(select(User).where(User.login == login))
    assert user is not None
    roles = db.scalars(select(Role).where(Role.name.in_(role_names))).all()
    assert len(roles) == len(role_names)
    user.roles = list(roles)
    db.commit()


def create_document(client: TestClient, headers: dict[str, str], title: str = "Тестовый документ") -> dict:
    response = client.post("/api/documents", json={"title": title, "body": "текст"}, headers=headers)
    assert response.status_code == 201, response.text
    return response.json()
