# 00_FBQ-GB200-014-R3 — GB200-014 refill pass 3 (R3): NHL sub-markets (F_submarkets)

**Lane:** 00_FBQ-GB200-014-R3 (F_submarkets, **NHL only**) · **Date:** 2026-12-30
**Research only — no bets, no orders, no live model/process/trading changes, no DB writes, no git operations.**

This is a new versioned report. `GB200-014.md`, `GB200-014-R1.md`, `00_FBQ-GB200-014-R1.md`,
`00_FBQ-GB200-014-R1_refill2`…`_refill7`, the prior GB-200 lane reports, and the sweep ledgers in
`research/gb200_zero_miss/outputs/` were read only and are unchanged. No-overwrite guard checked:
target path did not exist and is not git-tracked.

## Summary

- **Universe:** NHL only (never pooled). Primary source
  `research/gb200_zero_miss/inputs/real_distinct_legs.parquet`, price band `0.80 <= price <= 0.95`
  (real Kalshi ticket legs). Discovery (`is_holdout == 0`): **1,049 legs, 168 games, 23 dates**
  (2026-10-29..2026-12-27). Holdout (`is_holdout == 1`): **44 legs, 17 games, 2 dates**
  (2026-12-28..2026-12-29). Supporting sources (separate, never pooled): Kalshi 85–95c pregame
  universe **2,203 NHL quotes** (2026-10-21..2026-12-26; ends before holdout) and historical
  `fs_parlay_legs` NHL **real-vig `book_contract`** rows **427** (2023-10-10..2026-04-16; no
  holdout by design).
- **Refill scope (new variants only; no prior identical test repeated):** **27 NEW variants =
  15 real-leg + 7 Kalshi-universe + 5 historical fs.** Every rule string was asserted absent from
  **974 prior lane-014 rule strings** (including the 436 sweep cells) and from **3,353 exact rule
  strings in the adjacent GB200-009 NHL lane ledgers**; the assertion passed at runtime
  (0 collisions). New untapped dimensions: pipeline `tag` presence/category (previously only
  `tag is missing` was tested), `home_away` × rest/b2b/n_tickets, `mtype2=alt_spread & side=no`,
  joint high `model_p >=0.90 & cal_p >=0.90`, `cal_p missing & model_p >=0.90`, near-start
  `lead_h<0.5 & price>=0.90`, `prop_goal & n_tickets>=2`; Kalshi mid/late quote windows,
  exact asks 91c/92c, bid thresholds, and game-total NO ask/time cells; fs team goal-rate,
  closing total, and PP-share × closing-moneyline cells.
- **Result: 0 CONFIRMED, 5 NOT CONFIRMED, 22 INCONCLUSIVE.** No NHL 80–95% sub-market filter
  in this pass is confirmed. The 5 NOT CONFIRMED rules reached holdout n≥10 and ≥5 games and
  failed either discovery multiplicity/fold stability or holdout replication. All other rules
  are INCONCLUSIVE because holdout n<10 or the source has 0 holdout rows (Kalshi/fs coverage
  ends before the holdout; no holdout `model_p` coverage in the scored cells).
- **Multiple testing:** new family `m=27` (all with a discovery p): BH q=0.10 rank-1 threshold
  **0.003704**, Bonferroni 0.05/27 = **0.001852**.
  - **N13 `cal_p missing & model_p>=0.90`** is the only new-family BH passer: discovery 153 legs,
    44 games, **5 dates**, 95.42% hit vs 89.92c price, **+5.51pp**, cluster p=0.0026, 2/2 valid
    folds positive. It is above new-family Bonferroni, does **not** pass global BH
    (rank-1 0.000171), and has **0 holdout rows** (no holdout `cal_p missing & model_p>=0.90`
    coverage) → **INCONCLUSIVE**.
  - No new variant passes new-family Bonferroni or global BH/Bonferroni. Global cumulative
    family = **585** = 558 prior non-null p + 27 new.
