# 00_FBQ-GB200-010-R3 — GB-200 zero-miss refill pass 3: NHL B_nearlocks (97–99%+)

**Lane:** 00_FBQ-GB200-010-R3 (GB200-010 refill pass 3, B_nearlocks, **NHL only**) · **Date:** 2026-12-30 · **Research only — no bets, no orders, no DB writes, no live changes, no git operations.**

New versioned report. Existing `GB200-010.md`, `00_FBQ-GB200-010-R2_nhl_B_nearlo.md` and all other lane reports were read only and are unchanged. No `.db` files opened; only derived extracts in `research/gb200_zero_miss/inputs/` were read. Work dir: `research/freebuff_runs/00_FBQ-GB200-010-R3_nhl_B_nearlo_work/`.

## Summary

- **Scope and splits (NHL only, never pooled):** discovery = `is_holdout == 0`, **1,383 legs / 28 ET slates / 190 games** (2026-10-28..2026-12-27); holdout = `is_holdout == 1`, **62 legs / 2 ET slates / 17 games** (2026-12-28: 37 legs; 2026-12-29: 25 legs). All date splits use **ET slate date** from UTC `start` converted to America/New_York. The holdout still contains **zero player props** (team_total 28, spread 22, total 12), so prop rules have no holdout coverage.
- **Refill pass 3 variant count:** **6,584 NEW discovery variants** (new_2way 5134, new_3way 1275, new_1way 63, base_ext 112). New atoms = 88 dimensions not in R1/R2 (finer 85–94 price ticks/narrow bands, ET start-hour/weekend, finer lead-hour bins, b2b combinations, slate/game context, extra joined l10 features, model-gap/fallback structure, exact series). Mask-hash dedup dropped 1,969 prior-identical masks (vs R1 697 + R2 1696 logged variants), 3,905 empty/full masks, 3,650 internal duplicates. **Cumulative GB200-010 lane variants = 8,977** (697 R1 + 1696 R2 + 6584 R3).
- **Multiplicity result (new variants):** BH q=0.10 edge>0 passes **0/6,584**, Bonferroni **0/6,584**, BH q=0.10 hit>97% **0/6,584**. Minimum q for edge is **1.000** (minimum conservative p = 0.000826 for `lead_h(3,6] & b2b=True`, which sits on the 80–85% price band, not a near-lock). **No new variant has a multiplicity-certified edge over price or is certified 97%+.**
- **Frozen rules / holdout verdicts:** **46 frozen rules** = 25 near-lock candidates + 10 priority 80–95 rules + 11 references, all selected on discovery only and written to `frozen_manifest_r3.json` before one holdout scoring pass. Verdicts across all frozen rules: **CONFIRMED 1, NOT CONFIRMED 7, INCONCLUSIVE 38**. Near-lock candidates specifically: **CONFIRMED 0, NOT CONFIRMED 6, INCONCLUSIVE 19**. Holdout BH q=0.10 passes **0/46**, Bonferroni **0/46**.
- **Only mechanical CONFIRMED is a reference price band, not a near-lock:** `price_band[0.90,0.92)` discovery 159 legs 95.0% at 90.46c -> holdout 16 legs 93.8% at 90.44c. It is **mechanical CONFIRMED only**: discovery hit is 95.0% (<97%), discovery q_BH=1.0, and the independent Kalshi real-ask cell `ask[0.90,0.92)` is only +0.27c (n=412). Treat as an accuracy observation at the top of the 80–95 band, not a certified edge.
- **R3 new discovery signals red-teamed (none confirmed):**
  - `games_on_date>=10 & price_band[0.90,0.92)` (strict candidate): discovery 82 legs 98.8% vs 90.51c (+8.27c, p=0.0027, 3/3 folds, LOO date +7.87c..+9.50c); **holdout 10 legs 90.0% vs 90.50c -> NOT CONFIRMED**. Kalshi real-ask `ask[0.90,0.92)&games>=10` is only +0.21c (n=258). Not corroborated.
  - `price_band[0.91,0.92)` (the 91c tick): discovery 73 legs 98.6% vs 91.00c (p=0.0084, 3/3 folds) -> **holdout 7 legs 85.7% vs 91.00c -> NOT CONFIRMED**. Kalshi `ask[0.91,0.92)` is 92.8% at 91.0c (+1.75c, n=207), not significant and far below discovery's +7.63c.
  - `start_hour_et==19 & model_p>=0.90`: discovery 114 legs 97.4% vs 89.71c (+7.66c, p=0.0019, 3/3 folds), but top date share 44.7% and holdout n=1 -> **INCONCLUSIVE**; start hour is not testable in the independent Kalshi/fs extracts.
  - `l10_reach>=0.2 & price>=0.90`: discovery 54 legs 100% at 92.20c, but 81.5% of rows are `cal_p==price` fallback, only 6 dates / F1 n=0, holdout n=0 -> **INCONCLUSIVE**.
  - `neither_b2b & price_band[0.90,0.92)`: discovery 103 legs 97.1%; holdout 8 legs 100.0% at 90.38c -> **INCONCLUSIVE** (n<10); independent Kalshi `ask[0.90,0.92)` edge +0.27c.
  - **7 frozen rules are NOT CONFIRMED on holdout**: 6 near-lock candidates are variants of the 0.91–0.92 tick or the 0.90–0.92 & games>=10 cell (holdout 0.91–0.92 tick 6/7 = 85.7%; games>=10 & 0.90–0.92 9/10 = 90.0%), and 1 reference `same_game_legs>=5 & home_away=away` is 13/16 = 81.2% on holdout.

