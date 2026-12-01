"""Separate, experiemntal approach, uses agent/ folder and DeepInfra's OpenAI-compatible API to select database tables for a user request. Uses gemma-4-26B-A4B-it model."""

from typing import List, Optional

from dotenv import load_dotenv

from agent.llm import get_deepinfra_client, get_deepinfra_response
from agent.prompt import SCHEMA_AGENT_PROMPT


def read_user_message(prompt: str) -> str:
    """Read a non-empty message from the user."""
    while True:
        message = input(prompt).strip()
        if message:
            return message
        print("Message cannot be empty.")


def display_agent_response(response):
    """Display the agent's message and any suggestions to the user."""
    print(f"\nAgent: {response.message}")
    if response.suggestions:
        print("Available options:")
        for suggestion in response.suggestions:
            print(f"- {suggestion}")


def table_choice_agent() -> None:
    initial_request = read_user_message("What are you looking for in the database?: ")
    if initial_request.lower() in {"/quit", "quit", "exit"}:
        return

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

        messages.extend(
            [
                {"role": "assistant", "content": response.model_dump_json()},
                {"role": "user", "content": user_message},
            ]
        )


if __name__ == "__main__":
    load_dotenv()
    selected_tables = table_choice_agent()
    print("Final selected tables:", selected_tables)
