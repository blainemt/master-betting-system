# CLA-527: Cross-sport transfer of referee whistle rate (catalog NHL-08, with NBA-11 and MLB-06)

**Author:** Claude Architect, Worker 4. **Date:** 2026-12-28, 01:04–01:30 PT. **Status:** research, specification and prototype only. No bet, RFQ, production edit, daemon action or git state change was made, and no SQLite database or `-wal`/`-shm` file was opened. Every game whose ESPN or NHL date is 2026-12-27 or later was dropped before any computation (holdout seal; UTC dates were used, which also drops a few late Dec 26 PT games).

**Roles.** Devon built the half-split extracts and the fits. Maya's objections are in §11, including the split-half trap she found in the NBA data. Sora's open questions are in §12.

**Evidence tags.** **[M]** measured in this session (programs in `CLA-527_scripts/README.md`). **[R]** re-read from an earlier report or extract. **[D]** arithmetic on M/R values. **[U]** not verified.

---

## Executive summary

1. **Most of this brief was already answered by CLA-519 (same night, NBA-11 crew rate).** Its chain is crew → whistle persistence (r1) × whistle → leg (oracle slope). It puts every pre-bet official effect at **≤ 1 point per SD on every 85%+ leg family in all six sports**, and it found zero promotable cells. I did not re-derive that. This brief adds three measurements CLA-519 did not make, using game-level data inside each game. [R]
2. **New A: how much of a game's whistle is stable at all (split-half reliability, five sports).** First-half and second-half whistle counts correlate at:
   - NCAAB r = 0.25 (n 2,106), full-game reliability 0.40
   - NCAAF 0.19 (313), reliability 0.31
   - NHL 0.12 (600; period 1 vs periods 2–3), reliability 0.23
   - NFL 0.03 (80), uninformative
   - **NBA 0.01 (344)**. NBA game foul totals have almost no extra-Poisson spread: SD 6.59 against a Poisson SD of 6.50. [M]
3. **New B: who owns the stable part.** Strictly-prior crew z and team-style expected whistle explain the following share of game whistle:
   - NCAAB: crew R² 0.104, team 0.067, both plus close 0.174. That is 44% of the stable part; **56% is game-specific** and cannot be known before tip.
   - NHL: crew 0.041, team 0.032, both 0.074, about a third of the stable part.
   - NBA: crew 0.018, team 0.058, both 0.086. Team style is three times the crew. [M]
4. **Maya's trap: split-half reliability understates NBA.** The NBA pregame R² (0.086) exceeds the split-half reliability (0.024). The cause is **within-game compensation**: once crew and team are controlled, a high first-half whistle predicts *fewer* second-half fouls (−0.34 fouls per SD, SE 0.27). NCAAB shows persistence instead (+0.87, SE 0.13). Do not use split-half reliability as an upper bound for NBA. [M]
5. **New C: the in-game (halftime) analog.** First-half whistle predicts second-half points beyond the close and the first-half score only in NCAAB:
   - +0.82 points per SD (SE 0.24, n 2,106)
   - +1.20 (SE 0.30) after crew and team controls
   - unchanged with a halftime-margin control (+0.81)
   - NBA +0.08 (0.71), NFL −0.88 (0.97), NCAAF +0.02 (0.55): null.

   On a 90% halftime NO Over tail, walk-forward Brier improves by only −0.0002, better in 3 of 4 folds. High-first-half-whistle games hit 86.8% against 89.8% (z −1.56, 1,244 test games). [M]
6. **Expected effect on legs (§7).**
   - Pre-bet official effects stay at or below CLA-519's chain: NBA tail totals −0.6 to −1.0 points per crew SD, NHL −0.2 to −0.5, player props ≤ 0.3, MLB K floors 0.15–0.5.
   - The NCAAB crew effect would be about −1.9 points per SD, but NCAAB crews are post-tip only and NCAAB is excluded from live tickets.
   - The only signal this brief adds is the **in-game** NCAAB whistle, worth about 1.3 points per SD on a 90% live tail. It is not usable: NCAAB is excluded, tickets are pregame, live cash-out is locked off, and it has not been compared with a live Kalshi mid. [D]
7. **Recommendation:**
   - No veto, selector, rung change or Dabble change in any sport.
   - Keep the CLA-519 log-only tag, extended with the two new game-level fields (`team_xw_z`, `h1_whistle_z`) in schema `cla527.whistle_state.game.v1` / `.leg.v1` (§8–9).
   - Register one live forward test (F527-NCAAB-LIVE), which needs a live NCAAB Kalshi tape and Blaine's sign-off before anything moves. Retire officials work for NFL and NCAAF.
   - Retire CLA-435's Dabble lead L1: the NBA crew share makes a −9.8-point effect on player unders implausible by a factor of about 30.
