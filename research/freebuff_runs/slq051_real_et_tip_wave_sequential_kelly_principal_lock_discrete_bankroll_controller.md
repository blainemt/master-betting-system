# SLQ-051 — Real-Timestamp ET Tip-Wave Sequential Bankroll Controller

**Research only. Read-only inputs. No bets placed. No DB writes. No git actions.**

## Strongest counterargument (tested head-on)

Sequential wave staging cannot turn negative-EV real-ask taker bets into positive-EV bets (conservation of expected value under martingale stopping). More critically, NBA/NHL games run ~2.5h, so a 7:00 PM ET Wave-1 game settles ~9:30 PM ET — AFTER 8:00 PM ET Wave-2 tips. Therefore true settlement-gated bankroll re-sizing is mostly unavailable between East and mid-evening waves; it only exists for the late West-coast wave (>=10:00 PM ET). Any "sequential Kelly" that sizes Wave 2 before Wave 1 settles is not using realized bankroll updates — it is just a scheduling heuristic. Concentrating into fewer waves also cuts volume and can worsen drawdown when edge is absent.

## Data / validation

- F3 (real Kalshi asks): quote_time_log joined to forward_tracker/results.jsonl. files=476, settled_tickers=30434, rows=60483, excl_nov28_29_rows=0, date_min=2026-12-03, date_max=2026-12-23, n_days=19 (>=14).
- Sports: {'NCAAB': 29166, 'NBA': 27071, 'NHL': 4246}
- F1/F2 (real-vig historical, consensus_main/book_contract only; translated_main_fair EXCLUDED): rows=250264, n_days=574, date_min=2023-09-07, date_max=2026-04-16, sports={'NBA': 147886, 'NFL': 82076, 'NHL': 20302}. SYNTHETIC wave assignment (gid-sorted thirds within date) because F1/F2 lacks tip timestamps — sensitivity only.
- Excluded dates: ['2026-11-28', '2026-11-29']
- Taker fee: exact `ceil(0.07*p*(1-p)*100)/100`. Maker sim: NOT used (no maker ROI claim).
- Bootstrap: paired circular date-block bootstrap, block=3 days. Compact run: 50 paths, subsampled bets/day for compute budget; LOW power for tail claims but adequate for feasibility/sign.

## 1) Real ET tip-time / settlement feasibility (F3)

- n_dates=19
- >=2 non-overlapping waves (ESTIMATED by tip+duration): 14 / 19 (73.68%)
- >=2 non-overlapping waves (ACTUAL settled_utc before W2 tip): 0 / 19 (0.00%)
- W1 ends before W2 starts (est): 0/19
- W1 ends before W3 starts (est): 14/19
- W2 ends before W3 starts (est): 0/19
- W1 settled before W2 starts (actual): 0/19

**Feasibility verdict:** W1->W2 settlement-gated re-sizing is infeasible on 0/19 actual dates. The only duration-feasible gate is W1->W3 (14/19), but that uses only the late-night slice; W3 has 5,599 legs vs 39,067 in W1 and still negative real-ask ROI (-4.94% per $ risked). True sequential settlement-gated Kelly is not available for the main evening slate.

### Per-wave stats (real-ask F3, excl Nov 28-29)

| wave | n_legs | n_dates | n_games | sports | ask_mean | avg_spread | mean_profit/bet | ROI/$risked | hit_rate |
|---|---:|---:|---:|---|---:|---:|---:|---:|---:|
| W1_<=1930 | 39067 | 19 | 672 | {'NCAAB': 22285, 'NBA': 14198, 'NHL': 2584} | 0.514 | 0.0279 | -0.0276 | -0.0538 | 0.500 |
| W2_2000_2130 | 15817 | 18 | 196 | {'NBA': 9425, 'NCAAB': 5310, 'NHL': 1082} | 0.511 | 0.0229 | -0.0257 | -0.0502 | 0.500 |
| W3_>=2200 | 5599 | 14 | 65 | {'NBA': 3448, 'NCAAB': 1571, 'NHL': 580} | 0.511 | 0.0223 | -0.0252 | -0.0494 | 0.500 |

