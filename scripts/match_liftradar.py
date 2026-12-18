"""Match LiftRadar's lifts to the lifts in our graph (comparison only, nothing is changed).

Usage (from the project folder):
    PYTHONPATH=src python scripts/match_liftradar.py data/avoriaz_graph.json data/raw/avoriaz_details.json

A LiftRadar lift matches one of ours when its bottom and top heights (map_bottom_m, map_top_m)
are within 3 m of the bottom and top of our lift. If several of ours fit, the most similar name wins.
Then we map the status: "open" -> open, "closed" -> closed, anything else -> unknown.
"""

import difflib
import json
import re
import sys
import unicodedata
from collections import Counter

from ski_planner.graph import load_graph

HEIGHT_TOLERANCE_M = 3.0


def simple(name: str) -> str:
    """Lowercase, no accents, and without the lift-type code in front (TD6, TK, TPH, ...)."""
    text = unicodedata.normalize("NFKD", name or "").encode("ascii", "ignore").decode().lower()
    text = re.sub(r"^(t[a-z]{1,3}\d?|tph)\s+", "", text)
    return re.sub(r"[^a-z0-9]+", " ", text).strip()


def to_status(value: str | None) -> str:
    return value if value in ("open", "closed") else "unknown"


def main(graph_path: str, details_path: str) -> None:
    graph = load_graph(graph_path)
    ours = [(e, graph.nodes[e.source], graph.nodes[e.target]) for e in graph.edges if e.type == "lift"]
    theirs = json.load(open(details_path))["lifts"]

    used, matched, unmatched = set(), [], []
    for lift in theirs:
        bottom, top = lift.get("map_bottom_m"), lift.get("map_top_m")
        fits = []
        if bottom is not None and top is not None:
            for i, (e, a, b) in enumerate(ours):
                if i not in used and abs(a.elevation - bottom) <= HEIGHT_TOLERANCE_M and abs(b.elevation - top) <= HEIGHT_TOLERANCE_M:
                    score = difflib.SequenceMatcher(None, simple(lift["name"]), simple(a.name)).ratio()
                    fits.append((score, i))
        if not fits:
            unmatched.append(lift)
            continue
        score, i = max(fits)
        used.add(i)
        matched.append((lift, ours[i][1], score, len(fits)))

    print(f"LiftRadar: {len(theirs)} lifts, matched {len(matched)}, not matched {len(unmatched)}")
    print(f"status of matched: {dict(Counter(to_status(m[0]['status']) for m in matched))}")
    weak = [m for m in matched if m[2] < 0.5 or m[3] > 1]
    print(f"\nmatches to double-check (weak name match or several candidates): {len(weak)}")
    for lift, node, score, n in weak:
        print(f"  {lift['name']:26} {lift['status']:8} <-> {node.name[:26]:26} name {score:.2f}, candidates {n}")
    print("\nLiftRadar lifts with no match in our graph:")
    for lift in unmatched:
        print(f"  {lift['name']:26} {lift['status']:8} {lift.get('map_bottom_m')} -> {lift.get('map_top_m')} m")
    print("\nlifts in our graph that LiftRadar does not list (heights):")
    for i, (e, a, b) in enumerate(ours):
        if i not in used:
            print(f"  {a.name[:30]:30} {a.elevation:5.0f} -> {b.elevation:5.0f} m")


if __name__ == "__main__":
    if len(sys.argv) != 3:
        sys.exit("usage: python scripts/match_liftradar.py GRAPH_JSON LIFTRADAR_DETAILS_JSON")
    main(*sys.argv[1:])
