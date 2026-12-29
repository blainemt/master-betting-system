# CLA-319 — Leg-selection rules: red-zone snap share (catalog item NFL-08)

Written 2026-12-27 (PT) by Claude Architect, worker 8. Research and shadow output only. Nothing here changes a live ticket, a Dabble slip or live model code until Blaine has seen it and said yes.

Third brief on NFL-08, after CLA-134 (walk-forward validation) and CLA-224 (implementation prototype). Scripts, extracts and shadow rows: `research/claude_architect/reports/CLA-319_scripts/`.

## 1. Summary

**Red-zone snap share gives no rule for choosing or vetoing a player leg.** On the 2026 pools where the feature can be built (weeks 9–16), no red-zone flag moves an 85%+ leg by a measurable amount: 314 NO-touchdown legs and 867 passing and receiving floors, largest |z| 1.7 across the flag-by-pool cells that hold at least 20 legs. This repeats CLA-134 and CLA-224. The flags stay as tags on the pre-bet audit and do nothing else.

What the topic does support is a set of structure rules for the legs whose outcome rides on who scores. Those rest on 2022–2026 walk-forward data and clear a 60-test correction by a wide margin.

| # | Finding | Evidence | Status |
|---|---|---|---|
| 1 | Player red-zone share, inside-5 role and the snap-share twin are tag-only | About 30 cells, largest \|z\| 1.7 at 20+ legs; section 4.2 | No rule |
| 2 | The red-zone leg actually on today's tickets is the quarterback 1+ passing-touchdown `*PROT` YES floor (26 copies on 12 of 28 tickets, asked 87–90c). Its hit rate is set by the implied team total: 86–89% at 25–29 points, 92–95% at 29+ | 2,734 team-games walk-forward, Brier 0.1627 vs 0.1692; section 4.4 | Audit note, shadow |
| 3 | Two of today's five such legs (Purdy 88c, Ward 87c) sit in a band that has hit 82% | Section 6.1 | Shown to Blaine, no action taken |
| 4 | A team that has been scoring on the ground (rushing share of touchdowns 0.45+) throws at least one touchdown less often in that pool: 85.2% vs 92.8% for pass-tilted teams, same sign in all five seasons | z 2.3 on the contrast; fails the correction; section 4.5 | Tag only |
| 5 | NO-touchdown on a pass catcher is strongly tied against his own quarterback's passing-touchdown floor (correlation −0.23) | z −20; section 4.6 | Pair block D1 |
| 6 | A passing-touchdown floor is tied against a same-game NO-Over tail total (−0.10 in the 85%+ pool, −0.17 overall) and toward its own team winning (+0.10) | z −4.3 to −12; section 4.6 | Pair block D2 |
| 7 | NO-touchdown legs lean against their own team winning (−0.07) and with a same-game NO-Over tail (+0.10); two NO-touchdown legs on one team are independent (−0.006 ± 0.010) | z −5.9, +6.6; section 4.6 | Pair rules D4, D5 |
| 8 | Today one passing-touchdown leg (Lawrence) carries 33.4% of slate dollars and another (Mendoza) 30.4% | Receipts, pre-bet; section 4.8 | Exposure cap E1 for Blaine |

Three things a reader should not take from this report:

- It does not show an edge against Kalshi prices. The only priced samples are 18 NO-touchdown legs from two December 26 games and 24 unique placed legs from December 17–25. Both hit close to their asks.
- The exact feature (snaps inside the 20 from participation data) has still never been computed. Everything on the player side uses the play-text opportunity share and the whole-game snap share from CLA-224.
- The passing-touchdown numbers use a team stand-in (the team threw at least one touchdown). A named quarterback who leaves the game early fails the leg while the stand-in still counts a hit, so the stand-in is slightly generous.

## 2. Scope, data and method

Sport: NFL only. The feature does not exist for the other five core sports, and no rule here applies to them.

| Source | Rows | Used for |
|---|---:|---|
| `CLA-134_scripts/tdpred.jsonl` | 21,258 player-games, 2022–2026 | Walk-forward anytime-touchdown probability `p` (fit on earlier seasons) and outcome |
| `CLA-134_scripts/pgt.jsonl` | 37,778 player-games, 2020–2026 | Rushing and receiving touchdowns per team-game |
| `CLA-224_scripts/sn.jsonl` | 46,786 snap rows | Whole-game snap share over the last four games |
| `CLA-224_scripts/rzsnap_asof.jsonl` | 2,407 as-of rows, 2026 weeks 9–16 | Red-zone opportunity share, inside-5 count, snap-share twin |
| `CLA-313_scripts/panel.jsonl` | 65,467 rung legs, 2022–2026 | Passing and receiving floors with class base rate `p0` |
| `CLA-073_scripts/nfl.jsonl` | 1,367 games, 2022–2026 | Closing spread and total, final score |
| `CLA-224_scripts/td_quotes_joined.jsonl` | 527 `KXNFLTD` markets | Quote snapshot of December 26, 18:25 UTC |
| `research/loss_autopsy/legs_all.jsonl` | 59 placed `KXNFLTD` ticket-legs | Placed-leg record, December 17–25 |
| `data/real_bets/2026-12-27_*.json` | 28 receipts, $80.88 | Today's tickets, pre-bet fields only |
| `CLA-055_scripts/legs_graded.jsonl` | 40 NFL Dabble legs | Dabble record |

Method notes:

- Every feature uses games strictly before the target game. The touchdown baseline and the passing-touchdown band table are fit on seasons before the test season.
- Standard errors are clustered by season-week (104 clusters) unless a table says by game.
- Dependence is measured as the correlation of standardised residuals, `(outcome − predicted) / sqrt(predicted × (1 − predicted))`. This separates dependence from any miscalibration of the baseline.
- Tail-total base rates (the share of games finishing under close + k) are full-sample means for 2022–2026. They are used only to standardise, not to predict.
- Results for games from December 27 onward were not opened. Shadow rows for today's tickets are ungraded.
- Tooling: `python3` was refused in this runner. All numbers come from inline `jq`. The Python port in the scripts folder has not been executed.

