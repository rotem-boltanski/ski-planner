from datetime import date

import pytest

from ski_planner.store import MemberNotFoundError, Store


@pytest.fixture
def store():
    s = Store()
    yield s
    s.close()


def test_add_and_list_members(store):
    store.add_member("Dana", 3)
    store.add_member("Avi", 4, "snowboard", "avoids black runs")
    names = [m["name"] for m in store.members()]
    assert names == ["Avi", "Dana"]
    assert store.members()[0]["discipline"] == "snowboard"


@pytest.mark.parametrize("name, level, discipline", [("", 3, "ski"), ("X", 0, "ski"), ("X", 6, "ski"), ("X", 3, "sled")])
def test_bad_members_are_refused(store, name, level, discipline):
    with pytest.raises(ValueError):
        store.add_member(name, level, discipline)


def test_names_are_unique(store):
    store.add_member("Dana", 3)
    with pytest.raises(Exception):
        store.add_member("Dana", 2)


def test_update_changes_only_what_is_given(store):
    member_id = store.add_member("Dana", 3, notes="knee")
    store.update_member(member_id, level=4)
    member = store.get_member(member_id)
    assert (member["level"], member["notes"], member["name"]) == (4, "knee", "Dana")


def test_unknown_member(store):
    with pytest.raises(MemberNotFoundError):
        store.get_member(99)
    with pytest.raises(MemberNotFoundError):
        store.mark_done(99, "avoriaz", ["a"])


def test_mark_done_counts_only_new_runs(store):
    member_id = store.add_member("Dana", 3)
    assert store.mark_done(member_id, "avoriaz", ["a", "b"], date(2027, 2, 27)) == 2
    assert store.mark_done(member_id, "avoriaz", ["b", "c"]) == 1
    assert store.done_runs(member_id, "avoriaz") == {"a", "b", "c"}
    assert store.done_runs(member_id, "bansko") == set()


def test_group_seen_is_what_everyone_did(store):
    dana = store.add_member("Dana", 3)
    avi = store.add_member("Avi", 3)
    store.mark_done(dana, "avoriaz", ["a", "b"])
    store.mark_done(avi, "avoriaz", ["b", "c"])
    assert store.done_by_all([dana, avi], "avoriaz") == {"b"}
    assert store.done_by_all([], "avoriaz") == set()


def test_deleting_a_member_deletes_their_history(store):
    member_id = store.add_member("Dana", 3)
    store.mark_done(member_id, "avoriaz", ["a"])
    store.delete_member(member_id)
    other = store.add_member("Avi", 3)
    assert store.done_runs(other, "avoriaz") == set()
    assert store._db.execute("SELECT COUNT(*) FROM runs_done").fetchone()[0] == 0


def test_forget_clears_one_area(store):
    member_id = store.add_member("Dana", 3)
    store.mark_done(member_id, "avoriaz", ["a"])
    store.mark_done(member_id, "bansko", ["z"])
    assert store.forget(member_id, "avoriaz") == 1
    assert store.done_runs(member_id, "bansko") == {"z"}


def test_data_survives_reopening_the_file(tmp_path):
    path = tmp_path / "ski.db"
    first = Store(path)
    member_id = first.add_member("Dana", 3)
    first.mark_done(member_id, "avoriaz", ["a"])
    first.close()
    second = Store(path)
    assert second.done_runs(member_id, "avoriaz") == {"a"}
    second.close()


def test_groups_keep_shared_choices_and_members(store):
    dana = store.add_member("Dana", 3)
    avi = store.add_member("Avi", 2)
    trip = store.add_group("Friends in Bansko", {"area": "bansko", "days": 4}, [dana, avi])
    group = store.get_group(trip)
    assert group["settings"] == {"area": "bansko", "days": 4}
    assert group["member_ids"] == sorted([dana, avi])
    store.update_group(trip, settings={"area": "avoriaz"}, member_ids=[dana])
    group = store.get_group(trip)
    assert (group["name"], group["settings"], group["member_ids"]) == ("Friends in Bansko", {"area": "avoriaz"}, [dana])


def test_groups_list_delete_and_unknown_ids(store):
    from ski_planner.store import GroupNotFoundError

    dana = store.add_member("Dana", 3)
    trip = store.add_group("Family", {}, [dana])
    assert [g["name"] for g in store.groups()] == ["Family"]
    store.delete_group(trip)
    assert store.groups() == []
    assert store.get_member(dana)["name"] == "Dana"  # deleting a trip never deletes people
    with pytest.raises(GroupNotFoundError):
        store.get_group(trip)
    with pytest.raises(MemberNotFoundError):
        store.add_group("Ghosts", {}, [99])


def test_deleting_a_member_removes_them_from_groups(store):
    dana = store.add_member("Dana", 3)
    avi = store.add_member("Avi", 3)
    trip = store.add_group("Family", {}, [dana, avi])
    store.delete_member(dana)
    assert store.get_group(trip)["member_ids"] == [avi]
