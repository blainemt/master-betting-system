# AFL-18 — Unseen-season confirmation of sharp-versus-soft line lag

Research and paper trading only. No live models or trading scripts were changed, no protected databases were opened, and no real bets were placed.

- Main batch: 792301825dd44daa9a4e69599abd5838; successful shards: 36/36.
- Agent37 estimated cost: 0.009160 USD; remaining balance: 55.392364 USD.
- Odds API credits used: 66,000; remaining: 3,842,818.
- Cleanup errors: []; AFL-18 sandboxes remaining: [].
- Maximum game date: 2026-12-26; unseen maximum: 2024-04-27; rows on or after 2026-12-27: 0.
- Tests: 316 (6 primary). Promoted: 0.

## Data

Previous Odds API game snapshots covered NBA from 2024-10-22 and NHL from 2024-10-04; there was no MLB historical game-snapshot archive. AFL-18 tested NBA and NHL 2021-22 through 2023-24 and MLB 2022–2026. The 2024-25 NBA and NHL seasons were already seen and remain only in the pooled comparison.

Sampled 1,100 unseen sport-slate days containing 10,899 games with verified final scores, at three snapshots per day. Requests used ten bookmakers, equivalent to one billing region (20 credits per snapshot).

Local score files covered part of the period. Free public ESPN and MLB StatsAPI data supplied complete final scores and start times, including NBA/NHL 2022 and MLB 2022/2026. Local MLB files previously contained some soft-book totals for 2023–2025; those games had not been tested with this sharp-versus-soft rule.

Staging audit: {"snapshots": 3300, "unmatched_or_other_date_events": 7149, "not_pregame_events": 37, "duplicate_event_mapping": 13, "time_mismatch_events": 3760, "quotes": 555694, "matched_games": 10885, "unseen_contemporaneous_by_sport_market": {"('MLB', 'Total')": 2, "('NBA', 'Spread')": 78, "('NBA', 'Total')": 13}, "new_rows": 879, "previous_rows": 8799, "combined_rows": 9678, "overlap_rows": 0, "max_game_date": "2026-12-26", "rows_ge_2026_12_27": 0, "unseen_max_game_date": "2024-04-27"}

## Batch telemetry

| Run | Batch ID | Succeeded | Deleted | Cost | Cleanup errors |
|---|---|---:|---:|---:|---|
| afl18_staging | 8f9f5936cc9f423e8396add6b9e39aac | 0/1 | 1/1 | 0.000323 USD | [] |
| afl18_staging_retry1 | 2f0c0b9bd2fd441f99d6570829252481 | 0/1 | 1/1 | 0.000323 USD | [] |
| afl18_staging_retry2 | a51914ffb2ec46b4ba6ded563593afb6 | 1/1 | 1/1 | 0.000323 USD | [] |
| batch_main | 792301825dd44daa9a4e69599abd5838 | 36/36 | 36/36 | 0.007975 USD | [] |
| supplement_parlays | 7a0720afab1e458491c669e9774a406c | 1/1 | 1/1 | 0.000216 USD | [] |

## Track 1 — Primary preregistered hypotheses

| ID | Test | N | Games | Dates | Hit | Net ROI | Net $ | t game / date | LODO min / max | Excl. top | CLV pp | EV at close |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| P01 | unseen / Total+Spread / overall / contemporaneous | 93 | 89 | 74 | +55.9% | +5.7% | $5.30 | +0.61 / +0.65 | +3.9% / +8.0% | +4.7% | +3.78 | +2.6% |
| P02 | unseen / Total+Spread / overall / next | 51 | 49 | 45 | +49.0% | -6.9% | -$3.50 | -0.53 / -0.54 | -9.0% / -3.1% | -8.9% | +3.05 | +1.2% |
| P03 | unseen / Total+Spread / non_draftkings / next | 45 | 43 | 39 | +51.1% | -2.8% | -$1.28 | -0.21 / -0.21 | -5.1% / +1.7% | -5.1% | +3.08 | +1.2% |
| P04 | unseen / Total / overall / next | 10 | 10 | 10 | +60.0% | +13.8% | $1.38 | +0.45 / +0.45 | +5.2% / +26.4% | +5.2% | +0.17 | -4.3% |
| P05 | pooled / Total+Spread / overall / next | 552 | 516 | 331 | +56.9% | +9.0% | $49.70 | +2.27 / +2.19 | +8.4% / +9.8% | +8.8% | +2.44 | +0.0% |
| P06 | pooled / Total+Spread / non_draftkings / next | 469 | 443 | 301 | +56.7% | +8.8% | $41.50 | +2.04 / +1.99 | +8.2% / +9.8% | +8.7% | +2.37 | -0.1% |

| ID | Primary BH q | Primary Bonferroni | Full BH q | Full Bonferroni | Cumulative Bonferroni | Promoted |
|---|---:|---:|---:|---:|---:|---|
| P01 | 0.7998 | 1 | 1 | 1 | 1 | no |
| P02 | 0.7998 | 1 | 1 | 1 | 1 | no |
| P03 | 0.8363 | 1 | 1 | 1 | 1 | no |
| P04 | 0.7998 | 1 | 1 | 1 | 1 | no |
| P05 | 0.1428 | 0.1764 | 0.2337 | 1 | 1 | no |
| P06 | 0.1428 | 0.2856 | 0.2658 | 1 | 1 | no |

Primary-family passes: 0. Full-ledger passes: 0. Promotion requires both.

CLV is the change from the entry bookmaker’s de-vigged probability to the closing de-vigged probability, as in AFL-17. Hit rate counts wins divided by all bets, including pushes.

Cumulative Bonferroni additionally counts 36,782 tests in earlier saved AFL ledgers; it is an extra diagnostic.

### Track 1 diagnostics

