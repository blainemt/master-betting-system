# Wave10 algorithm feasibility: NOT-READY

**Overall: NOT-READY. NBA props YES on the archived 2026-10-28 cached universe: INFEASIBLE-WITHOUT-RULE-CHANGE for that universe.** This is an observed supply constraint under the current served calibration, not a mathematical impossibility for all future quotes. Historical NBA lists do contain one numeric joint survivor, so a universal impossibility claim would be false. No production thresholds changed; no orders or push.

Read-only reconstruction invokes current `engine.parlay_rules.admit` directly. All graded nights available in master.db are covered: PT event dates October 21–23 for pregame picks, October 20–21 for post-start picks, October 21–22 for list captures; local live scans/finals cover October 21 only. Exact contracts retain earliest capture before filtering; later grades can supply outcomes, never later probabilities or lineup evidence. All list versions are a diagnostic cohort, not official-list performance. Conflicting outcomes exclude 45 list contracts and zero pick contracts. Voids/pushes/pending are excluded from hit rates. Source cohorts overlap and cannot be pooled. `w10_backtest.json` includes every source/night, market, filter, calibration bucket, Brier score, model-field coverage, rejection count and audit capture.

| Graded cohort | Model≥89 | Ask≤90 | 89∩90∩gap15 | Joint + captured role | Full admit |
|---|---:|---:|---:|---:|---:|
| Pregame pick log, 6,099 binary | 36/50 (72.0%) | 743/1,685 (44.1%) | 0/0 | 0/0 | 0/0 |
| Pregame all list versions, 482 binary | 109/119 (91.6%) | 64/85 (75.3%) | 19/22 (86.4%) | 0/0 | 0/0 |
| Original live estimator, earliest ticker, 818 binary | 37/39 (94.9%) | 194/753 (25.8%) | 9/10 (90.0%) | 9/9 (100%) | 5/5 (100%) |
| Post-start pick log, 669 binary | 0/0 | 18/62 (29.0%) | 0/0 | 0/0 | 0/0 |

Cells are wins/n; 0/0 means no evidence. The live role column retains game lines, which require no player lineup. All five full live survivors are game lines: three spreads, two totals. Their 5/5 Wilson 95% interval is only 56.6–100%, so they do not establish ≥89% reliability. Earliest ticker capture deliberately differs from prior first-threshold-crossing research (75 live props at 77.3%): these are different selected cohorts. No final-box starter evidence is injected. Historical `pick_log.venue_implied` is a Kalshi price proxy, not proof of historical executable best ask; no Dabble price is substituted. Ask≤90 alone means affordable, not high-confidence market agreement. Post-start pick logs do not establish live-model calibration.

Market calibration is separated in `W10_BACKTEST.md` and JSON. NBA props YES: pregame picks model≥89 hit 3/7 (42.9%); lists 12/15 (80.0%, mean model 93.4%); original live earliest captures 12/14 (85.7%). Their numeric joints are respectively 0, 1/1 and 0/1; none fully admitted. NHL points unders: lists model≥89 hit 18/19 (94.7%, mean model 95.3%, Wilson 75.4–99.1%) but have zero ask≤90/joint survivors. Prior audit locates those 19 high-model unders in only two games on one date. Pick-log NHL points unders have no model≥89 rows. No local NHL live outcomes exist. Graded ML/spread/total markets across NBA/NHL/NFL/MLB are tabulated separately; pregame game lines have zero ≥89 survivors. Unknown/missing model values are not converted to market probabilities; `model_n` discloses model coverage, including price-only cohorts.

## NBA supply and counterfactual choices for Blaine

The archived W8 reconstruction scored 4,486 rows, including 2,081 NBA props YES and 212 NHL points unders. Its compact required fields are frozen in `w10_supply_capture.json` so this CLI does not require an untracked W8 artifact or a fresh model run. This snapshot used local model artifacts at reconstruction, not immutable historical model weights or current executable prices.

NBA: 1,927 asks≤90 top out at **87.5106%** served model; all 26 model≥89 rows cost at least **93¢**. Current numeric/full admission: **0/0**. W8 explains the active calibration as `book_strike`/proxy calibrated PMF compression plus expensive easy strikes, with zero market_blend rows in this cohort. Raw 93.1350% becomes served 87.5106% on Klay Thompson threes over 0.5 at 90¢. Replacing served calibrated p with raw p would be a model-policy change, not a valid current admission.

| One change at a time; all other numeric thresholds retained | NBA numeric legs | NHL points-under numeric legs | Captured role survivors, NBA / NHL |
|---|---:|---:|---:|
| Current 89%, 90¢, gap15 | 0 | 28 | 0 / 0 |
| Model floor 87% | 1 | 34 | 0 / 0 |
| Ask ceiling 92¢ | 0 | 39 | 0 / 0 |
| Ask ceiling 93¢ | 1 | 45 | 0 / 0 |
| Gap ceiling 20 points | 0 | 31 | 0 / 0 |

A 92¢ cap or gap20 cannot solve NBA scarcity in this snapshot. A floor at or below 87.5106% admits one affordable numeric candidate; an 87% floor adds only Klay's leg. A 93¢ cap reaches the cheapest currently ≥89 NBA leg. Neither counterfactual supplies the required confirmed role evidence or establishes reliability, and these are leg counts, not correlation-compatible tickets or positive-EV combos.

NHL has **28 numeric candidates at unchanged rules** but zero captured-role/full-admission survivors. Gap20 adds only three (Draisaitl under 2.5, McDavid under 2.5, Knuble under 0.5). Allowing projected NHL participation would require explicitly relaxing the confirmed starter/in-lineup rule; at most 28 current numeric candidates become eligible for further checks, not 28 proven admissions or calibrated wins. These NHL probabilities are raw uncalibrated tails. The historical 18/19 cohort contains no priced joint survivors and cannot validate the current 28. Obtaining actual confirmed pregame IN evidence can address role scarcity without changing thresholds, but outcome validation remains missing.

Blaine's decision: retain current rules and report no admitted pregame supply; gather confirmed participation and independently frozen priced outcomes. If NBA supply is required immediately, explicitly choose a model floor or ask-cap change and validate the resulting selected cohort before promotion. Raising gap alone offers no NBA supply. All alternatives above are counterfactuals only.

Reproduce: `python3 -m research.cal89.wave10_backtest` (offline, SQLite read-only, writes only research outputs). Tests: `python3 -m pytest -q tests/test_cal89_wave10.py tests/test_parlay_rules.py tests/test_cal89_report.py tests/test_cal89_scarcity.py tests/test_cal89_nhl_unders.py`. Descriptive Wilson intervals ignore correlated games/players; no prospective calibration pass, order readiness, ticket backtest profit or production change is asserted.
