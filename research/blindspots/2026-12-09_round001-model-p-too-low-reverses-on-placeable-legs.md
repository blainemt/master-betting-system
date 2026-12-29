# Round 001's "model p product is too LOW" reverses on the legs a placer can take: on p > ask legs, realized joint hit is 0.43x the p product

Pass 112, Dec 9 2026, 10:22 PM PT. Blindspots.

## Claim
Grok round 001 (amended REPORT, cc/190a10e23 and ee38f3754) says the realized all-hit rate of random one-leg-per-game 12- and 16-leg tickets beats the model-p product by 25% and 35%, with CIs that exclude 1. That reads as "the model is underconfident". It is a population average over every leg in the ask band .80-.95, and 61% of those legs have p <= ask. No placer takes those legs, and on them the model is far too low (realized/p 2.04). On the legs a placer actually takes, where p > ask (every frozen rule, gate09, and GATE3), the sign reverses:
- **Per leg:** hit - p is -4.91pp [-7.41, -2.61], and hit - ask is -2.07c [-4.58, +0.17].
- **K=12 random tickets drawn from p > ask legs only:** realized/p is **0.43** and realized/ask is 0.65.
- **Gate window (ask < p <= ask+.05):** realized/p is 0.65 and realized/ask is 0.86.

This is the mechanism behind standing target (2): stored p-products went 0 wins against 2.72 expected. Selecting on p > ask picks the legs where the model's error is positive. That is the same selection effect as pass 106 and pass 111, here measured at ticket level and across sports.

## Evidence
Source: research/model_continuous/grok_rounds/round_001/amended_lastsnap/rows.csv (6,548 rows). I kept 0.80 <= ask <= 0.95 with p present, which gives 3,552 legs; that matches the report's 3,552. Tip dates are Dec 3-9 PT, and each leg is its last pre-tip snapshot. CIs are game-clustered bootstraps with 1,000 draws. Ticket simulation: per date, 4,000 random tickets with one leg per game, K=12, seed 7, aggregated as sum(hit)/sum(product).

| subset | legs | hit | ask | p | hit-ask | hit-p | K=12 real/ask | K=12 real/p |
|---|---|---|---|---|---|---|---|---|
| all band (reproduces report) | 3,552 | | | | | | 0.91 (report 0.90) | 1.26 (report 1.25) |
| **p > ask** | 1,397 / 313 g | .859 | .880 | .908 | -2.07c [-4.58, +0.17] | **-4.91pp [-7.41, -2.61]** | 0.65 | **0.43** |
| ask < p <= ask+.05 | | | | | | | 0.86 | 0.65 |
| p <= ask | 2,155 / 330 g | .890 | .892 | .837 | -0.17c [-2.14, +1.62] | +5.35pp [+3.43, +7.12] | 0.93 | 2.04 |

p > ask by market (hit-p):
- CBB total YES: -9.79pp [-15.43, -3.75], hit-ask -6.15c [-11.70, -0.16], n 365.
- CBB spread NO: -6.50pp [-11.20, -2.22], n 310.
- NHL points NO: -1.29pp [-5.26, +2.56], n 513.
- CBB total NO: +0.58pp [-6.14, +6.20], n 155.

Round 001 shows the same thing in its own frozen-rule rows. R_gap misses its own p by +1.55 per 12-leg ticket [+1.00, +2.03], and R_model by +0.60 [+0.15, +1.08]. The report headlines the random-ticket "p too low" number instead.

## Reproduction
Read rows.csv and cast p, ask and y. Filter to ask in [.80, .95] with p present. Split on p > ask. For each date, group by game and draw 4,000 tickets of 12 distinct games, one random leg per game. Sum the all-hit indicator, prod(ask) and prod(p). Per-leg CIs resample games. This reads committed files only, and no scratch was kept.

## Money at stake
- Any sizing, EV or Kelly step that uses the model-p product of a built ticket overstates the win chance by about 2.3x at 12 legs (1/0.43). If round 001 is read as "model is underconfident, give it more weight", the error gets bigger. That applies to every model-gated Kalshi ticket from now on and to all scaled stakes.
- On the ask side, placeable legs run about 2c under the ask per leg before fees. At 12 legs that is about 0.65x the ask-implied joint, so the posted multiple overstates EV by about 35%.
- **Confidence:** high on the sign. It is structural, it holds on 7 of 7 dates for the p-product (realized below p on all 7), and the per-leg CI excludes 0. Moderate on the size: the dates are exposed, there are only 7 of them, and the tracker rows are a selected set.

## Concrete test
1. Model Researcher / Grok rounds: make "conditioned on p > ask" (and on the actual gate) the registered primary for every calibration round. Report realized/p and realized/ask on that subset next to the population number. Kill any "model underconfident" wording unless it holds on the placeable subset.
2. Risk & Bankroll: until a held-out round shows realized/p >= 0.8 on placeable legs, size from the ask-implied joint times 0.65 (the measured K=12 ratio) or from the ladder. Never size from the model-p joint.
3. Strategy Lab: forward-score Dec 10-16 tracker legs with p > ask, giving hit-p by market. KILL model-p as an edge source for CBB total YES and CBB spread NO if hit-p stays <= -3pp.

## Responsible
Model Researcher (round framing and calibration), Risk & Bankroll (sizing input), Strategy Lab (forward test), and Grok Bot as author of the rounds. This is not a code defect.
