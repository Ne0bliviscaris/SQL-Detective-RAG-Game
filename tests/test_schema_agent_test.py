import pytest

from schema_agent_test import (
    AVAILABLE_TABLE_NAMES,
    TableSelectionTurn,
    run_agent,
    validate_response,
)


def test_internal_solution_table_is_not_available():
    assert "solution" not in AVAILABLE_TABLE_NAMES


def test_rejects_tables_not_in_the_usable_schema():
    response = TableSelectionTurn(
        message="Gotowe",
        suggestions=[],
        selected_tables=["solution"],
        ready=True,
    )

    with pytest.raises(ValueError, match="outside the usable schema"):
        validate_response(response)


def test_ready_response_must_select_at_least_one_table():
    response = TableSelectionTurn(
        message="Gotowe",
        suggestions=[],
        selected_tables=[],
        ready=True,
    )

    with pytest.raises(ValueError, match="without choosing tables"):
        validate_response(response)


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
    user_replies = iter(["osoba", "tak"])
    monkeypatch.setattr("builtins.input", lambda _prompt: next(user_replies))
    selection = run_agent(client, "Szukam danych o osobie")

    assert selection == ["person"]
    assert len(client.chat.completions.calls) == 2
    assert all(call["max_retries"] == 2 for call in client.chat.completions.calls)
    assert client.chat.completions.calls[1]["messages"][-1] == {
        "role": "user",
        "content": "osoba",
    }
