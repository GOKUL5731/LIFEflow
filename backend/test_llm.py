import asyncio
from app.intelligence.llm_provider import LLMProviderFactory, LLMMessage

def test_model_readiness():
    from unittest.mock import patch
    from app.intelligence.llm_provider import OllamaProvider
    with patch("httpx.Client") as factory:
        response = factory.return_value.__enter__.return_value.get.return_value
        response.json.return_value = {"models": [{"name": "demo:latest"}]}
        assert OllamaProvider(model="demo").is_configured()
        assert not OllamaProvider(model="missing").is_configured()
        response.json.return_value = {"models": []}
        assert not OllamaProvider(model="demo").is_configured()


def test_local_fallback():
    provider = LLMProviderFactory.create_provider("fallback", {})
    result = asyncio.run(provider.chat_completion([LLMMessage(role="user", content="What am I missing?")]))
    assert result.provider == "fallback" and result.content.strip()


async def live_smoke():
    provider = LLMProviderFactory.get_default_provider()
    messages = [LLMMessage(role='user', content='What am I missing?')]
    result = await provider.chat_completion(messages)
    print('Response:', result.content)
    print('Provider:', result.provider)

if __name__ == "__main__":
    asyncio.run(live_smoke())
