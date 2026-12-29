# B1 — Book-anchored NB floor pricer (2026-10-29)

**Implemented as a report-only second opinion. No promotion: BOOK_FLOOR_GATE remains default OFF.** Book-NB does not establish both-loss improvement in the soft-floor cohort or recorded-model panel. The 50/50 blend is promising, but tiny saved-model samples, reused dates and missing forecast/version provenance prevent a certified live-incumbent claim. Model %, rankings and selections retain their incumbent behavior with the flag unset.

| Market | Frozen report r | Pre-Oct refit floor rows | Earlier-season fit r | 2025-26 test rows / games | NB Brier gain vs Poisson, 95% CI |
|---|---:|---:|---:|---:|---|
| nba:points | 8 | 21,346 | 8 | 7,091 / 431 | +0.00799 [+0.00583, +0.01016] |
| nba:rebounds | 12 | 17,673 | 12 | 5,796 / 432 | +0.00208 [+0.00107, +0.00313] |
| nba:assists | 12 | 17,860 | 12 | 6,017 / 432 | +0.00042 [-0.00017, +0.00106] |
| nba:threes | 5 | 18,564 | 8 | 6,176 / 432 | +0.00091 [+0.00036, +0.00149] |
| nhl:shots_on_goal | 8 | 7,123 | 8 | 2,078 / 92 | +0.00075 [-0.00020, +0.00167] |
| nhl:points | 2 | 308 | 2 | 68 / 49 | +0.01140 [-0.00406, +0.02731] |

Historical check fits only dates before 2025-08-01 and tests 2025-08-01 through 2026-09-30. October Kalshi tests use a separate deployment refit on all available dates strictly before 2026-10-01. Fit objective: Brier on predefined strictly softer floors (same grid as T1). Each player/game can contribute multiple nested floors; counts above are floor rows, not independent games. NHL points 1+ dispersion can only be learned from main lines above 0.5: only 308 refit rows and 68 held-out rows, CI crossing zero. When the main line is 0.5, 1+ equals the supplied book probability exactly.

Median anchors were rebuilt from paired odds_hist source rows through read-only SQLite; the ideas cache’s market_p is an arithmetic mean. Latest per-book source timestamps must be at least five minutes before source commence. 7,219 late source rows excluded; 63 cached modal contracts lacking an exact normalized source name excluded. Modal strike/outcomes come from the supplied joined cache. Main lines in master/snapshots lack an explicit main-line label: use the modal strike across latest paired snapshots per book, ties closest no-vig to 50%, then lower strike; median no-vig across books at that strike. This is a documented main-line proxy, never a nearest-floor quote. Integer/push-ambiguous lines are unavailable.

Coverage: W29 7,709 graded rungs → 4,974 supported book matches → 4,783 past-only comparator rows / 43 games. Missing safe paired main-line proxy: 1,872; unsupported markets: 863. Current literal NBA live replay: 4,045 / 25 games, retrospective only. Additional graded saved plans: 0.

Ledger: 220 total, 93 graded and 127 ungraded. Its saved observations have no forecast timestamp. Exact ticker/probability matches to pregame pick_log recover 41 rows / 3 games with book coverage. Separately found 99 graded Kalshi over-model records in pick_log; 11 were in-game and excluded, leaving 88 distinct pregame contracts, 87 book matched / 9 games. The recorded timestamp is a fill time; the historical model version and generation time are not independently retained. Ledger rows are a subset, never pooled again as independent data.

All October book inputs are <= the retained rung timestamp or recorded fill time and strictly < game start, paired at exactly one book/fetch/strike. No cross-time Over/Under pairing. Fit nothing on an October holdout. W29 uses earlier-month floor_cal parameters, not the final current artifact; NHL points there is a diagnostic, whereas daily_plan supports NHL SOG. Literal current NBA floor_cal uses prior-date means and current shape/posthoc, so is reported separately and cannot justify promotion. Reused October dates are not fresh blind validation.

Relevant W29 soft-ask cohort: incumbent >=85%, ask 80–97¢ (numeric proxy; historical complete eligibility/injury flags unavailable).

| Model | n / games | Brier | Log loss | Brier gain vs incumbent (95% CI) | Log-loss gain (95% CI) |
|---|---:|---:|---:|---|---|
| live | 281 / 25 | 0.10217 | 0.36249 | +0.00000 [+0.00000, +0.00000] | +0.00000 [+0.00000, +0.00000] |
| book | 281 / 25 | 0.09967 | 0.34670 | +0.00250 [-0.00046, +0.00588] | +0.01579 [-0.00060, +0.03423] |
| blend | 281 / 25 | 0.10052 | 0.35220 | +0.00164 [+0.00017, +0.00334] | +0.01029 [+0.00112, +0.02111] |
| minimum | 281 / 25 | 0.10073 | 0.35277 | +0.00144 [-0.00121, +0.00464] | +0.00972 [-0.00478, +0.02720] |

