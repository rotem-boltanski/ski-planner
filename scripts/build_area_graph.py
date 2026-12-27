"""Build the graph (lifts + runs) of one ski area from the extracted OpenSkiData files.

Usage (from the project folder):
    python scripts/extract_area.py Avoriaz lifts      # once
    python scripts/extract_area.py Avoriaz runs       # once
    PYTHONPATH=src python scripts/build_area_graph.py Avoriaz
    PYTHONPATH=src python scripts/build_area_graph.py Avoriaz --assume-open
    PYTHONPATH=src python scripts/build_area_graph.py Avoriaz --walk-links   # add short transfers

Writes data/<area>_graph.json (our own format, readable by load_graph).

Honest limits (also written to the output "notes"):
- OpenSkiData has no live status: every edge is "unknown" (--assume-open writes "open",
  ONLY to experiment with routes; never use that file as real status).
- "minutes" are ESTIMATES (length / typical speed). Skill level is applied later (edge_cost).
- Run difficulty uses the Europe scale (all Avoriaz runs say difficultyConvention=europe):
  novice=green, easy=blue, intermediate=red, advanced/expert=black.
- --walk-links adds short "walk" edges between nearby nodes (the graph is otherwise full of
  small gaps between a lift end and the start of a run). Rules: at most 40 m apart, at most
  20 m height difference, never walking UP more than 5 m. Time is an estimate (1 m/s, at
  least 0.5 min). A walk has no opening hours, so its status is always "open".
- Skipped on purpose (and counted): area runs (Polygon), snow parks, two-way runs,
  runs that look uphill. We never guess a direction.
"""

import difflib
import json
import re
import sys
import unicodedata
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

from build_lift_graph import BOARDING_MINUTES, DEFAULT_SPEED, SPEED_M_PER_S, length_m, node_id  # noqa: E402
from ski_planner.junctions import cut_runs  # noqa: E402
from ski_planner.lift_facts import in_use, ride_seconds  # noqa: E402

DIFFICULTY_TO_COLOR = {
    "novice": "green",
    "easy": "blue",
    "intermediate": "red",
    "advanced": "black",
    "expert": "black",
}
# Typical speed on a run in metres per second for an average (level 3) skier. Estimates only.
RUN_SPEED_M_PER_S = {"green": 3.0, "blue": 4.5, "red": 6.0, "black": 7.0, None: 4.5}
MIN_RUN_MINUTES = 0.1  # runs are cut at junctions, so some pieces are very short
WALK_MAX_DISTANCE_M = 40.0
WALK_MAX_HEIGHT_DIFF_M = 20.0
WALK_MAX_CLIMB_M = 5.0
WALK_SPEED_M_PER_S = 1.0
MIN_WALK_MINUTES = 0.5
UPHILL_TOLERANCE_M = 5.0


def path_length_m(coords: list[list[float]]) -> float:
    return sum(length_m(a, b) for a, b in zip(coords, coords[1:]))


def add_node(nodes: dict, point: list[float], name: str) -> str:
    nid = node_id(point[0], point[1])
    nodes.setdefault(nid, {"id": nid, "name": name or nid, "elevation": point[2]})
    return nid


def add_walk_links(
    nodes: dict[str, dict],
    edges: list[dict],
    max_distance: float = WALK_MAX_DISTANCE_M,
    max_climb: float = WALK_MAX_CLIMB_M,
    downhill_radius: float = 0.0,
) -> int:
    """Add "walk" edges between nodes that are close to each other. Returns how many."""
    joined = {(e["from"], e["to"]) for e in edges} | {(e["to"], e["from"]) for e in edges}
    pos = {}
    for nid in nodes:
        _, lon, lat = nid.split("_")  # ids look like n_6.7784_46.1872
        pos[nid] = (float(lon), float(lat))

    added = 0
    ids = list(nodes)
    for i, a in enumerate(ids):
        for b in ids[i + 1:]:
            if (a, b) in joined:
                continue  # already one edge between them (e.g. the two ends of a lift)
            dist = length_m([*pos[a], 0.0], [*pos[b], 0.0])
            height = nodes[b]["elevation"] - nodes[a]["elevation"]
            if dist > max(max_distance, downhill_radius) or abs(height) > WALK_MAX_HEIGHT_DIFF_M:
                continue
            minutes = round(max(MIN_WALK_MINUTES, dist / WALK_SPEED_M_PER_S / 60), 1)
            for source, target, climb in ((a, b, height), (b, a, -height)):
                short_ok = dist <= max_distance and climb <= max_climb  # never walk UP more than max_climb
                long_ok = dist <= downhill_radius and climb <= 0  # longer walks: only downhill or level
                if short_ok or long_ok:
                    edges.append({"from": source, "to": target, "type": "walk",
                                  "lift_type": None, "difficulty": None,
                                  "minutes": minutes, "status": "open"})
                    added += 1
    return added


