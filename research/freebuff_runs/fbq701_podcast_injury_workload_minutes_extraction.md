# FBQ-701 — Podcast Alpha Batch 5/6: Sports Science, Injury & Workload Features

Generated: 2026-12-26T13:12:33Z | Verdict: **NO EDGE** (EDGE=False, DEPLOYABLE_FIX=False) | B=500 clustered bootstrap

Research only. Zero live wiring, zero bets/API/secrets; no SQLite opened (derived parquet/jsonl/gz/pkl only). CoS-064: zero `translated_main_fair` rows in claims; historical main-line test = real-vig consensus main; historical alt rung prices are synthetic proxies -> no ROI claims; F3 = real Dec-2026 Kalshi asks/mids; ET `game_date_pt` joins; no maker claim.

## 1. Deliverable: corpus mining
- Assigned batch `category == sports_science_injury`: **35 episodes / 287,492 words across 21 shows**; theme occurrences: {'reinjury': 293, 'sleep_recovery': 623, 'age_veteran': 115, 'return_minutes': 81, 'b2b_rest': 123}.
- Every assigned episode scanned (all 35 episode ids, shows, titles, published dates and theme counts are in JSON `corpus_episodes`; top shows: Sports Injury Central (6), Sportsmith (6), The Sports Docs Podcast (5), Marc Bubbs (1), Brian Sutterer MD (1), 19 Media Group (1), Count The Dings and Basketball Illuminati (1), Hoopsology Podcast (1), Basketball Illuminati (1), Lewis Hatchett (1)).
- Extracted **22 ideas** into `research/discovery/podcast_alpha/freebuff_extracts/fbq701_podcast_injury_workload_minutes_extraction.jsonl`; by status: `{'TESTED-NO-EDGE': 6, 'NOT-TESTABLE-YET': 16}`.

### Key extracted claims (hypotheses, not evidence)
- `xCwviAaAo5c`: Returning players held under ~20-27 minutes, not 35; caution on back-to-backs.
- `5SRJ5Itm6UM`: Star minutes ramp (e.g. 27 regular season -> 37-41 playoff minutes) and not 100% on return.
- `p6RvDIaVDjk`: Early return implies a minute restriction and less-than-100% readiness.
- `E7XrpmnxwE0`: A ~2-SD minutes drop signals something happened; star games lost are elevated.
- `nS2cBJ42gw8`: Older star (LeBron) missed games were back/sciatica management, four on second night of B2B.
- `MBwjcWSJETQ`: ACL soccer: 35% return before 9 months; 58% of muscle injuries occur 3-6 months after return.
- `3HlU03ZH2js`: Hamstring rehab can be aggressive/micro-dosed when load is tolerated.
- `fybq6V74qRk / w1uCTAn3Oo0`: Sleep extension, travel, circadian light and melatonin affect recovery.

## 2. Features and mechanism tests
- Feature source: NBA box logs 2023-24..2026-27 (fbq491 box_all + Dec-25-2026 raw boxes) joined to `fs_nba_base` player props; feature join coverage = **1.000**; prop legs after spread filter = **147,179** (from 147,886).
- Return rate in prop legs: first_back3=0.0136, gsr_1_3=0.0463, low_min_ratio=0.1802, b2b=0.1548.
- **Minutes cap is real in all player-games:** first game back after >=3 missed team games mean **12.5 min** (median 9, n=3,367, P(min<20)=73.7%) vs **23.0 min** (median 24, n=75,738, P(min<20)=35.9%) for other games; mean minutes rise 1:12.5, 2:14.9, 3:16.3, 4:17.8, 5:18.9, 6:19.5, 7:20.4, 8:21.0 by games-since-return 1..8.
- **In prop rows only**, returning players are milder: first_back3 mean 24.1 vs 27.2 min, min_ratio 0.83 vs 1.03; the market selection removes the most capped players, which limits the betting signal.
- **Reinjury/absence proxy:** after first_back3, 67.2% miss at least one of the next 3 team games vs 28.8% for non-return rows; next 5 games 75.1% vs 39.3%. This is an absence proxy, not medical injury type.
- **Older-star b2b minutes:** age>=31 on b2b mean 23.17 vs non-b2b 23.40; age<31 b2b 22.43 vs 22.37.

## 3. Walk-forward F1/F2: main lines vs real-vig B1_market_close
Historical baseline = real-vig consensus fair (`nv_over` devig); ask = consensus with-vig (`po`/`pu`), spread proxy <=0.05; zero `translated_main_fair` rows. Clustered bootstrap by gid (B=500) with BH q across all 58 historical cells.

