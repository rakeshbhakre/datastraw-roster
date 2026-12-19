"use client";

const BASE = ""; // proxied via next.config.js rewrites → backend

export function getToken(): string | null {
  if (typeof window === "undefined") return null;
  return localStorage.getItem("roster_token");
}

export function setToken(t: string | null) {
  if (typeof window === "undefined") return;
  if (t) localStorage.setItem("roster_token", t);
  else localStorage.removeItem("roster_token");
}

export function getUser(): { email: string; role: string; full_name: string } | null {
  if (typeof window === "undefined") return null;
  const raw = localStorage.getItem("roster_user");
  return raw ? JSON.parse(raw) : null;
}

export function setUser(u: unknown) {
  if (typeof window === "undefined") return;
  if (u) localStorage.setItem("roster_user", JSON.stringify(u));
  else localStorage.removeItem("roster_user");
}

export class ApiError extends Error {
  status: number;
  detail: string;
  constructor(status: number, detail: string) {
    super(detail);
    this.status = status;
    this.detail = detail;
  }
}

export async function api<T = any>(
  path: string,
  opts: { method?: string; body?: unknown } = {}
): Promise<T> {
  const headers: Record<string, string> = { "Content-Type": "application/json" };
  const tok = getToken();
  if (tok) headers["Authorization"] = `Bearer ${tok}`;
  const res = await fetch(`${BASE}/api${path}`, {
    method: opts.method || "GET",
    headers,
    body: opts.body !== undefined ? JSON.stringify(opts.body) : undefined,
  });
  if (res.status === 401 && typeof window !== "undefined" && !path.includes("/auth/login")) {
    setToken(null);
    setUser(null);
    window.location.href = "/login";
  }
  const ct = res.headers.get("content-type") || "";
  let data = ct.includes("application/json") ? await res.json() : await res.text();
  // Paginated list responses ({total, items}) are unwrapped to plain arrays —
  // every current caller consumes lists directly.
  if (data && typeof data === "object" && !Array.isArray(data) &&
      Array.isArray((data as any).items) && typeof (data as any).total === "number") {
    data = (data as any).items;
  }
  if (!res.ok) {
    let detail = "";
    if (typeof data === "object" && data?.detail) {
      detail =
        typeof data.detail === "string"
          ? data.detail
          : (data.detail as any[]).map((d) => `${d.loc?.join(".")}: ${d.msg}`).join("; ");
    } else if (typeof data === "string") detail = data.slice(0, 300);
    throw new ApiError(res.status, detail || `Request failed (${res.status})`);
  }
  return data as T;
}

export async function downloadFile(path: string, filename: string): Promise<void> {
  const headers: Record<string, string> = {};
  const tok = getToken();
  if (tok) headers["Authorization"] = `Bearer ${tok}`;
  const res = await fetch(`${BASE}/api${path}`, { headers });
  if (!res.ok) {
    const txt = await res.text();
    throw new ApiError(res.status, txt.slice(0, 300));
  }
  const blob = await res.blob();
  const url = URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = url;
  a.download = filename;
  a.click();
  URL.revokeObjectURL(url);
}
