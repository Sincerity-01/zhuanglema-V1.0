"""安装方案生成：规则引擎（AI 不可用时的兜底）+ AI 结果规范化。"""
from __future__ import annotations

import json
import re
import sys

from . import ai
from .presets import PLATFORM_LABELS, preset_by_slug

FENCE = "```"


def log(msg: str) -> None:
    print(f"[planner] {msg}", file=sys.stderr, flush=True)


def version_context(version: str, recipe: dict | None) -> dict[str, str]:
    raw = (version or "latest").strip()
    plain = raw.lstrip("vV")
    if plain.lower() in {"latest", "stable"}:
        parts = ["latest", "0"]
    else:
        parts = re.split(r"[.\-+_]", plain)
    ctx = {
        "target_version": raw,
        "version": plain,
        "major": parts[0] if parts else "",
        "minor": parts[1] if len(parts) > 1 else "",
        "major_minor": ".".join(parts[:2]) if len(parts) > 1 else parts[0] if parts else "",
        "feature": parts[0] if parts else "",
    }
    if recipe:
        for key, value in (recipe.get("defaults") or {}).items():
            if plain.lower() in {"latest", "stable"} or not ctx.get(key) or not ctx.get(key).isdigit():
                ctx[key] = str(value)
    return ctx


def render(template: str, ctx: dict[str, str]) -> str:
    text = template or ""
    for key, value in ctx.items():
        text = text.replace("{" + key + "}", value or "")
    return text


def version_label(version: str) -> str:
    if not version or version.lower() in {"latest", "stable"}:
        return "最新稳定版"
    return f"v{version}"


def _fence(lang: str, content: str) -> str:
    content = (content or "").strip("\n")
    return f"{FENCE}{lang}\n{content}\n{FENCE}"


def _build_windows_script(name: str, recipe: dict, ctx: dict[str, str]) -> str:
    package = render(recipe.get("package", ""), ctx)
    env_lines = [render(line, ctx) for line in recipe.get("env", [])]
    verify = [render(line, ctx) for line in recipe.get("verify", [])]
    lines = [
        f"# ===== {name} 一键安装脚本（Windows / PowerShell）=====",
        f"# 功能：检查 winget → 安装 {name} → 配置环境变量 → 验证安装",
        "# 可重复运行：已安装时 winget 会提示/跳过，不会破坏现有配置",
        "$ErrorActionPreference = \"Stop\"",
        "",
        f"Write-Host \"🪄 装了吗：开始安装 {name} ...\" -ForegroundColor Cyan",
        "",
        "# ---------- 1. 权限检查 ----------",
        "$isAdmin = ([Security.Principal.WindowsPrincipal][Security.Principal.WindowsIdentity]::GetCurrent()).IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)",
        "if (-not $isAdmin) {",
        "    Write-Host \"[!] 当前不是管理员，部分安装步骤可能失败。建议右键『以管理员身份运行』后重试。\" -ForegroundColor Yellow",
        "}",
        "",
        "# ---------- 2. 检查 winget ----------",
        "if (-not (Get-Command winget -ErrorAction SilentlyContinue)) {",
        "    Write-Host \"[X] 未检测到 winget（Windows 10 1809+ / Windows 11 自带）。\" -ForegroundColor Red",
        "    Write-Host \"    请先在 Microsoft Store 安装『应用安装程序 App Installer』后重试。\"",
        "    exit 1",
        "}",
        "",
        "# ---------- 3. 安装 ----------",
        f"Write-Host \"📦 正在安装 {name}（{recipe.get('label', 'winget')}）...\" -ForegroundColor Cyan",
        f"winget install --id {package} -e --accept-source-agreements --accept-package-agreements",
        "if ($LASTEXITCODE -ne 0) {",
        "    Write-Host \"[!] winget 返回码 $LASTEXITCODE：可能已安装、源里没有该版本，或需要重试。\" -ForegroundColor Yellow",
        "}",
        "",
        "# ---------- 4. 刷新 PATH（让新命令在当前窗口可用）----------",
        "$machinePath = [Environment]::GetEnvironmentVariable(\"Path\", \"Machine\")",
        "$userPath = [Environment]::GetEnvironmentVariable(\"Path\", \"User\")",
        "$env:Path = \"$machinePath;$userPath\"",
    ]
    if env_lines:
        lines += ["", "# ---------- 5. 环境变量配置 ----------"] + env_lines
    lines += ["", "# ---------- 6. 安装验证 ----------",
              "Write-Host \"🔍 正在验证安装结果...\" -ForegroundColor Cyan",
              "Start-Sleep -Seconds 1"]
    for cmd in verify:
        lines += [
            "try {",
            f"    {cmd}",
            "} catch {",
            f"    Write-Host \"[!] 验证命令执行失败：{cmd}\" -ForegroundColor Yellow",
            "}",
        ]
    lines += ["", f"Write-Host \"✅ {name} 安装流程结束！如果上面能看到版本号，说明装好啦。\" -ForegroundColor Green",
              "Write-Host \"💡 提示：重新打开一个终端，环境变量才会全局生效。\""]
    return "\n".join(lines)


