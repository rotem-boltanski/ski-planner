"""Build the static web page of the ski planner (page, manifest, icons).

Save as scripts/build_static.py in the project folder and run from there:

    python scripts/build_static.py

It writes src/ski_planner/static/ (index.html, manifest.webmanifest, icon-*.png).
"""

import json
import struct
import zlib
from pathlib import Path

static = Path("src/ski_planner/static")
static.mkdir(parents=True, exist_ok=True)


def png(size, rgb):
    """A plain one-colour PNG (placeholder icon until we design a real one)."""
    raw = (b"\x00" + bytes(rgb) * size) * size

    def chunk(tag, data):
        body = tag + data
        return struct.pack(">I", len(data)) + body + struct.pack(">I", zlib.crc32(body) & 0xFFFFFFFF)

    header = struct.pack(">IIBBBBB", size, size, 8, 2, 0, 0, 0)
    return b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", header) + chunk(b"IDAT", zlib.compress(raw)) + chunk(b"IEND", b"")


for size in (180, 192, 512):
    (static / f"icon-{size}.png").write_bytes(png(size, (29, 111, 216)))

manifest = {
    "name": "מתכנן יום סקי",
    "short_name": "סקי",
    "start_url": "/",
    "display": "standalone",
    "lang": "he",
    "dir": "rtl",
    "background_color": "#f4f7fb",
    "theme_color": "#1d6fd8",
    "icons": [
        {"src": "/static/icon-192.png", "sizes": "192x192", "type": "image/png"},
        {"src": "/static/icon-512.png", "sizes": "512x512", "type": "image/png"},
    ],
}
(static / "manifest.webmanifest").write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")

