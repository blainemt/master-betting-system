# NCAAB same-game pair dependence (descriptive audit, not a model look)

**2026-12-04 11:35 AM PT (America/Los_Angeles).** Blindspots pass 79 (`1fa9c6509`). Paper only. The `ncaab|game_winner|elo_margin_rest` family's remaining look was not used or rescored.

## Finding

On the 19e3862f8 retrospective closes, **TOTAL-YES + favorite SPREAD-NO is essentially independent** at the alt offsets used today. The joint/product ratio is within about 1% of 1.0 in every requested bucket. **No used bucket has a bootstrap upper 95% CI below 0.98**, so the stated decision rule does **not** require a joint haircut and does **not** require banning the pair type.

The hypothesized negative correlation (overs and "no blowout" moving against each other) is not visible at these alts. At T0−5 / S0+5 the regular-cohort ratio is even slightly above 1 (1.013, CI 0.999–1.027). The most extreme cell, T0−20 / S0+20 on the full 6,832-game sample, is 0.9985 with CI 0.9971–0.9999 — a 0.15% shortfall whose upper bound is still far above 0.98.

**Recommendation: keep pricing these pairs as independent.** Do not cancel or rebuild this morning's tickets for this reason. At 11:25 AM PT, `dec04_hp/build5.py` added an interim ban (NCAAB one leg per game, or only TOTAL-YES + SPREAD-YES) pending this measurement. That ban is not supported by the data and should be lifted for afternoon builds. MAXPG still caps legs per game. A hook patch logs pair type and would apply the ratio automatically if a future table refresh trips the 0.98 rule. Ask joint is never changed.

## Closes used

Same retrospective provider-labeled `explicit_close` rows as the 19e3862f8 walk-forward study (`retrospective_closes_snapshot.parquet` / `retrospective_moneyline_matches.csv`, `score.py`). The snapshot already stores one close per `game_id`: priority 0 DraftKings, else priority 1 ESPN BET. None of these records was retrieved before tip.

- Study ML sample: 6,862 games
- This audit, requiring a non-missing `home_spread` and `total`: **6,832** (dropped 30)
- Books on the 6,832: DraftKings 5,945; ESPN BET 887
- Seasons: 2025–26 n=5,494; 2026–27 through Dec 3 n=1,338
- Regular-season cohort: both teams have ≥5 prior same-season completed (unequal-score) games, counted from `games_snapshot.parquet` in tip order. **Regular n=5,293; early n=1,539**

