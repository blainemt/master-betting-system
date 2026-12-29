# CLA-427 scripts: failure-mode and post-mortem review, referee crew whistle rate

Built 2026-12-27, 21:59–22:30 PT, by Claude Architect worker 7. Report:
`../cla-427_failure_mode_and_post_mortem_review_referee_crew_whistle_rat.md`.

Python was refused in this runner (`python3 -c "print(1)"` needs approval). Every number came from the inline jq
programs below, pasted between single quotes. No database was opened, no production file edited, no network call made.
Newest result read: slate date 2026-12-26. Nothing from the sealed Dec 27+ holdout was opened.

`R` = `/workspace/master-betting/research/claude_architect/reports`, `S` = this folder. Paths in the real commands were
absolute (the runner refuses `$VAR` redirects).

## Files

| File | Rows | What it is |
|---|---:|---|
| `gt.jsonl` | 955 | game table: NBA 352 (344 post-game-crew as-of rows to Dec 25 + 8 pregame Dec 26), NHL 603 (477 rated as-of rows to Dec 22, 115 unrated, 11 pregame Dec 26). Fields `sp, d, tok, a, h` (Kalshi team codes), `z` (season-centred crew whistle z), `zsrc`, NBA `ew/ef/et` (realised whistle, FTA and points residuals vs league), NHL `ppo60` (realised power-play chances per 60) |
| `tl427.jsonl` | 13,921 | every NBA and NHL ticket-leg of `R/CLA-305_scripts/ticket_legs_rung.jsonl` with `gseg, cls, gid, z, zsrc, bk (HIGH/MID/LOW/UNK), sg (whistle sign), ew, ef, ppo60` |
| `tl_other.jsonl` | 4,281 | the other sports' ticket-legs, `bk: "NA"` (needed so ticket outcomes use every leg) |
| `tl_all.jsonl` | 18,202 | `tl427` + `tl_other`: the full 561-ticket ledger, Sep 23 – Dec 26 |
| `cf_tickets.json` | 1 | two-sided ticket counterfactuals for rules R1–R6 (section 5 of the report) |
| `shadow_pm427_legs_through_20261226.jsonl` | 7,675 | **shadow post-mortem rows**, schema `cla427.crew_whistle.pm_leg.v1`, one per unique NBA/NHL leg-side |

## Feature definitions (fixed before looking at outcomes; inherited from CLA-238 / CLA-246 / CLA-333)

- `z`: crew whistle index centred and scaled on rated games of the current season strictly before the slate date.
  NBA: fouls per 48 residual, shrink K 100 (CLA-238 stage B). NHL: power-play chances per 60, K 100, carry 0.6 (CLA-246 stage B).
- `bk`: HIGH if z >= +1.0, LOW if z <= -1.0, MID otherwise, UNK if no rated crew row.
- `sg` (whistle sign, pre-registered by mechanism, +1 = more whistles help the leg):
  NBA PTS, PRA, TOTAL, TEAMTOTAL, 1HTOTAL, 1QTOTAL: +1 YES, -1 NO. NBA AST: -1 YES, +1 NO. Everything else 0.
  NHL PTS, GOAL, AST, TOTAL, TEAMTOTAL: +1 YES, -1 NO. Everything else 0.
- Crew direction: HEAD if sg*z <= -1, TAIL if sg*z >= +1, NEUT otherwise, NOSIGN if sg = 0, UNK if no crew.
- Realised direction (post-game only, used for attribution, never as a feature): NBA WRONG if sg*ef <= -4 FTA, RIGHT if >= +4;
  NHL WRONG if (sg = +1 and ppo60 <= 4) or (sg = -1 and ppo60 >= 6), RIGHT for the mirror image (the tercile cuts of placed legs).

## Programs (bodies run inline, single line each)

