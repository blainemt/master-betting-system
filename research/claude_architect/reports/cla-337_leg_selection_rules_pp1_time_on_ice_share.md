# CLA-337 — Leg-Selection Rules: PP1 time-on-ice share (NHL)

Research, spec and prototype only. Nothing here changes live tickets, Dabble slips or production code. Every rule row is `LOG_ONLY`.
Written December 27, 2026 (Pacific). Results for games from December 27, 2026 onward were not opened.

## 1. Executive summary

1. **PP1 share is real hockey information that is already priced.** A first-unit skater scores a point in 55.1% of games against 23.9% for a skater off the power play (7,727 skater-games), but no walk-forward class, band or role-change offset improves Brier score against the production model (six leg types, 33 dates) or against the Kalshi mid (1,063 legs at 85c+, 15 dates). The rule tiers built on role stability hit within about 2 points of the ask in every tier with fresh features (largest gap −2.3 ± 2.1).
2. **Kalshi lists no NHL `*PROT` series, so every NHL YES player prop is blocked by the Protected Picks standing order.** NHL contributes NO ceilings and game-level legs only. NHL YES floors also rarely price at 85c+ (1 of 44 tracked YES legs).
3. **What survives is a dependence rule, not a probability edge.** First-unit mates' points legs move together: both score 2+ points 6.57% of the time against 3.73% if independent (ratio 1.76, phi 0.18, z 4.2, stable in both halves); on real Kalshi legs, same-unit NO pairs both miss 1.58 times as often as the mids imply. One team's night decided 18 of 18 tickets on December 3 (Nashville) and 14 of 18 on December 11 (Detroit).
4. **Rule set `cla337.v1`:** probability = min(mid, calibrated model); exposure group = team-date for points and assists legs; one NHL player-points NO per parlay (the November 28 coaching cap, exceeded on 68 of 75 December 1–25 tickets and 9 of 36 December 26 receipts); opposite-direction same-team pairs vetoed; same-direction same-game legs count as one exposure, never as an "independent" booster; at a cap, switch team group, never rung or unit mate.
5. **Shadow vetoes (leads, none promoted):** assists NO on a first-unit skater (57 placed legs hit 82.5% against a 90.75% ask); no credit above 0.93 for a first-unit NO ceiling (40 legs at 95c+ hit 90.0%); Dabble "less" on first-unit or unknown-role skaters; Dabble model credit capped at 0.70 (81 legs with model 75%+ hit 63.0%). One positive lead: NHL player NO legs asked at 80–85c hit 87.2% (+5.0 ± 1.8, same sign in both halves).
6. **Code finding for Blaine (not changed):** `research/live_snipe/preplacement_gate.py:380` and `:943` test for the substring `PROT` in the whole ticker, so any leg on Aliaksei or Ilya Protas (`WSHAPROTAS21`, `WSHIPROTAS62`) is classed as Protected. The placer's series-based check (`fast_parlay_placer.py:364`) would still refuse it.
7. **Tonight (pre-bet fields only):** 28 placed tickets, $80.88 staked, no NHL player legs and no rule violations; one game group (Ottawa at New York Islanders) sits on 14 tickets and $39.30, which is 48.6% of the day's stake and above the proposed 40% cap.
8. **PP share sets no gate on NHL tail totals or spreads** (expected power-play time against 10+ goal games: null). It only fixes which legs may be called independent.
9. Prototype `cla337_pp1_rules.py` ran: 29 unit tests pass, a graded replay of 2,166 tracked legs, and a sealed shadow file for December 27 (141 rows, results null). Promotion needs a forward clustered t of 3.0 or more on the untouched holdout, a ledger entry for about 500 looks, a single-contract paper test and Blaine's approval.

## 2. Scope, data and method

**Scope.** NHL only (one of the six core sports). Kalshi protected combos on the 100x, 250x, 500x and 1000x ladders, and Dabble 16-leg slips. Stakes are in dollars.

**Sources.** No database was opened. Everything comes from JSONL and JSON extracts made by earlier reports, plus read-only source code and receipts.

