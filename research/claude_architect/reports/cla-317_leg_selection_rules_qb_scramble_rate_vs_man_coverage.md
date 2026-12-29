# CLA-317 — Leg-selection rules: QB scramble rate vs man coverage

Claude Architect, Worker 7. Written 2026-12-27 (PT). Research and specification only: no production code, database, order, RFQ, daemon or commit was touched, and no result for a game on or after December 27 was opened. Catalog item NFL-06 (`research/discovery/niche_micro_stats_catalog.md:44`). This is the third brief on the stat, after CLA-132 (walk-forward validation, verdict reject) and CLA-222 (shadow prototype).

**Decision.** The scramble-versus-man matchup earns no inclusion rule and no probability shift. The man/zone labels were read here for the first time in this lane, and they say a man-heavy opponent adds about a tenth of a scramble and one to two rushing yards per game, with no extra effect for quarterbacks who scramble a lot. The legs the idea points at are also not on the board: in the Week 16 pre-game capture no quarterback rushing YES rung had a mid of 85% or better, and the Protected rushing series had no priced quarterback market. What the study does give is a set of rules for quarterback rushing legs as a class and for how they sit beside other legs. All of them are proposals for Blaine. Nothing here is live.

**How the numbers were produced.** This runner refuses Python and DuckDB. Every number marked [M] was printed by a single-line `jq` program listed in `CLA-317_scripts/README.md`. The man/zone labels were decoded from the three participation parquet files with `od` and `jq`; row and null counts match the file footers. The Python in §6 is a specification and was not executed.

Evidence labels: **[M]** measured in this run, **[C]** cited from an earlier report, **[P]** proposed, not tested.

---

## 1. Summary

1. **Man coverage barely moves scrambling [M].** Against a defence in the top third for man rate, quarterbacks scrambled 2% (prior-season label) to 7% (same-season label to date) more than their own rate predicts; against the bottom third, 4% to 1% less. The top-minus-bottom difference is 0.13 and 0.16 scrambles a game (z about 1.4 both ways) and 2.4 and 1.2 rushing yards against the quarterback's own last-8 average.
2. **There is no scramble × man interaction [M].** The interaction score on the rushing ladder is z 0.48 with prior-season labels and −0.23 with as-of labels. High scramblers facing man-heavy defences scrambled at 1.03 and 0.99 of expectation.
3. **Quarterback rushing floors are few and this stat cannot choose among them [M].** Five seasons give 167 floors rated 90%+ (hit 90.4% against 91.5% rated), 296 at 85%+ (87.2% against 87.2%) and 442 at 80%+ (80.1% against 82.8%). All but 3 of the 167 belong to top-third scramblers. By man tercile the signs conflict between the 80% and 90% panels.
4. **Nothing is placeable today [M, C].** In the Week 16 pre-game capture, 0 of 92 tight YES quotes on quarterback rushing had a mid of 85% or better (the highest was 83.5c), and `KXNFLRSHYDSPROT` held no priced quarterback market. The only 85%+ quarterback rushing legs on the board were 19 NO ceilings.
5. **NO ceilings under the 50 rung are over-rated by the ladder [M].** The tightest ceiling rated 90%+ hit 89.6% under the 50 rung against 92.5% rated (1,304 legs, z −3.44) and 94.0% against 92.3% at 50 and above (449 legs). Against man-heavy defences ceilings ran 3.7 and 4.5 points short (z −2.1 and −2.3). The scramble bucket does not explain the shortfall.
6. **Right-tail breakouts are over-rated most where the idea looks best [M].** YES at the 40, 50 and 60 rungs hit 18.0% against a ladder 22.3% (z −4.2). For top-tenth scramblers it is 25.0% against 35.1% (z −4.8), and a man-heavy opponent does not close the gap (22.6% against 30.6%).
7. **Receiver and passing floors do not depend on the scramble bucket [M].** No cell reaches |z| 1.96 at the 80% and 85% floors. At 90% the top third runs 1.6 points short (z −1.6) with opposite signs by period: +0.5 in 2022–24 and −6.1 in 2025–26 (z −2.9). It is a logged lead, not a rule.
8. **New dependence finding [M].** A quarterback rushing floor is negatively tied to his own receivers' floors: −0.111 ± 0.040 (z −2.75, 726 pairs), negative in all five seasons and for each of the eight quarterbacks with the most pairs. It costs about 1.3 points of joint probability per pair. His rushing floor and his own passing floor are independent (−0.018 ± 0.044). NO ceilings are independent of everything measured.
9. **Exit risk is higher for the heaviest scramblers, not significantly [M].** An expected starter in the top tenth leaves with under half his team's dropbacks in 4.4% of the games he plays (14 of 320) against 2.0% for the bottom third (13 of 637), z 1.8. When that happens his rushing floors hit 58% (80%+ panel) and 73% (90%+ panel).
10. **Booster lead [M].** Games with two top-third scramblers finished within 14 points of the closing total 80.7% of the time against a 73.9% base (+6.8 ± 3.1, 192 games); games with two bottom-third scramblers 69.7% (99 games). Same sign in both periods for the first group. Logged for a forward test.
11. **Real tickets [M].** Six of 48 December NFL tickets held a quarterback rushing leg: seven NO ceilings under the 50 rung and one YES on the unprotected series. That YES leg was Josh Allen 30+ at 84c against Denver, the most man-heavy defence of the prior season, with Allen in the top third of scramblers. It is the matchup the idea favours, and it missed.
12. **Rules proposed (§4).** No bonus from scramble or man fields; quarterback rushing YES only on a priced Protected market at the requested floor, rated by a tight mid and never by the ladder; no right-tail quarterback rushing legs on model rating; NO ceilings only at 50+, never against a man-heavy defence, never in game; a rushing floor kept off tickets that hold the same quarterback's receiver floors or a same-game NO-Over total; one rushing leg per quarterback; switch players, never tighten a rung, when a cap binds. Protected Picks and `*PROT` on every YES player prop are unchanged. Dabble slips stay at exactly 16 legs.
13. **Promotion (§9).** No statistical rule here reaches a forward t of 3.0 and several cannot within a season at the rate these legs appear. The restrictions are offered because they cost nothing: the leg class they restrict is almost empty.

---

## 2. Data, panels and timing guards

| Source | Use | Coverage |
|---|---|---|
| `CLA-132_scripts/wf2.jsonl` | Walk-forward quarterback rushing ladder, rungs 10 to 60, base probability `p0`; each test season fitted on earlier seasons | 2022–2026, 19,688 rung rows |
| `CLA-222_scripts/feat_asof.jsonl` | As-of scramble rate `sr8`, expected scrambles, defence scramble index, realised scrambles (label-free count) | 3,157 starts, 2020–2026 |
| `CLA-222_scripts/shadow_nfl06_2026w16.jsonl` | Week 16 quarterback rushing ladder with Kalshi quotes captured Dec 26 18:20 UTC, before those games kicked off | 350 rows, 10 games |
| `CLA-312_scripts/ctx.json`, `fl_all.jsonl`, `ql.jsonl` | Expected starter per team-game; walk-forward receiver floors; quarterback passing floors | 2022–2026 |
| `CLA-312_scripts/led_nfl.jsonl` | 422 NFL ticket-leg rows on 48 placed tickets | Dec 6–Dec 25 slates |
| `CLA-081_scripts/gm.jsonl` | Closing totals and final scores | 2020–2026 |
| `research/nfl_specialist/ns9_cos028/raw/pbp_participation_{2023,2024,2025}.parquet` | `defense_man_zone_type` per play | Decoded in this run |

**Man/zone labels [M].** Three snappy files, one row group each: 46,168, 45,919 and 45,184 plays; 285 games a season. Decoded row and null counts equal the footers. Labels sit on pass plays only (about 49% of rows). The league man share of labelled plays is 42.3%, 49.3% and 31.9% by season, so the level is not comparable across seasons and is higher than the man rates usually quoted. Every use below ranks defences inside one season. The ranking looks right: Denver, Philadelphia, Chicago and Detroit lead the latest season (45.0% to 42.6%); Minnesota and Green Bay trail (19.0%, 20.8%). A defence's standardised man rate correlates 0.48 and 0.46 with its next season (32 defences each).

**Feature definitions (all known before kickoff).**

