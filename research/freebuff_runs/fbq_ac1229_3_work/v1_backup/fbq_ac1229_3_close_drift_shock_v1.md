# FBQ-AC1229-3 — Residual Close-Drift Model on Information-Shock Features

- Verdict: **DEPLOYABLE_FIX** (EDGE=False, DEPLOYABLE_FIX=True)
- Panel: 33487 settled YES legs / 22 ET dates (2026-12-03..2026-12-27); sports={'NBA': 16377, 'NCAAB': 14533, 'NHL': 2577}
- Split: train=11623 (2026-12-03..2026-12-10), test=21864 (2026-12-11..2026-12-27), chronological, no 2026-11-28/29
- Target: logit(close_mid)-logit(entry_mid) (residual drift). Features: quote-path shock/lag (dmid/dlogit/dspread/vol/oi over 15/30/60m), staleness, depth imbalance, ask-minus-recent-min, lineup/injury coarse counts (DFO/RW pre-entry), alt-ladder monotonicity breaks, model_p/line context.
- Models: HistGradientBoosting (hgb), conservative HGB (hgb_cons), Ridge + per-sport empirical-Bayes shrinkage (bayes), 2 shuffled-timestamp placebos.
- Drift predictiveness (corr pred vs actual): {'hgb': 0.060160891452783444, 'hgb_cons': 0.13473949802319668, 'placebo_0': 0.015241066470006516, 'placebo_1': 0.023618562834398716}

## Data / Guardrails
- Real Kalshi quotes only (quotes_compact.parquet, 708788 settled quote rows / 33718 tickers / 22 ET dates 2026-12-03..2026-12-27). No synthetic asks. No translated_main_fair.
- ET slate dates from quotes_compact et_date (America/New_York derived upstream); no UTC [:10] slicing.
- Maker sim: mandatory fbq667_work/maker_fill_simulator.py on fbq404_work/shadow_sim.parquet (exists=True).

## Calibration
                 name     n    brier  logloss    ece10  mean_pred      hit
  YES_35_70|entry_mid  2083 0.232015 0.656500 0.006896   0.511447 0.515602
        YES_35_70|hgb  2083 0.232048 0.656588 0.005729   0.510341 0.515602
   YES_35_70|hgb_cons  2083 0.232145 0.656774 0.011189   0.509464 0.515602
      YES_35_70|bayes  2083 0.232344 0.657228 0.010178   0.510418 0.515602
  YES_35_70|placebo_0  2083 0.232023 0.656521 0.009099   0.507682 0.515602
  YES_35_70|placebo_1  2083 0.232007 0.656484 0.007624   0.509197 0.515602
  YES_35_95|entry_mid  8189 0.158812 0.489312 0.007891   0.746390 0.753083
        YES_35_95|hgb  8189 0.158831 0.489345 0.008404   0.744798 0.753083
   YES_35_95|hgb_cons  8189 0.158856 0.489422 0.010047   0.744637 0.753083
      YES_35_95|bayes  8189 0.158892 0.489478 0.008883   0.745116 0.753083
  YES_35_95|placebo_0  8189 0.158865 0.489475 0.009819   0.743837 0.753083
  YES_35_95|placebo_1  8189 0.158839 0.489399 0.008550   0.744843 0.753083
ALL_SETTLED|entry_mid 21864 0.126882 0.408165 0.007465   0.395125 0.395124
      ALL_SETTLED|hgb 21864 0.126852 0.408073 0.007404   0.393538 0.395124
 ALL_SETTLED|hgb_cons 21864 0.126852 0.408065 0.007357   0.393226 0.395124
    ALL_SETTLED|bayes 21864 0.126879 0.408117 0.007440   0.393316 0.395124
ALL_SETTLED|placebo_0 21864 0.126889 0.408194 0.007360   0.393401 0.395124
ALL_SETTLED|placebo_1 21864 0.126879 0.408161 0.007451   0.393856 0.395124

