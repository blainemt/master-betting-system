# CLA-596: Live and sharp-market integration, QB scramble rate vs man coverage (NFL-06)

Claude Architect worker 4, 2026-12-28. Research, spec and prototype only. No bets, no RFQs, no production edits, no SQLite, no daemons touched. Scripts, extracts and exact programs: `research/claude_architect/reports/CLA-596_scripts/` (README).

Tags: **[M]** measured in this session with the jq programs in the README; **[C]** carried from an earlier brief (CLA-132, 222, 317, 411, 503, 591), not re-run; **[J]** my judgement; **[P]** production or standing-rule fact.

This is the sixth brief on NFL-06. Five earlier briefs found no pregame effect: validation (CLA-132), prototype (CLA-222), leg rules (CLA-317), post-mortem with true 2026 scramble labels (CLA-411) and cross-sport transfer (CLA-503). This brief asks a different question: does the stat become useful once it is combined with sharp line moves, injury and identity news, or the in-game state, and how should any of these gate or boost a leg before placement?

---

## 1. Bottom line

1. **The sharp market does not move on scramble × man, so steam carries no topic signal [M].** In 2023 (336 team-games with a confirmed starter, Odds API open 2–8 days out → close), the correlations with the open-to-close implied-team-total (ITT) move are: opponent man z −0.04 (t −0.68), the scramble × man interaction +0.03 (t 0.61), and the total move +0.03 (t 0.47). The move also does not predict realised scrambles beyond the QB's own rate (r −0.03). No cell of scramble bucket × man tercile moves more than 0.36 points. There is no hidden market reaction to exploit and none to fear. **`p_shift` for scramble × man stays 0.0, pregame and live.**
2. **Line moves do matter for QB rushing legs, but in both directions and for news reasons, not coverage [M, lead].** With the listed starter confirmed, QB rushing ladder rungs in team-games whose ITT moved by 1+ point (either way) hit 4.1 ± 1.6 pp below the ladder (2,088 rungs, 259 team-games), against +1.1 ± 1.0 in flat games. Same sign in both seasons (2022 −6.0 vs +2.2; 2023 −2.4 vs −0.1). A one-parameter logit offset fitted on one season and scored on the other lowered Brier in both directions (2023: 0.13285 → 0.13144; 2022: 0.11396 → 0.11013). The difference is about z 2.7 and the direction is symmetric (up −3.6, down −3.6), so I read it as "news game, ladder too confident about rushing", not as a scramble effect. It is a **shadow haircut (G3)**, below the t ≥ 3.0 promotion bar.
3. **Identity is the live risk that actually loses QB legs [M + C].** 7 of 137 (5.1%) 2026 ladder rows in the in-game panel priced a quarterback who did not take the snaps. In the 2022–23 data, the 10 team-games with an ITT drop of 2.5+ had QB rushing rungs 11.3 ± 4.8 pp below the ladder. CLA-591's steam alarm (ITT drop ≥ 2.5 = starter change 22 of 32 times) [C] is the gate to reuse. Steam is an identity alarm. It is not a probability shift.
4. **After kickoff a pregame QB rushing probability is stale and badly miscalibrated. A simple re-scaled ladder fixes most of it [M].** For rungs still alive at halftime (570 QB-game × rung states, 100 QB-games, 2026 Weeks 7–16), the pregame ladder priced the over at 18.8% and the over hit 11.8% (Brier 0.1060). Reading the pregame ladder at `(k − yards so far) × 2` cut Brier to 0.0783: a gain of 0.0276 ± 0.0078 (z 3.5), positive in both halves of the sample. At the end of Q3 (scale ×4), the gain was 0.0381 ± 0.0093 (z 4.1). This is structural and has no fitted parameter. It is also the rule CLA-591 left open when it blocked all live NFL legs.
5. **The scaled ladder is over-confident in the last 2–3%, and the first-half scramble count is the live tell [M, lead].** Halftime NO ceilings rated 90%+ hit 96.4% against 97.9% predicted (392 states). When the QB had scrambled at least once in the first half, 9 of 43 QB-games had a miss (−6.4 ± 3.1 pp). With no first-half scramble it was 1 of 53 (+0.9 ± 0.8). The exact hypergeometric chance is p = 0.003. That is the only signal here with this brief's mechanism in it, and it is in-game, not pregame. Man-heavy opponents had misses in 6 of 24 QB-games against 4 of 72 (p = 0.014). All six had scrambled in the first half, though, and within the scrambled group man adds little (p = 0.069). At the end of Q3 the ≥95% NO states hit 97.0% against 99.4% predicted, so the live model needs an over-probability floor (L1 below).
6. **Leading by 7+ at halftime shuts QB rushing down [M, lead].** Second-half QB rushing averaged 1.2 yards when leading by 7+ (27 QB-games) against 7.4 close and 7.5 trailing. Halftime NO ceilings at 90%+ went 118 for 118 in that state. This is a game-script fact, not a coverage one.
7. **What this means for each leg family [J, P]:** QB rushing NO ceilings are barred from Kalshi tickets by the standing order against player NO ceiling traps [P]. The live table is for valuing open tickets, attributing misses after the game and Dabble pre-slate rules, not for adding Kalshi NO legs. QB rushing YES floors need `*PROT` [P], and no priced Protected QB rushing market existed on the Week 16 board [C]. The practical gates are therefore identity (G1), staleness (G2), the moved-line shadow haircut (G3), and a block on live NFL legs until a forward test passes. Nothing here reaches promotion. Protected Picks stay on, `*PROT` stays mandatory on every YES player prop, and Dabble stays at exactly 16 legs.

