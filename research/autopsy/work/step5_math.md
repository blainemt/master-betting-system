## Ticket math
distinct-leg hit rate by band: {'80-85': (0.7934, 1302), '85-90': (0.8708, 2345), '90-92': (0.915, 1318), '92-95': (0.92, 1863), '95-98': (0.9608, 637), '98+': (0.9799, 199), '<80': (0.6979, 1559)}
closed tickets 656; fully priced 502; wins among fully priced 13
sum of market-implied win prob (fully priced) = 16.38; sum of empirical-rate win prob (independence) = 20.44; actual wins = 13

| legs | tickets | wins | avg legs | avg leg price | median market-implied win % | median empirical win % | expected wins (implied) | expected wins (empirical) | median misses |
|---|---|---|---|---|---|---|---|---|---|
| 2-5 | 11 | 2 | 3.3 | 51.4% | 7.908% | 33.990% | 2.59 | 4.08 | 2 |
| 6-10 | 19 | 2 | 8.3 | 75.6% | 24.260% | 23.663% | 4.62 | 4.85 | 2 |
| 11-20 | 94 | 0 | 15.9 | 75.4% | 0.733% | 1.335% | 4.06 | 3.86 | 3.0 |
| 21-30 | 74 | 2 | 25.2 | 81.3% | 0.525% | 0.210% | 1.70 | 1.47 | 5.0 |
| 31-45 | 138 | 0 | 37.5 | 86.4% | 0.600% | 0.451% | 1.67 | 1.43 | 5.0 |
| 46-60 | 70 | 0 | 52.1 | 89.6% | 0.335% | 0.299% | 0.47 | 0.42 | 6.0 |
| 61-80 | 53 | 1 | 70.3 | 90.6% | 0.121% | 0.099% | 0.11 | 0.10 | 6 |
| 81-200 | 37 | 1 | 99.1 | 92.5% | 0.067% | 0.060% | 0.04 | 0.04 | 5 |

| ticket min leg price | tickets | wins | avg legs | median implied win % | expected wins implied | expected wins empirical |
|---|---|---|---|---|---|---|
| <80 | 256 | 7 | 27.2 | 0.327% | 5.11 | 9.73 |
| 80-85 | 96 | 3 | 41.9 | 0.688% | 5.00 | 4.57 |
| 85-90 | 98 | 1 | 51.7 | 0.700% | 3.82 | 3.70 |
| 90-92 | 51 | 2 | 72.6 | 0.365% | 1.77 | 1.77 |
| 92+ | 1 | 0 | 6.0 | 67.504% | 0.68 | 0.66 |

placed before Dec 25: tickets 504, wins 14, avg legs 31.2, leg hit rate 82.5%, avg misses/ticket 5.46, stake $1231.04, expected wins implied 13.76 (fully priced 363)
Dec 25-27: tickets 91, wins 3, avg legs 47.9, leg hit rate 89.4%, avg misses/ticket 5.04, stake $374.13, expected wins implied 2.18 (fully priced 82)
Dec 28-29 (holdout): tickets 51, wins 0, avg legs 61.5, leg hit rate 91.3%, avg misses/ticket 3.90, stake $243.97, expected wins implied 0.32 (fully priced 50)

## Tier math
| per-leg hit rate | 50x legs | P(win) | 100x legs | P(win) | 250x legs | P(win) | 500x legs | P(win) | 1000x legs | P(win) |
|---|---|---|---|---|---|---|---|---|---|---|
| 85% | 25 | 1.72% | 29 | 0.90% | 34 | 0.40% | 39 | 0.18% | 43 | 0.09% |
| 90% | 38 | 1.82% | 44 | 0.97% | 53 | 0.38% | 59 | 0.20% | 66 | 0.10% |
| 91.5% (observed 90-92 band) | 45 | 1.84% | 52 | 0.99% | 63 | 0.37% | 70 | 0.20% | 78 | 0.10% |
| 92% (observed 92-95 band) | 47 | 1.99% | 56 | 0.94% | 67 | 0.37% | 75 | 0.19% | 83 | 0.10% |
| 95.3% (observed 95-98 band) | 82 | 1.93% | 96 | 0.98% | 115 | 0.39% | 130 | 0.19% | 144 | 0.10% |
| 97.3% (observed 98+ band) | 143 | 2.00% | 169 | 0.98% | 202 | 0.40% | 228 | 0.19% | 253 | 0.10% |
| 96% | 96 | 1.99% | 113 | 0.99% | 136 | 0.39% | 153 | 0.19% | 170 | 0.10% |
| 98% | 194 | 1.99% | 228 | 1.00% | 274 | 0.39% | 308 | 0.20% | 342 | 0.10% |

| legs | 90% legs | 92% legs | 95% legs | 97% legs | 98% legs |
|---|---|---|---|---|---|
| 5 | 59.05% | 65.91% | 77.38% | 85.87% | 90.39% |
| 10 | 34.87% | 43.44% | 59.87% | 73.74% | 81.71% |
| 15 | 20.59% | 28.63% | 46.33% | 63.33% | 73.86% |
| 20 | 12.16% | 18.87% | 35.85% | 54.38% | 66.76% |
| 30 | 4.24% | 8.20% | 21.46% | 40.10% | 54.55% |
| 40 | 1.48% | 3.56% | 12.85% | 29.57% | 44.57% |
| 50 | 0.52% | 1.55% | 7.69% | 21.81% | 36.42% |
| 60 | 0.18% | 0.67% | 4.61% | 16.08% | 29.76% |
| 80 | 0.02% | 0.13% | 1.65% | 8.74% | 19.86% |

  80-85: hit 79.3% vs price 82.2% -> ratio 0.966; 40-leg ticket EV -75%
  85-90: hit 87.1% vs price 87.2% -> ratio 0.999; 40-leg ticket EV -4%
  90-92: hit 91.5% vs price 90.5% -> ratio 1.011; 40-leg ticket EV +56%
  92-95: hit 92.0% vs price 93.0% -> ratio 0.990; 40-leg ticket EV -34%
  95-98: hit 96.1% vs price 95.8% -> ratio 1.002; 40-leg ticket EV +10%
  98+: hit 98.0% vs price 98.5% -> ratio 0.995; 40-leg ticket EV -18%
  <80: hit 69.8% vs price 69.6% -> ratio 1.002; 40-leg ticket EV +9%

  all fully priced: tickets 502, actual wins 13, expected under independence using empirical leg rates 20.44, market-implied 16.38
  avg price >= 0.90: tickets 142, actual wins 5, expected under independence using empirical leg rates 6.22, market-implied 6.61