import { useState } from "react";
import {
  Boxes,
  FileText,
  LayoutDashboard,
  LogOut,
  MessageSquare,
  Sparkles,
} from "lucide-react";
import { getToken, setToken } from "@/lib/api";
import { ToastProvider } from "@/components/ui/toast";
import { Button } from "@/components/ui/button";
import { Badge } from "@/components/ui/badge";
import { cn } from "@/lib/utils";
import { Login } from "@/pages/Login";
import { Dashboard } from "@/pages/Dashboard";
import { Plans } from "@/pages/Plans";
import { FeedbackPage } from "@/pages/Feedback";
import { SoftwarePage } from "@/pages/Software";

type View = "dashboard" | "plans" | "feedback" | "software";

const NAV: { key: View; label: string; icon: React.ReactNode; title: string; sub: string }[] = [
  { key: "dashboard", label: "概览", icon: <LayoutDashboard className="h-4 w-4" />, title: "数据概览", sub: "看看大家都在装什么" },
  { key: "plans", label: "方案管理", icon: <FileText className="h-4 w-4" />, title: "安装方案", sub: "查看、编辑、重新生成或删除方案" },
  { key: "feedback", label: "用户反馈", icon: <MessageSquare className="h-4 w-4" />, title: "用户反馈", sub: "同学们的真实使用体验" },
  { key: "software", label: "软件库", icon: <Boxes className="h-4 w-4" />, title: "软件库", sub: "已收录的软件与支持平台" },
];

function Shell({ onLogout }: { onLogout: () => void }) {
  const [view, setView] = useState<View>("dashboard");
  const current = NAV.find((n) => n.key === view)!;
  const onAuthLost = () => {
    setToken("");
    onLogout();
  };

  return (
    <div className="min-h-screen pb-10">
      <header className="sticky top-0 z-40 border-b border-border/60 bg-background/85 backdrop-blur">
        <div className="mx-auto flex max-w-7xl items-center gap-4 px-5 py-3">
          <div className="flex items-center gap-2 text-lg font-black">
            <span className="text-2xl">🧰</span>
            <span className="hidden sm:inline">装了吗</span>
            <Badge variant="secondary" className="ml-1 hidden lg:inline-flex">管理后台</Badge>
          </div>
          <nav className="scroll-thin flex flex-1 items-center gap-1 overflow-x-auto">
            {NAV.map((n) => (
              <button
                key={n.key}
                onClick={() => setView(n.key)}
                className={cn(
                  "inline-flex shrink-0 items-center gap-1.5 rounded-full px-3.5 py-2 text-sm font-semibold transition-colors",
                  view === n.key
                    ? "bg-primary text-primary-foreground shadow-glow"
                    : "text-muted-foreground hover:bg-muted hover:text-foreground",
                )}
              >
                {n.icon}
                {n.label}
              </button>
            ))}
          </nav>
          <span className="hidden items-center gap-1 text-sm font-semibold text-primary md:inline-flex">
            <Sparkles className="h-4 w-4" /> 今天你装了吗？
          </span>
          <Button variant="outline" size="sm" onClick={onLogout} className="gap-1.5">
            <LogOut className="h-3.5 w-3.5" /> 退出
          </Button>
        </div>
      </header>

      <main className="mx-auto max-w-7xl px-5 py-6">
        <div className="mb-5">
          <h1 className="text-2xl font-black tracking-tight">{current.title}</h1>
          <p className="text-sm text-muted-foreground">{current.sub}</p>
        </div>
        {view === "dashboard" && <Dashboard onAuthLost={onAuthLost} />}
        {view === "plans" && <Plans onAuthLost={onAuthLost} />}
        {view === "feedback" && <FeedbackPage onAuthLost={onAuthLost} />}
        {view === "software" && <SoftwarePage onAuthLost={onAuthLost} />}
      </main>
    </div>
  );
}

export default function App() {
  const [authed, setAuthed] = useState(!!getToken());
  return (
    <ToastProvider>
      {authed ? (
        <Shell onLogout={() => setAuthed(false)} />
      ) : (
        <Login onSuccess={() => setAuthed(true)} />
      )}
    </ToastProvider>
  );
}
