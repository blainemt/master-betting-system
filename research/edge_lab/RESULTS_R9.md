# Edge R9 results — 2026-10-31

**ROI FDR survivors: none. GO: none. No live promotion.**

Six preregistered cross-stat other-player menu models, conditional on the full R7 same-stat menu feature set. Preregistration committed as `16bf016` before feature construction or testing. Each menu excludes the target player; no other-player outcome controls eligibility. This tests cross-stat depth information, rather than repeating own-player cross-stat ratios or same-stat menu effects. All six share one mechanism.

Fit once on season-start 2023/2024; completed season-start 2025 OOS only, July boundary. Previously exposed history is chronological OOS, not blind confirmation. The comparator includes strike plus same-stat menu log sum/HHI/log count on exactly the candidate cohort. Candidate adds cross-stat log-sum ratio/HHI difference/log-count ratio. Fixed ridge20, train-only scaling, no tuning or post-outcome variants.

Safe original modal target strikes, half-integer lines, certified regular games, conservative played joins, at least two qualified actual books. Both menus require four other names at each exact book/event/target snapshot. Actual lower observed median offered prices independently per side; paired multiplicative no-vig median benchmark. Choose highest candidate EV side, tie Over; EV>=3%, probability gap>=3pp. Missing identity/outcome/menu inputs abstain. No synthetic -110 or best-book prices.

Exactly 24 endpoints, one BH q=.10 family. 9,999 whole-game PCG64 draws per endpoint, retaining all within-game rows; ratio sampled sums/counts, centered one-sided p, marginal95% percentile CI, preregistered seeds. Fewer than30 games/empty/constant endpoints receive p=1. Fixed-fit intervals omit training uncertainty.

| ID | Target ← auxiliary | Train n/g | OOS n/g | Bets/g | W–L | Median ROI [95% CI] | C p/q | GO |
|---|---|---|---|---|---|---|---|---|
| R9-01 | basketball_nba player_points ← player_assists | 12444/848 | 6229/421 | 488/201 | 241–247 | -0.0754460 [-0.1540729, +0.0008010] | 0.9699/1.0000 | False |
| R9-02 | basketball_nba player_rebounds ← player_points | 12524/847 | 5988/422 | 14/8 | 8–6 | +0.1851701 [-0.3419481, +0.9592500] | 1.0000/1.0000 | False |
| R9-03 | basketball_nba player_assists ← player_threes | 10129/846 | 4884/421 | 15/12 | 5–10 | -0.3533538 [-0.8692846, +0.2413847] | 1.0000/1.0000 | False |
| R9-04 | basketball_nba player_threes ← player_rebounds | 11329/847 | 5161/422 | 0/0 | 0–0 | NA [NA, NA] | 1.0000/1.0000 | False |
| R9-05 | icehockey_nhl player_points ← player_shots_on_goal | 3075/200 | 1483/92 | 74/48 | 53–21 | +0.0971016 [-0.1341955, +0.3257893] | 0.2396/0.6547 | False |
| R9-06 | icehockey_nhl player_shots_on_goal ← player_points | 2773/200 | 1313/92 | 52/23 | 33–19 | +0.2764006 [+0.0612175, +0.5396400] | 1.0000/1.0000 | False |

A=LL(raw median no-vig)−LL(candidate); B=LL(same-stat-menu base)−LL(candidate); C=selected net ROI; D=Brier(base)−Brier(candidate). Positive means improvement.