| variant | market | fold | n | dBrier | dBrier CI gid | dLogLoss | q_BH |
|---|---|---|---|---|---|---|---|
| V1_return | ast | F1 | 12,548 | 0.000004 | [2.342956565805112e-06, 7.821962378066918e-06] | 0.000009 | 0.000 |
| V1_return | ALL | F1 | 50,293 | 0.000000 | [1.723822748073661e-08, 4.44704510079736e-07] | 0.000000 | 0.098 |
| V2_minramp | ast | F1 | 12,370 | 0.000001 | [-1.115051262140455e-07, 1.8230566095638063e-06] | 0.000002 | 0.157 |
| V2_minramp | ALL | F1 | 49,595 | 0.000000 | [-2.8195480662977885e-08, 3.262534691881622e-07] | 0.000000 | 0.162 |
| V3_b2bage | ast | F1 | 12,392 | 0.000002 | [2.594688644164074e-07, 3.134498489491866e-06] | 0.000003 | 0.042 |
| V3_b2bage | ALL | F1 | 49,681 | 0.000000 | [2.4250215725244632e-08, 2.7773605082658003e-07] | 0.000000 | 0.035 |
| V5_full | ast | F1 | 12,370 | 0.000005 | [-7.961981201263104e-07, 9.173906588435606e-06] | 0.000010 | 0.162 |
| V5_full | ALL | F1 | 49,595 | 0.000000 | [5.357037696767534e-08, 7.139434345201631e-07] | 0.000001 | 0.061 |
| V1_return | ast | F2 | 11,355 | 0.000000 | [-8.571378997242068e-07, 8.703277385730052e-07] | -0.000000 | 1.000 |
| V1_return | ALL | F2 | 47,668 | -0.000000 | [-1.4664074056518245e-07, 9.637489360119631e-08] | -0.000000 | 0.883 |
| V2_minramp | ast | F2 | 11,171 | 0.000000 | [-5.397255928821184e-07, 1.3658510981972807e-06] | 0.000001 | 0.702 |
| V2_minramp | ALL | F2 | 46,914 | 0.000000 | [-1.3891517700946875e-07, 1.7827999387866008e-07] | 0.000000 | 0.928 |
| V3_b2bage | ast | F2 | 11,191 | -0.000001 | [-2.3157288560851566e-06, 7.289513257780734e-08] | -0.000002 | 0.133 |
| V3_b2bage | ALL | F2 | 46,998 | 0.000000 | [-7.777304805762048e-08, 7.88377863769525e-08] | 0.000000 | 1.000 |
| V5_full | ast | F2 | 11,171 | 0.000003 | [-2.850542411912974e-07, 6.043405157879489e-06] | 0.000006 | 0.155 |
| V5_full | ALL | F2 | 46,914 | 0.000000 | [-6.331045283913136e-08, 3.3117300136948996e-07] | 0.000000 | 0.354 |

- **hist_score_pass = False**; passing variants=[]. Best main-line cells by dBrier: V3_b2bage/ast/F2 -1.08e-06 (q=0.13); V1_return/tpm/F2 -3.02e-07 (q=0.84); V1_return/ALL/F2 -2.22e-08 (q=0.88); V3_b2bage/reb/F1 -4.55e-09 (q=0.96); V4_inter/reb/F1 -2.50e-09 (q=0.83).
- Primary V1_return ALL: F1 dBrier=2.16e-07 (CI [1.723822748073661e-08, 4.44704510079736e-07]), F2=-2.22e-08 (CI [-1.4664074056518245e-07, 9.637489360119631e-08]); V5_full ALL F1=4.08e-07, F2=1.39e-07; V3_b2bage ALL F1=1.43e-07 (worse), F2=3.70e-09.
- **ROI on real consensus asks (taker exact ceil fees, OOS 2024-25+2025-26):**
  - YES_return_fb3: n=711, dates=140, hit=0.477, ask=0.525, ROI=-0.127, CI_date=[-0.20508275211450214, -0.04283974248455617], p_date=0.004
  - YES_gsr13_lowmin: n=911, dates=154, hit=0.458, ask=0.524, ROI=-0.157, CI_date=[-0.2334853034996556, -0.07612104923359249], p_date=0.0
  - YES_old31_b2b: n=994, dates=112, hit=0.468, ask=0.526, ROI=-0.143, CI_date=[-0.20736042138143948, -0.07437439687597423], p_date=0.0
  - NO_return_fb3: n=705, dates=140, hit=0.522, ask=0.541, ROI=-0.070, CI_date=[-0.15114207176180636, 0.007555075926389283], p_date=0.092
  - NO_gsr13_lowmin: n=912, dates=154, hit=0.542, ask=0.544, ROI=-0.040, CI_date=[-0.11671936522590048, 0.03774842582106673], p_date=0.308
  - NO_old31_b2b: n=985, dates=112, hit=0.530, ask=0.540, ROI=-0.054, CI_date=[-0.12023130144565145, 0.01027907806236113], p_date=0.096
  - YES_avoid_return_or_oldb2b: n=47927, dates=323, hit=0.477, ask=0.526, ROI=-0.128, CI_date=[-0.1371859847911514, -0.11983689437400533], p_date=0.0

