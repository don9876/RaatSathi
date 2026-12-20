import concierge
import httpx
from fastapi import Request
import asyncio
import hashlib
import logging
import os
import secrets
from contextlib import asynccontextmanager
from typing import Literal

from fastapi import Depends, FastAPI, Header, HTTPException, Response
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import UUID4, BaseModel, ConfigDict, Field

import engine as e
import assistant
import intake
import geography as geo
from pydantic import field_validator


def tick():
    with e.transaction() as db:
        e.sweep(db)


async def timer():
    while True:
        await asyncio.sleep(1)
        try:
            await asyncio.to_thread(tick)
        except Exception:
            logging.exception("Expiry sweep failed")


@asynccontextmanager
async def lifespan(app):
    ids = [d["id"] for d in e.SEED["shelters"]]
    keys = {os.getenv("DESK_KEY_" + s) or secrets.token_hex(16): s for s in ids}
    app.state.operator = os.getenv("OPERATOR_KEY") or secrets.token_hex(16)
    if len(app.state.operator) < 8 or app.state.operator in keys:
        raise ValueError("Use a distinct operator key")
    if len(keys) != len(ids) or min(map(len, keys)) < 8:
        raise ValueError("Set distinct desk keys of at least eight characters")
    app.state.keys = keys
    e.init()
    tick()
    task = asyncio.create_task(timer())
    try:
        yield
    finally:
        task.cancel()
        await asyncio.gather(task, return_exceptions=True)


app = FastAPI(title="RaatSaathi • Simulation", lifespan=lifespan)
app.mount("/static", StaticFiles(directory=e.ROOT / "web"))


@app.get("/", include_in_schema=False)
@app.get("/desk", include_in_schema=False)
def site():
    return FileResponse(e.ROOT / "web/index.html")


@app.middleware("http")
async def no_cache(request, call_next):
    response = await call_next(request)
    response.headers["Cache-Control"] = "no-store"
    return response


