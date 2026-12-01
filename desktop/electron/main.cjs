const { app, BrowserWindow, ipcMain, shell, Menu } = require("electron");
const path = require("node:path");
const fs = require("node:fs");
const os = require("node:os");
const http = require("node:http");
const https = require("node:https");
const { spawn } = require("node:child_process");

const DEV_URL = process.env.VITE_DEV_SERVER_URL;
let mainWindow = null;
let backendProc = null;
const runs = new Map();
let runSeq = 0;

function configPath() {
  return path.join(app.getPath("userData"), "config.json");
}
function readConfig() {
  try {
    return JSON.parse(fs.readFileSync(configPath(), "utf8"));
  } catch {
    return {};
  }
}
function writeConfig(patch) {
  const next = { ...readConfig(), ...patch };
  fs.mkdirSync(path.dirname(configPath()), { recursive: true });
  fs.writeFileSync(configPath(), JSON.stringify(next, null, 2), "utf8");
  return next;
}
function normalizeBase(base) {
  return String(base || "http://127.0.0.1:8000").trim().replace(/\/+$/, "");
}

function send(channel, payload) {
  if (mainWindow && !mainWindow.isDestroyed()) {
    mainWindow.webContents.send(channel, payload);
  }
}

function ping(base) {
  return new Promise((resolve) => {
    let url;
    try {
      url = new URL("/api/health", base);
    } catch {
      return resolve(false);
    }
    const lib = url.protocol === "https:" ? https : http;
    const req = lib.get(url, { timeout: 1500 }, (res) => {
      res.resume();
      resolve(res.statusCode === 200);
    });
    req.on("error", () => resolve(false));
    req.on("timeout", () => {
      req.destroy();
      resolve(false);
    });
  });
}

async function ensureBackend() {
  const base = normalizeBase(readConfig().apiBase);
  if (!/127\.0\.0\.1|localhost/.test(base)) return;
  if (await ping(base)) return;
  const projectRoot = path.resolve(__dirname, "..", "..");
  const serverDir = path.join(projectRoot, "server");
  const py =
    process.platform === "win32"
      ? path.join(serverDir, ".venv", "Scripts", "python.exe")
      : path.join(serverDir, ".venv", "bin", "python");
  if (!fs.existsSync(serverDir) || !fs.existsSync(py)) return;
  try {
    backendProc = spawn(py, ["run.py"], {
      cwd: serverDir,
      env: { ...process.env, PYTHONUTF8: "1" },
      windowsHide: true,
    });
    backendProc.stdout.on("data", (d) => console.log("[backend]", d.toString().trim()));
    backendProc.stderr.on("data", (d) => console.log("[backend]", d.toString().trim()));
    backendProc.on("error", (e) => console.error("[backend] 启动失败", e));
  } catch (e) {
    console.error("[backend] catch", e);
  }
}

function createWindow() {
  mainWindow = new BrowserWindow({
    width: 1200,
    height: 860,
    minWidth: 940,
    minHeight: 680,
    backgroundColor: "#fff7f9",
    title: "装了吗 · 今天你装了吗？",
    autoHideMenuBar: true,
    webPreferences: {
      preload: path.join(__dirname, "preload.cjs"),
      contextIsolation: true,
      nodeIntegration: false,
      sandbox: false,
    },
  });

  if (DEV_URL) {
    mainWindow.loadURL(DEV_URL);
  } else {
    mainWindow.loadFile(path.join(__dirname, "..", "dist", "index.html"));
  }

  mainWindow.webContents.setWindowOpenHandler(({ url }) => {
    if (/^https?:/i.test(url)) shell.openExternal(url);
    return { action: "deny" };
  });

  mainWindow.on("closed", () => {
    mainWindow = null;
  });
}

function emitLines(runId, stream, chunk) {
  const text = chunk.toString("utf8");
  for (const line of text.split(/\r?\n/)) {
    if (line.length) send("install:log", { runId, stream, text: line });
  }
}

function writeScript(script, isWin) {
  const dir = path.join(os.tmpdir(), "zhuanglema");
  fs.mkdirSync(dir, { recursive: true });
  const runId = `run-${Date.now()}-${++runSeq}`;
  const ext = isWin ? ".ps1" : ".sh";
  const scriptPath = path.join(dir, `${runId}${ext}`);
  fs.writeFileSync(scriptPath, (isWin ? "\ufeff" : "") + script, "utf8");
  if (!isWin) fs.chmodSync(scriptPath, 0o755);
  return { dir, runId, scriptPath };
}

function tailLog(runId, logPath, child, onFinish) {
  let offset = 0;
  const timer = setInterval(() => {
    try {
      if (!fs.existsSync(logPath)) return;
      const buf = fs.readFileSync(logPath);
      if (buf.length > offset) {
        emitLines(runId, "stdout", buf.slice(offset));
        offset = buf.length;
      }
    } catch {
      /* ignore */
    }
  }, 250);
  runs.set(runId, { child, timer, logPath });

  child.on("error", (err) => {
    clearInterval(timer);
    send("install:log", { runId, stream: "stderr", text: String(err.message) });
    send("install:done", { runId, code: -1, elevated: true });
    runs.delete(runId);
  });
  child.on("close", (code) => {
    clearInterval(timer);
    try {
      if (fs.existsSync(logPath)) {
        const buf = fs.readFileSync(logPath);
        if (buf.length > offset) emitLines(runId, "stdout", buf.slice(offset));
      }
    } catch {
      /* ignore */
    }
    if (onFinish) onFinish(code);
    send("install:done", { runId, code: code ?? 0, elevated: true });
    runs.delete(runId);
  });
}

