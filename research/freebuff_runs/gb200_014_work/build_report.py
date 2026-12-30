#!/usr/bin/env python3
"""Build GB200-014 lane report from frozen discovery/holdout JSONs (research only)."""
import json
from pathlib import Path
import pandas as pd

W = Path("/workspace/master-betting/research/freebuff_runs/gb200_014_work")
TARGET = Path("/workspace/master-betting/research/gb200_zero_miss/lane_reports/GB200-014.md")

if TARGET.exists():
    raise SystemExit(f"NO-OVERWRITE GUARD: {TARGET} already exists; not overwriting")

S = json.loads((W / "discovery_summary.json").read_text())
H = json.loads((W / "holdout_eval.json").read_text())
L = pd.read_csv(W / "variant_ledger.csv")
rows = pd.DataFrame(H["rules"])
base_rd = S["baselines"]["real_distinct_discovery"]
base_k = S["baselines"]["kalshi_universe_nhl"]
base_fs = S["baselines"]["historical_fs_nhl"]
hold_base = H["holdout_universe"]["baseline"]
mt = S["multiple_testing"]

def pct(x, nd=1):
    if x is None or (isinstance(x, float) and pd.isna(x)):
        return "—"
    return f"{100*x:.{nd}f}%"

def edge_c(x):
    if x is None or (isinstance(x, float) and pd.isna(x)):
        return "—"
    return f"{100*x:+.2f}c"

def fold_str(r):
    return f"{int(r['folds_same_sign'])}/{int(r['folds_tested'])} {'stable' if r['fold_stable'] else 'unstable'}"

def ledger_row(universe, rule):
    sub = L[(L.universe == universe) & (L.rule == rule)]
    return None if sub.empty else sub.iloc[0]

