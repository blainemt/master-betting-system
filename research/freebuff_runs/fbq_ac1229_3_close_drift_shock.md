# FBQ-AC1229-3 — Residual Close-Drift Model on Information-Shock Features

- **Verdict: NO_EDGE** (`EDGE=False`, `DEPLOYABLE_FIX=False`)
- Panel (Track K): 30,305 settled YES tickers → 60,610 both-side legs; cutoff ET ≤ 2026-12-26; pooled OOS 48,340 legs / 15 ET dates. Sports (legs): {'NBA': 30092, 'NCAAB': 25690, 'NHL': 4828}.
- Target: `logit(close_mid) − logit(entry_mid)` (side-oriented). Entry ≈120 min to tip. Walk-forward folds: [{'fold': 1, 'train_n': 12270, 'test_n': 5942, 'test_dates': ['2026-12-07', '2026-12-08', '2026-12-09']}, {'fold': 2, 'train_n': 18212, 'test_n': 12204, 'test_dates': ['2026-12-10', '2026-12-11', '2026-12-12']}, {'fold': 3, 'train_n': 30416, 'test_n': 9594, 'test_dates': ['2026-12-13', '2026-12-16', '2026-12-17']}, {'fold': 4, 'train_n': 40010, 'test_n': 16704, 'test_dates': ['2026-12-18', '2026-12-21', '2026-12-22', '2026-12-23']}, {'fold': 5, 'train_n': 56714, 'test_n': 3896, 'test_dates': ['2026-12-25', '2026-12-26']}]
- Drift corr (pred vs actual, pooled OOS): {'lgbm': 0.2523956941054548, 'catboost': 0.2438756868430051, 'hgb_mono': 0.2067929450476901, 'bayes': 0.1831527441736668, 'placebo_0': 0.03406066143639145, 'placebo_1': 0.04013216295242973}

## Models, features & entry gates
- Models (4 + 2 placebos): `lgbm` LightGBM, `catboost` CatBoost, `hgb_mono` monotone-constrained HistGBDT (`MONO_SIGN`: book-lag & depth-imbalance +, Kalshi path moves −), `bayes` Ridge + per-sport empirical-Bayes residual shrinkage `w=n/(n+200)` (≥50 rows/sport), `placebo_0/1` LGBM on target **shuffled within (et_date × side)** in train only — preserves date/side structure, destroys the feature→drift link (shuffled-timestamp analog).
- Features (77 numeric + 5 categorical, all entry-time, no leakage): Kalshi self-path 15/30/60m mid/ask/bid/spread/vol/OI moves, **quote staleness `sec_since_mid_change`**, quote counts & path span, **depth imbalance** + bid/ask sizes, sharp-book devig move & book-to-Kalshi lag 15/30/60m (Pinnacle/consensus), DFO injury/goalie status timing (≤ entry), RW proj-minutes redistribution delta, **alt-ladder monotonicity break** amount/flag, model-vs-mid context, line/rank/minutes, ET hour.
- Drift-implied close probabilities are Platt-calibrated on game-grouped train OOF; **raw `model_p` is never traded** (diagnostic baseline only, `gate_diag` family excluded from promotion).
- **Gate `edge>0`** = `p_cal − ask − ceil(7%·ask·(1−ask)·100)/100 > 0` ⟺ predicted drift from entry mid exceeds **half-spread + exact ceil taker fee** (the spec entry rule, since ask = mid + half-spread). **Gate `edge>halfspread`** = drift exceeds 2·half-spread + fee (strict variant). **`hidden_lock10`** = `(p_cal − ask)·100 ≥ +10c` AND `edge>0`.
- Promotion bar (any gate): n>=50 & n_dates>=15 & roi>0 & ci_lo>0 & bh_q<=0.05 & holm_p<=0.05.

## Calibration (BAND35_95, pooled OOS)
               name     n    brier  logloss    ece10  mean_pred      hit
BAND35_95|entry_mid 23035 0.149355 0.467227 0.006818   0.773931 0.778641
     BAND35_95|lgbm 23035 0.149263 0.466982 0.006564   0.777148 0.778641
 BAND35_95|catboost 23035 0.149209 0.466870 0.006236   0.777308 0.778641
 BAND35_95|hgb_mono 23035 0.149274 0.467036 0.006200   0.777173 0.778641
    BAND35_95|bayes 23035 0.149155 0.466746 0.005849   0.777358 0.778641
BAND35_95|placebo_0 23035 0.149328 0.467165 0.006857   0.777445 0.778641
BAND35_95|placebo_1 23035 0.149309 0.467115 0.006888   0.777541 0.778641
BAND35_70|entry_mid  4798 0.230248 0.652851 0.008112   0.534339 0.533556
     BAND35_70|lgbm  4798 0.229975 0.652283 0.010012   0.534599 0.533556
 BAND35_70|catboost  4798 0.229916 0.652091 0.006389   0.534822 0.533556
 BAND35_70|hgb_mono  4798 0.230125 0.652609 0.007071   0.534805 0.533556
    BAND35_70|bayes  4798 0.229676 0.651639 0.007788   0.535153 0.533556
BAND35_70|placebo_0  4798 0.230286 0.652935 0.006933   0.535185 0.533556
BAND35_70|placebo_1  4798 0.230174 0.652716 0.009098   0.535228 0.533556
      ALL|entry_mid 48340 0.127954 0.411557 0.006345   0.500000 0.500000
           ALL|lgbm 48340 0.127867 0.411265 0.005154   0.499992 0.500000
       ALL|catboost 48340 0.127834 0.411220 0.005014   0.500013 0.500000
       ALL|hgb_mono 48340 0.127877 0.411323 0.005065   0.499996 0.500000
          ALL|bayes 48340 0.127821 0.411169 0.004612   0.499999 0.500000
      ALL|placebo_0 48340 0.127929 0.411463 0.005725   0.500008 0.500000
      ALL|placebo_1 48340 0.127925 0.411457 0.005475   0.500084 0.500000

