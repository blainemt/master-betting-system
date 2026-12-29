# SLQ-077: Multi-Stage Sequential Hedge & Cash-Out Policy for K-2 Remaining Legs

**Verdict: REGIME-DEPENDENT OPTIMAL EXIT; 2-STEP BELLMAN DP DOMINATES WAIT-FOR-K-1 ONLY IN STAGGERED WAVES AT HIGH CONCENTRATION (r>=2-5); SIMULTANEOUS-WAVE H2_SIM IS DOMINATED BY H1 CASH-OUT AT REALISTIC HAIRCUTS** | EDGE=True (conditional exit/hedge log-wealth improvement vs H0 under exact fees, NOT betting-ROI edge, NOT universal dominance) | confidence=high on Regime B H1-vs-H2_sim dominance (n=76,862, 18 ET dates); moderate on Regime A staggered Bellman frontier (n=17,289, 17 ET dates, realized leg K-1 win-rate 0.4006 vs mean p_A 0.3920); low on gt5c Regime A (12 dates TOO SHORT) and live RFQ fill pricing/unknown h_exit tail | full F3 coverage gate=True

## 1. Strongest counterargument tested head-on

**Counterargument:** hedging at K-2 pays taker fees + bid-ask spread twice (or an elevated RFQ haircut h_exit), destroying linear EV; waiting for K-1 and applying SLQ-073 H2_Kelly only at K-1 is better; in simultaneous waves two independent NO bets over-hedge (NO,NO) and cannot replicate a joint 2-leg hedge, leaving H0 or H1 superior unless r is extreme.

- **Linear EV claim: CONFIRMED.** At r=1.0, h_exit=6%, excess linear EV vs H0 hold is negative for every exit policy: Regime A H1=-0.02445, H2_wait1=-0.00430, H2_seq=-0.01313, H2_sim=-0.00863 $ per $1 payout; Regime B H1=-0.01558, H2_sim=-0.00821. H2_seq pays the extra leg-K-1 hedge and has more negative linear EV than H2_wait1 (-0.01313 vs -0.00430), exactly as the counterargument predicts.
- **But log-wealth verdict is NOT destroyed; it is regime- and r-conditional.** In Regime A, H2_seq beats H2_wait1 at r=5.0 ALL: delta=+0.01962 CI_gid=[+0.01137,+0.02814] p=0.0009 q_bh=0.0024 q_holm=0.4984; at r=2.0 delta=+0.00457 CI_gid=[-0.00091,+0.01012] (CI crosses 0, q_bh=0.2495); at r<=1.0 it is statistically indistinguishable and point estimate is slightly negative (r=1.0 delta=-0.00041 CI_gid=[-0.00339,+0.00263]) because realized leg K-1 hit rate 0.4006 exceeds mean p_A 0.3920 and DP A-hedge is calibrated to p_A. H2_seq also beats H2_sim across r (r=2.0 delta=+0.01639 CI_gid=[+0.00877,+0.02397]; r=5.0 delta=+0.05512 CI_gid=[+0.04183,+0.06821]).
- **Simultaneous-wave counterargument: CONFIRMED at realistic haircuts.** In Regime B, H1 cash-out beats H2_sim at h_exit=6% for r>=1 (BH-significant at r>=2; q_bh~0.05 at r=1 high-n cells): r=1.0 le2c delta(H2_sim-H1)=-0.00474 CI_gid=[-0.00786,-0.00154] q_bh=0.0577; r=2.0 delta=-0.02044 CI_gid=[-0.02514,-0.01564] q_bh=0.0002; r=5.0 delta=-0.08039 CI_gid=[-0.08828,-0.07235] q_bh=0.0002. It does NOT get rescued even at r=5.0 at h=6%; H2_sim overtakes H1 only in the stress h_exit grid (e.g., r=5 ALL H1 h=15%=0.37432, h=25%=0.34186, h=40%=0.28954 vs H2_sim=0.32184). H2_sim also creates true worst-5% drawdown (A r=5 cvar95=0.1431 W; B r=5 cvar95=0.1707 W, CIs exclude 0) whereas H1 has no negative tail (cvar95 negative = worst 5% still positive).
- **Cash-out vs hedging boundary is h_exit- and r-dependent.** At r=5.0 ALL, H2_seq beats H1 at h=15% (0.42228 vs 0.40087) but loses at h=6% (0.42228 vs 0.43018); in le2c at r=2.0 h=6% H2_seq beats H1 by +0.00585 ([+0.00239,+0.00928]). H1 vs H0 closed-form r* at h=6% is 0.31-1.44 depending on p_rem; at r>=2 H1 beats H0 significantly in both regimes.