### 1. Game table (`gt.jsonl`)
```
cat R/CLA-238_scripts/crew_nba.jsonl R/CLA-341_scripts/gz.jsonl R/CLA-246_scripts/games_all.jsonl R/CLA-238_scripts/shadow_crew_games_dec2026.jsonl R/CLA-246_scripts/shadow_ref_games_dec2026.jsonl | jq -n -c '
def tok($d): ($d[2:4]) + (["JAN","FEB","MAR","APR","MAY","JUN","JUL","AUG","SEP","OCT","NOV","DEC"][($d[5:7]|tonumber)-1]) + $d[8:10];
def nba: {"GS":"GSW","NY":"NYK","SA":"SAS","NO":"NOP","UTAH":"UTA","WSH":"WAS"}[.] // .;
def nhl: {"LAK":"LA","NJD":"NJ","SJS":"SJ","TBL":"TB","UTAH":"UTA"}[.] // .;
reduce inputs as $r ({nba:[], gz:{}, gm:{}, snba:[], snhl:[]};
  if ($r.schema_version // "" | startswith("cla238")) then (if $r.sport=="NBA" and $r.slate_date=="2026-12-26" then .snba += [$r] else . end)
  elif ($r.schema_version // "" | startswith("cla246")) then .snhl += [$r]
  elif ($r.sp=="nba" and ($r.d // "") >= "2026-10-01" and $r.zw != null) then .nba += [$r]
  elif ($r.src=="game" and ($r.d // "") >= "2026-10-01") then .gm[$r.gid] = $r
  elif ($r.rated != null and ($r.d // "") >= "2026-10-01" and $r.src != "game") then .gz[$r.gid] = $r
  else . end)
| ( (.nba[] | {sp:"nba", d, tok: tok(.d), a: (.a|nba), h: (.h|nba), z: .zw, zsrc: "postgame_crew_asof", ew, ef, et, w, gid}),
    (.snba[] | select(.rated) | {sp:"nba", d: .slate_date, tok: tok(.slate_date), a: (.away|nba), h: (.home|nba), z: .cw_z, zsrc: "pregame_snapshot", ew: null, ef: null, et: null, w: null, gid: .event_id}),
    (. as $s | $s.gz | to_entries[] | .value as $g | ($s.gm[$g.gid] // null) as $m | select($m != null) | {sp:"nhl", d: $g.d, tok: tok($g.d), a: ($m.a|nhl), h: ($m.h|nhl), z: $g.z, zsrc: (if $g.rated then "postgame_crew_asof" else "unrated" end), ppo60: $g.y, tot: $g.tot, gid: $g.gid}),
    (.snhl[] | select(.slate_date >= "2026-12-23") | {sp:"nhl", d: .slate_date, tok: tok(.slate_date), a: (.away|nhl), h: (.home|nhl), z: .ref_z, zsrc: "pregame_snapshot", gid: .event_id}) )' > S/gt.jsonl
```
Note: `tot` is in `gt.jsonl` but was not carried into `tl427.jsonl` (the join copies `ppo60` only).

### 2. Leg join (`tl427.jsonl`)
```
cat S/gt.jsonl R/CLA-305_scripts/ticket_legs_rung.jsonl | jq -n -c '
def tok($d): ...same as above...;
def sh($d; $k): (($d + "T12:00:00Z" | fromdateiso8601) + 86400 * $k | todate | .[0:10]);
def cls($sr): ($sr | sub("PROT";"")) as $b | if ($b|test("^KXNBA")) then ($b|sub("^KXNBA";"")) elif ($b|test("^KXNHL")) then ($b|sub("^KXNHL";"")) else $b end;
def sgn($sp; $c; $s): (if $s=="yes" then 1 else -1 end) as $y | if $sp=="nba" then (if ($c=="PTS" or $c=="PRA" or $c=="TOTAL" or $c=="TEAMTOTAL" or $c=="1HTOTAL" or $c=="1QTOTAL") then $y elif $c=="AST" then (0 - $y) else 0 end) else (if ($c=="PTS" or $c=="GOAL" or $c=="AST" or $c=="TOTAL" or $c=="TEAMTOTAL") then $y else 0 end) end;
reduce inputs as $r ({g:{}, out:[]};
  if $r.tk == null then (.g[$r.sp + "|" + $r.tok + $r.a + $r.h] = $r | .g[$r.sp + "|" + $r.tok + $r.h + $r.a] = $r)
  elif ($r.sp=="nba" or $r.sp=="nhl") then ($r.m | split("-")) as $p | ($p[1]) as $seg | ($seg[0:7]) as $t | ($seg[7:]) as $tm
    | (if ($t|test("^[0-9]{2}[A-Z]{3}[0-9]{2}")) then ("20" + $t[0:2] + "-" + ({"JAN":"01",...,"DEC":"12"}[$t[2:5]]) + "-" + $t[5:7]) else null end) as $gd
    | (.g[$r.sp + "|" + $seg] // (if $gd then (.g[$r.sp + "|" + tok(sh($gd; -1)) + $tm] // .g[$r.sp + "|" + tok(sh($gd; 1)) + $tm]) else null end)) as $gm
    | cls($p[0]) as $c
    | .out += [$r + {gseg: $seg, gd: $gd, cls: $c, gid: ($gm.gid // null), z: ($gm.z // null), zsrc: ($gm.zsrc // "no_game_row"), dshift: (if $gm == null then null elif $gm.tok == $t then 0 else 1 end), ew: ($gm.ew // null), ef: ($gm.ef // null), et: ($gm.et // null), ppo60: ($gm.ppo60 // null), sg: sgn($r.sp; $c; $r.s), bk: (if ($gm.z // null) == null or ($gm.zsrc // "") == "unrated" then "UNK" elif $gm.z >= 1 then "HIGH" elif $gm.z <= -1 then "LOW" else "MID" end)}]
  else . end) | .out[]' > S/tl427.jsonl
jq -c 'select(.sp != "nba" and .sp != "nhl") + {bk: "NA", z: null, sg: 0, cls: (.m|split("-")[0]), gid: (.m|split("-")[1])}' R/CLA-305_scripts/ticket_legs_rung.jsonl > S/tl_other.jsonl
cat S/tl427.jsonl S/tl_other.jsonl > S/tl_all.jsonl
```
Check values: NBA 10,206 legs (HIGH 1,303, MID 4,906, LOW 1,446, UNK 2,551: 2,551 have no game row because ESPN
summaries for Nov 18–30, Dec 22 and Dec 23 are missing); NHL 3,715 (HIGH 336, MID 1,705, LOW 561, UNK 1,113, all
UNK are unrated early-season crews). No date-shift matches were needed (`dshift` 0 on every matched leg).

