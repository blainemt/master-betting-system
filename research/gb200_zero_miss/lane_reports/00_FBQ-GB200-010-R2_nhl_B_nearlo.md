# 00_FBQ-GB200-010-R2 — GB-200 zero-miss refill pass 2: NHL B_nearlocks (97–99%+)

**Lane:** 00_FBQ-GB200-010-R2 (GB200-010 refill pass 2, B_nearlocks, **NHL only**) · **Date:** 2026-12-30 · **Research only — no bets, no orders, no DB writes, no live changes, no git operations.**

New versioned report. Existing `GB200-010.md` and all other lane reports were read only and are unchanged. No `.db` files opened; only derived extracts in `research/gb200_zero_miss/inputs/` were read.

## Summary

- **Scope and splits (NHL only, never pooled):** discovery = `is_holdout == 0`, **1,383 legs / 28 ET slates / 190 games** (2026-10-28..2026-12-27); holdout = `is_holdout == 1`, **62 legs / 2 ET slates / 17 games** (2026-12-28: 37 legs; 2026-12-29: 25 legs), scored once on rules frozen from discovery only. All date splits and per-slate counts use **ET slate date** from UTC `start` converted to America/New_York (not placed_date or raw UTC slicing); this moves 14 rows vs the prior report's placed_date table (12 discovery: 6 Nov 3→Nov 4, 6 Dec 26→Dec 27; 2 holdout: Dec 28→Dec 29).
- **Refill variant count:** **1,696 new discovery variants** (new_2way 1148, new_3way 421, cand_ext 95, new_1way 32). 203 generated masks identical to prior GB200-010 variants were dropped; 590 empty/constant masks were dropped. **No refill variant survives multiple testing:** BH q=0.10 edge>0 passes **0/1,696**, Bonferroni **0/1,696**, BH q=0.10 hit>97% **0/1,696**. Minimum q for edge is **0.948**; minimum conservative p is **0.00214**. Cumulative GB200-010 lane variants = 855 prior + 1,696 refill = **2,551**.
- **No new near-lock filter is CONFIRMED on holdout.** All **45** frozen refill rules (25 near-lock candidates + 10 priority 80–95 rules + 10 new references) are **INCONCLUSIVE** on holdout. Holdout n is 0–5 for every new rule (the 2-day holdout has **zero player props** and almost no model coverage); holdout BH q=0.10 edge passes **0/45**, Bonferroni **0/45**. **CONFIRMED = 0, NOT CONFIRMED = 0, INCONCLUSIVE = 45.**
- **Red-team of the 4 prior GB200-010 candidates (discovery-only, plus independent real-ask/real-vig checks):**
  - **`price>=0.95 & home_away=away`** (29/29 discovery): stable inside discovery (3/3 folds, leave-one-date/game-out 100% hit), but **fails independent Kalshi high-ask replication**: on the 2,203-leg Kalshi 85–95c real-ask universe, away legs at ask>=0.94 are 80 legs, 90.0% hit vs 94.48c (**edge −4.48c**), while home is 101 legs, 92.1% vs 94.40c (−2.32c); at ask==0.95 away is 38 legs, 92.1% (−2.89c) vs home 40 legs, 97.5% (+2.50c). The 29/29 away cell is also 25 pregame + 4 live legs; pregame 95+ is overall 43/47 (91.5% vs 95.70c, −4.21c). Prior holdout was n=4, 4/4. **Status: not confirmed; weakened.**
  - **`price_band[0.95,0.97) & home_away=away`** (24/24): same mass and same caveats as the parent away rule; independent high-ask replication fails. Prior holdout n=3, 3/3. **Not confirmed; weakened.**
  - **`price>=0.95 & live=True`** (23/23): **in-play only**, 9 games across 3 dates, 14/23 (60.9%) on 2026-12-22 in just 2 games (SJSEA, VGKANA). Dec 8 legs (8/8) have explicit in-game states (P2/P3 with 2–3 goal leads or totals near the under line); Dec 22 legs are live rows with `cal_p == price` fallback. Excluding 2026-12-22 leaves 9/9. It is a real-time in-game near-certainty signal, **not a pregame 4:30 AM near-lock**; broader live legs at lower prices miss often (Dec 16: 30/39; Dec 26: 16/20). Prior holdout n=5, 5/5. **Not confirmed as a pregame rule.**
  - **`price>=0.93 & opp_b2b=True`** (44 legs, 43 hits = 97.7%): 21 legs (47.7%) are on 2026-11-28 (20/21 hits there; sole miss TORPIT prop_pts NO 0.93 home); excluding that date is 23/23 (+6.09c), but only 5 dates / 7 games remain and discovery has only F2/F3 (F1 n=0). Independent Kalshi 85–95c: ask>=0.94 opp_b2b true **19/19, +5.47c** vs false 90.1%, −4.30c (directionally supportive, n=19, 12 games/7 dates); at ask==0.95 true 10/10 +5.0c; at ask>=0.93 true 37 legs 94.6% +0.81c vs false −3.00c; overall 85–95 opp_b2b true is −0.88c (n=145). Real-vig historical `fs_parlay` high-ask **contradicts**: ask>=0.95 opp_b2b true n=8, 87.5%, −8.89c vs false n=101, 94.1%, −2.54c. Prior holdout n=1, 1/1. **Not confirmed; mixed evidence.**
