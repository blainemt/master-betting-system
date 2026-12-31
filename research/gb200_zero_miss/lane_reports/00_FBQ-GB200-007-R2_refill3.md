# GB200-007-R2 refill3 — Refill pass 3 (R2): NBA minutes/role, rest, schedule density and blowout on 80–95% legs

**Lane:** G_minutes_rest (NBA only) · **Date:** 2026-12-30 · **Research only — no bets, no orders, no DB/API calls, no git push.**

## Summary

- **Scope & data:** NBA only (`sport == "nba"`), real Kalshi ticket legs in the 80–95% band (`0.80 <= price < 0.95`). Discovery (`is_holdout == 0`, 2026-10-21..2026-12-27): **4,208 legs, 263 games, 37 slate dates** (folds F1/F2/F3 = 1,279/1,177/1,752). Holdout (`is_holdout == 1`, 2026-12-28..2026-12-29): **240 legs, 10 games, 2 dates**, scored once after freezing. Independent quote universe: `kalshi_legs_85_95.csv.gz` NBA **13,615 quotes / 393 games / 55 dates (Oct 21–Dec 26 2026; no holdout rows)**. Multi-season synthetic descriptive: `fs_parlay_legs.parquet` NBA **224,180** eligible rows.
- **Variant count:** **134 formal new-variant discovery tests** (138 defined; 4 empty masks skipped) across 5 families (36 triple band×role×rest + 34 role×new-feature + 29 timezone/ET/density windows + 24 market-gap/lead-time + 11 alt-line/side/period). **0 rule-string duplicates** vs pass1/pass2/refill2 ledgers. BH q=0.10 passes: **0** (smallest BH q = **0.437**); Bonferroni (alpha=0.05/134 = **0.00037**) passes: **0**; fold-stable: **33/134**. Supporting/replication: **37** new Kalshi quote-universe variants (0 BH, 9 fold-stable), **19** FS descriptive synthetic-only variants (5 BH-pass *within the descriptive family only*; no edge/ROI claim), **1** real-vig baseline row, **63** red-team diagnostics of refill2 top signals, **21** Kalshi red-team rows. Frozen holdout evaluations: **40 rules** (15 candidates + 25 references), scored once; holdout BH passes: **0**. Combined multiple-testing ledger: **315 rows**.
- **No new candidate is CONFIRMED on holdout.** Of the 15 frozen discovery candidates: **CONFIRMED = 0, NOT CONFIRMED = 4, INCONCLUSIVE = 11**. References: 13 NOT CONFIRMED, 12 INCONCLUSIVE. No discovery variant passed BH/Bonferroni (smallest BH q = 0.437), so under the pre-declared verdict rule no candidate can be CONFIRMED. Holdout disclosure: this is the **4th lane look** at the Dec 28–29 holdout (pass1, pass2, refill2, refill3); candidates were frozen (SHA-256 `b40779af3072daca904758163918ed8a852149e2c2db8720a572d45cfa8069a2`) before this stream's single holdout scoring pass.
- **Baseline (80–95% band):** discovery hit **88.19%** vs price **88.52%** (edge **−0.33c**, p_cons=0.570); holdout hit **92.08%** vs **90.27%** (edge **+1.82c**, p_cons=0.587, 10 games). Baseline is approximately fair; no band-level tilt.
- **New refill3 discovery signals — all fail multiplicity and/or holdout:**
  - **`side=no & three_in_four`** (new, top signal): **93.30%** vs 89.05% (**+4.25c**, n=418, 46 games, p=0.0054, 3/3 folds, BH q=0.437) → holdout n=33, 6 games, **−1.79c (reversed)** → **NOT CONFIRMED**.
  - **`start_sometimes & late_et`** (new): **78.98%** vs 88.52% (**−9.54c**, n=176, 35 games, p=0.0065, 3/3 folds) → holdout n=3, 1 game → **INCONCLUSIVE**. Re-echoes the pass2/refill2 unstable-role caution in late ET games.
  - **`P8590 & three_in_four & l5<25`** (+8.65c, n=77, p=0.016) and **`late_et & props`** (−3.12c, n=1,051, 54 games, p=0.017) are fold-stable but holdout n/games too small → **INCONCLUSIVE**.
  - **Unstable-role × new features** (`start_sometimes & home_streak_ge3` −9.00c, `start_sometimes & g8>=5` −6.39c, `P8590 & rest_diff>=1 & start_sometimes` −14.24c) stay negative like refill2; all holdout n=1–5 → **INCONCLUSIVE**.
  - **`lead_h>=6 & density_diff<=-1`** +6.72c (n=74, 25 games, p=0.122, 3/3 folds) → holdout **+7.11c** (n=35, 5 games) same sign but fails discovery BH → **NOT CONFIRMED** (do not use).
  - **`tz_cross2 & rest2`** −3.36c (n=246, 40+ games, p=0.100, fs) and **`tz_cross2 & rest3+`** −4.70c (n=175, p=0.098, fs) add travel/rest caution; holdout n=0–8 → **INCONCLUSIVE**.
