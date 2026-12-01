import { useEffect, useState } from "react";
import {
  Activity,
  Boxes,
  CheckCircle2,
  FileText,
  Loader2,
  MessageSquare,
  Sparkles,
  TrendingUp,
  XCircle,
} from "lucide-react";
import { api, ApiError, PLATFORM_EMOJI, PLATFORM_LABEL, type Stats } from "@/lib/api";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import { useToast } from "@/components/ui/toast";

function Stat({
  icon,
  label,
  value,
  hint,
  tone,
}: {
  icon: React.ReactNode;
  label: string;
  value: number | string;
  hint?: string;
  tone: string;
}) {
  return (
    <Card className="overflow-hidden">
      <CardContent className="flex items-center gap-4 p-5">
        <div className={`flex h-12 w-12 items-center justify-center rounded-2xl text-white ${tone}`}>
          {icon}
        </div>
        <div>
          <div className="text-2xl font-black leading-none">{value}</div>
          <div className="mt-1 text-xs font-medium text-muted-foreground">{label}</div>
          {hint && <div className="text-[11px] text-muted-foreground/70">{hint}</div>}
        </div>
      </CardContent>
    </Card>
  );
}

export function Dashboard({ onAuthLost }: { onAuthLost: () => void }) {
  const [stats, setStats] = useState<Stats | null>(null);
  const [loading, setLoading] = useState(true);
  const toast = useToast();

  useEffect(() => {
    api
      .stats()
      .then(setStats)
      .catch((err) => {
        if (err instanceof ApiError && err.status === 401) onAuthLost();
        else toast("error", "统计数据加载失败");
      })
      .finally(() => setLoading(false));
  }, [onAuthLost, toast]);

  if (loading) {
    return (
      <div className="flex h-64 items-center justify-center text-muted-foreground">
        <Loader2 className="mr-2 h-5 w-5 animate-spin" /> 正在汇总数据...
      </div>
    );
  }
  if (!stats) return null;

  const t = stats.totals;
  const maxSoftware = Math.max(1, ...stats.by_software.map((s) => s.generate_count));
  const maxPlatform = Math.max(1, ...stats.by_platform.map((p) => p.count));
  const validCount = stats.ratings.find((r) => r.rating === "valid")?.count || 0;
  const invalidCount = stats.ratings.find((r) => r.rating === "invalid")?.count || 0;

  return (
    <div className="space-y-6 animate-fade-up">
      <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
        <Stat icon={<Boxes className="h-6 w-6" />} label="收录软件" value={t.software_count} tone="bg-gradient-to-br from-pink-500 to-rose-500" />
        <Stat icon={<FileText className="h-6 w-6" />} label="安装方案" value={t.plan_count} tone="bg-gradient-to-br from-indigo-500 to-blue-500" />
        <Stat icon={<Sparkles className="h-6 w-6" />} label="方案生成次数" value={t.generate_count} hint={`解析 ${t.resolve_count} 次`} tone="bg-gradient-to-br from-amber-400 to-orange-500" />
        <Stat icon={<MessageSquare className="h-6 w-6" />} label="待处理反馈" value={t.pending_feedback} hint={`共 ${t.feedback_count} 条`} tone="bg-gradient-to-br from-emerald-500 to-teal-500" />
      </div>

      <div className="grid gap-6 lg:grid-cols-3">
        <Card className="lg:col-span-2">
          <CardHeader className="flex-row items-center justify-between">
            <CardTitle className="flex items-center gap-2">
              <TrendingUp className="h-5 w-5 text-primary" /> 最常被安装的软件
            </CardTitle>
            <Badge variant="secondary">按生成次数</Badge>
          </CardHeader>
          <CardContent className="space-y-3">
            {stats.by_software.slice(0, 8).map((s) => (
              <div key={s.id} className="flex items-center gap-3">
                <div className="w-32 shrink-0 truncate text-sm font-medium">{s.name}</div>
                <div className="h-2.5 flex-1 overflow-hidden rounded-full bg-muted">
                  <div
                    className="h-full rounded-full bg-gradient-to-r from-pink-400 to-indigo-400"
                    style={{ width: `${(s.generate_count / maxSoftware) * 100}%` }}
                  />
                </div>
                <div className="w-20 shrink-0 text-right text-xs text-muted-foreground">
                  <span className="font-bold text-foreground">{s.generate_count}</span> 次生成
                </div>
              </div>
            ))}
            {stats.by_software.length === 0 && (
              <p className="py-6 text-center text-sm text-muted-foreground">还没有数据，去生成第一个方案吧。</p>
            )}
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <CardTitle className="flex items-center gap-2">
              <Activity className="h-5 w-5 text-primary" /> 平台分布
            </CardTitle>
          </CardHeader>
          <CardContent className="space-y-4">
            {stats.by_platform.map((p) => (
              <div key={p.platform}>
                <div className="mb-1 flex items-center justify-between text-sm">
                  <span className="font-medium">
                    {PLATFORM_EMOJI[p.platform] || "💻"} {PLATFORM_LABEL[p.platform] || p.platform}
                  </span>
                  <span className="text-muted-foreground">{p.count}</span>
                </div>
                <div className="h-2 overflow-hidden rounded-full bg-muted">
                  <div className="h-full rounded-full bg-primary" style={{ width: `${(p.count / maxPlatform) * 100}%` }} />
                </div>
              </div>
            ))}
            {stats.by_platform.length === 0 && <p className="text-sm text-muted-foreground">暂无数据</p>}

            <div className="mt-2 grid grid-cols-2 gap-2 border-t border-border/60 pt-4">
              <div className="rounded-2xl bg-emerald-50 px-3 py-2 text-center">
                <CheckCircle2 className="mx-auto h-4 w-4 text-emerald-600" />
                <div className="text-lg font-black text-emerald-700">{validCount}</div>
                <div className="text-[11px] text-emerald-700/70">标记有效</div>
              </div>
              <div className="rounded-2xl bg-rose-50 px-3 py-2 text-center">
                <XCircle className="mx-auto h-4 w-4 text-rose-600" />
                <div className="text-lg font-black text-rose-700">{invalidCount}</div>
                <div className="text-[11px] text-rose-700/70">标记无效</div>
              </div>
            </div>
          </CardContent>
        </Card>
      </div>

      <Card>
        <CardHeader>
          <CardTitle>最近动态</CardTitle>
        </CardHeader>
        <CardContent>
          <div className="space-y-2">
            {stats.recent_events.map((e) => (
              <div key={e.id} className="flex flex-wrap items-center gap-2 rounded-xl bg-muted/50 px-3 py-2 text-sm">
                <Badge variant={e.kind === "generate" ? "default" : "secondary"}>
                  {e.kind === "generate" ? "生成方案" : "解析软件"}
                </Badge>
                <span className="font-medium">{e.software_name || "未知软件"}</span>
                {e.version && <span className="text-muted-foreground">{e.version}</span>}
                {e.platform && <span className="text-muted-foreground">{PLATFORM_LABEL[e.platform] || e.platform}</span>}
                <span className="ml-auto text-xs text-muted-foreground">{e.created_at}</span>
              </div>
            ))}
            {stats.recent_events.length === 0 && <p className="text-sm text-muted-foreground">暂无动态</p>}
          </div>
        </CardContent>
      </Card>
    </div>
  );
}
