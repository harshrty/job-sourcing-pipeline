"""
Indeed India job discovery via Tavily search.
https://indeed.co.in — large job board with strong India fresher coverage.
No extra API key needed — uses the existing TAVILY_API_KEY.
"""
import asyncio
import os
import random
from typing import Optional, TYPE_CHECKING

if TYPE_CHECKING:
    from config import AppConfig

from tavily import TavilyClient


def _is_indeed_job(url: str) -> bool:
    """Individual job listing pages on indeed.co.in."""
    return "indeed.co.in" in url and "/viewjob" in url


def _build_queries(config: "AppConfig") -> list[str]:
    queries = []
    for city in config.cities:
        city_lower = city.lower()
        for tech in config.tech_stack[:4]:  # top 4 techs to limit Tavily calls
            queries.append(f"{tech.lower()} jobs {city_lower} fresher site:indeed.co.in")
        queries.append(f"software developer fresher {city_lower} site:indeed.co.in")
    return queries


async def scrape_indeed(
    config: "AppConfig",
    max_results: int = 20,
    logs: Optional[list] = None,
) -> list[dict]:
    if logs is None:
        logs = []

    api_key = os.getenv("TAVILY_API_KEY", "")
    if not api_key:
        logs.append("[Indeed] TAVILY_API_KEY not set — skipping")
        return []

    client = TavilyClient(api_key=api_key)
    seen: dict[str, dict] = {}
    queries = _build_queries(config)

    for query in queries:
        if len(seen) >= max_results:
            break
        logs.append(f"[Indeed] Tavily: {query[:65]}…")
        try:
            results = await asyncio.to_thread(client.search, query, max_results=10, days=7)
            found = 0
            for r in results.get("results", []):
                url = r.get("url", "")
                if _is_indeed_job(url) and url not in seen:
                    seen[url] = {
                        "url": url,
                        "title": r.get("title", ""),
                        "snippet": r.get("content", ""),
                    }
                    found += 1
                if len(seen) >= max_results:
                    break
            logs.append(f"[Indeed] {found} jobs from that query, total: {len(seen)}")
        except Exception as exc:
            logs.append(f"[Indeed] Tavily error: {exc}")

        await asyncio.sleep(random.uniform(0.5, 1.0))

    result = list(seen.values())[:max_results]
    logs.append(f"[Indeed] Done — {len(result)} unique Indeed India jobs collected")
    return result
