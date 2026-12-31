# Recurring Bust Patterns & Out-of-Sample Leg Filter Rankings

*Last updated: 2026-12-30 morning. Covers 36 Kalshi tickets settled Dec 29 PT (1 early cash-out, 35 losses; -$148.9960 on $154.9338). 0 new Dabble slips. Detail: autopsies/autopsy_2026-12-30.md.*

## Holdout filter rankings (new distinct legs settled Dec 29, n=757)

Ranked by S = misses removed − Σ(1 − ask). All proposed changes remain paper only.

| Rank | Filter | Misses removed / hits lost | Hit rate vs ask | S | Miss/hit | Dec 8–28 S | BH q | Losing tickets where all known misses filtered |
|---|---|---|---|---|---|---|---|---|
| 1 | ask 0.85–0.90 | 21 / 99 | 82.5% vs 87.3% | +5.81 | 0.212 | +8.75 | 0.803 | 2 |
| 2 | model_p < ask | 22 / 148 | 87.1% vs 90.4% | +5.73 | 0.149 | +12.91 | 0.803 | 5 |
| 3 | ask < 0.80 | 16 / 30 | 65.2% vs 69.5% | +1.97 | 0.533 | +12.22 | 1.000 | 2 |
| 4 | unmodeled legs | 52 / 422 | 89.1% vs 89.5% | +1.61 | 0.123 | +27.80 | 1.000 | 13 |
| 5 | NFL YES | 0 / 0 | — vs — | +0.00 | — | +17.27 | 1.000 | 0 |
| 6 | NFL rec / reception / pass-TD YES | 0 / 0 | — vs — | +0.00 | — | +13.97 | 1.000 | 0 |
| 7 | NFL receiving-yards YES | 0 / 0 | — vs — | +0.00 | — | +8.73 | 1.000 | 0 |
| 8 | model_p < 0.80 | 0 / 0 | — vs — | +0.00 | — | +3.08 | 1.000 | 0 |
| 9 | NBA rebound NO | 0 / 1 | 100.0% vs 92.0% | -0.08 | 0.000 | -9.94 | 1.000 | 0 |
| 10 | PROT YES | 7 / 89 | 92.7% vs 91.8% | -0.90 | 0.079 | +40.62 | 1.000 | 0 |
| 11 | NBA prop YES | 7 / 89 | 92.7% vs 91.8% | -0.90 | 0.079 | +32.61 | 1.000 | 0 |

### Previously exploratory filters

| Rank | Filter | Misses removed / hits lost | Hit rate vs ask | S | Miss/hit | Dec 8–28 S | BH q | Losing tickets where all known misses filtered |
|---|---|---|---|---|---|---|---|---|
| 1 | live legs | 12 / 75 | 86.2% vs 90.0% | +3.26 | 0.160 | +0.50 | 0.935 | 11 |
| 2 | forecast at least 6 hours old | 0 / 0 | — vs — | +0.00 | — | -4.32 | 1.000 | 0 |
| 3 | model at least 5 pp below ask | 0 / 0 | — vs — | +0.00 | — | +8.79 | 1.000 | 0 |
| 4 | pregame back-to-back team | 0 / 7 | 100.0% vs 90.2% | -0.59 | 0.000 | +2.23 | 1.000 | 0 |
| 5 | NHL game-line NO | 2 / 35 | 97.2% vs 91.7% | -1.99 | 0.057 | +1.33 | 1.000 | 0 |
| 6 | NHL game lines | 3 / 57 | 96.4% vs 91.6% | -2.62 | 0.053 | +2.70 | 1.000 | 0 |
| 7 | recent form against (2+ prior games) | 18 / 146 | 88.8% vs 86.5% | -3.79 | 0.123 | +2.02 | 1.000 | 2 |

### New exploratory filters (selected on this same day)

| Rank | Filter | Misses removed / hits lost | Hit rate vs ask | S | Miss/hit | Dec 8–28 S | BH q | Losing tickets where all known misses filtered |
|---|---|---|---|---|---|---|---|---|
| 1 | NCAAB all legs | 51 / 318 | 86.2% vs 89.0% | +10.24 | 0.160 | — | 0.152 | 14 |
| 2 | NCAAB spread NO | 20 / 83 | 80.6% vs 88.5% | +8.17 | 0.241 | +2.44 | 0.043 | 2 |
| 3 | live NCAAB game-total under | 10 / 8 | 44.4% vs 88.5% | +7.93 | 1.250 | — | 0.000 | 7 |
| 4 | NCAAB game-total under | 15 / 62 | 80.5% vs 90.8% | +7.90 | 0.242 | +3.79 | 0.022 | 7 |
| 5 | unmodeled NCAAB legs | 41 / 294 | 87.8% vs 89.0% | +4.15 | 0.139 | — | 0.302 | 7 |
| 6 | ask < 0.87 (current floor) | 30 / 88 | 74.6% vs 78.1% | +4.15 | 0.341 | +35.11 | 0.292 | 5 |
| 7 | NBA player-prop NO | 8 / 66 | 89.2% vs 93.0% | +2.80 | 0.121 | -10.75 | 0.250 | 0 |
| 8 | NCAAB moneyline YES | 9 / 28 | 75.7% vs 83.2% | +2.77 | 0.321 | -0.42 | 0.250 | 0 |
| 9 | sharp probability below ask | 7 / 33 | 82.5% vs 89.1% | +2.64 | 0.212 | -0.46 | 0.250 | 0 |
| 10 | NBA partial-game lines | 3 / 18 | 85.7% vs 92.2% | +1.37 | 0.167 | +1.84 | 0.292 | 0 |
| 11 | NBA spread NO | 7 / 45 | 86.5% vs 88.9% | +1.23 | 0.156 | -3.62 | 0.373 | 0 |
| 12 | NCAAB spread NO, winning margin >=30 | 4 / 27 | 87.1% vs 90.0% | +0.91 | 0.148 | -1.98 | 0.373 | 0 |

## Hit rate vs implied price (Dec 29 distinct decided legs)

| Ask band | n | Hits | Misses | Hit rate | Avg ask | Gap |
|---|---|---|---|---|---|---|
| 0.00–0.60 | 10 | 5 | 5 | 50.0% | 54.5% | -4.5 pp |
| 0.60–0.70 | 5 | 3 | 2 | 60.0% | 62.0% | -2.0 pp |
| 0.70–0.75 | 8 | 4 | 4 | 50.0% | 72.0% | -22.0 pp |
| 0.75–0.80 | 23 | 18 | 5 | 78.3% | 76.8% | +1.5 pp |
| 0.80–0.85 | 40 | 31 | 9 | 77.5% | 81.9% | -4.4 pp |
| 0.85–0.90 | 120 | 99 | 21 | 82.5% | 87.3% | -4.8 pp |
| 0.90–0.95 | 432 | 394 | 38 | 91.2% | 91.7% | -0.4 pp |
| 0.95–1.00 | 114 | 110 | 4 | 96.5% | 96.7% | -0.2 pp |
| missing | 5 | 4 | 1 | 80.0% | — | — |

