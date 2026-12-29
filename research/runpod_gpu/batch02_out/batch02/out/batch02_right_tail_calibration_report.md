# Runpod GPU Batch 02 - Right-Tail & 80-95%+ Calibration Report

Generated: 2026-12-27 05:36:16 UTC (box local time, PT)  
Mode: FULL | device: cuda | runtime: 1077.7 s

Core 6 sports only (NBA, NFL, NHL, NCAAB [shadow-only], NCAAF, MLB). Research only; safe exported inputs only.

## Promotion gate

forward min(game,date)-clustered t of Brier improvement >= 3.0, Bonferroni p < 0.05, BH q < 0.05, Brier delta > 0, walk-forward OOS t > 0, not shadow-only, forward n >= 30

Candidates evaluated: 924; PROMOTE: 5; SHADOW: 591; REJECT: 328

### Promoted candidates

| candidate | split | n | hit | mean pred | mean ask | Brier d vs ask | LL d vs ask | EV/$ | EV d | t Brier (game) | t Brier (date) | t edge (game) | t edge (date) | Bonf p | BH q | decision |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| NFL|class:SD14c|qnn | wf_oos | 947 | 0.9673 | 0.9646 | 0.9683 | 0.0001 | 0.0008 | -0.0010 | 0.0000 | 0.7597 | 0.7049 | -0.1702 | -0.1578 | - | - | PROMOTE |
| NFL|class:SD14c|qnn | forward | 44 | 1.0000 | 0.9695 | 0.9684 | 0.0001 | 0.0011 | 0.0326 | 0.0000 | 33.9164 | 47.4878 | 29825499857502052.0000 | 15786248623860798.0000 | 0.0000 | 0.0000 | PROMOTE |
| NFL|class:SD17c|xgb | wf_oos | 947 | 0.9831 | 0.9804 | 0.9780 | 0.0000 | 0.0005 | 0.0052 | 0.0000 | 0.6948 | 0.6718 | 1.2190 | 1.1198 | - | - | PROMOTE |
| NFL|class:SD17c|xgb | forward | 44 | 1.0000 | 0.9825 | 0.9795 | 0.0001 | 0.0030 | 0.0209 | 0.0000 | 11.6252 | 15.0888 | - | - | 0.0000 | 0.0000 | PROMOTE |
| NFL|class:SD17c|lgbm | wf_oos | 947 | 0.9831 | 0.9799 | 0.9780 | 0.0000 | 0.0009 | 0.0052 | 0.0000 | 0.6428 | 0.7207 | 1.2190 | 1.1198 | - | - | PROMOTE |
| NFL|class:SD17c|lgbm | forward | 44 | 1.0000 | 0.9825 | 0.9795 | 0.0001 | 0.0030 | 0.0209 | 0.0000 | 9.1863 | 11.4156 | - | - | 0.0000 | 0.0000 | PROMOTE |
| NFL|class:SD17c|catboost | wf_oos | 947 | 0.9831 | 0.9806 | 0.9780 | 0.0000 | 0.0011 | 0.0052 | 0.0000 | 0.5605 | 0.5706 | 1.2190 | 1.1198 | - | - | PROMOTE |
| NFL|class:SD17c|catboost | forward | 44 | 1.0000 | 0.9831 | 0.9795 | 0.0001 | 0.0036 | 0.0209 | 0.0000 | 5.0251 | 6.4088 | - | - | 0.0000 | 0.0000 | PROMOTE |
| NFL|class:SD17c|ensemble | wf_oos | 947 | 0.9831 | 0.9788 | 0.9780 | 0.0000 | 0.0010 | 0.0052 | 0.0000 | 1.3154 | 1.5092 | 1.2190 | 1.1198 | - | - | PROMOTE |
| NFL|class:SD17c|ensemble | forward | 44 | 1.0000 | 0.9819 | 0.9795 | 0.0001 | 0.0024 | 0.0209 | 0.0000 | 7.9878 | 10.1216 | - | - | 0.0000 | 0.0000 | PROMOTE |

## WS1_calibration (312 candidates; top 40 by clustered t)

