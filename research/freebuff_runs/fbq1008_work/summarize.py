"""FBQ-1008 summarizer: turn metrics_raw.json into compact final metrics JSON and tables."""
import json, os, sys
import numpy as np

WORK = os.path.dirname(os.path.abspath(__file__))
raw_path = os.path.join(WORK, "metrics_raw.json")
raw = json.load(open(raw_path))

# compact fold tables
fold_rows = []
for key, fr in raw["folds"].items():
    for kind, m in fr.get("models", {}).items():
        row = {"stat": fr["stat"], "fold": fr["fold"], "model": kind, "n": m["n"],
               "brier": m["brier"], "brier_market": m["brier_market"], "d_brier": m["d_brier"],
               "logloss": m["logloss"], "logloss_market": m["logloss_market"],
               "d_logloss": m["d_logloss"], "p_brier": m["p_brier"], "p_logloss": m["p_logloss"],
               "ci_brier_game": m["ci_brier_game"], "ci_brier_date": m["ci_brier_date"],
               "ci_ll_game": m["ci_ll_game"], "ci_ll_date": m["ci_ll_date"],
               "main_line": m["main_line"]}
        fold_rows.append(row)

# primary comparison: two-part (zinb) vs single (nb2) vs market, by stat/fold
primary = []
for r in fold_rows:
    primary.append(r)

roi_rows = []
for key, v in raw["roi"].items():
    if v.get("n_bets", 0) > 0:
        roi_rows.append({"cell": key, **{k: v[k] for k in ["n_bets", "roi", "n_dates", "n_games", "win_rate", "mean_cost"]},
                         "ci_game": v.get("ci_game"), "ci_date": v.get("ci_date"),
                         "placebo": v.get("placebo")})

mult = raw["multiplicity"]
summary = {
    "study_id": "FBQ-1008",
    "fold_rows": fold_rows,
    "roi_rows": roi_rows,
    "multiplicity": {"n_tests": mult["n_tests"], "min_bh": mult["min_bh"], "min_holm": mult["min_holm"],
                     "bh_pass_005": mult["bh_pass_005"], "holm_pass_005": mult["holm_pass_005"]},
    "runs": raw["runs"],
    "candidate_summary": raw["candidate_summary"],
    "discovery_candidates": raw["discovery_candidates"],
    "elapsed_sec": raw.get("elapsed_sec"),
}
with open(os.path.join(WORK, "summary_compact.json"), "w") as f:
    json.dump(summary, f, indent=2, default=str)

print("=== FOLD TABLE (d_brier, d_logloss vs market; negative = better than market) ===")
for r in fold_rows:
    print(f"{r['stat']:6s} {r['fold']:11s} {r['model']:8s} n={r['n']:5d} "
          f"brier={r['brier']:.4f} mkt={r['brier_market']:.4f} d={r['d_brier']:+.4f} p={r['p_brier']:.3g} | "
          f"ll={r['logloss']:.4f} mkt={r['logloss_market']:.4f} d={r['d_logloss']:+.4f} p={r['p_logloss']:.3g}")
print("=== ROI CELLS ===")
for r in roi_rows:
    pl = r.get("placebo") or {}
    print(f"{r['cell']:32s} n={r['n_bets']:4d} dates={r['n_dates']:3d} roi={r['roi']:+.4f} "
          f"ci_game={r['ci_game']} ci_date={r['ci_date']} placebo_p={pl.get('p_placebo_ge')}")
print("=== MULTIPLICITY ===")
print("n_tests", mult["n_tests"], "min_bh", mult["min_bh"], "min_holm", mult["min_holm"])
print("bh pass", mult["bh_pass_005"][:20], "holm pass", mult["holm_pass_005"][:20])
print("=== TOP CANDIDATE SIGNAL ===")
cs = sorted(raw["candidate_summary"], key=lambda x: x["sign_p"])
for x in cs[:12]:
    print(x)
