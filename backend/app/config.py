"""Конфигурация приложения.

Все значения читаются из переменных окружения (.env). Секреты в коде не хранятся,
в репозитории лежит только .env.example с безопасными значениями-заглушками.
"""

from functools import lru_cache

from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

SUPPORTED_HASH_SCHEMES = {"argon2id"}


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=(".env", "../.env"),
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    # --- общие настройки приложения ---
    app_env: str = "development"
    port: int = 8000
    log_level: str = "INFO"
    secret_key: str = "dev-secret-change-me"
    access_token_expire_minutes: int = 120
    cors_origins: str = "http://localhost:5173,http://127.0.0.1:5173"

    # --- база данных ---
    database_url: str = "postgresql+psycopg://rbac:rbac@localhost:5432/rbac"

    # --- хэширование паролей ---
    hash_scheme: str = "argon2id"
    argon2_time_cost: int = 3
    argon2_memory_cost: int = 65536  # КиБ, т.е. 64 МиБ
    argon2_parallelism: int = 2
    argon2_hash_len: int = 32
    argon2_salt_len: int = 16

    # --- демонстрационные данные ---
    demo_seed: bool = False

    @field_validator("hash_scheme")
    @classmethod
    def _check_hash_scheme(cls, value: str) -> str:
        scheme = value.strip().lower()
        if scheme not in SUPPORTED_HASH_SCHEMES:
            raise ValueError(
                f"Неподдерживаемая схема хэширования: {value!r}. "
                f"Допустимые значения: {sorted(SUPPORTED_HASH_SCHEMES)}"
            )
        return scheme

    @field_validator("argon2_time_cost", "argon2_parallelism")
    @classmethod
    def _check_positive(cls, value: int) -> int:
        if value < 1:
            raise ValueError("Параметры Argon2id должны быть положительными")
        return value

    @field_validator("argon2_memory_cost")
    @classmethod
    def _check_memory(cls, value: int) -> int:
        # Argon2 требует минимум 8 * parallelism КиБ, практически — не менее 8 МиБ.
        if value < 8 * 1024:
            raise ValueError("ARGON2_MEMORY_COST должен быть не меньше 8192 КиБ")
        return value

    @property
    def cors_origin_list(self) -> list[str]:
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]

    @property
    def is_production(self) -> bool:
        return self.app_env.lower() in {"production", "prod"}


@lru_cache
def get_settings() -> Settings:
    return Settings()
