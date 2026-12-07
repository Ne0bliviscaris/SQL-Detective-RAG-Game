from typing import Callable

from agent.state_machine.agent_state_models import EnumAgentState, StateResult, TurnState
from agent.state_machine.case_state_models import CaseState
from agent.state_machine.states.analyze_request.state import run_analyze_request
from agent.state_machine.states.ask_clarification.state import run_ask_clarification
from agent.state_machine.states.plan_and_validate_query.state import (
    run_plan_and_validate_query,
)
from agent.state_machine.states.wait_for_player.state import run_wait_for_player

StateHandler = Callable[[CaseState, TurnState], StateResult]

STATE_HANDLERS = {
    EnumAgentState.WAIT_FOR_PLAYER: run_wait_for_player,
    EnumAgentState.ANALYZE_REQUEST: run_analyze_request,
    EnumAgentState.ASK_CLARIFICATION: run_ask_clarification,
    EnumAgentState.PLAN_AND_VALIDATE_QUERY: run_plan_and_validate_query,
}


class StateMachineController:
    """Coordinate validated transitions without implementing state internals."""

    def __init__(self, case_state: CaseState) -> None:
        """Keep the persistent case state between player turns."""
        self.case_state = case_state
        self.handlers: dict[EnumAgentState, StateHandler] = STATE_HANDLERS
        self.pending_result: StateResult | None = None

    @property
    def is_awaiting_clarification(self) -> bool:
        """Return whether the current turn is waiting for a player answer."""
        return (
            self.pending_result is not None
            and self.pending_result.next_state is EnumAgentState.ASK_CLARIFICATION
        )

    @property
    def clarification_question(self) -> str | None:
        """Return the active clarification question."""
        if self.pending_result is None:
            return None
        return self.pending_result.turn_state.clarification_question

    def submit_player_input(self, player_input: str) -> StateResult:
        """Start a new turn or resume the turn awaiting clarification."""
        if self.is_awaiting_clarification:
            result = self._resume_clarification(player_input)
        else:
            result = self._start_turn(player_input)

        result = self._run_until_input_required(result)
        self.case_state = result.case_state
        self.pending_result = (
            result
            if result.next_state is EnumAgentState.ASK_CLARIFICATION
            else None
        )
        return result

    def _start_turn(self, player_question: str) -> StateResult:
        """Initialize and execute the first handler of a new player turn."""
        turn_state = TurnState(player_question=player_question)
        result = StateResult(
            next_state=EnumAgentState.WAIT_FOR_PLAYER,
            case_state=self.case_state,
            turn_state=turn_state,
        )
        return result

    def _resume_clarification(self, player_answer: str) -> StateResult:
        """Attach a player answer to the existing turn and run ASK_CLARIFICATION."""
        if self.pending_result is None:
            raise ValueError("No clarification is awaiting a player answer.")

        updated_turn = self.pending_result.turn_state.model_copy(
            update={
                "state": EnumAgentState.ASK_CLARIFICATION,
                "clarification_answer": player_answer,
            }
        )
        return run_ask_clarification(self.pending_result.case_state, updated_turn)

    def _run_until_input_required(self, result: StateResult) -> StateResult:
        """Run automatic handlers until clarification or an unimplemented state is reached."""
        while result.next_state is not EnumAgentState.ASK_CLARIFICATION:
            next_state_handler = self.handlers.get(result.next_state)
            if next_state_handler is None:
                break
            turn_state = result.turn_state.model_copy(
                update={"state": result.next_state}
            )
            result = next_state_handler(result.case_state, turn_state)
        return result