| Name | Definition |
|---|---|
| `sr8` | Scrambles ÷ dropbacks over the quarterback's last 8 qualifying games, shrunk with 5 scrambles in 100 dropbacks [C: CLA-132]. Scrambles are the label-free count: team dropbacks − pass attempts − sacks |
| Scramble bucket | Thirds of `sr8` using cut points from all starts in earlier seasons. For 2026: low under 0.0389, high from 0.0571; top tenth from 0.0802 |
| Expected starter | The team's primary passer in its previous game [C: CLA-312]. If he did not start, his latest earlier `sr8` is used |
| Defence scramble index | Scrambles allowed ÷ expected over the defence's last 8 games [C: CLA-132]; "leaky" at z ≥ +0.43, "stingy" at z ≤ −0.43 |
| `man_prev_z` | The defence's regular-season man share of labelled plays in the previous season, standardised across that season's 32 defences. Test seasons 2024–2026 |
| `man_asof_z` | The same share over the defence's earlier games this season (4 or more), standardised across defences as of that week. Test seasons 2023–2025 |
| Man tercile | Man-heavy at z ≥ +0.43, zone-heavy at z ≤ −0.43, fixed in advance |

**Leg panels [M].** Quarterback legs are kept only when the quarterback is the expected starter, which is what a builder can know.

| Panel | Definition | Legs at 80% / 85% / 90% | Hit against mean probability | Brier |
|---|---|---:|---|---|
| Quarterback rushing floor | Highest-yardage rung with `p0` ≥ floor, one per quarterback-game, partial games included | 442 / 296 / 167 | 80.1 / 82.8; 87.2 / 87.2; 90.4 / 91.5 | 0.1601; 0.1126; 0.0873 |
| Quarterback rushing NO ceiling | Lowest rung with 1 − `p0` ≥ floor | 1,981 / 1,903 / 1,753 | 84.2 / 84.6; 87.3 / 88.5; 90.8 / 92.5 | 0.0841 at 90% |
| Quarterback rushing right tail | YES at rungs 40, 50, 60 with `p0` ≥ 0.05 | 3,102 rung rows | 18.0 / 22.3 | 0.1328 |
| Receiver floor | CLA-312 definition, one leg per player-game | 5,441 / 4,733 / 2,582 | 85.2 / 84.6; 89.1 / 88.7; 92.8 / 92.6 | 0.1250; 0.0963; 0.0674 |
| Quarterback passing floor | CLA-312 definition, 90%+ | 1,560 | 93.1 / 92.0 | 0.0643 |
| Game tails | NO Over close + 14 or 17; YES Over close − 14 or 17; probability = base rate in earlier seasons | 1,367 games | 84.8 / 85.3; 89.2 / 89.5; 89.4 / 88.5; 93.3 / 93.2 | — |

The receiver panel reproduces the CLA-312 counts and rates exactly.

**Timing guards.** Windows, cut points, ladder fits and base rates use only seasons or games before the one scored. Folds are chronological by season. Standard errors cluster on season-week. Tables that condition on something known only after the game (a starter leaving early) are labelled descriptive.

**Dependence measure.** The mean product of standardised residuals (y − p) / √(p(1 − p)) over leg pairs, as in CLA-312. Different-game pairs are the placebo.

**Scope.** NFL only. The stat does not exist for NBA, NHL, NCAAB, NCAAF or MLB, and no other sport appears.

---

## 3. Results

### 3.1 Does man coverage produce scrambles? [M]

Starts from 2023 on. "Expected" is team dropbacks × the quarterback's own as-of scramble rate.

| Opposing defence | Label | Starts | Scrambles | Expected | Ratio | Per game (SE) | Rush yards − last-8 average |
|---|---|---:|---:|---:|---:|---:|---:|
| Man-heavy | Prior season | 488 | 1,017.8 | 995.2 | 1.023 | +0.05 (0.07) | +0.9 |
| Middle | Prior season | 379 | 775.1 | 758.4 | 1.022 | +0.04 (0.08) | 0.0 |
| Zone-heavy | Prior season | 515 | 938.2 | 979.3 | 0.958 | −0.08 (0.06) | −1.5 |
| Man-heavy | As of that week | 425 | 918.8 | 856.5 | 1.073 | +0.15 (0.09) | +0.9 |
| Middle | As of that week | 306 | 621.3 | 613.5 | 1.013 | +0.03 (0.07) | +1.7 |
| Zone-heavy | As of that week | 424 | 795.3 | 802.7 | 0.991 | −0.02 (0.08) | −0.3 |

- Man-heavy minus zone-heavy: 0.13 scrambles a game with prior-season labels and 0.16 with as-of labels, each about 1.4 standard errors.
- High scramblers only (z ≥ 0.43): ratios 1.025, 1.049, 0.940 by prior-season tercile and 0.992, 1.037, 0.996 as-of. No amplification.
- Same-game man share (descriptive): 1.014 when the defence played at least 15% more man than league average that day, 1.067 in the middle, 0.987 at 15% less. Not monotone.
- Ladder score tests on 10,592 and 8,984 rung rows: man main effect z 1.37 and 0.57; scramble × man z 0.48 and −0.23.

The direction matches the idea and the size is too small to matter: one to two yards against rungs 5 to 10 yards apart. This agrees with the earlier closing-price study, which found scramble × opponent man at +0.015 ± 0.027 and no pass in 138 tests [C: CLA-132, citing the earlier Freebuff study with true labels].

### 3.2 Quarterback rushing legs [M]

**Floors (expected starter, tightest qualifying rung).** Gap = hit − mean probability in points, week-clustered SE.

| Cell | 80%+ floor: legs | Hit / rated | Gap (SE) | 90%+ floor: legs | Hit / rated | Gap (SE) |
|---|---:|---|---:|---:|---|---:|
| All | 442 | 80.1 / 82.8 | −2.7 (1.8) | 167 | 90.4 / 91.5 | −1.1 (2.2) |
| 2022–24 | 281 | 83.3 / 82.7 | +0.5 (1.8) | 140 | 90.7 / 91.5 | −0.8 (2.4) |
| 2025–26 | 161 | 74.5 / 82.9 | −8.3 (3.7) | 27 | 88.9 / 91.4 | −2.5 (6.0) |
| Top-tenth scrambler | 268 | 78.0 / 82.8 | −4.8 (2.4) | 119 | 90.8 / 91.6 | −0.8 (2.5) |
| Leaky defence (scramble index) | 154 | 81.2 / 82.9 | −1.7 (3.1) | 62 | 91.9 / 91.5 | +0.4 (3.4) |
| Stingy defence | 138 | 78.3 / 82.8 | −4.5 (3.3) | 53 | 88.7 / 91.5 | −2.8 (4.2) |
| Man-heavy, prior season | 109 | 79.8 / 82.9 | −3.1 (4.1) | 32 | 84.4 / 91.5 | −7.1 (6.0) |
| Zone-heavy, prior season | 84 | 72.6 / 82.9 | −10.3 (4.8) | 24 | 100 / 91.5 | 24 of 24 |
| Man-heavy, as of week | 91 | 82.4 / 83.0 | −0.5 (3.7) | 40 | 92.5 / 91.7 | +0.8 (4.2) |
| Zone-heavy, as of week | 50 | 74.0 / 82.5 | −8.5 (6.1) | 22 | 90.9 / 91.5 | −0.6 (6.2) |
| Starter left early (descriptive) | 24 | 58.3 / 82.7 | — | 11 | 72.7 / 91.9 | — |

- At 85%+: 296 legs, 87.2% against 87.2% (Brier 0.1126); 2025–26 81.6% against 87.3% on 76 legs.
- 164 of the 167 floors at 90%+ and 426 of the 442 at 80%+ are top-third scramblers. A floor exists only for a mobile quarterback, so the bucket selects nothing.
- Zone-heavy opponents look bad at the 80% floor (z −2.1) and perfect at the 90% floor, which is drawn from a subset of the same games. A 24-of-24 cell at 91.5% has an 11.9% chance of happening by luck. The two panels together are a null.
- The 80% floor has slipped in 2025–26 (z −2.2). One more reason not to take a quarterback rushing rung on the ladder's word.

**NO ceilings (tightest rung rated 90%+).**

