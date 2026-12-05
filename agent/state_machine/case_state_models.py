from enum import Enum
from typing import Any

from pydantic import BaseModel, Field


class EnumCaseStatus(str, Enum):
    """Describe the progress of the current investigation."""

    INVESTIGATING = "investigating"
    AWAITING_CLARIFICATION = "awaiting_clarification"
    SOLVED = "solved"


class CaseState(BaseModel):
    """Store investigation data that survives individual turns."""

    case_goal: str = "Solve the SQL Murder Mystery case."
    active_lead_id: str | None = None
    selected_lead_id: str | None = None
    verified_facts: list[dict[str, Any]] = Field(default_factory=list)
    open_leads: list[dict[str, Any]] = Field(default_factory=list)
    status: EnumCaseStatus = EnumCaseStatus.INVESTIGATING
