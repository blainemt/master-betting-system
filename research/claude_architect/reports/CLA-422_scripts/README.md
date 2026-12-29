# CLA-422 scripts: failure-mode and post-mortem review, drives and paint touches (NBA-06)

Written 2026-12-27 (PT), Claude Architect worker 5. Research only. Report:
`../cla-422_failure_mode_and_post_mortem_review_drives_and_paint_touches.md`.

## What ran

- `python3`, `duckdb` and `jq -f` are refused in the worker session. Every number came from single-line inline `jq`
  programs. The programs are listed below in run order, with absolute paths replaced by shorthand.
- Shorthand: `S/` = `/workspace/master-betting/research/claude_architect/reports/CLA-422_scripts/`,
  `R/` = `/workspace/master-betting/research/claude_architect/reports/`. Type the paths out in full; shell variables are refused.
- No SQLite database was opened. No result for a game dated 2026-12-27 or later was read (E1: `sealed` = 0 of 10,284 rows).
- The Python prototype exists only as a code block in report section 9.4 and was not executed.

## Files

| File | Rows | Content |
|---|---:|---|
| `tl_nba.jsonl` | 10,284 | E1. NBA ticket-legs of the 431 graded tickets in `R/CLA-295_scripts/full_audit_graded.jsonl`. Ticket fields: `tk`, `slate`, `res`, `nl`, `nnba`, `nm` (all-sport misses), `nv`, `nn`, `maxd`, `sealed`, `stake` (always 0.00 in the source, so use `R/CLA-410_scripts/tk_place.jsonl`). Leg fields: `i`, `t`, `sd`, `cls`, `st`, `gk`, `pk`, `rung`, `a`, `m` (= `a` on props), `o`, `y`, `d`. |
| `targets_tl.jsonl` / `targets_tl_ok.jsonl` | 2,171 / 2,167 | E2. One target per (date, game code, ticker player segment), resolved to an ESPN player by longest prefix (`lt: 4`). |
| `targets_team.jsonl` | 360 | E3b input. Away and home team targets for every game-line game (`lt: 5`). |
| `asof422.jsonl` | 9,745 | E3. CLA-233 stage B over `R/CLA-233_scripts/stage_a_pg.jsonl` + `targets_tl_ok.jsonl`. It adds `seg`, `tmo`/`opo`/`lgt` (team per-game means) and `act.reb`, and drops `ppd`, `opm`, `n`, `lg`. History rows (`lt: 0`) carry realized `act`. |
| `asof_team.jsonl` | 360 | E3b. Team as-of per game: own paint attempts, drives, shooting-foul trips, points; paint attempts, drives and points allowed. |
| `legs422.jsonl` | 10,284 | E4 panel: E1 joined to as-of player features `f`, opponent terms `of`, realized `act`, team terms `tmo` / `opo` / `gtot`. |
| `res_a1_terciles.jsonl` | 27 | A1: unique-leg hit vs ask by class × feature × tercile, game-clustered SE. |
| `res_a2_contrasts.jsonl` | 36 | A2: high − low contrasts by window (all, w1 ≤ Dec 13, w2 Dec 14–21, w3 Dec 22–26) and by stat. |
| `res_a3_mechanism.jsonl` | 4 | A3: realized minutes, drive, paint and whistle ratios by side × outcome. |
| `res_a4_counterfactual.jsonl` | 9 | A4: removal counterfactual per rule (misses and hits removed, tickets rescued, won tickets touched). |
| `res_a5_walkforward.jsonl` | 4 | A5: expanding walk-forward Brier (ask, class recalibration, flag recalibration). |
| `res_a7_gamelines.jsonl` | 7 | A7: game-line legs split at the median paint-matchup index. |

## Programs

### E1 (tl_nba.jsonl)

