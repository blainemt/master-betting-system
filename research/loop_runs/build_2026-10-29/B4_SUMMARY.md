# B4 — Dabble line repricing (2026-10-29)

Repricing a different strike is materially better than reusing the main-line probability. Shipped as report-only: no ranking, selection, frozen-list, or live probability changes. Alternate-book evidence cannot establish improvement over the live model/cal_blend incumbent.

## Holdout results

Train: seasons 2023–24/2024–25; holdout: 2025–26 only (2025-08-01 through 2026-07-31). Same safe latest pregame quote per book and identity joins as odds_hist.eval. Modal source strike is chosen by book count, closeness to 50%, then strike, before outcomes. Target rows are distinct other strikes, not individual book quotes. Push targets excluded; modal anchors that happened to push retained. Integer anchor inversion conditions on no push. Positive gain favors NB. CIs: 2,000 game-cluster bootstrap resamples, marginal 95%, no multiplicity correction. This is a temporal diagnostic on previously examined historical seasons, not a fresh blind trial.

| Market | Train rows | Holdout rows / player-game contracts / games | Brier naive / Poisson / NB | NB Brier gain vs naive [95% CI] | NB Brier gain vs Poisson [95% CI] |
|---|---:|---:|---|---|---|
| basketball_nba|player_points | 12,418 | 10,185 / 5,694 / 424 | 0.25017 / 0.23387 / 0.22886 | 0.02131 [0.01868, 0.02386] | 0.00502 [0.00347, 0.00659] |
| basketball_nba|player_assists | 2,750 | 2,788 / 2,633 / 426 | 0.26145 / 0.22790 / 0.22787 | 0.03358 [0.02729, 0.03997] | 0.00003 [-0.00100, 0.00099] |
| basketball_nba|player_rebounds | 5,045 | 4,465 / 3,859 / 427 | 0.25450 / 0.22857 / 0.22824 | 0.02626 [0.02179, 0.03057] | 0.00033 [-0.00062, 0.00128] |
| basketball_nba|player_threes | 2,138 | 1,636 / 1,635 / 417 | 0.28693 / 0.21829 / 0.21859 | 0.06834 [0.05706, 0.07942] | -0.00031 [-0.00160, 0.00098] |
| icehockey_nhl|player_shots_on_goal | 352 | 140 / 140 / 66 | 0.30685 / 0.20579 / 0.21072 | 0.09614 [0.06620, 0.12467] | -0.00493 [-0.00908, -0.00060] |
| icehockey_nhl|player_points | 610 | 29 / 29 / 25 | 0.36373 / 0.16867 / 0.16867 | 0.19506 [0.08087, 0.29594] | 0.00000 [0.00000, 0.00000] |

| Market | Logloss naive / Poisson / NB | NB logloss gain vs naive [95% CI] |
|---|---|---|
| basketball_nba|player_points | 0.69349 / 0.66376 / 0.64983 | 0.04366 [0.03815, 0.04896] |
| basketball_nba|player_assists | 0.71630 / 0.64807 / 0.64804 | 0.06825 [0.05521, 0.08137] |
| basketball_nba|player_rebounds | 0.70221 / 0.64925 / 0.64860 | 0.05361 [0.04443, 0.06255] |
| basketball_nba|player_threes | 0.76855 / 0.62818 / 0.62885 | 0.13970 [0.11626, 0.16249] |
| icehockey_nhl|player_shots_on_goal | 0.80901 / 0.60211 / 0.61288 | 0.19613 [0.13511, 0.25449] |
| icehockey_nhl|player_points | 0.92944 / 0.52192 / 0.52192 | 0.40753 [0.16810, 0.61934] |

NBA points NB beats Poisson; other NBA market CIs include zero. NHL SOG favors Poisson over r=8 NB (NB Brier gain −0.00493, CI [−0.00908, −0.00060]). NHL points has only 29 targets / 25 games; prior-only fitting selected the Poisson limit among r=2/5/8/12/20/35/60/100/∞ using 610 training alternate strikes / 94 games. NBA fixed sizes 8/12/12/8 and SOG 8 come from the earlier-season floor fits specified by the task; not retuned on alternate-strike holdout. Target pushes excluded: NBA 14, NHL 1. October 2026 excluded from holdout.

## Implementation and gate

`engine/line_shift.py` supports NB, Poisson and continuous Normal probabilities, saved mean/dispersion (including predictive-SD moment conversion), and conditional no-vig book inversion. Returns strict over/under/push masses plus win probabilities conditional on no push. Dabble ties reduce the active entry; conditional leg probability is not a full ticket EV calculation (local source: research/edge_lab/DABBLE_PAYOUT.md).

Unders candidates gain `dabble_line_prob_model`, `dabble_line_prob_book`, push probabilities, provenance and a note for mismatched captured lines. A missing saved mean leaves the model field null; book inversion remains explicitly book-derived. Live-board annotations use a unique offered side/strike and matching scheduled start; ambiguous strikes require an explicit choice. Best20 keeps the existing off-board filter and records repricing on dropped mismatches. Original line/probabilities/rank and frozen objects are untouched. Same-line rows are unchanged.

`DABBLE_LINE_SHIFT` is reserved behind `LIVE_VALIDATED=False`: it cannot alter ranking even when explicitly set. The gate defines default OFF for 2026-10-29 and default ON from 2026-10-30 only after live-incumbent OOS validation. No automatic promotion is authorized by this test; no live-incumbent alternate-strike predictions exist here. A dated paper-only result is appended to research/NEGATIVE_RESULTS.md.

## Validation

Runtime tests cover integer pushes, inversion/forward consistency, saved mean/dispersion precedence, Rantanen-style 1.5→0.5 Less repricing, continuous stats, invalid inputs, fail-closed flags, event/side matching, ambiguous strikes, same-line invariance, and retained off-board exclusions. Vector research inversion is checked against runtime pricing. Focused validation: **51 passed** (29 repricer tests plus existing Best20, Dabble board and unders-list tests). Full suite: **1,473 passed, 1 skipped, 49 subtests passed; 2 failed** in 92.55s. Remaining failures are outside B4: `tests/test_floor_cal.py::test_haircut_raw_table` expects 11 live-data fixture rows but sees 18; `tests/test_injury_gate.py::test_plan_drops_out_before_history_lookup` hits concurrent B1 `book_floor.QuoteIndex` on a minimal test schema without `league`. These owned files were left untouched. An earlier recorder-schema failure disappeared on rerun. Full suite is therefore **not green** at this handoff. Logs: B4_targeted.log and B4_pytest.log.

No network calls, paid calls, orders, authenticated endpoints, process changes, commits or pushes. odds_hist opened with file URI mode=ro; other production DBs not opened by the validation runner. No frozen lists or prohibited ledgers were edited. Existing unrelated workspace changes were preserved.

## Exact B4 files changed/created

- engine/line_shift.py
- feeds/dabble_board.py (added annotation helper only)
- unders_list.py (candidate annotation only)
- scripts/best20.py (board_filter annotation only; concurrent B1 Kalshi/render changes preserved)
- tests/test_line_shift.py
- research/NEGATIVE_RESULTS.md (dated append only)
- research/loop_runs/build_2026-10-29/b4_validate.py
- research/loop_runs/build_2026-10-29/B4_results.json
- research/loop_runs/build_2026-10-29/B4_validation.log
- research/loop_runs/build_2026-10-29/B4_targeted.log
- research/loop_runs/build_2026-10-29/B4_pytest.log
- research/loop_runs/build_2026-10-29/B4_SUMMARY.md
