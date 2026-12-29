# Post-mortem audit — Slate 2026-12-26

Anchor slate: 2026-12-26 (Pacific). Local Python; zero LLM calls. Research only.

## Coverage

- Kalshi: 20 settled/cashed-out tickets, 862 leg occurrences; graded legs 327/862 (37.94%). Ticket results: {"lost": 20}.
- Kalshi recorded stake USD 110.57, recorded P&L USD -110.57.
- Dabble through anchor: 118 slips; {"graded": 108, "no_legs": 1, "pending": 9}. Selected scope: 9 slips.
- Unresolved Dabble slips whose games are past: 0.

## 1. Two-sided counterfactuals

Root causes are deterministic heuristic labels. Secondary evidence is retained as sub-tags in the JSONL.

| Root cause | Kalshi missed occurrences | Dabble missed occurrences | Distinct missed legs |
|---|---|---|---|
| projection_error | 0 | 0 | 0 |
| injury | 0 | 0 | 0 |
| blowout_benching | 0 | 0 | 0 |
| ref_goalie_pace | 5 | 0 | 2 |
| model_market_disagreement | 12 | 0 | 11 |
| variance | 28 | 1 | 7 |

Opposite-side analysis emitted for 46/46 (100.00%) of missed legs.

| Platform | Ticket | Missed leg | Actual | Margin | Root cause | Opposite price | Why not opposite |
|---|---|---|---|---|---|---|---|
| kalshi | D26_80_500X | Donovan Clingan: 14+ rebounds | 14.0 | -1.0 | variance | 0.250 | pregame model favored the selected side (0.825 vs 0.175 opposite); opposite side also had negative pregame expected value; signals to review: line_hook_vulnerability |
| kalshi | D26_80_500X | Danny Wolf: 1+ threes | 0.0 | -1.0 | ref_goalie_pace | 0.240 | pregame model favored the selected side (0.803 vs 0.197 opposite); opposite side also had negative pregame expected value; signals to review: line_hook_vulnerability |
| kalshi | D26_80_500X | AJ Dybantsa: 25+ points | 25.0 | -1.0 | variance | 0.280 | pregame model favored the selected side (0.835 vs 0.165 opposite); opposite side also had negative pregame expected value; signals to review: line_hook_vulnerability |
| kalshi | D26_80_500X | Naz Reid: 25+ points | 31.0 | -7.0 | model_market_disagreement | 0.210 | pregame model favored the selected side (0.852 vs 0.148 opposite); opposite side also had negative pregame expected value; no archived pregame warning signal |
| kalshi | D26_80_1000X | Donovan Clingan: 14+ rebounds | 14.0 | -1.0 | variance | 0.250 | pregame model favored the selected side (0.825 vs 0.175 opposite); opposite side also had negative pregame expected value; signals to review: line_hook_vulnerability |
| kalshi | D26_80_1000X | Danny Wolf: 1+ threes | 0.0 | -1.0 | ref_goalie_pace | 0.240 | pregame model favored the selected side (0.803 vs 0.197 opposite); opposite side also had negative pregame expected value; signals to review: line_hook_vulnerability |
| kalshi | D26_80_1000X | AJ Dybantsa: 25+ points | 25.0 | -1.0 | variance | 0.280 | pregame model favored the selected side (0.835 vs 0.165 opposite); opposite side also had negative pregame expected value; signals to review: line_hook_vulnerability |
| kalshi | D26_80_1000X | Naz Reid: 25+ points | 31.0 | -7.0 | model_market_disagreement | 0.210 | pregame model favored the selected side (0.852 vs 0.148 opposite); opposite side also had negative pregame expected value; no archived pregame warning signal |
| kalshi | D26W2_80_500X | Dyson Daniels: 12+ rebounds | 14.0 | -3.0 | variance | 0.160 | pregame model favored the selected side (0.875 vs 0.125 opposite); opposite side also had negative pregame expected value; no archived pregame warning signal |
| kalshi | D26W2_80_500X | Naz Reid: 25+ points | 31.0 | -7.0 | variance | 0.210 | pregame model favored the selected side (0.852 vs 0.148 opposite); opposite side also had negative pregame expected value; no archived pregame warning signal |
| kalshi | D26W2_80_500X | Ace Bailey: 8+ rebounds | 9.0 | -2.0 | variance | 0.160 | pregame model favored the selected side (0.898 vs 0.102 opposite); opposite side also had negative pregame expected value; no archived pregame warning signal |
| kalshi | D26W2_80_100X | Naz Reid: 25+ points | 31.0 | -7.0 | variance | 0.210 | pregame model favored the selected side (0.852 vs 0.148 opposite); opposite side also had negative pregame expected value; no archived pregame warning signal |
| kalshi | D26W2_80_100X | Ace Bailey: 8+ rebounds | 9.0 | -2.0 | variance | 0.160 | pregame model favored the selected side (0.898 vs 0.102 opposite); opposite side also had negative pregame expected value; no archived pregame warning signal |
| kalshi | D26_ELYH3Y | Nickeil Alexander-Walker: 15+ points | 12.0 | -3.0 | model_market_disagreement | 0.140 | selected side was the market favorite (0.860); opposite side was the lower-probability outcome; signals to review: protected_market, unmodeled |
| kalshi | D26_ELYH3Y | Joe Burrow: 225+ passing yards (Protected) | 117.0 | -108.0 | model_market_disagreement | 0.120 | selected side was the market favorite (0.880); opposite side was the lower-probability outcome; signals to review: protected_market, unmodeled |
| kalshi | D26_ELYH3Y | Ja'Marr Chase: 60+ receiving yards (Protected) | 30.0 | -30.0 | model_market_disagreement | 0.170 | selected side was the market favorite (0.830); opposite side was the lower-probability outcome; signals to review: protected_market, unmodeled |
| kalshi | D26_ELYH3Y | Tee Higgins: 40+ receiving yards (Protected) | 3.0 | -37.0 | model_market_disagreement | 0.150 | selected side was the market favorite (0.850); opposite side was the lower-probability outcome; signals to review: protected_market, unmodeled |
| kalshi | D26_ELYH3Y | Jonathan Taylor: 10+ receiving yards (Protected) | 3.0 | -7.0 | model_market_disagreement | 0.190 | selected side was the market favorite (0.810); opposite side was the lower-probability outcome; signals to review: protected_market, unmodeled |
| kalshi | D26_COS089_20 | Dyson Daniels: 12+ rebounds | 14.0 | -3.0 | variance | 0.160 | pregame model favored the selected side (0.875 vs 0.125 opposite); opposite side also had negative pregame expected value; no archived pregame warning signal |
| kalshi | D26_80_100X | Dyson Daniels: 12+ rebounds | 14.0 | -3.0 | variance | 0.160 | pregame model favored the selected side (0.875 vs 0.125 opposite); opposite side also had negative pregame expected value; no archived pregame warning signal |
| kalshi | D26W2_80_250X | Dyson Daniels: 12+ rebounds | 14.0 | -3.0 | variance | 0.160 | pregame model favored the selected side (0.875 vs 0.125 opposite); opposite side also had negative pregame expected value; no archived pregame warning signal |
| kalshi | D26W2B_F80_17X | Ace Bailey: 8+ rebounds | 9.0 | -2.0 | variance | 0.160 | pregame model favored the selected side (0.898 vs 0.102 opposite); opposite side also had negative pregame expected value; no archived pregame warning signal |
| kalshi | D26W2B_F80_17X | Dyson Daniels: 12+ rebounds | 14.0 | -3.0 | variance | 0.150 | pregame model favored the selected side (0.875 vs 0.125 opposite); opposite side also had negative pregame expected value; no archived pregame warning signal |
| kalshi | D26W2B_F85_15X | Ace Bailey: 8+ rebounds | 9.0 | -2.0 | variance | 0.160 | pregame model favored the selected side (0.898 vs 0.102 opposite); opposite side also had negative pregame expected value; no archived pregame warning signal |
| kalshi | D26W2B_F85_15X | Dyson Daniels: 12+ rebounds | 14.0 | -3.0 | variance | 0.150 | pregame model favored the selected side (0.875 vs 0.125 opposite); opposite side also had negative pregame expected value; no archived pregame warning signal |
| kalshi | D26W3_80_MAX | Ace Bailey: 8+ rebounds | 9.0 | -2.0 | variance | 0.160 | pregame model favored the selected side (0.898 vs 0.102 opposite); opposite side also had negative pregame expected value; no archived pregame warning signal |
| kalshi | D26W3_80_MAX | Dyson Daniels: 12+ rebounds | 14.0 | -3.0 | variance | 0.150 | pregame model favored the selected side (0.875 vs 0.125 opposite); opposite side also had negative pregame expected value; no archived pregame warning signal |
| kalshi | D26W3_85_MAX | Ace Bailey: 8+ rebounds | 9.0 | -2.0 | variance | 0.160 | pregame model favored the selected side (0.898 vs 0.102 opposite); opposite side also had negative pregame expected value; no archived pregame warning signal |
| kalshi | D26W3_85_MAX | Dyson Daniels: 12+ rebounds | 14.0 | -3.0 | variance | 0.150 | pregame model favored the selected side (0.875 vs 0.125 opposite); opposite side also had negative pregame expected value; no archived pregame warning signal |
| kalshi | blaine_manual_20261226_VKA5VBCUX | CINJBURROW9 200.0 PASSYDS | 117.0 | -83.0 | model_market_disagreement | — | entry price and model probability were not recorded; signals to review: unmodeled |
| kalshi | blaine_manual_20261226_VKA5VBCUX | CINJCHASE1 50.0 RECYDS | 30.0 | -20.0 | model_market_disagreement | — | entry price and model probability were not recorded; signals to review: unmodeled |
| kalshi | blaine_manual_20261226_VKA5VBCUX | CINMGESICKI88 15.0 RECYDS | 11.0 | -4.0 | model_market_disagreement | — | entry price and model probability were not recorded; signals to review: unmodeled |
| kalshi | blaine_manual_20261226_VKA5VBCUX | CINTHIGGINS5 40.0 RECYDS | 3.0 | -37.0 | model_market_disagreement | — | entry price and model probability were not recorded; signals to review: unmodeled |
| kalshi | D26W4_100X | Ace Bailey: 8+ rebounds | 9.0 | -2.0 | variance | 0.160 | pregame model favored the selected side (0.898 vs 0.102 opposite); opposite side also had negative pregame expected value; no archived pregame warning signal |
| kalshi | D26W4_MAX99X | Ace Bailey: 8+ rebounds | 9.0 | -2.0 | variance | 0.160 | pregame model favored the selected side (0.898 vs 0.102 opposite); opposite side also had negative pregame expected value; no archived pregame warning signal |
| kalshi | D26_COS089_25 | Ace Bailey: 8+ rebounds | 9.0 | -2.0 | variance | 0.160 | pregame model favored the selected side (0.898 vs 0.102 opposite); opposite side also had negative pregame expected value; no archived pregame warning signal |
| kalshi | D26_COS089_15 | Ace Bailey: 8+ rebounds | 9.0 | -2.0 | variance | 0.160 | pregame model favored the selected side (0.898 vs 0.102 opposite); opposite side also had negative pregame expected value; no archived pregame warning signal |
| kalshi | D26_PROT_250X | Aaron Nesmith: 2+ | 1.0 | -1.0 | ref_goalie_pace | 0.170 | pregame model favored the selected side (0.880 vs 0.120 opposite); opposite side also had negative pregame expected value; signals to review: negative_model_p_edge, protected_market, line_hook_vulnerability |
| kalshi | D26_PROT_250X | Brice Sensabaugh: 2+ | 1.0 | -1.0 | variance | 0.190 | pregame model favored the selected side (0.865 vs 0.135 opposite); opposite side also had negative pregame expected value; signals to review: negative_model_p_edge, protected_market, line_hook_vulnerability |
| kalshi | D26_PROT_500X | Aaron Nesmith: 2+ | 1.0 | -1.0 | ref_goalie_pace | 0.170 | pregame model favored the selected side (0.880 vs 0.120 opposite); opposite side also had negative pregame expected value; signals to review: negative_model_p_edge, protected_market, line_hook_vulnerability |
| kalshi | D26_PROT_500X | Brice Sensabaugh: 2+ | 1.0 | -1.0 | variance | 0.190 | pregame model favored the selected side (0.865 vs 0.135 opposite); opposite side also had negative pregame expected value; signals to review: negative_model_p_edge, protected_market, line_hook_vulnerability |
| kalshi | D26_PROT_1000X | Aaron Nesmith: 2+ | 1.0 | -1.0 | ref_goalie_pace | 0.190 | pregame model favored the selected side (0.870 vs 0.130 opposite); opposite side also had negative pregame expected value; signals to review: negative_model_p_edge, protected_market, line_hook_vulnerability |
| kalshi | D26_PROT_1000X | Brice Sensabaugh: 2+ | 1.0 | -1.0 | variance | 0.190 | pregame model favored the selected side (0.865 vs 0.135 opposite); opposite side also had negative pregame expected value; signals to review: negative_model_p_edge, protected_market, line_hook_vulnerability |
| kalshi | D26_PROT_1000X | Jalen Green: 2+ | 0.0 | -2.0 | model_market_disagreement | 0.150 | pregame model favored the selected side (0.865 vs 0.135 opposite); opposite side also had negative pregame expected value; signals to review: negative_model_p_edge, protected_market |
| kalshi | D26_PROT_1000X | Jalen Green: 2+ | 1.0 | -1.0 | variance | 0.150 | pregame model favored the selected side (0.865 vs 0.135 opposite); opposite side also had negative pregame expected value; signals to review: negative_model_p_edge, protected_market, line_hook_vulnerability |
| dabble | 2026-12-26_dabble16_0947 | Onyeka Okongwu threes less 2.5 | 3.0 | -0.5 | variance | 0.364 | pregame model favored the selected side (0.655 vs 0.345 opposite); opposite side also had negative pregame expected value; signals to review: exact_half_hook |

