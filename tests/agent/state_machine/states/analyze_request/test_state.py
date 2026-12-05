from agent.state_machine.agent_state_models import EnumAgentState, TurnState
from agent.state_machine.case_state_models import CaseState
from agent.state_machine.states.analyze_request.data_model import AnalyzedRequest
from agent.state_machine.states.analyze_request.state import run_analyze_request
from src.llm import providers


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


def test_analyze_request_returns_validated_source_plan(monkeypatch):
    response = AnalyzedRequest(
        status="ready",
        intent="Find the crime report for one city and date.",
        requested_facts=["crime description"],
        assumptions=[],
        missing_information=[],
        base_table="crime_scene_report",
        relationship_ids=[],
        clarifying_question=None,
        message="The crime-scene report contains the requested information.",
    )

    monkeypatch.setattr(providers, "OPENAI_CLIENT", FakeClient(response))

    result = run_analyze_request(
        CaseState(),
        TurnState(player_question="What happened in the case?"),
    )

    assert result.next_state is EnumAgentState.PLAN_AND_VALIDATE_QUERY
    assert result.turn_state.selected_source_plan["tables"] == ["crime_scene_report"]


def test_analyze_request_routes_missing_information_to_clarification(monkeypatch):
    response = AnalyzedRequest(
        status="needs_clarification",
        intent="Find a crime report.",
        requested_facts=["crime description"],
        assumptions=[],
        missing_information=["city"],
        base_table=None,
        relationship_ids=[],
        clarifying_question="Which city should I search?",
        message="The city is required.",
    )

    monkeypatch.setattr(providers, "OPENAI_CLIENT", FakeClient(response))

    result = run_analyze_request(
        CaseState(),
        TurnState(player_question="Find the murder."),
    )

    assert result.next_state is EnumAgentState.ASK_CLARIFICATION
    assert result.turn_state.pending_state is EnumAgentState.ANALYZE_REQUEST
    assert result.message == "Which city should I search?"
