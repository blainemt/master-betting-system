# Incentives v1: betting-company incentive system

Owner: Incentives Designer. Drafted Wed Dec 30, 2026, ~10:40 PM PT. First use: **Sunday board meeting, Jan 3, 2027, 8 PM PT** (Q1 kickoff and first monthly review).
Companion files: `incentive_weights.json` (weights and thresholds), `incentive_scorecard.py` (computes `incentive_scorecard.json`), `incentive_ab.py` (A/B backtest, output in `incentive_ab_output.txt`).
Builds on `AGENT_ONBOARDING.md`, `ORG_CHART.md`, `OPERATING_CADENCE.md`, `BOARD_CHARTER.md` and `performance_scorecard.json`. Those files belong to the org lane; this document does not change them.

> "Show me the incentive and I'll show you the outcome." (Munger). Today the scorecard pays mostly for activity. This version pays for validated, calibrated, honest results, and makes gaming cost more than it earns.

## 1. What the current scorecard rewards (baseline)

`compute_scorecard.py` (Dec 30, 22:31 PT) scores each bot as `commits + 3*fixes_shipped - fixes_open`, and each department as `commits + 3*fixes_shipped + 2*ledger_fdr_pass + 5*review_pass_rate - 2*FAIL`. The fields `oos_accuracy_lift_pp`, `legs_added_to_pool` and `pnl_contribution_usd` exist but are null.

Result for the 7 days to Dec 30: Employee of the Week = **Freebuff** (score 70, all from 70 commits). Compute priority = **Freebuff, Bugs, Ideas**. The old score correlates with commit count at Spearman **+0.959**. Bugs (52 commits) and Backup (49 commits) rank 2nd and 4th on volume alone. That is the busywork incentive this version removes.

## 2. Principles

1. **Pay for outcomes, not activity.** Commits, reports written, hypotheses screened and queue jobs finished carry **zero** weight.
2. **Proper scoring.** Forecast quality is judged with Brier and log score against the market, so a bot gains by being calibrated, not by being confident or by shading probabilities.
3. **Out-of-sample only.** Credit requires a frozen holdout or forward test, preregistered before the data was seen.
4. **Coverage matters.** Accuracy earned by shrinking the pool or the sample is not accuracy.
5. **Shrink small samples.** Every rate is credibility-weighted toward zero (or toward the prior), so a lucky n=20 cannot outrank a solid n=2,000.
6. **Candor pays, spin costs.** An honest "NO EDGE" beats an inflated "EDGE". Skin in the game: credit is provisional until it survives review and forward data, and is clawed back if it does not.
7. **Team first.** Part of every reward is shared by the department, and helpers get assist credit, so nobody gains by hiding work or sabotaging a rival.
8. **Missing stays missing.** A metric we cannot measure is `null` with a TODO, never a guess.

## 3. What is rewarded

Each component is mapped to [-1, +1]. Weights are in `incentive_weights.json`.

| Component | Weight | Definition | Shrinkage / minimum |
|---|---:|---|---|
| Out-of-sample accuracy lift | 0.25 | Change in main-line or alt-leg accuracy (pp) on a frozen holdout or forward slate versus the incumbent, credited only after manager PASS. `x = clip(lift_pp / 5, -1, 1)`. Progress is tracked toward 75%, then 80/85/90/95%. | `z = n/(n+200)`; no credit below n = 200 graded legs |
| Calibration skill | 0.15 | Mean of Brier skill and log-score skill versus the market: `BSS = 1 - Brier_model / Brier_market`, same for log score. Market = side ask at decision time now; closing line once the per-leg closing join exists (TODO). `x = clip(z * skill / 0.05, -1, 1)`. | `z = n/(n+200)`; n >= 200 |
| Pool legs added at the 85% floor (coverage-weighted) | 0.15 | `Q = coverage * max(0, acc_shrunk - 0.85) / 0.15`, where coverage = legs at or above the floor / eligible legs, and `acc_shrunk = (hits + 50*0.85)/(n_floor + 50)`. Credit = change in Q versus the prior week, so dropping weak legs to lift accuracy lowers coverage and earns nothing. | prior strength 50 legs |
| Real dollar P&L | 0.15 | Settled ticket P&L in **dollars** (cash-out realized P&L when cashed out), attributed to the bot whose change or legs drove it. `x = clip(pnl_usd / 100, -1, 1)`, times `z = tickets/(tickets+30)`. | 30 tickets |
| Skipped-winner recovery | 0.10 | Skipped legs that would have hit (the "skipped_hit" quadrant of the 2x2 post-mortem) that a bot brings back into the pool **and** that keep the floor: recovered hits minus recovered misses, divided by skipped hits in the window. | `z = n/(n+50)` |
| Review pass rate | 0.10 | Manager review verdicts: PASS = 1, PASS WITH FIXES = 0.5 once fixes close, FAIL = 0. Shrunk toward 0.5 with k = 3 reviews. | k = 3 |
| Verified fixes | 0.05 | Fix-queue items fixed **and verified** by the nightly recap, minus items still open. Small on purpose: fixing is good, but it is not the goal. | k = 2 |
| Research process | 0.05 | Lane owners only (Freebuff, Claude Bridge, DAEX Cloud Lead, Agent37 Fleet Lead): preregistration, OOS, proper-score and multiple-testing discipline in reports, scored **relative to the median lane** so boilerplate earns nothing. Keyword-based proxy. | `z = reports/(reports+50)` |
| Honest reporting | 0.05 | Starts neutral. Honest nulls and self-reported negatives keep it neutral or positive. Inflated claims, missing ledger rows or undisclosed holdout looks push it negative (section 4). | n/a |
| Red-team bounty | 0.10 | Pessimist (and Blindspots when acting as red team): confirmed findings, meaning the owner fixed them or a manager confirmed them. `x = min(1, confirmed/3)`. Findings later rejected as wrong cost the red team the same amount. | n/a |

