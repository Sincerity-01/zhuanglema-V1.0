// 安全自检：用一段无害的 PowerShell 验证「写脚本 -> 执行 -> 流式输出」链路，
// 包括中文注释 / emoji 的 UTF-8 BOM 与输出编码处理（不会安装任何软件）。
import { spawn } from "node:child_process";
import fs from "node:fs";
import os from "node:os";
import path from "node:path";

const dir = fs.mkdtempSync(path.join(os.tmpdir(), "zlm-runner-"));
const script = [
  "# ===== 装了吗 · 运行器自检（不会安装任何东西）=====",
  '$ErrorActionPreference = "Stop"',
  'Write-Host "🪄 装了吗 · 中文与 emoji 输出正常"',
  'Write-Output "VERIFY_OK"',
  "exit 0",
].join("\r\n");

const file = path.join(dir, "selftest.ps1");
fs.writeFileSync(file, "\ufeff" + script, "utf8");

const cmd = "powershell.exe";
const args = [
  "-NoProfile",
  "-ExecutionPolicy",
  "Bypass",
  "-Command",
  `[Console]::OutputEncoding=[System.Text.Encoding]::UTF8; & '${file.replace(/'/g, "''")}'`,
];

const child = spawn(cmd, args, { windowsHide: true });
let out = "";
child.stdout.on("data", (d) => (out += d.toString("utf8")));
child.stderr.on("data", (d) => (out += d.toString("utf8")));
child.on("close", (code) => {
  console.log(out.trim());
  const ok =
    code === 0 && out.includes("VERIFY_OK") && out.includes("装了吗") && out.includes("🪄");
  if (ok) {
    console.log("\n✅ 安装运行器（PowerShell）自检通过：脚本可执行、中文与 emoji 输出正常");
    process.exit(0);
  }
  console.error(`\n❌ 自检失败：exit=${code}`);
  process.exit(1);
});
