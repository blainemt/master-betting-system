# Round 533 report — full-season multi-season walk-forward NBA non-linear LightGBM residual challenger vs calibrated closing-market logit baseline

**Date:** 2026-12-26 PT
**Work item:** Priority queue (a) / queue-top HARD RULE 2026-12-26 PT option (1) — non-linear GBDT residual test on the multi-season NBA player-props panel (`research/freebuff_runs/fs_nba_base.parquet`; bookmaker-close no-vig proxy), all 4 markets (points / rebounds / assists / threes), walk-forward train 2023-24 → test 2024-25 and train 2023-24..24-25 → test 2025-26.
**Status:** PARTIAL — **49,231 bookmaker-close test rows / 874 games** scored; **0 real-Kalshi comparisons, 0 promotions**.

## Strongest counterargument to this result (lead)

This does **not** test Kalshi. The comparator is the vig-free **bookmaker closing consensus** (`nv_over`), not a Kalshi ask. The panel (2023-24..2025-26) is also already-exposed historical data used by prior Freebuff studies (`fs_nba_eval.py`, `xres025/xres026/xres030/fbq166`) and by the GH-008 gate fit, so this is an exposed diagnostic, not fresh held-out evidence. The challenger is also only **one** fixed LightGBM specification on 78 features: a worse Brier by +0.00074 says this specification overfits/noise-fits beyond a 2-feature market logit, not that no non-linear NBA model can beat a closing line. Finally, the early-stopping inner validation chose few trees (27–93 across folds), so the challenger could be both underfit and overfit in the wrong places. The honest takeaway is narrow: **for these 78 prior/pregame features on this NBA panel, the non-linear GBDT adds no information beyond the closing market line; it is significantly worse than a simple calibrated 2-feature market logit.**

## Queue assignment check

- CURRENT 9 stays **OPEN / WAITING** (no unioned historical-tier ledger exists in `data/` or `scripts/`).
- CURRENT 10 stays **OPEN / WAITING** (no newly established eligible live-clock capture; the daily reliability refresh already exists and no new timed ask source was found).
- CURRENT 4 / 5 / 6 / 8 / 13 / 14 / 15 / 19 and P1–P6 are DONE, BLOCKED or time-gated. P1 is locked BLOCKED and was **not** picked.
- **Prospective post-Dec-23 real-ask shadow validation is NOT newly scoreable this round.** `research/forward_tracker/results.jsonl` (mtime 2026-12-26 02:05 PT) still ends at settled tickers for 2026-12-25 PT; round 532 already scored that single Dec 25 PT slice. No Dec 26 PT game has settled yet, and rescoring Dec 19–25 is forbidden by the 2026-12-22 HARD RULE.
- November 29 holdout: **0 qualifying held-out OOS**. Round 450 CBB capture stays sealed.
- `research/model_continuous/round_533/` had no earlier PREREG / REPORT / script work (only prompt/log metadata); nothing was left to finish.

## What was tried

Per [PREREG.md](PREREG.md) (written before any outcome metric) and [PREREG_CORRECTION.md](PREREG_CORRECTION.md) (audit-threshold correction, written before any model fit):

