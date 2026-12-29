# CLA-678 scripts: follow-through on CLA-642 (GB-145 practical rule, live/sharp edition)

Read-only. Inline one-line `jq` over JSON/JSONL extracts. No SQLite, no network, no orders, no RFQs. `python3` needs approval in this runner, so `cla678_joint_rule.py` has **not been run**. Its self-test golden values come from the jq passes below.

Holdout: every graded row is on a game before Dec 27, 2026. The NHL box data (`CLA-068_scripts`) ends before Dec 27. The Dec 28 pool was read for quotes and leg types only.

## Inputs

| File | Use |
|---|---|
| `reports/CLA-068_scripts/games.jsonl` (600 NHL games; joined player-games run Oct 21 – Dec 21) | team side per player (`P[].t`), final goals |
| `reports/CLA-068_scripts/joined.jsonl` (12,861 player-games) | production v3 points pmf `pp` (pre-game) + realised `pts` |
| `reports/CLA-635_scripts/st635.jsonl` (29,674 graded tracker legs, Dec 3–26) | Kalshi F/L mids, widths, labels, outcome |
| `reports/CLA-088_scripts/legs_u.jsonl` (1,089 Dabble slip legs, Oct 21 – Dec 25) | engine p `pf`, team, side, slip |
| `reports/CLA-588_scripts/fill_legs_y.jsonl` | placed NHL legs, Dec 23–26 |
| `data/prewarm_pool/latest_pool.json` (04:31 PT Dec 28) | NHL leg types today (quotes only) |

## Derived files

| File | Built by |
|---|---|
| `nhl_pg.jsonl` | games + joined, `q = pp[0]+pp[1]` = P(points ≤ 1), team side `t` |
| `pairs678.jsonl` | every within-game pair of unit representatives (A2 rule: one leg per player, mid closest to 0.90, mid 0.80–0.97, width ≤ 5¢), NBA + NHL |

## Programs (as run)

Build `nhl_pg.jsonl`:

```
cat CLA-068_scripts/games.jsonl CLA-068_scripts/joined.jsonl | jq -c -n 'reduce inputs as $r ({tm:{},rows:[]}; if ($r|has("hg")) then reduce $r.P[] as $x (.; .tm[($r.id|tostring)+":"+($x.p|tostring)] = $x.t) else .rows += [$r|{id,d,p,pos,pts,q:(.pp[0]+.pp[1]),q0:.pp[0]}] end) | .tm as $T | .rows[] | . + {t:$T[(.id|tostring)+":"+(.p|tostring)]} | select(.t != null)'
```

P1 NHL box teammate ρ (`p1_nhl_box_teammate_rho.json`): rows with 0.80 < q < 0.97, y = (pts < 2), e = y − q; same pair algebra as CLA-642 A2 (same team / opposing team per game, cross-game per date, game- or date-clustered SE), split at Dec 3 (`.d > "2026-12-02"`).

Build `pairs678.jsonl`:

```
jq -s -c 'map(select(.s != "ncaab" and .lm > 0.7999 and 0.9701 > .lm and 0.0501 > .lw)) | map(. + {pc:(.l|split(":")[0]|split("-")[2])} | . + {u:(.g+":"+(.pc|gsub("[0-9]";""))), tm:.pc[0:3]}) | group_by(.u) | map(min_by((.lm-0.9)|fabs)) | group_by(.g) | map(. as $G | [range(0;$G|length) as $i | range($i+1;$G|length) as $j | {s:$G[$i].s, d:$G[$i].d, g:$G[$i].g, same:($G[$i].tm == $G[$j].tm), sd:($G[$i].sd == $G[$j].sd), m1:$G[$i].m, m2:$G[$j].m, p1:$G[$i].lm, p2:$G[$j].lm, y1:$G[$i].y, y2:$G[$j].y}]) | flatten | .[]' CLA-635_scripts/st635.jsonl
```

P2 pair joint outcomes (`p2_pair_joint_outcomes.json`): per `[sport, same_team]`, observed vs independent both-hit and both-miss, game-clustered z.

P3 out-of-sample joint model (`p3_nhl_pair_joint_model_oos.json`): NHL same-team pairs; three outcomes (0/1/2 misses); independent probabilities vs ρ-adjusted `[p1p2 + c, p1q2 + q1p2 − 2c, q1q2 + c]`, `c = ρ·sqrt(p1q1p2q2)`, ρ = 0.069 (P1 pre-Dec 3 prior) and 0.119 (CLA-642 in-sample, reported only); log loss and 3-class Brier, game-clustered z, by date half (Dec 3–14 / Dec 15–26).

P3b control (`p3b_opp_team_control.json`): same ρ = 0.069 applied to NHL opposing-team pairs.

P4 quote co-movement (`p4_quote_comove.json`): unit reps with F and L width ≤ 5¢; Pearson correlation of (L − F) between the two legs of every within-game pair, by sport and team relation; share where both moved ≥ 2¢ the same way.

P5 Dabble (`p5_dabble_teamside_rho.json`): within-slip pairs, residual `hit − pf`, team-side key `ev:team:side`; split at Dec 11 (CLA-055's last date) so the Dec 12–25 rows are new.

P6 team goals vs player NO points (`p6_team_total_vs_player_no.json`): `nhl_pg` rows in band joined to final goals; hit rate of points ≤ 1 given own/opposing team goals ≤ 2 and ≤ 3.

P7 ρ by team state (`p7_nhl_sameteam_rho_by_team_state.json`): NHL same-team ρ for team-games where any unit moved ≥ 3¢ F→L vs flat (no NHL label changes exist in the panel).

P8 credit breakeven (printed): `pairs678` NHL same-team, mean p1p2 vs p1p2 + 0.069·sqrt(p1q1p2q2); breakeven credit = ratio.

## Check values

- P1 same-team ρ: pre-Dec 3 0.0688 (SE 0.0101, 27,320 pairs); Dec 3+ 0.1114 (SE 0.0275).
- P2 NHL same-team both-miss 0.02195 vs 0.01481 independent (ratio 1.48).
- P3 log loss 0.56094 → 0.55477 (z −3.19); control +0.98.
- P8 breakeven credit 0.9909.
- `port_desk_check.md`: 29 defects in `cla642_live_rule.py`.
