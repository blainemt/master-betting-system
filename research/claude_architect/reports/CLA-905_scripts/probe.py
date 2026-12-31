"""CLA-905 probe: which tools and NBA sources are available (read-only)."""
import glob
import os
import sys

ROOT = "/workspace/master-betting"
print("python", sys.version.split()[0])
for mod in ("duckdb", "pandas", "numpy", "pyarrow", "scipy"):
    try:
        m = __import__(mod)
        print(mod, getattr(m, "__version__", "?"))
    except Exception as e:  # noqa: BLE001
        print(mod, "MISSING", type(e).__name__)

for pat in (
    "data/raw/nba_v2/summary/*.json",
    "data/nba_factors/summary_slim/*.json",
    "data/predictions/nba_2026-12-*.json",
):
    fs = sorted(glob.glob(os.path.join(ROOT, pat)))
    print(pat, len(fs))
    if fs:
        newest = max(fs, key=os.path.getmtime)
        print("  first", os.path.basename(fs[0]), "last", os.path.basename(fs[-1]))
        print("  newest mtime file", os.path.basename(newest), os.path.getmtime(newest))