| ID | Test | N | Games | Dates | Hit | Net ROI | Net $ | t game / date | LODO min / max | Excl. top | CLV pp | EV at close |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
|  | unseen / Total / overall / contemporaneous | 15 | 15 | 13 | +60.0% | +13.7% | $2.05 | +0.55 / +0.48 | +1.8% / +31.2% | +8.1% | +2.54 | +0.1% |
|  | unseen / Total / overall / delay30 | 10 | 10 | 10 | +60.0% | +13.8% | $1.38 | +0.45 / +0.45 | +5.2% / +26.4% | +5.2% | +0.17 | -4.3% |
|  | unseen / Total / non_draftkings / contemporaneous | 10 | 10 | 10 | +60.0% | +13.6% | $1.36 | +0.44 / +0.44 | +5.0% / +26.2% | +5.0% | +1.38 | -2.1% |
|  | unseen / Total / non_draftkings / next | 8 | 8 | 8 | +75.0% | +42.2% | $3.38 | +1.36 / +1.36 | +35.3% / +62.6% | +35.3% | -0.33 | -5.3% |
|  | unseen / Total / non_draftkings / delay30 | 8 | 8 | 8 | +75.0% | +42.2% | $3.38 | +1.36 / +1.36 | +35.3% / +62.6% | +35.3% | -0.33 | -5.3% |
|  | unseen / Spread / overall / contemporaneous | 78 | 78 | 68 | +55.1% | +4.2% | $3.25 | +0.39 / +0.41 | +1.9% / +5.5% | +3.0% | +4.09 | +3.2% |
|  | unseen / Spread / overall / next | 41 | 41 | 38 | +46.3% | -11.9% | -$4.88 | -0.79 / -0.83 | -15.1% / -9.7% | -14.6% | +3.43 | +1.9% |
|  | unseen / Spread / overall / delay30 | 41 | 41 | 38 | +46.3% | -11.9% | -$4.88 | -0.79 / -0.83 | -15.1% / -9.7% | -14.6% | +3.43 | +1.9% |
|  | unseen / Spread / non_draftkings / contemporaneous | 74 | 74 | 64 | +54.1% | +2.0% | $1.48 | +0.18 / +0.19 | -0.4% / +3.4% | +0.7% | +4.00 | +3.0% |
|  | unseen / Spread / non_draftkings / next | 37 | 37 | 34 | +45.9% | -12.6% | -$4.66 | -0.80 / -0.84 | -16.2% / -10.2% | -15.6% | +3.42 | +1.9% |
|  | unseen / Spread / non_draftkings / delay30 | 37 | 37 | 34 | +45.9% | -12.6% | -$4.66 | -0.80 / -0.84 | -16.2% / -10.2% | -15.6% | +3.42 | +1.9% |
|  | pooled / Total / overall / contemporaneous | 255 | 255 | 185 | +60.8% | +16.4% | $41.82 | +2.80 / +2.75 | +15.2% / +18.3% | +16.1% | +4.24 | +3.5% |
|  | pooled / Total / overall / next | 236 | 236 | 174 | +59.3% | +14.7% | $34.69 | +2.42 / +2.44 | +13.7% / +16.7% | +14.3% | +2.74 | +0.7% |
|  | pooled / Total / overall / delay30 | 232 | 232 | 172 | +58.6% | +13.3% | $30.82 | +2.17 / +2.23 | +12.6% / +15.3% | +12.9% | +2.33 | -0.1% |
|  | pooled / Total / non_draftkings / contemporaneous | 209 | 209 | 160 | +59.8% | +14.6% | $30.46 | +2.24 / +2.22 | +13.4% / +16.8% | +14.1% | +4.15 | +3.3% |
|  | pooled / Total / non_draftkings / next | 194 | 194 | 151 | +58.8% | +13.8% | $26.84 | +2.07 / +2.03 | +13.0% / +16.2% | +13.4% | +2.66 | +0.5% |
|  | pooled / Total / non_draftkings / delay30 | 192 | 192 | 149 | +57.8% | +11.9% | $22.93 | +1.77 / +1.74 | +11.1% / +14.3% | +11.5% | +2.17 | -0.4% |
|  | pooled / Spread / overall / contemporaneous | 386 | 386 | 291 | +54.9% | +4.8% | $18.59 | +1.01 / +1.03 | +4.1% / +5.6% | +4.6% | +3.98 | +2.9% |
|  | pooled / Spread / overall / next | 316 | 316 | 245 | +55.1% | +4.8% | $15.02 | +0.90 / +0.91 | +3.9% / +5.8% | +4.5% | +2.21 | -0.5% |
|  | pooled / Spread / overall / delay30 | 310 | 310 | 243 | +55.2% | +4.6% | $14.29 | +0.86 / +0.87 | +3.8% / +5.6% | +4.3% | +1.89 | -1.1% |
|  | pooled / Spread / non_draftkings / contemporaneous | 342 | 342 | 263 | +54.4% | +3.7% | $12.56 | +0.72 / +0.73 | +2.9% / +4.6% | +3.4% | +4.05 | +3.0% |
|  | pooled / Spread / non_draftkings / next | 275 | 275 | 219 | +55.3% | +5.3% | $14.66 | +0.94 / +0.94 | +4.4% / +6.5% | +5.0% | +2.16 | -0.6% |
|  | pooled / Spread / non_draftkings / delay30 | 270 | 270 | 218 | +55.2% | +4.8% | $12.97 | +0.83 / +0.83 | +3.8% / +6.0% | +4.4% | +1.86 | -1.2% |
|  | unseen / Total+Spread / overall / delay30 | 51 | 49 | 45 | +49.0% | -6.9% | -$3.50 | -0.53 / -0.54 | -9.0% / -3.1% | -8.9% | +3.05 | +1.2% |
|  | unseen / Total+Spread / non_draftkings / contemporaneous | 84 | 81 | 68 | +54.8% | +3.4% | $2.84 | +0.34 / +0.37 | +1.3% / +5.9% | +2.3% | +3.54 | +2.1% |
|  | unseen / Total+Spread / non_draftkings / delay30 | 45 | 43 | 39 | +51.1% | -2.8% | -$1.28 | -0.21 / -0.21 | -5.1% / +1.7% | -5.1% | +3.08 | +1.2% |
|  | pooled / Total+Spread / overall / contemporaneous | 641 | 601 | 377 | +57.3% | +9.4% | $60.41 | +2.59 / +2.50 | +8.8% / +10.1% | +9.3% | +4.09 | +3.2% |
|  | pooled / Total+Spread / overall / delay30 | 542 | 506 | 329 | +56.6% | +8.3% | $45.11 | +2.07 / +2.00 | +7.7% / +9.1% | +8.2% | +2.09 | -0.6% |
|  | pooled / Total+Spread / non_draftkings / contemporaneous | 551 | 523 | 345 | +56.4% | +7.8% | $43.02 | +1.96 / +1.93 | +7.2% / +8.6% | +7.6% | +4.09 | +3.2% |
|  | pooled / Total+Spread / non_draftkings / delay30 | 462 | 436 | 299 | +56.3% | +7.8% | $35.89 | +1.78 / +1.72 | +7.1% / +8.7% | +7.6% | +1.99 | -0.8% |
|  | unseen / Total+Spread / overall / next_conditional | 8 | 8 | 8 | +62.5% | +17.8% | $1.42 | +0.51 / +0.51 | +6.9% / +34.6% | +6.9% | +6.63 | +8.0% |
|  | unseen / Total+Spread / overall / next_exclude_close | 51 | 49 | 45 | +49.0% | -6.9% | -$3.50 | -0.53 / -0.54 | -9.0% / -3.1% | -8.9% | +3.05 | +1.2% |
|  | unseen / Total+Spread / non_draftkings / next_conditional | 7 | 7 | 7 | +57.1% | +7.3% | $0.51 | +0.19 / +0.19 | -7.2% / +25.2% | -7.2% | +6.63 | +8.0% |
|  | unseen / Total+Spread / non_draftkings / next_exclude_close | 45 | 43 | 39 | +51.1% | -2.8% | -$1.28 | -0.21 / -0.21 | -5.1% / +1.7% | -5.1% | +3.08 | +1.2% |
|  | unseen / Total+Spread / overall / contemporaneous / anchor=pinnacle | 86 | 83 | 71 | +55.8% | +5.6% | $4.84 | +0.57 / +0.62 | +3.6% / +7.1% | +4.6% | +3.43 | +2.0% |
|  | unseen / Total+Spread / overall / contemporaneous / anchor=sharp_fallback | 7 | 6 | 6 | +57.1% | +6.6% | $0.46 | +0.21 / +0.21 | -7.2% / +24.3% | -7.5% | +6.42 | +7.4% |
|  | unseen / Total+Spread / overall / next / anchor=pinnacle | 45 | 44 | 41 | +48.9% | -7.2% | -$3.22 | -0.51 / -0.53 | -9.7% / -5.0% | -9.5% | +3.13 | +1.3% |
|  | unseen / Total+Spread / overall / next / anchor=sharp_fallback | 6 | 5 | 5 | +50.0% | -4.7% | -$0.28 | -0.13 / -0.13 | -24.0% / +14.4% | -24.0% | +2.49 | +0.1% |
|  | pooled / Total+Spread / overall / next_conditional | 180 | 170 | 139 | +61.7% | +17.1% | $30.70 | +2.47 / +2.36 | +15.8% / +18.6% | +16.6% | +4.88 | +4.7% |
|  | pooled / Total+Spread / overall / next_exclude_close | 552 | 516 | 331 | +56.9% | +9.0% | $49.70 | +2.27 / +2.19 | +8.4% / +9.8% | +8.8% | +2.44 | +0.0% |
|  | pooled / Total+Spread / non_draftkings / next_conditional | 143 | 135 | 112 | +57.3% | +8.9% | $12.74 | +1.13 / +1.09 | +7.2% / +10.5% | +8.3% | +4.46 | +3.8% |
|  | pooled / Total+Spread / non_draftkings / next_exclude_close | 469 | 443 | 301 | +56.7% | +8.8% | $41.50 | +2.04 / +1.99 | +8.2% / +9.8% | +8.7% | +2.37 | -0.1% |
|  | pooled / Total+Spread / overall / contemporaneous / anchor=pinnacle | 261 | 254 | 202 | +56.3% | +8.3% | $21.54 | +1.45 / +1.55 | +6.9% / +9.1% | +7.9% | +3.45 | +1.9% |
|  | pooled / Total+Spread / overall / contemporaneous / anchor=sharp_fallback | 380 | 354 | 238 | +57.9% | +10.2% | $38.87 | +2.15 / +2.04 | +9.6% / +11.4% | +10.0% | +4.41 | +3.8% |
|  | pooled / Total+Spread / overall / next / anchor=pinnacle | 180 | 176 | 153 | +57.8% | +10.2% | $18.43 | +1.49 / +1.61 | +9.3% / +11.5% | +9.7% | +2.06 | -0.8% |
|  | pooled / Total+Spread / overall / next / anchor=sharp_fallback | 372 | 346 | 233 | +56.5% | +8.4% | $31.27 | +1.73 / +1.67 | +7.7% / +9.6% | +8.2% | +2.57 | +0.3% |
|  | previous / Total+Spread / overall / contemporaneous | 548 | 512 | 306 | +57.5% | +10.1% | $55.11 | +2.55 / +2.43 | +9.3% / +10.9% | +9.9% | +4.12 | +3.2% |
|  | previous / Total+Spread / overall / next | 501 | 467 | 287 | +57.7% | +10.6% | $53.20 | +2.55 / +2.45 | +10.0% / +11.5% | +10.4% | +2.40 | -0.0% |
|  | previous / Total+Spread / non_draftkings / contemporaneous | 467 | 442 | 280 | +56.7% | +8.6% | $40.18 | +1.98 / +1.92 | +7.9% / +9.5% | +8.4% | +4.14 | +3.3% |
|  | previous / Total+Spread / non_draftkings / next | 424 | 400 | 263 | +57.3% | +10.1% | $42.78 | +2.21 / +2.15 | +9.3% / +11.1% | +9.9% | +2.33 | -0.2% |
|  | previous / Total / overall / contemporaneous | 240 | 240 | 174 | +60.8% | +16.6% | $39.77 | +2.74 / +2.70 | +15.2% / +18.5% | +16.2% | +4.32 | +3.7% |
|  | previous / Total / overall / next | 226 | 226 | 165 | +59.3% | +14.7% | $33.31 | +2.38 / +2.40 | +13.7% / +16.8% | +14.4% | +2.77 | +0.7% |
|  | previous / Total / non_draftkings / contemporaneous | 199 | 199 | 152 | +59.8% | +14.6% | $29.10 | +2.19 / +2.17 | +13.4% / +17.0% | +14.2% | +4.26 | +3.6% |
|  | previous / Total / non_draftkings / next | 186 | 186 | 144 | +58.1% | +12.6% | $23.46 | +1.84 / +1.81 | +11.7% / +15.1% | +12.1% | +2.69 | +0.6% |
|  | previous / Spread / overall / contemporaneous | 308 | 308 | 225 | +54.9% | +5.0% | $15.34 | +0.93 / +0.93 | +4.1% / +6.0% | +4.7% | +3.96 | +2.9% |
|  | previous / Spread / overall / next | 275 | 275 | 207 | +56.4% | +7.2% | $19.90 | +1.28 / +1.29 | +6.3% / +8.4% | +6.9% | +2.10 | -0.7% |
|  | previous / Spread / non_draftkings / contemporaneous | 268 | 268 | 201 | +54.5% | +4.1% | $11.08 | +0.72 / +0.71 | +3.1% / +5.3% | +3.8% | +4.05 | +3.0% |
|  | previous / Spread / non_draftkings / next | 238 | 238 | 185 | +56.7% | +8.1% | $19.32 | +1.33 / +1.33 | +7.1% / +9.5% | +7.7% | +2.04 | -0.8% |
|  | unseen / Total+Spread / draftkings / contemporaneous | 33 | 32 | 31 | +63.6% | +21.1% | $6.95 | +1.34 / +1.39 | +18.8% / +24.8% | +18.8% | +3.73 | +2.6% |
|  | unseen / Total+Spread / draftkings / next | 16 | 15 | 15 | +43.8% | -16.8% | -$2.69 | -0.74 / -0.74 | -24.0% / -11.3% | -24.0% | +2.03 | -0.7% |
|  | pooled / Total+Spread / draftkings / contemporaneous | 279 | 270 | 212 | +59.5% | +13.2% | $36.95 | +2.42 / +2.28 | +12.4% / +14.5% | +12.9% | +3.42 | +2.0% |
|  | pooled / Total+Spread / draftkings / next | 249 | 241 | 188 | +58.6% | +12.0% | $29.83 | +2.05 / +1.93 | +11.0% / +13.3% | +11.6% | +2.34 | -0.1% |
|  | pooled / Total+Spread / overall / contemporaneous / sport=NCAAB | 841 | 771 | 133 | +52.4% | +0.1% | $0.45 | +0.02 / +0.02 | -1.4% / +1.0% | -0.1% | +4.24 | +3.4% |
|  | pooled / Total+Spread / overall / next / sport=NCAAB | 776 | 715 | 127 | +51.8% | -1.0% | -$8.11 | -0.31 / -0.29 | -2.8% / -0.3% | -1.2% | +2.90 | +0.9% |

## Track 2 — Decay and market structure

### Seasons