| ID | Endpoint | N/games | Effect | 95% CI | p | BH q | State |
|---|---|---|---|---|---|---|---|
| R9-01 | A | 6229/421 | -0.0006283 | [-0.0019799, +0.0007228] | 0.8115 | 1.0000 | measured |
| R9-01 | B | 6229/421 | -0.0004440 | [-0.0011856, +0.0002994] | 0.8782 | 1.0000 | measured |
| R9-01 | C | 488/201 | -0.0754460 | [-0.1540729, +0.0008010] | 0.9699 | 1.0000 | measured |
| R9-01 | D | 6229/421 | -0.0002201 | [-0.0005977, +0.0001507] | 0.8751 | 1.0000 | measured |
| R9-02 | A | 5988/422 | +0.0008743 | [-0.0001662, +0.0019310] | 0.0505 | 0.3030 | measured |
| R9-02 | B | 5988/422 | +0.0005382 | [-0.0000416, +0.0011100] | 0.0346 | 0.2808 | measured |
| R9-02 | C | 14/8 | +0.1851701 | [-0.3419481, +0.9592500] | 1.0000 | 1.0000 | underpowered |
| R9-02 | D | 5988/422 | +0.0002667 | [-0.0000197, +0.0005553] | 0.0351 | 0.2808 | measured |
| R9-03 | A | 4884/421 | +0.0001529 | [-0.0009601, +0.0012788] | 0.3936 | 0.9446 | measured |
| R9-03 | B | 4884/421 | -0.0000500 | [-0.0003105, +0.0002136] | 0.6508 | 1.0000 | measured |
| R9-03 | C | 15/12 | -0.3533538 | [-0.8692846, +0.2413847] | 1.0000 | 1.0000 | underpowered |
| R9-03 | D | 4884/421 | -0.0000239 | [-0.0001522, +0.0001024] | 0.6377 | 1.0000 | measured |
| R9-04 | A | 5161/422 | +0.0008274 | [-0.0000162, +0.0016940] | 0.0313 | 0.2808 | measured |
| R9-04 | B | 5161/422 | -0.0000292 | [-0.0002489, +0.0001892] | 0.6039 | 1.0000 | measured |
| R9-04 | C | 0/0 | NA | [NA, NA] | 1.0000 | 1.0000 | empty |
| R9-04 | D | 5161/422 | -0.0000141 | [-0.0001230, +0.0000931] | 0.5950 | 1.0000 | measured |
| R9-05 | A | 1483/92 | +0.0017120 | [-0.0014178, +0.0048399] | 0.1379 | 0.5516 | measured |
| R9-05 | B | 1483/92 | -0.0017151 | [-0.0035485, -0.0001536] | 0.9672 | 1.0000 | measured |
| R9-05 | C | 74/48 | +0.0971016 | [-0.1341955, +0.3257893] | 0.2396 | 0.6547 | measured |
| R9-05 | D | 1483/92 | -0.0007899 | [-0.0016435, -0.0000542] | 0.9662 | 1.0000 | measured |
| R9-06 | A | 1313/92 | +0.0016877 | [-0.0011176, +0.0043923] | 0.1139 | 0.5467 | measured |
| R9-06 | B | 1313/92 | +0.0005400 | [-0.0009471, +0.0020215] | 0.2455 | 0.6547 | measured |
| R9-06 | C | 52/23 | +0.2764006 | [+0.0612175, +0.5396400] | 1.0000 | 1.0000 | underpowered |
| R9-06 | D | 1313/92 | +0.0002562 | [-0.0004923, +0.0009965] | 0.2421 | 0.6547 | measured |

GO requires >=200 selected bets and >=100 selected games plus all A/B/C/D q<=.10 and lower95% CIs>0. Promotion additionally needs paired archived timestamp-safe current-live forecasts with positive LL/Brier lower CIs, More/Less calibration checks and selector noninferiority. Those live receipts are unavailable here. A fitted same-stat-menu baseline is not the live incumbent. No measured entry-to-close CLV exists from this single near-close historical proxy.

| ID | Train dates | OOS dates | Exclusions |
|---|---|---|---|
| R9-01 | ['2023-10-24', '2025-04-13'] | ['2025-10-21', '2026-04-10'] | {"book_aux_menu_fewer_than_four_others": 3698, "book_menu_fewer_than_four_others": 465, "fewer_than_two_qualified_menus": 166, "fewer_than_two_target_books": 811, "not_certified_regular": 137} |
| R9-02 | ['2023-10-24', '2025-04-13'] | ['2025-10-21', '2026-04-10'] | {"book_aux_menu_fewer_than_four_others": 119, "book_menu_fewer_than_four_others": 785, "fewer_than_two_qualified_menus": 28, "fewer_than_two_target_books": 892, "not_certified_regular": 137} |
| R9-03 | ['2023-10-24', '2025-04-13'] | ['2025-10-21', '2026-04-10'] | {"book_aux_menu_fewer_than_four_others": 1376, "book_menu_fewer_than_four_others": 2223, "fewer_than_two_qualified_menus": 85, "fewer_than_two_target_books": 3433, "not_certified_regular": 128} |
| R9-04 | ['2023-10-24', '2025-04-13'] | ['2025-10-21', '2026-04-10'] | {"book_aux_menu_fewer_than_four_others": 747, "book_menu_fewer_than_four_others": 1026, "fewer_than_two_qualified_menus": 44, "fewer_than_two_target_books": 947, "not_certified_regular": 118} |
| R9-05 | ['2023-10-10', '2025-04-17'] | ['2025-10-07', '2026-04-16'] | {"book_aux_menu_fewer_than_four_others": 148, "book_menu_fewer_than_four_others": 4, "fewer_than_two_target_books": 134} |
| R9-06 | ['2023-10-10', '2025-04-17'] | ['2025-10-07', '2026-04-16'] | {"book_aux_menu_fewer_than_four_others": 9832, "book_menu_fewer_than_four_others": 14, "fewer_than_two_qualified_menus": 90, "fewer_than_two_target_books": 152} |