| Source | Path | Rows used | Dates |
|---|---|---|---|
| As-of PP features with outcomes | `research/claude_architect/reports/CLA-242_scripts/shadow_all.jsonl` | 11,412 skater-games, 7,727 with a known class, 317 games | Oct 28 – Dec 26 |
| Production shots and points pmfs | `…/CLA-152_scripts/prodj.jsonl` | 10,708 rows | Oct 28 – Dec 17 (33 dates) |
| Kalshi legs joined to features | `…/CLA-242_scripts/shadow_legs_all.jsonl` | 2,996 legs; 2,763 graded; 2,098 tracked with a tight pre-start quote; 654 unique placed legs | Dec 3 – 26 (15 dates tracked, 10 placed) |
| Kalshi tickets | `…/CLA-242_scripts/slip_in_kalshi.jsonl` | 224 tickets | Dec 1 – 25 |
| Unit labels (who was in last game's unit) | `…/CLA-243_scripts/panel243.jsonl` | joined to production floors | Oct 28 – Dec 17 |
| Dabble graded NHL legs | `…/CLA-152_scripts/dabble.jsonl` | 445 legs | 32 dates |
| Tonight's tracked legs (pre-bet) | `…/CLA-242_scripts/shadow_legs_nhl04_2026-12-27.jsonl` | 108 legs | Dec 27, 6:08 AM capture |
| Receipts (pre-bet and placement fields only) | `data/real_bets/2026-12-26_D2*.json`, `data/real_bets/2026-12-27_D2*.json` | 36 and 28 receipts | Dec 26, Dec 27 |
| Kalshi series list | `research/discovery/gb145_rfq_experiments/series_table.json` | 18 `*PROT` series | — |

**Method.**

- Every feature is computed from games that finished before the leg's game. Quotes are the tracker's last capture before puck drop.
- Chronological walk-forward: an offset for date *d* is learned only from dates before *d* (log-odds shift, shrunk as `log((h+2)/(n+4))`, minimum cell size enforced). First-half and second-half splits are reported for every rule cell (split date December 10 for real legs).
- Standard errors are clustered by slate date. Brier differences are paired on the same legs.
- Holdout lock: maximum result date is December 26, 2026. December 27 rows carry `result: null`. The December 28 – February 25 window is untouched.
- Each statistic below is marked **[V]** verified here by a script in `CLA-337_scripts/`, **[P]** taken from a prior report and not re-run, or **[H]** hypothesis.

## 3. Definitions

Catalog entry: `research/discovery/niche_micro_stats_catalog.md:74` (NHL-04, PP1 time-on-ice share). Class thresholds follow `CLA-242_scripts/stage_c_shadow.jq`, re-implemented in `cla337_pp1_rules.py` (`pp_class`, `role_state`).

| Feature | Exact definition (as of the morning of the game) |
|---|---|
| `pp_share_l10` | Skater's power-play seconds divided by his team's power-play seconds over his last 10 games played |
| `rank5` | Skater's rank on his team by power-play seconds over the team's last 5 games |
| `prior_games` | Games played this season before tonight |
| `pp_class` | `unknown` if `prior_games < 5` or share missing; `PP1` if `rank5 <= 5` and `pp_share_l10 >= 0.45`; `PP2` if `pp_share_l10 >= 0.15`; otherwise `noPP` |
| `STAR_SHARE` | `PP1` and `pp_share_l10 >= 0.75` |
| `ROLE_UP` / `ROLE_DOWN` | Last-game share minus 10-game share is `>= +0.25` / `<= -0.25` |
| `OUT_OF_LAST_UNIT` | `PP1` class but not among the five skaters of the team's most-used unit in its last game (CLA-243 labels) |
| `STALE_OR_THIN` | Feature status not `OK`, or feature age above 4.0 days |
| `p_first_unit_tonight` | CLA-242 shadow estimate that the skater is on tonight's first unit |
| `locked_on_first_unit` | `PP1`, fresh, no `ROLE_DOWN`, no `OUT_OF_LAST_UNIT`, and `p_first_unit_tonight >= 0.90` when present |
| `locked_off_power_play` | `noPP`, fresh, no `ROLE_UP`, and `p_first_unit_tonight <= 0.05` |
| `p_use` | `min(mid, cal_p)`; `mid` alone when no calibrated model value exists. A first-unit NO ceiling is capped at 0.93 |
| Tight quote | `ask - bid < 0.05`, `bid >= 0.30`, captured before the start |
| `team_group` | `nhl:team:<date token>:<team>` — the exposure unit for player legs |
| `game_group` | `nhl:game:<date token>:<away><home>` — the exposure unit for every NHL leg |
| Scoring sign | `+1` if the leg is helped when that team scores more, `-1` if helped when it scores less (player NO: `-1` on his team; total NO: `-1` on both; spread NO on team T: `-1` on T, `+1` on the opponent) |

## 4. Evidence

### 4.1 Venue facts [V]

- The series table holds 18 `*PROT` series: 10 NBA and 8 NFL. None is NHL. The current pool file `data/prewarm_pool/latest_pool.json` contains no `KXNHL…PROT` ticker (0 matching lines).
- NHL player series on Kalshi: `KXNHLPTS`, `KXNHLGOAL`, `KXNHLAST`, `KXNHLFIRSTGOAL`. There is no NHL shots-on-goal series.
- Consequence: an NHL YES player prop can never satisfy "`*PROT` stays mandatory on every YES player prop". On Kalshi, NHL offers NO ceilings and game-level legs (`KXNHLTOTAL`, `KXNHLSPREAD`, `KXNHLTEAMTOTAL`, `KXNHLGAME`).

### 4.2 Base rates by class [V] (`res_A1_box_panels.json`, 7,727 skater-games, 44 dates)

| Class | n | Points 1+ | Points 2+ | Points 3+ | Goal 1+ | Assists 1+ | Assists 2+ | SOG 1+ | SOG 2+ | SOG 3+ |
|---|---|---|---|---|---|---|---|---|---|---|
| PP1 | 2,138 | 55.1% | 19.3% | 5.6% | 25.6% | 39.7% | 9.2% | 86.2% | 63.3% | 38.2% |
| PP2 | 2,200 | 37.6% | 9.2% | 1.9% | 17.1% | 25.6% | 3.3% | 77.6% | 47.1% | 23.8% |
| noPP | 3,389 | 23.9% | 2.9% | 0.3% | 8.9% | 16.7% | 1.1% | 63.3% | 29.3% | 11.3% |

Within PP1: share 0.75+ (514): points 1+ 63.6%, points 2+ 25.1%, SOG 1+ 88.1%; share 0.60–0.75 (1,189): 52.7%, 18.7%, 87.1%; share 0.45–0.60 (435): 51.5%, 14.3%, 81.4%.

Reading: no class gives a 90% player floor on points. The only NHL player YES floor that reaches 85–90% is SOG 1+ on a first-unit skater, and no venue in scope lists it (no Kalshi SOG series; no 0.5 SOG line seen on Dabble).

### 4.3 Production model calibration at 85%+ and 90%+ [V]

| Leg type | Cell | n | Hit | Model | Gap ± SE |
|---|---|---|---|---|---|
| YES SOG 1+ | p ≥ 0.85, all | 1,535 | 90.3% | 89.7% | +0.6 ± 0.9 |
| YES SOG 1+ | p ≥ 0.90 (90% are PP1) | 655 | 93.0% | 92.8% | +0.2 |
| YES SOG 2+ | p ≥ 0.85 (all PP1) | 48 | 87.5% | 86.2% | +1.3 |
| NO points 2+ | p ≥ 0.85, PP1 | 801 | 87.6% | 89.0% | −1.4 ± 1.1 |
| NO points 2+ | p ≥ 0.85, PP2 | 1,900 | 91.4% | 92.9% | −1.5 ± 0.7 |
| NO points 2+ | p ≥ 0.95, PP2 | 547 | 94.3% | 96.5% | −2.2 ± 0.8 |
| NO points 2+ | p ≥ 0.85, noPP | 3,161 | 97.1% | 96.8% | +0.3 |
| NO points 3+ | p ≥ 0.85, PP1 | 1,971 | 94.4% | 95.6% | −1.2 ± 0.5 |
| NO points 3+ | 0.85–0.90, PP1 | 96 | 79.2% | 88.2% | −9.0 ± 4.4 |
| NO SOG 4+ | p ≥ 0.90, PP1 | 286 | 89.2% | 92.7% | −3.6 ± 1.5 |

YES points 1+ never reaches 85% in production. The model runs 1 to 2 points hot on NO ceilings for skaters with power-play time, which is why rule R3 never accepts a model-only probability.

**Walk-forward offsets on production (rows at p ≥ 0.85). Positive difference = the offset makes Brier worse.**

| Leg type | n | Dates | Brier, production | Brier, class offset | Difference | z |
|---|---|---|---|---|---|---|
| YES SOG 1+ | 1,535 | 33 | 0.08697 | 0.08780 | +0.00083 | 2.4 |
| NO points 1+ | 392 | 31 | 0.12230 | 0.12243 | +0.00014 | 0.2 |
| NO points 2+ | 5,862 | 33 | 0.05539 | 0.05550 | +0.00011 | 0.7 |
| NO points 3+ | 7,184 | 33 | 0.02102 | 0.02106 | +0.00003 | 0.4 |
| NO SOG 3+ | 3,215 | 33 | 0.08709 | 0.08703 | −0.00006 | −0.7 |
| NO SOG 4+ | 5,567 | 33 | 0.05623 | 0.05648 | +0.00025 | 0.9 |

Share-band and pooled offsets give the same picture (best case: pooled NO SOG 3+, −0.00009, z −1.4). **No offset beats the production model.** The class is already inside it.

### 4.4 Real Kalshi legs against the quote [V] (`res_A2_real_legs.json`)

Tracked NO legs, tight pre-start quotes, 15 dates:

| Ask band | Class | n | Hit | Ask | Gap ± SE |
|---|---|---|---|---|---|
| 80–85c | all | 352 | 87.2% | 82.2% | +5.0 ± 1.8 |
| 85c+ | all | 1,063 | 89.9% | 90.1% (mid 89.2%) | −0.2 ± 1.0 |
| 85c+ | PP1 | 455 | 89.5% | 89.4% | +0.1 |
| 85c+ | PP2 | 487 | 89.7% | 90.2% | −0.5 |
| 85c+ | noPP | 121 | 92.6% | 92.3% | +0.3 |
| 90c+ | all | 598 | 92.6% | 92.5% | +0.1 |
| 90c+ | PP1 | 202 | 91.1% | 92.6% | −1.5 ± 1.7 |
| 90c+ | PP2 | 295 | 93.6% | 92.1% | +1.4 ± 1.6 |
| 90c+ | noPP | 101 | 93.1% | 93.1% | 0.0 |
| 95c+ | PP1 | 40 | 90.0% | 95.8% | −5.8 ± 5.5 |
| 95c+ | PP2 / noPP | 33 / 22 | 97.0% / 100% | — | — |

Half-split of the two main bands at December 10 (`res_A7_band_halves.json`; this pass keeps 359 and 1,087 legs, slightly more than the class table above):

| Ask band | Half | n | Dates | Hit | Ask | Gap ± SE | Brier vs ask |
|---|---|---|---|---|---|---|---|
| 80–85c | first | 170 | 7 | 87.1% | 82.3% | +4.8 ± 2.7 | 0.1143 |
| 80–85c | second | 189 | 8 | 87.3% | 82.2% | +5.1 ± 2.5 | 0.1129 |
| 85c+ | first | 504 | 7 | 87.5% | 89.85% | −2.35 ± 1.1 | 0.1101 |
| 85c+ | second | 583 | 8 | 92.3% | 90.3% | +2.0 ± 1.2 | 0.0705 |

The 85c+ band is calibrated overall and swings by half. The 80–85c band sits above the ask in both halves.

Walk-forward offsets against the mid (1,063 legs at 85c+, 15 dates): Brier 0.08989 for the mid; class offset 0.09062 (+0.00073, z 1.05); class × rung 0.09069 (+0.00080, z 1.08); role-change 0.09053 (+0.00064, z 1.73). **Null: the mid is the leg probability.**

Tracked YES legs: 44 legs (43 on PP1 skaters) hit 81.8% against a 74.8% ask (+7.0 ± 3.6). Only one had an ask of 85c or more. These are blocked regardless (4.1).

Placed unique legs against the ask (10 dates):

| Series, side | Class | n | Hit | Ask | Gap ± SE |
|---|---|---|---|---|---|
| `KXNHLPTS` NO | all | 379 | 83.4% | 83.6% | −0.2 |
| `KXNHLPTS` NO | PP1 | 223 | 83.9% | 82.0% | +1.9 |
| `KXNHLPTS` NO | PP2 | 129 | 83.0% | 86.1% | −3.1 ± 2.1 |
| `KXNHLGOAL` NO | all | 182 | 91.2% | 89.0% | +2.2 ± 1.2 |
| `KXNHLAST` NO | PP1 | 57 | 82.5% | 90.75% | −8.3 ± 5.5 (6 dates) |
| `KXNHLAST` NO | PP1, ask 90c+ | 42 | 88.1% | 92.7% | −4.6 ± 2.85 (3 dates) |
| YES (all series) | all | 24 | 66.7% | 59.75% | +7.0 |

### 4.5 Role stability [V]

| Check | n | Result | Status |
|---|---|---|---|
| Production NO points 2+, `ROLE_UP` | 267 | 88.0% vs model 92.5% (−4.5 ± 2.0) | conflicts with next row |
| Kalshi NO at 90c+, `ROLE_UP` | 43 | 97.7% vs ask 91.9% (+5.8 ± 2.2) | opposite sign → no rule |
| Production NO points 2+, promoted into the unit last game | 286 | 85.7% vs model 91.6% (−6.0 ± 2.0) | model-only warning |
| Production YES SOG 1+, PP1 class but out of last game's unit | 105 | 81.9% vs model 88.6% (−6.7 ± 3.45) | lead for Dabble "more" |
| Same, in last game's unit | 1,131 | 91.2% vs 90.3% | calibrated |
| Production YES SOG 1+, `ROLE_DOWN` | 83 | 88.0% vs 88.6% | null |
| Production YES SOG 1+, stale features | 211 | 88.2% vs 89.6% | null |
| Kalshi NO at 90c+, noPP and role-locked | 71 | 95.8% vs 93.1% (+2.65 ± 2.3; halves −2.5 / +4.65) | flips → no rule |
| Kalshi NO 85–95c, PP1 share 0.75+ | 115 | 92.2% vs 89.3% (+2.9 ± 1.6) | lead only |

Post-mortem only (uses tonight's realised share, never a pre-game input): a first-unit SOG 1+ floor whose realised share fell 0.25 or more below the 10-game share hit 76.0% against 88.8% modelled (75 rows); with the share held, 91.6% against 90.1% (1,059 rows).

### 4.6 Dependence [V]

Box scores (3,868 same-unit PP1 pairs in 244 games):

| Pair type | Event | Joint | If independent | Ratio | phi | z |
|---|---|---|---|---|---|---|
| Same unit, PP1 × PP1 | both 2+ points | 6.57% | 3.73% | 1.76 | 0.18 | 4.2 (halves 1.74 / 1.79) |
| Same unit | both 3+ points | — | — | 3.7 | — | — |
| Same unit | both 1+ point | — | — | 1.13 | 0.16 | — |
| Same unit | both pointless | — | — | 1.20 | — | — |
| Same unit | both 1+ goal | — | — | — | 0.00 | — |
| Same unit | both 1+ assist | — | — | — | 0.07 | — |
| Same unit | both SOG 2+ | — | — | — | 0.03 | 0.5 |
| Teammates, PP1 × PP2 | both 2+ points | — | — | 1.58 | 0.09 | 3.5 |
| Opposite teams, same game | both 2+ points | — | — | 0.83 | −0.04 | −1.35 |
| Different games, same date | both 2+ points | — | — | — | −0.01 | — |

Across 469 unit-games with three or more PP1 skaters, the number of unit members with 2+ points was 0 in 239 (51%), 1 in 114, 2 in 65, 3 in 42 and 4+ in 9. One quarter of unit-games had two or more.

Derived for a two-leg block of NO 2+ points on unit mates: both hit 68.0% against 65.1% if independent; both miss 6.57% against 3.73%. **Same-direction stacking raises both the all-hit and the all-miss probability.** It does not lower a single ticket's hit rate. Its cost is counted twice elsewhere: the ticket holds one exposure while the bookkeeping counts two safe legs, and every ticket in a wave dies on the same night.

Real Kalshi NO 2+ points pairs, against mid-implied independence: same team, both PP1 (1,393 pairs): both miss 7.2% against 4.5% (ratio 1.58, z 2.2), both hit 69.5% against 62.4%. Same team, other classes (3,865): ratio 1.48 (z 1.8). Opposite teams, same game (5,515): 0.68. Different games, same date (93,596): 0.73. The last figure is the practical baseline, because legs in this window hit above the mid, so same-unit pairs run about 2.2 times baseline and cross-team pairs sit at baseline.

Player legs against game-level legs (2,138 PP1 skater-games, `res_A4_game_level.json`):

| Conditioning event | P(skater 2+ points) | NO 2+ hits | Unconditional NO 2+ |
|---|---|---|---|
| His team scores 4+ | 37.4% | 62.6% | 80.7% |
| His team scores under 4 | 8.4% | 91.6% | 80.7% |
| His team scores 2+ | 23.8% | 76.2% | 80.7% |
| His team wins by 3+ | 39.7% | 60.3% | 80.7% |
| Game total reaches 10+ | — | P(total ≥ 10 given skater 2+) 20.3% vs 10.1% base (phi 0.17) | — |

So a NO 2+ points leg paired with a YES on the same team's total, spread or win is an opposite-direction pair. Paired with NO Over 9.5 in the same game it is a same-direction pair: the total leg hits 92.35% when the points leg hits, against 89.9% unconditionally.

### 4.7 PP context against tail totals and blowouts [V]

- 317 games (shootout goal excluded): total 7+ in 45.7%, 8+ in 28.1%, 9+ in 18.9%, 10+ in 9.2%.
- Expected power-play seconds (walk-forward terciles) against 10+ goal games: high tercile 4.2% (48 games), low tercile 6.9% (102). Null.
- Team-game base rates (634): win by 3+ 18.9% (home 20.8%, away 17.0%); win by 2+ 28.7%; team 2+ goals 82.2%, 4+ 39.1%, 6+ 9.8%.
- First-unit points edge (team's first-unit points per game minus the opponent's, walk-forward terciles, cut points ±0.135; 350 team-games): win by 3+ in 23.3% of high-edge (120), 16.4% of mid (110), 12.5% of low (120). This is close to a team-strength proxy and was **not** tested against prices. Lead only [H].

### 4.8 Tickets and exposure [V]

- 224 tickets, December 1–25. By count of `KXNHLPTS` NO legs: none on 149 tickets, exactly one on 7, two to five on 9, six or more on 59. **68 of 75 tickets with such legs exceeded the November 28 coaching cap of one per parlay** (`BLAINE_STANDING_ORDERS.md:201`). Whether that cap was later lifted could not be verified.
- 112 tickets held NHL player legs; all 112 lost; 92 had at least one NHL player NO miss; 5 lost with exactly one miss, and for 3 of those the miss was an NHL player NO.
- Share of ticket-team groups with at least one miss: one leg 19.8% (67 of 339); two legs 19.9% (36 of 181); three or more legs 46.1% (89 of 193). Stacking did not make a group miss more often than the same number of separate legs would. The damage is at slate level, below.
- Slate concentration: 116 slate-team groups; 25 were held by 10 or more tickets. The most-held team sat on 72–100% of that slate's NHL tickets.

| Slate | Team | Tickets holding it | Tickets with a miss in the group |
|---|---|---|---|
| Dec 3 | NSH | 18 | 18 ($18.90 staked) |
| Dec 3 | EDM | 17 | 15 |
| Dec 3 | BUF | 21 | 0 |
| Dec 3 | WSH | 18 | 4 |
| Dec 11 | DET | 18 (every NHL ticket that day) | 14 |
| Dec 11 | NYR | 18 | 10 |

- December 26 receipts (36): 21 `KXNHLPTS` NO leg slots at asks of 0.90–0.93, each player on one ticket, no same-team pairs. All 21 hit (PP1 8, PP2 10, noPP 3). Nine receipts held two such legs (over the coaching cap); three held one.

### 4.9 Dabble NHL legs [V] (445 graded, 32 dates; class known for 313)

| Cell | n | Hit | Reference | Gap ± SE |
|---|---|---|---|---|
| "more", PP1, against model | 47 | 68.1% | 58.2% | +9.85 ± 6.9 |
| "more", PP1, against the market anchor | 56 | 66.1% | 60.2% | +5.9 |
| "less", PP1, against model | 58 | 60.3% | 64.8% | −4.5 |
| "less", noPP, against anchor | 66 | 81.8% | 79.5% | +2.3 |
| "less", noPP, against model | 23 | 60.9% | 72.55% | −11.7 |
| "less", unknown role, against model | 88 | 53.4% | 70.9% | −17.5 ± 7.8 |
| points "less", against model | 62 | 53.2% | 68.5% | −15.3 ± 6.1 |
| model p ≥ 0.75, all | 81 | 63.0% | 79.2% | −16.2 ± 7.55 |
| model p ≥ 0.75, noPP or PP2 "less" | 40 | 77.5% | 78.5% | −1.0 |
| model p ≥ 0.75, PP1 | 7 | 42.9% | — | — |

"Unknown role" is largely an early-season coverage gap, so that row is a veto on missing information rather than a finding about a class of player.

### 4.10 Rule replay [V] (`res_R_rule_replay.json`; 2,166 graded tracked legs, 15 dates, split December 10)

| Tier (floor 0.85) | n | Dates | Hit | Ask | Gap ± SE | Brier vs ask | First half gap | Second half gap |
|---|---|---|---|---|---|---|---|---|
| `BELOW_FLOOR` | 1,130 | 15 | 76.5% | 76.2% | +0.2 ± 1.3 | 0.1704 | −1.6 | +1.8 |
| `BLOCK_NO_PROT` | 44 | 13 | 81.8% | 74.8% | +7.0 ± 3.6 | 0.1535 | +12.9 | +2.9 |
| `ELIGIBLE_FIRST_UNIT` | 391 | 15 | 89.0% | 90.1% | −1.1 ± 1.4 | 0.0981 | −3.4 | +1.0 |
| `ELIGIBLE_FIRST_UNIT`, floor 0.90 | 156 | 15 | 91.0% | 93.3% | −2.3 ± 2.1 | 0.0825 | −6.1 | +0.7 |
| `ELIGIBLE_OFF_FIRST_UNIT` | 349 | 11 | 88.8% | 90.75% | −1.9 ± 1.5 | 0.0987 | −3.8 | +2.1 |
| `ELIGIBLE_OFF_FIRST_UNIT`, floor 0.90 | 173 | 11 | 91.3% | 92.8% | −1.5 ± 1.2 | 0.0794 | −2.7 | +1.2 |
| `ELIGIBLE_ROLE_LOCKED_OFF_PP` | 50 | 9 | 92.0% | 92.6% | −0.6 ± 2.9 | 0.0735 | −2.5 | +0.6 |
| `ELIGIBLE_ROLE_LOCKED_OFF_PP`, floor 0.90 | 42 | 9 | 92.9% | 93.3% | −0.4 ± 3.6 | 0.0666 | −4.6 | +2.4 |
| `ELIGIBLE_PRICE_ONLY` (stale or unknown role) | 189 | 13 | 95.2% | 91.0% | +4.2 ± 2.0 | 0.0455 | +10.2 (11 legs) | +3.8 |
| `ELIGIBLE_PRICE_ONLY`, floor 0.90 | 98 | 10 | 100% | 93.4% | +6.6 | 0.0046 | — | — |

Two readings. First, the role tiers do not separate hit rate from the ask; every fresh tier is within about 2 points of it (largest gap −2.3 ± 2.1) and flips sign between halves. Second, the stale tier's 98 of 98 is a **date-cluster artifact**: stale rows are the late-December slates, which ran hot for every NO leg (December 16: 21 of 22; December 17: 36 of 36; December 21: 8 of 9; December 26: 94 of 97), while the fresh dates ran below the ask (December 3: 67 of 73; December 4: 21 of 26; December 12: 56 of 63). It is not evidence that stale features are safer.

### 4.11 Ledger of looks

About 500 cell statistics were examined across the passes (A1 box and production panels, A2 real legs, A4 game level, A5 and A6 checks, the tier replay). None was pre-registered. About a dozen show |z| of 2.5 or more, and several of those are all-hit cells with a meaningless standard error. One result clears a serious bar after that count: same-unit dependence on 2+ points (z 4.2, same ratio in both halves, reproduced on real legs at z 2.2). Everything else in section 5 marked "shadow" is a lead. All of these looks belong in the multiple-testing ledger before any forward test is read.

## 5. Rule set `cla337.v1`

Three kinds of rule: **[SO]** restates a standing order or a venue fact; **[S]** shadow rule backed by the evidence above, log-only; **[POLICY]** a cap whose number is Blaine's to set.

### R0. Venue and standing orders [SO]

- R0.1 NHL YES player props are not eligible on any Kalshi ticket, because no NHL `*PROT` series exists. Tier `BLOCK_NO_PROT`.
- R0.2 Protected Picks stays enabled on every ticket. NHL legs do not change that.
- R0.3 Dabble slips are exactly 16 legs. NHL Dabble stats are shots, points and assists; NHL goals "less" stays excluded (`BLAINE_STANDING_ORDERS.md:106`).
- R0.4 One NHL player-points NO per parlay until a calibrator passes out of sample (`BLAINE_STANDING_ORDERS.md:201`).

### R1. Protected detection [S, code finding]

A leg is Protected only if its **series** name ends in `PROT`. Never test the whole ticker.

- `research/live_snipe/preplacement_gate.py:380`: `prot = "PROT" in leg_series(leg) or "PROT" in leg_ticker(leg).upper()`
- `research/live_snipe/preplacement_gate.py:943`: `if s.endswith("PROT") or "PROT" in tk:`

Both match `KXNHLPTS-…-WSHAPROTAS21-…` and `…-WSHIPROTAS62-…`. The same misread appears in CLA-242's `is_prot` field (18 rows flagged, all Protas). The placer and the pool builder test the series only (`fast_parlay_placer.py:189`, `:364`; `prewarm_pool.py:133`, `:267`), so a Protas YES leg would still be refused at placement. Proposed fix, for Blaine's decision: drop the ticker clause in both gate lines. Not applied.

### R2. Kalshi NHL player NO ceilings: inclusion [S]

A leg is eligible when all of these hold:

1. Side is NO on `KXNHLPTS`, `KXNHLGOAL` or `KXNHLAST`.
2. Quote captured before the start, `bid >= 0.30`, `ask - bid < 0.05`.
3. `p_use = min(mid, cal_p)` meets the ticket's floor: **0.85** for 100x and 250x tickets, **0.90** for 500x and 1000x tickets. The production model or a ladder table alone never qualifies a leg (`model_only_forbidden: true`).
4. For a first-unit skater, `p_use` is capped at **0.93** whatever the quote says.
5. No veto in R3.

Preference order when several legs qualify, safest first: `ELIGIBLE_ROLE_LOCKED_OFF_PP`, then `ELIGIBLE_OFF_FIRST_UNIT`, then `ELIGIBLE_FIRST_UNIT`, then `ELIGIBLE_PRICE_ONLY`. The order is a tie-break only. The replay shows no hit-rate difference between tiers beyond the price, so a higher `p_use` always outranks a better tier.

A stale PP1 label keeps first-unit treatment (the cautious direction); a stale non-PP1 label drops to `ELIGIBLE_PRICE_ONLY`.

### R3. Vetoes

| Code | Rule | Kind | Evidence |
|---|---|---|---|
| `YES_PLAYER_PROP_NOT_PROT` | Any NHL YES player prop | SO | 4.1 |
| `QUOTE_AFTER_START` | Quote captured after puck drop | S | as-of discipline |
| `EMPTY_OR_ONE_SIDED_BOOK` | No bid, no ask, or bid under 0.30 | S | [P] CLA-306: empty books hit 34% |
| `WIDE_QUOTE` | Width 5c or more | S | [P] CLA-125 |
| `AST_NO_ON_FIRST_UNIT` | `KXNHLAST` NO on a PP1 skater | S, lead | 57 placed legs, −8.3 ± 5.5 |
| `PP1_TAIL_CAP` | No credit above 0.93 on a first-unit NO | S, lead | 40 legs at 95c+, hit 90.0% |
| `OPPOSITE_DIRECTION_PLAYER_PAIR` | Player NO plus a YES on his own team's total, spread or win, or plus Over YES in his game; or a player NO and a player YES on the same team | S | 4.6: NO 2+ hits 62.6% when his team scores 4+ |
| `ROLE_UP_PRICE_ONLY` | Not a veto. Logged; price alone decides | S | conflicting signs, 4.5 |

No player NO ceiling traps: none of these rules ever recommends a tighter rung. At a cap, R5 switches the player.

### R4. Independence requirements [S]

1. **Exposure unit.** Points and assists legs on the same team and date are one exposure (`team_group`), whatever the classes (PP1 × PP1 phi 0.18; PP1 × PP2 phi 0.09).
2. **What is independent.** Legs on opposite teams in one game (ratio 0.83, phi −0.04) and legs in different games (phi −0.01) are independent for bookkeeping. Goal legs and shots legs of unit mates are independent of each other (phi 0.00 and 0.03).
3. **Same direction, same game.** Legs whose scoring signs agree (for example NO 2+ points and NO Over 9.5 in that game) are allowed but count as **one** exposure and one "safe leg" in the ticket's expected-miss tally.
4. **Independent booster.** A tail-total or spread leg may be labelled an independent booster only when no other leg on the ticket comes from that game. The audit reports this as `independent_nhl_game_legs`.
5. **Opposite direction.** Vetoed when a player leg is involved (R3). Game-level pairs with opposite signs (for example "neither side wins by 3+" built from two spread NO legs) are logged, not vetoed; they are mutually exclusive tails and nearly independent.
6. **Ticket caps.** At most one `KXNHLPTS` NO per ticket [SO]. At most one NHL player leg per `team_group` per ticket [S] — an exposure and bookkeeping rule, not an accuracy rule (4.8).

### R5. Exposure caps in dollars [POLICY]

- **Wave cap.** No more than 40% of a wave's staked dollars may depend on one `game_group`. For tonight's $80.88 that is $32.35.
- **Replacement.** When a leg's group is at the cap, the next ticket takes a leg from a different game group. Never a tighter rung on the same player, never a unit mate, never the opposing side of the same game.
- **Ticket budget.** Each NHL player NO leg at 0.90 adds 0.10 expected misses. Proposed ceiling for the NHL player block: 0.30 expected misses per ticket (three legs at 0.90, on three different team groups, at most one of them points). [P] CLA-299 found that tickets carrying two or more expected misses returned nothing.
- The 40% figure and the 0.30 budget are proposals. The prototype reports the dollars; it does not enforce anything.

### R6. Kalshi ladders: how the rules apply

| Ladder | NHL player NO floor (`p_use`) | NHL points NO per ticket | Player legs per team group | Game-level NHL legs |
|---|---|---|---|---|
| 100x | 0.85 | 1 | 1 | Allowed; independent-booster label only if alone in its game |
| 250x | 0.85 | 1 | 1 | Same |
| 500x | 0.90 | 1 | 1 | Same |
| 1000x | 0.90 | 1 | 1 | Same |

**Multiplier efficiency.** A leg bought at ask *a* multiplies the product of asks by 1/*a*: 1.176 at 0.85, 1.111 at 0.90, 1.075 at 0.93, 1.053 at 0.95. NHL NO ceilings at 85c+ hit 89.9% against a 90.1% ask, so they buy multiplier at fair cost: no edge and no drag at the ask. First-unit ceilings at 95c+ are the exception: 1.053 of multiplier for a leg that hit 90.0%. The 80–85c band ran 5.0 points above the ask (z 2.7) with the same sign in both halves (+4.8 and +5.1, section 4.4). Those legs hit 87.2%, so on realised accuracy they clear 85% while failing the price floor. That is the one lead here that touches the 85%+ mandate. It is one cell among about 500 looks, so it goes to a single-contract paper test, not to tickets.

### R7. Dabble 16-leg slips [S]

1. Stats: shots on goal, points, assists. Goals "less" is blocked (`NHL_GOALS_LESS_EXCLUDED`).
2. **"More"**: eligible only when the skater is `locked_on_first_unit` (PP1, fresh, in last game's unit, no role-down). A PP1 skater without the lock is vetoed (`MORE_WITHOUT_ROLE_LOCK`). Off the first unit, "more" is price-only.
3. **"Less"**: eligible only for `noPP` or `PP2` skaters with five or more prior games. Vetoed on PP1 (`LESS_ON_FIRST_UNIT`) and on unknown role (`LESS_ON_UNKNOWN_ROLE`).
4. Probability: `min(model, market anchor)`. With no anchor, model credit is capped at **0.70** (`MODEL_CREDIT_CAP`).
5. Slip audit: exactly 16 legs; no "more" and "less" on points or assists for the same team in the same game; at most two points or assists legs per team.
6. Ordering inside a slip: eligible NHL classes graded 66–82% here. Sixteen legs at 68% all hit 0.2% of the time; at 77.5%, 1.7%. NHL legs should fill a slip only after higher-accuracy legs from other sports are used up, and "less" on noPP skaters (81.8% against the anchor) ranks ahead of "more" on first-unit skaters (66.1%).
7. On NHL slates, finalise after goalie and injury news (about 2:30 PM PT), because the role lock depends on who dresses.

### R8. Tail totals and spreads [S]

Power-play share sets **no** inclusion threshold on `KXNHLTOTAL`, `KXNHLSPREAD` or `KXNHLTEAMTOTAL` legs. Tier `GAME_LEVEL`, probability `min(mid, cal_p)`, existing filters (goalies, expected goals, referees) unchanged. R4 decides whether the leg may be called independent. The first-unit points edge is written to the shadow file for a later price test.

### Pseudocode

```text
for leg in candidate_legs:
    tk = parse(leg.ticker)                         # series, date token, game, team, rung
    if tk is not NHL:            tier = NOT_NHL
    elif tk is game-level:       tier = GAME_LEVEL; p_use = min(mid, cal_p)
    elif side == YES and not series.endswith("PROT"):   tier = BLOCK_NO_PROT
    elif quote after start:      tier = BLOCK_IN_PLAY
    elif no bid/ask or bid < 0.30:  tier = NO_QUOTE
    else:
        p_use = min(mid, cal_p)
        if class == PP1: p_use = min(p_use, 0.93)
        if series == KXNHLAST and class == PP1:   tier = VETO_SHADOW
        elif ask - bid >= 0.05:                    tier = WIDE_QUOTE
        elif p_use < floor(ladder):                tier = BELOW_FLOOR
        elif locked_off_power_play:                tier = ELIGIBLE_ROLE_LOCKED_OFF_PP
        elif class == PP1:                         tier = ELIGIBLE_FIRST_UNIT
        elif class == unknown or stale:            tier = ELIGIBLE_PRICE_ONLY
        else:                                      tier = ELIGIBLE_OFF_FIRST_UNIT

for ticket in tickets:
    flag YES_PLAYER_PROP_NOT_PROT          if any NHL YES player leg on a non-PROT series
    flag NHL_POINTS_NO_OVER_COACHING_CAP   if count(KXNHLPTS NO) > 1
    flag TEAM_GROUP_STACK                  if any team_group holds > 1 player leg
    flag OPPOSITE_DIRECTION_PLAYER_PAIR    if two same-game legs have opposite scoring signs
                                           on a shared team and at least one is a player leg
    independent_nhl_game_legs = count(game-level legs alone in their game)

for wave in waves:
    for game_group: stake_usd = sum(stake of tickets holding any leg in it)
    over_cap = stake_usd / wave_stake_usd > 0.40
    replacement = leg from a different game_group (never tighter rung, never unit mate)
```

## 6. Worked examples

**A. Tonight's wave (pre-bet fields only).** 28 receipts, all placed with Protected Picks on, $80.88 staked. 18 hold NHL legs; none holds an NHL player leg; the ticket audit raises no flag. Seven unique NHL legs:

| Leg | Side | Ask | Tickets |
|---|---|---|---|
| `KXNHLSPREAD-26DEC27OTTNYI-NYI3` (Islanders win by 3+) | NO | 0.90 | 14 |
| Montreal win by 3+ | NO | 0.85 | 6 |
| Anaheim win by 3+ | NO | 0.87 | 5 |
| Columbus win by 3+ | NO | 0.89 | 5 |
| Boston win by 3+ | NO | 0.89 | 5 |
| New Jersey team total over 1.5 | YES | 0.90 | 4 |
| Colorado team total over 1.5 | YES | 0.91 | 4 |

Wave audit: Ottawa at Islanders $39.30 on 14 tickets (48.6% of the stake, **over the 40% cap by $6.95**, about two to three tickets at $2.81 each); Colorado at Anaheim $22.10 (27.3%); Boston at New Jersey $22.09 (27.3%); Dallas at Montreal $14.71 (18.2%); Edmonton at Columbus $12.31 (15.2%). Under R5 about 11 tickets could carry this leg at these stakes; the remaining three would have drawn their spread leg from another game. No ticket holds both legs of a same-game pair, and the two same-game pairs in the pool agree in direction (Anaheim NO win by 3+ with Colorado over 1.5; Boston NO win by 3+ with New Jersey over 1.5). The tickets are placed; this is a log entry, not a recommendation to act, and auto cash-out stays off. Context: a generic home side wins by 3+ in 20.8% of games, so a 0.90 ask says the market already rates this well below the generic rate; power-play context has no say (first-unit points edge for the Islanders −0.10, inside the middle band).

**B. A star YES floor that cannot be placed.** `KXNHLPTS-26DEC27EDMCBJ-EDMCMCDAVID97-1` YES, ask 0.82, mid 0.795; PP1, share 0.84. Tier `BLOCK_NO_PROT`. Jack Hughes 1+ points YES (ask 0.75) and Leon Draisaitl (ask 0.79) land in the same tier. Even without the Protected rule they sit below the 85% floor.

**C. The Protas trap.** A ticker such as `KXNHLPTS-26DEC27…-WSHAPROTAS21-1` contains the letters `PROT`. `preplacement_gate.py:380` and `:943` would mark it Protected. `is_prot_series("KXNHLPTS")` returns false, so the rule tiers it `BLOCK_NO_PROT` on the YES side. Covered by unit tests.

**D. A first-unit ceiling with the tail cap.** Cutter Gauthier NO 3+ points tonight: ask 0.95, mid 0.935, PP1 with share 0.84. `p_use` is capped at 0.93 and the row carries `PP1_TAIL_CAP`. It passes the 0.90 floor, but the ticket's expected-miss tally counts 0.07, and the multiplier gained is only 1.053.

**E. December 3, Nashville.** Four NO 2+ points legs on one team: O'Reilly (ask 0.74, 12 tickets), Bourque (0.88, 6 tickets), Marchessault (0.86, 1), Stamkos (0.75, 1). All four missed (3, 2, 2 and 3 points). 18 tickets, $18.90, gone on one team's night. Under R2 the 0.74 and 0.75 legs fail the floor. Under R4 a ticket holds one Nashville player leg at most, and under R5 the Nashville game group stops at 40% of the wave.

**F. December 11, Detroit.** Assists NO 2+ on unit mates Raymond (ask 0.88, 6 tickets) and Seider (0.91, 6 tickets): both finished with 2 assists. Two goal NO legs also missed. 14 of 18 tickets holding Detroit had a miss. R3 vetoes both assists legs (`AST_NO_ON_FIRST_UNIT`); R4 treats the team as one exposure.

**G. Opposite-direction pair.** NO 2+ points on a first-unit skater plus YES on his team's total over 3.5. The points leg hits 62.6% when the team scores 4+, against 80.7% unconditionally. Flag `OPPOSITE_DIRECTION_PLAYER_PAIR`. The milder form (team over 1.5 YES) still costs 4.5 points: 76.2% against 80.7%.

**H. Same-direction block.** NO 2+ points on a first-unit skater plus NO Over 9.5 in his game. Joint hit 74.5% against 72.5% if independent. Allowed, counted as one exposure; the total leg is **not** an independent booster on that ticket. Move the total leg to a game with no other leg to keep the label.

**I. December 26 receipts.** Nine of 36 receipts carried two `KXNHLPTS` NO legs (flag `NHL_POINTS_NO_OVER_COACHING_CAP`). All 21 such legs hit that night, which says nothing about the cap: with legs at 0.90–0.93, 21 straight hits has about a 15% chance even when the prices are exact. Separately, seven late receipts took two to four game-level legs from the same game, so `independent_nhl_game_legs` is 0 on each of them; one late receipt had seven NHL game legs from seven different games.

**J. Safest-rung rule.** NO 3+ points on a first-unit star is at its wave cap. The next ticket may not take NO 2+ on the same player (tighter rung; first-unit NO 2+ ran 1.4 points under the model) nor NO 3+ on his linemate (same exposure, phi 0.18). It takes an eligible leg from another team group, or no NHL player leg.

**K. Dabble slip.** Candidate NHL legs for a 16-leg slip:

| Leg | Role row | Tier |
|---|---|---|
| Star winger, shots "more" | PP1, fresh, in last unit | `ELIGIBLE_FIRST_UNIT_LOCKED` |
| Same class, but scratched from the unit last game | PP1, `OUT_OF_LAST_UNIT` | `VETO_SHADOW` (`MORE_WITHOUT_ROLE_LOCK`) |
| First-unit defenceman, points "less" | PP1 | `VETO_SHADOW` (`LESS_ON_FIRST_UNIT`) |
| Fourth-line forward, points "less" | noPP, 20 prior games | `ELIGIBLE_OFF_FIRST_UNIT` |
| Call-up, assists "less" | 3 prior games | `VETO_SHADOW` (`LESS_ON_UNKNOWN_ROLE`) |
| Any skater, goals "less" | — | `BLOCK_STANDING_ORDER` |

A slip of 15 legs fails the audit (`NOT_16_LEGS`). Points "more" on one Rangers skater with points "less" on another Rangers skater in the same game fails it (`OPPOSITE_DIRECTION_TEAM_PAIR`).

**L. Tonight's tracked NHL player legs (6:08 AM capture).** 108 legs: 64 `WIDE_QUOTE` (37 of them would pass 0.85 on `p_use`; re-check nearer the start), 26 `BELOW_FLOOR`, 3 `BLOCK_NO_PROT`, 10 `ELIGIBLE_FIRST_UNIT`, 4 `ELIGIBLE_PRICE_ONLY`, 1 `ELIGIBLE_OFF_FIRST_UNIT`. Six pass the 0.90 floor. Most feature rows are 10–17 days old, so the role flags tonight are mostly `STALE_OR_THIN` and the price carries the decision.

## 7. Prototype

File: `research/claude_architect/reports/CLA-337_scripts/cla337_pp1_rules.py` (489 lines, standard library only, reads JSONL and JSON, opens no database, calls no API).

| Function | Purpose |
|---|---|
| `series_of`, `is_prot_series` | Series-based Protected test (suffix only) |
| `parse_ticker`, `split_matchup` | Series, date token, game, team, rung; `None` for a non-NHL ticker |
| `pp_class`, `role_state` | Class, flags, the two role locks |
| `kalshi_leg_rule` | Tier, `p_use`, reasons for one leg |
| `scoring_signs` | Direction of each leg per team |
| `ticket_audit` | The four ticket flags, same-game blocks, independent game legs |
| `wave_audit` | Dollars per game group and per leg against the cap |
| `dabble_leg_rule`, `dabble_slip_audit` | Dabble tiers and the 16-leg audit |
| `postmortem` | Miss classes for graded legs |

Parameters are one dictionary `P`: `pp1_share_min 0.45`, `pp1_rank_max 5`, `pp2_share_min 0.15`, `min_prior_games 5`, `star_share 0.75`, `role_delta 0.25`, `stale_days 4.0`, `off_pp_p1u_max 0.05`, `tight_width 0.05`, `min_bid 0.30`, `floor_85 0.85`, `floor_90 0.90`, `pp1_tail_cap 0.93`, `max_points_no_per_ticket 1`, `max_player_legs_per_team_group 1`, `wave_cap_share 0.40`, `dabble_legs 16`, `dabble_model_credit_cap 0.70`.

Runs performed:

```bash
python3 research/claude_architect/reports/CLA-337_scripts/cla337_pp1_rules.py --selftest          # 29 tests, OK
python3 research/claude_architect/reports/CLA-337_scripts/cla337_pp1_rules.py --replay            # res_R_rule_replay.json
python3 research/claude_architect/reports/CLA-337_scripts/cla337_pp1_rules.py --slate 2026-12-27  # shadow_rules_2026-12-27.jsonl, res_S_slate_2026-12-27.json
```

Tests (`test_cla337_pp1_rules.py`, 29 cases): ticker parsing including both Protas codes; class boundaries at 0.45 and 0.15 and at five prior games; both role locks; every leg tier; the width boundary (0.70 − 0.65 must count as 5c despite float error); scoring signs for player, total, team-total, spread and moneyline legs; all four ticket flags; the wave cap; Dabble tiers and the 16-leg audit; post-mortem classes.

The prototype is not wired into any placer, gate, pool builder or Dabble builder.

## 8. Shadow-output schema `cla337.rules.v1`

One JSON object per line. Tonight's file: `CLA-337_scripts/shadow_rules_2026-12-27.jsonl` (141 rows).

**`row_type: "leg"`**

| Field | Type | Meaning |
|---|---|---|
| `schema_version` | string | `cla337.rules.v1` |
| `venue` | string | `kalshi` or `dabble` |
| `slate_date` | date | Slate |
| `ticker`, `side` | string | Kalshi leg (Dabble: `stat`, `side` of more/less) |
| `kind`, `series` | string | `player`, `total`, `spread`, `team_total`, `moneyline`; series name |
| `team`, `team_group`, `game_group` | string | Exposure keys |
| `player_name`, `rung` | string, int | Player and rung |
| `ask`, `mid`, `width` | number | Pre-start quote |
| `p_use` | number or null | Probability the ticket may credit |
| `meets_85`, `meets_90` | bool | Against the two floors |
| `pp_class`, `pp_share_l10`, `p_first_unit_tonight`, `feature_age_days`, `proj_pp1` | mixed | As-of role inputs |
| `role_flags` | list | `STAR_SHARE`, `ROLE_UP`, `ROLE_DOWN`, `OUT_OF_LAST_UNIT`, `STALE_OR_THIN` |
| `locked_on_first_unit`, `locked_off_power_play` | bool | Role locks |
| `tier` | string | One of the tiers in R2, R3 and R7 |
| `reasons` | list | Veto and note codes |
| `model_only_forbidden` | bool | Always true for player legs |
| `action`, `applied`, `max_stake_change_usd` | string, bool, number | Always `LOG_ONLY`, `false`, `0` |
| `result` | null, 0 or 1 | Null until the date is opened for grading |

**`row_type: "ticket"`**: `ticket_id`, `stake_usd`, `n_legs`, `n_nhl_legs`, `n_nhl_player_legs`, `n_nhl_points_no`, `yes_player_without_prot`, `nhl_game_groups`, `same_game_blocks`, `opposite_direction_pairs` (each with `kind` of `player_vs_player`, `player_vs_game` or `game_vs_game`), `independent_nhl_game_legs`, `violations`, `action`, `applied`, `max_stake_change_usd`.

**`row_type: "wave_group"`**: `group`, `tickets`, `unique_legs`, `stake_usd`, `share_of_wave_stake`, `over_cap`, `cap_share`, `replacement_rule`, `action`, `applied`.

**`row_type: "dabble_slip"`**: `n_legs`, `violations`, `action`, `applied`.

**Post-mortem (added at grading time)**: `postmortem_class` in `HIT`, `MISS_LOW_TEAM_PP_TIME`, `MISS_OUT_OF_UNIT_TONIGHT`, `MISS_DEPLOYMENT_SHORTFALL`, `MISS_VARIANCE`, `MISS_UNIT_BLOWUP`, `MISS_ROLE_UP_TONIGHT`, `MISS_TEAM_SCORED_4_PLUS`; plus `realized_pp_share`, `team_pp_seconds`, `unit_mates_2plus`, `team_goals`.

## 9. Pre-bet audit and post-mortem use

**Pre-bet checklist (read-only, appended to the immutable snapshot):**

1. Every NHL player leg has a `leg` row with tier, `p_use`, class, flags and feature age. A missing row is recorded, not treated as a pass.
2. No `BLOCK_NO_PROT`, `BLOCK_IN_PLAY` or `NO_QUOTE` leg on a ticket.
3. Ticket flags are listed with the offending tickers.
4. `independent_nhl_game_legs` is stated per ticket, so a booster sharing a game with another leg is not counted as independent.
5. Wave table: dollars and share per game group, `over_cap` marked, the replacement rule printed.
6. Expected misses from NHL legs per ticket: sum of `1 − p_use`, with same-direction same-game blocks counted once at the lowest `p_use`.
7. Feature freshness: share of player rows that are `STALE_OR_THIN`. Tonight almost all are.

**Post-mortem (after results are opened for that date):**

- Class each missed NO leg: `MISS_UNIT_BLOWUP` (a unit mate also had 2+ points), `MISS_ROLE_UP_TONIGHT` (realised share 0.25+ above the 10-game share), `MISS_TEAM_SCORED_4_PLUS`, otherwise `MISS_VARIANCE`.
- Class each missed "more" leg: `MISS_LOW_TEAM_PP_TIME` (team power play under 120 seconds), `MISS_OUT_OF_UNIT_TONIGHT`, `MISS_DEPLOYMENT_SHORTFALL`, otherwise `MISS_VARIANCE`.
- Per slate: tickets killed per team group and dollars lost per group. Three or more tickets dead through one team group is a concentration loss, logged separately from leg accuracy.
- Realised quantities are post-mortem fields only. None may flow back into a pre-game feature.
- Example, December 26: 21 of 21 points NO legs hit; Toffoli was flagged role-up at share 0.476 and played 0.114; Trocheck was flagged role-down at 0.63 and played 0.058. All feature rows were stale that day.

## 10. Promotion criteria

Nothing is promoted by this report. For any rule to leave shadow:

1. **Ledger first.** Record about 500 looks for CLA-337 in the multiple-testing ledger before reading any forward result.
2. **One pre-registered primary test per rule,** on dates after December 26, 2026, with the December 28 – February 25 holdout untouched until the test is frozen:

| Rule | Primary forward statistic | Cluster | Minimum sample |
|---|---|---|---|
| Team-date exposure group | Both-miss rate of same-team points or assists NO pairs minus mid-implied independence | slate date | 600 pairs, 20 dates |
| `AST_NO_ON_FIRST_UNIT` | Hit minus ask on `KXNHLAST` NO, PP1, tight pre-start quotes | game | 250 legs, 20 dates |
| `PP1_TAIL_CAP` | Hit minus ask on first-unit NO at 95c+ | game | 200 legs |
| Dabble "less" veto | Hit rate of "less" on PP1 or unknown role minus "less" on noPP or PP2, matched on anchor band | slate date | 150 legs each side |
| Dabble model credit cap | Hit minus model at model p ≥ 0.75 with no anchor | slate date | 150 legs |
| 80–85c NO band (lead) | Hit minus ask on NHL player NO legs with ask 0.80–0.85, tight pre-start quotes | slate date | 400 legs, 20 dates |
| Wave cap | Not a statistical test: policy. Report dollars lost to concentration per slate with and without the cap | — | 20 slates |

3. **Bar.** Forward cluster-robust t of 3.0 or more, same sign in both chronological halves, Brier no worse than the mid on the same legs.
4. **Paper test** on single contracts before any ticket use.
5. **Blaine's approval** after he has seen the forward numbers.
6. **Kill rule.** A shadow veto whose forward gap has the wrong sign after its minimum sample is withdrawn and stays in the ledger as a failed look.

The code fix in R1 is a defect report, not a research promotion. It still needs Blaine's go-ahead because it touches live gate code.

## 11. Verified, not verified, limits

**Verified here [V]:** the venue facts in 4.1; every table in 4.2–4.10; the standing-order lines quoted; the four code locations in R1 (checked by line number today); the prototype runs and the 29 tests; tonight's receipt counts and dollars.

**Taken from earlier reports, not re-run [P]:** empty books hit 34% (CLA-306); quotes 5c or wider are unreliable (CLA-125); tickets with two or more expected misses returned nothing (CLA-299); small tickets fill at the product of asks (CLA-311).

**Not verified:**

- Whether the November 28 one-per-parlay cap on NHL points NO was later lifted by Blaine. The rule set assumes it stands.
- Whether Kalshi prices same-team NHL legs with a correlation haircut at quote time. If it does, the same-direction block already costs multiplier.
- How Dabble pays slips with misses. The slip arithmetic in R7 assumes all 16 must hit.
- The first-unit points edge against spread prices (never joined to quotes).
- Any result from December 27 onward.

**Limits.**

- Real-leg evidence covers 15 slate dates (December 3–26). Date clustering leaves about 14 degrees of freedom; late-December slates ran hot for every NO leg and distort tier comparisons (4.10).
- Production pmfs end December 17. Features for many teams were 10–17 days old on December 27.
- The 0.93 tail cap rests on 40 legs. The assists veto rests on 57 legs on 6 dates.
- Dabble cells are small (23–88 legs) and "unknown role" is mostly an early-season coverage gap.
- The role-lock tiers are a preference order with no demonstrated accuracy gain.
- The 40% wave cap and the 0.30 expected-miss budget are policy numbers, not estimates.

## 12. Files

All under `research/claude_architect/reports/CLA-337_scripts/` unless a full path is given. No other file in the repository was created or changed.

| File | Content |
|---|---|
| `cla337_pp1_rules.py` | Prototype rule engine, replay and slate writer |
| `test_cla337_pp1_rules.py` | 29 unit tests |
| `a1_box_panels.py` → `res_A1_box_panels.json`, `pmf_legs.jsonl` | Base rates, production calibration, walk-forward offsets, role stability, dependence |
| `a2_real_legs.py` → `res_A2_real_legs.json` | Real Kalshi legs by class and ask band, walk-forward against the mid, pairs, tickets, unit labels, Dabble |
| `a4_game_level.py` → `res_A4_game_level.json` | Team-game base rates, skater against team events, blowouts by PP context, December 26 post-mortem |
| `a5_checks.py` → `res_A5_checks.json` | Per-date table, edge cut points, December 27 placement facts, top team groups |
| `a6_examples.py` → `res_A6_examples.json` | Rows behind the worked examples, December 26 receipt audit |
| `res_R_rule_replay.json` | Tier replay on 2,166 graded tracked legs |
| `shadow_rules_2026-12-27.jsonl`, `res_S_slate_2026-12-27.json` | Sealed shadow rows and wave table for December 27 (results null) |
| `a7_band_halves.py` → `res_A7_band_halves.json` | Half-split of the 80–85c and 85c+ ask bands |
| `a3_probe_tickets.py`, `probe.py`, `show.py`, `show2.py` | Printers |

Code and documents cited: `research/live_snipe/preplacement_gate.py:380`, `:943`; `research/live_snipe/fast_parlay_placer.py:189`, `:364`; `research/live_snipe/prewarm_pool.py:133`, `:267`; `BLAINE_STANDING_ORDERS.md:106`, `:201`, `:531-536`; `research/discovery/niche_micro_stats_catalog.md:74`; `research/discovery/gb145_rfq_experiments/series_table.json`; `research/claude_architect/reports/CLA-242_scripts/stage_c_shadow.jq`.
