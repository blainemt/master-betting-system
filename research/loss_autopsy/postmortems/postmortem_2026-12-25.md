# Post-mortem audit — Slate 2026-12-25

Anchor slate: 2026-12-25 (Pacific). Local Python; zero LLM calls. Research only.

## Coverage

- Kalshi: 30 settled/cashed-out tickets, 889 leg occurrences; graded legs 855/889 (96.18%). Ticket results: {"cashed_out": 3, "lost": 27}.
- Kalshi recorded stake USD 129.90, recorded P&L USD 419.81.
- Dabble through anchor: 109 slips; {"graded": 102, "no_legs": 1, "unresolved": 6}. Selected scope: 4 slips.
- Unresolved Dabble slips whose games are past: 6.

## 1. Two-sided counterfactuals

Root causes are deterministic heuristic labels. Secondary evidence is retained as sub-tags in the JSONL.

| Root cause | Kalshi missed occurrences | Dabble missed occurrences | Distinct missed legs |
|---|---|---|---|
| projection_error | 0 | 0 | 0 |
| injury | 31 | 0 | 12 |
| blowout_benching | 22 | 0 | 7 |
| ref_goalie_pace | 6 | 0 | 4 |
| model_market_disagreement | 6 | 8 | 11 |
| variance | 26 | 11 | 17 |

Opposite-side analysis emitted for 110/110 (100.00%) of missed legs.