- **Red-team of refill2 top signals (63 diagnostics):** all 8 refill2 top signals keep their sign under leave-one-game-out and leave-one-date-out. Threshold sweeps hold for the role signals (start_rate cuts 0.3–0.7 all negative; `P8085 & home` −20 to −28c; `props & rest3+` −7 to −10c; `rest_diff>=1` −6 to −10c). **Caveats reinforced:** (a) the `P8085 & home & start_sometimes` and other role avoid signals are still **December-heavy** (Oct+Nov n=10–26, mostly ns; Dec significant); (b) the keep-direction `min_trend_l10>=3 & b2b` effect is **threshold-fragile** (cut >=2 gives −0.74c ns; >=4 +6.21c p=0.23; >=5 +4.56c n=16 p=1.0); `abs_spread<=4 & three_in_four` holds at cuts <=3/<=4 but not <=2/<=5/<=6; (c) complements are ~zero (differential real). Refill2 candidates hold up as discovery-robust risks, **not confirmed edges**.
- **Kalshi quote-universe replication (37 net-new variants, 0 BH, 9 fold-stable):** rest-advantage negatives persist across new slices: `quote<30m & rest_diff>=1` −1.81pp vs ask / −0.65pp mid (fs), `side=no & rest_diff>=1` −2.41pp / −1.28pp (fs), `tz_east & rest2` −2.96pp / −1.75pp (fs), `tz_cross2 & props` −2.19pp / −1.04pp (fs), `PTS & rest3+` −1.76pp / −0.82pp (fs), `rest_disadv2 & ask>=0.90` −5.55pp / −4.55pp (n=130, 7 games, fs). Kalshi red-team: refill2 K cells keep sign under LOGO/LODO and ask/quote thresholds but are **December-only** and fail BH. Caution only.
- **FS multi-season synthetic (19 new descriptive variants, NO edge/ROI claims — fair==ask zero-vig):** 5 BH-pass *within descriptive family*: `f_prior_miss>=0.25 & f_pct_min24<0.5` −4.48pp (3/3 seasons), `f_prior_miss>=0.25 & f_b2b==1` −4.28pp (3/3), `f_n_prior<=15 & f_three_in_four==1` −2.28pp (3/3), `f_prior_over<=0.35 & f_b2b==1` −1.70pp (3/3), `f_three_in_four==1 & f_travel>=500` −0.87pp (3/3). `f_prior_miss` (prior leg miss rate) is the strongest new descriptive signal but is unavailable in the real-leg feature extract; **eligible_for_edge_claim = False on every row**.

## Candidate filters (frozen before holdout scoring)

| Candidate | Sport | Rule | Discovery n / hit / price | Discovery edge | p_cons | BH q | Fold stability | Holdout n / games / hit / price | Holdout edge | Verdict |
|---|---|---|---:|---:|---:|---:|---|---:|---:|---|
| R4D095 | nba | `side=no & three_in_four` | 418 / 93.30% / 89.05% | +4.25c | 0.0054 | 0.437 | yes | 33 / 6 / 87.88% / 89.67% | -1.79c | **NOT CONFIRMED** |
| R4D032 | nba | `start_sometimes & late_et` | 176 / 78.98% / 88.52% | -9.54c | 0.0065 | 0.437 | yes | 3 / 1 / 100.00% / 91.00% | +9.00c | **INCONCLUSIVE** |
| R4D118 | nba | `P8590 & three_in_four & l5<25` | 77 / 96.10% / 87.45% | +8.65c | 0.0157 | 0.560 | yes | 4 / 3 / 100.00% / 86.50% | +13.50c | **INCONCLUSIVE** |
| R4D029 | nba | `late_et & props` | 1051 / 85.44% / 88.56% | -3.12c | 0.0167 | 0.560 | yes | 41 / 2 / 90.24% / 90.12% | +0.12c | **INCONCLUSIVE** |
| R4D110 | nba | `P8590 & rest_diff>=1 & start_sometimes` | 37 / 72.97% / 87.22% | -14.24c | 0.0678 | 0.730 | yes | 1 / 1 / 100.00% / 88.00% | +12.00c | **INCONCLUSIVE** |
| R4D092 | nba | `side=no & start_sometimes` | 330 / 85.45% / 89.43% | -3.98c | 0.0881 | 0.730 | yes | 5 / 2 / 80.00% / 90.60% | -10.60c | **INCONCLUSIVE** |
| R4D009 | nba | `tz_cross2 & rest3+` | 175 / 84.00% / 88.70% | -4.70c | 0.0984 | 0.730 | yes | 0 / 0 / — / — | — | **INCONCLUSIVE** |
| R4D004 | nba | `tz_cross2 & rest2` | 246 / 85.77% / 89.13% | -3.36c | 0.1003 | 0.730 | yes | 8 / 1 / 100.00% / 91.00% | +9.00c | **INCONCLUSIVE** |
| R4D115 | nba | `P8590 & three_in_four & props` | 310 / 90.32% / 87.20% | +3.12c | 0.1062 | 0.730 | yes | 16 / 6 / 68.75% / 87.38% | -18.62c | **NOT CONFIRMED** |
| R4D087 | nba | `lead_h>=6 & density_diff<=-1` | 74 / 93.24% / 86.53% | +6.72c | 0.1224 | 0.730 | yes | 35 / 5 / 97.14% / 90.03% | +7.11c | **NOT CONFIRMED** |
| R4D102 | nba | `P8085 & away & l5<25` | 46 / 71.74% / 82.20% | -10.46c | 0.1398 | 0.730 | yes | 1 / 1 / 100.00% / 84.00% | +16.00c | **INCONCLUSIVE** |
| R4D001 | nba | `tz_west & b2b` | 178 / 93.82% / 88.84% | +4.98c | 0.1410 | 0.730 | yes | 15 / 1 / 93.33% / 89.80% | +3.53c | **INCONCLUSIVE** |
| R4D081 | nba | `P9095 & cal_gap<0` | 210 / 88.57% / 91.80% | -3.23c | 0.1497 | 0.730 | yes | 1 / 1 / 100.00% / 90.00% | +10.00c | **INCONCLUSIVE** |
| R4D062 | nba | `start_sometimes & min_trend_l10>=3` | 134 / 83.58% / 88.57% | -4.99c | 0.1762 | 0.730 | yes | 10 / 4 / 90.00% / 91.10% | -1.10c | **NOT CONFIRMED** |
| R4D003 | nba | `tz_cross2 & b2b` | 136 / 93.38% / 88.52% | +4.86c | 0.1827 | 0.730 | yes | 0 / 0 / — / — | — | **INCONCLUSIVE** |

