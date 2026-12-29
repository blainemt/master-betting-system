# FBQ-C2R1 — Code review of the C2 Step 2 collection-only rerun vs the frozen spec

Revision 2 (supersedes the untracked 18:09 draft of this same file; corrections: block-count
attribution, added market-pull deviation, added overlap-baseline degradation, added dedup-order
divergence). Research only. **No scripts were run** (a run is in progress on Agent37), no scoring,
no settlement/market-result field read, no DB opened, no trading/order API called, no Dec 27+
data used, no git push.

Files reviewed:
- `research/freebuff_runs/c2_step2_collect_rerun.py` (337 lines)
- `research/freebuff_runs/c2_step2_resting_limit.py` (2046 lines, frozen)
- `research/claude_architect/C2_STEP2_FROZEN_SPEC.md` (113 lines)

Read for cross-check only (derived files, no DB): `research/freebuff_runs/c2_rerun/collect_meta.json`,
first record of `c2_rerun/trades_and_fills.jsonl`, line counts of `c2_rerun/*.jsonl`.

## Verdict summary

| # | Check | Verdict |
|---|---|---|
| 1 | Reuses frozen universe, T-60 candle pick (incl. tie-break), `qualifies()`, fill rules, closing-quote rule unchanged | PASS on code reuse (selector/`qualifies`/`fill_block`/`closing_worker` byte-equivalent); DEVIATION on how the market list is pulled (D1); PARTIAL on universe identity (logged, never asserted — D2) |
| 2 | `order_start_ts = max(T0, quote_candle_end_ts)` correct; trades at or before it excluded from corrected fills | PASS |
| 3 | Saves every non-block trade in `[T0-2, tip+2]`, deduped by trade id, recount needs no new download | PASS on the save/dedup intent; PARTIAL on edge cases D3–D6 (no ts clip, no-id rows, dedup order, resume corruption, pagination cap) |
| 4 | Closing quotes strictly after each fill and strictly before scheduled start, for as-run and corrected fills | PASS (both variants, strict window, inherited frozen rule) |
| 5 | Never reads settlement/result fields; asserts dates `<= 2026-12-26` | PASS on result/settlement fields; PARTIAL on date guard (late and bypassable — D7) |

## 1. Verified correct (with file:line)

**Requirement 1 — frozen logic reused unchanged**

- T-60 selector: `c2_step2_collect_rerun.py:36-58` is line-for-line the frozen
  `c2_step2_resting_limit.py:564-582`, including the reversed tie-break
  (`ad == best_abs and ept <= T0 and not best_neg`, `best_neg = (ept > T0)` at
  `:50-53` vs frozen `:576-579`) and the `best_abs > 120` rejection (`:55` vs `:580`).
  The only addition is the returned `ept` key. This satisfies the recount addendum item 1
  ("leave the tie-break alone"). The patch `S._parse_t60_quote = parse_t60_with_end`
  (`:61`) takes effect because `scan_t60_quotes` resolves the name from module globals at
  call time (`c2_step2_resting_limit.py:606` and `:648`); the patched dict still carries
  `bid`, `ask`, `bar_diff_sec`, so `build_universe` and the `bar_diff_sec_top` audit work
  unchanged.
- `qualifies()` is not reimplemented — `build_universe` (`c2_step2_resting_limit.py:664-712`,
  called at rerun `:155`) applies `S.qualifies` (`:228-241`, spread 2–10¢ inclusive with
  `EPS`, strict `0 < bid < ask < 100`). No universe-side filter was added or loosened.
- Fill rules: `S.fill_block` / `S.cum_fill` (`c2_step2_resting_limit.py:773-791`) are called
  unmodified at rerun `:112`. The as-run window `ts > T0 + 1e-6 and ts < tip - 1e-6`
  (`:111`) matches frozen `analyze_trades_for_ticker` `:822` exactly; harsh/generous
  conditions (`p < bid0 - EPS`, `p <= bid0 + EPS`, `p > ask0 + EPS`, `p >= ask0 - EPS`)
  are the frozen ones, so block exclusion, 10-contract cumulative threshold, and strict
  trade-through/at-through semantics are unchanged.
