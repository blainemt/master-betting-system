# FBQ-626 — IDEA-400: Kalshi `*PROT` Structural Overpricing vs STD Routing Dominance & Mirror `KXNBA*PROT` NO Audit

**Verdict: NO EDGE** (EDGE=False, DEPLOYABLE_FIX=False)

- Run (PT): 2026-12-25T19:34:19.901298-08:00; B=2000 game- and ET-date-clustered bootstrap; BH + Holm across 74 formal cells (p available=74, BH<=0.05=24, Holm<=0.05=0).
- Research only: zero API calls, zero SQLite opened, zero live wiring/bets; `translated_main_fair` used=0; exact ceil taker fee `ceil(0.07*p*(1-p)*100)/100`; H29 RFQ cut=1.0854 (applies to RFQ combos, not single-leg taker arms); Nov 28-29 excluded.

## 1. Strongest Counterargument First

- **Local PROT quote coverage is thin (4 ET dates, 506 paired legs, 26 settled games in mirror NO panel).** Any positive mirror NO claim would fail the 15+ ET-date / 30+ game gate; local verdict cannot be promoted.
- **Wide PROT spreads dominate the story.** PROT spread is 4.90c vs 2.29c on STD twins; crossing mirror PROT NO pays the full spread plus ceil fee on a ~13c contract, which is why mirror NO 0.05-0.20 taker ROI is strongly negative locally.
- **Historical 2023-26 Kalshi mid does not exist locally**, so the strict 'beat BOTH B1_market_close AND Kalshi mid on F1 & F2' gate cannot be certified (same structural gap as FBQ-596/598/600/619). Even a clean F1/F2 B1 pass would remain `NO EDGE` until that gap is closed.

## 2. Data & Coverage Audit

- **Historical F1/F2 NBA props (fs_nba_base + real-vig consensus_main):** rows=73,146, games=1,284, seasons=['2023-24', '2024-25', '2025-26'], date range=['2023-10-24', '2026-04-12']; max |consensus_main fair - nv_over|=0.000000; `translated_main_fair` rows available=631421 used=0.
- **Local placed *PROT legs:** unique tickers=567, leg_grades PROT legs=1595 (unique tickers=693); outcomes among placed={'hit': 387, 'miss': 77, 'void': 8}.
- **F3 Dec-2026 real Kalshi NBA props (quote_time_log + results.jsonl):** quote legs=47,452 over 20 ET dates (2026-12-03 00:00:00..2026-12-26 00:00:00); settled spread<=0.05 panel tickers=13,420, legs=26,823, ET dates=17, games=105; scalar/DNP excluded=339; Nov 28-29 excluded=0; coverage gate=True.
- **Exp 332 derived context (existing JSON, no API calls):** NBA finalized PROT markets=60000 over 43 dates; P(void total)=0.05182, P(1H-only prot)=0.01173, P(DNP)=0.04008, expected 1H-prot value@0.90=0.01056.

## 3. Empirical P(Injury-Void) Audit

| source | definition | value |
|---|---|---|
| Historical fs_nba_base NBA props (2023-26) | played-only panel; min>=1 | 0 rows with min=0 (conditional-on-play) |
| Kalshi STD NBA props Dec-2026 results (local) | scalar/DNP void | 339/13952 = 0.0243 |
| Local placed PROT legs finalized | hit+miss+void | {'cancelled': 3, 'prot_1h': 5} -> void rate=0.0161 |
| Exp 332 derived NBA PROT population | total / 1H-only / DNP | 0.0518 / 0.0117 / 0.0401 |

## 4. Paired `*PROT` vs `STD` Basis (same player, game, threshold)

- Local paired legs: n=506 over 4 ET dates (['2026-12-21', '2026-12-22', '2026-12-23', '2026-12-25']) and 30 games; median time gap to nearest STD twin snapshot=25.60 min; series={'KXNBAREBPROT': 192, 'KXNBA3PTPROT': 109, 'KXNBAPTSPROT': 109, 'KXNBAASTPROT': 96}.
- Mean spread: PROT vs STD difference (PROT-STD)=0.0260 (95% gid CI [0.021986069122972754, 0.029021612809928213]); wide spreads are the dominant basis, not mid overpricing.
- Ex-MIA@BOS: matched rows=490 (MIA@BOS n=16); local ex-MIA@BOS ask basis=0.0171, mid basis=0.0040. MIA@BOS Dec 25 legs are not yet settled locally; Exp 332 derived ex-MIA@BOS values are shown in Section 8.

