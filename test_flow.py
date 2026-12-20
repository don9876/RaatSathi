from concurrent.futures import ThreadPoolExecutor
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient

import engine as e
from main import app, tick


@pytest.fixture
def c(monkeypatch, tmp_path):
    monkeypatch.setenv("DB_PATH", str(tmp_path / "test.db"))
    monkeypatch.setenv("OPERATOR_KEY", "fixture-all")
    monkeypatch.setenv("AGENT_PROVIDER", "off")
    for s in ["236", "251"]:
        monkeypatch.setenv("DESK_KEY_" + s, "fixture-" + s)
    with TestClient(app) as client:
        yield client


def key():
    return {"X-Request-Key": str(uuid4())}


def desk(s):
    return {"X-Desk-Key": "fixture-" + s}


def submit(c, k, **extra):
    n = dict(area="SKK", people=4, group="family")
    return c.post("/api/requests", headers=k, json=n | extra)


def inbox(c, s):
    return c.get("/api/desk", headers=desk(s)).json()


def act(c, s, o, d="accept"):
    return c.post(
        "/api/offers/" + o["offer_id"] + "/decision",
        headers=desk(s),
        json={"decision": d},
    )


def test_retry(c):
    k = key()
    d = submit(c, k).json()
    a = d["history"][0]["shelter_id"]
    assert a == "236" and submit(c, k).status_code == 200
    assert submit(c, k, people=2).status_code == 409
    o = inbox(c, a)["offers"][0]
    assert act(c, "251", o).status_code == 403
    assert act(c, a, o, "decline").status_code == 200
    assert act(c, a, o).status_code == 409
    assert act(c, "all", inbox(c, "all")["offers"][0]).status_code == 200
    assert c.get("/api/requests/current", headers=k).json()["state"] == "confirmed"


def test_cancel(c):
    k = key()
    submit(c, k)
    o = inbox(c, "all")["offers"][0]
    for _ in range(2):
        assert (
            c.post("/api/requests/current/cancel", headers=k).json()["state"]
            == "cancelled"
        )
    assert act(c, "all", o).status_code == 409


def test_timeout(c, monkeypatch):
    k = key()
    submit(c, k)
    clock = e.now
    for i in range(1, 4):
        o = inbox(c, "all")["offers"][0]
        monkeypatch.setattr(e, "now", lambda offset=0: clock(i * (e.TTL + 1) + offset))
        tick()
        assert act(c, "all", o).status_code == 409
    assert c.get("/api/requests/current", headers=k).json()["state"] == "exhausted"


def test_race(c):
    with e.transaction() as db:
        db.execute("update shelters set available=4 where id='236'")
    for _ in range(2):
        submit(c, key(), preferred="236")
    with ThreadPoolExecutor(2) as pool:
        assert sorted(
            pool.map(lambda o: act(c, "236", o).status_code, inbox(c, "236")["offers"])
        ) == [200, 409]
    assert inbox(c, "236")["available"] == 0 and len(inbox(c, "all")["offers"]) == 1


def test_inputs(c):
    assert c.get("/api/desk").status_code == 401
    for bad in [
        dict(area="0,0"),
        dict(people=0),
        dict(group="individual"),
    ]:
        assert submit(c, key(), **bad).status_code == 422


def test_draft(c):
    for text in ["Sarai Kale Khan mein chaar log hain, family", "सराय काले खां परिवार ४"]:
        assert c.post("/api/draft", json={"text": text}).json()["fields"] == dict(
            area="SKK", people=4, group="family"
        )
    assert (
        c.post("/api/draft", json={"text": "AV or SKK 3 or 4"}).json()["fields"] == {}
    )
    assert inbox(c, "236")["offers"] == []


def test_directory(c, tmp_path, monkeypatch):
    import directory

    records = c.get("/api/directory").json()["records"]
    assert len(records) >= 100
    assert all(
        set(r) == {"code", "name", "capacity", "night"} and len(r["night"]) == 7
        for r in records
    )
    cache = tmp_path / "cache.json"
    cache.write_text("old")
    monkeypatch.setattr(directory, "CACHE", cache)
    with pytest.raises(ValueError):
        directory.save("<html>offline</html>")
    assert cache.read_text() == "old"
    assert len(c.get("/api/catalog").json()["records"]) == len(records)


