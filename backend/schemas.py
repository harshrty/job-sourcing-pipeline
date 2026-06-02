from typing import List, Literal

from pydantic import BaseModel, Field


class JobStructured(BaseModel):
    """Facts extracted directly from the job description in one LLM pass."""
    experience_years_required: int = Field(
        default=-1,
        description="Minimum years explicitly stated. -1 if not mentioned.",
    )
    role_level: Literal["junior", "mid", "senior", "not_specified"] = Field(
        default="not_specified",
        description="Inferred seniority level.",
    )
    required_skills: List[str] = Field(
        default_factory=list,
        description="All distinct technologies and skills named in the posting.",
    )
    work_mode: Literal["remote", "hybrid", "onsite", "not_specified"] = Field(
        default="not_specified",
        description="Work arrangement explicitly stated.",
    )


class GatekeeperEval(BaseModel):
    # ── Extracted job facts ───────────────────────────────────────────────────
    job_structured: JobStructured

    # ── Sub-scores 1–10 ───────────────────────────────────────────────────────
    experience_fit: int = Field(
        ..., ge=1, le=10,
        description=(
            "How well candidate's experience level matches what is required. "
            "10 = explicitly entry-level / no requirement stated. "
            "1 = explicitly requires 4+ years or is senior/lead/architect."
        ),
    )
    tech_overlap: int = Field(
        ..., ge=1, le=10,
        description=(
            "How many of the job's required_skills appear in the candidate's "
            "CV or configured tech stack. 10 = strong overlap. 1 = no overlap."
        ),
    )
    role_relevance: int = Field(
        ..., ge=1, le=10,
        description=(
            "How relevant the role is to a software developer with the "
            "candidate's profile. 10 = core engineering. 1 = non-tech."
        ),
    )

    # ── Composite ────────────────────────────────────────────────────────────
    match_score: int = Field(
        ..., ge=1, le=10,
        description=(
            "Overall match score 1–10. "
            "Weighted: role_relevance×0.4 + tech_overlap×0.35 + experience_fit×0.25, "
            "rounded to nearest integer."
        ),
    )
    match_verdict: Literal["strong", "good", "weak", "reject"] = Field(
        ...,
        description="strong=7-10, good=5-6, weak=3-4, reject=1-2.",
    )
    is_match: bool = Field(
        ...,
        description="True if match_verdict is strong, good, or weak. False if reject.",
    )
    reason: str = Field(
        ...,
        description="One sentence citing the primary deciding factor.",
    )
    # Backward-compat alias — copy of job_structured.required_skills
    tech_stack: List[str] = Field(
        default_factory=list,
        description="Copy of job_structured.required_skills for downstream nodes.",
    )


class CVSelection(BaseModel):
    selected_cv: str
    justification: str


class ReconOutreach(BaseModel):
    target_name: str
    target_linkedin: str
    dm_draft: str = Field(
        ...,
        max_length=300,
        description="LinkedIn DM, strictly under 300 characters.",
    )