| cell | n | games | dates | estimate | gid 95% CI | p | BH q | 1H break-even |
|---|---|---|---|---|---|---|---|---|
| A01_PAIRED_ASK_BASIS_ALL | 506 | 30 | 4 | 1.70c | [1.32, 2.35]c | 0.0010 | 0.0053 | 1.01c |
| A02_PAIRED_ASK_BASIS_80_95 | 418 | 30 | 4 | 1.79c | [1.34, 2.52]c | 0.0010 | 0.0053 | 1.02c |
| A03_PAIRED_MID_BASIS_80_95 | 418 | 30 | 4 | 0.53c | [0.07, 1.37]c | 0.0040 | 0.0148 | 1.02c |
| A04_PAIRED_NET_ROUTING_EDGE_80_95 | 418 | 30 | 4 | 0.76c | [0.33, 1.49]c | 0.0010 | 0.0053 | 1.02c |

## 5. Mirror `KXNBA*PROT` NO Scoring & Ex-MIA@BOS Sensitivity

- Local settled NBA PROT legs=472 over 3 ET dates (['2026-12-21', '2026-12-22', '2026-12-23']) and 26 games; outcomes={'hit': 387, 'miss': 77, 'void': 8}; void rate=0.0169; bands={'no_05_20_n': 352, 'no_80_95_n': 0, 'yes_80_95_n': 403, 'yes_90_95_n': 185}.
- Ex-MIA@BOS: Local placed+settled PROT mirror has 0 MIA@BOS rows (MIA@BOS Dec 25 legs are not yet finalized in leg_grades/results locally); Exp 332 derived API-fetched ex-MIA@BOS values are reported separately.

| cell | n | games | dates | ROI | gid 95% CI | date 95% CI | p | BH q |
|---|---|---|---|---|---|---|---|---|
| A05_MIRROR_NO_05_20_TAKER | 352 | 26 | 3 | -19.80% | [-41.58%, 0.90%] | [-55.36%, -14.69%] | 0.0690 | 0.1501 |
| A07_MIRROR_NO_05_20_EX_MIABOS | 352 | 26 | 3 | -19.80% | [-42.02%, 0.90%] | [-55.36%, -14.69%] | 0.0640 | 0.1434 |
| A08_MIRROR_NO_05_20_EX_VOID | 345 | 26 | 3 | -19.68% | [-42.26%, 5.48%] | [-55.36%, -14.56%] | 0.1089 | 0.2067 |
| A09_PROT_YES_90_95_TAKER | 185 | 25 | 3 | -8.27% | [-14.58%, -2.32%] | [-15.07%, -6.81%] | 0.0050 | 0.0168 |
| A10_PROT_YES_80_95_TAKER | 403 | 25 | 3 | -6.84% | [-11.52%, -1.85%] | [-9.39%, 1.46%] | 0.0880 | 0.1759 |
| A11_PROT_YES_90_95_EX_MIABOS | 185 | 25 | 3 | -8.27% | [-14.45%, -2.13%] | [-15.07%, -6.81%] | 0.0080 | 0.0257 |

## 6. Historical F1/F2 Expanding WF vs `B1_market_close` (real-vig consensus_main)

- Folds: F1 train=['2023-24'] test=2024-25 (n_train=24582, n_test=25016, gid_overlap=0); F2 train=['2023-24', '2024-25'] test=2025-26 (n_train=49598, n_test=23548, gid_overlap=0).
- Historical Kalshi mid available=False -> strict dual-baseline F1/F2 gate=False. Formal hist cells=40; pass F1=False F2=False matched specs=[].

| best cell (model - B1; negative=better) | n | dBrier | dLogLoss | p_joint | BH q |
|---|---|---|---|---|---|
| HIST|F2|M_LOGIT_RESID|tpm|joint_Brier+LogLoss|B1_market_close | 5484 | -0.00062 | -0.00131 | 0.0360 | 0.0918 |
| HIST|F2|M_HGB_CREATIVE|reb|joint_Brier+LogLoss|B1_market_close | 6140 | -0.00046 | -0.00095 | 0.3308 | 0.4708 |
| HIST|F2|M_LOGIT_CREATIVE|tpm|joint_Brier+LogLoss|B1_market_close | 5484 | -0.00045 | -0.00099 | 0.2519 | 0.3883 |
| HIST|F2|M_LOGIT_RESID|reb|joint_Brier+LogLoss|B1_market_close | 6140 | -0.00043 | -0.00087 | 0.1199 | 0.2219 |
| HIST|F2|M_LOGIT_RESID|ast|joint_Brier+LogLoss|B1_market_close | 5638 | -0.00040 | -0.00080 | 0.2039 | 0.3280 |

