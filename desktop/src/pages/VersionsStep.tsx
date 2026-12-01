import { ArrowLeft, Check, ExternalLink, RefreshCw, Sparkles } from "lucide-react";
import type { ResolveResult } from "@/lib/api";
import { bridge, platformEmoji, platformLabel, type Platform } from "@/lib/bridge";
import { Button } from "@/components/ui/button";
import { Badge } from "@/components/ui/badge";
import { Spinner } from "@/components/ui/spinner";
import { cn } from "@/lib/utils";

const PLATFORMS: Platform[] = ["windows", "macos", "linux"];

interface Props {
  result: ResolveResult;
  platform: Platform;
  onPlatformChange: (p: Platform) => void;
  selectedVersion: string;
  onSelectVersion: (v: string) => void;
  onGenerate: () => void;
  onBack: () => void;
  onRefresh: () => void;
  generating: boolean;
  refreshing: boolean;
}

export function VersionsStep({
  result,
  platform,
  onPlatformChange,
  selectedVersion,
  onSelectVersion,
  onGenerate,
  onBack,
  onRefresh,
  generating,
  refreshing,
}: Props) {
  const { software, versions, source, cached } = result;
  const official = software.download_urls?.[platform] || software.official_url;

  return (
    <div className="mx-auto max-w-4xl animate-fade-up">
      <button onClick={onBack} className="mb-4 inline-flex items-center gap-1 text-sm font-semibold text-muted-foreground hover:text-foreground">
        <ArrowLeft className="h-4 w-4" /> 换个软件
      </button>

      <div className="flex flex-wrap items-center gap-4 apple-card p-6">
        <div className="flex h-14 w-14 items-center justify-center rounded-2xl bg-foreground text-2xl font-black text-white">
          {software.name.slice(0, 1).toUpperCase()}
        </div>
        <div className="min-w-0 flex-1">
          <div className="flex items-center gap-2">
            <h2 className="truncate text-2xl font-black">{software.name}</h2>
            <Badge variant="secondary">{software.category || "其他"}</Badge>
          </div>
          <div className="mt-0.5 text-sm text-muted-foreground">
            版本来源：{source} {cached ? "· 缓存命中" : "· 刚刚获取"}
          </div>
        </div>
        {official && (
          <Button variant="outline" onClick={() => (bridge ? bridge.openExternal(official) : window.open(official))}>
            <ExternalLink className="h-4 w-4" /> 官网
          </Button>
        )}
      </div>

      <div className="mt-5 rounded-3xl border border-white/70 bg-white/80 p-5 shadow-soft">
        <div className="mb-2 flex items-center justify-between">
          <h3 className="font-bold">先选个平台</h3>
          <span className="text-xs text-muted-foreground">已自动检测当前系统</span>
        </div>
        <div className="grid max-w-md grid-cols-3 gap-2 rounded-2xl bg-muted p-1">
          {PLATFORMS.map((p) => {
            const supported = software.platforms.includes(p);
            return (
              <button
                key={p}
                disabled={!supported}
                onClick={() => onPlatformChange(p)}
                className={cn(
                  "rounded-xl px-3 py-2 text-sm font-bold transition-all",
                  platform === p ? "bg-white text-primary shadow-sm" : "text-muted-foreground hover:text-foreground",
                  !supported && "cursor-not-allowed opacity-40 hover:text-muted-foreground",
                )}
                title={supported ? "" : "该软件暂不支持此平台"}
              >
                {platformEmoji(p)} {platformLabel(p)}
                {platform === p && <Check className="ml-1 inline h-3.5 w-3.5" />}
              </button>
            );
          })}
        </div>
      </div>

      <div className="mt-5 rounded-3xl border border-white/70 bg-white/80 p-5 shadow-soft">
        <div className="mb-3 flex items-center justify-between">
          <h3 className="font-bold">
            再挑个版本 <span className="text-sm font-normal text-muted-foreground">（默认最新稳定版）</span>
          </h3>
          <Button variant="ghost" size="sm" onClick={onRefresh} disabled={refreshing}>
            {refreshing ? <Spinner className="h-3.5 w-3.5" /> : <RefreshCw className="h-3.5 w-3.5" />} 刷新版本
          </Button>
        </div>

        {versions.length === 0 ? (
          <p className="py-8 text-center text-sm text-muted-foreground">暂未拿到版本列表，直接生成最新版方案也可以。</p>
        ) : (
          <div className="grid gap-2.5 sm:grid-cols-2 lg:grid-cols-3">
            {versions.map((v) => {
              const active = selectedVersion === v.version;
              return (
                <button
                  key={v.version}
                  onClick={() => onSelectVersion(v.version)}
                  className={cn(
                    "group relative rounded-2xl border-2 p-3.5 text-left transition-all hover:-translate-y-0.5",
                    active ? "border-primary bg-primary/5" : "border-border bg-white hover:border-primary/40 hover:bg-secondary",
                  )}
                >
                  <div className="flex items-center justify-between gap-2">
                    <span className="font-mono text-base font-bold">{v.version}</span>
                    {active && (
                      <span className="flex h-5 w-5 items-center justify-center rounded-full bg-primary text-white">
                        <Check className="h-3 w-3" />
                      </span>
                    )}
                  </div>
                  <div className="mt-1 flex flex-wrap items-center gap-1.5">
                    {v.is_latest && <Badge variant="warning">最新</Badge>}
                    {v.label && <Badge variant="secondary">{v.label}</Badge>}
                    {v.source && !v.is_latest && <span className="text-[11px] text-muted-foreground">{v.source}</span>}
                  </div>
                  {v.released_at && (
                    <div className="mt-1 text-[11px] text-muted-foreground">发布于 {v.released_at.slice(0, 10)}</div>
                  )}
                </button>
              );
            })}
          </div>
        )}
      </div>

      <div className="sticky bottom-4 mt-5 flex items-center justify-between gap-3 apple-card p-3 shadow-md backdrop-blur">
        <div className="pl-2 text-sm text-muted-foreground">
          已选 <span className="font-mono font-bold text-foreground">{selectedVersion || "latest"}</span> · {platformEmoji(platform)} {platformLabel(platform)}
        </div>
        <Button size="lg" onClick={onGenerate} disabled={generating} className="shrink-0">
          {generating ? <Spinner className="h-4 w-4" /> : <Sparkles className="h-4 w-4" />}
          {generating ? "AI 正在写方案..." : "生成安装方案"}
        </Button>
      </div>
    </div>
  );
}
