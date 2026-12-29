# MA-01 — Period-market 85–97c high-price leg calibration & ROI scan
**Verdict: NO EDGE** (EDGE=False, DEPLOYABLE_FIX=False; research only, no bets/live wiring).
Generated: 2026-12-28T06:22:30.982791+00:00
## 1. What was tested
Untested high-leverage idea: high-price (85–97c) **1Q / 1H / quarter / NHL period** legs on real Kalshi pregame quotes — including 1H team totals (`KXNBA1HTEAMTOTAL`) and quarter/half totals, which prior 1Q/1H studies did not scan as a real-ask high-price calibration family. Both YES (ask) and NO (1 − bid) sides are tested, with exact Kalshi taker fees and a chronological split.
## 2. Data audit & guardrails
- Real Kalshi period snapshots: 79,340 tickers, 49 ET dates (2026-11-06..2026-12-26), 9,204 events. Quotes are pre-tip top-of-book (lag 120–300 min), **no sizes**.
- After spread ≤ 5c filter and bands 85–97c: 19,551 side-legs across 49 ET dates.
- Split: train dates ≤ 2026-12-01 (24 dates), test later dates (25 dates).
- ET `slate_date` comes from `close_time` UTC converted to America/New_York (ticker date token as fallback); dates > 2026-12-26 and Nov 28–29 excluded.
- Real asks only; no `translated_main_fair` / zero-vig synthetic asks. Taker fee = `ceil(0.07·p·(1−p)·100)/100`. No maker claim (no fill data).
- Formal variants: 63 (sport×period×mtype×band×side and pooled sport×mtype×band×side, n≥50, ≥5 dates; BH over all 63).

## 3. Results
- BH q≤0.05 certified winners (also n≥50, ≥5 dates, positive full/train/test, date cluster t≥3.0): **0**.
- Cells with positive full, train and test ROI: **4** of 63.

### Top 15 formal variants (85–95c)
| variant | n | dates | price | hit | hit−ask pp | ROI post-fee | cluster t | BH q | train ROI | test ROI |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| cell|NBA|1H|TEAMTOTAL|85-90|YES | 305 | 34 | 0.871 | 0.9049 | +3.44 | +2.81% | 1.10 | 1 | +6.82% | +2.10% |
| pooled|NBA|TEAMTOTAL|85-90|YES | 305 | 34 | 0.871 | 0.9049 | +3.44 | +2.81% | 1.10 | 1 | +6.82% | +2.10% |
| cell|NBA|1H|TEAMTOTAL|90-95|YES | 232 | 33 | 0.916 | 0.9440 | +2.82 | +1.97% | -0.26 | 1 | +3.42% | +1.80% |
| pooled|NBA|TEAMTOTAL|90-95|YES | 232 | 33 | 0.916 | 0.9440 | +2.82 | +1.97% | -0.26 | 1 | +3.42% | +1.80% |
| cell|NBA|4Q|SPREAD|85-90|NO | 295 | 46 | 0.872 | 0.8949 | +2.26 | +1.46% | 1.90 | 1 | +6.99% | -0.33% |
| cell|NBA|1H|TOTAL|85-90|NO | 368 | 47 | 0.871 | 0.8886 | +1.77 | +0.85% | 0.75 | 1 | +1.81% | -0.13% |
| cell|NBA|3Q|TOTAL|85-90|YES | 187 | 46 | 0.867 | 0.8824 | +1.55 | +0.72% | -0.30 | 1 | +2.81% | -0.53% |
| cell|NBA|1Q|TOTAL|85-90|NO | 272 | 46 | 0.871 | 0.8860 | +1.51 | +0.61% | 1.32 | 1 | +5.90% | -4.46% |
| cell|NBA|2H|TOTAL|90-95|YES | 187 | 29 | 0.922 | 0.9305 | +0.89 | -0.10% | 0.02 | 1 | +7.04% | -0.46% |
| cell|NBA|1Q|TOTAL|90-95|NO | 345 | 46 | 0.920 | 0.9275 | +0.71 | -0.27% | 1.43 | 1 | +1.92% | -2.00% |
| cell|NBA|4Q|SPREAD|90-95|NO | 485 | 47 | 0.921 | 0.9278 | +0.64 | -0.36% | -0.79 | 1 | -1.59% | +0.28% |
| cell|NBA|1H|TEAMTOTAL|90-95|NO | 254 | 42 | 0.915 | 0.9213 | +0.64 | -0.39% | 0.72 | 1 | +0.50% | -0.74% |
| pooled|NBA|TEAMTOTAL|90-95|NO | 254 | 42 | 0.915 | 0.9213 | +0.64 | -0.39% | 0.72 | 1 | +0.50% | -0.74% |
| cell|NBA|4Q|TOTAL|85-90|YES | 171 | 44 | 0.868 | 0.8713 | +0.29 | -0.82% | -0.63 | 1 | -2.33% | -0.11% |
| cell|NHL|3P|SPREAD|85-90|NO | 291 | 47 | 0.869 | 0.8694 | -0.00 | -1.13% | -0.92 | 1 | -2.12% | +0.17% |

### 95–97c sensitivity (descriptive; outside primary BH family)
| cell | n | dates | price | hit | hit−ask pp | ROI post-fee | cluster t |
|---|---:|---:|---:|---:|---:|---:|---:|
| NBA|1Q|TOTAL|NO | 115 | 42 | 0.953 | 0.9652 | +1.18 | +0.19% | -0.32 |
| NBA|2Q|TOTAL|NO | 84 | 39 | 0.954 | 0.9643 | +1.05 | +0.05% | -0.54 |
| NBA|4Q|SPREAD|NO | 165 | 40 | 0.954 | 0.9636 | +0.92 | -0.07% | -0.21 |
| NBA|4Q|TOTAL|NO | 82 | 40 | 0.953 | 0.9512 | -0.16 | -1.20% | 0.53 |
| NBA|2Q|TOTAL|YES | 145 | 34 | 0.953 | 0.9517 | -0.14 | -1.20% | 0.28 |
| NBA|1Q|WINNER|NO | 180 | 36 | 0.958 | 0.9500 | -0.76 | -1.82% | -1.25 |
| NBA|2Q|SPREAD|NO | 146 | 40 | 0.954 | 0.9452 | -0.90 | -1.98% | -0.93 |
| NBA|1H|SPREAD|NO | 554 | 47 | 0.955 | 0.9458 | -0.94 | -2.00% | -0.94 |
| NBA|1H|TOTAL|YES | 228 | 45 | 0.953 | 0.9430 | -1.02 | -2.10% | -1.06 |
| NBA|3Q|TOTAL|YES | 136 | 41 | 0.952 | 0.9412 | -1.12 | -2.19% | -0.73 |

## 4. Red-team notes
- Single 2026-27 season (Nov 6–Dec 26), 49 ET dates; no cross-season replication is possible because Kalshi period markets started in 2026-27.
- Quotes are at T−2h top-of-book, with no depth/size; fills at these asks are unproven for large size. No maker/liquidity claim.
- Any surviving cell would still need forward shadowing on dates after 2026-12-26 (not opened here) and a multi-look gate before promotion.

## 5. Files
- `research/freebuff_runs/ma01_period_high_price_scan.py` (script)
- `research/freebuff_runs/ma01_period_high_price_scan.json` (full results)
- `research/freebuff_runs/ma01_period_high_price_scan.md` (this report)
