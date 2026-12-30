#!/usr/bin/env python3
"""Assemble GB200-003 C_frontier NBA lane report from compact frozen outputs."""
import json, subprocess
from pathlib import Path
import pandas as pd
import numpy as np

ROOT = Path("/workspace/master-betting")
WORK = ROOT / "research/freebuff_runs/gb200_003_nba_c_frontier_work"
REPORT = ROOT / "research/gb200_zero_miss/lane_reports/GB200-003.md"

summary = json.load(open(WORK / "discovery_summary.json"))
cands = json.load(open(WORK / "candidates_discovery.json"))
hold = json.load(open(WORK / "holdout_eval.json"))
hist = json.load(open(WORK / "hist_reference.json"))
bands = pd.read_csv(WORK / "band_baseline.csv")
L = pd.read_json(WORK / "discovery_ledger.jsonl", lines=True)

# NO-OVERWRITE GUARD
if REPORT.exists():
    raise SystemExit(f"report already exists: {REPORT}")
r = subprocess.run(["git", "-C", str(ROOT), "ls-files", "--error-unmatch",
                    str(REPORT.relative_to(ROOT))], capture_output=True, text=True)
if r.returncode == 0:
    raise SystemExit(f"report is git-tracked; refusing to overwrite: {REPORT}")

meta = summary["meta"]
n_variants = int(meta["variants_tested"])
prim = L[(L.source == "real_kalshi_ticket_legs") & (L.policy == "floor_topk") &
         (L["rank"] == "price")].copy()
kal = L[(L.source == "kalshi_85_95_universe") & (L.policy == "floor_topk")].copy()
mpv = L[(L.source == "real_kalshi_ticket_legs") & (L.policy == "floor_topk") &
        (L["rank"] == "mp")].copy()

# holdout results indexed by candidate bucket
H = {x["candidate_bucket"]: x for x in hold["results"]}
vc = {}
for x in hold["results"]:
    vc[x["verdict"]] = vc.get(x["verdict"], 0) + 1

def pct(x, d=3):
    return "NA" if x is None or (isinstance(x, float) and np.isnan(x)) else f"{x:.{d}f}"

def lookup(df, **kw):
    x = df
    for k, v in kw.items():
        if v is None:
            x = x[x[k].isna()]
        elif k == "floor":
            x = x[np.isclose(x[k].astype(float), float(v), atol=1e-9)]
        else:
            x = x[x[k] == v]
    return x.iloc[0].to_dict() if len(x) else None


def clean_reason(s):
    s = s.replace("holdout has only 1 slates (1 independent ticket(s)); n<10", "holdout has only 1 slate (1 independent ticket); n<10")
    s = s.replace("holdout has only 0 slates (0 independent ticket(s)); n<10", "no holdout slate had k distinct games in this pool (max 6 holdout games); 0 independent tickets")
    return s

# key numbers
c125 = next(c for c in cands if c["candidate_bucket"] == "best_p0_payout_ge_1.25")
c150 = next(c for c in cands if c["candidate_bucket"] == "best_p0_payout_ge_1.50")
h125, h150 = H[c125["candidate_bucket"]], H[c150["candidate_bucket"]]
k150 = lookup(kal, floor=0.88, k=8)
k125 = lookup(kal, floor=0.92, k=6)

lines = []
A = lines.append

