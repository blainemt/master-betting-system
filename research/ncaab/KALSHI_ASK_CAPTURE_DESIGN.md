# Design: pre-tip Kalshi ask capture for NCAAB (paper only)

Written 2026-12-01, America/Los_Angeles. Design only. **Do not modify live recorders, kalshi_refresh_loop, capture_game_lines.py, or the running CBB PIDs 2974746 / 2974765.** Do not write to master.db, snapshots.db, odds_hist.db, pm.db, or `data/cbb/`. No bets, no RFQs, no auth, no /portfolio /orders /rfq.

This exists because official-model T0 n_ask is 0, and coefficient tests cannot be promoted without real pre-tip asks. A related shadow protocol already exists at `research/cbb_track_2026-11-30/PREREG_SHADOW.md` (GAME/SPREAD/TOTAL only, frozen travel-track model, no daemon). This design extends that idea to the **official rebuilt model** and to alt / 1H / team-total series, with writes only under `research/ncaab/capture/`.

## Goal

For every unstarted NCAAB game we can map, record **before tip**:

1. Official model p (and mean/sd) at each offered strike, computed with no Kalshi or book prices in the inputs.
2. Then, in a second step, the public Kalshi yes_bid, yes_ask, sizes, mid, volume, ticker, strike, series, observed_at.

Eligible scoring rows require `observed_at < start_utc` for both the forecast and the quote, `0 < yes_bid <= yes_ask < 1`, and a settled yes/no later. That is what makes n_ask>0 real.

## Series to pull

| Series | Family | Why |
|---|---|---|
| KXNCAAMBGAME | winner | Main moneyline, two sides. |
| KXNCAAMBSPREAD | spread + alt spreads | Last-ask file already has a median of 11 strikes/event. This is the alt-spread test bed. |
| KXNCAAMBTOTAL | total + alt totals | Median 14 strikes/event. Primary bed for coaching_pace. |
| KXNCAAMB1H | 1H moneyline | Not in kalshi_pregame_prices.parquet. |
| KXNCAAMB1HSPREAD | 1H spreads | Same. |
| KXNCAAMB1HTOTAL | 1H totals | Same. |
| KXNCAAMBTEAMTOTAL | team totals | Same. One-off Exp 54 file exists through Nov 28 only. |

Do not invent other series names. Those seven are the ones already observed on disk (college_pregame + exp54 parquet + data/cbb/kalshi 1H snapshots).

## Process (price-free custody, same order as PREREG_SHADOW)

Each run, UTC hour `run_id=YYYY-MM-DDTHH`:

1. Build the unstarted slate from public ESPN scoreboards written only under `research/ncaab/capture/scoreboards/`, plus on-disk `data/cbb` **read-only** (games/features/current_predictions). Do not write into `data/cbb`.
2. Compute official model means and contract probabilities with `research/cbb/model.py` (`gt_probability` / `eq_probability`, official calibration). Write and fsync `research/ncaab/capture/forecasts.jsonl`. No Kalshi URL and no Kalshi cache read is allowed before this fsync.
3. Public GETs only: `https://api.elections.kalshi.com/trade-api/v2` event and market endpoints, no credentials, 45s timeout. Reuse the bounded GET helper pattern in `research/cbb_track_2026-11-30/shadow_capture.py` and `research/college_pregame_2026-11-28` collectors. Cache under `research/ncaab/capture/http_cache/` only.
4. Append `research/ncaab/capture/quotes.jsonl` with bid, ask, size, mid, volume, observed_at, start, ticker, event_ticker, series, strike, side, game_id, run_id. Mid = (bid+ask)/2 when 0 < bid <= ask < 1. NO ask = 1 − YES bid.

Idempotent on `(run_id, ticker, side)` for quotes and `(run_id, game_id)` for forecasts. Last complete pre-start forecast and last complete pre-start quote are the scoring pair.

## Cadence and limits

- Single-shot entry point, safe to schedule hourly, **no in-script daemon**:
  `cd /workspace/master-betting && /usr/bin/timeout 15m python3 research/ncaab/capture/capture_asks.py --once`
- Timeout every HTTP call at 45s. Cap requests per run (start at 200; 1H + team totals + alt ladders are larger than the old 80-request shadow cap). If the cap binds, prioritize games starting inside 24 hours, then GAME/SPREAD/TOTAL, then 1H/TEAMTOTAL.
- Log to `research/ncaab/capture/capture.log`.
- Independent of pid 2974746, pid 2974765, live game_lines capture, :8787, forever2, stall_watchdog, recorder.

NCAAB listing wave is typically previous afternoon for spreads/totals. Hourly from late morning PT through tip is enough; do not attach this to the NBA 15-minute recorder.

## Mapping and quality flags

- Map event_ticker to ESPN `game_id` the same way college_pregame / shadow_capture already do (date token + two team names). Log unmatched events; do not force a join.
- Record `ask_spread_cents`, `volume`, and a `usable` flag (two-sided, spread <= 6c, volume > 0) for liquidity description. Usable is not an eligibility gate for n_ask (n_ask only needs a finite ask before tip). Strategy Lab Exp 50/53 already showed NCAAB books are wider than NBA and that open books of 18–32c are expensive; do not re-test entry timing here.
- Store official `model_id` + hashes of `research/cbb/model.py`, `data/cbb/production_calibration.json`, and `data/cbb/model_config.json` on every forecast row.

## What this is not

- Not a change to `scripts/capture_game_lines.py` (that loop is DK via ESPN, and it is already running).
- Not a change to `recorder/kalshi_alt.py` SERIES (adding NCAAB there would touch the live refresh).
- Not a close-price backfill of `closing_lines.parquet`.
- Not a license to grade or retune nightly. Scoring waits for the preregistered look in `PREREG_COACHING_PACE_TOTAL_ALTS.md` and `PREREG_FACTORS_VS_KALSHI_ASK.md`.

## Implementation owner

Codex, via the request in `CODEX_MANAGER_REQUEST.md`. Implement the script under `research/ncaab/capture/`, add a dry-run, and only then schedule `--once` hourly if the dry-run writes only under that folder and respects custody order. Do not start it from this audit.
