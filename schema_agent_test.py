import json
import os
from typing import List, Optional

import instructor
from dotenv import load_dotenv
from openai import OpenAI
from pydantic import BaseModel, Field, field_validator, model_validator

from src.database.custom_db_schema import DESCRIBED_DB_SCHEMA

MODEL = "google/gemma-4-26B-A4B-it"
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


class TableSelectionTurn(BaseModel):
    """One clarification or table-selection response from the agent."""

    message: str = Field(description="Message to show the user in their language.")
    suggestions: List[str] = Field(description="Optional answer choices based only on the supplied schema.")
    selected_tables: List[str] = Field(description="Current candidate tables, using their exact schema names.")
    ready: bool = Field(description="True only when the user's goal and required tables are clear.")

    @field_validator("selected_tables")
    @classmethod
    def validate_selected_tables(cls, tables: List[str]) -> List[str]:
        invalid_tables = set(tables) - AVAILABLE_TABLE_NAMES
        if invalid_tables:
            raise ValueError("Unknown tables: " + ", ".join(sorted(invalid_tables)))
        return tables

    @model_validator(mode="after")
    def validate_ready_selection(self) -> "TableSelectionTurn":
        if self.ready and not self.selected_tables:
            raise ValueError("A ready response must select at least one table.")
        return self


def get_deepinfra_client(messages: Optional[List[dict]] = None) -> TableSelectionTurn:
    """Get LLM response from DeepInfra's OpenAI-compatible API, using the schema agent prompt."""
    api_key = os.getenv("DEEPINFRA_API_KEY")
    if not api_key:
        raise RuntimeError("Set DEEPINFRA_API_KEY in the environment or in the repository .env file.")

    return instructor.from_openai(
        OpenAI(
            base_url="https://api.deepinfra.com/v1/openai",
            api_key=api_key,
        ),
        mode=instructor.Mode.JSON,
    )


def get_deepinfra_response(client: OpenAI, messages: List[dict]) -> TableSelectionTurn:
    """Get LLM response from DeepInfra's OpenAI-compatible API, using the schema agent prompt."""
    return client.chat.completions.create(
        model=MODEL,
        messages=messages[-30:],  # Keep only the last 30 messages to avoid exceeding context length
        response_model=TableSelectionTurn,
        temperature=0.0,
        max_retries=2,
    )


def read_user_message(prompt: str) -> str:
    while True:
        message = input(prompt).strip()
        if message:
            return message
        print("Message cannot be empty.")


def run_agent(initial_request: str) -> Optional[List[str]]:
    messages = [
        {"role": "system", "content": SCHEMA_AGENT_PROMPT},
        {"role": "user", "content": initial_request},
    ]
    client = get_deepinfra_client()

    while True:
        response = get_deepinfra_response(client, messages)
        display_agent_response(response)

        # Finish if user confirms the selection
        if response.ready:
            print("Selected tables: " + ", ".join(response.selected_tables))
            user_message = read_user_message("Type 'yes' to confirm, or describe a correction (/quit to exit): ")
            if user_message.lower() in {"yes", "y"}:
                return response.selected_tables

        # Continue asking for clarification
        else:
            if response.selected_tables:
                print("Current candidates: " + ", ".join(response.selected_tables))
            user_message = read_user_message("You: ")

        if user_message.lower() in {"/quit", "quit", "exit"}:
            return None

        messages.extend(
            [
                {"role": "assistant", "content": response.model_dump_json()},
                {"role": "user", "content": user_message},
            ]
        )


def display_agent_response(response):
    """Display the agent's message and any suggestions to the user."""
    print(f"\nAgent: {response.message}")
    if response.suggestions:
        print("Available options:")
        for suggestion in response.suggestions:
            print(f"- {suggestion}")


def main() -> None:
    load_dotenv()
    initial_request = read_user_message("What are you looking for in the database? (/quit to exit): ")
    if initial_request.lower() in {"/quit", "quit", "exit"}:
        return

    selected_tables = run_agent(initial_request)
    if selected_tables is not None:
        print("\nConfirmed selection: " + ", ".join(selected_tables))


if __name__ == "__main__":
    main()