- **Cumulative lane count:** **587 variants tested = 560 prior + 27 new** (585 with a non-null
  discovery p = 558 prior + 27 new). Ledger:
  `research/freebuff_runs/gb200_014_R3_nhl_F_submar_work/multiple_testing_ledger_r3.jsonl`.
- **Red-team of six prior candidates + two new positives (discovery-only; no new claims):**
  - **RT1 `price==0.91`** remains the strongest descriptive cell in the lane (73 legs, 98.63%,
    +7.63pp, game p=0.0001, date p=0.0059, 14/15 dates positive, no LOO sign flip, 19% max date
    share; excluding `market_fallback` leaves 63/63 hits, 14 dates). **But** independent sources
    do not corroborate it: Kalshi `ask==0.91` n=207, 92.75% vs 91.0c = **+1.75pp** (game p=0.33,
    date p=0.28); fs near-91c n=25, 92.0% vs 90.91c = **+1.09pp** (p=0.84). Prior r7 holdout
    was 6/7 (85.7%, −5.29pp). Treat as unconfirmed, not a proven edge.
  - **RT2 `model_p 0.90-0.95`** is robust to excluding price-91 legs (n=203, +4.66pp, game
    p=0.008, date p=0.036), but is concentrated in `cal_p missing` rows (n=123, +7.45pp, only
    5 dates, date p=0.071); `cal_p present` is only +2.99pp (p=0.22). No holdout model coverage.
  - **RT3 `b2b==True & side=no`** and **RT4 `opp_b2b==True & side=no`** fail date clustering
    (p_date 0.116 / 0.145; 61% / 65% of signal in one date). The fs `opp_b2b & side=NO` analog is
    negative (n=45, −5.55pp, p=0.25). Do not deploy.
  - **RT5 `n_tickets==1 & mtype=prop_pts`** is modest and stable on date clustering (n=399,
    +3.20pp, p_date=0.045, 11/14 dates positive), but has no holdout prop coverage.
  - **RT6 `n_tickets<=2 & price 0.89-0.92`** is largely the 91c tick: excluding price 91 leaves
    n=184, +1.77pp, p=0.36 (game), whereas the price-91 subset is 57/57, +9.00pp.
  - **RT7 (new N13)** is positive but only **5 dates** (date p=0.065, 44% max date share) and
    0 holdout rows. **RT8 (new N08 `away & b2b`)** is date-fragile (game p=0.012, date p=0.138,
    63% one date; holdout 5/5 on only 4 games).
- **Bottom line for the 4:30 AM ladder:** no NHL 80–95c sub-market rule in this pass is
  CONFIRMED. The descriptive leads are the isolated 91c tick (cross-source unconfirmed),
  high model-only rows (5 dates, no holdout coverage), and away-back-to-back (date-fragile).
  Deploy none as a proven edge.

## Candidate filters (sport, rule, discovery n / hit / price, fold stability, holdout n / hit / price, verdict)

Fold column: valid discovery date-tertile folds (n≥8, ≥3 games) / fold edge signs; "stable" =
≥2 valid folds with identical edge sign. Real cuts 2026-11-21 / 2026-12-08; Kalshi cuts
2026-11-14 / 2026-12-03; fs cuts 2023-12-27 / 2024-02-24.
Verdict rule fixed before holdout scoring: CONFIRMED requires new-family BH or Bonferroni,
fold-stable discovery, holdout n≥10 and ≥5 games, same edge sign, holdout p≤0.10. NOT CONFIRMED
if holdout n≥10 and ≥5 games but the other conditions fail. INCONCLUSIVE otherwise.