## Bust types ranked by frequency (new missed ticket-legs, n=159)

1. **high_scoring_environment**: 42 missed ticket-legs.
2. **game_line**: 31 missed ticket-legs.
3. **moneyline_loss**: 26 missed ticket-legs.
4. **blowout_game**: 17 missed ticket-legs.
5. **pace_low_scoring**: 15 missed ticket-legs.
6. **shooting_variance**: 11 missed ticket-legs.
7. **increased_minutes**: 6 missed ticket-legs.
8. **player_lower_tail**: 5 missed ticket-legs.
9. **player_upper_tail**: 4 missed ticket-legs.
10. **reduced_minutes**: 1 missed ticket-legs.
11. **foul_trouble**: 1 missed ticket-legs.

Repeated misses: Cooper Flagg: 4+ threes NO (6); Miami over 101.5 points scored YES (5); AF–UTAH Full Game: Over 184.5 points scored NO (5); Santi Aldama: 20+ points NO (4); Baylor wins by over 54.5 points NO (4); Iowa St. wins by over 53.5 points NO (4).

## What changed vs Dec 29

- **NCAAB became the main source of misses:** 318/369 = 86.2%; priced 86.2% vs 89.0% (n=369), S +10.24, on its first day of real-money betting.
- **0.85–0.90 weakened again:** 99/120 = 82.5%; priced 82.5% vs 87.3% (n=120), S +5.81, after 87.0% vs 87.4% on Dec 28.
- **NHL recovered:** 57/60 = 95.0%; priced 96.4% vs 91.6% (n=55), S -2.62, after 84.6% vs 87.3% on Dec 28.
- **NBA player-prop sides:** NBA prop YES went 89/96 = 92.7%; priced 92.7% vs 91.8% (n=96), S -0.90; NO went 66/74 = 89.2%; priced 89.2% vs 93.0% (n=74), S +2.80. Yesterday NBA prop YES was worse than its price.
- **Live unders:** live college unders had 10 distinct misses in three games.
- **Construction:** tickets still stacked many legs from the same game. Two losing tickets had only one known miss; on Dec 28 every losing ticket had at least two.

### Proposed changes (Dec 30, paper only)

1. **Bet Placer:** run a preregistered paper arm excluding live NCAAB game-total unders until their probabilities are recalibrated.
2. **Bet Placer:** run separate paper arms excluding NCAAB spread NO and NCAAB game-total under; retain NCAAB spread YES and total YES as comparison arms.
3. **Bet Placer:** enforce the existing 0.87 floor and model-at-or-above-ask requirement, and require a recorded probability for each selected leg.
4. **Bet Placer:** paper-test one leg per game per ticket, grouping alternate lines, and a daily limit of two tickets per game.
5. **Model Researcher:** recalibrate live NCAAB totals for second-half scoring and overtime, and add timestamped KenPom features for college matchups.
6. **Model Researcher:** reconcile NBA projected and recent minutes and model wider upper tails for player-prop NO legs.
7. **Model Researcher:** keep NBA rebounds YES and the below-0.87 passed group under forward paper observation; do not automatically flip missed legs.

---

*Last updated: 2026-12-29 morning. Covers 31 Kalshi tickets settled Dec 28 PT (1 win, 30 losses; -$148.1290 on $150.0890). 0 new Dabble slips. Detail: `autopsies/autopsy_2026-12-29.md`.*

## Holdout filter rankings (new distinct legs settled Dec 28, n=239)

Ranked by `S = misses removed − Σ(1 − ask)`. All proposed changes remain paper only.

| Rank | Filter | Misses removed / hits lost | Hit rate vs ask | S | Miss/hit | Dec 8–27 S | Losing tickets where all known misses filtered |
|---|---|---|---|---|---|---|---|
| 1 | unmodeled legs | 12 / 88 | 87.9% vs 89.6% | +1.75 | 0.136 | +25.88 | 2 |
| 2 | NFL YES | 4 / 20 | 83.3% vs 90.3% | +1.68 | 0.200 | +15.65 | 0 |
| 3 | NFL receiving-yards YES | 2 / 7 | 77.8% vs 88.4% | +0.96 | 0.286 | +7.82 | 0 |
| 4 | NFL rec / reception / pass-TD YES | 2 / 15 | 88.2% vs 90.4% | +0.37 | 0.133 | +13.66 | 0 |
| 5 | ask < 0.80 | 8 / 19 | 70.4% vs 71.6% | +0.32 | 0.421 | +11.90 | 1 |
| 6 | ask 0.85–0.90 | 7 / 47 | 87.0% vs 87.4% | +0.21 | 0.149 | +8.54 | 4 |
| 7 | NBA rebound NO | 0 / 0 | — vs — | +0.00 | — | -9.94 | 0 |
| 8 | PROT YES | 15 / 127 | 89.4% vs 89.1% | -0.45 | 0.118 | +41.82 | 8 |
| 9 | model_p < ask | 10 / 101 | 91.0% vs 90.6% | -0.46 | 0.099 | +13.24 | 1 |
| 10 | model_p < 0.80 | 5 / 21 | 80.8% vs 78.8% | -0.51 | 0.238 | +3.58 | 0 |
| 11 | NBA prop YES | 12 / 109 | 90.1% vs 89.0% | -1.32 | 0.110 | +34.62 | 1 |

## Hit rate vs implied price (Dec 28 distinct decided legs)

| Ask band | n | Hits | Misses | Hit rate | Avg ask | Gap |
|---|---|---|---|---|---|---|
| 0.60–0.70 | 10 | 4 | 6 | 40.0% | 67.1% | -27.1 pp |
| 0.70–0.75 | 10 | 9 | 1 | 90.0% | 72.3% | +17.7 pp |
| 0.75–0.80 | 7 | 6 | 1 | 85.7% | 76.9% | +8.9 pp |
| 0.80–0.85 | 9 | 8 | 1 | 88.9% | 82.6% | +6.3 pp |
| 0.85–0.90 | 54 | 47 | 7 | 87.0% | 87.4% | -0.4 pp |
| 0.90–0.95 | 98 | 91 | 7 | 92.9% | 92.0% | +0.8 pp |
| 0.95–1.00 | 50 | 47 | 3 | 94.0% | 96.8% | -2.8 pp |
| missing | 1 | 1 | 0 | 100.0% | — | — |

## Bust types ranked by frequency (new missed ticket-legs, n=127)