**A correction to carry forward.** The outcome field `y` in `tdpred.jsonl` is a touchdown count (0 to 5), not a yes/no flag. My first pass treated it as yes/no and produced wrong correlations and hit rates. Every number below comes from the re-run with `y >= 1`.

## 3. Definitions

| Term | Definition |
|---|---|
| `rz_conc` | Player's shrunk share of team red-zone carries and targets divided by his share of all carries and targets, last six covered games (CLA-224) |
| `RZ_HEAVY` | `rz_conc >= 1.25` and at least 3 red-zone opportunities in the window |
| `RZ_LIGHT` | `rz_conc <= 0.8` |
| `I5_ROLE` | At least 2 opportunities inside the 5 in the window |
| `sn4` | Mean offensive snap share over the player's last four games |
| `TWIN_HI`, `TWIN_LO` | `rz_snap_est = sn4 × sqrt(rz_conc)` at 0.6 or more, or under 0.3 |
| NO pool | Player-games with baseline touchdown probability at most 0.15, so a NO 1+ touchdown leg is predicted at 85% or better |
| Implied team total | `(closing total + team spread) / 2`, spread positive when the team is favoured |
| Band | Implied team total in 2-point steps from 13; the top band is 29 and over |
| `rsh` | Rushing share of the team's offensive touchdowns over its last eight games, shrunk to 0.4: `(rush TDs + 3.2) / (rush TDs + pass TDs + 8)` |
| `p8` | Share of the team's last eight games with at least one passing touchdown |
| `RZ_RUN_TILT`, `RZ_PASS_TILT` | `rsh >= 0.45`, `rsh < 0.35` (the 10th, 50th and 90th percentiles of `rsh` are 0.27, 0.39, 0.51) |
| Passing-touchdown pool | Team-games whose band rate in earlier seasons is 85% or more (in practice implied total 25+) |

`rsh` is a scoring-based stand-in for red-zone run share. On the 120 team-games of 2026 where both exist, it correlates 0.52 with the play-text run share inside the 20 and 0.42 inside the 10.

## 4. Evidence

### 4.1 What snap share and the baseline say about touchdowns

Share of player-games with at least one touchdown, by snap-share band, 2023–2026 (14,492 running back, receiver and tight end games with snap history):

| `sn4` | RB games | RB scored | Baseline said | WR/TE games | WR/TE scored | Baseline said |
|---|---:|---:|---:|---:|---:|---:|
| under 25% | 1,123 | 12.4% | 14.0% | 529 | 11.2% | 14.3% |
| 25–45% | 1,334 | 23.8% | 21.3% | 1,527 | 11.5% | 15.6% |
| 45–65% | 1,293 | 39.4% | 36.1% | 2,679 | 18.6% | 18.8% |
| 65–85% | 731 | 47.9% | 48.7% | 3,483 | 26.7% | 24.0% |
| 85%+ | 75 | 50.7% | 54.7% | 1,718 | 31.4% | 28.5% |

Baseline Brier on these rows is 0.1698. The NO pool hit 89.6% against 87.5% predicted over 2022–2026 (5,768 legs); the tighter pool at 90%+ hit 92.8% against 90.8% (566 legs). On the 3,400 pool legs with snap history, by season from 2023: 91.6%, 88.8%, 89.1%, 86.9%. The baseline is 2 points shy on this side, and 2026 is the weakest season.

Combining the two (NO pool and `sn4` under 25%) gives 1,065 legs at 90.1% against 88.2% predicted, by season 92.2%, 87.8%, 88.0%, 93.4%. Two of four seasons sit at 88%. A snap threshold does not turn an 87% leg into a reliable 90% leg.

Right tail. Share of games with two or more touchdowns, by baseline band, 2022–2026:

| Baseline 1+ probability | RB games | RB 2+ | WR/TE games | WR/TE 2+ |
|---|---:|---:|---:|---:|
| up to 15% | 1,335 | 1.3% | 2,888 | 0.9% |
| 15–25% | 1,765 | 2.7% | 6,243 | 2.2% |
| 25–40% | 1,502 | 7.7% | 2,952 | 5.2% |
| 40–55% | 905 | 12.3% | 528 | 8.5% |
| 55%+ | 449 | 22.3% | 50 | 10.0% |

A NO 2+ touchdown leg on a lead back rated 55%+ has hit 77.7%. That is the ceiling trap the standing orders already exclude.

### 4.2 Red-zone flags as a veto or an inclusion test (2026, weeks 9–16)

Hit rate minus predicted, in points, with game-clustered standard errors.

| Flag | NO-touchdown pool (314 legs, 79 games) | Passing and receiving floors at 85%+ (867 legs, 82 games) | Receiving floors only (461 legs) |
|---|---|---|---|
| All | 87.9% vs 87.7% (+0.2 ± 1.6) | 91.5% vs 92.8% (−1.3 ± 1.3) | 92.8% vs 93.2% (−0.4 ± 1.4) |
| `RZ_HEAVY` | n 34, +0.7 ± 5.4 | n 146, −7.3 ± 4.4 | n 49, −3.1 ± 5.0 |
| `RZ_LIGHT` | n 150, +2.0 ± 2.2 | n 360, +1.1 ± 1.6 | n 193, −0.6 ± 2.4 |
| `I5_ROLE` | n 12, +5.3 ± 8.4 | n 133, −5.2 ± 4.5 | n 57, −3.7 ± 5.8 |
| `TWIN_HI` | n 106, −6.0 ± 4.0 | n 658, −2.1 ± 1.6 | not run |
| `TWIN_LO` | n 82, +3.0 ± 2.9 | n 5 | not run |
| `sn4 >= 0.6` | n 137, −2.8 ± 3.0 | n 787, −1.3 ± 1.4 | not run |
| `sn4 < 0.3` | n 86, +2.3 ± 3.1 | n 6 | not run |

