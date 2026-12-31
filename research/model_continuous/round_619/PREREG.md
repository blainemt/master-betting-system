# Round 619 preregistration — fresh never-scored multi-season NCAAB `alternate_spreads` closing-ladder walk-forward

**Written:** 2026-12-30 ~20:57 PT, **after** the outcome-free preflight (`preflight_619.py` / `preflight_619.json`, off-box on Agent37) and **before** any outcome join, score or model fit for this cohort.
**Sample id:** `oa_hist_ncaab_alt_spreads_microstructure_wf_2025_2027` (3 looks, closed)

## Queue assignment (checked before choosing work)

- **CURRENT 9** stays **OPEN / WAITING** — no unioned historical-tier ledger exists in `data/`, `scripts/` or `research/codex_manager/` (same as rounds 552–618; do not invent one; skip to the next scoreable item per the CURRENT 9 rule).
- **CURRENT 10** stays **OPEN / WAITING** — no eligible live-clock capture (`research/model_continuous/live_clock_2026-11-29/output.json` stays `status=blocked_no_eligible_join`, n=0 / n_games=0 / n_ask=0). The December 28, 2026 printed Model % reliability refresh already exists as `research/model_continuous/round_575/2026-12-28_RELIABILITY_REFRESH.md` and was not repeated. November 29 holdout: **0 qualifying held-out OOS**. Round 450 CBB capture stayed sealed (not opened).
- **P1** is locked **BLOCKED** and **not** picked; **P2–P6** are DONE, BLOCKED or time-gated.
- **Fresh settled real-Kalshi per-leg check (2026-12-30 ~20:40 PT):** `research/forward_tracker/results.jsonl` (mtime Dec 30 02:26 PT) still ends at `26DEC29` (**0 `26DEC30` rows**); `research/strategy_lab/chalk_capture/data/settled.jsonl` (mtime Dec 30 07:29 PT) has 0 `26DEC30` rows; newest grading file in `data/raw/grading/` is Dec 30 08:33 PT (Dec 29 games); `data/cbb/scoreboard_20261230.json` has 36/51 completed games but no settled real-Kalshi leg quote+model file exists; the only unscored Dec 29 residual is 20 legs in 7 games (round 618 check), too thin for the 3 registered shadow looks. So no fresh scoreable settled real-Kalshi per-leg slice exists this round.
- **All `odds_api_historical/game_snapshots` game-line panels and the event_odds close_alts alternate_spreads/alternate_totals panels for NBA/NHL/NFL/NCAAF are already scored and closed** (rounds 578–618). Fresh never-scored multi-season `odds_api_historical/event_odds` panel: **NCAAB `kind=close_alts` `alternate_spreads`** (13,446 files, 13,372 events, 3 seasons: Nov 2024–Apr 2025, Nov 2025–Apr 2026, Nov 2026–Dec 2026). Round 594 scored only NCAAB `alternate_totals` on the old 2,032-file partial Nov–Dec 2024 harvest; NCAAB `alternate_spreads` has never been scored in `model_continuous`. This round uses that panel under HARD RULE 2026-12-26 PT option (1)/(2) (fresh multi-season walk-forward) and the round 612–618 series of never-scored closing-consensus panels.

## Data (read-only; no writes outside this round folder, the look ledger and the queue/backlog appends)

1. `data/odds_api_historical/event_odds/sport=ncaab/kind=close_alts/*.parquet` (13,446 files, sha256 of file names `ee47d2a5605fd0d7aee7808be57732819b806f1893ec34ede8002e12ba7922a1`): 2,022,511 `alternate_spreads` rows kept (74 files have no alt-spreads rows, 0 bad files, 0 out-of-window, 0 multi-event files); 6 books (betmgm, betrivers, bovada, draftkings, fanduel, williamhill_us); 13,372 events; PT dates 2024-11-04..2026-12-14. Extract: `alt_spreads_619_extract.parquet` (39,634,324 bytes), outcome-free.
2. `outcomes_full_619.parquet` (built from `data/cbb/games.parquet`, seasons 2025/2026/2027, `state == "post"` and `final == True`, non-missing scores): 15,501 games (2025 6,292 / 2026 6,300 / 2027 2,909; dates 2024-11-04..2026-12-30; 0 conflict gids, 0 duplicate gid rows). `outcomes_identity_619.parquet`: same rows, identity/date/team columns only (no scores) for the outcome-free preflight.

## Cohort construction (pre-registered; outcome-free preflight counts)

From the `alternate_spreads` close-ladder rows (outcome is home_team or away_team; pregame by construction of the close_alts tape):
1. For each `(event_id, bookmaker)`: effective home line `L = point` if side is home else `-point`; require paired home/away rows at `L`; `imp` = American-odds implied probability; `p_book = imp_home / (imp_home + imp_away)`.
2. Per `(event_id, rung = L)`: consensus `p_raw` = median `p_book` across books; `n_books` = distinct books; `disp` = std (`ddof=1`) of `p_book` across books when `n_books >= 2` else missing; `overround_mean` = mean overround.
3. Ladder features (outcome-free): `main_rung` = rung whose `p_raw` is closest to 0.5 (tie-break smaller |rung|, then smaller rung); `rung_distance = |rung - main_rung|`; `is_whole_rung = 1(rung is an integer)`; `ladder_len` = rungs in event.