def add_station_links(nodes: dict[str, dict], edges: list[dict], radius: float, max_climb: float) -> int:
    """Give every lift station that nothing leads into a way in (a longer walk). Returns how many.

    Some lift bottoms sit in the middle of a village, 100-250 m from the nearest run. The normal
    walk rule (a few dozen metres) misses them. For each lift bottom with no incoming edge we add
    a walk from the two nearest other nodes within `radius`, if the climb is small enough.
    """
    has_incoming = {e["to"] for e in edges}
    lift_bottoms = {e["from"] for e in edges if e["type"] == "lift"}
    pos = {}
    for nid in nodes:
        _, lon, lat = nid.split("_")
        pos[nid] = (float(lon), float(lat))

    added = 0
    for station in sorted(lift_bottoms - has_incoming):
        near = []
        for other in nodes:
            if other == station:
                continue
            dist = length_m([*pos[station], 0.0], [*pos[other], 0.0])
            climb = nodes[station]["elevation"] - nodes[other]["elevation"]
            if dist <= radius and climb <= max_climb:
                near.append((dist, other))
        for dist, other in sorted(near)[:12]:
            minutes = round(max(MIN_WALK_MINUTES, dist / WALK_SPEED_M_PER_S / 60), 1)
            edges.append({"from": other, "to": station, "type": "walk", "lift_type": None,
                          "difficulty": None, "minutes": minutes, "status": "open"})
            added += 1
    return added


LIFT_CODE = re.compile(r"^(tk|td\d*|ts\d*|tsd\d*|tph|tlc|tc|tb\d*)$")  # type codes in front of lift names
SMALL_WORDS = {"le", "la", "les", "l", "de", "du", "des", "d", "a", "au", "aux", "et"}
HEIGHT_TOLERANCE_M = 3.0
SLOPE_TOLERANCE_M = 5.0


def clean(name: str | None, lift: bool = False) -> str:
    """Same name written differently -> same text: no accents/capitals/small words, 1re -> 1."""
    text = unicodedata.normalize("NFKD", name or "").encode("ascii", "ignore").decode().lower()
    words = re.sub(r"[^a-z0-9]+", " ", text).split()
    if lift and words and LIFT_CODE.match(words[0]):
        words = words[1:]
    words = [re.sub(r"^(\d+)(re|ere|e|er)$", r"\1", w) for w in words if w not in SMALL_WORDS]
    return " ".join(words)


def names_of(name: str | None, lift: bool = False) -> set[str]:
    return {clean(part, lift) for part in (name or "").split(",") if clean(part, lift)}


def liftradar_status(value: str | None) -> str:
    return value if value in ("open", "closed") else "unknown"


def lift_status_from(radar: dict, name: str | None, bottom: float, top: float) -> str | None:
    """LiftRadar status for one lift (or one piece of a lift), or None if we cannot match it."""
    ours = names_of(name, lift=True)
    exact = [r for r in radar["lifts"] if r.get("map_bottom_m") is not None
             and abs(bottom - r["map_bottom_m"]) <= HEIGHT_TOLERANCE_M and abs(top - r["map_top_m"]) <= HEIGHT_TOLERANCE_M]
    if exact:  # same heights: if there are twins, the most similar name wins
        best = max(exact, key=lambda r: max((difflib.SequenceMatcher(None, clean(r["name"], True), n).ratio() for n in ours), default=0))
        return liftradar_status(best["status"])
    inside = [r for r in radar["lifts"] if r.get("map_bottom_m") is not None and clean(r["name"], True) in ours
              and r["map_bottom_m"] - HEIGHT_TOLERANCE_M <= bottom and top <= r["map_top_m"] + HEIGHT_TOLERANCE_M]
    if inside and len({r["status"] for r in inside}) == 1:  # a piece of a longer lift with the same name
        return liftradar_status(inside[0]["status"])
    return None


