from pydantic import BaseModel

from src.llm.llm import get_llm_response


class ExampleResponse(BaseModel):
    """Represent a structured response used by LLM client tests."""

    message: str


def test_get_llm_response_uses_model_config_and_message_limit():
    response = ExampleResponse(message="Ready")

    class FakeCompletions:
        def __init__(self):
            self.kwargs = None

        def create(self, **kwargs):
            self.kwargs = kwargs
            return response

    class FakeClient:
        chat = type("Chat", (), {"completions": FakeCompletions()})()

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
        FakeClient(),
        ExampleResponse,
        messages,
        completion_kwargs,
        message_limit=2,
    )

    assert actual is response
    assert FakeClient.chat.completions.kwargs == {
        "messages": messages[-2:],
        "response_model": ExampleResponse,
        "model": "test-model",
        "temperature": 0.25,
        "max_retries": 1,
        "top_p": 0.9,
    }


def test_get_llm_response_omits_unconfigured_optional_kwargs():
    response = ExampleResponse(message="Ready")

    class FakeCompletions:
        def __init__(self):
            self.kwargs = None

        def create(self, **kwargs):
            self.kwargs = kwargs
            return response

    class FakeClient:
        chat = type("Chat", (), {"completions": FakeCompletions()})()

    get_llm_response(
        FakeClient(),
        ExampleResponse,
        [{"role": "user", "content": "question"}],
        {"model": "minimal-model"},
    )

    assert FakeClient.chat.completions.kwargs == {
        "messages": [{"role": "user", "content": "question"}],
        "response_model": ExampleResponse,
        "model": "minimal-model",
    }