### Passed high-probability board legs

- Dates with archived board data: 1/1 (100.00%).
- Board legs: 1278; high probability (ask or model >= 0.80): 903; not placed: 756.
- Graded passed legs: 289/756 (38.23%); winners 251, losers 38.
- All graded passed legs: hit rate 0.869; mean ask 0.889; hypothetical profit buying one contract of each priced passed leg: USD -5.87 before fees.
- Priced passed legs with bid-ask spread <= 5 cents: 281 legs, hit rate 0.875, mean ask 0.888. Spread > 5 cents: 7 legs, hit rate 0.714, mean ask 0.940.
- Winning passed legs are selected with hindsight; the full passed cohort above is the fairer comparison.
- Explicit logged pass reasons take precedence; otherwise the reason is inferred from available fields.

| Pass reason | Winning passed legs |
|---|---|
| filtered_by_model_below_ask | 180 |
| filtered_by_rule: conflict with 80% rule | 60 |
| not_selected_lower_rank_or_capacity | 6 |
| filtered_by_rule: STALE | 5 |

| Sport / market / side | Winning passed legs |
|---|---|
| nba/3PM/no | 60 |
| nba/AST/no | 36 |
| nba/REB/no | 32 |
| nba/PTS/no | 31 |
| nba/REB/yes | 27 |
| nba/PTS/yes | 24 |
| nba/3PM/yes | 21 |
| nba/AST/yes | 20 |