Calibration detail vs entry_mid: {'lgbm': {'brier_model': 0.14926309003431598, 'brier_entry': 0.1493545517690471, 'delta': -9.146173473112418e-05}, 'catboost': {'brier_model': 0.14920943041626253, 'brier_entry': 0.1493545517690471, 'delta': -0.00014512135278457738}, 'hgb_mono': {'brier_model': 0.14927368774296856, 'brier_entry': 0.1493545517690471, 'delta': -8.086402607854204e-05}, 'bayes': {'brier_model': 0.1491546900059321, 'brier_entry': 0.1493545517690471, 'delta': -0.00019986176311501125}}. DEPLOYABLE_FIX requires incremental Brier win >0.0005 vs entry_mid (calibration-only reuse); raw `model_p` is diagnostic only and never traded.

## Taker gates (real asks, exact ceil 7% fee; promotion needs n≥50, dates≥15, CI_lo>0, BH≤0.05, Holm≤0.05)
         family                                name  n  n_dates  n_games  coverage      hit  mean_ask       roi     ci_lo     ci_hi        p     bh_q   holm_p
     gate_edge0          BAND35_70|placebo_1|edge>0  1      1.0      1.0  0.000208 1.000000  0.670000  0.449275  0.449275  0.449275 1.000000 1.000000 1.000000
     gate_edge0               YES35_95|bayes|edge>0 14      4.0     14.0  0.001556 0.785714  0.545000  0.390645 -0.038462  0.710335 0.079960 0.959520 1.000000
     gate_edge0           YES35_95|placebo_1|edge>0  2      1.0      1.0  0.000222 1.000000  0.770000  0.273885  0.273885  0.273885 1.000000 1.000000 1.000000
     gate_edge0           BAND35_70|catboost|edge>0 13      4.0      8.0  0.002709 0.615385  0.518462  0.142857 -0.430740  0.543223 0.568716 1.000000 1.000000
     gate_edge0                YES35_95|lgbm|edge>0 25      8.0     19.0  0.002778 0.640000  0.542800  0.138790 -0.190311  0.560468 0.457771 1.000000 1.000000
     gate_edge0                ALL|placebo_0|edge>0  1      1.0      1.0  0.000021 1.000000  0.870000  0.136364  0.136364  0.136364 1.000000 1.000000 1.000000
     gate_edge0          BAND35_95|placebo_0|edge>0  1      1.0      1.0  0.000043 1.000000  0.870000  0.136364  0.136364  0.136364 1.000000 1.000000 1.000000
     gate_edge0           YES35_95|placebo_0|edge>0  1      1.0      1.0  0.000111 1.000000  0.870000  0.136364  0.136364  0.136364 1.000000 1.000000 1.000000
     gate_edge0              BAND35_95|bayes|edge>0 45     10.0     31.0  0.001954 0.711111  0.612222  0.127555 -0.138417  0.352346 0.318841 1.000000 1.000000
     gate_edge0                    ALL|bayes|edge>0 49     10.0     32.0  0.001014 0.673469  0.583673  0.118644 -0.131944  0.339798 0.294853 1.000000 1.000000
     gate_edge0              BAND35_70|bayes|edge>0 36      9.0     27.0  0.007503 0.638889  0.552222  0.116505 -0.251705  0.411719 0.491754 1.000000 1.000000
     gate_edge0            YES35_95|hgb_mono|edge>0 18      7.0     14.0  0.002000 0.722222  0.634444  0.107325 -0.236641  0.662102 0.592704 1.000000 1.000000
     gate_edge0           BAND35_70|hgb_mono|edge>0 49     12.0     32.0  0.010213 0.612245  0.539184  0.094891 -0.175633  0.350939 0.532734 1.000000 1.000000
     gate_edge0                 ALL|hgb_mono|edge>0 72     12.0     39.0  0.001489 0.611111  0.546389  0.080816 -0.114005  0.269040 0.439780 1.000000 1.000000
     gate_edge0           BAND35_95|hgb_mono|edge>0 61     12.0     35.0  0.002648 0.655738  0.594262  0.069233 -0.130230  0.294197 0.542729 1.000000 1.000000
     gate_edge0           BAND35_95|catboost|edge>0 15      5.0     10.0  0.000651 0.600000  0.553333  0.046512 -0.489204  0.450762 0.869565 1.000000 1.000000
     gate_edge0               BAND35_70|lgbm|edge>0 62     12.0     41.0  0.012922 0.564516  0.527581  0.030928 -0.210059  0.262628 0.813593 1.000000 1.000000
     gate_edge0               BAND35_95|lgbm|edge>0 76     14.0     50.0  0.003299 0.605263  0.582763  0.006344 -0.187372  0.178734 0.959520 1.000000 1.000000
     gate_edge0                     ALL|lgbm|edge>0 90     14.0     53.0  0.001862 0.544444  0.532667 -0.012296 -0.204252  0.177215 0.909545 1.000000 1.000000
     gate_edge0                 ALL|catboost|edge>0 18      5.0     10.0  0.000372 0.500000  0.497778 -0.033298 -0.498181  0.320584 0.870565 1.000000 1.000000
     gate_edge0                ALL|placebo_1|edge>0  3      1.0      2.0  0.000062 0.666667  0.790000 -0.170124 -1.000000  0.273885 1.000000 1.000000 1.000000
     gate_edge0          BAND35_95|placebo_1|edge>0  3      1.0      2.0  0.000130 0.666667  0.790000 -0.170124 -1.000000  0.273885 1.000000 1.000000 1.000000
     gate_edge0            YES35_95|catboost|edge>0  3      2.0      2.0  0.000333 0.000000  0.470000 -1.000000 -1.000000 -1.000000 0.001000 0.023988 0.023988
     gate_edge0          BAND35_70|placebo_0|edge>0  0      0.0      0.0  0.000000      NaN       NaN       NaN       NaN       NaN 1.000000 1.000000 1.000000
