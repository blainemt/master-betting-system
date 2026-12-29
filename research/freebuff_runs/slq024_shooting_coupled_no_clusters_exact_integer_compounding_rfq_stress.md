# SLQ-024: Exact Discrete Integer-Contract Bankroll Compounding ($10->$1M)
for FBQ-308/FBQ-310 Shooting-Coupled Same-Player NO Clusters Under RFQ Haircut & Correlation-Pricing Stress

**Verdict: EDGE**  (EDGE_GATE=True, DEPLOYABLE_GATE=True)

Research only. Read-only SQLite (odds_hist, URI mode=ro) only when needed; no live models, recorders, daemons, ports, bets, RFQ/trading APIs, or secrets touched. No git commit/push. All outputs in `research/freebuff_runs/`.

## 1. Design
- Strongest OOS walk-forward streams: **FBQ-308** (same-player K=2..4 PTS+3PM(+REB/AST) NO bundles, mid-band 0.45-0.65 x train-only causal 3PM-share terciles) and **FBQ-310** (cross-game stacking C=1/2/3 of mid-band shooting-coupled NO clusters vs 2-stage rollover).
- Ledger (SLQ-018 mechanics): $1 minimum stake, exact cent-rounded Kalshi taker fee `ceil(0.07*p*(1-p)*100)/100`, integer contracts `n=floor(stake/cost)`, per-market liquidity caps {$50,$250,$1000}, ruin = `W < $1`.
- Sizing policies: flat $1; fractional Kelly 0.10x/0.25x/0.50x (bankroll split across same-date tickets); drawdown-governor Kelly (flat if DD>50%, 0.125x if DD>30%, else 0.25x); two-phase bootstrap (flat $1 until $100, then 0.25x Kelly).
- RFQ stress: base haircut `H in {0.50, 0.60, 0.618, 0.70, 0.7705}`; correlation-pricing absorption `alpha_corr in {0.0, 0.25, 0.50, 0.75, 1.0}`; effective cost divisor `M_eff = H / L_train^alpha_corr` (M_ind=1), so `cost = prod_ask * L_train^alpha_corr / H + fee`. `L_train` is train-only empirical lift (zero leakage).
- Bootstrap: `N=5000` paired circular date-block paths (block = 5 active dates) per cell; 1-year (one test season) and 3-year (F1+F2 combined) horizons; whole-date resampling preserves within-date cross-game correlation.
- Multiplicity: BH and Holm across the full tested grid; cell p-value = fraction of bootstrap paths with terminal wealth < B0 (edge test).

## 2. Step 1 — Reproduction of FBQ-308 / FBQ-310 OOS ticket streams
Max absolute deviation of reproduced post-fee H=0.7705 taker ROI vs parent-study reference: **0.472 pp** (target < 0.5pp): **PASS** (48 cells checked).

Topline reference headline cells (post-fee H=0.7705 taker):
| Source | Architecture | F1 ROI | F2 ROI | h_crit (F1/F2) |
|---|---|---|---|---|
| FBQ-308 | K=4 pts+reb+ast+tpm T3_high C=1 | +57.81% | +56.67% | 0.476 / 0.479 |
| FBQ-308 | K=3 pts+reb+tpm T3_high C=1 | +32.60% | +34.17% | 0.580 / 0.572 |
| FBQ-310 | pts+tpm C3_stack | +127.57% | +118.80% | 0.280 / 0.300 |
| FBQ-310 | pts+tpm C2_stack | +59.19% | +67.03% | 0.480 / 0.460 |
| FBQ-310 | pts+tpm rollover_2stage | +31.03% | +27.91% | 0.670 / 0.680 |

## 3. Step 2 — Exact discrete integer-contract ledger
Cells tested: **186**  (architectures x folds x horizons x H x alpha_corr x B0 x policy x cap).
Feasible cells (median terminal > B0 AND P(ruin) < 25%): **56**
Edge-significant cells (full-grid BH q <= 0.05): **4**

Architectures tested:
- FBQ308: pts+tpm (mid, T3_high) strategy=C1_single
- FBQ308: pts+reb+tpm (mid, T3_high) strategy=C1_single
- FBQ308: pts+reb+ast+tpm (mid, T3_high) strategy=C1_single
- FBQ310: pts+tpm (mid, n/a) strategy=C1_single
- FBQ310: pts+tpm (mid, n/a) strategy=C2_stack
- FBQ310: pts+tpm (mid, n/a) strategy=C3_stack
- FBQ310: pts+tpm (mid, n/a) strategy=rollover_2stage

