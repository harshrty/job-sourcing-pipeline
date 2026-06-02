"""
Adzuna India job discovery — free REST API (requires free account).
Sign up at https://developer.adzuna.com/ to get ADZUNA_APP_ID and ADZUNA_APP_KEY.

Skips gracefully if keys are not set.
"""
import asyncio
import os
from typing import Optional, TYPE_CHECKING

if TYPE_CHECKING:
    from config import AppConfig

import httpx

_BASE_URL = "https://api.adzuna.com/v1/api/jobs/in/search/{page}"

# Map city names to Adzuna's "where" parameter
_CITY_MAP: dict[str, str] = {
    "Bangalore": "Bangalore",
    "Delhi": "Delhi",
    "Gurugram": "Gurgaon",
    "Pune": "Pune",
    "Hyderabad": "Hyderabad",
    "Chennai": "Chennai",
}


async def scrape_adzuna(
    config: "AppConfig",
    max_results: int = 20,
    logs: Optional[list] = None,
) -> list[dict]:
    if logs is None:
        logs = []

    app_id = os.getenv("ADZUNA_APP_ID", "")
    app_key = os.getenv("ADZUNA_APP_KEY", "")
    if not app_id or not app_key:
        logs.append("[Adzuna] ADZUNA_APP_ID / ADZUNA_APP_KEY not set — skipping")
        return []

    seen: dict[str, dict] = {}

    async with httpx.AsyncClient(timeout=20) as client:
        for city in config.cities:
            if len(seen) >= max_results:
                break
            where = _CITY_MAP.get(city, city)

            for tech in config.tech_stack[:4]:  # top 4 to limit API calls
                if len(seen) >= max_results:
                    break
                logs.append(f"[Adzuna] Searching: {tech} in {city}")
                try:
                    found = 0
                    for page_num in range(1, 4):  # fetch up to 3 pages
                        if len(seen) >= max_results:
                            break
                        r = await client.get(
                            _BASE_URL.format(page=page_num),
                            params={
                                "app_id": app_id,
                                "app_key": app_key,
                                "what": tech,
                                "where": where,
                                "max_days_old": 7,
                                "results_per_page": 10,
                                "content-type": "application/json",
                            },
                        )
                        if r.status_code != 200:
                            logs.append(f"[Adzuna] HTTP {r.status_code}")
                            break

                        data = r.json()
                        page_results = data.get("results", [])
                        if not page_results:
                            break  # no more pages

                        for job in page_results:
                            url = job.get("redirect_url", "")
                            if not url or url in seen:
                                continue
                            title = job.get("title", "")
                            company = job.get("company", {}).get("display_name", "")
                            description = job.get("description", "")[:300]
                            seen[url] = {
                                "url": url,
                                "title": f"{title} at {company} - Adzuna" if company else title,
                                "snippet": description,
                            }
                            found += 1
                            if len(seen) >= max_results:
                                break

                        await asyncio.sleep(0.3)

                    logs.append(f"[Adzuna] {found} jobs for {tech}/{city}, total: {len(seen)}")

                except Exception as exc:
                    logs.append(f"[Adzuna] Error for {tech}/{city}: {exc}")

                await asyncio.sleep(0.5)

    result = list(seen.values())[:max_results]
    logs.append(f"[Adzuna] Done — {len(result)} unique jobs collected")
    return result