```
jq -c 'def mo: {"JAN":"01","FEB":"02","MAR":"03","APR":"04","MAY":"05","JUN":"06","JUL":"07","AUG":"08","SEP":"09","OCT":"10","NOV":"11","DEC":"12"}[.]; def dt: (capture("-(?<y>[0-9]{2})(?<m>[A-Z]{3})(?<d>[0-9]{2})") // null) | if . == null then null else "20" + .y + "-" + (.m|mo) + "-" + .d end; . as $T | ($T.legs | map(.t | dt)) as $ds | ($ds | map(select(. != null)) | max) as $mx | ($T.legs | map(select(.o == "miss")) | length) as $nm | ($T.legs | map(select(.o == "void")) | length) as $nv | ($T.legs | map(select(.o == null)) | length) as $nn | ($T.legs | map(select(.sp == "nba")) | length) as $nb | $T.legs | to_entries[] | .key as $i | .value | select(.sp == "nba") | {tk: $T.ticket, slate: $T.slate_date, res: $T.result, nl: $T.n_legs, nnba: $nb, nm: $nm, nv: $nv, nn: $nn, maxd: $mx, sealed: ($mx >= "2026-12-27"), stake: $T.stake_usd, i: $i, t, sd, cls, st, gk, pk, rung, a, m, o, y: (if .o == "hit" then 1 elif .o == "miss" then 0 else null end), d: (.t | dt)}' R/CLA-295_scripts/full_audit_graded.jsonl > S/tl_nba.jsonl
```

Printed: 10,284 rows, 0 sealed, 431 tickets (424 `no`, 6 `yes`, 1 `scalar`), dates 2026-10-16 to 2026-12-26, outcomes 8,719 hit / 1,487 miss / 78 void.

### E2 (targets_tl.jsonl)

`cat R/CLA-233_scripts/stage_a_pg.jsonl S/tl_nba.jsonl | jq -c -n '<program>' > S/targets_tl.jsonl`, then `jq -c 'select(.id != null)' S/targets_tl.jsonl > S/targets_tl_ok.jsonl`.

```
def kt: {"GS": "GSW", "NY": "NYK", "SA": "SAS", "UTAH": "UTA", "NO": "NOP", "WSH": "WAS"} as $M | ($M[.] // .); def ek: {"GSW": "GS", "NYK": "NY", "SAS": "SA", "UTA": "UTAH", "NOP": "NO", "WAS": "WSH"} as $M | ($M[.] // .); def clean: (explode | map(select(. != 39 and . != 8217 and . != 46)) | implode) | ascii_downcase; def sfx: map(select(length > 0)) | map(select(. != "jr" and . != "sr" and . != "ii" and . != "iii" and . != "iv")); def kpfx($t): (clean | split(" ") | sfx) as $k | (($t | kt) + ((($k[0] | .[0:1]) + ($k[1:] | join(""))) | ascii_upcase | gsub("[^A-Z]"; ""))); reduce inputs as $r ({pf: {}, P: {}}; if ($r | has("cls")) then (if $r.pk != null then .P[$r.d + "|" + ($r.gk | .[7:]) + "|" + $r.pk] = {sd: $r.d, gm: ($r.gk | .[7:]), seg: $r.pk} else . end) else .pf[($r.nm | kpfx($r.t))][$r.id] = {id: $r.id, nm: $r.nm, pos: $r.pos} end) | . as $S | ($S.pf | keys) as $K | $S.P[] | . as $p | ([$K[] | . as $k | select($p.seg | startswith($k)) | select(($p.seg | .[($k | length):]) | test("^([0-9]+|[A-Z]{1,2})?$"))] | sort_by(length) | last) as $best | (if $best == null then [] else ($S.pf[$best] | to_entries | map(.value)) end) as $c | ($p.seg | .[0:3]) as $kt3 | ($p.gm | .[0:3]) as $aw | ($p.gm | .[3:6]) as $hm | {tg: 1, lt: 4, g: ("TK|" + $p.gm), slate: $p.sd, id: (if ($c | length) == 1 then $c[0].id else null end), nm: (if ($c | length) == 1 then $c[0].nm else null end), seg: $p.seg, ncand: ($c | length), t: ((if ($p.seg | startswith($aw)) then $aw else $hm end) | ek), opp: ((if ($p.seg | startswith($aw)) then $hm else $aw end) | ek), ha: (if ($p.seg | startswith($aw)) then "away" else "home" end), pos: (if ($c | length) == 1 then $c[0].pos else "F" end), pos_known: (($c | length) == 1)}
```

