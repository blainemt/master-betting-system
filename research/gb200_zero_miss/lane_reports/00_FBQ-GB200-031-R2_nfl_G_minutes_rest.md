# 00_FBQ-GB200-031-R2 — NFL G_minutes_rest (refill pass 2): NEW schedule/implied-total/role/weather variants + red-team of R1 and this pass's BH candidate

**Lane:** GB200-031 (`G_minutes_rest`, **NFL only**, never pooled with other sports) · **Refill pass 2** · **Date:** 2026-12-30 PT · **Research only:** no bets, no orders, no database writes, no live-system edits, no git commit/push.

New versioned report (`00_FBQ-GB200-031-R2_nfl_G_minutes_rest.md`); prior lane reports/ledgers were read only and not modified. Work dir: `research/freebuff_runs/00_FBQ-GB200-031-R2_work/` (script + compact ledgers + JSON summaries; no raw prediction dumps).

## Summary

- **Refill scope — NEW variants only, no repeated tests:** Prior GB200-031 pass 0 tested 242 variants (169 real-2026+Kalshi confirmatory, 52 fs_hi, 21 fs_all). R1 refill tested 303 defined / 301 non-empty new variants (190 A+B confirmatory, M=190; 0 BH/Bonferroni pass). This R2 pass tests new pregame-knowable feature families that earlier passes did not cover: **schedule density (4-in-14 / 4-in-21 days), previous-game road travel / two straight road games, look-ahead / pre-bye next-game turnaround, mini-bye rest 10-12, opponent rest extremes, implied team total from pregame total+spread, spread middle/big-blowout bins, week/weekday, entry-time (`lead_h` for real band, `quote_minutes` for Kalshi), new model/calibration gap flags, new protected/live interactions, and historical fs weather (`f_wind`, `f_temp`), implied total, modal-line gap (`f_line_vs_modal`), and recent-stat-vs-line (`f_ewm5_stat >= line`) variants.**
- **Variant count:** **309 defined / 282 non-empty** (A 112/99, B 93/80, C 78/77, D 26/26). After excluding **21 non-empty results identical to prior pass-0 results** (same mask, e.g. `r2_prior_hit_low`, `r2_line_rel_lo`, `r2_protected_prop`), **36 duplicate masks inside R2**, and 1 expression per A/B identical to R1 masks: **253 unique new variant evaluations** (A 80, B 70, C 77, D 26). **Confirmatory family M = 150** (A+B unique new masks).
- **Multiple testing (conservative p = max(game-cluster p, exact one-sided binomial p) for A/B; max(game-cluster two-sample p, two-proportion z p) for C/D):**
  - **A/B confirmatory:** BH q=0.10 **1 B pass**, 0 A pass, 1 combined pass; **Bonferroni (0.05/150 = 0.000333) 1 pass** — `r2_prior_hit_low_spread_ge7` in B (p_cons=0.000255; BH q family=0.0178, combined=0.0382).
  - **C/D descriptive:** C 0 BH pass; D 2 BH pass (historical book-contract descriptive only; no holdout).