| ID | Test | N | Games | Dates | Hit | Net ROI | Net $ | t game / date | LODO min / max | Excl. top | CLV pp | EV at close |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
|  | pooled / Total+Spread / overall / contemporaneous / season=2021 | 40 | 37 | 29 | +60.0% | +13.3% | $5.31 | +0.97 / +1.11 | +9.6% / +16.2% | +11.2% | +4.58 | +4.1% |
|  | pooled / Total+Spread / overall / next / season=2021 | 33 | 30 | 23 | +60.6% | +15.5% | $5.10 | +0.91 / +0.98 | +7.9% / +22.9% | +13.0% | +0.55 | -3.6% |
|  | pooled / Total+Spread / overall / contemporaneous / season=2022 | 50 | 50 | 41 | +50.0% | -4.8% | -$2.40 | -0.35 / -0.37 | -8.7% / -0.8% | -6.8% | +2.33 | -0.1% |
|  | pooled / Total+Spread / overall / next / season=2022 | 33 | 33 | 28 | +45.5% | -13.6% | -$4.48 | -0.81 / -0.81 | -17.7% / -8.0% | -17.0% | -0.61 | -5.8% |
|  | pooled / Total+Spread / overall / contemporaneous / season=2023 | 66 | 59 | 43 | +45.5% | -12.5% | -$8.22 | -1.16 / -1.08 | -19.6% / -8.3% | -14.1% | +3.18 | +1.4% |
|  | pooled / Total+Spread / overall / next / season=2023 | 45 | 40 | 32 | +35.6% | -32.3% | -$14.54 | -2.47 / -2.13 | -44.1% / -27.5% | -35.2% | +0.83 | -3.0% |
|  | pooled / Total+Spread / overall / contemporaneous / season=2024 | 206 | 197 | 106 | +56.8% | +9.4% | $19.42 | +1.41 / +1.41 | +7.3% / +11.6% | +9.0% | +4.07 | +3.2% |
|  | pooled / Total+Spread / overall / next / season=2024 | 185 | 177 | 102 | +58.4% | +11.8% | $21.87 | +1.67 / +1.74 | +10.1% / +14.3% | +11.3% | +2.68 | +0.5% |
|  | pooled / Total+Spread / overall / contemporaneous / season=2025 | 197 | 184 | 111 | +61.4% | +16.7% | $32.88 | +2.59 / +2.29 | +15.5% / +18.5% | +16.2% | +4.13 | +3.2% |
|  | pooled / Total+Spread / overall / next / season=2025 | 182 | 170 | 103 | +62.1% | +18.5% | $33.63 | +2.75 / +2.41 | +17.3% / +20.5% | +18.1% | +2.47 | +0.1% |
|  | pooled / Total+Spread / overall / contemporaneous / season=2026 | 70 | 62 | 37 | +60.0% | +14.4% | $10.11 | +1.36 / +1.35 | +10.9% / +18.5% | +13.2% | +5.87 | +6.6% |
|  | pooled / Total+Spread / overall / next / season=2026 | 65 | 57 | 35 | +58.5% | +13.1% | $8.55 | +1.21 / +1.18 | +9.2% / +17.5% | +11.8% | +5.08 | +5.0% |
|  | unseen / Total+Spread / overall / contemporaneous / season=2021 | 20 | 20 | 18 | +70.0% | +31.3% | $6.26 | +1.59 / +1.64 | +25.6% / +38.2% | +28.0% | +5.25 | +5.4% |
|  | unseen / Total+Spread / overall / next / season=2021 | 13 | 13 | 12 | +69.2% | +31.5% | $4.10 | +1.24 / +1.33 | +26.2% / +42.5% | +26.2% | +5.76 | +6.3% |
|  | unseen / Total+Spread / overall / contemporaneous / season=2022 | 37 | 37 | 30 | +56.8% | +8.0% | $2.95 | +0.51 / +0.54 | +3.3% / +14.1% | +5.6% | +3.63 | +2.4% |
|  | unseen / Total+Spread / overall / next / season=2022 | 21 | 21 | 18 | +57.1% | +8.7% | $1.82 | +0.41 / +0.41 | +4.5% / +20.1% | +4.3% | +2.30 | -0.3% |
|  | unseen / Total+Spread / overall / contemporaneous / season=2023 | 35 | 31 | 25 | +45.7% | -13.7% | -$4.78 | -0.96 / -1.08 | -17.5% / -11.1% | -16.9% | +2.55 | +0.2% |
|  | unseen / Total+Spread / overall / next / season=2023 | 16 | 14 | 14 | +25.0% | -52.6% | -$8.42 | -2.86 / -2.86 | -62.2% / -49.5% | -62.2% | +1.64 | -1.4% |
|  | unseen / Total+Spread / overall / contemporaneous / season=2024 | 1 | 1 | 1 | +100.0% | +87.0% | $0.87 | — / — | — / — | — | +7.75 | +9.9% |
|  | unseen / Total+Spread / overall / next / season=2024 | 1 | 1 | 1 | +0.0% | -100.0% | -$1.00 | — / — | — / — | — | — | — |
|  | unseen / Total+Spread / overall / contemporaneous / season=2025 | 0 | 0 | 0 | — | — | — | — / — | — / — | — | — | — |
|  | unseen / Total+Spread / overall / next / season=2025 | 0 | 0 | 0 | — | — | — | — / — | — / — | — | — | — |
|  | unseen / Total+Spread / overall / contemporaneous / season=2026 | 0 | 0 | 0 | — | — | — | — / — | — / — | — | — | — |
|  | unseen / Total+Spread / overall / next / season=2026 | 0 | 0 | 0 | — | — | — | — / — | — / — | — | — | — |

### Sports

| ID | Test | N | Games | Dates | Hit | Net ROI | Net $ | t game / date | LODO min / max | Excl. top | CLV pp | EV at close |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
|  | unseen / Total+Spread / overall / contemporaneous / sport=NBA | 91 | 87 | 72 | +54.9% | +4.0% | $3.60 | +0.42 / +0.45 | +2.0% / +6.3% | +2.9% | +3.53 | +2.2% |
|  | unseen / Total+Spread / overall / next / sport=NBA | 49 | 47 | 43 | +49.0% | -7.0% | -$3.41 | -0.53 / -0.54 | -9.2% / -3.0% | -9.1% | +3.05 | +1.2% |
|  | pooled / Total+Spread / overall / contemporaneous / sport=NBA | 477 | 445 | 291 | +57.9% | +10.6% | $50.33 | +2.50 / +2.54 | +9.7% / +11.3% | +10.4% | +4.07 | +3.1% |
|  | pooled / Total+Spread / overall / next / sport=NBA | 395 | 367 | 244 | +58.7% | +12.4% | $48.81 | +2.65 / +2.70 | +11.8% / +13.2% | +12.1% | +2.65 | +0.4% |
|  | pooled / Total+Spread / overall / contemporaneous / sport=NFL | 161 | 153 | 107 | +54.7% | +4.7% | $7.50 | +0.64 / +0.59 | +2.5% / +6.6% | +4.0% | +4.03 | +3.1% |
|  | pooled / Total+Spread / overall / next / sport=NFL | 154 | 146 | 102 | +51.9% | +0.1% | $0.09 | +0.01 / +0.01 | -2.3% / +2.0% | -0.6% | +1.94 | -0.9% |
|  | unseen / Total+Spread / overall / contemporaneous / sport=NHL | 0 | 0 | 0 | — | — | — | — / — | — / — | — | — | — |
|  | unseen / Total+Spread / overall / next / sport=NHL | 0 | 0 | 0 | — | — | — | — / — | — / — | — | — | — |
|  | pooled / Total+Spread / overall / contemporaneous / sport=NHL | 0 | 0 | 0 | — | — | — | — / — | — / — | — | — | — |
|  | pooled / Total+Spread / overall / next / sport=NHL | 0 | 0 | 0 | — | — | — | — / — | — / — | — | — | — |
|  | pooled / Total+Spread / overall / contemporaneous / sport=NCAAB | 841 | 771 | 133 | +52.4% | +0.1% | $0.45 | +0.02 / +0.02 | -1.4% / +1.0% | -0.1% | +4.24 | +3.4% |
|  | pooled / Total+Spread / overall / next / sport=NCAAB | 776 | 715 | 127 | +51.8% | -1.0% | -$8.11 | -0.31 / -0.29 | -2.8% / -0.3% | -1.2% | +2.90 | +0.9% |
|  | pooled / Total+Spread / overall / contemporaneous / sport=NCAAF | 1 | 1 | 1 | +100.0% | +87.7% | $0.88 | — / — | — / — | — | +9.76 | +13.2% |
|  | pooled / Total+Spread / overall / next / sport=NCAAF | 1 | 1 | 1 | +100.0% | +89.3% | $0.89 | — / — | — / — | — | +5.40 | +4.9% |
|  | unseen / Total+Spread / overall / contemporaneous / sport=MLB | 2 | 2 | 2 | +100.0% | +85.0% | $1.70 | — / — | +83.0% / +87.0% | +83.0% | +9.91 | +13.6% |
|  | unseen / Total+Spread / overall / next / sport=MLB | 2 | 2 | 2 | +50.0% | -4.5% | -$0.09 | — / — | -100.0% / +91.0% | -100.0% | — | — |
|  | pooled / Total+Spread / overall / contemporaneous / sport=MLB | 2 | 2 | 2 | +100.0% | +85.0% | $1.70 | — / — | +83.0% / +87.0% | +83.0% | +9.91 | +13.6% |
|  | pooled / Total+Spread / overall / next / sport=MLB | 2 | 2 | 2 | +50.0% | -4.5% | -$0.09 | — / — | -100.0% / +91.0% | -100.0% | — | — |
|  | unseen / Total / overall / contemporaneous / sport=NBA | 13 | 13 | 11 | +53.8% | +2.7% | $0.35 | +0.10 / +0.08 | -13.4% / +21.4% | -4.7% | +0.70 | -3.2% |
|  | unseen / Total / overall / next / sport=NBA | 8 | 8 | 8 | +62.5% | +18.4% | $1.47 | +0.53 / +0.53 | +8.0% / +35.3% | +8.0% | +0.17 | -4.3% |
|  | unseen / Spread / overall / contemporaneous / sport=NBA | 78 | 78 | 68 | +55.1% | +4.2% | $3.25 | +0.39 / +0.41 | +1.9% / +5.5% | +3.0% | +4.09 | +3.2% |
|  | unseen / Spread / overall / next / sport=NBA | 41 | 41 | 38 | +46.3% | -11.9% | -$4.88 | -0.79 / -0.83 | -15.1% / -9.7% | -14.6% | +3.43 | +1.9% |
|  | unseen / Total / overall / contemporaneous / sport=NHL | 0 | 0 | 0 | — | — | — | — / — | — / — | — | — | — |
|  | unseen / Total / overall / next / sport=NHL | 0 | 0 | 0 | — | — | — | — / — | — / — | — | — | — |
|  | unseen / Spread / overall / contemporaneous / sport=NHL | 0 | 0 | 0 | — | — | — | — / — | — / — | — | — | — |
|  | unseen / Spread / overall / next / sport=NHL | 0 | 0 | 0 | — | — | — | — / — | — / — | — | — | — |
|  | unseen / Total / overall / contemporaneous / sport=MLB | 2 | 2 | 2 | +100.0% | +85.0% | $1.70 | — / — | +83.0% / +87.0% | +83.0% | +9.91 | +13.6% |
|  | unseen / Total / overall / next / sport=MLB | 2 | 2 | 2 | +50.0% | -4.5% | -$0.09 | — / — | -100.0% / +91.0% | -100.0% | — | — |
|  | unseen / Spread / overall / contemporaneous / sport=MLB | 0 | 0 | 0 | — | — | — | — / — | — / — | — | — | — |
|  | unseen / Spread / overall / next / sport=MLB | 0 | 0 | 0 | — | — | — | — / — | — / — | — | — | — |