| Cell | Legs | Hit | Rated | Gap (SE) | z |
|---|---:|---:|---:|---:|---:|
| All | 1,753 | 90.8% | 92.5% | −1.7 (0.6) | −2.61 |
| Rung under 50 | 1,304 | 89.6% | 92.5% | −2.9 (0.8) | −3.44 |
| Rung 50 or higher | 449 | 94.0% | 92.3% | +1.7 (1.0) | 1.66 |
| Top-third scrambler, under 50 | 122 | 89.3% | 92.1% | −2.8 (2.8) | −0.98 |
| Others, under 50 | 1,182 | 89.7% | 92.5% | −2.9 (0.9) | −3.32 |
| Man-heavy, prior season | 351 | 88.9% | 92.5% | −3.7 (1.8) | −2.08 |
| Zone-heavy, prior season | 390 | 92.6% | 92.3% | +0.2 (1.3) | 0.19 |
| Man-heavy, as of week | 316 | 88.0% | 92.5% | −4.5 (2.0) | −2.29 |
| Zone-heavy, as of week | 344 | 90.4% | 92.4% | −2.0 (1.3) | −1.48 |
| Leaky / middle / stingy defence | 588 / 565 / 600 | 89.6 / 92.4 / 90.3% | 92.4 / 92.5 / 92.5% | −2.8 / −0.1 / −2.1 | Not monotone |
| 2022–24 / 2025–26 | 1,090 / 663 | 90.1 / 91.9% | 92.5 / 92.4% | −2.4 / −0.6 | −2.82 / −0.57 |

- The shortfall belongs to the rung, not the scrambler: under 50 it is −2.8 for top-third scramblers and −2.9 for everyone else.
- Man-heavy opponents cost ceilings about 4 points in both label versions, mostly on pocket quarterbacks (88.4% against 92.8% and 86.7% against 92.6%). This is the one place the man label points the way the idea says. The two versions share the 2024 and 2025 seasons, so they are not two independent confirmations, and the man-heavy minus zone-heavy contrast is z −1.8 and −1.0.
- Same data as CLA-222's "1 to 2 points light under the 50 rung", cut by tightest rung. It is a second cut, not a second sample.

**Right tail (YES at 40, 50, 60).**

| Cell | Rung rows | Hit | Ladder | Gap (SE) | z |
|---|---:|---:|---:|---:|---:|
| All | 3,102 | 18.0% | 22.3% | −4.3 (1.0) | −4.21 |
| Top-tenth scrambler | 981 | 25.0% | 35.1% | −10.1 (2.1) | −4.79 |
| Not top tenth | 2,121 | 14.8% | 16.4% | −1.6 (1.1) | −1.48 |
| Top tenth × leaky defence | 351 | 25.9% | 35.2% | −9.3 (3.3) | −2.81 |
| Top tenth × stingy defence | 304 | 23.4% | 34.8% | −11.4 (3.2) | −3.55 |
| Top tenth × man-heavy (prior season) | 283 | 22.6% | 30.6% | −8.0 (3.7) | — |
| Top tenth × zone-heavy (prior season) | 233 | 19.3% | 30.3% | −11.0 (4.0) | — |

Adding the scramble, defence and interaction terms moves the Brier score on these rows from 0.1328 to 0.1325. The ladder is too flat across rungs: it over-rates NO at low rungs and YES at high rungs. Neither a leaky defence nor a man-heavy one rescues a breakout rung.

### 3.3 Receiver and passing floors by scramble bucket [M]

Bucket of the expected starter. One receiver leg per player-game.

| Floor | Cell | Legs | Hit | Rated | Gap (SE) | z |
|---|---|---:|---:|---:|---:|---:|
| 80%+ | Low / middle / high third | 1,558 / 1,569 / 2,019 | 85.6 / 85.5 / 84.7% | 84.7 / 84.7 / 84.6% | +1.0 / +0.8 / +0.1 | ≤ 1.1 |
| | Top tenth | 671 | 84.8% | 84.4% | +0.4 (1.5) | 0.24 |
| 85%+ | Low / middle / high third | 1,375 / 1,387 / 1,717 | 89.9 / 89.7 / 88.1% | 88.9 / 88.8 / 88.7% | +1.0 / +0.9 / −0.6 | ≤ 1.3 |
| | Top tenth | 563 | 87.2% | 88.4% | −1.2 (1.5) | −0.79 |
| 90%+ | Low third | 846 | 94.0% | 92.7% | +1.3 (0.7) | 1.82 |
| | Middle third | 770 | 93.4% | 92.7% | +0.7 (0.9) | 0.78 |
| | High third | 872 | 91.1% | 92.6% | −1.6 (1.0) | −1.60 |
| | Top tenth | 243 | 88.9% | 92.6% | −3.7 (2.0) | −1.89 |
| | High third, 2022–24 | 598 | 93.0% | 92.5% | +0.5 (1.1) | 0.46 |
| | High third, 2025–26 | 274 | 86.9% | 93.0% | −6.1 (2.1) | −2.90 |
| | Others, 2025–26 | 642 | 93.6% | 92.8% | +0.8 (0.9) | 0.89 |
| | High third × man-heavy (prior season / as of week) | 185 / 181 | 87.6 / 91.2% | 92.9 / 92.9% | −5.3 (2.4) / −1.7 (2.0) | −2.23 / −0.85 |
| | Others × man-heavy (prior season / as of week) | 314 / 276 | 93.6 / 93.8% | 92.8 / 92.6% | +0.8 / +1.2 | ≤ 0.9 |

- High third at 90% by season: +0.4, +1.5, −0.4, −5.9, −6.7. Two bad seasons after three flat ones.
- The 36 misses of 2025–26 are spread over 33 quarterbacks' legs (the most for one is 5 of 19); 6 of the 36 followed a starter change, as did 33 of the 274 legs.
- At the 85% floor the same split is −0.1 and −1.4, and at 80% it is +0.2 and 0.0. A real effect of a scrambling quarterback on his receivers would not appear at one floor only.
- Quarterback passing floors: low +0.9 (1.1), middle −0.3 (1.2), high +2.4 (1.0, z 2.34), top tenth +0.1 (2.1). By man tercile +1.6 and +0.1. Nothing to act on.

### 3.4 Dependence map [M]

| Pair | Pairs | Correlation (SE) | z | Both hit / product | Reading |
|---|---:|---:|---:|---|---|
| Rushing floor 80%+ × own receiver floor 85%+ | 726 | −0.111 (0.040) | −2.75 | 68.3 / 73.4 | Negatively tied |
| — 2022–24 / 2025–26 | 467 / 259 | −0.103 (0.043) / −0.124 (0.082) | −2.41 / −1.51 | | Same sign |
| — by season 2022 to 2026 | 145 / 150 / 172 / 166 / 93 | −0.134 / −0.038 / −0.135 / −0.178 / −0.029 | | | Five of five negative |
| — top-tenth / other quarterbacks | 408 / 318 | −0.118 (0.061) / −0.101 (0.046) | −1.95 / −2.19 | | Same sign |
| Rushing floor 80%+ × own receiver floor 80%+ | 847 | −0.084 (0.043) | −1.95 | 65.2 / 69.9 | Same sign |
| Rushing floor 85%+ × own receiver floor 85%+ | 480 | −0.029 (0.056) | −0.52 | 75.8 / 77.6 | Weaker |
| Rushing floor 90%+ × own receiver floor 90%+ | 165 | +0.049 (0.176) | 0.28 | 81.2 / 84.9 | Too few |
| Rushing floor 80%+ × own passing floor | 226 | −0.018 (0.044) | −0.41 | 79.6 / 76.1 | Independent |
| Rushing floor 80%+ × NO Over close + 17 | 442 | −0.078 (0.044) | −1.78 | 71.3 / 74.1 | Negative, as for passing floors |
| Rushing floor 80%+ × NO Over close + 14 | 442 | −0.076 (0.045) | −1.70 | 67.2 / 70.6 | Same |
| Rushing floor 80%+ × YES Over close − 17 / − 14 | 442 | +0.023 (0.049) / +0.001 (0.041) | 0.5 / 0.0 | | Independent |
| Rushing floor 80%+ × opposing receivers' floors | 746 | −0.058 (0.031) | −1.90 | 72.0 / 73.6 | Leans negative |
| Rushing floor 80%+ × opposing quarterback's passing floor | 263 | −0.099 (0.049) | −2.03 | 72.6 / 76.0 | Leans negative |
| Rushing floors of the two quarterbacks | 42 | −0.189 (0.150) | −1.26 | | Too few |
| NO ceiling 90%+ × own receiver floor 85%+ / 90%+ | 3,197 / 1,851 | +0.020 (0.021) / +0.038 (0.027) | 0.95 / 1.41 | 81.6 / 82.1 | Independent |
| NO ceiling 90%+ × own passing floor | 1,256 | −0.007 (0.025) | −0.29 | 86.0 / 85.0 | Independent |
| NO ceiling 90%+ × NO Over close + 17 / YES Over close − 17 | 1,753 | +0.033 (0.030) / −0.009 (0.024) | 1.1 / −0.4 | | Independent |
| NO ceilings of the two quarterbacks | 557 | −0.021 (0.044) | −0.48 | | Independent |
| Placebo: rushing floor × receiver floor, other game, same week | 20,803 | −0.004 (0.006) | −0.62 | | Independent |
| Placebo: NO ceiling × receiver floor, other game, same week | 82,934 | −0.008 (0.004) | −2.33 | | Within ±0.01 |

