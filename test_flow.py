from concurrent.futures import ThreadPoolExecutor
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient

import engine as e
from main import app, tick


@pytest.fixture
def c(monkeypatch, tmp_path):
    monkeypatch.setenv("DB_PATH", str(tmp_path / "test.db"))
    for s in "ABCDEFGHI":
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
    assert submit(c, k).status_code == 201
    assert submit(c, k).status_code == 200
    assert submit(c, k, people=3).status_code == 409
    (a,) = inbox(c, "A")["offers"]
    assert act(c, "B", a).status_code == 403
    assert act(c, "A", a, "decline").status_code == 200
    (b,) = inbox(c, "B")["offers"]
    assert act(c, "B", b).json()["available"] == 0
    assert act(c, "A", a).status_code == 409
    assert c.get("/api/requests/current", headers=k).json()["state"] == "confirmed"


def test_cancel(c):
    k = key()
    assert submit(c, k, step_free=True).json()["history"][0]["shelter_id"] == "B"
    (b,) = inbox(c, "B")["offers"]
    for _ in range(2):
        assert (
            c.post("/api/requests/current/cancel", headers=k).json()["state"]
            == "cancelled"
        )
    assert act(c, "B", b).status_code == 409


def test_timeout(c, monkeypatch):
    k = key()
    submit(c, k)
    (a,) = inbox(c, "A")["offers"]
    clock = e.now
    monkeypatch.setattr(e, "now", lambda offset=0: clock(e.TTL + 1 + offset))
    tick()
    tick()
    assert act(c, "A", a).status_code == 409
    assert len(inbox(c, "B")["offers"]) == 1


def test_race(c):
    for _ in range(2):
        submit(c, key())
    with ThreadPoolExecutor(2) as pool:
        assert sorted(
            pool.map(lambda o: act(c, "A", o).status_code, inbox(c, "A")["offers"])
        ) == [200, 409]
    assert inbox(c, "A")["available"] == 0 and len(inbox(c, "B")["offers"]) == 1


def test_inputs(c):
    assert c.get("/api/desk").status_code == 401
    assert submit(c, key(), people=5).json()["state"] == "waiting"
    for bad in [dict(people=0), dict(consent=False), dict(group="individual")]:
        assert submit(c, key(), **bad).status_code == 422


def test_draft(c):
    for text in ["Sarai Kale Khan mein chaar log hain, family", "सराय काले खां परिवार ४"]:
        assert c.post("/api/draft", json={"text": text}).json()["fields"] == dict(
            area="SKK", people=4, group="family"
        )
    assert (
        c.post("/api/draft", json={"text": "AV or SKK 3 or 4"}).json()["fields"] == {}
    )
    assert inbox(c, "A")["offers"] == []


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
    assert inbox(c, "A")["available"] == 4


def test_large_group_and_skip(c):
    n = dict(area="AV", people=8, group="family", step_free=True, consent=False)
    choices = c.post("/api/matches", json=n).json()
    assert len(choices) == 5 and choices[0]["id"] == "F"
    k = key()
    d = submit(c, k, **(n | dict(consent=True))).json()
    o = d["history"][0]
    assert d["upcoming"] == choices[1:]
    url = "/api/requests/current/next/" + o["offer_id"]
    assert c.post(url, headers=key()).status_code == 409
    assert c.post(url, headers=k).json()["history"][-1]["shelter_id"] == "D"
    assert c.post(url, headers=k).status_code == 409
    assert not inbox(c, "F")["offers"]


def test_upgrade_and_exhaustion(c):
    with e.transaction() as db:
        db.execute("delete from shelters where id>'C'")
        db.execute("update shelters set available=0")
    e.init()
    assert inbox(c, "A")["available"] == 0
    assert inbox(c, "D")["available"] == 12
    with e.transaction() as db:
        db.execute("update shelters set available=0")
    assert submit(c, key()).json()["state"] == "exhausted"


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