Reference rules scored in the same single holdout pass (prior pass1/pass2/refill2 signals and baselines):

| Reference | Rule | Discovery n / hit / price | Discovery edge | Fold stability | Holdout n / games / hit / price | Holdout edge | Verdict |
|---|---|---:|---:|---|---:|---:|---|
| band_80_85 | `price 0.80-0.85` | 786 / 80.15% / 82.26% | -2.11c | yes | 7 / 4 / 100.00% / 82.29% | +17.71c | INCONCLUSIVE |
| band_85_90 | `price 0.85-0.90` | 1430 / 87.41% / 87.15% | +0.26c | no | 70 / 10 / 88.57% / 87.47% | +1.10c | NOT CONFIRMED |
| band_90_95 | `price 0.90-0.95` | 1992 / 91.92% / 91.98% | -0.06c | no | 163 / 10 / 93.25% / 91.81% | +1.44c | NOT CONFIRMED |
| p2_start_strict | `P2: start_rate in (0,0.5] strict` | 585 / 83.93% / 88.68% | -4.75c | yes | 23 / 7 / 95.65% / 90.48% | +5.17c | NOT CONFIRMED |
| p2_p8085_start_strict | `P2: P08085 & start_rate in (0,0.5] strict` | 97 / 63.92% / 82.23% | -18.31c | yes | 0 / 0 / — / — | — | INCONCLUSIVE |
| p2_spread612_pts | `P2: abs_spread [6,12) & prop_pts` | 295 / 82.71% / 88.41% | -5.69c | yes | 8 / 2 / 100.00% / 89.50% | +10.50c | INCONCLUSIVE |
| p2_aws_b2b | `P2: away_streak_ge2 & b2b` | 225 / 92.89% / 88.59% | +4.30c | yes | 15 / 1 / 93.33% / 89.80% | +3.53c | INCONCLUSIVE |
| p2_accel_m2 | `P2: min_accel (l5-l10) <= -2` | 314 / 92.04% / 88.65% | +3.39c | yes | 8 / 4 / 87.50% / 91.62% | -4.12c | INCONCLUSIVE |
| r3_p8085_home_ss | `R3: P8085 & home & start_sometimes` | 57 / 59.65% / 82.33% | -22.68c | yes | 0 / 0 / — / — | — | INCONCLUSIVE |
| r3_p8085_ss_rest2 | `R3: P8085 & start_sometimes & rest2` | 58 / 62.07% / 82.21% | -20.14c | yes | 0 / 0 / — / — | — | INCONCLUSIVE |
| r3_props_ss_rest3p | `R3: props & start_sometimes & rest3+` | 160 / 79.38% / 88.87% | -9.49c | yes | 2 / 2 / 100.00% / 90.50% | +9.50c | INCONCLUSIVE |
| r3_rdf_ss | `R3: rest_diff>=1 & start_sometimes` | 117 / 79.49% / 89.42% | -9.93c | yes | 5 / 3 / 100.00% / 90.80% | +9.20c | INCONCLUSIVE |
| r3_abs4_ss | `R3: abs_spread<=4 & start_sometimes` | 229 / 81.66% / 88.59% | -6.93c | yes | 3 / 1 / 100.00% / 90.33% | +9.67c | INCONCLUSIVE |
| r3_abs4_t34 | `R3: abs_spread<=4 & three_in_four` | 292 / 92.47% / 88.43% | +4.03c | yes | 23 / 1 / 73.91% / 90.17% | -16.26c | INCONCLUSIVE |
| r3_tr10p_b2b | `R3: min_trend_l10>=3 & b2b` | 116 / 93.97% / 88.95% | +5.02c | yes | 12 / 3 / 100.00% / 89.75% | +10.25c | NOT CONFIRMED |
| p1_start05 | `P1: base_start_rate_l10<=0.5` | 865 / 85.90% / 88.78% | -2.89c | yes | 37 / 9 / 97.30% / 90.24% | +7.05c | NOT CONFIRMED |
| p1_3in4_rest2 | `P1: three_in_four & rest_days==2` | 600 / 91.83% / 88.53% | +3.30c | yes | 61 / 4 / 88.52% / 90.31% | -1.79c | NOT CONFIRMED |
| p1_lowband_start05 | `P1: price 0.80-0.85 & start_rate<=0.5` | 135 / 68.15% / 82.26% | -14.11c | yes | 1 / 1 / 100.00% / 84.00% | +16.00c | INCONCLUSIVE |
| b2b | `b2b (provided)` | 636 / 88.36% / 88.58% | -0.21c | no | 56 / 3 / 87.50% / 90.09% | -2.59c | NOT CONFIRMED |
| rest3p | `rest_days >= 3` | 1107 / 87.35% / 88.71% | -1.35c | no | 29 / 3 / 89.66% / 90.07% | -0.41c | NOT CONFIRMED |
| three_in_four | `three_in_four` | 954 / 89.62% / 88.38% | +1.25c | no | 100 / 6 / 87.00% / 90.21% | -3.21c | NOT CONFIRMED |
| l5_lt25 | `base_l5_min < 25` | 771 / 88.07% / 88.72% | -0.65c | no | 26 / 9 / 100.00% / 90.15% | +9.85c | NOT CONFIRMED |
| min_abs_shift_ge5 | `|l5-season| >= 5` | 475 / 84.84% / 88.73% | -3.89c | yes | 19 / 6 / 100.00% / 90.26% | +9.74c | NOT CONFIRMED |
| away_streak_ge2 | `away_streak_ge2` | 996 / 88.05% / 88.41% | -0.36c | no | 36 / 3 / 94.44% / 90.19% | +4.25c | NOT CONFIRMED |
| props | `all props` | 3628 / 88.12% / 88.78% | -0.66c | no | 138 / 10 / 93.48% / 90.62% | +2.86c | NOT CONFIRMED |

