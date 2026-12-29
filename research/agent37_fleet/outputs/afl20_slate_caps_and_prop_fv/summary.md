# AFL-20 — Slate exposure caps and player-prop fair value

Research/paper only. No live models, parlay builders, trading scripts, or bets were changed.

- Main batch: e753681ee9ee4cb2b427492db99a4aae; 36/36 logical shards succeeded.
- Total Agent37 cost including staging: $0.013527; remaining balance <redacted>.
- Cleanup errors: []; remaining AFL-20 sandboxes: 0.
- Maximum game date: 2026-12-26; rows on or after 2026-12-27: 0. Odds API credits: 0.
- Tests: 226 (6 primary, 220 exploratory). Promoted: 0.
- All historical dates through 2026-12-26 were available to earlier batches; forward periods are retrospective, not an untouched prospective holdout.

## Primary hypotheses

P01–P03 test incremental savings over the frozen AFL-19 gate. P04–P05 test net ROI. P06 tests the difference in bust rates.

| ID | Hypothesis | N | Games | Dates | Effect | t game / date | Primary BH q | Primary Bonferroni | Full BH q | Full Bonferroni | Promoted |
|---|---|---|---|---|---|---|---|---|---|---|---|
| P01 | forward265 / gate+leg1 | 265 | 768 | 48 | +0.1239 | +1.88 / +1.50 | 0.2818 | 0.8453 | 0.3791 | 1 | no |
| P02 | forward265 / gate+leg2+legs8 | 265 | 768 | 48 | +0.2938 | +2.41 / +2.33 | 0.08028 | 0.1458 | 0.07227 | 1 | no |
| P03 | forward265 / gate+leg2+mult50 | 265 | 768 | 48 | +0.2966 | +2.34 / +2.29 | 0.08028 | 0.1606 | 0.07754 | 1 | no |
| P04 | forward / sb_consensus_fair / 0.15-0.85 / spread<=0.03 / edge>=0.03 / one_per_player_game | 85 | 36 | 6 | -0.2047 | -1.17 / -1.41 | 0.3725 | 1 | 0.5326 | 1 | no |
| P05 | forward / sharpest_available_fair / 0.20-0.80 / spread<=0.05 / edge>=0.05 / one_per_player_game | 44 | 28 | 6 | -0.1134 | -0.49 / -1.32 | 0.7502 | 1 | 1 | 1 | no |
| P06 | forward / inverse / CORE5 / sb_consensus_fair / gap>=0.03 / one_per_player_game | 5 | 5 | 4 | +0.0000 | — / — | 1 | 1 | 1 | 1 | no |

No primary hypothesis cleared promotion. Twenty exploratory ticket-cap tests met the numerical full-ledger criteria when compared with the ungated baseline; they were not promoted because they were not preregistered primary hypotheses. These tests largely measure reduced exposure to a heavily losing ticket history, and most retained portfolios still lost money.

## Track 1 — Chronological ticket caps

Each policy processes tickets in placement order and resets on each Pacific placement date. Only earlier retained tickets consume exposure. A leg is identified by ticker and side. The same chronological decisions are reported for all 574 tickets, the 265 forward CORE5 tickets, and December 26.

Net savings = gross losses prevented minus foregone profits. The t statistics for P01–P03 refer to incremental savings over the AFL-19 gate; other ticket tests compare against the ungated baseline.

### 265 forward CORE5 tickets

