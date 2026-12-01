import { useEffect, useState } from "react";
import { KeyRound, Loader2, Sparkles } from "lucide-react";
import { api, ApiError, setToken } from "@/lib/api";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Badge } from "@/components/ui/badge";

export function Login({ onSuccess }: { onSuccess: () => void }) {
  const [password, setPassword] = useState("");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");
  const [health, setHealth] = useState<any>(null);

  useEffect(() => {
    api.health().then(setHealth).catch(() => setHealth({ offline: true }));
  }, []);

  async function submit(e: React.FormEvent) {
    e.preventDefault();
    if (!password.trim()) return;
    setLoading(true);
    setError("");
    try {
      const data = await api.login(password.trim());
      setToken(data.token);
      onSuccess();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "登录失败，请检查网络");
    } finally {
      setLoading(false);
    }
  }

  return (
    <div className="flex min-h-screen items-center justify-center p-4">
      <div className="grid w-full max-w-4xl overflow-hidden rounded-[2rem] border border-border/60 bg-card/80 shadow-2xl backdrop-blur md:grid-cols-2">
        <div className="relative hidden flex-col justify-between bg-gradient-to-br from-pink-500 via-fuchsia-500 to-indigo-500 p-10 text-white md:flex">
          <div className="flex items-center gap-2 text-2xl font-black">
            <span className="text-3xl">🧰</span> 装了吗
          </div>
          <div className="space-y-4">
            <div className="text-4xl font-black leading-tight">今天你<br />装了吗？</div>
            <p className="text-white/80">
              管理安装方案、用户反馈和选择数据。让同学们少踩坑，一键把环境装明白。
            </p>
          </div>
          <div className="flex flex-wrap gap-2">
            <Badge className="border-white/30 bg-white/15 text-white">安装方案</Badge>
            <Badge className="border-white/30 bg-white/15 text-white">版本源</Badge>
            <Badge className="border-white/30 bg-white/15 text-white">用户反馈</Badge>
          </div>
          <div className="pointer-events-none absolute -right-6 top-10 text-7xl opacity-20">🍭</div>
        </div>

        <div className="p-8 sm:p-10">
          <div className="mb-6 md:hidden">
            <div className="text-2xl font-black">🧰 装了吗</div>
            <div className="text-sm text-muted-foreground">管理后台</div>
          </div>
          <h1 className="text-2xl font-black tracking-tight">管理员登录</h1>
          <p className="mt-1 text-sm text-muted-foreground">输入密码进入后台，看看大家今天都装了什么。</p>

          <div className="mt-5 flex flex-wrap items-center gap-2">
            {health?.offline ? (
              <Badge variant="danger">服务端未连接</Badge>
            ) : (
              <Badge variant="success">服务端在线</Badge>
            )}
            {health && !health.offline && (
              <Badge variant={health.ai?.configured ? "default" : "warning"}>
                AI：{health.ai?.configured ? health.ai?.model : "规则引擎"}
              </Badge>
            )}
          </div>

          <form onSubmit={submit} className="mt-6 space-y-4">
            <div className="relative">
              <KeyRound className="pointer-events-none absolute left-4 top-1/2 h-4 w-4 -translate-y-1/2 text-muted-foreground" />
              <Input
                autoFocus
                type="password"
                placeholder="管理密码"
                className="pl-11"
                value={password}
                onChange={(e) => setPassword(e.target.value)}
              />
            </div>
            {error && (
              <div className="rounded-xl border border-rose-200 bg-rose-50 px-4 py-2 text-sm text-rose-700">
                {error}
              </div>
            )}
            <Button type="submit" size="lg" className="w-full" disabled={loading}>
              {loading ? <Loader2 className="h-4 w-4 animate-spin" /> : <Sparkles className="h-4 w-4" />}
              {loading ? "登录中..." : "进入后台"}
            </Button>
          </form>

          <p className="mt-4 text-center text-xs text-muted-foreground">
            首次登录前请在 <code className="rounded bg-muted px-1.5 py-0.5">server/.env</code> 中设置 <code className="rounded bg-muted px-1.5 py-0.5">ADMIN_PASSWORD</code>，然后重启服务
          </p>
        </div>
      </div>
    </div>
  );
}
