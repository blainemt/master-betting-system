# CLA-426 — Failure-mode and post-mortem review: opponent free-throw drawing and CTG usage (NBA-10)

Claude Architect audit, written 2026-12-27 (PT). Research only: no bet, RFQ, production edit, daemon action or commit. Scope is the NBA, the only core sport this catalog row covers (`research/discovery/niche_micro_stats_catalog.md:64`). Every result used comes from a game with a PT slate date on or before **2026-12-26**. No result from the sealed Dec 27+ holdout was opened.

Scripts, extracts, tests and the shadow file are in `research/claude_architect/reports/CLA-426_scripts/`. The README there lists every program, definition (with line numbers) and check value.

## Executive summary

1. **Free throws almost never decide a placed points leg.** I split each of the 182 placed points/PRA misses that have a box score and enough history into minutes, free-throw attempts, free-throw makes, field goals and (for PRA) rebounds plus assists. The split is exact. Field goals caused 132 misses (73%) and minutes 33 (18%). Free-throw attempts caused 8 (4%) and free-throw makes 0. Par free-throw attempts alone would have flipped 29 misses, but only **4 of those 29** sat in the opponent band the feature would have flagged.
2. **The mechanism is real but small.** Against stingy opponents (allowance index under 0.95), placed players lost 0.31 ± 0.11 points of free throws versus their window. Against soft opponents (over 1.05) they gained 0.50 ± 0.16. The average missed YES floor came up 8.3 points short.
3. **No rule built on this feature would have raised ticket hit rates.** I ran eight pre-declared rules (opponent band, FT dependence, usage, foul risk, zero-FT nights, expected FT shift). Each rescues 0 to 3 of 561 tickets, and each pulls many more winning legs than losing ones (R1: 149 winners to avoid 49 misses). The only rule that improves walk-forward Brier (R1, −0.0011 ± 0.0010) does not hold up on placebo markets. Rebounds and assists show the same stingy-opponent dip, so the band is picking up opponent quality, not free throws.
4. **The Protected points shortfall is not a free-throw problem.** Protected points YES legs hit 76.3% against an 86.9% ask (152 legs, −10.6 ± 3.0 pp). Stingy minus the rest is only −1.3 ± 5.1 pp. Protected legs actually drew 4% *more* free-throw attempts than expected. Their misses were field goals (37) and minutes (14); free-throw attempts caused 1.
5. **Usage (CTG twin) does not stabilise floors.** On tracked plain points YES legs the usage slope is −0.006 ± 0.21. Low-usage floors miss no more than high-usage floors at the same ask (−2.6 vs −3.1 pp).
6. **Dec 26 forward slice** (8 games with box scores none of the earlier NBA-10 briefs had): stingy-band points YES legs went 8 of 8. The veto would have cost winners.
7. **What would actually have helped** has nothing to do with this feature. (a) Never place a feature-driven leg without 8+ games of history; 4 of the 9 single-miss tickets were October/early-November legs with none. (b) The one large loss ($24.99, 5 legs) was a bench player's 5+ points floor that missed on field goals with zero free-throw attempts.
8. **Recommendation:** keep NBA-10 at zero weight in live selection, Dabble and boosters. Add the exact cause split (section 10) to every post-mortem as a log-only tag. It answers "was it the whistle?" in one field and stops this topic from being reopened without new evidence.

---

## 1. Sources, seal and joins

| Source | Gives | Dates | Rows |
|---|---|---|---:|
| `CLA-305_scripts/ticket_legs_rung.jsonl` | every leg of 561 graded Kalshi tickets (market, side, ask, result, stake) | Sep 23 – Dec 26 | 18,202 leg instances, 10,206 NBA |
| `CLA-147_scripts/g147.jsonl` | NBA box lines with FTA, FTM, PF, TOV | Oct 20 – Dec 25 | 344 games |
| `data/raw/grading/espn_nba_*.json` | ESPN summaries for games g147 lacks | Nov 18–30, Dec 23, 25, **26** | 103 more games (447 in total) |
| `CLA-147_scripts/legs147x.jsonl` | tracked plain and *PROT NBA legs | Dec 3 – Dec 25 (17 dates) | 3,299 points legs after the quote-width filter |
| `CLA-088_scripts/legs_u.jsonl` | graded Dabble legs | Oct 21 – Dec 25 (points/PRA with features: Oct 30 – Dec 25) | 523 NBA, 68 graded points/PRA with features |

**Seal.** Every table stops at slate date 2026-12-26 (`test_cla426.py::test_seal`). Seven grading files are dated Dec 27 or later. Each was opened only far enough to read its header date and then skipped; none of their box values was parsed. No ticket leg had a ticker date token after 26DEC26. Note that the CLA-305 `ld` field is not used as the seal; the ticker date token is.

