# 00_FBQ-GB200-014-R1_refill7 — GB200-014 refill pass 7 (r7): NHL sub-markets (F_submarkets)

**Lane:** 00_FBQ-GB200-014-R1 refill pass 7 (r7) (F_submarkets, NHL only) · **Date:** 2026-12-30
**Research only — no bets, no orders, no live model/process/trading changes, no DB writes.**

This is a new versioned report. `GB200-014.md`, `GB200-014-R1.md`,
`00_FBQ-GB200-014-R1.md`, `_refill2` … `_refill6`, the sweep ledgers in
`research/gb200_zero_miss/outputs/`, and all prior work were read only and are unchanged
(no-overwrite guard checked: target path is not git-tracked and did not exist before this run).

## Summary

- **Universe:** NHL only (never pooled). Primary source
  `research/gb200_zero_miss/inputs/real_distinct_legs.parquet`, price band `0.80 <= price <= 0.95`
  (real Kalshi ticket legs). Discovery (`is_holdout == 0`): **1,049 legs, 168 games, 23 dates**
  (2026-10-29..2026-12-27). Holdout (`is_holdout == 1`): **44 legs, 17 games, 2 dates**
  (2026-12-28..2026-12-29). The discovery script asserted `placed_date < 2026-12-28` on every
  scored row; the holdout script asserted `placed_date >= 2026-12-28` before scoring.
- **Refill scope (new variants only; no prior test repeated):** **23 NEW variants = 14 real-leg +
  6 Kalshi-universe + 3 historical fs.** All 23 rule strings were asserted absent from the 951 prior
  strings/rules (413 ledger + r1 8 + r2 14 + r3 23 + r4 19 + r5 34 + r6 26 + sweep cells) at runtime
  (0 collisions). New untapped dimensions: exact price cents 0.86–0.89 and 0.91–0.93 (0.80/0.85/0.90/
  0.94/0.95 were tested), own-rest × opponent-b2b rest-advantage spots, b2b × side=no, fine `model_p`
  bands below/inside the tested ≥0.93/≥0.95 cells, `prop_pts` high-price, untagged-leg pipeline flag
  (`tag` missing, previously untested), Kalshi exact asks 0.86/0.93/0.94, game_total×1c-tight and
  game_total/NO × 60–120m quote window, and fs rest=2d / high-ask / b2b × points cells.
- **Result: 0 CONFIRMED, 0 NOT CONFIRMED, 23 INCONCLUSIVE.** No NHL 80–95% sub-market filter in
  this family is confirmed. Every verdict is INCONCLUSIVE by the fixed rule because no variant
  reaches holdout n≥10 and ≥5 games (largest holdout n is R05 at n=7, 6 games; all Kalshi/fs
  sources have 0 holdout rows by coverage).
- **Two new variants pass discovery multiplicity** (new family m=23, BH q=0.10 rank-1 threshold
  0.00435; Bonferroni 0.05/23 = 0.00217):
  - **R05 `price==0.91`**: n=73, 72/73 hits (98.63%), price 91.0%, edge **+7.63pp**, cluster
    p=0.0001, 3/3 discovery folds positive. It is the only new variant that also passes **global**
    BH (m=558, rank-1 threshold 0.000179; p=0.0001 < 0.000179) but is above global Bonferroni
    (8.96e-5). On the holdout it is **n=7, 6/7 (85.7%), edge −5.29pp, p=0.66** — thin and opposite
    sign; verdict **INCONCLUSIVE** (n<10).
  - **R12 `model_p 0.90-0.95`**: n=238, 225/238 hits (94.54%), price 89.24%, edge **+5.29pp**,
    p=0.001, 3/3 folds positive. Holdout n=0 (model_p coverage ends before the holdout) →
    **INCONCLUSIVE** by coverage.
