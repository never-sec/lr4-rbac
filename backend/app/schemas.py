"""Pydantic-схемы и валидация входных данных."""

import re
from datetime import datetime

from pydantic import BaseModel, ConfigDict, field_validator

LOGIN_PATTERN = re.compile(r"^[A-Za-z0-9._-]{3,32}$")
PASSWORD_MAX_LENGTH = 128
SPECIAL_CHAR_PATTERN = re.compile(r"[^A-Za-z0-9]")
UPPER_PATTERN = re.compile(r"[A-Z]")
LOWER_PATTERN = re.compile(r"[a-z]")
DIGIT_PATTERN = re.compile(r"[0-9]")


class RegisterRequest(BaseModel):
    """Тело POST /api/register."""

    model_config = ConfigDict(extra="forbid")

    login: str
    password: str

    @field_validator("login")
    @classmethod
    def validate_login(cls, value: str) -> str:
        if not isinstance(value, str):
            raise ValueError("Логин должен быть строкой")
        login = value.strip()
        if not 3 <= len(login) <= 32:
            raise ValueError("Логин должен содержать от 3 до 32 символов")
        if not LOGIN_PATTERN.match(login):
            raise ValueError(
                "Логин может содержать только латинские буквы, цифры, точку, "
                "нижнее подчёркивание и дефис"
            )
        return login

    @field_validator("password")
    @classmethod
    def validate_password(cls, value: str) -> str:
        if not isinstance(value, str):
            raise ValueError("Пароль должен быть строкой")
        if len(value) > PASSWORD_MAX_LENGTH:
            raise ValueError(f"Пароль должен быть не длиннее {PASSWORD_MAX_LENGTH} символов")

        problems: list[str] = []
        if len(value) < 8:
            problems.append("минимум 8 символов")
        if not UPPER_PATTERN.search(value):
            problems.append("минимум одна заглавная буква")
        if not LOWER_PATTERN.search(value):
            problems.append("минимум одна строчная буква")
        if not DIGIT_PATTERN.search(value):
            problems.append("минимум одна цифра")
        if not SPECIAL_CHAR_PATTERN.search(value):
            problems.append("минимум один специальный символ")

        if problems:
            raise ValueError("Пароль слишком простой: " + ", ".join(problems))
        return value


class LoginRequest(BaseModel):
    """Тело POST /api/login."""

    model_config = ConfigDict(extra="forbid")

    login: str
    password: str


class DocumentCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    title: str
    body: str = ""

    @field_validator("title")
    @classmethod
    def validate_title(cls, value: str) -> str:
        title = value.strip()
        if not 1 <= len(title) <= 120:
            raise ValueError("Заголовок документа должен содержать от 1 до 120 символов")
        return title


class DocumentUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    title: str | None = None
    body: str | None = None

    @field_validator("title")
    @classmethod
    def validate_title(cls, value: str | None) -> str | None:
        if value is None:
            return value
        title = value.strip()
        if not 1 <= len(title) <= 120:
            raise ValueError("Заголовок документа должен содержать от 1 до 120 символов")
        return title


class RolesUpdate(BaseModel):
    """Тело POST /api/admin/users/{id}/roles. Только для прав users:manage."""

    model_config = ConfigDict(extra="forbid")

    roles: list[str]


class PermissionOut(BaseModel):
    code: str
    description: str


class UserOut(BaseModel):
    id: int
    login: str
    created_at: datetime
    roles: list[str]
    permissions: list[str]


class RoleOut(BaseModel):
    name: str
    description: str
    permissions: list[str]


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    expires_in: int
    user: UserOut


class DocumentOut(BaseModel):
    id: int
    title: str
    body: str
    owner_id: int
    owner_login: str
    created_at: datetime
    updated_at: datetime


class RegisterResponse(BaseModel):
    message: str
    user: UserOut
