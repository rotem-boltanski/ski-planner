"""Cut one ski area out of the big OpenSkiData files, without loading them whole.

runs.geojson is ~830 MB, too big to json.load comfortably, so we stream it
feature by feature (ijson) and keep only the features of one ski area.

Usage (from the project folder):
    python scripts/extract_area.py Avoriaz runs
    python scripts/extract_area.py Avoriaz lifts

Reads data/raw/<kind>.geojson, writes data/<area>_<kind>.geojson (small, safe to commit).
Install once:  pip install ijson
"""

import json
import sys
from pathlib import Path

import ijson


def main(area_name: str, kind: str) -> None:
    src = Path("data/raw") / f"{kind}.geojson"
    dst = Path("data") / f"{area_name.lower()}_{kind}.geojson"

    kept = []
    total = 0
    with open(src, "rb") as f:
        for feature in ijson.items(f, "features.item", use_float=True):
            total += 1
            areas = feature["properties"].get("skiAreas") or []
            if any(a["properties"]["name"] == area_name for a in areas):
                # The ski area polygon is repeated inside every feature: drop it, keep the ids.
                feature["properties"]["skiAreas"] = [
                    {"id": a["properties"]["id"], "name": a["properties"]["name"]} for a in areas
                ]
                kept.append(feature)

    with open(dst, "w") as f:
        json.dump({"type": "FeatureCollection", "features": kept}, f)

    print(f"{area_name} {kind}: kept {len(kept)} of {total} features -> {dst}")


if __name__ == "__main__":
    if len(sys.argv) != 3 or sys.argv[2] not in ("runs", "lifts"):
        sys.exit("usage: python scripts/extract_area.py <ski area name> runs|lifts")
    main(sys.argv[1], sys.argv[2])
