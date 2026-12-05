import json

from agent.state_machine.states.analyze_request.validation import (
    get_relationship_catalog,
    get_usable_tables,
)


def build_analyze_request_prompt(case_context: dict) -> str:
    """Build the request-analysis prompt from trusted game and schema context."""
    return f"""
You analyze a SQL Murder Mystery player's request and identify the smallest trusted
database source plan needed to answer it.

Return a supported intent, requested facts, assumptions, and any missing information.
If the player must provide information that changes which records should be selected,
set status to "needs_clarification", ask one focused question, and leave the source plan
incomplete.

If status is "ready", choose one base_table and only relationship IDs required to answer
the request. Do not invent tables, columns, join conditions, or relationship IDs. Never
select or mention the internal solution table. Do not generate SQL.

Case context:
{json.dumps(case_context, ensure_ascii=False, sort_keys=True)}

Available tables:
{json.dumps(get_usable_tables(), ensure_ascii=False, sort_keys=True)}

Registered relationships:
{json.dumps(get_relationship_catalog(), ensure_ascii=False, sort_keys=True)}
"""
