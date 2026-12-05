import os
from typing import List

import instructor
from openai import OpenAI
from pydantic import BaseModel

MODEL = "google/gemma-4-26B-A4B-it"


def get_deepinfra_client() -> OpenAI:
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


def get_llm_response(client: OpenAI, output_model: BaseModel, messages: List[dict]) -> BaseModel:
    """Get LLM response from DeepInfra's OpenAI-compatible API, using the schema agent prompt."""
    return client.chat.completions.create(
        model=MODEL,
        messages=messages[-30:],  # Keep only the last 30 messages to avoid exceeding context length
        response_model=output_model,
        temperature=0.0,
        max_retries=2,
    )
