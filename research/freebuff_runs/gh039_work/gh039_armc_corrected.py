#!/usr/bin/env python3
"""GH-039 corrected Arm C (local, lightweight): per-SIDE coverage residuals.

The worker v2 Arm C pooled YES+NO main legs. For each player-game the YES/NO
pair residuals sum to (1 - po - pu) = -total overround (deterministic given
asks), so pooled residual CIs are degenerately narrow and uninterpretable as
mispricing evidence. This script recomputes Arm C per side from the saved
walk-forward OOS parquet (no refitting) and supersedes the pooled version.

Reads: gh039_oos.parquet (Agent37 output). Writes armc_corrected.json.
"""
import json
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path("/workspace/master-betting/research/freebuff_runs/gh039_work")
OOS = HERE / "agent37_out4/000/output/gh039_oos.parquet"
OUT = HERE / "armc_corrected.json"
R = 1000


def boot_ci(sub, col, seed):
    if sub.empty or sub["date"].nunique() < 3:
        return None
    u, inv = np.unique(sub["date"].astype(str).to_numpy(), return_inverse=True)
    k = len(u)
    s = np.bincount(inv, weights=sub[col].to_numpy(dtype=np.float64), minlength=k)
    nn = np.bincount(inv, minlength=k).astype(np.float64)
    rng = np.random.default_rng(seed)
    stats = np.empty(R)
    for _ in range(R):
        pick = rng.integers(0, k, k)
        stats[_] = s[pick].sum() / nn[pick].sum()
    lo, hi = np.percentile(stats, [2.5, 97.5])
    p = min(1.0, 2 * min(float(np.mean(stats <= 0)), float(np.mean(stats >= 0))))
    return {"ci95": [float(lo), float(hi)], "p_value": float(max(p, 1.0 / (R + 1)))}


def main():
    oos = pd.read_parquet(OOS)
    oos["fair_side"] = np.where(oos["side"] == "YES", oos["fair"], 1.0 - oos["fair"])
    oos["haircut"] = oos["ask"] - oos["fair_side"]
    oos["resid"] = oos["hit"] - oos["ask"]
    buckets = [("0", 0, 1), ("1", 1, 2), ("2", 2, 3), ("3-4", 3, 5), ("5-6", 5, 7), ("7+", 7, 10 ** 9)]
    out = {"note": "Per-side residuals (hit-ask) by odds_hist exact-line close coverage "
                   "(distinct books in final 6h pre-tip). Supersedes worker-v2 pooled "
                   "Arm C: YES/NO pair residuals sum to -overround (deterministic).",
           "boot_reps": R, "by_side": {}}
    for side in ["YES", "NO"]:
        s = oos[oos["side"] == side]
        cells = {}
        for lab, lo, hi in buckets:
            sub = s[(s["n_books_close"] >= lo) & (s["n_books_close"] < hi)]
            if sub.empty:
                cells[lab] = {"n": 0}
                continue
            bc = boot_ci(sub, "resid", seed=390039 + hash((side, lab)) % 10 ** 6)
            cells[lab] = {"n": int(len(sub)), "n_dates": int(sub["date"].nunique()),
                          "mean_resid": float(sub["resid"].mean()),
                          "resid_ci95": bc["ci95"] if bc else None,
                          "resid_p_value": bc["p_value"] if bc else None,
                          "mean_haircut": float(sub["haircut"].mean()),
                          "ask_mean": float(sub["ask"].mean()),
                          "hit_rate": float(sub["hit"].mean())}
        hi_s, lo_s = s[s["n_books_close"] >= 5], s[s["n_books_close"] <= 2]
        out["by_side"][side] = {
            "buckets": cells,
            "hi_ge5": {"n": int(len(hi_s)), "mean_resid": float(hi_s["resid"].mean())},
            "lo_le2": {"n": int(len(lo_s)), "mean_resid": float(lo_s["resid"].mean())},
            "hi_minus_lo_resid_diff": float(hi_s["resid"].mean() - lo_s["resid"].mean())}
    OUT.write_text(json.dumps(out, indent=2))
    print(f"wrote {OUT} ({OUT.stat().st_size/1024:.1f} KB)")


if __name__ == "__main__":
    main()
