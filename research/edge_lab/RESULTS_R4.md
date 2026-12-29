# Edge Lab R4 results

Preregistered in commit `b1abcc5` before fitting/signals. Six new cross-market location tests; one BH family q=.10. Frozen snapshot cutoff 2026-10-28T15:24:19.570404+00:00. One week Oct 22–28 Eastern, Oct 28 incomplete. No prior negative test rerun. Signals are reconstructed now from timestamped pregame quotes, not model picks frozen before tip; the settlement audit exposed some outcomes. This is chronological out-of-season evaluation, not a blind prospective model trial. No Odds API calls or orders.

| ID | League/market | Train N | Decisions | Settled N | W-L-P | Median ROI [95% CI] | p | q | Captured closes | Verdict |
|---|---|---:|---:|---:|---|---|---:|---:|---:|---|
| R4-01 | nba/ML | 9519 | 21 | 2 | {'win': 1, 'loss': 1} | -0.11538461538461542 [-1.0, 0.7692307692307692] | 1.0 | 1.0 | 0 | underpowered |
| R4-02 | nba/SPREAD | 9519 | 21 | 0 | {} | None None | 1.0 | 1.0 | 0 | unavailable |
| R4-03 | nfl/ML | 6967 | 2 | 0 | {} | None None | 1.0 | 1.0 | 0 | unavailable |
| R4-04 | nfl/SPREAD | 6967 | 2 | 0 | {} | None None | 1.0 | 1.0 | 0 | unavailable |
| R4-05 | nhl/ML | 0 | 0 | 0 | {} | None None | 1.0 | 1.0 | 0 | unavailable |
| R4-06 | nhl/SPREAD | 0 | 0 | 0 | {} | None None | 1.0 | 1.0 | 0 | unavailable |

Survivors: 0/6. Missing/underpowered tests retain p=1 for family accounting; this is not an estimated null effect. Game-cluster percentile CIs use 9,999 replicates when N>0. Each test has one bet per game. All side prices are actual lower observed median decimal prices at retained lines; no synthetic -110 prices. The two settled signals each have only the ESPN odds source available (median of one), not a multi-book consensus; recorder source labels do not retain the underlying ESPN provider identity.

NBA scale uses earlier-season historical ESPN spread proxies; NFL uses earlier regular-season closing handicaps. Both histories are exposed and used only for scale fitting, never re-tested. NHL cannot fit without earlier-season main-line training data. The smooth logistic cross-market model is a candidate, not a calibrated truth.

Coverage and exclusions:

- R4-01: {'no_frozen_signal': 18, 'no_synchronized_unambiguous_paired_main_markets': 14}; pending signals 1; scale 7.335153181643434.
- R4-02: {'no_frozen_signal': 19, 'no_synchronized_unambiguous_paired_main_markets': 14}; pending signals 2; scale 7.335153181643434.
- R4-03: {'no_frozen_signal': 2}; pending signals 0; scale 7.2728461398069895.
- R4-04: {'no_frozen_signal': 2}; pending signals 0; scale 7.2728461398069895.
- R4-05: {'no_earlier_season_fit': 21}; pending signals 0; scale None.
- R4-06: {'no_earlier_season_fit': 21}; pending signals 0; scale None.

The recorder does not contain a complete week of priced pregame coverage. Later Oct 26/28 captures contain ESPN main lines only; alternate-line books without a uniquely identified main pair are excluded rather than selected after outcomes. Captured-close diagnostic is unavailable without a genuinely later pregame observation; no final-game odds are relabeled as closes. No survival or model promotion is justified.

Reproduce: `python3 -m edge_lab.r4`. Exact frozen SQLite and source-response hashes live in `results_r4.json` and `cache/r4/snapshot_manifest.json`; frozen snapshot and raw scoreboards remain local cache. Individual retained quotes and outcomes are in results_r4.json.
