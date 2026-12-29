# Edge R7 results — 2026-10-30

**SURVIVOR_NOT_GO. No live promotion.** Six new same-stat, other-player market-menu models; 24 endpoints in one BH family. R7-05 NHL points has a median-price ROI discovery, but fails sample-size and incremental forecast gates. Its 66 selected contracts all overlap the exposed R5-03 selections: this is not independent confirmation.

Preregistration commit `4c5d006` preceded every R7 feature, fit and outcome comparison. Training uses season-start 2023/2024 only; testing uses completed 2025 only. No October 2026 outcomes. This previously exposed history is chronological OOS, not a blind holdout.

Each book contributes other offered players at exactly its target quote timestamp, same event and same stat. Candidate features are log sum(line+.5), strike-weight HHI and log menu count, excluding the target source name. Require four other names/book and two eligible books. No other-player outcome, team/lineup assignment or injury label enters eligibility. The incomplete sportsbook menu is not a team total or an expected-production estimate.

Target modal strikes are fixed before outcomes. Certified regular games, unambiguous played joins, half-integer strikes, actual latest-safe quotes at least five minutes prestart. Each side uses the lower observed median real book price, vig retained. Base calibrates the target no-vig/strike; candidate adds three menu features, fixed ridge20. Both fit identical earlier-season cohorts. One frozen highest-EV policy, EV>=3%, absolute probability gap>=3pp.

Inference uses 9,999 whole-game PCG64 resamples per endpoint, fixed preregistered seeds, ratios of game sums/counts, centered one-sided tests and marginal 95% percentile CIs. Exactly one BH q=.10 across 24 endpoints, including p=1 empty/underpowered cells. Fixed-fit intervals omit parameter uncertainty.

| ID | Target | Train n/games | OOS n/games | Bets/games | W–L | Median ROI [95% CI] | C p/q |
|---|---|---|---|---|---|---|---|
| R7-01 | basketball_nba player_points | 12571/851 | 6249/422 | 1/1 | 1–0 | +0.9009009 [+0.9009009, +0.9009009] | 1.0000/1.0000 |
| R7-02 | basketball_nba player_rebounds | 12525/847 | 5988/422 | 0/0 | 0–0 | unavailable [unavailable, unavailable] | 1.0000/1.0000 |
| R7-03 | basketball_nba player_assists | 10147/847 | 4899/421 | 10/9 | 4–6 | -0.2395578 [-0.8163636, +0.4279666] | 1.0000/1.0000 |
| R7-04 | basketball_nba player_threes | 11341/848 | 5174/422 | 0/0 | 0–0 | unavailable [unavailable, unavailable] | 1.0000/1.0000 |
| R7-05 | icehockey_nhl player_points | 3075/200 | 1483/92 | 66/47 | 52–14 | +0.2054624 [+0.0424445, +0.3507300] | 0.0024/0.0516 |
| R7-06 | icehockey_nhl player_shots_on_goal | 2823/201 | 1353/92 | 1/1 | 0–1 | -1.0000000 [-1.0000000, -1.0000000] | 1.0000/1.0000 |

A=LL(raw median paired no-vig)−LL(candidate); B=LL(calibration)−LL(candidate); C=median-price ROI; D=Brier(calibration)−Brier(candidate). Positive is better.

