"""版本获取：缓存 → 官方结构化源 → 官网/联网页面抓取 → AI 推断 → 内置兜底。

优先级：
1. 官方结构化信源（npm/PyPI/GitHub/releases/tags 等官方 API）；
2. 官网页面联网抓取（当没有结构化源，或结构化源返回为空时）；
3. AI 推断（完全兜底）；
4. 内置 known_versions 兜底。
"""
from __future__ import annotations

import re
import sys
from typing import Any

import httpx

from . import ai, db
from .presets import preset_by_slug

USER_AGENT = "ZhuangLeMa/1.0 (install helper; contact: local)"
MAX_VERSIONS = 15

# 版本号粗略匹配：1.2.3、21、17_5、8.0.43、24.4.1 等；单独的 4 位年份不当版本
_VERSION_RE = re.compile(r"\d+(?:[.\-_]\d+){1,4}(?:[.\-_][0-9A-Za-z]+)?")


def log(msg: str) -> None:
    print(f"[versions] {msg}", file=sys.stderr, flush=True)


def _clean_version(raw: str) -> str:
    """把任意 tag/文本里尽量提取一个可排序的版本号，失败返回空字符串。

    如 mysql-8.0.43 → 8.0.43，REL_17_5 → 17.5，v24.4.1 → 24.4.1，go1.24.5 → 1.24.5。
    """
    s = str(raw or "").strip()
    m = _VERSION_RE.search(s)
    if not m:
        return ""
    v = m.group(0).replace("_", ".")
    # 单独 4 位数字很可能是年份，不是版本号（比如页脚版权）
    if re.fullmatch(r"\d{4}", v):
        return ""
    v = v.rstrip(".")
    return v


def _version_key(version: str) -> tuple:
    parts = re.findall(r"\d+", version)
    nums = [int(p) for p in parts[:4]]
    while len(nums) < 4:
        nums.append(0)
    return tuple(nums)


def _finalize(items: list[dict], source: str, latest_hint: str = "") -> list[dict]:
    dedup: dict[str, dict] = {}
    for item in items:
        raw = item.get("version")
        if not raw:
            continue
        version = _clean_version(str(raw))
        if not version or version.lower() in {"latest", "stable"}:
            continue
        if version in dedup:
            continue
        dedup[version] = {
            "version": version,
            "label": item.get("label", ""),
            "source": item.get("source", source),
            "released_at": item.get("released_at", ""),
            "is_latest": False,
        }
    ordered = sorted(dedup.values(), key=lambda x: _version_key(x["version"]), reverse=True)[
        :MAX_VERSIONS
    ]

    latest = _clean_version(latest_hint) if latest_hint else ""
    if latest in dedup:
        for row in ordered:
            row["is_latest"] = row["version"] == latest
    if ordered and not any(r["is_latest"] for r in ordered):
        ordered[0]["is_latest"] = True
    return ordered


async def _get_json(url: str, timeout: float = 10.0) -> Any:
    async with httpx.AsyncClient(timeout=timeout, follow_redirects=True,
                                 headers={"User-Agent": USER_AGENT, "Accept": "application/json"}) as client:
        resp = await client.get(url)
        resp.raise_for_status()
        return resp.json()


async def _get_text(url: str, timeout: float = 12.0) -> str:
    async with httpx.AsyncClient(timeout=timeout, follow_redirects=True,
                                 headers={"User-Agent": USER_AGENT, "Accept": "text/html,*/*"}) as client:
        resp = await client.get(url)
        resp.raise_for_status()
        return resp.text


# ---------------- 官方结构化源 ----------------

async def _fetch_npm(ref: str) -> tuple[list[dict], str]:
    data = await _get_json(f"https://registry.npmjs.org/{ref}")
    latest = (data.get("dist-tags") or {}).get("latest", "")
    times = data.get("time") or {}
    items = []
    for version in (data.get("versions") or {}).keys():
        if re.search(r"-(alpha|beta|rc|canary|next|dev|pre)", version, re.I):
            continue
        items.append({"version": version, "released_at": times.get(version, "")})
    return _finalize(items, "npm", latest), "npm registry"