---

## 2. Data, timing and holdout

| Source | Use | Window |
|---|---|---|
| `data/raw/grading/espn_nfl_*.json` (89 files; 81 after the holdout filter) | Play-by-play with period, clock, text, wallclock; box score | 2026 Weeks 7–16, kickoffs 2026-10-23T00:15Z to 2026-12-27T01:00Z |
| `data/_guardian_backfill/2026-12-26/nfl/nfl_games.csv` | ESPN id → `game_id`, closing spread and total | 2026 |
| `CLA-317_scripts/qr_legs.jsonl` [C] | CLA-132 walk-forward QB rushing ladder (rungs 10–60), floors and NO ceilings by tier | 2022–2026 test seasons |
| `CLA-317_scripts/sctx.json`, `mctx.json` [C] | Expected starter, `sr8`, scramble bucket; defence man z from decoded participation labels | 2021–2026; labels 2023–2025 |
| `CLA-591_scripts/glx.jsonl` [C] | Odds API consensus and Pinnacle open (2–8 days out) and close (≤ 30 min) per team-game, ITT and total move, starter-change flag | 2021–2023 |

**Holdout.** I excluded every game kicking off at or after 2026-12-27 08:00 UTC (midnight PT). The latest kickoff in any output is 2026-12-27T01:00Z, which is Dec 26 at 5:00 PM PT [M]. I opened no result for a Dec 27+ game.

**As-of discipline.** Pregame features are strictly prior: `sr8` comes from earlier games, and the man z is the prior season's (`prev["2026|DEF"]`) for 2026 and the season-to-date figure (`asof["2023|week|DEF"]`) for 2023 [C]. The ladder rows are CLA-132's walk-forward test-season predictions [C]. In-game estimators use only plays up to the checkpoint. The halftime estimator has **no fitted parameter**. The scale factors 2 and 4 are the remaining-time ratios, and scale 1.5 was tried once as a sensitivity check and logged (§8). The G3 offset is fitted on one season and scored on the other.

**In-game panel quality [M].** Play-text rushing matched the box within 3 yards for 139 of 161 starters with 15+ attempts. 101 were exact. The failures are carries missing from ESPN's `drives.previous`. Keeping only QB-games that are within 3 yards and 1 carry of the box, and whose ladder QB is the actual passer, leaves 101 QB-games (100 with alive states). The dropped games averaged 19.1 rushing yards against 12.1 kept, so **the panel under-represents running quarterbacks and its over-rates are biased low** [M]. ESPN text "scrambles" counts 0.81 of the CLA-132 twin's expectation in this panel, so scramble ratios are only comparable within the panel.

---

## 3. Results

### 3.1 Does the sharp market move on scramble × man? (2023) [M]

`mkt2023.jsonl`: 336 team-games with a confirmed starter, an opponent man z (season to date) and Odds API open and close.

| Expected starter bucket × opponent man tercile | Team-games | Mean ITT move (SE) | Mean total move |
|---|---:|---:|---:|
| high × man | 50 | +0.09 (0.11) | +0.10 |
| high × mid | 36 | +0.05 (0.15) | +0.23 |
| high × zone | 49 | +0.18 (0.13) | +0.03 |
| mid × man | 38 | +0.02 (0.13) | −0.02 |
| mid × mid | 21 | −0.18 (0.20) | −0.15 |
| mid × zone | 37 | +0.11 (0.16) | +0.27 |
| low × man | 36 | −0.04 (0.17) | +0.12 |
| low × mid | 19 | −0.36 (0.25) | −0.88 |
| low × zone | 50 | +0.12 (0.11) | +0.13 |

| Correlation (n = 336) | r | t |
|---|---:|---:|
| opponent man z vs ITT move | −0.037 | −0.68 |
| opponent man z vs total move | +0.026 | +0.47 |
| man z × (`sr8` − 0.05)·100 vs ITT move | +0.034 | +0.61 |
| `sr8` vs ITT move | +0.113 | +2.07 |
| ITT move vs realised scrambles − `sr8`·32 | −0.028 | −0.52 |
| man z vs realised scramble residual | −0.006 | −0.11 |
| interaction vs realised scramble residual | +0.040 | +0.74 |