A("# GB200-003 — NBA legs-vs-payout frontier (C_frontier)")
A("")
A("**Lane:** C_frontier (NBA only) · **Date:** 2026-12-29 · **Research only — no bets, no orders.**")
A("")
A("## Summary")
A("")
A(f"- **Universe and split:** Primary discovery = `real_distinct_legs` NBA, `is_holdout == 0`, pregame (`live != True`): **{meta['discovery_legs_real_pregame']:,} legs across 38 slates and 272 games** (2026-10-21 to 2026-12-27). Secondary real-ask universe = `kalshi_legs_85_95` NBA: **{meta['discovery_legs_kalshi_universe']:,} pregame legs across 55 dates** (2026-10-21 to 2026-12-26). **Holdout:** {hold['holdout_rows_nba_all']} NBA legs ({hold['holdout_rows_nba_pregame']} pregame) on **2 slates** (2026-12-28: 168 legs / 4 games; 2026-12-29: 139 legs / 6 games), not used for selection, scored once on 13 frozen shapes.")
A(f"- **Variant count:** **{n_variants} ticket-shape variants** logged in `discovery_ledger.jsonl` (real floor_topk: 100 price-rank + 100 model-rank; real band_topk: 54; Kalshi-universe floor_topk: 70; Kalshi-universe band_topk: 30). **0 of {n_variants} pass BH q=0.10** for edge over implied ticket price; **0 pass Bonferroni** (alpha = {meta['bonferroni_alpha']:.6f}).")
A(f"- **Frontier answer at meaningful payout ≥1.50x:** highest discovery P(zero misses) is **floor=0.88, k=8, top-price, max 1 leg/game**: **14/16 = {c150['p_zero_miss']:.3f}** (Wilson 95% lower bound {c150['wilson_lo']:.3f}; mean implied ticket price {c150['mean_implied']:.3f}; median gross payout **{c150['median_payout']:.2f}x**; EV per $1 {c150['ev_per_dollar']:+.2f}; folds edge+ {c150['folds_edge_pos']}/{c150['folds_tested']}, min fold P0 {c150['min_fold_p0']:.3f}; conservative p={c150['p_cons']:.4f}, BH q={c150['q_bh_edge']:.2f}). Holdout cannot build an 8-leg ticket (only 4 and 6 games per slate); holdout legs at price≥0.88 went 217/233 = 0.931 vs price 0.922 (edge +0.009, game-cluster p=0.367). On the broader Kalshi 85–95 universe the same shape went 15/25 = 0.600 vs implied 0.663 (EV -0.096) — **does not replicate**; verdict **INCONCLUSIVE**.")
A(f"- **Frontier answer at payout ≥1.25x:** best discovery P0 is **floor=0.92, k=6, top-price, max 1 leg/game**: **16/17 = {c125['p_zero_miss']:.3f}** (Wilson lower bound {c125['wilson_lo']:.3f}; implied {c125['mean_implied']:.3f}; median payout **{c125['median_payout']:.2f}x**; EV per $1 {c125['ev_per_dollar']:+.2f}; folds edge+ {c125['folds_edge_pos']}/{c125['folds_tested']}; p={c125['p_cons']:.4f}, BH q={c125['q_bh_edge']:.2f}). Holdout: 1 independent ticket (2026-12-29) hit; holdout legs ≥0.92 went 118/124 = 0.952 vs price 0.943 (edge +0.009, game-cluster p=0.340). Broader Kalshi universe same shape: 20/35 = 0.571 vs implied 0.735 (EV -0.223). **Not confirmed; INCONCLUSIVE.**")
A("- **Highest P0 at any payout:** k=1, floor≥0.90: 36/37 = 0.973 vs price 0.962, payout 1.03x; k=2 floor 0.90: 34/35 = 0.971 vs 0.921, payout 1.09x. P0 falls as leg count rises: on real ticket legs k=4–6 is roughly 0.84–0.92 at 1.22–1.37x, but no shape is significant over implied price after multiplicity correction.")
A("- **Broad-universe warning:** In `kalshi_legs_85_95` NBA, hit is below ask in every price band: overall 0.8918 vs 0.9035 (-1.17pp); floor 0.90 -1.48pp; floor 0.92 -1.50pp; floor 0.94 -1.78pp; floor 0.95 -2.07pp. Stacking k legs on that universe multiplies the negative edge. Do not assume the real-ticket-leg frontier generalizes to all 85–95c legs.")
A("- **Verdict counts (13 frozen candidates):** " + ", ".join(f"{k}={v}" for k, v in sorted(vc.items())) + ". **No frontier shape is CONFIRMED.**")
A(f"- **Historical source note:** `fs_parlay_legs` NBA has {hist['nba_rows']:,} legs over 3 seasons (2023-24 to 2025-26). {hist['translated_main_fair']['n']:,} rows are `translated_main_fair` (synthetic zero-vig ask; **excluded from all ROI/EDGE claims** per CoS-064 guardrail) and {hist['consensus_main']['n']:,} are real-vig `consensus_main` with only {hist['consensus_main']['ask_ge_085']} rows at ask≥0.85 ({hist['consensus_main']['ask_ge_090']} at ≥0.90) — too sparse for an 85–95 frontier, so historical data was not used for candidate selection.")
A("")

