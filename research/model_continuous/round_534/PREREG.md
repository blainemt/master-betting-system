# Round 534 — Pre-registration (written before scoring outcomes)

**Date:** 2026-12-26 PT
**Work item:** Queue-top HARD RULE 2026-12-26 PT option (2) — cross-sport hidden-lock / microstructure shocks on **already-settled post-Dec-18 real Kalshi quotes** (`research/model_continuous/quote_time_log/log/*.parquet` + `research/forward_tracker/results.jsonl`, both read-only). New factor: **consecutive-snapshot quote-shock follow/fade** (`sweep_follow_fade_post_dec18_2026`) plus a secondary single-look **MR-80 low-projected-minutes NBA YES ask-trap opposite-side NO** check (`mr80_lowminutes_no_side_dec19_25_2026`).

## Queue assignment check (before scoring)

- CURRENT 9 stays **OPEN / WAITING** (no unioned historical-tier ledger exists in `data/` or `scripts/`).
- CURRENT 10 stays **OPEN / WAITING** (no newly established eligible live-clock capture; the daily reliability refresh already exists and no new timed ask source was found).
- CURRENT 4 / 5 / 6 / 8 / 13 / 14 / 15 / 19 and P1–P6 are DONE, BLOCKED or time-gated. P1 is locked BLOCKED and was **not** picked.
- **Prospective post-Dec-23 real-ask shadow validation is NOT newly scoreable this round.** `research/forward_tracker/results.jsonl` (mtime 2026-12-26 02:05 PT) ends at settled tickers for 2026-12-25 PT; round 532 already scored that single Dec 25 PT slice. No Dec 26 PT game has settled yet, and rescoring Dec 19–25 for the shadow-fix rules is forbidden by the 2026-12-22 HARD RULE.
- Under the 2026-12-26 PT HARD RULE the next pivot is option (2): cross-sport hidden-lock / microstructure shocks, explicitly including the **opposite-side informed-sweep follow** and the **MR-80 NBA `proj_minutes <= 18` high-ask YES trap**. This round tests those two on the only settled real-Kalshi dates not yet used by any *model_continuous* round for a quote-shock rule: **game_date_pt 2026-12-19 .. 2026-12-25** (strictly post-Dec-18; settled PT dates with eligible tickers: Dec 19, 21, 22, 23, 25).
- November 29 holdout: **0 qualifying held-out OOS** (no new qualifying settled game). Round 450 CBB capture stays sealed (not opened).
- `research/model_continuous/round_534/` had no earlier PREREG / REPORT / script work (only the prompt/log metadata files); nothing to finish first.

## Novelty / prior-look disclosure

- New sample ids `sweep_follow_fade_post_dec18_2026` (planned 3 looks) and `mr80_lowminutes_no_side_dec19_25_2026` (planned 1 look). `research/model_continuous/LOOK_LEDGER.jsonl` has **no existing look** on either sample id (checked with `look_ledger.check_planned_looks` before opening outcomes).
- **Outcomes are reused/exposed, not held-out OOS.** The settlement rows come from the same `forward_tracker/results.jsonl` ticker universe that MR-60 and rounds 510/521/532 used for *different* shadow-fix rules; this round's signal (consecutive-snapshot quote shock) was never scored by any prior `model_continuous` round found in the look ledger. The quote log itself was used by FBQ-665 (adjacent-rung Hawkes/LOO hidden-lock detector, verdict NO EDGE) and by MR-80 (low-minutes YES ask-trap diagnostic); FBQ-665 did not test direct single-ticker opposite-side follow/fade, and MR-80 did not test the NO side. Overlap in ticker identities is expected and unavoidable: 100% of this round's tickers are settled rows on Dec 19/21/22/23/25 already exposed as outcomes. Every number is therefore an **exposed diagnostic** (`exposed_n`), **0 held-out OOS**.
- No model probability `model_p` is used in either rule. The rules use only the recorded Kalshi quotes, timestamps, settlement, and (for the MR-80 check) the recorded prior-tip `proj_minutes` column.
- Pre-registration was written after inspecting only schema, row counts, date ranges, timestamp cadence, missingness, and **event yield** (number of tickers/snapshots meeting the mechanical filters). **No outcome aggregate, hit rate, ROI, Brier, or direction-of-effect metric was computed before this file.**

