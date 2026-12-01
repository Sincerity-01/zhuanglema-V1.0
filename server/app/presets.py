"""预置软件与各平台安装配方。

配方同时承担两个职责：
1. 首次启动时写入 SQLite（软件、别名、版本源、官方下载页）；
2. AI 不可用时，规则引擎据此拼装高质量 Markdown 安装方案（脚本带中文注释 / 环境变量 / 验证 / FAQ）。
"""
from __future__ import annotations

PLATFORM_LABELS = {"windows": "Windows", "macos": "macOS", "linux": "Linux"}
PLATFORMS = ["windows", "macos", "linux"]

# 每个配方支持的 kind：
#   winget / brew / apt  —— 由 planner 生成标准安装脚本
#   custom               —— 使用 script 字段的完整脚本
#   official             —— 只给官方下载页（附可选命令行快捷方式）
PRESETS: list[dict] = [
    {
        "slug": "mysql",
        "name": "MySQL",
        "aliases": ["mysql", "mysql server", "mysql数据库", "mysql server community", "mysql installer"],
        "category": "数据库",
        "source_type": "github",
        "source_ref": "mysql/mysql-server",
        "official_url": "https://dev.mysql.com/downloads/installer/",
        "install_method": "script",
        "known_versions": ["9.4.0", "8.4.6", "8.0.43", "5.7.44"],
        "recipe": {
            "windows": {
                "kind": "winget", "package": "Oracle.MySQL", "label": "winget（Oracle.MySQL）",
                "requires_admin": True,
                "env": [
                    '# 把 MySQL 的 bin 目录加入当前会话 PATH（新开终端前先执行一次）',
                    '$mysqlBin = "C:\\Program Files\\MySQL\\MySQL Server 8.4\\bin"',
                    'if (Test-Path $mysqlBin) { $env:Path = "$env:Path;$mysqlBin" }',
                ],
                "verify": ["mysql --version", "Get-Service -Name MySQL* | Select-Object Name,Status"],
                "notes": ["安装器会提示设置 root 密码，请务必记住。", "默认端口 3306，若被占用请在安装向导中修改。"],
                "faq": [
                    {"q": "winget 提示找不到 Oracle.MySQL？", "a": "先执行 `winget search mysql` 查看可用源，或直接使用方案里的官方下载页安装。"},
                    {"q": "安装后 `mysql` 命令不可用？", "a": "重新打开终端，或把 `C:\\Program Files\\MySQL\\MySQL Server 8.4\\bin` 手动加入系统环境变量 Path。"},
                ],
            },
            "macos": {
                "kind": "brew", "package": "mysql", "label": "Homebrew（brew install mysql）",
                "env": ["# 将 MySQL 加入 PATH（Apple Silicon）", 'export PATH="/opt/homebrew/opt/mysql/bin:$PATH"'],
                "verify": ["mysql --version", "brew services list | grep mysql"],
                "notes": ["首次安装后执行 `brew services start mysql` 可开机自启。", "root 默认无密码，建议执行 `mysql_secure_installation` 加固。"],
                "faq": [{"q": "启动失败提示端口占用？", "a": "`lsof -i :3306` 查看占用进程，结束它或修改 my.cnf 中的端口。"}],
            },
            "linux": {
                "kind": "apt", "package": "mysql-server", "label": "APT（mysql-server）",
                "verify": ["mysql --version", "sudo systemctl status mysql --no-pager"],
                "notes": ["Ubuntu/Debian 通过 apt 安装，安装完成后服务默认已启动。", "使用 `sudo mysql` 可直接以 root 身份登录。"],
                "faq": [{"q": "apt 源里版本比较旧怎么办？", "a": "可改用 MySQL 官方 APT 仓库，或使用 Docker 运行最新版。"}],
            },
        },
    },
    {
        "slug": "nodejs",
        "name": "Node.js",
        "aliases": ["node", "nodejs", "node.js", "npm", "node环境"],
        "category": "运行时",
        "source_type": "nodejs",
        "source_ref": "https://nodejs.org/dist/index.json",
        "official_url": "https://nodejs.org/zh-cn/download",
        "install_method": "script",
        "known_versions": ["24.4.1", "22.17.0", "20.19.4", "18.20.8"],
        "recipe": {
            "windows": {
                "kind": "winget", "package": "OpenJS.NodeJS.LTS", "label": "winget（OpenJS.NodeJS.LTS）",
                "requires_admin": True,
                "env": [
                    '# npm 全局包目录（避免全局安装时权限报错）',
                    'npm config set prefix "$env:APPDATA\\npm"',
                    'if ($env:Path -notlike "*$env:APPDATA\\npm*") { $env:Path = "$env:Path;$env:APPDATA\\npm" }',
                ],
                "verify": ["node -v", "npm -v"],
                "notes": ["winget 默认安装 LTS 版本，长期支持更稳。", "需要多版本切换时，可再安装 nvm-windows。"],
                "faq": [
                    {"q": "安装后 `node` 命令找不到？", "a": "关闭并重新打开终端，让 PATH 生效；仍不行就重启电脑。"},
                    {"q": "`npm install -g` 报权限错误？", "a": "确认已执行脚本中的 `npm config set prefix`，并以管理员身份运行终端。"},
                ],
            },
            "macos": {
                "kind": "custom",
                "label": "nvm + Node.js（可精确选择版本）",
                "script": """#!/usr/bin/env bash
# ===== Node.js 一键安装脚本（macOS，使用 nvm 精确安装指定版本）=====
set -euo pipefail

VERSION="{target_version}"

# 1. 安装并加载 nvm（已安装则跳过）
export NVM_DIR="$HOME/.nvm"
if [ ! -s "$NVM_DIR/nvm.sh" ]; then
  echo "📦 未检测到 nvm，正在安装 nvm..."
  curl -o- https://raw.githubusercontent.com/nvm-sh/nvm/v0.40.3/install.sh | bash
fi
. "$NVM_DIR/nvm.sh"

# 2. 让新终端自动加载 nvm
for rc in "$HOME/.zshrc" "$HOME/.bashrc"; do
  [ -f "$rc" ] && grep -q 'NVM_DIR' "$rc" || echo 'export NVM_DIR="$HOME/.nvm"; [ -s "$NVM_DIR/nvm.sh" ] && . "$NVM_DIR/nvm.sh"' >> "$rc"
done

# 3. 安装指定版本（latest 表示最新 LTS）
if [ "$VERSION" = "latest" ] || [ "$VERSION" = "stable" ]; then
  nvm install --lts
  nvm alias default 'lts/*'
else
  nvm install "$VERSION"
  nvm alias default "$VERSION"
fi

# 4. 验证
echo "✅ 安装完成："
node -v
npm -v
""",
                "env": [
                    '# 当前终端立即生效（新终端会自动加载）',
                    'export NVM_DIR="$HOME/.nvm"',
                    '[ -s "$NVM_DIR/nvm.sh" ] && . "$NVM_DIR/nvm.sh"',
                ],
                "verify": ["node -v", "npm -v", "nvm --version"],
                "notes": ["nvm 支持随时 `nvm install 18` 切换版本。", "项目目录可以放 `.nvmrc` 文件自动切版本。"],
                "faq": [{"q": "提示 `nvm: command not found`？", "a": "执行 `source ~/.zshrc` 或重新打开终端。"}],
            },
            "linux": {
                "kind": "custom",
                "label": "nvm + Node.js（可精确选择版本）",
                "script": """#!/usr/bin/env bash
# ===== Node.js 一键安装脚本（Linux，使用 nvm 精确安装指定版本）=====
set -euo pipefail

VERSION="{target_version}"

# 1. 安装 nvm
export NVM_DIR="$HOME/.nvm"
if [ ! -s "$NVM_DIR/nvm.sh" ]; then
  echo "📦 正在安装 nvm..."
  curl -o- https://raw.githubusercontent.com/nvm-sh/nvm/v0.40.3/install.sh | bash
fi
. "$NVM_DIR/nvm.sh"
grep -q 'NVM_DIR' "$HOME/.bashrc" || echo 'export NVM_DIR="$HOME/.nvm"; [ -s "$NVM_DIR/nvm.sh" ] && . "$NVM_DIR/nvm.sh"' >> "$HOME/.bashrc"

# 2. 安装 Node.js
if [ "$VERSION" = "latest" ] || [ "$VERSION" = "stable" ]; then
  nvm install --lts
  nvm alias default 'lts/*'
else
  nvm install "$VERSION"
  nvm alias default "$VERSION"
fi

# 3. 验证
node -v
npm -v
""",
                "verify": ["node -v", "npm -v"],
                "notes": ["nvm 安装在用户目录，不需要 sudo。"],
                "faq": [{"q": "下载很慢？", "a": "可给 nvm 设置国内镜像：`export NVM_NODEJS_ORG_MIRROR=https://npmmirror.com/mirrors/node`。"}],
            },
        },
    },
    {
        "slug": "python",
        "name": "Python",
        "aliases": ["python", "python3", "py", "cpython", "python环境"],
        "category": "运行时",
        "source_type": "github",
        "source_ref": "python/cpython",
        "official_url": "https://www.python.org/downloads/",
        "install_method": "script",
        "known_versions": ["3.13.5", "3.12.11", "3.11.13", "3.10.18"],
        "recipe": {
            "windows": {
                "kind": "winget", "package": "Python.Python.{major_minor}", "label": "winget（Python.Python.3.x）",
                "requires_admin": True,
                "defaults": {"major_minor": "3.12"},
                "env": [
                    '# 允许直接使用 python / pip 命令（安装器未勾选 PATH 时补上）',
                    '$pyDir = "$env:LOCALAPPDATA\\Programs\\Python\\Python{major_minor}"',
                    'if (Test-Path $pyDir) { $env:Path = "$env:Path;$pyDir;$pyDir\\Scripts" }',
                ],
                "verify": ["python --version", "pip --version"],
                "notes": ["安装包自带 pip 和 venv，可直接创建虚拟环境。", "建议用 `py -3 -m venv .venv` 管理项目依赖。"],
                "faq": [
                    {"q": "`python` 打开的是微软商店？", "a": "在「设置 → 应用 → 应用执行别名」里关闭 python.exe 别名，或使用 `py` 启动器。"},
                    {"q": "pip 下载慢？", "a": "执行 `pip config set global.index-url https://pypi.tuna.tsinghua.edu.cn/simple` 切换镜像。"},
                ],
            },
            "macos": {
                "kind": "brew", "package": "python@{major_minor}", "label": "Homebrew（python@3.x）",
                "defaults": {"major_minor": "3.12"},
                "env": [
                    '# 使用 Homebrew Python 作为默认 python3（写入 shell 配置）',
                    'echo \'export PATH="/opt/homebrew/opt/python@{major_minor}/libexec/bin:$PATH"\' >> ~/.zshrc',
                    'export PATH="/opt/homebrew/opt/python@{major_minor}/libexec/bin:$PATH"',
                ],
                "verify": ["python3 --version", "pip3 --version"],
                "notes": ["Homebrew 的 Python 默认是 `python3`，不会覆盖系统 Python 3。"],
                "faq": [{"q": "有多个 Python 版本冲突？", "a": "使用 `pyenv` 或虚拟环境隔离，避免改系统 Python。"}],
            },
            "linux": {
                "kind": "apt", "package": "python3 python3-pip python3-venv", "label": "APT（python3 + pip + venv）",
                "verify": ["python3 --version", "pip3 --version"],
                "notes": ["Ubuntu/Debian 自带 Python，此脚本补齐 pip 和 venv。", "需要更高版本时建议使用 pyenv 或 deadsnakes PPA。"],
                "faq": [{"q": "提示 externally-managed-environment？", "a": "使用虚拟环境：`python3 -m venv .venv && source .venv/bin/activate`。"}],
            },
        },
    },
    {
        "slug": "java",
        "name": "Java (JDK)",
        "aliases": ["java", "jdk", "openjdk", "temurin", "java环境", "jdk21"],
        "category": "运行时",
        "source_type": "adoptium",
        "source_ref": "https://api.adoptium.net/v3/info/release_names?page_size=20&sort_order=DESC&project=jdk",
        "official_url": "https://adoptium.net/zh-CN/temurin/releases/",
        "install_method": "script",
        "known_versions": ["21.0.7", "17.0.15", "11.0.27", "8.0.452"],
        "recipe": {
            "windows": {
                "kind": "winget", "package": "EclipseAdoptium.Temurin.{major}.JDK", "label": "winget（Temurin JDK）",
                "requires_admin": True,
                "defaults": {"major": "21"},
                "env": [
                    '# 写入 JAVA_HOME（安装到默认目录时生效）',
                    '$jdk = Get-ChildItem "C:\\Program Files\\Eclipse Adoptium" -Directory -ErrorAction SilentlyContinue | Sort-Object Name -Descending | Select-Object -First 1',
                    'if ($jdk) {',
                    '  [Environment]::SetEnvironmentVariable("JAVA_HOME", $jdk.FullName, "User")',
                    '  $env:JAVA_HOME = $jdk.FullName',
                    '  $env:Path = "$env:Path;$($jdk.FullName)\\bin"',
                    '}',
                ],
                "verify": ["java -version", "echo $env:JAVA_HOME"],
                "notes": ["选择 21 表示长期支持版（LTS），企业项目首选。", "安装后需重新打开终端，JAVA_HOME 才会全局生效。"],
                "faq": [{"q": "`java -version` 显示旧版本？", "a": "检查 PATH 中是否有更早的 Java 路径，把 `%JAVA_HOME%\\bin` 移到最前面。"}],
            },
            "macos": {
                "kind": "brew", "package": "--cask temurin@{major}", "label": "Homebrew Cask（Temurin）",
                "defaults": {"major": "21"},
                "env": [
                    '# 让终端使用指定 JDK',
                    'export JAVA_HOME=$(/usr/libexec/java_home -v {major} 2>/dev/null || echo "")',
                    '[ -n "$JAVA_HOME" ] && echo "export JAVA_HOME=\\"$JAVA_HOME\\"" >> ~/.zshrc',
                ],
                "verify": ["java -version", "/usr/libexec/java_home -V"],
                "notes": ["macOS 可同时安装多个 JDK，用 `/usr/libexec/java_home -v 17` 切换。"],
                "faq": [{"q": "提示无法打开，因为无法验证开发者？", "a": "到「系统设置 → 隐私与安全性」点击「仍要打开」。"}],
            },
            "linux": {
                "kind": "apt", "package": "openjdk-{major}-jdk", "label": "APT（openjdk）",
                "defaults": {"major": "21"},
                "env": [
                    '# 写入 JAVA_HOME（APT 安装路径）',
                    'echo "export JAVA_HOME=/usr/lib/jvm/java-{major}-openjdk-amd64" >> ~/.bashrc',
                    'export JAVA_HOME=/usr/lib/jvm/java-{major}-openjdk-amd64',
                ],
                "verify": ["java -version", "javac -version"],
                "notes": ["如果 apt 找不到对应版本，可改用 Temurin 官方仓库或 SDKMAN。"],
                "faq": [{"q": "需要切换多个 JDK？", "a": "`sudo update-alternatives --config java` 交互式切换。"}],
            },
        },
    },
    {
        "slug": "git",
        "name": "Git",
        "aliases": ["git", "git版本控制", "git客户端"],
        "category": "开发工具",
        "source_type": "github",
        "source_ref": "git/git",
        "official_url": "https://git-scm.com/downloads",
        "install_method": "script",
        "known_versions": ["2.50.1", "2.49.1", "2.48.1", "2.47.3"],
        "recipe": {
            "windows": {
                "kind": "winget", "package": "Git.Git", "label": "winget（Git.Git）",
                "requires_admin": True,
                "env": [
                    '# 配置默认分支名与换行符（推荐）',
                    'git config --global init.defaultBranch main',
                    'git config --global core.autocrlf true',
                ],
                "verify": ["git --version", "git config --global --list"],
                "notes": ["安装时默认会带 Git Bash，可在开始菜单找到。", "首次提交前记得配置 `user.name` 和 `user.email`。"],
                "faq": [{"q": "`git` 命令中文乱码？", "a": "执行 `git config --global core.quotepath false`。"}],
            },
            "macos": {
                "kind": "brew", "package": "git", "label": "Homebrew（git）",
                "env": [
                    '# 配置默认分支名',
                    'git config --global init.defaultBranch main',
                ],
                "verify": ["git --version"],
                "notes": ["macOS 自带 git，但版本较旧，Homebrew 安装的是最新版。"],
                "faq": [{"q": "提示需要 Xcode Command Line Tools？", "a": "执行 `xcode-select --install` 后重试。"}],
            },
            "linux": {
                "kind": "apt", "package": "git", "label": "APT（git）",
                "env": ["git config --global init.defaultBranch main"],
                "verify": ["git --version"],
                "notes": ["安装后建议配置用户名和邮箱：`git config --global user.name \"你的名字\"`。"],
                "faq": [{"q": "apt 版本太旧？", "a": "添加 git-core PPA 或使用源码编译。"}],
            },
        },
    },
    {
        "slug": "maven",
        "name": "Maven",
        "aliases": ["maven", "apache maven", "mvn", "maven构建工具"],
        "category": "开发工具",
        "source_type": "maven",
        "source_ref": "org.apache.maven:maven-core",
        "official_url": "https://maven.apache.org/download.cgi",
        "install_method": "script",
        "known_versions": ["3.9.9", "3.9.6", "3.8.8"],
        "recipe": {
            "windows": {
                "kind": "winget", "package": "Apache.Maven", "label": "winget（Apache.Maven）",
                "requires_admin": True,
                "env": [
                    '# 定位 Maven 安装目录并写入 MAVEN_HOME',
                    '$mvn = Get-ChildItem "C:\\Program Files" -Directory -Filter "apache-maven*" -ErrorAction SilentlyContinue | Sort-Object Name -Descending | Select-Object -First 1',
                    'if ($mvn) {',
                    '  [Environment]::SetEnvironmentVariable("MAVEN_HOME", $mvn.FullName, "User")',
                    '  $env:MAVEN_HOME = $mvn.FullName',
                    '  $env:Path = "$env:Path;$($mvn.FullName)\\bin"',
                    '}',
                ],
                "verify": ["mvn -v"],
                "notes": ["MAVEN_HOME 配置好后，IDEA 可自动识别本地 Maven。", "建议配置国内镜像加速依赖下载。"],
                "faq": [{"q": "`mvn` 不是内部或外部命令？", "a": "重新打开终端；仍不行就把 Maven 的 bin 目录手动加入系统 Path。"}],
            },
            "macos": {
                "kind": "brew", "package": "maven", "label": "Homebrew（maven）",
                "env": ["export MAVEN_HOME=$(brew --prefix maven)", 'export PATH="$MAVEN_HOME/bin:$PATH"'],
                "verify": ["mvn -v"],
                "notes": ["`~/.m2/settings.xml` 可配置阿里云镜像。"],
                "faq": [{"q": "依赖下载慢？", "a": "在 settings.xml 的 mirrors 中加入阿里云仓库地址。"}],
            },
            "linux": {
                "kind": "apt", "package": "maven", "label": "APT（maven）",
                "verify": ["mvn -v"],
                "notes": ["apt 版本稳定，够用；需要新版可下载官方二进制包。"],
                "faq": [{"q": "JAVA_HOME 未设置？", "a": "先安装 JDK，并 `export JAVA_HOME=/usr/lib/jvm/java-21-openjdk-amd64`。"}],
            },
        },
    },
    {
        "slug": "redis",
        "name": "Redis",
        "aliases": ["redis", "redis server", "redis缓存"],
        "category": "数据库",
        "source_type": "github",
        "source_ref": "redis/redis",
        "official_url": "https://redis.io/downloads/",
        "install_method": "script",
        "known_versions": ["8.0.3", "7.4.4", "7.2.9", "6.2.16"],
        "recipe": {
            "windows": {
                "kind": "custom",
                "label": "Docker（Windows 无官方原生版）",
                "script": """# ===== Redis 一键安装脚本（Windows，通过 Docker 运行）=====
$ErrorActionPreference = "Stop"
Write-Host "ℹ️  Redis 官方不提供 Windows 原生安装包，这里用 Docker 跑一个标准 Redis。" -ForegroundColor Cyan

# 1. 检查 Docker
if (-not (Get-Command docker -ErrorAction SilentlyContinue)) {
    Write-Host "[!] 未检测到 Docker，正在尝试安装 Docker Desktop..." -ForegroundColor Yellow
    winget install --id Docker.DockerDesktop -e --accept-source-agreements --accept-package-agreements
    Write-Host "👉 请启动 Docker Desktop，等待托盘图标变绿后重新运行本脚本。" -ForegroundColor Green
    exit 0
}

# 2. Docker 服务是否已启动
docker info *> $null
if ($LASTEXITCODE -ne 0) {
    Write-Host "[!] Docker 引擎未启动，请先打开 Docker Desktop。" -ForegroundColor Red
    exit 1
}

# 3. 启动 Redis 容器（已存在则直接启动）
$exists = docker ps -a --filter "name=^redis$" --format "{{.Names}}"
if ($exists -eq "redis") {
    docker start redis | Out-Null
} else {
    docker run -d --name redis -p 6379:6379 --restart unless-stopped redis:7
}

# 4. 验证
Start-Sleep -Seconds 2
Write-Host "✅ 验证 Redis："
docker exec redis redis-cli ping
""",
                "env": [
                    '# （可选）让 redis-cli 在本机可用：把以下命令放进 PowerShell 配置文件',
                    '# docker exec -it redis redis-cli',
                ],
                "verify": ["docker exec redis redis-cli ping"],
                "notes": ["默认端口 6379，数据保存在 Docker 卷中。", "如果只是学习，也可用 WSL2 安装 redis-server。"],
                "faq": [
                    {"q": "Docker Desktop 需要 WSL2 或 Hyper-V？", "a": "Windows 11 家庭版默认使用 WSL2，Docker 安装时会提示安装。"},
                    {"q": "想用原生 Windows 版？", "a": "可考虑 Memurai，但协议与 Redis 略有差异，学习建议用 Docker。"},
                ],
            },
            "macos": {
                "kind": "brew", "package": "redis", "label": "Homebrew（redis）",
                "verify": ["redis-server --version", "redis-cli ping"],
                "notes": ["执行 `brew services start redis` 可后台常驻。"],
                "faq": [{"q": "redis-cli 连接被拒绝？", "a": "先 `brew services start redis`，或手动 `redis-server`。"}],
            },
            "linux": {
                "kind": "apt", "package": "redis-server", "label": "APT（redis-server）",
                "verify": ["redis-server --version", "redis-cli ping"],
                "notes": ["安装后默认随系统启动，配置文件在 /etc/redis/redis.conf。"],
                "faq": [{"q": "生产环境如何设置密码？", "a": "修改 requirepass 配置，并开启 protected-mode。"}],
            },
        },
    },
    {
        "slug": "docker",
        "name": "Docker",
        "aliases": ["docker", "docker desktop", "docker容器", "容器引擎"],
        "category": "开发工具",
        "source_type": "github",
        "source_ref": "docker/compose",
        "official_url": "https://www.docker.com/products/docker-desktop/",
        "download_urls": {
            "windows": "https://www.docker.com/products/docker-desktop/",
            "macos": "https://www.docker.com/products/docker-desktop/",
            "linux": "https://docs.docker.com/engine/install/",
        },
        "install_method": "official_link",
        "known_versions": ["latest", "4.43.0", "4.42.1"],
        "recipe": {
            "windows": {
                "kind": "official", "label": "官方安装包（Docker Desktop）",
                "commands": [
                    "# 可选：用 winget 静默安装",
                    "winget install --id Docker.DockerDesktop -e --accept-source-agreements --accept-package-agreements",
                ],
                "verify": ["docker --version", "docker info"],
                "notes": ["Windows 11 家庭版会自动使用 WSL2 后端。", "安装完成后需要重启或注销一次。"],
                "faq": [{"q": "启动报 WSL2 未安装？", "a": "在管理员 PowerShell 执行 `wsl --install` 后重启。"}],
            },
            "macos": {
                "kind": "official", "label": "官方安装包（Docker Desktop）",
                "commands": ["# 可选：Homebrew 安装", "brew install --cask docker"],
                "verify": ["docker --version", "docker info"],
                "notes": ["Apple Silicon 请下载 Apple 芯片版本。", "首次启动需要授予系统权限。"],
                "faq": [{"q": "提示 Docker Desktop 无法启动？", "a": "在「隐私与安全性」中允许，或执行 `sudo rm -rf ~/Library/Group\\ Containers/group.com.docker` 重置。"}],
            },
            "linux": {
                "kind": "official", "label": "官方安装文档（Docker Engine）",
                "commands": [
                    "# 可选：Ubuntu/Debian 官方脚本",
                    "curl -fsSL https://get.docker.com | sudo sh",
                    "sudo systemctl enable --now docker",
                    "sudo usermod -aG docker $USER  # 重新登录后生效",
                ],
                "verify": ["docker --version", "docker run --rm hello-world"],
                "notes": ["Linux 安装的是 Docker Engine（无图形界面）。", "把用户加入 docker 组后免 sudo。"],
                "faq": [{"q": "permission denied /var/run/docker.sock？", "a": "执行 `sudo usermod -aG docker $USER` 并重新登录。"}],
            },
        },
    },
    {
        "slug": "nginx",
        "name": "Nginx",
        "aliases": ["nginx", "nginx server", "nginx服务器"],
        "category": "服务器",
        "source_type": "github",
        "source_ref": "nginx/nginx",
        "official_url": "https://nginx.org/en/download.html",
        "install_method": "script",
        "known_versions": ["1.29.0", "1.27.4", "1.26.3"],
        "recipe": {
            "windows": {
                "kind": "custom",
                "label": "官方 ZIP 包（解压即用）",
                "script": """# ===== Nginx 一键安装脚本（Windows，官方 ZIP 包）=====
$ErrorActionPreference = "Stop"
$version = "{target_version}"
if ($version -eq "latest" -or $version -eq "stable") { $version = "1.27.4" }

$zip = Join-Path $env:TEMP "nginx-$version.zip"
$dest = "C:\\nginx"

Write-Host "⬇️  正在下载 Nginx $version ..." -ForegroundColor Cyan
Invoke-WebRequest -Uri "https://nginx.org/download/nginx-$version.zip" -OutFile $zip -UseBasicParsing

if (Test-Path $dest) { Remove-Item $dest -Recurse -Force }
Write-Host "📦 正在解压到 $dest ..." -ForegroundColor Cyan
Expand-Archive -Path $zip -DestinationPath "C:\\" -Force
Rename-Item "C:\\nginx-$version" $dest -ErrorAction SilentlyContinue

# 写入环境变量，方便在任意目录使用 nginx 命令
[Environment]::SetEnvironmentVariable("NGINX_HOME", $dest, "User")
$userPath = [Environment]::GetEnvironmentVariable("Path", "User")
if ($userPath -notlike "*$dest*") {
    [Environment]::SetEnvironmentVariable("Path", "$userPath;$dest", "User")
}
$env:Path = "$env:Path;$dest"

Write-Host "✅ 验证安装："
& "$dest\\nginx.exe" -v
Write-Host "👉 启动：$dest\\nginx.exe   停止：$dest\\nginx.exe -s stop" -ForegroundColor Green
""",
                "env": ['[Environment]::SetEnvironmentVariable("NGINX_HOME", "C:\\nginx", "User")', '$env:Path = "$env:Path;C:\\nginx"'],
                "verify": ["nginx -v", "nginx -t"],
                "notes": ["Nginx 没有 Windows 服务，停止用 `nginx -s stop`。", "配置文件在 `C:\\nginx\\conf\\nginx.conf`，改完执行 `nginx -s reload`。"],
                "faq": [{"q": "80 端口被占用？", "a": "`netstat -ano | findstr :80` 找到占用进程，或改 nginx.conf 的 listen 端口。"}],
            },
            "macos": {
                "kind": "brew", "package": "nginx", "label": "Homebrew（nginx）",
                "verify": ["nginx -v", "brew services list | grep nginx"],
                "notes": ["`brew services start nginx` 后台运行。", "默认站点目录 /opt/homebrew/var/www。"],
                "faq": [{"q": "启动失败端口被占用？", "a": "`sudo lsof -i :80` 排查，或修改配置端口。"}],
            },
            "linux": {
                "kind": "apt", "package": "nginx", "label": "APT（nginx）",
                "verify": ["nginx -v", "sudo systemctl status nginx --no-pager"],
                "notes": ["配置文件在 /etc/nginx/nginx.conf。", "修改后执行 `sudo nginx -t && sudo systemctl reload nginx`。"],
                "faq": [{"q": "防火墙访问不了？", "a": "`sudo ufw allow 'Nginx Full'` 放行 80/443。"}],
            },
        },
    },
    {
        "slug": "go",
        "name": "Go",
        "aliases": ["go", "golang", "go语言", "go环境"],
        "category": "运行时",
        "source_type": "go",
        "source_ref": "https://go.dev/dl/?mode=json",
        "official_url": "https://go.dev/dl/",
        "install_method": "script",
        "known_versions": ["1.24.5", "1.23.11", "1.22.12"],
        "recipe": {
            "windows": {
                "kind": "winget", "package": "GoLang.Go", "label": "winget（GoLang.Go）",
                "requires_admin": True,
                "env": [
                    '# 配置 GOPATH 与 bin 目录',
                    '[Environment]::SetEnvironmentVariable("GOPATH", "$env:USERPROFILE\\go", "User")',
                    'if ($env:Path -notlike "*$env:USERPROFILE\\go\\bin*") { $env:Path = "$env:Path;$env:USERPROFILE\\go\\bin" }',
                ],
                "verify": ["go version", "go env GOPATH"],
                "notes": ["安装后重新打开终端，`go` 命令才会生效。", "Go 1.21+ 默认开启模块代理，国内可设置 `GOPROXY`。"],
                "faq": [{"q": "依赖下载慢？", "a": "`go env -w GOPROXY=https://goproxy.cn,direct`。"}],
            },
            "macos": {
                "kind": "brew", "package": "go", "label": "Homebrew（go）",
                "official": [
                    'ARCH=$(uname -m); [ "$ARCH" = "arm64" ] && PKG="darwin-arm64" || PKG="darwin-amd64"',
                    'curl -fsSL "https://go.dev/dl/go{version}.${PKG}.pkg" -o /tmp/go.pkg',
                    'sudo installer -pkg /tmp/go.pkg -target /',
                ],
                "env": ['export GOPATH="$HOME/go"', 'export PATH="$GOPATH/bin:$PATH"'],
                "verify": ["go version", "go env GOPATH"],
                "notes": ["Homebrew 安装的是最新稳定版 Go。"],
                "faq": [{"q": "需要多版本？", "a": "使用 `gvm` 或 `go install golang.org/dl/go1.22@latest`。"}],
            },
            "linux": {
                "kind": "custom",
                "label": "官方 Tarball（可精确选择版本）",
                "script": """#!/usr/bin/env bash
# ===== Go 一键安装脚本（Linux，官方 Tarball）=====
set -euo pipefail

VERSION="{target_version}"
if [ "$VERSION" = "latest" ] || [ "$VERSION" = "stable" ]; then VERSION="1.24.5"; fi
ARCH=$(uname -m); case "$ARCH" in x86_64) ARCH="amd64";; aarch64|arm64) ARCH="arm64";; esac

# 1. 下载并解压到 /usr/local
echo "⬇️  正在下载 go$VERSION ..."
curl -fsSL "https://go.dev/dl/go${VERSION}.linux-${ARCH}.tar.gz" -o /tmp/go.tar.gz
sudo rm -rf /usr/local/go
sudo tar -C /usr/local -xzf /tmp/go.tar.gz

# 2. 配置环境变量（幂等）
if ! grep -q '/usr/local/go/bin' ~/.bashrc; then
  echo 'export PATH=$PATH:/usr/local/go/bin:$HOME/go/bin' >> ~/.bashrc
fi
export PATH=$PATH:/usr/local/go/bin:$HOME/go/bin

# 3. 验证
go version
""",
                "verify": ["go version", "go env GOPATH"],
                "notes": ["Go 安装在 /usr/local/go，PATH 已写入 ~/.bashrc。"],
                "faq": [{"q": "curl 下载慢？", "a": "改用国内镜像：`https://golang.google.cn/dl/`。"}],
            },
        },
    },
    {
        "slug": "rust",
        "name": "Rust",
        "aliases": ["rust", "rustup", "cargo", "rust语言"],
        "category": "运行时",
        "source_type": "github",
        "source_ref": "rust-lang/rust",
        "official_url": "https://www.rust-lang.org/tools/install",
        "install_method": "script",
        "known_versions": ["1.88.0", "1.87.0", "1.86.0"],
        "recipe": {
            "windows": {
                "kind": "winget", "package": "Rustlang.Rustup", "label": "winget（Rustup）",
                "requires_admin": True,
                "env": [
                    '# Cargo 的 bin 目录加入 PATH',
                    'if ($env:Path -notlike "*$env:USERPROFILE\\.cargo\\bin*") { $env:Path = "$env:Path;$env:USERPROFILE\\.cargo\\bin" }',
                    '[Environment]::SetEnvironmentVariable("Path", [Environment]::GetEnvironmentVariable("Path","User") + ";$env:USERPROFILE\\.cargo\\bin", "User")',
                ],
                "verify": ["rustc --version", "cargo --version"],
                "notes": ["安装后需要安装 MSVC 构建工具（Visual Studio Build Tools）。", "安装过程中会询问默认工具链，直接回车即可。"],
                "faq": [{"q": "编译报 linker not found？", "a": "安装 Visual Studio Build Tools，勾选「使用 C++ 的桌面开发」。"}],
            },
            "macos": {
                "kind": "custom",
                "label": "rustup 官方脚本",
                "script": """#!/usr/bin/env bash
# ===== Rust 一键安装脚本（macOS，rustup）=====
set -euo pipefail

# 1. 通过 rustup 安装（会自动配置 ~/.cargo/bin）
curl --proto '=https' --tlsv1.2 -sSf https://sh.rustup.rs | sh -s -- -y

# 2. 当前终端加载环境变量
. "$HOME/.cargo/env"

# 3. 验证
rustc --version
cargo --version
""",
                "env": ['. "$HOME/.cargo/env"'],
                "verify": ["rustc --version", "cargo --version"],
                "notes": ["如果没装 Xcode 命令行工具，先执行 `xcode-select --install`。"],
                "faq": [{"q": "`cargo` 命令找不到？", "a": "执行 `source $HOME/.cargo/env` 或重开终端。"}],
            },
            "linux": {
                "kind": "custom",
                "label": "rustup 官方脚本",
                "script": """#!/usr/bin/env bash
# ===== Rust 一键安装脚本（Linux，rustup）=====
set -euo pipefail
curl --proto '=https' --tlsv1.2 -sSf https://sh.rustup.rs | sh -s -- -y
. "$HOME/.cargo/env"
rustc --version
cargo --version
""",
                "verify": ["rustc --version", "cargo --version"],
                "notes": ["编译前可能需要 `sudo apt install build-essential`。"],
                "faq": [{"q": "缺少链接器 cc？", "a": "`sudo apt-get install -y build-essential pkg-config libssl-dev`。"}],
            },
        },
    },
    {
        "slug": "mongodb",
        "name": "MongoDB",
        "aliases": ["mongodb", "mongo", "mongodb server", "mongodb数据库"],
        "category": "数据库",
        "source_type": "github",
        "source_ref": "mongodb/mongo",
        "official_url": "https://www.mongodb.com/try/download/community",
        "install_method": "script",
        "known_versions": ["8.0.11", "7.0.21", "6.0.25"],
        "recipe": {
            "windows": {
                "kind": "winget", "package": "MongoDB.Server", "label": "winget（MongoDB.Server）",
                "requires_admin": True,
                "env": [
                    '# 把 mongosh / mongod 加入当前会话 PATH',
                    '$mongoBin = "C:\\Program Files\\MongoDB\\Server\\8.0\\bin"',
                    'if (Test-Path $mongoBin) { $env:Path = "$env:Path;$mongoBin" }',
                ],
                "verify": ["mongod --version", "Get-Service -Name MongoDB | Select-Object Name,Status"],
                "notes": ["安装器默认把 MongoDB 注册为 Windows 服务。", "可选安装 MongoDB Compass 图形客户端。"],
                "faq": [{"q": "服务启动失败？", "a": "检查 `C:\\Program Files\\MongoDB\\Server\\8.0\\log` 日志，确认 data/db 目录权限。"}],
            },
            "macos": {
                "kind": "custom",
                "label": "Homebrew Tap（mongodb-community）",
                "script": """#!/usr/bin/env bash
# ===== MongoDB 一键安装脚本（macOS）=====
set -euo pipefail

# 1. 确保 Homebrew 可用
if ! command -v brew &> /dev/null; then
  /bin/bash -c "$(curl -fsSL https://raw.githubusercontent.com/Homebrew/install/HEAD/install.sh)"
fi
[ -x /opt/homebrew/bin/brew ] && eval "$(/opt/homebrew/bin/brew shellenv)"

# 2. 添加官方 Tap 并安装
brew tap mongodb/brew
brew install mongodb-community

# 3. 启动服务
brew services start mongodb-community

# 4. 验证
mongod --version
""",
                "verify": ["mongod --version", "brew services list | grep mongodb"],
                "notes": ["数据目录在 /opt/homebrew/var/mongodb。"],
                "faq": [{"q": "Intel Mac 路径不同？", "a": "Homebrew 前缀是 /usr/local，脚本已自动判断。"}],
            },
            "linux": {
                "kind": "custom",
                "label": "官方 APT 仓库",
                "script": """#!/usr/bin/env bash
# ===== MongoDB 一键安装脚本（Ubuntu/Debian，官方仓库）=====
set -euo pipefail

# 1. 安装依赖并导入 GPG Key
sudo apt-get update -y
sudo apt-get install -y gnupg curl
curl -fsSL https://www.mongodb.org/static/pgp/server-8.0.asc | \\
  sudo gpg -o /usr/share/keyrings/mongodb-server-8.0.gpg --dearmor

# 2. 写入 APT 源（Ubuntu 22.04 jammy；其他版本请替换代号）
CODENAME=$(lsb_release -cs 2>/dev/null || echo jammy)
echo "deb [ arch=amd64,arm64 signed-by=/usr/share/keyrings/mongodb-server-8.0.gpg ] https://repo.mongodb.org/apt/ubuntu ${CODENAME}/mongodb-org/8.0 multiverse" | \\
  sudo tee /etc/apt/sources.list.d/mongodb-org-8.0.list

# 3. 安装并启动
sudo apt-get update -y
sudo apt-get install -y mongodb-org
sudo systemctl enable --now mongod

# 4. 验证
mongod --version
""",
                "verify": ["mongod --version", "sudo systemctl status mongod --no-pager"],
                "notes": ["如果发行版代号不被官方仓库支持，请改用 Docker 安装。"],
                "faq": [{"q": "启动失败？", "a": "`sudo journalctl -u mongod -n 100` 查看日志。"}],
            },
        },
    },
    {
        "slug": "postgresql",
        "name": "PostgreSQL",
        "aliases": ["postgresql", "postgres", "psql", "pg数据库", "postgresql数据库"],
        "category": "数据库",
        "source_type": "github",
        "source_ref": "postgres/postgres",
        "official_url": "https://www.postgresql.org/download/",
        "install_method": "script",
        "known_versions": ["17.5", "16.9", "15.13", "14.18"],
        "recipe": {
            "windows": {
                "kind": "winget", "package": "PostgreSQL.PostgreSQL.{major}", "label": "winget（PostgreSQL）",
                "requires_admin": True,
                "defaults": {"major": "17"},
                "env": [
                    '# 把 psql 加入当前会话 PATH',
                    '$pgBin = Get-ChildItem "C:\\Program Files\\PostgreSQL" -Directory -ErrorAction SilentlyContinue | Sort-Object Name -Descending | Select-Object -First 1',
                    'if ($pgBin) { $env:Path = "$env:Path;$($pgBin.FullName)\\bin" }',
                ],
                "verify": ["psql --version", "Get-Service -Name postgresql* | Select-Object Name,Status"],
                "notes": ["安装时会要求设置 postgres 用户密码，请记住。", "默认端口 5432。"],
                "faq": [{"q": "psql 不是内部或外部命令？", "a": "重新打开终端，或把 PostgreSQL 的 bin 目录加入 Path。"}],
            },
            "macos": {
                "kind": "brew", "package": "postgresql@{major}", "label": "Homebrew（postgresql@17）",
                "defaults": {"major": "17"},
                "env": ['export PATH="/opt/homebrew/opt/postgresql@{major}/bin:$PATH"'],
                "verify": ["psql --version", "brew services list | grep postgresql"],
                "notes": ["`brew services start postgresql@17` 开机自启。"],
                "faq": [{"q": "连接报 role does not exist？", "a": "用 `createuser -s postgres` 创建默认超级用户。"}],
            },
            "linux": {
                "kind": "apt", "package": "postgresql postgresql-contrib", "label": "APT（postgresql）",
                "verify": ["psql --version", "sudo systemctl status postgresql --no-pager"],
                "notes": ["默认用户 postgres，切换：`sudo -u postgres psql`。"],
                "faq": [{"q": "pg_hba.conf 认证失败？", "a": "检查 /etc/postgresql/*/main/pg_hba.conf 的认证方式。"}],
            },
        },
    },
    {
        "slug": "vscode",
        "name": "Visual Studio Code",
        "aliases": ["vscode", "vs code", "visual studio code", "code编辑器"],
        "category": "编辑器",
        "source_type": "github",
        "source_ref": "microsoft/vscode",
        "official_url": "https://code.visualstudio.com/Download",
        "download_urls": {
            "windows": "https://code.visualstudio.com/Download",
            "macos": "https://code.visualstudio.com/Download",
            "linux": "https://code.visualstudio.com/Download",
        },
        "install_method": "official_link",
        "known_versions": ["latest", "1.102.1", "1.101.2"],
        "recipe": {
            "windows": {
                "kind": "official", "label": "官方安装包（.exe）",
                "commands": [
                    "# 可选：用 winget 安装",
                    "winget install --id Microsoft.VisualStudioCode -e --accept-source-agreements --accept-package-agreements",
                ],
                "verify": ["code --version"],
                "notes": ["安装时勾选「添加到 PATH」，终端就能用 `code .` 打开项目。"],
                "faq": [{"q": "`code` 命令不可用？", "a": "重装时勾选 PATH 选项，或手动把 `C:\\Users\\你\\AppData\\Local\\Programs\\Microsoft VS Code\\bin` 加入 Path。"}],
            },
            "macos": {
                "kind": "official", "label": "官方安装包（.dmg）",
                "commands": ["# 可选：Homebrew 安装", "brew install --cask visual-studio-code"],
                "verify": ["code --version"],
                "notes": ["在 VS Code 中按 `Cmd+Shift+P` 执行 “Shell Command: Install 'code' command in PATH”。"],
                "faq": [{"q": "提示 App 已损坏？", "a": "执行 `xattr -dr com.apple.quarantine /Applications/Visual\\ Studio\\ Code.app`。"}],
            },
            "linux": {
                "kind": "official", "label": "官方安装包（.deb / .rpm）",
                "commands": ["# 可选：Ubuntu/Debian 安装 .deb", "sudo apt install -y ./code_*.deb"],
                "verify": ["code --version"],
                "notes": ["也可以使用 Snap：`sudo snap install code --classic`。"],
                "faq": [{"q": "没有图形界面？", "a": "使用 VS Code Remote-SSH 连接服务器开发。"}],
            },
        },
    },
    {
        "slug": "intellij-idea",
        "name": "IntelliJ IDEA",
        "aliases": ["intellij idea", "intellij", "idea", "idea社区版", "jetbrains idea"],
        "category": "IDE",
        "source_type": "github",
        "source_ref": "JetBrains/intellij-community",
        "official_url": "https://www.jetbrains.com/idea/download/",
        "download_urls": {
            "windows": "https://www.jetbrains.com/idea/download/",
            "macos": "https://www.jetbrains.com/idea/download/",
            "linux": "https://www.jetbrains.com/idea/download/",
        },
        "install_method": "official_link",
        "known_versions": ["latest", "2025.1.3", "2024.3.6"],
        "recipe": {
            "windows": {
                "kind": "official", "label": "官方安装包（JetBrains）",
                "commands": [
                    "# 可选：用 winget 安装社区版",
                    "winget install --id JetBrains.IntelliJIDEA.Community -e --accept-source-agreements --accept-package-agreements",
                ],
                "verify": ["# 打开 IDEA 后可在 Help → About 查看版本"],
                "notes": ["社区版免费，旗舰版需订阅或学生认证。", "需要先安装 JDK（推荐 21）。"],
                "faq": [{"q": "启动卡在加载界面？", "a": "清理缓存：File → Invalidate Caches / Restart。"}],
            },
            "macos": {
                "kind": "official", "label": "官方安装包（JetBrains）",
                "commands": ["# 可选：Homebrew 安装社区版", "brew install --cask intellij-idea-ce"],
                "verify": ["# 打开 IDEA 后可在 Help → About 查看版本"],
                "notes": ["Apple Silicon 请下载 Apple 芯片版本。", "需要先安装 JDK（推荐 21）。"],
                "faq": [{"q": "提示无法验证开发者？", "a": "在「隐私与安全性」里点击「仍要打开」。"}],
            },
            "linux": {
                "kind": "official", "label": "官方安装包（JetBrains Toolbox 推荐）",
                "commands": ["# 推荐用 JetBrains Toolbox 安装并自动更新", "# https://www.jetbrains.com/toolbox-app/"],
                "verify": ["# 打开 IDEA 后可在 Help → About 查看版本"],
                "notes": ["也可以用 Snap：`sudo snap install intellij-idea-community --classic`。"],
                "faq": [{"q": "中文输入法候选框不显示？", "a": "在 Help → Edit Custom VM Options 添加 `-Drecreate.x11.input.method=true`。"}],
            },
        },
    },
    {
        "slug": "homebrew",
        "name": "Homebrew",
        "aliases": ["homebrew", "brew", "brew包管理器"],
        "category": "包管理器",
        "source_type": "github",
        "source_ref": "Homebrew/brew",
        "official_url": "https://brew.sh/zh-cn/",
        "install_method": "script",
        "known_versions": ["latest"],
        "platforms": ["macos", "linux"],
        "recipe": {
            "windows": None,
            "macos": {
                "kind": "custom",
                "label": "官方安装脚本",
                "script": """#!/usr/bin/env bash
# ===== Homebrew 一键安装脚本（macOS）=====
set -euo pipefail

# 1. 运行官方安装脚本（需要输入登录密码）
NONINTERACTIVE=1 /bin/bash -c "$(curl -fsSL https://raw.githubusercontent.com/Homebrew/install/HEAD/install.sh)"

# 2. 配置环境变量（Apple Silicon 与 Intel 路径不同，自动判断）
if [ -x /opt/homebrew/bin/brew ]; then
  grep -q 'homebrew/bin/brew shellenv' ~/.zprofile 2>/dev/null || echo 'eval "$(/opt/homebrew/bin/brew shellenv)"' >> ~/.zprofile
  eval "$(/opt/homebrew/bin/brew shellenv)"
else
  eval "$(/usr/local/bin/brew shellenv)"
fi

# 3. 验证
brew --version
""",
                "env": ['eval "$(/opt/homebrew/bin/brew shellenv)"'],
                "verify": ["brew --version", "brew doctor"],
                "notes": ["Homebrew 会把软件装到 /opt/homebrew（Apple Silicon）。", "国内网络慢可换中科大镜像。"],
                "faq": [{"q": "提示无权限 /usr/local？", "a": "执行 `sudo chown -R $(whoami) /usr/local`。"}],
            },
            "linux": {
                "kind": "custom",
                "label": "官方安装脚本（Linuxbrew）",
                "script": """#!/usr/bin/env bash
# ===== Homebrew 一键安装脚本（Linux）=====
set -euo pipefail

# 1. 安装依赖
sudo apt-get update -y
sudo apt-get install -y build-essential procps curl file git

# 2. 安装 Homebrew
NONINTERACTIVE=1 /bin/bash -c "$(curl -fsSL https://raw.githubusercontent.com/Homebrew/install/HEAD/install.sh)"

# 3. 配置环境变量
if [ -x /home/linuxbrew/.linuxbrew/bin/brew ]; then
  eval "$(/home/linuxbrew/.linuxbrew/bin/brew shellenv)"
  echo 'eval "$(/home/linuxbrew/.linuxbrew/bin/brew shellenv)"' >> ~/.bashrc
fi

# 4. 验证
brew --version
""",
                "verify": ["brew --version"],
                "notes": ["Linux 上 Homebrew 安装到 /home/linuxbrew/.linuxbrew。"],
                "faq": [{"q": "提示找不到 glibc？", "a": "安装 build-essential 后重新执行脚本。"}],
            },
        },
    },
    {
        "slug": "nvm",
        "name": "nvm",
        "aliases": ["nvm", "nvm-windows", "node版本管理", "node version manager"],
        "category": "包管理器",
        "source_type": "github",
        "source_ref": "nvm-sh/nvm",
        "official_url": "https://github.com/nvm-sh/nvm",
        "install_method": "script",
        "known_versions": ["0.40.3", "0.40.1", "0.39.7"],
        "recipe": {
            "windows": {
                "kind": "winget", "package": "CoreyButler.NVMforWindows", "label": "winget（nvm-windows）",
                "requires_admin": True,
                "env": [
                    '# nvm-windows 安装器会设置 NVM_HOME / NVM_SYMLINK，重新打开终端即可',
                    'nvm version',
                ],
                "verify": ["nvm version", "nvm list available"],
                "notes": ["安装前建议卸载已有的 Node.js，避免 PATH 冲突。", "使用 `nvm install lts` 安装 Node.js 长期支持版。"],
                "faq": [{"q": "nvm 命令找不到？", "a": "重新打开终端；仍不行就检查 NVM_HOME 是否在系统 Path 中。"}],
            },
            "macos": {
                "kind": "custom",
                "label": "官方安装脚本",
                "script": """#!/usr/bin/env bash
# ===== nvm 一键安装脚本（macOS）=====
set -euo pipefail

VERSION="{target_version}"
if [ "$VERSION" = "latest" ] || [ "$VERSION" = "stable" ]; then VERSION="v0.40.3"; else VERSION="v$VERSION"; fi

export NVM_DIR="$HOME/.nvm"
if [ ! -s "$NVM_DIR/nvm.sh" ]; then
  curl -o- "https://raw.githubusercontent.com/nvm-sh/nvm/${VERSION}/install.sh" | bash
fi

# 写入 shell 配置（幂等）
grep -q 'NVM_DIR' ~/.zshrc 2>/dev/null || echo 'export NVM_DIR="$HOME/.nvm"; [ -s "$NVM_DIR/nvm.sh" ] && . "$NVM_DIR/nvm.sh"' >> ~/.zshrc
. "$NVM_DIR/nvm.sh"

# 验证
nvm --version
""",
                "env": ['export NVM_DIR="$HOME/.nvm"', '[ -s "$NVM_DIR/nvm.sh" ] && . "$NVM_DIR/nvm.sh"'],
                "verify": ["nvm --version", "nvm ls"],
                "notes": ["安装完成后可以 `nvm install 22` 装 Node。"],
                "faq": [{"q": "command not found ？", "a": "重开终端或 `source ~/.zshrc`。"}],
            },
            "linux": {
                "kind": "custom",
                "label": "官方安装脚本",
                "script": """#!/usr/bin/env bash
# ===== nvm 一键安装脚本（Linux）=====
set -euo pipefail

VERSION="{target_version}"
if [ "$VERSION" = "latest" ] || [ "$VERSION" = "stable" ]; then VERSION="v0.40.3"; else VERSION="v$VERSION"; fi

export NVM_DIR="$HOME/.nvm"
if [ ! -s "$NVM_DIR/nvm.sh" ]; then
  curl -o- "https://raw.githubusercontent.com/nvm-sh/nvm/${VERSION}/install.sh" | bash
fi

grep -q 'NVM_DIR' ~/.bashrc 2>/dev/null || echo 'export NVM_DIR="$HOME/.nvm"; [ -s "$NVM_DIR/nvm.sh" ] && . "$NVM_DIR/nvm.sh"' >> ~/.bashrc
. "$NVM_DIR/nvm.sh"
nvm --version
""",
                "verify": ["nvm --version"],
                "notes": ["nvm 仅作用于当前用户。"],
                "faq": [{"q": "安装脚本 404？", "a": "检查所选版本是否存在，或直接选 latest。"}],
            },
        },
    },
]


def preset_by_slug(slug: str) -> dict | None:
    for preset in PRESETS:
        if preset["slug"] == slug:
            return preset
    return None


def preset_platforms(preset: dict) -> list[str]:
    return preset.get("platforms") or PLATFORMS


def preset_for_platform(preset: dict, platform: str) -> dict | None:
    return (preset.get("recipe") or {}).get(platform)
