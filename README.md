# Лабораторная работа №4. Регистрация пользователя и ролевая модель доступа

**Вариант 3 — ролевая модель доступа (RBAC).**

Учебное веб-приложение: форма регистрации на React отправляет данные в Python API,
backend сохраняет пользователя в PostgreSQL, пароль хранится только как хэш
**Argon2id**, а доступ к действиям проверяется **на сервере** по ролям
`user`, `moderator`, `admin`.

Стек: React 18 + TypeScript + Vite · FastAPI + SQLAlchemy 2 · PostgreSQL 16 ·
Alembic · Docker Compose · pytest.

---

## 1 Быстрый старт

```bash
cp .env.example .env      # замените SECRET_KEY и POSTGRES_PASSWORD
docker compose up --build
```

Через ~30 секунд:

| Адрес | Что там |
|---|---|
| http://localhost:5173 | интерфейс (React + nginx) |
| http://localhost:5173/register | форма регистрации |
| http://localhost:5173/login | вход (демо-аккаунты) |
| http://localhost:8000/docs | Swagger UI (FastAPI) |
| http://localhost:8000/api/health | health-check |

При старте контейнер `backend` сам ждёт PostgreSQL, выполняет
`alembic upgrade head` и, если `DEMO_SEED=true`, создаёт демонстрационные данные.

Демонстрационные учётные записи (создаются сидом, пароль у всех `Demo#1234`):

| Логин | Роль |
|---|---|
| `alice` | user |
| `moder` | moderator |
| `root` | admin |

Остановка: `docker compose down`, удаление данных: `docker compose down -v`.

> Если порт 5432 на хосте уже занят локальной СУБД (или порт 8000 занят другим
> процессом), измените `POSTGRES_PORT`, `BACKEND_PORT` и `FRONTEND_PORT` в `.env`
> перед запуском. Внутри сети compose база всегда доступна backend по адресу
> `db:5432`.

---

## 2 Структура проекта

```
lr4-rbac/
├── docker-compose.yml          # db + backend + frontend одной командой
├── .env.example                # переменные окружения без реальных секретов
├── backend/
│   ├── Dockerfile
│   ├── entrypoint.sh           # ожидание БД → alembic upgrade → uvicorn
│   ├── requirements.txt
│   ├── requirements-dev.txt
│   ├── pytest.ini
│   ├── alembic.ini
│   ├── alembic/
│   │   ├── env.py
│   │   └── versions/
│   │       ├── 0001_initial.py     # users, roles, permissions, user_roles,
│   │       │                       # role_permissions, documents
│   │       └── 0002_seed_rbac.py   # роли, права, связи «роль — права»
│   ├── app/
│   │   ├── main.py             # FastAPI, CORS, обработчик 422, логи запросов
│   │   ├── config.py           # настройки из .env (в т.ч. параметры Argon2id)
│   │   ├── db.py               # engine, Session, Base
│   │   ├── models.py           # User, Role, Permission, Document, связи
│   │   ├── schemas.py          # Pydantic-схемы и валидация логина/пароля
│   │   ├── security.py         # Argon2id + JWT
│   │   ├── rbac.py             # права, роли, require_permission()
│   │   ├── deps.py             # текущий пользователь по Bearer-токену
│   │   ├── logging_conf.py     # структурированные логи key=value
│   │   ├── seed_demo.py        # демо-пользователи и документы
│   │   └── routers/
│   │       ├── auth.py         # /api/register, /api/login, /api/me
│   │       ├── documents.py    # /api/documents (read/create/update/delete)
│   │       └── roles_admin.py  # /api/roles, /api/admin/users
│   └── tests/
│       ├── conftest.py         # SQLite в памяти (или TEST_DATABASE_URL)
│       ├── test_registration.py
│       └── test_access.py
├── frontend/
│   ├── Dockerfile              # multi-stage: vite build → nginx
│   ├── nginx.conf              # SPA + proxy /api → backend:8000
│   ├── package.json
│   └── src/
│       ├── api.ts              # клиент API, разбор 422/403
│       ├── auth.tsx            # контекст авторизации, JWT в localStorage
│       ├── App.tsx             # маршруты и меню
│       ├── styles.css
│       ├── components/ui.tsx
│       └── pages/              # RegisterPage, LoginPage, DashboardPage,
│                               # RolesPage, AdminPage
└── docs/screenshots/           # скриншоты для отчёта
```