| candidate | split | n | hit | mean pred | mean ask | Brier d vs ask | LL d vs ask | EV/$ | EV d | t Brier (game) | t Brier (date) | t edge (game) | t edge (date) | Bonf p | BH q | decision |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| NCAAB|NO|no_ceiling|0.95+|qnn_resid | wf_oos | 0 | - | - | - | - | - | - | - | - | - | - | - | - | - | SHADOW |
| NCAAB|NO|no_ceiling|0.95+|qnn_resid | forward | 6468 | 0.9546 | 0.9750 | 0.9799 | 0.0002 | 0.0040 | -0.0259 | 0.0000 | 4.3775 | 3.5769 | -6.4534 | -5.0006 | 0.1928 | 0.0021 | SHADOW |
| NCAAB|YES|nonprot_yes_floor|0.95+|hier_shrink | wf_oos | 814 | 0.9705 | 0.9732 | 0.9750 | -0.0000 | -0.0003 | -0.0046 | 0.0000 | -0.5803 | -0.6160 | -0.7573 | -0.7197 | - | - | SHADOW |
| NCAAB|YES|nonprot_yes_floor|0.95+|hier_shrink | forward | 2205 | 0.9565 | 0.9742 | 0.9778 | 0.0001 | 0.0052 | -0.0218 | 0.0000 | 3.2322 | 3.2313 | -3.5288 | -3.5278 | 0.6777 | 0.0069 | SHADOW |
| NCAAB|YES|nonprot_yes_floor|all_0.80+|qnn_resid | wf_oos | 3103 | 0.8901 | 0.9000 | 0.9012 | -0.0004 | -0.0008 | -0.0124 | 0.0000 | -2.4340 | -2.1644 | -2.0210 | -1.7771 | - | - | SHADOW |
| NCAAB|YES|nonprot_yes_floor|all_0.80+|qnn_resid | forward | 8912 | 0.8867 | 0.9060 | 0.9108 | 0.0002 | 0.0013 | -0.0268 | 0.0000 | 3.4122 | 2.7758 | -4.1046 | -3.4372 | 1.0000 | 0.0264 | SHADOW |
| NCAAB|YES|nonprot_yes_floor|0.85-0.90|qnn_resid | wf_oos | 756 | 0.8479 | 0.8749 | 0.8769 | -0.0003 | -0.0015 | -0.0328 | 0.0000 | -0.8351 | -0.7644 | -2.2203 | -2.2103 | - | - | SHADOW |
| NCAAB|YES|nonprot_yes_floor|0.85-0.90|qnn_resid | forward | 2271 | 0.8503 | 0.8693 | 0.8760 | 0.0003 | 0.0014 | -0.0296 | 0.0000 | 2.6804 | 2.8342 | -2.9862 | -2.9623 | 1.0000 | 0.0327 | SHADOW |
| NCAAB|YES|nonprot_yes_floor|0.95+|temperature | wf_oos | 814 | 0.9705 | 0.9687 | 0.9750 | 0.0000 | 0.0000 | -0.0046 | 0.0000 | 0.0931 | 0.0914 | -0.7573 | -0.7197 | - | - | SHADOW |
| NCAAB|YES|nonprot_yes_floor|0.95+|temperature | forward | 2205 | 0.9565 | 0.9718 | 0.9778 | 0.0002 | 0.0052 | -0.0218 | 0.0000 | 2.6733 | 2.8020 | -3.5288 | -3.5278 | 1.0000 | 0.0330 | SHADOW |
| NBA|NO|no_ceiling|0.80-0.85|hier_shrink | wf_oos | 36935 | 0.8218 | 0.8164 | 0.8253 | -0.0001 | -0.0002 | -0.0042 | 0.0000 | -1.2619 | -1.1542 | -1.5801 | -1.5474 | - | - | REJECT |
| NBA|NO|no_ceiling|0.80-0.85|hier_shrink | forward | 657 | 0.7702 | 0.8157 | 0.8206 | 0.0005 | 0.0015 | -0.0625 | 0.0000 | 2.8838 | 2.6717 | -3.0329 | -2.8098 | 1.0000 | 0.0330 | REJECT |
| NCAAB|YES|nonprot_yes_floor|0.95+|beta | wf_oos | 814 | 0.9705 | 0.9721 | 0.9750 | -0.0000 | -0.0005 | -0.0046 | 0.0000 | -0.3972 | -0.3985 | -0.7573 | -0.7197 | - | - | SHADOW |
| NCAAB|YES|nonprot_yes_floor|0.95+|beta | forward | 2205 | 0.9565 | 0.9722 | 0.9778 | 0.0002 | 0.0045 | -0.0218 | 0.0000 | 2.5577 | 2.7042 | -3.5288 | -3.5278 | 1.0000 | 0.0447 | SHADOW |
| NFL|NO|no_ceiling|0.80-0.85|hier_shrink | wf_oos | 541 | 0.7061 | 0.7164 | 0.8167 | 0.0120 | 0.0353 | -0.1356 | 0.0000 | 2.5274 | 2.7345 | -4.6499 | -4.9517 | - | - | SHADOW |
| NFL|NO|no_ceiling|0.80-0.85|hier_shrink | forward | 0 | - | - | - | - | - | - | - | - | - | - | - | - | - | SHADOW |
| NFL|NO|no_ceiling|0.80-0.85|temperature | wf_oos | 541 | 0.7061 | 0.7153 | 0.8167 | 0.0121 | 0.0354 | -0.1356 | 0.0000 | 2.5128 | 2.6821 | -4.6499 | -4.9517 | - | - | SHADOW |
| NFL|NO|no_ceiling|0.80-0.85|temperature | forward | 0 | - | - | - | - | - | - | - | - | - | - | - | - | - | SHADOW |
| NFL|NO|no_ceiling|0.80-0.85|beta | wf_oos | 541 | 0.7061 | 0.7106 | 0.8167 | 0.0122 | 0.0356 | -0.1356 | 0.0000 | 2.4108 | 2.6092 | -4.6499 | -4.9517 | - | - | SHADOW |
| NFL|NO|no_ceiling|0.80-0.85|beta | forward | 0 | - | - | - | - | - | - | - | - | - | - | - | - | - | SHADOW |
| NCAAB|NO|no_ceiling|0.95+|hier_shrink | wf_oos | 0 | - | - | - | - | - | - | - | - | - | - | - | - | - | SHADOW |
| NCAAB|NO|no_ceiling|0.95+|hier_shrink | forward | 6468 | 0.9546 | 0.9530 | 0.9799 | 0.0006 | 0.0258 | -0.0259 | 0.0000 | 3.0242 | 2.3434 | -6.4534 | -5.0006 | 1.0000 | 0.0731 | SHADOW |
| NFL|NO|no_ceiling|all_0.80+|hier_shrink | wf_oos | 571 | 0.7180 | 0.7217 | 0.8217 | 0.0107 | 0.0312 | -0.1271 | 0.0000 | 2.3310 | 2.6277 | -4.5257 | -5.0392 | - | - | SHADOW |
| NFL|NO|no_ceiling|all_0.80+|hier_shrink | forward | 0 | - | - | - | - | - | - | - | - | - | - | - | - | - | SHADOW |
| NCAAB|YES|nonprot_yes_floor|all_0.80+|beta | wf_oos | 3103 | 0.8901 | 0.8885 | 0.9012 | -0.0001 | 0.0000 | -0.0124 | 0.0000 | -0.2688 | -0.2331 | -2.0210 | -1.7771 | - | - | SHADOW |
| NCAAB|YES|nonprot_yes_floor|all_0.80+|beta | forward | 8912 | 0.8867 | 0.8987 | 0.9108 | 0.0004 | 0.0031 | -0.0268 | 0.0000 | 2.7476 | 2.3158 | -4.1046 | -3.4372 | 1.0000 | 0.0782 | SHADOW |
| NCAAB|YES|nonprot_yes_floor|all_0.80+|temperature | wf_oos | 3103 | 0.8901 | 0.8888 | 0.9012 | 0.0001 | 0.0008 | -0.0124 | 0.0000 | 0.6852 | 0.5932 | -2.0210 | -1.7771 | - | - | SHADOW |
| NCAAB|YES|nonprot_yes_floor|all_0.80+|temperature | forward | 8912 | 0.8867 | 0.8988 | 0.9108 | 0.0004 | 0.0033 | -0.0268 | 0.0000 | 2.8182 | 2.3076 | -4.1046 | -3.4372 | 1.0000 | 0.0793 | SHADOW |
| NFL|NO|no_ceiling|all_0.80+|temperature | wf_oos | 571 | 0.7180 | 0.7205 | 0.8217 | 0.0106 | 0.0310 | -0.1271 | 0.0000 | 2.2984 | 2.5659 | -4.5257 | -5.0392 | - | - | SHADOW |
| NFL|NO|no_ceiling|all_0.80+|temperature | forward | 0 | - | - | - | - | - | - | - | - | - | - | - | - | - | SHADOW |
| NCAAB|YES|nonprot_yes_floor|0.95+|qnn_resid | wf_oos | 814 | 0.9705 | 0.9728 | 0.9750 | 0.0002 | 0.0027 | -0.0046 | 0.0000 | 1.7562 | 1.4795 | -0.7573 | -0.7197 | - | - | SHADOW |
| NCAAB|YES|nonprot_yes_floor|0.95+|qnn_resid | forward | 2205 | 0.9565 | 0.9761 | 0.9778 | 0.0001 | 0.0012 | -0.0218 | 0.0000 | 2.2587 | 2.4289 | -3.5288 | -3.5278 | 1.0000 | 0.0878 | SHADOW |
| NFL|NO|no_ceiling|all_0.80+|beta | wf_oos | 571 | 0.7180 | 0.7166 | 0.8217 | 0.0107 | 0.0311 | -0.1271 | 0.0000 | 2.2155 | 2.4986 | -4.5257 | -5.0392 | - | - | SHADOW |
| NFL|NO|no_ceiling|all_0.80+|beta | forward | 0 | - | - | - | - | - | - | - | - | - | - | - | - | - | SHADOW |
| NCAAB|YES|nonprot_yes_floor|0.85-0.90|temperature | wf_oos | 756 | 0.8479 | 0.8616 | 0.8769 | 0.0006 | 0.0032 | -0.0328 | 0.0000 | 1.6121 | 1.6158 | -2.2203 | -2.2103 | - | - | SHADOW |
| NCAAB|YES|nonprot_yes_floor|0.85-0.90|temperature | forward | 2271 | 0.8503 | 0.8609 | 0.8760 | 0.0006 | 0.0023 | -0.0296 | 0.0000 | 2.1409 | 2.1234 | -2.9862 | -2.9623 | 1.0000 | 0.1113 | SHADOW |
| NFL|NO|no_ceiling|0.80-0.85|xgb_resid | wf_oos | 541 | 0.7061 | 0.7012 | 0.8167 | 0.0153 | 0.0443 | -0.1356 | 0.0000 | 2.1225 | 2.1606 | -4.6499 | -4.9517 | - | - | SHADOW |
| NFL|NO|no_ceiling|0.80-0.85|xgb_resid | forward | 0 | - | - | - | - | - | - | - | - | - | - | - | - | - | SHADOW |
| NCAAB|YES|nonprot_yes_floor|0.90-0.95|hier_shrink | wf_oos | 750 | 0.9200 | 0.9075 | 0.9283 | -0.0001 | 0.0004 | -0.0087 | 0.0000 | -0.1295 | -0.1304 | -0.8399 | -0.8542 | - | - | SHADOW |
| NCAAB|YES|nonprot_yes_floor|0.90-0.95|hier_shrink | forward | 2995 | 0.9105 | 0.9184 | 0.9314 | 0.0004 | 0.0031 | -0.0223 | 0.0000 | 2.1039 | 2.1164 | -3.0584 | -3.0767 | 1.0000 | 0.1144 | SHADOW |
| NCAAB|YES|nonprot_yes_floor|0.90-0.95|qnn_resid | wf_oos | 750 | 0.9200 | 0.9255 | 0.9283 | -0.0001 | -0.0006 | -0.0087 | 0.0000 | -0.8625 | -0.7687 | -0.8399 | -0.8542 | - | - | SHADOW |
| NCAAB|YES|nonprot_yes_floor|0.90-0.95|qnn_resid | forward | 2995 | 0.9105 | 0.9272 | 0.9314 | 0.0001 | 0.0010 | -0.0223 | 0.0000 | 2.0976 | 2.1442 | -3.0584 | -3.0767 | 1.0000 | 0.1145 | SHADOW |
| NCAAB|YES|nonprot_yes_floor|0.80-0.85|qnn_resid | wf_oos | 783 | 0.8186 | 0.8241 | 0.8221 | -0.0012 | -0.0039 | -0.0043 | 0.0000 | -2.7299 | -2.5445 | -0.2512 | -0.2059 | - | - | SHADOW |
| NCAAB|YES|nonprot_yes_floor|0.80-0.85|qnn_resid | forward | 1441 | 0.7876 | 0.8122 | 0.8204 | 0.0006 | 0.0019 | -0.0398 | 0.0000 | 2.7078 | 2.0753 | -2.7272 | -2.0941 | 1.0000 | 0.1195 | SHADOW |
| NCAAB|YES|nonprot_yes_floor|0.90-0.95|temperature | wf_oos | 750 | 0.9200 | 0.9160 | 0.9283 | 0.0000 | 0.0007 | -0.0087 | 0.0000 | 0.1273 | 0.1277 | -0.8399 | -0.8542 | - | - | SHADOW |
| NCAAB|YES|nonprot_yes_floor|0.90-0.95|temperature | forward | 2995 | 0.9105 | 0.9192 | 0.9314 | 0.0003 | 0.0028 | -0.0223 | 0.0000 | 2.0209 | 2.0319 | -3.0584 | -3.0767 | 1.0000 | 0.1319 | SHADOW |
| NCAAB|YES|nonprot_yes_floor|0.85-0.90|beta | wf_oos | 756 | 0.8479 | 0.8518 | 0.8769 | 0.0009 | 0.0043 | -0.0328 | 0.0000 | 1.3066 | 1.3275 | -2.2203 | -2.2103 | - | - | SHADOW |
| NCAAB|YES|nonprot_yes_floor|0.85-0.90|beta | forward | 2271 | 0.8503 | 0.8598 | 0.8760 | 0.0006 | 0.0024 | -0.0296 | 0.0000 | 2.0437 | 2.0204 | -2.9862 | -2.9623 | 1.0000 | 0.1319 | SHADOW |
| NFL|NO|no_ceiling|0.80-0.85|isotonic | wf_oos | 541 | 0.7061 | 0.6957 | 0.8167 | 0.0118 | 0.0346 | -0.1356 | 0.0000 | 2.0062 | 2.1039 | -4.6499 | -4.9517 | - | - | SHADOW |
| NFL|NO|no_ceiling|0.80-0.85|isotonic | forward | 0 | - | - | - | - | - | - | - | - | - | - | - | - | - | SHADOW |
| NBA|NO|no_ceiling|0.80-0.85|temperature | wf_oos | 36935 | 0.8218 | 0.7908 | 0.8253 | -0.0010 | -0.0031 | -0.0042 | 0.0000 | -6.2964 | -6.0536 | -1.5801 | -1.5474 | - | - | REJECT |
| NBA|NO|no_ceiling|0.80-0.85|temperature | forward | 657 | 0.7702 | 0.7909 | 0.8206 | 0.0021 | 0.0063 | -0.0625 | 0.0000 | 2.1182 | 1.9630 | -3.0329 | -2.8098 | 1.0000 | 0.1487 | REJECT |
| NCAAB|YES|nonprot_yes_floor|all_0.80+|hier_shrink | wf_oos | 3103 | 0.8901 | 0.8900 | 0.9012 | 0.0001 | 0.0006 | -0.0124 | 0.0000 | 0.2396 | 0.2135 | -2.0210 | -1.7771 | - | - | SHADOW |
| NCAAB|YES|nonprot_yes_floor|all_0.80+|hier_shrink | forward | 8912 | 0.8867 | 0.8976 | 0.9108 | 0.0004 | 0.0032 | -0.0268 | 0.0000 | 2.1242 | 1.9478 | -4.1046 | -3.4372 | 1.0000 | 0.1532 | SHADOW |
| NCAAB|YES|nonprot_yes_floor|0.80-0.85|hier_shrink | wf_oos | 783 | 0.8186 | 0.8242 | 0.8221 | -0.0005 | -0.0018 | -0.0043 | 0.0000 | -1.9657 | -1.6373 | -0.2512 | -0.2059 | - | - | SHADOW |
| NCAAB|YES|nonprot_yes_floor|0.80-0.85|hier_shrink | forward | 1441 | 0.7876 | 0.8157 | 0.8204 | 0.0003 | 0.0010 | -0.0398 | 0.0000 | 2.5301 | 1.9428 | -2.7272 | -2.0941 | 1.0000 | 0.1542 | SHADOW |
| NFL|NO|no_ceiling|all_0.80+|xgb_resid | wf_oos | 571 | 0.7180 | 0.7049 | 0.8217 | 0.0131 | 0.0381 | -0.1271 | 0.0000 | 1.8990 | 2.0326 | -4.5257 | -5.0392 | - | - | SHADOW |
| NFL|NO|no_ceiling|all_0.80+|xgb_resid | forward | 0 | - | - | - | - | - | - | - | - | - | - | - | - | - | SHADOW |
| NCAAB|YES|nonprot_yes_floor|0.90-0.95|beta | wf_oos | 750 | 0.9200 | 0.9054 | 0.9283 | -0.0003 | -0.0008 | -0.0087 | 0.0000 | -0.5907 | -0.5991 | -0.8399 | -0.8542 | - | - | SHADOW |
| NCAAB|YES|nonprot_yes_floor|0.90-0.95|beta | forward | 2995 | 0.9105 | 0.9180 | 0.9314 | 0.0003 | 0.0029 | -0.0223 | 0.0000 | 1.8989 | 1.9082 | -3.0584 | -3.0767 | 1.0000 | 0.1679 | SHADOW |
| NFL|NO|no_ceiling|all_0.80+|isotonic | wf_oos | 571 | 0.7180 | 0.7046 | 0.8217 | 0.0104 | 0.0247 | -0.1271 | 0.0000 | 1.8480 | 2.0252 | -4.5257 | -5.0392 | - | - | SHADOW |
| NFL|NO|no_ceiling|all_0.80+|isotonic | forward | 0 | - | - | - | - | - | - | - | - | - | - | - | - | - | SHADOW |
| NBA|YES|nonprot_yes_floor|0.90-0.95|xgb_resid | wf_oos | 166 | 0.8374 | 0.7678 | 0.9209 | -0.0029 | 0.0099 | -0.0908 | 0.0000 | -0.2975 | -0.2892 | -2.6058 | -2.5220 | - | - | REJECT |
| NBA|YES|nonprot_yes_floor|0.90-0.95|xgb_resid | forward | 32 | 0.7500 | 0.8618 | 0.9200 | 0.0194 | 0.1045 | -0.1840 | 0.0000 | 1.8061 | 1.9026 | -2.0019 | -1.9407 | 1.0000 | 0.2014 | REJECT |
| NBA|YES|nonprot_yes_floor|0.80-0.85|hier_shrink | wf_oos | 577 | 0.7608 | 0.7358 | 0.8227 | 0.0032 | 0.0106 | -0.0751 | 0.0000 | 0.9546 | 0.9007 | -3.2252 | -3.0855 | - | - | REJECT |
| NBA|YES|nonprot_yes_floor|0.80-0.85|hier_shrink | forward | 53 | 0.6604 | 0.7491 | 0.8185 | 0.0171 | 0.0507 | -0.1941 | 0.0000 | 1.7841 | 1.7902 | -2.2860 | -2.2938 | 1.0000 | 0.2092 | REJECT |
| NBA|YES|nonprot_yes_floor|0.80-0.85|beta | wf_oos | 577 | 0.7608 | 0.7457 | 0.8227 | 0.0033 | 0.0109 | -0.0751 | 0.0000 | 1.1377 | 1.0662 | -3.2252 | -3.0855 | - | - | REJECT |
| NBA|YES|nonprot_yes_floor|0.80-0.85|beta | forward | 53 | 0.6604 | 0.7529 | 0.8185 | 0.0162 | 0.0482 | -0.1941 | 0.0000 | 1.7799 | 1.7783 | -2.2860 | -2.2938 | 1.0000 | 0.2107 | REJECT |
| NCAAB|YES|nonprot_yes_floor|0.80-0.85|beta | wf_oos | 783 | 0.8186 | 0.8209 | 0.8221 | -0.0008 | -0.0028 | -0.0043 | 0.0000 | -2.1812 | -1.8926 | -0.2512 | -0.2059 | - | - | SHADOW |
| NCAAB|YES|nonprot_yes_floor|0.80-0.85|beta | forward | 1441 | 0.7876 | 0.8073 | 0.8204 | 0.0007 | 0.0024 | -0.0398 | 0.0000 | 2.2335 | 1.7577 | -2.7272 | -2.0941 | 1.0000 | 0.2182 | SHADOW |
| NFL|NO|no_ceiling|0.80-0.85|lgbm_resid | wf_oos | 541 | 0.7061 | 0.6955 | 0.8167 | 0.0127 | 0.0389 | -0.1356 | 0.0000 | 1.7083 | 1.7617 | -4.6499 | -4.9517 | - | - | SHADOW |
| NFL|NO|no_ceiling|0.80-0.85|lgbm_resid | forward | 0 | - | - | - | - | - | - | - | - | - | - | - | - | - | SHADOW |
| NBA|YES|nonprot_yes_floor|all_0.80+|xgb_resid | wf_oos | 1097 | 0.7803 | 0.7596 | 0.8602 | 0.0034 | 0.0235 | -0.0922 | 0.0000 | 0.8665 | 0.7795 | -4.6852 | -4.2961 | - | - | REJECT |
| NBA|YES|nonprot_yes_floor|all_0.80+|xgb_resid | forward | 151 | 0.7748 | 0.8512 | 0.8697 | 0.0093 | 0.0582 | -0.1088 | 0.0000 | 1.6858 | 2.3430 | -2.6454 | -2.9432 | 1.0000 | 0.2493 | REJECT |
| NBA|YES|nonprot_yes_floor|0.80-0.85|isotonic | wf_oos | 577 | 0.7608 | 0.7315 | 0.8227 | 0.0013 | 0.0067 | -0.0751 | 0.0000 | 0.3302 | 0.2990 | -3.2252 | -3.0855 | - | - | REJECT |
| NBA|YES|nonprot_yes_floor|0.80-0.85|isotonic | forward | 53 | 0.6604 | 0.7310 | 0.8185 | 0.0221 | 0.0620 | -0.1941 | 0.0000 | 1.6662 | 1.6836 | -2.2860 | -2.2938 | 1.0000 | 0.2584 | REJECT |
| NFL|YES|prot_yes_floor|0.80-0.85|xgb_resid | wf_oos | 184 | 0.7283 | 0.7758 | 0.8155 | 0.0048 | 0.0146 | -0.1075 | 0.0000 | 1.7688 | 1.6549 | -2.7325 | -2.5603 | - | - | SHADOW |
| NFL|YES|prot_yes_floor|0.80-0.85|xgb_resid | forward | 0 | - | - | - | - | - | - | - | - | - | - | - | - | - | SHADOW |
| NFL|YES|prot_yes_floor|all_0.80+|xgb_resid | wf_oos | 184 | 0.7283 | 0.7758 | 0.8155 | 0.0048 | 0.0146 | -0.1075 | 0.0000 | 1.7688 | 1.6549 | -2.7325 | -2.5603 | - | - | SHADOW |
| NFL|YES|prot_yes_floor|all_0.80+|xgb_resid | forward | 0 | - | - | - | - | - | - | - | - | - | - | - | - | - | SHADOW |