| Platform | Ticket | Missed leg | Actual | Margin | Root cause | Opposite price | Why not opposite |
|---|---|---|---|---|---|---|---|
| kalshi | D25C_MAX | Davion Mitchell: 4+ assists | 2.0 | -2.0 | blowout_benching | 0.090 | pregame model favored the selected side (0.911 vs 0.089 opposite); opposite side also had negative pregame expected value; signals to review: negative_model_p_edge, negative_cal_use_edge, protected_market |
| kalshi | D25C_MAX | Paul George: 10+ points | 6.0 | -4.0 | blowout_benching | 0.080 | pregame model favored the selected side (0.904 vs 0.096 opposite); recorded probabilities indicate the opposite side had positive pregame value; signals to review: negative_model_p_edge, negative_cal_use_edge, protected_market |
| kalshi | D25C_MAX | Giannis Antetokounmpo: 8+ rebounds | 7.0 | -1.0 | blowout_benching | 0.150 | pregame model favored the selected side (0.940 vs 0.060 opposite); opposite side also had negative pregame expected value; signals to review: protected_market, line_hook_vulnerability |
| kalshi | D25A_250 | Klay Thompson: 2+ threes | 0.0 | -2.0 | blowout_benching | 0.190 | pregame model favored the selected side (0.849 vs 0.151 opposite); opposite side also had negative pregame expected value; signals to review: negative_model_p_edge, negative_cal_use_edge, protected_market |
| kalshi | D25A_250 | Davion Mitchell: 4+ assists | 2.0 | -2.0 | blowout_benching | 0.090 | pregame model favored the selected side (0.911 vs 0.089 opposite); opposite side also had negative pregame expected value; signals to review: negative_model_p_edge, negative_cal_use_edge, protected_market |
| kalshi | D25A_250 | Bennett Stirtz: 5+ points | 2.0 | -3.0 | injury | 0.250 | pregame model favored the selected side (0.843 vs 0.157 opposite); opposite side also had negative pregame expected value; signals to review: protected_market |
| kalshi | D25A_250 | Derrick Jones Jr.: 8+ rebounds | 8.0 | -1.0 | variance | 0.050 | pregame model favored the selected side (0.858 vs 0.142 opposite); recorded probabilities indicate the opposite side had positive pregame value; signals to review: negative_model_p_edge, negative_cal_use_edge, line_hook_vulnerability |
| kalshi | D25A_250 | Giannis Antetokounmpo: 8+ rebounds | 7.0 | -1.0 | blowout_benching | 0.150 | pregame model favored the selected side (0.940 vs 0.060 opposite); opposite side also had negative pregame expected value; signals to review: protected_market, line_hook_vulnerability |
| kalshi | D25A_100 | Bennett Stirtz: 1+ threes | 0.0 | -1.0 | injury | 0.250 | pregame model favored the selected side (0.857 vs 0.143 opposite); opposite side also had negative pregame expected value; signals to review: protected_market, line_hook_vulnerability |
| kalshi | D25A_100 | Kenrich Williams: 5+ points | 2.0 | -3.0 | variance | 0.240 | pregame model favored the selected side (0.871 vs 0.129 opposite); opposite side also had negative pregame expected value; signals to review: protected_market |
| kalshi | D25A_100 | Klay Thompson: 2+ threes | 0.0 | -2.0 | blowout_benching | 0.190 | pregame model favored the selected side (0.849 vs 0.151 opposite); opposite side also had negative pregame expected value; signals to review: negative_model_p_edge, negative_cal_use_edge, protected_market |
| kalshi | D25A_100 | Giannis Antetokounmpo: 8+ rebounds | 7.0 | -1.0 | blowout_benching | 0.150 | pregame model favored the selected side (0.940 vs 0.060 opposite); opposite side also had negative pregame expected value; signals to review: protected_market, line_hook_vulnerability |
| kalshi | D25A_500 | Klay Thompson: 2+ threes | 0.0 | -2.0 | blowout_benching | 0.190 | pregame model favored the selected side (0.849 vs 0.151 opposite); opposite side also had negative pregame expected value; signals to review: negative_model_p_edge, negative_cal_use_edge, protected_market |
| kalshi | D25A_500 | Bennett Stirtz: 5+ points | 2.0 | -3.0 | injury | 0.250 | pregame model favored the selected side (0.843 vs 0.157 opposite); opposite side also had negative pregame expected value; signals to review: protected_market |
| kalshi | D25A_500 | Kenrich Williams: 5+ points | 2.0 | -3.0 | variance | 0.240 | pregame model favored the selected side (0.871 vs 0.129 opposite); opposite side also had negative pregame expected value; signals to review: protected_market |
| kalshi | D25_250 | Klay Thompson: 10+ combined points, rebounds, and assists | 6.0 | -4.0 | blowout_benching | 0.140 | pregame model favored the selected side (0.881 vs 0.119 opposite); opposite side also had negative pregame expected value; signals to review: protected_market |
| kalshi | D25_250 | Giannis Antetokounmpo: 8+ rebounds | 7.0 | -1.0 | blowout_benching | 0.150 | pregame model favored the selected side (0.940 vs 0.060 opposite); opposite side also had negative pregame expected value; signals to review: protected_market, line_hook_vulnerability |
| kalshi | D25B_100 | Bennett Stirtz: 1+ threes | 0.0 | -1.0 | injury | 0.250 | pregame model favored the selected side (0.857 vs 0.143 opposite); opposite side also had negative pregame expected value; signals to review: protected_market, line_hook_vulnerability |
| kalshi | D25B_100 | Davion Mitchell: 4+ assists | 2.0 | -2.0 | blowout_benching | 0.090 | pregame model favored the selected side (0.911 vs 0.089 opposite); opposite side also had negative pregame expected value; signals to review: negative_model_p_edge, negative_cal_use_edge, protected_market |
| kalshi | D25B_100 | Klay Thompson: 10+ combined points, rebounds, and assists | 6.0 | -4.0 | blowout_benching | 0.170 | pregame model favored the selected side (0.881 vs 0.119 opposite); opposite side also had negative pregame expected value; signals to review: negative_cal_use_edge, protected_market |
| kalshi | D25B_100 | Kenrich Williams: 5+ points | 2.0 | -3.0 | variance | 0.240 | pregame model favored the selected side (0.871 vs 0.129 opposite); opposite side also had negative pregame expected value; signals to review: protected_market |
| kalshi | D25B_100 | Giannis Antetokounmpo: 8+ rebounds | 7.0 | -1.0 | blowout_benching | 0.150 | pregame model favored the selected side (0.940 vs 0.060 opposite); opposite side also had negative pregame expected value; signals to review: protected_market, line_hook_vulnerability |
| kalshi | D25B_50 | Bennett Stirtz: 1+ threes | 0.0 | -1.0 | injury | 0.250 | pregame model favored the selected side (0.857 vs 0.143 opposite); opposite side also had negative pregame expected value; signals to review: protected_market, line_hook_vulnerability |
| kalshi | D25B_50 | Klay Thompson: 10+ combined points, rebounds, and assists | 6.0 | -4.0 | blowout_benching | 0.170 | pregame model favored the selected side (0.881 vs 0.119 opposite); opposite side also had negative pregame expected value; signals to review: negative_cal_use_edge, protected_market |
| kalshi | D25B_50 | Kenrich Williams: 5+ points | 2.0 | -3.0 | variance | 0.240 | pregame model favored the selected side (0.871 vs 0.129 opposite); opposite side also had negative pregame expected value; signals to review: protected_market |
| kalshi | D25B_50 | Giannis Antetokounmpo: 8+ rebounds | 7.0 | -1.0 | blowout_benching | 0.150 | pregame model favored the selected side (0.940 vs 0.060 opposite); opposite side also had negative pregame expected value; signals to review: protected_market, line_hook_vulnerability |
| kalshi | D25_1000 | Giannis Antetokounmpo: 8+ rebounds | 7.0 | -1.0 | blowout_benching | 0.150 | pregame model favored the selected side (0.940 vs 0.060 opposite); opposite side also had negative pregame expected value; signals to review: protected_market, line_hook_vulnerability |
| kalshi | D25_500 | Giannis Antetokounmpo: 8+ rebounds | 7.0 | -1.0 | blowout_benching | 0.150 | pregame model favored the selected side (0.940 vs 0.060 opposite); opposite side also had negative pregame expected value; signals to review: protected_market, line_hook_vulnerability |
| kalshi | D25_100 | Giannis Antetokounmpo: 8+ rebounds | 7.0 | -1.0 | blowout_benching | 0.150 | pregame model favored the selected side (0.940 vs 0.060 opposite); opposite side also had negative pregame expected value; signals to review: protected_market, line_hook_vulnerability |
| kalshi | D25_50 | Giannis Antetokounmpo: 8+ rebounds | 7.0 | -1.0 | blowout_benching | 0.150 | pregame model favored the selected side (0.940 vs 0.060 opposite); opposite side also had negative pregame expected value; signals to review: protected_market, line_hook_vulnerability |
| kalshi | D25W3L_500 | Jaxon Smith-Njigba 9.0 REC | 9.0 | -1.0 | ref_goalie_pace | 0.280 | pregame model favored the selected side (0.819 vs 0.181 opposite); opposite side also had negative pregame expected value; signals to review: line_hook_vulnerability |
| kalshi | D25W3L_500 | Derrick Jones Jr. 8.0 REB | 8.0 | -1.0 | variance | 0.160 | pregame model favored the selected side (0.858 vs 0.142 opposite); opposite side also had negative pregame expected value; signals to review: line_hook_vulnerability |
| kalshi | D25W3L_500 | Bennett Stirtz 1.0 3PM | 0.0 | -1.0 | injury | 0.210 | pregame model favored the selected side (0.857 vs 0.143 opposite); opposite side also had negative pregame expected value; signals to review: line_hook_vulnerability |
| kalshi | D25W3L_500 | Jaylen Brown 4.0 REB | 3.0 | -1.0 | blowout_benching | 0.080 | pregame model favored the selected side (0.930 vs 0.070 opposite); opposite side also had negative pregame expected value; signals to review: line_hook_vulnerability, in_game_entry |
| kalshi | D25W3L_500 | Ziaire Williams 5.0 PTS | 4.0 | -1.0 | injury | 0.130 | pregame model favored the selected side (0.880 vs 0.120 opposite); opposite side also had negative pregame expected value; signals to review: line_hook_vulnerability, in_game_entry |
| kalshi | D25W3L_500 | Charles Bassey 5.0 PTS | 2.0 | -3.0 | injury | 0.280 | pregame model favored the selected side (0.866 vs 0.134 opposite); opposite side also had negative pregame expected value; no archived pregame warning signal |
| kalshi | D25W3L_500 | Kenrich Williams 1.0 3PM | 0.0 | -1.0 | variance | 0.250 | pregame model favored the selected side (0.791 vs 0.209 opposite); opposite side also had negative pregame expected value; signals to review: line_hook_vulnerability |
| kalshi | D25W3_1000 | Jaxon Smith-Njigba 9.0 REC | 9.0 | -1.0 | ref_goalie_pace | 0.280 | pregame model favored the selected side (0.819 vs 0.181 opposite); opposite side also had negative pregame expected value; signals to review: line_hook_vulnerability |
| kalshi | D25W3_1000 | Bennett Stirtz 1.0 3PM | 0.0 | -1.0 | injury | 0.210 | pregame model favored the selected side (0.857 vs 0.143 opposite); opposite side also had negative pregame expected value; signals to review: line_hook_vulnerability |
| kalshi | D25W3_1000 | Derrick Jones Jr. 8.0 REB | 8.0 | -1.0 | variance | 0.160 | pregame model favored the selected side (0.858 vs 0.142 opposite); opposite side also had negative pregame expected value; signals to review: line_hook_vulnerability |
| kalshi | D25W3_1000 | Bennett Stirtz 2.0 REB | 1.0 | -1.0 | injury | 0.350 | pregame model favored the selected side (0.693 vs 0.307 opposite); opposite side also had negative pregame expected value; signals to review: line_hook_vulnerability |
| kalshi | D25W3_1000 | Josh Allen 30.0 RSHYDS | 25.0 | -5.0 | variance | 0.170 | pregame model favored the selected side (0.840 vs 0.160 opposite); opposite side also had negative pregame expected value; signals to review: in_game_entry |
| kalshi | blaine_manual_20261225_34LI2IMEF | GSWSCURRY30 30.0 PRA | 28.0 | -2.0 | model_market_disagreement | — | entry price and model probability were not recorded; signals to review: protected_market, unmodeled |
| kalshi | blaine_manual_20261225_34LI2IMEF | OKCBSTIRTZ14 10.0 PRA | 5.0 | -5.0 | injury | — | entry price and model probability were not recorded; signals to review: protected_market, unmodeled |
| kalshi | blaine_manual_20261225_34LI2IMEF | OKCIHARTENSTEIN55 20.0 PRA | 19.0 | -1.0 | ref_goalie_pace | — | entry price and model probability were not recorded; signals to review: protected_market, unmodeled, line_hook_vulnerability |
| kalshi | blaine_manual_20261225_34LI2IMEF | PHIJBROWN7 25.0 PRA | 18.0 | -7.0 | blowout_benching | — | entry price and model probability were not recorded; signals to review: protected_market, unmodeled |
| kalshi | blaine_manual_20261225_34LI2IMEF | BUFJCOOK4 60.0 RSHYDS | 56.0 | -4.0 | model_market_disagreement | — | entry price and model probability were not recorded; signals to review: protected_market, unmodeled |
| kalshi | D25W3L_250 | Charles Bassey 5.0 PTS | 2.0 | -3.0 | injury | 0.280 | pregame model favored the selected side (0.866 vs 0.134 opposite); opposite side also had negative pregame expected value; no archived pregame warning signal |
| kalshi | D25W3L_250 | Kenrich Williams 1.0 3PM | 0.0 | -1.0 | variance | 0.250 | pregame model favored the selected side (0.791 vs 0.209 opposite); opposite side also had negative pregame expected value; signals to review: line_hook_vulnerability |
| kalshi | D25W3L_250 | Bennett Stirtz 5.0 PTS | 2.0 | -3.0 | injury | 0.230 | pregame model favored the selected side (0.843 vs 0.157 opposite); opposite side also had negative pregame expected value; no archived pregame warning signal |
| kalshi | D25W3L_250 | Kenrich Williams 5.0 PTS | 2.0 | -3.0 | variance | 0.180 | pregame model favored the selected side (0.871 vs 0.129 opposite); opposite side also had negative pregame expected value; no archived pregame warning signal |
| kalshi | D25W3L_250 | Aday Mara 2.0 AST | 0.0 | -2.0 | model_market_disagreement | 0.360 | pregame model favored the selected side (0.736 vs 0.264 opposite); opposite side also had negative pregame expected value; no archived pregame warning signal |
| kalshi | D25W3L_250 | Bennett Stirtz 10.0 PRA | 5.0 | -5.0 | injury | 0.340 | pregame model favored the selected side (0.791 vs 0.209 opposite); opposite side also had negative pregame expected value; no archived pregame warning signal |
| kalshi | D25W3L_250 | Bennett Stirtz 2.0 REB | 1.0 | -1.0 | injury | 0.350 | pregame model favored the selected side (0.693 vs 0.307 opposite); opposite side also had negative pregame expected value; signals to review: line_hook_vulnerability |
| kalshi | D25W3_500 | Bennett Stirtz 10.0 PRA | 5.0 | -5.0 | injury | 0.340 | pregame model favored the selected side (0.791 vs 0.209 opposite); opposite side also had negative pregame expected value; no archived pregame warning signal |
| kalshi | D25W3_500 | Charles Bassey 5.0 PTS | 2.0 | -3.0 | injury | 0.280 | pregame model favored the selected side (0.866 vs 0.134 opposite); opposite side also had negative pregame expected value; no archived pregame warning signal |
| kalshi | D25W3_500 | Kenrich Williams 1.0 3PM | 0.0 | -1.0 | variance | 0.250 | pregame model favored the selected side (0.791 vs 0.209 opposite); opposite side also had negative pregame expected value; signals to review: line_hook_vulnerability |
| kalshi | D25W3_500 | Bennett Stirtz 5.0 PTS | 2.0 | -3.0 | injury | 0.210 | pregame model favored the selected side (0.843 vs 0.157 opposite); opposite side also had negative pregame expected value; no archived pregame warning signal |
| kalshi | D25W3_500 | Kenrich Williams 5.0 PTS | 2.0 | -3.0 | variance | 0.180 | pregame model favored the selected side (0.871 vs 0.129 opposite); opposite side also had negative pregame expected value; no archived pregame warning signal |
| kalshi | D25W3_500 | Derrick Jones Jr. 8.0 REB | 8.0 | -1.0 | variance | 0.160 | pregame model favored the selected side (0.858 vs 0.142 opposite); opposite side also had negative pregame expected value; signals to review: line_hook_vulnerability |
| kalshi | D25W3_500 | Bennett Stirtz 2.0 REB | 1.0 | -1.0 | injury | 0.350 | pregame model favored the selected side (0.693 vs 0.307 opposite); opposite side also had negative pregame expected value; signals to review: line_hook_vulnerability |
| kalshi | D25W3_500 | Aday Mara 2.0 AST | 0.0 | -2.0 | model_market_disagreement | 0.360 | pregame model favored the selected side (0.736 vs 0.264 opposite); opposite side also had negative pregame expected value; no archived pregame warning signal |
| kalshi | D25W3_250 | Jaxon Smith-Njigba 9.0 REC | 9.0 | -1.0 | ref_goalie_pace | 0.280 | pregame model favored the selected side (0.819 vs 0.181 opposite); opposite side also had negative pregame expected value; signals to review: line_hook_vulnerability |
| kalshi | D25W3_250 | Kenrich Williams 5.0 PTS | 2.0 | -3.0 | variance | 0.180 | pregame model favored the selected side (0.871 vs 0.129 opposite); opposite side also had negative pregame expected value; no archived pregame warning signal |
| kalshi | D25W3_250 | Aday Mara 2.0 AST | 0.0 | -2.0 | model_market_disagreement | 0.360 | pregame model favored the selected side (0.736 vs 0.264 opposite); opposite side also had negative pregame expected value; no archived pregame warning signal |
| kalshi | blaine_manual_20261225_NDZJIZTZN | OKCBSTIRTZ14 5.0 PTS | 2.0 | -3.0 | injury | — | entry price and model probability were not recorded; signals to review: unmodeled |
| kalshi | D25W3_100 | Charles Bassey 5.0 PTS | 2.0 | -3.0 | injury | 0.280 | pregame model favored the selected side (0.866 vs 0.134 opposite); opposite side also had negative pregame expected value; no archived pregame warning signal |
| kalshi | D25W3_100 | Kenrich Williams 1.0 3PM | 0.0 | -1.0 | variance | 0.250 | pregame model favored the selected side (0.791 vs 0.209 opposite); opposite side also had negative pregame expected value; signals to review: line_hook_vulnerability |
| kalshi | D25W3_100 | Bennett Stirtz 5.0 PTS | 2.0 | -3.0 | injury | 0.210 | pregame model favored the selected side (0.843 vs 0.157 opposite); opposite side also had negative pregame expected value; no archived pregame warning signal |
| kalshi | D25W3_100 | Bennett Stirtz 1.0 3PM | 0.0 | -1.0 | injury | 0.210 | pregame model favored the selected side (0.857 vs 0.143 opposite); opposite side also had negative pregame expected value; signals to review: line_hook_vulnerability |
| kalshi | D25W3_100 | Bennett Stirtz 10.0 PRA | 5.0 | -5.0 | injury | 0.340 | pregame model favored the selected side (0.791 vs 0.209 opposite); opposite side also had negative pregame expected value; no archived pregame warning signal |
| kalshi | D25A_50 | Bennett Stirtz: 5+ points | 2.0 | -3.0 | injury | 0.250 | pregame model favored the selected side (0.843 vs 0.157 opposite); opposite side also had negative pregame expected value; signals to review: protected_market |
| kalshi | D25W4_50_PROT | Derrick Jones Jr.: 8+ rebounds | 8.0 | -1.0 | variance | 0.160 | pregame model favored the selected side (0.858 vs 0.142 opposite); opposite side also had negative pregame expected value; signals to review: line_hook_vulnerability |
| kalshi | D25W4_50_PROT | Kyren Williams: 5+ receptions | 5.0 | -1.0 | injury | 0.160 | pregame model favored the selected side (0.860 vs 0.140 opposite); opposite side also had negative pregame expected value; signals to review: unmodeled, line_hook_vulnerability |
| kalshi | D25W4_50_PROT | Nikola Jokić: 14+ assists | 14.0 | -1.0 | variance | 0.100 | pregame model favored the selected side (0.910 vs 0.090 opposite); opposite side also had negative pregame expected value; signals to review: unmodeled, line_hook_vulnerability |
| kalshi | D25W4_50_PROT | Emanuel Wilson: 100+ rushing yards | 113.0 | -14.0 | injury | 0.100 | pregame model favored the selected side (0.910 vs 0.090 opposite); opposite side also had negative pregame expected value; signals to review: unmodeled |
| kalshi | D25W4_50 | Derrick Jones Jr.: 8+ rebounds | 8.0 | -1.0 | variance | 0.160 | pregame model favored the selected side (0.858 vs 0.142 opposite); opposite side also had negative pregame expected value; signals to review: line_hook_vulnerability |
| kalshi | D25W4_50 | Kyren Williams: 5+ receptions | 5.0 | -1.0 | injury | 0.160 | pregame model favored the selected side (0.860 vs 0.140 opposite); opposite side also had negative pregame expected value; signals to review: unmodeled, line_hook_vulnerability |
| kalshi | D25W4_50 | Nikola Jokić: 14+ assists | 14.0 | -1.0 | variance | 0.100 | pregame model favored the selected side (0.910 vs 0.090 opposite); opposite side also had negative pregame expected value; signals to review: unmodeled, line_hook_vulnerability |
| kalshi | D25W4_50 | Emanuel Wilson: 100+ rushing yards | 113.0 | -14.0 | injury | 0.100 | pregame model favored the selected side (0.910 vs 0.090 opposite); opposite side also had negative pregame expected value; signals to review: unmodeled |
| kalshi | untracked_20261225_Y7QVJPQEZ | LARMSTAFFORD9 1.0 PASSTDS | 0.0 | -1.0 | ref_goalie_pace | — | entry price and model probability were not recorded; signals to review: protected_market, unmodeled, line_hook_vulnerability |
| kalshi | untracked_20261225_Y7QVJPQEZ | SEASDARNOLD14 175.0 PASSYDS | 173.0 | -2.0 | ref_goalie_pace | — | entry price and model probability were not recorded; signals to review: protected_market, unmodeled |
| kalshi | D25W4_35 | Derrick Jones Jr.: 8+ rebounds | 8.0 | -1.0 | variance | 0.160 | pregame model favored the selected side (0.858 vs 0.142 opposite); opposite side also had negative pregame expected value; signals to review: line_hook_vulnerability |
| kalshi | D25W4_35 | Emanuel Wilson: 90+ rushing yards | 113.0 | -24.0 | injury | 0.140 | pregame model favored the selected side (0.870 vs 0.130 opposite); opposite side also had negative pregame expected value; signals to review: unmodeled |
| kalshi | D25W4_35_PROT | Derrick Jones Jr.: 8+ rebounds | 8.0 | -1.0 | variance | 0.160 | pregame model favored the selected side (0.858 vs 0.142 opposite); opposite side also had negative pregame expected value; signals to review: line_hook_vulnerability |
| kalshi | D25W4_35_PROT | Emanuel Wilson: 90+ rushing yards | 113.0 | -24.0 | injury | 0.140 | pregame model favored the selected side (0.870 vs 0.130 opposite); opposite side also had negative pregame expected value; signals to review: unmodeled |
| kalshi | D25W4_45_PROT | Derrick Jones Jr.: 3+ steals | 3.0 | -1.0 | variance | 0.130 | pregame model favored the selected side (0.900 vs 0.100 opposite); opposite side also had negative pregame expected value; signals to review: unmodeled, line_hook_vulnerability |
| kalshi | D25W5_90PLUS | Derrick Jones Jr.: 3+ steals | 3.0 | -1.0 | variance | 0.130 | selected side was the market favorite (0.900); opposite side was the lower-probability outcome; signals to review: unmodeled, line_hook_vulnerability |
| kalshi | D25W4_45 | Derrick Jones Jr.: 3+ steals | 3.0 | -1.0 | variance | 0.130 | pregame model favored the selected side (0.900 vs 0.100 opposite); opposite side also had negative pregame expected value; signals to review: unmodeled, line_hook_vulnerability |
| kalshi | BOWL20_ML | North Carolina wins | -21.0 | — | variance | 0.280 | pregame model favored the selected side (0.725 vs 0.275 opposite); opposite side also had negative pregame expected value; signals to review: negative_model_p_edge |
| kalshi | BOWL20_SPREAD80 | Illinois wins by over 3.5 points | 21.0 | -17.5 | model_market_disagreement | 0.210 | pregame model favored the selected side (0.800 vs 0.200 opposite); opposite side also had negative pregame expected value; signals to review: unmodeled |
| dabble | 2026-12-25_dabble16_0804 | Jalen Brunson assists more 5.5 | 5.0 | -0.5 | variance | 0.441 | pregame model favored the selected side (0.576 vs 0.424 opposite); recorded probabilities indicate the opposite side had positive pregame value; signals to review: negative_cal_use_edge, exact_half_hook |
| dabble | 2026-12-25_dabble16_0804 | Mikal Bridges points_rebounds_assists more 20.5 | 11.0 | -9.5 | variance | 0.455 | pregame model favored the selected side (0.580 vs 0.420 opposite); recorded probabilities indicate the opposite side had positive pregame value; signals to review: negative_cal_use_edge |
| dabble | 2026-12-25_dabble16_0804 | Payton Pritchard points less 15.5 | 19.0 | -3.5 | model_market_disagreement | 0.469 | pregame model favored the selected side (0.589 vs 0.411 opposite); opposite side also had negative pregame expected value; no archived pregame warning signal |
| dabble | 2026-12-25_dabble16_0804 | Bennett Stirtz threes more 1.5 | 0.0 | -1.5 | model_market_disagreement | 0.455 | pregame model favored the selected side (0.614 vs 0.386 opposite); recorded probabilities indicate the opposite side had positive pregame value; signals to review: negative_cal_use_edge |
| dabble | 2026-12-25_dabble16_0804 | Jaden McDaniels rebounds more 5.5 | 5.0 | -0.5 | variance | 0.433 | pregame model favored the selected side (0.578 vs 0.422 opposite); recorded probabilities indicate the opposite side had positive pregame value; signals to review: negative_cal_use_edge, exact_half_hook |
| dabble | 2026-12-25_dabble16_0804 | Brandin Podziemski assists more 3.5 | 3.0 | -0.5 | variance | 0.455 | pregame model favored the selected side (0.572 vs 0.428 opposite); recorded probabilities indicate the opposite side had positive pregame value; signals to review: negative_cal_use_edge, exact_half_hook |
| dabble | 2026-12-25_dabble16_1056 | Austin Reaves rebounds less 4.5 | 7.0 | -2.5 | model_market_disagreement | 0.457 | pregame model favored the selected side (0.634 vs 0.366 opposite); opposite side also had negative pregame expected value; no archived pregame warning signal |
| dabble | 2026-12-25_dabble16_1056 | Ayo Dosunmu threes less 2.5 | 3.0 | -0.5 | variance | 0.403 | pregame model favored the selected side (0.683 vs 0.317 opposite); opposite side also had negative pregame expected value; signals to review: exact_half_hook |
| dabble | 2026-12-25_dabble16_1056 | Bennett Stirtz threes more 1.5 | 0.0 | -1.5 | model_market_disagreement | 0.455 | pregame model favored the selected side (0.614 vs 0.386 opposite); recorded probabilities indicate the opposite side had positive pregame value; signals to review: negative_cal_use_edge |
| dabble | 2026-12-25_dabble16_1056 | Brandin Podziemski assists more 3.5 | 3.0 | -0.5 | variance | 0.455 | pregame model favored the selected side (0.572 vs 0.428 opposite); recorded probabilities indicate the opposite side had positive pregame value; signals to review: negative_cal_use_edge, exact_half_hook |
| dabble | 2026-12-25_dabble16_alt_1131 | Ziaire Williams points_rebounds_assists more 11.5 | 6.0 | -5.5 | variance | 0.474 | pregame model favored the selected side (0.556 vs 0.444 opposite); recorded probabilities indicate the opposite side had positive pregame value; signals to review: negative_cal_use_edge |
| dabble | 2026-12-25_dabble16_alt_1131 | Jaden McDaniels rebounds more 5.5 | 5.0 | -0.5 | variance | 0.435 | pregame model favored the selected side (0.578 vs 0.422 opposite); recorded probabilities indicate the opposite side had positive pregame value; signals to review: negative_cal_use_edge, exact_half_hook |
| dabble | 2026-12-25_dabble16_main_1131 | Matisse Thybulle points less 6.5 | 13.0 | -6.5 | model_market_disagreement | 0.500 | pregame model favored the selected side (0.582 vs 0.418 opposite); opposite side also had negative pregame expected value; no archived pregame warning signal |
| dabble | 2026-12-25_dabble16_main_1131 | Rudy Gobert rebounds less 11.5 | 13.0 | -1.5 | model_market_disagreement | 0.500 | pregame model favored the selected side (0.628 vs 0.372 opposite); opposite side also had negative pregame expected value; no archived pregame warning signal |
| dabble | 2026-12-25_dabble16_main_1131 | Bennett Stirtz points more 8.5 | 2.0 | -6.5 | model_market_disagreement | 0.500 | pregame model favored the selected side (0.583 vs 0.417 opposite); recorded probabilities indicate the opposite side had positive pregame value; signals to review: negative_cal_use_edge |
| dabble | 2026-12-25_dabble16_main_1131 | Isaiah Hartenstein rebounds more 11.5 | 9.0 | -2.5 | variance | 0.500 | selected side was the market favorite (0.500); opposite side was the lower-probability outcome; recorded probabilities indicate the opposite side had positive pregame value; signals to review: negative_model_p_edge, negative_cal_use_edge |
| dabble | 2026-12-25_dabble16_main_1131 | Cameron Johnson points less 11.5 | 15.0 | -3.5 | model_market_disagreement | 0.500 | pregame model favored the selected side (0.552 vs 0.448 opposite); opposite side also had negative pregame expected value; no archived pregame warning signal |
| dabble | 2026-12-25_dabble16_main_1131 | Jamal Murray threes less 2.5 | 5.0 | -2.5 | variance | 0.578 | selected side price was 0.468; no recorded majority-probability explanation; opposite side also had negative pregame expected value; no archived pregame warning signal |
| dabble | 2026-12-25_dabble16_main_1131 | Brandin Podziemski points_rebounds_assists more 25.5 | 24.0 | -1.5 | variance | 0.500 | pregame model favored the selected side (0.524 vs 0.476 opposite); recorded probabilities indicate the opposite side had positive pregame value; signals to review: negative_cal_use_edge |

