#!/usr/bin/env python3
"""Assemble GB200-011 C_frontier NHL lane report from compact frozen outputs."""
import json, subprocess
from pathlib import Path
import pandas as pd
import numpy as np

ROOT = Path("/workspace/master-betting")
WORK = ROOT / "research/freebuff_runs/gb200_011_nhl_c_frontier_work"
REPORT = ROOT / "research/gb200_zero_miss/lane_reports/GB200-011.md"

summary = json.load(open(WORK / "discovery_summary.json"))
cands = json.load(open(WORK / "candidates_discovery.json"))
hold = json.load(open(WORK / "holdout_eval.json"))
hist = json.load(open(WORK / "hist_reference.json"))
bands = pd.read_csv(WORK / "band_baseline.csv")
breaks = pd.read_csv(WORK / "leg_80_95_breakdown.csv")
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
n_valid = int(meta["valid_p_variants"])
prim = L[(L.source == "real_kalshi_ticket_legs") & (L.policy == "floor_topk") &
         (L["rank"] == "price")].copy()
kal = L[(L.source == "kalshi_85_95_universe") & (L.policy == "floor_topk")].copy()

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


def cell(a):
    if a is None or a["n_tickets"] == 0:
        return "—"
    return f"{a['p_zero_miss']:.3f} / {a['median_payout']:.2f}x / {int(a['n_tickets'])}"


def clean_reason(s):
    s = s.replace("holdout has only 2 slates (2 independent ticket(s)); n<10",
                  "holdout has only 2 slates (2 independent tickets); n<10")
    s = s.replace("holdout has only 1 slates (1 independent ticket(s)); n<10",
                  "holdout has only 1 slate (1 independent ticket); n<10")
    s = s.replace("holdout has only 0 slates (0 independent ticket(s)); n<10",
                  "holdout has 0 pregame legs in this band; no holdout ticket check possible")
    return s


c125 = next(c for c in cands if c["candidate_bucket"] == "best_p0_payout_ge_1.25")
c150 = next(c for c in cands if c["candidate_bucket"] == "best_p0_payout_ge_1.50")
c80 = next(c for c in cands if c["candidate_bucket"] == "best_p0_floor_0.80_payout_ge_1.25")
c85 = next(c for c in cands if c["candidate_bucket"] == "best_p0_floor_0.85_payout_ge_1.25")
h125, h150, h80, h85 = H[c125["candidate_bucket"]], H[c150["candidate_bucket"]], H[c80["candidate_bucket"]], H[c85["candidate_bucket"]]
k88 = lookup(kal, floor=0.88, k=2)
k85_3 = lookup(kal, floor=0.85, k=3)
kr = L[(L.source == "real_kalshi_ticket_legs") & (L.policy == "floor_topk") & (L["rank"] == "price") & (L.floor == 0.90) & (L.k == 1)].iloc[0].to_dict()
kr2 = L[(L.source == "real_kalshi_ticket_legs") & (L.policy == "floor_topk") & (L["rank"] == "price") & (L.floor == 0.90) & (L.k == 2)].iloc[0].to_dict()

bds = bands[bands.source == "real_pregame_discovery"]
kbs = bands[bands.source == "kalshi_85_95_universe"]
hbs = bands[bands.source == "real_pregame_holdout"]
disc_80_95 = breaks[(breaks.dataset == "real_pregame_discovery") & (breaks.group == "all")].iloc[0]
hold_80_95 = breaks[(breaks.dataset == "real_pregame_holdout") & (breaks.group == "all")].iloc[0]
kal_80_95 = breaks[(breaks.dataset == "kalshi_85_95_universe") & (breaks.group == "all")].iloc[0]

lines = []
A = lines.append

