import json

from bot.openai_provider import OpenAIProvider


def test_parse_json_with_wrapped_text():
    provider = OpenAIProvider(config={"ai": {}})
    parsed = provider._parse_json("前置说明\n" + json.dumps({"ok": True}, ensure_ascii=False) + "\n后置说明")
    assert parsed == {"ok": True}


def test_anthropic_compat_has_no_openai_client():
    provider = OpenAIProvider(
        config={
            "ai": {
                "provider": "anthropic_compat",
                "api_key": "test-key",
                "base_url": "https://gpt-agent.cc/v1",
                "text_model": "claude-sonnet-4-6",
            }
        }
    )
    assert provider.client is None
    assert provider.provider == "anthropic_compat"