The one cell near 2 standard errors (`RZ_HEAVY` on all floors, z −1.7) comes from quarterbacks who run in the red zone: their passing-yards floors went 16 of 23. Receiving floors alone show nothing. Floors on players without the flag hit 92.8% against 92.9% (721 legs).

The 90%+ versions of both pools (45 and 665 legs) were also run and are flat: `RZ_HEAVY` floors −4.7 ± 3.6 and `TWIN_HI` floors −1.9 ± 1.4 are the largest, both at 1.3 standard errors. Cells with fewer than 20 legs (for example five `RZ_HEAVY` NO-touchdown legs that all hit) are not read at all.

Reading: no flag is a rule. A 5-point effect needs about 320 flagged legs to reach t = 3 against a known price, more than twice the largest flagged cell here, and the effect would have to exist.

### 4.3 NO-touchdown legs against prices

| Sample | Legs | Hit | Mean ask | Mean mid |
|---|---:|---:|---:|---:|
| Quote snapshot, two December 26 games, NO 1+ asked 85c+ | 18 | 94.4% | 91.9c | 91.4c |
| Same, NO 2+ | 22 | 95.5% | 95.9c | 95.3c |
| Same, NO 3+ | 8 | 100% | 98.1c | 97.5c |
| Placed legs December 17–25, unique, asked 85c+ | 24 | 91.7% | 90.1c | not stored |
| Placed legs, unique, asked under 85c | 8 | 75.0% | 74.5c | not stored |

Forty-eight quoted legs and 32 placed legs cannot separate 92% from 90%. The market looks about right. CLA-224 found the shadow touchdown model below the NO ask on all 24 legs asked 90c+ on today's slate, so the model would not have promoted any of them.

Quote structure, useful for sizing the candidate set: of 240 NO 1+ markets across 12 games, 112 were asked 85c+ and 78 at 90c+, 77 of those with a quote width of 5c or less. The ten ungraded games offer 6 to 11 such legs each, up to 6 on one team.

### 4.4 The quarterback 1+ passing-touchdown floor

This is the red-zone-dependent leg on today's tickets (`KXNFLPASSTDSPROT`, YES, 1+). Stand-in outcome: the team threw at least one touchdown. Predictor: the rate in the same implied-team-total band over earlier seasons.

Walk-forward test, 2022–2026, 2,734 team-games: hit 78.4% against 77.9% predicted; Brier 0.1627 against 0.1692 for a constant rate.

| Implied team total | Team-games | Hit | Predicted | Difference (points) | Rate used for 2026 (earlier seasons, n) |
|---|---:|---:|---:|---|---|
| under 15 | 53 | 62.3% | 57.3% | +5.0 ± 6.2 | 61.0% (59) |
| 15–17 | 165 | 66.1% | 65.1% | +0.9 ± 3.4 | 65.8% (181) |
| 17–19 | 324 | 65.4% | 66.7% | −1.3 ± 2.5 | 66.8% (340) |
| 19–21 | 483 | 73.3% | 73.1% | +0.2 ± 2.1 | 73.0% (533) |
| 21–23 | 522 | 79.3% | 78.6% | +0.7 ± 1.8 | 79.2% (595) |
| 23–25 | 517 | 82.0% | 82.0% | 0.0 ± 1.8 | 82.1% (597) |
| 25–27 | 379 | 88.1% | 86.0% | +2.1 ± 1.9 | 86.5% (502) |
| 27–29 | 182 | 88.5% | 88.7% | −0.3 ± 2.2 | 88.6% (271) |
| 29 and over | 109 | 94.5% | 91.8% | +2.8 ± 2.1 | 92.2% (180) |

The table is calibrated in every band. The pool (band rate 85%+) holds 588 team-games: hit 89.1% against 88.2%, Brier 0.0969. In that pool the team threw two or more touchdowns 59.7% of the time, so the 2+ rung is a different leg altogether.

So an 85% passing-touchdown floor needs an implied team total of 25 or more, and a 90% floor needs 29 or more. The top band's 94.5% carries a 95% interval of about ±4.3 points.

### 4.5 Does the scoring tilt move that leg?

Inside the pool (588 team-games):

| Split | Team-games | Hit | Predicted | Difference (points) |
|---|---:|---:|---:|---|
| `rsh < 0.35` (pass-tilted) | 195 | 92.8% | 88.3% | +4.6 ± 1.8 |
| `0.35 <= rsh < 0.45` | 217 | 88.9% | 88.1% | +0.8 ± 2.1 |
| `rsh >= 0.45` (run-tilted) | 176 | 85.2% | 88.2% | −3.0 ± 2.7 |
| `p8 >= 7/8` | 413 | 90.6% | 88.4% | +2.2 ± 1.3 |
| `p8 < 0.75` | 66 | 81.8% | 87.7% | −5.9 ± 4.8 |

Pass-tilted against run-tilted by season: 93.1% vs 71.4% (2022, 29 and 14 games), 97.0% vs 92.1% (2023), 91.5% vs 86.8% (2024), 90.0% vs 78.6% (2025), 94.4% vs 89.7% (2026). The gap is 7.6 points, z about 2.3, and positive in all five seasons.

Outside the pool the tilt does less: all run-tilted team-games hit 77.9% against 77.9% predicted (737); all pass-tilted 81.2% against 78.1% (934, +3.1 ± 1.2).

Two reasons not to act on it. It is one of about 60 tests in this brief and needs |z| 3.3 to survive. And the play-text red-zone run share, the feature it stands in for, points the other way on the 120 team-games of 2026 where it exists (run-heavy 79.8% on 84 games, pass-heavy 69.4% on 36). The tilt is recorded as a tag and forward-tested.

### 4.6 Dependence map for scoring legs

Correlation of standardised residuals, ± week-clustered standard error. Conditional hit rates are given where they make the size concrete.

**Touchdown outcomes between players**

