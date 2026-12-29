# Edge R6 results — 2026-10-29

**NO_SURVIVORS. No live promotion.** Six new directional cross-market price models; zero BH discoveries across all 24 preregistered endpoints. Five models were evaluated; R6-05 failed its frozen nuisance-model optimizer and is unavailable, not a measured null. No settings were changed to rescue it.

Preregistration commit `6176df1` preceded every R6 panel, feature, fit and comparison. Fit only on season-start 2023/2024; test only on completed season-start 2025. This history was exposed in earlier research, so this is chronological OOS, not blind confirmation. No October 2026 outcomes were tested.

Quotes: original pre-outcome target/auxiliary modal contracts, at least two common sportsbook books at identical per-book snapshot timestamps; latest safe prices at least five minutes before start. Each side uses the lower observed median actual decimal price, retaining book and timestamp. Target half-integer strikes eliminate pushes; missing/DNP/ambiguous grades abstain. Auxiliary outcomes never determine eligibility.

Candidate: fixed ridge20 market-logit offset, intercept/target-strike calibration plus auxiliary-to-target strike ratio and auxiliary no-vig price. Base: identical-cohort intercept/strike calibration. No player effects. Exactly one fixed EV>=3%, absolute probability gap>=3pp side-selection policy. Full coefficients, scaling, training dates and source hashes are in results_r6.json; all evaluated OOS rows and price receipts are in r6_predictions.csv.

Inference: 9,999 whole-game PCG64 draws per populated endpoint, fixed preregistered seeds, ratio of resampled sums to resampled counts, centered one-sided p-values, marginal percentile 95% intervals. One BH q=.10 across all 24 endpoints, including failed/empty/underpowered p=1 placeholders. Fixed-fit intervals exclude parameter uncertainty.

| ID | Target ← auxiliary | Train n/games | OOS contracts/games | Selected bets/games | W–L | Verdict |
|---|---|---:|---:|---:|---|---|
| R6-01 | player_shots_on_goal ← player_points | 2564/200 | 1247/92 | 67/48 | 36–31 | no GO / no BH discovery |
| R6-02 | player_assists ← player_rebounds | 9710/850 | 4559/422 | 242/177 | 114–128 | no GO / no BH discovery |
| R6-03 | player_rebounds ← player_assists | 9713/850 | 4559/422 | 3/3 | 2–1 | no GO / no BH discovery |
| R6-04 | player_assists ← player_threes | 8957/849 | 4187/423 | 0/0 | 0–0 | no GO / no BH discovery |
| R6-05 | player_points ← player_rebounds | 11799/850 | 5777/423 | 0/0 | —–— | unavailable: frozen optimizer failed |
| R6-06 | player_threes ← player_assists | 8957/849 | 4187/423 | 0/0 | 0–0 | no GO / no BH discovery |

A = LL gain over raw median no-vig; B = LL gain over calibration; C = actual median-price ROI; D = Brier gain over calibration. Positive means better; ROI is per unit risk.

