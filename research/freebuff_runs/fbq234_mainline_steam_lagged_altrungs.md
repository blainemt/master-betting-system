# FBQ-234 - Main-line opening-to-closing steam (CLV) as a leading indicator for lagged alt-rung mispricing

**Verdict: NO EDGE** (EDGE=False, DEPLOYABLE FIX=False)

Pillar `environments_regimes`; parents FBQ-209, FBQ-200.

## Hypothesis

Large main-line player-prop steam (`close_main - open_main`) and game-total/spread steam predict systematic OOS
hit-rate residuals and positive post-fee ROI on lagged alt rungs in `fs_nba_base.parquet` / `fs_nfl_dataset.parquet`.

## Data and method

- `data/odds_hist.db` opened strictly read-only via `file:/workspace/master-betting/data/odds_hist.db?mode=ro`. NBA `prop_lines` markets: player_points, player_rebounds, player_assists, player_threes.
- **Game spread/total steam is not estimable:** `odds_hist.db` `prop_lines` contains player-prop markets only (no game spread/total rows), so `delta_game_total` and `delta_game_spread` do not exist in the allowed source.
- Multi-snapshot paired books: open = earliest snapshot, close = latest snapshot (paired only when span >= 30 min); same-book de-vig over probability; consensus = median across paired books (require n_pairs >= 2). `sharp_book_lead` = sharp-book median delta prob minus retail-book median delta prob (sharp = draftkings, fanduel, betmgm, betonlineag, bovada). Midday (closest snapshot to T-6h) is recorded when a distinct middle snapshot exists.
- Coverage: `fs_nba_base` rows 73,943; joined rows with any paired books 2,212; with n_pairs >= 2 2,084 (by season {'2024-25': 763, '2025-26': 1321}). Paired snapshots start 2025-01, so 2023-24 has zero paired main-line rows; all joined rungs are `player_points` and `player_threes`.
- `fs_nfl_dataset.parquet` has player-game aggregates only and no alt-rung hit/price columns, so NFL alt-rung mispricing is not testable from the fixed sources.
- Alt rungs: `yes` rungs k=1..6 (`alt_line_yes_k`, downward strikes) and `no` rungs k=1..8 (`alt_line_no_k`, upward strikes). `hit_*` is the rung outcome; `p_implied_*` is the closing market-implied probability used as the price proxy (no executable historical alt ask exists in the allowed sources). Exact Kalshi fees applied per contract: taker `ceil(0.07*p*(1-p)*100)/100`, maker `ceil(0.0175*p*(1-p)*100)/100`.
- Strict chronological walk-forward: F1 train 2023-24 -> test 2024-25; F2 train 2023-24..2024-25 -> test 2025-26. Zero gid overlap and max(train date) < min(test date) asserted. Nov 28-29 excluded.
- Fixed a-priori (not fitted) signals: delta_main_prob >= +1pp/+2pp, <= -1pp/-2pp; delta_main_line >= +0.5/<=-0.5; sharp_book_lead >= +0.01/<=-0.01. Cells: signal x market (4 + ALL) x side (yes/no) x rung bucket (all / near k<=2 / far k>=3), n>=30. Bootstrap B=1000 date- and game-clustered CIs.
- Primary pre-specified cell: follow-steam aligned side (up -> YES rungs, down -> NO rungs) for |delta_main_prob|>=1pp pooled across markets/rungs.
- **Train coverage:** paired open/close snapshots exist only from 2025-01 onward, so the 2023-24 season has 0 paired main-line rows. F1 test (2024-25) is evaluable for fixed-rule steam cells, but the F1 steam logistic model cannot be trained on 2023-24; F2 train uses the 2024-25 paired rows.

## Walk-forward results

### F1 (test 2024-25)

- train ['2023-24'] (empty (no paired snapshots in 2023-24), 0 rungs), test 2024-25 (2025-01-01..2025-04-10, 8,970 rungs); gid overlap 0.
- Primary aligned steam cell: n=2,524, hit 0.8249, mean p 0.8191, residual +0.0058; taker ROI -0.0112 date CI [-0.0370, 0.0152] gid CI [-0.0370, 0.0152]; BH q (component min) 1.0000.
- DEPLOYABLE FIX model vs closing proxy: not estimable (no paired multi-snapshot main-line rows exist in the 2023-24 train season (paired snapshots start 2025-01)); improves Brier=False, log-loss=False.

