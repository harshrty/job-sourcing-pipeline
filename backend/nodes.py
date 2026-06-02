import asyncio
import os
from datetime import datetime
from typing import Any, Callable

from dotenv import load_dotenv
from langchain_groq import ChatGroq
from langchain_google_genai import ChatGoogleGenerativeAI
from langchain_core.messages import HumanMessage, SystemMessage
from playwright.async_api import (
    Browser,
    Error as PlaywrightError,
    TimeoutError as PlaywrightTimeoutError,
    async_playwright,
)
from playwright_stealth import Stealth
from tavily import TavilyClient

from config import load_config
from cv_manager import get_cv_text
from db import get_db
from prompts import build_gatekeeper_prompt, build_strategist_prompt, build_outreach_prompt
from schemas import CVSelection, GatekeeperEval, ReconOutreach
from state import PipelineState

load_dotenv()

_ANTI_BOT_MARKERS = (
    "captcha",
    "cloudflare",
    "just a moment",
    "access denied",
    "403 forbidden",
    "are you a robot",
    "verify you are human",
)

# ---------------------------------------------------------------------------
# Key rotation pool
# ---------------------------------------------------------------------------

class KeyPool:
    """
    Holds one or more API keys for a single provider.

    Keys are loaded from environment variables named:
        {prefix}          ← bare key (e.g. GROQ_API_KEY)
        {prefix}_1 … _9  ← additional keys

    When a rate-limit / quota error is caught, call .rotate() to shift to
    the next key. The pool wraps around so all keys are tried before giving up.
    Uses asyncio.Lock so concurrent coroutines don't corrupt the rotation index.
    """

    _RATE_LIMIT_MARKERS = (
        "429",
        "rate limit",
        "rate_limit",
        "quota",
        "exhausted",
        "too many requests",
        "resource_exhausted",
        "tokens per",
        "requests per",
    )

    def __init__(self, env_prefix: str) -> None:
        self._prefix = env_prefix
        self._keys: list[str] = []
        for suffix in ("", "_1", "_2", "_3", "_4", "_5", "_6", "_7", "_8", "_9"):
            val = os.getenv(f"{env_prefix}{suffix}", "").strip()
            if val:
                self._keys.append(val)
        if not self._keys:
            raise EnvironmentError(
                f"No API keys found. Set {env_prefix} (or {env_prefix}_1, _2 …) in .env"
            )
        self._idx = 0
        self._lock = asyncio.Lock()

    @property
    def current(self) -> str:
        return self._keys[self._idx]

    async def rotate(self) -> str:
        async with self._lock:
            self._idx = (self._idx + 1) % len(self._keys)
            return self._keys[self._idx]

    def is_rate_limit(self, exc: Exception) -> bool:
        err = str(exc).lower()
        return any(m in err for m in self._RATE_LIMIT_MARKERS)

    def __len__(self) -> int:
        return len(self._keys)

    def __repr__(self) -> str:
        return f"KeyPool(prefix={self._prefix!r}, keys={len(self._keys)})"


# Lazy singletons — initialised on first node call so import never fails
# if keys are missing (error surfaces inside the node with a clean log line).
_groq_pool: KeyPool | None = None
_google_pool: KeyPool | None = None


def _groq() -> KeyPool:
    global _groq_pool
    if _groq_pool is None:
        _groq_pool = KeyPool("GROQ_API_KEY")
    return _groq_pool


def _google() -> KeyPool:
    global _google_pool
    if _google_pool is None:
        _google_pool = KeyPool("GOOGLE_API_KEY")
    return _google_pool


# ---------------------------------------------------------------------------
# Persistent Playwright browser singleton
# ---------------------------------------------------------------------------

_pw_instance = None
_pw_browser: Browser | None = None
_pw_lock = asyncio.Lock()