## 4. Step 3 — RFQ haircut x correlation-pricing stress frontier
Break-even `(H*, alpha_corr*)`: configurations where median terminal wealth > B0 and P(ruin) < 25%.

| Architecture | Fold | Horizon | B0 | Policy | Cap | Harshest feasible (H, alpha) | Median terminal | P(ruin) |
|---|---|---|---|---|---|---|---|---|
| pts+reb+ast+tpm / C1_single | F1 | 1y | 10.0 | flat | 250.0 | H=0.7705, a=0.0 | $1264 | 0.218 |
| pts+reb+ast+tpm / C1_single | F1 | 1y | 25.0 | flat | 250.0 | H=0.7705, a=0.25 | $670 | 0.151 |
| pts+reb+ast+tpm / C1_single | F1 | 1y | 25.0 | kelly_0.25 | 250.0 | H=0.7705, a=0.25 | $28753 | 0.245 |
| pts+reb+ast+tpm / C1_single | F1 | 1y | 50.0 | flat | 250.0 | H=0.7705, a=0.25 | $708 | 0.054 |
| pts+reb+ast+tpm / C1_single | F1 | 1y | 50.0 | kelly_0.25 | 250.0 | H=0.7705, a=0.25 | $47069 | 0.101 |
| pts+reb+ast+tpm / C1_single | F2 | 1y | 25.0 | flat | 250.0 | H=0.7705, a=0.25 | $538 | 0.127 |
| pts+reb+ast+tpm / C1_single | F2 | 1y | 25.0 | kelly_0.25 | 250.0 | H=0.7705, a=0.25 | $12917 | 0.233 |
| pts+reb+ast+tpm / C1_single | F2 | 1y | 50.0 | flat | 250.0 | H=0.7705, a=0.25 | $584 | 0.015 |
| pts+reb+ast+tpm / C1_single | F2 | 1y | 50.0 | kelly_0.25 | 250.0 | H=0.7705, a=0.25 | $34085 | 0.052 |
| pts+tpm / C3_stack | F1 | 1y | 25.0 | flat | 250.0 | H=0.7705, a=0.0 | $4595 | 0.083 |
| pts+tpm / C3_stack | F1 | 1y | 50.0 | flat | 250.0 | H=0.7705, a=0.0 | $4641 | 0.023 |
| pts+tpm / C3_stack | F2 | 1y | 25.0 | flat | 250.0 | H=0.7705, a=0.0 | $4350 | 0.236 |
| pts+tpm / C3_stack | F2 | 1y | 50.0 | flat | 250.0 | H=0.7705, a=0.0 | $4483 | 0.079 |
| pts+tpm / C2_stack | F1 | 1y | 25.0 | flat | 250.0 | H=0.7705, a=0.0 | $3521 | 0.092 |
| pts+tpm / C2_stack | F1 | 1y | 50.0 | flat | 250.0 | H=0.7705, a=0.0 | $3590 | 0.010 |
| pts+tpm / C2_stack | F2 | 1y | 10.0 | flat | 250.0 | H=0.7705, a=0.0 | $3841 | 0.213 |
| pts+tpm / C2_stack | F2 | 1y | 25.0 | flat | 250.0 | H=0.7705, a=0.0 | $3926 | 0.083 |
| pts+tpm / C2_stack | F2 | 1y | 50.0 | flat | 250.0 | H=0.7705, a=0.0 | $3983 | 0.015 |
| pts+tpm / rollover_2stage | F1 | 1y | 25.0 | flat | 250.0 | H=0.7705, a=0.0 | $2261 | 0.199 |
| pts+tpm / rollover_2stage | F1 | 1y | 50.0 | flat | 250.0 | H=0.7705, a=0.0 | $2340 | 0.113 |
| pts+tpm / rollover_2stage | F2 | 1y | 50.0 | flat | 250.0 | H=0.7705, a=0.0 | $1949 | 0.181 |
| pts+reb+tpm / C1_single | F1 | 1y | 10.0 | flat | 250.0 | H=0.7705, a=0.0 | $768 | 0.194 |
| pts+reb+tpm / C1_single | F1 | 1y | 25.0 | flat | 250.0 | H=0.7705, a=0.0 | $810 | 0.047 |
| pts+reb+tpm / C1_single | F1 | 1y | 50.0 | flat | 250.0 | H=0.7705, a=0.0 | $838 | 0.004 |
| pts+reb+tpm / C1_single | F2 | 1y | 10.0 | flat | 250.0 | H=0.7705, a=0.0 | $788 | 0.127 |
| pts+reb+tpm / C1_single | F2 | 1y | 25.0 | flat | 250.0 | H=0.7705, a=0.0 | $818 | 0.018 |
| pts+reb+tpm / C1_single | F2 | 1y | 50.0 | flat | 250.0 | H=0.7705, a=0.0 | $849 | 0.000 |
| pts+tpm / C1_single | F1 | 1y | 10.0 | flat | 250.0 | H=0.7705, a=0.0 | $779 | 0.137 |
| pts+tpm / C1_single | F1 | 1y | 25.0 | flat | 250.0 | H=0.7705, a=0.0 | $807 | 0.008 |
| pts+tpm / C1_single | F1 | 1y | 50.0 | flat | 250.0 | H=0.7705, a=0.0 | $832 | 0.000 |