- **Price reflectiveness (does the price already reflect 97–99%+?):** in discovery, **pregame** `price>=0.95` is 43/47 (91.5% vs 95.70c, **−4.21c**); `price>=0.97` is 9/10 (90.0% vs 97.0c, **−7.0c**) and pregame 97+ is 7/8 (87.5% vs 97.0c, −9.5c). Only **live** 95+ is 23/23 (100% vs 95.48c, +4.52c). Independent Kalshi 85–95c real asks: ask>=0.94 is 268 legs, 91.04% vs 94.38c (**−3.34c**); ask==0.95 is 102 legs, 93.14% vs 95.0c (−1.86c); overall 85–95 is −0.38c. Historical real-vig `fs_parlay` (book_contract): ask>=0.95 is 109 legs, 93.58% vs 96.58c (**−3.01c**); ask>=0.97 is 47 legs, 91.49% vs 97.70c (−6.21c). **High price does not identify a 97–99%+ pregame lock; at 95c+ it overstates pregame hit.**
- **80–95% priority focus (discovery-only new signals; holdout still too small to confirm):** `lead_h(2,4] & home_away=away` n=130, hit 92.3%, price 83.93c, **+8.38c**, 3/3 folds, p_cons=0.0038, holdout n=1 (100%); `price_band[0.80,0.95) & opp_b2b=True & has_model=True` n=201, 94.0%, 88.14c, **+5.89c**, 2/2 folds, p=0.0039, holdout n=1; `price_band[0.80,0.95) & home_away=away & model_p>=0.90` n=120, 96.7%, 89.68c, **+6.98c**, 3/3 folds, p=0.0042, holdout n=0; `l10_mean>=1.0 & side=no` n=108, 90.7%, 81.56c, **+9.19c**, 2/2 folds, p=0.0063, holdout n=0; `l10_mean>=1.0 & price_band[0.85,0.90)` n=33, **33/33**, 87.30c, **+12.70c**, 2/2 folds, p=0.0113, holdout n=0. None passes BH/Bonferroni; these are forward-test hypotheses only.
- **New near-lock discovery highlights (all INCONCLUSIVE):** `rest_days==3 & price>=0.90` n=72, 97.2%, 92.40c (+4.82c), 2/2 folds, holdout n=2; `price_band[0.90,0.95) & home_away=away & model_p>=0.90` n=64, 98.4%, 91.39c (+7.05c), 3/3 folds, holdout n=0; `price>=0.95 & home_away=away & live=False` n=25, **25/25**, 95.68c (+4.32c), 3/3 folds, holdout n=4 4/4; `model_p<price & price>=0.90` n=34, 34/34, 92.47c (+7.53c), 2/2 folds, holdout n=3 3/3; `price>=0.93 & opp_b2b=True & lead_h>=1` n=35, 35/35, 93.86c (+6.14c), 2/2 folds, holdout n=0. All are small-n, below 97% or without holdout coverage; none is a confirmed lock.
- **Per-slate near-lock supply (ET slate dates):** discovery mean **0.36 legs/slate at price>=0.97** (3 of 28 slates have any; max 4), **2.50/slate at price>=0.95** (9 of 28 have any; max 19), **0 at price>=0.98**, **0 at cal_p>=0.97**, 0.11/slate at model_p>=0.98; new pregame-away-95 rule averages **0.89/slate** (25 total across 7 of 28 slates; table below). Holdout (2 slates) has 6.0 legs/slate >=0.95, 1.5 >=0.97, 1.0 >=0.98 (2 legs on Dec 28 only), 2.5 live>=0.95, 2.0 pregame-away>=0.95.
- **Bottom line for the 4:30 AM ladder:** no confirmed NHL near-lock or 80–95% edge from this refill. Pregame 95c+ legs are overpriced on discovery and in two independent high-ask universes; the only 100% high-price cells are tiny, concentrated, or in-play. Use the new 80–95% signals only as forward-test watch items, not as locks.

## Data and method

- **Sport filter:** `sport == "nhl"` only; no sport pooling. Sources: `inputs/real_distinct_legs.parquet` (1,445 NHL rows), `inputs/real_legs_preholdout.jsonl` (NHL rows joined by `ticker|side` for pregame rolling/role features), `inputs/kalshi_legs_85_95.csv.gz` (NHL 2,203 rows), `inputs/fs_parlay_legs.parquet` (NHL real-vig `book_contract` rows), and prior lane outputs/ledgers under `research/gb200_zero_miss/` and `research/freebuff_runs/` read only.
- **Holdout discipline:** selection, variant grid, fold choice, candidate threshold and frozen manifest were all fixed on discovery (`is_holdout == 0`) before holdout scoring. Holdout outcomes were read once, only in `refill2_freeze_eval.py`, to score the 45 frozen rules; prior GB200-010 holdout results are reported as informational prior-pass results, not re-selected here.
- **ET slate dates:** `slate_date_et` = UTC `start` converted to America/New_York then date; 12 discovery and 2 holdout rows (14 total) differ from `placed_date` (all verified against ticker date for 1,443/1,445 rows; the 2 exceptions are late Dec 28 ET games dated Dec 28 PT). Folds are chronological, balanced by leg count on ET date: F1 14 slates / 380 legs, F2 6 slates / 518 legs, F3 8 slates / 485 legs.
- **Joined pregame role features (`real_legs_preholdout.jsonl`):** 825 of 1,445 distinct legs matched; 669 have non-null `l10_*` features (`l10_side_rate`, `l10_reach`, `l10_mean`, `l5_min`, `season_min`, `pos`, `stat`) covering **F2 323 / F3 346 / F1 0** and **0 holdout rows** (file ends 2026-12-27). No postgame fields (`actual`, `minutes`, `team_margin`, `game_margin_abs`, `result`) were used as filters. Any rule using these features is conditional on availability and cannot be confirmed on this 2-day holdout.
- **New variant grid:** new atoms = joined l10/role/position/stat features; model presence/gap/fallback flags (`cal_p == price` fallback flagged); finer price cells (95c/96c/97c ticks, [0.95,0.96), [0.96,0.97), [0.93,0.95)); finer lead/rest bins; `n_tickets=1`; `live=False`; `player_multi_leg` (same player, >=2 distinct legs in same game; structural/context caveat). Families: new_1way (32), new_2way new×old + new×new (1,148), cand_ext prior 4 candidate bases extended by one atom (95), targeted new_3way base × two curated extras (421). Every mask was hashed; 203 masks identical to prior GB200-010 variants were dropped; 590 empty/full masks dropped. No exact prior GB200-010 rule was re-run; 009-R1 band-only grid and T1–T7 sweep cells were reviewed to avoid repeating them.
- **Statistics:** mean `(hit − price)` with one-sided t tests clustered by game (`game_key`) and date (`slate_date_et`), plus exact binomial vs mean price; conservative p = max(game, date, binomial). Wilson 95% lower bounds; fold stability = folds with n>=5. BH q=0.10 and Bonferroni (alpha = 0.10/m) applied across all 1,696 new variants on edge p and on hit>97% binomial p; holdout BH q=0.10 across 45 frozen rules.
- **Frozen candidates:** pre-set discovery-only relaxed selection from GB200-010 (`n>=20 & hit>=0.97 & wilson_lo>=0.85 & folds_tested>=2 & min_fold_hit>=0.93 & folds_same_sign>=2`); strict NBA-style Wilson>=0.93 gave 0. Priority 80–95 rules (top 10) were pre-set as `n>=40 & edge>0 & folds_tested>=2 & folds_same_sign==folds_tested & p_edge_cons<=0.05 & mean price in [0.80,0.95)`, excluding near-lock candidates. Near-lock verdict rule = prior GB200-010 rule; priority verdict rule = holdout n>=10 & edge>=+0.01 & hit>=price to confirm, edge<=0 with n>=10 to reject, n<10 INCONCLUSIVE. No rule reached holdout n>=10, so all 45 are INCONCLUSIVE.
- **Guardrails:** all prices are real Kalshi asks (real-leg extracts), Kalshi 85–95c rows are real asks, `fs_parlay` rows are real-vig `book_contract` (`fair != ask` 100%); no synthetic-ask (`translated_main_fair` zero-vig) rows, no ROI/EDGE=True claim, no maker-priced claim (maker fill simulator not applicable). No DB opened, no live process/model/recorder touched, no bets/orders, no commits.