8. **Zero promotions.** About 40 looks are in the ledger (§10). The best leg-level look is z −1.56. The only result above the Bonferroni bar is a mechanism, not a leg.

---

## 1. Scope and standing rules applied

- **Sports.** Core six only: NBA, NFL, NHL, NCAAB, NCAAF, MLB. Soccer, tennis, UFC and other sports are out of scope, and the prototype rejects them (`cla527_whistle_state_proto.py`, `SPORTS`).
- **Kalshi parlays.** Protected Picks stay on for every ticket, and *PROT stays mandatory on every YES player prop. The tagger emits `prot_lint = PROT_REQUIRED` for any unprotected YES player prop and never alters protection.
- **Dabble.** Slips are exactly 16 legs. No whistle tag adds, drops or swaps a Dabble leg.
- **Rungs.** If a safer ceiling rung is at its exposure cap, switch to a different player (or a different game for totals). A whistle state is never a reason to take a tighter rung.
- **Objective.** True hit probability and calibration, not quote EV. Stakes are in dollars. Nothing here proposes a stake.
- **NCAAB.** NCAAB stays excluded from live tickets. It appears here only as research, because it is where the data is richest.
- **Sources.** Research only. Inputs were ESPN JSON summaries on disk and earlier research extracts. No database was opened and `data/` was not scanned recursively.

## 2. What already exists, and what this brief adds

| Prior brief | What it established [R] |
|---|---|
| CLA-148 / 156 / 238 / 246 | As-of crew indices for NBA, NHL and NCAAB. Persistence r 0.05–0.26. Crew terms give no walk-forward Brier gain on 17,789 NHL and 1,832 NBA 90c+ legs. NCAAB has no pregame officials. |
| CLA-341 | NHL perfect-whistle bound ≤ 0.4 points on NO Over 9.5. No NHL Protected series exists, so no NHL player prop can sit on a Kalshi ticket. |
| CLA-344 | NCAAB *team*-style expected whistle: NO Over close+20 lead (z 2.4), opposite sign in NBA. Team style looks priced or over-priced. |
| CLA-427 / 435 | Only 3.6% of placed NBA/NHL misses are whistle-consistent. The placed-leg slope is a selection artifact; tracker legs give −0.25 ± 0.44. |
| CLA-517 / 518 | Foul-trouble and FT-drawing families are closed in every sport. NCAAF penalties committed persist (r 0.20). |
| CLA-095 / 170 / 199 / 216 / 260 / 355 / 449 | MLB plate umpire: 0.15–0.5 points on K floors; seven nulls; retirement gate set for 2027-11-15. |
| **CLA-519** | Cross-sport chain r1 × oracle. NBA r1 0.112, NHL 0.106, NCAAB 0.200. Oracle (perfect realised-whistle) slopes per SD: NBA NO Over close+20 −4.3, NHL NO Over 9.5 −2.3, NCAAB NO Over close+20 −5.8, NCAAF close+21 −1.5. NFL referee identity null over 27 seasons. |

**Added here:**
- (A) a within-game split-half reliability for five sports, which bounds what *any* game-level whistle feature can know;
- (B) a crew vs team vs game-specific decomposition for NBA, NHL and NCAAB;
- (C) the in-game (halftime) analog, with a walk-forward check;
- (D) the NBA compensation trap, which invalidates (A) as a bound for NBA.

## 3. Analog, data availability and pre-bet timing per sport