async def _get_browser() -> Browser:
    """Return the shared Playwright browser, launching it if needed or reconnecting if closed."""
    global _pw_instance, _pw_browser
    async with _pw_lock:
        if _pw_browser and _pw_browser.is_connected():
            return _pw_browser
        if _pw_instance:
            try:
                await _pw_instance.stop()
            except Exception:
                pass
        _pw_instance = await async_playwright().start()
        _pw_browser = await _pw_instance.chromium.launch(
            headless=True,
            args=[
                "--no-sandbox",
                "--disable-setuid-sandbox",
                "--disable-gpu",
                "--disable-dev-shm-usage",
                "--disable-blink-features=AutomationControlled",
            ],
        )
        return _pw_browser


async def close_browser() -> None:
    """Graceful shutdown — called from FastAPI lifespan."""
    global _pw_instance, _pw_browser
    if _pw_browser:
        try:
            await _pw_browser.close()
        except Exception:
            pass
        _pw_browser = None
    if _pw_instance:
        try:
            await _pw_instance.stop()
        except Exception:
            pass
        _pw_instance = None


# ---------------------------------------------------------------------------
# Rotation-aware LLM caller
# ---------------------------------------------------------------------------

def _parse_retry_after(err_str: str) -> float | None:
    """Extract suggested wait time in seconds from a rate-limit error message."""
    import re as _re
    # Groq returns "Please try again in 3.55s"
    m = _re.search(r"try again in ([\d.]+)s", err_str)
    if m:
        return float(m.group(1)) + 0.5  # small buffer
    return None


async def _call_with_rotation(
    pool: KeyPool,
    schema: type,
    make_llm: Callable[[str], Any],
    messages: list,
    logs: list[str],
    label: str,
) -> tuple[Any, list[str]]:
    """
    Tries each key in the pool with exponential backoff on rate limits.
    Each key gets up to 3 attempts with backoff before rotating.
    If every key is exhausted, raises the last rate-limit exception.
    """
    last_exc: Exception | None = None
    max_attempts = len(pool) * 3  # 3 retries per key

    for attempt in range(max_attempts):
        key_idx = attempt // 3  # which key to use
        retry_within_key = attempt % 3  # 0, 1, 2 retries on same key

        # Rotate to the right key for this attempt
        if retry_within_key == 0 and attempt > 0:
            await pool.rotate()

        try:
            result = await make_llm(pool.current).with_structured_output(schema).ainvoke(messages)
            if attempt > 0:
                logs = _log(logs, f"{label}: succeeded (attempt {attempt + 1})")
            return result, logs
        except Exception as exc:
            if pool.is_rate_limit(exc):
                last_exc = exc
                # Extract retry-after from error, otherwise exponential backoff
                wait = _parse_retry_after(str(exc)) or (2 ** retry_within_key)
                wait = min(wait, 20)  # cap at 20 seconds
                logs = _log(
                    logs,
                    f"{label}: rate limit (attempt {attempt + 1}/{max_attempts}) — "
                    f"waiting {wait:.1f}s…",
                )
                await asyncio.sleep(wait)
            else:
                raise  # non-quota error — surface immediately

    raise RuntimeError(
        f"{label}: all {len(pool)} key(s) exhausted after {max_attempts} attempts. "
        f"Last error: {last_exc}"
    ) from last_exc


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _log(logs: list[str], message: str) -> list[str]:
    return [*logs, f"[{datetime.now().strftime('%H:%M:%S')}] {message}"]


# ---------------------------------------------------------------------------
# NODE 1 · Scraper
# ---------------------------------------------------------------------------

def _parse_tavily_title(raw_title: str, url: str = "") -> tuple[str, str]:
    """Extract (role, company) from a Tavily result title using site-specific rules."""
    if not raw_title:
        return "Unknown Role", "Unknown Company"
    if "naukri.com" in url:
        # Format: "Role - City - Company - X to Y years" or "Role - City - Company - Naukri.com"
        parts = [p.strip() for p in raw_title.split(" - ")]
        role = parts[0].split(",")[0].strip()
        company = parts[2] if len(parts) >= 3 else "Unknown Company"
        return role, company
    if " at " in raw_title:
        # Wellfound /jobs/: "Role at Company - Wellfound"
        parts = raw_title.split(" at ", 1)
        role = parts[0].strip()
        company_part = parts[1]
        company = company_part.split(" - ")[0].strip() if " - " in company_part else company_part.strip()
        return role, company
    return raw_title.split(" - ")[0].strip(), "Unknown Company"


