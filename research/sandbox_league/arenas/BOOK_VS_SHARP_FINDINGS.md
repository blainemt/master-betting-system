# Bookmaker vs Sharp-Bettor Arena

> **SYNTHETIC PRICING WARNING:** The simulation tables in sections 1 and 2 use a synthetic Monte Carlo
> bookmaker and synthetic sharp bettors. They are **not** real-odds ROI claims and are not used in the
> leaderboard. Section 3 lists real observed vig/overround and real spread-total outcome correlations
> from the exported sportsbook dataset (facts only, no strategy ROI claim).

## 1. Synthetic public-overreaction pricing vs sharp bettor
Synthetic bookmaker sets home price from `p_book = clip(0.5 + k*(public_signal - 0.5), ...)` with
synthetic vig margin; a synthetic sharp bettor with a noisy view of the true probability bets when
its edge over the synthetic vigged ask exceeds 0.02. N = 200,000 synthetic games per row.

| Synthetic book overreaction k | Synthetic vig margin | Sharp bets (n) | Synthetic sharp ROI per $1 |
|---:|---:|---:|---:|
| 0.00 | 4.5% | 123,708 | +11.28% |
| 0.00 | 6.0% | 111,297 | +10.74% |
| 0.20 | 4.5% | 111,157 | +8.57% |
| 0.20 | 6.0% | 97,264 | +7.81% |
| 0.40 | 4.5% | 104,434 | +7.96% |
| 0.40 | 6.0% | 90,012 | +7.47% |
| 0.80 | 4.5% | 120,831 | +14.72% |
| 0.80 | 6.0% | 109,114 | +14.24% |

**Pricing-rule flaw logged (synthetic):** flat 50/50 pricing (k=0) is already exploitable when true
probabilities vary because the sharp bettor selects only games where its estimate clears the vigged
ask. A moderate public-following book (k=0.2-0.4) reduces some of that mispricing; strong
overreaction (k=0.8) misprices again in the other direction. Higher vig lowers synthetic sharp ROI
in every row. Real books move lines, so this is a synthetic stress test, not an observed edge.

## 2. Synthetic same-game correlation haircut
Synthetic bookmaker prices a 2-leg same-game combination at `p1*p2*(1+margin)*(1+haircut)` while the
synthetic true joint probability includes a true correlation rho. A synthetic sharp bettor bets when
true joint probability exceeds the synthetic book price by more than 0.02. N = 300,000 synthetic pairs.

| Synthetic true correlation rho | Synthetic correlation haircut h | Pair bets (n) | Synthetic sharp ROI per $1 |
|---:|---:|---:|---:|
| -0.2 | 0% | 0 | +0.00% |
| -0.2 | 10% | 0 | +0.00% |
| -0.2 | 15% | 0 | +0.00% |
| -0.2 | 25% | 0 | +0.00% |
| +0.0 | 0% | 0 | +0.00% |
| +0.0 | 10% | 0 | +0.00% |
| +0.0 | 15% | 0 | +0.00% |
| +0.0 | 25% | 0 | +0.00% |
| +0.2 | 0% | 300,000 | +15.44% |
| +0.2 | 10% | 56,119 | +12.07% |
| +0.2 | 15% | 557 | +13.32% |
| +0.2 | 25% | 0 | +0.00% |

**Pricing-rule flaw logged (synthetic):** a single flat correlation haircut misprices positive-
correlation same-game pairs (sharps bet only positive-EV pairs and earn positive synthetic ROI);
negative-correlation pairs are never bet at any haircut in this synthetic grid. No real parlay
quote exists in the exported data; Marcus's real-data P&L uses only the two real single-leg
sportsbook quotes, never an invented parlay quote.

## 3. Real observed data facts (not synthetic, not an ROI claim)
From the worker dataset audits (real pregame American odds, rows with valid two-sided odds):

| Sport | Market | Mean overround | Min overround | Valid-odds rows / rows used |
|---|---|---:|---:|---:|
| NBA | SPREAD | 1.04675 | 1.02381 | 14,147 / 14,213 |
| NBA | TOTAL | 1.04725 | 1.02439 | 14,215 / 14,279 |
| NCAAB | SPREAD | 1.04709 | 1.01220 | 19,135 / 19,135 |
| NCAAB | TOTAL | 1.04739 | 1.02439 | 19,161 / 19,162 |
| NFL | SPREAD | 1.02917 | 1.01401 | 4,476 / 4,477 |
| NFL | TOTAL | 1.03066 | 1.01184 | 4,547 / 4,548 |

Real spread-total outcome correlation on test pairs (Marcus joined games):

| Sport | Test joined games | Observed P(home cover & over) | Independence product | Outcome corr |
|---|---:|---:|---:|---:|
| NBA | 2,717 | 0.2488 | 0.2520 | -0.0129 |
| NCAAB | 3,689 | 0.2426 | 0.2422 | +0.0016 |
| NFL | 831 | 0.2611 | 0.2638 | -0.0106 |

Observation: real overround is about 1.046-1.050 (roughly 4.6-5.0% two-way vig), and real spread-total
outcomes are nearly uncorrelated (|r| <= ~0.02). There is no evidence in these real facts that a flat
same-game correlation haircut is exploitable in this export; the synthetic arena only shows where a
naive pricing rule would be vulnerable if it existed.