gate_halfspread      YES35_95|bayes|edge>halfspread  2      2.0      2.0  0.000222 1.000000  0.520000  0.851852  0.785714  0.923077 0.001000 0.011994 0.023988
gate_halfspread           ALL|bayes|edge>halfspread 16      6.0     11.0  0.000331 0.750000  0.591875  0.228250 -0.234947  0.829268 0.323838 1.000000 1.000000
gate_halfspread      BAND35_95|lgbm|edge>halfspread 33      9.0     21.0  0.001433 0.636364  0.516061  0.187111 -0.119727  0.473889 0.306847 1.000000 1.000000
gate_halfspread      BAND35_70|lgbm|edge>halfspread 33      9.0     21.0  0.006878 0.636364  0.516061  0.187111 -0.119727  0.473889 0.306847 1.000000 1.000000
gate_halfspread     BAND35_95|bayes|edge>halfspread 15      5.0     10.0  0.000651 0.733333  0.608667  0.168969 -0.282559  0.671309 0.453773 1.000000 1.000000
gate_halfspread     BAND35_70|bayes|edge>halfspread 12      5.0      9.0  0.002501 0.666667  0.555833  0.157742 -0.445061  0.771337 0.606697 1.000000 1.000000
gate_halfspread       YES35_95|lgbm|edge>halfspread 14      5.0     10.0  0.001556 0.571429  0.482857  0.136364 -0.426146  0.916933 0.668666 1.000000 1.000000
gate_halfspread  BAND35_95|catboost|edge>halfspread 11      3.0      6.0  0.000478 0.636364  0.544545  0.127214 -0.505927  0.529721 0.597701 1.000000 1.000000
gate_halfspread        ALL|hgb_mono|edge>halfspread 35      9.0     20.0  0.000724 0.600000  0.516286  0.120598 -0.226523  0.448478 0.506747 1.000000 1.000000
gate_halfspread  BAND35_70|catboost|edge>halfspread 10      3.0      5.0  0.002084 0.600000  0.523000  0.104972 -1.000000  0.562500 0.758621 1.000000 1.000000
gate_halfspread  BAND35_70|hgb_mono|edge>halfspread 23      8.0     14.0  0.004794 0.565217  0.499130  0.088777 -0.683068  0.501989 0.848576 1.000000 1.000000
gate_halfspread   YES35_95|hgb_mono|edge>halfspread  9      5.0      7.0  0.001000 0.666667  0.596667  0.084991 -0.531359  0.852139 0.825587 1.000000 1.000000
gate_halfspread            ALL|lgbm|edge>halfspread 42     11.0     25.0  0.000869 0.523810  0.465000  0.080550 -0.208594  0.356658 0.584708 1.000000 1.000000
gate_halfspread  BAND35_95|hgb_mono|edge>halfspread 29      8.0     17.0  0.001259 0.620690  0.563103  0.066351 -0.396716  0.390638 0.820590 1.000000 1.000000
gate_halfspread        ALL|catboost|edge>halfspread 13      3.0      6.0  0.000269 0.538462  0.499231  0.037037 -0.538106  0.371742 0.829585 1.000000 1.000000
gate_halfspread   YES35_95|catboost|edge>halfspread  3      2.0      2.0  0.000333 0.000000  0.470000 -1.000000 -1.000000 -1.000000 0.001000 0.011994 0.023988
gate_halfspread       ALL|placebo_0|edge>halfspread  0      0.0      0.0  0.000000      NaN       NaN       NaN       NaN       NaN 1.000000 1.000000 1.000000
gate_halfspread       ALL|placebo_1|edge>halfspread  0      0.0      0.0  0.000000      NaN       NaN       NaN       NaN       NaN 1.000000 1.000000 1.000000
gate_halfspread BAND35_95|placebo_0|edge>halfspread  0      0.0      0.0  0.000000      NaN       NaN       NaN       NaN       NaN 1.000000 1.000000 1.000000
gate_halfspread BAND35_95|placebo_1|edge>halfspread  0      0.0      0.0  0.000000      NaN       NaN       NaN       NaN       NaN 1.000000 1.000000 1.000000
gate_halfspread  YES35_95|placebo_0|edge>halfspread  0      0.0      0.0  0.000000      NaN       NaN       NaN       NaN       NaN 1.000000 1.000000 1.000000
gate_halfspread  YES35_95|placebo_1|edge>halfspread  0      0.0      0.0  0.000000      NaN       NaN       NaN       NaN       NaN 1.000000 1.000000 1.000000
gate_halfspread BAND35_70|placebo_0|edge>halfspread  0      0.0      0.0  0.000000      NaN       NaN       NaN       NaN       NaN 1.000000 1.000000 1.000000
gate_halfspread BAND35_70|placebo_1|edge>halfspread  0      0.0      0.0  0.000000      NaN       NaN       NaN       NaN       NaN 1.000000 1.000000 1.000000
  hidden_lock10           BAND35_95|lgbm|drift>=10c  1      1.0      1.0  0.000043 0.000000  0.640000 -1.000000 -1.000000 -1.000000 1.000000 1.000000 1.000000
  hidden_lock10       BAND35_95|hgb_mono|drift>=10c  1      1.0      1.0  0.000043 0.000000  0.640000 -1.000000 -1.000000 -1.000000 1.000000 1.000000 1.000000
  hidden_lock10           BAND35_70|lgbm|drift>=10c  1      1.0      1.0  0.000208 0.000000  0.640000 -1.000000 -1.000000 -1.000000 1.000000 1.000000 1.000000
  hidden_lock10       BAND35_70|hgb_mono|drift>=10c  1      1.0      1.0  0.000208 0.000000  0.640000 -1.000000 -1.000000 -1.000000 1.000000 1.000000 1.000000
  hidden_lock10       BAND35_95|catboost|drift>=10c  0      0.0      0.0  0.000000      NaN       NaN       NaN       NaN       NaN 1.000000 1.000000 1.000000
  hidden_lock10          BAND35_95|bayes|drift>=10c  0      0.0      0.0  0.000000      NaN       NaN       NaN       NaN       NaN 1.000000 1.000000 1.000000
  hidden_lock10      BAND35_95|placebo_0|drift>=10c  0      0.0      0.0  0.000000      NaN       NaN       NaN       NaN       NaN 1.000000 1.000000 1.000000
  hidden_lock10      BAND35_95|placebo_1|drift>=10c  0      0.0      0.0  0.000000      NaN       NaN       NaN       NaN       NaN 1.000000 1.000000 1.000000
  hidden_lock10            YES35_95|lgbm|drift>=10c  0      0.0      0.0  0.000000      NaN       NaN       NaN       NaN       NaN 1.000000 1.000000 1.000000
  hidden_lock10        YES35_95|catboost|drift>=10c  0      0.0      0.0  0.000000      NaN       NaN       NaN       NaN       NaN 1.000000 1.000000 1.000000
  hidden_lock10        YES35_95|hgb_mono|drift>=10c  0      0.0      0.0  0.000000      NaN       NaN       NaN       NaN       NaN 1.000000 1.000000 1.000000
  hidden_lock10           YES35_95|bayes|drift>=10c  0      0.0      0.0  0.000000      NaN       NaN       NaN       NaN       NaN 1.000000 1.000000 1.000000
  hidden_lock10       YES35_95|placebo_0|drift>=10c  0      0.0      0.0  0.000000      NaN       NaN       NaN       NaN       NaN 1.000000 1.000000 1.000000
  hidden_lock10       YES35_95|placebo_1|drift>=10c  0      0.0      0.0  0.000000      NaN       NaN       NaN       NaN       NaN 1.000000 1.000000 1.000000
  hidden_lock10       BAND35_70|catboost|drift>=10c  0      0.0      0.0  0.000000      NaN       NaN       NaN       NaN       NaN 1.000000 1.000000 1.000000
  hidden_lock10          BAND35_70|bayes|drift>=10c  0      0.0      0.0  0.000000      NaN       NaN       NaN       NaN       NaN 1.000000 1.000000 1.000000
  hidden_lock10      BAND35_70|placebo_0|drift>=10c  0      0.0      0.0  0.000000      NaN       NaN       NaN       NaN       NaN 1.000000 1.000000 1.000000
  hidden_lock10      BAND35_70|placebo_1|drift>=10c  0      0.0      0.0  0.000000      NaN       NaN       NaN       NaN       NaN 1.000000 1.000000 1.000000