## WS2_no_ceiling_veto (20 candidates; top 20 by clustered t)

| candidate | split | n | hit | mean pred | mean ask | Brier d vs ask | LL d vs ask | EV/$ | EV d | t Brier (game) | t Brier (date) | t edge (game) | t edge (date) | Bonf p | BH q | decision |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| NFL|no_ceiling_veto_top20_smash|qnn | wf_oos | 456 | 0.7347 | 0.8095 | 0.8242 | 0.0024 | 0.0066 | -0.1096 | 0.0176 | 2.5390 | 2.7503 | -3.6828 | -4.0462 | - | - | SHADOW |
| NFL|no_ceiling_veto_top20_smash|qnn | forward | 0 | - | - | - | - | - | - | - | - | - | - | - | - | - | SHADOW |
| NCAAB|no_ceiling_veto_top20_smash|lgbm | wf_oos | 0 | - | - | - | - | - | - | - | - | - | - | - | - | - | SHADOW |
| NCAAB|no_ceiling_veto_top20_smash|lgbm | forward | 13396 | 0.9236 | 0.9323 | 0.9453 | 0.0003 | 0.0119 | -0.0229 | -0.0022 | 2.2910 | 1.8436 | -6.0404 | -5.0859 | 1.0000 | 0.1880 | SHADOW |
| NCAAB|no_ceiling_veto_top20_smash|ensemble | wf_oos | 0 | - | - | - | - | - | - | - | - | - | - | - | - | - | SHADOW |
| NCAAB|no_ceiling_veto_top20_smash|ensemble | forward | 13544 | 0.9230 | 0.9287 | 0.9444 | 0.0003 | 0.0118 | -0.0226 | -0.0018 | 2.3813 | 1.8037 | -5.9059 | -4.9544 | 1.0000 | 0.2014 | SHADOW |
| NFL|no_ceiling_veto_top20_smash|ensemble | wf_oos | 456 | 0.7347 | 0.7266 | 0.8233 | 0.0085 | 0.0246 | -0.1087 | 0.0184 | 1.7058 | 1.9269 | -3.5310 | -3.8357 | - | - | SHADOW |
| NFL|no_ceiling_veto_top20_smash|ensemble | forward | 0 | - | - | - | - | - | - | - | - | - | - | - | - | - | SHADOW |
| NHL|no_ceiling_veto_top20_smash|ensemble | wf_oos | 241 | 0.8465 | 0.8774 | 0.9175 | 0.0042 | 0.0337 | -0.0769 | -0.0092 | 1.6098 | 1.6013 | -2.5551 | -2.5184 | - | - | SHADOW |
| NHL|no_ceiling_veto_top20_smash|ensemble | forward | 0 | - | - | - | - | - | - | - | - | - | - | - | - | - | SHADOW |
| NHL|no_ceiling_veto_top20_smash|catboost | wf_oos | 241 | 0.8548 | 0.8769 | 0.9131 | 0.0042 | 0.0319 | -0.0618 | 0.0059 | 1.5492 | 1.5460 | -2.0016 | -1.9536 | - | - | SHADOW |
| NHL|no_ceiling_veto_top20_smash|catboost | forward | 0 | - | - | - | - | - | - | - | - | - | - | - | - | - | SHADOW |
| NHL|no_ceiling_veto_top20_smash|lgbm | wf_oos | 241 | 0.8382 | 0.8710 | 0.9160 | 0.0046 | 0.0359 | -0.0847 | -0.0170 | 1.2341 | 1.2306 | -2.6326 | -2.5947 | - | - | SHADOW |
| NHL|no_ceiling_veto_top20_smash|lgbm | forward | 0 | - | - | - | - | - | - | - | - | - | - | - | - | - | SHADOW |
| NFL|no_ceiling_veto_top20_smash|xgb | wf_oos | 456 | 0.7347 | 0.7077 | 0.8229 | 0.0071 | 0.0210 | -0.1084 | 0.0187 | 1.1922 | 1.3951 | -3.4891 | -3.7551 | - | - | SHADOW |
| NFL|no_ceiling_veto_top20_smash|xgb | forward | 0 | - | - | - | - | - | - | - | - | - | - | - | - | - | SHADOW |
| NFL|no_ceiling_veto_top20_smash|catboost | wf_oos | 455 | 0.7385 | 0.7186 | 0.8229 | 0.0065 | 0.0200 | -0.1035 | 0.0237 | 1.1671 | 1.4555 | -3.3878 | -4.1252 | - | - | SHADOW |
| NFL|no_ceiling_veto_top20_smash|catboost | forward | 0 | - | - | - | - | - | - | - | - | - | - | - | - | - | SHADOW |
| NFL|no_ceiling_veto_top20_smash|lgbm | wf_oos | 456 | 0.7390 | 0.6825 | 0.8234 | 0.0036 | 0.0124 | -0.1033 | 0.0238 | 0.5063 | 0.4844 | -3.3951 | -3.1500 | - | - | SHADOW |
| NFL|no_ceiling_veto_top20_smash|lgbm | forward | 0 | - | - | - | - | - | - | - | - | - | - | - | - | - | SHADOW |
| NBA|no_ceiling_veto_top20_smash|ensemble | wf_oos | 176520 | 0.9274 | 0.9243 | 0.9426 | 0.0005 | 0.0063 | -0.0158 | 0.0008 | 9.4913 | 9.2858 | -15.0312 | -14.6588 | - | - | REJECT |
| NBA|no_ceiling_veto_top20_smash|ensemble | forward | 1895 | 0.9129 | 0.8912 | 0.9255 | -0.0002 | 0.0046 | -0.0128 | 0.0109 | -0.2928 | -0.2577 | -1.3625 | -1.1231 | 1.0000 | 0.8831 | REJECT |
| NBA|no_ceiling_veto_top20_smash|catboost | wf_oos | 176520 | 0.9268 | 0.9214 | 0.9431 | 0.0004 | 0.0053 | -0.0169 | -0.0004 | 7.7221 | 7.6736 | -16.0849 | -16.0388 | - | - | REJECT |
| NBA|no_ceiling_veto_top20_smash|catboost | forward | 1951 | 0.9067 | 0.8851 | 0.9203 | -0.0006 | 0.0029 | -0.0140 | 0.0098 | -0.6038 | -0.5191 | -1.4623 | -1.3268 | 1.0000 | 0.7875 | REJECT |
| NBA|no_ceiling_veto_top20_smash|lgbm | wf_oos | 176520 | 0.9274 | 0.9255 | 0.9425 | 0.0005 | 0.0063 | -0.0157 | 0.0009 | 9.5324 | 9.5634 | -15.0754 | -14.7731 | - | - | REJECT |
| NBA|no_ceiling_veto_top20_smash|lgbm | forward | 2179 | 0.9055 | 0.8937 | 0.9181 | -0.0003 | 0.0026 | -0.0131 | 0.0106 | -0.6170 | -0.4641 | -1.5593 | -1.2945 | 1.0000 | 0.7790 | REJECT |
| NBA|no_ceiling_veto_top20_smash|qnn | wf_oos | 176520 | 0.9247 | 0.9294 | 0.9388 | -0.0002 | 0.0001 | -0.0146 | 0.0020 | -3.1347 | -3.0201 | -13.1698 | -12.9178 | - | - | REJECT |
| NBA|no_ceiling_veto_top20_smash|qnn | forward | 1517 | 0.9229 | 0.8937 | 0.9327 | -0.0006 | 0.0043 | -0.0096 | 0.0142 | -0.6511 | -0.5369 | -0.8858 | -0.7035 | 1.0000 | 0.7628 | REJECT |
| NBA|no_ceiling_veto_top20_smash|xgb | wf_oos | 176520 | 0.9274 | 0.9259 | 0.9430 | 0.0006 | 0.0067 | -0.0162 | 0.0004 | 10.5769 | 10.3550 | -15.5158 | -15.2157 | - | - | REJECT |
| NBA|no_ceiling_veto_top20_smash|xgb | forward | 2277 | 0.9060 | 0.8990 | 0.9169 | -0.0003 | 0.0021 | -0.0111 | 0.0126 | -0.7522 | -0.5663 | -1.3881 | -1.0386 | 1.0000 | 0.7156 | REJECT |
| NHL|no_ceiling_veto_top20_smash|qnn | wf_oos | 241 | 0.8506 | 0.9222 | 0.9199 | -0.0008 | -0.0067 | -0.0750 | -0.0073 | -2.2054 | -2.1973 | -2.4053 | -2.3832 | - | - | REJECT |
| NHL|no_ceiling_veto_top20_smash|qnn | forward | 403 | 0.9107 | 0.8868 | 0.9097 | -0.0009 | -0.0046 | 0.0014 | -0.0101 | -1.1550 | -1.3515 | 0.0581 | 0.0812 | 1.0000 | 0.3815 | REJECT |
| NCAAB|no_ceiling_veto_top20_smash|qnn | wf_oos | 0 | - | - | - | - | - | - | - | - | - | - | - | - | - | SHADOW |
| NCAAB|no_ceiling_veto_top20_smash|qnn | forward | 13544 | 0.9228 | 0.9447 | 0.9444 | -0.0000 | -0.0006 | -0.0228 | -0.0021 | -2.4676 | -2.3965 | -6.0208 | -5.0638 | 1.0000 | 0.0559 | SHADOW |
| NHL|no_ceiling_veto_top20_smash|xgb | wf_oos | 241 | 0.8465 | 0.8461 | 0.9174 | 0.0049 | 0.0369 | -0.0768 | -0.0091 | 1.1069 | 1.1008 | -2.5555 | -2.5287 | - | - | REJECT |
| NHL|no_ceiling_veto_top20_smash|xgb | forward | 372 | 0.9113 | 0.8115 | 0.9038 | -0.0103 | -0.0405 | 0.0085 | -0.0030 | -3.8454 | -4.5618 | 0.4909 | 0.6313 | 0.0055 | 0.0001 | REJECT |
| NCAAB|no_ceiling_veto_top20_smash|catboost | wf_oos | 0 | - | - | - | - | - | - | - | - | - | - | - | - | - | SHADOW |
| NCAAB|no_ceiling_veto_top20_smash|catboost | forward | 13542 | 0.9231 | 0.8739 | 0.9437 | -0.0028 | -0.0059 | -0.0218 | -0.0010 | -6.1213 | -5.0205 | -5.6530 | -4.7269 | 0.0000 | 0.0000 | SHADOW |
| NCAAB|no_ceiling_veto_top20_smash|xgb | wf_oos | 0 | - | - | - | - | - | - | - | - | - | - | - | - | - | SHADOW |
| NCAAB|no_ceiling_veto_top20_smash|xgb | forward | 13536 | 0.9227 | 0.9658 | 0.9444 | -0.0019 | -0.0083 | -0.0229 | -0.0022 | -8.0620 | -7.6493 | -6.0396 | -5.2209 | 0.0000 | 0.0000 | SHADOW |