- **Red-team of prior GB200-010 candidates (discovery + independent checks):**
  - **`n_tickets` is NOT pregame-available (new decisive finding).** In `real_legs_preholdout.jsonl`, for **462/462** `n_tickets=1`, **104/104** `n_tickets=2` and **259/259** `n_tickets>=3` matched legs, at most **one** ticket containing that leg had been placed at or before the leg's own placement time (<=1 pre-ticket for all matched rows). `n_tickets` counts distinct tickets over the full window and therefore includes **future ticket reuse**. R2's top 80–95 signal `n_tickets=1 & opp_b2b=True` (discovery 169 legs, 91.7% vs 83.88c, +7.84c) uses a post-hoc ticket-count feature and is **not deployable**; its top-date share is 62% (excl top date 64 legs, 87.5%, +6.28c).
  - `price>=0.95 & home_away=away` stays 29/29 discovery (+4.31c) but holdout n=4 (all hit) and Kalshi `ask>=0.95` away is 38 legs at 92.1% vs 95.0c (-2.89c) -> **not confirmed; weakened**.
  - `price>=0.95 & live=True` 23/23 discovery; 60.9% of rows on 2026-12-22, all 15 legs without explicit state text still hit; holdout n=5 (5/5) -> **INCONCLUSIVE** (in-play, not a pregame 4:30 AM near-lock).
  - `price>=0.93 & opp_b2b=True` 44 legs 97.7% discovery (47.7% on 2026-11-28) -> holdout n=1; Kalshi `ask>=0.95` opp_b2b true 10 legs +5.00c vs false -0.88c, but fs_parlay real-vig `ask>=0.93` opp_b2b true 15 legs 86.7% at 95.3c (-8.59c) contradicts -> **not confirmed; mixed**.
  - `rest_days==3 & price>=0.90` 72 legs 97.2% (+4.82c, top date 37.5%) -> holdout n=2; `price_band[0.90,0.95) & home_away=away & model_p>=0.90` 64 legs 98.4% (+7.05c, top date 40.6%, fallback small) -> holdout n=0 -> **INCONCLUSIVE**.

- **Price reflectiveness (does price already reflect 97–99%+?):** discovery real legs: `price>=0.95` 70 legs 94.3% vs 95.63c (**-1.34c**); `price>=0.97` 10 legs 90.0% vs 97.00c (**-7.00c**); pregame 95+ is 47 legs 91.5% at 95.7c (-4.2c); only live 95+ is 23/23. Tick table: 0.91 is 98.6% at 91c (+7.6c), but 0.92 is 93.0% (+1.0c), 0.93 is 88.6% (-4.4c), 0.95 is 94.4% (-0.6c), 0.96 is 95.8% (-0.2c), 0.97 is 90.0% (-7.0c). Independent **Kalshi real-ask** (85–95c universe, 2,203 legs, 51 dates, 373 games, 2026-10-21..2026-12-26): `ask>=0.95` 102 legs 93.1% at 95.0c (-1.86c); `all85-95` 2,203 legs 89.24% at 89.62c (-0.38c). **High price does not identify a 97–99%+ pregame lock; at 95c+ it overstates pregame hit.** Historical real-vig `fs_parlay` NHL (book_contract, 3 seasons, 20,302 legs, 2023-24..2025-26; all rows real-vig, no synthetic translated_main_fair): `ask>=0.95` 109 legs 93.6% at 96.58c (-3.01c); `ask>=0.93` 189 legs 91.0% at 95.47c (-4.47c); `ask>=0.90` 297 legs 90.9% at 93.99c (-3.08c). Real-vig also overstates the top of the range.

- **Near-lock counts per slate (direct answer):** discovery has **10 legs >=0.97 across 3 of 28 slates** (mean 0.36/slate, max 5 on 2026-12-08; 25 slates have none), **70 legs >=0.95 across 9 of 28 slates** (mean 2.50, max 19 on 2026-12-08), **0 legs >=0.98**. Holdout has **3 legs >=0.97 on 1 of 2 slates** and **12 legs >=0.95 on both slates** (2 at >=0.98). Full per-slate table below.
- **80–95% priority focus:** the strongest new discovery signals at the top of the band are the 0.90–0.92 price band (above), `lead_h(3,6] & b2b=True` (n=131, 94.7%, 85.53c, +9.12c, p=0.00083, but 71% on one date and only 2 folds with n>=5), `lead_h(2,3] & home_away=away` (n=57, 96.5%, 83.70c, +12.79c, 3/3 folds, p=0.0029, 16 dates), `base_band80_95 & model_p>=0.90 & games_on_date>=8` (n=215, 94.9%, 89.48c, +5.40c, 3/3 folds). None passes BH/Bonferroni; holdout n is 0–7 for all of them (paper: see tables). `lead_h(3,6] & b2b=True/opp_b2b=True` are concentrated on one date (top-date share 66–71%) and are not near-lock prices.
- **Live state check (supporting, discovery only):** `price>=0.95 & live=True` is 23/23 discovery: 8 legs with explicit `live_state_reason` text (2026-12-08, P3/P2 states, 8/8) and 15 without text (14 on 2026-12-22 + 1 on 2026-10-29, 15/15). This is an in-play near-certainty signal, not a pregame lock; holdout has 5 live 95+ legs (5/5).
- **Data hygiene:** no raw prediction dumps were produced; only compact JSON/CSV ledgers, scripts and this report remain in the work dir. Holdout was not used to choose, tune or drop any rule.