| Date | Passed winner | Side | Ask | Model | Winning margin | Reason |
|---|---|---|---|---|---|---|
| 2026-12-26 | Ja Morant | yes | 0.930 | 0.861 | 25.0 | filtered_by_model_below_ask |
| 2026-12-26 | Naz Reid | yes | 0.910 | 0.818 | 21.0 | filtered_by_model_below_ask |
| 2026-12-26 | Corey Kispert | no | 0.850 | 0.906 | 19.0 | filtered_by_rule: STALE |
| 2026-12-26 | Onyeka Okongwu | yes | 0.820 | 0.720 | 19.0 | filtered_by_rule: conflict with 80% rule |
| 2026-12-26 | Alex Sarr | yes | 0.880 | 0.836 | 19.0 | filtered_by_model_below_ask |
| 2026-12-26 | Julius Randle | yes | 0.850 | 0.772 | 18.0 | filtered_by_rule: conflict with 80% rule |
| 2026-12-26 | Dyson Daniels | yes | 0.860 | 0.775 | 17.0 | filtered_by_rule: conflict with 80% rule |
| 2026-12-26 | Trey Murphy III | yes | 0.890 | 0.808 | 17.0 | filtered_by_model_below_ask |
| 2026-12-26 | Donovan Clingan | yes | 0.880 | 0.840 | 17.0 | filtered_by_model_below_ask |
| 2026-12-26 | AJ Dybantsa | yes | 0.910 | 0.838 | 15.0 | filtered_by_model_below_ask |
| 2026-12-26 | Danny Wolf | no | 0.890 | 0.829 | 14.0 | filtered_by_model_below_ask |
| 2026-12-26 | Zion Williamson | yes | 0.850 | 0.732 | 14.0 | filtered_by_rule: conflict with 80% rule |

## 2. CLV and execution

CLV is closing probability minus entry price. Distinct legs are used for aggregates.

| Platform | Benchmark | Coverage | Mean CLV | Median CLV | Positive % |
|---|---|---|---|---|---|
| kalshi | Sharp-book no-vig | 0/301 (0.00%) | — | — | — |
| kalshi | Kalshi mid | 54/301 (17.94%) | -0.0029 | -0.0025 | 38.89 |
| kalshi | Non-sharp consensus (separate) | 0/301 (0.00%) | — | — | — |
| dabble | Sharp-book no-vig | 0/85 (0.00%) | — | — | — |
| dabble | Kalshi mid | 0/85 (0.00%) | — | — | — |
| dabble | Non-sharp consensus (separate) | 0/85 (0.00%) | — | — | — |

### Kalshi CLV slices

| Dimension | Value | Legs | Sharp coverage | Sharp mean | Sharp +% | Kalshi coverage | Kalshi mean | Kalshi +% |
|---|---|---|---|---|---|---|---|---|
| sport | nba | 236 | 0/236 (0.00%) | — | — | 50/236 (21.19%) | -0.0025 | 42.0 |
| sport | nfl | 50 | 0/50 (0.00%) | — | — | 0/50 (0.00%) | — | — |
| sport | nhl | 15 | 0/15 (0.00%) | — | — | 4/15 (26.67%) | -0.0075 | 0.0 |
| market | 3PM | 28 | 0/28 (0.00%) | — | — | 3/28 (10.71%) | -0.0050 | 33.3 |
| market | AST | 35 | 0/35 (0.00%) | — | — | 4/35 (11.43%) | 0.0075 | 50.0 |
| market | BLK | 1 | 0/1 (0.00%) | — | — | 0/1 (0.00%) | — | — |
| market | PASSTDS | 2 | 0/2 (0.00%) | — | — | 0/2 (0.00%) | — | — |
| market | PASSYDS | 8 | 0/8 (0.00%) | — | — | 0/8 (0.00%) | — | — |
| market | PRA | 11 | 0/11 (0.00%) | — | — | 0/11 (0.00%) | — | — |
| market | PTS | 72 | 0/72 (0.00%) | — | — | 26/72 (36.11%) | -0.0050 | 26.9 |
| market | REB | 104 | 0/104 (0.00%) | — | — | 21/104 (20.19%) | -0.0019 | 52.4 |
| market | REC | 6 | 0/6 (0.00%) | — | — | 0/6 (0.00%) | — | — |
| market | RECYDS | 22 | 0/22 (0.00%) | — | — | 0/22 (0.00%) | — | — |
| market | RSHYDS | 11 | 0/11 (0.00%) | — | — | 0/11 (0.00%) | — | — |
| market | TD | 1 | 0/1 (0.00%) | — | — | 0/1 (0.00%) | — | — |
| side | no | 96 | 0/96 (0.00%) | — | — | 47/96 (48.96%) | -0.0016 | 42.5 |
| side | yes | 205 | 0/205 (0.00%) | — | — | 7/205 (3.41%) | -0.0114 | 14.3 |
| wave | 2026-12-26/Grok Bot executor GB-141 | 114 | 0/114 (0.00%) | — | — | 0/114 (0.00%) | — | — |
| wave | 2026-12-26/unrecorded_wave | 63 | 0/63 (0.00%) | — | — | 0/63 (0.00%) | — | — |
| wave | D26_COS089_MORNING | 42 | 0/42 (0.00%) | — | — | 21/42 (50.00%) | -0.0007 | 28.6 |
| wave | D26_WAVE2B_COS101 | 8 | 0/8 (0.00%) | — | — | 3/8 (37.50%) | 0.0083 | 66.7 |
| wave | D26_WAVE2_80_85_90 | 53 | 0/53 (0.00%) | — | — | 22/53 (41.51%) | -0.0077 | 40.9 |
| wave | D26_WAVE3_500_1000 | 17 | 0/17 (0.00%) | — | — | 7/17 (41.18%) | 0.0014 | 57.1 |
| wave | D26_WAVE4_AFTERNOON_100_1000 | 4 | 0/4 (0.00%) | — | — | 1/4 (25.00%) | -0.0050 | 0.0 |