def run_status_from(radar: dict, name: str | None, ends: tuple[float, float]) -> str | None:
    """LiftRadar status for one run (or one piece of a run), or None if we cannot match it."""
    fits = [r for r in radar["slopes"] if clean(r["name"]) in names_of(name)
            and all(r["map_bottom_m"] - SLOPE_TOLERANCE_M <= h <= r["map_top_m"] + SLOPE_TOLERANCE_M for h in ends)]
    if fits and len({r["status"] for r in fits}) == 1:
        return liftradar_status(fits[0]["status"])
    return None


def main(
    area: str,
    assume_open: bool,
    walk_links: bool,
    walk_radius: float = WALK_MAX_DISTANCE_M,
    walk_climb: float = WALK_MAX_CLIMB_M,
    two_way_runs: bool = False,
    station_radius: float = 0.0,
    downhill_radius: float = 0.0,
    liftradar_path: str | None = None,
) -> None:
    status = "open" if assume_open else "unknown"
    radar = json.load(open(liftradar_path)) if liftradar_path else None
    matched = Counter()
    lifts = json.load(open(Path("data") / f"{area.lower()}_lifts.geojson"))["features"]
    unused = sum(not in_use(lift) for lift in lifts)
    lifts = [lift for lift in lifts if in_use(lift)]
    runs = json.load(open(Path("data") / f"{area.lower()}_runs.geojson"))["features"]
    whole_runs = len(runs)
    runs = cut_runs(runs, lifts)

    nodes: dict[str, dict] = {}
    edges: list[dict] = []
    skipped = Counter()
    if unused:
        skipped["lift: not in use any more"] = unused

    for feat, seconds in zip(lifts, ride_seconds(lifts)):
        p, coords = feat["properties"], feat["geometry"]["coordinates"]
        if feat["geometry"]["type"] != "LineString" or len(coords) < 2:
            skipped["lift: not a line"] += 1
            continue
        bottom, top = (coords[0], coords[-1]) if coords[0][2] <= coords[-1][2] else (coords[-1], coords[0])
        a, b = add_node(nodes, bottom, p.get("name")), add_node(nodes, top, p.get("name"))
        if a == b:
            skipped["lift: both ends same node"] += 1
            continue
        speed = SPEED_M_PER_S.get(p.get("liftType"), DEFAULT_SPEED)
        if p.get("liftType") == "chair_lift" and (p.get("capacity") or 0) >= 2000:
            speed = 5.0  # chairs that carry 2000+ people an hour are detachable (fast)
        minutes = round(length_m(bottom, top) / speed / 60 + BOARDING_MINUTES, 1)
        if seconds:  # when OpenStreetMap has the ride time
            minutes = round(seconds / 60 + BOARDING_MINUTES, 1)
        lift_state = lift_status_from(radar, p.get("name"), bottom[2], top[2]) if radar else None
        matched["lifts from LiftRadar" if lift_state else "lifts without status"] += 1
        edges.append({"from": a, "to": b, "type": "lift", "lift_type": p.get("liftType"),
                      "difficulty": None, "minutes": minutes, "status": lift_state or status})
    lift_nodes = set(nodes)

    for feat in runs:
        p, geom = feat["properties"], feat["geometry"]
        uses = p.get("uses") or []
        if geom["type"] != "LineString":
            skipped["run: area (Polygon)"] += 1
            continue
        if "downhill" not in uses:
            skipped["run: not downhill (snow park etc.)"] += 1
            continue
        two_way = p.get("oneway") is False
        if two_way and not two_way_runs:
            skipped["run: two-way (use --two-way-runs)"] += 1
            continue
        coords = geom["coordinates"]
        directions = [(coords[0], coords[-1])]
        if two_way:
            directions.append((coords[-1], coords[0]))  # also the other way, if it is not uphill
        color = DIFFICULTY_TO_COLOR.get(p.get("difficulty"))
        speed = RUN_SPEED_M_PER_S[color]
        minutes = round(max(MIN_RUN_MINUTES, path_length_m(coords) / speed / 60), 2)
        for source_point, target_point in directions:
            if target_point[2] > source_point[2] + UPHILL_TOLERANCE_M:
                skipped["run: direction looks uphill (not used)"] += 1
                continue
            a = add_node(nodes, source_point, p.get("name"))
            b = add_node(nodes, target_point, p.get("name"))
            if a == b:
                skipped["run: both ends same node"] += 1
                continue
            run_state = run_status_from(radar, p.get("name"), (source_point[2], target_point[2])) if radar else None
            matched["runs from LiftRadar" if run_state else "runs without status"] += 1
            edges.append({"from": a, "to": b, "type": "run", "lift_type": None,
                          "difficulty": color, "minutes": minutes, "status": run_state or status})

    walks = add_walk_links(nodes, edges, walk_radius, walk_climb, downhill_radius) if walk_links else 0
    if station_radius > 0:
        walks += add_station_links(nodes, edges, station_radius, walk_climb)

    out = {
        "notes": "Minutes are estimates. "
        + ("ASSUMED OPEN for experiments, NOT real status." if assume_open
           else "status is unknown for all (no live data).")
        + (" Walk links added (estimates, status open)." if walk_links else ""),
        "nodes": list(nodes.values()),
        "edges": edges,
    }
    dst = Path("data") / f"{area.lower()}_graph.json"
    json.dump(out, open(dst, "w"), indent=1)

    run_nodes = {e["from"] for e in edges if e["type"] == "run"} | {
        e["to"] for e in edges if e["type"] == "run"}
    print(f"{area}: {len(nodes)} nodes, {len(edges)} edges "
          f"({sum(e['type'] == 'lift' for e in edges)} lifts, "
          f"{sum(e['type'] == 'run' for e in edges)} runs, {walks} walks) -> {dst}")
    print(f"{whole_runs} runs cut into {len(runs)} pieces where they meet others")
    print(f"nodes shared by a lift and a run: {len(lift_nodes & run_nodes)}")
    if radar:
        print("status:", dict(matched))
    print("skipped:")
    for reason, n in skipped.most_common():
        print(f"  {n:4} {reason}")


