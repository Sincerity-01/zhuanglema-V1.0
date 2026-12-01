import { useState } from "react";
import {
  ArrowLeft,
  Check,
  Copy,
  Download,
  PartyPopper,
  RefreshCw,
  RotateCcw,
  Sparkles,
  ThumbsDown,
  ThumbsUp,
  Wand2,
} from "lucide-react";
import { api, type Plan } from "@/lib/api";
import { bridge, platformEmoji, platformLabel } from "@/lib/bridge";
import { MarkdownView } from "@/components/MarkdownView";
import { Button } from "@/components/ui/button";
import { Badge } from "@/components/ui/badge";
import { Spinner } from "@/components/ui/spinner";
import { Textarea } from "@/components/ui/textarea";
import { useToast } from "@/components/ui/toast";
import { copyText } from "@/lib/utils";

interface Props {
  plan: Plan;
  onBack: () => void;
  onRestart: () => void;
  onRegenerate: () => void;
  regenerating: boolean;
  onInstall: (elevate: boolean) => void;
  canInstall: boolean;
  installRunning: boolean;
}

export function PlanStep({
  plan,
  onBack,
  onRestart,
  onRegenerate,
  regenerating,
  onInstall,
  canInstall,
  installRunning,
}: Props) {
  const toast = useToast();
  const [rating, setRating] = useState<"valid" | "invalid" | "">("");
  const [comment, setComment] = useState("");
  const [submitting, setSubmitting] = useState(false);
  const [submitted, setSubmitted] = useState(false);

  const isOfficial = plan.install_method === "official_link";

  async function copyAll() {
    if (await copyText(plan.markdown)) toast("success", "完整方案已复制，去粘贴吧");
  }

  function openOfficial() {
    if (!plan.official_url) return;
    if (bridge) bridge.openExternal(plan.official_url);
    else window.open(plan.official_url, "_blank", "noopener");
  }

  async function submitFeedback() {
    if (!rating) {
      toast("info", "先选「有效」或「无效」再提交哦");
      return;
    }
    setSubmitting(true);
    try {
      await api.feedback(plan.id, rating, comment.trim());
      setSubmitted(true);
      toast("success", "收到！谢谢你的反馈 ❤");
    } catch (e) {
      toast("error", (e as Error).message);
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <div className="mx-auto max-w-4xl animate-fade-up">
      <div className="mb-4 flex items-center justify-between">
        <button onClick={onBack} className="inline-flex items-center gap-1 text-sm font-semibold text-muted-foreground hover:text-foreground">
          <ArrowLeft className="h-4 w-4" /> 返回版本
        </button>
        <button onClick={onRestart} className="inline-flex items-center gap-1 text-sm font-semibold text-muted-foreground hover:text-foreground">
          <RotateCcw className="h-4 w-4" /> 装别的
        </button>
      </div>

      <div className="apple-card p-6">
        <div className="flex flex-wrap items-center gap-3">
          <div className="flex h-12 w-12 items-center justify-center rounded-2xl bg-foreground text-xl font-black text-white">
            {plan.software_name.slice(0, 1).toUpperCase()}
          </div>
          <div className="min-w-0 flex-1">
            <h1 className="truncate text-2xl font-black">{plan.software_name} 安装方案</h1>
            <div className="mt-1 flex flex-wrap items-center gap-1.5">
              <Badge variant="secondary">v{plan.version}</Badge>
              <Badge variant="outline">{platformEmoji(plan.platform)} {platformLabel(plan.platform)}</Badge>
              <Badge variant={isOfficial ? "warning" : "default"}>{isOfficial ? "官网下载" : "一键脚本"}</Badge>
              <Badge variant={plan.generated_by === "ai" ? "dark" : "outline"}>
                {plan.generated_by === "ai" ? "AI 生成" : "规则引擎"}
              </Badge>
            </div>
          </div>
        </div>

        <div className="mt-4 flex flex-wrap gap-2">
          {isOfficial ? (
            <Button size="lg" onClick={openOfficial} disabled={!plan.official_url}>
              <Download className="h-4 w-4" /> 打开官方下载页
            </Button>
          ) : (
            <Button size="lg" onClick={() => onInstall(false)} disabled={installRunning}>
              {installRunning ? <Spinner className="h-4 w-4" /> : <Wand2 className="h-4 w-4" />}
              {installRunning ? "安装中..." : "一键安装"}
            </Button>
          )}
          <Button variant="outline" size="lg" onClick={copyAll}>
            <Copy className="h-4 w-4" /> 复制完整方案
          </Button>
          <Button variant="ghost" size="lg" onClick={onRegenerate} disabled={regenerating}>
            {regenerating ? <Spinner className="h-4 w-4" /> : <RefreshCw className="h-4 w-4" />}
            重新生成
          </Button>
        </div>

        {!isOfficial && !canInstall && (
          <p className="mt-3 rounded-xl bg-amber-50 px-3 py-2 text-xs text-amber-700">
            当前是浏览器预览，「一键安装」需在 Electron 桌面端使用；也可以直接复制脚本手动运行。
          </p>
        )}
      </div>

      <div className="mt-5 apple-card p-8">
        <MarkdownView markdown={plan.markdown} />
      </div>

      <div className="mt-5 apple-card p-6">
        {submitted ? (
          <div className="flex flex-col items-center gap-2 py-6 text-center">
            <PartyPopper className="h-10 w-10 text-primary" />
            <p className="text-lg font-black">谢谢你，装侠！</p>
            <p className="text-sm text-muted-foreground">你的反馈会帮到下一个正在装机的人。</p>
          </div>
        ) : (
          <>
            <div className="flex items-center gap-2">
              <Sparkles className="h-5 w-5 text-primary" />
              <h3 className="text-lg font-black">这个方案好使吗？</h3>
            </div>
            <p className="mt-1 text-sm text-muted-foreground">装成功了还是踩到坑了？告诉我们，方案会越来越好。</p>
            <div className="mt-4 flex gap-2">
              <button
                onClick={() => setRating("valid")}
                className={`inline-flex items-center gap-1.5 rounded-full border-2 px-4 py-2 text-sm font-bold transition-all ${
                  rating === "valid" ? "border-emerald-500 bg-emerald-50 text-emerald-700" : "border-border bg-white text-muted-foreground hover:border-emerald-300"
                }`}
              >
                <ThumbsUp className="h-4 w-4" /> 有效，装上了
              </button>
              <button
                onClick={() => setRating("invalid")}
                className={`inline-flex items-center gap-1.5 rounded-full border-2 px-4 py-2 text-sm font-bold transition-all ${
                  rating === "invalid" ? "border-rose-500 bg-rose-50 text-rose-700" : "border-border bg-white text-muted-foreground hover:border-rose-300"
                }`}
              >
                <ThumbsDown className="h-4 w-4" /> 无效，没装上
              </button>
            </div>
            <Textarea
              className="mt-3"
              placeholder="哪里卡住了？贴个报错，管理员会看到（选填）"
              value={comment}
              onChange={(e) => setComment(e.target.value)}
              maxLength={2000}
            />
            <div className="mt-3 flex justify-end">
              <Button onClick={submitFeedback} disabled={submitting || !rating}>
                {submitting ? <Spinner className="h-4 w-4" /> : <Check className="h-4 w-4" />} 提交反馈
              </Button>
            </div>
          </>
        )}
      </div>
    </div>
  );
}