def _parse_naukri_page_title(title: str) -> tuple[str, str]:
    """
    Naukri page titles follow: "Role, Location - City - Company - X to Y years"
    or shorter variants. Extract (role, company).
    """
    parts = [p.strip() for p in title.split(" - ")]
    if len(parts) >= 3:
        last = parts[-1].lower()
        company = parts[-2] if ("year" in last or "yr" in last or "fresher" in last) else parts[-1]
        role = parts[0].split(",")[0].strip()
        return role, company
    return title.split(",")[0].strip(), "Unknown Company"


async def _jina_scrape(url: str) -> tuple[str, str, str] | None:
    """Fetch via Jina Reader. Returns (title, company, description) or None on failure."""
    try:
        import httpx
        async with httpx.AsyncClient(timeout=30, follow_redirects=True) as client:
            r = await client.get(
                f"https://r.jina.ai/{url}",
                headers={"Accept": "text/plain", "X-Return-Format": "text"},
            )
        if r.status_code != 200 or len(r.text) < 300:
            return None
        text = r.text
        # Jina always starts with "Title: ..." for successfully fetched pages.
        # If that header is missing, the page was redirected — bail out.
        if "Title:" not in text[:300]:
            return None
        raw_title = "Unknown Role"
        for line in text.splitlines()[:5]:
            if line.startswith("Title:"):
                raw_title = line.removeprefix("Title:").strip()
                break
        if "Markdown Content:" in text:
            description = text.split("Markdown Content:", 1)[1].strip()
        else:
            description = text

        if "naukri.com" in url:
            title, company = _parse_naukri_page_title(raw_title)
        else:
            title, company = raw_title, "Unknown Company"

        return title, company, description[:5000]
    except Exception:
        return None


