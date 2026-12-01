"""AI 接入：OpenAI 兼容 Chat Completions（/v1/chat/completions）。"""
from __future__ import annotations

import json
import re
import sys
from typing import Any

import httpx

from .config import settings


class AIError(RuntimeError):
    pass


def log(msg: str) -> None:
    print(f"[ai] {msg}", file=sys.stderr, flush=True)


class AIClient:
    def __init__(self) -> None:
        self.endpoint = settings.chat_endpoint
        self.api_key = settings.ai_api_key
        self.model = settings.ai_model
        self.timeout = settings.ai_timeout

    @property
    def configured(self) -> bool:
        return settings.ai_configured

    async def chat(self, messages: list[dict[str, str]], temperature: float = 0.2,
                   max_tokens: int = 4096) -> str:
        if not self.configured:
            raise AIError("AI 未配置：缺少 AI_API_KEY 或 AI_BASE_URL")
        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json",
        }
        payload: dict[str, Any] = {
            "model": self.model,
            "messages": messages,
            "temperature": temperature,
            "max_tokens": max_tokens,
            "stream": False,
        }
        last_err: Exception | None = None
        for attempt in range(2):
            try:
                async with httpx.AsyncClient(timeout=self.timeout, follow_redirects=True) as client:
                    resp = await client.post(self.endpoint, headers=headers, json=payload)
                if resp.status_code >= 400:
                    raise AIError(f"AI 接口返回 {resp.status_code}: {resp.text[:300]}")
                data = resp.json()
                choices = data.get("choices") or []
                if not choices:
                    raise AIError(f"AI 返回结构异常: {str(data)[:300]}")
                message = choices[0].get("message") or {}
                content = message.get("content")
                if isinstance(content, list):  # 某些兼容实现返回多段内容
                    content = "".join(part.get("text", "") for part in content if isinstance(part, dict))
                if not content:
                    raise AIError("AI 返回内容为空")
                return str(content)
            except Exception as exc:  # noqa: BLE001 - 统一重试
                last_err = exc
                log(f"第 {attempt + 1} 次请求失败: {exc}")
        raise AIError(str(last_err) if last_err else "AI 请求失败")


client = AIClient()


def extract_json(text: str) -> dict | None:
    """从模型输出里尽力提取 JSON 对象。"""
    if not text:
        return None
    text = text.strip()
    fence = re.search(r"```(?:json)?\s*(\{.*?\})\s*```", text, re.S)
    candidates = []
    if fence:
        candidates.append(fence.group(1))
    candidates.append(text)
    start, end = text.find("{"), text.rfind("}")
    if start != -1 and end > start:
        candidates.append(text[start:end + 1])
    for candidate in candidates:
        try:
            data = json.loads(candidate)
            if isinstance(data, dict):
                return data
        except Exception:
            continue
    return None


def heuristic_software_name(query: str) -> str:
    q = (query or "").strip()
    lowered = q.lower()
    prefixes = [
        "我想安装", "我想要安装", "我需要安装", "我想装", "我要装", "我要安装", "帮我安装", "帮我装",
        "帮我下载", "怎么安装", "如何安装", "怎样安装", "安装一下", "安装一个", "装一个", "装个",
        "i want to install", "i want to download", "how to install", "install", "please install",
    ]
    for prefix in prefixes:
        if lowered.startswith(prefix.lower()):
            q = q[len(prefix):].strip()
            break
    q = q.strip(" \t\r\n：:，,。.!！?？\"'“”‘’")
    for suffix in ["安装教程", "安装包", "教程", "怎么装", "如何装", "吧", "吗", "呢", "呗"]:
        if q.endswith(suffix) and len(q) > len(suffix):
            q = q[: -len(suffix)].strip()
    return q or (query or "").strip()


async def extract_software(query: str) -> dict | None:
    """用 AI 从一句话里提炼软件名称，失败返回 None。"""
    if not client.configured:
        return None
    prompt = f"""从用户的一句话里提炼他想安装的软件名称。
用户输入：{query!r}

要求：
1. 只输出 JSON：{{"name": "软件官方名称", "category": "软件类别", "search": "一句话里提到的具体软件/版本线索"}}
2. name 使用英文官方名（如 MySQL、Node.js），不要带版本号。
3. 如果输入里没有明确软件，返回 {{"name": "", "category": "", "search": ""}}。
4. 不要输出任何解释文字。"""
    try:
        content = await client.chat([
            {"role": "system", "content": "你是一个精准的软件名称识别器，只输出 JSON。"},
            {"role": "user", "content": prompt},
        ], temperature=0.0, max_tokens=200)
    except AIError as exc:
        log(f"extract_software 失败: {exc}")
        return None
    data = extract_json(content)
    if not data:
        return None
    name = str(data.get("name") or "").strip()
    if not name:
        return None
    return {
        "name": name,
        "category": str(data.get("category") or "").strip(),
        "search": str(data.get("search") or "").strip(),
    }


async def suggest_versions(software_name: str, category: str = "", limit: int = 10) -> list[str]:
    """AI 兜底给出候选版本号列表。"""
    if not client.configured:
        return []
    prompt = f"""软件名称：{software_name}
类别：{category or "开发工具"}

请给出该软件最近 {limit} 个正式稳定版本号（新版本在前），不要 beta / rc / alpha。
只输出 JSON：{{"versions": ["1.2.3", "..."]}}
不要输出解释。"""
    try:
        content = await client.chat([
            {"role": "system", "content": "你熟悉各开发软件的版本发布历史，只输出 JSON。"},
            {"role": "user", "content": prompt},
        ], temperature=0.0, max_tokens=300)
    except AIError as exc:
        log(f"suggest_versions 失败: {exc}")
        return []
    data = extract_json(content)
    if not data:
        return []
    versions = data.get("versions")
    if not isinstance(versions, list):
        return []
    result: list[str] = []
    for v in versions:
        text = str(v).strip()
        if text and text not in result:
            result.append(text)
    return result[:limit]
