# FBQ-633: Exact Arithmetic Containment #5: NCAAB Exact Parity (Score_A + Score_B = Margin mod 2) + Close-Game Foul-Extension Margin x Total PMF

Seed=6332026 B=2000 study=FBQ-633

## Data

- games=27422 parity_violations=0
- close_games=2537 jump_support=[6, 8, 10, 12, 14] wc=0.0925
- pmf cells=6476 p(m>0)=0.6765

## OOS folds (vs B1_market_close baseline; Brier/log-loss over game outcomes)

| fold | n_train | n_test | brier_base | brier_model | d_brier | CI_brier | p_brier | BH q_brier |
|---|---|---|---|---|---|---|---|---|
| F1 | 6070 | 6281 | 0.2206 | 0.2206 | 0.000000 | [0.0000, 0.0000] | 0.0005 | [0.0005, 0.0005] |
| F2 | 12351 | 6365 | 0.2210 | 0.2210 | 0.000000 | [0.0000, 0.0000] | 0.0005 | [0.0005, 0.0005] |

## Creative candidate variable WF test (ET game hour, 3h buckets)

- F1: brier_base=0.2206 brier_hour=0.2208 d=0.000254 ci=[-0.0000, 0.0005] p=0.0315
- F2: brier_base=0.2210 brier_hour=0.2215 d=0.000543 ci=[0.0002, 0.0009] p=0.0030

## F3 (real Kalshi NCAAB spread/total quotes, ET slate_date, Nov 28-29 excluded)

- rows=338947 games=726 dates=19 min_dates_ok=True min_legs_ok=True
- roi_ask=-0.0529 ci_ask=[-0.0540, -0.0518] p_ask=0.0005
- roi_mid=0.1991 ci_mid=[0.1795, 0.2193] p_mid=1.0000
- bench n_matched=235027 brier_base=0.3657 brier_model=0.1811 d_brier=-0.184663 ci_brier=[-0.1965, -0.1734] p_brier=1.0000

## Maker fill-conditional sim (shadow_sim.parquet, NCAAB; cell_stats, B=2000, gid/date clustered)

| variant | series | side | n | n_fill | fill_rate | y_all | y_fill | y_unf | adverse_vs_unfilled | roi_fill_ceil | p(BH) |
|---|---|---|---|---|---|---|---|---|---|---|
| bid | KXNCAAMBGAME | no | 181 | 16 | 0.0884 | 0.1823 | 0.3125 | 0.1697 | 0.1428 | -0.0476 | 0.8456 |
| bid | KXNCAAMBGAME | yes | 207 | 18 | 0.0870 | 0.8406 | 0.6667 | 0.8571 | -0.1905 | -0.0603 | 0.8456 |
| bid | KXNCAAMBSPREAD | no | 880 | 129 | 0.1466 | 0.5432 | 0.6279 | 0.5286 | 0.0993 | 0.0475 | 0.7064 |
| bid | KXNCAAMBSPREAD | yes | 863 | 117 | 0.1356 | 0.4832 | 0.6068 | 0.4638 | 0.1430 | 0.1829 | 0.3958 |
| bid | KXNCAAMBTOTAL | no | 887 | 112 | 0.1263 | 0.5445 | 0.3750 | 0.5690 | -0.1940 | -0.1489 | 0.8991 |
| bid | KXNCAAMBTOTAL | yes | 871 | 94 | 0.1079 | 0.4753 | 0.5957 | 0.4607 | 0.1350 | 0.1417 | 0.5317 |
| bid1c | KXNCAAMBGAME | no | 181 | 17 | 0.0939 | 0.1823 | 0.3529 | 0.1646 | 0.1883 | 0.0471 | 0.8456 |
| bid1c | KXNCAAMBGAME | yes | 207 | 19 | 0.0918 | 0.8406 | 0.6316 | 0.8617 | -0.2301 | -0.0984 | 0.8666 |
| bid1c | KXNCAAMBSPREAD | no | 880 | 218 | 0.2477 | 0.5432 | 0.5780 | 0.5317 | 0.0463 | -0.0156 | 0.8456 |
| bid1c | KXNCAAMBSPREAD | yes | 863 | 219 | 0.2538 | 0.4832 | 0.5708 | 0.4534 | 0.1174 | 0.1141 | 0.3958 |
| bid1c | KXNCAAMBTOTAL | no | 887 | 219 | 0.2469 | 0.5445 | 0.4064 | 0.5898 | -0.1834 | -0.1059 | 0.8991 |
| bid1c | KXNCAAMBTOTAL | yes | 871 | 161 | 0.1848 | 0.4753 | 0.5342 | 0.4620 | 0.0722 | 0.0651 | 0.7064 |

## Guardrails (CoS-064)

- translated_main_fair / zero-vig synthetic rows used=0 (real-vig consensus_main / real Kalshi asks only)
- ET slate_date joins (UTC -> America/New_York); raw UTC timestamp slicing never used
- F3 coverage: >= 15 ET dates and >= 23000 legs enforced
- read-only research only; no SQLite writes; no master.db/pm.db/snapshots.db access

## Verdict

- verdict=NO EDGE EDGE=False DEPLOYABLE_FIX=False

