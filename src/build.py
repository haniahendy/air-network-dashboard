"""Build the airport network, close hubs one by one, write the dashboard.

Run: python3 src/build.py
"""
import hashlib
import json
import pathlib
from datetime import date

import numpy as np
import pandas as pd
import plotly.offline as po

ROOT = pathlib.Path(__file__).resolve().parent.parent
DATA = ROOT / "data"
OUT = ROOT / "dashboard" / "index.html"


class DSU:
    def __init__(self, n):
        self.p = list(range(n))

    def find(self, x):
        while self.p[x] != x:
            self.p[x] = self.p[self.p[x]]
            x = self.p[x]
        return x

    def union(self, a, b):
        ra, rb = self.find(a), self.find(b)
        if ra != rb:
            self.p[rb] = ra

    def sizes(self):
        out = {}
        for i in range(len(self.p)):
            r = self.find(i)
            out[r] = out.get(r, 0) + 1
        return out


def components(n, edges, removed=()):
    """Connected components of the surviving airports (removed ones are not counted)."""
    d = DSU(n)
    banned = set(removed)
    for a, b in edges:
        if a in banned or b in banned:
            continue
        d.union(a, b)
    live = [i for i in range(n) if i not in banned]
    sizes = {}
    roots = {}
    for i in live:
        r = d.find(i)
        roots[i] = r
        sizes[r] = sizes.get(r, 0) + 1
    return sizes, roots


def main() -> None:
    ap = pd.read_csv(DATA / "airports.csv")
    edges_df = pd.read_csv(DATA / "edges.csv")
    index = {aid: i for i, aid in enumerate(ap["id"])}
    ap = ap.reset_index(drop=True)
    edges = np.array([[index[a], index[b]] for a, b in zip(edges_df["a"], edges_df["b"])], dtype=int)
    n = len(ap)

    sizes, roots = components(n, edges)
    largest_root = max(sizes, key=sizes.get)
    comp_size = np.array([sizes[roots[i]] for i in range(n)])

    degree = np.zeros(n, dtype=int)
    for a, b in edges:
        degree[a] += 1
        degree[b] += 1

    order = np.argsort(-degree)
    curve = []
    for k in range(0, 21):
        removed = order[:k]
        s, _ = components(n, edges, removed)
        remaining = n - k
        biggest = max(s.values()) if s else 0
        banned = set(removed.tolist())
        # airports that lose every link, and airports no longer in the main cluster
        live_degree = np.zeros(n, dtype=int)
        for a, b in edges:
            if a in banned or b in banned:
                continue
            live_degree[a] += 1
            live_degree[b] += 1
        orphan = int(sum(1 for i in range(n) if i not in banned and live_degree[i] == 0))
        curve.append({"k": k, "largest": int(biggest), "share": round(biggest / remaining, 4) if remaining else 0,
                      "pieces": int(len(s)), "orphans": orphan,
                      "outside": int(remaining - biggest)})

    top = []
    for i in order[:25]:
        top.append({"name": ap.loc[i, "name"], "iata": ap.loc[i, "iata"], "city": ap.loc[i, "city"],
                    "country": ap.loc[i, "country"], "routes": int(degree[i])})

    deg_hist = np.bincount(degree)
    hist = [{"d": int(d), "n": int(c)} for d, c in enumerate(deg_hist) if c and d > 0]

    countries = (ap.groupby("country")
                 .agg(airports=("id", "count"), routes=("id", "size"))
                 .reset_index())
    country_routes = {}
    for a, b in edges:
        for i in (a, b):
            country_routes[ap.loc[i, "country"]] = country_routes.get(ap.loc[i, "country"], 0) + 1
    countries["route_ends"] = countries["country"].map(country_routes).fillna(0).astype(int)
    countries = countries.sort_values("route_ends", ascending=False).head(12)

    payload = {
        "meta": {
            "source": "OpenFlights airports and routes data",
            "source_url": "https://openflights.org/data.html",
            "licence": "ODbL 1.0",
            "snapshot": json.loads(json.dumps({
                "routes.dat": hashlib.sha256((DATA / "routes.dat").read_bytes()).hexdigest()[:16],
                "airports.dat": hashlib.sha256((DATA / "airports.dat").read_bytes()).hexdigest()[:16],
            })),
            "airports": int(n),
            "routes": int(len(edges)),
            "countries": int(ap["country"].nunique()),
            "largest": int(sizes[largest_root]),
            "pieces": int(len(sizes)),
            "built": date.today().isoformat(),
        },
        "airports": [[ap.loc[i, "name"], ap.loc[i, "city"], ap.loc[i, "country"],
                      round(float(ap.loc[i, "lon"]), 3), round(float(ap.loc[i, "lat"]), 3),
                      int(degree[i]), int(comp_size[i])] for i in range(n)],
        "edges": edges.tolist(),
        "top": top,
        "curve": curve,
        "hist": hist,
        "countries": countries.to_dict(orient="records"),
        "removal_order": order.tolist(),
    }

    OUT.parent.mkdir(parents=True, exist_ok=True)
    html = TEMPLATE.replace("__PLOTLY__", po.get_plotlyjs()).replace("__DATA__", json.dumps(payload, separators=(",", ":")))
    OUT.write_text(html, encoding="utf-8")
    print(f"wrote {OUT.relative_to(ROOT)} ({OUT.stat().st_size / 1e6:.2f} MB)")
    print(f"{n:,} airports, {len(edges):,} routes, {len(sizes)} components, "
          f"largest holds {sizes[largest_root]:,} ({sizes[largest_root]/n*100:.1f}%)")
    print("close top 5 hubs: largest component",
          f"{curve[5]['largest']:,} ({curve[5]['share']*100:.1f}%) in {curve[5]['pieces']} pieces, "
          f"{curve[5]['orphans']} airports left with no route, {curve[5]['outside']} outside the main cluster")
    print("close top 20:", f"{curve[20]['share']*100:.1f}% still connected, "
          f"{curve[20]['orphans']} stranded, {curve[20]['outside']} outside")