- **Frozen rules scored once on the untouched holdout:** 16 rules (12 A + 4 B); verdicts: **INCONCLUSIVE 12, NOT CONFIRMED 4, CONFIRMED 0.** Holdout is still **24 band legs / 1 game / 1 date (2026-12-28 NYG-DET)**, baseline hit 87.50% vs price 89.71% (−2.21c), so no rule can reach the n≥10 confirmation bar except broad rules covering all 24 legs.
- **This pass's one BH/Bonferroni survivor — `r2_prior_hit_low_spread_ge7` (B: Kalshi 85-95c props) — is NOT CONFIRMED.** Discovery B: n=222, hit 96.40% vs ask 89.89% (**+6.50c**), 11 games / 10 dates, 3/3 folds positive. Within B it is not single-game driven (leave-one-game-out edge +5.75c to +7.96c; leave-one-date-out +5.33c to +7.96c; game-bootstrap 95% CI [+3.50c, +10.01c]; top game 20.3% of legs, top date 24.3%). **But red-team finds a cross-universe sign flip:** the same rule in A (real 2026 ticket band 0.80-0.95) is **−2.76c** (n=49, 85.71% vs 88.47%, 9 games / 7 dates, all folds negative, game-bootstrap CI [−12.95c, +8.65c]), and both parents are negative in A (`prior_hit<0.85` −6.14c; `abs_spread>=7` −6.29c). In B the parents are only +1.83c and +0.77c; the intersection jump to +6.50c rests on 11 games and all 222 legs are props (186 side=no, 177 receiving). Holdout matched only **n=2 legs (1 game), 2/2, price 91.5c** → **INCONCLUSIVE**. It is a lead to watch, not a confirmed edge; do not put it on the 80%+ ladder as proven.
- **Red-team of R1 (pass 1):** R1 ledger has 190 non-empty A+B variants, 0 BH/Bonferroni pass; its 24 frozen rules scored on the same 1-game holdout had 21 with n=0, one n=1, one n=13, one n=17 → 22 INCONCLUSIVE, 2 NOT CONFIRMED. Within B, R1's top positive cells (`r1_tif_Passing` +10.97c, `r1_spread_le3_Passing` +6.23c, `r1_spread_le3_side_yes` +4.73c, `r1_Rushing_spread_le3` +4.20c, `r1_total_le41_side_yes` +3.91c) are leave-one-game/date stable in B, **but every one of them is negative in A** (`r1_tif_Passing` A −2.31c n=13; `r1_spread_le3_Passing` A −5.00c n=24; `r1_spread_le3_side_yes` A −7.75c n=100; `r1_Rushing_spread_le3` A −13.36c n=22; `r1_total_le41_side_yes` A −6.42c n=50) and has **0 holdout rows**. R1's top cells overlap heavily (e.g. `r1_tif_Rushing` ∩ `r1_Rushing_spread_le3` = 71 legs, Jaccard 0.185; `r1_tif_Passing` ∩ `r1_spread_le3_Passing` = 19 legs). R1's negative-edge A cells (`r1_protected_*`, `r1_long_rest_spread_ge7`, `r1_spread_ge10_side_yes`) are concentrated on few games (top-date share 46–78%) and had no clean holdout replication. **No R1 or R2 rule is CONFIRMED for NFL 80-95% legs.**
- **80-95% target progress (plain):** no confirmed positive edge in the NFL 80-95% band from minutes/role/rest/three-in-four/blowout filters yet. The rest/role/schedule effects are small relative to the ~−2c to −6c baseline edge vs real asks in A, and the only statistically certified discovery cell (B props in big-spread games with a prior <85% hit history) fails the real-ticket universe check and has 2 holdout legs. Measured progress: better red-team criteria now reject cross-universe sign flips and require real-ask A replication; this lane has 1 BH/Bonferroni survivor in B but 0 CONFIRMED. Needs more games/dates, especially real 2026 ticket legs and post-12-28 holdout dates.

## Data and method

- Read-only derived inputs: `inputs/real_distinct_legs.parquet`, `inputs/kalshi_legs_85_95.csv.gz`, `inputs/fs_parlay_legs.parquet`, and `data/raw/nfl_games.csv` (schedule only). No database opened or modified.
- Universes (NFL only): **A** real distinct legs 0.80-0.95 discovery: n=554, hit 82.13%, price 87.02%, 65 games / 18 dates. **B** Kalshi 85-95c real asks: n=5165, hit 89.80%, ask 89.97%, 110 games / 41 dates. **C** fs_parlay_legs NFL 0.80-0.95 historical: n=1925, hit 74.13%, book ask 83.94%, 360 games (descriptive only; `book_contract`, no synthetic-ask/fair rows). **D** fs_parlay_legs NFL all: n=82076 (descriptive only). **HOLD** untouched real band on/after 2026-12-28: 24 legs / 1 game / 1 date.
- New pregame features: schedule rest buckets, 4-in-14/4-in-21 density, previous/next game road status, pre-bye / short-turnaround next game, implied team total = `total_line/2 − team_spread/2`, spread bins, week/weekday, `lead_h` buckets, `quote_minutes` buckets, model/calibration gaps, protected/live interactions, trailing prior hit/line relation and interactions, historical fs weather (`f_wind`, `f_temp`), implied total, modal-line gap, `f_ewm5_stat >= line`, role x implied/weather/alt-distance interactions. All filters use strictly pregame-knowable fields; post-game fields (`game_margin`, `blowout20`) are never used as filters.
- P-values: A/B `p_cons = max(cluster p vs price, exact one-sided binomial p)`; BH q=0.10 within family and combined A+B confirmatory family (M=150 unique new masks); Bonferroni alpha 0.05/M = 0.000333. Folds: 3 chronological folds for A/B (by ET game date); 3 seasons for C/D. All masks are deduped against prior pass-0/R1 results (non-empty signature match) and internally.
- Holdout scored once after rules were frozen; never used to choose/tune rules. No synthetic-ask/fair ROI claims: A/B use real Kalshi asks; C/D are labeled descriptive hit-rate differences vs complement (`edge_vs_comp`), not ROI/EDGE claims. No maker-priced claim, so no maker adverse-selection simulation needed.