## Discovery leaderboard (top 20 of 134 formal new variants; 0 BH, 0 Bonferroni, 33 fold-stable)

| ID | Family | Rule | n | Games | Hit | Price | Edge | p_cons | BH q | Fold-stable |
|---|---|---|---:|---:|---:|---:|---:|---:|---:|---|
| R4D095 | alt_line_r4 | `side=no & three_in_four` | 418 | 46 | 93.30% | 89.05% | +4.25c | 0.0054 | 0.437 | yes |
| R4D032 | role_new_r4 | `start_sometimes & late_et` | 176 | 35 | 78.98% | 88.52% | -9.54c | 0.0065 | 0.437 | yes |
| R4D118 | triple_r4 | `P8590 & three_in_four & l5<25` | 77 | 28 | 96.10% | 87.45% | +8.65c | 0.0157 | 0.560 | yes |
| R4D029 | tz_schedule_r4 | `late_et & props` | 1051 | 54 | 85.44% | 88.56% | -3.12c | 0.0167 | 0.560 | yes |
| R4D036 | role_new_r4 | `start_sometimes & home_streak_ge3` | 97 | 30 | 79.38% | 88.38% | -9.00c | 0.0423 | 0.730 | no |
| R4D110 | triple_r4 | `P8590 & rest_diff>=1 & start_sometimes` | 37 | 24 | 72.97% | 87.22% | -14.24c | 0.0678 | 0.730 | yes |
| R4D096 | alt_line_r4 | `side=yes & start_sometimes` | 255 | 109 | 81.96% | 87.72% | -5.76c | 0.0739 | 0.730 | no |
| R4D092 | alt_line_r4 | `side=no & start_sometimes` | 330 | 98 | 85.45% | 89.43% | -3.98c | 0.0881 | 0.730 | yes |
| R4D013 | tz_schedule_r4 | `early_et & three_in_four` | 295 | 33 | 91.53% | 88.23% | +3.30c | 0.0902 | 0.730 | no |
| R4D117 | triple_r4 | `P8085 & three_in_four & l5<25` | 25 | 14 | 60.00% | 82.00% | -22.00c | 0.0922 | 0.730 | yes |
| R4D009 | tz_schedule_r4 | `tz_cross2 & rest3+` | 175 | 19 | 84.00% | 88.70% | -4.70c | 0.0984 | 0.730 | yes |
| R4D004 | tz_schedule_r4 | `tz_cross2 & rest2` | 246 | 34 | 85.77% | 89.13% | -3.36c | 0.1003 | 0.730 | yes |
| R4D091 | alt_line_r4 | `alt_spread & rest3+` | 27 | 14 | 100.00% | 89.81% | +10.19c | 0.1057 | 0.730 | yes |
| R4D115 | triple_r4 | `P8590 & three_in_four & props` | 310 | 64 | 90.32% | 87.20% | +3.12c | 0.1062 | 0.730 | yes |
| R4D035 | role_new_r4 | `start_sometimes & g8>=5` | 166 | 44 | 81.93% | 88.31% | -6.39c | 0.1124 | 0.730 | no |
| R4D109 | triple_r4 | `P8085 & rest_diff>=1 & start_sometimes` | 14 | 14 | 57.14% | 81.93% | -24.79c | 0.1129 | 0.730 | no |
| R4D053 | role_new_r4 | `|l5-season|>=5 & rest2` | 253 | 88 | 83.79% | 88.51% | -4.71c | 0.1133 | 0.730 | no |
| R4D087 | market_gap_r4 | `lead_h>=6 & density_diff<=-1` | 74 | 25 | 93.24% | 86.53% | +6.72c | 0.1224 | 0.730 | yes |
| R4D112 | triple_r4 | `P8085 & rest_diff>=1 & l5<25` | 20 | 17 | 65.00% | 81.95% | -16.95c | 0.1331 | 0.730 | no |
| R4D060 | role_new_r4 | `min_trend_l10>=3 & three_in_four` | 163 | 33 | 92.64% | 88.72% | +3.92c | 0.1361 | 0.730 | no |

All 134 discovery rows are in `discovery_ledger.csv`; every row is in the combined multiple-testing ledger. Family counts: triple_r4=36, role_new_r4=34, tz_schedule_r4=29, market_gap_r4=24, alt_line_r4=11. Empty masks skipped: `g8>=6 (6+ games in 8 days)`, `alt_spread & start_always`, `alt_spread & l5<25`, `1Q/1H & l5<25`.

## Red-team of refill2 top signals (diagnostics, not in BH family)

**LOGO/LODO (leave-one-game-out / leave-one-date-out):**