A("# GB200-011 — NHL legs-vs-payout frontier (C_frontier)")
A("")
A("**Lane:** C_frontier (NHL only) · **Date:** 2026-12-29 · **Research only — no bets, no orders, no DB writes.**")
A("")
A("## Summary")
A("")
A(f"- **Universe and split:** Primary discovery = `real_distinct_legs` NHL, `is_holdout == 0`, pregame (`live != True`): **{meta['discovery_legs_real_pregame']:,} legs across 27 slates and 186 games** (2026-10-28 to 2026-12-27). Secondary real-ask universe = `kalshi_legs_85_95` NHL: **{meta['discovery_legs_kalshi_universe']:,} pregame legs across {meta['discovery_dates_kalshi_universe']} dates and {meta['discovery_games_kalshi_universe']} games** (2026-10-21 to 2026-12-26). **Holdout:** {hold['holdout_rows_nhl_all']} NHL legs ({hold['holdout_rows_nhl_pregame']} pregame) on **2 slates** (2026-12-28: 25 pregame legs / 7 games; 2026-12-29: 23 pregame legs / 10 games; 17 games total), not used for selection, scored once on 8 frozen shapes.")
A(f"- **Variant count:** **{n_variants} ticket-shape variants** logged in `discovery_ledger.jsonl` (real floor_topk: 9 floors × 2 ranks × 8 k-values = 144; real band_topk: 8 non-empty bands × 6 k-values = 48; Kalshi-universe floor_topk: 6 floors × 8 k-values = 48; Kalshi-universe band_topk: 5 bands × 6 k-values = 30). **{n_valid} variants have ≥1 ticket and a valid p-value**; 36 empty-ticket cells are kept in the family with p=1. **0 of {n_variants} pass BH q=0.10** for edge over implied ticket price; **0 pass Bonferroni** (alpha = {meta['bonferroni_alpha']:.6f}).")
A(f"- **Frontier answer at meaningful payout ≥1.25x:** highest discovery P(zero misses) with n≥10 is **floor=0.90, k=4, top-price, max 1 leg/game**: **9/10 = {c125['p_zero_miss']:.3f}** (Wilson 95% lower bound {c125['wilson_lo']:.3f}; mean implied ticket price {c125['mean_implied']:.3f}; median gross payout **{c125['median_payout']:.2f}x**; EV per $1 {c125['ev_per_dollar']:+.2f}; folds edge+ {c125['folds_edge_pos']}/{c125['folds_tested']}, min fold P0 {c125['min_fold_p0']:.3f}; conservative p={c125['p_cons']:.4f}, BH q={c125['q_bh_edge']:.2f}). The wider-n best shape at this payout is **floor=0.80, k=4**: **16/19 = {c80['p_zero_miss']:.3f}** vs implied {c80['mean_implied']:.3f}, median payout **{c80['median_payout']:.2f}x**, folds edge+ {c80['folds_edge_pos']}/{c80['folds_tested']}, p={c80['p_cons']:.4f}, BH q={c80['q_bh_edge']:.2f}. Holdout: 2 independent tickets (both slates) hit for both shapes; holdout leg-level edge at floor≥0.90 was +0.012 (n=32, game-cluster p=0.386) and at floor≥0.80 +0.011 (n=40, p=0.391). Both **INCONCLUSIVE** (holdout n=2 < 10).")
A(f"- **Frontier answer at payout ≥1.50x:** best discovery P0 is **floor=0.80, k=8, top-price, max 1 leg/game**: **7/10 = {c150['p_zero_miss']:.3f}** (Wilson lower bound {c150['wilson_lo']:.3f}; implied {c150['mean_implied']:.3f}; median payout **{c150['median_payout']:.2f}x**; EV per $1 {c150['ev_per_dollar']:+.2f}; folds edge+ {c150['folds_edge_pos']}/{c150['folds_tested']}; p={c150['p_cons']:.4f}, BH q={c150['q_bh_edge']:.2f}). The same shape covers the payout ≥2.00x bucket. Holdout can build an 8-leg ticket on only 1 slate (2026-12-29); that ticket hit, and all 45 holdout game-combinations hit; holdout legs ≥0.80 went 37/40 = 0.925 vs price 0.914 (edge +0.011, game-cluster p=0.391). **INCONCLUSIVE.**")
A(f"- **Highest P0 at any payout:** k=1, floor≥0.85/0.88/0.90 is 100% in discovery (21/21, 19/19, 17/17) but implied price is 0.929–0.941 and median payout is only **1.06x**; floor=0.90 k=2 is 12/13 = {kr2['p_zero_miss']:.3f} vs price {kr2['mean_implied']:.3f} at payout {kr2['median_payout']:.2f}x. P0 falls as leg count rises: floor=0.90 goes 1.000 (k=1) → 0.923 (k=2) → 0.900 (k=3) → 0.900 (k=4) → 0.800 (k=5) → 0.750 (k=6); floor=0.80 goes 0.955 (k=1) → 0.857 (k=2) → 0.800 (k=3) → 0.842 (k=4) → 0.667 (k=5) → 0.636 (k=6) → 0.700 (k=8) → 0.556 (k=10).")
A(f"- **Priority 80–95% per-leg accuracy (descriptive, not a selected rule):** in `real_distinct_legs` discovery pregame 80–95 band, **{int(disc_80_95['n'])} legs hit {disc_80_95['hit']:.3f} vs mean price {disc_80_95['price']:.3f} (edge {disc_80_95['edge']:+.3f})**. By price sub-band: [0.80,0.85) +0.011 (n=215), [0.85,0.90) +0.019 (n=392), [0.90,0.95) +0.014 (n=340). By market: `prop_pts` +0.024 (n=631), `total` +0.037 (n=78), `prop_goal` +0.020 (n=132), but `spread` −0.171 (n=17), `team_total` −0.213 (n=6), `alt_spread` −0.046 (n=25), `prop_ast` −0.019 (n=58). Holdout 80–95 (33 legs, 2 slates): hit {hold_80_95['hit']:.3f} vs price {hold_80_95['price']:.3f} (edge {hold_80_95['edge']:+.3f}). Kalshi 85–95 universe (all rows, {int(kal_80_95['n'])} in 0.80–0.95): hit {kal_80_95['hit']:.3f} vs ask {kal_80_95['price']:.3f} (edge {kal_80_95['edge']:+.3f}); all rows overall 0.8924 vs ask 0.8962 (−0.38pp). Small market cells (spread/team_total/alt_spread/ast) are under-powered anchors; do not treat them as confirmed filters.")
A(f"- **Broad-universe warning:** In `kalshi_legs_85_95` NHL, hit is close to or below ask: [0.85,0.88) +0.012 (n=660), [0.88,0.90) −0.007 (n=425), [0.90,0.92) +0.003 (n=412), [0.92,0.94) −0.012 (n=438), [0.94,0.96) −0.033 (n=268). The best Kalshi-universe frontier cell at an adequate n is floor=0.88 k=2: {k88['n_tickets']} tickets, P0 {k88['p_zero_miss']:.3f} vs implied {k88['mean_implied']:.3f}, payout {k88['median_payout']:.2f}x, p={k88['p_cons']:.4f} — not significant. Do not assume real-ticket-leg shapes generalize to all 85–95c legs.")
A(f"- **Verdict counts (8 frozen candidates):** " + ", ".join(f"{k}={v}" for k, v in sorted(vc.items())) + ". **No frontier shape is CONFIRMED.** No discovery variant survives BH/Bonferroni, and the holdout has only 2 slates so independent-slate ticket-level confirmation is impossible.")
A(f"- **Historical source note:** `fs_parlay_legs` NHL has {hist['nhl_rows']:,} legs over 3 seasons (2023-24 to 2025-26), all `price_source=book_contract` with `fair != ask` (no `translated_main_fair` zero-vig rows; no synthetic-ask ROI/EDGE claim made). Only {hist['ask_ge_080']} rows have ask≥0.80 (522 in 2023-24, 12 in 2024-25, 2 in 2025-26) — too sparse across seasons for an 85–95 frontier; descriptive only, not used for candidate selection.")
A("")
A("## Frontier map — NHL real Kalshi ticket legs (discovery, pregame)")
A("")
A("Cell = **P(zero misses) / median gross payout / number of slate tickets**, for `floor_topk` selecting top-k by price, max one leg per game. Floor is the per-leg minimum price; implied ticket price = product of leg prices; payout = 1 / implied price.")
A("")
ks = [1, 2, 3, 4, 5, 6, 8, 10]
A("| Per-leg floor | " + " | ".join(f"k={k}" for k in ks) + " |")
A("|---|" + "---|" * len(ks))
for fl in [0.80, 0.85, 0.88, 0.90, 0.92, 0.94, 0.95, 0.96, 0.97]:
    cells = []
    for k in ks:
        sub = prim[(np.isclose(prim.floor.astype(float), fl)) & (prim.k == k)]
        cells.append(cell(sub.iloc[0].to_dict()) if len(sub) else "—")
    A(f"| {fl:.2f} | " + " | ".join(cells) + " |")
