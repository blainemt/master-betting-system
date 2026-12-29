#!/usr/bin/env python3
"""FBQ-286 step 3: render markdown report and 5-line summary from JSON (no new statistics)."""
import json
import os
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(os.path.dirname(os.path.abspath(__file__)))
J = HERE / "fbq286_fatigue_travel_altitude_favorite_underdog_environment_regimes.json"
MD = HERE / "fbq286_fatigue_travel_altitude_favorite_underdog_environment_regimes.md"
SUMMARY = HERE / "fbq286_work" / "summary_5line.txt"

r = json.load(open(J))
cells = pd.DataFrame(r["cells"])
bp = pd.DataFrame(r["band_pooled"])


def f(v, d=2, pct=False):
    if v is None or (isinstance(v, float) and not np.isfinite(v)):
        return "NA"
    if pct:
        return f"{100 * v:+.{d}f}%"
    return f"{v:+.{d}f}"


def ci(c, d=2, pct=False):
    if not c or c[0] is None:
        return "NA"
    return f"[{f(c[0], d, pct)}, {f(c[1], d, pct)}]"


L = []
A = L.append
A("# FBQ-286 — Physical environment & script regimes across NBA, NHL and NFL mid-band/tail props\n")
A(f"**Verdict: {r['verdict']}** (generated {r['generated_utc']}).\n")
A("Research only. No SQLite/database was opened. Inputs were the verified derived parquet files in "
  "`research/freebuff_runs/`. No bets, no trading APIs, no live records modified, no secrets read, no git push.\n")

A("## Bottom line\n")
A("- **EDGE gate not met.** No sport × environment-regime × band cell has positive post-fee taker ROI with a "
  "date- and game-clustered 95% CI above zero and BH q ≤ 0.05 in both F1 and F2. All estimable NBA "
  "high-tail-NO and mid-band cells have negative taker ROI in F1 and F2.")
A("- **DEPLOYABLE FIX gate not met against the market-only baseline.** When the market-only baseline is a "
  "logistic recalibration of `logit(fair)` fitted on training seasons, the environment model does not cut "
  "OOS log-loss and Brier in both folds (BH q ≤ 0.05): 2 cells pass in F1 only (NBA mid-band heavy underdog; "
  "NHL mid-band heavy favorite), and 0 cells pass in F2.")
A("- **Against the raw frozen market prior** (no recalibration), 3 NBA high-tail-NO cells pass both folds "
  "(`games_in_4d_ge3`, `neutral_script`, `rest_disadv`) with tiny log-loss gains (~0.0024–0.0045) and Brier "
  "gains (~0.0003–0.0007). This is a general high-tail-NO calibration bias (market mean 0.923 vs hit rate 0.902), "
  "not environment-specific signal: a market-only recalibration absorbs it and the environment terms add nothing.")
A("- **NO EDGE condition met**: books already fully price these physical/script regimes across the tested "
  "NBA/NHL/NFL bands; no regime yields tradeable post-fee taker edge.\n")

A("## Data and fixed split\n")
d = r["data"]
A(f"- Panel: **{d['panel_rows']:,}** legs (NBA/NHL/NFL; NCAAB excluded). Rows by sport and season:")
A("")
A("| sport | season | rows |")
A("|---|---|---:|")
for k, v in d["rows_by_sport_season"].items():
    sp, se = k.split("|")
    A(f"| {sp} | {se} | {v:,} |")
A("")
A("| sport | season | band | rows |")
A("|---|---|---|---:|")
for k, v in d["rows_by_sport_season_band"].items():
    sp, se, bd = k.split("|")
    A(f"| {sp} | {se} | {bd} | {v:,} |")
A("")
A(f"- Band rule: {d['band_rule']}.")
A("- Fixed walk-forward folds: F1 train 2023-24 → test 2024-25; F2 train 2023-24..2024-25 → test 2025-26; "
  "F3 zero-refit Dec 2026 (F2 model applied, no refit). Nov 28-29 excluded in every season. "
  "All fold checks show chronological order and **0 gid overlap**:")
A("")
A("| fold | sport | train n | test n | train max date | test min date | overlap |")
A("|---|---|---:|---:|---|---|---:|")
for k, v in r["split_checks"].items():
    fn, sp = k.split("|")
    A(f"| {fn} | {sp} | {v['train_n']:,} | {v['test_n']:,} | {v['train_max_date'][:10]} | "
      f"{v['test_min_date'][:10]} | {v['gid_overlap']} |")