## Frozen candidate filters (scored once on holdout)

### Near-lock candidates (25; discovery n>=20, hit>=97%, Wilson lo>=0.85, >=2 folds, min fold hit>=93%)

| Sport | Rule | Discovery n | Discovery hit | Discovery price | Discovery edge (c) | Fold stability | Holdout n | Holdout hit | Holdout price | Verdict |
|---|---|---:|---:|---:|---:|---|---:|---:|---:|---|
| NHL | `games_on_date>=10 & price_band[0.90,0.92)` | 82 | 98.8% | 90.51c | +8.27 | 3/3 folds edge+, min fold hit 97.4% | 10 | 90.0% | 90.50c | **NOT CONFIRMED** |
| NHL | `l10_reach>=0.2 & price>=0.90` | 54 | 100.0% | 92.20c | +7.80 | 2/2 folds edge+, min fold hit 100.0% | 0 | — | — | **INCONCLUSIVE** |
| NHL | `start_hour_et==19 & model_p>=0.90` | 114 | 97.4% | 89.71c | +7.66 | 3/3 folds edge+, min fold hit 96.1% | 1 | 100.0% | 96.00c | **INCONCLUSIVE** |
| NHL | `start_hour_et==19 & l10_mean>=1.0` | 38 | 97.4% | 80.84c | +16.53 | 2/2 folds edge+, min fold hit 96.5% | 0 | — | — | **INCONCLUSIVE** |
| NHL | `lead_h(1,2] & model_p-price>=0.05` | 25 | 100.0% | 81.16c | +18.84 | 2/2 folds edge+, min fold hit 100.0% | 0 | — | — | **INCONCLUSIVE** |
| NHL | `price_band[0.91,0.92)` | 73 | 98.6% | 91.00c | +7.63 | 3/3 folds edge+, min fold hit 97.1% | 7 | 85.7% | 91.00c | **NOT CONFIRMED** |
| NHL | `neither_b2b & price_band[0.90,0.92)` | 103 | 97.1% | 90.44c | +6.65 | 3/3 folds edge+, min fold hit 94.5% | 8 | 100.0% | 90.38c | **INCONCLUSIVE** |
| NHL | `price_band[0.91,0.92) & abs_spread>=1.5` | 72 | 98.6% | 91.00c | +7.61 | 3/3 folds edge+, min fold hit 97.1% | 7 | 85.7% | 91.00c | **NOT CONFIRMED** |
| NHL | `price_band[0.91,0.92) & side=no` | 70 | 98.6% | 91.00c | +7.57 | 3/3 folds edge+, min fold hit 97.1% | 7 | 85.7% | 91.00c | **NOT CONFIRMED** |
| NHL | `price_band[0.91,0.92) & live=False` | 69 | 98.6% | 91.00c | +7.55 | 3/3 folds edge+, min fold hit 97.0% | 6 | 83.3% | 91.00c | **NOT CONFIRMED** |
| NHL | `price_band[0.91,0.92) & same_game_legs>=5` | 68 | 98.5% | 91.00c | +7.53 | 3/3 folds edge+, min fold hit 96.9% | 4 | 75.0% | 91.00c | **INCONCLUSIVE** |
| NHL | `base_band85_90 & has_model=True & l10_mean>=1.0` | 32 | 100.0% | 87.25c | +12.75 | 2/2 folds edge+, min fold hit 100.0% | 0 | — | — | **INCONCLUSIVE** |
| NHL | `base_band85_90 & mtype=prop_pts & l10_mean>=1.0` | 32 | 100.0% | 87.28c | +12.72 | 2/2 folds edge+, min fold hit 100.0% | 0 | — | — | **INCONCLUSIVE** |
| NHL | `price_band[0.91,0.92) & mtype=prop_pts` | 46 | 100.0% | 91.00c | +9.00 | 3/3 folds edge+, min fold hit 100.0% | 0 | — | — | **INCONCLUSIVE** |
| NHL | `price_band[0.90,0.92) & model_p>=0.90` | 81 | 97.5% | 90.47c | +7.06 | 3/3 folds edge+, min fold hit 96.2% | 0 | — | — | **INCONCLUSIVE** |
| NHL | `price_band[0.91,0.92) & has_model=True` | 67 | 98.5% | 91.00c | +7.51 | 3/3 folds edge+, min fold hit 97.0% | 0 | — | — | **INCONCLUSIVE** |
| NHL | `price_is_game_max & model_p>=0.90` | 86 | 97.7% | 91.10c | +6.57 | 3/3 folds edge+, min fold hit 97.2% | 1 | 100.0% | 96.00c | **INCONCLUSIVE** |
| NHL | `price_band[0.91,0.92) & same_game_highprice_other` | 66 | 98.5% | 91.00c | +7.48 | 3/3 folds edge+, min fold hit 97.1% | 5 | 80.0% | 91.00c | **NOT CONFIRMED** |
| NHL | `price_band[0.90,0.92) & start_hour_et>=20` | 79 | 97.5% | 90.43c | +7.04 | 3/3 folds edge+, min fold hit 94.7% | 7 | 100.0% | 90.29c | **INCONCLUSIVE** |
| NHL | `base_band85_90 & lead_h>=1 & l10_mean>=1.0` | 30 | 100.0% | 87.13c | +12.87 | 2/2 folds edge+, min fold hit 100.0% | 0 | — | — | **INCONCLUSIVE** |
| NHL | `price_band[0.91,0.92) & slate_legs>=50` | 65 | 98.5% | 91.00c | +7.46 | 3/3 folds edge+, min fold hit 97.0% | 0 | — | — | **INCONCLUSIVE** |
| NHL | `base_price90 & home_away=away & model_p>=0.90` | 71 | 98.6% | 91.79c | +6.80 | 3/3 folds edge+, min fold hit 97.4% | 1 | 100.0% | 96.00c | **INCONCLUSIVE** |
| NHL | `injury_status_present & price>=0.90` | 42 | 100.0% | 90.88c | +9.12 | 2/2 folds edge+, min fold hit 100.0% | 0 | — | — | **INCONCLUSIVE** |
| NHL | `price_band[0.91,0.92) & mtype=props` | 63 | 98.4% | 91.00c | +7.41 | 3/3 folds edge+, min fold hit 96.8% | 0 | — | — | **INCONCLUSIVE** |
| NHL | `price_band[0.91,0.92) & n_tickets=1` | 42 | 100.0% | 91.00c | +9.00 | 3/3 folds edge+, min fold hit 100.0% | 1 | 100.0% | 91.00c | **INCONCLUSIVE** |

