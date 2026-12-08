import { useState } from "react";
import { Link, useLocation, useNavigate } from "react-router-dom";

import { ApiError } from "../api";
import { Alert } from "../components/ui";
import { useAuth } from "../auth";

const demoAccounts = [
  { login: "alice", role: "user", password: "Demo#1234" },
  { login: "moder", role: "moderator", password: "Demo#1234" },
  { login: "root", role: "admin", password: "Demo#1234" },
];

export default function LoginPage() {
  const { login } = useAuth();
  const navigate = useNavigate();
  const location = useLocation();
  const from = (location.state as { from?: string } | null)?.from ?? "/";

  const [loginName, setLoginName] = useState("alice");
  const [password, setPassword] = useState("Demo#1234");
  const [pending, setPending] = useState(false);
  const [error, setError] = useState<{ status: number; messages: string[] } | null>(null);

  async function handleSubmit(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setPending(true);
    setError(null);
    try {
      await login(loginName.trim(), password);
      navigate(from, { replace: true });
    } catch (caught) {
      if (caught instanceof ApiError) {
        setError({ status: caught.status, messages: caught.details });
      } else {
        setError({ status: 0, messages: ["Неизвестная ошибка"] });
      }
    } finally {
      setPending(false);
    }
  }

  return (
    <section className="grid two-columns">
      <div className="card">
        <h1>Вход</h1>
        <p className="muted">
          Backend проверяет пароль по хэшу в таблице <code>users</code> и выдаёт JWT. Дальше каждый
          запрос проверяется на права роли.
        </p>

        <form onSubmit={handleSubmit} className="form">
          <label className="field">
            <span>Логин</span>
            <input
              name="login"
              autoComplete="username"
              value={loginName}
              onChange={(event) => setLoginName(event.target.value)}
            />
          </label>
          <label className="field">
            <span>Пароль</span>
            <input
              name="password"
              type="password"
              autoComplete="current-password"
              value={password}
              onChange={(event) => setPassword(event.target.value)}
            />
          </label>
          <button type="submit" className="btn btn-primary btn-wide" disabled={pending}>
            {pending ? "Проверка…" : "Войти"}
          </button>
        </form>

        <p className="muted small">
          Нет аккаунта? <Link to="/register">Зарегистрироваться</Link>
        </p>
      </div>

      <aside className="stack">
        {error ? (
          <Alert kind="error" title={`HTTP ${error.status} · вход отклонён`}>
            <ul className="error-list">
              {error.messages.map((message) => (
                <li key={message}>{message}</li>
              ))}
            </ul>
          </Alert>
        ) : (
          <Alert kind="info" title="Демонстрационные роли">
            <p className="small">
              Эти учётные записи создаёт <code>python -m app.seed_demo</code> (пароль у всех{" "}
              <code>Demo#1234</code>). Нажмите, чтобы подставить логин и пароль.
            </p>
            <div className="demo-accounts">
              {demoAccounts.map((account) => (
                <button
                  key={account.login}
                  type="button"
                  className="btn btn-soft"
                  onClick={() => {
                    setLoginName(account.login);
                    setPassword(account.password);
                  }}
                >
                  {account.login} · {account.role}
                </button>
              ))}
            </div>
          </Alert>
        )}
      </aside>
    </section>
  );
}
