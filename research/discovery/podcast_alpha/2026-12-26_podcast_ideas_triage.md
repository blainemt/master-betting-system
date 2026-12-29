# Podcast ideas triage — 2026-12-26

Source: [2026-12-25_pricing_math_podcasts.md](2026-12-25_pricing_math_podcasts.md). Compared with `research/freebuff_runs/MASTER_FINDINGS.md` (there is no `research/MASTER_FINDINGS.md`), `research/STRATEGY_CONCLUSIONS.md`, `research/scout/hypotheses.jsonl`, `research/ideas/ideas.jsonl`, and `research/freebuff_runs/queue/`.

None of the eight ideas is entirely new. Six have a narrower angle worth testing; two are duplicates. All proposed tests are shadow/research only.

| # | Idea | Verdict |
|---|---|---|
| 1 | Combo audit for logically implied legs and correlation sign flips | **PARTIAL OVERLAP (specific novel angle)** |
| 2 | CFB key-number mass for bowl and late-season alt spreads | **PARTIAL OVERLAP (specific novel angle)** |
| 3 | NBA props split into volume and regressed conversion | **PARTIAL OVERLAP (specific novel angle)** |
| 4 | Early-exit injury spike separate from Protected settlement | **PARTIAL OVERLAP (specific novel angle)** |
| 5 | Median versus mean for skewed prop alt rungs | **DUPLICATE / ALREADY TESTED** |
| 6 | Role-conditioned same-game correlation features | **PARTIAL OVERLAP (specific novel angle)** |
| 7 | Combo quote timing and maker competition | **DUPLICATE / ALREADY TESTED** |
| 8 | Live cash-out latency and stoppages | **PARTIAL OVERLAP (specific novel angle)** |

## 1. Combo audit for logically implied legs and correlation sign flips

**PARTIAL OVERLAP (specific novel angle)**

Implied legs and repeated-quote dispersion are already covered. The remaining test is a passive audit for same-game pairs with positive historical correlation whose archived combo quote is below the independent product of leg mids.

Prior work:

- `IDEA-2026-12-01-131` — `research/ideas/ideas.jsonl`: Quote-only comparison of combos with and without a logically implied leg, including spread implying moneyline.
- `FBQ-032` — `research/freebuff_runs/queue/queue.json`: Completed nested same-game ladder test: NO EDGE; price nested ladders at the hardest rung only.
- `SCH-P03` — `research/scout/hypotheses.jsonl`: Repeated RFQs on identical leg sets to measure quote dispersion.
- `scout-2026-11-28-16` — `research/scout/hypotheses.jsonl`: Off-peak, nested and strongly correlated RFQ legs and quote dispersion.

**Specific angle:** Detect correlation-direction inconsistencies in archived combo quotes.

**Freebuff test brief**

- **Data needed:** Archived Kalshi combo quotes and fills with simultaneous leg mids, fees, leg definitions and settlement rules; pre-2026-27 box scores for pair correlations. Use existing records only; send no RFQs.
- **Metric:** Flag pairs when training residual correlation >= +0.10 and archived combo price < product of contemporaneous leg mids. Compare joint Brier and log loss of flagged quotes, the independent product and a frozen empirical joint model; report net dollars per $1 paper ticket after fees.
- **Holdout:** 2026-27 only. Freeze parameters using earlier seasons only.
- **Kill rule:** Kill if fewer than 100 flagged independent games exist at the end of 2026-27 (insufficient evidence), if settled frequency minus fee-inclusive price has a game-clustered 95% CI that includes zero or is negative, or if joint Brier improvement is <= 0.

## 2. CFB key-number mass for bowl and late-season alt spreads

**PARTIAL OVERLAP (specific novel angle)**

CFB margin mass at 3, 7 and 10 and the same 80% football alt-spread hooks are already recorded. Only a bowl/late-season-specific deviation from pooled CFB remains.

Prior work:

- `scout-2026-11-30-95` — `research/scout/hypotheses.jsonl`: CFB exact margins at 3, 7 and 10 versus Kalshi alt-spread rungs; 2026 holdout.
- `scout-2026-11-30-91` — `research/scout/hypotheses.jsonl`: CFB spread clustering around 3 and 7, distinguishing regular season and bowls.
- `IDEA-2026-12-01-106` — `research/ideas/ideas.jsonl`: CFB team-total key numbers.
- `IDEA-2026-12-26-406` — `research/ideas/ideas.jsonl`: NFL/NCAAF ~80% alt-spread hooks around 3, 7 and 10.
- `line 320` — `research/STRATEGY_CONCLUSIONS.md`: NFL key-number frequencies for 3 and 7.

**Specific angle:** Test a partially pooled bowl/late-season adjustment against the existing pooled CFB key-number distribution.

**Freebuff test brief**

- **Data needed:** Existing CFB results under research/cfb with season, week, bowl indicator, final scores and pregame closing spreads; frozen current CFB alt-spread pricer; archived Kalshi KXNCAAFSPREAD mids where available.
- **Metric:** Fit pooled and partially pooled late-season (week 12+) / bowl distributions before the holdout. Compare P(|margin|=3), P=7 and P=10, and paired Brier and log loss on rungs adjacent to 3, 7 and 10 against pooled CFB and Kalshi mid.
- **Holdout:** 2026-27 only. Freeze parameters using earlier seasons only.
- **Kill rule:** Kill the separate adjustment if the lower end of the game-clustered 95% CI for Brier improvement over pooled CFB is <= 0, or mark inconclusive if fewer than 150 eligible holdout games exist.

## 3. NBA props split into volume and regressed conversion

**PARTIAL OVERLAP (specific novel angle)**

Volume-times-conversion and blowout-minute adjustments already exist separately. The source report itself calls the blowout adjustment a re-test. Combining separate 2PA, 3PA and FTA components into one points model is a limited extension.

Prior work:

- `scout-2026-12-03-172` — `research/scout/hypotheses.jsonl`: NBA 3PM model using prior 3PA and long-run 3P%, including shrinkage.
- `FBQ-058` — `research/freebuff_runs/queue/queue.json`: Minutes hazard mixture times NB2 per-minute rate for low YES and high NO props.
- `FBQ-169` — `research/freebuff_runs/queue/queue.json`: NBA blowout risk and minutes haircut for alt rungs; also recorded in MASTER_FINDINGS.md.
- `research/blowout/RESULTS.md` — `research/blowout/RESULTS.md`: Existing blowout adjustment is disabled because the prior evaluation was not evaluable, not because it proved no effect.

**Specific angle:** Ablate a full points decomposition using 0.75×L10 + 0.25×season minutes, separate 2PA/3PA/FTA rates and strongly shrunk conversion rates.

**Freebuff test brief**

- **Data needed:** Point-in-time NBA box scores and pregame minutes forecasts, pregame spreads, archived current prop-model probabilities and Kalshi points-rung mids; optional Cleaning the Glass snapshots captured before tip.
- **Metric:** Paired Brier and log loss across NBA points alt rungs, plus minutes MAE. Compare with the current model and Kalshi mid; separately ablate shooting shrinkage and the blowout adjustment.
- **Holdout:** 2026-27 only. Freeze parameters using earlier seasons only.
- **Kill rule:** Kill if Brier improvement versus the current model is < 0.001 or its game-clustered 95% CI includes zero after at least 1,000 player-games, or if log loss does not improve.

## 4. Early-exit injury spike separate from Protected settlement

**PARTIAL OVERLAP (specific novel angle)**

Dud-game and early-exit mixtures already exist, and Protected settlement has prior records. The remaining piece is an injury-labeled exit component scored under each contract's settlement rule.

Prior work:

- `scout-2026-12-04-196` — `research/scout/hypotheses.jsonl`: Validated NBA dud-game mixture for zero or low outcomes.
- `scout-2026-12-04-197` — `research/scout/hypotheses.jsonl`: Dud-game mixture across points, threes and rebounds.
- `FBQ-058` — `research/freebuff_runs/queue/queue.json`: Explicit early-exit state in a minutes mixture for low YES and high NO legs.
- `IDEA-2026-12-04-254` — `research/ideas/ideas.jsonl`: NFL port of the dud-game mixture.
- `SCH-P15` — `research/scout/hypotheses.jsonl`: Kalshi DNP and Protected settlement behavior.
- `IDEA-2026-12-25-400` — `research/ideas/ideas.jsonl`: Protected versus standard series pricing audit.

**Specific angle:** Separate medically identified early exits from foul-outs and blowout benching, and score actual payouts for Protected and standard legs.

**Freebuff test brief**

- **Data needed:** Play-by-play and injury reports identifying in-game exits; pregame injury status; box scores; archived standard and Protected Kalshi contract rules, prices and settlement payouts.
- **Metric:** Fit P(injury exit | pregame status) and the resulting stat distribution. Compare Brier and calibration for low YES and high NO rungs against scout #196 and FBQ-058; compare predicted and actual settlement payouts in dollars for Protected and standard series.
- **Holdout:** 2026-27 only. Freeze parameters using earlier seasons only.
- **Kill rule:** Kill if Brier improvement over the existing mixture is <= 0 or its 95% game-clustered CI includes zero. Mark inconclusive if fewer than 100 injury exits are observed.

## 5. Median versus mean for skewed prop alt rungs

**DUPLICATE / ALREADY TESTED**

Already a standing strategy conclusion and directly queued as EXT-001. Attach any role-specific question to EXT-001.

Prior work:

- `EXT-001` — `research/freebuff_runs/queue/queue.json`: Unabated median-to-mean market inversion for alt-rung prop pricing; status launched.
- `line 421, item 12` — `research/STRATEGY_CONCLUSIONS.md`: Mean differs from median for skewed props; price from the full distribution.
- `scout-2026-12-04-192` — `research/scout/hypotheses.jsonl`: NFL yardage negative-binomial dispersion keyed to main-line level.
- `FBQ-079` — `research/freebuff_runs/MASTER_FINDINGS.md`: NBA mean-versus-median skew analysis.

## 6. Role-conditioned same-game correlation features

**PARTIAL OVERLAP (specific novel angle)**

Reception/yardage dependence conditioned on aDOT and generic role-conditional correlations are covered. No matching test was found for NBA blocks–minutes–fouls, NFL starter/backup RB dependence conditioned on pregame injury uncertainty, or QB rushing versus team win.

Prior work:

- `FBQ-659` — `research/freebuff_runs/MASTER_FINDINGS.md`: Same-player reception and receiving-yard model conditioned on role, aDOT and weather; NO EDGE.
- `FBQ-648` — `research/freebuff_runs/queue/queue.json`: Block-structured empirical-Bayes correlation shrinkage for parlays.
- `FBQ-707` — `research/freebuff_runs/queue/queue.json`: Hierarchical cross-stat covariance and role-conditional teammate usage.
- `TL;DR item 4` — `research/STRATEGY_CONCLUSIONS.md`: NBA player correlations are small; NFL QB–receiver correlation is the large known case.
- `IDEA-2026-11-30-87` — `research/ideas/ideas.jsonl`: Pace by lead/trail state; generic game-script overlap only.

**Specific angle:** Test NBA blocks with minutes and fouls; NFL starter RB with backup RB by pregame starter injury status; NFL QB rushing with QB team win. Drop the duplicate aDOT arm.

**Freebuff test brief**

- **Data needed:** NBA and NFL box scores and play-by-play, timestamped pregame injury reports and depth charts, pregame spreads, and archived Kalshi two-leg combo quotes with simultaneous leg mids.
- **Metric:** Fit shrunk residual correlations on earlier seasons. Compare holdout joint Brier and log loss against pooled pair-type correlations and Kalshi combo prices. Apply Holm correction across the three pair families.
- **Holdout:** 2026-27 only. Freeze parameters using earlier seasons only.
- **Kill rule:** Kill each pair if joint Brier improves by less than 0.001 over the pooled baseline, if the corrected result is not significant, or if the correlation reverses sign. Mark inconclusive below 200 independent holdout games.