### Dabble CLV slices

| Dimension | Value | Legs | Sharp coverage | Sharp mean | Sharp +% | Kalshi coverage | Kalshi mean | Kalshi +% |
|---|---|---|---|---|---|---|---|---|
| sport | nba | 45 | 0/45 (0.00%) | — | — | 0/45 (0.00%) | — | — |
| sport | nhl | 40 | 0/40 (0.00%) | — | — | 0/40 (0.00%) | — | — |
| market | 3PM | 12 | 0/12 (0.00%) | — | — | 0/12 (0.00%) | — | — |
| market | AST | 14 | 0/14 (0.00%) | — | — | 0/14 (0.00%) | — | — |
| market | PTS | 14 | 0/14 (0.00%) | — | — | 0/14 (0.00%) | — | — |
| market | REB | 18 | 0/18 (0.00%) | — | — | 0/18 (0.00%) | — | — |
| market | SOG | 27 | 0/27 (0.00%) | — | — | 0/27 (0.00%) | — | — |
| side | no | 47 | 0/47 (0.00%) | — | — | 0/47 (0.00%) | — | — |
| side | yes | 38 | 0/38 (0.00%) | — | — | 0/38 (0.00%) | — | — |
| wave | 2026-12-26/dabble | 85 | 0/85 (0.00%) | — | — | 0/85 (0.00%) | — | — |

### Combo fills

Computed 19/20 (95.00%) of settled combos. Median fair multiplier 105.76x; median fill multiplier 93.52x. Mean haircut 22.19%; median 13.66%; stake-weighted 22.43%; estimated dollar drag USD 21.46.

Maker identified for 4/20 (20.00%) of combos. The fill multiplier is the full winning payout divided by all-in stake, not the amount returned after settlement.

| Maker / fallback channel | Fills | Computed | Mean haircut % | Median haircut % | Stake USD | Dollar drag USD |
|---|---|---|---|---|---|---|
| unknown_maker/rfq | 15 | 15 | 14.79 | 11.87 | 74.72 | 11.03 |
| maker:c1789477 | 2 | 2 | 32.51 | 32.51 | 9.96 | 3.24 |
| maker:1768041e | 1 | 1 | 52.54 | 52.54 | 6.26 | 3.29 |
| maker:91e827a3 | 1 | 1 | 82.27 | 82.27 | 4.76 | 3.91 |
| unknown_maker/manual | 1 | 0 | — | — | 0 | 0 |

| Execution channel | Fills | Computed | Mean haircut % | Dollar drag USD |
|---|---|---|---|---|
| rfq | 19 | 19 | 22.19 | 21.46 |
| manual | 1 | 0 | — | 0 |

## 3. Rolling calibration and leakage

Distinct legs only. Each forecast is scored on the legs where that forecast exists. Positive leakage = expected hits minus actual hits.

| Window | Platform | Forecast | N | Predicted | Actual | Actual - predicted | Leakage | Brier | Log-loss | Wilson 95% |
|---|---|---|---|---|---|---|---|---|---|---|
| latest_slate | kalshi | model_p | 98 | 0.900 | 0.898 | -0.002 | 0.18 | 0.0851 | 0.2909 | 0.822-0.944 |
| latest_slate | kalshi | cal_use | 45 | 0.866 | 0.867 | 0.000 | -0.02 | 0.1110 | 0.3703 | 0.738-0.937 |
| latest_slate | kalshi | ask | 118 | 0.887 | 0.873 | -0.014 | 1.65 | 0.1047 | 0.3429 | 0.801-0.921 |
| latest_slate | dabble | model_p | 9 | 0.634 | 0.889 | 0.255 | -2.29 | 0.1710 | 0.5302 | 0.565-0.980 |
| latest_slate | dabble | cal_use | 9 | 0.603 | 0.889 | 0.286 | -2.58 | 0.1928 | 0.5752 | 0.565-0.980 |
| latest_slate | dabble | ask | 9 | 0.603 | 0.889 | 0.286 | -2.57 | 0.1912 | 0.5718 | 0.565-0.980 |
| 7d | kalshi | model_p | 1017 | 0.894 | 0.897 | 0.003 | -2.94 | 0.0908 | 0.3189 | 0.877-0.914 |
| 7d | kalshi | cal_use | 2011 | 0.882 | 0.867 | -0.015 | 31.17 | 0.1113 | 0.3730 | 0.851-0.881 |
| 7d | kalshi | ask | 2105 | 0.885 | 0.868 | -0.017 | 35.24 | 0.1103 | 0.3703 | 0.853-0.882 |
| 7d | dabble | model_p | 62 | 0.593 | 0.726 | 0.133 | -8.22 | 0.2130 | 0.6172 | 0.604-0.821 |
| 7d | dabble | cal_use | 62 | 0.553 | 0.726 | 0.173 | -10.71 | 0.2197 | 0.6312 | 0.604-0.821 |
| 7d | dabble | ask | 62 | 0.556 | 0.726 | 0.170 | -10.54 | 0.2182 | 0.6281 | 0.604-0.821 |
| 30d | kalshi | model_p | 3802 | 0.869 | 0.864 | -0.005 | 19.98 | 0.1124 | 0.3771 | 0.852-0.874 |
| 30d | kalshi | cal_use | 4245 | 0.857 | 0.852 | -0.005 | 23.07 | 0.1206 | 0.3988 | 0.841-0.862 |
| 30d | kalshi | ask | 5877 | 0.862 | 0.857 | -0.005 | 28.15 | 0.1158 | 0.3849 | 0.848-0.866 |
| 30d | dabble | model_p | 466 | 0.646 | 0.648 | 0.002 | -0.87 | 0.2281 | 0.6494 | 0.604-0.690 |
| 30d | dabble | cal_use | 514 | 0.630 | 0.650 | 0.020 | -10.30 | 0.2245 | 0.6404 | 0.608-0.690 |
| 30d | dabble | ask | 513 | 0.625 | 0.649 | 0.024 | -12.14 | 0.2234 | 0.6378 | 0.607-0.689 |
| all_time | kalshi | model_p | 5388 | 0.845 | 0.855 | 0.010 | -54.33 | 0.1184 | 0.3945 | 0.846-0.865 |
| all_time | kalshi | cal_use | 4476 | 0.855 | 0.853 | -0.002 | 10.51 | 0.1205 | 0.3987 | 0.842-0.863 |
| all_time | kalshi | ask | 7857 | 0.854 | 0.850 | -0.004 | 28.96 | 0.1185 | 0.3906 | 0.842-0.858 |
| all_time | dabble | model_p | 944 | 0.676 | 0.633 | -0.043 | 40.26 | 0.2320 | 0.6591 | 0.602-0.664 |
| all_time | dabble | cal_use | 765 | 0.689 | 0.706 | 0.017 | -12.82 | 0.1968 | 0.5748 | 0.673-0.737 |
| all_time | dabble | ask | 886 | 0.672 | 0.694 | 0.022 | -19.69 | 0.1996 | 0.5814 | 0.663-0.724 |

