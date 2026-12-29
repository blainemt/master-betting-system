#!/usr/bin/env python3
"""CLA-012 q00: read-only inventory of football inputs. No .db files are opened."""
import glob
import json
import os
import sys

ROOT = "/workspace/master-betting"


def ls(path, n=40):
    full = os.path.join(ROOT, path)
    if not os.path.exists(full):
        print(f"MISSING {path}")
        return
    if os.path.isfile(full):
        print(f"FILE {path} {os.path.getsize(full):,} bytes")
        return
    ents = sorted(os.listdir(full))
    print(f"\nDIR {path} ({len(ents)} entries)")
    for e in ents[:n]:
        p = os.path.join(full, e)
        kind = "d" if os.path.isdir(p) else "f"
        size = os.path.getsize(p) if kind == "f" else 0
        print(f"  {kind} {e} {size:,}")
    if len(ents) > n:
        print(f"  ... {len(ents) - n} more")


def main():
    try:
        import duckdb, numpy, pandas  # noqa
        print("duckdb", duckdb.__version__, "numpy", numpy.__version__, "pandas", pandas.__version__)
    except Exception as e:
        print("IMPORT FAIL", e)
    try:
        import scipy
        print("scipy", scipy.__version__)
    except Exception as e:
        print("no scipy", e)
    for p in sys.argv[1:]:
        ls(p)
    m = os.path.join(ROOT, "data/odds_api_historical/manifest.json")
    if os.path.exists(m):
        print("\nMANIFEST")
        print(json.dumps(json.load(open(m)), indent=1)[:4000])
    for sp in ("nfl", "ncaaf"):
        for sub in ("game_snapshots", "event_odds", "events", "targets"):
            base = os.path.join(ROOT, "data/odds_api_historical", sub, f"sport={sp}")
            files = glob.glob(base + "/**/*.parquet", recursive=True)
            tot = sum(os.path.getsize(f) for f in files)
            print(f"{sp} {sub}: {len(files)} parquet files, {tot:,} bytes")
            kinds = sorted({os.path.basename(os.path.dirname(f)) for f in files})
            print("   subdirs:", kinds[:12])


if __name__ == "__main__":
    main()
