# FBQ-331 - NFL <1h Same-Game WR/TE NO Passing-Collapse Correlation Bundles

**Verdict: NO EDGE**  
**EDGE:** False  
**DEPLOYABLE_FIX:** False  
**Generated:** 2026-12-23T17:14:15.917085+00:00  
**Seeds:** 20261223; bootstrap B=1000; exact Kalshi taker/maker fees; BH + Holm across 600 tests.

## Hypothesis & design
FBQ-311 showed FBQ-296's NFL <1h conformal-abstain edge concentrates in WRs (+26.1% F1 / +16.2% F2) and NO-side props (+20.1% / +36.8%); FBQ-313 packaged cross-game K=2/K=3 combos. This study tests whether same-game passing-collapse dependence (same-team WR+WR NO, WR+TE NO; opposing WR+WR NO) adds joint hit lift on top of the single-leg conformal edge after RFQ haircuts.

Bundle universes: (a) `all` matched NFL <1h NO receiving WR/TE props, (b) `conformal` = every leg passes FBQ-311's per-leg gate (p_low - ask - fee >= 0), (c) `anchored` = games with at least one conformal-selected leg (power supplement). One best-edge leg per player per game; one bundle per (game, family). Combo price = clip(prod(leg asks)/H, 0.01, 0.98) + exact fee, H in [0.618, 0.7, 0.7705, 0.85, 0.9, 0.966, 1.0]. ROI cells are model-gated (p_joint > cost) as in FBQ-313's combo construction.

## 0. Key findings
- Same-game NO dependence is **not positive**: the marginal-model lift on train is below 1 for every family (0.70-0.96), OOS test L_marg is 0.74-1.31 with CIs mostly spanning 1, and the marginal-free phi CIs include 0 in both folds (same-team WR+WR F1 +0.098 [-0.044, +0.243], F2 -0.047 [-0.199, +0.091]).
- The strict FBQ-311 conformal-selected same-game universe is structurally thin: only 193 (F1) / 216 (F2) NO receiving legs are conformal-selected, yielding at most a handful of gated bundles per family, so no EDGE gate can be met at n>=30.
- Cross-game K=2/K=3 combos built from the same conformal leg pool remain strongly positive (e.g. F2 K2 ROI +61% with date CI [+14%, +101%]), replicating FBQ-313, and dominate same-game bundles. No same-game ROI test survives BH; 211 cross-game ROI tests do.

## 1. Leg universe (strict chronological OOS)
| Fold | zone n | NFL <1h n | traded | NO rec n | NO rec traded | train NFL <1h | train traded | gid overlap | date overlap |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| F1 | 118647 | 12150 | 811 | 3625 | 193 | 11479 | 0 | 0 | 0 |
| F2 | 117930 | 13992 | 838 | 4078 | 216 | 23629 | 0 | 0 | 0 |