## Red-team of prior GB200-010 candidates (discovery-only + independent checks)

| Sport | Prior rule | Discovery n / hit / price | Fold + concentration | Leave-one-out | Independent check | Prior holdout (from GB200-010) | Red-team verdict |
|---|---|---|---|---|---|---|---|
| NHL | `price>=0.95 & home_away=away` | 29 / 100.0% / 0.9569 (+4.31c) | 3/3 folds edge+, min fold hit 1.0000; top date 0.2414 (2026-12-08: 7), top game 0.2069 | date edge 0.042..0.0445, hit 1.0..1.0; game edge 0.0426..0.0439 | Kalshi ask>=0.94: away n=80 −4.48c vs home n=101 −2.32c; ask==0.95 away 38 −2.89c vs home 40 +2.50c; pregame 95+ −4.21c | n=4, hit=100.0%, price=0.9575, INCONCLUSIVE | **NOT CONFIRMED** |
| NHL | `price_band[0.95,0.97) & home_away=away` | 24 / 100.0% / 0.9542 (+4.58c) | 3/3 folds edge+, min fold hit 1.0000; top date 0.1667 (2026-10-29: 4), top game 0.1667 | date edge 0.045..0.0465, hit 1.0..1.0; game edge 0.0455..0.0461 | same as parent away rule; independent high-ask replication fails | n=3, hit=100.0%, price=0.9533, INCONCLUSIVE | **NOT CONFIRMED** |
| NHL | `price>=0.95 & live=True` | 23 / 100.0% / 0.9548 (+4.52c) | 2/2 folds edge+, min fold hit 1.0000; top date 0.6087 (2026-12-22: 14), top game 0.3043 | date edge 0.0411..0.0467, hit 1.0..1.0; game edge 0.0438..0.0462 | in-play only; 14/23 on Dec 22 in 2 games; pregame 95+ is 91.5% vs 95.7c | n=5, hit=100.0%, price=0.9720, INCONCLUSIVE | **NOT CONFIRMED** |
| NHL | `price>=0.93 & opp_b2b=True` | 44 / 97.7% / 0.9402 (+3.70c) | 2/2 folds edge+, min fold hit 0.9545; top date 0.4773 (2026-11-28: 21), top game 0.1591 | date edge 0.0259..0.0609, hit 0.9688..1.0; game edge 0.0316..0.0603 | Kalshi ask>=0.94 opp_b2b true 19/19 +5.47c vs false −4.30c; fs ask>=0.95 true n=8 −8.89c vs false −2.54c (contradicts) | n=1, hit=100.0%, price=0.9600, INCONCLUSIVE | **INCONCLUSIVE** |

Key red-team details:
- **Away at high price:** discovery split at 95+ is away 29/29 (100%), home 31/35 (88.6%, −7.06c), NA 6/6; pregame only is away 25/25 vs home 18/22 (81.8%). The away cell is not supported at high ask in the independent Kalshi universe; it is a small discovery pocket (29 legs, 8 dates) that includes 4 live legs. The new pregame refinement `price>=0.95 & home_away=away & live=False` is 25/25 discovery (+4.32c, 3/3 folds) and 4/4 holdout (n=4) — still INCONCLUSIVE.
- **Live 95+:** the 23 rows are: Oct 29 1 moneyline; Dec 8 8 game lines/totals with explicit in-game states (e.g., `PHI @ WPG 4-2 P3 9:44`, `ANA @ OTT 5-1 P3 12:18`, `EDM 4-MIN 1 P2 0:00 lead 3 20 min left`); Dec 22 14 in-play legs across SJSEA and VGKANA (prop_goal NO, total YES, prop_ast NO, spread NO, prop_pts YES), all with `cal_p == price` fallback. Broader live legs at lower prices miss often; this is an in-play state effect, not a pregame lock.
- **opp_b2b (opponent played previous day):** discovery 44 legs / 6 dates / 17 games; 21 legs on 2026-11-28 and 12 on 2026-12-11; F1 n=0; excluding 2026-11-28 gives 23/23 (+6.09c). Independent Kalshi high-ask direction is positive (19/19 at ask>=0.94, 12 games/7 dates, p_cons=0.343) but small; historical `fs_parlay` high-ask is negative. Derived home/away and opp_b2b encodings were validated on distinct discovery rows: home/away agreement 1.0000 on 1,256 rows; opp_b2b agreement 0.9374 on 1,247 rows.

