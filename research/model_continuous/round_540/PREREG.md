# Round 540 — Pre-registration (written before scoring any outcome arithmetic)

**Date:** 2026-12-26 PT (~12:40 PM PT)
**Work item:** Queue-top HARD RULE 2026-12-26 PT — with all prospective post-Dec-23 shadow increments either already scored (Dec 25: rounds 532, 534, 539) or not yet settled (Dec 26), this round scores the only **fresh settled post-Dec-23 real-Kalshi slice on disk** — the **2026-12-24 PT NFL HOU@PHI game** from `quote_time_log` + `chalk_capture` settlements — and audits the served NFL alt-rung `model_p` line-responsiveness that the slice exposes. New sample id **`nfl_dec24_flat_alt_model_exposed_2026`** (2 planned outcome looks; capacity checked: existing 0, planned 2, remaining 1).

## Queue assignment check (before scoring)

- CURRENT 9 stays **OPEN / WAITING** — no unioned historical-tier ledger exists in `data/`, `scripts/` or `research/codex_manager/` (same check as rounds 536–539).
- CURRENT 10 stays **OPEN / WAITING** — no newly established eligible live-clock capture; `research/model_continuous/live_clock_2026-11-29/output.json` stays `blocked_no_eligible_join`; last reliability refresh on disk is `reliability_2026-11-29/2026-12-18_REFRESH.md`.
- CURRENT 4 / 5 / 6 / 8 / 13 / 14 / 15 / 19 and P1–P6 are DONE, BLOCKED or time-gated. P1 is locked BLOCKED and was **not** picked.
- November 29 holdout: **0 qualifying held-out OOS**. Round 450 CBB capture stays sealed (not opened).
- **Prospective Dec 26 PT shadow validation is NOT yet scoreable:** `research/forward_tracker/results.jsonl` (mtime 2026-12-26 02:05 PT) still ends at `26DEC25` with **0** `26DEC26` tickers; no Dec 26 PT game has tipped or settled at pre-registration time (`chalk_capture/data/settled.jsonl` max date code is 26DEC25; Dec 26 quote snapshots are pregame only).
- **Shadow-fix looks (option 3 freeze) cannot be scored on the fresh Dec 24 slice:** all 32 settled Dec 24 contracts are NFL game lines with served `model_p` in **0.3966–0.5237**; the FBQ-188/202 0.80–0.99 band has **0** legs, GH-008 (NBA ast+reb) and FBQ-029 (NBA) and GH-010 (NCAAB) have **0** rows. This is reported as untestable; no shadow look is registered here.
- **Fresh settled real-Kalshi slice found (0 prior exposure):** `chalk_capture/data/settled.jsonl` finalizes **32** `26DEC24` tickers (16 `KXNFLSPREAD`, 16 `KXNFLTOTAL`; 1 game: `26DEC24HOUPHI`). `quote_time_log/log/snap_*.parquet` has **48** Dec 24 tickers with valid pre-tip asks and `model_p` (96 ticker-sides); all 32 settled tickers have valid YES and NO quote rows (64 rows), leaving **32 canonical YES legs** (last pre-tip snapshot, `minutes_to_tip = 9.39` for all). Overlap is **0** with `forward_tracker/results.jsonl` (0 `26DEC24` tickers), `round_534/events_testA.csv` + `legs_testB.csv` (0), and `round_539/legs.csv` (0); earlier scored panels (MR-60 Dec 3–18; rounds 510/512/521 Dec 19–23; rounds 532/539 Dec 25; rounds 494–509 Dec 2–17) are excluded by date construction. The 4 `KXNFLGAME` moneyline tickers are not in `settled.jsonl` and are excluded.
- **New audit finding (metadata only, no outcomes):** in `quote_time_log`, NFL spread/total YES `model_p` before `2026-12-26T17:05Z` is served by `game_model:v2-games-frozen:nfl:spreads:elo` and `game_model:v2-games-frozen:nfl:totals:elo` and is nearly line-invariant across rungs (preliminary scan: median within-game slope −0.0036/pt spread, −0.0014/pt total; `model_p` range 0.373–0.537 / 0.417–0.557). From `2026-12-26T18:38Z` (10:38 AM PT) snapshots switch to `game_model:elo-glm-ml+alt_dist-v1` (spread) and `game_model:prior-scoring-total+alt_dist-v1` (total) with line-responsive probabilities (range 0.037–0.707 / 0.033–0.971). This audit is formalized below. It is outcome-free and does not change production.
- `research/model_continuous/round_540/` had no earlier PREREG / REPORT / script work; nothing was left to finish.

## Disclosure: outcomes visible before this preregistration

During the pre-registration exploration of the fresh slice, the raw `result` field text of the 32 finalized `26DEC24` tickers was printed when listing `chalk_capture/data/settled.jsonl` rows (before this file was written). No model-vs-outcome arithmetic (Brier, log loss, hit, ROI) was computed. All 32 outcomes are already known to the round author, so the Dec 24 slice is an **exposed real-Kalshi diagnostic, not a clean prospective score**; the looks and metrics are fixed below independently of the outcome values, but the round author could have selected them after seeing outcomes. Treat any result as descriptive.

## Hypothesis and strongest counterargument

