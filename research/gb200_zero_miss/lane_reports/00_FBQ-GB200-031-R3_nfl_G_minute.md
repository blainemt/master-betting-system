# 00_FBQ-GB200-031-R3 — NFL G_minutes_rest (refill pass 3): NEW venue/trailing-form/player-density variants + red-team of R2

**Lane:** GB200-031 (`G_minutes_rest`, **NFL only**, never pooled with other sports) · **Refill pass 3** · **Date:** 2026-12-30 PT · **Research only:** no bets, no orders, no database writes, no live-system edits, no git commit/push.

New versioned report (`00_FBQ-GB200-031-R3_nfl_G_minute.md`); prior lane reports/ledgers were read only and not modified. Work dir: `research/freebuff_runs/00_FBQ-GB200-031-R3_work/` (scripts + compact ledgers + JSON summaries; no raw prediction dumps).

## Summary

- **Refill scope — NEW variants only, no repeated tests:** Prior GB200-031 passes tested 242 (pass 0) + 303 defined / 301 non-empty (R1) + 309 defined / 282 non-empty (R2) variants. This R3 pass adds only new pregame-knowable feature families and new masks: **2026 venue/context** (dome/indoor roof, neutral site, division game, grass surface, kickoff window), **trailing team form from strictly prior 2026 games** (previous-game margin/blowout, win/loss streak, trailing 3-game combined total, offense/defense points), **player-level recent game density from strictly prior dates** (three-in-twelve, 2+ games in 14 days), **new rest/family/side refinements of the R2 BH candidate**, **2026 entry timing/model/cal/protected/live extensions**, and on `fs_parlay_legs` **reconstructed strictly-prior player/family hit-rate and line-relation features** plus new role/usage/rest/weather/implied-total combinations.

- **Variant count:** **284 defined / 278 non-empty** (A 80/80, B 86/86, C 88/84, D 30/28). Excluded 17 masks identical to R1/R2 definitions (12 A, 5 B), 13 duplicate masks inside R3, and 7 C rows with results identical to prior C ledgers. **Unique new evaluations = 258** (A 73, B 80, C 77, D 28). **Confirmatory family M = 153** (A+B unique new masks).

- **Multiple testing (conservative p = max(game-cluster p, exact one-sided binomial p) for A/B; max(game-cluster two-sample p, two-proportion z p) for C/D):**

  - **A/B confirmatory (M=153):** BH q=0.10 — **A 0 pass**, **B family 3 / combined 2 pass**, **combined A+B 2 pass**; **Bonferroni (0.05/153 = 0.000327) 2 pass** (same two B masks).

  - **C/D descriptive:** C 0 BH pass; D 2 BH pass (historical `book_contract` descriptive only; no holdout).

- **This pass's two BH/Bonferroni survivors are both subsets of the R2 candidate and are NOT CONFIRMED.** `r3_prior_low_spread_ge7_Receiving` (B: n=177, hit 97.18% vs ask 89.94%, **+7.24c**) and `r3_prior_low_spread_ge7_side_no` (B: n=186, hit 97.31% vs ask 90.29%, **+7.02c**) are 177/222 (Jaccard 0.797) and 186/222 (Jaccard 0.838) overlaps of `r2_prior_hit_low_spread_ge7`. In the real-ticket universe A the same rules are **still negative** (Receiving A n=29, 86.21% vs 88.66%, **−2.45c**; side_no A n=34, 88.24% vs 89.06%, **−0.82c**, LOO sign flips both ways, top-game/date share 47%), and the historical `fs_parlay_legs` analog (`r3_fs_prior_low_spread_ge7`) does **not** replicate: C n=436, hit 73.62%, **−0.65pp** vs complement, p_cons 0.784, folds F1 +2.01pp / F2 −3.79pp; D n=20008, 0.00pp. Both have **0-2 holdout legs** -> **INCONCLUSIVE** on holdout. Treat as a recurring Kalshi-props-only lead with a cross-universe sign flip, not a proven 80%+ ladder rule.

- **Frozen rules scored once on the untouched holdout:** 24 rules (12 A + 12 B); verdicts: **INCONCLUSIVE 23, NOT CONFIRMED 1, CONFIRMED 0.** The holdout is still **24 band legs / 1 game / 1 date (2026-12-28 NYG-DET)**, baseline hit 0.8750 vs price 0.8971 (-2.21c), so the n>=10 confirmation bar is met only by broad rules covering most of the 24 legs.