## Candidate filter table — R2 frozen rules scored once on holdout

All are **NFL**. Verdict rule: CONFIRMED requires combined BH q≤0.10, fold-stable discovery, same sign, |holdout edge|≥0.5c, not a negative control, and holdout n≥10; n<10 → INCONCLUSIVE; otherwise NOT CONFIRMED.

| Sport | Rule | Discovery n / hit / price | Fold stability | Holdout n / hit / price | Verdict |
|---|---|---|---|---|---|
| NFL | `r2_implied_le19_Passing` (A) | 15 / 0.7333 / 0.8713 | yes (F2 −15.71c, F3 −20.17c) | 0 / n/a / n/a | **INCONCLUSIVE** |
| NFL | `r2_week_ge15_side_yes` (A) | 149 / 0.7517 / 0.8778 | yes (F2 −25.28c, F3 −10.87c) | 19 / 0.8421 / 0.8984 | **NOT CONFIRMED** |
| NFL | `r2_prior_hit_high_spread_ge7` (A) | 44 / 0.7727 / 0.8884 | yes (F1 −3.64c, F2 −10.13c, F3 −35.83c) | 5 / 1.0000 / 0.8860 | **INCONCLUSIVE** |
| NFL | `r2_prior_hit_low_side_yes` (A) | 61 / 0.7705 / 0.8690 | yes (F1 −13.50c, F3 −10.33c) | 2 / 1.0000 / 0.9150 | **INCONCLUSIVE** |
| NFL | `r2_lead_1_6` (A) | 28 / 0.7857 / 0.8825 | yes (F1 −9.67c, F3 −9.68c) | 11 / 0.9091 / 0.9000 | **NOT CONFIRMED** |
| NFL | `r2_implied_le19_Rushing` (A) | 28 / 0.7857 / 0.8657 | yes (F1 −3.67c, F2 −4.06c, F3 −26.60c) | 0 / n/a / n/a | **INCONCLUSIVE** |
| NFL | `r2_lead_ge12` (A) | 41 / 0.9756 / 0.8973 | yes (F1 +6.52c, F2 +11.00c) | 4 / 0.7500 / 0.8825 | **INCONCLUSIVE** |
| NFL | `r2_week_ge14_prop` (A) | 242 / 0.8017 / 0.8795 | yes (F2 −5.82c, F3 −8.64c) | 17 / 0.8824 / 0.8965 | **NOT CONFIRMED** |
| NFL | `r2_neg_day_mod3` (negative control, A) | 209 / 0.8134 / 0.8887 | yes (all folds negative) | 0 / n/a / n/a | **INCONCLUSIVE** |
| NFL | `r2_dense_4in21` (A) | 315 / 0.7905 / 0.8653 | yes (F1 −4.30c, F2 −4.35c, F3 −11.80c) | 0 / n/a / n/a | **INCONCLUSIVE** |
| NFL | `r2_week_ge14` (A) | 276 / 0.8043 / 0.8782 | yes (F2 −6.95c, F3 −7.56c) | 24 / 0.8750 / 0.8971 | **NOT CONFIRMED** |
| NFL | `r2_home2` (A) | 82 / 0.8049 / 0.8677 | yes (F1 −11.20c, F2 −3.15c, F3 −5.00c) | 0 / n/a / n/a | **INCONCLUSIVE** |
| NFL | `r2_prior_hit_low_spread_ge7` (B) | 222 / 0.9640 / 0.8989 | yes (F1 +10.33c, F2 +7.10c, F3 +4.89c) | 2 / 1.0000 / 0.9150 | **INCONCLUSIVE** |
| NFL | `r2_quote_gt120` (B) | 41 / 1.0000 / 0.9015 | yes (F2 +8.40c, F3 +9.97c) | 0 / n/a / n/a | **INCONCLUSIVE** |
| NFL | `r2_prior_hit_low_side_yes` (B) | 138 / 0.9058 / 0.8779 | yes (F1 +1.90c, F2 +1.29c, F3 +5.62c) | 2 / 1.0000 / 0.9150 | **INCONCLUSIVE** |
| NFL | `r2_implied_le19_Passing` (B) | 44 / 0.8636 / 0.8911 | yes (F1 −4.54c, F2 −3.07c, F3 −1.00c) | 0 / n/a / n/a | **INCONCLUSIVE** |