### Price-reflectiveness check (discovery + independent universes)

| Universe / rule | n | hit | mean price | edge (c) | games / dates |
|---|---:|---:|---:|---:|---|
| Discovery `band[0.80,0.95)` | 1013 | 88.9% | 0.8769 | +1.26 | 168 / 24 |
| Discovery `band[0.80,0.85)` | 233 | 82.4% | 0.8212 | +0.29 | 112 / 22 |
| Discovery `band[0.85,0.90)` | 417 | 88.7% | 0.8717 | +1.56 | 118 / 23 |
| Discovery `band[0.90,0.95)` | 363 | 93.4% | 0.9186 | +1.52 | 81 / 19 |
| Discovery `price>=0.95 (all)` | 70 | 94.3% | 0.9563 | -1.34 | 23 / 9 |
| Discovery `price>=0.95 pregame (live!=True)` | 47 | 91.5% | 0.9570 | -4.21 | 15 / 8 |
| Discovery `price>=0.95 live=True` | 23 | 100.0% | 0.9548 | +4.52 | 9 / 3 |
| Discovery `price>=0.97 (all)` | 10 | 90.0% | 0.9700 | -7.00 | 6 / 3 |
| Discovery `price>=0.97 pregame (live!=True)` | 8 | 87.5% | 0.9700 | -9.50 | 5 / 3 |
| Kalshi 85–95c real asks `ask==0.95` | 102 | 93.1% | 0.9500 | -1.86 | 70 / 28 |
| Kalshi 85–95c real asks `ask>=0.94` | 268 | 91.0% | 0.9438 | -3.34 | 157 / 44 |
| Kalshi 85–95c real asks `ask>=0.93` | 484 | 91.3% | 0.9376 | -2.44 | 243 / 50 |
| Kalshi 85–95c real asks `all 85-95` | 2203 | 89.2% | 0.8962 | -0.38 | 373 / 51 |
| fs_parlay real-vig `ask>=0.97` (book_contract) | 47 | 91.5% | 0.9770 | -6.21 | 34 / 34 |
| fs_parlay real-vig `ask>=0.95` (book_contract) | 109 | 93.6% | 0.9658 | -3.01 | 56 / 55 |
| fs_parlay real-vig `ask>=0.93` (book_contract) | 189 | 91.0% | 0.9547 | -4.47 | 76 / 74 |

Independent Kalshi split checks (real asks, no holdout):

| Ask level | Cell | n | hit | mean ask | edge (c) | games / dates | p_cons |
|---|---|---:|---:|---:|---:|---|---:|
| ask==0.95 | ha_away | 38 | 92.1% | 0.9500 | -2.89 | 30 / 16 | 0.880 |
| ask==0.95 | ha_home | 40 | 97.5% | 0.9500 | +2.50 | 33 / 13 | 0.399 |
| ask==0.95 | opp_b2b_True | 10 | 100.0% | 0.9500 | +5.00 | 8 / 6 | 0.599 |
| ask==0.95 | opp_b2b_False | 68 | 94.1% | 0.9500 | -0.88 | 44 / 16 | 0.747 |
| ask>=0.94 | ha_away | 80 | 90.0% | 0.9447 | -4.47 | 52 / 19 | 0.968 |
| ask>=0.94 | ha_home | 101 | 92.1% | 0.9440 | -2.32 | 67 / 17 | 0.886 |
| ask>=0.94 | opp_b2b_True | 19 | 100.0% | 0.9453 | +5.47 | 12 / 7 | 0.343 |
| ask>=0.94 | opp_b2b_False | 162 | 90.1% | 0.9442 | -4.30 | 79 / 23 | 0.991 |
| ask>=0.93 | ha_away | 145 | 92.4% | 0.9381 | -1.40 | 85 / 27 | 0.812 |
| ask>=0.93 | ha_home | 155 | 90.3% | 0.9391 | -3.59 | 83 / 18 | 0.972 |
| ask>=0.93 | opp_b2b_True | 37 | 94.6% | 0.9378 | +0.81 | 15 / 7 | 0.594 |
| ask>=0.93 | opp_b2b_False | 263 | 90.9% | 0.9387 | -3.00 | 106 / 31 | 0.980 |
| ask>=0.92 | ha_away | 198 | 92.4% | 0.9333 | -0.90 | 104 / 33 | 0.750 |
| ask>=0.92 | ha_home | 224 | 90.6% | 0.9332 | -2.70 | 97 / 23 | 0.954 |
| ask>=0.92 | opp_b2b_True | 55 | 94.5% | 0.9320 | +1.35 | 19 / 10 | 0.480 |
| ask>=0.92 | opp_b2b_False | 367 | 91.0% | 0.9334 | -2.34 | 123 / 39 | 0.967 |
| ask>=0.90 | ha_away | 335 | 92.5% | 0.9218 | +0.36 | 138 / 41 | 0.455 |
| ask>=0.90 | ha_home | 355 | 89.9% | 0.9229 | -2.43 | 114 / 27 | 0.961 |
| ask>=0.90 | opp_b2b_True | 78 | 89.7% | 0.9244 | -2.69 | 20 / 11 | 0.866 |
| ask>=0.90 | opp_b2b_False | 612 | 91.3% | 0.9221 | -0.87 | 154 / 45 | 0.812 |
| all 85-95 | ha_away | 690 | 90.0% | 0.8944 | +0.56 | 222 / 49 | 0.377 |
| all 85-95 | ha_home | 689 | 88.8% | 0.8965 | -0.83 | 172 / 42 | 0.783 |
| all 85-95 | opp_b2b_True | 145 | 89.0% | 0.8984 | -0.88 | 33 / 15 | 0.696 |
| all 85-95 | opp_b2b_False | 1234 | 89.5% | 0.8951 | -0.05 | 278 / 49 | 0.544 |