- **Consistent negative descriptive cell (not an edge, not certified):** `r3_off_cold_Rushing` (team scored <=17 points/game over its prior 3 games, Rushing family) is negative in both 2026 universes: A n=12, hit 75.00% vs 87.67% (**−12.67c**, 8 games, bootstrap CI [−40.37c, +6.14c]), B n=118, hit 79.66% vs 90.32% (**−10.66c**, 16 games / 13 dates, LOO −11.89c..−9.30c, bootstrap CI [−15.93c, −2.78c], p_cons 0.0097). It did **not** pass combined BH (q=0.198 > 0.10) and has **0 holdout legs** -> INCONCLUSIVE. It is the only new cell with a same-sign direction in both universes; an 'avoid' signal to monitor, not a positive keep rule.

- **Red-team of R2 (pass 2):** R2 ledger has 179 non-empty variants, 1 combined BH/Bonferroni pass, 16 frozen rules scored on the same 1-game holdout -> 12 INCONCLUSIVE, 4 NOT CONFIRMED, 0 CONFIRMED. R2's top fold-stable A cells fail cross-universe replication or are date-concentrated: `r2_lead_ge12` has 70.7% of legs on one date and has n=0 in B; `r2_week_ge15_side_yes` is negative in A (−12.61c) but positive in B (+5.68c); `r2_implied_le19_Rushing` is −8.00c in A but +3.34c in B; `r2_protected_prop` is A-only (n=0 in B). **No R1 or R2 rule is CONFIRMED for NFL 80-95% legs.**

- **80-95% target progress (plain):** still **0 CONFIRMED positive edge** in the NFL 80-95% band from minutes/role/rest/three-in-four/blowout/venue/trailing-form filters. New venue, trailing team-form, and player recent-density features did not beat the ~−2c to −5c baseline gap vs real asks in A. Measured progress: the R3 red-team adds an independent historical-season check (`fs_parlay_legs`) that rejects the R2 props lead; the only statistically certified cells remain a Kalshi-props-only pattern with opposite sign in the real-ticket universe. More real 2026 ticket games and post-2026-12-28 holdout dates are needed before any 80%+ leg can be called 'right side' from these filters.

## Data and method

- Read-only derived inputs: `inputs/real_distinct_legs.parquet`, `inputs/kalshi_legs_85_95.csv.gz`, `inputs/fs_parlay_legs.parquet`, and `data/raw/nfl_games.csv` (schedule/venue/scores only). No database opened or modified.

- Universes (NFL only): **A** real distinct legs 0.80-0.95 discovery: n=554, hit 0.8213, price 0.8702, 65 games / 18 dates. **B** Kalshi 85-95c real asks: n=5165, hit 0.8980, ask 0.8997, 110 games / 41 dates. **C** fs_parlay_legs NFL 0.80-0.95 historical: n=1925, hit 0.7413, book ask 0.8394, 360 games (descriptive only; `price_source=book_contract`, no synthetic-ask/fair rows). **D** fs_parlay_legs NFL all: n=82076 (descriptive only). **HOLD** untouched real band on/after 2026-12-28: 24 legs / 1 game / 1 date.

- New R3 pregame features: `indoor` (roof dome/closed), `neutral_site`, `div_game`, `grass`, kickoff window from 2026 schedule `gametime`; strictly-prior team form (previous-game margin/blowout win/loss, win/loss streak, trailing 3-game combined total, offense/defense points); player-level prior game counts in 12/14 days from strictly earlier pre-holdout player dates; `fs_parlay_legs` strictly-prior player/family hit-rate and line-relation, plus `player_dense14`. All filters use pregame-knowable fields; post-game fields (`game_margin`, `blowout20`) are never used as filters.

- P-values: A/B `p_cons = max(cluster p vs price, exact one-sided binomial p)`; BH q=0.10 within family and combined A+B confirmatory family (M=153 unique new masks); Bonferroni alpha 0.05/M = 0.000327. Folds: 3 chronological folds for A/B (by ET game date); 3 seasons for C/D. Masks deduped against R1/R2 definitions and prior result signatures. Holdout scored once after rules were frozen; never used to choose/tune rules.