Verdict counts: **{'INCONCLUSIVE': 12, 'NOT CONFIRMED': 4, 'CONFIRMED': 0}**. No A rule passed BH/Bonferroni. Only `r2_prior_hit_low_spread_ge7` passed combined BH and Bonferroni, and its holdout n=2 cannot confirm it.

## Discovery top cells (NFL, unique new masks; descriptive)

### A — real 2026 band 0.80-0.95 (real asks, top |edge|)

| Rule | n | hit | price | edge (c) | games | BH q family | fold stable |
|---|---|---|---|---|---|---|---|
| `r2_protected_total_le41` | 25 | 0.7200 | 0.8748 | −15.48 | 4 | 0.656 | no |
| `r2_implied_ge24_dog` | 31 | 0.7419 | 0.8858 | −14.39 | 5 | 0.656 | no |
| `r2_implied_le19_Passing` | 15 | 0.7333 | 0.8713 | −13.80 | 10 | 0.677 | yes |
| `r2_week_ge15_side_yes` | 149 | 0.7517 | 0.8778 | −12.61 | 16 | 0.310 | yes |
| `r2_prior_hit_high_spread_ge7` | 44 | 0.7727 | 0.8884 | −11.57 | 12 | 0.394 | yes |
| `r2_rest_10_12` | 68 | 0.7794 | 0.8851 | −10.57 | 9 | 0.480 | no |
| `r2_opp_rest_ge13` | 38 | 0.7632 | 0.8634 | −10.03 | 9 | 0.656 | no |
| `r2_dense_4in21` | 315 | 0.7905 | 0.8653 | −7.48 | 59 | 0.310 | yes |
| `r2_home2` | 82 | 0.8049 | 0.8677 | −6.28 | 22 | 0.432 | yes |
| `r2_neg_day_mod3` (control) | 209 | 0.8134 | 0.8887 | −7.53 | 49 | 0.349 | yes |

### B — Kalshi 85-95c (real asks, top by p_cons / |edge|)

| Rule | n | hit | price | edge (c) | games | dates | p_cons | BH q comb | fold stable |
|---|---|---|---|---|---|---|---|---|---|
| `r2_prior_hit_low_spread_ge7` | 222 | 0.9640 | 0.8989 | +6.50 | 11 | 10 | 0.000255 | 0.0382 | yes |
| `r2_quote_gt120` | 41 | 1.0000 | 0.9015 | +9.85 | 8 | 6 | 0.0142 | 0.388 | yes |
| `r2_week_ge14_short_rest` | 34 | 1.0000 | 0.8979 | +10.21 | 6 | 4 | 0.0257 | 0.463 | no |
| `r2_fri` | 32 | 1.0000 | 0.8941 | +10.59 | 3 | 1 | 0.0278 | 0.463 | no |
| `r2_spread_mid_prop` | 2014 | 0.8793 | 0.8997 | −2.03 | 29 | 17 | 0.0775 | 0.645 | no |
| `r2_prior_hit_low_short_rest` | 142 | 0.9437 | 0.9025 | +4.11 | 8 | 7 | 0.0992 | 0.701 | no |
| `r2_rest_eq5` | 18 | 1.0000 | 0.8972 | +10.28 | 4 | 2 | 0.1420 | 0.746 | no |
| `r2_tif_rest_diff_neg` | 17 | 1.0000 | 0.8965 | +10.35 | 5 | 3 | 0.1671 | 0.746 | no |

### C — fs_parlay_legs NFL historical 0.80-0.95 (book_contract descriptive; no holdout)

| Rule | n | hit | price | diff vs comp (pp) | games | p_cons | BH q | fold stable |
|---|---|---|---|---|---|---|---|---|
| `r2_fs_temp_le40_rush_yds` | 25 | 0.9200 | 0.8320 | +18.11 | 16 | 0.0400 | 0.761 | yes |
| `r2_fs_wind_ge10_QB` | 25 | 0.9200 | 0.8429 | +18.11 | 22 | 0.0400 | 0.761 | yes |
| `r2_fs_tif_player_route_ge50` | 17 | 0.5882 | 0.8366 | −15.44 | 8 | 0.2241 | 0.761 | yes |
| `r2_fs_implied_le18_QB` | 27 | 0.8889 | 0.8303 | +14.97 | 27 | 0.0778 | 0.761 | yes |
| `r2_fs_rest_le5_implied_le18` | 50 | 0.8600 | 0.8436 | +12.19 | 13 | 0.0521 | 0.761 | yes |
| `r2_fs_ewm5_stat_ge_line_rest_le5` | 38 | 0.8421 | 0.8357 | +10.28 | 17 | 0.1518 | 0.761 | yes |
| `r2_fs_modal_ge10_rec_yds` | 608 | 0.7072 | 0.8424 | −4.98 | 280 | 0.0204 | 0.761 | yes |

