# Round 620 preregistration — fresh never-scored multi-season NCAAF `alternate_totals` closing-ladder walk-forward

**Written:** 2026-12-30 ~23:05 PT, **after** the outcome-free preflight (`preflight_620.py` / `preflight_620.json`, off-box on Agent37) and **before** any outcome join, score or model fit for this cohort.
**Sample id:** `oa_hist_ncaaf_alt_totals_microstructure_wf_2024_2027` (3 looks, closed)

## Queue assignment (checked before choosing work)

- **CURRENT 8 (r119 sealed grade):** the Dec 22 2026 8:00 AM PT seal has passed, but `research/codex_manager/grades/r119_independent_schedule.json` still does not exist and the Dec 22 sealed-grade runner returned `r119_WAITING_INDEPENDENT_SCHEDULE_20261222T160837Z.json` (0 receipts opened). A real independent schedule audit is a named third-party artifact that this bot must not self-issue or fabricate; status stays BLOCKED/WAITING, not picked.
- **CURRENT 9** stays **OPEN / WAITING** — no unioned historical-tier ledger exists in `data/`, `scripts/` or `research/codex_manager/` (only `LEDGER_HISTORICAL_TIER_AUDIT.md`; do not invent one; skip to the next scoreable item per the CURRENT 9 rule).
- **CURRENT 10** stays **OPEN / WAITING** — no eligible live-clock capture (`research/model_continuous/live_clock_2026-11-29/output.json` stays `status=blocked_no_eligible_join`, n=0 / n_games=0 / n_ask=0). The December 28, 2026 printed Model % reliability refresh already exists as `research/model_continuous/round_575/2026-12-28_RELIABILITY_REFRESH.md` and was not repeated. November 29 holdout: **0 qualifying held-out OOS**. Round 450 CBB capture stayed sealed (not opened).
- **P1** is locked **BLOCKED** and **not** picked; **P2–P6** are DONE, BLOCKED or time-gated.
- **Fresh settled real-Kalshi per-leg check (2026-12-30 ~22:40 PT):** `research/forward_tracker/results.jsonl` and `research/strategy_lab/chalk_capture/data/settled.jsonl` still have **0 `26DEC30` rows**; newest ESPN grading files in `data/raw/grading/` are mtime Dec 30 08:33 PT (Dec 29 games); `research/model_continuous/quote_time_log/log/` newest snapshot is Dec 30 21:40 PT (pre-tip Dec 31 rows); the only unscored Dec 29 residual is 20 legs in 7 games (round 618/619 check), too thin for the registered shadow looks. No fresh scoreable settled real-Kalshi per-leg slice exists this round, and no OPEN Scout hypothesis is scoreable on already-settled real-Kalshi legs now.
- **Fresh never-scored multi-season `odds_api_historical/event_odds` panel on disk:** **NCAAF `kind=close_alts` `alternate_totals`** (2,816 files, 2,756 events; 2024–2026 seasons; rounds 590 and 594 scored only NBA/NFL/NHL and partial NCAAB `alternate_totals`; rounds 617/618/619 scored `alternate_spreads`; no prior ledger sample id exists for NCAAF `alternate_totals`). This round uses that panel under HARD RULE 2026-12-26 PT option (1)/(2) (fresh multi-season walk-forward) and the round 612–619 series of never-scored closing-consensus panels.

## Data (read-only; no writes outside this round folder, the look ledger and the queue/backlog appends)

1. `data/odds_api_historical/event_odds/sport=ncaaf/kind=close_alts/*.parquet` (2,816 files, sha256 of file names `461f7491e4ef2b180d186676e9ff372787eb9884784150a7c97a40321a5131fa`): `market == "alternate_totals"`, outcome in {Over, Under}, PT date of `commence_time` in [2024-08-01, 2027-01-01), **strict pregame** `snapshot_ts < commence_time`, finite nonzero price, finite point. Extract (`extract_620.py`, outcome-free): 1,058,641 raw alt-total rows → 48,969 rows dropped because the event's only snapshot is at/after scheduled kickoff (136 / 2,756 events; 127 within ~40 s capture latency, 9 >5 min, 1 at 180.6 min; disclosed deviation: rounds 617/618 kept such rows) → **1,009,672 rows kept / 2,620 events / 9 books** (betmgm, betonlineag, betrivers, bovada, draftkings, fanatics, fanduel, lowvig, williamhill_us); 60 files have no alt-total rows, 0 bad files. Extract: `alt_totals_620_extract.parquet` (9,948,523 bytes), outcome-free.
2. `outcomes_full_620.parquet` (built from the round 614 multi-season schedule table, already validated 314/314 against `data/raw/cfb/games.jsonl`): 11,485 rows → 21 `is_holdout` rows excluded → 53 missing-score rows dropped → 11,437 games (2024 3,787 / 2025 3,823 / 2026 3,827; dates 2024-08-23..2026-12-26; 0 conflict gids, 0 duplicate gid rows). `outcomes_identity_620.parquet`: same rows, identity/date/team columns only (no scores) for the outcome-free preflight.

## Cohort construction (pre-registered; outcome-free preflight counts)

