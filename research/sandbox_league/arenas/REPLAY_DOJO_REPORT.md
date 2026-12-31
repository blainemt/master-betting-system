# Time-Machine Replay Dojo - Blind Chronological Difficult-Slate Replay

Frozen finalists are replayed chronologically on the final-test split only. Difficult test slates
are the top quartile of test dates ranked by a pregame difficulty proxy (mean absolute line-gap
features per date: total_gap/spread_gap where present, else abs spread).

**Cash-out limitation:** the exported files contain no in-game quotes or cash-out prices, so an
early cash-out vs hold decision cannot be simulated honestly. This is a hold-only replay.
**Difficulty proxy limitation:** no injury/news feed is joined; difficulty is a pregame line-gap proxy.
**No refitting** happens during replay: agent genes are the frozen validation-selected finalists.

## Hardest test slates by sport

### NBA
| Rank | Test slate date | Difficulty proxy | Finalist bets on date | Aggregate finalist ROI on date |
|---:|---|---:|---:|---:|
| 1 | 2026-10-23 | 31.6957 | 28 | +19.22% |
| 2 | 2026-06-03 | 28.9475 | 3 | +59.23% |
| 3 | 2025-04-23 | 28.6188 | 3 | +27.27% |
| 4 | 2026-05-23 | 27.5282 | 2 | -100.00% |
| 5 | 2026-06-05 | 27.1199 | 4 | +19.53% |
| 6 | 2026-10-24 | 25.2341 | 14 | -24.87% |
| 7 | 2026-05-25 | 24.1809 | 5 | -100.00% |
| 8 | 2026-05-20 | 24.1035 | 0 | - |

### NCAAB
| Rank | Test slate date | Difficulty proxy | Finalist bets on date | Aggregate finalist ROI on date |
|---:|---|---:|---:|---:|
| 1 | 2026-11-05 | 32.9730 | 92 | -8.69% |
| 2 | 2026-11-06 | 30.9302 | 100 | -26.30% |
| 3 | 2026-11-09 | 29.8153 | 44 | +8.18% |
| 4 | 2026-11-07 | 29.1461 | 72 | -14.03% |
| 5 | 2026-11-08 | 28.6106 | 38 | -11.88% |
| 6 | 2026-11-10 | 27.7018 | 55 | -29.89% |
| 7 | 2026-12-16 | 26.5875 | 36 | -28.04% |
| 8 | 2026-11-11 | 26.3102 | 35 | +1.23% |

### NFL
| Rank | Test slate date | Difficulty proxy | Finalist bets on date | Aggregate finalist ROI on date |
|---:|---|---:|---:|---:|
| 1 | 2025-09-11 | 15.0000 | 3 | -34.92% |
| 2 | 2024-01-06 | 11.3750 | 8 | +80.87% |
| 3 | 2023-12-28 | 10.6250 | 4 | -76.14% |
| 4 | 2026-09-20 | 10.5714 | 30 | +37.11% |
| 5 | 2025-12-29 | 10.2500 | 6 | -69.21% |
| 6 | 2026-02-08 | 9.7500 | 5 | +68.26% |
| 7 | 2026-12-24 | 9.7500 | 6 | -37.17% |
| 8 | 2025-09-22 | 9.5000 | 3 | +30.16% |

## Replay summary by pod

| Pod | Finalists | Hard-slate bets | Hard-slate P&L ($) | Mean hard-slate ROI | Mean all-test ROI | Finalists better on hard slates |
|---|---:|---:|---:|---:|---:|---:|
| Marcus | 6 | 151 | -211.53 | -15.31% | -2.19% | 0/6 |
| Elena | 12 | 294 | -259.49 | -18.75% | -1.71% | 6/12 |
| Victor | 12 | 217 | -172.15 | -4.91% | -2.13% | 3/12 |
| Kai | 12 | 268 | 121.10 | +3.55% | +5.17% | 5/12 |
| Nadia | 12 | 262 | -307.65 | -4.82% | -7.76% | 4/12 |
| Theo | 12 | 296 | -265.15 | +0.83% | -6.71% | 5/12 |

## Finalist hard-slate replay detail