C BH pass 0. C/D are historical descriptive support only and are not scored on the 2026 holdout.

### D — fs all rows (descriptive; BH pass 2, no holdout)

| Rule | n | hit | price | diff vs comp (pp) | games | p_cons | BH q | fold stable |
|---|---|---|---|---|---|---|---|---|
| `r2_fs_wind_ge10_side_NO` | 8055 | 0.5390 | 0.5485 | +4.33 | 111 | 0.000289 | 0.00376 | yes |
| `r2_fs_modal_le_m3_side_NO` | 2656 | 0.4462 | 0.4719 | −5.56 | 550 | 0.00000087 | 0.000023 | yes |

These are `book_contract` descriptive hit-rate differences on all rows (not a real-ask ROI/EDGE claim) and have no 2026 holdout coverage.

## Red-team of R1 (pass 1) candidates and ledger

| Check | Finding |
|---|---|
| R1 A+B ledger | 190 non-empty variants; BH family pass 0, combined pass 0, Bonferroni 0 |
| R1 frozen holdout | 24 rules; holdout n distribution: 21×n=0, 1×n=1, 1×n=13, 1×n=17 (all 1 game, 24 legs); 22 INCONCLUSIVE, 2 NOT CONFIRMED, 0 CONFIRMED |
| R1 top B stability within B | `r1_tif_Passing` (n=34, 10 games): LOO +10.75c..+11.14c, LODO +10.75c..+11.14c, bootstrap CI [+10.31c, +11.51c]; `r1_spread_le3_Passing` (n=115, 24 games): LOO +5.92c..+7.06c, CI [+2.84c, +9.73c]; `r1_Rushing_spread_le3` (n=315, 24 games): LOO +3.80c..+4.98c, CI [+0.85c, +7.33c]. Stable inside B. |
| Cross-universe A replication (red-team) | **All R1 top positive B cells are negative in A**: `r1_tif_Passing` A n=13 −2.31c; `r1_spread_le3_Passing` A n=24 −5.00c; `r1_spread_le3_side_yes` A n=100 −7.75c; `r1_Rushing_spread_le3` A n=22 −13.36c; `r1_total_le41_side_yes` A n=50 −6.42c; `r1_tif_Rushing` A n=6 −38.50c. Only `r1_tif_Game` is positive in A (n=10, +15.50c) but it has 0 holdout rows and small n. |
| R1 top-cell overlap | `r1_tif_Rushing` ∩ `r1_Rushing_spread_le3` = 71 legs (Jaccard 0.185); `r1_tif_Passing` ∩ `r1_spread_le3_Passing` = 19 (0.146); `r1_spread_le3_Passing` ∩ `r1_spread_le3_side_yes` = 39 (0.134). They are not independent confirmations. |
| R1 top A negative cells | `r1_protected_spread_ge7` n=45, 4 games, top-date share 71.1%, CI [−37.79c, −8.13c]; `r1_long_rest_spread_ge7` n=46, 6 games, top-date 78.3%; `r1_spread_ge10_side_yes` n=21, 5 games, top-date 66.7%. Concentration high; holdout did not replicate (NOT CONFIRMED). |
| R1 C top | `r1_alt_eq0_side_NO` n=25 top-date share 36%, 13 dates; no BH pass; descriptive only. |

**Conclusion of R1 red-team:** R1's "no confirmed edge" verdict stands. Its top B cells are stable inside the Kalshi 85-95c universe but do not replicate in the real-ticket A universe, and have zero holdout coverage; they should not be promoted.

## Red-team of this pass's BH/Bonferroni candidate (`r2_prior_hit_low_spread_ge7`, B)