Multiplicity: 78 promotion-eligible cells tested (BH+Holm within family and globally over gate_edge0/gate_halfspread/hidden_lock10/sport35_70).

## 35–70c hidden-lock slice (pred−ask ≥ +10c and edge>0)
                          name  n  n_dates  coverage  mean_drift_c  hit  mean_ask  roi  ci_lo  ci_hi   p  bh_q
     BAND35_95|lgbm|drift>=10c  1      1.0  0.000043     10.055470  0.0      0.64 -1.0   -1.0   -1.0 1.0   1.0
 BAND35_95|catboost|drift>=10c  0      0.0  0.000000           NaN  NaN       NaN  NaN    NaN    NaN 1.0   1.0
 BAND35_95|hgb_mono|drift>=10c  1      1.0  0.000043     11.643606  0.0      0.64 -1.0   -1.0   -1.0 1.0   1.0
    BAND35_95|bayes|drift>=10c  0      0.0  0.000000           NaN  NaN       NaN  NaN    NaN    NaN 1.0   1.0
BAND35_95|placebo_0|drift>=10c  0      0.0  0.000000           NaN  NaN       NaN  NaN    NaN    NaN 1.0   1.0
BAND35_95|placebo_1|drift>=10c  0      0.0  0.000000           NaN  NaN       NaN  NaN    NaN    NaN 1.0   1.0
      YES35_95|lgbm|drift>=10c  0      0.0  0.000000           NaN  NaN       NaN  NaN    NaN    NaN 1.0   1.0
  YES35_95|catboost|drift>=10c  0      0.0  0.000000           NaN  NaN       NaN  NaN    NaN    NaN 1.0   1.0
  YES35_95|hgb_mono|drift>=10c  0      0.0  0.000000           NaN  NaN       NaN  NaN    NaN    NaN 1.0   1.0
     YES35_95|bayes|drift>=10c  0      0.0  0.000000           NaN  NaN       NaN  NaN    NaN    NaN 1.0   1.0
 YES35_95|placebo_0|drift>=10c  0      0.0  0.000000           NaN  NaN       NaN  NaN    NaN    NaN 1.0   1.0
 YES35_95|placebo_1|drift>=10c  0      0.0  0.000000           NaN  NaN       NaN  NaN    NaN    NaN 1.0   1.0
     BAND35_70|lgbm|drift>=10c  1      1.0  0.000208     10.055470  0.0      0.64 -1.0   -1.0   -1.0 1.0   1.0
 BAND35_70|catboost|drift>=10c  0      0.0  0.000000           NaN  NaN       NaN  NaN    NaN    NaN 1.0   1.0
 BAND35_70|hgb_mono|drift>=10c  1      1.0  0.000208     11.643606  0.0      0.64 -1.0   -1.0   -1.0 1.0   1.0
    BAND35_70|bayes|drift>=10c  0      0.0  0.000000           NaN  NaN       NaN  NaN    NaN    NaN 1.0   1.0
