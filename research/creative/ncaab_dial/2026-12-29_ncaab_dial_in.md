# Men's NCAAB dial-in (Dec 29, 2026)

NCAAB only. Holdout Dec 28, 2026 through Feb 25, 2027 was not used for fitting. One final holdout check used settled Kalshi quotes for Dec 28-29.

## Data
- Closing-line backfill checkpoint covers seasons 2014-2020 (still running past 2020).
- Seasons 2021-2023 have no local closing lines.
- Seasons 2024-2026 and 2027 through Dec 27 come from data/cbb closing lines.
- Half scores exist from season 2023 onward, so 1H history is 2025-2027 only (2024 has no prior-season residual bank).
- Totals lines are thin before 2018.

The historical spread rule is a reconstruction: empirical margin residuals from earlier seasons price each team's "wins by over k" ladder, and the rung closest to 50% is the main rung. It is not a Kalshi quote.

## Selective rules
| Rule | Kalshi Dec 1-23 | Multi-season reconstruction | Holdout Dec 28-29 |
|---|---|---|---|
| Spread, top 35% confidence | 80.2% (n=551) | 82.1% (n=31,136), every season 79.9-86.1% | 87.5% (n=40) |
| 1H spread, top 50% confidence | 81.4% (n=220) | 72.7% (n=13,709), seasons 72.1-75.4% | 85.1% (n=47) |

The spread slice holds near 80% across seasons. The 1H slice does not reach 80% in the reconstruction. That reconstruction has no 1H closing line, so it is weaker evidence than the Kalshi result, which held on the small holdout.

## Accuracy at the >=0.85 ask gate, real Kalshi last pre-tip quotes
| Market | Pre-holdout hit (n) | Mean ask | Holdout hit (n) |
|---|---|---|---|
| Spread | 93.4% (6308) | 0.952 | 93.5% (628) |
| 1H spread | 93.2% (1762) | 0.955 | 96.4% (362) |
| Total | 89.8% (5844) | 0.919 | 92.3% (546) |
| 1H total | 89.2% (1310) | 0.941 | 91.7% (266) |
| Team total | 91.4% (1457) | 0.952 | no holdout rows |
| Moneyline | 96.3% (799) | 0.957 | 100% (124) |
| 1H winner | 94.9% (842) | 0.968 | 97.8% (136) |

Selective spread picks whose NO ask is >=0.85: 91.1% (n=246) pre-holdout, 100% (n=25) holdout.
Selective 1H spread picks with NO ask >=0.85: 95.6% (n=68) pre-holdout, 100% (n=26) holdout.

Historical reconstruction at reconstructed probability >=0.85: spread NO 91.8% (n=14,460), 1H spread NO 92.0% (n=2,626).

## Totals
Main-total side accuracy stays about 50% for the close and for pace, efficiency, rest, travel, conference, and tempo-mismatch models (all-features 49.7%, n=32,490). Feature correlations with total error are all under 0.02.

Synthetic alts priced from the closing-total residual distribution, probability >=0.85:
- Over: 87.8% (n=147,529), mean probability 0.879
- Under: 87.5% (n=125,088), mean probability 0.871

Side-first alts at that gate: lean under then NO on a higher total 86.2% (n=32,911); lean over then YES on a lower total 87.0% (n=141,935). Opposed alts were higher (87.6% and 88.5%). Side-first does not improve totals here.

Model-adjusted over alts at the gate hit 87.1% against a mean model probability of 0.886, worse calibrated than the market-implied price.

## Live vs shadow
No change was wired into v2 leg selection. Nothing tested improved accuracy at >=0.85 out of sample beyond the existing gate.
Shadow: selective spread rule (validated), selective 1H rule (not confirmed across seasons), totals feature and side-first variants (no gain).

## Settled-quote grading
Quote capture loop is still running. Settlement had last written Dec 28 07:22 PT because the nightly refresh was skipped for low memory and low disk. Settlement was rerun and now covers slates through Dec 29. A free hourly loop, research/creative/ncaab_dial/settle_loop.sh, rebuilds the event map and settles quotes.