## WS2_right_tail (48 candidates; top 40 by clustered t)

| candidate | split | n | hit | mean pred | mean ask | Brier d vs ask | LL d vs ask | EV/$ | EV d | t Brier (game) | t Brier (date) | t edge (game) | t edge (date) | Bonf p | BH q | decision |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| NFL|right_tail_all|qnn | wf_oos | 9106 | 0.4463 | 0.4614 | 0.4948 | 0.0087 | 0.0182 | -0.0940 | 0.0000 | 7.9610 | 6.0036 | -5.2239 | -4.2853 | - | - | SHADOW |
| NFL|right_tail_all|qnn | forward | 0 | - | - | - | - | - | - | - | - | - | - | - | - | - | SHADOW |
| NFL|right_tail_normal|qnn | wf_oos | 8357 | 0.4510 | 0.4660 | 0.4998 | 0.0085 | 0.0181 | -0.0957 | 0.0000 | 7.6313 | 5.9312 | -5.1506 | -4.2774 | - | - | SHADOW |
| NFL|right_tail_normal|qnn | forward | 0 | - | - | - | - | - | - | - | - | - | - | - | - | - | SHADOW |
| NFL|right_tail_all|ensemble | wf_oos | 9106 | 0.4463 | 0.4645 | 0.4948 | 0.0084 | 0.0178 | -0.0940 | 0.0000 | 7.1331 | 5.6810 | -5.2239 | -4.2853 | - | - | SHADOW |
| NFL|right_tail_all|ensemble | forward | 0 | - | - | - | - | - | - | - | - | - | - | - | - | - | SHADOW |
| NFL|right_tail_normal|ensemble | wf_oos | 8357 | 0.4510 | 0.4685 | 0.4998 | 0.0081 | 0.0172 | -0.0957 | 0.0000 | 6.7063 | 5.4323 | -5.1506 | -4.2774 | - | - | SHADOW |
| NFL|right_tail_normal|ensemble | forward | 0 | - | - | - | - | - | - | - | - | - | - | - | - | - | SHADOW |
| NFL|right_tail_all|xgb | wf_oos | 9106 | 0.4463 | 0.4615 | 0.4948 | 0.0077 | 0.0164 | -0.0940 | 0.0000 | 5.9971 | 4.9326 | -5.2239 | -4.2853 | - | - | SHADOW |
| NFL|right_tail_all|xgb | forward | 0 | - | - | - | - | - | - | - | - | - | - | - | - | - | SHADOW |
| NFL|right_tail_all|catboost | wf_oos | 9106 | 0.4463 | 0.4712 | 0.4948 | 0.0070 | 0.0148 | -0.0940 | 0.0000 | 5.6683 | 4.6686 | -5.2239 | -4.2853 | - | - | SHADOW |
| NFL|right_tail_all|catboost | forward | 0 | - | - | - | - | - | - | - | - | - | - | - | - | - | SHADOW |
| NFL|right_tail_all|lgbm | wf_oos | 9106 | 0.4463 | 0.4641 | 0.4948 | 0.0075 | 0.0160 | -0.0940 | 0.0000 | 5.6044 | 4.6019 | -5.2239 | -4.2853 | - | - | SHADOW |
| NFL|right_tail_all|lgbm | forward | 0 | - | - | - | - | - | - | - | - | - | - | - | - | - | SHADOW |
| NFL|right_tail_normal|xgb | wf_oos | 8357 | 0.4510 | 0.4651 | 0.4998 | 0.0073 | 0.0155 | -0.0957 | 0.0000 | 5.4752 | 4.5543 | -5.1506 | -4.2774 | - | - | SHADOW |
| NFL|right_tail_normal|xgb | forward | 0 | - | - | - | - | - | - | - | - | - | - | - | - | - | SHADOW |
| NFL|right_tail_normal|catboost | wf_oos | 8357 | 0.4510 | 0.4752 | 0.4998 | 0.0067 | 0.0142 | -0.0957 | 0.0000 | 5.3342 | 4.4666 | -5.1506 | -4.2774 | - | - | SHADOW |
| NFL|right_tail_normal|catboost | forward | 0 | - | - | - | - | - | - | - | - | - | - | - | - | - | SHADOW |
| NFL|right_tail_normal|lgbm | wf_oos | 8357 | 0.4510 | 0.4677 | 0.4998 | 0.0073 | 0.0155 | -0.0957 | 0.0000 | 5.3660 | 4.4391 | -5.1506 | -4.2774 | - | - | SHADOW |
| NFL|right_tail_normal|lgbm | forward | 0 | - | - | - | - | - | - | - | - | - | - | - | - | - | SHADOW |
| NFL|right_tail_extreme|qnn | wf_oos | 749 | 0.3939 | 0.4103 | 0.4396 | 0.0101 | 0.0198 | -0.0746 | 0.0000 | 3.0130 | 3.5096 | -1.6573 | -1.7769 | - | - | SHADOW |
| NFL|right_tail_extreme|qnn | forward | 0 | - | - | - | - | - | - | - | - | - | - | - | - | - | SHADOW |
| NFL|right_tail_extreme|ensemble | wf_oos | 749 | 0.3939 | 0.4203 | 0.4396 | 0.0116 | 0.0245 | -0.0746 | 0.0000 | 2.8695 | 3.5661 | -1.6573 | -1.7769 | - | - | SHADOW |
| NFL|right_tail_extreme|ensemble | forward | 0 | - | - | - | - | - | - | - | - | - | - | - | - | - | SHADOW |
| NFL|right_tail_extreme|xgb | wf_oos | 749 | 0.3939 | 0.4205 | 0.4396 | 0.0121 | 0.0262 | -0.0746 | 0.0000 | 2.7415 | 3.4185 | -1.6573 | -1.7769 | - | - | SHADOW |
| NFL|right_tail_extreme|xgb | forward | 0 | - | - | - | - | - | - | - | - | - | - | - | - | - | SHADOW |
| NHL|right_tail_all|qnn | wf_oos | 2502 | 0.4009 | 0.4107 | 0.4529 | 0.0025 | 0.0052 | -0.1091 | 0.0000 | 2.7266 | 2.7412 | -5.1018 | -5.1832 | - | - | SHADOW |
| NHL|right_tail_all|qnn | forward | 0 | - | - | - | - | - | - | - | - | - | - | - | - | - | SHADOW |
| NFL|right_tail_extreme|catboost | wf_oos | 749 | 0.3939 | 0.4261 | 0.4396 | 0.0101 | 0.0217 | -0.0746 | 0.0000 | 2.3037 | 2.8454 | -1.6573 | -1.7769 | - | - | SHADOW |
| NFL|right_tail_extreme|catboost | forward | 0 | - | - | - | - | - | - | - | - | - | - | - | - | - | SHADOW |
| NHL|right_tail_extreme|qnn | wf_oos | 262 | 0.2519 | 0.2949 | 0.3396 | 0.0059 | 0.0136 | -0.2419 | 0.0000 | 2.2324 | 2.2324 | -3.5551 | -3.5534 | - | - | SHADOW |
| NHL|right_tail_extreme|qnn | forward | 0 | - | - | - | - | - | - | - | - | - | - | - | - | - | SHADOW |
| NHL|right_tail_all|ensemble | wf_oos | 2502 | 0.4009 | 0.4163 | 0.4529 | 0.0022 | 0.0045 | -0.1091 | 0.0000 | 2.2279 | 2.2989 | -5.1018 | -5.1832 | - | - | SHADOW |
| NHL|right_tail_all|ensemble | forward | 0 | - | - | - | - | - | - | - | - | - | - | - | - | - | SHADOW |
| NHL|right_tail_normal|qnn | wf_oos | 2240 | 0.4183 | 0.4243 | 0.4661 | 0.0021 | 0.0042 | -0.0936 | 0.0000 | 2.1682 | 2.1768 | -4.3065 | -4.3610 | - | - | SHADOW |
| NHL|right_tail_normal|qnn | forward | 0 | - | - | - | - | - | - | - | - | - | - | - | - | - | SHADOW |
| NFL|right_tail_extreme|lgbm | wf_oos | 749 | 0.3939 | 0.4242 | 0.4396 | 0.0098 | 0.0213 | -0.0746 | 0.0000 | 2.0342 | 2.6078 | -1.6573 | -1.7769 | - | - | SHADOW |
| NFL|right_tail_extreme|lgbm | forward | 0 | - | - | - | - | - | - | - | - | - | - | - | - | - | SHADOW |
| NHL|right_tail_extreme|ensemble | wf_oos | 262 | 0.2519 | 0.3051 | 0.3396 | 0.0051 | 0.0120 | -0.2419 | 0.0000 | 2.0069 | 2.0081 | -3.5551 | -3.5534 | - | - | SHADOW |
| NHL|right_tail_extreme|ensemble | forward | 0 | - | - | - | - | - | - | - | - | - | - | - | - | - | SHADOW |
| NHL|right_tail_normal|ensemble | wf_oos | 2240 | 0.4183 | 0.4293 | 0.4661 | 0.0018 | 0.0036 | -0.0936 | 0.0000 | 1.7445 | 1.7919 | -4.3065 | -4.3610 | - | - | SHADOW |
| NHL|right_tail_normal|ensemble | forward | 0 | - | - | - | - | - | - | - | - | - | - | - | - | - | SHADOW |
| NHL|right_tail_all|catboost | wf_oos | 2502 | 0.4009 | 0.4095 | 0.4529 | 0.0022 | 0.0043 | -0.1091 | 0.0000 | 1.7394 | 1.7843 | -5.1018 | -5.1832 | - | - | SHADOW |
| NHL|right_tail_all|catboost | forward | 0 | - | - | - | - | - | - | - | - | - | - | - | - | - | SHADOW |
| NHL|right_tail_extreme|xgb | wf_oos | 262 | 0.2519 | 0.3154 | 0.3396 | 0.0045 | 0.0108 | -0.2419 | 0.0000 | 1.6020 | 1.6037 | -3.5551 | -3.5534 | - | - | SHADOW |
| NHL|right_tail_extreme|xgb | forward | 0 | - | - | - | - | - | - | - | - | - | - | - | - | - | SHADOW |
| NHL|right_tail_extreme|catboost | wf_oos | 262 | 0.2519 | 0.2988 | 0.3396 | 0.0045 | 0.0091 | -0.2419 | 0.0000 | 1.4658 | 1.4663 | -3.5551 | -3.5534 | - | - | SHADOW |
| NHL|right_tail_extreme|catboost | forward | 0 | - | - | - | - | - | - | - | - | - | - | - | - | - | SHADOW |
| NCAAF|right_tail_all|cla_p1 | wf_oos | 10430 | 0.2439 | 0.2456 | 0.2429 | 0.0013 | 0.0034 | -0.0402 | 0.0000 | 1.4422 | 2.4194 | 0.1367 | 0.2101 | - | - | SHADOW |
| NCAAF|right_tail_all|cla_p1 | forward | 0 | - | - | - | - | - | - | - | - | - | - | - | - | - | SHADOW |
| NHL|right_tail_normal|catboost | wf_oos | 2240 | 0.4183 | 0.4224 | 0.4661 | 0.0019 | 0.0037 | -0.0936 | 0.0000 | 1.4292 | 1.4588 | -4.3065 | -4.3610 | - | - | SHADOW |
| NHL|right_tail_normal|catboost | forward | 0 | - | - | - | - | - | - | - | - | - | - | - | - | - | SHADOW |
| NCAAF|right_tail_normal|cla_p1 | wf_oos | 4422 | 0.4412 | 0.4323 | 0.4304 | 0.0023 | 0.0049 | 0.0335 | 0.0000 | 1.4218 | 3.2176 | 0.9723 | 1.3895 | - | - | SHADOW |
| NCAAF|right_tail_normal|cla_p1 | forward | 0 | - | - | - | - | - | - | - | - | - | - | - | - | - | SHADOW |
| NBA|right_tail_all|ensemble | wf_oos | 44726 | 0.5013 | 0.5067 | 0.5528 | 0.0022 | 0.0050 | -0.0974 | 0.0000 | 5.7557 | 5.4424 | -14.5002 | -14.6158 | - | - | REJECT |
| NBA|right_tail_all|ensemble | forward | 96 | 0.6875 | 0.7222 | 0.7535 | 0.0057 | 0.0349 | -0.0681 | 0.0000 | 1.3150 | 1.9912 | -1.1702 | -1.1467 | 1.0000 | 0.3980 | REJECT |
| NBA|right_tail_all|xgb | wf_oos | 44726 | 0.5013 | 0.5101 | 0.5528 | 0.0017 | 0.0041 | -0.0974 | 0.0000 | 4.3829 | 4.1365 | -14.5002 | -14.6158 | - | - | REJECT |
| NBA|right_tail_all|xgb | forward | 96 | 0.6875 | 0.7560 | 0.7535 | 0.0042 | 0.0235 | -0.0681 | 0.0000 | 1.2955 | 1.7214 | -1.1702 | -1.1467 | 1.0000 | 0.4027 | REJECT |
| NBA|right_tail_normal|ensemble | wf_oos | 42709 | 0.5028 | 0.5085 | 0.5531 | 0.0021 | 0.0045 | -0.0953 | 0.0000 | 6.1872 | 6.3147 | -14.3428 | -14.7608 | - | - | REJECT |
| NBA|right_tail_normal|ensemble | forward | 88 | 0.6932 | 0.7242 | 0.7542 | 0.0050 | 0.0311 | -0.0618 | 0.0000 | 1.1717 | 1.6744 | -1.0087 | -0.9584 | 1.0000 | 0.4749 | REJECT |
| NBA|right_tail_all|catboost | wf_oos | 44726 | 0.5013 | 0.5011 | 0.5528 | 0.0019 | 0.0043 | -0.0974 | 0.0000 | 4.4055 | 4.2306 | -14.5002 | -14.6158 | - | - | REJECT |
| NBA|right_tail_all|catboost | forward | 96 | 0.6875 | 0.6803 | 0.7535 | 0.0104 | 0.0570 | -0.0681 | 0.0000 | 1.1106 | 1.4082 | -1.1702 | -1.1467 | 1.0000 | 0.4988 | REJECT |
| NHL|right_tail_all|xgb | wf_oos | 2502 | 0.4009 | 0.4204 | 0.4529 | 0.0012 | 0.0027 | -0.1091 | 0.0000 | 1.1070 | 1.1475 | -5.1018 | -5.1832 | - | - | SHADOW |
| NHL|right_tail_all|xgb | forward | 0 | - | - | - | - | - | - | - | - | - | - | - | - | - | SHADOW |
| NCAAF|right_tail_extreme|cla_p1 | wf_oos | 6008 | 0.0987 | 0.1082 | 0.1049 | 0.0005 | 0.0022 | -0.0945 | 0.0000 | 1.0653 | 1.0371 | -1.0537 | -1.9314 | - | - | SHADOW |
| NCAAF|right_tail_extreme|cla_p1 | forward | 0 | - | - | - | - | - | - | - | - | - | - | - | - | - | SHADOW |
| NBA|right_tail_normal|xgb | wf_oos | 42709 | 0.5028 | 0.5124 | 0.5531 | 0.0016 | 0.0036 | -0.0953 | 0.0000 | 4.7861 | 4.8202 | -14.3428 | -14.7608 | - | - | REJECT |
| NBA|right_tail_normal|xgb | forward | 88 | 0.6932 | 0.7569 | 0.7542 | 0.0035 | 0.0201 | -0.0618 | 0.0000 | 1.0357 | 1.2470 | -1.0087 | -0.9584 | 1.0000 | 0.5356 | REJECT |
| NBA|right_tail_normal|catboost | wf_oos | 42709 | 0.5028 | 0.5028 | 0.5531 | 0.0018 | 0.0040 | -0.0953 | 0.0000 | 4.7682 | 4.9657 | -14.3428 | -14.7608 | - | - | REJECT |
| NBA|right_tail_normal|catboost | forward | 88 | 0.6932 | 0.6823 | 0.7542 | 0.0094 | 0.0516 | -0.0618 | 0.0000 | 0.9947 | 1.2547 | -1.0087 | -0.9584 | 1.0000 | 0.5649 | REJECT |
| NBA|right_tail_extreme|xgb | wf_oos | 2017 | 0.4700 | 0.4621 | 0.5465 | 0.0040 | 0.0148 | -0.1412 | 0.0000 | 1.1196 | 1.0067 | -4.8388 | -4.6752 | - | - | SHADOW |
| NBA|right_tail_extreme|xgb | forward | 8 | 0.6250 | 0.7466 | 0.7462 | 0.0111 | 0.0614 | -0.1380 | 0.0000 | 0.9662 | 1.0886 | -0.6256 | -0.9326 | 1.0000 | 0.5868 | SHADOW |
| NHL|right_tail_extreme|lgbm | wf_oos | 262 | 0.2519 | 0.3114 | 0.3396 | 0.0029 | 0.0074 | -0.2419 | 0.0000 | 0.9504 | 0.9505 | -3.5551 | -3.5534 | - | - | SHADOW |
| NHL|right_tail_extreme|lgbm | forward | 0 | - | - | - | - | - | - | - | - | - | - | - | - | - | SHADOW |
| NBA|right_tail_all|lgbm | wf_oos | 44726 | 0.5013 | 0.5064 | 0.5528 | 0.0018 | 0.0043 | -0.0974 | 0.0000 | 4.4605 | 4.2187 | -14.5002 | -14.6158 | - | - | REJECT |
| NBA|right_tail_all|lgbm | forward | 96 | 0.6875 | 0.7238 | 0.7535 | 0.0034 | 0.0273 | -0.0681 | 0.0000 | 0.8102 | 1.2127 | -1.1702 | -1.1467 | 1.0000 | 0.6854 | REJECT |
| NHL|right_tail_normal|xgb | wf_oos | 2240 | 0.4183 | 0.4326 | 0.4661 | 0.0008 | 0.0017 | -0.0936 | 0.0000 | 0.7177 | 0.7425 | -4.3065 | -4.3610 | - | - | SHADOW |
| NHL|right_tail_normal|xgb | forward | 0 | - | - | - | - | - | - | - | - | - | - | - | - | - | SHADOW |
| NBA|right_tail_normal|lgbm | wf_oos | 42709 | 0.5028 | 0.5083 | 0.5531 | 0.0018 | 0.0039 | -0.0953 | 0.0000 | 4.8698 | 4.8625 | -14.3428 | -14.7608 | - | - | REJECT |
| NBA|right_tail_normal|lgbm | forward | 88 | 0.6932 | 0.7257 | 0.7542 | 0.0027 | 0.0232 | -0.0618 | 0.0000 | 0.6626 | 0.8580 | -1.0087 | -0.9584 | 1.0000 | 0.7569 | REJECT |

