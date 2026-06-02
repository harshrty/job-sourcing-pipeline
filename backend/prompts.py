"""
Prompt builders for LLM nodes.

All prompts are functions that accept runtime config so the pipeline
adapts to user settings without a server restart.
"""
from __future__ import annotations

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from config import CVMeta


def build_gatekeeper_prompt(
    tech_stack: list[str],
    exp_label: str,
    cv_snippet: str = "",
) -> str:
    techs_str = ", ".join(tech_stack) if tech_stack else "not specified"
    cv_block = (
        f"\n\nCANDIDATE CV EXCERPT (first 800 chars):\n{cv_snippet[:800]}"
        if cv_snippet.strip()
        else "\n\nCANDIDATE CV EXCERPT: not provided"
    )
    return f"""You are a precise job-relevance scoring engine for a {exp_label} software developer.

CANDIDATE PROFILE
- Experience level: {exp_label}
- Configured tech stack: {techs_str}
{cv_block}

YOUR TASK
Analyse the job posting and return a single JSON object matching the required schema.

STEP 1 — EXTRACT job facts into job_structured:
  • experience_years_required: integer minimum years stated. Use -1 if not explicitly mentioned.
  • role_level: "junior" | "mid" | "senior" | "not_specified"
  • required_skills: every distinct technology, language, framework, or tool named.
  • work_mode: "remote" | "hybrid" | "onsite" | "not_specified"

STEP 2 — SCORE three dimensions independently (each 1–10):

  experience_fit (weight 0.25)
    10 = role says "fresher", "0-1 yr", "0-2 yrs", "entry level", or states no requirement
     7 = requirement is ambiguous or within the candidate's stated max years
     4 = requires 3 years and candidate's label is "Fresher (0-1 yr)"
     1 = explicitly requires 4+ years OR title is Senior/Lead/Principal/Architect/Manager

  tech_overlap (weight 0.35)
    Compare required_skills case-insensitively against the candidate's configured stack and CV.
    10 = 70%+ of required skills matched
     7 = 40–69% matched
     4 = 10–39% matched
     1 = 0–9% matched or no skills listed

  role_relevance (weight 0.40)
    10 = software engineering, full-stack, backend, frontend, AI/ML, data engineering
     7 = DevOps, QA automation, technical product role with heavy coding
     4 = technical writing, IT support, non-coding technical role
     1 = sales, HR, operations, customer support, non-technical

STEP 3 — COMPUTE match_score:
  match_score = round(role_relevance × 0.40 + tech_overlap × 0.35 + experience_fit × 0.25)
  Clamp to [1, 10].

STEP 4 — ASSIGN match_verdict:
  7–10 → "strong"   5–6 → "good"   3–4 → "weak"   1–2 → "reject"

STEP 5 — SET is_match = true if match_verdict is "strong", "good", or "weak". false if "reject".

STEP 6 — COPY job_structured.required_skills into the top-level tech_stack field.

STEP 7 — Write reason: one sentence citing the primary deciding factor.

Return ONLY valid JSON matching the schema. No prose outside the JSON."""


def build_strategist_prompt(cvs: list[CVMeta]) -> str:
    if not cvs:
        return (
            "No CV profiles are configured. "
            "Select 'cv_0' as a placeholder and explain why in justification."
        )
    profile_lines = "\n".join(
        f"  {cv.id}: \"{cv.label}\"" for cv in cvs if cv.is_active
    )
    ids = ", ".join(cv.id for cv in cvs if cv.is_active)
    return (
        "Map the job to the best-matching CV profile from this list:\n"
        f"{profile_lines}\n\n"
        f"Return EXACTLY one of these id strings: {ids}. "
        "Do not invent new ids."
    )


OUTREACH_PROMPT: str = (
    "Draft a max 300-character LinkedIn DM to the hiring manager. "
    "Reference a core tech requirement from the job and personalise it "
    "using the applicant's CV summary if provided. "
    "If no real LinkedIn profile was found in search results, set target_name to "
    "'Hiring Manager' and target_linkedin to an empty string. "
    "The dm_draft MUST be 300 characters or fewer — count carefully."
)


def build_outreach_prompt(cv_text: str) -> str:
    if not cv_text.strip():
        return OUTREACH_PROMPT
    return (
        OUTREACH_PROMPT
        + f"\n\nApplicant CV summary (use to personalise the DM):\n{cv_text[:1500]}"
    )