A("")
A("## Frontier map — NHL Kalshi 85–95 universe (all discovery dates, pregame)")
A("")
A("| Per-leg ask floor | " + " | ".join(f"k={k}" for k in ks) + " |")
A("|---|" + "---|" * len(ks))
for fl in [0.85, 0.88, 0.90, 0.92, 0.94, 0.95]:
    cells = []
    for k in ks:
        sub = kal[(np.isclose(kal.floor.astype(float), fl)) & (kal.k == k)]
        cells.append(cell(sub.iloc[0].to_dict()) if len(sub) else "—")
    A(f"| {fl:.2f} | " + " | ".join(cells) + " |")
A("")
A("The broader Kalshi 85–95 universe has ~2x more dates and legs per slate, but its hit rate is slightly below ask overall; the real-ticket-leg shapes do not clearly replicate there. Treat any apparent real-ticket-leg positive edge as unconfirmed until it replicates on a wider real-ask universe and the holdout.")
A("")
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
    hl, hs, hc = h["hold_leg"], h["hold_slate"], h["hold_combo"]
    hold_t = f"{hs['n_tickets']} / {pct(hs['p_zero_miss'])}"
    comb_t = f"{hc['n_tickets']} / {pct(hc['p_zero_miss'])}"
    A(f"| NHL | `{rule}` (k={c['k']}) | {int(c['n_tickets'])} | {c['p_zero_miss']:.3f} | {c['mean_implied']:.3f} | {fold_s} | {hl['n_legs']} | {pct(hl['hit'])} | {pct(hl['price'])} | {hold_t} | {comb_t} | **{h['verdict']}** |")