## 2. Same-game lift L = P_joint / prod(P_i)
| Fold | Universe | Family | K | n train | n test | L train (marg) | L used | L test (marg) | 95% CI test | BH q |
|---|---|---|---:|---:|---:|---:|---:|---:|---|---:|
| F1 | all | K2_same_WR_WR | 2 | 162 | 180 | 0.8305 | 0.8705 | 1.0137 | [0.7805, 1.2543] | 0.4957 |
| F1 | all | K2_same_WR_TE | 2 | 158 | 168 | 0.7655 | 0.8219 | 0.8104 | [0.5888, 1.0384] | 0.9635 |
| F1 | all | K2_opp_WR_WR | 2 | 163 | 168 | 0.7380 | 0.7995 | 0.7795 | [0.5489, 0.9998] | 0.9832 |
| F1 | all | K3_same | 3 | 152 | 167 | 0.6967 | 0.7718 | 1.0361 | [0.6753, 1.3924] | 0.4813 |
| F1 | all | K3_mixed | 3 | 167 | 174 | 0.9615 | 0.9704 | 0.8997 | [0.5925, 1.2321] | 0.7647 |
| F1 | conformal | K2_same_WR_WR | 2 | 0 | 1 | NA | 0.8705 | 0.0000 | [0.0000, 0.0000] | NA |
| F1 | conformal | K2_same_WR_TE | 2 | 0 | 2 | NA | 0.8219 | 1.8832 | [0.0000, 3.7472] | NA |
| F1 | conformal | K2_opp_WR_WR | 2 | 0 | 5 | NA | 0.7995 | 2.4004 | [0.7818, 3.9855] | NA |
| F1 | conformal | K3_same | 3 | 0 | 0 | NA | 0.7718 | NA | [NA, NA] | NA |
| F1 | conformal | K3_mixed | 3 | 0 | 1 | NA | 0.9704 | 0.0000 | [0.0000, 0.0000] | NA |
| F1 | anchored | K2_same_WR_WR | 2 | 0 | 51 | NA | 0.8705 | 1.1332 | [0.6939, 1.5844] | 0.3453 |
| F1 | anchored | K2_same_WR_TE | 2 | 0 | 50 | NA | 0.8219 | 0.7382 | [0.3422, 1.1452] | 0.9083 |
| F1 | anchored | K2_opp_WR_WR | 2 | 0 | 49 | NA | 0.7995 | 1.0918 | [0.6507, 1.6057] | 0.3767 |
| F1 | anchored | K3_same | 3 | 0 | 51 | NA | 0.7718 | 1.1857 | [0.5185, 1.8602] | 0.3449 |
| F1 | anchored | K3_mixed | 3 | 0 | 50 | NA | 0.9704 | 1.3079 | [0.6537, 2.0016] | 0.2103 |
| F2 | all | K2_same_WR_WR | 2 | 342 | 167 | 0.9127 | 0.9239 | 0.9677 | [0.7486, 1.1924] | 0.6640 |
| F2 | all | K2_same_WR_TE | 2 | 326 | 170 | 0.7764 | 0.8061 | 0.8764 | [0.6522, 1.0912] | 0.8883 |
| F2 | all | K2_opp_WR_WR | 2 | 331 | 168 | 0.7766 | 0.8059 | 0.8635 | [0.6436, 1.1018] | 0.9053 |
| F2 | all | K3_same | 3 | 319 | 152 | 0.8728 | 0.8900 | 1.1453 | [0.7767, 1.5370] | 0.2569 |
| F2 | all | K3_mixed | 3 | 341 | 175 | 0.8700 | 0.8866 | 0.7667 | [0.4709, 1.0576] | 0.9635 |
| F2 | conformal | K2_same_WR_WR | 2 | 0 | 1 | NA | 0.9239 | 3.8853 | [3.8853, 3.8853] | NA |
| F2 | conformal | K2_same_WR_TE | 2 | 0 | 6 | NA | 0.8061 | 2.2524 | [1.1502, 3.2936] | NA |
| F2 | conformal | K2_opp_WR_WR | 2 | 0 | 4 | NA | 0.8059 | 1.9420 | [0.0000, 4.1656] | NA |
| F2 | conformal | K3_same | 3 | 0 | 0 | NA | 0.8900 | NA | [NA, NA] | NA |
| F2 | conformal | K3_mixed | 3 | 0 | 2 | NA | 0.8866 | 3.7206 | [0.0000, 7.9123] | NA |
| F2 | anchored | K2_same_WR_WR | 2 | 0 | 60 | NA | 0.9239 | 1.1672 | [0.7761, 1.5740] | 0.2562 |
| F2 | anchored | K2_same_WR_TE | 2 | 0 | 59 | NA | 0.8061 | 0.9159 | [0.5777, 1.3094] | 0.6944 |
| F2 | anchored | K2_opp_WR_WR | 2 | 0 | 59 | NA | 0.8059 | 1.0210 | [0.6251, 1.4593] | 0.4847 |
| F2 | anchored | K3_same | 3 | 0 | 54 | NA | 0.8900 | 0.8846 | [0.3358, 1.4363] | 0.7422 |
| F2 | anchored | K3_mixed | 3 | 0 | 60 | NA | 0.8866 | 0.8635 | [0.3795, 1.4538] | 0.7422 |

