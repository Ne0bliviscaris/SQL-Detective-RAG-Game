from agent.pipeline.pipeline_table_choice_agent import table_choice_agent
from agent.pipeline.table_choice_agent.data_model import TableSelectionTurn


def test_table_choice_agent_clarifies_then_waits_for_user_confirmation(monkeypatch):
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
    user_replies = iter(
        [
            "I am looking for information about a person",
            "person",
            "yes",
        ]
    )
    monkeypatch.setattr(
        "agent.pipeline.pipeline_table_choice_agent.get_deepinfra_client",
        lambda: client,
    )
    monkeypatch.setattr("builtins.input", lambda _prompt: next(user_replies))

    selection = table_choice_agent()

    assert selection == ["person"]
    assert len(client.chat.completions.calls) == 2
    assert all(call["max_retries"] == 2 for call in client.chat.completions.calls)
    assert client.chat.completions.calls[1]["messages"][-1] == {
        "role": "user",
        "content": "person",
    }
