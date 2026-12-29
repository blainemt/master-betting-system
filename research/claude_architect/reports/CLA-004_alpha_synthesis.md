# CLA-004: Podcast and Scribd alpha synthesis, ranked roadmap for Freebuff

Date: 2026-12-26. Author: Claude (Chief Quant and Pre-Live Auditor). Research only.

## Executive summary

1. **No new pricing edge from either corpus is demonstrated.** Most testable ideas are already tested (mostly NO EDGE) or queued. Do not mine them again under new names.
2. **Audit defect (verified):** FBQ-702 grades NFL home cover with the wrong sign. Its NFL team-spread results and its positive frozen-evaluator score (BSS +0.029) are invalid. Do not use them for Week 17/18.
3. **The evaluator passed those mislabeled outcomes.** Add a label-sanity gate before trusting more "PROMOTE_OK" results.
4. **Biggest money unknown:** what makers quote on 2-3 leg same-game combos. Repo studies found zero real same-game 2/3-leg quotes. Collecting them needs Blaine's approval, because an RFQ is a Kalshi write.
5. **Time-boxed:** NFL Week 17 starts Dec 31 and Week 18 is Jan 10. Bowl opt-out capture only has value if it starts now.
6. The roadmap has 19 items: 7 quick wins and 12 deeper or gated builds.

## 0. How to read this

**Evidence tags**

| Tag | Meaning |
|---|---|
| [V] | I checked it in code or data this session |
| [R] | Reported by a repo document; I did not re-run it |
| [C] | My own arithmetic |
| [H] | Hypothesis |

**Status tags:** FIX (repair a prior result), NEW (I found no prior test), CAPTURE (data does not exist locally), QUEUED (already in the Freebuff queue; do not open a duplicate).

**Effort:** S = one job on existing panels. M = one or two jobs plus a new join or module. L = new data capture over weeks.

**Leverage:** the expected effect on decisions or dollars, not a probability of edge. Priors for EDGE are low everywhere.

**Common protocol P** (applies to every modeling test below)

- Walk-forward only. F1 trains 2023-24 and tests 2024-25. F2 trains 2023-24 to 2024-25 and tests 2025-26. F3 is zero-refit on Dec 2026 real Kalshi asks, at least 15 ET dates.
- Features are as-of before start. Use ET slate dates, exclude Nov 28-29, ban `translated_main_fair`, apply exact ceil fees.
- Uncertainty is bootstrap B=2000 clustered by game and by ET date. BH q ≤ 0.05 over every cell tried.
- **Screen:** dLogLoss and dBrier against the closing-line baseline (B1) have CI upper bound < 0 in both F1 and F2.
- **Confirm:** a frozen spec beats Kalshi mid forward, and post-fee ROI at the real ask has CI lower bound > 0.

## 1. Ranked roadmap