- **Red-team of 7 frozen/prior candidates (discovery-only robustness; alternative clustering +
  leave-one-date jackknife, no new claims):** the two r7 discovery passers are the most robust
  cells in the lane — **R05 `price==0.91`** (14/15 dates positive, date-cluster p=0.0059, LOO
  edge +7.4..+9.0pp, max date share 19%; **but holdout sign flip on 7 legs**) and
  **R12 `model_p 0.90-0.95`** (9/11 dates positive, date-cluster p=0.029, LOO p≤0.0085, no sign
  flip; no holdout coverage). The earlier candidates are all weak/unstable under date clustering:
  `obscure=obscure & side=no` p=0.55 (edge −0.77pp, LOO sign flip), `price>=0.93 & side=no`
  p=0.40 (edge −1.61pp), `n_tickets>=5` p=0.50 (edge −0.70pp, 7 dates, 98% date concentration),
  `start_et_hour 19-20` p=0.39 (edge +1.49pp, never significant), `mtype=prop_ast` p=0.29 (edge
  −5.32pp, 81% in one date, only 12 games). None should be deployed.
- **Variant count: 23 new variants this refill — cumulative lane: 560 rules tested = 537 prior +
  23 new (558 with a non-null discovery p: 535 prior + 23 new).** Ledger:
  `research/freebuff_runs/gb200_014_r7_work/multiple_testing_ledger_r7.jsonl`.
- **Bottom line for the 4:30 AM ladder:** no NHL 80–95c filter is CONFIRMED. The descriptive
  forward hypothesis to watch is `price==0.91` (strong in discovery, robust to date-cluster and
  jackknife, but the 7 holdout legs did not replicate it — treat as unconfirmed), and
  `model_p 0.90-0.95` (strong discovery, no holdout coverage). Deploy neither as a proven edge.

## Candidate filters (sport, rule, discovery n / hit / price, fold stability, holdout n / hit / price, verdict)

Fold column: valid discovery date-tertile folds (n≥8, ≥3 games) / folds with the same sign;
"stable" = ≥2 valid folds with identical edge sign. Real cuts 2026-11-21 / 2026-12-08; Kalshi
cuts 2026-11-14 / 2026-12-03; fs cuts 2023-12-27 / 2024-02-24.