| Policy | Retained | Retained winners | Gross losses prevented | Net savings | Incremental vs gate | Retained P&L | Retained ROI | Worst day | Worst-day reduction | t game / date | Ex-top | LODO min |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| baseline | 265/265 | 13 | $0.00 | $0.00 | -$270.58 | -$497.64 | -66.2% | -$178.80 | $0.00 | — / — | +0.0000 | +0.0000 |
| gate+leg1 | 84/265 | 8 | $482.19 | $363.76 | $93.18 | -$133.87 | -56.3% | -$23.37 | $155.43 | +1.88 / +1.50 | +0.1787 | +0.0903 |
| gate+game3 | 95/265 | 9 | $447.22 | $383.56 | $112.98 | -$114.08 | -39.6% | -$23.93 | $154.87 | +4.22 / +4.28 | +0.5140 | +0.3832 |
| gate+leg2+legs6 | 9/265 | 3 | $654.27 | $493.49 | $222.91 | -$4.15 | -10.7% | -$11.00 | $167.80 | +4.00 / +3.98 | +0.7152 | +0.5489 |
| gate+leg2+legs8 | 11/265 | 3 | $652.31 | $491.53 | $220.95 | -$6.11 | -15.0% | -$11.00 | $167.80 | +2.41 / +2.33 | +0.3500 | +0.2503 |
| gate+leg2+mult50 | 20/265 | 5 | $644.66 | $493.60 | $223.03 | -$4.03 | -7.8% | -$19.98 | $158.82 | +2.34 / +2.29 | +0.3527 | +0.2378 |
| gate | 142/265 | 12 | $302.37 | $270.58 | $0.00 | -$227.06 | -51.0% | -$49.87 | $128.94 | +3.05 / +3.12 | +0.3626 | +0.2471 |
| gate+legs4 | 6/265 | 2 | $671.43 | $509.78 | $239.20 | $12.14 | +58.1% | -$0.65 | $178.15 | +4.15 / +4.16 | +0.7370 | +0.5774 |
| gate+leg2+mult10 | 12/265 | 5 | $669.03 | $517.97 | $247.39 | $20.34 | +75.1% | -$5.00 | $173.80 | +4.52 / +4.49 | +0.7480 | +0.6004 |
| leg1 | 130/265 | 8 | $385.65 | $267.23 | -$3.35 | -$230.41 | -68.9% | -$30.80 | $148.00 | +2.39 / +2.31 | +0.4120 | +0.1999 |
| gate+legs6 | 13/265 | 3 | $635.72 | $474.94 | $204.36 | -$22.70 | -39.4% | -$11.00 | $167.80 | +3.77 / +3.76 | +0.6903 | +0.5166 |
| gate+leg2+mult25 | 17/265 | 5 | $653.15 | $502.09 | $231.51 | $4.46 | +10.4% | -$14.99 | $163.81 | +4.49 / +4.47 | +0.7267 | +0.5901 |
| leg2 | 179/265 | 11 | $255.50 | $211.36 | -$59.22 | -$286.28 | -58.9% | -$61.02 | $117.78 | +2.61 / +2.60 | +0.2833 | +0.1632 |
| gate+legs8 | 15/265 | 3 | $633.76 | $472.98 | $202.40 | -$24.66 | -41.4% | -$11.00 | $167.80 | +3.74 / +3.74 | +0.6877 | +0.5132 |
| game2 | 105/265 | 8 | $448.43 | $372.43 | $101.85 | -$125.21 | -44.5% | -$21.98 | $156.82 | +3.82 / +3.75 | +0.4991 | +0.3552 |
| gate+mult10 | 14/265 | 5 | $668.80 | $517.75 | $247.17 | $20.11 | +73.2% | -$5.00 | $173.80 | +4.52 / +4.49 | +0.7477 | +0.6000 |
| game3 | 134/265 | 9 | $387.91 | $324.25 | $53.67 | -$173.39 | -49.9% | -$23.93 | $154.87 | +3.23 / +3.21 | +0.4345 | +0.2798 |
| gate+mult25 | 21/265 | 5 | $638.73 | $487.67 | $217.10 | -$9.96 | -17.3% | -$19.98 | $158.82 | +4.42 / +4.40 | +0.7074 | +0.5737 |
| legs4 | 6/265 | 2 | $671.43 | $509.78 | $239.20 | $12.14 | +58.1% | -$0.65 | $178.15 | +4.15 / +4.16 | +0.7370 | +0.5774 |
| gate+mult50 | 24/265 | 5 | $630.24 | $479.18 | $208.61 | -$18.45 | -27.9% | -$24.98 | $153.82 | +4.38 / +4.38 | +0.6960 | +0.5676 |
| legs6 | 14/265 | 3 | $634.70 | $473.92 | $203.34 | -$23.71 | -40.5% | -$11.00 | $167.80 | +3.75 / +3.75 | +0.6890 | +0.5148 |
| gate+leg1+legs4 | 3/265 | 2 | $680.78 | $519.13 | $248.55 | $21.49 | +188.8% | -$0.65 | $178.15 | +4.23 / +4.25 | +0.7496 | +0.5937 |
| legs8 | 17/265 | 3 | $631.36 | $470.58 | $200.00 | -$27.06 | -43.7% | -$11.00 | $167.80 | +3.72 / +3.71 | +0.6845 | +0.5090 |
| gate+leg1+legs6 | 9/265 | 3 | $654.27 | $493.49 | $222.91 | -$4.15 | -10.7% | -$11.00 | $167.80 | +4.00 / +3.98 | +0.7152 | +0.5489 |
| mult10 | 21/265 | 5 | $654.71 | $503.65 | $233.07 | $6.01 | +14.5% | -$7.50 | $171.30 | +4.33 / +4.28 | +0.7288 | +0.5754 |
| gate+leg1+legs8 | 11/265 | 3 | $652.31 | $491.53 | $220.95 | -$6.11 | -15.0% | -$11.00 | $167.80 | +3.98 / +3.96 | +0.7126 | +0.5455 |
| mult25 | 38/265 | 5 | $603.54 | $452.48 | $181.90 | -$45.16 | -48.7% | -$29.97 | $148.83 | +4.12 / +4.05 | +0.6602 | +0.5297 |
| gate+leg1+mult10 | 12/265 | 5 | $669.03 | $517.97 | $247.39 | $20.34 | +75.1% | -$5.00 | $173.80 | +4.52 / +4.49 | +0.7480 | +0.6004 |
| mult50 | 48/265 | 5 | $576.67 | $425.61 | $155.04 | -$72.02 | -60.2% | -$44.95 | $133.85 | +3.99 / +3.90 | +0.6242 | +0.5089 |
| gate+leg1+mult25 | 16/265 | 5 | $658.14 | $507.09 | $236.51 | $9.45 | +24.9% | -$9.99 | $168.81 | +4.47 / +4.45 | +0.7334 | +0.5901 |
| gate+leg2 | 111/265 | 11 | $395.09 | $350.95 | $80.38 | -$146.68 | -42.4% | -$29.90 | $148.90 | +4.11 / +4.18 | +0.4703 | +0.3525 |
| gate+leg1+mult50 | 17/265 | 5 | $656.04 | $504.98 | $234.40 | $7.35 | +18.3% | -$9.99 | $168.81 | +4.44 / +4.42 | +0.7306 | +0.5864 |
| gate+game2 | 74/265 | 8 | $493.78 | $417.77 | $147.19 | -$79.87 | -33.8% | -$21.98 | $156.82 | +4.62 / +4.65 | +0.5599 | +0.4342 |
| gate+leg2+legs4 | 3/265 | 2 | $680.78 | $519.13 | $248.55 | $21.49 | +188.8% | -$0.65 | $178.15 | +4.23 / +4.25 | +0.7496 | +0.5937 |
| gate+leg1 / count_all_historical | 70/265 | 8 | $525.77 | $407.35 | $136.77 | -$90.29 | -46.5% | -$11.98 | $166.82 | +3.78 / +3.73 | +0.5998 | +0.4073 |
| gate+leg2 / count_all_historical | 101/265 | 11 | $430.14 | $386.00 | $115.42 | -$111.63 | -35.9% | -$23.93 | $154.87 | +4.15 / +4.25 | +0.5173 | +0.3875 |
| gate+game2 / count_all_historical | 65/265 | 8 | $519.25 | $443.24 | $172.66 | -$54.40 | -25.8% | -$21.98 | $156.82 | +4.83 / +4.88 | +0.5940 | +0.4700 |
| gate+game3 / count_all_historical | 83/265 | 9 | $480.27 | $416.60 | $146.02 | -$81.03 | -31.7% | -$23.93 | $154.87 | +4.38 / +4.46 | +0.5583 | +0.4235 |

### All 574 real tickets

