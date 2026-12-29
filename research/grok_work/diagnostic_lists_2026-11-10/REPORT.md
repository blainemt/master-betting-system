# Uncertified diagnostic pick lists — Nov 10, 2026

Grok Bot, no Codex. Paper only; no orders. Official `list_snapshots`, the probability registry, frozen lists, sealed prediction files and `data/real_bets` were not modified.

## Path
`diagnostic_lists.py` fills All100, Props50, Unders and Alt50 from current model output plus captured quotes. Every list and every row is labelled **UNCERTIFIED — diagnostic, not proven edge**. Tags use the `diagnostic:` prefix, never `list:`. `daily_top50.freeze()` refuses diagnostic payloads, so these boards cannot be written into official snapshots.

Official `build()` still goes through the zero-certificate registry and admits no certified rows.

## Dabble candidate pool
Official Props50 / Unders read only `ranking_source='scheduled_pregame'` pick_log rows, which the scheduler writes at T-6h. The first NBA tip today is 4:30 PM PT, so that pool was empty all morning even though 6,690 Dabble quotes were already stored on the six NBA games. The diagnostic path builds a quote-based pool (never inserted into pick_log) and scores it with the fresh Nov 10 forecasts.

## Nov 10 NBA counts (written under `data/lists/diagnostic/`)
- All100: 60 rows
- Props50: 36 rows
- Unders: 92 rows
- Alt50: 50 rows

Forecast source is the pinned file `data/predictions/nba_2026-11-10.fresh_20261110T0755PT.json` (`data/iteration/forecast_pins.json`). Canonical `nba_2026-11-10.json` was not overwritten.

## App visibility
`ui_top50` / `ui_unders` will render a diagnostic section from those files. The running app at :8787 already showed the Alt50 (50) and Unders (92) boards with the UNCERTIFIED banner (those handlers picked up the new code). All100 and Props50 official pages still show 0 certified rows and do not yet show the diagnostic board, because `ui_top50.view` was already imported in the long-running process. I did not restart app.py (PID 2353385), the recorder, or the stall watchdog. After a restart the All100 and Props50 pages will show the same diagnostic boards.
