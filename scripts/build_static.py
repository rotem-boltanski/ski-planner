"""Build the static web page of the ski planner (page, manifest, icons).

Save as scripts/build_static.py in the project folder and run from there:

    python scripts/build_static.py

It writes src/ski_planner/static/ (index.html, manifest.webmanifest, icon-*.png, icon.svg).
"""

import json
import math
import random
import struct
import zlib
from pathlib import Path

static = Path("src/ski_planner/static")
static.mkdir(parents=True, exist_ok=True)


# ---------- the logo: a peak split by a ski track, in flat, loud colours like a board graphic ----------
# Everything is a polygon on a 512 x 512 canvas, so the PNG and SVG icons are drawn from the same list.
INK, WHITE, ACCENT = (13, 35, 64), (255, 255, 255), (31, 102, 245)
SKY, SUN, FAR = (155, 220, 255), (255, 210, 63), (91, 159, 224)
STRIPE, JACKET, SNOW, FACET = (255, 115, 80), (255, 115, 80), (241, 247, 252), (207, 228, 245)  # SNOW is also the page colour
TOP, CORNER, BASE = 84, 390, 410  # the tip, where the round corners start, the bottom line


def track(y):
    """Left and right edge of the ski track at height y: an S that gets wider on the way down."""
    t = min(max((y - TOP - 26) / (BASE - TOP - 26), 0), 1)
    middle = 256 + 46 * math.sin(2 * math.pi * t) * (0.35 + 0.65 * t)
    half = (5 + 45 * t**1.4) / 2 if y >= TOP + 26 else 2.5 * (y - TOP) / 26
    return middle - half, middle + half


def slope(y):
    """Left edge of the mountain at height y (the right edge is its mirror image)."""
    if y <= CORNER:
        return 256 - 200 * (y - TOP) / (CORNER - TOP)
    k = 1 - math.sqrt(1 - (y - CORNER) / (BASE - CORNER))
    return 56 * (1 - k) ** 2 + 88 * k * (1 - k) + 66 * k * k


def pine(x, foot, height):
    """A small pine tree: three layers, as one polygon."""
    w = height * 0.3
    right = [(0, 1), (0.55, 0.68), (0.3, 0.68), (0.8, 0.36), (0.45, 0.36), (1, 0.06), (0.14, 0.06), (0.14, -0.1)]
    points = [(x + w * a, foot - height * b) for a, b in right]
    return points + [(2 * x - px, py) for px, py in reversed(points)]


def disc(x, y, r):
    """A circle, as a polygon with enough corners to look round."""
    n = max(12, int(r))
    return [(x + r * math.cos(2 * k * math.pi / n), y + r * math.sin(2 * k * math.pi / n)) for k in range(n)]


def stroke(points, width):
    """A thick line with round ends, as polygons."""
    shapes = [disc(x, y, width / 2) for x, y in points]
    for (x1, y1), (x2, y2) in zip(points, points[1:]):
        length = math.hypot(x2 - x1, y2 - y1)
        dx, dy = (y2 - y1) / length * width / 2, (x1 - x2) / length * width / 2
        shapes.append([(x1 + dx, y1 + dy), (x2 + dx, y2 + dy), (x2 - dx, y2 - dy), (x1 - dx, y1 - dy)])
    return shapes


def figure(parts, x, y, size):
    return [(colour, [(x + px * size, y + py * size) for px, py in shape])
            for colour, line, width in parts for shape in stroke(line, width)]


# Riders in the air: (colour, line, thickness), drawn around (0, 0) and about 130 wide.
SKIER = [
    (INK, [(-22, -34), (-62, -10)], 2.5), (INK, [(47, -40), (72, -2)], 2.5),               # poles
    (JACKET, [(14, -34), (-4, -47), (-22, -34)], 9),                                            # back arm
    (INK, [(-42, 47), (52, 21), (63, 9)], 5.5), (INK, [(-4, -4), (27, 2), (13, 29)], 12),  # far ski and leg
    (INK, [(-52, 38), (42, 12), (53, 0)], 5.5), (INK, [(-7, -5), (20, -1), (1, 24)], 13),  # near ski and leg
    (JACKET, [(-6, -7), (14, -33)], 18), (JACKET, [(15, -34), (35, -26), (47, -40)], 9),         # jacket, front arm
    (INK, [(27, -51), (27.1, -51)], 20), (ACCENT, [(31, -53), (36, -51)], 7),                  # helmet, goggles
]
SNOWBOARDER = [
    (JACKET, [(6, -30), (-20, -40), (-40, -60)], 9),                                            # back arm, up in the air
    (INK, [(-58, 30), (-46, 37), (38, 27), (51, 16)], 8),                                    # the board
    (INK, [(-10, 2), (-33, 8), (-26, 31)], 13), (INK, [(-4, 2), (24, 2), (18, 26)], 13),   # legs
    (JACKET, [(-7, -2), (6, -29)], 19), (JACKET, [(8, -30), (26, -8), (4, 22)], 9),              # jacket, hand on the board
    (INK, [(16, -48), (16.1, -48)], 20), (ACCENT, [(20, -50), (25, -48)], 7),                  # helmet, goggles
]


ROWS = list(range(TOP, BASE + 1, 6)) + [BASE]
WHITE_HALF = [(slope(y), y) for y in ROWS] + [(track(y)[0], y) for y in reversed(ROWS)]
ACCENT_HALF = [(512 - slope(y), y) for y in ROWS] + [(track(y)[1], y) for y in reversed(ROWS)]
CRAGS = [(256, TOP), (304, 159), (290, 178), (322, 206), (300, 232), (352, 262), (338, 292), (396, 330), (376, 372), (440, 398), (456, CORNER)]
SCENE = [
    (SUN, disc(256, 226, 190)),
    (INK, [(0, 330), (40, 276), (62, 300), (100, 232), (150, 330), (362, 330), (410, 246), (446, 290), (470, 268), (512, 326), (512, 512), (0, 512)]),
    (INK, [(track(y)[0] - 2, y) for y in ROWS] + [(track(y)[1] + 2, y) for y in reversed(ROWS)]),
    (WHITE, WHITE_HALF),
    (ACCENT, ACCENT_HALF),
    (INK, CRAGS),
    (INK, [(0, 420), (48, 396), (92, 408), (512, 408), (512, 512), (0, 512)]),
    (STRIPE, [(0, 436), (512, 436), (512, 452), (0, 452)]), (SUN, [(0, 460), (512, 460), (512, 470), (0, 470)]), (ACCENT, [(0, 478), (512, 478), (512, 484), (0, 484)]),
    *figure(SKIER, 398, 112, 1.2),
]


def png(size):
    """The app icon as PNG bytes, with smooth edges (no image library needed)."""
    raw = bytearray()
    unit, parts = 512 / size, 4
    for row in range(size):
        line = [SKY] * size
        for colour, points in SCENE:
            if max(p[1] for p in points) <= row * unit or min(p[1] for p in points) >= (row + 1) * unit:
                continue
            cover = {}  # how much of each pixel this shape fills
            for part in range(parts):
                y = (row + (part + 0.5) / parts) * unit
                cuts = sorted(x1 + (y - y1) * (x2 - x1) / (y2 - y1)
                              for (x1, y1), (x2, y2) in zip(points, points[1:] + points[:1]) if (y1 <= y) != (y2 <= y))
                for start, end in zip(cuts[::2], cuts[1::2]):
                    start, end = max(start / unit, 0), min(end / unit, size)
                    for x in range(int(start), min(int(end) + 1, size)):
                        cover[x] = cover.get(x, 0) + max(0.0, min(end, x + 1) - max(start, x)) / parts
            for x, amount in cover.items():
                line[x] = [old + (new - old) * amount for old, new in zip(line[x], colour)]
        raw.append(0)  # PNG filter type for this row: none
        for pixel in line:
            raw += bytes(min(255, max(0, round(c))) for c in pixel)

    def chunk(tag, data):
        body = tag + data
        return struct.pack(">I", len(data)) + body + struct.pack(">I", zlib.crc32(body) & 0xFFFFFFFF)

    header = struct.pack(">IIBBBBB", size, size, 8, 2, 0, 0, 0)
    return b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", header) + chunk(b"IDAT", zlib.compress(bytes(raw))) + chunk(b"IEND", b"")


def path(points):
    return "M" + "L".join(f"{x:.1f} {y:.1f}" for x, y in points) + "Z"


LEFT, RIGHT = path(WHITE_HALF), path(ACCENT_HALF)
SHAPES = "".join(f'<path d="{path(points)}" fill="#{bytes(colour).hex()}"/>' for colour, points in SCENE)

for size in (180, 192, 512):
    (static / f"icon-{size}.png").write_bytes(png(size))
(static / "icon.svg").write_text(
    '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 512 512"><clipPath id="tile"><rect width="512" height="512" rx="112"/></clipPath><g clip-path="url(#tile)">'
    f'<rect width="512" height="512" fill="#{bytes(SKY).hex()}"/>{SHAPES}</g></svg>\n', encoding="utf-8")


def jagged(low, high, seed, step):
    """A sharp mountain range, 1200 wide. The same seed always gives the same mountains."""
    dice = random.Random(seed)
    points, x, up = [(-20, low)], -20, True
    while x < 1220:
        x0, y0 = points[-1]
        x += dice.uniform(step * 0.45, step)
        y = dice.uniform(high, high + (low - high) * 0.4) if up else dice.uniform(low - (low - high) * 0.35, low)
        for k, bump in ((0.35, 0.1), (0.62, -0.12)):   # rocks on the way, so the slope is not a straight line
            points.append((x0 + (x - x0) * k, y0 + (y - y0) * (k + bump * dice.uniform(0.6, 1.4))))
        points.append((x, y))
        up = not up
    return points + [(1220, 262), (-20, 262)]


def scenery():
    """The picture under the page header: the same flat colours, sun and peaks as the icon, with a big jump."""
    name = lambda colour: f"#{bytes(colour).hex()}"
    shape = lambda points, colour: f'<path d="{path(points)}" fill="{name(colour)}"/>'
    rider = lambda parts, kind: f'<g class="{kind}">' + "".join(shape(p, c) for c, p in figure(parts, 662, 82, 1.0)) + "</g>"
    # retro stripes: the way up to the jump
    stripes = "".join(f'<path d="M-20 {196 + d}H330C450 {196 + d} 500 {172 + d} 566 {104 + d * 0.8:.0f}" fill="none" stroke="{name(c)}" stroke-width="13"/>'
                      for d, c in ((0, STRIPE), (14, ACCENT), (28, INK)))
    far = jagged(206, 84, 21, 96)
    peaks = [(-20, 226), (60, 158), (120, 206), (196, 142), (290, 222), (380, 232), (560, 226), (640, 176), (700, 212), (790, 138), (880, 214), (960, 166),
             (1040, 218), (1120, 150), (1220, 220), (1220, 262), (-20, 262)]
    snow = [[(60, 158), (88, 180), (72, 179), (62, 190), (52, 176), (38, 177)], [(196, 142), (229, 170), (211, 168), (198, 184), (185, 166), (168, 167)],
            [(640, 176), (664, 190), (650, 191), (641, 200), (630, 188), (616, 191)], [(790, 138), (824, 167), (805, 165), (792, 183), (778, 163), (760, 164)],
            [(960, 166), (990, 185), (972, 185), (962, 197), (950, 183), (934, 184)], [(1120, 150), (1155, 175), (1136, 174), (1122, 190), (1108, 172), (1090, 174)]]
    return (shape(disc(620, 118, 104), SUN) + shape(far, FAR) + stripes + shape(peaks, SNOW) + "".join(shape(points, FACET) for points in snow)
            + rider(SKIER, "on-ski") + rider(SNOWBOARDER, "on-snowboard"))


manifest = {
    "name": "Ski Planner",
    "short_name": "Ski Planner",
    "start_url": "/",
    "display": "standalone",
    "lang": "en",
    "dir": "ltr",
    "background_color": "#f1f7fc",
    "theme_color": "#0d2340",
    "icons": [
        {"src": "/static/icon-192.png", "sizes": "192x192", "type": "image/png"},
        {"src": "/static/icon-512.png", "sizes": "512x512", "type": "image/png"},
    ],
}
(static / "manifest.webmanifest").write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")