Every holdout n is 0–10; strict Wilson>=0.93 candidates = 2 (`games_on_date>=10 & price_band[0.90,0.92)` and `l10_reach>=0.2 & price>=0.90`). **Near-lock candidates: CONFIRMED 0, NOT CONFIRMED 6, INCONCLUSIVE 19.** No candidate passes holdout BH q=0.10 or Bonferroni.

### Priority 80–95% rules (10; discovery n>=40, edge>0, all folds edge+, p<=0.05, mean price in [0.80,0.95); top 10 by p)

| Sport | Rule | Discovery n | Discovery hit | Discovery price | Discovery edge (c) | Fold stability | Holdout n | Holdout hit | Holdout price | Verdict |
|---|---|---:|---:|---:|---:|---|---:|---:|---:|---|
| NHL | `lead_h(3,6] & b2b=True` | 131 | 94.7% | 85.53c | +9.12 | 2/2 folds edge+, min fold hit 94.5% | 0 | — | — | **INCONCLUSIVE** |
| NHL | `lead_h(3,6] & opp_b2b=True` | 148 | 93.9% | 85.41c | +8.51 | 2/2 folds edge+, min fold hit 93.2% | 0 | — | — | **INCONCLUSIVE** |
| NHL | `pos_missing & model_p>=0.90` | 181 | 96.1% | 90.22c | +5.91 | 3/3 folds edge+, min fold hit 95.3% | 1 | 100.0% | 96.00c | **INCONCLUSIVE** |
| NHL | `lead_h(2,3] & home_away=away` | 57 | 96.5% | 83.70c | +12.79 | 3/3 folds edge+, min fold hit 94.4% | 1 | 100.0% | 93.00c | **INCONCLUSIVE** |
| NHL | `games_on_date>=10 & model_p>=0.90` | 225 | 95.1% | 89.75c | +5.36 | 3/3 folds edge+, min fold hit 93.9% | 1 | 100.0% | 96.00c | **INCONCLUSIVE** |
| NHL | `base_band80_95 & model_p>=0.90 & games_on_date>=8` | 215 | 94.9% | 89.48c | +5.40 | 3/3 folds edge+, min fold hit 93.6% | 0 | — | — | **INCONCLUSIVE** |
| NHL | `l10_reach>=0.2 & home_away=away` | 149 | 89.3% | 80.91c | +8.35 | 2/2 folds edge+, min fold hit 86.5% | 0 | — | — | **INCONCLUSIVE** |
| NHL | `base_band80_95 & home_away=away & pos=C` | 101 | 96.0% | 87.88c | +8.16 | 2/2 folds edge+, min fold hit 94.3% | 0 | — | — | **INCONCLUSIVE** |
| NHL | `slate_legs>=50 & model_p>=0.90` | 237 | 94.9% | 90.00c | +4.94 | 3/3 folds edge+, min fold hit 93.9% | 0 | — | — | **INCONCLUSIVE** |
| NHL | `base_band80_95 & home_away=away & start_hour_et>=20` | 214 | 93.9% | 88.42c | +5.51 | 3/3 folds edge+, min fold hit 91.8% | 7 | 85.7% | 89.00c | **INCONCLUSIVE** |

