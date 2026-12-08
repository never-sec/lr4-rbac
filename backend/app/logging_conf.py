"""Структурированное логирование.

Формат строки:

    2026-01-01T12:00:00+0000 level=INFO logger=app.auth event=registration_success login=alice user_id=1

Поля выводятся как key=value, поэтому строки удобно разбирать регуляркой или
передавать в сборщик логов. Пароль и его хэш в логи не попадают: функции
логирования вызываются только с логином, идентификаторами и кодами прав.
"""

import logging
import sys

from .config import get_settings

_event_logger = logging.getLogger("app.events")


class KeyValueFormatter(logging.Formatter):
    """Добавляет к сообщению метку времени, уровень и имя логгера."""

    def format(self, record: logging.LogRecord) -> str:
        record.asctime = self.formatTime(record, "%Y-%m-%dT%H:%M:%S%z")
        return f"ts={record.asctime} level={record.levelname} logger={record.name} {record.getMessage()}"


def configure_logging() -> None:
    settings = get_settings()
    handler = logging.StreamHandler(sys.stdout)
    handler.setFormatter(KeyValueFormatter())

    root = logging.getLogger()
    root.handlers.clear()
    root.addHandler(handler)
    root.setLevel(settings.log_level.upper())

    # uvicorn.access дублирует наш middleware, оставляем только предупреждения
    logging.getLogger("uvicorn.access").setLevel(logging.WARNING)
    logging.getLogger("sqlalchemy.engine").setLevel(logging.WARNING)


def log_event(level: int, event: str, **fields: object) -> None:
    """Пишет структурированное событие: event=... key=value ..."""
    parts = [f"event={event}"]
    for key, value in fields.items():
        text = str(value).replace(" ", "_")
        parts.append(f"{key}={text}")
    _event_logger.log(level, " ".join(parts))
