# MA-03 — Period-market same-game positive-correlation stacks
**Verdict: NO EDGE** (EDGE=False, DEPLOYABLE_FIX=False; research only).
Generated: 2026-12-28T06:30:42.413454+00:00
## 1. What was tested
Untested high-leverage idea: same-game **period-market positive-correlation stacks** built from real Kalshi 85–95c legs (one leg per game × family × team × side closest to 88c). Pair families: 1H total + 1Q total, 1H team total + 1H total, team A + team B 1H team totals, 1H total + 2H total, NHL 1P total + 2P total. For each pair we compare realized joint hit with the product of real asks after exact fees and after empirical RFQ haircuts (W4 median 0.834, DISC-002 0.862, optimistic 0.90), and report break-even haircut.

## 2. Data & guardrails
- Real Kalshi period panel: 79,340 tickers, 49 ET dates (2026-11-06..2026-12-26), pre-tip quotes T−2h, spread ≤5c.
- Selected legs: 9,284 in 85–95c; 10,182 in 80–95c (sensitivity). Split date 2026-12-01.
- Real asks only; exact taker fees; no synthetic asks; no maker claim; dates > 2026-12-26 and Nov 28–29 excluded.

## 3. Results
- Formal pair variants: 9; BH q≤0.05 winners (with n≥50, ≥15 dates, positive full/train/test, cluster t≥3, positive after h=0.834): **0**.
| variant | n | dates | price prod | hit A | hit B | joint | lift | ROI 0% haircut | ROI h=.834 | ROI h=.862 | break-even h | cluster t | BH q | train/test ROI |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|
| 1Htot+1Qtot|NO | 302 | 46 | 0.775 | 0.891 | 0.901 | 0.848 | 1.057 | +7.06% | -10.38% | -7.44% | 0.932 | 2.14 | 0.0843 | +8.24% / +5.77% |
| 1Hteam+1Htot|YES | 350 | 36 | 0.781 | 0.906 | 0.880 | 0.840 | 1.054 | +5.36% | -11.81% | -8.91% | 0.948 | 1.20 | 0.359 | +9.44% / +4.50% |
| 1Hteam+1Htot|NO | 417 | 43 | 0.772 | 0.863 | 0.873 | 0.811 | 1.076 | +2.81% | -13.93% | -11.10% | 0.972 | 2.57 | 0.0614 | +0.96% / +3.69% |
| teamA+teamB|YES | 160 | 32 | 0.782 | 0.894 | 0.912 | 0.812 | 0.996 | +1.87% | -14.71% | -11.91% | 0.982 | -0.30 | 0.794 | +10.47% / +0.85% |
| 1Htot+1Qtot|YES | 306 | 46 | 0.782 | 0.869 | 0.873 | 0.797 | 1.051 | -0.10% | -16.36% | -13.61% | 1.001 | -1.16 | 0.939 | -2.87% / +2.94% |
| 1Htot+2Htot|NO | 163 | 41 | 0.776 | 0.896 | 0.859 | 0.779 | 1.013 | -1.43% | -17.47% | -14.77% | 1.016 | 0.86 | 0.446 | -5.57% / -0.04% |
| 1Htot+2Htot|YES | 128 | 29 | 0.783 | 0.859 | 0.883 | 0.773 | 1.019 | -3.35% | -19.07% | -16.42% | 1.032 | -0.15 | 0.794 | -14.97% / -2.04% |
| teamA+teamB|NO | 190 | 39 | 0.773 | 0.842 | 0.874 | 0.747 | 1.016 | -5.15% | -20.57% | -17.97% | 1.055 | 0.38 | 0.633 | -7.33% / -4.33% |
| 1Ptot+2Ptot|YES | 224 | 44 | 0.786 | 0.808 | 0.897 | 0.732 | 1.010 | -8.49% | -23.36% | -20.85% | 1.095 | -1.58 | 0.939 | -6.12% / -10.95% |

### Broad-band 80–95c sensitivity (descriptive)
| variant | n | dates | price prod | joint | lift | ROI 0% | ROI h=.834 | break-even h |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| 1Htot+1Qtot|NO | 312 | 46 | 0.772 | 0.849 | 1.058 | +7.60% | -9.93% | 0.927 |
| 1Hteam+1Htot|YES | 385 | 39 | 0.774 | 0.839 | 1.054 | +6.14% | -11.15% | 0.942 |
| teamA+teamB|YES | 174 | 34 | 0.777 | 0.822 | 0.997 | +3.83% | -13.07% | 0.964 |
| 1Hteam+1Htot|NO | 440 | 43 | 0.770 | 0.811 | 1.074 | +3.30% | -13.52% | 0.968 |
| 1Htot+1Qtot|YES | 315 | 46 | 0.779 | 0.787 | 1.056 | -0.96% | -17.07% | 1.009 |
| 1Htot+2Htot|NO | 176 | 44 | 0.771 | 0.773 | 1.010 | -1.63% | -17.63% | 1.018 |
| 1Htot+2Htot|YES | 139 | 32 | 0.777 | 0.770 | 1.016 | -3.06% | -18.82% | 1.030 |
| teamA+teamB|NO | 203 | 40 | 0.769 | 0.749 | 1.014 | -4.46% | -19.99% | 1.048 |
| 1Ptot+2Ptot|YES | 310 | 44 | 0.775 | 0.732 | 1.003 | -7.15% | -22.24% | 1.080 |

## 4. Red-team notes
- The pair selection is deterministic on pregame prices only; no outcome-based selection. Date-cluster t and fixed chronological split are reported.
- Pair legs are correlated by construction; `n` pairs overstate independent games (pairs per game up to 2–4). Treat cluster t and game counts as the real sample-size discipline.
- No actual RFQ fill quotes exist for period-market combos; haircut stress uses W4/DISC-002 empirical fill/fair values from full-game combos. Any 0%-haircut positive cell that fails at h=0.834 is not actionable.
- Single 2026-27 season; forward shadow dates after 2026-12-26 stay unopened.

## 5. Files
- `research/freebuff_runs/ma03_period_corr_stacks.py`
- `research/freebuff_runs/ma03_period_corr_stacks.json`
- `research/freebuff_runs/ma03_period_corr_stacks.md`
