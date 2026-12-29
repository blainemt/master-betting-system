# FBQ-523: NFL High-Total Dome Shootout Copula vs Kalshi RFQ Tax

**Generated:** 2026-12-25T09:23:43Z | **Verdict: NO EDGE** (EDGE=False, DEPLOYABLE_FIX=False)

## Data audits and guardrails
- `odds_hist.db` (read-only URI) NFL prop markets: [{'market': 'player_reception_yds', 'rows': 63984}, {'market': 'player_receptions', 'rows': 57351}, {'market': 'player_rush_yds', 'rows': 23357}]; TD/ATTD rows: 0.
- `fs_parlay_legs.parquet`: NFL rows=82076, price_sources={'book_contract': 82076}, markets={'player_reception_yds': 42290, 'player_rush_yds': 20210, 'player_receptions': 19576}, translated_main_fair NFL rows=0 (rows used=0).
- Historical real-vig main-line panel: WR rows=6767 (dome-high=384), RB rows=3222 (dome-high=187), dome-high games=32, ATTD join coverage=1.000.
- Guardrails: no `translated_main_fair` rows; real-vig `market_p` / real Kalshi asks only; exact ceil taker fee 0.07; spread<=0.05; DNP excluded; ET `America/New_York` slate dates; Nov 28-29 excluded; zero live wiring.

## Methods
- Expanding walk-forward: F1 train 2023 -> test 2024; F2 train 2023-2024 -> test 2025; zero `gid` overlap and chronological date order asserted.
- B1_market_close: de-vigged closing `market_p` for WR/RB YES legs; game-total alt-OVER (+3.0) baseline from train-fold empirical integer residual PMF anchored to closing `total_line` and calibrated to de-vigged closing main over odds.
- Copulas (independence, Gaussian, Student-t, Gumbel) fit by fold-train composite pairwise likelihood on dome high-total stacks; compared against B1_market_close with B=2000 gid- and ET-date-clustered bootstrap; BH and Holm multiplicity across all formal tests.
- Marginally recalibrated t2735u models use strictly prior-5 DuckDB/PBP team features (pace, pass rate, offensive TDs, two-point rate, QB rush-TD cannibal share, defensive yards/TDs allowed) plus interactions.

