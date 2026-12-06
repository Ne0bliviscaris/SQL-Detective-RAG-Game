from src.llm import providers


def test_get_openai_provider_creates_and_reuses_client(monkeypatch):
    fake_client = object()
    creation_count = 0

    def create_client():
        nonlocal creation_count
        creation_count += 1
        return fake_client

    monkeypatch.setattr(providers, "OPENAI_CLIENT", None)
    monkeypatch.setattr(providers.OpenAIProvider, "DEEPINFRA", create_client)

    first = providers.get_openai_provider()
    second = providers.get_openai_provider()

    assert first is fake_client
    assert second is fake_client
    assert creation_count == 1


def test_openai_provider_registers_available_factories():
    assert providers.OpenAIProvider.DEEPINFRA is providers.deepinfra_client
    assert providers.OpenAIProvider.OLLAMA is providers.ollama_client