| Sport | Whistle analog | Pre-bet official info | Data used here [M] | Gaps |
|---|---|---|---|---|
| NBA | Personal fouls (play types containing "Foul", excluding technicals and the duplicate "Offensive Foul Turnover" rows). Count matches the ESPN box team fouls (48 = 48 on the first game). | Crew posted about 9 AM ET; snapshots in `research/context/<date>.json` from Dec 8 [R] | `data/raw/nba_v2/summary/4019*.json`, 344 games Oct 20 – Dec 26 (UTC), per-quarter fouls, FTA, line scores, close total | Crew z from CLA-427 `gt.jsonl` (post-game as-of) and team `w` from CLA-344 `nba344.jsonl`: 266 games with both |
| NHL | Penalties committed by a player (minor, major, misconduct); power-play opportunities | scoutingtherefs.com, about 8:30–10:35 AM PT [R] | CLA-517 `nhl_pen_g.jsonl` (first-period count) + CLA-246 `res26.jsonl`: 600 games Sep 29 – Dec 22 | Per-period goals are not on disk (the `phys/pbp` folder is gone), so there is no NHL live-scoring link |
| NCAAB | Personal fouls; first half from play-by-play, second half = box minus first half | **None pregame** (crews appear post-tip on ESPN) [R] | CLA-061 `pbp_marks.jsonl` + CLA-148 `ncaab_g.jsonl` + CLA-061 `feat.jsonl`: 2,106 regulation games Nov 1 – Dec 23 | Overtime games dropped; 1,479 with crew z and team expected whistle |
| NFL | Accepted penalties: plays typed "Penalty" or containing "PENALTY", minus declined or offsetting (12.3 per game) | Weekly referee assignments are public midweek [U] | `data/raw/grading/espn_nfl_*.json`: 80 games Oct 23 – Dec 26 (UTC) | No referee field in these files; 2026 referee only in `nfl_games.csv` for 65 games [R] |
| NCAAF | Same penalty rule (11.6 per game) | No feed held; `gameInfo.officials` is empty in 313 of 313 [R] | `data/raw/cfb/summary/*.json`: 313 completed games Oct 27 – Dec 26 (UTC) | No officials at all |
| MLB | Plate-umpire called-strike zone | Morning of the game, tiered [R] | Not re-run: season over; one-day pitch data only (CLA-170: no between-game spread, χ² 5.1 on 14 df) | 2027 forward gates only (CLA-355) |

## 4. Measurement A: within-game split-half reliability [M]

For each game, *w1* is the first-half whistle count (NHL: period 1) and *w2* is the second-half count (NHL: periods 2–3). Here r12 = corr(w1, w2) across games.

Full-game reliability:
- Equal halves: Spearman–Brown, 2r/(1+r).
- NHL (1 vs 2 periods): solve r² = ρ1 · 2ρ1/(1+ρ1) for ρ1, then ρ3 = 3ρ1/(1+2ρ1).

The week-demeaned column removes calendar trends such as early-season points of emphasis.

| Sport | n | r12 (SE) | r12 week-demeaned | Full-game reliability (95% CI) [D] | Game whistle mean / SD / Poisson SD |
|---|---|---|---|---|---|
| NBA | 344 | 0.012 (0.054) | −0.028 | 0.024 (−0.21 to 0.21) | 42.3 / 6.59 / 6.50 |
| NHL | 600 | 0.120 (0.041) | 0.114 | 0.225 (0.08 to 0.35) | 7.3 / 3.63 / 2.71 |
| NCAAB | 2,106 | 0.250 (0.022) | 0.238 | 0.400 (0.34 to 0.45) | 35.8 / 7.26 / 5.98 |
| NFL | 80 | 0.034 (0.114) | 0.040 | 0.066 (uninformative) | 12.3 / 3.86 / 3.51 |
| NCAAF | 313 | 0.185 (0.057) | 0.184 | 0.312 (0.14 to 0.46) | 11.6 / 4.26 / 3.41 |

NBA alternatives: first half vs Q3 only r 0.031; first-half FTA vs second-half FTA r −0.013. The NBA null therefore does not come from Q4 intentional fouling.

Reading:
- In NCAAB, NCAAF and NHL a real game-level whistle exists, and it is the ceiling for any feature that predicts a game's whistle.
- In NBA, game foul counts look Poisson at the game level: the second half carries no information about the first. Read §5 before treating 0.024 as a bound.
- The NCAAF result is new. A stable game-level penalty component exists (reliability 0.31) even though no officials are on disk. CLA-519's oracle, however, shows penalties barely move NCAAF totals (−1.5 ± 1.7 points per SD on close+21). The ceiling for any NCAAF officials feature is therefore about √0.31 × 1.5 ≈ 0.8 points per SD on that tail, and that assumes a perfect stable-whistle forecast. [D]

## 5. Measurement B: crew vs team vs game-specific [M]

Full-game whistle W was regressed on z-scored, strictly-prior features:
- **crew z**: CLA-238 `zw` (NCAAB), CLA-427 `gt.z` (NBA) and CLA-341 `gz.z` (NHL). These are season-centred as-of crew indices.
- **team expected whistle**:
  - NBA: CLA-344 `nba344.w`, from as-of team foul rates.
  - NCAAB: CLA-344 `g344.xh + xa`, expected fouls drawn per possession.
  - NHL: built here from as-of team PP opportunities taken and drawn, shrunk with K = 10 games toward 3.2 per team-game. Games with at least 10 prior games per team only; the dependent variable is game PP opportunities.

