from datetime import date

import pytest

from ski_planner import schedule, service

DAY = "2099-02-27"
DANA = {"id": 1, "name": "Dana", "level": 4, "discipline": "ski", "notes": ""}
AVI = {"id": 2, "name": "Avi", "level": 2, "discipline": "snowboard", "notes": ""}
MIA = {"id": 3, "name": "Mia", "level": 2, "discipline": "ski", "notes": ""}


@pytest.fixture(autouse=True)
def planner(monkeypatch):
    """A fake route planner that remembers what it was asked."""
    calls = []

    def plan_for(area, **k):
        calls.append(k)
        key = f"run{len(calls)}"
        day = {"back_at": k["end_time"], "ski_minutes": 30, "dead_minutes": 30, "new_ski_minutes": 30,
               "home_minutes": 0, "steps": [], "lunch": None, "run_keys": [key], "hours": None}
        return {"start": {"id": k["start_id"]}, "end": {"id": k["end_id"]}, "days": [day]}

    stations = [{"id": i, "name": i.title()} for i in ("home", "school", "hut")]
    monkeypatch.setattr(service, "plan_for", plan_for)
    monkeypatch.setattr(service, "weather_of", lambda area, days: [None] * len(days))
    monkeypatch.setattr(service, "starts_for", lambda area: {"default_id": "home", "starts": stations})
    return calls


def event(**changes):
    return {"kind": "lesson", "title": "Lesson", "member_ids": [2], "dates": [DAY], "start": "10:00", "end": "12:00",
            "place_id": "school", **changes}


def plan(members, days=1, done=None, **settings):
    settings = {"start_time": "09:00", "end_time": "16:00", "lunch_minutes": 0, **settings}
    return schedule.schedule_for("avoriaz", members, settings, date.fromisoformat(DAY), days, done or {})


def brief(day):
    return [(b["at"], b["until"], b["kind"], b["who"]) for b in day["blocks"]]


def test_no_fixed_plans_is_one_piece_with_lunch_placed_by_the_planner(planner):
    day = plan([DANA, AVI], lunch_minutes=60)["days"][0]
    assert brief(day) == [("09:00", "16:00", "ski", [1, 2])]
    assert (planner[0]["level"], planner[0]["discipline"], planner[0]["lunch_minutes"]) == (2, "snowboard", 60)


def test_a_lesson_frees_the_friend_to_ski_at_their_own_level(planner):
    day = plan([DANA, AVI], events=[event()])["days"][0]
    assert brief(day) == [
        ("09:00", "10:00", "free", [1, 2]),  # an hour minus the spare time is too short to plan
        ("10:00", "12:00", "ski", [1]),
        ("10:00", "12:00", "lesson", [2]),
        ("12:00", "16:00", "ski", [1, 2]),
    ]
    assert [(c["level"], c["start_id"], c["end_id"]) for c in planner] == [(4, "school", "school"), (2, "school", "home")]


def test_arrive_before_the_booked_table_and_it_replaces_lunch(planner):
    table = event(kind="restaurant", member_ids=[1, 2], start="13:00", end="14:30", place_id="hut")
    day = plan([DANA, AVI], events=[table], lunch_minutes=60)["days"][0]
    assert brief(day) == [("09:00", "13:00", "ski", [1, 2]), ("13:00", "14:30", "restaurant", [1, 2]),
                          ("14:30", "16:00", "ski", [1, 2])]
    assert (planner[0]["end_time"], planner[0]["end_id"], planner[0]["lunch_minutes"]) == ("12:50", "hut", 0)


def test_lunch_moves_next_to_a_lesson_that_covers_it():
    day = plan([DANA, AVI], events=[event(start="12:00", end="14:00")], lunch_minutes=60, lunch_time="12:30")["days"][0]
    lunch = next(b for b in day["blocks"] if b["kind"] == "lunch")
    assert (lunch["at"], lunch["who"], lunch["place"]) == ("14:00", [1, 2], "School")


def test_split_all_day_meets_for_lunch(planner):
    day = plan([DANA, AVI, MIA], split="day", meet_id="hut", lunch_minutes=60)["days"][0]
    assert brief(day) == [("09:00", "12:30", "ski", [1]), ("09:00", "12:30", "ski", [2, 3]),
                          ("12:30", "13:30", "lunch", [1, 2, 3]),
                          ("13:30", "16:00", "ski", [1]), ("13:30", "16:00", "ski", [2, 3])]
    assert {c["end_id"] for c in planner[:1]} == {"hut"}