## 7. Combo quote timing and maker competition

**DUPLICATE / ALREADY TESTED**

The regression of combo fill/fair on time, leg count and sport has already been run; maker-count competition is separately recorded.

Prior work:

- `SLQ-009` — `research/freebuff_runs/MASTER_FINDINGS.md`: RFQ fill/fair drag versus request timing, sport mix and requote count; all three frozen variants discarded.
- `scout-2026-12-11-332` — `research/scout/hypotheses.jsonl`: Combo markup by fill time on 80 real fills.
- `FBQ-405` — `research/freebuff_runs/MASTER_FINDINGS.md`: RFQ requote regimes by time of day, sport and protected-leg share.
- `IDEA-2026-12-01-130` — `research/ideas/ideas.jsonl`: Number of responding makers and best quote.
- `FBQ-506` — `research/freebuff_runs/MASTER_FINDINGS.md`: Sub-1.00 RFQ cuts; mostly sub-cent rounding, NO EDGE.

## 8. Live cash-out latency and stoppages

**PARTIAL OVERLAP (specific novel angle)**

Prior work covers cash-out bids lagging live leg prices and general cash-out policies. No prior test was found comparing stoppage-only paper cash-outs with mid-play cash-outs while measuring game-state feed age.

Prior work:

- `IDEA-2026-12-01-126` — `research/ideas/ideas.jsonl`: Exit-bid lag relative to live prices of remaining legs.
- `IDEA-2026-11-28-06` — `research/ideas/ideas.jsonl`: Cash-out rule comparing YES bid with remaining-leg fair value; notes stale tracker observations.
- `FBQ-212` — `research/freebuff_runs/MASTER_FINDINGS.md`: Optimal live cash-out threshold on staggered multi-leg tickets.
- `FBQ-293` — `research/freebuff_runs/queue/queue.json`: Live remaining-time scoring and cash-out thresholds.

**Specific angle:** Paired paper comparison of stoppage-only and mid-play cash-outs, stratified by game-state feed age at the bid timestamp.

**Freebuff test brief**

- **Data needed:** Existing archived paper cash-out monitor logs: game-event and receipt timestamps, play/stoppage state, cash-out bid timestamps and prices, fees, remaining legs and final settlements. Do not modify the live cash-out system.
- **Metric:** For the same tickets and trigger, compare net cash-out value in dollars and absolute error between bid-time fair estimate and a later synchronized fair estimate. Pair mid-play decisions with the next stoppage within 120 seconds; stratify feed age at <=5 s, 5–15 s and >15 s.
- **Holdout:** 2026-27 only. Freeze parameters using earlier seasons only.
- **Kill rule:** Kill if stoppage-only decisions improve neither net value by at least $0.01 per $1 ticket nor absolute valuation error by at least 10%, or if the game-clustered 95% CI for the claimed improvement includes zero. Mark inconclusive below 200 paired tickets across 10 slates.

## Handoff for parent

Prepared for Ideas and Strategy Lab; not sent. Suggested priority: 8, 6, 1, 4, 2, 3. Do not queue 5 or 7; attach any role-specific median question to EXT-001.

research/freebuff_runs/queue/queue.json is owned by Ideas and consumed by Freebuff/OpenCode. It contains version, updated_pt, owner_bot, consumer_bot, items and consumer_bots. Each item has id, priority, status, pillar, domain, title, parent_studies, prompt_file, output_report, output_json, authored_by and created_pt. The only subdirectory is launched/. No Scout drop-in folder exists.

No queue files or `IDEA_QUEUE.md` were changed. Use the test briefs above as prompt text. The same briefs are in the accompanying JSON file.

Constraints: Shadow/research only. Kalshi mid remains the leg probability; model only vetoes. No bets, RFQs, live database access or live changes.