- No synthetic-ask/fair ROI claim: A uses real Kalshi ask (`real_distinct_legs.price`), B uses real Kalshi `ask`; C/D use `book_contract` asks and are labeled descriptive (`edge_vs_comp` is a hit-rate difference vs complement, not an ROI/EDGE claim). No maker-priced claim, so no maker adverse-selection simulation needed.

## Candidate filter table — R3 frozen rules scored once on holdout

All are **NFL**. Verdict rule: CONFIRMED requires combined BH q<=0.10, fold-stable discovery, same sign, |holdout edge|>=0.5c, not a negative control, and holdout n>=10; n<10 -> INCONCLUSIVE; otherwise NOT CONFIRMED.

| Sport | Rule | Discovery n / hit / price | Fold stability | Holdout n / hit / price | Verdict |
|---|---|---|---|---|---|
| NFL | `r3_off_hot_Rushing` (A) | 23 / 0.6087 / 0.8670 | yes (F1 n=9 hit=0.7778 edge=-9.00c; F2 n=7 hit=0.5714 edge=-28.00c; F3 n=7 hit=0.4286 edge=-45.29c) | 1 / 1.0000 / 0.9400 | **INCONCLUSIVE** |
| NFL | `r3_indoor_Passing` (A) | 23 / 0.6957 / 0.8887 | yes (F1 n=5 hit=0.8000 edge=-10.40c; F2 n=3 (skip); F3 n=15 hit=0.6667 edge=-22.20c) | 3 / 1.0000 / 0.9033 | **INCONCLUSIVE** |
| NFL | `r3_off_hot_Passing` (A) | 25 / 0.7600 / 0.8792 | yes (F1 n=9 hit=0.7778 edge=-12.00c; F2 n=4 (skip); F3 n=12 hit=0.7500 edge=-12.42c) | 2 / 1.0000 / 0.9200 | **INCONCLUSIVE** |
| NFL | `r3_prev_blowout_win` (A) | 67 / 0.7612 / 0.8661 | yes (F1 n=45 hit=0.7778 edge=-9.87c; F2 n=13 hit=0.7692 edge=-7.08c; F3 n=9 hit=0.6667 edge=-18.56c) | 0 / n/a / n/a | **INCONCLUSIVE** |
| NFL | `r3_player_games_le1` (A) | 61 / 0.7705 / 0.8736 | yes (F1 n=19 hit=0.7895 edge=-8.89c; F2 n=29 hit=0.7586 edge=-10.76c; F3 n=13 hit=0.7692 edge=-11.38c) | 0 / n/a / n/a | **INCONCLUSIVE** |
| NFL | `r3_prior_high_spread_ge10` (A) | 30 / 0.8000 / 0.8987 | yes (F1 n=9 hit=0.7778 edge=-12.00c; F2 n=21 hit=0.8095 edge=-8.95c; F3 n=0 (skip)) | 0 / n/a / n/a | **INCONCLUSIVE** |
| NFL | `r3_lead_ge12_prop_no` (A) | 37 / 1.0000 / 0.9032 | yes (F1 n=26 hit=1.0000 edge=+9.27c; F2 n=11 hit=1.0000 edge=+10.64c; F3 n=0 (skip)) | 0 / n/a / n/a | **INCONCLUSIVE** |
| NFL | `r3_prev_blowout_prop` (A) | 160 / 0.7812 / 0.8614 | yes (F1 n=87 hit=0.8391 edge=-3.45c; F2 n=58 hit=0.7586 edge=-8.40c; F3 n=15 hit=0.5333 edge=-33.07c) | 0 / n/a / n/a | **INCONCLUSIVE** |
| NFL | `r3_price90_95_side_yes` (A) | 67 / 0.8358 / 0.9151 | yes (F1 n=6 hit=0.8333 edge=-7.83c; F2 n=6 hit=0.6667 edge=-25.33c; F3 n=55 hit=0.8545 edge=-6.04c) | 10 / 0.9000 / 0.9220 | **NOT CONFIRMED** |
| NFL | `r3_prev_blowout` (A) | 162 / 0.7840 / 0.8611 | yes (F1 n=89 hit=0.8427 edge=-3.00c; F2 n=58 hit=0.7586 edge=-8.40c; F3 n=15 hit=0.5333 edge=-33.07c) | 0 / n/a / n/a | **INCONCLUSIVE** |
| NFL | `r3_def_hot` (A) | 117 / 0.8034 / 0.8803 | yes (F1 n=32 hit=0.8125 edge=-6.91c; F2 n=48 hit=0.7917 edge=-8.71c; F3 n=37 hit=0.8108 edge=-7.05c) | 0 / n/a / n/a | **INCONCLUSIVE** |
| NFL | `r3_pace_hi_prop` (A) | 201 / 0.7960 / 0.8652 | yes (F1 n=61 hit=0.8361 edge=-4.51c; F2 n=68 hit=0.8382 edge=-1.09c; F3 n=72 hit=0.7222 edge=-14.47c) | 0 / n/a / n/a | **INCONCLUSIVE** |
| NFL | `r3_prior_low80_spread_ge7` (B) | 173 / 0.9595 / 0.8991 | yes (F1 n=9 hit=1.0000 edge=+10.33c; F2 n=114 hit=0.9649 edge=+6.38c; F3 n=50 hit=0.9400 edge=+4.50c) | 2 / 1.0000 / 0.9150 | **INCONCLUSIVE** |
| NFL | `r3_prior_low_spread_ge7_side_no` (B) | 186 / 0.9731 / 0.9029 | yes (F1 n=7 hit=1.0000 edge=+9.86c; F2 n=118 hit=0.9831 edge=+7.92c; F3 n=61 hit=0.9508 edge=+4.97c) | 0 / n/a / n/a | **INCONCLUSIVE** |
| NFL | `r3_prior_low_spread_ge7_Receiving` (B) | 177 / 0.9718 / 0.8994 | yes (F1 n=9 hit=1.0000 edge=+10.33c; F2 n=112 hit=0.9821 edge=+8.10c; F3 n=56 hit=0.9464 edge=+5.02c) | 1 / 1.0000 / 0.8900 | **INCONCLUSIVE** |
| NFL | `r3_off_cold_Rushing` (B) | 118 / 0.7966 / 0.9032 | yes (F1 n=45 hit=0.7778 edge=-12.49c; F2 n=35 hit=0.8571 edge=-5.11c; F3 n=38 hit=0.7632 edge=-13.61c) | 0 / n/a / n/a | **INCONCLUSIVE** |
| NFL | `r3_prior_low_spread_ge10` (B) | 107 / 0.9626 / 0.8964 | yes (F1 n=9 hit=1.0000 edge=+10.33c; F2 n=37 hit=1.0000 edge=+10.27c; F3 n=61 hit=0.9344 edge=+3.87c) | 0 / n/a / n/a | **INCONCLUSIVE** |
| NFL | `r3_short_rest_indoor` (B) | 162 / 0.8333 / 0.8991 | yes (F1 n=77 hit=0.8052 edge=-9.53c; F2 n=0 (skip); F3 n=85 hit=0.8588 edge=-3.91c) | 0 / n/a / n/a | **INCONCLUSIVE** |
| NFL | `r3_prev_blowout_tif` (B) | 211 / 0.9621 / 0.9007 | yes (F1 n=0 (skip); F2 n=81 hit=0.9259 edge=+2.65c; F3 n=130 hit=0.9846 edge=+8.32c) | 0 / n/a / n/a | **INCONCLUSIVE** |
| NFL | `r3_prev_blowout_short_rest` (B) | 251 / 0.9602 / 0.9014 | yes (F1 n=0 (skip); F2 n=123 hit=0.9350 edge=+3.41c; F3 n=128 hit=0.9844 edge=+8.24c) | 0 / n/a / n/a | **INCONCLUSIVE** |
| NFL | `r3_prior_low_spread_ge7_price90_95` (B) | 122 / 0.9672 / 0.9216 | yes (F1 n=6 hit=1.0000 edge=+8.50c; F2 n=79 hit=0.9620 edge=+3.90c; F3 n=37 hit=0.9730 edge=+5.35c) | 1 / 1.0000 / 0.9400 | **INCONCLUSIVE** |
| NFL | `r3_prior_low_spread_ge7_short_rest` (B) | 75 / 0.9467 / 0.9013 | yes (F1 n=0 (skip); F2 n=45 hit=0.9111 edge=+0.78c; F3 n=30 hit=1.0000 edge=+10.17c) | 0 / n/a / n/a | **INCONCLUSIVE** |
| NFL | `r3_off_hot_Rushing` (B) | 496 / 0.9254 / 0.8994 | yes (F1 n=167 hit=0.9042 edge=+0.52c; F2 n=205 hit=0.9463 edge=+4.72c; F3 n=124 hit=0.9194 edge=+1.89c) | 1 / 1.0000 / 0.9400 | **INCONCLUSIVE** |
| NFL | `r3_off_hot_Receiving` (B) | 1780 / 0.8831 / 0.9004 | yes (F1 n=588 hit=0.8673 edge=-3.28c; F2 n=763 hit=0.8952 edge=-0.59c; F3 n=429 hit=0.8834 edge=-1.62c) | 9 / 0.8889 / 0.8900 | **INCONCLUSIVE** |

