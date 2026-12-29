# SL-2 (Ideas Bot run 33) — IDEA-107 / 108 / 109, all DESCRIPTIVE (2026-12-01, ~06:20–07:05 PT)
No new prereg. Paper / read-only; public Kalshi GETs only. Barred Nov 28–29 shown separately, never used to pick anything. Signal = hit − ask; beats-the-price = r = (y − a − 0.07a(1−a))·100.

## IDEA-107: 5–50x autopsy (exp73_idea107_autopsy.py / exp73_idea107_results.json / exp73_idea107_legs.json)
Coverage: 92 tickets (25 <5x, 67 5–50x incl. barred), 1,280 legs, 1,140 priced and binary (133 without a 1-min candle ask, 8 non-binary).
| Legs (excl. barred) | n | games | days (window) | hit | ask | signal pp | r after fee [95% CI] |
|---|---|---|---|---|---|---|---|
| in 5–50x tickets | 957 | 346 | 38 (2025-11-26..2026-11-25) | 0.798 | 0.817 | −1.86 | −2.81 [−5.81, 0.00] |
| in <5x tickets | 138 | 62 | 14 (2024-11-25..2026-11-26) | 0.841 | 0.857 | −1.61 | −2.34 [−7.50, +2.79] |
| 5–50x GAME-LINE | 426 | 296 | 34 | 0.702 | 0.740 | −3.85 | −5.09 [−10.85, +0.34] |
| 5–50x PLAYER-PROP | 530 | 66 | 13 (TOO SHORT) | 0.876 | 0.879 | −0.32 | −1.03 [−4.20, +2.02] |
| 5–50x ask 0.50–0.70 | 117 | 97 | 28 | 0.556 | 0.605 | −4.91 | −6.56 [−16.09, +3.64] |
| 5–50x ask 0.70–0.85 | 338 | 185 | 32 | 0.746 | 0.781 | −3.56 | −4.74 [−10.66, +1.08] |
| 5–50x ask 0.85–0.93 | 314 | 92 | 23 | 0.892 | 0.885 | +0.69 | −0.02 [−3.90, +4.32] |
| 5–50x ask ≥0.93 | 171 | 50 | 13 (TOO SHORT) | 0.947 | 0.947 | 0.00 | −0.35 [−5.49, +3.58] |
5–50x tickets are almost all long combos (56 of 65 have 7+ legs, mean 15.8). <5x by n_legs: 7+ legs −0.32 [−4.92, +3.84]; small cells too thin.
Ticket level, 5–50x (45 of 65 with every leg priced): wins 0; Σp_fill 2.87; Σ∏ask 2.38; Σ∏(cell hit rate) 1.88 → P(0 | 1.88) ≈ 0.15.
<5x (13 of 23 all priced): wins 4; Σp_fill 5.65; Σ∏ask 5.20; Σ∏hit 4.93.
Multiplicity: P(0 wins in 5–50x | fair p_fill) = 0.009; P(min of the 4 Exp 67 bands is this low) = 0.017 (Sidak, 5 bands: 0.044).
Under the book-wide A/E 0.532 null: P0 = 0.088, min-of-4 = 0.127.
Exp 74 caveat: one cashed-out 18x ticket in this band would have won if held. With it included the band is 1 win / 4.51 expected,
A/E 0.22, night CI [0.00, 0.82], Poisson [0.01, 1.24], so it no longer meets Exp 67's cut flag (both uppers < 1).
**Verdict:** the evidence leans toward legs, not toward cutting the band. Legs in the band lose about 2.8 pts each (game lines at 0.50–0.85 about 5–6.5 pts,
CIs touching 0). Products of realized leg hit rates predict only about 1.9 wins, so most of 0/65 is ordinary leg underperformance plus luck.
The leg loss is about the same in <5x tickets (−2.3), so nothing is specific to the 5–50x band. Candidate: down-weight game-line legs at 0.50–0.85 (forward only).
Confidence low–moderate. Report only, no builder change.

## IDEA-108: cash-out counterfactual (exp74_idea108_cashout.py / exp74_idea108_results.json)
14 closed-early tickets (8 window, 6 historical; 2026-06-12..2026-11-28, 9 nights, TOO SHORT). Results from public /markets or /historical/markets.
- Held to settlement, 2 of 14 would have won: an 18x combo ($18.01 held vs $12.16 taken, −$5.85) and the USA World Cup single ($108.37 vs $106.05, −$2.32).
  The other 12 settled NO.
- Total: cash-out proceeds $604.29 vs held payout $126.38. Selling gained +$477.91 on $586.35 staked (excl. barred: +$460.24, n 12).
  The two Nov 28 tickets (barred) gained +$17.67.
- The gain is concentrated: the NBA next-team single (+$160.70) and the MEX World Cup advance (+$80.15) are 50% of it.
- A/E with the 14 included (held outcomes), excl. barred: 10 wins / 16.50 expected = 0.61, night CI [0.29, 0.93], Poisson [0.29, 1.11]
  (window 2024-11-25..2026-11-30, 212 nights). Exp 67 base: 0.53 [0.22, 0.83].
- Signal: the cashed-out tickets won 2 of 1.46 expected (A/E 1.37, Poisson [0.17, 4.94]); no evidence they were worse than priced.
- Decision vs hold: +$478 this sample. It is survivorship-shaped (people sell what is dying; the bid already prices that) and is not a test of IDEA-06.
- IDEA-06 (sell when bid > fair remaining value) cannot be scored: no bid or remaining-leg snapshots exist, 0 of its ≥ 20 paired tickets.
**Verdict:** the hindsight sell-vs-hold result is positive. IDEA-06 is still untested. Confidence low.

## IDEA-109: mirror of Exp 69 B (exp75_idea109_mirror.py / exp75_idea109_results.json); post-hoc, conf 2/10, singles only
Sides of KXNCAAFTOTAL + KXNCAAMBTOTAL priced 0.07–0.15, same parquet and validity filters as Exp 69 B.
Candle = 'last' (last hourly candle ending ≤ kickoff), which is Exp 69's actual rule. The parquet has no [S−3h, S−2h] horizon; t6 is the sensitivity.
- last, excl. barred: n 1,131, 698 games, 57 days (2026-08-29..2026-11-27). Hit 0.1105 vs ask 0.1082 (signal +0.23 pp).
  **r −0.44 [−2.42, +1.74]**, one-sided 90% LCB −1.74. NCAAF +0.84 [−1.64, +3.50]; NCAAMB −2.48 [−5.41, +0.73]. Barred: n 28, −1.08.
- t6: n 358, 279 games, 54 days: −1.68 [−4.90, +1.73], LCB −3.90. NCAAF +1.97 [−3.31, +7.64]; NCAAMB −5.91 [−9.01, −2.11].
**Verdict:** no edge. The 85–93c loss is spread plus fee, not a mispriced tail you can buy on the other side. Confidence moderate–high (no edge).
