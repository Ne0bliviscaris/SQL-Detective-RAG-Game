import os
from typing import Any, TypeVar

import instructor
from openai import OpenAI
from pydantic import BaseModel

from src.llm.available_models import GEMMA_4_26B

PydanticResponseModel = TypeVar("PydanticResponseModel", bound=BaseModel)


def get_deepinfra_client() -> OpenAI:
    """Create an Instructor client for DeepInfra's OpenAI-compatible API."""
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


def get_llm_response(
    client: OpenAI,
    output_model: type[PydanticResponseModel],
    messages: list[dict],
    llm_config: dict[str, Any] = GEMMA_4_26B,
    message_limit: int = 30,
) -> PydanticResponseModel:
    """Request a validated structured response using one configured model."""
    return client.chat.completions.create(
        messages=messages[-message_limit:],
        response_model=output_model,
        **llm_config,
    )