Recorded pregame probabilities (87 contracts / 9 games; provenance limitation above):

| Model | n / games | Brier | Log loss | Brier gain vs incumbent (95% CI) | Log-loss gain (95% CI) |
|---|---:|---:|---:|---|---|
| live | 87 / 9 | 0.11133 | 0.38834 | +0.00000 [+0.00000, +0.00000] | +0.00000 [+0.00000, +0.00000] |
| book | 87 / 9 | 0.08771 | 0.33410 | +0.02362 [+0.00377, +0.03819] | +0.05424 [-0.02137, +0.11681] |
| blend | 87 / 9 | 0.09584 | 0.34825 | +0.01549 [+0.00572, +0.02318] | +0.04009 [+0.01073, +0.06299] |
| minimum | 87 / 9 | 0.10757 | 0.38114 | +0.00376 [-0.00086, +0.01261] | +0.00719 [-0.00228, +0.02459] |

PT-date book-NB gains against the past-only W29 comparator:

| PT slate | n / games | Brier gain (95% CI) | Log-loss gain (95% CI) |
|---|---:|---|---|
| 2026-10-21 | 1889 / 13 | +0.01131 [+0.00417, +0.01824] | +0.02961 [+0.00995, +0.04999] |
| 2026-10-22 | 840 / 14 | +0.00735 [-0.00033, +0.01306] | +0.01967 [-0.00368, +0.04070] |
| 2026-10-28 | 2054 / 16 | +0.00427 [-0.00244, +0.01045] | +0.01234 [-0.00686, +0.02927] |

Full pooled/per-date losses and all requested reliability bands for all four models are in **B1_TABLES.md** and B1_results.json. Paired game bootstrap: 4,000 draws, 95% percentile intervals; positive gain favors the candidate. Selected/dropped gate cohorts are descriptive, not a validated causal gate benefit. Main-line coverage, several very small game panels, date reuse, and missing originally served parameters limit inference.

Runtime: `book_floor_prob(line, p_over_nv, floor_k, market, league)` returns P(X>=k), or None for unsupported/invalid inputs. Report fields are `book_nb`, `book_nb_anchor` (line, probability, books, timestamps), and `book_nb_provenance`. “Book-NB %” appears in newly generated daily soft-leg and combo Markdown, plus best20 Kalshi rows. Existing plan files without the field render “—” until regenerated. No existing plan or frozen list was regenerated. `BOOK_FLOOR_GATE=1` explicitly excludes known Book-NB <80% from soft rows, combo eligibility and best20 Kalshi candidates; missing book coverage stays eligible under incumbent rules. No environment flag was enabled.

Validation: 1479 passed, 1 skipped, 49 subtests passed in 114.80s (0:01:54). Targeted math/timestamp/gate/render/validation checks also pass. Commands: `python3 research/loop_runs/build_2026-10-29/b1_validate.py`; `python3 research/loop_runs/build_2026-10-29/b1_report.py`; `python3 -m pytest -q tests/ -p no:cacheprovider`. No orders/RFQs/auth calls, paid calls, DB writes, commits, pushes, frozen-list edits or process changes. App 428808 and recorder 103032 remain running.

Exact files changed/created by B1 (best20.py is shared; parallel B4 additions were preserved):

- `engine/book_floor.py`
- `scripts/daily_plan.py`
- `scripts/best20.py`
- `tests/test_book_floor.py`
- `research/NEGATIVE_RESULTS.md`
- `research/loop_runs/build_2026-10-29/b1_validate.py`
- `research/loop_runs/build_2026-10-29/b1_report.py`
- `research/loop_runs/build_2026-10-29/B1_SUMMARY.md`
- `research/loop_runs/build_2026-10-29/B1_TABLES.md`
- `research/loop_runs/build_2026-10-29/B1_refit.json`
- `research/loop_runs/build_2026-10-29/B1_results.json`
- `research/loop_runs/build_2026-10-29/B1_predictions.json`
- `research/loop_runs/build_2026-10-29/B1_saved_predictions.json`
- `research/loop_runs/build_2026-10-29/B1_ledger_audit.json`
- `research/loop_runs/build_2026-10-29/B1_validation.log`
- `research/loop_runs/build_2026-10-29/B1_pytest.log`