| Rank | Idea | Group | Status | Sport | Leverage | Effort |
|---|---|---|---|---|---|---|
| 1 | Repair the FBQ-702 sign bug, then retest late-season motivation | Quick | FIX | NFL | High | S |
| 2 | Label-sanity gate in the evaluator | Quick | NEW | All | High | S |
| 3 | Small-combo RFQ quote tape (owner approval) | Deeper | CAPTURE | All | High | M |
| 4 | Fix promotion gate, pre-run power, idea ledgers | Quick | FIX | All | High | S |
| 5 | Combo auditor: implied, contradictory, sign-flipped legs | Quick | NEW | All | Medium | S |
| 6 | Price-controlled encompassing gate | Deeper | QUEUED FBQ-724 | All | Medium | S |
| 7 | Pair dependence and combo pricing | Deeper | QUEUED FBQ-706/707/708 | All | Medium | M |
| 8 | Role-conditional pair correlations | Deeper | NEW | NBA, NFL | Low-Med | M |
| 9 | Minute-scale repricing after goalie or injury news | Deeper | CAPTURE | NHL, NBA | Low-Med | L |
| 10 | Bowl opt-out attrition ledger | Quick | CAPTURE | CFB | Low-Med | S |
| 11 | Draft-pick ownership and post-deadline tanking | Deeper | NEW | NBA | Low-Med | M |
| 12 | Standardized-residual post-mortem | Quick | NEW | All | Low-Med | S |
| 13 | Adverse selection by time-to-start | Deeper | QUEUED FBQ-714 | All | Low-Med | M |
| 14 | Live cash-out: feed age and stoppages | Deeper | NEW (extends CLA-005) | NBA, NFL, NHL | Low-Med | M |
| 15 | Early-exit left tail and void risk | Deeper | QUEUED FBQ-713/717, CLA-003 | NBA, NHL | Low | M |
| 16 | Week 18 contract-incentive ledger | Quick | CAPTURE | NFL | Low | S |
| 17 | Reliability-weighted shrinkage ratings | Deeper | QUEUED FBQ-727 | All | Low | M |
| 18 | CFB key-number mass diagnostic | Deeper | NEW (data-blocked) | CFB | Low | M |
| 19 | Ball-screen coverage matchups | Deeper | QUEUED FBQ-716 (data-blocked) | NBA | Low | L |

## 2. Audit findings that change the roadmap

### 2.1 FBQ-702 NFL cover label is wrong [V]

- **Code:** `research/freebuff_runs/fbq702_podcast_standings_incentives_motivation_extraction.py:537` sets `home_cover = home_margin + spread_line > 0`.
- **Convention:** in `data/raw/nfl_games.csv`, positive `spread_line` means the home team is favored. All 156 games from 2023-25 with `spread_line >= 7` have a negative home moneyline. `fbq242_favored_team_alt_spread_cushions.py:6` documents the same convention.
- **Correct label:** `home_margin - spread_line > 0`.
- **Size of the error** (2023-25, pushes dropped) [C]:

| Subset | Wrong label "cover" rate | Correct rate |
|---|---:|---:|
| Home favored by 7+ | 0.949 | 0.516 |
| Home underdog by 7+ | 0.094 | 0.629 |
| All games | 0.579 | 0.508 |

- **What is invalid:** every NFL team-spread row in `fbq702_...md` §3a (from line 24), and the spread calibration residuals at line 38 (away n2p +0.267, Week 18 +0.202).
- **The positive score is the bug.** The evaluator's primary file is T2_motivation totals plus spreads, n=410 (script lines 591-599; report line 174; `MASTER_FINDINGS.md:5230`). Totals were worse than market (dBrier +0.0083) and the mislabeled spreads better (-0.0229). Their average matches the reported -0.0073 Brier gain. T2 includes prior win percentage, which predicts the mislabeled outcome.
- **Not affected:** NFL totals and props. The NCAAB scripts I grepped add margin to a column named `home_spread`, which appears to be the sportsbook convention (negative = favored). I did not verify that on data. My pattern search found no other NFL script with this expression; it was not exhaustive.

### 2.2 The pass gate is often impossible as interpreted [R]

FBQ-697, 699, 701, 702 and 686 each report that the "beat Kalshi mid on F1/F2" requirement cannot be certified, because no historical Kalshi mid exists locally (`MASTER_FINDINGS.md:5147, 5220, 5228, 5241`). The `FBQ-585` prompt (line 23) can be read that way. The `FBQ-718` prompt (line 29) words it correctly: B1 on F1/F2, Kalshi mid on F3.

### 2.3 "TESTED-NO-EDGE" in the podcast ledgers overstates coverage [V]

- 33 of the 54 rows in the FBQ-702 ledger have a template claim ("coaching/rotation/motivation claim relevant to ..."). 5 of its 9 TESTED rows are templates.
- Other ledgers mark untestable statements as tested, for example "books limit winners" (FBQ697-018) and "always run a hard stop-loss" (Q28).
- Treat a ledger status as a family-level mapping. Dedupe against the study's actual feature list.
- `MASTER_FINDINGS.md` also repeats blocks (for example FBQ-665 at lines 5213 and 10495). Count studies by ID.

