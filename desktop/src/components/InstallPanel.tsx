import * as React from "react";
import { CheckCircle2, Copy, ShieldAlert, Square, SquareTerminal, X, XCircle } from "lucide-react";
import { Button } from "@/components/ui/button";
import { cn, copyText } from "@/lib/utils";

export type InstallStatus = "idle" | "running" | "done" | "error";
export interface LogLine {
  stream: "stdout" | "stderr";
  text: string;
}

interface Props {
  open: boolean;
  onClose: () => void;
  logs: LogLine[];
  status: InstallStatus;
  exitCode: number | null;
  elevated: boolean;
  title: string;
  canElevate: boolean;
  onCancel: () => void;
  onElevate: () => void;
}

export function InstallPanel({
  open,
  onClose,
  logs,
  status,
  exitCode,
  elevated,
  title,
  canElevate,
  onCancel,
  onElevate,
}: Props) {
  const endRef = React.useRef<HTMLDivElement>(null);
  React.useEffect(() => {
    if (open) endRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [logs, open]);

  if (!open) return null;

  const success = status === "done" && exitCode === 0;

  return (
    <div className="fixed inset-0 z-50 flex justify-end bg-slate-900/25 backdrop-blur-[2px]">
      <div className="absolute inset-0" onClick={status === "running" ? undefined : onClose} />
      <aside className="relative z-10 flex h-full w-full max-w-[560px] flex-col bg-slate-950 text-slate-100 shadow-2xl animate-fade-up">
        <div className="flex items-center justify-between border-b border-white/10 px-5 py-4">
          <div className="flex items-center gap-2.5">
            <span className="flex h-9 w-9 items-center justify-center rounded-xl bg-white/10">
              <SquareTerminal className="h-5 w-5 text-emerald-400" />
            </span>
            <div>
              <div className="text-sm font-black">{title}</div>
              <div className="text-[11px] text-slate-400">
                {elevated ? "管理员权限" : "当前用户"} · 实时日志
              </div>
            </div>
          </div>
          <button
            onClick={onClose}
            disabled={status === "running"}
            className="rounded-full p-1.5 text-slate-400 hover:bg-white/10 hover:text-white disabled:opacity-40"
            aria-label="关闭"
          >
            <X className="h-4 w-4" />
          </button>
        </div>

        <div className="flex items-center gap-2 border-b border-white/10 px-5 py-2.5 text-xs">
          {status === "running" && (
            <span className="inline-flex items-center gap-2 text-sky-300">
              <span className="h-2 w-2 animate-pulse rounded-full bg-sky-400" /> 安装进行中...
            </span>
          )}
          {success && (
            <span className="inline-flex items-center gap-2 text-emerald-300">
              <CheckCircle2 className="h-4 w-4" /> 执行完成（退出码 0）
            </span>
          )}
          {status === "done" && !success && (
            <span className="inline-flex items-center gap-2 text-amber-300">
              <XCircle className="h-4 w-4" /> 执行结束，退出码 {exitCode}
            </span>
          )}
          {status === "error" && (
            <span className="inline-flex items-center gap-2 text-rose-300">
              <XCircle className="h-4 w-4" /> 启动失败
            </span>
          )}
          <Button
            variant="ghost"
            size="sm"
            className="ml-auto h-7 text-slate-300 hover:bg-white/10"
            onClick={() => copyText(logs.map((l) => l.text).join("\n"))}
          >
            <Copy className="h-3.5 w-3.5" /> 复制日志
          </Button>
        </div>

        <div className="scroll-thin flex-1 overflow-auto px-5 py-4">
          {logs.length === 0 ? (
            <div className="mt-10 text-center text-sm text-slate-500">
              <span className="animate-blink">▌</span> 等待输出...
            </div>
          ) : (
            logs.map((line, i) => (
              <div
                key={i}
                className={cn(
                  "terminal-line",
                  line.stream === "stderr" ? "text-rose-300" : "text-slate-200",
                )}
              >
                <span className="mr-2 select-none text-slate-600">›</span>
                {line.text}
              </div>
            ))
          )}
          {status === "running" && <div className="terminal-line mt-1 text-emerald-400 animate-blink">▌</div>}
          <div ref={endRef} />
        </div>

        <div className="flex items-center gap-2 border-t border-white/10 px-5 py-3">
          {status === "running" ? (
            <Button variant="destructive" onClick={onCancel} className="w-full">
              <Square className="h-4 w-4" /> 停止安装
            </Button>
          ) : (
            <>
              {canElevate && !success && (
                <Button variant="accent" onClick={onElevate} className="flex-1">
                  <ShieldAlert className="h-4 w-4" /> 以管理员身份重装
                </Button>
              )}
              <Button variant="dark" onClick={onClose} className="flex-1 border border-white/15">
                关闭面板
              </Button>
            </>
          )}
        </div>
      </aside>
    </div>
  );
}
