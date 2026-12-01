import os
from typing import List

import instructor
from openai import OpenAI

from agent.pipeline.table_choice_agent.data_model import TableSelectionTurn

MODEL = "google/gemma-4-26B-A4B-it"


def get_deepinfra_client() -> TableSelectionTurn:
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
