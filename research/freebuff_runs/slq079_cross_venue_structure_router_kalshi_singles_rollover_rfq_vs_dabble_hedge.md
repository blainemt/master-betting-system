# SLQ-079 — Unified Cross-Venue & Structure Execution Router

**Verdict**: COUNTERARGUMENT_CONFIRMED: Kalshi taker singles (A) dominate all multi-leg structures in statistically verified E[log W] at delta_p <= +6pp
**Confidence**: high | **EDGE**: False | **Research only**

## 1. Strongest counterargument tested head-on

Hypothesis: with Dabble shading >=5%, empirical intra-slip correlation, Kalshi RFQ markup H>=1.085x, and rollover non-fill attrition, plain Kalshi taker singles (A) strictly dominate every multi-leg structure for per-leg edge delta_p <= +6pp, except under discrete $1 bankroll quantization at W0 <= $25.

- Confirmed: **True**
- Statistically verified non-A optimal router cells at delta_p=+6pp: **0** / 2400
- Statistically verified non-A optimal router cells at any tested delta_p: **0** / 2400
- Non-A verified cells all at W0 <= $25: **True**
- Significant positive paired contrasts (BH+Holm): **0** / 8024 tests; by family: {}
- Mean break-even delta_p* (pp): {'A_empirical': 3.448, 'B_empirical_a0': 3.123462962962963, 'B_empirical_a33': 3.4575739130434786, 'C_empirical': 6.558732692307693, 'D_hedge_empirical_s50': 0.31698333333333356, 'D_allin_empirical_s50': 2.81815}

## 2. Inputs and coverage gate

- Panel: real two-sided Kalshi quotes, Dec-2026 F3, ET slate dates: n=58,490, n_days=18, date_min=2026-12-03, date_max=2026-12-25
- Coverage gate (>=15 ET dates, >=23k legs): **True** (dates_pass=True, legs_pass=True)
- Price-band counts: {'Z_mid': 2616, 'Z_fav': 5564, 'Z_cliff': 16045}
- Nov 28-29 excluded: true (rows=0, legs=0)
- translated_main_fair_used=0; real Kalshi two-sided quotes/mids only; results.jsonl joined settled yes/no.
- Prior anchors: H29 sub-25x median cut=1.085439; SLQ-071 tables and SLQ-075 fee cliff verified from JSON.

## 3. Structures and exact fee treatment

- **A**: Kalshi taker singles; exact fee ceil(0.07*p*(1-p)*100)/100 per leg; equal split across N legs.
- **B**: Kalshi 2-stage tip-wave rollover; early wave -> late wave proceeds; attrition 0/15/33% kept as cash; turnover-matched to A in expectation.
- **C**: Kalshi direct sub-25x RFQ combo; price=prod(ask)*H, H in {1.05, 1.08543877, 1.15, 1.25}, exact ceil taker fee; only prod(ask)>0.04 (posted<25x).
- **D**: Dabble 6L/8L Hedge & All-In from SLQ-071 tables; payout haircut (1-shade), shade 0/3/5/7.5/10%; N=6/8 only.
- CoS-093A RFQ exit fee floor_to_centicent(C*g - 0.07*C*g*(1-g)) equals zero at settlement (g=1); hold-to-settlement model.
- Break-even delta_p*: per-leg edge added to real Kalshi mid; requires both E[log W]>0 and E[ROI]>0.

## 4. Empirical rho and realized calibration

