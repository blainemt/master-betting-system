# Sweep 16 — Edge Scout E2: what the RFQ maker charges on combos (2026-12-08, Market Scout)

Prereg: `prereg_2026-12-08_sweep16_E2_maker_cut.md` (commit 7a35c3716, committed 3:02 PM PT; its header says "~15:25", the
real freeze time is the 3:02 PM PT commit). Script: `sweep16_E2_maker_cut.py`. Results: `sweep16_E2_results.json`.
Data: snapshot of `research/bankroll_scaling/safe_leg_requote_log.jsonl` (624 lines, sha256 03e2c46cfe038676…, read 3:03 PM PT)
and `data/real_kalshi_combos.jsonl` (775 lines). The requote log kept growing after the snapshot (626 lines at 3:1x PM PT); later rows are not scored.

## Source of Edge Scout's ".831 vs .834"
Blindspots pass 80, `research/blindspots/2026-12-08_rfq-payout-half-fair-long-parlays.md`: 485 graded legs from real fills,
Dec 3 (389) and Dec 4 (96); hit .831 vs ask **.833** (not .834), CI [−4.3, +4.4]pp, 60 games. So in-sample = Dec 3–4 slates.
Legs hit at the ask, so the loss must be the combo price. This sweep measures that price directly.

## Definition
Maker cut = (quoted YES price + taker fee per contract) ÷ product of side-specific leg asks. 1.00 = we pay exactly the ask
product after fees. 2.00 = we pay double, so payout is half of fair-at-ask. EV at the ask = 1/cut − 1.
Check: posted_mult equals 1/Π(side ask) to within 0.28% on all 137 rounds, so NO legs use the NO ask (never ask_at_place).
Best logged quote per round (max pct of posted). Fee on fills = the logged actual fee.

## Results (rounds = posted RFQ leg sets with ≥1 logged quote)
| split | rounds | median cut | 95% CI (cluster bootstrap) | vs mid product | EV at ask |
|---|---|---|---|---|---|
| prior Dec 1–2 (seen before) | 28 | 1.43 | [1.16, 1.89] | 1.60 | −30% |
| **IS Dec 3–4, all rounds** | 103 | **3.03** | [2.68, 3.66] | 4.10 | −67% |
| IS Dec 3–4, filled only | 37 | 1.89 | [1.71, 2.26] | 2.49 | −47% |
| IS Dec 3–4, unfilled best quote | 66 | 3.97 | [3.43, 4.71] | 5.36 | −75% |
| **OOS Dec 8 (filled only; no skip quotes logged)** | 6 | **1.38** | [1.02, 1.68] | 2.09 | −28% |

The unfilled IS rounds are rounds we passed on because the quote was bad, so "all rounds" overstates the cut on what we
actually buy. The fair like-for-like comparison is filled IS 1.89 vs filled OOS 1.38. OOS n = 6 is under the prereg's
8-round minimum, so it is descriptive only. No verdict rests on it.

### By stratum (IS, all rounds; median cut, CI)
- **Leg count:** 1–9 legs 1.02 (n 1); 10–19 legs 2.68 [1.56, 3.11] (n 11); 20–34 legs 2.96 [2.47, 3.64] (n 56); 35+ legs 5.16 [2.77, 8.08] (n 35).
  Prior Dec 1–2: 1–9 legs 1.12, 10–19 legs 1.32, 20–34 legs 3.19 (n 4), 35+ legs 1.61 (n 4).
- **Minutes to start** (earliest leg tip − quote time): <60 min 3.62 [2.72, 4.70] (n 51); 60–180 min 2.26 [1.56, 5.26] (n 20); 180–480 min 2.96 [2.51, 3.26] (n 32).
  The regression does not separate this from leg mix (see below).
- **Prop share:** <25% props (CBB game lines) 1.08 [0.98, 1.46] (n 5); 25–75% props 2.73 [2.41, 3.19] (n 42); >75% props 3.68 [3.12, 4.49] (n 56).
  Filled only: 1.08 (n 5), 1.95 (16), 1.97 (16). OOS filled: game lines 1.15 [1.02, 1.50] (n 4); mixed 1.68 (n 2).
  **Pooled IS + OOS game-line-only rounds: 1.08 [1.02, 1.46], n 9, up to 55 legs** (Dec 8 BBa 40 legs 1.03, BGa 55 legs 1.26, CBa 39 legs 1.02).
