const API_BASE = (import.meta.env.VITE_API_BASE as string | undefined) ?? "";
const TOKEN_KEY = "zlm_admin_token";

export class ApiError extends Error {
  status: number;
  constructor(status: number, message: string) {
    super(message);
    this.status = status;
  }
}

export function getToken(): string {
  return localStorage.getItem(TOKEN_KEY) || "";
}

export function setToken(token: string) {
  if (token) localStorage.setItem(TOKEN_KEY, token);
  else localStorage.removeItem(TOKEN_KEY);
}

async function request<T>(path: string, options: RequestInit = {}): Promise<T> {
  const headers = new Headers(options.headers);
  headers.set("Content-Type", "application/json");
  const token = getToken();
  if (token) headers.set("Authorization", `Bearer ${token}`);

  const resp = await fetch(`${API_BASE}${path}`, { ...options, headers });
  const text = await resp.text();
  let data: any = null;
  try {
    data = text ? JSON.parse(text) : null;
  } catch {
    data = text;
  }
  if (!resp.ok) {
    if (resp.status === 401) setToken("");
    const detail =
      (data && (data.detail || data.message)) || `请求失败（${resp.status}）`;
    throw new ApiError(resp.status, typeof detail === "string" ? detail : JSON.stringify(detail));
  }
  return data as T;
}

export interface Plan {
  id: number;
  software_id: number;
  software_name: string;
  version: string;
  platform: string;
  platform_label: string;
  markdown: string;
  script: string;
  script_type: string;
  install_method: string;
  official_url: string;
  generated_by: string;
  model: string;
  created_at: string;
  updated_at: string;
}

export interface Feedback {
  id: number;
  plan_id: number | null;
  software_id: number | null;
  software_name: string | null;
  plan_version: string | null;
  plan_platform: string | null;
  rating: "valid" | "invalid";
  comment: string;
  resolved: number;
  created_at: string;
}

export interface Stats {
  totals: {
    software_count: number;
    plan_count: number;
    feedback_count: number;
    pending_feedback: number;
    generate_count: number;
    resolve_count: number;
  };
  by_software: { id: number; name: string; slug: string; generate_count: number; resolve_count: number }[];
  by_platform: { platform: string; count: number }[];
  by_version: { software_name: string; version: string; platform: string; count: number }[];
  ratings: { rating: string; count: number }[];
  recent_events: {
    id: number;
    software_name: string | null;
    version: string;
    platform: string;
    kind: string;
    created_at: string;
  }[];
}

export interface Software {
  id: number;
  slug: string;
  name: string;
  category: string;
  platforms: string[];
  install_method: string;
}

export const api = {
  login: (password: string) =>
    request<{ token: string; expires_in_hours: number }>("/api/admin/login", {
      method: "POST",
      body: JSON.stringify({ password }),
    }),
  health: () => request<any>("/api/health"),
  stats: () => request<Stats>("/api/admin/stats"),
  plans: () => request<{ items: Plan[] }>("/api/admin/plans"),
  updatePlan: (id: number, markdown: string) =>
    request<{ plan: Plan }>(`/api/admin/plans/${id}`, {
      method: "PUT",
      body: JSON.stringify({ markdown }),
    }),
  deletePlan: (id: number) =>
    request<{ ok: boolean }>(`/api/admin/plans/${id}`, { method: "DELETE" }),
  regenerate: (id: number) =>
    request<{ plan: Plan }>(`/api/admin/plans/${id}/regenerate`, { method: "POST" }),
  feedback: () => request<{ items: Feedback[] }>("/api/admin/feedback"),
  resolveFeedback: (id: number, resolved: boolean) =>
    request<{ ok: boolean }>(`/api/admin/feedback/${id}`, {
      method: "PUT",
      body: JSON.stringify({ resolved }),
    }),
  software: () => request<{ items: Software[] }>("/api/admin/software"),
};

export const PLATFORM_LABEL: Record<string, string> = {
  windows: "Windows",
  macos: "macOS",
  linux: "Linux",
};

export const PLATFORM_EMOJI: Record<string, string> = {
  windows: "🪟",
  macos: "🍎",
  linux: "🐧",
};
