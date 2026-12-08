import { useCallback, useEffect, useState } from "react";

import { ApiError, api, type DocumentItem, type User } from "../api";
import { useAuth } from "../auth";
import { Alert, PermissionBadge, RoleBadge } from "../components/ui";

type ActionLogEntry = {
  id: number;
  time: string;
  action: string;
  status: number;
  result: string;
  ok: boolean;
};

const REQUIRED_PERMISSIONS: Record<string, string> = {
  list: "documents:read",
  create: "documents:create",
  update: "documents:update",
  delete: "documents:delete",
  users: "users:read",
};

export default function DashboardPage() {
  const { user, refresh } = useAuth();
  const [documents, setDocuments] = useState<DocumentItem[]>([]);
  const [title, setTitle] = useState("");
  const [body, setBody] = useState("");
  const [editingId, setEditingId] = useState<number | null>(null);
  const [busy, setBusy] = useState(false);
  const [log, setLog] = useState<ActionLogEntry[]>([]);
  const [users, setUsers] = useState<User[] | null>(null);
  const [loadError, setLoadError] = useState<string | null>(null);

  const addLog = useCallback((action: string, status: number, result: string, ok: boolean) => {
    setLog((entries) => [
      {
        id: Date.now() + Math.random(),
        time: new Date().toLocaleTimeString("ru-RU"),
        action,
        status,
        result,
        ok,
      },
      ...entries,
    ]);
  }, []);

  const describeError = (error: unknown): string => {
    if (error instanceof ApiError) {
      return error.details[0] ?? error.message;
    }
    return "Неизвестная ошибка";
  };

  const loadDocuments = useCallback(async (logIt = false) => {
    try {
      const items = await api.documents.list();
      setDocuments(items);
      setLoadError(null);
      if (logIt) {
        addLog("GET /api/documents", 200, `получено документов: ${items.length}`, true);
      }
    } catch (error) {
      setLoadError(describeError(error));
      if (logIt && error instanceof ApiError) {
        addLog("GET /api/documents", error.status, describeError(error), false);
      }
    }
  }, [addLog]);

  useEffect(() => {
    void loadDocuments();
  }, [loadDocuments]);

  async function runAction(
    action: string,
    request: () => Promise<unknown>,
    successText: string,
    successStatus = 200,
  ) {
    setBusy(true);
    try {
      const result = await request();
      addLog(action, successStatus, successText, true);
      await loadDocuments();
      await refresh();
      return result;
    } catch (error) {
      if (error instanceof ApiError) {
        addLog(action, error.status, describeError(error), false);
      } else {
        addLog(action, 0, "Неизвестная ошибка", false);
      }
      return null;
    } finally {
      setBusy(false);
    }
  }

  async function handleCreate(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!title.trim()) {
      return;
    }
    if (editingId === null) {
      await runAction(
        "POST /api/documents",
        () => api.documents.create(title, body),
        "документ создан",
        201,
      );
    } else {
      await runAction(
        `PATCH /api/documents/${editingId}`,
        () => api.documents.update(editingId, title, body),
        "документ изменён",
      );
      setEditingId(null);
    }
    setTitle("");
    setBody("");
  }

  async function handleDelete(id: number) {
    await runAction(
      `DELETE /api/documents/${id}`,
      () => api.documents.remove(id),
      "документ удалён",
      204,
    );
  }

  async function handleLoadUsers() {
    setBusy(true);
    try {
      const items = await api.admin.users();
      setUsers(items);
      addLog("GET /api/admin/users", 200, `получено пользователей: ${items.length}`, true);
    } catch (error) {
      setUsers(null);
      if (error instanceof ApiError) {
        addLog("GET /api/admin/users", error.status, describeError(error), false);
      }
    } finally {
      setBusy(false);
    }
  }

  if (!user) {
    return null;
  }

  return (
    <div className="stack gap-lg">
      <section className="card profile-card">
        <div>
          <h1>Рабочий стол</h1>
          <p className="muted">
            Профиль получен из <code>GET /api/me</code>. Ниже — роли и объединённый набор прав,
            вычисленный backend.
          </p>
        </div>
        <div className="profile-meta">
          <div>
            <span className="muted small">Логин</span>
            <div className="profile-login">{user.login}</div>
          </div>
          <div>
            <span className="muted small">Роли</span>
            <div className="badge-row">
              {user.roles.map((role) => (
                <RoleBadge key={role} role={role} />
              ))}
            </div>
          </div>
          <div className="profile-permissions">
            <span className="muted small">Права (permissions)</span>
            <div className="badge-row">
              {user.permissions.map((code) => (
                <PermissionBadge key={code} code={code} />
              ))}
            </div>
          </div>
        </div>
      </section>

      {loadError ? <Alert kind="error" title="Не удалось получить документы">{loadError}</Alert> : null}

      <section className="grid two-columns wide-left">
        <div className="card">
          <h2>Документы (ресурс с проверкой прав)</h2>
          <p className="muted small">
            Кнопки видны всем ролям и не скрываются: разрешение или запрет возвращает backend.
            Требуемое право указано в подсказке к каждой кнопке.
          </p>

          <div className="button-row">
            <button
              type="button"
              className="btn btn-soft"
              title={`Требуется ${REQUIRED_PERMISSIONS.list}`}
              onClick={() => void loadDocuments(true)}
            >
              GET /api/documents
            </button>
            <button
              type="button"
              className="btn btn-soft"
              title={`Требуется ${REQUIRED_PERMISSIONS.users}`}
              onClick={() => void handleLoadUsers()}
            >
              GET /api/admin/users
            </button>
          </div>

          <ul className="document-list">
            {documents.map((document) => (
              <li key={document.id} className="document">
                <div className="document-head">
                  <strong>{document.title}</strong>
                  <span className="muted small">
                    #{document.id} · автор {document.owner_login}
                  </span>
                </div>
                <p className="document-body">{document.body || "—"}</p>
                <div className="button-row">
                  <button
                    type="button"
                    className="btn btn-soft"
                    title={`Требуется ${REQUIRED_PERMISSIONS.update}`}
                    onClick={() => {
                      setEditingId(document.id);
                      setTitle(document.title);
                      setBody(document.body);
                    }}
                  >
                    Изменить
                  </button>
                  <button
                    type="button"
                    className="btn btn-danger"
                    title={`Требуется ${REQUIRED_PERMISSIONS.delete}`}
                    onClick={() => void handleDelete(document.id)}
                  >
                    Удалить
                  </button>
                </div>
              </li>
            ))}
            {documents.length === 0 ? <li className="muted">Список пуст</li> : null}
          </ul>
        </div>

        <div className="stack">
          <form className="card form" onSubmit={handleCreate}>
            <h2>{editingId === null ? "Новый документ" : `Изменение документа #${editingId}`}</h2>
            <label className="field">
              <span>Заголовок</span>
              <input value={title} onChange={(event) => setTitle(event.target.value)} maxLength={120} />
            </label>
            <label className="field">
              <span>Текст</span>
              <textarea
                value={body}
                onChange={(event) => setBody(event.target.value)}
                rows={4}
                placeholder="Содержимое документа"
              />
            </label>
            <div className="button-row">
              <button type="submit" className="btn btn-primary" disabled={busy || !title.trim()}>
                {editingId === null ? "Создать" : "Сохранить"}
              </button>
              {editingId !== null ? (
                <button
                  type="button"
                  className="btn btn-ghost"
                  onClick={() => {
                    setEditingId(null);
                    setTitle("");
                    setBody("");
                  }}
                >
                  Отмена
                </button>
              ) : null}
            </div>
            <p className="muted small">
              Создание требует <code>{REQUIRED_PERMISSIONS.create}</code>, изменение —{" "}
              <code>{REQUIRED_PERMISSIONS.update}</code>.
            </p>
          </form>

          {users ? (
            <div className="card">
              <h2>Пользователи (GET /api/admin/users)</h2>
              <ul className="user-list">
                {users.map((item) => (
                  <li key={item.id}>
                    <span>{item.login}</span>
                    <span className="badge-row">
                      {item.roles.map((role) => (
                        <RoleBadge key={role} role={role} />
                      ))}
                    </span>
                  </li>
                ))}
              </ul>
            </div>
          ) : null}
        </div>
      </section>

      <section className="card">
        <h2>Журнал проверок backend</h2>
        <p className="muted small">
          Здесь видно, что происходит на самом деле: интерфейс просто показывает ответ API. Отказ
          приходит как <code>403</code> с текстом о нехватке права.
        </p>
        <table className="table">
          <thead>
            <tr>
              <th>Время</th>
              <th>Запрос</th>
              <th>HTTP</th>
              <th>Ответ сервера</th>
            </tr>
          </thead>
          <tbody>
            {log.map((entry) => (
              <tr key={entry.id} className={entry.ok ? "row-ok" : "row-error"}>
                <td className="mono">{entry.time}</td>
                <td className="mono">{entry.action}</td>
                <td>
                  <span className={entry.ok ? "status status-ok" : "status status-error"}>
                    {entry.status}
                  </span>
                </td>
                <td>{entry.result}</td>
              </tr>
            ))}
            {log.length === 0 ? (
              <tr>
                <td colSpan={4} className="muted">
                  Пока пусто — выполните действие выше.
                </td>
              </tr>
            ) : null}
          </tbody>
        </table>
      </section>
    </div>
  );
}
