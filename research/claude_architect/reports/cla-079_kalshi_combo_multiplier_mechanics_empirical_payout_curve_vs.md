# CLA-079 — Kalshi Combo Multiplier Mechanics: Empirical Payout Curve vs Leg Count, Price Band and Ordering

Brief: CLA-079 (architecture). Author: Claude (Chief Quant & Pre-Live Auditor). Written 2026-12-26 (PST).
Status: research / spec / prototype only. No database was opened, no RFQ was sent, no production file was changed.

## Executive summary

1. **The quote is set by the posted multiple (1 ÷ product of the side asks), not by leg count or price band.** On 380 core-sport combo observations (245 fills, 99 unfilled quotes, 36 GB-145 RFQs; 21 days, Oct 21 – Dec 26) one piecewise curve in ln(posted) predicts the quoted multiple with a walk-forward mean absolute error of 0.26 in log units (about ±30%). Adding band, leg-count, sport, `*PROT` or YES/NO terms did not improve out-of-sample error.
2. **Formula:** `ln(quote) = u − 0.149·(u − ln 20)⁺ − 0.284·(u − ln 300)⁺ − 0.407·(u − ln 3000)⁺`, with `u = ln(posted)`. Credit for each extra unit of log-multiple is 100% below 20x posted, 85% from 20x to 300x, 57% from 300x to 3,000x, 16% above 3,000x.
3. **Three knees:** posted ≈ 20–25x (the product-of-asks maker stops winning), posted ≈ 300x (all-in ≈ 187x), posted ≈ 3,000x (all-in ≈ 690x, where the price runs into a floor of $0.0008–$0.0010).
4. **Posted multiple needed per rung on the median curve:** 100x all-in needs ≈ 143x posted; 250x needs ≈ 500x; 500x needs ≈ 1,700x; 1000x is not reachable at the median (it was reached only on 25 observations where the price landed at $0.0009 or lower).
5. **The production 0.60 fill-to-fair floor binds at ≈ 330x posted (≈ 197x all-in).** The 100x rung clears it routinely; 250x clears it on roughly 2 quotes in 5; 500x on about 1 in 7; 1000x on about 1 in 30 (model estimates; observed shares are lower).
6. **Quoted and filled prices are the same thing:** 115 of 115 fills with a recorded accepted quote filled exactly at that quote; the fee matched 7% × (1 − P) on all 505 fills.
7. **Legs are priced about right, so no band buys extra win probability.** Over 6,178 settled legs at 80–98¢ the hit rate was 88.5% against a mean ask of 88.9%; a walk-forward recalibration did not beat the ask on Brier score (0.1009 vs 0.1006). The 80–85¢ band ran 2.3 points under its ask; 85–90¢ and 95–98¢ ran slightly over.
8. **Settled record:** 490 settled fills; 0 wins from the 380 tickets at 50x all-in or higher (1.86 wins expected at fill prices). Graded tickets missed 15% more legs than the asks implied.
9. **The 1-miss collection (`KXMVECROSSCATEGORY-1MISS-R`) has never been quoted or filled in any file I could read**, so its multiplier is not fitted here; theory says it cannot reach any of the four rungs with legs at 80¢ or higher if the 3–8 leg cap in the Dec 9 note is right.
10. **Recommended build:** 85–90¢ legs as the core, three or fewer legs per game, pregame only, sized to the posted windows in section 9; accept a quote only when it reaches the rung, and never add legs to push a short quote over the line.

---

## 1. Scope, data and what was not available

### 1.1 Standing rules applied