## 2. Data, coverage & guardrails

- **Full F3 coverage gate=True**: quote_files=520, quote_rows=3012304, quote_unique_legs=66491, quote_unique_games=1094, quote_et_dates=24 (2026-12-03..2026-12-26); results.jsonl rows=31540, settled ET dates=24 (2026-12-02..2026-12-26); Dec valid settled ticker-sides=61904, valid tickers/legs=30952, dec_et_dates=20 (2026-12-03..2026-12-25). Gate requires >=15 ET dates & >=23k legs -> PASS.
- **ET slate_date**: strictly from `game_start_utc -> America/New_York`; zero raw UTC `[:10]` slicing. Excluded: Nov 28-29, Out/DNP, void/scalar legs. **translated_main_fair_used=0**; zero synthetic zero-vig rows; only real two-sided Kalshi asks/mids from `quote_time_log/log/*.parquet` joined to `forward_tracker/results.jsonl`.
- **Fees**: single-leg NO taker `ceil(0.07*q*(1-q)*100)/100`; CoS-093A RFQ exit `floor_to_centicent(C*g - 0.07*C*g*(1-g))`, g=p_A*p_B*(1-h_exit), h_exit in {0,6,10,15,25,40}%. **Zero maker-priced ROI/EDGE claims** (all actions are taker NO buys / taker RFQ sells); FBQ-400 maker_fill_simulator/shadow_sim not required/invoked, maker_claim_allowed=False.
- **No lookahead**: T_dec = max settlement of K-2 winning early legs; remaining-leg quotes use latest snapshot with snap <= T_dec, quote age <=180 min, pre-tip. Regime A continuation leg-B quote at t1 uses latest snapshot with snap <= settled_A (age <=180 min). H2_seq DP at t0 uses decision-time t0 leg-B quote (deployable, zero lookahead); realized leg-B H2_Kelly at t1 uses the t1 quote (median |p_B(t1)-p_B(t0)|=0.00500).
- **Inputs**: quote_time_log parquet (read-only), results.jsonl (read-only), real_kalshi_combos.jsonl audited read-only (SLQ-073 sparse live RFQ reference; no writes), SLQ-073 JSON reference (H2_Kelly/CoS-093A fee algebra). No SQLite/master.db/odds_hist.db touched; no recorders/live processes/ports touched; no bets/RFQ/API calls; no git commit/push.

## 3. K-2 panel & regimes

- Panel n=94151 tickets across n_days=18 ET dates (2026-12-03..2026-12-25). K distribution: {'3': 41674, '4': 30787, '6': 21690}. Regime A (staggered: leg K-1 settles BEFORE leg K tips) n=17289, dates=17; Regime B (overlapping waves: leg K-1 settles at/after leg K tips) n=76862, dates=18.
- Spread band = mean of the two remaining legs' decision-time bid-ask spreads: le2c<=2c, 3to5c=3-5c, gt5c>5c. Counts: {'le2c': 64765, '3to5c': 25241, 'gt5c': 4145}. Regime A gt5c has n=949, dates=12 -> flagged TOO SHORT (n_days<14); all other cells have 16-18 dates. too_short_cells=50.
- Calibration: joint win rate 0.15394 vs implied mean p_A*p_B 0.15162; leg K-1 hit 0.40059 vs mean p_A 0.39198; leg K hit 0.38556 vs mean p_B 0.38675; median quote ages (min) A=14.4, B=14.4, t1_B=15.0; pre-tip fraction at decision=1.0000. Joint outcomes: A YY=2963, YN=4972, NY=3466, NN=5888; B YY=11531, YN=18250, NY=18341, NN=28740.
- Sampling: seeded anchor sampling (B_PER_DATE=450 per date, up to 2 early-leg variants per K/leg pair, seed=7701); it is a real-quote panel, not a full enumeration. All quotes are real two-sided Kalshi quotes; both remaining legs pre-tip at T_dec; legs A and B are in different games; early K-2 legs are real settled YES legs from different games settled in [gs_A-300min, gs_A) with game start <= gs_A-45min.

