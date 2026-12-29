# Round 544 — Pre-registration (written before any outcome metric)

**Date:** 2026-12-26 PT (~4:50 PM PT)
**Work item:** Queue order step 5 (OPEN scout hypotheses / already-settled real-Kalshi legs) plus HARD RULE 2026-12-26 PT option (3)/(2) follow-up. With CURRENT 9 and CURRENT 10 OPEN / WAITING, P1–P6 BLOCKED/DONE (P1 locked, not picked), Nov 29 holdout at 0 qualifying held-out OOS, round 450 CBB sealed, and **no post-Dec-25 settled real-Kalshi data on disk** (`forward_tracker/results.jsonl` mtime 2026-12-26 02:05 PT ends `26DEC25`; `chalk_capture/data/settled.jsonl` mtime 2026-12-26 06:20 PT max date code `26DEC25`; `quote_time_log` Dec 26 snapshots are pregame only), this round scores a **fresh, un-scored residual settled real-Kalshi slice** in `quote_time_log` and runs an outcome-free served-model line-responsiveness audit.

New sample id: **`qtl_residual_post_dec18_exposed_2026`** (3 planned outcome looks; ledger capacity checked before outcomes: existing 0, planned 3, remaining 3).

## Queue assignment check (before scoring)

- CURRENT 9 stays **OPEN / WAITING** — no unioned historical-tier ledger exists in `data/`, `scripts/` or `research/codex_manager/` (same check as rounds 536–543).
- CURRENT 10 stays **OPEN / WAITING** — no newly established eligible live-clock capture; the daily reliability refresh already exists and no new timed-ask source was established.
- CURRENT 4 / 5 / 6 / 8 / 13 / 14 / 15 / 19 and P1–P6 are DONE, BLOCKED or time-gated. P1 is locked BLOCKED and was **not** picked.
- November 29 holdout: **0 qualifying held-out OOS**. Round 450 CBB capture stays sealed (not opened).
- **Prospective post-Dec-23 shadow validation is NOT newly scoreable this round:** no Dec 26 PT settlement exists on disk (`results.jsonl` ends `26DEC25`; `chalk_capture` settled max date code `26DEC25`). Dec 25 was already scored by rounds 532, 534, 539; Dec 24 by round 540.
- **OPEN Scout #225 (CBB underdog cushion × prequote main-spread size) remains not scoreable:** the scout's own rule needs a bookmaker prequote main spread, and no authenticated prequote bookmaker main-spread source matched to a settled exact-side Kalshi cohort with remaining family capacity was established (same as round 488). The residual NCAAB spread slice below has only 43 legs (too small for the scout's n≥1,000 kill-rule design) and quote_time_log's `main_line_rank` is a Kalshi main line, not the bookmaker prequote main spread. No Scout #225 look is registered here.
- **Fresh residual slice found (0 prior exposure):** `quote_time_log` has settled real-Kalshi tickers with non-null served `model_p` on `game_date_pt >= 2026-12-18` that are **not** in `research/forward_tracker/log.jsonl` (0 overlap; that log covers MR-60 Dec 3–18 and rounds 494–510, 512, 521, 532), **not** in `round_534/events_testA.csv` or `legs_testB.csv`, **not** in `round_539/legs.csv`, and **not** in `round_540/legs_dec24.csv`. All 1,370 residual settled tickers settle in `research/strategy_lab/chalk_capture/data/settled.jsonl` (0 in `results.jsonl`); this chalk-only residual was not part of round 534's universe (round 534 joined quote_time_log to `results.jsonl`) or the forward-tracker shadow rounds.
- `research/model_continuous/round_544/` had no earlier PREREG / REPORT / script work; nothing was left to finish.

## Disclosure: no outcomes looked at before this preregistration

Metadata exploration printed only: ticker strings, `game_date_pt`, `sport`, `market_type`, `series`, `model_source`, `line`, `ask`, `bid`, `minutes_to_tip`, `proj_minutes`, and membership in settlement files (ticker sets). **No settlement outcome (`yes`/`no`), hit rate, Brier, log loss, or ROI was computed or printed before this file was written.** The outcome values were present in the settlement files used for the membership check; the registered looks and metrics below are fixed independently, but the round author had file access to the outcomes. Treat the slice score as an **exposed real-Kalshi diagnostic, not held-out OOS**.

## Cohort definition (read-only; no live DB/API, no writes outside this round folder)

