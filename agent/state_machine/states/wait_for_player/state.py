from typing import Any

from agent.state_machine.agent_state_models import EnumAgentState, StateResult, TurnState
from agent.state_machine.case_state_models import CaseState


def run_wait_for_player(case_state: CaseState, turn_state: TurnState, _client: Any = None) -> StateResult:
    """Validate player input and transition the initialized turn to request analysis."""
    normalized_question = turn_state.player_question.strip()
    if not normalized_question:
        raise ValueError("Player question cannot be empty.")

    updated_case = case_state.model_copy(deep=True)
    updated_turn = turn_state.model_copy(update={"player_question": normalized_question})
    return StateResult(
        next_state=EnumAgentState.ANALYZE_REQUEST,
        case_state=updated_case,
        turn_state=updated_turn,
        message=normalized_question,
    )
