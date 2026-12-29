# FBQ-680 — Anytime-Valid Sequential Calibration-Drift Detector (e-process gated recalibration)

Generated (UTC): `2026-12-26T09:34:26Z`  

Study: FBQ-680 | Verdict: **NO EDGE**  
EDGE: **false** | DEPLOYABLE_FIX: **false**

## Executive summary

- **Verdict: NO EDGE.** Detector: mixture likelihood-ratio e-process over logit-shifts [-1.0, -0.6, -0.3, 0.3, 0.6, 1.0] and temperatures [0.7, 0.85, 1.18, 1.4] (10 components); trigger at E>=20 (Ville alpha=0.05), min segment 50 legs; on trigger refit temperature/Platt on train+past only, reset. Hist beats-B1 (all primary F1/F2 YES cells, BH q<=0.05, both cluster CIs<0): **False**; F3 beats Kalshi mid (all primary cells): **False**; F3 taker ROI pass: **False**; maker |AS| cut flag: **False**.
- **Null sim (1000 reps x 3000 legs):** false-trigger rate at E>=20 = 0.050 (Ville bound 0.05); drift +0.4 logit trigger rate 1.000, drift -0.4 rate 1.000 (median TTD when triggered: +280.0, -240.0).
- **F3 coverage:** 26,678 YES legs over 18 ET slate dates (2026-12-03..2026-12-22); gate(>=15 dates & >=23k legs)=**True**; ET recompute agreement 1.0000. Hist translated_main_fair rows used = 0 (available 631,421).
- `F1_YES_35-70_POOLED` n=53,359: Brier 0.2466 vs base 0.2466 (d=+0.0000, gid CI [-0.0001,0.0001], q=0.7425378219980918); LL d=+0.0000 q=0.7425378219980918; triggers=2.
- `F1_YES_80-95_POOLED` n=1,434: Brier 0.0841 vs base 0.0844 (d=-0.0003, gid CI [-0.0005,-0.0001], q=0.16191904047976013); LL d=-0.0014 q=0.16191904047976013; triggers=1.
- `F1_FAV_35-70_POOLED` n=54,180: Brier 0.2461 vs base 0.2461 (d=+0.0000, gid CI [-0.0000,0.0000], q=0.7425378219980918); LL d=-0.0000 q=0.7296351824087957; triggers=0.
- `F1_FAV_80-95_POOLED` n=1,484: Brier 0.0840 vs base 0.0839 (d=+0.0001, gid CI [-0.0004,0.0006], q=0.7425378219980918); LL d=-0.0010 q=0.7268365817091453; triggers=1.
- `F2_YES_35-70_POOLED` n=54,399: Brier 0.2469 vs base 0.2469 (d=-0.0000, gid CI [-0.0000,0.0000], q=0.7268365817091453); LL d=-0.0000 q=0.7268365817091453; triggers=1.
- `F2_YES_80-95_POOLED` n=1,414: Brier 0.0910 vs base 0.0910 (d=-0.0000, gid CI [-0.0000,0.0000], q=0.7296351824087957); LL d=-0.0000 q=0.7268365817091453; triggers=0.
- `F2_FAV_35-70_POOLED` n=54,987: Brier 0.2465 vs base 0.2465 (d=-0.0000, gid CI [-0.0000,0.0000], q=0.7425378219980918); LL d=-0.0000 q=0.5557221389305347; triggers=0.
- `F2_FAV_80-95_POOLED` n=1,422: Brier 0.0911 vs base 0.0911 (d=-0.0000, gid CI [-0.0000,0.0000], q=0.7268365817091453); LL d=-0.0000 q=0.7268365817091453; triggers=0.
- `F3_YES_35-70_POOLED` n=2,590: Brier 0.2331 vs base 0.2330 (d=+0.0000, gid CI [-0.0003,0.0004], q=0.7425378219980918); LL d=+0.0001 q=0.7425378219980918; triggers=1.
- `F3_YES_80-95_POOLED` n=4,808: Brier 0.1057 vs base 0.1057 (d=+0.0000, gid CI [-0.0000,0.0000], q=0.7425378219980918); LL d=+0.0000 q=0.992503748125937; triggers=0.
- `F3_FAV_35-70_POOLED` n=3,513: Brier 0.2270 vs base 0.2270 (d=-0.0000, gid CI [-0.0000,0.0000], q=0.7425378219980918); LL d=-0.0000 q=0.7425378219980918; triggers=0.
- `F3_FAV_80-95_POOLED` n=14,763: Brier 0.1028 vs base 0.1028 (d=-0.0000, gid CI [-0.0000,0.0000], q=0.7268365817091453); LL d=+0.0000 q=0.992503748125937; triggers=0.
- **F3 taker ROI (best-side, exact ceil fees, 1 contract/leg):** pooled n=0, ROI=None, CI_gid=None, q=None; edge diagnostic over 26678 legs: max edge=-0.011582580684591726, legs with edge>0: 0, >-1c: 0, >-2c: 10721 (detector never prices a side above ask+fee => zero taker trades). By ask band: 35-70 ROI=None (n=0); 80-95 ROI=None (n=0). No combo/RFQ claims (single-leg study; nth-root smearing banned).
- **Baselines/gate note:** Hist baseline = `B1_market_close` (real-vig `fair`). No historical Kalshi mid exists in fs_parlay_legs, so the binding Kalshi-mid test is F3 (mid=(yes_bid+yes_ask)/2; de-vigged Kalshi mid is identical here since yes/no mids sum to 1). EDGE/DEPLOYABLE therefore require passing both hist-B1 and F3-mid; beating neither/one is NO EDGE (Blindspots-178 rule).

