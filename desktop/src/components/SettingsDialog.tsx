import { useEffect, useState } from "react";
import { CheckCircle2, Server, XCircle } from "lucide-react";
import { Dialog } from "@/components/ui/dialog";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Spinner } from "@/components/ui/spinner";

interface Props {
  open: boolean;
  onOpenChange: (open: boolean) => void;
  apiBase: string;
  online: boolean | null;
  onSave: (value: string) => Promise<boolean>;
}

export function SettingsDialog({ open, onOpenChange, apiBase, online, onSave }: Props) {
  const [value, setValue] = useState(apiBase);
  const [saving, setSaving] = useState(false);

  useEffect(() => {
    if (open) setValue(apiBase);
  }, [open, apiBase]);

  return (
    <Dialog
      open={open}
      onOpenChange={onOpenChange}
      title="连接设置"
      description="桌面端需要连接「装了吗」服务端。"
      footer={
        <>
          <Button variant="outline" onClick={() => onOpenChange(false)}>取消</Button>
          <Button
            onClick={async () => {
              setSaving(true);
              const ok = await onSave(value.trim());
              setSaving(false);
              if (ok) onOpenChange(false);
            }}
            disabled={saving}
          >
            {saving && <Spinner className="h-4 w-4" />} 保存并测试
          </Button>
        </>
      }
    >
      <div className="space-y-4">
        <div>
          <label className="mb-1.5 block text-sm font-bold">服务端地址</label>
          <div className="relative">
            <Server className="pointer-events-none absolute left-4 top-1/2 h-4 w-4 -translate-y-1/2 text-muted-foreground" />
            <Input
              className="pl-11 font-mono text-xs"
              value={value}
              onChange={(e) => setValue(e.target.value)}
              placeholder="http://127.0.0.1:8000"
            />
          </div>
        </div>

        <div className="flex items-center gap-2 rounded-2xl bg-muted/60 px-4 py-3 text-sm">
          {online === null ? (
            <Spinner className="h-4 w-4 text-muted-foreground" />
          ) : online ? (
            <CheckCircle2 className="h-4 w-4 text-emerald-500" />
          ) : (
            <XCircle className="h-4 w-4 text-rose-500" />
          )}
          <span className="text-muted-foreground">
            {online === null ? "正在检测连接..." : online ? "服务端连接正常" : "连不上服务端，请先在 server 目录启动服务"}
          </span>
        </div>

        <div className="rounded-2xl border border-dashed border-border p-4 text-xs leading-6 text-muted-foreground">
          <p className="font-bold text-foreground">本地启动服务端</p>
          <p className="mt-1 font-mono">cd server &amp;&amp; .venv\Scripts\python run.py</p>
          <p className="mt-1">macOS / Linux 换成 <code>.venv/bin/python run.py</code>。</p>
        </div>
      </div>
    </Dialog>
  );
}