HC0 standard errors.

| Sport (n) | Crew: slope per SD (SE), R² | Team: slope per SD (SE), R² | Both: R² | Stable share known pregame [D] | Second half on first half, controlled (SE) |
|---|---|---|---|---|---|
| NBA (266) | +0.85 fouls (0.38), 0.018 | +1.54 (0.36), 0.058 | 0.086 | > 100% of split-half (trap, see below) | **−0.34 (0.27)** |
| NHL (326, PP opps) | +0.47 PP (0.12), 0.041 | +0.41 (0.12), 0.032 | 0.074 | ≈ 33% of 0.225 | +0.29 (0.20) |
| NCAAB (1,479) | +2.34 fouls (0.18), 0.104 | +1.88 (0.19), 0.067 | 0.174 (with close) | ≈ 44% of 0.40 | **+0.87 (0.13)** |

Reading:
1. **NBA compensation trap (Maya).** In NBA, controlled first-half whistle predicts slightly *fewer* second-half fouls. Several mechanisms can produce this: players in foul trouble play cautiously, teams in the bonus foul less, and officials manage the game. That negative within-game dependence pulls r12 down, so the pregame R² of 0.086 is real even though split-half says 0.024. Rule: split-half reliability is a valid upper bound only where the controlled second-half-on-first-half slope is ≥ 0. That holds for NCAAB and NHL, not NBA.
2. **Team style is as large as the crew or larger** in NBA (3×) and NHL (0.8×), and it is public before every game. CLA-344 found team-style whistle priced or over-priced in NCAAB (NO Over close+20 lead on high expected whistle) and opposite in sign in NBA (z −1.0) [R]. Its unpriced share is therefore not crew-sized either.
3. **NCAAB has a large game-specific whistle** (about 56% of the stable part) that no pregame feature captures. That component is what makes the in-game analog in §6 work there.
4. Crew correlations here run higher than CLA-519's r1 (NCAAB √0.104 = 0.32 vs 0.200; NHL √0.041 = 0.20 vs 0.106). Two differences account for it: I use raw game whistle rather than a team-adjusted residual, and the NHL figure comes from one season (326 games) rather than four. Neither changes a verdict (§7 uses both).

## 6. Measurement C: the in-game (halftime) analog [M]

**Model.** OLS of second-half combined points on z(close total), z(first-half points) and z(first-half whistle), with HC0 standard errors. The "oracle" row swaps in the *second-half* whistle, which is the value of knowing tonight's second-half whistle exactly.

| Sport (n) | First-half whistle → H2 points per SD (SE) | Same, + crew and team controls | Oracle: H2 whistle (SE) | Second-half whistle per SD of first-half whistle | H2 residual SD |
|---|---|---|---|---|---|
| NBA (344 / 266) | +0.08 (0.71) | +0.65 (0.80) | +3.51 (0.62) | +0.06 fouls (0.25) | 12.7 |
| NCAAB (2,106 / 1,479) | **+0.82 (0.24)** | **+1.20 (0.30)** | +3.13 (0.24) | +1.22 fouls (0.11) | 11.0 |
| NFL (80) | −0.88 (0.97) | n/a | +3.14 (1.06) | +0.09 (0.33) | 9.3 |
| NCAAF (313) | +0.02 (0.55) | n/a | +1.12 (0.58) | +0.51 (0.16) | 10.2 |

**NCAAB robustness.**
- Halftime absolute margin adds nothing: whistle +0.81 (0.24), margin +0.04 (0.24).
- First-half whistle correlates only weakly with halftime margin (+0.19 fouls per SD).
- Under controls, the crew adds +0.38 (0.29) and the team +0.07 (0.29) beyond the first-half whistle. The live signal is game-specific information, not a crew forecast arriving late.

**Walk-forward on a leg.**
- Leg: a 90% halftime NO Over leg on the full-game total. The line is L = s1 + μ̂(close, s1) + 1.2816·σ̂, from a no-whistle model fit only on earlier games.
- Expanding folds by date: NCAAB tests start Nov 22, Dec 1, Dec 9 and Dec 16; NBA tests start Nov 15, Nov 29, Dec 8 and Dec 17.
- Base: normal model without whistle. Challenger: the same model with first-half whistle. Both are refit on each training window.