### Wave x sport

| wave | sport | n_legs | n_dates | ask_mean | ROI/$risked | hit_rate | mean_profit |
|---|---|---:|---:|---:|---:|---:|---:|
| W1_<=1930 | NBA | 14198 | 15 | 0.512 | -0.0512 | 0.500 | -0.0262 |
| W1_<=1930 | NCAAB | 22285 | 19 | 0.515 | -0.0561 | 0.500 | -0.0289 |
| W1_<=1930 | NHL | 2584 | 14 | 0.510 | -0.0487 | 0.500 | -0.0249 |
| W2_2000_2130 | NBA | 9425 | 15 | 0.513 | -0.0534 | 0.500 | -0.0274 |
| W2_2000_2130 | NCAAB | 5310 | 18 | 0.510 | -0.0458 | 0.500 | -0.0233 |
| W2_2000_2130 | NHL | 1082 | 13 | 0.508 | -0.0442 | 0.500 | -0.0225 |
| W3_>=2200 | NBA | 3448 | 7 | 0.511 | -0.0499 | 0.500 | -0.0255 |
| W3_>=2200 | NCAAB | 1571 | 12 | 0.512 | -0.0496 | 0.500 | -0.0254 |
| W3_>=2200 | NHL | 580 | 9 | 0.509 | -0.0458 | 0.500 | -0.0233 |

## 2) Controller comparison (compact sim)

edge_shift=0.0 uses REAL realized outcomes. edge_shift=+0.04 is SYNTHETIC (p_hit=clip(ask+0.04,0.01,0.99)) for staking-geometry stress only; NOT a real edge claim. Compact: 50 paired date-block bootstrap paths, subsampled bets/day for compute budget; F1F2 uses 80 sampled dates with synthetic wave assignment.