Reading [J]: the market neither trades the matchup nor reveals hidden information about scrambles through its moves. The `sr8` correlation (t 2.07, one of seven tests) says mobile QBs' teams drift up slightly, which is not significant after correction. Combined with CLA-411's null on true 2026 labels [C], no "steam confirms the matchup" boost is possible, because there is no matchup effect for steam to confirm.

### 3.2 Sharp moves and QB rushing legs (2022–2023) [M]

`qr_mv.jsonl`: 10,834 CLA-132 ladder rows (7,936 rungs, 2,451 NO ceilings, 447 floors) joined to the sharp move of the QB's own team. Residual = hit − ladder p, clustered by team-game.

| Rungs (all) by ITT move | Rungs | Team-games | Residual pp (SE) |
|---|---:|---:|---:|
| down ≤ −1 | 1,224 | 152 | −3.6 (2.1) |
| flat | 5,624 | 701 | +0.9 (1.0) |
| up ≥ +1 | 1,088 | 135 | −3.6 (2.1) |

| Confirmed starter (`ok` = 1) | Rungs | Team-games | Residual pp (SE) |
|---|---:|---:|---:|
| flat (abs move < 1) | 5,176 | 645 | +1.1 (1.0) |
| moved (abs move ≥ 1) | 2,088 | 259 | **−4.1 (1.6)** |
| 2022 flat / moved | 2,672 / 976 | 332 / 120 | +2.2 (1.4) / −6.0 (2.1) |
| 2023 flat / moved | 2,504 / 1,112 | 313 / 139 | −0.1 (1.5) / −2.4 (2.3) |
| high scrambler flat / moved | 1,848 / 784 | 231 / 97 | −2.0 (1.9) / −6.3 (3.2) |
| mid flat / moved | 1,680 / 696 | 210 / 87 | +3.1 (1.8) / −5.5 (2.5) |
| low flat / moved | 1,648 / 608 | 206 / 76 | +2.5 (1.3) / +0.4 (2.1) |

Moved games by rung (confirmed starter, 259 team-games each): 10+ −8.6 (2.7), 15+ −5.3 (2.6), 20+ −3.0 (2.4), 25+ −2.5 (2.3), 30+ −3.1 (2.2), 40+ −3.1 (1.8), 50+ −3.8 (1.5), 60+ −3.5 (1.2). 261 of 908 team-games (28.7%) moved by 1+ point.

The same split by **total** move (abs ≥ 1.5): moved −3.2 (1.5), flat +0.9 (1.0).

Leg families by move, confirmed starter:

| Family | Flat: hit vs p (n) | Moved: hit vs p (n) |
|---|---|---|
| YES floors (all tiers) | 88.7 vs 86.2 (292) | 83.5 vs 86.5 (115), −3.0 ± 4.8 |
| NO ceilings, 90% tier | 89.7 vs 92.5 (516), −2.8 ± 1.3 | 92.4 vs 92.5 (210), −0.2 ± 1.8 |

**Walk-forward offset (G3).** `logit(q) = logit(p) + b` on moved rows only. Fitted on 2022, b = −0.560. Fitted on 2023, b = −0.199. Scoring 2023 with the 2022 fit took Brier from 0.13285 to 0.13144 (1,112 rows). Scoring 2022 with the 2023 fit took it from 0.11396 to 0.11013 (976 rows). The prototype uses the mean, −0.38.

Reading [J]: the symmetric sign (up and down both −3.6) argues against a "the market knows the QB will run less" story, and for "news games are noisier and the ladder is too sure". Typical news games are a QB listed questionable who plays, a weather change, or an opponent injury. The low-scrambler bucket shows no effect, which fits a story where the haircut matters only when there is rushing to lose. The ladder already over-rates low rungs [C: CLA-317]. This is a second, separate source of over-confidence and an operational lead: a shadow haircut, with no live use.

### 3.3 Identity and steam [M + C]

