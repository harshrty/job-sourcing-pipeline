import asyncio
import hashlib
import os
from collections import deque
from contextlib import asynccontextmanager
from datetime import datetime
from typing import Optional

from dotenv import load_dotenv
from fastapi import FastAPI, File, Form, HTTPException, Request, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from slowapi import Limiter, _rate_limit_exceeded_handler
from slowapi.errors import RateLimitExceeded
from slowapi.util import get_remote_address

load_dotenv()

from config import AppConfig, load_config, save_config  # noqa: E402
from cv_manager import delete_cv, list_cvs, save_cv     # noqa: E402
from db import get_db, init_db                          # noqa: E402
from graph import compiled_graph                         # noqa: E402
from nodes import close_browser                         # noqa: E402
from state import PipelineState                          # noqa: E402
from discovery.runner import run_discovery, get_status   # noqa: E402

_error_log: deque[dict] = deque(maxlen=100)


def _capture_error(source: str, message: str) -> None:
    ts = datetime.now().isoformat(timespec="seconds")
    uid = hashlib.md5(f"{ts}{source}{message}".encode()).hexdigest()[:12]
    _error_log.append({"id": uid, "timestamp": ts, "source": source, "message": message})


# ---------------------------------------------------------------------------
# Application lifecycle
# ---------------------------------------------------------------------------

@asynccontextmanager
async def lifespan(app: FastAPI):
    init_db()
    yield
    await close_browser()


# ---------------------------------------------------------------------------
# Rate limiting
# ---------------------------------------------------------------------------

limiter = Limiter(key_func=get_remote_address, default_limits=[])

# ---------------------------------------------------------------------------
# App + middleware
# ---------------------------------------------------------------------------

app = FastAPI(title="Job Sourcing Pipeline", version="3.0.0", lifespan=lifespan)
app.state.limiter = limiter
app.add_exception_handler(RateLimitExceeded, _rate_limit_exceeded_handler)

ALLOWED_ORIGIN = os.getenv("CORS_ORIGIN", "http://localhost:3000")
app.add_middleware(
    CORSMiddleware,
    allow_origins=[ALLOWED_ORIGIN, "http://localhost:3001"],  # 3001 for Vite port fallback
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "DELETE"],
    allow_headers=["Content-Type", "Authorization"],
)


# ---------------------------------------------------------------------------
# Request / response models
# ---------------------------------------------------------------------------

class TriggerPayload(BaseModel):
    url: str


class ApprovePayload(BaseModel):
    id: int


class DiscoverPayload(BaseModel):
    pass


class DMPayload(BaseModel):
    dm_edited: str


# ---------------------------------------------------------------------------
# Settings routes
# ---------------------------------------------------------------------------

@app.get("/api/settings")
async def get_settings():
    return load_config().model_dump()


@app.put("/api/settings")
async def update_settings(payload: AppConfig):
    current = load_config()
    updated = payload.model_copy(update={"cvs": current.cvs})
    save_config(updated)
    return updated.model_dump()


# ---------------------------------------------------------------------------
# CV routes
# ---------------------------------------------------------------------------

@app.get("/api/cvs")
async def get_cvs():
    return {"cvs": [c.model_dump() for c in list_cvs()]}


@app.post("/api/cvs/upload")
async def upload_cv(
    slot: int = Form(...),
    label: str = Form(...),
    file: UploadFile = File(...),
):
    if slot not in (0, 1, 2):
        raise HTTPException(status_code=400, detail="slot must be 0, 1, or 2")
    if not file.filename:
        raise HTTPException(status_code=400, detail="No file provided")

    # Stream-read with hard cap before storing anything in memory
    _MAX = 5 * 1024 * 1024  # 5 MB
    chunks: list[bytes] = []
    total = 0
    async for chunk in file:
        total += len(chunk)
        if total > _MAX:
            raise HTTPException(status_code=400, detail="File too large. Maximum 5 MB.")
        chunks.append(chunk)
    file_bytes = b"".join(chunks)

    try:
        meta = save_cv(slot, label, file.filename, file_bytes)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    return meta.model_dump()


@app.delete("/api/cvs/{cv_id}")
async def remove_cv(cv_id: str):
    if cv_id not in ("cv_0", "cv_1", "cv_2"):
        raise HTTPException(status_code=400, detail="Invalid cv_id")
    delete_cv(cv_id)
    return {"deleted": cv_id}


# ---------------------------------------------------------------------------
# Pipeline routes
# ---------------------------------------------------------------------------

