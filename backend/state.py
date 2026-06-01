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