| Policy | Retained | Retained winners | Gross losses prevented | Net savings | Incremental vs gate | Retained P&L | Retained ROI | Worst day | Worst-day reduction | t game / date | Ex-top | LODO min |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| baseline | 574/574 | 17 | $0.00 | $0.00 | -$566.06 | -$1,290.64 | -84.4% | -$203.65 | $0.00 | — / — | +0.0000 | +0.0000 |
| gate+leg1 | 171/574 | 9 | $1,030.12 | $903.71 | $337.65 | -$386.93 | -77.5% | -$84.31 | $119.34 | +7.07 / +7.10 | +0.6197 | +0.5395 |
| gate+game3 | 179/574 | 10 | $1,025.22 | $953.58 | $387.52 | -$337.06 | -63.7% | -$75.17 | $128.47 | +8.37 / +8.94 | +0.6261 | +0.5771 |
| gate+leg2+legs6 | 15/574 | 3 | $1,448.61 | $1,278.97 | $712.91 | -$11.67 | -25.2% | -$11.00 | $192.65 | +10.12 / +10.15 | +0.8661 | +0.8114 |
| gate+leg2+legs8 | 21/574 | 3 | $1,440.30 | $1,270.66 | $704.60 | -$19.98 | -36.5% | -$11.00 | $192.65 | +9.98 / +10.06 | +0.8607 | +0.8051 |
| gate+leg2+mult50 | 43/574 | 6 | $1,416.38 | $1,260.62 | $694.56 | -$30.02 | -35.7% | -$19.98 | $183.66 | +10.78 / +10.74 | +0.8541 | +0.7991 |
| gate | 327/574 | 15 | $600.87 | $566.06 | $0.00 | -$724.58 | -75.9% | -$173.23 | $30.41 | +3.80 / +4.39 | +0.3717 | +0.3171 |
| gate+legs4 | 16/574 | 3 | $1,465.20 | $1,295.48 | $729.42 | $4.84 | +16.6% | -$2.47 | $201.18 | +10.38 / +10.34 | +0.8770 | +0.8220 |
| gate+leg2+mult10 | 22/574 | 6 | $1,458.33 | $1,302.57 | $736.51 | $11.93 | +28.3% | -$5.00 | $198.65 | +11.18 / +11.04 | +0.8816 | +0.8282 |
| leg1 | 240/574 | 9 | $871.55 | $745.15 | $179.09 | -$545.49 | -82.9% | -$84.31 | $119.34 | +6.35 / +5.99 | +0.5156 | +0.4283 |
| gate+legs6 | 24/574 | 4 | $1,428.48 | $1,259.64 | $693.58 | -$31.00 | -46.4% | -$11.00 | $192.65 | +9.65 / +9.70 | +0.8534 | +0.7968 |
| gate+leg2+mult25 | 34/574 | 6 | $1,433.36 | $1,277.60 | $711.54 | -$13.04 | -19.4% | -$14.99 | $188.66 | +10.93 / +10.89 | +0.8652 | +0.8108 |
| leg2 | 352/574 | 13 | $558.13 | $509.03 | -$57.03 | -$781.61 | -79.0% | -$148.61 | $55.04 | +4.72 / +4.80 | +0.3342 | +0.2765 |
| gate+legs8 | 30/574 | 4 | $1,420.17 | $1,251.33 | $685.27 | -$39.31 | -52.3% | -$11.00 | $192.65 | +9.52 / +9.61 | +0.8480 | +0.7905 |
| game2 | 184/574 | 10 | $1,027.15 | $946.18 | $380.13 | -$344.46 | -65.9% | -$52.03 | $151.61 | +9.09 / +8.95 | +0.6212 | +0.5678 |
| gate+mult10 | 28/574 | 7 | $1,457.52 | $1,302.56 | $736.50 | $11.92 | +27.5% | -$5.00 | $198.65 | +11.19 / +11.02 | +0.8816 | +0.8282 |
| game3 | 245/574 | 11 | $857.72 | $789.10 | $223.04 | -$501.54 | -72.4% | -$75.17 | $128.47 | +7.33 / +7.12 | +0.5181 | +0.4530 |
| gate+mult25 | 42/574 | 7 | $1,418.36 | $1,263.40 | $697.34 | -$27.24 | -33.0% | -$19.98 | $183.67 | +10.77 / +10.74 | +0.8559 | +0.8010 |
| legs4 | 16/574 | 3 | $1,465.20 | $1,295.48 | $729.42 | $4.84 | +16.6% | -$2.47 | $201.18 | +10.38 / +10.34 | +0.8770 | +0.8220 |
| gate+mult50 | 54/574 | 7 | $1,397.79 | $1,242.83 | $676.77 | -$47.81 | -46.4% | -$24.98 | $178.67 | +10.53 / +10.54 | +0.8424 | +0.7867 |
| legs6 | 26/574 | 4 | $1,402.48 | $1,233.64 | $667.58 | -$57.00 | -61.4% | -$26.84 | $176.80 | +9.76 / +9.75 | +0.8363 | +0.7772 |
| gate+leg1+legs4 | 9/574 | 2 | $1,475.13 | $1,304.61 | $738.56 | $13.97 | +73.9% | -$3.00 | $200.65 | +10.52 / +10.48 | +0.8829 | +0.8283 |
| legs8 | 34/574 | 4 | $1,391.28 | $1,222.43 | $656.38 | -$68.21 | -65.5% | -$28.34 | $175.31 | +9.60 / +9.64 | +0.8290 | +0.7687 |
| gate+leg1+legs6 | 15/574 | 3 | $1,448.61 | $1,278.97 | $712.91 | -$11.67 | -25.2% | -$11.00 | $192.65 | +10.12 / +10.15 | +0.8661 | +0.8114 |
| mult10 | 43/574 | 8 | $1,433.87 | $1,281.93 | $715.88 | -$8.71 | -12.7% | -$9.35 | $194.30 | +11.06 / +10.83 | +0.8681 | +0.8174 |
| gate+leg1+legs8 | 21/574 | 3 | $1,440.30 | $1,270.66 | $704.60 | -$19.98 | -36.5% | -$11.00 | $192.65 | +9.98 / +10.06 | +0.8607 | +0.8051 |
| mult25 | 71/574 | 8 | $1,367.22 | $1,215.28 | $649.22 | -$75.36 | -55.8% | -$29.97 | $173.68 | +10.36 / +10.25 | +0.8243 | +0.7738 |
| gate+leg1+mult10 | 22/574 | 6 | $1,458.33 | $1,302.57 | $736.51 | $11.93 | +28.3% | -$5.00 | $198.65 | +11.18 / +11.04 | +0.8816 | +0.8282 |
| mult50 | 94/574 | 8 | $1,324.06 | $1,172.12 | $606.06 | -$118.52 | -66.5% | -$44.95 | $158.70 | +9.86 / +9.81 | +0.7960 | +0.7448 |
| gate+leg1+mult25 | 31/574 | 6 | $1,440.45 | $1,284.69 | $718.63 | -$5.95 | -9.9% | -$9.99 | $193.65 | +10.98 / +10.90 | +0.8699 | +0.8158 |
| gate+leg2 | 235/574 | 12 | $828.47 | $776.34 | $210.29 | -$514.30 | -70.8% | -$148.61 | $55.04 | +5.45 / +5.96 | +0.5097 | +0.4547 |
| gate+leg1+mult50 | 35/574 | 6 | $1,434.75 | $1,278.99 | $712.93 | -$11.65 | -17.7% | -$9.99 | $193.65 | +10.95 / +10.85 | +0.8661 | +0.8118 |
| gate+game2 | 138/574 | 9 | $1,127.33 | $1,043.34 | $477.28 | -$247.30 | -58.7% | -$52.03 | $151.61 | +9.84 / +10.14 | +0.6850 | +0.6411 |
| gate+leg2+legs4 | 9/574 | 2 | $1,475.13 | $1,304.61 | $738.56 | $13.97 | +73.9% | -$3.00 | $200.65 | +10.52 / +10.48 | +0.8829 | +0.8283 |

### December 26 standalone