def _build_macos_script(name: str, recipe: dict, ctx: dict[str, str]) -> str:
    package = render(recipe.get("package", ""), ctx)
    env_lines = [render(line, ctx) for line in recipe.get("env", [])]
    verify = [render(line, ctx) for line in recipe.get("verify", [])]
    official = [render(c, ctx) for c in recipe.get("official", [])]
    official_url = ctx.get("official_url", "") or recipe.get("official_url", "")
    is_cask = package.startswith("--cask ")
    pkg = package[len("--cask "):].strip() if is_cask else package.strip()
    installed_check = (
        f"brew list --cask {pkg} >/dev/null 2>&1" if is_cask else f"brew list --formula {pkg} >/dev/null 2>&1"
    )
    install_cmd = f"brew install {package}"
    upgrade_cmd = f"brew upgrade {package}" if not is_cask else f"brew upgrade --cask {pkg}"

    lines = [
        "#!/usr/bin/env bash",
        f"# ===== {name} 一键安装脚本（macOS / Bash）=====",
        f"# 安装优先级：官方方式 > Homebrew > 降级手动安装",
        "# 可重复运行：已安装时自动升级，不会破坏现有配置",
        "set -uo pipefail",
        "",
        f'echo "🪄 装了吗：开始安装 {name} (macOS) ..."',
        "",
        "# ---------- 1. 确保 Homebrew 可用（作为备选）----------",
        "if ! command -v brew >/dev/null 2>&1; then",
        '  echo "📦 未检测到 Homebrew，先安装（需输入登录密码）..."',
        '  /bin/bash -c "$(curl -fsSL https://raw.githubusercontent.com/Homebrew/install/HEAD/install.sh)"',
        "fi",
        "[ -x /opt/homebrew/bin/brew ] && eval \"$(/opt/homebrew/bin/brew shellenv)\"",
        "",
    ]

    # ---------- 2. 官方安装方式（优先）----------
    if official:
        lines += [
            "# ---------- 2. 官方安装方式（优先）----------",
            "OFFICIAL_OK=0",
        ]
        for cmd in official:
            lines += [
                f"if {cmd}; then",
                '  echo "  ✅ 官方安装步骤通过"',
                "  OFFICIAL_OK=1",
            ]
        lines += [
            "",
            "if [ $OFFICIAL_OK -eq 1 ]; then",
            '  echo "ℹ️  官方方式已执行，正在验证..."',
        ]
        for v in verify:
            lines += [
                f"  if {v} 2>/dev/null; then",
                '    echo "  ✅ 验证通过"',
                f'    echo "✅ {name} 安装完成（官方方式）"',
                "    exit 0",
                "  else",
                f'    echo "  [!] 验证未通过，继续尝试 Homebrew"',
            ]
        lines += ["  fi", "fi", ""]

    # ---------- 3. Homebrew 备选安装 ---------- #
    lines += [
        "# ---------- 3. Homebrew 备选安装 ----------",
        "BREW_OK=0",
        f"if {installed_check}; then",
        '  echo "ℹ️  检测到已安装，执行升级..."',
        f"  {upgrade_cmd} && BREW_OK=1 || true",
        "else",
        f"  echo \"📦 正在通过 Homebrew 安装 {name}（{recipe.get('label', 'Homebrew')}）...\"",
        f"  {install_cmd} && BREW_OK=1 || true",
        "fi",
        "",
        "# ---------- 4. 安装验证 ----------",
        'echo "🔍 正在验证安装结果..."',
        "VERIFY_OK=0",
    ]
    for v in verify:
        lines += [
            f"if {v} 2>/dev/null; then",
            '  echo "  ✅ 通过"',
            "  VERIFY_OK=1",
            "else",
            f'  echo "  [!] 验证命令失败：{v}"',
            "fi",
        ]
    lines += [
        "",
        'if [ $VERIFY_OK -eq 1 ]; then',
        f'  echo "✅ {name} 安装完成（Homebrew 方式）"',
        "  exit 0",
        "fi",
        "",
        "# ---------- 5. 降级方案（Homebrew 失败时）----------",
        'echo "⚠️  Homebrew 安装未成功，准备降级方案..."',
    ]
    if official_url:
        lines += [
            f'echo "👉 官方下载地址：{official_url}"',
            f'open "{official_url}" 2>/dev/null || true',
        ]
    lines += [
        'echo "📋 手动步骤：从官网下载安装包并双击安装，完成后重新打开终端并运行上方验证命令。"',
        "  exit 1",
        "",
    ]
    if env_lines:
        lines += ["# ---------- 6. 环境变量配置 ----------"] + env_lines
    lines += [f'echo "✅ {name} 安装流程结束。"']
    return "\n".join(lines)