Verdict counts: **{'INCONCLUSIVE': 23, 'NOT CONFIRMED': 1}**. No A rule passed BH/Bonferroni. The two B combined BH/Bonferroni survivors are both subsets of the earlier R2 Kalshi-props candidate and have holdout n<=1, so they are INCONCLUSIVE on holdout and fail cross-universe A replication (see red-team below).

## Discovery top cells (NFL, unique new masks; descriptive)

### A — real 2026 band 0.80-0.95 (real asks, top |edge|)

| Rule | n | hit | price | edge (c) | games | dates | BH q combined | fold stable |
|---|---|---|---|---|---|---|---|---|
| `r3_off_hot_Rushing` | 23 | 0.6087 | 0.8670 | -25.83c | 14 | 9 | 0.1984 | yes |
| `r3_prev_blowout_Passing` | 12 | 0.6667 | 0.8967 | -23.00c | 10 | 8 | 0.463 | no |
| `r3_prev_blowout_Rushing` | 16 | 0.6250 | 0.8344 | -20.94c | 13 | 6 | 0.4555 | no |
| `r3_indoor_Passing` | 23 | 0.6957 | 0.8887 | -19.30c | 11 | 8 | 0.1989 | yes |
| `r3_def_hot_Rushing` | 13 | 0.6923 | 0.8785 | -18.62c | 6 | 6 | 0.5595 | no |
| `r3_short_rest_indoor` | 3 | 1.0000 | 0.8500 | +15.00c | 1 | 1 | 1.0 | no |
| `r3_div_total_ge47` | 48 | 0.7083 | 0.8565 | -14.81c | 5 | 4 | 0.5595 | no |
| `r3_injury_active_Receiving` | 34 | 0.7647 | 0.9006 | -13.59c | 8 | 2 | 0.5403 | no |
| `r3_off_cold_Rushing` | 12 | 0.7500 | 0.8767 | -12.67c | 8 | 6 | 0.7211 | no |
| `r3_neutral` | 7 | 1.0000 | 0.8800 | +12.00c | 1 | 2 | 1.0 | no |
| `r3_player_tif` | 3 | 1.0000 | 0.8800 | +12.00c | 1 | 1 | 1.0 | no |
| `r3_off_hot_Passing` | 25 | 0.7600 | 0.8792 | -11.92c | 17 | 9 | 0.5553 | yes |

