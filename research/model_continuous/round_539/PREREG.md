# Round 539 — Pre-registration (written before scoring any outcome direction)

**Date:** 2026-12-26 PT
**Work item:** Queue-top HARD RULE 2026-12-26 PT option (3) — **prospective post-Dec-23 real-ask shadow validation** of the frozen `engine/shadow_fixes.py` rules on the **residual settled 2026-12-25 PT real-Kalshi slice** from `quote_time_log` snapshots + `chalk_capture` settlements, excluding every ticker already scored by rounds 532 and 534. New sample id **`shadow_fixes_post_dec25_residual_2026`** (3 planned looks; capacity checked: existing 0, planned 3, remaining 3).

## Queue assignment check (before scoring)

- CURRENT 9 stays **OPEN / WAITING** — no unioned historical-tier ledger exists in `data/`, `scripts/` or `research/codex_manager/` (same check as rounds 536–538; nothing new on disk).
- CURRENT 10 stays **OPEN / WAITING** — no newly established eligible live-clock capture; `research/model_continuous/live_clock_2026-11-29/output.json` stays `blocked_no_eligible_join` (n=0); the last reliability refresh on disk is `reliability_2026-11-29/2026-12-18_REFRESH.md`.
- CURRENT 4 / 5 / 6 / 8 / 13 / 14 / 15 / 19 and P1–P6 are DONE, BLOCKED or time-gated. P1 is locked BLOCKED and was **not** picked.
- November 29 holdout: **0 qualifying held-out OOS**. Round 450 CBB capture stays sealed (not opened).
- **Prospective Dec 26 PT shadow validation is NOT newly scoreable:** `research/forward_tracker/results.jsonl` (mtime 2026-12-26 02:05 PT) still ends at `26DEC25` and has **0** `26DEC26` tickers; no Dec 26 PT game has settled at pre-registration time.
- **Option (3) is newly scoreable on the residual Dec 25 quote-log slice.** Round 532 scored the **741 settled `26DEC25` forward-tracker tickers** (725 joinable pre-tip legs, all NBA); round 534 scored its quote-shock/Test-B ticker set (566 tickers, `round_534/events_testA.csv` + `legs_testB.csv`). `research/model_continuous/quote_time_log/log/snap_*.parquet` (525 snapshots, through 2026-12-26 19:00Z) records pre-tip `ask` and served `model_p` for **1,576 tickers on `game_date_pt == 2026-12-25`**, and `research/strategy_lab/chalk_capture/data/settled.jsonl` finalizes **1,344** `26DEC25` tickers. After joining valid pre-tip quote rows to settled outcomes and excluding **every ticker** in the forward-tracker `26DEC25` set (all 741, so the 725 r532 legs are excluded with margin) and **every ticker** in the r534 event/leg files, **537 ticker-sides / 269 tickers / 8 games remain and have never been scored by any `model_continuous` round** (0 by-construction overlap with MR-60 Dec 3–18, rounds 510/512/521 Dec 19–23, round 532 Dec 25, round 534 Dec 19–25). This round scores that residual slice.
- Under the 2026-12-26 HARD RULE, rounds 531/533/535 completed GBDT residual tests, rounds 536/537/538 completed the NBA/NFL/NHL discrete count decompositions (all null), and round 534 completed the microstructure quote-shock test; the remaining live option that has new, unscored real-Kalshi quotes is this residual Dec 25 real-ask shadow slice.
- `research/model_continuous/round_539/` had no earlier PREREG / REPORT / script work (only the prompt/log metadata files); nothing was left to finish.

## Hypothesis and strongest counterargument

MR-60 (Dec 3–18, n=20,665), round 510 (Dec 19/21/22, n=5,239), round 521 (Dec 23, n=2,116) and round 532 (Dec 25 forward-tracker, n=725) all found the shadow calibration fixes do not hold a stable real-ask edge: FBQ-188/202 and GH-010 CIs span zero on the last fresh slices, ROI is negative, FBQ-191 flipped sign in round 521, FBQ-029 NBA harm replicated, and GH-008 gates few/no legs. This round asks whether the same frozen rules replicate on the **residual Dec 25 real-ask legs never scored by rounds 532 or 534**, with **zero refit** and **no new thresholds**.

**Strongest counterargument (decisive for interpretation):** these legs already settled on **2026-12-25 PT**, before this preregistration was written on 2026-12-26 PT, so this is an **exposed real-Kalshi diagnostic**, not held-out OOS (`prospective_n = 0`, `held-out OOS = 0`). The slice is **one PT date**, **8 games** (5 NBA + 3 NFL), and it is **not a random sample**: it is the residual left after the forward tracker's own leg selection, so most legs sit in the tails (`model_p <= 0.50`: 269; `0.50 < p <= 0.80`: 177; `0.90 < p <= 0.95`: 1; `0.95 < p < 1.00`: 90; `0.80 < p <= 0.90`: 0) and the NFL rows are game lines (spread 86 / total 84) with no player props. Both sides of a ticker are recorded as separate quote rows (269 YES / 268 NO), so the effective number of independent outcomes is about half the leg count and game-cluster CIs are wide. Quotes are snapshot `ask` values with fee proxies, not fills. ROI has been negative for every fix on all prior slices, so a positive replication would still be stability of a shadow calibration/risk filter, **not a real-ask edge**.

## Data and cohort (read-only; no live DB/API, no writes outside this round folder)

