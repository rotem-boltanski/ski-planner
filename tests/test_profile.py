import pytest

from ski_planner.profile import Discipline, Profile


def test_valid_profile():
    profile = Profile(discipline=Discipline.SKI, level=3)

    assert profile.level == 3
    assert profile.discipline == Discipline.SKI


def test_discipline_values():
    assert Discipline("ski") == Discipline.SKI
    assert Discipline("snowboard") == Discipline.SNOWBOARD


def test_unknown_discipline_value_raises():
    with pytest.raises(ValueError):
        Discipline("surf")


def test_level_out_of_range_raises():
    for level in [0, 6, -1]:
        with pytest.raises(ValueError):
            Profile(discipline=Discipline.SKI, level=level)


def test_discipline_must_be_a_discipline():
    with pytest.raises(ValueError):
        Profile(discipline="surf", level=3)