- Closing-quote rule: `S.closing_worker` (`c2_step2_resting_limit.py:958-997`) is reused
  verbatim (rerun `:264`). Fetch window construction (`floor(min_ts/60)*60 - 120`,
  `ceil(max_tip/60)*60 + 60`, same chunking) mirrors frozen `fetch_closing_quotes`
  `:1014-1019`.
- ESPN-scheduled tips for every date, market whitelist, `REGULAR_SERIES`, spread filter,
  10-contract size: all via frozen functions (`load_espn_schedule`, `_pull_series`,
  `build_event_tips`), no local copies.

**Requirement 2 — order-start correction**

- `u["quote_candle_end_ts"] = scan[tk]["ept"]; u["order_start_ts"] = max(u["T0"], scan[tk]["ept"])`
  at `c2_step2_collect_rerun.py:156-158`. `ept` is always set for universe members
  (non-None `bid`/`ask` can only come from the `best is not None` branch of `:36-58`),
  so no `max(int, None)` crash and no missing correction.
- Corrected fills start from `order_start_ts` (`:199`), as-run fills from `T0` (`:198`),
  both through the same strict predicate `ts > start_ts + 1e-6` (`:111`). A trade with
  `ts == order_start_ts` is excluded from corrected fills; `ts == T0` is excluded from
  both; `ts == tip` is excluded from both (`< tip - 1e-6`). Trades in
  `(T0, order_start_ts]` remain in the as-run version only — exactly the frozen-vs-corrected
  contrast the recount addendum requires.
- `order_start_ts` is part of the resume key (`params_of`, `:132-133`), so a stale
  pre-correction record can never be silently reused.
- Observed effect size is plausible: `collect_meta.json` shows `candle_end_after_T0: 12850`
  of 41,459 markets and `fills_corrected` strictly below `fills_as_run` for all four
  variants (e.g. `yes_harsh` 2857 → 2825).

**Requirement 3 — raw trades persisted for recount**

- `raw_trades_for` (`:76-106`) fetches `lo = floor(T0) - 2`, `hi = ceil(tip) + 2`
  (`:77-78`), identical to the frozen fetch range (`c2_step2_resting_limit.py:796-797`),
  so the fetched span is a superset of the required `[T0-2, tip+2]`.
- Every parsed non-block row is persisted with dedup by `trade_id` before any window
  filtering (`:90-105`), i.e. the saved list contains trades outside the fill window too
  — which is what a recount that restarts the 10-contract tally at `order_start_ts`
  needs. Rows are `[ts, yes_price, count, trade_id]`, sorted by `(ts, str(tid))`
  (`:105`), matching the frozen tie-order (`:832`).
- The saved record also carries `params`, `as_run`, `corrected`, `n_as_run`, `n_corrected`,
  `capped`, `n_block_fetched`, `n_dup`, `n_no_trade_id` (`:200-202`), so a recount needs
  no re-download and no re-derivation of order prices.
- Dedup spans both the historical and live segments (single `seen` set after both fetches,
  `:86-100`), which correctly covers the `cut_ts` boundary overlap.

**Requirement 4 — closing quotes, both fill versions**

- Queries are built from **both** `r["as_run"]` and `r["corrected"]` with keys
  `as_run:*` / `corrected:*` (`:246-252`), so every non-null fill of either version gets
  a closing quote; fills that are `None` in one version are simply absent (no phantom rows).
- Strictness is enforced in the reused `closing_worker`: `ept <= fts + 1e-6` skipped and
  `ept >= tip - 1e-6` skipped (`c2_step2_resting_limit.py:980-983`) ⇒ strictly after the
  fill and strictly before the ESPN scheduled start. Bars are sorted ascending (`:976`) and
  `best` is overwritten for each surviving bar (`:987`), so the returned bar is the **last**
  qualifying two-sided bar, matching the frozen rule.
