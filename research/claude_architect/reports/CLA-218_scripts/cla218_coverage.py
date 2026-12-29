#!/usr/bin/env python3
"""CLA-218: re-derive the descriptive numbers quoted in report sections 2.6, 2.7 and 5.4.

Run from the repository root:
    python3 -B research/claude_architect/reports/CLA-218_scripts/cla218_coverage.py
Prints one JSON object. Reads CSV / JSON files only.
"""
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
sys.dont_write_bytecode = True
sys.path.insert(0, str(HERE))
import overthrow_underthrow as ou  # noqa: E402
from cla218_checks import PBP, LEGS  # noqa: E402


def main():
    plays = ou.build_play_table(ou.load_pbp(PBP))
    qbg = ou.qb_game_counts(plays)
    f = ou.asof_features(qbg)
    out = {"aimed": int(len(plays)),
           "buckets": {str(k): int(v) for k, v in plays["bucket"].fillna("missing").value_counts().items()}}
    mix = pd.crosstab(plays["bucket"], plays["touch"], normalize="index") * 100
    out["class_mix_pct"] = {b: {c: round(float(mix.loc[b, c]), 1) for c in mix.columns} for b in mix.index}
    has = f[f["dir_deep"].notna()]
    out["team_games"] = int(len(f))
    out["with_twin"] = int(len(has))
    out["no_twin_by_season"] = {int(s): [int(g["dir_deep"].isna().sum()), int(len(g))]
                                for s, g in f.groupby("season")}
    out["window"] = {"mean_att": round(float(has["natt"].mean()), 1),
                     "mean_deep": round(float(has["a_deep"].mean()), 1),
                     "min_deep": int(has["a_deep"].min()), "max_deep": int(has["a_deep"].max())}
    out["twin_stats"] = {
        "ou_deep": [round(float(has["ou_deep"].mean()), 3), round(float(has["ou_deep"].std()), 3)],
        "ur_deep": [round(float(has["ur_deep"].mean()), 3), round(float(has["ur_deep"].std()), 3)],
        "r_ou_ur": round(float(np.corrcoef(has["ou_deep"], has["ur_deep"])[0, 1]), 2),
        "sd_dir_deep": round(float(has["dir_deep"].std()), 3),
        "sd_dir_all": round(float(has["dir_all"].std()), 3),
        "r_dir_deep_all": round(float(np.corrcoef(has["dir_deep"], has["dir_all"])[0, 1]), 2)}
    e = f[f["expected_qb_id"].notna()]
    out["expected_is_primary"] = {"all": [int((e["expected_qb_id"] == e["actual_qb_id"]).sum()), int(len(e))],
                                  "with_twin": [int((has["expected_qb_id"] == has["actual_qb_id"]).sum()),
                                                int(len(has))]}
    first = None
    for t in sorted(f["t"].unique()):
        if ou.expanding_flag_cuts(f, int(t))[0] is not None:
            first = int(t)
            break
    out["first_flag_week_code"] = first
    legs = ou.load_cla128_legs(LEGS)
    m = legs.merge(f, on=["game_id", "team"], how="inner", suffixes=("", "_f"))
    out["folds"] = {}
    out["by_test_season"] = {}
    for ft in ("dir_deep", "ur_deep"):
        rw = ou.walk_forward(m, ft)
        d = (rw["y"] - rw["pf"]) ** 2 - (rw["y"] - rw["pc"]) ** 2
        out["folds"][ft] = {int(s): round(float(v), 5) for s, v in d.groupby(rw["s"]).mean().items()}
        if ft == "dir_deep":
            out["by_test_season"] = {int(s): int(n) for s, n in rw.groupby("s").size().items()}
            edges = [0, 0.85, 0.90, 0.93, 0.96, 0.98, 1.01]
            rel = {}
            for col in ("pc", "pf"):
                b = pd.cut(rw[col], edges, right=False)
                g = rw.groupby(b, observed=True)
                rel[col] = [[str(k), int(len(x)), round(float(x[col].mean()) * 100, 2),
                             round(float(x["y"].mean()) * 100, 2)] for k, x in g]
            out["reliability"] = rel
    print(json.dumps(out, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
