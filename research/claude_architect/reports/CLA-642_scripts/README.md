# CLA-642 scripts: GB-145 "practical rule from the experiments", live/sharp edition

Read-only, one-line jq programs over JSON/JSONL extracts on disk. No SQLite, no network, no orders, no RFQs. `python3` needs approval in this runner, so `cla642_live_rule.py` is a prototype that has **not been run**.

Holdout: every graded row is on a game before Dec 27, 2026. The Dec 28 pool (`data/prewarm_pool/latest_pool.json`, 04:31 PT) holds quotes only.

## Inputs

| File | Rows |
|---|---|
| `reports/CLA-635_scripts/st635.jsonl` | 29,674 graded tracker legs (F/H/L mids, widths, injury labels, `y`) |
| `reports/CLA-588_scripts/fill_legs_y.jsonl` | 3,203 graded combo-fill legs Dec 23–26 |
| `reports/CLA-055_scripts/legs_graded.jsonl` | 558 unique Dabble legs (537 with engine p) |
| `data/prewarm_pool/latest_pool.json` | 171 legs (quotes only) |

Unit key used everywhere: `game + ":" + (ncaab ? market : third ticker segment with digits removed)`. Team key: first three letters of that segment.

## Programs (bodies as run; input path `/workspace/master-betting/research/claude_architect/reports/CLA-635_scripts/st635.jsonl` unless noted)

A2 dependence by team (`a2_dependence_team_split.json`):

```
jq -s -c 'map(select(.lm>=0.8 and .lm<=0.97 and .lw<0.0501)) | map(. + {pc:(.l|split(":")[0]|split("-")[2])} | . + {u:(.g+":"+(if .s=="ncaab" then .m else (.pc|gsub("[0-9]";"")) end)), tm:(if .s=="ncaab" then .g else .pc[0:3] end)}) | group_by(.u) | map(min_by((.lm-0.9)|fabs)) | map(. + {e:(.y-.lm), v:(.lm*(1-.lm))}) | group_by(.s) | map(. as $R | ($R|map(.v)|add/length) as $v | ($R|group_by(.g)|map({d:.[0].d, k:length, S:(map(.e)|add), Q:(map(.e*.e)|add), T:(group_by(.tm)|map({k:length,S:(map(.e)|add),Q:(map(.e*.e)|add)}))}) | map(. + {Cs:(.T|map((.S*.S-.Q)/2)|add), Ps:(.T|map(.k*(.k-1)/2)|add), Co:((.S*.S - (.T|map(.S*.S)|add))/2), Po:((.k*.k - (.T|map(.k*.k)|add))/2)})) as $G | ($G|group_by(.d)|map({k:(map(.k)|add), S:(map(.S)|add), ss:(map(.S*.S)|add), kk:(map(.k*.k)|add)})|map({C:((.S*.S-.ss)/2), P:((.k*.k-.kk)/2)})) as $D | ($G|map(.Cs)|add) as $cs | ($G|map(.Ps)|add) as $ps | ($G|map(.Co)|add) as $co | ($G|map(.Po)|add) as $po | ($D|map(.C)|add) as $cd | ($D|map(.P)|add) as $pd | {s:$R[0].s, units:length, games:($G|length), dates:($D|length), hit:($R|map(.y)|add/length), mid:($R|map(.lm)|add/length), same_team:{pairs:$ps, rho:($cs/$ps/$v), se:(([$G[]|pow(.Cs-($cs/$ps)*.Ps;2)]|add|sqrt)/$ps/$v)}, opp_team:(if $po>0 then {pairs:$po, rho:($co/$po/$v), se:(([$G[]|pow(.Co-($co/$po)*.Po;2)]|add|sqrt)/$po/$v)} else null end), cross_game:{pairs:$pd, rho:($cd/$pd/$v), se:(([$D[]|pow(.C-($cd/$pd)*.P;2)]|add|sqrt)/$pd/$v)}})'
```

A1 same-game dependence by game state (`a1_samegame_dependence_by_state.json`): per game, `news` = any leg with `fi != li`; `mv` = max |lm − fm|; one rep per unit with lm 0.80–0.97, width < 5.01¢; state `a_news` / `b_steam5` (mv ≥ 0.05) / `c_move2-5` / `d_flat`; ρ = ΣC/ΣP/v̄ with game-clustered SE (same pair algebra as A2, all same-game pairs).

G1 same-team by side and half (`g1_sameteam_side_halves.json`): A2 restricted to NBA/NHL, grouped by `[s, d < 2026-12-15]`, team groups split by side `sd`.

B1 staleness contagion (`b1_game_contagion.json`):

```
jq -s -c 'map(. + {u:(.g + ":" + (if .s=="ncaab" then .m else (.l|split(":")[0]|split("-")[2]|gsub("[0-9]";"")) end))}) | group_by(.g) | map(. as $G | ($G|map(select(((.lm-.hm)|fabs)>=0.03))|map(.u)|unique) as $mu | ($G|map(select(.hi != .li))|map(.u)|unique) as $nu | $G[] | . + {gm:(($mu - [.u])|length>0), gn:(($nu - [.u])|length>0)}) | map(select(.hl>=30 and .hm>=0.85 and .hw<0.0501 and .lw<0.0501)) | map(. + {own:(if ((.lm-.hm)|fabs)<0.01 then "flat" else "moved" end), ctx:(if .gn then "a_news_other" elif .gm then "b_other_moved3" else "c_game_flat" end)}) | group_by([.s,.own,.ctx]) | map(. as $R | {s:$R[0].s, own:$R[0].own, ctx:$R[0].ctx, n:length, g:(map(.g)|unique|length), hit:((map(.y)|add/length*1000|round)/1000), hm:((map(.hm)|add/length*1000|round)/1000), lm:((map(.lm)|add/length*1000|round)/1000), z_l:((($R|map(.y-.lm)|add) / ([$R|group_by(.g)[]|(map(.y-.lm)|add|pow(.;2))]|add|sqrt) *100|round)/100), z_h:((($R|map(.y-.hm)|add) / ([$R|group_by(.g)[]|(map(.y-.hm)|add|pow(.;2))]|add|sqrt) *100|round)/100), dB_l_minus_h:((($R|map(pow(.y-.lm;2)-pow(.y-.hm;2))|add/length)*100000|round)/100000)})'
```