Flagged slices: 83. All slices and windows are stored in the calibration JSON outputs.

| Severity | Window | Platform | Dimension | Slice | N | Actual | Reference | Leakage | Flags |
|---|---|---|---|---|---|---|---|---|---|
| high | 7d | kalshi | side | yes | 1263 | 0.816 | 0.877 | 44.70 | hit_rate_significantly_below_price, cumulative_surplus_leakage |
| high | 7d | kalshi | prot_status | PROT | 806 | 0.828 | 0.885 | 37.24 | hit_rate_significantly_below_price, cumulative_surplus_leakage |
| high | 7d | kalshi | sport_market_side | nba/PTS/yes | 194 | 0.799 | 0.870 | 15.13 | hit_rate_significantly_below_price, cumulative_surplus_leakage |
| high | 7d | kalshi | market | PTS | 418 | 0.844 | 0.882 | 13.99 | hit_rate_significantly_below_price, cumulative_surplus_leakage |
| high | 7d | kalshi | price_bucket | 0.80-0.85 | 360 | 0.781 | 0.821 | 14.51 | hit_rate_significantly_below_price, cumulative_surplus_leakage |
| high | 7d | kalshi | market | SPREAD | 146 | 0.788 | 0.866 | 7.99 | hit_rate_significantly_below_price, cumulative_surplus_leakage |
| high | 7d | kalshi | sport_market_side | nba/PRA/yes | 130 | 0.762 | 0.862 | 6.77 | hit_rate_significantly_below_price, cumulative_surplus_leakage |
| high | 7d | kalshi | sport_market_side | nfl/RECYDS/yes | 72 | 0.667 | 0.818 | 6.81 | hit_rate_significantly_below_price, cumulative_surplus_leakage |
| high | 7d | kalshi | sport_market_side | nfl/PASSYDS/yes | 29 | 0.621 | 0.872 | 2.83 | hit_rate_significantly_below_price |
| high | 30d | kalshi | prot_status | PROT | 816 | 0.824 | 0.881 | 38.60 | hit_rate_significantly_below_price, cumulative_surplus_leakage |
| high | 30d | kalshi | sport_market_side | ncaab/TOTAL/yes | 235 | 0.774 | 0.844 | 16.30 | hit_rate_significantly_below_price, cumulative_surplus_leakage |
| high | 30d | kalshi | sport_market_side | nba/PTS/yes | 400 | 0.812 | 0.851 | 16.22 | hit_rate_significantly_below_price, cumulative_surplus_leakage |
| high | 30d | kalshi | sport_market_side | nba/PRA/yes | 130 | 0.762 | 0.862 | 6.77 | hit_rate_significantly_below_price, cumulative_surplus_leakage |
| high | 30d | kalshi | sport_market_side | nfl/RSHYDS/no | 55 | 0.727 | 0.831 | 5.72 | hit_rate_significantly_below_price, cumulative_surplus_leakage, model_p_brier_worse_than_market |
| high | 30d | kalshi | sport_market_side | nhl/AST/no | 100 | 0.860 | 0.913 | 4.97 | hit_rate_significantly_below_price, cumulative_surplus_leakage |
| high | latest_slate | kalshi | price_bucket | 0.85-0.90 | 20 | 0.650 | 0.871 | 4.41 | hit_rate_significantly_below_price, cumulative_surplus_leakage |
| high | all_time | kalshi | prot_status | PROT | 824 | 0.820 | 0.880 | 41.12 | hit_rate_significantly_below_price, cumulative_surplus_leakage |
| high | all_time | kalshi | sport_market_side | ncaab/TOTAL/yes | 244 | 0.770 | 0.842 | 17.60 | hit_rate_significantly_below_price, cumulative_surplus_leakage |
| high | all_time | kalshi | sport_market_side | nfl/RECYDS/yes | 229 | 0.690 | 0.791 | 10.36 | hit_rate_significantly_below_price, cumulative_surplus_leakage |
| high | all_time | kalshi | sport_market_side | nba/PRA/yes | 200 | 0.720 | 0.844 | 8.27 | hit_rate_significantly_below_price, cumulative_surplus_leakage |
| high | all_time | kalshi | sport_market_side | nhl/AST/no | 100 | 0.860 | 0.913 | 4.97 | hit_rate_significantly_below_price, cumulative_surplus_leakage |
| medium | 30d | kalshi | sport_market_side | nba/SPREAD/no | 97 | 0.845 | 0.859 | 0.86 | cal_use_brier_worse_than_market |
| medium | all_time | dabble | placement | unknown_delivered | 114 | 0.482 | 0.550 | -0.24 | model_p_brier_worse_than_market |
| medium | all_time | dabble | sport_market_side | nhl/PTS/no | 86 | 0.558 | 0.650 | 6.32 | cumulative_surplus_leakage, model_p_brier_worse_than_market |
| medium | all_time | kalshi | sport_market_side | nfl/RSHYDS/no | 74 | 0.784 | 0.859 | 5.58 | cumulative_surplus_leakage, model_p_brier_worse_than_market |
| medium | all_time | kalshi | market | RSHYDS | 172 | 0.750 | 0.837 | 5.20 | cumulative_surplus_leakage, model_p_brier_worse_than_market |
| medium | all_time | kalshi | sport_market_side | nba/SPREAD/no | 163 | 0.828 | 0.843 | 1.57 | cal_use_brier_worse_than_market |
| medium | all_time | kalshi | sport_market_side | nfl/RSHYDS/yes | 98 | 0.724 | 0.796 | -0.38 | cal_use_brier_worse_than_market |
| medium | all_time | dabble | sport_market_side | nba/REB/no | 50 | 0.600 | 0.558 | -1.24 | model_p_brier_worse_than_market |
| medium | all_time | kalshi | sport_market_side | nfl/PASSYDS/no | 39 | 0.872 | 0.881 | -0.51 | model_p_brier_worse_than_market |