### B — Kalshi 85-95c (real asks, top |edge|)

| Rule | n | hit | price | edge (c) | games | dates | p_cons | BH q comb | fold stable |
|---|---|---|---|---|---|---|---|---|---|
| `r3_off_cold_Rushing` | 118 | 0.7966 | 0.9032 | -10.66c | 16 | 13 | 0.0097 | 0.1984 | yes |
| `r3_player_tif_Passing` | 8 | 1.0000 | 0.8975 | +10.25c | 3 | 3 | 0.421 | 0.855 | no |
| `r3_prior_low_spread_ge7_Receiving` | 177 | 0.9718 | 0.8994 | +7.24c | 11 | 10 | 0.0002 | 0.0171 | yes |
| `r3_prior_low_spread_ge7_side_no` | 186 | 0.9731 | 0.9029 | +7.02c | 11 | 10 | 0.0002 | 0.0171 | yes |
| `r3_quote_60_120_prop` | 12 | 0.8333 | 0.9017 | -6.83c | 9 | 8 | 0.6556 | 0.9549 | no |
| `r3_prior_low_spread_ge10` | 107 | 0.9626 | 0.8964 | +6.63c | 5 | 5 | 0.0324 | 0.3391 | yes |
| `r3_short_rest_indoor` | 162 | 0.8333 | 0.8991 | -6.58c | 3 | 3 | 0.1255 | 0.5403 | yes |
| `r3_prev_blowout_tif` | 211 | 0.9621 | 0.9007 | +6.14c | 7 | 6 | 0.0533 | 0.408 | yes |
| `r3_prior_low80_spread_ge7` | 173 | 0.9595 | 0.8991 | +6.04c | 11 | 10 | 0.0029 | 0.146 | yes |
| `r3_prev_blowout_short_rest` | 251 | 0.9602 | 0.9014 | +5.88c | 6 | 5 | 0.0156 | 0.1989 | yes |
| `r3_player_tif_Rushing` | 24 | 0.9583 | 0.9017 | +5.67c | 3 | 3 | 0.3016 | 0.7211 | no |
| `r3_prior_low_spread_ge7_price90_95` | 122 | 0.9672 | 0.9216 | +4.57c | 11 | 10 | 0.0332 | 0.3391 | yes |
| `r3_prior_low_spread_ge7_short_rest` | 75 | 0.9467 | 0.9013 | +4.53c | 3 | 3 | 0.1263 | 0.5403 | yes |
| `r3_grass` | 579 | 0.8601 | 0.8998 | -3.97c | 10 | 4 | 0.1168 | 0.5403 | no |