### Historical alt rungs (synthetic proxy prices; NO ROI claims)
- Alt rows=677,515; low YES (proxy>=0.70) rows=167,480; low YES near (k<=2) rows=56,345.
- Low YES alt rungs: hit=0.8392 vs proxy=0.8363. First-back3 subset: n=2156, hit=0.849 vs proxy=0.828 (gap +0.021); diff vs non-return +0.010 CI [-0.00407937672419624, 0.026922387215227824]. Hypothesis that returning low YES rungs are *less* safe is NOT confirmed; they are slightly safer in-sample.
- Low YES older (age>=31) b2b subset: n=3802, hit=0.823 vs proxy=0.837, diff vs other=-0.017 CI [-0.02860826224870155, -0.002958807386661482] (small negative in-sample; alt proxy only, no ROI claim).
- Walk-forward alt-model vs proxy: A1_return/low_yes/F1 dBrier=8.39e-05 (q=0.04); A2_return_workload/low_yes/F1 dBrier=1.07e-05 (q=0.91); A1_return/all_alt/F1 dBrier=1.35e-04 (q=0.00); A2_return_workload/all_alt/F1 dBrier=1.20e-04 (q=0.00); A1_return/low_yes/F2 dBrier=3.10e-06 (q=0.94); A2_return_workload/low_yes/F2 dBrier=2.01e-05 (q=0.82); A1_return/all_alt/F2 dBrier=8.34e-05 (q=0.00); A2_return_workload/all_alt/F2 dBrier=8.73e-05 (q=0.00) — no consistent OOS improvement.

## 4. F3 Dec-2026 real Kalshi asks
- Global audit: 520 quote_time_log files, 66,491 total legs, 24 ET dates; results rows=31,540; full coverage gate=True.
- NBA player props: quote tickers=24,113 over 19 ET dates; valid settled side rows=26,978 (13,601 tickers) over **17 ET dates** (>=15 gate); feature match after as-of fallback=0.9997; fb3 rate=0.0093, b2b=0.0873; alt share=0.615, low YES alt rows=2,953.
- **f3_score_pass=False, f3_roi_pass=False**. Model-vs-Kalshi-mid cells (best): V5_full/return_bucket n=234 dates=8 dBrier=-1.01e-05 q=0.45; V4_inter/return_bucket n=234 dates=8 dBrier=-9.57e-06 q=0.44; V5_full/all n=25133 dates=17 dBrier=-1.82e-07 q=0.30; V1_return/old31_b2b n=381 dates=4 dBrier=-1.81e-07 q=1.00; V4_inter/all n=25231 dates=17 dBrier=-1.57e-07 q=0.30.
- **F3 bucket diagnostics (real asks, taker exact ceil fees):**
  - all: n=12956, dates=17, hit=0.535, mid=0.537, hit-mid=-0.002 (CI_date=[-0.004887913784063349, 0.0006009312025875437]), ROI=-0.071 (CI_date=[-0.08240539162229428, -0.057668389769356614]), q_BH_roi=0.00
  - low_yes_alt: n=1166, dates=17, hit=0.792, mid=0.787, hit-mid=+0.005 (CI_date=[-0.012904689415541749, 0.023277397050110036]), ROI=-0.025 (CI_date=[-0.047828512174692486, -0.0032105488355154903]), q_BH_roi=0.04
  - fb3_all: n=125, dates=8, hit=0.544, mid=0.532, hit-mid=+0.012 (CI_date=[-0.015193592552026293, 0.02489338235294118]), ROI=-0.038 (CI_date=[-0.09776783844485504, 0.07660505906057656]), q_BH_roi=0.67
  - gsr13_low_yes_alt: n=33, dates=10, hit=0.879, mid=0.778, hit-mid=+0.101 (CI_date=[-0.012109374999999981, 0.19002113381410254]), ROI=+0.088 (CI_date=[-0.058402767299546895, 0.20226851408363272]), q_BH_roi=0.60
  - lowmin_low_yes_alt: n=140, dates=16, hit=0.836, mid=0.778, hit-mid=+0.058 (CI_date=[0.0042848809523809515, 0.11919451363995381]), ROI=+0.035 (CI_date=[-0.03675151560783327, 0.1143102265929756]), q_BH_roi=0.67
  - old31_b2b_all: n=173, dates=4, hit=0.543, mid=0.541, hit-mid=+0.002 (CI_date=[None, None]), ROI=-0.038 (CI_date=[None, None]), q_BH_roi=1.00
  - avoid_fb3_or_old33b2b_yes: n=6220, dates=17, hit=0.493, mid=0.495, hit-mid=-0.002 (CI_date=[-0.015343339800794688, 0.011859534172030598]), ROI=-0.076 (CI_date=[-0.11525976855125476, -0.039034386947364774]), q_BH_roi=0.00
