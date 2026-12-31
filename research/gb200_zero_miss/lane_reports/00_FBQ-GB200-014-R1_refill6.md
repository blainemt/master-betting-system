# 00_FBQ-GB200-014-R1_refill6 — GB200-014 refill pass 6 (r6): NHL sub-markets (F_submarkets)

**Lane:** 00_FBQ-GB200-014-R1 refill pass 6 (r6) (F_submarkets, NHL only) · **Date:** 2026-12-30
**Research only — no bets, no orders, no live model/process/trading changes, no DB writes.**

This is a new versioned report. `GB200-014.md`, `GB200-014-R1.md`, `00_FBQ-GB200-014-R1.md`,
`_refill2`…`_refill5`, the sweep ledgers `research/gb200_zero_miss/outputs/leg_filter_scan_nhl.csv`,
`leg_filter_stability_discovery.csv`, `leg_filter_eval.json`, and all prior work were read only
and are unchanged (no-overwrite guard checked: target path is not git-tracked and did not exist
before this run).

## Summary

- **Universe:** NHL only (never pooled). Primary source `research/gb200_zero_miss/inputs/real_distinct_legs.parquet`,
  price band `0.80 <= price <= 0.95` (real Kalshi ticket legs). Discovery (`is_holdout == 0`):
  **1,049 legs, 168 games, 23 dates** (2026-10-29..2026-12-27). Holdout (`is_holdout == 1`):
  **44 legs, 17 games, 2 dates** (2026-12-28..2026-12-29). Holdout cut verified in code
  (`is_holdout == 1` iff `placed_date >= 2026-12-28`; discovery asserted strictly before the cut
  before any statistic). Supporting sources (separate, never pooled): Kalshi 85–95c pregame
  universe (2,203 NHL quotes, 373 games, 2026-10-21..2026-12-26; ends before holdout) and
  historical `fs_parlay_legs` NHL `book_contract` rows ask 0.80–0.95 (427 rows, 88 games,
  2023-10-10..2026-04-16; no holdout by design).