| ID | Endpoint | n/games | Effect | 95% game CI | p | BH q |
|---|---|---:|---:|---|---:|---:|
| R6-01 | A | 1247/92 | +0.0002502 | [-0.0027414, +0.0031318] | 0.4311 | 1.0000 |
| R6-01 | B | 1247/92 | -0.0007111 | [-0.0024244, +0.0009910] | 0.7966 | 1.0000 |
| R6-01 | C | 67/48 | +0.0109637 | [-0.2315591, +0.2485328] | 0.4628 | 1.0000 |
| R6-01 | D | 1247/92 | -0.0003562 | [-0.0011991, +0.0004666] | 0.7994 | 1.0000 |
| R6-02 | A | 4559/422 | -0.0005491 | [-0.0019922, +0.0008741] | 0.7741 | 1.0000 |
| R6-02 | B | 4559/422 | -0.0008382 | [-0.0020499, +0.0003567] | 0.9121 | 1.0000 |
| R6-02 | C | 242/177 | -0.1006643 | [-0.2229679, +0.0239702] | 0.9444 | 1.0000 |
| R6-02 | D | 4559/422 | -0.0004039 | [-0.0009810, +0.0001819] | 0.9132 | 1.0000 |
| R6-03 | A | 4559/422 | +0.0002806 | [-0.0010099, +0.0015609] | 0.3299 | 1.0000 |
| R6-03 | B | 4559/422 | +0.0002135 | [-0.0002993, +0.0007271] | 0.2092 | 1.0000 |
| R6-03 | C | 3/3 | +0.2498743 | [-1.0000000, +0.9803922] | 1.0000 | 1.0000 |
| R6-03 | D | 4559/422 | +0.0001076 | [-0.0001544, +0.0003700] | 0.2036 | 1.0000 |
| R6-04 | A | 4187/423 | +0.0002564 | [-0.0005869, +0.0010887] | 0.2749 | 1.0000 |
| R6-04 | B | 4187/423 | -0.0002767 | [-0.0005404, -0.0000104] | 0.9803 | 1.0000 |
| R6-04 | C | 0/0 | unavailable | [unavailable, unavailable] | 1.0000 | 1.0000 |
| R6-04 | D | 4187/423 | -0.0001377 | [-0.0002656, -0.0000096] | 0.9828 | 1.0000 |
| R6-05 | A | 0/0 | unavailable | [unavailable, unavailable] | 1.0000 | 1.0000 |
| R6-05 | B | 0/0 | unavailable | [unavailable, unavailable] | 1.0000 | 1.0000 |
| R6-05 | C | 0/0 | unavailable | [unavailable, unavailable] | 1.0000 | 1.0000 |
| R6-05 | D | 0/0 | unavailable | [unavailable, unavailable] | 1.0000 | 1.0000 |
| R6-06 | A | 4187/423 | +0.0010248 | [-0.0001529, +0.0021623] | 0.0407 | 0.9768 |
| R6-06 | B | 4187/423 | -0.0000069 | [-0.0001391, +0.0001258] | 0.5412 | 1.0000 |
| R6-06 | C | 0/0 | unavailable | [unavailable, unavailable] | 1.0000 | 1.0000 |
| R6-06 | D | 4187/423 | -0.0000024 | [-0.0000671, +0.0000622] | 0.5227 | 1.0000 |

R6-01 NHL shots returned +1.10% on 67 bets/48 games, CI [−23.16%, +24.85%]; its incremental LL and Brier point gains were negative. R6-02 NBA assists returned −10.07% on 242 bets/177 games, CI [−22.30%, +2.40%]. R6-03 NBA rebounds made only three bets; its positive incremental forecast gains had intervals spanning zero. R6-04 and R6-06 generated no bets at the frozen gates. R6-06 improved raw-book LL nominally (p=.0407) but BH q=.9768 and no incremental calibration gain. None supports promotion.

R6-05 failed L-BFGS-B (`ABNORMAL`) while fitting the earlier-season nuisance base, before candidate testing. It had 11,799 train rows/850 games and an eligible test cohort retained in JSON. All four endpoints receive p=q=1; no retry with a looser tolerance, alternative optimizer or candidate settings. The initial runner halted here; a failure handler was added and the identical deterministic run resumed to record all six hypotheses. This changes error accounting only.

GO requires >=200 bets, >=100 games, positive lower CIs and BH passage for all A/B/C/D, including incremental LL/Brier over calibration. No hypothesis meets it. Archived timestamp-safe incumbent live forecasts on this historical cohort are unavailable, so live superiority cannot be established either. No R6_SURVIVOR.md is warranted. No probability, ranking, list, live code or real-bet file was changed.

