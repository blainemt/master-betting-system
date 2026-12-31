# arxiv3_hier_calib — Hierarchical calibration by sport × market × side, legs priced 0.85–0.95

- Spec: `research/strategy_lab/arxiv3_hier_calib_spec.md`, SHA-256 `6852e489195ddced5246b94e7d534b9e7a0793b80587da88862be8f73ccdf432` (locked 2026-12-30 18:46 PT, before outcomes were joined).
- **Verdict: NO_EDGE** (calibration_fix=False, shadow_lead=False). N_cells (formal, n ≥ 30 scored) = **18**.
- Paper only, read-only inputs. Latest slate date used: 2026-12-27 (holdout from 2026-12-28 untouched).

## Data

- Decision quotes (one per ticker-side, latest pregame snapshot ≥ 5 min before tip): 179,471; dropped as holdout: 27,285.
- Band 0.85–0.95 pre-holdout: 26,266 ticker-sides; settlement {'binary': 25411, 'unsettled': 432, 'scalar': 423}; outcome-source conflicts 0. Scalar/void dropped; 432 unsettled dropped ({'KXNCAAMBTOTAL': 125, 'KXNCAAMBSPREAD': 85, 'KXNBATOTAL': 42, 'KXNBASPREAD': 41, 'KXNFLSPREAD': 40, 'KXNHLTOTAL': 39, 'KXNFLTOTAL': 22, 'KXNCAAMBGAME': 18, 'KXNHLSPREAD': 16, 'KXNFLGAME': 2, 'KXNBAGAME': 2}).
- Primary (spread ≤ 2c): 18,216 rows over 24 slate dates (2026-12-02..2026-12-27); sources {'qtl': 14449, 'chalk': 3767}. Wide band (2–5c): 5,886 rows, descriptive only.
- Scored forward rows: 14,375, 19 slate dates 2026-12-07..2026-12-27, 735 games (first 5 dates burn-in).
- PROT: No unselected PROT quote panel on disk (quote_time_log has no PROT series; chalk PROT hits are player names). PROT rows exist only in placed-ticket records, which are builder-selected. PROT cells not testable; CoS-085C (nba|PROT|yes|0.90–0.95 hit 84.12%) can be neither confirmed nor refuted here.

## Forward scoring (positive Δ = HIER better)

| Model | Log loss | Brier | Mean p | Hit |
|---|---:|---:|---:|---:|
| ask | 0.32443 | 0.09049 | 0.9055 | 0.8983 |
| flat | 0.32423 | 0.09047 | 0.8959 | 0.8983 |
| unpooled | 0.32722 | 0.09091 | 0.8961 | 0.8983 |
| hier | 0.32453 | 0.09053 | 0.8960 | 0.8983 |
| eb | 0.32488 | 0.09058 | 0.8957 | 0.8983 |

| HIER vs | Δ log loss | 95% CI date | 95% CI game | p (date) | BH q | Holm p | Δ Brier | Brier CI date |
|---|---:|---|---|---:|---:|---:|---:|---|
| ask | -0.000095 | [-0.000841, +0.000708] | [-0.000927, +0.000722] | 0.8000 | 0.8 | 0.8 | -0.000038 | [-0.000194, +0.000109] |
| flat | -0.000296 | [-0.000797, +0.000072] | [-0.000736, +0.000160] | 0.1360 | 0.204 | 0.272 | -0.000059 | [-0.000157, +0.000014] |
| unpooled | +0.002687 | [+0.001031, +0.005096] | [+0.000925, +0.004907] | 0.0005 | 0.0015 | 0.0015 | +0.000389 | [+0.000167, +0.000701] |
| eb | +0.000353 | [-0.000064, +0.000841] | [-0.000148, +0.000873] | 0.1040 | None | None | +0.000059 | [-0.000026, +0.000158] |

### By ask bin (log loss)