## 4. Frontier: E[Delta log W] per ticket (nats) vs H0 hold

### Regime A (staggered waves; n=17,289, 17 dates) — ALL spreads
| r | H0 | H1 h=6% | H2_wait1 | H2_seq | H2_sim | H2_seq - wait1 (CI_gid, q_bh) | H2_seq - sim (CI_gid, q_bh) |
|---:|---:|---:|---:|---:|---:|---:|---:|
| 0.25 | +0.03824 | +0.03494 | +0.03897 | +0.03863 | +0.03819 | -0.00034 [-0.00066,-0.00002] q=0.043 | +0.00044 [-0.00088,+0.00172] q=0.541 |
| 0.5 | +0.06949 | +0.06685 | +0.07272 | +0.07188 | +0.07050 | -0.00084 [-0.00204,+0.00040] q=0.236 | +0.00138 [-0.00109,+0.00387] q=0.304 |
| 1.0 | +0.11879 | +0.12387 | +0.13035 | +0.12995 | +0.12534 | -0.00041 [-0.00339,+0.00263] q=0.867 | +0.00461 [+0.00005,+0.00911] q=0.061 |
| 2.0 | +0.18828 | +0.21949 | +0.22099 | +0.22556 | +0.20917 | +0.00457 [-0.00091,+0.01012] q=0.249 | +0.01639 [+0.00877,+0.02397] q=0.000 |
| 5.0 | +0.30707 | +0.43018 | +0.40266 | +0.42228 | +0.36716 | +0.01962 [+0.01137,+0.02814] q=0.002 | +0.05512 [+0.04183,+0.06821] q=0.000 |

### Regime B (overlapping/simultaneous waves; n=76,862, 18 dates) — ALL spreads
| r | H0 | H1 h=6% | H2_sim | H2_sim - H1 (CI_gid, q_bh) | H2_sim - H0 (CI_gid, q_bh) |
|---:|---:|---:|---:|---:|---:|
| 0.25 | +0.03348 | +0.03204 | +0.03351 | +0.00147 [+0.00020,+0.00276] q=0.192 | +0.00003 [-0.00023,+0.00028] q=0.864 |
| 0.5 | +0.06083 | +0.06141 | +0.06175 | +0.00034 [-0.00157,+0.00227] q=0.876 | +0.00092 [-0.00010,+0.00193] q=0.121 |
| 1.0 | +0.10399 | +0.11416 | +0.10946 | -0.00470 [-0.00751,-0.00188] q=0.051 | +0.00547 [+0.00312,+0.00784] q=0.001 |
| 2.0 | +0.16482 | +0.20327 | +0.18288 | -0.02039 [-0.02460,-0.01627] q=0.000 | +0.01806 [+0.01375,+0.02248] q=0.000 |
| 5.0 | +0.26880 | +0.40212 | +0.32184 | -0.08029 [-0.08736,-0.07331] q=0.000 | +0.05303 [+0.04501,+0.06128] q=0.000 |

