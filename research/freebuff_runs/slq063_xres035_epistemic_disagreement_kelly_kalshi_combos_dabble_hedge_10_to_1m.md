# Model-disagreement & epistemic-uncertainty Kelly discounting (from XRES-035 sub-model collapse) across Kalshi singles, sub-25x H29 RFQ combos & Dabble 6-16 leg Hedge sleeves

- **Study**: `SLQ-063` · generated `2026-12-25T16:50:20Z` · runtime `95.3s` · seed `63063`
- **Verdict**: **WEAK EDGE (BH only, fails Holm)** (confidence: low) — At least one disagreement-discounted controller beats 0.25x Kelly under BH but not under Holm, so the effect does not survive the full family-wise correction.
- **Research only**: no bets, no trading APIs, no live processes, no git commit. All DBs read-only; `odds_hist.db` opened only as `file:...?mode=ro` for a row-count audit.
- **Coverage**: historical OOS `40747` real-vig legs / `268` ET dates (`2024-10-13`..`2026-04-16`); F3 `30250` real-Kalshi-ask legs / `19` ET dates (gate True); Nov-28/29 excluded = `1584` rows.
- **Real-vig gate**: 0 synthetic-ask ROI rows; `translated_main_fair` rows excluded = `0`; zero-vig rows excluded = `0`.

## 1. Inputs & audit

- `odds_hist.db` (mode=ro): `{"events": 7275, "prop_lines": 689912, "ledger": 4120, "runs": 20, "distinct_books": 13, "open_mode": "ro (URI mode=ro); no writes executed"}`
- H29 sub-25x RFQ cut (**primary**: SLQ-028 H_M2/H_M1 wave-clustered empirical median cut over real Kalshi RFQ receipts with posted_mult < 25x): **1.0854387746785377** (wave 95% CI [1.0276006182198216, 1.178777369890392]); combo price = `prod(ask) / cut` (SLQ-028 convention, keeps per-leg vig). Read-only cross-check `data/real_kalshi_combos.jsonl`: n_sub25x=23, n_with_fill_ratio=20, implied cut=1.0685889964272617 (fill ratio = filled multiplier / posted multiplier; only a minority of receipts carry a usable fill field, so this is a sanity check, not the estimate)
- Train-only sigma gate (bottom-quartile, first-30%-of-2024-25 dates): `{"NHL": 0.04865018333577244, "NFL": 0.0675750241807595, "NCAAB": 0.031483123045478706}` (global median `0.04865018333577244`); F3 gate `0.005262961351189421`

## 2. XRES-035 counterargument tested head-on

> sigma_model is collinear with p*(1-p)/market spread and adds zero incremental E[log W] over fixed 0.10x/0.25x Kelly once tested against XRES-033's >2*Delta_control noise floor -- or it merely shrinks bet volume on negative-EV markets so bankrolls bleed more slowly rather than achieving positive E[log W].

- **Collinearity (historical OOS)**: R²(`sigma_model` ~ p(1-p) + spread + sport + market) = `0.33399714661802615`; partial R² of dispersion = `0.06167821172378396`; partial R² of spread = `0.00019107399820084137`; Spearman(`sigma_model`, p(1-p)) = `-0.34705082811324045`.
- **Band audit**: `5` ask bands, low-sigma band beats high-sigma band on Brier in `0`; mean post-fee ROI low-sigma `0.07655375319427542` vs high-sigma `-0.056065522761129735`.
- **Paired controller tests, C3/C4 (the interventions) vs C1**: `3` beat 0.25×Kelly at BH q≤0.05; `0` of those also survive Holm; `3` of those significant cells ALSO clear the XRES-033 `>2×Δ_control` noise floor (C3/C4 cells clearing it in total = `93`, all-controller = `186`). C0/C2 are descriptive controls and never drive the verdict.
- **Best C3/C4 vs 0.25×Kelly gains (per slate)**:
  - `V1_f3_real_kalshi_singles|top5_post_fee_edge|C4|f3_sigma_panel`: gain=0.0052 (B0=$250.0) CI95=[0.00010629968140620272, 0.010251374775249006] p=0.044 q_BH=0.13346260387811634 p_Holm=1.0
  - `V2_kalshi_sub25x_rfq_combo|K=3|C3_k2.0|historical_real_vig_oos`: gain=0.0015 (B0=$50.0) CI95=[0.0005058493105593431, 0.002646416487719998] p=0.001 q_BH=0.004362549800796813 p_Holm=0.88
  - `V2_kalshi_sub25x_rfq_combo|K=3|C3_k5.0|historical_real_vig_oos`: gain=0.0011 (B0=$50.0) CI95=[-0.00038272136291786783, 0.0024524251348038394] p=0.141 q_BH=0.37657317073170726 p_Holm=1.0
  - `V2_kalshi_sub25x_rfq_combo|K=3|C4|historical_real_vig_oos`: gain=0.0011 (B0=$50.0) CI95=[-0.00038272136291786783, 0.0024524251348038394] p=0.141 q_BH=0.37657317073170726 p_Holm=1.0
  - `V3_dabble_sleeve|hedge_n6_shade5pct|C3_k5.0|historical_real_vig_oos`: gain=0.0010 (B0=$50.0) CI95=[0.00011541230801013335, 0.002352432835573248] p=0.004 q_BH=0.015698924731182794 p_Holm=1.0
  - `V3_dabble_sleeve|hedge_n6_shade5pct|C3_k2.0|historical_real_vig_oos`: gain=0.0009 (B0=$50.0) CI95=[6.534579677309763e-05, 0.0023981275208650845] p=0.014 q_BH=0.0489776357827476 p_Holm=1.0
  - `V2_kalshi_sub25x_rfq_combo|K=3|C3_k1.0|historical_real_vig_oos`: gain=0.0009 (B0=$50.0) CI95=[0.00012616148659512597, 0.001723050996369828] p=0.022 q_BH=0.07412307692307692 p_Holm=1.0
  - `V2_kalshi_sub25x_rfq_combo|K=3|C3_k0.5|historical_real_vig_oos`: gain=0.0006 (B0=$50.0) CI95=[-8.46727361719294e-05, 0.0014253647072867562] p=0.081 q_BH=0.2327952755905512 p_Holm=1.0
