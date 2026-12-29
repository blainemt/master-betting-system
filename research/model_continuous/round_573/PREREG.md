# Round 573 pre-registration — full-season multi-season walk-forward test of NBA team style rates (prior offensive-rebound percentage, prior turnovers forced, prior free throws drawn) on closing no-vig main-line prop probabilities

**Written:** 2026-12-28 ~00:05 PT (round 573 start), before the panel extraction and before fitting any model or scoring any outcome metric with these factors.
**Sample id:** `nba_team_style_rates_calib_fs_wf_2023_2026` (3 looks, closed)
**Work item:** Queue-top HARD RULE 2026-12-26 PT option (1) / Dec 16 standing-order primary (full-season multi-season walk-forward on the multi-season panel) — first additive-logit calibration test of the team style-rate channels (`t_oreb_pct`, `t_tov_forced`, `t_fta_drawn`).

## Queue assignment check (before scoring)

- **CURRENT 9** stays **OPEN / WAITING** — no unioned historical-tier ledger exists in `data/`, `scripts/` or `research/codex_manager/` (same status as rounds 552–572; do not invent one, skip to the next scoreable item per the CURRENT 9 rule).
- **CURRENT 10** stays **OPEN / WAITING** — no eligible live-clock capture; the Nov 29 holdout check stays WAITING with held-out OOS = 0.
- **P1** is locked **BLOCKED** and not picked. **P2** DONE/BLOCKED; **P3–P6** BLOCKED. CURRENT 4/5/6/8/13/14/15/19 are DONE, BLOCKED or time-gated.
- **Assigned work this date (reliability / live-clock):** the December 27, 2026 reliability refresh already exists as `research/model_continuous/round_572/2026-12-27_RELIABILITY_REFRESH.md` (reproduces the verified 5,020-side / 2,304-hit table; 0 newly scored sides). `research/model_continuous/live_clock_2026-11-29/output.json` stays `blocked_no_eligible_join` (n=0, n_games=0, n_ask=0); source scan not repeated. November 29 holdout: **0 qualifying held-out OOS**. Round 450 CBB capture stays sealed (not opened).
- **No fresh settled real-Kalshi per-leg slice is scoreable this round.** At ~23:35–23:45 PT on 2026-12-27: `research/forward_tracker/results.jsonl` (mtime 2026-12-26 02:05 PT) ends at ticker date code `26DEC25` (`grep -c 26DEC27` = 0); `research/strategy_lab/chalk_capture/data/settled.jsonl` (mtime 2026-12-27 06:43 PT) ends at `26DEC26` (scored by rounds 549/550/554/555; `grep -c 26DEC27` = 0); `research/forward_tracker/log.jsonl` (mtime 2026-12-27 17:11 PT) has 7,568 `26DEC27` pregame quote rows only (the Dec 27 PT slate had not settled at round start). No OPEN scout hypothesis is scoreable on already-settled real-Kalshi legs this round (Scout #225 needs a prequote main spread the forward tracker does not record; the remaining OPEN scout items need data or a settled slice not on disk).
- `research/model_continuous/round_573/` had no earlier PREREG / REPORT / script work (only `PROMPT.md`, `freebuff_prompt.txt`, `pid`, `freebuff.log`); nothing was left to finish.

## Hypothesis and prior-exposure disclosure

**Genuinely new test factors (Blaine focus list: coaching tendencies — team pace/style, fouling; human factors and team environment). None of the three has ever been tested individually as an additive-logit term on the closing no-vig consensus in this model_continuous loop; none appears in any prior `research/model_continuous/round_*/PREREG*.md` or `REPORT.md` (searched all rounds: 0 files mention `t_oreb_pct`, `t_tov_forced` or `t_fta_drawn`), none is a column of `fs_nba_base.parquet` (verified from its 167-column schema), and none is in round 533's 78-column GBDT feature list.** The look ledger has 0 looks on the new sample id (`look_ledger.look_count('nba_team_style_rates_calib_fs_wf_2023_2026')` = 0; `check_planned_looks` = existing 0 / planned 3 / remaining 3).

The closing no-vig main-line over probability on NBA player props may leave a residual calibration error from three season-spanning, as-of team style rates (all EWMA over strictly earlier team games, half-life 15 games, shrunk toward the league mean with pseudo-count 5; `models/nba_situ/features.py` lines 275–280 and 295–298; `research/nba_factors/FEATURES.md`):

1. **Own prior offensive-rebound percentage (`t_oreb_pct`).** Team offensive rebounds divided by (own offensive rebounds + opponent defensive rebounds), as-of EWMA. Hypothesis (two-sided): a team that crashes the offensive glass more creates extra possessions and put-back chances, and its players' rebound/points distributions differ from the generic consensus; if the closing consensus under- or over-adjusts for this style, the over probability shows a residual calibration error (positive slope = overs hit more than the closing consensus implies when the team's prior OREB% is higher).
2. **Own prior turnovers forced (`t_tov_forced`).** Opponent turnovers per 100 possessions, as-of EWMA. Hypothesis (two-sided): a team that forces more turnovers plays faster, more transition-heavy possessions and different minutes/production patterns; a residual calibration error in the closing over probability would show as a nonzero slope.
3. **Own prior free throws drawn (`t_fta_drawn`).** Own free-throw attempts per 100 possessions, as-of EWMA. Hypothesis (two-sided): a team that draws more fouls plays a more physical, stoppage-heavy game and puts opponents in foul trouble, changing the minutes/pace environment; a residual calibration error in the closing over probability would show as a nonzero slope.

