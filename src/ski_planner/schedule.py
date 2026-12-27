"""Plan the days of a trip around fixed plans (a lesson, a booked table, a party) and split groups.

The route planner (service.plan_for) only knows "ski from A to B between two times". This module
cuts every day into such pieces:

1. Fixed plans say who is busy, when and where.
2. People who are free at the same time and place ski together, at the level of the weakest of them.
3. Each piece ends where the next fixed plan starts, or where a friend finishes one.

Everything here is plain code. AI may suggest fixed plans (notes_ai.py), but it never plans a day.
"""

from datetime import date, timedelta

from ski_planner import service

SHORTEST_SKI = 60  # minutes: the route planner needs at least this much
ARRIVE_EARLY = 10  # minutes to spare before a fixed plan
LUNCH_HOURS = (11 * 60, 15 * 60)  # a restaurant in these hours replaces the lunch break
SPLITS = ("together", "morning", "afternoon", "day", "hours")


def minutes_of(clock: str) -> int:
    return int(clock[:2]) * 60 + int(clock[3:5])


def clock_of(minutes: int) -> str:
    return f"{minutes // 60 % 24:02d}:{minutes % 60:02d}"


def suggest_teams(members: list[dict]) -> list[dict]:
    """At most two teams, divided at the biggest gap between levels. One team if all levels are equal."""
    people = sorted(members, key=lambda m: m["level"])
    cuts = [i for i in range(1, len(people)) if people[i]["level"] > people[i - 1]["level"]]
    if cuts:
        # the biggest gap wins; when gaps are equal, prefer teams of similar size
        cut = min(cuts, key=lambda i: (people[i - 1]["level"] - people[i]["level"], abs(len(people) - 2 * i)))
        teams = [people[:cut], people[cut:]]
    else:
        teams = [people]
    return [{"member_ids": [m["id"] for m in t], "level": t[0]["level"]} for t in teams if t]


def _item(kind, title, start, end, who, place, extra=None) -> dict:
    return {"kind": kind, "title": title, "start": start, "end": end, "who": set(who), "place": place, **(extra or {})}


def _overlap(item: dict, start: int, end: int) -> bool:
    return item["start"] < end and item["end"] > start


