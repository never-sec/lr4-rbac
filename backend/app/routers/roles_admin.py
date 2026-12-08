"""Роутеры матрицы ролей и административного управления пользователями."""

import logging

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..db import get_db
from ..logging_conf import log_event
from ..models import Permission, Role, User
from ..rbac import (ROLES_READ, USERS_MANAGE, USERS_READ, require_permission)
from ..schemas import PermissionOut, RoleOut, RolesUpdate, UserOut

roles_router = APIRouter(prefix="/api/roles", tags=["roles"])
admin_router = APIRouter(prefix="/api/admin", tags=["admin"])


def user_to_out(user: User) -> UserOut:
    return UserOut(
        id=user.id,
        login=user.login,
        created_at=user.created_at,
        roles=user.role_names,
        permissions=user.permission_codes,
    )


@roles_router.get("", response_model=list[RoleOut])
def list_roles(
    current_user: User = Depends(require_permission(ROLES_READ)),
    db: Session = Depends(get_db),
) -> list[RoleOut]:
    """Полная матрица «роль — права». Доступна любой аутентифицированной роли."""
    roles = db.scalars(select(Role).order_by(Role.id)).all()
    return [
        RoleOut(name=role.name, description=role.description, permissions=role.permission_codes)
        for role in roles
    ]


@roles_router.get("/permissions", response_model=list[PermissionOut])
def list_permissions(
    current_user: User = Depends(require_permission(ROLES_READ)),
    db: Session = Depends(get_db),
) -> list[PermissionOut]:
    permissions = db.scalars(select(Permission).order_by(Permission.id)).all()
    return [PermissionOut(code=item.code, description=item.description) for item in permissions]


@admin_router.get("/users", response_model=list[UserOut])
def list_users(
    current_user: User = Depends(require_permission(USERS_READ)),
    db: Session = Depends(get_db),
) -> list[UserOut]:
    users = db.scalars(select(User).order_by(User.id)).all()
    log_event(logging.INFO, "users_listed", actor=current_user.login, count=len(users))
    return [user_to_out(user) for user in users]


@admin_router.post("/users/{user_id}/roles", response_model=UserOut)
def set_user_roles(
    user_id: int,
    payload: RolesUpdate,
    current_user: User = Depends(require_permission(USERS_MANAGE)),
    db: Session = Depends(get_db),
) -> UserOut:
    """Замена набора ролей пользователя. Доступна только роли с правом users:manage."""
    user = db.get(User, user_id)
    if user is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Пользователь не найден")

    requested = sorted({name.strip().lower() for name in payload.roles if name.strip()})
    if not requested:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Нужно указать хотя бы одну роль",
        )

    roles = db.scalars(select(Role).where(Role.name.in_(requested))).all()
    missing = sorted(set(requested) - {role.name for role in roles})
    if missing:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=f"Неизвестные роли: {', '.join(missing)}",
        )

    user.roles = list(roles)
    db.commit()
    db.refresh(user)
    log_event(
        logging.INFO,
        "user_roles_changed",
        actor=current_user.login,
        target=user.login,
        roles=",".join(user.role_names),
    )
    return user_to_out(user)