| Policy | Retained | Retained winners | Gross losses prevented | Net savings | Incremental vs gate | Retained P&L | Retained ROI | Worst day | Worst-day reduction | t game / date | Ex-top | LODO min |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| baseline | 40/40 | 0 | $0.00 | $0.00 | -$138.91 | -$205.50 | -100.0% | -$203.65 | $0.00 | — / — | +0.0000 | +0.0000 |
| gate+leg1 | 5/40 | 0 | $188.73 | $188.73 | $49.82 | -$16.77 | -100.3% | -$14.91 | $188.73 | — / +57.14 | +0.9231 | +0.0000 |
| gate+game3 | 5/40 | 0 | $188.74 | $188.74 | $49.83 | -$16.77 | -100.3% | -$14.91 | $188.74 | — / +57.14 | +0.9232 | +0.0000 |
| gate+leg2+legs6 | 2/40 | 0 | $203.65 | $203.65 | $64.74 | -$1.85 | -103.1% | -$1.85 | $201.79 | — / +57.14 | +0.9961 | +0.0000 |
| gate+leg2+legs8 | 2/40 | 0 | $203.65 | $203.65 | $64.74 | -$1.85 | -103.1% | -$1.85 | $201.79 | — / +57.14 | +0.9961 | +0.0000 |
| gate+leg2+mult50 | 6/40 | 0 | $183.66 | $183.66 | $44.75 | -$21.84 | -100.3% | -$19.98 | $183.66 | — / +57.14 | +0.8983 | +0.0000 |
| gate | 15/40 | 0 | $138.91 | $138.91 | $0.00 | -$66.59 | -100.1% | -$64.74 | $138.91 | — / +57.14 | +0.6794 | +0.0000 |
| gate+legs4 | 0/40 | 0 | $205.50 | $205.50 | $66.59 | $0.00 | — | $0.00 | $203.65 | — / +1851.03 | +1.0003 | +1.0000 |
| gate+leg2+mult10 | 3/40 | 0 | $198.65 | $198.65 | $59.74 | -$6.85 | -100.8% | -$5.00 | $198.65 | — / +57.14 | +0.9716 | +0.0000 |
| leg1 | 7/40 | 0 | $177.50 | $177.50 | $38.59 | -$28.01 | -100.2% | -$26.15 | $177.50 | — / +57.14 | +0.8682 | +0.0000 |
| gate+legs6 | 2/40 | 0 | $203.65 | $203.65 | $64.74 | -$1.85 | -103.1% | -$1.85 | $201.79 | — / +57.14 | +0.9961 | +0.0000 |
| gate+leg2+mult25 | 5/40 | 0 | $188.66 | $188.66 | $49.75 | -$16.84 | -100.3% | -$14.99 | $188.66 | — / +57.14 | +0.9228 | +0.0000 |
| leg2 | 12/40 | 0 | $142.63 | $142.63 | $3.72 | -$62.87 | -100.1% | -$61.02 | $142.63 | — / +57.14 | +0.6976 | +0.0000 |
| gate+legs8 | 2/40 | 0 | $203.65 | $203.65 | $64.74 | -$1.85 | -103.1% | -$1.85 | $201.79 | — / +57.14 | +0.9961 | +0.0000 |
| game2 | 4/40 | 0 | $193.65 | $193.65 | $54.74 | -$11.85 | -100.5% | -$9.99 | $193.65 | — / +57.14 | +0.9472 | +0.0000 |
| gate+mult10 | 3/40 | 0 | $198.65 | $198.65 | $59.74 | -$6.85 | -100.8% | -$5.00 | $198.65 | — / +57.14 | +0.9716 | +0.0000 |
| game3 | 5/40 | 0 | $188.67 | $188.67 | $49.76 | -$16.83 | -100.3% | -$14.98 | $188.67 | — / +57.14 | +0.9228 | +0.0000 |
| gate+mult25 | 6/40 | 0 | $183.67 | $183.67 | $44.76 | -$21.83 | -100.3% | -$19.98 | $183.67 | — / +57.14 | +0.8984 | +0.0000 |
| legs4 | 0/40 | 0 | $205.50 | $205.50 | $66.59 | $0.00 | — | $0.00 | $203.65 | — / +1851.03 | +1.0003 | +1.0000 |
| gate+mult50 | 7/40 | 0 | $178.67 | $178.67 | $39.76 | -$26.83 | -100.2% | -$24.98 | $178.67 | — / +57.14 | +0.8739 | +0.0000 |
| legs6 | 2/40 | 0 | $203.65 | $203.65 | $64.74 | -$1.85 | -103.1% | -$1.85 | $201.79 | — / +57.14 | +0.9961 | +0.0000 |
| gate+leg1+legs4 | 0/40 | 0 | $205.50 | $205.50 | $66.59 | $0.00 | — | $0.00 | $203.65 | — / +1851.03 | +1.0003 | +1.0000 |
| legs8 | 2/40 | 0 | $203.65 | $203.65 | $64.74 | -$1.85 | -103.1% | -$1.85 | $201.79 | — / +57.14 | +0.9961 | +0.0000 |
| gate+leg1+legs6 | 2/40 | 0 | $203.65 | $203.65 | $64.74 | -$1.85 | -103.1% | -$1.85 | $201.79 | — / +57.14 | +0.9961 | +0.0000 |
| mult10 | 3/40 | 0 | $198.65 | $198.65 | $59.74 | -$6.85 | -100.8% | -$5.00 | $198.65 | — / +57.14 | +0.9716 | +0.0000 |
| gate+leg1+legs8 | 2/40 | 0 | $203.65 | $203.65 | $64.74 | -$1.85 | -103.1% | -$1.85 | $201.79 | — / +57.14 | +0.9961 | +0.0000 |
| mult25 | 8/40 | 0 | $173.68 | $173.68 | $34.77 | -$31.83 | -100.2% | -$29.97 | $173.68 | — / +57.14 | +0.8495 | +0.0000 |
| gate+leg1+mult10 | 3/40 | 0 | $198.65 | $198.65 | $59.74 | -$6.85 | -100.8% | -$5.00 | $198.65 | — / +57.14 | +0.9716 | +0.0000 |
| mult50 | 11/40 | 0 | $158.70 | $158.70 | $19.79 | -$46.80 | -100.1% | -$44.95 | $158.70 | — / +57.14 | +0.7762 | +0.0000 |
| gate+leg1+mult25 | 4/40 | 0 | $193.65 | $193.65 | $54.74 | -$11.85 | -100.5% | -$9.99 | $193.65 | — / +57.14 | +0.9472 | -0.0000 |
| gate+leg2 | 8/40 | 0 | $173.75 | $173.75 | $34.84 | -$31.75 | -100.2% | -$29.90 | $173.75 | — / +57.14 | +0.8498 | +0.0000 |
| gate+leg1+mult50 | 4/40 | 0 | $193.65 | $193.65 | $54.74 | -$11.85 | -100.5% | -$9.99 | $193.65 | — / +57.14 | +0.9472 | -0.0000 |
| gate+game2 | 4/40 | 0 | $193.73 | $193.73 | $54.82 | -$11.77 | -100.5% | -$9.92 | $193.73 | — / +57.14 | +0.9476 | -0.0000 |
| gate+leg2+legs4 | 0/40 | 0 | $205.50 | $205.50 | $66.59 | $0.00 | — | $0.00 | $203.65 | — / +1851.03 | +1.0003 | +1.0000 |

Ticket coverage: {"tickets": 574, "missing_placement": 14, "missing_multiplier": 137, "multiplier_sources": {"posted_mult": 255, "missing": 137, "rfq_archive:reconstructed_leg_asks": 88, "rfq_archive:posted_mult": 43, "rfq_archive:1/prod_ask": 36, "reconstructed_leg_asks": 7, "1/prod_ask": 4, "reconstructed_staged_leg_asks": 4}, "tied_timestamp_tickets": 4}

December 26 reuse: {"unique_busted_high_prob_legs": 47, "ticket_occurrences": 208, "mean_occurrences": 4.425531914893617, "max_occurrences": 13}

### Additional ticket diagnostics

| Cohort | Policy | Retained | Net savings | Retained ROI | t game / date |
|---|---|---|---|---|---|
| all_core5 | gate | 244/444 | $493.27 | -73.3% | +3.32 / +3.86 |
| all_core5 | gate+leg1 | 140/444 | $766.10 | -75.3% | +5.95 / +5.98 |
| all_core5 | gate+leg2 | 184/444 | $663.14 | -67.6% | +4.65 / +5.09 |
| all_core5 | gate+leg2+legs8 | 18/444 | $1,090.66 | -32.7% | +8.39 / +8.57 |
| ncaab | gate | 83/130 | $72.78 | -94.3% | +3.98 / +4.26 |
| ncaab | gate+leg1 | 31/130 | $137.61 | -100.0% | +20.16 / +19.29 |
| ncaab | gate+leg2 | 51/130 | $113.21 | -100.0% | +13.91 / +14.27 |
| ncaab | gate+leg2+legs8 | 3/130 | $180.00 | -100.0% | +24.17 / +24.54 |

## Track 2 — Two-sided sportsbook versus Kalshi player props

Reproduced 95,683 two-sided sportsbook rows and 2,222 matched Kalshi contract sides. 1,004 contract sides had causal quotes with canonical tipoffs; 1,004 settled contract sides were evaluated across 343 player-games, 65 games, and 7 dates. Forward evaluation starts 2026-12-17.

The available sportsbook quotes are stale: across causal quote rows, the median age was 481.0 minutes and the 10th percentile was 215.2 minutes. This is therefore a test of the latest available prior sportsbook price, not a tightly synchronized comparison.