## Historical walk-forward stack results (OOS)
### F1
| Family | n_test | event_rate | baseline | variant | delta_Brier | delta_LogLoss |
|---|---:|---:|---|---|---:|---:|
| S_WR1_TOTAL | 22 | 0.091 | B1_market_close | T2735U_INDEP | -0.0028 | -0.0139 |
| S_WR1_TOTAL | 22 | 0.091 | B1_market_close | MKT_GAUSS | -0.0111 | -0.0394 |
| S_WR1_TOTAL | 22 | 0.091 | B1_market_close | T2735U_GAUSS | -0.0124 | -0.0523 |
| S_WR1_TOTAL | 22 | 0.091 | B1_market_close | MKT_STUDENT_T | -0.0111 | -0.0395 |
| S_WR1_TOTAL | 22 | 0.091 | B1_market_close | T2735U_STUDENT_T | -0.0124 | -0.0519 |
| S_WR1_TOTAL | 22 | 0.091 | B1_market_close | MKT_GUMBEL | 0.0001 | 0.0002 |
| S_WR1_TOTAL | 22 | 0.091 | B1_market_close | T2735U_GUMBEL | -0.0027 | -0.0137 |
| S_WRALL_TOTAL | 127 | 0.094 | B1_market_close | T2735U_INDEP | -0.0010 | -0.0067 |
| S_WRALL_TOTAL | 127 | 0.094 | B1_market_close | MKT_GAUSS | -0.0023 | -0.0074 |
| S_WRALL_TOTAL | 127 | 0.094 | B1_market_close | T2735U_GAUSS | -0.0029 | -0.0129 |
| S_WRALL_TOTAL | 127 | 0.094 | B1_market_close | MKT_STUDENT_T | -0.0024 | -0.0075 |
| S_WRALL_TOTAL | 127 | 0.094 | B1_market_close | T2735U_STUDENT_T | -0.0030 | -0.0130 |
| S_WRALL_TOTAL | 127 | 0.094 | B1_market_close | MKT_GUMBEL | 0.0001 | 0.0002 |
| S_WRALL_TOTAL | 127 | 0.094 | B1_market_close | T2735U_GUMBEL | -0.0010 | -0.0065 |
| S_RBALL_TOTAL | 63 | 0.206 | B1_market_close | T2735U_INDEP | 0.0100 | 0.0342 |
| S_RBALL_TOTAL | 63 | 0.206 | B1_market_close | MKT_GAUSS | -0.0002 | -0.0004 |
| S_RBALL_TOTAL | 63 | 0.206 | B1_market_close | T2735U_GAUSS | 0.0096 | 0.0318 |
| S_RBALL_TOTAL | 63 | 0.206 | B1_market_close | MKT_STUDENT_T | -0.0002 | -0.0003 |
| S_RBALL_TOTAL | 63 | 0.206 | B1_market_close | T2735U_STUDENT_T | 0.0091 | 0.0303 |
| S_RBALL_TOTAL | 63 | 0.206 | B1_market_close | MKT_GUMBEL | -0.0002 | -0.0004 |
| S_RBALL_TOTAL | 63 | 0.206 | B1_market_close | T2735U_GUMBEL | 0.0094 | 0.0312 |
| S_RB1_WR1_TOTAL | 22 | 0.045 | B1_market_close | T2735U_INDEP | 0.0016 | 0.0044 |
| S_RB1_WR1_TOTAL | 22 | 0.045 | B1_market_close | MKT_GAUSS | 0.0046 | 0.0223 |
| S_RB1_WR1_TOTAL | 22 | 0.045 | B1_market_close | T2735U_GAUSS | 0.0063 | 0.0259 |
| S_RB1_WR1_TOTAL | 22 | 0.045 | B1_market_close | MKT_STUDENT_T | 0.0046 | 0.0223 |
| S_RB1_WR1_TOTAL | 22 | 0.045 | B1_market_close | T2735U_STUDENT_T | 0.0060 | 0.0245 |
| S_RB1_WR1_TOTAL | 22 | 0.045 | B1_market_close | MKT_GUMBEL | 0.0056 | 0.0264 |
| S_RB1_WR1_TOTAL | 22 | 0.045 | B1_market_close | T2735U_GUMBEL | 0.0069 | 0.0288 |
| S_RB1_ATTD_WR1_TOTAL | 22 | 0.045 | independence_model | T2735U_INDEP | 0.0000 | 0.0000 |
| S_RB1_ATTD_WR1_TOTAL | 22 | 0.045 | independence_model | MKT_GAUSS | 0.0041 | 0.0266 |
| S_RB1_ATTD_WR1_TOTAL | 22 | 0.045 | independence_model | T2735U_GAUSS | 0.0119 | 0.0552 |
| S_RB1_ATTD_WR1_TOTAL | 22 | 0.045 | independence_model | MKT_STUDENT_T | 0.0040 | 0.0257 |
| S_RB1_ATTD_WR1_TOTAL | 22 | 0.045 | independence_model | T2735U_STUDENT_T | 0.0110 | 0.0522 |
| S_RB1_ATTD_WR1_TOTAL | 22 | 0.045 | independence_model | MKT_GUMBEL | 0.0065 | 0.0381 |
| S_RB1_ATTD_WR1_TOTAL | 22 | 0.045 | independence_model | T2735U_GUMBEL | 0.0147 | 0.0667 |
| S_WR1_ATTD_RB1_TOTAL | 22 | 0.227 | independence_model | T2735U_INDEP | 0.0000 | 0.0000 |
| S_WR1_ATTD_RB1_TOTAL | 22 | 0.227 | independence_model | MKT_GAUSS | -0.0064 | -0.0551 |
| S_WR1_ATTD_RB1_TOTAL | 22 | 0.227 | independence_model | T2735U_GAUSS | -0.0098 | -0.0727 |
| S_WR1_ATTD_RB1_TOTAL | 22 | 0.227 | independence_model | MKT_STUDENT_T | -0.0065 | -0.0554 |
| S_WR1_ATTD_RB1_TOTAL | 22 | 0.227 | independence_model | T2735U_STUDENT_T | -0.0099 | -0.0734 |
| S_WR1_ATTD_RB1_TOTAL | 22 | 0.227 | independence_model | MKT_GUMBEL | -0.0080 | -0.0648 |
| S_WR1_ATTD_RB1_TOTAL | 22 | 0.227 | independence_model | T2735U_GUMBEL | -0.0112 | -0.0811 |