1. **blowout_game**: 26 missed ticket-legs.
2. **protected_yes**: 24 missed ticket-legs.
3. **nfl_yes_volume**: 17 missed ticket-legs.
4. **rebound_yes_floor**: 17 missed ticket-legs.
5. **shooting_variance**: 15 missed ticket-legs.
6. **high_scoring_environment**: 10 missed ticket-legs.
7. **game_line**: 7 missed ticket-legs.
8. **pace_low_scoring**: 6 missed ticket-legs.
9. **reduced_minutes**: 5 missed ticket-legs.

Repeated misses: Podziemski 2+ assists and 2+ rebounds on 13 tickets each; Cameron Johnson 10+ PRA, Malachi Fields 10+ receiving yards and Detroit NHL over 5.5 goals NO on 10 tickets each.

## What changed vs Dec 28

- **0.85–0.90 recovered:** 47/54 = 87.0% vs 87.4% ask, after 77.7% vs 87.0% in the previous holdout. Do not use this band as a standalone veto.
- **Low-priced legs were weakest:** 0.60–0.70 hit 4/10 vs 67.1% ask. Below-0.80 ask overall: 19/27 = 70.4% vs 71.6%.
- **NHL game lines emerged:** 33/39 = 84.6% vs 87.3%; all six NHL misses were team totals or spreads in three games.
- **NFL receiving yards remained below price:** 7/9 = 77.8% vs 88.4%. NFL receptions YES was 7/7.
- **Side coverage gap:** every placed decided NBA player prop was YES; NHL player props were absent. Unplaced NHL player-points NO at ask ≥ 0.80 went 124/135 = 91.9% vs 89.8%.
- **Construction still dominates:** every losing ticket had at least two known misses, and all 30 were placed through Pre-Flight blocks.

---

# Recurring Bust Patterns & Out-of-Sample Leg Filter Rankings

*Last updated: 2026-12-28 morning. Covers 72 Kalshi tickets closed Dec 26–27 PT (4 cash-out wins, 68 losses; net +$230.73 on $311.24). 0 new Dabble grades. Detail: `autopsies/autopsy_2026-12-28.md`.*

## Holdout filter rankings (new distinct legs settled Dec 26–27, n=941)

Ranked by `S = misses removed − Σ(1 − ask)`.

| Rank | Filter | Holdout miss / hit | Hit vs ask | S | Miss/hit |
|---:|---|---:|---|---:|---:|
| 1 | NFL YES | 30 / 90 | 75.0% vs 89.0% | +19.13 | 0.333 |
| 2 | ask 0.85–0.90 | 45 / 157 | 77.7% vs 87.0% | +18.77 | 0.287 |
| 3 | PROT YES | 63 / 424 | 87.1% vs 90.7% | +18.74 | 0.149 |
| 4 | NFL rec / reception / pass-TD YES | 24 / 56 | 70.0% vs 89.2% | +16.56 | 0.429 |
| 5 | unmodeled legs | 53 / 339 | 86.5% vs 88.6% | +15.11 | 0.156 |
| 6 | NFL receiving-yards YES | 15 / 31 | 67.4% vs 88.3% | +10.80 | 0.484 |
| 7 | model_p < ask | 39 / 337 | 89.6% vs 91.5% | +6.95 | 0.116 |
| 8 | NBA prop YES | 44 / 364 | 89.2% vs 90.6% | +5.81 | 0.121 |
| 9 | model_p < 0.80 | 8 / 34 | 81.0% vs 85.4% | +1.85 | 0.235 |
| 10 | NBA rebound NO | 8 / 42 | 84.0% vs 85.5% | +1.18 | 0.190 |
| 11 | ask < 0.80 | 12 / 41 | 77.4% vs 75.1% | -1.22 | 0.293 |

## Bust types ranked by frequency (new missed ticket-legs, n=412)

1. **NFL YES volume (97 ticket-legs).** Parker Washington 25+ rec yds killed 14 tickets (4 yards). Mendoza and Purdy 1+ pass TD went 0. Dec 26 Diggs reception/yardage YES and Burrow yardage YES missed in low-volume scripts.
2. **Protected YES concentration (237 missed ticket-legs carry the tag).** Ingram 2+ AST YES on 16 tickets and Parker Washington on 14.
3. **1-unit / exact misses (184).** Many floors missed by 1, including rebound floors and 1+ TD / 1+ three.
4. **Unmodeled price-proxy legs (173).** Game lines, NHL spreads, and NFL legs with no independent model.
5. **Rebound NO ceilings (46).** Dec 26 Claxton, Bailey, Carter Jr., Miller, Daniels. Holdout S only +1.18; cumulative S negative, so this is frequent but not a stable price leak.
6. **Model below the 0.80 floor (8 distinct misses).** Jokic 8+ reb YES at model 0.619 is the clearest opposite-side warning, and even there the opposite side was not the favorite.

Change vs the Dec 25 ranking: NFL YES is now the top holdout filter. NBA prop YES and PROT YES no longer lead on the new slates by miss/hit tradeoff. The 0.85–0.90 ask band is the calibration leak.

---

# Recurring Bust Patterns & Out-of-Sample Leg Filter Rankings

*Last updated: 2026-12-26 (morning autopsy covering Dec 25 Christmas Day slate: 28 resolved Kalshi tickets — 3 cash-outs +$530.80, 25 losses −$109.13, net +$421.67; 0 new Dabble grades since Dec 11). Machine-readable hit+miss causal tags now live in `research/loss_autopsy/legs_causal_tags.jsonl` (849 Dec 25 rows) for DuckDB ML ingestion.*

## Fresh OOS Leg Filter Rankings (Dec 8–25, 2026; n=3,892 distinct legs)

Ranked by OOS expected-miss surplus `S = misses_removed − Σ(1 − ask)`:

| Rank | Filter | OOS Dec 8–25 (Miss / Hit) | Removed Hit vs Ask | OOS S | Dec 25 (Miss / Hit, S) |
|---:|---|---:|---|---:|---|
| 1 | `NBA_PROP_YES` (All NBA prop YES (incl. *PROT YES)) | 153 / 904 | 85.5% vs 88.4% | **+28.80** | 22 / 90 (+5.66) |
| 2 | `PROT_YES` (*PROT YES (all protected YES props)) | 94 / 460 | 83.0% vs 88.3% | **+27.02** | 15 / 90 (+0.75) |
| 3 | `S16_no_model_p` (S16 unmodeled legs (model_p is None)) | 262 / 1633 | 86.2% vs 87.2% | **+20.05** | 7 / 58 (-1.56) |
| 4 | `S17_live_ingame` (S17 live in-game entries) | 85 / 454 | 84.2% vs 87.3% | **+16.59** | 0 / 0 (+0.00) |
| 5 | `S1_cal_edge` (S1 cal_use - ask < -0.02) | 40 / 162 | 80.2% vs 87.9% | **+15.60** | 3 / 39 (-0.27) |
| 6 | `cal_lt_ask` (cal_use < ask (negative calibrated edge)) | 56 / 261 | 82.3% vs 86.7% | **+13.70** | 5 / 80 (-3.47) |
| 7 | `NBA_blowout_YES` (NBA prop YES in >=18pt blowout (post-hoc diagnostic)) | 38 / 149 | 79.7% vs 88.5% | **+13.52** | 8 / 34 (+3.23) |
| 8 | `ask_lt_080` (ask < 0.80 (sub-80 floor violation)) | 95 / 204 | 68.2% vs 72.6% | **+13.12** | 7 / 28 (-2.73) |
| 9 | `S8_cbb_total_over` (S8 CBB total YES) | 27 / 67 | 71.3% vs 84.4% | **+12.36** | 0 / 0 (+0.00) |
| 10 | `ask_lt_075` (ask < 0.75 (low-ask fillers)) | 61 / 107 | 63.7% vs 69.1% | **+9.02** | 4 / 20 (-3.20) |
| 11 | `S11_calib_shrink` (S11 calibrator cut model_p by >=4pp) | 32 / 120 | 79.0% vs 84.8% | **+8.93** | 0 / 1 (-0.15) |
| 12 | `model_lt_ask` (model_p < ask (negative raw edge)) | 93 / 870 | 90.3% vs 91.0% | **+6.50** | 4 / 77 (-4.18) |
| 13 | `NBA_bench_YES` (NBA non-starter prop YES (bench role)) | 17 / 68 | 80.0% vs 86.9% | **+5.03** | 10 / 17 (+4.83) |