class _Trip:
    def __init__(self, area, members, settings, done):
        self.area = area
        self.members = {m["id"]: m for m in members}
        self.done = {m["id"]: set(done.get(m["id"], ())) for m in members}
        self.settings = settings
        stations = service.starts_for(area)
        self.names = {s["id"]: s["name"] for s in stations["starts"]}
        self.home = self._station(settings.get("start_id")) or stations["default_id"]
        self.finish = self._station(settings.get("end_id")) or self.home
        self.meet = self._station(settings.get("meet_id")) or self.home
        self.opens = minutes_of(settings.get("start_time") or "09:00")
        self.closes = minutes_of(settings.get("end_time") or "16:00")
        if self.closes - self.opens < SHORTEST_SKI:
            raise ValueError("the day is too short to ski")
        self.lunch = settings.get("lunch_minutes") or 0
        self.lunch_at = minutes_of(settings.get("lunch_time") or "12:30")
        self.split = settings.get("split") or "together"
        self.teams = [set(t["member_ids"]) for t in suggest_teams(members)]
        if len(self.teams) < 2:
            self.split = "together"
        self.parts, self.split_remark = self._parts_of_day()

    def _parts_of_day(self) -> tuple[list[tuple], str | None]:
        """The day as parts (start, end, split into teams?, where it ends), and a remark for the user."""
        opens, closes, finish, meet = self.opens, self.closes, self.finish, self.meet
        whole_day = [(opens, closes, self.split == "day", finish)]
        if self.split in ("together", "day"):
            return whole_day, None
        if self.split == "hours":
            start, end = self._split_hours()
        else:
            noon = self._snap(self.lunch_at)
            start, end = (opens, noon) if self.split == "morning" else (noon, closes)
        if end - start < SHORTEST_SKI:
            self.split = "together"
            return [(opens, closes, False, finish)], "The time to split is too short to ski, so this plan keeps everyone together."
        parts = [(opens, start, False, meet), (start, end, True, meet), (end, closes, False, finish)]
        parts = [p for p in parts if p[0] < p[1]]
        parts[-1] = (*parts[-1][:3], finish)
        asked = (self.settings.get("split_start"), self.settings.get("split_end"))
        if self.split == "hours" and asked != (clock_of(start), clock_of(end)):
            return parts, f"The split is from {clock_of(start)} to {clock_of(end)}, so that no part of the day is too short to ski."
        return parts, None

    def _split_hours(self) -> tuple[int, int]:
        start = minutes_of(self.settings.get("split_start") or clock_of(self.opens))
        end = minutes_of(self.settings.get("split_end") or clock_of(self.closes))
        return self._snap(start), self._snap(end)

    def _snap(self, at: int) -> int:
        """Move a time to the start or end of the day, or of lunch, if less than the shortest ski time is between them."""
        at = min(max(at, self.opens), self.closes)
        fixed = [self.opens, self.closes]
        if self.lunch and self.opens <= self.lunch_at and self.lunch_at + self.lunch <= self.closes:
            fixed += [self.lunch_at, self.lunch_at + self.lunch]
        nearest = min(fixed, key=lambda t: abs(t - at))
        return nearest if abs(nearest - at) < SHORTEST_SKI else at

    def _station(self, station_id):
        return station_id if station_id in self.names else None

    # --- the fixed plans of one day --------------------------------------

    def fixed_plans(self, day: date) -> tuple[list[dict], list[str]]:
        """Everything with a fixed time on this day, and remarks for the user."""
        items, remarks = [], []
        iso, before = day.isoformat(), (day - timedelta(days=1)).isoformat()
        wanted = []
        for event in self.settings.get("events") or []:
            who = set(event["member_ids"]) & set(self.members)
            if not who:
                continue
            if iso in event["dates"]:
                start, end = minutes_of(event["start"]), minutes_of(event["end"])
                if end <= start:  # it ends after midnight
                    end = 24 * 60
                place = self._station(event.get("place_id"))
                if place is None and start < self.closes and end > self.opens:
                    remarks.append(f"{event['title']}: no lift station was chosen, so the plan uses the start point.")
                extra = {"where": event.get("where"), "until": event["end"], "known_place": place is not None}
                wanted.append(_item(event["kind"], event["title"], start, end, who, place or self.home, extra))
            late = event.get("next_day_start")
            if late and before in event["dates"] and minutes_of(late) > self.opens:
                end = min(minutes_of(late), self.closes)
                wanted.append(_item("rest", "Late start", self.opens, end, who, self.home))
        # one person cannot be in two places: what starts first wins ("Late start" gives way to real plans)
        for item in sorted(wanted, key=lambda i: (i["kind"] == "rest", i["start"], i["end"])):
            for other in items:
                both = item["who"] & other["who"]
                if both and _overlap(item, other["start"], other["end"]):
                    item["who"] -= both
                    if item["kind"] != "rest":
                        names = ", ".join(self.members[p]["name"] for p in sorted(both))
                        remarks.append(f"{names}: {item['title']} overlaps with {other['title']} and was left out.")
            if item["who"]:
                items.append(item)
        return items, remarks

    # --- lunch -------------------------------------------------------------

    def add_lunch(self, items: list[dict]) -> bool:
        """Add lunch as a fixed plan where needed. True: the route planner should place it by itself."""
        if not self.lunch:
            return False
        eats_out = set()
        for item in items:
            if item["kind"] == "restaurant" and _overlap(item, *LUNCH_HOURS):
                eats_out |= item["who"]
        hungry = set(self.members) - eats_out
        start, end = self.lunch_at, self.lunch_at + self.lunch
        inside = self.opens <= start and end <= self.closes
        if self.split != "together" and inside:
            free = {p for p in hungry if not any(p in i["who"] and _overlap(i, start, end) for i in items)}
            if free:
                items.append(_item("lunch", "Lunch together" if len(free) > 1 else "Lunch break", start, end, free, self.meet))
            hungry -= free
        elif not any(_overlap(i, start, end) for i in items):
            return bool(hungry) and inside
        # somebody is busy at lunch time: eat right before or right after a fixed plan, together if possible
        if hungry and not self._lunch_next_to_plan(items, hungry):
            for person in sorted(hungry):
                self._lunch_next_to_plan(items, {person})
        return False

    def _lunch_next_to_plan(self, items, people) -> bool:
        mine = [i for i in items if i["who"] & people]
        options = [(i["end"], i["place"]) for i in mine] + [(i["start"] - self.lunch, i["place"]) for i in mine]
        for start, place in sorted(options, key=lambda o: abs(o[0] - self.lunch_at)):
            end = start + self.lunch
            if start < max(self.opens, LUNCH_HOURS[0]) or end > min(self.closes, LUNCH_HOURS[1] + 60):
                continue
            if not any(_overlap(i, start, end) for i in mine):
                items.append(_item("lunch", "Lunch break", start, end, people, place))
                return True
        return False

    # --- skiing between the fixed plans ------------------------------------

    def ski_team(self, day, team, items, start, end, position, goal, soft_lunch) -> list[dict]:
        """Ski blocks for one team between two times. `position` (person -> station) moves along."""
        next_plans = [i for i in items if i["who"] & team and i["start"] == end]
        items = [i for i in items if i["who"] & team and _overlap(i, start, end)]
        cuts = sorted({start, end} | {t for i in items for t in (i["start"], i["end"]) if start < t < end})
        blocks = []
        for a, b in zip(cuts, cuts[1:]):
            groups: dict[tuple, set] = {}
            for person in sorted(team):
                busy = next((i for i in items if person in i["who"] and i["start"] <= a < i["end"]), None)
                if busy:
                    position[person] = busy["place"]
                    continue
                if b < end:
                    target = self._next_place(person, items, b)
                else:  # a plan that starts right after this part comes before the shared goal
                    target = next((i["place"] for i in next_plans if person in i["who"]), goal)
                groups.setdefault((position[person], target), set()).add(person)
            for (here, target), people in sorted(groups.items()):
                early = ARRIVE_EARLY if any(i["start"] == b and i["kind"] != "lunch" for i in items + next_plans) else 0
                blocks += self.ski_block(day, people, a, b, b - early, here, target, soft_lunch)
                for person in people:
                    position[person] = target
        return blocks

    @staticmethod
    def _next_place(person, items, at) -> str:
        """Where to be at a cut: my own plan first, then a friend who finishes one, then along with a friend."""
        starting = [i for i in items if i["start"] == at]
        choices = [i for i in starting if person in i["who"]] + [i for i in items if i["end"] == at] + starting
        return choices[0]["place"]

    def ski_block(self, day, people, a, b, until, here, target, soft_lunch) -> list[dict]:
        lunch_here = soft_lunch and a <= self.lunch_at and self.lunch_at + self.lunch <= b
        lunch = self.lunch if lunch_here else 0
        base = {"at": clock_of(a), "until": clock_of(b), "who": sorted(people)}
        if until - a - lunch < SHORTEST_SKI:
            free = {**base, "kind": "free", "title": "Free time", "place": self.names[target], "move": here != target}
            if not lunch:
                return [free]
            eat = _item("lunch", "Lunch break", self.lunch_at, self.lunch_at + self.lunch, people, here)
            return [free, self.fixed_block(eat)]
        members = [self.members[p] for p in people]
        level = min(m["level"] for m in members)
        plan = service.plan_for(
            self.area,
            level=level,
            discipline="snowboard" if any(m["discipline"] == "snowboard" for m in members) else "ski",
            days=1,
            start_id=here,
            end_id=target,
            date_text=day.isoformat(),
            start_time=clock_of(a),
            end_time=clock_of(until),
            lunch_minutes=lunch,
            lunch_time=clock_of(self.lunch_at),
            seen=frozenset(set.intersection(*(self.done[p] for p in people))),
        )
        skied = plan["days"][0]
        for person in people:
            self.done[person].update(skied["run_keys"])
        details = {k: skied[k] for k in (
            "back_at", "ski_minutes", "dead_minutes", "new_ski_minutes", "home_minutes", "steps", "lunch", "run_keys", "hours")}
        return [{**base, "kind": "ski", "level": level, "start": plan["start"], "end": plan["end"], **details}]

    def fixed_block(self, item: dict) -> dict:
        return {
            "kind": item["kind"], "title": item["title"], "at": clock_of(item["start"]),
            "until": item.get("until") or clock_of(item["end"]), "who": sorted(item["who"]),
            "place": self.names[item["place"]] if item.get("known_place", True) else None,
            "where": item.get("where"),
        }

    # --- one whole day -------------------------------------------------------

    def plan_day(self, day: date) -> dict:
        items, remarks = self.fixed_plans(day)
        soft_lunch = self.add_lunch(items)
        everyone = set(self.members)
        position = dict.fromkeys(everyone, self.home)
        blocks = []
        for start, end, split, goal in self.parts:
            for team in self.teams if split else [everyone]:
                blocks += self.ski_team(day, team, items, start, end, position, goal, soft_lunch)
        if self.split_remark:
            remarks.append(self.split_remark)
        blocks += [self.fixed_block(i) for i in items]
        weather = service.weather_of(self.area, [day])[0]
        return {"date": day.isoformat(), "weather": weather.as_dict() if weather else None, "blocks": sorted(blocks, key=lambda x: (x["at"], x["who"])), "remarks": remarks}


def schedule_for(area: str, members: list[dict], settings: dict, first_day: date, days: int, done: dict) -> dict:
    """The plan of every day. `done` maps a member id to the run keys this person has already skied."""
    if not members:
        raise ValueError("choose at least one member")
    if not 1 <= days <= 14:
        raise ValueError("days must be between 1 and 14")
    trip = _Trip(area, members, settings, done)
    planned = [{"day": n + 1, **trip.plan_day(first_day + timedelta(days=n))} for n in range(days)]
    return {
        "area": area,
        "mode": "planning",
        "split": trip.split,
        "teams": suggest_teams(members),
        "people": [{"id": m["id"], "name": m["name"], "level": m["level"]} for m in members],
        "days": planned,
    }
