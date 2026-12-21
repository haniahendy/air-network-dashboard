"""Download the OpenFlights airports and routes tables.

Source: OpenFlights (openflights.org), data dump on GitHub, ODbL 1.0.
Run: python3 src/fetch.py [--force]
"""
import argparse
import hashlib
import pathlib
import urllib.request

ROOT = pathlib.Path(__file__).resolve().parent.parent
DATA = ROOT / "data"
BASE = "https://raw.githubusercontent.com/jpatokal/openflights/master/data/"
FILES = {"airports.dat": 7698, "routes.dat": 67663}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--force", action="store_true")
    args = ap.parse_args()
    DATA.mkdir(parents=True, exist_ok=True)
    lines = []
    for name, expected in FILES.items():
        path = DATA / name
        if args.force or not path.exists():
            urllib.request.urlretrieve(BASE + name, path)
        n = sum(1 for _ in open(path, encoding="utf-8", errors="replace"))
        digest = hashlib.sha256(path.read_bytes()).hexdigest()[:16]
        print(f"{name}: {n:,} rows (expected {expected:,}), sha256 {digest}")
        lines.append(f"{name} {digest} {n}")
    (DATA / "snapshot.txt").write_text("\n".join(lines) + "\n")


if __name__ == "__main__":
    main()
