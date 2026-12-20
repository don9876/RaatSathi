"""State is passed as structured fields. Tools cannot write offers or consent."""

import asyncio, json, re
from typing import Literal
from pydantic import BaseModel, Field, ConfigDict, field_validator
import engine, assistant, intake, geography


class Memory(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    area: str | None = None
    people: int | None = Field(None, ge=1, le=8)
    group: Literal["family", "individual"] | None = None
    step_free: bool | None = None

    @field_validator("area")
    @classmethod
    def valid(cls, v):
        if v is not None:
            geography.origin(v)
        return v


class Turn(BaseModel):
    text: str = Field(min_length=1, max_length=400)
    memory: Memory = Field(default_factory=Memory)


def plan(fields):
    if fields.get("group") == "individual":
        if fields.get("people", 1) != 1:
            fields.pop("group")
        else:
            fields["people"] = 1
    missing = [key for key in Memory.model_fields if key not in fields]
    choices = []
    if not missing:
        with engine.transaction() as db:
            choices = engine.matches(db, **fields)[:3]
    return dict(memory=fields, ask=missing[0] if missing else None, choices=choices)


async def respond(turn, provider):
    previous = turn.memory.model_dump(exclude_none=True)
    local = intake.hints(turn.text)
    s = turn.text.lower().strip(" .!?।")
    if re.search(r"step.free|wheelchair|stairs|सीढ़|व्हीलचेयर|बुजुर्ग", s):
        local["step_free"] = True
    if "step_free" not in previous and plan(previous.copy())["ask"] == "step_free":
        if s in ("no", "नहीं", "nahi", "no thanks"):
            local["step_free"] = False
        if s in ("yes", "हाँ", "haan", "ha"):
            local["step_free"] = True
    if provider != "off":
        try:
            return await asyncio.wait_for(
                hosted(previous, turn.text, provider), timeout=22
            )
        except Exception:
            pass
    return dict(**plan(previous | local), mode="keywords")


async def hosted(previous, text, provider):
    from strands import Agent, tool

    result = {}

    @tool
    def plan_shelter(
        area: str | None = None,
        people: int | None = None,
        group: str | None = None,
        step_free: bool | None = None,
    ) -> dict:
        """Apply only new explicit fields, check missing details and shortlist suitable desks."""
        changes = Memory(
            area=area, people=people, group=group, step_free=step_free
        ).model_dump(exclude_none=True)
        result.update(plan(previous | changes))
        return dict(
            next_question=result["ask"],
            candidates=[
                {k: r[k] for k in ("id", "available", "km", "label")}
                for r in result["choices"]
            ],
        )

    @tool
    def arrange_visits(order: list[str]) -> dict:
        """Set the outreach order using all candidate IDs exactly once. Prefer proximity unless the user requests more spare places or a specific shelter."""
        candidates = {r["id"]: r for r in result.get("choices", [])}
        if (
            not candidates
            or len(order) != len(candidates)
            or set(order) != set(candidates)
        ):
            return {"error": "Use the returned shortlist only"}
        result["choices"] = [candidates[i] for i in order]
        result["arranged"] = True
        return {"review": order}

    model = await asyncio.to_thread(assistant.build_model, provider)
    agent = Agent(
        model=model,
        tools=[plan_shelter, arrange_visits],
        callback_handler=None,
        system_prompt="Use plan_shelter once to handle this Hindi, English or Hinglish turn. Only include explicit new fields. Resolve yes/no against question. Never invent consent, location, count, or access needs. group is family or individual. step_free means requiring accessible entrance. When candidates exist, call arrange_visits once with the IDs in your recommended order for user review. Never submit. Finish with OK. Supported area codes: "
        + json.dumps({a["code"]: a["label"] for a in geography.AREAS}),
    )
    state = {k: v for k, v in previous.items() if k != "area" or v in geography.CENTRES}
    await agent.invoke_async(
        json.dumps(
            dict(previous=state, question=plan(previous.copy())["ask"], reply=text)
        )
    )
    if not result:
        raise ValueError("No plan")
    return dict(**result, mode=provider)
