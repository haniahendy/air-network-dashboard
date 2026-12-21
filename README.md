# The world's air network: how much rests on a few airports?

Every direct scheduled route in the OpenFlights database, treated as one network: **3,214 airports** joined by
**18,858** undirected direct routes, in **225 countries and territories**. This is the routes file as it stood in
**June 2014**, OpenFlights' last update, so it describes that network and not today's. The question is
concentration — and the answer is more interesting than expected.

**The network is robust to closing hubs, and fragile at the edges.** Close the 20 busiest airports and **96.4%** of
the survivors are still connected to each other, because the network is full of alternative paths. But those same
20 closures **strand 78 airports completely** — they lose their only route — and leave 115 outside the main cluster.
Concentration here is not about the middle of the network, it is about the thin tail hanging off it.

Live dashboard: https://haniahendy.github.io/air-network-dashboard/

## The data

| | |
|---|---|
| Source | OpenFlights data dump ([openflights.org/data.html](https://openflights.org/data.html)), files `airports.dat` and `routes.dat` |
| Licence | ODbL 1.0 |
| Routes last updated | **June 2014** (OpenFlights stopped updating the routes feed then) |
| Downloaded | 21 December 2026 |
| Snapshot | `routes.dat` sha256 `bd373706238134f6`, `airports.dat` sha256 `9387cdb38df5bd66` |
| Raw rows | 7,698 airports, 67,663 route records (one per airline per route) |
| After cleaning | **3,214** airports, **18,858** undirected direct routes, 225 countries and territories |
| Components | 7 in the snapshot; the largest holds 3,188 airports (99.2%) |

Cleaning keeps only direct flights (`stops = 0`), drops self-loops, collapses the airline-level route records into
one undirected edge per airport pair, and keeps airports that carry at least one such edge.

## What the pipeline does

1. `src/fetch.py` — downloads the two OpenFlights tables from the project's GitHub dump and records row counts and
   checksums in `data/snapshot.txt`.
2. `src/clean.py` — parses the quoted CSV, validates coordinates, keeps direct flights only, builds the undirected
   edge list, and refuses to continue on duplicate edges.
3. `src/build.py` — computes connected components with union-find, degrees, the hub-removal curve, the degree
   distribution, country totals, and writes `dashboard/index.html` with plotly.js inlined.
4. `src/report_numbers.py` — prints every number quoted here.

The page ships the airports and the edge list, and re-runs union-find in the browser as you move the slider, so the
map and the curve are computed live rather than pre-rendered.

## Findings

**Shape.** 3,214 airports, 18,858 routes, median **3 direct partners** per airport. **718 airports have exactly one
route** — a fifth of the network is a leaf. The busiest airports are Amsterdam (248 partners), Frankfurt (244),
Paris CDG (240), Istanbul Atatürk (233) and Atlanta (217). The ten busiest airports account for only **5.7%** of all
route ends, which is why the middle of the network does not fall apart when they close.

**Closing hubs, one at a time** (union-find re-run at each step). This is a static-graph experiment on the June
2014 snapshot, not a forecast of what a real disruption would do: real networks reroute, and this cannot:

| Hubs closed | Still in the largest cluster | Stranded airports | Outside the main cluster |
|---|---|---|---|
| 0 | 99.2% | 0 | 26 |
| 5 | 98.7% | 14 | 42 |
| 10 | 97.7% | 47 | 75 |
| 20 | 96.4% | 78 | 115 |

The largest cluster barely moves; the stranded count climbs roughly linearly. That is the honest reading: the
network's redundancy protects connectivity between big places, and does nothing for airports whose only partner is
a hub.

**Countries and territories.** The United States has 549 airports and 6,658 route ends; China 173 airports and 3,363 route ends;
the United Kingdom 52 airports and 1,566 route ends; Germany 32 and 1,422; Spain 40 and 1,387. Canada has 206
airports but only 1,202 route ends: many small fields, few links.

## Limits

- **The routes feed stopped in June 2014.** OpenFlights documents that the routes file was last updated then; the
  files here were downloaded on 21 December 2026, but the routes inside them are from 2014. The busiest "Istanbul"
  airport in the data is Atatürk (ISL), which closed to passenger traffic in 2019, which is a fair illustration of
  how old this is. Nothing here describes today's network, and the hub-removal section is a static-graph experiment
  on that snapshot, not a forecast of real disruption.
- **"Countries and territories"** is the OpenFlights field as published: it includes dependencies and territories,
  not only sovereign states.
- **Route records are per airline and incomplete.** A pair counts once no matter how many airlines fly it, and many
  real routes are missing from the community-maintained file. Counts are a floor, not a census.
- **No frequencies, no passengers.** A route flown once a week counts the same as one flown hourly, so "connectivity"
  here is topology, not traffic.
- **Closing an airport is a thought experiment on a static graph.** Real networks reroute; a real closure would push
  traffic through neighbours, which this cannot show.
- **Union-find components are undirected.** Direction, hubs-and-spokes agreements and seasonality are all ignored.
- **Stranded means "no route left in this snapshot"**, which for a small airport can be an artefact of incomplete
  data rather than a real single-carrier dependency.

## Running it

```bash
python3 src/fetch.py          # OpenFlights -> data/*.dat
python3 src/clean.py          # 3,214 airports, 18,858 routes
python3 src/build.py          # components + hub removal -> dashboard/index.html
python3 src/report_numbers.py # every number quoted above
python3 tests/test_pipeline.py
```

Requires numpy, pandas and plotly.

## Licence

Code: MIT (see `LICENSE`). Data: OpenFlights, ODbL 1.0, attributed above.