A("")

A("## Environment regimes (strictly pregame)\n")
A("Computed from historical game dates, team venue locations and pregame market/total data only:")
A("")
for k, v in r["regimes"].items():
    A(f"- `{k}`: {v}.")
A("")
A("- Schedule features (`is_b2b`, `games_in_4d_ge3`, `rest_diff`) are built from each team's game dates "
  "(prior games only; current game counted for 3-in-4). `is_road_b2b = is_b2b & away`. "
  "`altitude_venue` = home team in {DEN, UTAH} (NBA), {COL, UTA} (NHL), {DEN} (NFL). "
  "`tz_east_ge2` = away game and venue timezone minus team home timezone ≥ 2 hours east.")
A("- Favorite script: NBA uses pregame `spread_proxy_home` converted to team spread (negative = favored); "
  "NFL uses pregame `team_spread`; NHL uses pregame close moneyline win probability as a proxy "
  "(≥ 0.65 heavy favorite, ≤ 0.35 heavy underdog, 0.45–0.55 neutral) because no pregame NHL spread is in the panel.\n")

A("## Models\n")
b = r["baselines"]
A(f"- **A (frozen market prior):** {b['A_frozen_market_prior']}.")
A(f"- **B (market-only baseline, primary gate):** {b['B_market_only']}.")
A(f"- **C (environment model):** {b['C_environment']}.")
A("- Every model is fitted per sport on training seasons only. C vs B isolates environment features beyond "
  "market-only recalibration. Multiplicity: BH and Holm within each fold across all eligible "
  "sport × regime × band cells (F1 29 eligible cells, F2 27, F3 0). Bootstrap B=1000 over date and gid clusters; "
  "p-values use the larger of date/gid one-sided p-values. Exact Kalshi taker fee "
  "`ceil(0.07·p·(1−p)·100)/100` per one-contract ROI; maker stress fee `ceil(0.0175·p·(1−p)·100)/100` reported for reference.\n")

A("## Calibration and ROI by sport × band (pooled over regimes)\n")
A("| fold | sport | band | n | frozen log-loss | market log-loss | env log-loss | ΔLL vs market | ΔBrier vs market | taker ROI |")
A("|---|---|---|---:|---:|---:|---:|---:|---:|---:|")
for _, x in bp.iterrows():
    A(f"| {x.fold} | {x.sport} | {x.band} | {int(x.n):,} | {x.frozen_log_loss:.5f} | {x.market_log_loss:.5f} | "
      f"{x.env_log_loss:.5f} | {f(x.delta_log_loss_vs_market, 5)} | {f(x.delta_brier_vs_market, 5)} | "
      f"{f(x.taker_roi, 2, True)} |")
A("")
A("Pooled deltas vs the market-only baseline are essentially zero in both F1 and F2. The only positive "
  "pooled ΔLL-vs-market is NHL mid-band F2 (+0.00013) with n=5,682. High-tail-NO taker ROI is about −3.0%/bet "
  "and mid-band taker ROI about −6.6% (NBA), −9.6% (NHL), −9.5% (NFL) in both folds.\n")

A("## Environment-model cells vs market-only baseline\n")
for fn in ["F1", "F2"]:
    x = cells[(cells.fold == fn) & cells.eligible]
    sig = x[x.q_bh_ll_market <= 0.05]
    A(f"- **{fn}:** {len(x)} eligible cells tested; {len(sig)} with BH q ≤ 0.05 for log-loss improvement vs market-only baseline.")
    for _, z in sig.iterrows():
        A(f"  - {z.sport} {z.band} {z.regime}: n={int(z.n):,}, ΔLL vs market {f(z.delta_log_loss_vs_market, 5)} "
          f"(CI {ci(z.delta_log_loss_vs_market_ci_date, 5)}), ΔBrier {f(z.delta_brier_vs_market, 5)}, "
          f"q_bh_ll={z.q_bh_ll_market:.4f}, taker ROI {f(z.taker_roi, 2, True)}.")
A("")
A("The two F1 pass cells do not replicate in F2, so the two-fold DEPLOYABLE FIX gate is not met.\n")

