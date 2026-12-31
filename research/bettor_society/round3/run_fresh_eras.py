#!/usr/bin/env python3
"""GB-210 Round 3: fresh-era confirmatory walk-forward for preregistered candidates.
Reuses evolve_society_r2_gpu.run_hybrid_society unchanged, restricted to eras that Round 2 never scored as test eras.
Checkpoint: each candidate writes its own oos parquet + json; completed candidates are skipped on rerun.
"""
import json, sys, time
from pathlib import Path
import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
import evolve_society_r2_gpu as eng

BS = HERE.parent
OUT = HERE / "out"
OUT.mkdir(parents=True, exist_ok=True)
HOLDOUT = pd.Timestamp("2026-12-28")

JOBS = {
    # name: (dataset, manifest, fresh test eras, restrict eras <=)
    "NBA_PROP_3PM_HYBRID": (BS / "data/NBA_PROP_3PM.parquet", BS / "data/manifest.json", "NBA_PROP_3PM", [20240, 20241], 20241),
    "NBA_PROP_AST_HYBRID": (BS / "data/NBA_PROP_AST.parquet", BS / "data/manifest.json", "NBA_PROP_AST", [20240, 20241], 20241),
    "NCAAB_SPREAD_R2_MONTHLY": (BS / "data_r2/NCAAB_SPREAD_R2.parquet", BS / "data_r2/manifest_r2.json", "NCAAB_SPREAD_R2", None, 4049),
}

def main():
    only = sys.argv[1:] or list(JOBS)
    for name in only:
        path, man, key, fresh, max_era = JOBS[name]
        ck = OUT / f"fresh_{name}.json"
        if ck.exists() and (OUT / f"oos_{name}.parquet").exists():
            print(f"[SKIP checkpoint] {name}", flush=True)
            continue
        df = pd.read_parquet(path)
        df["game_date"] = pd.to_datetime(df["game_date"])
        assert df["game_date"].max() < HOLDOUT, "holdout violation"
        meta = json.load(open(man))[key]
        df = df[df["era"] <= max_era].copy()
        if name.endswith("MONTHLY"):
            df["era"] = (df["game_date"].dt.year * 100 + df["game_date"].dt.month).astype(int)
        t0 = time.time()
        res = eng.run_hybrid_society(name, df, meta["features"], meta["sport"], meta["market"], OUT)
        src = OUT / f"oos_{name}.parquet"
        oos = pd.read_parquet(src)
        fresh_eras = fresh if fresh is not None else sorted(int(e) for e in oos["era"].unique())
        json.dump({"name": name, "fresh_test_eras": fresh_eras, "all_test_eras": sorted(int(e) for e in oos["era"].unique()),
                   "engine_result": res, "elapsed_sec": time.time() - t0}, open(ck, "w"), indent=2, default=str)
        print(f"[CHECKPOINT] {name} done in {time.time()-t0:.1f}s; fresh eras {fresh_eras}", flush=True)

if __name__ == "__main__":
    main()