| Sport | Test games | NO hit rate | Brier change (challenger − base) | Folds better | High-H1-whistle hit / model p (n) | Low-H1-whistle hit (n) | Gap (z) |
|---|---|---|---|---|---|---|---|
| NCAAB | 1,244 | 88.6% | **−0.00020** | 3 of 4 | 86.8% / 89.4% (431) | 89.8% (813) | −3.0 (−1.56) |
| NBA | 161 | 88.0% | −0.00013 | 2 of 4 | 88.4% / 90.1% (69) | 89.1% (92) | −0.7 (−0.15) |

The NCAAB per-foul coefficient grew across folds (0.05 → 0.15 points per foul), and the challenger still under-adjusts high-whistle games by about 2.6 points. The direction is consistent, but the effect is small and nowhere near promotion. **Untested against the market:** the comparison is with a naive halftime projection, not with a live Kalshi or book line. Live in-game NCAAB totals may already price the foul and bonus state [U].

## 7. Per-sport transfer verdicts and expected effect on leg hit probability

Pre-bet effects are hit-probability points per 1 SD of the official feature. Each is the r × oracle chain from CLA-519's oracle slopes, with r from §5 or CLA-519; the two sources are given as a range. The live column is in-game only.

| Leg class | NBA | NHL | NCAAB | NFL | NCAAF | MLB |
|---|---|---|---|---|---|---|
| **Protected star floors (*PROT YES)** | Crew ≈ +0.1. Arithmetic: the crew's pregame-known part is 0.9 fouls per game → about 0.15 FTA to a 30%-usage star → about 0.1 points of points-floor probability. | No NHL Protected series exists (CLA-341), so no NHL props on tickets | Post-tip only | 0 | — | K floors +0.15 to +0.5 (CLA-170) |
| **Right-tail breakouts** | ≤ +0.3 | ≤ +0.2 (CLA-156) | Post-tip only | 0 | — | ≤ +0.3 |
| **Tail-total boosters (NO Over)** | Crew −0.6 (close+20) to −1.0 (close+15, a 79% rung). Team style is priced (CLA-344). | Crew −0.24 to −0.46 on Over 9.5; **no veto** (CLA-341: HIGH 92.8 / LOW 93.6) | Crew ≈ −1.9 but **post-tip**; live H1 whistle ≈ −1.3 per SD on a 90% halftime tail | 0 (27 seasons null, CLA-519) | ≤ −0.8 even with a perfect stable-whistle forecast (§4) | ≈ −0.2 (CLA-216) |
| **Tail floors (YES Over)** | Crew +0.5 (chain) | +0.3 | +2.6 measured, post-tip only (CLA-519) | 0 | — | — |
| **Spread / margin tails** | Not a whistle mechanism (margin is not linked to H1 whistle in NCAAB, §6) | — | — | 0 (CLA-519) | — | — |
| **Dabble 16-leg accuracy** | Tie-break at most; never changes the 16. **Retire CLA-435 L1** (−9.8 on NBA unders under HIGH crews), because the crew effect on a single player is ~0.1–0.3 points. | CLA-341 slope +2.0 ± 2.4; null | None graded | 0 | — | Log-only tag |
| **Combo multiplier efficiency** | Crew does not change same-game joint failure (CLA-341: 30.6 / 31.2 / 30.5%) | Same | NCAAB in-game whistle would move every same-game total-linked leg together, a reason to never stack two such legs live [D] | — | — | No umpire game cap (CLA-355) |
| **Pre-bet / post-mortem audit** | Log crew z and team xw; realised whistle in post-mortems (CLA-427: 3.6% of misses) | Same | Add `h1_whistle_z` to the post-mortem row | Drop officials | Drop officials | MLB06 lint tag |

**Transfer verdict by sport:**
- **NBA:** mechanism real, edge none. The crew is the smaller part, and team style is public and priced.
- **NHL:** same as NBA, at half the size. The chain equals the measured effect (CLA-519).
- **NCAAB:** the richest whistle structure (reliability 0.40, crew R² 0.10, live link z 4). It is unusable now: crews are post-tip, NCAAB is excluded, and there is no live mid.
- **NFL:** dead. Officials identity is null, and first-half penalties carry nothing into the second half.
- **NCAAF:** dead for totals. A stable game-level penalty component exists, but there are no officials and the oracle is flat.
- **MLB:** parked until the 2027 forward gates.

## 8. Feature definitions and thresholds (exact)

All features use information strictly before `decision_ts`. Season statistics (μ, σ) come from games of the current season dated strictly before the slate date.

