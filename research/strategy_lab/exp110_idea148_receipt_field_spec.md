# Exp 110 — IDEA-148 receipt / jsonl field spec (for the placer owner)

Written 2026-12-02 12:12 AM PT (America/Los_Angeles). Paper only. **Strategy Lab does not edit the placer.** This is the field list to write on every future placed-ticket receipt and jsonl order row so IDEA-144-style cap tests can be scored on cal_EV_filled.

## Required ticket-level fields

| Field | Meaning |
| --- | --- |
| `label` | Placement class, e.g. `forced attempt`, `forced attempt/high-payout`, or the existing source label. |
| `ask_joint` | Product of the per-leg asks used at fill (same ask field as the legs). |
| `model_joint` | Product of the per-leg `model_p` values. |
| `cal_joint` | Product of the per-leg `cal_p` values. Omit or set null if any leg lacks `cal_p`; do not substitute `model_p` or raw uncalibrated `p`. |
| `allin_mult` | True filled all-in multiple = `payout_if_win / stake_allin` (do not round to 2 decimals before storing EV). Also store `filled_allin_mult` if that name is already in use. |
| `cal_EV_filled` | `cal_joint * (payout_if_win / stake_allin)`. Store full precision; a 3-decimal display copy may exist alongside. |

Also keep the existing identifiers (`id`/`tag`, `order_id`, `legs_file`, `stake_allin`, `payout_if_win`, `fill_yes_price`, `fee`) so settlements can be joined.

## Required per-leg fields (on the receipt and in `legs_file`)

| Field | Meaning |
| --- | --- |
| `ask` | The live ask actually used (YES ask, or 1−YES bid for a NO side). Name it `ask` (aliases `live_ask` / `market_ask` are acceptable if `ask` is also written). |
| `model_p` | Raw model probability for the taken side. |
| `cal_p` | Calibrated probability for the taken side. If calibration was not applied, omit `cal_p` and set `p_method` to a value that is not `calibrated` (e.g. `raw-uncalibrated`). Never copy raw `p` into `cal_p`. |

Each leg should also keep `ticker`, `side`, `game`, and (when known) `p_method`.

## Backfill

A read-only backfill of whatever is recomputable from frozen Nov 20-30 legs and receipts is in:

- `research/strategy_lab/exp110_idea148_nov20_30_backfill.py`
- `research/strategy_lab/exp110_idea148_nov20_30_backfill.json`

That file lives under `research/strategy_lab/` only. It is **not** written into `data/` or the live ledger. Fields that cannot be recomputed (almost always `cal_p` / `cal_joint` / `cal_EV_filled` on pre-Dec 1 tickets) are flagged `missing`.


## RFQ / requote-log fields (Exp 116 / IDEA-155 extension)

These are required on every RFQ / requote-log row (including one-look Market Scout rounds that are not placed), in addition to the placed-ticket fields above. They are what Exp 114 needed and could not rebuild for 30 of 98 ex-barred rounds. **No live tool change is implied by this list.**

### Per-leg (on the RFQ row, not only after a fill)

| Field | Meaning |
| --- | --- |
| `ticker` | Kalshi ticker, always as a dict (not a bare string in `legs`). |
| `side` | Taken side (`yes` or `no`). Required to interpret the ask and to apply the Exp 73 candle rule (YES ask vs 1−YES bid). |
| `ask` | Live traded-side ask at quote time. Aliases `live_ask` / `market_ask` are acceptable if `ask` is also written. |
| `event_start_pt` | Event start (tip-off / kickoff) as an ISO-8601 timestamp with date, in America/Los_Angeles. A clock string such as `6:00 PM PT` is not enough by itself; if that is all that is displayed, also store the date. |

### Ticket / RFQ-level

| Field | Meaning |
| --- | --- |
| `quote_time_pt` | Time the RFQ was sent / the quote was collected (ISO-8601 with offset). This is the timestamp candles are aligned to. |
| `posted_mult` | Posted multiple = `1 / prod(ask)` from the same per-leg asks. |
| `after_fee_pct` | After-fee PCT = filled (or best quoted) all-in multiple / `posted_mult`, using the Kalshi fee formula already used in Exp 94/109. |

A ticker-only `legs` list (a list of strings) is not sufficient. Exp 114's requote indexer skipped those rows, which is why 26 of the 30 missing rounds were labeled `ms_summary_only` even though the tickers and `ts_pt` were in the log. Prefer dict legs with `ticker`, `side`, `ask`, and `event_start_pt` on the first write.

A read-only backfill attempt for the 30 Exp 114 missing rounds (Exp 73-style 1-min candles in the 30 minutes before quote time, plus same-rfq / ±10-minute neighbor dict rows and an extended `6:00 PM PT` + day tip parser) is in:

- `research/strategy_lab/exp116_idea155_rfq_candle_backfill.py`
- `research/strategy_lab/exp116_idea155_results.json`

It is not written into `data/` or the live ledger, and it does not change any live tool.