### Band-stratified key contrasts at r=1,2,5, h_exit=6% (delta E[log W], game-cluster CI, BH q)
| Regime | Band | r | H1-H0 | H2_wait1-H1 | H2_seq-H1 | H2_sim-H1 | H2_seq-wait1 |
|---|---|---:|---:|---:|---:|---:|---:|
| A | le2c | 1.0 | +0.00876 [-0.00261,+0.02020] q=0.157 | +0.00567 [-0.00010,+0.01144] q=0.108 | +0.00555 [+0.00273,+0.00834] q=0.000 | -0.00077 [-0.00760,+0.00609] q=0.832 | -0.00012 [-0.00389,+0.00368] q=0.964 |
| A | le2c | 2.0 | +0.03756 [+0.01940,+0.05565] q=0.000 | +0.00045 [-0.00889,+0.00986] q=0.954 | +0.00585 [+0.00239,+0.00928] q=0.001 | -0.01383 [-0.02417,-0.00360] q=0.017 | +0.00540 [-0.00153,+0.01258] q=0.161 |
| A | le2c | 5.0 | +0.13523 [+0.10584,+0.16491] q=0.000 | -0.02991 [-0.04638,-0.01329] q=0.003 | -0.00783 [-0.01585,+0.00026] q=0.066 | -0.06859 [-0.08520,-0.05169] q=0.000 | +0.02208 [+0.01168,+0.03313] q=0.000 |
| A | 3to5c | 1.0 | -0.01086 [-0.02620,+0.00413] q=0.387 | +0.01191 [+0.00333,+0.02056] q=0.158 | +0.00981 [+0.00420,+0.01581] q=0.039 | +0.01156 [+0.00027,+0.02408] q=0.153 | -0.00210 [-0.00650,+0.00240] q=0.563 |
| A | 3to5c | 2.0 | +0.00316 [-0.02114,+0.02713] q=0.872 | +0.01005 [-0.00328,+0.02322] q=0.441 | +0.01066 [+0.00373,+0.01833] q=0.124 | +0.00705 [-0.01040,+0.02628] q=0.615 | +0.00061 [-0.00734,+0.00901] q=0.935 |
| A | 3to5c | 5.0 | +0.06926 [+0.02921,+0.10867] q=0.030 | -0.01049 [-0.03319,+0.01156] q=0.609 | +0.00144 [-0.01189,+0.01535] q=0.935 | -0.03053 [-0.05923,+0.00126] q=0.147 | +0.01193 [+0.00061,+0.02482] q=0.250 |
| A | gt5c | 1.0 | +0.03926 [+0.01155,+0.06568] q=0.202 | -0.01055 [-0.02964,+0.00857] q=0.615 | -0.00612 [-0.02232,+0.01026] q=0.739 | -0.02141 [-0.04126,+0.00033] q=0.361 | +0.00442 [+0.00011,+0.00896] q=0.179 |
| A | gt5c | 2.0 | +0.09277 [+0.04855,+0.13445] q=0.114 | -0.02821 [-0.05980,+0.00271] q=0.466 | -0.01409 [-0.03768,+0.00946] q=0.607 | -0.05369 [-0.08422,-0.01994] q=0.186 | +0.01412 [+0.00292,+0.02593] q=0.173 |
| A | gt5c | 5.0 | +0.24216 [+0.16969,+0.31054] q=0.042 | -0.08301 [-0.13865,-0.02627] q=0.322 | -0.05522 [-0.09190,-0.01605] q=0.293 | -0.15640 [-0.20406,-0.10107] q=0.056 | +0.02779 [+0.00598,+0.05058] q=0.373 |
| B | le2c | 1.0 | +0.01034 [+0.00522,+0.01527] q=0.019 | - | - | -0.00474 [-0.00786,-0.00154] q=0.058 | - |
| B | le2c | 2.0 | +0.03930 [+0.03115,+0.04723] q=0.000 | - | - | -0.02044 [-0.02514,-0.01564] q=0.000 | - |
| B | le2c | 5.0 | +0.13660 [+0.12291,+0.14977] q=0.000 | - | - | -0.08039 [-0.08828,-0.07235] q=0.000 | - |
| B | 3to5c | 1.0 | +0.00691 [+0.00031,+0.01382] q=0.228 | - | - | -0.00212 [-0.00655,+0.00237] q=0.607 | - |
| B | 3to5c | 2.0 | +0.03047 [+0.01986,+0.04168] q=0.000 | - | - | -0.01530 [-0.02169,-0.00882] q=0.008 | - |
| B | 3to5c | 5.0 | +0.11206 [+0.09408,+0.13088] q=0.000 | - | - | -0.06864 [-0.07960,-0.05754] q=0.000 | - |
| B | gt5c | 1.0 | +0.02817 [+0.00981,+0.04659] q=0.192 | - | - | -0.02048 [-0.03524,-0.00617] q=0.295 | - |
| B | gt5c | 2.0 | +0.07553 [+0.04645,+0.10482] q=0.042 | - | - | -0.05223 [-0.07478,-0.03012] q=0.147 | - |
| B | gt5c | 5.0 | +0.21540 [+0.16756,+0.26309] q=0.000 | - | - | -0.15334 [-0.18857,-0.11622] q=0.000 | - |