- Event fetch window uses `min_ts` over *all* variants and `max_tip` over the event
  (`:255-259`), so both versions' bars are inside the fetched range.
- Internal consistency of the produced outputs: `fills_as_run` sums to 21,666 and
  `closing_quote_found.as_run` = 21,232 with `closing_quote_missing.as_run` = 434
  (21,666 − 21,232 = 434 ✓); corrected sums to 21,434 with 20,999 found and 435 missing
  (21,434 − 20,999 = 435 ✓). `closing_error_events = []`, `trade_error_markets = []`,
  `markets_missing = 0`, `capped_markets = 0`, `trades_without_id = 0`.

**Requirement 5 — no settlements/results; date window**

- No settlement/result field is read anywhere on the rerun path:
  - market extraction is whitelist-only — `ticker, series, event_ticker, event_code,
    game_key, player, line, event_date, occurrence_epoch`
    (`c2_step2_resting_limit.py:384-434`); `result`, `settlement_value`, `settlement_ts`
    are never accessed, so there is nothing to drop before persisting;
  - `parse_trade` reads only `created_time`, `yes_price_dollars`/`yes_price`,
    `count_fp`/`count`, `is_block_trade`, `trade_id` (`:754-770`);
  - ESPN reads only date/id/team abbreviations/home-away/tip (`:327-349`);
  - `status="settled"` at `:372` is a query-side market-status filter, not a read of an
    outcome field;
  - the rerun never calls `evaluate_side`, `build_scored_records`, `sensitivity_check`,
    `append_ledger_entry` or `write_markdown`, and `collect_meta.json` records
    `"scored": false`. No study result file is read (only `_c2_step2_trades_cache.jsonl`,
    which holds fill timestamps/cum counts only, `:168`).
- Date controls: `load_espn_schedule` queries only `DATE_MIN_D..DATE_MAX_D`
  (Nov 4 – Dec 26, `:308-310`); `_pull_series` drops `event_date` outside
  `2026-11-04..2026-12-26` (`:400-402`); the rerun hard-stops on any universe member with
  `slate_et` outside the window (`c2_step2_collect_rerun.py:31, 160-162`), before writing
  `universe.jsonl` (`:164`). It also hard-stops on ESPN game count (`:143-144`),
  market-list count (`:147-148`) and non-ESPN tips (`:151-152`). See D7 for the holes.

## 2. Discrepancies (file:line + concrete failing case)

**D1 — Market list is pulled differently from the frozen script (deliberate, but a real
deviation from "reuse the frozen universe").**
- `c2_step2_collect_rerun.py:115-129` calls `S.pull_market_metadata()` twice and unions
  (`{**hist, **live}`), with the second call re-pointing `S.API` to `.../historical`.
  The frozen `main()` pulls once (`c2_step2_resting_limit.py:1866`).
- Failing case: run the frozen script today and the live `/markets` pull keeps only
  100,525 tickers (per `collect_meta.json`: `live: 100525, historical: 26610, both: 19284,
  union: 107851`) because markets past Kalshi's ~Nov 17 historical cutoff leave the live
  endpoint — 7,326 markets short of the frozen run. The rerun's union restores 107,851 and
  the exact 41,459-ticker overlap, so the deviation is *necessary* to reproduce the frozen
  universe — but it is a deviation, it is only justified in a comment, the union prefers the
  live record for tickers in both, and `m_audit` is a new schema (live/historical/both/union)
  instead of the frozen per-series audit, so any downstream consumer of the frozen coverage
  block breaks silently.

**D2 — Universe identity (and order prices) are logged, never asserted; the only baseline
that could be compared is the ticker set of a file that does not store prices.**
- `:143-155` hard-fail on game/market counts; `:168-175` computes `in_both` / `only_run_0423`
  / `only_rerun` but never raises. Resume-time price checking (`:190`,
  `r.get("params") == params_of(u)`) only compares against the rerun's *own* previous
  output — on a fresh start nothing checks `bid0`/`ask0`/`T0` against the frozen run.
  `_c2_step2_trades_cache.jsonl` stores only `tk` + `{n_window, n_block, n_returned, pages,
  capped, fills}` (frozen `:833-840`), no `bid0`/`ask0`/`T0`, so price equality with the
  4:23 AM run cannot be checked from it at all. The frozen run wrote no
  `c2_step2_resting_limit.json` (absent), so no per-ticker frozen artifact exists.
