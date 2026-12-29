# Round 570 pre-registration — full-season multi-season walk-forward test of bookmaker vig structure (overround, over-side vig skew, book breadth) on NBA closing no-vig main-line prop probabilities

**Written:** 2026-12-27 ~21:25 PT, before the panel extraction and before fitting any model or scoring any outcome metric with these factors.
**Sample id:** `nba_vig_structure_calib_fs_wf_2023_2026` (3 looks, closed)
**Work item:** Queue-top HARD RULE 2026-12-26 PT option (1) / Dec 16 standing order primary (full-season multi-season walk-forward on the multi-season panel) — first additive-logit calibration test of the closing bookmaker **vig structure** channels (`po`, `pu`, `best_po`, `best_pu` were explicitly excluded from round 533's 78-feature GBDT; `overround` and `vig_skew` have never been tested in this loop).

## Queue assignment check (before scoring)

- **CURRENT 9** stays **OPEN / WAITING** — no unioned historical-tier ledger exists in `data/`, `scripts/` or `research/codex_manager/` (checked this round: `ls data/ | grep -i union` empty; no `*union*` artifact).
- **CURRENT 10** stays **OPEN / WAITING** — no eligible live-clock capture; the Nov 29 holdout check stays WAITING with held-out OOS = 0.
- **P1** is locked **BLOCKED** and not picked. **P2** DONE/BLOCKED; **P3–P6** BLOCKED. CURRENT 4/5/6/8/13/14/15/19 are DONE, BLOCKED or time-gated.
- **No fresh settled real-Kalshi per-leg slice is scoreable this round.** At ~21:20 PT on 2026-12-27: `research/forward_tracker/results.jsonl` (mtime 2026-12-26 02:05 PT) ends at ticker date code `26DEC25`; `research/strategy_lab/chalk_capture/data/settled.jsonl` (mtime 2026-12-27 06:43 PT) ends at `26DEC26` (scored by rounds 549/550/554/555); `research/forward_tracker/log.jsonl` (mtime 2026-12-27 17:11 PT) contains `26DEC27` pregame quote rows only, and the Dec 27 PT slate had not settled at round start. Consistent with rounds 566–569, the Dec 27+ outcomes lock (`max_date <= 2026-12-26`) was respected and no Dec 27+ outcome was opened. OPEN Scout leads remain unscoreable this round (#225 lacks an authenticated prequote main-spread source; #397–#400 and the copula-vs-joint-quote leads need a fresh settled real-Kalshi or joint/SGP quote panel not on disk; the round 540 `alt_dist-v1` NFL lead waits for a settled Dec 27+ slice).
- `research/model_continuous/round_570/` had no earlier PREREG / REPORT / script work (only `PROMPT.md`, `freebuff_prompt.txt`, `pid`, `freebuff.log`); nothing was left to finish.

## Hypothesis and prior-exposure disclosure

**Genuinely new market-structure channels (not player factors):** the closing no-vig main-line over probability `nv_over` is built by proportional vig removal from the closing consensus raw over/under probabilities (`nv_over = po / (po + pu)`). Three pregame bookmaker-vig-structure channels have never been tested as additive calibration terms on the closing no-vig consensus in this model_continuous loop:

1. **Total bookmaker vig (`overround = po + pu`).** The raw consensus overround at the closing snapshot (100% coverage, all 3 seasons). Hypothesis (two-sided): when the bookmaker margin is higher, the proportional no-vig probability may be less sharp or systematically shifted; residual over/under calibration may depend on the overround level beyond `logit(nv_over)` and `line`.
2. **Over-side vig skew (`vig_skew = po − nv_over`, probability points).** How much of the raw bookmaker vig sits on the over side relative to the proportional no-vig probability. This is the classic additive-vig / favorite-longshot shading channel that proportional normalization ignores. Hypothesis (two-sided): larger over-side shading predicts over outcomes hit less than the no-vig probability implies (or the reverse).
3. **Book breadth (`nbooks_all`).** Number of bookmakers contributing to the closing consensus snapshot (1–11; 100% coverage). Hypothesis (two-sided): consensus sharpness varies with breadth, so residual calibration error may depend on book count.

- **Lead counterargument (pre-registered):** the comparator is the sharp closing no-vig bookmaker consensus, not a Kalshi ask or executable price; the panel is reused and exposed. Vig level and vig skew are already removed (or are a small part of) the closing no-vig probability, so the expected residual signal is tiny (order 1e-6 to 1e-5 Brier) and a null is the base-rate expectation after 11+ null single-factor/closely-related looks on this panel (rounds 556–569). `nbooks_all` appeared inside round 533's 78-feature GBDT (worse) and inside the different-panel FBQ-643 orthogonalized residual study (no edge). **No promotion in any case.**
- **Prior exposure:** `fs_nba_base.parquet` closing bookmaker-close-proxy panel (73,943 rows / 1,297 games, sha256 `c19cd1c262c41a56a3c8ba1a50432c3805b70bd526dcd621ae429879d9366c07`) was used by rounds 533, 536, 541–548, 552, 556–569. Round 533's fixed 78-feature GBDT explicitly **excluded** `po`, `pu`, `best_po`, `best_pu`; `nbooks_all` and `lead_min` were among its 8 pregame market features. `overround = po + pu` and `vig_skew = po − nv_over` have not been preregistered or scored as additive calibration looks in any prior `research/model_continuous/round_*/PREREG.md` (grep: 0 prior mentions outside this round). **No real-Kalshi ask is used here** — 0 real-Kalshi comparisons, 0 held-out OOS, 0 promotions expected.
- Pre-registration was written after inspecting only schema, row/column counts, per-season non-null rates, and univariate distributions of `po`, `pu`, `best_po`, `best_pu`, `nbooks_all`, `lead_min`, `open_med`, `max_span`, `open_lead`, `has_move`; no outcome-conditioned statistic with the three registered factors was computed before this file. Look capacity checked before outcomes: `look_ledger.look_count('nba_vig_structure_calib_fs_wf_2023_2026')` = **0** (planned 3).

## Data (read-only parquet; byte-identical Agent37 build copy)

`research/runpod_gpu/batch14_build/data/fs_nba_base.parquet` (sha256 `c19cd1c262c41a56a3c8ba1a50432c3805b70bd526dcd621ae429879d9366c07`; 73,943 main-line rows / 1,297 games; seasons 2023-24 24,712 / 2024-25 25,256 / 2025-26 23,975; markets points 19,347, rebounds 19,146, assists 18,195, threes 17,255). Row rules exactly as rounds 552/556–569: drop rows missing `line`, `nv_over` or `actual`; keep `0 < nv_over < 1`; drop integer-line ties; `y = over = 1(actual > line)`; assert unique `(gid, pid, market)`; assert `gid` maps to exactly one season; assert `nv_over == po/(po+pu)` within 1e-6 on every row (the three factors are pregame market-structure columns only, never outcome/target columns). Extraction (`extract_570.py`) is light read-only and writes only `research/model_continuous/round_570/nba_vig_structure_panel.csv` + `extract_meta.json`; all fitting, bootstrapping and prediction export run **off-box on Agent37** (CoS-108).

## Fixed folds (strictly chronological; no test outcome enters any fit or standardization)

- Fold 1: train `2023-24` → test `2024-25` (25,256 test rows / 439 games)
- Fold 2: train `2023-24` + `2024-25` → test `2025-26` (23,975 / 435)
- Pooled test: **49,231 rows / 874 games**.

## Models (fitted off-box per fold on training seasons only)

- **Baseline (pooled closing-market logit):** unpenalized logistic MLE `y ~ 1 + logit(nv_over) + line`, tiny numerical ridge 1e-6 on slopes only — exactly the rounds 560–569 baseline (must reproduce pooled test Brier 0.244839, LL 0.682634, hit 0.477240 vs mean baseline p 0.474199).
- **Challenger (per look):** baseline plus the training-standardized factor `z = (x − mu_train) / sd_train` (training-season mean/sd only; missing factor → z = 0, counts reported), fitted by maximum likelihood on training seasons only. One coefficient per look per fold; no refit on test rows; no clipping, no hyperparameter search; tiny ridge 1e-6 on slopes.
- **Primary metric:** paired test-row Brier difference `ΔBrier = Brier(challenger) − Brier(baseline)` on `y = over` for that look's test rows. **Negative = challenger better.**
- **Secondary:** paired Δlog-loss; per-fold ΔBrier sign; training coefficient sign/magnitude; descriptive factor tercile realized over rates on test rows (not a registered look).

## Registered looks (3; sample id `nba_vig_structure_calib_fs_wf_2023_2026`, 3 looks, closed)

1. **`look1_overround`** — pooled 4-market panel; baseline + `z(overround = po + pu)`; pooled test ΔBrier vs baseline.
2. **`look2_vig_skew`** — pooled 4-market panel; baseline + `z(vig_skew = po − nv_over)`; pooled test ΔBrier vs baseline.
3. **`look3_book_breadth`** — pooled 4-market panel; baseline + `z(nbooks_all)`; pooled test ΔBrier vs baseline.

- **Uncertainty:** game-clustered bootstrap on `gid` (resample games with replacement, 2,000 replicates, seed `20261270` + look index 1/2/3 → 20261271/20261272/20261273), 95% percentile CI for each look; two-sided bootstrap p `= 2*min((1 + #{Δ*>=0})/(B+1), (1 + #{Δ*<=0})/(B+1))`; Holm adjustment across the 3 looks at α = 0.05.
- **Paper-only shape criterion for a "shape" claim:** a look must have (a) CI excluding 0, (b) Holm-adjusted p < 0.05, (c) the same sign of ΔBrier in both folds, and (d) negative ΔBrier (challenger better).
- **No promotion** regardless of outcome: this is a bookmaker-close-proxy calibration test, not a real-Kalshi or executable-price test.
- **Leakage guards (mandatory assert in the worker):** the panel CSV contains only identifiers, `line`, `p_raw = nv_over`, `y`, and the pregame market-structure columns; `nv_over == po/(po+pu)` asserted within 1e-6; `|corr(factor, y)| < 0.25`; train/test `gid` sets disjoint in every fold; identical row sets for baseline and challenger per look; all fits converged (`max |grad| < 1e-4`: calibrated Newton–Raphson MLE); predictions finite and strictly in (0,1).
- **Verification:** an independent local `verify_round570.py` re-checks counts, fold sizes, factor distributions, Brier/log-loss arithmetic from saved test predictions, CI/raw-p and Holm recomputation, ledger rows, and leakage guards. All checks must PASS.
- **Off-box compute (CoS-108):** extraction is a light read-only read of the 23 MB parquet written to `round_570/nba_vig_structure_panel.csv`; the walk-forward fit and bootstrap run on Agent37 via `research/model_researcher/cos108_offload.sh` (`--input round_570/nba_vig_structure_panel.csv`, 1 shard, memory 8 GB, timeout 1800 s). No heavy job runs locally.

## Outcome metric expected counts (outcome-free)

Appended ~21:33 PT after the light read-only extraction, before any model fit or outcome metric. See `extract_meta.json` and `extract_570.log`. The pre-fit definition corrections are in `PREREG_CORRECTION.md`.

- Source: `fs_nba_base.parquet` sha256 `c19cd1c2…` matches; raw rows 73,943, 0 dropped for missing, 0 integer-line ties; **73,943 rows / 1,297 games**; seasons 2023-24 24,712 / 2024-25 25,256 / 2025-26 23,975 (games 423 / 439 / 435); markets assists 18,195, points 19,347, rebounds 19,146, threes 17,255; test **49,231 rows / 874 games** across the 2 folds (fold 1 2024-25 25,256 / 439 games; fold 2 2025-26 23,975 / 435).
- `nv_over` vs `po/(po+pu)`: max abs diff 0.00233, p99 1.4e-4, mean abs 2.7e-5 (marginal medians vs per-book no-vig median) — guard relaxed to <0.01 in `PREREG_CORRECTION.md`.
- `overround = po + pu`: 100.000% coverage every season; min 1.03748, median 1.06816, max 1.11847, sd 0.003457, mean 1.06853 (season means 1.06894 / 1.06841 / 1.06824); corr with `p_raw` +0.0196, with `line` −0.2025.
- `vig_skew = (po − nv_over)/(overround − 1) − nv_over` (amended, see `PREREG_CORRECTION.md`): 100.000% coverage; min −0.009647, median 1.13e-5, max +0.021963, sd 0.000652, mean 8.64e-5; corr with `p_raw` −0.0789, with `line` +0.0580. Original raw gap `po − nv_over` corr with `p_raw` +0.9301 (descriptive only, `vig_raw_gap`).
- `nbooks_all`: 100.000% coverage; min 1, median 6, max 11, sd 2.586, mean 5.822; value counts 1:6,356; 2:5,497; 3:4,451; 4:4,951; 5:6,144; 6:9,867; 7:19,523; 8:7,894; 9:2,995; 10:5,631; 11:634; corr with `p_raw` +0.0183, with `line` +0.3902.
- Descriptive columns (not registered looks): `best_po` / `best_pu` 100% coverage; `lead_min` 100% coverage, min 4.33, median 9.37, max 1084.38; `open_med` 100% coverage; `has_move` mean 2.99% (line-movement open tape covers only ~3% of rows, so not a registered look).
- Pooled tercile cuts (descriptive reference): overround 1.06721 / 1.06924; vig_skew −7.12e-5 / +2.20e-4; nbooks_all 5 / 7.