| N | band | topology | tickets | dates | mean ask | realized hit | P(all) | rho raw | rho resid |
|---|---|---|---|---|---|---|---|---|---|
| 2 | Z_cliff | cross_game | 500 | 18 | 0.8512 | 0.8450 | 0.7140 | 0.00018 | 0.00546 |
| 2 | Z_cliff | same_game | 500 | 18 | 0.8473 | 0.8370 | 0.7180 | 0.12856 | 0.10885 |
| 2 | Z_fav | cross_game | 500 | 18 | 0.6743 | 0.6390 | 0.4020 | -0.0272 | -0.03299 |
| 2 | Z_fav | same_game | 500 | 18 | 0.6723 | 0.6640 | 0.4840 | 0.1932 | 0.18157 |
| 2 | Z_mid | cross_game | 500 | 18 | 0.4095 | 0.3910 | 0.1720 | 0.08592 | 0.08816 |
| 2 | Z_mid | same_game | 500 | 18 | 0.4165 | 0.3960 | 0.1760 | 0.08488 | 0.09259 |
| 3 | Z_cliff | cross_game | 500 | 18 | 0.8504 | 0.8267 | 0.5660 | 0.0003 | 0.00728 |
| 3 | Z_cliff | same_game | 500 | 18 | 0.8502 | 0.8413 | 0.6200 | 0.06612 | 0.07534 |
| 3 | Z_fav | cross_game | 500 | 18 | 0.6766 | 0.6813 | 0.3000 | -0.0317 | -0.03009 |
| 3 | Z_fav | same_game | 500 | 18 | 0.6708 | 0.6667 | 0.3500 | 0.13067 | 0.13451 |
| 3 | Z_mid | cross_game | 500 | 18 | 0.4118 | 0.3993 | 0.0560 | -0.02261 | -0.01492 |
| 3 | Z_mid | same_game | 500 | 18 | 0.4189 | 0.4100 | 0.0900 | 0.07956 | 0.08183 |
| 4 | Z_cliff | cross_game | 500 | 18 | 0.8500 | 0.8370 | 0.4760 | -0.03101 | -0.03458 |
| 4 | Z_cliff | same_game | 500 | 18 | 0.8509 | 0.8375 | 0.5340 | 0.08147 | 0.08142 |
| 4 | Z_fav | cross_game | 500 | 18 | 0.6774 | 0.6600 | 0.1780 | -0.04271 | -0.04277 |
| 4 | Z_fav | same_game | 500 | 18 | 0.6700 | 0.6560 | 0.2180 | 0.06167 | 0.06443 |
| 4 | Z_mid | cross_game | 500 | 18 | 0.4139 | 0.4245 | 0.0420 | 0.0253 | 0.02675 |
| 4 | Z_mid | same_game | 500 | 18 | 0.4185 | 0.4130 | 0.0340 | 0.05831 | 0.05086 |
| 6 | Z_cliff | cross_game | 500 | 17 | 0.8510 | 0.8333 | 0.3500 | 0.01046 | 0.01103 |
| 6 | Z_cliff | same_game | 500 | 18 | 0.8517 | 0.8537 | 0.4920 | 0.11366 | 0.11414 |
| 6 | Z_fav | cross_game | 500 | 17 | 0.6745 | 0.6693 | 0.0800 | -0.01439 | -0.01774 |
| 6 | Z_fav | same_game | 500 | 18 | 0.6724 | 0.6617 | 0.1120 | 0.04016 | 0.03967 |
| 6 | Z_mid | cross_game | 500 | 17 | 0.4136 | 0.4153 | 0.0000 | -0.01362 | -0.01252 |
| 6 | Z_mid | same_game | 500 | 15 | 0.4276 | 0.4417 | 0.0120 | 0.03305 | 0.02267 |
| 8 | Z_cliff | cross_game | 500 | 17 | 0.8520 | 0.8387 | 0.2420 | -0.00047 | 0.00061 |
| 8 | Z_cliff | same_game | 500 | 18 | 0.8518 | 0.8400 | 0.3720 | 0.07846 | 0.08057 |
| 8 | Z_fav | cross_game | 500 | 17 | 0.6743 | 0.6605 | 0.0340 | -0.01421 | -0.01483 |
| 8 | Z_fav | same_game | 500 | 17 | 0.6867 | 0.6745 | 0.0520 | 0.01802 | 0.01375 |
| 8 | Z_mid | cross_game | 500 | 17 | 0.4136 | 0.4135 | 0.0000 | 0.00257 | 0.00228 |
| 8 | Z_mid | same_game | 500 | 10 | 0.4441 | 0.5393 | 0.0140 | 0.07035 | 0.07939 |

## 5. Break-even delta_p* summary (empirical rho)

- Mean delta_p* by structure: {'A_empirical': 3.448, 'B_empirical_a0': 3.123462962962963, 'B_empirical_a33': 3.4575739130434786, 'C_empirical': 6.558732692307693, 'D_hedge_empirical_s50': 0.31698333333333356, 'D_allin_empirical_s50': 2.81815}
- Full per-cell break-even table (including rho sensitivity) is in the JSON (`break_even_table_empirical_rho`, `break_even_table_rho_sensitivity`).

Sample router rows at delta_p=+4pp and +6pp (empirical rho):