`fs_parlay` real-vig high-ask opp_b2b check (book_contract; no holdout; descriptive only, no ROI/EDGE claim):

| Rule | n | hit | mean ask | edge (c) | seasons |
|---|---:|---:|---:|---:|---|
| `ask>=0.97 & opp_b2b=1` | 3 | 100.0% | 0.9741 | +2.59 | — |
| `ask>=0.97 & opp_b2b=0` | 44 | 90.9% | 0.9772 | -6.81 | — |
| `ask>=0.95 & opp_b2b=1` | 8 | 87.5% | 0.9639 | -8.89 | — |
| `ask>=0.95 & opp_b2b=0` | 101 | 94.1% | 0.9660 | -2.54 | — |
| `ask>=0.93 & opp_b2b=1` | 15 | 86.7% | 0.9526 | -8.59 | — |
| `ask>=0.93 & opp_b2b=0` | 174 | 91.4% | 0.9549 | -4.11 | — |

## Frozen refill 2 candidate filters (scored once on holdout)

### Near-lock candidates (25; discovery n>=20, hit>=97%, Wilson lo>=0.85, >=2 folds, min fold hit>=93%)

| Sport | Rule | Discovery n | Discovery hit | Discovery price | Fold stability | Holdout n | Holdout hit | Holdout price | Verdict |
|---|---|---:|---:|---:|---|---:|---:|---:|---|
| NHL | `rest_days==3 & price>=0.90` | 72 | 97.2% | 0.9240 | 2/2 folds edge+, min fold hit 0.9667 | 2 | 100.0% | 0.9050 | **INCONCLUSIVE** |
| NHL | `price_band[0.90,0.95) & home_away=away & model_p>=0.90` | 64 | 98.4% | 0.9139 | 3/3 folds edge+, min fold hit 0.9706 | 0 | — | — | **INCONCLUSIVE** |
| NHL | `price>=0.93 & opp_b2b=True & has_model=True` | 43 | 97.7% | 0.9398 | 2/2 folds edge+, min fold hit 0.9524 | 0 | — | — | **INCONCLUSIVE** |
| NHL | `price>=0.93 & opp_b2b=True & mtype=props` | 42 | 97.6% | 0.9395 | 2/2 folds edge+, min fold hit 0.9524 | 0 | — | — | **INCONCLUSIVE** |
| NHL | `price_band[0.90,0.95) & opp_b2b=True & rest_days>=2` | 40 | 97.5% | 0.9217 | 2/2 folds edge+, min fold hit 0.9706 | 2 | 100.0% | 0.9050 | **INCONCLUSIVE** |
| NHL | `player_multi_leg & price>=0.93` | 39 | 97.4% | 0.9397 | 2/2 folds edge+, min fold hit 0.9655 | 0 | — | — | **INCONCLUSIVE** |
| NHL | `has_model=True & price>=0.95` | 39 | 97.4% | 0.9531 | 3/3 folds edge+, min fold hit 0.9600 | 1 | 100.0% | 0.9600 | **INCONCLUSIVE** |
| NHL | `price>=0.93 & opp_b2b=True & live=False` | 38 | 97.4% | 0.9382 | 2/2 folds edge+, min fold hit 0.9524 | 0 | — | — | **INCONCLUSIVE** |
| NHL | `has_model=True & price_band[0.95,0.97)` | 38 | 97.4% | 0.9526 | 3/3 folds edge+, min fold hit 0.9600 | 1 | 100.0% | 0.9600 | **INCONCLUSIVE** |
| NHL | `price>=0.95 & side=no & has_model=True` | 36 | 97.2% | 0.9531 | 3/3 folds edge+, min fold hit 0.9545 | 1 | 100.0% | 0.9600 | **INCONCLUSIVE** |
| NHL | `price>=0.93 & opp_b2b=True & lead_h>=1` | 35 | 100.0% | 0.9386 | 2/2 folds edge+, min fold hit 1.0000 | 0 | — | — | **INCONCLUSIVE** |
| NHL | `price_band[0.90,0.95) & l10_side_rate>=0.7 & model_p>=0.90` | 35 | 97.1% | 0.9111 | 2/2 folds edge+, min fold hit 0.9412 | 0 | — | — | **INCONCLUSIVE** |
| NHL | `price>=0.95 & mtype=props & has_model=True` | 35 | 97.1% | 0.9534 | 3/3 folds edge+, min fold hit 0.9524 | 0 | — | — | **INCONCLUSIVE** |
| NHL | `model_p<price & price>=0.90` | 34 | 100.0% | 0.9247 | 2/2 folds edge+, min fold hit 1.0000 | 3 | 100.0% | 0.9200 | **INCONCLUSIVE** |
| NHL | `l10_mean>=1.0 & price_band[0.85,0.90)` | 33 | 100.0% | 0.8730 | 2/2 folds edge+, min fold hit 1.0000 | 0 | — | — | **INCONCLUSIVE** |
| NHL | `rest_days>=4 & price>=0.90` | 31 | 100.0% | 0.9139 | 2/2 folds edge+, min fold hit 1.0000 | 1 | 100.0% | 0.9100 | **INCONCLUSIVE** |
| NHL | `model_p<price & price_band[0.90,0.95)` | 28 | 100.0% | 0.9179 | 2/2 folds edge+, min fold hit 1.0000 | 2 | 100.0% | 0.9000 | **INCONCLUSIVE** |
| NHL | `price>=0.95 & home_away=away & abs_spread>=1.5` | 28 | 100.0% | 0.9568 | 3/3 folds edge+, min fold hit 1.0000 | 4 | 100.0% | 0.9575 | **INCONCLUSIVE** |
| NHL | `price>=0.93 & opp_b2b=True & n_tickets>=2` | 27 | 100.0% | 0.9415 | 2/2 folds edge+, min fold hit 1.0000 | 1 | 100.0% | 0.9600 | **INCONCLUSIVE** |
| NHL | `price>=0.95 & home_away=away & mtype=props` | 27 | 100.0% | 0.9567 | 3/3 folds edge+, min fold hit 1.0000 | 0 | — | — | **INCONCLUSIVE** |
| NHL | `price>=0.93 & opp_b2b=True & lead_h>4` | 25 | 100.0% | 0.9368 | 2/2 folds edge+, min fold hit 1.0000 | 0 | — | — | **INCONCLUSIVE** |
| NHL | `price>=0.95 & home_away=away & live=False` | 25 | 100.0% | 0.9568 | 3/3 folds edge+, min fold hit 1.0000 | 4 | 100.0% | 0.9575 | **INCONCLUSIVE** |
| NHL | `price>=0.93 & opp_b2b=True & home_away=home & lead_h>=1` | 22 | 100.0% | 0.9373 | 2/2 folds edge+, min fold hit 1.0000 | 0 | — | — | **INCONCLUSIVE** |
| NHL | `price>=0.95 & live=True & abs_spread>=1.5` | 22 | 100.0% | 0.9541 | 2/2 folds edge+, min fold hit 1.0000 | 5 | 100.0% | 0.9720 | **INCONCLUSIVE** |
| NHL | `price>=0.95 & home_away=away & b2b=False` | 22 | 100.0% | 0.9573 | 3/3 folds edge+, min fold hit 1.0000 | 4 | 100.0% | 0.9575 | **INCONCLUSIVE** |

