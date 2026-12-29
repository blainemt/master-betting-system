# FBQ-190: Same-Player Correlated 2-Leg & 3-Leg Cores — Exact Maker Haircut Break-Even

**Verdict: DEPLOYABLE FIX** (formal EDGE gate also met under the stated haircut assumption; see §6 caveats).
Code: `fbq190_correlated_core_maker_breakeven.py` · Numbers: `fbq190_correlated_core_maker_breakeven.json` · Cells: `fbq190_cells.csv`.

## 1. Hypothesis
Positive-lift same-player cores (NFL Rec+RecYds ~1.59x per FBQ-159; NBA PTS+3PT) yield positive OOS EV whenever the combo RFQ haircut H exceeds an exact threshold H*. We measure OOS lift and solve H* per core/fold, then compare to haircuts observed in `rfq_fills.csv`.

## 2. Data & folds (verified schemas; read-only; no DB queried)
- NBA: `fs_nba_base.parquet` (73,943 rows; seasons 2023-24/2024-25/2025-26; stats pts/reb/ast/tpm; `over==(actual>line)` 100%; one row per line, `nv_over` no-vig P(over)).
- NFL: `fs_nfl_contracts_features.parquet` main-line only (`modal==True`, 16,396 rows; rec/recyds/rushyds; no-vig from over/under decimals; `y==(actual>line)` 100%). PassYds+PassTD legs do not exist in this panel — not tested, not imputed.
- Folds: F1 test 2024-25 (NBA) / 2024 (NFL), F2 test 2025-26 / 2025; Nov 28-29 excluded; test seasons disjoint by construction (zero gid overlap). Lift is an empirical frequency estimand; no fitted model, hence no refit leakage.
- Fills: `rfq_fills.csv` K<=6 only: K=2 n=1 H=0.983, K=4 n=1 H=0.953, K=6 n=3 H≈0.982. H_obs(2-leg)=0.983; H_obs(3-leg)=0.968 (mean of K2/K4; no K=3 fills exist). Sweep H∈{0.65,…,0.95} always reported alongside.

## 3. Method
- 60 core specs × 2 folds = 120 cells; 96 live (n≥30), 24 skipped = gated cells with n<30 (see §5). NBA: 6 pairs × {OO,UU,OU,UO} + 4 triples × {OOO,UUU}. NFL: 3 pairs × {OO,UU,OU,UO} + 1 triple × {OOO,UUU}.
- Per ticket: prod=∏ no-vig leg probs (side-specific), hit=all legs hit. J_model=q/E[prod] (pricing-relevant), J_freq=q/∏ empirical marginals (pure dependence). Cost(H)=prod/H (+exact Kalshi fee `ceil(0.07p(1-p)100)/100` taker; `0.0175` maker; 0 maker-stress).
- H*_taker / H*_maker: exact bisection root of portfolio ROI(H)=0 (ceil fees); no-fee H*=E[prod]/q=1/J_model. Bootstrap H* CIs use continuous-fee quadratic (ceil ignored, <0.5c effect).
- Inference: B=1000 gid-clustered AND date-clustered bootstrap (seed 190). Multiplicity: BH + Holm over all 96 live ROI tests (taker@H_obs, gid p). Gate uses date-clustered CI>0 + BH q≤0.05 in BOTH folds.

