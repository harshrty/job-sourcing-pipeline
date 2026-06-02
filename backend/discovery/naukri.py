"""
Naukri job discovery via Tavily search API.
Queries are built dynamically from user config (cities + tech stack + exp range).
"""
import asyncio
import os
import random
from typing import Optional, TYPE_CHECKING

if TYPE_CHECKING:
    from config import AppConfig

from tavily import TavilyClient


def _is_naukri_job(url: str) -> bool:
    """Individual job listings end with a long numeric ID (≥8 digits)."""
    if "naukri.com" not in url:
        return False
    tail = url.split("-")[-1].split("?")[0]
    return tail.isdigit() and len(tail) >= 8


def _exp_phrase(max_years: int) -> str:
    if max_years <= 1:
        return "fresher"
    return f"0 to {max_years}"


def _build_queries(config: "AppConfig") -> list[str]:
    queries = []
    exp = _exp_phrase(config.experience_max_years)
    for city in config.cities:
        city_lower = city.lower()
        for tech in config.tech_stack:
            # Unquoted — broader match; include exp phrase without quotes too
            queries.append(f"{tech.lower()} developer {exp} years {city_lower} site:naukri.com")
            queries.append(f"{tech.lower()} jobs fresher {city_lower} site:naukri.com")
        queries.append(f"software developer fresher {city_lower} site:naukri.com")
        queries.append(f"full stack developer {exp} years {city_lower} site:naukri.com")
    return queries


async def scrape_naukri(
    config: "AppConfig",
    max_results: int = 25,
    logs: Optional[list] = None,
) -> list[dict]:
    if logs is None:
        logs = []

    api_key = os.getenv("TAVILY_API_KEY", "")
    if not api_key:
        logs.append("[Naukri] TAVILY_API_KEY not set — skipping")
        return []

    client = TavilyClient(api_key=api_key)
    seen: dict[str, dict] = {}
    queries = _build_queries(config)

    for query in queries:
        if len(seen) >= max_results:
            break
        logs.append(f"[Naukri] Tavily: {query[:70]}…")
        try:
            results = await asyncio.to_thread(client.search, query, max_results=10, days=7)
            found = 0
            for r in results.get("results", []):
                url = r.get("url", "")
                if _is_naukri_job(url) and url not in seen:
                    seen[url] = {
                        "url": url,
                        "title": r.get("title", ""),
                        "snippet": r.get("content", ""),
                    }
                    found += 1
                if len(seen) >= max_results:
                    break
            logs.append(f"[Naukri] {found} jobs from that query, total: {len(seen)}")
        except Exception as exc:
            logs.append(f"[Naukri] Tavily error: {exc}")

        await asyncio.sleep(random.uniform(0.5, 1.5))

    result = list(seen.values())[:max_results]
    logs.append(f"[Naukri] Done — {len(result)} unique job URLs collected")
    return result