BAND35_70|placebo_0|drift>=10c  0      0.0  0.000000           NaN  NaN       NaN  NaN    NaN    NaN 1.0   1.0
BAND35_70|placebo_1|drift>=10c  0      0.0  0.000000           NaN  NaN       NaN  NaN    NaN    NaN 1.0   1.0

## Per-sport 35–70c taker
                 name  n  n_dates      hit       roi     ci_lo    ci_hi        p  bh_q
      NBA|lgbm|edge>0 26      7.0 0.576923  0.079137 -0.355341 0.433272 0.652674   1.0
  NBA|catboost|edge>0 10      4.0 0.700000  0.277372 -1.000000 0.562500 0.642679   1.0
  NBA|hgb_mono|edge>0 16      6.0 0.687500  0.219512 -0.378882 0.488391 0.364818   1.0
     NBA|bayes|edge>0  6      4.0 0.500000 -0.150142 -1.000000 0.463415 0.751624   1.0
    NCAAB|lgbm|edge>0 35     10.0 0.542857 -0.029126 -0.303553 0.267292 0.838581   1.0
NCAAB|catboost|edge>0  3      2.0 0.333333 -0.342105 -1.000000 1.040816 0.542729   1.0
NCAAB|hgb_mono|edge>0 32     10.0 0.562500  0.011236 -0.331479 0.388931 0.973513   1.0
   NCAAB|bayes|edge>0 30      7.0 0.666667  0.171646 -0.220060 0.500047 0.380810   1.0
      NHL|lgbm|edge>0  1      1.0 1.000000  1.083333  1.083333 1.083333 1.000000   1.0
  NHL|catboost|edge>0  0      0.0      NaN       NaN       NaN      NaN 1.000000   1.0
  NHL|hgb_mono|edge>0  1      1.0 1.000000  0.724138  0.724138 0.724138 1.000000   1.0
     NHL|bayes|edge>0  0      0.0      NaN       NaN       NaN      NaN 1.000000   1.0

## Maker fill sim — mandatory FBQ-400 shadow anchor
`research/freebuff_runs/maker_fill_simulator.py` (`standardize_shadow_cache` + `cell_stats`, strict min ask ≤ L at bid / bid+1c) on `fbq404_work/shadow_sim.parquet`.
```json
{
  "n": 9989,
  "n_games": 435,
  "n_dates": 10,
  "rows": [
    {
      "band": "35-70",
      "mode": "L_bid",
      "n": 2246,
      "n_fill": 435,
      "fill_rate": 0.19367764915405164,
      "hit_fill": 0.5195402298850574,
      "hit_all": 0.5302760463045414,
      "adverse_vs_unfilled": -0.013314546481590805,
      "mean_L": 0.5205253784505788,
      "roi_fill_ceil": -0.010551201786261559,
      "ci_cons": [
        -0.12590054176143417,
        0.10353636621277985
      ],
      "p_pos_gid": 0.5807096451774113
    },
    {
      "band": "35-70",
      "mode": "L_1c",
      "n": 2246,
      "n_fill": 648,
      "fill_rate": 0.28851291184327693,
      "hit_fill": 0.5077160493827161,
      "hit_all": 0.5302760463045414,
      "adverse_vs_unfilled": -0.03170823096772202,
      "mean_L": 0.5231032947462155,
      "roi_fill_ceil": -0.03411426222770242,
      "ci_cons": [
        -0.112950080232397,
        0.044463551079576384
      ],
      "p_pos_gid": 0.800599700149925
    },
    {
      "band": "35-95",
      "mode": "L_bid",
      "n": 5658,
      "n_fill": 865,
      "fill_rate": 0.1528808766348533,
      "hit_fill": 0.6670520231213873,
      "hit_all": 0.7179215270413574,
      "adverse_vs_unfilled": -0.060050000663298686,
      "mean_L": 0.7048002827854366,
      "roi_fill_ceil": -0.004314063848144957,
      "ci_cons": [
        -0.054508914183270606,
        0.04657488042565134
      ],
      "p_pos_gid": 0.5577211394302849
    },
    {
      "band": "35-95",
      "mode": "L_1c",
      "n": 5658,
      "n_fill": 1552,
      "fill_rate": 0.27430187345351714,
      "hit_fill": 0.6990979381443299,
      "hit_all": 0.7179215270413574,
      "adverse_vs_unfilled": -0.025938593760200135,
      "mean_L": 0.7090014139271827,
      "roi_fill_ceil": -0.00890614295501256,
      "ci_cons": [
        -0.04075073926036976,
        0.024336825275986275
      ],
      "p_pos_gid": 0.7116441779110445
    }
  ],
  "adverse_ask_crosses_bid": {
    "n_cross": 1260,
    "y_all": 0.5056562218440285,
    "y_cross": 0.526984126984127,
    "gap_pp": 0.021327905140098524
  }
}
```
- Fill-conditional adverse selection is priced in: shadow fill-vs-unfilled hit gaps [-0.013314546481590805, -0.03170823096772202, -0.060050000663298686, -0.025938593760200135] (FBQ-400 reference band −0.81pp…−2.19pp); `E[y | ask_crosses_bid_pretip]` gap 0.021327905140098524 on n_cross=1260. No maker claim is made unless gated fill-conditional ROI clears this adverse selection after BH/Holm.