## Method

- **E-process:** per leg LR_j = alt_j^y(1-alt_j)^(1-y) / [p^y(1-p)^(1-y)] against current arm prediction p; mixture E=mean_j prod LR_j is a nonnegative supermartingale under calibration (E0[LR|past]=1 per component); Ville: P(sup E>=20)<=0.05 anytime. Shift+temperature mixture covers intercept and over/under-confidence drift.
- **Arms:** `seq` (above), `fixed` (temperature/Platt on train fold only), `always` (blind refit every 1,000 legs on train+past), `b1` (raw market). Refit pool is strictly past (train + already-observed stream); current leg is predicted before its outcome enters any refit. Platt chosen only if past logloss beats temperature by >0.002.
- **Panels:** Hist YES-oriented (over) primary + predeclared FAV-oriented secondary (favoured side, pre-outcome orientation); bands on baseline prob (fair hist / Kalshi mid F3). Zero gid overlap asserted in audit. Per-sport YES cells are secondary (point metrics; formal family = pooled cells).
- **Inference:** B=2000 gid- and ET-date-clustered paired bootstrap for delta Brier/LL and ROI; p_cons=max(gid,date) one-sided; BH across all formal tests (24 tests: 12 cells x Brier/LL + F3 ROI cells). Maker: maker_fill_simulator fees + passive limits, fill iff min ask<=L pre-tip.

## Formal pooled cells (seq vs baseline)