async def _fetch_pypi(ref: str) -> tuple[list[dict], str]:
    data = await _get_json(f"https://pypi.org/pypi/{ref}/json")
    latest = (data.get("info") or {}).get("version", "")
    releases = data.get("releases") or {}
    items = []
    for version, files in releases.items():
        if re.search(r"(a|b|rc|dev)\d*$", version, re.I):
            continue
        upload = ""
        if isinstance(files, list) and files:
            upload = (files[0] or {}).get("upload_time_iso_8601", "") or (files[0] or {}).get("upload_time", "")
        items.append({"version": version, "released_at": upload})
    return _finalize(items, "pypi", latest), "PyPI"


async def _fetch_github(ref: str) -> tuple[list[dict], str]:
    releases: list[dict] = []
    try:
        data = await _get_json(f"https://api.github.com/repos/{ref}/releases?per_page=30")
        if isinstance(data, list):
            releases = data
    except Exception as exc:
        log(f"GitHub releases 失败 {ref}: {exc}")
    items = []
    latest = ""
    for rel in releases:
        if rel.get("draft"):
            continue
        tag = rel.get("tag_name") or rel.get("name") or ""
        if not tag:
            continue
        items.append({
            "version": tag,
            "released_at": rel.get("published_at", ""),
            "label": "预发布" if rel.get("prerelease") else "",
        })
        if not latest and not rel.get("prerelease") and not rel.get("draft"):
            latest = tag
    source = "GitHub Releases"

    if not items:
        try:
            tags = await _get_json(f"https://api.github.com/repos/{ref}/tags?per_page=30")
            if isinstance(tags, list):
                for tag in tags:
                    name = tag.get("name") if isinstance(tag, dict) else ""
                    if name:
                        items.append({"version": name})
        except Exception as exc:
            log(f"GitHub tags 失败 {ref}: {exc}")
        source = "GitHub Tags"

    if not items:
        # GitHub API 无 token 时限流严重，用公开的 tags.atom（不受 API 限流影响）
        try:
            text = await _get_text(f"https://github.com/{ref}/tags.atom", timeout=14)
            titles = re.findall(r"<entry>.*?<title>(.*?)</title>", text, re.S)
            for title in titles:
                title = title.strip()
                if title:
                    items.append({"version": title})
            source = "GitHub Tags (Atom)"
        except Exception as exc:
            log(f"GitHub tags.atom 失败 {ref}: {exc}")

    if not items:
        raise RuntimeError(f"无法获取 GitHub 版本：{ref}")
    return _finalize(items, "github", latest), source


async def _fetch_maven(ref: str) -> tuple[list[dict], str]:
    group, _, artifact = ref.partition(":")
    url = (
        "https://search.maven.org/solrsearch/select?q="
        f'g:%22{group}%22+AND+a:%22{artifact}%22&core=gav&rows=30&wt=json'
    )
    data = await _get_json(url)
    docs = ((data.get("response") or {}).get("docs") or []) if isinstance(data, dict) else []
    items = [{"version": d.get("v", "")} for d in docs if isinstance(d, dict)]
    return _finalize(items, "maven", items[0]["version"] if items else ""), "Maven Central"


async def _fetch_nodejs(ref: str) -> tuple[list[dict], str]:
    data = await _get_json("https://nodejs.org/dist/index.json")
    items = []
    latest = ""
    for row in data if isinstance(data, list) else []:
        version = row.get("version", "")
        if re.search(r"-(alpha|beta|rc|nightly)", version, re.I):
            continue
        lts = row.get("lts")
        label = f"LTS · {lts}" if lts else ""
        items.append({"version": version, "released_at": row.get("date", ""), "label": label})
        if not latest and lts:
            latest = version
    if not latest and items:
        latest = items[0]["version"]
    return _finalize(items, "nodejs.org", latest), "nodejs.org/dist"


async def _fetch_go(ref: str) -> tuple[list[dict], str]:
    data = await _get_json("https://go.dev/dl/?mode=json")
    items = [{"version": row.get("version", ""), "label": "" if row.get("stable") else "非稳定"} for row in (data or [])]
    return _finalize(items, "go.dev", items[0]["version"] if items else ""), "go.dev/dl"


async def _fetch_adoptium(ref: str) -> tuple[list[dict], str]:
    data = await _get_json(ref)
    names = (data or {}).get("release_names") or []
    latest = (data or {}).get("most_recent_feature_release") or ""
    items = [{"version": name} for name in names]
    return _finalize(items, "adoptium", f"{latest}.0" if latest and "." not in latest else latest), "Adoptium API"


# ---------------- 官网/联网页面抓取（Tier B） ----------------