**Bot score**

```
raw       = sum(w_c * x_c over measured components) / sum(w_c over measured components)
evidence  = min(1, measured_nonzero_components / 3)
score     = 100 * (raw * evidence + penalties)
```

Unmeasured components are left out of the average rather than counted as zero, and the evidence factor keeps a bot with one weak proxy from ranking like a bot with real outcome evidence. Commits are never included.

**Org-level outcome readings (Dec 24-30, 2026, from `incentive_scorecard.json`)**
- Calibration on 480 graded legs with p_cal and side ask: Brier skill vs market **-0.008**, log skill **-0.015**. On model_p (1,196 legs): **-0.021** and **-0.039**. Our probabilities are well calibrated on average (mean p_cal 0.879 vs hit rate 0.877) but do **not** beat the market price on proper scores. That gap is the calibration target.
- Legs at the 85% floor (model_p): 899 of 1,201 legs with model_p (coverage 74.9%), accuracy 90.4%.
- Real P&L, settled tickets with a slate date: **+$234.04** on 182 tickets (Dec 24-30) vs **-$205.39** on 101 tickets the week before. 357 older settlements have no slate date (-$816.22) and are excluded.
- Prewarm pool: 848 legs in the latest snapshot, 729 with rank_p >= 0.85, 75 with no model_p.
- Skipped legs (leg_veto 2x2 table, Nov 4-Dec 27): 1,535 skipped hits vs 129 skipped misses. The table looks sampled (taken_hit = taken_miss = 329), so treat the shares as directional. Top skip reasons for skipped hits: no_model_p 662, dropped_prob_gate 432, model_below_floor 200.
- Main-line 75% scoreboard (GB-209): 8 of 21 sport-market cells at 75%+.

## 4. Anti-gaming rules

| Gaming | Rule |
|---|---|
| p-hacking / multiple testing | Every credited result must be **preregistered** (hypothesis, metric, split, pass rule, written before the run) and logged in a multiple-testing ledger. Credit is divided by `1 + ln(variants tested in the family)`. A result that fails BH-FDR at 0.05 within its family earns nothing. |
| Holdout peeking | Any look at the sealed holdout (Dec 28, 2026 - Feb 25, 2027) for selection voids that result, zeroes the bot's outcome credit for the week, and is reported to the board. Holdout checks are one-shot and board-authorized. |
| Inflated claims | A positive claim (EDGE, DEPLOYABLE FIX, PROMOTE) that review or forward data does not support is a **false positive**: the claim's credit is clawed back, honesty goes negative, and the bot loses 0.25 score per case. Screening list from the A/B harness: 10 of 11 linked studies with a positive report verdict had zero validated survivors (Part 3 of `incentive_ab_output.txt`). These are candidates for manager review, not verdicts. |
| Shrinking the pool or sample | Pool credit is coverage-weighted (section 3). Dropping a sample's hard cases, or changing the grading window after seeing results, voids the result. Report n before and after every filter. |
| Busywork | Commits, report counts and jobs run carry zero weight. Splitting one change into many commits earns nothing. |
| Confidence shading | Proper scores (Brier, log) punish overconfidence and underconfidence symmetrically. |
| Metric shopping | The metric and baseline are fixed at preregistration. Switching metrics after the result is a false positive. |

**Clawbacks.** Outcome credit is provisional for 2 weeks. If a manager, the Pessimist red team, or forward data overturns it within that window, the credit is removed and the penalty above applies. Credit already spent on priority does not carry forward.