- When the rushing floor missed, his receivers' 85%+ floors missed 5.5% of the time; when it hit, 14.5%. A day on which the quarterback runs is a day on which he throws less, and the reverse.
- All eight quarterbacks with 36 or more pairs show a negative value (−0.08 to −0.22).
- Size: r·σ₁·σ₂ = −0.111 × 0.377 × 0.317 = −1.3 points of joint probability for one pair, a multiplier ratio of 0.982. The other 3.8 points of the 68.3 / 73.4 gap is the two panels running under their ratings.
- CLA-312 found the opposite sign for a quarterback's passing floor and his receivers (+0.102). The two results fit together: passing volume lifts receivers, rushing volume replaces it.

### 3.5 Exit risk [M]

Regular-season team-games 2022–2026 with a known expected starter.

| Expected starter's bucket | Team-games | Did not play | Played, under half of team dropbacks | Share of games played |
|---|---:|---:|---:|---:|
| Low third | 703 | 9.4% | 13 | 2.0% |
| Middle third | 778 | 10.8% | 16 | 2.3% |
| High third | 979 | 9.4% | 26 | 2.9% |
| Top tenth | 351 | 8.8% | 14 | 4.4% |
| No history | 170 | 26.5% | 14 | 11.2% |

Top tenth against low third: 4.4% against 2.0%, z 1.83. CLA-132 measured 3.2% against 1.1% on its own definition [C]. The direction is steady and the counts are small. A starter with no history is the larger risk by far, and that is already the starter-confirmation check of CLA-312.

### 3.6 Tail totals by how many starters scramble [M]

Games 2022–2026. Base = share of earlier-season games inside the band.

| Game type | Games | Mean miss from closing total | Within 14: actual / base | Gap (SE) | Within 17: actual / base | Gap (SE) |
|---|---:|---:|---|---:|---|---:|
| Two top-third scramblers | 192 | 9.4 | 80.7 / 73.9 | +6.8 (3.1) | 87.5 / 82.7 | +4.8 (2.8) |
| One | 648 | 10.3 | 74.1 / 73.9 | +0.2 (1.8) | 81.8 / 82.7 | −0.9 (1.5) |
| None, not both low | 428 | 10.2 | 72.4 / 73.7 | −1.3 (2.1) | 82.7 / 82.7 | +0.1 (1.9) |
| Two bottom-third scramblers | 99 | 11.3 | 69.7 / 73.7 | −4.0 (4.5) | 76.8 / 82.7 | −5.9 (3.9) |

- Two scramblers by period: +4.0 (4.1) on 121 games in 2022–24 and +11.5 (4.7) on 71 games in 2025–26. Two pocket passers: +2.4 and −14.9, so that half is not stable.
- Single tails in two-scrambler games: NO Over close + 17 hit 91.7% against 89.4%; YES Over close − 17 hit 95.8% against 93.2%.
- CLA-132 saw the same shape with combined rushing averages (total floors 94.7% against 91.6%) [C]. Two looks at overlapping games, neither past z 2.2. It goes in the shadow log as a context field.

### 3.7 The board and the real tickets [M]

**Week 16 pre-game capture (quotes of Dec 26 18:20 UTC; results sealed).** 128 rung quotes on 10 games, 92 of them tight (under 5c wide).

| | YES side | NO side |
|---|---:|---:|
| Tight quotes | 92 | 92 |
| Mid at 85% or better | 0 | 19 |
| Mid at 90% or better | 0 | 11 |
| On a Protected ticker | 0 | not required |
| Passing every proposed rule in §4 | 0 | 4 |

- Highest YES mid: 83.5c (Sanders 10+ and Willis 10+), across 18 quoted quarterbacks. No quarterback rushing floor existed at an 85% probability floor on any series.
- The four NO rungs that pass are all at 50 or higher with mids of 96c to 96.5c (Mayfield 60+, Willis 80+, Ward 60+, Mahomes 50+). They still need Blaine's decision under the standing order on player NO ceilings.
- The other 15 NO rungs at 85%+ fail on: rung under 50 (5), rung under 50 with a man-heavy opponent (6), rung under 50 with an unverified starter (3), top-tenth scrambler under 60 (1).
- On the 16 of those 19 rungs that have a ladder value, the ladder averages 91.1% against a mid of 90.7%. Under the 50 rung the ladder is 1.1 points above the mid, on the side where history says it over-rates.

**December ledger.** Six tickets, eight ticket-legs, six distinct quarterback rushing legs.

| Leg | Side | Ask | Tickets | Placed | Result | Context |
|---|---|---:|---:|---|---|---|
| Mahomes 15+ (Dec 21) | NO | 72c, 74c | 2 | 5 min before kickoff; after kickoff | Miss, miss | Middle scrambler; New England middle for man |
| Mahomes 30+ (Dec 21) | NO | 93c | 1 | 35 min before | Hit | |
| DeVito 25+ (Dec 21) | NO | 74c | 1 | After kickoff | Hit | |
| DeVito 40+ (Dec 21) | NO | 91c | 1 | 35 min before | Hit | |
| Allen 30+ (Dec 25) | YES, unprotected series | 84c | 1 | Date only in the ledger | Miss | Top-third scrambler; Denver was the most man-heavy defence of the prior season (z +1.80) |
| Darnold 20+ (Dec 25) | NO | 86c | 2 | Date only in the ledger | Hit, hit | Low scrambler; Rams zone-heavy. Both tickets won ($364.27 and $97.25) |

- Seven of the eight ticket-legs were NO ceilings under the 50 rung. Two were placed after kickoff. The Dec 25 rows carry a date and no time, so the in-game check cannot judge them.
- The one YES leg was not on a Protected market and sat below an 85% floor.

**Rule replay over the 48 tickets** (`ticket_checks_ledger.jsonl`; six tickets hold a quarterback rushing leg and all six would change).

| Rule | Tickets flagged | Of which won | What was flagged |
|---|---:|---:|---|
| S1 Protected ticker on a YES leg | 1 | 0 | Allen 30+ on the unprotected series |
| V3(a) NO ceiling under the 50 rung | 5 | 2 | Mahomes 15+ and 30+, DeVito 25+ and 40+, Darnold 20+ |
| V5 rushing floor with own receiver | 1 | 0 | Allen 30+ YES with Shakir 3+ receptions YES (Buffalo) |
| V7 in game | 1 | 0 | Mahomes 15+ and DeVito 25+ on one ticket |
| E4 more than one NO ceiling on a ticket | 2 | 0 | Mahomes with DeVito, twice |
| V2 band, V6 same-game NO-Over, E1 nested rungs | 0 | 0 | — |

Eight ticket-legs cannot test a rule. They show what was actually bought from this leg class: low-rung ceilings and one unprotected floor. V3(a) is the only check that touches a winning ticket (Example 3).

### 3.8 Multiple-testing count [M]