A("## Regime-cell taker ROI (F1 and F2)\n")
A("| fold | sport | band | regime | n | mean fair | hit rate | taker ROI | date 95% CI | gid 95% CI | BH q |")
A("|---|---|---|---|---:|---:|---:|---:|---|---|---:|")
for fn in ["F1", "F2"]:
    x = cells[(cells.fold == fn) & cells.eligible].sort_values("taker_roi", ascending=False)
    for _, z in x.head(6).iterrows():
        A(f"| {z.fold} | {z.sport} | {z.band} | {z.regime} | {int(z.n):,} | {z.mean_fair:.4f} | {z.hit_rate:.4f} | "
          f"{f(z.taker_roi, 2, True)} | {ci(z.taker_roi_ci_date, 2, True)} | {ci(z.taker_roi_ci_gid, 2, True)} | "
          f"{z.q_bh_roi:.3f} |")
A("")
A("- No eligible cell has a positive taker ROI CI in both folds. Every positive-ROI cell in the panel has "
  "n < 50 (NHL/NFL tail cells with 1–9 legs) or is an F3 cell with small n and wide CIs; none is eligible.")
A("- Positive-ROI edge bets from the environment model (`p_env > ask + fee`) also fail to produce a durable "
  "trade: high-tail and mid-band cells are dominated by negative ROI and never survive clustered CIs in both folds.\n")

A("## F3 zero-refit Dec 2026 check\n")
f3 = cells[cells.fold == "F3"]
A(f"- F3 Dec 2026 rows: NBA high-tail-NO n={int(bp[(bp.fold=='F3')&(bp.sport=='NBA')&(bp.band=='high_tail_NO')].n.iloc[0]):,}, "
  f"NBA mid-band n={int(bp[(bp.fold=='F3')&(bp.sport=='NBA')&(bp.band=='mid_band')].n.iloc[0]):,}, "
  f"NHL high-tail-NO n={int(bp[(bp.fold=='F3')&(bp.sport=='NHL')&(bp.band=='high_tail_NO')].n.iloc[0]):,}, "
  f"NHL mid-band n={int(bp[(bp.fold=='F3')&(bp.sport=='NHL')&(bp.band=='mid_band')].n.iloc[0]):,}. NFL has no Dec 2026 forward legs.")
A("- Zero-refit (F2 model) pooled ΔLL vs market-only baseline: NBA high-tail −0.00032, NBA mid −0.00004, "
  "NHL high-tail −0.00088, NHL mid +0.00073; taker ROI NBA high-tail −2.38%, NBA mid +3.52% (n=235), "
  "NHL high-tail −2.61%, NHL mid +9.26% (n=29). All F3 regime cells have n_dates < 10 / n < 50, so none are "
  "eligible for BH inference; F3 is a secondary sanity check only. No F3 cell has a positive CI-supported edge.\n")

A("## Gates and verdict\n")
g = r["gates"]
A(f"- **EDGE:** met = {g['EDGE']['met']}. Candidates passing two folds: {len(g['EDGE']['candidates_passing'])}.")
A(f"- **DEPLOYABLE FIX:** met = {g['DEPLOYABLE FIX']['met']} against market-only baseline B. "
  f"Cells passing both log-loss and Brier vs B in both folds: {len(g['DEPLOYABLE FIX']['candidates_passing_vs_market_baseline_both_ll_brier'])}. "
  f"Cells passing vs raw frozen prior A (not the primary market-only baseline): {len(g['DEPLOYABLE FIX']['candidates_passing_vs_frozen_prior_both_ll_brier'])} "
  "(NBA high-tail-NO `games_in_4d_ge3`, `neutral_script`, `rest_disadv`; gains are tail recalibration, absorbed by market-only recalibration and not accompanied by positive ROI).")
A("- **NO EDGE:** met. No regime has persistent post-fee taker ROI, and environment features do not add "
  "calibration beyond a market-only recalibration in both folds.")
A(f"- **Verdict: {r['verdict']}.**\n")

A("## Limitations\n")
for x in r["limitations"]:
    A(f"- {x}")
A("")

