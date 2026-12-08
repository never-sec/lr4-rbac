export type User = {
  id: number;
  login: string;
  created_at: string;
  roles: string[];
  permissions: string[];
};

export type Role = {
  name: string;
  description: string;
  permissions: string[];
};

export type Permission = {
  code: string;
  description: string;
};

export type DocumentItem = {
  id: number;
  title: string;
  body: string;
  owner_id: number;
  owner_login: string;
  created_at: string;
  updated_at: string;
};

export type TokenResponse = {
  access_token: string;
  token_type: string;
  expires_in: number;
  user: User;
};

export type RegisterResponse = {
  message: string;
  user: User;
};

const API_BASE = (import.meta.env.VITE_API_BASE as string | undefined) ?? "/api";
const TOKEN_KEY = "lr4-rbac-token";

export function getToken(): string | null {
  return localStorage.getItem(TOKEN_KEY);
}

export function setToken(token: string | null): void {
  if (token === null) {
    localStorage.removeItem(TOKEN_KEY);
  } else {
    localStorage.setItem(TOKEN_KEY, token);
  }
}

export class ApiError extends Error {
  status: number;
  details: string[];

  constructor(status: number, message: string, details: string[] = []) {
    super(message);
    this.name = "ApiError";
    this.status = status;
    this.details = details.length > 0 ? details : [message];
  }
}

function parseDetails(payload: unknown): string[] {
  if (!payload || typeof payload !== "object") {
    return [];
  }
  const data = payload as Record<string, unknown>;
  if (typeof data.detail === "string") {
    return [data.detail];
  }
  if (Array.isArray(data.detail)) {
    return data.detail.map((item) => {
      const error = item as Record<string, unknown>;
      const loc = Array.isArray(error.loc) ? String(error.loc[error.loc.length - 1]) : "";
      const raw = typeof error.msg === "string" ? error.msg : "Ошибка валидации";
      // Pydantic добавляет префикс "Value error, " — убираем его для читаемости.
      const msg = raw.replace(/^Value error,\s*/, "");
      return loc ? `${loc}: ${msg}` : msg;
    });
  }
  if (typeof data.message === "string") {
    return [data.message];
  }
  return [];
}

async function request<T>(path: string, init: RequestInit = {}, withAuth = true): Promise<T> {
  const headers = new Headers(init.headers);
  headers.set("Content-Type", "application/json");
  if (withAuth) {
    const token = getToken();
    if (token) {
      headers.set("Authorization", `Bearer ${token}`);
    }
  }

  let response: Response;
  try {
    response = await fetch(`${API_BASE}${path}`, { ...init, headers });
  } catch {
    throw new ApiError(0, "Сервер недоступен: проверьте, что backend запущен");
  }

  if (response.status === 204) {
    return undefined as T;
  }

  const payload: unknown = await response.json().catch(() => null);
  if (!response.ok) {
    const details = parseDetails(payload);
    throw new ApiError(response.status, details[0] ?? `HTTP ${response.status}`, details);
  }
  return payload as T;
}

export const api = {
  register(login: string, password: string): Promise<RegisterResponse> {
    return request<RegisterResponse>(
      "/register",
      { method: "POST", body: JSON.stringify({ login, password }) },
      false,
    );
  },

  login(login: string, password: string): Promise<TokenResponse> {
    return request<TokenResponse>(
      "/login",
      { method: "POST", body: JSON.stringify({ login, password }) },
      false,
    );
  },

  me(): Promise<User> {
    return request<User>("/me");
  },

  roles(): Promise<Role[]> {
    return request<Role[]>("/roles");
  },

  permissions(): Promise<Permission[]> {
    return request<Permission[]>("/roles/permissions");
  },

  documents: {
    list(): Promise<DocumentItem[]> {
      return request<DocumentItem[]>("/documents");
    },
    create(title: string, body: string): Promise<DocumentItem> {
      return request<DocumentItem>("/documents", {
        method: "POST",
        body: JSON.stringify({ title, body }),
      });
    },
    update(id: number, title: string, body: string): Promise<DocumentItem> {
      return request<DocumentItem>(`/documents/${id}`, {
        method: "PATCH",
        body: JSON.stringify({ title, body }),
      });
    },
    remove(id: number): Promise<void> {
      return request<void>(`/documents/${id}`, { method: "DELETE" });
    },
  },

  admin: {
    users(): Promise<User[]> {
      return request<User[]>("/admin/users");
    },
    setRoles(userId: number, roles: string[]): Promise<User> {
      return request<User>(`/admin/users/${userId}/roles`, {
        method: "POST",
        body: JSON.stringify({ roles }),
      });
    },
  },
};