async def node_scrape(state: PipelineState) -> dict[str, Any]:
    url = state["job_url"]
    logs = _log(list(state.get("logs", [])), f"Scraping: {url}")

    # ── Fast path: use Tavily snippet captured during discovery ──────────────
    if state.get("pre_fetched_content"):
        raw_title = state.get("pre_fetched_title", "")
        title, company = _parse_tavily_title(raw_title, url)
        description = state["pre_fetched_content"]
        logs = _log(logs, f"Pre-fetched: '{title}' @ '{company}' ({len(description)} chars)")
        return {
            **state,
            "raw_html": "",
            "extracted_job": {"title": title, "company": company, "description": description},
            "logs": logs,
        }

    # ── Primary: Playwright (reuses persistent browser singleton) ─────────────
    playwright_error: str | None = None
    ctx = None
    try:
        browser = await _get_browser()
        ctx = await browser.new_context(
            user_agent=(
                "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                "AppleWebKit/537.36 (KHTML, like Gecko) "
                "Chrome/124.0.0.0 Safari/537.36"
            ),
            viewport={"width": 1280, "height": 800},
            locale="en-US",
            timezone_id="Asia/Kolkata",
        )
        page = await ctx.new_page()
        await Stealth().apply_stealth_async(page)

        try:
            await page.goto(url, wait_until="domcontentloaded", timeout=30_000)
        except PlaywrightTimeoutError:
            logs = _log(logs, "Timeout on domcontentloaded — continuing with partial load")

        page_content = (await page.content()).lower()
        if any(marker in page_content for marker in _ANTI_BOT_MARKERS):
            raise RuntimeError("Anti-bot / CAPTCHA wall detected.")

        # Single evaluate call for all three fields — saves 2 async round-trips
        scraped = await page.evaluate("""() => {
            const first = (sels, maxLen) => {
                for (const s of sels) {
                    const el = document.querySelector(s);
                    const txt = (el?.textContent || el?.innerText || '').trim();
                    if (txt && (!maxLen || txt.length < maxLen)) return txt;
                }
                return null;
            };
            const titleSels = ['h1.job-title','[data-testid="job-title"]','.jobTitle','.job-title','h1','h2'];
            const companySels = ['[data-testid="company-name"]','.company-name','.employer-name','.org-name','h2','h3'];
            const descSels = ['#job-description','.job-description','.jobDescription',
                              '[data-testid="job-description"]','article','main section','main'];
            return {
                title:   first(titleSels)       || document.title.split('|')[0].trim() || 'Unknown Role',
                company: first(companySels, 120) || 'Unknown Company',
                description: (first(descSels) || document.body.innerText || '').slice(0, 5000),
            };
        }""")

        raw_html = await page.content()
        await ctx.close()
        ctx = None

        title = scraped["title"]
        company = scraped["company"]
        description = scraped["description"]

        logs = _log(logs, f"Scraped: '{title}' @ '{company}'")
        return {
            **state,
            "raw_html": raw_html,
            "extracted_job": {"title": title, "company": company, "description": description},
            "logs": logs,
        }

    except PlaywrightTimeoutError as exc:
        playwright_error = f"SCRAPE TIMEOUT: {exc}"
    except PlaywrightError as exc:
        playwright_error = f"PLAYWRIGHT ERROR: {exc}"
    except RuntimeError as exc:
        playwright_error = f"ANTI-BOT BLOCKED: {exc}"
    except Exception as exc:
        playwright_error = f"SCRAPE FAILED ({type(exc).__name__}): {exc}"
    finally:
        if ctx:
            try:
                await ctx.close()
            except Exception:
                pass

    logs = _log(logs, f"{playwright_error} — trying Jina fallback")

    # ── Fallback: Jina Reader ─────────────────────────────────────────────────
    jina_result = await _jina_scrape(url)
    if jina_result:
        title, company, description = jina_result
        logs = _log(logs, f"Jina fallback OK: '{title}' ({len(description)} chars)")
        return {
            **state,
            "raw_html": "",
            "extracted_job": {"title": title, "company": company, "description": description},
            "logs": logs,
        }

    # Both Playwright and Jina failed. For LinkedIn jobs we still have
    # the discovery-time title ("Role at Company - LinkedIn") — use it
    # as a minimal description so the gatekeeper can at least score role_relevance.
    pre_title = state.get("pre_fetched_title", "")
    if pre_title and pre_title != "Unknown Role":
        title, company = _parse_tavily_title(pre_title, url)
        description = (
            f"Job title: {title}\nCompany: {company}\n"
            f"Source: {url}\n"
            f"(Full description could not be fetched — scoring from title only.)"
        )
        logs = _log(logs, f"Using title-only fallback: '{title}' @ '{company}'")
        return {
            **state,
            "raw_html": "",
            "extracted_job": {"title": title, "company": company, "description": description},
            "logs": logs,
        }

    logs = _log(logs, "All scraping strategies failed — dropping job")
    return {
        **state,
        "raw_html": "",
        "extracted_job": {"title": "ERROR", "company": "ERROR", "description": ""},
        "is_match": False,
        "rejection_reason": "Scraping failed — see logs for details.",
        "logs": logs,
    }


# ---------------------------------------------------------------------------
# NODE 2 · Gatekeeper  —  Groq / llama-3.1-8b-instant
# ---------------------------------------------------------------------------

def _compute_matched_techs(
    required_skills: list[str],
    configured_stack: list[str],
    cv_text: str,
) -> list[str]:
    """Skills from required_skills that appear in the user's configured stack or CV text."""
    pool = {t.lower() for t in configured_stack}
    cv_lower = cv_text.lower()
    return [s for s in required_skills if s.lower() in pool or s.lower() in cv_lower]