function startElevated(isWin, runId, scriptPath, dir) {
  const logPath = path.join(dir, `${runId}.log`);
  fs.writeFileSync(logPath, "", "utf8");

  if (isWin) {
    const runnerPath = path.join(dir, `${runId}-runner.ps1`);
    const q = (p) => String(p).replace(/'/g, "''");
    const runner =
      "[Console]::OutputEncoding=[System.Text.Encoding]::UTF8\r\n" +
      "$OutputEncoding=[System.Text.Encoding]::UTF8\r\n" +
      "$ErrorActionPreference='Continue'\r\n" +
      `Start-Transcript -Path '${q(logPath)}' -Force | Out-Null\r\n` +
      `try { & '${q(scriptPath)}' } catch { Write-Host $_ } finally { Stop-Transcript | Out-Null }\r\n`;
    fs.writeFileSync(runnerPath, "\ufeff" + runner, "utf8");
    const child = spawn(
      "powershell.exe",
      [
        "-NoProfile",
        "-ExecutionPolicy",
        "Bypass",
        "-Command",
        `Start-Process -FilePath powershell.exe -Verb RunAs -Wait -ArgumentList @('-NoProfile','-ExecutionPolicy','Bypass','-File','${q(runnerPath)}')`,
      ],
      { windowsHide: true },
    );
    tailLog(runId, logPath, child);
    return;
  }

  const apple = `do shell script "bash '${scriptPath}' > '${logPath}' 2>&1" with administrator privileges`;
  const child = spawn("osascript", ["-e", apple]);
  tailLog(runId, logPath, child);
}

async function startInstall(payload) {
  const script = String(payload?.script || "");
  if (!script.trim()) throw new Error("安装脚本为空");
  const isWin = process.platform === "win32";
  const { dir, runId, scriptPath } = writeScript(script, isWin);
  const elevate = Boolean(payload?.elevate) && (isWin || process.platform === "darwin");

  if (elevate) {
    startElevated(isWin, runId, scriptPath, dir);
    return { ok: true, runId, elevated: true };
  }

  const cmd = isWin ? "powershell.exe" : "bash";
  const args = isWin
    ? [
        "-NoProfile",
        "-ExecutionPolicy",
        "Bypass",
        "-Command",
        `[Console]::OutputEncoding=[System.Text.Encoding]::UTF8; & '${scriptPath.replace(/'/g, "''")}'`,
      ]
    : [scriptPath];
  const child = spawn(cmd, args, { windowsHide: true });
  runs.set(runId, { child });

  child.stdout.on("data", (d) => emitLines(runId, "stdout", d));
  child.stderr.on("data", (d) => emitLines(runId, "stderr", d));
  child.on("error", (err) => {
    send("install:log", { runId, stream: "stderr", text: String(err.message) });
    send("install:done", { runId, code: -1 });
    runs.delete(runId);
  });
  child.on("close", (code) => {
    send("install:done", { runId, code: code ?? 0 });
    runs.delete(runId);
  });

  return { ok: true, runId, elevated: false };
}

ipcMain.handle("app:platform", () => {
  const mapped =
    process.platform === "win32" ? "windows" : process.platform === "darwin" ? "macos" : "linux";
  return { platform: process.platform, mapped, arch: process.arch };
});

ipcMain.handle("config:get", () => ({
  apiBase: normalizeBase(readConfig().apiBase),
}));

ipcMain.handle("config:set", (_e, patch) => {
  const cleaned = {};
  if (patch && typeof patch.apiBase === "string") {
    cleaned.apiBase = normalizeBase(patch.apiBase);
  }
  return writeConfig(cleaned);
});

ipcMain.handle("shell:open", (_e, url) => {
  if (typeof url === "string" && /^https?:\/\//i.test(url)) {
    return shell.openExternal(url);
  }
  return false;
});

ipcMain.handle("install:run", async (_e, payload) => startInstall(payload));

ipcMain.handle("install:cancel", (_e, runId) => {
  const run = runs.get(runId);
  if (!run) return false;
  try {
    if (run.timer) clearInterval(run.timer);
    run.child.kill();
  } catch {
    /* ignore */
  }
  runs.delete(runId);
  return true;
});

const gotLock = app.requestSingleInstanceLock();
if (!gotLock) {
  app.quit();
} else {
  app.on("second-instance", () => {
    if (mainWindow) {
      if (mainWindow.isMinimized()) mainWindow.restore();
      mainWindow.focus();
    }
  });

  app.whenReady().then(async () => {
    app.setName("装了吗");
    Menu.setApplicationMenu(null);
    await ensureBackend();
    createWindow();
    app.on("activate", () => {
      if (BrowserWindow.getAllWindows().length === 0) createWindow();
    });
  });
}

app.on("window-all-closed", () => {
  if (process.platform !== "darwin") app.quit();
});

app.on("before-quit", () => {
  if (backendProc) {
    try {
      backendProc.kill();
    } catch {
      /* ignore */
    }
  }
});