| ID | Forecast | Log loss | Brier |
|---|---|---|---|
| R9-01 | median_nv | 0.69195881 | 0.24940607 |
| R9-01 | base | 0.69214308 | 0.24949791 |
| R9-01 | candidate | 0.69258712 | 0.24971806 |
| R9-02 | median_nv | 0.68646492 | 0.24667579 |
| R9-02 | base | 0.68612886 | 0.24650908 |
| R9-02 | candidate | 0.68559062 | 0.24624242 |
| R9-03 | median_nv | 0.68251261 | 0.24470574 |
| R9-03 | base | 0.68230966 | 0.24460783 |
| R9-03 | candidate | 0.68235966 | 0.24463176 |
| R9-04 | median_nv | 0.67596447 | 0.24155312 |
| R9-04 | base | 0.67510784 | 0.24113837 |
| R9-04 | candidate | 0.67513703 | 0.24115248 |
| R9-05 | median_nv | 0.67695721 | 0.24200650 |
| R9-05 | base | 0.67353006 | 0.24045892 |
| R9-05 | candidate | 0.67524518 | 0.24124886 |
| R9-06 | median_nv | 0.68526752 | 0.24609383 |
| R9-06 | base | 0.68411976 | 0.24552522 |
| R9-06 | candidate | 0.68357980 | 0.24526903 |

Frozen R5/R7/R8 NHL Under family: historical R7/R8 have66 bets/47 games; R5 has67/47. These overlapping historical bets are not new evidence. The unmodified prospective R5 grader returns WAITING_FUTURE_CAPTURES: ledger0, settled0, selected bets0, games0, new grades0, profit0 units, ROI undefined, GO=false. Oct30 completed games cannot enlarge an empty immutable pregame ledger. No capture/backfill/refit or interim inferential review occurred. First formal paper review requires200 settled selected bets/100 games. Operations currently require an explicit future pregame capture; no scheduler is installed.

R9-05 includes all66 historical R7/R8 NHL points selections among74 selected bets (overlap.json). This is exposed overlap, not forward confirmation. NBA points has488 selected bets/201games, clearing size gates but ROI−7.54%; NHL points incremental LL loses with its entire CI below zero. NHL SOG positive marginal ROI CI on52bets/23games remains underpowered (p=q=1); it is not a survivor.

Paper context: news_lag lacks verified model-consumption/qualifying frozen bets; outside_models has no integrity-qualified forward GO. Early-spread observations lack actual offered side prices and independently frozen closes. Existing numeric gap GO lacks verified payout/sharp-close receipts. Matchup FINAL_REPORT promotes nothing; gap register highlights capture/incumbent provenance, test regressions and polluted reliability artifacts. R9 certifies no other paper GO.

Source coverage/exclusions, hashes, coefficients and scaling are in results_r9.json. Local menu_receipts.jsonl.gz contains every eligible row and full qualified menus; predictions.jsonl.gz contains all OOS forecasts, chosen prices/books/times and profits. Source completeness, menu exclusions/features, actual payouts, objectives, forecasts, policy, all24 bootstrap endpoints and global BH are checked by r9_validate.py. Outcome caches are outcomes only; retrieval vintage remains uncertified. Incomplete book-selected menus and historical reuse limit interpretation.

Zero network/Odds API calls/spend; no paid-call balance check required. Shared databases opened read-only; no frozen lists, real bets, placement code, scheduled outputs or live model flags changed. All R9 flags remain OFF. Reproduce: OPENBLAS_NUM_THREADS=1 python3 research/edge_lab/r9_run.py; then r9_validate.py and r9_report.py. Validation and full pytest results are in the run STATUS.md.
