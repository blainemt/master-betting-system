# NBA bench-side clue: results

**Verdict: keep the arena/orientation half-scoring profile as an exploratory clue; profitability and the exact bench mechanism are UNTESTABLE.** Stable physical-end shooting advantages are rejected in this test. This is a modern replication of an old anecdote, not a test of the guest's actual historical wagers.

The episode and claim are documented in [SOURCE.md](SOURCE.md): Haralabos Voulgaris, My First Million #674, February 7, 2025. The reported market is combined half-game totals, particularly second-half overs. Exact wording is from a third-party transcript; audio verification, specific arenas and precise historical seasons remain UNKNOWN. No team-total or full-game edge was verified from the source.

## Data and design

- Fit **2022–23**, holdout **2023–24**, 1,230 regular-season games each: **2,460 games, 9,840 team-halves, 433,260 FG attempts**, 169,480 3P attempts, 35 actual venue IDs. All games joined and passed validation; no exclusions.
- Mirrored NBA CDN full-court PBP provides attack end, score and shooting; shotdetail supplies home/away/date; ESPN supplies venue. Legacy shot coordinates are basket-normalized and were not used to label ends. Opposing teams attack opposite ends and reverse at halftime. Minimum modal-side agreement 97.73%; short-shot x/end consistency 100.00%.
- Feed left/right is **not a verified bench label or fixed building compass direction**. Bench mapping and coordinate orientation stability across games are UNKNOWN. Venue names are ESPN's present labels; arena IDs define groups. Shared Los Angeles venue is one arena. Alternate/neutral venues remain in descriptive data.
- **28 venues** have at least 10 training games in each orientation; five training venues fail this minimum, and two venues appear only in the holdout. All 35 appear in descriptive outputs.
- For physical-end effects, regress paired home/visitor half contrasts on home-first direction, allowing an arena-specific home/half intercept. This distinguishes a basket/end effect from a fixed first/second-half difference. For the total profile, regress **D = regulation 2H total − 1H total** on home-right-first, with venue intercepts pooled. No end/bench inference is made from modal arena choice.
- HC3 robust OLS; one game per observation. Benjamini–Hochberg q=.10 across **116 tests** = (28 arenas + pooled) × (points, FG%, 3P%, total-half profile). 18 training hypotheses pass; 12 also retain sign and improve frozen-model holdout MSE. No separate holdout significance requirement was imposed. [Full hypotheses and CIs](hypotheses.csv).
- The arena effects do **not** control visiting coach/team or injuries, lineup changes, tactical changes or schedule composition. Results are associations and cannot identify the claimed cause. No model was selected on holdout hit rate.

## Effect sizes and out-of-sample validation

Positive physical effects mean right minus left per team-half. FG and 3P effects below are **percentage points** from paired team-half fractions, not pooled shot-weighted rates. Total profile effects mean D(home-right-first) − D(home-left-first). Positive MSE lift is improvement; units are outcome units squared.

| Pooled variant | Train effect | Train BH q | Holdout effect | Holdout MSE lift | Verdict |
|---|---:|---:|---:|---:|---|
| physical_points | +0.165 | 0.86366 | -0.520 | -0.1800 | rejected |
| physical_fg | +0.098 | 0.86366 | -0.498 | -0.0990 | rejected |
| physical_3p | +0.117 | 0.87561 | -0.073 | -0.0031 | rejected |
| total_half_profile | -5.351 | 2.5244e-05 | -5.413 | +5.4951 | kept_observational_only |

Pooled eligible-venue N is **1184 train / 1183 holdout games**. Total-profile train 95% CI [-7.46, -3.24], holdout CI [-7.39, -3.44]. Frozen profile regression reduces holdout MSE by **1.81%** versus its arena-intercept baseline. A −5.35-point profile difference would correspond to opposite ±2.68-point half allocations **if expected full-game scoring were held constant**; it is not a −5.35-point full-game effect. Direction signs vary by arena, consistent with the need to map local benches rather than use one league-wide left/right rule.

The four arena-level physical points/FG hypotheses that pass training FDR (Dallas and New Orleans) all reverse sign and worsen MSE in holdout. No physical 3P hypothesis passes training FDR.

### Arena-specific half profiles

These are raw arena orientation associations, potentially confounded by the visiting teams that choose orientation. Every tested arena is shown; untested small/one-sided venues are in results.json and the venue inventory below.