### 2.4 Power is the binding constraint [R]

FBQ-038 estimates that detecting +2pp on a realistic NBA ticket slice needs about 279 slates at 80% power (`MASTER_FINDINGS.md`, FBQ-038 section near line 415). Most forward ideas below cannot reach a verdict this season.

## 3. Quick wins

### Rank 1. Repair FBQ-702, then retest late-season motivation

- **Source:** *Bet The Process with Tanner Buzick*; *PFF Forecast, Week 18 Guess the Lines and Best Bets*; `2026-12-25_deep_multi_genre_crawl.md` idea 2.
- **Mechanism [H]:** teams with nothing to play for have been overpriced against teams that need the game.
- **Data:** `data/raw/nfl_games.csv`, which covers 1999-2026 [V]. Spread odds start in 2006. Week 15+ REG games with a line: 1,385, of which 1,051 have odds [C]. FBQ-702 used only 2023-25.
- **Test:**
  1. Fix line 537, rerun, and mark the old NFL spread numbers RETRACTED in MASTER_FINDINGS.
  2. Preregister the direction (back the motivated side) before looking.
  3. Walk forward by season: train on seasons before s, test s, for s = 2011..2025.
  4. Recompute standings flags from prior weeks only. The current proxies ignore tie-breakers (`fbq702_...md:15`), so report that.
- **Metric and pass:** pooled OOS dLogLoss against de-vigged closing spread odds has CI upper < 0 (clustered by season and by game), AND the motivated side's cover rate has CI lower > 0.524. Report 2021+ separately (17-game era).
- **Fail:** otherwise NO EDGE. At about 250 qualifying games (my assumption, not counted), 80% power only detects about 9pp [C].
- **Forward:** if it passes, freeze before Week 17 (Dec 31) and paper-log Week 17/18 against Kalshi asks. Two weeks cannot confirm it.
- **Also:** tell FBQ-718 not to reuse the NFL team block.

### Rank 2. Label-sanity gate in the evaluator

- **Source:** this audit (§2.1). Related: *This Betting Analysis Looks Smart. I Tested It on Coin Flips* (Circles Off).
- **Mechanism:** a blind recompute from a prediction file cannot detect a wrong outcome column.
- **Sports:** all. **Data:** each study's prediction CSV plus raw scores.
- **Checks:**
  1. Per market and side, fail if `|mean(y) - mean(p_market)| > 3 * sqrt(mean(p(1-p)) / n_games)`. The all-game FBQ-702 label gives z ≈ 4.6 on 846 games [C].
  2. Re-derive y in a second, independent function from raw score, line and side. Require 100% agreement.
  3. Domain invariant for spreads: moneyline favorites cover between 0.42 and 0.58 in any sample over 150 games.
  4. Canary: flip the label sign in a fixture and confirm the gate fails.
- **Pass:** catches the FBQ-702 label and passes it after the fix. Then re-screen every study with a positive or EDGE verdict.
- Check 1 can miss a bug in a small fold, so keep check 2 mandatory.

### Rank 4. Fix the promotion gate, pre-run power, and the ledgers

- **Source:** §2.2-2.4. Also *We Ran Our Bets Through a Skill Ranker* (Circles Off).
- **Mechanism:** an unreachable gate or an underpowered test returns NO EDGE regardless of the truth.
- **Sports:** all. **Data:** existing briefs, ledgers, MASTER_FINDINGS.
- **Work:**
  1. Put protocol P's screen/confirm wording into every brief template.
  2. Require a minimum-detectable-effect line before a job runs. Label it INCONCLUSIVE-BY-DESIGN if the MDE exceeds a plausible effect.
  3. Add a ledger status `FAMILY-MAPPED` distinct from `TESTED`, and reject template claims.