**Data checks.** In all 894 team-games the player points sum to the team score. One placed points/PRA leg-side did not resolve to a player (1 of 1,425).

**Leak control.** Every feature uses only games strictly before the slate date (`build.py:167-231`). The Dec 26 Cleaning the Glass snapshot is not used for any leg before Dec 27, because joining it backwards inflates coefficients about 2× (CLA-147). Usage comes from the as-of twin; CLA-147 found it correlates 0.965 with the CTG column.

**History gate.** A leg gets features only if the player has 8+ window games and the opponent 8+ team games (`analyze.py:52-57`). The first pass had no gate, and October legs were assigned bands from one or two games: one case file showed a "16 FTA per game" mean built from a single game. The gate removed 188 of 1,425 leg-sides from the band analysis (band NA).

## 2. Feature definitions (as implemented)

| Feature | Definition | Code |
|---|---|---|
| League rate `L` | Σ FTA / Σ FGA, all team-games before the slate | `build.py:177` |
| Opponent allowance `iD` | ((FTA allowed + 440·L) / (FGA faced + 440)) / L, all earlier games; `iD10` = last 10 | `build.py:185` |
| Own drawing `iO`, opponent drawing `iO_opp` | same, using the team's own FTA/FGA | `build.py:217-226` |
| Band | STINGY `iD < 0.95`, SOFT `iD > 1.05`, else MID; NA unless gated | `analyze.py:59` |
| `ft_share` | Σ FTM / Σ points, last 20 games | `build.py:193-214` |
| Usage twin `usg` | Σ(FGA + 0.44 FTA + TOV) / Σ team(FGA + 0.44 FTA + TOV)·min/(team min/5) | same |
| `pf36`, `zero_ft_share` | fouls per 36; share of window games with 0 FTA | same |
| `xft` | mean FTM × (iD − 1) × 0.29 (CLA-237 player pass-through) | `build.py:229` |
| Game whistle `w` | (iO_a·iD_b + iO_b·iD_a)/2; team-total `wt` = iO_team·iD_opp; spread FT edge `fte` = named team's minus the opponent's | `analyze.py` totals block |
| Cause split | value − window mean = MIN + FTA + FTM + FG (+ RA), an exact identity | `analyze.py:71` |

Cause components, where μ is the window mean per game and m the realised minutes:
- `MIN = (m − μ_min) · (μ_pts [+ μ_reb + μ_ast]) / μ_min`
- `FTA = (fta − m·μ_fta/μ_min) · q`, with `q = μ_ftm / μ_fta` (0.78 if no attempts)
- `FTM = ftm − fta · q`
- `FG = (pts − ftm) − m·(μ_pts − μ_ftm)/μ_min`
- `RA = (reb + ast) − m·(μ_reb + μ_ast)/μ_min` (PRA only)

`test_cla426.py::test_decomposition_identity` checks that the components sum to value − mean on every shadow row.

## 3. Ticket failure anatomy (561 tickets, Sep 23 – Dec 26)

| Item | Count |
|---|---:|
| Tickets / won | 561 / 10 |
| Tickets with at least one NBA points or PRA leg / won | 325 / 5 |
| Lost tickets where **every** miss was a points/PRA leg | 13 ($50.97 staked) |
| Lost tickets with exactly one miss, a points/PRA leg | 9 |
| Points/PRA leg instances / misses | 2,405 / 381 |

The 325 tickets carried a median of 6 misses, with a long tail to 15. A leg-level rule can only flip a ticket where it removes *every* miss, so the 9 single-miss tickets are the real target. All nine:

| Date | Stake | Legs | Missed leg | Band | Cause |
|---|---:|---:|---|---|---|
| Oct 31 | $1.39 | 12 | A. Thompson PTS 10+ YES (89c) | NA (no history) | — |
| Oct 31 | $1.38 | 19 | P. Achiuwa PTS 10+ YES (70c) | NA | — |
| Oct 31 | $1.38 | 21 | P. Achiuwa PTS 10+ YES (70c) | NA | — |
| Nov 4 | $2.90 | 10 | K. Knueppel PRA 15+ YES (74c) | NA | — |
| Dec 1 | $1.01 | 6 | B. Adebayo PTS 10+ YES (92c) | MID | FG −11.5 (FTA −1.2) |
| Dec 1 | $1.01 | 6 | A. Dosunmu PTS 10+ YES (91c) | SOFT | FG −13.3 (FTA −1.4) |
| Dec 16 | $2.50 | 19 | N. Marshall PTS 15+ NO (87c) | SOFT | FG +7.0 (FTA +3.8; 24 points, 19 without the FT surplus, still over) |
| Dec 25 | **$24.99** | 5 | B. Stirtz PTS 5+ YES (80c) | MID | FG −5.8 (0 FTA, 18 minutes) |
| Dec 25 | $1.50 | 19 | B. Stirtz PTS*PROT* 5+ YES (80c) | MID | same leg |