The served NFL alt-rung model probabilities in `quote_time_log` before Dec 26 ~18:38Z appear near-flat across rungs: e.g. on Dec 24, `KXNFLSPREAD` Philadelphia to win by over 14.5 had `model_p 0.422` vs ask `0.04`, while Philadelphia to win by over 1.5 had `model_p 0.478` vs ask `0.25`; totals `Over 62.5` had `model_p 0.463` vs ask `0.03`, `Over 20.5` had `model_p 0.524` vs ask `0.92`. The claim: the old `v2-games-frozen` serve did not scale alt-rung probability with the line, so on the fresh settled Dec 24 slice served `model_p` should be much worse than the closing ask on Brier and log loss.

**Strongest counterargument (decisive for interpretation):** the slice is **1 game and 2 nested ladders** (16 spread rungs are nested events of one margin; 16 total rungs are nested events of one total), so the effective number of independent outcomes is **2**, not 32. Contract-level bootstrap intervals are anti-conservative and game-cluster intervals are undefined (1 game). The 32 outcomes were also visible before preregistration (above). A bad Brier difference here only proves the old serve was pricing alt rungs near a coin flip; it does **not** measure a tradable edge, a model calibration rate, or generalize to any other game. The audit finding stands on the `model_p`/line metadata across all 369 snapshots, not on this one game's outcome.

## Data and cohort (read-only; no live DB/API, no writes outside this round folder)

1. `research/model_continuous/quote_time_log/log/snap_*.parquet` (527 snapshots): keep rows with `game_date_pt == 2026-12-24` for the slice; `pregame == True`, `ask_valid == True`, `side in {yes, no}`, `minutes_to_tip > 0`, finite numeric `ask` and `model_p` with `0 < ask < 1`, `0 < model_p < 1`; last snapshot by `snapshot_ts_utc` per `(ticker, side)`.
2. `research/strategy_lab/chalk_capture/data/settled.jsonl`: keep `26DEC24` records with `status == 'finalized'` and `result in {'yes','no'}`; map `ticker -> y = 1(settled side == quoted side)`. Use **one canonical YES side per contract** (the round 539 correction; do not count both sides).
3. **Prior-exposure check:** assert 0 ticker overlap with `forward_tracker/results.jsonl` `26DEC24` tickers (0), `round_534/events_testA.csv` + `round_534/legs_testB.csv`, and `round_539/legs.csv`. Cohort must be 32 canonical YES legs / 32 contracts / 1 game / 1 date.
4. **Audit population (outcome-free):** all 527 `quote_time_log` snapshots, NFL `side == 'yes'`, `market_type in {'spread','total'}`, `model_p` not null. Group by `model_source`. For every snapshot-game-series with ≥3 rungs and ≥3 distinct lines, fit OLS slope of `model_p` on `line` and of `ask` on `line`; report median/mean slopes, `model_p` min/max, row and game counts, and the date/time boundary between the `v2-games-frozen` and `alt_dist-v1` sources. Also count rows with `|model_p − ask| > 0.20` and rows in ≥10-point-wide ladders whose `model_p` span is < 0.05.
5. **Prior-round exposure note (outcome-free):** check whether prior `model_continuous` NFL game-line legs were scored against the old flat serve by reading the leg files that carry `model_p` (e.g. `round_539/legs.csv`: 85 NFL spread/total legs, `model_p` 0.4195–0.5450) and the timestamp coverage of the old source. Do not re-score those cohorts.
6. Fee functions from `engine/shadow_fixes.py` (`kalshi_taker_fee_ceil`, `kalshi_taker_fee_continuous`), unchanged.

## Registered looks (2; Holm; positive Δ = model worse than ask; exposed)

Registered under `nfl_dec24_flat_alt_model_exposed_2026` in `research/model_continuous/LOOK_LEDGER.jsonl` (round 540):

1. `model_minus_ask_brier_dec24` — n = 32 canonical YES legs: mean over legs of `(model_p − y)^2 − (ask − y)^2`. 2,000-draw contract-level (leg) bootstrap 95% percentile CI, seed 20261226; normal-approx two-sided p from bootstrap SD. Note in report that legs are nested within 1 game (effective n ≈ 2); game-cluster CI is undefined and not reported.
2. `model_minus_ask_logloss_dec24` — n = 32 canonical YES legs: mean over legs of `logloss(model_p) − logloss(ask)` with probabilities clipped to `[1e-6, 1−1e-6]`; same bootstrap.

Holm step-down across the 2 looks. **Not registered (descriptive only):** Brier/log loss of market ask, model and a constant 0.5 baseline; mean model vs mean ask vs hit rate; ROI at ask+fee; spread vs total breakdown; per-rung table; all audit quantities in §Data 4–5.

## Decision rule and counts

- **No promotion, no production change, no model edit regardless of sign.** No bets, orders, RFQs, spending, Firecrawl, live-database writes, or changes outside this round folder, the queue status line, the look ledger, and the backlog append.
- Append one idea lead to `research/codex_buckwild_2026-11-17/BLAINE_IDEA_BACKLOG.md` (append only) on the flat served NFL alt-rung model and a line-responsiveness guard.
- **Expected counts:** `exposed_n = 32` legs (32 contracts, 1 game, 1 date); `prospective_n = 0`; `held-out OOS = 0`; `clock snapshots = 0`; **0 promotions**.
- Files: `PREREG.md`, `score_round540.py`, `result.json`, `verify_round540.py`, `verification.json`, `REPORT.md`.
