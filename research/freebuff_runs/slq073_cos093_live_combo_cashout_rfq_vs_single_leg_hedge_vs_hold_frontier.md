# SLQ-073: Live Combo Cash-Out RFQ (CoS-093A/B) vs Opposite-Side Single-Leg Hedge vs Hold Frontier

**Verdict: H2_SINGLE_LEG_HEDGE_BEATS_H1_RFQ_ON_TIGHT_BOOKS; H1_ONLY_WHEN_R_GT_RSTAR_AND_SINGLE_LEG_ILLIQUID_OR_LOW_PREM** | EDGE=True (exit/hedge log-wealth edge, NOT betting-ROI edge) | confidence=high (exact fee/log-wealth algebra + real two-sided Kalshi asks on 18 ET dates / 171,953 combos; zero lookahead, CoS-093B vectorization 0/1500 mismatches); moderate (gt5c spread band, low-p longshot regime & h_exit>15% extrapolation; live RFQ cut sample n=5) | full F3 coverage gate=True

## 1. Strongest counterargument tested head-on

**Confirmed in direction, with a precise bankroll boundary and a p_rem caveat.** Linear EV is destroyed by cash-out at every r: excess EV vs H0 is -0.02472 $/contract at r=0.10 and -0.02472 at r=5.0 (h_exit=6%, tau=0.85); H2_Kelly excess EV is -0.00199 at r=0.10 and -0.01511 at r=5.0. Yet E[Δlog W] at r=0.10 is -0.00183 nats vs H0 (CI_gid=[-0.00255,-0.00107]) and flips to +0.16840 at r=5.0 (CI_gid=[+0.15429,+0.18253]). H2 single-leg Kelly hedge beats H1 on E[log W] at r=0.10 by +0.00178 nats and at r=5.0 by +0.02409 nats; worst-5% drawdown from decision-time W_t at r=1.0 is H0=-0.000W, H1=-0.016W, H2_Kelly=-0.002W (and from pre-ticket W_t+S: 0.482, 0.437, 0.442). Spread-band H2_Kelly minus H1 (r=1.0, h=6%): le2c: Δ=+0.01172 CI_gid=[+0.01034,+0.01305] n=125312 dates=18; 3to5c: Δ=+0.00285 CI_gid=[-0.00021,+0.00621] n=41991 dates=18; gt5c: Δ=-0.00280 CI_gid=[-0.01820,+0.01222] n=4650 dates=16. p_rem-stratified H2_Kelly minus H1 (r=1.0, h=6%): plt25: Δ=+0.00223 CI_gid=[+0.00062,+0.00388] n=89227; p25to50: Δ=+0.01537 CI_gid=[+0.01331,+0.01727] n=22266; p50to75: Δ=+0.02266 CI_gid=[+0.01981,+0.02564] n=16805; pge75: Δ=+0.01498 CI_gid=[+0.01092,+0.01912] n=43655. So H2 dominates H1 on tight books, but in the gt5c band (49% p_rem<0.25) a 6% proportional RFQ haircut on a longshot can be cheaper than a fixed >5c hedge spread — conditional, not unconditional dominance. Frozen CoS-093B at r=1.0, h=6%: ΔE[log W]=+0.00523 nats; H3 log-wealth oracle: +0.02253 nats.

## 2. Data, coverage & guardrails

- Full F3 coverage: quote_files=520, rows=3,012,304, unique_legs=66,491, ET dates=24 (2026-12-03..2026-12-26); results.jsonl rows=31,540, settled ET dates=24 (2026-12-02..2026-12-26); Dec valid settled ticker-sides=66,491 -> gate=True.
- Staggered-wave panel: n=171,953 K-leg combos, 18 ET dates (2026-12-03..2026-12-25), K={'2': 48987, '3': 45129, '4': 42016, '6': 35821}, real final-leg win rate=0.3887 vs mean real-vig fair=0.3876; spread bands={'le2c': 125312, '3to5c': 41991, 'gt5c': 4650}; pre-tip final legs=1.000; quote_age_min median=105.9.
- ET slate_date = game_start_utc -> America/New_York (zero raw UTC [:10] slicing); Nov 28-29, void/scalar, Out/DNP excluded; translated_main_fair rows used=0 (631,421 audited & excluded); real-vig F1/F2/F3 rows=250,264 (class-balanced panel, NOT used for unconditional hit-rate calibration; F3 realized settle rate 0.3887 vs mean real two-sided fair 0.3876).
- CoS-093A exact fee: `net=floor_to_centicent(C*g - 0.07*C*g*(1-g))` (3 live fills residual $0.000000); opposite-side NO taker fee per contract `ceil(0.07*q*(1-q)*100)/100`; CoS-093B vectorization audit: {'n_checked': 1500, 'mismatches': 0, 'r': 1.0, 'h_exit': 0.06}.
- Live vs pregame RFQ cut audit (real_kalshi_combos.jsonl): {'live': {'n': 5, 'q05': 0.5812, 'q25': 0.7015, 'median': 1.1006, 'q75': 1.6817, 'q95': 1.9185}, 'pregame': {'n': 60, 'q05': 0.9637, 'q25': 1.1821, 'median': 1.7606, 'q75': 3.2417, 'q95': 51.1537}}; prod_ask-linked RFQ fills in real_kalshi_combos.jsonl are sparse (n_live=5, n_pregame=60); live RFQ quote/fair ratios span 0.58-1.92, so h_exit grid {0,3,6,10,15%} is an optimistic (tight-haircut) grid relative to observed live RFQ dispersion; h_exit stress to 40% added.