## 5. Step 4 — Compounding metrics & multiplicity
Best P($1M) across grid: **13.1200%**;  lowest P(ruin): **0.00%**.

Per-cell results (sorted by P(ruin) asc, then median terminal desc):
| Arch | Strat | Fold | H | alpha | B0 | Policy | Cap | Hrz | Med$ | P(ruin) | P($100) | P($1k) | P($10k) | P($100k) | P($1M) | MedDD | BH q | Holm q | Edge sig |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| pts+reb+ast+tpm | C1_single | F2 | 0.7705 | 0.0 | $50 | flat | $250 | 1y | $1096.8 | 0.000 | 1.000 | 0.758 | 0.000 | 0.000 | 0.00000 | 0.174 | 0.0000 | 0.0000 | YES |
| pts+tpm | C1_single | F1 | 0.7705 | 0.0 | $50 | flat | $250 | 1y | $832.4 | 0.000 | 1.000 | 0.065 | 0.000 | 0.000 | 0.00000 | 0.147 | 0.0000 | 0.0000 | YES |
| pts+reb+tpm | C1_single | F2 | 0.7705 | 0.0 | $50 | flat | $250 | 1y | $849.3 | 0.000 | 1.000 | 0.074 | 0.000 | 0.000 | 0.00000 | 0.130 | 0.0093 | 0.0368 | YES |
| pts+tpm | C1_single | F2 | 0.7705 | 0.0 | $50 | flat | $250 | 1y | $792.7 | 0.000 | 1.000 | 0.027 | 0.000 | 0.000 | 0.00000 | 0.160 | 0.0093 | 0.0368 | YES |
| pts+reb+ast+tpm | C1_single | F2 | 0.7705 | 0.0 | $50 | kelly_0.25 | $250 | 1y | $172664.3 | 0.002 | 0.998 | 0.998 | 0.998 | 0.954 | 0.00000 | 0.539 | 0.0670 | 0.3276 | no |
| pts+reb+tpm | C1_single | F1 | 0.7705 | 0.0 | $50 | flat | $250 | 1y | $837.8 | 0.004 | 1.000 | 0.091 | 0.000 | 0.000 | 0.00000 | 0.161 | 0.1302 | 0.7602 | no |
| pts+tpm | C1_single | F2 | 0.7705 | 0.0 | $25 | flat | $250 | 1y | $768.8 | 0.008 | 1.000 | 0.015 | 0.000 | 0.000 | 0.00000 | 0.216 | 0.1786 | 1.0000 | no |
| pts+tpm | C1_single | F1 | 0.7705 | 0.0 | $25 | flat | $250 | 1y | $807.3 | 0.008 | 1.000 | 0.043 | 0.000 | 0.000 | 0.00000 | 0.202 | 0.1786 | 1.0000 | no |
| pts+tpm | C2_stack | F1 | 0.7705 | 0.0 | $50 | flat | $250 | 1y | $3590.5 | 0.010 | 1.000 | 1.000 | 0.000 | 0.000 | 0.00000 | 0.131 | 0.1786 | 1.0000 | no |
| pts+reb+ast+tpm | C1_single | F1+F2 | 0.7705 | 0.0 | $50 | flat | $250 | 3y | $2409.0 | 0.010 | 1.000 | 1.000 | 0.000 | 0.000 | 0.00000 | 0.179 | 0.1786 | 1.0000 | no |
| pts+tpm | C2_stack | F2 | 0.7705 | 0.0 | $50 | flat | $250 | 1y | $3983.0 | 0.015 | 1.000 | 1.000 | 0.000 | 0.000 | 0.00000 | 0.131 | 0.2146 | 1.0000 | no |
| pts+reb+ast+tpm | C1_single | F2 | 0.7705 | 0.25 | $50 | flat | $250 | 1y | $583.6 | 0.015 | 1.000 | 0.000 | 0.000 | 0.000 | 0.00000 | 0.291 | 0.2146 | 1.0000 | no |
| pts+reb+ast+tpm | C1_single | F2 | 0.618 | 0.0 | $50 | flat | $250 | 1y | $573.6 | 0.015 | 1.000 | 0.000 | 0.000 | 0.000 | 0.00000 | 0.295 | 0.2146 | 1.0000 | no |
| pts+reb+tpm | C1_single | F2 | 0.7705 | 0.0 | $25 | flat | $250 | 1y | $818.4 | 0.018 | 1.000 | 0.039 | 0.000 | 0.000 | 0.00000 | 0.182 | 0.2338 | 1.0000 | no |
| pts+reb+ast+tpm | C1_single | F1 | 0.7705 | 0.0 | $50 | flat | $250 | 1y | $1353.4 | 0.020 | 1.000 | 0.976 | 0.000 | 0.000 | 0.00000 | 0.177 | 0.2480 | 1.0000 | no |
| pts+tpm | C3_stack | F1 | 0.7705 | 0.0 | $50 | flat | $250 | 1y | $4640.8 | 0.023 | 1.000 | 1.000 | 0.000 | 0.000 | 0.00000 | 0.127 | 0.2720 | 1.0000 | no |
| pts+reb+ast+tpm | C1_single | F1 | 0.7705 | 0.0 | $50 | kelly_0.25 | $250 | 1y | $220302.1 | 0.027 | 0.975 | 0.973 | 0.973 | 0.966 | 0.00000 | 0.536 | 0.2932 | 1.0000 | no |
| pts+reb+ast+tpm | C1_single | F2 | 0.7705 | 0.0 | $25 | flat | $250 | 1y | $1070.9 | 0.034 | 1.000 | 0.716 | 0.000 | 0.000 | 0.00000 | 0.243 | 0.3407 | 1.0000 | no |
| pts+reb+ast+tpm | C1_single | F1+F2 | 0.618 | 0.0 | $50 | flat | $250 | 3y | $1238.5 | 0.035 | 1.000 | 0.903 | 0.000 | 0.000 | 0.00000 | 0.297 | 0.3407 | 1.0000 | no |
| pts+reb+tpm | C1_single | F1 | 0.7705 | 0.0 | $25 | flat | $250 | 1y | $810.1 | 0.047 | 1.000 | 0.054 | 0.000 | 0.000 | 0.00000 | 0.233 | 0.4200 | 1.0000 | no |
| pts+reb+ast+tpm | C1_single | F1 | 0.618 | 0.0 | $50 | flat | $250 | 1y | $715.3 | 0.050 | 1.000 | 0.041 | 0.000 | 0.000 | 0.00000 | 0.302 | 0.4200 | 1.0000 | no |
| pts+reb+ast+tpm | C1_single | F2 | 0.7705 | 0.25 | $50 | kelly_0.25 | $250 | 1y | $34085.0 | 0.052 | 0.956 | 0.915 | 0.713 | 0.053 | 0.00000 | 0.735 | 0.4200 | 1.0000 | no |
| pts+reb+ast+tpm | C1_single | F1+F2 | 0.7705 | 0.0 | $25 | flat | $250 | 3y | $2367.8 | 0.054 | 1.000 | 1.000 | 0.000 | 0.000 | 0.00000 | 0.248 | 0.4200 | 1.0000 | no |
| pts+reb+ast+tpm | C1_single | F1 | 0.7705 | 0.25 | $50 | flat | $250 | 1y | $708.1 | 0.054 | 1.000 | 0.035 | 0.000 | 0.000 | 0.00000 | 0.305 | 0.4200 | 1.0000 | no |
| pts+reb+ast+tpm | C1_single | F2 | 0.618 | 0.0 | $50 | kelly_0.25 | $250 | 1y | $30535.1 | 0.056 | 0.953 | 0.906 | 0.697 | 0.044 | 0.00000 | 0.743 | 0.4271 | 1.0000 | no |
| pts+reb+ast+tpm | C1_single | F2 | 0.7705 | 0.0 | $25 | kelly_0.25 | $250 | 1y | $163491.2 | 0.068 | 0.933 | 0.932 | 0.932 | 0.891 | 0.00000 | 0.572 | 0.4836 | 1.0000 | no |
| pts+reb+ast+tpm | C1_single | F1 | 0.7705 | 0.0 | $25 | flat | $250 | 1y | $1327.4 | 0.072 | 1.000 | 0.968 | 0.000 | 0.000 | 0.00000 | 0.243 | 0.4974 | 1.0000 | no |
| pts+tpm | C3_stack | F2 | 0.7705 | 0.0 | $50 | flat | $250 | 1y | $4482.5 | 0.079 | 1.000 | 1.000 | 0.000 | 0.000 | 0.00000 | 0.163 | 0.5171 | 1.0000 | no |
| pts+tpm | C3_stack | F1 | 0.7705 | 0.0 | $25 | flat | $250 | 1y | $4595.1 | 0.083 | 1.000 | 1.000 | 0.000 | 0.000 | 0.00000 | 0.172 | 0.5171 | 1.0000 | no |
| pts+tpm | C2_stack | F2 | 0.7705 | 0.0 | $25 | flat | $250 | 1y | $3926.1 | 0.083 | 1.000 | 1.000 | 0.000 | 0.000 | 0.00000 | 0.160 | 0.5171 | 1.0000 | no |
| pts+reb+ast+tpm | C1_single | F1 | 0.618 | 0.0 | $50 | kelly_0.25 | $250 | 1y | $46449.7 | 0.091 | 0.930 | 0.892 | 0.755 | 0.163 | 0.00000 | 0.732 | 0.5359 | 1.0000 | no |
| pts+tpm | C2_stack | F1 | 0.7705 | 0.0 | $25 | flat | $250 | 1y | $3520.5 | 0.092 | 1.000 | 1.000 | 0.000 | 0.000 | 0.00000 | 0.173 | 0.5359 | 1.0000 | no |
| pts+reb+ast+tpm | C1_single | F1 | 0.7705 | 0.0 | $25 | twophase | $250 | 1y | $207290.9 | 0.097 | 0.904 | 0.903 | 0.903 | 0.889 | 0.00000 | 0.543 | 0.5399 | 1.0000 | no |
| pts+reb+ast+tpm | C1_single | F1 | 0.7705 | 0.0 | $25 | kelly_0.25 | $250 | 1y | $210843.5 | 0.100 | 0.902 | 0.900 | 0.900 | 0.888 | 0.00000 | 0.559 | 0.5399 | 1.0000 | no |
| pts+reb+ast+tpm | C1_single | F1 | 0.7705 | 0.25 | $50 | kelly_0.25 | $250 | 1y | $47069.4 | 0.101 | 0.924 | 0.886 | 0.754 | 0.159 | 0.00000 | 0.733 | 0.5399 | 1.0000 | no |
| pts+tpm | rollover_2stage | F1 | 0.7705 | 0.0 | $50 | flat | $250 | 1y | $2339.9 | 0.113 | 1.000 | 1.000 | 0.000 | 0.000 | 0.00000 | 0.247 | 0.5838 | 1.0000 | no |
| pts+reb+ast+tpm | C1_single | F2 | 0.7705 | 0.25 | $25 | flat | $250 | 1y | $537.7 | 0.127 | 1.000 | 0.000 | 0.000 | 0.000 | 0.00000 | 0.432 | 0.6226 | 1.0000 | no |
| pts+reb+tpm | C1_single | F2 | 0.7705 | 0.0 | $10 | flat | $250 | 1y | $787.8 | 0.127 | 1.000 | 0.034 | 0.000 | 0.000 | 0.00000 | 0.266 | 0.6226 | 1.0000 | no |
| pts+reb+ast+tpm | C1_single | F1 | 0.7705 | 0.0 | $25 | ddgov | $250 | 1y | $204574.7 | 0.134 | 0.888 | 0.871 | 0.866 | 0.854 | 0.00000 | 0.469 | 0.6233 | 1.0000 | no |
| pts+reb+ast+tpm | C1_single | F2 | 0.618 | 0.0 | $25 | flat | $250 | 1y | $538.5 | 0.136 | 1.000 | 0.001 | 0.000 | 0.000 | 0.00000 | 0.435 | 0.6233 | 1.0000 | no |
| pts+tpm | C1_single | F1 | 0.7705 | 0.0 | $10 | flat | $250 | 1y | $779.5 | 0.137 | 1.000 | 0.029 | 0.000 | 0.000 | 0.00000 | 0.282 | 0.6233 | 1.0000 | no |
| pts+reb+ast+tpm | C1_single | F1 | 0.7705 | 0.25 | $25 | flat | $250 | 1y | $670.1 | 0.151 | 1.000 | 0.024 | 0.000 | 0.000 | 0.00000 | 0.408 | 0.6605 | 1.0000 | no |
| pts+reb+ast+tpm | C1_single | F1+F2 | 0.618 | 0.0 | $25 | flat | $250 | 3y | $1191.1 | 0.154 | 1.000 | 0.878 | 0.000 | 0.000 | 0.00000 | 0.441 | 0.6605 | 1.0000 | no |
| pts+reb+ast+tpm | C1_single | F1 | 0.618 | 0.0 | $25 | flat | $250 | 1y | $677.3 | 0.158 | 1.000 | 0.031 | 0.000 | 0.000 | 0.00000 | 0.406 | 0.6605 | 1.0000 | no |
| pts+tpm | C1_single | F2 | 0.7705 | 0.0 | $10 | flat | $250 | 1y | $733.2 | 0.160 | 1.000 | 0.013 | 0.000 | 0.000 | 0.00000 | 0.307 | 0.6605 | 1.0000 | no |
| pts+tpm | rollover_2stage | F2 | 0.7705 | 0.0 | $50 | flat | $250 | 1y | $1949.1 | 0.181 | 1.000 | 0.996 | 0.000 | 0.000 | 0.00000 | 0.370 | 0.7319 | 1.0000 | no |
| pts+reb+tpm | C1_single | F1 | 0.7705 | 0.0 | $10 | flat | $250 | 1y | $768.1 | 0.194 | 1.000 | 0.045 | 0.000 | 0.000 | 0.00000 | 0.355 | 0.7677 | 1.0000 | no |
| pts+tpm | rollover_2stage | F1 | 0.7705 | 0.0 | $25 | flat | $250 | 1y | $2260.7 | 0.199 | 1.000 | 1.000 | 0.000 | 0.000 | 0.00000 | 0.320 | 0.7696 | 1.0000 | no |
| pts+tpm | C2_stack | F2 | 0.7705 | 0.0 | $10 | flat | $250 | 1y | $3841.1 | 0.213 | 1.000 | 1.000 | 0.000 | 0.000 | 0.00000 | 0.213 | 0.8070 | 1.0000 | no |
| pts+reb+ast+tpm | C1_single | F1 | 0.7705 | 0.0 | $10 | flat | $250 | 1y | $1263.7 | 0.218 | 1.000 | 0.955 | 0.000 | 0.000 | 0.00000 | 0.357 | 0.8110 | 1.0000 | no |
| pts+reb+ast+tpm | C1_single | F1 | 0.618 | 0.0 | $25 | kelly_0.25 | $250 | 1y | $33061.3 | 0.230 | 0.791 | 0.756 | 0.642 | 0.130 | 0.00000 | 0.766 | 0.8110 | 1.0000 | no |
| pts+reb+ast+tpm | C1_single | F2 | 0.618 | 0.0 | $25 | kelly_0.25 | $250 | 1y | $14293.6 | 0.231 | 0.779 | 0.728 | 0.555 | 0.031 | 0.00000 | 0.790 | 0.8110 | 1.0000 | no |
| pts+reb+ast+tpm | C1_single | F2 | 0.7705 | 0.25 | $25 | kelly_0.25 | $250 | 1y | $12917.5 | 0.233 | 0.775 | 0.730 | 0.544 | 0.029 | 0.00000 | 0.792 | 0.8110 | 1.0000 | no |
| pts+tpm | C3_stack | F2 | 0.7705 | 0.0 | $25 | flat | $250 | 1y | $4350.2 | 0.236 | 1.000 | 1.000 | 0.000 | 0.000 | 0.00000 | 0.219 | 0.8110 | 1.0000 | no |
| pts+reb+ast+tpm | C1_single | F1+F2 | 0.7705 | 0.0 | $10 | flat | $250 | 3y | $2281.1 | 0.240 | 1.000 | 1.000 | 0.000 | 0.000 | 0.00000 | 0.365 | 0.8110 | 1.0000 | no |
| pts+reb+ast+tpm | C1_single | F1 | 0.7705 | 0.25 | $25 | kelly_0.25 | $250 | 1y | $28753.1 | 0.245 | 0.774 | 0.740 | 0.615 | 0.112 | 0.00000 | 0.777 | 0.8151 | 1.0000 | no |
| pts+reb+ast+tpm | C1_single | F2 | 0.7705 | 0.0 | $10 | flat | $250 | 1y | $1004.0 | 0.257 | 1.000 | 0.675 | 0.000 | 0.000 | 0.00000 | 0.357 | 0.8267 | 1.0000 | no |
| pts+tpm | C2_stack | F1 | 0.7705 | 0.0 | $10 | flat | $250 | 1y | $3388.9 | 0.258 | 1.000 | 1.000 | 0.000 | 0.000 | 0.00000 | 0.220 | 0.8267 | 1.0000 | no |
| pts+tpm | C1_single | F1 | 0.7705 | 0.0 | $10 | kelly_0.25 | $250 | 1y | $6418.4 | 0.264 | 0.736 | 0.736 | 0.325 | 0.000 | 0.00000 | 0.350 | 0.8329 | 1.0000 | no |
| pts+reb+tpm | C1_single | F2 | 0.7705 | 0.0 | $10 | kelly_0.25 | $250 | 1y | $94820.5 | 0.270 | 0.730 | 0.730 | 0.729 | 0.448 | 0.00000 | 0.490 | 0.8382 | 1.0000 | no |
| pts+tpm | C1_single | F2 | 0.7705 | 0.0 | $10 | kelly_0.25 | $250 | 1y | $3643.7 | 0.293 | 0.707 | 0.703 | 0.161 | 0.000 | 0.00000 | 0.366 | 0.8922 | 1.0000 | no |
| pts+tpm | rollover_2stage | F1 | 0.7705 | 0.0 | $10 | flat | $250 | 1y | $2152.5 | 0.308 | 1.000 | 1.000 | 0.000 | 0.000 | 0.00000 | 0.407 | 0.9234 | 1.0000 | no |
| pts+tpm | rollover_2stage | F2 | 0.7705 | 0.0 | $25 | flat | $250 | 1y | $1810.6 | 0.317 | 1.000 | 0.993 | 0.000 | 0.000 | 0.00000 | 0.521 | 0.9294 | 1.0000 | no |
| pts+reb+tpm | C1_single | F1 | 0.7705 | 0.0 | $10 | kelly_0.25 | $250 | 1y | $73077.7 | 0.320 | 0.680 | 0.680 | 0.678 | 0.279 | 0.00000 | 0.560 | 0.9294 | 1.0000 | no |
| pts+tpm | C3_stack | F1 | 0.7705 | 0.0 | $10 | flat | $250 | 1y | $4156.9 | 0.333 | 1.000 | 1.000 | 0.000 | 0.000 | 0.00000 | 0.276 | 0.9452 | 1.0000 | no |
| pts+tpm | C3_stack | F2 | 0.7705 | 0.0 | $10 | flat | $250 | 1y | $4143.4 | 0.335 | 1.000 | 1.000 | 0.000 | 0.000 | 0.00000 | 0.265 | 0.9452 | 1.0000 | no |
| pts+tpm | C2_stack | F2 | 0.7705 | 0.0 | $10 | kelly_0.25 | $250 | 1y | $643029.6 | 0.354 | 0.646 | 0.646 | 0.646 | 0.646 | 0.00080 | 0.333 | 0.9831 | 1.0000 | no |
| pts+reb+ast+tpm | C1_single | F1 | 0.618 | 0.0 | $10 | flat | $250 | 1y | $588.0 | 0.359 | 1.000 | 0.023 | 0.000 | 0.000 | 0.00000 | 0.629 | 0.9831 | 1.0000 | no |
| pts+reb+ast+tpm | C1_single | F1 | 0.7705 | 0.25 | $10 | flat | $250 | 1y | $569.0 | 0.378 | 1.000 | 0.022 | 0.000 | 0.000 | 0.00000 | 0.656 | 0.9831 | 1.0000 | no |
| pts+reb+ast+tpm | C1_single | F1 | 0.7705 | 0.0 | $10 | kelly_0.25 | $250 | 1y | $170953.5 | 0.380 | 0.621 | 0.620 | 0.619 | 0.610 | 0.00000 | 0.688 | 0.9831 | 1.0000 | no |
| pts+reb+ast+tpm | C1_single | F1 | 0.7705 | 0.0 | $10 | twophase | $250 | 1y | $168768.9 | 0.380 | 0.620 | 0.620 | 0.620 | 0.611 | 0.00000 | 0.676 | 0.9831 | 1.0000 | no |
| pts+reb+ast+tpm | C1_single | F1+F2 | 0.618 | 0.0 | $10 | flat | $250 | 3y | $1047.0 | 0.384 | 1.000 | 0.859 | 0.000 | 0.000 | 0.00000 | 0.655 | 0.9831 | 1.0000 | no |
| pts+reb+ast+tpm | C1_single | F1 | 0.618 | 0.25 | $50 | flat | $250 | 1y | $128.1 | 0.387 | 0.889 | 0.000 | 0.000 | 0.000 | 0.00000 | 0.814 | 0.9831 | 1.0000 | no |
| pts+reb+ast+tpm | C1_single | F1 | 0.7705 | 0.5 | $50 | flat | $250 | 1y | $127.7 | 0.388 | 0.884 | 0.000 | 0.000 | 0.000 | 0.00000 | 0.819 | 0.9831 | 1.0000 | no |
| pts+reb+ast+tpm | C1_single | F2 | 0.7705 | 0.0 | $10 | kelly_0.25 | $250 | 1y | $126777.4 | 0.401 | 0.599 | 0.599 | 0.599 | 0.565 | 0.00000 | 0.713 | 0.9831 | 1.0000 | no |
| pts+reb+ast+tpm | C1_single | F1+F2 | 0.7705 | 0.0 | $10 | kelly_0.25 | $250 | 3y | $406229.3 | 0.403 | 0.597 | 0.597 | 0.597 | 0.597 | 0.00000 | 0.711 | 0.9831 | 1.0000 | no |
| pts+reb+ast+tpm | C1_single | F2 | 0.7705 | 0.25 | $10 | flat | $250 | 1y | $435.4 | 0.404 | 1.000 | 0.000 | 0.000 | 0.000 | 0.00000 | 0.688 | 0.9831 | 1.0000 | no |
| pts+reb+ast+tpm | C1_single | F2 | 0.7705 | 0.5 | $50 | flat | $250 | 1y | $84.5 | 0.406 | 0.790 | 0.000 | 0.000 | 0.000 | 0.00000 | 0.852 | 1.0000 | 1.0000 | no |
| pts+reb+ast+tpm | C1_single | F1 | 0.7705 | 0.0 | $10 | ddgov | $250 | 1y | $156056.8 | 0.414 | 0.601 | 0.589 | 0.587 | 0.576 | 0.00000 | 0.720 | 0.9863 | 1.0000 | no |
| pts+reb+ast+tpm | C1_single | F2 | 0.618 | 0.25 | $50 | flat | $250 | 1y | $80.9 | 0.417 | 0.786 | 0.000 | 0.000 | 0.000 | 0.00000 | 0.861 | 1.0000 | 1.0000 | no |

