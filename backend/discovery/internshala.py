"""
Internshala job & internship discovery via Tavily search.
https://internshala.com — largest India internship + fresher job platform.
No extra API key needed — uses the existing TAVILY_API_KEY.
"""
import asyncio
import os
import random
from typing import Optional, TYPE_CHECKING

if TYPE_CHECKING:
    from config import AppConfig

from tavily import TavilyClient


def _is_internshala_listing(url: str) -> bool:
    """Individual job or internship listing pages."""
    if "internshala.com" not in url:
        return False
    return "/jobs/" in url or "/internships/" in url


def _build_queries(config: "AppConfig") -> list[str]:
    queries = []
    for tech in config.tech_stack[:4]:  # top 4 techs
        queries.append(f"{tech.lower()} developer jobs site:internshala.com")
        queries.append(f"{tech.lower()} internship site:internshala.com")
    queries.append("software developer fresher jobs site:internshala.com")
    return queries


async def scrape_internshala(
    config: "AppConfig",
    max_results: int = 15,
    logs: Optional[list] = None,
) -> list[dict]:
    if logs is None:
        logs = []

    api_key = os.getenv("TAVILY_API_KEY", "")
    if not api_key:
        logs.append("[Internshala] TAVILY_API_KEY not set — skipping")
        return []

    client = TavilyClient(api_key=api_key)
    seen: dict[str, dict] = {}
    queries = _build_queries(config)

    for query in queries:
        if len(seen) >= max_results:
            break
        logs.append(f"[Internshala] Tavily: {query[:65]}…")
        try:
            results = await asyncio.to_thread(client.search, query, max_results=10, days=7)
            found = 0
            for r in results.get("results", []):
                url = r.get("url", "")
                if _is_internshala_listing(url) and url not in seen:
                    seen[url] = {
                        "url": url,
                        "title": r.get("title", ""),
                        "snippet": r.get("content", ""),
                    }
                    found += 1
                if len(seen) >= max_results:
                    break
            logs.append(f"[Internshala] {found} listings from that query, total: {len(seen)}")
        except Exception as exc:
            logs.append(f"[Internshala] Tavily error: {exc}")

        await asyncio.sleep(random.uniform(0.5, 1.0))

    result = list(seen.values())[:max_results]
    logs.append(f"[Internshala] Done — {len(result)} unique listings collected")
    return result