## Data (read-only)

1. `research/model_continuous/quote_time_log/log/snap_*.parquet` (520 snapshots; 10/30-min cadence; one row per `(ticker, side)` per snapshot). Columns used: `snapshot_id`, `snapshot_ts_utc`, `sport`, `series`, `game_date_pt`, `game_id`, `ticker`, `side`, `yes_bid`, `yes_ask`, `ask`, `ask_valid`, `pregame`, `minutes_to_tip`, `proj_minutes`.
2. `research/forward_tracker/results.jsonl` (mtime 2026-12-26 02:05 PT): keep only records with `status == 'finalized'` and `result in {'yes','no'}`; map `ticker -> y_yes = 1(result=='yes')`.
3. Fee: exact Kalshi taker fee per $1-face contract `fee_ceil(a) = ceil(7 * a * (1 - a) - 1e-12) / 100` from `engine/shadow_fixes.py` (read-only import, unchanged since MR-60 commit `fdf0371c4`).

Slice: tickers whose quote rows have `game_date_pt` in `2026-12-19 .. 2026-12-25` and whose ticker has a finalized yes/no result. Dec 26 has no settled result yet. Dec 20 and Dec 24 have only sparse snapshots; any eligible events there are included mechanically.

## Test A — consecutive-snapshot quote-shock follow/fade (`sweep_follow_fade_post_dec18_2026`)

**Quote series construction (per ticker):**
- Keep rows with `side == 'yes'`, `pregame == True`, `ask_valid == True`, finite `yes_bid`, `yes_ask`, `0 < yes_bid < yes_ask < 1`, `spread = yes_ask - yes_bid <= 0.05`, and `5 <= minutes_to_tip <= 1440`.
- Sort by `(ticker, snapshot_ts_utc)`. Define `mid_yes = (yes_bid + yes_ask) / 2`, previous-row `prev_mid`, `prev_ts`, `prev_spread`, `gap_min = (ts - prev_ts) / 60`.
- A **valid consecutive pair** requires `prev_mid` present, `prev_spread <= 0.05`, and `5 <= gap_min <= 180`.

**Event (mechanical, no outcome use):**
- For each ticker, the **first** valid consecutive pair in time order with `|mid_yes - prev_mid| >= 0.03` (3 cents; minimum shock threshold). One event per ticker (first event only; later events on the same ticker are ignored to avoid recurring-event dependence).
- Direction: `up` if `mid_yes - prev_mid > 0`, `down` if `< 0`.
- Entry snapshot = the event snapshot `t` (the first snapshot showing the new quote; the quote at `t` is the tradable quote). Require both sides quotable at `t`: `0 < yes_bid < yes_ask < 1` and spread `<= 0.05` (already true by construction).
- **Entry side and ask:**
  - `FOLLOW` buys the side that moved: `up -> YES` at `yes_ask(t)`; `down -> NO` at `no_ask(t) = 1 - yes_bid(t)`.
  - `FADE` buys the opposite side: `up -> NO` at `no_ask(t) = 1 - yes_bid(t)`; `down -> YES` at `yes_ask(t)`.
- Require entry ask `0.02 <= ask <= 0.98` (valid non-degenerate quotes).
- **Outcome** `y = 1` if the bought side wins the settlement (`YES` and `result == 'yes'`, or `NO` and `result == 'no'`), else `0`.
- **P&L per $1-face contract:** `pnl = y - ask - fee_ceil(ask)`, cost `= ask + fee_ceil(ask)`. `ROI = sum(pnl) / sum(cost)`. Also report hit rate `mean(y)`, mean ask, and `mean(pnl)`.

