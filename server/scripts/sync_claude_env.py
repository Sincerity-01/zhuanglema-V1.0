"""手动把 ~/.claude/settings.json 的 AI 配置同步到 server/.env。"""
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app.config import ENV_FILE, sync_env_from_claude  # noqa: E402


def main() -> None:
    info = sync_env_from_claude()
    print(f".env 路径: {ENV_FILE}")
    if info.get("source"):
        print("✅ 已从 ~/.claude/settings.json 同步：")
        print(f"   Base URL: {info.get('base_url') or '(默认)'}")
        print(f"   Model: {info.get('model') or '(默认)'}")
    else:
        print("⚠️ 未在 ~/.claude/settings.json 找到 ANTHROPIC_AUTH_TOKEN，")
        print("   请手动编辑 server/.env 填写 AI_API_KEY / AI_BASE_URL。")


if __name__ == "__main__":
    main()