**No single-miss ticket was lost to free throws.** Across all 13 tickets whose every miss was a points/PRA leg, the 31 misses are 26 with no gated history and 5 field-goal misses. None was free-throw decisive.

## 4. Failure causes on all placed points/PRA misses

Unique leg-sides, both sides, plain and Protected; 182 misses had a box line and gated features.

| Cause | Misses | Share |
|---|---:|---:|
| FIELD_GOALS | 132 | 72.5% |
| MINUTES | 33 | 18.1% |
| REB_AST (PRA only) | 9 | 4.9% |
| FT_ATTEMPTS | 8 | 4.4% |
| FT_MAKES | 0 | 0% |
| (no box or no gated history) | 50 | — |

By side and band (misses):

| | FG | MIN | REB_AST | FTA |
|---|---:|---:|---:|---:|
| YES · STINGY | 24 | 14 | 6 | 0 |
| YES · MID | 38 | 11 | 2 | 1 |
| YES · SOFT | 11 | 4 | 0 | 1 |
| NO · STINGY | 13 | 2 | 0 | 2 |
| NO · MID | 33 | 0 | 1 | 3 |
| NO · SOFT | 13 | 2 | 0 | 1 |

YES floors against stingy opponents never missed mainly on free-throw attempts. They missed on shooting and minutes, which is the opponent-quality signature, not the whistle.

**Free-throw-decisive misses** (par attempts would have flipped the leg): 29 of 182 (16%; 58 ticket instances). By side and band: YES·STINGY 2, YES·MID 7, YES·SOFT 2, NO·SOFT 2, NO·MID 11, NO·STINGY 5. Only the YES·STINGY and NO·SOFT cells are ones the feature would have flagged: **4 of 29**. The rest were ordinary free-throw variance against neutral or wrong-direction opponents.

**Mean components** (points):

| Group | n | MIN | FTA | FTM | FG | Total |
|---|---:|---:|---:|---:|---:|---:|
| YES hit | 435 | +0.74 | +0.11 | +0.04 | +1.12 | +2.01 |
| YES miss | 112 | −2.11 | −0.68 | −0.06 | −5.45 | −8.30 |
| NO hit | 551 | +0.15 | −0.16 | −0.05 | −1.07 | −1.13 |
| NO miss | 70 | +1.66 | +1.32 | +0.38 | +8.07 | +11.42 |

Free-throw attempts account for 8% of the average YES shortfall and 12% of the average NO overshoot. Field goals account for about two thirds of both.

**Mechanism on placed players** (realised FTA component, points): STINGY −0.31 ± 0.11 (351), MID −0.09 ± 0.09 (551), SOFT +0.50 ± 0.16 (266). This matches CLA-237's 0.15/0.34 and CLA-147's team-level pass-through. The effect exists, but at 0.8 points from soft to stingy it sits far inside the 6–8 point SD of a scorer's night.

## 5. Real-leg calibration by band (placed, unique, priced, gated)

Hit rate vs median ask; residual = mean(hit − ask) ± date-clustered SE.

| Class | All | STINGY | MID | SOFT |
|---|---|---|---|---|
| PTS YES | 280: 82.5% vs 82.2 (+0.3 ± 2.1) | 71: 83.1 vs 84.0 (−0.9 ± 3.9) | 77: 81.8 vs 84.7 (−2.9 ± 5.4) | 65: 83.1 vs 84.1 (−1.1 ± 4.4) |
| PTS NO | 555: 88.5 vs 87.6 (+0.9 ± 1.2) | 155: 91.0 vs 88.2 (+2.8 ± 2.5) | 254: 87.4 vs 87.4 (0.0 ± 1.5) | 130: 87.7 vs 87.8 (−0.1 ± 2.9) |
| PTS*PROT* YES | 152: 76.3 vs 86.9 (**−10.6 ± 3.0**) | 47: 74.5 vs 85.9 (−11.4 ± 4.8) | 74: 74.3 vs 86.8 (−12.5 ± 6.4) | 31: 83.9 vs 88.5 (−4.7 ± 9.2) |
| PRA YES | 31: 64.5 vs 82.0 (−17.5 ± 5.2) | 9: 44.4 vs 82.5 | 13: 69.2 vs 81.2 | 7: 85.7 vs 85.0 |
| PRA*PROT* YES | 37: 83.8 vs 87.2 (−3.5 ± 11.7) | 14: 71.4 vs 87.7 | 17: 88.2 vs 87.1 | 6: 100 vs 86.7 |
| PRA NO | 46: 87.0 vs 80.4 | 18: 100 vs 80.8 | 22: 81.8 vs 80.1 | 5 |

