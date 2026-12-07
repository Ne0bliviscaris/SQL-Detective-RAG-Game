import sqlite3

from agent.state_machine.agent_state_models import EnumAgentState, StateResult, TurnState
from agent.state_machine.case_state_models import CaseState, EnumCaseStatus
from agent.state_machine.states.analyze_request.data_model import ValidatedQuerySources
from agent.state_machine.states.plan_and_validate_query.data_model import QueryPlan
from agent.state_machine.states.plan_and_validate_query.prompt import (
    build_plan_query_prompt,
)
from agent.state_machine.states.plan_and_validate_query.validation import (
    build_query,
    validate_built_query,
)
from src.llm.llm import get_llm_response
from src.llm.messages import build_messages

MAX_QUERY_PLAN_ATTEMPTS = 2


def run_plan_and_validate_query(
    case_state: CaseState,
    turn_state: TurnState,
) -> StateResult:
    """Plan, build, and validate one executable read-only query."""
    if turn_state.validated_query_sources is None:
        raise ValueError("Query planning requires validated query sources.")
    if turn_state.analyzed_request is None:
        raise ValueError("Query planning requires an analyzed request.")

    # Result of PLAN_AND_VALIDATE_QUERY
    query_sources = ValidatedQuerySources.model_validate(turn_state.validated_query_sources)

    #
    system_prompt = build_plan_query_prompt(
        turn_state.player_question,
        turn_state.analyzed_request,
        query_sources,
    )
    messages = build_messages(system_prompt, turn_state.player_question)

    for attempt in range(MAX_QUERY_PLAN_ATTEMPTS):
        query_plan = get_llm_response(output_model=QueryPlan, messages=messages)
        if query_plan.status == "needs_clarification":
            return _clarification_result(case_state, turn_state, query_plan)

        try:
            if query_plan.query_spec is None:
                raise ValueError("Ready query plan is missing a query specification.")
            built_query = build_query(query_plan.query_spec, query_sources)
            validate_built_query(built_query, query_sources)
        except (ValueError, sqlite3.Error) as error:
            if attempt == MAX_QUERY_PLAN_ATTEMPTS - 1:
                return _error_result(case_state, turn_state, error)
            messages.extend(
                [
                    {"role": "assistant", "content": query_plan.model_dump_json()},
                    {
                        "role": "user",
                        "content": f"Correct the QuerySpec. Validation error: {error}",
                    },
                ]
            )
            continue

        updated_turn = turn_state.model_copy(
            update={
                "state": EnumAgentState.PLAN_AND_VALIDATE_QUERY,
                "query_spec": query_plan.query_spec.model_dump(mode="json"),
                "validated_sql": built_query.sql,
                "sql_parameters": built_query.parameters,
                "result_limit": built_query.result_limit,
            }
        )
        # print(f"Built query: {built_query.model_dump(mode='json')}")
        return StateResult(
            next_state=EnumAgentState.EXECUTE_QUERY,
            case_state=case_state.model_copy(deep=True),
            turn_state=updated_turn,
            message=_describe_query_plan(query_sources, query_plan),
        )

    raise RuntimeError("Query planning ended without a result.")


def _describe_query_plan(
    query_sources: ValidatedQuerySources,
    query_plan: QueryPlan,
) -> str:
    """Summarize only facts directly produced by the validated query."""
    if query_plan.query_spec is None:
        raise ValueError("Ready query plan is missing a query specification.")
    selected_columns = ", ".join(query_plan.query_spec.select)
    source_tables = ", ".join(query_sources.tables)
    return f"Validated read-only query for {selected_columns} from {source_tables}."


def _error_result(
    case_state: CaseState,
    turn_state: TurnState,
    error: ValueError | sqlite3.Error,
) -> StateResult:
    """Return an explicit failure after the query repair budget is exhausted."""
    updated_turn = turn_state.model_copy(update={"state": EnumAgentState.PLAN_AND_VALIDATE_QUERY})
    return StateResult(
        next_state=EnumAgentState.REPORT_ERROR,
        case_state=case_state.model_copy(deep=True),
        turn_state=updated_turn,
        message=f"Could not create a valid safe query: {error}",
    )


def _clarification_result(
    case_state: CaseState,
    turn_state: TurnState,
    query_plan: QueryPlan,
) -> StateResult:
    """Persist query-planning context and request missing information."""
    pending_context = {
        "query_plan": query_plan.model_dump(mode="json"),
        "analyzed_request": turn_state.analyzed_request,
        "validated_query_sources": turn_state.validated_query_sources,
    }
    updated_turn = turn_state.model_copy(
        update={
            "state": EnumAgentState.PLAN_AND_VALIDATE_QUERY,
            "pending_state": EnumAgentState.PLAN_AND_VALIDATE_QUERY,
            "pending_context": pending_context,
            "clarification_question": query_plan.clarifying_question,
        }
    )
    return StateResult(
        next_state=EnumAgentState.ASK_CLARIFICATION,
        case_state=case_state.model_copy(
            deep=True,
            update={"status": EnumCaseStatus.AWAITING_CLARIFICATION},
        ),
        turn_state=updated_turn,
        message=query_plan.clarifying_question,
    )
