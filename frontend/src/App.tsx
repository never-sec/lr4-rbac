import { Link, NavLink, Navigate, Route, Routes, useLocation } from "react-router-dom";

import { useAuth } from "./auth";
import { RoleBadge } from "./components/ui";
import AdminPage from "./pages/AdminPage";
import DashboardPage from "./pages/DashboardPage";
import LoginPage from "./pages/LoginPage";
import RegisterPage from "./pages/RegisterPage";
import RolesPage from "./pages/RolesPage";

function NavBar() {
  const { user, logout } = useAuth();
  return (
    <header className="topbar">
      <div className="topbar-inner">
        <Link to="/" className="brand">
          <span className="brand-mark">ЛР4</span>
          <span className="brand-text">
            Регистрация и ролевая модель доступа
            <small>PostgreSQL · FastAPI · React · Argon2id</small>
          </span>
        </Link>

        <nav className="nav">
          <NavLink to="/register" className={({ isActive }) => (isActive ? "nav-link active" : "nav-link")}>
            Регистрация
          </NavLink>
          <NavLink to="/roles" className={({ isActive }) => (isActive ? "nav-link active" : "nav-link")}>
            Роли и права
          </NavLink>
          <NavLink to="/" end className={({ isActive }) => (isActive ? "nav-link active" : "nav-link")}>
            Рабочий стол
          </NavLink>
          <NavLink to="/admin" className={({ isActive }) => (isActive ? "nav-link active" : "nav-link")}>
            Пользователи
          </NavLink>
        </nav>

        <div className="topbar-user">
          {user ? (
            <>
              <span className="topbar-login">{user.login}</span>
              {user.roles.map((role) => (
                <RoleBadge key={role} role={role} />
              ))}
              <button type="button" className="btn btn-ghost" onClick={logout}>
                Выйти
              </button>
            </>
          ) : (
            <Link className="btn btn-primary" to="/login">
              Войти
            </Link>
          )}
        </div>
      </div>
    </header>
  );
}

function RequireAuth({ children }: { children: JSX.Element }) {
  const { user, loading } = useAuth();
  const location = useLocation();

  if (loading) {
    return <p className="muted">Загрузка профиля…</p>;
  }
  if (!user) {
    return <Navigate to="/login" replace state={{ from: location.pathname }} />;
  }
  return children;
}

export default function App() {
  return (
    <>
      <NavBar />
      <main className="page">
        <Routes>
          <Route path="/register" element={<RegisterPage />} />
          <Route path="/login" element={<LoginPage />} />
          <Route
            path="/"
            element={
              <RequireAuth>
                <DashboardPage />
              </RequireAuth>
            }
          />
          <Route
            path="/roles"
            element={
              <RequireAuth>
                <RolesPage />
              </RequireAuth>
            }
          />
          <Route
            path="/admin"
            element={
              <RequireAuth>
                <AdminPage />
              </RequireAuth>
            }
          />
          <Route path="*" element={<Navigate to="/" replace />} />
        </Routes>
      </main>
      <footer className="footer">
        Учебный проект по лабораторной работе №4, вариант 3 — ролевая модель доступа (RBAC).
      </footer>
    </>
  );
}
