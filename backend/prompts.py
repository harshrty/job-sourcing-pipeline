"""
Prompt builders for LLM nodes.

All prompts are functions that accept runtime config so the pipeline
adapts to user settings without a server restart.
"""
from __future__ import annotations

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from config import CVMeta


def build_gatekeeper_prompt(tech_stack: list[str], exp_label: str) -> str:
    techs = ", ".join(tech_stack) if tech_stack else "any tech"
    return (
        f"Evaluate this job posting. "
        f"It MUST be for {exp_label} — reject anything requiring more experience. "
        f"It MUST match at least one of these technologies: {techs}. "
        "Return strict JSON."
    )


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