- **Panel:** `fs_nba_base.parquet` — **73,943 rows**, 1,297 games, seasons 2023-24 (24,712 rows), 2024-25 (25,256), 2025-26 (23,975); markets points 19,347 / rebounds 19,146 / assists 18,195 / threes 17,255; one row per `(gid, pid, market, stat)`, half-integer main lines, zero missing `y`/`nv_over`/`line`.
- **Outcome** `y = over = 1(actual > line)`; **market comparator** `market_p = nv_over` (bookmaker closing no-vig consensus).
- **Folds (strictly chronological):** train 2023-24 → test 2024-25; train 2023-24 + 2024-25 → test 2025-26. Game (`gid`) sets are disjoint across folds.
- **Baseline (calibrated market logit):** unpenalized logistic regression `y ~ 1 + logit(nv_over) + line`, fitted per market on all training-season rows.
- **Challenger:** LightGBM binary classifier on **78 fixed features** (8 pregame market, 41 strictly-prior player-summary rates, 25 pregame/context traits + 4 archetype dummies); fixed hyperparameters (`num_leaves=15`, lr 0.03, 2000 max trees, early stopping 50 on a time-based last-20%-of-dates inner validation inside the most recent training season, then refit on all training seasons at the chosen iteration). Current-game/outcome columns (`actual`, `over`, `min`, `pts/reb/ast/tpm`, all `hit_*` outcomes, `starter_pf`, `posg_pf`, etc.) were excluded.
- **Leakage audit (mechanical, pre-fit):** flags empty; max |correlation| with current-game `actual` = **0.844** (`line`), with current-game `min` = **0.613** (`min_mean`), with `over` = **0.138** (`m_logit`). The first audit pass stopped before fitting because its >0.50 exact-match threshold misfired on binary/saturated features; the corrected rule (>0.95 |r|; >0.95 exact match for binary outcomes; >0.99 exact match for continuous `actual`/`min`) was written first in `PREREG_CORRECTION.md` and changed no feature. Original pass kept in `leakage_audit_pre.json`.
- **3 pre-registered looks** (family size 3, Holm), ΔBrier = mean[(p_challenger−y)² − (p_baseline−y)²]; negative = challenger better: pooled all 4 markets; scoring markets (points+threes); non-scoring markets (rebounds+assists). 2,000-draw game-cluster bootstrap (seed 20261236).
- Look ledger: 3 looks registered under `nba_gbdt_nonlinear_residual_fs_wf_2023_2026` (`existing 0, planned 3`).

## Results (exposed, bookmaker-close proxy; 49,231 test rows / 874 games; 2 folds)

All numbers below are round-533 results verified by `verify_round533.py` (**85/85 checks PASS**, `verification.json`). Positive ΔBrier = challenger **worse** than the calibrated market-logit baseline.

| Pre-registered look | n rows | games | y mean | market p mean | raw market Brier | baseline Brier | challenger Brier | ΔBrier vs baseline [95% game-cluster CI] | raw p | Holm p |
|---|---:|---:|---:|---:|---:|---:|---:|---|---:|---:|
| Pooled all 4 markets | 49,231 | 874 | 0.477240 | 0.492956 | 0.245054 | 0.244938 | 0.245683 | **+0.00074416 [+0.00042613, +0.00106625]** | 4.55e-06 | **1.36e-05** |
| Scoring markets (points+threes) | 24,464 | 874 | 0.472981 | 0.491285 | 0.244474 | 0.244257 | 0.244990 | **+0.00073317 [+0.00030097, +0.00116017]** | 0.000816 | **0.00163** |
| Non-scoring (rebounds+assists) | 24,767 | 872 | 0.481447 | 0.494607 | 0.245628 | 0.245612 | 0.246367 | **+0.00075502 [+0.00029071, +0.00120447]** | 0.00125 | **0.00163** |

Pooled log loss: raw market 0.683086, baseline 0.682832, challenger 0.684419 (challenger also worse on log loss). The raw no-vig closing market line itself beats the challenger on Brier in every one of the 4 markets.

**Descriptive per-market pooled results (not separate registered looks):**

| Market | n test rows | games | raw Brier | baseline Brier | challenger Brier | ΔBrier [95% CI] | fold ΔBrier (2024-25 / 2025-26) |
|---|---:|---:|---:|---:|---:|---|---|
| Points | 12,957 | 874 | 0.249274 | 0.249318 | 0.249761 | +0.0004430 [−0.0000426, +0.0009154] | +0.0005286 / +0.0003552 |
| Rebounds | 12,719 | 872 | 0.246452 | 0.246614 | 0.247193 | +0.0005786 [−0.0000751, +0.0012114] | +0.0007033 / +0.0004495 |
| Assists | 12,048 | 872 | 0.244758 | 0.244553 | 0.245494 | +0.0009413 [+0.0002606, +0.0015868] | +0.0011111 / +0.0007551 |
| Threes | 11,507 | 873 | 0.239068 | 0.238558 | 0.239618 | +0.0010599 [+0.0003203, +0.0017904] | +0.0017073 / +0.0003726 |