### Passed high-probability board legs

- Dates with archived board data: 1/1 (100.00%).
- Board legs: 747; high probability (ask or model >= 0.80): 542; not placed: 483.
- Graded passed legs: 468/483 (96.89%); winners 411, losers 57.
- All graded passed legs: hit rate 0.878; mean ask 0.886; hypothetical profit buying one contract of each priced passed leg: USD -3.66 before fees.
- Winning passed legs are selected with hindsight; the full passed cohort above is the fairer comparison.
- Explicit logged pass reasons take precedence; otherwise the reason is inferred from available fields.

| Pass reason | Winning passed legs |
|---|---|
| filtered_by_model_below_ask | 318 |
| filtered_by_rule: conflict with 80% rule | 35 |
| filtered_by_rule: STALE | 31 |
| not_selected_lower_rank_or_capacity | 25 |
| filtered_by_rule: STALE,UNMODELED | 2 |

| Sport / market / side | Winning passed legs |
|---|---|
| nba/3PM/no | 84 |
| nba/PTS/no | 80 |
| nba/AST/no | 61 |
| nba/REB/no | 55 |
| nba/REB/yes | 44 |
| nba/PTS/yes | 32 |
| nba/3PM/yes | 28 |
| nba/AST/yes | 27 |

| Date | Passed winner | Side | Ask | Model | Winning margin | Reason |
|---|---|---|---|---|---|---|
| 2026-12-25 | Victor Wembanyama | yes | 0.940 | 0.950 | 21.0 | not_selected_lower_rank_or_capacity |
| 2026-12-25 | Dylan Harper | no | 0.840 | 0.721 | 20.0 | filtered_by_model_below_ask |
| 2026-12-25 | Stephon Castle | no | 0.900 | 0.807 | 20.0 | filtered_by_model_below_ask |
| 2026-12-25 | Mikal Bridges | no | 0.840 | 0.756 | 19.0 | filtered_by_model_below_ask |
| 2026-12-25 | Paul George | no | 0.800 | 0.765 | 18.0 | filtered_by_model_below_ask |
| 2026-12-25 | Klay Thompson | no | 0.820 | 0.801 | 17.0 | filtered_by_model_below_ask |
| 2026-12-25 | Bennett Stirtz | no | 0.970 | 0.915 | 17.0 | filtered_by_model_below_ask |
| 2026-12-25 | Kenrich Williams | no | 0.970 | 0.896 | 17.0 | filtered_by_model_below_ask |
| 2026-12-25 | Jaylen Brown | no | 0.860 | 0.895 | 17.0 | filtered_by_rule: STALE |
| 2026-12-25 | Jalen Brunson | yes | 0.920 | 0.920 | 17.0 | not_selected_lower_rank_or_capacity |
| 2026-12-25 | OG Anunoby | no | 0.920 | 0.893 | 16.0 | filtered_by_model_below_ask |
| 2026-12-25 | Victor Wembanyama | yes | 0.740 | 0.809 | 16.0 | not_selected_lower_rank_or_capacity |

