import { useEffect, useMemo, useState } from "react";
import { CheckCircle2, Inbox, Loader2, ThumbsDown, ThumbsUp } from "lucide-react";
import { api, ApiError, PLATFORM_LABEL, type Feedback } from "@/lib/api";
import { Card, CardContent } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { Badge } from "@/components/ui/badge";
import { useToast } from "@/components/ui/toast";
import { cn } from "@/lib/utils";

type Filter = "all" | "pending" | "resolved";

export function FeedbackPage({ onAuthLost }: { onAuthLost: () => void }) {
  const [items, setItems] = useState<Feedback[]>([]);
  const [loading, setLoading] = useState(true);
  const [filter, setFilter] = useState<Filter>("all");
  const [busyId, setBusyId] = useState<number | null>(null);
  const toast = useToast();

  const handleErr = (err: unknown, fallback: string) => {
    if (err instanceof ApiError && err.status === 401) onAuthLost();
    else toast("error", err instanceof ApiError ? err.message : fallback);
  };

  useEffect(() => {
    api
      .feedback()
      .then((r) => setItems(r.items))
      .catch((err) => handleErr(err, "反馈加载失败"))
      .finally(() => setLoading(false));
  }, []);

  const filtered = useMemo(
    () =>
      items.filter((f) =>
        filter === "all" ? true : filter === "pending" ? !f.resolved : !!f.resolved,
      ),
    [items, filter],
  );

  async function toggle(f: Feedback) {
    setBusyId(f.id);
    try {
      const next = !f.resolved;
      await api.resolveFeedback(f.id, next);
      setItems((prev) => prev.map((x) => (x.id === f.id ? { ...x, resolved: next ? 1 : 0 } : x)));
      toast("success", next ? "已标记为已处理" : "已恢复为待处理");
    } catch (err) {
      handleErr(err, "操作失败");
    } finally {
      setBusyId(null);
    }
  }

  const pending = items.filter((f) => !f.resolved).length;

  return (
    <div className="space-y-4 animate-fade-up">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="flex gap-1 rounded-full bg-muted p-1">
          {([
            ["all", `全部 ${items.length}`],
            ["pending", `待处理 ${pending}`],
            ["resolved", `已处理 ${items.length - pending}`],
          ] as [Filter, string][]).map(([key, label]) => (
            <button
              key={key}
              onClick={() => setFilter(key)}
              className={cn(
                "rounded-full px-4 py-1.5 text-sm font-semibold transition-colors",
                filter === key ? "bg-white text-foreground shadow-sm" : "text-muted-foreground hover:text-foreground",
              )}
            >
              {label}
            </button>
          ))}
        </div>
      </div>

      {loading ? (
        <div className="flex h-56 items-center justify-center text-muted-foreground">
          <Loader2 className="mr-2 h-5 w-5 animate-spin" /> 加载反馈中...
        </div>
      ) : filtered.length === 0 ? (
        <Card>
          <CardContent className="flex flex-col items-center gap-2 py-16 text-muted-foreground">
            <Inbox className="h-10 w-10 opacity-40" />
            <p>这里空空的，说明大家都装得挺顺利。</p>
          </CardContent>
        </Card>
      ) : (
        <div className="grid gap-4 md:grid-cols-2">
          {filtered.map((f) => (
            <Card key={f.id} className={cn("transition-opacity", f.resolved && "opacity-70")}>
              <CardContent className="space-y-3 p-5">
                <div className="flex items-center gap-2">
                  <Badge variant={f.rating === "valid" ? "success" : "danger"}>
                    {f.rating === "valid" ? <ThumbsUp className="h-3 w-3" /> : <ThumbsDown className="h-3 w-3" />}
                    {f.rating === "valid" ? "有效" : "无效"}
                  </Badge>
                  {f.software_name && <span className="font-semibold">{f.software_name}</span>}
                  {f.plan_version && (
                    <span className="text-xs text-muted-foreground">
                      {f.plan_version}
                      {f.plan_platform ? ` · ${PLATFORM_LABEL[f.plan_platform] || f.plan_platform}` : ""}
                    </span>
                  )}
                  <span className="ml-auto text-xs text-muted-foreground">{f.created_at}</span>
                </div>
                <p className="min-h-[2.5rem] whitespace-pre-wrap text-sm text-foreground/80">
                  {f.comment || <span className="italic text-muted-foreground">（没有填写文字反馈）</span>}
                </p>
                <div className="flex items-center justify-between border-t border-border/50 pt-3">
                  <span className="text-xs text-muted-foreground">反馈 #{f.id}</span>
                  <Button
                    size="sm"
                    variant={f.resolved ? "outline" : "secondary"}
                    disabled={busyId === f.id}
                    onClick={() => toggle(f)}
                  >
                    {busyId === f.id ? (
                      <Loader2 className="h-3.5 w-3.5 animate-spin" />
                    ) : (
                      <CheckCircle2 className="h-3.5 w-3.5" />
                    )}
                    {f.resolved ? "标记为待处理" : "标记已处理"}
                  </Button>
                </div>
              </CardContent>
            </Card>
          ))}
        </div>
      )}
    </div>
  );
}