- The challenger is **worse in all 8 market×fold fits** (all 8 fold ΔBrier positive), and both registered subset looks plus the pooled look are Holm-significant at p ≤ 0.00163 in the harmful direction.
- Chosen early-stopping iterations: points 27 / 81, rebounds 93 / 31, assists 68 / 39, threes 67 / 69.
- **Nothing was promoted; production, blends, floors and models are unchanged.** `engine/shadow_fixes.py`, `engine/alt_ladder.py`, and all live files were untouched. No new idea lead was applied to production.

## Verification and counts

- `verify_round533.py`: **85/85 checks PASS** (panel counts, leakage audit, fold arithmetic, weighted pooled/scoring/non-scoring reconstruction, bootstrap p from SE, Holm recomputation, look-ledger row/effect/CI/n match).
- **Newly scored real-Kalshi comparisons: 0. Exposed real-Kalshi legs: 0. Qualifying November 29 held-out OOS: 0. New clock snapshots in 0 games: 0. Timed live-ask comparisons: 0. Unpriced prospective clock scores: 0. Promotions: 0.**

## What to do next

1. Do **not** rerun this NBA GBDT residual specification on the same panel and feature set; the result is cleanly negative and the look family is now at 3/3 looks.
2. Keep the 3-look cap honest. If non-linear NBA work continues, it needs genuinely new inputs (e.g., true possession/lineup or injury state data) or a different pre-registered model class (discrete count/copula decomposition) with a fresh sample id, and it should still expect a closing-market baseline to be hard to beat.
3. Pivoting per the 2026-12-26 HARD RULE: check `research/forward_tracker/results.jsonl` for a **new multi-date post-Dec-25 settled slice** before doing prospective real-ask shadow validation (do not rescore Dec 19–25). The next useful shadow-validation increment needs 5–7+ PT dates with NBA/NHL prop games and NCAAB rows so bootstrap CIs have power.
4. CURRENT 9 and CURRENT 10 remain OPEN / WAITING; do not burn a round on them until the unioned historical-tier ledger or an eligible live-clock capture exists.

Files: [PREREG.md](PREREG.md), [PREREG_CORRECTION.md](PREREG_CORRECTION.md), [score_round533.py](score_round533.py), [result.json](result.json), [leakage_audit.json](leakage_audit.json), [leakage_audit_pre.json](leakage_audit_pre.json), [folds_parsed.json](folds_parsed.json), [verify_round533.py](verify_round533.py), [verification.json](verification.json), [score.out](score.out), [verify.out](verify.out). Look ledger rows registered under `nba_gbdt_nonlinear_residual_fs_wf_2023_2026` (3 looks, round 533).

VERDICT_SUMMARY: PARTIAL with 3 pre-registered full-season walk-forward NBA player-props LightGBM residual looks scored on 49,231 bookmaker-close test rows / 874 games (seasons 2023-24→2024-25 and 2023-24..24-25→2025-26; bookmaker-close no-vig proxy, not Kalshi asks) and 0 promotions; the challenger is significantly WORSE than the calibrated market-logit baseline in every look — pooled ΔBrier +0.00074416 [+0.00042613, +0.00106625], Holm p 1.36e-05 (raw market Brier 0.245054, baseline 0.244938, challenger 0.245683), scoring markets (points+threes) n=24,464 ΔBrier +0.00073317 [+0.00030097, +0.00116017], Holm p 0.00163, non-scoring markets (rebounds+assists) n=24,767 ΔBrier +0.00075502 [+0.00029071, +0.00120447], Holm p 0.00163, all 8 market×fold fits worse (points +0.0004430, rebounds +0.0005786, assists +0.0009413, threes +0.0010599), leakage audit flags 0 (max |r| with actual 0.844, with minutes 0.613), 0 newly scored real-Kalshi comparisons, 0 exposed real-Kalshi legs, 0 qualifying November 29 held-out OOS comparisons, 0 new clock snapshots in 0 games, 0 timed live-ask comparisons, 0 unpriced prospective clock scores, and 0 models or policies promoted; confidence: high (in the counts, arithmetic and negative panel result for this fixed specification; low in any general claim beyond the bookmaker-close proxy panel)