## 3. Frontier: E[Δlog W]/ticket (nats) vs H0 hold

| r | H0 dlog | H1 tau=0.85 h=0% | H1 tau=0.85 h=6% | H1 tau=0.85 h=15% | H2 Kelly | H2 principal | H3 CoS-093B h=6% | H3 oracle h=6% |
|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 0.1 | +0.03704 | +0.03667 | +0.03522 | +0.03304 | +0.03700 | +0.03635 | +0.03704 | +0.03700 |
| 0.25 | +0.08673 | +0.08755 | +0.08416 | +0.07905 | +0.08763 | +0.08632 | +0.08673 | +0.08763 |
| 0.5 | +0.15759 | +0.16358 | +0.15744 | +0.14814 | +0.16303 | +0.16012 | +0.15759 | +0.16316 |
| 1.0 | +0.26941 | +0.29222 | +0.28181 | +0.26589 | +0.29097 | +0.28292 | +0.27463 | +0.29194 |
| 2.0 | +0.42700 | +0.49263 | +0.47635 | +0.45120 | +0.49103 | +0.47030 | +0.45160 | +0.49356 |
| 5.0 | +0.69640 | +0.89058 | +0.86480 | +0.82442 | +0.88889 | +0.83413 | +0.78388 | +0.89522 |

Paired game-cluster ΔE[log W] vs H0 (95% CI), H1 tau=0.85, H2 Kelly, H3:
| r | H1 h=6% Δ | H1 h=15% Δ | H2 Kelly Δ | H3 frozen h=6% Δ | H3 oracle h=6% Δ |
|---:|---:|---:|---:|---:|---:|
| 0.1 | -0.00183 [-0.00255,-0.00107] | -0.00400 [-0.00472,-0.00325] | -0.00005 [-0.00020,+0.00011] | +0.00000 [+0.00000,+0.00000] | -0.00005 [-0.00020,+0.00011] |
| 0.25 | -0.00257 [-0.00426,-0.00081] | -0.00768 [-0.00936,-0.00592] | +0.00090 [-0.00002,+0.00184] | +0.00000 [+0.00000,+0.00000] | +0.00090 [-0.00002,+0.00184] |
| 0.5 | -0.00015 [-0.00318,+0.00306] | -0.00945 [-0.01248,-0.00625] | +0.00543 [+0.00303,+0.00778] | +0.00000 [+0.00000,+0.00000] | +0.00557 [+0.00297,+0.00815] |
| 1.0 | +0.01240 [+0.00720,+0.01788] | -0.00351 [-0.00872,+0.00198] | +0.02157 [+0.01669,+0.02626] | +0.00523 [+0.00286,+0.00777] | +0.02253 [+0.01746,+0.02755] |
| 2.0 | +0.04935 [+0.04104,+0.05801] | +0.02420 [+0.01589,+0.03289] | +0.06404 [+0.05575,+0.07203] | +0.02461 [+0.01906,+0.03067] | +0.06656 [+0.05797,+0.07479] |
| 5.0 | +0.16840 [+0.15429,+0.18253] | +0.12802 [+0.11417,+0.14216] | +0.19249 [+0.17784,+0.20626] | +0.08747 [+0.07657,+0.09937] | +0.19882 [+0.18388,+0.21301] |

## 4. Closed-form & empirically verified critical thresholds

**(a) Minimum r*(p_rem, h_exit) where H1 cash-out beats H0 in E[log W]** (closed-form `log(1+n1*r)=p*log(1+r)`, n1 = exact CoS-093A net per contract):
| h_exit \ p_rem | 0.25 | 0.35 | 0.5 | 0.65 | 0.75 | 0.85 | 0.95 |
|---:|---:|---:|---:|---:|---:|---:|---:|
| 0% | 0.18 | 0.18 | 0.18 | 0.18 | 0.18 | 0.18 | 0.18 |
| 3% | 0.33 | 0.33 | 0.24 | 0.45 | 0.60 | 0.81 | 2.70 |
| 6% | 0.45 | 0.45 | 0.60 | 0.81 | 1.10 | 1.10 | 8.97 |
| 10% | 0.60 | 0.45 | 0.60 | 0.81 | 1.10 | 3.64 | 29.79 |
| 15% | 0.60 | 1.10 | 1.48 | 2.00 | 2.00 | 6.64 | 73.29 |

