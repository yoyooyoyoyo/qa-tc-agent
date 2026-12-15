import pytest

from app.core import llm_client
from app.core.llm_client import AnthropicLLMClient, get_llm_client


class FakeResponse:
    def __init__(self, payload):
        self._payload = payload

    def raise_for_status(self):
        return None

    def json(self):
        return self._payload


def test_requires_api_key(monkeypatch):
    monkeypatch.setenv("LLM_PROVIDER", "anthropic")
    with pytest.raises(ValueError):
        get_llm_client()


def test_payload_uses_forced_tool_and_cached_policy(monkeypatch):
    monkeypatch.setenv("ANTHROPIC_API_KEY", "test-key")
    captured = {}

    def fake_post(url, headers, json, timeout):
        captured.update(url=url, headers=headers, json=json)
        return FakeResponse(
            {
                "content": [
                    {"type": "tool_use", "name": "test_design_result", "input": {"boundary_values": [], "design_notes": ["ok"]}}
                ],
                "usage": {"input_tokens": 10, "cache_read_input_tokens": 2000, "output_tokens": 5},
                "stop_reason": "tool_use",
            }
        )

    monkeypatch.setattr(llm_client.requests, "post", fake_post)
    client = AnthropicLLMClient()
    result = client.design_tests(requirements=[], prompt="<policy_context>\n정책\n</policy_context>\n\n설계 표를 만들어라")

    body = captured["json"]
    assert captured["url"].endswith("/v1/messages")
    assert captured["headers"]["x-api-key"] == "test-key"
    assert body["tool_choice"] == {"type": "tool", "name": "test_design_result"}
    assert body["tools"][0]["input_schema"]["required"]
    first, second = body["messages"][0]["content"]
    assert first["cache_control"] == {"type": "ephemeral"} and "정책" in first["text"]
    assert "cache_control" not in second and second["text"].startswith("설계 표")
    assert result["design_notes"] == ["ok"]
    assert client.last_usage["cache_read_input_tokens"] == 2000


def test_truncated_response_raises_clear_error(monkeypatch):
    monkeypatch.setenv("ANTHROPIC_API_KEY", "test-key")
    client = AnthropicLLMClient()
    with pytest.raises(ValueError, match="max_tokens"):
        client.parse_response("generate", {"content": [{"type": "text", "text": "..."}], "stop_reason": "max_tokens"})
