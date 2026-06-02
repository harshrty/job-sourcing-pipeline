"""
Wellfound job discovery via Tavily search API.
Wellfound is behind Cloudflare, so we use Tavily to surface /jobs/ URLs.
Queries are built dynamically from user config.
"""
import asyncio
import os
import random
from typing import Optional, TYPE_CHECKING

if TYPE_CHECKING:
    from config import AppConfig

from tavily import TavilyClient


def _is_wellfound_job(url: str) -> bool:
    """Only /jobs/ID-slug URLs are individual job postings with company names."""
    return "wellfound.com" in url and "/jobs/" in url


def _build_queries(config: "AppConfig") -> list[str]:
    queries = []
    for city in config.cities:
        city_lower = city.lower()
        for tech in config.tech_stack:
            queries.append(f"{tech.lower()} jobs {city_lower} startup site:wellfound.com")
        queries.append(f"full stack developer jobs {city_lower} site:wellfound.com")
    # Remote/India-wide queries
    for tech in config.tech_stack[:4]:  # top 4 techs only to avoid too many queries
        queries.append(f"{tech.lower()} developer jobs india remote site:wellfound.com")
    return queries


async def scrape_wellfound(
    config: "AppConfig",
    max_results: int = 25,
    logs: Optional[list] = None,
) -> list[dict]:
    if logs is None:
        logs = []

    api_key = os.getenv("TAVILY_API_KEY", "")
    if not api_key:
        logs.append("[Wellfound] TAVILY_API_KEY not set — skipping")
        return []

    client = TavilyClient(api_key=api_key)
    seen: dict[str, dict] = {}
    queries = _build_queries(config)

    for query in queries:
        if len(seen) >= max_results:
            break
        logs.append(f"[Wellfound] Tavily: {query[:65]}…")
        try:
            results = await asyncio.to_thread(client.search, query, max_results=10, days=7)
            found = 0
            for r in results.get("results", []):
                url = r.get("url", "")
                if _is_wellfound_job(url) and url not in seen:
                    seen[url] = {
                        "url": url,
                        "title": r.get("title", ""),
                        "snippet": r.get("content", ""),
                    }
                    found += 1
                if len(seen) >= max_results:
                    break
            logs.append(f"[Wellfound] {found} jobs from that query, total: {len(seen)}")
        except Exception as exc:
            logs.append(f"[Wellfound] Tavily error: {exc}")

        await asyncio.sleep(random.uniform(0.5, 1.5))

    result = list(seen.values())[:max_results]
    logs.append(f"[Wellfound] Done — {len(result)} unique job URLs collected")
    return result
