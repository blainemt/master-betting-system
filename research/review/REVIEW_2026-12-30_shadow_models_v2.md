# Manager Review: shadow models v2 and pooled hypothesis tests v2 (2026-12-30)

Reviewer: Analysis Manager (The Auditor). Reviewed Dec 30 2026, about 11:59 PM PT.
Reviewed commit: `856bbcb55`
- `research/shadow_markets/SHADOW_MODELS_V2_2026-12-30.md`, `build_and_validate_shadow_models_v2.py`, `shadow_kalshi_scored_v2.jsonl`, `shadow_validation_results_v2.json`
- `research/shadow_hypotheses/HYPOTHESIS_TESTS_V2_2026-12-30.md`, `run_pregame_hypothesis_tests_v2.py`, `pregame_hypothesis_results_v2.json`
- 15 appended rows in `research/leg_veto/multiple_testing_ledger.jsonl`

Standard: `research/review/ANALYSIS_REVIEW_CHECKLIST.md`; prior review `research/review/REVIEW_2026-12-30_shadow_models.md` (`91aa34422`).
Reviewer scratch (not committed): `/workspace/review_shadow_v2_1230/`. `snapshots.db` and `data/nhl_goalie_pretip.sqlite3` opened read-only. No protected file edited. No bets placed.

## Verdict: CONDITIONAL

| Part | Verdict | One-line reason |
|---|---|---|
| Shadow models v2 | CONDITIONAL | Headline numbers reproduce, and the walk-forward is causal by date. But 336 of the 1,260 evaluated legs (27%) use an ask recorded after tip, and another 191 cannot be timed. The 94.01% vs 91.62% band split is not significant after clustering by game (CI -2.7 to +7.4 pp). |
| Hypothesis tests v2 | CONDITIONAL | "1 of 14, H2a q=0.0325" reproduces. But H2a is absent on taken legs (p=0.74) and on player props (p=0.40), its walk-forward OOS log-loss CI crosses zero, and it does not pass BH across the 26 pregame hypothesis tests (q=0.060). |

Nothing here changes live betting. The commit touches only `research/` files. Live config is unchanged: R7 `*PROT` routing on, R1 off, R4 off.

## 1. Claims checked

| Claim | Reproduced? | Review finding |
|---|---|---|
| Residual model beats ask: LL -0.00288, CI crosses zero | Yes | LL ask 0.30534, residual 0.30246, diff -0.00288. Reviewer bootstrap CI [-0.0139, +0.0046] (report [-0.0134, +0.0049]). On legs with a verified pre-tip ask (n=733, 145 games): -0.00781, CI [-0.0268, +0.0046]. Still crosses zero. |
| Strongest in NBA (-0.0124) and SPREAD (-0.0096) | Yes | NBA -0.01241, SPREAD -0.00961, both CIs cross zero. On verified pre-tip asks: NBA -0.0181 [-0.0509, +0.0028], SPREAD -0.0152 [-0.0482, +0.0044]. TOTAL is significantly worse than the ask (+0.0046, CI [+0.0005, +0.0089]). |
| Band 0.85-0.95: residual-qualified 94.01% vs rejected 91.62% | Yes, n is 157/167 | 157 of 167 = 94.01%; rejected 361 of 394 = 91.62%. Difference +2.39 pp, game-cluster bootstrap 95% CI [-2.72, +7.42] pp, bootstrap p about 0.34. Not significant. |
| 1 of 14 pooled hypotheses passed BH-FDR: H2a, q=0.0325 | Yes | beta -0.1354, SE 0.0445, p=0.0023, q=0.0325 within the 14. See section 4 for why this does not support a prop feature. |
| MDEs cut to 1.3-3.4 pp | Yes | 1.26-3.37 pp on the 13 testable tests. H3b is not testable (n=0). |

Matching reproduces: 1,918 / 1,922 matched, 0 outcome mismatches. Scored legs are unique by (ticker, side): 0 duplicates, and no ticker appears on both sides.

## 2. Leakage and as-of timing