def _build_linux_script(name: str, recipe: dict, ctx: dict[str, str]) -> str:
    package = render(recipe.get("package", ""), ctx)
    env_lines = [render(line, ctx) for line in recipe.get("env", [])]
    verify = [render(line, ctx) for line in recipe.get("verify", [])]
    lines = [
        "#!/usr/bin/env bash",
        f"# ===== {name} 一键安装脚本（Linux / Bash）=====",
        f"# 功能：使用 apt 安装 {name} → 配置环境变量 → 验证安装",
        "set -euo pipefail",
        "",
        f'echo "🪄 装了吗：开始安装 {name} ..."',
        "",
        "# ---------- 1. 检查 apt ----------",
        "if ! command -v apt-get >/dev/null 2>&1; then",
        '  echo "[X] 当前发行版没有 apt-get，请改用对应包管理器（dnf/yum/pacman）手动安装。"',
        "  exit 1",
        "fi",
        "SUDO=\"\"",
        "if [ \"$EUID\" -ne 0 ]; then SUDO=\"sudo\"; fi",
        "",
        "# ---------- 2. 安装 ----------",
        f'echo "📦 正在安装 {name}（{recipe.get("label", "APT")}）..."',
        "$SUDO apt-get update -y",
        f"$SUDO apt-get install -y {package}",
    ]
    if env_lines:
        lines += ["", "# ---------- 3. 环境变量配置 ----------"] + env_lines
    lines += ["", "# ---------- 4. 安装验证 ----------",
              'echo "🔍 正在验证安装结果..."']
    for cmd in verify:
        lines += [f"if {cmd} 2>/dev/null; then", '  echo "  ✅ 通过"', "else", f'  echo "  [!] 验证命令失败：{cmd}"', "fi"]
    lines += ["", f'echo "✅ {name} 安装流程结束！"']
    return "\n".join(lines)


def build_script(name: str, platform: str, recipe: dict, ctx: dict[str, str]) -> tuple[str, str]:
    kind = recipe.get("kind", "official")
    if kind == "custom":
        return render(recipe.get("script", ""), ctx), ("powershell" if platform == "windows" else "bash")
    if platform == "windows":
        return _build_windows_script(name, recipe, ctx), "powershell"
    if platform == "macos":
        return _build_macos_script(name, recipe, ctx), "bash"
    return _build_linux_script(name, recipe, ctx), "bash"


def _script_explains(name: str, recipe: dict, platform: str) -> list[str]:
    items = []
    kind = recipe.get("kind")
    label = recipe.get("label", "")
    if kind == "winget":
        items.append(f"自动检查 winget 是否可用，并用 `winget install` 安装 **{name}**（{label}）。")
    elif kind == "brew":
        items.append(f"安装优先级：官方方式 > Homebrew > 降级手动安装。官方安装可用则优先官方，否则用 Homebrew 备选；若 Homebrew 也失败，会自动打开 **{name}** 官网并给出手动降级步骤。")
    elif kind == "apt":
        items.append(f"使用 `apt-get` 安装 **{name}**（{label}），自动执行 `apt update`。")
    elif kind == "custom":
        items.append(f"按软件官方推荐方式安装 **{name}**（{label}）。")
    if recipe.get("env"):
        items.append("配置环境变量（PATH / JAVA_HOME / GOPATH 等），并写入 shell 或用户环境。")
    if recipe.get("verify"):
        items.append("自动执行安装验证命令，确认能正常输出版本号。")
    items.append("脚本可重复运行，已安装时会自动跳过或升级，不会破坏已有配置。")
    return items


