import { useEffect, useState } from "react";
import { Boxes, Loader2 } from "lucide-react";
import { api, ApiError, PLATFORM_EMOJI, PLATFORM_LABEL, type Software } from "@/lib/api";
import { Card, CardContent } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import { useToast } from "@/components/ui/toast";

export function SoftwarePage({ onAuthLost }: { onAuthLost: () => void }) {
  const [items, setItems] = useState<Software[]>([]);
  const [loading, setLoading] = useState(true);
  const toast = useToast();

  useEffect(() => {
    api
      .software()
      .then((r) => setItems(r.items))
      .catch((err) => {
        if (err instanceof ApiError && err.status === 401) onAuthLost();
        else toast("error", "软件列表加载失败");
      })
      .finally(() => setLoading(false));
  }, []);

  return (
    <div className="space-y-4 animate-fade-up">
      <div className="flex items-center gap-2">
        <Badge variant="secondary" className="rounded-2xl px-4 py-2 text-sm">
          已收录 {items.length} 款软件
        </Badge>
      </div>
      {loading ? (
        <div className="flex h-56 items-center justify-center text-muted-foreground">
          <Loader2 className="mr-2 h-5 w-5 animate-spin" /> 加载软件库...
        </div>
      ) : (
        <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
          {items.map((s) => (
            <Card key={s.id}>
              <CardContent className="space-y-3 p-5">
                <div className="flex items-center gap-3">
                  <div className="flex h-11 w-11 items-center justify-center rounded-2xl bg-gradient-to-br from-pink-500 to-indigo-500 text-lg font-black text-white">
                    {s.name.slice(0, 1).toUpperCase()}
                  </div>
                  <div className="min-w-0">
                    <div className="truncate font-bold">{s.name}</div>
                    <div className="text-xs text-muted-foreground">{s.category || "其他"}</div>
                  </div>
                </div>
                <div className="flex flex-wrap items-center gap-1.5">
                  {s.platforms.map((p) => (
                    <Badge key={p} variant="outline">
                      {PLATFORM_EMOJI[p]} {PLATFORM_LABEL[p] || p}
                    </Badge>
                  ))}
                </div>
                <div className="flex items-center justify-between text-xs text-muted-foreground">
                  <span className="inline-flex items-center gap-1">
                    <Boxes className="h-3.5 w-3.5" /> {s.slug}
                  </span>
                  <Badge variant={s.install_method === "official_link" ? "warning" : "secondary"}>
                    {s.install_method === "official_link" ? "官网下载" : "一键脚本"}
                  </Badge>
                </div>
              </CardContent>
            </Card>
          ))}
        </div>
      )}
    </div>
  );
}