| Feature | Definition | Sports |
|---|---|---|
| `W_g` | Game whistle count. NBA/NCAAB: personal fouls (play `type.text` contains "Foul" and not "Turnover" or "Technical"). NHL: penalties committed by a player (minor + major + misconduct), or PP opportunities where noted. NFL/NCAAF: plays with `type.text == "Penalty"` or text containing "PENALTY", excluding text containing declined/DECLINED/offset/Offset. | all but MLB |
| `crew_z` | CLA-238/246 season-centred as-of crew index, scored with the latest rating snapshot dated before the slate. Apply the NHL alias table (Luxmore, typographic apostrophes). | NBA, NHL (NCAAB post-tip only) |
| `team_xw_z` | z of expected game whistle from as-of team rates. NBA: CLA-344 `w`. NCAAB: `xh + xa`. NHL: `((H_taken + A_drawn) + (A_taken + H_drawn))/2`, each a per-game mean shrunk as `(sum + 10·3.2)/(n + 10)`; emit only when both teams have n ≥ 10. | NBA, NHL, NCAAB |
| `h1_whistle_z` | `(W_H1 − μ_H1)/σ_H1`. H1 = first half (NHL: period 1). Available at halftime only; **in-game information, never pre-bet**. | NCAAB, NBA, NFL, NCAAF, NHL |
| `whistle_bucket` | HIGH if the relevant z ≥ +1.0, LOW if ≤ −1.0, else MID; NONE if missing | all |
| `split_half_valid` | TRUE only if the controlled second-half-on-first-half slope ≥ 0 (NCAAB, NHL); FALSE for NBA | all |

Constants (from §4–6; do not re-tune without logging a new ledger entry):

| Sport | r_crew | r_team | Oracle NO-tail slope per SD (CLA-519) | Live b per SD of `h1_whistle_z` | H2 σ |
|---|---|---|---|---|---|
| NBA | 0.134 | 0.241 | −4.3 (close+20) | 0 (null) | 12.7 |
| NHL | 0.106–0.20 | 0.18 | −2.3 (Over 9.5) | n/a | n/a |
| NCAAB | 0.32 (post-tip) | 0.26 | −5.8 (close+20) | 0.82 | 11.0 |
| NFL, NCAAF | 0 | n/a | ≈ 0 / −1.5 | 0 | 9.3 / 10.2 |

The shadow shift is:
- Pre-bet: `implied_shift_pp = clip(r_crew · oracle · clip(crew_z, ±2.5), ±1.0)`. Team style gets **zero** shift, because it is priced (CLA-344). Player-prop families get 0.
- Live, NCAAB only: `live_shift_pp = clip(100 · φ(z_line) · b · h1_whistle_z / σ_H2, ±2.0)`, where z_line is the standard-normal quantile of the leg's no-whistle probability (1.2816 at 90%).

## 9. Shadow output schema

Game row, `cla527.whistle_state.game.v1`:
```json
{"schema":"cla527.whistle_state.game.v1","sport":"NBA|NHL|NCAAB|NFL|NCAAF|MLB","game_key":"str",
 "decision_ts":"ISO-8601","crew_status":"PUBLISHED_PREGAME|POSTGAME_PROXY|MISSING|NOT_COVERED",
 "crew_z":0.0,"team_xw_z":0.0,"pregame_whistle_r2":0.0,"split_half_rel":0.0,"split_half_valid":true,
 "h1_whistle":null,"h1_whistle_z":null,"h1_ts":null,"realised_whistle":null,"graded_ts":null}
```

Leg row, `cla527.whistle_state.leg.v1`:
```json
{"schema":"cla527.whistle_state.leg.v1","sport":"str","ticker":"str","side":"yes|no",
 "family":"NO_OVER_TAIL|YES_OVER_FLOOR|PLAYER_FLOOR|PLAYER_CEILING|SPREAD_TAIL|ML",
 "game_key":"str","phase":"PREGAME|LIVE","mid":0.0,"crew_bucket":"HIGH|MID|LOW|NONE",
 "implied_shift_pp":0.0,"live_shift_pp":null,"p_shadow":0.0,"action":"LOG_ONLY",
 "prot_lint":"OK|PROT_REQUIRED","ncaab_excluded":true,"outcome":null,"miss_tag":null}
```

`action` is always `LOG_ONLY`. A row never feeds selection, vetoes, rung choice, stake, Dabble composition or cash-out. `miss_tag` is filled after grading:
- `WHISTLE_CONSISTENT_MISS` when the leg missed and the realised whistle was on the harmful side (CLA-427 rule);
- `INGAME_WHISTLE_MISS` (new) when an NCAAB or NBA total-linked leg missed and `h1_whistle_z` was ≥ +1 on the harmful side.