### F3_real_ask (real outcomes, compact)
| ctrl | B0 | edge | E[log(W/B0)] | P(ruin) | P(2x) | P(10x) | MaxDD_p95 | avg_bets | dlog_vs_C0 | p_two |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| C0_flat1_simultaneous | 25 | 0.00 | -5.4918 | 0.080 | 0.000 | 0.000 | 1.006 | 224.0 |  |  |
| C1_seq_waves_flat1 | 25 | 0.00 | -5.4918 | 0.080 | 0.000 | 0.000 | 1.006 | 224.0 | 0.0000 | 2.000 |
| C2_lock_principal_roll100pct | 25 | 0.00 | -5.6841 | 0.080 | 0.000 | 0.000 | 1.006 | 267.1 | -0.1923 | 0.053 |
| C3_stop20_lock30 | 25 | 0.00 | -1.2217 | 0.000 | 0.060 | 0.000 | 0.988 | 268.2 | 4.2701 | 0.000 |
| C5_wave1_only_flat1 | 25 | 0.00 | -5.4669 | 0.080 | 0.000 | 0.000 | 1.006 | 306.7 | 0.0248 | 0.787 |
| C0_flat1_simultaneous | 25 | 0.04 | 0.7131 | 0.020 | 0.700 | 0.700 | 0.998 | 4056.3 |  |  |
| C1_seq_waves_flat1 | 25 | 0.04 | 0.7131 | 0.020 | 0.700 | 0.700 | 0.998 | 4056.3 | 0.0000 | 2.000 |
| C2_lock_principal_roll100pct | 25 | 0.04 | 0.9524 | 0.000 | 0.680 | 0.660 | 0.991 | 3480.9 | 0.2393 | 0.787 |
| C3_stop20_lock30 | 25 | 0.04 | 0.7519 | 0.000 | 0.620 | 0.500 | 0.986 | 1907.1 | 0.0388 | 0.993 |
| C5_wave1_only_flat1 | 25 | 0.04 | 0.2238 | 0.020 | 0.660 | 0.640 | 0.991 | 2415.7 | -0.4893 | 0.487 |
| C0_flat1_simultaneous | 50 | 0.00 | -7.2961 | 0.140 | 0.000 | 0.000 | 1.001 | 531.9 |  |  |
| C1_seq_waves_flat1 | 50 | 0.00 | -7.2961 | 0.140 | 0.000 | 0.000 | 1.001 | 531.9 | 0.0000 | 2.000 |
| C2_lock_principal_roll100pct | 50 | 0.00 | -6.5876 | 0.080 | 0.000 | 0.000 | 1.001 | 642.9 | 0.7084 | 0.480 |
| C3_stop20_lock30 | 50 | 0.00 | -1.5821 | 0.000 | 0.000 | 0.000 | 0.987 | 400.6 | 5.7140 | 0.000 |
| C5_wave1_only_flat1 | 50 | 0.00 | -5.4260 | 0.020 | 0.000 | 0.000 | 1.000 | 794.1 | 1.8701 | 0.100 |
| C0_flat1_simultaneous | 50 | 0.04 | 2.4818 | 0.000 | 0.960 | 0.940 | 0.893 | 5494.7 |  |  |
| C1_seq_waves_flat1 | 50 | 0.04 | 2.4818 | 0.000 | 0.960 | 0.940 | 0.893 | 5494.7 | 0.0000 | 2.000 |
| C2_lock_principal_roll100pct | 50 | 0.04 | 2.3576 | 0.000 | 0.960 | 0.860 | 0.817 | 4754.8 | -0.1241 | 0.000 |
| C3_stop20_lock30 | 50 | 0.04 | 1.9044 | 0.000 | 0.860 | 0.560 | 0.821 | 3136.3 | -0.5774 | 0.007 |
| C5_wave1_only_flat1 | 50 | 0.04 | 2.0888 | 0.000 | 0.960 | 0.640 | 0.899 | 3414.2 | -0.3930 | 0.000 |