| ID | Endpoint | n/games | Effect | 95% game CI | p | BH q | Status |
|---|---|---|---|---|---|---|---|
| R7-01 | A | 6249/422 | -0.0002264 | [-0.0011919, +0.0007028] | 0.6753 | 1.0000 | measured |
| R7-01 | B | 6249/422 | +0.0000513 | [-0.0000972, +0.0001967] | 0.2460 | 0.8772 | measured |
| R7-01 | C | 1/1 | +0.9009009 | [+0.9009009, +0.9009009] | 1.0000 | 1.0000 | underpowered |
| R7-01 | D | 6249/422 | +0.0000259 | [-0.0000470, +0.0000989] | 0.2358 | 0.8772 | measured |
| R7-02 | A | 5988/422 | +0.0003425 | [-0.0006882, +0.0013926] | 0.2610 | 0.8772 | measured |
| R7-02 | B | 5988/422 | -0.0001208 | [-0.0006642, +0.0003936] | 0.6710 | 1.0000 | measured |
| R7-02 | C | 0/0 | unavailable | [unavailable, unavailable] | 1.0000 | 1.0000 | empty |
| R7-02 | D | 5988/422 | -0.0000580 | [-0.0003278, +0.0002049] | 0.6770 | 1.0000 | measured |
| R7-03 | A | 4899/421 | +0.0002027 | [-0.0009117, +0.0013284] | 0.3655 | 0.8772 | measured |
| R7-03 | B | 4899/421 | -0.0002325 | [-0.0007938, +0.0003362] | 0.7920 | 1.0000 | measured |
| R7-03 | C | 10/9 | -0.2395578 | [-0.8163636, +0.4279666] | 1.0000 | 1.0000 | underpowered |
| R7-03 | D | 4899/421 | -0.0001147 | [-0.0003881, +0.0001550] | 0.7959 | 1.0000 | measured |
| R7-04 | A | 5174/422 | +0.0008672 | [+0.0000237, +0.0017279] | 0.0237 | 0.1896 | measured |
| R7-04 | B | 5174/422 | -0.0002910 | [-0.0007328, +0.0001477] | 0.9011 | 1.0000 | measured |
| R7-04 | C | 0/0 | unavailable | [unavailable, unavailable] | 1.0000 | 1.0000 | empty |
| R7-04 | D | 5174/422 | -0.0001373 | [-0.0003480, +0.0000765] | 0.9062 | 1.0000 | measured |
| R7-05 | A | 1483/92 | +0.0033866 | [+0.0007396, +0.0060139] | 0.0043 | 0.0516 | measured |
| R7-05 | B | 1483/92 | -0.0002101 | [-0.0004781, +0.0000123] | 0.9432 | 1.0000 | measured |
| R7-05 | C | 66/47 | +0.2054624 | [+0.0424445, +0.3507300] | 0.0024 | 0.0516 | measured |
| R7-05 | D | 1483/92 | -0.0001017 | [-0.0002319, +0.0000045] | 0.9427 | 1.0000 | measured |
| R7-06 | A | 1353/92 | +0.0011952 | [-0.0009200, +0.0033257] | 0.1318 | 0.7908 | measured |
| R7-06 | B | 1353/92 | +0.0000967 | [-0.0003608, +0.0005554] | 0.3363 | 0.8772 | measured |
| R7-06 | C | 1/1 | -1.0000000 | [-1.0000000, -1.0000000] | 1.0000 | 1.0000 | underpowered |
| R7-06 | D | 1353/92 | +0.0000474 | [-0.0001760, +0.0002831] | 0.3340 | 0.8772 | measured |

R7-05 returns **+20.55% [4.24%,35.07%], p=.0024, q=.0516**, 52–14, all Unders. Raw-book LL also survives (A q=.0516). However, incremental LL is −0.0002101 [−0.0004781,+0.0000123] and incremental Brier −0.0001017 [−0.0002319,+0.0000045], both q=1. The entire NHL points test cohort has only 92 games. **GO is false:** 66<200 selected bets, 47<100 selected games, and calibration gains fail. No paired current-live archived forecasts or independent later closes establish live superiority/CLV.

Every R7-05 selected event/player/strike is among R5-03’s 67 historical bets (66/66 overlap). This descriptive overlap is not an additional significance test. The new menu features do not improve the calibration comparator, so the profitable historical subset supplies no incremental model validation. Do not tune this menu, cutoff or exposed season until significant. The frozen R5 paper replication is unchanged.

R7-01 and R7-06 have one selected game each; their degenerate single-game percentile intervals cannot establish profitability. R7-02/04 make zero bets, not a measured zero ROI. R7-03 loses on ten bets/nine games. All six fits succeeded; all 18 proper-score comparisons and the 47-game NHL ROI are estimable, with no failed optimizer rescues. NBA threes A is nominally positive but BH q=.1896 and incremental calibration scores lose.

| ID | Training dates | Test dates | Exclusions |
|---|---|---|---|
| R7-01 | ['2023-10-24', '2025-04-13'] | ['2025-10-21', '2026-04-10'] | {"book_menu_fewer_than_four_others": 465, "fewer_than_two_qualified_menus": 19, "fewer_than_two_target_books": 811, "not_certified_regular": 137} |
| R7-02 | ['2023-10-24', '2025-04-13'] | ['2025-10-21', '2026-04-10'] | {"book_menu_fewer_than_four_others": 785, "fewer_than_two_qualified_menus": 27, "fewer_than_two_target_books": 892, "not_certified_regular": 137} |
| R7-03 | ['2023-10-24', '2025-04-13'] | ['2025-10-21', '2026-04-10'] | {"book_menu_fewer_than_four_others": 2223, "fewer_than_two_qualified_menus": 52, "fewer_than_two_target_books": 3433, "not_certified_regular": 128} |
| R7-04 | ['2023-10-24', '2025-04-13'] | ['2025-10-21', '2026-04-10'] | {"book_menu_fewer_than_four_others": 1026, "fewer_than_two_qualified_menus": 19, "fewer_than_two_target_books": 947, "not_certified_regular": 118} |
| R7-05 | ['2023-10-10', '2025-04-17'] | ['2025-10-07', '2026-04-16'] | {"book_menu_fewer_than_four_others": 4, "fewer_than_two_target_books": 134} |
| R7-06 | ['2023-10-10', '2025-04-17'] | ['2025-10-07', '2026-04-16'] | {"book_menu_fewer_than_four_others": 14, "fewer_than_two_target_books": 152} |