| Arena (current ESPN label) | N train/test | Train ΔD pts | BH q | Holdout ΔD pts | OOS MSE lift | FDR + OOS |
|---|---:|---:|---:|---:|---:|---|
| American Airlines Center | 41/41 | -20.57 | 0.0010 | -13.89 | +31.18 | retained observational |
| Ball Arena | 41/41 | -6.98 | 0.5758 | -21.42 | +66.72 | rejected |
| Barclays Center | 41/41 | -19.41 | 0.0011 | -12.55 | +29.69 | retained observational |
| Capital One Arena | 41/41 | -2.70 | 0.8637 | -7.50 | +6.91 | rejected |
| Chase Center | 41/41 | -18.49 | 0.0274 | -10.85 | +17.84 | retained observational |
| Delta Center | 41/41 | -5.04 | 0.7921 | -20.02 | +43.54 | rejected |
| FedExForum | 41/41 | +19.66 | 0.0062 | +6.87 | -22.47 | rejected |
| Fiserv Forum | 41/41 | +10.16 | 0.5758 | +8.13 | +32.28 | rejected |
| Frost Bank Center | 37/39 | -11.08 | 0.1558 | -8.03 | +21.45 | rejected |
| Gainbridge Fieldhouse | 41/41 | -5.52 | 0.8117 | -15.77 | +20.18 | rejected |
| Golden 1 Center | 41/41 | +4.49 | 0.7605 | +8.76 | +18.27 | rejected |
| Kaseya Center | 41/41 | +16.88 | 0.0368 | +15.48 | +85.03 | retained observational |
| Kia Center | 41/40 | +14.30 | 0.0949 | +13.80 | +44.06 | retained observational |
| Little Caesars Arena | 40/40 | -0.65 | 0.9125 | -4.28 | +1.55 | rejected |
| Madison Square Garden | 41/41 | -15.96 | 0.0702 | -21.00 | +136.78 | retained observational |
| Moda Center | 41/41 | -10.78 | 0.1326 | -3.88 | -28.40 | rejected |
| Mortgage Matchup Center | 41/41 | -23.54 | 0.0000 | -4.04 | -163.55 | rejected |
| Paycom Center | 41/41 | +12.66 | 0.1283 | +15.24 | +62.26 | rejected |
| Rocket Arena | 41/40 | -24.02 | 0.0000 | -13.20 | +9.45 | retained observational |
| Scotiabank Arena | 41/41 | -18.69 | 0.0068 | -11.01 | +2.59 | retained observational |
| Smoothie King Center | 41/40 | -13.28 | 0.0916 | -11.85 | +37.26 | retained observational |
| Spectrum Center | 41/41 | -9.76 | 0.2911 | -17.47 | +71.88 | rejected |
| State Farm Arena | 41/41 | -6.20 | 0.5758 | -14.31 | +40.75 | rejected |
| TD Garden | 41/41 | -10.61 | 0.0623 | -7.65 | +8.67 | retained observational |
| Target Center | 41/41 | +8.89 | 0.4026 | +16.02 | +51.51 | rejected |
| Toyota Center (Houston) | 41/41 | -14.60 | 0.0702 | -12.66 | +37.21 | retained observational |
| United Center | 41/41 | +12.78 | 0.3267 | +7.99 | +35.22 | rejected |
| crypto.com Arena | 82/82 | -5.81 | 0.4923 | -8.64 | +19.26 | rejected |

## Scoring proxy versus market odds

The read-only database contains October 2026 NBA events/quotes, not the study seasons. Cached historical ESPN scoreboards and summaries also lack odds (see cached_odds_audit.json). **No matching historical closing game totals, team totals, 1H totals or 2H totals were available.** No archived odds were represented as closing prices without a timestamp.

Baseline: training-season ridge regression, alpha=50, team offense/opponent defense, home advantage and half indicator; frozen for the later season. No holdout outcome updates. The first augmentation adds shrunk arena/end scoring residuals. It fails across every scoring target:

| Holdout scoring target | N | Baseline MAE | End-adjusted MAE | Baseline MSE | End-adjusted MSE |
|---|---:|---:|---:|---:|---:|
| team_half | 4920 | 6.898 | 6.938 | 73.949 | 74.635 |
| game_1h | 1230 | 10.310 | 10.342 | 164.770 | 165.931 |
| team_full_regulation | 2460 | 9.635 | 9.667 | 146.075 | 147.046 |
| game_full_regulation | 1230 | 15.123 | 15.194 | 358.769 | 362.653 |

A follow-up augmentation uses arena × first-half orientation residuals, shrunk by 20 games, to allocate predicted full-game scoring between halves while preserving its sum. **This was added after the initial results were inspected; its same-holdout improvement is exploratory and needs a fresh season.** It is closer to the podcast's half-profile claim than the simple physical-end correction.

| Holdout regulation half total | N | Baseline MAE | Profile-adjusted MAE | Baseline MSE | Adjusted MSE | Relative MSE lift |
|---|---:|---:|---:|---:|---:|---:|
| 1H | 1230 | 10.310 | 10.184 | 164.770 | 160.825 | 2.39% |
| 2H | 1230 | 10.113 | 9.931 | 165.481 | 159.007 | 3.91% |