## 3. Same-game ROI at primary H=0.9 (taker, baseline asks, model-gated)
| Fold | Universe | Family | n traded (corr) | ROI corr | date 95% CI | gid 95% CI | BH q date | h_crit | L used |
|---|---|---|---:|---:|---|---|---:|---:|---:|
| F1 | all | K2_same_WR_WR | 0 | NA | [NA, NA] | [NA, NA] | NA | NA | 0.871 |
| F2 | all | K2_same_WR_WR | 1 | -100.00% | [-100.00%, -100.00%] | [-100.00%, -100.00%] | NA | 1.484 | 0.924 |
| F1 | conformal | K2_same_WR_WR | 0 | NA | [NA, NA] | [NA, NA] | NA | 0.996 | 0.871 |
| F2 | conformal | K2_same_WR_WR | 1 | +144.76% | [+144.76%, +144.76%] | [+144.76%, +144.76%] | NA | 0.899 | 0.924 |
| F1 | anchored | K2_same_WR_WR | 0 | NA | [NA, NA] | [NA, NA] | NA | NA | 0.871 |
| F2 | anchored | K2_same_WR_WR | 1 | -100.00% | [-100.00%, -100.00%] | [-100.00%, -100.00%] | NA | 1.380 | 0.924 |
| F1 | all | K2_same_WR_TE | 0 | NA | [NA, NA] | [NA, NA] | NA | NA | 0.822 |
| F2 | all | K2_same_WR_TE | 1 | +164.04% | [+164.04%, +164.04%] | [+164.04%, +164.04%] | NA | NA | 0.806 |
| F1 | conformal | K2_same_WR_TE | 0 | NA | [NA, NA] | [NA, NA] | NA | 1.107 | 0.822 |
| F2 | conformal | K2_same_WR_TE | 2 | +149.71% | [+136.84%, +164.04%] | [+136.84%, +164.04%] | NA | 0.927 | 0.806 |
| F1 | anchored | K2_same_WR_TE | 0 | NA | [NA, NA] | [NA, NA] | NA | NA | 0.822 |
| F2 | anchored | K2_same_WR_TE | 1 | +164.04% | [+164.04%, +164.04%] | [+164.04%, +164.04%] | NA | NA | 0.806 |
| F1 | all | K2_opp_WR_WR | 0 | NA | [NA, NA] | [NA, NA] | NA | NA | 0.800 |
| F2 | all | K2_opp_WR_WR | 0 | NA | [NA, NA] | [NA, NA] | NA | NA | 0.806 |
| F1 | conformal | K2_opp_WR_WR | 0 | NA | [NA, NA] | [NA, NA] | NA | 1.104 | 0.800 |
| F2 | conformal | K2_opp_WR_WR | 0 | NA | [NA, NA] | [NA, NA] | NA | 1.043 | 0.806 |
| F1 | anchored | K2_opp_WR_WR | 0 | NA | [NA, NA] | [NA, NA] | NA | NA | 0.800 |
| F2 | anchored | K2_opp_WR_WR | 0 | NA | [NA, NA] | [NA, NA] | NA | NA | 0.806 |
| F1 | all | K3_same | 0 | NA | [NA, NA] | [NA, NA] | NA | NA | 0.772 |
| F2 | all | K3_same | 0 | NA | [NA, NA] | [NA, NA] | NA | NA | 0.890 |
| F1 | anchored | K3_same | 0 | NA | [NA, NA] | [NA, NA] | NA | NA | 0.772 |
| F2 | anchored | K3_same | 0 | NA | [NA, NA] | [NA, NA] | NA | NA | 0.890 |
| F1 | all | K3_mixed | 0 | NA | [NA, NA] | [NA, NA] | NA | NA | 0.970 |
| F2 | all | K3_mixed | 0 | NA | [NA, NA] | [NA, NA] | NA | NA | 0.887 |
| F1 | conformal | K3_mixed | 1 | -100.00% | [-100.00%, -100.00%] | [-100.00%, -100.00%] | NA | 0.745 | 0.970 |
| F2 | conformal | K3_mixed | 0 | NA | [NA, NA] | [NA, NA] | NA | 0.914 | 0.887 |
| F1 | anchored | K3_mixed | 0 | NA | [NA, NA] | [NA, NA] | NA | 1.482 | 0.970 |
| F2 | anchored | K3_mixed | 0 | NA | [NA, NA] | [NA, NA] | NA | NA | 0.887 |