| Pair | Pairs | Correlation |
|---|---:|---|
| Any two players, same team | 74,584 | −0.026 ± 0.003 |
| Two pass catchers, same team | 24,672 | −0.028 ± 0.006 |
| Pass catcher and running back, same team | 27,655 | −0.030 ± 0.005 |
| Two running backs, same team | 4,071 | −0.008 ± 0.016 |
| Two NO-pool players, same team | 7,269 | −0.006 ± 0.010 |
| Players on opposing teams | 82,781 | +0.014 ± 0.003 |
| Two NO-pool players, opposing teams | 5,664 | +0.007 ± 0.015 |

Teammates compete for the same scores, but for two low-usage players the effect is nil. The k safest NO legs on one team all hit 80.9% (k = 2), 73.0% (3), 64.7% (4) and 59.6% (5); independence at the pool's realised 89.6% per leg gives 80.2%, 71.8%, 64.3%, 57.6%.

**A NO-touchdown leg (NO pool, 5,768 legs) against other legs**

| Other leg | Correlation | NO-touchdown hit rate, split |
|---|---|---|
| Own team wins | −0.073 ± 0.012 | 86.9% when the team wins, 91.4% when it loses |
| Game stays under close + 10 | +0.108 ± 0.013 | |
| Game stays under close + 17 | +0.100 ± 0.015 | 90.7% when under, 80.4% when over |
| Game stays under close + 21 | +0.083 ± 0.017 | |
| Own quarterback's passing floor (yards or completions, 85%+) | −0.054 ± 0.015 | 87.6% when it hits, 92.8% when it misses |
| The same player's receiving floor | −0.028 ± 0.016 | 91.3% vs 93.8% |
| Another receiver's floor, same team | −0.007 ± 0.009 | 89.4% vs 89.7% |
| Team throws at least one touchdown, leg on a pass catcher | −0.234 ± 0.012 | 84.3% vs 99.5% |
| Team throws at least one touchdown, leg on a running back | −0.023 ± 0.024 | 89.5% vs 90.5% |

**A quarterback passing-touchdown floor (team stand-in) against other legs**

| Other leg | Correlation | Floor hit rate, split (pool) |
|---|---|---|
| Own team wins | +0.111 ± 0.020 (all), +0.099 ± 0.041 (pool) | 90.9% when the team wins, 84.3% when it loses |
| Game stays under close + 10 | −0.218 ± 0.013 (all) | |
| Game stays under close + 17 | −0.168 ± 0.014 (all), −0.104 ± 0.024 (pool) | 87.9% when under, 98.5% when over |
| Opposing quarterback's floor | +0.066 ± 0.027 | both hit 62.7% vs 60.4% product (1,367 games) |

What each pair does to a ticket. For two legs at probabilities `p1` and `p2` with correlation `r`, the chance both hit is `p1 × p2 + r × sqrt(p1 q1 p2 q2)`. Relative to the plain product, at 90c legs:

| Pair | Change in the chance both hit |
|---|---|
| D1: pass-catcher NO-touchdown with own quarterback's passing-touchdown floor | 81.0% → 78.9% (−2.6% relative) |
| D2: passing-touchdown floor with same-game NO-Over tail | 81.0% → 80.1% (−1.2%) |
| D5: NO-touchdown with own team's winning-side YES at 80c | 72.0% → 71.1% (−1.2%) |
| D3: both quarterbacks' passing-touchdown floors in one game | 81.0% → 81.6% (+0.7%) |
| D4: NO-touchdown with same-game NO-Over tail | 81.0% → 81.9% (+1.1%) |

Negative pairs lower the ticket's hit rate. Positive pairs raise it slightly but make the legs fail together, which matters when the same pair sits on many tickets. I did not measure how the Kalshi maker prices either kind.

### 4.7 Dabble record

The graded Dabble table holds 40 NFL legs, 32 of them touchdown legs from one November 1 slip: anytime touchdown "less" 9 of 10 (model 91.9%), rushing touchdown "less" 5 of 6 (model 91.3%), anytime touchdown "more" 10 of 16 (model 55.3%). The sample cannot support a Dabble-specific number. The Dabble rules in section 5.6 rest on the 2022–2026 tables above.

### 4.8 Real tickets

**December 17–25.** 59 `KXNFLTD` ticket-legs with a stored ask on 19 tickets (the ledger holds 61; two have no ask), all NO, 32 unique legs. One 45-leg ticket on December 21 carried 14 distinct touchdown legs from a single game and missed 2 of them; another carried 8. The ledger marks that 14-leg ticket as entered in-game, and CLA-224 found 12 of the first 30 placed legs were entered in-game, so these asks are not all pre-game prices.

**December 27 (pre-bet fields only).** 28 tickets, $80.88 staked; 20 tickets ($53.91) carry NFL legs. No `KXNFLTD` leg is on any ticket. The scoring legs are:

| Leg | Ask | Tickets | Dollars | Share of slate dollars |
|---|---:|---:|---:|---:|
| Lawrence (JAC) 1+ passing TD, `*PROT` YES | 90c | 9 | $27.01 | 33.4% |
| Mendoza (LV) 1+ passing TD, `*PROT` YES | 90c | 8 | $24.59 | 30.4% |
| Purdy (SF) 1+ passing TD, `*PROT` YES | 88c | 4 | $9.81 | 12.1% |
| Prescott (DAL) 1+ passing TD, `*PROT` YES | 90c | 3 | $7.39 | 9.1% |
| Ward (TEN) 1+ passing TD, `*PROT` YES | 87c | 2 | $4.97 | 6.1% |
| JAC–DAL NO Over 75 | 90c | 6 | $14.64 | 18.1% |
| DAL team total 15+, YES | 90c | 4 | $9.66 | 11.9% |
| NO on DAL −11 | 90c | 10 | $29.36 | 36.3% |

None of the five passing-touchdown legs has a stored model probability. They went on at the ask.

The tagger (section 7) found, across the 28 tickets: 197 NFL legs; no D1, D2 or D4 pair; five tickets holding both quarterbacks of one game (D3); at most 3 scoring legs from one game on a ticket; 12 tickets holding a passing-touchdown leg with at least one audit note; two legs over a 25% share of slate dollars.

### 4.9 Ledger of looks in this brief