### Sport by season

| ID | Test | N | Games | Dates | Hit | Net ROI | Net $ | t game / date | LODO min / max | Excl. top | CLV pp | EV at close |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
|  | pooled / Total+Spread / overall / next / sport=NBA / season=2021 | 13 | 13 | 12 | +69.2% | +31.5% | $4.10 | +1.24 / +1.33 | +26.2% / +42.5% | +26.2% | +5.76 | +6.3% |
|  | pooled / Total+Spread / overall / next / sport=NBA / season=2022 | 21 | 21 | 18 | +57.1% | +8.7% | $1.82 | +0.41 / +0.41 | +4.5% / +20.1% | +4.3% | +2.30 | -0.3% |
|  | pooled / Total+Spread / overall / next / sport=NBA / season=2023 | 15 | 13 | 13 | +20.0% | -62.2% | -$9.33 | -3.58 / -3.58 | -72.9% / -59.5% | -73.1% | +1.64 | -1.4% |
|  | pooled / Total+Spread / overall / next / sport=NBA / season=2024 | 156 | 148 | 88 | +60.9% | +16.8% | $26.24 | +2.20 / +2.48 | +15.4% / +19.1% | +16.3% | +2.31 | -0.2% |
|  | pooled / Total+Spread / overall / next / sport=NBA / season=2025 | 151 | 141 | 91 | +60.9% | +16.5% | $24.90 | +2.22 / +2.03 | +15.0% / +18.8% | +16.0% | +2.16 | -0.5% |
|  | pooled / Total+Spread / overall / next / sport=NBA / season=2026 | 39 | 31 | 22 | +53.8% | +2.8% | $1.08 | +0.20 / +0.22 | -2.1% / +8.3% | +0.3% | +5.52 | +5.8% |
|  | pooled / Total+Spread / overall / next / sport=MLB / season=2023 | 1 | 1 | 1 | +100.0% | +91.0% | $0.91 | — / — | — / — | — | — | — |
|  | pooled / Total+Spread / overall / next / sport=MLB / season=2024 | 1 | 1 | 1 | +0.0% | -100.0% | -$1.00 | — / — | — / — | — | — | — |
|  | pooled / Total+Spread / overall / next / sport=NFL / season=2021 | 20 | 17 | 11 | +55.0% | +5.0% | $1.00 | +0.22 / +0.23 | -10.2% / +16.7% | +0.5% | -1.37 | -7.2% |
|  | pooled / Total+Spread / overall / next / sport=NFL / season=2022 | 12 | 12 | 10 | +25.0% | -52.5% | -$6.30 | -2.12 / -2.23 | -65.6% / -43.0% | -65.6% | -3.53 | -11.3% |
|  | pooled / Total+Spread / overall / next / sport=NFL / season=2023 | 29 | 26 | 19 | +41.4% | -21.1% | -$6.12 | -1.21 / -1.14 | -33.9% / -12.0% | -25.3% | +0.64 | -3.4% |
|  | pooled / Total+Spread / overall / next / sport=NFL / season=2024 | 28 | 28 | 18 | +46.4% | -12.0% | -$3.37 | -0.66 / -0.53 | -28.9% / -5.3% | -16.0% | +4.55 | +4.1% |
|  | pooled / Total+Spread / overall / next / sport=NFL / season=2025 | 31 | 29 | 19 | +67.7% | +28.2% | $8.73 | +1.76 / +1.54 | +21.4% / +35.2% | +25.9% | +3.90 | +2.7% |
|  | pooled / Total+Spread / overall / next / sport=NFL / season=2026 | 25 | 25 | 17 | +64.0% | +26.3% | $6.57 | +1.46 / +1.58 | +20.5% / +34.9% | +23.4% | +4.40 | +3.8% |
|  | pooled / Total+Spread / overall / next / sport=NCAAF / season=2026 | 1 | 1 | 1 | +100.0% | +89.3% | $0.89 | — / — | — / — | — | +5.40 | +4.9% |

### Sport by market

| ID | Test | N | Games | Dates | Hit | Net ROI | Net $ | t game / date | LODO min / max | Excl. top | CLV pp | EV at close |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|

### Books

| ID | Test | N | Games | Dates | Hit | Net ROI | Net $ | t game / date | LODO min / max | Excl. top | CLV pp | EV at close |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
|  | unseen / Total+Spread / overall / contemporaneous / attributed_book=draftkings | 12 | 12 | 12 | +58.3% | +11.4% | $1.37 | +0.40 / +0.40 | +3.8% / +21.5% | +3.8% | +5.27 | +5.5% |
|  | unseen / Total+Spread / overall / next / attributed_book=draftkings | 7 | 7 | 7 | +28.6% | -46.0% | -$3.22 | -1.32 / -1.32 | -68.8% / -37.0% | -68.8% | +2.92 | +1.0% |
|  | unseen / Total+Spread / overall / contemporaneous / attributed_book=fanduel | 16 | 16 | 16 | +43.8% | -17.1% | -$2.74 | -0.71 / -0.71 | -24.5% / -11.6% | -24.5% | +4.70 | +4.3% |
|  | unseen / Total+Spread / overall / next / attributed_book=fanduel | 8 | 8 | 8 | +37.5% | -28.3% | -$2.26 | -0.81 / -0.81 | -45.7% / -18.0% | -45.7% | +4.24 | +3.7% |
|  | unseen / Total+Spread / overall / contemporaneous / attributed_book=betmgm | 31 | 31 | 29 | +64.5% | +20.6% | $6.40 | +1.26 / +1.22 | +15.9% / +24.7% | +18.3% | +2.19 | -0.5% |
|  | unseen / Total+Spread / overall / next / attributed_book=betmgm | 19 | 19 | 18 | +68.4% | +29.8% | $5.67 | +1.43 / +1.50 | +26.2% / +37.1% | +26.2% | +2.53 | +0.1% |
|  | unseen / Total+Spread / overall / contemporaneous / attributed_book=williamhill_us | 11 | 11 | 11 | +45.5% | -12.8% | -$1.41 | -0.42 / -0.42 | -23.6% / -4.1% | -23.6% | +2.81 | +0.9% |
|  | unseen / Total+Spread / overall / next / attributed_book=williamhill_us | 5 | 5 | 5 | +20.0% | -61.8% | -$3.09 | -1.62 / -1.62 | -100.0% / -52.2% | -100.0% | +3.89 | +2.9% |
|  | unseen / Total+Spread / overall / contemporaneous / attributed_book=betrivers | 23 | 22 | 19 | +56.5% | +7.3% | $1.68 | +0.38 / +0.39 | +3.4% / +17.5% | +3.4% | +5.23 | +5.3% |
|  | unseen / Total+Spread / overall / next / attributed_book=betrivers | 12 | 12 | 11 | +50.0% | -5.0% | -$0.60 | -0.17 / -0.16 | -13.8% / +14.0% | -13.8% | +2.76 | +0.5% |
|  | unseen / Total+Spread / overall / contemporaneous / attributed_book=bovada | 0 | 0 | 0 | — | — | — | — / — | — / — | — | — | — |
|  | unseen / Total+Spread / overall / next / attributed_book=bovada | 0 | 0 | 0 | — | — | — | — / — | — / — | — | — | — |
|  | unseen / Total+Spread / overall / contemporaneous / attributed_book=fanatics | 0 | 0 | 0 | — | — | — | — / — | — / — | — | — | — |
|  | unseen / Total+Spread / overall / next / attributed_book=fanatics | 0 | 0 | 0 | — | — | — | — / — | — / — | — | — | — |
|  | pooled / Total+Spread / overall / contemporaneous / attributed_book=draftkings | 144 | 139 | 122 | +60.4% | +15.2% | $21.91 | +2.02 / +1.92 | +14.1% / +17.7% | +14.7% | +4.13 | +3.3% |
|  | pooled / Total+Spread / overall / next / attributed_book=draftkings | 132 | 128 | 112 | +58.3% | +10.8% | $14.22 | +1.34 / +1.28 | +9.5% / +13.4% | +10.1% | +2.76 | +0.7% |
|  | pooled / Total+Spread / overall / contemporaneous / attributed_book=fanduel | 196 | 190 | 154 | +53.1% | +2.1% | $4.13 | +0.31 / +0.31 | +0.7% / +3.7% | +1.6% | +3.54 | +2.2% |
|  | pooled / Total+Spread / overall / next / attributed_book=fanduel | 180 | 174 | 140 | +54.4% | +4.9% | $8.83 | +0.70 / +0.70 | +3.5% / +6.1% | +4.4% | +2.34 | -0.1% |
|  | pooled / Total+Spread / overall / contemporaneous / attributed_book=betmgm | 102 | 101 | 92 | +59.8% | +13.2% | $13.47 | +1.44 / +1.40 | +11.7% / +15.5% | +12.4% | +3.23 | +1.6% |
|  | pooled / Total+Spread / overall / next / attributed_book=betmgm | 78 | 77 | 70 | +60.3% | +15.8% | $12.31 | +1.49 / +1.48 | +13.8% / +18.8% | +14.7% | +1.03 | -2.6% |
|  | pooled / Total+Spread / overall / contemporaneous / attributed_book=williamhill_us | 58 | 57 | 52 | +58.6% | +13.6% | $7.89 | +1.06 / +1.13 | +10.7% / +15.6% | +12.0% | +4.18 | +3.6% |
|  | pooled / Total+Spread / overall / next / attributed_book=williamhill_us | 44 | 43 | 39 | +56.8% | +9.0% | $3.96 | +0.61 / +0.64 | +5.1% / +11.5% | +6.9% | +1.68 | -1.2% |
|  | pooled / Total+Spread / overall / contemporaneous / attributed_book=betrivers | 122 | 116 | 96 | +56.6% | +7.5% | $9.21 | +0.89 / +0.95 | +6.1% / +9.3% | +6.8% | +5.44 | +5.5% |
|  | pooled / Total+Spread / overall / next / attributed_book=betrivers | 103 | 98 | 84 | +55.3% | +5.1% | $5.29 | +0.55 / +0.57 | +3.4% / +7.2% | +4.2% | +3.43 | +1.6% |
|  | pooled / Total+Spread / overall / contemporaneous / attributed_book=bovada | 0 | 0 | 0 | — | — | — | — / — | — / — | — | — | — |
|  | pooled / Total+Spread / overall / next / attributed_book=bovada | 0 | 0 | 0 | — | — | — | — / — | — / — | — | — | — |
|  | pooled / Total+Spread / overall / contemporaneous / attributed_book=fanatics | 19 | 18 | 17 | +63.2% | +20.0% | $3.80 | +0.98 / +1.04 | +15.8% / +26.7% | +15.8% | +5.20 | +5.4% |
|  | pooled / Total+Spread / overall / next / attributed_book=fanatics | 15 | 14 | 14 | +66.7% | +33.9% | $5.09 | +1.45 / +1.45 | +29.9% / +46.9% | +29.9% | +2.82 | +0.8% |
|  | unseen / Total+Spread / book_draftkings / contemporaneous / independent_book_selection | 33 | 32 | 31 | +63.6% | +21.1% | $6.95 | +1.34 / +1.39 | +18.8% / +24.8% | +18.8% | +3.73 | +2.6% |
|  | unseen / Total+Spread / book_draftkings / next / independent_book_selection | 16 | 15 | 15 | +43.8% | -16.8% | -$2.69 | -0.74 / -0.74 | -24.0% / -11.3% | -24.0% | +2.03 | -0.7% |
|  | unseen / Total+Spread / book_fanduel / contemporaneous / independent_book_selection | 39 | 37 | 37 | +56.4% | +7.4% | $2.87 | +0.51 / +0.51 | +5.1% / +10.2% | +5.1% | +4.08 | +3.2% |
|  | unseen / Total+Spread / book_fanduel / next / independent_book_selection | 21 | 19 | 19 | +47.6% | -8.9% | -$1.87 | -0.46 / -0.46 | -14.1% / -4.4% | -14.1% | +2.78 | +0.9% |
|  | unseen / Total+Spread / book_betmgm / contemporaneous / independent_book_selection | 46 | 45 | 40 | +63.0% | +17.7% | $8.15 | +1.35 / +1.36 | +14.5% / +20.3% | +16.1% | +1.72 | -1.3% |
|  | unseen / Total+Spread / book_betmgm / next / independent_book_selection | 24 | 23 | 22 | +62.5% | +18.9% | $4.53 | +1.03 / +1.07 | +15.6% / +24.0% | +15.6% | +1.21 | -2.4% |
|  | unseen / Total+Spread / book_williamhill_us / contemporaneous / independent_book_selection | 28 | 27 | 26 | +60.7% | +16.4% | $4.59 | +0.94 / +0.98 | +13.5% / +20.7% | +13.5% | +2.84 | +0.9% |
|  | unseen / Total+Spread / book_williamhill_us / next / independent_book_selection | 12 | 11 | 11 | +50.0% | -4.5% | -$0.54 | -0.17 / -0.17 | -13.2% / +4.2% | -13.2% | +2.43 | +0.2% |
|  | unseen / Total+Spread / book_betrivers / contemporaneous / independent_book_selection | 35 | 34 | 31 | +51.4% | -2.2% | -$0.78 | -0.14 / -0.14 | -5.0% / +3.7% | -5.0% | +4.41 | +3.7% |
|  | unseen / Total+Spread / book_betrivers / next / independent_book_selection | 18 | 18 | 17 | +38.9% | -26.1% | -$4.69 | -1.16 / -1.12 | -33.0% / -16.8% | -33.0% | +1.58 | -1.8% |
|  | unseen / Total+Spread / book_bovada / contemporaneous / independent_book_selection | 18 | 18 | 15 | +61.1% | +16.3% | $2.93 | +0.72 / +0.57 | +7.2% / +39.5% | +11.6% | +5.40 | +5.7% |
|  | unseen / Total+Spread / book_bovada / next / independent_book_selection | 6 | 6 | 4 | +16.7% | -68.2% | -$4.09 | -2.14 / -1.85 | -100.0% / -36.3% | -100.0% | +5.60 | +6.2% |
|  | unseen / Total+Spread / book_fanatics / contemporaneous / independent_book_selection | 0 | 0 | 0 | — | — | — | — / — | — / — | — | — | — |
|  | unseen / Total+Spread / book_fanatics / next / independent_book_selection | 0 | 0 | 0 | — | — | — | — / — | — / — | — | — | — |