**Pre-registered looks (family size 3; Holm across these 3):**
1. `sweep_fade_all` — FADE side, all first events with `0.03` threshold (primary).
2. `sweep_follow_all` — FOLLOW side, all first events with `0.03` threshold.
3. `sweep_fade_band35_70` — FADE side, subset of look-1 events whose entry ask is in `[0.35, 0.70]` (hidden-lock price band).

**Descriptive only (not registered as separate looks):** threshold sensitivity at 4¢ / 5¢ / 8¢; up vs down direction; by sport (NBA / NCAAB / NHL) and by series; FOLLOW band `[0.35,0.70]`; per-date counts/ROI; hit minus ask; mean entry price; date-cluster bootstrap CI (5 dates; may be unstable).

**Inference:** 2,000-draw **game-cluster (`game_id`) bootstrap** percentile 95% CI (seed 20261234) for ROI ratio (resample clusters with replacement, ratio of summed pnl to summed cost) and for mean PnL; raw two-sided p = normal approximation from bootstrap SD of the ROI draws (as in round 533). Holm across the 3 pre-registered looks. Ledger rows register `(effect=ROI, ci=game-cluster 95% CI, n)` for each look.

## Test B — MR-80 low-minutes YES ask-trap opposite side (`mr80_lowminutes_no_side_dec19_25_2026`)

Separate family (family size 1; no Holm needed beyond raw p). Same settled slice `game_date_pt 2026-12-19 .. 2026-12-25`, same results file.

- Per ticker, use the quote_time_log README pre-declared near-tip snapshot: among `side == 'yes'`, `pregame == True`, `ask_valid == True`, `0 < yes_bid < yes_ask < 1`, `spread <= 0.05`, `5 <= minutes_to_tip <= 240`, take the snapshot with `minutes_to_tip` closest to 30 (ties: later snapshot), one row per ticker.
- Filter: `sport == 'NBA'`, `proj_minutes <= 18` (recorded numeric, not null), `yes_ask >= 0.75`, and `0 < yes_bid < yes_ask < 1`.
- **Registered look (1):** buy **NO at `no_ask = 1 - yes_bid`** at that near-tip snapshot; settle by `result`; `pnl = y_no - no_ask - fee_ceil(no_ask)`, `ROI = sum(pnl)/sum(cost)`; 2,000-draw game-cluster bootstrap 95% CI and raw two-sided p (seed 20261234).
- **Descriptive verification only (not a registered look):** the YES side of the same legs (hit vs `yes_ask`, ROI ceil) to reproduce MR-80's published YES ask trap on this slice; the `18 < proj_minutes <= 24` band for comparison; per-date counts.

## Decision rule

- **No promotion** of any model, rule, threshold, blend, or production code regardless of result. Both tests are exposed real-Kalshi diagnostics on reused settlement dates, not held-out OOS.
- An "edge signal" would require for a registered look: game-cluster 95% CI of ROI strictly above 0 and Holm p <= 0.05 (Test A) or raw p <= 0.05 (Test B), with the same direction in the descriptive per-date check. Even then it stays an exposed diagnostic for a later pre-tip prospective test on fresh post-Dec-26 settlements.
- Anything with CI crossing 0 is reported as no demonstrated edge; anything with CI below 0 is reported as significantly harmful after fee. Do not change production, `engine/shadow_fixes.py`, `scripts/`, or any live model file.

## Counts expected

Exposed real-Kalshi comparisons: all scored event ticker-sides (unique ticker identities in Test A union Test B; overlaps counted once in the unique total and per-look n shown separately). **0 qualifying November 29 held-out OOS; 0 newly scored prospective real-Kalshi comparisons; 0 new clock snapshots; 0 timed live-ask comparisons; 0 unpriced prospective clock scores; 0 promotions.**
