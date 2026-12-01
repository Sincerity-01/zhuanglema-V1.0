export type Platform = "windows" | "macos" | "linux";

export interface InstallLog {
  runId: string;
  stream: "stdout" | "stderr";
  text: string;
}

export interface InstallDone {
  runId: string;
  code: number;
  elevated?: boolean;
}

export interface ZlmBridge {
  getPlatform(): Promise<{ platform: string; mapped: Platform; arch: string }>;
  getConfig(): Promise<{ apiBase: string }>;
  setConfig(patch: { apiBase?: string }): Promise<{ apiBase: string }>;
  openExternal(url: string): Promise<unknown>;
  runInstall(payload: { script: string; elevate?: boolean }): Promise<{
    ok: boolean;
    runId: string;
    elevated: boolean;
  }>;
  cancelInstall(runId: string): Promise<boolean>;
  onInstallLog(cb: (log: InstallLog) => void): () => void;
  onInstallDone(cb: (done: InstallDone) => void): () => void;
}

declare global {
  interface Window {
    zlm?: ZlmBridge;
  }
}

export const bridge: ZlmBridge | undefined = typeof window !== "undefined" ? window.zlm : undefined;

export function detectPlatformFromUA(): Platform {
  if (typeof navigator === "undefined") return "windows";
  const ua = navigator.userAgent.toLowerCase();
  if (ua.includes("mac")) return "macos";
  if (ua.includes("linux") && !ua.includes("android")) return "linux";
  return "windows";
}

export function platformEmoji(p: Platform): string {
  return p === "windows" ? "🪟" : p === "macos" ? "🍎" : "🐧";
}

export function platformLabel(p: Platform): string {
  return p === "windows" ? "Windows" : p === "macos" ? "macOS" : "Linux";
}