def test_split_until_lunch_then_together(planner):
    day = plan([DANA, AVI], split="morning", meet_id="hut", lunch_minutes=60)["days"][0]
    assert brief(day)[-1] == ("13:30", "16:00", "ski", [1, 2])
    assert [c["level"] for c in planner] == [2, 4, 2]


def test_split_after_lunch(planner):
    day = plan([DANA, AVI], split="afternoon", meet_id="hut", lunch_minutes=60)["days"][0]
    assert brief(day) == [("09:00", "12:30", "ski", [1, 2]), ("12:30", "13:30", "lunch", [1, 2]),
                          ("13:30", "16:00", "ski", [1]), ("13:30", "16:00", "ski", [2])]
    assert [(c["start_id"], c["end_id"]) for c in planner] == [("home", "hut"), ("hut", "home"), ("hut", "home")]


def test_split_for_a_few_hours_parts_and_meets_at_the_same_place(planner):
    day = plan([DANA, AVI], split="hours", split_start="10:00", split_end="12:00", meet_id="hut")["days"][0]
    assert brief(day) == [("09:00", "10:00", "ski", [1, 2]), ("10:00", "12:00", "ski", [1]),
                          ("10:00", "12:00", "ski", [2]), ("12:00", "16:00", "ski", [1, 2])]
    assert [(c["start_id"], c["end_id"]) for c in planner] == [("home", "hut"), ("hut", "hut"), ("hut", "hut"), ("hut", "home")]
    assert day["remarks"] == []


def test_split_hours_never_leave_a_piece_too_short_to_ski():
    day = plan([DANA, AVI], split="hours", split_start="09:30", split_end="12:00", meet_id="hut", lunch_minutes=60)["days"][0]
    assert not any(b["kind"] == "free" for b in day["blocks"])
    assert "from 09:00 to 12:30" in day["remarks"][0]
    short = plan([DANA, AVI], split="hours", split_start="12:30", split_end="13:00", lunch_minutes=60)
    assert short["split"] == "together" and "too short" in short["days"][0]["remarks"][0]


def test_a_plan_right_after_the_split_comes_before_the_meeting_place(planner):
    plan([DANA, AVI], split="hours", split_start="10:00", split_end="12:00", meet_id="hut", events=[event(start="12:00", end="14:00")])
    avi = next(c for c in planner if c["level"] == 2 and c["start_time"] == "10:00")
    assert (avi["end_id"], avi["end_time"]) == ("school", "11:50")


def test_a_party_changes_only_the_next_morning():
    party = event(kind="party", title="Party", member_ids=[1], start="21:00", end="02:00", place_id=None, next_day_start="11:00")
    result = plan([DANA, AVI], days=2, events=[party])
    first, second = result["days"]
    assert brief(first) == [("09:00", "16:00", "ski", [1, 2]), ("21:00", "02:00", "party", [1])]
    assert first["remarks"] == []
    assert brief(second) == [("09:00", "11:00", "rest", [1]), ("09:00", "11:00", "ski", [2]), ("11:00", "16:00", "ski", [1, 2])]


def test_overlapping_plans_and_a_missing_place_are_reported():
    day = plan([DANA, AVI], events=[event(place_id=None), event(title="Table", start="11:00", end="13:00")])["days"][0]
    assert any("Avi: Table overlaps with Lesson" in r for r in day["remarks"])
    assert any("no lift station" in r for r in day["remarks"])


def test_nobody_is_in_two_places_and_the_whole_day_is_filled():
    events = [event(), event(title="Table", kind="restaurant", member_ids=[1, 3], start="11:30", end="13:00", place_id="hut")]
    for split in schedule.SPLITS:
        for lunch in (0, 60):
            day = plan([DANA, AVI, MIA], events=events, split=split, lunch_minutes=lunch)["days"][0]
            for person in (1, 2, 3):
                mine = [b for b in day["blocks"] if person in b["who"]]
                assert (mine[0]["at"], mine[-1]["until"]) == ("09:00", "16:00")
                assert all(x["until"] == y["at"] for x, y in zip(mine, mine[1:])), (split, lunch, brief(day))


def test_runs_of_earlier_pieces_count_as_done(planner):
    plan([DANA, AVI], days=2, done={1: {"old", "mine"}, 2: {"old"}})
    assert planner[0]["seen"] == {"old"}
    assert planner[1]["seen"] == {"old", "run1"}


def test_teams():
    levels = lambda *ls: [t["member_ids"] for t in schedule.suggest_teams([{"id": i, "level": x} for i, x in enumerate(ls)])]
    assert levels(3, 3) == [[0, 1]]
    assert levels(4, 2, 5) == [[1], [0, 2]]
    assert levels(1, 2, 3, 4) == [[0, 1], [2, 3]]