async def _fetch_html_versions(url: str) -> list[dict]:
    """从官网页面里抓出版本号。

    提取版本号粗略匹配并做质量过滤，避免把年份等误判为版本。
    """
    text = await _get_text(url)
    tokens: list[str] = []
    for m in _VERSION_RE.finditer(text):
        v = _clean_version(m.group(0))
        if not v:
            continue
        if v in tokens:
            continue
        tokens.append(v)

    # 质量过滤：剔除太小的单数字/年份，保留至少含一个分隔点且首段合理的版本
    filtered: list[str] = []
    for v in tokens:
        parts = re.findall(r"\d+", v)
        if not parts:
            continue
        if len(parts) == 1:
            n = int(parts[0])
            if n > 2100 or 2000 <= n <= 2100:  # 大概率年份
                continue
        if len(v) > 30:
            continue
        filtered.append(v)

    if not filtered:
        return []
    latest = filtered[0]
    items = [{"version": v, "released_at": "", "label": "最新" if v == latest else ""} for v in filtered[:MAX_VERSIONS]]
    return _finalize(items, "官网页面", latest)


FETCHERS = {
    "npm": _fetch_npm,
    "pypi": _fetch_pypi,
    "github": _fetch_github,
    "maven": _fetch_maven,
    "nodejs": _fetch_nodejs,
    "go": _fetch_go,
    "adoptium": _fetch_adoptium,
}


def preset_known_versions(slug: str) -> list[str]:
    preset = preset_by_slug(slug)
    return list(preset.get("known_versions", [])) if preset else []


def _preset_versions(software: dict) -> list[dict]:
    known = software.get("known_versions") or []
    items = [{"version": v, "source": "preset", "label": "内置推荐" if i == 0 else ""} for i, v in enumerate(known)]
    if not items:
        items = [{"version": "latest", "source": "preset", "label": "官方最新版"}]
    return items


async def resolve_versions(software: dict, force_refresh: bool = False) -> dict:
    """返回 {versions, source, cached}。

    抓取优先级：官方结构化信源 → 官网/联网页面抓取 → AI 推断 → 内置列表。
    """
    software_id = software["id"]
    if not force_refresh:
        cached = db.get_cached_versions(software_id)
        if cached:
            return {"versions": cached, "source": "缓存", "cached": True}

    source_type = software.get("source_type") or "none"
    source_ref = software.get("source_ref") or ""
    fetcher = FETCHERS.get(source_type)
    preset = preset_by_slug(software.get("slug", "")) or {}

    # Tier A：官方结构化信源
    if fetcher and source_ref:
        try:
            versions, source_name = await fetcher(source_ref)
            if versions:
                db.replace_versions(software_id, versions)
                log(f"{software['name']} 版本来自官方源：{source_name}")
                return {"versions": versions, "source": source_name, "cached": False}
        except Exception as exc:
            log(f"{software['name']} 官方源获取失败，降级：{exc}")

    # Tier B：官网 / 联网页面抓取
    version_url = (
        software.get("version_url")
        or preset.get("version_url")
        or software.get("official_url")
        or preset.get("official_url")
    )
    if version_url:
        try:
            web_versions = await _fetch_html_versions(version_url)
            if web_versions:
                db.replace_versions(software_id, web_versions)
                log(f"{software['name']} 版本来自官网页面抓取：{version_url}")
                return {"versions": web_versions, "source": "官网页面抓取", "cached": False}
        except Exception as exc:
            log(f"{software['name']} 官网页面抓取失败，降级：{exc}")

    # Tier C：AI 推断（完全兜底）
    ai_versions = await ai.suggest_versions(software["name"], software.get("category", ""))
    if ai_versions:
        items = [{"version": v, "source": "ai", "label": ""} for v in ai_versions]
        if len(items) > 0:
            items[0]["label"] = "AI 推荐"
            items[0]["is_latest"] = True
        db.replace_versions(software_id, items)
        log(f"{software['name']} 版本来自 AI 推断")
        return {"versions": db.get_cached_versions(software_id), "source": "AI 补充", "cached": False}

    # Tier D：内置列表兜底
    items = _preset_versions(software)
    for i, item in enumerate(items):
        item["is_latest"] = i == 0
    db.replace_versions(software_id, items)
    versions = db.get_cached_versions(software_id)
    return {"versions": versions, "source": "内置列表", "cached": False}