Every holdout n is 0–4 (or 5 for `live=True & abs_spread>=1.5`, 5/5). All 25 are INCONCLUSIVE; strict Wilson>=0.93 candidates = 0. None passes BH or Bonferroni in discovery.

### Priority 80–95 rules (10; discovery n>=40, edge>0, all tested folds positive, p_cons<=0.05)

| Sport | Rule | Discovery n | Discovery hit | Discovery price | Discovery edge (c) | Fold stability | Holdout n / hit / price | Verdict |
|---|---|---:|---:|---:|---:|---|---|---|
| NHL | `lead_h(2,4] & home_away=away` | 130 | 92.3% | 0.8393 | +8.38 | 3/3 folds edge+, min fold hit 0.9038 | 1 / 100.0% / 0.9300 | **INCONCLUSIVE** |
| NHL | `price_band[0.80,0.95) & opp_b2b=True & has_model=True` | 201 | 94.0% | 0.8814 | +5.89 | 2/2 folds edge+, min fold hit 0.9384 | 1 / 100.0% / 0.8700 | **INCONCLUSIVE** |
| NHL | `price_band[0.80,0.95) & home_away=away & model_p>=0.90` | 120 | 96.7% | 0.8968 | +6.98 | 3/3 folds edge+, min fold hit 0.9467 | 0 / — / — | **INCONCLUSIVE** |
| NHL | `pos=C & home_away=away` | 130 | 92.3% | 0.8415 | +8.16 | 2/2 folds edge+, min fold hit 0.8947 | 0 / — / — | **INCONCLUSIVE** |
| NHL | `l10_mean>=1.0 & side=no` | 108 | 90.7% | 0.8156 | +9.19 | 2/2 folds edge+, min fold hit 0.8889 | 0 / — / — | **INCONCLUSIVE** |
| NHL | `price_band[0.80,0.95) & opp_b2b=True & mtype=props` | 196 | 93.9% | 0.8828 | +5.60 | 2/2 folds edge+, min fold hit 0.9371 | 0 / — / — | **INCONCLUSIVE** |
| NHL | `price_band[0.80,0.95) & home_away=away & mtype=prop_pts` | 312 | 92.0% | 0.8740 | +4.58 | 3/3 folds edge+, min fold hit 0.9000 | 0 / — / — | **INCONCLUSIVE** |
| NHL | `price_band[0.80,0.95) & opp_b2b=True & side=no` | 203 | 93.6% | 0.8814 | +5.46 | 2/2 folds edge+, min fold hit 0.9273 | 4 / 100.0% / 0.9000 | **INCONCLUSIVE** |
| NHL | `price_band[0.80,0.95) & opp_b2b=True & lead_h>=1` | 191 | 93.7% | 0.8808 | +5.63 | 2/2 folds edge+, min fold hit 0.9111 | 4 / 100.0% / 0.9000 | **INCONCLUSIVE** |
| NHL | `lead_h(2,4] & rest_days==2` | 141 | 91.5% | 0.8416 | +7.33 | 3/3 folds edge+, min fold hit 0.8776 | 1 / 100.0% / 0.9300 | **INCONCLUSIVE** |

Holdout n is 0–4 for every priority rule; none can confirm or reject. Notice that these are discovery-only hypotheses with cluster p as low as 0.0038 but BH q~0.95; they are not proven edges.

### New reference rules (10; top new non-candidate masks by conservative p, n>=10)