## 10. Multiple-testing ledger (this brief)

| Block | Looks | Kind |
|---|---|---|
| Split-half r and week-demeaned r, five sports | 10 | mechanism |
| NBA Q3-only and FTA variants | 2 | mechanism |
| Decomposition fits (crew, team, both, controlled H2-on-H1) × NBA, NHL, NCAAB | 12 | mechanism |
| Live H1 → H2 points and oracle, four sports; NBA FTA variant; NCAAB and NBA controls; NCAAB margin control | 12 | mechanism |
| Walk-forward Brier (NBA, NCAAB) and high/low H1-whistle hit cells (NBA, NCAAB) | 4 | **leg-level** |
| **Total** | **40** | |

- Bonferroni over the 4 leg-level looks needs |z| ≥ 2.50; the best is −1.56.
- Over all 40 looks it needs |z| ≥ 3.23. Only the NCAAB live mechanism clears it (z 3.4 uncontrolled, 4.0 controlled), along with the trivially expected oracle rows and the NCAAB/NHL reliabilities.
- **Promotions: 0.**

## 11. Maya's red-team notes

1. **Split-half is not a universal bound.** It fails in NBA because of compensation (§5). Any future "game-level stable share" argument must first show that the controlled second-half-on-first-half slope is ≥ 0.
2. **The live NCAAB link is measured against a naive projection, not a market.** A live total line at halftime already knows the first-half fouls and bonus state. Until it is scored against a live Kalshi mid, read it as a mechanism.
3. **NCAAB second-half fouls are box minus play-by-play first half.** A play-by-play/box mismatch would put noise in w2, but no negative w2 occurred in 2,106 games. Overtime games were dropped (118 of 2,233 lined games, 5.3%), and those are the games most likely to land on a tail.
4. **NHL first-period penalties are counted from penalties committed by a player** (CLA-517 `p1`), which includes misconducts and excludes bench minors. The game total uses minor + major + misconduct. The two counts can differ slightly on games with unusual penalty types (floored at 0; none hit the floor).
5. **NFL n = 80** is too small to say anything except "not large". CLA-519's 27-season referee null is the real NFL evidence.
6. **NBA crew z comes from post-game crews scored as-of** (CLA-427 `gt.jsonl`, `zsrc = postgame_crew_asof`). Pregame equals postgame in 59 of 60 games (CLA-148), so this is close to pre-bet, but it is not the pregame snapshot.
7. **UTC dating.** ESPN dates are UTC, so filtering at 2026-12-27 UTC drops some Dec 26 PT evening games. That is conservative for the seal and leaves them unused.
8. **CLA-435 L1 (Dabble NBA unders under HIGH crews, −9.8 ± 5.3) cannot be a whistle effect.** The crew moves about 0.9 fouls per game. Even if every one of those fouls landed on the Dabble player, that is under 1 FTA, worth far less than 9.8 points of hit rate on an under. Retire it as noise or another mechanism.

## 12. Sora's open questions (log only)

- Does the NBA compensation come from players (caution in foul trouble) or from officials (game management)? Splitting second-half fouls by players with 3+ first-half fouls versus the rest would separate them. It matters only for post-mortems.
- NCAAB's game-specific whistle (56% of the stable part): is it rivalry or conference-game intensity, or a crew-by-team interaction? CLA-519 already noted that CLA-344's team term and the crew term point in opposite directions on NO tails, so they belong in one joint model.
- NCAAF has a stable game penalty component (0.31) with no officials. Conference crew assignment is the obvious suspect. Totals barely respond, but yardage props (rushing floors, CLA-321) might. That has not been checked.

## 13. Test plan and forward tests (registered, all log-only)

| ID | Hypothesis | Data and window | Pass rule | Retire rule |
|---|---|---|---|---|
| **F527-NCAAB-LIVE** | `h1_whistle_z` lowers the hit rate of full-game NO Over tails at halftime **relative to the live Kalshi mid** | Live NCAAB total quotes captured at halftime (source on disk unverified [U]); remainder of 2026-27 after the holdout opens under program rules; ≥ 600 games | Forward t ≤ −3.0 vs the live mid, Brier gain vs the mid in ≥ 4 of 5 folds, effect within 2× of 1.3 points per SD | No live NCAAB tape by 2027-02-15, or \|t\| < 1 at 600 games |
| F527-DECOMP | The NBA/NHL/NCAAB crew and team R² hold on unseen 2026-27 games (mechanism; no promotion path) | Games after the seal opens | Crew R² within ±50% of §5 | — |
| F527-NBA-COMP | NBA controlled second-half-on-first-half slope < 0 replicates (mechanism) | Same | Slope < 0 at t ≤ −2 | — |
| F519-NBA, F519-NCAAB | Carried over unchanged from CLA-519 | per CLA-519 | per CLA-519 | per CLA-519 |
| NFL, NCAAF officials | none | — | — | **retired now** |
| MLB | CLA-095 / 355 chain gates | 2027 season | per CLA-095 | forward t < 1 on 2027-11-15 |

