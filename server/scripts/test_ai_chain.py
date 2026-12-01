"""验证 AI 生成链路：启动 mock OpenAI → 提炼软件名 → 版本 → 生成方案。

本机没有真实 ANTHROPIC_AUTH_TOKEN 时，用 mock 证明 OpenAI Chat Completions
的请求/解析/规范化全流程是通的。真实配置只需在 .env 填入 Key/Base URL。
"""
from __future__ import annotations

import asyncio
import os
import sys
import threading
import time
from http.server import ThreadingHTTPServer
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parent
ROOT = SCRIPTS.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(SCRIPTS))

import mock_openai  # noqa: E402

PORT = 8765
os.environ["AI_API_KEY"] = "mock-key-for-test"
os.environ["AI_BASE_URL"] = f"http://127.0.0.1:{PORT}"
os.environ["AI_MODEL"] = "mock-claude"

server = ThreadingHTTPServer(("127.0.0.1", PORT), mock_openai.Handler)
threading.Thread(target=server.serve_forever, daemon=True).start()
time.sleep(0.3)

from app import ai, db, planner  # noqa: E402


def main() -> int:
    assert ai.client.configured, "AI 未按预期进入已配置状态"
    print(f"✅ AI 已配置：endpoint={ai.client.endpoint} model={ai.client.model}")

    db.init_db()
    software = db.find_software("MySQL")
    assert software, "预置软件 MySQL 缺失"
    print(f"✅ 命中软件：{software['name']} ({software['slug']})")

    extracted = asyncio.run(ai.extract_software("我想装 MySQL"))
    print(f"✅ 提炼软件名：{extracted}")
    assert extracted and extracted["name"] == "MySQL"

    versions = asyncio.run(ai.suggest_versions("MySQL", "数据库"))
    print(f"✅ AI 版本兜底：{versions}")
    assert versions and versions[0] == "8.4.6"

    result = asyncio.run(planner.generate_plan(software, "8.4.6", "windows"))
    print(
        f"✅ 生成方案：generated_by={result['generated_by']} "
        f"model={result.get('model')} script_type={result['script_type']} "
        f"markdown={len(result['markdown'])} chars"
    )
    assert result["generated_by"] == "ai", f"未走 AI：{result.get('ai_error')}"
    assert "Mock AI" in result["markdown"], "AI markdown 未落地"
    assert "winget" in result["script"].lower(), "AI 脚本未落地"

    print("\n🎉 AI 生成链路验证通过（mock OpenAI 兼容接口）")
    return 0


if __name__ == "__main__":
    try:
        code = main()
    finally:
        server.shutdown()
    sys.exit(code)