## WS3_line_relative_tail_totals (534 candidates; top 40 by clustered t)

| candidate | split | n | hit | mean pred | mean ask | Brier d vs ask | LL d vs ask | EV/$ | EV d | t Brier (game) | t Brier (date) | t edge (game) | t edge (date) | Bonf p | BH q | decision |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| NFL|class:SD14c|qnn | wf_oos | 947 | 0.9673 | 0.9646 | 0.9683 | 0.0001 | 0.0008 | -0.0010 | 0.0000 | 0.7597 | 0.7049 | -0.1702 | -0.1578 | - | - | PROMOTE |
| NFL|class:SD14c|qnn | forward | 44 | 1.0000 | 0.9695 | 0.9684 | 0.0001 | 0.0011 | 0.0326 | 0.0000 | 33.9164 | 47.4878 | 29825499857502052.0000 | 15786248623860798.0000 | 0.0000 | 0.0000 | PROMOTE |
| NFL|class:SD14c|cla_p1 | wf_oos | 947 | 0.9673 | 0.9692 | 0.9683 | -0.0001 | -0.0013 | -0.0010 | 0.0000 | -1.1222 | -1.0140 | -0.1702 | -0.1578 | - | - | REJECT |
| NFL|class:SD14c|cla_p1 | forward | 44 | 1.0000 | 0.9703 | 0.9684 | 0.0001 | 0.0019 | 0.0326 | 0.0000 | 13.2612 | 17.5528 | 29825499857502052.0000 | 15786248623860798.0000 | 0.0000 | 0.0000 | REJECT |
| NFL|class:SD17c|xgb | wf_oos | 947 | 0.9831 | 0.9804 | 0.9780 | 0.0000 | 0.0005 | 0.0052 | 0.0000 | 0.6948 | 0.6718 | 1.2190 | 1.1198 | - | - | PROMOTE |
| NFL|class:SD17c|xgb | forward | 44 | 1.0000 | 0.9825 | 0.9795 | 0.0001 | 0.0030 | 0.0209 | 0.0000 | 11.6252 | 15.0888 | - | - | 0.0000 | 0.0000 | PROMOTE |
| NFL|class:SD24c|cla_p1 | wf_oos | 947 | 0.9937 | 0.9926 | 0.9922 | -0.0000 | -0.0013 | 0.0015 | 0.0000 | -1.0126 | -1.0085 | 0.5690 | 0.5773 | - | - | REJECT |
| NFL|class:SD24c|cla_p1 | forward | 44 | 1.0000 | 0.9943 | 0.9930 | 0.0000 | 0.0013 | 0.0071 | 0.0000 | 10.0538 | 14.3278 | - | - | 0.0000 | 0.0000 | REJECT |
| NFL|class:SD17c|qnn | wf_oos | 947 | 0.9831 | 0.9743 | 0.9780 | -0.0000 | -0.0000 | 0.0052 | 0.0000 | -0.0126 | -0.0120 | 1.2190 | 1.1198 | - | - | REJECT |
| NFL|class:SD17c|qnn | forward | 44 | 1.0000 | 0.9797 | 0.9795 | 0.0000 | 0.0001 | 0.0209 | 0.0000 | 10.0321 | 13.0840 | - | - | 0.0000 | 0.0000 | REJECT |
| NFL|class:SD17c|lgbm | wf_oos | 947 | 0.9831 | 0.9799 | 0.9780 | 0.0000 | 0.0009 | 0.0052 | 0.0000 | 0.6428 | 0.7207 | 1.2190 | 1.1198 | - | - | PROMOTE |
| NFL|class:SD17c|lgbm | forward | 44 | 1.0000 | 0.9825 | 0.9795 | 0.0001 | 0.0030 | 0.0209 | 0.0000 | 9.1863 | 11.4156 | - | - | 0.0000 | 0.0000 | PROMOTE |
| MLB|class:A12|cla_p1 | wf_oos | 6365 | 0.7937 | 0.8071 | 0.8047 | 0.0034 | 0.0101 | -0.0134 | 0.0000 | 8.1775 | 8.3108 | -2.1729 | -2.1426 | - | - | SHADOW |
| MLB|class:A12|cla_p1 | forward | 0 | - | - | - | - | - | - | - | - | - | - | - | - | - | SHADOW |
| NFL|class:SD17c|ensemble | wf_oos | 947 | 0.9831 | 0.9788 | 0.9780 | 0.0000 | 0.0010 | 0.0052 | 0.0000 | 1.3154 | 1.5092 | 1.2190 | 1.1198 | - | - | PROMOTE |
| NFL|class:SD17c|ensemble | forward | 44 | 1.0000 | 0.9819 | 0.9795 | 0.0001 | 0.0024 | 0.0209 | 0.0000 | 7.9878 | 10.1216 | - | - | 0.0000 | 0.0000 | PROMOTE |
| MLB|family:A|cla_p1 | wf_oos | 31825 | 0.8769 | 0.8830 | 0.8810 | 0.0018 | 0.0078 | -0.0047 | 0.0000 | 7.7675 | 7.8768 | -1.1585 | -1.1341 | - | - | SHADOW |
| MLB|family:A|cla_p1 | forward | 0 | - | - | - | - | - | - | - | - | - | - | - | - | - | SHADOW |
| NFL|class:SD21c|cla_p1 | wf_oos | 947 | 0.9926 | 0.9915 | 0.9908 | -0.0000 | -0.0011 | 0.0018 | 0.0000 | -0.6894 | -0.6866 | 0.6447 | 0.6545 | - | - | REJECT |
| NFL|class:SD21c|cla_p1 | forward | 44 | 1.0000 | 0.9937 | 0.9918 | 0.0000 | 0.0019 | 0.0083 | 0.0000 | 7.3390 | 10.1442 | - | - | 0.0000 | 0.0000 | REJECT |
| MLB|class:A13|cla_p1 | wf_oos | 6365 | 0.8522 | 0.8566 | 0.8550 | 0.0022 | 0.0083 | -0.0033 | 0.0000 | 7.0148 | 7.1486 | -0.6429 | -0.6483 | - | - | SHADOW |
| MLB|class:A13|cla_p1 | forward | 0 | - | - | - | - | - | - | - | - | - | - | - | - | - | SHADOW |
| MLB|class:A14|cla_p1 | wf_oos | 6365 | 0.8859 | 0.8882 | 0.8862 | 0.0017 | 0.0077 | -0.0002 | 0.0000 | 6.6738 | 6.6076 | -0.0607 | -0.0593 | - | - | SHADOW |
| MLB|class:A14|cla_p1 | forward | 0 | - | - | - | - | - | - | - | - | - | - | - | - | - | SHADOW |
| NFL|class:SD14c|catboost | wf_oos | 947 | 0.9673 | 0.9679 | 0.9683 | -0.0000 | -0.0011 | -0.0010 | 0.0000 | -0.3768 | -0.3745 | -0.1702 | -0.1578 | - | - | REJECT |
| NFL|class:SD14c|catboost | forward | 44 | 1.0000 | 0.9701 | 0.9684 | 0.0001 | 0.0017 | 0.0326 | 0.0000 | 6.3679 | 7.4972 | 29825499857502052.0000 | 15786248623860798.0000 | 0.0000 | 0.0000 | REJECT |
| MLB|class:A15|cla_p1 | wf_oos | 6365 | 0.9152 | 0.9225 | 0.9203 | 0.0012 | 0.0069 | -0.0055 | 0.0000 | 5.8074 | 5.8443 | -1.4623 | -1.4230 | - | - | SHADOW |
| MLB|class:A15|cla_p1 | forward | 0 | - | - | - | - | - | - | - | - | - | - | - | - | - | SHADOW |
| MLB|class:A12|catboost | wf_oos | 6365 | 0.7937 | 0.8048 | 0.8047 | 0.0042 | 0.0121 | -0.0134 | 0.0000 | 5.7459 | 5.7945 | -2.1729 | -2.1426 | - | - | SHADOW |
| MLB|class:A12|catboost | forward | 0 | - | - | - | - | - | - | - | - | - | - | - | - | - | SHADOW |
| MLB|class:A12|lgbm | wf_oos | 6365 | 0.7937 | 0.8106 | 0.8047 | 0.0038 | 0.0110 | -0.0134 | 0.0000 | 5.3865 | 5.4937 | -2.1729 | -2.1426 | - | - | SHADOW |
| MLB|class:A12|lgbm | forward | 0 | - | - | - | - | - | - | - | - | - | - | - | - | - | SHADOW |
| MLB|class:A16|cla_p1 | wf_oos | 6365 | 0.9373 | 0.9404 | 0.9386 | 0.0008 | 0.0059 | -0.0014 | 0.0000 | 5.3534 | 5.4759 | -0.4274 | -0.4092 | - | - | SHADOW |
| MLB|class:A16|cla_p1 | forward | 0 | - | - | - | - | - | - | - | - | - | - | - | - | - | SHADOW |
| MLB|family:A|catboost | wf_oos | 31825 | 0.8769 | 0.8823 | 0.8810 | 0.0022 | 0.0086 | -0.0047 | 0.0000 | 5.3063 | 5.3451 | -1.1585 | -1.1341 | - | - | SHADOW |
| MLB|family:A|catboost | forward | 0 | - | - | - | - | - | - | - | - | - | - | - | - | - | SHADOW |
| MLB|class:A12|ensemble | wf_oos | 6365 | 0.7937 | 0.8048 | 0.8047 | 0.0040 | 0.0116 | -0.0134 | 0.0000 | 5.1114 | 5.1794 | -2.1729 | -2.1426 | - | - | SHADOW |
| MLB|class:A12|ensemble | forward | 0 | - | - | - | - | - | - | - | - | - | - | - | - | - | SHADOW |
| MLB|family:A|lgbm | wf_oos | 31825 | 0.8769 | 0.8827 | 0.8810 | 0.0020 | 0.0080 | -0.0047 | 0.0000 | 5.0554 | 5.1017 | -1.1585 | -1.1341 | - | - | SHADOW |
| MLB|family:A|lgbm | forward | 0 | - | - | - | - | - | - | - | - | - | - | - | - | - | SHADOW |
| NFL|class:SD17c|catboost | wf_oos | 947 | 0.9831 | 0.9806 | 0.9780 | 0.0000 | 0.0011 | 0.0052 | 0.0000 | 0.5605 | 0.5706 | 1.2190 | 1.1198 | - | - | PROMOTE |
| NFL|class:SD17c|catboost | forward | 44 | 1.0000 | 0.9831 | 0.9795 | 0.0001 | 0.0036 | 0.0209 | 0.0000 | 5.0251 | 6.4088 | - | - | 0.0000 | 0.0000 | PROMOTE |
| MLB|class:A12|xgb | wf_oos | 6365 | 0.7937 | 0.8053 | 0.8047 | 0.0035 | 0.0100 | -0.0134 | 0.0000 | 4.9544 | 5.0978 | -2.1729 | -2.1426 | - | - | SHADOW |
| MLB|class:A12|xgb | forward | 0 | - | - | - | - | - | - | - | - | - | - | - | - | - | SHADOW |
| MLB|family:A|xgb | wf_oos | 31825 | 0.8769 | 0.8818 | 0.8810 | 0.0019 | 0.0078 | -0.0047 | 0.0000 | 4.7526 | 4.8156 | -1.1585 | -1.1341 | - | - | SHADOW |
| MLB|family:A|xgb | forward | 0 | - | - | - | - | - | - | - | - | - | - | - | - | - | SHADOW |
| MLB|family:A|ensemble | wf_oos | 31825 | 0.8769 | 0.8818 | 0.8810 | 0.0021 | 0.0084 | -0.0047 | 0.0000 | 4.7515 | 4.7873 | -1.1585 | -1.1341 | - | - | SHADOW |
| MLB|family:A|ensemble | forward | 0 | - | - | - | - | - | - | - | - | - | - | - | - | - | SHADOW |
| MLB|class:A13|catboost | wf_oos | 6365 | 0.8522 | 0.8591 | 0.8550 | 0.0025 | 0.0088 | -0.0033 | 0.0000 | 4.6108 | 4.6741 | -0.6429 | -0.6483 | - | - | SHADOW |
| MLB|class:A13|catboost | forward | 0 | - | - | - | - | - | - | - | - | - | - | - | - | - | SHADOW |
| MLB|class:A14|lgbm | wf_oos | 6365 | 0.8859 | 0.8888 | 0.8862 | 0.0019 | 0.0084 | -0.0002 | 0.0000 | 4.3241 | 4.2624 | -0.0607 | -0.0593 | - | - | SHADOW |
| MLB|class:A14|lgbm | forward | 0 | - | - | - | - | - | - | - | - | - | - | - | - | - | SHADOW |
| MLB|class:A14|catboost | wf_oos | 6365 | 0.8859 | 0.8874 | 0.8862 | 0.0020 | 0.0088 | -0.0002 | 0.0000 | 4.3031 | 4.2378 | -0.0607 | -0.0593 | - | - | SHADOW |
| MLB|class:A14|catboost | forward | 0 | - | - | - | - | - | - | - | - | - | - | - | - | - | SHADOW |
| MLB|class:A14|xgb | wf_oos | 6365 | 0.8859 | 0.8906 | 0.8862 | 0.0020 | 0.0085 | -0.0002 | 0.0000 | 4.2515 | 4.1738 | -0.0607 | -0.0593 | - | - | SHADOW |
| MLB|class:A14|xgb | forward | 0 | - | - | - | - | - | - | - | - | - | - | - | - | - | SHADOW |
| MLB|class:A13|lgbm | wf_oos | 6365 | 0.8522 | 0.8586 | 0.8550 | 0.0023 | 0.0081 | -0.0033 | 0.0000 | 4.1600 | 4.2158 | -0.6429 | -0.6483 | - | - | SHADOW |
| MLB|class:A13|lgbm | forward | 0 | - | - | - | - | - | - | - | - | - | - | - | - | - | SHADOW |
| MLB|class:A15|lgbm | wf_oos | 6365 | 0.9152 | 0.9221 | 0.9203 | 0.0012 | 0.0068 | -0.0055 | 0.0000 | 4.0975 | 4.1141 | -1.4623 | -1.4230 | - | - | SHADOW |
| MLB|class:A15|lgbm | forward | 0 | - | - | - | - | - | - | - | - | - | - | - | - | - | SHADOW |
| MLB|class:A15|xgb | wf_oos | 6365 | 0.9152 | 0.9219 | 0.9203 | 0.0013 | 0.0070 | -0.0055 | 0.0000 | 4.0048 | 4.0331 | -1.4623 | -1.4230 | - | - | SHADOW |
| MLB|class:A15|xgb | forward | 0 | - | - | - | - | - | - | - | - | - | - | - | - | - | SHADOW |
| MLB|class:A16|catboost | wf_oos | 6365 | 0.9373 | 0.9360 | 0.9386 | 0.0009 | 0.0066 | -0.0014 | 0.0000 | 3.9746 | 4.0870 | -0.4274 | -0.4092 | - | - | SHADOW |
| MLB|class:A16|catboost | forward | 0 | - | - | - | - | - | - | - | - | - | - | - | - | - | SHADOW |
| MLB|class:A14|ensemble | wf_oos | 6365 | 0.8859 | 0.8884 | 0.8862 | 0.0020 | 0.0087 | -0.0002 | 0.0000 | 4.0042 | 3.9387 | -0.0607 | -0.0593 | - | - | SHADOW |
| MLB|class:A14|ensemble | forward | 0 | - | - | - | - | - | - | - | - | - | - | - | - | - | SHADOW |
| MLB|class:A13|ensemble | wf_oos | 6365 | 0.8522 | 0.8570 | 0.8550 | 0.0024 | 0.0085 | -0.0033 | 0.0000 | 3.9025 | 3.9431 | -0.6429 | -0.6483 | - | - | SHADOW |
| MLB|class:A13|ensemble | forward | 0 | - | - | - | - | - | - | - | - | - | - | - | - | - | SHADOW |
| MLB|class:A15|catboost | wf_oos | 6365 | 0.9152 | 0.9241 | 0.9203 | 0.0012 | 0.0066 | -0.0055 | 0.0000 | 3.8420 | 3.8943 | -1.4623 | -1.4230 | - | - | SHADOW |
| MLB|class:A15|catboost | forward | 0 | - | - | - | - | - | - | - | - | - | - | - | - | - | SHADOW |
| MLB|class:A13|xgb | wf_oos | 6365 | 0.8522 | 0.8577 | 0.8550 | 0.0022 | 0.0076 | -0.0033 | 0.0000 | 3.7771 | 3.8341 | -0.6429 | -0.6483 | - | - | SHADOW |
| MLB|class:A13|xgb | forward | 0 | - | - | - | - | - | - | - | - | - | - | - | - | - | SHADOW |
| MLB|class:A15|ensemble | wf_oos | 6365 | 0.9152 | 0.9226 | 0.9203 | 0.0013 | 0.0070 | -0.0055 | 0.0000 | 3.7574 | 3.7917 | -1.4623 | -1.4230 | - | - | SHADOW |
| MLB|class:A15|ensemble | forward | 0 | - | - | - | - | - | - | - | - | - | - | - | - | - | SHADOW |
| MLB|class:A16|ensemble | wf_oos | 6365 | 0.9373 | 0.9361 | 0.9386 | 0.0009 | 0.0064 | -0.0014 | 0.0000 | 3.6250 | 3.6950 | -0.4274 | -0.4092 | - | - | SHADOW |
| MLB|class:A16|ensemble | forward | 0 | - | - | - | - | - | - | - | - | - | - | - | - | - | SHADOW |
| MLB|class:A16|lgbm | wf_oos | 6365 | 0.9373 | 0.9335 | 0.9386 | 0.0008 | 0.0058 | -0.0014 | 0.0000 | 3.5390 | 3.6087 | -0.4274 | -0.4092 | - | - | SHADOW |
| MLB|class:A16|lgbm | forward | 0 | - | - | - | - | - | - | - | - | - | - | - | - | - | SHADOW |
| MLB|class:A16|xgb | wf_oos | 6365 | 0.9373 | 0.9336 | 0.9386 | 0.0009 | 0.0061 | -0.0014 | 0.0000 | 3.4158 | 3.4666 | -0.4274 | -0.4092 | - | - | SHADOW |
| MLB|class:A16|xgb | forward | 0 | - | - | - | - | - | - | - | - | - | - | - | - | - | SHADOW |