### Sides

| ID | Test | N | Games | Dates | Hit | Net ROI | Net $ | t game / date | LODO min / max | Excl. top | CLV pp | EV at close |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
|  | unseen / Total+Spread / overall / contemporaneous / side=Over | 11 | 11 | 9 | +72.7% | +37.6% | $4.14 | +1.41 / +1.12 | +25.8% / +68.2% | +32.3% | +1.94 | -1.1% |
|  | unseen / Total+Spread / overall / next / side=Over | 8 | 8 | 8 | +75.0% | +42.2% | $3.38 | +1.36 / +1.36 | +35.3% / +62.6% | +35.3% | +0.06 | -4.4% |
|  | unseen / Total+Spread / overall / contemporaneous / side=Under | 4 | 4 | 4 | +25.0% | -52.2% | -$2.09 | -1.09 / -1.09 | -100.0% / -36.3% | -100.0% | +4.97 | +5.0% |
|  | unseen / Total+Spread / overall / next / side=Under | 2 | 2 | 2 | +0.0% | -100.0% | -$2.00 | — / — | -100.0% / -100.0% | -100.0% | +0.23 | -4.2% |
|  | unseen / Total+Spread / overall / contemporaneous / side=Favorite | 43 | 43 | 41 | +53.5% | +0.9% | $0.37 | +0.06 / +0.06 | -3.1% / +3.3% | -1.4% | +5.55 | +6.0% |
|  | unseen / Total+Spread / overall / next / side=Favorite | 21 | 21 | 19 | +42.9% | -18.9% | -$3.96 | -0.90 / -0.99 | -24.6% / -14.8% | -24.6% | +5.46 | +5.7% |
|  | unseen / Total+Spread / overall / contemporaneous / side=Dog | 33 | 33 | 31 | +54.5% | +3.1% | $1.02 | +0.19 / +0.19 | +0.3% / +6.3% | +0.3% | +2.86 | +0.8% |
|  | unseen / Total+Spread / overall / next / side=Dog | 19 | 19 | 19 | +47.4% | -9.6% | -$1.83 | -0.43 / -0.43 | -15.4% / -4.6% | -15.4% | +1.26 | -2.2% |
|  | unseen / Total+Spread / overall / contemporaneous / side=Pickem | 2 | 2 | 2 | +100.0% | +93.0% | $1.86 | — / — | +91.0% / +95.0% | +91.0% | -3.32 | -10.8% |
|  | unseen / Total+Spread / overall / next / side=Pickem | 1 | 1 | 1 | +100.0% | +91.0% | $0.91 | — / — | — / — | — | -3.32 | -10.8% |
|  | pooled / Total+Spread / overall / contemporaneous / side=Over | 150 | 150 | 120 | +64.0% | +22.6% | $33.96 | +3.00 / +2.83 | +20.7% / +24.3% | +22.1% | +3.78 | +2.7% |
|  | pooled / Total+Spread / overall / next / side=Over | 139 | 139 | 115 | +61.9% | +19.8% | $27.54 | +2.53 / +2.43 | +18.2% / +21.6% | +19.2% | +2.46 | +0.1% |
|  | pooled / Total+Spread / overall / contemporaneous / side=Under | 105 | 105 | 91 | +56.2% | +7.5% | $7.86 | +0.80 / +0.86 | +5.8% / +9.6% | +6.6% | +4.90 | +4.8% |
|  | pooled / Total+Spread / overall / next / side=Under | 97 | 97 | 84 | +55.7% | +7.4% | $7.15 | +0.77 / +0.80 | +5.6% / +9.6% | +6.5% | +3.10 | +1.3% |
|  | pooled / Total+Spread / overall / contemporaneous / side=Favorite | 204 | 204 | 179 | +54.9% | +5.0% | $10.21 | +0.76 / +0.76 | +4.1% / +6.0% | +4.5% | +4.52 | +4.0% |
|  | pooled / Total+Spread / overall / next / side=Favorite | 166 | 166 | 146 | +54.8% | +4.6% | $7.70 | +0.63 / +0.65 | +3.6% / +5.9% | +4.1% | +2.57 | +0.2% |
|  | pooled / Total+Spread / overall / contemporaneous / side=Dog | 177 | 177 | 151 | +54.8% | +4.3% | $7.57 | +0.60 / +0.59 | +3.3% / +5.5% | +3.7% | +3.40 | +1.8% |
|  | pooled / Total+Spread / overall / next / side=Dog | 146 | 146 | 127 | +55.5% | +5.2% | $7.54 | +0.66 / +0.64 | +3.9% / +6.6% | +4.5% | +1.80 | -1.2% |
|  | pooled / Total+Spread / overall / contemporaneous / side=Pickem | 5 | 5 | 5 | +60.0% | +16.2% | $0.81 | +0.34 / +0.34 | -3.5% / +45.3% | -3.5% | +1.56 | -1.5% |
|  | pooled / Total+Spread / overall / next / side=Pickem | 4 | 4 | 4 | +50.0% | -5.5% | -$0.22 | -0.10 / -0.10 | -37.7% / +26.0% | -37.7% | +1.01 | -2.6% |

### Time to start

