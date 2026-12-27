"""HTTP endpoints for the group (members), their trips, and planning with their history.

Add to api.py (last lines):
    from ski_planner.members_api import router as members_router
    app.include_router(members_router)
"""

import os
import sqlite3
from datetime import date as Date
from datetime import timedelta
from functools import lru_cache
from pathlib import Path
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, ConfigDict, Field, model_validator

from ski_planner import ask_ai, notes_ai, schedule, service
from ski_planner.store import GroupNotFoundError, MemberNotFoundError, Store

router = APIRouter()

DB_PATH = os.environ.get("SKI_DB", "data/ski.db")
TIME = r"^([01]\d|2[0-3]):[0-5]\d$"
DAY = r"^\d{4}-\d{2}-\d{2}$"


@lru_cache(maxsize=1)
def get_store() -> Store:
    Path(DB_PATH).parent.mkdir(parents=True, exist_ok=True)
    return Store(DB_PATH)


class MemberIn(BaseModel):
    name: str = Field(min_length=1, max_length=60)
    level: int = Field(ge=1, le=5)
    discipline: Literal["ski", "snowboard"] = "ski"
    notes: str = Field(default="", max_length=300)


class MemberPatch(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=60)
    level: int | None = Field(default=None, ge=1, le=5)
    discipline: Literal["ski", "snowboard"] | None = None
    notes: str | None = Field(default=None, max_length=300)


class DoneIn(BaseModel):
    area: str
    run_keys: list[str] = Field(max_length=2000)


class GroupDoneIn(DoneIn):
    member_ids: list[int] = Field(min_length=1, max_length=20)


class TripEvent(BaseModel):
    """A plan with a fixed time: a lesson, a booked table, a party."""

    model_config = ConfigDict(extra="forbid")
    kind: Literal["lesson", "restaurant", "party", "other"]
    title: str = Field(min_length=1, max_length=60)
    member_ids: list[int] = Field(min_length=1, max_length=20)
    dates: list[Annotated[str, Field(pattern=DAY)]] = Field(min_length=1, max_length=14)
    start: str = Field(pattern=TIME)
    end: str = Field(pattern=TIME)
    place_id: str | None = None  # the closest lift station
    where: str | None = Field(default=None, max_length=80)
    next_day_start: str | None = Field(default=None, pattern=TIME)

    @model_validator(mode="after")
    def _ends_after_it_starts(self):
        if self.end <= self.start and self.start < "17:00":  # an evening may end after midnight
            raise ValueError("the end time must be after the start time")
        return self


class TripSettings(BaseModel):
    """The shared choices of a trip. Personal details live in the members, not here."""

    model_config = ConfigDict(extra="forbid")
    area: str | None = None
    start_id: str | None = None
    end_id: str | None = None
    date: str | None = Field(default=None, pattern=DAY)
    days: int | None = Field(default=None, ge=1, le=14)
    start_time: str | None = Field(default=None, pattern=TIME)
    end_time: str | None = Field(default=None, pattern=TIME)
    lunch_minutes: int | None = Field(default=None, ge=0, le=180)
    lunch_time: str | None = Field(default=None, pattern=TIME)
    notes: str | None = Field(default=None, max_length=500)
    checked_notes: str | None = Field(default=None, max_length=32)  # which notes were already read
    split: Literal["together", "morning", "afternoon", "day", "hours"] | None = None
    split_start: str | None = Field(default=None, pattern=TIME)  # used when split is "hours"
    split_end: str | None = Field(default=None, pattern=TIME)
    meet_id: str | None = None  # where split teams part and meet again, and have lunch
    events: list[TripEvent] | None = Field(default=None, max_length=40)


class GroupIn(BaseModel):
    name: str = Field(min_length=1, max_length=60)
    settings: TripSettings = TripSettings()
    member_ids: list[int] = Field(default=[], max_length=20)


class GroupPatch(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=60)
    settings: TripSettings | None = None
    member_ids: list[int] | None = Field(default=None, max_length=20)


def _not_found(error: Exception) -> HTTPException:
    return HTTPException(status_code=404, detail=str(error))


@router.get("/members")
def list_members(store: Store = Depends(get_store)) -> list[dict]:
    return store.members()


@router.post("/members", status_code=201)
def create_member(body: MemberIn, store: Store = Depends(get_store)) -> dict:
    try:
        member_id = store.add_member(body.name, body.level, body.discipline, body.notes)
    except sqlite3.IntegrityError:
        raise HTTPException(status_code=409, detail="a member with this name already exists") from None
    return store.get_member(member_id)