| Bin | n | ask | flat | unpooled | hier | eb |
|---|---:|---:|---:|---:|---:|---:|
| 0.85-0.88 | 2821 | 0.43287 | 0.43224 | 0.43953 | 0.43287 | 0.43255 |
| 0.88-0.92 | 5390 | 0.33484 | 0.33535 | 0.33684 | 0.33534 | 0.33577 |
| 0.92-0.95 | 6164 | 0.26571 | 0.26508 | 0.26740 | 0.26549 | 0.26609 |

### One representative rung per (game, cell), ask closest to 0.90 (n=2662)

| ask | flat | unpooled | hier | eb |
|---:|---:|---:|---:|---:|
| 0.34664 | 0.34623 | 0.35483 | 0.34656 | 0.34691 |

Selected variance components (τ main, τ interaction, τ cell) by scored date: 12-07: (0.02, 0.02, 0.2), 12-08: (0.02, 0.02, 0.05), 12-09: (0.02, 0.02, 0.1), 12-10: (0.02, 0.02, 0.05), 12-11: (0.02, 0.02, 0.1), 12-12: (0.02, 0.02, 0.02), 12-13: (0.02, 0.02, 0.02), 12-14: (0.02, 0.02, 0.05), 12-16: (0.02, 0.02, 0.1), 12-17: (0.02, 0.02, 0.1), 12-18: (0.02, 0.02, 0.05), 12-19: (0.02, 0.02, 0.1), 12-21: (0.02, 0.02, 0.1), 12-22: (0.02, 0.05, 0.02), 12-23: (0.02, 0.02, 0.1), 12-24: (0.02, 0.02, 0.1), 12-25: (0.02, 0.02, 0.1), 12-26: (0.02, 0.02, 0.1), 12-27: (0.02, 0.02, 0.1). The main-effect τ sits at the grid floor (0.02) on 19 of 19 dates, i.e. the fit shrinks sport/market/side effects almost fully to the global intercept.

## Cell table (forward-scored rows, spread ≤ 2c)

Gaps in percentage points. Posterior gap = mean(p_HIER − ask). Net = mean(y − ask − ceil fee); fee = 1c on every row.

