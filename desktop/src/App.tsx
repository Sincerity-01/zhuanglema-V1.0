import { useCallback, useEffect, useRef, useState } from "react";
import {
  api,
  getApiBase,
  setApiBase,
  type HealthInfo,
  type Plan,
  type ResolveResult,
} from "@/lib/api";
import { bridge, detectPlatformFromUA, type Platform } from "@/lib/bridge";
import { ToastProvider, useToast } from "@/components/ui/toast";
import { AppHeader } from "@/components/AppHeader";
import { SettingsDialog } from "@/components/SettingsDialog";
import { InstallPanel, type InstallStatus, type LogLine } from "@/components/InstallPanel";
import { SearchStep } from "@/pages/SearchStep";
import { VersionsStep } from "@/pages/VersionsStep";
import { PlanStep } from "@/pages/PlanStep";

type Step = "search" | "versions" | "plan";

function Main() {
  const toast = useToast();
  const [step, setStep] = useState<Step>("search");
  const [platform, setPlatform] = useState<Platform>(detectPlatformFromUA());
  const [query, setQuery] = useState("");
  const [resolving, setResolving] = useState(false);
  const [refreshing, setRefreshing] = useState(false);
  const [resolved, setResolved] = useState<ResolveResult | null>(null);
  const [selectedVersion, setSelectedVersion] = useState("");
  const [generating, setGenerating] = useState(false);
  const [regenerating, setRegenerating] = useState(false);
  const [plan, setPlan] = useState<Plan | null>(null);
  const [health, setHealth] = useState<HealthInfo | null>(null);
  const [online, setOnline] = useState<boolean | null>(null);
  const [settingsOpen, setSettingsOpen] = useState(false);
  const [apiBase, setBase] = useState(getApiBase());

  const [installOpen, setInstallOpen] = useState(false);
  const [logs, setLogs] = useState<LogLine[]>([]);
  const [installStatus, setInstallStatus] = useState<InstallStatus>("idle");
  const [exitCode, setExitCode] = useState<number | null>(null);
  const [elevated, setElevated] = useState(false);
  const [installRunning, setInstallRunning] = useState(false);
  const [activeRunId, setActiveRunId] = useState("");
  const activeRunRef = useRef("");

  const checkHealth = useCallback(async () => {
    try {
      const h = await api.health();
      setHealth(h);
      setOnline(true);
      return true;
    } catch {
      setOnline(false);
      return false;
    }
  }, []);

  useEffect(() => {
    (async () => {
      if (bridge) {
        try {
          const cfg = await bridge.getConfig();
          if (cfg.apiBase) {
            setApiBase(cfg.apiBase);
            setBase(cfg.apiBase);
          }
        } catch {
          /* ignore */
        }
        try {
          const p = await bridge.getPlatform();
          setPlatform(p.mapped);
        } catch {
          /* ignore */
        }
      }
      await checkHealth();
    })();
  }, [checkHealth]);

  useEffect(() => {
    if (!bridge) return;
    const offLog = bridge.onInstallLog((log) => {
      if (!activeRunRef.current) activeRunRef.current = log.runId;
      if (log.runId === activeRunRef.current) {
        setLogs((prev) => [...prev, { stream: log.stream, text: log.text }]);
      }
    });
    const offDone = bridge.onInstallDone((done) => {
      if (done.runId !== activeRunRef.current) return;
      setExitCode(done.code);
      setInstallStatus(done.code === -1 ? "error" : "done");
      setInstallRunning(false);
      if (done.code === 0) toast("success", "安装脚本执行完成 🎉");
    });
    return () => {
      offLog();
      offDone();
    };
  }, [toast]);

  async function handleSearch(q: string) {
    setResolving(true);
    setQuery(q);
    try {
      const res = await api.resolve(q, platform);
      setResolved(res);
      const latest = res.versions.find((v) => v.is_latest) || res.versions[0];
      setSelectedVersion(latest ? latest.version : "latest");
      setPlan(null);
      setStep("versions");
    } catch (e) {
      toast("error", (e as Error).message);
    } finally {
      setResolving(false);
    }
  }

  async function handleRefresh() {
    if (!query) return;
    setRefreshing(true);
    try {
      const res = await api.resolve(resolved?.software.name || query, platform, true);
      setResolved(res);
      if (!res.versions.some((v) => v.version === selectedVersion)) {
        const latest = res.versions.find((v) => v.is_latest) || res.versions[0];
        setSelectedVersion(latest ? latest.version : "latest");
      }
      toast("success", `版本已刷新：${res.source}`);
    } catch (e) {
      toast("error", (e as Error).message);
    } finally {
      setRefreshing(false);
    }
  }

  async function generate(force = false) {
    if (!resolved) return;
    if (force) setRegenerating(true);
    else setGenerating(true);
    try {
      const res = await api.generate(resolved.software.id, selectedVersion || "latest", platform, force);
      setPlan(res.plan);
      setStep("plan");
      if (res.cached) toast("info", "命中已有方案，秒开 ⚡");
      else if (res.ai_error) toast("info", "AI 暂时不可用，已用规则引擎生成");
    } catch (e) {
      toast("error", (e as Error).message);
    } finally {
      setGenerating(false);
      setRegenerating(false);
    }
  }

  async function handleInstall(elevate = false) {
    if (!plan) return;
    if (!plan.script) {
      toast("info", "这个方案是官方安装包，请使用下载链接");
      return;
    }
    if (!bridge) {
      toast("info", "一键安装只在桌面端可用，可复制脚本手动运行");
      return;
    }
    activeRunRef.current = "";
    setLogs([]);
    setExitCode(null);
    setElevated(elevate);
    setInstallStatus("running");
    setInstallRunning(true);
    setInstallOpen(true);
    try {
      const r = await bridge.runInstall({ script: plan.script, elevate });
      activeRunRef.current = r.runId;
      setActiveRunId(r.runId);
      setElevated(r.elevated);
    } catch (e) {
      setInstallStatus("error");
      setInstallRunning(false);
      toast("error", (e as Error).message);
    }
  }

  function handleCancel() {
    if (bridge && activeRunId) bridge.cancelInstall(activeRunId);
    setInstallRunning(false);
    setInstallStatus("done");
  }

  async function saveBase(value: string) {
    setBase(value);
    setApiBase(value);
    if (bridge) {
      try {
        await bridge.setConfig({ apiBase: value });
      } catch {
        /* ignore */
      }
    }
    const ok = await checkHealth();
    toast(ok ? "success" : "error", ok ? "连接成功" : "还是连不上，检查地址或服务是否启动");
    return ok;
  }

  const aiMode = health?.ai?.mode === "ai" ? "ai" : "fallback";

  return (
    <div className="flex h-full flex-col app-bg">
      <AppHeader online={online} aiMode={aiMode} platform={platform} onOpenSettings={() => setSettingsOpen(true)} />
      <main className="scroll-thin flex-1 overflow-auto">
        <div className="mx-auto max-w-5xl px-5 py-8 sm:px-8">
          {step === "search" && (
            <SearchStep
              query={query}
              setQuery={setQuery}
              onSearch={handleSearch}
              resolving={resolving}
              online={online}
              aiMode={aiMode}
              platform={platform}
            />
          )}
          {step === "versions" && resolved && (
            <VersionsStep
              result={resolved}
              platform={platform}
              onPlatformChange={(p) => {
                if (resolved && !resolved.software.platforms.includes(p)) {
                  toast("info", "这个软件暂不支持该平台");
                  return;
                }
                setPlatform(p);
              }}
              selectedVersion={selectedVersion}
              onSelectVersion={setSelectedVersion}
              onGenerate={() => generate(false)}
              onBack={() => setStep("search")}
              onRefresh={handleRefresh}
              generating={generating}
              refreshing={refreshing}
            />
          )}
          {step === "plan" && plan && (
            <PlanStep
              plan={plan}
              onBack={() => setStep("versions")}
              onRestart={() => {
                setStep("search");
                setPlan(null);
                setResolved(null);
                setQuery("");
              }}
              onRegenerate={() => generate(true)}
              regenerating={regenerating}
              onInstall={handleInstall}
              canInstall={!!bridge}
              installRunning={installRunning}
            />
          )}
        </div>
      </main>

      <InstallPanel
        open={installOpen}
        onClose={() => setInstallOpen(false)}
        logs={logs}
        status={installStatus}
        exitCode={exitCode}
        elevated={elevated}
        title={plan ? `${plan.software_name} 安装` : "安装日志"}
        canElevate={!!bridge && (platform === "windows" || platform === "macos")}
        onCancel={handleCancel}
        onElevate={() => {
          setInstallOpen(false);
          handleInstall(true);
        }}
      />

      <SettingsDialog
        open={settingsOpen}
        onOpenChange={setSettingsOpen}
        apiBase={apiBase}
        online={online}
        onSave={saveBase}
      />

      <div className="author-mark">作者 · Angus</div>
    </div>
  );
}

export default function App() {
  return (
    <ToastProvider>
      <Main />
    </ToastProvider>
  );
}
