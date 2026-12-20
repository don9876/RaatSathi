import pytest
from fastapi.testclient import TestClient
from main import app
import assistant
from botocore.client import BaseClient


@pytest.fixture
def client(monkeypatch):
    monkeypatch.setenv("AGENT_PROVIDER", "off")
    return TestClient(app)


def test_disabled(client):
    assert client.post("/api/assistant", json={"text": "Family SKK"}).status_code == 503
    assert client.get("/api/directory").status_code == 200


def test_bedrock(client, monkeypatch):
    for k, v in dict(
        AGENT_PROVIDER="bedrock",
        MODEL_ID="amazon.nova-lite-v1:0",
        AWS_REGION="us-east-1",
        AWS_ACCESS_KEY_ID="fake",
        AWS_SECRET_ACCESS_KEY="fake",
    ).items():
        monkeypatch.setenv(k, v)
    calls = []

    def mock(self, operation, params):
        assert operation == "Converse"
        calls.append(params)
        first = len(calls) == 1
        block = (
            {
                "toolUse": dict(
                    toolUseId="test123",
                    name="search_directory",
                    input=dict(location="Sarai Kale Khan", family=True, people=4),
                )
            }
            if first
            else {"text": "Fabricated booking"}
        )
        return dict(
            output=dict(message=dict(role="assistant", content=[block])),
            stopReason="tool_use" if first else "end_turn",
            usage=dict(inputTokens=10, outputTokens=5, totalTokens=15),
            metrics=dict(latencyMs=4),
        )

    monkeypatch.setattr(BaseClient, "_make_api_call", mock)
    response = client.post("/api/assistant", json={"text": "SKK family chaar log"})
    assert response.status_code == 200, response.text
    assert len(calls) == 2 and "toolResult" in str(calls[-1])
    assert {r["code"] for r in response.json()["records"]} == {254, 255}
    assert "Fabricated" not in response.text


def test_error(client, monkeypatch):
    monkeypatch.setattr(assistant, "provider", lambda: "groq")

    async def broken(*args):
        raise RuntimeError("sensitive")

    monkeypatch.setattr(assistant, "answer", broken)
    res = client.post("/api/assistant", json={"text": "AV"})
    assert res.status_code == 503 and "sensitive" not in res.text


def test_groq(client, monkeypatch):
    from openai.resources.chat.completions import AsyncCompletions
    from openai.types.chat import ChatCompletion

    monkeypatch.setenv("AGENT_PROVIDER", "groq")
    monkeypatch.setenv("GROQ_API_KEY", "fake")
    monkeypatch.setenv("MODEL_ID", "fixture")
    calls = []

    async def mock(self, **kwargs):
        assert self._client.base_url.host == "api.groq.com"
        calls.append(kwargs)
        first = len(calls) == 1
        msg = {"role": "assistant", "content": "OK"}
        if first:
            msg["tool_calls"] = [
                {
                    "id": "call_1",
                    "type": "function",
                    "function": {
                        "name": "search_directory",
                        "arguments": '{"location":"254"}',
                    },
                }
            ]
        return ChatCompletion(
            id="test",
            created=1,
            model="fixture",
            object="chat.completion",
            choices=[
                dict(
                    index=0,
                    message=msg,
                    finish_reason="tool_calls" if first else "stop",
                )
            ],
            usage=dict(prompt_tokens=10, completion_tokens=10, total_tokens=20),
        )

    monkeypatch.setattr(AsyncCompletions, "create", mock)
    res = client.post("/api/assistant", json={"text": "NS 254"})
    assert res.status_code == 200 and len(calls) == 2
    assert res.json()["records"][0]["code"] == 254
