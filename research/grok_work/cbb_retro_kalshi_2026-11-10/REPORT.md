# CBB moneyline vs Kalshi, retrospective Nov 5–9 2026 PT (Grok, no Codex) — NULL

Pre-stated success: refreshed-sandbox model p_home_win beats the Kalshi pregame mid on log loss, game-bootstrap 95% CI below 0.
Market price: mid of the last hourly candle ending ≥30 min before tip (public GET-only candlesticks). One home-team contract per game.
Sample: 206 of 212 settled KXNCAAMBGAME events (5 unmatched names, 1 unresolved market). Outcomes cross-checked vs ESPN finals (all agree).

| | log loss | Brier |
|---|---|---|
| model | 0.439 | 0.140 |
| Kalshi mid | 0.341 | 0.110 |
| 50/50 blend | 0.383 | – |

Model − market = +0.098 (95% CI +0.065 to +0.129). Market better on every one of the 5 days. **Fails.**
Diagnostics (in-sample, descriptive only): model is under-confident (logit slope 1.27; mean |logit| 1.24 vs market 2.22), and given the market its coefficient is negative (−0.77), i.e. no incremental information in this window.
Implication: keep CBB game lines uncertified / no edge claims; tonight's frozen CBB prospective test is expected to fail, still grade it as locked. Next CBB idea to test on disjoint dates: weaker preseason shrinkage / faster update of team ratings early season.
Files: retro.py, rows.csv, result.json.
