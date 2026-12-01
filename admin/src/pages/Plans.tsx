import { useEffect, useMemo, useState } from "react";
import { Loader2, Pencil, RefreshCw, Search, Trash2 } from "lucide-react";
import { api, ApiError, PLATFORM_EMOJI, PLATFORM_LABEL, type Plan } from "@/lib/api";
import { Card, CardContent } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Badge } from "@/components/ui/badge";
import { Dialog } from "@/components/ui/dialog";
import { Textarea } from "@/components/ui/textarea";
import { useToast } from "@/components/ui/toast";

export function Plans({ onAuthLost }: { onAuthLost: () => void }) {
  const [plans, setPlans] = useState<Plan[]>([]);
  const [loading, setLoading] = useState(true);
  const [query, setQuery] = useState("");
  const [platform, setPlatform] = useState("all");
  const [editing, setEditing] = useState<Plan | null>(null);
  const [draft, setDraft] = useState("");
  const [saving, setSaving] = useState(false);
  const [busyId, setBusyId] = useState<number | null>(null);
  const toast = useToast();

  const handleErr = (err: unknown, fallback: string) => {
    if (err instanceof ApiError && err.status === 401) onAuthLost();
    else toast("error", err instanceof ApiError ? err.message : fallback);
  };

  const load = () => {
    setLoading(true);
    api
      .plans()
      .then((r) => setPlans(r.items))
      .catch((err) => handleErr(err, "方案加载失败"))
      .finally(() => setLoading(false));
  };

  useEffect(load, []);

  const filtered = useMemo(
    () =>
      plans.filter((p) => {
        const q = query.trim().toLowerCase();
        const matchQ =
          !q ||
          p.software_name.toLowerCase().includes(q) ||
          p.version.toLowerCase().includes(q);
        const matchP = platform === "all" || p.platform === platform;
        return matchQ && matchP;
      }),
    [plans, query, platform],
  );

  function openEdit(plan: Plan) {
    setEditing(plan);
    setDraft(plan.markdown);
  }

  async function save() {
    if (!editing) return;
    setSaving(true);
    try {
      const r = await api.updatePlan(editing.id, draft);
      setPlans((prev) => prev.map((p) => (p.id === r.plan.id ? r.plan : p)));
      toast("success", "方案已保存");
      setEditing(null);
    } catch (err) {
      handleErr(err, "保存失败");
    } finally {
      setSaving(false);
    }
  }

  async function regenerate(plan: Plan) {
    setBusyId(plan.id);
    try {
      const r = await api.regenerate(plan.id);
      setPlans((prev) => prev.map((p) => (p.id === r.plan.id ? r.plan : p)));
      toast("success", `已重新生成：${plan.software_name} ${plan.version}`);
    } catch (err) {
      handleErr(err, "重新生成失败");
    } finally {
      setBusyId(null);
    }
  }

  async function remove(plan: Plan) {
    if (!window.confirm(`确定删除「${plan.software_name} · ${plan.version} · ${PLATFORM_LABEL[plan.platform]}」的方案吗？`)) return;
    setBusyId(plan.id);
    try {
      await api.deletePlan(plan.id);
      setPlans((prev) => prev.filter((p) => p.id !== plan.id));
      toast("success", "方案已删除");
    } catch (err) {
      handleErr(err, "删除失败");
    } finally {
      setBusyId(null);
    }
  }

  return (
    <div className="space-y-4 animate-fade-up">
      <div className="flex flex-wrap items-center gap-3">
        <div className="relative min-w-[220px] flex-1">
          <Search className="pointer-events-none absolute left-4 top-1/2 h-4 w-4 -translate-y-1/2 text-muted-foreground" />
          <Input
            className="pl-11"
            placeholder="搜索软件或版本..."
            value={query}
            onChange={(e) => setQuery(e.target.value)}
          />
        </div>
        <select
          value={platform}
          onChange={(e) => setPlatform(e.target.value)}
          className="h-11 rounded-2xl border border-input bg-white/80 px-4 text-sm font-medium shadow-sm outline-none focus:ring-2 focus:ring-ring/60"
        >
          <option value="all">全部平台</option>
          <option value="windows">Windows</option>
          <option value="macos">macOS</option>
          <option value="linux">Linux</option>
        </select>
        <Badge variant="secondary" className="h-11 rounded-2xl px-4 text-sm">
          共 {filtered.length} 条
        </Badge>
      </div>

      <Card className="overflow-hidden">
        <CardContent className="p-0">
          {loading ? (
            <div className="flex h-56 items-center justify-center text-muted-foreground">
              <Loader2 className="mr-2 h-5 w-5 animate-spin" /> 加载方案中...
            </div>
          ) : (
            <div className="overflow-x-auto">
              <table className="w-full text-sm">
                <thead>
                  <tr className="border-b border-border/60 bg-muted/40 text-left text-xs uppercase tracking-wide text-muted-foreground">
                    <th className="px-5 py-3 font-semibold">软件</th>
                    <th className="px-3 py-3 font-semibold">版本</th>
                    <th className="px-3 py-3 font-semibold">平台</th>
                    <th className="px-3 py-3 font-semibold">方式</th>
                    <th className="px-3 py-3 font-semibold">来源</th>
                    <th className="px-3 py-3 font-semibold">更新时间</th>
                    <th className="px-3 py-3 text-right font-semibold">操作</th>
                  </tr>
                </thead>
                <tbody>
                  {filtered.map((p) => (
                    <tr key={p.id} className="border-b border-border/40 transition-colors hover:bg-primary/[0.04]">
                      <td className="px-5 py-3 font-semibold">{p.software_name}</td>
                      <td className="px-3 py-3 text-muted-foreground">{p.version}</td>
                      <td className="px-3 py-3">
                        {PLATFORM_EMOJI[p.platform]} {PLATFORM_LABEL[p.platform] || p.platform}
                      </td>
                      <td className="px-3 py-3">
                        <Badge variant={p.install_method === "official_link" ? "warning" : "secondary"}>
                          {p.install_method === "official_link" ? "官方链接" : "脚本"}
                        </Badge>
                      </td>
                      <td className="px-3 py-3">
                        <Badge variant={p.generated_by === "ai" ? "default" : "outline"}>
                          {p.generated_by === "ai" ? "AI" : "规则引擎"}
                        </Badge>
                      </td>
                      <td className="px-3 py-3 text-xs text-muted-foreground">{p.updated_at}</td>
                      <td className="px-3 py-3">
                        <div className="flex items-center justify-end gap-1">
                          <Button variant="ghost" size="icon" title="编辑" onClick={() => openEdit(p)}>
                            <Pencil className="h-4 w-4" />
                          </Button>
                          <Button
                            variant="ghost"
                            size="icon"
                            title="重新生成"
                            disabled={busyId === p.id}
                            onClick={() => regenerate(p)}
                          >
                            {busyId === p.id ? <Loader2 className="h-4 w-4 animate-spin" /> : <RefreshCw className="h-4 w-4" />}
                          </Button>
                          <Button
                            variant="ghost"
                            size="icon"
                            title="删除"
                            className="text-rose-600 hover:bg-rose-50"
                            disabled={busyId === p.id}
                            onClick={() => remove(p)}
                          >
                            <Trash2 className="h-4 w-4" />
                          </Button>
                        </div>
                      </td>
                    </tr>
                  ))}
                  {filtered.length === 0 && (
                    <tr>
                      <td colSpan={7} className="px-5 py-16 text-center text-muted-foreground">
                        没有找到方案。桌面端生成一个，这里就会出现了。
                      </td>
                    </tr>
                  )}
                </tbody>
              </table>
            </div>
          )}
        </CardContent>
      </Card>

      <Dialog
        open={!!editing}
        onOpenChange={(o) => !o && setEditing(null)}
        title={editing ? `${editing.software_name} · ${editing.version}` : "编辑方案"}
        description={editing ? `${PLATFORM_LABEL[editing.platform]} · Markdown 内容，可直接修改` : ""}
        footer={
          <>
            <Button variant="outline" onClick={() => setEditing(null)}>取消</Button>
            <Button onClick={save} disabled={saving || !draft.trim()}>
              {saving && <Loader2 className="h-4 w-4 animate-spin" />} 保存方案
            </Button>
          </>
        }
      >
        <Textarea
          className="min-h-[52vh] font-mono text-xs leading-relaxed"
          value={draft}
          onChange={(e) => setDraft(e.target.value)}
        />
      </Dialog>
    </div>
  );
}
