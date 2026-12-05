from enum import Enum
from typing import Any
from uuid import uuid4

from pydantic import BaseModel, Field


class EnumAgentState(str, Enum):
    """Name each state reachable by the agent controller."""

    WAIT_FOR_PLAYER = "WAIT_FOR_PLAYER"
    ANALYZE_REQUEST = "ANALYZE_REQUEST"
    ASK_CLARIFICATION = "ASK_CLARIFICATION"
    PLAN_AND_VALIDATE_QUERY = "PLAN_AND_VALIDATE_QUERY"
    EXECUTE_QUERY = "EXECUTE_QUERY"
    REPAIR_OR_CLARIFY = "REPAIR_OR_CLARIFY"
    ANALYZE_AND_RESPOND = "ANALYZE_AND_RESPOND"
    REPORT_ERROR = "REPORT_ERROR"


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


class TurnState(BaseModel):
    """Store state and evidence belonging to one player turn."""

    turn_id: str = Field(default_factory=lambda: str(uuid4()))
    player_question: str
    state: EnumAgentState = EnumAgentState.WAIT_FOR_PLAYER
    analyzed_request: dict[str, Any] | None = None
    selected_source_plan: dict[str, Any] | None = None
    pending_state: EnumAgentState | None = None
    pending_context: dict[str, Any] | None = None
    clarification_question: str | None = None


class StateResult(BaseModel):
    """Return validated context updates and the next controller state."""

    next_state: EnumAgentState
    case_state: CaseState
    turn_state: TurnState
    message: str | None = None