Plain points legs are calibrated to the ask in every band. The large residuals are the Protected and PRA YES classes, and section 7 shows they are not band-specific.

**85c+ and 90c+ YES floors** (the brief's target region):

| Region | n | Hit | Ask | STINGY hit | MID hit | SOFT hit | FT-decisive misses |
|---|---:|---:|---:|---|---|---|---:|
| Plain YES ≥ 85c | 170 | 87.1% | 89.7 | 37/44 | 45/53 | 44/49 | 2 |
| *PROT* YES ≥ 85c | 137 | 81.8% | 89.5 | 31/40 | 54/67 | 27/30 | 2 |
| Plain YES ≥ 90c | 91 | 87.9% | 92.1 | 23/26 | 24/28 | 24/27 | 2 |
| *PROT* YES ≥ 90c | 63 | 84.1% | 92.7 | 15/18 | 25/29 | 13/16 | 2 |
| NO ≥ 85c | 444 | 89.4% | 90.3 | 123/134 | 179/201 | 85/97 | 10 |
| NO ≥ 90c | 258 | 92.6% | 92.7 | 69/72 | 112/123 | 52/56 | 7 |

In the 85c+ region the bands differ by a few legs, and free throws decided 2 to 10 misses per class.

## 6. Two-sided counterfactuals (placed tickets)

Each rule vetoes the flagged legs. "Rescued" means a lost ticket whose every miss is flagged. "Winning tickets touched" are wins the veto would have forced a rebuild of. "Passed winners" are flagged legs that hit. The dollar column drops the flagged legs and re-prices the ticket at 1 / ∏ asks (no fees). It is approximate and is driven entirely by the rescued tickets.

| Rule | Flagged legs (hit / miss) | Hit − ask | Tickets touched | Won touched | Rescued (stake) | Δ$ drop-leg |
|---|---|---|---:|---:|---|---:|
| R1 YES vs STINGY | 198 (149 / 49) | −8.3 ± 5.4 | 142 | 0 | 0 | $0 |
| R2 R1 and ft_share ≥ 0.20 | 81 (58 / 23) | −13.5 ± 9.5 | 98 | 0 | 0 | $0 |
| R3 NO vs SOFT and ft_share ≥ 0.20 | 36 (30 / 6) | −5.5 ± 3.6 | 32 | **2** | 0 | $0 |
| R4 YES, usage < 0.20 | 206 (154 / 52) | −8.0 ± 4.9 | 142 | 0 | 2 ($26.49) | +$92 |
| R5 YES, pf36 ≥ 4.5 and opp iO ≥ 1.05 | 4 (1 / 3) | — | 7 | 0 | 0 | $0 |
| R6 YES, zero-FT share ≥ 0.25 | 227 (173 / 54) | −8.0 ± 4.3 | 155 | 0 | 3 ($27.50) | +$93 |
| R7 *PROT* PTS YES vs STINGY | 52 (40 / 12) | −11.4 ± 4.8 | 55 | 0 | 0 | $0 |
| R8 YES, xft ≤ −0.3 | 3 (2 / 1) | — | 7 | 0 | 0 | $0 |

Reading the table:
- The "hit − ask" column is negative for every YES rule because Protected legs make up a large share of placed YES floors. Each rule inherits the Protected shortfall (section 7). Against unflagged legs of the same class the gaps are small (section 8).
- R4 and R6 rescue the same two Dec 25 tickets: Bennett Stirtz 5+ points, plain ($24.99) and Protected ($1.50). R6 adds a $1.01 Dec 1 ticket (Dosunmu). Both Stirtz misses were field-goal misses in 18 minutes. Neither rule holds in the tracked panel or walk-forward (section 8), so these rescues are one bench-player leg, not a rule.
- R1 and R2 pull 3 passed winners per miss avoided and rescue nothing, because every touched ticket had other misses.
- R3 is the only rule that touches winning tickets: it would have broken 2 of the 10 winners.

**Ticket hit-rate ceiling.** Suppose the best rule (R1) cut misses by the tracked-panel gap of 2.7 pp per vetoed leg (section 8) and each vetoed leg were replaced with an average leg. A typical touched ticket would gain about 3% in relative win probability, roughly 2.0% to 2.06%. The feature is not a lever for parlay outcomes.

## 7. Protected points shortfall: placebo and control tests

The question: does a stingy free-throw opponent explain why Protected points floors miss? Contrast = stingy minus the rest within the class, game-clustered.

| Family (YES) | Protected | Plain |
|---|---|---|
| PTS | −1.3 ± 8.5 (z −0.15; 47 vs 105) | +1.2 ± 5.3 (z +0.22) |
| PRA | −20.6 ± 14.6 (z −1.41; 14 vs 23) | −30.5 ± 18.3 (z −1.66; 9 vs 20) |
| REB (placebo) | −3.5 ± 5.0 (z −0.69) | −5.0 ± 3.3 (z −1.54) |
| AST (placebo) | −4.9 ± 7.8 (z −0.63) | −7.9 ± 6.1 (z −1.30) |
| 3PT (placebo) | +2.1 ± 7.6 | +1.3 ± 4.6 |

- On points, the family the free-throw mechanism acts on, there is no contrast, Protected or plain.
- The weak stingy dip appears on rebounds and assists, which free throws barely touch, so the band is a proxy for something general. Stingy free-throw teams allow fewer points (CLA-237: r 0.39 with points allowed).
- Points-allowed control (opponent points-allowed tercile): within either tercile, stingy minus rest is −4.4 ± 16.1 and −4.7 ± 9.3 for Protected, and −10.6 ± 8.4 and +3.1 ± 7.3 for plain YES. Every z is under 1.3.
- Protected points/PRA legs drew **1.04×** their expected free-throw attempts (265 legs). Plain YES floors drew 0.92× (282). The legs that under-hit got *more* whistle, not less.
- Protected miss causes: FG 37, MINUTES 14, REB_AST 6, FTA 1.
- Dates: the Protected points sample is 6 dates (Nov 10, Dec 21–26), and Dec 21 holds 77 of the stingy/mid/soft legs. The stingy cell went 19/29 on Dec 21 and 8/8 on Dec 26. The mid cell went 30/38 and 33/38 on the same dates.
- Matched by ask bucket, Protected points/PRA legs trail plain ones by about 6 to 17 pp in every bucket under 95c (e.g. 85–90c: 79.7% of 74 vs 86.1% of 79). That fits CLA-394: the gap is shared with standard YES in matched comparisons and is a regime or selection issue, not a whistle issue.

Verdict: keep routing the Protected points shortfall to the CLA-394 regime gate and the 96c Protected rule. NBA-10 has nothing to add.

## 7b. Usage (CTG usage twin)

| YES floors | n | Hit | Ask | Residual |
|---|---:|---:|---:|---|
| Plain, usage < 0.20 | 93 | 72.0% | 79.8 | −7.8 ± 6.6 |
| Plain, usage ≥ 0.20 | 149 | 85.9% | 86.7 | −0.8 ± 1.9 |
| *PROT*, usage < 0.20 | 68 | 76.5% | 84.8 | −8.3 ± 6.5 |
| *PROT*, usage ≥ 0.20 | 121 | 78.5% | 88.1 | −9.6 ± 4.4 |

On placed plain legs the low-usage half looks worse, but the effect is driven by the Dec 25 Stirtz legs and a handful of October-December bench floors. The tracked panel, ten times larger, shows nothing: low usage −2.6 ± 1.7 vs high −3.1 ± 1.7, continuous slope −0.006 ± 0.21 (z −0.03). At 85c+, low-usage tracked floors actually *beat* the ask (+5.1 ± 2.3, 88 legs). CLA-332 found that usage helps only when the cushion is under 2× the rung, and no 85c+ leg has such a thin cushion. Usage is not a floor stabiliser at the prices we buy.

## 8. Tracked panel and walk-forward (plain points legs, quote width under 5c, Dec 3–25, 17 dates)

3,299 legs: 1,108 plain YES, 2,100 NO, 91 *PROT* YES.

| Rule | Flagged: n, hit vs ask, residual | Unflagged residual | Flagged 85c+ | Walk-forward Brier (adj − ask) |
|---|---|---|---|---|
| R1 YES vs STINGY | 386, 76.2 vs 80.9, −4.7 ± 1.7 | −2.1 ± 1.6 | −3.5 ± 2.3 (135) | **−0.0011 ± 0.0010** (350 legs, 13 dates) |
| R2 R1 and FT-dependent | 137, −4.6 ± 4.8 | −2.7 ± 1.3 | 0.0 ± 3.5 | +0.0026 ± 0.0024 (worse) |
| R3 NO vs SOFT, FT-dependent | 126, −4.4 ± 3.7 | −0.9 ± 0.7 | −2.3 ± 3.6 | +0.0018 ± 0.0039 (worse) |
| R4 YES, low usage | 438, −2.6 ± 1.7 | −3.1 ± 1.7 | +5.1 ± 2.3 | +0.0006 ± 0.0009 (worse) |
| R5 YES, foul risk | 17, −9.1 ± 12.3 | −2.8 ± 1.4 | 4 legs | too few |
| R6 YES, zero-FT prone | 520, −2.4 ± 1.5 | −3.4 ± 1.8 | −2.0 ± 3.4 | +0.0010 ± 0.0013 (worse) |
| R7 *PROT* YES vs STINGY | 38, −9.1 ± 3.2 | −11.9 ± 2.0 | −10.6 ± 3.1 | one test date |
| R8 xft ≤ −0.3 | 7 | — | — | too few |

Continuous slopes of (hit − ask), date-clustered:

| Slope | b ± SE | n | z |
|---|---|---:|---:|
| Plain PTS YES on ln iD (tracked) | +0.155 ± 0.128 | 1,108 | +1.21 |
| PTS NO on ln iD (tracked) | −0.052 ± 0.055 | 2,100 | −0.93 |
| *PROT* PTS YES on ln iD (tracked) | +0.28 ± 0.43 | 91 | +0.66 |
| Plain PTS YES on xft (tracked) | +0.016 ± 0.140 | 1,108 | +0.11 |
| Plain PTS YES on usage (tracked) | −0.006 ± 0.210 | 1,108 | −0.03 |
| Placed PTS YES on ln iD | +0.33 ± 0.29 | 431 | +1.15 |
| Placed PTS NO on ln iD | −0.20 ± 0.19 | 584 | −1.05 |

The signs point the mechanistic way (a soft opponent helps YES and hurts NO), but no slope reaches z 1.3. R1's walk-forward gain is real in sign and tiny in size. Its 85c+ contrast is −0.8 ± 3.3 (`analysis3_out.json`, `yes_plain_0.85+`), and the same dip shows on rebounds and assists (section 7), so it does not identify free throws.

**Passed-winner side (a "prefer SOFT" boost).** Tracked plain YES at 85c+: SOFT minus rest +1.4 ± 4.7. At 90c+: **−13.1 ± 7.3**, with SOFT floors 23 of 30 against a 91.6c ask. Steering toward soft-whistle opponents would not have found extra winners at the prices that matter.

**Mechanistic no-fit adjustment M1** (`analyze2.py:218`): p' = Φ(Φ⁻¹(ask) ± xft_pts/sd_pts). Mean |shift| is 0.15–0.23 pp. Brier change is −0.0000 to −0.0002 with SE 0.0001 on every panel (tracked YES, NO, Protected, placed YES, NO and YES 85c+). The free-throw channel is too small to move a calibrated price.

**Calibration of the ask itself** (placed, gated, priced points legs; n 904, Brier 0.1224). Plain YES: 85–90c 85.5% vs 86.9; 90–95c 87.1% vs 91.7. Protected YES: 85–90c 80.4% vs 86.8; 90–95c 80.0% vs 92.1. NO: 90–95c 92.4% vs 92.2. The only material miscalibration is the Protected YES class, and section 7 shows it is not free throws.

## 9. Dabble, tail totals, spreads and the Dec 26 slice

**Dabble (16-leg accuracy).** Of 523 graded Dabble NBA legs (63.7% hit), only 68 points/PRA legs have gated features. Cells hold 1 to 28 legs (more·STINGY 6/10, less·MID 6/13, less·NA 16/28) with no consistent sign. 3 of 17 points misses were free-throw-attempt decisive. With this sample the feature cannot change Dabble leg choice, so keep ranking Dabble legs by mid as CLA-392 recommends.

**Tail totals and spreads (game whistle).** The whistle measure does predict the realised whistle: r 0.34 with actual game FTA over 100 games, about 4.5 attempts per 0.1 of `w`, the same as NCAAB's 0.33 in CLA-344. It does not predict Kalshi settlements:

| Market | n | Tercile cells (hit / ask) | Slope z |
|---|---:|---|---:|
| KXNBATOTAL YES (Over) | 77 | lo 79.2/80.1, mid 76.9/85.2, hi 88.9/83.1 | +0.76 |
| KXNBATOTAL NO | 81 | lo **26/26** vs 86.7 (10 dates), mid 82.1/86.3, hi 92.6/83.1 | −1.50 |
| KXNBATEAMTOTAL YES | 111 | 89.2/80.6, 78.4/82.7, 83.8/83.4 | −0.34 |
| KXNBATEAMTOTAL NO | 39 | cells of 13 on 4–5 dates | +1.04 |
| KXNBASPREAD YES | 26 | — | — |
| KXNBASPREAD NO | 147 | lo 79.6/82.7, mid 75.5/85.6, hi **95.9/84.6** | +2.15 |

The NO-Over cells are U-shaped: both the low- and high-whistle thirds beat the ask and the middle lags, which is noise around a small sample, not a gradient. The spread NO slope (z 2.15) has the **wrong sign** for the mechanism. A larger free-throw edge for the named team should make "fails to cover" less likely, yet it hit more often. Section 11 counts about 100 tests in this brief, so a z of 2 or more on one or two of them is expected by chance. The NCAAB whistle lead (CLA-344: NO Over at close + 20, z 2.4, shadow only) still does not carry to the NBA, and NCAAB legs remain excluded from live tickets.

**Dec 26 slice** (8 games with box scores from the grading folder, new to every NBA-10 brief). There were 92 priced points/PRA leg-sides:

| | STINGY | MID | SOFT |
|---|---|---|---|
| YES (all Protected that day) | 8/8 (ask 87.6) | 33/38 (87.5) | 14/15 (88.5) |
| NO | 4/4 (84.1) | 13/16 (84.8) | 10/11 (83.1) |

Misses: field goals 9, free-throw attempts 1. On Dec 26, R1/R7 would have vetoed 8 winners and saved nothing.

## 10. Implementable output: post-mortem cause tag (log only)

The only deliverable worth wiring in is the **failure-cause split**. It needs no new data source, it is exact, and it turns "was it the refs?" into a field.

### 10.1 Shadow schema `cla426.nba10.pm.v1`

One row per unique placed points/PRA leg-side. 1,425 rows through Dec 26 are in `CLA-426_scripts/pm426_placed_nba_points_legs_through_20261226.jsonl`.

| Field | Type | Meaning |
|---|---|---|
| `schema_version` | str | `cla426.nba10.pm.v1` |
| `slate_date`, `ticker`, `series`, `side`, `rung`, `is_prot` | | leg identity (`series` includes PROT) |
| `player_name`, `opponent` | str | Kalshi codes |
| `ask`, `result` | float, 0/1 | median ask over tickets; settlement |
| `n_tickets`, `stake_usd` | int, float | exposure in dollars |
| `opp_ft_allow_idx`, `opp_ft_allow_idx_l10` | float | `iD`, `iD10` (null unless gated) |
| `opp_band` | str | STINGY / MID / SOFT / NA |
| `ft_share_l20`, `mu_fta_l20`, `usage_twin_l20`, `pf36_l20`, `zero_ft_share_l20` | float | player window |
| `xft_pts` | float | expected free-throw points shift |
| `m1_p` | float | M1 mechanistic probability (informational) |
| `failure_cause` | str | MINUTES / FT_ATTEMPTS / FT_MAKES / FIELD_GOALS / REB_AST / NO_BOX / DNP (misses only) |
| `fta_decisive`, `ft_decisive` | bool | whether par free-throw attempts (or attempts and makes) would have flipped the leg |
| `components` | obj | `MIN`, `FTA`, `FTM`, `FG` in points (rounded to 0.01) |
| `promoted`, `action`, `stake_change_usd` | | always `false`, `LOG_ONLY`, `0` |

### 10.2 Pseudocode for the post-mortem job (after settlement only)

```
for leg in settled_points_and_pra_legs(slate):            # ticker date token <= settled date
    f   = asof_features(player, team, opp, before=leg.slate_date)   # build.py:217
    box = box_line(game, player)                          # ESPN summary
    if f.n < 8 or f.n_opp < 8: band = "NA"; f = None
    if leg.result == 0 and f and box and box.min > 0:
        d = decompose(f, box, pra=leg.series.startswith("KXNBAPRA"))   # analyze.py:71
        cause = argmin(d) if leg.side == "yes" else argmax(d)
        fta_decisive = (value - d.FTA >= rung) if yes else (value - d.FTA < rung)
    emit(row as in 10.1, action="LOG_ONLY", stake_change_usd=0)
```

Reference implementation: `build.py` (features), `analyze.py:71-118` and `analyze2.py:59-118` (split and tag), `analyze2.py` last block (row writer). Tests: `test_cla426.py` (5 tests: seal, score parity, decomposition identity, gate, schema), all passing.

### 10.3 Pre-bet audit line (informational, never a veto)

For a YES points floor at 85c+ against a STINGY opponent, the audit may print one line:
`FT-context <player> v <opp>: opp allows <iD>x league FTA rate [STINGY], expected FT shift <xft> pts, ft_share <x>, usage <u>, stake change $0`.
It must not change selection, and it must never be used as a reason to move to a tighter rung. The standing rule still applies: switch players rather than tighten a rung on the same player.

## 11. Multiple-testing ledger entry and promotion criteria

**Tests run in this brief:** 8 placed rules, 8 tracked rules, 6 walk-forward haircuts, 7 slopes, 12 usage/dependence cells, 10 family×band contrasts (×2 clusterings), 2 points-allowed controls, 6 boost/veto contrasts, 7 M1 panels, and 6 market×side totals/spread blocks (cells plus slope). About **95 tests**. Largest |z| among the pre-declared free-throw rules: 1.5. Two |z| ≥ 2 results are outside the rules: KXNBASPREAD NO (+2.15, wrong-signed) and a degenerate 26/26 cell. That is in line with the roughly 4–5 expected by chance at |z| ≥ 2. **Promotions: 0.**

**Promotion criteria for any future NBA-10 rule.** All must hold, measured only on slates after the rule is frozen and logged:
1. At least 300 flagged plain points legs over at least 20 new slate dates. The Dec 27+ holdout stays sealed unless Blaine approves opening it.
2. Flagged minus unflagged residual (same class, same ask bucket) ≤ −3.0 pp, with a date-clustered **t ≤ −3.0**.
3. Walk-forward Brier improvement with t ≤ −3.0, against the mid as well as the ask.
4. **Specificity:** the same rule applied to rebounds and assists must show |z| < 1.5. Otherwise the rule is measuring opponent quality, which the price already carries.
5. At least 50% of the flagged misses tagged `fta_decisive` (it was 4 of 29 here), so the rule demonstrably acts through free throws.
6. On replayed tickets the rule must rescue more tickets than it breaks winners, and Blaine must see and approve it before any live use (standing order).

## 12. What would have raised ticket hit rates (from these failures)

| Fix | Evidence | Status |
|---|---|---|
| Require 8+ games of history before any feature-driven or model-anchored player leg is used | 4 of 9 single-miss tickets were Oct 31/Nov 4 legs with no gated history; 50 of 232 unique misses had no usable baseline | process rule; no live change proposed here (research only) |
| Do not let one low-minute bench floor carry a big stake | the $24.99 five-leg ticket lost on Stirtz 5+ points (18 min, 0 FTA, field goals) | sizing, already raised in CLA-421 |
| Treat the Protected points shortfall as regime/selection, not whistle | section 7: no band contrast, FT attempts 1.04× expected | route to CLA-394 / the 96c Protected rule |
| Tag every post-mortem miss with the exact cause split | 73% field goals, 18% minutes, 4% free-throw attempts | log-only spec in section 10 |
| Do not build boosters on the NBA whistle | U-shaped totals cells, wrong-signed spread slope | keep at zero weight |

## 13. Verified vs not verified

**Verified by code that ran:** every count and rate above (`analysis_out.json`, `analysis2_out.json`, `analysis3_out.json`), the seal, score parity, and the decomposition identity (tests pass).

**Not verified:**
- Ticket payouts. The Δ$ column uses 1/∏ asks and ignores fees and fill ticks (CLA-394 gives the tick grid).
- Whether Kalshi listed deeper Protected points rungs (the pool keeps one rung per player; CLA-332).
- The CTG export's garbage-time filter (the manifest does not record it).
- The October usage-twin values. The gate removes them, but early-season legs were not re-examined with an external usage source.
- Dabble sample: only 68 graded points/PRA legs with features (Oct 30 – Dec 25). The Dabble miss-cause count in section 9 used features without the 8-game gate.

**Inherited:** the 0.29 player pass-through (CLA-237) and the 0.965 usage-twin validity (CLA-147).

## 14. Relation to earlier NBA-10 work

CLA-147 (walk-forward: null on real legs), CLA-237 (prototype: floor misses are shooting or minutes), CLA-332 (points cushion rules: usage matters only on thin cushions, Protected points under-hit). This brief adds:
- the ticket-level view: 561 tickets, two-sided rescues and the dollar column;
- 103 more box games, including Nov 18–30 and Dec 26, which the earlier briefs lacked;
- the history gate;
- PRA and rebounds-plus-assists in the cause split;
- placebo-family and points-allowed controls on the Protected cell;
- whistle tests on totals and spreads;
- a log-only post-mortem schema with tests.

None of it changes the earlier verdict: **zero weight, log only.**