## 7. F3 Dec-2026 Real Kalshi STD Scoring & Taker ROI

- Close panel rows=26,823, dates=17, games=105; bands={'ask_80_95': 7879, 'ask_05_20': 7882}; model_p coverage=1.000, quote WF OOS coverage=0.946.
- Quote WF folds: 1: train ['2026-12-03', '2026-12-04'] test ['2026-12-05', '2026-12-07'] (gid_overlap=0); 2: train ['2026-12-03', '2026-12-07'] test ['2026-12-08', '2026-12-11'] (gid_overlap=0); 3: train ['2026-12-03', '2026-12-11'] test ['2026-12-12', '2026-12-16'] (gid_overlap=0); 4: train ['2026-12-03', '2026-12-16'] test ['2026-12-17', '2026-12-21'] (gid_overlap=0); 5: train ['2026-12-03', '2026-12-21'] test ['2026-12-22', '2026-12-25'] (gid_overlap=0).
- F3 score pass vs Kalshi mid=0, vs B1_market_close=0, matched both=[]; F3 real-ask taker ROI pass=0.

**Best F3 score cells (model - baseline; negative=better):**

| cell | n | dBrier | dLogLoss | p_joint | BH q |
|---|---|---|---|---|---|
| F3_SCORE|M_QUOTE_LOGIT|05_20|vs_B1_market_close | 7462 | -0.00006 | -0.00038 | 0.6757 | 0.7812 |
| F3_SCORE|M_QUOTE_LOGIT|80_95|vs_B1_market_close | 7471 | 0.00004 | 0.00007 | 0.8716 | 0.9347 |
| F3_SCORE|M_QUOTE_LOGIT|05_20|vs_Kalshi_mid | 7462 | 0.00013 | 0.00063 | 0.1079 | 0.2067 |
| F3_SCORE|M_QUOTE_LOGIT|80_95|vs_Kalshi_mid | 7471 | 0.00015 | 0.00060 | 0.1309 | 0.2363 |
| F3_SCORE|M_QUOTE_LOGIT|ALL|vs_B1_market_close | 25365 | 0.00045 | 0.00093 | 0.0760 | 0.1606 |

**F3 real-ask taker ROI cells (edge>=1c, exact ceil taker fee):**

| cell | n | ROI | gid 95% CI | date 95% CI | p | BH q |
|---|---|---|---|---|---|---|
| F3_ROI|M_QUOTE_LOGIT|80_95|edge1c_taker | 48 | 6.69% | [-2.25%, 14.63%] | [2.68%, 14.22%] | 0.1359 | 0.2395 |
| F3_ROI|M_PROD|80_95|edge1c_taker | 880 | 0.41% | [-2.28%, 3.01%] | [-2.43%, 3.21%] | 0.7546 | 0.8379 |
| F3_ROI|M_PROD|35_95|edge1c_taker | 2330 | -1.81% | [-4.64%, 0.77%] | [-4.58%, 0.48%] | 0.1849 | 0.3041 |
| F3_ROI|M_PROD|ALL|edge1c_taker | 7104 | -5.12% | [-8.25%, -1.84%] | [-8.13%, -2.30%] | 0.0040 | 0.0148 |
| F3_ROI|M_QUOTE_LOGIT|35_95|edge1c_taker | 251 | -8.63% | [-18.11%, 0.02%] | [-20.76%, 0.01%] | 0.0520 | 0.1202 |
| F3_ROI|M_PROD|05_20|edge1c_taker | 3116 | -11.38% | [-21.02%, -1.86%] | [-18.90%, -2.57%] | 0.0180 | 0.0533 |
| F3_ROI|M_QUOTE_LOGIT|ALL|edge1c_taker | 449 | -11.92% | [-21.54%, -2.05%] | [-26.00%, -1.74%] | 0.0240 | 0.0683 |
| F3_ROI|M_QUOTE_LOGIT|05_20|edge1c_taker | 53 | -25.37% | [-66.71%, 25.95%] | [-55.62%, 23.08%] | 0.3168 | 0.4597 |

## 8. Exp 332 Derived Context (existing JSON; no API calls)