| Rule | n | Games | Edge | p_cons | Fold-stable | LOGO worst | LODO worst | Top-date share |
|---|---:|---:|---:|---:|---|---:|---:|---:|
| `R2: P8085 & home & start_sometimes` | 57 | 40 | -22.68c | 0.0017 | yes | -24.16c | -25.72c | 21.05% |
| `R2: P8085 & start_sometimes & rest2` | 58 | 35 | -20.14c | 0.0112 | yes | -21.54c | -23.62c | 17.24% |
| `R2: props & start_sometimes & rest3+` | 160 | 51 | -9.49c | 0.0132 | yes | -10.48c | -10.58c | 31.87% |
| `R2: rest_diff>=1 & start_sometimes` | 117 | 45 | -9.93c | 0.0189 | yes | -11.38c | -11.02c | 17.95% |
| `R2: P8590 & start_sometimes & rest3+` | 50 | 33 | -13.16c | 0.0517 | yes | -14.29c | -15.28c | 36.00% |
| `R2: abs_spread<=4 & start_sometimes` | 229 | 57 | -6.93c | 0.0458 | yes | -7.63c | -8.54c | 16.16% |
| `R2: min_trend_l10>=3 & b2b` | 116 | 23 | +5.02c | 0.1015 | yes | +7.23c | +6.34c | 30.17% |
| `R2: abs_spread<=4 & three_in_four` | 292 | 22 | +4.03c | 0.0384 | yes | +5.30c | +5.55c | 30.14% |

**Threshold sensitivity (key rows):**

| Rule | n | Edge | p_cons | Fold-stable |
|---|---:|---:|---:|---|
| `P8085 & home & start_rate in (0,0.3]` | 42 | -27.67c | 0.0020 | yes |
| `props & rest3+ & start_rate in (0,0.3]` | 128 | -8.49c | 0.0370 | yes |
| `rest_diff>=1 & start_rate in (0,0.3]` | 88 | -7.47c | 0.1105 | yes |
| `P8085 & rest2 & start_rate in (0,0.3]` | 41 | -14.15c | 0.0899 | yes |
| `P8085 & home & start_rate in (0,0.4]` | 51 | -23.57c | 0.0020 | yes |
| `props & rest3+ & start_rate in (0,0.4]` | 148 | -10.50c | 0.0082 | yes |
| `rest_diff>=1 & start_rate in (0,0.4]` | 109 | -9.65c | 0.0294 | yes |
| `P8085 & rest2 & start_rate in (0,0.4]` | 46 | -12.83c | 0.0890 | yes |
| `P8085 & home & start_rate in (0,0.6]` | 59 | -22.98c | 0.0012 | yes |
| `props & rest3+ & start_rate in (0,0.6]` | 183 | -7.58c | 0.0306 | yes |
| `rest_diff>=1 & start_rate in (0,0.6]` | 131 | -8.47c | 0.0267 | yes |
| `P8085 & rest2 & start_rate in (0,0.6]` | 59 | -19.49c | 0.0129 | yes |
| `P8085 & home & start_rate in (0,0.7]` | 64 | -19.86c | 0.0036 | yes |
| `props & rest3+ & start_rate in (0,0.7]` | 203 | -7.25c | 0.0188 | yes |
| `rest_diff>=1 & start_rate in (0,0.7]` | 153 | -6.31c | 0.0681 | yes |
| `P8085 & rest2 & start_rate in (0,0.7]` | 66 | -18.62c | 0.0095 | yes |
| `min_trend_l10>=2 & b2b` | 224 | -0.74c | 0.7521 | no |
| `min_trend_l10>=4 & b2b` | 47 | +6.21c | 0.2310 | yes |
| `min_trend_l10>=5 & b2b` | 16 | +4.56c | 1.0000 | no |
| `abs_spread<=2 & three_in_four` | 121 | +3.83c | 0.2478 | no |
| `abs_spread<=3 & three_in_four` | 202 | +4.70c | 0.0559 | yes |
| `abs_spread<=5 & three_in_four` | 379 | +2.32c | 0.2926 | no |
| `abs_spread<=6 & three_in_four` | 440 | +1.95c | 0.3262 | no |

**Month split (Oct+Nov vs Dec):**

| Rule | n | Hit | Price | Edge | p_cons |
|---|---:|---:|---:|---:|---:|
| `P8085 & home & start_sometimes | Oct+Nov` | 10 | 70.00% | 82.20% | -12.20c | 0.4462 |
| `P8085 & home & start_sometimes | Dec` | 47 | 57.45% | 82.36% | -24.91c | 0.0021 |
| `P8085 & start_sometimes & rest2 | Oct+Nov` | 11 | 72.73% | 81.55% | -8.82c | 0.5287 |
| `P8085 & start_sometimes & rest2 | Dec` | 47 | 59.57% | 82.36% | -22.79c | 0.0132 |
| `props & start_sometimes & rest3+ | Oct+Nov` | 26 | 76.92% | 87.00% | -10.08c | 0.4153 |
| `props & start_sometimes & rest3+ | Dec` | 134 | 79.85% | 89.23% | -9.38c | 0.0184 |
| `rest_diff>=1 & start_sometimes | Oct+Nov` | 21 | 76.19% | 86.90% | -10.71c | 0.4590 |
| `rest_diff>=1 & start_sometimes | Dec` | 96 | 80.21% | 89.97% | -9.76c | 0.0245 |
| `min_trend_l10>=3 & b2b | Oct+Nov` | 8 | 100.00% | 88.88% | +11.12c | 0.6102 |
| `min_trend_l10>=3 & b2b | Dec` | 108 | 93.52% | 88.95% | +4.56c | 0.1651 |
| `abs_spread<=4 & three_in_four | Oct+Nov` | 55 | 94.55% | 87.56% | +6.98c | 0.1504 |
| `abs_spread<=4 & three_in_four | Dec` | 237 | 91.98% | 88.64% | +3.35c | 0.1500 |

**Complements (differential check):**

