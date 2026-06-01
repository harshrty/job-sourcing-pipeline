from typing import List

from pydantic import BaseModel, Field


class GatekeeperEval(BaseModel):
    is_match: bool
    reason: str
    tech_stack: List[str]


class CVSelection(BaseModel):
    # Plain str — valid CV id is enforced via the prompt, not a Literal.
    # node_strategist validates and falls back to the first active CV if needed.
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