- **Lead counterargument (pre-registered):** the comparator is the sharp closing no-vig bookmaker consensus, not a Kalshi ask or executable price; the panel is reused and exposed; all 13 additive-logit looks on this panel in rounds 556–572 were null or slightly worse, so a null is the base-rate expectation. Team style rates are public, slow-moving EWMAs that bookmakers clearly see, so any residual style signal should be tiny. **No promotion in any case.**
- **Prior exposure:** the `fs_nba_base.parquet` closing bookmaker-close-proxy panel (73,943 rows / 1,297 games, sha256 `c19cd1c262c41a56a3c8ba1a50432c3805b70bd526dcd621ae429879d9366c07`) was used by rounds 533, 536, 541–548, 552, 556–572. Disclosed prior exposure outside this loop: the three columns were built by `models/nba_situ/features.py` and are part of the research/nba_factors NS1 feature store (Oct 21 2026 NS1: 38 tests, 0 survivors; features ship only as "Context (not a proven predictor)" — `FEATURES.md`/`RESULTS.md`). **No real-Kalshi ask is used here** — 0 real-Kalshi comparisons, 0 held-out OOS, 0 promotions expected.
- Pre-registration was written after inspecting only schema, row/column counts, coverage and univariate distributions of the three factor columns; no outcome-conditioned statistic with the three registered factors was computed before this file.

## Data sources (read-only; verified this round)

- **Prop panel:** `research/runpod_gpu/batch14_build/data/fs_nba_base.parquet` (sha256 `c19cd1c262c41a56a3c8ba1a50432c3805b70bd526dcd621ae429879d9366c07`; 73,943 rows, 1,297 games, 167 columns; seasons 2023-24 24,712; 2024-25 25,256; 2025-26 23,975; games 423 / 439 / 435; markets: points 19,347, rebounds 19,146, assists 18,195, threes 17,255), read-only, columns `gid, pid, season, market, line, nv_over, actual, over`.
- **Factors:** `data/nba_factors/player_features.pkl` (79,146 rows, 176 columns; sha256 `d9ee10f73a9ca5bad466bce5736a772fb3855dcb8844ed084068811dcb8f9c53` — unchanged from rounds 561–572), columns `t_oreb_pct`, `t_tov_forced`, `t_fta_drawn`, joined on `(gid, pid)`.
- Missingness / imputation (pre-registered): if any panel row is missing after the join, z = (x − train_mean) / train_sd with mean/sd computed on non-missing training-season rows of that panel and missing set to z = 0 (the training mean). All rows of the panel are kept; no rows are dropped. Missing counts are reported per fold. No outcome information enters the imputation.
- Leakage guards (preflight): zero target-game columns are extracted; sanity-check `|corr(factor, y)| < 0.25` on the full panel (asserted in the worker and verified locally). All three factors are as-of EWMAs over strictly earlier team games (public box-score history), with no target-game participation or outcome used.

## Design (frozen)

- **Data:** main-line rows of the prop panel with finite `line`, `0 < nv_over < 1`, `actual` present, `over == (actual > line)`, no duplicate `(gid, pid, market)`, left-joined on `(gid, pid)` to the three factor columns. All three factors are team-game-level public facts shared by the four markets, so each look uses the **pooled 4-market panel** (73,943 rows / 1,297 games; test 49,231 rows / 874 games).
- **Folds (chronological walk-forward):** fold 1 train 2023-24 → test 2024-25 (25,256 test rows / 439 games); fold 2 train 2023-24 + 2024-25 → test 2025-26 (23,975 / 435). Pooled test **49,231 rows / 874 games**.
- **Baseline (both folds, per look):** pooled logistic MLE `y ~ 1 + logit(p_raw) + line` fitted on training seasons only (`p_raw = nv_over`). Must reproduce pooled test Brier **0.244839**, LL **0.682634**, hit **0.477240** vs mean baseline p **0.474199** (and mean raw closing p 0.492956) as in rounds 560–572.
- **Challenger (per look):** baseline plus the standardized new factor z (training-season mean/sd only), fitted by maximum likelihood on training seasons only. One coefficient per look per fold; no refit on test rows; no clipping, no hyperparameter search. Tiny ridge 1e-6 on non-intercept slopes for numerical stability.
- **Look registration (before any fit):** `look_ledger.check_planned_looks({'nba_team_style_rates_calib_fs_wf_2023_2026': 3})` = existing 0 / planned 3 / remaining 3; `look_count(...)` = 0.