### F2
| Family | n_test | event_rate | baseline | variant | delta_Brier | delta_LogLoss |
|---|---:|---:|---|---|---:|---:|
| S_WR1_TOTAL | 34 | 0.265 | B1_market_close | T2735U_INDEP | -0.0038 | -0.0089 |
| S_WR1_TOTAL | 34 | 0.265 | B1_market_close | MKT_GAUSS | 0.0144 | 0.0527 |
| S_WR1_TOTAL | 34 | 0.265 | B1_market_close | T2735U_GAUSS | 0.0105 | 0.0436 |
| S_WR1_TOTAL | 34 | 0.265 | B1_market_close | MKT_STUDENT_T | 0.0144 | 0.0527 |
| S_WR1_TOTAL | 34 | 0.265 | B1_market_close | T2735U_STUDENT_T | 0.0105 | 0.0435 |
| S_WR1_TOTAL | 34 | 0.265 | B1_market_close | MKT_GUMBEL | -0.0000 | -0.0001 |
| S_WR1_TOTAL | 34 | 0.265 | B1_market_close | T2735U_GUMBEL | -0.0038 | -0.0090 |
| S_WRALL_TOTAL | 210 | 0.271 | B1_market_close | T2735U_INDEP | -0.0005 | 0.0007 |
| S_WRALL_TOTAL | 210 | 0.271 | B1_market_close | MKT_GAUSS | 0.0063 | 0.0208 |
| S_WRALL_TOTAL | 210 | 0.271 | B1_market_close | T2735U_GAUSS | 0.0061 | 0.0241 |
| S_WRALL_TOTAL | 210 | 0.271 | B1_market_close | MKT_STUDENT_T | 0.0063 | 0.0208 |
| S_WRALL_TOTAL | 210 | 0.271 | B1_market_close | T2735U_STUDENT_T | 0.0061 | 0.0240 |
| S_WRALL_TOTAL | 210 | 0.271 | B1_market_close | MKT_GUMBEL | -0.0000 | -0.0001 |
| S_WRALL_TOTAL | 210 | 0.271 | B1_market_close | T2735U_GUMBEL | -0.0006 | 0.0006 |
| S_RBALL_TOTAL | 104 | 0.250 | B1_market_close | T2735U_INDEP | -0.0041 | -0.0102 |
| S_RBALL_TOTAL | 104 | 0.250 | B1_market_close | MKT_GAUSS | -0.0020 | -0.0061 |
| S_RBALL_TOTAL | 104 | 0.250 | B1_market_close | T2735U_GAUSS | -0.0065 | -0.0166 |
| S_RBALL_TOTAL | 104 | 0.250 | B1_market_close | MKT_STUDENT_T | -0.0020 | -0.0061 |
| S_RBALL_TOTAL | 104 | 0.250 | B1_market_close | T2735U_STUDENT_T | -0.0065 | -0.0166 |
| S_RBALL_TOTAL | 104 | 0.250 | B1_market_close | MKT_GUMBEL | -0.0021 | -0.0062 |
| S_RBALL_TOTAL | 104 | 0.250 | B1_market_close | T2735U_GUMBEL | -0.0063 | -0.0163 |
| S_RB1_WR1_TOTAL | 33 | 0.152 | B1_market_close | T2735U_INDEP | -0.0044 | -0.0186 |
| S_RB1_WR1_TOTAL | 33 | 0.152 | B1_market_close | MKT_GAUSS | 0.0016 | 0.0090 |
| S_RB1_WR1_TOTAL | 33 | 0.152 | B1_market_close | T2735U_GAUSS | -0.0030 | -0.0125 |
| S_RB1_WR1_TOTAL | 33 | 0.152 | B1_market_close | MKT_STUDENT_T | 0.0016 | 0.0090 |
| S_RB1_WR1_TOTAL | 33 | 0.152 | B1_market_close | T2735U_STUDENT_T | -0.0030 | -0.0126 |
| S_RB1_WR1_TOTAL | 33 | 0.152 | B1_market_close | MKT_GUMBEL | -0.0001 | -0.0003 |
| S_RB1_WR1_TOTAL | 33 | 0.152 | B1_market_close | T2735U_GUMBEL | -0.0045 | -0.0188 |
| S_RB1_ATTD_WR1_TOTAL | 33 | 0.152 | independence_model | T2735U_INDEP | 0.0000 | 0.0000 |
| S_RB1_ATTD_WR1_TOTAL | 33 | 0.152 | independence_model | MKT_GAUSS | 0.0152 | 0.0864 |
| S_RB1_ATTD_WR1_TOTAL | 33 | 0.152 | independence_model | T2735U_GAUSS | 0.0011 | 0.0055 |
| S_RB1_ATTD_WR1_TOTAL | 33 | 0.152 | independence_model | MKT_STUDENT_T | 0.0154 | 0.0878 |
| S_RB1_ATTD_WR1_TOTAL | 33 | 0.152 | independence_model | T2735U_STUDENT_T | 0.0014 | 0.0068 |
| S_RB1_ATTD_WR1_TOTAL | 33 | 0.152 | independence_model | MKT_GUMBEL | 0.0135 | 0.0695 |
| S_RB1_ATTD_WR1_TOTAL | 33 | 0.152 | independence_model | T2735U_GUMBEL | -0.0000 | -0.0002 |
| S_WR1_ATTD_RB1_TOTAL | 33 | 0.212 | independence_model | T2735U_INDEP | 0.0000 | 0.0000 |
| S_WR1_ATTD_RB1_TOTAL | 33 | 0.212 | independence_model | MKT_GAUSS | 0.0019 | 0.0003 |
| S_WR1_ATTD_RB1_TOTAL | 33 | 0.212 | independence_model | T2735U_GAUSS | -0.0101 | -0.0480 |
| S_WR1_ATTD_RB1_TOTAL | 33 | 0.212 | independence_model | MKT_STUDENT_T | 0.0020 | 0.0004 |
| S_WR1_ATTD_RB1_TOTAL | 33 | 0.212 | independence_model | T2735U_STUDENT_T | -0.0101 | -0.0478 |
| S_WR1_ATTD_RB1_TOTAL | 33 | 0.212 | independence_model | MKT_GUMBEL | 0.0003 | -0.0082 |
| S_WR1_ATTD_RB1_TOTAL | 33 | 0.212 | independence_model | T2735U_GUMBEL | -0.0102 | -0.0490 |