| Signal | Market | Side | Bucket | n | hit | mean p | residual | ROI taker | ROI date CI | BH q ROI |
|---|---|---|---|---:|---:|---:|---:|---:|---|---:|
| prob_up_1pp | ALL | yes | all | 820 | 0.7329 | 0.7419 | -0.0090 | -0.0351 | [-0.1104, 0.0306] | 1.0000 |
| prob_up_2pp | ALL | yes | all | 440 | 0.7364 | 0.7580 | -0.0217 | -0.0499 | [-0.1481, 0.0386] | 1.0000 |
| prob_dn_1pp | ALL | no | all | 1,704 | 0.8691 | 0.8562 | +0.0129 | -0.0012 | [-0.0299, 0.0312] | 1.0000 |
| prob_dn_2pp | ALL | no | all | 936 | 0.8814 | 0.8724 | +0.0090 | -0.0051 | [-0.0434, 0.0322] | 1.0000 |
| line_up_0.5 | ALL | yes | all | 534 | 0.7360 | 0.7012 | +0.0347 | +0.0223 | [-0.1198, 0.1523] | 1.0000 |
| line_dn_0.5 | ALL | no | all | 792 | 0.8460 | 0.7561 | +0.0899 | +0.0945 | [0.0301, 0.1599] | 0.1127 |
| sharp_lead_up | ALL | yes | all | 793 | 0.7049 | 0.7219 | -0.0170 | -0.0475 | [-0.1352, 0.0428] | 1.0000 |
| sharp_lead_dn | ALL | no | all | 2,056 | 0.8448 | 0.8271 | +0.0177 | +0.0036 | [-0.0349, 0.0403] | 1.0000 |

### F2 (test 2025-26)

- train ['2023-24', '2024-25'] (2025-01-01..2025-04-10, 8,970 rungs), test 2025-26 (2025-10-22..2026-04-08, 15,607 rungs); gid overlap 0.
- Primary aligned steam cell: n=3,833, hit 0.8315, mean p 0.8310, residual +0.0005; taker ROI -0.0168 date CI [-0.0455, 0.0100] gid CI [-0.0455, 0.0100]; BH q (component min) 1.0000.
- DEPLOYABLE FIX model vs closing proxy: delta Brier +0.00011 date CI [-0.0004, 0.0006], delta log-loss +0.00058 date CI [-0.0008, 0.0020]; improves Brier=False, log-loss=False.

| Signal | Market | Side | Bucket | n | hit | mean p | residual | ROI taker | ROI date CI | BH q ROI |
|---|---|---|---|---:|---:|---:|---:|---:|---|---:|
| prob_up_1pp | ALL | yes | all | 1,121 | 0.7342 | 0.7385 | -0.0043 | -0.0291 | [-0.0975, 0.0332] | 1.0000 |
| prob_up_2pp | ALL | yes | all | 586 | 0.7201 | 0.7536 | -0.0335 | -0.0658 | [-0.1584, 0.0262] | 1.0000 |
| prob_dn_1pp | ALL | no | all | 2,712 | 0.8717 | 0.8692 | +0.0025 | -0.0124 | [-0.0400, 0.0123] | 1.0000 |
| prob_dn_2pp | ALL | no | all | 1,528 | 0.8933 | 0.8890 | +0.0044 | -0.0095 | [-0.0378, 0.0199] | 1.0000 |
| line_up_0.5 | ALL | yes | all | 992 | 0.7359 | 0.7113 | +0.0246 | +0.0084 | [-0.0799, 0.0988] | 1.0000 |
| line_dn_0.5 | ALL | no | all | 1,560 | 0.7897 | 0.7594 | +0.0304 | +0.0176 | [-0.0396, 0.0700] | 1.0000 |
| sharp_lead_up | ALL | yes | all | 1,455 | 0.7086 | 0.7214 | -0.0128 | -0.0418 | [-0.0981, 0.0158] | 1.0000 |
| sharp_lead_dn | ALL | no | all | 2,808 | 0.7977 | 0.8148 | -0.0171 | -0.0388 | [-0.0775, -0.0016] | 1.0000 |

