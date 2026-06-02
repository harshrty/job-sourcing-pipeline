"""
Y Combinator "Work at a Startup" job discovery via Tavily search.
https://www.workatastartup.com

No extra API key needed — uses the existing TAVILY_API_KEY.
"""
import asyncio
import os
import random
from typing import Optional, TYPE_CHECKING

if TYPE_CHECKING:
    from config import AppConfig

from tavily import TavilyClient


def _is_yc_job(url: str) -> bool:
    """Filter for actual job listing pages (not company profile pages)."""
    if "workatastartup.com" not in url:
        return False
    return "/jobs/" in url


def _build_queries(config: "AppConfig") -> list[str]:
    queries = []
    for tech in config.tech_stack:
        queries.append(f"{tech.lower()} engineer jobs india site:workatastartup.com")
        queries.append(f"{tech.lower()} developer remote india site:workatastartup.com")
    return queries


async def scrape_ycombinator(
    config: "AppConfig",
    max_results: int = 15,
    logs: Optional[list] = None,
) -> list[dict]:
    if logs is None:
        logs = []

    api_key = os.getenv("TAVILY_API_KEY", "")
    if not api_key:
        logs.append("[YC] TAVILY_API_KEY not set — skipping")
        return []

    client = TavilyClient(api_key=api_key)
    seen: dict[str, dict] = {}
    queries = _build_queries(config)

    for query in queries:
        if len(seen) >= max_results:
            break
        logs.append(f"[YC] Tavily: {query[:65]}…")
        try:
            results = await asyncio.to_thread(client.search, query, max_results=10, days=7)
            found = 0
            for r in results.get("results", []):
                url = r.get("url", "")
                if _is_yc_job(url) and url not in seen:
                    seen[url] = {
                        "url": url,
                        "title": r.get("title", ""),
                        "snippet": r.get("content", ""),
                    }
                    found += 1
                if len(seen) >= max_results:
                    break
            logs.append(f"[YC] {found} jobs from that query, total: {len(seen)}")
        except Exception as exc:
            logs.append(f"[YC] Tavily error: {exc}")

        await asyncio.sleep(random.uniform(0.5, 1.5))

    result = list(seen.values())[:max_results]
    logs.append(f"[YC] Done — {len(result)} unique YC startup jobs collected")
    return result