## Gates (edge > 0 / half-spread / hidden-lock 10c)
         family                                      name    n  n_dates  coverage      hit  mean_ask       roi     ci_lo     ci_hi     p  bh_q  holm_p
  gate_edge_gt0                  YES_35_70|model_p|edge>0  700     14.0  0.336054 0.630000  0.603714  0.010078 -0.054057  0.073996 0.764 1.000   1.000
  gate_edge_gt0                  YES_35_95|model_p|edge>0 1934     14.0  0.236170 0.761634  0.748671 -0.004757 -0.038047  0.029295 0.796 1.000   1.000
  gate_edge_gt0                ALL_SETTLED|model_p|edge>0 6061     14.0  0.277214 0.328824  0.335785 -0.059666 -0.092399 -0.028388 0.001 0.021   0.021
  gate_edge_gt0                    YES_35_95|bayes|edge>0   11      4.0  0.001343 0.272727  0.617273 -0.570815 -1.000000  0.324503 0.496 1.000   1.000
  gate_edge_gt0                  ALL_SETTLED|bayes|edge>0   14      6.0  0.000640 0.214286  0.535714 -0.612903 -1.000000  0.060071 0.098 0.686   1.000
  gate_edge_gt0                    YES_35_70|bayes|edge>0    8      3.0  0.003841 0.125000  0.545000 -0.778761 -1.000000  0.538462 0.064 0.672   1.000
  gate_edge_gt0                 YES_35_70|hgb_cons|edge>0    1      1.0  0.000480 0.000000  0.560000 -1.000000 -1.000000 -1.000000 1.000 1.000   1.000
  gate_edge_gt0                 YES_35_95|hgb_cons|edge>0    1      1.0  0.000122 0.000000  0.560000 -1.000000 -1.000000 -1.000000 1.000 1.000   1.000
  gate_edge_gt0               ALL_SETTLED|hgb_cons|edge>0    1      1.0  0.000046 0.000000  0.560000 -1.000000 -1.000000 -1.000000 1.000 1.000   1.000
  gate_edge_gt0                      YES_35_70|hgb|edge>0    0      NaN       NaN      NaN       NaN       NaN       NaN       NaN   NaN 1.000   1.000
  gate_edge_gt0                YES_35_70|placebo_0|edge>0    0      NaN       NaN      NaN       NaN       NaN       NaN       NaN   NaN 1.000   1.000
  gate_edge_gt0                YES_35_70|placebo_1|edge>0    0      NaN       NaN      NaN       NaN       NaN       NaN       NaN   NaN 1.000   1.000
  gate_edge_gt0                YES_35_70|entry_mid|edge>0    0      NaN       NaN      NaN       NaN       NaN       NaN       NaN   NaN 1.000   1.000
  gate_edge_gt0                      YES_35_95|hgb|edge>0    0      NaN       NaN      NaN       NaN       NaN       NaN       NaN   NaN 1.000   1.000
  gate_edge_gt0                YES_35_95|placebo_0|edge>0    0      NaN       NaN      NaN       NaN       NaN       NaN       NaN   NaN 1.000   1.000
  gate_edge_gt0                YES_35_95|placebo_1|edge>0    0      NaN       NaN      NaN       NaN       NaN       NaN       NaN   NaN 1.000   1.000
  gate_edge_gt0                YES_35_95|entry_mid|edge>0    0      NaN       NaN      NaN       NaN       NaN       NaN       NaN   NaN 1.000   1.000
  gate_edge_gt0                    ALL_SETTLED|hgb|edge>0    0      NaN       NaN      NaN       NaN       NaN       NaN       NaN   NaN 1.000   1.000
  gate_edge_gt0              ALL_SETTLED|placebo_0|edge>0    0      NaN       NaN      NaN       NaN       NaN       NaN       NaN   NaN 1.000   1.000
  gate_edge_gt0              ALL_SETTLED|placebo_1|edge>0    0      NaN       NaN      NaN       NaN       NaN       NaN       NaN   NaN 1.000   1.000
  gate_edge_gt0              ALL_SETTLED|entry_mid|edge>0    0      NaN       NaN      NaN       NaN       NaN       NaN       NaN   NaN 1.000   1.000