### C — fs_parlay_legs NFL historical 0.80-0.95 (book_contract descriptive; no holdout)

| Rule | n | hit | price | diff vs comp (pp) | games | p_cons | BH q | fold stable |
|---|---|---|---|---|---|---|---|---|
| `r3_fs_total_ge48_side_YES` | 57 | 0.5965 | 0.8323 | -14.92pp | 32 | 0.022 | 0.6447 | yes |
| `r3_fs_usage_ge8_rest_le5` | 26 | 0.8846 | 0.8296 | +14.53pp | 15 | 0.0929 | 0.9273 | yes |
| `r3_fs_wind_ge13_rush_yds` | 34 | 0.8824 | 0.8473 | +14.36pp | 21 | 0.0581 | 0.9255 | yes |
| `r3_fs_usage_ge8_wind_ge13` | 34 | 0.8529 | 0.8368 | +11.36pp | 21 | 0.1337 | 0.9273 | yes |
| `r3_fs_total_le40_QB` | 33 | 0.8485 | 0.8344 | +10.91pp | 31 | 0.1561 | 0.9273 | yes |
| `r3_fs_modal_ge10_rest_le5` | 56 | 0.8393 | 0.8394 | +10.09pp | 23 | 0.1054 | 0.9273 | yes |
| `r3_fs_ewm5_ge_line_rest_le6` | 68 | 0.8382 | 0.8299 | +10.05pp | 39 | 0.0631 | 0.9255 | yes |
| `r3_fs_temp_le42_RB` | 37 | 0.8378 | 0.8355 | +9.84pp | 18 | 0.1757 | 0.9273 | yes |
| `r3_fs_wopr_ge60_abs_spread_ge10` | 23 | 0.6522 | 0.8538 | -9.02pp | 13 | 0.3261 | 0.9706 | no |
| `r3_fs_total_ge48_route_ge50` | 50 | 0.6600 | 0.8350 | -8.35pp | 26 | 0.1835 | 0.9273 | yes |
| `r3_fs_wopr_ge60_wind_ge13` | 22 | 0.8182 | 0.8430 | +7.78pp | 19 | 0.4075 | 0.9706 | yes |
| `r3_fs_modal_ge10_rush_yds` | 271 | 0.8044 | 0.8394 | +7.35pp | 195 | 0.0105 | 0.5584 | yes |

C BH pass 0. C/D are historical descriptive support only and are not scored on the 2026 holdout.

### D — fs all rows (descriptive; BH pass 2 of 28, no holdout)

| Rule | n | hit | price | diff vs comp (pp) | games | p_cons | BH q | fold stable |
|---|---|---|---|---|---|---|---|---|
| `r3_fs_ewm5_lt_line_side_NO` | 16624 | 0.5500 | 0.5858 | +6.28pp | 561 | 0.0 | 0.0 | yes |
| `r3_fs_prior_low_side_NO` | 38328 | 0.5196 | 0.5467 | +3.68pp | 549 | 0.0 | 0.0005 | yes |
| `r3_fs_snap_ge80_spread_ge7` | 5430 | 0.5000 | 0.5334 | +0.00pp | 145 | 1.0 | 1.0 | no |
| `r3_fs_route_ge50_rest_le5` | 1362 | 0.5000 | 0.5333 | +0.00pp | 36 | 1.0 | 1.0 | no |

