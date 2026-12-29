#!/usr/bin/env python3
import importlib.util
import json
from pathlib import Path

root = Path("/workspace/master-betting/research/freebuff_runs/fbq_ac1228_4_work/inputs")
spec = importlib.util.spec_from_file_location("maker_fill_simulator", root / "maker_fill_simulator.py")
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)
df = mod.standardize_shadow_cache(root / "shadow_sim.parquet")
out = {
    "source": "fbq404_work/shadow_sim.parquet",
    "n_rows": int(len(df)),
    "n_nhl": int((df["sport"].astype(str).str.upper() == "NHL").sum()),
    "series": sorted(df["series"].astype(str).unique().tolist()),
    "cells": {},
}
nhl = df[df["sport"].astype(str).str.upper() == "NHL"].copy()
for variant, limit, fill in [("bid", "L_bid", "fill_bid"), ("bid1c", "L_1c", "fill_1c")]:
    if len(nhl):
        out["cells"][variant] = mod.cell_stats(nhl, limit, fill, B=1000, seed=12284)
Path("/workspace/master-betting/research/freebuff_runs/fbq_ac1228_4_work/outputs/maker_check.json").write_text(json.dumps(out, indent=2))
print(json.dumps(out, indent=2))
