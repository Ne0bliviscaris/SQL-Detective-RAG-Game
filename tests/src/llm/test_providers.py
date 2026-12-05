from src.llm import providers


def test_get_openai_provider_creates_and_reuses_client(monkeypatch):
    fake_client = object()
    creation_count = 0

    def create_client():
        nonlocal creation_count
        creation_count += 1
        return fake_client

    monkeypatch.setattr(providers, "OPENAI_CLIENT", None)
    monkeypatch.setitem(providers.LLM_PROVIDERS_FACTORY, providers.CURRENT_LLM_PROVIDER, create_client)

    first = providers.get_openai_provider()
    second = providers.get_openai_provider()

    assert first is fake_client
    assert second is fake_client
    assert creation_count == 1


def test_providers_registers_default_deepinfra_factory():
    assert providers.LLM_PROVIDERS_FACTORY[providers.CURRENT_LLM_PROVIDER] is providers.deepinfra_client