@router.patch("/members/{member_id}")
def change_member(member_id: int, body: MemberPatch, store: Store = Depends(get_store)) -> dict:
    try:
        store.update_member(member_id, **body.model_dump(exclude_none=True))
    except MemberNotFoundError as error:
        raise _not_found(error) from None
    except sqlite3.IntegrityError:
        raise HTTPException(status_code=409, detail="a member with this name already exists") from None
    return store.get_member(member_id)


@router.delete("/members/{member_id}", status_code=204)
def remove_member(member_id: int, store: Store = Depends(get_store)) -> None:
    try:
        store.delete_member(member_id)
    except MemberNotFoundError as error:
        raise _not_found(error) from None


@router.post("/members/{member_id}/done")
def member_done(member_id: int, body: DoneIn, store: Store = Depends(get_store)) -> dict:
    try:
        added = store.mark_done(member_id, body.area, body.run_keys)
    except MemberNotFoundError as error:
        raise _not_found(error) from None
    return {"added": added}


@router.post("/group/done")
def group_done(body: GroupDoneIn, store: Store = Depends(get_store)) -> dict:
    """Save the runs of a finished day for everyone who skied them."""
    try:
        return {"added": {m: store.mark_done(m, body.area, body.run_keys) for m in body.member_ids}}
    except MemberNotFoundError as error:
        raise _not_found(error) from None


@router.get("/groups")
def list_groups(store: Store = Depends(get_store)) -> list[dict]:
    return store.groups()


@router.post("/groups", status_code=201)
def create_group(body: GroupIn, store: Store = Depends(get_store)) -> dict:
    try:
        group_id = store.add_group(body.name, body.settings.model_dump(exclude_none=True), body.member_ids)
    except MemberNotFoundError as error:
        raise _not_found(error) from None
    except sqlite3.IntegrityError:
        raise HTTPException(status_code=409, detail="a trip with this name already exists") from None
    return store.get_group(group_id)


@router.put("/groups/{group_id}")
def change_group(group_id: int, body: GroupPatch, store: Store = Depends(get_store)) -> dict:
    try:
        store.update_group(
            group_id,
            name=body.name,
            settings=None if body.settings is None else body.settings.model_dump(exclude_none=True),
            member_ids=body.member_ids,
        )
    except (GroupNotFoundError, MemberNotFoundError) as error:
        raise _not_found(error) from None
    except sqlite3.IntegrityError:
        raise HTTPException(status_code=409, detail="a trip with this name already exists") from None
    return store.get_group(group_id)


@router.delete("/groups/{group_id}", status_code=204)
def remove_group(group_id: int, store: Store = Depends(get_store)) -> None:
    try:
        store.delete_group(group_id)
    except GroupNotFoundError as error:
        raise _not_found(error) from None


def _ids(text: str) -> list[int]:
    try:
        ids = [int(part) for part in text.split(",") if part.strip()]
    except ValueError:
        raise HTTPException(status_code=422, detail="member_ids must look like 1,2,3") from None
    if not ids:
        raise HTTPException(status_code=422, detail="choose at least one member")
    return ids


@router.get("/group/plan")
def group_plan(
    area: str,
    member_ids: str,
    days: int = Query(3, ge=1, le=14),
    minutes_per_day: int = Query(360, ge=60, le=600),
    live: bool = False,
    start_id: str | None = None,
    end_id: str | None = None,
    date: str | None = None,
    start_time: str = Query("09:00", pattern=TIME),
    end_time: str | None = Query(None, pattern=TIME),
    lunch_minutes: int = Query(0, ge=0, le=180),
    lunch_time: str = Query("12:30", pattern=TIME),
    store: Store = Depends(get_store),
) -> dict:
    """Plan for a group: the weakest skier sets the level, and runs everybody has done count as seen."""
    ids = _ids(member_ids)
    try:
        members = [store.get_member(i) for i in ids]
        seen = store.done_by_all(ids, area)
        plan = service.plan_for(
            area,
            level=min(m["level"] for m in members),
            discipline="snowboard" if any(m["discipline"] == "snowboard" for m in members) else "ski",
            days=days,
            minutes_per_day=minutes_per_day,
            live=live,
            start_id=start_id,
            end_id=end_id,
            date_text=date,
            start_time=start_time,
            end_time=end_time,
            lunch_minutes=lunch_minutes,
            lunch_time=lunch_time,
            seen=frozenset(seen),
        )
    except MemberNotFoundError as error:
        raise _not_found(error) from None
    except service.UnknownAreaError as error:
        raise _not_found(error) from None
    except service.GraphNotBuiltError as error:
        raise HTTPException(status_code=503, detail=str(error)) from None
    except ValueError as error:
        raise HTTPException(status_code=422, detail=str(error)) from None
    return {
        **plan,
        "group": [{"id": m["id"], "name": m["name"], "level": m["level"], "notes": m["notes"]} for m in members],
        "runs_done_before": len(seen),
    }


