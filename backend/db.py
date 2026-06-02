"""
SQLite data store for the job sourcing pipeline.

Replaces:
  - seen_urls.json  →  seen_urls table  (dedup + verdict-aware TTL)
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
    title     TEXT NOT NULL DEFAULT '',
    verdict   TEXT NOT NULL DEFAULT ''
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
    match_score     INTEGER NOT NULL DEFAULT 0,
    match_verdict   TEXT NOT NULL DEFAULT '',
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
    _migrate_add_match_columns()
    _migrate_seen_verdict_column()
    prune_seen_urls()


def _migrate_add_match_columns() -> None:
    """Idempotent: add match_score and match_verdict to leads if absent."""
    with get_db() as conn:
        for stmt in (
            "ALTER TABLE leads ADD COLUMN match_score INTEGER NOT NULL DEFAULT 0",
            "ALTER TABLE leads ADD COLUMN match_verdict TEXT NOT NULL DEFAULT ''",
        ):
            try:
                conn.execute(stmt)
            except Exception:
                pass


def _migrate_seen_verdict_column() -> None:
    """Idempotent: add verdict column to seen_urls if absent."""
    with get_db() as conn:
        try:
            conn.execute("ALTER TABLE seen_urls ADD COLUMN verdict TEXT NOT NULL DEFAULT ''")
        except Exception:
            pass


def prune_seen_urls() -> None:
    """
    Verdict-aware TTL:
      - Matched jobs (strong/good/weak): kept 30 days — already saved as leads
      - Rejected / errors / no verdict: kept 7 days — re-evaluate with improved gatekeeper
    """
    with get_db() as conn:
        conn.execute(
            """DELETE FROM seen_urls WHERE
               (verdict IN ('strong','good','weak') AND added_at < datetime('now','-30 days'))
               OR
               (verdict NOT IN ('strong','good','weak') AND added_at < datetime('now','-7 days'))
            """
        )


def is_seen(url: str) -> bool:
    """
    Return True if the URL was processed recently enough to skip.
    Matched jobs are blocked for 30 days; rejected/unknown blocked for 7 days.
    """
    with get_db() as conn:
        row = conn.execute(
            """SELECT 1 FROM seen_urls WHERE url=?
               AND (
                 (verdict IN ('strong','good','weak') AND added_at > datetime('now','-30 days'))
                 OR
                 (verdict NOT IN ('strong','good','weak') AND added_at > datetime('now','-7 days'))
               )""",
            (url,),
        ).fetchone()
    return row is not None


def mark_seen(url: str, source: str = "unknown", title: str = "", verdict: str = "") -> None:
    """Insert or update a URL in seen_urls with its outcome verdict."""
    with get_db() as conn:
        conn.execute(
            """INSERT INTO seen_urls(url, source, title, verdict)
               VALUES (?,?,?,?)
               ON CONFLICT(url) DO UPDATE SET
                 verdict  = excluded.verdict,
                 added_at = strftime('%Y-%m-%dT%H:%M:%S','now')""",
            (url, source, title, verdict),
        )


def _infer_source(url: str) -> str:
    if "linkedin.com" in url:   return "linkedin"
    if "naukri.com" in url:     return "naukri"
    if "wellfound.com" in url:  return "wellfound"
    if "remoteok.com" in url:   return "remoteok"
    if "workatastartup.com" in url: return "ycombinator"
    if "adzuna.com" in url:     return "adzuna"
    if "indeed.co.in" in url:   return "indeed"
    if "internshala.com" in url: return "internshala"
    return "unknown"
