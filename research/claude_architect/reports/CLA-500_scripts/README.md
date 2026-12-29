# CLA-500 scripts (cross-sport transfer: catchable target rate)

Everything numeric in the report was computed with inline `jq` (one line, no apostrophes). `python3` is refused in this runner, so `conv_decomp_shadow.py` and its tests are **unexecuted**. No database was opened. Inputs are existing sibling extracts plus the ESPN NCAAF summaries in `data/raw/cfb/summary/*[0-9].json` (read by explicit glob, not a recursive scan).

## Holdout note

The NCAAF pass-play extract first included 56 plays from one game dated 2026-12-27 (UTC). Those rows were never used in any analysis (every downstream program filters `d < "2026-12-27"`), and `cfb_pass_plays.jsonl` was overwritten with the pre-Dec-27 rows only. `cfb_pass_plays_pre27.jsonl` is an identical copy (a `mv` was refused, so it could not be removed). The first summary pass, run before the filter, printed aggregate completion counts that included that game; nothing else was looked at.

## Files

| File | What it is | Built by |
|---|---|---|
| `nhl_floor_legs.jsonl` | 4,296 NHL SOG floor legs (rungs 1–4, production v3 P ≥ 0.80) with as-of on-net share `cv = 1 − bh − mh` and tercile from tune-window cuts | P1 |
| `res_nhl_tail_ceiling.jsonl` | Test-window right-tail YES (P 0.05–0.35, rungs 2–6) and NO ceilings (P ≥ 0.85) by tercile | P3 |
| `res_nhl_tail_by_window.jsonl` | Right-tail YES (rungs 3–6) by tune / Nov / Dec windows | P4 |
| `cfb_pass_plays.jsonl` | 19,477 NCAAF pass plays (313 games, Oct 27–Dec 26 UTC dates) with target name, result, defended, hurried | P5 |
| `cfb_rg.jsonl` | 5,220 receiver-games with strictly prior cumulative targets `pt` and catches `pc` | P6 |
| `res_cfb_terciles.json`, `res_cfb_vs_rpg.json`, `res_cfb_baselines.jsonl` | NCAAF tercile and baseline comparisons | P8–P10 |
| `nhl_asof_goals.jsonl` | NHL skater-games from Nov 15 with as-of games, SOG, goals (strictly prior dates) | P11 |
| `nhl_goal_no_legs.jsonl` | 185 unique priced placed `KXNHLGOAL` NO legs (Dec 8–22) joined to as-of shooting | P12 |
| `res_nhl_goal_no_by_finishing.json`, `res_nhl_goal_ask_vs_models.json` | NO-goal legs vs ask and vs two models by finishing-luck tercile | P13, P14 |
| `res_nba_3p_baselines.json` | NBA threes: raw rate vs 3PA × shrunk 3P% (k = 200) by 3P% tercile | P15 |
| `nba_threes_legs.jsonl`, `res_nba_threes_vs_mid.json` | 2,602 Kalshi NBA threes legs (Dec 3–25) joined to as-of 3P%, hit vs mid | P16, P17 |
| `res_nhl_team_shpct_totals.json` | NHL game totals vs goals-rate and shots × league baselines by combined as-of shooting % | P18 |
| `conv_decomp_shadow.py`, `test_conv_decomp_shadow.py` | Shadow prototype, schema `cla500.conv.v1` (unexecuted) | hand-written |

## Programs (as run; working directory `research/claude_architect/reports` unless the path is absolute)

P1 NHL floor legs:
```
jq -c -s '[.[] | select(.f.bh != null and .f.mh != null) | (1 - .f.bh - .f.mh) as $cv | (if $cv < 0.4517494212319028 then "T1low" elif $cv < 0.511319020079832 then "T2mid" else "T3high" end) as $t | . as $r | range(1;5) as $k | ($r.sp | to_entries | map(select(.key >= $k) | .value) | add) as $p | select($p >= 0.80) | {d: $r.d, w: (if $r.d < "2026-11-08" then "tune" else "test" end), k: $k, t: $t, cv: $cv, p: $p, y: (if $r.s >= $k then 1 else 0 end), band: (if $p >= 0.90 then "90+" else "80-90" end), ah: $r.f.ah, id: $r.id, pl: $r.p}] | .[]' CLA-068_scripts/joined.jsonl > CLA-500_scripts/nhl_floor_legs.jsonl
```
Tercile cuts (P0) are the 1/3 and 2/3 order statistics of `cv` over the tune window (`d < 2026-11-08`, 3,269 rows).

P2 floor summary (date-clustered gap of hit minus production P):
```
jq -s -c 'def se: (group_by(.d) | map({n: length, g: (map(.y - .p) | add)})) as $D | ($D|map(.n)|add) as $N | ($D|map(.g)|add/$N) as $m | {m: $m, se: (($D | map(pow(.g - $m*.n; 2)) | add) | sqrt / $N)}; group_by([.w, .band, .t]) | map({w: .[0].w, band: .[0].band, t: .[0].t, n: length, hit: (map(.y)|add/length*1000|round/10), pbar: (map(.p)|add/length*1000|round/10), gap_pp: ((se.m)*1000|round/10), se_pp: ((se.se)*1000|round/10)})[]' CLA-500_scripts/nhl_floor_legs.jsonl
```