| Sport | Rule | Discovery n | Discovery hit | Discovery price | Fold stability | Holdout n | Holdout hit | Holdout price | Verdict |
|---|---|---:|---:|---:|---|---:|---:|---:|---|
| NHL | `price==0.86` | 67 | 89.55% | 86.0% | 3 valid; mixed | 0 | — | — | INCONCLUSIVE |
| NHL | `price==0.87` | 74 | 90.54% | 87.0% | 3 valid; mixed | 3 | 100.0% | 87.0% | INCONCLUSIVE |
| NHL | `price==0.88` | 92 | 88.04% | 88.0% | 3 valid; mixed | 4 | 100.0% | 88.0% | INCONCLUSIVE |
| NHL | `price==0.89` | 103 | 89.32% | 89.0% | 3 valid; mixed | 3 | 100.0% | 89.0% | INCONCLUSIVE |
| NHL | `price==0.91` | 73 | 98.63% | 91.0% | 3/3 valid; stable (pos) | 7 | 85.7% | 91.0% | INCONCLUSIVE |
| NHL | `price==0.92` | 71 | 92.96% | 92.0% | 3 valid; mixed | 2 | 100.0% | 92.0% | INCONCLUSIVE |
| NHL | `price==0.93` | 70 | 88.57% | 93.0% | 2 valid; stable (neg) | 6 | 66.7% | 93.0% | INCONCLUSIVE |
| NHL | `rest_days>=3 & opp_b2b==True` | 45 | 93.33% | 89.38% | 1 valid; unstable | 2 | 100.0% | 89.0% | INCONCLUSIVE |
| NHL | `b2b==False & opp_b2b==True & rest_days>=2` | 86 | 94.19% | 89.08% | 2 valid; stable (pos) | 3 | 100.0% | 89.33% | INCONCLUSIVE |
| NHL | `b2b==True & side=no` | 203 | 93.10% | 87.92% | 2 valid; stable (pos) | 4 | 100.0% | 91.25% | INCONCLUSIVE |
| NHL | `model_p<0.85` | 107 | 82.24% | 84.26% | 2 valid; mixed | 0 | — | — | INCONCLUSIVE |
| NHL | `model_p 0.90-0.95` | 238 | 94.54% | 89.24% | 3/3 valid; stable (pos) | 0 | — | — | INCONCLUSIVE |
| NHL | `mtype=prop_pts & price>=0.92` | 94 | 94.68% | 93.12% | 2 valid; mixed | 0 | — | — | INCONCLUSIVE |
| NHL | `tag is missing (untagged leg)` | 410 | 88.78% | 87.05% | 2 valid; mixed | 0 | — | — | INCONCLUSIVE |
| NHL (kalshi_universe) | `ask==0.86` | 207 | 86.96% | 86.0% | 3 valid; mixed | 0 (source ends 2026-12-26) | — | — | INCONCLUSIVE |
| NHL (kalshi_universe) | `ask==0.93` | 216 | 91.67% | 93.0% | 3 valid; mixed | 0 | — | — | INCONCLUSIVE |
| NHL (kalshi_universe) | `ask==0.94` | 166 | 89.76% | 94.0% | 3/3 valid; stable (neg) | 0 | — | — | INCONCLUSIVE |
| NHL (kalshi_universe) | `leg_type=game_total & width_b=1c` | 568 | 89.44% | 89.55% | 3 valid; mixed | 0 | — | — | INCONCLUSIVE |
| NHL (kalshi_universe) | `leg_type=game_total & quote 60-120m` | 432 | 89.35% | 89.74% | 2 valid; stable (neg) | 0 | — | — | INCONCLUSIVE |
| NHL (kalshi_universe) | `side=no & quote 60-120m` | 392 | 91.58% | 89.83% | 2 valid; stable (pos) | 0 | — | — | INCONCLUSIVE |
| NHL (fs book_contract) | `rest_b=2d & market_s=points` | 253 | 83.00% | 88.22% | 3/3 valid; stable (neg) | 0 (no holdout) | — | — | INCONCLUSIVE |
| NHL (fs book_contract) | `market_s=points & ask_b=0.92-0.95` | 107 | 89.72% | 93.61% | 3 valid; mixed | 0 | — | — | INCONCLUSIVE |
| NHL (fs book_contract) | `b2b_s=b2b & market_s=points` | 50 | 86.00% | 88.00% | 2 valid; stable (neg) | 0 | — | — | INCONCLUSIVE |

Discovery edges (pp): exact cents 0.86 +3.55, 0.87 +3.54, 0.88 +0.04, 0.89 +0.32, **0.91 +7.63
(p=0.0001)**, 0.92 +0.96, 0.93 −4.43; rest-advantage +3.96 (n=45, 6 games) and rested-vs-b2b
+5.10 (p=0.064, 2 folds); b2b & NO +5.18 (p=0.018, 2 folds); model_p<0.85 −2.02; **model_p 0.90-0.95
+5.29 (p=0.001, 3 folds)**; prop_pts high-price +1.56; untagged +1.73; Kalshi ask 0.86 +0.96,
0.93 −1.33, 0.94 −4.24 (p=0.081, fold-stable neg); game_total 1c-width −0.11; game_total 60-120m
−0.39; NO 60-120m +1.75; fs rest2d-points −5.22 (p=0.065, fold-stable neg), high-ask points −3.89,
b2b points −2.00.

## Red-team of frozen prior candidates (robustness diagnostics, discovery-only)

Alternative inference on candidates frozen by earlier passes (game-cluster p reproduces the
published order of magnitude; date-cluster p and leave-one-date jackknife added). No holdout
re-scoring; no new claims, so no multiplicity burden. r6 already red-teamed `placed_et_hour 12-13`,
`n_tickets==1`, `opp_b2b & side=no & price .89-.95`, `rest_days >= 3 & price .90-.95`,
`quote >=360m`, `close_ml_b=<0.45`; this pass red-teams a different set.

