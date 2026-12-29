# Kalshi ticket-rule evaluation, out of sample (Grok Bot, Nov 12 2026 ~21:15 PT). Paper only, read-only.
Rules under test (adopted Nov 12 7:15 PM PT from Nov 10–12 evidence): 100x+; each game on one ticket per night; legs both model and Kalshi ≥75%; place ~T-90 with injury recheck.
OOS source **H** = every pregame leg on real Kalshi combo tickets Oct 21–Nov 5 (759 unique graded legs, 10 nights, 52 fully graded tickets; Kalshi public settlement; collect_history.py). These nights were NOT used to choose the rules.
Reference **N** = Nov 10–12 real legs (215 graded; in-sample). **P** = NBA prop frozen panels Nov 5–12 (15,822 priced side legs, 38 games, actual side asks).

## 1. Leg floor (70 / 75 / 80) — keep 75%, no change
- OOS hit tracks the Kalshi ask in every bucket of min(model, ask): <0.65 56.8% vs ask 57.3% (n=81); 0.65–0.70 74.4% vs 72.3% (n=43); 0.70–0.75 80.4% vs 77.2% (n=97); 0.75–0.80 83.0% vs 82.7% (n=153); 0.80–0.85 85.3% vs 85.9% (n=163).
- The Nov 10–12 "sub-70% legs hit 48%" collapse did NOT replicate out of sample. Panels agree: hit is 1–2 pts under the ask uniformly 0.60–0.85.
- Per-leg hit/ask ratio by floor (OOS): 70% 1.026 [0.984, 1.066]; 75% 1.024 [0.985, 1.062]; 80% 1.031 [0.994, 1.058]. Indistinguishable.
- What the 75% floor really does: it screens out model-over-market legs (only 5 of 438 OOS legs passing it had a ≥10-pt gap). Keep it.

## 2. Model-minus-market gap — strongest, replicated finding
- OOS legs with model ≥ ask+10 pts: n=32, hit 56.2% vs model 78.5% vs ask 64.6%. hit−model −22 pts, CI [−33, −14]. Nov 10–12: 1 for 4. Panels Nov 11: 68% vs model 87%.
- Legs with model ≥5 pts BELOW the ask: hit 90.1% vs ask 89.3% vs model 78.6% → the market is right, the model is too low.
- Ticket level (OOS): 0 wins of 52 tickets. Expected at model joint 4.97 wins (P(0) ≈ 0.7%); at Kalshi-ask joint 1.86 (P(0)=12.7%). **The model's joint is overconfident; the Kalshi-price joint is consistent with results.**
- RECOMMENDED CHANGE: (a) explicit drop of any leg with model − Kalshi ≥ 8 pts (the 75% floor almost always catches these, this makes it explicit); (b) report the "joint hit chance" at Kalshi prices × fill haircut, not the model joint.

## 3. Same game across tickets — keep, but it does not raise hit chance
- Same-game leg pairs have positive miss correlation: OOS standardized corr +0.048 [+0.010, +0.098] (2,851 pairs); Nov 10–12 +0.134 [+0.021, +0.345]. Different-game pairs ≈ 0 (−0.006).
- But EV per ticket is unchanged by sharing. Sim (3 tickets × 17 legs at 80%, ρ=0.13): P(≥1 win) 6.58% shared vs 6.56% disjoint. The rule cuts "one game kills every ticket" variance only. Keep it (cheap), don't expect it to change results.

## 4. Leg count vs hit chance at 100x after the RFQ haircut
- 100x all-in needs ~109x posted (fill ≈ 91.4%). If legs are fairly priced, P(win) = 0.91% and EV = $0.914 per $1 **no matter how many legs**. Leg count only changes how per-leg errors compound.
- Panels (props): cost of payout k = ln(hit)/ln(ask) (1.0 = fair, higher = worse): legs 0.70–0.85 k=1.06 [0.97, 1.16] → 100x win 0.68% with ~24 legs; legs ≥0.85 k=1.32 [1.10, 1.55] → 0.21% with ~75 legs. Difference +0.25 [+0.03, +0.49].
- Caveat: post-hoc on the panels, and the real-ticket game-line legs (H) do not show it (≥0.85 legs k≈1.05). → Pre-registered as hypothesis H-CEIL for Nov 13+ (PREREG_NEXT.md), not a rule change yet.

## 5. Placement ~T-90 — not yet testable
No historical variation in placement time with graded outcomes. Pre-registered: log each placed leg's ask at build and at T-90/T-5 to measure drift.

## Bottom line
At 100x with honest prices the win chance is ≈0.7–0.9% per ticket and EV ≈ −10% to −30% per dollar; no leg floor changes that. The rules that matter are the ones that avoid the model's known overconfidence (gap filter, Kalshi-price joint). No evidence any rule makes these tickets +EV.
Files: analyze.py → analysis.json, analyze2.py → analysis2.json, panels.py → panels.json / panels_k.json.
