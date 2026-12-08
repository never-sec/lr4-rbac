import { useEffect, useState } from "react";

import { ApiError, api, type Permission, type Role } from "../api";
import { useAuth } from "../auth";
import { Alert, RoleBadge } from "../components/ui";

export default function RolesPage() {
  const { user } = useAuth();
  const [roles, setRoles] = useState<Role[]>([]);
  const [permissions, setPermissions] = useState<Permission[]>([]);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let cancelled = false;

    async function load() {
      try {
        const [roleList, permissionList] = await Promise.all([api.roles(), api.permissions()]);
        if (!cancelled) {
          setRoles(roleList);
          setPermissions(permissionList);
        }
      } catch (caught) {
        if (!cancelled) {
          setError(caught instanceof ApiError ? caught.details[0] : "Не удалось загрузить матрицу прав");
        }
      }
    }

    void load();
    return () => {
      cancelled = true;
    };
  }, []);

  const myRoles = new Set(user?.roles ?? []);

  return (
    <div className="stack gap-lg">
      <section className="card">
        <h1>Роли и права</h1>
        <p className="muted">
          Матрица получена из <code>GET /api/roles</code> и <code>GET /api/roles/permissions</code>.
          Права назначаются ролям, а не пользователям: пользователь получает роль, а backend
          разрешает действие только если право есть у одной из его ролей.
        </p>
      </section>

      {error ? <Alert kind="error" title="Матрица недоступна">{error}</Alert> : null}

      <section className="card">
        <table className="table matrix">
          <thead>
            <tr>
              <th>Право</th>
              {roles.map((role) => (
                <th key={role.name} className={myRoles.has(role.name) ? "column-current" : ""}>
                  <RoleBadge role={role.name} />
                  {myRoles.has(role.name) ? <div className="muted small">ваша роль</div> : null}
                </th>
              ))}
            </tr>
          </thead>
          <tbody>
            {permissions.map((permission) => (
              <tr key={permission.code}>
                <td>
                  <div className="mono">{permission.code}</div>
                  <div className="muted small">{permission.description}</div>
                </td>
                {roles.map((role) => {
                  const allowed = role.permissions.includes(permission.code);
                  return (
                    <td
                      key={role.name}
                      className={allowed ? "cell-allowed" : "cell-denied"}
                      title={allowed ? "разрешено" : "запрещено"}
                    >
                      {allowed ? "✓" : "—"}
                    </td>
                  );
                })}
              </tr>
            ))}
          </tbody>
        </table>
      </section>

      <section className="card">
        <h2>Описание ролей</h2>
        <ul className="role-descriptions">
          {roles.map((role) => (
            <li key={role.name}>
              <RoleBadge role={role.name} />
              <span>{role.description}</span>
              <div className="badge-row">
                {role.permissions.map((code) => (
                  <span key={code} className="badge badge-permission">
                    {code}
                  </span>
                ))}
              </div>
            </li>
          ))}
        </ul>
        <p className="muted small">
          Интерфейс лишь отображает матрицу. Любое действие всё равно проверяется на backend: если
          у роли нет права, вернётся <code>403</code>, даже если отправить запрос через curl.
        </p>
      </section>
    </div>
  );
}