Printed: 2,171 targets, 2,167 with one candidate (unresolved: `LACYNIEDERHAUSER14` ×3, `OKCJWILLIAMS8` ambiguous).

### E3 (asof422.jsonl)

`cat R/CLA-233_scripts/stage_a_pg.jsonl S/targets_tl_ok.jsonl | jq -s -c '<program>' > S/asof422.jsonl`. This is the CLA-233 `stage_b_asof.jq` body with these edits:
- the emitted row adds `seg: ($r.seg // null)`, plus `tmo` / `opo` / `lgt` per-game team means (5+ games);
- `f` drops `ppd`, and `o` drops `opm`;
- `act` adds `reb: $r.reb`;
- `n` and `lg` are not emitted.

The accumulation part (`reduce $H[] …` and the team `reduce`) is unchanged. Reconstruct it from `R/CLA-233_scripts/stage_b_asof.jq` and apply the edits above. The feature formulas for `drive36`, `paint36`, `sfd36`, `rim36`, `apa36`, `dfr`, `pshare`, `mup`, the `_l10` variants, `opa`, `odrv` and `osf` are character-for-character the CLA-233 ones.

Printed: 9,745 rows. Running the unfiltered targets file stops with "Cannot index object with null" because of the 4 unresolved targets, so filter first.

### E3b (asof_team.jsonl)

Team targets: `jq -s -c '<program>' S/tl_nba.jsonl > S/targets_team.jsonl`:

```
def ek: {"GSW": "GS", "NYK": "NY", "SAS": "SA", "UTA": "UTAH", "NOP": "NO", "WAS": "WSH"} as $M | ($M[.] // .); map(select(.cls == "game_line") | {d, gm: (.gk | .[7:])}) | unique | .[] | . as $x | ($x.gm | .[0:3] | ek) as $a | ($x.gm | .[3:6] | ek) as $h | ({tg: 1, lt: 5, g: ("TM|" + $x.gm), slate: $x.d, id: ("TEAM_" + $a), nm: $a, seg: ($x.gm | .[0:3]), t: $a, opp: $h, ha: "away", pos: "T", pos_known: false}, {tg: 1, lt: 5, g: ("TM|" + $x.gm), slate: $x.d, id: ("TEAM_" + $h), nm: $h, seg: ($x.gm | .[3:6]), t: $h, opp: $a, ha: "home", pos: "T", pos_known: false})
```

Team as-of: `cat R/CLA-233_scripts/stage_a_pg.jsonl S/targets_team.jsonl | jq -s -c '<program>' > S/asof_team.jsonl`:

```
map(if .tg == 1 then . else . + {ptt: (.c.pfa + .c.sftp2)} end) | group_by(.slate) as $S | foreach $S[] as $grp ({T: {}, L: {tg: 0, pfa: 0, drv: 0, sft: 0, pts: 0}, emit: []}; . as $st | $st.L as $L | .emit = [$grp[] | select(.tg == 1) | . as $r | ($st.T[$r.opp]) as $o | ($st.T[$r.t]) as $me | {g: $r.g, slate: $r.slate, t: $r.t, opp: $r.opp, ha: $r.ha, seg: $r.seg, lt: 5, team_gms: ($me.g // 0), opp_gms: ($o.g // 0), tmo: (if ($me.g // 0) >= 5 then {pfa: ($me.pfa / $me.g), drv: ($me.drv / $me.g), sft: ($me.sft / $me.g), opfa: ($me.opfa / $me.g), odrv: ($me.odrv / $me.g), pts: ($me.pts / $me.g), opts: ($me.opts / $me.g)} else null end), opo: (if ($o.g // 0) >= 5 then {pfa: ($o.pfa / $o.g), drv: ($o.drv / $o.g), sft: ($o.sft / $o.g), opfa: ($o.opfa / $o.g), odrv: ($o.odrv / $o.g), pts: ($o.pts / $o.g), opts: ($o.opts / $o.g)} else null end), lgt: (if $L.tg > 0 then {pfa: ($L.pfa / $L.tg), drv: ($L.drv / $L.tg), sft: ($L.sft / $L.tg), pts: ($L.pts / $L.tg)} else null end)}] | ($grp | map(select((.tg // 0) != 1))) as $H | ($H | group_by(.g + "|" + .t) | map({g: .[0].g, t: .[0].t, opp: .[0].opp, tm: .[0].tm, otm: .[0].otm, pts: (map(.pts) | add)})) as $TG | ($TG | reduce .[] as $x ({}; .[$x.g + "|" + $x.opp] = $x.pts)) as $OP | (reduce $TG[] as $x (.; .T[$x.t] as $tt | .T[$x.t] = {g: (($tt.g // 0) + 1), pfa: (($tt.pfa // 0) + $x.tm.pfa), drv: (($tt.drv // 0) + $x.tm.drv), sft: (($tt.sft // 0) + $x.tm.sft), opfa: (($tt.opfa // 0) + $x.otm.pfa), odrv: (($tt.odrv // 0) + $x.otm.drv), pts: (($tt.pts // 0) + $x.pts), opts: (($tt.opts // 0) + ($OP[$x.g + "|" + $x.t] // 0))} | .L.tg += 1 | .L.pfa += $x.tm.pfa | .L.drv += $x.tm.drv | .L.sft += $x.tm.sft | .L.pts += $x.pts)); .emit[])
```

