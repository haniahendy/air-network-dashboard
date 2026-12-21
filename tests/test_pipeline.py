"""Checks on the cleaned network and the built page. Run: python3 tests/test_pipeline.py"""
import json
import pathlib
import re

import pandas as pd

ROOT = pathlib.Path(__file__).resolve().parent.parent
DATA = ROOT / "data"
PAGE = ROOT / "dashboard" / "index.html"


def check(name, cond, detail=""):
    if not cond:
        raise SystemExit(f"FAIL {name} {detail}")
    print(f"ok   {name} {detail}")


def comps(n, edges, removed=()):
    p = list(range(n))
    def f(x):
        while p[x] != x:
            p[x] = p[p[x]]; x = p[x]
        return x
    banned = set(removed)
    for a, b in edges:
        if a in banned or b in banned:
            continue
        ra, rb = f(a), f(b)
        if ra != rb:
            p[rb] = ra
    sizes = {}
    for i in range(n):
        if i in banned:
            continue
        r = f(i); sizes[r] = sizes.get(r, 0) + 1
    return sizes


def main():
    ap = pd.read_csv(DATA / "airports.csv")
    e = pd.read_csv(DATA / "edges.csv")
    check("airports", len(ap) == 3214, f"{len(ap):,}")
    check("routes", len(e) == 18858, f"{len(e):,}")
    check("countries", ap["country"].nunique() == 225)
    check("no duplicate edges", not e.duplicated().any())
    check("no self loops", (e["a"] != e["b"]).all())
    check("edges only reference known airports", set(e["a"]) | set(e["b"]) <= set(ap["id"]))
    check("every airport has a route", set(ap["id"]) == (set(e["a"]) | set(e["b"])))
    check("coordinates valid", ap["lat"].between(-90, 90).all() and ap["lon"].between(-180, 180).all())

    idx = {a: i for i, a in enumerate(ap["id"])}
    edges = [(idx[a], idx[b]) for a, b in zip(e["a"], e["b"])]
    n = len(ap)
    sizes = comps(n, edges)
    check("one dominant component", max(sizes.values()) == 3188, f"{max(sizes.values())}")
    check("component count", len(sizes) == 7)

    html = PAGE.read_text(encoding="utf-8")
    check("page built", len(html) > 1_000_000, f"{len(html)/1e6:.2f} MB")
    check("no network assets", "<script src=" not in html and "<link rel=\"stylesheet\"" not in html)
    m = re.search(r"const DATA = (\{.*?\});\n", html, re.S)
    check("payload present", m is not None)
    d = json.loads(m.group(1))
    check("payload airports", len(d["airports"]) == n)
    check("payload edges", len(d["edges"]) == len(edges))
    check("payload meta", d["meta"]["routes"] == len(edges) and d["meta"]["airports"] == n)

    for row in d["curve"]:
        removed = d["removal_order"][:row["k"]]
        s = comps(n, edges, removed)
        check(f"curve k={row['k']}", max(s.values()) == row["largest"] and len(s) == row["pieces"],
              f"{max(s.values())} in {len(s)} pieces")

    own = html[:html.index("<script>")].lower()
    for banned in ["instinct", "claude", "openai", "anthropic", "assistant"]:
        check(f"no branding: {banned}", banned not in own)
    print("\nall checks passed")


if __name__ == "__main__":
    main()