### New reference rules (11; top discovery p plus explicit price-tick references)

| Sport | Rule | Discovery n | Discovery hit | Discovery price | Discovery edge (c) | Fold stability | Holdout n | Holdout hit | Holdout price | Verdict |
|---|---|---:|---:|---:|---:|---|---:|---:|---:|---|
| NHL | `l10_reach>=0.3 & home_away=away` | 89 | 92.1% | 78.96c | +13.18 | 2/2 folds edge+, min fold hit 91.4% | 0 | — | — | **INCONCLUSIVE** |
| NHL | `model_only_no_cal & model_p-price>=0.05` | 76 | 92.1% | 79.92c | +12.18 | 2/2 folds edge+, min fold hit 91.4% | 0 | — | — | **INCONCLUSIVE** |
| NHL | `l10_ppp>=3 & lead_h(1,2]` | 40 | 95.0% | 78.22c | +16.78 | 2/2 folds edge+, min fold hit 94.7% | 0 | — | — | **INCONCLUSIVE** |
| NHL | `l10_reach>=0.3 & lead_h>=1` | 119 | 86.6% | 76.57c | +9.98 | 2/2 folds edge+, min fold hit 83.9% | 0 | — | — | **INCONCLUSIVE** |
| NHL | `games_on_date>=10 & home_away=away` | 329 | 90.6% | 85.34c | +5.24 | 3/3 folds edge+, min fold hit 87.6% | 8 | 100.0% | 88.00c | **INCONCLUSIVE** |
| NHL | `l10_reach>=0.3 & live=False` | 132 | 85.6% | 76.36c | +9.24 | 2/2 folds edge+, min fold hit 83.0% | 0 | — | — | **INCONCLUSIVE** |
| NHL | `l10_ppp>=3 & home_away=away` | 111 | 91.0% | 81.99c | +9.00 | 2/2 folds edge+, min fold hit 89.0% | 0 | — | — | **INCONCLUSIVE** |
| NHL | `slate_legs>=50 & opp_b2b=True` | 229 | 92.1% | 85.98c | +6.16 | 2/2 folds edge+, min fold hit 91.1% | 0 | — | — | **INCONCLUSIVE** |
| NHL | `same_game_legs>=5 & home_away=away` | 529 | 89.8% | 85.98c | +3.81 | 3/3 folds edge+, min fold hit 89.1% | 16 | 81.2% | 89.06c | **NOT CONFIRMED** |
| NHL | `l10_reach>=0.3 & cal_p>=price` | 87 | 89.7% | 79.10c | +10.55 | 2/2 folds edge+, min fold hit 89.4% | 0 | — | — | **INCONCLUSIVE** |
| NHL | `price_band[0.90,0.92)` | 159 | 95.0% | 90.46c | +4.51 | 3/3 folds edge+, min fold hit 91.9% | 16 | 93.8% | 90.44c | **CONFIRMED** |

## Red-team: R3 new discovery signals (discovery only)

| Rule | Discovery n | Hit | Price | Edge (c) | Dates | Top date share | Top game share | Fallback share | Excl top date (n / hit / edge) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---|
| `games_on_date>=10 & price_band[0.90,0.92)` | 82 | 98.8% | 90.51c | +8.27 | 9 | 0.24 | 0.07 | 0.00 | 62 / 100.0% / +9.50c |
| `l10_reach>=0.2 & price>=0.90` | 54 | 100.0% | 92.20c | +7.80 | 6 | 0.39 | 0.19 | 0.81 | 33 / 100.0% / +7.67c |
| `start_hour_et==19 & model_p>=0.90` | 114 | 97.4% | 89.71c | +7.66 | 9 | 0.45 | 0.09 | 0.00 | 63 / 96.8% / +7.92c |
| `price_band[0.91,0.92)` | 73 | 98.6% | 91.00c | +7.63 | 15 | 0.16 | 0.07 | 0.32 | 61 / 98.4% / +7.36c |
| `neither_b2b & price_band[0.90,0.92)` | 103 | 97.1% | 90.44c | +6.65 | 15 | 0.21 | 0.08 | 0.29 | 81 / 97.5% / +7.06c |
| `price_is_game_max & model_p>=0.90` | 86 | 97.7% | 91.10c | +6.57 | 9 | 0.22 | 0.03 | 0.00 | 67 / 97.0% / +6.70c |
| `base_price90 & home_away=away & start_hour_et>=20` | 119 | 97.5% | 92.91c | +4.57 | 17 | 0.24 | 0.13 | 0.37 | 90 / 96.7% / +3.69c |
| `base_price90 & home_away=away & mtype=prop_pts` | 107 | 97.2% | 91.97c | +5.22 | 11 | 0.28 | 0.08 | 0.14 | 77 / 97.4% / +5.53c |
| `games_on_date>=10 & model_p>=0.90` | 225 | 95.1% | 89.75c | +5.36 | 7 | 0.38 | 0.04 | 0.00 | 140 / 95.0% / +5.86c |
| `lead_h(3,6] & b2b=True` | 131 | 94.7% | 85.53c | +9.12 | 7 | 0.71 | 0.14 | 0.14 | 38 / 92.1% / +6.74c |
| `l10_reach>=0.3 & home_away=away` | 89 | 92.1% | 78.96c | +13.18 | 10 | 0.29 | 0.08 | 0.21 | 63 / 90.5% / +12.05c |
| `lead_h(3,6] & opp_b2b=True` | 148 | 93.9% | 85.41c | +8.51 | 7 | 0.66 | 0.12 | 0.19 | 50 / 90.0% / +4.68c |
| `lead_h(2,3] & home_away=away` | 57 | 96.5% | 83.70c | +12.79 | 16 | 0.19 | 0.16 | 0.18 | 46 / 97.8% / +13.22c |
| `price_band[0.90,0.92)` | 159 | 95.0% | 90.46c | +4.51 | 17 | 0.19 | 0.05 | 0.31 | 129 / 95.3% / +4.88c |

