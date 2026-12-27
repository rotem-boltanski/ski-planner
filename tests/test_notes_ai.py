import pytest

from ski_planner import notes_ai
from ski_planner.notes_ai import FoundNotes, FoundPlan, read_notes

MEMBERS = [{"id": 7, "name": "Dana", "notes": ""}, {"id": 9, "name": "Avi", "notes": "Lesson with Dana at 10, bad knee"}]
DAYS = ["2099-02-27", "2099-02-28"]
STATIONS = {"n1": "Plateau", "n2": "Zore"}


def found(**changes):
    fields = {"kind": "lesson", "title": "Ski lesson", "quote": "lesson with P1 at 10", "people": ["P1", "P2"],
              "dates": [], "start": "10:00", "end": None, "station": None, "where": None, **changes}
    return FoundPlan(**fields)


def read(*plans, other=(), settings=None):
    sent = []

    def ask(question):
        sent.append(question)
        return FoundNotes(plans=list(plans), other=list(other))

    return read_notes(MEMBERS, settings or {}, DAYS, STATIONS, ask), sent


def test_names_are_not_sent_and_come_back_in_the_answer():
    result, sent = read(found(), other=["P2 has a bad knee."])
    assert "Dana" not in sent[0] and "Avi" not in sent[0]
    assert result["plans"][0]["quote"] == "lesson with Dana at 10"
    assert result["other"] == ["Avi has a bad knee."]


def test_missing_details_stay_missing():
    plan = read(found())[0]["plans"][0]
    assert plan["member_ids"] == [7, 9]
    assert (plan["start"], plan["end"], plan["dates"], plan["place_id"]) == ("10:00", None, [], None)


def test_impossible_details_are_removed():
    plan = read(found(dates=["2099-02-28", "2031-01-01"], start="25:00", end="noon", station="Mars", people=["P8"]))[0]["plans"][0]
    assert (plan["dates"], plan["start"], plan["end"], plan["place_id"], plan["member_ids"]) == (["2099-02-28"], None, None, None, [])
    assert read(found(station="zore"))[0]["plans"][0]["place_id"] == "n2"


def test_made_up_plans_are_dropped():
    assert read(found(quote="massage at 5"))[0]["plans"] == []


def test_no_notes_means_no_question():
    def ask(question):
        raise AssertionError("must not be called")

    assert read_notes([MEMBERS[0]], {}, DAYS, STATIONS, ask) == {"plans": [], "other": []}


def test_the_mark_changes_with_the_notes():
    mark = notes_ai.notes_mark(MEMBERS, {})
    assert mark and mark == notes_ai.notes_mark(MEMBERS, {"split": "day"})
    assert mark != notes_ai.notes_mark(MEMBERS, {"notes": "Table at 13"})
    assert notes_ai.notes_mark([MEMBERS[0]], {}) == ""


def test_without_a_key_the_error_is_clear(monkeypatch):
    pytest.importorskip("anthropic")
    for name in ("ANTHROPIC_API_KEY", "ANTHROPIC_AUTH_TOKEN", "ANTHROPIC_PROFILE"):
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setenv("HOME", "/nonexistent")
    with pytest.raises(notes_ai.NotesUnavailableError):
        notes_ai._ask_claude("hello")