| cell | n | Brier base | Brier seq | dBrier | gid CI dBrier | q_Brier | dLL | q_LL | triggers |
|---|---|---|---|---|---|---|---|---|---|
| F1_YES_35-70_POOLED | 53359 | 0.2466 | 0.2466 | +0.0000 | [-0.0001,0.0001] | 0.7425378219980918 | +0.0000 | 0.7425378219980918 | 2 |
| F1_YES_80-95_POOLED | 1434 | 0.0844 | 0.0841 | -0.0003 | [-0.0005,-0.0001] | 0.16191904047976013 | -0.0014 | 0.16191904047976013 | 1 |
| F1_FAV_35-70_POOLED | 54180 | 0.2461 | 0.2461 | +0.0000 | [-0.0000,0.0000] | 0.7425378219980918 | -0.0000 | 0.7296351824087957 | 0 |
| F1_FAV_80-95_POOLED | 1484 | 0.0839 | 0.0840 | +0.0001 | [-0.0004,0.0006] | 0.7425378219980918 | -0.0010 | 0.7268365817091453 | 1 |
| F2_YES_35-70_POOLED | 54399 | 0.2469 | 0.2469 | -0.0000 | [-0.0000,0.0000] | 0.7268365817091453 | -0.0000 | 0.7268365817091453 | 1 |
| F2_YES_80-95_POOLED | 1414 | 0.0910 | 0.0910 | -0.0000 | [-0.0000,0.0000] | 0.7296351824087957 | -0.0000 | 0.7268365817091453 | 0 |
| F2_FAV_35-70_POOLED | 54987 | 0.2465 | 0.2465 | -0.0000 | [-0.0000,0.0000] | 0.7425378219980918 | -0.0000 | 0.5557221389305347 | 0 |
| F2_FAV_80-95_POOLED | 1422 | 0.0911 | 0.0911 | -0.0000 | [-0.0000,0.0000] | 0.7268365817091453 | -0.0000 | 0.7268365817091453 | 0 |
| F3_YES_35-70_POOLED | 2590 | 0.2330 | 0.2331 | +0.0000 | [-0.0003,0.0004] | 0.7425378219980918 | +0.0001 | 0.7425378219980918 | 1 |
| F3_YES_80-95_POOLED | 4808 | 0.1057 | 0.1057 | +0.0000 | [-0.0000,0.0000] | 0.7425378219980918 | +0.0000 | 0.992503748125937 | 0 |
| F3_FAV_35-70_POOLED | 3513 | 0.2270 | 0.2270 | -0.0000 | [-0.0000,0.0000] | 0.7425378219980918 | -0.0000 | 0.7425378219980918 | 0 |
| F3_FAV_80-95_POOLED | 14763 | 0.1028 | 0.1028 | -0.0000 | [-0.0000,0.0000] | 0.7268365817091453 | +0.0000 | 0.992503748125937 | 0 |

## Arm comparison (pooled primary cells)

| cell | B1 Brier/LL | fixed Brier/LL | seq Brier/LL | always Brier/LL | raw maxE |
|---|---|---|---|---|---|
| F1_YES_35-70_POOLED | 0.2466/0.6863 | 0.2466/0.6864 | 0.2466/0.6864 | 0.2466/0.6863 | 6581.6684827611 |
| F1_YES_80-95_POOLED | 0.0844/0.3063 | 0.0858/0.3129 | 0.0841/0.3050 | 0.0839/0.3040 | 237.00036195957233 |
| F2_YES_35-70_POOLED | 0.2469/0.6868 | 0.2469/0.6868 | 0.2469/0.6868 | 0.2469/0.6868 | 32.40704111243644 |
| F2_YES_80-95_POOLED | 0.0910/0.3233 | 0.0906/0.3211 | 0.0910/0.3233 | 0.0908/0.3222 | 5.987707051528717 |
| F3_YES_35-70_POOLED | 0.2330/0.6586 | 0.2330/0.6586 | 0.2331/0.6587 | 0.2331/0.6586 | 50.60560161611415 |
| F3_YES_80-95_POOLED | 0.1057/0.3638 | 0.1062/0.3664 | 0.1057/0.3638 | 0.1058/0.3644 | 2.7830143740420286 |

## Segment drift diagnostics (exploratory, no-refit e-process on raw B1, pooled F1+F2 test legs, 35-70 band)

| segment | n | maxE | first_cross_i | reject@20 |
|---|---|---|---|---|
| b2b | 8091 | 4.73 | None | False |
| rest0 | 7139 | 1.32 | None | False |
| rest2+ | 8915 | 1.9 | None | False |
| pace_top_quartile_train | 9669 | 3.2 | None | False |
| pct_min20_low | 8982 | 2.19 | None | False |
| prior_over_high | 10551 | 1.57 | None | False |

## Maker fill-conditional (shadow_sim, supporting only — 10 ET dates < 15)