## WS3_nhl_tail_total_no (10 candidates; top 10 by clustered t)

| candidate | split | n | hit | mean pred | mean ask | Brier d vs ask | LL d vs ask | EV/$ | EV d | t Brier (game) | t Brier (date) | t edge (game) | t edge (date) | Bonf p | BH q | decision |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| NHL_NO_over_10.5|lgbm | wf_oos | 2624 | 0.9554 | 0.9655 | 0.9561 | -0.0001 | -0.0016 | -0.0007 | 0.0000 | -0.3590 | -0.3532 | -0.1752 | -0.1712 | - | - | REJECT |
| NHL_NO_over_10.5|lgbm | forward | 545 | 0.9413 | 0.9578 | 0.9530 | 0.0000 | 0.0006 | -0.0123 | 0.0000 | 0.3254 | 0.3270 | -1.1600 | -1.3484 | 1.0000 | 0.8742 | REJECT |
| NHL_NO_over_10.5|xgb | wf_oos | 2624 | 0.9554 | 0.9539 | 0.9561 | -0.0000 | -0.0002 | -0.0007 | 0.0000 | -0.3315 | -0.3274 | -0.1752 | -0.1712 | - | - | REJECT |
| NHL_NO_over_10.5|xgb | forward | 545 | 0.9413 | 0.9412 | 0.9530 | -0.0001 | 0.0004 | -0.0123 | 0.0000 | -0.2250 | -0.2360 | -1.1600 | -1.3484 | 1.0000 | 0.9025 | REJECT |
| NHL_NO_over_10.5|ensemble | wf_oos | 2624 | 0.9554 | 0.9553 | 0.9561 | 0.0002 | 0.0019 | -0.0007 | 0.0000 | 2.0339 | 2.1289 | -0.1752 | -0.1712 | - | - | REJECT |
| NHL_NO_over_10.5|ensemble | forward | 545 | 0.9413 | 0.9551 | 0.9530 | -0.0001 | -0.0006 | -0.0123 | 0.0000 | -0.3754 | -0.4030 | -1.1600 | -1.3484 | 1.0000 | 0.8509 | REJECT |
| NHL_NO_over_9.5|lgbm | wf_oos | 2624 | 0.9276 | 0.9341 | 0.9293 | -0.0001 | -0.0013 | -0.0019 | 0.0000 | -0.7531 | -0.7928 | -0.3463 | -0.3631 | - | - | REJECT |
| NHL_NO_over_9.5|lgbm | forward | 545 | 0.9211 | 0.9280 | 0.9266 | -0.0001 | -0.0011 | -0.0060 | 0.0000 | -1.2754 | -1.3020 | -0.4777 | -0.5532 | 1.0000 | 0.4011 | REJECT |
| NHL_NO_over_9.5|ensemble | wf_oos | 2624 | 0.9276 | 0.9288 | 0.9293 | 0.0002 | 0.0013 | -0.0019 | 0.0000 | 1.0919 | 1.1308 | -0.3463 | -0.3631 | - | - | REJECT |
| NHL_NO_over_9.5|ensemble | forward | 545 | 0.9211 | 0.9280 | 0.9266 | -0.0002 | -0.0019 | -0.0060 | 0.0000 | -1.3764 | -1.3257 | -0.4777 | -0.5532 | 1.0000 | 0.3718 | REJECT |
| NHL_NO_over_9.5|catboost | wf_oos | 2624 | 0.9276 | 0.9109 | 0.9293 | -0.0002 | -0.0008 | -0.0019 | 0.0000 | -0.4703 | -0.5313 | -0.3463 | -0.3631 | - | - | REJECT |
| NHL_NO_over_9.5|catboost | forward | 545 | 0.9211 | 0.9274 | 0.9266 | -0.0003 | -0.0020 | -0.0060 | 0.0000 | -1.3822 | -1.2521 | -0.4777 | -0.5532 | 1.0000 | 0.3693 | REJECT |
| NHL_NO_over_9.5|xgb | wf_oos | 2624 | 0.9276 | 0.9341 | 0.9293 | -0.0005 | -0.0032 | -0.0019 | 0.0000 | -1.6520 | -1.7132 | -0.3463 | -0.3631 | - | - | REJECT |
| NHL_NO_over_9.5|xgb | forward | 545 | 0.9211 | 0.9065 | 0.9266 | -0.0008 | -0.0051 | -0.0060 | 0.0000 | -1.4121 | -1.5691 | -0.4777 | -0.5532 | 1.0000 | 0.2927 | REJECT |
| NHL_NO_over_9.5|qnn | wf_oos | 2624 | 0.9276 | 0.9361 | 0.9293 | 0.0000 | 0.0001 | -0.0019 | 0.0000 | 0.2633 | 0.2575 | -0.3463 | -0.3631 | - | - | REJECT |
| NHL_NO_over_9.5|qnn | forward | 545 | 0.9211 | 0.9500 | 0.9266 | -0.0009 | -0.0084 | -0.0060 | 0.0000 | -1.5901 | -1.8418 | -0.4777 | -0.5532 | 1.0000 | 0.1880 | REJECT |
| NHL_NO_over_10.5|qnn | wf_oos | 2624 | 0.9554 | 0.9550 | 0.9561 | 0.0001 | 0.0010 | -0.0007 | 0.0000 | 2.6189 | 2.5219 | -0.1752 | -0.1712 | - | - | REJECT |
| NHL_NO_over_10.5|qnn | forward | 545 | 0.9413 | 0.9676 | 0.9530 | -0.0006 | -0.0079 | -0.0123 | 0.0000 | -1.8428 | -2.1439 | -1.1600 | -1.3484 | 1.0000 | 0.1083 | REJECT |
| NHL_NO_over_10.5|catboost | wf_oos | 2624 | 0.9554 | 0.9467 | 0.9561 | -0.0001 | 0.0007 | -0.0007 | 0.0000 | -0.2944 | -0.3355 | -0.1752 | -0.1712 | - | - | REJECT |
| NHL_NO_over_10.5|catboost | forward | 545 | 0.9413 | 0.9537 | 0.9530 | -0.0003 | -0.0032 | -0.0123 | 0.0000 | -2.1065 | -2.1840 | -1.1600 | -1.3484 | 1.0000 | 0.1016 | REJECT |

