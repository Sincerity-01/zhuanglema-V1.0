"""全局配置：环境变量 + ~/.claude/settings.json 自动同步。"""
from __future__ import annotations

import json
import os
import secrets
from dataclasses import dataclass, field
from pathlib import Path

from dotenv import load_dotenv, set_key

SERVER_DIR = Path(__file__).resolve().parent.parent
ENV_FILE = SERVER_DIR / ".env"
DATA_DIR = SERVER_DIR / "data"

DEFAULT_ENV_TEMPLATE = """# ===== 装了吗 服务端配置 =====
# AI 使用 OpenAI 兼容协议（/v1/chat/completions）
# 启动时会自动读取 ~/.claude/settings.json 中的 ANTHROPIC_AUTH_TOKEN / ANTHROPIC_BASE_URL
AI_API_KEY=
AI_BASE_URL=
AI_MODEL=claude-sonnet-4-5
AI_TIMEOUT=90
# 管理后台登录密码
ADMIN_PASSWORD=changeme
# 服务端密钥（自动生成）
SECRET_KEY=
HOST=127.0.0.1
PORT=8000
"""


def _read_claude_settings() -> dict:
    """读取 ~/.claude/settings.json 的 env 字段（兼容 Windows / macOS / Linux）。"""
    candidates = [
        Path.home() / ".claude" / "settings.json",
        Path(os.environ.get("CLAUDE_CONFIG_DIR", "")) / "settings.json"
        if os.environ.get("CLAUDE_CONFIG_DIR")
        else None,
    ]
    # Claude Code 在部分平台会写到 ~/.config/claude/settings.json
    candidates.append(Path.home() / ".config" / "claude" / "settings.json")

    for path in candidates:
        if not path or not path.exists():
            continue
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except Exception:
            continue
        env = data.get("env") or {}
        if isinstance(env, dict) and env:
            return env
    return {}


def sync_env_from_claude() -> dict:
    """把 Claude 配置同步进 .env（只在能读到 token 时写入）。"""
    info: dict[str, str] = {"source": ""}
    if not ENV_FILE.exists():
        ENV_FILE.write_text(DEFAULT_ENV_TEMPLATE, encoding="utf-8")

    claude_env = _read_claude_settings()
    token = (
        claude_env.get("ANTHROPIC_AUTH_TOKEN")
        or claude_env.get("ANTHROPIC_API_KEY")
        or ""
    ).strip()
    base_url = (claude_env.get("ANTHROPIC_BASE_URL") or "").strip()
    model = (
        claude_env.get("ANTHROPIC_MODEL")
        or claude_env.get("ANTHROPIC_DEFAULT_SONNET_MODEL")
        or ""
    ).strip()

    if token:
        set_key(str(ENV_FILE), "AI_API_KEY", token)
        if base_url:
            set_key(str(ENV_FILE), "AI_BASE_URL", base_url)
        if model:
            set_key(str(ENV_FILE), "AI_MODEL", model)
        info = {"source": "claude-settings", "base_url": base_url, "model": model}

    # 确保 SECRET_KEY 存在
    load_dotenv(ENV_FILE, override=False)
    if not os.getenv("SECRET_KEY"):
        set_key(str(ENV_FILE), "SECRET_KEY", secrets.token_hex(32))
    return info


def normalize_chat_endpoint(base_url: str) -> str:
    """把各种 Base URL 统一成 /chat/completions 端点。"""
    base = (base_url or "").strip().rstrip("/")
    if not base:
        return ""
    if base.endswith("/chat/completions"):
        return base
    if base.endswith("/v1"):
        return base + "/chat/completions"
    return base + "/v1/chat/completions"


@dataclass
class Settings:
    ai_api_key: str = ""
    ai_base_url: str = ""
    ai_model: str = "claude-sonnet-4-5"
    ai_timeout: float = 90.0
    admin_password: str = "changeme"
    secret_key: str = ""
    host: str = "127.0.0.1"
    port: int = 8000
    db_path: Path = field(default_factory=lambda: DATA_DIR / "zhuanglema.db")
    claude_sync: dict = field(default_factory=dict)

    @property
    def ai_configured(self) -> bool:
        return bool(self.ai_api_key and self.ai_base_url)

    @property
    def chat_endpoint(self) -> str:
        return normalize_chat_endpoint(self.ai_base_url)

    @property
    def ai_mode(self) -> str:
        return "ai" if self.ai_configured else "fallback"


def load_settings() -> Settings:
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    info = sync_env_from_claude()
    load_dotenv(ENV_FILE, override=False)

    def env(name: str, default: str = "") -> str:
        return (os.getenv(name) or default).strip()

    try:
        timeout = float(env("AI_TIMEOUT", "90"))
    except ValueError:
        timeout = 90.0

    settings = Settings(
        ai_api_key=env("AI_API_KEY"),
        ai_base_url=env("AI_BASE_URL"),
        ai_model=env("AI_MODEL", "claude-sonnet-4-5"),
        ai_timeout=timeout,
        admin_password=env("ADMIN_PASSWORD", "changeme"),
        secret_key=env("SECRET_KEY"),
        host=env("HOST", "127.0.0.1"),
        port=int(env("PORT", "8000") or 8000),
        claude_sync=info,
    )
    return settings


settings = load_settings()