A("## Data and method")
A("")
A("- **Sport filter:** `sport == \"nba\"` only; never pooled with NFL/NHL/NCAAB/NCAAF.")
A("- **Primary discovery price:** real Kalshi ask/price from `real_distinct_legs` (NBA, pregame). Live legs excluded from primary (discovery has 540 live legs: hit 0.846 vs price 0.859); holdout has 17 live legs excluded from pregame scoring.")
A("- **Ticket shape and payout:** one synthetic ticket per slate date from the pool of NBA pregame legs at/above the per-leg floor (policy `floor_topk`) or inside a narrow price band (policy `band_topk`). Take the top-k legs by rank (price, or `cal_p`/`model_p` for the real model-rank sensitivity), **max one leg per game**. Ticket hits only if every leg hits (zero misses). Implied ticket price = product of leg prices (clipped 0.01–0.999). Gross payout multiple = 1 / implied ticket price. Edge = P(zero misses) − mean implied ticket price; EV per $1 = mean(all_hit × payout) − 1.")
A("- **Folds (discovery only):** F1 = placed ≤ 2026-12-01; F2 = 2026-12-02..2026-12-18; F3 = placed ≥ 2026-12-21. Fold stability = number of folds with positive edge over implied price (and min fold P0).")
A("- **Tests and clustering:** one-sided date-cluster bootstrap (2,000 resamples across slate dates) and exact binomial test against mean implied ticket price; conservative p = max of the two. BH q=0.10 and Bonferroni applied across all 354 variants tested. Ticket construction uses max one leg per game; date is the ticket cluster.")
A("- **Multiplicity:** every floor × k × rank × source × policy cell tested is in `discovery_ledger.jsonl`; no cell passes BH or Bonferroni.")
A("- **Holdout protocol:** 13 discovery-selected frontier shapes were frozen in `frozen_manifest.json` (SHA-256 of candidate file recorded) **before** reading holdout. Holdout rows (`is_holdout == 1`, placed 2026-12-28..2026-12-29) were scored once. Because holdout has only 2 slates (4 and 6 games), independent per-slate ticket n ≤ 2; game-combination tickets are overlapping and date-clustered. Holdout leg-level check uses all pregame holdout legs in the shape's floor/band (game-cluster p).")
A("- **Verdict rule (fixed before holdout):** CONFIRMED requires discovery BH q≤0.10 AND 3/3 folds edge+ AND holdout leg edge≥0 AND holdout independent-slate tickets n≥10 AND holdout P0≥discovery−0.05. NOT CONFIRMED if holdout leg edge<−0.03 (n≥20), or holdout combo P0<0.5×discovery (combo n≥10), or all independent-slate holdout tickets miss. Otherwise INCONCLUSIVE.")
A("")

# ---------------- frontier map
A("## Frontier map — NBA real Kalshi ticket legs (discovery, pregame)")
A("")
A("Cell = **P(zero misses) / median gross payout / number of slate tickets**, for `floor_topk` selecting top-k by price, max one leg per game. Floor is the per-leg minimum price; payout = 1 / product of leg prices.")
A("")
ks_show = [1, 2, 3, 4, 5, 6, 8, 10]
floors_show = [0.80, 0.85, 0.88, 0.90, 0.92, 0.94, 0.95, 0.96]
A("| Per-leg floor | " + " | ".join(f"k={k}" for k in ks_show) + " |")
A("|---|" + "---|" * len(ks_show))
for fl in floors_show:
    cells = []
    for k in ks_show:
        row = lookup(prim, floor=fl, k=k)
        if row is None or row["n_tickets"] == 0:
            cells.append("NA")
        else:
            cells.append(f"{row['p_zero_miss']:.3f} / {row['median_payout']:.2f}x / {int(row['n_tickets'])}")
    A(f"| {fl:.2f} | " + " | ".join(cells) + " |")
A("")
A("Fold stability and p-values for every cell are in `frontier_table.csv` and `discovery_ledger.jsonl`.")
A("")