### E4 (legs422.jsonl)

`cat S/asof422.jsonl S/asof_team.jsonl S/tl_nba.jsonl | jq -c -n '<program>' > S/legs422.jsonl`:

```
def ek: {"GSW": "GS", "NYK": "NY", "SAS": "SA", "UTA": "UTAH", "NOP": "NO", "WAS": "WSH"} as $M | ($M[.] // .); reduce inputs as $r ({A: {}, H: {}, TM: {}, TR: {}, L: []}; if ($r | has("cls")) then .L += [$r] elif $r.lt == 5 then .TM[$r.g + "|" + $r.seg] = $r elif $r.lt == 4 then .A[$r.slate + "|" + ($r.g | .[3:]) + "|" + $r.seg] = $r elif $r.lt == 0 then .H[$r.slate + "|" + $r.id] = $r.act else . end) | . as $S | $S.L[] | . as $l | ($l.gk | .[7:]) as $gm | ($l.t | split("-") | last) as $last | (if $l.pk != null then ($S.A[$l.d + "|" + $gm + "|" + $l.pk] // null) else null end) as $A | (if $A != null then ($S.H[$l.d + "|" + $A.id] // null) else null end) as $act | ($last | capture("^(?<tm>[A-Z]+)?(?<k>[0-9.]+)?$") // {tm: null, k: null}) as $cp | (if $l.pk != null then ($l.pk | .[0:3]) elif ($cp.tm != null and ($cp.tm | length) == 3) then $cp.tm else null end) as $tm3 | ($S.TM["TM|" + $gm + "|" + ($tm3 // "")] // null) as $T | ($S.TM["TM|" + $gm + "|" + (if $tm3 == ($gm | .[0:3]) then ($gm | .[3:6]) else ($gm | .[0:3]) end)] // null) as $TO | {tk: $l.tk, i: $l.i, d: $l.d, gm: $gm, res: $l.res, nl: $l.nl, nmiss: $l.nm, nv: $l.nv, stake: $l.stake, cls: $l.cls, st: $l.st, sd: $l.sd, t: $l.t, pk: $l.pk, k: (if $l.pk != null then ($last | tonumber? // null) else ($cp.k | if . == null then null else tonumber end) end), a: $l.a, m: $l.m, o: $l.o, y: $l.y, team: (if $tm3 == null then null else ($tm3 | ek) end), id: ($A.id // null), pnm: ($A.nm // null), pos: ($A.pos // null), gms: ($A.gms // null), pm: ($A.pm // null), f: ($A.f // null), of: ($A.o // null), act: $act, tmo: (if $l.pk != null then ($A.tmo // null) else ($T.tmo // null) end), opo: (if $l.pk != null then ($A.opo // null) else ($TO.tmo // null) end), gtot: (if ($l.pk == null and $T == null) then ($S.TM["TM|" + $gm + "|" + ($gm | .[0:3])] | {a: .tmo, h: .opo}) else null end), lgt: (($A.lgt // $T.lgt) // null)}
```