## Prior player f_mean coverage (provided vs leak-free backfill)

| dataset | sport | rows | provided f_mean | backfilled | any prior mean |
|---|---|---|---|---|---|
| fs_parlay_legs | NBA | 779307 | 0.9921 | 0.0006 | 0.9927 |
| fs_parlay_legs | NCAAB | 68286 | 0.0000 | 0.0000 | 0.0000 |
| fs_parlay_legs | NFL | 82076 | 0.0000 | 0.8155 | 0.8155 |
| fs_parlay_legs | NHL | 20302 | 0.0000 | 0.7333 | 0.7333 |
| fs_parlay_forward_legs | NBA | 7280 | 0.0000 | 0.8953 | 0.8953 |
| fs_parlay_forward_legs | NCAAB | 51051 | 0.0000 | 0.0000 | 0.0000 |
| fs_parlay_forward_legs | NHL | 1483 | 0.0000 | 0.0000 | 0.0000 |

## Real-ticket reference audit

~~~json
{
 "loss_autopsy_legs_all": {
  "rows_core6_graded": 8194,
  "prot_all": {
   "n": 1185,
   "hit_rate": 0.83544,
   "mean_ask": 0.89381
  },
  "prot_NBA": {
   "n": 1145,
   "hit_rate": 0.84803,
   "mean_ask": 0.89548
  },
  "prot_NFL": {
   "n": 40,
   "hit_rate": 0.475,
   "mean_ask": 0.846
  },
  "prot_yes_ask80plus": {
   "n": 1137,
   "hit_rate": 0.84785,
   "mean_ask": 0.90002
  },
  "nonprot_yes_props_ask80plus": {
   "n": 1235,
   "hit_rate": 0.8664,
   "mean_ask": 0.88676
  },
  "no_ask80plus": {
   "n": 4737,
   "hit_rate": 0.89656,
   "mean_ask": 0.89563
  },
  "all_band_0.80-0.85": {
   "n": 884,
   "hit_rate": 0.80995,
   "mean_ask": 0.82251
  },
  "prot_band_0.80-0.85": {
   "n": 153,
   "hit_rate": 0.81699,
   "mean_ask": 0.82458
  },
  "all_band_0.85-0.90": {
   "n": 2472,
   "hit_rate": 0.87662,
   "mean_ask": 0.87216
  },
  "prot_band_0.85-0.90": {
   "n": 314,
   "hit_rate": 0.82484,
   "mean_ask": 0.87242
  },
  "all_band_0.90-0.95": {
   "n": 3215,
   "hit_rate": 0.89673,
   "mean_ask": 0.92044
  },
  "prot_band_0.90-0.95": {
   "n": 530,
   "hit_rate": 0.83962,
   "mean_ask": 0.92006
  },
  "all_band_0.95+": {
   "n": 538,
   "hit_rate": 0.95725,
   "mean_ask": 0.96424
  },
  "prot_band_0.95+": {
   "n": 140,
   "hit_rate": 0.96429,
   "mean_ask": 0.9685
  },
  "no_ask80plus_NBA": {
   "n": 2483,
   "hit_rate": 0.90375,
   "mean_ask": 0.89712
  },
  "no_ask80plus_NCAAB": {
   "n": 590,
   "hit_rate": 0.88305,
   "mean_ask": 0.8998
  },
  "no_ask80plus_NFL": {
   "n": 234,
   "hit_rate": 0.91026,
   "mean_ask": 0.89568
  },
  "no_ask80plus_NHL": {
   "n": 1430,
   "hit_rate": 0.88741,
   "mean_ask": 0.89131
  }
 },
 "real_ticket_legs_export": {
  "rows_core6_graded": 18211,
  "protected_all": {
   "n": 2314,
   "hit_rate": 0.84183,
   "mean_price": 0.90132
  },
  "protected_yes": {
   "n": 2314,
   "hit_rate": 0.84183,
   "mean_price": 0.90132
  },
  "protected_price80plus": {
   "n": 1884,
   "hit_rate": 0.85456,
   "mean_price": 0.9073
  },
  "no_price80plus": {
   "n": 7062,
   "hit_rate": 0.88573,
   "mean_price": 0.89061
  },
  "protected_NBA": {
   "n": 2000,
   "hit_rate": 0.8555,
   "mean_price": 0.90343
  },
  "protected_NFL": {
   "n": 314,
   "hit_rate": 0.75478,
   "mean_price": 0.88454
  }
 }
}
~~~