# cross-universe comparison
A("### Same shapes: real-ticket-leg discovery vs broader Kalshi 85–95 universe")
A("")
A("| Floor | k | Real n tickets | Real P0 | Real implied | Real payout | Real folds edge+ | Kalshi universe n tickets | Kalshi P0 | Kalshi implied | Kalshi EV/$1 |")
A("|---|---:|---:|---:|---:|---:|---|---:|---:|---:|---:|")
for fl, k in [(0.85, 5), (0.88, 4), (0.88, 5), (0.88, 6), (0.88, 8), (0.90, 3), (0.90, 5), (0.90, 8), (0.92, 2), (0.92, 6), (0.92, 8), (0.94, 6), (0.94, 8), (0.95, 2), (0.95, 6)]:
    a = lookup(prim, floor=fl, k=k)
    b = lookup(kal, floor=fl, k=k)
    if a is None or b is None:
        continue
    A(f"| {fl:.2f} | {k} | {int(a['n_tickets'])} | {a['p_zero_miss']:.3f} | {a['mean_implied']:.3f} | {a['median_payout']:.2f}x | {int(a['folds_edge_pos'])}/{int(a['folds_tested'])} | {int(b['n_tickets'])} | {b['p_zero_miss']:.3f} | {b['mean_implied']:.3f} | {b['ev_per_dollar']:+.3f} |")
A("")
A("The broader Kalshi 85–95 universe has ~55 dates and ~2x more legs per date, but its hit rate is below ask; the real-ticket-leg shapes do not replicate there. Treat any apparent real-ticket-leg positive edge as unconfirmed until it replicates on a wider real-ask universe and the holdout.")
A("")

# ---------------- candidate table
A("## Candidate frontier shapes (frozen pre-holdout; scored once on holdout)")
A("")
A("Rule text gives the per-leg floor or band and top-k selection (max one leg per game). **Discovery n / hit / price** are slate tickets: hit = P(zero misses), price = mean implied ticket price (payout = 1/price). **Holdout n / hit / price** columns are the leg-level floor/band check (all pregame holdout legs in the shape); the last columns give holdout ticket-level results (independent slate tickets and game-combination tickets).")
A("")
A("| Sport | Rule | Discovery n | Discovery hit | Discovery price | Fold stability | Holdout n (legs) | Holdout hit (legs) | Holdout price (legs) | Holdout tickets n / P0 | Holdout combo n / P0 | Verdict |")
A("|---|---|---:|---:|---:|---|---:|---:|---:|---|---|---|")
for c in cands:
    h = H[c["candidate_bucket"]]
    if c["policy"] == "floor_topk":
        rule = f"floor={c['floor']:.2f} & top-{c['k']} by {c['rank']}"
    else:
        rule = f"band {c['band']} & top-{c['k']} by {c['rank']}"
    fold_s = f"{int(c['folds_edge_pos'])}/{int(c['folds_tested'])} folds edge+, min fold P0 {c['min_fold_p0']:.3f}"
    hl = h["hold_leg"]
    hs = h["hold_slate"]
    hc = h["hold_combo"]
    hold_t = f"{hs['n_tickets']} / {pct(hs['p_zero_miss'])}"
    comb_t = f"{hc['n_tickets']} / {pct(hc['p_zero_miss'])}"
    A(f"| NBA | `{rule}` (k={c['k']}) | {int(c['n_tickets'])} | {c['p_zero_miss']:.3f} | {c['mean_implied']:.3f} | {fold_s} | {hl['n_legs']} | {pct(hl['hit'])} | {pct(hl['price'])} | {hold_t} | {comb_t} | **{h['verdict']}** |")
A("")
A("Verdict counts: " + ", ".join(f"{k}={v}" for k, v in sorted(vc.items())) + ".")
A("")

A("### Holdout detail and verdict reasons")
A("")
A("| Candidate | Discovery P0 | Discovery median payout | Holdout leg edge (game-cluster p) | Holdout combo P0 (n) | Verdict reason |")
A("|---|---:|---:|---|---:|---|")
for c in cands:
    h = H[c["candidate_bucket"]]
    hl = h["hold_leg"]
    hc = h["hold_combo"]
    if hl["edge"] is None:
        leg_s = "NA"
    else:
        leg_s = f"{hl['edge']:+.3f} (p={pct(hl['p_edge_game'])})"
    comb_s = f"{pct(hc['p_zero_miss'])} ({hc['n_tickets']})"
    A(f"| {c['candidate_bucket']} | {c['p_zero_miss']:.3f} | {c['median_payout']:.2f}x | {leg_s} | {comb_s} | {clean_reason(h['verdict_reason'])} |")