- **Pass:** no new brief requires historical Kalshi mid; each has an MDE line; a re-tag of the FBQ-702 ledger leaves no template row marked TESTED.

### Rank 5. Combo auditor

- **Source:** *A Simple SGP Edge Every Bettor Should Be Looking For*; *SGP Exploit Explained* (Plus EV Analytics); *Golden Age of Same Game Parlays* (Rishi).
- **Mechanism:** a leg implied by other legs should add no price. A positively correlated pair priced below the independent product is suspect.
- **Sports:** all. **Data:** leg schema, leg mids, `data/real_kalshi_combos.jsonl` (read only). No API.
- **Prior work:** containment fair value is heavily studied (FBQ-625 to 661, SLQ-074). CLA-002 specifies the `NEST` class (line 206). Root `joint_dependence.py:1` only counts factor exposure and says it is not a correlation.
- **Build:** the CLA-002 rules first: same stat at different rungs, spread implies ML, team totals imply margin, contradictory pairs, and a sign check against typed rho.
- **Test:** 100% detection on constructed cases and zero false positives on 100 hand-labelled leg pairs. Replay past tickets and report redundant legs and the price paid for them.
- **Pass:** meets both, then runs on every generated ticket as a warning. It is not an edge claim.

### Rank 10. Bowl opt-out ledger

- **Source:** *Bet The Process Year in Review*; *Coach JB responds to teams opting out of bowl games*.
- **Mechanism [H]:** missing starters hurt non-linearly, plus a motivation effect.
- **Sport:** CFB. **Data:** not local as a structured history (`fbq702_...md:19`). `research/ncaaf_specialist/bowl_tracker.md` holds partial notes.
- **Build:** append-only rows of team, player, usage share, announcement time, source URL, and Kalshi bid/ask at T-60.
- **Test (later):** residual against Kalshi mid on usage-weighted missing starters, linear plus squared term.
- **Pass:** protocol P confirm over at least two bowl seasons. A single slate cannot pass, so this season is capture only. Do not move stakes on it.

### Rank 12. Standardized-residual post-mortem

- **Source:** Jovanović, *Statistical Modelling for Sports Scientists* (attached PDF), typical error and responder residuals.
- **Mechanism:** separate "the model was wrong" from "variance".
- **Sports:** all. **Data:** graded legs with pre-start p and projections.
- **Design:** `(y - p) / sqrt(p(1-p))` per leg and `(actual - projected) / prior-window RMSE` per stat, by family and date. Only prior data sets the RMSE.
- **Pass:** flag a family when the date-clustered CI of its mean excludes 0 on at least 15 dates. A flag opens a calibration review, not a model change.
- **Note:** FBQ-666 tested the noise floor as a selection filter and failed. This is diagnostic use only. I found no such step under `research/results_grading/`.

### Rank 16. Week 18 contract-incentive ledger

- **Source:** *Breaking down contract incentives in NFL Week 18* (NFL on NBC).
- **Mechanism [H]:** players near a threshold get fed the ball.
- **Sport:** NFL. **Data:** hand-built list of player, threshold, distance, source, and time, before Jan 10. Not local.
- **Test:** over hit rate minus Kalshi mid for qualifying players, against matched non-incentive players in the same games.
- **Pass:** CI lower > 0 after fees across at least three Week 18s. Expect tens of cases a season, so capture only.

## 4. Deeper and gated builds

### Rank 3. Small-combo RFQ quote tape (needs Blaine's approval)

- **Source:** *I Owe SGPs an Apology* (Unabated: engines vary; re-requests differ); *Golden Age of SGPs*; *Inside Prediction Markets, RFQ Returns*.
- **Mechanism [H]:** some maker correlation engines misprice specific pair types.
- **Why it ranks high:**
  - FBQ-683 found 6 true 2/3-leg leg-sets, none same-game (`MASTER_FINDINGS.md:5065`).
  - FBQ-661 had no real 2-leg containment quote (line 4815).
  - FBQ-013's same-player uplift survives only if fill/fair stays above about 0.72-0.83 (lines 197-202).
  - FBQ-699 found correlation-adjusted pair probability beats the independent product on F3 (line 5241).