| ID | Test | N | Games | Dates | Hit | Net ROI | Net $ | t game / date | LODO min / max | Excl. top | CLV pp | EV at close |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
|  | unseen / Total+Spread / overall / contemporaneous / time_to_start=>6h | 53 | 50 | 45 | +52.8% | -0.2% | -$0.08 | -0.01 / -0.01 | -3.4% / +3.8% | -2.0% | +3.78 | +2.6% |
|  | unseen / Total+Spread / overall / next / time_to_start=>6h | 51 | 49 | 45 | +49.0% | -6.9% | -$3.50 | -0.53 / -0.54 | -9.0% / -3.1% | -8.9% | +3.05 | +1.2% |
|  | unseen / Total+Spread / overall / contemporaneous / time_to_start=2-6h | 10 | 10 | 10 | +60.0% | +13.5% | $1.35 | +0.44 / +0.44 | +4.7% / +26.1% | +4.7% | — | — |
|  | unseen / Total+Spread / overall / next / time_to_start=2-6h | 0 | 0 | 0 | — | — | — | — / — | — / — | — | — | — |
|  | unseen / Total+Spread / overall / contemporaneous / time_to_start=<2h | 30 | 29 | 26 | +60.0% | +13.4% | $4.03 | +0.81 / +0.81 | +8.4% / +18.9% | +10.6% | — | — |
|  | unseen / Total+Spread / overall / next / time_to_start=<2h | 0 | 0 | 0 | — | — | — | — / — | — / — | — | — | — |
|  | pooled / Total+Spread / overall / contemporaneous / time_to_start=>6h | 481 | 449 | 307 | +57.6% | +9.8% | $47.06 | +2.32 / +2.20 | +9.1% / +10.7% | +9.6% | +4.18 | +3.4% |
|  | pooled / Total+Spread / overall / next / time_to_start=>6h | 472 | 441 | 303 | +56.4% | +7.9% | $37.42 | +1.84 / +1.76 | +7.2% / +8.9% | +7.7% | +2.48 | +0.1% |
|  | pooled / Total+Spread / overall / contemporaneous / time_to_start=2-6h | 34 | 34 | 32 | +47.1% | -8.1% | -$2.76 | -0.50 / -0.53 | -11.2% / -5.3% | -11.2% | +5.36 | +5.3% |
|  | pooled / Total+Spread / overall / next / time_to_start=2-6h | 24 | 24 | 22 | +41.7% | -17.0% | -$4.08 | -0.89 / -0.98 | -21.8% / -13.4% | -21.9% | +3.01 | +0.9% |
|  | pooled / Total+Spread / overall / contemporaneous / time_to_start=<2h | 126 | 122 | 99 | +58.7% | +12.8% | $16.10 | +1.56 / +1.55 | +10.1% / +14.6% | +12.0% | +2.87 | +0.9% |
|  | pooled / Total+Spread / overall / next / time_to_start=<2h | 56 | 54 | 46 | +67.9% | +29.2% | $16.36 | +2.46 / +2.59 | +26.8% / +33.0% | +27.9% | +1.46 | -1.9% |
|  | pooled / Total+Spread / non_draftkings / next / time_to_start=>6h | 395 | 372 | 271 | +55.9% | +7.3% | $28.75 | +1.54 / +1.48 | +6.4% / +8.4% | +7.1% | +2.42 | -0.0% |
|  | pooled / Total+Spread / non_draftkings / next / time_to_start=2-6h | 23 | 23 | 21 | +43.5% | -13.4% | -$3.08 | -0.68 / -0.75 | -18.2% / -9.5% | -18.3% | +2.90 | +0.7% |
|  | pooled / Total+Spread / non_draftkings / next / time_to_start=<2h | 51 | 50 | 43 | +68.6% | +31.0% | $15.83 | +2.45 / +2.62 | +28.5% / +35.3% | +29.7% | +1.37 | -2.0% |

### Eras

| ID | Test | N | Games | Dates | Hit | Net ROI | Net $ | t game / date | LODO min / max | Excl. top | CLV pp | EV at close |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
|  | unseen / Total+Spread / overall / contemporaneous / era=2021-2023 | 92 | 88 | 73 | +55.4% | +4.8% | $4.43 | +0.51 / +0.55 | +2.9% / +7.1% | +3.8% | +3.70 | +2.5% |
|  | unseen / Total+Spread / overall / next / era=2021-2023 | 50 | 48 | 44 | +50.0% | -5.0% | -$2.50 | -0.38 / -0.39 | -7.1% / -1.0% | -7.0% | +3.05 | +1.2% |
|  | unseen / Total+Spread / overall / contemporaneous / era=2024 | 1 | 1 | 1 | +100.0% | +87.0% | $0.87 | — / — | — / — | — | +7.75 | +9.9% |
|  | unseen / Total+Spread / overall / next / era=2024 | 1 | 1 | 1 | +0.0% | -100.0% | -$1.00 | — / — | — / — | — | — | — |
|  | unseen / Total+Spread / overall / contemporaneous / era=2025-2026 | 0 | 0 | 0 | — | — | — | — / — | — / — | — | — | — |
|  | unseen / Total+Spread / overall / next / era=2025-2026 | 0 | 0 | 0 | — | — | — | — / — | — / — | — | — | — |
|  | pooled / Total+Spread / overall / contemporaneous / era=2021-2023 | 156 | 146 | 113 | +50.6% | -3.4% | -$5.31 | -0.47 / -0.48 | -5.9% / -1.5% | -4.0% | +3.33 | +1.8% |
|  | pooled / Total+Spread / overall / next / era=2021-2023 | 111 | 103 | 83 | +45.9% | -12.5% | -$13.93 | -1.41 / -1.36 | -16.3% / -10.1% | -13.5% | +0.34 | -4.0% |
|  | pooled / Total+Spread / overall / contemporaneous / era=2024 | 206 | 197 | 106 | +56.8% | +9.4% | $19.42 | +1.41 / +1.41 | +7.3% / +11.6% | +9.0% | +4.07 | +3.2% |
|  | pooled / Total+Spread / overall / next / era=2024 | 185 | 177 | 102 | +58.4% | +11.8% | $21.87 | +1.67 / +1.74 | +10.1% / +14.3% | +11.3% | +2.68 | +0.5% |
|  | pooled / Total+Spread / overall / contemporaneous / era=2025-2026 | 267 | 246 | 148 | +61.0% | +16.1% | $42.99 | +2.93 / +2.67 | +15.2% / +17.4% | +15.8% | +4.58 | +4.1% |
|  | pooled / Total+Spread / overall / next / era=2025-2026 | 247 | 227 | 138 | +61.1% | +17.1% | $42.17 | +2.98 / +2.69 | +16.1% / +18.5% | +16.7% | +3.17 | +1.4% |

## Track 3 — Paper bankroll simulations

Flat and Kelly simulations start with $100. Daily stakes use the start-of-day bankroll. Rollover simulations start with $1 and reinvest the full amount; after a net losing day, any remainder is retained separately and the next day starts with a new $1. Rollover profit subtracts all contributed capital. Bootstrap uses 1,000 resamples of betting dates. Sharpe and Sortino are annualized by the observed number of betting days per year.