About 125 statistics were computed, of which roughly 60 are tests of a difference from zero: 30 flag-by-pool cells, 9 baseline-residual splits by spread and total, 12 tilt and form cells on the passing-touchdown floor, 3 fidelity checks, and the rest dependence estimates. At 60 tests the bar is |z| 3.3.

- Clear the bar: every dependence estimate in section 4.6 except the opposing-quarterback pair (z 2.5) and the same-player floor pair (z −1.8).
- Fail the bar: every selection cell, including the scoring tilt (z 2.3) and `RZ_HEAVY` on floors (z −1.7).
- Two baseline-residual cells look large and are not findings: NO-touchdown legs in games with a closing total of 48+ ran +5.0 ± 1.0 points over the baseline, and on teams favoured by more than 7 ran +6.1 ± 1.7. The pool as a whole runs +2.0 over the same baseline and no price is attached, so these say the unpriced baseline is off, not that the market is.

Add these to the multiple-testing ledger as 60 looks, 0 promotions.

## 5. Rule set `cla319.v1` (shadow only)

Every rule below is a tag or a proposal. "Block" means the tagger marks the pair; it does not stop a ticket.

### 5.1 The topic: player red-zone share

- **T1.** `RZ_HEAVY`, `RZ_LIGHT`, `I5_ROLE`, `TWIN_HI`, `TWIN_LO` are written on every NFL player leg and change nothing: not the leg's probability, not its eligibility, not its rank.
- **T2.** The leg probability stays the market mid (or the stricter of mid and calibrated model where that is already the rule). No red-zone input may raise it.
- **T3.** Re-open T1 only with the exact participation tier computed for 2023–2025 and a pre-registered single test per pool.

### 5.2 Quarterback 1+ passing-touchdown `*PROT` YES floor

- **P1 (inclusion threshold, audit).** Record the implied-team-total band rate beside the ask. Band under 85% (implied total under 25) writes `R3_BAND_UNDER_85`. For a ticket built to a 90% floor, the matching threshold is an implied total of 29 or more.
- **P2.** Ask more than 3 points above the band rate writes `R3_ASK_ABOVE_BAND`.
- **P3.** `rsh >= 0.45` writes `R3_RUN_TILT`; `p8 < 0.75` writes `R3_PASS_TD_GAPS`. Tags only.
- **P4.** The 1+ rung is the only rung considered. The 2+ rung hit 59.7% in the pool.
- **P5.** Quarterback certainty follows CLA-313: no passing-touchdown floor on a quarterback whose start is in doubt.
- **P6.** `*PROT` stays mandatory. Earlier briefs put `*PROT` YES legs under 96c several points below their ask; P1 does not offset that.

### 5.3 Touchdown legs (`KXNFLTD`)

- **N0 (status).** YES touchdown legs never reach the price floor and have no `*PROT` series in the snapshot, so they are ineligible. NO touchdown legs are player NO legs. As I read the standing construction (YES winning sides, `*PROT` YES floors, vetted tail-total boosters), they are not in the allowed set, and today's tickets carry none. Keeping them off is the default; reopening them is Blaine's call.
- **N1 (if reopened, 1+ rung).** All of: NO mid 90c or more; quote width 5c or less; NO bid 30c or more; the player's `sn4` under 25% or baseline touchdown probability at most 0.10; pre-game entry only. Expected hit rate on this evidence is the mid, about 90–92%.
- **N2 (2+ rung).** Never on a player whose baseline 1+ probability is 40% or more (2+ touchdowns in 12–22% of games for backs). Under the standing orders this rung is a player NO ceiling and stays off regardless.
- **N3 (rung rule).** If the safer NO rung on a player (2+) is at its exposure cap, do not drop to his 1+ rung. Switch to another player.

### 5.4 Independence requirements

| Rule | Pair on one ticket | Measured | Treatment |
|---|---|---|---|
| D1 | Pass-catcher NO-touchdown with own quarterback's passing-touchdown floor | −0.234 | Block |
| D2 | Passing-touchdown floor with same-game NO-Over tail total | −0.104 pool, −0.168 all | Block; a NO-Over booster must come from a game with no passing-touchdown floor on the ticket |
| D3 | Both quarterbacks' passing-touchdown floors in one game | +0.066 | Allow; count the game once toward the cluster cap |
| D4 | NO-touchdown with same-game NO-Over tail total | +0.100 | Allow; the tail total is not an independent booster on that ticket |
| D5 | NO-touchdown with a winning-side YES on the player's own team | −0.073 | Block; a NO-touchdown leg belongs on the side the ticket is not backing, or in a game the ticket does not back |
| D6 | NO-touchdown with own quarterback's yardage or completions floor | −0.054 | Block when a substitute leg exists |
| D7 | Two NO-touchdown legs, same team or opposing teams | −0.006, +0.007 | Independent; no dependence cap needed |
| D8 | Passing-touchdown floor with own team's winning-side YES | +0.10 | Allow; same cluster |

"Independent booster" in the standing orders therefore means, for these legs: a tail-total booster may not share a game with a passing-touchdown floor (D2) and adds no independence when it shares a game with NO-touchdown legs (D4).

### 5.5 Exposure caps in dollars (variance policy; needs Blaine's decision)

These limit how much one event can cost. They are not edge claims.

- **E1.** One passing-touchdown leg on at most 25% of slate dollars. On today's $80.88 that is $20.22.
- **E2.** At most 3 scoring legs from one game on a ticket (passing-touchdown floors, touchdown legs, game total, team total, spread). Today's maximum was 3.
- **E3.** If NO-touchdown legs are reopened: at most 2 per team and 4 per game on a ticket, and one ticket per slate for each such leg (the existing rule for NO legs).
- **E4.** When a leg is at its cap, replace it with a different player or game. Never a tighter rung on the same player.

### 5.6 By product