- **XRES-033 noise floor**: 186 / 480 controller cells (any controller) exceed 2×Δ_control.
- **Counterargument verdict**: **PARTIALLY SUPPORTED**

## 3. Calibration by disagreement quartile

- **historical_oos** (n=40747): Brier(meta) Q1−Q4 = `0.023839465988753056`
  - Q1_lowest_sigma: n=10187 σ̄=0.03649 p̄=0.5020 Brier_meta=0.24662 Brier_eq=0.24657 Brier_ask=0.24745971342511536
  - Q2: n=10186 σ̄=0.06022 p̄=0.5130 Brier_meta=0.24344 Brier_eq=0.24459 Brier_ask=0.2448124033161911
  - Q3: n=10187 σ̄=0.08379 p̄=0.5137 Brier_meta=0.23820 Brier_eq=0.24132 Brier_ask=0.24237557481449135
  - Q4_highest_sigma: n=10187 σ̄=0.13116 p̄=0.5136 Brier_meta=0.22278 Brier_eq=0.22546 Brier_ask=0.23533490579070993
- **f3_sigma_panel** (n=5117): Brier(meta) Q1−Q4 = `-0.028684517460962095`
  - Q1_lowest_sigma: n=1279 σ̄=0.00265 p̄=0.8512 Brier_meta=0.14715 Brier_eq=0.14713 Brier_ask=0.1419168100078186
  - Q2: n=1279 σ̄=0.00764 p̄=0.8537 Brier_meta=0.13105 Brier_eq=0.13093 Brier_ask=0.12737044566067238
  - Q3: n=1279 σ̄=0.01407 p̄=0.8407 Brier_meta=0.13336 Brier_eq=0.13366 Brier_ask=0.12551422986708366
  - Q4_highest_sigma: n=1280 σ̄=0.04413 p̄=0.7308 Brier_meta=0.17584 Brier_eq=0.17010 Brier_ask=0.15888609375

## 4. Controllers × vehicles × bankrolls (discrete $1)

- Controllers: `C0` flat $1; `C1` fixed 0.25×Kelly; `C2` fixed 0.10×Kelly; `C3_k0.5` Baker-McHale 0.25×Kelly k=0.5; `C3_k1.0` Baker-McHale 0.25×Kelly k=1.0; `C3_k2.0` Baker-McHale 0.25×Kelly k=2.0; `C3_k5.0` Baker-McHale 0.25×Kelly k=5.0; `C4` bottom-quartile-σ gate + 0.25×Kelly
- B0 ∈ [10.0, 50.0, 250.0] → $1M; path length 365 slates; bootstrap B=2000 circular 5-day blocks; paired across controllers.

