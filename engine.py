import json
import logging
import os
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timedelta, timezone
from pathlib import Path
from uuid import uuid4

import cedarpy

ROOT = Path(__file__).parent
SEED = json.loads((ROOT / "seed.json").read_text())
POLICY = (ROOT / "desk.cedar").read_text()
log = logging.getLogger("uvicorn.error")


def allowed(desk, action, target):
    principal = {"type": "Caretaker", "id": desk}
    entity = {
        "uid": {"__entity": principal},
        "attrs": {"shelter": {"__entity": {"type": "Shelter", "id": desk}}},
        "parents": [],
    }
    result = cedarpy.is_authorized(
        dict(
            principal=f'Caretaker::"{desk}"',
            action=f'Action::"{action}"',
            resource=f'Shelter::"{target}"',
            context={},
        ),
        POLICY,
        [entity],
    )
    if action == "Decide" or not result.allowed:
        log.info("Cedar %s %s -> %s allowed=%s", action, desk, target, result.allowed)
    return result.allowed


@contextmanager
def transaction():
    db = sqlite3.connect(os.getenv("DB_PATH", "demo.db"))
    db.row_factory = sqlite3.Row
    try:
        db.execute("PRAGMA foreign_keys=ON")
        with db:
            db.execute("BEGIN IMMEDIATE")
            yield db
    finally:
        db.close()


def init():
    with transaction() as db:
        db.executescript((ROOT / "schema.sql").read_text())
        db.executemany(
            "insert into shelters values (:id,:label,:family_ok,:individual_ok,:step_free,:available,:skk_km,:av_km) on conflict(id) do nothing",
            SEED["shelters"],
        )


def now(offset=0):
    return (datetime.now(timezone.utc) + timedelta(seconds=offset)).strftime(
        "%Y-%m-%dT%H:%M:%SZ"
    )


TTL = int(os.getenv("OFFER_TTL_SECONDS", "300"))
if TTL < 1:
    raise ValueError("TTL must be positive")


def matches(db, area, people, group, step_free, rid=None):
    return [
        dict(row)
        for row in db.execute(
            """select id,label,available,step_free,
        case ? when 'SKK' then skk_km else av_km end as km
        from shelters where available>=? and step_free>=?
        and (case ? when 'family' then family_ok else individual_ok end)=1
        and id not in (select shelter_id from offers where request_id=?)
        order by km,id""",
            (area, people, step_free, group, rid),
        )
    ]


def remaining(db, r):
    return matches(db, r["area"], r["people"], r["group_type"], r["step_free"], r["id"])


def advance(db, rid):
    r = db.execute(
        "select * from requests where id=? and state='waiting'", (rid,)
    ).fetchone()
    if not r:
        return
    best = remaining(db, r)
    if best:
        db.execute(
            "insert into offers values(?,?,?,'pending',?,?,null)",
            (uuid4().hex, rid, best[0]["id"], now(), now(TTL)),
        )
    else:
        db.execute(
            "update requests set state='exhausted' where id=? and state='waiting'",
            (rid,),
        )


def close(db, o, state):
    db.execute(
        "update offers set state=?,decided_at=? where id=?", (state, now(), o["id"])
    )
    log.info("offer %s desk %s %s", o["id"][:6], o["shelter_id"], state)
    if state in ("accepted", "cancelled"):
        db.execute(
            "update requests set state=? where id=?",
            ("confirmed" if state == "accepted" else state, o["request_id"]),
        )
    else:
        advance(db, o["request_id"])


def sweep(db):
    for o in db.execute(
        "select * from offers where state='pending' and expires_at<=?", (now(),)
    ).fetchall():
        close(db, o, "expired")


def decide(db, oid, accept):
    o = db.execute(
        "select o.*,r.people from offers o join requests r on o.request_id=r.id where o.id=?",
        (oid,),
    ).fetchone()
    if o["state"] != "pending":
        return "closed"
    if o["expires_at"] <= now():
        close(db, o, "expired")
        return "closed"
    if not accept:
        close(db, o, "declined")
        return "declined"
    sid = o["shelter_id"]
    if not db.execute(
        "update shelters set available=available-? where id=? and available>=?",
        (o["people"], sid, o["people"]),
    ).rowcount:
        close(db, o, "unavailable")
        return "closed"
    close(db, o, "accepted")
    # Move other groups that no longer fit, inside this same transaction.
    for other in db.execute(
        """select o.* from offers o join requests r on r.id=o.request_id
 join shelters s on s.id=o.shelter_id where s.id=? and o.state='pending' and r.people>s.available""",
        (sid,),
    ).fetchall():
        close(db, other, "unavailable")
    return "accepted"
