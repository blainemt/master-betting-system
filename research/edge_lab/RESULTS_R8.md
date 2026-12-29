# Edge R8 results — 2026-10-30

**SURVIVOR_NOT_GO. No live promotion.** Six market-specific margin/grid models; 24 endpoints in one BH family. NHL points ROI survives, but its 66 bets/47 games fail size gates and its incremental LL/Brier both lose. All 66 selections overlap R5/R7; no independent confirmation.

Preregistration `6d0b603` was committed before R8 features, fits and scoring. Train season-start 2023/2024 only; test completed season-start 2025 only, no October 2026 labels. History is exposed: chronological OOS, not a blind holdout.

Candidate adds two quote-only features to the earlier-season market/strike calibration: inverse-overround-weighted direction relative to equal-weight paired no-vig, and signed imbalance in prices divisible by ten American points. All original valid target books remain in the median benchmark/payout. No book identity selection, agreement gate, movement, schedule/news proxy, cross-stat ratio or other-player menu. Six markets share one mechanism; they are not six independent innovations.

Original modal strikes selected before outcomes, >=2 valid sportsbook quotes, latest-safe >=5 minutes prestart, half-integer strikes, certified regular games and unambiguous played joins. Missing/DNP/nonregular abstain. Real payout is the lower observed median decimal independently per side, with actual book/time saved. Base and candidate use identical cohorts and fixed ridge20. Entry chooses highest candidate EV (tie Over), EV>=3% and absolute probability gap>=3pp; no side restriction.

Inference: 9,999 whole-game PCG64 bootstrap draws/endpoint, sorted game clusters, ratios of resampled sums/counts, fixed preregistered seeds, centered one-sided p and marginal 95% percentile CI. ONE BH q=.10 over all24 endpoints, including underpowered p=1. Fixed-fit bootstrap omits fit uncertainty.

| ID | Target | Train n/g | OOS n/g | Bets/g | W–L | Median ROI [95% CI] | C p/q |
|---|---|---|---|---|---|---|---|
| R8-01 | basketball_nba player_points | 12584/852 | 6255/426 | 16/16 | 7–9 | -0.1825830 [-0.6448421, +0.2840271] | 1.0000/1.0000 |
| R8-02 | basketball_nba player_rebounds | 12547/850 | 5993/425 | 2/2 | 1–1 | +0.0600000 [-1.0000000, +1.1200000] | 1.0000/1.0000 |
| R8-03 | basketball_nba player_assists | 10185/850 | 4913/424 | 1/1 | 0–1 | -1.0000000 [-1.0000000, -1.0000000] | 1.0000/1.0000 |
| R8-04 | basketball_nba player_threes | 11354/851 | 5180/425 | 14/14 | 6–8 | -0.0879121 [-0.5901099, +0.4934066] | 1.0000/1.0000 |
| R8-05 | icehockey_nhl player_points | 3075/200 | 1483/92 | 66/47 | 52–14 | +0.2054624 [+0.0417482, +0.3518459] | 0.0018/0.0432 |
| R8-06 | icehockey_nhl player_shots_on_goal | 2823/201 | 1353/92 | 30/25 | 18–12 | +0.3108586 [-0.0611753, +0.6774429] | 1.0000/1.0000 |

A=LL(raw paired median no-vig)−LL(candidate); B=LL(calibration)−LL(candidate); C=median-price net ROI; D=Brier(calibration)−Brier(candidate). Positive is better.