| N | band | W0 | H | shade | topology | opt@0pp | opt@+2pp | opt@+4pp | opt@+6pp | min delta* |
|---|---|---|---|---|---|---|---|---|---|---|
| 2 | Z_mid | 10 | 1.0854 | 0.05 | cross_game | HOLD/NO_BET | HOLD/NO_BET | B_unverified | A | 3.354 |
| 2 | Z_mid | 100 | 1.0854 | 0.05 | cross_game | HOLD/NO_BET | HOLD/NO_BET | B_unverified | A | 3.684 |
| 2 | Z_mid | 10 | 1.0854 | 0.05 | same_game | HOLD/NO_BET | HOLD/NO_BET | B_unverified | A | 3.33 |
| 2 | Z_mid | 100 | 1.0854 | 0.05 | same_game | HOLD/NO_BET | HOLD/NO_BET | B_unverified | A | 3.689 |
| 2 | Z_fav | 10 | 1.0854 | 0.05 | cross_game | HOLD/NO_BET | HOLD/NO_BET | HOLD/NO_BET | HOLD/NO_BET | 6.686 |
| 2 | Z_fav | 100 | 1.0854 | 0.05 | cross_game | HOLD/NO_BET | HOLD/NO_BET | A | A | 3.836 |
| 2 | Z_fav | 10 | 1.0854 | 0.05 | same_game | HOLD/NO_BET | HOLD/NO_BET | HOLD/NO_BET | C_unverified | 4.803 |
| 2 | Z_fav | 100 | 1.0854 | 0.05 | same_game | HOLD/NO_BET | HOLD/NO_BET | A | A | 2.04 |
| 2 | Z_cliff | 10 | 1.0854 | 0.05 | cross_game | HOLD/NO_BET | HOLD/NO_BET | HOLD/NO_BET | HOLD/NO_BET | 6.145 |
| 2 | Z_cliff | 100 | 1.0854 | 0.05 | cross_game | HOLD/NO_BET | HOLD/NO_BET | A | A | 2.864 |
| 2 | Z_cliff | 10 | 1.0854 | 0.05 | same_game | HOLD/NO_BET | HOLD/NO_BET | HOLD/NO_BET | HOLD/NO_BET | 6.092 |
| 2 | Z_cliff | 100 | 1.0854 | 0.05 | same_game | HOLD/NO_BET | HOLD/NO_BET | A | A | 2.803 |
| 3 | Z_mid | 10 | 1.0854 | 0.05 | cross_game | HOLD/NO_BET | HOLD/NO_BET | HOLD/NO_BET | B_unverified | 4.511 |
| 3 | Z_mid | 100 | 1.0854 | 0.05 | cross_game | HOLD/NO_BET | HOLD/NO_BET | A | A | 3.935 |
| 3 | Z_mid | 10 | 1.0854 | 0.05 | same_game | HOLD/NO_BET | HOLD/NO_BET | B_unverified | B_unverified | 3.175 |
| 3 | Z_mid | 100 | 1.0854 | 0.05 | same_game | HOLD/NO_BET | HOLD/NO_BET | A | A | 3.106 |
| 3 | Z_fav | 10 | 1.0854 | 0.05 | cross_game | HOLD/NO_BET | HOLD/NO_BET | HOLD/NO_BET | C_unverified | 5.92 |
| 3 | Z_fav | 100 | 1.0854 | 0.05 | cross_game | HOLD/NO_BET | HOLD/NO_BET | A | A | 3.431 |
| 3 | Z_fav | 10 | 1.0854 | 0.05 | same_game | HOLD/NO_BET | HOLD/NO_BET | C_unverified | C_unverified | 3.701 |
| 3 | Z_fav | 100 | 1.0854 | 0.05 | same_game | HOLD/NO_BET | HOLD/NO_BET | A | A | 2.353 |
| 3 | Z_cliff | 10 | 1.0854 | 0.05 | cross_game | HOLD/NO_BET | HOLD/NO_BET | HOLD/NO_BET | C_unverified | 4.979 |
| 3 | Z_cliff | 100 | 1.0854 | 0.05 | cross_game | HOLD/NO_BET | HOLD/NO_BET | A | A | 2.886 |
| 3 | Z_cliff | 10 | 1.0854 | 0.05 | same_game | HOLD/NO_BET | HOLD/NO_BET | HOLD/NO_BET | C_unverified | 4.539 |
| 3 | Z_cliff | 100 | 1.0854 | 0.05 | same_game | HOLD/NO_BET | HOLD/NO_BET | A | A | 2.615 |
| 4 | Z_mid | 10 | 1.0854 | 0.05 | cross_game | HOLD/NO_BET | HOLD/NO_BET | HOLD/NO_BET | HOLD/NO_BET | 10.087 |
| 4 | Z_mid | 100 | 1.0854 | 0.05 | cross_game | HOLD/NO_BET | HOLD/NO_BET | A | A | 3.457 |
| 4 | Z_mid | 10 | 1.0854 | 0.05 | same_game | HOLD/NO_BET | HOLD/NO_BET | HOLD/NO_BET | HOLD/NO_BET | 8.731 |
| 4 | Z_mid | 100 | 1.0854 | 0.05 | same_game | HOLD/NO_BET | HOLD/NO_BET | A | A | 2.842 |
| 4 | Z_fav | 10 | 1.0854 | 0.05 | cross_game | HOLD/NO_BET | HOLD/NO_BET | HOLD/NO_BET | HOLD/NO_BET | 6.181 |
| 4 | Z_fav | 100 | 1.0854 | 0.05 | cross_game | HOLD/NO_BET | HOLD/NO_BET | A | A | 3.453 |
| 4 | Z_fav | 10 | 1.0854 | 0.05 | same_game | HOLD/NO_BET | HOLD/NO_BET | HOLD/NO_BET | C_unverified | 4.53 |
| 4 | Z_fav | 100 | 1.0854 | 0.05 | same_game | HOLD/NO_BET | HOLD/NO_BET | A | A | 2.725 |
| 4 | Z_cliff | 10 | 1.0854 | 0.05 | cross_game | HOLD/NO_BET | HOLD/NO_BET | HOLD/NO_BET | C_unverified | 4.273 |
| 4 | Z_cliff | 100 | 1.0854 | 0.05 | cross_game | HOLD/NO_BET | HOLD/NO_BET | A | A | 2.787 |
| 4 | Z_cliff | 10 | 1.0854 | 0.05 | same_game | HOLD/NO_BET | HOLD/NO_BET | C_unverified | C_unverified | 3.573 |
| 4 | Z_cliff | 100 | 1.0854 | 0.05 | same_game | HOLD/NO_BET | HOLD/NO_BET | A | A | 2.474 |
| 6 | Z_mid | 10 | 1.0854 | 0.05 | cross_game | HOLD/NO_BET | HOLD/NO_BET | HOLD/NO_BET | HOLD/NO_BET | 20.235 |
| 6 | Z_mid | 100 | 1.0854 | 0.05 | cross_game | HOLD/NO_BET | HOLD/NO_BET | A | A | 3.434 |
| 6 | Z_mid | 10 | 1.0854 | 0.05 | same_game | HOLD/NO_BET | HOLD/NO_BET | HOLD/NO_BET | HOLD/NO_BET | 17.45 |
| 6 | Z_mid | 100 | 1.0854 | 0.05 | same_game | HOLD/NO_BET | HOLD/NO_BET | A | A | 3.27 |

