"""Демонстрационные данные: три пользователя с разными ролями и документы.

Запуск:  python -m app.seed_demo
Скрипт идемпотентен: повторный запуск не создаёт дубликатов.
"""

import logging

from sqlalchemy import select

from .db import SessionLocal
from .logging_conf import configure_logging, log_event
from .models import Document, Role, User
from .security import hash_password

DEMO_PASSWORD = "Demo#1234"

DEMO_USERS: list[tuple[str, str]] = [
    ("alice", "user"),
    ("moder", "moderator"),
    ("root", "admin"),
]

DEMO_DOCUMENTS: list[tuple[str, str, str]] = [
    ("Регламент информационной безопасности", "Черновик регламента для внутреннего согласования.", "root"),
    ("Инструкция по паролям", "Требования к длине и сложности паролей.", "alice"),
    ("Журнал инцидентов", "Записи об инцидентах за текущий месяц.", "moder"),
]


def main() -> None:
    configure_logging()
    logger = logging.getLogger("app.seed")

    with SessionLocal() as db:
        roles = {role.name: role for role in db.scalars(select(Role)).all()}
        missing = {"user", "moderator", "admin"} - set(roles)
        if missing:
            raise SystemExit(
                "Не найдены роли: " + ", ".join(sorted(missing)) + ". Выполните: alembic upgrade head"
            )

        for login, role_name in DEMO_USERS:
            user = db.scalar(select(User).where(User.login == login))
            if user is None:
                user = User(login=login, password_hash=hash_password(DEMO_PASSWORD))
                user.roles.append(roles[role_name])
                db.add(user)
                db.flush()
                log_event(logging.INFO, "demo_user_created", login=login, role=role_name)
            else:
                logger.info("demo_user_exists login=%s", login)

        db.flush()

        for title, body, owner_login in DEMO_DOCUMENTS:
            owner = db.scalar(select(User).where(User.login == owner_login))
            if owner is None:
                continue
            exists = db.scalar(select(Document).where(Document.title == title))
            if exists is None:
                db.add(Document(title=title, body=body, owner_id=owner.id))

        db.commit()
        log_event(logging.INFO, "demo_seed_completed", users=len(DEMO_USERS))


if __name__ == "__main__":
    main()