| Product | Rules that bind |
|---|---|
| Kalshi 100x | At most 1 passing-touchdown floor per game and 2 per ticket; D1, D2, D5 blocks |
| Kalshi 250x | At most 3 passing-touchdown floors per ticket, each from a band of 85%+; D1, D2, D5 blocks |
| Kalshi 500x and 1000x | At most 4 per ticket; E1 applies across the whole ladder, since the same leg repeated on every rung is one bet on one event |
| All Kalshi tickets | Protected Picks on; `*PROT` on every YES player prop; no NCAAB legs |
| Dabble, exactly 16 legs | No anytime-touchdown "more" leg (a 55% leg takes a 16-leg slip of 90% legs from 18.5% to 11.3%); touchdown "less" legs only for players with `sn4` under 25% and baseline at most 0.15 (90.1% on 1,065 legs); at most 2 per team; never with a same-team quarterback passing-touchdown "more" leg (D1); a passing-touchdown "more" leg only from an implied team total of 29+ |

### 5.7 Standing rules restated (not changed here)

Core six sports only. Protected Picks on every Kalshi parlay. `*PROT` mandatory on YES player props. Dabble slips exactly 16 legs. Capped safer rung means a different player. True hit probability and calibration before quote value. Dollars, never units.

## 6. Worked examples (pre-bet information only)

### 6.1 Today's five passing-touchdown floors through P1–P3

Team context uses games through week 15. Implied totals are the values stored by CLA-224's week-16 shadow file.

| Leg | Ask | Implied total | Band rate | Ask minus band | `rsh` | `p8` | Notes |
|---|---:|---:|---:|---:|---:|---:|---|
| Lawrence, JAC | 90c | 29.0 | 92.2% | −2.2 | 0.54 | 5 of 8 | `R3_RUN_TILT`, `R3_PASS_TD_GAPS` |
| Mendoza, LV | 90c | 27.25 | 88.6% | +1.4 | 0.29 | 7 of 8 | none |
| Prescott, DAL | 90c | 25.5 | 86.5% | +3.6 | 0.40 | 7 of 8 | `R3_ASK_ABOVE_BAND` |
| Purdy, SF | 88c | 24.75 | 82.1% | +5.9 | 0.35 | 8 of 8 | `R3_BAND_UNDER_85`, `R3_ASK_ABOVE_BAND` |
| Ward, TEN | 87c | 24.25 | 82.1% | +4.9 | 0.41 | 7 of 8 | `R3_BAND_UNDER_85`, `R3_ASK_ABOVE_BAND` |

Jacksonville has the best band and the worst tilt: 13 rushing touchdowns against 9 passing over its last eight games, and a passing touchdown in only five of them. In the pool, teams with that tilt hit 85.2% and teams with that form hit 81.8% (66 games). Neither number is strong enough to act on. Both are the reason this leg should not have been the one carrying a third of the slate.

### 6.2 The exposure cap on that leg

Lawrence's leg sits on nine tickets: the five C90 tickets ($17.20 together) and four others at about $2.45 each, $27.01 in all. E1 allows $20.22. The allocator would keep the five C90 tickets plus one more ($19.62) and give the remaining three a different leg from a different game.

### 6.3 A NO-touchdown candidate through N0–N1 and D1

Chris Godwin, Tampa Bay at Atlanta. Quote on December 26: YES 9c bid, 10c ask, so NO costs about 91c. As-of row: `sn4` 0.605, `rz_conc` 0.81 (just above the `RZ_LIGHT` cut, so no flag), baseline touchdown probability 0.150.

- N0: player NO leg, off live tickets. Stop here today.
- If reopened, N1: mid about 90.5c passes; width 1c passes; `sn4` 0.605 fails the 25% test and the baseline 0.150 fails the 0.10 test. Not eligible.
- D1: if the same ticket held Tampa Bay's quarterback at 1+ passing touchdowns, the pair would be blocked. A receiver's NO-touchdown leg hit 84.3% when his team threw a touchdown.

### 6.4 Rung choice on a capped player

Today's tickets use two rungs on three players: Kittle receiving yards 20+ (94c) and 25+ (93c), Lamb 40+ (90c) and 50+ (85c), Ward passing yards 150+ (92c) and 175+ (85c). Under E4, once Kittle 20+ reaches its cap the next ticket takes a different player's safest rung, not Kittle 25+. Same-player rungs correlate at 0.55 (CLA-313), so the second rung adds little independence and a lower hit rate.

### 6.5 A booster through D2

JAC–DAL NO Over 75 (90c) is on six tickets. Lawrence's and Prescott's passing-touchdown floors are on nine tickets between them. The tagger found no ticket holding the total with either floor, so D2 would have changed nothing today. Had they shared a ticket, the pair's chance of both hitting would fall from 81.0% to about 80.1%, and the game that beats the tail total is the game in which both quarterbacks throw touchdowns (the floor hit 98.5% in such games).

### 6.6 The tagger's output on all 28 tickets

| Item | Count |
|---|---:|
| NFL legs tagged | 197 (92 receiving floors, 37 spread NO, 26 passing-touchdown floors, 19 rushing floors, 12 passing-yards floors, 7 game-total NO, 4 team-total YES) |
| Player legs with a red-zone row | 139 of 149 |
| Leg-copies tagged `RZ_HEAVY` / `I5_ROLE` / `RZ_LIGHT` / `TWIN_HI` | 30 / 55 / 23 / 124 |
| Legs whose red-zone row is a week stale | 125 |
| Tickets with a D1, D2 or D4 pair | 0 |
| Tickets with a D3 pair | 5 (joint-probability change +0.7% to +0.9%) |
| Tickets with an audit note on a passing-touchdown leg | 12 |
| Legs over the E1 cap | 2 |
| Largest scoring cluster from one game | 3 |

## 7. Prototype

Two `jq` stages ran in this session. The programs are saved in the scripts folder; the README gives the full commands.

**Stage `s1_team_ctx`.** Input: player-game rows and the week-16 schedule rows. Output: one row per team with implied total, band, band rate, `rsh`, `p8` and flags (`team_ctx_2026w16.jsonl`, 20 teams).

**Stage `s2_tagger`.** Input: ticket receipts, team context, player red-zone rows. Output: leg, ticket and slate rows (`shadow_d27_all.jsonl`).