- **Gate:** an RFQ probe is a Kalshi write (POST then DELETE) and is an owner decision (`CLA-005:281`). Freebuff must not send any without it. CLA-005:72 notes that 18 of 21 RFQs got no quote, so expect low response.
- **Data:** strata = nested, same-player aligned, same-game cross-player, cross-game control. Store leg bid/ask at the same instant, time to start, response count, and one delayed re-request.
- **Test:** cost after fees divided by the CLA-002 joint fair, frozen before collection. Cluster by game and date.
- **Metric and pass:** a stratum where `joint_fair - cost` has CI lower > 0 on at least 15 ET dates and about 200 answered quotes (target of my choosing), BH across strata. Then a separate paper settlement test before any stake.
- **Kill:** median cost/fair ≥ 1 in every stratum after 15 dates.

### Rank 6. Price-controlled encompassing gate (FBQ-724, queued)

- **Source:** Scribd extraction S04-05 and B05-02 (conditional-on-price edge audit).
- **Mechanism:** reject model "edge" that only restates the price.
- **Sports:** all. **Data:** existing F1/F2/F3 predictions.
- **Test:** logit of y on logit(price) and logit(model), fitted on past folds. Require the model coefficient CI > 0 by date cluster.
- **Pass:** becomes mandatory if, out of sample, it rejects known false promotions without rejecting the planted-signal canary. Let the queued job run.

### Rank 7. Pair dependence and combo pricing (FBQ-706/707/708, queued)

- **Source:** *Copulas: Examples and Alternatives*; *Hierarchical Bayesian Modeling of Cross-League Performance* (LKJ prior).
- **Mechanism:** shrink sparse pair correlations; test tail shape by pair type.
- **Sports:** all. **Data:** existing pair panels.
- **Test and pass:** joint log-loss against typed rho, CI excluding 0 (CLA-002 gate G3).
- **Prior is low:** ten or more dependence studies, one small NHL gain (CLA-002 line 5). Use CLA-002 as the spec, and do not queue another copula job.

### Rank 8. Role-conditional pair correlations

- **Source:** *Stop Parlaying The Obvious Stats* (blocks are not fouls, so more blocks means more minutes); Rishi (aDOT changes receptions-yards correlation); *I Owe SGPs an Apology* (QB rush yards against winning).
- **Mechanism [H]:** a league-wide rho misses player-type differences that a generic engine also misses.
- **Sports:** NBA, NFL. **Data:** box scores (blocks, fouls, minutes), nflverse play-by-play for aDOT.
- **Prior work:** aDOT was tested in marginals, not as a pair-correlation condition. I found no blocks/fouls pair study in MASTER_FINDINGS (keyword search).
- **Test:** preregister at most 4 cells. Estimate on prior seasons, score pair outcomes on the next.
- **Pass:** joint log-loss beats CLA-002 typed rho with CI upper < 0 and BH; at least 200 games per cell. Otherwise leave the cell at its default. It matters only if ranks 3 or 5 are live.

### Rank 9. Minute-scale repricing after news

- **Source:** *How This Pro Sports Bettor Beats The NHL* (goalie confirmation moves the line within minutes); quant ledger Q03.
- **Mechanism [H]:** Kalshi lags a confirmation for a few minutes.
- **Sports:** NHL first, then NBA.
- **Data:** news timestamps and about 1-minute quotes. Current cadence is about 30 minutes (`MASTER_FINDINGS.md:5258`), so this cannot be tested today.
- **Prior work:** reuse the CLA-006 Module S design (the only untested cell is minute-scale). The stale-DNP-prop version is dead (H10, `NEGATIVE_RESULTS.md:3585`). R21 used projected goalies, not confirmations (line 3561).
- **Test:** event study of game ML and total mids in the 10 minutes after confirmation.
- **Pass:** drift minus fee and half-spread has date-clustered CI > 0, with at least 100 events on 15 dates.
- **Constraint:** a new recorder needs owner approval. Never modify the running one.