- Aggravating: `OLD_CACHE` may be absent — the frozen `main()` unlinks `CACHE_PATH` on
  successful completion (`c2_step2_resting_limit.py:2017-2023`). `load_done` (`:64-73`)
  then returns an empty set with no error, and the overlap block reports
  `run_0423_tickers: 0, in_both: 0, only_rerun: 41459` — the single universe-identity
  signal degrades to noise instead of failing.
- Failing case: Kalshi restates one T-60 candle so `yes_bid.close` moves 0.19 → 0.20 for
  one ticker. Market count is still 107,851 and ticker set may be unchanged (so `in_both`
  still 41,459), but the rerun places the order at a price the frozen run never used; the
  run proceeds, and the "corrected" score is then a different order book, not a recount.
  Recount addendum item 3 requires "keep the market list and order prices **exactly** as the
  run had them" — nothing enforces that.

**D3 — Saved raw trades are not clipped to `[T0-2, tip+2]`, and dedup runs before the window
filter (opposite order from the frozen script).**
- `:90-105` appends every row the endpoints return with no `ts` bounds check; only `lo`/`hi`
  are passed to the API (`:77-84`, `:87`). Frozen `analyze_trades_for_ticker` filters the
  window first, then dedups, then drops blocks (`c2_step2_resting_limit.py:822-830`).
- Also `n_block_fetched` (`:200`) counts blocks over the whole `[T0-2, tip+2]` span, whereas
  the frozen `n_block` counts only blocks inside `(T0, tip)`; the rerun does **not**
  aggregate blocks into `collect_meta.json` at all, so the frozen
  `block_trades_dropped` meta field has no rerun equivalent.
- Failing case A (persistence): an endpoint that returns one row at `ts = tip + 5` (rounding
  or a non-conforming response) is written into `trades_and_fills.jsonl`; a recount that
  trusts "every row is in `[T0-2, tip+2]`" includes it. Fills are unaffected because
  `fills_from` re-gates (`:111`).
- Failing case B (fill divergence): the same `trade_id` returned by `/historical/trades`
  with `ts = T0 - 1` and by `/markets/trades` with `ts = T0 + 60` (inconsistent row across
  endpoints). Rerun dedups before windowing and keeps the `T0 - 1` copy (sorts first), which
  `fills_from` then excludes → that contract never counts. The frozen order (window first)
  would have kept the `T0 + 60` copy and counted it. Same trade list, different fill.

**D4 — Trades without a `trade_id` are never deduplicated.**
- `:96-100`: `if tid:` guards both the `seen` check and the insert.
- Failing case: a trade with missing/empty `trade_id` returned in both segments around
  `cut_ts` (or repeated across pages) is stored twice and counted twice toward the
  10-contract threshold in *both* as-run and corrected fills, potentially manufacturing a
  fill the frozen semantics would not produce (frozen has the same `if tid:` guard at
  `:824-827`, but only inside the fill window, so its exposure is narrower). The count is
  recorded (`n_no_trade_id`, meta `trades_without_id`) — observed `0`, so this is an
  unexercised edge, not an observed defect.

**D5 — Append-mode resume can corrupt `trades_and_fills.jsonl` and then crash the rebuild;
`done` does not validate record completeness.**
- `:204` opens the file in `"a"` mode with no repair of a truncated last line; the resume
  scan swallows unparseable lines (`:183-186`), so a market behind a partial line is
  *refetched* and its new JSON object is written directly onto the end of the partial line;
  the authoritative rebuild then does an unguarded `json.loads(line)` at `:233`.