def test_large_group_and_skip(c):
    k = key()
    d = submit(c, k, area="28.6328,77.2197", people=8).json()
    assert len(d["upcoming"]) == 2
    url = "/api/requests/current/next/" + d["history"][0]["offer_id"]
    assert c.post(url, headers=key()).status_code == 409
    assert (
        c.post(url, headers=k).json()["history"][-1]["shelter_id"]
        == d["upcoming"][0]["id"]
    )
    assert c.post(url, headers=k).status_code == 409


def test_exhaustion(c):
    with e.transaction() as db:
        db.execute("update shelters set available=0")
    e.init()
    assert submit(c, key()).json()["state"] == "exhausted"


def test_conversation(c):
    memory = {}
    for text, missing in [
        ("Kashmere Gate family", "people"),
        ("चार", None),
    ]:
        d = c.post("/api/guide", json=dict(memory=memory, text=text)).json()
        assert d["ask"] == missing
        memory = d["memory"]
    assert len(d["choices"]) == 3 and not inbox(c, "all")["offers"]


def test_transcription(c, monkeypatch):
    import httpx

    path = "/api/transcribe?language=hi"
    args = dict(content=b"test recording", headers={"Content-Type": "audio/webm"})
    monkeypatch.setenv("AGENT_PROVIDER", "off")
    assert c.post(path, **args).status_code == 503
    monkeypatch.setenv("AGENT_PROVIDER", "groq")
    monkeypatch.setenv("GROQ_API_KEY", "fixture")

    async def post(self, url, **kwargs):
        assert kwargs["files"]["file"][1] == args["content"]
        assert kwargs["data"]["language"] == "hi"
        return httpx.Response(
            200, json={"text": "चार लोग"}, request=httpx.Request("POST", url)
        )

    monkeypatch.setattr(httpx.AsyncClient, "post", post)
    assert c.post(path, **args).json() == {"text": "चार लोग"}
    assert c.post(path, content=b"bad").status_code == 415


def test_order(c):
    k = key()
    d = submit(c, k, preferred="251", backups=["250", "236"]).json()
    assert d["history"][0]["shelter_id"] == "251"
    assert [x["id"] for x in d["upcoming"]] == ["250", "236"]
    assert submit(c, key(), preferred="251", backups=["251"]).status_code == 409
    assert submit(c, key(), backups=["999999"]).status_code == 409


def test_agent_plans_and_hands_off(c, monkeypatch):
    """Exercise the actual Strands tool loop with deterministic transport."""
    from openai.resources.chat.completions import AsyncCompletions
    from openai.types.chat import ChatCompletion
    import json

    for name, value in dict(
        AGENT_PROVIDER="groq",
        GROQ_API_KEY="fixture",
        MODEL_ID="fixture",
        AGENT_INTAKE_ENABLED="1",
    ).items():
        monkeypatch.setenv(name, value)
    calls = []

    async def mock(self, **kw):
        calls.append(kw)
        msg = {"role": "assistant", "content": "I put NS 161 first as requested."}
        step = len(calls)
        if step < 3:
            name, args = [
                (
                    "plan_shelter",
                    dict(area="KG", group="family", people=4),
                ),
                ("arrange_visits", dict(order=["161", "23", "629"])),
            ][step - 1]
            msg["tool_calls"] = [
                dict(
                    id="step" + str(step),
                    type="function",
                    function=dict(name=name, arguments=json.dumps(args)),
                )
            ]
        return ChatCompletion(
            id="guide",
            created=1,
            model="fixture",
            object="chat.completion",
            choices=[
                dict(
                    index=0,
                    message=msg,
                    finish_reason="tool_calls" if step < 3 else "stop",
                )
            ],
            usage=dict(prompt_tokens=10, completion_tokens=10, total_tokens=20),
        )

    monkeypatch.setattr(AsyncCompletions, "create", mock)
    p = c.post(
        "/api/guide",
        json={"text": "Family of 4, Kashmere Gate. Try 161 first."},
    ).json()
    assert p["reply"] == "I put NS 161 first as requested."
    assert p["mode"] == "groq" and p["arranged"] and len(calls) == 3
    assert [r["id"] for r in p["choices"]] == ["161", "23", "629"]
    assert not inbox(c, "all")["offers"]
    k = key()
    payload = dict(**p["memory"], preferred="161", backups=["23", "629"])
    assert submit(c, k, **payload).status_code == 201
    first = inbox(c, "all")["offers"][0]
    assert first["shelter_id"] == "161"
    act(c, "all", first, "decline")
    assert inbox(c, "all")["offers"][0]["shelter_id"] == "23"