- **Refill scope (new variants only; no prior test repeated):** **26 NEW variants = 16 real-leg +
  6 Kalshi-universe + 4 historical fs.** Every rule string was asserted absent from the 925 prior
  strings (413-variant ledger + R1 8 + refill2 14 + refill3 23 + refill4 19 + refill5 34 + the 436
  `leg_filter_scan_nhl.csv` sweep cells); the assertion passed at runtime (0 collisions). Untapped
  dimensions: model_p 95+ level (the sweep's `model_b` stops at 90-95), dual-source model/cal
  agreement, exact price cents (0.85/0.90/0.94), early line (8h+) × sub-90c price and × prop_pts,
  spread/prop_ast × rest (game totals have **zero** `rest_days` coverage — recorded so it is not
  re-proposed), side=YES high-price, pipeline tags from `real_legs_preholdout.jsonl`
  (`p_source`, `floor_rule`), live game-state at placement (margin/period, new
  `live_states_preholdout.jsonl` join on game_key date+team pair), Kalshi fine early-quote
  (≥360m) × stat_family/side/ask, exact Kalshi ask cents, and fs rest×market / market×ask-band /
  alt_dist / shots-market cells.
- **Result: 0 CONFIRMED, 0 NOT CONFIRMED, 26 INCONCLUSIVE.** No NHL 80–95% sub-market filter in
  this family is confirmed. Every verdict is INCONCLUSIVE by the fixed rule: no new variant reaches
  holdout n≥10 and ≥5 games (best is `price==0.90` at holdout n=9, 7 games, 9/9 hits), and the
  Kalshi/fs/live-state/pipeline sources have 0 holdout rows by coverage (Kalshi and live states end
  2026-12-26/27; `real_legs_preholdout` ends 2026-12-27; fs ends 2026-04).
- **Multiple testing:** new family m=26 (all with a discovery p): BH q=0.10 rank-1 threshold
  0.00385, smallest new p=0.0458 (`abs(model_p-cal_p)<0.03`) → **0 pass**; Bonferroni 0.05/26 =
  0.00192 → **0 pass**. Global cumulative family m=535 (509 prior p + 26 new): **0 of the 26 new
  variants pass global BH or Bonferroni**; the global smallest p remains the pre-existing historical
  `close_ml_b=<0.45` (0.0001056), which passes global BH (rank-1 threshold 0.000187) but is above
  global Bonferroni (9.35e-05) — same status as refill5, and that cell is not Kalshi, is mostly
  2023-24, and has no holdout rows. Ledger:
  `research/freebuff_runs/gb200_014_r6_work/multiple_testing_ledger_r6.jsonl`.
- **Red-team of frozen prior candidates (discovery-only robustness; alternative clustering +
  jackknife, no new claims):** the r5 forward candidate `placed_et_hour 12-13` is **fragile** —
  game-cluster p=0.005 but date-cluster p=0.164 (only 5 dates; 1 date carries 52% of the signal);
  do not deploy. `n_tickets==1` stays positive under every jackknife (+1.5..+2.9pp) but never
  significant (p=0.12 game / 0.18 date). The r1 candidate `rest_days >= 3 & price >0.90` is the
  **most robust positive**: +4.74pp, 11/12 dates positive, date-cluster p=0.079, no leave-one-date
  sign flip — still fails multiplicity, so forward-test only. `quote >=360m` (+5.47pp) has 69% of
  its signal in one date. The only global BH passer `close_ml_b=<0.45` is robust in-sample
  (LOO p≤0.054, no sign flip) but 63/64 rows are 2023-24 book contracts — not transportable to
  Kalshi.
- **Variant count: 26 new variants this refill — cumulative lane: 537 rules tested = 511 prior +
  26 new (535 with a non-null discovery p).**
- **Bottom line for the 4:30 AM ladder:** no new NHL 80–95c sub-market filter is CONFIRMED; deploy
  none of the 26 rules as a proven edge. Descriptive forward hypotheses only (unconfirmed):
  dual-source agreement legs (`abs(model_p-cal_p)<0.03`, +4.92pp, p=0.046, holdout 4/4), early
  sub-90c lines (`lead_b=8h+ & price<0.90`, +11.2pp discovery but holdout only +0.75pp),
  early prop_pts (24/24 discovery, no holdout props), Kalshi early Totals (fold-stable +6.8pp,
  p=0.074, no holdout), exact-90c legs (holdout 9/9 but discovery +1.86pp, p=0.55).

## Candidate filters (sport, rule, discovery n / hit / price, fold stability, holdout n / hit / price, verdict)

Fold column: valid discovery date-tertile folds (n≥8, ≥3 games) / folds with same sign;
"stable" = ≥2 valid folds with identical edge sign. Cuts 2026-11-21 / 2026-12-08 (real),
2026-11-14 / 2026-12-03 (Kalshi), 2023-12-27 / 2024-02-24 (fs).

| Sport | Rule | Discovery n | Discovery hit | Discovery price | Fold stability | Holdout n | Holdout hit | Holdout price | Verdict |
|---|---|---:|---:|---:|---|---:|---:|---:|---|
| NHL | `model_p>=0.95` | 30 | 90.0% | 92.4% | 1 valid; unstable | 0 | — | — | INCONCLUSIVE |
| NHL | `model_p>=0.93 & cal_p>=0.93 (both present)` | 15 | 93.3% | 91.7% | 1 valid; unstable | 0 | — | — | INCONCLUSIVE |
| NHL | `abs(model_p-cal_p)<0.03 (both present)` | 62 | 95.2% | 90.2% | 1 valid; unstable | 4 | 100.0% | 88.5% | INCONCLUSIVE |
| NHL | `price==0.85` | 81 | 86.4% | 85.0% | 3 valid, mixed | 2 | 100.0% | 85.0% | INCONCLUSIVE |
| NHL | `price==0.90` | 86 | 91.9% | 90.0% | 3 valid, mixed | 9 | 100.0% | 90.0% | INCONCLUSIVE |
| NHL | `price==0.94` | 63 | 95.2% | 94.0% | 2 valid, mixed | 5 | 100.0% | 94.0% | INCONCLUSIVE |
| NHL | `lead_b=8h+ & price<0.90` | 26 | 96.2% | 85.0% | 1 valid; unstable | 8 | 87.5% | 86.8% | INCONCLUSIVE |
| NHL | `lead_b=8h+ & mtype=prop_pts` | 24 | 100.0% | 86.5% | 1 valid; unstable | 0 | — | — | INCONCLUSIVE |
| NHL | `mtype=spread & rest_b=b2b` | 13 | 92.3% | 86.4% | 0 valid | 2 | 100.0% | 89.5% | INCONCLUSIVE |
| NHL | `mtype=prop_ast & rest_b=3d+` | 21 | 85.7% | 90.8% | 1 valid; unstable | 0 | — | — | INCONCLUSIVE |
| NHL | `side=yes & price>=0.90` | 14 | 85.7% | 92.1% | 0 valid | 5 | 100.0% | 90.0% | INCONCLUSIVE |
| NHL | `floor_rule=p_adj_ge_floor` | 82 | 85.4% | 84.9% | 1 valid; unstable | 0 (source ends 2026-12-27) | — | — | INCONCLUSIVE |
| NHL | `p_source=market_fallback` | 124 | 88.7% | 90.6% | 1 valid; unstable | 0 (source ends 2026-12-27) | — | — | INCONCLUSIVE |
| NHL | `p_source=blend50(model,book_nb)` | 77 | 84.4% | 84.9% | 1 valid; unstable | 0 (source ends 2026-12-27) | — | — | INCONCLUSIVE |
| NHL | `live & \|margin_at_place\|==0 (states join)` | 8 | 75.0% | 86.5% | 1 valid; unstable | 0 (states end 2026-12-27) | — | — | INCONCLUSIVE |
| NHL | `live & period_at_place==3 (states join)` | 8 | 100.0% | 88.5% | 1 valid; unstable | 0 (states end 2026-12-27) | — | — | INCONCLUSIVE |
| NHL (kalshi_universe) | `stat_family=Total & quote>=360m` | 31 | 96.8% | 90.0% | 2/2 valid; stable (pos) | 0 (source ends 2026-12-26) | — | — | INCONCLUSIVE |
| NHL (kalshi_universe) | `stat_family=Spread & quote>=360m` | 12 | 91.7% | 89.6% | 1 valid; unstable | 0 | — | — | INCONCLUSIVE |
| NHL (kalshi_universe) | `quote>=360m & side=no` | 27 | 92.6% | 90.5% | 2 valid, mixed | 0 | — | — | INCONCLUSIVE |
| NHL (kalshi_universe) | `quote>=360m & ask>=0.92` | 16 | 93.8% | 93.1% | 1 valid; unstable | 0 | — | — | INCONCLUSIVE |
| NHL (kalshi_universe) | `ask==0.95` | 102 | 93.1% | 95.0% | 3 valid, mixed | 0 | — | — | INCONCLUSIVE |
| NHL (kalshi_universe) | `ask==0.90` | 205 | 88.8% | 90.0% | 3/3 valid; stable (neg) | 0 | — | — | INCONCLUSIVE |
| NHL (fs book_contract) | `rest_b=3d+ & market_s=points` | 115 | 87.8% | 88.3% | 3 valid, mixed | 0 (no holdout by design) | — | — | INCONCLUSIVE |
| NHL (fs book_contract) | `market_s=points & ask_b=0.86-0.92` | 166 | 85.5% | 89.5% | 3/3 valid; stable (neg) | 0 | — | — | INCONCLUSIVE |
| NHL (fs book_contract) | `alt_dist_b=0.5+` | 401 | 84.8% | 88.1% | 3 valid, mixed | 0 | — | — | INCONCLUSIVE |
| NHL (fs book_contract) | `market_s=shots` | 9 | 66.7% | 82.8% | 0 valid | 0 | — | — | INCONCLUSIVE |

Discovery edges (pp): model95+ −2.43, dual-conviction +1.60, dual-agreement **+4.92 (p=0.0458,
smallest new p)**, exact-85 +1.42, exact-90 +1.86, exact-94 +1.24, early-sub90 **+11.15
(p=0.113)**, early-prop_pts **+13.54 (p=0.056, 6 games)**, spread-b2b +5.92 (n=13),
prop_ast-rest3+ −5.10, sideYES-high −6.43, floor +0.46, fallback −1.93, blend −0.47,
live-tied −11.50 (n=8), live-P3 +11.50 (n=8); Kalshi: early-Total **+6.77 (p=0.074, stable)**,
early-Spread +2.08, early-NO +2.11, early-high +0.62, ask95 −1.86, ask90 −1.22 (stable neg);
fs: rest3+points −0.46, points-86-92 −3.93 (stable neg), alt-dist −3.28, shots −16.10 (n=9).

## Red-team of frozen prior candidates (robustness diagnostics, discovery-only)

Not new variants — alternative inference on candidates frozen by earlier passes (game-cluster p
reproduces the published value in every case; date-cluster p and leave-one-date jackknife added).
No holdout re-scoring; no multiplicity burden (no new claims).

| ID | Frozen candidate (pass) | n | Edge | p (game cluster) | p (date cluster) | Dates +/- | LOO edge range | Max date share | Robustness verdict |
|---|---|---:|---:|---:|---:|---|---|---:|---|
| RT1 | `placed_et_hour 12-13` (r5) | 162 | +7.51pp | 0.0050 | **0.1643** | 4/1 | +6.1..+8.4pp | 51.8% | **FRAGILE** — significance is a within-date artifact; 5 dates only. Do not deploy. |
| RT2 | `n_tickets==1` (r5) | 549 | +2.18pp | 0.1226 | 0.1751 | 14/6 | +1.5..+2.9pp | 41.5% | Consistently positive, never significant — forward hypothesis only. |
| RT3 | `opp_b2b & side=no & price .89-.95` (r1) | 87 | +2.02pp | 0.4010 | 0.3815 | 4/2 | +0.6..+2.8pp | 76.7% | Weak and date-concentrated — not confirmed. |
| RT4 | `rest_days >= 3 & price .90-.95` (r1) | 78 | +4.74pp | 0.1307 | **0.0789** | **11/1** | +5.1..+8.1pp | 40.0% | **Most robust positive** — best forward candidate; still fails multiplicity. |
| RT5 | `quote >=360m` (r5 kalshi) | 43 | +5.47pp | 0.1185 | 0.1803 | 3/1 | +4.5..+6.9pp | 69.4% | Positive but one date carries 69% of signal — fragile. |
| RT6 | `close_ml_b=<0.45` (413 ledger, only global BH+Bonferroni passer) | 64 | −16.92pp | 0.0304 | 0.0304 | 5/9 | −19.9..−13.6pp | 29.7% | Robust in-sample (LOO game p≤0.054, no flip) but **63/64 rows are 2023-24 book contracts**, 14 games, not Kalshi, no holdout — not transportable. |

Mask reconstruction check: RT3/RT4 use the r1 band convention (lower bound exclusive: price>0.89
and price>0.90), reproducing r1's published n=87/+2.02pp and n=78/+4.74pp exactly; RT1/RT2/RT5
reproduce r5's n=162/549/43; RT6 reproduces the ledger's n=64/−16.92pp.

## Multiple-testing ledger (this refill)

- New family: m = 26 (all with non-null discovery p). BH q=0.10 rank-1 threshold = 0.00385;
  smallest new p = 0.0458 (`abs(model_p-cal_p)<0.03`) → **0 pass**. Bonferroni 0.05/26 = 0.00192
  → **0 pass**.
- Global cumulative family: m = 535 (509 prior p + 26 new). Global smallest p = 0.0001056
  (pre-existing historical `close_ml_b=<0.45`) passes global BH (rank-1 threshold 0.000187) but
  is above global Bonferroni (0.05/535 = 9.35e-05); **none of the 26 new variants passes global
  BH or Bonferroni**.
- Ledger: `research/freebuff_runs/gb200_014_r6_work/multiple_testing_ledger_r6.jsonl`
  (per-variant p, n, games, edge, fold flags, BH/Bonferroni flags for new-family and global).
- Estimator unchanged from r1–r5 for comparability: two-sided cluster-robust score test of
  H0 mean(hit − price) = 0, clustered by `game_key` (real), `game` (Kalshi), `gid` (fs).

## Method red-team notes (schema / coverage limits recorded so they are not re-proposed)

- `rest_days` / `b2b` are **100% null on `mtype=total` discovery legs** (all other mtypes 100%
  covered) — rest×total splits are impossible on this extract; `mtype=total & rest_*` cells were
  dropped before scoring (n=0 by schema, not by outcome).
- `cal_p` is capped at 0.95 (max observed 0.950000); `cal_p>=0.95 & price<=0.92` has n=0 —
  replaced by the dual-source cells R02/R03, which are the meaningful calibration-level tests.
- `game_margin`, `act_min`, `act_starter`, `blowout20` are post-game or all-null fields and were
  **not** used as pregame filters (leakage guard; `blowout20` is null on 100% of rows anyway).
- The pipeline tags (`p_source`, `floor_rule`) and the live game-state join only cover
  2026-12-02..2026-12-22 / 2026-12-09..2026-12-27 respectively → 1 valid fold and 0 holdout rows
  by construction; their verdicts are INCONCLUSIVE by coverage. Live-state join matched 60/80
  discovery live legs (period: P1=6, P2=46, P3=8; |margin|: 0→8, 1→48, 2→4) via game_key ET
  date + team-pair matching (the jsonl `event_id` namespace differs from `live_states` event_id —
  NHL.com vs ESPN IDs — recorded after the first join attempt returned 0 overlap).
- Kalshi fine early-quote: player props are never quoted ≥360m before start (n=0), so the early
  line dimension exists only for Totals/Spreads in that source.
- fs high-ask rows are 522/536 from 2023-24 (recent seasons have almost no ≥0.80 book asks);
  fs cells are historical book evidence only (all `price_source == book_contract`, `fair != ask`,
  real vig) — reported separately, never as Kalshi ROI/EDGE.
- ET handling: game/placement hours use full timestamps converted to America/New_York; no raw UTC
  date slicing anywhere. `placed_date`/`date` fields are used as provided date keys.

## Verdict rule (fixed before holdout scoring, unchanged from r1–r5)

CONFIRMED requires discovery BH/Bonferroni significance (new family) + fold stability + holdout
n≥10 and ≥5 games + same edge sign + holdout p≤0.10. NOT CONFIRMED when holdout n≥10 and ≥5 games
but discovery fails multiplicity/fold stability or the sign does not replicate. INCONCLUSIVE
otherwise (holdout 0 rows, n<10, or <5 games). Freeze discipline: discovery script asserts the
date cut, writes `frozen_rules.json`; a separate script scores the frozen rules once on the
holdout. No holdout outcome was used to choose, drop, or tune any variant.

## Bottom line for the 4:30 AM NHL ladder

**No new NHL 80–95c sub-market filter is CONFIRMED; deploy none of the 26 rules above as a proven
edge.** This extends the cumulative lane conclusion (537 variants tested, 0 confirmed real-Kalshi
filters). The red-team is the actionable part tonight: **do not treat `placed_et_hour 12-13` as
real** (its p=0.005 collapses to 0.164 under date clustering), keep `n_tickets==1` and
`quote >=360m` as forward hypotheses only, and put `rest_days >= 3 & price >0.90` at the top of
the forward-test list (11/12 positive dates, date-cluster p=0.079, no jackknife sign flip) — still
unconfirmed. The single global BH cell (`close_ml_b=<0.45`) is a 2023-24 book artifact, not a
Kalshi edge. For tonight's ladder, the per-leg 80–95% band has no confirmed sub-market shortcut in
this lane; keep using the already-vetted main-line grading and treat every cell here as
hypothesis, not edge.

## Guardrails

- NHL only; never pooled with NBA/NFL/NCAAB/NCAAF. All prices are real Kalshi ticket prices for
  real-leg variants and real Kalshi asks for the Kalshi-universe variants; fs rows are real-vig
  `book_contract` (fair ≠ ask) reported separately as historical book evidence. **No
  `fs_parlay_legs` `translated_main_fair` rows are used anywhere; no synthetic-ask ROI/EDGE
  claim; no maker-priced claim, so no maker-fill adverse-selection simulation was required.**
- Holdout (placed ≥ 2026-12-28) was excluded from all selection and tuning; scored once after
  freezing. Robustness diagnostics (red-team) ran on discovery only — no second holdout look.
- No DB opened, no `.db` read, no live model/`picks.py`/recorder/`:8787`/trading API touched, no
  bets or orders, no git commit/push, no secrets read or printed. Compute was local and
  lightweight (1,049-row real band + 2,203-row Kalshi + 427-row fs band + 15.8k-row NHL
  live-state parse; well under the 512 MB local cap and the ≥3 GiB memory floor), so no fleet
  offload was needed. Work-dir size 132 KB.

## Files

- `research/freebuff_runs/gb200_014_r6_work/gb200_014_r6_rules.py` — loaders (discovery/holdout
  separated, pipeline tags, live-state join), variant definitions, scoring helpers, prior-ledger
  collector (includes r5 + sweep cells)
- `research/freebuff_runs/gb200_014_r6_work/gb200_014_r6_discovery.py` — discovery-only scoring,
  novelty assertion, rule freeze, BH/Bonferroni ledger
- `research/freebuff_runs/gb200_014_r6_work/gb200_014_r6_holdout.py` — one-time frozen-rule
  holdout scoring + verdicts
- `research/freebuff_runs/gb200_014_r6_work/gb200_014_r6_redteam.py` — robustness diagnostics
  for the 6 frozen prior candidates
- `research/freebuff_runs/gb200_014_r6_work/discovery_results.json`, `holdout_results.json`,
  `frozen_rules.json`, `redteam_results.json`, `multiple_testing_ledger_r6.jsonl`
- This report: `research/gb200_zero_miss/lane_reports/00_FBQ-GB200-014-R1_refill6.md`
  (copy: `research/freebuff_runs/gb200_014_r6_work/00_FBQ-GB200-014-R1_refill6.md`)
- Read-only inputs: `research/gb200_zero_miss/inputs/real_distinct_legs.parquet`,
  `kalshi_legs_85_95.csv.gz`, `fs_parlay_legs.parquet`, `real_legs_preholdout.jsonl`,
  `live_states_preholdout.jsonl`; prior ledgers: `research/freebuff_runs/gb200_014_work/variant_ledger.csv`
  (413), `gb200_014_r1_work/results.json` (8), `gb200_014_r2_work/discovery_results.json` (14),
  `gb200_014_r3_work/discovery_results.json` (23), `gb200_014_r4_work/discovery_results.json` (19),
  `gb200_014_r5_work/discovery_results.json` (34),
  `research/gb200_zero_miss/outputs/leg_filter_scan_nhl.csv` (436 sweep cells),
  `leg_filter_stability_discovery.csv`, `leg_filter_eval.json`
