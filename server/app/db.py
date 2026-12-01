"""SQLite 数据访问层。"""
from __future__ import annotations

import contextlib
import json
import sqlite3
from datetime import datetime, timedelta
from typing import Any, Iterator

from .config import settings
from .presets import PRESETS, PLATFORMS, preset_platforms

SCHEMA = """
CREATE TABLE IF NOT EXISTS software (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    slug TEXT NOT NULL UNIQUE,
    name TEXT NOT NULL,
    aliases TEXT NOT NULL DEFAULT '[]',
    category TEXT DEFAULT '',
    source_type TEXT DEFAULT 'none',
    source_ref TEXT DEFAULT '',
    official_url TEXT DEFAULT '',
    download_urls TEXT NOT NULL DEFAULT '{}',
    install_method TEXT NOT NULL DEFAULT 'script',
    platforms TEXT NOT NULL DEFAULT '["windows","macos","linux"]',
    known_versions TEXT NOT NULL DEFAULT '[]',
    description TEXT DEFAULT '',
    created_at TEXT NOT NULL DEFAULT (datetime('now', 'localtime'))
);

CREATE TABLE IF NOT EXISTS versions (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    software_id INTEGER NOT NULL,
    version TEXT NOT NULL,
    label TEXT DEFAULT '',
    source TEXT DEFAULT '',
    is_latest INTEGER DEFAULT 0,
    released_at TEXT DEFAULT '',
    fetched_at TEXT NOT NULL DEFAULT (datetime('now', 'localtime')),
    UNIQUE (software_id, version),
    FOREIGN KEY (software_id) REFERENCES software(id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS plans (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    software_id INTEGER NOT NULL,
    version TEXT NOT NULL,
    platform TEXT NOT NULL,
    markdown TEXT NOT NULL,
    script TEXT DEFAULT '',
    script_type TEXT DEFAULT 'powershell',
    install_method TEXT NOT NULL DEFAULT 'script',
    official_url TEXT DEFAULT '',
    model TEXT DEFAULT '',
    generated_by TEXT DEFAULT 'fallback',
    created_at TEXT NOT NULL DEFAULT (datetime('now', 'localtime')),
    updated_at TEXT NOT NULL DEFAULT (datetime('now', 'localtime')),
    UNIQUE (software_id, version, platform),
    FOREIGN KEY (software_id) REFERENCES software(id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS feedback (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    plan_id INTEGER,
    software_id INTEGER,
    rating TEXT NOT NULL DEFAULT 'valid',
    comment TEXT DEFAULT '',
    resolved INTEGER NOT NULL DEFAULT 0,
    created_at TEXT NOT NULL DEFAULT (datetime('now', 'localtime')),
    FOREIGN KEY (plan_id) REFERENCES plans(id) ON DELETE SET NULL
);

CREATE TABLE IF NOT EXISTS events (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    software_id INTEGER,
    version TEXT DEFAULT '',
    platform TEXT DEFAULT '',
    kind TEXT NOT NULL DEFAULT 'generate',
    created_at TEXT NOT NULL DEFAULT (datetime('now', 'localtime'))
);

CREATE INDEX IF NOT EXISTS idx_versions_sw ON versions(software_id);
CREATE INDEX IF NOT EXISTS idx_plans_sw ON plans(software_id);
CREATE INDEX IF NOT EXISTS idx_events_sw ON events(software_id);
CREATE INDEX IF NOT EXISTS idx_feedback_resolved ON feedback(resolved);
"""


