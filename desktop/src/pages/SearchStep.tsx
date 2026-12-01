import { Search, ShieldCheck, Sparkles, SquareTerminal, WifiOff, Zap } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Spinner } from "@/components/ui/spinner";
import { platformEmoji, platformLabel, type Platform } from "@/lib/bridge";

const EXAMPLES = ["MySQL", "Node.js", "Python", "JDK 21", "Docker", "Redis", "Git", "VS Code", "我想装 PostgreSQL", "Rust"];

interface Props {
  query: string;
  setQuery: (v: string) => void;
  onSearch: (q: string) => void;
  resolving: boolean;
  online: boolean | null;
  aiMode: string;
  platform: Platform;
}

export function SearchStep({ query, setQuery, onSearch, resolving, online, aiMode, platform }: Props) {
  const submit = () => {
    if (query.trim() && !resolving) onSearch(query.trim());
  };

  return (
    <div className="relative mx-auto max-w-3xl text-center animate-fade-up">
      <div className="inline-flex items-center gap-2 rounded-lg border border-white/80 bg-white/80 px-3.5 py-1 text-xs font-semibold text-primary shadow-sm">
        <Sparkles className="h-3.5 w-3.5" />
        AI 帮你把环境装明白
      </div>

      <h1 className="mt-6 text-5xl sm:text-6xl font-black tracking-tight text-foreground leading-tight">
        今天你{" "}
        <span className="text-primary">装了吗？</span>
      </h1>
      <p className="mx-auto mt-4 max-w-xl text-base text-foreground/60">
        输入软件名，或者直接说「我想装 MySQL」。选个版本，拿走安装方案，
        点一下就能装。
      </p>

      <div className="mx-auto mt-10 max-w-2xl">
        <div className="flex items-center gap-2 rounded-xl border border-white/80 bg-white px-3 shadow-sm">
          <Search className="ml-2 h-5 w-5 shrink-0 text-secondary-foreground" />
          <input
            autoFocus
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            onKeyDown={(e) => e.key === "Enter" && submit()}
            placeholder="比如：我想装 MySQL、Node.js 22、Docker..."
            className="h-11 flex-1 bg-transparent text-base outline-none placeholder:text-muted-foreground/60"
          />
          <Button size="lg" className="h-11 shrink-0 px-6" onClick={submit} disabled={resolving || !query.trim()}>
            {resolving ? <Spinner className="h-4 w-4" /> : "帮我找"}
          </Button>
        </div>
        <div className="mt-2 text-xs text-muted-foreground">按 Enter 直接开搜 · 当前平台 {platformEmoji(platform)} {platformLabel(platform)}</div>
      </div>

      <div className="mx-auto mt-6 flex max-w-2xl flex-wrap justify-center gap-2">
        {EXAMPLES.map((ex) => (
          <button
            key={ex}
            disabled={resolving}
            onClick={() => {
              setQuery(ex);
              onSearch(ex);
            }}
            className="rounded-lg border border-border bg-white px-4 py-1.5 text-sm font-semibold text-foreground/80 transition-colors hover:bg-secondary hover:border-primary/30 disabled:opacity-50"
          >
            {ex}
          </button>
        ))}
      </div>

      {online === false && (
        <div className="mx-auto mt-8 flex max-w-2xl items-start gap-3 rounded-2xl border border-amber-200 bg-amber-50 px-5 py-4 text-left text-sm text-amber-800">
          <WifiOff className="mt-0.5 h-5 w-5 shrink-0" />
          <div>
            <p className="font-bold">还没连上服务端</p>
            <p className="mt-0.5 text-amber-700">
              先在 <code className="rounded bg-white/70 px-1">server</code> 目录启动服务：
              <code className="ml-1 rounded bg-white/70 px-1">.venv\Scripts\python run.py</code>，
              然后点右上角设置检查地址。
            </p>
          </div>
        </div>
      )}

      <div className="mt-12 grid gap-4 sm:grid-cols-3">
        {[
          { icon: <Zap className="h-5 w-5" />, title: "版本自动找", desc: "缓存 + npm/PyPI/GitHub 等多源" },
          { icon: <SquareTerminal className="h-5 w-5" />, title: "脚本带注释", desc: "环境变量、验证、FAQ 全都有" },
          { icon: <ShieldCheck className="h-5 w-5" />, title: "一键执行", desc: "实时日志，权限问题也能处理" },
        ].map((f) => (
          <div key={f.title} className="apple-card apple-card-hover p-5 text-left">
            <div className="flex h-10 w-10 items-center justify-center rounded-xl bg-secondary text-primary">{f.icon}</div>
            <div className="mt-2 font-bold">{f.title}</div>
            <div className="text-xs text-muted-foreground">{f.desc}</div>
          </div>
        ))}
      </div>

      <div className="mt-6 text-xs text-muted-foreground">
        {online ? `服务端在线 · AI：${aiMode === "ai" ? "已连接" : "规则引擎兜底"}` : "连接状态检测中..."}
      </div>
    </div>
  );
}