def _empty_match_state(state: dict, reason: str = "", logs: list = None) -> dict:
    """Return state with all gatekeeper fields zeroed out (for error/skip paths)."""
    return {
        **state,
        "is_match": False,
        "rejection_reason": reason,
        "match_score": 0,
        "match_verdict": "reject",
        "matched_techs": [],
        "job_structured": {},
        "core_technologies": [],
        "logs": logs if logs is not None else state.get("logs", []),
    }


async def node_gatekeeper(state: PipelineState) -> dict[str, Any]:
    logs = list(state.get("logs", []))
    job = state.get("extracted_job", {})

    if job.get("title") == "ERROR" or not job.get("description"):
        logs = _log(logs, "Gatekeeper: skipped — scrape failure upstream")
        return _empty_match_state(state, "Scraping failed upstream", logs)

    cfg = load_config()

    # Pass primary active CV text so gatekeeper can compare skills against actual CV
    active_cvs = [c for c in cfg.cvs if c.is_active]
    primary_cv_id = active_cvs[0].id if active_cvs else "cv_0"
    cv_snippet = get_cv_text(primary_cv_id)

    gatekeeper_prompt = build_gatekeeper_prompt(
        cfg.tech_stack, cfg.experience_label, cv_snippet
    )
    logs = _log(
        logs,
        f"Gatekeeper [Groq llama-3.1-8b-instant, {len(_groq())} key(s)]: "
        f"scoring (cv={'yes' if cv_snippet.strip() else 'none'})…",
    )

    job_text = (
        f"Title: {job.get('title', '')}\n"
        f"Company: {job.get('company', '')}\n"
        f"Description:\n{job.get('description', '')[:5000]}"
    )

    try:
        result, logs = await _call_with_rotation(
            pool=_groq(),
            schema=GatekeeperEval,
            make_llm=lambda key: ChatGroq(api_key=key, model="llama-3.1-8b-instant", temperature=0),
            messages=[
                SystemMessage(content=gatekeeper_prompt),
                HumanMessage(content=job_text),
            ],
            logs=logs,
            label="Gatekeeper",
        )
    except Exception as exc:
        # Groq 'tool_use_failed' recovery — extract answer from failed_generation field
        import re as _re, json as _json
        err_str = str(exc)
        if "tool_use_failed" in err_str and "failed_generation" in err_str:
            m = _re.search(r"'failed_generation':\s*'(.*?)'(?:,|\})", err_str, _re.DOTALL)
            if m:
                raw = m.group(1).replace("\\'", "'").replace('\\"', '"')
                raw = _re.sub(r"^<function=\w+>\s*", "", raw.strip())
                try:
                    data = _json.loads(raw)
                    is_match = bool(data.get("is_match"))
                    score = int(data.get("match_score", 5 if is_match else 2))
                    verdict = data.get("match_verdict", "good" if is_match else "reject")
                    recovered_skills = data.get("tech_stack", [])
                    matched = _compute_matched_techs(recovered_skills, cfg.tech_stack, cv_snippet)
                    logs = _log(
                        logs,
                        f"Gatekeeper {verdict.upper()} (recovered, score={score}): "
                        f"{data.get('reason', '')}",
                    )
                    return {
                        **state,
                        "is_match": is_match,
                        "rejection_reason": "" if is_match else data.get("reason", ""),
                        "core_technologies": recovered_skills,
                        "match_score": score,
                        "match_verdict": verdict,
                        "matched_techs": matched,
                        "job_structured": data.get("job_structured", {}),
                        "logs": logs,
                    }
                except Exception:
                    pass
        logs = _log(logs, f"Gatekeeper FAILED: {exc}")
        return _empty_match_state(state, str(exc), logs)

    # ── Happy path ────────────────────────────────────────────────────────────
    score = result.match_score
    verdict = result.match_verdict
    required_skills = result.tech_stack
    matched = _compute_matched_techs(required_skills, cfg.tech_stack, cv_snippet)

    logs = _log(
        logs,
        f"Gatekeeper {verdict.upper()} (score={score} | "
        f"exp={result.experience_fit} tech={result.tech_overlap} "
        f"rel={result.role_relevance}): {result.reason}",
    )

    job_structured_dict = result.job_structured.model_dump() if result.job_structured else {}

    return {
        **state,
        "is_match": result.is_match,
        "rejection_reason": "" if result.is_match else result.reason,
        "core_technologies": required_skills,
        "match_score": score,
        "match_verdict": verdict,
        "matched_techs": matched,
        "job_structured": job_structured_dict,
        "logs": logs,
    }