## Multiplicity

789 tests entered one pooled BH/Holm family (263 residual, 263 taker ROI, 263 maker ROI); BH q<=0.05 on 12, Holm q<=0.05 on 12, min BH q 0.0000, min Holm q 0.0000.

| cell | type | est | p | BH q | Holm q | n |
|---|---|---:|---:|---:|---:|---:|
| F1|prob_up_1pp|player_threes|no|far | residual | +0.0107 | 0.0000 | 0.0000 | 0.0000 | 588 |
| F1|prob_up_2pp|player_threes|no|far | residual | +0.0113 | 0.0000 | 0.0000 | 0.0000 | 414 |
| F1|prob_dn_1pp|player_threes|no|far | residual | +0.0081 | 0.0000 | 0.0000 | 0.0000 | 654 |
| F1|prob_dn_2pp|player_threes|no|far | residual | +0.0084 | 0.0000 | 0.0000 | 0.0000 | 408 |
| F1|line_up_0.5|player_threes|no|far | residual | +0.0060 | 0.0000 | 0.0000 | 0.0000 | 66 |
| F1|line_dn_0.5|player_points|no|all | residual | +0.0968 | 0.0000 | 0.0000 | 0.0000 | 704 |
| F1|line_dn_0.5|player_threes|no|far | residual | +0.0202 | 0.0000 | 0.0000 | 0.0000 | 66 |
| F1|line_dn_0.5|player_threes|no|far | roi_taker | +0.0103 | 0.0000 | 0.0000 | 0.0000 | 66 |
| F1|line_dn_0.5|player_threes|no|far | roi_maker | +0.0103 | 0.0000 | 0.0000 | 0.0000 | 66 |
| F1|line_dn_0.5|ALL|no|far | residual | +0.0849 | 0.0000 | 0.0000 | 0.0000 | 594 |
| F2|line_dn_0.5|player_threes|no|all | residual | +0.0433 | 0.0000 | 0.0000 | 0.0000 | 112 |
| F2|line_dn_0.5|player_threes|no|far | residual | +0.0107 | 0.0000 | 0.0000 | 0.0000 | 84 |
| F1|line_dn_0.5|player_points|no|far | residual | +0.0929 | 0.0010 | 0.0564 | 0.7770 | 528 |
| F1|line_dn_0.5|ALL|no|all | residual | +0.0899 | 0.0010 | 0.0564 | 0.7770 | 792 |
| F1|prob_up_1pp|ALL|no|all | residual | +0.0407 | 0.0020 | 0.0877 | 1.0000 | 1696 |

## F3 forward 2026-27

- Estimable: False. fs_nba_base.parquet ends at season 2025-26 (2026-04-12) and odds_hist.db NBA prop_lines end 2026-04-12; no 2026-27 multi-timestamp NBA main-line quotes exist, so the forward real-ask panel cannot be built.

## Gate evaluation

- EDGE gate (positive post-fee aligned-steam alt-rung ROI with date-clustered CI > 0 and BH q<=0.05 in BOTH F1 and F2): False (F1=False, F2=False).
- DEPLOYABLE FIX gate (steam features strictly improve Brier and log-loss over closing-proxy baseline in both folds): False.
- **Verdict: NO EDGE**.

## Artifacts

- `fbq234_mainline_steam_lagged_altrungs.py`, `.json`, `.md`
- `fbq234_frozen_F1.json`, `fbq234_frozen_F2.json`, `fbq234_blind_claims_F1.json`, `fbq234_blind_claims_F2.json`, `fbq234_blind_recompute_F1.json`, `fbq234_blind_recompute_F2.json`
- Raw prediction parquet dumps deleted after evaluation (not an EDGE winner); intermediate work cache deleted; no shared inputs touched.
- No bets, no trading APIs, no database writes, no secret reads, no git push.
