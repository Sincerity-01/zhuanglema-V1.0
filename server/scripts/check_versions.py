"""快速检查单个软件的版本获取结果。用法：uv run python scripts/check_versions.py mysql nodejs python"""
import asyncio
import sys

import httpx

BASE = "http://127.0.0.1:8000"


async def main(names: list[str]) -> None:
    async with httpx.AsyncClient(base_url=BASE, timeout=90) as client:
        for name in names:
            r = await client.post("/api/software/resolve", json={"query": name, "refresh": True})
            if r.status_code != 200:
                print(f"{name}: HTTP {r.status_code} {r.text[:200]}")
                continue
            data = r.json()
            versions = [v["version"] for v in data["versions"]]
            print(f"{data['software']['name']}: source={data['source']} cached={data['cached']} -> {versions[:8]}")


if __name__ == "__main__":
    asyncio.run(main(sys.argv[1:] or ["mysql"]))
