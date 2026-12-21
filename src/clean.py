"""Parse the two tables into a tidy airport list and an undirected route list.

Run: python3 src/clean.py
"""
import csv
import pathlib

import pandas as pd

ROOT = pathlib.Path(__file__).resolve().parent.parent
DATA = ROOT / "data"


def main() -> None:
    airports = []
    with open(DATA / "airports.dat", encoding="utf-8", errors="replace") as f:
        for row in csv.reader(f):
            if len(row) < 9:
                continue
            try:
                lat, lon = float(row[6]), float(row[7])
            except ValueError:
                continue
            airports.append({
                "id": int(row[0]), "name": row[1], "city": row[2], "country": row[3],
                "iata": "" if row[4] in ("\\N", "") else row[4],
                "lat": lat, "lon": lon,
            })
    ap = pd.DataFrame(airports)
    ap = ap[(ap["lat"].between(-90, 90)) & (ap["lon"].between(-180, 180))]

    routes = []
    with open(DATA / "routes.dat", encoding="utf-8", errors="replace") as f:
        for row in csv.reader(f):
            if len(row) < 8 or row[7] != "0":     # direct flights only
                continue
            try:
                src, dst = int(row[3]), int(row[5])
            except ValueError:
                continue
            if src == dst:
                continue
            routes.append((min(src, dst), max(src, dst)))
    edges = pd.DataFrame(sorted(set(routes)), columns=["a", "b"])

    keep = set(ap["id"])
    edges = edges[edges["a"].isin(keep) & edges["b"].isin(keep)]
    used = set(edges["a"]) | set(edges["b"])
    ap = ap[ap["id"].isin(used)].reset_index(drop=True)

    if edges.duplicated().any():
        raise SystemExit("duplicate undirected edges")
    if not len(ap):
        raise SystemExit("no airports left")

    ap.to_csv(DATA / "airports.csv", index=False)
    edges.to_csv(DATA / "edges.csv", index=False)
    print(f"airports used: {len(ap):,} in {ap['country'].nunique()} countries")
    print(f"undirected direct routes: {len(edges):,}")


if __name__ == "__main__":
    main()