| Agent | Pod | Sport | Market | All test n | All test ROI | Hard n | Hard P&L ($) | Hard ROI | Hard hit | Hard dates |
|---|---|---|---|---:|---:|---:|---:|---:|---:|---:|
| `elena_NBA_SPREAD_g0_0837` | elena | NBA | SPREAD | 86 | +13.23% | 24 | 45.92 | +19.13% | 62.50% | 117 |
| `elena_NBA_SPREAD_g2_0474` | elena | NBA | SPREAD | 27 | -43.20% | 11 | -52.56 | -47.78% | 27.27% | 117 |
| `elena_NBA_TOTAL_g2_0330` | elena | NBA | TOTAL | 43 | -6.76% | 16 | 11.82 | +7.39% | 56.25% | 117 |
| `elena_NBA_TOTAL_g1_0073` | elena | NBA | TOTAL | 231 | -9.10% | 52 | -42.64 | -8.20% | 48.08% | 117 |
| `elena_NCAAB_SPREAD_g2_0324` | elena | NCAAB | SPREAD | 138 | +8.20% | 32 | 26.74 | +8.36% | 56.25% | 25 |
| `elena_NCAAB_SPREAD_g4_0082` | elena | NCAAB | SPREAD | 118 | -19.95% | 48 | -115.75 | -24.12% | 39.58% | 25 |
| `elena_NCAAB_TOTAL_g3_0080` | elena | NCAAB | TOTAL | 23 | -8.15% | 10 | -3.89 | -3.89% | 50.00% | 25 |
| `elena_NCAAB_TOTAL_g0_0294` | elena | NCAAB | TOTAL | 127 | -14.10% | 79 | -63.14 | -7.99% | 48.10% | 25 |
| `elena_NFL_SPREAD_g2_0368` | elena | NFL | SPREAD | 13 | +39.62% | 5 | -9.60 | -19.20% | 40.00% | 48 |
| `elena_NFL_SPREAD_g4_0037` | elena | NFL | SPREAD | 6 | +35.17% | 2 | -20.00 | -100.00% | 0.00% | 48 |
| `elena_NFL_TOTAL_g0_0393` | elena | NFL | TOTAL | 66 | -15.84% | 10 | -24.08 | -24.08% | 40.00% | 48 |
| `elena_NFL_TOTAL_g4_0406` | elena | NFL | TOTAL | 40 | +0.38% | 5 | -12.30 | -24.59% | 40.00% | 48 |
| `kai_NBA_SPREAD_g3_0433` | kai | NBA | SPREAD | 54 | -22.13% | 19 | 1.47 | +0.77% | 52.63% | 117 |
| `kai_NBA_SPREAD_g4_0188` | kai | NBA | SPREAD | 0 | +0.00% | 0 | 0.00 | +0.00% | 0.00% | 117 |
| `kai_NBA_TOTAL_g2_0074` | kai | NBA | TOTAL | 1 | +90.50% | 1 | 9.05 | +90.50% | 100.00% | 117 |
| `kai_NBA_TOTAL_g4_0475` | kai | NBA | TOTAL | 0 | +0.00% | 0 | 0.00 | +0.00% | 0.00% | 117 |
| `kai_NCAAB_SPREAD_g4_0222` | kai | NCAAB | SPREAD | 54 | +11.79% | 32 | 65.23 | +20.39% | 62.50% | 25 |
| `kai_NCAAB_SPREAD_g4_0033` | kai | NCAAB | SPREAD | 144 | +11.12% | 99 | 158.41 | +16.00% | 60.61% | 25 |
| `kai_NCAAB_TOTAL_g4_0111` | kai | NCAAB | TOTAL | 40 | -8.63% | 35 | -22.57 | -6.45% | 48.57% | 25 |
| `kai_NCAAB_TOTAL_g3_0255` | kai | NCAAB | TOTAL | 34 | -21.29% | 27 | -78.18 | -28.96% | 37.04% | 25 |
| `kai_NFL_SPREAD_g4_0210` | kai | NFL | SPREAD | 52 | -7.11% | 19 | -17.28 | -9.09% | 47.37% | 48 |
| `kai_NFL_SPREAD_g3_0432` | kai | NFL | SPREAD | 22 | +18.19% | 3 | -10.20 | -33.99% | 33.33% | 48 |
| `kai_NFL_TOTAL_g3_0194` | kai | NFL | TOTAL | 122 | -1.00% | 26 | 27.03 | +10.40% | 57.69% | 48 |
| `kai_NFL_TOTAL_g4_0384` | kai | NFL | TOTAL | 36 | -9.37% | 7 | -11.86 | -16.95% | 42.86% | 48 |
| `marcus_NBA_SGP_g4_0000` | marcus | NBA | SPREAD+TOTAL | 37 | +13.65% | 11 | 4.85 | +4.41% | 18.18% | 117 |
| `marcus_NBA_SGP_g4_0496` | marcus | NBA | SPREAD+TOTAL | 43 | -4.50% | 13 | -25.02 | -19.24% | 15.38% | 117 |
| `marcus_NCAAB_SGP_g4_0355` | marcus | NCAAB | SPREAD+TOTAL | 57 | +2.67% | 37 | -25.77 | -6.97% | 27.03% | 25 |
| `marcus_NCAAB_SGP_g4_0079` | marcus | NCAAB | SPREAD+TOTAL | 34 | -15.14% | 27 | -68.19 | -25.26% | 25.93% | 25 |
| `marcus_NFL_SGP_g4_0227` | marcus | NFL | SPREAD+TOTAL | 257 | -8.97% | 50 | -52.90 | -10.58% | 22.00% | 48 |
| `marcus_NFL_SGP_g0_0035` | marcus | NFL | SPREAD+TOTAL | 60 | -0.88% | 13 | -44.50 | -34.23% | 23.08% | 48 |
| `nadia_NBA_SPREAD_g4_0460` | nadia | NBA | SPREAD | 49 | -14.27% | 18 | -27.35 | -15.19% | 44.44% | 117 |
| `nadia_NBA_SPREAD_g3_0413` | nadia | NBA | SPREAD | 60 | -4.47% | 16 | -45.29 | -28.30% | 37.50% | 117 |
| `nadia_NBA_TOTAL_g3_0329` | nadia | NBA | TOTAL | 38 | -14.55% | 12 | -5.37 | -4.48% | 50.00% | 117 |
| `nadia_NBA_TOTAL_g3_0318` | nadia | NBA | TOTAL | 31 | -7.62% | 13 | -15.45 | -11.89% | 46.15% | 117 |
| `nadia_NCAAB_SPREAD_g2_0363` | nadia | NCAAB | SPREAD | 34 | +2.14% | 16 | -24.40 | -15.25% | 43.75% | 25 |
| `nadia_NCAAB_SPREAD_g4_0100` | nadia | NCAAB | SPREAD | 59 | -5.15% | 33 | -100.09 | -30.33% | 36.36% | 25 |
| `nadia_NCAAB_TOTAL_g4_0240` | nadia | NCAAB | TOTAL | 38 | -14.81% | 32 | -53.20 | -16.62% | 43.75% | 25 |
| `nadia_NCAAB_TOTAL_g1_0295` | nadia | NCAAB | TOTAL | 49 | -29.53% | 29 | -118.13 | -40.74% | 31.03% | 25 |
| `nadia_NFL_SPREAD_g3_0349` | nadia | NFL | SPREAD | 37 | +5.54% | 7 | 25.89 | +36.99% | 71.43% | 48 |
| `nadia_NFL_SPREAD_g3_0306` | nadia | NFL | SPREAD | 148 | -2.24% | 40 | -17.41 | -4.35% | 50.00% | 48 |
| `nadia_NFL_TOTAL_g3_0250` | nadia | NFL | TOTAL | 72 | -4.33% | 9 | 62.52 | +69.47% | 88.89% | 48 |
| `nadia_NFL_TOTAL_g4_0149` | nadia | NFL | TOTAL | 155 | -3.87% | 37 | 10.63 | +2.87% | 54.05% | 48 |
| `theo_NBA_SPREAD_g3_0175` | theo | NBA | SPREAD | 55 | -9.76% | 16 | 50.08 | +31.30% | 68.75% | 117 |
| `theo_NBA_SPREAD_g1_0498` | theo | NBA | SPREAD | 99 | +4.24% | 20 | -28.06 | -14.03% | 45.00% | 117 |
| `theo_NBA_TOTAL_g4_0325` | theo | NBA | TOTAL | 146 | -11.11% | 39 | 10.71 | +2.74% | 53.85% | 117 |
| `theo_NBA_TOTAL_g0_0976` | theo | NBA | TOTAL | 55 | -13.20% | 28 | -69.88 | -24.96% | 39.29% | 117 |
| `theo_NCAAB_SPREAD_g0_0889` | theo | NCAAB | SPREAD | 46 | -20.62% | 34 | -110.09 | -32.38% | 35.29% | 25 |
| `theo_NCAAB_SPREAD_g2_0126` | theo | NCAAB | SPREAD | 53 | -23.74% | 32 | -107.42 | -33.57% | 34.38% | 25 |
| `theo_NCAAB_TOTAL_g2_0395` | theo | NCAAB | TOTAL | 20 | +5.52% | 1 | 9.26 | +92.59% | 100.00% | 25 |
| `theo_NCAAB_TOTAL_g4_0292` | theo | NCAAB | TOTAL | 61 | -3.08% | 41 | -66.13 | -16.13% | 43.90% | 25 |
| `theo_NFL_SPREAD_g1_0247` | theo | NFL | SPREAD | 79 | -17.02% | 28 | -50.68 | -18.10% | 42.86% | 48 |
| `theo_NFL_SPREAD_g4_0053` | theo | NFL | SPREAD | 39 | +2.71% | 5 | -12.19 | -24.39% | 40.00% | 48 |
| `theo_NFL_TOTAL_g4_0080` | theo | NFL | TOTAL | 99 | +10.18% | 22 | 86.29 | +39.22% | 72.73% | 48 |
| `theo_NFL_TOTAL_g1_0035` | theo | NFL | TOTAL | 116 | -4.62% | 30 | 22.96 | +7.65% | 56.67% | 48 |
| `victor_NBA_SPREAD_g4_0417` | victor | NBA | SPREAD | 154 | +5.47% | 31 | 14.61 | +4.71% | 54.84% | 117 |
| `victor_NBA_SPREAD_g3_0342` | victor | NBA | SPREAD | 62 | +1.57% | 11 | -14.59 | -13.26% | 45.45% | 117 |
| `victor_NBA_TOTAL_g2_0430` | victor | NBA | TOTAL | 14 | +22.73% | 4 | 17.27 | +43.18% | 75.00% | 117 |
| `victor_NBA_TOTAL_g4_0255` | victor | NBA | TOTAL | 25 | +6.91% | 11 | 4.55 | +4.13% | 54.55% | 117 |
| `victor_NCAAB_SPREAD_g3_0312` | victor | NCAAB | SPREAD | 139 | -16.40% | 38 | -68.23 | -17.96% | 42.11% | 25 |
| `victor_NCAAB_SPREAD_g2_0303` | victor | NCAAB | SPREAD | 142 | -19.00% | 18 | -62.80 | -34.89% | 33.33% | 25 |
| `victor_NCAAB_TOTAL_g4_0357` | victor | NCAAB | TOTAL | 150 | -11.65% | 44 | -17.55 | -3.99% | 50.00% | 25 |
| `victor_NCAAB_TOTAL_g4_0243` | victor | NCAAB | TOTAL | 90 | -6.20% | 19 | -16.68 | -8.78% | 47.37% | 25 |
| `victor_NFL_SPREAD_g4_0157` | victor | NFL | SPREAD | 23 | +28.38% | 5 | 7.05 | +14.09% | 60.00% | 48 |
| `victor_NFL_SPREAD_g4_0129` | victor | NFL | SPREAD | 21 | -16.97% | 6 | -22.21 | -37.02% | 33.33% | 48 |
| `victor_NFL_TOTAL_g4_0284` | victor | NFL | TOTAL | 137 | -16.39% | 26 | -11.71 | -4.51% | 50.00% | 48 |
| `victor_NFL_TOTAL_g1_0088` | victor | NFL | TOTAL | 16 | -4.03% | 4 | -1.86 | -4.64% | 50.00% | 48 |

## Blind replay reading
- Total hard-slate paper bets across finalists: **1488**; aggregate hard-slate paper P&L: **$-1,094.88** (flat $10 stakes).
- Hard-slate performance is shown as-is; most finalists do not beat their own all-test ROI on chaotic slates. Negative results are reported, not filtered.
- No early cash-out edge is claimed; no in-game quote data exists in this export.