### Multiplicity and passing cells
- Formal tests: 204 (historical=112, creative=30, F3 ROI=6); min BH q=0.7311, min Holm q=1.0000.
- Historical matched F1+F2 B1-beating cells (CI + BH q<=0.05): 0.
- Creative t2735u univariate passing tests: 0.

## H29 RFQ tax diagnostics (historical, diagnostic)
| Cell | n | selected | ROI_sel | ci_gid | ci_date |
|---|---:|---:|---:|---|---|
| S_RBALL_TOTAL|F2|MKT_GUMBEL | 104 | 104 | 0.0332 | [-0.51387694437123, 0.5983946533162795] | [-0.5521767795607898, 0.5936455526035249] |
| S_RBALL_TOTAL|F2|MKT_STUDENT_T | 104 | 104 | 0.0332 | [-0.5235025382605621, 0.5871013336777924] | [-0.5631815830891874, 0.5697285984711868] |
| S_RBALL_TOTAL|F2|T2735U_GAUSS | 104 | 46 | 0.1821 | [-0.6281039760079827, 1.03672817124841] | [-0.5840474926870013, 0.8451584531007424] |
| S_RBALL_TOTAL|F2|T2735U_GUMBEL | 104 | 45 | 0.2104 | [-0.6645907768761206, 1.0502104425054497] | [-0.5451464637089388, 0.8892345832928602] |
| S_RBALL_TOTAL|F2|T2735U_STUDENT_T | 104 | 44 | 0.2364 | [-0.6157766876800559, 1.0863733831628832] | [-0.5307999434078463, 0.933723101006376] |
| S_WRALL_TOTAL|F1|T2735U_GUMBEL | 127 | 26 | -0.6786 | [-1.0, 0.3275196901184213] | [-1.0, 0.3275196901184213] |
| S_WRALL_TOTAL|F1|T2735U_INDEP | 127 | 25 | -0.6659 | [-1.0, 0.4009832959859644] | [-1.0, 0.4009832959859644] |
| S_RB1_WR1_TOTAL|F1|MKT_GUMBEL | 22 | 22 | -0.6207 | [-1.0, 0.14196515185441153] | [-1.0, 0.2530339001066801] |
| S_RB1_WR1_TOTAL|F1|MKT_STUDENT_T | 22 | 22 | -0.6207 | [-1.0, 0.14271094444484853] | [-1.0, 0.2519977620363839] |
| S_RB1_WR1_TOTAL|F1|T2735U_GUMBEL | 22 | 16 | -0.4800 | [-1.0, 0.5853346356506022] | [-1.0, 0.573073596218309] |
| S_RB1_WR1_TOTAL|F1|T2735U_GAUSS | 22 | 15 | -0.4466 | [-1.0, 0.6678264681180427] | [-1.0, 0.6663077640116187] |
| S_RB1_WR1_TOTAL|F1|T2735U_STUDENT_T | 22 | 15 | -0.4466 | [-1.0, 0.6510312525188758] | [-1.0, 0.6659681534169795] |

