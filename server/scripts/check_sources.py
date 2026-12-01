"""检查各版本源网络连通性。"""
import asyncio
import json

import httpx

URLS = {
    "github": "https://api.github.com/repos/mysql/mysql-server/releases?per_page=3",
    "nodejs": "https://nodejs.org/dist/index.json",
    "pypi": "https://pypi.org/pypi/requests/json",
    "npm": "https://registry.npmjs.org/typescript",
    "maven": "https://search.maven.org/solrsearch/select?q=g:%22org.apache.maven%22+AND+a:%22maven-core%22&core=gav&rows=3&wt=json",
    "go": "https://go.dev/dl/?mode=json",
    "adoptium": "https://api.adoptium.net/v3/info/release_names?page_size=5&sort_order=DESC&project=jdk",
}


async def check(name: str, url: str) -> None:
    try:
        async with httpx.AsyncClient(timeout=12, follow_redirects=True,
                                     headers={"User-Agent": "ZhuangLeMa/1.0"}) as c:
            r = await c.get(url)
        print(f"{name}: HTTP {r.status_code}, {len(r.content)} bytes")
        if r.status_code != 200:
            print("   ", r.text[:160])
    except Exception as exc:
        print(f"{name}: ❌ {type(exc).__name__}: {exc}")


async def main() -> None:
    await asyncio.gather(*(check(k, v) for k, v in URLS.items()))


asyncio.run(main())