## Maker fill sim — own-panel gated (strict future-min-ask crossing)
           cell      band  mode  n_gate  n_fill  fill_rate  hit_all_gate  hit_fill  adverse_pp   mean_L  roi_fill     ci_lo     ci_hi        p  n_dates_fill     bh_q   holm_p
         uncond BAND35_95 L_bid   23035    3495   0.151726      0.778641  0.703863   -0.074779 0.714217 -0.028106 -0.052025 -0.002691 0.032984          15.0      NaN      NaN
     gated_lgbm BAND35_95 L_bid   14106    1303   0.092372      0.813696  0.747506   -0.066191 0.750422 -0.016986 -0.051502  0.020169 0.397801          15.0 1.000000 1.000000
    lock10_lgbm BAND35_95 L_bid     149       1   0.006711      0.510067  1.000000    0.489933 0.560000  0.754386  0.754386  0.754386 1.000000           1.0 1.000000 1.000000
 gated_catboost BAND35_95 L_bid   14238    1313   0.092218      0.813949  0.752475   -0.061473 0.753153 -0.013992 -0.050218  0.022856 0.466767          15.0 1.000000 1.000000
lock10_catboost BAND35_95 L_bid     131       1   0.007634      0.473282  1.000000    0.526718 0.560000  0.754386  0.754386  0.754386 1.000000           1.0 1.000000 1.000000
 gated_hgb_mono BAND35_95 L_bid   13662    1240   0.090763      0.816645  0.752419   -0.064225 0.756581 -0.018473 -0.055537  0.020783 0.338831          15.0 1.000000 1.000000
lock10_hgb_mono BAND35_95 L_bid     145       2   0.013793      0.496552  1.000000    0.503448 0.475000  1.061856  0.754386  1.500000 0.001000           2.0 0.031984 0.031984
    gated_bayes BAND35_95 L_bid   14781    1456   0.098505      0.810906  0.747253   -0.063653 0.746223 -0.011861 -0.048473  0.023587 0.549725          15.0 1.000000 1.000000
   lock10_bayes BAND35_95 L_bid     138       4   0.028986      0.485507  0.500000    0.014493 0.460000  0.063830 -1.000000  1.061856 0.823588           3.0 1.000000 1.000000
         uncond BAND35_95  L_1c   23035    5697   0.247319      0.778641  0.741092   -0.037549 0.747341 -0.021455 -0.039885 -0.003139 0.022989          15.0      NaN      NaN
     gated_lgbm BAND35_95  L_1c    7766    1063   0.136879      0.797322  0.744120   -0.053201 0.753594 -0.025502 -0.066836  0.014873 0.211894          15.0 1.000000 1.000000
    lock10_lgbm BAND35_95  L_1c     129       2   0.015504      0.457364  0.500000    0.042636 0.320000  0.515152 -1.000000  0.724138 0.478761           2.0 1.000000 1.000000
 gated_catboost BAND35_95  L_1c    7749    1035   0.133566      0.795716  0.755556   -0.040160 0.756319 -0.014045 -0.054428  0.025470 0.472764          15.0 1.000000 1.000000
lock10_catboost BAND35_95  L_1c     118       2   0.016949      0.457627  0.500000    0.042373 0.320000  0.515152 -1.000000  0.724138 0.478761           2.0 1.000000 1.000000
 gated_hgb_mono BAND35_95  L_1c    6687     857   0.128159      0.799761  0.764294   -0.035467 0.760572 -0.008147 -0.053336  0.033576 0.739630          15.0 1.000000 1.000000
lock10_hgb_mono BAND35_95  L_1c     131       2   0.015267      0.480916  0.500000    0.019084 0.320000  0.515152 -1.000000  0.724138 0.478761           2.0 1.000000 1.000000
    gated_bayes BAND35_95  L_1c    8858    1322   0.149244      0.789907  0.740545   -0.049363 0.739894 -0.012468 -0.052831  0.026945 0.597701          15.0 1.000000 1.000000
   lock10_bayes BAND35_95  L_1c     127       6   0.047244      0.488189  0.500000    0.011811 0.418333  0.167315 -0.640288  0.901141 0.649675           5.0 1.000000 1.000000
         uncond BAND35_70 L_bid    4798    1177   0.245311      0.533556  0.506372   -0.027184 0.525896 -0.055093 -0.125650  0.011897 0.103948          15.0      NaN      NaN
     gated_lgbm BAND35_70 L_bid    1866     300   0.160772      0.585745  0.583333   -0.002412 0.566233  0.012321 -0.137087  0.130741 0.860570          15.0 1.000000 1.000000
    lock10_lgbm BAND35_70 L_bid      67       0   0.000000           NaN       NaN         NaN      NaN       NaN       NaN       NaN      NaN           NaN 1.000000 1.000000
 gated_catboost BAND35_70 L_bid    1893     302   0.159535      0.591653  0.582781   -0.008872 0.580464 -0.013010 -0.131484  0.107033 0.824588          15.0 1.000000 1.000000
