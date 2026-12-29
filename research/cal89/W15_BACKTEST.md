# Wave15 W3 — deeper current-rule backtest

**Live sniping: NOT-READY. Paper HC tonight: NOT-READY for empirically validated high-confidence tickets.** Observation-only paper collection can continue under unchanged rules; empty eligible supply means no ticket.

Fresh read-only local DB snapshot plus earliest live scan contracts with local finals and the frozen real-Kalshi archive. No fitting, promotion, threshold changes, API calls or orders. Full `parlay_rules.admit` is called, including live mid≥85¢, captured starter AND confirmed lineup for props, bench/B2B/fouls/blowout and total-anchor gates. Team markets do not require player confirmation. All sports in history are considered; JSON explicitly includes NBA/NHL/NFL/MLB × six market kinds × pregame/live/post-start/unknown, including empty cells.

| Source / sport / timing / kind | Captures | Numeric | N | Hits | Hit | Wilson 95% | Mean model | Mean ask | Mean gap | Status |
|---|---:|---:|---:|---:|---:|---|---:|---:|---:|---|
| list_snapshots/nba/pregame/prop_yes | 281 | 1 | 0 | 0 | — | —–— | — | — | — | NOT-READY |
| list_snapshots/nba/pregame/prop_under | 345 | 22 | 0 | 0 | — | —–— | — | — | — | NOT-READY |
| list_snapshots/nba/pregame/spread | 20 | 0 | 0 | 0 | — | —–— | — | — | — | NOT-READY |
| list_snapshots/nba/pregame/total | 20 | 0 | 0 | 0 | — | —–— | — | — | — | NOT-READY |
| list_snapshots/nba/pregame/moneyline | 4 | 0 | 0 | 0 | — | —–— | — | — | — | NOT-READY |
| list_snapshots/nhl/pregame/prop_yes | 66 | 0 | 0 | 0 | — | —–— | — | — | — | NOT-READY |
| list_snapshots/nhl/pregame/prop_under | 105 | 0 | 0 | 0 | — | —–— | — | — | — | NOT-READY |
| list_snapshots/nhl/pregame/spread | 2 | 0 | 0 | 0 | — | —–— | — | — | — | NOT-READY |
| list_snapshots/nhl/pregame/total | 4 | 0 | 0 | 0 | — | —–— | — | — | — | NOT-READY |
| list_snapshots/nfl/pregame/prop_yes | 11 | 0 | 0 | 0 | — | —–— | — | — | — | NOT-READY |
| live_scans_v1/nba/live/prop_yes | 609 | 1 | 0 | 0 | — | —–— | — | — | — | NOT-READY |
| live_scans_v1/nba/live/spread | 114 | 5 | 3 | 3 | 100.00% | 43.85%–100.00% | 94.90% | 87.67% | 7.23% | NOT-READY |
| live_scans_v1/nba/live/total | 89 | 4 | 2 | 2 | 100.00% | 34.24%–100.00% | 93.84% | 88.50% | 5.34% | NOT-READY |
| live_scans_v1/nba/live/moneyline | 6 | 0 | 0 | 0 | — | —–— | — | — | — | NOT-READY |
| pick_log/nba/pregame/prop_yes | 2146 | 0 | 0 | 0 | — | —–— | — | — | — | NOT-READY |
| pick_log/nba/pregame/prop_under | 3939 | 0 | 0 | 0 | — | —–— | — | — | — | NOT-READY |
| pick_log/nba/pregame/spread | 1385 | 0 | 0 | 0 | — | —–— | — | — | — | NOT-READY |
| pick_log/nba/pregame/total | 1413 | 0 | 0 | 0 | — | —–— | — | — | — | NOT-READY |
| pick_log/nba/pregame/moneyline | 80 | 0 | 0 | 0 | — | —–— | — | — | — | NOT-READY |
| pick_log/nba/post_start/prop_yes | 25 | 0 | 0 | 0 | — | —–— | — | — | — | NOT-READY |
| pick_log/nba/post_start/prop_under | 281 | 0 | 0 | 0 | — | —–— | — | — | — | NOT-READY |
| pick_log/nba/post_start/spread | 8 | 0 | 0 | 0 | — | —–— | — | — | — | NOT-READY |
| pick_log/nba/post_start/total | 11 | 0 | 0 | 0 | — | —–— | — | — | — | NOT-READY |
| pick_log/nba/post_start/moneyline | 1 | 0 | 0 | 0 | — | —–— | — | — | — | NOT-READY |
| pick_log/nhl/pregame/prop_yes | 591 | 0 | 0 | 0 | — | —–— | — | — | — | NOT-READY |
| pick_log/nhl/pregame/prop_under | 1111 | 0 | 0 | 0 | — | —–— | — | — | — | NOT-READY |
| pick_log/nhl/pregame/spread | 166 | 0 | 0 | 0 | — | —–— | — | — | — | NOT-READY |
| pick_log/nhl/pregame/total | 290 | 0 | 0 | 0 | — | —–— | — | — | — | NOT-READY |
| pick_log/nhl/pregame/moneyline | 62 | 0 | 0 | 0 | — | —–— | — | — | — | NOT-READY |
| pick_log/nhl/post_start/prop_yes | 129 | 0 | 0 | 0 | — | —–— | — | — | — | NOT-READY |
| pick_log/nhl/post_start/prop_under | 300 | 0 | 0 | 0 | — | —–— | — | — | — | NOT-READY |
| pick_log/nhl/post_start/spread | 19 | 0 | 0 | 0 | — | —–— | — | — | — | NOT-READY |
| pick_log/nhl/post_start/total | 24 | 0 | 0 | 0 | — | —–— | — | — | — | NOT-READY |
| pick_log/nhl/post_start/moneyline | 4 | 0 | 0 | 0 | — | —–— | — | — | — | NOT-READY |
| pick_log/nfl/pregame/prop_yes | 51 | 0 | 0 | 0 | — | —–— | — | — | — | NOT-READY |
| pick_log/nfl/pregame/prop_under | 37 | 0 | 0 | 0 | — | —–— | — | — | — | NOT-READY |
| pick_log/nfl/pregame/spread | 52 | 0 | 0 | 0 | — | —–— | — | — | — | NOT-READY |
| pick_log/nfl/pregame/total | 38 | 0 | 0 | 0 | — | —–— | — | — | — | NOT-READY |
| pick_log/nfl/pregame/moneyline | 4 | 0 | 0 | 0 | — | —–— | — | — | — | NOT-READY |
| pick_log/mlb/pregame/spread | 14 | 0 | 0 | 0 | — | —–— | — | — | — | NOT-READY |
| pick_log/mlb/pregame/total | 21 | 0 | 0 | 0 | — | —–— | — | — | — | NOT-READY |
| pick_log/mlb/pregame/moneyline | 4 | 0 | 0 | 0 | — | —–— | — | — | — | NOT-READY |
| real_kalshi/nba/pregame/prop_yes | 46 | 0 | 0 | 0 | — | —–— | — | — | — | NOT-READY |
| real_kalshi/nba/post_start/prop_yes | 10 | 0 | 0 | 0 | — | —–— | — | — | — | NOT-READY |