### h_exit sensitivity at r=1,2,5 ALL (E[Delta log W])
| Regime | r | H0 | H2_wait1 | H2_seq | H2_sim | H1 h=0% | H1 h=6% | H1 h=10% | H1 h=15% | H1 h=25% | H1 h=40% |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| A | 1.0 | +0.11879 | +0.13035 | +0.12995 | +0.12534 | +0.13082 | +0.12387 | +0.11919 | +0.11328 | +0.10124 | +0.08264 |
| A | 2.0 | +0.18828 | +0.22099 | +0.22556 | +0.20917 | +0.23070 | +0.21949 | +0.21189 | +0.20223 | +0.18238 | +0.15112 |
| A | 5.0 | +0.30707 | +0.40266 | +0.42228 | +0.36716 | +0.44899 | +0.43018 | +0.41733 | +0.40087 | +0.36660 | +0.31119 |
| B | 1.0 | +0.10399 | - | - | +0.10946 | +0.12059 | +0.11416 | +0.10982 | +0.10434 | +0.09321 | +0.07602 |
| B | 2.0 | +0.16482 | - | - | +0.18288 | +0.21375 | +0.20327 | +0.19616 | +0.18714 | +0.16863 | +0.13953 |
| B | 5.0 | +0.26880 | - | - | +0.32184 | +0.42000 | +0.40212 | +0.38992 | +0.37432 | +0.34186 | +0.28954 |

## 5. Exact closed-form & empirical thresholds

**(a) H1 cash-out vs H0 hold: minimum r*(p_rem, h_exit)** solves `log(1 + n1*r) = p_rem*log(1+r)` where `p_rem = p_{K-1}*p_K` and `n1 = exact_net_frac(p_rem*(1-h_exit))` (depends only on product p_A*p_B):
| h_exit \ p_rem | 0.15 | 0.25 | 0.35 | 0.50 | 0.65 | 0.75 | 0.85 |
|---:|---:|---:|---:|---:|---:|---:|---:|
| 0.0 | 0.153 | 0.1523 | 0.1515 | 0.1503 | 0.1492 | 0.1485 | 0.1478 |
| 0.06 | 0.3282 | 0.3529 | 0.386 | 0.4632 | 0.6157 | 0.8372 | 1.4413 |
| 0.1 | 0.4637 | 0.5099 | 0.5721 | 0.7193 | 1.0197 | 1.4794 | 2.8632 |
| 0.15 | 0.659 | 0.7382 | 0.8461 | 1.1072 | 1.6644 | 2.5749 | 5.6806 |
| 0.25 | 1.1622 | 1.3367 | 1.5806 | 2.1994 | 3.6492 | 6.3659 | 18.4293 |
| 0.4 | 2.376 | 2.824 | 3.4777 | 5.2754 | 10.2017 | 21.8189 | 104.2899 |