### Rank 11. Draft-pick ownership and tanking

- **Source:** *Analytics expert reveals NBA standouts* (Dunc'd On): teams that traded their pick play about 1.5 wins better after the deadline.
- **Mechanism [H]:** tanking incentive exists only if the team keeps the pick.
- **Sport:** NBA. **Data:** as-of ledger of own-pick status and protections (public records, not local), `data/nba_factors/team_games.pkl`, closing spreads.
- **Prior work:** FBQ-702 and 168 used rank-based tank proxies, not ownership.
- **Test:** post-deadline lottery-range teams, cover residual and dLogLoss for own-pick against no-pick, clustered by team-season. Walk forward across 2023-24 to 2025-26.
- **Pass:** protocol P screen. Few team-seasons, so INCONCLUSIVE is the likely result. Build the ledger before the February deadline.

### Rank 13. Adverse selection by time-to-start (FBQ-714, queued)

- **Source:** *Why Your "Profitable" Strategy Still Bleeds PnL*; *Algorithmic Trading: Finance vs Sports*.
- **Mechanism:** maker fills arrive when the price is about to move against you.
- **Sports:** all. **Data:** quote-time log and `shadow_sim`.
- **Test and pass:** fill-conditional maker ROI after fees by time bucket, CI lower > 0 on 15+ dates.
- **Prior:** FBQ-699 found fills adversely selected (ALL 60m, 1c bid: -0.0475) and no passing maker arm. Expect a veto rule at best.

### Rank 14. Live cash-out: feed age and stoppages

- **Source:** *The 3 Simple Rules of Live Betting* (Unabated: TV runs 15-30 s behind; act at stoppages).
- **Mechanism [H]:** quotes move more against decisions taken mid-play.
- **Sports:** NBA, NFL, NHL. **Data:** shadow tape with state age, quote age, and a stoppage flag.
- **Prior work:** CLA-005 already sets staleness limits (line 678). This adds only the stoppage flag and a measurement.
- **Test:** change in bid 30 s after a shadow decision, stoppage against mid-play, clustered by game.
- **Pass:** adverse move smaller at stoppages with CI excluding 0 over at least 100 games. Shadow only. Never start or change a monitor.

### Rank 15. Early-exit left tail and void risk (FBQ-713/717, CLA-003)

- **Source:** *What REALLY Happens When You Ladder a Prop* (left spike from injuries and ejections).
- **Mechanism:** a point mass near zero moves low YES rungs and tail NO rungs differently.
- **Sports:** NBA, NHL. **Data:** box minutes and pre-start availability.
- **Test:** two-part model against the current count model, reliability at p ≥ 0.85.
- **Pass:** Brier gain with CI excluding 0 in both folds.
- **Prior:** the NFL dud-game mixture failed against a flat 2-point cut (MR-32). FBQ-703 found no DNP wedge. Add this as a diagnostic inside FBQ-717, not as a new job.

### Rank 17. Reliability-weighted shrinkage (FBQ-727, queued)

- **Source:** Scribd B01-27 and S07-09; PDF typical-error idea.
- **Mechanism:** shrink noisy minutes and usage harder.
- **Sports:** all. **Data:** existing player panels.
- **Test and pass:** protocol P. Expect calibration gains at most, since FBQ-666 and FBQ-167 did not beat the market with related inputs.

### Rank 18. CFB key-number mass

- **Source:** *I Checked My NFL Simulator Against 5,199 Real Games* (sim put 7% on margins of exactly 3, real games 14.5%, by the speaker's count).
- **Mechanism [H]:** a smooth margin model underweights 3, 7 and 10.
- **Sport:** CFB. **Data:** multi-season CFB finals and lines. I did not find them locally, and did not search exhaustively.
- **Test:** empirical kernel against the current pricer, log score on alt rungs, walk forward.
- **Pass:** protocol P screen. NFL version is closed (FBQ-490 NO EDGE; IDEA-101 has a frozen forward prereg). Do not build a drive simulator for this.

### Rank 19. Ball-screen coverage matchups (FBQ-716, queued)

- **Source:** *How Defense Works In The Modern NBA* (Half Court Hoops); Dunc'd On.
- **Mechanism:** drop, switch and blitz change who scores.
- **Sport:** NBA. **Data:** needs coverage labels. FBQ-698 found none locally.
- **Test and pass:** protocol P with real coverage labels.
- **Recommendation:** hold it. Box-score proxies would not test the claim.

## 5. Do not re-propose

Verdicts are [R].

| Idea from the corpora | Where it was tested |
|---|---|
| Market-decorrelation objective, ensemble-disagreement haircut, noise floor, margin ranking | FBQ-666 (haircut also SLQ-063/064) |
| NFL man/zone splits; NHL backup goalie and B2B | FBQ-698, FBQ-178, R21 |
| Return-to-play ramp, older-star B2B | FBQ-701 |
| Motivation and rest, excluding the NFL spread rows in §2.1 | FBQ-697, 702, 168 |
| CLV, steam, stale quote, book consensus | FBQ-697, 234, 344, 533; R15, R16 |
| Heavy-juice shading, favorite-longshot | FBQ-697; Market Scout H11 |
| Minutes and recent-form weighting | FBQ-167; R15; nightly 2026-12-16 |
| Shooting volume and conversion split | FBQ-651, 673, 194; R14; XRES-009 |
| Blowout minutes haircut | FBQ-169; R19-08 |
| Teammate usage cascades | FBQ-014, 172, 198; PPA-002 |
| NFL key numbers | FBQ-490 |
| Shin de-vig | XRES-006 |
| Kalshi liquidity incentive program | Strategy Lab Exp 18 (KILL) |
| Early listing as an edge | MR-79 |
| Buying NO on stale props after "Out" news | Market Scout H10 |
| ACWR workload feature | Rejected by the Scribd sweep report |

Also already queued, outside the ranking: FBQ-721 (model averaging), 723 (calibration), 725 (ZINB), 726 (compound-Poisson margins), 728 (yardage quantiles), 718 (calendar and tanking regimes).

## 6. Suggested order for Freebuff

1. Ranks 1 and 2 together, then re-screen positive verdicts with the new gate.
2. Rank 4 before queuing anything else.
3. Ask Blaine two questions: may Freebuff send quote-only RFQs (rank 3), and may a separate 1-minute recorder be built (rank 9)?
4. Start the capture ledgers (ranks 10 and 16).
5. Rank 5, then let the queued jobs (ranks 6, 7, 13) finish before opening new ones.

## 7. What I did not verify

- I did not re-run any prior study. Verdicts in MASTER_FINDINGS and NEGATIVE_RESULTS are taken as reported, and I read them by heading and selected section, not in full.
- I did not mine the gzipped podcast corpus. Two Python commands for it were rejected by the session's shell check. Podcast coverage rests on the two podcast reports, the theme summary and the Freebuff ledgers.
- FBQ-700 (poker and decision science) and SCRIBD-B08 had no report. I scanned batch 08 headings only.
- Podcast and Scribd claims, including all quoted numbers, are unverified speaker or author claims.
- The corrected FBQ-702 model was not re-run. I verified the label, not what the fixed result will be.
- I opened no database and wrote only this file. Two file searches were rooted at the repo top with a Python-file filter, so they could have traversed `data/` for matching source files.