- **V1_f3_real_kalshi_singles** best cell → `top5_post_fee_edge` × `C0` × B0=$10.0 [f3_full_real_kalshi_ask]: E[logW]/slate=0.0603 CI95=[-0.028288302998552985, 0.13952413482684464] medMDD=0.501 P(ruin)=0.004 P($100)=0.680 P($1k)=0.000 P($1M)=0.000 [OK]
- **V1_kalshi_real_ask_singles** best cell → `top5_post_fee_edge` × `C1` × B0=$250.0 [historical_real_vig_oos]: E[logW]/slate=0.0074 CI95=[0.002620931704309342, 0.01215953401749763] medMDD=0.268 P(ruin)=0.000 P($100)=1.000 P($1k)=0.968 P($1M)=0.000 [OK]
- **V2_kalshi_sub25x_rfq_combo** best cell → `K=4` × `C0` × B0=$10.0 [historical_real_vig_oos]: E[logW]/slate=0.0126 CI95=[0.0013510465644208046, 0.026723695550723663] medMDD=0.609 P(ruin)=0.398 P($100)=0.602 P($1k)=0.000 P($1M)=0.000 [OK]
- **V3_dabble_sleeve** best cell → `all_in_n10_shade0pct` × `C1` × B0=$250.0 [historical_real_vig_oos]: E[logW]/slate=0.0406 CI95=[0.013875450102689644, 0.07281415828650123] medMDD=0.043 P(ruin)=0.000 P($100)=1.000 P($1k)=0.996 P($1M)=0.877 [OK]

## 5. Multiplicity (BH + Holm, full family)

- family = `every (vehicle, config, panel, B0, controller) contrast vs C1 and vs 0 on observed E[log W]/slate from the paired circular 5-day block bootstrap`
- n_tests=1095 · min p=0.0 · min BH q=0.0 · min Holm=0.0 · q≤0.05: 313 · Holm≤0.05: 215
- secondary family (C3/C4 (Baker-McHale + sigma-gate) vs fixed 0.25x Kelly only, long panels (n_days >= 14); reported alongside the full family, the FULL family remains the verdict authority): n_tests=330 · q≤0.05: 64 · Holm≤0.05: 31 · min p=0.0

## 6. Taker ROI, game- & date-clustered 95% CIs

- **V1_kalshi_real_ask_singles_hist**: n=1219 dates=265 games=489 · post-fee ROI=0.0599 · date-cluster CI [-0.011271362389277052, 0.13362030808412725] p=0.1120 · game-cluster CI [-0.010628069260673122, 0.13308748375727925] p=0.1000
- **V1_f3_real_kalshi_singles_full**: n=95 dates=19 games=53 · post-fee ROI=0.2258 · date-cluster CI [-0.15177420607653652, 0.5836956382032956] p=0.2470 · game-cluster CI [-0.1615611899009901, 0.6119917705394862] p=0.2600
- **V1_f3_real_kalshi_singles_sigma**: n=55 dates=11 games=33 · post-fee ROI=-0.1449 · date-cluster CI [-0.6457884405168514, 0.3905394833286514] p=0.5700 · game-cluster CI [-0.5849282658373441, 0.2679296333741563] p=0.5020
- **V2_K2**: n=296 dates=119 games=296 · post-fee ROI=0.3659 · date-cluster CI [0.14062473235290895, 0.5932215030210941] p=0.0000 · game-cluster CI [0.1794120638330048, 0.5562253973970444] p=0.0000
- **V2_K3**: n=254 dates=91 games=254 · post-fee ROI=0.7327 · date-cluster CI [0.24273070901835092, 1.2453223199729024] p=0.0010 · game-cluster CI [0.3955480252031096, 1.089079169831896] p=0.0000
- **V2_K4**: n=232 dates=85 games=232 · post-fee ROI=1.2166 · date-cluster CI [0.41998483618276083, 2.073216599828648] p=0.0020 · game-cluster CI [0.663602041274941, 1.7866765451679538] p=0.0000

## 7. Maker-fill simulator diagnostic (no ROI claim)

- `claim=false` · diagnostic only; no maker-priced ROI/EDGE claim is made in this study (every reported ROI above is taker).
- run=True source=research/freebuff_runs/fbq404_work/shadow_sim.parquet rows=9989 dates=10 adverse-selection_pp=2.440651213706546

## 8. Reproduction

```bash
python3 research/freebuff_runs/slq063_xres035_epistemic_disagreement_kelly_kalshi_combos_dabble_hedge_10_to_1m.py
```

Artifacts: `research/freebuff_runs/slq063_xres035_epistemic_disagreement_kelly_kalshi_combos_dabble_hedge_10_to_1m.json`, `research/freebuff_runs/slq063_xres035_epistemic_disagreement_kelly_kalshi_combos_dabble_hedge_10_to_1m.md`, scratch `research/freebuff_runs/slq063_work/`.
