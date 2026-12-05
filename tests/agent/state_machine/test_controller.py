from agent.state_machine.controller import StateMachineController
from agent.state_machine.agent_state_models import EnumAgentState
from agent.state_machine.case_state_models import CaseState
from agent.state_machine.states.analyze_request.data_model import AnalyzedRequest


class FakeCompletions:
    def __init__(self, response: AnalyzedRequest) -> None:
        self.response = response

    def create(self, **kwargs):
        return self.response


class FakeClient:
    def __init__(self, response: AnalyzedRequest) -> None:
        self.chat = type(
            "Chat",
            (),
            {"completions": FakeCompletions(response)},
        )()


def test_controller_runs_registered_states_and_stops_at_unimplemented_state():
    response = AnalyzedRequest(
        status="ready",
        intent="Find the reported murder.",
        requested_facts=["description"],
        assumptions=[],
        missing_information=[],
        base_table="crime_scene_report",
        relationship_ids=[],
        clarifying_question=None,
        message="The request can be answered from crime scene reports.",
    )
    controller = StateMachineController(CaseState(), FakeClient(response))

    result = controller.run_player_turn("What happened?")

    assert result.next_state is EnumAgentState.PLAN_AND_VALIDATE_QUERY
    assert result.turn_state.player_question == "What happened?"
    assert controller.case_state == result.case_state