class Need(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    area: str
    preferred: str | None = None
    backups: list[str] = Field(default_factory=list, max_length=2)

    @field_validator("area")
    @classmethod
    def check(cls, v):
        geo.origin(v)
        return v

    people: int = Field(ge=1, le=8)
    group: Literal["family", "individual"]
    step_free: bool
    consent: bool


class Decision(BaseModel):
    decision: Literal["accept", "decline"]


def key(x_request_key: UUID4 | None = Header(None)):
    if not x_request_key:
        raise HTTPException(401, "Missing request key")
    return hashlib.sha256(x_request_key.bytes).hexdigest()


def desk(x_desk_key: str = Header("")):
    if secrets.compare_digest(x_desk_key.encode(), app.state.operator.encode()):
        return "*"
    for token, sid in app.state.keys.items():
        if secrets.compare_digest(token.encode(), x_desk_key.encode()):
            return sid
    raise HTTPException(401, "Check your desk key")


def status(db, k, cancel=False):
    r = db.execute("select * from requests where key_hash=?", (k,)).fetchone()
    if not r:
        raise HTTPException(404, "Request not found")
    if cancel and r["state"] != "cancelled":
        if r["state"] != "waiting":
            raise HTTPException(409, "Request already closed")
        e.close(
            db,
            db.execute(
                "select * from offers where request_id=? and state='pending'",
                (r["id"],),
            ).fetchone(),
            "cancelled",
        )
        return status(db, k)
    rows = db.execute(
        """select o.id as offer_id,shelter_id,label,state as outcome,created_at,expires_at,decided_at
 from offers o join shelters s on s.id=o.shelter_id where request_id=? order by o.rowid""",
        (r["id"],),
    )
    return dict(
        request_id=r["id"],
        state=r["state"],
        area=r["area"],
        people=r["people"],
        group=r["group_type"],
        step_free=bool(r["step_free"]),
        server_time=e.now(),
        upcoming=e.remaining(db, r) if r["state"] == "waiting" else [],
        history=list(map(dict, rows)),
    )


def hosted_intake_enabled(provider):
    return provider != "off" and os.getenv("AGENT_INTAKE_ENABLED") == "1"


@app.get("/api/options")
def options():
    provider = assistant.provider()
    return dict(
        areas=e.SEED["areas"],
        voice_enabled=voice_enabled(),
        agent_enabled=provider != "off",
        intake_enabled=hosted_intake_enabled(provider),
        provider=provider,
        poll_seconds=2,
        offer_ttl_seconds=e.TTL,
    )


@app.post("/api/matches")
def preview(n: Need):
    with e.transaction() as db:
        return e.matches(
            db, n.area, n.people, n.group, n.step_free, preferred=n.preferred
        )


@app.post("/api/requests/current/next/{oid}")
def skip(oid: str, k=Depends(key)):
    with e.transaction() as db:
        o = db.execute(
            """select o.* from offers o join requests r on r.id=o.request_id
        where r.key_hash=? and o.id=? and o.state='pending'""",
            (k, oid),
        ).fetchone()
        if not o or not e.remaining(
            db,
            db.execute(
                "select * from requests where id=?", (o["request_id"],)
            ).fetchone(),
        ):
            raise HTTPException(409, "Options changed")
        db.execute(
            "update offers set state='cancelled',decided_at=? where id=?",
            (e.now(), oid),
        )
        e.advance(db, o["request_id"])
        return status(db, k)


@app.post("/api/requests")
def create(n: Need, response: Response, k=Depends(key)):
    if not n.consent or (n.group == "individual" and n.people != 1):
        raise HTTPException(422, "Check group size and consent")
    with e.transaction() as db:
        args = (
            n.area,
            ",".join(n.backups),
            n.preferred,
            n.people,
            n.group,
            n.step_free,
        )
        prev = db.execute(
            "select area,backups,preferred,people,group_type,step_free from requests where key_hash=?",
            (k,),
        ).fetchone()
        if prev:
            if tuple(prev) != args:
                raise HTTPException(409, "Key already used")
        else:
            ids = ([n.preferred] if n.preferred else []) + n.backups
            eligible = {
                r["id"] for r in e.matches(db, n.area, n.people, n.group, n.step_free)
            }
            if len(ids) != len(set(ids)) or not set(ids) <= eligible:
                raise HTTPException(409, "Options changed. Review available shelters.")
            rid = secrets.token_hex(12)
            db.execute(
                "insert into requests values(?,?,?,?,?,?,?,?,?,'waiting',?)",
                (rid, k, *args, e.now(), e.now()),
            )
            e.advance(db, rid)
            response.status_code = 201
        return status(db, k)


@app.get("/api/requests/current")
def current(k=Depends(key)):
    with e.transaction() as db:
        return status(db, k)


@app.post("/api/requests/current/cancel")
def cancel(k=Depends(key)):
    with e.transaction() as db:
        return status(db, k, True)


@app.get("/api/desk")
def inbox(s=Depends(desk)):
    if s == "*":
        with e.transaction() as db:
            rows = db.execute(
                """select o.id offer_id,o.shelter_id,s.label,s.available,r.area,r.people,r.group_type as 'group',r.step_free,o.expires_at from offers o join requests r on r.id=o.request_id join shelters s on s.id=o.shelter_id where o.state='pending' order by expires_at"""
            )
            return dict(
                server_time=e.now(),
                offers=[
                    dict(row)
                    for row in rows
                    if e.allowed(row["shelter_id"], "ReadInbox", row["shelter_id"])
                ],
                totals=dict(
                    db.execute("select state,count(*) from requests group by state")
                ),
            )
    if not e.allowed(s, "ReadInbox", s):
        raise HTTPException(403)
    with e.transaction() as db:
        info = db.execute(
            "select label,available from shelters where id=?", (s,)
        ).fetchone()
        rows = db.execute(
            """select o.id as offer_id,r.area,r.people,r.group_type as 'group',r.step_free,o.expires_at
  from offers o join requests r on r.id=o.request_id where o.shelter_id=? and o.state='pending' order by expires_at""",
            (s,),
        )
        return dict(
            shelter_id=s,
            **info,
            server_time=e.now(),
            offers=[{**r, "step_free": bool(r["step_free"])} for r in rows],
        )


@app.post("/api/offers/{oid}/decision")
def act(oid: str, d: Decision, s=Depends(desk)):
    with e.transaction() as db:
        row = db.execute("select shelter_id from offers where id=?", (oid,)).fetchone()
        if not row:
            raise HTTPException(404)
        if s == "*":
            s = row[0]
        if not e.allowed(s, "Decide", row[0]):
            raise HTTPException(403, "Wrong desk")
        outcome = e.decide(db, oid, d.decision == "accept")
        remaining = db.execute(
            "select available from shelters where id=?", (s,)
        ).fetchone()[0]
    # Return the conflict only after committing any fallback.
    if outcome == "closed":
        raise HTTPException(409, "Offer closed")
    return dict(offer_id=oid, outcome=outcome, available=remaining)


class TextDraft(BaseModel):
    text: str = Field(min_length=1, max_length=400)


class IntakeDraft(TextDraft):
    hosted: bool = False


@app.post("/api/draft")
async def draft(body: IntakeDraft):
    if not body.hosted:
        return {"fields": intake.hints(body.text), "mode": "offline keywords"}
    provider = assistant.provider()
    if not hosted_intake_enabled(provider):
        raise HTTPException(503, "Hosted intake disabled")
    try:
        fields = await asyncio.wait_for(
            intake.hosted_hints(body.text, provider), timeout=25
        )
    except Exception as exc:
        logging.getLogger("uvicorn.error").warning(
            "Intake failure %s %s", provider, type(exc).__name__
        )
        raise HTTPException(503, "Use the offline helper or fill in the form") from None
    return {"fields": fields, "mode": "hosted"}


@app.get("/directory", include_in_schema=False)
def directory_page():
    return site()


@app.get("/api/directory")
def directory_data():
    return FileResponse(e.ROOT / "directory.json", media_type="application/json")


@app.post("/api/assistant")
async def assisted_search(body: TextDraft):
    name = assistant.provider()
    if name == "off":
        raise HTTPException(503, "Hosted search disabled")
    try:
        result = await asyncio.wait_for(assistant.answer(body.text, name), timeout=25)
    except Exception as exc:
        logging.getLogger("uvicorn.error").warning(
            "Search failure %s %s", name, type(exc).__name__
        )
        raise HTTPException(503, "Use manual search") from None
    logging.getLogger("uvicorn.error").info(
        "Strands %s search calls=%s", name, result.get("searches", 0)
    )
    return result


def voice_enabled():
    return os.getenv("AGENT_PROVIDER") == "groq" and bool(os.getenv("GROQ_API_KEY"))


@app.post("/api/transcribe")
async def transcribe(request: Request, language: Literal["hi", "en"]):
    if not voice_enabled():
        raise HTTPException(503, "Voice transcription is disabled.")
    mime = request.headers.get("content-type", "").split(";")[0]
    ext = {"audio/webm": "webm", "audio/mp4": "m4a", "audio/ogg": "ogg"}.get(mime)
    if not ext:
        raise HTTPException(415, "Unsupported recording format.")
    audio = bytearray()
    async for chunk in request.stream():
        if len(audio) + len(chunk) > 4_000_000:
            raise HTTPException(413, "Recording too large. Try a shorter request.")
        audio.extend(chunk)
    if not audio:
        raise HTTPException(422, "Empty recording. Check your microphone.")
    try:
        async with httpx.AsyncClient(timeout=20) as client:
            result = await client.post(
                "https://api.groq.com/openai/v1/audio/transcriptions",
                headers={"Authorization": "Bearer " + os.environ["GROQ_API_KEY"]},
                files={"file": ("request." + ext, bytes(audio), mime)},
                data={"model": "whisper-large-v3-turbo", "language": language},
            )
            if result.status_code in (401, 403):
                raise HTTPException(
                    503, "Transcription access denied. Check the server API key."
                )
            if result.status_code == 429:
                raise HTTPException(
                    429, "Transcription rate limit reached. Try again later."
                )
            result.raise_for_status()
            text = result.json()["text"].strip()
    except (httpx.HTTPError, ValueError, KeyError, TypeError, AttributeError):
        raise HTTPException(502, "Audio transcription failed. Retry or type below.")
    if not text:
        raise HTTPException(422, "No speech detected.")
    return {"text": text}


@app.get("/api/catalog")
def catalog():
    with e.transaction() as db:
        stock = {r["id"]: dict(r) for r in db.execute("select * from shelters")}
    return dict(
        dates=geo.REPORT["dates"],
        records=[
            dict(
                **stock[str(r["code"])],
                point=geo.POINTS.get(str(r["code"])),
                capacity=r["capacity"],
                night=r["night"],
            )
            for r in geo.REPORT["records"]
        ],
    )


@app.post("/api/guide")
async def guide(turn: concierge.Turn):
    provider = assistant.provider()
    return await concierge.respond(
        turn, provider if hosted_intake_enabled(provider) else "off"
    )
