# Case Study: Autonomous Job Sourcing Pipeline
### An AI-Powered, Self-Hosted Job Discovery and Outreach Automation System

---

## Table of Contents

1. [Project Overview](#1-project-overview)
2. [Problem Statement](#2-problem-statement)
3. [System Architecture](#3-system-architecture)
4. [Technology Stack](#4-technology-stack)
5. [Backend Deep Dive](#5-backend-deep-dive)
   - 5.1 [FastAPI Application Layer](#51-fastapi-application-layer)
   - 5.2 [LangGraph Pipeline](#52-langgraph-pipeline)
   - 5.3 [Node 1 — Scraper](#53-node-1--scraper)
   - 5.4 [Node 2 — Gatekeeper](#54-node-2--gatekeeper)
   - 5.5 [Node 3 — CV Strategist](#55-node-3--cv-strategist)
   - 5.6 [Node 4 — Recon + Outreach Writer](#56-node-4--recon--outreach-writer)
   - 5.7 [Node 5 — Persistence](#57-node-5--persistence)
   - 5.8 [Graph Routing Logic](#58-graph-routing-logic)
6. [Discovery Layer — 8 Job Sources](#6-discovery-layer--8-job-sources)
   - 6.1 [LinkedIn Scraper](#61-linkedin-scraper)
   - 6.2 [Naukri (Tavily)](#62-naukri-tavily)
   - 6.3 [Wellfound (Tavily)](#63-wellfound-tavily)
   - 6.4 [RemoteOK (Free API)](#64-remoteok-free-api)
   - 6.5 [Y Combinator Work at a Startup (Tavily)](#65-y-combinator-work-at-a-startup-tavily)
   - 6.6 [Adzuna India (Free API)](#66-adzuna-india-free-api)
   - 6.7 [Indeed India (Tavily)](#67-indeed-india-tavily)
   - 6.8 [Internshala (Tavily)](#68-internshala-tavily)
   - 6.9 [Discovery Runner Orchestration](#69-discovery-runner-orchestration)
7. [Multi-Dimensional AI Matching System](#7-multi-dimensional-ai-matching-system)
   - 7.1 [The Problem with Binary Matching](#71-the-problem-with-binary-matching)
   - 7.2 [Three-Dimensional Scoring](#72-three-dimensional-scoring)
   - 7.3 [CV-Aware Matching](#73-cv-aware-matching)
   - 7.4 [Verdict Tiers and Routing](#74-verdict-tiers-and-routing)
   - 7.5 [Gatekeeper Prompt Engineering](#75-gatekeeper-prompt-engineering)
8. [Data Layer — SQLite with Smart TTL](#8-data-layer--sqlite-with-smart-ttl)
   - 8.1 [Schema Design](#81-schema-design)
   - 8.2 [Verdict-Aware URL Expiry](#82-verdict-aware-url-expiry)
   - 8.3 [Atomic Writes and WAL Mode](#83-atomic-writes-and-wal-mode)
9. [Key Engineering Challenges and Solutions](#9-key-engineering-challenges-and-solutions)
   - 9.1 [Bot Detection and Anti-Scraping](#91-bot-detection-and-anti-scraping)
   - 9.2 [Groq tool_use_failed Recovery](#92-groq-tool_use_failed-recovery)
   - 9.3 [Async Key Rotation](#93-async-key-rotation)
   - 9.4 [Playwright Browser Singleton](#94-playwright-browser-singleton)
   - 9.5 [URL Normalisation and Deduplication](#95-url-normalisation-and-deduplication)
   - 9.6 [Snippet Enrichment](#96-snippet-enrichment)
10. [Performance Optimisations](#10-performance-optimisations)
11. [Configuration and Settings System](#11-configuration-and-settings-system)
12. [CV Upload and Text Extraction](#12-cv-upload-and-text-extraction)
13. [Frontend Architecture](#13-frontend-architecture)
    - 13.1 [Component Tree](#131-component-tree)
    - 13.2 [State Management Strategy](#132-state-management-strategy)
    - 13.3 [Real-Time Log Streaming](#133-real-time-log-streaming)
    - 13.4 [Visual Design System](#134-visual-design-system)
14. [Security Architecture](#14-security-architecture)
15. [Bugs Encountered and Fixes](#15-bugs-encountered-and-fixes)
16. [Metrics and Results](#16-metrics-and-results)
17. [Lessons Learned](#17-lessons-learned)
18. [Future Roadmap](#18-future-roadmap)

---

## 1. Project Overview

The **Autonomous Job Sourcing Pipeline** is a self-hosted AI system that automates the entire early-stage job hunting workflow for software engineers. Given a set of user preferences (target cities, experience level, tech stack, uploaded CVs), the system:

1. Scrapes **8 job platforms** in parallel every time discovery is triggered
2. Passes each job through a **multi-dimensional AI gatekeeper** that scores it 1–10
3. For strong and good matches, selects the **best-matching CV** from the user's uploaded files
4. Searches LinkedIn for the **hiring manager** at the company
5. Drafts a **personalised LinkedIn DM** (under 300 characters) referencing the user's actual skills that overlap with the job
6. Presents everything on a **real-time dashboard** where the user can review, edit, and copy the DM with one click

The system is entirely self-hosted — no SaaS, no monthly fee, no data sent to any third party beyond the API keys you explicitly configure. All job data, CVs, and lead history are stored locally in a SQLite database.

**Real results from production runs:**
- 137 URLs scraped across 6 active sources in a single discovery run
- 24 leads saved (17.5% match rate)
- Average match score: **8.0/10**
- 12 strong matches (score 7–10), 3 good matches (5–6), 2 weak matches (3–4)
- Top platforms by URL count: LinkedIn (50), Wellfound (32), Naukri (17), YC (15), Internshala (15)

---

## 2. Problem Statement

### The Manual Job Hunt Problem

A fresher or junior software engineer in India faces these daily realities:

- **Volume problem**: Naukri alone lists tens of thousands of jobs. LinkedIn surfaces hundreds of irrelevant results for any given search. Manually reviewing each one takes 3–5 hours per day.
- **Relevance problem**: Most platforms have weak filtering. A search for "React developer fresher Bangalore" returns senior roles, non-tech companies, and expired listings mixed with relevant ones.
- **Outreach problem**: Even after finding a relevant job, crafting a personalised cold DM to the hiring manager is time-consuming. Most applicants either don't do it or send generic templates.
- **Consistency problem**: Manual job hunting is irregular. You search when you have time, not when new relevant jobs are posted.

### Why Existing Tools Fall Short

| Tool | Gap |
|------|-----|
| LinkedIn Easy Apply | No personalised outreach; relies on passive applications |
| Naukri / Indeed | No AI filtering; requires manual review of hundreds of listings |
| Hunter.io / Apollo | Find contacts but don't connect to job listings or draft messages |
| Job aggregators | No personalisation; no outreach automation |

### The Solution

Build a **fully automated agent** that:
1. Discovers fresh job postings across multiple platforms automatically
2. Filters them intelligently using AI that understands context (not just keyword matching)
3. Aligns each job to the user's actual CV content
4. Produces outreach-ready DMs personalised to both the role and the candidate

---

## 3. System Architecture

```
┌─────────────────────────────────────────────────────────────────────┐
│                         React Frontend (Vite)                       │
│   PipelineControls │ Dashboard │ LeadCard │ LogViewer │ Settings    │
└─────────────────────────────┬───────────────────────────────────────┘
                              │ HTTP / REST (FastAPI)
┌─────────────────────────────▼───────────────────────────────────────┐
│                        FastAPI Backend                              │
│                                                                     │
│  /api/trigger     → runs single URL through pipeline                │
│  /api/discover    → triggers parallel 8-platform discovery          │
│  /api/leads       → paginated, filterable lead retrieval             │
│  /api/settings    → AppConfig CRUD                                   │
│  /api/cvs/upload  → CV file storage + text extraction               │
│  /api/leads/{id}/dm → persist user-edited DM draft                 │
└──────────┬──────────────────────┬──────────────────────────────────┘
           │                      │
    ┌──────▼──────┐        ┌──────▼─────────────────────────┐
    │  LangGraph  │        │    Discovery Runner             │
    │  Pipeline   │        │    (asyncio.gather x8)          │
    │             │        │                                 │
    │  node_scrape│        │  LinkedIn  (Playwright)         │
    │      ↓      │        │  Naukri    (Tavily search)      │
    │  node_gate  │        │  Wellfound (Tavily search)      │
    │  keeper     │        │  RemoteOK  (free REST API)      │
    │      ↓      │        │  YC WaaS   (Tavily search)      │
    │  node_      │        │  Adzuna    (free REST API)      │
    │  strategist │        │  Indeed    (Tavily search)      │
    │      ↓      │        │  Internshala (Tavily search)   │
    │  node_recon │        └──────────────┬──────────────────┘
    │  _outreach  │                       │ 137 URLs/run
    │      ↓      │◄──────────────────────┘
    │  node_      │    asyncio.Semaphore(8) parallel pipeline runs
    │  persistence│
    └──────┬──────┘
           │
    ┌──────▼──────────────────────┐
    │  SQLite (pipeline.db)       │
    │  ┌─────────┐ ┌───────────┐ │
    │  │seen_urls│ │  leads    │ │
    │  │verdict  │ │match_score│ │
    │  │TTL 7/30d│ │dm_edited  │ │
    │  └─────────┘ └───────────┘ │
    └─────────────────────────────┘
           │
    ┌──────▼────────────────────────────────────────┐
    │  External APIs                                 │
    │  Groq (llama-3.1-8b-instant) — Gatekeeper      │
    │  Google Gemini 1.5 Flash — Strategist + DM     │
    │  Tavily — Search + Recon                       │
    └────────────────────────────────────────────────┘
```

### Data Flow for a Single Job

```
URL discovered
     │
     ▼
node_scrape
  ├─ Fast path: pre_fetched_content from Tavily snippet → skip browser
  ├─ Primary: Playwright (reuses persistent Chromium singleton)
  │    └─ Single page.evaluate() → {title, company, description}
  └─ Fallback: Jina Reader (r.jina.ai/{url})
     │
     ▼
node_gatekeeper (Groq llama-3.1-8b, temp=0)
  ├─ Inputs: job text (5000 chars) + user CV snippet (800 chars) + config
  ├─ One-shot: extract job facts + score 3 dimensions + compute verdict
  ├─ match_score 1-10 → verdict: strong(7-10)/good(5-6)/weak(3-4)/reject(1-2)
  └─ matched_techs = job skills ∩ (user CV + configured stack)
     │
     ├─── reject → END (URL marked seen with 7-day TTL)
     ├─── weak → node_persistence (no Gemini calls, saves API quota)
     └─── strong/good ──────────────────────────────┐
                                                     ▼
                                             node_strategist (Gemini 1.5 Flash)
                                               ├─ Selects best CV from uploaded files
                                               ├─ Validates CV ID exists
                                               └─ Loads CV text for outreach
                                                     │
                                                     ▼
                                             node_recon_outreach (Gemini 1.5 Flash)
                                               ├─ Tavily: search LinkedIn for CTO/founder/EM
                                               ├─ Draft DM using matched_techs (not generic stack)
                                               └─ DM ≤ 300 chars enforced by Pydantic
                                                     │
                                                     ▼
                                             node_persistence (SQLite)
                                               ├─ INSERT into leads table
                                               ├─ Stores: score, verdict, matched techs, DM
                                               └─ URL marked seen with verdict-based TTL
```

---

## 4. Technology Stack

### Backend

| Component | Technology | Why |
|-----------|------------|-----|
| Web framework | **FastAPI 0.109+** | Async-native, automatic OpenAPI docs, Pydantic validation |
| AI pipeline | **LangGraph 0.0.55+** | Stateful graph execution with conditional routing |
| LLM — Gatekeeper | **Groq llama-3.1-8b-instant** | Free tier, fastest inference (~0.3s), adequate for scoring |
| LLM — Strategist/DM | **Google Gemini 1.5 Flash** | 1500 req/day free, better reasoning for outreach copy |
| LLM orchestration | **LangChain (groq + google-genai)** | `with_structured_output()` for Pydantic schema enforcement |
| Job discovery | **Tavily API** | Search API that bypasses bot protection on Naukri/Wellfound |
| Browser automation | **Playwright + playwright-stealth** | Headless Chromium with anti-fingerprinting for LinkedIn |
| HTTP client | **httpx** | Async HTTP for RemoteOK, Adzuna, Jina Reader |
| Database | **SQLite (stdlib)** | No server, WAL mode, sufficient for self-hosted single-user |
| CV parsing | **pdfplumber + python-docx** | PDF and DOCX text extraction |
| Config | **python-dotenv + Pydantic** | Type-safe config with runtime reloading |
| Rate limiting | **slowapi** | IP-based rate limits on expensive endpoints |

### Frontend

| Component | Technology | Why |
|-----------|------------|-----|
| Framework | **React 18 + Vite** | Fast HMR, TypeScript support |
| Styling | **Tailwind CSS** | Utility-first, no component library dependency |
| Server state | **TanStack Query v5** | Caching, polling, optimistic updates |
| Client state | **Zustand** | Lightweight, minimal boilerplate |
| HTTP | **Axios** | Interceptors, consistent error handling |
| Icons | **lucide-react** | Consistent, tree-shakeable icon set |

---

## 5. Backend Deep Dive

### 5.1 FastAPI Application Layer

`backend/main.py` is the entrypoint. It serves 14 HTTP routes:

```
GET  /health                   — liveness probe
GET  /api/settings             — return AppConfig as JSON
PUT  /api/settings             — update and persist AppConfig
GET  /api/cvs                  — list uploaded CVs with metadata
POST /api/cvs/upload           — multipart upload (slot 0/1/2, PDF/DOCX, ≤5 MB)
DEL  /api/cvs/{cv_id}          — remove CV files from disk + config
POST /api/trigger              — run single URL through pipeline (rate: 10/min)
GET  /api/leads                — paginated leads (?status=, ?company=, ?page=)
POST /api/leads/approve        — set lead status to "Approved"
PUT  /api/leads/{id}/dm        — persist user-edited DM draft to DB
POST /api/discover             — trigger 8-platform discovery (background task)
GET  /api/discover/status      — real-time discovery progress + logs
GET  /api/logs                 — recent error events
GET  /docs                     — auto-generated OpenAPI/Swagger UI
```

**Startup lifecycle** (`lifespan` context manager):
```python
@asynccontextmanager
async def lifespan(app: FastAPI):
    init_db()          # create tables, run migrations, prune stale seen_urls
    yield
    await close_browser()  # graceful Playwright shutdown
```

**CORS**: Restricted to `CORS_ORIGIN` env var (default `http://localhost:3000`). Not a wildcard `*` — this prevents CSRF attacks from malicious pages.

**CV upload** uses streaming reads to enforce 5 MB limit *before* allocating memory:
```python
async for chunk in file:
    total += len(chunk)
    if total > 5 * 1024 * 1024:
        raise HTTPException(400, "File too large. Maximum 5 MB.")
    chunks.append(chunk)
```

---

### 5.2 LangGraph Pipeline

LangGraph is a library built on top of LangChain that lets you define AI workflows as directed graphs with conditional edges. Each node is an async Python function that receives the full `PipelineState` dict and returns an updated version.

**Why LangGraph over plain functions?**
- Built-in state propagation — each node only needs to return the fields it changes
- Conditional routing — `add_conditional_edges` replaces if/else chains
- Graph visualisation support
- Checkpointing (for future retry logic)

**`PipelineState` TypedDict** (all fields carried throughout):
```python
class PipelineState(TypedDict):
    job_url: str
    raw_html: str
    extracted_job: dict          # {title, company, description}
    is_match: bool
    rejection_reason: str
    core_technologies: list[str] # all skills mentioned in job
    selected_cv_id: str
    target_persona: dict         # {name, designation, linkedin_url}
    dm_draft: str
    logs: list[str]
    pre_fetched_title: str       # Tavily title from discovery phase
    pre_fetched_content: str     # Tavily snippet — skips Playwright if present
    cv_text: str                 # extracted CV text, set by node_strategist
    match_score: int             # 1–10 composite score
    match_verdict: str           # "strong" | "good" | "weak" | "reject"
    matched_techs: list[str]     # job skills ∩ user CV+stack
    job_structured: dict         # {experience_years, role_level, work_mode, skills}
```

---

### 5.3 Node 1 — Scraper

`node_scrape` is responsible for getting the full job description text from a URL. It has three strategies in priority order:

**Strategy 1: Pre-fetched content (fast path)**
During discovery, Tavily already fetches a snippet (200–1000 chars) for each search result. For bot-protected sites like Naukri and Wellfound, this snippet is stored as `pre_fetched_content` in the initial state. If this field is non-empty, the Playwright browser is skipped entirely — the gatekeeper evaluates based on the Tavily snippet.

```python
if state.get("pre_fetched_content"):
    title, company = _parse_tavily_title(raw_title, url)
    description = state["pre_fetched_content"]
    return {...}  # skip Playwright
```

**Site-specific title parsing** is needed because different platforms format titles differently:
- Naukri: `"Role - City - Company - X to Y years"` → extract parts[0] and parts[2]
- Wellfound: `"Role at Company - Wellfound"` → split on " at "
- LinkedIn: Already formatted as `"Role at Company - LinkedIn"` during discovery

**Strategy 2: Playwright (persistent browser singleton)**
For LinkedIn job pages (which block Tavily content fetching), a headless Chromium browser is used. The browser is a **module-level singleton** — launched once when first needed and reused across all pipeline calls:

```python
_pw_browser: Browser | None = None
_pw_lock = asyncio.Lock()

async def _get_browser() -> Browser:
    async with _pw_lock:
        if _pw_browser and _pw_browser.is_connected():
            return _pw_browser
        # launch fresh Chromium
        ...
```

This eliminates the 3–5 second browser startup cost per job. Only a lightweight browser **context** is created per job (takes ~200ms) and closed after.

**playwright-stealth** applies 15+ patches to the browser context to defeat bot detection:
- Removes `navigator.webdriver` flag
- Randomises canvas fingerprint
- Patches `window.chrome` object
- Hides automation-related properties

**Single DOM evaluation**: All three fields (title, company, description) are extracted in one `page.evaluate()` call to minimise async round-trips:

```javascript
() => {
    const first = (sels, maxLen) => { /* try selectors in order */ };
    return {
        title:   first(titleSels)       || document.title...,
        company: first(companySels, 120) || 'Unknown Company',
        description: (first(descSels) || document.body.innerText).slice(0, 5000),
    };
}
```

**Strategy 3: Jina Reader fallback**
If Playwright fails (timeout, bot wall, error), the system falls back to `https://r.jina.ai/{url}`, which is a free web reader that returns markdown text.

Jina redirect detection — Naukri redirects expired listings to its homepage, and Jina faithfully fetches that homepage. This would give junk data. The fix: check the first 300 chars of Jina's response for `"Title:"` — if absent, the page was redirected:

```python
if "Title:" not in text[:300]:
    return None  # redirect detected — bail out
```

---

### 5.4 Node 2 — Gatekeeper

This is the most technically interesting node. It uses **Groq's llama-3.1-8b-instant** to score jobs across three dimensions in a single structured output call.

**Why Groq over OpenAI for gatekeeper?**
- Groq offers a free tier with ~30 req/minute
- Inference speed is ~10x faster than GPT-3.5 (50–100 ms vs 800–1200 ms)
- 8B parameter model is sufficient for the structured extraction + scoring task
- The pipeline processes many jobs; cost and speed matter

**Why structured output (`with_structured_output`)?**
LangChain's `with_structured_output` instructs the LLM to call a tool named after the Pydantic schema. The tool parameters match the schema fields. This forces the model to return JSON that exactly matches the schema — no string parsing, no hallucinated field names.

**The `GatekeeperEval` schema** (combined extraction + scoring in one call):
```python
class JobStructured(BaseModel):
    experience_years_required: int     # -1 if not stated
    role_level: Literal["junior", "mid", "senior", "not_specified"]
    required_skills: List[str]         # every tech/framework mentioned
    work_mode: Literal["remote", "hybrid", "onsite", "not_specified"]

class GatekeeperEval(BaseModel):
    job_structured: JobStructured      # extracted facts
    experience_fit: int                # 1–10, weight 0.25
    tech_overlap: int                  # 1–10, weight 0.35
    role_relevance: int                # 1–10, weight 0.40
    match_score: int                   # weighted composite
    match_verdict: Literal["strong", "good", "weak", "reject"]
    is_match: bool
    reason: str
    tech_stack: List[str]              # alias of required_skills, backward compat
```

**`_compute_matched_techs`** runs client-side (no LLM cost) after the gatekeeper returns:
```python
def _compute_matched_techs(required_skills, configured_stack, cv_text) -> list[str]:
    pool = {t.lower() for t in configured_stack}
    cv_lower = cv_text.lower()
    return [s for s in required_skills if s.lower() in pool or s.lower() in cv_lower]
```

This produces the exact list of skills that both the job requires AND the candidate has. This list flows into the DM writer for targeted outreach.

**Groq `tool_use_failed` recovery**: Groq sometimes rejects the structured output call with a `tool_use_failed` error but embeds the actual generated JSON in a `failed_generation` field of the error string. A regex extraction recovers this:

```python
m = re.search(r"'failed_generation':\s*'(.*?)'(?:,|\})", err_str, re.DOTALL)
if m:
    raw = m.group(1).replace("\\'", "'").replace('\\"', '"')
    raw = re.sub(r"^<function=\w+>\s*", "", raw.strip())
    data = json.loads(raw)
    # recovered successfully
```

This alone increased match count from ~9 to 30+ in early testing.

---

### 5.5 Node 3 — CV Strategist

`node_strategist` uses **Google Gemini 1.5 Flash** to select which uploaded CV best matches the job.

**Why Gemini for strategist and not Groq?**
- Gemini has better multi-step reasoning for the "which CV profile fits this job" task
- The 1500 req/day free tier is sufficient for this less-frequent call
- Gemini handles nuanced comparisons better than 8B models

**The strategist's job:**
1. Receive job title, identified tech stack, job description
2. Look at the user's CV labels (e.g., "Frontend Engineer", "AI Developer", "Full-Stack MERN")
3. Return the ID of the CV that best matches

**Validation of CV ID**: The LLM can hallucinate a CV ID that doesn't exist. The code validates before using it:
```python
valid_ids = {c.id for c in active_cvs}
chosen_id = result.selected_cv if result.selected_cv in valid_ids else fallback_cv_id
```

---

### 5.6 Node 4 — Recon + Outreach Writer

Two steps happen in this node:

**Step 1: LinkedIn Recon**
Tavily searches for the hiring manager at the company:
```python
query = f'{company} (founder OR CTO OR "engineering manager" OR "hiring manager") site:linkedin.com/in'
raw = await asyncio.to_thread(tavily.search, query, max_results=5)
```

Note: `asyncio.to_thread()` is critical here. `TavilyClient.search()` is synchronous blocking — calling it directly in an async function would stall the event loop during the entire HTTP request. `to_thread` offloads it to a thread pool.

**Step 2: DM Generation**
The outreach prompt uses `matched_techs` (not the full job tech stack) so the DM references skills the candidate *actually has*:

```
Matched technologies (candidate skills the job requires): React, FastAPI, Python
```

This produces DMs like: *"Hi [Name], your role at [Company] caught my attention — React + FastAPI is exactly my stack. I've built..."* rather than generic templates.

**300-character constraint**: The `dm_draft` field in `ReconOutreach` has `max_length=300` in Pydantic, and the prompt explicitly instructs the LLM to count. The node also truncates to 300 chars as a hard safety net:
```python
dm = result.dm_draft[:300]
```

---

### 5.7 Node 5 — Persistence

Writes the lead to SQLite. Key design decisions:

**Status label from verdict:**
```python
_STATUS = {"strong": "Awaiting Review", "good": "Good Match", "weak": "Weak Match"}
status = _STATUS.get(verdict, "Awaiting Review")
```

This means the user sees three distinct categories in the dashboard filter, making triage intuitive.

**Weak match path**: When verdict is "weak", the graph routes directly to persistence, bypassing Nodes 3 and 4 entirely. The lead is saved with empty `dm_draft` and `target_persona` — the user sees the job exists but no DM was drafted (since a weak match doesn't warrant spending Gemini API quota on outreach).

---

### 5.8 Graph Routing Logic

```python
def _route_gatekeeper(state: PipelineState) -> str:
    verdict = state.get("match_verdict", "")
    if verdict in ("strong", "good"):
        return "node_strategist"    # full pipeline
    if verdict == "weak":
        return "node_persistence"   # save without outreach
    return END                      # reject — drop
```

**Why separate "good" from "strong" at the routing level?**
They both go through the full pipeline — the only difference is the `status` label written by `node_persistence`. This design means "good" matches still get personalised DMs, which the user can promote to "Awaiting Review" by approving them.

---

## 6. Discovery Layer — 8 Job Sources

### 6.1 LinkedIn Scraper

**Mechanism**: Playwright Chromium browsing public job search pages (no login required).

**URL construction**: `cities × top_3_techs + top_2_remote` — deliberately capped to avoid 10+ minute runs:
```python
top_techs = config.tech_stack[:3]
for city in config.cities:
    for tech in top_techs:
        urls.append(_BASE_URL.format(kw=kw, loc=loc))
# Plus top 2 techs × Remote India
```

**7-day filter**: `f_TPR=r604800` in the LinkedIn URL filters for jobs posted in the last 604,800 seconds (7 days). `sortBy=DD` sorts newest first.

**Card extraction** from DOM:
```javascript
const cards = document.querySelectorAll('.base-card');
return Array.from(cards).map(card => ({
    href: card.querySelector('a[href*="/jobs/view/"]').href,
    title: card.querySelector('.base-search-card__title, h3').textContent,
    company: card.querySelector('.base-search-card__subtitle, h4').textContent,
    location: card.querySelector('.job-search-card__location').textContent,
}));
```

**Important**: LinkedIn jobs do NOT get a snippet — `"snippet": ""` is deliberately set so `node_scrape` falls through to Playwright and fetches the real job page. Earlier versions set a placeholder snippet which caused the gatekeeper to evaluate based on 4 lines of placeholder text.

**Cookie persistence**: After each run, cookies are saved to `backend/cookies/linkedin.json`. Subsequent runs load these cookies, maintaining session state and reducing bot detection.

### 6.2 Naukri (Tavily)

**Why not Playwright for Naukri?** Naukri.com returns 403 Access Denied to all headless browsers, including playwright-stealth. Tavily's search API indexes Naukri without triggering bot detection because it appears as organic Google-like search traffic.

**Query design** (broadened from original exact-phrase approach):
```python
f"{tech.lower()} developer {exp} years {city_lower} site:naukri.com"
f"{tech.lower()} jobs fresher {city_lower} site:naukri.com"
f"software developer fresher {city_lower} site:naukri.com"
```

The original design used exact quoted phrases like `"react" "0 to 2"` which almost never appear verbatim in job listings, resulting in near-zero matches.

**Job URL validation**: Naukri individual job listings end with a numeric ID of ≥8 digits:
```python
def _is_naukri_job(url: str) -> bool:
    tail = url.split("-")[-1].split("?")[0]
    return tail.isdigit() and len(tail) >= 8
```

This filters out Naukri category pages, company pages, and search result pages.

**Recency**: `days=7` passed to Tavily filters results to the last 7 days.

### 6.3 Wellfound (Tavily)

Wellfound (formerly AngelList Talent) is behind Cloudflare — all Playwright, Scrapling, and direct HTTP attempts return bot-detection pages. Tavily is the only viable approach.

**URL validation**: Only `/jobs/` paths are accepted — not `/role/l/` (listing pages with no company name) or `/companies/`:
```python
def _is_wellfound_job(url: str) -> bool:
    return "wellfound.com" in url and "/jobs/" in url
```

### 6.4 RemoteOK (Free API)

RemoteOK provides a completely free, keyless REST API at `https://remoteok.com/api?tags={tag}`.

**Tag mapping**: User's tech stack items are mapped to RemoteOK's tag vocabulary:
```python
_TAG_MAP = {
    "react": "react", "fastapi": "python", "agentic ai": "ai",
    "docker": "docker", "golang": "golang", "nextjs": "nextjs",
    "aws": "aws", "django": "django", ...
}
```

**7-day filter**: RemoteOK returns an `epoch` timestamp per job. The filter:
```python
_ONE_WEEK_SECS = 7 * 24 * 3600
if epoch and (now - epoch) > _ONE_WEEK_SECS:
    continue
```

**Rate policy**: RemoteOK's terms require a 1-second delay between requests. `await asyncio.sleep(1.0)` is added after each tag request.

**API quirk**: The first element in the JSON array is always a legal notice object (not a job). It's skipped:
```python
if isinstance(jobs[0], dict) and "legal" in jobs[0]:
    jobs = jobs[1:]
```

### 6.5 Y Combinator Work at a Startup (Tavily)

`site:workatastartup.com` via Tavily. YC-backed startups often post exclusively here before listing elsewhere.

**Critical filter fix**: The original code accepted both `/jobs/` and `/companies/` URLs. Company profile pages are not job listings. The fix:
```python
def _is_yc_job(url: str) -> bool:
    return "workatastartup.com" in url and "/jobs/" in url  # no /companies/
```

### 6.6 Adzuna India (Free API)

Adzuna provides a free API tier. Requires `ADZUNA_APP_ID` and `ADZUNA_APP_KEY` environment variables — skips gracefully if absent.

**Pagination**: Adzuna returns 10 results per page. The original implementation only fetched page 1, missing 40% of available results. Fixed with a 3-page loop:
```python
for page_num in range(1, 4):
    r = await client.get(_BASE_URL.format(page=page_num), params={...})
    if not data.get("results"):
        break  # no more pages
```

**City mapping**: Adzuna uses different spellings — "Gurugram" must be sent as "Gurgaon":
```python
_CITY_MAP = {"Gurugram": "Gurgaon", "Bangalore": "Bangalore", ...}
```

### 6.7 Indeed India (Tavily)

`site:indeed.co.in` via Tavily. URL filter requires `/viewjob` in the path (individual listings only):
```python
def _is_indeed_job(url: str) -> bool:
    return "indeed.co.in" in url and "/viewjob" in url
```

### 6.8 Internshala (Tavily)

The largest India-specific internship + fresher job platform. Queries target both `/jobs/` and `/internships/` paths since both are relevant to freshers.

### 6.9 Discovery Runner Orchestration

`backend/discovery/runner.py` coordinates all 8 scrapers and the pipeline.

**Parallel scraping** with `asyncio.gather`:
```python
results = await asyncio.gather(
    scrape_linkedin(...),
    scrape_naukri(...),
    scrape_wellfound(...),
    scrape_remoteok(...),
    scrape_ycombinator(...),
    scrape_adzuna(...),
    scrape_indeed(...),
    scrape_internshala(...),
    return_exceptions=True,
)
```

`return_exceptions=True` means one scraper failing (e.g., Adzuna keys not set) doesn't crash all others.

**URL normalisation** before deduplication:
```python
from url_utils import normalize_url
# strips: utm_source, utm_medium, utm_campaign, trk, ref, refId, lcylid, src
```

Without this, `linkedin.com/jobs/view/123?utm_source=discover` and `linkedin.com/jobs/view/123?utm_medium=email` would be treated as different jobs.

**Snippet enrichment** for short Tavily results:
```python
if len(job.get("snippet", "")) < 300 and "linkedin.com" not in url:
    result = await asyncio.to_thread(client.get_content, url)
    # replaces short snippet with up to 1000 chars of actual content
```

This gives the gatekeeper more context before it has to decide. LinkedIn is excluded because Tavily's content fetcher would get blocked.

**Recency-first ordering**: Jobs with longer snippets (from Tavily, indicating fresher content) are sorted first so the user sees results sooner:
```python
new_jobs.sort(key=lambda j: len(j.get("snippet", "")), reverse=True)
```

**Parallel pipeline processing**: `asyncio.Semaphore(8)` allows 8 jobs to run through the LangGraph pipeline concurrently:
```python
_PROCESS_SEM = asyncio.Semaphore(8)

tasks = [asyncio.create_task(_process_one(job, ...)) for job in new_jobs]
await asyncio.gather(*tasks, return_exceptions=True)
```

This reduces processing time from `N jobs × avg_time` to `ceil(N/8) × avg_time`. For 137 jobs at ~4s each: sequential = 548s (9 min); parallel = ~70s.

---

## 7. Multi-Dimensional AI Matching System

### 7.1 The Problem with Binary Matching

The original gatekeeper returned a single `is_match: bool`. This caused two major problems:

1. **No middle ground**: A job that's 70% relevant gets dropped the same as an irrelevant HR role. The user misses potentially good opportunities.
2. **Permanent rejection**: When a job is rejected, it gets marked as "seen" and never re-evaluated — even if the user updates their tech stack or the gatekeeper prompt improves.
3. **No visibility**: The user can't see *why* a job was rejected or *how good* an accepted match is.

### 7.2 Three-Dimensional Scoring

The new system scores three dimensions independently:

**Dimension 1: `experience_fit` (weight 25%)**

| Score | Condition |
|-------|-----------|
| 10 | Explicitly says "fresher", "0-1 yr", "0-2 yrs", "entry level", or no requirement |
| 7 | Requirement is ambiguous or within candidate's max years |
| 4 | Requires 3 years but candidate is "Fresher (0-1 yr)" |
| 1 | Explicitly requires 4+ years OR is Senior/Lead/Principal/Architect/Manager |

**Dimension 2: `tech_overlap` (weight 35%)**

Compares job's `required_skills` against the candidate's configured tech stack AND CV text:

| Score | Overlap |
|-------|---------|
| 10 | 70%+ of required skills matched |
| 7 | 40–69% matched |
| 4 | 10–39% matched |
| 1 | 0–9% matched |

**Dimension 3: `role_relevance` (weight 40%)**

| Score | Role type |
|-------|-----------|
| 10 | Software engineering, full-stack, backend, frontend, AI/ML, data |
| 7 | DevOps, QA automation, technical product with heavy coding |
| 4 | Technical writing, IT support, non-coding technical |
| 1 | Sales, HR, operations, customer support |

`match_score = round(role_relevance × 0.40 + tech_overlap × 0.35 + experience_fit × 0.25)`

### 7.3 CV-Aware Matching

Before scoring, the gatekeeper receives the first 800 characters of the user's primary CV:

```
CANDIDATE CV EXCERPT (first 800 chars):
[actual CV text here — skills, experience, projects]
```

This means `tech_overlap` is scored against *actual skills from the CV*, not just the configured tech stack. A user who wrote "Node.js" in their CV but has "MERN" in their tech stack config will get credit for Node.js skills when the gatekeeper sees a Node.js job.

### 7.4 Verdict Tiers and Routing

| Score | Verdict | Pipeline route | DB status |
|-------|---------|----------------|-----------|
| 7–10 | `strong` | Strategist → Outreach → Persist | Awaiting Review |
| 5–6 | `good` | Strategist → Outreach → Persist | Good Match |
| 3–4 | `weak` | → Persist (skip Gemini) | Weak Match |
| 1–2 | `reject` | → END | Not saved |

The `weak` tier is particularly important: it saves leads that might warrant a second look while not wasting Gemini API quota on outreach that probably won't be sent.

### 7.5 Gatekeeper Prompt Engineering

The prompt is structured as a **7-step instruction sequence** with explicit numeric anchors:

```
STEP 1 — EXTRACT job facts into job_structured
STEP 2 — SCORE three dimensions independently (each 1–10)
  [explicit rubric per score per dimension]
STEP 3 — COMPUTE match_score: round(rel×0.40 + tech×0.35 + exp×0.25)
STEP 4 — ASSIGN match_verdict: 7–10→strong, 5–6→good, 3–4→weak, 1–2→reject
STEP 5 — SET is_match = true if verdict ≠ "reject"
STEP 6 — COPY required_skills to tech_stack field
STEP 7 — Write reason: one sentence
```

**Key prompt engineering principles used:**

1. **Explicit numeric anchors**: Not just "10 = good match". The prompt gives exact score points for exact conditions (e.g., "10 = 70%+ of required skills matched"). This removes ambiguity and makes the model's scoring consistent.

2. **Structured multi-step reasoning**: Asking the model to score dimensions *before* computing the composite prevents anchoring bias — if you ask for the overall verdict first, subsequent dimension scores will be rationalised to support it.

3. **No prose output**: "Return ONLY valid JSON matching the schema. No prose outside the JSON." This is necessary for `with_structured_output` to reliably parse the response.

4. **Benefit of the doubt on experience**: "Use -1 if not explicitly mentioned." Defaults toward inclusion rather than exclusion.

---

## 8. Data Layer — SQLite with Smart TTL

### 8.1 Schema Design

```sql
CREATE TABLE seen_urls (
    url       TEXT PRIMARY KEY,
    added_at  TEXT DEFAULT (strftime('%Y-%m-%dT%H:%M:%S','now')),
    source    TEXT DEFAULT 'unknown',   -- linkedin/naukri/wellfound/etc.
    title     TEXT DEFAULT '',
    verdict   TEXT DEFAULT ''           -- pipeline outcome
);

CREATE TABLE leads (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    company         TEXT,
    role            TEXT,
    job_url         TEXT,
    target_name     TEXT,
    target_linkedin TEXT,
    tech_stack      TEXT,               -- comma-separated required skills
    cv_id           TEXT,               -- cv_0, cv_1, cv_2
    dm_draft        TEXT,               -- AI-generated DM
    dm_edited       TEXT DEFAULT '',    -- user-modified version, persists refresh
    status          TEXT DEFAULT 'Awaiting Review',
    match_score     INTEGER DEFAULT 0,  -- 1–10
    match_verdict   TEXT DEFAULT '',    -- strong/good/weak/reject
    date_added      TEXT,
    updated_at      TEXT
);
```

**Why SQLite over PostgreSQL?**
This is a single-user self-hosted tool. SQLite with WAL mode handles concurrent reads (dashboard polling) and writes (pipeline runs) gracefully. No server to run, no connection pooling, no credentials. The entire database is a single file that's trivially backed up.

### 8.2 Verdict-Aware URL Expiry

This is one of the most important design decisions in the system. The original implementation marked ALL processed URLs as "seen" permanently — both matches and rejections. This caused a critical bug: after a few runs, the pipeline would find 137 URLs but report 0 new, silently doing nothing.

The fix introduces **different TTLs based on outcome**:

```python
def prune_seen_urls() -> None:
    with get_db() as conn:
        conn.execute("""
            DELETE FROM seen_urls WHERE
            (verdict IN ('strong','good','weak') AND added_at < datetime('now','-30 days'))
            OR
            (verdict NOT IN ('strong','good','weak') AND added_at < datetime('now','-7 days'))
        """)
```

And `is_seen()` applies the same TTL logic when checking:
```python
def is_seen(url: str) -> bool:
    row = conn.execute("""
        SELECT 1 FROM seen_urls WHERE url=?
        AND (
            (verdict IN ('strong','good','weak') AND added_at > datetime('now','-30 days'))
            OR
            (verdict NOT IN ('strong','good','weak') AND added_at > datetime('now','-7 days'))
        )
    """, (url,)).fetchone()
    return row is not None
```

**The consequence**: A job that was rejected today will automatically re-enter the pipeline in 7 days. If the user updates their tech stack, uploads a new CV, or the gatekeeper prompt improves, those previously-rejected jobs get a second chance. Matched jobs are kept for 30 days to avoid re-processing them (they're already saved as leads).

### 8.3 Atomic Writes and WAL Mode

```python
conn.execute("PRAGMA journal_mode=WAL")
conn.execute("PRAGMA synchronous=NORMAL")
```

**WAL (Write-Ahead Log) mode** allows concurrent readers while a write is in progress. This is essential because:
- The frontend polls `/api/leads` every 8 seconds
- The pipeline writes to `leads` as jobs are processed
- Without WAL, a read could block a write or return a corrupted state

**Context manager pattern** ensures atomicity:
```python
@contextmanager
def get_db():
    conn = sqlite3.connect(str(DB_PATH), check_same_thread=False)
    try:
        yield conn
        conn.commit()       # commit only if no exception
    except Exception:
        conn.rollback()     # rollback on any error
        raise
    finally:
        conn.close()
```

---

## 9. Key Engineering Challenges and Solutions

### 9.1 Bot Detection and Anti-Scraping

**Problem**: Three of the eight job sources (Wellfound, Naukri, LinkedIn) actively block automated access.

| Site | Protection | Solution |
|------|-----------|----------|
| Wellfound | Cloudflare challenge | Tavily API (search-engine approach) |
| Naukri | IP-based 403 | Tavily API |
| LinkedIn | Rate limiting, login walls | playwright-stealth + cookie persistence + 4-8s delays |

**playwright-stealth patches**:
- `navigator.webdriver` → undefined
- `window.chrome` → populated with mock Chrome object
- `navigator.plugins.length` → 3 (not 0 as in headless mode)
- Canvas fingerprint → randomised
- WebGL renderer → randomised
- `navigator.languages` → `['en-US', 'en']`
- Audio context → slightly randomised values

**Human-like behaviour**:
```python
async def human_scroll(page: Page) -> None:
    steps = random.randint(3, 6)
    for _ in range(steps):
        await page.evaluate("window.scrollBy(0, window.innerHeight * 0.6)")
        await asyncio.sleep(random.uniform(0.4, 1.2))
```

### 9.2 Groq `tool_use_failed` Recovery

Groq's llama-3.1-8b-instant occasionally raises a `tool_use_failed` error when the model generates a response in an older function-call format. The actual answer is embedded in the error string as `failed_generation`.

**Without the fix**: every `tool_use_failed` resulted in a rejected job. In early runs, this was happening for 40–50% of jobs, reducing match count from ~30 to ~9.

**The recovery**:
```python
if "tool_use_failed" in err_str and "failed_generation" in err_str:
    m = re.search(r"'failed_generation':\s*'(.*?)'(?:,|\})", err_str, re.DOTALL)
    if m:
        raw = m.group(1).replace("\\'", "'").replace('\\"', '"')
        raw = re.sub(r"^<function=\w+>\s*", "", raw.strip())
        data = json.loads(raw)
        # successfully recovered verdict and scores
```

**Impact**: Match count increased from 9 → 30+ after implementing this recovery.

### 9.3 Async Key Rotation

The `KeyPool` class manages multiple API keys for each provider and rotates to the next key when a rate limit is hit.

```python
class KeyPool:
    def __init__(self, env_prefix: str) -> None:
        # loads GROQ_API_KEY, GROQ_API_KEY_1, ..., GROQ_API_KEY_9
        self._lock = asyncio.Lock()  # prevents concurrent rotation corruption

    async def rotate(self) -> str:
        async with self._lock:
            self._idx = (self._idx + 1) % len(self._keys)
            return self._keys[self._idx]
```

**Critical bug fixed**: Without the `asyncio.Lock`, two concurrent coroutines hitting rate limits simultaneously could both read `_idx = 0`, compute the next index as 1, and both set `_idx = 1`. This means the rotation doesn't actually advance — the pipeline keeps retrying the same rate-limited key. The lock makes `rotate()` an atomic read-modify-write operation.

**Rate limit detection** covers all common error messages:
```python
_RATE_LIMIT_MARKERS = (
    "429", "rate limit", "rate_limit", "quota", "exhausted",
    "too many requests", "resource_exhausted", "tokens per", "requests per",
)
```

### 9.4 Playwright Browser Singleton

**Problem**: Creating a new Playwright browser per job adds 3–5 seconds of startup overhead. For 137 jobs, this is 7–11 minutes of pure startup time — before any actual work happens.

**Solution**: Module-level singleton with health check:
```python
_pw_browser: Browser | None = None
_pw_lock = asyncio.Lock()

async def _get_browser() -> Browser:
    async with _pw_lock:
        if _pw_browser and _pw_browser.is_connected():
            return _pw_browser
        # launch only when needed or after crash
        _pw_browser = await _pw_instance.chromium.launch(...)
        return _pw_browser
```

**What's still per-job**: A new browser **context** (like a private browsing window) is created and destroyed per job. This provides isolation (cookies, storage, fingerprint) without the startup cost. Creating a context takes ~200ms vs ~4000ms for a full browser launch.

**Graceful shutdown**: Registered via FastAPI lifespan to close cleanly on server stop:
```python
@asynccontextmanager
async def lifespan(app):
    init_db()
    yield
    await close_browser()  # calls _pw_browser.close() + _pw_instance.stop()
```

### 9.5 URL Normalisation and Deduplication

**Problem**: The same LinkedIn job appears with different query parameters from different search queries:
- `linkedin.com/jobs/view/123?utm_source=discover&trk=abc`
- `linkedin.com/jobs/view/123?utm_medium=email`
- `linkedin.com/jobs/view/123`

All three refer to the same job. Without normalisation, each would be processed separately, tripling API calls and creating duplicate leads.

**Solution** (`backend/url_utils.py`):
```python
_STRIP_PARAMS = {
    "utm_source", "utm_medium", "utm_campaign", "utm_content", "utm_term",
    "ref", "refId", "trk", "src", "lcylid", "position",
}

def normalize_url(url: str) -> str:
    p = urlparse(url.strip())
    qs = [(k, v) for k, v in parse_qsl(p.query) if k not in _STRIP_PARAMS]
    return urlunparse(p._replace(query=urlencode(qs), fragment=""))
```

Applied at three points:
1. When scrapers return URLs to the runner
2. When checking `is_seen()` in SQLite
3. When calling `mark_seen()` after processing

### 9.6 Snippet Enrichment

**Problem**: Tavily's search results include a `content` field (snippet), but it's often only 200–300 characters — not enough for the gatekeeper to make a confident scoring decision.

**Solution**: After deduplication, for non-LinkedIn jobs with snippets shorter than 300 chars, the runner fetches fuller content via `TavilyClient.get_content()`:

```python
async def _enrich_snippet(job: dict, tavily_key: str) -> dict:
    if len(job.get("snippet", "")) >= 300:
        return job  # already sufficient
    if "linkedin.com" in job["url"]:
        return job  # LinkedIn blocks Tavily content fetches
    result = await asyncio.to_thread(client.get_content, job["url"])
    content = result.get("content", "")
    if len(content) > len(job.get("snippet", "")):
        return {**job, "snippet": content[:1000]}
    return job
```

Bounded by `asyncio.Semaphore(10)` to avoid overwhelming Tavily's API.

---

## 10. Performance Optimisations

| Optimisation | Before | After | Technique |
|-------------|--------|-------|-----------|
| Browser startup per job | 3–5s × N | ~200ms × N | Persistent singleton |
| DOM extraction | 3 round-trips | 1 round-trip | Merged `page.evaluate()` |
| Pipeline parallelism | Sequential, 1 job/time | 8 concurrent jobs | `asyncio.Semaphore(8)` |
| Tavily calls | Blocking event loop | Non-blocking | `asyncio.to_thread()` |
| seen_urls check | Read full JSON file | Single SQL query | SQLite with index |
| seen_urls write | Full file rewrite per job | Single SQL INSERT | SQLite `INSERT OR IGNORE` |
| Short snippets | Gatekeeper sees 200 chars | 1000 chars | Snippet enrichment step |

**End-to-end timing** for 137-URL discovery run:
- Scraping phase (all 8 platforms, parallel): ~3–5 minutes
- Snippet enrichment (up to 10 concurrent): ~30 seconds
- Pipeline processing (137 jobs, 8 concurrent): ~70 seconds
- **Total**: ~5–7 minutes (vs ~20+ minutes sequential)

---

## 11. Configuration and Settings System

`backend/config.py` implements a runtime-reloadable configuration system.

```python
class AppConfig(BaseModel):
    experience_label: str = "Junior (0-2 yrs)"
    experience_max_years: int = 2
    cities: list[str] = ["Bangalore"]
    tech_stack: list[str] = DEFAULT_TECH_STACK
    cvs: list[CVMeta] = []
    config_version: int = 1
```

**mtime-based cache invalidation**: The config is cached in memory to avoid re-reading the file on every pipeline call. But when the user saves settings via the UI, the file changes. On the next pipeline call, the modified time is checked:

```python
mtime = CONFIG_PATH.stat().st_mtime
if _cached_config is None or mtime != _cached_mtime:
    data = json.loads(CONFIG_PATH.read_text())
    _cached_config = AppConfig(**data)
    _cached_mtime = mtime
```

This means settings changes take effect on the next discovery run — no server restart needed.

**Atomic writes** prevent partial config reads:
```python
def save_config(config: AppConfig) -> None:
    tmp = CONFIG_PATH.with_suffix(".json.tmp")
    tmp.write_text(config.model_dump_json(indent=2))
    tmp.replace(CONFIG_PATH)  # atomic rename
```

**Pydantic validators** enforce data integrity:
```python
@field_validator("experience_max_years")
def exp_years_positive(cls, v): ...

@field_validator("cities")
def cities_not_empty(cls, v): ...

@field_validator("tech_stack")
def tech_stack_valid(cls, v):
    return [t.strip() for t in v if t.strip()]
```

---

## 12. CV Upload and Text Extraction

`backend/cv_manager.py` handles CV file management.

**File storage layout**:
```
backend/cvs/
  cv_0.pdf       (or .docx) — primary CV file
  cv_0.txt       — extracted plain text sidecar (up to 3000 chars)
  cv_1.pdf       — optional second CV
  cv_1.txt
  cv_2.pdf       — optional third CV
  cv_2.txt
```

**PDF extraction** with `pdfplumber`:
```python
def _extract_pdf(path: Path) -> str:
    with pdfplumber.open(path) as pdf:
        pages = [p.extract_text() or "" for p in pdf.pages]
    return "\n".join(pages).strip()
```

**DOCX extraction** with `python-docx`:
```python
def _extract_docx(path: Path) -> str:
    doc = docx.Document(path)
    return "\n".join(p.text for p in doc.paragraphs if p.text.strip())
```

**Why sidecar `.txt` files?** The gatekeeper reads CV text on every job evaluation. Re-parsing a PDF/DOCX per evaluation would be slow and CPU-intensive. The sidecar approach extracts once at upload time and reads a fast text file at runtime.

**3000-char limit**: CV text is truncated to 3000 chars when storing the sidecar. This is a deliberate balance — enough context for meaningful skill matching (typically 2–3 pages), but not so much that LLM context windows are wasted.

---

## 13. Frontend Architecture

### 13.1 Component Tree

```
App
├── PipelineControls (sticky header)
│   ├── Brand logo (Sparkles icon + gradient text)
│   ├── URL input (glassmorphism style)
│   ├── Run Pipeline button (blue→violet gradient)
│   ├── Discover Jobs button (emerald→teal, pulses while active)
│   ├── Settings gear button
│   └── Discovery progress bar (animated gradient fill)
├── SettingsModal (overlay)
│   ├── Experience range (3-button segmented control)
│   ├── City pills (6 toggles)
│   ├── Tech stack editor (add/remove tags)
│   └── CV upload slots (3 slots, PDF/DOCX)
├── ToastContainer (fixed bottom-right, auto-dismiss)
├── LogViewer (collapsible terminal with syntax colouring)
└── Dashboard
    ├── Filter toolbar (status pills + company search)
    └── LeadCard grid (1–4 columns, responsive)
        └── LeadCard (per lead)
            ├── Score badge (verdict-coloured)
            ├── Role + company + external link
            ├── Tech pills (rotating colours)
            ├── Target persona card
            ├── DM textarea (auto-save on blur)
            ├── Character count progress bar
            ├── Status + CV badge
            └── Approve & Copy DM button (gradient)
```

### 13.2 State Management Strategy

Two separate state systems are used deliberately:

**TanStack Query** — for all server state:
```typescript
const { data, isLoading, error } = useLeads(filters);
```
Handles: caching, background refetching, stale time, polling intervals. The `leads` query polls every 8 seconds — new leads appear automatically during a pipeline run without any manual refresh.

**Zustand** — for client-only UI state:
```typescript
// Pipeline log lines
const { activeLogs, addLog, clearLogs } = usePipelineStore();

// Settings modal open/closed
const { isSettingsOpen, openSettings, closeSettings } = useSettingsStore();

// Toast notifications
const { toasts, addToast, removeToast } = useToastStore();
```

**Why not Redux?** Zustand has no boilerplate, no providers, and no action/reducer pattern. For a single-user tool this simple, it's the right tradeoff.

**Why not React Context for logs?** Context causes all consumers to re-render on every state change. With logs updating multiple times per second during discovery, this would cause significant render churn on the Dashboard and LeadCard components.

### 13.3 Real-Time Log Streaming

The discovery logs are streamed to the `LogViewer` by polling the `/api/discover/status` endpoint every 3 seconds during a run:

```typescript
const prevLogCountRef = useRef(0);

useEffect(() => {
    if (discovering && discStatus?.logs) {
        const newLines = discStatus.logs.slice(prevLogCountRef.current);
        newLines.forEach(addLog);
        prevLogCountRef.current = discStatus.logs.length;
    }
}, [discStatus?.logs, discovering, addLog]);
```

The `prevLogCountRef` tracks how many log lines were last seen, so only new lines are appended (not the full log on every poll).

**Colour-coded log lines** based on content:
```typescript
function colorLine(line: string): string {
    if (l.includes('error') || l.includes('failed')) return 'text-red-400';
    if (l.includes('match') || l.includes('✓'))     return 'text-emerald-400';
    if (l.includes('gatekeeper'))                    return 'text-violet-400';
    if (l.includes('linkedin'))                      return 'text-cyan-400';
    ...
}
```

### 13.4 Visual Design System

The UI uses a custom dark theme on top of Tailwind CSS with no component library dependency.

**Colour palette**:
- Background: `#050810` (deeper than Tailwind's `gray-950`)
- Accent: Blue `#3b82f6` → Violet `#8b5cf6` → Cyan `#22d3ee` gradient
- Strong match: Emerald (`#10b981`)
- Good match: Blue (`#3b82f6`)
- Weak match: Amber (`#f59e0b`)
- Approved: Green (`#22c55e`)

**Ambient glow system** (three fixed divs in App.tsx):
```tsx
<div className="absolute -top-40 -left-40 h-96 w-96 rounded-full bg-blue-600/10 blur-3xl" />
<div className="absolute top-1/3 -right-40 h-96 w-96 rounded-full bg-violet-600/10 blur-3xl" />
<div className="absolute bottom-0 left-1/3 h-64 w-64 rounded-full bg-emerald-600/8 blur-3xl" />
```

**Verdict-based card styling**:
```css
.card-strong {
    border-color: rgba(16, 185, 129, 0.5);
    background: linear-gradient(135deg, rgba(6, 78, 59, 0.15) 0%, rgba(17, 24, 39, 0.95) 60%);
    box-shadow: 0 0 0 1px rgba(16, 185, 129, 0.2), 0 4px 24px rgba(16, 185, 129, 0.08);
}
```

Each verdict tier has its own border colour, background gradient, and box shadow, making triage visual without needing to read the badge.

---

## 14. Security Architecture

### Authentication
The system is designed for single-user self-hosting. There is no authentication layer — security comes from network isolation (runs on localhost only).

### CORS
Explicitly restricted to a single origin:
```python
ALLOWED_ORIGIN = os.getenv("CORS_ORIGIN", "http://localhost:3000")
app.add_middleware(CORSMiddleware, allow_origins=[ALLOWED_ORIGIN], ...)
```

This prevents malicious web pages from making authenticated requests to the API.

### Rate Limiting
`slowapi` provides IP-based rate limiting:
- `/api/trigger`: 10 requests per minute (prevents abuse of expensive LLM pipeline)
- `/api/discover`: No rate limit (uses internal `running` flag as protection)

### File Upload Validation
```python
# Extension check
if suffix not in (".pdf", ".docx"):
    raise HTTPException(400, "Unsupported file type")

# Path traversal prevention (uses only the filename, not any directory component)
# cv_manager.py uses: cv_{slot}.{ext} — never the uploaded filename for storage

# Size limit enforced before memory allocation
async for chunk in file:
    total += len(chunk)
    if total > 5 * 1024 * 1024:
        raise HTTPException(400, "File too large. Maximum 5 MB.")
```

### Secrets Management
All API keys are stored in `.env` (gitignored). The `.env.example` template documents all required variables without containing real values.

### Dependencies in Gitignore
```gitignore
backend/.venv/
backend/config.json    # user settings
backend/cvs/           # uploaded CV files
backend/pipeline.db    # all lead data
backend/seen_urls.json
.env
```

No user data is ever committed to the repository.

---

## 15. Bugs Encountered and Fixes

### Bug 1: Wellfound and Naukri returned 0 matches — "Scraping Failed"

**Cause**: Both sites use strong bot detection. Playwright with stealth still got blocked.

**Fix**: Switched to Tavily for these sites. Tavily uses organic search patterns to fetch content from sites that block direct access. Added site-specific URL filters (`_is_naukri_job`, `_is_wellfound_job`) to ensure only individual job pages are returned.

### Bug 2: "Unknown Company" on all leads

**Cause**: Wellfound's `/role/l/` pages are search result listing pages, not individual job pages. They have no company name in the title. LinkedIn cards stored a placeholder snippet that bypassed Playwright.

**Fix**: Changed Wellfound filter to only accept `/jobs/` URLs. LinkedIn cards now store `"snippet": ""` to force Playwright to fetch the real job page with the actual company name.

### Bug 3: Only 9 matches in first real run (should have been ~30+)

**Cause**: Groq's `tool_use_failed` error was silently dropping valid responses. The LLM generated the correct answer but returned it in an old format that Groq's validator rejected.

**Fix**: Added regex extraction from `failed_generation` field in the error string to recover the actual answer. Match count went from 9 → 30+.

### Bug 4: Discovery found 137 URLs but processed 0 (second run)

**Cause**: The runner was still using `seen_urls.json` (the original file-based approach) even after SQLite migration. All 99 URLs from the first run were in the JSON file, blocking everything.

**Secondary cause**: Even after migrating to SQLite, rejected jobs had no TTL — they were permanently blocked.

**Fix**: Completely removed `seen_urls.json` dependency from runner. Migrated to SQLite `is_seen()` and `mark_seen()` functions with verdict-aware TTL (7 days for rejections, 30 days for matches).

### Bug 5: Second click on "Discover Jobs" throws rate limit error

**Cause**: `@limiter.limit("1/5minutes")` was applied to `/api/discover`, blocking all second clicks for 5 minutes.

**Fix**: Removed the rate limiter from `/api/discover`. The endpoint already has its own protection via `if status.running: return {"status": "already_running"}`.

### Bug 6: LinkedIn URL deduplication creating false duplicates

**Cause**: LinkedIn adds tracking parameters to job URLs (`?utm_source=discover&trk=xyz`). The same job appeared as multiple "different" URLs.

**Fix**: Created `url_utils.py` with `normalize_url()` that strips all known tracking parameters before deduplication and before `is_seen()` checks.

### Bug 7: Key rotation race condition under concurrent load

**Cause**: `KeyPool.rotate()` was a sync method. Two concurrent coroutines hitting rate limits simultaneously both read `_idx = 0` and set `_idx = 1`, effectively not rotating.

**Fix**: Added `asyncio.Lock()` to `KeyPool.__init__` and made `rotate()` async with `async with self._lock`.

---

## 16. Metrics and Results

Based on production runs of the system:

### Discovery Coverage

| Platform | URLs Collected | Notes |
|----------|---------------|-------|
| LinkedIn | 50 | 3 cities × 3 techs + 2 remote |
| Wellfound | 32 | Startup jobs, good India coverage |
| Naukri | 17 | Core India job board |
| YC WaaS | 15 | High-quality startup jobs |
| Internshala | 15 | Fresher-specific |
| RemoteOK | 8 | Remote-only, global |
| **Total** | **137** | Per discovery run |

### Match Quality

| Metric | Value |
|--------|-------|
| Total leads saved | 24 |
| Match rate | 17.5% (24/137) |
| Average match score | 8.0/10 |
| Strong matches (7–10) | 12 (50%) |
| Good matches (5–6) | 3 (12.5%) |
| Weak matches (3–4) | 2 (8.3%) |
| Pre-scoring (empty verdict) | 7 (from earlier runs) |

### API Usage (per discovery run, typical)

| API | Calls | Free tier | Usage |
|-----|-------|-----------|-------|
| Tavily | ~40–60 | 1000/month | ~5% |
| Groq | ~137 | ~14400/day | <1% |
| Gemini | ~15 (matches only) | 1500/day | ~1% |

### Performance (137 URLs)

| Phase | Time |
|-------|------|
| 8-platform parallel scraping | 3–5 min |
| Snippet enrichment (10 concurrent) | ~30 sec |
| Pipeline processing (8 concurrent) | ~70 sec |
| **Total** | **5–7 minutes** |

---

## 17. Lessons Learned

### On AI Pipeline Design

1. **Binary accept/reject gates are fragile.** A 1–10 score with verdict tiers is far more robust — it survives changes in the LLM, the prompt, and the user's requirements.

2. **Prompt rubrics must have numeric anchors.** "Score 1–10" produces inconsistent results. "10 = 70%+ skill overlap, 7 = 40-69%, 4 = 10-39%, 1 = 0-9%" produces consistent ones.

3. **CV text in the gatekeeper beats configured tech stack.** A user who writes "Node.js" in their CV but has "MERN" in their configured stack will get credit for Node.js jobs — this nuance only works if the LLM sees actual CV text, not just the tag list.

4. **Recover from LLM errors before dropping data.** The `tool_use_failed` recovery alone tripled match count. Always check if error messages contain the actual answer before giving up.

5. **`asyncio.to_thread()` for any synchronous API call.** Blocking the event loop with `TavilyClient.search()` stalled the entire pipeline under concurrent load. All blocking I/O must be offloaded.

### On Scraping Architecture

6. **Tavily is underutilised as a scraping tool.** For sites with bot protection, Tavily's `get_content()` works where Playwright fails. It's a universal fallback, not just a search API.

7. **Exact-phrase Tavily queries often return nothing.** `"react" "0 to 2"` almost never appears verbatim in job postings. Natural language queries like `react developer fresher bangalore` return far more results.

8. **Pre-fetch snippets during discovery, not during pipeline.** Storing Tavily's `content` field as `pre_fetched_content` in the initial state eliminates duplicate Tavily calls per job.

### On Database Design

9. **TTL-based deduplication beats permanent seen-state.** Marking rejected jobs as seen forever causes the pipeline to stagnate after the first run. 7-day TTL for rejections enables continuous discovery.

10. **SQLite with WAL mode handles concurrent reads/writes for self-hosted tools.** Don't add PostgreSQL complexity when you don't need it.

### On Frontend Architecture

11. **Separate server state from UI state.** TanStack Query for server data (leads, settings), Zustand for UI state (logs, modals, toasts). Mixing these causes render storms when logs update frequently.

12. **Verdict-coloured cards eliminate the need to read the badge.** A green-glow card is immediately recognised as a strong match. Colour communicates hierarchy faster than text.

---

## 18. Future Roadmap

### Near-term (next 2–4 weeks)

- **Email outreach alternative**: Generate a cold email in addition to/instead of LinkedIn DM for companies without LinkedIn presence
- **Company context enrichment**: Pull company description, recent funding, team size from Crunchbase or similar to inform the DM
- **Approval tracking**: Track which DMs were actually sent and whether they got responses
- **Batch approve**: Select multiple weak matches and approve/dismiss all at once

### Medium-term (1–3 months)

- **Scheduled discovery**: Cron-based daily runs (`vexp setup schedule` or systemd timer) so new jobs appear automatically without manual trigger
- **Multi-user support**: Add optional basic auth (HTTP bearer token) so the tool can be deployed on a server and accessed remotely
- **Resume parsing improvement**: Extract specific project names, technologies, and quantified achievements from CVs to make DMs more specific
- **Follow-up DM generation**: Track sent DMs and generate a follow-up message after 5–7 days of no response

### Long-term

- **Application tracking**: Mark leads as "Applied", "Interviewed", "Offered", "Rejected" with dates — full job hunt CRM
- **Learning loop**: Use accepted/rejected leads to fine-tune the scoring weights over time
- **LinkedIn integration**: Browser extension to auto-fill and send the drafted DM directly from the dashboard
- **More India sources**: Shine.com, Freshersworld, TimesJobs, HackerEarth Jobs

---

## Appendix A — Environment Variables

```bash
# Required
GROQ_API_KEY=gsk_...          # Groq console: console.groq.com
GOOGLE_API_KEY=AIza...         # Google AI Studio: aistudio.google.com
TAVILY_API_KEY=tvly-...        # Tavily: app.tavily.com

# Key rotation (optional — add up to 9 per provider)
GROQ_API_KEY_1=gsk_...         # Second Groq account key
GOOGLE_API_KEY_1=AIza...       # Second Google account key

# Optional sources
ADZUNA_APP_ID=                 # developer.adzuna.com (free)
ADZUNA_APP_KEY=

# Security
CORS_ORIGIN=http://localhost:3000  # change if deploying remotely
```

---

## Appendix B — File Structure

```
job-sourcing-pipeline/
├── backend/
│   ├── main.py              # FastAPI app, all routes, rate limiting, lifecycle
│   ├── graph.py             # LangGraph 5-node pipeline with tiered routing
│   ├── nodes.py             # Node implementations (741 lines)
│   ├── state.py             # PipelineState TypedDict (17 fields)
│   ├── schemas.py           # GatekeeperEval, CVSelection, ReconOutreach
│   ├── prompts.py           # LLM prompt builders (parameterised)
│   ├── config.py            # AppConfig, mtime-cached load/save
│   ├── cv_manager.py        # PDF/DOCX upload and text extraction
│   ├── db.py                # SQLite schema, get_db(), is_seen(), mark_seen()
│   ├── url_utils.py         # normalize_url() — tracking param stripping
│   ├── monitor_agent.py     # Background log analysis agent
│   ├── requirements.txt     # 18 Python dependencies
│   └── discovery/
│       ├── runner.py        # Orchestrates 8 scrapers, asyncio parallel processing
│       ├── base.py          # Shared Playwright factory, cookie persistence
│       ├── linkedin.py      # Playwright scraper, city×tech URL matrix
│       ├── naukri.py        # Tavily search, site:naukri.com
│       ├── wellfound.py     # Tavily search, site:wellfound.com
│       ├── remoteok.py      # Free REST API, epoch filter
│       ├── ycombinator.py   # Tavily search, site:workatastartup.com
│       ├── adzuna.py        # Free REST API, 3-page pagination
│       ├── indeed.py        # Tavily search, site:indeed.co.in
│       └── internshala.py   # Tavily search, site:internshala.com
├── frontend/
│   └── src/
│       ├── App.tsx              # Root, ambient glow, QueryClientProvider
│       ├── index.css            # Tailwind + custom gradient utilities
│       ├── components/
│       │   ├── PipelineControls.tsx  # Sticky header, URL input, discover button
│       │   ├── Dashboard.tsx         # Filter bar + lead grid
│       │   ├── LeadCard.tsx          # Per-lead card with score badge + DM
│       │   ├── LogViewer.tsx         # Terminal-style log with syntax colouring
│       │   ├── SettingsModal.tsx     # Full settings overlay
│       │   └── ToastContainer.tsx    # Error/success toasts
│       ├── api/
│       │   ├── client.ts        # Axios instance
│       │   ├── queries.ts       # TanStack Query hooks + Lead/TriggerResult types
│       │   └── settings.ts      # Settings hooks, EXPERIENCE_OPTIONS, ALL_CITIES
│       ├── hooks/
│       │   └── useToast.ts      # Zustand toast store
│       └── store/
│           ├── usePipelineStore.ts  # logs, running state
│           └── useSettingsStore.ts  # isSettingsOpen
├── .mcp.json            # code-review-graph MCP server config
├── .env.example         # all env vars documented
├── .gitignore           # excludes .env, cvs/, pipeline.db, seen_urls.json
├── run.sh               # full setup + launch script with health checks
└── README.md            # public documentation
```

---

## Appendix C — API Response Shapes

### `GET /api/leads` (paginated)
```json
{
  "leads": [{
    "id": 1,
    "company": "Recro • Bangalore Urban",
    "role": "python Backend developer",
    "job_url": "https://naukri.com/job-listings-...",
    "target_name": "Arpit Agarwal",
    "target_linkedin": "https://linkedin.com/in/...",
    "tech_stack": "Python, Flask, FastAPI",
    "cv_id": "cv_0",
    "dm_draft": "Hi Arpit, your Backend role at Recro caught my eye — Python + FastAPI is exactly my stack...",
    "dm_edited": "",
    "status": "Awaiting Review",
    "match_score": 10,
    "match_verdict": "strong",
    "date_added": "2026-06-03 08:42",
    "updated_at": "2026-06-03T08:42:31"
  }],
  "total": 24,
  "page": 1,
  "page_size": 50
}
```

### `POST /api/trigger` response
```json
{
  "status": "completed",
  "is_match": true,
  "rejection_reason": "",
  "match_score": 9,
  "match_verdict": "strong",
  "logs": [
    "[08:45:01] Scraping: https://...",
    "[08:45:03] Pre-fetched: 'Backend Developer' @ 'Zorents' (487 chars)",
    "[08:45:03] Gatekeeper [Groq, 1 key(s)]: scoring (cv=yes)…",
    "[08:45:04] Gatekeeper STRONG (score=9 | exp=9 tech=9 rel=9): Strong Python/FastAPI overlap.",
    "[08:45:04] Strategist [Gemini, 1 key(s)]: selecting CV profile…",
    "[08:45:05] CV selected: cv_0 — FastAPI developer profile matches backend role",
    "[08:45:05] Recon: searching LinkedIn for hiring contacts at Zorents…",
    "[08:45:06] Found 3 LinkedIn candidate(s)",
    "[08:45:06] Copywriter [Gemini, 1 key(s)]: drafting DM…",
    "[08:45:07] DM drafted for Priya Sharma (287 chars)",
    "[08:45:07] Lead saved: Zorents — Backend Developer [Awaiting Review]"
  ]
}
```

---

*Built by Harsh Singh | github.com/harshrty/job-sourcing-pipeline | MIT License*