**Walk-forward is causal.** Recalibration (Platt, Beta, isotonic), the blend and the residual model are each fit on `game_date < d` and predict date d. Team state (SRS, EWM, form, streaks, rest) is updated only after all games on a date are featurized. Ridge distribution fits use dates before each 14-day block. Residual features are standardized on training rows only. One docstring claim is false: it says lambda is "chosen via inner prior-only CV", but lambda is fixed at 120 (blend 2, Beta 4). Low risk, but correct the text.

**SRS / PIT ratings: OK.** NCAAB uses `adj_ratings_pit.parquet`, whose own header says ratings for a date use only games strictly before that date. Lookup takes the latest row <= game date. 191 of 202 NCAAB legs use it; no rating_asof is after game date. KenPom gold PIT is not used on any pre-holdout leg (all NCAAB legs are on or before Dec 21, first KenPom snapshot Dec 26). It is wired for forward slates only. The report says this.

**Form and hot hand: OK.** Both are built from prior dates only, with opponent adjustment from pre-date SRS.

**Injuries: timing OK, NHL feature dead.** Cutoff is `fetched_at <= cutoff`. Mixed timestamp formats (cutoff sometimes `-08:00`, fetches `+00:00`) are compared as strings, but the mismatch only drops valid earlier rows; it does not admit later rows. Injury rows attach to 1,019 legs. But NHL injury impact is zero on all 164 NHL legs with a feed: NHL box scores use names like "B. Tkachuk" while injury rows use "Troy Terry", so prior TOI is never found and every NHL player fails the 12-minute rotation filter. The NHL injury input carries no information.

**NHL goalies: timing OK.** `mins_to_tip > 0` and `captured_at <= cutoff`. Attached to 164 legs (Dec 26-27).

**Ask snapshot: pre-tip, verified.** All 436 snapshot asks were captured 30.1-50.5 minutes before tip (median 31). None is after tip.

**Placement-record asks: often post-tip. This is the main data problem.** 929 evaluated-source legs use the recorded `side_ask` when no snapshot exists. Tracing them:
- Skipped legs from prewarm pools: of those with a pool record, 262 were recorded in a pool generated after tip, 81 before tip. Example: `KXNBASPREAD-26DEC26PHXDAL-DAL9` NO, recorded ask 0.98 in the pool generated 7:19 PM PT Dec 26, while tip was 5:00 PM PT and the pre-tip NO ask was about 0.69. The pool marks it `phase: pregame` because its `start_utc` (04:00Z) is 3 hours later than the real tip (01:00Z).
- Placed combo legs: using placement time, quote time and source records, 212 were before tip, 54 after tip or flagged in-game, and 191 have no usable timestamp.

Evaluated walk-forward legs (n=1,260) by ask timing:

| Ask timing | Legs |
|---|---:|
| Pre-tip ladder snapshot | 436 |
| Placed combo, before tip | 212 |
| Pool, before tip | 85 |
| **Verified pre-tip** | **733** |
| Pool recorded after tip | 282 |
| Combo placed after tip / in-game | 54 |
| **Known post-tip** | **336** |
| Combo, time unknown | 191 |

Effect on the result: post-tip asks already reflect the score (ask log loss 0.1816, hit rate 94.6%, mean ask 0.9415). On those 336 legs the residual model is slightly worse than the ask (+0.00197). So the post-tip asks do not create the apparent edge; they dilute it. They do contaminate the benchmark and the band split.

## 3. The 94.01% vs 91.62% band split

| Subset (ask 0.85-0.95) | Qualified hits | Rejected hits | Diff | Game-cluster 95% CI |
|---|---|---|---:|---|
| All WF legs (report) | 157/167 = 94.01% | 361/394 = 91.62% | +2.39 pp | [-2.72, +7.42] pp |
| Verified pre-tip asks | 104/111 = 93.69% | 219/237 = 92.41% | +1.29 pp | [-4.44, +6.91] pp |
| Snapshot asks only | 64/65 = 98.46% | 127/133 = 95.49% | +2.97 pp | [-1.91, +8.09] pp |
| Excluding known post-tip | 132/140 = 94.29% | 309/336 = 91.96% | +2.32 pp | [-2.48, +7.25] pp |