- **Starter mismatch in 2026 [M].** In the in-game panel, 7 of 137 ladder rows (5.1%) were for a QB who did not take the snaps: Brissett priced, Minshew played; Huntley/Fagnano; Maye/DeVito; Smith/Klubnik; Penix/Dalton; Daniels/Mariota; Johnson/Slovis. Any QB-dependent leg on those games was a wrong-identity leg.
- **Steam alarm [M].** In 2022–23, the 10 team-games with an ITT drop of 2.5+ had QB rushing rungs at −11.3 ± 4.8 pp (80 rows). With the starter confirmed it was −18.3 ± 5.5 (6 team-games); with a changed starter, −0.8 ± 5.3 (4). The counts are tiny. They agree in direction with CLA-591's alarm, where a drop of 2.5+ was a starter change 22 of 32 times [C].
- **Starter changed (`ok` = 0) [M].** The ladder rungs for the quarterback who actually started were calibrated (−0.4 ± 2.6, 84 team-games). The cost of a change is the void or wrong-player problem, not a miss on the new starter's ladder. Caveat [C, CLA-132]: these rows were selected on the realised starter, so they cannot show the pregame identity error.
- **Sharp-line freshness [C, CLA-591].** At the close, Pinnacle's `market_last_update` is a median 9–10 minutes old, and 2 of 1,674 were over 20 minutes. Over 20 minutes in the last 3 hours means our capture is stale.
- **Injury-feed latency [C, CLA-114].** Kalshi lags ESPN injury news by 10–20 minutes, so the injury and inactive feed, not steam, is the primary identity check. Steam is the backstop.

### 3.4 In-game: re-pricing alive QB rushing rungs [M]

**Estimator L1 ("scaled ladder").** For rung k with y yards so far and a fraction f of regulation left, `p_over = Ladder(k' = (k − y) / f)`. `Ladder` is the QB's own pregame rung curve, logit-interpolated between rungs, anchored at (0, 0.995), and extrapolated past 60 from the 50–60 slope. At halftime f = 0.5 (scale 2); at the end of Q3 f = 0.25 (scale 4). A rung already reached has p_over = 1.

Halftime, 570 alive states (100 QB-games; 67 overs, 11.8%):

| Estimator | Mean p_over | Brier |
|---|---:|---:|
| Pregame ladder, unchanged | 18.8% | 0.1060 |
| Scaled ladder, scale 1.5 (sensitivity) | 18.6% | 0.0893 |
| **Scaled ladder, scale 2** | 13.4% | **0.0783** |

Brier gain of scale 2 over the pregame ladder, clustered by QB-game: **0.0276 ± 0.0078** (Weeks 7–11: 0.0366 ± 0.0118; Weeks 12–16: 0.0165 ± 0.0094).

Calibration, halftime, scale 2:

| p_over bin | States | Mean p | Hit |
|---|---:|---:|---:|
| < 5% | 336 | 1.3% | 2.1% |
| 5–10% | 56 | 7.3% | 12.5% |
| 10–20% | 59 | 14.3% | 16.9% |
| 20–40% | 55 | 29.5% | 20.0% |
| 40%+ | 64 | 67.6% | 50.0% |

The same bins under the unchanged pregame ladder: 2.1/1.1, 7.1/3.6, 14.2/15.2, 28.5/17.9, 55.6/28.7 (mean p / hit). By rung (hit, pregame, scaled): 15+ 25.3 / 35.1 / 29.8; 20+ 17.6 / 26.6 / 19.7; 25+ 16.0 / 20.4 / 13.6; 30+ 8.2 / 16.7 / 11.6; 40+ 4.0 / 10.3 / 5.8; 50+ 2.0 / 6.5 / 2.4.

End of Q3, 540 alive states (37 overs, 6.9%): pregame Brier 0.0901, scaled ×4 0.0520, gain **0.0381 ± 0.0093**. Mean p_over 6.1% against a hit rate of 6.9%.

**The tail is too thin [M].** NO-side states rated 95%+ (p_over ≤ 5%):

| Checkpoint | States | Predicted NO | NO hit | QB-games with a miss |
|---|---:|---:|---:|---:|
| Halftime | 336 | 98.7% | 97.9% | 7 states (Ward, Lawrence, Penix ×2, Rodgers, Daniels, Mahomes) |
| End of Q3 | 439 | 99.4% | 97.0% | 13 states in 6 QB-games (Darnold, Lawrence, Penix, Rodgers, Mahomes, Rattler) |

Every end-of-Q3 miss needed 8–23 yards, which one scramble or a long run can produce. L1 therefore carries an **over-probability floor**: p_over ≥ 2.0% at halftime and ≥ 3.0% at the end of Q3 whenever the yards still needed are ≤ 25. The two floor values are new versions in the ledger (§8).

Timing [M]: from the first play's wallclock to the first Q3 play is a median 100 minutes (p10 91, p90 110, 81 games). The halftime check therefore runs about 100 minutes after kickoff, and live state older than 60 seconds is rejected, as in `live_state.check` [P].

### 3.5 In-game subgroups: scrambles, man, margin [M]

Halftime NO ceilings rated 90%+ by the scaled ladder (392 states, 96 QB-games; 10 QB-games with a miss). The residual is NO hit − predicted NO, clustered by QB-game.

