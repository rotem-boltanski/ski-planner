"""Draw the mountain relief behind the map (run once per area; the result is committed).

Usage (from the project folder, needs numpy and Pillow):
    python scripts/build_relief.py avoriaz
    python scripts/build_relief.py bansko

Heights come from the open "Terrain Tiles" data set on AWS (Mapzen; sources include EU-DEM and SRTM).
Writes src/ski_planner/static/relief-<area>.jpg. The corners of the picture are in shapes.py (RELIEF_BOUNDS).
"""

import io
import math
import sys
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np
from PIL import Image

sys.path.insert(0, "src")
from ski_planner.shapes import RELIEF_BOUNDS  # noqa: E402

ZOOM = 13
METRES_PER_PIXEL = 7.0


def tile_position(lon, lat):
    """Web Mercator position, measured in tiles."""
    n = 2**ZOOM
    y = (1 - np.arcsinh(np.tan(np.radians(lat))) / math.pi) / 2 * n
    return (lon + 180) / 360 * n, y


def download(x, y):
    url = f"https://s3.amazonaws.com/elevation-tiles-prod/terrarium/{ZOOM}/{x}/{y}.png"
    with urllib.request.urlopen(url, timeout=30) as answer:
        rgb = np.asarray(Image.open(io.BytesIO(answer.read())).convert("RGB"), dtype=np.float64)
    return rgb[..., 0] * 256 + rgb[..., 1] + rgb[..., 2] / 256 - 32768


def heights_for(bounds):
    """Heights on a grid that is even in longitude and latitude, north at the top."""
    west, south, east, north = bounds
    x0, y0 = (int(v) for v in tile_position(west, north))
    x1, y1 = (int(v) for v in tile_position(east, south))
    spots = [(x, y) for y in range(y0, y1 + 1) for x in range(x0, x1 + 1)]
    with ThreadPoolExecutor(8) as pool:
        tiles = dict(zip(spots, pool.map(lambda s: download(*s), spots)))
    big = np.vstack([np.hstack([tiles[x, y] for x in range(x0, x1 + 1)]) for y in range(y0, y1 + 1)])

    squeeze = math.cos(math.radians((south + north) / 2))
    width = round((east - west) * 111320 * squeeze / METRES_PER_PIXEL)
    height = round((north - south) * 111320 / METRES_PER_PIXEL)
    lon = west + (np.arange(width) + 0.5) / width * (east - west)
    lat = north - (np.arange(height) + 0.5) / height * (north - south)
    tx, _ = tile_position(lon, 0.0)
    _, ty = tile_position(0.0, lat)
    px = np.clip((tx - x0) * 256 - 0.5, 0, big.shape[1] - 1.001)
    py = np.clip((ty - y0) * 256 - 0.5, 0, big.shape[0] - 1.001)
    ix, iy = px.astype(int), py.astype(int)
    fx, fy = px - ix, (py - iy)[:, None]
    above = big[iy][:, ix] * (1 - fx) + big[iy][:, ix + 1] * fx
    below = big[iy + 1][:, ix] * (1 - fx) + big[iy + 1][:, ix + 1] * fx
    return above * (1 - fy) + below * fy


def smooth(grid, times=6):
    for _ in range(times):
        padded = np.pad(grid, 1, mode="edge")
        grid = (padded[:-2, 1:-1] + padded[2:, 1:-1] + padded[1:-1, :-2] + padded[1:-1, 2:] + 4 * grid) / 8
    return grid


def draw(grid):
    """A winter relief: snow above, a green tint in the valleys, blue shadows, thin height lines."""
    grid = smooth(grid)
    down, right = np.gradient(grid, METRES_PER_PIXEL)
    # light from the north-west, like on printed maps
    steep = np.arctan(1.5 * np.hypot(down, right))
    facing = np.arctan2(down, -right)
    light = np.sin(math.radians(45)) * np.cos(steep) + np.cos(math.radians(45)) * np.sin(steep) * np.cos(math.radians(135) - facing)
    light = np.clip(light / np.sin(math.radians(45)), 0, 1.35)[..., None]

    snow, valley, shadow = np.array([250, 252, 255.0]), np.array([196, 219, 205.0]), np.array([92, 132, 184.0])
    k = np.clip((grid - 1100) / 700, 0, 1)[..., None]
    k = k * k * (3 - 2 * k)
    ground = valley * (1 - k) + snow * k
    dark = np.clip(1 - light, 0, 1) * 0.62
    picture = ground * (1 - dark) + shadow * dark
    picture += np.clip(light - 1, 0, 1) * 22

    slope = np.maximum(np.hypot(down, right) * METRES_PER_PIXEL, 0.4)  # metres up per pixel
    for step, strength, width in ((50, 0.16, 0.6), (250, 0.26, 0.7)):
        away = np.abs((grid + step / 2) % step - step / 2) / slope  # pixels to the nearest height line
        ink = (np.clip(width + 0.5 - away, 0, 1) * strength)[..., None]
        picture = picture * (1 - ink) + shadow * 0.8 * ink
    return Image.fromarray(np.clip(picture, 0, 255).astype(np.uint8))


if __name__ == "__main__":
    if len(sys.argv) != 2 or sys.argv[1] not in RELIEF_BOUNDS:
        sys.exit(f"usage: python scripts/build_relief.py {'|'.join(RELIEF_BOUNDS)}")
    target = Path("src/ski_planner/static") / f"relief-{sys.argv[1]}.jpg"
    picture = draw(heights_for(RELIEF_BOUNDS[sys.argv[1]]))
    picture.save(target, quality=80)
    print("wrote", target, picture.size)