| ID | Train dates | OOS dates | Exclusions |
|---|---|---|---|
| R6-01 | ['2023-10-10', '2025-04-17'] | ['2025-10-07', '2026-04-16'] | {"fewer_than_two_synchronized_common_books": 133, "fewer_than_two_target_books": 152, "missing_or_ambiguous_auxiliary_modal": 232} |
| R6-02 | ['2023-10-24', '2025-04-13'] | ['2025-10-21', '2026-04-10'] | {"fewer_than_two_synchronized_common_books": 680, "fewer_than_two_target_books": 3433, "missing_or_ambiguous_auxiliary_modal": 149, "not_certified_regular": 128} |
| R6-03 | ['2023-10-24', '2025-04-13'] | ['2025-10-21', '2026-04-10'] | {"fewer_than_two_synchronized_common_books": 3401, "fewer_than_two_target_books": 892, "missing_or_ambiguous_auxiliary_modal": 867, "not_certified_regular": 137} |
| R6-04 | ['2023-10-24', '2025-04-13'] | ['2025-10-21', '2026-04-10'] | {"fewer_than_two_synchronized_common_books": 521, "fewer_than_two_target_books": 3433, "missing_or_ambiguous_auxiliary_modal": 1433, "not_certified_regular": 128} |
| R6-05 | fit failed; 2023/2024 only | eligible 2025 only; not evaluated | {"fewer_than_two_synchronized_common_books": 935, "fewer_than_two_target_books": 811, "missing_or_ambiguous_auxiliary_modal": 328, "not_certified_regular": 137} |
| R6-06 | ['2023-10-24', '2025-04-13'] | ['2025-10-21', '2026-04-10'] | {"fewer_than_two_synchronized_common_books": 2719, "fewer_than_two_target_books": 947, "missing_or_ambiguous_auxiliary_modal": 671, "not_certified_regular": 118} |

| ID | Forecast | Brier | Log loss |
|---|---|---:|---:|
| R6-01 | median_nv | 0.2458671 | 0.6848027 |
| R6-01 | base | 0.2453917 | 0.6838414 |
| R6-01 | candidate | 0.2457479 | 0.6845525 |
| R6-02 | median_nv | 0.2452436 | 0.6836076 |
| R6-02 | base | 0.2451013 | 0.6833184 |
| R6-02 | candidate | 0.2455052 | 0.6841567 |
| R6-03 | median_nv | 0.2466514 | 0.6864144 |
| R6-03 | base | 0.2466198 | 0.6863474 |
| R6-03 | candidate | 0.2465122 | 0.6861338 |
| R6-04 | median_nv | 0.2448058 | 0.6827187 |
| R6-04 | base | 0.2445437 | 0.6821856 |
| R6-04 | candidate | 0.2446814 | 0.6824623 |
| R6-06 | median_nv | 0.2419246 | 0.6767607 |
| R6-06 | base | 0.2414249 | 0.6757291 |
| R6-06 | candidate | 0.2414273 | 0.6757359 |

R5-03 prospective follow-up: registration/model frozen in `dae5989` before new observations, default OFF, research-only. Frozen coefficients reproduce every historical R5-03 forecast to 12 decimal places. Capture requires explicit `--paper`, fresh synchronized pregame prices and saved official schedule/roster identities. It records the exact highest-EV R5 side only when Under; Over selections are not converted. No new future observations have been ingested; no paper GO is claimed. Immutable entry receipts and separate idempotent grades are held only under research/edge_lab/r5_paper. First review is frozen at >=200 settled bets AND >=100 games, with no interim significance decisions. See its PREREG.md and OPERATIONS.md.

Existing paper status: outside_models remains NO-GO (no forward captures); news_lag has no qualifying paper selections or proof of model consumption. R5 documented gap-scan numeric GO but missing executable adjusted payouts/sharp-close receipts, so no full integrity-qualified GO. Early-SOG and other paper angles remain below their full gates. R6 did not recompute these exposed monitoring statistics as new hypotheses.

Validation: r6_validate.py independently reproduced all effects/CIs/p-values and BH, checked 18,739 OOS artifact rows and 37,478 offered prices against read-only source data, exact policy returns, temporal bounds and fingerprints. Six research paper regression checks passed. Full suite: **1,513 passed, 1 skipped, 58 subtests passed** in 86.16 seconds (`tests/` plus the six research paper checks), recorded in STATUS.md and pytest.log. No paid/free network calls were made, so Odds API spend is zero and no credit-floor check was needed.

Limitations: historical source/selection coverage, uncertified raw-cache retrieval vintage (outcomes only), asynchronous quotes across books despite within-book cross-market synchrony, fixed-fit bootstrap, and no independent later close/CLV. No incumbent live win is claimed.

Reproduce offline: `OPENBLAS_NUM_THREADS=1 python3 research/edge_lab/r6_run.py`, then `python3 research/edge_lab/r6_validate.py` and `python3 research/edge_lab/r6_report.py`. No alternative settings are authorized.