```
classify(leg):
    KXNFLPASSTDS*          -> QB_PASS_TD_FLOOR
    KXNFLTD, side yes      -> YES_TD
    KXNFLTD, side no       -> NO_TD_1 if the threshold is 1 else NO_TD_2PLUS
    KXNFLRSHYDS*           -> RUSH_FLOOR
    KXNFLREC*              -> REC_FLOOR
    KXNFLPASSYDS*          -> QB_YDS_FLOOR
    KXNFLTOTAL / KXNFLSPREAD / KXNFLTEAMTOTAL -> GAME_TOTAL_ / SPREAD_ / TEAM_TOTAL_ + side

team_of(game_code, player_code):
    three-letter prefix if the game code has 5+ letters and starts or ends with it
    else two-letter prefix if the game code starts or ends with it
    then alias JAC -> JAX, LAR -> LA, WSH -> WAS

team_context(team, prior_games[-8:]):            # needs at least 4 games
    rsh  = (rush_tds + 3.2) / (rush_tds + pass_tds + 8)
    p8   = games with pass_tds >= 1 / games
    band = clamp(floor((implied_total - 13) / 2), 0, 8)
    p_band = rate of pass_tds >= 1 in that band over earlier seasons

notes(leg):
    QB_PASS_TD_FLOOR: R3_BAND_UNDER_85 if p_band < 0.85
                      R3_ASK_ABOVE_BAND if ask - p_band >= 0.03
                      R3_RUN_TILT if rsh >= 0.45
                      R3_PASS_TD_GAPS if p8 < 0.75
                      R3_NO_CTX if the team has no context row
    NO_TD_*:          R2_PLAYER_NO_OFF_LIVE
    YES_TD:           R2_YES_TD_NOT_PROT

ticket(legs):
    D1 = pairs (NO_TD on a WR or TE, QB_PASS_TD_FLOOR), same team
    D2 = pairs (QB_PASS_TD_FLOOR, GAME_TOTAL_NO), same game
    D3 = pairs of QB_PASS_TD_FLOOR on opposing teams, same game
    D4 = pairs (NO_TD, GAME_TOTAL_NO), same game
    rel_joint_adj = sum over pairs of r * sqrt(q1 * q2 / (p1 * p2))
                    with r = -0.234, -0.104, +0.066, +0.100 and p = ask
    max_scoring_cluster = most scoring legs from one game

slate(tickets):
    per QB_PASS_TD_FLOOR ticker: tickets, dollars, share of slate dollars
    E1_OVER_25PCT_SLATE_DOLLARS if share > 0.25
```

Not yet in the tagger: D5 and D6 (they need the side of each spread and moneyline leg mapped to a team, which the stage does not parse), the E2 and E3 counts as flags, and the Dabble rules.

**Defects found by fixture testing, and the v2 stage.** The stage that produced today's rows (`s2_tagger.jq`, v1) was tested afterwards on synthetic tickets and has eight defects. None of them is triggered by today's 28 receipts: the corrected stage (`s2_tagger_v2.jq`) gives the same legs, pairs, notes, flags and dollar shares on them. Use v2 from here on.

| # | Defect in v1 | Effect | Shown by |
|---|---|---|---|
| 1 | A player code such as `NENHARRY1` in game `NENYJ` parses as team `NEN` | A D1 pair is missed (v2 finds it, adjustment −3.5%) | Fixture |
| 2 | A 2+ passing-touchdown rung is classed as the 1+ floor | Wrong class and band comparison | Fixture |
| 3 | A NO side on a passing-touchdown market is classed as the floor and merged into the YES slate row | Slate share overstated (60% shown, 50% correct) | Fixture |
| 4 | Ask 0.83 against band 0.80 gets no `R3_ASK_ABOVE_BAND` | Floating-point difference falls just under 0.03 | Fixture |
| 5 | A slate with zero dollars divides by zero | Stage stops | Failing expression run alone |
| 6 | A leg with no ask breaks the pair arithmetic | Stage stops | Failing expression run alone |
| 7 | The slate date is hard-coded | Wrong label on any other day | Code reading |
| 8 | A NO-touchdown leg whose player has no position row is silently left out of D1 | Possible missed pair; v2 counts these in `pairs.D1_pos_unknown` | Code reading |

`cla319_leg_rules.py` and its unittest file are a port of the two stages, written against the v2 fixtures. Python was refused in this runner, so neither file has been executed; run the tests once before relying on the port.

## 8. Shadow-output schema (`cla319.v1`)

One JSON object per line. `result` is null until graded after the holdout opens.

**Leg row** (`kind: "leg"`)

| Field | Type | Meaning |
|---|---|---|
| `schema`, `kind`, `slate` | string | `cla319.v1`, `leg`, slate date |
| `ticket`, `stake` | string, number | Ticket label and dollars |
| `ticker`, `series`, `side`, `ask` | string, string, string, number | As on the receipt |
| `leg_class` | string | From `classify` |
| `game`, `team`, `player_code`, `position` | string or null | Parsed from the ticker and the player row |
| `rz` | object or null | `status`, `snap_share_l4`, `rz_conc`, `opp_rz`, `opp_i5`, `rz_snap_share_est`, `flags[]` |
| `team_ctx` | object or null | Passing-touchdown legs only: `itt`, `p_band`, `band_gap`, `rsh`, `p8` |
| `rule_notes` | array of string | R2 and R3 notes |
| `action` | string | Always `SHADOW_TAG_ONLY` |
| `result` | null, 0 or 1 | Filled at grading |

**Ticket row** (`kind: "ticket"`): `ticket`, `stake`, `n_legs`, `n_nfl`, `class_counts{}`, `scoring_clusters[]` (`game`, `n`, `classes[]`), `max_scoring_cluster`, `pairs{D1..D4}`, `rel_joint_adj`, `flags[]`, `result`.

**Slate row** (`kind: "slate"`): `key` (ticker), `leg_class`, `team`, `ask`, `team_ctx`, `rule_notes[]`, `tickets`, `dollars`, `share_of_slate_dollars`, `flags[]`, `result`.