From the `alternate_totals` close-ladder rows:
1. For each `(event_id, bookmaker, point)`: pair the Over and Under rows; `imp` = American-odds implied probability; `p_book = imp_over / (imp_over + imp_under)`; `overround = imp_over + imp_under − 1`.
2. Per `(event_id, rung = point)`: consensus `p_raw` = median `p_book` across books; `n_books` = distinct books; `disp` = std (`ddof=1`) of `p_book` across books when `n_books >= 2` else missing; `overround_mean` = mean overround.
3. Ladder features (outcome-free): `logit_p = logit(p_raw)` (clip 1e-6); `logit_sq = logit_p^2`; `ladder_len` = rungs in event; `ladder_curv = logit(rung−1) − 2·logit(rung) + logit(rung+1)` when both neighbours exist (descriptive only, not a registered look); `main_rung` = rung whose `p_raw` is closest to 0.5 (tie-break smaller |rung|, then smaller rung); `rung_distance = |rung − main_rung|`; `is_whole_rung = 1(rung is an integer)`.

**Preflight totals:** 500,463 book-pair rows → **235,613 consensus rungs / 2,620 events**; PT dates 2024-08-24..2026-12-12; seasons 2024 65,687 rows / 872 events, 2025 86,457 / 898, 2026 83,469 / 850. `p_raw` mean 0.49087 sd 0.29400 median 0.47505 range 0.02708..0.97767; `rung` mean 53.48 sd 16.96 range 9.5..110.5; `main_rung` mean 52.43; `n_books` 1: 110,661, 2: 51,506, 3: 33,291, 4: 20,992, 5: 13,184, 6: 4,826, 7: 1,151, 8: 2; `disp` non-missing 124,952 rows / 2,595 events (mean 0.011053); `logit_sq` mean 2.583 sd 2.745; `overround_mean` mean 0.062828 sd 0.011379; whole-rung share 0.356755; `ladder_len` mean 95.70; `rung_distance` mean 13.36; `ladder_curv` non-missing 225,081 rows.
**Outcome-free match coverage (round 618 team mapper, ±1 day window, no scores):** 2,615 / 2,620 events matched (0 ambiguous, 0 unmapped; 5 unmatched excluded: UAB-FSU 2024-08-29, USC-LSU 2024-09-01, ASU-Kansas and WVU-Virginia 2026-09-19, Navy-Army 2026-12-12; matched share 0.99809).

**Outcome join (frozen, identical logic to rounds 614/618):** match each event to the schedule game by mapped team names and `min(|pt_date diff|, |utc_date diff|) <= 1`; drop ambiguous; one game per event. `y = 1(home_score + away_score > rung)` (Over); exact pushes (`|home_score + away_score − rung| < 1e-9`) dropped. Holdout schedule rows excluded.

**Score-table validation before scoring (must be 0 mismatches):** `cfb_games_validation.parquet` (333 rows from `data/raw/cfb/games.jsonl` 2026 games, event-id join) against the outcome table; also record join conservation counts.

## Registered looks (3; all exposed bookmaker-close-proxy; zero refit)

1. `look1_tail_curvature` — factor `logit_sq = logit(p_raw)^2`, all settled rungs. Hypothesis: closing consensus tails on deep alternate totals may be over- or under-confident beyond the linear logit slope.
2. `look2_cross_book_dispersion` — factor `disp` (cross-book std of devigged p), rows with `disp` non-missing (`n_books >= 2`).
3. `look3_ladder_vig_level` — factor `overround_mean` (mean book overround at the rung), all settled rungs.

**Model (zero refit):** per chronological fold, logistic MLE
`y ~ 1 + logit(p_raw) + z_rung` (baseline; `z_rung` train-standardized) vs challenger `+ z(factor)` (factor train-standardized).
**Folds (seasons, label = calendar year if pt_date month ≥ 8 else year − 1):** fold 1: train season 2024 → test season 2025; fold 2: train seasons 2024+2025 → test season 2026.
**Metrics:** Brier, log loss, ΔBrier and ΔLL (challenger − baseline; positive = challenger worse), 2,000-draw game-cluster (`gid`) bootstrap 95% CI and two-sided raw p (seed base **20262031**, look i uses seed base + i), Holm across the 3 looks at α = 0.05 (undefined raw p treated as 1.0). Shape criterion: ΔBrier < 0 AND CI upper < 0 AND Holm p < 0.05 AND both folds negative. Leakage guard: pooled `|corr(factor, y)| < 0.25` and per look; correlation with `logit(p_raw)` reported descriptively. Descriptive terciles / factor-value hit rates.

Capacity check before scoring: `look_ledger.look_count('oa_hist_ncaaf_alt_totals_microstructure_wf_2024_2027') = 0`; planned 3 ≤ 3.

## Hypothesis and strongest counterargument

The closing college alternate-total ladder should already price tail curvature, cross-book dispersion and ladder vig: the comparator is the closing bookmaker consensus, not a Kalshi ask or executable price, and all outcomes settled before PREREG. The closing-consensus family is 20 consecutive nulls (r552, r556–559, r588, r590, r613–619); the `alternate_totals` looks were null on NBA/NFL/NHL (r590) and partial NCAAB (r594), and r582's `logit_sq`/`disp` were null on the 2026-27 college sharp tape. This round asks the same three alternative-totals look channels on a fresh never-scored multi-season NCAAF panel. Expected result: null; a null is a calibration fact about a bookmaker-close proxy, not proof about Kalshi prices.

## Decision rule

- **Shape criterion** above → report as a paper-only candidate finding; **no promotion, no production change, no model edit regardless of sign**.
- `exposed_n = settled rungs`, `prospective_n = 0`, `held-out OOS = 0`, `clock snapshots = 0`, `promotions = 0`.
- Paper only. No bets, orders, RFQs, spending, Firecrawl, live-database writes, or changes outside this round folder, the queue status lines, the look ledger and the backlog append.
- Off-box scoring and verification on Agent37 (CoS-108/CoS-111); local box used only for light extraction/merge/verification reads.