| Rule | n | Edge | p_cons |
|---|---:|---:|---:|
| `P8085 & home & not start_sometimes` | 324 | +1.99c | 0.4313 |
| `P8085 & home & start_always_or_never` | 324 | +1.99c | 0.4313 |
| `props & rest3+ & not start_sometimes` | 876 | -0.17c | 0.9105 |
| `rest_diff>=1 & not start_sometimes` | 870 | +0.68c | 0.5554 |
| `min_trend_l10>=3 & not b2b` | 711 | -0.97c | 0.4987 |
| `abs_spread<=4 & not three_in_four` | 1385 | -0.63c | 0.5721 |

**Player concentration / leave-one-player-out:**

| Rule | n | Players | Top-5 share | Base edge | LOO worst | Worst player |
|---|---:|---:|---:|---:|---:|---|
| `P8085 & home & start_sometimes leave-one-player-out (top25)` | 57 | 42 | 29.82% | -22.68c | -24.16c | Brice Sensabaugh |
| `props & start_sometimes & rest3+ leave-one-player-out (top25)` | 160 | 115 | 16.25% | -9.49c | -10.18c | Keaton Wagler |
| `min_trend_l10>=3 & b2b leave-one-player-out (top25)` | 116 | 42 | 28.45% | +5.02c | +6.51c | Zion Williamson |

## Supporting independent replication: Kalshi 85–95 NBA quote universe

Baseline: **13,615** quotes, hit **89.18%** vs ask **90.35%** (**-1.17pp** vs ask, **-0.14pp** vs mid); team-known edge vs ask **-0.93pp**. **37 new variants; 0 BH q=0.10; 9 fold-stable.**

| ID | Rule | n | Games | Hit | Ask | Edge (ask) | Edge (mid) | p_cons | BH q | FS |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---|
| K4R016 | `K: late_et & props` | 1,301 | 24 | 87.39% | 90.00% | -2.60pp | -1.54pp | 0.0247 | 0.431 | no |
| K4R031 | `K: quote<30m & rest_diff>=1` | 1,641 | 48 | 88.30% | 90.11% | -1.81pp | -0.65pp | 0.0287 | 0.431 | yes |
| K4R028 | `K: side=no & rest_diff>=1` | 1,193 | 48 | 88.01% | 90.42% | -2.41pp | -1.28pp | 0.0349 | 0.431 | yes |
| K4R011 | `K: home_streak_ge3` | 1,002 | 40 | 87.92% | 90.08% | -2.16pp | -1.07pp | 0.0725 | 0.494 | no |
| K4R006 | `K: tz_cross2 & props` | 907 | 32 | 87.87% | 90.06% | -2.19pp | -1.04pp | 0.0944 | 0.494 | yes |
| K4R007 | `K: g8>=5` | 1,381 | 33 | 87.98% | 90.11% | -2.13pp | -1.02pp | 0.1029 | 0.494 | no |
| K4R009 | `K: g14>=8` | 686 | 23 | 87.32% | 90.08% | -2.77pp | -1.77pp | 0.1079 | 0.494 | no |
| K4R013 | `K: density_diff>=1` | 1,075 | 40 | 88.00% | 90.01% | -2.01pp | -0.95pp | 0.1368 | 0.494 | no |
| K4R003 | `K: tz_east & rest2` | 673 | 21 | 87.22% | 90.18% | -2.96pp | -1.75pp | 0.1582 | 0.494 | yes |
| K4R029 | `K: side=no & rest_s==2` | 2,618 | 70 | 88.96% | 90.22% | -1.26pp | -0.20pp | 0.1624 | 0.494 | no |
| K4R012 | `K: home_streak_ge3 & props` | 837 | 29 | 88.53% | 89.92% | -1.39pp | -0.22pp | 0.1864 | 0.494 | no |
| K4R034 | `K: PTS & rest3+` | 601 | 51 | 87.85% | 89.61% | -1.76pp | -0.82pp | 0.1874 | 0.494 | yes |
| K4R033 | `K: team_b2b_opp_rested & ask>=0.90` | 289 | 17 | 88.93% | 92.53% | -3.60pp | -2.52pp | 0.1902 | 0.494 | no |
| K4R032 | `K: quote<30m & props` | 6,091 | 109 | 89.31% | 89.86% | -0.55pp | +0.61pp | 0.2121 | 0.494 | no |
| K4R019 | `K: rest_disadv2 & ask>=0.90` | 130 | 7 | 86.92% | 92.48% | -5.55pp | -4.55pp | 0.2163 | 0.494 | yes |

All 37 Kalshi rows are in `kalshi_replication_ledger.csv`. This is an independent quote universe (Oct 21–Dec 26, no holdout rows); quotes are not ticket legs and must not be pooled with the real-leg ledger.

**Kalshi red-team (refill2 top cells):**