TEMPLATE = r"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>The world's air network: how much rests on a few airports?</title>
<style>
  :root { --ink:#eef2f6; --muted:#93a4b4; --line:#22303d; --accent:#57c4a3; --warm:#e8a33d; --alert:#f0745f; --bg:#0b1319; --card:#111d26; }
  * { box-sizing:border-box; }
  body { margin:0; background:var(--bg); color:var(--ink); font-family:-apple-system,"Segoe UI",Roboto,Helvetica,Arial,sans-serif; line-height:1.5; }
  .wrap { max-width:1180px; margin:0 auto; padding:28px 18px 60px; }
  h1 { font-size:26px; margin:0 0 6px; letter-spacing:-0.01em; }
  .sub { color:var(--muted); font-size:14px; margin:0 0 6px; max-width:880px; }
  .src { color:var(--muted); font-size:12px; margin:8px 0 20px; }
  .kpis { display:grid; grid-template-columns:repeat(auto-fit,minmax(160px,1fr)); gap:10px; margin-bottom:18px; }
  .kpi { background:var(--card); border:1px solid var(--line); border-radius:12px; padding:12px 14px; }
  .kpi .label { font-size:11px; letter-spacing:0.06em; text-transform:uppercase; color:var(--muted); }
  .kpi .value { font-size:23px; font-weight:700; margin-top:4px; font-variant-numeric:tabular-nums; }
  .kpi .note { font-size:11.5px; color:var(--muted); margin-top:2px; }
  .controls { display:flex; flex-wrap:wrap; gap:18px; align-items:flex-end; background:var(--card); border:1px solid var(--line); border-radius:12px; padding:14px 16px; margin-bottom:18px; }
  .ctl { display:flex; flex-direction:column; gap:6px; min-width:240px; }
  .ctl label { font-size:11px; letter-spacing:0.06em; text-transform:uppercase; color:var(--muted); }
  .ctl output { font-size:13px; font-weight:600; color:var(--accent); }
  input[type=range] { width:250px; accent-color:var(--accent); }
  .panel { background:var(--card); border:1px solid var(--line); border-radius:12px; padding:6px 10px 10px; margin-bottom:16px; }
  .panel h2 { font-size:14px; margin:12px 8px 0; font-weight:600; }
  .panel p.cap { font-size:12.5px; color:var(--muted); margin:4px 8px 0; max-width:920px; }
  .grid2 { display:grid; grid-template-columns:1fr 1fr; gap:16px; }
  @media (max-width:880px) { .grid2 { grid-template-columns:1fr; } }
  footer { color:var(--muted); font-size:12px; margin-top:24px; border-top:1px solid var(--line); padding-top:14px; }
</style>
</head>
<body>
<div class="wrap">
  <h1>The world's air network: how much rests on a few airports?</h1>
  <p class="sub">Every direct scheduled route in the OpenFlights database, as one network: 3,214 airports joined by
     direct flights. This is the routes file as it stood in <strong>June 2014</strong>, its last update, not today's
     network. The question is concentration: close the busiest airports one at a time and watch the graph break
     into pieces.</p>
  <p class="src">Data: OpenFlights airports and routes dump, ODbL 1.0. Routes last updated <strong>June 2014</strong>;
     files downloaded <span id="meta-built"></span> (routes.dat sha256 <span id="meta-snap"></span>). Routes are undirected and
     direct-only; codeshares and multi-leg trips are not counted. Every count below describes that 2014 snapshot.</p>

  <div class="kpis" id="kpis"></div>

  <div class="controls">
    <div class="ctl">
      <label for="ctl-k">Close the busiest airports</label>
      <input type="range" id="ctl-k" min="0" max="20" step="1" value="0">
      <output id="out-k">none closed</output>
    </div>
  </div>

  <div class="panel">
    <h2>The network on a map</h2>
    <p class="cap" id="cap-map"></p>
    <div id="fig-map" style="height:470px"></div>
  </div>

  <div class="grid2">
    <div class="panel">
      <h2>What closing hubs does to connectivity</h2>
      <p class="cap">Share of the surviving airports still reachable from the largest one, as the busiest airports
         are removed one by one. A static-graph experiment on the June 2014 snapshot, not a forecast of what a real
         disruption would do: real networks reroute.</p>
      <div id="fig-curve" style="height:330px"></div>
    </div>
    <div class="panel">
      <h2>The busiest airports</h2>
      <p class="cap">Direct route partners in this dataset. Size here is connectivity, not passengers.</p>
      <div id="fig-top" style="height:330px"></div>
    </div>
  </div>

  <div class="grid2">
    <div class="panel">
      <h2>Most airports have very few routes</h2>
      <p class="cap">How many airports have exactly <em>d</em> direct partners, on log axes. A handful of hubs, a long
         tail of airports with one or two links.</p>
      <div id="fig-deg" style="height:320px"></div>
    </div>
    <div class="panel">
      <h2>Countries with the most route ends</h2>
      <p class="cap">Each route has two ends; this counts how many sit in each country.</p>
      <div id="fig-country" style="height:320px"></div>
    </div>
  </div>

  <footer>
    Built by Hania Khaled. Data: OpenFlights (ODbL 1.0), routes last updated June 2014, files downloaded
    21 December 2026. Code: MIT. This is a static-graph experiment on that snapshot, not a forecast: closing an
    airport here ignores rerouting, which is exactly what a real network does.
  </footer>
</div>

<script>__PLOTLY__</script>
<script>
const DATA = __DATA__;
const BASE = {
  paper_bgcolor: "#111d26", plot_bgcolor: "#111d26",
  font: { color: "#eef2f6", size: 12 },
  margin: { l: 58, r: 18, t: 12, b: 46 },
  xaxis: { gridcolor: "#1c2a36", zerolinecolor: "#1c2a36" },
  yaxis: { gridcolor: "#1c2a36", zerolinecolor: "#1c2a36" },
  showlegend: false
};
const CFG = { displayModeBar: false, responsive: true };
const state = { k: 0 };

function components(removedSet) {
  const n = DATA.airports.length;
  const parent = new Int32Array(n);
  for (let i = 0; i < n; i++) parent[i] = i;
  const find = x => { while (parent[x] !== x) { parent[x] = parent[parent[x]]; x = parent[x]; } return x; };
  for (const [a, b] of DATA.edges) {
    if (removedSet.has(a) || removedSet.has(b)) continue;
    const ra = find(a), rb = find(b);
    if (ra !== rb) parent[rb] = ra;
  }
  const size = new Map();
  for (let i = 0; i < n; i++) {
    if (removedSet.has(i)) continue;
    const r = find(i);
    size.set(r, (size.get(r) || 0) + 1);
  }
  let biggest = 0, root = -1;
  for (const [r, s] of size) if (s > biggest) { biggest = s; root = r; }
  return { size, biggest, root, pieces: size.size, find, removed: removedSet };
}

function kpis() {
  const m = DATA.meta;
  const cur = DATA.curve[state.k];
  const cards = [
    ["Airports", m.airports.toLocaleString(), "with at least one direct route"],
    ["Direct routes", m.routes.toLocaleString(), "undirected, in the snapshot"],
    ["Countries &amp; territories", m.countries.toString(), "with at least one airport"],
    ["Largest cluster", (cur.share * 100).toFixed(1) + "%", cur.largest.toLocaleString() + " airports still connected"],
    ["Stranded airports", cur.orphans.toString(), "lost every direct route"],
    ["Busiest airport", DATA.top[0].iata, DATA.top[0].city + " · " + DATA.top[0].routes + " direct partners"]
  ];
  document.getElementById("kpis").innerHTML = cards.map(c =>
    `<div class="kpi"><div class="label">${c[0]}</div><div class="value">${c[1]}</div><div class="note">${c[2]}</div></div>`
  ).join("");
  document.getElementById("out-k").textContent = state.k === 0 ? "none closed" : state.k + " closed";
}

function drawMap() {
  const removed = new Set(DATA.removal_order.slice(0, state.k));
  const comp = components(removed);
  const groups = new Map();
  for (let i = 0; i < DATA.airports.length; i++) {
    if (removed.has(i)) continue;
    const a = DATA.airports[i];
    const inMain = comp.find(i) === comp.root;
    const key = inMain ? "connected" : "cut off";
    if (!groups.has(key)) groups.set(key, []);
    groups.get(key).push({ a, i });
  }
  const traces = [];
  for (const [key, items] of groups) {
    traces.push({
      type: "scattergeo", mode: "markers",
      lon: items.map(x => x.a[3]), lat: items.map(x => x.a[4]),
      name: key,
      marker: {
        size: items.map(x => Math.min(12, 3 + Math.sqrt(x.a[5]))),
        color: key === "connected" ? "#57c4a3" : "#f0745f",
        opacity: 0.75
      },
      text: items.map(x => `${x.a[0]} (${x.a[1]}, ${x.a[2]})<br>${x.a[5]} direct partners`),
      hovertemplate: "%{text}<extra></extra>"
    });
  }
  if (state.k > 0) {
    const hubTraces = DATA.removal_order.slice(0, state.k).map(i => {
      const a = DATA.airports[i];
      return { type: "scattergeo", mode: "markers", lon: [a[3]], lat: [a[4]],
        marker: { size: 9, color: "#e8a33d", symbol: "x" }, showlegend: false,
        text: [`${a[0]} (${a[1]}) — closed`], hovertemplate: "%{text}<extra></extra>" };
    });
    traces.push(...hubTraces);
  }
  Plotly.react("fig-map", traces, Object.assign({}, BASE, {
    showlegend: true, legend: { orientation: "h", y: 0.02, font: { size: 10 } },
    geo: {
      showland: true, landcolor: "#16232e", showocean: true, oceancolor: "#0d1720",
      showcountries: true, countrycolor: "#22303d", showcoastlines: true, coastlinecolor: "#22303d",
      bgcolor: "#111d26", projection: { type: "natural earth" },
      lataxis: { range: [-60, 80] }
    },
    margin: { l: 0, r: 0, t: 0, b: 0 }
  }), CFG);
  const m = DATA.meta;
  document.getElementById("cap-map").textContent = state.k === 0
    ? `All ${m.airports.toLocaleString()} airports with at least one direct route. Green means connected to the largest cluster; there are ${comp.pieces} separate pieces in the snapshot, mostly islands and remote regions.`
    : `With ${state.k} hub${state.k === 1 ? "" : "s"} closed (orange crosses), the surviving network splits into ${comp.pieces} pieces and the largest holds ${comp.biggest.toLocaleString()} of the remaining airports.`;
}

function drawCurve() {
  const k = DATA.curve.map(c => c.k), share = DATA.curve.map(c => c.share * 100);
  Plotly.react("fig-curve", [
    { x: k, y: share, mode: "lines+markers", type: "scatter", line: { color: "#57c4a3", width: 2.5 },
      marker: { size: 6 }, hovertemplate: "%{x} closed: %{y:.1f}% still connected<extra></extra>" },
    { x: k, y: DATA.curve.map(c => c.orphans), mode: "lines+markers", type: "scatter", yaxis: "y2",
      line: { color: "#f0745f", width: 2, dash: "dot" }, marker: { size: 5 },
      hovertemplate: "%{x} closed: %{y} airports stranded<extra></extra>" },
    { x: [state.k], y: [DATA.curve[state.k].share * 100], mode: "markers", marker: { size: 12, color: "#e8a33d" }, hoverinfo: "skip" }
  ], Object.assign({}, BASE, {
    showlegend: true, legend: { orientation: "h", y: -0.22, font: { size: 10 } },
    xaxis: Object.assign({}, BASE.xaxis, { type: "linear", title: "busiest airports closed", dtick: 5 }),
    yaxis: Object.assign({}, BASE.yaxis, { type: "linear", title: "share in the largest cluster", range: [0, 102], ticksuffix: "%" }),
    yaxis2: { overlaying: "y", side: "right", type: "linear", title: "airports stranded", showgrid: false, color: "#f0745f", rangemode: "tozero" }
  }), CFG);
}

function drawTop() {
  const rows = DATA.top.slice().reverse();
  Plotly.react("fig-top", [{
    x: rows.map(r => r.routes), y: rows.map(r => r.iata + " · " + r.city), type: "bar", orientation: "h",
    marker: { color: "#4ea8de" }, text: rows.map(r => r.routes), textposition: "outside",
    textfont: { size: 10, color: "#93a4b4" },
    customdata: rows.map(r => r.name),
    hovertemplate: "%{customdata}<br>%{x} direct partners<extra></extra>"
  }], Object.assign({}, BASE, {
    margin: { l: 170, r: 40, t: 12, b: 46 },
    xaxis: Object.assign({}, BASE.xaxis, { type: "linear", title: "direct route partners" }),
    yaxis: Object.assign({}, BASE.yaxis, { type: "category", tickfont: { size: 10 } })
  }), CFG);
}

function drawDeg() {
  Plotly.react("fig-deg", [{
    x: DATA.hist.map(h => h.d), y: DATA.hist.map(h => h.n), mode: "markers", type: "scatter",
    marker: { size: 7, color: "#e8a33d" }, hovertemplate: "%{x} partners: %{y} airports<extra></extra>"
  }], Object.assign({}, BASE, {
    xaxis: Object.assign({}, BASE.xaxis, { type: "log", title: "direct route partners (log)" }),
    yaxis: Object.assign({}, BASE.yaxis, { type: "log", title: "airports (log)" })
  }), CFG);
}

function drawCountry() {
  const rows = DATA.countries.slice().reverse();
  Plotly.react("fig-country", [{
    x: rows.map(r => r.route_ends), y: rows.map(r => r.country), type: "bar", orientation: "h",
    marker: { color: "#57c4a3" }, text: rows.map(r => r.airports + " airports"),
    textposition: "outside", textfont: { size: 10, color: "#93a4b4" },
    hovertemplate: "%{y}: %{x} route ends, %{text}<extra></extra>"
  }], Object.assign({}, BASE, {
    margin: { l: 140, r: 90, t: 12, b: 46 },
    xaxis: Object.assign({}, BASE.xaxis, { type: "linear", title: "route ends" }),
    yaxis: Object.assign({}, BASE.yaxis, { type: "category", tickfont: { size: 11 } })
  }), CFG);
}

function render() {
  kpis(); drawMap(); drawCurve(); drawTop(); drawDeg(); drawCountry();
}

function init() {
  document.getElementById("meta-snap").textContent = DATA.meta.snapshot["routes.dat"];
  const built = new Date(DATA.meta.built + "T00:00:00Z");
  document.getElementById("meta-built").textContent = built.toLocaleDateString("en-GB", { day: "numeric", month: "long", year: "numeric", timeZone: "UTC" });
  const s = document.getElementById("ctl-k");
  s.addEventListener("input", () => { state.k = Number(s.value); render(); });
  render();
}

init();
</script>
</body>
</html>
"""


if __name__ == "__main__":
    main()