**(b) Maximum symmetric both-leg spread s* (cents) where H2 policy >= H1, h_exit=6%** (symmetric p_A=p_B=p, same quote t0=t1; capped at min(40c, 2*min(p,1-p)-1c)). Values 40.0 or the cap mean the policy beats H1 across the full tested spread range (often because H1 itself is below H0 at low r); read s* only where H1 actually beats H0.
| Policy | r | p=0.25 | p=0.35 | p=0.50 | p=0.65 | p=0.75 | p=0.85 |
|---|---:|---:|---:|---:|---:|---:|---:|
| H2_WAIT1 | 0.25 | 40.0 | 40.0 | 40.0 | 40.0 | 40.0 | 29.0 |
| H2_WAIT1 | 0.5 | 4.152 | 4.838 | 5.615 | 7.353 | 40.0 | 29.0 |
| H2_WAIT1 | 1.0 | 1.499 | 0.59 | 0.0 | 0.0 | 0.455 | 4.64 |
| H2_WAIT1 | 2.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 |
| H2_WAIT1 | 5.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 |
| H2_SEQ | 0.25 | 40.0 | 40.0 | 40.0 | 40.0 | 40.0 | 29.0 |
| H2_SEQ | 0.5 | 4.152 | 4.838 | 5.656 | 7.428 | 40.0 | 29.0 |
| H2_SEQ | 1.0 | 1.778 | 2.503 | 3.707 | 4.728 | 5.401 | 7.002 |
| H2_SEQ | 2.0 | 1.091 | 2.007 | 3.226 | 4.131 | 4.577 | 5.178 |
| H2_SEQ | 5.0 | 0.823 | 1.781 | 2.863 | 3.846 | 4.211 | 4.552 |
| H2_SIM | 0.25 | 40.0 | 40.0 | 40.0 | 40.0 | 40.0 | 29.0 |
| H2_SIM | 0.5 | 0.0 | 0.0 | 0.0 | 2.635 | 40.0 | 29.0 |
| H2_SIM | 1.0 | 0.0 | 0.0 | 0.0 | 0.0 | 2.174 | 4.983 |
| H2_SIM | 2.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.914 | 4.535 |
| H2_SIM | 5.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.015 | 4.463 |

Additional threshold tables are in JSON: `s_star_vs_h1_cents_symmetric` across all h_exit/r/p/policies; `r_star_h1_vs_h0_by_pApB_h` across p_A,p_B grid; `s_star_seq_vs_wait1_cents_symmetric_h006`; and `empirical_r_crossings` (linear interpolation of panel mean delta E[log W] across the r grid per regime/band/contrast).

## 6. Statistical rigor & multiplicity

- Paired bootstrap B=5000 over 645 game-B clusters (final leg K game_key), 18 ET-date clusters, plus 5-day circular block bootstrap; 95% CIs stored for game-cluster (`ci_gid`), ET-date (`ci_date`), and 5-day block (`ci_block5d`). Excess linear EV CIs and worst-5% drawdown CIs (game/date/block for ALL-band frontier cells at h_exit=6%) are stored per cell.
- Formal tests=860 across full grid (policies × r × spread bands × h_exit, Regimes A/B); BH q<=0.05: 445; Holm q<=0.05: 0; cells=360; TOO SHORT cells (n_days<14)=50. Significant-BH breakdown: {'SEQ_VS_WAIT1': 4, 'H2_VS_H1': 267, 'H1_VS_H0': 124, 'H2_VS_H0': 39, 'SEQ_VS_SIM': 7, 'WAIT1_VS_SIM': 4}.
- p_two_sided uses combined game+ET-date+5d-block bootstrap draws (conservative vs game-only CI); Holm remains 0 after 860 tests, so no single cell survives family-wise Holm; BH-positive cells identify robust directional evidence. Worst-5% drawdown CVaR convention: `cvar95 = -mean(worst 5% of relative change (W_final-W_t)/W_t)`; negative cvar means even the worst 5% still gains vs W_t.

## 7. Policy map & decision rules (blunt, conditional)

