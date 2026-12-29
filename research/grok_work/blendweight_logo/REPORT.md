# Blend weight by market extremity, LOGO by date (Nov 5/6/7/10) — model weight collapses to ~0 (Grok Bot, 2026-11-11 ~00:19 PT)
Pre-stated: logit blend weight on model, per bucket |m-0.5|<0.15 / >=0.15, fit on 3 dates, applied to 4th.
- vs fixed 50/50: wins 4/4, pooled dLL -0.0055 (CI -0.0091..-0.0024) -> success=true, BUT only because fitted w is 0.00–0.08 (i.e. it becomes the market).
- vs market alone: wins 0/4, dLL +0.0002 (CI 0.0000..+0.0004) -> success=false.
Interpretation: on 5,145 frozen prop lines / 24 games, the model adds no held-out information beyond the Kalshi mid in either bucket.
For prop pricing the market itself is the best estimate; 50/50 is dominated by market-only. Any "model edge" prop pick vs these quotes is
not supported by held-out data. Next: look for edge only in conditional slices pre-registered on Nov 11 (late injury news, stale quotes),
not in the global model.
