# 装了吗 · 今天你装了吗？🧰

帮学编程的同学「一句话装好环境」的一站式工具。

> 你只管说想装什么，剩下的交给装了吗：找版本 → 出方案 → 一键装。

包含三部分：

1. **Electron 桌面端**（`desktop/`）：输入软件 → 选版本/平台 → AI 生成 Markdown 安装方案 → 一键复制脚本 / 一键安装（实时日志、权限提升）。
2. **Python 服务端**（`server/`）：FastAPI + SQLite，统一调用 AI、缓存版本、存储方案/反馈/统计，并提供管理 API。
3. **Web 管理后台**（`admin/`）：密码登录，管理方案（查看/编辑/重新生成/删除）、处理用户反馈、看统计数据。

## 目录结构

```
zlm/
├── server/                 # FastAPI 服务端
│   ├── app/                # main / config / db / ai / planner / versions / presets / schemas
│   ├── scripts/            # smoke_test / mock_openai / test_ai_chain / test_claude_sync
│   └── .venv/              # Python 3.12 虚拟环境
├── admin/                  # 管理后台（React+Vite+Tailwind），构建产物 admin/dist
└── desktop/                # 桌面端（Electron + React+Vite）
    ├── electron/           # main.cjs（安装执行器）/ preload.cjs
    └── src/                # 渲染层页面与组件
```

## 快速开始

### 0. 前置

- Node.js ≥ 18（本项目用 26.x 验证）
- Python 3.11+（本项目用 `uv` 安装的 3.12，`server/.venv`）

### 1. 启动服务端

```powershell
cd server
# 首次（如无 .venv）：uv venv --python 3.12 .venv  然后 .\.venv\Scripts\pip install -r requirements.txt
.\.venv\Scripts\python run.py
```

- API：http://127.0.0.1:8000
- 文档：http://127.0.0.1:8000/docs
- 管理后台：http://127.0.0.1:8000/admin（密码请在 `server/.env` 的 `ADMIN_PASSWORD` 中自行设置）

Mac/Linux 把 `.\.venv\Scripts\python` 换成 `.venv/bin/python`。

### 2. 构建管理后台（如管理后台未构建）

```powershell
cd admin
npm install
npm run build     # 输出到 admin/dist，服务端自动托管
```

### 3. 启动桌面端

```powershell
cd desktop
npm install
npm run build     # 构建渲染层
npm run start     # 构建 + 启动 Electron 生产模式
# 或开发模式（热更新）：
npm run dev
```

> 桌面端启动会自动探测 `http://127.0.0.1:8000`，连不上会尝试用 `server/.venv` 拉起服务端。也可在右上角「设置」里改地址。

## AI 配置

服务端使用 **OpenAI 兼容** 的 `/v1/chat/completions` 协议。

1. 自动同步：启动时会读取 `~/.claude/settings.json` 的 `env`：
   - `ANTHROPIC_AUTH_TOKEN` → `AI_API_KEY`
   - `ANTHROPIC_BASE_URL` → `AI_BASE_URL`
   - 自动拼接为 `<BASE_URL>/v1/chat/completions`
2. 也可直接编辑 `server/.env`：

```env
AI_API_KEY=sk-xxxx
AI_BASE_URL=https://your-endpoint.example.com
AI_MODEL=claude-sonnet-4-5
```

未配置 AI 时，服务端会使用**内置规则引擎**生成结构完整、可执行的安装方案（UI 会显示「规则引擎」）。配置成功后右上角/健康检查显示「AI 已连接」。

## 自测脚本

```powershell
cd server
.\.venv\Scripts\python scripts\smoke_test.py       # 服务端全链路
.\.venv\Scripts\python scripts\test_ai_chain.py    # mock OpenAI 验证 AI 生成链路
.\.venv\Scripts\python scripts\test_claude_sync.py # settings.json → .env 同步
```

```powershell
cd desktop
node scripts\test-install-runner.mjs               # PowerShell 执行/中文编码自检（无害）
```

## API 速览

| 方法 | 路径 | 说明 |
| --- | --- | --- |
| GET | `/api/health` | 健康检查 + AI 状态 |
| GET | `/api/software` | 软件列表 |
| POST | `/api/software/resolve` | 解析软件 + 版本列表 |
| POST | `/api/plans/generate` | 生成/命中方案 |
| GET | `/api/plans/{id}` | 方案详情 |
| POST | `/api/plans/{id}/feedback` | 提交反馈 |
| POST | `/api/admin/login` | 管理员登录 |
| GET | `/api/admin/plans` | 方案列表 |
| PUT | `/api/admin/plans/{id}` | 编辑方案 |
| DELETE | `/api/admin/plans/{id}` | 删除方案 |
| POST | `/api/admin/plans/{id}/regenerate` | 重新生成 |
| GET | `/api/admin/feedback` | 反馈列表 |
| PUT | `/api/admin/feedback/{id}` | 标记已处理 |
| GET | `/api/admin/stats` | 统计数据 |

## 安装脚本与权限

- **Windows**：PowerShell 脚本；需要管理员时点安装面板的「以管理员身份重装」（UAC 提权，日志落盘实时读取）。
- **macOS/Linux**：Bash 脚本；macOS 可走 `osascript` 管理员授权。
- 脚本包含中文注释、环境变量配置、安装验证命令与常见问题处理；可重复执行。
- 官方安装包类软件（VS Code、IDEA 等）直接给官方下载链接。

## 常见问题

- **连不上服务端**：确认服务端已启动；点桌面端右上角设置检查地址；首次启动可能需要几秒。
- **`one-click install` 灰色/无反应**：浏览器预览不支持一键安装，请在 Electron 桌面端使用，或复制脚本手动运行。
- **AI 一直显示规则引擎**：说明未读到 Key，检查 `server/.env` 或 `~/.claude/settings.json`，然后重启服务端。
- **Electron 安装失败（中国网络）**：设置 `$env:ELECTRON_MIRROR="https://npmmirror.com/mirrors/electron/"` 后重试。

## 免责声明

「一键安装」会真实修改系统环境。请先审阅生成的脚本；涉及数据库/系统级组件时建议保留默认配置并备份重要数据。
