import pytest

from ski_planner import weather


@pytest.fixture(autouse=True)
def no_real_weather(monkeypatch):
    """Tests never go to the network: without a forecast of its own, a test gets "unavailable"."""
    def refuse(*_):
        raise OSError("no network in tests")

    monkeypatch.setattr(weather, "_download", refuse)
    monkeypatch.setattr(weather, "_kept", {})