A("")

# ---------------- leg-level band calibration
A("## Leg-level price-band calibration (reference, not selected candidates)")
A("")
A("| Source | Price band | n legs | Hit | Mean price | Edge (hit−price) | Games |")
A("|---|---|---:|---:|---:|---:|---:|")
for _, r in bands.iterrows():
    A(f"| {r['source']} | {r['band']} | {int(r['n'])} | {r['hit']:.3f} | {r['price']:.3f} | {r['edge']:+.4f} | {int(r['games'])} |")
A("")
A("Key point: real-ticket-leg discovery legs are slightly positive in the 0.88–0.96 bands and negative in 0.80–0.88 and 0.96–0.98; the broad Kalshi 85–95 universe is negative in every band; holdout pregame legs are slightly positive 0.88–0.96 (small n, 2 dates).")
A("")

A("## Data used and guardrails")
A("")
A("| Item | Path | Use |")
A("|---|---|---|")
A("| Distinct real Kalshi ticket legs | `research/gb200_zero_miss/inputs/real_distinct_legs.parquet` | Primary discovery (NBA, is_holdout==0, pregame) and holdout (is_holdout==1) scored once |")
A("| Kalshi 85–95 pregame universe | `research/gb200_zero_miss/inputs/kalshi_legs_85_95.csv.gz` | Secondary real-ask NBA discovery replication (all dates < 2026-12-28) |")
A("| Historical multi-season parlay legs | `research/gb200_zero_miss/inputs/fs_parlay_legs.parquet` | NBA only: synthetic `translated_main_fair` excluded from ROI/EDGE claims; real-vig `consensus_main` too sparse ≥0.85; not used for candidates |")
A("| Live states | `research/gb200_zero_miss/inputs/live_states_preholdout.jsonl` | Not used (no price join; frontier is pregame) |")
A("| Prior GB-200 outputs | `research/gb200_zero_miss/outputs/` | Consistent with prior leg-filter results: price roughly fair in 80–95 band; T2 sweep NBA waves had 0 candidates |")
A("")
A("- **Synthetic-ask guardrail:** no ROI/EDGE claim is made from `fs_parlay_legs` `translated_main_fair` (zero-vig, fair==ask). All candidate and holdout claims use real Kalshi prices from `real_distinct_legs` / `kalshi_legs_85_95`.")
A("- **Holdout guardrail:** holdout rows (placed ≥2026-12-28) were excluded from all discovery, fold, candidate selection, and ledger decisions; the 13 candidate shapes were frozen (`frozen_manifest.json`) and holdout was scored once.")
A("- **No betting:** this is research only; no bets, orders, recorders, databases, or live-model files were modified.")
A("")
A("## Limitations and next tests")
A("")
A("- Holdout has only 2 slates (10 games and 290 pregame NBA legs), so ticket-level holdout n ≤2 for independent slates and k≥8 cannot be built at all. The holdout can only provide a leg-level check for larger k.")
A("- The primary real-ticket-leg discovery set is selected legs that appeared on real tickets; the broader `kalshi_legs_85_95` universe has a different composition and stale/early quotes (median ~25 min before start) and shows negative edge. Any promoted shape must be tested on a unified real-ask leg universe.")
A("- No shape survives BH q=0.10 or Bonferroni across 354 variants. The smallest p-value is `floor=0.88, k=10, rank=price` (9/9 hit, p=0.0170, n=9 tickets), which is under-powered and fails BH (q=1.0).")
A("- The model-rank sensitivity (`rank=mp`) at `floor=0.88, k=8` gave P0 0.875, median payout 1.70x, p=0.031 (discovery only, not frozen/scored); it is a candidate for a future pre-registered holdout pass, not a confirmed rule.")
A("- Next: expand holdout with more post-2026-12-27 slates; test floor/band shapes on a single real-ask 85–95 universe with exact quote timing; and check whether the 0.88–0.96 real-ticket-leg positive leg edge survives after per-market controls from lane A/B.")
A("")

text = "\n".join(lines) + "\n"
REPORT.write_text(text)
print("wrote", REPORT, len(text), "chars")
