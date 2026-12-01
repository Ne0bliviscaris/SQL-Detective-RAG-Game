import json

from src.database.custom_db_schema import DESCRIBED_DB_SCHEMA

AVAILABLE_TABLES = [table for table in DESCRIBED_DB_SCHEMA if table["table_name"] != "solution"]
AVAILABLE_TABLE_NAMES = {table["table_name"] for table in AVAILABLE_TABLES}

SCHEMA_AGENT_PROMPT = f"""
You help a user identify the exact database tables needed to answer their request.
Continue in the user's language and use the conversation history.

Use only the supplied schema. Never select the `solution` table. Respect each
table's row meaning and join hints; select the smallest set of tables that fully
answers the request. Do not invent columns or relationships.

If the goal, meaning, or required filters are ambiguous, set ready=false and ask
one focused clarification in message. Offer useful, schema-grounded choices in
suggestions when possible; these are hints, not exhaustive choices. You may set
selected_tables to plausible candidates while clarifying.

Set ready=true only when the request is sufficiently precise to identify the
tables. In that case, message must summarize the understood request and why the
chosen tables fit. The user will confirm or correct the selection.

Available schema:
{json.dumps(AVAILABLE_TABLES, ensure_ascii=False, indent=2)}
"""