---

## 3 Роли, права и правило доступа

Права назначаются **ролям** (`role_permissions`), пользователь получает одну или
несколько ролей (`user_roles`). Backend разрешает действие, если требуется право
есть хотя бы у одной роли пользователя. Кнопки интерфейса ничего не решают: при
нехватке права сервер вернёт `403`.

| Право | Что разрешает | user | moderator | admin |
|---|---|---|:--:|:--:|:--:|
| `documents:read` | читать документы | ✓ | ✓ | ✓ |
| `documents:create` | создавать документы | ✓ | ✓ | ✓ |
| `documents:update` | изменять любые документы | — | ✓ | ✓ |
| `documents:delete` | удалять любые документы | — | ✓ | ✓ |
| `users:read` | видеть список пользователей и ролей | — | ✓ | ✓ |
| `users:manage` | назначать и снимать роли | — | — | ✓ |
| `roles:read` | смотреть матрицу «роль — права» | ✓ | ✓ | ✓ |

Роль по умолчанию при регистрации — `user`.

Правило проверки (backend, `app/rbac.py`):

```
разрешено ⇔ ∃ роль ∈ роли(пользователь) : требуется_право ∈ права(роль)
```

Если условие не выполнено — `403 Forbidden` с текстом, какого права не хватает,
и запись `event=access_denied` в лог.

---

## 4 API

| Метод | Путь | Право | Назначение |
|---|---|---|---|
| POST | `/api/register` | — (публично) | регистрация логин+пароль, ответ `{"message": "user создан"}` |
| POST | `/api/login` | — (публично) | вход, выдаёт JWT |
| GET | `/api/me` | любой вход | логин, роли, права текущего пользователя |
| GET | `/api/documents` | `documents:read` | список документов |
| POST | `/api/documents` | `documents:create` | создать документ |
| PATCH | `/api/documents/{id}` | `documents:update` | изменить документ |
| DELETE | `/api/documents/{id}` | `documents:delete` | удалить документ |
| GET | `/api/roles` | `roles:read` | матрица «роль — права» |
| GET | `/api/roles/permissions` | `roles:read` | список прав с описанием |
| GET | `/api/admin/users` | `users:read` | пользователи и их роли |
| POST | `/api/admin/users/{id}/roles` | `users:manage` | заменить набор ролей |
| GET | `/api/health` | — | состояние сервиса |

Коды ответов: `201` — создано, `204` — удалено, `401` — нет/просрочен токен,
`403` — не хватает права, `409` — логин занят, `422` — ошибка валидации.

### 4.1 Примеры curl

Регистрация:

```bash
curl -s -X POST http://localhost:8000/api/register \
  -H "Content-Type: application/json" \
  -d '{"login":"ivan.petrov","password":"Strong#Pass1"}'
```

```json
{"message":"user создан","user":{"id":4,"login":"ivan.petrov","roles":["user"],
 "permissions":["documents:create","documents:read","roles:read"]}}
```

Занятый логин:

```bash
curl -s -o /dev/null -w "%{http_code}\n" -X POST http://localhost:8000/api/register \
  -H "Content-Type: application/json" \
  -d '{"login":"ivan.petrov","password":"Strong#Pass1"}'
# 409, тело: {"detail":"Пользователь с таким логином уже существует"}
```

Слабый пароль:

```bash
curl -s -X POST http://localhost:8000/api/register \
  -H "Content-Type: application/json" \
  -d '{"login":"weak.user","password":"qwerty"}'
# 422, "Пароль слишком простой: минимум 8 символов, ..."
```

Вход и получение токена:

```bash
TOKEN=$(curl -s -X POST http://localhost:8000/api/login \
  -H "Content-Type: application/json" \
  -d '{"login":"alice","password":"Demo#1234"}' | python -c "import json,sys;print(json.load(sys.stdin)['access_token'])")
```

Запрещённое действие для роли `user` (удаление документа):

```bash
USER_TOKEN=$(curl -s -X POST http://localhost:8000/api/login -H "Content-Type: application/json" \
  -d '{"login":"alice","password":"Demo#1234"}' | python -c "import json,sys;print(json.load(sys.stdin)['access_token'])")

curl -s -X DELETE http://localhost:8000/api/documents/1 -H "Authorization: Bearer $USER_TOKEN"
# 403 {"detail":"Доступ запрещён: требуется право documents:delete. Роли пользователя: user"}
```

