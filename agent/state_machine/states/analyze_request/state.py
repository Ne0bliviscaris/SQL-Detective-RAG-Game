from agent.state_machine.agent_state_models import EnumAgentState, StateResult, TurnState
from agent.state_machine.case_state_models import CaseState
from agent.state_machine.states.analyze_request.data_model import (
    AnalyzedRequest,
    ValidatedQuerySources,
)
from agent.state_machine.states.analyze_request.prompt import build_analyze_request_prompt
from agent.state_machine.states.analyze_request.validation import validate_query_sources
from src.llm.llm import get_llm_response


def build_messages(case_context, player_question):
    return [
        {
            "role": "system",
            "content": build_analyze_request_prompt(case_context),
        },
        {"role": "user", "content": player_question},
    ]


def run_analyze_request(
    case_state: CaseState,
    turn_state: TurnState,
) -> StateResult:
    """Analyze the player intent and validate the smallest database source plan."""
    case_context = {
        "case_goal": case_state.case_goal,
        "active_lead_id": case_state.active_lead_id,
        "verified_facts": case_state.verified_facts,
        "open_leads": case_state.open_leads,
    }

    llm_messages = build_messages(case_context, turn_state.player_question)
    analyzed_request = get_llm_response(output_model=AnalyzedRequest, messages=llm_messages)

    if analyzed_request.status == "needs_clarification":
        return _clarification_result(case_state, turn_state, analyzed_request)

    query_sources = ValidatedQuerySources.model_validate(
        validate_query_sources(
            analyzed_request.base_table or "",
            analyzed_request.relationship_ids,
        )
    )
    updated_turn = turn_state.model_copy(
        update={
            "state": EnumAgentState.ANALYZE_REQUEST,
            "analyzed_request": analyzed_request.model_dump(mode="json"),
            "validated_query_sources": query_sources.model_dump(mode="json"),
        }
    )
    return StateResult(
        next_state=EnumAgentState.PLAN_AND_VALIDATE_QUERY,
        case_state=case_state.model_copy(deep=True),
        turn_state=updated_turn,
        message=analyzed_request.message,
    )


def _clarification_result(
    case_state: CaseState,
    turn_state: TurnState,
    analyzed_request: AnalyzedRequest,
) -> StateResult:
    """Persist request-analysis context and route to the shared clarification state."""
    updated_turn = turn_state.model_copy(
        update={
            "state": EnumAgentState.ANALYZE_REQUEST,
            "analyzed_request": analyzed_request.model_dump(mode="json"),
            "pending_state": EnumAgentState.ANALYZE_REQUEST,
            "pending_context": analyzed_request.model_dump(mode="json"),
            "clarification_question": analyzed_request.clarifying_question,
        }
    )

    return StateResult(
        next_state=EnumAgentState.ASK_CLARIFICATION,
        case_state=case_state.model_copy(deep=True),
        turn_state=updated_turn,
        message=analyzed_request.clarifying_question,
    )