### F1F2_real_vig_synth_waves (real-vig outcomes, synthetic waves, compact)
| ctrl | B0 | edge | E[log(W/B0)] | P(ruin) | P(2x) | P(10x) | MaxDD_p95 | avg_bets | dlog_vs_C0 | p_two |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| C0_flat1_simultaneous | 25 | 0.00 | -4.2389 | 0.000 | 0.000 | 0.000 | 0.997 | 230.0 |  |  |
| C1_seq_waves_flat1 | 25 | 0.00 | -4.2389 | 0.000 | 0.000 | 0.000 | 0.997 | 230.0 | 0.0000 | 2.000 |
| C2_lock_principal_roll100pct | 25 | 0.00 | -4.7665 | 0.020 | 0.000 | 0.000 | 0.999 | 186.5 | -0.5276 | 0.160 |
| C3_stop20_lock30 | 25 | 0.00 | -5.1852 | 0.060 | 0.000 | 0.000 | 0.999 | 219.0 | -0.9462 | 0.160 |
| C5_wave1_only_flat1 | 25 | 0.00 | -4.8731 | 0.020 | 0.000 | 0.000 | 0.999 | 196.8 | -0.6342 | 0.073 |
| C0_flat1_simultaneous | 25 | 0.04 | 3.1398 | 0.000 | 1.000 | 1.000 | 0.864 | 15095.9 |  |  |
| C1_seq_waves_flat1 | 25 | 0.04 | 3.1398 | 0.000 | 1.000 | 1.000 | 0.864 | 15095.9 | 0.0000 | 2.000 |
| C2_lock_principal_roll100pct | 25 | 0.04 | 2.1155 | 0.000 | 0.920 | 0.800 | 0.969 | 8395.3 | -1.0243 | 0.000 |
| C3_stop20_lock30 | 25 | 0.04 | 1.9583 | 0.000 | 0.840 | 0.760 | 0.977 | 10438.6 | -1.1815 | 0.000 |
| C5_wave1_only_flat1 | 25 | 0.04 | 1.5606 | 0.000 | 0.900 | 0.300 | 0.989 | 4627.5 | -1.5792 | 0.000 |
| C0_flat1_simultaneous | 50 | 0.00 | -5.2800 | 0.020 | 0.000 | 0.000 | 0.999 | 465.5 |  |  |
| C1_seq_waves_flat1 | 50 | 0.00 | -5.2800 | 0.020 | 0.000 | 0.000 | 0.999 | 465.5 | 0.0000 | 2.000 |
| C2_lock_principal_roll100pct | 50 | 0.00 | -5.1618 | 0.020 | 0.000 | 0.000 | 0.999 | 408.4 | 0.1183 | 0.800 |
| C3_stop20_lock30 | 50 | 0.00 | -5.1371 | 0.020 | 0.000 | 0.000 | 1.000 | 443.2 | 0.1429 | 0.793 |
| C5_wave1_only_flat1 | 50 | 0.00 | -4.7995 | 0.000 | 0.000 | 0.000 | 0.999 | 430.7 | 0.4805 | 0.293 |
| C0_flat1_simultaneous | 50 | 0.04 | 2.5103 | 0.000 | 1.000 | 0.920 | 0.645 | 15095.9 |  |  |
| C1_seq_waves_flat1 | 50 | 0.04 | 2.5103 | 0.000 | 1.000 | 0.920 | 0.645 | 15095.9 | 0.0000 | 2.000 |
| C2_lock_principal_roll100pct | 50 | 0.04 | 1.6055 | 0.000 | 0.940 | 0.060 | 0.900 | 8490.8 | -0.9048 | 0.000 |
| C3_stop20_lock30 | 50 | 0.04 | 2.4488 | 0.000 | 1.000 | 0.880 | 0.748 | 14350.6 | -0.0616 | 0.000 |
| C5_wave1_only_flat1 | 50 | 0.04 | 1.3331 | 0.000 | 0.940 | 0.000 | 0.793 | 4801.5 | -1.1772 | 0.000 |

## 3) Multiplicity / power

- Compact run (50 paths, reduced grid) — BH/Holm not formally applied. No controller-vs-C0 comparison on real edge_shift=0 shows a positive-EV improvement; observed differences are zero (C1==C0, no settlement gate) or negative/reduced-exposure tradeoffs.
- F3 n_days=19 (>=14, not TOO SHORT) but LOW power for P(10x)/MaxDD tail claims.

## 4) Verdict / limits

- **Feasibility (high):** W1->W2 actual settlement gating is 0/19. W1->W3 is duration-feasible on 14/19 but narrow/late and still negative ROI per $ risked (-4.94% W3).
- **Edge conservation (high):** On real edge_shift=0.0 (F3 real asks, F1F2 real-vig), no controller creates positive EV. C1 is identical to C0 when no gate blocks bets. C2/C3/C5 reduce exposure (fewer bets / stop rules) and can reduce ruin in some paths but do not flip EV; they also reduce upside (P(2x)/P(10x)) under synthetic +edge.
- **Positive-edge stress (+4% synthetic):** geometry-only. C0/C1 deploy more volume and win more when edge is artificially positive; risk governors trade upside for lower drawdown. NOT a real edge claim.
- **F1F2 waves are SYNTHETIC** (no tip timestamps) — mechanics sensitivity only.
- **No maker ROI claim. No synthetic-ask ROI claim. No live wiring.**

## Confidence

- Feasibility / settlement-overlap: **high** (direct timestamp arithmetic).
- Risk-shape comparisons on real edge_shift=0: **moderate** (compact bootstrap, short F3).
- Any positive-EV implication: **none**.