- 35-70 bid_always: fills=435, E[y|fill]=0.5195, meanL=0.5151, AS=E[y|fill]-meanL=+0.0045, maker ROI=-0.0106 CI_gid=[-0.1236,0.1013].
- 35-70 bid_gated_pretrigger: fills=435, E[y|fill]=0.5195, meanL=0.5151, AS=E[y|fill]-meanL=+0.0045, maker ROI=-0.0106 CI_gid=[-0.1236,0.1013].
- 35-70 bid1c_always: fills=648, E[y|fill]=0.5077, meanL=0.5156, AS=E[y|fill]-meanL=-0.0079, maker ROI=-0.0341 CI_gid=[-0.1148,0.0424].
- 35-70 bid1c_gated_pretrigger: fills=648, E[y|fill]=0.5077, meanL=0.5156, AS=E[y|fill]-meanL=-0.0079, maker ROI=-0.0341 CI_gid=[-0.1148,0.0424].
- 35-70: detector triggers=0, raw maxE=3.43.
- 80-95 bid_always: fills=250, E[y|fill]=0.8720, meanL=0.8593, AS=E[y|fill]-meanL=+0.0127, maker ROI=0.0031 CI_gid=[-0.0468,0.0537].
- 80-95 bid_gated_pretrigger: fills=250, E[y|fill]=0.8720, meanL=0.8593, AS=E[y|fill]-meanL=+0.0127, maker ROI=0.0031 CI_gid=[-0.0468,0.0537].
- 80-95 bid1c_always: fills=618, E[y|fill]=0.8738, meanL=0.8657, AS=E[y|fill]-meanL=+0.0081, maker ROI=-0.0022 CI_gid=[-0.0308,0.0253].
- 80-95 bid1c_gated_pretrigger: fills=618, E[y|fill]=0.8738, meanL=0.8657, AS=E[y|fill]-meanL=+0.0081, maker ROI=-0.0022 CI_gid=[-0.0308,0.0253].
- 80-95: detector triggers=0, raw maxE=1.6.

## Caveats

- F3 all-lines panel includes alt ladders (correlated within game): e-process validity is per-leg conditional calibration; main-line-only diagnostics are reported in JSON as the clean-ladder check. Hist 80-95 YES band is thin/skewed (mostly NCAAB); FAV secondary mitigates.
- Detector refits temperature/Platt (parametric Venn-Abers family); nonparametric isotonic VA not used (sparse tail bins). Multiple segment resets are controlled per-segment by Ville; cross-cell claims use BH. No live wiring; recalibration is offline-diagnostic only.
- Audit: hist={'total_rows': 949971, 'translated_main_fair_rows_available': 631421, 'translated_rows_used': 0, 'realvig_yes_rows': 157644, 'by_sport_season': {'NBA|2023-24': 24582, 'NBA|2024-25': 25016, 'NBA|2025-26': 23548, 'NCAAB|2024-25': 16950, 'NCAAB|2025-26': 16716, 'NFL|2023-24': 12629, 'NFL|2024-25': 13568, 'NFL|2025-26': 14584, 'NHL|2023-24': 3981, 'NHL|2024-25': 3008, 'NHL|2025-26': 3062}, 'gid_overlap_F1': 0, 'gid_overlap_F2': 0, 'sources_used': ['book_contract', 'book_game_contract', 'consensus_main']}; F3={'audit_rows_all_sides': 53206, 'audit_dates': 18, 'audit_date_min': '2026-12-03', 'audit_date_max': '2026-12-22', 'et_slate_agree_rate': 1.0, 'nov2830_rows': 0, 'yes_legs_spread_filtered': 26678, 'yes_dates': 18, 'coverage_gate_15dates_23klegs': True, 'by_sport': {'NCAAB': 12991, 'NBA': 11566, 'NHL': 2121}}; sims={'null_drift0': {'reps': 1000, 'T': 3000, 'drift_logit': 0.0, 'false_trigger_rate_at20': 0.05, 'trigger_rate_at20': 0.05, 'median_TTD_if_triggered': 310.0, 'mean_max_E': 8.398087107369307}, 'drift_+0.4': {'reps': 1000, 'T': 3000, 'drift_logit': 0.4, 'false_trigger_rate_at20': None, 'trigger_rate_at20': 1.0, 'median_TTD_if_triggered': 280.0, 'mean_max_E': 6.393429425220602e+34}, 'drift_-0.4': {'reps': 1000, 'T': 3000, 'drift_logit': -0.4, 'false_trigger_rate_at20': None, 'trigger_rate_at20': 1.0, 'median_TTD_if_triggered': 240.0, 'mean_max_E': 2.267850141010114e+31}}; maker fill_at_L agreement=1.0000. No SQLite opened; no bets/APIs/secrets; no git push.