@app.post("/api/trigger")
@limiter.limit("10/minute")
async def trigger_pipeline(request: Request, payload: TriggerPayload):
    initial_state: PipelineState = {
        "job_url": payload.url,
        "raw_html": "",
        "extracted_job": {},
        "is_match": False,
        "rejection_reason": "",
        "core_technologies": [],
        "selected_cv_id": "",
        "target_persona": {},
        "dm_draft": "",
        "logs": [],
        "pre_fetched_title": "",
        "pre_fetched_content": "",
        "cv_text": "",
        "match_score": 0,
        "match_verdict": "",
        "matched_techs": [],
        "job_structured": {},
    }

    try:
        result = await compiled_graph.ainvoke(initial_state)
    except Exception as exc:
        _capture_error("graph.ainvoke", str(exc))
        raise HTTPException(status_code=500, detail=str(exc)) from exc

    for line in result.get("logs", []):
        if any(kw in line.upper() for kw in ("FAILED", "ERROR", "BLOCKED", "TIMEOUT")):
            _capture_error("pipeline.node", line)

    return {
        "status": "completed",
        "is_match": result.get("is_match", False),
        "rejection_reason": result.get("rejection_reason", ""),
        "match_score": result.get("match_score", 0),
        "match_verdict": result.get("match_verdict", ""),
        "logs": result.get("logs", []),
    }


@app.get("/api/leads")
async def get_leads(
    status: Optional[str] = None,
    company: Optional[str] = None,
    page: int = 1,
    page_size: int = 50,
):
    offset = (page - 1) * page_size
    where_clauses: list[str] = []
    params: list = []

    if status:
        where_clauses.append("status = ?")
        params.append(status)
    if company:
        where_clauses.append("company LIKE ?")
        params.append(f"%{company}%")

    where = f"WHERE {' AND '.join(where_clauses)}" if where_clauses else ""

    with get_db() as conn:
        total = conn.execute(
            f"SELECT COUNT(*) FROM leads {where}", params
        ).fetchone()[0]
        rows = conn.execute(
            f"SELECT * FROM leads {where} ORDER BY date_added DESC LIMIT ? OFFSET ?",
            params + [page_size, offset],
        ).fetchall()

    return {
        "leads": [dict(r) for r in rows],
        "total": total,
        "page": page,
        "page_size": page_size,
    }


@app.post("/api/leads/approve")
async def approve_lead(payload: ApprovePayload):
    with get_db() as conn:
        row = conn.execute("SELECT id FROM leads WHERE id=?", (payload.id,)).fetchone()
        if not row:
            raise HTTPException(status_code=404, detail="Lead not found.")
        conn.execute(
            "UPDATE leads SET status='Approved', updated_at=datetime('now') WHERE id=?",
            (payload.id,),
        )
    return {"status": "approved", "id": payload.id}


@app.put("/api/leads/{lead_id}/dm")
async def update_dm(lead_id: int, payload: DMPayload):
    """Persist a user-edited DM draft so it survives page refresh."""
    with get_db() as conn:
        row = conn.execute("SELECT id FROM leads WHERE id=?", (lead_id,)).fetchone()
        if not row:
            raise HTTPException(status_code=404, detail="Lead not found.")
        conn.execute(
            "UPDATE leads SET dm_edited=?, updated_at=datetime('now') WHERE id=?",
            (payload.dm_edited[:300], lead_id),
        )
    return {"id": lead_id, "dm_edited": payload.dm_edited[:300]}


@app.post("/api/discover")
async def discover_jobs(_payload: DiscoverPayload = None):
    status = get_status()
    if status.running:
        return {"status": "already_running"}

    async def _wrapper():
        try:
            await run_discovery()
        except Exception as exc:
            _capture_error("discovery.task", str(exc))
            from discovery.runner import _status as disc_status
            disc_status.running = False
            disc_status.error = str(exc)

    task = asyncio.create_task(_wrapper())
    task.add_done_callback(lambda t: t.exception() if not t.cancelled() else None)
    return {"status": "started"}


@app.get("/api/discover/status")
async def discover_status():
    s = get_status()
    return {
        "running": s.running,
        "found": s.found,
        "new": s.new,
        "processed": s.processed,
        "matched": s.matched,
        "logs": s.logs[-100:],
        "error": s.error,
        "started_at": s.started_at,
        "finished_at": s.finished_at,
    }


@app.get("/api/logs")
async def get_logs():
    return {"errors": list(_error_log)}


@app.get("/health")
async def health():
    return {"status": "ok"}
