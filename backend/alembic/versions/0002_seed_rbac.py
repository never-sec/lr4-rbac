"""Первичное заполнение RBAC: права, роли и связи «роль — права».

Данные дублируют константы из app/rbac.py, но миграция намеренно автономна:
её поведение не должно зависеть от последующих правок кода приложения.
"""

import sqlalchemy as sa
from alembic import op

revision = "0002_seed_rbac"
down_revision = "0001_initial"
branch_labels = None
depends_on = None

PERMISSIONS: list[tuple[str, str]] = [
    ("documents:read", "Чтение списка и содержимого документов"),
    ("documents:create", "Создание новых документов"),
    ("documents:update", "Изменение любых документов"),
    ("documents:delete", "Удаление любых документов"),
    ("users:read", "Просмотр списка пользователей и их ролей"),
    ("users:manage", "Назначение и снятие ролей пользователей"),
    ("roles:read", "Просмотр матрицы «роль — права»"),
]

ROLES: list[tuple[str, str]] = [
    ("user", "Обычный пользователь: читает и создаёт документы"),
    ("moderator", "Модератор: дополнительно изменяет и удаляет документы, видит пользователей"),
    ("admin", "Администратор: полный доступ, включая управление ролями"),
]

ROLE_PERMISSIONS: dict[str, list[str]] = {
    "user": ["documents:read", "documents:create", "roles:read"],
    "moderator": [
        "documents:read",
        "documents:create",
        "documents:update",
        "documents:delete",
        "users:read",
        "roles:read",
    ],
    "admin": [
        "documents:read",
        "documents:create",
        "documents:update",
        "documents:delete",
        "users:read",
        "users:manage",
        "roles:read",
    ],
}


def upgrade() -> None:
    connection = op.get_bind()

    for code, description in PERMISSIONS:
        connection.execute(
            sa.text(
                "INSERT INTO permissions (code, description) VALUES (:code, :description) "
                "ON CONFLICT (code) DO NOTHING"
            ),
            {"code": code, "description": description},
        )

    for name, description in ROLES:
        connection.execute(
            sa.text(
                "INSERT INTO roles (name, description) VALUES (:name, :description) "
                "ON CONFLICT (name) DO NOTHING"
            ),
            {"name": name, "description": description},
        )

    for role_name, codes in ROLE_PERMISSIONS.items():
        for code in codes:
            connection.execute(
                sa.text(
                    "INSERT INTO role_permissions (role_id, permission_id) "
                    "SELECT r.id, p.id FROM roles r, permissions p "
                    "WHERE r.name = :role AND p.code = :code "
                    "ON CONFLICT DO NOTHING"
                ),
                {"role": role_name, "code": code},
            )


def downgrade() -> None:
    connection = op.get_bind()
    connection.execute(
        sa.text("DELETE FROM role_permissions WHERE role_id IN (SELECT id FROM roles WHERE name IN :names)").bindparams(
            sa.bindparam("names", expanding=True)
        ),
        {"names": [name for name, _ in ROLES]},
    )
    connection.execute(sa.text("DELETE FROM roles WHERE name IN ('user', 'moderator', 'admin')"))
    connection.execute(
        sa.text("DELETE FROM permissions WHERE code IN :codes").bindparams(
            sa.bindparam("codes", expanding=True)
        ),
        {"codes": [code for code, _ in PERMISSIONS]},
    )
