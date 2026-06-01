# Job Sourcing Pipeline

An autonomous, self-hosted job discovery and outreach tool for software engineers. Configure your target cities, experience range, and tech stack — the pipeline finds matching jobs, evaluates them with an AI gatekeeper, drafts personalised LinkedIn DMs, and surfaces everything on a clean dashboard.

---

## What It Does

```
6 Job Sources ──► AI Gatekeeper ──► CV Strategist ──► Outreach Writer ──► Dashboard
  LinkedIn             (Groq)          (Gemini)          (Gemini)          Leads +
  Naukri               Match /                                              DM Drafts
  Wellfound            Reject
  RemoteOK
  YC Work at a Startup
  Adzuna (optional)
```

1. **Discover** — 6 scrapers run in parallel, filtered to the past 7 days
2. **Gatekeeper** — Groq llama-3.1-8b-instant evaluates each job against your experience level and tech stack
3. **CV Strategist** — Gemini selects which of your uploaded CVs best matches the role
4. **Outreach** — Tavily finds hiring contacts; Gemini drafts a ≤300-char LinkedIn DM using your CV
5. **Dashboard** — Review leads, edit DMs, approve & copy with one click

---

## Tech Stack

| Layer | Technology |
|---|---|
| Backend | FastAPI · LangGraph · Python 3.11+ |
| LLMs | Groq llama-3.1-8b-instant · Google Gemini 1.5 Flash |
| Job Discovery | Playwright · Tavily API · httpx |
| Frontend | React 18 · Vite · Tailwind CSS · Zustand · TanStack Query |
| Output | openpyxl (Excel) |

---

## Prerequisites

- Python 3.11+
- Node.js 18+
- API keys (all free tiers available):

| Key | Required | Get it |
|---|---|---|
| `GROQ_API_KEY` | ✅ | console.groq.com |
| `GOOGLE_API_KEY` | ✅ | aistudio.google.com |
| `TAVILY_API_KEY` | ✅ | app.tavily.com |
| `ADZUNA_APP_ID` / `ADZUNA_APP_KEY` | ❌ optional | developer.adzuna.com |

---

## Setup

```bash
git clone https://github.com/harshrty/job-sourcing-pipeline
cd job-sourcing-pipeline

# Copy and fill in your API keys
cp .env.example .env

# Launch everything (backend + frontend + monitor agent)
./run.sh
```

Open **http://localhost:3000** in your browser.

> `run.sh` creates the Python virtual environment, installs all dependencies, and starts all three processes. First run takes ~2 minutes.

---

## Configuration (Settings UI)

Click the **⚙ gear icon** in the top-right corner of the dashboard.

| Setting | Description |
|---|---|
| **Experience Range** | Fresher (0-1 yr) · Junior (0-2 yrs) · Entry-level (0-3 yrs) |
| **Cities** | Bangalore · Delhi · Gurugram · Pune · Hyderabad · Chennai |
| **Tech Stack** | Add/remove technologies the gatekeeper uses to match jobs |
| **CVs** | Upload 1–3 PDF or DOCX resume files. The AI selects the best match per job. |

Settings are saved to `backend/config.json` (gitignored) and take effect on the next discovery run.

---

## Usage

1. **Configure** — Open Settings, select your cities and experience range, upload at least one CV
2. **Discover** — Click "Discover Jobs" to scan all 6 sources (takes 5–15 minutes)
3. **Review** — Matched leads appear on the dashboard with role, company, tech stack, and a pre-written DM
4. **Approve** — Edit the DM if needed, click "Approve & Copy DM" — it copies to clipboard ready to paste on LinkedIn

Or trigger a single job manually by pasting a URL in the input field.

---

## Job Sources

| Source | Method | Notes |
|---|---|---|
| LinkedIn | Playwright (public search) | 7-day filter, all selected cities |
| Naukri | Tavily search | site:naukri.com, individual listings only |
| Wellfound | Tavily search | site:wellfound.com, /jobs/ pages only |
| RemoteOK | Free REST API | No key required, 7-day filter |
| YC Work at a Startup | Tavily search | site:workatastartup.com |
| Adzuna India | Free REST API | Requires free key, 7-day filter |

---

## Environment Variables

```bash
# Required
GROQ_API_KEY=gsk_...
GOOGLE_API_KEY=AIza...
TAVILY_API_KEY=tvly-...

# Optional — add multiple keys for automatic rotation on rate-limits
GROQ_API_KEY_1=gsk_...
GOOGLE_API_KEY_1=AIza...

# Optional — Adzuna India job board
ADZUNA_APP_ID=
ADZUNA_APP_KEY=
```

---

## Adding Job Sources

Create a new file in `backend/discovery/`:

```python
# backend/discovery/myboard.py
from config import AppConfig

async def scrape_myboard(config: AppConfig, max_results=20, logs=None) -> list[dict]:
    logs = logs or []
    # Return list of {"url": str, "title": str, "snippet": str}
    ...
```

Then import and add it to the `asyncio.gather(...)` call in `backend/discovery/runner.py`.

---

## Project Structure

```
job-sourcing-pipeline/
├── backend/
│   ├── main.py              # FastAPI app + all routes
│   ├── graph.py             # LangGraph 5-node pipeline
│   ├── nodes.py             # Node implementations
│   ├── config.py            # AppConfig (runtime settings)
│   ├── cv_manager.py        # CV file storage + text extraction
│   ├── prompts.py           # LLM prompt builders
│   ├── schemas.py           # Pydantic output schemas
│   ├── state.py             # PipelineState TypedDict
│   ├── discovery/
│   │   ├── runner.py        # Orchestrates all scrapers
│   │   ├── linkedin.py
│   │   ├── naukri.py
│   │   ├── wellfound.py
│   │   ├── remoteok.py
│   │   ├── ycombinator.py
│   │   └── adzuna.py
│   └── requirements.txt
├── frontend/
│   └── src/
│       ├── components/      # Dashboard, LeadCard, PipelineControls, SettingsModal
│       ├── api/             # TanStack Query hooks
│       └── store/           # Zustand stores
├── .env.example
├── run.sh
└── README.md
```

---

## License

MIT — use freely, modify, self-host, contribute back.
