# Model disagreement vs later Kalshi prop movement (CLV) — small real signal, not tradable (Grok Bot, 2026-11-11 ~01:00 PT)
Pre-stated (run.py docstring): slope of delta=(last pre-tip mid − frozen mid) on x=(model p − frozen mid) > 0 with game-cluster CI > 0, and > 0 on every date with closing data.
- Dates with closing quotes: Nov 5 (475 rows/2 games), Nov 6 (1,984/9), Nov 10 (1,421/6). Nov 7 has no quotes after the freeze.
- Slopes: +0.210, +0.008, +0.095; pooled +0.069 (CI +0.024..+0.113), 3,880 rows / 17 games → success=true.
- Control (control.py, pre-stated): add baseline b = mean of earlier same-day mids − m0 to absorb mid-noise reversion. Model slope s1 = +0.051 (CI +0.012..+0.091) survives; baseline s2 = +0.110 (CI +0.003..+0.272).
Interpretation: about 5% of the model–market gap closes before tip, so the model carries a little information the market prices later. Economically tiny:
mean |gap| 0.06, 90th pct 0.13 → expected move ≈0.3–0.7¢, far below Kalshi spread/fees. Consistent with the outcome test (optimal outcome weight ≈0):
the info is mostly in the closing line already. Caveats: 17 games, retro, Nov 6 slope near 0, quotes are asks (no-vig mid), pregame flag trusted with tip−5min cutoff.
Next: prospective confirmation on Nov 11 (frozen ~noon, close = last quote ≤ tip−5min), same pre-stated criteria; also test whether the effect is concentrated
in large gaps (|x|≥0.10) where movement could exceed a 1¢ tick.

## Large-gap slice (exploratory retro, largegap.py, ~01:05 PT)
Signed move toward model vs crossing cost (half the frozen over+under ask overround), 17 games:
- all 3,880: +0.36¢ (CI +0.09..+0.62) vs half-spread 2.39¢
- |gap|≥0.10, 694: +0.90¢ (CI +0.29..+1.52) vs 3.31¢
- |gap|≥0.15, 272: +1.50¢ (CI +0.33..+2.79) vs 4.53¢
Move grows with gap but stays ~⅓ of the crossing cost in every slice → not tradable as CLV. Wider spreads on big-gap lines eat it.
