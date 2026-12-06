import pytest

from agent.state_machine.agent_state_models import EnumAgentState, TurnState
from agent.state_machine.case_state_models import CaseState
from agent.state_machine.states.ask_clarification.state import run_ask_clarification


def test_ask_clarification_resumes_pending_state_with_merged_answer():
    turn_state = TurnState(
        player_question="Find premium members.",
        state=EnumAgentState.ANALYZE_REQUEST,
        pending_state=EnumAgentState.ANALYZE_REQUEST,
        clarification_question="Which status do you mean?",
        clarification_answer="gold",
    )

    result = run_ask_clarification(CaseState(), turn_state)

    assert result.next_state is EnumAgentState.ANALYZE_REQUEST
    assert "Player answer: gold" in result.turn_state.player_question
    assert result.turn_state.pending_state is None
    assert result.turn_state.clarification_answer is None


def test_ask_clarification_requires_player_answer():
    turn_state = TurnState(
        player_question="Find premium members.",
        pending_state=EnumAgentState.ANALYZE_REQUEST,
    )

    with pytest.raises(ValueError, match="no player answer"):
        run_ask_clarification(CaseState(), turn_state)
