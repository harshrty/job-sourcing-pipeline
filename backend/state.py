from typing import TypedDict


class PipelineState(TypedDict):
    job_url: str
    raw_html: str
    extracted_job: dict          # keys: title, company, description
    is_match: bool
    rejection_reason: str
    core_technologies: list[str]
    selected_cv_id: str
    target_persona: dict         # keys: name, designation, linkedin_url
    dm_draft: str
    logs: list[str]
    pre_fetched_title: str       # Tavily result title, set during discovery for bot-blocked sites
    pre_fetched_content: str     # Tavily result snippet, used to skip Playwright scraping
    cv_text: str                 # extracted text of selected CV, populated by node_strategist
    # ── Matching signals (set by node_gatekeeper) ─────────────────────────────
    match_score: int             # 1–10 composite score; 0 = not yet evaluated
    match_verdict: str           # "strong" | "good" | "weak" | "reject" | ""
    matched_techs: list[str]     # job skills that overlap with user's CV + tech_stack
    job_structured: dict         # extracted facts: experience_years, role_level, work_mode, skills