These D rows are `book_contract` descriptive hit-rate differences vs complement (side-conditioned; not a real-ask ROI/EDGE claim) and have no 2026 holdout coverage. Unconditioned D rules have hit=0.50 by construction (both sides present) and are uninformative.

## Red-team of R2 (pass 2) candidate and ledgers

| Check | B (Kalshi 85-95) | A (real 0.80-0.95) |
|---|---|---|
| n / games / dates | 222 / 11 / 10 | 49 / 9 / 7 |
| hit / price / edge | 0.9640 / 0.8989 / **+6.50c** | 0.8571 / 0.8847 / **-2.76c** |
| top game / date share | 0.203 / 0.243 | 0.367 / 0.367 |
| leave-one-game-out edge | [0.0575, 0.0796] | [-0.0538, 0.0044] |
| leave-one-date-out edge | [0.0533, 0.0796] | [-0.0502, -0.0019] |
| same sign all LOO / LODO | True / True | False / True |
| game-bootstrap 95% CI | [0.035, 0.101] | [-0.1295, 0.0865] |
| families | Passing n=18 +10.67c; Receiving n=177 +7.24c; Rushing n=27 -1.07c | Passing n=7 -0.57c; Receiving n=29 -2.45c; Rushing n=11 -7.91c; Scoring n=2 +13.50c |

- **R3 refinements (BH/Bonferroni survivors) remain B-only and A-negative:**

  - `r3_prior_low_spread_ge7_Receiving`: B n=177, 0.9718 vs 0.8994 (**+7.24c**), LOO [0.0656, 0.0823], CI [0.0465, 0.0996], overlap with R2 candidate 177/222 (Jaccard 0.7973); A n=29, 0.8621 vs 0.8866 (**-2.45c**), top-date share 0.448, LOO [-0.0554, 0.0075] (sign flips).

  - `r3_prior_low_spread_ge7_side_no`: B n=186, 0.9731 vs 0.9029 (**+7.02c**), LOO [0.0645, 0.0785], CI [0.0491, 0.0972], overlap with R2 candidate 186/222 (Jaccard 0.8378); A n=34, 0.8824 vs 0.8906 (**-0.82c**), top-date share 0.471, LOO [-0.0441, 0.0683] (sign flips).

- **Historical-season analog does not replicate:** `r3_fs_prior_low_spread_ge7` on `fs_parlay_legs` 0.80-0.95 (C): n=436, hit 73.62%, book ask 83.77%, **−0.65pp vs complement**, p_cons=0.784, BH q=0.984, fold stable **no** (F1 +2.01pp, F2 −3.79pp). D all rows: n=20008, 0.00pp. Strictly-prior hit rate `r3_fs_prior_hit_low` (C n=1812) is −3.04pp vs complement, p_cons=0.474. The reconstructed `fs_prior_hit>=0.95` has n=0 in the C band.

- **R2 top fold-stable A cells:** audit (discovery only) shows date concentration or cross-universe sign flip:

| Rule | A n | A edge | A top-date share | A bootstrap 95% CI | B n | B edge |
|---|---|---|---|---|---|---|
| `r2_protected_prop` | 123 | -14.11c | 0.4715 | [-0.2286, -0.0586] | 0 | n/a |
| `r2_implied_le19_Passing` | 15 | -13.80c | 0.2 | [-0.3572, 0.1264] | 44 | -2.75c |
| `r2_week_ge15_side_yes` | 149 | -12.61c | 0.396 | [-0.2185, -0.037] | 22 | +5.68c |
| `r2_prior_hit_high_spread_ge7` | 44 | -11.57c | 0.4318 | [-0.2574, -0.0197] | 431 | -1.96c |
| `r2_prior_hit_low_side_yes` | 61 | -9.85c | 0.2459 | [-0.2123, 0.0055] | 138 | +2.79c |
| `r2_lead_1_6` | 28 | -9.68c | 0.6786 | [-0.1613, -0.0363] | 0 | n/a |
| `r2_implied_le19_Rushing` | 28 | -8.00c | 0.2857 | [-0.2168, 0.06] | 136 | +3.34c |
| `r2_lead_ge12` | 41 | +7.83c | 0.7073 | [0.0314, 0.1162] | 0 | n/a |

