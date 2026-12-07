import json

from agent.state_machine.states.analyze_request.validation import (
    get_relationship_catalog,
    get_usable_tables,
)


def build_compact_schema() -> dict:
    """Build the smallest schema context needed to choose query sources."""
    return {
        table["table_name"]: {
            "purpose": table["description"],
            "row": table["row_meaning"],
            "columns": [
                {
                    "name": column["name"],
                    "type": column["type"],
                }
                for column in table["columns"]
            ],
        }
        for table in get_usable_tables()
    }


def get_detailed_relationships() -> dict:
    """{'{"facebook_event_checkin.person_id->person.id": {"left_column": "person_id", "left_table": "facebook_event_checkin", "right_column": "id", "right_table": "person", "type": "referenced_by"}, "get_fit_now_check_in.membership_id->get_fit_now_member.id": {"left_column": "membership_id", "left_table": "get_fit_now_check_in", "right_column": "id", "right_table": "get_fit_now_member", "type": "referenced_by"}, "get_fit_now_member.person_id->person.id": {"left_column": "person_id", "left_table": "get_fit_now_member", "right_column": "id", "right_table": "person", "type": "referenced_by"}, "income.ssn->person.ssn": {"left_column": "ssn", "left_table": "income", "right_column": "ssn", "right_table": "person", "type": "logical_link"}, "interview.person_id->person.id": {"left_column": "person_id", "left_table": "interview", "right_column": "id", "right_table": "person", "type": "referenced_by"}, "person.license_id->drivers_license.id": {"left_column": "license_id", "left_table": "person", "right_column": "id", "right_table": "drivers_license", "type": "foreign_key"}, "person.ssn->income.ssn": {"left_column": "ssn", "left_table": "person", "right_column": "ssn", "right_table": "income", "type": "logical_link"}}'}"""
    return {json.dumps(get_relationship_catalog(), ensure_ascii=False, sort_keys=True)}


def get_simplified_relationships() -> dict:
    """{'["facebook_event_checkin.person_id->person.id","get_fit_now_check_in.membership_id->get_fit_now_member.id","get_fit_now_member.person_id->person.id","income.ssn->person.ssn","interview.person_id->person.id","person.license_id->drivers_license.id","person.ssn->income.ssn"]'}"""
    return {json.dumps(sorted(get_relationship_catalog()), ensure_ascii=False, separators=(",", ":"))}


def build_analyze_request_prompt(case_context: dict) -> str:
    """Build the request-analysis prompt from trusted game and schema context."""
    return f"""
You analyze a SQL Murder Mystery player's request and identify the smallest trusted
database source plan needed to answer it.

Return the intent for exactly one query, requested facts, assumptions, ignored context,
and any missing information.
If the player must provide information that changes which records should be selected,
set status to "needs_clarification", ask one focused question, and leave the source plan
incomplete.

Do not ask for context that does not affect this query. For example, a city or crime date
is irrelevant when the current source plan queries a person by street name and address
number. A player may provide several investigation clues; choose the first answerable
step, describe it precisely in intent, and list unrelated clues in ignored_context.

Prefer status="ready" whenever one meaningful query is already possible. Never ask for
details about a later investigation step. In the example "find the last house on a street;
the resident is a witness to a murder", the current request is fully specified for a
person-address query. Crime date, city, witness identity, and crime report are irrelevant
to that first query and belong in ignored_context.

If status is "ready", choose one base_table and only relationship IDs required to answer
the request. Do not invent tables, columns, join conditions, or relationship IDs. Never
select or mention the internal solution table. Do not generate SQL.

The intent and requested_facts must describe only facts available from the selected source
plan. Do not claim that a query identifies a witness or murderer when its source data only
contains an address or name.

Case context:
{json.dumps(case_context, ensure_ascii=False, sort_keys=True)}

Compact table schema:
{json.dumps(build_compact_schema(), ensure_ascii=False, separators=(",", ":"))}

Registered relationships:
{get_simplified_relationships()}
"""