A("")
A("Verdict counts: " + ", ".join(f"{k}={v}" for k, v in sorted(vc.items())) + ".")
A("")
A("### Holdout detail and verdict reasons")
A("")
A("| Candidate | Discovery P0 | Discovery median payout | Holdout leg edge (game-cluster p) | Holdout combo P0 (n) | Verdict reason |")
A("|---|---:|---:|---|---:|---|")
for c in cands:
    h = H[c["candidate_bucket"]]
    hl, hc = h["hold_leg"], h["hold_combo"]
    if hl["edge"] is None:
        leg_s = "NA"
    else:
        leg_s = f"{hl['edge']:+.3f} (p={pct(hl['p_edge_game'])})"
    comb_s = f"{pct(hc['p_zero_miss'])} ({hc['n_tickets']})"
    A(f"| {c['candidate_bucket']} | {c['p_zero_miss']:.3f} | {c['median_payout']:.2f}x | {leg_s} | {comb_s} | {clean_reason(h['verdict_reason'])} |")
A("")
A("## Leg-level price-band calibration (reference, not selected candidates)")
A("")
A("| Source | Price band | n legs | Hit | Mean price | Edge (hit−price) | Games |")
A("|---|---|---:|---:|---:|---:|---:|")
for dfb in [bds, kbs, hbs]:
    for _, r in dfb.iterrows():
        A(f"| {r['source']} | {r['band']} | {int(r['n'])} | {r['hit']:.3f} | {r['price']:.3f} | {r['edge']:+.4f} | {int(r['games'])} |")
A("")
A("Key point: real-ticket-leg discovery legs are positive in most of 0.82–0.92 and slightly negative at 0.92–0.94 and 0.96–0.98; the broad Kalshi 85–95 universe is mixed-to-negative and clearly negative at 0.94–0.96; holdout pregame legs are slightly positive in 0.90–0.92 and 0.94–0.98 but the sample is tiny (48 pregame legs, 2 dates).")
A("")
A("## Priority 80–95 band breakdown (per-leg, descriptive reference)")
A("")
A("| Dataset | Group | Level | n legs | Hit | Mean price | Edge | Games |")
A("|---|---|---|---:|---:|---:|---:|---:|")
for _, r in breaks.iterrows():
    A(f"| {r['dataset']} | {r['group']} | {r['level']} | {int(r['n'])} | {r['hit']:.3f} | {r['price']:.3f} | {r['edge']:+.4f} | {int(r['games'])} |")