| Sport | Rule | Discovery n | Discovery hit | Discovery price | Discovery edge (c) | Holdout n / hit / price | Verdict |
|---|---|---:|---:|---:|---:|---|---|
| NHL | `n_tickets=1 & opp_b2b=True` | 169 | 91.7% | 0.8388 | +7.84 | 4 / 100.0% / 0.8625 | **INCONCLUSIVE** |
| NHL | `price_band[0.80,0.95) & live=False & model_p>=0.90` | 262 | 93.9% | 0.8948 | +4.42 | 0 / — / — | **INCONCLUSIVE** |
| NHL | `price_band[0.80,0.95) & mtype=props & n_tickets=1` | 447 | 91.5% | 0.8790 | +3.60 | 0 / — / — | **INCONCLUSIVE** |
| NHL | `price_band[0.80,0.95) & mtype=prop_pts & model_p>=0.90` | 261 | 93.9% | 0.8947 | +4.40 | 0 / — / — | **INCONCLUSIVE** |
| NHL | `price_band[0.80,0.95) & opp_b2b=True & n_tickets=1` | 126 | 94.4% | 0.8774 | +6.71 | 3 / 100.0% / 0.9000 | **INCONCLUSIVE** |
| NHL | `price_band[0.80,0.95) & live=False & opp_b2b=True` | 198 | 93.4% | 0.8818 | +5.25 | 4 / 100.0% / 0.9000 | **INCONCLUSIVE** |
| NHL | `price_band[0.80,0.95) & home_away=away & mtype=props` | 418 | 91.9% | 0.8807 | +3.79 | 0 / — / — | **INCONCLUSIVE** |
| NHL | `l10_mean>=1.0 & home_away=away` | 67 | 91.0% | 0.7940 | +11.64 | 0 / — / — | **INCONCLUSIVE** |
| NHL | `has_model=True & opp_b2b=True` | 276 | 89.9% | 0.8500 | +4.86 | 1 / 100.0% / 0.8700 | **INCONCLUSIVE** |
| NHL | `model_p-price>=0.05 & home_away=away` | 66 | 90.9% | 0.7973 | +11.18 | 0 / — / — | **INCONCLUSIVE** |

Prior GB200-010 candidates were already scored once in that report (INCONCLUSIVE all 4); they were red-teamed above and not re-scored here.

## Per-slate near-lock counts (ET slate date)

| Slate date (ET) | Split | Games | Legs | >=0.95 | >=0.97 | >=0.98 | cal_p>=0.97 | model_p>=0.98 | live&>=0.95 | pregame_away&>=0.95 | >=0.93&opp_b2b | lead24_away |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 2026-10-28 | discovery | 3 | 8 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| 2026-10-29 | discovery | 10 | 42 | 12 | 4 | 0 | 0 | 0 | 1 | 5 | 0 | 0 |
| 2026-11-03 | discovery | 11 | 14 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| 2026-11-04 | discovery | 4 | 9 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| 2026-11-05 | discovery | 6 | 6 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 1 |
| 2026-11-10 | discovery | 4 | 6 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 5 |
| 2026-11-11 | discovery | 6 | 14 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 1 |
| 2026-11-13 | discovery | 2 | 28 | 4 | 1 | 0 | 0 | 0 | 0 | 3 | 0 | 16 |
| 2026-11-14 | discovery | 8 | 15 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| 2026-11-15 | discovery | 5 | 20 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| 2026-11-21 | discovery | 13 | 86 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 9 |
| 2026-11-22 | discovery | 4 | 6 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| 2026-11-25 | discovery | 14 | 36 | 1 | 0 | 0 | 0 | 0 | 0 | 1 | 0 | 2 |
| 2026-11-27 | discovery | 11 | 90 | 2 | 0 | 0 | 0 | 2 | 0 | 0 | 0 | 4 |
| 2026-11-28 | discovery | 13 | 176 | 7 | 0 | 0 | 0 | 1 | 0 | 4 | 21 | 8 |
| 2026-12-01 | discovery | 3 | 13 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| 2026-12-02 | discovery | 3 | 26 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 3 |
| 2026-12-03 | discovery | 12 | 144 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 26 |
| 2026-12-04 | discovery | 4 | 47 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| 2026-12-08 | discovery | 10 | 112 | 19 | 5 | 0 | 0 | 0 | 8 | 6 | 1 | 15 |
| 2026-12-11 | discovery | 4 | 99 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 12 | 0 |
| 2026-12-16 | discovery | 4 | 68 | 2 | 0 | 0 | 0 | 0 | 0 | 2 | 2 | 3 |
| 2026-12-17 | discovery | 8 | 75 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 9 |
| 2026-12-18 | discovery | 4 | 8 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 1 |
| 2026-12-21 | discovery | 5 | 144 | 9 | 0 | 0 | 0 | 0 | 0 | 4 | 3 | 23 |
| 2026-12-22 | discovery | 2 | 30 | 14 | 0 | 0 | 0 | 0 | 14 | 0 | 5 | 0 |
| 2026-12-26 | discovery | 10 | 52 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 3 |
| 2026-12-27 | discovery | 7 | 9 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 1 |
| 2026-12-28 | holdout | 7 | 37 | 8 | 3 | 2 | 0 | 0 | 5 | 2 | 1 | 0 |
| 2026-12-29 | holdout | 11 | 25 | 4 | 0 | 0 | 0 | 0 | 0 | 2 | 0 | 1 |

`pregame_away&>=0.95` = `price>=0.95 & home_away=away & live=False`; `lead24_away` = `lead_h(2,4] & home_away=away` (top 80–95 priority rule). Dates use ET slate date; prior report used placed_date, shifting 12 discovery and 2 holdout rows (14 total, noted above).

Discovery (28 slates): mean legs/slate 49.39; `price>=0.95` mean 2.50 (9/28 slates any, total 70), `price>=0.97` mean 0.36 (3/28 any, total 10), `price>=0.98` total 0, `cal_p>=0.97` total 0, `model_p>=0.98` total 3 (2 slates), `live&>=0.95` total 23 (3 slates), `pregame_away&>=0.95` total 25 (7 slates; mean 0.89), `price>=0.93&opp_b2b` total 44 (6 slates, 21 on 2026-11-28). Holdout (2 slates, 62 legs): `price>=0.95` 12 (mean 6.0), `price>=0.97` 3 (Dec 28 only), `price>=0.98` 2 (Dec 28 only, 99c), `live&>=0.95` 5 (Dec 28 only), `pregame_away&>=0.95` 4 (2 per slate), `cal_p>=0.97` 0, `model_p>=0.98` 0.

