import { useCallback, useEffect, useState } from "react";

import { ApiError, api, type User } from "../api";
import { useAuth } from "../auth";
import { Alert, RoleBadge } from "../components/ui";

const ALL_ROLES = ["user", "moderator", "admin"];

export default function AdminPage() {
  const { user, refresh } = useAuth();
  const [users, setUsers] = useState<User[]>([]);
  const [error, setError] = useState<{ status: number; message: string } | null>(null);
  const [notice, setNotice] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  const load = useCallback(async () => {
    try {
      const items = await api.admin.users();
      setUsers(items);
      setError(null);
    } catch (caught) {
      if (caught instanceof ApiError) {
        setError({ status: caught.status, message: caught.details[0] ?? caught.message });
      } else {
        setError({ status: 0, message: "Неизвестная ошибка" });
      }
    }
  }, []);

  useEffect(() => {
    void load();
  }, [load]);

  const toggleRole = async (target: User, role: string) => {
    const nextRoles = target.roles.includes(role)
      ? target.roles.filter((item) => item !== role)
      : [...target.roles, role];

    if (nextRoles.length === 0) {
      setNotice("У пользователя должна остаться хотя бы одна роль");
      return;
    }

    setBusy(true);
    setNotice(null);
    try {
      await api.admin.setRoles(target.id, nextRoles);
      setNotice(`Роли пользователя ${target.login} обновлены: ${nextRoles.join(", ")}`);
      await load();
      await refresh();
    } catch (caught) {
      if (caught instanceof ApiError) {
        setNotice(`HTTP ${caught.status}: ${caught.details[0] ?? caught.message}`);
      }
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="stack gap-lg">
      <section className="card">
        <h1>Пользователи и роли</h1>
        <p className="muted">
          Управление ролями требует права <code>users:manage</code> — оно есть только у роли{" "}
          <code>admin</code>. Список пользователей требует <code>users:read</code> (есть у{" "}
          <code>moderator</code> и <code>admin</code>).
        </p>
        {user ? (
          <p className="muted small">
            Вы вошли как <strong>{user.login}</strong> с ролями: {user.roles.join(", ")}
          </p>
        ) : null}
      </section>

      {error ? (
        <Alert kind="error" title={`HTTP ${error.status} · доступ запрещён`}>
          {error.message}
          <p className="muted small">
            Это ответ backend, а не скрытие элементов интерфейса. Войдите как admin, чтобы увидеть
            список.
          </p>
        </Alert>
      ) : null}

      {notice ? <Alert kind="info" title="Результат">{notice}</Alert> : null}

      {users.length > 0 ? (
        <section className="card">
          <table className="table">
            <thead>
              <tr>
                <th>id</th>
                <th>Логин</th>
                <th>Роли</th>
                <th>Выдать / снять роль</th>
              </tr>
            </thead>
            <tbody>
              {users.map((item) => (
                <tr key={item.id}>
                  <td className="mono">{item.id}</td>
                  <td>{item.login}</td>
                  <td>
                    <span className="badge-row">
                      {item.roles.map((role) => (
                        <RoleBadge key={role} role={role} />
                      ))}
                    </span>
                  </td>
                  <td>
                    <div className="button-row">
                      {ALL_ROLES.map((role) => (
                        <button
                          key={role}
                          type="button"
                          className={item.roles.includes(role) ? "btn btn-soft active" : "btn btn-ghost"}
                          disabled={busy}
                          onClick={() => void toggleRole(item, role)}
                        >
                          {item.roles.includes(role) ? `− ${role}` : `+ ${role}`}
                        </button>
                      ))}
                    </div>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </section>
      ) : null}
    </div>
  );
}