About 630 cells were computed in this brief: 56 bucket cells on receiver and passing floors, 177 quarterback rushing cells, 44 dependence cells, 21 right-tail cells, 38 tail-total cells, 10 exit cells, 253 man-tercile cells and 31 scramble-count and score tests. The Bonferroni bar for 630 two-sided tests at 5% is |z| ≥ 3.95.

| Result | z | Clears 3.95 |
|---|---:|---|
| Ladder over-rates right-tail rungs (all; top tenth) | −4.21; −4.79 | Yes. It is a model fault, not a selection edge |
| Tightest NO ceiling under the 50 rung | −3.44 | No. Same data as CLA-222, second cut |
| Two all-hit floor cells (24 of 24, 20 of 20) | 4.2; 3.9 | Not evidence: zero variance inflates z; exact chances are 11.9% and 17.7% |
| High-third receivers at 90%, 2025–26 | −2.90 | No |
| Rushing floor × own receiver floor | −2.75 | No; five of five seasons, eight of eight quarterbacks |
| NO ceilings against man-heavy defences | −2.08; −2.29 | No |
| Any scramble × man interaction | 0.48; −0.23 | No |

These cells belong in the multiple-testing ledger beside those of CLA-132 and CLA-222.

---

## 4. The rules

Status: **Standing** = already Blaine's order, restated so the rule set is complete. **Proposed** = new, shadow-only until Blaine says yes. **Rejected** = tested and not adopted. **Lead** = logged for a forward test.

### 4.1 Inclusion thresholds

| ID | Rule | Status | Basis |
|---|---|---|---|
| S1 | Every Kalshi parlay has Protected Picks on. Every YES player prop is a `*PROT` market | Standing | Standing orders |
| S2 | A Dabble slip is exactly 16 legs | Standing | Standing orders |
| S3 | Core six sports only; no NCAAB legs on live tickets | Standing | Standing orders |
| S4 | No player NO ceiling traps. If the safer ceiling rung is at its cap, switch players | Standing | Standing orders |
| I1 | Scramble rate, scramble bucket, defence scramble index, man rate and their product carry `p_shift = 0.0` on every leg family. No leg is added or upgraded because a scrambler meets a man-heavy defence | Proposed (confirms CLA-132, CLA-222) | §3.1: interaction z 0.48 and −0.23 |
| I2 | A quarterback rushing YES leg enters only if all hold: a priced `KXNFLRSHYDSPROT` market; a quote under 5c wide and taken at build time; the mid at or above Blaine's requested floor; pre-game. The leg probability is the mid. The ladder never raises it | Proposed | §3.2: floors at 80%+ ran 2.7 points under the ladder and 8.3 under in 2025–26. §3.7: 0 of 92 quotes qualified |
| I3 | Starter confirmed (announced, or the expected starter with no injury designation). A quarterback Kalshi lists who is not the previous starter, or one with no history, reads `UNVERIFIED` | Proposed (as CLA-312 I3) | §3.5: 11.2% early exits with no history; CLA-222 found two such teams in Week 16 [C] |

### 4.2 Vetoes

| ID | Rule | Status | Basis and size |
|---|---|---|---|
| V1 | No veto or haircut on receiver floors or passing floors from the quarterback's scramble bucket or the opponent's man rate | Rejected as a rule | §3.3 |
| V2 | **Band ban.** Never a YES floor and a NO ceiling on the same quarterback's rushing yards in one ticket or slip | Proposed | Arithmetic: joint = p_floor + p_ceiling − 1, below the product by (1 − p_floor)(1 − p_ceiling) |
| V3 | **Ceilings.** If Blaine allows a quarterback rushing NO ceiling at all (S4), then: (a) rung 50 or higher only; (b) not against a defence in the top third for man rate; (c) not under the 60 rung on a top-tenth scrambler; (d) rated by the mid, never the ladder | Proposed | §3.2: under 50, 89.6% against 92.5% (z −3.44); man-heavy −3.7 and −4.5; (c) is a caution with 37 legs behind it |
| V4 | **No right-tail quarterback rushing leg on model rating.** A YES at 40+ is not a "breakout" because the quarterback scrambles or the defence plays man | Proposed | §3.2: 18.0% against 22.3%; top tenth 25.0% against 35.1%. Such legs also fail S1 and any 80%+ floor |
| V5 | **Rushing floor apart from own receivers.** A quarterback rushing YES floor does not share a ticket with a YES receiver floor behind the same quarterback. Keep one side and take the other from another team | Proposed | §3.4: −0.111 ± 0.040; 1.3 points per pair; ratio 0.982 |
| V6 | **NO-Over separation.** A game-total NO-Over booster does not share a game with a quarterback rushing YES floor on the same ticket. This extends CLA-312 V4 to rushing floors | Proposed | §3.4: −0.078 ± 0.044, same sign and size as passing floors (−0.080, z −4.8 there [C]) |
| V7 | **Pre-game only.** No quarterback rushing leg after kickoff | Proposed | §3.7: two of eight ticket-legs were in game; in-game NFL legs hit 66.7% against 87.9% [C: CLA-217] |
| L1 | Receiver floors at 90%+ behind a top-third scrambler: tie-break only. Between two receiver floors at the same price, prefer the one whose quarterback is not in the top third | Lead | §3.3: −6.1 in 2025–26, +0.5 before; absent at 80% and 85% |
| L2 | Two-scrambler games as a tail-total context field | Lead | §3.6: +6.8 ± 3.1 inside 14 points |

### 4.3 Exposure caps

| ID | Rule | Status | Basis |
|---|---|---|---|
| E1 | One rushing leg per quarterback per ticket. No nested rungs | Proposed | Keeps counts honest |
| E2 | A quarterback rushing floor counts toward the three-leg quarterback cluster of CLA-312 E1. With V5 in force, a cluster that includes it holds at most his rushing floor and his passing floor | Proposed | §3.4: those two are independent (−0.018 ± 0.044) |
| E3 | A cluster behind a top-tenth scrambler follows the CLA-312 wave cap unchanged: at most 2 of the 4 rungs (100x, 250x, 500x, 1000x) and 50% of the wave's dollars, which is $5.00 of a $10.00 wave at $2.50 a rung | Proposed | §3.5: 4.4% against 2.0% early exits, z 1.8. Not enough to justify a tighter cap; the flag is logged |
| E4 | Quarterback rushing NO ceilings, if allowed: at most one per ticket and on at most one of the four rungs of a wave ($2.50 of $10.00). When the 50+ rung on a quarterback is at its cap, move to a different quarterback. Never drop to a rung under 50 on the same player | Proposed | S4; §3.2 |
| E5 | Dabble: at most one quarterback rushing leg on a slip, and only if its probability clears the slip's floor; no More and Less on the same quarterback's rushing line; no rushing More beside the same quarterback's receiver More legs | Proposed | V2, V5; §5 Example 6 |

The 50% and one-in-four figures are risk preferences and are Blaine's to set.

### 4.4 Independence requirements

| Pair on one ticket | Treat as | Use |
|---|---|---|
| Legs from different games | Independent (−0.004 ± 0.006) | No cross-game haircut |
| Quarterback rushing floor + his own passing floor | Independent (−0.018 ± 0.044) | Allowed; two cluster legs |
| Quarterback rushing floor + his receiver's floor | Negatively tied (−0.111 ± 0.040) | Not allowed (V5) |
| Quarterback rushing floor + NO-Over tail, same game | Negatively tied (−0.078 ± 0.044) | Not allowed (V6) |
| Quarterback rushing floor + YES-Over tail, same game | Independent (+0.023 ± 0.049) | Allowed |
| Quarterback rushing floor + opposing passing or receiver floor | Leans negative (−0.06 to −0.10, z about −2) | Allowed; logged |
| Quarterback rushing NO ceiling + any passing floor, receiver floor or tail total in the game | Independent (\|r\| ≤ 0.04) | No extra restriction beyond V3 and S4 |
| Floor + ceiling on one quarterback's rushing | Mutually exclusive misses | Not allowed (V2) |

"Independent booster" on a ticket with a quarterback rushing floor therefore means a tail-total or spread leg from another game, or a YES-Over tail in any game.

### 4.5 Replacement policy when a rule binds