## Red-team: prior GB200-010 candidates (discovery only)

| Prior rule | Discovery n | Hit | Price | Edge (c) | Dates | Top date share | Top game share | Fallback share | Excl top date (n / hit / edge) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---|
| `price>=0.95 & home_away=away` | 29 | 100.0% | 95.69c | +4.31 | 8 | 0.24 | 0.21 | 0.24 | 22 / 100.0% / +4.45c |
| `price_band[0.95,0.97) & home_away=away` | 24 | 100.0% | 95.42c | +4.58 | 8 | 0.17 | 0.17 | 0.29 | 20 / 100.0% / +4.65c |
| `price>=0.95 & live=True` | 23 | 100.0% | 95.48c | +4.52 | 3 | 0.61 | 0.30 | 0.61 | 9 / 100.0% / +4.11c |
| `price>=0.93 & opp_b2b=True` | 44 | 97.7% | 94.02c | +3.70 | 6 | 0.48 | 0.16 | 0.45 | 23 / 100.0% / +6.09c |
| `rest_days==3 & price>=0.90` | 72 | 97.2% | 92.40c | +4.82 | 9 | 0.38 | 0.38 | 0.76 | 45 / 95.6% / +3.31c |
| `price_band[0.90,0.95) & home_away=away & model_p>=0.90` | 64 | 98.4% | 91.39c | +7.05 | 8 | 0.41 | 0.09 | 0.00 | 38 / 100.0% / +8.84c |
| `base_band80_95 & opp_b2b=True & has_model=True` | 201 | 94.0% | 88.14c | +5.89 | 11 | 0.59 | 0.07 | 0.23 | 82 / 93.9% / +5.57c |
| `base_band80_95 & home_away=away & model_p>=0.90` | 120 | 96.7% | 89.68c | +6.98 | 10 | 0.31 | 0.05 | 0.00 | 83 / 96.4% / +7.18c |
| `n_tickets=1 & opp_b2b=True` | 169 | 91.7% | 83.88c | +7.84 | 10 | 0.62 | 0.08 | 0.08 | 64 / 87.5% / +6.28c |
| `price>=0.95` | 70 | 94.3% | 95.63c | -1.34 | 9 | 0.27 | 0.16 | 0.33 | 51 / 96.1% / +0.57c |
| `price>=0.97` | 10 | 90.0% | 97.00c | -7.00 | 3 | 0.50 | 0.40 | 0.00 | 5 / 100.0% / +3.00c |

### n_tickets pregame provenance (red-team)

- Matched `real_legs_preholdout.jsonl` rows: **825/1445**.
- `n_tickets=1`: 462 matched, 462 have <=1 ticket containing the leg placed at or before its own placement (>=1 ticket exists by construction).
- `n_tickets=2`: 104 matched, 104 have <=1 pre-placement ticket.
- `n_tickets>=3`: 259 matched, 259 have <=1 pre-placement ticket; preholdout distinct-ticket count equals `n_tickets` in 251 rows.
- Conclusion: `n_tickets` is **future-informed** (counts later tickets reusing the same leg). Rules using `n_tickets` are research diagnostics only, not pregame-deployable. This affects R2's `n_tickets=1 & opp_b2b=True` and R3's `price_band[0.91,0.92) & n_tickets=1`.

## Independent checks

### Kalshi NHL 85–95c real-ask universe (2,203 legs, 51 dates, 373 games; no holdout)