def _manual_run_lines(platform: str, script_lang: str) -> list[str]:
    if platform == "windows":
        return [
            "1. 把上面的代码复制，保存为 `install.ps1`（编码选 UTF-8）。",
            "2. 打开 **PowerShell**（右键「以管理员身份运行」更稳）。",
            "3. 执行：",
            _fence("powershell", "Set-ExecutionPolicy -Scope Process Bypass -Force\n.\\install.ps1"),
            "或者直接点击本页的 **「一键安装」** 按钮，让装了吗帮你执行。",
        ]
    return [
        "1. 把上面的代码保存为 `install.sh`。",
        "2. 打开 **终端**，执行：",
        _fence("bash", "chmod +x install.sh\n./install.sh"),
        "或者直接点击本页的 **「一键安装」** 按钮，让装了吗帮你执行。",
    ]


def _faq_block(recipe: dict) -> list[str]:
    faq = recipe.get("faq") or [
        {"q": "安装失败怎么办？", "a": "把错误信息复制到反馈里，装了吗会尽快更新方案。"},
    ]
    lines: list[str] = []
    for item in faq:
        lines += [f"**Q：{item.get('q', '')}**", "", f"A：{item.get('a', '')}", ""]
    return lines


def build_official_markdown(software: dict, version: str, platform: str,
                            recipe: dict, official_url: str) -> str:
    name = software["name"]
    platform_label = PLATFORM_LABELS.get(platform, platform)
    commands = [render(c, {}) for c in recipe.get("commands", [])]
    verify = recipe.get("verify", [])
    notes = recipe.get("notes", [])
    lang = "powershell" if platform == "windows" else "bash"

    lines = [
        f"# {name} 安装方案 · {platform_label}",
        "",
        f"> 版本：{version_label(version)} ｜ 平台：{platform_label} ｜ 方式：官方安装包",
        "",
        "## 🚀 官方下载地址",
        "",
        f"**➡️ [{name} 官方下载页]({official_url})**",
        "",
        "这款软件推荐直接使用官方安装包，安装向导会处理好环境与随附组件，比脚本更稳。",
        "",
    ]
    if commands:
        lines += [
            "### 想偷懒？命令行一键装（可选）",
            "",
            f"如果你更喜欢命令行，可以在{platform_label}终端执行：",
            "",
            _fence(lang, "\n".join(commands)),
            "",
        ]
    lines += [
        "## 📥 安装步骤",
        "",
        "1. 打开上面的官方下载页，选择对应系统的安装包。",
        "2. 下载完成后双击安装，按向导默认选项一路「下一步」。",
        "3. 安装完成后重新打开终端，让环境变量生效。",
        "",
    ]
    if verify:
        lines += ["## ✅ 安装验证", "", _fence(lang, "\n".join(verify)), ""]
    if notes:
        lines += ["## 💡 小提示", ""] + [f"- {note}" for note in notes] + [""]
    lines += ["## 🆘 常见问题", ""] + _faq_block(recipe)
    lines += ["## 🎉 装完之后", "", "打开一个新终端，执行上面的验证命令，能看到版本号就大功告成。"]
    return "\n".join(lines).strip() + "\n"