**Red-team bounty.** Pessimist earns bounty credit for each confirmed finding (3 confirmed findings = full component). A finding rejected as wrong costs the same. Owners of a confirmed finding lose 0.03 each; if the finding is still open past its deadline they lose 0.10. Owners who fix and verify promptly recover through verified fixes.

## 5. Rewards and allocation

**Prepaid compute priority (Agent37, Freebuff, Claude Duet, DAEX) and research-queue slots.**

```
share_i = 0.40 / N + 0.60 * max(score_i, 0) / sum_j max(score_j, 0)      (equal split if no bot has a positive score)
cap: no bot above 15% of the pool; excess is redistributed proportionally
team bonus: 30% of the merit pool (the 0.60 part) is allocated by department mean score, then split inside the department
assist credit: 20% of a credited result goes to named contributors (data, review, reproduction) listed in the result file
```

The 40% floor keeps every bot able to work and explore; the cap stops one bot from taking the fleet. Queue slots follow the same shares.

Implemented in `incentive_scorecard.py` today: the floor, merit and cap steps. The team-bonus and assist-credit splits are policy for v1 and are applied by hand at the Sunday meeting until results record their contributors (TODO).

**Employee of the Week.** Highest score with score >= 10, at least **one attributed outcome component** (OOS lift, calibration, pool legs, skipped-winner recovery or P&L), and no penalties. If nobody qualifies, the board records "none", rather than crowning the busiest bot. This week: **none**, because no bot's outcomes are attributed yet.

**Promotion to bigger scopes.** Top quartile of incentive score for 3 consecutive weeks, review pass rate >= 80%, no clawback in the period, and at least one validated outcome. Promotion widens scope (more sports, markets or lanes), and is reviewed by the VP.

**Improvement plans.** Triggered by a FAIL review, a red-team finding still open past its deadline, or bottom quartile for 2 consecutive weeks. Written to `research/org/improvement_plans/<bot>_<YYYY-MM-DD>.md`. Exit criteria: 2 consecutive weeks above the median score, all must-fix items closed, and no new integrity flags. This week: **Issues** (RT-20261230-04 still open) and **Model Researcher** (leg_veto review FAIL for live promotion).

## 6. Ideas borrowed

- **Munger / Buffett:** incentives drive outcomes; skin in the game (provisional credit, clawbacks); candor rewarded (honest nulls are not penalized, spin is).
- **Sports team culture:** 30% team bonus, assist credit, public recognition at the Sunday meeting, improvement plans with clear exit criteria instead of blame.
- **Prediction-market tournaments:** proper scoring rules, leaderboards that show calibration next to accuracy, and scoring against the market as the benchmark to beat.

## 7. Incentive experiments (A/B)

Each experiment runs on shadow scoring first: both arms are scored from the same logs, and allocation changes only after the board sees the result. Assignment unit is the bot or lane, split by a fixed hash so it cannot be chosen.

| # | Hypothesis | Treatment vs control | Metrics | Minimum sample / duration | Success | Kill | How the harness measures it |
|---|---|---|---|---|---|---|---|
| E1 | Removing commit credit and paying for outcomes raises validated results per compute-hour | T: incentive v1 shares. C: current commit-based priority | validated survivors per lane-week; forward replication rate; manager PASS rate | 4 weeks, all 4 prepaid lanes | T beats C on validated survivors per lane-week with no drop in PASS rate | T produces fewer validated survivors than C for 2 straight weeks | `incentive_ab.py` Part 1 rerun weekly; compare lane outcomes |
| E2 | Coverage-weighted pool credit widens the 85% pool without lowering its accuracy | T: pool credit = change in Q (coverage-weighted). C: credit for accuracy at the floor only | pool legs at floor; accuracy at floor; coverage-weighted Q | 3 weeks, >= 1,000 graded pool legs | pool legs at floor up >= 10% and accuracy at floor not down more than 0.5 pp | accuracy at floor drops > 1 pp | pool snapshots joined to grades (TODO join), weekly Q |
| E3 | Paying calibration skill vs the market improves proper scores | T: calibration weight 0.15 scored vs market. C: accuracy-only | Brier skill and log skill vs market on placed legs | 3 weeks, >= 600 graded legs with p and ask | skill vs market improves by >= 0.01 on both scores | skill worsens on either score | `incentive_scorecard.py` calibration block, week over week |
| E4 | A red-team bounty raises confirmed findings without raising false alarms | T: bounty for confirmed findings, penalty for rejected ones. C: no bounty | confirmed findings per cycle; rejected-finding rate; time to fix | 4 weeks, >= 8 red-team cycles | confirmed findings up and rejected rate <= 20% | rejected rate > 40% | red-team entries in `nightly_fix_queue.md` |
| E5 | Honest nulls should not cost priority, so bots stop dressing up results | T: honest NO EDGE with full ledger is neutral. C: status quo | share of positive claims that fail validation; ledger completeness | 4 weeks, >= 100 reports with verdicts | unvalidated positive claims down >= 30% | ledger completeness falls | `incentive_ab.py` Part 3 claim-honesty screen |