Each bet stakes $1 including the specified Kalshi fee and enters at the first qualifying quote. Fair values use proportional de-vigging.

### Deduplicated forward buying tests

| Test | Bets | Games | Dates | Hit rate | Net ROI | Net $ | t game / date | Ex-top ROI | LODO min |
|---|---|---|---|---|---|---|---|---|---|
| forward / sb_consensus_fair / 0.15-0.85 / spread<=0.03 / edge>=0.02 / one_per_player_game | 125 | 43 | 6 | 36.0% | -9.4% | -$11.79 | -0.64 / -0.73 | -12.0% | -17.9% |
| forward / sb_consensus_fair / 0.20-0.80 / spread<=0.05 / edge>=0.05 / one_per_player_game | 46 | 29 | 6 | 30.4% | -15.4% | -$7.09 | -0.71 / -2.04 | -22.7% | -20.0% |
| forward / sharpest_available_fair / 0.15-0.85 / spread<=0.05 / edge>=0.02 / one_per_player_game | 121 | 42 | 6 | 33.1% | -16.8% | -$20.32 | -1.21 / -1.50 | -19.5% | -23.9% |
| forward / sharpest_available_fair / 0.80-0.95 / spread<=0.03 / edge>=0.05 / one_per_player_game | 0 | 0 | 0 | — | — | $0.00 | — / — | — | — |
| forward / min_vig_book_fair / 0.20-0.80 / spread<=0.03 / edge>=0.02 / one_per_player_game | 122 | 42 | 6 | 33.6% | -15.8% | -$19.27 | -1.15 / -1.38 | -18.5% | -22.6% |
| forward / min_vig_book_fair / 0.80-0.95 / spread<=0.05 / edge>=0.05 / one_per_player_game | 0 | 0 | 0 | — | — | $0.00 | — / — | — | — |
| forward / sb_consensus_fair / 0.15-0.85 / spread<=0.03 / edge>=0.03 / one_per_player_game | 85 | 36 | 6 | 30.6% | -20.5% | -$17.40 | -1.17 / -1.41 | -24.4% | -33.0% |
| forward / sb_consensus_fair / 0.20-0.80 / spread<=0.05 / edge>=0.07 / one_per_player_game | 24 | 18 | 6 | 20.8% | -39.2% | -$9.40 | -1.49 / -2.40 | -54.5% | -47.3% |
| forward / sharpest_available_fair / 0.15-0.85 / spread<=0.05 / edge>=0.03 / one_per_player_game | 85 | 36 | 6 | 31.8% | -19.9% | -$16.95 | -1.18 / -1.34 | -23.9% | -32.4% |
| forward / sharpest_available_fair / 0.80-0.95 / spread<=0.03 / edge>=0.07 / one_per_player_game | 0 | 0 | 0 | — | — | $0.00 | — / — | — | — |
| forward / min_vig_book_fair / 0.20-0.80 / spread<=0.03 / edge>=0.03 / one_per_player_game | 85 | 36 | 6 | 32.9% | -17.2% | -$14.61 | -1.04 / -1.13 | -21.1% | -29.1% |
| forward / min_vig_book_fair / 0.80-0.95 / spread<=0.05 / edge>=0.07 / one_per_player_game | 0 | 0 | 0 | — | — | $0.00 | — / — | — | — |
| forward / sb_consensus_fair / 0.15-0.85 / spread<=0.03 / edge>=0.05 / one_per_player_game | 45 | 29 | 6 | 31.1% | -13.5% | -$6.09 | -0.61 / -1.45 | -21.0% | -20.0% |
| forward / sb_consensus_fair / 0.80-0.95 / spread<=0.03 / edge>=0.02 / one_per_player_game | 0 | 0 | 0 | — | — | $0.00 | — / — | — | — |
| forward / sharpest_available_fair / 0.15-0.85 / spread<=0.05 / edge>=0.05 / one_per_player_game | 44 | 28 | 6 | 34.1% | -11.3% | -$4.99 | -0.49 / -1.32 | -18.9% | -15.6% |
| forward / sharpest_available_fair / 0.80-0.95 / spread<=0.05 / edge>=0.02 / one_per_player_game | 0 | 0 | 0 | — | — | $0.00 | — / — | — | — |
| forward / min_vig_book_fair / 0.20-0.80 / spread<=0.03 / edge>=0.05 / one_per_player_game | 43 | 28 | 6 | 34.9% | -9.3% | -$3.99 | -0.40 / -0.91 | -16.9% | -15.6% |
| forward / sb_consensus_fair / 0.15-0.85 / spread<=0.03 / edge>=0.07 / one_per_player_game | 24 | 18 | 6 | 20.8% | -39.2% | -$9.40 | -1.49 / -2.40 | -54.5% | -47.3% |
| forward / sb_consensus_fair / 0.80-0.95 / spread<=0.03 / edge>=0.03 / one_per_player_game | 0 | 0 | 0 | — | — | $0.00 | — / — | — | — |
| forward / sharpest_available_fair / 0.15-0.85 / spread<=0.05 / edge>=0.07 / one_per_player_game | 24 | 19 | 6 | 20.8% | -39.2% | -$9.40 | -1.51 / -2.54 | -54.5% | -47.3% |
| forward / sharpest_available_fair / 0.80-0.95 / spread<=0.05 / edge>=0.03 / one_per_player_game | 0 | 0 | 0 | — | — | $0.00 | — / — | — | — |
| forward / min_vig_book_fair / 0.20-0.80 / spread<=0.03 / edge>=0.07 / one_per_player_game | 25 | 20 | 6 | 20.0% | -41.6% | -$10.40 | -1.66 / -2.99 | -56.4% | -49.6% |
| forward / sb_consensus_fair / 0.15-0.85 / spread<=0.05 / edge>=0.02 / one_per_player_game | 125 | 43 | 6 | 36.0% | -9.4% | -$11.79 | -0.64 / -0.73 | -12.0% | -17.9% |
| forward / sb_consensus_fair / 0.80-0.95 / spread<=0.03 / edge>=0.05 / one_per_player_game | 0 | 0 | 0 | — | — | $0.00 | — / — | — | — |
| forward / sharpest_available_fair / 0.20-0.80 / spread<=0.03 / edge>=0.02 / one_per_player_game | 121 | 42 | 6 | 33.1% | -16.8% | -$20.32 | -1.21 / -1.50 | -19.5% | -23.9% |
| forward / sharpest_available_fair / 0.80-0.95 / spread<=0.05 / edge>=0.05 / one_per_player_game | 0 | 0 | 0 | — | — | $0.00 | — / — | — | — |
| forward / min_vig_book_fair / 0.20-0.80 / spread<=0.05 / edge>=0.02 / one_per_player_game | 122 | 42 | 6 | 33.6% | -15.8% | -$19.27 | -1.15 / -1.38 | -18.5% | -22.6% |
| forward / sb_consensus_fair / 0.15-0.85 / spread<=0.05 / edge>=0.03 / one_per_player_game | 86 | 36 | 6 | 30.2% | -21.4% | -$18.40 | -1.23 / -1.47 | -25.3% | -33.9% |
| forward / sb_consensus_fair / 0.80-0.95 / spread<=0.03 / edge>=0.07 / one_per_player_game | 0 | 0 | 0 | — | — | $0.00 | — / — | — | — |
| forward / sharpest_available_fair / 0.20-0.80 / spread<=0.03 / edge>=0.03 / one_per_player_game | 84 | 36 | 6 | 32.1% | -19.0% | -$15.95 | -1.12 / -1.28 | -23.0% | -31.4% |
| forward / sharpest_available_fair / 0.80-0.95 / spread<=0.05 / edge>=0.07 / one_per_player_game | 0 | 0 | 0 | — | — | $0.00 | — / — | — | — |
| forward / min_vig_book_fair / 0.20-0.80 / spread<=0.05 / edge>=0.03 / one_per_player_game | 86 | 36 | 6 | 32.6% | -18.1% | -$15.61 | -1.10 / -1.19 | -22.0% | -30.0% |
| forward / sb_consensus_fair / 0.15-0.85 / spread<=0.05 / edge>=0.05 / one_per_player_game | 46 | 29 | 6 | 30.4% | -15.4% | -$7.09 | -0.71 / -2.04 | -22.7% | -20.0% |
| forward / sb_consensus_fair / 0.80-0.95 / spread<=0.05 / edge>=0.02 / one_per_player_game | 0 | 0 | 0 | — | — | $0.00 | — / — | — | — |
| forward / sharpest_available_fair / 0.20-0.80 / spread<=0.03 / edge>=0.05 / one_per_player_game | 43 | 28 | 6 | 34.9% | -9.3% | -$3.99 | -0.40 / -0.91 | -16.9% | -15.6% |
| forward / min_vig_book_fair / 0.15-0.85 / spread<=0.03 / edge>=0.02 / one_per_player_game | 122 | 42 | 6 | 33.6% | -15.8% | -$19.27 | -1.15 / -1.38 | -18.5% | -22.6% |
| forward / min_vig_book_fair / 0.20-0.80 / spread<=0.05 / edge>=0.05 / one_per_player_game | 44 | 28 | 6 | 34.1% | -11.3% | -$4.99 | -0.49 / -1.32 | -18.9% | -15.6% |
| forward / sb_consensus_fair / 0.15-0.85 / spread<=0.05 / edge>=0.07 / one_per_player_game | 24 | 18 | 6 | 20.8% | -39.2% | -$9.40 | -1.49 / -2.40 | -54.5% | -47.3% |
| forward / sb_consensus_fair / 0.80-0.95 / spread<=0.05 / edge>=0.03 / one_per_player_game | 0 | 0 | 0 | — | — | $0.00 | — / — | — | — |
| forward / sharpest_available_fair / 0.20-0.80 / spread<=0.03 / edge>=0.07 / one_per_player_game | 24 | 19 | 6 | 20.8% | -39.2% | -$9.40 | -1.51 / -2.54 | -54.5% | -47.3% |
| forward / min_vig_book_fair / 0.15-0.85 / spread<=0.03 / edge>=0.03 / one_per_player_game | 85 | 36 | 6 | 32.9% | -17.2% | -$14.61 | -1.04 / -1.13 | -21.1% | -29.1% |
| forward / min_vig_book_fair / 0.20-0.80 / spread<=0.05 / edge>=0.07 / one_per_player_game | 25 | 20 | 6 | 20.0% | -41.6% | -$10.40 | -1.66 / -2.99 | -56.4% | -49.6% |
| all_history / sb_consensus_fair / 0.15-0.85 / spread<=0.03 / edge>=0.03 / one_per_player_game | 125 | 47 | 7 | 26.4% | -31.0% | -$38.81 | -2.38 / -2.35 | -33.8% | -40.4% |
| forward / sb_consensus_fair / 0.20-0.80 / spread<=0.03 / edge>=0.02 / one_per_player_game | 125 | 43 | 6 | 36.0% | -9.4% | -$11.79 | -0.64 / -0.73 | -12.0% | -17.9% |
| forward / sb_consensus_fair / 0.80-0.95 / spread<=0.05 / edge>=0.05 / one_per_player_game | 0 | 0 | 0 | — | — | $0.00 | — / — | — | — |
| forward / sharpest_available_fair / 0.20-0.80 / spread<=0.05 / edge>=0.02 / one_per_player_game | 121 | 42 | 6 | 33.1% | -16.8% | -$20.32 | -1.21 / -1.50 | -19.5% | -23.9% |
| forward / min_vig_book_fair / 0.15-0.85 / spread<=0.03 / edge>=0.05 / one_per_player_game | 43 | 28 | 6 | 34.9% | -9.3% | -$3.99 | -0.40 / -0.91 | -16.9% | -15.6% |
| forward / min_vig_book_fair / 0.80-0.95 / spread<=0.03 / edge>=0.02 / one_per_player_game | 0 | 0 | 0 | — | — | $0.00 | — / — | — | — |
| forward / NCAAB / sb_consensus_fair / 0.15-0.85 / spread<=0.05 / edge>=0.03 / one_per_player_game | 0 | 0 | 0 | — | — | $0.00 | — / — | — | — |
| forward / sb_consensus_fair / 0.20-0.80 / spread<=0.03 / edge>=0.03 / one_per_player_game | 85 | 36 | 6 | 30.6% | -20.5% | -$17.40 | -1.17 / -1.41 | -24.4% | -33.0% |
| forward / sb_consensus_fair / 0.80-0.95 / spread<=0.05 / edge>=0.07 / one_per_player_game | 0 | 0 | 0 | — | — | $0.00 | — / — | — | — |
| forward / sharpest_available_fair / 0.20-0.80 / spread<=0.05 / edge>=0.03 / one_per_player_game | 85 | 36 | 6 | 31.8% | -19.9% | -$16.95 | -1.18 / -1.34 | -23.9% | -32.4% |
| forward / min_vig_book_fair / 0.15-0.85 / spread<=0.03 / edge>=0.07 / one_per_player_game | 25 | 20 | 6 | 20.0% | -41.6% | -$10.40 | -1.66 / -2.99 | -56.4% | -49.6% |
| forward / min_vig_book_fair / 0.80-0.95 / spread<=0.03 / edge>=0.03 / one_per_player_game | 0 | 0 | 0 | — | — | $0.00 | — / — | — | — |
| forward / sb_consensus_fair / 0.20-0.80 / spread<=0.03 / edge>=0.05 / one_per_player_game | 45 | 29 | 6 | 31.1% | -13.5% | -$6.09 | -0.61 / -1.45 | -21.0% | -20.0% |
| forward / sharpest_available_fair / 0.15-0.85 / spread<=0.03 / edge>=0.02 / one_per_player_game | 121 | 42 | 6 | 33.1% | -16.8% | -$20.32 | -1.21 / -1.50 | -19.5% | -23.9% |
| forward / sharpest_available_fair / 0.20-0.80 / spread<=0.05 / edge>=0.05 / one_per_player_game | 44 | 28 | 6 | 34.1% | -11.3% | -$4.99 | -0.49 / -1.32 | -18.9% | -15.6% |
| forward / min_vig_book_fair / 0.15-0.85 / spread<=0.05 / edge>=0.02 / one_per_player_game | 122 | 42 | 6 | 33.6% | -15.8% | -$19.27 | -1.15 / -1.38 | -18.5% | -22.6% |
| forward / min_vig_book_fair / 0.80-0.95 / spread<=0.03 / edge>=0.05 / one_per_player_game | 0 | 0 | 0 | — | — | $0.00 | — / — | — | — |
| forward / sb_consensus_fair / 0.20-0.80 / spread<=0.03 / edge>=0.07 / one_per_player_game | 24 | 18 | 6 | 20.8% | -39.2% | -$9.40 | -1.49 / -2.40 | -54.5% | -47.3% |
| forward / sharpest_available_fair / 0.15-0.85 / spread<=0.03 / edge>=0.03 / one_per_player_game | 84 | 36 | 6 | 32.1% | -19.0% | -$15.95 | -1.12 / -1.28 | -23.0% | -31.4% |
| forward / sharpest_available_fair / 0.20-0.80 / spread<=0.05 / edge>=0.07 / one_per_player_game | 24 | 19 | 6 | 20.8% | -39.2% | -$9.40 | -1.51 / -2.54 | -54.5% | -47.3% |
| forward / min_vig_book_fair / 0.15-0.85 / spread<=0.05 / edge>=0.03 / one_per_player_game | 86 | 36 | 6 | 32.6% | -18.1% | -$15.61 | -1.10 / -1.19 | -22.0% | -30.0% |
| forward / min_vig_book_fair / 0.80-0.95 / spread<=0.03 / edge>=0.07 / one_per_player_game | 0 | 0 | 0 | — | — | $0.00 | — / — | — | — |
| forward / sb_consensus_fair / 0.20-0.80 / spread<=0.05 / edge>=0.02 / one_per_player_game | 125 | 43 | 6 | 36.0% | -9.4% | -$11.79 | -0.64 / -0.73 | -12.0% | -17.9% |
| forward / sharpest_available_fair / 0.15-0.85 / spread<=0.03 / edge>=0.05 / one_per_player_game | 43 | 28 | 6 | 34.9% | -9.3% | -$3.99 | -0.40 / -0.91 | -16.9% | -15.6% |
| forward / sharpest_available_fair / 0.80-0.95 / spread<=0.03 / edge>=0.02 / one_per_player_game | 0 | 0 | 0 | — | — | $0.00 | — / — | — | — |
| forward / min_vig_book_fair / 0.15-0.85 / spread<=0.05 / edge>=0.05 / one_per_player_game | 44 | 28 | 6 | 34.1% | -11.3% | -$4.99 | -0.49 / -1.32 | -18.9% | -15.6% |
| forward / min_vig_book_fair / 0.80-0.95 / spread<=0.05 / edge>=0.02 / one_per_player_game | 0 | 0 | 0 | — | — | $0.00 | — / — | — | — |
| forward / sb_consensus_fair / 0.20-0.80 / spread<=0.05 / edge>=0.03 / one_per_player_game | 86 | 36 | 6 | 30.2% | -21.4% | -$18.40 | -1.23 / -1.47 | -25.3% | -33.9% |
| forward / sharpest_available_fair / 0.15-0.85 / spread<=0.03 / edge>=0.07 / one_per_player_game | 24 | 19 | 6 | 20.8% | -39.2% | -$9.40 | -1.51 / -2.54 | -54.5% | -47.3% |
| forward / sharpest_available_fair / 0.80-0.95 / spread<=0.03 / edge>=0.03 / one_per_player_game | 0 | 0 | 0 | — | — | $0.00 | — / — | — | — |
| forward / min_vig_book_fair / 0.15-0.85 / spread<=0.05 / edge>=0.07 / one_per_player_game | 25 | 20 | 6 | 20.0% | -41.6% | -$10.40 | -1.66 / -2.99 | -56.4% | -49.6% |
| forward / min_vig_book_fair / 0.80-0.95 / spread<=0.05 / edge>=0.03 / one_per_player_game | 0 | 0 | 0 | — | — | $0.00 | — / — | — | — |

