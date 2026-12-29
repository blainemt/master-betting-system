# Exp 40 PREREG: scout-2026-11-30-86 (NBA extreme-path / blown-lead tail) on Kalshi game-winner prices
Written 2026-11-30 ~18:20 PT, BEFORE any in-game candles were fetched or any outcome was joined to them.
Paper/research only. Read-only public Kalshi GETs (settled markets + 1-min candlesticks). No orders, RFQs, auth, daemons, live DBs.

## What is testable on disk / via public GET
- Our model has NO NBA moneyline/spread probabilities in k_legs (NBA rows are props only), so the "model >= 0.90" arm of #86 is NOT testable. Parked.
- The paper's core claim (first crossings of 0.95 win prob in NBA lose more often than implied; NFL no departure) IS testable against Kalshi's own price: in-game KXNBAGAME 1-min quotes, NFL and NHL as controls.
- Pregame arm: Kalshi pregame favourite >= 0.80/0.90 at S-2 (exp37 cache) loss rate vs implied.

## Universe
Events matched by exp37_match.load() (ESPN regular season, Kalshi occurrence - S = 3h +- 6 min), game dates Oct 1 - Nov 29 2026.
Home-team YES market only (one per event); away price = 1 - home price.
In-game window: candles from S to S + 4h (NBA/NHL), S + 4.5h (NFL), period 1 min.

## Definitions (primary)
- Quote valid: bid and ask present, 0 < bid <= ask, ask - bid <= 0.05. mid = (bid + ask)/2.
- Leader at minute t: home if mid >= theta, away if mid <= 1 - theta. FIRST valid crossing per game only, t >= S + 5 min (avoid pregame residue).
- Primary theta = 0.95. Secondary 0.90, 0.97.
- Implied loss q = 1 - leader mid at crossing. Observed L = 1 if leader team's market settled NO.
- Excess E = L - q (pts). Game-level; aggregate = mean over games.
- FADE trade: buy the trailing team at ITS ask at the crossing minute (= 1 - home bid if home leads, else home ask), fee 0.07 p(1-p) per contract; P&L = L - p_trail - fee.
- FOLLOW trade: buy leader at its ask; P&L = (1-L) - p_lead - fee.

## Split / inference
TRAIN game dates Oct 1 - Nov 14; HOLDOUT Nov 15 - Nov 29. Day-cluster bootstrap, B = 2000, seed 40, 95% percentile CI.

## Decision rules (fixed now)
- SUPPORT (NBA tail excess real on Kalshi): NBA HOLDOUT E at theta .95 > 0 with CI > 0 AND TRAIN E > 0.
- TRADEABLE: additionally NBA HOLDOUT FADE P&L CI > 0. Anything less = not tradeable.
- KILL (on Kalshi price): NBA ALL-period E CI includes 0 and point estimate <= +1 pt, OR HOLDOUT E < 0.
- Otherwise NOT CONFIRMED.
- NFL/NHL are controls; they do not affect the verdict, only interpretation.
- Pregame arm (S-2 favourite >= 0.80 by mid): descriptive only, reported with CI; no verdict (n small).

## Known weaknesses (written up front)
- 1-min candle close is a snapshot; crossings can be brief and thin. Spread filter mitigates.
- Low expected n: maybe 40-60% of NBA games cross .95 before the final minutes, and many late crossings are near-certain. Expected loss rates ~1-3%, so n ~ 100-150 crossings gives SE ~1-1.5 pts: only a big effect can be detected.
- Kalshi in-game is not what we bet (we bet pregame). Relevance to real bets is indirect: it tests whether NBA margins are fatter-tailed than the market prices.