Candidate fixes emitted: 55. Queue: research/loss_autopsy/feature_improvement_queue.jsonl.

| Severity | Target | Slice | Proposed fix |
|---|---|---|---|
| high | bet_placer_filter | kalshi side=yes | Paper-test a veto or a lower effective probability for this slice, while preserving ticket size and the 16-leg Dabble format. |
| high | bet_placer_filter | kalshi market=PTS | Paper-test a veto or a lower effective probability for this slice, while preserving ticket size and the 16-leg Dabble format. |
| high | bet_placer_filter | kalshi price_bucket=0.80-0.85 | Paper-test a veto or a lower effective probability for this slice, while preserving ticket size and the 16-leg Dabble format. |
| high | bet_placer_filter | kalshi sport_market_side=nfl/RECYDS/yes | Paper-test a veto or a lower effective probability for this slice, while preserving ticket size and the 16-leg Dabble format. |
| high | bet_placer_filter | kalshi sport_market_side=nfl/PASSYDS/yes | Paper-test a veto or a lower effective probability for this slice, while preserving ticket size and the 16-leg Dabble format. |
| high | bet_placer_filter | kalshi sport_market_side=ncaab/TOTAL/yes | Paper-test a veto or a lower effective probability for this slice, while preserving ticket size and the 16-leg Dabble format. |
| high | bet_placer_filter | kalshi sport_market_side=nba/PRA/yes | Paper-test a veto or a lower effective probability for this slice, while preserving ticket size and the 16-leg Dabble format. |
| high | bet_placer_filter | kalshi prot_status=PROT | Paper-test a veto or a lower effective probability for this slice, while preserving ticket size and the 16-leg Dabble format. |
| high | bet_placer_filter | kalshi price_bucket=0.85-0.90 | Paper-test a veto or a lower effective probability for this slice, while preserving ticket size and the 16-leg Dabble format. |
| high | bet_placer_filter | kalshi sport_market_side=nba/PTS/yes | Paper-test a veto or a lower effective probability for this slice, while preserving ticket size and the 16-leg Dabble format. |
| high | bet_placer_filter | kalshi sport_market_side=nhl/AST/no | Paper-test a veto or a lower effective probability for this slice, while preserving ticket size and the 16-leg Dabble format. |
| high | bet_placer_filter | kalshi market=SPREAD | Paper-test a veto or a lower effective probability for this slice, while preserving ticket size and the 16-leg Dabble format. |

## 4. Dabble coverage and hooks

| Placement | Graded | Pending | Unresolved | No legs |
|---|---|---|---|---|
| paper | 66 | 9 | 0 | 1 |
| real | 14 | 0 | 0 | 0 |
| reported_real | 18 | 0 | 0 | 0 |
| unknown_delivered | 10 | 0 | 0 | 0 |

Exact 0.5 misses: 367 of 602 Dabble missed legs (60.96%).