## F3 Dec-2026 real Kalshi audit
- Full quote_time_log Dec-2026 coverage: rows=2951200, unique legs=65198, ET dates=23 (2026-12-03 00:00:00..2026-12-25 00:00:00), Nov 28-29 rows=0, NFL legs=1725, NFL player-prop legs=0.
- results.jsonl: rows=30799, settled=30423, unique settled dates=22, KXNFL settled=0; full multi-date coverage gate=True.
- KXNFLTOTAL real-ask scored panel: tickers=589, games=29, ET dates=8 (2026-12-03..2026-12-24), scorable lines=551, alt-over lines=280, dome-high alt=22.
- F3 ROI scope all_alt: n=280 games=29 ET dates=8 hit=0.304, ROI_all_post_fee=0.1152, selected=19 ROI_sel=0.6026, ci_gid=[-0.44751381215469604, 2.9603960396039604], ci_date=[-1.0, 2.2258064516129035].
- F3 ROI scope dome_high_alt: n=22 games=3 ET dates=3 hit=0.045, ROI_all_post_fee=-0.8430, selected=0 ROI_sel=-, ci_gid=[None, None], ci_date=[None, None].
- F3 taker 15-ET-date gate pass=False; reasons: ['NFL KXNFLTOTAL scored panel has 8 ET slate dates (<15 required)', 'full quote_time_log Dec-2026 has 0 NFL player-prop legs; results.jsonl has 0 KXNFL rows', 'derived week-16 Kalshi player props have 146 settled rows in 1 game(s) (<15 ET dates)'].
- Derived week-16 Kalshi player props: raw=2449, spread-ok=1543, games=16, ET dates=5, settled rows=146 in 1 game(s), settled Brier vs ask=0.1386.

