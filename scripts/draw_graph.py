"""Draw a built graph as a map you can open in the browser (one SVG file, no libraries).

Usage (from the project folder):
    python scripts/draw_graph.py data/avoriaz_graph.json "Prodains Express"
    open data/avoriaz_graph.svg

The second argument is part of a node name: from there we follow the edges (ignoring
status) and colour what can be reached. Lifts are thick lines with their name:
  blue = you can get on it from the start, red = you cannot.
Runs are thin lines coloured by difficulty (green, blue, red, black, grey = unknown);
walks are dashed. Lines are straight between the two ends (not the real shape of the run).
Hover over a line to see its name. Read-only: nothing else is changed.
"""

import json
import math
import sys
import xml.etree.ElementTree as ET
from collections import deque
from pathlib import Path

WIDTH, HEIGHT, MARGIN = 1800, 1200, 40
RUN_COLORS = {"green": "#2e9e44", "blue": "#2f6fdb", "red": "#d62f2f", "black": "#222222", None: "#999999"}


def lon_lat(node_id: str) -> tuple[float, float]:
    _, lon, lat = node_id.split("_")  # ids look like n_6.7784_46.1872
    return float(lon), float(lat)


def main(path: str, start_text: str) -> None:
    graph = json.load(open(path))
    nodes = {n["id"]: n for n in graph["nodes"]}
    edges = graph["edges"]

    # Which nodes can be reached from the start (following directions, ignoring status)?
    starts = [n for n in nodes.values() if start_text.lower() in n["name"].lower()]
    if not starts:
        sys.exit(f"no node has a name containing {start_text!r}")
    start = min(starts, key=lambda n: n["elevation"])["id"]
    out: dict[str, list[str]] = {n: [] for n in nodes}
    for e in edges:
        out[e["from"]].append(e["to"])
    seen = {start}
    queue = deque([start])
    while queue:
        for nxt in out[queue.popleft()]:
            if nxt not in seen:
                seen.add(nxt)
                queue.append(nxt)

    # Map longitude/latitude to the picture (north up).
    pos = {n: lon_lat(n) for n in nodes}
    lat0 = sum(p[1] for p in pos.values()) / len(pos)
    xs = [p[0] * math.cos(math.radians(lat0)) for p in pos.values()]
    ys = [p[1] for p in pos.values()]
    scale = min((WIDTH - 2 * MARGIN) / (max(xs) - min(xs) or 1), (HEIGHT - 2 * MARGIN) / (max(ys) - min(ys) or 1))

    def xy(node_id: str) -> tuple[float, float]:
        lon, lat = pos[node_id]
        return (MARGIN + (lon * math.cos(math.radians(lat0)) - min(xs)) * scale,
                HEIGHT - MARGIN - (lat - min(ys)) * scale)

    ET.register_namespace("", "http://www.w3.org/2000/svg")
    svg = ET.Element("{http://www.w3.org/2000/svg}svg", width=str(WIDTH), height=str(HEIGHT),
                     style="background:#fafafa")

    def add(tag: str, text: str | None = None, **attrs: str) -> ET.Element:
        element = ET.SubElement(svg, f"{{http://www.w3.org/2000/svg}}{tag}", attrs)
        element.text = text
        return element

    add("text", "lift: blue = reachable from the start, red = not reachable | "
        "runs: green/blue/red/black/grey = difficulty | dashed = walk",
        x="12", y="22", **{"font-size": "15", "font-family": "sans-serif"})

    for layer in ("walk", "lift", "run"):  # runs on top, so they stay visible over lifts
        for e in edges:
            if e["type"] != layer:
                continue
            (x1, y1), (x2, y2) = xy(e["from"]), xy(e["to"])
            name = f'{nodes[e["from"]]["name"]} -> {nodes[e["to"]]["name"]} ({e["type"]})'
            coords = {"x1": f"{x1:.1f}", "y1": f"{y1:.1f}", "x2": f"{x2:.1f}", "y2": f"{y2:.1f}"}
            if layer == "walk":
                line = add("line", stroke="#bbb", **{"stroke-width": "1", "stroke-dasharray": "3 3"}, **coords)
            elif layer == "run":
                line = add("line", stroke=RUN_COLORS.get(e["difficulty"], "#999"),
                           **{"stroke-width": "2", "opacity": "0.8"}, **coords)
            else:
                color = "#1a5fd0" if e["from"] in seen else "#e01020"
                line = add("line", stroke=color, **{"stroke-width": "5", "opacity": "0.9"}, **coords)
                add("text", nodes[e["from"]]["name"], x=f"{(x1 + x2) / 2 + 4:.1f}", y=f"{(y1 + y2) / 2:.1f}",
                    fill=color, **{"font-size": "13", "font-family": "sans-serif"})
            ET.SubElement(line, "{http://www.w3.org/2000/svg}title").text = name  # shown on hover

    dst = Path(path).with_suffix(".svg")
    ET.ElementTree(svg).write(dst, encoding="utf-8", xml_declaration=True)
    print(f"wrote {dst}: {len(nodes)} nodes, {len(edges)} edges, start = {nodes[start]['name']}")


if __name__ == "__main__":
    if len(sys.argv) != 3:
        sys.exit('usage: python scripts/draw_graph.py GRAPH_JSON "PART OF THE START NODE NAME"')
    main(sys.argv[1], sys.argv[2])