Coverage printed: 9,043 player-prop ticket-legs, 8,808 with `f`, 8,470 with 5+ games, 5,430 with `act` (5,101 of 5,901 before Dec 22, and 329 of 3,142 from Dec 22 on); 1,241 game lines, 801 with team terms, 344 totals with both teams.

Note on `opo` for game lines: it holds the *opponent's own* `tmo` (paint attempts made and allowed per game). For player props it is the opponent block computed in E3.

### A1 to A7

The A1–A5 and A7 programs read `S/legs422.jsonl` with `jq -s -c`; A6, the miss-mode and the stack counts print to the terminal and were not saved. Universe checks read `R/CLA-233_scripts/legs233.jsonl` (filter `.side == "no" and .w < 0.05 and .ask >= 0.85 and .f != null and .gms >= 5`). The Dabble check reads `R/CLA-233_scripts/dabble233.jsonl`. The exact programs are the ones in this session's transcript. Their shared helpers:

```
def tb($x; $a; $b): if $x == null then null elif $x < $a then "lo" elif $x < $b then "mid" else "hi" end;
def cs(f; kf): length as $n | ((map(f) | add) / $n) as $m | (group_by(kf) | map((map(f) | add) - length * $m)) as $d | ($d | length) as $C | {n: $n, m: $m, se: (if $C > 1 then (((($d | map(. * .) | add) * $C / ($C - 1)) | sqrt) / $n) else null end), C: $C};
def lg: (if . < 0.01 then 0.01 elif . > 0.99 then 0.99 else . end) | (. / (1 - .)) | log; def sg: 1 / (1 + ((0 - .) | exp));
def sh($xs): if ($xs | length) >= 20 then ((((($xs | map(.y) | add) + 2) / (($xs | length) + 4)) | lg) - (($xs | map(.a) | add / length) | lg)) else 0 end;
```

Unique legs everywhere: `map(select(.f != null and .gms >= 5 and .y != null and .a != null)) | group_by(.t + "|" + .sd) | map(.[0] + {a: (map(.a) | sort | .[length / 2 | floor])})`.

A5 walk-forward: for each leg date D, `$tr` = universe legs with `.d < D`. `p1 = sg(lg(ask) + sh($tr))`, and `p2 = sg(lg(ask) + sh($tr | flagged-or-not like the leg))`. The test window is `.d >= "2026-12-14"`. The DM statistic is `cs((y - p2)^2 - (y - p1)^2; .d)`, and the same with `.d + .gm`.

Miss-mode precedence (A3b): YES `ms < 0.8` → MIN_SHORT, `pr < 0.6` → PAINT_COLLAPSE, `dr < 0.5` → DRV_COLLAPSE, else OTHER. NO `ms > 1.15` → MIN_LONG, `wr > 2` → WHISTLE_SPIKE, `dr > 1.5` → DRV_SPIKE, `pr > 1.4` → PAINT_SPIKE, else OTHER. Here `ms = act.min / pm`, `dr = act.drv / (f.drive36 * act.min / 36)`, and `pr` and `wr` use `act.ptt` / `f.paint36` and `act.sft` / `f.sfd36` in the same way.

## Traps met

- jq: a `def` that reads `.` cannot be called from a context whose input is the whole array (A4 first attempt: "Cannot index array with string cls"). Pass the rule name as `$rn` and evaluate it per leg.
- jq: `map(select(c)) | length / length` is always 1. Write `(map(select(c)) | length) / length`.
- jq: object keys like `late: .[0].d >= "…"` need parentheses around the comparison.
- `full_audit_graded.jsonl` `stake_usd` is 0.00 on every ticket. Use `CLA-410_scripts/tk_place.jsonl` (matched 431 of 431).
- The audit's prop `m` equals `a`, so this panel has no independent mid. Use the tracker panel for mid comparisons.
- Removal-only rescues are hindsight-free: see report section 4.3.
