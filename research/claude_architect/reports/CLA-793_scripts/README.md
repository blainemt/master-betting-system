# CLA-793 scripts: walk-forward validation of the CLA-748 cross-sport leg rules (pass 3)

Runner: Claude Architect worker 3, 2026-12-28 PT. `python3` is refused in this runner, so every number came from single-line inline `jq` programs with absolute paths. `wf_monitor_793.py` is a prototype that was **desk-checked, not executed**.

Paths below are shortened: `P=/workspace/master-betting/research/claude_architect/reports/CLA-688_scripts/p688.jsonl`, `L=/workspace/master-betting/research/loss_autopsy/legs_all.jsonl`, `N=/workspace/master-betting/research/claude_architect/reports/CLA-081_scripts/preds.jsonl`, `O=/workspace/master-betting/research/claude_architect/reports/CLA-793_scripts`.

Holdout: every placed-leg program filters `.date < "2026-12-27"` and `(.ticker|test("26DEC2[789]|26DEC3")|not)` (the CLA-748 sealed-ticker trap). The tracker panel ends Dec 26. The NFL panel drops 2026 weeks 16 and later.

## Shared definitions

- **Gate** (tracker): `.w1 != null and .w1 <= 0.05 and .m1 >= 0.90 and .m1 <= 0.98 and .a1 < 0.98`.
- **Tracker dedup key** (one leg per player, side and date, or per game, market and side): `if (.mk|startswith("player_")) then [.d, (.l|split("-")[2]), .side] else [.d,.g,.mk,.side] end`, then `max_by(.m1)`.
- **Tracker class:** `player_* yes` = `floor_yes`; `player_* no` = `ceil_no` (NO ceilings); otherwise `<mk>_<side>`.
- **Folds:** F1 Dec 3–8, F2 Dec 9–13, F3 Dec 14–20, F4 Dec 21–26 (`def fold: if .d < "2026-12-09" then 1 elif .d < "2026-12-14" then 2 elif .d < "2026-12-21" then 3 else 4 end`).
- **Placed legs:** unique `ticker:side`, first copy's ask, `copies` = row count. Class: `PROT` in the market name → `prot_yes_96` (ask ≥ 0.96) or `prot_yes_lt96`; `TOTAL` → `total_<side>`; `SPREAD|GAME` → `line_<side>`; else `prop_<side>`.
- **Weeks (placed):** W1 Dec 1–7, W2 8–14, W3 15–21, W4 22–26.

## Files

| File | Section | Program (summary; the exact bodies are in the shell history of this run and reproduced below) |
|---|---|---|
| `w1_wf_offset_by_fold.json` | §2 | Per test fold k ∈ {2,3,4}: per-sport-class offset from folds < k, shrunk n/(n+300); pooled offset; Brier/log-loss on fold k |
| `w1b_wf_offset_brier_diff.json` | §2 | Same, leg-level Brier difference vs mid, game-clustered SE |
| `w2_reliability_buckets.json` | §3 | Gate legs, mid buckets 0.90/0.92/0.94/0.96/0.98, halves, ECE |
| `w3_placed_weekly_class_rules.json` | §4 | Placed legs by week × class, rule pass/block, pass by sport |
| `w3b_ticket_compliance_weekly.json` | §5 | Ticket-level misses vs Σ(1 − ask), by compliance and week |
| `w4_dabble16_d3x_replay.json`, `w4b_dabble16_summary.json` | §6 | D3x pooled replay vs NBA-only D3 vs no cap |
| `w5_booster_lines_by_sport_band.json`, `w5b_tail_total_no_combined.json` | §7 | Totals/spreads by sport × side × band; tail-total NO combined and one-per-game |
| `w6_nfl_floor_wf_by_season.json` | §8 | NFL walk-forward rung calibration by season and market |
| `w7_prot_threshold_by_week.json`, `w7b_prot96_exact.json` | §4.2 | `*PROT` ask buckets by sport, week and market; exact all-hit probability |
| `wf_monitor_793.py` | §10 | Prototype monitor (not executed) |

