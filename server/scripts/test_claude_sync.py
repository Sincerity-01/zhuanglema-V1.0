"""验证：读取 ~/.claude/settings.json 的 env 并写入 server/.env。

为了不改动真实 home，这里用 CLAUDE_CONFIG_DIR 指向临时目录模拟 settings.json，
测试结束后恢复原 .env。
"""
from __future__ import annotations

import json
import os
import shutil
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

ENV = ROOT / ".env"
original = ENV.read_text(encoding="utf-8") if ENV.exists() else ""

tmp = Path(tempfile.mkdtemp(prefix="claude-cfg-"))
(tmp / "settings.json").write_text(
    json.dumps(
        {
            "env": {
                "ANTHROPIC_AUTH_TOKEN": "sk-test-123",
                "ANTHROPIC_BASE_URL": "https://ai.example.com/api",
                "ANTHROPIC_MODEL": "claude-test-model",
            }
        }
    ),
    encoding="utf-8",
)
os.environ["CLAUDE_CONFIG_DIR"] = str(tmp)

try:
    from app.config import settings, ENV_FILE  # noqa: E402

    text = ENV_FILE.read_text(encoding="utf-8")
    assert "sk-test-123" in text, ".env 未写入 token"
    assert "https://ai.example.com/api" in text, ".env 未写入 base url"
    assert settings.ai_configured, "settings 未进入已配置状态"
    assert settings.chat_endpoint == "https://ai.example.com/api/v1/chat/completions"
    print("✅ 从 settings.json 同步到 .env 成功")
    print("   端点：", settings.chat_endpoint)
    print("   模型：", settings.ai_model)
finally:
    ENV.write_text(original, encoding="utf-8")
    shutil.rmtree(tmp, ignore_errors=True)
    print("✅ 已恢复原 .env")