A("")
A("These are descriptive leg-level splits, not a pre-registered filter family and not part of the 270-variant ticket-shape ledger; no verdict is claimed from them.")
A("")
A("## Data used and guardrails")
A("")
A("| Item | Path | Use |")
A("|---|---|---|")
A("| Distinct real Kalshi ticket legs | `research/gb200_zero_miss/inputs/real_distinct_legs.parquet` | Primary discovery (NHL, is_holdout==0, pregame) and holdout (is_holdout==1) scored once |")
A("| Kalshi 85–95 pregame universe | `research/gb200_zero_miss/inputs/kalshi_legs_85_95.csv.gz` | Secondary real-ask NHL discovery replication (NHL 2,203 legs / 51 dates, all dates < 2026-12-28); multi-date F3 coverage across all sports: 50,022 legs / 234 dates total, 10,380 legs / 14 dates at ≥2026-12-11 |")
A("| Historical multi-season parlay legs | `research/gb200_zero_miss/inputs/fs_parlay_legs.parquet` | NHL only: all `book_contract` (not synthetic `translated_main_fair`); ask≥0.80 only 536 rows skewed to 2023-24; descriptive only, not used for candidates, no ROI/EDGE claim |")
A("| Live states | `research/gb200_zero_miss/inputs/live_states_preholdout.jsonl` | Not used (no price join needed; frontier is pregame) |")
A("| Prior GB-200 outputs | `research/gb200_zero_miss/outputs/` | Consistent with prior NHL lane A/B leg-filter results: price roughly fair in 80–95 band |")
A("")
A("- **Synthetic-ask guardrail (CoS-064):** no ROI/EDGE claim is made from `fs_parlay_legs` `translated_main_fair` (zero-vig, fair==ask). All candidate and holdout claims use real Kalshi prices from `real_distinct_legs` / `kalshi_legs_85_95`.")
A("- **ET slate-date / F3 coverage guardrail:** derived slate dates (`placed_date` / `date`) were used directly; no raw UTC timestamp slicing (`[:10]`) and no box-score JSON joins were made; no single-date `real_kalshi_combos.jsonl` was used.")
A("- **Maker-fill guardrail:** no maker-priced ROI or EDGE claim is made. Every price here is a real Kalshi taker/ask price; the maker adverse-selection simulator (`maker_fill_simulator.py`) is therefore not triggered.")
A("- **Holdout guardrail:** holdout rows (placed ≥2026-12-28) were excluded from all discovery, fold, candidate selection, and ledger decisions; 8 candidate shapes were frozen (`frozen_manifest.json`, SHA-256 recorded) and holdout was scored once.")
A("- **Compute-plane guardrail (CoS-108):** all local Python was lightweight (≤1,300 NHL discovery rows / 2,203 Kalshi rows / ~270 variants with 2,000 bootstrap resamples); no heavy job was run on the shared box and no Agent37 offload was needed.")
A("- **Read-only / no-betting:** no SQLite database was opened or written; no bets, orders, recorders, live-model files, or running processes were touched. No intermediate prediction dumps were created (only compact JSON/CSV/JSONL/MD/scripts remain).")
A("")
A("## Limitations and next tests")
A("")
A("- Holdout has only 2 slates (7 and 10 games, 48 pregame legs), so independent slate-ticket n ≤2 for every shape and k≥8 can be built on only 1 slate. Ticket-level CONFIRMED is impossible on this holdout; only the leg-level check adds signal, and it is not significant (floor≥0.80 edge +0.011, p=0.391; floor≥0.90 edge +0.012, p=0.386).")
A("- The primary real-ticket-leg discovery set is selected legs that appeared on real tickets; ticket construction takes top-k prices per slate. The broader `kalshi_legs_85_95` universe has different composition and quote timing (median ~25 min before start) and its edge is near zero/slightly negative; any promoted shape must replicate on a unified real-ask leg universe.")
A("- No shape survives BH q=0.10 or Bonferroni across 270 variants. The smallest discovery p-value is floor=0.80 k=4 (16/19, p=0.0763, BH q=1.0), followed by floor=0.80 k=8 (7/10, p=0.1049, BH q=1.0) and floor=0.90 k=4 (9/10, p=0.2671, BH q=1.0).")
A("- Model-rank sensitivity (`rank=mp`) at floor=0.85 k=6 gave 8/9, p=0.0533, and at floor=0.80 k=6 gave 9/11, p=0.0532 (discovery only, not frozen/scored); these are future pre-registered candidates, not confirmed rules.")
A("- Next: expand holdout with more post-2026-12-30 slates; test floor/k shapes on a unified real-ask 85–95 universe with exact quote timing; and check the 80–95 market cautions (spread/team_total/alt_spread) with larger samples before using them at the 4:30 AM ladder.")
A("")

text = "\n".join(lines) + "\n"
REPORT.write_text(text)
print("wrote", REPORT, len(text), "chars")