P3/P4: same structure over `CLA-068_scripts/joined.jsonl`, emitting `tailYES` (P(SOG ≥ k) in [0.05, 0.35)) and `ceilNO` (1 − P ≥ 0.85) rows per rung; P4 restricts to rungs 3–6 and splits windows tune / testNov (< Dec 1) / testDec.

P5 NCAAF pass plays:
```
cat /workspace/master-betting/data/raw/cfb/summary/*[0-9].json | jq -c '(.header.id) as $g | (.header.competitions[0].date[0:10]) as $d | (.drives.previous // [])[] | (.team.abbreviation) as $tm | .plays[]? | .text as $x | select($x != null and ($x | test(" pass (complete|incomplete|intercepted)"))) | ([$x | capture(" (?:to|for) #(?<n>[0-9]+) (?<r>[A-Z][A-Za-z.-]+)")] | first) as $c | {g: $g, d: $d, tm: $tm, r: ($c.r // null), res: (if ($x|test("pass complete")) then "C" elif ($x|test("intercepted")) then "I" else "N" end), pd: ($x | test("broken up|defended|deflected|batted"; "i")), hu: ($x | test("hurried|pressure"; "i")), ta: ($x | test("thrown away|throw away"; "i"))}'
```
(then filtered to `d < "2026-12-27"`). The regex reads "B.Brown pass complete ... to #8 C.Neptune"; interceptions mostly carry no target (487 of 498). A target name is "initial.surname" within an offense, so two same-initial teammates would merge (not checked).

P6 receiver-games, as-of counts:
```
jq -s -c '[.[] | select(.d < "2026-12-27" and .r != null)] | group_by([.tm, .r, .g]) | map({tm: .[0].tm, r: .[0].r, g: .[0].g, d: .[0].d, t: length, c: (map(select(.res == "C"))|length), pd: (map(select(.pd))|length)}) | group_by([.tm, .r]) | map(sort_by(.d) | . as $a | range(0; length) as $i | $a[$i] + {k: $i, pt: ([$a[0:$i][] | .t] | add // 0), pc: ([$a[0:$i][] | .c] | add // 0)}) | .[]' CLA-500_scripts/cfb_pass_plays.jsonl
```
Strictly prior: game i uses games 0..i−1 of the same receiver (one game per team per date).

P7 split-half reliability (odd vs even games, ≥ 12 targets each half): correlation of catch rate and of targets per game; see report §3.2.

P8–P10 NCAAF terciles: shrunk catch rate `cs = (pc + 20·lg)/(pt + 20)`, `lg = 0.6244`; rows `k ≥ 2` (and `k ≥ 3`) and `pt ≥ 10`; ratio of realised receptions to each baseline with a date-clustered ratio SE `sqrt(Σ_d (o_d − R e_d)²)/Σ_d e_d`. Baselines: raw receptions per game `pc/k`; `pt/k × cs`; `pt/k × lg`.

P11 NHL as-of goals: per player, sorted by date, cumulative SOG/goals before each game (`games.jsonl` from CLA-068); key = first initial + surname letters, uppercase.

P12 join: ticker player segment with digits removed, then the remainder after dropping 2 or 3 leading team letters must match exactly one key on that date; rung = ticker suffix. 185 of 189 unique priced NO legs joined; `y` agrees with `goals < rung` on all 185.

P13/P14: finishing luck `fl = (G − S·lg_pos)/n` (goals per game above shots × position league shooting %, `lg_F`, `lg_D` from the same table); terciles within the 168 rung-1 legs. Models: `p_raw = exp(−G/n)`, `p_dec = exp(−(S/n)·sh_k)` with `sh_k = (G + 200·lg)/(S + 200)`, `p_lg = exp(−(S/n)·lg)`.

P15 NBA threes baseline, `CLA-067_scripts/pg.jsonl`: per player (letters-only lowercase name), cumulative 3PM/3PA before each game with minutes > 0; rows with ≥ 5 prior games and ≥ 30 prior 3PA; cuts on raw as-of 3P% at 0.3243 / 0.3846 (pooled order statistics of the feature, no outcomes used).

P16/P17 NBA threes legs: `CLA-053_scripts/nba_panel_box.jsonl` rows with `market == player_threes` and both bid and ask, joined on `gid | name key`; mid = (ask + bid)/2; `y` agrees with the box (0 mismatches). Gaps are date- and game-clustered.

P18 NHL team totals: per game, both teams' as-of SOG for/against and goals for/against from player sums (shootout goals excluded); baselines `goals-rate = (GF_h + GA_a + GF_a + GA_h)/2` per game and `shots × league = (SF_h + SA_a + SF_a + SA_h)/2 × 0.1142`; terciles on combined as-of shooting % of both teams' games; games from Nov 8 with ≥ 10 prior games per team.