lock10_catboost BAND35_70 L_bid      60       0   0.000000           NaN       NaN         NaN      NaN       NaN       NaN       NaN      NaN           NaN 1.000000 1.000000
 gated_hgb_mono BAND35_70 L_bid    1639     259   0.158023      0.583893  0.559846   -0.024047 0.571004 -0.036417 -0.187115  0.110614 0.606697          15.0 1.000000 1.000000
lock10_hgb_mono BAND35_70 L_bid      67       1   0.014925      0.283582  1.000000    0.716418 0.390000  1.500000  1.500000  1.500000 1.000000           1.0 1.000000 1.000000
    gated_bayes BAND35_70 L_bid    2243     386   0.172091      0.589835  0.588083   -0.001752 0.577565  0.000882 -0.121971  0.105889 0.988506          15.0 1.000000 1.000000
   lock10_bayes BAND35_70 L_bid      69       3   0.043478      0.275362  0.333333    0.057971 0.426667 -0.236641 -1.000000  1.500000 0.517741           2.0 1.000000 1.000000
         uncond BAND35_70  L_1c    4798    1480   0.308462      0.533556  0.512838   -0.020718 0.527946 -0.046674 -0.108970  0.009057 0.108946          15.0      NaN      NaN
     gated_lgbm BAND35_70  L_1c    1242     237   0.190821      0.581320  0.582278    0.000958 0.567511  0.008256 -0.143538  0.143681 0.902549          15.0 1.000000 1.000000
    lock10_lgbm BAND35_70  L_1c      62       1   0.016129      0.241935  0.000000   -0.241935 0.070000 -1.000000 -1.000000 -1.000000 1.000000           1.0 1.000000 1.000000
 gated_catboost BAND35_70  L_1c    1255     225   0.179283      0.586454  0.586667    0.000212 0.584889 -0.013821 -0.150588  0.126011 0.816592          15.0 1.000000 1.000000
lock10_catboost BAND35_70  L_1c      54       1   0.018519      0.222222  0.000000   -0.222222 0.070000 -1.000000 -1.000000 -1.000000 1.000000           1.0 1.000000 1.000000
 gated_hgb_mono BAND35_70  L_1c     954     165   0.172956      0.569182  0.575758    0.006575 0.566727 -0.001681 -0.200127  0.159431 0.944528          15.0 1.000000 1.000000
lock10_hgb_mono BAND35_70  L_1c      62       1   0.016129      0.241935  0.000000   -0.241935 0.070000 -1.000000 -1.000000 -1.000000 1.000000           1.0 1.000000 1.000000
    gated_bayes BAND35_70  L_1c    1782     385   0.216049      0.590909  0.600000    0.009091 0.580468  0.016144 -0.092062  0.122832 0.800600          15.0 1.000000 1.000000
   lock10_bayes BAND35_70  L_1c      63       5   0.079365      0.285714  0.400000    0.114286 0.388000  0.005025 -1.000000  0.960784 0.959520           4.0 1.000000 1.000000

## Historical book-lag analog (Track H, diagnostic only — real-vig consensus/book prices, never executable)
```json
{
  "n_canonical": 8143,
  "n_oos": 6840,
  "dates_oos": 111,
  "seasons": {
    "('NBA', '2024-25')": 973,
    "('NBA', '2025-26')": 2098,
    "('NFL', '2024-25')": 99,
    "('NFL', '2025-26')": 4059,
    "('NHL', '2024-25')": 333,
    "('NHL', '2025-26')": 581
  },
  "drift_corr_model": 0.13949708405158592,
  "drift_corr_placebo": -0.01927906693183961,
  "leadlag_univ_corr": 0.0384445672090707,
  "brier_entry": 0.24502582275727475,
  "brier_model_raw": 0.2451692488481252,
  "band_n": 6363,
  "band_drift_corr": 0.11887671871601761,
  "band_brier_entry": 0.24703135571803395,
  "band_brier_model_raw": 0.24711542047208077
}
```

## Independent self-verification (recomputed from pooled OOS predictions before dump cleanup)
```json
{
  "pooled_source": "/workspace/master-betting/research/freebuff_runs/fbq_ac1229_3_work/v2/out/pooled_oos_predictions.parquet",
  "n_gate_rows": 66,
  "n_rows_recomputed": 66,
  "roi_max_abs_diff": 9.71445146547012e-17,
  "n_mismatch": 0,
  "n_promotion_qualified": 0,
  "promotion_bar": "n>=50 & n_dates>=15 & roi>0 & ci_lo>0 & bh_q<=0.05 & holm_p<=0.05",
  "n_cells_n_ge_50": 5,
  "max_n_dates_among_n_ge_50": 14,
  "fee_spotcheck_taker_7pct": {
    "0.35": 0.02,
    "0.50": 0.02,
    "0.70": 0.02,
    "0.85": 0.01,
    "0.95": 0.01
  },
  "fee_spotcheck_maker_1_75pct": {
    "0.35": 0.01,
    "0.50": 0.01,
    "0.70": 0.01,
    "0.85": 0.01,
    "0.95": 0.01
  },
  "f3_quote_time_log_audit": {
    "source": "quote_time_log (snap parquet) + forward_tracker results.jsonl",
    "quote_log_tickers": 81287,
    "results_tickers": 35508,
    "settled_legs": 34828,
    "n_dates": 23,
    "date_min": "2026-12-03",
    "date_max": "2026-12-28",
    "gate_15dates_23klegs": true,
    "nov28_29_present": []
  },
  "report_source": "cache",
  "verification_source": "frozen_cache_after_dump_cleanup",
  "raw_prediction_dump_retained": false
}
```