## 2. CLV and execution

CLV is closing probability minus entry price. Distinct legs are used for aggregates.

| Platform | Benchmark | Coverage | Mean CLV | Median CLV | Positive % |
|---|---|---|---|---|---|
| kalshi | Sharp-book no-vig | 6/382 (1.57%) | 0.0159 | 0.0051 | 50.00 |
| kalshi | Kalshi mid | 32/382 (8.38%) | -0.0133 | -0.0150 | 6.25 |
| kalshi | Non-sharp consensus (separate) | 32/382 (8.38%) | -0.0143 | -0.0220 | 21.88 |
| dabble | Sharp-book no-vig | 38/53 (71.70%) | -0.0096 | -0.0070 | 42.11 |
| dabble | Kalshi mid | 0/53 (0.00%) | — | — | — |
| dabble | Non-sharp consensus (separate) | 46/53 (86.79%) | -0.0038 | -0.0027 | 47.83 |

### Kalshi CLV slices

| Dimension | Value | Legs | Sharp coverage | Sharp mean | Sharp +% | Kalshi coverage | Kalshi mean | Kalshi +% |
|---|---|---|---|---|---|---|---|---|
| sport | nba | 212 | 1/212 (0.47%) | -0.0198 | 0.0 | 32/212 (15.09%) | -0.0133 | 6.2 |
| sport | ncaaf | 40 | 4/40 (10.00%) | 0.0303 | 75.0 | 0/40 (0.00%) | — | — |
| sport | nfl | 130 | 1/130 (0.77%) | -0.0056 | 0.0 | 0/130 (0.00%) | — | — |
| market | 3PM | 25 | 1/25 (4.00%) | -0.0198 | 0.0 | 5/25 (20.00%) | -0.0090 | 20.0 |
| market | AST | 20 | 0/20 (0.00%) | — | — | 2/20 (10.00%) | 0.0100 | 50.0 |
| market | MONEYLINE | 22 | 4/22 (18.18%) | 0.0303 | 75.0 | 0/22 (0.00%) | — | — |
| market | PASSCOMP | 2 | 0/2 (0.00%) | — | — | 0/2 (0.00%) | — | — |
| market | PASSTDS | 3 | 0/3 (0.00%) | — | — | 0/3 (0.00%) | — | — |
| market | PASSYDS | 14 | 0/14 (0.00%) | — | — | 0/14 (0.00%) | — | — |
| market | PRA | 39 | 0/39 (0.00%) | — | — | 0/39 (0.00%) | — | — |
| market | PTS | 33 | 0/33 (0.00%) | — | — | 9/33 (27.27%) | -0.0161 | 0.0 |
| market | REB | 63 | 0/63 (0.00%) | — | — | 16/63 (25.40%) | -0.0159 | 0.0 |
| market | REC | 25 | 0/25 (0.00%) | — | — | 0/25 (0.00%) | — | — |
| market | RECYDS | 46 | 0/46 (0.00%) | — | — | 0/46 (0.00%) | — | — |
| market | RSHYDS | 13 | 0/13 (0.00%) | — | — | 0/13 (0.00%) | — | — |
| market | SPREAD | 33 | 0/33 (0.00%) | — | — | 0/33 (0.00%) | — | — |
| market | STL | 6 | 0/6 (0.00%) | — | — | 0/6 (0.00%) | — | — |
| market | TD | 9 | 1/9 (11.11%) | -0.0056 | 0.0 | 0/9 (0.00%) | — | — |
| market | TEAMTOTAL | 18 | 0/18 (0.00%) | — | — | 0/18 (0.00%) | — | — |
| market | TOTAL | 11 | 0/11 (0.00%) | — | — | 0/11 (0.00%) | — | — |
| side | no | 178 | 1/178 (0.56%) | -0.0056 | 0.0 | 21/178 (11.80%) | -0.0138 | 9.5 |
| side | yes | 204 | 5/204 (2.45%) | 0.0203 | 60.0 | 11/204 (5.39%) | -0.0123 | 0.0 |
| wave | 2026-12-25/bet_placer | 101 | 0/101 (0.00%) | — | — | 20/101 (19.80%) | -0.0147 | 5.0 |
| wave | 2026-12-25/unrecorded_wave | 48 | 0/48 (0.00%) | — | — | 0/48 (0.00%) | — | — |
| wave | 2026-12-26/bet-placer | 40 | 4/40 (10.00%) | 0.0303 | 75.0 | 0/40 (0.00%) | — | — |
| wave | D25W3L | 59 | 1/59 (1.69%) | -0.0198 | 0.0 | 10/59 (16.95%) | -0.0130 | 0.0 |
| wave | D25W4 | 36 | 0/36 (0.00%) | — | — | 1/36 (2.78%) | -0.0050 | 0.0 |
| wave | D25W4_PROT | 76 | 1/76 (1.32%) | -0.0056 | 0.0 | 1/76 (1.32%) | 0.0050 | 100.0 |
| wave | D25W5 | 22 | 0/22 (0.00%) | — | — | 0/22 (0.00%) | — | — |