| Sport | Rule | Discovery n | Discovery hit | Discovery price | Fold stability | Holdout n | Holdout hit | Holdout price | Verdict |
|---|---|---:|---:|---:|---|---:|---:|---:|---|
| NHL | `tag present & side=no` | 614 | 89.41% | 88.55c | 2 valid; stable (+) | 37 | 89.19% | 90.76c | NOT CONFIRMED |
| NHL | `tag present & price>=0.90` | 284 | 92.96% | 92.25c | 2 valid; stable (+) | 31 | 90.32% | 91.90c | NOT CONFIRMED |
| NHL | `tag present & n_tickets>=4` | 145 | 87.59% | 89.33c | 2 valid; mixed | 20 | 85.00% | 91.25c | NOT CONFIRMED |
| NHL | `tag starts D21_` | 144 | 88.89% | 90.55c | 1 valid; unstable | 0 | — | — | INCONCLUSIVE |
| NHL | `tag in GB250b/GB500/Bd` | 96 | 90.62% | 89.01c | 2 valid; mixed | 0 | — | — | INCONCLUSIVE |
| NHL | `tag present & mtype=prop_pts` | 313 | 89.14% | 87.31c | 2 valid; stable (+) | 0 | — | — | INCONCLUSIVE |
| NHL | `home_away=away & rest_days>=3` | 95 | 91.58% | 88.63c | 2 valid; stable (+) | 0 | — | — | INCONCLUSIVE |
| NHL | `home_away=away & b2b==True` | 118 | 94.07% | 87.81c | 2 valid; stable (+) | 5 | 100.0% | 90.00c | INCONCLUSIVE |
| NHL | `home_away=home & b2b==True` | 86 | 90.70% | 88.09c | 2 valid; mixed | 1 | 100.0% | 92.00c | INCONCLUSIVE |
| NHL | `home_away=away & n_tickets>=4` | 98 | 87.76% | 88.09c | 2 valid; mixed | 11 | 81.82% | 92.45c | NOT CONFIRMED |
| NHL | `mtype2=alt_spread & side=no` | 31 | 87.10% | 89.06c | 1 valid; unstable | 15 | 93.33% | 90.00c | NOT CONFIRMED |
| NHL | `model_p>=0.90 & cal_p>=0.90 (both present)` | 52 | 96.15% | 90.92c | 1 valid; unstable | 0 | — | — | INCONCLUSIVE |
| NHL | `cal_p missing & model_p>=0.90` | 153 | 95.42% | 89.92c | 2 valid; stable (+) | 0 | — | — | INCONCLUSIVE |
| NHL | `lead_h<0.5 & price>=0.90` | 46 | 97.83% | 92.89c | 2 valid; stable (+) | 6 | 66.67% | 92.17c | INCONCLUSIVE |
| NHL | `mtype=prop_goal & n_tickets>=2` | 122 | 90.98% | 89.95c | 1 valid; unstable | 0 | — | — | INCONCLUSIVE |
| NHL (Kalshi) | `quote 120-240m` | 59 | 89.83% | 89.37c | 1 valid; unstable | 0 | — | — | INCONCLUSIVE |
| NHL (Kalshi) | `quote 240-360m` | 48 | 85.42% | 89.27c | 2 valid; mixed | 0 | — | — | INCONCLUSIVE |
| NHL (Kalshi) | `ask==0.91` | 207 | 92.75% | 91.00c | 3 valid; mixed | 0 | — | — | INCONCLUSIVE |
| NHL (Kalshi) | `ask==0.92` | 222 | 90.99% | 92.00c | 3 valid; mixed | 0 | — | — | INCONCLUSIVE |
| NHL (Kalshi) | `bid>=0.90` | 780 | 91.54% | 92.91c | 3 valid; mixed | 0 | — | — | INCONCLUSIVE |
| NHL (Kalshi) | `leg_type=game_total & side=no & ask>=0.92` | 249 | 91.16% | 93.14c | 3 valid; stable (−) | 0 | — | — | INCONCLUSIVE |
| NHL (Kalshi) | `leg_type=game_total & side=no & quote 30-120m` | 225 | 91.56% | 91.16c | 2 valid; mixed | 0 | — | — | INCONCLUSIVE |
| NHL (fs) | `f_team_gf10>=3.5` | 54 | 81.48% | 87.53c | 3 valid; mixed | 0 | — | — | INCONCLUSIVE |
| NHL (fs) | `f_team_ga10<=2.4` | 18 | 77.78% | 90.52c | 0 valid; unstable | 0 | — | — | INCONCLUSIVE |
| NHL (fs) | `f_close_tot==6.5` | 196 | 83.16% | 88.09c | 3 valid; mixed | 0 | — | — | INCONCLUSIVE |
| NHL (fs) | `f_close_tot==6.5 & f_close_ml>=0.60` | 49 | 85.71% | 88.45c | 2 valid; stable (−) | 0 | — | — | INCONCLUSIVE |
| NHL (fs) | `f_pp_share>=0.5 & f_close_ml>=0.60` | 42 | 66.67% | 85.17c | 3 valid; stable (−) | 0 | — | — | INCONCLUSIVE |