# ---------------------------------------------------------------------------
# NODE 3 · Strategist  —  Google Gemini 1.5 Flash
# ---------------------------------------------------------------------------

async def node_strategist(state: PipelineState) -> dict[str, Any]:
    cfg = load_config()
    active_cvs = [c for c in cfg.cvs if c.is_active]
    fallback_cv_id = active_cvs[0].id if active_cvs else "cv_0"

    logs = _log(
        list(state.get("logs", [])),
        f"Strategist [Gemini 1.5 Flash, {len(_google())} key(s)]: selecting CV profile…",
    )

    job = state.get("extracted_job", {})
    techs = state.get("core_technologies", [])

    job_context = (
        f"Title: {job.get('title', '')}\n"
        f"Identified Tech Stack: {', '.join(techs)}\n"
        f"Description:\n{job.get('description', '')[:2000]}"
    )

    try:
        result, logs = await _call_with_rotation(
            pool=_google(),
            schema=CVSelection,
            make_llm=lambda key: ChatGoogleGenerativeAI(
                google_api_key=key, model="gemini-1.5-flash", temperature=0
            ),
            messages=[
                SystemMessage(content=build_strategist_prompt(active_cvs)),
                HumanMessage(content=job_context),
            ],
            logs=logs,
            label="Strategist",
        )
    except Exception as exc:
        logs = _log(logs, f"Strategist FAILED: {exc}")
        cv_text = get_cv_text(fallback_cv_id)
        return {**state, "selected_cv_id": fallback_cv_id, "cv_text": cv_text, "logs": logs}

    valid_ids = {c.id for c in active_cvs}
    chosen_id = result.selected_cv if result.selected_cv in valid_ids else fallback_cv_id
    cv_text = get_cv_text(chosen_id)
    logs = _log(logs, f"CV selected: {chosen_id} — {result.justification}")
    return {**state, "selected_cv_id": chosen_id, "cv_text": cv_text, "logs": logs}


# ---------------------------------------------------------------------------
# NODE 4 · Recon + Copywriter  —  Tavily + Google Gemini 1.5 Flash
# ---------------------------------------------------------------------------

