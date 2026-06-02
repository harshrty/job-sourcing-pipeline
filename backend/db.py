"""
SQLite data store for the job sourcing pipeline.

Replaces:
  - seen_urls.json  →  seen_urls table  (dedup + 90-day expiry)
  - Excel leads     →  leads table      (paginated, filterable, persisted DM edits)
"""
import json
import sqlite3
from contextlib import contextmanager
from pathlib import Path
from typing import Generator

DB_PATH = Path(__file__).parent / "pipeline.db"

_SCHEMA = """
CREATE TABLE IF NOT EXISTS seen_urls (
    url       TEXT PRIMARY KEY,
    added_at  TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%S','now')),
    source    TEXT NOT NULL DEFAULT 'unknown',
    title     TEXT NOT NULL DEFAULT ''
);

CREATE TABLE IF NOT EXISTS leads (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    company         TEXT NOT NULL DEFAULT '',
    role            TEXT NOT NULL DEFAULT '',
    job_url         TEXT NOT NULL DEFAULT '',
    target_name     TEXT NOT NULL DEFAULT '',
    target_linkedin TEXT NOT NULL DEFAULT '',
    tech_stack      TEXT NOT NULL DEFAULT '',
    cv_id           TEXT NOT NULL DEFAULT '',
    dm_draft        TEXT NOT NULL DEFAULT '',
    dm_edited       TEXT NOT NULL DEFAULT '',
    status          TEXT NOT NULL DEFAULT 'Awaiting Review',
    date_added      TEXT NOT NULL DEFAULT (strftime('%Y-%m-%d %H:%M','now')),
    updated_at      TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%S','now'))
);

CREATE INDEX IF NOT EXISTS idx_leads_status   ON leads(status);
CREATE INDEX IF NOT EXISTS idx_leads_date     ON leads(date_added DESC);
CREATE INDEX IF NOT EXISTS idx_seen_added     ON seen_urls(added_at);
"""


@contextmanager
def get_db() -> Generator[sqlite3.Connection, None, None]:
    """Context manager yielding a WAL-mode SQLite connection with row_factory."""
    conn = sqlite3.connect(str(DB_PATH), check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL")
    conn.execute("PRAGMA foreign_keys=ON")
    conn.execute("PRAGMA synchronous=NORMAL")
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def init_db() -> None:
    """Create tables + indexes, run one-time migrations, prune stale seen_urls."""
    with get_db() as conn:
        conn.executescript(_SCHEMA)
    _migrate_seen_urls_json()
    prune_seen_urls()


def prune_seen_urls() -> None:
    """Delete seen_urls entries older than 90 days so the table stays bounded."""
    with get_db() as conn:
        conn.execute(
            "DELETE FROM seen_urls WHERE added_at < datetime('now', '-90 days')"
        )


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


def _migrate_seen_urls_json() -> None:
    """One-time import from seen_urls.json if seen_urls table is still empty."""
    json_path = DB_PATH.parent / "seen_urls.json"
    if not json_path.exists():
        return
    with get_db() as conn:
        count = conn.execute("SELECT COUNT(*) FROM seen_urls").fetchone()[0]
        if count > 0:
            return
        try:
            urls: list[str] = json.loads(json_path.read_text())
            conn.executemany(
                "INSERT OR IGNORE INTO seen_urls(url, source) VALUES (?,?)",
                [(u, _infer_source(u)) for u in urls],
            )
        except Exception:
            pass
