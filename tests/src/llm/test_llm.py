from pydantic import BaseModel

from src.llm.llm import get_llm_response
from src.llm import providers


class ExampleResponse(BaseModel):
    """Represent a structured response used by LLM client tests."""

    message: str


def test_get_llm_response_uses_default_client_model_config_and_message_limit(monkeypatch):
    response = ExampleResponse(message="Ready")
    received_kwargs = {}

    def create(**kwargs):
        received_kwargs.update(kwargs)
        return response

    fake_completions = type("Completions", (), {"create": staticmethod(create)})()
    fake_chat = type("Chat", (), {"completions": fake_completions})()
    fake_client = type("FakeClient", (), {"chat": fake_chat})()
    monkeypatch.setattr(providers, "OPENAI_CLIENT", fake_client)

    completion_kwargs = {
        "model": "test-model",
        "temperature": 0.25,
        "max_retries": 1,
        "top_p": 0.9,
    }
    messages = [
        {"role": "user", "content": "one"},
        {"role": "user", "content": "two"},
        {"role": "user", "content": "three"},
    ]

    actual = get_llm_response(
        output_model=ExampleResponse,
        messages=messages,
        llm_config=completion_kwargs,
        message_limit=2,
    )

    assert actual is response
    assert received_kwargs == {
        "messages": messages[-2:],
        "response_model": ExampleResponse,
        "model": "test-model",
        "temperature": 0.25,
        "max_retries": 1,
        "top_p": 0.9,
    }


def test_get_llm_response_omits_unconfigured_optional_kwargs(monkeypatch):
    response = ExampleResponse(message="Ready")
    received_kwargs = {}

    def create(**kwargs):
        received_kwargs.update(kwargs)
        return response

    fake_completions = type("Completions", (), {"create": staticmethod(create)})()
    fake_chat = type("Chat", (), {"completions": fake_completions})()
    fake_client = type("FakeClient", (), {"chat": fake_chat})()
    monkeypatch.setattr(providers, "OPENAI_CLIENT", fake_client)

    get_llm_response(
        output_model=ExampleResponse,
        messages=[{"role": "user", "content": "question"}],
        llm_config={"model": "minimal-model"},
    )

    assert received_kwargs == {
        "messages": [{"role": "user", "content": "question"}],
        "response_model": ExampleResponse,
        "model": "minimal-model",
    }