**(b) Maximum single-leg opposite-side spread s*(h_exit) [cents] where H2_Kelly beats H1** (calibrated p_rem, exact NO taker fee; solved at p_rem=0.65):
| h_exit \ r | 0.25 | 0.5 | 1.0 | 2.0 | 5.0 |
|---:|---:|---:|---:|---:|---:|
| 0% | 40.00c | 40.00c | 0.86c | 0.00c | 0.00c |
| 3% | 40.00c | 40.00c | 5.93c | 0.00c | 0.00c |
| 6% | 40.00c | 40.00c | 12.40c | 0.00c | 0.00c |
| 10% | 40.00c | 40.00c | 40.00c | 0.00c | 0.00c |
| 15% | 40.00c | 40.00c | 40.00c | 0.00c | 0.00c |

**(c) s*(h_exit, r, p_rem) [cents] at r=1.0 — shows why the >5c band is p-dependent:**
| h_exit \ p_rem | 0.25 | 0.35 | 0.5 | 0.65 | 0.75 | 0.85 |
|---:|---:|---:|---:|---:|---:|---:|
| 0% | 1.81c | 2.02c | 1.78c | 0.86c | 0.00c | 0.23c |
| 3% | 3.49c | 4.44c | 5.42c | 5.93c | 6.17c | 7.16c |
| 6% | 5.30c | 7.10c | 9.60c | 12.40c | 16.24c | 40.00c |
| 10% | 7.98c | 11.18c | 16.67c | 40.00c | 40.00c | 40.00c |
| 15% | 12.12c | 18.12c | 40.00c | 40.00c | 40.00c | 40.00c |

Empirical check by spread band (r=1.0, h_exit=6%): le2c: Δ=+0.01172 CI_gid=[+0.01034,+0.01305] n=125312 dates=18; 3to5c: Δ=+0.00285 CI_gid=[-0.00021,+0.00621] n=41991 dates=18; gt5c: Δ=-0.00280 CI_gid=[-0.01820,+0.01222] n=4650 dates=16.
Empirical check by p_rem band (r=1.0, h_exit=6%): plt25: Δ=+0.00223 CI_gid=[+0.00062,+0.00388] n=89227; p25to50: Δ=+0.01537 CI_gid=[+0.01331,+0.01727] n=22266; p50to75: Δ=+0.02266 CI_gid=[+0.01981,+0.02564] n=16805; pge75: Δ=+0.01498 CI_gid=[+0.01092,+0.01912] n=43655.

## 5. Statistical rigor & multiplicity

- Formal tests=474, BH q<=0.05=343, Holm q<=0.05=0, bootstrap B=2000 (paired game-cluster, ET-date-cluster, 5-day circular block for multi-slate wealth paths).
- Cells with n_dates<14 flagged TOO SHORT: 0.

## 6. Limitations & artifacts

- Live RFQ cash-out book is NOT observed on F3 single-leg snapshots: H1 prices the RFQ bid as p_rem*(1-h_exit) with exact CoS-093A fee over the h_exit grid; the live-vs-pregame cut audit in data/real_kalshi_combos.jsonl has only n=5 in-game prod_ask-linked fills (0.58-1.92 ratio), so h_exit<=15% is an optimistic tight-haircut assumption, not an empirical upper bound.
- Entry stake for the principal-lock arm uses pre-tip single-leg YES asks × xres039 native H(k) multiplier + exact ceil taker fee (proxy entry RFQ, documented; not a live combo fill).
- K-1 legs are required to be settled YES from real results.jsonl settlement timestamps; final legs are overwhelmingly pre-tip (later ET wave), so in-game live-book dynamics are not separately estimated.
- Fixed-fraction hedge arms (principal/25%/50%) are capped at NO-notional ell <= min(0.95, 0.90*((1-q)/k)) so YES-outcome wealth stays strictly positive; cap frequency is concentrated in high-q opposite-side asks.
- fs_parlay_legs.parquet is audited for real-vig provenance (consensus_main/book_contract only) but is class-balanced (hit_rate=0.5000), so F3 realized settle rate is used for calibration instead.
- CoS-093B frozen R3 is evaluated with p_rem_override = real-vig de-vigged two-sided ask midpoint; no live hit_prob model or volatile same-game correlation penalties beyond single-leg series token are present.
- Zero maker-priced ROI/EDGE claims: H1 is a taker sell into RFQ bid and H2 is a taker NO buy; FBQ-400 maker_fill_simulator.py / shadow_sim (<15 ET dates) is therefore not invoked and not required (shadow_sim remains strictly diagnostic-only).
- Research-only: zero live orders/RFQs, zero DB writes, zero git commits.
- Script: `research/freebuff_runs/slq073_cos093_live_combo_cashout_rfq_vs_single_leg_hedge_vs_hold_frontier.py`
- Metrics: `research/freebuff_runs/slq073_cos093_live_combo_cashout_rfq_vs_single_leg_hedge_vs_hold_frontier.json`
- Report: `research/freebuff_runs/slq073_cos093_live_combo_cashout_rfq_vs_single_leg_hedge_vs_hold_frontier.md`
