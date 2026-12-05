from typing import Any, Callable

from agent.state_machine.agent_state_models import EnumAgentState, StateResult, TurnState
from agent.state_machine.case_state_models import CaseState
from agent.state_machine.states.analyze_request.state import run_analyze_request
from agent.state_machine.states.wait_for_player.state import run_wait_for_player
from src.llm.providers import deepinfra_client

StateHandler = Callable[[CaseState, TurnState, Any], StateResult]


class StateMachineController:
    """Coordinate validated transitions without implementing state internals."""

    def __init__(self, case_state: CaseState, llm_client: Any | None = None) -> None:
        """Keep the persistent case state between player turns."""
        self.case_state = case_state
        self.llm_client = llm_client
        self.handlers: dict[EnumAgentState, StateHandler] = {
            EnumAgentState.WAIT_FOR_PLAYER: run_wait_for_player,
            EnumAgentState.ANALYZE_REQUEST: run_analyze_request,
        }

    def run_player_turn(self, player_question: str) -> StateResult:
        """Run implemented states for one player turn and preserve the last valid state."""
        result = StateResult(
            next_state=EnumAgentState.WAIT_FOR_PLAYER,
            case_state=self.case_state,
            turn_state=TurnState(player_question=player_question),
        )
        while handler := self.handlers.get(result.next_state):
            result = handler(result.case_state, result.turn_state)

        self.case_state = result.case_state
        return result

    def _get_llm_client(self, state: EnumAgentState) -> Any | None:
        """Create the LLM client only when an implemented state needs model access."""
        if state is not EnumAgentState.ANALYZE_REQUEST:
            return None
        if self.llm_client is None:
            self.llm_client = deepinfra_client()
        return self.llm_client