| Kalshi real-ask cell | n | Hit | Mean ask | Edge (c) | away n / edge | home n / edge | opp_b2b true n / edge | opp_b2b false n / edge |
|---|---:|---:|---:|---:|---|---|---|---|
| `ask>=0.95` | 102 | 93.1% | 95.00c | -1.86 | 38 / -2.89c | 40 / +2.50c | 10 / +5.00c | 68 / -0.88c |
| `ask[0.94,0.95)` | 166 | 89.8% | 94.00c | -4.24 | 42 / -5.90c | 61 / -5.48c | 9 / +6.00c | 94 / -6.77c |
| `ask[0.93,0.94)` | 216 | 91.7% | 93.00c | -1.33 | 65 / +2.38c | 54 / -5.96c | 18 / -4.11c | 101 / -0.92c |
| `ask[0.92,0.93)` | 222 | 91.0% | 92.00c | -1.01 | 53 / +0.45c | 69 / -0.70c | 18 / +2.44c | 104 / -0.65c |
| `ask[0.91,0.92)` | 207 | 92.8% | 91.00c | +1.75 | 71 / +3.37c | 69 / -1.14c | 14 / +1.86c | 126 / +1.06c |
| `ask[0.90,0.92)` | 412 | 90.8% | 90.50c | +0.27 | 137 / +2.18c | 131 / -1.98c | 23 / -12.35c | 245 / +1.32c |
| `ask[0.90,0.92)&games>=10` | 258 | 90.7% | 90.48c | +0.21 | 90 / +2.83c | 81 / -1.63c | 8 / -15.62c | 163 / +1.52c |
| `all85-95` | 2203 | 89.2% | 89.62c | -0.38 | 690 / +0.56c | 689 / -0.83c | 145 / -0.88c | 1234 / -0.05c |

Via Kalshi real ask: away legs at ask>=0.95 are 38 legs at 92.1% (-2.89c) vs home at 40 legs 97.5% (+2.50c); the 0.90–0.92 and 0.91–0.92 discovery signals are **not** corroborated (edge +0.27c and +1.75c). `opp_b2b` is negative in the 0.90–0.92 cell (true -12.35c, n=23).

### fs_parlay NHL book_contract real-vig (20,302 legs, seasons 2023-24, 2024-25, 2025-26; no holdout, no synthetic fair rows)

| fs_parlay NHL book_contract cell (real-vig) | n | Hit | Mean ask | Edge (c) |
|---|---:|---:|---:|---:|
| `ask>=0.95` | 109 | 93.6% | 96.58c | -3.01 |
| `ask>=0.93` | 189 | 91.0% | 95.47c | -4.47 |
| `ask>=0.90` | 297 | 90.9% | 93.99c | -3.08 |
| `ask>=0.85` | 397 | 88.2% | 92.39c | -4.23 |
| `ask>=0.9_opp_b2b_1` | 28 | 89.3% | 93.55c | -4.26 |
| `ask>=0.9_opp_b2b_0` | 269 | 91.1% | 94.04c | -2.96 |
| `ask>=0.93_opp_b2b_1` | 15 | 86.7% | 95.26c | -8.59 |
| `ask>=0.93_opp_b2b_0` | 174 | 91.4% | 95.49c | -4.11 |

High book asks also overstate hit (ask>=0.95 is 93.6% at 96.6c, -3.0c); `opp_b2b` at high ask is not supportive (-4.3c at ask>=0.90). Descriptive only; no ROI/EDGE claim.

## Price reflectiveness — discovery real legs by exact price tick

| Price tick | n | Hit | Mean price | Edge (c) | p (conservative) |
|---:|---:|---:|---:|---:|---:|
| 0.85 | 81 | 86.4% | 85.00c | +1.42 | 0.4339 |
| 0.86 | 67 | 89.6% | 86.00c | +3.55 | 0.2620 |
| 0.87 | 74 | 90.5% | 87.00c | +3.54 | 0.2381 |
| 0.88 | 92 | 88.0% | 88.00c | +0.04 | 0.5743 |
| 0.89 | 103 | 89.3% | 89.00c | +0.32 | 0.5377 |
| 0.90 | 86 | 91.9% | 90.00c | +1.86 | 0.3620 |
| 0.91 | 73 | 98.6% | 91.00c | +7.63 | 0.0084 |
| 0.92 | 71 | 93.0% | 92.00c | +0.96 | 0.4936 |
| 0.93 | 70 | 88.6% | 93.00c | -4.43 | 0.9510 |
| 0.94 | 63 | 95.2% | 94.00c | +1.24 | 0.4726 |
| 0.95 | 36 | 94.4% | 95.00c | -0.56 | 0.7321 |
| 0.96 | 24 | 95.8% | 96.00c | -0.17 | 0.7508 |
| 0.97 | 10 | 90.0% | 97.00c | -7.00 | 0.9655 |

## Near-lock counts per slate (ET slate date; holdout rows shown for coverage counts only)