### 3b. Ungated same-game ROI (all bundles, H=0.90, baseline asks)
| Fold | Universe | Family | n | ROI | date 95% CI | gid 95% CI |
|---|---|---|---:|---:|---|---|
| F1 | all | K2_same_WR_WR | 180 | -15.75% | [-35.24%, +5.52%] | [-34.93%, +3.47%] |
| F2 | all | K2_same_WR_WR | 167 | -15.57% | [-34.03%, +1.85%] | [-34.87%, +4.45%] |
| F1 | conformal | K2_same_WR_WR | 1 | -100.00% | [-100.00%, -100.00%] | [-100.00%, -100.00%] |
| F2 | conformal | K2_same_WR_WR | 1 | +144.76% | [+144.76%, +144.76%] | [+144.76%, +144.76%] |
| F1 | anchored | K2_same_WR_WR | 51 | -3.13% | [-39.08%, +34.27%] | [-39.28%, +36.16%] |
| F2 | anchored | K2_same_WR_WR | 60 | -0.35% | [-39.91%, +39.55%] | [-33.43%, +34.15%] |
| F1 | all | K2_same_WR_TE | 168 | -30.22% | [-50.06%, -10.81%] | [-48.75%, -11.90%] |
| F2 | all | K2_same_WR_TE | 170 | -18.70% | [-39.13%, +2.68%] | [-39.73%, +1.18%] |
| F1 | conformal | K2_same_WR_TE | 2 | +52.28% | [-100.00%, +197.09%] | [-100.00%, +197.09%] |
| F2 | conformal | K2_same_WR_TE | 6 | +74.58% | [-14.36%, +163.34%] | [-14.36%, +161.10%] |
| F1 | anchored | K2_same_WR_TE | 50 | -34.45% | [-68.23%, +4.21%] | [-65.29%, +0.73%] |
| F2 | anchored | K2_same_WR_TE | 59 | -14.41% | [-52.22%, +20.16%] | [-48.56%, +20.57%] |
| F1 | all | K2_opp_WR_WR | 168 | -33.58% | [-54.37%, -13.11%] | [-52.24%, -13.31%] |
| F2 | all | K2_opp_WR_WR | 168 | -22.64% | [-39.67%, -5.47%] | [-42.38%, -3.04%] |
| F1 | conformal | K2_opp_WR_WR | 5 | +85.54% | [-38.84%, +230.80%] | [-38.56%, +210.02%] |
| F2 | conformal | K2_opp_WR_WR | 4 | +35.46% | [-100.00%, +192.20%] | [-100.00%, +192.20%] |
| F1 | anchored | K2_opp_WR_WR | 49 | -5.37% | [-39.42%, +29.82%] | [-43.66%, +36.76%] |
| F2 | anchored | K2_opp_WR_WR | 59 | -9.66% | [-38.32%, +20.10%] | [-43.74%, +22.72%] |
| F1 | all | K3_same | 167 | -17.15% | [-42.13%, +8.24%] | [-45.27%, +10.13%] |
| F2 | all | K3_same | 152 | -1.02% | [-29.21%, +28.87%] | [-30.46%, +31.48%] |
| F1 | anchored | K3_same | 51 | -2.53% | [-52.99%, +48.65%] | [-56.69%, +51.77%] |
| F2 | anchored | K3_same | 54 | -23.94% | [-79.71%, +37.89%] | [-71.63%, +31.14%] |
| F1 | all | K3_mixed | 174 | -20.76% | [-56.01%, +18.60%] | [-50.08%, +9.28%] |
| F2 | all | K3_mixed | 175 | -27.67% | [-50.01%, -5.76%] | [-55.33%, -0.22%] |
| F1 | conformal | K3_mixed | 1 | -100.00% | [-100.00%, -100.00%] | [-100.00%, -100.00%] |
| F2 | conformal | K3_mixed | 2 | +111.84% | [-100.00%, +356.58%] | [-100.00%, +356.58%] |
| F1 | anchored | K3_mixed | 50 | +21.74% | [-55.39%, +112.65%] | [-39.68%, +90.63%] |
| F2 | anchored | K3_mixed | 60 | -18.19% | [-69.96%, +33.14%] | [-63.74%, +34.65%] |