- The split is not statistically significant in any subset. It is directionally positive, and mean asks are close (0.9070 vs 0.9006), so it is not just a price-mix artifact, but it is not established.
- The 167 qualified legs span 82 games (about 2.0 legs per game, 105 game-market pairs), so the effective sample is much smaller than 167.
- Concentration: 70 of 167 fall on Dec 27 and 39 on Dec 21. Qualified legs are 114 NO and 53 YES.
- "13.9 legs per band date" is 167 / 12 dates with band legs. Fine if labeled that way.

## 4. Hypothesis tests

**Dedupe: OK.** The pool is 6,076 unique (ticker, side) legs: 3,311 taken (`pre_holdout_ge85.jsonl`), 1,664 skipped from the causal CSV, 1,101 added from shadow v2. 0 duplicates. One ticker appears on both sides. 6,034 match a game. No holdout dates (range Oct 8 - Dec 27).

**H2a reproduced** (n=6,034, 827 games, beta -0.1354, p=0.0023), but it does not hold where it would be used:

| H2a subset | n (games) | beta / SD | p |
|---|---|---:|---:|
| All pooled (report) | 6,034 (827) | -0.1354 | 0.0023 |
| Taken legs | 3,269 (433) | -0.0233 | 0.7418 |
| Skipped legs | 2,765 (521) | -0.2234 | 0.0001 |
| Player props, all | 3,573 (266) | -0.0505 | 0.4016 |
| Player props, taken | 2,758 (260) | -0.0204 | 0.7770 |
| Player props, ask 0.85-0.95 | 2,383 (250) | +0.0259 | 0.7079 |
| Game markets (spread/total/team total/ML) | 2,461 (657) | -0.1992 | 0.0026 |
| Legs with a recorded ask | 5,027 (629) | -0.1033 | 0.0393 |
| Legs with no ask (base_p = 0.85 for 643 skipped legs) | 1,007 (304) | -0.2270 | 0.0240 |
| NBA / NFL / NHL / NCAAB / NCAAF | — | -0.073 / -0.009 / +0.019 / -0.082 / -0.466 | 0.25 / 0.94 / 0.86 / 0.53 / 0.036 |

- **Skipped legs drive the result.** The effect is absent on taken legs. Including skipped legs is right for the full 2x2, but a pooled pass carried by skipped legs cannot be read as a fix for the legs we bet.
- **Not a player-prop effect.** It sits in game markets. On props in the ladder band the sign flips.
- **Baseline problem.** 643 skipped legs from the causal CSV have no ask, and their baseline is a flat 0.85, so price is not controlled for them. 1,007 legs overall lack an ask.
- **Walk-forward OOS log-loss delta -0.00072, CI [-0.00223, +0.00075]** crosses zero. The in-sample slope does not translate into out-of-sample accuracy.
- **Multiple testing.** Within the 14: q=0.0325. Across the 26 pregame hypothesis tests (v1 12 + v2 14): q=0.060, not a pass. Across all 70 ledger rows with a p-value: q=0.010, which passes only because many earlier price-filter tests have very small p-values; that is not the right family for a new feature claim. The honest statement: H2a passes only inside its own batch of 14.
- Raw quartile view: hit minus baseline is +2.61, +1.90, +1.37, -0.22 pp from lowest to highest expected-blowout quartile. The gap is about 2-3 pp and concentrated in the top quartile.
- H2a is a game-level feature shared by every leg in a game, so clustering by game is required; the test does cluster.
- Sports note: expected blowouts can cut starter minutes late (props) and change alt-line outcomes (game lines). Those are different mechanisms and should be tested separately, by market and side.

**Other checks.** H3b refs is n=0 because ref strings are split on commas while the CSV stores semicolons. NHL player names in box scores do not match injury names (see section 2). Hot hand (H5a) is null pooled (p=0.81, MDE 1.38 pp); recent form (H5b) is suggestive only (p=0.052, q=0.24). Neither supports a live change.

## 5. Holdout and live config

