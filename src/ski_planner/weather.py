"""The weather of a ski day: what the forecast says, and what the planner does about it.

The forecast comes from Open-Meteo (free, no key). We ask for one point in the middle of the
resort at three heights, and turn the ski hours of every day into a few plain facts. Fixed rules
then make some runs worth less at some times, so the plan looks elsewhere first. The rules never
say that a lift is closed or open, and never change the hours the user chose.

Without a forecast (too far ahead, or the service does not answer) the plan ignores the weather
and says so.
"""

import json
import threading
import time
import urllib.parse
import urllib.request
from dataclasses import dataclass
from datetime import date, datetime

from ski_planner.graph import Edge, Graph
from ski_planner.hours import CABINS

URL = "https://api.open-meteo.com/v1/forecast"
SOURCE = {"source": "Open-Meteo", "url": "https://open-meteo.com/"}
HOURLY = ("temperature_2m", "rain", "snowfall", "weather_code", "visibility", "wind_gusts_10m")
DAYS_AHEAD = 16  # today and the 15 days after it
KEEP_SECONDS = 3600
RETRY_SECONDS = 300  # after a failure
SKI_HOURS = range(9, 17)

# Our own estimates, not official limits. Forecast wind is for the valley and slopes around, so ridges can be worse.
WINDY_GUSTS = 50  # km/h
STORM_GUSTS = 75  # km/h
POOR_VISIBILITY = 1000  # metres
FRESH_SNOW = 10  # cm during the ski hours
HEAVY_SNOW = 15  # cm during the ski hours
WET_RAIN = 1  # mm during the ski hours
WARM = 5  # degrees C: the snow gets soft in the afternoon
SOFT_AFTER = 12 * 60  # minutes since midnight
HIGH_PART = 0.75  # the top quarter of the resort's height counts as high

# What a minute on a run is worth, compared to a normal day (1.0).
HIGH_IN_BAD_WEATHER = 0.3
STEEP_IN_POOR_VISIBILITY = 0.5
SOFT_SNOW = 0.3  # at the bottom of the resort; it grows to 1.0 where the snow stays firm
OPEN_CHAIR_IN_WIND = 0.6


@dataclass(frozen=True)
class Conditions:
    """What the planner needs to know. Heights are in metres, None means the rule is not needed."""

    avoid_above: float | None = None  # wind, storm or fog: runs that start higher are worth less
    exposed_above: float | None = None  # wind: so are open chairs and drags that end higher
    poor_visibility: bool = False
    soft_below: float | None = None  # warm: the lower a run is, the less it is worth from noon on
    bottom: float = 0.0  # the lowest station, only used with soft_below

    def run_worth(self, edge: Edge, graph: Graph, at: float) -> float:
        top, bottom = graph.nodes[edge.source].elevation, graph.nodes[edge.target].elevation
        worth = 1.0
        if self.avoid_above is not None and top > self.avoid_above:
            worth *= HIGH_IN_BAD_WEATHER
        if self.poor_visibility and edge.difficulty in ("red", "black"):
            worth *= STEEP_IN_POOR_VISIBILITY
        middle = (top + bottom) / 2
        if self.soft_below is not None and at >= SOFT_AFTER and middle < self.soft_below:
            firm = max(0.0, (middle - self.bottom) / (self.soft_below - self.bottom))
            worth *= SOFT_SNOW + (1 - SOFT_SNOW) * firm
        return worth

    def ride_worth(self, edge: Edge, graph: Graph) -> float:
        exposed = self.exposed_above is not None and edge.type == "lift" and edge.lift_type not in CABINS
        return OPEN_CHAIR_IN_WIND if exposed and graph.nodes[edge.target].elevation > self.exposed_above else 1.0


CALM = Conditions()


@dataclass(frozen=True)
class DayWeather:
    """One day. `state`: "forecast", "too_early" (no forecast yet) or "unavailable"."""

    state: str
    conditions: Conditions = CALM
    kind: str = ""  # "storm", "wind", "fog", "warm" or "normal"
    advice: tuple[str, ...] = ()
    levels: tuple[tuple[int, int, int], ...] = ()  # (height, lowest, highest temperature)
    gusts: int | None = None
    snow_cm: float = 0.0
    updated: str | None = None

    def as_dict(self) -> dict:
        if self.state != "forecast":
            return {"state": self.state}
        return {
            "state": self.state, "kind": self.kind, "advice": list(self.advice), "gusts_kmh": self.gusts,
            "levels": [{"elevation_m": h, "min_c": low, "max_c": high} for h, low, high in self.levels],
            "snow_cm": self.snow_cm, "updated": self.updated, **SOURCE,
        }


TOO_EARLY = DayWeather("too_early")
UNAVAILABLE = DayWeather("unavailable")


def _numbers(rows: list[dict], name: str) -> list[float]:
    return [row[name] for row in rows if row.get(name) is not None]


def _warm_up_to(levels) -> float | None:
    """The height up to which it gets WARM, or None if it is colder everywhere."""
    points = sorted((height, high) for height, _, high in levels)
    if points[0][1] <= WARM:
        return None
    for (low, warm), (high, cold) in zip(points, points[1:]):
        if cold < WARM:
            return low + (high - low) * (warm - WARM) / (warm - cold)
    return points[-1][0]


