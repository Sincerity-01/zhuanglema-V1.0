"""服务端冒烟测试：健康检查 → 解析软件 → 版本 → 生成方案 → 反馈 → 管理后台。

用法（服务端启动后）：
    uv run python scripts/smoke_test.py
"""
from __future__ import annotations

import json
import os
import sys

import httpx

BASE = "http://127.0.0.1:8000"


def show(title: str, data) -> None:
    print(f"\n=== {title} ===")
    print(json.dumps(data, ensure_ascii=False, indent=2)[:1600])


def main() -> int:
    with httpx.Client(base_url=BASE, timeout=120) as client:
        health = client.get("/api/health").json()
        show("health", health)

        resolved = client.post("/api/software/resolve", json={"query": "我想装 MySQL", "platform": "windows"}).json()
        software = resolved["software"]
        versions = resolved["versions"]
        print(f"\n识别软件：{software['name']}（{software['slug']}），版本来源：{resolved['source']}")
        print("版本：", ", ".join(v["version"] for v in versions[:6]))

        version = versions[0]["version"]
        gen = client.post("/api/plans/generate", json={
            "software_id": software["id"], "version": version, "platform": "windows",
        }).json()
        plan = gen["plan"]
        print(f"\n方案 {plan['id']}：{plan['software_name']} {plan['version']} / {plan['platform']}")
        print(f"生成方式：{plan['generated_by']}，脚本类型：{plan['script_type']}，长度：{len(plan['markdown'])}")
        print("Markdown 前 600 字：\n" + plan["markdown"][:600])
        assert "## " in plan["markdown"], "Markdown 结构缺失"
        if plan["install_method"] == "script":
            assert plan["script"], "脚本为空"
            assert "winget" in plan["script"].lower() or "brew" in plan["script"].lower() or "apt" in plan["script"].lower(), "脚本缺少包管理器"

        fb = client.post(f"/api/plans/{plan['id']}/feedback",
                         json={"rating": "valid", "comment": "冒烟测试：方案能用"}).json()
        show("feedback", fb)

        # 官方链接型方案
        resolved2 = client.post("/api/software/resolve", json={"query": "vscode", "platform": "windows"}).json()
        gen2 = client.post("/api/plans/generate", json={
            "software_id": resolved2["software"]["id"], "version": "latest", "platform": "windows",
        }).json()
        print(f"\nVS Code 方案方式：{gen2['plan']['install_method']}，官方链接：{gen2['plan']['official_url']}")
        assert gen2["plan"]["install_method"] == "official_link"

        # 管理后台
        token = client.post(
            "/api/admin/login", json={"password": os.getenv("ADMIN_PASSWORD", "changeme")}
        ).json()["token"]
        headers = {"Authorization": f"Bearer {token}"}
        plans = client.get("/api/admin/plans", headers=headers).json()["items"]
        stats = client.get("/api/admin/stats", headers=headers).json()
        feedbacks = client.get("/api/admin/feedback", headers=headers).json()["items"]
        show("admin stats totals", stats["totals"])
        print(f"管理后台：方案 {len(plans)} 条，反馈 {len(feedbacks)} 条")

        # 编辑 + 删除
        target = plans[0]
        updated = client.put(f"/api/admin/plans/{target['id']}", headers=headers,
                             json={"markdown": target["markdown"] + "\n\n<!-- smoke -->"}).json()
        assert "<!-- smoke -->" in updated["plan"]["markdown"]
        print("✅ 编辑方案成功")

        ok = client.post(f"/api/admin/plans/{target['id']}/regenerate", headers=headers).json()
        print(f"✅ 重新生成成功：{ok['plan']['generated_by']}")

        print("\n🎉 服务端冒烟测试全部通过")
        return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except Exception as exc:  # noqa: BLE001
        print(f"❌ 测试失败：{exc}")
        raise