| Kind | Rule | n | Games | Hit | Ask | Edge (ask) | Edge (mid) | p_cons | LOGO worst | LODO worst |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| logo_lodo | `K2: ask>=0.90 & rest_diff>=1` | 963 | 50 | 89.93% | 92.48% | -2.55pp | -1.37pp | 0.0152 | -2.80pp | -3.10pp |
| logo_lodo | `K2: quote<60m & rest_diff>=1` | 1,657 | 48 | 88.23% | 90.15% | -1.92pp | -0.75pp | 0.0228 | -2.11pp | -2.40pp |
| logo_lodo | `K2: ask<0.90 & rest_s==2` | 1,639 | 81 | 86.58% | 87.04% | -0.46pp | +0.67pp | 0.6631 | -0.68pp | -1.30pp |
| logo_lodo | `K2: props & rest_diff>=1` | 1,445 | 48 | 88.58% | 90.01% | -1.42pp | -0.20pp | 0.1162 | -1.72pp | -1.81pp |
| threshold | `rest_diff>=1 & ask>=0.86` | 1,566 | 57 | 89.34% | 90.57% | -1.23pp | -0.09pp | 0.1194 | -1.43pp | -1.65pp |
| threshold | `rest_diff>=1 & ask>=0.88` | 1,275 | 56 | 89.65% | 91.49% | -1.85pp | -0.69pp | 0.0422 | -2.09pp | -2.16pp |
| threshold | `rest_diff>=1 & ask>=0.92` | 635 | 49 | 91.18% | 93.52% | -2.34pp | -1.16pp | 0.0861 | -2.59pp | -2.88pp |
| threshold | `rest_diff>=1 & ask<0.90` | 728 | 58 | 85.99% | 87.09% | -1.10pp | +0.01pp | 0.4014 | -1.48pp | -1.78pp |
| threshold | `rest_s==2 & ask>=0.90` | 2,082 | 74 | 90.97% | 92.42% | -1.45pp | -0.34pp | 0.1465 | -1.60pp | -1.75pp |
| threshold | `rest_diff>=1 & quote<30m` | 1,641 | 48 | 88.30% | 90.11% | -1.81pp | -0.65pp | 0.0287 | -2.00pp | -2.27pp |
| threshold | `rest_diff>=1 & quote<45m` | 1,641 | 48 | 88.30% | 90.11% | -1.81pp | -0.65pp | 0.0287 | -2.00pp | -2.27pp |
| threshold | `rest_diff>=1 & quote<90m` | 1,677 | 56 | 88.13% | 90.13% | -2.00pp | -0.84pp | 0.0196 | -2.19pp | -2.50pp |
| threshold | `rest_diff>=1 & quote>=60m` | 34 | 22 | 88.24% | 90.68% | -2.44pp | -1.75pp | 0.7293 | -3.65pp | -3.65pp |
| month_split | `ask>=0.90 & rest_diff>=1 | Oct+Nov` | 3 | 2 | 100.00% | 91.00% | +9.00pp | +9.67pp | 1.0000 | — | — |
| month_split | `ask>=0.90 & rest_diff>=1 | Dec` | 960 | 48 | 89.90% | 92.48% | -2.59pp | -1.40pp | 0.0143 | -2.84pp | -3.15pp |
| month_split | `quote<60m & rest_diff>=1 | Oct+Nov` | 0 | 0 | — | — | — | — | nan | — | — |
| month_split | `quote<60m & rest_diff>=1 | Dec` | 1,657 | 48 | 88.23% | 90.15% | -1.92pp | -0.75pp | 0.0228 | -2.11pp | -2.40pp |
| complement | `ask>=0.90 & rest_diff<=0` | 3,075 | 120 | 91.28% | 92.42% | -1.14pp | -0.05pp | 0.1604 | -1.24pp | -1.33pp |
| complement | `ask>=0.90 & rest_diff NaN` | 4,076 | 393 | 91.24% | 92.73% | -1.49pp | -0.51pp | 0.0374 | -1.52pp | -1.83pp |
| complement | `quote<60m & rest_diff<=0` | 5,472 | 117 | 89.29% | 89.97% | -0.68pp | +0.40pp | 0.3513 | -0.78pp | -0.94pp |
| complement | `quote<60m & rest_diff NaN` | 1,196 | 118 | 91.30% | 90.58% | +0.73pp | +1.52pp | 0.6982 | +1.24pp | +1.84pp |

## Supporting descriptive: fs_parlay_legs multi-season (SYNTHETIC ZERO-VIG — no edge/ROI claims)

Baseline (`translated_main_fair`, fair==ask): n=**224,180**, hit **86.94%** vs synthetic fair **87.69%**. **5/19** pass BH within the descriptive family only. **No row is eligible for an edge/ROI claim (CoS-064 guardrail).**

| Rule | n | Hit | Fair | Diff vs comp | p (game-cluster) | Seasons same sign | BH q (desc) |
|---|---:|---:|---:|---:|---:|---|---:|---|
| `f_prior_miss>=0.25 & f_pct_min24<0.5` | 12,275 | 82.70% | 85.46% | -4.48pp | 9.2e-21 | 3/3 | 0.000 |
| `f_prior_miss>=0.25 & f_b2b==1` | 4,836 | 82.75% | 84.84% | -4.28pp | 2.1e-10 | 3/3 | 0.000 |
| `f_n_prior<=15 & f_three_in_four==1` | 3,844 | 84.70% | 87.88% | -2.28pp | 0.00025 | 3/3 | 0.002 |
| `f_prior_over<=0.35 & f_b2b==1` | 9,170 | 85.31% | 87.81% | -1.70pp | 0.0013 | 3/3 | 0.006 |
| `f_three_in_four==1 & f_travel>=500` | 21,082 | 86.16% | 87.70% | -0.87pp | 0.018 | 3/3 | 0.069 |
| `f_pct_min24<0.5 & f_pace<99` | 7,299 | 85.96% | 87.79% | -1.02pp | 0.098 | 3/3 | 0.284 |
| `f_tz>=2` | 11,095 | 87.64% | 87.71% | +0.74pp | 0.1 | 3/3 | 0.284 |
| `f_min_mean<25 & f_pace>=102` | 13,632 | 86.38% | 87.71% | -0.60pp | 0.17 | 3/3 | 0.374 |
| `f_b2b==1 & f_opp_b2b==1` | 9,828 | 86.43% | 87.67% | -0.54pp | 0.18 | 3/3 | 0.374 |
| `f_blowout_rate>=0.4 & f_three_in_four==1` | 740 | 83.92% | 87.59% | -3.03pp | 0.26 | 2/3 | 0.498 |
| `f_opp_b2b==1 & not f_b2b & f_pct_min24<0.5` | 8,020 | 86.37% | 87.76% | -0.59pp | 0.29 | 2/3 | 0.508 |
| `f_rest_days>=4 & f_pct_min24<0.5` | 1,665 | 88.29% | 87.75% | +1.36pp | 0.34 | 2/3 | 0.513 |
| `f_travel>=1500 & f_pct_min24<0.5` | 3,052 | 87.75% | 87.78% | +0.81pp | 0.35 | 2/3 | 0.513 |
| `f_pct_min24<0.5 & f_pace>=102` | 10,634 | 86.58% | 87.77% | -0.38pp | 0.45 | 2/3 | 0.570 |
| `f_b2b==1 & f_pace>=102` | 5,909 | 86.41% | 87.72% | -0.55pp | 0.45 | 2/3 | 0.570 |
| `f_min_sd>=8 & f_b2b==1` | 3,987 | 87.26% | 87.57% | +0.32pp | 0.69 | 2/3 | 0.802 |
| `f_travel>=1500` | 10,739 | 87.12% | 87.70% | +0.19pp | 0.72 | 2/3 | 0.802 |
| `f_tz<=-2` | 2,348 | 86.71% | 87.67% | -0.23pp | 0.82 | 1/3 | 0.867 |
| `f_dvp<=0.85 & f_pct_min24<0.5` | 1,069 | 87.00% | 88.01% | +0.05pp | 0.97 | 2/3 | 0.967 |

