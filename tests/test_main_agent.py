import pytest

from agent.data_model import TableSelectionTurn
from agent.prompt import AVAILABLE_TABLE_NAMES
from main_agent import (
    run_agent,
)


def test_internal_solution_table_is_not_available():
    assert "solution" not in AVAILABLE_TABLE_NAMES


def test_rejects_tables_not_in_the_usable_schema():
    with pytest.raises(ValueError, match="Unknown tables: solution"):
        TableSelectionTurn(
            message="Gotowe",
            suggestions=[],
            selected_tables=["solution"],
            ready=True,
        )


def test_ready_response_must_select_at_least_one_table():
    with pytest.raises(ValueError, match="must select at least one table"):
        TableSelectionTurn(
            message="Gotowe",
            suggestions=[],
            selected_tables=[],
            ready=True,
        )


def test_agent_clarifies_then_waits_for_user_confirmation(monkeypatch):
    clarification = TableSelectionTurn(
        message="Czy interesują Cię informacje o osobie, czy o jej licencji?",
        suggestions=["osoba", "prawo jazdy"],
        selected_tables=[],
        ready=False,
    )
    final_selection = TableSelectionTurn(
        message="Szukasz danych o osobie, więc wystarczy tabela person.",
        suggestions=[],
        selected_tables=["person"],
        ready=True,
    )

    class FakeCompletions:
        def __init__(self):
            self.responses = iter([clarification, final_selection])
            self.calls = []

        def create(self, **kwargs):
            self.calls.append(kwargs)
            return next(self.responses)

    class FakeClient:
        def __init__(self):
            self.chat = type(
                "Chat",
                (),
                {"completions": FakeCompletions()},
            )()

    client = FakeClient()
    user_replies = iter(["person", "yes"])
    monkeypatch.setattr("main_agent.get_deepinfra_client", lambda: client)
    monkeypatch.setattr("builtins.input", lambda _prompt: next(user_replies))
    selection = run_agent("I am looking for information about a person")

    assert selection == ["person"]
    assert len(client.chat.completions.calls) == 2
    assert all(call["max_retries"] == 2 for call in client.chat.completions.calls)
    assert client.chat.completions.calls[1]["messages"][-1] == {
        "role": "user",
        "content": "person",
    }