### Dabble CLV slices

| Dimension | Value | Legs | Sharp coverage | Sharp mean | Sharp +% | Kalshi coverage | Kalshi mean | Kalshi +% |
|---|---|---|---|---|---|---|---|---|
| sport | nba | 53 | 38/53 (71.70%) | -0.0096 | 42.1 | 0/53 (0.00%) | — | — |
| market | 3PM | 13 | 9/13 (69.23%) | -0.0241 | 11.1 | 0/13 (0.00%) | — | — |
| market | AST | 10 | 8/10 (80.00%) | -0.0009 | 62.5 | 0/10 (0.00%) | — | — |
| market | PRA | 9 | 3/9 (33.33%) | -0.0041 | 33.3 | 0/9 (0.00%) | — | — |
| market | PTS | 8 | 6/8 (75.00%) | -0.0031 | 50.0 | 0/8 (0.00%) | — | — |
| market | REB | 13 | 12/13 (92.31%) | -0.0090 | 50.0 | 0/13 (0.00%) | — | — |
| side | no | 25 | 21/25 (84.00%) | -0.0056 | 47.6 | 0/25 (0.00%) | — | — |
| side | yes | 28 | 17/28 (60.71%) | -0.0145 | 35.3 | 0/28 (0.00%) | — | — |
| wave | 2026-12-25/dabble | 53 | 38/53 (71.70%) | -0.0096 | 42.1 | 0/53 (0.00%) | — | — |