def judge(by_height: dict[float, list[dict]], updated: str | None = None) -> DayWeather:
    """Turn the hourly rows of one day (one list for every height) into facts, rules and advice."""
    heights = sorted(by_height)
    if any(len(_numbers(by_height[h], "temperature_2m")) < len(SKI_HOURS) for h in heights):
        return UNAVAILABLE  # half a forecast is no forecast
    low, high = heights[0], heights[-1]
    exact = []
    for height in heights:
        temperatures = _numbers(by_height[height], "temperature_2m")
        exact.append((height, min(temperatures), max(temperatures)))
    everything = [row for rows in by_height.values() for row in rows]
    gusts = max(_numbers(everything, "wind_gusts_10m"), default=None)
    snow = max(sum(_numbers(by_height[h], "snowfall")) for h in heights)
    rain = max(sum(_numbers(by_height[h], "rain")) for h in heights)
    thunder = any(code >= 95 for code in _numbers(everything, "weather_code"))
    views = _numbers(by_height[high], "visibility")
    fog = bool(views) and sum(v < POOR_VISIBILITY for v in views) * 2 >= len(views)

    windy = gusts is not None and gusts >= WINDY_GUSTS
    storm = thunder or (gusts is not None and gusts >= STORM_GUSTS) or (windy and snow >= HEAVY_SNOW)
    high_part = low + (high - low) * HIGH_PART
    soft_below = _warm_up_to(exact)
    conditions = Conditions(
        avoid_above=high_part if storm or windy or fog else None,
        exposed_above=high_part if storm or windy else None,
        poor_visibility=fog or storm,
        soft_below=soft_below,
        bottom=low if soft_below is not None else 0.0,
    )

    advice = []
    if storm:
        advice.append("Storm likely. The plan stays lower where it can. Expect closed lifts, and consider a shorter day or a day off.")
    elif windy:
        advice.append("Strong wind. High lifts may close, so the plan uses them less.")
    if thunder:
        advice.append("Thunder is possible. Leave ridges and open lifts early.")
    if fog and not storm:
        advice.append("Poor visibility up high. The plan prefers lower and easier runs.")
    if soft_below is not None and soft_below >= high:
        advice.append("Warm day. The snow gets soft everywhere from noon, so the plan prefers the highest runs in the afternoon.")
    elif soft_below is not None:
        advice.append(f"Warm day. Below about {round(soft_below, -2):.0f} m the snow gets soft from noon, so the plan goes there less in the afternoon.")
    if snow >= FRESH_SNOW:
        advice.append("A lot of fresh snow. Stay on open, marked runs and check the avalanche risk with the resort.")
    if rain >= WET_RAIN:
        advice.append("Rain is possible lower down. Take a waterproof jacket.")
    kind = "storm" if storm else "wind" if windy else "fog" if fog else "warm" if soft_below is not None else "normal"
    levels = tuple((round(h), round(a), round(b)) for h, a, b in exact)
    return DayWeather("forecast", conditions, kind, tuple(advice), levels,
                      None if gusts is None else round(gusts), round(snow, 1), updated)


def _download(position: tuple[float, float], heights: tuple[float, ...]) -> list[dict]:
    """The answer of Open-Meteo, one item for every height. Only the place of the resort is sent."""
    longitude, latitude = position
    query = urllib.parse.urlencode({
        "latitude": ",".join([f"{latitude:.3f}"] * len(heights)),
        "longitude": ",".join([f"{longitude:.3f}"] * len(heights)),
        "elevation": ",".join(f"{h:.0f}" for h in heights),
        "hourly": ",".join(HOURLY),
        "timezone": "auto",
        "forecast_days": DAYS_AHEAD,
    }, safe=",")
    with urllib.request.urlopen(f"{URL}?{query}", timeout=6) as answer:
        return json.load(answer)


def read_answer(answer: list[dict], heights: tuple[float, ...], updated: str | None = None) -> dict[str, DayWeather]:
    """date text -> weather, for every day in the answer."""
    if not isinstance(answer, list) or len(answer) != len(heights):
        raise ValueError("unexpected forecast")
    days: dict[str, dict[float, list[dict]]] = {}
    for height, place in zip(heights, answer):
        hourly = place["hourly"]
        for i, moment in enumerate(hourly["time"]):  # "2027-02-20T09:00", local time
            if int(moment[11:13]) in SKI_HOURS:
                row = {name: hourly[name][i] for name in HOURLY}
                days.setdefault(moment[:10], {}).setdefault(height, []).append(row)
    return {day: judge(by_height, updated) for day, by_height in days.items() if len(by_height) == len(heights)}


_kept: dict[tuple, tuple[float, dict | None]] = {}  # place -> (good until, answer or None)
_lock = threading.Lock()


def _forecast(position, heights) -> dict[str, DayWeather] | None:
    key = (position, heights)
    with _lock:  # one download at a time, the others wait for its answer
        until, days = _kept.get(key, (0, None))
        if time.monotonic() < until:
            return days
        try:
            updated = datetime.now().astimezone().isoformat(timespec="minutes")
            days, keep = read_answer(_download(position, heights), heights, updated), KEEP_SECONDS
        except (OSError, ValueError, KeyError, TypeError, IndexError):
            days, keep = None, RETRY_SECONDS
        _kept[key] = (time.monotonic() + keep, days)
        return days


def weather_for(position, heights, days: list[date | None]) -> list[DayWeather | None]:
    """The weather of every day. None if the day has no date or we do not know where the resort is."""
    result = []
    for day in days:
        if day is None or position is None:
            result.append(None)
        elif (day - date.today()).days >= DAYS_AHEAD:
            result.append(TOO_EARLY)
        else:
            forecast = _forecast(position, heights)
            result.append(UNAVAILABLE if forecast is None else forecast.get(day.isoformat(), UNAVAILABLE))
    return result
