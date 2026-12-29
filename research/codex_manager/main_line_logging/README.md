# Main-line logging patch (not applied)

Logging-only addition so the live Kalshi NBA points paper ledger (`research/model_continuous/live_points_ledger_2026-12-04/`, commit `71f9f0448`) can assign main-line and distance arms. It does not change selection, pricing, gating, or model probabilities. Nothing in this folder has been applied to the live builder. No daemon was restarted.

## What it writes

On each combo leg dict that already carries `model_p` / `cal_use` into `data/real_kalshi_combos.jsonl` (build5 `U.append` → `rfqs.json` `legs` → `place2.append_combo_row`):

- `main_line` = `book_nb_anchor['line']` from `engine.book_floor.QuoteIndex` (float), or `null` if there is no book anchor
- `dist_below_main` = `main_line - alt_k` (`alt_k` is the integer contract strike already stored as `k` / `line`), or `null` if there is no anchor or no `alt_k`

CBB game-line legs get both fields as `null` (no player-prop book anchor). Missing coverage is never invented. The helper does not call `book_floor.blended` and does not use `book_nb` as a gate.

## Files the patch touches

| path | change |
|---|---|
| `research/live_snipe/dec03_hp/main_line_log.py` | **new** helper (`fields`, `fields_from_index`, `for_pool_leg`, read-only `load_index`) |
| `research/live_snipe/dec03_hp/pool.py` | attach the two fields when a pool leg is built |
| `research/live_snipe/dec03_hp/build5.py` | copy them onto ticket legs (look up if the pool row does not already have them) |

`place2.py`, `place_combo.py`, `guards.py`, and `cbbpool.py` are unchanged. `append_combo_row` already writes the full ticket record, so the new keys flow into `data/real_kalshi_combos.jsonl` once a patched `build5.py` run is placed.

`QuoteIndex.from_connections` is opened **read-only** (`file:...?mode=ro`) on `data/master.db` and `data/snapshots.db`, the same pattern as `scripts/daily_plan.py`. Set `MAIN_LINE_INDEX=0` to skip database I/O (tests / identity dry runs). A lookup failure leaves the fields `null` and does not abort the build.

## Apply (Bet Placer)

Takes effect on the **next `pool.py` + `build5.py` run after apply**. No daemon restart. Recheck the patch against the then-current tree first.

From the repository root:

```
git diff -- research/live_snipe/dec03_hp/build5.py research/live_snipe/dec03_hp/pool.py
ls research/live_snipe/dec03_hp/main_line_log.py
patch -p1 --dry-run < research/codex_manager/main_line_logging/main_line_logging.patch
patch -p1 < research/codex_manager/main_line_logging/main_line_logging.patch
```

To revert an unchanged application: `patch -R -p1 --dry-run < research/codex_manager/main_line_logging/main_line_logging.patch`, then the same command without `--dry-run`.

The current builder folder is still `research/live_snipe/dec03_hp/` with `DATE` / `slate_date` hardcoded to 2026-12-03. After apply, use the same builder scripts Bet Placer already uses for the next slate (update the date as usual). The logging starts with that next run.

## First slate it would apply to

Friday, December 4, 2026 NBA slate, once Bet Placer applies the patch and runs the builder. In the current `data/predictions/nba_2026-12-04.json` forecast the listed tips are ATL-PHI at 4:00 PM PT and DAL-SA at 6:30 PM PT (2 games in that file as of 1:20 AM PT Dec 4; later additions to the forecast would also be logged if they go through the patched builder).

## Tests

```
cd /workspace/master-betting
PYTHONDONTWRITEBYTECODE=1 MAIN_LINE_INDEX=0 python3 -m pytest -q -p no:cacheprovider research/codex_manager/main_line_logging/test_main_line_logging.py
```

13 passed. The suite applies the patch only on temporary copies, never to the live tree. It checks `patch -p1 --dry-run` against HEAD, sample-leg `main_line` / `dist_below_main` (and nulls when there is no anchor), and a frozen 3:00 PM PT Dec 3 `--dry` pick-identity run (livegate stubbed, `MAIN_LINE_INDEX=0`, no RFQ, no live-DB writes). Selected and candidate legs were identical to unpatched HEAD; injecting a synthetic book anchor filled the two fields on a selected NBA leg and still left the pick set unchanged.

## Verified on this delivery

- `patch -p1 --dry-run` clean against current HEAD (`a04148043`).
- Live `build5.py` and `pool.py` were not edited; `main_line_log.py` was not created under `dec03_hp/`.