## Program bodies (verbatim; replace P/L/N/O with the absolute paths)

W1:
```
jq -s -c 'def fold: if .d < "2026-12-09" then 1 elif .d < "2026-12-14" then 2 elif .d < "2026-12-21" then 3 else 4 end; def cls: if (.mk|startswith("player_")) then (if .side=="yes" then "floor_yes" else "ceil_no" end) else .mk+"_"+.side end; def key: if (.mk|startswith("player_")) then [.d, (.l|split("-")[2]), .side] else [.d,.g,.mk,.side] end; def cl: if . < 0.005 then 0.005 elif . > 0.995 then 0.995 else . end; def br($k): (map((.y - .[$k]) * (.y - .[$k])) | add / length * 1000000 | round / 1000000); def ll($k): (map(if .y==1 then (.[$k]|log) else (1 - .[$k]|log) end) | add / length * -1000000 | round / 1000000); map(select(.w1 != null and .w1 <= 0.05 and .m1 >= 0.90 and .m1 <= 0.98 and .a1 < 0.98)) | group_by(key) | map(max_by(.m1)) | map(.f = fold | .c = cls) as $G | [ (2,3,4) as $k | ($G | map(select(.f < $k))) as $P | ($P | map(.y - .m1) | add / length) as $dp | ($P|length) as $np | ($G | map(select(.f == $k)) | group_by([.s,.c])[]) as $T | ($T[0].s) as $s | ($T[0].c) as $c | ($P | map(select(.s==$s and .c==$c))) as $Q | ($Q|length) as $nq | (if $nq > 0 then ($Q|map(.y - .m1)|add/$nq) else 0 end) as $dq | (if $nq > 0 then ($Q|map(.y)|add/$nq) else null end) as $bq | ($dq * $nq / ($nq + 300)) as $dsc | ($dp * $np / ($np + 300)) as $dpo | ($T | map(.psc = ((.m1 + $dsc)|cl) | .ppo = ((.m1 + $dpo)|cl) | .pb = (($bq // .m1)|cl))) as $X | ($X|length) as $n | ([$X[]|.y - .m1]|add) as $sr | ($X|group_by(.g)|map([.[]|.y-.m1]|add|.*.)|add) as $vg | {k:$k, s:$s, c:$c, n:$n, games:($X|map(.g)|unique|length), hit:($X|map(.y)|add/$n*10000|round/10000), mid:($X|map(.m1)|add/$n*10000|round/10000), gap_pp:(100*$sr/$n*100|round/100), zc:(if $vg > 0 then ($sr/($vg|sqrt)*100|round/100) else null end), n_prior:$nq, d_sc:($dsc*10000|round/10000), d_pool:($dpo*10000|round/10000), b_mid:($X|br("m1")), b_sc:($X|br("psc")), b_pool:($X|br("ppo")), b_prior_base:($X|br("pb")), ll_mid:($X|ll("m1")), ll_sc:($X|ll("psc")), ll_pool:($X|ll("ppo"))} ]' P > O/w1_wf_offset_by_fold.json
```

W1b: as W1 up to `$dpo`, then `($T[] | .psc = ((.m1 + $dsc)|cl) | .ppo = ((.m1 + $dpo)|cl) | .gs = (.s + ":" + .c)) ] as $X` and
```
def dstat($a;$b): length as $n | (map((.y-.[$a])*(.y-.[$a]) - (.y-.[$b])*(.y-.[$b]))) as $D | ($D|add/$n) as $m | (group_by(.g)|map(map((.y-.[$a])*(.y-.[$a]) - (.y-.[$b])*(.y-.[$b]) - $m)|add|.*.)|add|sqrt/$n) as $se | {d:..., se:..., z:($m/$se)};
[ ($X | group_by(.gs)[] | {grp, n, games, hit, mid, sc_minus_mid:dstat("psc";"m1"), pool_minus_mid:dstat("ppo";"m1")}), ALL, ticket_eligible_nba_nhl (s != "ncaab") ]
```