def build_generic_markdown(software: dict, version: str, platform: str) -> str:
    """未收录软件的兜底方案：帮用户搜索包管理器并给出官方文档入口。"""
    name = software["name"]
    platform_label = PLATFORM_LABELS.get(platform, platform)
    search_cmd = {
        "windows": f"winget search {name}",
        "macos": f"brew search {name}",
        "linux": f"apt-cache search {name}",
    }.get(platform, f"brew search {name}")
    lang = "powershell" if platform == "windows" else "bash"
    if platform == "windows":
        script = f"""# ===== {name} 安装脚本（Windows，未收录软件通用版）=====
$ErrorActionPreference = "Continue"
Write-Host "🔎 正在 winget 中搜索 {name} ..." -ForegroundColor Cyan
winget search {name}
Write-Host ""
Write-Host "👉 在上面的结果里找到对应的包 ID（第二列），然后执行：" -ForegroundColor Green
Write-Host "   winget install --id <包ID> -e --accept-source-agreements --accept-package-agreements"
"""
    else:
        script = f"""#!/usr/bin/env bash
# ===== {name} 安装脚本（{platform_label}，未收录软件通用版）=====
set -uo pipefail
echo "🔎 正在搜索 {name} ..."
{search_cmd} || true
echo ""
echo "👉 找到对应包名后执行对应安装命令（brew install / sudo apt-get install）。"
"""
    script_type = "powershell" if platform == "windows" else "bash"
    lines = [
        f"# {name} 安装方案 · {platform_label}",
        "",
        f"> 版本：{version_label(version)} ｜ 平台：{platform_label} ｜ 方式：通用搜索脚本",
        "",
        "## 🚀 通用安装脚本",
        "",
        "这个软件还没被收录进「装了吗」的精装方案，先给你一个通用搜索脚本：",
        "",
        _fence(script_type, script),
        "",
        "## 📋 接下来怎么做",
        "",
        f"1. 运行脚本，看看包管理器里有没有现成的 **{name}**。",
        "2. 有的话复制对应的包 ID / 包名，按提示安装即可。",
        "3. 没有的话访问官网下载安装包，或把软件名反馈给我们，下一版就收录。",
        "",
        "## ✅ 安装验证",
        "",
        "安装完成后重新打开终端，执行软件自带的 `--version` 或 `-v` 命令确认。",
        "",
        "## 🆘 常见问题",
        "",
        f"**Q：搜索不到 {name}？**",
        "",
        "A：说明包管理器源里没有，建议去官网下载安装包，并在反馈里告诉我们，我们会补上精装方案。",
    ]
    return "\n".join(lines).strip() + "\n"


def build_fallback_plan(software: dict, version: str, platform: str) -> dict:
    preset = preset_by_slug(software.get("slug", ""))
    recipe = (preset or {}).get("recipe", {}).get(platform)
    official_url = ""
    if preset:
        official_url = (preset.get("download_urls") or {}).get(platform) or preset.get("official_url", "")
    else:
        official_url = software.get("official_url") or ""

    if not recipe:
        markdown = build_generic_markdown(software, version, platform)
        script_match = re.search(r"```(powershell|bash)\n(.*?)\n```", markdown, re.S)
        script = script_match.group(2) if script_match else ""
        script_type = script_match.group(1) if script_match else ("powershell" if platform == "windows" else "bash")
        return {
            "markdown": markdown,
            "script": script,
            "script_type": script_type,
            "install_method": "script",
            "official_url": official_url,
            "model": "",
            "generated_by": "fallback",
        }

    ctx = version_context(version, recipe)
    ctx["official_url"] = official_url or software.get("official_url", "")
    kind = recipe.get("kind")
    if kind == "official" or software.get("install_method") == "official_link":
        markdown = build_official_markdown(software, version, platform, recipe, official_url or software.get("official_url", ""))
        return {
            "markdown": markdown,
            "script": "",
            "script_type": "powershell" if platform == "windows" else "bash",
            "install_method": "official_link",
            "official_url": official_url,
            "model": "",
            "generated_by": "fallback",
        }

    script, script_type = build_script(software["name"], platform, recipe, ctx)
    verify = [render(c, ctx) for c in recipe.get("verify", [])]
    env_lines = [render(c, ctx) for c in recipe.get("env", [])]
    notes = recipe.get("notes", [])
    platform_label = PLATFORM_LABELS.get(platform, platform)

    lines = [
        f"# {software['name']} 安装方案 · {platform_label}",
        "",
        f"> 版本：{version_label(version)} ｜ 平台：{platform_label} ｜ 安装方式：{recipe.get('label', '一键脚本')}",
        "",
        "## 🚀 一键安装脚本",
        "",
        "复制下面的脚本，或直接点「一键安装」让装了吗帮你跑：",
        "",
        _fence(script_type, script),
        "",
        "## 📋 脚本做了什么",
        "",
    ]
    lines += [f"- {item}" for item in _script_explains(software["name"], recipe, platform)] + [""]
    lines += ["## 🖐 手动运行方式", ""] + _manual_run_lines(platform, script_type) + [""]
    if verify:
        lines += [
            "## ✅ 安装验证",
            "",
            _fence(script_type, "\n".join(verify)),
            "",
            "**成功标志**：能正常输出版本号，没有 `command not found` / `不是内部或外部命令`。",
            "",
        ]
    if env_lines:
        lines += [
            "## 🌱 环境变量",
            "",
            "脚本已经帮你配置好下面这些环境变量；如果新开终端仍然找不到命令，可以手动执行一次：",
            "",
            _fence(script_type, "\n".join(env_lines)),
            "",
        ]
    if notes:
        lines += ["## 💡 小提示", ""] + [f"- {note}" for note in notes] + [""]
    lines += ["## 🆘 常见问题", ""] + _faq_block(recipe)
    lines += [
        "## 🎉 装完之后",
        "",
        f"1. 重新打开一个终端（让环境变量生效）。",
        f"2. 执行上方的验证命令，确认 **{software['name']}** 正常工作。",
    ]
    return {
        "markdown": "\n".join(lines).strip() + "\n",
        "script": script,
        "script_type": script_type,
        "install_method": "script",
        "official_url": official_url,
        "model": "",
        "generated_by": "fallback",
    }


