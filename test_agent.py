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
    assert client.get("/api/options").json()["intake_enabled"] is False
    res = client.post("/api/draft", json={"text": "Family SKK", "hosted": True})
    assert res.status_code == 503


@pytest.mark.parametrize(
    "path, tool_name, arguments, expected_fields",
    [
        (
            "/api/assistant",
            "search_directory",
            dict(location="Sarai Kale Khan", family=True, people=4),
            None,
        ),
        (
            "/api/draft",
            "suggest_intake",
            dict(area="SKK", group="family"),
            dict(area="SKK", group="family"),
        ),
        (
            "/api/draft",
            "suggest_intake",
            dict(area="AV", group="individual", people=4),
            dict(area="AV"),
        ),
        ("/api/draft", "suggest_intake", dict(area="SKK", people=9), {}),
    ],
)
def test_bedrock(client, monkeypatch, path, tool_name, arguments, expected_fields):
    for k, v in dict(
        AGENT_PROVIDER="bedrock",
        AGENT_INTAKE_ENABLED="1",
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
                    name=tool_name,
                    input=arguments,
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
    payload = {"text": "SKK family chaar log"}
    if path == "/api/draft":
        payload = {"text": "SKK family", "hosted": True}
        assert client.get("/api/options").json()["intake_enabled"] is True
        offline = client.post("/api/draft", json={"text": payload["text"]})
        assert offline.json()["mode"] == "offline keywords"
        assert not calls
    response = client.post(path, json=payload)
    assert response.status_code == 200, response.text
    assert len(calls) == 2 and "toolResult" in str(calls[-1])
    if path == "/api/draft":
        assert response.json() == {"fields": expected_fields, "mode": "hosted"}
    else:
        assert {r["code"] for r in response.json()["records"]} == {254, 255}
    assert "Fabricated" not in response.text


def test_error(client, monkeypatch):
    monkeypatch.setattr(assistant, "provider", lambda: "groq")
    monkeypatch.setenv("AGENT_INTAKE_ENABLED", "1")

    async def broken(*args):
        raise RuntimeError("sensitive")

    monkeypatch.setattr(assistant, "answer", broken)
    monkeypatch.setattr("intake.hosted_hints", broken)
    res = client.post("/api/assistant", json={"text": "AV"})
    assert res.status_code == 503 and "sensitive" not in res.text
    res = client.post("/api/draft", json={"text": "AV", "hosted": True})
    assert res.status_code == 503 and "sensitive" not in res.text


@pytest.mark.parametrize("hosted_intake", [False, True])
def test_groq(client, monkeypatch, hosted_intake):
    from openai.resources.chat.completions import AsyncCompletions
    from openai.types.chat import ChatCompletion

    monkeypatch.setenv("AGENT_PROVIDER", "groq")
    monkeypatch.setenv("AGENT_INTAKE_ENABLED", "1")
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
                        "name": "suggest_intake"
                        if hosted_intake
                        else "search_directory",
                        "arguments": (
                            '{"area":"AV","people":3,"group":"family"}'
                            if hosted_intake
                            else '{"location":"254"}'
                        ),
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
    if hosted_intake:
        res = client.post(
            "/api/draft", json={"text": "AV teen log family", "hosted": True}
        )
    else:
        res = client.post("/api/assistant", json={"text": "NS 254"})
    assert res.status_code == 200 and len(calls) == 2
    if hosted_intake:
        assert res.json()["fields"] == dict(area="AV", people=3, group="family")
    else:
        assert res.json()["records"][0]["code"] == 254