## Inputs, caveats

- legs: /root/batch02/data/freebuff_runs/fs_parlay_legs.parquet
- scored_nfl: /root/batch02/data/freebuff_runs/fs_parlay_scored_nfl.parquet
- scored_nhl: /root/batch02/data/freebuff_runs/fs_parlay_scored_nhl.parquet
- scored_ncaab: /root/batch02/data/freebuff_runs/fs_parlay_scored_ncaab.parquet
- scored_nba2324: /root/batch02/data/freebuff_runs/fs_parlay_part_nba_2023-24_scored.parquet
- forward: /root/batch02/data/freebuff_runs/fs_parlay_forward_legs.parquet
- nhl_ds: /root/batch02/data/freebuff_runs/fs_nhl_dataset.parquet
- afl_mlb: /root/batch02/data/agent37_fleet/jobs/afl1_inputs/mlb_wf_legs.parquet
- afl_ncaaf: /root/batch02/data/agent37_fleet/jobs/afl1_inputs/ncaaf_oof.parquet
- loss_legs: /root/batch02/data/loss_autopsy/legs_all.jsonl
- tickets_csv: /root/batch02/data/claude_handoff/real_ticket_legs_export.csv
- cla084_feat: /root/batch02/data/claude_architect/reports/CLA-084_scripts/feat.jsonl
- cla084_ghist: /root/batch02/data/claude_architect/reports/CLA-084_scripts/g_hist.jsonl
- cla085_nba: /root/batch02/data/claude_architect/reports/CLA-085_scripts/nba_wf_legs.jsonl
- cla085_ncaab: /root/batch02/data/claude_architect/reports/CLA-085_scripts/ncaab_wf_legs.jsonl
- cla086_nfl: /root/batch02/data/claude_architect/reports/CLA-086_scripts/nfl_wf_legs.jsonl
- cla086_mlb: /root/batch02/data/claude_architect/reports/CLA-086_scripts/mlb_wf_legs.jsonl
- caveat: *PROT-style YES floor proxy on historical legs = player-prop YES, ask >= 0.80, line <= prior player mean (same definition as Batch 01); historical legs carry no PROT ticker.
- caveat: Backfilled prior mean = strictly past-only rolling mean of the player's realised stat over the previous <=30 games (earlier dates only), used where provided f_mean is null (NFL, NHL).
- caveat: Forward holdout fs_parlay_forward_legs has NBA, NCAAB, NHL only (no NFL/MLB/NCAAF) and no f_mean/actual; NBA forward prior means come from each player's final historical state; NHL forward player_key is a Kalshi id that does not match historical player names, so NHL forward PROT-style split is unavailable (NHL forward YES floors fall in nonprot segment).
- caveat: Forward Kalshi integer 'N+' lines are converted to N-0.5 to match the historical x.5 line convention.
- caveat: NHL total uses CLA-084 official total (includes shootout decider) when available.
- caveat: CLA-084 eng/eng_x/x6 are realised in-game empty-net outcomes and are excluded as features; empty-net risk uses lagged pull_secs/en_gf/en_ga plus goalie and closeness features.
- caveat: WS3 booster extracts have no market price; baseline 'ask' is the p0 pooled as-of walk-forward probability (NHL: as-of league NO rate by closing-total bucket).
- caveat: NFL 'close < 38' filter cannot be applied: nfl_wf_legs has no closing total column; NFL TC line-relative ceiling classes are evaluated instead.
- caveat: MLB total band bk='a' is the lowest total band per CLA-086 ordering (tl <= 7); MLB has no 2026-27 forward holdout.
- caveat: NCAAB candidates are shadow-only and never promoted.
- workstream WS1: ok oos=315457 forward=31403
- workstream WS2: ok oos=838987 forward=59814
- workstream WS3: nhl_rows=6338 tail_rows=202390