| Subgroup | States | QB-games | QB-games with a miss | Residual pp (SE) |
|---|---:|---:|---:|---:|
| All | 392 | 96 | 10 | −1.4 (1.2) |
| Scrambled 0 times in 1H | 266 | 53 | 1 | +0.9 (0.8) |
| **Scrambled ≥ 1 in 1H** | 126 | 43 | 9 | **−6.4 (3.1)** |
| Opponent man-heavy (prior-season z ≥ +0.43) | 88 | 24 | 6 | −7.7 (4.1) |
| Not man-heavy | 304 | 72 | 4 | +0.4 (0.8) |
| Man-heavy and scrambled ≥ 1 | 55 | 17 | 6 | −13.4 (5.9) |
| Leading by 7+ at half | 118 | 26 | 0 | +1.8 (0.2) |
| Not leading by 7+ | 274 | 70 | 10 | −2.8 (1.7) |
| Weeks 7–11 / 12–16 | 218 / 174 | 53 / 43 | 7 / 3 | −3.0 (2.0) / +0.5 (1.0) |

Exact hypergeometric tails at the QB-game level (96 QB-games, 10 with a miss): scrambled ≥ 1, 9 of 43, p = 0.0028. Man-heavy, 6 of 24, p = 0.014. Man-heavy within the scrambled group, 6 of 17 out of 9 of 43, p = 0.069.

Over-side residuals on all 570 halftime states (hit − scaled p): man +2.1 (5.3), mid −4.8 (2.3), zone −1.6 (2.8). High scrambler × man-heavy +7.6 (13.6), 8 QB-games. Leading by 7+ −6.4 (1.6), close +1.3 (3.2), trailing by 7+ −2.2 (4.4). End of Q3 by man tercile (hit vs scaled p): man 9.9 vs 6.6% (131 states), mid 4.1 vs 6.0% (170), zone 7.1 vs 6.0% (239).

Reading [J]: the first-half scramble count is the in-game evidence the pregame ladder cannot have. It shows whether the QB is healthy enough to run and whether the rush lanes are open today. Man coverage shows up only through it. That fits the mechanism: man defenders turn their backs, so lanes open when the QB breaks the pocket. But whether he breaks the pocket is the QB's own decision, and the pregame rate does not predict it beyond his history [C: CLA-411]. Weeks 12–16 do not reproduce the Weeks 7–11 deficit (+0.5 vs −3.0), so the lead has to be pre-registered and tested forward, not adopted.

### 3.6 Scramble persistence within a game [M]

99 QB-games with `sr8`. Scrambles per game 1.47 (text count): 0.76 in 1H, 0.72 in 2H, against 0.88 expected in 2H from `sr8` × 2H dropbacks. Correlation of 1H with 2H scrambles 0.28; of the residuals against expectation, 0.22.

| Group | QB-games | 2H scrambles | 2H expected | Ratio |
|---|---:|---:|---:|---:|
| 0 scrambles in 1H | 52 | 0.46 | 0.72 | 0.64 |
| 1 | 26 | 1.00 | 1.00 | 1.00 |
| 2+ | 21 | 1.00 | 1.13 | 0.89 |

| Opponent | QB-games | 1H ratio | 2H ratio |
|---|---:|---:|---:|
| Man-heavy | 28 | 1.28 | 0.88 |
| Middle | 29 | 0.46 | 0.76 |
| Zone-heavy | 42 | 0.67 | 0.80 |

| Halftime margin | QB-games | 1H dropbacks | 2H dropbacks | 2H scrambles | 2H rush yards |
|---|---:|---:|---:|---:|---:|
| Close | 50 | 19.9 | 17.3 | 0.84 | 7.4 |
| Leading by 7+ | 27 | 21.4 | 14.3 | 0.37 | 1.2 |
| Trailing by 7+ | 22 | 18.7 | 22.2 | 0.86 | 7.5 |

Reading [J]: a QB with no first-half scramble runs well under his rate after the break (0.64), which is what drives the s1 = 0 NO-ceiling safety in §3.5. The man-heavy first-half excess (1.28) does not carry into the second half (0.88), so it is first-half noise, not a persistent matchup. Trailing teams throw more but do not scramble more per game. Leading teams stop.

---

## 4. Impact on winning each leg family