- **R2 ledger audit:** R2 defined 205 / non-empty 179 A+B variants; BH family pass 1, combined pass 1, Bonferroni pass 1; frozen 16; holdout verdicts {'INCONCLUSIVE': 12, 'NOT CONFIRMED': 4} on 24 legs / 1 game. R2 had no CONFIRMED rule.

- **R3 consistent negative signal (`r3_off_cold_Rushing`)**: A n=12, −12.67c (8 games, CI [−40.37c, +6.14c]); B n=118, −10.66c (16 games, LOO −11.89c..−9.30c, CI [−15.93c, −2.78c], p_cons 0.0097, combined BH q=0.198). Not BH-certified and 0 holdout legs -> **INCONCLUSIVE / not confirmed**. `r3_off_hot_Rushing` is negative in A (−25.83c, n=23, CI [−41.47c, −10.97c]) but positive in B (+2.60c, n=496), so it is a cross-universe sign flip, not a reliable avoid rule. `r3_indoor_Passing` is −19.30c in A (n=23, CI [−33.50c, −6.39c]) but −0.35c in B (n=125), so NOT cross-universe.

## Variant count

- **Prior GB200-031:** pass 0 = 242 variants (169 A+B confirmatory, 52 fs_hi, 21 fs_all); R1 = 303 defined / 301 non-empty (190 A+B confirmatory, M=190); R2 = 309 defined / 282 non-empty (150 A+B unique new, M=150).

- **This R3 refill (NEW only):** 284 defined / 278 non-empty: A 80/80, B 86/86, C 88/84, D 30/28. Excluded 17 masks identical to R1/R2 definitions (12 A, 5 B), 13 duplicate masks inside R3, 7 C signature matches to prior C ledgers. **Unique new evaluations = 258** (A 73, B 80, C 77, D 28).

- **Confirmatory family M = 153** (A+B unique new masks); BH q=0.10 pass: A 0, B 3 family / 2 combined, combined 2; Bonferroni 0.05/153 pass: 2 (same B subsets). C/D BH passes: C 0, D 2 (descriptive).

- **Newly frozen and scored once on holdout:** 24 rules; verdicts {'INCONCLUSIVE': 23, 'NOT CONFIRMED': 1}.

## Guardrails

- Read-only on all inputs and databases (none opened/modified); no recorder, watchdog, port 8787, live model, running process, or other agents' processes touched; no bets/trading APIs; no git commit/push; no credential files read or printed.

- No synthetic-ask ROI/EDGE claim (`translated_main_fair` zero-vig rows not used); A/B use real Kalshi asks only; C/D labeled descriptive `book_contract`; no maker-priced ROI/EDGE claim so maker simulator not needed.

- Holdout rows (2026-12-28, 24 band legs / 1 game) scored only once after R3 rules were frozen; never used to choose/tune variants. Prior R2 holdout results are reported from R2's saved JSON, not re-scored.

- ET slate dates from game keys/`gameday` as stored; no raw UTC `[:10]` slicing on box-score JSONs. No recursive grep over `data/` or `*.db`.

- Disk hygiene: no raw prediction CSV/parquet dumps created; only compact ledgers (CSV), summary/eval JSONs, scripts, and this report remain.

## Files

- Script: `research/freebuff_runs/00_FBQ-GB200-031-R3_work/gb200_031_r3_refill3.py`
- Red-team script: `research/freebuff_runs/00_FBQ-GB200-031-R3_work/redteam_r3_own.py`
- Report builder: `research/freebuff_runs/00_FBQ-GB200-031-R3_work/make_report.py`
- Outputs: `refill3_summary.json`, `refill3_frozen_rules.json`, `refill3_holdout_eval.json`, `redteam_r2_audit.json`, `redteam_ledgers_audit.json`, `redteam_r3_own.json`, `variant_ledger_ab.csv`, `variant_ledger_c.csv`, `variant_ledger_d.csv`, `refill3_run.log` in the same work dir.
- Ledger: one summary record `GB200-031-R3_refill3` in `research/gb200_zero_miss/multiple_testing_ledger_gb200.jsonl`.