Real-vig reference (consensus_main, `eligible_for_edge_claim = True`, band rows only, unchanged from prior pass):

| Source | Rule | n | Games | Hit | Ask | Hit − ask |
|---|---|---:|---:|---:|---:|---:|
| fs_parlay_legs.consensus_main | baseline band 0.80-0.95 | 206 | 190 | 77.67% | 82.71% | -5.04pp |

## Verdict and read

1. **No new candidate is CONFIRMED.** 15 frozen candidates → 0 CONFIRMED / 4 NOT CONFIRMED / 11 INCONCLUSIVE; all 15 fail discovery multiplicity (smallest BH q = 0.437). No discovery variant passed BH q=0.10 or Bonferroni.
2. **Refill2 top signals are discovery-robust risk cautions, not edges, and remain unconfirmed.** LOGO/LODO and threshold sweeps confirm the role/rest-advantage negatives, but (a) they fail BH, (b) the unstable-role cells are December-heavy, (c) holdout n is tiny (0–5) for the triples. The pass2/refill2 `start_sometimes` atom replicated as NOT CONFIRMED on holdout again (`P2 start_strict`: holdout +5.17c, n=23; `R3 triad` holdout n=0–5).
3. **Keep-direction watchlist (NOT for use):** `min_trend_l10>=3 & b2b` again held its sign on holdout (+10.25c, n=12, 3 games) but is threshold-fragile (>=2/>=4/>=5 degrade) and fails discovery BH → NOT CONFIRMED. `lead_h>=6 & density_diff<=-1` gave +7.11c holdout (n=35, 5 games) but fails discovery BH (q=0.730) → NOT CONFIRMED. `side=no & three_in_four` reversed on holdout (−1.79c, n=33) → NOT CONFIRMED; do not use.
4. **New descriptive lead (synthetic only):** `f_prior_miss>=0.25` (leg missed on ≥25% of prior games) is a strong, 3/3-season structural negative in the multi-season synthetic data (−4.3 to −4.5pp vs complement), and `f_n_prior<=15 & f_three_in_four` (−2.3pp) and `f_prior_over<=0.35 & f_b2b` (−1.7pp) also replicate 3/3. This is a synthetic zero-vig descriptive result, not an edge claim, and the feature is not in the real-leg extract. Worth a real-leg feature build in a later pass — not usable today.
5. **Practical read for 80–95% leg selection:** the band baseline is fair (discovery −0.33c, holdout +1.82c). The only repeatable (multi-pass) risk markers are unstable/sometimes-starter roles, rest-advantage cells, and low-usage/thin-history contexts. No filter passed multiple testing; treat all of these as soft cautions, not hard rules.

## Evidence / files

- **This report:** `research/gb200_zero_miss/lane_reports/00_FBQ-GB200-007-R2_refill3.md` (new file; prior reports untouched).
- **Work dir (all scripts + outputs):** `research/freebuff_runs/00_FBQ-GB200-007-R2_refill3_work/`
  - Scripts: `common_r4.py`, `variants_r4.py`, `discovery_r4.py`, `freeze_r4.py`, `holdout_r4.py`, `supporting_r4.py`, `make_report_r4.py`.
  - Discovery: `discovery_ledger.csv` (134), `redteam_ledger.csv` (63), `discovery_summary.json`.
  - Freeze/holdout: `frozen_rules.json` (+ `.sha256`), `holdout_ledger.csv` (40), `eval_frozen_holdout.json`.
  - Supporting: `kalshi_replication_ledger.csv` (37), `kalshi_redteam_ledger.csv` (21), `fs_descriptive_ledger.jsonl` (19), `real_vig_band_ledger.jsonl` (1), `supporting_summary.json`.
  - **Combined multiple-testing ledger:** `multiple_testing_ledger_007r2_refill3.jsonl` (315 rows).
- **Inputs (read-only):** `research/gb200_zero_miss/inputs/real_distinct_legs.parquet`, `fs_parlay_legs.parquet`, `kalshi_legs_85_95.csv.gz`.
- **Compliance:** parquet/csv only (no DB opens); no bets; no trading API calls; no recorder/stall_watchdog/8787/forever2 interaction; no git commit/push; no credential files read; no raw prediction dumps created (nothing to delete); all new files are compact eval JSON/CSV/markdown/scripts; compute was local and lightweight (pandas summaries only, no offload needed).