| Portfolio | Strategy | N | Terminal | Contributed | Net profit | ROI | CAGR | Max DD | Longest losing streak (bets / days) | Sharpe | Sortino | Bootstrap p05 / p50 / p95 |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|
| unseen / Total+Spread / overall / contemporaneous | Flat $1 | 93 | $105.30 | $100.00 | $5.30 | +5.7% | +2.1% | 6.3% | 5 / 7 | +0.45 | +0.66 | $93.06 / $104.95 / $118.26 |
| unseen / Total+Spread / overall / contemporaneous | 0.25 Kelly, 2% cap | 93 | $110.09 | $100.00 | $10.09 | +5.1% | +3.9% | 12.8% | 5 / 7 | +0.45 | +0.66 | $85.03 / $109.72 / $140.56 |
| unseen / Total+Spread / overall / contemporaneous | 0.25 Kelly, 5% cap | 93 | $118.94 | $100.00 | $18.94 | +7.8% | +7.2% | 12.9% | 5 / 5 | +0.68 | +1.03 | $86.83 / $119.00 / $157.62 |
| unseen / Total+Spread / overall / contemporaneous | 0.50 Kelly, 2% cap | 93 | $109.74 | $100.00 | $9.74 | +4.7% | +3.8% | 13.3% | 5 / 7 | +0.41 | +0.60 | $82.64 / $109.06 / $141.66 |
| unseen / Total+Spread / overall / contemporaneous | 0.50 Kelly, 5% cap | 93 | $119.81 | $100.00 | $19.81 | +4.1% | +7.5% | 27.2% | 5 / 7 | +0.45 | +0.66 | $69.41 / $122.13 / $208.10 |
| unseen / Total+Spread / overall / contemporaneous | $1 rollover, first daily single | 74 | $3.50 | $36.00 | -$32.50 | -10.3% | — | 100.0% | 7 / 7 | -0.01 | -0.01 | $0.00 / $1.83 / $13.59 |
| unseen / Total+Spread / overall / contemporaneous | $1 rollover, daily equal-weight basket | 93 | $15.69 | $37.00 | -$21.31 | -6.9% | — | 97.7% | 5 / 7 | +0.36 | +0.52 | $9.44 / $24.09 / $106.20 |
| unseen / Total+Spread / overall / next | Flat $1 | 51 | $96.50 | $100.00 | -$3.50 | -6.9% | -1.4% | 9.7% | 7 / 11 | -0.34 | -0.45 | $86.27 / $96.56 / $106.85 |
| unseen / Total+Spread / overall / next | 0.25 Kelly, 2% cap | 51 | $100.59 | $100.00 | $0.59 | +2.8% | +0.2% | 4.2% | 7 / 1 | +0.08 | +0.12 | $91.53 / $100.57 / $110.63 |
| unseen / Total+Spread / overall / next | 0.25 Kelly, 5% cap | 51 | $100.19 | $100.00 | $0.19 | +0.8% | +0.1% | 4.3% | 7 / 1 | +0.04 | +0.05 | $89.24 / $100.60 / $110.76 |
| unseen / Total+Spread / overall / next | 0.50 Kelly, 2% cap | 51 | $100.89 | $100.00 | $0.89 | +3.6% | +0.4% | 4.7% | 7 / 1 | +0.11 | +0.15 | $90.53 / $101.43 / $112.20 |
| unseen / Total+Spread / overall / next | 0.50 Kelly, 5% cap | 51 | $100.39 | $100.00 | $0.39 | +0.9% | +0.2% | 8.5% | 7 / 1 | +0.06 | +0.08 | $83.57 / $100.91 / $123.63 |
| unseen / Total+Spread / overall / next | $1 rollover, first daily single | 45 | $0.00 | $24.00 | -$24.00 | -16.4% | — | 100.0% | 11 / 11 | -0.51 | -0.67 | $0.00 / $0.00 / $12.96 |
| unseen / Total+Spread / overall / next | $1 rollover, daily equal-weight basket | 51 | $2.81 | $24.00 | -$21.18 | -16.0% | — | 100.0% | 7 / 11 | -0.30 | -0.40 | $0.94 / $6.82 / $29.04 |
| pooled / Total+Spread / overall / contemporaneous | Flat $1 | 641 | $160.41 | $100.00 | $60.41 | +9.4% | +7.8% | 14.0% | 5 / 11 | +0.94 | +1.45 | $121.07 / $161.35 / $202.30 |
| pooled / Total+Spread / overall / contemporaneous | 0.25 Kelly, 2% cap | 641 | $271.33 | $100.00 | $171.33 | +10.4% | +17.3% | 29.9% | 5 / 11 | +0.97 | +1.51 | $130.47 / $272.22 / $589.26 |
| pooled / Total+Spread / overall / contemporaneous | 0.25 Kelly, 5% cap | 641 | $289.95 | $100.00 | $189.95 | +9.5% | +18.5% | 35.7% | 5 / 6 | +0.91 | +1.39 | $112.95 / $283.70 / $695.27 |
| pooled / Total+Spread / overall / contemporaneous | 0.50 Kelly, 2% cap | 641 | $297.51 | $100.00 | $197.51 | +10.6% | +19.0% | 29.1% | 5 / 11 | +1.00 | +1.56 | $131.75 / $291.41 / $647.92 |
| pooled / Total+Spread / overall / contemporaneous | 0.50 Kelly, 5% cap | 641 | $622.05 | $100.00 | $522.05 | +11.1% | +33.9% | 61.2% | 5 / 11 | +0.94 | +1.46 | $122.75 / $599.09 / $3,045.67 |
| pooled / Total+Spread / overall / contemporaneous | $1 rollover, first daily single | 377 | $3.68 | $166.00 | -$162.32 | -8.9% | — | 100.0% | 7 / 7 | +0.54 | +0.77 | $0.00 / $1.89 / $24.71 |
| pooled / Total+Spread / overall / contemporaneous | $1 rollover, daily equal-weight basket | 641 | $240.26 | $183.00 | $57.26 | +4.1% | — | 93.4% | 5 / 11 | +0.85 | +1.25 | $126.33 / $199.31 / $615.58 |
| pooled / Total+Spread / overall / contemporaneous | $1 rollover, daily 2-leg parlay | 27 | $3.60 | $21.00 | -$17.40 | -27.6% | — | 100.0% | 12 / 12 | -0.06 | -0.11 | $0.00 / $0.00 / $13.52 |
| pooled / Total+Spread / overall / next | Flat $1 | 552 | $149.70 | $100.00 | $49.70 | +9.0% | +6.7% | 23.5% | 7 / 14 | +0.79 | +1.20 | $114.29 / $150.86 / $186.04 |
| pooled / Total+Spread / overall / next | 0.25 Kelly, 2% cap | 552 | $174.71 | $100.00 | $74.71 | +15.3% | +9.3% | 19.2% | 7 / 4 | +0.91 | +1.40 | $114.84 / $174.21 / $274.40 |
| pooled / Total+Spread / overall / next | 0.25 Kelly, 5% cap | 552 | $186.05 | $100.00 | $86.05 | +15.5% | +10.4% | 21.6% | 7 / 4 | +0.92 | +1.42 | $113.74 / $186.42 / $310.07 |
| pooled / Total+Spread / overall / next | 0.50 Kelly, 2% cap | 552 | $189.81 | $100.00 | $89.81 | +15.0% | +10.8% | 22.1% | 7 / 4 | +0.92 | +1.42 | $120.94 / $191.99 / $304.90 |
| pooled / Total+Spread / overall / next | 0.50 Kelly, 5% cap | 552 | $308.35 | $100.00 | $208.35 | +17.2% | +19.7% | 37.4% | 7 / 4 | +0.93 | +1.43 | $119.50 / $303.06 / $771.20 |
| pooled / Total+Spread / overall / next | $1 rollover, first daily single | 331 | $3.68 | $145.00 | -$141.32 | -7.8% | — | 100.0% | 10 / 10 | +0.54 | +0.77 | $0.00 / $1.89 / $24.53 |
| pooled / Total+Spread / overall / next | $1 rollover, daily equal-weight basket | 552 | $304.95 | $162.00 | $142.95 | +10.5% | — | 87.7% | 7 / 14 | +0.73 | +1.07 | $100.75 / $168.95 / $524.79 |
| pooled / Total+Spread / overall / next | $1 rollover, daily 2-leg parlay | 25 | $3.60 | $20.00 | -$16.40 | -33.9% | — | 100.0% | 11 / 11 | -0.15 | -0.28 | $0.00 / $0.00 / $12.95 |
| unseen / Total+Spread / non_draftkings / next | Flat $1 | 45 | $98.72 | $100.00 | -$1.28 | -2.8% | -0.5% | 8.2% | 5 / 9 | -0.13 | -0.17 | $88.90 / $98.93 / $108.51 |
| unseen / Total+Spread / non_draftkings / next | 0.25 Kelly, 2% cap | 45 | $99.40 | $100.00 | -$0.60 | -3.6% | -0.3% | 5.6% | 5 / 1 | -0.06 | -0.08 | $91.62 / $99.87 / $108.04 |
| unseen / Total+Spread / non_draftkings / next | 0.25 Kelly, 5% cap | 45 | $99.00 | $100.00 | -$1.00 | -5.4% | -0.4% | 5.7% | 5 / 1 | -0.09 | -0.12 | $89.91 / $98.91 / $108.45 |
| unseen / Total+Spread / non_draftkings / next | 0.50 Kelly, 2% cap | 45 | $99.38 | $100.00 | -$0.62 | -3.3% | -0.3% | 6.2% | 5 / 1 | -0.06 | -0.08 | $90.75 / $99.58 / $109.29 |
| unseen / Total+Spread / non_draftkings / next | 0.50 Kelly, 5% cap | 45 | $98.09 | $100.00 | -$1.91 | -5.3% | -0.8% | 11.2% | 5 / 1 | -0.08 | -0.10 | $82.21 / $97.98 / $118.17 |
| unseen / Total+Spread / non_draftkings / next | $1 rollover, first daily single | 39 | $0.00 | $20.00 | -$20.00 | -14.6% | — | 100.0% | 9 / 9 | -0.32 | -0.43 | $0.00 / $0.00 / $12.90 |
| unseen / Total+Spread / non_draftkings / next | $1 rollover, daily equal-weight basket | 45 | $2.81 | $20.00 | -$17.18 | -14.0% | — | 100.0% | 5 / 9 | -0.07 | -0.10 | $0.95 / $6.57 / $37.72 |
| pooled / Total+Spread / non_draftkings / next | Flat $1 | 469 | $141.50 | $100.00 | $41.50 | +8.8% | +5.7% | 20.9% | 8 / 14 | +0.73 | +1.11 | $105.84 / $141.44 / $175.64 |
| pooled / Total+Spread / non_draftkings / next | 0.25 Kelly, 2% cap | 469 | $133.51 | $100.00 | $33.51 | +9.4% | +4.7% | 18.0% | 8 / 4 | +0.54 | +0.80 | $89.85 / $132.86 / $197.31 |
| pooled / Total+Spread / non_draftkings / next | 0.25 Kelly, 5% cap | 469 | $137.09 | $100.00 | $37.09 | +9.3% | +5.2% | 20.6% | 8 / 3 | +0.53 | +0.79 | $90.50 / $136.90 / $208.13 |
| pooled / Total+Spread / non_draftkings / next | 0.50 Kelly, 2% cap | 469 | $140.76 | $100.00 | $40.76 | +9.5% | +5.6% | 20.5% | 8 / 4 | +0.56 | +0.83 | $88.51 / $141.61 / $216.39 |
| pooled / Total+Spread / non_draftkings / next | 0.50 Kelly, 5% cap | 469 | $176.16 | $100.00 | $76.16 | +10.1% | +9.5% | 35.7% | 8 / 3 | +0.55 | +0.82 | $80.13 / $178.33 / $404.09 |
| pooled / Total+Spread / non_draftkings / next | $1 rollover, first daily single | 301 | $49.16 | $130.00 | -$80.84 | -0.1% | — | 100.0% | 9 / 9 | +0.60 | +0.87 | $0.00 / $1.89 / $23.68 |
| pooled / Total+Spread / non_draftkings / next | $1 rollover, daily equal-weight basket | 469 | $304.27 | $148.00 | $156.27 | +12.1% | — | 88.1% | 8 / 14 | +0.61 | +0.89 | $77.94 / $141.11 / $490.80 |
| pooled / Total+Spread / non_draftkings / next | $1 rollover, daily 2-leg parlay | 23 | $3.60 | $18.00 | -$14.40 | -25.9% | — | 100.0% | 10 / 10 | -0.06 | -0.11 | $0.00 / $0.00 / $13.01 |
| unseen / Total / overall / next | Flat $1 | 10 | $101.38 | $100.00 | $1.38 | +13.8% | +0.6% | 2.1% | 2 / 2 | +0.31 | +0.48 | $95.71 / $101.38 / $105.24 |
| unseen / Total / overall / next | 0.25 Kelly, 2% cap | 10 | $100.00 | $100.00 | $0.00 | — | +0.0% | 0.0% | 2 / 0 | — | — | $100.00 / $100.00 / $100.00 |
| unseen / Total / overall / next | 0.25 Kelly, 5% cap | 10 | $100.00 | $100.00 | $0.00 | — | +0.0% | 0.0% | 2 / 0 | — | — | $100.00 / $100.00 / $100.00 |
| unseen / Total / overall / next | 0.50 Kelly, 2% cap | 10 | $100.00 | $100.00 | $0.00 | — | +0.0% | 0.0% | 2 / 0 | — | — | $100.00 / $100.00 / $100.00 |
| unseen / Total / overall / next | 0.50 Kelly, 5% cap | 10 | $100.00 | $100.00 | $0.00 | — | +0.0% | 0.0% | 2 / 0 | — | — | $100.00 / $100.00 / $100.00 |
| unseen / Total / overall / next | $1 rollover, first daily single | 10 | $0.00 | $4.00 | -$4.00 | -7.2% | — | 100.0% | 2 / 2 | +0.30 | +0.47 | $0.00 / $1.89 / $24.63 |
| unseen / Total / overall / next | $1 rollover, daily equal-weight basket | 10 | $0.00 | $4.00 | -$4.00 | -7.2% | — | 100.0% | 2 / 2 | +0.30 | +0.47 | $0.00 / $1.89 / $25.15 |
| unseen / Total+Spread / non_draftkings / contemporaneous | Flat $1 | 84 | $102.84 | $100.00 | $2.84 | +3.4% | +1.2% | 5.9% | 5 / 7 | +0.27 | +0.39 | $89.25 / $103.07 / $115.30 |
| unseen / Total+Spread / non_draftkings / contemporaneous | 0.25 Kelly, 2% cap | 84 | $104.46 | $100.00 | $4.46 | +2.5% | +1.8% | 12.6% | 5 / 7 | +0.24 | +0.34 | $81.72 / $103.38 / $131.61 |
| unseen / Total+Spread / non_draftkings / contemporaneous | 0.25 Kelly, 5% cap | 84 | $112.41 | $100.00 | $12.41 | +5.6% | +4.9% | 12.1% | 5 / 5 | +0.49 | +0.73 | $84.61 / $112.25 / $151.28 |
| unseen / Total+Spread / non_draftkings / contemporaneous | 0.50 Kelly, 2% cap | 84 | $104.60 | $100.00 | $4.60 | +2.5% | +1.9% | 12.4% | 5 / 7 | +0.24 | +0.34 | $80.76 / $104.92 / $134.52 |
| unseen / Total+Spread / non_draftkings / contemporaneous | 0.50 Kelly, 5% cap | 84 | $106.80 | $100.00 | $6.80 | +1.6% | +2.7% | 27.8% | 5 / 7 | +0.23 | +0.34 | $62.66 / $105.21 / $180.90 |
| unseen / Total+Spread / non_draftkings / contemporaneous | $1 rollover, first daily single | 68 | $1.87 | $33.00 | -$31.13 | -10.5% | — | 100.0% | 6 / 6 | +0.01 | +0.02 | $0.00 / $1.83 / $13.45 |
| unseen / Total+Spread / non_draftkings / contemporaneous | $1 rollover, daily equal-weight basket | 84 | $13.00 | $36.00 | -$23.00 | -9.6% | — | 97.7% | 5 / 7 | +0.15 | +0.21 | $9.08 / $21.56 / $86.77 |
| pooled / Total+Spread / non_draftkings / contemporaneous | Flat $1 | 551 | $143.02 | $100.00 | $43.02 | +7.8% | +5.9% | 17.8% | 6 / 11 | +0.73 | +1.11 | $104.50 / $143.03 / $180.08 |
| pooled / Total+Spread / non_draftkings / contemporaneous | 0.25 Kelly, 2% cap | 551 | $208.17 | $100.00 | $108.17 | +8.9% | +12.4% | 34.7% | 6 / 11 | +0.79 | +1.20 | $108.18 / $213.42 / $408.57 |
| pooled / Total+Spread / non_draftkings / contemporaneous | 0.25 Kelly, 5% cap | 551 | $231.08 | $100.00 | $131.08 | +8.8% | +14.3% | 40.3% | 6 / 6 | +0.78 | +1.17 | $102.45 / $232.21 / $518.36 |
| pooled / Total+Spread / non_draftkings / contemporaneous | 0.50 Kelly, 2% cap | 551 | $213.98 | $100.00 | $113.98 | +8.6% | +12.9% | 34.6% | 6 / 11 | +0.77 | +1.17 | $109.18 / $215.44 / $442.44 |
| pooled / Total+Spread / non_draftkings / contemporaneous | 0.50 Kelly, 5% cap | 551 | $403.90 | $100.00 | $303.90 | +10.1% | +25.0% | 65.9% | 6 / 11 | +0.80 | +1.22 | $92.22 / $399.08 / $1,694.29 |
| pooled / Total+Spread / non_draftkings / contemporaneous | $1 rollover, first daily single | 345 | $24.56 | $153.00 | -$128.44 | -4.7% | — | 100.0% | 7 / 7 | +0.49 | +0.70 | $0.00 / $1.87 / $23.83 |
| pooled / Total+Spread / non_draftkings / contemporaneous | $1 rollover, daily equal-weight basket | 551 | $249.25 | $171.00 | $78.25 | +6.2% | — | 93.4% | 6 / 11 | +0.56 | +0.81 | $95.58 / $161.05 / $489.27 |
| pooled / Total+Spread / non_draftkings / contemporaneous | $1 rollover, daily 2-leg parlay | 26 | $3.60 | $20.00 | -$16.40 | -15.4% | — | 100.0% | 12 / 12 | -0.02 | -0.03 | $0.00 / $0.00 / $13.24 |
| pooled / Total / overall / next | Flat $1 | 236 | $134.69 | $100.00 | $34.69 | +14.7% | +4.9% | 6.4% | 7 / 6 | +0.98 | +1.49 | $111.45 / $134.35 / $158.74 |
| pooled / Total / overall / next | 0.25 Kelly, 2% cap | 236 | $140.82 | $100.00 | $40.82 | +21.5% | +5.7% | 9.2% | 7 / 4 | +0.89 | +1.44 | $107.42 / $140.24 / $182.60 |
| pooled / Total / overall / next | 0.25 Kelly, 5% cap | 236 | $143.31 | $100.00 | $43.31 | +20.5% | +6.0% | 10.2% | 7 / 4 | +0.84 | +1.36 | $107.70 / $142.15 / $192.11 |
| pooled / Total / overall / next | 0.50 Kelly, 2% cap | 236 | $146.25 | $100.00 | $46.25 | +19.4% | +6.3% | 10.6% | 7 / 4 | +0.84 | +1.36 | $106.80 / $146.92 / $199.37 |
| pooled / Total / overall / next | 0.50 Kelly, 5% cap | 236 | $197.85 | $100.00 | $97.85 | +22.8% | +11.6% | 19.1% | 7 / 4 | +0.87 | +1.40 | $111.72 / $194.86 / $333.20 |
| pooled / Total / overall / next | $1 rollover, first daily single | 174 | $13.47 | $69.00 | -$55.53 | -5.4% | — | 100.0% | 5 / 5 | +0.88 | +1.31 | $0.00 / $1.91 / $26.06 |
| pooled / Total / overall / next | $1 rollover, daily equal-weight basket | 236 | $79.39 | $77.00 | $2.39 | +0.3% | — | 97.1% | 7 / 6 | +0.95 | +1.44 | $36.36 / $87.82 / $485.85 |
| pooled / Total / overall / next | $1 rollover, daily 2-leg parlay | 14 | $49.75 | $10.00 | $39.75 | +114.2% | — | 100.0% | 7 / 7 | +0.26 | +0.58 | $0.00 / $0.00 / $13.83 |
| unseen / Total+Spread / overall / contemporaneous | Supplemental $1 rollover, 2-leg parlay (cross book sequential) | 13 | $0.00 | $11.00 | -$11.00 | -61.4% | — | 100.0% | 9 / 9 | -0.86 | -1.21 | $0.00 / $0.00 / $3.57 |
| unseen / Total+Spread / overall / contemporaneous | Supplemental $1 rollover, 2-leg parlay (same book sequential) | 5 | $0.00 | $3.00 | -$3.00 | -16.4% | — | 100.0% | 3 / 3 | +0.31 | +0.75 | $0.00 / $0.00 / $40.06 |
| unseen / Total+Spread / overall / next | Supplemental $1 rollover, 2-leg parlay (cross book sequential) | 3 | $0.00 | $3.00 | -$3.00 | -100.0% | — | 100.0% | 3 / 3 | — | -1.65 | $0.00 / $0.00 / $0.00 |
| unseen / Total+Spread / overall / next | Supplemental $1 rollover, 2-leg parlay (same book sequential) | 2 | $0.00 | $2.00 | -$2.00 | -100.0% | — | 100.0% | 2 / 2 | — | -1.35 | $0.00 / $0.00 / $0.00 |
| pooled / Total+Spread / overall / contemporaneous | Supplemental $1 rollover, 2-leg parlay (cross book sequential) | 133 | $638.51 | $85.00 | $553.51 | +36.6% | — | 100.0% | 8 / 8 | +0.85 | +1.87 | $0.00 / $0.00 / $14.87 |
| pooled / Total+Spread / overall / contemporaneous | Supplemental $1 rollover, 2-leg parlay (same book sequential) | 67 | $13.19 | $46.00 | -$32.81 | -17.4% | — | 100.0% | 6 / 6 | +0.37 | +0.78 | $0.00 / $0.00 / $13.83 |
| pooled / Total+Spread / overall / next | Supplemental $1 rollover, 2-leg parlay (cross book sequential) | 114 | $185.56 | $75.00 | $110.56 | +8.7% | — | 100.0% | 10 / 10 | +0.68 | +1.46 | $0.00 / $0.00 / $13.59 |
| pooled / Total+Spread / overall / next | Supplemental $1 rollover, 2-leg parlay (same book sequential) | 59 | $13.30 | $41.00 | -$27.70 | -16.4% | — | 100.0% | 10 / 10 | +0.31 | +0.64 | $0.00 / $0.00 / $13.47 |

