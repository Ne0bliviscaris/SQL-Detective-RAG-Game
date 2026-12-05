from typing import Callable

from agent.state_machine.agent_state_models import EnumAgentState, StateResult, TurnState
from agent.state_machine.case_state_models import CaseState
from agent.state_machine.states.analyze_request.state import run_analyze_request
from agent.state_machine.states.wait_for_player.state import run_wait_for_player

StateHandler = Callable[[CaseState, TurnState], StateResult]


class StateMachineController:
    """Coordinate validated transitions without implementing state internals."""

    def __init__(self, case_state: CaseState) -> None:
        """Keep the persistent case state between player turns."""
        self.case_state = case_state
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