Exclusion counters distinguish contract exclusions from `book_menu_fewer_than_four_others` (book-level), and are not additive independent cohorts. Source-join/DNP/ambiguous/push coverage is retained by sport/market in JSON. Target half strikes have no pushes; missing other-player outcomes never exclude their source quotes. Source DB, outcome/regular metadata, model coefficients/scaling, artifact hashes and every endpoint are saved in results_r7.json. Compressed receipts include eligible train and test menus; predictions retain every OOS row and actual price/book/time on both sides.

| ID | Forecast | Log loss | Brier |
|---|---|---|---|
| R7-01 | median_nv | 0.6919221 | 0.2493877 |
| R7-01 | base | 0.6921997 | 0.2495266 |
| R7-01 | candidate | 0.6921485 | 0.2495007 |
| R7-02 | median_nv | 0.6864681 | 0.2466774 |
| R7-02 | base | 0.6860048 | 0.2464495 |
| R7-02 | candidate | 0.6861256 | 0.2465075 |
| R7-03 | median_nv | 0.6824717 | 0.2446860 |
| R7-03 | base | 0.6820365 | 0.2444734 |
| R7-03 | candidate | 0.6822690 | 0.2445881 |
| R7-04 | median_nv | 0.6760259 | 0.2415803 |
| R7-04 | base | 0.6748676 | 0.2410227 |
| R7-04 | candidate | 0.6751587 | 0.2411599 |
| R7-05 | median_nv | 0.6769572 | 0.2420065 |
| R7-05 | base | 0.6733605 | 0.2403767 |
| R7-05 | candidate | 0.6735706 | 0.2404784 |
| R7-06 | median_nv | 0.6846040 | 0.2457678 |
| R7-06 | base | 0.6835055 | 0.2452296 |
| R7-06 | candidate | 0.6834088 | 0.2451822 |

R5-03 paper operations: the unchanged grader was run repeatedly with cached data only; ledger entries=0, settled selected bets=0, new grades=0, status WAITING_FUTURE_CAPTURES. Ledger hash unchanged; frozen model/protocol match dae5989 and grader matches ae3decc. No review is due (requires 200 bets/100 games); no paper GO, capture, retrospective backfill or retuning. Audit: paper_grade_audit.json.

Other paper angles: news_lag has no selections/verified model-consumption evidence; outside_models explicitly NO-GO with zero forward captures. The previously reported numeric gap-scan GO lacks adjusted-payout/sharp-close integrity receipts. No existing angle receives a newly certified GO. No interim paper inference was run.

Validation: r7_validate.py independently checks complete same-time source menus without outcome conditioning, prices, training means/scales/objectives, held-out forecasts, outcomes, selection/returns, all 24 effects/CIs/p-values and BH. See validation.json. Full pytest including frozen-paper checks: **1,560 passed, 1 skipped, 58 subtests passed** in 100.88s.

An initial run finished calculations but failed JSON serialization of a NumPy boolean. Only artifact serialization/compression was repaired; the identical registered settings/seeds were rerun. No experimental result was used to alter a model. The experiment uses experiment.log; run.log belongs to the session launcher and is excluded from the research commit.

No live probability/ranking/flag, frozen list, real-bet file, routine, service or DB row was changed. No network or Odds API calls, so zero spend and no paid-call balance check was needed. Source DB opened mode=ro. Limitations: incomplete/source-selected menus, previously exposed seasons, cross-book asynchrony despite exact within-book menus, uncertified outcome retrieval vintage and fixed-fit bootstrap. Local commits only; never pushed.

Reproduce: `OPENBLAS_NUM_THREADS=1 python3 research/edge_lab/r7_run.py`, then `python3 research/edge_lab/r7_validate.py` and `python3 research/edge_lab/r7_report.py`. No alternative settings authorized.
