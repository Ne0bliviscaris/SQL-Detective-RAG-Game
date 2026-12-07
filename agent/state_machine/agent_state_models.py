from enum import Enum
from typing import Any
from uuid import uuid4

from pydantic import BaseModel, Field

from agent.state_machine.case_state_models import CaseState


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


class TurnState(BaseModel):
    """Store state and evidence belonging to one player turn.
    Default values represent wait_for_player state, which is the initial state."""

    turn_id: str = Field(default_factory=lambda: str(uuid4()))
    player_question: str
    state: EnumAgentState = EnumAgentState.WAIT_FOR_PLAYER
    analyzed_request: dict[str, Any] | None = None  # returned by ANALYZE_REQUEST state
    validated_query_sources: dict[str, Any] | None = None  # Tables and joins approved for query planning
    query_spec: dict[str, Any] | None = None
    validated_sql: str | None = None
    sql_parameters: list[Any] = Field(default_factory=list)
    result_limit: int | None = None
    pending_state: EnumAgentState | None = None  # State that must resume after the player answers a clarification
    pending_context: dict[str, Any] | None = None  # State-specific context saved before waiting for the player's answer
    clarification_question: str | None = None  # The currently unresolved question shown to the player.
    clarification_answer: str | None = None  # Player response waiting to be merged by ASK_CLARIFICATION.


class StateResult(BaseModel):
    """Return validated context updates and the next controller state."""

    next_state: EnumAgentState
    case_state: CaseState
    turn_state: TurnState
    # User-facing output; internal transitions may return none.
    message: str | None = None