| Exp 332 cell | n | estimate | game CI | p | BH q |
|---|---|---|---|---|---|
| B02_NBA_PROT_YES_90_95_TAKER | 197 | -8.81% | [-0.14632172683742764, -0.031347773173688545] | 0.0020 | 0.0045 |
| B04_NBA_MIRROR_PROT_NO_05_20_TAKER | 428 | -6.15% | [-0.285425282700683, 0.16831243680887017] | 0.6000 | 0.6750 |
| B06_NBA_MIRROR_PROT_NO_05_20_MAKER | 428 | 19.54% | [-0.10712542414198852, 0.4919805694681855] | 0.2130 | 0.2739 |
| C01_NBA_PROT_YES_90_95_NO_MIABOS | 188 | -7.88% | [-0.13812060911036048, -0.02182517863898001] | 0.0080 | 0.0144 |
| C02_NBA_MIRROR_PROT_NO_05_10_NO_MIABOS | 188 | 3.08% | [-0.3712229012243948, 0.4024453219316102] | 0.8710 | 0.8710 |
- Exp 332 note: Read from existing research/strategy_lab/exp332_idea400_prot_audit_results.json (derived; no API calls made by this study). Value: Exp 332 `B04` mirror NO 0.05-0.20 = -6.15% (CI_g [-28.54%, +16.83%]); ex-MIA@BOS `C01` PROT YES 90-95 = -7.88% (BH q=0.0144) and `C02` mirror NO ex-MIA@BOS = +3.08% (p=0.871).

## 9. Maker Fill-Conditional Simulation (CoS-064 Guardrail 3)

- `maker_fill_simulator.py` on `fbq404_work/shadow_sim.parquet`: rows=9989, NBA rows=5536, PROT rows=0, ET dates=10 (<15 diagnostic only); maker claim allowed=False.
| arm | n_fill | fill_rate | y_all | y_fill | adverse_sel | fill ROI (ceil fee) | p(ROI<=0) |
|---|---|---|---|---|---|---|---|
| SHADOW|NBA_PROPS|ALL_NBA|bid | 677 | 0.122 | 0.5004 | 0.5362 | 0.0358 | -3.61% | 0.9150 |
| SHADOW|NBA_PROPS|ALL_NBA|bid1c | 1476 | 0.267 | 0.5004 | 0.5156 | 0.0152 | -2.92% | 0.9270 |
| SHADOW|NBA_PROPS|35_95|bid | 437 | 0.149 | 0.7832 | 0.7208 | -0.0624 | -3.04% | 0.8826 |
| SHADOW|NBA_PROPS|35_95|bid1c | 852 | 0.291 | 0.7832 | 0.7570 | -0.0262 | -1.61% | 0.8091 |
| SHADOW|NBA_PROPS|80_95|bid | 188 | 0.112 | 0.8748 | 0.8564 | -0.0184 | -1.41% | 0.6857 |
| SHADOW|NBA_PROPS|80_95|bid1c | 457 | 0.271 | 0.8748 | 0.8643 | -0.0104 | -1.29% | 0.7806 |
| SHADOW|NBA_PROPS|05_20|bid | 113 | 0.070 | 0.1175 | 0.1416 | 0.0241 | 4.23% | 0.4503 |
| SHADOW|NBA_PROPS|05_20|bid1c | 355 | 0.220 | 0.1175 | 0.1239 | 0.0064 | -5.29% | 0.6442 |
- FBQ-404 shadow_sim cache covers 10 ET dates (<15) and contains only STD series (0 PROT rows): maker fill-conditional results are diagnostic only; no maker ROI/EDGE claim is certified.

## 10. Frozen Evaluator + Blind Recompute