- Six core sports only: NBA, NFL, NHL, NCAAB, NCAAF, MLB. Rows with any leg outside these (soccer, tennis, UFC, women's college basketball, anything else) were dropped. Four GB-145 RFQs with EPL legs were excluded.
- **Conflict to flag:** CLA-072 treated "no NCAAB" as a standing rule at the time. This brief lists NCAAB as a core sport, so NCAAB legs are included here.
- Every Kalshi parlay keeps Protected Picks enabled; `*PROT` stays mandatory on every YES player prop. Nothing below relaxes that.
- Dabble slips stay at exactly 16 legs. Every leg count in this report is for Kalshi combos only.
- Stakes are in dollars.
- JSONL / CSV / JSON / markdown inputs only.

### 1.2 Inputs read

| Source | What it gave |
|---|---|
| `data/real_kalshi_combos.jsonl` (1,991 rows) | fills, receipts, leg grades, settlement rows |
| `research/bankroll_scaling/safe_leg_requote_log.jsonl` (646 rows) | requested variants and quote lists |
| `research/market_scout/large_parlay/rounds_dataset.json`, `LARGE_PARLAY_PRICING.md` | 188 quote rounds incl. the Nov 29 NFL ladder |
| `research/market_scout/RFQ_LADDER_2026-12-01.csv` | 41 controlled RFQs (all `allowed_leg_misses` = 0) |
| `research/market_scout/combo_multiplier_mechanics_2026-12-26.json` | 141 nested ticket pairs, 327 fills |
| `research/claude_architect/reports/CLA-076_scripts/rfq_flat.jsonl` | 40 GB-145 RFQs |
| `research/claude_architect/reports/CLA-057_scripts/dataset_a_dedup.jsonl` | 9,751 settled single contracts with asks |
| `research/kalshi_postmortem/` (`RESULTS.md`, `PREREG.md`, `payout_table.py`, `payout_table.json`, `history.json`) | 117 settled tickets, prior payout table |
| CLA-072 and CLA-076 reports | prior maker rule, same-game surcharge, haircut table |

### 1.3 Observation table

Built by `CLA-079_scripts/build_tables.py` into `obs.jsonl`: one row per unique combo market, using the fill if it filled, otherwise the best quote.

- 528 fill rows → 505 unique fills; 127 quote-only markets; 40 GB-145 RFQs.
- **Usable for the fit: 380 observations** (all legs core-sport, every leg ask known): 245 fills, 99 quotes, 36 GB-145. 21 distinct days, 2026-10-21 → 2026-12-26.
- 88 more rows have a posted multiple but no leg asks (sport mix unknown); they are not in the fit.
- 191 fills have neither leg asks nor a posted multiple and could not be used.

### 1.4 Not available or not verified

- **No 1-miss quotes.** Zero lines in the receipts mention `1MISS`, `2MISS` or `SHARD1`; the Dec 1 ladder test `T4_k0_vs_k1` was skipped. Research workers may not send RFQs, so I did not create any.
- **No MLB observations** (off-season) and only 53 priced NCAAF legs. The curve is unverified for those two sports.
- The data are observational. Tickets were built toward rungs, so posted multiple, leg count, band and session move together. The Dec 1 ladder is the only controlled experiment, and it used NFL props five days before kickoff.
- Leg asks are the ones logged at placement. For the tickets I inspected, `side_ask`, `ask` and `live_ask` agreed; older rows could not be checked the same way.

---

## 2. Definitions (exact)

| Symbol | Definition |
|---|---|
| `a_i` | side ask of leg i in dollars: YES ask for a YES leg, NO ask for a NO leg. Field precedence in the logs: `side_ask`, `live_ask`, side-specific `no_ask`/`yes_ask`, `ask`. `ask_at_place` is never used. |
| `A` | product of `a_i` |
| posted | `1 / A` |
| `u` | `ln(posted) = −Σ ln a_i` |
| `P` | buyer YES price of the combo = `1 − maker no_bid` |
| quote | pre-fee multiple `1 / P` |
| all-in | `1 / (P · (1 + 0.07 · (1 − P)))` |
| keep | `A / P` = quote ÷ posted (pre-fee) |
| fill-to-fair | all-in ÷ posted = keep ÷ (1 + 0.07 (1 − P)) |
| elasticity | `d ln(quote) / d u`: share of an added leg's log-multiple that reaches the quote |
| band | leg ask in `[0.80,0.85)`, `[0.85,0.90)`, `[0.90,0.95)`, `[0.95,0.98]`; also tracked `<0.80` and `>0.98` |
| legs per game | legs ÷ distinct games on the ticket |
| κ (kappa) | `ln(1/hit rate) ÷ ln(1/mean ask)`. κ = 1 means legs hit as priced; κ > 1 means they miss more than priced. Ticket win probability = `posted^(−κ)`. |
| rung | target all-in multiple: 100x, 250x, 500x, 1000x |
| tick | $0.0001 below $0.01, $0.001 at or above |

---

## 3. Quoted versus filled

**Verified facts**

- **No slippage.** 115 of 115 fills that carry the accepted quote filled at exactly that price.
- **Best quote is taken.** Of 22 fills with two or more listed prices, 21 took the lowest; the exception is `H250b` on Dec 1 ($0.0031 filled vs $0.0030 best).
- **The second-best quote is much worse.** Second-best price ÷ best price − 1: median 11.5% (quartiles 7.0% and 27.5%).
- **Requote log agrees.** 23 fills also appear in the requote log: 16 equal the best logged quote, 5 are better, 2 worse; the largest ratio is 1.036.
- **Fee.** On 505 fills, fee ÷ premium − 0.07 × (1 − P) has a median of 0.00003. The all-in formula above is exact to rounding.

So "quoted multiplier" and "filled multiplier" are interchangeable once a quote is accepted. The gap that matters is quote versus posted.

**Settled fills by all-in rung (490 settled)**

| All-in class | Tickets | Won | Wins expected at fill price |
|---|---|---|---|
| under 10x | 36 | 6 | 10.47 |
| 10–50x | 74 | 3 | 3.20 |
| 50–150x (100x rung) | 110 | 0 | 1.23 |
| 150–375x (250x rung) | 96 | 0 | 0.39 |
| 375–750x (500x rung) | 95 | 0 | 0.17 |
| 750x and up (1000x rung) | 79 | 0 | 0.07 |

Ticket-level calibration on the 232 settled core-sport tickets with known asks: 2 wins against 6.47 expected from the ask product and 7.11 from the fill price. Brier score 0.01134 using the ask product as the forecast, 0.01123 using the fill price. With 6.47 expected, two or fewer wins has probability ≈ 0.044 under a Poisson count; tickets share legs, so the true significance is weaker than that.

---

## 4. The payout curve

### 4.1 Median keep by posted multiple (empirical)

| Posted | n | Median keep, all | Median keep, fills only |
|---|---|---|---|
| 1–5x | 50 | 0.999 | 1.011 |
| 5–10x | 5 | 1.031 | 1.008 |
| 10–25x | 15 | 0.999 | 1.002 |
| 25–50x | 16 | 0.770 | 0.729 |
| 50–100x | 35 | 0.819 | 0.809 |
| 100–200x | 37 | 0.766 | 0.736 |
| 200–400x | 37 | 0.655 | 0.688 |
| 400–800x | 34 | 0.518 | 0.613 |
| 800–1,600x | 52 | 0.503 | 0.541 |
| 1,600–3,200x | 66 | 0.244 | 0.265 |
| 3,200–6,400x | 21 | 0.147 | 0.157 |
| 6,400x and up | 12 | 0.063 | 0.035 |

### 4.2 Models compared (chronological walk-forward)

Expanding window by day: each test day is predicted from all earlier days. 266 test observations on 17 test days. Error is `ln(actual quote) − ln(predicted quote)`.

| Model | MAE (ln) | Note |
|---|---|---|
| M0 product of asks | 0.532 | bias −0.516: quotes sit far below posted |
| M1 flat per-leg markup | 0.399 | fitted markup 0.0164 per leg (SE 0.0016) |
| M2 power law `v = 0.516 + 0.773u` | 0.482 | |
| **M3 hinge on ln(posted), knots 25 / 300 / 3,000** | **0.267** | median abs error 0.200, bias +0.033, 30% within ±10%, 57% within ±25% |
| M4 hinge + per-band sums | 0.319 | worse |
| M5 hinge + low/high band split | 0.270 | no gain |
| M6 hinge + games, legs, `*PROT`, fill flag, in-game | 0.317 | worse |

M3 error by posted class: under 25x 0.063; 25–300x 0.254; 300–3,000x 0.427; 3,000x and up 0.291. By period: Dec 1–12 0.308, Dec 16–23 0.312, Dec 25–26 0.164. Predicted rung matched actual rung on 71.1% of test observations; the commonest miss is a ticket predicted at 250–500x that actually quoted 500–1,000x (26 of 49).

### 4.3 Recommended curve

M3 as first fitted understated keep at low multiples (0.93 at 5x against an observed 1.00). **Post-hoc change, chosen after seeing the data:** slope fixed at 1 below the first knot and knots moved to 20 / 300 / 3,000. Walk-forward MAE for this version is 0.259 (median 0.185, bias +0.020, 56% within ±25%). Nearby knot choices give 0.250–0.266, so the exact knot positions are not well determined.

```
u      = −Σ ln a_i
ln(Q)  = u − 0.1491·max(0, u − ln 20) − 0.2844·max(0, u − ln 300) − 0.4073·max(0, u − ln 3000)
P      = max($0.0008, round_up_to_tick(exp(−ln Q)))
all-in = 1 / (P · (1 + 0.07·(1 − P)))
80% band on ln(Q): −0.59 … +0.46   (in-sample residual 10th and 90th percentiles; residual SD 0.389)
```

Jackknife (leave-one-day-out) standard errors on the three slope changes: 0.025, 0.077, 0.136.

| Segment (posted) | Slope (elasticity) | All data | Fills only | Dec 16–26 only | Excluding Nov 29 |
|---|---|---|---|---|---|
| under 20x | fixed | 1.00 | 1.00 | 1.00 | 1.00 |
| 20–300x | fitted | 0.851 | 0.853 | 0.848 | 0.853 |
| 300–3,000x | fitted | 0.566 | 0.640 | 0.612 | 0.627 |
| above 3,000x | fitted | 0.159 | 0.077 | 0.075 | 0.091 |

**Short tickets (posted under 20x).** The maker `3bfc7aa4` prices at the ask product rounded up to the tick plus one tick (CLA-072). On GB-145 short tickets its price ÷ product had a median of 1.0019 with one leg per game (n = 22) and 1.0611 when a second leg came from the same game (n = 8). In the Dec 1 ladder, 10–40 legs at 90–98¢ with posted 1.6–8.8x kept 0.98–1.16; values above 1 mean the combo priced below the product of the leg asks.

**Optional legs-per-game variant.** The only extra feature that was significant and did not hurt out of sample:

```
ln(Q) = u − 0.0335·h20 − 0.3901·h300 − 0.3862·h3000 − 0.1924·ln(max(1, legs/games))·[posted ≥ 25]
```

Coefficient on ln(legs per game) −0.192 (jackknife SE 0.060); residual SD 0.363; walk-forward MAE 0.256 against 0.259. The gain is small. Use it as a tie-breaker between candidate tickets, not as the main predictor.

### 4.4 Lookup table A — posted multiple to expected quote

| Posted | Quote (pre-fee) | All-in | Keep | Fill-to-fair |
|---|---|---|---|---|
| 10 | 10.0 | 9.4 | 1.000 | 0.941 |
| 20 | 20.0 | 18.8 | 1.000 | 0.938 |
| 25 | 24.2 | 22.7 | 0.967 | 0.906 |
| 50 | 43.6 | 40.8 | 0.872 | 0.816 |
| 100 | 78.7 | 73.6 | 0.787 | 0.736 |
| 150 | 111.1 | 103.9 | 0.741 | 0.692 |
| 200 | 141.9 | 132.7 | 0.709 | 0.663 |
| 300 | 200.3 | 187.3 | 0.668 | 0.624 |
| 400 | 235.8 | 220.4 | 0.590 | 0.551 |
| 500 | 267.6 | 250.1 | 0.535 | 0.500 |
| 750 | 336.7 | 314.7 | 0.449 | 0.420 |
| 1,000 | 396.3 | 370.4 | 0.396 | 0.370 |
| 1,500 | 498.6 | 466.0 | 0.332 | 0.311 |
| 2,000 | 586.8 | 548.5 | 0.293 | 0.274 |
| 3,000 | 738.4 | 690.1 | 0.246 | 0.230 |
| 4,500 | 787.6 | 736.1 | 0.175 | 0.164 |
| 6,500 | 835.1 | 780.5 | 0.128 | 0.120 |
| 10,000 | 894.4 | 835.9 | 0.089 | 0.084 |

### 4.5 Lookup table B — share of observations reaching each rung, by posted multiple

Empirical, all 380 observations. This is the table to use when the question is "how often does a ticket of this size actually quote at the rung".

| Posted | ≥100x | ≥250x | ≥500x | ≥1000x |
|---|---|---|---|---|
| 100–150 (n = 22) | 0.27 | 0 | 0 | 0 |
| 150–200 | 0.60 | 0 | 0 | 0 |
| 200–300 | 0.95 | 0.11 | 0 | 0 |
| 300–400 | 0.89 | 0.22 | 0 | 0 |
| 400–600 | 0.91 | 0.50 | 0 | 0 |
| 600–800 | 0.92 | 0.75 | 0.17 | 0 |
| 800–1,200 | 1.00 | 0.92 | 0.48 | 0.04 |
| 1,200–1,600 | 1.00 | 0.93 | 0.74 | 0.04 |
| 1,600–2,400 | 1.00 | 0.94 | 0.38 | 0.06 |
| 2,400–3,200 (3 days) | 1.00 | 1.00 | 0.53 | 0.32 |
| 3,200–4,800 | 1.00 | 1.00 | 0.82 | 0.27 |
| 4,800–6,400 | 1.00 | 1.00 | 0.70 | 0.10 |
| 6,400 and up (n = 12) | 1.00 | 1.00 | 0.83 | 0.50 |

### 4.6 Lookup table C — what one more leg is worth

Multiplier factor the quote gains from one added leg, by band midpoint and by where the ticket already sits. "Fair" is `1 / ask`.

| Added leg ask | Fair | Under 20x | 20–300x | 300–3,000x | Above 3,000x |
|---|---|---|---|---|---|
| 0.825 | ×1.212 | ×1.212 | ×1.178 | ×1.115 | ×1.031 |
| 0.875 | ×1.143 | ×1.143 | ×1.120 | ×1.079 | ×1.021 |
| 0.925 | ×1.081 | ×1.081 | ×1.069 | ×1.045 | ×1.012 |
| 0.965 | ×1.036 | ×1.036 | ×1.031 | ×1.020 | ×1.006 |

Cost of doubling the payout, in ticket win probability (legs priced fairly): ×2.26 fewer wins between 20x and 300x posted; ×3.40 between 300x and 3,000x; ×78 above 3,000x.

---

## 5. What does and does not move the multiplier

### 5.1 Leg count — no independent effect (verified)

Within a posted class, keep does not fall as legs rise. Example, 300–3,000x posted: 11–20 legs 0.313, 21–40 legs 0.439, 41–70 legs 0.472, over 70 legs 0.418. Coefficient on legs ÷ 10 in the screen: +0.006 (SE 0.027). Makers quoted tickets of up to 160 legs.

### 5.2 Price band — no independent effect (verified)

Per-band slope on each band's share of ln(posted), model M4 (jackknife SE): under 80¢ 0.948 (0.031); 80–85¢ 0.996 (0.030); 85–90¢ 0.927 (0.030); 90–95¢ 0.963 (0.035); 95–98¢ 1.002 (0.446); above 98¢ 2.49 (10.7). The four target bands cannot be told apart, and the band model predicts worse out of sample than the plain curve.

Median keep by the share of ln(posted) coming from legs at 90¢ or higher (low / middle / high share), within posted class:

| Posted | Low share | Middle | High share |
|---|---|---|---|
| under 25x | 1.001 | 1.005 | 0.998 |
| 25–100x | 0.787 | 0.689 | 0.937 |
| 100–300x | 0.700 | 0.780 | 0.938 (n = 3) |
| 300–1,000x | 0.558 | 0.571 | 0.653 |
| 1,000–3,000x | 0.373 | 0.193 | 0.456 |
| 3,000x and up | 0.116 | 0.130 | 0.190 |

The high-share column is the best in five of six rows, but the middle column is not ordered and the cells are small. I treat "tickets made mostly of 90¢+ legs keep a little more" as a hypothesis, not a result.

**The band matters only through the number of legs needed.** Legs required to reach the posted multiple each rung needs on the median curve:

| Rung (all-in) | Posted needed | 80–85¢ (0.825) | 85–90¢ (0.875) | 90–95¢ (0.925) | 95–98¢ (0.965) |
|---|---|---|---|---|---|
| 100x | 143 | 26 | 38 | 64 | 140 |
| 250x | 500 | 33 | 47 | 80 | 175 |
| 500x | 1,700 | 39 | 56 | 96 | 209 |
| 1000x | 30,800 (not practical) | 54 | 78 | 133 | 291 |

### 5.3 Controlled ladder, Dec 1 (NFL props, five days out, five legs per game)

| Band label in the ladder | Legs | Posted | Keep |
|---|---|---|---|
| high (0.90–0.98) | 10–40 | 1.6–8.8x | 0.98–1.16 |
| mid (0.80–0.95) | 10 | 3.7x / 4.9x | 0.845 / 0.884 |
| mid | 25 | 16x / 34x | 0.865 / 0.290 |
| mid | 40 | 124x / 244x | 0.671 / 0.227 |
| mixed (0.20–0.89) | various | — | 0.006–0.18 |

The mid-band result is two points per leg count and the two disagree widely, so it supports only this: the same RFQ can return very different quotes.

### 5.4 Nested pairs — credit for the added leg (137 core-sport pairs, 11 sessions)

Retention = (quote after ÷ quote before) ÷ (1 ÷ added ask).

| Added band | n | Median retention | Share with full credit |
|---|---|---|---|
| under 80¢ | 60 | 0.796 | 7% |
| 80–85¢ | 23 | 0.858 | 0% |
| 85–90¢ | 23 | 0.858 | 4% |
| 90–95¢ | 12 | 1.022 | 75% |
| 95–98¢ | 2 | 0.993 | 50% |
| mixed | 17 | 0.756 | 12% |

Eleven of the twelve 90–95¢ additions were on bases under 300x, so that row is mostly a base-size effect. By base size, the pair-implied elasticity agrees with the curve in direction: base under 20x median 1.14 (n = 12; curve 1.00); 20–300x 0.81 (n = 27; curve 0.85); 300–3,000x 0.41 (n = 98; curve 0.57). The 300–3,000x pairs are 93 same-game additions out of 98, which is why they sit below the curve.

Three additions lowered the quote outright: a 0.69 leg on a 999x base (same game, quote ×0.933) and 0.89 and 0.88 legs on a 124x base (×0.913 and ×0.875).

### 5.5 Legs per game — small negative effect (verified, modest)

Median keep at 300–3,000x posted: three or fewer legs per game 0.550 (n = 40); three to six 0.423 (n = 63); more than six 0.330 (n = 64). Share of ln(posted) from legs that share a game: coefficient −0.359 (SE 0.095), walk-forward MAE 0.255. Concentrated tickets show it plainly: `D22_TODAY_1000` (67 legs in 3 games) kept 0.251, `D22_TODAY_500` (72 legs, 3 games) 0.195, `D21_ALL85_250` (68 legs, 5 games) 0.086.

### 5.6 Sport mix — not separable from session

| Dominant sport | 25–300x posted | 300–3,000x posted |
|---|---|---|
| NBA | 0.870 (n = 43) | 0.373 (n = 104) |
| NFL | 0.938 (n = 5) | 0.482 (n = 25) |
| NHL | 0.698 (n = 9) | 0.477 (n = 8) |
| NCAAB | 1.039 (n = 8) | 0.733 (n = 5) |
| Mixed | 0.639 (n = 41) | 0.458 (n = 25) |

Sport-share coefficients are not significant: NFL +0.448 (SE 0.838), NHL −0.501 (0.282), college +0.196 (0.162). Each sport's tickets came from a handful of sessions. The formula carries no sport term. MLB and NCAAF are untested.

### 5.7 `*PROT` legs — no multiplier penalty (verified)

Coefficient on `*PROT` share: +0.001 (SE 0.039) in M6; +0.112 (SE 0.151) in the one-at-a-time screen. All-`*PROT` tickets kept 0.967 under 25x (n = 15), 0.879 at 25–300x (n = 2), 0.595 at 300–3,000x (n = 7), 0.183 above (n = 2), against 1.008 / 0.766 / 0.432 / 0.115 for tickets with none. Keeping `*PROT` mandatory costs nothing in the quote.

### 5.8 YES/NO side — tested, not supported (post-hoc)

Several Dec 10 and Dec 12 tickets filled near the full posted multiple at 250x–1,400x (for example `D12_750`: posted 1,386x, price $0.0007, keep 1.03, all-in 1,335x). I first suspected they were all-NO tickets. That was wrong: `D12_750` has 23 YES legs out of 48 and `GB1000` has 21 YES legs. Every `D12_750` leg shares a game with another leg, so the legs-per-game effect does not explain it either. Logged asks were consistent, so it is not a stale-ask artifact.

`fit5.py` then tested side composition directly:

- YES share of ln(posted): coefficient −0.261 (SE 0.574); walk-forward MAE 0.306 against 0.259 without it. Worse.
- Separate curves give a 300–3,000x slope of 0.736 for mostly-NO tickets and 0.383 for mostly-YES, but 31 of the 41 all-NO observations above 100x come from one day (Nov 29) and the split does not survive walk-forward.

Those high-keep tickets remain unexplained. The working reading is a session effect: which makers were quoting that evening. Residual SD of 0.39 is mostly this.

### 5.9 In-game tickets — likely penalty (hypothesis)

Coefficient −0.621 (SE 0.467), not significant, from about ten in-game observations above 25x posted. The five tickets tagged LIVE on Dec 16–17 (all flagged in-game) kept 0.067, 0.100, 0.125, 0.200 and 0.252 where the curve expects 0.16–0.59. Against that, `FX1` (Dec 8, in-game, 768x posted) kept 0.465, in line with the curve. Treat in-game as a penalty until tested.

### 5.10 Period drift

Median keep by period (to Nov 30 / Dec 1–12 / Dec 16–26): 25–300x 0.889 / 0.687 / 0.809; 300–3,000x 0.313 / 0.587 / 0.503; above 3,000x 0.110 / 0.123 / 0.162. The mid range improved after November; the latest period sits near the all-data curve.

---

## 6. Maker drop-off

1. **Makers do not stop quoting as legs are added.** Median quote count is 5–7 at every posted level, with a minimum of 2 everywhere. The share of observations with two or fewer quotes rises from 2% (under 25x) to 7%, 14% and 17% in the higher classes.
2. **Competition thins instead.** Gap between best and second-best price: median 4.2% under 25x, 10.5% at 25–100x, 14.8% at 100–300x, 35.7% at 300–1,000x, 21.4% at 1,000–3,000x, 17.6% above. Above 300x there is usually one competitive maker.
3. **The product-of-asks maker leaves at about 20–25x posted.** `3bfc7aa4` never won a fill at 25x or higher. Winners there: `91e827a3` ×10 (median posted 613x, keep 0.586), `c1789477` ×5 (424x, 0.601), `1768041e` ×3 (1,356x, 0.434), `<redacted>` ×1, `6105863f` ×1.
4. **A price floor near $0.0008–$0.0010.** For posted 3,000x and up, prices cluster at $0.0008–$0.0012. Lowest seen: $0.0004 (once), $0.0005 (once), $0.0006 (twice), $0.0007 (once), $0.0008 (3), $0.0009 (4), $0.0010 (3). At $0.0010 the all-in multiple is 935x; at $0.0009, 1,038x; at $0.0008, 1,168x; at $0.0007, 1,335x.
5. **Typical Dec 26 quote lists** show one serious maker and a tail of throwaway quotes: `D26_PROT_250X` (424x posted, 99 legs) $0.0028, $0.0038, $0.0048, $0.089, $0.661; `D26_PROT_1000X` (6,589x posted, 126 legs) $0.0008, $0.0009, $0.0032, $0.02, $0.638.
6. **By band of the leg:** legs at 99–100¢ are where the maker walks away (CLA-076), and the 51 settled legs above 98¢ hit 96.1% against a 99.0% ask. Exclude them. Additions under 80¢ get about 80% credit; additions at 80–90¢ on long tickets about 86%.
7. **Requote log:** 249 requested variants, 96 followed by a quote or fill row. A missing quote row is not proof of zero quotes; most skips are logged as `pct<0.40` (194), which is the caller declining, not the maker.

### Knee per rung

| Rung (all-in) | Posted needed, median | Posted of tickets that actually quoted in the rung (25th / median / 75th) | Credit for the next leg | Where the knee is |
|---|---|---|---|---|
| 100x | 143 | 113 / 151 / 194 (n = 41) | 85% | Haircut began back at 20–25x posted. The rung sits on the 85% slope and stays efficient up to 300x posted. |
| 250x | 500 | 386 / 746 / 1,771 (n = 36); Dec 16–26: median 392 (n = 9) | 57% | The 300x-posted knee (all-in ≈ 187x). 250x is the first rung past it. |
| 500x | 1,700 | 1,006 / 1,473 / 2,368 (n = 42) | 57% | Same slope as 250x; fill-to-fair at the median is 0.29. |
| 1000x | 30,800 (not practical) | 2,206 / 2,585 / 3,366 (n = 25) | 16% | The 3,000x-posted knee (all-in ≈ 690x) and the price floor. Needs a price of $0.0009 or lower. |

---

## 7. Leg hit rate and calibration

Source: `CLA-057_scripts/dataset_a_dedup.jsonl`. 7,676 priced, settled, unique core-sport contracts on 46 dates (Oct 21 – Dec 25): NBA 4,776, NHL 1,322, NFL 845, NCAAB 680, NCAAF 53, MLB 0.

### 7.1 By band

| Band | n | Mean ask | Hit rate | Hit − ask (day-clustered SE) | Brier | κ |
|---|---|---|---|---|---|---|
| 80–85¢ | 1,193 | 0.8219 | 0.7988 | −2.31 pts (1.30) | 0.1606 | 1.15 |
| 85–90¢ | 2,038 | 0.8720 | 0.8798 | +0.78 (0.62) | 0.1052 | 0.94 |
| 90–95¢ | 2,367 | 0.9206 | 0.9125 | −0.81 (0.66) | 0.0798 | 1.11 |
| 95–98¢ | 580 | 0.9614 | 0.9638 | +0.24 (0.56) | 0.0350 | 0.94 |
| above 98¢ | 51 | 0.990 | 0.961 | −2.9 | — | 3.98 |
| all 80–98¢ | 6,178 | 0.8894 | 0.8846 | −0.48 (0.43) | — | 1.05 |

No band differs from its ask by two standard errors. The 80–85¢ shortfall is the closest (1.8 SE).

### 7.2 Walk-forward recalibration

Cells of band × sport × side, shrunk toward zero with weight 150, fitted only on earlier dates. 5,666 test legs on 30 test dates (Nov 11 – Dec 25), hit rate 0.8832.

| Forecast | Brier | Log loss |
|---|---|---|
| The ask itself | 0.10062 | 0.34833 |
| Ask + learned cell offset | 0.10092 | 0.34979 |
| Constant (base rate) | 0.10319 | — |

**The ask is not beaten.** Test-period hit rate by band against mean ask: 80–85¢ 0.795 vs 0.822; 85–90¢ 0.879 vs 0.872; 90–95¢ 0.911 vs 0.921; 95–98¢ 0.966 vs 0.961. On the 2,227 legs carrying the production calibrated probability, that probability scored a Brier of 0.10424 against 0.10176 for the ask, so it is worse than the ask on this sample.

### 7.3 By sport (hit − ask, points; bands 80–85 / 85–90 / 90–95 / 95–98)

| Sport | 80–85 | 85–90 | 90–95 | 95–98 |
|---|---|---|---|---|
| NBA | −2.1 | +1.2 | −0.9 | +0.4 |
| NFL | −5.0 | −2.1 | −1.2 | +0.6 |
| NHL | +0.8 | +1.4 | +1.1 | −1.3 |
| NCAAB | −8.5 (n = 68) | −1.3 | −1.9 | +0.7 (n = 28) |
| NCAAF | — | +4.3 (n = 15) | −8.3 (n = 30) | — |

### 7.4 By family, 80–98¢ (n, hit − ask, κ)

| Family | n | Hit − ask | κ |
|---|---|---|---|
| NHL points NO | 634 | +2.2 | 0.81 |
| NBA rebounds YES | 562 | +1.3 | 0.87 |
| NBA points NO | 477 | −0.1 | 1.01 |
| NBA threes NO | 471 | +0.8 | 0.91 |
| NBA rebounds NO | 407 | +1.5 | 0.85 |
| NBA assists NO | 327 | −2.2 | 1.26 |
| NBA threes YES | 264 | +0.4 | — |
| NBA assists YES | 230 | −0.1 | — |
| NBA points YES | 202 | −2.5 | 1.23 |
| NCAAB spread NO | 190 | −0.7 | — |
| NHL goal NO | 188 | +2.0 | 0.78 |
| NBA rebounds `*PROT` YES | 187 | −2.3 | 1.25 |
| NCAAB total YES | 168 | −7.6 | 1.77 |
| NFL receiving yards NO | 168 | +1.6 | 0.84 |
| NBA spread NO | 126 | −1.9 | — |
| NFL touchdown NO | 110 | −3.9 | 1.32 |
| NBA team total YES | 102 | +1.7 | — |
| NBA threes `*PROT` YES | 100 | +2.2 | 0.81 |
| NBA points `*PROT` YES | 96 | −13.1 | 2.26 |
| NBA assists `*PROT` YES | 87 | −4.1 | 1.41 |
| NBA total NO | 73 | +4.7 | 0.65 |
| NHL assists NO | 68 | −6.4 | 1.82 |

These are in-sample family splits with no multiple-comparison correction. Section 7.2 says cell-level offsets did not hold up out of sample, so read the table as a list of families to watch, not as edges.

### 7.5 `*PROT` YES legs

| Band | n | Hit | Ask | Gap |
|---|---|---|---|---|
| 80–85¢ | 123 | 0.756 | 0.824 | −6.8 |
| 85–90¢ | 152 | — | — | −2.8 |
| 90–95¢ | 198 | 0.838 | 0.921 | −8.3 (κ 2.14) |
| 95–98¢ | 58 | — | — | +1.9 |

The 90–95¢ sample covers only five days. It is a warning sign, not an established result. The standing rule keeps `*PROT` mandatory on YES player props; the response to this table is to choose which protected lines to use (threes and rebounds over points and assists), not to drop protection.

### 7.6 Misses per ticket

211 graded core-sport fills with asks: 1,238 legs missed against 1,080.6 expected at the asks (ratio 1.15).

| Subset | Tickets | Misses actual / expected | Tickets with 0 misses | With exactly 1 miss |
|---|---|---|---|---|
| every leg ≥ 80¢ | 104 | 594 / 506.8 (1.17) | 2 | 9 |
| every leg ≥ 85¢ | — | ratio 1.18 | — | — |
| every leg ≥ 90¢ | 6 | 30 / 22.2 | — | — |
| ≥ 80¢ and 20 legs or fewer | 12 | 11 / 15.1 (0.73) | 2 | 9 |
| ≥ 80¢ and 21–50 legs | 57 | — | 0 with one miss or fewer (4.88 expected) | |
| more than 50 legs | 35 | — | 0 with one miss or fewer | |

Misses per graded ticket rise steadily with length: 8 legs or fewer 1.78; 9–16 legs 4.47; 17–30 legs 5.05; 31–50 legs 5.82; 51–80 legs 7.23; over 80 legs 12.0. No ticket of more than 20 legs at 80¢+ has come within one miss of winning.

---

## 8. The 1-miss collection ("Protected Picks" in the second sense)

"Protected Picks" is used for two different things in this repository:

- **`*PROT` leg series** — a player-prop contract that protects against a first-half exit. This is what production enforces (`scripts/place_combo.py:1094-1109`; collection constant `KXMVECROSSCATEGORY-R` at `:126`).
- **`KXMVECROSSCATEGORY-1MISS-R`** — a separate combo collection where one leg may miss. `research/market_scout/sweep21_tennis_depth_2026-12-09.md:108` records it as taking 3–8 legs.

For the 1-miss collection there is **no quote and no fill in any readable file**, so there is nothing to fit. What can be said from arithmetic alone (independent legs, fair pricing, 8 legs):

| True hit per leg | Standard fair multiple | 1-miss fair multiple |
|---|---|---|
| 0.80 | 5.96x | 1.99x |
| 0.85 | 3.67x | 1.52x |
| 0.90 | 2.32x | 1.23x |
| 0.95 | 1.51x | 1.06x |

If the 3–8 leg cap is right (unverified; it comes from one scouting note), a 1-miss ticket of legs at 80¢ or higher tops out near 2x before any maker haircut. It cannot serve the 100x, 250x, 500x or 1000x rungs. Measuring its haircut needs an authorized operator to request quotes; section 11 gives the shadow fields for that.

---

## 9. Production floors and what each rung can deliver

Line numbers are as read on 2026-12-26; at 18:56 PST `scripts/place_combo.py` was 2,745 lines and `research/live_snipe/preplacement_gate.py` was 4,060 lines.

- `scripts/place_combo.py:113` — `ABSOLUTE_MIN_FILL_FAIR = 0.60`.
- `scripts/place_combo.py:122-124` — owner floors: 0.80 under 100x, 0.60 at 100x and above.
- `scripts/place_combo.py:1374-1379` — `pct = (1.0/y)/posted_mult`, rejection reason `pct_of_posted_below_60`. This is pre-fee keep.
- `research/live_snipe/preplacement_gate.py:119` — `MIN_FILL_TO_FAIR = 0.85`; `:121` — `ABSOLUTE_MIN_FILL_TO_FAIR = 0.60`; `:2578` — filled multiplier is contracts ÷ all-in cost, fill-to-fair is filled ÷ posted. This is all-in.
- `research/live_snipe/preplacement_gate.py:3551-3563` — BP-87: one ticket per NO leg per slate; NBA rebounds NO only at 16+ lines, points NO only at 35+, ask ≥ 0.92, model probability ≥ 0.92.

**Where the curve crosses the floors.** All-in fill-to-fair of 0.60 at posted ≈ 330x (all-in ≈ 197x). Pre-fee keep of 0.60 at posted ≈ 385x. The 0.85 default at posted ≈ 38x. The 0.80 owner floor for sub-100x tickets at posted ≈ 90x.

| Posted | Median all-in fill-to-fair | Share ≥ 0.85 | Share ≥ 0.60 |
|---|---|---|---|
| 1–20 | 0.978 | 93% | — |
| 20–50 | 0.751 | 33% | 83% |
| 50–100 | 0.766 | 46% | 80% |
| 100–150 | 0.751 | 27% | 86% |
| 150–200 | 0.629 | 20% | 53% |
| 200–300 | 0.613 | 11% | 58% |
| 300–400 | 0.629 | 11% | 61% |
| 400–600 | 0.484 | 5% | 41% |
| 600–800 | 0.504 | 8% | 25% |
| 800–1,200 | 0.475 | 8% | 20% |
| 1,200–1,600 | 0.447 | 4% | 4% |
| 1,600 and up | — | 0% | 0% |

Of observations that reached each rung, the share that also passed the 0.60 floor: ≥100x 23% (n = 231); ≥250x 14% (n = 170); ≥500x 9% (n = 88); ≥1000x 10% (n = 21). Those tickets were not built to a floor-compliant size, so the shares understate what a well-sized ticket can do.

Highest all-in multiples that passed the floor: `D12_750` 1,335x (fill-to-fair 0.964, 48 legs, Dec 12), `GB1000` 1,038x (0.896, Dec 10), `D12_500` 935x (0.919), a 13-leg in-game ticket on Nov 29 at 719x (0.946), `D21_PROT80_500` 623x (0.723), `BCb` 550x, `BGa` 519x, `D12_250` 467x (1.027), `GB500` 453x, `D26W2_80_500X` 406x (0.707), `D26_80_500X` 406x (0.675).

Settled record by fill-to-fair: 0.85 or better — 51 tickets, 2 won (5.22 expected from asks); 0.60–0.85 — 66 tickets, 0 won (0.91 expected); under 0.60 — 115 tickets, 0 won (0.34 expected).

---

## 10. Recommended mix per rung

### 10.1 What the evidence allows

- At a given rung the ticket's win probability is `posted^(−κ)`. Using "safer" legs does not raise it; it only raises the leg count. What changes it is κ, and section 7 found no band or family whose κ advantage survives out of sample.
- So the mix is chosen on three things the data do support: (a) keep the posted multiple as low as the rung allows, because every unit of posted past the knee is paid for at 57 cents on the dollar; (b) keep legs per game low; (c) avoid the bands and families with the worst realized record.
- **Band choice:** 85–90¢ is the core. It held its price (+0.8 pts over 2,038 legs) and needs the fewest legs of the bands that did. 95–98¢ also held (+0.2 pts) but needs about four times as many legs. 80–85¢ ran 2.3 points short and NFL and NCAAB were worst there. Above 98¢ is excluded.

### 10.2 Recipe table

The posted window's upper end is the largest posted multiple at which a quote exactly on the rung still has all-in fill-to-fair ≥ 0.60 (rung ÷ 0.60). "Chance the quote reaches the rung" uses the curve with a normal residual of SD 0.389; residuals cluster by evening, so treat these as rough.

| Rung | Posted window | Legs (85–90¢ core) | Median all-in at top of window | Chance quote reaches rung | Ticket win probability at top of window: κ = 1.00 / 1.05 / 1.15 |
|---|---|---|---|---|---|
| 100x | 143–167 | 38–39 | 114x | ≈ 63% (50% at 143) | 0.60% / 0.46% / 0.28% |
| 250x | 400–417 | 45–46 | 226x | ≈ 40% | 0.24% / 0.18% / 0.10% |
| 500x | 800–833 | about 51 | 334x | ≈ 15% | 0.12% / 0.086% / 0.044% |
| 1000x | 1,600–1,667 | about 56 | 495x | ≈ 3.5% (price must be $0.0009 or lower) | 0.060% / 0.041% / 0.020% |

Composition for every rung:

| Component | Share of ln(posted) | Notes |
|---|---|---|
| 85–90¢ legs | 70% or more | NHL points NO, NHL goal NO, NBA rebounds YES (`*PROT` where the leg is a YES player prop), NBA threes `*PROT` YES, NFL receiving yards NO |
| 90–98¢ legs | up to 30% | Any NBA rebounds NO or points NO leg must satisfy BP-87 (16+ / 35+ lines, ask ≥ 0.92, model probability ≥ 0.92, one ticket per NO leg per slate), which places it in this band |
| 80–85¢ legs | none by default; at most 5 legs if the slate is thin | Never NFL or NCAAB in this band |
| under 80¢ or above 98¢ | none | |
| Legs per game | 3 or fewer (at most 4) | Needs 10–15 games; use multi-sport slates |
| Timing | pregame only | |
| YES player props | `*PROT` series only | Prefer threes and rebounds lines; treat points and assists `*PROT` YES at 80–95¢ as lower priority until their record recovers |

### 10.3 What $1 buys

Expected return per $1 staked when the quote lands exactly on the rung at the top of the window:

| Rung | Payout on a $10 stake | Expected return per $1: κ = 1.00 | κ = 1.05 | κ = 1.15 |
|---|---|---|---|---|
| 100x | $1,000 | $0.60 | $0.46 | $0.28 |
| 250x | $2,500 | $0.60 | $0.44 | $0.24 |
| 500x | $5,000 | $0.60 | $0.43 | $0.22 |
| 1000x | $10,000 | $0.60 | $0.41 | $0.20 |

Without the floor, on the median curve (posted 143 / 500 / 1,700): $0.70, $0.50, $0.29 per $1 at κ = 1. κ = 1.05 is the pooled leg-level estimate; the ticket-level miss ratio of 1.15–1.17 points to something worse for long tickets. **Every rung is a negative-expectation purchase on this evidence.** The 100x rung loses least per dollar and is the only one whose rung is reached by the median quote.

### 10.4 Operating rules that follow

1. Build to the window, request the quote, and accept only if the all-in multiple reaches the rung. A short quote is not fixed by adding legs: past 300x posted each added 87.5¢ leg lifts the quote 7.9% while cutting win probability 12.5%.
2. If the quote is short, re-request later or with different legs. The middle 80% of quotes runs from about 0.55 to 1.6 times the curve, and much of that spread is between evenings.
3. If a leg's player or line is at its exposure cap, replace it with a different player in the same band and family. Do not move the same player to a tighter line.
4. Do not chase 1000x by size. Above 3,000x posted the quote barely moves and the win probability collapses.

---

## 11. Implementable output

### 11.1 Feature definitions

| Feature | Definition | Used by |
|---|---|---|
| `posted_mult` | `exp(−Σ ln a_i)`, `a_i` = side ask at request time | curve |
| `n_legs`, `n_games` | leg count; distinct game ids | variant, reporting |
| `legs_per_game` | `n_legs / n_games` | variant |
| `band_ln[b]` | `−Σ ln a_i` over legs in band b | reporting |
| `core_share_ln` | `band_ln[85–90] / u` | mix check (≥ 0.70) |
| `stack_ln` | `−Σ ln a_i` over legs that share a game with another leg | reporting |
| `prot_ok` | every YES player-prop leg is a `*PROT` series | hard check |
| `sports_ok` | every leg series prefix is one of `KXNBA`, `KXNFL`, `KXNHL`, `KXNCAAMB`, `KXNCAAF`, `KXMLB` | hard check |
| `in_game` | any leg's game has started at request time | hard check (must be false) |
| `pred_price`, `pred_allin`, `pred_allin_p10`, `pred_allin_p90` | from the curve | decision, scoring |
| `pred_fill_to_fair` | `pred_allin / posted_mult` | floor check |
| `ticket_win_prob_k` | `posted_mult^(−κ)` for κ in {1.00, 1.05, 1.15} | reporting |

### 11.2 Thresholds

| Name | Value | Source |
|---|---|---|
| Knots | 20x, 300x, 3,000x posted | section 4.3 |
| Slope changes | −0.1491, −0.2844, −0.4073 | section 4.3 |
| Residual band | −0.59 / +0.46 (ln) | section 4.3 |
| Price floor | $0.0008 | section 6 |
| Short-ticket same-game surcharge | ×1.06 | GB-145, n = 8 |
| Posted windows | 143–167, 400–417, 800–833, 1,600–1,667 | section 10.2 |
| Core band share | ≥ 0.70 of ln(posted) at 85–90¢ | section 10.2 |
| Legs per game | ≤ 3 (hard stop above 4) | section 5.5 |
| Leg ask range | 0.80–0.98; 80–85¢ at most 5 legs | section 7 |
| Fill-to-fair floors | 0.60 absolute, 0.85 default (production values, unchanged) | section 9 |

### 11.3 Prototype

`research/claude_architect/reports/CLA-079_scripts/predict_multiplier.py` — standard library only, tested this session.

```
python3 -I predict_multiplier.py table      # reproduces lookup table A and the legs-needed table
python3 -I predict_multiplier.py selftest   # four worked tickets
echo '{"asks":[0.88,0.87,...],"games":["g1","g1","g2",...]}' | python3 -I predict_multiplier.py
```

Self-test output, 37 legs at 0.875 across 9 games: posted 139.9x, predicted price $0.0096, all-in 97.4x (80% band 52x–153x), fill-to-fair 0.696. With 53 legs (47 at 0.875 and 6 at 0.96, 12 games): posted 679x, predicted all-in 292x (164x–467x), fill-to-fair 0.43, fails the 0.60 floor at the median.

Builder pseudocode:

```
build_ticket(rung, candidates):
    lo, hi = POSTED_WINDOW[rung]
    pool = [c for c in candidates
            if c.sport in CORE6 and not c.game_started
            and 0.80 <= c.side_ask <= 0.98
            and (c.side != YES or not c.is_player_prop or c.is_prot)
            and bp87_ok(c)]
    order pool by: band 85–90 first, then 95–98, then 90–95, then 80–85;
                   within band by family record (section 7.4), then by game with fewest legs so far
    ticket = []
    for c in pool:
        if at_exposure_cap(c.player, c.line):
            c = next different player in the same band and family, or skip
        if legs_in_game(ticket, c.game) >= 3: continue
        if c.band == 80–85 and count(ticket, 80–85) >= 5: continue
        if posted(ticket + [c]) > hi: continue
        ticket.append(c)
        if posted(ticket) >= lo: break
    if posted(ticket) < lo or core_share_ln(ticket) < 0.70: return NO_TICKET
    pred = predict(asks(ticket), games(ticket))
    return ticket, pred

on_quote(ticket, quote_price, rung):
    allin = 1 / (quote_price * (1 + 0.07 * (1 - quote_price)))
    accept only if allin >= rung and allin / posted(ticket) >= 0.60
    never append legs after a short quote
```

### 11.4 Shadow-output schema (one JSON line per candidate ticket)

```json
{
  "schema": "cla079_combo_mult_shadow_v1",
  "ts_utc": "2026-12-27T23:41:05Z",
  "model_version": "cla079_hinge_20_300_3000_v1",
  "ticket_tag": "SHADOW_100X_001",
  "collection": "KXMVECROSSCATEGORY-R",
  "rung_target": 100,
  "legs": [
    {"ticker": "...", "side": "no", "side_ask": 0.87, "band": "b85_90", "sport": "NHL",
     "family": "NHL_PTS_NO", "game_id": "...", "is_player_prop": true, "is_prot": false}
  ],
  "n_legs": 38, "n_games": 13, "legs_per_game": 2.92,
  "posted_mult": 151.2, "band_ln": {"b80_85": 0.0, "b85_90": 4.31, "b90_95": 0.52, "b95_98": 0.19},
  "core_share_ln": 0.86, "stack_ln": 3.9,
  "sports_ok": true, "prot_ok": true, "in_game": false, "bp87_ok": true,
  "pred_price": 0.0090, "pred_allin": 103.9, "pred_allin_p10": 57.6, "pred_allin_p90": 164.5,
  "pred_fill_to_fair": 0.69,
  "ticket_win_prob": {"k100": 0.00661, "k105": 0.00514, "k115": 0.00311},
  "quote": {"requested": false, "n_quotes": null, "best_price": null, "second_price": null,
            "best_maker": null, "allin": null, "fill_to_fair": null},
  "err_ln": null,
  "decision": "shadow_only",
  "settlement": {"graded": false, "legs_hit": null, "legs_missed": null, "expected_misses_at_ask": null, "won": null}
}
```

`err_ln = ln(1 / best_price) − ln(1 / pred_price)`, filled when an operator's real RFQ for the same leg set is logged. The shadow writer never requests quotes itself.

### 11.5 Promotion criteria

Freeze the coefficients as of 2026-12-26. Score only observations from 2026-12-27 onward, in date order.

**A. Multiplier model** — promote to the live pre-quote estimator when all hold:

1. At least 150 new core-sport quote observations on at least 10 distinct days, with at least 30 in each of 25–300x and 300–3,000x posted.
2. MAE of `err_ln` ≤ 0.27 overall and ≤ 0.30 in 25–300x.
3. Absolute mean of `err_ln` ≤ 0.05.
4. Between 70% and 90% of observations fall inside the predicted p10–p90 band.
5. Predicted rung equals actual rung on at least 70%.
6. MAE beats both the product-of-asks baseline and the flat per-leg markup on the same observations.

**B. Leg selection** — a band or family keeps its place in the recipe when, on new settled legs:

1. At least 500 legs on at least 15 dates for a band (150 legs on 10 dates for a family).
2. Hit rate within two day-clustered standard errors of the mean ask, and κ ≤ 1.05.
3. Brier score no worse than the ask's Brier by more than 0.001.
A band or family failing 2 on two consecutive checks is removed from the recipe.

**C. Ticket level** — a rung recipe is promoted from shadow when:

1. At least 200 graded shadow tickets for that rung on at least 15 dates.
2. Actual ÷ expected leg misses ≤ 1.10 (it is 1.15–1.17 today).
3. The share of tickets with one miss or fewer is inside the 90% interval implied by the asks.
4. Standing-rule checks (`sports_ok`, `prot_ok`, `in_game` false, `bp87_ok`) pass on 100% of tickets.

**D. 1-miss collection** — no recipe until at least 30 quoted 1-miss observations exist from an authorized operator, with the same ticket also quoted in the standard collection in the same minute.

---

## 12. Verified, hypothesized, unverified

**Verified from files this session**

- Fills occur at the accepted quote; fee is 7% × (1 − P).
- Keep falls with posted multiple along the curve in section 4; three knees at about 20x, 300x and 3,000x posted.
- No independent leg-count, price-band or `*PROT` effect on the quote at the precision this sample allows.
- Legs at 80–98¢ hit within half a point of their asks in aggregate; the ask is not beaten by a walk-forward recalibration.
- Zero wins on 380 settled tickets at 50x all-in or higher.
- No 1-miss quotes or fills in the readable files.
- Production floor constants and BP-87 lines cited in section 9.

**Hypotheses (consistent with the data, not established)**

- Tickets made mostly of 90¢+ legs keep slightly more.
- In-game tickets are quoted far worse.
- The Dec 10 and Dec 12 high-keep fills reflect which makers were active, not ticket design.
- Long tickets miss more than their asks imply because legs are correlated or selected adversely.
- `*PROT` points and assists YES lines at 80–95¢ are overpriced.

**Not verified**

- The 3–8 leg cap on the 1-miss collection (one scouting note).
- Anything about MLB; NCAAF beyond 53 legs.
- Whether makers apply the same curve to tickets outside the sizes and sessions sampled.
- The "chance the quote reaches the rung" column in section 10.2 (normal approximation on a clustered residual).
- I did not check whether the logged asks on rows before December were fresh at request time.

**Post-hoc choices (made after seeing the data)**

- Knots moved from 25 / 300 / 3,000 to 20 / 300 / 3,000 with slope fixed at 1 below the first knot.
- The legs-per-game variant and the entire side-composition screen (`fit5.py`).

---

## Appendix — reproduction

All scripts are under `research/claude_architect/reports/CLA-079_scripts/`, standard library only, run as `python3 -I <script> [section]`. They read JSONL, JSON, CSV and markdown files only.

| Script | Sections | Produces |
|---|---|---|
| `build_tables.py` | — | `obs.jsonl`, `ladder.jsonl`, `outcomes.jsonl` |
| `fit.py` | `desc`, `qvf`, `wf`, `coef`, `lookup`, `makers`, `knee` | sections 3, 4.1, 4.2, 5, 6 |
| `fit2.py` | `knots`, `scatter`, `tmiss`, `legs`, `pairs`, `mix` | sections 4.3, 5.4, 7, 8 |
| `fit3.py` | — | section 4.5, legs-per-game variant, pair elasticity |
| `fit4.py` | — | section 9 |
| `fit5.py` | — | section 5.8 |
| `predict_multiplier.py` | `table`, `selftest`, stdin JSON | sections 4.4, 5.2, 11.3 |
| `schema_probe.py`, `probe2.py` … `probe7.py` | — | exploratory checks of file layouts and logged asks |

Nothing outside `research/claude_architect/reports/` was created or changed.
