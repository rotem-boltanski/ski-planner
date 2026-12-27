"""When lifts run: the first and the last ride of every lift on a given day.

The times come from a file next to the graph (data/avoriaz_hours.json), copied from the
official timetable, with its source and the date it was checked. Lifts that are not in the
file get careful times (other_lifts), and an area without a file has no limits at all: in both
cases the answer says so. The weather can close any lift earlier, and no file knows that.
"""

import json
import re
import unicodedata
from dataclasses import dataclass, field
from datetime import date
from functools import lru_cache
from pathlib import Path

CABINS = {"gondola", "cable_car", "funicular"}
DRAGS = {"drag", "drag_lift", "platter", "t-bar", "j-bar", "rope_tow"}


@dataclass(frozen=True)
class Hours:
    """`rides` maps ride_key(edge) to (first, last) ride, in minutes since midnight."""

    rides: dict = field(default_factory=dict)
    guessed: tuple = ()  # names of lifts that are not in the timetable
    source: dict | None = None

    def board(self, edge, at: float) -> float | None:
        """When we can get on if we arrive at `at` (we may have to wait), or None after the last ride."""
        first, last = self.rides.get(ride_key(edge), (0, float("inf")))
        return None if at > last else max(at, first)


ALWAYS = Hours()


def ride_key(edge) -> tuple:
    return (edge.source, edge.target, edge.type, edge.lift_type)


def is_ride(edge) -> bool:
    """A lift, or the way down in a cabin lift (a "walk" that keeps its lift type)."""
    return edge.type == "lift" or bool(edge.lift_type)


def words_of(name: str | None) -> set[str]:
    """"Td4 Lac-Intrêts" -> {"td4", "lac", "intrets"}"""
    text = unicodedata.normalize("NFKD", name or "").encode("ascii", "ignore").decode().lower()
    return set(re.findall(r"[a-z0-9]+", text))


def _minutes(clock: str) -> int:
    return int(clock[:2]) * 60 + int(clock[3:5])


@lru_cache(maxsize=8)
def _load(path: str) -> dict | None:
    file = Path(path)
    return json.loads(file.read_text(encoding="utf-8")) if file.exists() else None


def _period(table: dict, day: date | None) -> tuple[dict, bool]:
    """The part of the season with this day. False: the timetable does not cover the day."""
    if day is None:
        return table["periods"][0], False
    for period in table["periods"]:
        if period["from"] <= day.isoformat() <= period["to"]:
            return period, True
    return table["periods"][0], False


def _entry(lifts: list[dict], name: str | None, lift_type: str | None) -> dict | None:
    words = words_of(name)
    kind = "cabin" if lift_type in CABINS else "drag" if lift_type in DRAGS else "chair"
    fits = [x for x in lifts if set(x["words"]) <= words and x.get("kind", kind) == kind]
    return max(fits, key=lambda x: len(x["words"]), default=None)


def hours_for(graph_path: str, edges, name_of, day: date | None) -> Hours:
    """The hours of every ride in `edges` on `day`. name_of(edge) gives the name of its lift."""
    table = _load(str(graph_path).removesuffix("_graph.json") + "_hours.json")
    if table is None:
        return ALWAYS
    period, covered = _period(table, day)
    rides, guessed = {}, set()
    for edge in edges:
        if not is_ride(edge):
            continue
        entry = _entry(period["lifts"], name_of(edge), edge.lift_type)
        if entry is None:
            guessed.add(name_of(edge))
            entry = table["other_lifts"]
        last = entry["last_ride"]
        if edge.type != "lift":
            last = entry.get("last_ride_down", last)
        rides[ride_key(edge)] = (_minutes(entry["opens"]), _minutes(last))
    source = {"source": table["source"], "url": table["url"], "checked": table["checked"], "covers_day": covered}
    return Hours(rides, tuple(sorted(guessed)), source)
