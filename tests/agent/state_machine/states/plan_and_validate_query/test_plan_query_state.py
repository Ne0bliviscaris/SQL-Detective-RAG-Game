from agent.state_machine.agent_state_models import EnumAgentState, TurnState
from agent.state_machine.case_state_models import CaseState
from agent.state_machine.states.plan_and_validate_query.data_model import (
    QueryPlan,
    QueryPredicate,
    QuerySpec,
)
from agent.state_machine.states.plan_and_validate_query.state import (
    run_plan_and_validate_query,
)
from src.llm import providers


def _turn_state() -> TurnState:
    return TurnState(
        player_question="Find the murder description in SQL City.",
        analyzed_request={
            "status": "ready",
            "intent": "Find the murder report.",
            "requested_facts": ["description"],
            "assumptions": [],
            "missing_information": [],
        },
        validated_query_sources={
            "base_table": "crime_scene_report",
            "relationship_ids": [],
            "tables": ["crime_scene_report"],
        },
    )


def test_plan_query_returns_only_validated_sql(monkeypatch, fake_client_factory):
    response = QueryPlan(
        status="ready",
        query_spec=QuerySpec(
            select=["crime_scene_report.description"],
            where=[
                QueryPredicate(
                    column="crime_scene_report.city",
                    operator="=",
                    value="SQL City",
                )
            ],
            semantic_limit=1,
        ),
        message="Query plan is ready.",
    )
    monkeypatch.setattr(providers, "OPENAI_CLIENT", fake_client_factory(response))

    result = run_plan_and_validate_query(CaseState(), _turn_state())

    assert result.next_state is EnumAgentState.EXECUTE_QUERY
    assert result.turn_state.validated_sql is not None
    assert result.turn_state.validated_sql.startswith("SELECT")
    assert result.turn_state.sql_parameters == ["SQL City", 1]
    assert result.message == (
        "Validated read-only query for crime_scene_report.description "
        "from crime_scene_report."
    )


def test_plan_query_routes_missing_condition_to_clarification(
    monkeypatch,
    fake_client_factory,
):
    response = QueryPlan(
        status="needs_clarification",
        query_spec=None,
        clarifying_question="Which crime type should I use?",
        message="The crime type is required.",
    )
    monkeypatch.setattr(providers, "OPENAI_CLIENT", fake_client_factory(response))

    result = run_plan_and_validate_query(CaseState(), _turn_state())

    assert result.next_state is EnumAgentState.ASK_CLARIFICATION
    assert result.turn_state.pending_state is EnumAgentState.PLAN_AND_VALIDATE_QUERY
    assert result.message == "Which crime type should I use?"


def test_plan_query_reports_error_after_validation_budget_is_exhausted(
    monkeypatch,
    fake_client_factory,
):
    invalid_response = QueryPlan(
        status="ready",
        query_spec=QuerySpec(
            select=["person.not_a_column"],
        ),
        message="Invalid query plan.",
    )
    client = fake_client_factory([invalid_response, invalid_response])
    client.chat.completions.create = lambda **kwargs: client.chat.completions.response.pop(0)
    monkeypatch.setattr(providers, "OPENAI_CLIENT", client)

    result = run_plan_and_validate_query(
        CaseState(),
        _turn_state(),
    )

    assert result.next_state is EnumAgentState.REPORT_ERROR
    assert "valid safe query" in result.message
