# Manager Review: causal sports post-mortem (2026-12-30)

Reviewer: Analysis Manager (The Auditor). Reviewed Dec 30 2026, about 10:43 PM PT.
Reviewed: commit \`d7ee40ba5\`: \`research/leg_veto/CAUSAL_POSTMORTEM_2026-12-30.md\`, \`causal_postmortem_legs_2026-12-30.csv\`, \`build_causal_dataset.py\`, \`analyze_causal_2x2.py\`, \`deep_niche_and_shamet.py\`, and the 19 additions to \`multiple_testing_ledger.jsonl\`.
Checklist: \`research/review/ANALYSIS_REVIEW_CHECKLIST.md\`. Previous review: \`REVIEW_2026-12-30_leg_veto.md\`.
Reviewer scratch scripts (not committed): \`/workspace/review_causal_1230/\`. Databases opened read-only; no bets placed.

## Verdict: FAIL

Do not report this as a final analysis and do not promote any of its new features. The underlying box scores, most counts, and most Shamet numbers are real, and the four-cell dataset is a useful start. But the #1 feature repeats the integer fix that was already rejected, the 54.7% "knowable pregame" figure is assigned from post-game events, the skipped-leg comparison is not apples-to-apples, and the Shamet conclusion is not established.

Use only this corrected summary until the report is revised: "We joined 2,322 taken and skipped legs to game data. The game data suggest several pregame factors to test, mostly around minutes, pace, blowouts and matchups. None of these factors has yet been shown to reduce misses, and the saved model distributions already predict exact-line results well."

**Live state checked now:** \`live_rules_config.json\` has R1 \`ncaab_total_yes_reprice=false\`, R4 \`winners_curse_penalty=false\`, and R7 \`route_yes_props_to_prot=true\`, consistent with \`0ba4429ba\`. \`fast_parlay_placer.py\` still calls both hooks (lines 2150 and 2163); with this config, only R7 changes legs. Leave this state unchanged for the Dec 31 9:30 AM PT ladder. I found no wiring that puts the new causal features live.

## Data integrity

- The CSV has 2,322 rows: 329 taken misses, 329 sampled taken hits, 1,535 skipped hits, 129 skipped misses. No duplicate (ticker, side); no overlap between skipped legs and the full taken set; \`hit\`, \`miss\` and \`outcome\` agree on every row. Game dates run from 2026-11-04 to 2026-12-27, with zero holdout rows. Source: \`pre_holdout_ge85.jsonl\`, 3,311 rows (sha256 prefix \`639a467a8b1110f1\`); CSV sha256 prefix \`ef8edcc1575422c6\`. Taken misses span 173 games and 26 dates.
- The report does not state snapshot times, the control-matching fallbacks, or how ungraded skipped legs were handled. Matching is by sport, market, stat and ask band, falling back to broader keys; 328/329 ordered pairs match exactly, but only 218/329 have the same side (YES/NO).
- 24 Kalshi markets in the grading cache settled as \`scalar\` and were silently excluded by the yes/no grader. Across the 87 pools, 2,068 unique pre-holdout candidates exist; 1,664 are graded skips. Of the other 404, 24 are scalar settlements and 380 are uncached (consistent with legs that were taken). Report the exclusion counts.
- The first pool snapshot is kept unless a later one supplies a missing \`model_p\`; the last dropped entry wins. Dropped entries with no side default to YES. Skip reasons for retained pool legs are reconstructed by the script rather than read from a recorded decision.

## 1. #1 feature: integer boundary (changes a conclusion)

**Keep P(X >= N). Do not ship an N - 0.5 shift.** Both \`mandatory_model_gate._pmf_ge\` and \`prewarm_pool._pmf_ge\` still sum \`pmf[k:]\` from \`k = ceil(rung)\`. The historical recorded probabilities agree:

- Pre-tip saved PMFs, 1,290 NO legs: mean absolute difference from recorded \`model_p\` is 0.0036 using P(X >= N), versus 0.0424 using the incorrect P(X > N). 1,270/1,290 are closer to the correct threshold.
- 918 YES legs: 0.0262 versus 0.1437; 901/918 closer to the correct threshold.
- NHL points, 503 legs: 0.0057 versus 0.0767; 502/503 closer to the correct threshold.

Section 4.1 says "Kalshi correctly priced \`N+\` as \`>= N\` while our model priced \`> N\`." That is false. Section 5.2 calls it a "100%" exact math fix. Both must be deleted.

**The question is whether the PMF under-weights X = N. Overall, it does not.** I compared full pre-holdout taken props (wins and losses, not only misses) with saved forecasts in \`data/predictions/\`. For each leg I used the latest forecast before placement when available (158 legs), otherwise the earliest forecast before tip (2,050). Missing NBA settlement values were recovered from ESPN box scores; all recovered and original values agree with the recorded win/loss. Intervals below are 95% game-cluster bootstrap intervals for observed minus predicted.

| NO props, pre-tip forecasts | n | Games | Predicted X=N | Observed X=N | Predicted % | Observed % (Wilson 95%) | Diff, pp [95% CI] |
|---|---:|---:|---:|---:|---:|---:|---|
| NBA 3PM | 297 | 67 | 16.4 | 16 | 5.5 | 5.4 (3.3–8.6) | -0.1 [-2.7, +2.9] |
| NBA AST | 214 | 72 | 8.2 | 8 | 3.8 | 3.7 (1.9–7.2) | -0.1 [-2.6, +2.8] |
| NBA PTS | 321 | 90 | 5.7 | 7 | 1.8 | 2.2 (1.1–4.4) | +0.4 [-1.2, +2.3] |
| NBA REB | 294 | 86 | 11.1 | 9 | 3.8 | 3.1 (1.6–5.7) | -0.7 [-2.5, +1.5] |
| NBA PRA | 14 | 8 | 0.2 | 0 | 1.5 | 0.0 (0–21.5) | too small |
| NHL PTS | 150 | 36 | 11.8 | 7 | 7.9 | 4.7 (2.3–9.3) | -3.2 [-6.3, +0.2] |
| **All pre-tip NO** | **1,290** | **138** | **53.5** | **47** | **4.1** | **3.6 (2.7–4.8)** | **-0.5 [-1.6, +0.6]** |

| YES props, pre-tip (X=N is a YES win) | n | Games | Predicted X=N | Observed X=N | Diff, pp [95% CI] |
|---|---:|---:|---:|---:|---|
| NBA 3PM | 191 | 85 | 38.2 | 32 | -3.2 [-8.3, +2.0] |
| NBA AST | 140 | 71 | 15.6 | 12 | -2.6 [-6.9, +2.5] |
| NBA PTS | 128 | 68 | 5.6 | 4 | -1.3 [-3.8, +1.5] |
| NBA REB | 439 | 118 | 50.8 | 52 | +0.3 [-2.5, +3.2] |
| NBA PRA | 18 | 12 | 0.7 | 0 | too small |
| NFL REC | 2 | 2 | 0.3 | 0 | too small |
| **All pre-tip YES** | **918** | **127** | **111.2** | **100** | **-1.2 [-3.2, +0.7]** |

- **NHL sensitivity:** most saved NHL files have a \`generated\` time after tip. For 353 such NHL NO legs, those files predicted 27.3 exact results and 24 occurred. Combined NHL: 503 legs, 90 games, predicted 39.1, observed 31. In the 312 NHL legs where the saved PMF matches recorded \`model_p\` within 0.005, predicted 24.0, observed 18. The 353 late files are not claimed as verified pre-tip forecasts.
- NFL yardage forecasts store no PMF, so NFL discrete-point calibration is mostly unavailable. This is a logging gap.
- On pre-tip NO legs, 47 of 106 misses landed exactly on N; the saved distributions predicted 53.5 exact misses and 122.1 misses overall. Landing on N is simply the most common single way for a NO leg to lose.
- The NO >= 0.95 subgroup is the only directionally contrary pocket: 189 legs, 50 games, 8 exact results versus 4.0 predicted (and 10 misses versus 6.4 expected from recorded probabilities). Interval: -0.7 to +5.1 pp. Treat this as a **hypothesis to monitor**. NHL also had 13 results above N versus 9.0 predicted, against fewer exact results.
- Across the full 3,311 taken legs, recorded model probabilities imply 312.6 misses; 329 occurred.

Therefore no threshold change and no global redistribution of mass toward N is justified. If later data show a need, the correct fix would be a distribution/calibration change that preserves P(X >= N) and is checked on all outcomes. Shrinking tailored only to missed NO legs would be wrong.

**Ledger:** the only causal test that passes BH-FDR is \`exact_int_boundary_no\`, 71/138 misses vs 0/156 winning controls, p stored as 0.0. A winning NO leg is X < N, so its control count is zero **by definition**. This p-value provides no evidence of a model error. Mark the ledger entry invalid by appending a correction; do not delete history.

## 2. Causal tags and "knowable pregame" (changes a conclusion)

The counts reproduce: 180/329 knowable (54.7%, Wilson 49.3–60.0%), 84/329 partial, 65/329 variance. These are **heuristic labels, not measured predictability**. \`analyze_causal_2x2.py\` assigns predictability solely from the first matching rule in an ordered hierarchy (lines 721–765). Almost every rule uses final box scores, final margins, realized pace, or actual minutes. No leg is checked for whether a specific pregame signal existed.

- **71 integer misses** take priority over every sports cause. 59 of them carry another recorded tag (25 teammate DNP, 20 hot shooting, 14 goalie, 11 OT, 11 minutes surge, 11 fouls). The count of 71 is not a sports cause.
- Removing only those 71 leaves **109/329 (33.1%)**, and that remainder is still not verified as predictable. I would report **no quantified share of misses as proven knowable pregame**.
- **Teammate scratches (23, 18 games):** the code counts every teammate DNP in the final ESPN box score. Of 64 DNP entries behind these 23 legs, 50 were "COACH'S DECISION"; 13/23 legs had only coach's-decision DNPs. The Nov 27 Dosunmu example lists three coach's-decision DNPs; Isaiah Joe played exactly his 27-minute baseline, below the 5-minute surge definition. The control test recorded in the ledger is null: 63/93 vs 65/107, lift 1.12, p=0.304. The claim that Kalshi "immediately repriced" those scratches is unsupported.
- **Minutes (19 surges, 5 cuts):** 17/19 surge baselines are fallbacks rather than the minutes stored on the leg. Across NBA taken props, 148 miss rows and 161 control rows use the NBA season average fetched **Dec 30**, which includes the game itself and later games. Keegan Murray's 12.0-minute figure conflicts with our own saved pregame forecast of **29.8 minutes**; he played 40. Still a large miss, but a different one.
- **Blowout benching (19, 13 games):** the proposed pregame rule (\`|spread| >= 10\`) covers only 1 of 18 legs with a known spread; median absolute spread was 6.5. Six of the 19 played within 3 minutes of baseline or more. \`blowout_sat\` can trigger merely because the player's last mentioned play occurred with a large margin. Controls also had this pattern often: realized blowout-bench test 30/91 misses vs 20/77 controls, p=0.324.
- **Pace (26, only 12 games):** NBA pace is compared with fixed cutoffs (95.5 / 104.5), not with a pregame forecast. All 26 are YES legs stacked across a few games.
- **NCAAB (14):** every remaining NCAAB YES total miss is labeled knowable, including 5 with no pace or KenPom data.
- **DNP / injury:** both \`dnp_or_early_exit\` misses were players who actually played (Keon Coleman, Dylan Harper); neither was a DNP. \`in_game_injury\` is inferred from minutes below 62% of baseline, without checking for an injury.
- **Injury data coverage:** retained \`injury_snapshot\` rows for this period begin Dec 23 2026 UTC (Dec 22 PT). My search for pre-tip injury records before that date therefore cannot establish that no injury was known. What it does show is that the tagging code itself did not use teammate injury snapshots: \`inj_out_by_date_team\` is loaded and never used. The code also joins injuries and goalies by the UTC date prefix.
- **Reference snapshots:** KenPom, CTG and BBall Index values from Dec 26–27 were applied to November and early-December games. They are pre-holdout, but they are not pregame for those earlier games.
- **NCAAB explanation:** the reported AdjEM difference (18.75 vs 15.17) shrinks to **16.96 vs 16.61** when each game is weighted once (14 miss games and 24 control games with KenPom data). Average final margin was **smaller** on misses (13.96) than controls (16.34). Actual pace was slower on misses (62.98 vs 67.38), which is real, but neither the mechanism of late clock-bleeding nor a usable pregame AdjEM >= 15 signal is shown. Stacked rungs in a few games inflate the leg-level gap.
- **Hits:** \`garbage_time_saved\` marks a YES hit if the player recorded any referenced scoring, rebound or assist in Q4 with a 15+ margin, without showing that the leg needed that play. \`ot_saved_hit\` similarly marks any YES hit in an OT game. So 28.6% "thin or luck-assisted" overstates luck.

Realize that many losses have an understandable post-game story without being forecastable. Re-label these as descriptive game patterns, and give each leg a separate field listing timestamped pregame evidence: known before placement, known only before tip, unknown because no snapshot exists, or not known.

## 3. The 2x2 comparison (changes a conclusion)

| Dec 26–27 game dates | n | Hit % (Wilson 95%) | Games | Mean ask | Mean model p |
|---|---:|---|---:|---:|---:|
| Taken, all | 421 | 91.45 (88.4–93.8) | 34 | 0.915 | 0.908 |
| Skipped, all | 1,664 | 92.25 (90.9–93.4) | 38 | 0.929 (1,021 known) | 0.807 (324 known) |
| Taken, ask 0.85–0.95 | 318 | 89.94 (86.1–92.8) | 34 | 0.911 | 0.903 |
| Skipped, ask 0.85–0.95 | 272 | 90.07 (85.9–93.1) | 35 | 0.901 | 0.818 (153 known) |

The counts in section 3.1 reproduce. The interpretation needs correction.

- **Time and mix:** only two dates, and 1,504/1,664 skipped legs (90.4%) are from Dec 27. On Dec 26 skipped legs hit 93.75% (150/160) vs taken 88.48% (215/243); on Dec 27 the order reverses, 92.09% (1,385/1,504) vs 95.51% (170/178). Taken legs are 413/421 player props; skipped legs include 817 spreads, totals and team totals. NFL is 552/1,664 skipped vs 34/421 taken. There are **no skipped NCAAB legs** and no MLB.
- **Price:** 643 skipped legs (38.6%) have no ask, and 561 (33.7%) are above the 0.95 cap (546/561 hit). Those 1,204 legs cannot be compared directly with current ladder candidates.
- **Within the 0.85–0.95 band**, average prices are reasonably close, so this is the fairest comparison. Difference skipped minus taken: +0.14 pp, game-cluster bootstrap 95% CI **-5.8 to +5.4 pp**. Overall difference CI: -3.2 to +4.7 pp. Standardizing skipped legs to the taken ask-band mix gives 90.69% vs 89.94%. The band also contains 98/272 legs whose model probability was below 0.85 (85 hits).
- **Correlation:** 1,664 skipped legs span 38 games, up to 94 legs in one game. The concentration measure n² / sum(legs per game squared) is 27.1, and at most 38 games are independent; the true effective number of legs depends on within-game correlation. Multiple rungs of the same total often win or lose together.
- **No model / market prices:** 520 of 697 \`no_model_p\` legs are \`sharp\`; 177 are \`NO_MODEL_P\`. Their 94.98% hit rate is close to their mean ask of 0.9533: about **-0.35 cents per $1 contract before fees**. Only 119 (108 hits) are inside 0.85–0.95. These are candidates for building our own models, not evidence that we missed profitable legs.
- **Dedupe:** 143 legs, none with an ask. 85 were removed by max 1 total/team-total per game (81 hits), 18 by another team-total cap (17 hits), and **40 were conflicting YES/NO sides of the same team total** (38 hits). Relaxing all of them would add contradictory or highly correlated legs to tickets. Keep one line per player+stat and do not add opposite sides.
- **Prob gate:** all 476 legs were dropped with \`best_p < 0.70\`; median best_p was **0.557**, and none reached 0.85. The report's suggestion of missing/stale model scores is not what these records show. No asks are recorded, so their economic value is unknown.
- **Small "lost edge" groups:** \`model_below_ask\` 29/30 (Wilson 83.3–99.4%), \`qualified_not_selected\` 23/25, \`dropped_tail_vet\` 24/24 with no recorded ask. The first and third consist of legs our own model rated below the asking price. Adding them would violate the standing model >= ask + fee rule unless our model is improved.
- **Sports explanations for skipped legs** are thin: section 3 lists causes for skipped misses and barely explains skipped hits. Explain skipped winners by game as well: e.g., whether a team total was cleared because of high pace, a blowout, or normal scoring.
- The line convention also differs: 1,632 skipped legs store \`floor_strike\` (N - 0.5), while taken legs store N. No skipped leg has \`exact_integer_hit_line=True\`; at least 87 skipped YES prop hits landed exactly on the normalized integer. Normalize before comparing tags.

The coverage gap itself is verified: the Dec 26–27 taken set had no spreads, totals or team totals, while many such candidates went unmodeled. Building our own models for those markets remains worthwhile.

## 4. Niche findings: hypotheses only

| Finding | Correction |
|---|---|
| Catch-and-shoot 5/18 vs 1/15, "4.17x", "High" recurrence | **Hypothesis.** Fisher exact p=0.186 (normal p=0.117); Wilson intervals 12.5–50.9% and 1.2–29.8%. In the full matched pre-holdout NBA 3PM YES data, high C&S shooters had **5/66 misses (7.6%, 47 games)** vs **13/125 (10.4%, 71 games)** for lower C&S: the direction reverses. Four of the five sampled misses were tagged foul trouble and one blowout benching. Uses Dec 30 season tracking. |
| Referees at 70–74% "miss share" | **Hypothesis.** These are not miss rates; the sample is deliberately enriched with misses, and the four referees are the top of an unlogged scan. Each covers only 4–8 games. Using all taken legs in those same games: Butler 14/92 misses (hit 84.8%), Dagher 16/88 (81.8%), Lewis 15/99 (84.8%), Barnaky 14/106 (86.7%). Still lower than the overall 90.1%, and still unadjusted for sport/market and selection, so worth testing prospectively. |
| Altitude 2.00x | **Hypothesis.** 12/258 vs 6/258, p=0.150; 7 missed-leg games and 6 control games. |
| 3PT-foul non-crediting | **Hypothesis.** No calculation supports "~2–3% of 3PM misses". |
| Defender matchups | **Hypothesis.** Elite-defender test: 15/18 vs 12/15, p=0.804. |

The ledger correctly contains 19 new tests (59 total), and BH is computed correctly over those 19. It omits referee scans, skip-reason comparisons, NCAAB threshold choices, and individual examples. Its 22:30:00 timestamp is hardcoded. The column "Odds Lift" is actually a ratio of proportions. Tests use independent-leg normal approximations despite clustering. The report displays 11 of the 19 tests.

## 5. Shamet example

**Most cited numbers trace to real data. I found no evidence that the main tracking numbers were invented.** The committed scripts saved neither the defender-distance responses nor the ESPN Dec 30 response, so I re-fetched the same public endpoints.

| Claim | Verification |
|---|---|
| Season baseline 28.1 MIN, 5.6 3PA, 2.4 3PM, 44.1%; C&S 4.1 3PA at 46.2% (73.2%) | Matches cached NBA.com tables fetched Dec 30, 29 games. Pull-ups are **1.4/game** in the cached table; the reported 1.43 is a negligible, unverified difference. |
| Closest defender: 2.82 at 49.4%, 2.00 at 41.1%, 0.79 at 31.8%, 0.07 | Matches re-fetched NBA \`playerdashptshots\`. Open + wide-open = 84.8% of attempts. The 0–2 ft bucket records made attempts at 100% on 0.07/game, so "literally cannot get the shot off" overstates it. |
| BBall Index Dec 26: Bailey A/95, Mykhailiuk A/94, Okogie A/96 and D-LEBRON +1.02 | Matches the local Dec 26 file, including roles. Height 6'10" and 7'0" wingspan are not in that file; I did not trace those two attributes. |
| NYK 115, Utah 111; Shamet 24 MIN, 5 PTS, 1–4 FG, 0–2 3PT, 3–3 FT, 4 PF; Utah defenders' minutes | Matches ESPN 401910224. |
| Q1 3:12 three free throws; Q2 5:08 third foul and substitution for Clarkson; Q3 8:17 to end with no shot attempts | Matches ESPN play-by-play. None of the committed scripts extracts this timeline, so it should be saved as evidence. |

**Change the verdict from "empirically confirmed" to plausible but unconfirmed.** The seasonal profile and Utah's team-level defender grades do not show that Bailey, Mykhailiuk or Okogie guarded Shamet. The stage-3 script does not fetch Shamet's game-specific matchups; my re-fetch of \`boxscorematchupsv3\` for 0022600475 returned no player matchups. Foul trouble is equally consistent with the timeline. Also, ESPN text shows only one of his two recorded three-point attempts; the box-score total stands.

Historical matchup examples: Reaves vs Braun (0/0, about 8 possessions) and Murphy vs Bridges (0/1) and Hart (0/0) match the NBA data. **Kyrie Irving's 0/4 vs Jalen Suggs does not**: Irving was 0/4 overall, but **0/0 in about 13 partial possessions against Suggs**. The Camara vs Herbert Jones game timed out during my check and remains unverified. Save all raw responses with fetch timestamps in the repo or a durable data store.

## 6. Top-8 "misses preventable" counts (changes a conclusion)

No script calculates these estimates, and no counterfactual was run. The eight ranges sum to **146–212 misses** out of 329.

- Primary causes are mutually exclusive, so the **primary-cause denominators** for features 1–5 do not overlap each other.
- Feature 2's denominator is wrong: 23 teammate + 19 surge + 5 cut = **47**, not 42.
- Features 3 and 4 both propose using the same NCAAB AdjEM mismatch / clock-bleeding mechanism. Feature 7 overlaps primary causes assigned to other features: its 25 goalie or injured-YES misses include 5 foul-trouble, 5 NFL game-script and 2 blowout-bench misses. Feature 6: all 5 high-C&S 3PM misses are already attributed to fouls (4) or blowouts (1).
- Including secondary tags, a reviewer reconstruction of all eight feature groups has **384 assignments across 264 unique misses; 103 misses fall into two or more groups**. The 30 overlaps between exact-integer misses and usage/minutes changes are the largest pair. This reconstruction depends on how features 6–8 are defined, but the overlap is clear.
- Feature 1 starts by claiming 35–50 preventable misses for a fix that addresses no demonstrated error. Removing a miss from the model probability is also different from preventing a loss: any probability penalty changes ranking and may remove many winners.
- Feature 8's "~800+ winners recovered" is 662 + 136 = 798 nominal winning legs from two days. It includes above-cap prices, unknown prices, conflicting sides and correlated rungs.

Replace these with: unique legs and unique games touched by each feature; probability and log-loss change on data not used for fitting; pool size before and after; winners and misses added or removed; and dollars after fees. Present per-feature impacts as incremental additions in a fixed order, plus one combined result. Do not add standalone estimates together.

## Checklist coverage and missing items

| Area | Reviewer assessment |
|---|---|
| 1 Data integrity | Counts reproduce; provenance, snapshot time and exclusions incomplete. |
| 2 Leakage | CSV respects the Dec 28 holdout boundary. Dec 30 Shamet case is labeled illustrative. Tags and some baselines use post-game or later-season information. |
| 3 Statistics | No confidence intervals or cluster adjustment in the report; incomplete test logging; only FDR pass is circular. |
| 4 Sports causality | More game data than the previous study, but automated tags are presented as causes and as pregame knowledge. Section 4.1 still attributes market knowledge without direct evidence. |
| 5 Full 2x2 | All four cells exist; skipped vs taken is only partly comparable; skipped wins need sports explanations. |
| 6 Niche factors | Search was done; several findings need relabeling as hypotheses. |
| 7 Six sports | Proposals cover all six, but there are 0 MLB and 32 NCAAF legs in the taken data; label those extensions as untested. |
| 8 Widening | The report says it re-prices rather than vetoes. In the existing live path, repricing below 0.85 or below ask drops the leg. Every proposed adjustment must report resulting pool size. |
| 9 Blaine's rules | Recovering legs that our model puts below ask conflicts with model >= ask + fee. Use pre-placement spreads, not closing or live lines as feature 3 suggests. NCAAB allowed; keep it. |
| 10 Recommendations | No owners and no dollar impacts. |
| 11 Shadow vs live | Current live config is correct (R7 only). Report gives no promotion criteria. |

## Approved build order

**Validated** here means the underlying fact or data need is verified. No new predictive feature in this analysis has demonstrated an accuracy gain.

1. **Keep current live settings (validated).** Owner: Bet Placer. Before Dec 31 9:30 AM PT: preserve P(X >= N), R1 and R4 off, R7 *PROT on. Close the integer-shift item. Expected impact: 0 pool change; avoids breaking calibrated thresholds.
2. **Correct the report and save evidence (approved now).** Owner: leg_veto / Research. Fix sections 1, 3, 4.1, 4.2, 5, 6 and 7; append ledger correction; persist raw tracking responses and the timing of every feature. Log every taken and skipped candidate with model probability, full PMF or at least P(X=N), ask, actual skip reason, side-first status, minutes forecast and as-of timestamps. Normalize all lines to N.
3. **Build our own models for unmodeled team totals, spreads and totals in shadow (validated coverage gap; model performance unproven).** Owner: Modeling / market-coverage lane. Start with the 119 unmodeled legs in the 0.85–0.95 band across these two days as a sizing reference (108 hits), while scanning all dates. Do not use sharp or Kalshi prices as the leg probability. Keep R7 protection for props.
4. **Minutes and teammate-availability redistribution (shadow hypothesis, highest-priority sports feature).** Owner: NBA Modeling. Use only confirmed pre-placement absences of rotation players, exclude coach's-decision bench DNPs, reconcile Rotowire with the model's own minutes, and model minutes uncertainty. Extend to NFL snaps, NHL ice time, NCAAB and NCAAF roles, and MLB lineups.
5. **Pace, energy and blowout distributions (shadow hypothesis).** Owners: NCAAB Specialist and Modeling. Use as-of-time KenPom, rest, travel, and pre-placement spreads; test combined blowout + pace features jointly and count their effects once. Weight games rather than stacked rungs in diagnostics.
6. **Foul tendency, referees, goalie confirmation, OT and altitude (shadow hypotheses).** Owner: Modeling. Referees and fouls need comparison against all legs, not the enriched sample.
7. **Catch-and-shoot and defender matchups, plus 3PT-foul rates (shadow hypotheses).** Owner: Research. Collect game-specific pregame expected matchups and previous-game tracking; Shamet remains an illustrative case.

**Correlation-aware widening (shadow):** allow additional totals from the same game only as separate ticket alternatives or with an explicit correlation adjustment. Never add opposite sides of the same conflict. Keep the 85% floor and model >= ask + fee; improve the underlying model before readmitting legs below those rules.

**Promotion rule for every new feature:** freeze the specification and log it before evaluation; require at least 7 forward slates, 300 graded legs and 50 games; compare with the current model using game-clustered confidence intervals for log loss/Brier score and calibration; report pool size and dollars; apply BH-FDR across all variants. Do not repeatedly tune on the sealed Dec 28–Feb 25 holdout.

## Required fixes

**Must fix before reporting as final or any live change:** withdraw the integer fix and the 35–50 estimate (1); replace 54.7% and 80.2% with descriptive labels (2); restate the skipped-leg findings and the ~800 recovered winners (3); label all niche findings and Shamet as hypotheses and correct Kyrie vs Suggs (4–5); remove or de-duplicate the preventable-miss estimates (6); add owners, pool sizes and promotion criteria.

**Nice to have:** add confidence intervals everywhere; match controls on YES/NO side; save the remaining omitted ledger tests.