| ID | Endpoint | n/games | Effect | 95% CI | p | BH q | State |
|---|---|---|---|---|---|---|---|
| R8-01 | A | 6255/426 | -0.0005940 | [-0.0016547, +0.0004520] | 0.8613 | 1.0000 | measured |
| R8-01 | B | 6255/426 | -0.0003268 | [-0.0006029, -0.0000553] | 0.9910 | 1.0000 | measured |
| R8-01 | C | 16/16 | -0.1825830 | [-0.6448421, +0.2840271] | 1.0000 | 1.0000 | underpowered |
| R8-01 | D | 6255/426 | -0.0001627 | [-0.0003002, -0.0000228] | 0.9896 | 1.0000 | measured |
| R8-02 | A | 5993/425 | +0.0005007 | [-0.0005765, +0.0015454] | 0.1710 | 1.0000 | measured |
| R8-02 | B | 5993/425 | +0.0000362 | [-0.0002930, +0.0003649] | 0.4084 | 1.0000 | measured |
| R8-02 | C | 2/2 | +0.0600000 | [-1.0000000, +1.1200000] | 1.0000 | 1.0000 | underpowered |
| R8-02 | D | 5993/425 | +0.0000172 | [-0.0001499, +0.0001777] | 0.4189 | 1.0000 | measured |
| R8-03 | A | 4913/424 | +0.0001646 | [-0.0007213, +0.0010795] | 0.3678 | 1.0000 | measured |
| R8-03 | B | 4913/424 | -0.0002643 | [-0.0006688, +0.0001426] | 0.8983 | 1.0000 | measured |
| R8-03 | C | 1/1 | -1.0000000 | [-1.0000000, -1.0000000] | 1.0000 | 1.0000 | underpowered |
| R8-03 | D | 4913/424 | -0.0001290 | [-0.0003277, +0.0000698] | 0.9015 | 1.0000 | measured |
| R8-04 | A | 5180/425 | +0.0012907 | [+0.0001222, +0.0024832] | 0.0160 | 0.1280 | measured |
| R8-04 | B | 5180/425 | +0.0001312 | [-0.0003348, +0.0006069] | 0.2926 | 1.0000 | measured |
| R8-04 | C | 14/14 | -0.0879121 | [-0.5901099, +0.4934066] | 1.0000 | 1.0000 | underpowered |
| R8-04 | D | 5180/425 | +0.0000589 | [-0.0001656, +0.0002787] | 0.3052 | 1.0000 | measured |
| R8-05 | A | 1483/92 | +0.0034164 | [+0.0006892, +0.0060670] | 0.0077 | 0.0924 | measured |
| R8-05 | B | 1483/92 | -0.0001802 | [-0.0006271, +0.0002690] | 0.7870 | 1.0000 | measured |
| R8-05 | C | 66/47 | +0.2054624 | [+0.0417482, +0.3518459] | 0.0018 | 0.0432 | measured |
| R8-05 | D | 1483/92 | -0.0000870 | [-0.0003043, +0.0001320] | 0.7857 | 1.0000 | measured |
| R8-06 | A | 1353/92 | +0.0009080 | [-0.0016208, +0.0033879] | 0.2368 | 1.0000 | measured |
| R8-06 | B | 1353/92 | -0.0001908 | [-0.0011063, +0.0006865] | 0.6620 | 1.0000 | measured |
| R8-06 | C | 30/25 | +0.3108586 | [-0.0611753, +0.6774429] | 1.0000 | 1.0000 | underpowered |
| R8-06 | D | 1353/92 | -0.0000908 | [-0.0005321, +0.0003427] | 0.6612 | 1.0000 | measured |

R8-05 points: 52–14, all Unders; ROI +20.55% [4.17%,35.18%], p=.0018, BH q=.0432. Raw-book LL also passes (A q=.0924). Incremental LL is −0.0001802 [−0.0006271,+0.0002690], Brier −0.0000870 [−0.0003043,+0.0001320], both q=1. GO=false: 66<200 bets, 47<100 games and neither incremental gain clears zero. The entire NHL test cohort has just92 games. See R8_SURVIVOR.md.

The 66 selected NHL points contracts exactly equal R7-05 selections and are all within the67 historical R5-03 selections (overlap.json). New quote features do not establish incremental information beyond calibration. Repeated selection of this exposed Under cohort is not evidence to promote or retune. This round does not enlarge either frozen historical ledger. The only authorized forward R5 ledger remains empty.

NBA threes raw-book LL has nominal positive CI but BH q=.128, and neither incremental score CI excludes zero. NBA points incremental loss/Brier worsen. Other incremental comparisons cross zero. Every other ROI endpoint is <30games and receives p=q=1; NHL SOG +31.09% on30bets/25games is not qualified inference and its CI spans losses. All six fits succeeded; no optimizer rescue or post-outcome setting change. No policy reaches200 selected bets/100games, despite broad NBA forecast cohorts.