- frozen_evaluator: rows=26818, variant=F3_NBA_PROPS_PROD_CLOSE_ALL, metrics={"n": 26818, "brier": 0.1388931076103838, "brier_model": 0.1388931076103838, "brier_market": 0.1349911999403386, "brier_skill_vs_market": -0.028904903962404305, "log_loss": 0.44359160392174957, "ece_10bin": 0.018934414846480493, "roi_pre_fee": -0.045687816887982236, "roi_post_fee": -0.08184961718424999, "hit_rate": 0.49981355805802075, "p_value_roi_post_fee_le0": 1.0}.
- blind_recompute: {"result": "REPRO_OK_NO_EDGE", "reproduction_ok": true, "promotion_edge": "FAIL", "brier_skill_vs_market": -0.028904903962404305, "tol": 0.01, "n_recomputed": 26818, "split": {"status": "CLEAN", "checks": ["dates parseable (2026-12-03 .. 2026-12-25)"]}, "comparisons": [{"claim_path": "n", "metric": "n", "claimed_raw": 26818, "claimed": 26818.0, "units": "count", "recomputed": 26818, "diff": 0.0, "status": "MATCH"}, {"claim_path": "brier", "metric": "brier", "claimed_raw": 0.1388931076103838, "claimed": 0.1388931076103838, "units": "fraction", "recomputed": 0.1388931076103838, "diff": 0.0, "status": "MATCH"}, {"claim_path": "log_loss", "metric": "log_loss", "claimed_raw": 0.44359160392174957, "claimed": 0.44359160392174957, "units": "fraction", "recomputed": 0.44359160392174957, "diff": 0.0, "status": "MATCH"}, {"claim_path": "roi_post_fee", "metric": "roi_post_fee", "claimed_raw": -0.08184961718424999, "claimed": -0.08184961718424999, "units": "fraction", "recomputed": -0.08184961718424999, "diff": 0.0, "status": "MATCH"}], "blocks": [], "notes": ["split column 'split' has no recognizable train/test labels (labels seen: f3)"], "edge_notes": ["brier_skill_vs_market -0.02890490 <= 0: claims reproduce but the model does not beat the market price on Brier; not promotable"], "recomputed": {"harness_version": "frozen_evaluator/1.0.0", "n": 26818, "columns_used": {"date": "date", "outcome": "outcome", "p_market": "p_market", "p_model": "p_model", "split": "split", "group": "gid"}, "hit_rate": 0.49981355805802075, "hit_rate_wilson95": [0.4938298302258079, 0.5057973392951456], "prob_source": "p_model", "n_prob": 26818, "brier": 0.1388931076103838, "log_loss": 0.44359160392174957, "ece_10bin": 0.018934414846480493, "brier_model": 0.1388931076103838, "brier_market": 0.1349911999403386, "brier_skill_vs_market": -0.028904903962404305, "log_loss_market": 0.4325030464550736, "stake": "flat_$1", "liquidity_default": "taker", "fee_series_default": "standard", "n_priced": 26818, "fees_total_usd": 1056.2400000000002, "capital_pre_fee_usd": 26818.0, "pnl_pre_fee_usd": -1225.2558733019075, "pnl_post_fee_usd": -2281.4958733019084, "roi_pre_fee": -0.045687816887982236, "roi_post_fee": -0.08184961718424999, "roi_one_contract_pre_fee": -0.01933527846956604, "roi_one_contract_post_fee": -0.04664972485559987, "roi_post_fee_boot95_row": [-0.10231807774319582, -0.06298946319322572], "p_value_roi_post_fee_le0_row": 1.0, "roi_post_fee_boot95_cluster": [-0.10088873947362137, -0.06257444108027234], "cluster_col": "gid", "n_clusters": 105, "n_effective_cluster": 102.62269960272513, "p_value_roi_post_fee_le0": 1.0, "dates_unparseable": 0, "date_min": "2026-12-03 00:00:00+00:00", "date_max": "2026-12-25 00:00:00+00:00", "dropped_rows": {"outcome_missing": 0, "price_invalid": 0}}, "harness_version": "frozen_evaluator/1.0.0"}.

## 11. Gates & Verdict

- Hist F1/Kalshi-mid dual-baseline certifiable=False (no historical Kalshi mid); hist pass F1=False F2=False; F3 Kalshi-mid score pass=0; F3 B1 score pass=0; F3 real-ask taker ROI pass=0; mirror PROT NO ROI pass=0; paired basis pass=4.
- **Verdict: NO EDGE** — Strict EDGE/DEPLOYABLE FIX requires beating BOTH B1_market_close AND historical Kalshi mid OOS on F1/F2 plus F3 real-ask/fill-conditional ROI. Historical 2023-26 Kalshi mid does not exist locally (quote_time_log starts 2026-12-03), so the strict dual-baseline F1/F2 gate cannot be certified (same structural gap as FBQ-596/598/600/619). Verdict is therefore NO EDGE unless that gap is closed.

## 12. Guardrails & Artifacts

- Script: `research/freebuff_runs/fbq626_idea400_kalshi_prot_vs_std_overpricing_mirror_prot_no.py`; JSON: `fbq626_idea400_kalshi_prot_vs_std_overpricing_mirror_prot_no.json`; report: `fbq626_idea400_kalshi_prot_vs_std_overpricing_mirror_prot_no.md`; 5-line summary appended to `MASTER_FINDINGS.md`.
- Zero SQLite opened; zero API calls; zero live wiring/bets/secrets; no git commit/push. No intermediate prediction dumps remain (frozen_evaluator/blind_recompute temp files deleted).
- Real-vig `consensus_main` only on F1/F2; `translated_main_fair` used=0; F3 real Kalshi asks only (spread<=0.05, exact ceil taker fee, DNP/scalar excluded); ET slate_date joins; Nov 28-29 excluded; B=2000 clustered bootstrap; BH + Holm multiplicity.
