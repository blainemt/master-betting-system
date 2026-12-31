#!/usr/bin/env python3
"""GB200-001 refill pass 3 -- single frozen holdout scoring pass.

Verifies frozen_rules.json SHA-256, loads holdout rows once, scores every frozen new
rule. No selection or tuning happens here.
"""
import hashlib
import json
from pathlib import Path
import numpy as np
import pandas as pd

import r3_defs as R
from base_defs import cluster_stats_both

WORK = Path("/workspace/master-betting/research/freebuff_runs/00_FBQ-GB200-001-R3_work")
fpath = WORK / "frozen_rules.json"
sha_now = hashlib.sha256(fpath.read_bytes()).hexdigest()
sha_exp = (WORK / "frozen_rules.sha256").read_text().strip()
assert sha_now == sha_exp, "frozen_rules.json hash mismatch!"
frozen = json.loads(fpath.read_text())

d = R.load_band_rows(include_holdout=True)
disc = d[d.is_holdout == 0].copy()
hold = d[d.is_holdout == 1].copy()
assert disc.placed_date.max() < "2026-12-28"
print("HOLDOUT:", len(hold), "rows,", hold.game_key.nunique(), "games,",
      hold.placed_date.nunique(), "dates:", sorted(hold.placed_date.unique()))


def score_row(spec, rec):
    mh = R.spec_mask(hold, spec)
    g = hold[mh]
    st = cluster_stats_both(g)
    same = bool(np.isfinite(st["edge"]) and np.sign(st["edge"]) == np.sign(rec["edge"]))
    enough = st["n"] >= 10 and st["games"] >= 3
    qualified = bool(rec["bh_pass"] and rec["fold_stable"] and rec.get("deployable", True))
    if rec["n"] < 20:
        verdict = "INCONCLUSIVE"
    elif not qualified:
        verdict = "NOT CONFIRMED"
    elif not enough:
        verdict = "INCONCLUSIVE"
    elif same:
        verdict = "CONFIRMED"
    else:
        verdict = "NOT CONFIRMED"
    # conservative final verdict: a CONFIRMED also needs holdout cluster p < 0.10
    vfinal = verdict
    if verdict == "CONFIRMED":
        hp = st["p2_cons"]
        if not (np.isfinite(hp) and hp < 0.10):
            vfinal = "NOT CONFIRMED"
    return st, same, enough, qualified, verdict, vfinal


out = {
    "study": "GB200-001-R3", "holdout_rows": int(len(hold)),
    "holdout_games": int(hold.game_key.nunique()),
    "holdout_dates": sorted(hold.placed_date.unique()),
    "frozen_sha256": sha_now,
    "baseline_discovery": cluster_stats_both(disc),
    "baseline_holdout": cluster_stats_both(hold),
    "rules": [],
}
for b in [("80-85", 0.80, 0.85), ("85-90", 0.85, 0.90), ("90-95", 0.90, 0.95)]:
    g = hold[(hold.price >= b[1]) & (hold.price < b[2])]
    out[f"holdout_band_{b[0]}"] = cluster_stats_both(g)

for rec in frozen["rules"]:
    spec = rec["spec"]
    if isinstance(spec, str):
        spec = json.loads(spec)
    st, same, enough, qualified, verdict, vfinal = score_row(spec, rec)
    row = {
        "variant_id": rec["variant_id"], "rule": rec["rule"], "family": rec["family"],
        "direction": rec["direction"], "select_reason": rec["select_reason"],
        "discovery_n": rec["n"], "discovery_hit": rec["hit"],
        "discovery_price": rec["price"], "discovery_edge": rec["edge"],
        "discovery_p2_cons": rec["p2_cons"], "bh_pass": rec["bh_pass"],
        "fold_stable": rec["fold_stable"], "fold_same_sign": rec["folds_same_sign"],
        "fold_valid": rec["folds_valid"], "candidate_pass": rec["candidate_pass"],
        "deployable": rec.get("deployable", True),
        "capture_context": rec.get("capture_context", False),
        "artifact_missing_model": rec.get("artifact_missing_model", False),
        "holdout_n": st["n"], "holdout_hits": st["hits"],
        "holdout_hit": round(st["hit"], 4) if np.isfinite(st["hit"]) else None,
        "holdout_price": round(st["price"], 4) if np.isfinite(st["price"]) else None,
        "holdout_edge": round(st["edge"], 4) if np.isfinite(st["edge"]) else None,
        "holdout_games": st["games"], "holdout_dates": st["dates"],
        "holdout_p2": round(st["p2"], 4) if np.isfinite(st["p2"]) else None,
        "holdout_p2_cons": round(st["p2_cons"], 4) if np.isfinite(st["p2_cons"]) else None,
        "holdout_same_sign": same, "qualified": qualified,
        "verdict_direction_rule": verdict, "verdict": vfinal,
    }
    out["rules"].append(row)

(WORK / "holdout_eval_r3.json").write_text(json.dumps(out, indent=1, default=str))
H = pd.DataFrame(out["rules"])
H.to_csv(WORK / "holdout_ledger_r3.csv", index=False)
print("HOLDOUT baseline:", {k_: (round(v, 4) if isinstance(v, float) else v)
                           for k_, v in out["baseline_holdout"].items()})
print("HOLDOUT band baselines:")
for b in ["80-85", "85-90", "90-95"]:
    s = out[f"holdout_band_{b}"]
    print(" ", b, "n", s["n"], "hit", round(s["hit"], 4), "price", round(s["price"], 4),
          "edge", round(s["edge"], 4), "games", s["games"])
cols = ["variant_id", "rule", "discovery_n", "discovery_hit", "discovery_price",
        "discovery_edge", "fold_same_sign", "fold_valid", "bh_pass", "fold_stable",
        "holdout_n", "holdout_games", "holdout_hit", "holdout_price", "holdout_edge",
        "deployable", "verdict"]
print("\nFROZEN RULES HOLDOUT:")
print(H[cols].to_string(index=False))
print("\nVERDICT COUNTS:", H.verdict.value_counts().to_dict())
print("VERDICT COUNTS (deployable only):",
      H[H.deployable].verdict.value_counts().to_dict())
print("VERDICT COUNTS (candidate_pass only):",
      H[H.candidate_pass].verdict.value_counts().to_dict())
print("DIRECTION-RULE VERDICTS:", H.verdict_direction_rule.value_counts().to_dict())