| ID | Candidate (pass) | n | Edge | p (game cluster) | p (date cluster) | Dates +/- | LOO edge range | Max date share | Robustness verdict |
|---|---|---:|---:|---:|---:|---|---|---:|---|
| RT1 | `obscure=obscure & side=no` (r3) | 290 | −0.77pp | 0.7097 | 0.5465 | 10/6 | −1.15..+0.07pp | 109%* | **Weak/unstable** — LOO sign flip, not significant. |
| RT2 | `price>=0.93 & side=no` (r3) | 166 | −1.61pp | 0.4846 | 0.3974 | 9/4 | −2.33..−0.53pp | 74.9% | Consistently negative but not significant — caution only. |
| RT3 | `n_tickets>=5` (r4) | 134 | −0.70pp | 0.8555 | 0.5032 | 3/3 | −1.50..−0.04pp | 97.9% | 7 dates, 98% concentrated — not usable. |
| RT4 | `start_et_hour 19-20` (r4) | 539 | +1.49pp | 0.4079 | 0.3894 | 14/6 | +0.56..+2.42pp | 68.1% | Positive, never significant — not usable. |
| RT5 | `mtype=prop_ast` (r1) | 65 | −5.32pp | 0.2392 | 0.2850 | 1/4 | −11.5..−1.6pp | 81.2% | Negative but 12 games / 5 dates, one-date-heavy — caution only. |
| RT6 | `price==0.91` (r7) | 73 | **+7.63pp** | **0.0001** | **0.0059** | **14/1** | +7.36..+9.00pp | 19.4% | **Discovery-robust** (LOO p≤0.0005, no flip) — **but holdout n=7 / 6 hits / −5.29pp (sign flip)**; unconfirmed. |
| RT7 | `model_p 0.90-0.95` (r7) | 238 | **+5.29pp** | **0.0010** | **0.0293** | **9/2** | +4.77..+6.09pp | 32.6% | **Discovery-robust** (LOO p≤0.0085, no flip); **no holdout coverage** — unconfirmed. |

\*max_date_share >100% means the largest single-date sum exceeds the net total (dates with
opposite signs partly cancel); it signals date concentration.

## Multiple-testing ledger (this refill)

- New family: m = 23 (all 23 have non-null discovery p).
  - BH q=0.10: rank-1 threshold 0.00435 → **2 pass** (R05 `price==0.91`, p=0.0001; R12
    `model_p 0.90-0.95`, p=0.0010).
  - Bonferroni 0.05/23 = 0.00217 → **2 pass** (same two).
  - After the fixed verdict rule (needs holdout n≥10, ≥5 games, same sign, holdout p≤0.10):
    **0 CONFIRMED, 0 NOT CONFIRMED, 23 INCONCLUSIVE**.
- Global cumulative family: m = 558 (535 prior p + 23 new).
  - Global BH q=0.10 rank-1 threshold = 0.000179 → R05 (0.0001) passes; **1 of 23 new passes
    global BH** (R12 p=0.0010 does not).
  - Global Bonferroni 0.05/558 = 8.96e-05 → **0 pass** (R05 0.0001 > 8.96e-05).
  - Global smallest p remains the pre-existing historical `close_ml_b=<0.45` (0.0001056); now
    R05 (`price==0.91`, 0.0001) is smaller.
- Ledger: `research/freebuff_runs/gb200_014_r7_work/multiple_testing_ledger_r7.jsonl`
  (per-variant n, games, hit, price, edge, p, fold flags, BH/Bonferroni new-family flags, global
  family size).

## Method and red-team notes

- **Estimator:** two-sided cluster-robust score test of H0 mean(hit − price) = 0, clustered by
  `game_key` (real), `game` (Kalshi), `gid` (fs); unchanged from r1–r6 for comparability.
- **Folds:** discovery date tertiles; valid fold needs n≥8, ≥3 games; stability = ≥2 valid folds
  with the same edge sign.