### All-contract diagnostics

| Test | Bets | Games | Dates | Hit rate | Net ROI | Net $ | t game / date | Ex-top ROI | LODO min |
|---|---|---|---|---|---|---|---|---|---|
| forward / sb_consensus_fair / 0.15-0.85 / spread<=0.05 / edge>=0.03 / all_contracts | 110 | 36 | 6 | 31.8% | -18.6% | -$20.50 | -1.26 / -1.36 | -21.7% | -29.9% |
| forward / sb_consensus_fair / 0.20-0.80 / spread<=0.05 / edge>=0.03 / all_contracts | 110 | 36 | 6 | 31.8% | -18.6% | -$20.50 | -1.26 / -1.36 | -21.7% | -29.9% |
| forward / sb_consensus_fair / 0.80-0.95 / spread<=0.05 / edge>=0.03 / all_contracts | 0 | 0 | 0 | — | — | $0.00 | — / — | — | — |
| forward / sharpest_available_fair / 0.15-0.85 / spread<=0.05 / edge>=0.03 / all_contracts | 110 | 36 | 6 | 33.6% | -15.1% | -$16.61 | -1.01 / -1.15 | -18.1% | -24.8% |
| forward / sharpest_available_fair / 0.20-0.80 / spread<=0.05 / edge>=0.03 / all_contracts | 110 | 36 | 6 | 33.6% | -15.1% | -$16.61 | -1.01 / -1.15 | -18.1% | -24.8% |
| forward / sharpest_available_fair / 0.80-0.95 / spread<=0.05 / edge>=0.03 / all_contracts | 0 | 0 | 0 | — | — | $0.00 | — / — | — | — |
| forward / min_vig_book_fair / 0.15-0.85 / spread<=0.05 / edge>=0.03 / all_contracts | 112 | 36 | 6 | 33.9% | -14.5% | -$16.27 | -1.00 / -1.13 | -17.5% | -23.8% |
| forward / min_vig_book_fair / 0.20-0.80 / spread<=0.05 / edge>=0.03 / all_contracts | 112 | 36 | 6 | 33.9% | -14.5% | -$16.27 | -1.00 / -1.13 | -17.5% | -23.8% |
| forward / min_vig_book_fair / 0.80-0.95 / spread<=0.05 / edge>=0.03 / all_contracts | 0 | 0 | 0 | — | — | $0.00 | — / — | — | — |

