import { useState } from "react";
import { Link } from "react-router-dom";

import { ApiError, api, type RegisterResponse } from "../api";
import { Alert } from "../components/ui";

const rules = [
  { key: "length", label: "не короче 8 символов", test: (value: string) => value.length >= 8 },
  { key: "upper", label: "заглавная буква", test: (value: string) => /[A-Z]/.test(value) },
  { key: "lower", label: "строчная буква", test: (value: string) => /[a-z]/.test(value) },
  { key: "digit", label: "цифра", test: (value: string) => /[0-9]/.test(value) },
  { key: "special", label: "специальный символ", test: (value: string) => /[^A-Za-z0-9]/.test(value) },
];

export default function RegisterPage() {
  const [login, setLogin] = useState("");
  const [password, setPassword] = useState("");
  const [showPassword, setShowPassword] = useState(false);
  const [pending, setPending] = useState(false);
  const [success, setSuccess] = useState<RegisterResponse | null>(null);
  const [error, setError] = useState<{ status: number; messages: string[] } | null>(null);

  const loginValid = /^[A-Za-z0-9._-]{3,32}$/.test(login.trim());
  const passwordValid = rules.every((rule) => rule.test(password));

  async function handleSubmit(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setPending(true);
    setError(null);
    setSuccess(null);
    try {
      const response = await api.register(login.trim(), password);
      setSuccess(response);
      setLogin("");
      setPassword("");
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
        <h1>Регистрация</h1>
        <p className="muted">
          Форма отправляет <code>POST /api/register</code>. Backend проверяет данные, хэширует
          пароль (Argon2id) и создаёт запись в таблице <code>users</code> PostgreSQL.
        </p>

        <form onSubmit={handleSubmit} className="form" noValidate>
          <label className="field">
            <span>Логин</span>
            <input
              name="login"
              autoComplete="username"
              placeholder="ivan.petrov"
              value={login}
              onChange={(event) => setLogin(event.target.value)}
              aria-invalid={login.length > 0 && !loginValid}
            />
            <small className={login.length > 0 && !loginValid ? "hint hint-error" : "hint"}>
              3–32 символа: латинские буквы, цифры, точка, дефис, нижнее подчёркивание
            </small>
          </label>

          <label className="field">
            <span>Пароль</span>
            <div className="password-row">
              <input
                name="password"
                type={showPassword ? "text" : "password"}
                autoComplete="new-password"
                placeholder="Минимум 8 символов"
                value={password}
                onChange={(event) => setPassword(event.target.value)}
                aria-invalid={password.length > 0 && !passwordValid}
              />
              <button
                type="button"
                className="btn btn-ghost"
                onClick={() => setShowPassword((value) => !value)}
              >
                {showPassword ? "Скрыть" : "Показать"}
              </button>
            </div>
          </label>

          <ul className="rules">
            {rules.map((rule) => {
              const passed = rule.test(password);
              return (
                <li key={rule.key} className={passed ? "rule rule-ok" : "rule"}>
                  <span className="rule-icon">{passed ? "✓" : "•"}</span>
                  {rule.label}
                </li>
              );
            })}
          </ul>

          <button type="submit" className="btn btn-primary btn-wide" disabled={pending}>
            {pending ? "Отправка…" : "Зарегистрироваться"}
          </button>
        </form>

        <p className="muted small">
          Уже есть аккаунт? <Link to="/login">Войти</Link>
        </p>
      </div>

      <aside className="stack">
        {success ? (
          <Alert kind="success" title={`HTTP 201 · ${success.message}`}>
            <p>
              Пользователь <strong>{success.user.login}</strong> создан (id={success.user.id}),
              назначена роль: {success.user.roles.join(", ")}.
            </p>
            <p className="muted small">
              Пароль сохранён только как Argon2id-хэш. В ответе API и в логах его нет.
            </p>
            <Link className="btn btn-primary" to="/login">
              Перейти к входу
            </Link>
          </Alert>
        ) : null}

        {error ? (
          <Alert kind="error" title={`HTTP ${error.status} · запрос отклонён`}>
            <ul className="error-list">
              {error.messages.map((message) => (
                <li key={message}>{message}</li>
              ))}
            </ul>
          </Alert>
        ) : null}

        {!success && !error ? (
          <Alert kind="info" title="Что проверяет backend">
            <ul className="error-list">
              <li>логин: 3–32 символа, только латиница, цифры, <code>._-</code></li>
              <li>пароль: 8+, заглавная, строчная, цифра, спецсимвол</li>
              <li>занятый логин → <code>409 Conflict</code></li>
              <li>ошибки валидации → <code>422</code> с текстом</li>
            </ul>
          </Alert>
        ) : null}
      </aside>
    </section>
  );
}