# ----------------------------- AI -----------------------------

PLAN_SYSTEM_PROMPT = """你是「装了吗」的首席安装工程师，专门帮中国学生一键安装开发软件。
你说话轻松、务实，但安装方案必须严谨、可直接执行。
你只输出一个 JSON 对象，不要输出任何解释，不要使用 markdown 代码围栏包裹整个 JSON。

平台优先级规则：
- macOS：安装优先级为「官方方式 > Homebrew > 降级手动安装」。官方有 .pkg / 官网下载时优先官方；Homebrew 仅作备选；若 Homebrew 失败，必须在方案里写出官方下载链接与手动降级步骤。"""

PLAN_USER_TEMPLATE = """请为下面的软件生成一份完整安装方案（中文）：

- 软件名称：{name}
- 目标版本：{version}（latest 表示最新稳定版）
- 目标平台：{platform}
- 软件类别：{category}
- 推荐安装方式（仅供参考）：{recipe_hint}
- 官方下载页：{official_url}

硬性要求：
1. 只讲安装本身：禁止软件介绍、功能评价、学习资源、课程、教程推荐。
2. 如果该软件有官方图形安装包（如 VS Code、IntelliJ IDEA、Docker Desktop），install_method 必须为 "official_link"，给出官方下载链接和验证方式，script 留空。
3. 否则 install_method 为 "script"，生成可在本地直接执行的脚本：
   - Windows 用 PowerShell，macOS/Linux 用 Bash；
   - 每段关键命令都要有中文注释；
   - 包含环境变量配置（PATH、JAVA_HOME 等，按需）；
   - 包含安装验证命令，以及常见失败的处理提示；
   - 脚本要幂等（重复运行不破坏环境）。
4. markdown 必须是完整方案，包含这些章节（用二级标题）：
   「🚀 一键安装脚本」「📋 脚本做了什么」「🖐 手动运行方式」「✅ 安装验证」「🌱 环境变量」「🆘 常见问题」「🎉 装完之后」。
   如果 install_method 为 official_link，则用「🚀 官方下载地址」「📥 安装步骤」替代脚本章节。
5. markdown 中必须原样包含 script 的代码块（三反引号 + powershell 或 bash 语言标记），并加一句提示可点「一键安装」。
6. 版本号以给定目标版本为准；若版本不适用于该平台，要在方案里明确提示。
7. macOS 平台：安装优先级为 官方方式 > Homebrew > 降级手动安装。官方有 .pkg / 官网下载时优先官方安装；Homebrew 仅作备选；若 Homebrew 失败，必须在方案里写明官方下载链接与手动降级步骤（不要只给 brew 一条路）。

只输出如下 JSON（script 里换行用 \\n 转义，不要出现未转义的双引号问题）：
{{"install_method": "script 或 official_link", "script_type": "powershell 或 bash", "script": "...", "markdown": "...", "official_url": "..."}}"""