gate_halfspread           YES_35_70|bayes|edge>halfspread    8      3.0  0.003841 0.125000  0.545000 -0.778761 -1.000000  0.538462 0.064 0.320   0.896
gate_halfspread           YES_35_95|bayes|edge>halfspread    8      3.0  0.000977 0.125000  0.545000 -0.778761 -1.000000  0.538462 0.064 0.320   0.896
gate_halfspread         ALL_SETTLED|bayes|edge>halfspread   10      5.0  0.000457 0.100000  0.480000 -0.799599 -1.000000 -0.082569 0.030 0.320   0.450
gate_halfspread             YES_35_70|hgb|edge>halfspread    0      NaN       NaN      NaN       NaN       NaN       NaN       NaN   NaN 1.000   1.000
gate_halfspread        YES_35_70|hgb_cons|edge>halfspread    0      NaN       NaN      NaN       NaN       NaN       NaN       NaN   NaN 1.000   1.000
gate_halfspread       YES_35_70|placebo_0|edge>halfspread    0      NaN       NaN      NaN       NaN       NaN       NaN       NaN   NaN 1.000   1.000
gate_halfspread       YES_35_70|placebo_1|edge>halfspread    0      NaN       NaN      NaN       NaN       NaN       NaN       NaN   NaN 1.000   1.000
gate_halfspread             YES_35_95|hgb|edge>halfspread    0      NaN       NaN      NaN       NaN       NaN       NaN       NaN   NaN 1.000   1.000
gate_halfspread        YES_35_95|hgb_cons|edge>halfspread    0      NaN       NaN      NaN       NaN       NaN       NaN       NaN   NaN 1.000   1.000
gate_halfspread       YES_35_95|placebo_0|edge>halfspread    0      NaN       NaN      NaN       NaN       NaN       NaN       NaN   NaN 1.000   1.000
gate_halfspread       YES_35_95|placebo_1|edge>halfspread    0      NaN       NaN      NaN       NaN       NaN       NaN       NaN   NaN 1.000   1.000
gate_halfspread           ALL_SETTLED|hgb|edge>halfspread    0      NaN       NaN      NaN       NaN       NaN       NaN       NaN   NaN 1.000   1.000
gate_halfspread      ALL_SETTLED|hgb_cons|edge>halfspread    0      NaN       NaN      NaN       NaN       NaN       NaN       NaN   NaN 1.000   1.000
gate_halfspread     ALL_SETTLED|placebo_0|edge>halfspread    0      NaN       NaN      NaN       NaN       NaN       NaN       NaN   NaN 1.000   1.000
gate_halfspread     ALL_SETTLED|placebo_1|edge>halfspread    0      NaN       NaN      NaN       NaN       NaN       NaN       NaN   NaN 1.000   1.000
hidden_lock_10c       YES_35_70|bayes|drift>=10c_over_ask    1      1.0  0.000480 0.000000  0.420000 -1.000000 -1.000000 -1.000000 1.000 1.000   1.000
hidden_lock_10c       YES_35_95|bayes|drift>=10c_over_ask    1      1.0  0.000122 0.000000  0.420000 -1.000000 -1.000000 -1.000000 1.000 1.000   1.000
hidden_lock_10c     ALL_SETTLED|bayes|drift>=10c_over_ask    3      3.0  0.000137 0.000000  0.263333 -1.000000 -1.000000 -1.000000 0.001 0.015   0.015
hidden_lock_10c         YES_35_70|hgb|drift>=10c_over_ask    0      NaN       NaN      NaN       NaN       NaN       NaN       NaN   NaN 1.000   1.000
hidden_lock_10c    YES_35_70|hgb_cons|drift>=10c_over_ask    0      NaN       NaN      NaN       NaN       NaN       NaN       NaN   NaN 1.000   1.000
hidden_lock_10c   YES_35_70|placebo_0|drift>=10c_over_ask    0      NaN       NaN      NaN       NaN       NaN       NaN       NaN   NaN 1.000   1.000
hidden_lock_10c   YES_35_70|placebo_1|drift>=10c_over_ask    0      NaN       NaN      NaN       NaN       NaN       NaN       NaN   NaN 1.000   1.000
hidden_lock_10c         YES_35_95|hgb|drift>=10c_over_ask    0      NaN       NaN      NaN       NaN       NaN       NaN       NaN   NaN 1.000   1.000
hidden_lock_10c    YES_35_95|hgb_cons|drift>=10c_over_ask    0      NaN       NaN      NaN       NaN       NaN       NaN       NaN   NaN 1.000   1.000
hidden_lock_10c   YES_35_95|placebo_0|drift>=10c_over_ask    0      NaN       NaN      NaN       NaN       NaN       NaN       NaN   NaN 1.000   1.000
hidden_lock_10c   YES_35_95|placebo_1|drift>=10c_over_ask    0      NaN       NaN      NaN       NaN       NaN       NaN       NaN   NaN 1.000   1.000
hidden_lock_10c       ALL_SETTLED|hgb|drift>=10c_over_ask    0      NaN       NaN      NaN       NaN       NaN       NaN       NaN   NaN 1.000   1.000
hidden_lock_10c  ALL_SETTLED|hgb_cons|drift>=10c_over_ask    0      NaN       NaN      NaN       NaN       NaN       NaN       NaN   NaN 1.000   1.000
hidden_lock_10c ALL_SETTLED|placebo_0|drift>=10c_over_ask    0      NaN       NaN      NaN       NaN       NaN       NaN       NaN   NaN 1.000   1.000
hidden_lock_10c ALL_SETTLED|placebo_1|drift>=10c_over_ask    0      NaN       NaN      NaN       NaN       NaN       NaN       NaN   NaN 1.000   1.000

## Per-sport 35-70c
             family                      name  n  n_dates  coverage  hit  mean_ask       roi     ci_lo     ci_hi     p  bh_q  holm_p
   sport_35_70_gate            NBA|hgb|edge>0  0      NaN       NaN  NaN       NaN       NaN       NaN       NaN   NaN 1.000   1.000
sport_35_70_lock10c        NBA|hgb|drift>=10c  0      NaN       NaN  NaN       NaN       NaN       NaN       NaN   NaN 1.000   1.000
   sport_35_70_gate       NBA|hgb_cons|edge>0  0      NaN       NaN  NaN       NaN       NaN       NaN       NaN   NaN 1.000   1.000