Mean absolute half-total prediction change is 1.430 points. Full-game expected points are unchanged by the allocation model. 1H mode is observed retrospectively for a 1H prediction; pregame availability is UNKNOWN. The first-half orientation is observable by halftime for a 2H forecast. No actual market price comparison or profit calculation follows from either proxy. Second-half analysis here excludes overtime; a real bet's settlement rule must be verified.

**Betting rule: none derived against an observed market. Hit rate: UNKNOWN/null. ROI: UNKNOWN/null.** The requested 52.4% reference is approximately the 52.381% break-even rate at −110 with no pushes. Predicting a synthetic baseline cannot establish beating that rate at sportsbook lines. This study neither verifies nor disproves the guest's claimed profits.

## Descriptive scoring and shooting

| Season | Games | Mean 1H combined pts | Mean regulation 2H combined pts | Mean OT pts per game |
|---|---:|---:|---:|---:|
| 2022–23 | 1230 | 115.624 | 112.238 | 1.509 |
| 2023–24 | 1230 | 114.265 | 112.972 | 1.185 |

Raw pooled splits below are descriptive, shot weighted for shooting, and do not distinguish end from half/team mix. All arena × half × end splits (points, FG%, 3P%, counts) are in [descriptive_splits.csv](descriptive_splits.csv).

| Season | End | Team-halves | Pts/team-half | FG% | 3P% |
|---|---|---:|---:|---:|---:|
| 2022 | left | 2460 | 56.853 | 47.468 | 35.969 |
| 2022 | right | 2460 | 57.078 | 47.673 | 36.283 |
| 2023 | left | 2460 | 57.037 | 47.670 | 36.623 |
| 2023 | right | 2460 | 56.582 | 47.259 | 36.561 |

### Venue inventory

| Arena ID | Current name | Games train/test |
|---|---|---:|
| 516 | American Airlines Center | 41/41 |
| 780 | Frost Bank Center | 37/39 |
| 892 | Ball Arena | 41/41 |
| 985 | Smoothie King Center | 41/40 |
| 1392 | FedExForum | 41/41 |
| 1394 | Toyota Center (Houston) | 41/41 |
| 1823 | Capital One Arena | 41/41 |
| 1824 | TD Garden | 41/41 |
| 1827 | State Farm Arena | 41/41 |
| 1830 | Madison Square Garden | 41/41 |
| 1838 | Scotiabank Arena | 41/41 |
| 1841 | crypto.com Arena | 82/82 |
| 1845 | Xfinity Mobile Arena | 41/41 |
| 1847 | United Center | 41/41 |
| 1893 | Spectrum Center | 41/41 |
| 1949 | Mortgage Matchup Center | 41/41 |
| 2029 | Target Center | 41/41 |
| 2183 | Gainbridge Fieldhouse | 41/41 |
| 2559 | Paycom Center | 41/41 |
| 3093 | Delta Center | 41/41 |
| 3417 | Rocket Arena | 41/40 |
| 3423 | Moda Center | 41/41 |
| 3432 | Kia Center | 41/40 |
| 3438 | Kaseya Center | 41/41 |
| 3559 | Barclays Center | 41/41 |
| 3604 | Alamodome | 1/0 |
| 4008 | Mexico City Arena | 0/1 |
| 5060 | T-Mobile Arena | 0/2 |
| 5310 | Golden 1 Center | 41/41 |
| 5404 | Little Caesars Arena | 40/40 |
| 5777 | Fiserv Forum | 41/41 |
| 5779 | Arena CDMX | 1/0 |
| 6270 | Chase Center | 41/41 |
| 6271 | Bercy Arena | 1/1 |
| 7317 | Moody Center | 2/2 |

## Reproduction and validation

Use python3 with numpy, pandas, scipy, scikit-learn and requests. From /workspace/mb-iter:

```sh
python3 models/lab_bench_side/download_venues.py
python3 models/lab_bench_side/analyze.py
python3 models/lab_bench_side/report.py
python3 models/lab_bench_side/verify.py
```

The four NBA archives are retained alongside the report; [manifest.json](manifest.json) contains exact source URLs, byte counts and SHA256 hashes. Only two seasons and 14 sequential monthly ESPN requests were downloaded, with one-second spacing. Two denied direct CDN probes were not retried; three exploratory ESPN date-range probes returned 400. No paid API or mass game-by-game requests. Downloader reuses cached months. Statistical code uses numpy OLS and explicit HC3 covariance; statsmodels is not required. [validation.json](validation.json) records independent score/count/orientation, BH, and regression checks, all passed. Scripts, data and reports only write within the authorized directories. No database writes or git mutations were performed.

Artifacts: results.json (all numerical tests and verdicts), hypotheses.csv (116 tests), games.csv (2,460 games), team_halves.csv (9,840 observations), descriptive_splits.csv (all arena/pooled splits), half_profile_predictions.csv (frozen predictions), cached_odds_audit.json and SOURCE.md.