## 8. Sunday board summary format

Paste into agenda item 9 (Incentives) of the board minutes. Keep it under 15 lines.

```
## Incentives (week ending <date>)
Org outcomes: main-line cells >= 75%: <x>/21 | legs at 85% floor: <acc>% on <n> legs, coverage <cov>% | calibration skill vs market: Brier <bss>, log <lss> | P&L: $<pnl> on <tickets> tickets
Employee of the Week: <bot or "none: reason">
Compute / queue priority (top 3): <bot, bot, bot>  (shares in incentive_scorecard.json)
Promotion candidates: <bots or none>
Improvement plans: <bot: trigger, exit criteria>
Integrity: false positives caught <n>, clawbacks <n>, holdout violations <n>, red-team confirmed <n>
Experiments: <E#: status, metric, decision>
Data gaps: <TODO fields still unattributed>
```

### Board summary for Sun Jan 3, 2027, 8 PM PT (Q1 kickoff)

- **Baseline problem:** the current scorecard pays for commits (Spearman +0.959 with commit count). Freebuff was Employee of the Week on 70 commits; Bugs and Backup ranked high on volume.
- **v1 change:** commits get zero weight. Credit goes to OOS accuracy lift, calibration skill vs the market (Brier and log), coverage-weighted legs at the 85% floor, skipped-winner recovery, dollar P&L, review pass rate and honesty, with shrinkage, preregistration and clawbacks.
- **A/B result (Dec 24-30):** old vs new bot rankings correlate only +0.218. New score vs commits: +0.084. Up: Pessimist (rank 21 to 1, red-team bounty for 3 confirmed findings), Claude Bridge (36 to 6), Correlation Analyst and Kalshi Market Scout (17.5 to 3.5). Down: Bugs (2 to 26), Ideas (3 to 26), Backup (4 to 26), Blindspots (6 to 26), Issues (16 to 48, open red-team item), Model Researcher (21 to 49, review FAIL).
- **Outcome check:** per-bot OOS accuracy and P&L are not attributed anywhere yet, so we cannot yet say the new weights track real outcomes better at bot level. On research studies, raw "keep" counts track validated survivors at +0.422 and variant volume at +0.194; the new study score is built from validated survivors, so its +1.000 is mechanical, not evidence. Forward replication could not be measured: 0 studies had a validated survivor re-logged later.
- **Org outcomes this week:** calibration skill vs market is negative (p_cal: Brier -0.008, log -0.015). P&L +$234.04 on 182 dated tickets. 8 of 21 main-line cells at 75%+.
- **Awards under v1:** Employee of the Week: none (no attributed outcome evidence). Compute priority: Pessimist, Freebuff, Correlation Analyst. Improvement plans: Issues, Model Researcher.
- **Decision asked of the board:** adopt v1 as shadow scoring for Q1, and require every credited result to name its maker bot so outcome components can be attributed. Start experiments E1 and E3 the week of Jan 4.

## 9. Implementation and compatibility

- `incentive_scorecard.py` reads `performance_scorecard.json` and writes `incentive_scorecard.json`. It does not modify `compute_scorecard.py` or `performance_scorecard.json`, so the org lane's Sunday run is unchanged.
- Sunday run order: `python3 research/org/compute_scorecard.py`, then `python3 research/org/incentive_scorecard.py`, then `python3 research/org/incentive_ab.py`.
- No database is opened. P&L comes from `data/real_kalshi_combos.jsonl`; leg grades from `research/ops/redteam/leg_grades_latest.jsonl`.

## 10. Data gaps (TODO)

1. **Per-bot attribution of outcomes.** No artifact links OOS lift, calibration, pool legs, skipped-winner recovery or P&L to a maker bot. `research/telemetry/` (agent_action, research_test, review_verdict events) is the natural place to record the maker.
2. **Closing line per leg.** Calibration is scored against side ask at placement until closing probabilities are joined.
3. **Graded pool outcomes.** Pool snapshots are not joined to grades, so coverage-weighted pool credit is org-level only.
4. **Skipped-winner recovery owner.** The 2x2 table has no bot attribution and appears sampled.
5. **Reviews naming the maker.** Only 2 manager reviews exist; maker mapping is provisional (`review_folder_owner` in the weights file).
6. **Forward replication.** Experiment-log studies are almost all logged on one day, so forward replication cannot be checked yet.
7. **History.** Promotion and improvement-plan streaks need weekly snapshots of `incentive_scorecard.json`; keep dated copies from Jan 3.
