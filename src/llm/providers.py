import os

import instructor
from openai import OpenAI

OPENAI_CLIENT: OpenAI | None = None


def deepinfra_client() -> OpenAI:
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


LLM_PROVIDERS_FACTORY = {
    "deepinfra": deepinfra_client,
}

CURRENT_LLM_PROVIDER = "deepinfra"


def get_openai_provider() -> OpenAI:
    """Return one lazily initialized OpenAI-compatible client."""
    global OPENAI_CLIENT

    if OPENAI_CLIENT is None:
        OPENAI_CLIENT = LLM_PROVIDERS_FACTORY[CURRENT_LLM_PROVIDER]()
    return OPENAI_CLIENT
