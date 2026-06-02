"""
Discovery runner — orchestrates all 8 platform scrapers, deduplicates URLs,
and feeds each new URL through the existing compiled_graph pipeline.
"""
import asyncio
import json
import os
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Optional

SEEN_URLS_PATH = Path(__file__).parent.parent / "seen_urls.json"
MAX_PER_PLATFORM = 25
_PROCESS_SEM = asyncio.Semaphore(5)  # max 5 concurrent pipeline runs


@dataclass
class DiscoveryStatus:
    running: bool = False
    found: int = 0
    new: int = 0
    processed: int = 0
    matched: int = 0
    logs: list[str] = field(default_factory=list)
    error: Optional[str] = None
    started_at: Optional[str] = None
    finished_at: Optional[str] = None


_status = DiscoveryStatus()


def get_status() -> DiscoveryStatus:
    return _status


def _load_seen() -> set[str]:
    if SEEN_URLS_PATH.exists():
        try:
            return set(json.loads(SEEN_URLS_PATH.read_text()))
        except Exception:
            pass
    return set()


def _save_seen(seen: set[str]) -> None:
    try:
        SEEN_URLS_PATH.write_text(json.dumps(sorted(seen)))
    except Exception:
        pass


def _log(msg: str) -> None:
    ts = datetime.now().strftime("%H:%M:%S")
    line = f"[{ts}] {msg}"
    _status.logs.append(line)
    if len(_status.logs) > 200:
        _status.logs = _status.logs[-200:]


def _infer_source(url: str) -> str:
    if "linkedin.com" in url:
        return "linkedin"
    if "naukri.com" in url:
        return "naukri"
    if "wellfound.com" in url:
        return "wellfound"
    if "remoteok.com" in url:
        return "remoteok"
    if "workatastartup.com" in url:
        return "ycombinator"
    if "adzuna.com" in url:
        return "adzuna"
    if "indeed.co.in" in url:
        return "indeed"
    if "internshala.com" in url:
        return "internshala"
    return "unknown"


async def _enrich_snippet(job: dict, tavily_key: str) -> dict:
    """Fetch fuller content via Tavily for short snippets (skip LinkedIn — blocks)."""
    if len(job.get("snippet", "")) >= 300:
        return job
    if "linkedin.com" in job["url"]:
        return job
    try:
        from tavily import TavilyClient
        client = TavilyClient(api_key=tavily_key)
        result = await asyncio.to_thread(client.get_content, job["url"])
        content = result.get("content", "") if isinstance(result, dict) else str(result)
        if len(content) > len(job.get("snippet", "")):
            return {**job, "snippet": content[:1000]}
    except Exception:
        pass
    return job


async def _process_one(
    job: dict,
    seen: set[str],
    compiled_graph,
    PipelineState,
) -> bool:
    """Process a single job through the pipeline. Returns True if matched."""
    async with _PROCESS_SEM:
        from url_utils import normalize_url
        url = job["url"]
        norm = normalize_url(url)
        _log(f"Processing: {url}")
        initial_state: PipelineState = {
            "job_url": url,
            "raw_html": "",
            "extracted_job": {},
            "is_match": False,
            "rejection_reason": "",
            "core_technologies": [],
            "selected_cv_id": "",
            "target_persona": {},
            "dm_draft": "",
            "logs": [],
            "pre_fetched_title": job.get("title", ""),
            "pre_fetched_content": job.get("snippet", ""),
            "cv_text": "",
        }
        try:
            result = await compiled_graph.ainvoke(initial_state)
            seen.add(norm)
            _status.processed += 1
            if result.get("is_match"):
                _status.matched += 1
                extracted = result.get("extracted_job", {})
                _log(f"  MATCH: {extracted.get('title', '?')} @ {extracted.get('company', '?')}")
                return True
            else:
                _log(f"  Rejected: {result.get('rejection_reason', 'not a match')}")
                return False
        except Exception as exc:
            _log(f"  Pipeline error: {exc}")
            seen.add(norm)
            _status.processed += 1
            return False