def connect() -> sqlite3.Connection:
    conn = sqlite3.connect(settings.db_path, timeout=15, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    conn.execute("PRAGMA journal_mode = WAL")
    return conn


@contextlib.contextmanager
def db() -> Iterator[sqlite3.Connection]:
    conn = connect()
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def now_iso() -> str:
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def _row_to_software(row: sqlite3.Row) -> dict[str, Any]:
    data = dict(row)
    for key in ("aliases", "download_urls", "platforms", "known_versions"):
        try:
            data[key] = json.loads(data.get(key) or "[]" if key != "download_urls" else data.get(key) or "{}")
        except Exception:
            data[key] = [] if key != "download_urls" else {}
    return data


def seed_software() -> None:
    with db() as conn:
        for p in PRESETS:
            aliases = json.dumps(p.get("aliases", []), ensure_ascii=False)
            download_urls = json.dumps(p.get("download_urls", {}), ensure_ascii=False)
            platforms = json.dumps(preset_platforms(p), ensure_ascii=False)
            known = json.dumps(p.get("known_versions", []), ensure_ascii=False)
            conn.execute(
                """
                INSERT INTO software (slug, name, aliases, category, source_type, source_ref,
                                      official_url, download_urls, install_method, platforms,
                                      known_versions, description)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(slug) DO UPDATE SET
                    name = excluded.name,
                    aliases = excluded.aliases,
                    category = excluded.category,
                    source_type = excluded.source_type,
                    source_ref = excluded.source_ref,
                    official_url = excluded.official_url,
                    download_urls = excluded.download_urls,
                    install_method = excluded.install_method,
                    platforms = excluded.platforms,
                    known_versions = excluded.known_versions,
                    description = excluded.description
                """,
                (
                    p["slug"], p["name"], aliases, p.get("category", ""),
                    p.get("source_type", "none"), p.get("source_ref", ""),
                    p.get("official_url", ""), download_urls,
                    p.get("install_method", "script"), platforms, known,
                    p.get("description", ""),
                ),
            )


def init_db() -> None:
    settings.db_path.parent.mkdir(parents=True, exist_ok=True)
    with db() as conn:
        conn.executescript(SCHEMA)
    seed_software()


# ----------------------------- software -----------------------------

def get_software_by_id(software_id: int) -> dict | None:
    with db() as conn:
        row = conn.execute("SELECT * FROM software WHERE id = ?", (software_id,)).fetchone()
    return _row_to_software(row) if row else None


def get_software_by_slug(slug: str) -> dict | None:
    with db() as conn:
        row = conn.execute("SELECT * FROM software WHERE slug = ?", (slug,)).fetchone()
    return _row_to_software(row) if row else None


def list_software() -> list[dict]:
    with db() as conn:
        rows = conn.execute("SELECT * FROM software ORDER BY id").fetchall()
    return [_row_to_software(r) for r in rows]


def _normalize(text: str) -> str:
    return "".join((text or "").lower().split())


def find_software(query: str) -> dict | None:
    q = _normalize(query)
    if not q:
        return None
    items = list_software()
    # 1. 名称 / 别名精确匹配
    for item in items:
        candidates = [item["name"], item["slug"], *item["aliases"]]
        if any(_normalize(c) == q for c in candidates):
            return item
    # 2. 包含匹配（用较长别名优先，避免 node 命中 nodejs 误伤）
    best: tuple[int, dict] | None = None
    for item in items:
        candidates = [item["name"], item["slug"], *item["aliases"]]
        for c in candidates:
            nc = _normalize(c)
            if not nc:
                continue
            if nc in q or (len(q) >= 3 and q in nc):
                score = len(nc)
                if best is None or score > best[0]:
                    best = (score, item)
    return best[1] if best else None


def create_software(name: str, category: str = "") -> dict:
    """用户输入了未收录的软件时，动态建档。"""
    import re

    clean_name = (name or "").strip()[:80]
    if not clean_name:
        clean_name = "未知软件"
    slug = re.sub(r"[^a-z0-9]+", "-", clean_name.lower()).strip("-") or "software"
    with db() as conn:
        base = slug
        idx = 1
        while conn.execute("SELECT 1 FROM software WHERE slug = ?", (slug,)).fetchone():
            idx += 1
            slug = f"{base}-{idx}"
        conn.execute(
            """INSERT INTO software (slug, name, aliases, category, source_type, source_ref,
                                     official_url, download_urls, install_method, platforms,
                                     known_versions, description)
               VALUES (?, ?, ?, ?, 'none', '', '', '{}', 'script', ?, '["latest"]', '')""",
            (slug, clean_name, json.dumps([clean_name], ensure_ascii=False), category or "其他",
             json.dumps(PLATFORMS, ensure_ascii=False)),
        )
        row = conn.execute("SELECT * FROM software WHERE slug = ?", (slug,)).fetchone()
    assert row is not None
    return _row_to_software(row)


# ----------------------------- versions -----------------------------

def get_cached_versions(software_id: int, max_age_hours: int = 24) -> list[dict]:
    threshold = (datetime.now() - timedelta(hours=max_age_hours)).strftime("%Y-%m-%d %H:%M:%S")
    with db() as conn:
        rows = conn.execute(
            "SELECT * FROM versions WHERE software_id = ? AND fetched_at >= ? ORDER BY is_latest DESC, id ASC",
            (software_id, threshold),
        ).fetchall()
    return [dict(r) for r in rows]


def replace_versions(software_id: int, versions: list[dict]) -> None:
    with db() as conn:
        conn.execute("DELETE FROM versions WHERE software_id = ?", (software_id,))
        for v in versions:
            conn.execute(
                """INSERT OR REPLACE INTO versions (software_id, version, label, source, is_latest, released_at, fetched_at)
                   VALUES (?, ?, ?, ?, ?, ?, ?)""",
                (
                    software_id, v["version"], v.get("label", ""), v.get("source", ""),
                    1 if v.get("is_latest") else 0, v.get("released_at", ""), now_iso(),
                ),
            )


# ----------------------------- plans -----------------------------

def _row_to_plan(row: sqlite3.Row) -> dict[str, Any]:
    data = dict(row)
    if "software_name" not in data:
        data["software_name"] = ""
    return data


def get_plan_by_key(software_id: int, version: str, platform: str) -> dict | None:
    with db() as conn:
        row = conn.execute(
            "SELECT p.*, s.name AS software_name FROM plans p JOIN software s ON s.id = p.software_id "
            "WHERE p.software_id = ? AND p.version = ? AND p.platform = ?",
            (software_id, version, platform),
        ).fetchone()
    return _row_to_plan(row) if row else None


def get_plan(plan_id: int) -> dict | None:
    with db() as conn:
        row = conn.execute(
            "SELECT p.*, s.name AS software_name FROM plans p JOIN software s ON s.id = p.software_id WHERE p.id = ?",
            (plan_id,),
        ).fetchone()
    return _row_to_plan(row) if row else None


def save_plan(software_id: int, version: str, platform: str, markdown: str,
              script: str, script_type: str, install_method: str,
              model: str = "", generated_by: str = "fallback", official_url: str = "") -> dict:
    with db() as conn:
        conn.execute(
            """
            INSERT INTO plans (software_id, version, platform, markdown, script, script_type,
                               install_method, official_url, model, generated_by, created_at, updated_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(software_id, version, platform) DO UPDATE SET
                markdown = excluded.markdown,
                script = excluded.script,
                script_type = excluded.script_type,
                install_method = excluded.install_method,
                official_url = excluded.official_url,
                model = excluded.model,
                generated_by = excluded.generated_by,
                updated_at = excluded.updated_at
            """,
            (software_id, version, platform, markdown, script, script_type,
             install_method, official_url, model, generated_by, now_iso(), now_iso()),
        )
    plan = get_plan_by_key(software_id, version, platform)
    assert plan is not None
    return plan


def update_plan_markdown(plan_id: int, markdown: str) -> dict | None:
    with db() as conn:
        conn.execute("UPDATE plans SET markdown = ?, updated_at = ? WHERE id = ?", (markdown, now_iso(), plan_id))
    return get_plan(plan_id)


def delete_plan(plan_id: int) -> bool:
    with db() as conn:
        cur = conn.execute("DELETE FROM plans WHERE id = ?", (plan_id,))
    return cur.rowcount > 0


def list_plans(limit: int = 200) -> list[dict]:
    with db() as conn:
        rows = conn.execute(
            "SELECT p.*, s.name AS software_name FROM plans p JOIN software s ON s.id = p.software_id "
            "ORDER BY p.updated_at DESC LIMIT ?",
            (limit,),
        ).fetchall()
    return [_row_to_plan(r) for r in rows]


# ----------------------------- feedback -----------------------------

def add_feedback(plan_id: int, rating: str, comment: str = "") -> dict:
    with db() as conn:
        plan = conn.execute("SELECT software_id FROM plans WHERE id = ?", (plan_id,)).fetchone()
        software_id = plan["software_id"] if plan else None
        cur = conn.execute(
            "INSERT INTO feedback (plan_id, software_id, rating, comment) VALUES (?, ?, ?, ?)",
            (plan_id, software_id, rating, comment),
        )
        feedback_id = cur.lastrowid
        row = conn.execute("SELECT * FROM feedback WHERE id = ?", (feedback_id,)).fetchone()
    return dict(row)


def list_feedback(limit: int = 200) -> list[dict]:
    with db() as conn:
        rows = conn.execute(
            """SELECT f.*, s.name AS software_name, p.version AS plan_version, p.platform AS plan_platform
               FROM feedback f
               LEFT JOIN software s ON s.id = f.software_id
               LEFT JOIN plans p ON p.id = f.plan_id
               ORDER BY f.created_at DESC LIMIT ?""",
            (limit,),
        ).fetchall()
    return [dict(r) for r in rows]


def set_feedback_resolved(feedback_id: int, resolved: bool) -> bool:
    with db() as conn:
        cur = conn.execute("UPDATE feedback SET resolved = ? WHERE id = ?", (1 if resolved else 0, feedback_id))
    return cur.rowcount > 0


# ----------------------------- events & stats -----------------------------

def add_event(software_id: int | None, version: str, platform: str, kind: str) -> None:
    with db() as conn:
        conn.execute(
            "INSERT INTO events (software_id, version, platform, kind) VALUES (?, ?, ?, ?)",
            (software_id, version, platform, kind),
        )


def get_stats() -> dict:
    with db() as conn:
        totals = conn.execute(
            """SELECT
                 (SELECT COUNT(*) FROM software) AS software_count,
                 (SELECT COUNT(*) FROM plans) AS plan_count,
                 (SELECT COUNT(*) FROM feedback) AS feedback_count,
                 (SELECT COUNT(*) FROM feedback WHERE resolved = 0) AS pending_feedback,
                 (SELECT COUNT(*) FROM events WHERE kind = 'generate') AS generate_count,
                 (SELECT COUNT(*) FROM events WHERE kind = 'resolve') AS resolve_count
            """
        ).fetchone()
        by_software = conn.execute(
            """SELECT s.id, s.name, s.slug,
                      SUM(CASE WHEN e.kind = 'generate' THEN 1 ELSE 0 END) AS generate_count,
                      SUM(CASE WHEN e.kind = 'resolve' THEN 1 ELSE 0 END) AS resolve_count
               FROM software s LEFT JOIN events e ON e.software_id = s.id
               GROUP BY s.id ORDER BY generate_count DESC, s.name"""
        ).fetchall()
        by_platform = conn.execute(
            """SELECT platform, COUNT(*) AS count FROM events
               WHERE platform != '' GROUP BY platform ORDER BY count DESC"""
        ).fetchall()
        by_version = conn.execute(
            """SELECT s.name AS software_name, e.version, e.platform, COUNT(*) AS count
               FROM events e JOIN software s ON s.id = e.software_id
               WHERE e.kind = 'generate' AND e.version != ''
               GROUP BY e.software_id, e.version, e.platform
               ORDER BY count DESC LIMIT 50"""
        ).fetchall()
        ratings = conn.execute(
            """SELECT rating, COUNT(*) AS count FROM feedback GROUP BY rating"""
        ).fetchall()
        recent = conn.execute(
            """SELECT e.*, s.name AS software_name FROM events e
               LEFT JOIN software s ON s.id = e.software_id
               ORDER BY e.id DESC LIMIT 20"""
        ).fetchall()
    return {
        "totals": dict(totals),
        "by_software": [dict(r) for r in by_software],
        "by_platform": [dict(r) for r in by_platform],
        "by_version": [dict(r) for r in by_version],
        "ratings": [dict(r) for r in ratings],
        "recent_events": [dict(r) for r in recent],
    }


def plan_exists(software_id: int, version: str, platform: str) -> bool:
    return get_plan_by_key(software_id, version, platform) is not None