## Limitations

- The early snapshot is seven hours before the slate anchor, not necessarily the true market opening. One near-close snapshot covers the slate, so later games are observed somewhat earlier than their actual close.
- If a signal first appeared at the delayed snapshot, its next available fill could be the near-close snapshot. A diagnostic excludes delayed fills at the recorded close.
- Ten bookmakers were requested to keep each call at 20 credits. This includes every requested book; AFL-17 also had access to a few additional books.
- As in AFL-17, Bovada contributes to closing consensus but is not part of the primary selectable soft-book set. Independent Bovada bets are exploratory.
- Parlays multiply the actual decimal odds of two distinct games at the same book; historical sportsbook parlay quotes and limits were not recorded.
- The preregistered parlay required two distinct games at the same book and the same signal time, which produced no unseen parlays. Supplemental exploratory parlays pair the first two distinct games of the day, either at the same book or across books, using each leg’s recorded execution price. Cross-book parlays are synthetic.
- The frozen AFL-17 anomaly filter classifies any line difference greater than 0.35 standard deviations as anomalous. For NHL, sigma is 2.3, so every NHL difference of at least 1 point is excluded. This also applied to the previous AFL-17 data. MLB run lines are usually identical across books, producing very few MLB signals.
- Of 93 unseen contemporaneous signals, 39 first appeared in the near-close snapshot and therefore had no later delayed fill. The unseen sample contains 93 bets; three snapshots per slate were collected.
- The local fetcher used about 38 MB of RAM. Other processes on the shared box sometimes left less than 3 GiB available; fetching paused when available memory fell below 1 GiB and resumed without refetching saved snapshots.
- NCAAB is shadow-only. Pooled results include previously examined data.
- Historical backtests, even on previously unseen seasons, are not a prospective test on games played after preregistration.

## Recommendation for AFL-19

AFL-19: close the >=1.0 point sharp-versus-soft line-lag rule as unconfirmed and prioritize pre-placement prediction of high-probability Kalshi leg busts (injuries, minutes, role changes, and correlated ticket losses), using real Kalshi prices and paper-only tests.

AFL-19 was not launched.