| ID | Train dates | Test dates | Exclusions |
|---|---|---|---|
| R8-01 | ['2023-10-24', '2025-04-13'] | ['2025-10-21', '2026-04-12'] | {"fewer_than_two_target_books": 811, "not_certified_regular": 137} |
| R8-02 | ['2023-10-24', '2025-04-13'] | ['2025-10-21', '2026-04-10'] | {"fewer_than_two_target_books": 892, "not_certified_regular": 137} |
| R8-03 | ['2023-10-24', '2025-04-13'] | ['2025-10-21', '2026-04-10'] | {"fewer_than_two_target_books": 3433, "not_certified_regular": 128} |
| R8-04 | ['2023-10-24', '2025-04-13'] | ['2025-10-21', '2026-04-12'] | {"fewer_than_two_target_books": 947, "not_certified_regular": 118} |
| R8-05 | ['2023-10-10', '2025-04-17'] | ['2025-10-07', '2026-04-16'] | {"fewer_than_two_target_books": 134} |
| R8-06 | ['2023-10-10', '2025-04-17'] | ['2025-10-07', '2026-04-16'] | {"fewer_than_two_target_books": 152} |

Source join/DNP/ambiguous/missing coverage and original metadata hashes are saved in results_r8.json. Half-strike entry excludes pushes before outcomes. quote_receipts.jsonl.gz retains every eligible train/test row and complete original quote set; predictions.jsonl.gz retains every OOS forecast, selected side/profit and both real prices/books/times. Coefficients, train scaling and objective values are in JSON.

| ID | Forecast | Log loss | Brier |
|---|---|---|---|
| R8-01 | median_nv | 0.6919009 | 0.2493772 |
| R8-01 | base | 0.6921681 | 0.2495109 |
| R8-01 | candidate | 0.6924949 | 0.2496736 |
| R8-02 | median_nv | 0.6864377 | 0.2466621 |
| R8-02 | base | 0.6859733 | 0.2464335 |
| R8-02 | candidate | 0.6859370 | 0.2464163 |
| R8-03 | median_nv | 0.6824892 | 0.2446956 |
| R8-03 | base | 0.6820603 | 0.2444862 |
| R8-03 | candidate | 0.6823246 | 0.2446151 |
| R8-04 | median_nv | 0.6758774 | 0.2415074 |
| R8-04 | base | 0.6747179 | 0.2409495 |
| R8-04 | candidate | 0.6745867 | 0.2408906 |
| R8-05 | median_nv | 0.6769572 | 0.2420065 |
| R8-05 | base | 0.6733606 | 0.2403767 |
| R8-05 | candidate | 0.6735408 | 0.2404637 |
| R8-06 | median_nv | 0.6846006 | 0.2457662 |
| R8-06 | base | 0.6835018 | 0.2452279 |
| R8-06 | candidate | 0.6836926 | 0.2453187 |

R5-03 paper: unmodified idempotent grader ran against cached data repeatedly; ledger0, settled0, new grades0, WAITING_FUTURE_CAPTURES, GO=false. Ledger hash unchanged. Frozen model/protocol match dae5989; operations/grader match ae3decc. No capture, backfill, refit or interim significance. First review requires200 selected settled bets/100games. Audit: paper_grade_audit.json.

Paper-angle context: news_lag describes availability/move latency but lacks qualifying frozen selections and verified model consumption. outside_models has no integrity-qualified forward GO. Prior gap numeric GO lacks verified adjusted payouts/sharp-close receipts; early-SOG and other paper angles remain below full gates. No new paper GO is certified.

Scope choices: rest/B2B/travel, generic goalie/injury timing and pre-capture movement are prior art. The served-pick/high-confidence audits already expose small October samples; NFL/college football do not supply the completed earlier-season paired current-live/median-price cohorts required here. No retrospective reconstructed live forecast or today-fetched news is substituted. R8 does not claim to solve the cross-sport high-confidence objective. A separate new feature with sufficient immutable history would require another preregistration.

No archived timestamp-safe current-live pairs establish superiority on this cohort. Calibration is a nuisance comparator, never the live incumbent. Single near-close historical snapshots cannot establish entry-to-later-close CLV. Source-selected quote coverage, book asynchrony, uncertified outcome retrieval vintage and reused history limit interpretation. No live/list/real-bet/routine/process/database changes; zero network/Odds API calls/spend, so no paid-call balance check was needed. Local commits only, never push.

Reproduce offline: `OPENBLAS_NUM_THREADS=1 python3 research/edge_lab/r8_run.py`; `OPENBLAS_NUM_THREADS=1 python3 research/edge_lab/r8_validate.py`; `python3 research/edge_lab/r8_report.py`. The independent validator checks source completeness, actual payouts, fit objectives/scaling, forecasts, exact policy, all24 bootstrap results, BH and source fingerprints. Validation/test counts are recorded in STATUS.md and validation.json/pytest.log.
