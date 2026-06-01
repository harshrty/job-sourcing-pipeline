"""
Shared stealth browser factory for all discovery scrapers.
Randomises fingerprint, applies playwright-stealth, and manages per-platform cookies.
"""
import asyncio
import json
import random
from pathlib import Path
from typing import Optional

from playwright.async_api import (
    Browser,
    BrowserContext,
    Page,
    async_playwright,
)
from playwright_stealth import Stealth

COOKIES_DIR = Path(__file__).parent.parent / "cookies"
COOKIES_DIR.mkdir(exist_ok=True)

_VIEWPORTS = [
    {"width": 1366, "height": 768},
    {"width": 1440, "height": 900},
    {"width": 1920, "height": 1080},
    {"width": 1280, "height": 800},
]

_USER_AGENTS = [
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/123.0.6312.86 Safari/537.36",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 14_4_1) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/123.0.0.0 Safari/537.36",
    "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/122.0.0.0 Safari/537.36",
]

_ANTI_BOT_MARKERS = (
    "cloudflare",
    "just a moment",
    "403 forbidden",
    "are you a robot",
    "verify you are human",
    "security check",
    "solve this captcha",
    "complete the captcha",
    "enable javascript and cookies",
)


def is_blocked(html: str) -> bool:
    lower = html.lower()
    return any(m in lower for m in _ANTI_BOT_MARKERS)


async def new_stealth_context(browser: Browser, platform: str) -> BrowserContext:
    """Create a browser context with randomised fingerprint and saved cookies."""
    viewport = random.choice(_VIEWPORTS)
    ua = random.choice(_USER_AGENTS)

    ctx = await browser.new_context(
        user_agent=ua,
        viewport=viewport,
        locale="en-US",
        timezone_id="Asia/Kolkata",
        java_script_enabled=True,
        bypass_csp=False,
        extra_http_headers={
            "Accept-Language": "en-US,en;q=0.9",
            "Accept-Encoding": "gzip, deflate, br",
            "DNT": "1",
        },
    )

    cookie_file = COOKIES_DIR / f"{platform}.json"
    if cookie_file.exists():
        try:
            cookies = json.loads(cookie_file.read_text())
            await ctx.add_cookies(cookies)
        except Exception:
            pass

    return ctx


async def new_stealth_page(ctx: BrowserContext) -> Page:
    """Create a page with stealth applied."""
    page = await ctx.new_page()
    await Stealth().apply_stealth_async(page)
    return page


async def save_cookies(ctx: BrowserContext, platform: str) -> None:
    try:
        cookies = await ctx.cookies()
        cookie_file = COOKIES_DIR / f"{platform}.json"
        cookie_file.write_text(json.dumps(cookies))
    except Exception:
        pass


async def human_scroll(page: Page) -> None:
    """Scroll down the page in human-like increments to trigger lazy loading."""
    steps = random.randint(3, 6)
    for _ in range(steps):
        await page.evaluate("window.scrollBy(0, window.innerHeight * 0.6)")
        await asyncio.sleep(random.uniform(0.4, 1.2))


async def launch_browser():
    """Return an (AsyncPlaywright, Browser) pair. Caller must close both."""
    pw = await async_playwright().start()
    browser = await pw.chromium.launch(
        headless=True,
        args=[
            "--no-sandbox",
            "--disable-setuid-sandbox",
            "--disable-gpu",
            "--disable-dev-shm-usage",
            "--disable-blink-features=AutomationControlled",
        ],
    )
    return pw, browser


def random_delay(lo: float = 2.0, hi: float = 5.0) -> "asyncio.coroutine":
    return asyncio.sleep(random.uniform(lo, hi))
