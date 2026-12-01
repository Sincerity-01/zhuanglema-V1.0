"""装了吗 · FastAPI 服务端入口。"""
from __future__ import annotations

import base64
import hashlib
import hmac
import json
import time
from pathlib import Path

from fastapi import Depends, FastAPI, Header, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, HTMLResponse

from . import ai, db, planner, versions
from .config import SERVER_DIR, settings
from .presets import PLATFORM_LABELS, preset_by_slug, preset_platforms
from .schemas import (
    FeedbackRequest,
    FeedbackResolveRequest,
    GenerateRequest,
    LoginRequest,
    PlanUpdateRequest,
    ResolveRequest,
)

APP_VERSION = "1.0.0"
ADMIN_DIST = SERVER_DIR.parent / "admin" / "dist"

app = FastAPI(title="装了吗 API", version=APP_VERSION,
              description="今天你装了吗？一键生成开发软件安装方案。")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

db.init_db()


# ----------------------------- helpers -----------------------------

def serialize_software(sw: dict) -> dict:
    preset = preset_by_slug(sw.get("slug", ""))
    platforms = preset_platforms(preset) if preset else (sw.get("platforms") or ["windows", "macos", "linux"])
    download_urls = (preset or {}).get("download_urls") or sw.get("download_urls") or {}
    return {
        "id": sw["id"],
        "slug": sw["slug"],
        "name": sw["name"],
        "category": sw.get("category", ""),
        "aliases": sw.get("aliases", []),
        "official_url": sw.get("official_url", ""),
        "download_urls": download_urls,
        "install_method": sw.get("install_method", "script"),
        "platforms": platforms,
        "known_versions": sw.get("known_versions", []),
    }


def serialize_plan(plan: dict, software: dict | None = None) -> dict:
    data = {
        "id": plan["id"],
        "software_id": plan["software_id"],
        "software_name": plan.get("software_name") or (software or {}).get("name", ""),
        "version": plan["version"],
        "platform": plan["platform"],
        "platform_label": PLATFORM_LABELS.get(plan["platform"], plan["platform"]),
        "markdown": plan["markdown"],
        "script": plan.get("script", ""),
        "script_type": plan.get("script_type", "powershell"),
        "install_method": plan.get("install_method", "script"),
        "official_url": plan.get("official_url", ""),
        "generated_by": plan.get("generated_by", ""),
        "model": plan.get("model", ""),
        "created_at": plan.get("created_at", ""),
        "updated_at": plan.get("updated_at", ""),
    }
    return data


def resolve_software(query: str) -> dict:
    q = (query or "").strip()
    if not q:
        raise HTTPException(status_code=400, detail="请输入想安装的软件名称")
    sw = db.find_software(q)
    if sw:
        return sw
    name = ai.heuristic_software_name(q)
    sw = db.find_software(name) if name else None
    if sw:
        return sw
    return db.create_software(name or q)


async def resolve_software_async(query: str) -> dict:
    q = (query or "").strip()
    if not q:
        raise HTTPException(status_code=400, detail="请输入想安装的软件名称")
    sw = db.find_software(q)
    if sw:
        return sw
    extracted = await ai.extract_software(q)
    name = (extracted or {}).get("name") or ai.heuristic_software_name(q)
    sw = db.find_software(name) if name else None
    if sw:
        return sw
    return db.create_software(name or q, (extracted or {}).get("category", ""))


def ai_status() -> dict:
    return {
        "configured": ai.client.configured,
        "mode": settings.ai_mode,
        "model": settings.ai_model if ai.client.configured else "",
        "endpoint": settings.chat_endpoint if ai.client.configured else "",
        "claude_sync": settings.claude_sync,
    }


# ----------------------------- public API -----------------------------

@app.get("/api/health")
def health() -> dict:
    return {
        "status": "ok",
        "name": "装了吗",
        "slogan": "今天你装了吗？",
        "version": APP_VERSION,
        "ai": ai_status(),
    }


@app.get("/api/software")
def api_software() -> dict:
    return {"items": [serialize_software(sw) for sw in db.list_software()]}


@app.post("/api/software/resolve")
async def api_resolve(payload: ResolveRequest) -> dict:
    sw = await resolve_software_async(payload.query)
    result = await versions.resolve_versions(sw, force_refresh=payload.refresh)
    db.add_event(sw["id"], "", payload.platform or "", "resolve")
    return {
        "software": serialize_software(sw),
        "versions": [
            {
                "version": v["version"],
                "label": v.get("label", ""),
                "is_latest": bool(v.get("is_latest")),
                "source": v.get("source", ""),
                "released_at": v.get("released_at", ""),
            }
            for v in result["versions"]
        ],
        "source": result["source"],
        "cached": result["cached"],
        "ai": ai_status(),
    }


