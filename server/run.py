"""启动服务端：uv run python run.py"""
import sys

from app.config import settings

if __name__ == "__main__":
    try:
        sys.stdout.reconfigure(encoding="utf-8")
        sys.stderr.reconfigure(encoding="utf-8")
    except Exception:
        pass
    import uvicorn

    print(f"🍭 装了吗服务端启动：http://{settings.host}:{settings.port}")
    print(f"   管理后台：http://{settings.host}:{settings.port}/admin")
    print(f"   AI 模式：{settings.ai_mode}（{settings.ai_model if settings.ai_configured else '内置规则引擎'}）")
    uvicorn.run("app.main:app", host=settings.host, port=settings.port, reload=False)