1. `research/model_continuous/quote_time_log/log/snap_*.parquet` (525 snapshots): keep rows with `game_date_pt == 2026-12-25`, `pregame == True`, `ask_valid == True`, `side in {yes, no}`, `minutes_to_tip > 0`, finite numeric `ask` and `model_p` with `0 < ask < 1`, `0 < model_p < 1`. `ask` is the side-specific ask and `model_p` the side-specific served model probability (verified: `model_p(no) = 1 - yes_p_raw`). Keep the **last snapshot by `snapshot_ts_utc` per `(ticker, side)`** = the pre-tip recorded quote.
2. `research/strategy_lab/chalk_capture/data/settled.jsonl`: keep records with ticker date code `26DEC25`, `status == 'finalized'`, `result in {'yes','no'}`; map `ticker -> y = 1(settled side == quoted side)`.
3. **Ticker exclusions (prior exposure):** drop any ticker present in `research/forward_tracker/results.jsonl` with date code `26DEC25` (all 741 tickers, covering every r532 leg) and any ticker present in `research/model_continuous/round_534/events_testA.csv` or `round_534/legs_testB.csv` (566 tickers). Earlier scored panels (MR-60 Dec 3–18; rounds 510/512/521 Dec 19–23; chalk rounds 494–509 Dec 2–17) are excluded by date code construction.
4. Frozen historical GH-008 gate fit: `research/freebuff_runs/fs_nba_base.parquet` (2023-24..2025-26 only), exactly as MR-60 / rounds 510/521/532. Zero refit on Dec 2026.
5. `engine/shadow_fixes.py` (unchanged since MR-60 commit `fdf0371c4`); exact fee functions `kalshi_taker_fee_ceil` / `kalshi_taker_fee_continuous`.

**Metadata-only preflight (no outcome direction opened):** 537 eligible ticker-sides / 269 tickers / 8 games / 1 PT date. NBA 367 sides (5 games: assists 96, points 58, rebounds 82, threes 131), NFL 170 sides (3 games: spread 86, total 84). Side split 269 YES / 268 NO. `minutes_to_tip` min 3.69 / median 25.02 / max 294.51; ask range 0.02–0.99; `model_p` range 0.01–0.99. Model-p band counts are given in the counterargument above.

## Frozen contrasts and metrics (identical to MR-60 / rounds 510, 521, 532; no refit, no new thresholds)

- **GH-008** NBA ast/reb Venn-Abers conformal gate fit on pre-2026-27 `fs_nba_base.parquet`; bands `p >= 0.95`, `0.90 <= p < 0.95`, overall; unfiltered vs gated (ceil and continuous fee modes); pooled ast+reb headline.
- **GH-010** NCAAB zero-refit calibration transfer (`p >= 0.80`, `p >= 0.90`, all) — expected 0 rows (no NCAAB on this slice); reported as untestable, not registered.
- **FBQ-188 / FBQ-202** prior-fit transfer 80–99%: NCAAB, NBA, NHL, pooled.
- **FBQ-191** +5pp inverse adverse-selection veto: kept vs vetoed, pooled and by sport.
- **FBQ-029** static per-sport shadow calibration vs live `model_p`.
- **FBQ-048** date-latent copula (`K=5, 10`) vs independence on `model_p >= 0.90` pseudo-tickets (expected small/zero: 1 date, 8 games).
- **FBQ-190** NBA same-player pts+tpm main-line OO/UU empirical lift.
- **FBQ-197** Venn-Abers width q80 fallback on NBA `p >= 0.80` (cross-book dispersion absent).
- Blocked items unchanged (FBQ-092/106/107/112/128/134/159/196).

Metrics exactly as MR-60 / round 532: hit, mean ask, ROI (Kalshi ceil fee and continuous fee), mean PnL, Brier/log loss, game-cluster and date-cluster 2,000-draw bootstrap 95% CIs (seed 20261222).

## Pre-registered looks (3; Holm step-down; positive ΔBrier = shadow worse than live model_p)

1. `fbq188_pooled_p080_099_dBrier_vs_model` — all sports pooled, `0.80 <= model_p <= 0.99`, FBQ-188/202 prior-fit transfer shadow probability vs live `model_p`; ΔBrier = mean[(p_shadow − y)^2 − (p_model − y)^2]; expected n = 91.
2. `fbq029_nba_all_dBrier_vs_model` — all NBA legs (any `model_p`), FBQ-029 static shadow calibration vs live `model_p`; expected n = 367.
3. `gh008_astreb_p095_100_dBrier_vs_model` — NBA assists + rebounds pooled, `model_p >= 0.95` band (the only high-confidence ast+reb band with rows on this slice), GH-008 zero-refit gate Venn-Abers probability vs live `model_p`; expected n = 42.

Inference: 2,000-draw **game-cluster (`game_id`) bootstrap** 95% percentile CI for mean ΔBrier; raw two-sided p = normal approximation from bootstrap SD; Holm adjustment across the 3 looks. Date-cluster CIs are null (1 date). Register the 3 looks under `shadow_fixes_post_dec25_residual_2026` in `research/model_continuous/LOOK_LEDGER.jsonl` (round 539).

## Decision rule and counts

- **No promotion, no production change, no model edit regardless of sign.** No bets, orders, RFQs, spending, Firecrawl, live-database writes, or changes outside this round folder, the queue status line, the look ledger, and the backlog append.
- **Expected counts:** `exposed_n = 537` ticker-sides (269 tickers, 8 games, 1 date); `prospective_n = 0`; `held-out OOS = 0`; **0 promotions**.
- Files: `PREREG.md`, `score_round539.py`, `result.json`, `verify_round539.py`, `verification.json`, `REPORT.md`.
