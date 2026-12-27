import pytest

from ski_planner.names import readable


@pytest.mark.parametrize("name, expected", [
    ("Séraussaix, Les Cretes de Zore", "Séraussaix, Les Cretes de Zore"),
    ("Железен мост - Плато, Моста, Mosta", "Mosta"),
    ("Чалин валог 1, Chalin Valog 1, Чалин валог 2", "Chalin Valog 1"),
    ("Плато 1", "Plato 1"),
    ("Шилигарник 2", "Shiligarnik 2"),
    ("Старата писта", "Starata pista"),
    ("Трасе за биатлон", "Trase za biatlon"),
    ("Ски път", "Ski pat"),
    ("Балканиада", "Balkaniada"),
    ("Плато, плато", "Plato"),
    (None, None),
    ("", ""),
])
def test_readable(name, expected):
    assert readable(name) == expected