### Per-sport and per-stat breakdown

| Test | Bets | Games | Dates | Hit rate | Net ROI | Net $ | t game / date | Ex-top ROI | LODO min |
|---|---|---|---|---|---|---|---|---|---|
| forward / breakdown / NBA / PTS / sb_consensus_fair / 0.15-0.85 / spread<=0.05 / edge>=0.03 | 29 | 20 | 5 | 34.5% | -13.8% | -$4.01 | -0.55 / -0.50 | -23.8% | -31.4% |
| forward / breakdown / NBA / REB / sb_consensus_fair / 0.15-0.85 / spread<=0.05 / edge>=0.03 | 35 | 22 | 6 | 37.1% | +3.7% | $1.31 | +0.14 / +0.25 | -5.4% | -11.6% |
| forward / breakdown / NFL / All / sb_consensus_fair / 0.15-0.85 / spread<=0.05 / edge>=0.03 | 0 | 0 | 0 | — | — | $0.00 | — / — | — | — |
| forward / breakdown / NHL / All / sb_consensus_fair / 0.15-0.85 / spread<=0.05 / edge>=0.03 | 1 | 1 | 1 | 0.0% | -100.0% | -$1.00 | — / — | — | — |
| forward / breakdown / NHL / NHL Points / sb_consensus_fair / 0.15-0.85 / spread<=0.05 / edge>=0.03 | 1 | 1 | 1 | 0.0% | -100.0% | -$1.00 | — / — | — | — |
| forward / breakdown / NBA / All / sb_consensus_fair / 0.15-0.85 / spread<=0.05 / edge>=0.03 | 85 | 35 | 6 | 30.6% | -20.5% | -$17.40 | -1.17 / -1.43 | -24.4% | -33.0% |
| forward / breakdown / NBA / 3PM / sb_consensus_fair / 0.15-0.85 / spread<=0.05 / edge>=0.03 | 14 | 11 | 5 | 28.6% | -44.1% | -$6.18 | -1.41 / -1.18 | -64.3% | -84.8% |
| forward / breakdown / NBA / AST / sb_consensus_fair / 0.15-0.85 / spread<=0.05 / edge>=0.03 | 24 | 20 | 6 | 29.2% | -28.3% | -$6.80 | -1.01 / -0.81 | -41.1% | -60.0% |

