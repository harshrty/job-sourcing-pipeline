"""
Discovery runner — orchestrates all 6 platform scrapers, deduplicates URLs,
and feeds each new URL through the existing compiled_graph pipeline.
"""
import asyncio
import json
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Optional

SEEN_URLS_PATH = Path(__file__).parent.parent / "seen_urls.json"
MAX_PER_PLATFORM = 25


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


async def run_discovery() -> dict:
    global _status

    if _status.running:
        return {"status": "already_running"}

    _status = DiscoveryStatus(
        running=True,
        started_at=datetime.now().isoformat(timespec="seconds"),
    )

    try:
        from config import load_config
        from discovery.linkedin import scrape_linkedin
        from discovery.naukri import scrape_naukri
        from discovery.wellfound import scrape_wellfound
        from discovery.remoteok import scrape_remoteok
        from discovery.ycombinator import scrape_ycombinator
        from discovery.adzuna import scrape_adzuna
        from graph import compiled_graph
        from state import PipelineState

        cfg = load_config()
        _log(
            f"Discovery started — scanning LinkedIn, Naukri, Wellfound, "
            f"RemoteOK, YC WaaS, Adzuna | "
            f"Cities: {', '.join(cfg.cities)} | "
            f"Exp: {cfg.experience_label}"
        )

        platform_logs: list[list[str]] = [[], [], [], [], [], []]

        results = await asyncio.gather(
            scrape_linkedin(cfg, max_results=MAX_PER_PLATFORM, logs=platform_logs[0]),
            scrape_naukri(cfg, max_results=MAX_PER_PLATFORM, logs=platform_logs[1]),
            scrape_wellfound(cfg, max_results=MAX_PER_PLATFORM, logs=platform_logs[2]),
            scrape_remoteok(cfg, max_results=15, logs=platform_logs[3]),
            scrape_ycombinator(cfg, max_results=15, logs=platform_logs[4]),
            scrape_adzuna(cfg, max_results=20, logs=platform_logs[5]),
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
                        all_jobs.append({"url": item, "title": "", "snippet": ""})
                    elif isinstance(item, dict) and item.get("url"):
                        all_jobs.append(item)

        # Deduplicate by URL
        seen_dedup: dict[str, dict] = {}
        for job in all_jobs:
            url = job["url"]
            if url not in seen_dedup:
                seen_dedup[url] = job
        all_jobs = list(seen_dedup.values())

        _status.found = len(all_jobs)
        _log(f"Total URLs found: {_status.found}")

        seen = _load_seen()
        new_jobs = [j for j in all_jobs if j["url"] not in seen]
        _status.new = len(new_jobs)
        _log(f"New (unseen) URLs: {_status.new}")

        if not new_jobs:
            _log("No new jobs found — all already processed.")
            _status.running = False
            _status.finished_at = datetime.now().isoformat(timespec="seconds")
            return {"status": "completed", "found": _status.found, "new": 0, "processed": 0, "matched": 0}

        for job in new_jobs:
            url = job["url"]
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
                _status.processed += 1
                seen.add(url)

                if result.get("is_match"):
                    _status.matched += 1
                    extracted = result.get("extracted_job", {})
                    _log(f"  MATCH: {extracted.get('title', '?')} @ {extracted.get('company', '?')}")
                else:
                    _log(f"  Rejected: {result.get('rejection_reason', 'not a match')}")

            except Exception as exc:
                _log(f"  Pipeline error: {exc}")
                seen.add(url)
                _status.processed += 1

            await asyncio.sleep(1)

        # Write once after all jobs are processed (not per-job)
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