### Combo fills

Computed 27/30 (90.00%) of settled combos. Median fair multiplier 192.79x; median fill multiplier 93.52x. Mean haircut 40.78%; median 47.13%; stake-weighted 45.39%; estimated dollar drag USD 33.35.

Maker identified for 6/30 (20.00%) of combos. The fill multiplier is the full winning payout divided by all-in stake, not the amount returned after settlement.

| Maker / fallback channel | Fills | Computed | Mean haircut % | Median haircut % | Stake USD | Dollar drag USD |
|---|---|---|---|---|---|---|
| unknown_maker/rfq | 21 | 21 | 35.36 | 39.94 | 35.20 | 12.91 |
| maker:91e827a3 | 4 | 4 | 67.80 | 70.07 | 15.83 | 8.28 |
| unknown_maker/manual | 2 | 0 | — | — | 0 | 0 |
| maker:6105863f | 1 | 1 | 31.63 | 31.63 | 1.36 | 0.43 |
| maker:c1789477 | 1 | 1 | 55.61 | 55.61 | 21.09 | 11.73 |
| unknown_maker/untracked_api_fill | 1 | 0 | — | — | 0 | 0 |

| Execution channel | Fills | Computed | Mean haircut % | Dollar drag USD |
|---|---|---|---|---|
| rfq | 27 | 27 | 40.78 | 33.35 |
| manual | 2 | 0 | — | 0 |
| untracked_api_fill | 1 | 0 | — | 0 |

## 3. Rolling calibration and leakage

Distinct legs only. Each forecast is scored on the legs where that forecast exists. Positive leakage = expected hits minus actual hits.