Method requirements for every look:
- Information strictly before `decision_ts` (or before the halftime timestamp for live rows).
- Chronological expanding folds.
- Report hit rate, calibration by decile, Brier against the mid, and n legs and n games.
- Cluster standard errors by game, and by date for live rows.
- Cyclic-shift placebo with step 1.
- Log every look in the multiple-testing ledger, and keep one untouched holdout.

## 14. Promotion criteria

All of the following are required before any whistle term can touch a live probability:
1. Forward t ≥ 3.0 on unseen dates against the Kalshi mid, which is the leg probability (CLA-274).
2. Brier gain in ≥ 4 of 5 forward folds.
3. Effect size within 2× of the chain (pre-bet) or of the §6 live slope.
4. A timestamp on the input (pregame crew, or the halftime whistle count) earlier than the decision on ≥ 95% of tagged legs.
5. **Blaine's explicit sign-off.** For F527-NCAAB-LIVE, Blaine must also lift the NCAAB exclusion and approve in-game placement, since live cash-out stays locked off.

Even after promotion, a whistle term may shift a probability by at most ±1.0 point pre-bet or ±2.0 points live. It may never veto a leg, remove *PROT or Protected Picks, change Dabble's 16 legs, or substitute a tighter rung.

## 15. Implementation sketch (pseudocode; the Python prototype is unexecuted)

```
for game in slate:
    g.crew_z     = latest_snapshot_before(slate_date).crew_z(game.crew) if crew_published_before(decision_ts) else None
    g.team_xw_z  = z(expected_whistle(asof_team_rates(game.home, game.away, before=slate_date)))
    g.split_half_valid = SPORT_CONST[sport].h2_on_h1_controlled >= 0
for leg in candidate_legs:                                   # LOG ONLY
    c = SPORT_CONST[leg.sport]
    shift = 0 if leg.family in PLAYER_FAMILIES else clip(c.r_crew * c.oracle[leg.family] * clip(g.crew_z, 2.5), 1.0)
    row = {..., implied_shift_pp: shift, p_shadow: clip01(leg.mid + shift/100), action: "LOG_ONLY",
           prot_lint: "PROT_REQUIRED" if leg.is_yes_player_prop and not leg.is_prot else "OK"}
at halftime (NCAAB only, research):
    z1 = (W_H1 - mu_H1_season_asof) / sd_H1_season_asof
    live_shift = clip(100 * phi(zq(p_base)) * 0.82 * z1 / 11.0, 2.0)  # sign: harmful for NO Over
after grading:
    miss_tag = WHISTLE_CONSISTENT_MISS | INGAME_WHISTLE_MISS | None
```

`CLA-527_scripts/cla527_whistle_state_proto.py` implements this, with a self-test block. Python was refused in this runner, so the file has **not been executed**. The jq programs in the README are the reference.

## 16. Files

`research/claude_architect/reports/CLA-527_scripts/`:
- Extracts:
  - `nba_half.jsonl`: 344 NBA games, per-period fouls, FTA, line scores, close.
  - `nfl_half.jsonl`: 89 games. `cfb_half.jsonl`: 314 games. Both have per-quarter accepted penalties, scores and close.
- Normalised half tables (holdout filtered): `h_nba.jsonl` (344), `h_nhl.jsonl` (600), `h_ncaab.jsonl` (2,106), `h_nfl.jsonl` (80), `h_cfb.jsonl` (313).
- Outputs:
  - `out_rel.json`: §4.
  - `out_live.json`: §6, uncontrolled.
  - `out_ncaab_decomp.json`, `out_ncaab_margin.json`, `out_nhl_decomp.json`, `out_nba_decomp.json`: §5–6.
  - `out_live_wf.json`: walk-forward.
- `README.md`: every jq program verbatim, plus traps.
- `cla527_whistle_state_proto.py`: unexecuted prototype tagger.
