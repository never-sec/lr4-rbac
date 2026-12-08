"""Роутер авторизации: регистрация, вход, информация о текущем пользователе."""

import logging

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from ..db import get_db
from ..deps import get_current_user
from ..logging_conf import log_event
from ..models import Role, User
from ..rbac import DEFAULT_ROLE
from ..schemas import LoginRequest, RegisterRequest, RegisterResponse, TokenResponse, UserOut
from ..security import create_access_token, hash_password, verify_password

router = APIRouter(prefix="/api", tags=["auth"])

logger = logging.getLogger("app.auth")


def user_to_out(user: User) -> UserOut:
    return UserOut(
        id=user.id,
        login=user.login,
        created_at=user.created_at,
        roles=user.role_names,
        permissions=user.permission_codes,
    )


@router.post("/register", response_model=RegisterResponse, status_code=status.HTTP_201_CREATED)
def register(payload: RegisterRequest, db: Session = Depends(get_db)) -> RegisterResponse:
    existing = db.scalar(select(User).where(User.login == payload.login))
    if existing is not None:
        log_event(logging.WARNING, "registration_conflict", login=payload.login, reason="login_taken")
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Пользователь с таким логином уже существует",
        )

    default_role = db.scalar(select(Role).where(Role.name == DEFAULT_ROLE))
    if default_role is None:
        log_event(logging.ERROR, "registration_failed", reason="default_role_missing")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Роль по умолчанию не найдена: примените миграции (alembic upgrade head)",
        )

    user = User(login=payload.login, password_hash=hash_password(payload.password))
    user.roles.append(default_role)
    db.add(user)
    try:
        db.commit()
    except IntegrityError:
        # Гонка двух одновременных регистраций одного логина: уникальный индекс в БД.
        db.rollback()
        log_event(logging.WARNING, "registration_conflict", login=payload.login, reason="unique_violation")
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Пользователь с таким логином уже существует",
        ) from None

    db.refresh(user)
    log_event(
        logging.INFO,
        "registration_success",
        login=user.login,
        user_id=user.id,
        roles=",".join(user.role_names),
    )
    return RegisterResponse(message="user создан", user=user_to_out(user))


@router.post("/login", response_model=TokenResponse)
def login(payload: LoginRequest, db: Session = Depends(get_db)) -> TokenResponse:
    login_name = payload.login.strip()
    user = db.scalar(select(User).where(User.login == login_name))

    if user is None or not verify_password(user.password_hash, payload.password):
        # Пароль не логируется и не возвращается в ответе.
        log_event(logging.WARNING, "login_failed", login=login_name, reason="bad_credentials")
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Неверный логин или пароль",
        )

    token, expires_in = create_access_token(user.id)
    log_event(logging.INFO, "login_success", login=user.login, user_id=user.id)
    return TokenResponse(access_token=token, expires_in=expires_in, user=user_to_out(user))


@router.get("/me", response_model=UserOut)
def read_me(current_user: User = Depends(get_current_user)) -> UserOut:
    return user_to_out(current_user)