| Window | Platform | Forecast | N | Predicted | Actual | Actual - predicted | Leakage | Brier | Log-loss | Wilson 95% |
|---|---|---|---|---|---|---|---|---|---|---|
| latest_slate | kalshi | model_p | 280 | 0.872 | 0.900 | 0.028 | -7.98 | 0.0901 | 0.3208 | 0.859-0.930 |
| latest_slate | kalshi | cal_use | 277 | 0.871 | 0.903 | 0.032 | -8.84 | 0.0888 | 0.3195 | 0.862-0.932 |
| latest_slate | kalshi | ask | 298 | 0.866 | 0.906 | 0.040 | -11.97 | 0.0853 | 0.3102 | 0.868-0.934 |
| latest_slate | dabble | model_p | 53 | 0.586 | 0.698 | 0.112 | -5.92 | 0.2201 | 0.6320 | 0.565-0.805 |
| latest_slate | dabble | cal_use | 53 | 0.545 | 0.698 | 0.153 | -8.13 | 0.2243 | 0.6407 | 0.565-0.805 |
| latest_slate | dabble | ask | 53 | 0.548 | 0.698 | 0.150 | -7.97 | 0.2227 | 0.6377 | 0.565-0.805 |
| 7d | kalshi | model_p | 919 | 0.893 | 0.897 | 0.003 | -3.11 | 0.0914 | 0.3219 | 0.875-0.915 |
| 7d | kalshi | cal_use | 1966 | 0.883 | 0.867 | -0.016 | 31.19 | 0.1113 | 0.3731 | 0.851-0.881 |
| 7d | kalshi | ask | 1987 | 0.885 | 0.868 | -0.017 | 33.59 | 0.1107 | 0.3720 | 0.852-0.882 |
| 7d | dabble | model_p | 53 | 0.586 | 0.698 | 0.112 | -5.92 | 0.2201 | 0.6320 | 0.565-0.805 |
| 7d | dabble | cal_use | 53 | 0.545 | 0.698 | 0.153 | -8.13 | 0.2243 | 0.6407 | 0.565-0.805 |
| 7d | dabble | ask | 53 | 0.548 | 0.698 | 0.150 | -7.97 | 0.2227 | 0.6377 | 0.565-0.805 |
| 30d | kalshi | model_p | 3710 | 0.868 | 0.862 | -0.006 | 22.99 | 0.1137 | 0.3809 | 0.850-0.872 |
| 30d | kalshi | cal_use | 4200 | 0.857 | 0.852 | -0.005 | 23.09 | 0.1207 | 0.3991 | 0.841-0.862 |
| 30d | kalshi | ask | 5765 | 0.861 | 0.856 | -0.005 | 28.91 | 0.1162 | 0.3862 | 0.847-0.865 |
| 30d | dabble | model_p | 462 | 0.646 | 0.643 | -0.003 | 1.39 | 0.2292 | 0.6516 | 0.598-0.685 |
| 30d | dabble | cal_use | 520 | 0.628 | 0.648 | 0.021 | -10.70 | 0.2253 | 0.6420 | 0.606-0.688 |
| 30d | dabble | ask | 519 | 0.623 | 0.647 | 0.024 | -12.54 | 0.2242 | 0.6395 | 0.605-0.687 |
| all_time | kalshi | model_p | 5290 | 0.844 | 0.855 | 0.010 | -54.51 | 0.1190 | 0.3964 | 0.845-0.864 |
| all_time | kalshi | cal_use | 4431 | 0.855 | 0.853 | -0.002 | 10.53 | 0.1206 | 0.3990 | 0.842-0.863 |
| all_time | kalshi | ask | 7739 | 0.854 | 0.850 | -0.004 | 27.31 | 0.1187 | 0.3914 | 0.842-0.858 |
| all_time | dabble | model_p | 935 | 0.677 | 0.631 | -0.046 | 42.55 | 0.2326 | 0.6604 | 0.600-0.661 |
| all_time | dabble | cal_use | 756 | 0.690 | 0.704 | 0.014 | -10.25 | 0.1968 | 0.5747 | 0.670-0.735 |
| all_time | dabble | ask | 877 | 0.673 | 0.692 | 0.020 | -17.12 | 0.1996 | 0.5815 | 0.661-0.722 |

Flagged slices: 80. All slices and windows are in research/loss_autopsy/postmortems/calibration_2026-12-25.json.

| Severity | Window | Platform | Dimension | Slice | N | Actual | Reference | Leakage | Flags |
|---|---|---|---|---|---|---|---|---|---|
| high | 7d | kalshi | side | yes | 1215 | 0.807 | 0.873 | 42.47 | hit_rate_significantly_below_price, cumulative_surplus_leakage |
| high | 7d | kalshi | prot_status | PROT | 733 | 0.823 | 0.881 | 34.27 | hit_rate_significantly_below_price, cumulative_surplus_leakage |
| high | 7d | kalshi | sport_market_side | nba/PTS/yes | 178 | 0.787 | 0.868 | 15.88 | hit_rate_significantly_below_price, cumulative_surplus_leakage |
| high | 7d | kalshi | price_bucket | 0.80-0.85 | 339 | 0.776 | 0.821 | 15.30 | hit_rate_significantly_below_price, cumulative_surplus_leakage |
| high | 7d | kalshi | market | PTS | 411 | 0.844 | 0.884 | 15.33 | hit_rate_significantly_below_price, cumulative_surplus_leakage |
| high | 7d | kalshi | market | SPREAD | 146 | 0.788 | 0.866 | 7.99 | hit_rate_significantly_below_price, cumulative_surplus_leakage |
| high | 7d | kalshi | sport_market_side | nba/PRA/yes | 123 | 0.748 | 0.862 | 7.76 | hit_rate_significantly_below_price, cumulative_surplus_leakage |
| high | 7d | kalshi | sport_market_side | nfl/RECYDS/yes | 82 | 0.695 | 0.807 | 4.60 | hit_rate_significantly_below_price, cumulative_surplus_leakage |
| high | 30d | kalshi | prot_status | PROT | 743 | 0.818 | 0.877 | 35.63 | hit_rate_significantly_below_price, cumulative_surplus_leakage |
| high | 30d | kalshi | sport_market_side | ncaab/TOTAL/yes | 235 | 0.774 | 0.844 | 16.30 | hit_rate_significantly_below_price, cumulative_surplus_leakage |
| high | 30d | kalshi | sport_market_side | nba/PTS/yes | 384 | 0.807 | 0.849 | 16.97 | hit_rate_significantly_below_price, cumulative_surplus_leakage |
| high | 30d | kalshi | sport_market_side | nba/PRA/yes | 123 | 0.748 | 0.862 | 7.76 | hit_rate_significantly_below_price, cumulative_surplus_leakage |
| high | 30d | kalshi | sport_market_side | nfl/RSHYDS/no | 55 | 0.727 | 0.831 | 5.72 | hit_rate_significantly_below_price, cumulative_surplus_leakage, model_p_brier_worse_than_market |
| high | 30d | kalshi | sport_market_side | nhl/AST/no | 100 | 0.860 | 0.913 | 4.97 | hit_rate_significantly_below_price, cumulative_surplus_leakage |
| high | latest_slate | kalshi | sport_market_side | nba/PTS/yes | 20 | 0.650 | 0.856 | 4.26 | hit_rate_significantly_below_price, cumulative_surplus_leakage, model_p_brier_worse_than_market, cal_use_brier_worse_than_market |
| high | all_time | kalshi | prot_status | PROT | 751 | 0.815 | 0.876 | 38.15 | hit_rate_significantly_below_price, cumulative_surplus_leakage |
| high | all_time | kalshi | sport_market_side | ncaab/TOTAL/yes | 244 | 0.770 | 0.842 | 17.60 | hit_rate_significantly_below_price, cumulative_surplus_leakage |
| high | all_time | kalshi | sport_market_side | nba/PRA/yes | 193 | 0.710 | 0.842 | 9.26 | hit_rate_significantly_below_price, cumulative_surplus_leakage |
| high | all_time | kalshi | sport_market_side | nhl/AST/no | 100 | 0.860 | 0.913 | 4.97 | hit_rate_significantly_below_price, cumulative_surplus_leakage |
| medium | 30d | kalshi | sport_market_side | nba/SPREAD/no | 97 | 0.845 | 0.859 | 0.86 | cal_use_brier_worse_than_market |
| medium | all_time | dabble | placement | unknown_delivered | 114 | 0.482 | 0.550 | -0.24 | model_p_brier_worse_than_market |
| medium | all_time | dabble | sport_market_side | nhl/PTS/no | 86 | 0.558 | 0.650 | 6.32 | cumulative_surplus_leakage, model_p_brier_worse_than_market |
| medium | all_time | kalshi | sport_market_side | nfl/RSHYDS/no | 74 | 0.784 | 0.859 | 5.58 | cumulative_surplus_leakage, model_p_brier_worse_than_market |
| medium | all_time | kalshi | market | RSHYDS | 167 | 0.743 | 0.835 | 5.48 | cumulative_surplus_leakage, model_p_brier_worse_than_market |
| medium | all_time | kalshi | sport_market_side | nba/SPREAD/no | 163 | 0.828 | 0.843 | 1.57 | cal_use_brier_worse_than_market |
| medium | all_time | kalshi | sport_market_side | nfl/RSHYDS/yes | 93 | 0.710 | 0.787 | -0.10 | cal_use_brier_worse_than_market |
| medium | all_time | dabble | sport_market_side | nba/REB/no | 50 | 0.600 | 0.558 | -1.24 | model_p_brier_worse_than_market |
| medium | all_time | kalshi | sport_market_side | nfl/PASSYDS/no | 39 | 0.872 | 0.881 | -0.51 | model_p_brier_worse_than_market |
| medium | all_time | kalshi | sport_market_side | nfl/TEAMTOTAL/yes | 22 | 0.864 | 0.786 | -1.50 | model_p_brier_worse_than_market |
| medium | all_time | kalshi | sport_market_side | nfl/RECYDS/no | 229 | 0.865 | 0.844 | -4.30 | model_p_brier_worse_than_market |

