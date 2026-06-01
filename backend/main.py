import asyncio
import hashlib
from collections import deque
from datetime import datetime
from pathlib import Path

from dotenv import load_dotenv
from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
import openpyxl

load_dotenv()

from config import AppConfig, load_config, save_config  # noqa: E402
from cv_manager import delete_cv, list_cvs, save_cv     # noqa: E402
from graph import compiled_graph                         # noqa: E402
from state import PipelineState                          # noqa: E402
from discovery.runner import run_discovery, get_status   # noqa: E402

XLSX_PATH = Path(__file__).parent / "Outreach_Targets_Pipeline.xlsx"
XLSX_HEADERS = [
    "Company", "Role", "Job URL", "Target Name", "Target LinkedIn",
    "Tech Stack", "CV ID", "DM Draft", "Status", "Date Added",
]
STATUS_COL_INDEX = XLSX_HEADERS.index("Status") + 1

_error_log: deque[dict] = deque(maxlen=100)


def _capture_error(source: str, message: str) -> None:
    ts = datetime.now().isoformat(timespec="seconds")
    uid = hashlib.md5(f"{ts}{source}{message}".encode()).hexdigest()[:12]
    _error_log.append({"id": uid, "timestamp": ts, "source": source, "message": message})


app = FastAPI(title="Job Sourcing Pipeline", version="2.0.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# ---------------------------------------------------------------------------
# Request / response models
# ---------------------------------------------------------------------------

class TriggerPayload(BaseModel):
    url: str


class ApprovePayload(BaseModel):
    row_index: int


class DiscoverPayload(BaseModel):
    pass


# ---------------------------------------------------------------------------
# Settings routes
# ---------------------------------------------------------------------------

@app.get("/api/settings")
async def get_settings():
    return load_config().model_dump()


@app.put("/api/settings")
async def update_settings(payload: AppConfig):
    # Keep existing CVs (frontend doesn't send CV list in settings PUT)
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

    file_bytes = await file.read()
    if len(file_bytes) > 5 * 1024 * 1024:
        raise HTTPException(status_code=400, detail="File too large. Max 5 MB.")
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
async def trigger_pipeline(payload: TriggerPayload):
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
        "logs": result.get("logs", []),
    }


@app.get("/api/leads")
async def get_leads():
    if not XLSX_PATH.exists():
        return {"leads": []}

    try:
        wb = openpyxl.load_workbook(XLSX_PATH)
        ws = wb.active
        raw_headers = [cell.value for cell in ws[1]]
    except Exception as exc:
        _capture_error("api.get_leads", str(exc))
        raise HTTPException(status_code=500, detail=f"Could not read pipeline file: {exc}") from exc

    leads = []
    for row_num, row in enumerate(ws.iter_rows(min_row=2, values_only=True), start=2):
        if not any(row):
            continue
        lead = dict(zip(raw_headers, row))
        lead["row_index"] = row_num
        leads.append(lead)

    def _date_key(lead: dict):
        val = lead.get("Date Added") or ""
        try:
            return datetime.strptime(str(val), "%Y-%m-%d %H:%M")
        except Exception:
            return datetime.min

    leads.sort(key=_date_key, reverse=True)
    return {"leads": leads}


@app.post("/api/leads/approve")
async def approve_lead(payload: ApprovePayload):
    if not XLSX_PATH.exists():
        raise HTTPException(status_code=404, detail="Pipeline file not found.")

    try:
        wb = openpyxl.load_workbook(XLSX_PATH)
        ws = wb.active
        ws.cell(row=payload.row_index, column=STATUS_COL_INDEX, value="Approved")
        wb.save(XLSX_PATH)
    except Exception as exc:
        _capture_error("api.approve_lead", str(exc))
        raise HTTPException(status_code=500, detail=f"Could not update file: {exc}") from exc

    return {"status": "approved", "row_index": payload.row_index}


@app.post("/api/discover")
async def discover_jobs(_payload: DiscoverPayload = None):
    status = get_status()
    if status.running:
        return {"status": "already_running"}
    asyncio.create_task(run_discovery())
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
        "logs": s.logs[-50:],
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