Notes: Kalshi rows use real Kalshi asks; fs rows use real-vig `book_contract` prices. The fs
`f_pp_share>=0.5 & f_close_ml>=0.60` cell is a negative discovery signal (p=0.0169) but does
not pass new-family BH and has no holdout coverage. Kalshi/fs sources end before the holdout,
so their holdout verdicts are INCONCLUSIVE by coverage, not by a failed holdout test.

## Red-team diagnostics (discovery only; no new claims)

| ID | Candidate | n | Hit | Price | Edge | Game p | Date p | Dates +/- | LOO edge | Sign flip | Max date share | Key weakness / analog |
|---|---|---:|---:|---:|---:|---:|---:|---|---:|---|---:|---|
| RT1 | `price==0.91` | 73 | 98.63% | 91.00c | +7.63pp | 0.0001 | 0.0059 | 14/1 | +7.36..+9.00pp | No | 19.4% | Kalshi ask91 +1.75pp p=0.33; fs ~91c +1.09pp p=0.84; prior holdout 6/7 |
| RT2 | `model_p 0.90-0.95` | 238 | 94.54% | 89.24c | +5.29pp | 0.0010 | 0.0293 | 9/2 | +4.77..+6.09pp | No | 32.6% | Driven by `cal_p missing` (123, 5 dates, p_date=0.071); no holdout model coverage |
| RT3 | `b2b==True & side=no` | 203 | 93.10% | 87.92c | +5.18pp | 0.0179 | 0.1159 | 12/1 | +4.92..+5.61pp | No | 61.1% | Fails date clustering; one date carries 61% |
| RT4 | `opp_b2b==True & side=no` | 210 | 93.81% | 88.37c | +5.44pp | 0.0135 | 0.1453 | 9/3 | +4.56..+5.90pp | No | 64.9% | Fails date clustering; fs analog −5.55pp p=0.25 |
| RT5 | `n_tickets==1 & mtype=prop_pts` | 399 | 90.98% | 87.77c | +3.20pp | 0.0343 | 0.0453 | 11/3 | +2.55..+3.67pp | No | 38.8% | Modest edge; pregame same (+3.27pp); no holdout prop coverage |
| RT6 | `n_tickets<=2 & price 0.89-0.92` | 241 | 93.78% | 90.30c | +3.48pp | 0.0255 | 0.0410 | 13/4 | +2.92..+4.19pp | No | 23.4% | Excluding 91c leaves n=184, +1.77pp, p=0.36 |
| RT7 | `cal_p missing & model_p>=0.90` (new N13) | 153 | 95.42% | 89.92c | +5.51pp | 0.0026 | 0.0654 | 5/0 | +5.01..+6.58pp | No | 43.8% | Only 5 dates; 0 holdout rows; new-family BH pass only |
| RT8 | `home_away=away & b2b==True` (new N08) | 118 | 94.07% | 87.81c | +6.25pp | 0.0120 | 0.1377 | 9/1 | +4.49..+7.58pp | No | 62.9% | Fails date clustering; holdout 5/5 on only 4 games |