@app.post("/api/plans/generate")
async def api_generate(payload: GenerateRequest) -> dict:
    if payload.platform not in PLATFORM_LABELS:
        raise HTTPException(status_code=400, detail="平台必须是 windows / macos / linux")

    if payload.software_id:
        sw = db.get_software_by_id(payload.software_id)
        if not sw:
            raise HTTPException(status_code=404, detail="软件不存在")
    elif payload.query:
        sw = await resolve_software_async(payload.query)
    else:
        raise HTTPException(status_code=400, detail="缺少 software_id 或 query")

    platforms = serialize_software(sw)["platforms"]
    if payload.platform not in platforms:
        raise HTTPException(status_code=400, detail=f"{sw['name']} 暂不支持该平台")

    version = payload.version or "latest"
    existing = db.get_plan_by_key(sw["id"], version, payload.platform)
    if existing and not payload.force:
        db.add_event(sw["id"], version, payload.platform, "generate")
        return {"plan": serialize_plan(existing, sw), "software": serialize_software(sw), "cached": True}

    result = await planner.generate_plan(sw, version, payload.platform)
    plan = db.save_plan(
        software_id=sw["id"],
        version=version,
        platform=payload.platform,
        markdown=result["markdown"],
        script=result.get("script", ""),
        script_type=result.get("script_type", "powershell"),
        install_method=result.get("install_method", "script"),
        official_url=result.get("official_url", ""),
        model=result.get("model", ""),
        generated_by=result.get("generated_by", "fallback"),
    )
    db.add_event(sw["id"], version, payload.platform, "generate")
    return {
        "plan": serialize_plan(plan, sw),
        "software": serialize_software(sw),
        "cached": False,
        "ai_error": result.get("ai_error", ""),
    }


@app.get("/api/plans/{plan_id}")
def api_plan(plan_id: int) -> dict:
    plan = db.get_plan(plan_id)
    if not plan:
        raise HTTPException(status_code=404, detail="方案不存在")
    return {"plan": serialize_plan(plan)}


@app.post("/api/plans/{plan_id}/feedback")
def api_feedback(plan_id: int, payload: FeedbackRequest) -> dict:
    plan = db.get_plan(plan_id)
    if not plan:
        raise HTTPException(status_code=404, detail="方案不存在")
    row = db.add_feedback(plan_id, payload.rating, payload.comment.strip())
    return {"ok": True, "feedback": row}


# ----------------------------- admin auth -----------------------------

def _sign(payload: str) -> str:
    return hmac.new(settings.secret_key.encode(), payload.encode(), hashlib.sha256).hexdigest()


def make_token(hours: int = 72) -> str:
    payload = base64.urlsafe_b64encode(
        json.dumps({"exp": int(time.time()) + hours * 3600}).encode()
    ).decode().rstrip("=")
    return f"{payload}.{_sign(payload)}"


def verify_token(token: str) -> bool:
    try:
        payload, sig = token.split(".", 1)
        if not hmac.compare_digest(sig, _sign(payload)):
            return False
        padded = payload + "=" * (-len(payload) % 4)
        data = json.loads(base64.urlsafe_b64decode(padded))
        return int(data.get("exp", 0)) > int(time.time())
    except Exception:
        return False


async def require_admin(authorization: str | None = Header(default=None)) -> None:
    if not authorization or not authorization.lower().startswith("bearer "):
        raise HTTPException(status_code=401, detail="请先登录管理后台")
    if not verify_token(authorization.split(" ", 1)[1].strip()):
        raise HTTPException(status_code=401, detail="登录已过期，请重新登录")


@app.post("/api/admin/login")
def admin_login(payload: LoginRequest) -> dict:
    if not hmac.compare_digest(payload.password, settings.admin_password):
        raise HTTPException(status_code=401, detail="密码不对，再想想？")
    return {"token": make_token(), "expires_in_hours": 72}


@app.get("/api/admin/plans")
def admin_plans(_: None = Depends(require_admin)) -> dict:
    return {"items": [serialize_plan(p) for p in db.list_plans()]}


@app.put("/api/admin/plans/{plan_id}")
def admin_update_plan(plan_id: int, payload: PlanUpdateRequest, _: None = Depends(require_admin)) -> dict:
    plan = db.update_plan_markdown(plan_id, payload.markdown)
    if not plan:
        raise HTTPException(status_code=404, detail="方案不存在")
    return {"plan": serialize_plan(plan)}


@app.delete("/api/admin/plans/{plan_id}")
def admin_delete_plan(plan_id: int, _: None = Depends(require_admin)) -> dict:
    if not db.delete_plan(plan_id):
        raise HTTPException(status_code=404, detail="方案不存在")
    return {"ok": True}