| Cell | n | games | days | dates | flag | mean ask | hit | realized gap [date CI] | posterior gap HIER [date CI] | net of fee [date CI] [game CI] | p one-sided | BH q | Holm p | half1 net (n) | half2 net (n) | fee-clearing |
|---|---:|---:|---:|---|---|---:|---:|---|---|---|---:|---:|---:|---|---|---|
| NBA|game|no | 2 | 2 | 1 | 2026-12-16..2026-12-16 | TOO SHORT descriptive | 0.8800 | 1.0000 | +12.00 [+12.00, +12.00] | -1.39 [-1.39, -1.39] | +11.00 [+11.00, +11.00] [+10.00, +12.00] | 0.0005 | — | — | +11.00 (2) | — | no |
| NBA|game|yes | 2 | 2 | 1 | 2026-12-16..2026-12-16 | TOO SHORT descriptive | 0.8800 | 1.0000 | +12.00 [+12.00, +12.00] | -1.14 [-1.14, -1.14] | +11.00 [+11.00, +11.00] [+10.00, +12.00] | 0.0005 | — | — | +11.00 (2) | — | no |
| NBA|prop|no | 3482 | 119 | 16 | 2026-12-07..2026-12-27 | formal | 0.9011 | 0.8932 | -0.79 [-1.65, +0.18] | -1.08 [-1.23, -0.95] | -1.79 [-2.64, -0.89] [-2.84, -0.78] | 0.9995 | 0.9995 | 1.0000 | -2.38 (1530) | -1.33 (1952) | no |
| NBA|prop|yes | 1720 | 118 | 16 | 2026-12-07..2026-12-27 | formal | 0.8996 | 0.8994 | -0.02 [-1.14, +1.17] | -0.38 [-0.56, -0.21] | -1.02 [-2.09, +0.18] [-2.56, +0.52] | 0.9550 | 0.9995 | 1.0000 | -1.89 (736) | -0.37 (984) | no |
| NBA|spread|no | 991 | 125 | 16 | 2026-12-07..2026-12-27 | formal | 0.9084 | 0.8668 | -4.16 [-7.86, -0.09] | -1.61 [-1.92, -1.33] | -5.16 [-8.81, -1.25] [-8.93, -1.45] | 0.9945 | 0.9995 | 1.0000 | -5.90 (412) | -4.64 (579) | no |
| NBA|spread|yes | 2 | 1 | 1 | 2026-12-16..2026-12-16 | TOO SHORT descriptive | 0.8800 | 1.0000 | +12.00 [+12.00, +12.00] | -1.08 [-1.08, -1.08] | +11.00 [+11.00, +11.00] [+11.00, +11.00] | 0.0005 | — | — | +11.00 (2) | — | no |
| NBA|total|no | 578 | 125 | 16 | 2026-12-07..2026-12-27 | formal | 0.9043 | 0.8962 | -0.81 [-6.12, +3.81] | -1.22 [-1.37, -1.09] | -1.81 [-6.76, +2.47] [-6.86, +3.06] | 0.7801 | 0.9995 | 1.0000 | -4.01 (245) | -0.19 (333) | no |
| NBA|total|yes | 585 | 124 | 16 | 2026-12-07..2026-12-27 | formal | 0.9081 | 0.9197 | +1.16 [-3.78, +5.85] | -0.40 [-0.71, -0.09] | +0.16 [-5.19, +4.70] [-4.89, +4.54] | 0.4733 | 0.9995 | 1.0000 | +2.16 (263) | -1.48 (322) | no |
| NCAAB|game|no | 77 | 77 | 12 | 2026-12-07..2026-12-23 | TOO SHORT formal | 0.9014 | 0.9351 | +3.36 [-0.79, +8.23] | -1.18 [-1.41, -1.00] | +2.36 [-2.03, +6.96] [-3.95, +7.53] | 0.1439 | 0.9995 | 1.0000 | +3.42 (53) | +0.04 (24) | no |
| NCAAB|game|yes | 88 | 88 | 13 | 2026-12-07..2026-12-23 | TOO SHORT formal | 0.9005 | 0.9205 | +2.00 [-1.72, +6.12] | -1.15 [-1.38, -0.94] | +1.00 [-2.85, +5.34] [-5.36, +6.64] | 0.3208 | 0.9995 | 1.0000 | +2.11 (56) | -0.94 (32) | no |
| NCAAB|spread|no | 1052 | 437 | 14 | 2026-12-07..2026-12-23 | formal | 0.9054 | 0.8954 | -1.00 [-3.29, +0.96] | -1.39 [-1.59, -1.24] | -2.00 [-4.65, -0.25] [-4.36, +0.06] | 0.9925 | 0.9995 | 1.0000 | -1.20 (660) | -3.35 (392) | no |
| NCAAB|spread|yes | 238 | 175 | 13 | 2026-12-07..2026-12-23 | TOO SHORT formal | 0.9033 | 0.9328 | +2.95 [-0.20, +6.39] | -0.66 [-0.96, -0.40] | +1.95 [-1.17, +5.61] [-1.92, +5.18] | 0.1134 | 0.9995 | 1.0000 | +4.43 (140) | -1.60 (98) | no |
| NCAAB|total|no | 786 | 376 | 14 | 2026-12-07..2026-12-23 | formal | 0.9010 | 0.8906 | -1.04 [-5.74, +1.59] | -1.04 [-1.20, -0.74] | -2.04 [-6.55, +0.73] [-5.40, +1.17] | 0.9055 | 0.9995 | 1.0000 | -2.55 (424) | -1.44 (362) | no |
| NCAAB|total|yes | 910 | 412 | 13 | 2026-12-07..2026-12-23 | TOO SHORT formal | 0.9033 | 0.8802 | -2.31 [-5.40, +1.72] | -1.47 [-1.82, -1.19] | -3.31 [-6.27, +1.14] [-6.39, -0.34] | 0.9395 | 0.9995 | 1.0000 | -2.79 (541) | -4.06 (369) | no |
| NFL|game|no | 2 | 2 | 2 | 2026-12-13..2026-12-21 | TOO SHORT descriptive | 0.8900 | 0.5000 | -39.00 [-85.00, +7.00] | -1.01 [-1.14, -0.88] | -40.00 [-86.00, +6.00] [-86.00, +6.00] | 0.7406 | — | — | +6.00 (1) | -86.00 (1) | no |
| NFL|game|yes | 1 | 1 | 1 | 2026-12-13..2026-12-13 | TOO SHORT descriptive | 0.9300 | 1.0000 | +7.00 [+7.00, +7.00] | -0.88 [-0.88, -0.88] | +6.00 [+6.00, +6.00] [+6.00, +6.00] | 0.0005 | — | — | +6.00 (1) | — | no |
| NFL|spread|no | 220 | 32 | 9 | 2026-12-07..2026-12-27 | TOO SHORT formal | 0.9015 | 0.9000 | -0.15 [-4.25, +5.37] | -1.07 [-1.18, -0.89] | -1.15 [-5.27, +3.38] [-7.34, +4.68] | 0.7441 | 0.9995 | 1.0000 | -2.91 (108) | +0.55 (112) | no |
| NFL|spread|yes | 3 | 1 | 1 | 2026-12-13..2026-12-13 | TOO SHORT descriptive | 0.8967 | 1.0000 | +10.33 [+10.33, +10.33] | -1.18 [-1.18, -1.18] | +9.33 [+9.33, +9.33] [+9.33, +9.33] | 0.0005 | — | — | +9.33 (3) | — | no |
| NFL|total|no | 84 | 32 | 9 | 2026-12-07..2026-12-27 | TOO SHORT formal | 0.9092 | 0.9167 | +0.75 [-6.52, +10.03] | -1.02 [-1.14, -0.86] | -0.25 [-7.92, +8.94] [-10.74, +7.99] | 0.5297 | 0.9995 | 1.0000 | -8.90 (42) | +8.40 (42) | no |
| NFL|total|yes | 81 | 32 | 9 | 2026-12-07..2026-12-27 | TOO SHORT formal | 0.9093 | 0.8519 | -5.74 [-25.03, +6.78] | -1.07 [-1.23, -0.84] | -6.74 [-26.03, +5.75] [-19.48, +3.50] | 0.8106 | 0.9995 | 1.0000 | -1.78 (40) | -11.59 (41) | no |
| NHL|prop|no | 3156 | 102 | 14 | 2026-12-07..2026-12-27 | formal | 0.9158 | 0.9157 | -0.01 [-1.25, +1.17] | -0.62 [-0.78, -0.45] | -1.01 [-2.20, +0.27] [-2.39, +0.22] | 0.9455 | 0.9995 | 1.0000 | -1.54 (1845) | -0.26 (1311) | no |
| NHL|spread|no | 92 | 78 | 14 | 2026-12-07..2026-12-27 | formal | 0.8852 | 0.8696 | -1.57 [-10.62, +5.21] | -0.91 [-1.11, -0.65] | -2.57 [-11.04, +4.12] [-11.30, +4.89] | 0.7436 | 0.9995 | 1.0000 | +4.77 (52) | -12.10 (40) | no |
| NHL|total|no | 113 | 102 | 14 | 2026-12-07..2026-12-27 | formal | 0.9125 | 0.8938 | -1.87 [-5.90, +2.98] | -1.09 [-1.22, -0.97] | -2.87 [-6.75, +2.06] [-9.60, +3.17] | 0.8816 | 0.9995 | 1.0000 | -4.00 (59) | -1.63 (54) | no |
| NHL|total|yes | 110 | 99 | 14 | 2026-12-07..2026-12-27 | formal | 0.8816 | 0.8818 | +0.02 [-6.10, +5.94] | -1.20 [-1.35, -1.05] | -0.98 [-6.86, +4.86] [-7.66, +5.09] | 0.6162 | 0.9995 | 1.0000 | -2.68 (59) | +0.98 (51) | no |