То же действие для модератора:

```bash
MOD_TOKEN=$(curl -s -X POST http://localhost:8000/api/login -H "Content-Type: application/json" \
  -d '{"login":"moder","password":"Demo#1234"}' | python -c "import json,sys;print(json.load(sys.stdin)['access_token'])")

curl -s -o /dev/null -w "%{http_code}\n" -X DELETE http://localhost:8000/api/documents/2 \
  -H "Authorization: Bearer $MOD_TOKEN"
# 204
```

Назначение роли (только admin):

```bash
ADMIN_TOKEN=$(curl -s -X POST http://localhost:8000/api/login -H "Content-Type: application/json" \
  -d '{"login":"root","password":"Demo#1234"}' | python -c "import json,sys;print(json.load(sys.stdin)['access_token'])")

curl -s -X POST http://localhost:8000/api/admin/users/2/roles \
  -H "Authorization: Bearer $ADMIN_TOKEN" -H "Content-Type: application/json" \
  -d '{"roles":["moderator"]}'
```

---

## 5 Запуск тестов

```bash
cd backend
python -m venv .venv
.venv\Scripts\activate          # Windows
pip install -r requirements-dev.txt
pytest -v
```

Тесты по умолчанию работают на SQLite в памяти (Argon2id с уменьшенными
параметрами), поэтому не требуют Docker. Чтобы прогнать их на PostgreSQL:

```bash
createdb -U rbac rbac_test
set TEST_DATABASE_URL=postgresql+psycopg://rbac:rbac@localhost:5432/rbac_test
pytest -v
```

Состав тестов:

| Файл | Проверка |
|---|---|
| `test_registration.py::test_register_success_creates_user_with_hash_and_role` | успешная регистрация: `201`, `message == "user создан"`, хэш `$argon2id$`, роль `user` |
| `test_registration.py::test_register_duplicate_login_returns_409` | повторный логин → `409`, в БД одна запись |
| `test_registration.py::test_register_weak_password_returns_422` | слабый пароль → `422` с перечнем нарушений, пароль не возвращается |
| `test_access.py::test_user_cannot_delete_document_403` | роли `user` запрещено удаление → `403`, документ остался |
| `test_access.py::test_moderator_can_delete_document_204` | модератор удаляет → `204` |
| `test_access.py::test_user_cannot_list_users_but_moderator_can` | `users:read` даёт модератору доступ, обычному пользователю — нет |
| `test_access.py::test_only_admin_can_assign_roles` | `users:manage` есть только у admin |
| `test_access.py::test_anonymous_request_without_token_gets_401` | без токена `401` |

Миграции вручную:

```bash
cd backend
alembic upgrade head      # применить
alembic downgrade base    # откатить
python -m app.seed_demo   # демо-пользователи и документы
```

---

## 6 Безопасность: что сделано

- **Хэширование.** Argon2id (`argon2-cffi`), соль генерируется случайно для каждого
  пароля, параметры вынесены в `.env`: `ARGON2_TIME_COST`, `ARGON2_MEMORY_COST`,
  `ARGON2_PARALLELISM`. Схема задаётся `HASH_SCHEME` (допустимо `argon2id`).
- **Пароль не хранится и не логируется в открытом виде.** В БД лежит только
  `password_hash` (колонка `users.password_hash`), логи содержат лишь
  `login`, `user_id`, коды прав.
- **Обработчик 422** удаляет из ответа и лога поле `input`, поэтому значение
  пароля не возвращается клиенту и не попадает в журнал.
- **Уникальность логина** обеспечена уникальным индексом `ix_users_login`;
  гонка при одновременной регистрации обрабатывается через `IntegrityError → 409`.
- **Валидация** на backend: логин 3–32 символа `[A-Za-z0-9._-]`, пароль 8+ с
  заглавной, строчной, цифрой и спецсимволом.
- **Проверка прав только на backend.** Каждый защищённый маршрут объявляет
  `require_permission(...)`; скрытие кнопок в UI — лишь удобство, запрос всё равно
  проверится сервером.