## Multi-night and held-out extension

Selection uses earliest exact contract capture before outcomes and thresholds. Later captures supply grades only; conflicting outcomes are excluded. Latest graded event night per source is reserved as a fixed-rule temporal holdout; earlier nights do not fit anything. This is a retrospective extension, not unseen prospective validation. Per-night admitted counts, grade coverage and held-out slices are in JSON. No new outcomes are invented, and repeated audit waves do not create new observations.

| Source | Latest graded night | Admitted graded on holdout |
|---|---|---:|
| list_snapshots | 2026-10-22 | 0 |
| live_scans_v1 | 2026-10-21 | 5 |
| pick_log | 2026-10-23 | 0 |
| real_kalshi | 2026-10-21 | 0 |

All captured event nights (including zero-admission nights):

| Source / timing / night | Captures | Binary grades | Numeric | Admitted graded |
|---|---:|---:|---:|---:|
| list_snapshots/pregame/2026-10-21 | 455 | 413 | 23 | 0 |
| list_snapshots/pregame/2026-10-22 | 69 | 69 | 0 | 0 |
| list_snapshots/pregame/2026-10-28 | 324 | 0 | 0 | 0 |
| list_snapshots/pregame/2026-10-29 | 11 | 0 | 0 | 0 |
| live_scans_v1/live/2026-10-21 | 818 | 818 | 10 | 5 |
| pick_log/post_start/2026-10-20 | 799 | 666 | 0 | 0 |
| pick_log/post_start/2026-10-21 | 3 | 3 | 0 | 0 |
| pick_log/pregame/2026-10-21 | 5199 | 4128 | 0 | 0 |
| pick_log/pregame/2026-10-22 | 2267 | 1881 | 0 | 0 |
| pick_log/pregame/2026-10-23 | 90 | 90 | 0 | 0 |
| pick_log/pregame/2026-10-28 | 3760 | 0 | 0 | 0 |
| pick_log/pregame/2026-10-29 | 88 | 0 | 0 | 0 |
| real_kalshi/post_start/2026-10-21 | 10 | 10 | 0 | 0 |
| real_kalshi/pregame/2026-10-21 | 46 | 46 | 0 | 0 |

The full rule produces only five graded live NBA team legs on October 21: spreads 3/3 (Wilson 43.85–100%) and totals 2/2 (34.24–100%). There are no admitted graded pregame or confirmed prop legs. All 22 valid ticket combinations reuse those five legs on that one night; 100% observed ticket hits therefore provide no multi-night validation.

## Parlay samples (2–4 legs)

