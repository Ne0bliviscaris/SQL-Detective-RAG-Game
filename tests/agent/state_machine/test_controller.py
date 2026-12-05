from agent.state_machine.agent_state_models import EnumAgentState
from agent.state_machine.case_state_models import CaseState
from agent.state_machine.controller import StateMachineController
from agent.state_machine.states.analyze_request.data_model import AnalyzedRequest
from src.llm import providers


def test_controller_runs_registered_states_and_stops_at_unimplemented_state(monkeypatch, fake_client_factory):
    response = AnalyzedRequest(
        status="ready",
        intent="Find information about the murder.",
        requested_facts=["description"],
        assumptions=[],
        missing_information=[],
        base_table="crime_scene_report",
        relationship_ids=[],
        clarifying_question=None,
        message="The request is ready for query planning.",
    )
    monkeypatch.setattr(providers, "OPENAI_CLIENT", fake_client_factory(response))
    controller = StateMachineController(CaseState())

    result = controller.wait_for_player("What happened?")

    assert result.next_state is EnumAgentState.PLAN_AND_VALIDATE_QUERY
    assert result.turn_state.player_question == "What happened?"
    assert controller.case_state == result.case_state