PAGE = r'''<!doctype html>
<html lang="en" dir="ltr">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">
  <meta name="theme-color" content="#0d2340">
  <meta name="apple-mobile-web-app-capable" content="yes">
  <meta name="mobile-web-app-capable" content="yes">
  <meta name="apple-mobile-web-app-title" content="Ski">
  <link rel="manifest" href="/manifest.webmanifest">
  <link rel="icon" type="image/svg+xml" href="/static/icon.svg">
  <link rel="apple-touch-icon" href="/static/icon-180.png">
  <title>Ski Planner</title>
  <style>
    :root {
      color-scheme: light;
      --ink: #0d2340; --navy: #0d2340; --page: #f1f7fc; --muted: #4c5b70; --card: #ffffff; --line: #dfe4e8; --control: #7d8794;
      --accent: #1f66f5; --on-accent: #ffffff; --sky: #9bdcff; --sun: #ffd23f; --stripe: #ff7350; --facet: #cfe4f5;
      --teal: #1f66f5; --teal-soft: #e6effe; --amber: #f2b705; --amber-soft: #fff5d6; --red: #a4262c; --red-soft: #fdecec;
    }
    * { box-sizing: border-box; }
    [hidden] { display: none !important; }
    body { margin: 0; background: var(--page); color: var(--ink); font: 1.0625rem/1.5 system-ui, -apple-system, "Segoe UI", Arial, sans-serif;
           padding-bottom: calc(32px + env(safe-area-inset-bottom)); }
    .sr { position: absolute; width: 1px; height: 1px; overflow: hidden; clip-path: inset(50%); white-space: nowrap; }
    h1, h2, h3, p, ol, ul, dl, dd, fieldset { margin: 0; padding: 0; border: 0; }
    ol, ul { list-style: none; }
    button, input, select { font: inherit; color: inherit; }
    button { cursor: pointer; }
    button:disabled { cursor: default; opacity: 0.55; }
    /* two rings, so the focus is visible on white cards and on the dark page */
    :focus-visible { outline: 3px solid #1a73e8; outline-offset: 2px; box-shadow: 0 0 0 2px #fff; }
    h1:focus, h2:focus { outline: none; box-shadow: none; }

    html { scroll-padding-top: calc(72px + env(safe-area-inset-top)); }
    header { position: sticky; top: 0; z-index: 10; background: var(--ink); color: #fff; padding: env(safe-area-inset-top) 16px 0; }
    .topbar { max-width: 1040px; margin: 0 auto; min-height: 56px; display: flex; align-items: center; justify-content: space-between; gap: 12px; }
    .brand { letter-spacing: -0.03em; word-spacing: 0.1em; font-weight: 900; text-transform: uppercase; display: flex; align-items: center; gap: 10px; }
    .logo { width: 36px; height: 30px; flex: none; }
    .tile { display: block; margin-bottom: 16px; border-radius: 20px; }
    .icon { width: 22px; height: 22px; flex: none; fill: none; stroke: currentColor; stroke-width: 2; stroke-linecap: round; stroke-linejoin: round; }
    #who { background: rgba(255, 255, 255, 0.14); border: 1px solid rgba(255, 255, 255, 0.5); color: #fff; border-radius: 999px;
           min-height: 44px; padding: 4px 6px 4px 14px; display: flex; align-items: center; gap: 8px; }
    #who { min-width: 0; }
    #who bdi { overflow: hidden; text-overflow: ellipsis; white-space: nowrap; font-weight: 650; }
    .brand { flex: none; }
    header :focus-visible { outline-color: #fff; }
    .ridge { display: block; width: 100%; height: clamp(196px, 19vw, 300px); background: var(--sky); }
    /* the rider in the picture follows the profile: skis or a snowboard */
    .on-snowboard, .snowboard .on-ski { display: none; }
    .snowboard .on-snowboard { display: inline; }

    main { max-width: 600px; margin: 0 auto; padding: 8px 16px 0; }
    main.wide { max-width: 1040px; }
    h1 { font-size: 2.5rem; line-height: 1; font-weight: 900; text-transform: uppercase; letter-spacing: -0.04em; word-spacing: 0.12em; color: var(--ink); }
    h1::after { content: ""; display: block; width: 84px; height: 14px; margin-top: 12px;
                background: linear-gradient(var(--stripe) 0 6px, transparent 6px 8px, var(--sun) 8px 11px, transparent 11px 12px, var(--accent) 12px); }
    #result > h2 { font-size: 1.7rem; font-weight: 900; text-transform: uppercase; }
    .card h2, .card h3 { font-weight: 850; text-transform: uppercase; }
    h2 { font-size: 1.2rem; line-height: 1.3; }
    .lead { color: var(--muted); margin-top: 8px; }
    .muted { color: var(--muted); font-size: 0.95rem; }
    .stack > * + * { margin-top: 16px; }
    .stack > [hidden]:first-child + * { margin-top: 0; }
    .card { background: var(--card); border: 2px solid var(--facet); border-radius: 6px; padding: 18px; box-shadow: 0 2px 10px rgba(11, 61, 107, 0.05); }

    .primary, .secondary, .text { min-height: 52px; border-radius: 4px; padding: 10px 20px; font-weight: 750; }
    .primary { background: var(--accent); color: var(--on-accent); border: 2px solid var(--accent); width: 100%; font-weight: 900; text-transform: uppercase; font-size: 1.15rem; }
    .primary:hover { box-shadow: 0 0 0 3px var(--facet); }
    .secondary { background: #fff; color: var(--navy); border: 2px solid var(--navy); }
    .text { background: none; border: 0; color: var(--navy); padding: 10px 4px; text-decoration: underline; text-underline-offset: 4px; }
    .danger { color: var(--red); }
    .full { width: 100%; }

    /* people and trips to choose from */
    .choices { display: grid; gap: 10px; }
    .choice { width: 100%; text-align: start; background: var(--card); border: 2px solid var(--facet); border-radius: 6px; padding: 14px 16px;
              display: flex; align-items: center; gap: 14px; min-height: 72px; }
    .choice:hover { border-color: var(--accent); }
    .choice .grow { flex: 1; min-width: 0; }
    .choice strong { display: block; font-size: 1.1rem; overflow-wrap: anywhere; }
    .choice .go { font-size: 1.4rem; color: var(--navy); }
    .trip-picture { flex: none; width: 52px; height: 52px; border-radius: 14px; }
    .avatar { flex: none; width: 44px; height: 44px; border-radius: 50%; display: grid; place-items: center; background: var(--facet); color: var(--navy); font-weight: 700; }
    #who .avatar { width: 32px; height: 32px; font-size: 0.95rem; background: #fff; }

    /* forms */
    .field { display: block; }
    .field > span, legend { display: block; font-weight: 650; margin-bottom: 6px; padding: 0; }
    fieldset.card > legend { float: inline-start; width: 100%; margin-bottom: 12px; }
    fieldset.card > legend + * { clear: both; }
    .field small { display: block; color: var(--muted); font-size: 0.92rem; margin-top: 4px; }
    .input { width: 100%; min-height: 50px; padding: 10px 14px; border: 1px solid var(--control); border-radius: 12px; background: #fff; text-align: start; }
    .pair { display: grid; grid-template-columns: 1fr 1fr; gap: 12px; }
    .pair > * { min-width: 0; }
    .options { display: grid; gap: 8px; }
    .options.two { grid-template-columns: 1fr 1fr; }
    .options.two .option { padding: 10px; gap: 8px; }
    .option { position: relative; display: flex; align-items: center; gap: 12px; min-height: 52px; padding: 10px 14px; border: 1px solid var(--control);
              border-radius: 12px; background: #fff; cursor: pointer; }
    .option input { width: 22px; height: 22px; margin: 0; accent-color: var(--teal); flex: none; }
    .option:has(input:checked) { border-color: var(--teal); box-shadow: inset 0 0 0 1px var(--teal); background: var(--teal-soft); }
    .option:has(input:focus-visible) { outline: 3px solid #1a73e8; outline-offset: 2px; }
    .option input:focus-visible { outline: none; }
    .option .grow { flex: 1; min-width: 0; overflow-wrap: anywhere; }
    .badge { background: var(--teal-soft); color: var(--ink); border-radius: 999px; padding: 2px 10px; font-size: 0.9rem; font-weight: 650; }
    .details > div + div { border-top: 1px solid var(--line); margin-top: 14px; padding-top: 14px; }
    .details dt { color: var(--muted); font-size: 0.92rem; }
    .details dd { font-weight: 650; overflow-wrap: anywhere; }
    .details dd.muted { font-weight: 400; }
    .pistes { display: flex; gap: 4px; }
    .pistes i { width: 14px; height: 14px; border-radius: 50%; }
    .stepper { display: flex; align-items: center; gap: 8px; }
    .stepper button { width: 50px; height: 50px; flex: none; border: 1px solid var(--control); border-radius: 12px; background: #fff; font-size: 1.5rem; line-height: 1; }
    .stepper input { text-align: center; font-weight: 700; }
    dialog { border: 0; border-radius: 20px; padding: 20px; width: min(520px, calc(100vw - 24px)); max-height: calc(100dvh - 24px); color: var(--ink); }
    dialog::backdrop { background: rgba(8, 26, 46, 0.6); }

    /* messages */
    .notice { border-radius: 14px; padding: 12px 14px; background: var(--teal-soft); border: 1px solid var(--facet); }
    .changes { margin: 0; display: grid; gap: 10px; }
    .changes dt { color: var(--muted); font-size: 0.95rem; }
    .changes dd { margin: 0; }
    .ask-buttons { display: flex; flex-wrap: wrap; align-items: center; gap: 8px 16px; }
    #ask-answer:focus { outline: none; }
    textarea.input { font-family: inherit; }
    .weather ul { list-style: none; margin: 0 0 8px; padding: 0; display: flex; flex-wrap: wrap; gap: 4px 18px; font-weight: 600; }
    .weather p { margin: 8px 0 0; }
    .weather.careful { border-left: 6px solid #ff7350; }
    .notice.error { background: var(--red-soft); border-color: #dc9a9d; color: #7d1a1f; }
    #messages > * { margin-bottom: 14px; }
    .busy { display: flex; align-items: center; gap: 12px; }
    .busy::before { content: ""; width: 22px; height: 22px; flex: none; border-radius: 50%; border: 3px solid var(--facet); border-top-color: var(--teal); animation: spin 0.9s linear infinite; }
    @keyframes spin { to { transform: rotate(1turn); } }

    /* trip details */
    .title-row { display: flex; align-items: flex-start; justify-content: space-between; gap: 12px; }
    .title-row h1 { overflow-wrap: anywhere; }
    .facts { display: grid; grid-template-columns: 1fr 1fr; gap: 14px 18px; }
    .facts dt, .details dt { display: flex; align-items: center; gap: 7px; }
    .facts dt .icon, .details dt .icon { width: 19px; height: 19px; color: var(--ink); }
    .facts dt { color: var(--muted); font-size: 0.92rem; }
    .facts dd { font-weight: 650; overflow-wrap: anywhere; }
    .facts dd.muted { font-weight: 400; margin-top: 2px; }
    .facts .all { grid-column: 1 / -1; }
    .score { display: flex; align-items: center; gap: 16px; }
    .score b { font-size: 3.6rem; line-height: 1; color: var(--ink); font-weight: 900; letter-spacing: -0.03em; }
    .bar { height: 10px; border-radius: 5px; background: var(--line); overflow: hidden; margin-top: 12px; }
    .bar i { display: block; height: 100%; background: var(--stripe); }
    .days { display: flex; gap: 8px; overflow-x: auto; padding: 4px; margin: 16px -4px 0; }
    .days button { flex: 1 0 auto; min-width: 92px; min-height: 60px; border-radius: 6px; border: 1px solid var(--control); background: #fff; padding: 6px 14px; line-height: 1.3; }
    .days button span { display: block; font-size: 0.92rem; color: var(--muted); }
    .days button[aria-pressed=true] { background: var(--ink); border-color: var(--ink); color: #fff; box-shadow: inset 0 -5px 0 var(--stripe); }
    .days button[aria-pressed=true] span { color: #e8eef5; }
    .numbers { display: grid; grid-template-columns: repeat(3, 1fr); text-align: center; }
    .numbers div + div { border-inline-start: 1px solid var(--line); }
    .numbers .icon { color: var(--ink); width: 24px; height: 24px; }
    .numbers div { padding: 0 6px; }
    .numbers b { display: block; font-size: 1.6rem; font-weight: 900; }
    .numbers span { color: var(--muted); font-size: 0.92rem; }
    .day-grid { display: grid; gap: 16px; }
    .day-grid > * { min-width: 0; }

    .steps > li { position: relative; }
    .step { width: 100%; text-align: start; background: none; border: 1px solid transparent; border-radius: 14px; padding: 12px; display: grid; grid-template-columns: 34px 1fr; gap: 12px; }
    .step:hover { background: #f4f8fb; }
    .step[aria-pressed=true] { background: var(--teal-soft); border-color: var(--ink); }
    .step .num { width: 34px; height: 34px; border-radius: 50%; background: var(--facet); color: var(--navy); display: grid; place-items: center; font-weight: 700; }
    .step[aria-pressed=true] .num { background: var(--ink); color: #fff; }
    .step .time { font-weight: 700; }
    .step .move { display: block; margin-top: 4px; overflow-wrap: anywhere; }
    .step .move .icon { width: 19px; height: 19px; vertical-align: -4px; margin-inline-end: 7px; color: var(--navy); }
    .step .move.ski .icon { color: #e2441a; }
    .lunch.home { background: var(--teal-soft); border-color: #a9c4f5; }
    .lunch .icon { vertical-align: -5px; margin-inline-end: 8px; }
    .steps > li:not(.lunch):not(.part):not(:last-child)::before { content: ""; position: absolute; inset-inline-start: 28px; top: 46px; bottom: -12px; width: 2px; background: #d2d2cc; }
    .step .move em { font-style: normal; color: var(--muted); }
    .lunch { background: var(--amber-soft); border: 1px solid #e3c25c; border-radius: 14px; padding: 12px; margin: 6px 0; }

    .map { display: block; width: 100%; height: auto; border-radius: 14px; }
    .mapnav { display: grid; grid-template-columns: auto 1fr auto; align-items: center; gap: 8px; margin-top: 12px; text-align: center; font-weight: 650; }
    .mapnav button { min-height: 48px; padding: 6px 16px; border-radius: 12px; border: 1px solid var(--control); background: #fff; }
    .views { display: grid; grid-template-columns: 1fr 1fr; gap: 8px; margin-bottom: 12px; }
    .views button { min-height: 48px; border-radius: 6px; border: 1px solid var(--control); background: #fff; font-weight: 650; }
    .views button[aria-pressed=true] { background: var(--ink); border-color: var(--ink); color: #fff; box-shadow: inset 0 -5px 0 var(--stripe); }
    #plans-none { margin: 0; }
    .plan-list { list-style: none; margin: 0; padding: 0; display: grid; gap: 10px; }
    .plan-list li { display: grid; grid-template-columns: 26px 1fr; gap: 4px 10px; align-items: start; padding: 12px; border: 1px solid var(--facet); border-radius: 10px; overflow-wrap: anywhere; }
    .plan-list .actions { grid-column: 2; }
    .plan-list .icon { width: 24px; height: 24px; }
    .plan-list .muted { display: block; }
    .chips { display: grid; grid-template-columns: repeat(auto-fill, minmax(140px, 1fr)); gap: 8px; }
    .steps .part { position: relative; background: var(--card); padding: 14px 4px 8px; font-weight: 800; }
    .steps .part .muted { display: block; font-weight: 400; }
    blockquote { margin: 0; padding: 10px 14px; border-inline-start: 4px solid var(--sun, #ffd23f); background: var(--amber-soft); }
    .legs { list-style: none; margin: 14px 0 0; padding: 0; display: grid; gap: 10px; }
    .legs li { display: grid; grid-template-columns: 28px 1fr; gap: 12px; align-items: start; font-weight: 650; overflow-wrap: anywhere; }
    .legs b { width: 28px; height: 28px; border-radius: 50%; background: var(--ink); color: #fff; display: grid; place-items: center; font-size: 0.95rem; }
    .legs .muted { display: block; font-weight: 400; }
    .legend-box { margin-top: 14px; border-top: 1px solid var(--line); }
    .legend-box summary { min-height: 48px; display: flex; align-items: center; font-weight: 650; cursor: pointer; }
    .legend-box summary::before { content: "+"; width: 24px; font-size: 1.4rem; line-height: 1; }
    .legend-box[open] summary::before { content: "−"; }
    .legend { display: grid; grid-template-columns: 1fr 1fr; gap: 8px 14px; margin-top: 4px; font-size: 0.95rem; }
    .map-note { margin-top: 12px; }
    .legend li { display: flex; align-items: center; gap: 10px; }
    .legend i { flex: none; width: 28px; text-align: center; font-style: normal; }

    @media (min-width: 860px) {
      .day-grid { grid-template-columns: 1fr 1fr; align-items: start; }
      .day-grid .mapcard { position: sticky; top: 72px; }
      .facts { grid-template-columns: repeat(3, 1fr); }
      .wide .plan-button { width: auto; min-width: 280px; }
    }
    @media (max-width: 340px) { .pair, .options.two, .facts, .legend { grid-template-columns: 1fr; } }
    @media (prefers-reduced-motion: reduce) { .busy::before { animation-duration: 4s; } }
  </style>
</head>
<body>
  <svg width="0" height="0" style="position:absolute" aria-hidden="true">
    <symbol id="logo" viewBox="40 72 432 350"><path d="LOGO_LEFT" fill="#fff"/><path d="LOGO_RIGHT" fill="#5aa2ff"/></symbol>
    <symbol id="i-calendar" viewBox="0 0 24 24"><rect x="3.5" y="5" width="17" height="15.5" rx="3"/><path d="M3.5 10h17M8 2.8v4M16 2.8v4"/></symbol>
    <symbol id="i-clock" viewBox="0 0 24 24"><circle cx="12" cy="12" r="8.7"/><path d="M12 7v5.2l3.4 2"/></symbol>
    <symbol id="i-lunch" viewBox="0 0 24 24"><path d="M4 9h13v5.5a5 5 0 0 1-5 5H9a5 5 0 0 1-5-5zM17 10.5h1.2a2.6 2.6 0 0 1 0 5.2H17M8 2.8c-1 1.2 1 2 0 3.4M12.5 2.8c-1 1.2 1 2 0 3.4"/></symbol>
    <symbol id="i-pin" viewBox="0 0 24 24"><path d="M12 21.2c-4.4-4.6-7-7.7-7-11.2a7 7 0 0 1 14 0c0 3.500-2.600 6.600-7 11.200z"/><circle cx="12" cy="10" r="2.500"/></symbol>
    <symbol id="i-flag" viewBox="0 0 24 24"><path d="M5.500 21V3.500M5.500 4.500h12l-2.700 4 2.700 4h-12"/></symbol>
    <symbol id="i-people" viewBox="0 0 24 24"><circle cx="9" cy="8" r="3.600"/><path d="M2.500 20c0-3.800 2.800-6.200 6.500-6.200s6.500 2.400 6.500 6.200M16 4.800a3.400 3.400 0 0 1 0 6.500M18 14.300c2.200.8 3.500 2.800 3.500 5.700"/></symbol>
    <symbol id="i-lift" viewBox="0 0 24 24"><path d="M2.500 6.500l19-4M12 4.500V10M5 10h14v7a3 3 0 0 1-3 3H8a3 3 0 0 1-3-3zM5 14.500h14M12 10v4.500"/></symbol>
    <symbol id="i-ski" viewBox="0 0 24 24"><path d="M12 3.500c5 2.600-4.500 5.200-1 8.700s6 4 1.500 8.300M3 20.500L12 3.500l9 17z"/></symbol>
    <symbol id="i-person" viewBox="0 0 24 24"><circle cx="12" cy="8" r="4"/><path d="M4.500 20.500c0-4 3.200-6.500 7.500-6.500s7.500 2.500 7.500 6.500"/></symbol>
    <symbol id="i-level" viewBox="0 0 24 24"><path d="M4 20v-5M10 20v-9M16 20V7"/></symbol>
    <symbol id="i-note" viewBox="0 0 24 24"><path d="M6 3.500h8.500L19 8v12.500H6zM14 3.500V8.500h5M9 12.500h7M9 16.500h5"/></symbol>
  </svg>
  <header>
    <div class="topbar">
      <span class="brand"><svg class="logo" aria-hidden="true"><use href="#logo"/></svg>Ski Planner</span>
      <button id="who" type="button" hidden></button>
    </div>
  </header>
  <svg class="ridge" viewBox="0 0 1200 240" preserveAspectRatio="xMidYMax slice" aria-hidden="true">SCENERY</svg>

  <main id="main">
    <div id="messages" role="status" aria-live="polite"></div>

    <section id="screen-who" class="stack" hidden>
      <div>
        <img class="tile" src="/static/icon.svg" alt="" width="88" height="88">
        <h1 tabindex="-1">Who is skiing today?</h1>
        <p class="lead">Choose your profile. This device will remember it.</p>
      </div>
      <ul id="profile-list" class="choices"></ul>
      <button id="new-profile" class="secondary full" type="button">New profile</button>
    </section>

    <section id="screen-me" class="stack" hidden>
      <button class="text" id="me-back" type="button">Back to trips</button>
      <h1 tabindex="-1">My profile</h1>
      <dl id="me-details" class="card details"></dl>
      <button id="me-edit" class="primary" type="button">Edit profile</button>
      <button id="switch-profile" class="secondary full" type="button">Switch profile</button>
    </section>

    <section id="screen-profile" class="stack" hidden>
      <button class="text" id="profile-back" type="button">Back</button>
      <div>
        <img id="welcome-logo" class="tile" src="/static/icon.svg" alt="" width="88" height="88">
        <h1 id="profile-title" tabindex="-1"></h1>
        <p id="profile-lead" class="lead"></p>
      </div>
      <form id="profile-form" class="card stack">
        <div class="profile-fields stack"></div>
        <button class="primary" type="submit">Save profile</button>
      </form>
      <button id="profile-delete" class="text danger" type="button">Delete profile</button>
    </section>

    <section id="screen-trips" class="stack" hidden>
      <div>
        <h1 id="hello" tabindex="-1"></h1>
        <p id="trips-lead" class="lead"></p>
      </div>
      <ul id="trip-list" class="choices"></ul>
      <button id="new-trip" class="primary" type="button">New trip</button>
    </section>

    <section id="screen-trip-form" class="stack" hidden>
      <button class="text" id="form-back" type="button">Back</button>
      <h1 id="form-title" tabindex="-1"></h1>
      <form id="form" class="stack">
        <div class="card stack">
          <h2>Where and when</h2>
          <label class="field"><span>Trip name</span>
            <input id="trip_name" class="input" type="text" maxlength="60" required placeholder="For example: Friends in Avoriaz" autocomplete="off">
          </label>
          <label class="field"><span>Resort</span><select id="area" class="input"></select></label>
          <label class="field"><span>First day</span><input id="date" class="input" type="date" required></label>
          <div class="field">
            <span id="days-label">Number of ski days</span>
            <div class="stepper">
              <button id="days-less" type="button" aria-label="One day less">−</button>
              <input id="days" class="input" type="number" inputmode="numeric" min="1" max="14" value="3" required aria-labelledby="days-label">
              <button id="days-more" type="button" aria-label="One day more">+</button>
            </div>
          </div>
        </div>
        <fieldset class="card">
          <legend><h2>Who is coming</h2></legend>
          <div id="people" class="options"></div>
          <button id="add-friend" class="text" type="button">Add a person</button>
        </fieldset>
        <div class="card stack">
          <h2>Your ski day</h2>
          <label class="field"><span>Start point</span><select id="start" class="input"></select><small>The lift station closest to where you stay</small></label>
          <label class="field"><span>End point</span><select id="end" class="input"></select></label>
          <div class="pair">
            <label class="field"><span>Start time</span><input id="start_time" class="input" type="time" value="09:00" required></label>
            <label class="field"><span>End time</span><input id="end_time" class="input" type="time" value="16:00" required></label>
          </div>
          <div class="pair">
            <label class="field"><span>Lunch break</span>
              <select id="lunch_minutes" class="input">
                <option value="0">No break</option>
                <option value="45">45 minutes</option>
                <option value="60" selected>1 hour</option>
                <option value="90">1.5 hours</option>
              </select>
            </label>
            <label class="field" id="lunch-time-field"><span>Around what time</span><input id="lunch_time" class="input" type="time" value="12:30" required></label>
          </div>
        </div>
        <div class="card stack">
          <h2>Anything planned already?</h2>
          <label class="field"><span>Notes for the whole trip</span>
            <textarea id="trip_notes" class="input" rows="3" maxlength="500" placeholder="For example: table at Chez Flo on Sunday at 13:00, party on the last evening"></textarea>
            <small>Before planning, AI (Claude) looks for lessons, tables and parties in these notes and in the personal ones, and asks about missing details. Names from the profiles are not sent.</small>
          </label>
        </div>
        <button class="primary" type="submit">Save trip</button>
      </form>
      <button id="trip-delete" class="text danger" type="button">Delete trip</button>
    </section>

    <section id="screen-trip" class="stack" hidden>
      <button class="text" id="trip-back" type="button">Back to trips</button>
      <div class="title-row">
        <div>
          <h1 id="trip-title" tabindex="-1"></h1>
          <p id="trip-lead" class="lead"></p>
        </div>
        <button id="trip-edit" class="secondary" type="button">Edit</button>
      </div>
      <dl id="facts" class="card facts"></dl>
      <section id="split" class="card stack" aria-labelledby="split-title" hidden>
        <h2 id="split-title">Split the group?</h2>
        <p id="split-why"></p>
        <div id="split-options" class="options" role="radiogroup" aria-labelledby="split-title"></div>
        <div id="split-hours" class="stack" hidden>
          <div class="pair">
            <label class="field"><span>Split from</span><input id="split-start" class="input" type="time"></label>
            <label class="field"><span>Meet again at</span><input id="split-end" class="input" type="time"></label>
          </div>
          <p id="split-error" class="notice error" role="alert" hidden></p>
        </div>
        <label class="field" id="meet-field"><span id="meet-label">Where to meet</span><select id="meet" class="input"></select></label>
      </section>
      <section class="card stack" aria-labelledby="plans-title">
        <h2 id="plans-title">Fixed plans</h2>
        <p id="plans-none" class="muted">Lessons, booked tables and parties. The ski plan is built around them.</p>
        <ul id="plan-list" class="plan-list"></ul>
        <button id="plan-add" class="text" type="button">Add a fixed plan</button>
      </section>
      <section class="card stack" aria-labelledby="ask-title">
        <h2 id="ask-title">Ask for a change</h2>
        <form id="ask-form" class="stack">
          <label class="field"><span>What would you like to change?</span>
            <textarea id="ask-text" class="input" rows="2" maxlength="500" placeholder="For example: start an hour later, and split after lunch"></textarea></label>
          <button id="ask-send" class="secondary" type="submit">Suggest changes</button>
        </form>
        <div id="ask-answer" class="stack" tabindex="-1" hidden></div>
      </section>
      <button id="go" class="primary plan-button" type="button">Plan my days</button>
      <div id="result" class="stack"></div>
    </section>
  </main>

  <dialog id="event-dialog" aria-labelledby="event-title">
    <form id="event-form" class="stack" novalidate>
      <h2 id="event-title" tabindex="-1"></h2>
      <div id="event-found" class="stack" hidden>
        <blockquote id="event-quote"></blockquote>
        <p id="event-missing"></p>
      </div>
      <label class="field"><span>What is it?</span>
        <select id="ev-kind" class="input"><option value="lesson">Ski lesson</option><option value="restaurant">Restaurant</option><option value="party">Party</option><option value="other">Something else</option></select>
      </label>
      <label class="field"><span>Name</span><input id="ev-name" class="input" type="text" maxlength="60" autocomplete="off"></label>
      <fieldset><legend>Who is going?</legend><div id="ev-people" class="chips"></div></fieldset>
      <fieldset><legend>On which days?</legend><div id="ev-days" class="chips"></div></fieldset>
      <div class="pair">
        <label class="field"><span>Starts at</span><input id="ev-start" class="input" type="time"></label>
        <label class="field"><span>Ends at</span><input id="ev-end" class="input" type="time"></label>
      </div>
      <label class="field"><span>Closest lift station</span><select id="ev-place" class="input"></select><small>So the plan gets you there on time. Not needed in the evening.</small></label>
      <label class="field" id="ev-late-field"><span>Next morning</span>
        <select id="ev-late" class="input"><option value="">Start as usual</option><option value="10:00">Start at 10:00</option><option value="11:00">Start at 11:00</option><option value="12:00">Start at 12:00</option></select>
      </label>
      <p id="event-error" class="notice error" role="alert" hidden></p>
      <button class="primary" type="submit">Save</button>
      <button id="event-skip" class="text full" type="button"></button>
    </form>
  </dialog>

  <dialog id="friend-dialog" aria-labelledby="friend-title">
    <form id="friend-form" class="stack">
      <h2 id="friend-title" tabindex="-1">Who is joining the trip?</h2>
      <div class="profile-fields stack"></div>
      <p id="friend-error" class="notice error" role="alert" hidden></p>
      <button class="primary" type="submit">Add to trip</button>
      <button id="friend-cancel" class="text full" type="button">Cancel</button>
    </form>
  </dialog>

  <script>
    // The app has three stages: who is skiing -> which trip -> the trip and its plan.
    // Text from the server is always written with textContent (never innerHTML),
    // so data can never inject HTML into the page.
    const $ = (id) => document.getElementById(id);
    const ME_KEY = "ski-me";
    const SCREENS = ["who", "me", "profile", "trips", "trip-form", "trip"];
    const AREA_NAMES = { avoriaz: "Avoriaz, France", bansko: "Bansko, Bulgaria" };
    const LEVELS = [
      { title: "Beginner", runs: "Green runs", colours: ["green"] },
      { title: "Basic", runs: "Green and blue runs", colours: ["green", "blue"] },
      { title: "Intermediate", runs: "Up to red runs", colours: ["green", "blue", "red"] },
      { title: "Advanced", runs: "Up to black runs", colours: ["green", "blue", "red", "black"] },
      { title: "Expert", runs: "All runs, including double black", colours: ["green", "blue", "red", "black"] },
    ];
    const PISTE = { green: "#23853f", blue: "#2563c9", red: "#cc3327", black: "#1b1b1b" };
    const ERRORS = {
      "a member with this name already exists": "There is already a profile with this name. Try adding a last name.",
      "a trip with this name already exists": "There is already a trip with this name. Please choose another one.",
      "the day is too short for this lunch break": "The day is too short for this lunch break.",
      "no API key is set on the server": "AI is not set up on the server yet.",
      "the anthropic package is not installed on the server": "AI is not set up on the server yet.",
      "cannot plan a day in the past": "You cannot plan a day that has already passed.",
    };

    let members = [];
    let trips = [];
    let areas = [];
    let editingProfileId = null;
    let editingTripId = null;
    let planRequest = 0;          // a newer request (or leaving the screen) cancels an older answer
    const startsCache = {};
    const networkCache = {};

    // ---------- small helpers ----------
    function el(tag, className, ...children) {
      const node = document.createElement(tag);
      if (className) node.className = className;
      node.append(...children.filter((c) => c !== null && c !== undefined));
      return node;
    }

    // names can be in Hebrew inside an English line; bdi keeps the order of the line right
    const bdi = (text) => el("bdi", "", text);

    const SVG = "http://www.w3.org/2000/svg";
    function icon(name) {   // a small drawing next to a text that already says the same
      const node = document.createElementNS(SVG, "svg");
      const use = document.createElementNS(SVG, "use");
      use.setAttribute("href", "#i-" + name);
      node.setAttribute("class", "icon");
      node.setAttribute("aria-hidden", "true");
      node.append(use);
      return node;
    }

    function button(className, onClick, ...children) {
      const node = el("button", className, ...children);
      node.type = "button";
      node.addEventListener("click", onClick);
      return node;
    }

    async function api(path, method = "GET", body) {
      let response;
      try {
        response = await fetch(path, body === undefined ? { method } : {
          method, headers: { "Content-Type": "application/json" }, body: JSON.stringify(body),
        });
      } catch (error) {
        throw new Error("Cannot reach the server. Check that it is running and try again.");
      }
      if (response.status === 204) return null;
      const data = await response.json().catch(() => ({}));
      if (response.ok) return data;
      if (response.status === 401) { location.assign("/login"); return new Promise(() => {}); }   // the login has ended
      if (response.status === 503) throw new Error("The map of this resort has not been built on the server yet.");
      const detail = typeof data.detail === "string" ? data.detail : "";
      throw new Error(ERRORS[detail] || `Something went wrong, please try again. ${detail}`.trim());
    }

    function say(text, kind = "") {
      const box = el("p", "notice " + kind, text);
      if (kind === "error") box.setAttribute("role", "alert");
      $("messages").replaceChildren(box);
      if (kind === "error") box.scrollIntoView({ block: "center" });
    }

    // run an action from a button or form: block double taps, show the error if it fails
    async function attempt(control, action) {
      if (control) control.disabled = true;
      try {
        await action();
      } catch (error) {
        say(error.message, "error");
      } finally {
        if (control) control.disabled = false;
      }
    }

    // actions that cannot be undone need a second tap within five seconds
    function confirmTap(node, question, action) {
      const original = node.textContent;
      let timer = null;
      node.addEventListener("click", () => {
        if (timer === null) {
          node.textContent = question;
          timer = setTimeout(() => { timer = null; node.textContent = original; }, 5000);
          return;
        }
        clearTimeout(timer);
        timer = null;
        node.textContent = original;
        attempt(node, action);
      });
    }

    const daysText = (n) => (n === 1 ? "1 day" : `${n} days`);
    const areaName = (area) => AREA_NAMES[area] || area;
    const sportName = (m) => (m.discipline === "snowboard" ? "Snowboard" : "Ski");
    const levelName = (m) => `Level ${m.level}, ${LEVELS[m.level - 1].title}`;

    function today() {
      return new Date(Date.now() - new Date().getTimezoneOffset() * 60000).toISOString().slice(0, 10);
    }
    function addDays(iso, count) {
      const day = new Date(iso + "T00:00:00Z");
      day.setUTCDate(day.getUTCDate() + count);
      return day.toISOString().slice(0, 10);
    }
    const daysBetween = (from, to) => Math.round((Date.parse(to) - Date.parse(from)) / 86400000);
    function dateText(iso, options) {
      return new Date(iso + "T00:00:00Z").toLocaleDateString("en-GB", { timeZone: "UTC", ...options });
    }
    function rangeText(settings) {
      if (!settings.date) return daysText(settings.days || 1);
      const last = addDays(settings.date, (settings.days || 1) - 1);
      const first = dateText(settings.date, { day: "numeric", month: "long", year: "numeric" });
      return last === settings.date ? first : `${dateText(settings.date, { day: "numeric", month: "long" })} to ${dateText(last, { day: "numeric", month: "long", year: "numeric" })}`;
    }
    const minutesOf = (clock) => Number(clock.slice(0, 2)) * 60 + Number(clock.slice(3, 5));

    const me = () => members.find((m) => m.id === Number(localStorage.getItem(ME_KEY))) || null;
    const tripById = (id) => trips.find((t) => t.id === id) || null;
    const loadMembers = async () => { members = await api("/members"); };
    const loadTrips = async () => { trips = await api("/groups"); };
    async function getStarts(area) {
      if (!startsCache[area]) startsCache[area] = await api("/starts?area=" + encodeURIComponent(area));
      return startsCache[area];
    }

    // ---------- moving between screens (the phone's back button works too) ----------
    const go = (hash) => { if (location.hash === hash) route(); else location.hash = hash; };
    // after saving or deleting: take the form out of the history, so "back" never reopens it
    const goInstead = (hash) => { history.replaceState(null, "", hash); route(); };

    function show(screen) {
      planRequest += 1;
      for (const name of SCREENS) $("screen-" + name).hidden = name !== screen;
      $("main").classList.toggle("wide", screen === "trip");
      $("messages").replaceChildren();
      const person = me();
      $("who").hidden = !person;   // the name stays visible, so it is always clear whose profile is in use
      document.body.classList.toggle("snowboard", Boolean(person) && person.discipline === "snowboard");
      if (person) {
        $("who").replaceChildren(el("span", "sr", "My profile:"), bdi(person.name), avatar(person.name));
      }
      const heading = $("screen-" + screen).querySelector("h1");
      document.title = `${heading.textContent} | Ski Planner`;
      window.scrollTo(0, 0);
      heading.focus({ preventScroll: true });   // screen readers announce the new screen
    }

    function route() {
      const [page, id, action] = location.hash.replace(/^#\/?/, "").split("/");
      if (page === "who") return members.length ? showWho() : showProfile(null);
      if (page === "profile" && id === "new") return showProfile(null);
      if (!me()) return members.length ? showWho() : showProfile(null);
      if (page === "profile") return id === "edit" ? showProfile(me()) : showMe();
      if (page === "trip" && id === "new") return showTripForm(null);
      const trip = page === "trip" ? tripById(Number(id)) : null;
      if (trip) return action === "edit" ? showTripForm(trip) : showTrip(trip);
      return showTrips();
    }

    // ---------- stage 1: the person ----------
    const avatar = (name) => {
      const node = el("span", "avatar", [...name.trim()][0] || "?");
      node.setAttribute("aria-hidden", "true");
      return node;
    };

    function choice(lead, title, detail, onClick, badge = null) {
      const arrow = el("span", "go", "›");
      arrow.setAttribute("aria-hidden", "true");
      return el("li", "", button("choice", onClick, lead,
        el("span", "grow", el("strong", "", bdi(title)), el("span", "muted", detail)), badge, arrow));
    }

    function showWho() {
      $("profile-list").replaceChildren(...members.map((m) =>
        choice(avatar(m.name), m.name, `${sportName(m)}, ${levelName(m)}`, () => {
          localStorage.setItem(ME_KEY, String(m.id));
          go("#/trips");
        }, me() === m ? el("span", "badge", "Current") : null)));
      show("who");
    }

    function pistes(level) {
      const dots = el("span", "pistes", ...level.colours.map((c) => {
        const dot = el("i");
        dot.style.background = PISTE[c];
        return dot;
      }));
      dots.setAttribute("aria-hidden", "true");
      return dots;
    }

    // everything the person entered, to read without changing it
    function showMe() {
      const person = me();
      const level = LEVELS[person.level - 1];
      const row = (symbol, title, ...values) => el("div", "", el("dt", "", icon(symbol), title), ...values);
      $("me-details").replaceChildren(
        row("person", "Name", el("dd", "", bdi(person.name))),
        row("ski", "Sport", el("dd", "", sportName(person))),
        row("level", "Level", el("dd", "", `${person.level}, ${level.title}`), el("dd", "muted", level.runs, pistes(level))),
        row("note", "Notes", person.notes ? el("dd", "", bdi(person.notes)) : el("dd", "muted", "No notes")));
      show("me");
    }

    // the same fields serve the personal profile and a friend added to a trip
    function radio(name, value, checked, ...content) {
      const input = document.createElement("input");
      input.type = "radio";
      input.name = name;
      input.value = value;
      input.checked = checked;
      return el("label", "option", input, el("span", "grow", ...content));
    }

    function buildProfileFields(form, member) {
      const text = (name, title, value, max, hint) => {
        const input = el("input", "input");
        input.type = "text";
        input.name = name;
        input.maxLength = max;
        input.value = value;
        input.autocomplete = "off";
        return el("label", "field", el("span", "", title), input, hint ? el("small", "", hint) : null);
      };
      const name = text("name", "Name", member ? member.name : "", 60);
      name.querySelector("input").required = true;
      const sport = el("fieldset", "", el("legend", "", "Ski or snowboard"), el("div", "options two",
        radio("discipline", "ski", !member || member.discipline === "ski", "Ski"),
        radio("discipline", "snowboard", Boolean(member) && member.discipline === "snowboard", "Snowboard")));
      const levels = el("div", "options", ...LEVELS.map((level, i) => {
        const row = radio("level", String(i + 1), (member ? member.level : 3) === i + 1,
          el("strong", "", `${i + 1}. ${level.title}`), el("br"), el("span", "muted", level.runs));
        row.append(pistes(level));
        return row;
      }));
      form.querySelector(".profile-fields").replaceChildren(name, sport,
        el("fieldset", "", el("legend", "", "Level"), levels),
        text("notes", "Notes (optional)", member ? member.notes : "", 300, "For example: sore knees, no black runs. Shown in the trip, but does not change the plan yet."));
    }

    function readProfile(form) {
      const data = new FormData(form);
      const name = data.get("name").trim();
      if (!name) throw new Error("Please enter a name.");
      return { name, level: Number(data.get("level")), discipline: data.get("discipline"), notes: data.get("notes").trim() };
    }

    function showProfile(member) {
      editingProfileId = member ? member.id : null;
      $("profile-title").textContent = member ? "Edit profile" : "Welcome";
      $("profile-lead").textContent = member
        ? "Your level and sport decide which runs suit you."
        : "A few details about you, just once, and then on to the trip.";
      $("profile-back").textContent = member ? "Back to my profile" : "Back";
      $("profile-back").hidden = !member && members.length === 0;
      $("profile-delete").hidden = !member;
      $("welcome-logo").hidden = Boolean(member);
      buildProfileFields($("profile-form"), member);
      show("profile");
    }

    async function saveProfile() {
      const values = readProfile($("profile-form"));
      const saved = editingProfileId === null
        ? await api("/members", "POST", values)
        : await api(`/members/${editingProfileId}`, "PATCH", values);
      const next = editingProfileId === null ? "#/trips" : "#/profile";
      localStorage.setItem(ME_KEY, String(saved.id));
      await loadMembers();
      goInstead(next);
    }

    async function deleteProfile() {
      await api(`/members/${editingProfileId}`, "DELETE");
      localStorage.removeItem(ME_KEY);
      await Promise.all([loadMembers(), loadTrips()]);
      goInstead("#/who");
    }

    // ---------- stage 2: an existing trip or a new one ----------
    function showTrips() {
      const person = me();
      const mine = trips.filter((t) => t.member_ids.includes(person.id))
        .sort((a, b) => (a.settings.date || "").localeCompare(b.settings.date || ""));
      $("hello").replaceChildren("Hi, ", bdi(person.name));
      $("trips-lead").textContent = mine.length
        ? "Continue a trip or start a new one?"
        : "No trips yet. Start your first one.";
      $("trip-list").replaceChildren(...mine.map((t) => {
        const count = t.member_ids.length;
        const detail = [areaName(t.settings.area), rangeText(t.settings), count === 1 ? "1 person" : `${count} people`].filter(Boolean).join(" · ");
        const picture = el("img", "trip-picture");
        picture.src = "/static/icon.svg";
        picture.alt = "";
        return choice(picture, t.name, detail, () => go(`#/trip/${t.id}`));
      }));
      show("trips");
    }

    // ---------- stage 3a: the shared choices of a trip ----------
    async function fillStarts(startId, endId) {
      const area = $("area").value;
      $("start").replaceChildren();
      $("end").replaceChildren();
      const data = await getStarts(area);
      if ($("area").value !== area) return;   // the area changed while we waited
      const known = (id) => data.starts.some((s) => s.id === id);
      const option = (s) => new Option(`${s.name} (${s.elevation_m} m)`, s.id);
      $("start").append(...data.starts.map(option));
      $("start").value = known(startId) ? startId : data.default_id;
      $("end").append(new Option("Back to the start point", ""), ...data.starts.map(option));
      $("end").value = known(endId) ? endId : "";
    }

    function drawPeople(chosen) {
      $("people").replaceChildren(...members.map((m) => {
        const input = document.createElement("input");
        input.type = "checkbox";
        input.value = m.id;
        input.checked = chosen.includes(m.id);
        return el("label", "option", input,
          el("span", "grow", el("strong", "", bdi(m.name)), el("br"), el("span", "muted", `${sportName(m)}, ${levelName(m)}`)));
      }));
    }
    const chosenPeople = () => [...$("people").querySelectorAll("input:checked")].map((i) => Number(i.value));

    async function showTripForm(trip) {
      editingTripId = trip ? trip.id : null;
      const s = trip ? trip.settings : {};
      $("form").reset();
      $("form-title").textContent = trip ? "Edit trip" : "New trip";
      $("form-back").textContent = trip ? "Back to the trip" : "Back to trips";
      $("trip-delete").hidden = !trip;
      $("trip_name").value = trip ? trip.name : "";
      $("trip_notes").value = s.notes || "";
      if (areas.includes(s.area)) $("area").value = s.area;
      $("date").min = trip && s.date && s.date < today() ? s.date : today();
      $("date").value = s.date || today();
      for (const id of ["days", "start_time", "end_time", "lunch_minutes", "lunch_time"]) {
        if (s[id] !== undefined) $(id).value = s[id];
      }
      showLunchTime();
      drawPeople(trip ? trip.member_ids : [me().id]);
      show("trip-form");
      await attempt(null, () => fillStarts(s.start_id, s.end_id));
    }

    const showLunchTime = () => { $("lunch-time-field").hidden = $("lunch_minutes").value === "0"; };

    async function saveTrip() {
      const people = chosenPeople();
      const lunch = Number($("lunch_minutes").value);
      const length = minutesOf($("end_time").value) - minutesOf($("start_time").value);
      if (!$("trip_name").value.trim()) throw new Error("Please name the trip.");
      if (people.length === 0) throw new Error("Choose at least one person.");
      if (length <= 0) throw new Error("The end time must be after the start time.");
      if (length > 600) throw new Error("A ski day can be up to 10 hours.");
      if (length - lunch < 60) throw new Error("Leave at least one hour for skiing, not counting the break.");
      if (!$("start").value) throw new Error("This resort has no start point.");
      const old = editingTripId === null ? {} : tripById(editingTripId).settings;
      const sameArea = old.area === $("area").value;
      const body = {
        name: $("trip_name").value.trim(),
        member_ids: people,
        settings: {
          // choices made on the trip page; stations of another resort mean nothing here
          split: old.split, split_start: old.split_start, split_end: old.split_end, checked_notes: old.checked_notes, meet_id: sameArea ? old.meet_id : null,
          events: (old.events || []).map((e) => (sameArea ? e : { ...e, place_id: null })),
          notes: $("trip_notes").value.trim() || null,
          area: $("area").value, date: $("date").value, days: Number($("days").value),
          start_id: $("start").value, end_id: $("end").value || null,
          start_time: $("start_time").value, end_time: $("end_time").value,
          lunch_minutes: lunch, lunch_time: $("lunch_time").value || "12:30",
        },
      };
      const saved = editingTripId === null
        ? await api("/groups", "POST", body)
        : await api(`/groups/${editingTripId}`, "PUT", body);
      await loadTrips();
      goInstead(people.includes(me().id) ? `#/trip/${saved.id}` : "#/trips");
    }

    async function deleteTrip() {
      await api(`/groups/${editingTripId}`, "DELETE");
      await loadTrips();
      goInstead("#/trips");
    }

    async function addFriend() {
      const saved = await api("/members", "POST", readProfile($("friend-form")));
      const chosen = chosenPeople();
      await loadMembers();
      drawPeople([...chosen, saved.id]);
      $("friend-dialog").close();
    }

    // ---------- stage 3b: the trip details ----------
    let currentTrip = null;

    // the days that are still ahead: a trip that already started is planned from today
    function daysAhead(settings) {
      const date = settings.date || today();
      const passed = Math.max(0, daysBetween(date, today()));
      return { date: passed ? today() : date, days: (settings.days || 1) - passed, passed };
    }

    async function showTrip(trip) {
      currentTrip = trip;
      const s = trip.settings;
      const people = members.filter((m) => trip.member_ids.includes(m.id));
      const ahead = daysAhead(s);
      $("trip-title").textContent = trip.name;
      $("trip-lead").textContent = `${areaName(s.area)} · ${daysText(s.days || 1)}`;
      $("result").replaceChildren();
      $("go").hidden = ahead.days <= 0;
      $("go").textContent = "Plan my days";
      const facts = (starts) => {
        const station = (id) => {
          const found = starts && starts.starts.find((x) => x.id === id);
          return found ? bdi(`${found.name}`) : "Not chosen";
        };
        const fact = (symbol, title, ...value) => el("div", "", el("dt", "", icon(symbol), title), el("dd", "", ...value));
        const names = people.flatMap((m, i) => [i ? ", " : "", bdi(m.name)]);
        const who = fact("people", "People", ...names);
        who.className = "all";
        if (people.length > 1 && (s.split || "together") === "together") {
          const lowest = Math.min(...people.map((m) => m.level));
          who.append(el("dd", "muted", `Planned for the lowest level in the group: ${lowest}, ${LEVELS[lowest - 1].title}`));
        }
        for (const m of people.filter((p) => p.notes)) who.append(el("dd", "muted", bdi(m.name), ": ", bdi(m.notes)));
        if (s.notes) who.append(el("dd", "muted", "Trip notes: ", bdi(s.notes)));
        $("facts").replaceChildren(
          fact("calendar", "Dates", rangeText(s)),
          fact("clock", "Hours", bdi(`${s.start_time || "09:00"}–${s.end_time || "16:00"}`)),
          fact("lunch", "Lunch break", s.lunch_minutes ? `${s.lunch_minutes} minutes, around ${s.lunch_time}` : "No break"),
          fact("pin", "Start point", station(s.start_id)),
          fact("flag", "End point", s.end_id ? station(s.end_id) : "Back to the start"),
          who);
      };
      facts(startsCache[s.area]);
      $("split").hidden = true;
      closeAnswer();
      drawEvents();
      show("trip");
      if (ahead.days <= 0) say("This trip has already ended. You can change the date in Edit.");
      else if (ahead.passed) say(`This trip has already started, so the plan begins today: ${daysText(ahead.days)} left.`);
      if (!startsCache[s.area]) {
        await attempt(null, async () => {
          const starts = await getStarts(s.area);
          if (currentTrip === trip) { facts(starts); drawEvents(); }
        });
      }
      await attempt(null, async () => {
        const advice = await api(`/groups/${trip.id}/advice`);
        if (currentTrip === trip) drawSplit(advice.teams, startsCache[s.area]);
      });
    }

    // changes one part of the trip and keeps the rest
    async function saveSettings(change) {
      const saved = await api(`/groups/${currentTrip.id}`, "PUT", { settings: { ...currentTrip.settings, ...change } });
      await loadTrips();
      currentTrip = tripById(saved.id) || saved;
      planRequest += 1;             // a plan that is on its way no longer fits
      $("result").replaceChildren();
      $("go").textContent = "Plan my days";
    }

    // ----- split by level -----
    const namesOf = (ids) => ids.map((id) => members.find((m) => m.id === id)).filter(Boolean)
      .flatMap((m, i, all) => [i ? (i === all.length - 1 ? " and " : ", ") : "", bdi(m.name)]);

    function drawSplit(teams, starts) {
      $("split").hidden = teams.length < 2;
      if (teams.length < 2) return;
      const s = currentTrip.settings, [first, second] = teams;
      const level = (team) => `level ${team.level}, ${LEVELS[team.level - 1].runs.toLowerCase()}`;
      const alone = teams.some((t) => t.member_ids.length === 1);
      $("split-why").replaceChildren("You ski at different levels. Together, everyone stays on ", LEVELS[first.level - 1].runs.toLowerCase(),
        ". In two teams: ", ...namesOf(first.member_ids), ` (${level(first)}), and `, ...namesOf(second.member_ids), ` (${level(second)}).`,
        alone ? " Someone would ski alone, so agree how to stay in touch." : "");
      const noon = s.lunch_time || "12:30";
      const option = (value, title, detail) => {
        const input = document.createElement("input");
        input.type = "radio"; input.name = "split"; input.value = value;
        input.checked = (s.split || "together") === value;
        input.addEventListener("change", () => attempt(null, async () => {
          await saveSettings({ split: value, ...(value === "hours" && !s.split_start ? usualHours(s) : {}) });
          showTripAgain("split", value);
        }));
        return el("label", "option", input, el("span", "grow", el("strong", "", title), el("br"), el("span", "muted", detail)));
      };
      $("split-options").replaceChildren(
        option("together", "Stay together", "All day, at the lowest level"),
        option("hours", "Split for a few hours", "You choose when to split and when to meet again"),
        option("morning", "Split in the morning", s.lunch_minutes ? "Each team at its level, then lunch and the afternoon together" : `Each team at its level until ${noon}, then together`),
        option("afternoon", "Split in the afternoon", s.lunch_minutes ? "The morning and lunch together, then each team at its level" : `Together until ${noon}, then each team at its level`),
        option("day", "Split all day", s.lunch_minutes ? "Each team at its level, lunch together" : "Each team at its level"));
      const hours = s.split === "hours", split = s.split || "together";
      $("split-hours").hidden = !hours;
      $("split-start").value = s.split_start || "";
      $("split-end").value = s.split_end || "";
      $("split-error").hidden = true;
      $("meet-label").textContent = hours ? "Where to split and meet again" : s.lunch_minutes ? "Where to meet for lunch" : split === "afternoon" ? "Where to split" : "Where to meet";
      $("meet-field").hidden = split === "together" || (split === "day" && !s.lunch_minutes);
      $("meet").replaceChildren(...(starts ? starts.starts : []).map((x) => new Option(`${x.name} (${x.elevation_m} m)`, x.id)));
      $("meet").value = s.meet_id || s.start_id || (starts ? starts.default_id : "");
    }

    function usualHours(s) {     // one hour together first, then two hours in teams
      const start = Math.min(minutesOf(s.start_time || "09:00") + 60, minutesOf(s.end_time || "16:00") - 120);
      const clock = (m) => `${String(Math.floor(m / 60)).padStart(2, "0")}:${String(m % 60).padStart(2, "0")}`;
      const first = Math.max(start, minutesOf(s.start_time || "09:00"));
      return { split_start: clock(first), split_end: clock(first + 120) };
    }

    async function saveSplitHours() {
      const s = currentTrip.settings, start = $("split-start").value, end = $("split-end").value;
      let problem = "";
      if (!start || !end) problem = "Please fill in both times.";
      else if (minutesOf(end) - minutesOf(start) < 60) problem = "Split for at least one hour.";
      else if (start < (s.start_time || "09:00") || end > (s.end_time || "16:00")) {
        problem = `Choose times inside your ski day, ${s.start_time || "09:00"} to ${s.end_time || "16:00"}.`;
      }
      $("split-error").textContent = problem;
      $("split-error").hidden = !problem;
      if (!problem) await saveSettings({ split_start: start, split_end: end });
    }

    async function showTripAgain(name, value) {   // redraw, and keep the keyboard on the same choice
      const y = window.scrollY;
      showTrip(currentTrip);
      const teams = (await api(`/groups/${currentTrip.id}/advice`)).teams;
      drawSplit(teams, startsCache[currentTrip.settings.area]);
      const input = document.querySelector(`[name="${name}"][value="${value}"]`);
      if (input) input.focus({ preventScroll: true });
      window.scrollTo(0, y);
    }

    // ----- fixed plans: lessons, tables, parties -----
    const KIND_ICONS = { lesson: "ski", restaurant: "lunch", party: "people", other: "note", rest: "clock", lunch: "lunch", free: "clock" };
    const KIND_NAMES = { lesson: "Ski lesson", restaurant: "Restaurant", party: "Party", other: "Fixed plan" };
    const tripDays = (s) => Array.from({ length: s.days || 1 }, (_, i) => addDays(s.date || today(), i));
    const shortDay = (iso) => dateText(iso, { weekday: "short", day: "numeric", month: "short" });

    function drawEvents() {
      const s = currentTrip.settings, events = s.events || [], days = tripDays(s), starts = startsCache[s.area];
      $("plans-none").hidden = events.length > 0;
      $("plan-list").replaceChildren(...events.map((event, index) => {
        const inTrip = event.dates.filter((d) => days.includes(d));
        const station = starts && starts.starts.find((x) => x.id === event.place_id);
        const remove = button("text", () => {}, "Remove");
        remove.setAttribute("aria-label", `Remove ${event.title}`);
        confirmTap(remove, "Tap again", async () => {
          await saveSettings({ events: events.filter((_, i) => i !== index) });
          drawEvents();
          $("plan-add").focus();
        });
        const edit = button("text", () => askEvent(event, index), "Edit");
        edit.setAttribute("aria-label", `Edit ${event.title}`);
        return el("li", "", icon(KIND_ICONS[event.kind]),
          el("span", "", el("strong", "", bdi(event.title)),
            el("span", "muted", inTrip.length ? inTrip.map(shortDay).join(", ") : "Not on a day of this trip", ` · ${event.start}–${event.end}`),
            el("span", "muted", ...namesOf(event.member_ids.filter((id) => currentTrip.member_ids.includes(id))),
              station ? " · near " : "", station ? bdi(station.name) : ""),
            event.next_day_start ? el("span", "muted", `Next morning starts at ${event.next_day_start}`) : null),
          el("span", "actions", edit, " ", remove));
      }));
    }

    // Opens the form and waits. Answers "saved", "skipped", or "closed" (Escape).
    let eventDone = null, eventIndex = null, eventOriginal = null;
    function askEvent(event, index = null, found = null) {
      const s = currentTrip.settings, days = tripDays(s);
      eventIndex = index;
      eventOriginal = event;
      const e = event || { kind: "lesson", title: "", member_ids: currentTrip.member_ids, dates: [], start: "", end: "", place_id: null };
      $("event-title").textContent = found ? `Found in ${found.source || "the notes"}${found.count > 1 ? ` (${found.number} of ${found.count})` : ""}` : event ? "Edit fixed plan" : "Add a fixed plan";
      $("event-found").hidden = !found;
      $("event-error").hidden = true;
      $("event-skip").textContent = found ? "Skip, this is not a plan" : "Cancel";
      $("ev-kind").value = e.kind;
      $("ev-name").value = e.title;
      const check = (value, checked, label) => {
        const input = document.createElement("input");
        input.type = "checkbox"; input.value = value; input.checked = checked;
        return el("label", "option", input, el("span", "grow", label));
      };
      $("ev-people").replaceChildren(...members.filter((m) => currentTrip.member_ids.includes(m.id)).map((m) => check(m.id, e.member_ids.includes(m.id), bdi(m.name))));
      $("ev-days").replaceChildren(...days.map((d) => check(d, e.dates.includes(d) || days.length === 1, shortDay(d))));
      $("ev-start").value = e.start || "";
      $("ev-end").value = e.end || "";
      const starts = startsCache[s.area];
      $("ev-place").replaceChildren(new Option("Choose a station", ""), ...(starts ? starts.starts : []).map((x) => new Option(`${x.name} (${x.elevation_m} m)`, x.id)));
      $("ev-place").value = e.place_id || "";
      $("ev-late").value = e.next_day_start || "";
      showLate();
      if (found) {
        $("event-quote").replaceChildren(bdi(e.quote));
        const questions = [!e.member_ids.length && "Who is going?", !e.dates.length && days.length > 1 && "On which days?",
          !e.start && "When does it start?", !e.end && "When does it end?", !e.place_id && duringSki(s, e.start, e.end) && "Which lift station is closest?",
          e.kind === "party" && "Do you want to start later the next morning?"].filter(Boolean);
        $("event-missing").replaceChildren(el("strong", "", questions.length ? "Please answer: " : "Is this right?"), questions.length ? " " + questions.join(" ") : "");
      }
      $("event-dialog").showModal();
      $("event-dialog").scrollTop = 0;
      $("event-title").focus();
      return new Promise((resolve) => { eventDone = resolve; });
    }

    const showLate = () => { $("ev-late-field").hidden = $("ev-kind").value !== "party"; };
    const duringSki = (s, start, end) => !start || (start < (s.end_time || "16:00") && (!end || end > (s.start_time || "09:00") || end <= start));
    function closeEvent(answer) {
      const done = eventDone;
      eventDone = null;
      if ($("event-dialog").open) $("event-dialog").close();
      if (done) done(answer);
    }

    async function saveEvent() {
      const s = currentTrip.settings;
      const checked = (id) => [...$(id).querySelectorAll("input:checked")].map((i) => i.value);
      const event = {
        kind: $("ev-kind").value, title: $("ev-name").value.trim() || KIND_NAMES[$("ev-kind").value],
        member_ids: checked("ev-people").map(Number), dates: checked("ev-days"),
        start: $("ev-start").value, end: $("ev-end").value, place_id: $("ev-place").value || null,
        where: (eventOriginal && eventOriginal.where) || null,
        next_day_start: $("ev-kind").value === "party" ? $("ev-late").value || null : null,
      };
      if (!event.member_ids.length) throw new Error("Choose who is going.");
      if (!event.dates.length) throw new Error("Choose at least one day.");
      if (!event.start || !event.end) throw new Error("Fill in when it starts and ends. An estimate is fine.");
      if (event.end <= event.start && event.start < "17:00") throw new Error("The end time must be after the start time.");
      if (!event.place_id && duringSki(s, event.start, event.end)) throw new Error("Choose the closest lift station, so the plan can get you there.");
      const events = [...(s.events || [])];
      if (eventIndex === null) events.push(event); else events[eventIndex] = event;
      await saveSettings({ events });
      drawEvents();
      closeEvent("saved");
    }

    // ----- ask for a change: AI suggests, code has checked it, and nothing changes before a yes -----
    function closeAnswer() {
      $("ask-answer").replaceChildren();
      $("ask-answer").hidden = true;
    }

    const SETTING_NAMES = { start_time: "Start of the day", end_time: "End of the day", lunch_minutes: "Lunch break", lunch_time: "Time of lunch",
      start_id: "Start point", end_id: "End point", meet_id: "Where to meet", split: "Group", split_start: "Split from", split_end: "Meet again at" };
    const SPLIT_NAMES = { together: "Together all day", hours: "Split for a few hours", morning: "Split in the morning", afternoon: "Split in the afternoon", day: "Split all day" };
    const USUAL = { start_time: "09:00", end_time: "16:00", lunch_minutes: 0, lunch_time: "12:30", split: "together" };
    function settingText(field, value, starts) {
      if (value === undefined || value === null) return field === "end_id" ? "Back to the start" : "Not chosen";
      if (field === "split") return SPLIT_NAMES[value];
      if (field === "lunch_minutes") return value ? `${value} minutes` : "No break";
      if (!field.endsWith("_id")) return value;
      const station = starts.starts.find((x) => x.id === value);
      return station ? bdi(station.name) : "Not chosen";
    }

    async function askForChange() {
      const text = $("ask-text").value.trim(), trip = currentTrip;
      closeAnswer();
      if (!text) throw new Error("Write what you would like to change.");
      const starts = await getStarts(trip.settings.area);
      say("Reading your request...", "busy");
      const answer = await api(`/groups/${trip.id}/ask`, "POST", { text });
      if (currentTrip !== trip || $("screen-trip").hidden) return;
      $("messages").replaceChildren();
      const fields = Object.keys(SETTING_NAMES).filter((field) => field in answer.changes);
      const parts = [];
      if (fields.length) {
        parts.push(el("h3", "", "Is this what you mean?"), el("dl", "changes", ...fields.map((field) => el("div", "", el("dt", "", SETTING_NAMES[field]),
          el("dd", "", settingText(field, trip.settings[field] ?? USUAL[field], starts), " \u2192 ", el("strong", "", settingText(field, answer.changes[field], starts)))))));
      }
      const count = answer.plans.length;
      if (count) parts.push(el("p", "", count === 1 ? "There is also a fixed plan. " : `There are also ${count} fixed plans. `, "We will ask you about the details."));
      if (!fields.length && !count) parts.push(el("p", "", "We found nothing to change. Try other words, or use Edit."));
      if (answer.not_possible.length) {
        parts.push(el("div", "notice", el("strong", "", "Not part of this change:"), el("ul", "", ...answer.not_possible.map((x) => el("li", "", bdi(x))))));
      }
      if (fields.length || count) {
        const yes = button("primary", () => attempt(yes, () => useChanges(trip, answer)), fields.length ? "Use these changes" : "Continue");
        parts.push(el("div", "ask-buttons", yes, button("text", () => { closeAnswer(); $("ask-text").focus(); }, "No, keep it as it is")));
      }
      $("ask-answer").replaceChildren(...parts);
      $("ask-answer").hidden = false;
      $("ask-answer").focus();
    }

    async function useChanges(trip, answer) {
      if (currentTrip.id !== trip.id) return;
      if (Object.keys(answer.changes).length) await saveSettings(answer.changes);
      for (let i = 0; i < answer.plans.length; i += 1) {
        const reply = await askEvent(answer.plans[i], null, { number: i + 1, count: answer.plans.length, source: "your request" });
        if (reply === "closed") break;
      }
      $("ask-text").value = "";
      await showTrip(currentTrip);
      say("Done. Now plan your days again.");
      $("go").focus();
    }

    // AI reads new notes once, and every plan it finds becomes a question
    let unanswered = null;   // closing a question keeps the rest of them for the next time
    const notesOf = (trip) => JSON.stringify([trip.settings.notes, trip.settings.date, trip.settings.days,
      ...members.filter((m) => trip.member_ids.includes(m.id)).map((m) => m.notes)]);
    async function checkNotes(trip, request) {
      const { unread_notes: unread } = await api(`/groups/${trip.id}/advice`);
      if (!unread || request !== planRequest) return null;
      say("Looking for lessons, tables and parties in the notes...", "busy");
      let answer;
      try {
        answer = unanswered && unanswered.tripId === trip.id && unanswered.notes === notesOf(trip) ? unanswered
          : { ...await api(`/groups/${trip.id}/read-notes`, "POST"), asked: 0, tripId: trip.id, notes: notesOf(trip) };
      } catch (error) {
        return el("p", "notice", el("strong", "", "The notes were not read automatically. "), `${error.message} If they mention a lesson, a table or a party, add it under Fixed plans.`);
      }
      if (request !== planRequest) return null;
      $("messages").replaceChildren();
      unanswered = answer;
      while (answer.asked < answer.plans.length) {
        const reply = await askEvent(answer.plans[answer.asked], null, { number: answer.asked + 1, count: answer.plans.length });
        if (reply === "closed") return "stop";
        answer.asked += 1;
      }
      unanswered = null;
      await saveSettings({ checked_notes: answer.mark });
      return answer.other.length ? el("div", "notice", el("strong", "", "Also in the notes, but not used in the plan yet:"),
        el("ul", "", ...answer.other.map((text) => el("li", "", bdi(text))))) : null;
    }

    async function planTrip() {
      await getStarts(currentTrip.settings.area);
      const remark = await checkNotes(currentTrip, ++planRequest);
      if (remark === "stop" || $("screen-trip").hidden) return;
      const trip = currentTrip;
      const s = trip.settings;
      const ahead = daysAhead(s);
      const request = ++planRequest;
      const split = !$("split").hidden && s.split && s.split !== "together";
      const days = tripDays(s);
      if (split || (s.events || []).some((e) => e.dates.some((d) => days.includes(d)))) {
        $("result").replaceChildren();
        say("Planning your days around the fixed plans. The first time can take a minute or two.", "busy");
        const [plan, network] = await Promise.all([api(`/groups/${trip.id}/schedule?date=${ahead.date}&days=${ahead.days}`), getNetwork(s.area)])
          .catch((error) => { if (request === planRequest) throw error; return [null, null]; });
        if (request !== planRequest) return;
        $("messages").replaceChildren(...[remark].filter(Boolean));
        $("go").textContent = "Plan again";
        drawSchedule(plan, network);
        return;
      }
      const params = new URLSearchParams({
        area: s.area, member_ids: trip.member_ids.join(","), days: ahead.days, date: ahead.date,
        start_time: s.start_time || "09:00", end_time: s.end_time || "16:00",
        lunch_minutes: s.lunch_minutes || 0, lunch_time: s.lunch_time || "12:30",
      });
      const starts = await getStarts(s.area);
      const known = (id) => starts.starts.some((x) => x.id === id);
      if (known(s.start_id)) params.set("start_id", s.start_id);
      if (known(s.end_id)) params.set("end_id", s.end_id);
      $("result").replaceChildren();
      say("Planning your days. The first time can take up to half a minute.", "busy");
      const [plan, network] = await Promise.all([api("/group/plan?" + params), getNetwork(s.area)])
        .catch((error) => { if (request === planRequest) throw error; return [null, null]; });
      if (request !== planRequest) return;
      $("messages").replaceChildren(...[remark].filter(Boolean));
      $("go").textContent = "Plan again";
      drawPlan(plan, network);
    }

    // ---------- a plan with fixed plans or teams: every person has their own day ----------
    const OPEN_WARNING = () => el("p", "notice",
      el("strong", "", "This plan assumes everything is open. "), "On the day, always check with the resort which lifts and runs are open. Times are estimates and do not include queues.");

    function drawSchedule(plan, network) {
      const heading = el("h2", "", "Your plan");
      heading.tabIndex = -1;
      let person = (plan.people.find((p) => p.id === me().id) || plan.people[0]).id, index = 0;
      const group = (label) => {
        const node = el("div", "days");
        node.setAttribute("role", "group");
        node.setAttribute("aria-label", label);
        return node;
      };
      const people = group("Whose day"), tabs = group("Choose a day"), body = el("div", "stack");
      const press = (node, i) => [...node.children].forEach((b, k) => b.setAttribute("aria-pressed", String(k === i)));
      const draw = () => {
        press(people, plan.people.findIndex((p) => p.id === person));
        press(tabs, index);
        const day = plan.days[index], view = personDay(plan, day, person);
        body.replaceChildren(...day.remarks.map((text) => el("p", "notice", bdi(text))),
          ...drawDay({ area: plan.area, group: [], start: view.start, end: view.end }, view, network));
      };
      plan.people.forEach((p) => people.append(button("", () => { person = p.id; draw(); }, bdi(p.name), el("span", "", `Level ${p.level}`))));
      plan.days.forEach((day, i) => tabs.append(button("", () => { index = i; draw(); }, `Day ${day.day}`,
        el("span", "", dateText(day.date, { weekday: "short", day: "numeric", month: "numeric" })))));
      $("result").replaceChildren(heading, OPEN_WARNING(), ...(plan.people.length > 1 ? [el("h3", "", "Whose day?"), people] : []), tabs, body);
      draw();
      heading.focus({ preventScroll: true });
      heading.scrollIntoView({ block: "start" });
    }

    // One person's day as one list of steps, with the other things (headings, lessons, lunch) between them.
    function personDay(plan, day, person) {
      const mine = day.blocks.filter((b) => b.who.includes(person));
      const steps = [], extras = [], done = [];
      const add = (symbol, title, detail, kind = "lunch") => extras.push({ before: steps.length, symbol, title, detail, kind });
      const others = (block) => block.who.filter((id) => id !== person);
      const company = (block) => (others(block).length ? ["With ", ...namesOf(others(block))] : []);
      let ski = 0, dead = 0, back = null;
      const skiing = mine.filter((b) => b.kind === "ski");
      for (const block of mine) {
        if (block.kind !== "ski") {
          const text = company(block);
          if (block.place && block.kind !== "rest") text.push(text.length ? " · " : "", block.kind === "free" ? (block.move ? "be at " : "around ") : "near ", bdi(block.place), block.kind === "free" && block.move ? ` by ${block.until}` : "");
          if (block.where) text.push(text.length ? " · " : "", bdi(block.where));
          add(KIND_ICONS[block.kind], [`${block.at}–${block.until} `, bdi(block.title)], text);
          continue;
        }
        add("ski", [`${block.at} `, ...(others(block).length ? ["Ski with ", ...namesOf(others(block))] : ["Ski on your own"])],
          [`Level ${block.level}, ${LEVELS[block.level - 1].runs.toLowerCase()}`], "part");
        if (!block.steps.length) {
          add("clock", [`No new runs found before ${block.until}`], block.start.id === block.end.id ? ["Go back to your favourites, near ", bdi(block.end.name)]
            : ["We did not find a way to ", bdi(block.end.name), " in this time. Check how to get there, or choose another station."]);
          continue;
        }
        block.steps.forEach((step, i) => {
          steps.push(step);
          if (block.lunch && block.lunch.after_step === i) add("lunch", [`${block.lunch.at} Lunch break`], [`${block.lunch.minutes} minutes, near `, bdi(block.lunch.place)]);
        });
        add("flag", [`${block.back_at} Arrive at `, bdi(block.end.name)],
          block.home_minutes >= 1 ? [`The way there takes about ${Math.round(block.home_minutes)} minutes`] : [], "lunch home");
        ski += block.ski_minutes; dead += block.dead_minutes; back = block.back_at;
        done.push(block);
      }
      const ends = skiing.length ? skiing : day.blocks.filter((b) => b.kind === "ski");
      const hours = skiing.map((b) => b.hours).filter(Boolean);
      return { steps, extras, done, hours: hours.length ? { ...hours[0], guessed: [...new Set(hours.flatMap((h) => h.guessed))] } : null, ski_minutes: ski, dead_minutes: dead, back_at: back || "–", lunch: null, weather: day.weather,
        start: ends.length ? ends[0].start : {}, end: ends.length ? ends[ends.length - 1].end : {} };
    }

    // ---------- the plan ----------
    async function getNetwork(area) {
      try {
        if (!networkCache[area]) networkCache[area] = await api("/map?area=" + encodeURIComponent(area));
        return networkCache[area];
      } catch (error) {
        return { segments: [], nodes: [] };   // the plan is still useful without a map
      }
    }

    function drawPlan(plan, network) {
      const last = plan.days[plan.days.length - 1];
      const fill = el("i");
      fill.style.width = `${last.covered_percent}%`;
      const bar = el("div", "bar", fill);
      bar.setAttribute("aria-hidden", "true");
      const heading = el("h2", "", "Your plan");
      heading.tabIndex = -1;
      if (last.covered_percent === 0 && plan.days.every((day) => day.steps.length === 0)) {
        const there = plan.end.id === plan.start.id ? "and come back" : `and finish at ${plan.end.name}`;
        $("result").replaceChildren(heading, el("div", "card stack",
          el("p", "", el("strong", "", "We could not find a day that works.")),
          el("p", "", `With these hours and this level we found no way to start at ${plan.start.name} ${there}. Try another start or end point, or a longer day.`),
          button("secondary", () => go(`#/trip/${currentTrip.id}/edit`), "Change the trip")));
        heading.focus({ preventScroll: true });
        heading.scrollIntoView({ block: "start" });
        return;
      }
      const score = el("div", "card",
        el("div", "score", el("b", "", bdi(`${last.covered_percent}%`)),
          el("p", "", `of the skiing you can reach from the start point, in ${daysText(plan.days.length)}`)),
        bar,
        plan.runs_done_before ? el("p", "muted", `Includes ${plan.runs_done_before} runs that everyone has already done.`) : null);
      const warning = plan.mode === "planning" ? el("p", "notice",
        el("strong", "", "This plan assumes everything is open. "), "On the day, always check with the resort which lifts and runs are open. Times are estimates and do not include queues.") : null;
      const tabs = el("div", "days");
      tabs.setAttribute("role", "group");
      tabs.setAttribute("aria-label", "Choose a day");
      const body = el("div", "stack");
      const choose = (index) => {
        [...tabs.children].forEach((tab, i) => tab.setAttribute("aria-pressed", String(i === index)));
        body.replaceChildren(...drawDay(plan, plan.days[index], network));
      };
      plan.days.forEach((day, i) => tabs.append(button("", () => choose(i), `Day ${day.day}`,
        el("span", "", day.date ? dateText(day.date, { weekday: "short", day: "numeric", month: "numeric" }) : ""))));
      $("result").replaceChildren(...[heading, warning, score, tabs, body].filter(Boolean));
      choose(0);
      heading.focus({ preventScroll: true });
      heading.scrollIntoView({ block: "start" });
    }

    // Where the lift hours of a day come from, and which of them we had to guess
    function hoursNote(hours) {
      if (!hours) return el("p", "muted", "We have no lift hours for this resort. Check when the last lifts run, above all on your way back.");
      const link = el("a", "", hours.source);
      link.href = hours.url; link.target = "_blank"; link.rel = "noopener";
      const names = hours.guessed.flatMap((name, i) => [i ? ", " : "", bdi(name)]);
      return el("p", "muted", "The plan takes no lift after its last ride. Hours: ", link, `, checked on ${dateText(hours.checked, { day: "numeric", month: "long", year: "numeric" })}. `,
        hours.covers_day ? "" : "It does not cover this date, so these hours are a guess. ",
        ...(names.length ? ["Not in the timetable, so we used careful hours: ", ...names, ". "] : []),
        "Wind or snow can close lifts earlier.");
    }

    // The forecast of the day and what the plan does about it
    const WEATHER_TITLES = { storm: "Storm likely", wind: "Strong wind", fog: "Poor visibility", warm: "Warm day", normal: "No bad weather expected" };
    function weatherCard(weather) {
      if (!weather) return [];
      if (weather.state === "too_early") {
        return [el("p", "muted", "No weather forecast yet. It starts about two weeks before the day, so come back and plan again then.")];
      }
      if (weather.state !== "forecast") return [el("p", "notice", "The weather forecast is not available now, so this plan ignores the weather.")];
      const link = el("a", "", weather.source);
      link.href = weather.url; link.target = "_blank"; link.rel = "noopener";
      const degrees = (n) => String(n).replace("-", "\u2212");
      const facts = [
        ...weather.levels.map((x) => `${x.elevation_m} m: ${x.min_c === x.max_c ? degrees(x.min_c) : `${degrees(x.min_c)} to ${degrees(x.max_c)}`} °C`),
        ...(weather.gusts_kmh === null ? [] : [`Wind gusts up to ${weather.gusts_kmh} km/h`]),
        ...(weather.snow_cm >= 1 ? [`New snow: about ${Math.round(weather.snow_cm)} cm`] : []),
      ];
      const list = el("ul", "", ...facts.map((text) => el("li", "", text)));
      const time = new Date(weather.updated).toLocaleString("en-GB", { day: "numeric", month: "long", hour: "2-digit", minute: "2-digit" });
      return [el("section", "card weather" + (weather.kind === "normal" ? "" : " careful"), el("h3", "", "Weather: ", WEATHER_TITLES[weather.kind].toLowerCase()),
        list, ...weather.advice.map((text) => el("p", "", text)),
        el("p", "muted", "Forecast for 9:00 to 17:00 by ", link, ` (CC BY 4.0), read on ${time}. It can change, so plan again on the day.`))];
    }

    function drawDay(plan, day, network) {
      return [...weatherCard(day.weather), ...drawDayPlan(plan, day, network)];
    }

    function drawDayPlan(plan, day, network) {
      const number = (symbol, value, text) => el("div", "", icon(symbol), el("b", "", value), el("span", "", text));
      const numbers = el("div", "card numbers",
        number("ski", String(Math.round(day.ski_minutes)), "min skiing"),
        number("lift", String(Math.round(day.dead_minutes)), "min on lifts and walking"),
        number("flag", day.back_at, "arrival at the end"));
      const extras = (index) => (day.extras || []).filter((x) => x.before === index).map((x) =>
        el("li", x.kind, x.kind === "part" ? null : icon(x.symbol), el("strong", "", ...x.title),
          x.detail.length ? el("span", x.kind === "part" ? "muted" : "", ...(x.kind === "part" ? [] : [" · "]), ...x.detail) : null));
      if (day.steps.length === 0 && day.extras) {
        return [day.extras.length ? el("section", "card", el("h3", "", "Schedule"), el("ol", "steps", ...extras(0)))
          : el("p", "card", "Nothing is planned for this day.")];
      }
      if (day.steps.length === 0) {
        return [el("p", "card", "No new runs for this day: you have already covered the good part. A day to go back to your favourites.")];
      }

      const map = drawMap(network, day.steps, plan);
      const stepButtons = [];
      const counter = el("span", "", "");
      counter.setAttribute("aria-live", "polite");
      let selected = 0, wholeDay = false;
      const directions = el("div", "");
      const views = el("div", "views", button("", () => look(false), "This step"), button("", () => look(true), "Whole day"));
      views.setAttribute("role", "group");
      views.setAttribute("aria-label", "What to show on the map");
      const look = (whole) => {
        wholeDay = whole;
        [...views.children].forEach((b, i) => b.setAttribute("aria-pressed", String(whole === (i === 1))));
        if (map) map.draw(selected, wholeDay);
        directions.hidden = wholeDay;
      };
      const previous = button("", () => choose(selected - 1), "Previous");
      const next = button("", () => choose(selected + 1), "Next");
      const choose = (index) => {
        selected = index;
        look(false);
        directions.replaceChildren(legList(day.steps[index]));
        stepButtons.forEach((b, i) => b.setAttribute("aria-pressed", String(i === index)));
        counter.textContent = `Step ${index + 1} of ${day.steps.length}`;
        previous.disabled = index === 0;
        next.disabled = index === day.steps.length - 1;
      };

      const list = el("ol", "steps");
      day.steps.forEach((step, index) => {
        list.append(...extras(index));
        const lines = step.rides.map((ride) => el("span", "move", icon("lift"), el("strong", "", "Take"), " ", bdi(ride.name), " ",
          el("em", "", `${ride.from_m} to ${ride.to_m}\u00a0m`)));
        const row = button("step", () => {
          choose(index);
          if (map && window.innerWidth < 860) mapCard.scrollIntoView({ block: "start" });
        },
          el("span", "num", String(index + 1)),
          el("span", "", el("span", "time", step.at), ...lines,
            el("span", "move ski", icon("ski"), el("strong", "", "Ski to"), " ", bdi(step.ends_at.name), " ", el("em", "", `${step.ends_at.elevation_m}\u00a0m`)),
            el("span", "move muted", [`${Math.round(step.ski_minutes)} min skiing`,
              step.new_runs ? (step.new_runs === 1 ? "1 new run" : `${step.new_runs} new runs`) : "runs you know"].filter(Boolean).join(" · "))));
        stepButtons.push(row);
        list.append(el("li", "", row));
        if (day.lunch && day.lunch.after_step === index) {
          list.append(el("li", "lunch", icon("lunch"), el("strong", "", `${day.lunch.at} Lunch break`), ` · ${day.lunch.minutes} minutes, near `, bdi(day.lunch.place)));
        }
      });
      list.append(...extras(day.steps.length));
      if (!day.extras) list.append(el("li", "lunch home", icon("flag"), el("strong", "", `${day.back_at} Arrive at `, bdi(plan.end.name)),
        day.home_minutes >= 1 ? ` · the way there takes about ${Math.round(day.home_minutes)} minutes` : ""));
      const mapCard = map ? el("section", "card mapcard", views, map.svg, el("div", "mapnav", previous, counter, next), directions, legend(network)) : null;
      if (mapCard) mapCard.setAttribute("aria-label", "Map of the day");
      choose(0);

      const parts = [numbers, el("div", "day-grid", mapCard, el("section", "card", el("h3", "", "Schedule"), list, hoursNote(day.hours)))];
      const finished = day.done || (day.run_keys && day.run_keys.length ? [{ who: plan.group.map((m) => m.id), run_keys: day.run_keys }] : []);
      if (finished.some((block) => block.run_keys.length)) {
        const done = button("secondary full", () => {}, "We finished this day");
        const note = el("p", "muted", "This day's runs will be saved for everyone who skied them, and the next plan will prefer other runs.");
        confirmTap(done, "Tap again to save", async () => {
          for (const block of finished.filter((b) => b.run_keys.length)) {
            await api("/group/done", "POST", { member_ids: block.who, area: plan.area, run_keys: block.run_keys });
            block.run_keys = [];   // already saved: do not offer it again
          }
          day.run_keys = [];
          done.replaceWith(el("p", "notice", "Day saved. “Plan again” will take into account what you have already skied."));
          note.remove();
        });
        parts.push(el("div", "card stack", note, done));
      }
      return parts;
    }

    // ---------- the map ----------
    function svgEl(tag, attributes, text) {
      const node = document.createElementNS(SVG, tag);
      for (const [key, value] of Object.entries(attributes)) node.setAttribute(key, value);
      if (text !== undefined) node.textContent = text;
      return node;
    }

    // ----- what happens in a step, in order: lift, run, walk -----
    const pathOf = (seg) => seg.path || [seg.from, seg.to];

    function metres(path) {
      let sum = 0;
      for (let i = 1; i < path.length; i++) {
        const east = (path[i][0] - path[i - 1][0]) * Math.cos(path[i][1] * Math.PI / 180);
        sum += Math.hypot(east, path[i][1] - path[i - 1][1]) * 111320;
      }
      return sum;
    }

    // Joins the pieces of one run (or lift), and leaves out tiny unnamed links between them.
    function legsOf(step) {
      const legs = [];
      for (const seg of step.segments || []) {
        const type = seg.down ? "down" : seg.type;   // "down": sitting in a cabin lift on the way down
        const path = pathOf(seg), length = metres(path), before = legs[legs.length - 1];
        const colour = seg.type === "run" ? seg.difficulty || "blue" : null;
        if (before && before.type === type && before.colour === colour && (before.name === (seg.name || null) || seg.type === "walk")) {
          before.path = before.path.concat(path);
          before.length += length;
        } else {
          legs.push({ type, colour, name: seg.name || null, path, length });
        }
      }
      let rides = 0;
      for (const leg of legs) if (leg.type === "lift") leg.ride = step.rides[rides++];
      const main = legs.filter((leg) => leg.type === "lift" || leg.type === "down" || leg.length >= (leg.name ? 60 : 150));
      return main.length ? main : legs;
    }

    function legText(leg) {
      if (leg.type === "walk") return `Walk about ${Math.max(50, Math.round(leg.length / 50) * 50)}\u00a0m`;
      if (leg.type === "down") return leg.name || "Cabin lift";
      if (leg.type === "lift") return leg.name || (leg.ride ? leg.ride.name : "Lift");
      return leg.name || `${leg.colour[0].toUpperCase()}${leg.colour.slice(1)} run`;
    }
    const legColour = (leg) => (leg.type === "run" ? PISTE[leg.colour] : "#0d2340");

    function legList(step) {
      return el("ol", "legs", ...legsOf(step).map((leg, i) => {
        const number = el("b", leg.type, String(i + 1));
        if (leg.type === "run") number.style.background = PISTE[leg.colour];
        const detail = leg.type === "lift" && leg.ride ? `Lift, ${leg.ride.from_m} to ${leg.ride.to_m}\u00a0m`
          : leg.type === "down" ? "Ride the lift down" : leg.type === "run" ? `${leg.colour[0].toUpperCase()}${leg.colour.slice(1)} run` : "";
        const text = legText(leg);
        return el("li", "", number, el("span", "", bdi(text), detail && detail !== text ? el("span", "muted", detail) : null));
      }));
    }

    // ----- the map: real relief behind, real shapes of the lifts and runs on top -----
    function drawMap(network, steps, plan) {
      if (!steps.some((s) => (s.segments || []).length)) return null;
      const width = 360, height = 330, pad = 42;
      const home = plan.start.position, finish = plan.end.position;
      const sameEnd = !finish || plan.end.id === plan.start.id;
      const svg = svgEl("svg", { viewBox: `0 0 ${width} ${height}`, class: "map", role: "img" });

      const draw = (index, wholeDay) => {
        const step = steps[index];
        const shown = (wholeDay ? steps.flatMap((s) => s.segments) : step.segments).flatMap(pathOf);
        if (wholeDay) shown.push(...[home, finish].filter(Boolean));
        const lons = shown.map((p) => p[0]), lats = shown.map((p) => p[1]);
        const midLon = (Math.min(...lons) + Math.max(...lons)) / 2, midLat = (Math.min(...lats) + Math.max(...lats)) / 2;
        const squeeze = Math.cos(midLat * Math.PI / 180);   // a degree east is shorter than a degree north
        const spanX = (Math.max(...lons) - Math.min(...lons)) * squeeze, spanY = Math.max(...lats) - Math.min(...lats);
        const scale = Math.min((width - 2 * pad) / Math.max(spanX, 0.008), (height - 2 * pad) / Math.max(spanY, 0.008));
        const at = (p) => [width / 2 + (p[0] - midLon) * squeeze * scale, height / 2 + (midLat - p[1]) * scale];
        const inside = ([x, y], margin = 0) => x > margin && x < width - margin && y > margin && y < height - margin;

        const parts = [svgEl("rect", { width, height, fill: "#e9f2fa" })];
        if (network.relief) {
          const [west, south, east, north] = network.relief.bounds;
          const [x, y] = at([west, north]), [right, bottom] = at([east, south]);
          parts.push(svgEl("image", { href: network.relief.url, x, y, width: right - x, height: bottom - y, preserveAspectRatio: "none" }));
        }
        const line = (path, attributes) => svgEl("path", {
          d: "M" + path.map((p) => at(p).map((v) => v.toFixed(1)).join(" ")).join("L"),
          fill: "none", "stroke-linecap": "round", "stroke-linejoin": "round", ...attributes });

        // everything else in the resort, faint
        for (const seg of network.segments || []) {
          const path = pathOf(seg);
          if (!path.some((p) => inside(at(p), -60))) continue;
          parts.push(line(path, seg.type === "lift" ? { stroke: "#0d2340", "stroke-width": 1, "stroke-opacity": 0.3 }
            : { stroke: PISTE[seg.difficulty] || PISTE.blue, "stroke-width": 1.8, "stroke-opacity": 0.3 }));
        }

        const taken = [];   // boxes that already hold a sign or a name
        const free = (box) => box[0] >= 2 && box[1] >= 2 && box[2] <= width - 2 && box[3] <= height - 2
          && !taken.some((t) => box[0] < t[2] && box[2] > t[0] && box[1] < t[3] && box[3] > t[1]);
        const above = [];   // signs and names go over all the lines

        // a point part of the way along a line, and the direction there
        const along = (points, share) => {
          const sizes = points.slice(1).map((p, i) => Math.hypot(p[0] - points[i][0], p[1] - points[i][1]));
          const total = sizes.reduce((a, b) => a + b, 0);
          let left = total * share;
          for (let i = 0; i < sizes.length; i++) {
            if (left <= sizes[i] || i === sizes.length - 1) {
              const k = sizes[i] ? Math.min(1, left / sizes[i]) : 0, [ax, ay] = points[i], [bx, by] = points[i + 1];
              return { x: ax + (bx - ax) * k, y: ay + (by - ay) * k, angle: Math.atan2(by - ay, bx - ax) * 180 / Math.PI, total };
            }
            left -= sizes[i];
          }
          return { x: points[0][0], y: points[0][1], angle: 0, total };
        };

        const drawLeg = (seg, bold) => {
          const path = pathOf(seg);
          const colour = seg.type === "run" ? PISTE[seg.difficulty] || PISTE.blue : "#0d2340";
          parts.push(line(path, { stroke: "#fff", "stroke-width": bold ? 8.5 : 6 }));
          const cable = seg.type === "lift" || seg.down;
          if (seg.type === "walk" && !cable) {
            parts.push(line(path, { stroke: colour, "stroke-width": 3, "stroke-dasharray": "0.5 6" }));
            return;
          }
          parts.push(line(path, { stroke: colour, "stroke-width": cable ? 2.2 : bold ? 5 : 3.4 }));
          const points = path.map(at), { total } = along(points, 0);
          if (cable) {   // short bars across the cable, like on printed ski maps
            const count = Math.floor(total / 13);
            for (let i = 1; i < count; i++) {
              const { x, y, angle } = along(points, i / count);
              parts.push(svgEl("path", { d: "M0-4V4", stroke: colour, "stroke-width": 2, transform: `translate(${x} ${y}) rotate(${angle})` }));
            }
          }
          if (!bold) return;
          const arrows = total < 30 ? 0 : Math.max(1, Math.round(total / 75));
          for (let i = 0; i < arrows; i++) {
            const { x, y, angle } = along(points, (i + 0.6) / arrows);
            if (!free([x - 5, y - 5, x + 5, y + 5])) continue;
            above.push(svgEl("path", { d: "M-5-6 7 0-5 6z", fill: colour, stroke: "#fff", "stroke-width": 1.6, transform: `translate(${x} ${y}) rotate(${angle})` }));
          }
        };

        const badge = (x, y, text, fill, size = 9.5) => {
          above.push(svgEl("circle", { cx: x, cy: y, r: size, fill, stroke: "#fff", "stroke-width": 2 }),
            svgEl("text", { x, y: y + 4.2, "text-anchor": "middle", "font-size": 12, "font-weight": 800, fill: "#fff" }, text));
          taken.push([x - size - 1, y - size - 1, x + size + 1, y + size + 1]);
        };
        const pin = (position, symbol) => {
          let [x, y] = at(position);
          const seen = inside([x, y], 4);
          if (!seen) {   // outside the picture: a sign at the edge points the way
            const dx = x - width / 2, dy = y - height / 2;
            const k = Math.min((width / 2 - 20) / Math.max(Math.abs(dx), 1), (height / 2 - 20) / Math.max(Math.abs(dy), 1));
            const angle = Math.atan2(dy, dx) * 180 / Math.PI;
            x = width / 2 + dx * k; y = height / 2 + dy * k;
            above.push(svgEl("path", { d: "M13-6 20 0 13 6z", fill: "#0d2340", transform: `translate(${x} ${y}) rotate(${angle})` }));
          }
          above.push(svgEl("circle", { cx: x, cy: y, r: 13, fill: "#fff", stroke: "#0d2340", "stroke-width": 2.5 }),
            svgEl("text", { x, y: y + 5, "text-anchor": "middle", "font-size": 14 }, symbol));
          taken.push([x - 15, y - 15, x + 15, y + 15]);
        };
        // tries a few places near the line; a name that has no room is left out (it is in the list below the map)
        const label = (points, text, colour, route) => {
          const shownText = text.length > 24 ? text.slice(0, 23) + "…" : text, half = shownText.length * 3.3 + 3;
          // first look for a place that does not cover the route, then for any free place
          for (const clear of [true, false]) for (const share of [0.5, 0.35, 0.65, 0.2, 0.8]) {
            const { x, y } = along(points, share);
            for (const [cx, cy] of [[x + half + 9, y], [x - half - 9, y], [x, y - 15], [x, y + 15]]) {
              const box = [cx - half, cy - 8, cx + half, cy + 8];
              if (!free(box) || (clear && route.some(([a, b]) => a > box[0] - 3 && a < box[2] + 3 && b > box[1] - 2 && b < box[3] + 2))) continue;
              taken.push(box);
              above.push(svgEl("text", { x: cx, y: cy + 4, "text-anchor": "middle", "font-size": 12, "font-weight": 750, fill: colour,
                stroke: "#fff", "stroke-width": 4, "paint-order": "stroke", "stroke-linejoin": "round", direction: "ltr" }, shownText));
              return;
            }
          }
        };

        if (home) pin(home, "🏠");
        if (!sameEnd) pin(finish, "🏁");
        if (wholeDay) {
          for (const s of steps) for (const seg of s.segments) drawLeg(seg, false);
          steps.forEach((s, i) => {
            const points = s.segments.flatMap(pathOf).map(at);
            for (const share of [0.12, 0.22, 0.35, 0.5, 0.65, 0.05]) {
              const { x, y } = along(points, share);
              if (free([x - 10, y - 10, x + 10, y + 10]) || share === 0.05) { badge(x, y, String(i + 1), "#0d2340"); break; }
            }
          });
        } else {
          for (const seg of step.segments) drawLeg(seg, true);
          const legs = legsOf(step);
          legs.forEach((leg, i) => {
            const points = leg.path.map(at);
            for (const share of [0, 0.12, 0.25, 0.4, 0.55, 0.7, 0.02]) {
              const { x, y } = along(points, share);
              if (free([x - 10, y - 10, x + 10, y + 10]) || share === 0.02) { badge(x, y, String(i + 1), legColour(leg)); break; }
            }
          });
          const named = new Set();
          const route = legs.flatMap((leg) => {
            const points = leg.path.map(at), count = Math.ceil(along(points, 0).total / 6) + 1;
            return Array.from({ length: count + 1 }, (_, i) => { const p = along(points, i / count); return [p.x, p.y]; });
          });
          for (const leg of legs) {
            const text = legText(leg);
            if (leg.type === "walk" || named.has(text)) continue;
            named.add(text);
            label(leg.path.map(at), text, legColour(leg), route);
          }
          const [x, y] = at(pathOf(step.segments[step.segments.length - 1]).slice(-1)[0]);
          parts.push(svgEl("circle", { cx: x, cy: y, r: 7, fill: "#ffd23f", stroke: "#0d2340", "stroke-width": 2.5 }));
        }

        // how far is it
        const metre = scale / 111320, length = [200, 500, 1000, 2000].filter((m) => m * metre < 110).pop() || 100;
        const bar = length * metre;
        above.push(svgEl("path", { d: `M10 ${height - 15}v5h${bar}v-5`, fill: "none", stroke: "#fff", "stroke-width": 5 }),
          svgEl("path", { d: `M10 ${height - 15}v5h${bar}v-5`, fill: "none", stroke: "#0d2340", "stroke-width": 2 }),
          svgEl("text", { x: 14, y: height - 17, "font-size": 11, "font-weight": 700, fill: "#0d2340", stroke: "#fff", "stroke-width": 3.5, "paint-order": "stroke", direction: "ltr" },
            length < 1000 ? `${length} m` : `${length / 1000} km`));

        svg.replaceChildren(...parts, ...above);
        svg.setAttribute("aria-label", wholeDay ? `Map of the whole day, ${steps.length} steps`
          : `Map of step ${index + 1}: ${legsOf(step).map((leg) => (leg.type === "down" ? `ride ${legText(leg)} down` : legText(leg))).join(", then ")}. Ends at ${step.ends_at.name}`);
      };
      return { svg, draw };
    }

    function legend(network) {
      const item = (sample, text) => {
        sample.setAttribute("aria-hidden", "true");
        return el("li", "", sample, text);
      };
      const bar = (css) => { const i = el("i"); i.style.cssText = css; return i; };
      const real = (network.segments || []).some((seg) => seg.path);
      return el("details", "legend-box", el("summary", "", "What the map shows"),
        el("ul", "legend",
          ...["green", "blue", "red", "black"].map((c, i) => item(bar(`height:6px;border-radius:3px;background:${PISTE[c]}`), ["Green: easiest", "Blue: easy", "Red: hard", "Black: hardest"][i])),
          item(bar("height:10px;background:linear-gradient(#0d2340,#0d2340) center/100% 2px no-repeat,repeating-linear-gradient(to right,transparent 0 5px,#0d2340 5px 7px)"), "Lift"),
          item(bar("border-top:4px dotted #0d2340"), "Walking"),
          item(el("i", "", "🏠"), "Day start"),
          item(el("i", "", "🏁"), "Day end"),
          item(bar("width:16px;height:16px;border-radius:50%;margin-inline:6px;border:2px solid #0d2340;background:#ffd23f"), "Step end"),
          item(bar("height:6px;border-radius:3px;background:#2563c9;opacity:.35"), "Not in this step")),
        el("p", "muted map-note", (real ? "" : "The lines are straight because the real shapes are not loaded. ")
          + "Thin lines on the ground join places of the same height, 50 m apart. Always follow the signs on the mountain, not this map."),
        el("p", "muted map-note", "Lifts and runs: OpenSkiMap, © OpenStreetMap contributors. Relief: Terrain Tiles (Mapzen), with SRTM and EU-DEM data."));
    }

    // ---------- start ----------
    function connect() {
      $("who").addEventListener("click", () => go("#/profile"));
      $("me-back").addEventListener("click", () => go("#/trips"));
      $("me-edit").addEventListener("click", () => go("#/profile/edit"));
      $("switch-profile").addEventListener("click", () => go("#/who"));
      $("new-profile").addEventListener("click", () => go("#/profile/new"));
      $("profile-back").addEventListener("click", () => go(editingProfileId === null ? "#/who" : "#/profile"));
      $("new-trip").addEventListener("click", () => go("#/trip/new"));
      $("form-back").addEventListener("click", () => go(editingTripId === null ? "#/trips" : `#/trip/${editingTripId}`));
      $("trip-back").addEventListener("click", () => go("#/trips"));
      $("trip-edit").addEventListener("click", () => go(`#/trip/${currentTrip.id}/edit`));
      $("go").addEventListener("click", () => attempt($("go"), planTrip));
      $("ask-form").addEventListener("submit", (event) => { event.preventDefault(); if (!$("ask-send").disabled) attempt($("ask-send"), askForChange); });

      const onSubmit = (id, action) => $(id).addEventListener("submit", (event) => {
        event.preventDefault();
        attempt($(id).querySelector("[type=submit]"), action);
      });
      onSubmit("profile-form", saveProfile);
      onSubmit("form", saveTrip);
      onSubmit("friend-form", async () => {
        $("friend-error").hidden = true;
        try {
          await addFriend();
        } catch (error) {   // the page behind the dialog cannot be seen, so the error goes inside it
          $("friend-error").textContent = error.message;
          $("friend-error").hidden = false;
        }
      });
      confirmTap($("profile-delete"), "Tap again: the profile and its history will be deleted", deleteProfile);
      confirmTap($("trip-delete"), "Tap again: the trip will be deleted, profiles stay", deleteTrip);

      $("area").addEventListener("change", () => attempt(null, () => fillStarts()));
      $("lunch_minutes").addEventListener("change", showLunchTime);
      const changeDays = (by) => { $("days").value = Math.min(14, Math.max(1, (Number($("days").value) || 1) + by)); };
      $("days-less").addEventListener("click", () => changeDays(-1));
      $("days-more").addEventListener("click", () => changeDays(1));
      $("add-friend").addEventListener("click", () => {
        buildProfileFields($("friend-form"), null);
        $("friend-error").hidden = true;
        $("friend-dialog").showModal();
        $("friend-title").focus();
      });
      $("plan-add").addEventListener("click", () => attempt($("plan-add"), async () => { await getStarts(currentTrip.settings.area); askEvent(null); }));
      $("ev-kind").addEventListener("change", showLate);
      $("meet").addEventListener("change", () => attempt(null, () => saveSettings({ meet_id: $("meet").value })));
      for (const id of ["split-start", "split-end"]) $(id).addEventListener("change", () => attempt(null, saveSplitHours));
      $("event-skip").addEventListener("click", () => closeEvent("skipped"));
      // Escape. The dialog may already be open again with the next question: then this is old news
      $("event-dialog").addEventListener("close", () => { if (!$("event-dialog").open) closeEvent("closed"); });
      $("event-form").addEventListener("submit", async (event) => {
        event.preventDefault();
        $("event-error").hidden = true;
        try {
          await saveEvent();
        } catch (error) {
          $("event-error").textContent = error.message;
          $("event-error").hidden = false;
        }
      });
      $("friend-cancel").addEventListener("click", () => $("friend-dialog").close());
      window.addEventListener("hashchange", route);
    }

    async function start() {
      connect();
      say("Loading...", "busy");
      try {
        const [areaList] = await Promise.all([api("/areas"), loadMembers(), loadTrips()]);
        areas = areaList.areas;
        $("area").replaceChildren(...areas.map((area) => new Option(areaName(area), area)));
        route();
      } catch (error) {
        say(error.message, "error");
        $("messages").append(button("secondary full", () => location.reload(), "Try again"));
      }
    }
    start();
  </script>
</body>
</html>
'''

(static / "index.html").write_text(PAGE.replace("LOGO_LEFT", LEFT).replace("LOGO_RIGHT", RIGHT).replace("SCENERY", scenery()), encoding="utf-8")
print("wrote", sorted(p.name for p in static.iterdir()))