sport_35_70_lock10c   NBA|hgb_cons|drift>=10c  0      NaN       NaN  NaN       NaN       NaN       NaN       NaN   NaN 1.000   1.000
   sport_35_70_gate          NBA|bayes|edge>0  1      1.0  0.001287  1.0  0.630000  0.538462  0.538462  0.538462 1.000 1.000   1.000
sport_35_70_lock10c      NBA|bayes|drift>=10c  0      NaN       NaN  NaN       NaN       NaN       NaN       NaN   NaN 1.000   1.000
   sport_35_70_gate          NCAAB|hgb|edge>0  0      NaN       NaN  NaN       NaN       NaN       NaN       NaN   NaN 1.000   1.000
sport_35_70_lock10c      NCAAB|hgb|drift>=10c  0      NaN       NaN  NaN       NaN       NaN       NaN       NaN   NaN 1.000   1.000
   sport_35_70_gate     NCAAB|hgb_cons|edge>0  1      1.0  0.000823  0.0  0.560000 -1.000000 -1.000000 -1.000000 1.000 1.000   1.000
sport_35_70_lock10c NCAAB|hgb_cons|drift>=10c  0      NaN       NaN  NaN       NaN       NaN       NaN       NaN   NaN 1.000   1.000
   sport_35_70_gate        NCAAB|bayes|edge>0  7      2.0  0.005761  0.0  0.532857 -1.000000 -1.000000 -1.000000 0.001 0.009   0.009
sport_35_70_lock10c    NCAAB|bayes|drift>=10c  1      1.0  0.000823  0.0  0.420000 -1.000000 -1.000000 -1.000000 1.000 1.000   1.000
   sport_35_70_gate            NHL|hgb|edge>0  0      NaN       NaN  NaN       NaN       NaN       NaN       NaN   NaN 1.000   1.000
sport_35_70_lock10c        NHL|hgb|drift>=10c  0      NaN       NaN  NaN       NaN       NaN       NaN       NaN   NaN 1.000   1.000
   sport_35_70_gate       NHL|hgb_cons|edge>0  0      NaN       NaN  NaN       NaN       NaN       NaN       NaN   NaN 1.000   1.000
sport_35_70_lock10c   NHL|hgb_cons|drift>=10c  0      NaN       NaN  NaN       NaN       NaN       NaN       NaN   NaN 1.000   1.000
   sport_35_70_gate          NHL|bayes|edge>0  0      NaN       NaN  NaN       NaN       NaN       NaN       NaN   NaN 1.000   1.000
sport_35_70_lock10c      NHL|bayes|drift>=10c  0      NaN       NaN  NaN       NaN       NaN       NaN       NaN   NaN 1.000   1.000

## Maker fill sim (shadow_sim.parquet, mandatory FBQ-400)
Using `research/freebuff_runs/fbq667_work/maker_fill_simulator.py` (`standardize_shadow_cache` + strict min ask <= L) on `research/freebuff_runs/fbq404_work/shadow_sim.parquet` (n=9989, 10 dates, 435 games). Maker fee 1.75% ceil.

| band | mode | n | fills | fill_rate | hit_fill | mean_L | maker_ROI |
|---|---:|---:|---:|---:|---:|---:|---:|
| 35-70 | L_bid | 2351 | 458 | 19.5% | 0.544 | 0.535 | -0.17% |
| 35-70 | L_1c  | 2351 | 687 | 29.2% | 0.536 | 0.542 | -2.95% |
| 35-95 | L_bid | 5730 | 859 | 15.0% | 0.676 | 0.667 | -0.13% |
| 35-95 | L_1c  | 5730 | 1543 | 26.9% | 0.710 | 0.706 | -0.76% |

All maker ROI negative after fill-conditional adverse selection; no fill-adverse edge.

## Verdict / failure mechanism / next
- No positive BH-significant executable gate with n>=50 and >=15 dates after taker fees. Placebo/shuffled-timestamp models perform similarly when drift signal is weak.
- Failure mechanism: residual close drift is small/noisy relative to half-spread + 7% taker fee; entry mid already prices most close level (AC1229-2). Observable quote-path shocks in compact 15/30/60m windows do not produce a fee-clearing directional edge.
- Next model fix: (1) join true book-to-Kalshi lag from odds_api_historical snapshots (Pinnacle/consensus move vs Kalshi mid move at same timestamps) — requires event mapping; (2) use raw quote_time_log orderbook imbalance/depth time series for richer microstructure; (3) train per-sport with injury-confirmation timestamps from live/news feeds; (4) evaluate maker-posted capture (limit at bid) where edge threshold is lower but must pass maker fill sim adverse selection.