| Family | What this brief changes | Status |
|---|---|---|
| **Protected star floors** (`*PROT` YES QB rushing; QB passing; own receivers) | No scramble × man shift. Identity gate G1 and staleness gate G2 apply to every QB-dependent YES leg. G3 moved-line haircut on QB rushing YES is a shadow lead. No priced Protected QB rushing market on the Week 16 board [C], and `*PROT` YES legs need 96c+ [C], so QB rushing floors are rarely placeable. Do not pair a QB rushing floor with the same team's receiver floor: the joint is −0.11 [C: CLA-317] | G1/G2 spec; G3 shadow |
| **Right-tail breakouts** (QB rushing 40+/50+ YES) | The pregame ladder over-rates the 40+ tail (CLA-317 [C]) and the haircut grows on moved lines (§3.2: 40+ −3.1, 50+ −3.8). Live, a first-half scramble plus 15+ yards keeps the tail alive. Only a shadow logger; YES needs `*PROT` [P] | Shadow |
| **QB rushing NO ceilings** | Barred from Kalshi tickets by the standing order against player NO ceiling traps [P]. For Dabble "Less" legs, keep CLA-411's rule of NO ceilings at 50+ only [C]; moved-line games did not hurt the 90% tier (92.4 vs 92.5) | No change |
| **Independent extreme tail-total / spread boosters** | Steam on the total after a starter change is the mispricing case: re-read the current consensus total at placement and never set a tail rung off the open (CLA-591 [C]). The CLA-317 lead with two top-third scramblers [C] was not re-tested here (no new data) | Reuse CLA-591 rule |
| **Dabble 16-leg accuracy** | Dabble slips are pregame, so the live table does not apply. Run G1 and G2 on every QB-linked Dabble leg at slip build. The slip stays at exactly 16 legs: a blocked QB leg is replaced by the next qualifying leg, never left as a 15-leg slip [P] | G1/G2 |
| **Combo multiplier efficiency** | When an ITT moved ≥ 1, QB-dependent legs on that team share the news risk. Cap them at one QB-dependent leg per moved team per ticket (shadow rule G3b). If a safer ceiling rung is at its exposure cap, switch to a different player rather than a tighter rung [P] | Shadow |
| **Pre-bet audit** | Each QB-linked leg row records listed vs expected QB, starter-confirmation source and stamp, ITT open/now, sharp age, and the gate verdict (§6). The immutable pre-bet snapshot keeps them [P] | Spec |
| **Post-mortem** | Halftime and end-of-Q3 re-valuation of every open QB rushing leg (L1), 1H scrambles, margin, so a miss is attributed to identity, news game, late scramble or ordinary variance. Feeds cash-out research only; live auto-cash-out stays locked OFF [P] | Spec |

---

## 5. Integration spec: timing, staleness, gates

### 5.1 Timeline (PT; Odds API credit cost per CLA-591's budget, under 1,000 credits a week on the 5M plan [C])

| When | Pull | Compute | Output |
|---|---|---|---|
| Tue–Wed | Odds API featured (spreads, totals; consensus + Pinnacle) for games 2–8 days out | `itt_open`, `total_open` per team | Open snapshot, kept immutable |
| Wed–Sat, every 6 h | Featured odds; nflverse weekly; ESPN injury report | `itt_move`, `total_move`; expected starter, `sr8`, bucket; opponent man z (prior season, informational) | `steam_flag` ∈ {none, watch, alarm} |
| Game day from T−3 h, every 15 min | Featured odds + Pinnacle `market_last_update`; injury/inactive rows with timestamps; Kalshi listing for QB markets | G1, G2, G3 | Gate verdict per QB-dependent leg |
| T−90 to T−60 min (inactives) | Official inactive list | `starter_confirmed` | Re-run G1; final pre-bet snapshot |
| Kickoff onward | ESPN summary every 60 s (live state); no NFL legs placed | — | BLOCK (CLA-591 G1) |
| Halftime (~100 min after kickoff) and end of Q3 | Live state ≤ 60 s old | L1 re-price of every open QB rushing leg; L2/L3 flags | Shadow row only |
| Final + 1 day | nflverse PBP (true `qb_scramble`), box | Post-mortem attribution | Shadow row closed |

### 5.2 Staleness (G2)

- In the last 3 hours before kickoff, a sharp line with Pinnacle `market_last_update` older than 20 minutes, or missing → `UNVERIFIED` (CLA-591 baseline [C]).
- Open line must be 2–8 days before kickoff. Take kickoff from the latest row of the event, because rescheduled games carry conflicting `commence_time` [C].
- Injury row older than the last team report, or no inactive list within 60 minutes of kickoff → `starter_confirmed = false`.
- Live state or Kalshi quote older than 60 seconds → reject, as in `live_state.check` [P]. Check the tape for a stale score first (CLA-124 trap [C]).

### 5.3 Gate table