1. Replace the leg with a **different player's** leg from a **different quarterback cluster**, same family, at an equal or higher leg probability.
2. Never move to a tighter rung on the same player. If the safer rung is at its exposure cap, switch players.
3. Never replace a `*PROT` YES prop with an unprotected one.
4. A Dabble slip is refilled to exactly 16 legs before it is shown to Blaine.
5. If no replacement clears the probability floor, the Kalshi ticket is built one leg shorter and the Dabble slip is not issued. The floor is not lowered.

### 4.6 Combo multiplier efficiency

- A quarterback rushing floor with one of his receivers' floors is worth 0.982 of the product of the two legs; with two receivers about 0.964. Unless the quoted multiplier is that much better than the product-of-asks multiplier, the pair gives away hit probability for nothing. Small tickets fill at the product of asks [C: CLA-311], so in practice the pair is never paid for.
- A rushing floor with the same quarterback's passing floor is worth the product (ratio 1.00).
- A NO ceiling adds no dependence either way. Its cost is the ladder's 2.9-point over-rating under the 50 rung, which is why V3 rates it by the mid.
- **M1 [P].** Log `quote_ratio` = quoted multiplier ÷ product-of-asks multiplier on any ticket holding a quarterback rushing leg.

### 4.7 What this means for each priority

| Priority | Reading |
|---|---|
| Protected star floors | A mobile star's rushing floor is not available as a Protected 85%+ leg. If one appears, I2 rates it by the mid, V5 keeps it off tickets with his receivers and E2 counts it in his cluster. His receivers' floors need no scramble adjustment |
| Right-tail breakouts | V4: none from this stat. The ladder over-rates them by 4 points, and by 10 for the heaviest scramblers |
| Independent tail-total / spread boosters | V6 extends the same-game NO-Over separation to rushing floors. L2 is a context field for totals in two-scrambler games |
| Dabble 16-leg accuracy | E5. A quarterback rushing main line is a coin flip and does not belong on a 16-leg slip built at 88% a leg |
| Combo multiplier efficiency | §4.6: the rushing-floor-plus-receiver pair is worth 1.8% less than its price |
| Pre-bet and post-mortem audit | Every check in §8 is countable before placement: Protected ticker, floor against mid, rung, man tercile, band, same-quarterback receivers, same-game NO-Over, in-game label, starter status |

---

## 5. Worked examples

### Example 1: post-mortem of the Dec 25 Josh Allen leg (real) [M]

Leg: Josh Allen 30+ rushing yards, YES, `KXNFLRSHYDS` (unprotected), ask 84c, on a 36-leg ticket that lost $1.50 with 5 misses.

| Check | Result |
|---|---|
| Scramble × man context | `sr8` 0.073 (top third), Denver `man_prev_z` +1.80 (most man-heavy). The idea says include |
| I1 | The context is ignored: `p_shift` 0.0 |
| S1 / I2 | **Flag:** not a Protected market. **Flag:** 84c is below an 85% floor |
| V5 | **Flag:** the ticket also held a Buffalo receiver YES leg (Shakir 3+ receptions, unprotected series; it hit) |
| Outcome | Miss |

The matchup the stat favours produced the leg, and the standing Protected rule alone would have kept it off the ticket.

### Example 2: post-mortem of the Dec 21 Mahomes ceilings (real) [M]

Mahomes 15+ rushing yards NO at 72c and 74c on two tickets, one placed after kickoff. Both missed. Mahomes 30+ NO at 93c on a third ticket hit.

| Check | Result |
|---|---|
| V3(a) | **Flag** on all three: rung under 50 |
| V7 | **Flag** on one: placed in game |
| I2-style floor | 72c and 74c are far below any 85% floor |
| V3(b) | New England was middle for man (z +0.05): no flag |

Neither ticket was lost to this leg alone (each had 8 misses).

### Example 3: a rule that would have touched two winning tickets (real) [M]

Both winning Dec 25 tickets ($364.27 and $97.25) held Darnold 20+ rushing yards NO at 86c. It hit. V3(a) flags it (rung under 50), and under §4.5 the builder would have replaced it with a different player's leg at 86% or better. Whether those tickets still win depends on the replacement. The rule's basis is 1,304 ladder-rated legs, not Kalshi prices, and this is the kind of leg it removes. Blaine should weigh that before adopting V3(a).

### Example 4: pre-bet check of the Week 16 board (real quotes, no results) [M]

Request: quarterback rushing legs at an 85% floor.

| Step | Result |
|---|---|
| I2 | YES side: 0 of 92 tight quotes at 85%+; no Protected market priced. Nothing to place |
| V3 | NO side: 19 rungs at 85%+; 15 removed (14 for rung under 50, of which 6 also face a man-heavy defence and 3 have an unverified starter; 1 top-tenth scrambler under 60) |
| S4 | 4 remain (mids 96c to 96.5c, rungs 50 to 80). Status `needs_blaine`. Their quotes were 19 hours old when tagged (`Q_STALE`, which the shadow tagger logs and does not block on); a live build must re-quote first |
| E4 | At most one of the four on a ticket and on one rung of a wave |
| Report to Blaine | "No quarterback rushing floor meets the floor. Four NO ceilings at 96c pass the proposed checks and wait on your ceiling order" |

### Example 5: a ladder ticket with a rushing floor (illustrative probabilities, not quotes)

Candidate 250x ticket includes: Quarterback A 20+ rushing yards `*PROT` (0.90), his passing floor (0.93), Receivers A1 and A2 floors (0.92 each), and NO Over close + 17 on the same game (0.895).

| Step | Result |
|---|---|
| V5 | **Flag:** rushing floor with two of his own receivers |
| V6 | **Flag:** NO-Over booster in the same game as the rushing floor (and, by CLA-312 V4, as the passing floors) |
| Joint, five legs | Product 63.4%. With the measured dependences 61.4% |
| Fix | Take the rushing floor from a different quarterback in another game and the NO-Over booster from a third game, at the same probabilities |
| Joint after the fix | 64.5% (the passing floor and its two receivers keep their positive tie) |
| Gain | +3.0 points of ticket hit probability at an unchanged product price |
| E2 / E3 | Cluster A now holds 3 legs (at the cap) and may sit on one more rung of the wave |

### Example 6: Dabble 16-leg slip (illustrative)

The slip is built at 88% a leg and hits 12.9%. A candidate adds Quarterback B More 24.5 rushing yards (about 55%) because he scrambles and faces a man-heavy defence.

- I1: the matchup adds nothing to 55%.
- E5: the leg fails the slip's floor. Swapping it for one 88% leg takes the slip from 12.9% to 8.1%; a 68% version takes it to 10.0%.
- If the slip already holds Receiver B1 More, E5 also bars the rushing More beside it.
- Action: keep the 88% leg. The slip is 16 legs before it is shown.

---

## 6. Implementation

### 6.1 Constants and derived fields

| Name | Value or definition |
|---|---|
| `FLOOR` | Blaine's requested probability floor (0.85 in the Week 16 run) |
| `TIGHT_WIDTH` | 0.05 |
| `MIN_CEILING_RUNG`, `MIN_CEILING_RUNG_TOP10` | 50, 60 |
| `MAN_HEAVY_Z`, `ZONE_HEAVY_Z` | +0.43, −0.43 on `man_prev_z` |
| `R_QBRUSH_OWN_RECV`, `R_QBRUSH_NO_OVER`, `R_QBRUSH_OWN_PASS` | −0.111, −0.078, 0.0 |
| `R_QBPASS_RECV`, `R_NO_OVER_PASS`, `R_NO_OVER_RECV` | +0.102, −0.080, −0.048 [C: CLA-312] |
| `MAX_CLUSTER_LEGS`, `MAX_CLUSTER_SHARE` | 3, 0.50 [C: CLA-312] |
| `MAX_NO_CEILINGS_PER_TICKET`, `MAX_NO_CEILING_RUNGS_PER_WAVE` | 1, 1 |
| `scr_bucket`, `scr_top10` | From `sr8` and the season's cut points (§2) |
| `opp_man_tercile` | From `man_prev_z` of the opponent; `unknown` when the label file for the previous season is missing |
| `p_leg` | Mid of a tight quote on the leg's own side; null otherwise |
| `leg_class` | `qb_rush_floor_candidate` (YES, rung under 40), `qb_rush_right_tail` (YES, rung 40+), `qb_rush_no_ceiling` (NO) |

