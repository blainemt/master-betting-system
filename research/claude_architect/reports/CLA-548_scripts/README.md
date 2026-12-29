# CLA-548 scripts — cross-sport transfer of the GB-145 "Findings"

All numbers in the report come from inline `jq` programs run on 2026-12-28, 01:53–02:10 PT, from absolute paths. `python3` needed approval in this runner, so `cla548_pair_lint.py` is an **unexecuted** port (run `--selftest` to check it). No SQLite database, no network, no RFQs and no orders. Every input row is dated Dec 26, 2026 or earlier (checked: pairs2 ≤ Dec 25, panel_cls ≤ Dec 26, legs453 ≤ Dec 26, fills ≤ Dec 26, CLA-543 legs ≤ Dec 26).

| Output | Input | What |
|---|---|---|
| `t1_kalshi_same_game_pairs.jsonl` | `CLA-104_scripts/pairs2.jsonl` | Same-game pairs of real placed Kalshi legs, both asks 0.85–0.999. Residual e = y − mid (ask if no mid), centred per sport × relation (cov = mean(e1·e2) − mean(e1)·mean(e2)). φ = cov / mean√(m1(1−m1)m2(1−m2)). Game-clustered SE. `fair_credit` = mean(m1·m2) / (mean(m1·m2) + cov) |
| `t2_research_independence.jsonl` | `CLA-543_scripts/legs_*.jsonl` (six sports) | One rung per game × class, nearest walk-forward p 0.92 within [0.85, 0.98). Residual centred per sport. Cross-game same-date correlation from slate sums: Σ_d(S_d² − Σ_g R_g²) / Σ_d(N_d² − Σ n_g²) ÷ mean p(1−p), slate-clustered SE. Within-game class pairs: φ, z, joint, product, both-miss count, fair credit |
| `t3_near_certain_tracker.jsonl` | `CLA-264_scripts/panel_cls.jsonl` | TIGHT tracker legs with ask 0.95–0.999, by sport × band (95–97, 97–99, 99): hit, ask, mid, misses, hit − ask, game-clustered z |
| `t3b_near_certain_placed.jsonl` | `CLA-453_scripts/legs453.jsonl` | Same on unique placed ticket-legs (dedup `tk:sd`), field `sport` |
| `t4_fill_same_game_markup.json`, `t4b_fill_two_factor.json` | `CLA-080_scripts/fills.jsonl` | ln(P/A) (quote over product of asks) on x = legs − games (same-game extra legs) and games, both demeaned within date; OLS |
| `t5_wf_same_game_pairs.jsonl` | `CLA-543_scripts/legs_*.jsonl` | Chronological split at each sport's median game date. φ per class pair fit on the first half only (residual centred with first-half mean), scored on the second half: joint-hit Brier (product vs product + φ·v), realized vs predicted double misses |
| `cla548_pair_lint.py` | — | Pair classifier (BRACKET / TAILxMARGIN / SAME_PLAYER / LADDER / DIFF_PLAYER), fixed φ table, Protected Picks P(≤1 miss) with pair adjustment, shadow rows `cla548.pair_lint.v1`. Never executed |

## Key programs (paste inline; single quotes)

t1 (pairs2):
```
jq -s -c 'map(select(.a1>=0.85 and .a2>=0.85 and .a1<1 and .a2<1)) | map(. + {m1:(.m1 // .a1), m2:(.m2 // .a2)}) | map(. + {e1:(.y1-.m1), e2:(.y2-.m2)}) | group_by([.sp,.rel]) | map(length as $n | (map(.e1)|add/$n) as $a | (map(.e2)|add/$n) as $b | (map(.e1*.e2)|add/$n) as $c | ($c - $a*$b) as $cov | (map(.m1*.m2)|add/$n) as $mm | (map((.m1*(1-.m1)*.m2*(1-.m2))|sqrt)|add/$n) as $v | (group_by(.g)|map(map((.e1-$a)*(.e2-$b) - $cov)|add)|map(.*.)|add|sqrt/$n) as $se | {sp:.[0].sp, rel:.[0].rel, n:$n, G:(map(.g)|unique|length), jhit:(map(.y1*.y2)|add/$n), mm:$mm, phi:($cov/$v), z:($cov/$se), fair_credit:($mm/($mm+$cov))}) | .[]'
```

t4b (fills, two-factor within-date OLS): see the command recorded in the report §4.4; coefficients b_x = 0.0202 (SE 0.0021), b_g = −0.0111 (SE 0.0070), n 235, 20 dates.

t2 and t5 are long single-line programs (about 2,000 characters); their full text is in this session's transcript and is reproduced by `cla548_pair_lint.py` logic for the φ application only. Key choices: `select(.p>=0.85 and .p<0.98)`, `group_by([.sp,.g,.c]) | map(min_by((.p-0.92)|fabs))`, split = median game date per sport, φ = Σe1e2 / Σ√(v1v2).

## Golden values (a port must reproduce)

- t2 cross-game ρ: MLB 0.0022 (z 1.78), NBA −0.0071 (−1.30), NCAAB 0.0002 (0.21), NCAAF 0.0027 (1.07), NFL −0.0007 (−0.57), NHL −0.0027 (−1.36).
- t2 MLB FA+TN φ 0.158 (z 7.93), both-miss 118 of 5,348 games; NHL HN+TA φ 0.078 (z 3.60); TN+TY both-miss 0 in all six sports.
- t5 MLB FA+TN test half: 53 double misses vs 23.8 independent; NHL AN+TA 24 vs 9.4; HN+TA 24 vs 12.4.
- t3 NBA 95–97: n 761, hit 0.9369, ask 0.9547, z −1.96. NCAAB 95–97: n 1,025, hit 0.9337, z −2.58.
- t4b b_x 0.0202, SE 0.0021.
- `cla548_pair_lint.selftest`: six independent 0.92 legs P(≤1 miss) 0.92271; with one bracket pair 0.92570.
