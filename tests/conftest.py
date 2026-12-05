import pytest


class FakeCompletions:
    """Capture LLM calls and return one configured structured response."""

    def __init__(self, response) -> None:
        """Store the response returned by subsequent completion calls."""
        self.response = response
        self.calls = []

    def create(self, **kwargs):
        """Record completion arguments and return the configured response."""
        self.calls.append(kwargs)
        return self.response


class FakeClient:
    """Provide the OpenAI client shape required by LLM helpers."""

    def __init__(self, response) -> None:
        """Create a fake chat completions client for one response."""
        completions = FakeCompletions(response)
        self.chat = type("Chat", (), {"completions": completions})()


@pytest.fixture
def fake_client_factory():
    """Create a fake OpenAI client for one structured response."""
    return FakeClient