### 6.2 Prototype Python (specification; not executed in this runner)

```python
"""Condensed from CLA-317_scripts/cla317_qb_scramble_rules.py. Standard library only."""
FLOOR, TIGHT = 0.85, 0.05
MIN_CEIL, MIN_CEIL_TOP10, MAN_HEAVY_Z = 50, 60, 0.43
STARTER_FLAGS = {"QB_NOT_LISTED", "QB_NOT_PREV_STARTER", "QB_SPLIT_LAST_GAME"}
NON_BLOCKING = {"S4_NO_CEILING_STANDING_ORDER", "Q_STALE"}


def tag_row(r, man_prev, cuts, floor=FLOOR):
    """r: one quarterback x rung x side row with quote fields. Returns the shadow row."""
    mz = (man_prev.get(r["opponent"]) or {}).get("z")
    man = "unknown" if mz is None else "manH" if mz >= MAN_HEAVY_Z else "manL" if mz <= -MAN_HEAVY_Z else "manM"
    sr8 = r.get("sr8")
    top10 = int(sr8 is not None and sr8 >= cuts["c9"])
    p_leg = r["mid"] if r.get("quote_ok") is True and r.get("mid") is not None else None
    flags = []
    if r["side"] == "yes":
        if r.get("kalshi_ticker_prot") is None:
            flags.append("S1_NO_PROT_MARKET")
        if r["rung"] >= 40:
            flags.append("V4_RIGHT_TAIL_LADDER_ONLY")
    else:
        flags.append("S4_NO_CEILING_STANDING_ORDER")
        if r["rung"] < MIN_CEIL:
            flags.append("V3A_CEILING_UNDER_50")
        if man == "manH":
            flags.append("V3B_CEILING_VS_MAN_HEAVY")
        if top10 and r["rung"] < MIN_CEIL_TOP10:
            flags.append("V3C_CEILING_TOP10_UNDER_60")
    if p_leg is None:
        flags.append("Q_NO_TIGHT_QUOTE")
    elif p_leg < floor:
        flags.append("I2_BELOW_FLOOR")
    if r.get("status") != "OK" or r.get("qb_role") != "prev_starter" or STARTER_FLAGS & set(r.get("flags") or []):
        flags.append("I3_STARTER_UNVERIFIED")
    if (r.get("quote_age_h") or 0) > 6:
        flags.append("Q_STALE")
    blocking = [f for f in flags if f not in NON_BLOCKING]
    return {"rule_flags": flags, "n_blocking": len(blocking), "would_pass_rules": not blocking,
            "needs_blaine": r["side"] == "no", "p_leg": p_leg, "opp_man_tercile": man,
            "scr_top10": top10, "p_shift": 0.0, "action": "NONE"}


def ticket_checks(legs):
    """legs: parsed ticket legs. Shadow mode: nothing above FLAG is ever acted on."""
    qr = [l for l in legs if l.get("stat_group") == "qb_rushing"]
    yes = [l for l in qr if l["side"] == "yes"]
    no = [l for l in qr if l["side"] == "no"]
    out = []

    def add(rule, bad):
        out.append({"rule": rule, "status": "FLAG" if bad else "PASS", "detail": bad})

    add("S1_PROT_YES", [l["ticker"] for l in yes if not l.get("is_prot")])
    add("V2_BAND", sorted({l["player_key"] for l in yes} & {l["player_key"] for l in no}))
    add("V3A_CEILING_UNDER_50", [l["ticker"] for l in no if l["rung"] < MIN_CEIL])
    add("V5_RUSH_FLOOR_WITH_OWN_RECEIVER",
        [l["ticker"] for l in yes if any(m.get("stat_group") == "receiving" and m["side"] == "yes"
                                         and m["game_id"] == l["game_id"] and m["team"] == l["team"] for m in legs)])
    add("V6_RUSH_FLOOR_WITH_NO_OVER",
        [l["ticker"] for l in yes if any(m.get("series") == "KXNFLTOTAL" and m["side"] == "no"
                                         and m["game_id"] == l["game_id"] for m in legs)])
    add("V7_IN_GAME", [l["ticker"] for l in qr if l.get("lead_h") is not None and l["lead_h"] < 0])
    per_qb = {}
    for l in qr:
        per_qb[l["player_key"]] = per_qb.get(l["player_key"], 0) + 1
    add("E1_ONE_RUSH_LEG_PER_QB", sorted(k for k, n in per_qb.items() if n > 1))
    add("E3_ONE_NO_CEILING_PER_TICKET", [l["ticker"] for l in no] if len(no) > 1 else [])
    return out
```

Check IDs in the code and output files were fixed before the rule numbering in §4.3: `E3_ONE_NO_CEILING_PER_TICKET` is the per-ticket half of rule E4.

The full file adds `wave_checks`, `pair_r`, `joint` and `pick_replacement` in the shape of CLA-312 §6.2, with the constants of §6.1. What ran in this session is the `jq` tagger over the 350 Week 16 rows and the `jq` ticket checker over the 48 ledger tickets (§11).

---

## 7. Shadow-output schema (`cla317.qb_scramble_rules.v1`)

Rows join to the CLA-222 rows (`cla222.nfl06.v1`) on `kalshi_ticker` + `side`, and to the CLA-312 ticket rows on `ticket_id`.

**Leg row** (written for all 350 Week 16 rows in `shadow_cla317_2026w16.jsonl`)

| Field | Type | Meaning |
|---|---|---|
| `schema_version`, `rule_set`, `mode` | str | `cla317.qb_scramble_rules.v1`, `qb_scramble_rules_v1`, `shadow` |
| `quote_ts_utc`, `kickoff_utc` | str | Quote time must precede kickoff |
| `game_id`, `team`, `opponent`, `player_id`, `player_name` | str | Keys |
| `market`, `rung`, `side`, `leg_class` | str, int, str, str | §6.1 |
| `kalshi_ticker`, `kalshi_ticker_prot` | str, str or null | Protected twin; null means no priced Protected market |
| `mid`, `ask`, `quote_ok`, `p_leg` | float, float, bool, float or null | Side-specific; `p_leg` is the tight mid |
| `p_ladder`, `ladder_minus_mid` | float or null | Informational; never raises `p_leg` |
| `floor_used` | float | Blaine's requested floor |
| `sr8`, `scr_bucket`, `scr_top10` | float, str, 0/1 | Scramble context |
| `def_scr_index_z` | float or null | CLA-132 defence scramble index |
| `opp_man_prev_rate`, `opp_man_prev_z`, `opp_man_tercile`, `man_source` | float, float, str, str | Man context |
| `qb_role`, `status` | str | Starter status from CLA-222 |
| `rule_flags` | list of str | Rule IDs triggered |
| `n_blocking`, `would_pass_rules`, `needs_blaine` | int, bool, bool | `needs_blaine` is true for every NO ceiling |
| `p_shift`, `stake_delta_usd`, `action`, `promoted` | 0, 0, `"NONE"`, false | Constants in shadow |
| `outcome` | null | Filled at grading; Dec 27 onward stays sealed |

**Ticket row**

| Field | Meaning |
|---|---|
| `ticket_id`, `venue`, `wave_label`, `rung` (100, 250, 500, 1000), `slate_date`, `stake_usd` | Keys; stake in dollars |
| `qb_rush_legs` | `[{ticker, side, rung, player_key, is_prot, lead_h}]` |
| `checks` | `[{rule, status, detail}]` for S1, V2, V3A, V5, V6, V7, E1, E3; status `PASS` or `FLAG` |
| `two_scrambler_games` | Game IDs on the ticket where both expected starters are top-third scramblers (L2) |
| `quoted_multiplier`, `product_ask_multiplier`, `quote_ratio` | M1 |
| `joint_product`, `joint_dep_adjusted` | Reporting only |
| `would_change`, `accepted`, `order_ready`, `action` | bool, `false`, `false`, `"none"` |
| `result`, `n_missed`, `qb_rush_misses` | Filled at grading |

**Wave row:** `{wave_label, slate_date, n_tickets, total_stake_usd, no_ceiling_tickets, clusters: [{cluster, top10_scrambler, tickets, share_tickets, stake_usd, share_stake, status}]}`. Dabble slip rows add `slip_len` and `slip_len_ok` (true only at 16).