D1 first-quote horizon (`d1_first_quote_horizon.json`): legs with fm ≥ 0.85, fw and lw < 5.01¢; bucket on `fh` (1–3, 3–6, 6–12, 12–24, 24+ h); hit vs fm and lm with game-clustered z; Brier(fm) − Brier(lm) with game-clustered SE; share with |lm − fm| ≥ 0.02.

F1 ticket replay (`f1_ticket_replay_quote_vintage.json`):

```
jq -s -c 'map(select(.hm>=0.85 and .hm<=0.97 and .hw<0.0501 and .fw<0.0501 and .lw<0.0501 and .hl>=0)) | map(. + {u:(.g+":"+(if .s=="ncaab" then .m else (.l|split(":")[0]|split("-")[2]|gsub("[0-9]";"")) end))}) | group_by(.g) | map(min_by((.hm-0.92)|fabs)) | group_by(.d) | map(sort_by(.tip) | . as $L | [range(0; (($L|length)/6|floor))] | map($L[.*6:(.*6+6)])) | flatten(1) | map({d:.[0].d, k:length, y:(map(.y)|min), pf:(map(.fm)|reduce .[] as $x (1; .*$x)), ph:(map(.hm)|reduce .[] as $x (1; .*$x)), pl:(map(.lm)|reduce .[] as $x (1; .*$x)), mv:(map(select(((.hm-.fm)|fabs)>=0.02))|length), sp:(map(.s)|unique)}) | ... summary as in the output file'
```

E1 placed live vs pregame (`e1_live_vs_pregame_samegame.json`), input `CLA-588_scripts/fill_legs_y.jsonl`: `lv = (.tag|test("LIVE"))`; unit = `g + ":" + third ticker segment without digits`; p = side mid (ask if no bid); `unique_by([.lv,.k])`; same pair algebra per `[lv, sp]`.

H1 flat vs moved (`h1_flat_vs_moved_legs.json`): hm 0.85–0.97, hw and fw < 5.01¢; `span2h+` if fh − hh ≥ 2; flat if |hm − fm| < 0.01.

H2 quiet-quote walk-forward (`h2_quiet_quote_walkforward.json`):

```
jq -s -c 'map(select(.hm>=0.85 and .hm<=0.97 and .hw<0.0501 and .fw<0.0501 and (.fh-.hh)>=2)) | map(. + {q:(((.hm-.fm)|fabs)<0.01)}) | group_by(.s) | map(. as $S | (group_by(.d)) as $D | (reduce range(0;$D|length) as $i ({sf:0,nf:0,sm:0,nm:0,out:[]}; (.sf/(.nf+100)) as $bf | (.sm/(.nm+100)) as $bm | .out += [$D[$i][] | . as $r | {g, d, y, hm, q, p:([([(.hm + (if $r.q then $bf else $bm end)), 0.995]|min), 0.01]|max), b:(if $r.q then $bf else $bm end)}] | .sf += ($D[$i]|map(select(.q))|map(.y-.hm)|add // 0) | .nf += ($D[$i]|map(select(.q))|length) | .sm += ($D[$i]|map(select(.q|not))|map(.y-.hm)|add // 0) | .nm += ($D[$i]|map(select(.q|not))|length))) | .out | map(select(.d > "2026-12-08")) as $O | ... Brier delta with game-clustered SE')
```

I1 Dabble team dependence (`i1_dabble_team_dependence.json`), input `CLA-055_scripts/legs_graded.jsonl`: `unique_by(.key)`, residual `hit − p`, team-side key `event_id:team:side`; same-team-side, other same-event and cross-event (by date) pairs.

Shadow gate (`shadow_cla642_pool_20261228_0431.jsonl`), input `data/prewarm_pool/latest_pool.json`: generation time fixed at `2026-12-28T12:31:00Z`; per-leg blocks `NCAAB_OFF_TICKET`, `YES_PROP_NOT_PROT`, `LIVE_NEEDS_LIVE_P`, `WIDE_QUOTE` (width > 5.01¢), `OWN_INJURY_TAG`; flags `REQUOTE_STALE_QUOTE` (> 10 min), `PROT_UNDER_96`, `NHL_TEAM_CAP_SWITCH_PLAYER` (team rank > 2 among NHL player NO legs). Trap: write `((a) + (b)) as $blk | …`; without the outer parentheses jq binds `as` to the last term only and fails with "array and object cannot be added".

## Check values

- A2 NHL same-team ρ 0.119 (SE 0.030, 3,508 pairs); NBA cross-game −0.002 (SE 0.002, 68,654 pairs).
- F1: 88 tickets, 57 survived; predicted 53.34 / 53.99 / 54.12.
- H2 Brier change: NBA +0.000069, NCAAB +0.000331, NHL +0.001467.
- Shadow: 171 legs → BLOCK 70, HOLD_REQUOTE 101, ELIGIBLE 0.
