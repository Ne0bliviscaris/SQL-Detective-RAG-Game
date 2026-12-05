from typing import Any, TypeVar

from openai import OpenAI
from pydantic import BaseModel

from src.llm.available_models import GEMMA_4_26B
from src.llm.providers import get_openai_provider

PydanticResponseModel = TypeVar("PydanticResponseModel", bound=BaseModel)


def get_llm_response(
    output_model: type[PydanticResponseModel],
    messages: list[dict],
    llm_config: dict[str, Any] = GEMMA_4_26B,
    message_limit: int = 30,
) -> PydanticResponseModel:
    """Request a validated structured response using one configured model."""
    return get_openai_provider().chat.completions.create(
        messages=messages[-message_limit:],
        response_model=output_model,
        **llm_config,
    )