lines = []
lines.append("# GB200-014 — NHL sub-markets (F_submarkets): obscure props, wide-spread/low-liquidity, early vs late lines")
lines.append("")
lines.append("**Lane:** F_submarkets (NHL only) · **Date:** 2026-12-29/30 · **Research only — no bets, no orders, no live changes.**")
lines.append("")
lines.append("## Summary")
lines.append("")
lines.append(f"- **Universe:** NHL only, never pooled. Price band `0.80 <= price <= 0.95` (inclusive) on distinct real Kalshi ticket legs. **Discovery** (`is_holdout == 0`, 2026-10-28..2026-12-27): **{base_rd['n']:,} legs, {base_rd['games']} games, {base_rd['dates']} dates**; hit **{pct(base_rd['hit'])}** vs mean price **{pct(base_rd['price'])}** (edge {edge_c(base_rd['edge'])}, game-cluster score p={base_rd['p_two_sided']:.3f}). **Holdout** (`is_holdout == 1`, 2026-12-28 and 2026-12-29): **{hold_base['n']} legs, {hold_base['games']} games, 2 dates**; hit **{pct(hold_base['hit'])}** vs price **{pct(hold_base['price'])}** (edge {edge_c(hold_base['edge'])}, p={hold_base['p_two_sided']:.3f}). Holdout has **zero player-prop legs** (spread 16, team_total 19, total 9), so every prop rule is holdout-INCONCLUSIVE.")
lines.append(f"- **Variant count:** **{S['variant_count_total']} unique discovery/supporting variants logged** = **{S['variant_count_by_universe']['real_distinct_discovery']}** real-ticket discovery cells + **{S['variant_count_by_universe']['kalshi_universe_nhl']}** Kalshi 85–95c NHL pregame-universe cells + **{S['variant_count_by_universe']['historical_fs_nhl']}** historical real-vig `fs_parlay_legs` NHL cells. **{S['variant_count_frozen']} frozen rules** were scored once on holdout after freezing.")
lines.append(f"- **Multiple testing (BH q=0.10 / Bonferroni 0.05):** **0 of {S['variant_count_by_universe']['real_distinct_discovery']}** real-ticket discovery variants pass BH or Bonferroni (smallest p={L[L.universe=='real_distinct_discovery'].p_two_sided.min():.4f}; per-universe BH threshold at rank 1 = {0.10/S['variant_count_by_universe']['real_distinct_discovery']:.5f}). **0 of {S['variant_count_by_universe']['kalshi_universe_nhl']}** Kalshi-universe variants pass BH or Bonferroni (smallest p={L[L.universe=='kalshi_universe_nhl'].p_two_sided.min():.4f}). **8 of {S['variant_count_by_universe']['historical_fs_nhl']}** historical `fs_parlay_legs` variants pass BH, and **1** passes Bonferroni (global and per-universe): `close_ml_b=<0.45`, n=64, hit 71.9% vs 88.8% ask, -16.92c, folds 3/3, 14 games — a **real-vig book contract, mostly 2023-24, NOT Kalshi, no holdout**. Globally across all {S['variant_count_total']} variants, only that same historical cell passes BH q=0.10 and Bonferroni (alpha={mt['alpha_bonferroni_global']:.6f}).")
lines.append(f"- **Holdout verdicts on the {S['variant_count_frozen']} frozen rules:** **CONFIRMED = 0, NOT CONFIRMED = 6, INCONCLUSIVE = 31.** No NHL 80–95% sub-market filter is confirmed. The 6 NOT CONFIRMED rules are `price_b=0.89-0.92 & opp_b2b_s=opp_rested`, `price_b=0.89-0.92 & side=no`, `mtype=spread`, `price_b=0.92-0.95`, `lead_b=8h+`, and `obscure=obscure`; each has discovery n≥10 but did not survive discovery multiplicity (and several did not replicate sign on holdout). All 31 INCONCLUSIVE rules have either zero holdout rows (props, price 80–83, most Kalshi/historical sources) or n<10 holdout legs.")
lines.append("- **Obscure props:** discovery signs are mixed and uncorrected: `prop_ast` n=65 hit 86.2% vs 91.5% (-5.32c, p=0.172, folds 2/2); `prop_goal` n=172 92.4% vs 90.0% (+2.41c, p=0.395); `prop_pts` n=648 89.7% vs 87.3% (+2.31c, p=0.126); `team_total` only n=29 discovery legs (below the pre-set n≥30 cell minimum, not tested). **No holdout prop legs exist**, so no prop sub-market can be confirmed. Broad `obscure=obscure` (302 discovery legs) is -1.28c in discovery (folds 3/3) but +1.23c on 35 holdout legs → sign flip, **NOT CONFIRMED**.")
lines.append("- **Wide-spread / low-liquidity (Kalshi 85–95c universe, 2,203 quotes, 373 games, Oct 21–Dec 26 2026, no holdout):** overall hit 89.24% vs ask 89.62% (edge -0.38c, p=0.604). Bid-ask width buckets: 1c +0.44c (n=1,243, p=0.634, unstable), 2c -1.59c (n=693, p=0.180, unstable), 3c +1.04c (n=185, p=0.646, 3/3 stable), **4c+ -5.79c (n=82, hit 85.4% vs ask 91.2%, p=0.072, folds unstable: F2 +0.50c n=10, F3 -6.85c n=71, F1 n=1)**. Wider spreads do not show a stable monotonic edge; the 4c+ negative cell is F3/Points-concentrated and fails fold stability.")
lines.append("- **Early vs late lines:** real-ticket `lead_b=8h+` n=35 hit 91.4% vs 86.5% (+4.94c, p=0.427, folds 1/2) and holdout n=18 hit 88.9% vs 89.4% (-0.50c, p=0.947) → **NOT CONFIRMED**. `lead_b=live` n=82 discovery -2.09c (p=0.600), holdout n=9 -0.78c (p=0.940) → INCONCLUSIVE. In the Kalshi universe, quote-timing buckets all have |edge| <1c (<=30m -0.95c p=0.307; 30–120m +0.78c p=0.548; >120m +0.51c p=0.842, folds 1/2) — no stable early/late-line edge. The only notable timing cell is `ask 93-95 & <=30m` -4.06c (n=197, p=0.016, folds 2/2), uncorrected and not BH.")
lines.append("- **Price-band sub-structure:** real-ticket `price_b=0.92-0.95` discovery n=169 hit 92.3% vs 93.8% (-1.49c, p=0.491) and holdout n=13 hit 84.6% vs 93.7% (-9.08c, p=0.181) → **NOT CONFIRMED**. `price_b=0.80-0.83` discovery n=187 hit 80.7% vs 81.7% (-0.90c, p=0.757, folds 1/3), holdout n=0 → INCONCLUSIVE. Kalshi `ask 93-95` n=268 hit 91.0% vs 94.4% (-3.34c, p=0.020, folds 3/3; `ask 93-95 & width 2c` -6.05c, n=112, p=0.0056, folds 3/3) — consistent high-price overpricing sign but **not BH/Bonferroni** and no holdout rows in that source.")
lines.append("- **Spread market (real tickets vs Kalshi universe disagree):** real-ticket `mtype=spread` discovery n=50 hit 80.0% vs 86.3% (-6.30c, p=0.194, folds 2/2), holdout n=16 hit 87.5% vs 89.6% (-2.13c, p=0.784) → **NOT CONFIRMED**. Kalshi-universe `stat_family=Spread` n=320 hit 90.6% vs 88.3% (+2.36c, p=0.189, folds 3/3) → positive but not significant. These are different samples (placed ticket legs vs full pregame quote universe); no spread edge is confirmed.")
lines.append("- **Strongest uncorrected discovery keep hypotheses (all fail BH/Bonferroni):** `gap_b=0.05+` n=48 hit 97.9% vs 84.6% (+13.35c, p=0.012, folds 2/2; holdout n=0 because model coverage is absent); `mtype=prop_pts & ha=away` n=318 92.1% vs 87.6% (+4.59c, p=0.022, folds 3/3; holdout n=0 no props); `price_b=0.89-0.92 & rest_b=3d+` n=59 100% vs 90.9% (+9.12c, p=0.025, folds 2/2; holdout n=3 3/3, p=0.578); `price_b=0.83-0.86 & obscure=main` n=151 91.4% vs 85.1% (+6.33c, p=0.036, folds 3/3; holdout n=0); `price_b=0.89-0.92 & opp_b2b_s=opp_rested` n=161 95.7% vs 90.9% (+4.80c, p=0.053, folds 3/3; holdout n=11 11/11, edge +9.45c but holdout p=0.288) → **NOT CONFIRMED** (discovery fails multiplicity; holdout not significant); `price_b=0.89-0.92 & side=no` n=219 95.0% vs 90.9% (+4.06c, p=0.058, folds 3/3; holdout n=13 92.3% vs 90.8%, +1.46c, p=0.856) → **NOT CONFIRMED**.")
lines.append("- **Historical `fs_parlay_legs` (real-vig `book_contract`, fair<ask, 427 rows in 80–95, 413 of 427 from 2023-24, 88 games; 360 hits, 84.31% vs 88.10% ask = -3.79c, p=0.029; vs fair +1.65c):** `close_ml_b=<0.45` n=64 hit 71.9% vs 88.8% ask (-16.92c, p<0.001, folds 3/3, 14 games) is the **only variant in the whole lane that passes global BH q=0.10 and Bonferroni**. Other BH-universe role cells: `toi<16m & shifts<21` n=73 -9.62c (p=0.0032, folds 3/3), `pp_share>=0.50 & toi 16-19m` n=72 -12.47c (p=0.0039, 3/3), `pp_share>=0.50` n=118 -8.80c (p=0.0098, 3/3). These are **not Kalshi ask data, largely one season, 14–60 games, and have no 2026-12-28+ holdout rows** → INCONCLUSIVE for Kalshi deployment; do not deploy them as confirmed edges.")
lines.append("- **Bottom line for the 4:30 AM NHL ladder:** no 80–95% sub-market filter is CONFIRMED. Do not present any of these as proven edges. The most defensible descriptive cautions (negative sign in discovery and/or holdout, but unconfirmed) are: high-price 92–95c real legs and 93–95c Kalshi asks, real-ticket spread legs, live/after-start legs, and `prop_ast` (assists). Obscure props cannot be confirmed because the current holdout has no prop legs; treat prop-specific discovery results as forward-test hypotheses only.")
lines.append("")
lines.append("## Data and method")
lines.append("")
lines.append(f"- **Sport/universe:** `sport == \"nhl\"` only; never pooled with other sports. Real-leg price band `0.80 <= price <= 0.95`; Kalshi supporting universe `ask` 0.85–0.95 (NHL only); historical `fs_parlay_legs` ask 0.80–0.95 (NHL only).")
lines.append("- **Holdout discipline:** selection/tuning used `is_holdout == 0` only. The 37 rule predicates were written to `frozen_rules.json` before the holdout evaluation script was run; holdout was then scored once on those frozen predicates (2026-12-28 and 2026-12-29). No holdout outcome was used to pick, tune or drop a rule. Dates are the extract `placed_date` and game keys; no raw UTC timestamp slicing is used.")
lines.append("- **Sub-market features (pregame-knowable):** real legs — `mtype` (spread, prop_ast, prop_goal, prop_pts, total, team_total, moneyline), `side`, price band (0.80–0.83, 0.83–0.86, 0.86–0.89, 0.89–0.92, 0.92–0.95), lead time (`live`, 0–1h, 1–3h, 3–8h, 8h+), rest/b2b/opp_b2b, home/away, prop ticker line suffix (1, 2, 3+), obscure-market flag (prop_ast/prop_goal/team_total/spread/moneyline vs main prop_pts/total), model-minus-price gap where a model exists (`gap_b`, using cal_p then model_p; no_model excluded from gap cells). Kalshi universe — stat_family (NHL Points/Total/Spread), leg_type, side, ask band (0.85–0.87 ... 0.93–0.95), bid-ask width (1c, 2c, 3c, 4c+), quote timing (<=30m, 30–120m, >120m). Historical `fs_parlay_legs` — market (points/SOG), side, line, ask band, PP share/PP TOI/TOI/shifts, b2b/opp_b2b, close-moneyline bucket.")
lines.append(f"- **Variant grid and multiple testing:** all 1-way cells, selected 2-way pairs, and prespecified 3-way sub-market interactions with discovery n≥30 and ≥10 games; duplicate row-sets deduplicated by mask hash. **{S['variant_count_total']} unique variants** are in `research/freebuff_runs/gb200_014_work/variant_ledger.csv`. Each variant got a **game-cluster-adjusted binomial score test** of H0 E[hit]=price with null variance `p_i(1-p_i)` and within-game ICC inflation (real discovery ICC={S['icc_by_universe']['real_distinct_discovery']:.4f}; Kalshi ICC={S['icc_by_universe']['kalshi_universe_nhl']:.4f}; historical ICC={S['icc_by_universe']['historical_fs_nhl']:.4f}); this avoids the all-hit plug-in-SE collapse. Time folds: real discovery date cuts 2026-11-21 / 2026-12-08; Kalshi date tertiles 2026-11-14 / 2026-12-03; historical date tertiles 2023-12-27 / 2024-02-24. Fold stability = at least 2 valid folds (n≥8) and all valid folds have the same discovery edge sign. BH q=0.10 applied globally and per source universe; Bonferroni 0.05/M applied globally (alpha={mt['alpha_bonferroni_global']:.6f}) and per source universe.")
lines.append("- **Holdout verdict rule (fixed before holdout scoring):** CONFIRMED requires discovery BH/Bonferroni significance plus fold stability, holdout n≥10 and ≥5 games, same edge sign, and holdout score p≤0.10. NOT CONFIRMED when holdout has n≥10 and ≥5 games but discovery fails BH/fold stability or holdout sign does not replicate. INCONCLUSIVE when holdout has 0 rows, n<10 or <5 games, or same sign but holdout p>0.10. This gives 0 CONFIRMED, 6 NOT CONFIRMED, 31 INCONCLUSIVE.")
lines.append("- **Supporting universes (separate, never pooled):** Kalshi 85–95c NHL pregame universe = 2,203 quotes, 373 games, 51 dates (Oct 21–Dec 26 2026; ends before holdout, so 0 holdout rows). Historical `fs_parlay_legs` NHL = 427 rows, 88 games, 86 dates, `price_source=book_contract`, fair<ask (real vig, not Kalshi), mostly 2023-24. Live-state JSONL was not needed for this lane's sub-market filters.")
lines.append("- **Guardrails:** No synthetic-ask ROI claims: real-leg prices are actual Kalshi ticket prices/asks; the Kalshi universe uses actual ask; `fs_parlay_legs` rows used are real-vig `book_contract` with fair != ask and are reported separately/descriptively. No maker-priced ROI/EDGE claim is made, so no maker-fill adverse-selection simulation was required. All analysis was read-only; no DB writes, no live model/process changes, no orders, no git writes.")
lines.append("")
lines.append("## Candidate filters (frozen rules scored on holdout)")
lines.append("")
lines.append("| Sport | Source | Rule (cell) | Dir | Disc n | Disc hit | Disc price | Disc p | Fold stability | Hold n | Hold hit | Hold price | Verdict |")
lines.append("|---|---|---|---|---:|---:|---:|---:|---|---:|---:|---:|---|")