- **Regime A (staggered waves):** H2_wait1 is the best simple policy at low concentration and tight/medium books (r=0.25-1.0; e.g., r=1.0 ALL H2_wait1=+0.13035 vs H1=+0.12387 vs H2_seq=+0.12995 vs H2_sim=+0.12534 vs H0=+0.11879). H2_seq (exact 2-step Bellman DP) is the best hedge policy at high concentration (r=2.0 ALL +0.00457 over wait1 point but CI crosses 0; r=5.0 +0.01962 CI [+0.01137,+0.02814], q_bh=0.0024), but at very high r H1 cash-out beats H2_seq at h_exit=6% (r=5.0 H1=+0.43018 vs H2_seq=+0.42228) because the 6% RFQ haircut is cheaper than paying two spreads; H1's advantage reverses at h_exit>=15% (H1=+0.40087 vs H2_seq=+0.42228 at r=5.0). H2_sim is dominated by H2_seq and H2_wait1 across r/bands in Regime A; in wide gt5c books (12 dates TOO SHORT) H1 wins across r at h=6%.
- **Regime B (simultaneous waves):** H2_wait1/H2_seq are not executable (leg K is already in-play/unresolved with no in-game quote when leg K-1 settles; F3 has zero in-game snapshots). H1 cash-out is the dominant exit at h_exit=6-10% for r>=2 (BH-significant) and directionally at r=1 (CI excludes 0 in ALL/le2c, q_bh~0.05-0.06); H2_sim beats H0 only modestly at r>=1 but loses to H1 at realistic haircuts. H2_sim becomes preferred only at high haircuts (h_exit>=~15-25% depending r), which is a stress region not observed in live RFQ cuts.
- **gt5c / wide spreads:** H1 cash-out wins at h_exit=6%; at h_exit>=15-25% sequential hedging overtakes in Regime A. In Regime B wide spreads still favor H1 at realistic haircuts.
- **Bottom line:** the answer to 'does 2-step Bellman DP dominate wait-for-K-1, simultaneous, H1, H0?' is **conditional NO**: it dominates H2_sim in Regime A and H2_wait1 only at r>=2-5 (statistically detectable at r=5, BH-significant, not Holm), but loses to H1 at typical h_exit=6% at r=5 and is indistinguishable/slightly worse than wait1 at r<=1; it never applies in Regime B, where H1 dominates H2_sim at realistic haircuts. Linear EV is always hurt by K-2 hedging; the log-wealth case is risk-management, not positive-EV alpha.

## 8. Limitations & artifacts

- Live RFQ cash-out book is not observed on F3 snapshots: H1 prices RFQ bid as `p_A*p_B*(1-h_exit)` with exact CoS-093A fee over h_exit grid; live-vs-pregame cut audit from SLQ-073 has only n=5 in-game prod_ask-linked fills (ratios 0.58-1.92), so h_exit<=15% is optimistic and h_exit=25-40% is a stress region. The exact h_exit at which H1 vs hedge flips is therefore uncertain (moderate/low confidence).
- Regime A leg K-1 realized win rate 0.4006 exceeds mean real-vig p_A 0.3920; the DP A-hedge uses p_fair, so realized H2_seq is slightly worse than wait1 at low r despite positive ex-ante DP value. This calibration gap is small (~0.9pp) but decisive at low r where ex-ante gains are tiny.
- Game-cluster bootstrap resamples final-leg-K game (645 clusters) as in SLQ-073; shared leg K-1 game correlation across combos is not captured by this cluster, so game-cluster CIs for Regime A may be somewhat optimistic. ET-date and 5-day block CIs are also reported (wide, 18 dates).
- Panel is a seeded sample of real two-sided quotes (94,151 tickets, 18 ET dates); early legs are represented by one winning leg per game and remaining legs are sampled anchors; not a full enumeration of all combos. gt5c Regime A has only 12 dates (TOO SHORT).
- H2_sim uses real-vig p_A*p_B independence for the 4-state optimizer; if remaining legs are correlated (same-game excluded but cross-game correlation/minor same-sport correlation) optimal hedge sizes shift. Same-game remaining legs were excluded.
- No maker-priced ROI/EDGE claims; all policies are taker executions; FBQ-400 maker_fill_simulator/shadow_sim not invoked. No live orders/RFQs/API calls; no SQLite writes; no git commit/push; research-only outputs under research/freebuff_runs/.
- Artifacts: script=`research/freebuff_runs/slq077_slq073_k_minus_2_two_remaining_legs_sequential_dp_hedge_vs_cashout_frontier.py`; report=`..._frontier.md`; metrics=`..._frontier.json`. Intermediate panel parquet is removed per disk hygiene; script rebuilds it from read-only inputs if cache is absent.

---
Confidence levels: HIGH on exact fee/log-wealth algebra, Regime B H1-vs-H2_sim dominance at realistic h_exit (large n; BH-significant at r>=2, consistent direction at r=1 and across tight bands), and zero-maker-claim guardrails; MODERATE on Regime A sequential-DP frontier (17,289 combos/17 dates, A-leg calibration gap, cluster definition), h_exit boundary location, and s*/r* thresholds as symmetric-spread benchmarks; LOW on A gt5c (12 dates TOO SHORT) and h_exit=25-40% stress region; UNKNOWN on live RFQ fill pricing and in-game quotes for Regime B sequential hedging.
