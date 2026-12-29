# FBQ-277: Same-Player & Cross-Team Zero-Sum Negative-Correlation Pairs

- Generated: 2026-12-23T02:10:14-0800 | seed=2772026 | B=1000
- Read-only sources: `fs_nba_base.parquet`, `corr_legs.parquet`, `fs_parlay_forward_legs.parquet`, `rfq_fills.csv`, `data/real_kalshi_combos.jsonl`.
- Folds: F1 train 2023-24 -> test 2024-25; F2 train 2023-24..2024-25 -> test 2025-26; F3 Dec-2026 real-ask zero-refit sanity. Nov 28-29 excluded.
- Observed Kalshi RFQ haircut h_emp (n_legs<=10) = 0.9660 (tax multiplier 1.0351x); combo price = ask_prod / h.
- Roles assigned from lagged t<game_date rolling stats (W=10, min=3 apps): playmaker=max lag AST, scorer=max lag PTS (distinct), big1/big2=top-2 lag REB.

## Primary F1/F2 results

| Family | Fold | n | games | obs q | exp prod | lift | lift 95% CI (gid / date) | taker ROI | taker CI (gid / date) | maker ROI | h_crit |
|---|---|---:|---:|---:|---:|---:|---|---:|---|---:|---:|
| pg_ast_yes_scorer_pts_yes | F1 | 864 | 433 | 0.2361 | 0.2474 | 0.9543 | [0.833,1.067] / [0.831,1.073] | -0.2432 | [-0.339,-0.154] / [-0.341,-0.149] | -0.2182 | 1.3049 |
| pg_ast_yes_scorer_pts_yes | F2 | 847 | 427 | 0.2432 | 0.2481 | 0.9804 | [0.861,1.099] / [0.864,1.101] | -0.2225 | [-0.317,-0.129] / [-0.315,-0.127] | -0.1969 | 1.2672 |
| pg_ast_no_scorer_pts_no | F1 | 864 | 433 | 0.3009 | 0.2525 | 1.1916 | [1.063,1.316] / [1.069,1.319] | -0.0522 | [-0.154,0.047] / [-0.150,0.050] | -0.0213 | 1.0230 |
| pg_ast_no_scorer_pts_no | F2 | 847 | 427 | 0.2739 | 0.2519 | 1.0875 | [0.962,1.208] / [0.965,1.207] | -0.1356 | [-0.236,-0.040] / [-0.232,-0.041] | -0.1074 | 1.1295 |
| big1_reb_yes_teammate_big2_reb_no | F1 | 857 | 432 | 0.3022 | 0.2483 | 1.2170 | [1.098,1.344] / [1.079,1.371] | -0.0342 | [-0.128,0.067] / [-0.143,0.088] | -0.0023 | 1.0026 |
| big1_reb_yes_teammate_big2_reb_no | F2 | 841 | 427 | 0.2545 | 0.2510 | 1.0139 | [0.888,1.135] / [0.894,1.133] | -0.1957 | [-0.296,-0.100] / [-0.291,-0.101] | -0.1695 | 1.2211 |
| big1_reb_yes_opp_big_reb_no | F1 | 860 | 430 | 0.2512 | 0.2500 | 1.0045 | [0.907,1.102] / [0.928,1.089] | -0.2022 | [-0.280,-0.124] / [-0.263,-0.135] | -0.1760 | 1.2320 |
| big1_reb_yes_opp_big_reb_no | F2 | 840 | 420 | 0.2226 | 0.2500 | 0.8906 | [0.795,0.981] / [0.792,0.987] | -0.2940 | [-0.370,-0.222] / [-0.372,-0.217] | -0.2709 | 1.4049 |

## F3 Dec-2026 real-ask sanity check (zero-refit, secondary)

| Family | n | games | lift | taker ROI | h_crit |
|---|---:|---:|---:|---:|---:|
| pg_ast_yes_scorer_pts_yes | 90 | 52 | 1.0834 | 0.0424 | 0.9248 |
| pg_ast_no_scorer_pts_no | 103 | 54 | 0.9632 | -0.0460 | 1.0144 |
| big1_reb_yes_teammate_big2_reb_no | 99 | 52 | 0.9275 | -0.0941 | 1.0705 |
| big1_reb_yes_opp_big_reb_no | 101 | 54 | 0.9548 | -0.0667 | 1.0384 |

## Multiplicity and gate

- Tests: 48; BH q<=0.05: 4; Holm p<=0.05: 1; min BH q=0.0480; min Holm p=0.0480.
- pg_ast_yes_scorer_pts_yes: pass=False (F1:lift<=1; F1:roi<=0; F1:ci_not>0; F1:bh>0.05; F2:lift<=1; F2:roi<=0; F2:ci_not>0; F2:bh>0.05)
- pg_ast_no_scorer_pts_no: pass=False (F1:roi<=0; F1:ci_not>0; F1:bh>0.05; F2:roi<=0; F2:ci_not>0; F2:bh>0.05)
- big1_reb_yes_teammate_big2_reb_no: pass=False (F1:roi<=0; F1:ci_not>0; F1:bh>0.05; F2:roi<=0; F2:ci_not>0; F2:bh>0.05)
- big1_reb_yes_opp_big_reb_no: pass=False (F1:roi<=0; F1:ci_not>0; F1:bh>0.05; F2:lift<=1; F2:roi<=0; F2:ci_not>0; F2:bh>0.05)
- Verdict: **NO EDGE** (EDGE=False).

## Notes
- F3 uses `corr_legs.parquet` Dec-2026 NBA legs; for each (game, player, market, side) the line with p closest to 0.5 is used. Role priors are carried from end-of-2025-26 season (strictly prior, zero-refit).
- No prediction dumps were written; only this JSON/MD report and script.
- No SQLite opened, no live endpoints, no bets, no credentials, no git push.