1. **Source quotes:** `research/model_continuous/quote_time_log/log/snap_*.parquet` (all snapshots on disk at preregistration, 535 files, first `20261203T0610Z`, last `20261227T0000Z`).
2. **Residual settled tickers:** unique `quote_time_log` tickers with `game_date_pt >= 2026-12-18` and at least one non-null served `model_p` row; must be present with `status == 'finalized'` and `result in {'yes','no'}` in `research/strategy_lab/chalk_capture/data/settled.jsonl` or `research/forward_tracker/results.jsonl`; must **not** be in the prior scored universe (`forward_tracker/log.jsonl` tickers; `round_534/events_testA.csv`; `round_534/legs_testB.csv`; `round_539/legs.csv`; `round_540/legs_dec24.csv`).
   - Metadata result: **1,370 tickers / 91 games (`game_key`) / 4 PT dates** (2026-12-18, 2026-12-21, 2026-12-22, 2026-12-23).
   - By sport × market: NBA props 1,130 (assists 330, points 175, rebounds 237, threes 388); NCAAB game lines 153 (moneyline 28, spread 43, total 82); NHL points 71; NFL game lines 16 (spread 9, total 7).
   - By date: Dec 18 — 257 (NBA 219, NCAAB 14, NHL 24); Dec 21 — 383 (NBA 242, NCAAB 78, NFL 16, NHL 47); Dec 22 — 59 (NBA 35, NCAAB 24); Dec 23 — 671 (NBA 634, NCAAB 37).
   - Served model sources: `nba-p0-cv-selected|v3_glm` 718; `nba-p0-cv-selected|v3_glm_empirical` 412; `ncaab_shadow:cbb_track_travel_v1_2026-11-30` 153; `nhl-p0-cv-selected|v3_glm` 71; `game_model:v2-games-frozen:nfl:spreads:elo` 9; `game_model:v2-games-frozen:nfl:totals:elo` 7.
3. **Canonical quote row per ticker (predeclared quote_time_log rule, one YES side per contract):** `side == 'yes'`, `pregame == True`, `ask_valid == True`, finite numeric `ask` and `model_p`, `5 <= minutes_to_tip <= 240`; choose the snapshot with the smallest `|minutes_to_tip − 30|`, ties broken by later `snapshot_ts_utc`. All 1,370 tickers have exactly one qualifying row (0 excluded for missing near-tip quote).
4. **Outcome:** `y = 1` if the settled `result == 'yes'`, else `0`. `model_p` is the served YES probability (capped at `[0.01, 0.99]` by the serve cap, unchanged); `ask` is the YES ask of the chosen snapshot (real Kalshi quote, before fee).
5. **Fee functions:** exact Kalshi taker fee `ceil(0.07 * ask * (1 − ask) * 100) / 100` and continuous counterpart from `engine/shadow_fixes.py` (`kalshi_taker_fee_ceil`, `kalshi_taker_fee_continuous`), unchanged, read-only.

## Registered looks (3; Holm; positive Δ = served model WORSE than ask; exposed)

Registered under `qtl_residual_post_dec18_exposed_2026` in `research/model_continuous/LOOK_LEDGER.jsonl` (round 544):

1. `residual_all_model_minus_ask_brier` — pooled n = 1,370 canonical YES legs: mean over legs of `(model_p − y)^2 − (ask − y)^2`.
2. `residual_all_model_minus_ask_logloss` — pooled n = 1,370 canonical YES legs: mean over legs of `logloss(model_p) − logloss(ask)` with probabilities clipped to `[1e-6, 1−1e-6]`.
3. `residual_nba_props_model_minus_ask_brier` — NBA player-props subset (n = 1,130, 4 markets): mean over legs of `(model_p − y)^2 − (ask − y)^2`.

Inference: 2,000-draw **game-cluster** (`game_key`) percentile bootstrap 95% CI, seed 2026544; normal-approximation two-sided raw p from bootstrap SD; Holm step-down across the 3 looks. **Not registered (descriptive only):** Brier/log loss of model, ask and constant-0.5 baseline; mean model vs mean ask vs hit rate; ROI at ask+fee; NCAAB and NHL and NFL subsets; per-market and per-date breakdown; reliability by ask bucket; model-vs-ask Brier for the old flat NFL serve; and the served-model line-responsiveness audit below.

## Outcome-free served-model audit (descriptive, no looks)

Across all 535 `quote_time_log` snapshots, for every `side == 'yes'` row with non-null `model_p`:
- By `(sport, market_type, model_source)`: row count, first/last snapshot, `model_p` min/max, share of rows with `|model_p − ask| > 0.20` where `ask` is present.
- Within-ladder line slopes: for every `(snapshot_id, event_ticker, team-side key)` group with ≥3 distinct lines and ≥3 rows, fit OLS slope of `model_p` on `line` and of `ask` on `line` for NCAAB spread/total and NFL spread/total; report median model vs ask slopes and ladder probability span. For NFL, report the old `v2-games-frozen` source and the new `alt_dist-v1` sources separately (confirming round 540's flat-to-responsive boundary).
- Net-lock scan: share of snapshot-ticker pairs with `yes_ask + no_ask < 1.00` and with fee-adjusted `< 1.00` (hidden-lock / negative-arb check).

## Decision rule and counts

- **No promotion, no production change, no model edit regardless of sign.** No bets, orders, RFQs, spending, Firecrawl, live-database writes, or changes outside this round folder, the queue status line, the look ledger, and the backlog append.
- Append one idea lead to `research/codex_buckwild_2026-11-17/BLAINE_IDEA_BACKLOG.md` (append only) on the residual slice result and the served-model audit.
- **Expected counts:** `exposed_n = 1,370` canonical YES legs / contracts (91 games, 4 dates); `prospective_n = 0`; `held-out OOS = 0`; `clock snapshots = 0`; **0 promotions**.
- Files: `PREREG.md`, `score_round544.py`, `result.json`, `legs_residual.csv`, `verify_round544.py`, `verification.json`, `REPORT.md`.