| Slip | Placement | Leg | Status | Reason |
|---|---|---|---|---|
| 2026-12-26_dabble16_0947 | paper | Jake Guentzel points more 0.5 | pending | game not final |
| 2026-12-26_dabble16_0947 | paper | Tage Thompson points more 0.5 | pending | game not final |
| 2026-12-26_dabble16_0947 | paper | David Pastrnak points more 0.5 | pending | game not final |
| 2026-12-26_dabble16_0947 | paper | JJ Peterka shots_on_goal more 1.5 | pending | game not final |
| 2026-12-26_dabble16_0947 | paper | Lane Hutson points more 0.5 | pending | game not final |
| 2026-12-26_dabble16_0947 | paper | Brock Faber shots_on_goal more 1.5 | pending | game not final |
| 2026-12-26_dabble16_0947 | paper | Adrian Kempe points more 0.5 | pending | game not final |
| 2026-12-26_dabble16_0947 | paper | Macklin Celebrini points less 1.5 | pending | game not final |
| 2026-12-26_dabble16_0947 | paper | Allen Graves threes more 0.5 | pending | game not final |
| 2026-12-26_dabble16_0947 | paper | Josh Giddey threes less 1.5 | pending | game not final |
| 2026-12-26_dabble16_0947 | paper | John Collins rebounds less 6.5 | pending | game not final |
| 2026-12-26_dabble16_0947 | paper | Morez Johnson Jr. assists less 2.5 | pending | game not final |
| 2026-12-26_dabble16_1029 | paper | Seth Jones shots_on_goal more 1.5 | pending | game not final |
| 2026-12-26_dabble16_1029 | paper | Anthony Cirelli shots_on_goal less 1.5 | pending | game not final |
| 2026-12-26_dabble16_1029 | paper | Josh Doan shots_on_goal less 2.5 | pending | game not final |
| 2026-12-26_dabble16_1029 | paper | Luke Evangelista shots_on_goal more 1.5 | pending | game not final |
| 2026-12-26_dabble16_1029 | paper | Taylor Hall shots_on_goal more 1.5 | pending | game not final |
| 2026-12-26_dabble16_1029 | paper | Quinn Hughes shots_on_goal more 2.5 | pending | game not final |
| 2026-12-26_dabble16_1029 | paper | Zach Werenski points more 0.5 | pending | game not final |
| 2026-12-26_dabble16_1029 | paper | Jalen Suggs assists less 6.5 | pending | game not final |
| 2026-12-26_dabble16_1029 | paper | Collin Murray-Boyles assists less 2.5 | pending | game not final |
| 2026-12-26_dabble16_1029 | paper | Caleb Martin assists more 2.5 | pending | game not final |
| 2026-12-26_dabble16_1029 | paper | Cooper Flagg rebounds more 6.5 | pending | game not final |
| 2026-12-26_dabble16_1029 | paper | Jordan Goodwin rebounds less 4.5 | pending | game not final |
| 2026-12-26_dabble16_1029 | paper | Aaron Gordon rebounds less 5.5 | pending | game not final |
| 2026-12-26_dabble16_1029 | paper | Cedric Coward rebounds less 7.5 | pending | game not final |
| 2026-12-26_dabble16_1255 | paper | Anthony Cirelli shots_on_goal less 1.5 | pending | game not final |
| 2026-12-26_dabble16_1255 | paper | Brayden Point points more 0.5 | pending | game not final |
| 2026-12-26_dabble16_1255 | paper | Steven Stamkos shots_on_goal less 2.5 | pending | game not final |
| 2026-12-26_dabble16_1255 | paper | Josh Doan shots_on_goal less 2.5 | pending | game not final |
| 2026-12-26_dabble16_1255 | paper | Luke Evangelista shots_on_goal more 1.5 | pending | game not final |
| 2026-12-26_dabble16_1255 | paper | Nico Hischier points more 0.5 | pending | game not final |
| 2026-12-26_dabble16_1255 | paper | Zach Werenski points more 0.5 | pending | game not final |
| 2026-12-26_dabble16_1255 | paper | Martin Pospisil shots_on_goal less 1.5 | pending | game not final |
| 2026-12-26_dabble16_1255 | paper | Brock Boeser points more 0.5 | pending | game not final |
| 2026-12-26_dabble16_1255 | paper | Kevin Huerter assists less 3.5 | pending | game not final |
| 2026-12-26_dabble16_1255 | paper | Caleb Martin assists more 2.5 | pending | game not final |
| 2026-12-26_dabble16_1255 | paper | Zaccharie Risacher rebounds more 3.5 | pending | game not final |
| 2026-12-26_dabble16_1255 | paper | Aaron Gordon rebounds less 5.5 | pending | game not final |
| 2026-12-26_dabble16_1255 | paper | Cedric Coward rebounds less 7.5 | pending | game not final |
| 2026-12-26_dabble16_1430_A | paper | Steven Stamkos shots_on_goal less 2.5 | pending | game not final |
| 2026-12-26_dabble16_1430_A | paper | Evan Rodrigues shots_on_goal less 1.5 | pending | game not final |
| 2026-12-26_dabble16_1430_A | paper | David Pastrnak shots_on_goal less 3.5 | pending | game not final |
| 2026-12-26_dabble16_1430_A | paper | Jack Roslovic shots_on_goal more 1.5 | pending | game not final |
| 2026-12-26_dabble16_1430_A | paper | Clayton Keller shots_on_goal less 2.5 | pending | game not final |
| 2026-12-26_dabble16_1430_A | paper | Matvei Gridin shots_on_goal less 2.5 | pending | game not final |
| 2026-12-26_dabble16_1430_A | paper | Will Smith points more 0.5 | pending | game not final |
| 2026-12-26_dabble16_1430_A | paper | Tristan da Silva rebounds less 4.5 | pending | game not final |
| 2026-12-26_dabble16_1430_A | paper | Desmond Bane assists more 2.5 | pending | game not final |
| 2026-12-26_dabble16_1430_A | paper | Kevin Huerter assists less 3.5 | pending | game not final |
| 2026-12-26_dabble16_1430_A | paper | Norman Powell points less 21.5 | pending | game not final |
| 2026-12-26_dabble16_1430_A | paper | Devin Booker rebounds less 3.5 | pending | game not final |
| 2026-12-26_dabble16_1430_A | paper | Miles Bridges assists less 2.5 | pending | game not final |
| 2026-12-26_dabble16_1430_A | paper | Kris Murray threes more 0.5 | pending | game not final |
| 2026-12-26_dabble16_1430_B | paper | Anthony Cirelli shots_on_goal less 1.5 | pending | game not final |
| 2026-12-26_dabble16_1430_B | paper | Dougie Hamilton shots_on_goal less 2.5 | pending | game not final |
| 2026-12-26_dabble16_1430_B | paper | Kyle Connor shots_on_goal less 3.5 | pending | game not final |
| 2026-12-26_dabble16_1430_B | paper | Alex Tuch shots_on_goal less 2.5 | pending | game not final |
| 2026-12-26_dabble16_1430_B | paper | Martin Pospisil shots_on_goal less 1.5 | pending | game not final |
| 2026-12-26_dabble16_1430_B | paper | Alexander Wennberg shots_on_goal less 1.5 | pending | game not final |
| 2026-12-26_dabble16_1430_B | paper | Allen Graves rebounds less 5.5 | pending | game not final |
| 2026-12-26_dabble16_1430_B | paper | Jalen Suggs assists more 5.5 | pending | game not final |
| 2026-12-26_dabble16_1430_B | paper | Immanuel Quickley assists more 5.5 | pending | game not final |
| 2026-12-26_dabble16_1430_B | paper | Ausar Thompson rebounds less 8.5 | pending | game not final |
| 2026-12-26_dabble16_1430_B | paper | Isaiah Joe assists more 2.5 | pending | game not final |
| 2026-12-26_dabble16_1430_B | paper | Zaccharie Risacher rebounds more 3.5 | pending | game not final |
| 2026-12-26_dabble16_1430_B | paper | Caleb Martin assists more 2.5 | pending | game not final |
| 2026-12-26_dabble16_1430_B | paper | Oso Ighodaro rebounds more 4.5 | pending | game not final |
| 2026-12-26_dabble16_1430_B | paper | Aaron Gordon rebounds less 5.5 | pending | game not final |
| 2026-12-26_dabble16_1430_B | paper | Cedric Coward rebounds less 7.5 | pending | game not final |
| 2026-12-26_dabble16_1430_C | paper | Gustav Forsling shots_on_goal less 1.5 | pending | game not final |
| 2026-12-26_dabble16_1430_C | paper | Brayden Point points more 0.5 | pending | game not final |
| 2026-12-26_dabble16_1430_C | paper | Ryan O'Reilly shots_on_goal more 1.5 | pending | game not final |
| 2026-12-26_dabble16_1430_C | paper | Josh Doan shots_on_goal less 2.5 | pending | game not final |
| 2026-12-26_dabble16_1430_C | paper | Nico Hischier shots_on_goal less 2.5 | pending | game not final |
| 2026-12-26_dabble16_1430_C | paper | Cole Perfetti shots_on_goal more 1.5 | pending | game not final |
| 2026-12-26_dabble16_1430_C | paper | Quinton Byfield points more 0.5 | pending | game not final |
| 2026-12-26_dabble16_1430_C | paper | Joel Farabee points more 0.5 | pending | game not final |
| 2026-12-26_dabble16_1430_C | paper | Darnell Nurse shots_on_goal less 1.5 | pending | game not final |
| 2026-12-26_dabble16_1430_C | paper | Anthony Black rebounds less 4.5 | pending | game not final |
| 2026-12-26_dabble16_1430_C | paper | Paul Reed rebounds less 6.5 | pending | game not final |
| 2026-12-26_dabble16_1430_C | paper | Khaman Maluach rebounds less 7.5 | pending | game not final |
| 2026-12-26_dabble16_1430_C | paper | Kobe Sanders threes less 1.5 | pending | game not final |
| 2026-12-26_dabble16_1430_C | paper | Jaylen Wells threes less 1.5 | pending | game not final |
| 2026-12-26_dabble16_1430_C | paper | Zach Edey rebounds more 6.5 | pending | game not final |
| 2026-12-26_dabble16_1506_A | paper | Steven Stamkos shots_on_goal less 2.5 | pending | game not final |
| 2026-12-26_dabble16_1506_A | paper | Evan Rodrigues shots_on_goal less 1.5 | pending | game not final |
| 2026-12-26_dabble16_1506_A | paper | David Pastrnak shots_on_goal less 3.5 | pending | game not final |
| 2026-12-26_dabble16_1506_A | paper | Kyle Connor shots_on_goal less 3.5 | pending | game not final |
| 2026-12-26_dabble16_1506_A | paper | Zach Werenski points more 0.5 | pending | game not final |
| 2026-12-26_dabble16_1506_A | paper | Matvei Gridin shots_on_goal less 2.5 | pending | game not final |
| 2026-12-26_dabble16_1506_A | paper | Darnell Nurse shots_on_goal less 1.5 | pending | game not final |
| 2026-12-26_dabble16_1506_A | paper | Will Smith points more 0.5 | pending | game not final |
| 2026-12-26_dabble16_1506_A | paper | Anthony Black rebounds less 4.5 | pending | game not final |
| 2026-12-26_dabble16_1506_A | paper | Paul Reed rebounds less 6.5 | pending | game not final |
| 2026-12-26_dabble16_1506_A | paper | Tre Jones assists more 4.5 | pending | game not final |
| 2026-12-26_dabble16_1506_A | paper | Isaiah Joe assists more 2.5 | pending | game not final |
| 2026-12-26_dabble16_1506_A | paper | Khaman Maluach rebounds less 7.5 | pending | game not final |
| 2026-12-26_dabble16_1506_A | paper | Kobe Sanders threes less 1.5 | pending | game not final |
| 2026-12-26_dabble16_1506_A | paper | Kris Murray threes more 0.5 | pending | game not final |
| 2026-12-26_dabble16_1506_A | paper | Zach Edey rebounds more 6.5 | pending | game not final |
| 2026-12-26_dabble16_1506_B | paper | Dougie Hamilton shots_on_goal less 2.5 | pending | game not final |
| 2026-12-26_dabble16_1506_B | paper | Jean-Gabriel Pageau shots_on_goal less 1.5 | pending | game not final |
| 2026-12-26_dabble16_1506_B | paper | Jack Roslovic shots_on_goal more 1.5 | pending | game not final |
| 2026-12-26_dabble16_1506_B | paper | Nick Suzuki shots_on_goal less 2.5 | pending | game not final |
| 2026-12-26_dabble16_1506_B | paper | Quinton Byfield points more 0.5 | pending | game not final |
| 2026-12-26_dabble16_1506_B | paper | Martin Pospisil shots_on_goal less 1.5 | pending | game not final |
| 2026-12-26_dabble16_1506_B | paper | Joel Farabee points more 0.5 | pending | game not final |
| 2026-12-26_dabble16_1506_B | paper | Alexander Wennberg shots_on_goal less 1.5 | pending | game not final |
| 2026-12-26_dabble16_1506_B | paper | Allen Graves rebounds less 5.5 | pending | game not final |
| 2026-12-26_dabble16_1506_B | paper | Desmond Bane assists more 2.5 | pending | game not final |
| 2026-12-26_dabble16_1506_B | paper | Jalen Suggs rebounds more 4.5 | pending | game not final |
| 2026-12-26_dabble16_1506_B | paper | Kevin Huerter assists less 3.5 | pending | game not final |
| 2026-12-26_dabble16_1506_B | paper | Ausar Thompson rebounds less 8.5 | pending | game not final |
| 2026-12-26_dabble16_1506_B | paper | Devin Booker rebounds less 3.5 | pending | game not final |
| 2026-12-26_dabble16_1506_B | paper | Zaccharie Risacher rebounds more 3.5 | pending | game not final |
| 2026-12-26_dabble16_1506_B | paper | Jaylen Wells threes less 1.5 | pending | game not final |
| 2026-12-26_dabble16_1506_C | paper | Ryan O'Reilly shots_on_goal more 1.5 | pending | game not final |
| 2026-12-26_dabble16_1506_C | paper | Josh Doan shots_on_goal less 2.5 | pending | game not final |
| 2026-12-26_dabble16_1506_C | paper | Nico Hischier shots_on_goal less 2.5 | pending | game not final |
| 2026-12-26_dabble16_1506_C | paper | Cole Perfetti shots_on_goal more 1.5 | pending | game not final |
| 2026-12-26_dabble16_1506_C | paper | Clayton Keller shots_on_goal less 2.5 | pending | game not final |
| 2026-12-26_dabble16_1506_C | paper | Macklin Celebrini shots_on_goal less 3.5 | pending | game not final |
| 2026-12-26_dabble16_1506_C | paper | Ja'Kobe Walter rebounds less 3.5 | pending | game not final |
| 2026-12-26_dabble16_1506_C | paper | Tristan da Silva rebounds less 4.5 | pending | game not final |
| 2026-12-26_dabble16_1506_C | paper | Immanuel Quickley assists more 5.5 | pending | game not final |
| 2026-12-26_dabble16_1506_C | paper | Miles Bridges assists less 2.5 | pending | game not final |
| 2026-12-26_dabble16_1506_C | paper | Ryan Dunn threes less 0.5 | pending | game not final |
| 2026-12-26_dabble16_1506_C | paper | Caleb Martin assists more 2.5 | pending | game not final |
| 2026-12-26_dabble16_1506_C | paper | Oso Ighodaro rebounds more 4.5 | pending | game not final |
| 2026-12-26_dabble16_1506_C | paper | Aaron Gordon rebounds less 5.5 | pending | game not final |
| 2026-12-26_dabble16_1506_C | paper | Cedric Coward rebounds less 7.5 | pending | game not final |
| 2026-12-26_dabble16_1506_C | paper | Cam Spencer assists more 6.5 | pending | game not final |