**Preflight totals:** 1,010,789 book-pair rows → **456,702 consensus rungs / 13,372 events**; PT dates 2024-11-04..2026-12-14; seasons 2024 (Nov24–Apr25) 210,579 rows / 5,759 events, 2025 (Nov25–Apr26) 189,680 / 5,751, 2026 (Nov26–Dec26) 56,443 / 1,862. `p_raw` mean 0.49536 sd 0.20860 median 0.49134; `rung` mean −6.47 sd 13.13 range −66.5..51.5; `n_books` 1: 159,286, 2: 127,414, 3: 97,611, 4: 59,189, 5: 12,126, 6: 1,076; `disp` non-missing 297,416 rows / 13,293 events (mean 0.01292); whole-rung share 0.20766; `rung_distance` mean 6.39; `ladder_len` mean 35.41; `overround_mean` mean 0.07110.
**Outcome-free match coverage (round 601 token-set team matcher, ±1 day window, no scores):** 13,349 / 13,372 events matched (5 unmatched, 18 ambiguous; matched share 0.99828).

**Outcome join (frozen, round 601 NCAAB matcher):** match each event to a games row in seasons 2025/2026/2027 by `tokens()`/`tscore()` team-name score >= 0.5 (oriented or reversed) within ±1 PT day; ties ambiguous dropped; orientation `reversed` swaps `hs`/`as_` so `hs` is always the Odds API home team's score. Duplicate events matching the same `game_id`: keep the event with the most settled rungs, tie-break smallest `event_id`. `y = 1(home covers rung)` iff `hs + rung > as_`; exact pushes (`|hs + rung - as_| < 1e-9`) dropped.

**Score-table validation before scoring (must be 0 mismatches):** re-run the frozen round 601 settlement mapper on the four prior settled NCAAB leg CSVs (r589 182, r591 309, r596 27, r555 1,131 rows, copied into this round folder) against `data/cbb/games.parquet`, requiring exact agreement on `stat_value`/`y` where the ticker team code matches a games `home_abbr`/`away_abbr` (0 mismatches over covered legs; uncovered legs counted and disclosed). Any mismatch stops scoring.

## Registered looks (3; all exposed bookmaker-close-proxy; zero refit)

1. `look1_rung_distance` — factor `rung_distance = |rung - main_rung|`, all settled rungs.
2. `look2_cross_book_dispersion` — factor `disp` (cross-book std of devigged p), rows with `disp` non-missing (`n_books >= 2`).
3. `look3_whole_number_rung` — factor `is_whole_rung` (rung is an integer vs half-point), all settled rungs.

**Model (zero refit):** per chronological fold, logistic MLE
`y ~ 1 + logit(p_raw) + z_rung` (baseline; `z_rung` train-standardized) vs challenger `+ z(factor)` (factor train-standardized).
**Folds (seasons, label = calendar year if pt_date month >= 8 else year − 1):** fold 1: train season 2024 (Nov 2024–Apr 2025) → test season 2025 (Nov 2025–Apr 2026); fold 2: train seasons 2024+2025 → test season 2026 (Nov 2026–Dec 2026).
**Metrics:** Brier, log loss, ΔBrier and ΔLL (challenger − baseline; positive = challenger worse), 2,000-draw game-cluster (`gid`) bootstrap 95% CI and two-sided raw p (seed base **20261931**, look i uses seed base + i), Holm across the 3 looks at α = 0.05 (undefined raw p treated as 1.0). Shape criterion: ΔBrier < 0 AND CI upper < 0 AND Holm p < 0.05 AND both folds negative. Leakage guard: pooled `|corr(factor, y)| < 0.25` and per look; correlation with `logit(p_raw)` reported descriptively. Descriptive terciles / factor-value hit rates.

Capacity check before scoring: `look_ledger.look_count('oa_hist_ncaab_alt_spreads_microstructure_wf_2025_2027') = 0`; planned 3 ≤ 3.

## Hypothesis and strongest counterargument

The closing college-basketball alternate-spread ladder should already price rung distance, cross-book dispersion and whole-number rungs: the comparator is the closing bookmaker consensus, not a Kalshi ask or executable price, and all outcomes settled before PREREG. The closing-consensus family is 18 consecutive nulls (r552, r556–559, r588, r590, r613–618) and rounds 617/618 found the same rung-distance / dispersion / whole-rung factors null on NBA+NHL and NCAAF ladders. This round asks the same microstructure question on a fresh never-scored NCAAB panel. Expected result: null; a null is a calibration fact about a bookmaker-close proxy, not proof about Kalshi prices.

## Decision rule

- **Shape criterion** above → report as a paper-only candidate finding; **no promotion, no production change, no model edit regardless of sign**.
- `exposed_n = settled rungs`, `prospective_n = 0`, `held-out OOS = 0`, `clock snapshots = 0`, `promotions = 0`.
- Paper only. No bets, orders, RFQs, spending, Firecrawl, live-database writes, or changes outside this round folder, the queue status lines, the look ledger and the backlog append.
- Off-box scoring and verification on Agent37 (CoS-108/CoS-111); local box used only for light extraction/merge/verification reads.