# --- a trip with fixed plans and split teams ------------------------------------


def _trip_with_people(group_id: int, store: Store) -> tuple[dict, list[dict]]:
    try:
        trip = store.get_group(group_id)
    except GroupNotFoundError as error:
        raise _not_found(error) from None
    return trip, [store.get_member(i) for i in trip["member_ids"]]


@router.get("/groups/{group_id}/advice")
def trip_advice(group_id: int, store: Store = Depends(get_store)) -> dict:
    """Is a split worth offering, and are there notes that nobody has read yet?"""
    trip, members = _trip_with_people(group_id, store)
    mark = notes_ai.notes_mark(members, trip["settings"])
    return {
        "teams": schedule.suggest_teams(members),
        "unread_notes": bool(mark) and mark != trip["settings"].get("checked_notes"),
    }


@router.post("/groups/{group_id}/read-notes")
def read_trip_notes(group_id: int, store: Store = Depends(get_store)) -> dict:
    """Let AI look for plans in the notes. Nothing is saved: the user confirms every plan first."""
    trip, members = _trip_with_people(group_id, store)
    settings = trip["settings"]
    found = _with_ai(settings, lambda days, stations: notes_ai.read_notes(members, settings, days, stations))
    return {**found, "mark": notes_ai.notes_mark(members, settings)}


class RequestIn(BaseModel):
    text: str = Field(min_length=1, max_length=500)


@router.post("/groups/{group_id}/ask")
def ask_for_change(group_id: int, body: RequestIn, store: Store = Depends(get_store)) -> dict:
    """Turn a request in free text into changes of the trip. Nothing is saved: the user confirms first."""
    if not body.text.strip():
        raise HTTPException(status_code=422, detail="write what you want to change")
    trip, members = _trip_with_people(group_id, store)
    if not members:
        raise HTTPException(status_code=422, detail="choose at least one member")
    settings, can_split = trip["settings"], len(schedule.suggest_teams(members)) > 1
    return _with_ai(settings, lambda days, stations: ask_ai.read_request(body.text, members, settings, days, stations, can_split))


def _with_ai(settings: dict, read) -> dict:
    """Call read(trip days, stations) and turn its errors into HTTP errors."""
    first = Date.fromisoformat(settings.get("date") or Date.today().isoformat())
    days = [(first + timedelta(days=n)).isoformat() for n in range(settings.get("days") or 1)]
    try:
        stations = {s["id"]: s["name"] for s in service.starts_for(settings.get("area"))["starts"]}
        return read(days, stations)
    except service.UnknownAreaError as error:
        raise _not_found(error) from None
    except service.GraphNotBuiltError as error:
        raise HTTPException(status_code=503, detail=str(error)) from None
    except notes_ai.NotesUnavailableError as error:
        raise HTTPException(status_code=502, detail=str(error)) from None


@router.get("/groups/{group_id}/schedule")
def trip_schedule(
    group_id: int,
    date: str = Query(pattern=DAY),
    days: int = Query(ge=1, le=14),
    store: Store = Depends(get_store),
) -> dict:
    """The plan of a trip around its fixed plans, together or in split teams."""
    trip, members = _trip_with_people(group_id, store)
    area = trip["settings"].get("area")
    try:
        done = {m["id"]: store.done_runs(m["id"], area) for m in members}
        return schedule.schedule_for(area, members, trip["settings"], Date.fromisoformat(date), days, done)
    except service.UnknownAreaError as error:
        raise _not_found(error) from None
    except service.GraphNotBuiltError as error:
        raise HTTPException(status_code=503, detail=str(error)) from None
    except ValueError as error:
        raise HTTPException(status_code=422, detail=str(error)) from None