W2:
```
jq -s -c 'def cls: ...; def key: ...; def bk: if .m1 < 0.92 then "0.90-0.92" elif .m1 < 0.94 then "0.92-0.94" elif .m1 < 0.96 then "0.94-0.96" else "0.96-0.98" end; def st: length as $n | ([.[]|.y-.m1]|add) as $sr | (group_by(.g)|map([.[]|.y-.m1]|add|.*.)|add) as $vg | {n:$n, games:(map(.g)|unique|length), hit:(map(.y)|add/$n*10000|round/10000), mid:(map(.m1)|add/$n*10000|round/10000), gap_pp:(100*$sr/$n*100|round/100), zc:(if $vg>0 then ($sr/($vg|sqrt)*100|round/100) else null end), brier:(map((.y-.m1)*(.y-.m1))|add/$n*1000000|round/1000000)}; <gate> | group_by(key) | map(max_by(.m1)) | map(.c = cls | .b = bk | .h = (if .d < "2026-12-15" then "H1" else "H2" end)) as $G | [ ($G | group_by([.s,.c,.b])[] | {s,c,b} + st + {h1:..., h2:...}), ($G | group_by([.s,.c])[] | . as $A | (length) as $N | {s,c,b:"ALL", ece_pp:(group_by(.b) | map((length/$N) * ((map(.y - .m1)|add/length)|fabs)) | add * 10000 | round / 100)} + st) ]' P
```

W3 (placed weekly), W3b (tickets), W5/W5b (boosters), W7/W7b (`*PROT`), W4 (Dabble) and W6 (NFL) bodies are as run in this session; their structure:

- W3: `map(select(<holdout>, graded, ask != null)) | y, lg, g | group_by(.lg) | map(.[0] + {copies:length}) | .c = cls | .w = wk | .pass = (.c != "prot_yes_lt96" and .sport != "cbb")`, then `st` (gap vs ask, game-clustered z, f, Brier vs ask, copies) by [w,c], [w,pass], pass, c and [w,sport] for passing legs.
- W3b: `group_by(.combo) | all legs graded with an ask | unique_by(ticker:side) | select(length >= 2 and ((.[0].ticket_won == true) == all hit))` (drops one single-row partial record whose stored ticket was a loss), then per ticket `miss`, `exp_miss = Σ(1 − ask)`, `claimed = Π ask`, `won`, `prot_lt96`, `cbb`, `dup_player` (two or more non-NCAAB legs with the same `player`), `clean = all three zero`. `z_poisson = (Σmiss − Σexp)/√Σexp`; `z_ticket` = mean(miss − exp)/SE across tickets.
- W4: non-NCAAB `player_*` gate legs, one per [date, player code] (max mid); per date: greedy by mid desc with per-game cap; `D3x_pool` cap = max(3, ⌈16/G⌉) with G = games on the date across NBA+NHL; `pool_nocap` cap 16; `D3_nba_only` NBA legs with its own G. `NO_SLIP` if fewer than 16 picked.
- W5: placed `TOTAL|SPREAD` legs, unique, by [sport, total/spread + side, ask ≥ 0.90 or not]. W5b: non-NCAAB total NO legs, all / one per game (safest = max ask, tightest = min ask) / ask ≥ 0.90.
- W6: `[inputs | select(.kind=="p" and .s >= 2022 and ((.s==2026 and .w >= 16)|not))]`, every rung with 0.85 ≤ `p2` ≤ 0.99 → {s, mk, g, pid, p, y, k}; buckets 0.85/0.90/0.93/0.96/0.99 by season and market; "top eligible rung" = per player-game the highest rung index with p2 in [0.85, 0.99], kept if p2 ≥ 0.90.
- W7: placed `PROT` legs, unique, first-copy ask buckets (< 0.85, 0.85–0.90, 0.90–0.93, 0.93–0.95, 0.95–0.96, 0.96–0.97, 0.97+) by sport, week (W3 Dec 15–21, W4 22–26) and market. W7b: legs with first-copy ask ≥ 0.96: `exp(Σ log ask)` = probability that all hit if the asks are right and legs independent.