| Source / timing / size | Sampled | Graded | Hits | Joint hit | Mean product | Graded mean product | Copula joint | Status |
|---|---:|---:|---:|---:|---:|---:|---:|---|
| list_snapshots/pregame/2 | 0 | 0 | 0 | — | — | — | — | NOT-READY |
| list_snapshots/pregame/3 | 0 | 0 | 0 | — | — | — | — | NOT-READY |
| list_snapshots/pregame/4 | 0 | 0 | 0 | — | — | — | — | NOT-READY |
| list_snapshots/live/2 | 0 | 0 | 0 | — | — | — | — | NOT-READY |
| list_snapshots/live/3 | 0 | 0 | 0 | — | — | — | — | NOT-READY |
| list_snapshots/live/4 | 0 | 0 | 0 | — | — | — | — | NOT-READY |
| live_scans_v1/pregame/2 | 0 | 0 | 0 | — | — | — | — | NOT-READY |
| live_scans_v1/pregame/3 | 0 | 0 | 0 | — | — | — | — | NOT-READY |
| live_scans_v1/pregame/4 | 0 | 0 | 0 | — | — | — | — | NOT-READY |
| live_scans_v1/live/2 | 10 | 10 | 10 | 100.00% | 89.26% | 89.26% | 89.37% | NOT-READY |
| live_scans_v1/live/3 | 9 | 9 | 9 | 100.00% | 84.20% | 84.20% | 84.19% | NOT-READY |
| live_scans_v1/live/4 | 3 | 3 | 3 | 100.00% | 79.30% | 79.30% | 79.37% | NOT-READY |
| pick_log/pregame/2 | 0 | 0 | 0 | — | — | — | — | NOT-READY |
| pick_log/pregame/3 | 0 | 0 | 0 | — | — | — | — | NOT-READY |
| pick_log/pregame/4 | 0 | 0 | 0 | — | — | — | — | NOT-READY |
| pick_log/live/2 | 0 | 0 | 0 | — | — | — | — | NOT-READY |
| pick_log/live/3 | 0 | 0 | 0 | — | — | — | — | NOT-READY |
| pick_log/live/4 | 0 | 0 | 0 | — | — | — | — | NOT-READY |
| real_kalshi/pregame/2 | 0 | 0 | 0 | — | — | — | — | NOT-READY |
| real_kalshi/pregame/3 | 0 | 0 | 0 | — | — | — | — | NOT-READY |
| real_kalshi/pregame/4 | 0 | 0 | 0 | — | — | — | — | NOT-READY |
| real_kalshi/live/2 | 0 | 0 | 0 | — | — | — | — | NOT-READY |
| real_kalshi/live/3 | 0 | 0 | 0 | — | — | — | — | NOT-READY |
| real_kalshi/live/4 | 0 | 0 | 0 | — | — | — | — | NOT-READY |

Samples are selected without grades within source/timing/event night, across sports, with production `combo_reasons`: one leg/player, at most two/game, joint floor and EV gate. Up to 200 unique accepted combinations/size/night from at most 10,000 uniform candidate combinations (seed 1503); small spaces are enumerated in random order. No cross-night, post-start-estimator or unknown-date tickets. This historical night universe does not prove simultaneous executable quotes. JSON records attempts and exhaustion. Zero tickets means absent empirical evidence; joint hit/product remain null, not zero.

When tickets exist, the existing engine Gaussian copula uses frozen admitted model marginals and current fitted correlation file (20,000 draws, deterministic seed). Missing pair correlations default to zero in that engine and are explicitly counted; this is a model sensitivity simulation, not a calibrated empirical joint rate. Team/opponent evidence is never invented. Overlapping sampled tickets are dependent, so no binomial ticket CI is claimed. Model products are compared with empirical hits on the same fully graded samples.

## Evidence limits and readiness

N means binary graded admitted contracts. Selected/ungraded counts remain in JSON; unknown grades are neither wins nor losses. Mean model, ask and gap use the same graded N. Wilson 95% intervals describe independent-leg sampling and do not correct game/player clustering. Every slice with N<30 is NOT-READY; N≥30 alone would not establish 89% reliability. Sources overlap and cannot be pooled. Prop under takes precedence over YES/NO in disjoint market labels; NO requires explicit contract_side=no. Missing model/ask/role is never filled from outcome boxes. pick_log price is an execution-price proxy rather than a proven ask; archived real grades are box-derived, not official settlements. Captured role booleans do not independently establish timestamped recorder provenance.

Only locally available live finals are used; missing finals remain a coverage gap. Post-start pregame probabilities are separate diagnostics and do not validate a live estimator. Historical thin/empty confirmed cohorts cannot justify tonight’s HC or live-snipe reliability. Tonight’s current quote/lineup supply is outside this backtest; no claim of placeability is made. Collect future frozen model/ask/timestamped confirmation and grade multiple nights before revisiting readiness.

Input rows: 13939. Conflicts excluded: {'pick_log': 0, 'list_snapshots': 45}. Live final coverage: `{"scans_2026-10-21.jsonl": {"unique_tickers": 818, "unknown_outcomes": 0}}`.

Reproduce: `python3 -m research.cal89.wave15_backtest`. Tests: `python3 -m pytest -q tests/test_cal89_wave15.py tests/test_cal89_wave14.py tests/test_cal89_wave13.py tests/test_cal89_ticket_backtest.py tests/test_parlay_rules.py`.