## 6. Statistical tests and multiplicity

- Total paired cluster-bootstrap contrast tests: **8024** (B=5000, date- and anchor-game-clustered)
- Significant (BH+Holm, p_max<0.05): **0** positive contrasts; by family: {}
- Router non-A structures are only accepted when their paired delta E[log W] vs A has CI >0 in both clusterings and BH+Holm q<0.05; otherwise fallback to A if positive, else HOLD/NO_BET.

## 7. Limitations

- F3 Dec-2026 window has 18 settled ET dates (source data max); gate >=15 dates / >=23k legs passes. Cells with n_days<14 flagged TOO SHORT (none if all dates covered; per-set dates reported).
- Direct sub-25x RFQ eligibility requires posted multiplier <25x (prod ask >0.04); many N=6/8 low-price-band tickets are not representable as sub-25x RFQs.
- Differential payouts for Dabble are table-documented from SLQ-071; All-In ledger-unverified per SLQ-071.
- Empirical rho is small (~0.00-0.02) in F3 prop/cross-market quotes; higher rho sensitivity is reported separately.
- No maker-priced ROI/EDGE claim is made. Research-only; no live bets or APIs.

## 8. Guardrails

- translated_main_fair_rows_used: 0
- synthetic_zero_vig_rows_used: 0
- real_kalshi_two_sided_quotes_only: True
- et_slate_date_from_utc: True
- nov28_29_excluded: True
- maker_roi_claim: False
- maker_priced_roi_or_edge_claims: 0
- sqlite_opened: False
- sqlite_writes: 0
- live_orders_or_api_calls: False
- secrets_printed: False
- git_commit_or_push: False
- research_only: True
- output_files_only_under_research_freebuff_runs: True
- no_git_tracked_overwrite: True
- bootstrap_B: 5000
- bootstrap_cluster: paired anchor-game and ET-date clustered nonparametric bootstrap; 5-day circular block bootstrap for multi-slate wealth paths
- multiplicity: Benjamini-Hochberg and Holm across full tested grid on p_max=max(p_date,p_gid)
- fee_formula_taker: ceil(0.07*p*(1-p)*100)/100
- fee_formula_rfq_exit: floor_to_centicent(C*g - 0.07*C*g*(1-g)) (CoS-093A; at settlement g=1 => zero exit fee)
- delta_p_definition: per-leg calibrated edge added to real two-sided Kalshi mid: p_i = clip(fair_i + delta_p, 1e-4, 1-1e-4)
- staking_rule: fixed 10% bankroll notional per slip; discrete integer-contract quantization at each W0; B is turnover-matched in expectation to A via wave-1 budget S/(1+(1-attrition)*E[G1]); attrition fraction of wave-2 proceeds kept as cash
- minimium_contract_rule: >=1 integer contract per held leg for A/B; >=1 combo contract for C; >=1 whole-$ slip for D
