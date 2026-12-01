"""本机没有真实 AI Key 时，用这个 OpenAI 兼容 mock 验证 AI 请求链路。

它实现 /v1/chat/completions，按 system/user 内容返回：
- 软件名提炼：JSON
- 版本列表：JSON
- 安装方案：完整 JSON（含 markdown + script）

用法：
    python scripts/mock_openai.py 8765
然后把 server/.env 的 AI_BASE_URL 指到 http://127.0.0.1:8765，
重启服务端，即可看到 generated_by=ai。
"""
from __future__ import annotations

import json
import sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

PLAN_MARKDOWN = """# MySQL 安装方案 · Windows（Mock AI）

> 版本：v8.4.6 ｜ 平台：Windows ｜ 方式：winget

## 🚀 一键安装脚本

```powershell
# ===== MySQL 一键安装脚本（Mock AI 生成）=====
Write-Host "mock ai install"
winget install --id Oracle.MySQL -e --accept-source-agreements --accept-package-agreements
```

## ✅ 安装验证

```powershell
mysql --version
```

## 🆘 常见问题

**Q：找不到 mysql 命令？**

A：重新打开终端。
"""

PLAN_SCRIPT = """# ===== MySQL 一键安装脚本（Mock AI 生成）=====
Write-Host "mock ai install"
winget install --id Oracle.MySQL -e --accept-source-agreements --accept-package-agreements
"""


def plan_payload() -> dict:
    return {
        "install_method": "script",
        "script_type": "powershell",
        "script": PLAN_SCRIPT,
        "markdown": PLAN_MARKDOWN,
        "official_url": "https://dev.mysql.com/downloads/installer/",
    }


class Handler(BaseHTTPRequestHandler):
    def log_message(self, fmt, *args):  # noqa: A003
        sys.stderr.write("[mock-openai] " + fmt % args + "\n")

    def _reply(self, content: str) -> None:
        body = {
            "id": "mock-1",
            "object": "chat.completion",
            "choices": [
                {"index": 0, "message": {"role": "assistant", "content": content}, "finish_reason": "stop"}
            ],
            "usage": {"prompt_tokens": 1, "completion_tokens": 1, "total_tokens": 2},
        }
        data = json.dumps(body, ensure_ascii=False).encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_POST(self):  # noqa: N802
        length = int(self.headers.get("Content-Length") or 0)
        raw = self.rfile.read(length).decode("utf-8") if length else "{}"
        try:
            payload = json.loads(raw)
        except Exception:
            payload = {}
        messages = payload.get("messages") or []
        system = " ".join(m.get("content", "") for m in messages if m.get("role") == "system")
        user = " ".join(m.get("content", "") for m in messages if m.get("role") == "user")

        if "首席安装工程师" in system or "安装方案" in user:
            content = json.dumps(plan_payload(), ensure_ascii=False)
        elif "软件名称识别器" in system:
            content = json.dumps({"name": "MySQL", "category": "数据库", "search": "mysql"}, ensure_ascii=False)
        else:
            content = json.dumps({"versions": ["8.4.6", "8.0.43", "5.7.44"]}, ensure_ascii=False)
        self._reply(content)


def main() -> None:
    port = int(sys.argv[1]) if len(sys.argv) > 1 else 8765
    server = ThreadingHTTPServer(("127.0.0.1", port), Handler)
    print(f"mock OpenAI server: http://127.0.0.1:{port}/v1/chat/completions", flush=True)
    server.serve_forever()


if __name__ == "__main__":
    main()