order_tags = {"nominal_fold_stable_top": 0, "prespec_submarket": 1, "prespec_obscure_prop": 2, "prespec_prop": 3,
              "prespec_game_total": 4, "prespec_team_total": 5, "prespec_price_band": 6, "prespec_early_late": 7,
              "prespec_obscure": 8, "prespec_rest": 9, "prespec_prop_alt_line": 10,
              "kalshi_hypothesis": 11, "historical_fs_support": 12}
rows = rows.copy()
rows["_ord"] = rows["tag"].map(order_tags).fillna(20)
rows["_univ"] = rows["universe"].map({"real_distinct_discovery": 0, "kalshi_universe_nhl": 1, "historical_fs_nhl": 2})
rows = rows.sort_values(["_univ", "_ord", "disc_p"])
src_label = {"real_distinct_discovery": "Real legs (disc→hold)", "kalshi_universe_nhl": "Kalshi univ (no holdout)",
             "historical_fs_nhl": "Hist fs real-vig (no holdout)"}
for _, r in rows.iterrows():
    hn = int(r["hold_n"])
    if hn == 0:
        hh, hp = "—", "—"
        verdict = r["verdict"]
    else:
        hh, hp = pct(r["hold_hit"]), pct(r["hold_price"])
        verdict = r["verdict"]
    line = (f"| NHL | {src_label.get(r['universe'], r['universe'])} | `{r['rule']}` | {r['direction']} | "
            f"{int(r['disc_n'])} | {pct(r['disc_hit'])} | {pct(r['disc_price'])} | {r['disc_p']:.4f} | "
            f"{fold_str(r)} | {hn} | {hh} | {hp} | {verdict} |")
    lines.append(line)

