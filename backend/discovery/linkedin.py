"""
LinkedIn public job search scraper — no login required.
Uses the public /jobs/search/ endpoint with city + keyword filters.
"""
import asyncio
import random
import re
from typing import Optional, TYPE_CHECKING

if TYPE_CHECKING:
    from config import AppConfig

from url_utils import normalize_url
from .base import (
    human_scroll,
    is_blocked,
    launch_browser,
    new_stealth_context,
    new_stealth_page,
    save_cookies,
)

# f_TPR=r604800 → last 7 days | sortBy=DD → newest first
_BASE_URL = (
    "https://www.linkedin.com/jobs/search/"
    "?keywords={kw}&location={loc}&f_TPR=r604800&sortBy=DD"
)

CITY_TO_LINKEDIN_LOCATION: dict[str, str] = {
    "Bangalore":  "Bengaluru%2C+Karnataka%2C+India",
    "Delhi":      "Delhi%2C+India",
    "Gurugram":   "Gurugram%2C+Haryana%2C+India",
    "Pune":       "Pune%2C+Maharashtra%2C+India",
    "Hyderabad":  "Hyderabad%2C+Telangana%2C+India",
    "Chennai":    "Chennai%2C+Tamil+Nadu%2C+India",
}

_JOB_URL_RE = re.compile(r"https://(?:www\.|in\.)?linkedin\.com/jobs/view/\d+")


def _normalise(url: str) -> str:
    m = _JOB_URL_RE.search(url)
    base = m.group(0) if m else url.split("?")[0]
    return normalize_url(base)


async def scrape_linkedin(
    config: "AppConfig",
    max_results: int = 25,
    logs: Optional[list] = None,
) -> list[dict]:
    if logs is None:
        logs = []

    # Build search URL list: each selected city × top tech keywords.
    # Cap to 3 techs × all cities + 3 remote to avoid a 10+ minute Playwright run.
    top_techs = config.tech_stack[:3]
    search_urls: list[tuple[str, str]] = []  # (kw, url)
    for city in config.cities:
        loc = CITY_TO_LINKEDIN_LOCATION.get(city, city.replace(" ", "+"))
        for tech in top_techs:
            kw = tech.replace(" ", "%20")
            search_urls.append((tech, _BASE_URL.format(kw=kw, loc=loc)))
    # Remote India — top 2 techs only
    for tech in top_techs[:2]:
        kw = tech.replace(" ", "%20")
        remote_url = (
            f"https://www.linkedin.com/jobs/search/"
            f"?keywords={kw}&location=India&f_JT=R&f_TPR=r604800&sortBy=DD"
        )
        search_urls.append((tech, remote_url))

    urls: dict[str, dict] = {}
    pw, browser = await launch_browser()

    try:
        ctx = await new_stealth_context(browser, "linkedin")
        page = await new_stealth_page(ctx)

        for kw, search_url in search_urls:
            if len(urls) >= max_results:
                break
            logs.append(f"[LinkedIn] Searching: {kw!r}")

            try:
                await page.goto(search_url, wait_until="domcontentloaded", timeout=30_000)
                await asyncio.sleep(random.uniform(2, 4))

                html = await page.content()
                if is_blocked(html):
                    logs.append("[LinkedIn] Blocked by bot-detection — skipping")
                    break

                await human_scroll(page)
                await asyncio.sleep(random.uniform(1, 2))

                cards: list[dict] = await page.evaluate(
                    """() => {
                        const cards = document.querySelectorAll('.base-card');
                        return Array.from(cards).map(card => {
                            const a = card.querySelector('a[href*="/jobs/view/"]');
                            const titleEl = card.querySelector('.base-search-card__title, h3');
                            const companyEl = card.querySelector('.base-search-card__subtitle, h4');
                            const locationEl = card.querySelector('.job-search-card__location');
                            return {
                                href: a ? a.href : '',
                                title: titleEl ? titleEl.textContent.trim() : '',
                                company: companyEl ? companyEl.textContent.trim() : '',
                                location: locationEl ? locationEl.textContent.trim() : '',
                            };
                        }).filter(c => c.href.includes('/jobs/view/'));
                    }"""
                )

                for card in cards:
                    clean = _normalise(card.get("href", ""))
                    if clean and "/jobs/view/" in clean and clean not in urls:
                        job_title = card.get("title", "")
                        company = card.get("company", "")
                        # Don't set snippet — let node_scrape use Playwright on the
                        # actual job page so the gatekeeper sees real requirements.
                        urls[clean] = {
                            "url": clean,
                            "title": f"{job_title} at {company} - LinkedIn" if company else job_title,
                            "snippet": "",
                        }
                        if len(urls) >= max_results:
                            break

                logs.append(f"[LinkedIn] {len(cards)} cards for {kw!r}, total: {len(urls)}")

            except Exception as exc:
                logs.append(f"[LinkedIn] Error on {kw!r}: {exc}")

            await asyncio.sleep(random.uniform(4, 8))

        await save_cookies(ctx, "linkedin")
        await browser.close()
        await pw.stop()

    except Exception as exc:
        logs.append(f"[LinkedIn] Fatal error: {exc}")
        try:
            await browser.close()
            await pw.stop()
        except Exception:
            pass

    result = list(urls.values())[:max_results]
    logs.append(f"[LinkedIn] Done — {len(result)} unique job URLs collected")
    return result
