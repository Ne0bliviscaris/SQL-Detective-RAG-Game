"""Separate, experiemntal approach, uses agent/ folder and DeepInfra's OpenAI-compatible API to select database tables for a user request. Uses gemma-4-26B-A4B-it model."""

import json
from typing import List, Optional

from dotenv import load_dotenv

from agent.llm import get_deepinfra_client, get_deepinfra_response
from agent.prompt import SCHEMA_AGENT_PROMPT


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