| Gate | Applies to | Condition | Action | Evidence |
|---|---|---|---|---|
| P0 topic | all | scramble × man | `p_shift = 0.0`, never a veto or bonus | §3.1; CLA-132/317/411 [C] |
| Standing | YES player props | not `*PROT` | BLOCK | [P] |
| G1 identity | QB-dependent legs (QB props, own receivers, own TDs, own team total/side) | listed QB ≠ expected starter, or QB not on listing | BLOCK | §3.3 (5.1% mismatch) |
| G1 steam alarm | same | `itt_move` ≤ −2.5 and starter not confirmed | BLOCK | CLA-591 [C]; §3.3 |
| G1 steam watch | same | `itt_move` ≤ −1.5 and starter not confirmed | FLAG | CLA-591 [C] |
| G2 staleness | all NFL legs | §5.2 | UNVERIFIED | CLA-591 [C] |
| G3 moved-line (lead) | QB rushing YES / rungs | abs `itt_move` ≥ 1, starter confirmed | shadow `p_shadow = invlogit(logit(p) − 0.38)`; no action change | §3.2 |
| G3b concentration (lead) | tickets | > 1 QB-dependent leg on a moved team | shadow FLAG | [J] |
| Live | all NFL | after kickoff | BLOCK | CLA-591 [C] |
| L1 live re-price | open QB rushing legs | halftime / end Q3 | p_over = scaled ladder with floor | §3.4 |
| L2 live flag (lead) | open QB rushing NO / ceilings | 1H scrambles ≥ 1 (L2b: and opponent man z ≥ +0.43) | shadow FLAG | §3.5 |
| L3 live flag (lead) | same | leading by 7+ at half | shadow "safer" note | §3.5–3.6 |

### 5.4 Pseudocode (implemented in `cla596_scramble_live_gate.py`, not executed)

```
pregame_gate(leg, ctx):
    if leg is YES player prop and not leg.protected: BLOCK
    if ctx.listed_qb != ctx.expected_qb: BLOCK "QB_NOT_EXPECTED"
    mv = itt_now - itt_open                          # open = 2-8 days out
    if leg.qb_dependent and not ctx.starter_confirmed:
        if mv <= -2.5: BLOCK "steam alarm"
        elif mv <= -1.5: FLAG "steam watch"
    if mins_to_kickoff <= 180 and (sharp_age_min is None or > 20): UNVERIFIED
    p_shift_scramble_man = 0.0
    if leg.market == rush_yds and abs(mv) >= 1 and starter_confirmed:
        p_shadow = invlogit(logit(p_over) - 0.38)     # shadow only
    return verdict

live_p_over(ladder, k, y, checkpoint):
    if y >= k: return 1
    scale = 2 if checkpoint == "H2" else 4
    p = Ladder(ladder, (k - y) * scale)              # logit-interp, anchor (0, .995)
    if k - y <= 25: p = max(p, 0.020 if H2 else 0.030)
    return p

live_gate(...):  BLOCK always (no live NFL legs); log p_live, L2/L3 flags in shadow row
```

---

## 6. Shadow-output schema `cla596.scramble_live.v1`

One row per QB-dependent leg per ticket (or per Dabble slip leg), written at pre-bet snapshot time and updated at halftime, end of Q3, and after the final.

```json
{"schema": "cla596.scramble_live.v1",
 "ticket": "KXMVE...", "label": "D28W1_250", "slate_date": "2026-12-28", "venue": "kalshi|dabble",
 "leg": {"ticker": "...", "market": "rush_yds|pass_yds|recv|anytime_td|team_total|side|total",
         "side": "yes|no", "k": 25, "ask": 0.91, "mid": 0.90, "p_model": 0.92, "protected": true},
 "identity": {"listed_qb": "...", "expected_qb": "...", "starter_confirmed": true,
              "confirm_src": "inactives|team_report|espn", "confirm_ts": "2026-12-28T16:31:00Z"},
 "sharp": {"itt_open": 23.5, "itt_now": 22.0, "itt_move": -1.5, "total_move": -1.0,
           "sharp_book": "pinnacle", "sharp_age_min": 9.0, "snapshot_age_min": 4.0, "n_books": 9,
           "steam_flag": "none|watch|alarm"},
 "topic": {"own_sr8": 0.061, "own_scramble_bucket": "high", "opp_man_z_prev": 0.66,
           "opp_man_tercile": "man", "p_shift_scramble_man": 0.0},
 "gates": {"G1": "PASS", "G2": "PASS", "G3_p_shadow": 0.89, "G3b": "PASS", "verdict": "PASS",
           "mins_to_kickoff": 95},
 "live": [{"checkpoint": "H2", "ts": "...", "state_age_s": 12, "yards_so_far": 9, "scrambles_1h": 1,
           "margin": -3, "p_over_live": 0.21, "L2": true, "L2b": true, "L3": false}],
 "result": {"final": 31, "hit": true, "true_scrambles": 3, "scramble_yds": 22,
            "attribution": "identity|news_game|late_scramble|variance|none"}}
```

Every field is either known before the timestamp it is written at, or sits in `live` or `result` with its own timestamp. A post-mortem can therefore recompute any gate without look-ahead.

---

## 7. Promotion criteria (all forward, shadow first, Blaine's sign-off required)