| Check | B (Kalshi 85-95) | A (real 0.80-0.95) | Holdout |
|---|---|---|---|
| n / games / dates | 222 / 11 / 10 | 49 / 9 / 7 | 2 / 1 / 1 |
| hit / price / edge | 0.9640 / 0.8989 / **+6.50c** | 0.8571 / 0.8847 / **−2.76c** | 1.0000 / 0.9150 / +8.50c |
| top game / date share | 20.3% / 24.3% | 36.7% / 36.7% | 100% / 100% |
| leave-one-game-out edge | +5.75c..+7.96c (all +) | −5.38c..+0.44c (sign flips) | n/a |
| leave-one-date-out edge | +5.33c..+7.96c (all +) | −5.02c..−0.19c (all −) | n/a |
| game-bootstrap 95% CI | [+3.50c, +10.01c] | [−12.95c, +8.65c] | n/a |
| price bands | 85-90: n=100 +8.87c; 90-95: n=122 +4.57c | 80-85 n=13 +1.62c; 85-90 −14.09c; 90-95 −0.04c | 1 leg each in 85-90, 90-95 |
| families | Receiving n=177 +7.24c; Passing n=18 +10.67c; Rushing n=27 −1.07c | Receiving −2.45c; Rushing −7.91c; Passing −0.57c | 1 receiving, 1 rushing |
| parents | prior_hit<0.85 +1.83c (n=950); abs_spread≥7 +0.77c (n=1232); intersection +6.50c | prior_hit<0.85 −6.14c; abs_spread≥7 −6.29c; intersection −2.76c | n/a |

- All 222 B legs are props (`is_prop`); 186 side=no (hit 97.31%, +7.02c). Per-game: 7 of 11 games hit 100% (5–37 legs each); the two largest games (JAC-BAL 45 legs +0.8c, ARI-LAR 37 legs +10.3c) show the edge is not from only the largest game, but 11 games is a small cluster count.
- **Why it is not confirmed:** it fails to replicate with the same sign in the real-ticket A universe (fold-stable negative there), it is concentrated in 11 games/10 dates, and the holdout has only 2 matching legs in 1 game. Under the pre-declared rule, the holdout n<10 → **INCONCLUSIVE** (and the cross-universe sign flip means NOT CONFIRMED in plain terms). Treat as a candidate for future data accumulation, not an active 80%+ ladder rule.

## Variant count

- **Prior GB200-031 lane:** pass 0 = 242 variants (169 A+B confirmatory, 52 fs_hi, 21 fs_all); R1 refill = 303 defined / 301 non-empty (190 A+B confirmatory, M=190).
- **This R2 refill (NEW only):** 309 defined / 282 non-empty: A 112/99, B 93/80, C 78/77, D 26/26. Excluded: 21 non-empty results identical to prior pass 0, 36 duplicate masks within R2, 1 A + 1 B expression identical to R1 masks. **Unique new evaluations = 253 (A 80, B 70, C 77, D 26).**
- **Confirmatory family M = 150** (A+B unique new masks); BH q=0.10 pass: A 0, B 1, combined 1; Bonferroni 0.05/150 pass: 1 (same B cell). C/D BH passes: C 0, D 2 (descriptive).
- **Newly frozen and scored once on holdout:** 16 rules; verdicts {'INCONCLUSIVE': 12, 'NOT CONFIRMED': 4, 'CONFIRMED': 0}.

## Guardrails

- Read-only on all inputs and databases (none opened/modified); no recorder, watchdog, port 8787, live model, running process, other agents' processes touched; no bets/trading APIs; no git commit/push; no credential files read or printed.
- No synthetic-ask ROI/EDGE claim (`translated_main_fair` zero-vig rows not used); A/B use real Kalshi asks only; C/D labeled descriptive `book_contract`; no maker-priced ROI/EDGE claim so maker simulator not needed.
- Holdout rows (2026-12-28, 24 band legs / 1 game) scored only once after R2 rules were frozen; never used to choose/tune variants.
- ET slate dates from game keys/`gameday` as stored; no raw UTC `[:10]` slicing on box-score JSONs. No recursive grep over `data/` or `*.db`.
- Disk hygiene: no raw prediction CSV/parquet dumps created; only compact ledgers (CSV), summary/eval JSONs, script, and this report remain.

## Files

- Script: `research/freebuff_runs/00_FBQ-GB200-031-R2_work/gb200_031_r2_refill2.py`
- Outputs: `refill2_summary.json`, `refill2_frozen_rules.json`, `refill2_holdout_eval.json`, `redteam_r1_audit.json`, `redteam_r2_audit.json`, `variant_ledger_ab.csv`, `variant_ledger_c.csv`, `variant_ledger_d.csv`, `refill2_run.log` in the same work dir.
- Ledger: one summary record `GB200-031-R2_refill2` in `research/gb200_zero_miss/multiple_testing_ledger_gb200.jsonl`.