## 6. Counterargument assessment
- **Correlation-pricing absorption:** as `alpha_corr` rises, Kalshi prices away more of the true same-player lift `L_train`, raising effective cost (`prod_ask * L_train^alpha / H`) and collapsing edge. At `alpha_corr >= 0.50` combined with `H ~ 0.60`, realized net edge falls below zero for small bankrolls and compounding ruins.
- **Discrete $1-minimum tax:** at B0 in {$10, $25, $50}, $1 minimums and integer-contract rounding create severe ruin risk on K=4 / C=3 stacks even when asymptotic Kelly is positive; ruin concentrates at small B0.

## 7. Verdict
**EDGE:** statistically significant post-fee, post-RFQ edge survives on at least one tested configuration; at least one configuration is feasible (median terminal > B0, P(ruin) < 25%).

## Confidence
- Reproduction (step 1): **high** (replicates parent-study ticket-building with identical seeds).
- Ledger mechanics (step 2): **high** (matches SLQ-018: exact cent-rounded fees, $1 min, integer contracts, liquidity caps, ruin W<$1).
- Stress frontier (step 3): **moderate** (L_train from train-only data; same-player empirical haircut unobservable — 0 same-player fills in real_kalshi_combos.jsonl — so alpha_corr is a stress parameter, not an estimate).
- Bootstrap CIs (step 4): **moderate-high** (B=5000 paths, B=1000 cluster reps; date- and game-clustered).

---
End of report. Research artifact only; not investment advice.