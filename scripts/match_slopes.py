"""How many of OUR runs can get a status from LiftRadar's slopes? (report only, nothing is changed)

Usage (from the project folder):
    python scripts/match_slopes.py data/avoriaz_runs.geojson data/raw/avoriaz_details.json

A LiftRadar slope is one long named run (e.g. BLEUE D'ARARE, 1733 -> 2222 m). In OpenSkiData the
same run is often cut into several pieces, and the name can be written differently
("Le Crot" / "Crôt", "Bleue de Chavanette" / "BLEUE CHAVANETTE", "Proclou 1re Glisse" / "PROCLOU 1 GLISSE").
A piece of ours gets the slope's status when
  1. the names are the same after cleaning (no accents, no small words like le/la/de, 1re -> 1);
     our name may hold several names separated by commas: any one of them may match, and
  2. both ends of the piece lie inside the slope's height range (plus 5 m).
"""

import json
import re
import sys
import unicodedata
from collections import Counter

TOLERANCE_M = 5.0
SMALL_WORDS = {"le", "la", "les", "l", "de", "du", "des", "d", "a", "au", "aux", "et"}


def clean(name: str | None) -> str:
    text = unicodedata.normalize("NFKD", name or "").encode("ascii", "ignore").decode().lower()
    words = re.sub(r"[^a-z0-9]+", " ", text).split()
    words = [re.sub(r"^(\d+)(re|ere|e|er)$", r"\1", w) for w in words if w not in SMALL_WORDS]
    return " ".join(words)


def our_names(name: str | None) -> set[str]:
    return {clean(part) for part in (name or "").split(",") if clean(part)}


def main(runs_path: str, details_path: str) -> None:
    slopes = json.load(open(details_path))["slopes"]
    features = [f for f in json.load(open(runs_path))["features"] if f["geometry"]["type"] == "LineString"]
    by_name: dict[str, list[dict]] = {}
    for s in slopes:
        by_name.setdefault(clean(s["name"]), []).append(s)

    outcome = Counter()
    hits = Counter()
    unmatched_names = Counter()
    for f in features:
        coords = f["geometry"]["coordinates"]
        name = f["properties"].get("name")
        ends = (coords[0][2], coords[-1][2])
        candidates = [s for part in our_names(name) for s in by_name.get(part, [])]
        if not candidates:
            outcome["no slope with this name"] += 1
            unmatched_names[name or "(no name)"] += 1
            continue
        fits = [s for s in candidates
                if all(s["map_bottom_m"] - TOLERANCE_M <= h <= s["map_top_m"] + TOLERANCE_M for h in ends)]
        if not fits:
            outcome["name matches, heights do not"] += 1
        elif len({s["status"] for s in fits}) > 1:
            outcome["several slopes fit, statuses differ"] += 1
        else:
            outcome["status found"] += 1
            for s in fits:
                hits[s["name"]] += 1

    print(f"our runs (lines): {len(features)}; LiftRadar slopes: {len(slopes)}")
    for reason, n in outcome.most_common():
        print(f"  {n:4} {reason}")
    print("\nLiftRadar slopes that no run of ours matched:")
    for s in slopes:
        if s["name"] not in hits:
            print(f"  {s['name']:28} {s['status']:8} {s['map_bottom_m']} -> {s['map_top_m']} m")
    print("\nmost common run names of ours with no slope (top 15):")
    for name, n in unmatched_names.most_common(15):
        print(f"  {n:3} {name}")


if __name__ == "__main__":
    if len(sys.argv) != 3:
        sys.exit("usage: python scripts/match_slopes.py RUNS_GEOJSON LIFTRADAR_DETAILS_JSON")
    main(*sys.argv[1:])
