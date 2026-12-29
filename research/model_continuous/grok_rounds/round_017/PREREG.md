# Round 017 PREREG — do NHL assists NO legs hit less often than their asks, vs NBA points / NBA threes / NHL points NO at the same price?
Written 2026-12-15 ~10:45 PM PT, before any outcome was joined to a price for this question. Paper only.

## Why
From research/live_tracker/blaine_open_won_learn_2026-12-15.md (queued in NEXT_TEST_NHL_ASSISTS.md): on Dec 15 the tickets still alive or sold early (OT736F, OXWOEE, PKOKQD) had no NHL assists NO legs; both losses (XBAD4OJFS, VMKJSAQWU) died on one (Schaefer 2+ assists NO, Eklund 1+ assists NO). One night only, so test over the season's settled legs.

## Data (frozen)
- Universe: every Kalshi settled market in series KXNHLAST (NHL assists), KXNHLPTS (NHL points), KXNBAPTS (NBA points), KXNBA3PT (NBA made threes), pulled from the public GET /markets?series_ticker=..&status=settled. This is the full listed universe, not only legs our logger picked (the forward tracker never logged NHL assists).
- Tip = ESPN scheduled start of the matching game (event ticker date is the ET date; all 481 NHL and 383 NBA events matched). Kalshi occurrence_datetime is NOT tip (it sits ~3 h after start). Regular season only (ESPN season type 2); preseason dropped.
- EXPOSED sample: games with ET date Oct 7 – Dec 14 2026 that are final. HELD-OUT: Dec 15 onward (Dec 15 is the night that generated the idea, and DEN@POR was still in progress at prereg time). Not scored this round.
- Price: Kalshi public 1-minute candlesticks (batch GET /markets/candlesticks). Quote = last candle with end_period_ts <= tip − 5 min (the book often widens in the final minutes before the scheduled start). If no candle exists in [tip − 3 h, tip − 5 min], look back to tip − 26 h. NO ask = 1 − yes_bid close; NO bid = 1 − yes_ask close; NO mid = average.
  Validation done before prereg (prices only): candle NO ask/bid at the forward-tracker logged_at matched the tracker's logged NHL points NO ask/bid exactly on 12/12 sampled legs.
- Stale: quote age = (tip − 5 min) − candle end. Report the share with age > 3 h; primary keeps all quotes with a price, sensitivity drops age > 3 h.
- Outcome: y = 1 if market result == "no" (NO leg wins). Drop result "scalar" (player never played / fair-price settlement) and anything not yes/no. Count printed.
- Drop markets with no pre-tip candle, yes_bid missing or 0 (no NO offer), or NO ask >= 1.
- Family: NHL_AST_1 (KXNHLAST suffix 1), NHL_AST_2 (suffix 2), NHL_AST_3+ (suffix >= 3, descriptive), NHL_PTS (all KXNHLPTS rungs), NBA_PTS (all KXNBAPTS rungs), NBA_3PT (all KXNBA3PT rungs).

## Cohorts
- PRIMARY price window: NO ask in [0.60, 0.97] (covers the Dec 15 legs: 1+ assists 64.5–79.5%, 2+ assists ~86.5%, points/threes ~80–90%).
- SECONDARY: NO ask in [0.80, 0.97] (the 10–50x ticket band).
- Bands for price matching: [0.60,0.70), [0.70,0.80), [0.80,0.86), [0.86,0.92), [0.92,0.971).

## Statistics
- Per family: legs, games, dates, hit rate, mean NO ask, mean (y − ask) and mean (y − mid), with 95% CIs from a game-clustered bootstrap (4,000 reps, seed 17) and from a date-clustered bootstrap (same reps).
- Same-price comparison: D(F vs C) = sum_b w_b [mean(y−ask | F, b) − mean(y−ask | C, b)] / sum_b w_b, over bands b where both have legs, w_b = legs of F in band b (standardizes the comparison family to F's price mix). C = pooled NBA_PTS + NBA_3PT + NHL_PTS. Also F vs each comparison family separately (descriptive).
- Bootstrap for D resamples games (and separately dates), recomputing band means.

## Tests
- H1 (1+ assists): D(NHL_AST_1 vs pooled C) < 0.
- H2 (2+ assists): D(NHL_AST_2 vs pooled C) < 0.
- Verdict per H, primary window:
  - SUPPORTED (exposed): D < 0 with the game-clustered 95% CI upper bound < 0 AND the date-clustered upper bound < 0.
  - FALSIFIED: the game-clustered D 95% CI lower bound > −1.0pp (a shortfall bigger than 1pp vs the comparison families is ruled out). Otherwise INCONCLUSIVE.
  - TOO SMALL: if the assists family has < 100 legs or < 20 games in the window, no verdict; report counts.
- Also report the assists family's own y − ask (is it below its ask at all, regardless of comparison).
- Secondary window [0.80, 0.97]: same D, descriptive, cannot overturn the primary.
- Sensitivity: drop stale quotes (age > 3 h); y − mid instead of y − ask (separates spread from mispricing).

## Decision
Exposed only. No ticket change unless a held-out test (Dec 15–21, same code, frozen now) supports it. Promotions: 0.