- Holdout (Dec 28 2026 - Feb 25 2027): untouched. All game loads filter `< 2026-12-28`; latest scored or pooled leg date is Dec 27 2026.
- Live config: unchanged by the commit. Current `live_rules_config.json`: `route_yes_props_to_prot` true, `ncaab_total_yes_reprice` false, `winners_curse_penalty` false.

## 6. Decisions requested

**(a) Should the residual model start forward shadow logging every slate? Yes, shadow only.** The direction is promising on verified pre-tip asks (LL -0.0078 overall, NBA -0.018, SPREAD -0.015), but no CI is below zero, and the band split is not significant. Forward logging costs nothing live and is the only clean way to settle it.

Exact promotion gate (all required, pre-registered before the first forward slate):
1. Shadow only. Score every slate's TEAMTOTAL / SPREAD / TOTAL legs, taken and skipped, with the residual model fit only on earlier dates.
2. Use only asks captured before tip, at or before the decision time. Drop any leg whose ask comes from a pool generated after tip or an in-game combo. Record the ask timestamp on every row.
3. At least 7 forward slates, at least 300 legs with pre-tip asks, and at least 50 games.
4. Game-clustered 95% CI for residual log loss minus ask log loss entirely below 0, and the same for Brier.
5. In the 0.85-0.95 ask band, residual-qualified minus residual-rejected hit rate has a game-clustered 95% CI entirely above 0, and qualified legs are profitable after fee against the pre-tip ask.
6. Forward tests logged in the multiple-testing ledger and passing BH-FDR.
7. The leg probability used for picks must carry our own sports signal, not be the ask relabeled. Report the residual weights and the own-model contribution.
8. Manager review of the forward log before any live change.

**(b) Should H2a (expected blowout) become a shadow feature for player props in the main model? No.** On player props beta is -0.0505 (p=0.40); on taken props -0.0204 (p=0.78); on props priced 0.85-0.95 the sign is positive (p=0.71). The pooled pass comes from skipped legs and game markets, and the OOS log-loss CI crosses zero. Keep H2a as a logged hypothesis for game markets (spread, total, team total), split by side, and re-test props separately with minutes and starter-benching outcomes once forward pre-tip data accumulates. Do not add it to the prop model now.

## 7. Fix list

**Must fix before these results are reported as final**
1. Re-score the shadow evaluation using only verified pre-tip asks, and report the timing breakdown in section 2. Owner: Modeling.
2. Report the band split with the game-clustered CI and say it is not significant. Owner: Modeling.
3. Restate H2a as "passes within its batch of 14 only; absent on taken legs and player props; OOS CI crosses zero". Owner: Research.

**Next**
4. Fix pool `start_utc` / `phase` so pools generated after tip are not labeled pregame, and tag post-tip asks in the causal CSV. Owner: Data & Ops.
5. Fix NHL player-name matching ("B. Tkachuk" vs full names) so NHL injuries carry information. Owner: Modeling.
6. Give the 643 skipped legs without an ask a real pre-tip price, or exclude them from baseline-offset tests. Owner: Research.
7. Split ref strings on semicolons so H3b can be tested. Owner: Research.
8. Correct the lambda docstring. Owner: Modeling.

## Corrected numbers to use

- Residual vs ask, all WF legs: LL -0.00288, CI crosses zero (confirmed). Verified pre-tip asks only (733 legs, 145 games): LL -0.00781, CI [-0.0268, +0.0046], still crosses zero.
- NBA -0.0124 and SPREAD -0.0096 (confirmed), neither significant.
- Band: 157/167 = 94.01% vs 361/394 = 91.62%, +2.39 pp, game-cluster CI [-2.72, +7.42] pp. Verified pre-tip: 104/111 = 93.69% vs 219/237 = 92.41%, +1.29 pp, CI [-4.44, +6.91] pp.
- Ask timing of the 1,260 WF legs: 733 verified pre-tip, 336 known post-tip, 191 unknown.
- Hypotheses: 6,076 unique legs (no double count). H2a q=0.0325 within 14; q=0.060 across 26 pregame tests; taken legs p=0.74; props p=0.40.