- **NO share:** 25–75% 2.53 [2.26, 2.91] (n 54); >75% 4.50 [3.62, 5.37] (n 49), mostly NHL points NO props.
- **Sport:** mixed 3.11 (n 94); NHL-only 3.80 (n 4); CBB-only 1.08 (n 5).
- **Same-game share:** 101 of 103 IS rounds have >30% same-game legs, so there is no contrast to measure.

### Regression: log(cut), IS+OOS, n 109, 98 clusters
- log(n_legs): **+0.32 [0.07, 1.01]**. Doubling the legs raises the cut about 1.25x (CI 1.05–2.0x).
- Permutation null (quotes shuffled across rounds): +2.39 [1.75, 3.01]. Since cut = posted/quote, a quote with no link
  to the leg set would give a slope near 2.4. The observed 0.32 is far below that. Makers do price the leg set, and
  the extra cost per leg is real but modest.
- After controls, no other term has a CI that excludes 0: minutes <60 +0.19 [−0.24, 0.46], prop share +0.30
  [−0.17, 0.88], NO share +1.42 [−0.99, 2.99], NHL share +0.39 [−0.33, 1.33], same-game +0.33 [−0.35, 1.32].
  Prop share, NO share and NHL share are almost the same tickets (NHL points NO), so the model can't tell which one
  carries the cut.
- OOS dummy: −0.50 [−0.97, −0.02]. Dec 8 tickets were priced about 40% cheaper than Dec 3–4 at the same legs and mix.
  That is consistent with the builder's Dec 8 shift to CBB game lines plus maker variation day to day. n = 6.

### Realized results (filled tickets)
- IS Dec 3–4: 37 fills, 37 settled, 0 wins. Expected wins: 0.97 if the leg asks were fair, 1.21 at the maker price.
  P(0 wins | ask fair) = 0.21, so the 0-for-37 is consistent with fair-at-ask and not evidence of anything worse.
  Median payout ÷ fair-at-ask = 0.53.
- Prior Dec 1–2: 15 fills, 1 win vs 1.46 expected at ask.
- OOS Dec 8: 6 fills, none settled at read time.

## Verdict (net of fees)
1. **The maker cut is real and is the loss.** IS filled median 1.89x the ask product after fees [1.71, 2.26]. With legs
   hitting at the ask, that is about −47% EV per ticket. Confidence **high** that cut > 1 on Dec 3–4 fills. OOS Dec 8
   1.38 [1.02, 1.68]: same sign, n = 6, descriptive only.
2. **Leg count raises the cut** about 1.25x per doubling (CI excludes 0 and sits far below the permutation null).
   Confidence **medium**.
3. **Strongest lead (hypothesis, low–medium confidence): CBB game-line-only combos are priced near the ask product,
   1.08 [1.02, 1.46], n 9, even at 39–55 legs. Prop-heavy and NHL points NO combos run 2–4x.** The regression can't
   separate props from NO share or NHL, and every game-line round was a fill (selection). Prior Dec 1–2 prop-heavy
   fills ran 1.16, so props alone are not the whole story. Hitting at the ask with a 1.08 cut still means about −7% EV,
   so this is **not +EV**. It is the cheapest structure found, worth about 40 points of EV over prop-heavy tickets.
4. **Minutes to start:** no effect after controls. The <60-minute IS bucket looks worse only because of what was in it.
5. No +EV structure was found. Even the best bucket is below fair after fees unless the legs beat the ask, and on 485
   legs they don't.

## Testable handoffs
- Strategy Lab / Bet Placer: log the cut on every RFQ, including unfilled ones (Dec 8 logged no skip quotes, which
  starves the OOS). A/B the same rung as a CBB game-line-only set vs a prop-heavy set and compare the cuts.
  Pass condition: game-line cut ≤ 1.15 on ≥ 8 more rounds.
- Rescore with this script once ≥ 8 Dec 5+ rounds exist: `python3 research/market_scout/sweep16_E2_maker_cut.py`.