---

## 8. Pre-bet audit and post-mortem

**Pre-bet (appended to the existing audit receipt).**

| Pillar | Check | Status values |
|---|---|---|
| `standing_rules` | S1 Protected ticker on every YES quarterback rushing leg; S2 Dabble 16; S4 NO ceiling present; V7 in-game | `PASS` / `FLAG` |
| `availability_context` | I3 starter status; scramble bucket and man tercile as context lines (constant `PASS`) | `PASS` / `UNVERIFIED` |
| `price_anchor` | I2 tight quote, mid against floor, quote time before kickoff; ladder-minus-mid shown | `PASS` / `FLAG` |
| `microstructure_portfolio` | V2 band; V3 rung and man tercile; V5 own receivers; V6 same-game NO-Over; E1 to E4 counts; M1 quote ratio | `PASS` / `FLAG` |

In shadow no check may return `BLOCK`, and the receipt verdict must be identical with and without these lines.

**Post-mortem (weekly, on graded rows).**

1. Every quarterback rushing leg placed: side, rung, mid at placement, Protected or not, in game or not, result.
2. V5 and V6 pairs: hit-both rate against the product of mids, beside the same counts for cross-game pairs.
3. NO ceilings: hit rate against mid, split at the 50 rung and by man tercile.
4. L1: receiver floors at 90%+ by the quarterback's scramble third, hit against mid.
5. L2: tail-total legs by game type (two scramblers, one, none), hit against mid.
6. Starter exits: games where the expected starter took under half the dropbacks, with the legs lost behind him.
7. In-game legs and date-only timestamps are excluded from every calibration table [C: CLA-217].

---

## 9. Promotion criteria [P]

Nothing moves into live parlays, Dabble slips or model code until Blaine has seen it and said yes. A statistical rule needs a forward t-statistic of 3.0 or more, every tested version counted, and one untouched holdout (results from Dec 27 onward are sealed).

| Rule | Evidence it needs | Criterion and realism |
|---|---|---|
| I1 scramble and man fields | Walk-forward gain | Stay at zero until a dated current-season label source exists and the interaction clears t 3.0 against mids. Stop looking after two more seasons under z 2 |
| I2 mid as leg probability | Already the house anchor [C: CLA-274] | Blaine's approval only |
| V2 band ban | Arithmetic | Blaine's approval only |
| V3(a) ceilings 50+ only | Forward, real mids | 900 NO legs under the 50 rung with tight mids, hit rate at least 2 points under mid, week-clustered t ≤ −3.0. At about 11 such rungs a week that is several seasons. Until then it stands or falls on S4 and Blaine's view of Example 3 |
| V3(b) man-heavy | Forward | 350 NO legs against man-heavy defences, 3 points under mid at t ≤ −3.0. Needs the current-season label feed |
| V4 right tail | Not a promotion | It forbids trusting a model number already shown to be biased (z −4.2 and −4.8, past the 630-cell bar) |
| V5 rushing floor apart from own receivers | Forward | About 850 same-quarterback pairs to confirm −0.11 at t 3.0. The class is nearly empty, so offer it as a free preventive rule or drop it |
| V6 NO-Over separation | Rides on CLA-312 V4 | Count rushing-floor pairs inside that forward test (400 same-game pairs, t ≤ −3.0) |
| E1 to E5 | Risk preference | Blaine sets the numbers |
| L1 receiver lead | Forward | 500 receiver floors at 90%+ behind top-third scramblers; adopt only at 3 points under mid with t ≤ −3.0. Drop after one full season under z 2 |
| L2 two-scrambler totals | Forward | 150 two-scrambler games with a tail-total leg on each side; adopt only if both sides beat their mids at combined t ≥ 3.0 |

**Rollout order if approved:** V2, V4 and V7 first (they remove nothing that passes today), then I2 as the stated rating rule, then V5 and V6 in shadow, then V3 after Blaine's call on ceilings. Stake effect of the shadow phase: $0.00.

---

## 10. Verified, not verified, limitations

**Verified [M]**
- Every table in §3 was printed by a `jq` program saved in the scripts folder.
- The receiver panel matches CLA-312 on all three floors (5,441 / 4,733 / 2,582 legs; 85.2 / 89.1 / 92.8%).
- The parquet decode matches footer row and null counts for all three seasons; 285 games each.
- The placebo pairs sit within ±0.01.
- Six ledger tickets held a quarterback rushing leg; each was read leg by leg.

**Not verified**
- The Python in §6.2 and in the scripts folder has not been executed.
- Kalshi quotes for quarterback rushing do not exist before December 2026, so every walk-forward hit rate is against the ladder, not against a price. The price-based reading comes from one pre-game capture and eight ledger ticket-legs.
- The man label's level (32% to 49% man) was not checked against an outside source. Only the within-season ranking is used.
- No man labels exist for 2026, so the as-of version cannot run this season; the prior-season version is what a live feed would have.
- The Dec 27 pool and any quote taken after a Week 16 kickoff were not read.
- Team-total tails, sack legs and quarterback touchdown legs were not measured.
- Of the saved `.jq` files, only the Week 16 tagger and the ticket checker were re-run from their saved text. The others are transcriptions of the programs that produced the tables.
- Dec 25 ledger rows have a date-only placement time, so V7 passes them unjudged.

**Known gaps in the shadow tagger**
- A stale quote is flagged (`Q_STALE`, over 6 hours) and does not count as blocking. All four passing NO rows rest on 19-hour-old quotes.
- V3(b) passes when the opponent's man label is unknown. No Week 16 row was affected; a live version should return `UNVERIFIED` instead.
- "Others" in the §3.3 period and man rows includes starters with no history.

**Limitations**
- Scrambles are a label-free count (dropbacks − attempts − sacks), checked against play text at r 0.92 [C: CLA-132]. Designed runs are not separated from scrambles in rushing yards.
- The rushing ladder is a simple walk-forward fit that is too flat across rungs. Correlations use standardised residuals; level tables are against that ladder and inherit its bias.
- Floor panels are small: 167 legs at 90%+, nearly all from a few quarterbacks.
- The top-minus-bottom SE in §3.1 treats the two groups as independent, which is approximate.
- Thresholds of ±0.43 for terciles, 50 for the ceiling rung and the caps in §4.3 are choices, not estimates.
- The 2025–26 receiver lead was found by splitting on period after seeing the pooled cell. Treat its z of −2.9 accordingly.
- Real-ticket evidence is six tickets. It illustrates the rules and cannot test them.

---

## 11. Files and reproduction

Folder: `research/claude_architect/reports/CLA-317_scripts/`.

| File | Content |
|---|---|
| `README.md`, `s01_*.jq` to `s20b_*.jq` | The `jq` programs as run, inputs, outputs, field guide, traps |
| `man_def_game.jsonl`, `man_decode_check.json` | Man / zone / unlabelled counts per game and offence (1,710 rows, 2023–2025) and the decode checks |
| `mctx.json` | Prior-season and as-of man z per defence, per-game man counts, season level and spread |
| `sctx.json` | Per team-game: expected starter, `sr8`, scramble bucket, top-tenth flag, defence scramble index; cut points by season |
| `qr_legs.jsonl` | Quarterback rushing floors and ceilings at 80, 85 and 90%, plus every rung row, with context |
| `legs_u.jsonl` | Unified leg table: quarterback rushing, quarterback passing, receiver floors, game tails |
| `res_*.jsonl` | Printed result cells: receiver and passing floors by bucket, quarterback rushing cells, pair correlations, man-tercile cells |
| `shadow_cla317_2026w16.jsonl` | 350 shadow rows for Week 16 in the §7 schema, ungraded |
| `ticket_checks.jq`, `ticket_checks_ledger.jsonl` | The §6.2 ticket checks and their output over the 48 December tickets |
| `tests/` | 16 tagger fixture rows (15 real, 1 synthetic with a priced Protected ticker) and 8 fixture tickets (6 real, 2 synthetic), each with the expected output produced by the `jq` programs |
| `cla317_qb_scramble_rules.py`, `test_cla317_qb_scramble_rules.py` | Python port (tagger, ticket checks, wave checks, pair joint, replacement picker) and 29 test cases against the fixtures; not executed |

No file outside that folder and this report was written.