@app.post("/api/admin/plans/{plan_id}/regenerate")
async def admin_regenerate(plan_id: int, _: None = Depends(require_admin)) -> dict:
    plan = db.get_plan(plan_id)
    if not plan:
        raise HTTPException(status_code=404, detail="方案不存在")
    sw = db.get_software_by_id(plan["software_id"])
    if not sw:
        raise HTTPException(status_code=404, detail="软件不存在")
    result = await planner.generate_plan(sw, plan["version"], plan["platform"])
    updated = db.save_plan(
        software_id=sw["id"],
        version=plan["version"],
        platform=plan["platform"],
        markdown=result["markdown"],
        script=result.get("script", ""),
        script_type=result.get("script_type", "powershell"),
        install_method=result.get("install_method", "script"),
        official_url=result.get("official_url", ""),
        model=result.get("model", ""),
        generated_by=result.get("generated_by", "fallback"),
    )
    return {"plan": serialize_plan(updated, sw)}


@app.get("/api/admin/feedback")
def admin_feedback(_: None = Depends(require_admin)) -> dict:
    return {"items": db.list_feedback()}


@app.put("/api/admin/feedback/{feedback_id}")
def admin_feedback_resolve(feedback_id: int, payload: FeedbackResolveRequest,
                           _: None = Depends(require_admin)) -> dict:
    if not db.set_feedback_resolved(feedback_id, payload.resolved):
        raise HTTPException(status_code=404, detail="反馈不存在")
    return {"ok": True}


@app.get("/api/admin/stats")
def admin_stats(_: None = Depends(require_admin)) -> dict:
    return db.get_stats()


@app.get("/api/admin/software")
def admin_software(_: None = Depends(require_admin)) -> dict:
    return {"items": [serialize_software(sw) for sw in db.list_software()]}


# ----------------------------- admin SPA & root -----------------------------

@app.get("/", response_class=HTMLResponse)
def index() -> str:
    return f"""<!doctype html><html lang="zh-CN"><head><meta charset="utf-8">
<title>装了吗 · API</title>
<style>
body{{font-family:-apple-system,BlinkMacSystemFont,'Segoe UI',sans-serif;background:#fef6e4;color:#1f2937;
display:flex;align-items:center;justify-content:center;min-height:100vh;margin:0}}
.card{{background:#fff;border-radius:24px;padding:48px;box-shadow:0 20px 60px rgba(244,114,182,.25);text-align:center;max-width:560px}}
h1{{font-size:40px;margin:0 0 8px}} .slogan{{color:#ec4899;font-size:20px;margin-bottom:24px;font-weight:600}}
a{{display:inline-block;margin:6px;padding:12px 22px;border-radius:999px;background:#ec4899;color:#fff;text-decoration:none;font-weight:600}}
a.alt{{background:#6366f1}} code{{background:#f3f4f6;padding:2px 8px;border-radius:8px}}
.badge{{display:inline-block;padding:4px 12px;border-radius:999px;background:{'#dcfce7' if ai.client.configured else '#fef3c7'};
color:{'#166534' if ai.client.configured else '#92400e'};font-size:13px;margin-bottom:18px}}
</style></head><body><div class="card">
<h1>装了吗 🧰</h1><div class="slogan">今天你装了吗？</div>
<div class="badge">AI 模式：{'已连接 · ' + settings.ai_model if ai.client.configured else '未配置（使用内置规则引擎）'}</div>
<p>服务端运行中 · v{APP_VERSION}</p>
<div><a href="/admin">进入管理后台</a><a class="alt" href="/docs">API 文档</a></div>
<p style="margin-top:22px;color:#6b7280;font-size:14px">
桌面端默认连接 <code>http://127.0.0.1:{settings.port}</code></p>
</div></body></html>"""


@app.get("/admin", response_class=HTMLResponse)
@app.get("/admin/{path:path}", response_class=HTMLResponse)
def admin_spa(path: str = ""):
    index_file = ADMIN_DIST / "index.html"
    if path:
        candidate = (ADMIN_DIST / path).resolve()
        if str(candidate).startswith(str(ADMIN_DIST.resolve())) and candidate.is_file():
            return FileResponse(candidate)
    if index_file.exists():
        return FileResponse(index_file)
    return HTMLResponse(
        """<!doctype html><html lang="zh-CN"><body style="font-family:sans-serif;padding:48px;background:#fef6e4">
        <h1>装了吗 · 管理后台还没构建 🏗️</h1>
        <p>请在 <code>admin</code> 目录执行：</p>
        <pre style="background:#fff;padding:16px;border-radius:12px">npm install
npm run build</pre>
        <p>然后刷新本页。</p></body></html>""",
        status_code=200,
    )