## 4. Same-game vs cross-game K=2/K=3 (baseline asks, model-gated, H=0.90)
| Fold | Universe | Family | n same | n cross | ROI same | ROI cross | diff 95% CI date | diff 95% CI gid | BH q date |
|---|---|---|---:|---:|---:|---:|---|---|---:|
| F1 | conformal | K3_mixed | 1 | 9 | -100.00% | +152.05% | [-385.01%, -114.18%] | [-403.01%, -103.52%] | NA |
| F2 | all | K2_same_WR_WR | 1 | 32 | -100.00% | +61.02% | [-198.90%, -113.23%] | [-208.63%, -111.70%] | NA |
| F2 | all | K2_same_WR_TE | 1 | 32 | +164.04% | +61.02% | [+61.17%, +145.09%] | [+57.19%, +148.78%] | NA |
| F2 | conformal | K2_same_WR_WR | 1 | 26 | +144.76% | +66.99% | [+43.17%, +121.04%] | [+27.32%, +128.44%] | NA |
| F2 | conformal | K2_same_WR_TE | 2 | 26 | +149.71% | +66.99% | [+39.46%, +127.13%] | [+30.61%, +138.57%] | NA |
| F2 | anchored | K2_same_WR_WR | 1 | 32 | -100.00% | +61.02% | [-201.32%, -112.98%] | [-205.12%, -110.98%] | NA |
| F2 | anchored | K2_same_WR_TE | 1 | 32 | +164.04% | +61.02% | [+59.13%, +141.54%] | [+54.68%, +151.32%] | NA |

## 5. Multiplicity, gates and verdict
- Full test family: **600**; BH q<=0.05: **427**; Holm q<=0.05: **0**; min BH q: 0.0053.
- **EDGE gate** (strict conformal universe, baseline asks, H=0.9, positive ROI with date & gid CI>0 and BH q<=0.05 in both folds, L>1): **False** (0 families).
- Secondary EDGE gates: anchored universe **False** (0 families); all universe **False** (0 families).
- **DEPLOYABLE FIX gate** (same-game dominance over cross-game K with paired date & gid CI>0 and BH q<=0.05 in both folds): **False** (0 cells).
- Same-game NO dependence in OOS test lift (marginal-model) BH-positive families: **0**; negative-CI families: **1**.
- **Verdict: NO EDGE**.

## 6. F3 Dec-2026 zero-refit check
- Zero-refit F3 Dec-2026 sanity check unavailable for NFL <1h bundles: odds_hist.db has no NFL prop_lines snapshots after 2026-01-04; fs_parlay_forward_legs.parquet contains no NFL rows; fs_nfl_forward_legs.csv has 65 NFL legs all dated 2026-11-29 (an excluded Nov 28-29 date) with no snapshot/window schema and ask equal to the market-implied side probability.

## 7. Limitations
- Same-game bundles use historical consensus-no-vig ask proxies plus recorded Kalshi markup, not executable order-book combo quotes.
- Combo fill price uses the RFQ haircut H applied to the product of leg ask proxies; the H grid is a stress grid, not observed per-ticket fills.
- The strict conformal-selected same-game universe is thin because the per-leg gate passes only ~190 NO receiving legs per season; the anchored universe is reported for power.
- Lift L is estimated from a train-only marginal outcome model (logistic on prior/line/position/market) and shrunk toward independence; K=3 samples are small.
- Bundles are one per (game, family) chosen by max summed edge; overlapping-player dependence across families is handled by gid clustering.
- F3 Dec-2026 zero-refit check unavailable (no NFL snapshots after 2026-01-04; forward NFL legs only on an excluded Nov 28-29 date).

Research only: `data/odds_hist.db` read-only (`?mode=ro`); no database writes; no bets/RFQs/live endpoints/secrets; no raw prediction dumps retained.