## Wide-spread band (2c < spread ≤ 5c), descriptive realized results

| Cell | n | games | days | dates | mean ask | hit | realized gap | net of fee [date CI] |
|---|---:|---:|---:|---|---:|---:|---:|---|
| NBA|prop|no | 2023 | 144 | 21 | 2026-12-02..2026-12-27 | 0.9063 | 0.8957 | -1.06 | -2.06 [-3.34, -0.65] |
| NBA|prop|yes | 821 | 139 | 21 | 2026-12-02..2026-12-27 | 0.8981 | 0.8806 | -1.74 | -2.74 [-5.21, -0.50] |
| NBA|spread|no | 159 | 57 | 14 | 2026-12-02..2026-12-26 | 0.9157 | 0.9182 | +0.26 | -0.74 [-6.41, +3.82] |
| NBA|spread|yes | 2 | 1 | 1 | 2026-12-16..2026-12-16 | 0.8700 | 1.0000 | +13.00 | +12.00 [+12.00, +12.00] |
| NBA|total|no | 163 | 60 | 13 | 2026-12-02..2026-12-26 | 0.9087 | 0.9080 | -0.07 | -1.07 [-7.40, +5.08] |
| NBA|total|yes | 109 | 45 | 12 | 2026-12-02..2026-12-18 | 0.9055 | 0.9174 | +1.19 | +0.19 [-9.16, +8.68] |
| NCAAB|spread|no | 385 | 283 | 18 | 2026-12-02..2026-12-22 | 0.9189 | 0.9039 | -1.50 | -2.50 [-4.91, -0.13] |
| NCAAB|spread|yes | 54 | 46 | 17 | 2026-12-02..2026-12-23 | 0.9039 | 0.9074 | +0.35 | -0.65 [-8.24, +8.08] |
| NCAAB|total|no | 924 | 501 | 20 | 2026-12-02..2026-12-23 | 0.9053 | 0.8950 | -1.03 | -2.03 [-5.41, +0.73] |
| NCAAB|total|yes | 643 | 390 | 19 | 2026-12-02..2026-12-23 | 0.9110 | 0.8989 | -1.21 | -2.21 [-4.93, +0.71] |
| NHL|prop|no | 603 | 115 | 19 | 2026-12-02..2026-12-27 | 0.9125 | 0.9071 | -0.54 | -1.54 [-4.19, +0.78] |