lines.append("")
lines.append("## Sub-market reference (discovery only; not all are frozen candidates)")
lines.append("")
lines.append("| Source | Sub-market cell | n | Hit | Price/ask | Edge | p | Folds |")
lines.append("|---|---|---:|---:|---:|---:|---:|---|")

ref = [
    ("real_distinct_discovery", "mtype=spread"),
    ("real_distinct_discovery", "mtype=prop_ast"),
    ("real_distinct_discovery", "mtype=prop_goal"),
    ("real_distinct_discovery", "mtype=prop_pts"),
    ("real_distinct_discovery", "mtype=total"),
    ("real_distinct_discovery", "obscure=obscure"),
    ("real_distinct_discovery", "lead_b=live"),
    ("real_distinct_discovery", "lead_b=8h+"),
    ("real_distinct_discovery", "price_b=0.80-0.83"),
    ("real_distinct_discovery", "price_b=0.92-0.95"),
    ("kalshi_universe_nhl", "stat_family=NHL Points"),
    ("kalshi_universe_nhl", "stat_family=Total"),
    ("kalshi_universe_nhl", "stat_family=Spread"),
    ("kalshi_universe_nhl", "ask_b=0.93-0.95"),
    ("kalshi_universe_nhl", "stat_family=NHL Points & ask_b=0.87-0.89"),
    ("kalshi_universe_nhl", "width_b=1c"),
    ("kalshi_universe_nhl", "width_b=2c"),
    ("kalshi_universe_nhl", "width_b=3c"),
    ("kalshi_universe_nhl", "width_b=4c+"),
    ("kalshi_universe_nhl", "timing_b=<=30m"),
    ("kalshi_universe_nhl", "timing_b=30-120m"),
    ("kalshi_universe_nhl", "timing_b=>120m"),
    ("historical_fs_nhl", "close_ml_b=<0.45"),
    ("historical_fs_nhl", "toi_b=<16m & shifts_b=<21"),
    ("historical_fs_nhl", "pp_share_b=0.50+"),
]
for u, rule in ref:
    x = ledger_row(u, rule)
    if x is None:
        continue
    lines.append(f"| {src_label[u]} | `{rule}` | {int(x['n'])} | {pct(x['hit'])} | {pct(x['price'])} | "
                 f"{edge_c(x['edge'])} | {x['p_two_sided']:.4f} | {int(x['folds_same_sign'])}/{int(x['folds_tested'])} |")

lines.append("")
lines.append("## Files")
lines.append("")
lines.append("- Work scripts/outputs: `research/freebuff_runs/gb200_014_work/` — `gb200_014_discovery.py`, `gb200_014_holdout_eval.py`, `variant_ledger.csv` (413 variants), `discovery_summary.json`, `frozen_rules.json`, `holdout_eval.json`.")
lines.append("- Shared inputs were read-only: `research/gb200_zero_miss/inputs/real_distinct_legs.parquet`, `kalshi_legs_85_95.csv.gz`, `fs_parlay_legs.parquet`.")
lines.append("")

TARGET.parent.mkdir(parents=True, exist_ok=True)
TARGET.write_text("\n".join(lines))
print("wrote", TARGET, "lines", len(lines))
