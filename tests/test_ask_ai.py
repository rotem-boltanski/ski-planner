"""A request in free text: AI proposes settings, code decides which of them can be true."""

import pytest

from ski_planner.ask_ai import WantedChanges, read_request
from ski_planner.notes_ai import FoundPlan

MEMBERS = [{"id": 7, "name": "Dana"}, {"id": 9, "name": "Avi"}]
DAYS = ["2099-02-27", "2099-02-28"]
STATIONS = {"n1": "Plateau", "n2": "Super-Morzine"}
SETTINGS = {"start_time": "09:00", "end_time": "16:00", "lunch_minutes": 60, "lunch_time": "12:30", "start_id": "n2"}


def read(text="please", settings=SETTINGS, can_split=True, **wanted):
    sent = []
    empty = dict.fromkeys(WantedChanges.model_fields) | {"plans": [], "not_possible": []}

    def ask(question, instructions, shape):
        sent.append(question)
        return shape(**{**empty, **wanted})

    return read_request(text, MEMBERS, settings, DAYS, STATIONS, can_split, ask), sent[0]


def test_only_real_changes_come_back():
    result, _ = read(start_time="10:00", end_time="16:00", start_station="plateau", lunch_minutes=0)
    assert result == {"changes": {"start_time": "10:00", "lunch_minutes": 0, "start_id": "n1"}, "plans": [], "not_possible": []}


def test_the_question_has_the_current_settings_but_no_names():
    _, sent = read("Dana wants to sleep longer")
    assert "Dana" not in sent and "P1 wants to sleep longer" in sent
    assert "start_time: 09:00" in sent and "start_station: Super-Morzine" in sent


@pytest.mark.parametrize("wanted", [{"start_time": "25:00"}, {"end_time": "late"}, {"lunch_minutes": 500}, {"lunch_time": ""}])
def test_impossible_values_are_dropped(wanted):
    assert read(**wanted)[0]["changes"] == {}


def test_a_day_without_time_to_ski_is_refused():
    result, _ = read(start_time="14:30", split="morning")
    assert result["changes"] == {"split": "morning"} and "less than an hour" in result["not_possible"][0]


def test_an_unknown_station_is_reported():
    result, _ = read(end_station="Mars")
    assert result["changes"] == {} and "Mars" in result["not_possible"][0]


def test_split_hours():
    good = read(split="hours", split_start="13:30", split_end="15:00")[0]
    assert good["changes"] == {"split": "hours", "split_start": "13:30", "split_end": "15:00"}
    for start, end in (("13:30", None), ("13:30", "14:00"), ("08:00", "10:00"), ("15:00", "17:00")):
        bad = read(split="hours", split_start=start, split_end=end)[0]
        assert bad["changes"] == {} and len(bad["not_possible"]) == 1


def test_no_split_when_all_have_the_same_level():
    result, _ = read(split="day", can_split=False)
    assert result["changes"] == {} and "same level" in result["not_possible"][0]
    assert read(split="together", can_split=False)[0]["not_possible"] == []


def test_plans_must_be_in_the_request():
    lesson = dict(kind="lesson", title="Lesson of P2", people=["P2"], dates=["2099-02-28"], start="10:00", end=None, station=None, where=None)
    result, _ = read("Avi has a lesson at 10", plans=[FoundPlan(quote="P2 has a lesson at 10", **lesson), FoundPlan(quote="massage", **lesson)],
                     not_possible=["P2 wants sun."])
    assert [(p["title"], p["quote"], p["member_ids"]) for p in result["plans"]] == [("Lesson of Avi", "Avi has a lesson at 10", [9])]
    assert result["not_possible"] == ["Avi wants sun."]
