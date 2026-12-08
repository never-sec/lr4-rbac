"""Ролевая модель доступа (RBAC).

Источник правды — таблицы role_permissions / user_roles в БД. Константы ниже
используются миграцией (первичное заполнение) и тестами.
"""

from fastapi import Depends, HTTPException, status
from sqlalchemy.orm import Session

from .deps import get_current_user
from .logging_conf import log_event
from .models import User

# --- коды прав ---
DOCUMENTS_READ = "documents:read"
DOCUMENTS_CREATE = "documents:create"
DOCUMENTS_UPDATE = "documents:update"
DOCUMENTS_DELETE = "documents:delete"
USERS_READ = "users:read"
USERS_MANAGE = "users:manage"
ROLES_READ = "roles:read"

PERMISSIONS: dict[str, str] = {
    DOCUMENTS_READ: "Чтение списка и содержимого документов",
    DOCUMENTS_CREATE: "Создание новых документов",
    DOCUMENTS_UPDATE: "Изменение любых документов",
    DOCUMENTS_DELETE: "Удаление любых документов",
    USERS_READ: "Просмотр списка пользователей и их ролей",
    USERS_MANAGE: "Назначение и снятие ролей пользователей",
    ROLES_READ: "Просмотр матрицы «роль — права»",
}

ROLES: dict[str, str] = {
    "user": "Обычный пользователь: читает и создаёт документы",
    "moderator": "Модератор: дополнительно изменяет и удаляет документы, видит пользователей",
    "admin": "Администратор: полный доступ, включая управление ролями",
}

ROLE_PERMISSIONS: dict[str, list[str]] = {
    "user": [DOCUMENTS_READ, DOCUMENTS_CREATE, ROLES_READ],
    "moderator": [
        DOCUMENTS_READ,
        DOCUMENTS_CREATE,
        DOCUMENTS_UPDATE,
        DOCUMENTS_DELETE,
        USERS_READ,
        ROLES_READ,
    ],
    "admin": [
        DOCUMENTS_READ,
        DOCUMENTS_CREATE,
        DOCUMENTS_UPDATE,
        DOCUMENTS_DELETE,
        USERS_READ,
        USERS_MANAGE,
        ROLES_READ,
    ],
}

DEFAULT_ROLE = "user"


def user_has_permission(user: User, permission_code: str) -> bool:
    """Проверка права по ролям пользователя (данные уже загружены из БД)."""
    return any(
        permission.code == permission_code
        for role in user.roles
        for permission in role.permissions
    )


def require_permission(permission_code: str):
    """Фабрика зависимостей FastAPI: пропускает только при наличии права."""

    def dependency(current_user: User = Depends(get_current_user)) -> User:
        if user_has_permission(current_user, permission_code):
            return current_user

        log_event(
            30,  # WARNING
            "access_denied",
            login=current_user.login,
            user_id=current_user.id,
            required=permission_code,
            roles=",".join(current_user.role_names),
        )
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=(
                f"Доступ запрещён: требуется право {permission_code}. "
                f"Роли пользователя: {', '.join(current_user.role_names) or 'нет'}"
            ),
        )

    return dependency


def check_permission(db: Session, user: User, permission_code: str) -> None:  # pragma: no cover
    """Зарезервировано для проверок вне DI (например, из CLI-скриптов)."""
    if not user_has_permission(user, permission_code):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=f"Доступ запрещён: требуется право {permission_code}",
        )