## 4. Headline result — exact break-even table (taker; maker H* ≈0.02 lower)
| Core | Fold | n | J_model [gid CI] | J_freq | ROI@H_obs, date CI | BH q (gid/date) | H*_taker [gid CI] | H*_maker | H*_nofee |
|---|---|---|---|---|---|---|---|---|---|
| NFL rec+recyds OO | F1 | 2116 | 1.553 [1.468,1.636] | 1.604 | +41.4% [+31.6,+50.4] | .0038/.0040 | 0.679 [0.637,0.712] | 0.661 | 0.644 |
| NFL rec+recyds OO | F2 | 2355 | 1.548 [1.466,1.633] | 1.690 | +40.8% [+33.3,+48.6] | .0038/.0040 | 0.682 [0.639,0.713] | 0.664 | 0.646 |
| NFL rec+recyds UU | F1 | 2116 | 1.605 [1.534,1.681] | 1.557 | +46.3% [+38.7,+55.2] | .0038/.0040 | 0.655 [0.619,0.680] | 0.639 | 0.623 |
| NFL rec+recyds UU | F2 | 2355 | 1.695 [1.608,1.774] | 1.561 | +54.6% [+46.6,+61.4] | .0038/.0040 | 0.619 [0.586,0.648] | 0.604 | 0.590 |
| NBA pts+tpm OO | F1 | 5842 | 1.433 [1.390,1.478] | 1.560 | +30.5% [+26.3,+34.5] | .0038/.0040 | 0.740 [0.707,0.753] | 0.719 | 0.698 |
| NBA pts+tpm OO | F2 | 5476 | 1.457 [1.416,1.500] | 1.580 | +32.6% [+28.6,+36.6] | .0038/.0040 | 0.728 [0.696,0.739] | 0.706 | 0.686 |
| NBA pts+tpm UU | F1 | 5842 | 1.554 [1.512,1.599] | 1.438 | +42.0% [+38.1,+46.0] | .0038/.0040 | 0.677 [0.651,0.689] | 0.660 | 0.644 |
| NBA pts+tpm UU | F2 | 5476 | 1.579 [1.532,1.630] | 1.465 | +44.2% [+39.9,+48.4] | .0038/.0040 | 0.666 [0.639,0.680] | 0.649 | 0.633 |
| NBA pts+reb UU | F1 | 6377 | 1.198 [1.160,1.235] | 1.137 | +9.2% [+5.7,+12.6] | .0038/.0040 | 0.894 [0.849,0.905] | 0.863 | 0.834 |
| NBA pts+reb UU | F2 | 6117 | 1.203 [1.158,1.241] | 1.142 | +9.7% [+5.9,+13.8] | .0038/.0040 | 0.890 [0.845,0.907] | 0.860 | 0.831 |
| NBA pts+reb+tpm OOO | F1 | 5777 | 1.583 [1.503,1.670] | 1.764 | +41.3% [+33.9,+48.5] | .0038/.0040 | 0.686 [0.632,0.704] | 0.667 | 0.632 |
| NBA pts+reb+tpm OOO | F2 | 5400 | 1.589 [1.512,1.676] | 1.794 | +41.9% [+35.1,+49.4] | .0038/.0040 | 0.683 [0.630,0.699] | 0.664 | 0.629 |
| NBA pts+reb+tpm UUU | F1 | 5777 | 1.790 [1.720,1.867] | 1.620 | +60.2% [+53.6,+66.9] | .0038/.0040 | 0.606 [0.564,0.613] | 0.583 | 0.559 |
| NBA pts+reb+tpm UUU | F2 | 5400 | 1.858 [1.773,1.935] | 1.661 | +66.2% [+59.0,+73.7] | .0038/.0040 | 0.583 [0.544,0.594] | 0.561 | 0.538 |
| NFL rec+recyds+rushyds UUU | F1 | 599 | 1.755 [1.508,2.011] | 1.615 | +57.5% [+36.3,+80.3] | .0038/.0040 | 0.620 [0.523,0.701] | 0.596 | 0.570 |
| NFL rec+recyds+rushyds UUU | F2 | 649 | 1.732 [1.479,2.008] | 1.493 | +55.7% [+27.8,+86.5] | .0038/.0040 | 0.629 [0.524,0.715] | 0.605 | 0.577 |

Full 96-cell table (incl. ROI at every H in sweep, stake-H*, both clusterings) in `fbq190_cells.csv` / JSON. Additional both-fold EDGE cores: NBA pts+reb+ast UUU, pts+ast+tpm OOO/UUU, reb+ast+tpm UUU, NFL rec+recyds+rushyds OOO.
Negative controls behave as theory predicts: cross-side cells (OU/UO) have J≈0.35–0.95 and ROI −9% to −67% (no H*<observed). Weak pairs (reb+ast UU J≈1.15, H*_taker≈0.92–0.94; reb+tpm/ast+tpm UU, H*≈0.93) clear only at H≳0.93 — fragile to any correlated-ticket haircut.

## 5. GH-008-style gate test
High-prob gate (all legs p_side≥0.60) is near-empty on main lines (max NBA nv_over=0.71; only ast+tpm gated cells reach n≥30: n=38–123, ROI −8%…+6%, q≈1). Gating does not rescue or improve cores; the lift lives in the ungated main-line population. 24 gated cells skipped (n<30) and counted as tested-and-infeasible.

## 6. Gates & caveats (load-bearing)
- EDGE gate (date CI>0 both folds @H_obs, BH q≤0.05): MET by 13 core-patterns listed above. DEPLOYABLE gate (lift>1.15, CI>1.10, both folds): MET (J_model and J_freq both >1.15 for headline cores).
- Caveat 1 (haircut evidence is thin): H_obs rests on n=1 K=2 and n=1 K=4 fills; all K≤6 fills are generic combos. If a Kalshi maker prices same-player correlation into the quote, effective H for these tickets could be far below 0.95. Headline cores survive down to H*=0.58–0.74 (taker), i.e. a 26–42% correlation haircut is affordable; weak cores (H*≈0.89–0.94) do not. ROI at H=0.85 remains positive (point) for all headline cores.
- Caveat 2 (price proxy): leg prices are book no-vig probs, not executable Kalshi asks. J_model>1/J_freq gaps for UU cells partly reflect small under-side marginal bias (e.g. tpm-under hit 0.542 vs p 0.521); J_freq>1.15 confirms genuine dependence regardless.
- No forward real-ask check was run (secondary sanity only per protocol); deployment requires quoted correlated-combo fills to verify that realized H exceeds H*.

## 7. Artifacts
- `fbq190_correlated_core_maker_breakeven.py`, `.json`, `.md`, `fbq190_cells.csv` (96 cells). No DBs written; `data/odds_hist.db` not needed.
