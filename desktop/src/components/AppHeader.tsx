import { Settings } from "lucide-react";
import { Badge } from "@/components/ui/badge";
import { platformEmoji, platformLabel, type Platform } from "@/lib/bridge";

interface Props {
  online: boolean | null;
  aiMode: string;
  platform: Platform;
  onOpenSettings: () => void;
}

export function AppHeader({ online, aiMode, platform, onOpenSettings }: Props) {
  return (
    <header className="flex items-center justify-between gap-3 border-b border-white/70 bg-white/80 px-5 py-3 backdrop-blur">
      <div className="flex items-center gap-2.5">
        <span className="text-2xl">🧰</span>
        <div>
          <div className="text-lg font-bold leading-none tracking-tight">装了吗</div>
          <div className="text-[11px] font-semibold text-primary">今天你装了吗？</div>
        </div>
      </div>

      <div className="flex items-center gap-2">
        <Badge
          variant={online ? "success" : online === false ? "danger" : "outline"}
          className="hidden sm:inline-flex"
        >
          <span className={`h-1.5 w-1.5 rounded-full ${online ? "bg-emerald-500" : online === false ? "bg-rose-500" : "bg-slate-400"}`} />
          {online ? "服务在线" : online === false ? "服务离线" : "检测中"}
        </Badge>
        <Badge variant="outline" className="hidden md:inline-flex">
          {platformEmoji(platform)} {platformLabel(platform)}
        </Badge>
        <Badge variant="secondary" className="hidden md:inline-flex">
          {aiMode === "ai" ? "AI 已连接" : "规则引擎"}
        </Badge>
        <button
          onClick={onOpenSettings}
          className="flex h-9 w-9 items-center justify-center rounded-full border border-border bg-white/80 text-muted-foreground transition-colors hover:text-primary"
          title="连接设置"
        >
          <Settings className="h-4 w-4" />
        </button>
      </div>
    </header>
  );
}