The v2 stage writes the same rows under schema string `cla319.v1.1`, adds `side` to slate rows (so a NO position is never merged with the YES floor) and adds `pairs.D1_pos_unknown` to ticket rows. `shadow_d27_all_v2.jsonl` is the file to grade.

## 9. Pre-bet audit and post-mortem use

Pre-bet, per slate:

1. Build team context after lines are posted and injury reports are in.
2. Run the tagger on the candidate tickets. Print the slate rows first: one line per passing-touchdown leg with ask, band rate, notes, tickets and dollars.
3. Show Blaine any leg with `R3_BAND_UNDER_85` or over the E1 share, and any ticket with a D1 or D2 pair. Nothing is blocked automatically.

Post-mortem, per graded slate:

1. Fill `result` on leg rows. Keep leg rows unique by ticker when computing hit rates; ticket copies are not extra evidence.
2. For each missed passing-touchdown floor, record the team's actual touchdown split (rushing, passing) and whether the named quarterback finished the game. That separates "team scored on the ground" from "quarterback left".
3. For each missed ticket, record whether a flagged pair missed together.
4. Append hit-minus-mid for passing-touchdown legs by note to the forward ledger in section 10.

## 10. Promotion criteria

Standing bar: forward t-statistic of 3.0 or more, single-contract paper test first, every tested version counted, one untouched holdout. Results from December 27 onward stay sealed until that review.

| Item | Forward statistic | What it would take | Honest outlook |
|---|---|---|---|
| T1 red-zone flags | Hit minus mid on flagged 85%+ legs | Exact participation tier first; then about 300 flagged legs for a 5-point effect | Not this season |
| P1 band audit | Hit minus mid on passing-touchdown legs with band under 85% | A 4-point gap needs about 700 legs; roughly 10 such legs are quoted a week | Stays an audit note; review at 300 legs |
| P3 scoring tilt | Hit rate, run-tilted minus pass-tilted, pool legs | 7.6-point gap needs about 300 legs per arm; about 2 per arm per week | Stays a tag; needs the exact red-zone run share to agree first |
| D1, D2, D5 pair blocks | Already at \|z\| 4.3 to 20 on 2022–2026 | Blaine's yes; they change which legs share a ticket, not any probability | Ready to show |
| E1–E4 caps | None; variance policy | Blaine's decision on the percentages | Ready to show |
| N1 NO-touchdown reopening | Hit minus mid on paper legs meeting N1 | 200 paper legs with hit minus mid not below −1 point | Only if Blaine wants the class back |

Kill rule for any tag: two consecutive reviews with the forward estimate on the wrong side of zero, or no path to the sample within a season.

## 11. What was verified, what was not, and limits

Verified in this session:

- Every number in sections 4 and 6 came from an inline `jq` run on the listed files. The dependence passes were run twice; the second run fixed the count-versus-flag error described in section 2.
- The saved team table reproduces the cell values (2,734 team-games, 78.4%; pool 588, 89.1%; 195 at 92.8%; 176 at 85.2%).
- The baseline Brier on the snap subset (0.1698) matches CLA-224's.
- The tagger's joint adjustments on the five D3 tickets match hand arithmetic (0.0073 and 0.0085).
- A second pass re-ran all twelve analysis programs from the saved files and found no mismatch with the numbers above; the two table rebuilds were byte-identical.
- The v2 tagger runs clean on the main, edge-case and empty-slate fixtures.

Not verified:

- The v1 tagger was not re-run on today's receipts after the fixture tests; the comparison with v2 used its stored output.
- Defects 5 and 6 in section 7 were shown by running the failing expression alone, not a full v1 stage run. Defects 7 and 8 come from reading the code.
- One pre-filter command in the scripts README (for the 2026 flag test) is reconstructed from the conversation, not copied from the command as run.

- The exact red-zone snap share. Participation parquet and compressed play-by-play are unreadable in this runner.
- The Python port and its tests. Never executed.
- How the named quarterback's leg differs from the team stand-in. Not measured; it lowers every passing-touchdown rate in this report by the share of games the starter does not finish before a touchdown is thrown.
- Implied totals for today's games are CLA-224's stored values from its shadow build, not re-fetched.
- How the Kalshi maker prices the D-pairs.

Limits:

- Player red-zone data covers eight weeks of one season. The flag tests have little power.
- `rsh` counts touchdowns, not red-zone plays. It tracks the play-text measure at r 0.52 and disagrees with it in direction on 2026.
- NO-touchdown against floors used passing and receiving floors only; the panel has no rushing floors.
- Win probability comes from the closing spread through a logistic approximation of a normal with a 13.45-point standard deviation.
- Prices exist for 48 quoted and 32 placed touchdown legs. No price series exists for passing-touchdown floors before today.

## 12. Files

All under `research/claude_architect/reports/CLA-319_scripts/`.

| File | Content |
|---|---|
| `README.md` | Commands as run, golden values, traps |
| `team_passtd_wf.jsonl` | 2,734 walk-forward team-games: implied total, band, `rsh`, `p8`, band rate, outcome |
| `team_ctx_2026w16.jsonl` | 20 teams, week-16 pre-game context |
| `shadow_d27_all.jsonl` | v1 output: 197 leg rows, 28 ticket rows, 5 slate rows for December 27, ungraded |
| `shadow_d27_all_v2.jsonl` | v2 output, same rows; the file to grade |
| `shadow_legs_`, `shadow_tickets_`, `shadow_slate_2026-12-27.jsonl` | The v1 output split by row kind |
| `s2_tagger.jq`, `s2_tagger_v2.jq` | Tagger as first run, and the corrected stage |
| other `*.jq`, `results/` | 16 further saved programs and 12 re-run outputs |
| `fixtures/` | Synthetic tickets, team and player rows, expected outputs for v1 and v2 |
| `cla319_leg_rules.py`, `test_cla319_leg_rules.py` | Unexecuted Python port and tests |