async def run_discovery() -> dict:
    global _status

    if _status.running:
        return {"status": "already_running"}

    _status = DiscoveryStatus(
        running=True,
        started_at=datetime.now().isoformat(timespec="seconds"),
    )

    try:
        from url_utils import normalize_url
        from config import load_config
        from discovery.linkedin import scrape_linkedin
        from discovery.naukri import scrape_naukri
        from discovery.wellfound import scrape_wellfound
        from discovery.remoteok import scrape_remoteok
        from discovery.ycombinator import scrape_ycombinator
        from discovery.adzuna import scrape_adzuna
        from discovery.indeed import scrape_indeed
        from discovery.internshala import scrape_internshala
        from graph import compiled_graph
        from state import PipelineState

        cfg = load_config()
        _log(
            f"Discovery started — scanning LinkedIn, Naukri, Wellfound, "
            f"RemoteOK, YC WaaS, Adzuna, Indeed, Internshala | "
            f"Cities: {', '.join(cfg.cities)} | "
            f"Exp: {cfg.experience_label}"
        )

        platform_logs: list[list[str]] = [[], [], [], [], [], [], [], []]

        results = await asyncio.gather(
            scrape_linkedin(cfg, max_results=MAX_PER_PLATFORM, logs=platform_logs[0]),
            scrape_naukri(cfg, max_results=MAX_PER_PLATFORM, logs=platform_logs[1]),
            scrape_wellfound(cfg, max_results=MAX_PER_PLATFORM, logs=platform_logs[2]),
            scrape_remoteok(cfg, max_results=15, logs=platform_logs[3]),
            scrape_ycombinator(cfg, max_results=15, logs=platform_logs[4]),
            scrape_adzuna(cfg, max_results=20, logs=platform_logs[5]),
            scrape_indeed(cfg, max_results=20, logs=platform_logs[6]),
            scrape_internshala(cfg, max_results=15, logs=platform_logs[7]),
            return_exceptions=True,
        )

        for platform_log in platform_logs:
            _status.logs.extend(platform_log)

        # Normalise all results to list[dict] with url/title/snippet
        all_jobs: list[dict] = []
        for r in results:
            if isinstance(r, Exception):
                _log(f"Platform scraper error: {r}")
            elif isinstance(r, list):
                for item in r:
                    if isinstance(item, str):
                        all_jobs.append({"url": normalize_url(item), "title": "", "snippet": ""})
                    elif isinstance(item, dict) and item.get("url"):
                        all_jobs.append({**item, "url": normalize_url(item["url"])})

        # Deduplicate by normalised URL
        seen_dedup: dict[str, dict] = {}
        for job in all_jobs:
            url = job["url"]
            if url not in seen_dedup:
                seen_dedup[url] = job
        all_jobs = list(seen_dedup.values())

        _status.found = len(all_jobs)
        _log(f"Total URLs found: {_status.found}")

        # Enrich short snippets via Tavily content fetch
        tavily_key = os.getenv("TAVILY_API_KEY", "")
        if tavily_key:
            enrich_sem = asyncio.Semaphore(10)
            async def _enrich_bounded(job):
                async with enrich_sem:
                    return await _enrich_snippet(job, tavily_key)
            all_jobs = list(await asyncio.gather(*[_enrich_bounded(j) for j in all_jobs]))

        seen = _load_seen()
        new_jobs = [j for j in all_jobs if j["url"] not in seen]
        _status.new = len(new_jobs)
        _log(f"New (unseen) URLs: {_status.new}")

        if not new_jobs:
            _log("No new jobs found — all already processed.")
            _status.running = False
            _status.finished_at = datetime.now().isoformat(timespec="seconds")
            return {"status": "completed", "found": _status.found, "new": 0, "processed": 0, "matched": 0}

        # Process all new jobs concurrently (bounded by _PROCESS_SEM = 5)
        tasks = [
            asyncio.create_task(
                _process_one(job, seen, compiled_graph, PipelineState)
            )
            for job in new_jobs
        ]
        await asyncio.gather(*tasks, return_exceptions=True)

        # Write seen URLs once after all jobs processed
        _save_seen(seen)

        _log(f"Discovery complete — {_status.processed} processed, {_status.matched} matched")

    except Exception as exc:
        _status.error = str(exc)
        _log(f"Discovery runner fatal error: {exc}")

    finally:
        _status.running = False
        _status.finished_at = datetime.now().isoformat(timespec="seconds")

    return {
        "status": "completed",
        "found": _status.found,
        "new": _status.new,
        "processed": _status.processed,
        "matched": _status.matched,
    }