- Failing case: process killed during a multi-MB `fo.write`/flush of a record with many
  trades → partial line, no trailing newline. Restart: the market is not in `done`, it is
  re-downloaded (hours of HTTP), then `:233` raises `JSONDecodeError` and the run dies —
  and repeats on every restart. Separately, `:187-191` accepts any params-matching record
  that is not `error`, even one missing `trades`/`as_run`/`corrected` or flagged
  `capped` (see D6), so a syntactically valid but incomplete record is treated as reusable.

**D6 — Pagination-capped markets are treated as complete on resume (requirement 3's "no new
download" is conditional on `capped=false`).**
- `:86-89` accepts `cap` from `S.fetch_trades_segment`; the frozen cap is
  `TRADE_MAX_PAGES = 25` × 1000 rows per segment (`c2_step2_resting_limit.py:98, 748-750`).
  `:179-192` marks a market done regardless of `capped`; `:225-226` only writes placeholders
  for hard failures, not for capped ones.
- Failing case: a market with >25,000 trades in `[T0-2, tip+2]` (very active low-price
  prop) is persisted with a truncated trade list and `capped=true`; on restart it is skipped,
  so the saved file cannot support a recount for that market without a new download —
  directly contrary to requirement 3. The flag *is* recorded (`meta.capped_markets`), so the
  gap is detectable, not silent: observed `0`.

**D7 — Date guard is late, only inspects the post-filter universe, and never asserts on the
rows actually fetched/saved.**
- `:160-162` runs *after* `scan_t60_quotes` (`:153`), and `build_universe` has already
  silently dropped out-of-window tips via `regime_of(slate) == "outside"`
  (`c2_step2_resting_limit.py:679-681`, regimes end at `2026-12-26` per `:67-71`).
  `tips` itself is never date-asserted.
- Failing case A (silent under-coverage instead of hard stop): an ESPN event queried under
  date `2026-12-26` with a tip at `2026-12-27T05:30Z` (00:30 ET Dec 27) gets
  `et_slate = 2026-12-27`; its T-60 candles are fetched at `:153` **before any assertion**;
  `build_universe` drops it at `:680-681`, so the `bad` list stays empty and the run
  continues with that game missing rather than stopping. (Current `collect_meta.json` shows
  `queried_date_vs_et_tip_mismatches: 0` and `event_date_vs_et_slate_mismatch: 0`, so no
  such case exists in this run — but the guard cannot catch one.)
- Failing case B (no per-row assertion): nothing checks saved `trade.ts` / candle `ept`
  against `2026-12-26`. By design the fetch window runs to `tip + 2`, and for a Dec 26
  23:00 ET game that is `2026-12-27T04:02Z`, so rows stamped `2026-12-27` (UTC) are
  fetched and persisted for late Dec-26-ET games. Under the ET-slate reading of the holdout
  (which is what `slate_et`, `event_date` and `regime_of` implement) this is compliant and
  is mandated by the frozen `[T0-2, tip+2]` window; under a strict UTC reading of "no data
  from 2026-12-27 onward" it is a breach. The code should state which reading it enforces;
  it currently asserts only the ET-slate one, at `:160`.
- Note (same family, frozen, not a rerun bug): `max_close_ts` extends to Dec 27 13:00 ET
  (`c2_step2_resting_limit.py:446`) so Dec-26-slate markets whose close ticks past midnight
  are pulled; `event_date` filtering (`:400-402`) keeps only Dec-26-and-earlier codes.

**D8 — Docstring/output schema is stale and will mislead the recount consumer.**
- `:11-17` documents `c2_rerun/raw_trades.jsonl`, `c2_rerun/fills.jsonl`,
  `c2_rerun/collect_meta.json` and "one line per market … Resumable: markets already in
  raw_trades.jsonl are skipped". The code writes a single combined
  `trades_and_fills.jsonl` (`:178`) opened in append mode across retries/resumes
  (`:204-227`), containing duplicate lines (refetch after error, stale `params`), explicit
  error placeholders (`:225-226`), and only the *last good* line per ticker is authoritative
  (`:229-239`). `closing.jsonl` is rewritten whole each run (`:268`, mode `"w"`).
- Failing case: a recount script written to the documented filenames finds neither
  `raw_trades.jsonl` nor `fills.jsonl`; one that assumes one record per ticker from
  `trades_and_fills.jsonl` double-counts retried tickers and must re-implement the
  last-good-line filter, or it will silently mix stale and current fills.

## 3. Inherited-from-frozen caveats (unchanged, so requirement 1 is satisfied — recorded, not scored)

- **C1 — closing "two-sided" allows locked bars.** `c2_step2_resting_limit.py:984`
  accepts `0.0 < b <= a < 1.0`, so a post-fill pre-tip bar with `bid == ask == 0.50` is
  used as a two-sided quote (midpoint 0.50), while `qualifies` requires strict
  `bid < ask` (`:238`). Failing case: market locks at 0.50 for the last 10 minutes before
  tip → the closing midpoint is a locked print, not a two-sided quote. Frozen behavior;
  the rerun must not "fix" it (that would be a second version).
- **C2 — historical candle fallback skipped on an empty live candle list.**
  `c2_step2_resting_limit.py:545-556`: `missing = [t for t in tickers if t not in res]`;
  if `fetch_live_batch` echoes the ticker with `candlesticks: []`, `res[t] == []` is not
  "missing", so `fetch_historical_single` is never tried. Failing case: a pre-cutoff market
  whose live response returns an empty array is excluded from the T-60 universe (or gets a
  `None` closing quote) even though the historical endpoint has the bar. Affects
  requirements 1 and 4 only through unchanged frozen code.
- **C3 — tie-break affected-market count is not reported.** Recount addendum item 1 asks
  to "report how many markets it affected if the output shows it". Neither script counts
  ties where the reversed `best_neg` rule flipped the chosen candle; `bar_diff_sec_top`
  (rerun meta: `0:36857, 60:35488, 120:8634`) only shows distance distribution. Optional
  addition to the recount report, not a rerun defect.
- **C4 — API boundary inclusivity at exactly `T0-2` / `tip+2`.** The saved span relies on
  the endpoints treating `min_ts`/`max_ts` inclusively. Zero impact on fills (the fill
  window is strictly inside), affecting only the ±2-minute buffer rows that requirement 3
  asks to persist.

## 4. What the rerun deliberately does NOT do (correct for a collection-only pass)

- No scoring, no decision table, no PSG aggregation, no ledger append, no markdown/JSON
  study outputs, no `26DEC16LALMIN` sensitivity handling — all scoring-time concerns; the
  meta records `"scored": false` (`:327`). The flagged game and the 1,109 missing markets
  ruling are left for the scoring pass, as specified.
- No writes outside its own output dir (`OUT = AGENT37_OUTPUT_DIR` or
  `research/freebuff_runs/c2_rerun/`, `:28-29`); note that when the Agent37 runner sets
  `AGENT37_OUTPUT_DIR`, these files land in the sandbox and must be pulled back into
  `research/freebuff_runs/c2_rerun/` before any recount reads them.
- Reads `_c2_step2_trades_cache.jsonl` read-only (`:30, 168`); never appends to or deletes
  the frozen `CACHE_PATH` (the frozen `main()` would, at `c2_step2_resting_limit.py:2017-2023`,
  but `main()` is never invoked by the rerun — only imported).

## 5. Bottom line

Checks 2 and 4 are clean. Check 1 is clean at the function level (selector incl. tie-break,
`qualifies`, fill rules, closing-quote rule are the frozen code) but the market-list pull is a
documented, necessary deviation (D1) and universe/price identity is asserted only by counts
and logged overlap (D2). Check 3 works on the observed run (`capped_markets=0`,
`trades_without_id=0`, 41,459/41,459 records) but has no guard rails for the edges that would
break a recount (D3–D6). Check 5 never touches settlement/result fields, but the date assertion
is late and bypassable (D7). D8 must be fixed or the recount consumer must be told the real
filenames/record semantics before any recount is scripted against these outputs.
