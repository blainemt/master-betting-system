# T2 — L30 cash-out path inventory (read-only, round 055)
Checked non-protected files only. No protected database opened, no process touched, no quote requested.

| source | what it holds | usable for a paper cash-out rule on exposed slates? |
|---|---|---|
| research/live_game/capture/YYYY-MM-DD.jsonl (Dec 9–15) | ESPN in-game state (score, clock), no Kalshi prices; the logger never calls Kalshi | no |
| research/live_game/capture/joined/ | those states joined to Kalshi game-line quote batches from master.db, sparse (a few batches per game), game lines only, no props, no combos | no: not leg bids for prop combos, and derived from a protected database |
| research/live_tracker/history/*.json | combo rows with model hit_pct and won/lost/open counts | no: hit percentages, not sell prices |
| research/live_tracker/ot736f_study/candles_1m.json | 1-minute candles for Dec 15 legs | no: Dec 15 or later |
| research/strategy_lab/exp115_cache/ (89 files) | 1-minute candles, but each window is only 30 minutes, Nov 21–29, 25 of 89 are NHL points | no: too short and too few legs to rebuild a combo path |
| research/web_scout/scout318b_candle_cache.json (6,199 markets) and scout319_candle_px_cache.json (3,415) | hourly candles, Dec 3–10; series NCAAB spread/total/game, NHL points, NBA points/rebounds/threes/assists; 319 adds two price fields (likely bid/ask) | not for combos: hourly, 8 dates, no combo markets, and legs of real combo tickets are not matched to these markets |

No combo bid history and no combinable leg bid path covering a combo's legs through the game was found for exposed slates before Dec 15.

Call: cash-out is UNTESTABLE from non-protected files. Stop the L30 branch unless a new non-protected source of combo bids or full leg bid paths appears.