## Interpretation

**Strongest counterargument to the NO_EDGE verdict:** the sample is one December 2026 window (19 scored slate dates, and NCAAB ends 2026-12-23), not several seasons, and the variance-component grid floor (0.02) was binding, so a hierarchy with even stronger pooling was not searched. Neither changes the conclusion: stronger pooling moves HIER toward FLAT, and FLAT itself did not beat the raw ask (ask log loss 0.32443 vs flat 0.32423, difference within noise). Unpooled cell rates were clearly worse than HIER (Δ log loss +0.002687, date CI [+0.001031, +0.005096]), so cell-level history is noise here, not signal. Four cells show positive net-of-fee point estimates (NBA total YES +0.16pp; NCAAB game NO +2.36pp; NCAAB game YES +1.00pp; NCAAB spread YES +1.95pp), but none has a date-clustered CI above 0, all BH q ≥ 0.9995, and three are TOO SHORT (< 14 days).

**Calibration:** across scored rows the ask averaged 0.9055 and the hit rate was 0.8983 (gap −0.72pp); after the 1c ceil taker fee the average net is −1.72pp per contract. The fitted global intercept was negative on every scored date (μ from −0.148 to −0.087 on the logit scale), i.e. 0.85–0.95 asks are slightly optimistic, consistent with Exp 333 (single-leg taker drag from half-spread plus fee) and Exp 331 (1c fee throughout p ≥ 0.83).

**Reconciliation:** NBA spread NO is the worst formal cell (hit 0.8668 vs ask 0.9084, net −5.16pp, date CI [−8.81, −1.25]). NBA prop NO net −1.79pp and NHL prop NO net −1.01pp are negative, consistent with Exp 333's negative taker ROI on NBA STD NO. PROT could not be tested on unselected quotes.

Post-hoc diagnostic (not preregistered): by quote source, chalk-supplement rows n=2,317 net −1.55pp; quote_time_log rows n=12,058 net −1.75pp.
