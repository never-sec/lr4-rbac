#!/bin/sh
# Применяем миграции Alembic и запускаем API.
set -e

echo "Ожидание PostgreSQL..."
python - <<'PY'
import os
import time

import psycopg

url = os.environ.get("DATABASE_URL", "")
# psycopg ожидает URL вида postgresql://, а SQLAlchemy — postgresql+psycopg://
dsn = url.replace("postgresql+psycopg://", "postgresql://")
for attempt in range(60):
    try:
        with psycopg.connect(dsn, connect_timeout=3):
            print("PostgreSQL доступен")
            break
    except Exception as error:  # noqa: BLE001
        print(f"попытка {attempt + 1}: {error}")
        time.sleep(1)
else:
    raise SystemExit("Не удалось подключиться к PostgreSQL")
PY

echo "Применяем миграции Alembic..."
alembic upgrade head

if [ "${DEMO_SEED:-false}" = "true" ]; then
    echo "Создаём демонстрационные данные..."
    python -m app.seed_demo
fi

echo "Запускаем uvicorn на порту ${PORT:-8000}"
exec uvicorn app.main:app --host 0.0.0.0 --port "${PORT:-8000}"