1. **`look1_t_oreb_pct`** — pooled 4-market panel; baseline + `z(t_oreb_pct)`; pooled test ΔBrier vs baseline.
2. **`look2_t_tov_forced`** — pooled 4-market panel; baseline + `z(t_tov_forced)`; pooled test ΔBrier vs baseline.
3. **`look3_t_fta_drawn`** — pooled 4-market panel; baseline + `z(t_fta_drawn)`; pooled test ΔBrier vs baseline.

- **Primary metric:** pooled test-row ΔBrier = mean[(p_chal − y)² − (p_base − y)²] (negative = challenger better) on the 49,231 test rows per look; secondary: paired Δlog-loss.
- **Uncertainty:** game-clustered bootstrap on `gid` (resample games with replacement, 2,000 replicates, seed base `20261273`; per-look RNG seed `20261273 + look_index` → `20261274` / `20261275` / `20261276` for looks 1 / 2 / 3), 95% percentile CI for each look; two-sided bootstrap p `= 2*min((1 + #{Δ*>=0})/(B+1), (1 + #{Δ*<=0})/(B+1))`; Holm adjustment across the 3 looks at α = 0.05.
- **Paper-only shape criterion for a "shape" claim:** a look must have (a) CI excluding 0, (b) Holm-adjusted p < 0.05, (c) the same sign of ΔBrier in both folds, and (d) negative ΔBrier (challenger better).
- **No promotion** regardless of outcome: this is a bookmaker-close-proxy calibration test, not a real-Kalshi or executable-price test. Any positive result is a paper-only lead for a later frozen test against real Kalshi asks on a fresh cohort.
- **Leakage guard:** factor columns must be strictly-prior or disclosed CLOSE_KNOWN (these three are strictly prior as-of EWMAs); assert no inf; assert the challenger and baseline are scored on the identical row set per look; assert test-row counts match expected fold sizes; assert model convergence for every fit; sanity-check `|corr(factor, y)| < 0.25`.
- **Verification:** an independent local `verify_round573.py` re-checks counts, fold sizes, factor means/missingness, Brier/log-loss arithmetic from saved predictions, CI/Holm recomputation, ledger rows and leakage guards. All checks must PASS.
- **Off-box compute (CoS-108):** extraction is a light read-only merge (no model fit, no bootstrap) written to `research/model_continuous/round_573/nba_team_style_rates_panel.csv`; the walk-forward fit and bootstrap run on Agent37 via `research/model_researcher/cos108_offload.sh`. No heavy job runs locally.

## Outcome metric expected counts (preflight, outcome-free)

Filled in after the light read-only extraction, before any model fit or outcome metric. See `extract_meta.json`.

- Planned (from the unchanged panel rules of rounds 552/556–572): source main-line rows 73,943 / 1,297 games (seasons 2023-24 24,712; 2024-25 25,256; 2025-26 23,975; markets points 19,347, rebounds 19,146, assists 18,195, threes 17,255); pooled test 49,231 rows / 874 games (fold 1 25,256 / 439; fold 2 23,975 / 435).

## Preflight (outcome-free, after extraction, before any fit or outcome metric)

From `extract_meta.json` (join on `(gid, pid)`, panel 73,943 rows / 1,297 games; 0 rows dropped; join coverage 100% for all three factors, 0.000% missing):

- `t_oreb_pct`: mean 0.247754, sd 0.023538, median 0.247930, min 0.189170, max 0.349050; corr with `p_raw` −0.00656, with `line` +0.01744. By-season mean/sd: 2023-24 0.2423/0.0216, 2024-25 0.2439/0.0203, 2025-26 0.2575/0.0256.
- `t_tov_forced`: mean 13.243194, sd 1.062038, median 13.209986, min 10.209279, max 16.723698; corr with `p_raw` −0.00523, with `line` −0.01257. By-season mean/sd: 2023-24 12.9023/0.9453, 2024-25 13.3468/1.0748, 2025-26 13.4854/1.0729.
- `t_fta_drawn`: mean 21.834784, sd 1.693160, median 21.653000, min 17.964112, max 27.102423; corr with `p_raw` −0.00805, with `line` +0.00871. By-season mean/sd: 2023-24 21.9015/1.8437, 2024-25 21.1955/1.2397, 2025-26 22.4394/1.7084.
- No factor is degenerate (all sd > 0, 0 missing), so no pre-fit correction is needed. Expected baseline reproduction stays Brier 0.244839, LL 0.682634, hit 0.477240 vs mean base p 0.474199 on 49,231 test rows / 874 games.
