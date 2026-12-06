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

    result = controller.submit_player_input("What happened?")

    assert result.next_state is EnumAgentState.PLAN_AND_VALIDATE_QUERY
    assert result.turn_state.player_question == "What happened?"
    assert controller.case_state == result.case_state


def test_controller_resumes_pending_state_after_clarification(
    monkeypatch, fake_client_factory
):
    clarification = AnalyzedRequest(
        status="needs_clarification",
        intent="Find gym members by membership status.",
        requested_facts=["member name"],
        assumptions=[],
        missing_information=["membership status"],
        base_table=None,
        relationship_ids=[],
        clarifying_question="Which status: gold, silver, or regular?",
        message="A membership status is required.",
    )
    ready = AnalyzedRequest(
        status="ready",
        intent="Find gold gym members.",
        requested_facts=["member name"],
        assumptions=["The selected status is gold."],
        missing_information=[],
        base_table="get_fit_now_member",
        relationship_ids=[],
        clarifying_question=None,
        message="Gold members can be queried.",
    )
    client = fake_client_factory([clarification, ready])
    client.chat.completions.create = lambda **kwargs: client.chat.completions.response.pop(0)
    monkeypatch.setattr(providers, "OPENAI_CLIENT", client)
    controller = StateMachineController(CaseState())

    first = controller.submit_player_input("Find premium gym members.")
    resumed = controller.submit_player_input("gold")

    assert first.next_state is EnumAgentState.ASK_CLARIFICATION
    assert controller.is_awaiting_clarification is False
    assert resumed.next_state is EnumAgentState.PLAN_AND_VALIDATE_QUERY
    assert "Player answer: gold" in resumed.turn_state.player_question