Candidate fixes emitted: 56. Queue: research/loss_autopsy/feature_improvement_queue.jsonl.

| Severity | Target | Slice | Proposed fix |
|---|---|---|---|
| high | bet_placer_filter | kalshi prot_status=PROT | Paper-test a veto or a lower effective probability for this slice, while preserving ticket size and the 16-leg Dabble format. |
| high | bet_placer_filter | kalshi price_bucket=0.80-0.85 | Paper-test a veto or a lower effective probability for this slice, while preserving ticket size and the 16-leg Dabble format. |
| high | bet_placer_filter | kalshi market=PTS | Paper-test a veto or a lower effective probability for this slice, while preserving ticket size and the 16-leg Dabble format. |
| high | bet_placer_filter | kalshi sport_market_side=nba/PTS/yes | Paper-test a veto or a lower effective probability for this slice, while preserving ticket size and the 16-leg Dabble format. |
| high | bet_placer_filter | kalshi market=SPREAD | Paper-test a veto or a lower effective probability for this slice, while preserving ticket size and the 16-leg Dabble format. |
| high | bet_placer_filter | kalshi sport_market_side=ncaab/TOTAL/yes | Paper-test a veto or a lower effective probability for this slice, while preserving ticket size and the 16-leg Dabble format. |
| high | bet_placer_filter | kalshi sport_market_side=nhl/AST/no | Paper-test a veto or a lower effective probability for this slice, while preserving ticket size and the 16-leg Dabble format. |
| high | bet_placer_filter | kalshi sport_market_side=nba/PRA/yes | Paper-test a veto or a lower effective probability for this slice, while preserving ticket size and the 16-leg Dabble format. |
| high | bet_placer_filter | kalshi sport_market_side=nfl/RECYDS/yes | Paper-test a veto or a lower effective probability for this slice, while preserving ticket size and the 16-leg Dabble format. |
| high | bet_placer_filter | kalshi side=yes | Paper-test a veto or a lower effective probability for this slice, while preserving ticket size and the 16-leg Dabble format. |
| high | bet_placer_filter | kalshi sport_market_side=nfl/RSHYDS/no | Paper-test a veto or a lower effective probability for this slice, while preserving ticket size and the 16-leg Dabble format. |
| medium | execution_rfq | kalshi maker=unknown_maker/rfq | Paper-test requesting additional RFQ quotes or rejecting fills below 85% of the leg-ask fair multiplier for this maker/channel. |

## 4. Dabble coverage and hooks

| Placement | Graded | Pending | Unresolved | No legs |
|---|---|---|---|---|
| paper | 61 | 0 | 5 | 1 |
| real | 14 | 0 | 0 | 0 |
| reported_real | 17 | 0 | 1 | 0 |
| unknown_delivered | 10 | 0 | 0 | 0 |

Exact 0.5 misses: 366 of 601 Dabble missed legs (60.90%).

| Slip | Placement | Leg | Status | Reason |
|---|---|---|---|---|
| 2026-10-29_slip2 | reported_real | Dejounte Murray threes less 1.5 | unresolved | player absent from final box score |
| 2026-11-11_dabble16_model_0850 | paper | Ajay Mitchell threes less 1.5 | unresolved | player absent from final box score |
| 2026-11-11_dabble16_model_1100 | paper | Ajay Mitchell threes less 1.5 | unresolved | player absent from final box score |
| 2026-11-26_allsport16_spec_1103 | paper | Kari Ashley receptions less 4.5 | unresolved | player absent from final box score |
| 2026-11-30_dabble16_1058 | paper | Dylan Harper threes more 0.5 | unresolved | player absent from final box score |
| 2026-11-30_dabble16_1058 | paper | Herbert Jones threes less 1.5 | unresolved | player absent from final box score |
| 2026-12-11_dabble16_1059 | paper | Quinton Byfield points more 0.5 | unresolved | player absent from final box score |

Records without legs: 2026-12-23_capture_blocker.

Real Dabble entries without a matching slip file: 4; 4 lack a recorded result. See dabble_audit.json.

## Kalshi legs still ungraded

| Ticket | Date | Pending legs |
|---|---|---|
| BOWL20_SPREAD80 | 2026-12-25 | 17 |
| BOWL20_ML | 2026-12-25 | 17 |

## Data notes

- Missing values remain missing; no prices, makers, or outcomes are imputed.
- Future board snapshot schema and automation: research/loss_autopsy/POSTMORTEM_README.md.

Warnings:
- data/odds_api_historical/game_snapshots/sport=nba/snap_20261225T170536Z.parquet: ArrowInvalid
- data/odds_api_historical/game_snapshots/sport=nba/snap_20261225T192536Z.parquet: ArrowInvalid
- data/odds_api_historical/game_snapshots/sport=nba/snap_20261225T215536Z.parquet: ArrowInvalid
- data/odds_api_historical/game_snapshots/sport=nba/snap_20261226T005536Z.parquet: ArrowInvalid
- data/odds_api_historical/game_snapshots/sport=nba/snap_20261226T034036Z.parquet: ArrowInvalid
- data/odds_api_historical/game_snapshots/sport=ncaaf/snap_20261226T185536Z.parquet: ArrowInvalid
- data/odds_api_historical/game_snapshots/sport=nfl/snap_20261225T212536Z.parquet: ArrowInvalid
- data/odds_api_historical/game_snapshots/sport=nfl/snap_20261226T011036Z.parquet: ArrowInvalid
