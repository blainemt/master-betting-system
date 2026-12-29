# Leg diagnostic logging patch (not applied)

Logging-only addition so Strategy Lab Exp 191 / IDEA-247 can run a Kalshi-priced book_nb vs model_incumbent disagreement test on live combo legs. `book_nb`, `model_incumbent`, and `model_source` have not been stored on live legs since Nov 5. This also logs `ts_quote` (the Kalshi ask timestamp used for the leg) and `lead_h`. It does not change selection, pricing, gating, or model probabilities. Nothing in this folder has been applied to the live builder. No daemon was restarted.

The main_line patch (`38fe5c2ca`) is already live; this patch is against current HEAD (includes that commit) and leaves those fields alone.

## Fields and sources

On each combo leg dict that already carries `model_p` / `cal_use` into `data/real_kalshi_combos.jsonl` (pool candidates → build5 `U.append` → `place2.append_combo_row`):

| field | source | null when |
|---|---|---|
| `book_nb` | `engine.book_floor.QuoteIndex.fields(...)['book_nb']` — P(X ≥ k), same call as `scripts/daily_plan.py` list_a (the `bf=book_index.fields(...)` line). Over / YES scale; not flipped for NO legs. | no book line, lookup failure, or CBB (no Book-NB) |
| `model_incumbent` | Pre-blend model on that same P(X ≥ k) scale. In the live parlay path this is the YES-side served PMF probability (the analogue of daily_plan's `p_floor` before the blend). We do **not** re-run `floor_cal` (a different model than the ticket). | unavailable (CBB; NO legs with no stored YES incumbent — we do not invent `1 - model_p`) |
| `model_source` | `book_floor.blended(model_incumbent, book_nb, slate_date)[1]`, same function as daily_plan (`p_live, p_source = book_floor.blended(...)`). Typical values: `blend50(model,book_nb)`, `model`, `model (no book line)`, `none`. The blended probability is discarded and is **not** written onto `model_p`. | only if `blended` itself fails (then None) |
| `ts_quote` | ISO-8601 with offset for the Kalshi ask used on the leg: pool build `FETCH` / `built_pt`, or `ask_refetched_pt` after `refresh_asks.py`. | no fetch/refresh time |
| `lead_h` | Hours from `ts_quote` to scheduled game start (`tip`). | `ts_quote` or start missing |

## Files the patch touches

| path | change |
|---|---|
| `research/live_snipe/dec03_hp/leg_diag_log.py` | **new** helper |
| `research/live_snipe/dec03_hp/pool.py` | attach the five fields when a pool leg is built |
| `research/live_snipe/dec03_hp/build5.py` | copy them onto ticket legs (look up / fill if the pool row lacks them); CBB gets null book fields plus quote times |
| `research/live_snipe/dec03_hp/refresh_asks.py` | when an ask is refetched, set `ts_quote` (and `lead_h`) so the timestamp matches the ask used |
| `research/live_snipe/dec03_hp/cbbpool.py` | set `ts_quote` at the Kalshi fetch (book fields stay null) |

`place2.py`, `place_combo.py`, and `guards.py` are unchanged. `append_combo_row` already writes the full ticket record.

Index load stays the existing read-only `main_line_log.load_index` path. `MAIN_LINE_INDEX=0` skips database I/O. Lookup failures leave book fields null and do not abort the build.

## Apply (Bet Placer)

Takes effect on the **next `pool.py` + `build5.py` run after apply** (and on any `refresh_asks.py` / `cbbpool.py` run after apply). No daemon restart. Recheck the patch against the then-current tree first.

From the repository root:

```
git diff -- research/live_snipe/dec03_hp/build5.py research/live_snipe/dec03_hp/pool.py research/live_snipe/dec03_hp/refresh_asks.py research/live_snipe/dec03_hp/cbbpool.py
ls research/live_snipe/dec03_hp/leg_diag_log.py
patch -p1 --dry-run < research/codex_manager/leg_diag_logging/leg_diag_logging.patch
patch -p1 < research/codex_manager/leg_diag_logging/leg_diag_logging.patch
```

To revert an unchanged application: `patch -R -p1 --dry-run < research/codex_manager/leg_diag_logging/leg_diag_logging.patch`, then the same command without `--dry-run`.

## First slate it would apply to

Friday, December 4, 2026 NBA slate, once Bet Placer applies the patch and runs the builder before tip. First tip in the current Dec 4 forecast: ATL-PHI at 4:00 PM PT (then DAL-SA at 6:30 PM PT).

## Tests

```
cd /workspace/master-betting
PYTHONDONTWRITEBYTECODE=1 MAIN_LINE_INDEX=0 python3 -m pytest -q -p no:cacheprovider research/codex_manager/leg_diag_logging/test_leg_diag_logging.py
```

8 passed. The suite applies the patch only on temporary copies, never to the live tree. It checks `patch -p1 --dry-run` against HEAD, populated vs null field cases (including that `model_source` matches `book_floor.blended` and that the blended p is not stored as incumbent), and a frozen 3:00 PM PT Dec 3 `--dry` pick-identity run (livegate stubbed, `MAIN_LINE_INDEX=0`, no RFQ, no live-DB writes).

## Verified on this delivery

- `patch -p1 --dry-run` clean against current HEAD (`5d3496de6`, which includes `38fe5c2ca`).
- Frozen Dec 3 3:00 PM PT dry run: **n_sel=11, n_cand=11, n_u=160**, identical selected and candidate legs before vs after the patch.
- Live builder files were not edited; `leg_diag_log.py` was not created under `dec03_hp/`.