| Slate date (ET) | Split | Games | Legs | >=0.95 | >=0.97 | >=0.98 | live&>=0.95 | pregame>=0.95 | pregame away>=0.95 | band[0.90,0.92) | games>=10 & band90-92 | 19ET & model>=0.90 |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 2026-10-28 | discovery | 3 | 8 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| 2026-10-29 | discovery | 10 | 42 | 12 | 4 | 0 | 1 | 11 | 5 | 2 | 2 | 0 |
| 2026-11-03 | discovery | 11 | 14 | 0 | 0 | 0 | 0 | 0 | 0 | 1 | 1 | 0 |
| 2026-11-04 | discovery | 4 | 9 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| 2026-11-05 | discovery | 6 | 6 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| 2026-11-10 | discovery | 4 | 6 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| 2026-11-11 | discovery | 6 | 14 | 0 | 0 | 0 | 0 | 0 | 0 | 1 | 0 | 0 |
| 2026-11-13 | discovery | 2 | 28 | 4 | 1 | 0 | 0 | 4 | 3 | 7 | 0 | 0 |
| 2026-11-14 | discovery | 8 | 15 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| 2026-11-15 | discovery | 5 | 20 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| 2026-11-21 | discovery | 13 | 86 | 0 | 0 | 0 | 0 | 0 | 0 | 6 | 6 | 13 |
| 2026-11-22 | discovery | 4 | 6 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| 2026-11-25 | discovery | 14 | 36 | 1 | 0 | 0 | 0 | 1 | 1 | 1 | 1 | 7 |
| 2026-11-27 | discovery | 11 | 90 | 2 | 0 | 0 | 0 | 2 | 0 | 15 | 15 | 5 |
| 2026-11-28 | discovery | 13 | 176 | 7 | 0 | 0 | 0 | 7 | 4 | 20 | 20 | 51 |
| 2026-12-01 | discovery | 3 | 13 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| 2026-12-02 | discovery | 3 | 26 | 0 | 0 | 0 | 0 | 0 | 0 | 2 | 0 | 0 |
| 2026-12-03 | discovery | 12 | 144 | 0 | 0 | 0 | 0 | 0 | 0 | 15 | 15 | 17 |
| 2026-12-04 | discovery | 4 | 47 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 4 |
| 2026-12-08 | discovery | 10 | 112 | 19 | 5 | 0 | 8 | 11 | 6 | 3 | 3 | 5 |
| 2026-12-11 | discovery | 4 | 99 | 0 | 0 | 0 | 0 | 0 | 0 | 18 | 0 | 0 |
| 2026-12-16 | discovery | 4 | 68 | 2 | 0 | 0 | 0 | 2 | 2 | 13 | 0 | 2 |
| 2026-12-17 | discovery | 8 | 75 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| 2026-12-18 | discovery | 4 | 8 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| 2026-12-21 | discovery | 5 | 144 | 9 | 0 | 0 | 0 | 9 | 4 | 30 | 0 | 0 |
| 2026-12-22 | discovery | 2 | 30 | 14 | 0 | 0 | 14 | 0 | 0 | 2 | 0 | 0 |
| 2026-12-26 | discovery | 10 | 52 | 0 | 0 | 0 | 0 | 0 | 0 | 19 | 19 | 10 |
| 2026-12-27 | discovery | 7 | 9 | 0 | 0 | 0 | 0 | 0 | 0 | 4 | 0 | 0 |
| 2026-12-28 | holdout | 7 | 37 | 8 | 3 | 2 | 5 | 3 | 2 | 6 | 0 | 0 |
| 2026-12-29 | holdout | 11 | 25 | 4 | 0 | 0 | 0 | 4 | 2 | 10 | 10 | 1 |

Per-split summary: discovery — 28 slates, mean 49.4 legs/slate, >=0.95 total 70 (9 slates), >=0.97 total 10 (3 slates), >=0.98 total 0, pregame 95+ 47, pregame away 95+ 25, 19 ET & model>=0.90 114, games>=10 & band90–92 82; holdout — 2 slates, mean 31.0 legs/slate, >=0.95 total 12, >=0.97 total 3, >=0.98 total 2, pregame 95+ 7, pregame away 95+ 4.

## Variant count and ledger

- R3 new discovery variants evaluated and logged: **6,584** (families: {'new_2way': 5134, 'new_3way': 1275, 'base_ext': 112, 'new_1way': 63}).
- Prior GB200-010 variants: R1 697 + R2 1696 = 2393. Cumulative R1+R2+R3 = **8,977**.
- Multiple testing on R3 new variants: BH q=0.10 (edge) 0, Bonferroni (edge) 0, BH q=0.10 (hit>97%) 0, Bonferroni (hit>97%) 0.
- Supportive tests: Kalshi 85–95c real-ask cells (9 cells), fs_parlay real-vig cells (10 cells), N/A — supporting, not counted in the leg-filter variant ledger. Red-team checks: 14 R3 rules + 11 prior rules + provenance/live/tick checks.
- Artifacts: `r3_variants_ledger.csv`, `r3_scan_summary.json`, `redteam_checks.json`, `frozen_manifest_r3.json`, `eval_frozen_holdout_r3.json`, scripts `r3_atoms.py`, `r3_scan.py`, `r3_redteam.py`, `r3_freeze_eval.py`, `make_report_r3.py`.

## Verdict

**No new NHL near-lock filter is CONFIRMED on the holdout; no R3 variant or cumulative GB200-010 variant survives multiple testing.** The R3 new discovery signals (0.90–0.92 price band on big slates, 91c tick, 19:00 ET with model>=0.90) are discovery-only and are not corroborated by independent Kalshi real asks; the 91c/0.90–0.92 band candidates that reached holdout with n=7–10 went 6/7 and 9/10, producing NOT CONFIRMED. Price alone does not identify 97–99%+ pregame locks: >=0.97 in discovery is 90.0% (-7.0c), >=0.95 is 94.3% (-1.3c), and the independent Kalshi and fs_parlay real-ask universes show the same overstatement. There are only 10 legs >=0.97 in discovery (3 slates) and 3 in holdout (1 slate); 0 legs >=0.98 in discovery. Priority 80–95% signals remain forward-test hypotheses only. No bets, orders or live changes were made.