## Method / guardrails

- **Freeze discipline:** `gb200_014_R3_discovery.py` asserted `placed_date < 2026-12-28` on every
  discovery row, wrote `frozen_rules.json` plus `frozen_rules.sha256`
  (`f932996441b917f8975ef67ff07375e5fac3221d5cf763691c73872485ae6bfc`), and only then did
  `gb200_014_R3_holdout.py` load holdout rows and score the frozen rules once. No holdout
  outcome was used to choose, tune, add, or drop a variant. Red-team checks ran on discovery
  only; no second holdout look was made.
- **ET handling:** full UTC timestamps converted to America/New_York; no raw UTC date slicing.
  `placed_date` was used as the provided date cut key and asserted per the holdout cut.
- **Multiplicity:** all 27 new variants are in the new-family BH/Bonferroni ledger; global
  family includes the 558 prior non-null lane-014 p-values. No new variant passes global
  correction. Clustering by game (primary p); red-team also clusters by placement date.
- **Coverage limits:** holdout has no prop legs / no `model_p` coverage in the scored cells, so
  prop and model-filter rules are INCONCLUSIVE by coverage. Kalshi and fs extracts end before
  the holdout. The 2-day holdout is small (44 legs, 17 games), so even NOT CONFIRMED verdicts
  are low-power.
- **Guardrails:** NHL only; never pooled. Real legs use real Kalshi ticket prices; Kalshi
  universe uses real Kalshi asks; fs rows are real-vig `book_contract` (fair ≠ ask), reported
  separately. **No `fs_parlay_legs` `translated_main_fair` / synthetic-ask rows used; no
  synthetic-ask ROI/EDGE claim; no maker-priced claim, so maker fill adverse-selection
  simulation was not applicable.** No `.db` opened, no live model/`game_model.py`/`picks.py`/
  recorder/`:8787`/trading API touched, no bets or orders, no secrets read or printed, no git
  commit/push. Compute was local and lightweight (1,049 real band rows + 2,203 Kalshi + 427 fs;
  well under the 512 MB cap and ≥3 GiB memory floor), so no fleet offload was needed.

## Files

- `research/freebuff_runs/gb200_014_R3_nhl_F_submar_work/gb200_014_R3_rules.py` — loaders, 27 variant definitions, prior-ledger collector, scoring helpers
- `research/freebuff_runs/gb200_014_R3_nhl_F_submar_work/gb200_014_R3_discovery.py` — discovery scoring, novelty assertion, rule freeze, BH/Bonferroni ledger
- `research/freebuff_runs/gb200_014_R3_nhl_F_submar_work/gb200_014_R3_holdout.py` — one-time frozen-rule holdout scoring + verdicts
- `research/freebuff_runs/gb200_014_R3_nhl_F_submar_work/gb200_014_R3_redteam.py` — discovery-only robustness diagnostics for prior/new candidates
- `research/freebuff_runs/gb200_014_R3_nhl_F_submar_work/discovery_results.json`, `holdout_results.json`, `frozen_rules.json`, `frozen_rules.sha256`, `redteam_results.json`, `multiple_testing_ledger_r3.jsonl`, `redteam.out`
- This report: `research/gb200_zero_miss/lane_reports/00_FBQ-GB200-014-R3_nhl_F_submar.md`
  (copy: `research/freebuff_runs/gb200_014_R3_nhl_F_submar_work/00_FBQ-GB200-014-R3_nhl_F_submar.md`)
- Read-only inputs: `research/gb200_zero_miss/inputs/real_distinct_legs.parquet`,
  `kalshi_legs_85_95.csv.gz`, `fs_parlay_legs.parquet`, `real_legs_preholdout.jsonl`;
  prior lane ledgers/work dirs for GB200-014 r1–r7, GB200-009 R3, and
  `research/gb200_zero_miss/outputs/leg_filter_scan_nhl.csv`.