### Baselines, freshness, and NCAAB shadow

| Test | Bets | Games | Dates | Hit rate | Net ROI | Net $ | t game / date | Ex-top ROI | LODO min |
|---|---|---|---|---|---|---|---|---|---|
| all_history / inverse / CORE5 / sb_consensus_fair / gap>=0.05 / one_per_player_game | 5 | 5 | 4 | — | — | -$0.89 | — / — | +0.0% | +0.0% |
| all_history / sb_consensus_fair / 0.15-0.85 / spread<=0.03 / edge>=0.03 / one_per_player_game | 125 | 47 | 7 | 26.4% | -31.0% | -$38.81 | -2.38 / -2.35 | -33.8% | -40.4% |
| forward / unconditional / 0.15-0.85 / spread<=0.05 / one_per_player_game | 264 | 52 | 6 | 55.3% | -4.5% | -$11.86 | -0.89 / -0.95 | -5.5% | -7.4% |
| forward / unconditional / 0.20-0.80 / spread<=0.05 / one_per_player_game | 264 | 52 | 6 | 55.3% | -4.5% | -$11.86 | -0.89 / -0.95 | -5.5% | -7.4% |
| forward / unconditional / 0.80-0.95 / spread<=0.05 / one_per_player_game | 5 | 5 | 4 | 100.0% | +20.1% | $1.00 | +8.75 / +12.25 | +19.3% | +19.3% |
| forward / fresh60m / sb_consensus_fair / 0.15-0.85 / spread<=0.03 / edge>=0.03 / one_per_player_game | 1 | 1 | 1 | 100.0% | +228.5% | $2.29 | — / — | — | — |
| forward / fresh360m / sb_consensus_fair / 0.15-0.85 / spread<=0.03 / edge>=0.03 / one_per_player_game | 27 | 15 | 5 | 33.3% | -14.1% | -$3.79 | -0.48 / -0.58 | -26.6% | -26.7% |
| all_history / inverse / CORE5 / sb_consensus_fair / gap>=0.03 / one_per_player_game | 5 | 5 | 4 | — | — | -$0.89 | — / — | +0.0% | +0.0% |

### Inverse bust veto

The inverse test observes the first eligible high-probability quote and compares flagged and unflagged props.

| Test | Flagged | Unflagged | Flagged bust | Unflagged bust | Difference | Flagged excess vs ask | Flagged net ROI | t game / date | LODO min |
|---|---|---|---|---|---|---|---|---|---|
| forward / inverse / NFL / sb_consensus_fair / gap>=0.03 / one_per_player_game | 0 | 0 | — | — | — | — | — | — / — | — |
| forward / inverse / NHL / sb_consensus_fair / gap>=0.03 / one_per_player_game | 0 | 0 | — | — | — | — | — | — / — | — |
| forward / inverse / CORE5 / sb_consensus_fair / gap>=0.05 / all_contracts | 5 | 1 | 0.0% | 0.0% | +0.0% | -18.6% | +21.3% | — / — | +0.0% |
| all_history / inverse / CORE5 / sb_consensus_fair / gap>=0.05 / one_per_player_game | 4 | 1 | 0.0% | 0.0% | +0.0% | -19.2% | +22.2% | — / — | +0.0% |
| forward / inverse / NBA / sb_consensus_fair / gap>=0.05 / one_per_player_game | 4 | 1 | 0.0% | 0.0% | +0.0% | -19.2% | +22.2% | — / — | +0.0% |
| forward / inverse / CORE5 / sb_consensus_fair / gap>=0.03 / one_per_player_game | 4 | 1 | 0.0% | 0.0% | +0.0% | -19.2% | +22.2% | — / — | +0.0% |
| forward / inverse / NFL / sb_consensus_fair / gap>=0.05 / one_per_player_game | 0 | 0 | — | — | — | — | — | — / — | — |
| forward / inverse / CORE5 / sb_consensus_fair / gap>=0.05 / one_per_player_game | 4 | 1 | 0.0% | 0.0% | +0.0% | -19.2% | +22.2% | — / — | +0.0% |
| forward / inverse / NHL / sb_consensus_fair / gap>=0.05 / one_per_player_game | 0 | 0 | — | — | — | — | — | — / — | — |
| forward / inverse / CORE5 / sharpest_available_fair / gap>=0.03 / one_per_player_game | 4 | 1 | 0.0% | 0.0% | +0.0% | -19.2% | +22.2% | — / — | +0.0% |
| forward / inverse / CORE5 / sharpest_available_fair / gap>=0.05 / one_per_player_game | 4 | 1 | 0.0% | 0.0% | +0.0% | -19.2% | +22.2% | — / — | +0.0% |
| forward / inverse / CORE5 / min_vig_book_fair / gap>=0.03 / one_per_player_game | 4 | 1 | 0.0% | 0.0% | +0.0% | -19.2% | +22.2% | — / — | +0.0% |
| forward / inverse / CORE5 / min_vig_book_fair / gap>=0.05 / one_per_player_game | 4 | 1 | 0.0% | 0.0% | +0.0% | -19.2% | +22.2% | — / — | +0.0% |
| forward / inverse / CORE5 / sb_consensus_fair / gap>=0.03 / all_contracts | 5 | 1 | 0.0% | 0.0% | +0.0% | -18.6% | +21.3% | — / — | +0.0% |
| all_history / inverse / CORE5 / sb_consensus_fair / gap>=0.03 / one_per_player_game | 4 | 1 | 0.0% | 0.0% | +0.0% | -19.2% | +22.2% | — / — | +0.0% |
| forward / inverse / NBA / sb_consensus_fair / gap>=0.03 / one_per_player_game | 4 | 1 | 0.0% | 0.0% | +0.0% | -19.2% | +22.2% | — / — | +0.0% |

## Track 3 — Master registry

AFL-1 through AFL-19: 19 batches, 684 completed shards, $0.556875 Agent37 spend, 78,420 recorded Odds API credits, 38,979 unique within-batch hypotheses, and 0 promoted. See master_afl1_to_19_registry.md for D1–D10 and the paper-only risk-control spec.

## Limitations

- Ticket results preserve recorded stakes and profit or loss. Caps skip whole tickets and do not reallocate the unspent money.
- The all-ticket and December 26 cohorts include NCAAB tickets, consistent with AFL-19; they are diagnostic only.
- Missing multipliers exclude tickets from multiplier-cap policies; reconstructed multipliers are identified in the staging audit.
- Sportsbook data contain snapshot times but no separate bookmaker update time for each player prop.
- NCAAB is shadow-only and excluded from promotion.

## Recommendation for AFL-21

AFL-21 should stop searching this historical archive for ticket caps and prop-dislocation thresholds. Keep the frozen AFL-19 gate as a paper-only risk control and build a prospective paper evaluation with immutable pre-placement snapshots of Kalshi bid/ask, two-sided sportsbook props, injuries, and lineups.