- **Verdict rule (fixed before holdout scoring):** CONFIRMED requires discovery BH/Bonferroni
  significance (new family) + fold stability + holdout n≥10 and ≥5 games + same edge sign +
  holdout p≤0.10. NOT CONFIRMED when holdout n≥10 and ≥5 games but discovery fails
  multiplicity/fold stability or the sign does not replicate. INCONCLUSIVE otherwise (holdout
  0 rows, n<10, or <5 games).
- **Freeze discipline:** `gb200_014_r7_discovery.py` asserts `placed_date < 2026-12-28` and writes
  `frozen_rules.json`; `gb200_014_r7_holdout.py` loads holdout rows separately and scores the
  frozen rules once. No holdout outcome was used to choose, drop, or tune any variant.
- **Coverage limits recorded:** the Dec 28–29 holdout has 0 prop legs and 0 rows with `tag`
  missing, 0 rows with `model_p < 0.95` coverage (model_p 0.90-0.95 → n=0), so those verdicts are
  INCONCLUSIVE by coverage. Kalshi and fs extracts end before the holdout (2026-12-26 and April
  2026), so they have no holdout rows.
- **ET handling:** full timestamps converted to America/New_York; no raw UTC date slicing.
  `placed_date` is used as the provided date key and asserted per the holdout cut.

## Guardrails

- NHL only; never pooled with NBA/NFL/NCAAB/NCAAF. Real legs use real Kalshi ticket prices; Kalshi
  universe uses real Kalshi asks; fs rows are real-vig `book_contract` (fair ≠ ask), reported
  separately as historical book evidence. **No `fs_parlay_legs` `translated_main_fair` rows are
  used; no synthetic-ask ROI/EDGE claim.** No maker-priced claim, so no maker-fill
  adverse-selection simulation was required.
- Holdout (placed ≥ 2026-12-28) was excluded from all selection and tuning; scored once after
  freezing. Red-team diagnostics ran on discovery only — no second holdout look.
- No DB opened, no `.db` read, no live model/`game_model.py`/`picks.py`/recorder/`:8787`/trading
  API touched, no bets or orders, no git commit/push, no secrets read or printed. Compute was local
  and lightweight (1,049-row real band + 2,203-row Kalshi + 427-row fs; well under the 512 MB
  local cap and the ≥3 GiB memory floor), so no fleet offload was needed.

## Files

- `research/freebuff_runs/gb200_014_r7_work/gb200_014_r7_rules.py` — loaders, variant definitions, scoring, prior-ledger collector (includes r6 + sweep cells)
- `research/freebuff_runs/gb200_014_r7_work/gb200_014_r7_discovery.py` — discovery-only scoring, novelty assertion, rule freeze, BH/Bonferroni ledger
- `research/freebuff_runs/gb200_014_r7_work/gb200_014_r7_holdout.py` — one-time frozen-rule holdout scoring + verdicts
- `research/freebuff_runs/gb200_014_r7_work/gb200_014_r7_redteam.py` — robustness diagnostics for 7 prior/new candidates
- `research/freebuff_runs/gb200_014_r7_work/discovery_results.json`, `holdout_results.json`, `frozen_rules.json`, `redteam_results.json`, `multiple_testing_ledger_r7.jsonl`
- This report: `research/gb200_zero_miss/lane_reports/00_FBQ-GB200-014-R1_refill7.md`
  (copy: `research/freebuff_runs/gb200_014_r7_work/00_FBQ-GB200-014-R1_refill7.md`)
- Read-only inputs: `research/gb200_zero_miss/inputs/real_distinct_legs.parquet`,
  `kalshi_legs_85_95.csv.gz`, `fs_parlay_legs.parquet`; prior ledgers: `gb200_014_work/variant_ledger.csv`,
  `gb200_014_r1_work/results.json`, `gb200_014_r2..r6_work/discovery_results.json`,
  `research/gb200_zero_miss/outputs/leg_filter_scan_nhl.csv`.