PAGE = r'''<!doctype html>
<html lang="he" dir="rtl">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">
  <meta name="theme-color" content="#1d6fd8">
  <meta name="apple-mobile-web-app-capable" content="yes">
  <meta name="mobile-web-app-capable" content="yes">
  <meta name="apple-mobile-web-app-title" content="סקי">
  <link rel="manifest" href="/manifest.webmanifest">
  <link rel="apple-touch-icon" href="/static/icon-180.png">
  <title>מתכנן יום סקי</title>
  <style>
    :root { --blue: #1d6fd8; --bg: #f4f7fb; --ink: #1b2733; --muted: #52606d; --line: #e3e9ef; --green: #1d9a5b; }
    * { box-sizing: border-box; }
    body { margin: 0; font: 16px/1.45 system-ui, -apple-system, sans-serif; background: var(--bg); color: var(--ink);
           padding-bottom: env(safe-area-inset-bottom); }
    header { background: var(--blue); color: #fff; padding: calc(12px + env(safe-area-inset-top)) 16px 12px; position: sticky; top: 0; z-index: 2; }
    header h1 { margin: 0; font-size: 1.15rem; }
    main { padding: 12px; max-width: 640px; margin: 0 auto; }
    .card { background: #fff; border-radius: 14px; padding: 14px; margin-bottom: 12px; box-shadow: 0 1px 3px rgba(0, 0, 0, 0.08); }
    summary { font-weight: 600; font-size: 1.05rem; min-height: 44px; display: flex; align-items: center; cursor: pointer; }
    .fields { display: grid; gap: 12px; margin: 8px 0 14px; }
    label { display: flex; flex-direction: column; gap: 6px; font-size: 0.95rem; }
    select, input[type=number], input[type=date], input[type=time] { font-family: inherit; text-align: start; font-size: 16px; min-height: 46px; padding: 8px 10px; border-radius: 10px; border: 1px solid #b8c4d0; background: #fff; width: 100%; }
    label.check { flex-direction: row; align-items: center; gap: 10px; min-height: 44px; }
    label.check input { width: 22px; height: 22px; }
    button.primary { font-size: 1.05rem; min-height: 50px; border: 0; border-radius: 12px; background: var(--blue); color: #fff; font-weight: 600; width: 100%; }
    button.primary:disabled { opacity: 0.6; }
    .note { background: #fff4d6; border: 1px solid #e6c766; padding: 10px; border-radius: 10px; margin-bottom: 12px; }
    .error { background: #fde2e2; border: 1px solid #e19393; padding: 10px; border-radius: 10px; margin-bottom: 12px; }
    .meta { color: var(--muted); font-size: 0.9rem; }
    .big { font-size: 2rem; font-weight: 700; color: var(--green); line-height: 1.1; }
    .bar { height: 8px; background: var(--line); border-radius: 4px; overflow: hidden; margin: 8px 0; }
    .bar > div { height: 100%; background: var(--green); }
    .step { padding: 10px 0; border-top: 1px solid var(--line); }
    .rides { font-weight: 600; }
    #status { text-align: center; padding: 8px; }
    .lunch { background: #fff7e0; border: 1px solid #f0dca0; border-radius: 10px; padding: 8px 10px; margin: 6px 0; font-weight: 600; }
    .mapbox { margin: 8px 0 4px; }
    .legend { display: grid; grid-template-columns: 1fr 1fr; gap: 6px 12px; margin-top: 8px; font-size: 0.85rem; color: var(--muted); }
    .legend-row { display: flex; align-items: center; gap: 8px; }
    .legend-row .sw { display: inline-block; flex: none; }
    .nav { display: flex; gap: 8px; align-items: center; margin: 8px 0; }
    .nav button { flex: 1; min-height: 44px; border: 1px solid #cfdbe7; background: #fff; border-radius: 12px; font-size: 1rem; color: var(--ink); }
    .nav button:disabled { opacity: 0.4; }
    .nav span { flex: 2; text-align: center; font-weight: 600; }
    .step.selected { background: #eaf6f4; border-radius: 10px; padding-inline: 8px; }
    svg.map { width: 100%; height: auto; display: block; background: #f1f6fa; border-radius: 12px; }
    /* Design A: light and clean */
    :root { --blue: #0b3d6b; --bg: #f5f8fb; --ink: #14263a; --muted: #5d7288; --line: #e6edf4; --green: #0f9d8a; }
    header { background: #0b3d6b; box-shadow: 0 2px 10px rgba(11, 61, 107, 0.25); }
    .card { border: 1px solid #e3ebf3; box-shadow: none; border-radius: 18px; }
    select, input[type=number], input[type=date], input[type=time] { border: 1px solid #cfdbe7; border-radius: 12px; background: #fbfdff; }
    button.primary { background: #0f9d8a; border-radius: 14px; }
    .note { background: #eaf6f4; border-color: #bfe3dd; }
  </style>
</head>
<body>
  <header><h1>⛷️ מתכנן יום סקי</h1></header>
  <main>
    <details class="card" id="settings" open>
      <summary>הגדרות</summary>
      <form id="form">
        <div class="fields">
          <label>אתר
            <select id="area"></select>
          </label>
          <label>נקודת התחלה (תחנת מעלית)
            <select id="start"></select>
          </label>
          <label>נקודת סיום
            <select id="end"></select>
          </label>
          <label>תאריך היום הראשון
            <input id="date" type="date">
          </label>
          <label>רמה
            <select id="level">
              <option value="1">1 - מתחילה</option>
              <option value="2">2</option>
              <option value="3" selected>3 - בינונית</option>
              <option value="4">4</option>
              <option value="5">5 - מומחית</option>
            </select>
          </label>
          <label>סקי או סנובורד
            <select id="discipline">
              <option value="ski">סקי</option>
              <option value="snowboard">סנובורד</option>
            </select>
          </label>
          <label>כמה ימים
            <input id="days" type="number" inputmode="numeric" min="1" max="14" value="3">
          </label>
          <label>שעת התחלה
            <input id="start_time" type="time" value="09:00">
          </label>
          <label>שעת סיום
            <input id="end_time" type="time" value="16:00">
          </label>
          <label>הפסקת צהריים
            <select id="lunch_minutes">
              <option value="0">בלי הפסקה</option>
              <option value="45">45 דקות</option>
              <option value="60" selected>שעה</option>
              <option value="90">שעה וחצי</option>
            </select>
          </label>
          <label>שעת הצהריים
            <input id="lunch_time" type="time" value="12:30">
          </label>
          <label class="check">
            <input id="live" type="checkbox">
            לפי מצב המעליות עכשיו (במקום להניח שהכול פתוח)
          </label>
        </div>
        <button id="go" class="primary" type="submit">תכנני לי</button>
      </form>
    </details>
    <div id="status" class="meta"></div>
    <div id="result"></div>
  </main>

  <script>
    // Ask the server for a plan, then draw it. The page is built with textContent
    // (never innerHTML) so data from the server can never inject HTML.
    const $ = (id) => document.getElementById(id);
    const SAVED = ["area", "level", "discipline", "days", "start_time", "end_time", "lunch_minutes", "lunch_time"];

    function el(tag, className, text) {
      const node = document.createElement(tag);
      if (className) node.className = className;
      if (text !== undefined) node.textContent = text;
      return node;
    }

    function saveSettings() {
      const values = {};
      for (const id of SAVED) values[id] = $(id).value;
      values.start = $("start").value;
      values.end = $("end").value;
      values.live = $("live").checked;
      localStorage.setItem("ski-settings", JSON.stringify(values));
    }

    function restoreSettings() {
      try {
        const values = JSON.parse(localStorage.getItem("ski-settings") || "{}");
        for (const id of SAVED) {
          if (values[id] !== undefined && id !== "area") $(id).value = values[id];
        }
        $("live").checked = Boolean(values.live);
        return values;
      } catch (error) {
        return {};
      }
    }

    async function loadAreas(saved) {
      const response = await fetch("/areas");
      const data = await response.json();
      for (const area of data.areas) {
        const option = document.createElement("option");
        option.value = area;
        option.textContent = area;
        $("area").appendChild(option);
      }
      if (saved.area && data.areas.includes(saved.area)) $("area").value = saved.area;
    }

    async function loadStarts(preferredStart, preferredEnd) {
      const startSelect = $("start");
      const endSelect = $("end");
      startSelect.replaceChildren();
      endSelect.replaceChildren();
      const response = await fetch("/starts?area=" + encodeURIComponent($("area").value));
      if (!response.ok) return;
      const data = await response.json();
      const ids = data.starts.map((s) => s.id);
      const chosen = ids.includes(preferredStart) ? preferredStart : data.default_id;
      const same = document.createElement("option");
      same.value = "";
      same.textContent = "אותה נקודה כמו ההתחלה";
      endSelect.appendChild(same);
      for (const s of data.starts) {
        const label = `${s.name} (${s.elevation_m} מ')`;
        const startOption = document.createElement("option");
        startOption.value = s.id;
        startOption.textContent = label;
        startOption.selected = s.id === chosen;
        startSelect.appendChild(startOption);
        const endOption = document.createElement("option");
        endOption.value = s.id;
        endOption.textContent = label;
        endOption.selected = s.id === preferredEnd;
        endSelect.appendChild(endOption);
      }
    }

    function dateLabel(isoDate) {
      if (!isoDate) return "";
      const day = new Date(isoDate + "T12:00:00");
      return " · " + day.toLocaleDateString("he-IL", { weekday: "long", day: "numeric", month: "numeric" });
    }

    function showError(message) {
      $("result").replaceChildren(el("div", "error", message));
    }

    // ---- the map: drawn here from coordinates, no map website needed ----
    const SVG_NS = "http://www.w3.org/2000/svg";
    const DIFFICULTY_COLORS = {
      green: "#2fa84f", novice: "#2fa84f", blue: "#2f6fd8", easy: "#2f6fd8",
      red: "#d8402f", intermediate: "#d8402f", black: "#222222", advanced: "#222222",
    };
    const networks = {};

    async function getNetwork(area) {
      if (!networks[area]) {
        try {
          const response = await fetch("/map?area=" + encodeURIComponent(area));
          networks[area] = response.ok ? await response.json() : { segments: [], nodes: [] };
        } catch (error) {
          networks[area] = { segments: [], nodes: [] };
        }
      }
      return networks[area];
    }

    function svgEl(tag, attrs, text) {
      const node = document.createElementNS(SVG_NS, tag);
      for (const [key, value] of Object.entries(attrs)) node.setAttribute(key, value);
      if (text !== undefined) node.textContent = text;
      return node;
    }

    let mapCounter = 0;

    function lerp(a, b, t) {
      return a.map((v, i) => Math.round(v + (b[i] - v) * t));
    }

    // terrain colour by height: low = green, middle = sand, high = icy white-blue
    function heightColor(t) {
      const low = [200, 228, 190], mid = [238, 228, 200], high = [224, 234, 248];
      const rgb = t < 0.5 ? lerp(low, mid, t / 0.5) : lerp(mid, high, (t - 0.5) / 0.5);
      return `rgb(${rgb.join(",")})`;
    }

    function drawMap(network, steps, places) {
      const segments = network.segments || [];
      const nodes = network.nodes || [];
      const routeSegments = steps.flatMap((s) => s.segments || []);
      if (routeSegments.length === 0) return null;
      const homes = [places.start, places.end].filter((p) => p && p.position);
      let minLon = Infinity, maxLon = -Infinity, minLat = Infinity, maxLat = -Infinity;
      const grow = (p) => {
        minLon = Math.min(minLon, p[0]); maxLon = Math.max(maxLon, p[0]);
        minLat = Math.min(minLat, p[1]); maxLat = Math.max(maxLat, p[1]);
      };
      for (const seg of segments.concat(routeSegments)) { grow(seg.from); grow(seg.to); }
      for (const n of nodes) grow(n.p);
      for (const home of homes) grow(home.position);
      const kx = Math.cos(((minLat + maxLat) / 2) * Math.PI / 180);
      const w = Math.max((maxLon - minLon) * kx, 1e-9);
      const h = Math.max(maxLat - minLat, 1e-9);
      const scale = Math.min(320 / w, 380 / h);
      const offX = (350 - w * scale) / 2;
      const height = Math.round(h * scale + 30);
      const point = (p) => [offX + (p[0] - minLon) * kx * scale, 15 + (maxLat - p[1]) * scale];

      mapCounter += 1;
      const svg = svgEl("svg", { viewBox: `0 0 350 ${height}`, role: "img", "aria-label": "מפת הצעד שנבחר" });
      svg.setAttribute("class", "map");
      const line = (seg, attrs) => {
        const [x1, y1] = point(seg.from);
        const [x2, y2] = point(seg.to);
        return svgEl("line", { x1: x1.toFixed(1), y1: y1.toFixed(1), x2: x2.toFixed(1), y2: y2.toFixed(1),
          "stroke-linecap": "round", ...attrs });
      };
      const dot = (p, fill, r) => {
        const [x, y] = point(p);
        return svgEl("circle", { cx: x.toFixed(1), cy: y.toFixed(1), r: r || 7, fill, stroke: "#fff", "stroke-width": 2.5 });
      };
      const label = (p, text, dy) => {
        const [x, y] = point(p);
        const node = svgEl("text", { x: x.toFixed(1), y: (y + dy).toFixed(1), "text-anchor": "middle",
          "font-size": 10, "font-weight": 600, fill: "#14263a", direction: "ltr" }, text);
        node.style.paintOrder = "stroke";
        node.style.stroke = "#fff";
        node.style.strokeWidth = "3px";
        node.style.strokeLinejoin = "round";
        return node;
      };

      // 1. the mountain: soft colour by height, blurred so it looks like terrain
      const defs = svgEl("defs", {});
      const filterId = `soft${mapCounter}`;
      const filter = svgEl("filter", { id: filterId, filterUnits: "userSpaceOnUse", x: 0, y: 0, width: 350, height });
      filter.appendChild(svgEl("feGaussianBlur", { stdDeviation: 11 }));
      defs.appendChild(filter);
      svg.appendChild(defs);
      svg.appendChild(svgEl("rect", { x: 0, y: 0, width: 350, height, fill: heightColor(0.15) }));
      if (nodes.length > 0) {
        const heights = nodes.map((n) => n.e);
        const minE = Math.min(...heights), maxE = Math.max(...heights);
        const terrain = svgEl("g", { filter: `url(#${filterId})` });
        for (const n of nodes) {
          const [x, y] = point(n.p);
          terrain.appendChild(svgEl("circle", { cx: x.toFixed(1), cy: y.toFixed(1), r: 24,
            fill: heightColor((n.e - minE) / Math.max(maxE - minE, 1)), "fill-opacity": 0.9 }));
        }
        svg.appendChild(terrain);
        // 2. a few named high points
        const seen = new Set();
        const peaks = nodes.filter((n) => n.n).sort((a, b) => b.e - a.e)
          .filter((n) => (seen.has(n.n) ? false : (seen.add(n.n), true))).slice(0, 3);
        for (const n of peaks) {
          svg.appendChild(label(n.p, `▲ ${n.n} ${n.e}m`, -6));
        }
      }
      // 3. quiet network of all lifts and runs
      for (const seg of segments) svg.appendChild(line(seg, { stroke: "#ffffff", "stroke-width": 1.6, "stroke-opacity": 0.85 }));
      const route = svgEl("g", {});
      svg.appendChild(route);
      // 4. where we sleep: start (and end, if different)
      for (const [index, home] of homes.entries()) {
        if (index === 1 && home.id === homes[0].id) continue;
        const sameAsStart = homes.length === 2 && homes[0].id === homes[1].id;
        const [x, y] = point(home.position);
        svg.appendChild(svgEl("circle", { cx: x.toFixed(1), cy: y.toFixed(1), r: 13, fill: "#14263a", stroke: "#fff", "stroke-width": 2.5 }));
        svg.appendChild(svgEl("text", { x: x.toFixed(1), y: (y + 5).toFixed(1), "text-anchor": "middle", "font-size": 14 }, index === 0 ? "🏠" : "🏁"));
        svg.appendChild(label(home.position, sameAsStart ? "מלון: התחלה וסיום" : (index === 0 ? "מלון / התחלה" : "סיום"), 26));
      }

      // Show one step clearly; the other steps of the day stay faint.
      const select = (index) => {
        route.replaceChildren();
        steps.forEach((step, i) => {
          if (i === index) return;
          for (const seg of step.segments || []) {
            route.appendChild(line(seg, { stroke: "#4fae9f", "stroke-width": 2.5, "stroke-opacity": 0.55 }));
          }
        });
        const chosen = steps[index];
        if (!chosen || !chosen.segments || chosen.segments.length === 0) return;
        for (const seg of chosen.segments) {
          if (seg.type === "lift") {
            route.appendChild(line(seg, { stroke: "#0b3d6b", "stroke-width": 4.5, "stroke-dasharray": "7 5" }));
          } else if (seg.type === "walk") {
            route.appendChild(line(seg, { stroke: "#0f9d8a", "stroke-width": 3, "stroke-dasharray": "1 6" }));
          } else {
            route.appendChild(line(seg, { stroke: "#0f9d8a", "stroke-width": 5 }));
          }
        }
        route.appendChild(dot(chosen.segments[0].from, "#1d9a5b"));
        route.appendChild(dot(chosen.segments[chosen.segments.length - 1].to, "#f2b705"));
        // heights of every lift in this step
        const liftSegments = chosen.segments.filter((s) => s.type === "lift");
        chosen.rides.forEach((ride, k) => {
          const seg = liftSegments[k];
          if (!seg) return;
          route.appendChild(label(seg.from, `${ride.from_m}m`, 18));
          route.appendChild(label(seg.to, `${ride.to_m}m`, -10));
        });
      };

      const box = el("div", "mapbox");
      box.appendChild(svg);
      box.appendChild(legend());
      return { box, select };
    }

    function legend() {
      const wrap = el("div", "legend");
      const item = (swatch, text) => {
        const row = el("div", "legend-row");
        row.appendChild(swatch);
        row.appendChild(el("span", null, text));
        wrap.appendChild(row);
      };
      const sw = (css, text) => {
        const node = el("span", "sw", text || "");
        node.style.cssText = css;
        return node;
      };
      item(sw("border-top:5px solid #0f9d8a;width:30px"), "גלישה בצעד שנבחר");
      item(sw("border-top:4px dashed #0b3d6b;width:30px"), "מעלית בצעד שנבחר");
      item(sw("border-top:3px dotted #0f9d8a;width:30px"), "הליכה");
      item(sw("background:#1d9a5b;border-radius:50%;width:14px;height:14px"), "איפה הצעד מתחיל");
      item(sw("background:#f2b705;border-radius:50%;width:14px;height:14px"), "איפה הצעד נגמר");
      item(sw("width:30px;height:5px;border-top:4px solid #4fae9f;opacity:.6"), "שאר הצעדים של היום");
      item(sw("background:#14263a;color:#fff;border-radius:50%;width:20px;height:20px;text-align:center;font-size:12px", "🏠"), "המלון (נקודת התחלה)");
      item(sw("background:linear-gradient(90deg,rgb(200,228,190),rgb(238,228,200),rgb(224,234,248));width:44px;height:12px;border-radius:6px"),
        "צבע ההר: ירוק נמוך, בז' באמצע, לבן-כחול גבוה");
      item(sw("font-size:11px;direction:ltr", "▲ 2200m"), "פסגות וגבהים (מטרים)");
      return wrap;
    }

    function render(data, network) {
      const out = $("result");
      out.replaceChildren();
      if (data.mode === "planning") {
        out.appendChild(el("div", "note",
          "מצב תכנון: ההנחה היא שכל המעליות והמסלולים פתוחים (יום רגיל). חשוב לבדוק את המצב האמיתי ביום עצמו."));
      }
      const last = data.days[data.days.length - 1];
      const summary = el("div", "card");
      summary.appendChild(el("div", "big", `${last.covered_percent}%`));
      summary.appendChild(el("div", null, `ממה שאפשר להגיע אליו מ-${data.start.name} תכסי ב-${data.days.length} ימים`));
      summary.appendChild(el("div", "meta",
        `מתחילים ב-${data.start.name} ומסיימים ב-${data.end.name}. השעות הן הערכה, בלי תורים ובלי שעות הפעילות של המעליות.`));
      const bar = el("div", "bar");
      const fill = document.createElement("div");
      fill.style.width = `${last.covered_percent}%`;
      bar.appendChild(fill);
      summary.appendChild(bar);
      out.appendChild(summary);

      for (const day of data.days) {
        const card = document.createElement("details");
        card.className = "card";
        card.open = day.day === 1;
        card.appendChild(el("summary", null,
          `יום ${day.day}${dateLabel(day.date)} · ${Math.round(day.ski_minutes)} דק' גלישה · ${day.covered_percent}%`));
        card.appendChild(el("div", "meta",
          `${Math.round(day.dead_minutes)} דק' עלייה והליכה · יוצאים ב-${day.starts_at} ומגיעים לנקודת הסיום בסביבות ${day.back_at}`));
        const mapInfo = drawMap(network, day.steps, { start: data.start, end: data.end });
        const stepBoxes = [];
        let selected = 0;
        let choose = () => {};
        if (mapInfo) {
          card.appendChild(mapInfo.box);
          const nav = el("div", "nav");
          const prev = el("button", null, "→ הקודם");
          const next = el("button", null, "הבא ←");
          const label = el("span");
          prev.type = "button";
          next.type = "button";
          nav.appendChild(prev);
          nav.appendChild(label);
          nav.appendChild(next);
          card.appendChild(nav);
          choose = (index) => {
            selected = Math.max(0, Math.min(day.steps.length - 1, index));
            mapInfo.select(selected);
            label.textContent = `צעד ${selected + 1} מתוך ${day.steps.length}`;
            stepBoxes.forEach((b, k) => b.classList.toggle("selected", k === selected));
            prev.disabled = selected === 0;
            next.disabled = selected === day.steps.length - 1;
          };
          prev.addEventListener("click", () => choose(selected - 1));
          next.addEventListener("click", () => choose(selected + 1));
        }
        if (day.steps.length === 0) {
          card.appendChild(el("div", "step", "אין עוד מה לחדש: כבר כיסית את החלק הטוב. אפשר לבחור מסלולים אהובים."));
        }
        for (const [index, step] of day.steps.entries()) {
          const box = el("div", "step");
          stepBoxes.push(box);
          if (mapInfo) {
            box.style.cursor = "pointer";
            box.addEventListener("click", () => choose(index));
          }
          for (const r of step.rides) {
            // bdi keeps a Latin lift name from scrambling the Hebrew line around it
            const line = el("div", "rides");
            line.appendChild(document.createTextNode(`🕘 ${step.at} ⬆️ `));
            const name = document.createElement("bdi");
            name.textContent = r.name;
            line.appendChild(name);
            line.appendChild(document.createTextNode(` · ${r.from_m}→${r.to_m} מ'`));
            box.appendChild(line);
          }
          const down = el("div");
          down.appendChild(document.createTextNode("⛷️ יורדים אל "));
          const endName = document.createElement("bdi");
          endName.textContent = step.ends_at.name;
          down.appendChild(endName);
          down.appendChild(document.createTextNode(` · ${step.ends_at.elevation_m} מ'`));
          box.appendChild(down);
          box.appendChild(el("div", "meta",
            `גלישה ${Math.round(step.ski_minutes)} ד' · עלייה/הליכה ${Math.round(step.dead_minutes)} ד' · ${step.new_runs} מסלולים חדשים`));
          card.appendChild(box);
          if (day.lunch && day.lunch.after_step === index) {
            const lunchRow = el("div", "lunch");
            lunchRow.appendChild(document.createTextNode(`🍽️ ${day.lunch.at} · הפסקת צהריים ${day.lunch.minutes} דק' ליד `));
            const place = document.createElement("bdi");
            place.textContent = day.lunch.place;
            lunchRow.appendChild(place);
            card.appendChild(lunchRow);
          }
        }
        if (mapInfo && day.steps.length > 0) choose(0);
        out.appendChild(card);
      }
    }

    async function plan(event) {
      event.preventDefault();
      saveSettings();
      const params = new URLSearchParams({
        area: $("area").value,
        level: $("level").value,
        discipline: $("discipline").value,
        days: $("days").value,
        start_time: $("start_time").value,
        end_time: $("end_time").value,
        lunch_minutes: $("lunch_minutes").value,
        lunch_time: $("lunch_time").value,
        live: $("live").checked ? "true" : "false",
      });
      if ($("date").value) params.set("date", $("date").value);
      if ($("start").value) params.set("start_id", $("start").value);
      if ($("end").value) params.set("end_id", $("end").value);
      $("go").disabled = true;
      $("status").textContent = "מחשבת... בפעם הראשונה זה יכול לקחת עד חצי דקה";
      $("result").replaceChildren();
      try {
        const response = await fetch("/plan?" + params.toString());
        const body = await response.json();
        if (!response.ok) {
          showError(typeof body.detail === "string" ? body.detail : JSON.stringify(body.detail));
        } else {
          render(body, await getNetwork(body.area));
          $("settings").open = false;
        }
      } catch (error) {
        showError("לא הצלחתי להגיע לשרת. בדקי שהוא רץ ושהטלפון באותה רשת.");
      }
      $("status").textContent = "";
      $("go").disabled = false;
    }

    async function start() {
      const saved = restoreSettings();
      await loadAreas(saved);
      const today = new Date(Date.now() - new Date().getTimezoneOffset() * 60000).toISOString().slice(0, 10);
      $("date").min = today;
      $("date").value = today;
      await loadStarts(saved.start, saved.end);
      $("area").addEventListener("change", () => loadStarts());
      $("form").addEventListener("submit", plan);
    }
    start();
  </script>
</body>
</html>
'''

(static / "index.html").write_text(PAGE, encoding="utf-8")
print("wrote", sorted(p.name for p in static.iterdir()))
