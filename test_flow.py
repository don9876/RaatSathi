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
    n = dict(area="SKK", people=4, group="family", step_free=False, consent=True)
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
    submit(c, k, step_free=True)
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
        dict(consent=False),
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
    d = submit(c, k, area="28.6328,77.2197", people=8, step_free=True).json()
    assert len(d["upcoming"]) == 2 and all(o["step_free"] for o in d["upcoming"])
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
        ("चार", "step_free"),
        ("no", None),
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
