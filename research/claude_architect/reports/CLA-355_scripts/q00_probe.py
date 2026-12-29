"""CLA-355 q00: which readers import, and what umpire-related inputs exist. Read-only. No SQLite is opened."""
import importlib
import json
import os
import sys

for m in ("pyarrow", "pyarrow.parquet", "duckdb", "pandas", "numpy", "scipy", "zstandard"):
    try:
        mod = importlib.import_module(m)
        print("OK  ", m, getattr(mod, "__version__", ""))
    except Exception as e:  # noqa
        print("MISS", m, type(e).__name__)

ROOT = "/workspace/master-betting/research"
for d in (
    "freebuff_runs/fbq529_work",
    "freebuff_runs/fbq822_work",
    "freebuff_runs/fbq822_work/audit_inputs",
    "freebuff_runs/fbq529_work/sc_agg",
    "claude_architect/reports/CLA-096_scripts",
    "claude_architect/reports/CLA-258_scripts/out",
    "claude_architect/reports/CLA-255_scripts",
):
    p = os.path.join(ROOT, d)
    print("\n##", d)
    if not os.path.isdir(p):
        print("   (missing)")
        continue
    for f in sorted(os.listdir(p))[:80]:
        fp = os.path.join(p, f)
        print("  ", f, "DIR" if os.path.isdir(fp) else os.path.getsize(fp))

import pandas as pd  # noqa: E402

for rel in (
    "freebuff_runs/fbq529_work/games_2026.parquet",
    "freebuff_runs/fbq529_work/games_2023.parquet",
    "freebuff_runs/fbq822_work/takes_2026.parquet",
    "freebuff_runs/fbq529_work/sc_agg/ug_2026.parquet",
    "freebuff_runs/fbq529_work/sc_agg/pg_2026.parquet",
):
    fp = os.path.join(ROOT, rel)
    if not os.path.exists(fp):
        print("\nMISSING", rel)
        continue
    try:
        df = pd.read_parquet(fp)
        print("\n==", rel, df.shape)
        print(list(df.columns))
        print(df.head(2).T.to_string())
    except Exception as e:  # noqa
        print("\nERR", rel, type(e).__name__, e)

for rel in (
    "claude_architect/reports/CLA-350_scripts/legs350.jsonl",
    "claude_architect/reports/CLA-260_scripts/shadow_ump_legs_replay2026.jsonl",
    "claude_architect/reports/CLA-351_scripts/starters351.jsonl",
    "claude_architect/reports/CLA-289_scripts/legs2026.jsonl",
):
    fp = os.path.join(ROOT, rel)
    if not os.path.exists(fp):
        print("\nMISSING", rel)
        continue
    with open(fp) as f:
        first = f.readline()
        n = 1 + sum(1 for _ in f)
    print("\n==", rel, n, "rows")
    print(json.dumps(json.loads(first), indent=None)[:1500])
print(sys.version)