S0 is the absolute value of the closing home spread (favorite's margin line). T0 is the closing total. Favorite margin is home minus away if the home team is favored, otherwise the reverse. TOTAL YES is `total_pts > T`. SPREAD NO (favorite does not win by more than S) is `fav_margin <= S`. Integer-line equalities are not "over" and do count as no-blowout. Bootstrap: B=2,000 game resamples, seed 20261204, percentile 95% CI.

## Ratio tables (joint / product)

### TOTAL-YES + favorite SPREAD-NO, regular season (n=5,293)

| dT (T0−) | dS (S0+) | P(joint) | P(product) | ratio | 95% CI | upper < 0.98? |
|---:|---:|---:|---:|---:|---|---|
| 5 | 5 | 0.4347 | 0.4293 | 1.0126 | 0.9989–1.0266 | no |
| 5 | 10 | 0.5154 | 0.5124 | 1.0059 | 0.9965–1.0156 | no |
| 5 | 15 | 0.5698 | 0.5678 | 1.0036 | 0.9972–1.0101 | no |
| 5 | 20 | 0.5938 | 0.5945 | 0.9989 | 0.9944–1.0030 | no |
| 10 | 5 | 0.5063 | 0.5024 | 1.0079 | 0.9970–1.0193 | no |
| 10 | 10 | 0.6006 | 0.5995 | 1.0018 | 0.9942–1.0095 | no |
| 10 | 15 | 0.6645 | 0.6643 | 1.0002 | 0.9951–1.0051 | no |
| 10 | 20 | 0.6943 | 0.6956 | 0.9982 | 0.9949–1.0016 | no |
| 15 | 5 | 0.5715 | 0.5700 | 1.0026 | 0.9944–1.0115 | no |
| 15 | 10 | 0.6796 | 0.6802 | 0.9990 | 0.9932–1.0047 | no |
| 15 | 15 | 0.7536 | 0.7538 | 0.9998 | 0.9961–1.0035 | no |
| 15 | 20 | 0.7875 | 0.7892 | 0.9977 | 0.9954–1.0001 | no |
| 20 | 5 | 0.6238 | 0.6212 | 1.0043 | 0.9981–1.0106 | no |
| 20 | 10 | 0.7410 | 0.7413 | 0.9996 | 0.9955–1.0037 | no |
| 20 | 15 | 0.8205 | 0.8214 | 0.9989 | 0.9962–1.0018 | no |
| 20 | 20 | 0.8587 | 0.8601 | 0.9984 | 0.9969–1.0001 | no |

The matched diagonal is the (5,5), (10,10), (15,15), (20,20) rows. All are consistent with independence.

### Same grid, all 6,832 games (regular + early)

Every cell's upper CI is above 0.98 (the tightest is dT=20 / dS=20: ratio 0.9985, CI 0.9971–0.9999). Full numbers are in `results.json`. Early-season games do not change the conclusion.

### ML YES + TOTAL YES, regular season (n=5,293)

| pair | dT | P(joint) | P(product) | ratio | 95% CI | upper < 0.98? |
|---|---:|---:|---:|---:|---|---|
| favorite wins + over | 5 | 0.4334 | 0.4352 | 0.9959 | 0.9825–1.0097 | no |
| favorite wins + over | 10 | 0.5048 | 0.5092 | 0.9914 | 0.9808–1.0024 | no |
| favorite wins + over | 15 | 0.5753 | 0.5778 | 0.9957 | 0.9876–1.0040 | no |
| favorite wins + over | 20 | 0.6278 | 0.6296 | 0.9971 | 0.9912–1.0031 | no |
| dog wins + over | 5 | 0.1865 | 0.1847 | 1.0097 | 0.9776–1.0413 | no |
| dog wins + over | 10 | 0.2205 | 0.2161 | 1.0203 | 0.9944–1.0455 | no |
| dog wins + over | 15 | 0.2477 | 0.2452 | 1.0101 | 0.9906–1.0296 | no |
| dog wins + over | 20 | 0.2690 | 0.2672 | 1.0068 | 0.9927–1.0204 | no |

Favorite-ML + over is a hair below 1 (about 0.5–0.9%) with CIs that include 1 and uppers above 0.98. Dog-ML + over is a hair above 1. Neither trips the rule. The all-sample tables agree (see `results.json`).

## Today's 38 TOTAL-YES + SPREAD-NO pairs

Taken from `data/real_kalshi_combos.jsonl` tickets ACa, AEa, AIa, AJa, AKa, ALa (placed 10:39–11:15 AM PT). Offsets use the last DraftKings `observed_pregame` spread and total in `data/game_lines.db` (read-only) at or before 10:39 AM PT (18:39 UTC). These are pregame lines, not closes — the games had not tipped.

**Classification correction:** only **12 of 38** are favorite no-blowout (the pair type Blindspots measured). **26 of 38** are **dog-side** SPREAD-NO ("the underdog does not win by more than L"), which is a different, already-high-probability contract. Examples of the latter: UConn 4.5/7.5 NO, Grambling 8.5 NO, Hawai'i 7.5 NO, Merrimack 12.5 NO. The brief's Merrimack@Siena Over 128.5 + Merrimack not by 12.5+ example is dog-side (Siena is the −4.5 favorite).

There are also **7 ML-YES + TOTAL-YES** pairs, all on the favorite (Seton Hall or Norfolk State).

### Favorite no-blowout (12 pairs, 5 unique game-lines)

Exact-offset ratios on the regular cohort; none trigger.

| game | T / S (ticket) | T0 / S0 (DK 9:52 AM PT) | dT, dS | ratio (regular, exact) | 95% CI | tickets |
|---|---|---|---|---:|---|---|
| Wagner@High Point | 126.5 / HP 35.5 | 138.5 / 26.5 | 12, 9 | 1.0032 | 0.9962–1.0105 | ACa, AKa |
| Harvard@Duke | 129.5 / Duke 39.5 | 140.5 / 31.5 | 11, 8 | 1.0072 | 0.9990–1.0155 | ACa, AEa, AKa, ALa |
| Columbia@New Haven | 121.5 / Columbia 22.5 | 129.5 / 8.5 | 8, 14 | 1.0019 | 0.9958–1.0080 | ACa, AEa |
| Quinnipiac@Iona | 121.5 / Iona 15.5 | 133.5 / 3.5 | 12, 12 | 0.9988 | 0.9932–1.0046 | AIa, AJa, AKa |
| Grambling@Tennessee State | 144.5 / TSU 19.5 | 154.5 / 7.5 | 10, 12 | 0.9974 | 0.9912–1.0036 | ALa |

### Dog-side SPREAD-NO (26 pairs)

Exact-offset ratios are all ~1.00 with upper CIs above 0.98 (typical range 0.994–1.005). Several totals sit 22 points below T0 (Hawai'i 122.5 vs T0 144.5, Mount St. Mary's 122.5 vs 144.5, Merrimack 128.5 vs 150.5). Full map: `today_pairs_total_yes_spread_no.csv`.

### ML YES + TOTAL YES (7 pairs, all favorite)

| game | total | T0 | dT | ratio | 95% CI | tickets |
|---|---|---:|---:|---:|---|---|
| Kansas State@Seton Hall (Seton Hall) | 133.5 | 145.5 | 12 | 0.9948 | 0.9856–1.0043 | ACa, AIa, AJa, AKa |
| Florida A&M@Norfolk State (Norfolk St.) | 123.5 | 135.5 | 12 | 0.9948 | 0.9856–1.0043 | AEa, AKa |
| Florida A&M@Norfolk State (Norfolk St.) | 127.5 | 135.5 | 8 | 0.9921 | 0.9803–1.0042 | ALa |

## Today's ticket joints

Under the decision rule the multiplier is **1.0 on every ticket** — model_joint and cal_joint do not change, and ask_joint is never touched. Even if every favorite-pair exact ratio were applied unconditionally (against the rule), joints would move by less than 0.8%:

| tag | fav SN pairs | dog SN pairs | fav ML+tot | apply-rule multiplier | all-fav-ratios (not recommended) |
|---|---:|---:|---:|---:|---:|
| ACa | 3 | 1 | 1 | 1.000 | 1.0072 |
| AEa | 2 | 6 | 1 | 1.000 | 1.0039 |
| AIa | 1 | 5 | 1 | 1.000 | 0.9936 |
| AJa | 1 | 5 | 1 | 1.000 | 0.9936 |
| AKa | 3 | 7 | 2 | 1.000 | 0.9988 |
| ALa | 2 | 2 | 1 | 1.000 | 0.9967 |

## Helper and patch

- `dep_ratio.py` + `ratios.json`: lookup, classification, and `adjust_joints`. `ratio_to_apply` returns 1.0 unless `ci_hi < 0.98`.
- Tests: `python3 -m pytest -q research/codex_manager/ncaab_pair_dependence/test_dep_ratio.py` (8 passed).
- Unapplied patch: `build5_cbbpool_pair_dependence.patch` (primary: live `research/live_snipe/dec04_hp/build5.py` and `cbbpool.py`; also the same files under `dec03_hp`). Dry-run clean. It lifts the 11:25 interim `cbb_pair_ok` ban on TOTAL-YES + SPREAD-NO / other pairs in dec04_hp, attaches read-only DraftKings (else any book) `observed_pregame` spread/total onto cbbpool legs, copies those fields through build5, logs same-game pair type on the ticket, and would multiply model/cal/adj joints only if the rule trips. Live placement files were not edited from this folder.

Reproduce: `python3 research/codex_manager/ncaab_pair_dependence/measure.py`.