## Maker fill-conditional simulation
- `maker_fill_simulator.py` on `fbq404_work/shadow_sim.parquet`: ok=True, rows=9989, dates=10, sports={'NBA': 5536, 'NCAAB': 3889, 'NHL': 564}, NFL rows=0, diagnostic_only=True; maker ROI pass=False, AS pass=False.

## Frozen evaluator + blind recompute (F2 primary OOS)
- Variant `F2_S_WRALL_TOTAL_T2735U_STUDENT_T`: metrics={'n': 210, 'hit_rate': 0.2714285714285714, 'brier': 0.20825473303362796, 'brier_model': 0.20825473303362796, 'brier_market': 0.20214948119974352, 'brier_skill_vs_market': -0.03020166956477044, 'log_loss': 0.6211661590270894, 'log_loss_market': 0.597173193238278, 'ece_10bin': 0.11013074755965704, 'roi_pre_fee': 0.30787169372189094, 'roi_post_fee': 0.23384122049234976, 'p_value_roi_post_fee_le0': 0.26436781609195403}; blind recompute result=PROMOTE_OK, n_recomputed=210.

## Gates, verdict and limitations
- **Verdict: NO EDGE** (EDGE=False, DEPLOYABLE_FIX=False).
- Historical B1 beat on F1+F2 with CI and BH q<=0.05: False.
- F3 real-ask taker gate: False; maker gates: ROI=False, AS=False.
- Limitation: No historical real-vig ATTD or alt-total quotes exist; ATTD stacks use model marginals and the alt-total B1 baseline uses a train-fold empirical integer residual PMF calibrated to de-vigged closing main total odds.
- Limitation: quote_time_log/results Dec-2026 contain 0 NFL player-prop legs (only game/spread/total), and scored KXNFLTOTAL ET slate dates are below 15, so the F3 15-ET-date real-ask stack ROI gate is not testable.
- Limitation: shadow_sim.parquet has 0 NFL rows and 10 ET dates (<15), so no maker ROI or adverse-selection claim is made.

## Artifacts
- Script: `research/freebuff_runs/fbq523_nfl_dome_high_total_attd_rec_rush_copula_stacks.py`; metrics: `research/freebuff_runs/fbq523_nfl_dome_high_total_attd_rec_rush_copula_stacks.json`; report: `research/freebuff_runs/fbq523_nfl_dome_high_total_attd_rec_rush_copula_stacks.md`; MASTER_FINDINGS 5-line verified summary appended when verify + blind recompute pass.
- verify_study_evidence.py: rc=0, info={'result': 'PASS', 'failures': [], 'warnings': ['2201 sample-size values < 50 (smallest 0, e.g. json $.historical_results[0].models.T2735U_INDEP.n); largest n = 2951200'], 'max_n': 2951200, 'n_values_found': 2511, 'study': 'research/freebuff_runs/fbq523_nfl_dome_high_total_attd_rec_rush_copula_stacks.json', 'reports': ['research/freebuff_runs/fbq523_nfl_dome_high_total_attd_rec_rush_copula_stacks.md'], 'json': ['research/freebuff_runs/fbq523_nfl_dome_high_total_attd_rec_rush_copula_stacks.json'], 'referenced_ok': 15, 'referenced_missing': [], 'oos_language': True, 'metric_found': True, 'data_artifacts': 6, 'positive_verdict_claims': []}.
