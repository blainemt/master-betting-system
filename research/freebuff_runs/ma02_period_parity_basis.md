# MA-02 — Period-market parity overlays and cross-period total basis
**Verdict: NO EDGE** (EDGE=False, DEPLOYABLE_FIX=False; research only).
Generated: 2026-12-28T06:26:51.235445+00:00
## 1. What was tested
- **A) Short-middle overlay (never-$0 unless exact-margin band):** buy period `SPREAD YES` at line s and period `WINNER NO` for the same team. Payoff is $1 unless the team wins by margin 1..floor(s); cost = spread ask + (1 − winner bid), plus exact taker fees on both legs.
- **B) Cross-period total basis:** implied median total from each Kalshi total ladder (mid-price 0.5 crossing); trade the target half total at its ~50c main rung when `target_median − sum(component_medians)` exceeds a predeclared threshold. Constructs: `1H vs 1Q+2Q`, `2H vs 3Q+4Q`, and `sum(1H team-total medians) vs 1H total`.

## 2. Data & guardrails
- Real Kalshi period panel: 79,340 tickers, 49 ET dates (2026-11-06..2026-12-26), pre-tip quotes (T−2h grid, no sizes), spread ≤ 5c.
- Overlay matched rows: 21,621 legs across 661 games / 49 dates.
- Basis trades: 1140 across constructs; split date 2026-12-01.
- ET dates from close_time UTC → America/New_York; dates > 2026-12-26 and Nov 28–29 excluded. No synthetic asks. Exact taker fee. No maker claim.

## 3. Overlay results (short-middle spread YES + winner NO)
- Formal variants (n≥50, ≥5 dates): 93; BH winners: 0.
| cell | n | dates | mean cost | mean fees | hit/payoff | gross EV no fee | ROI post-fee | cluster t | BH q | train ROI | test ROI |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| NBA|1Q|12.5 | 74 | 36 | 0.531 | 0.030 | 0.649 | +11.80% | +15.61% | 0.83 | 1 | +18.85% | +11.36% |
| NBA|1Q|14.5 | 69 | 34 | 0.486 | 0.030 | 0.580 | +9.38% | +12.36% | 0.34 | 1 | +17.41% | +6.18% |
| NBA|2H|17.5 | 102 | 26 | 0.555 | 0.030 | 0.657 | +10.19% | +12.28% | 1.89 | 1 | +28.76% | +11.61% |
| NBA|2H|19.5 | 101 | 24 | 0.530 | 0.030 | 0.614 | +8.37% | +9.58% | 0.81 | 1 | -52.38% | +11.97% |
| NBA|1H|18.5 | 101 | 39 | 0.476 | 0.031 | 0.545 | +6.88% | +7.48% | 0.22 | 1 | +13.71% | -1.27% |
| NBA|2H|15.5 | 118 | 26 | 0.597 | 0.030 | 0.661 | +6.41% | +5.38% | 0.76 | 1 | -18.37% | +6.19% |
| NBA|1H|22.5 | 62 | 35 | 0.399 | 0.030 | 0.452 | +5.26% | +5.26% | 0.16 | 1 | +24.84% | -20.91% |
| NBA|1H|20.5 | 98 | 40 | 0.449 | 0.030 | 0.490 | +4.11% | +2.32% | -0.42 | 1 | +10.80% | -11.26% |
| NBA|1H|16.5 | 227 | 47 | 0.578 | 0.031 | 0.621 | +4.31% | +1.97% | -1.05 | 1 | +11.01% | -6.44% |
| NBA|1H|14.5 | 271 | 47 | 0.625 | 0.032 | 0.668 | +4.27% | +1.61% | -0.64 | 1 | +6.73% | -3.40% |
| NBA|1Q|10.5 | 254 | 46 | 0.647 | 0.032 | 0.677 | +3.02% | -0.23% | -0.03 | 1 | -1.50% | +0.93% |
| NBA|3Q|9.5 | 166 | 44 | 0.673 | 0.034 | 0.705 | +3.17% | -0.26% | 1.08 | 1 | +8.65% | -2.43% |

## 4. Cross-period total basis results
- Formal variants (n≥50, ≥5 dates): 8; BH winners: 0.
| variant | n | dates | mean price | hit | hit−price pp | ROI post-fee | cluster t | BH q | train ROI | test ROI | over frac |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| basis|1H_vs_Q12|delta=0.10 | 182 | 44 | 0.507 | 0.5769 | +6.99 | +9.47% | 2.05 | 0.185 | +16.02% | +3.72% | 0.30 |
| basis|1H_vs_Q12|delta=0.25 | 107 | 39 | 0.508 | 0.5607 | +5.29 | +6.23% | 1.25 | 0.438 | +12.77% | +0.03% | 0.28 |
| basis|2H_vs_Q34|delta=0.75 | 85 | 27 | 0.516 | 0.5176 | +0.12 | -3.51% | 0.28 | 0.972 | +8.70% | -4.58% | 0.00 |
| basis|2H_vs_Q34|delta=0.50 | 127 | 35 | 0.521 | 0.4961 | -2.54 | -8.36% | -1.09 | 0.972 | -14.20% | -7.03% | 0.01 |
| basis|2H_vs_Q34|delta=0.25 | 144 | 35 | 0.522 | 0.4792 | -4.31 | -11.62% | -1.13 | 0.972 | -18.84% | -9.57% | 0.01 |
| basis|team_sum_vs_1H|delta=0.10 | 135 | 34 | 0.506 | 0.4519 | -5.40 | -14.07% | -1.99 | 0.972 | -41.82% | -7.41% | 0.80 |
| basis|2H_vs_Q34|delta=0.10 | 152 | 36 | 0.524 | 0.4605 | -6.31 | -15.27% | -1.41 | 0.972 | -34.15% | -8.74% | 0.01 |
| basis|team_sum_vs_1H|delta=0.25 | 86 | 30 | 0.504 | 0.4419 | -6.24 | -15.72% | -1.31 | 0.972 | -62.17% | -5.81% | 0.83 |

Underpowered threshold cells (n<50 or <5 dates, not BH-tested): 1H_vs_Q12 d=0.5 n=27; 1H_vs_Q12 d=0.75 n=9; 1H_vs_Q12 d=1.0 n=1; 2H_vs_Q34 d=1.0 n=41; team_sum_vs_1H d=0.5 n=33; team_sum_vs_1H d=0.75 n=8; team_sum_vs_1H d=1.0 n=3

## 5. Red-team notes
- Single 2026-27 period season; quotes at T−2h top-of-book without depth; no cross-season replay exists for Kalshi period markets.
- Overlay is a 2-leg synthetic position; execution assumes both legs fill at displayed top-of-book; no RFQ/maker fill claim is made.
- Basis trades need the two component ladders to be quoted on the same T−2h snapshot (enforced ≤600s); threshold selection is predeclared and BH-corrected across all variants.

## 6. Files
- `research/freebuff_runs/ma02_period_parity_basis.py`
- `research/freebuff_runs/ma02_period_parity_basis.json`
- `research/freebuff_runs/ma02_period_parity_basis.md`