## Supporting checks and interpretation

- **Kalshi 85–95c real-ask universe (2,203 legs, 51 dates, 2026-10-21..2026-12-26, no holdout):** overall −0.38c; ask>=0.94 −3.34c (n=268); ask==0.95 −1.86c (n=102); ask>=0.93 −2.44c (n=484); away vs home and opp_b2b splits above. No subgroup survives multiplicity in a descriptive sense; the high ask band consistently overstates hit.
- **Historical `fs_parlay` real-vig (book_contract, no holdout):** ask>=0.95 −3.01c (n=109); ask>=0.97 −6.21c (n=47); ask>=0.93 −4.47c (n=189); opp_b2b=1 at high ask is worse than opp_b2b=0. Not Kalshi asks; descriptive only, no ROI/EDGE claim.
- **Live-state NHL check (prior GB200-010 + 013-R1):** the prior live-state grid found late P3 2+ goal leads are not zero-miss (one 2-goal lead lost on holdout; 93.3% at <=300s); 013-R1 confirmed only narrower late/lead-state rules with small holdout game counts. Refill 2 does not re-run the live-state grid; the live 95+ leg cell is in-play and concentrated.
- **No model/calibration rule passes:** fallback `cal_p == price` contamination is flagged; model rules have near-zero holdout coverage (holdout model_p/cal_p rows are few); `has_model=True` rules n=1–3 holdout, all INCONCLUSIVE.

## Multiple-testing ledger and variant count

- **Refill 2 new discovery grid:** **1,696 unique variants**; n>=20: 1,088; 3 folds: 279. BH q=0.10 edge passes **0**; Bonferroni passes **0**; BH q=0.10 hit>97% passes **0**; Bonferroni hit>97% passes **0**. Minimum q edge = 0.948; minimum conservative p = 0.00214 (`n_tickets=1 & opp_b2b=True`, n=169, 91.7% vs 83.9c, +7.84c, folds 2/3: F1 11 legs 63.6% — fold-unstable; structural ticket metadata caveat).
- **Cumulative GB200-010 lane variants:** 855 prior + 1,696 refill = **2,551** logged variants. **Frozen refill rules scored once on holdout:** 45 (25 near-lock + 10 priority + 10 references); holdout BH q=0.10 edge passes 0/45; Bonferroni 0/45. Verdicts: CONFIRMED 0, NOT CONFIRMED 0, INCONCLUSIVE 45.
- **Red-team checks (descriptive, not discovery selection):** 4 prior-candidate deep red-teams; 7 control comparison tables; 18 price-reflect cells; 6 Kalshi ask-threshold tests (plus home/away and opp_b2b validation); 5 fs ask-threshold tests; live-state text decode. All results in `redteam_checks.json`; no BH claim attached to red-team checks.
- **Files (work dir `research/freebuff_runs/00_FBQ-GB200-010-R2_nhl_B_nearlo_work/`):** `refill2_redteam.py`, `redteam_checks.json`, `redteam.out`; `refill2_scan.py`, `refill2_variants_ledger.csv`, `refill2_scan_summary.json`, `scan.out`; `refill2_freeze_eval.py`, `frozen_manifest_refill2.json`, `eval_frozen_holdout_refill2.json`, `per_slate_counts_refill2.csv`, `freeze.out`; `make_report_refill2.py`. No raw prediction dumps created (none to delete). Existing reports untouched; this is a new versioned file.

## Verdict and practical takeaway

- **Confirmed NHL near-lock filter: none.** No refill candidate passes BH/Bonferroni; all 45 frozen rules are INCONCLUSIVE on the 2-slate holdout (n 0–5). Prior candidates remain INCONCLUSIVE/NOT CONFIRMED. The away-at-95c candidate fails independent high-ask replication; the live-at-95c candidate is in-play only and concentrated on two games; opp_b2b is date-concentrated and mixed across independent universes.
- **Does price already reflect 97–99%+?** For pregame, no — it overstates: discovery pregame 95+ is 91.5% vs 95.7c (−4.2c), 97+ is 87.5% vs 97c (−9.5c), Kalshi high ask is −1.9c to −3.3c, and historical real-vig high ask is −3.0c to −6.2c. Only in-play 95+ is 100% in a tiny 23-leg sample; that is a live game-state effect, not a pregame near-lock.
- **How many near-lock legs exist per slate?** In the real NHL extract, discovery has mean **0.36 legs/slate at price>=0.97** (only 3 of 28 slates have any; max 4) and **2.50/slate at price>=0.95** (9 of 28 have any; max 19); 0 at >=0.98 or cal_p>=0.97. Holdout has 1.5/slate >=0.97 and 6.0/slate >=0.95, but no props. True market-implied 97–99%+ legs are rare and mostly absent on many slates.
- **For the 4:30 AM ladder / 80–95% priority:** no proven edge; the new discovery signals (`lead_h(2,4] & away`, `band80_95 & opp_b2b & has_model`, `band80_95 & away & model_p>=0.90`, l10_mean rules) are the best hypothesis set to forward-test (discovery edges +4.5c to +9.2c, cluster p 0.004–0.011) but none replicates on holdout (n=0–4) and none survives multiplicity. Do not treat any 80–95c or 95c+ NHL leg as bulletproof from this lane. Measure progress: 25 new discovery candidates and 10 priority rules measured, 0 confirmed; main blocker is holdout coverage (no props, almost no model rows, only 2 slates).

