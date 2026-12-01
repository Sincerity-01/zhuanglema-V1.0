# 装了吗 · 开发进度

> 口号：今天你装了吗？🧰

## 当前阶段

**功能开发完成，端到端流程已跑通，处于收尾与文档阶段。**

## 环境信息

- OS：Windows 10.0.26200（PowerShell）
- Node：v26.13.1 / npm 11.20.0
- Python：系统无 Python，使用 `uv` 安装的 CPython 3.12.16（`server/.venv`）
- Electron：33.4.11（二进制经 npmmirror 镜像下载后手动解压到 `node_modules/electron/dist`）

## 项目结构

```
zlm/
├── PROGRESS.md / README.md
├── server/            # FastAPI + SQLite 服务端（AI 生成、版本、反馈、统计、管理 API）
│   ├── app/           # main / config / db / ai / planner / versions / presets / schemas
│   ├── scripts/       # smoke_test / mock_openai / test_ai_chain / test_claude_sync
│   └── .venv/         # 独立 Python 环境
├── admin/             # Web 管理后台（React + Vite + Tailwind，构建产物 admin/dist 由服务端托管）
└── desktop/           # Electron 桌面端（React 渲染层 + electron 主进程安装执行器）
```

## 已完成

### 服务端
- [x] FastAPI + SQLite，REST API（health / software / resolve / plans / feedback / admin）
- [x] 预置 17 款常见软件及平台/版本/安装方式
- [x] 版本策略：服务端缓存 → 类型源（npm/PyPI/GitHub/Maven 等）→ AI 兜底
- [x] AI 规划：OpenAI 兼容 `/v1/chat/completions`，可配置 Base URL / Key / Model
- [x] 读取 `~/.claude/settings.json` 的 `env.ANTHROPIC_AUTH_TOKEN` / `ANTHROPIC_BASE_URL` 写入 `.env`
- [x] 无 Key 时内置规则引擎兜底，保证永远有可用方案
- [x] 管理后台 JWT-ish 签名 token 登录、方案增改删/重生成、反馈处理、统计
- [x] 服务端托管 `admin/dist` 于 `/admin`

### Web 管理后台（admin）
- [x] React + Vite + Tailwind（shadcn 风格组件：Button/Card/Input/Badge/Dialog/Toast…）
- [x] 登录页、数据概览（统计卡/软件排行/平台分布/有效无效/最近动态）
- [x] 方案管理（搜索/平台筛选/编辑 Markdown/重新生成/删除）
- [x] 用户反馈（全部/待处理/已处理，标记已处理）
- [x] 软件库

### Electron 桌面端（desktop）
- [x] React + Vite + Tailwind，活泼卡片式 UI，浅色渐变 + 动效
- [x] 搜索 → 选平台/版本 → 生成方案 → Markdown 渲染（代码高亮 + 复制按钮）
- [x] 「一键安装」：主进程写临时脚本并执行，IPC 实时推送日志
- [x] Windows 用 PowerShell（UTF-8 BOM + 控制台 UTF-8 输出），macOS/Linux 用 Bash
- [x] 权限提升：Windows `Start-Process -Verb RunAs`（日志落盘轮询），macOS `osascript ... with administrator privileges`
- [x] 官方安装包类软件（如 VS Code / IDEA）给出官方下载链接而非脚本
- [x] 有效/无效反馈 + 文字反馈
- [x] 连接设置（服务端地址），首次连接自动探测并尝试拉起本地服务端
- [x] 预加载 bridge（contextIsolation + contextBridge），安全隔离

## 验证记录

| 测试 | 结果 |
| --- | --- |
| `server/scripts/smoke_test.py` | ✅ 通过（解析/生成/反馈/编辑器/统计全链路） |
| `server/scripts/test_ai_chain.py`（mock OpenAI） | ✅ 通过（AI 配置、提炼、版本、生成 `generated_by=ai`） |
| `server/scripts/test_claude_sync.py` | ✅ 通过（settings.json → .env 自动写入，端点拼接正确） |
| `admin` `npm run build` | ✅ 通过（tsc + vite） |
| `desktop` `npm run build` | ✅ 通过（tsc + vite） |
| Electron 启动冒烟（`electron .` 8s） | ✅ 无崩溃、无 stderr 报错 |
| 浏览器端到端（预览） | ✅ 搜索 MySQL → 版本 → 生成 → 代码高亮 → 提交反馈 |
| 管理后台端到端 | ✅ 登录 → 概览 → 反馈列表（看到新反馈）→ 方案列表 → 编辑弹窗 |

## 问题与解决方案

| 问题 | 解决方案 |
| --- | --- |
| 系统无 Python，仅 WindowsApps 占位符 | 用 `uv` 安装独立 CPython 3.12 并建 venv |
| `~/.claude/settings.json` 不存在（无真实 Key） | 保留自动读取逻辑；无 Key 时走规则引擎；用 mock OpenAI 验证 AI 链路；提供 `test_claude_sync.py` 证明同步逻辑 |
| 服务端 8000 端口已被上一轮进程占用 | 复用已运行实例做测试（已通过 health 校验） |
| Electron 二进制下载 ECONNRESET | 设置 `ELECTRON_MIRROR=https://npmmirror.com/mirrors/electron/` 下载 zip 后手动 `Expand-Archive` 到 `dist`，补 `path.txt` |
| npm 11 默认跳过安装脚本 | `npm install-scripts approve esbuild` + `npm rebuild esbuild` |
| Markdown 代码块文字暗色不可见 | `.md-body pre` 显式设置浅色文字 `#e2e8f0`，保留高亮 token 颜色 |
| 真实安装脚本会改动系统 | 未执行真实安装；用无害 PowerShell 自检验证执行/编码链路，避免误装 |

## 进行中 / 收尾

- [x] 整理 README 运行说明
- [x] 根目录 `.gitignore`
- [ ]（可选）接入真实 AI Key 后，用真实模型再跑一遍生成链路

## 备注

- 真实 AI：把 `~/.claude/settings.json` 配好，或直接在 `server/.env` 填 `AI_API_KEY` / `AI_BASE_URL` / `AI_MODEL`，重启服务端即可；健康检查 `ai.configured` 应为 `true`。
- 桌面端执行真实安装时请确认脚本内容；高危操作建议先「复制方案」审阅。
