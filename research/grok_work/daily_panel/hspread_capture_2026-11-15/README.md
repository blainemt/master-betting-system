# H_SPREAD Nov 15 capture (prereg PREREG_SPREAD_2026-11-14.md)
Captured 2026-11-15 15:30:03-15:30:09 PT, public Kalshi GETs only (fetch.py/fetch_aux.py copied from the Nov 14 capture, date token changed only). markets_raw.json sha bbd9f2dc (3,576 markets). Spread markets: NBA 265 (8 games), NHL 20 (5 games). Paper only, no orders/RFQs.
score.py copied but not run (needs Nov 15 schedules/game_forecasts); settlement only needs markets_raw + capture time.
Next: settle via Kalshi API after finals, pregame rows only (start_utc > capture time), add to the Nov 14-16 H_SPREAD pool.