## Data / guardrail audit
- Quotes settled (cutoff): {'quotes_rows': 687345, 'tickers': 32211, 'dates': 21, 'date_min': '2026-12-03', 'date_max': '2026-12-26'}; F3 gate (≥15 dates, ≥23k side legs): True ({'settled_yes_tickers_cutoff': 32211, 'side_legs_cutoff': 64422, 'et_dates_cutoff': ['2026-12-03', '2026-12-04', '2026-12-05', '2026-12-06', '2026-12-07', '2026-12-08', '2026-12-09', '2026-12-10', '2026-12-11', '2026-12-12', '2026-12-13', '2026-12-16', '2026-12-17', '2026-12-18', '2026-12-21', '2026-12-22', '2026-12-23', '2026-12-25', '2026-12-26'], 'n_et_dates_cutoff': 19, 'gate_15dates_23klegs': True, 'excluded_present': []}).
- Independent F3 coverage audit (`fbq_ac1229_3_work/f3_quote_time_log_audit.json`, raw `quote_time_log` + `results.jsonl`, never sliced on UTC `[:10]`): {'source': 'quote_time_log (snap parquet) + forward_tracker results.jsonl', 'quote_log_tickers': 81287, 'results_tickers': 35508, 'settled_legs': 34828, 'n_dates': 23, 'date_min': '2026-12-03', 'date_max': '2026-12-28', 'gate_15dates_23klegs': True, 'nov28_29_present': []} — read-only *inventory* of available Dec-2026 F3 dates (15+ dates / 23k+ legs gate met); all fitting, gates and ROI evaluation use `et_date ≤ 2026-12-26` only, Dec 27+ unopened.
- Book audit: {'NBA': {'dec_h2h_rows': 120692, 'events': 163, 'series_rows': 5064, 'pin_coverage': 0.4368088467614534}, 'NHL': {'dec_h2h_rows': 144109, 'events': 176, 'series_rows': 6351, 'pin_coverage': 0.5060620374744135}}; book-lag coverage (YES panel): {'book_cons_dlogit_60m': 0.4482098663586867, 'book_lag_60m': 0.42956607820491666, 'book_pin_dlogit_60m': 0.3914865533740307}; injury player-level coverage: {'dfo_player_status': 0.06711763735357201, 'rw_player_delta': 0.0}.
- No `translated_main_fair`/synthetic asks; ET dates from `et_date` (America/New_York upstream, no UTC `[:10]` slicing); Nov 28–29 excluded; Dec 27+ unopened (≤2026-12-26).
- Fees exact ceil (`ceil(rate·p·(1−p)·100)/100`): taker 7%, maker 1.75%. Inference: game/date-clustered bootstrap B=2000 (conservative union), BH+Holm within families and globally.
- Read-only: parquet inputs only in this script (lineups exports are pre-built read-only parquets); no bets/APIs/live edits/git push. DuckDB ≤512MB.

## Verdict / failure mechanism / next model fix
- **Failure mechanism:** Predictable drift is real but too small to trade: pooled OOS drift corr 0.18-0.25 (placebos 0.03-0.04) yet predicted moves are sub-cent (pred drift_c p99 <1c; max ~7-12c on isolated legs) versus the half-spread + exact taker-fee hurdle (several cents). Taker gates select only 0.04-1.3% of legs; every n>=50 cell fails the >=15-date/CI/BH/Holm promotion bar (best: hgb_mono ALL edge>0 n=72/12 dates ROI +8.1% CI -11.4% to +26.9% p=0.44). Hidden-lock >=+10c selects 0-1 legs. Calibration gain vs entry_mid <=0.0002 Brier (BAND35_95 delta -0.00008 to -0.00020; placebos tie entry_mid after Platt shrinkage), so no calibration DEPLOYABLE_FIX beyond AC1229-2 mid-anchoring. Maker fills are adversely selected (own-panel hit gap vs gated universe: BAND35_95 -6.6 to -3.5pp, BAND35_70 -2.4 to 0.9pp; FBQ-400 shadow L_bid 35-95 fill-vs-unfilled -6.0pp) and no gated maker cell clears the promotion bar (max point ROI 1.6%, 0/16 cells with CI_lo>0).
- Next fix: Join true player-prop book snapshots (same player/market/line) for book-to-Kalshi lag instead of game-level h2h proxy; requires prop event mapping.
- Next fix: Use raw quote_time_log orderbook depth time series (queue imbalance dynamics) beyond compact snapshots.
- Next fix: Add timestamped lineup/injury confirmations from primary feeds with player-level coverage (DFO NHL / RW NBA panels here are sparse).
- Next fix: Evaluate maker-posted capture only where gated fill-conditional ROI clears adverse selection in FBQ-400 sim.

## Artifacts
- Final: `research/freebuff_runs/fbq_ac1229_3_close_drift_shock.{py,json,md}`; work: `research/freebuff_runs/fbq_ac1229_3_work/v2/out/` (`eval_gates.csv`, `maker_own.csv`, `summary.json`); raw prediction dumps deleted per disk hygiene (NO_EDGE, no winner preds retained); v1 draft backed up in `fbq_ac1229_3_work/v1_backup/`.
- Regenerate report only (no retrain): `python3 research/freebuff_runs/fbq_ac1229_3_close_drift_shock.py --from-cache` (source=cache).