| Item | Forward requirement | Kill |
|---|---|---|
| P0 (`p_shift = 0`) | Stays. Re-open only if a new season's true labels give an interaction with t ≥ 3.0 on QB rushing residuals | — |
| G1 identity BLOCK | Already supported by CLA-591 [C]. Forward: blocked legs' realised void/miss rate ≥ 5 pp worse than passed legs over ≥ 15 alarm team-games, t ≥ 3.0 clustered by team-game | Precision < 50% over 15 alarms |
| G3 moved-line haircut | ≥ 300 moved team-games of forward QB rushing rungs (about one season), Brier improvement of the frozen −0.38 offset with t ≥ 3.0 clustered by team-game, and same sign in each half. Then paper single contracts ($1–$2.50 notional, no live stake) before any ticket use | Forward residual on moved rows ≥ 0 |
| L1 live re-price | Already structural (z 3.5 / 4.1 Brier gain). Promote as the **valuation** of open legs for the post-mortem and cash-out research after one more forward half-season with the floors frozen. It authorises no live bet; live NFL legs stay BLOCKED unless Blaine changes that | Floors miss calibration at ≥ 95% NO by > 2 pp over ≥ 300 states |
| L2 scramble-in-1H flag | Pre-registered here. Forward: ≥ 60 QB-games with scrambles ≥ 1 and 90%+ NO states, miss-rate difference vs 0 scrambles with exact p < 0.001 (≈ t 3.0) | Exact p > 0.05 at 60 QB-games |
| L2b man-heavy add-on | Only if L2 passes; then the conditional man test within the scrambled group with exact p < 0.001 | Conditional p > 0.2 at 40 QB-games |
| L3 leading-by-7 | Lead only; it concerns NO ceilings, which Kalshi tickets cannot use [P] | — |

Every version above, including the threshold and floor values, goes into the multiple-testing ledger. The Dec 27+ games stay sealed for the untouched holdout.

---

## 8. Multiple-testing ledger (this session)

About 100 cells were inspected [M]:

- In-game estimators: pregame, scale 2, scale 1.5, scale 4 at end of Q3; two floor values proposed (4 estimator versions plus 2 floor versions).
- In-game subgroup cells: s1 × 3, man × 3, margin × 3, bucket × 4, high × man, and the NO-90 contrasts (man, s1, lead, man × s1, week halves; 10 cells). End of Q3: man × 3. Persistence: s1 × 3, man × 3, margin × 3.
- Market (2023): 9 move cells and 7 correlations.
- QB rushing × moves: about 45 cells (move bins, total bins, ceiling and floor splits, starter flag, alarm, season × move, bucket × move, rung × move), plus 2 walk-forward offset runs.

At a family-wise 5% level, about 100 looks need p ≈ 0.0005 (|z| ≈ 3.5). Only the structural Brier gains of L1 clear that bar (z 3.5 at halftime, 4.1 at end of Q3), and they have no fitted parameters. The L2 scramble flag (exact p 0.0028), the G3 moved-line haircut (z ≈ 2.7), the man-heavy cell (p 0.014) and the leading-by-7 cell (exact p 0.035; see §9) do not clear it. They are pre-registered leads.

---

## 9. Red team (Maya) and limits

- **Small in-game panel.** 100 QB-games from 81 games, Weeks 7–16 of one season. The ESPN parse drops more running QBs (19.1 vs 12.1 yards), so over-rates are biased low and the true NO-ceiling deficit is probably larger than measured [M].
- **Cells with zero variance.** "Leading by 7+, 118 of 118" has an SE near 0.2 only because every leg hit. The exact hypergeometric chance of 0 misses in 26 QB-games, given 10 of 96 overall, is 0.035 [M]. It is not a z ≈ 9 result, so treat it as a lead (CLA-317 trap [C]).
- **L1 versus a live market.** The scaled ladder beats a stale pregame number, which any live update would. I have no Kalshi in-game mids for NFL QB rushing to compare against, and the price-anchor rule (mid is the leg probability [C]) means a live Kalshi mid would likely beat L1. L1's use is valuing open legs and post-mortems, not finding edge.
- **G3 confounders.** The moved-line rows overlap with QB-questionable weeks. The ladder was built on realised starters (CLA-132 trap [C]), so part of the haircut may be playing-hurt cases the ladder could never see. The symmetric up/down sign is unexplained.
- **Man labels.** No 2026 labels exist. The prior season's man z persists at about 0.47 year to year [C], so the 2026 man tercile is a noisy proxy, and any man result here is attenuated.
- **No Python.** All numbers come from jq. The Python prototype mirrors the jq `lp` function line for line, but it has not been run or tested.
- **External facts.** Odds API credit costs and the 5M plan come from repo notes [C], not from a live check. Web access is withheld in this runner.