def build_ai_messages(software: dict, version: str, platform: str, preset: dict | None, recipe: dict | None) -> list[dict]:
    name = software["name"]
    hint = "无（未收录软件，按官方文档给出通用方案）"
    official_url = software.get("official_url") or ""
    if preset:
        official_url = (preset.get("download_urls") or {}).get(platform) or preset.get("official_url", official_url)
    if recipe:
        hint = f"{recipe.get('kind')} / {recipe.get('label', '')} / 包：{recipe.get('package', '')}"
        if recipe.get("kind") == "official":
            hint += "（有官方图形安装包，优先官网下载）"
    user = PLAN_USER_TEMPLATE.format(
        name=name,
        version=version,
        platform=PLATFORM_LABELS.get(platform, platform),
        category=software.get("category", "开发工具"),
        recipe_hint=hint,
        official_url=official_url or "无",
    )
    return [{"role": "system", "content": PLAN_SYSTEM_PROMPT}, {"role": "user", "content": user}]


def _strip_code_fence(text: str) -> str:
    text = (text or "").strip()
    fence = re.match(r"^```[a-zA-Z]*\s*\n(.*?)\n```$", text, re.S)
    return fence.group(1) if fence else text


def normalize_ai_result(data: dict, software: dict, version: str, platform: str,
                        preset: dict | None, recipe: dict | None) -> dict:
    official_url = ""
    if preset:
        official_url = (preset.get("download_urls") or {}).get(platform) or preset.get("official_url", "")
    official_url = str(data.get("official_url") or official_url or software.get("official_url") or "")

    force_official = bool(recipe and recipe.get("kind") == "official")
    install_method = str(data.get("install_method") or ("official_link" if force_official else "script"))
    if force_official:
        install_method = "official_link"

    script = _strip_code_fence(str(data.get("script") or ""))
    script_type = str(data.get("script_type") or ("bash" if platform != "windows" else "powershell"))
    script_type = "powershell" if platform == "windows" else "bash"
    markdown = str(data.get("markdown") or "").strip()

    if install_method == "official_link":
        script = ""
        if not markdown:
            markdown = f"# {software['name']} 安装方案\n\n## 🚀 官方下载地址\n\n{official_url}\n"
        return {
            "markdown": markdown + ("\n" if not markdown.endswith("\n") else ""),
            "script": "",
            "script_type": script_type,
            "install_method": "official_link",
            "official_url": official_url,
            "generated_by": "ai",
        }

    if not script:
        fence = re.search(r"```(?:powershell|ps1|bash|sh|shell)\n(.*?)\n```", markdown, re.S)
        if fence:
            script = fence.group(1)
        else:
            script = ""
    if not script:
        # AI 没给脚本，退回规则引擎，避免「一键安装」空转
        fallback = build_fallback_plan(software, version, platform)
        fallback["generated_by"] = "fallback"
        return fallback

    if not markdown:
        markdown = build_fallback_plan(software, version, platform)["markdown"]
    elif "```" not in markdown:
        block = _fence(script_type, script)
        insert = f"## 🚀 一键安装脚本\n\n{block}\n\n"
        idx = markdown.find("\n## ")
        markdown = markdown[:idx + 1] + insert + markdown[idx + 1:] if idx != -1 else markdown + "\n\n" + insert

    if not markdown.endswith("\n"):
        markdown += "\n"
    return {
        "markdown": markdown,
        "script": script,
        "script_type": script_type,
        "install_method": "script",
        "official_url": official_url,
        "generated_by": "ai",
    }


async def generate_plan(software: dict, version: str, platform: str) -> dict:
    """先生成 AI 方案，失败/未配置则回退规则引擎。"""
    preset = preset_by_slug(software.get("slug", ""))
    recipe = (preset or {}).get("recipe", {}).get(platform)

    if ai.client.configured:
        try:
            messages = build_ai_messages(software, version, platform, preset, recipe)
            content = await ai.client.chat(messages, temperature=0.15, max_tokens=6000)
            data = ai.extract_json(content)
            if data is None:
                data = {"markdown": content}
            result = normalize_ai_result(data, software, version, platform, preset, recipe)
            result["model"] = ai.client.model
            return result
        except Exception as exc:  # noqa: BLE001
            log(f"AI 生成失败，使用规则引擎兜底: {exc}")
            fallback = build_fallback_plan(software, version, platform)
            fallback["generated_by"] = "fallback"
            fallback["model"] = ""
            fallback["ai_error"] = str(exc)[:300]
            return fallback

    result = build_fallback_plan(software, version, platform)
    result["model"] = ""
    return result
