import type { Platform } from "./bridge";

let apiBase = "http://127.0.0.1:8000";

export function setApiBase(value: string) {
  const cleaned = (value || "").trim().replace(/\/+$/, "");
  apiBase = cleaned || "http://127.0.0.1:8000";
}
export function getApiBase() {
  return apiBase;
}

export class ApiError extends Error {
  status: number;
  constructor(status: number, message: string) {
    super(message);
    this.status = status;
  }
}

export interface AiStatus {
  configured: boolean;
  mode: string;
  model: string;
  endpoint: string;
  claude_sync?: { source?: string };
}

export interface HealthInfo {
  status: string;
  name: string;
  slogan: string;
  version: string;
  ai: AiStatus;
}

export interface Software {
  id: number;
  slug: string;
  name: string;
  category: string;
  aliases: string[];
  official_url: string;
  download_urls: Record<string, string>;
  install_method: string;
  platforms: Platform[];
  known_versions: string[];
}

export interface VersionInfo {
  version: string;
  label: string;
  is_latest: boolean;
  source: string;
  released_at: string;
}

export interface ResolveResult {
  software: Software;
  versions: VersionInfo[];
  source: string;
  cached: boolean;
  ai: AiStatus;
}

export interface Plan {
  id: number;
  software_id: number;
  software_name: string;
  version: string;
  platform: Platform;
  platform_label: string;
  markdown: string;
  script: string;
  script_type: "powershell" | "bash";
  install_method: "script" | "official_link";
  official_url: string;
  generated_by: string;
  model: string;
  created_at: string;
  updated_at: string;
}

export interface GenerateResult {
  plan: Plan;
  software: Software;
  cached: boolean;
  ai_error?: string;
}

async function request<T>(path: string, init: RequestInit = {}, timeout = 120000): Promise<T> {
  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), timeout);
  try {
    const resp = await fetch(`${apiBase}${path}`, {
      ...init,
      headers: { "Content-Type": "application/json", ...(init.headers || {}) },
      signal: controller.signal,
    });
    const text = await resp.text();
    let data: any = null;
    try {
      data = text ? JSON.parse(text) : null;
    } catch {
      data = text;
    }
    if (!resp.ok) {
      const detail = data && (data.detail || data.message);
      throw new ApiError(resp.status, typeof detail === "string" ? detail : `请求失败（${resp.status}）`);
    }
    return data as T;
  } catch (err) {
    if (err instanceof ApiError) throw err;
    if ((err as Error).name === "AbortError") {
      throw new ApiError(0, "请求超时了，检查一下服务端是不是卡住了。");
    }
    throw new ApiError(0, "连不上服务端，确认 server 已经启动（默认 127.0.0.1:8000）。");
  } finally {
    clearTimeout(timer);
  }
}

export const api = {
  health: (timeout = 4000) => request<HealthInfo>("/api/health", {}, timeout),
  resolve: (query: string, platform?: Platform, refresh = false) =>
    request<ResolveResult>("/api/software/resolve", {
      method: "POST",
      body: JSON.stringify({ query, platform, refresh }),
    }),
  generate: (softwareId: number, version: string, platform: Platform, force = false) =>
    request<GenerateResult>("/api/plans/generate", {
      method: "POST",
      body: JSON.stringify({ software_id: softwareId, version, platform, force }),
    }),
  feedback: (planId: number, rating: "valid" | "invalid", comment: string) =>
    request<{ ok: boolean }>(`/api/plans/${planId}/feedback`, {
      method: "POST",
      body: JSON.stringify({ rating, comment }),
    }, 15000),
};
