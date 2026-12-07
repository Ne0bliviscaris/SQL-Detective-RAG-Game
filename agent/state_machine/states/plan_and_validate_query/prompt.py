import json

from agent.state_machine.states.analyze_request.data_model import ValidatedQuerySources
from agent.state_machine.states.analyze_request.validation import (
    get_relationship_catalog,
    get_usable_tables,
)


def build_plan_query_prompt(
    player_question: str,
    analyzed_request: dict,
    query_sources: ValidatedQuerySources,
) -> str:
    """Build the query-planning prompt from one validated source plan."""
    tables_by_name = {table["table_name"]: table for table in get_usable_tables()}
    selected_schema = {
        table_name: tables_by_name[table_name]
        for table_name in query_sources.tables
    }
    relationship_catalog = get_relationship_catalog()
    selected_relationships = {
        relationship_id: relationship_catalog[relationship_id]
        for relationship_id in query_sources.relationship_ids
    }

    return f"""
You plan one SQLite read-only query for a SQL Murder Mystery player.

Return a structured QueryPlan. Do not generate SQL. The trusted source plan already owns
FROM and JOIN. Use only qualified column names from the supplied source tables, for
example "person.name" or "crime_scene_report.date".

The message describes only what this query will return, not the player's wider
investigation goal. Never say that the query identifies a witness, murderer, or crime
unless the selected columns and source plan directly establish that fact.

Plan:
- select: facts needed to answer the request,
- where: typed AND-connected filters,
- order_by: only when ordering is needed to answer correctly,
- semantic_limit: only a requested or logically required record limit.

Use analyzed_request.ignored_context only to avoid accidentally filtering on data that is
not represented in the selected source plan.

Use only these operators: =, !=, <, <=, >, >=, LIKE, IN, IS NULL, IS NOT NULL.
For LIKE, include the required percent signs in the value. For dates represented as
INTEGER, normalize the value according to the supplied column format.

If any missing condition would change the selected records, return
"needs_clarification" and ask one focused question. Otherwise return "ready".
Do not access, reference, or mention the solution table.

Player question:
{player_question}

Analyzed request:
{json.dumps(analyzed_request, ensure_ascii=False, sort_keys=True)}

Validated source plan:
{query_sources.model_dump_json()}

Allowed schema:
{json.dumps(selected_schema, ensure_ascii=False, separators=(",", ":"))}

Trusted relationships:
{json.dumps(selected_relationships, ensure_ascii=False, separators=(",", ":"))}
"""