A("## Artifacts\n")
A("- `fbq286_build_panel.py` — causal schedule/venue/travel/script feature build (read-only parquet inputs).")
A("- `fbq286_analysis.py` — walk-forward models, clustered bootstraps (B=1000), BH/Holm, ROI gates, F3 zero-refit.")
A("- `fbq286_report.py` — renders this Markdown and the 5-line summary from the JSON.")
A("- `fbq286_fatigue_travel_altitude_favorite_underdog_environment_regimes.json` — all metrics, cells, CIs, multiplicity.")
A("- Intermediate `fbq286_work/panel.parquet` and prediction dumps were deleted after evaluation per disk hygiene; "
  "no raw prediction CSV/parquet dumps remain.\n")

MD.write_text("\n".join(L) + "\n")

# 5-line verified summary
bp_f1 = bp[(bp.fold == "F1")]
bp_f2 = bp[(bp.fold == "F2")]
c_f1 = cells[(cells.fold == "F1") & cells.eligible]
c_f2 = cells[(cells.fold == "F2") & cells.eligible]
lines = [
    f"1. **OOS metric:** FBQ-286 panel {d['panel_rows']:,} NBA/NHL/NFL legs; F1/F2 eligible sport×regime×band cells "
    f"{len(c_f1)}/{len(c_f2)}; high-tail-NO taker ROI F1/F2 NBA {f(bp_f1[(bp_f1.sport=='NBA')&(bp_f1.band=='high_tail_NO')].taker_roi.iloc[0],2,True)}/"
    f"{f(bp_f2[(bp_f2.sport=='NBA')&(bp_f2.band=='high_tail_NO')].taker_roi.iloc[0],2,True)}, mid-band F1/F2 NBA "
    f"{f(bp_f1[(bp_f1.sport=='NBA')&(bp_f1.band=='mid_band')].taker_roi.iloc[0],2,True)}/{f(bp_f2[(bp_f2.sport=='NBA')&(bp_f2.band=='mid_band')].taker_roi.iloc[0],2,True)}; "
    f"positive post-fee ROI cells with BH q<=0.05: F1 0, F2 0.",
    f"2. **95% CI / multiplicity:** B=1000 date- and gid-clustered bootstraps; BH+Holm over all eligible cells per fold; "
    f"best eligible F1 high-tail-NO NBA cell ({c_f1[c_f1.band=='high_tail_NO'].sort_values('taker_roi',ascending=False).iloc[0].regime}) ROI "
    f"{f(c_f1[c_f1.band=='high_tail_NO'].sort_values('taker_roi',ascending=False).iloc[0].taker_roi,2,True)} "
    f"CI {ci(c_f1[c_f1.band=='high_tail_NO'].sort_values('taker_roi',ascending=False).iloc[0].taker_roi_ci_date,2,True)}; "
    f"env-model vs market-only baseline log-loss/Brier BH-significant cells F1 {len(c_f1[c_f1.q_bh_ll_market<=0.05])}, F2 {len(c_f2[c_f2.q_bh_ll_market<=0.05])}.",
    f"3. **Mechanism:** high-tail-NO market mean fair 0.923 vs hit rate 0.902 (general tail overpricing); vs raw frozen prior "
    f"3 NBA high-tail-NO cells pass both folds (ΔLL 0.0024-0.0045) but vs market-only recalibration this vanishes "
    f"(pooled ΔLL vs market F1/F2 NBA high-tail {f(bp_f1[(bp_f1.sport=='NBA')&(bp_f1.band=='high_tail_NO')].delta_log_loss_vs_market.iloc[0],5)}/"
    f"{f(bp_f2[(bp_f2.sport=='NBA')&(bp_f2.band=='high_tail_NO')].delta_log_loss_vs_market.iloc[0],5)}); "
    f"no environment regime adds durable calibration beyond market recalibration.",
    f"4. **Verdict:** **{r['verdict']}**; EDGE=False, DEPLOYABLE_FIX=False (vs market-only baseline), "
    f"NO EDGE condition met; F3 Dec 2026 zero-refit sanity only (NBA high-tail ROI -2.38%, no eligible F3 cells, no positive CI edge).",
    "5. **Artifacts:** `fbq286_build_panel.py`, `fbq286_analysis.py`, `fbq286_report.py`, `.json`, `.md`; "
    "read-only parquet inputs only, no SQLite, no bets/APIs/secrets, intermediate panel/prediction dumps deleted, no git commit or push.",
]
SUMMARY.write_text("\n".join(lines) + "\n")
print(MD, J, SUMMARY)
print("\n".join(lines))