- Note: `gsr13_low_yes_alt` (n=33, 10 dates) shows hit 0.879 vs mid 0.778 (hit-mid +0.101, CI [-0.012109374999999981, 0.19002113381410254]) and ROI +0.088 (CI_date [-0.058402767299546895, 0.20226851408363272], p=0.22), but it covers only 10 dates (<15 gate), fails ROI CI/BH (q=0.60), and is one of many cells; this is a thin diagnostic, not an EDGE. `low_yes_alt` all n=1166 dates=17 ROI=-0.025 (CI [-0.047828512174692486, -0.0032105488355154903]).
- F3 low-YES-alt return-vs-non hit diffs: fb3: n1=9 hit1=1.0 vs n0=1157 hit0=0.790838375108038 diff=0.209161624891962; fb1: n1=50 hit1=0.84 vs n0=1116 hit0=0.7903225806451613 diff=0.049677419354838714; gsr13: n1=33 hit1=0.8787878787878788 vs n0=1133 hit0=0.7899382171226832 diff=0.08884966166519559; lowmin: n1=140 hit1=0.8357142857142857 vs n0=1026 hit0=0.7865497076023392 diff=0.04916457811194652; old31_b2b: n1=15 hit1=0.8 vs n0=1151 hit0=0.792354474370113 diff=0.007645525629887073.

## 5. Gates, verdict and limitations
- **Verdict: NO EDGE** (EDGE=False, DEPLOYABLE_FIX=False). Hist F1/F2 score pass=False; F3 Kalshi-mid score pass=False; F3 15+date positive net-fee ROI pass=False.
- Strict dual-baseline gate (B1_market_close AND Kalshi mid on F1/F2) is NOT certifiable because historical Kalshi mid does not exist locally; F3 uses real Kalshi mid/asks.
- No maker-priced claim -> maker_fill_simulator not invoked. Zero `translated_main_fair` rows used; zero SQLite opened; zero live wiring/bets/APIs/secrets.
- Podcast claims are hypotheses; transcript quotes are paraphrased and linked to episode_id/url/show.
- Historical prop panels contain only players who played, so the return-minute cap is milder in prop rows (mean 24.1 vs 27.2 min) than in all played player-games (12.5 vs 23.0 min).
- Historical alt-rung prices are synthetic normal translations from main-line fair (not real book asks); alt results are hit-rate/Brier diagnostics only and cannot certify ROI.
- Historical Kalshi mid is unavailable locally, so F1/F2 dual-baseline gate (B1 + Kalshi mid) is not certifiable.
- F3 old-star back-to-back sample is thin (4 ET dates) and cannot satisfy the 15-date ROI gate.
- Reinjury is proxied by missed future team games, not medical injury type or soft-tissue diagnosis.

## 6. Artifacts
- Script: `research/freebuff_runs/fbq701_podcast_injury_workload_minutes_extraction.py`
- Report: `research/freebuff_runs/fbq701_podcast_injury_workload_minutes_extraction.md`
- Metrics: `research/freebuff_runs/fbq701_podcast_injury_workload_minutes_extraction.json`
- Idea ledger: `research/discovery/podcast_alpha/freebuff_extracts/fbq701_podcast_injury_workload_minutes_extraction.jsonl`
- Frozen evaluator: ran=True n=46914 brier_model=0.245530111870664 brier_market=0.24552997260130907 skill=-5.672193641448331e-07 blind_recompute={'rc': 0, 'result': 'REPRO_OK_NO_EDGE'}