### 3. Clustered calibration helper (used in every pass)
```
def cse(rows): (rows|length) as $n | if $n==0 then {n:0} else (rows|map(.y - .a)|add/$n) as $d
  | (rows|group_by(.gid)|map((map(.y - .a)|add) - (length*$d))|map(.*.)|add) as $v
  | {n:$n, g:(rows|map(.gid)|unique|length), hit:((rows|map(.y)|add/$n*1000|round)/10), ask:((rows|map(.a)|add/$n*1000|round)/10),
     diff:(($d*1000|round)/10), se:((($v|sqrt)/$n*1000|round)/10)} end;
```
Unique legs: `map(select(.a != null)) | group_by(.m + .s) | map(.[0])`. Game-clustered SE of the mean (hit − ask).
UNK NBA legs share `gid: null`, so their SE prints 0; ignore it.

### 4. Ticket counterfactuals (`cf_tickets.json`)
Rule predicates (`rule($k)`):
- R1_nhl_head: `.sp=="nhl" and .bk!="UNK" and .sg!=0 and .sg*.z <= -1`
- R2_nba_pts_yes_low: `.sp=="nba" and .bk=="LOW" and (.cls=="PTS" or .cls=="PRA") and .s=="yes"` (CLA-333 `W1` as a veto)
- R3_head_both: rated, `.sg!=0 and .sg*.z <= -1`, both sports
- R4_extreme_15: rated, `|z| >= 1.5`, any leg
- R5_nhl_total_no_high: `.sp=="nhl" and .cls=="TOTAL" and .s=="no" and .bk=="HIGH"` (BP-88 analogue)
- R6_nba_high_any: `.sp=="nba" and .bk=="HIGH"` (post hoc, from the bucket table)

Per ticket: `won` = every leg `y == 1`; `rescued` = lost, every miss flagged, and at least 2 legs left; `emptied` = fewer
than 2 legs left; `net` = stake / product(remaining asks, null ask -> 1) − stake (fees ignored; an upper bound when
asks are null). `won_touched_pay_drop` = stake/∏(all asks) − stake/∏(remaining asks) summed over won tickets.

### 5. Walk-forward (signed offset-logit, and two haircut variants)
Blocks by slate date: 1 ≤ Nov 30, 2 Dec 1–10, 3 Dec 11–18, 4 Dec 19–26. Expanding window: fit on blocks < k, score block k.
```
def lg(p): (p/(1-p))|log; def sig(x): 1/(1+((0-x)|exp));
def fit(rows): reduce range(25) as $i (0; . as $b | (rows|map(sig(lg(.a) + $b*.x))) as $p
  | ([rows, $p] | transpose | map(.[0].x * (.[0].y - .[1])) | add) as $g
  | ([rows, $p] | transpose | map(.[0].x * .[0].x * .[1] * (1 - .[1])) | add) as $h | if $h > 0 then $b + $g/$h else $b end);
```
`x = sg*z` (0 for UNK or sg 0), ask clipped to [0.01, 0.99]. Pooled gain = mean over test legs of
(Brier at ask − Brier with term), game-clustered SE. Haircut variants: HIGH-bucket mean (y − a) from earlier blocks added to
HIGH legs; extreme (|z| ≥ 1) minus MID mean (y − a) from earlier blocks added to extreme legs, NBA 85c+ only.

### 6. Shadow post-mortem rows
One row per unique NBA/NHL leg-side; see the report section 10 for the schema. Built from `tl_all.jsonl` by the
program in the report appendix (identical body).

## Golden values

| Check | Value |
|---|---|
| tickets / won (every leg hit) / exactly one miss | 561 / 10 / 40 |
| NBA unique priced placed legs, all | 5,077, hit 86.4% vs ask 86.5% |
| NHL unique priced placed legs, all | 1,373, hit 85.0% vs ask 84.4% |
| NBA walk-forward signed term, pooled gain | −0.00012 ± 0.00010 (3,428 legs, 93 games) |
| NHL walk-forward signed term, pooled gain | +0.00026 ± 0.00056 (817 legs, 69 games); Dec 26 alone −0.00535 |
| shadow rows / misses by cause | 7,675 / WHISTLE_CONSISTENT 42, CREW_PREDICTED_NOT_REALIZED 47, WHISTLE_UNPREDICTED 201, NOT_WHISTLE 240, NOSIGN 469, CREW_UNKNOWN 156 |
