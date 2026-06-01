"""
CV file storage and text extraction.

Files are stored in backend/cvs/ as:
  cv_{slot}.pdf / cv_{slot}.docx   — uploaded file
  cv_{slot}.txt                    — extracted plain text (sidecar)

Slot indices: 0 (primary, required), 1 and 2 (optional).
"""
from pathlib import Path

from config import CVMeta, load_config, save_config

CVS_DIR = Path(__file__).parent / "cvs"
CVS_DIR.mkdir(exist_ok=True)

MAX_STORED_TEXT = 3000  # chars kept in sidecar .txt


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------

def save_cv(slot: int, label: str, filename: str, file_bytes: bytes) -> CVMeta:
    """
    Persist an uploaded CV file, extract its text, update config.json.
    Returns the new CVMeta.
    """
    suffix = Path(filename).suffix.lower()
    if suffix not in (".pdf", ".docx"):
        raise ValueError(f"Unsupported file type: {suffix}. Use PDF or DOCX.")

    cv_id = f"cv_{slot}"
    # Remove old files for this slot (different extension)
    for old in CVS_DIR.glob(f"{cv_id}.*"):
        old.unlink(missing_ok=True)

    file_path = CVS_DIR / f"{cv_id}{suffix}"
    file_path.write_bytes(file_bytes)

    text = _extract_text(file_path, suffix)
    (CVS_DIR / f"{cv_id}.txt").write_text(text[:MAX_STORED_TEXT], encoding="utf-8")

    meta = CVMeta(id=cv_id, label=label, filename=filename, is_active=True)

    cfg = load_config()
    cvs = [c for c in cfg.cvs if c.id != cv_id]
    cvs.append(meta)
    cvs.sort(key=lambda c: c.id)
    save_config(cfg.model_copy(update={"cvs": cvs}))

    return meta


def get_cv_text(cv_id: str) -> str:
    """Return extracted CV text, or empty string if not found."""
    txt_path = CVS_DIR / f"{cv_id}.txt"
    if txt_path.exists():
        return txt_path.read_text(encoding="utf-8")
    return ""


def delete_cv(cv_id: str) -> None:
    """Remove CV files and update config.json."""
    for f in CVS_DIR.glob(f"{cv_id}.*"):
        f.unlink(missing_ok=True)

    cfg = load_config()
    save_config(cfg.model_copy(update={"cvs": [c for c in cfg.cvs if c.id != cv_id]}))


def list_cvs() -> list[CVMeta]:
    return load_config().cvs


# ---------------------------------------------------------------------------
# Text extraction helpers
# ---------------------------------------------------------------------------

def _extract_text(file_path: Path, suffix: str) -> str:
    if suffix == ".pdf":
        return _extract_pdf(file_path)
    if suffix == ".docx":
        return _extract_docx(file_path)
    return ""


def _extract_pdf(path: Path) -> str:
    try:
        import pdfplumber
        with pdfplumber.open(path) as pdf:
            pages = [p.extract_text() or "" for p in pdf.pages]
        return "\n".join(pages).strip()
    except Exception as exc:
        return f"[PDF extraction failed: {exc}]"


def _extract_docx(path: Path) -> str:
    try:
        import docx
        doc = docx.Document(path)
        return "\n".join(p.text for p in doc.paragraphs if p.text.strip())
    except Exception as exc:
        return f"[DOCX extraction failed: {exc}]"
