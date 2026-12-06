from agent.state_machine.agent_state_models import StateResult, TurnState
from agent.state_machine.case_state_models import CaseState, EnumCaseStatus


def run_ask_clarification(case_state: CaseState, turn_state: TurnState) -> StateResult:
    """Merge the player's answer and resume the state that requested clarification."""
    if turn_state.pending_state is None:
        raise ValueError("Clarification has no pending state.")
    if turn_state.clarification_answer is None:
        raise ValueError("Clarification has no player answer.")

    resumed_question = (
        f"{turn_state.player_question}\n\n"
        f"Clarification question: {turn_state.clarification_question}\n"
        f"Player answer: {turn_state.clarification_answer}"
    )
    updated_turn = turn_state.model_copy(
        update={
            "player_question": resumed_question,
            "state": turn_state.pending_state,
            "pending_state": None,
            "pending_context": None,
            "clarification_question": None,
            "clarification_answer": None,
        }
    )
    return StateResult(
        next_state=turn_state.pending_state,
        case_state=case_state.model_copy(
            update={"status": EnumCaseStatus.INVESTIGATING}
        ),
        turn_state=updated_turn,
    )