### Top Recurring Bust Types (Updated Through Dec 25)
1. **NBA Prop YES & `*PROT YES` Overs (#1 OOS `S = +28.80`, #2 `S = +27.02`):** Consistently underperform ask (85.5% vs 88.4% and 83.0% vs 88.3%), driven by blowout minutes truncation (`NBA_blowout_YES`, 79.7% vs 88.5%, `S = +13.52`) and cold shooting variance (53 missed ticket-legs on Dec 25).
2. **NBA Bench / Low-Minute Prop YES (`NBA_bench_YES`, NEW Dec 25 landmine: 10m/17h = 63.0% vs ~81% ask, `S = +4.83` in 1 day; OOS `S = +5.03`):** Volatile bench roles (Bassey 5 min / 3 PF, Stirtz 18 min / 1-7 FG, Mara 0 AST) are priced like high-floor locks by the model.
3. **Unmodeled Market-Proxy Legs (`S16_no_model_p`, #3 OOS `S = +20.05`):** Copying raw Kalshi ask on tail NOs (DJJ 3+ STL NO on all 3 cash-outs, Emanuel Wilson 90+/100+ rush yds NO, Kyren Williams 5+ REC NO, Jokic 14+ AST NO) caused every non-rebound Wave 4–5 bust.
4. **Live In-Game Entries (`S17_live_ingame`, #4 OOS `S = +16.59`):** 84.2% vs 87.3% ask (0 entries on Dec 25 — ban held!).
5. **Negative Calibrated Edge (`S1_cal_edge` `S = +15.60`, `cal_use < ask` `S = +13.70`) & Sub-0.80 Floor Violations (`ask < 0.80` `S = +13.12`):** Wave 3 dropped floor to 0.65 and bled 3–8 misses per ticket.
6. **Single-Leg Concentration (S13) & Multi-Stat Bench Stacking:** Giannis 8+ REB YES on 10 tickets (4 single-leg busts), DJJ 8+ REB NO on 8 tickets, Stirtz/Kenrich multi-stat stacking (28 ticket-legs on Wave 3).

---

<!-- Previous Dec 24 snapshot preserved below -->

# MISS_PATTERNS — Loss Autopsy (updated Thu Dec 24 2026, morning run)

North star: every ticket should win. Each missed leg is a selection miss; the job is to name it, find the pregame signal that flags it, and test that fix out of sample.

## Dec 24 update (new: 29 Dec 23 Kalshi losers; 0 new Dabble losses)

**New losses:** **29** losing Kalshi tickets settled on the Dec 23 slate (17 Dec 23 pipeline + 8 Dec 22→23 pipeline + 4 untracked fills: **$37.7925 staked, −$37.7925 P&L, 0 wins**; U_S7SVMUUQQ also finalized its 1 remaining leg as a hit). **1,383 ticket-legs** (1,049 hits, **181 misses**, 153 voids; 24 fully-priced tickets had **137 actual misses vs 107.1 expected**). **844 distinct graded legs** (717 hits, **127 distinct misses**; 765 priced distinct legs hit **669 / 765 = 87.5% vs 90.0% ask, -2.6 pp, S = +19.53**). Two 2-leg near-misses (D23_LAD_250 94/96, D23_LOCK_A 12/14). **Dabble:** 0 new losses since Dec 11 (Cloudflare HTTP 403 blocker still active; no NBA/NHL Dec 24–25). Detail: `autopsies/autopsy_2026-12-24.md`.

### How to win next time

1. **Ban unmodeled Protected YES props (*PROT YES).** #1 bleed in Fresh OOS Dec 8–23 (**370 / 449 = 82.4% vs 88.2% ask, −5.8 pp, 79 misses, S = +26.03**); Dec 23 alone: **148 / 174 = 85.1% vs 90.8% (−5.7 pp, S = +9.96, 26 misses)** (KXNBAPTSPROT YES 72.4% vs 88.4%, KXNBAREBPROT YES 87.2% vs 92.5%, KXNBAPRAPROT YES 33.3% vs 84.3%). All NBA prop YES combined: **83.7% vs 89.6% (S = +15.37)** on Dec 23, **S = +23.01** Fresh OOS.
2. **Ban live in-game unmodeled entries (S17).** #2 bleed in Fresh OOS Dec 8–23 (**476 / 569 = 83.7% vs 87.8% ask, −4.1 pp, 93 misses, S = +23.54**); Dec 23 alone: **295 / 340 = 86.8% vs 89.4% (S = +9.08, 45 misses)**.
3. **Enforce model_p logging (S16) and hard positive-edge gates (cal_use >= ask and model_p >= ask).** Dec 23 restored model_p on 75.7% and cal_use on 53.2% of legs — immediately proving negative calibrated edge (cal_use < ask: **78.0% vs 85.5%, S = +17.27** Fresh OOS; **87.5% vs 91.0%, S = +9.43** Dec 23), negative raw edge (model_p < ask: **S = +12.02** Fresh OOS; **+9.06** Dec 23), and unmodeled legs (S16: **S = +20.96** Fresh OOS; **77.0% vs 83.9%, S = +8.77** Dec 23) bleed every slate.
4. **Enforce S13 per-leg reuse cap (k <= 2–3 tickets/day) and S14 per-game cap (<= 2 legs/game per ticket).** Dec 23 reused 80 legs >=3x (max 6x; Jokic 15+ pts PROT YES killed 5 tickets) and put 110/181 (60.8%) misses in 4 games (DENLAL 35, GSWLAC 30, CHAORL 25, INDPHX 20). Fresh OOS Dec 8–23 (133 losers): S13 k=2 drops **62/133** losers (**$96.42** saved, 0 winners dropped), k=3 drops **37/133** (**$52.52** saved); S14 cap=1 saves **39/133**, cap=2 saves **15/133**.
5. **Cut ask < 0.75 fillers and audit the 0.80–0.85 / 0.90–0.95 bands.** ask < 0.75 hit **61.6% vs 69.0% (S = +10.68)** Fresh OOS. On Dec 23, 0.80–0.85 hit **74.5% vs 82.6% (−8.1 pp, S = +11.15)** and 0.90–0.95 hit **87.5% vs 92.1% (−4.6 pp, S = +11.11)**, while 0.85–0.90 (+0.8 pp) and 0.95+ (+0.6 pp) beat ask.
6. **Stop untracked off-pipeline fills & monitor blowout-variance spread-NOs.** Untracked fills fell from 59.2% to 18.9% ($7.16/$37.79) of losses but still had 37 misses with zero model logging. Keep KXNBASPREAD NO (Dec 23: 70.4% vs 84.2%, S = +3.73; Fresh OOS: S = −0.39) and KXNBATOTAL/TEAMTOTAL YES (Dec 23: 73.1% vs 85.8%, S = +3.31; Fresh OOS: S = +0.38) on watchlist rather than hard-banning.

### Bust types ranked by frequency (primary cause, Kalshi distinct missed legs)

| Cause | Dec 23 (127) | Prior Dec 1–22 (655) | All dates Dec 1–23 (782) |
|---|---:|---:|---:|
| correlated pair | 0 (0%) | 279 (43%) | 279 (36%) |
| other (incl. unmodeled *PROT YES, exact-on-line NO & untracked) | 59 (46%) | 150 (23%) | 209 (27%) |
| other: live in-game entry | 14 (11%) | 56 (9%) | 70 (9%) |
| YES-side NBA prop | 47 (37%) | 67 (10%) | 114 (15%) |
| blowout | 7 (6%) | 48 (7%) | 55 (7%) |
| model overconfidence in band | 0 (0%) | 31 (5%) | 31 (4%) |
| injury or role change / low minutes | 0 (0%) | 24 (4%) | 24 (3%) |

### Calibration by ask band (Dec 23 distinct priced legs, n = 765)

| Ask band | Dec 23 Hit vs Ask | Diff | Misses | Dec 23 S |
|---|---:|---:|---:|---:|
| 0.80–0.85 | 102/137 = 74.5% vs 82.6% | -8.1 pp | 35 | +11.15 |
| 0.85–0.90 | 204/232 = 87.9% vs 87.2% | +0.8 pp | 28 | -1.81 |
| 0.90–0.95 | 210/240 = 87.5% vs 92.1% | -4.6 pp | 30 | +11.11 |
| 0.95+ | 153/156 = 98.1% vs 97.5% | +0.6 pp | 3 | -0.91 |

Dec 23 distinct priced legs overall: **669 / 765 = 87.5% vs ask 90.0% (-2.6 pp, S = +19.53)**.

### OOS Filter Rankings (Fresh OOS Dec 8–23 pipeline, n = 3,430 distinct priced legs)

| Rank | Signal | Fresh OOS Dec 8–23 (Miss / Hit) | Removed Hit vs Ask | OOS S | Dec 23 S | Status |
|---:|---|---:|---|---:|---:|---|
| 1 | `*PROT YES (all protected YES props)` | 79 / 370 | 82.4% vs 88.2% | **+26.03** | +9.96 | **BAN / PAUSE** (#1 OOS & Dec 23) |
| 2 | `S17_live_ingame (live in-game entries)` | 93 / 476 | 83.7% vs 87.8% | **+23.54** | +9.08 | **BAN** (#2 OOS) |
| 3 | `All NBA prop YES (incl. *PROT YES)` | 125 / 771 | 86.0% vs 88.6% | **+23.01** | +15.37 | **BAN / RECALIBRATE** |
| 4 | `S16_no_model_p (unmodeled legs)` | 241 / 1466 | 85.9% vs 87.1% | **+20.96** | +8.77 | **REQUIRE model_p** |
| 5 | `cal_use < ask (negative calibrated edge)` | 51 / 181 | 78.0% vs 85.5% | **+17.27** | +9.43 | **HARD GATE (cal_use >= ask)** |
| 6 | `S1_cal_edge (cal_use - ask < -0.02)` | 37 / 122 | 76.7% vs 86.8% | **+16.06** | +3.02 | **PASS (prereg)** |
| 7 | `S8_cbb_total_over (CBB total YES)` | 27 / 67 | 71.3% vs 84.4% | **+12.36** | — | **PASS (prereg)** |
| 8 | `model_p < ask (negative raw edge)` | 91 / 799 | 89.8% vs 91.1% | **+12.02** | +9.06 | **HARD GATE (model_p >= ask)** |
| 9 | `ask < 0.75 (low-ask fillers)` | 56 / 90 | 61.6% vs 69.0% | **+10.68** | — | **BAN** (61.6% vs 69.0%) |
| 10 | `S11_calib_shrink (model_p - cal_use >= 0.04)` | 32 / 119 | 78.8% vs 84.9% | **+9.19** | -1.40 | **PASS (prereg)** |
| 11 | `KXNBATOTAL/TEAMTOTAL YES` | 6 / 35 | 85.4% vs 86.3% | +0.38 | +3.31 | Watchlist (Dec 23 bleed, OOS flat) |
| 12 | `KXNBASPREAD NO` | 9 / 60 | 87.0% vs 86.4% | -0.39 | +3.73 | Watchlist (Dec 23 blowouts, OOS flat) |

Structure rules (Fresh OOS Dec 8–23, 133 losers): **S13 reuse cap** k=2 drops **62/133** losers (0 winners, **$96.42** saved), k=3 drops **37/133** (**$52.52** saved); **S14 max legs/game** cap=1 saves **39/133**, cap=2 saves **15/133**, cap=3 saves **8/133**; S15 drops 495 legs (75m/420h), saves 0 alone.

### Proposed changes (proposals only, nothing live)

- **Bet Placer:** Hard-ban unmodeled *PROT YES legs (especially NBA PTS/REB/PRA PROT); block live in-game unmodeled entries (S17); enforce cal_use >= ask and model_p >= ask positive-edge gates and reject S16 unmodeled legs; enforce S13 per-leg reuse cap (k <= 2–3 tickets/day) and S14 max legs/game (<= 2/game per ticket); ban ask < 0.75 fillers; stop untracked off-pipeline fills.
- **Model Researcher:** Log model_p and cal_use on 100% of legs (Dec 23 reached 75.7% / 53.2%, still missing 24.3% / 46.8%); recalibrate NBA prop YES (especially *PROT YES, KXNBAREB YES, KXNBAPRA YES) and the 0.80–0.85 / 0.90–0.95 bands; investigate exact-on-line integer-threshold NO pricing (15 exact-on-line NO misses on Dec 23, including both misses on 96-leg D23_LAD_250); keep KXNBASPREAD NO blowout-variance and KXNBATOTAL/TEAMTOTAL YES on watchlist.

## Dec 17 update (new: Dec 16 Kalshi slate + Blaine's two Dec 11 Dabble entries)

**New losses:** 18 losing Kalshi tickets on Dec 16 (stake $71.62, P&L −$71.62; one Dec 16 winner, D16_LIVE_HI2, +$4.16). 103 missed ticket-legs = 49 distinct missed legs. Dabble: Dec 11 entries A ($2 at 1000x, 10/16) and B ($2.23 at ~4500x, 8/16), both lost. Detail: autopsies/autopsy_2026-12-17.md.

### How to win next time

1. **Stop letting one game sink the slate.** LAL @ MIN (121–118) produced 13 of 49 distinct misses and 39 missed ticket-legs; 14 of 18 losing tickets had a LAL@MIN miss. All were NO-ceiling legs on players with full minutes (Reaves 39, Ball 39, Dosunmu 42). Fix: cap legs per game on a ticket and cap tickets sharing one game's NO-ceiling legs.
2. **Treat live in-game legs as the weakest group.** 15 of 49 distinct misses were live entries. Live distinct legs hit 58/73 = 79.5% vs ask 81.4%; live legs under 0.85 hit 31/44 = 70.5% vs 77.1%. The big live tickets missed 10, 10 and 11 legs vs 5.7, 6.5 and 7.6 expected. The live winner was a 9-leg ticket. Fix: short live tickets only, no live NO props under 0.85.
3. **Near misses:** 29 of 45 Dec 16 misses with a margin missed by 1 or less. R1 and R2 lost by one leg each (Naji Marshall 15+ pts NO, 24 pts on 29 min vs L5 16; Nicolas Roy 2+ pts NO, 3 pts).
4. **Dabble: NHL shots-on-goal unders.** Dec 11 A lost 5 of 6 SOG Less 2.5 legs, each by exactly 0.5; B lost 5 of 7 SOG unders. 12 of 14 Dabble misses had p_est < 0.60. Candidate for Dabble Picks: limit NHL SOG Less legs per slip and watch legs with p_est < 0.60. Not tested out of sample.

### Bust types ranked by frequency (primary cause, Kalshi distinct missed legs)

| Cause | Dec 16 (49) | Dec 10–15 (83) | All dates Dec 1–16 (363) |
|---|---|---|---|
| correlated pair | 20 (41%) | 36 (43%) | 191 (53%) |
| live in-game entry (unmodeled) | 15 (31%) | 0 | 18 (5%) |
| other (ceiling NO, minutes surge, no-model STL/BLK/STOCK, on the line) | 8 (16%) | 16 (19%) | 26 (7%) |
| YES-side NBA prop | 3 (6%) | 10 (12%) | 18 (5%) |
| blowout | 2 (4%) | 2 (2%) | 31 (9%) |
| injury or role change | 1 (2%) | 1 (1%) | 8 (2%) |
| model overconfidence in band | 0 | 0 | 35 (10%) |
| no model p (market_fallback, pregame) | 0 as primary (5 STL/BLK/STOCK misses counted in other) | 16 (19%) | 21 (6%) |
| low minutes or TOI | 0 | 2 (2%) | 9 (2%) |
| stale price | 0 | 0 | 5 (1%) |
| other (upset) | 0 | 0 | 1 |

Change vs Dec 16: **live in-game entries jumped to #2** (Dec 16 had four live losing tickets). Correlated pairs stay #1. The no-model pregame group fell: pregame no-model legs (D16_NOSTLBLK STL/BLK/STOCK NO) went 65/70 = 92.9%.

### Hit rate vs implied price by ask band (distinct legs)

| Band | Dec 1–7 | Dec 8–9 | Dec 10–15 | Dec 16 |
|---|---|---|---|---|
| 0.75–0.80 | 0.770 vs 0.771 | 0.625 vs 0.771 | 0.917 vs 0.784 | 16/21 = 0.762 vs 0.771 (live) |
| 0.80–0.85 | 0.814 vs 0.825 | 0.782 vs 0.820 | 0.766 vs 0.825 | 8/12 = 0.667 vs 0.822 (live) |
| 0.85–0.90 | 0.866 vs 0.872 | 0.881 vs 0.871 | 0.892 vs 0.871 | 134/151 = 0.887 vs 0.873 |
| 0.90–0.95 | 0.928 vs 0.921 | 0.898 vs 0.924 | 0.910 vs 0.920 | 231/248 = 0.931 vs 0.920 |

Pregame Dec 16 legs were all priced ≥ 0.85 and beat their asks. The weak Dec 16 bands are live legs.

### Filters re-tested on Dec 16 (new OOS; missed removed / hits removed)

| Rank | Signal | Dec 16 | Removed hit vs ask | Earlier windows | Status |
|---|---|---|---|---|---|
| 1 | S4 NO line at typical (L10 reach ≥ 0.4) | 8/14 | 0.636 vs 0.817, CI (−0.403, −0.023) | failed Dec 1–7, 8–9, 10–15 | watch only |
| 2 | C1 ask 0.80–0.85 | 4/8 | 0.667 vs 0.822, CI (−0.279, −0.040) | below ask in all earlier windows | forward candidate; Dec 16 legs all live |
| 3 | C2 CBB total under NO | 3/9 | 0.750 vs 0.879 | mixed | not consistent |
| 4 | S5 L10 side rate gap | 6/22 | 0.786 vs 0.853 | failed earlier | weak |
| 5 | live in-game (S17) | 15/58 | 0.795 vs 0.814 | beat price Dec 8–9 | watch; ticket-level live misses ran high |
| 6 | no model p (any) | 20/123 | 0.860 vs 0.860 | neutral | no edge |
| — | C5 NBA pts/ast/reb NO ask < 0.85 | 0/8 | 1.000 vs 0.775 | weak Dec 1–7 and 10–15 | failed first forward slate |
| — | S3 NBA YES L5 min < 30 | 0/22 | 1.000 vs 0.897 | failed earlier | fails |
| — | S1, S6, S11 | 0 | cal_use null | — | untestable |
| — | S16 no model p | 0 | p_source null on Dec 16 | — | untestable |

No leg filter saved a Dec 16 ticket alone. S13 reuse cap (k=2 or 3) would have dropped only losers among the losing tickets, but it would also have dropped the winner D16_LIVE_HI2, which reused legs already on 2+ earlier tickets.

### Proposed changes (proposals only, nothing live)

- **Bet Placer:** per-game leg cap and a cap on tickets sharing one game's NO-ceiling legs (LAL@MIN pattern); live tickets short and no live NO props priced under 0.85; keep C1 on forward test; do not promote S4 or C5; do not tighten S13.
- **Model Researcher:** log cal_use and p_source on every leg; live legs need a model or should be treated as unmodeled; a minutes-surge flag (Naji Marshall 29 vs L5 16) as a hypothesis needing prereg.
- **Dabble Picks:** NHL SOG Less legs clustered on Dec 11; candidate only.
- **Pipeline:** autopsy.py's daily.py crashes on new Dabble rows; U16 untracked fills are not picked up (no placement legs).

---

## Previous version (Dec 16)

# MISS_PATTERNS — Loss Autopsy (updated Wed Dec 16 2026, 8:28 AM PT)

North star: every ticket should win. Each missed leg is a selection miss; the job is to name it, find the pregame signal that flags it, and test that fix out of sample.

Data: Kalshi combos through the Dec 15 slate. New since the Dec 10 autopsy: 33 settled combos on slates Dec 10–15, all lost (stake $40.87, P&L −$40.87), 185 missed ticket-legs = 83 distinct missed legs. Dabble: 2 new real entries (Dec 10 300x 11/16, 500x 9/16), 12 missed slip-legs = 11 distinct. All-time missed ticket-legs in leg_misses.jsonl: 573 = 314 distinct. Splits: TRAIN Dec 1–3 (thresholds frozen, commit 587865659), TEST Dec 4–7, FRESH Dec 8–9, **NEW OOS Dec 10–15**. Daily detail: autopsies/autopsy_2026-12-16.md.

## What changed vs the Dec 10 version

- **CBB total OVER dropped out.** It was the #1 family on Dec 8. Dec 10–15 tickets had no CBB total-over legs. The CBB totals that appeared were unders (NO): 23 distinct legs hit 0.783 vs ask 0.903, 5 misses and 30 ticket-kills on Dec 11. But Dec 8–9 CBB total unders went 28/28, so this isn't a stable pattern (candidate C2 only).
- **No-model (market_fallback) legs moved up by ticket-kills.** 16 distinct misses on Dec 10–15 caused 97 ticket-kills, because the same NHL and CBB legs sat on many Dec 11 tickets. NYR@DET alone: 7 distinct NHL goal/assist NO misses, 38 ticket-kills. As a group, no-model legs hit 0.890 vs ask 0.902 (n 146), only slightly under price.
- **New weak spot: NBA pts/ast/reb NO legs priced under 0.85.** 15 of 83 new distinct misses. Dec 10–15: 37/52 = 71.2% vs ask 81.7%. Dec 1–7: 40/60 = 66.7% vs 74.2%.
- **The 0.80–0.85 ask band is below its ask in all three windows:** Dec 1–7 0.814 vs 0.825, Dec 8–9 0.782 vs 0.820, Dec 10–15 0.766 vs 0.825.
- **NBA YES props were not the problem on the new slates overall:** 168/190 = 88.4% vs ask 88.4%. NBA assists YES was weak: 19/24 = 79.2% vs 88.2%.
- **Calibration filters couldn't be tested:** cal_use is null on every Dec 10–15 leg, so S1, S2 and S11 removed nothing.

## Bust types ranked by frequency (primary cause, Kalshi)

New slates Dec 10–15 (83 distinct):

| Cause | Distinct missed legs | Share | Ticket-kills |
|---|---|---|---|
| correlated pair | 36 | 43% | 53 |
| other: no model p (market_fallback) | 16 | 19% | 97 |
| other | 16 | 19% | 20 |
| YES-side NBA prop | 10 | 12% | 10 |
| blowout | 2 | 2% | 2 |
| low minutes or TOI | 2 | 2% | 2 |
| injury or role change | 1 | 1% | 1 |

Victor Eklund (Dec 15, NHL 1+ ast NO) was tagged injury/DNP by the pipeline, but the NHL box shows 11:54 TOI and 1 assist, so it is counted as low TOI.

All dates Dec 1–15 (314 distinct):

| Cause | Distinct missed legs | Share | Ticket-kills | Median miss margin |
|---|---|---|---|---|
| correlated pair | 171 | 54% | 246 | 2.0 |
| model overconfidence in band | 35 | 11% | 65 | 1.0 |
| blowout | 29 | 9% | 46 | 2.5 |
| other: no model p (market_fallback) | 21 | 7% | 112 | 1.0 |
| other | 18 | 6% | 22 | 2.0 |
| YES-side NBA prop | 15 | 5% | 26 | 1.0 |
| low minutes or TOI | 10 | 3% | 21 | 1.0 |
| injury or role change | 6 | 2% | 17 | 1.5 |
| stale price | 5 | 2% | 5 | 11.5 |
| other: live in-game entry | 3 | 1% | 4 | 1.5 |
| other (upset) | 1 | 0% | 1 | 27.0 |

45 of 82 new distinct misses with a margin missed by 1 or less (median 1.0). Dabble Dec 10: 10 of 12 missed slip-legs missed by exactly 0.5.

*Correlated pair* = 2+ legs on the same game script missed together. It is assigned before family-level causes.

## Top bust patterns now, and the fix for each

**1. Correlated legs in the same game, repeated across tickets.** Still #1 (171 distinct all-time). On Dec 11 the same NYR@DET NHL NO legs and CBB unders killed many tickets at once. **Fix (Bet Placer):** cap how many tickets share one leg (S13), and limit NHL NO legs from the same game. Per-leg hit rate doesn't fall when a ticket stacks legs from one game (Dec 10–15 ticket-legs with 5+ legs from one game hit 0.879 vs ask 0.898, vs 0.881 vs 0.897 for fewer), so the cost is concentration across tickets, not worse legs.

**2. NBA pts/ast/reb NO legs priced under 0.85 (candidate C5, post-hoc).** Removes 15 misses and 37 hits on Dec 10–15; removed legs hit 0.712 vs ask 0.817, kept 0.904 vs 0.896; CI (-0.187, 0.006). Dec 1–7: removed 0.667 vs 0.742. It saved 0 of 33 new tickets alone. **Fix:** register C5 for forward test from Dec 16. Don't use it live yet.

**3. CBB total OVER (S8).** Still the best-supported filter from earlier windows (3/3 OOS passes through Dec 8), but it had no legs on Dec 10–15, so no new evidence.

**4. Model legs whose calibrated p sits under the ask (S1/S11).** Unchanged from Dec 10, and untestable on Dec 10–15 because cal_use is missing. **Fix:** log cal_use on every leg.

**5. Long tickets.** Dec 11–12 tickets had 18–109 legs, joint price at asks 0.0003–0.09, and most missed more legs than the asks implied. Three tickets lost by one leg (DEC10B, K10b, U15_XBAD4OJFS).

## Pre-registered signals re-tested on new slates Dec 10–15 (distinct legs)

| Signal | Removed (missed / hits) | Removed hit vs ask | Kept hit vs ask | Tickets saved / 33 | Status |
|---|---|---|---|---|---|
| S16_no_model_p | 146 (16 / 130) | 0.890 vs 0.902 | 0.891 vs 0.886 | 4 | meets numeric bar on Dec 10–15, CI (-0.108, 0.059) includes 0; Dec 8 in-sample removed legs beat ask. Not promoted |
| S3_nba_yes_min | 49 (7 / 42) | 0.857 vs 0.882 | 0.893 vs 0.890 | 1 | CI includes 0; failed earlier windows |
| S17_live_ingame | 18 (0 / 18) | 1.000 vs — | 0.888 vs 0.890 | 0 | fails |
| S4_no_line_at_typical | 11 (0 / 11) | 1.000 vs 0.907 | 0.889 vs 0.889 | 0 | fails |
| S5_l10_rate_gap | 9 (0 / 9) | 1.000 vs 0.900 | 0.889 vs 0.889 | 0 | fails |
| S1, S2, S6, S7, S8, S10, S11, S18 | 0 | — | — | 0 | no qualifying legs (cal_use missing; no CBB overs) |
| C5 NBA pts/ast/reb NO ask < 0.85 (post-hoc) | 52 (15 / 37) | 0.712 vs 0.817 | 0.904 vs 0.896 | 0 | candidate, forward test from Dec 16 |
| C1 ask band 0.80–0.85 (post-hoc) | 77 (18 / 59) | 0.766 vs 0.825 | 0.905 vs 0.898 | 0 | candidate, forward test from Dec 16 |
| C4 NHL assists NO (post-hoc) | 56 (8 / 48) | 0.857 vs 0.912 | 0.893 vs 0.889 | 2 | candidate; 31 of 56 legs unpriced |
| C2 CBB total under NO (post-hoc) | 23 (5 / 18) | 0.783 vs 0.903 | 0.894 vs 0.889 | 0 | not consistent (Dec 8–9: 28/28) |

Ranked by losing legs removed vs hitting legs lost on Dec 10–15: C1 18/59, S16 16/130, C5 15/37, C4 8/48, S3 7/42, C2 5/18. By misses per hit lost: C5 0.41, C1 0.31, C2 0.28, C4 0.17, S3 0.17, S16 0.12.

## Hit rate vs implied price by ask band (distinct legs, Dec 10–15)

| Band | n | hit | ask |
|---|---|---|---|
| 0.75–0.80 | 12 | 0.917 | 0.784 |
| 0.80–0.85 | 77 | 0.766 | 0.825 |
| 0.85–0.90 | 231 | 0.892 | 0.871 |
| 0.90–0.95 | 346 | 0.910 | 0.920 |
| no ask logged (Dec 14–15) | 93 | 0.914 | — |

## Dabble

- 2026-12-10_entered_300x: 11 of 16 hit (expected 10.6 from p_est, mean p_est 0.660). Lost, P&L −$1.94.
- 2026-12-10_entered_500x: 9 of 16 hit (expected 10.2 from p_est, mean p_est 0.638). Lost, P&L −$2.00.

NBA threes More 0.5: 2/5 (mean p_est 0.673). NHL points More 0.5: 4/8 (mean p_est 0.653). D3 (p_est < 0.60) applied to one leg, Tkachuk Less 0.5, which hit. D1 flagged 2 legs, both hit. D2 (low-line threes More) stays a candidate. Dec 11 slips 1142_A/B are listed in the entries registry but the slip files say NOT placed and the results ledger has no Dec 11 rows, so they aren't counted. The Dec 10 12-pick All-In 700x entry has no legs on record.

## Data gaps

- Dec 14–15 U14/U15 are untracked fills with no side_ask or model_p.
- cal_use is null on every Dec 10–15 leg.
- `autopsy.py` rebuilds the data, but daily.py crashes at the report step on the new Dabble rows. daily.py is tracked source and was not edited; reports were written from the rebuilt data.
- The rebuild refreshed last-10 history for 4 older legs (Nic Claxton); results unchanged.

Files: leg_misses.jsonl (573 missed ticket-legs), legs_all.jsonl, filters_oos.json, autopsies/autopsy_2026-12-16.md, LESSONS.md (append-only), PREREG_*.md. Rerun: `python3 research/loss_autopsy/autopsy.py`.


## Contextual dimensions (LA-2, added Dec 16 2026 ~7:20 PM PT)

We tested 14 pregame context flags on settled Kalshi legs out of sample: matchup, B2B/rest, usage, hot streak, teammate-out, tail/ceiling, game environment, role/minutes, defensive funnel, home/away, refs, player-vs-opponent, opponent late Q→Out and teammate cleared off Q. Data: 1,969 distinct legs. Discovery Dec 1–9, OOS Dec 10–16, BH-FDR across the 14. Details: context_signals_report_2026-12-16.md. Numbers: context_signals_oos.json.

- **None pass.** Smallest OOS q is 0.58.
- **Forward test:** #7 game environment (close-spread NO props / blowout-spread YES props; delta −4.5 discovery, −3.3 OOS, not significant), #11 NBA crew FTA z (OOS −6.6, discovery opposite sign), #13/#14 injury transitions (archived Dec 8+, snapshot cadence 20–60 min).
- **Reject as filters:** #1 matchup and #9 funnel (strong in discovery, −8 pts, gone OOS); #2 opponent B2B, #5 teammate-out and #8 minutes surge (flagged legs beat their price); #3, #6, #10, #12 (no effect); #4 (fires on 2 OOS legs).
- **Dec 16 misses** (Oubre, Merrill, Toppin, Mobley 3PT NO) all landed exactly on the line. Oubre stacked 3 adverse flags (3PA spike, +5.9 min, Curry out). A stacked-flag count is a new hypothesis that needs its own prereg.
- **Needs forward logging:** pre-placement line movement, NHL 2026-27 crews after Nov 30, NHL PP-TOI, and injury status at tip −10 min.