async def node_recon_outreach(state: PipelineState) -> dict[str, Any]:
    logs = list(state.get("logs", []))
    company = state["extracted_job"].get("company", "the company")
    logs = _log(logs, f"Recon: searching LinkedIn for hiring contacts at {company}…")

    search_results_text = f"No LinkedIn results found for {company}."
    try:
        tavily = TavilyClient(api_key=os.environ["TAVILY_API_KEY"])
        query = (
            f'{company} (founder OR CTO OR "engineering manager" OR "hiring manager") '
            "site:linkedin.com/in"
        )
        # asyncio.to_thread prevents the sync Tavily call from blocking the event loop
        raw = await asyncio.to_thread(tavily.search, query, max_results=5)
        results = raw.get("results", [])
        if results:
            search_results_text = "\n".join(
                f"- {r.get('title', '')}\n"
                f"  URL: {r.get('url', '')}\n"
                f"  Snippet: {r.get('content', '')[:250]}"
                for r in results
            )
            logs = _log(logs, f"Found {len(results)} LinkedIn candidate(s)")
        else:
            logs = _log(logs, "Tavily returned no results — will draft generic outreach")
    except KeyError:
        logs = _log(logs, "TAVILY_API_KEY not set — skipping search")
    except Exception as exc:
        logs = _log(logs, f"Tavily error ({type(exc).__name__}): {exc} — continuing")

    job = state.get("extracted_job", {})
    # Prefer matched_techs (candidate skills that the job specifically requires)
    # over core_technologies (all skills mentioned in the job)
    matched_techs = state.get("matched_techs") or []
    techs = matched_techs if matched_techs else state.get("core_technologies", [])
    cv_id = state.get("selected_cv_id", "")

    prompt = (
        f"Company: {company}\n"
        f"Role: {job.get('title', '')}\n"
        f"Matched technologies (candidate skills the job requires): "
        f"{', '.join(techs) if techs else 'not specified'}\n"
        f"CV profile selected: {cv_id}\n\n"
        f"LinkedIn search results:\n{search_results_text}\n\n"
        f"Job description excerpt:\n{job.get('description', '')[:1000]}"
    )

    logs = _log(logs, f"Copywriter [Gemini 1.5 Flash, {len(_google())} key(s)]: drafting DM…")
    outreach_system_prompt = build_outreach_prompt(state.get("cv_text", ""))

    try:
        result, logs = await _call_with_rotation(
            pool=_google(),
            schema=ReconOutreach,
            make_llm=lambda key: ChatGoogleGenerativeAI(
                google_api_key=key, model="gemini-1.5-flash", temperature=0.3
            ),
            messages=[
                SystemMessage(content=outreach_system_prompt),
                HumanMessage(content=prompt),
            ],
            logs=logs,
            label="Copywriter",
        )
    except Exception as exc:
        logs = _log(logs, f"Copywriter FAILED: {exc}")
        return {
            **state,
            "target_persona": {"name": "Hiring Manager", "designation": "", "linkedin_url": ""},
            "dm_draft": "",
            "logs": logs,
        }

    dm = result.dm_draft[:300]
    logs = _log(logs, f"DM drafted for {result.target_name} ({len(dm)} chars)")

    return {
        **state,
        "target_persona": {
            "name": result.target_name,
            "designation": "Hiring Contact",
            "linkedin_url": result.target_linkedin,
        },
        "dm_draft": dm,
        "logs": logs,
    }


# ---------------------------------------------------------------------------
# NODE 5 · Persistence  —  SQLite
# ---------------------------------------------------------------------------

async def node_persistence(state: PipelineState) -> dict[str, Any]:
    logs = list(state.get("logs", []))
    verdict = state.get("match_verdict", "")
    score = state.get("match_score", 0)

    # Map verdict tier → human-readable status for the dashboard
    _STATUS = {"strong": "Awaiting Review", "good": "Good Match", "weak": "Weak Match"}
    status = _STATUS.get(verdict, "Awaiting Review")

    logs = _log(logs, f"Persistence: writing lead [{status}, score={score}] to database…")

    job = state.get("extracted_job", {})
    persona = state.get("target_persona", {})

    with get_db() as conn:
        conn.execute(
            """
            INSERT INTO leads (
                company, role, job_url, target_name, target_linkedin,
                tech_stack, cv_id, dm_draft, status,
                match_score, match_verdict, date_added
            ) VALUES (?,?,?,?,?,?,?,?,?,?,?,?)
            """,
            (
                job.get("company", ""),
                job.get("title", ""),
                state.get("job_url", ""),
                persona.get("name", ""),
                persona.get("linkedin_url", ""),
                ", ".join(state.get("core_technologies", [])),
                state.get("selected_cv_id", ""),
                state.get("dm_draft", ""),
                status,
                score,
                verdict,
                datetime.now().strftime("%Y-%m-%d %H:%M"),
            ),
        )

    logs = _log(logs, f"Lead saved: {job.get('company', '')} — {job.get('title', '')} [{status}]")
    return {**state, "logs": logs}
