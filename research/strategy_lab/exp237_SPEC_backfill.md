# Exp 237 SPEC (hash-locked in exp237_SHA256.txt BEFORE scoring): IDEA-309 read-only backfill of placed tickets lacking a leg list
Paper only. Script exp237_backfill.py (`list`, `fetch`, `score`). Output ONLY to research/strategy_lab/exp237_backfill/ (never data/, never the live combos file). No Kalshi auth, no orders: public unauthenticated GETs on api.elections.kalshi.com only. scripts/results_grading/append_leg_grades.py is not run or edited; only its documented read pattern (market.mve_selected_legs from /trade-api/v2/markets/<combo>, falling back to /historical/markets/<combo>) is reimplemented.
## Ticket list
Placed ticket = same definition as Exp 233 (jsonl accept_fill / accept_fill_reconstructed row, or placed row with order_id; rows with row_type "leg_grades" skipped). LACKING = placed ticket with no leg list from data/real_bets/*.json receipts, research/live_snipe/*/placed*.json, or jsonl rows carrying legs (exact exp233 collect() logic). Count verified and reported (routine estimate ~225).
## Fetch
For each LACKING combo ticker: mve_selected_legs ([event_ticker, market_ticker, side]). Ask at placement from public 1-minute candlesticks (/trade-api/v2/series/<series>/markets/<leg>/candlesticks, period 1): yes side ask = last candle with end_period_ts <= placement time, yes_ask close; no side ask = 1 - yes_bid close of that candle. Placement time = placed_at (else ts) of the jsonl row. Legs with no candle at/before placement get ask = None (unpriceable, reported). Leg outcome: public market result (exp225 settle, same as Exp 233); scalar/void/unfinalized legs dropped from hit stats and counted.
## p-less marking
A backfilled leg is p-LESS unless its (ticker, side) is also in the Exp 233 placed set with a model_p (then marked p-present, with that model_p; counted separately). All other legs have no model p and are marked p-less; this backfill supports hit-vs-ask only, never veto tests.
## Scoring (descriptive, every cell counted in m)
Unique legs (ticker, side) across the backfilled tickets, excluding legs already in the Exp 233 placed set to avoid double counting (reported separately). For priced and settled legs: n, games, date_min/date_max/n_days, hit, mean ask, hit-ask, e at ask after fees (game-clustered bootstrap CI as exp225). Cells: all priced legs; ask >= .80; by sport (series prefix); by ask band .50-.80, .80-.86, .86-.92, .92-.99. No hypothesis test, no verdict beyond descriptive hit-vs-ask.
## Files
Raw dumps (mve legs, candle cache) go to exp237_backfill/raw/; anything over 5 MB is not committed (.gitignore'd by name in this folder) and its sha256 is written to exp237_backfill/RAW_HASHES.txt. Committed: the compact legs table, results json/md.
## m
Registry count added after Exp 236.