if __name__ == "__main__":
    flags = {"--assume-open", "--walk-links", "--two-way-runs"}
    options = {a.split("=")[0]: float(a.split("=")[1]) for a in sys.argv[1:] if a.startswith("--walk-") and "=" in a}
    liftradar_path = next((a.split("=", 1)[1] for a in sys.argv[1:] if a.startswith("--liftradar=")), None)
    downhill_radius = next((float(a.split("=")[1]) for a in sys.argv[1:] if a.startswith("--downhill-walk-radius=")), 0.0)
    station_radius = next((float(a.split("=")[1]) for a in sys.argv[1:] if a.startswith("--station-radius=")), 0.0)
    args = [a for a in sys.argv[1:] if a not in flags and not a.startswith("--walk-radius=")
            and not a.startswith("--walk-climb=") and not a.startswith("--station-radius=") and not a.startswith("--downhill-walk-radius=") and not a.startswith("--liftradar=")]
    if len(args) != 1:
        sys.exit("usage: python scripts/build_area_graph.py <ski area name> [--assume-open] [--walk-links] [--walk-radius=M] [--walk-climb=M] [--two-way-runs] [--station-radius=M] [--downhill-walk-radius=M] [--liftradar=FILE]")
    main(
        args[0],
        "--assume-open" in sys.argv,
        "--walk-links" in sys.argv,
        options.get("--walk-radius", WALK_MAX_DISTANCE_M),
        options.get("--walk-climb", WALK_MAX_CLIMB_M),
        "--two-way-runs" in sys.argv,
        station_radius,
        downhill_radius,
        liftradar_path,
    )
