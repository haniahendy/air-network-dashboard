"""Print every number the README quotes. Run: python3 src/report_numbers.py"""
import pathlib

import numpy as np
import pandas as pd

ROOT = pathlib.Path(__file__).resolve().parent.parent
DATA = ROOT / "data"
ap = pd.read_csv(DATA / "airports.csv")
e = pd.read_csv(DATA / "edges.csv")
idx = {a: i for i, a in enumerate(ap["id"])}
edges = [(idx[a], idx[b]) for a, b in zip(e["a"], e["b"])]
n = len(ap)

deg = np.zeros(n, int)
for a, b in edges:
    deg[a] += 1
    deg[b] += 1

print("== coverage ==")
print(f"airports: {n:,}, routes: {len(edges):,}, countries: {ap['country'].nunique()}")
print(f"median direct partners: {int(np.median(deg))}")
print(f"airports with exactly one route: {int((deg == 1).sum())} ({(deg == 1).mean()*100:.1f}%)")
order = np.argsort(-deg)


def comps(removed):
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
        if i in banned: continue
        r = f(i); sizes[r] = sizes.get(r, 0) + 1
    live = np.zeros(n, int)
    for a, b in edges:
        if a in banned or b in banned: continue
        live[a] += 1; live[b] += 1
    orphan = int(sum(1 for i in range(n) if i not in banned and live[i] == 0))
    return max(sizes.values()), len(sizes), orphan


big, pieces, orphan = comps([])
print(f"components: {pieces}, largest {big:,} ({big/n*100:.1f}%), stranded {orphan}")
print(f"outside the main cluster: {n - big}")

print("\n== hub removal ==")
print("closed  largest  share  pieces  stranded  outside")
for k in [0, 1, 5, 10, 15, 20]:
    b, pc, orp = comps(order[:k])
    rem = n - k
    print(f"{k:6d}  {b:7,}  {b/rem*100:5.1f}%  {pc:6d}  {orp:8d}  {rem-b:7d}")

print("\n== busiest airports ==")
for i in order[:10]:
    r = ap.loc[i]
    print(f"  {r['iata']:<4} {r['name'][:40]:<40} {r['city']:<16} {deg[i]:4d}")
print(f"share of route ends in the top 10: {deg[order[:10]].sum()/(2*len(edges))*100:.1f}%")

print("\n== countries ==")
cr = {}
for a, b in edges:
    for i in (a, b):
        c = ap.loc[i, "country"]
        cr[c] = cr.get(c, 0) + 1
top = sorted(cr.items(), key=lambda kv: -kv[1])[:8]
for c, v in top:
    print(f"  {c:<24} {v:5d} route ends, {int((ap['country']==c).sum())} airports")