Records without legs: 2026-12-23_capture_blocker.

Real Dabble entries without a matching slip file: 4; 4 lack a recorded result. See dabble_audit.json.

## Kalshi legs still ungraded

| Ticket | Date | Pending legs |
|---|---|---|
| D26W2_80_250X | 2026-12-26 | 24 |
| D26W3_80_MAX | 2026-12-26 | 25 |
| D26_ELYH3Y | 2026-12-26 | 21 |
| blaine_manual_20261226_VKA5VBCUX | 2026-12-26 | 18 |
| D26W2B_F80_17X | 2026-12-26 | 18 |
| D26_PROT_500X | 2026-12-26 | 65 |
| D26_COS089_20 | 2026-12-26 | 11 |
| D26_80_100X | 2026-12-26 | 16 |
| D26_PROT_1000X | 2026-12-26 | 73 |
| D26W3_85_MAX | 2026-12-26 | 29 |
| D26W4_100X | 2026-12-26 | 32 |
| D26W2B_F85_15X | 2026-12-26 | 16 |
| D26W2_80_100X | 2026-12-26 | 20 |
| D26_80_1000X | 2026-12-26 | 13 |
| D26_COS089_25 | 2026-12-26 | 17 |
| D26_80_500X | 2026-12-26 | 11 |
| D26W4_MAX99X | 2026-12-26 | 32 |
| D26_COS089_15 | 2026-12-26 | 10 |
| D26_PROT_250X | 2026-12-26 | 60 |
| D26W2_80_500X | 2026-12-26 | 24 |

## Data notes

- Missing values remain missing; no prices, makers, or outcomes are imputed.
- Future board snapshot schema and automation: research/loss_autopsy/POSTMORTEM_README.md.