def test_same_question_follows_stock(c):
    payload = {"text": "Family of 4 near Delhi Gate"}
    first = c.post("/api/guide", json=payload).json()
    assert first["total"] > 3
    top = first["choices"][0]["id"]
    with e.transaction() as db:
        db.execute("update shelters set available=0 where id=?", (top,))
    second = c.post("/api/guide", json=payload).json()
    assert second["total"] == first["total"] - 1
    assert second["choices"][0]["id"] != top
    assert top not in [r["id"] for r in second["choices"]]
    correction = c.post(
        "/api/guide",
        json={"memory": second["memory"], "text": "Actually alone in Dwarka Mor"},
    ).json()
    assert correction["memory"] == dict(area="DW", group="individual", people=1)
    unknown = c.post(
        "/api/guide", json={"text": "something unrelated", "memory": first["memory"]}
    ).json()
    assert unknown["unrecognized"] and not unknown["choices"]


def test_freeform_chat(c, monkeypatch):
    from openai.resources.chat.completions import AsyncCompletions
    from openai.types.chat import ChatCompletion
    import json

    for name, value in dict(
        AGENT_PROVIDER="groq",
        GROQ_API_KEY="fixture",
        MODEL_ID="fixture",
        AGENT_INTAKE_ENABLED="1",
    ).items():
        monkeypatch.setenv(name, value)

    async def reply(self, **kw):
        content = kw["messages"][-1]["content"]
        prompt = json.loads(
            content[0]["text"] if isinstance(content, list) else content
        )
        answer = prompt["history"][-1]["reply"] + " " + prompt["reply"]
        return ChatCompletion(
            id="conversation",
            created=1,
            model="fixture",
            object="chat.completion",
            choices=[
                dict(
                    index=0,
                    message=dict(role="assistant", content=answer),
                    finish_reason="stop",
                )
            ],
            usage=dict(prompt_tokens=10, completion_tokens=10, total_tokens=20),
        )

    monkeypatch.setattr(AsyncCompletions, "create", reply)
    d = c.post(
        "/api/guide",
        json={
            "text": "Can you explain?",
            "history": [{"user": "What is this?", "reply": "A Delhi directory."}],
        },
    ).json()
    assert d["reply"] == "A Delhi directory. Can you explain?"
    assert d["informational"] and not d["choices"]


@pytest.mark.parametrize(
    "text,count",
    [
        ("I'm alone near Anand Vihar", 1),
        ("Kashmere Gate 4", 4),
        ("आनंद विहार में चार लोग", 4),
        ("family of five near Delhi Gate", 5),
    ],
)
def test_complete_message_needs_no_followup(c, text, count):
    d = c.post("/api/guide", json={"text": text}).json()
    assert d["ask"] is None and d["choices"]
    assert d["memory"]["people"] == count
    assert d["memory"]["group"] == ("individual" if count == 1 else "family")
    assert not inbox(c, "all")["offers"]


def test_legacy_request_upgrade(c):
    k = key()
    original = submit(c, k).json()
    with e.transaction() as db:
        db.execute("alter table requests rename column submitted_at to consent_at")
    e.init()
    assert submit(c, k).json()["request_id"] == original["request_id"]