- **JWT** подписывается `SECRET_KEY` (HS256), срок жизни ограничен
  `ACCESS_TOKEN_EXPIRE_MINUTES`; токен передаётся в `Authorization: Bearer`.
- **Структурированные логи** уровня INFO/WARNING/ERROR в формате `key=value`:
  `event=registration_success`, `event=registration_conflict`,
  `event=validation_error`, `event=login_failed`, `event=access_denied`,
  `event=document_created`, `event=http_request`.
- **Секреты не в репозитории:** только `.env.example`; `.env` в `.gitignore`.

---

## 7 Демонстрация в интерфейсе

- `/register` — форма с онлайн-подсказками правил и выводом ответа API
  (успех `201`, занятый логин `409`, слабый пароль `422`).
- `/` — рабочий стол: профиль из `/api/me` (роли и права), список документов,
  кнопки «Создать», «Изменить», «Удалить» и журнал проверок backend, где видно
  `200` или `403` с текстом отказа.
- `/roles` — матрица «роль — права», получаемая с сервера.
- `/admin` — назначение ролей пользователям (`users:manage`), у остальных ролей
  запрос завершится `403`.

Кнопки не скрываются специально: так наглядно видно, что решение принимает
backend, а не интерфейс. Скриншоты: `docs/screenshots/`.

---

## 8 Скриншоты

| Файл | Содержание |
|---|---|
| `docs/screenshots/01_register_form.png` | форма регистрации с подсказками правил |
| `docs/screenshots/02_register_success.png` | успешная регистрация (`201 user создан`) |
| `docs/screenshots/03_register_conflict_409.png` | занятый логин → `409 Conflict` |
| `docs/screenshots/04_register_weak_422.png` | слабый пароль → `422` с перечнем требований |
| `docs/screenshots/05_role_user_denied.png` | роль `user`: `403` при удалении и при просмотре пользователей |
| `docs/screenshots/06_role_moderator_allowed.png` | роль `moderator`: удаление разрешено (`204`) |
| `docs/screenshots/07_role_admin_roles.png` | роль `admin`: назначение роли пользователю |
| `docs/screenshots/08_roles_matrix.png` | матрица «роль — права» |
| `docs/screenshots/09_git_branches.png` | ветки Git и история коммитов |
| `docs/screenshots/10_pytest.png` | результат `pytest -v` (8 тестов) |
| `docs/screenshots/11_docker_compose.png` | проверка стека `docker compose`: контейнеры, health-check, данные в PostgreSQL |

---

## 9 Вклад участников

Работа выполнялась втроём; за каждым закреплена своя часть, все изменения — в
отдельных ветках, слитых в `main`.

| Участник | Роль в команде | Что сделано | Ветка |
|---|---|---|---|
| Головин Семён Андреевич | Backend | FastAPI-приложение, `app/routers/*`, `app/rbac.py` (проверка прав по ролям), JWT-аутентификация, структурированное логирование, обработка `409/401/403/422` | `feature/backend-api` |
| Заякин Павел Михайлович | Frontend | React + TypeScript: форма регистрации с валидацией и подсказками, вход, рабочий стол с демонстрацией прав и журналом ответов API, страницы «Роли и права» и «Пользователи», стили, сборка Vite/nginx | `feature/frontend-ui` |
| Гиновян Давид Арсенович | База данных, тесты, документация | Модели SQLAlchemy и связи `user_roles` / `role_permissions`, миграции Alembic `0001_initial` и `0002_seed_rbac`, сид демо-данных, docker-compose и Dockerfile'ы, `.env.example`, README, 8 pytest-тестов (3 на регистрацию, 5 на доступ), скриншоты и отчёт | `feature/db-tests-docs` |

> Если работа сдаётся лично, подставьте в таблицу свои ФИО и группы — структура
> вклада останется той же.

---

## 10 Использованные источники

1. Методические указания к лабораторной работе №4 «Регистрация пользователя и
   модели разграничения доступа», вариант 3 — ролевая модель доступа.
2. Документация FastAPI — https://fastapi.tiangolo.com/
3. Документация SQLAlchemy 2.0 — https://docs.sqlalchemy.org/
4. Документация Alembic — https://alembic.sqlalchemy.org/
5. Спецификация Argon2 (RFC 9106) — https://www.rfc-editor.org/rfc/rfc9106
6. NIST RBAC — https://csrc.nist.gov/projects/role-based-access-control
