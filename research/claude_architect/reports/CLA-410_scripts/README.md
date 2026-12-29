# CLA-410 scripts: failure-mode and post-mortem review, opponent blitz rate and QB response (NFL-05)

Written 2026-12-27 (PT), Claude Architect worker 5. Research only. Report:
`../cla-410_failure_mode_and_post_mortem_review_opponent_blitz_rate_and.md`.

## What ran and what did not

- `python3` was refused in this session (`python3 -c "print(1)"` returned "requires approval").
  Every number came from the single-line `jq` programs below, run from the shell with absolute paths.
- `cla410_postmortem.py` and `test_cla410_postmortem.py` were written but **not executed**. The test
  file carries the values the `jq` programs printed, so its first run is the parity check of the port.
- No SQLite database was opened. No result for a game dated 2026-12-27 or later was read:
  every ticket used has all of its legs (all sports) dated before 2026-12-27 by ticker date token (E1 prints `sealed: 0`).

Path shorthand below: `S/` = `/workspace/master-betting/research/claude_architect/reports/CLA-410_scripts/`,
`R/` = `/workspace/master-betting/research/claude_architect/reports/`. In the commands as run the paths were
written out in full; replace the shorthand before pasting.

## Files

| File | Rows | What it is |
|---|---:|---|
| `tl_nfl.jsonl` | 2,422 | E1. One row per NFL ticket-leg of the 202 graded tickets in `R/CLA-295_scripts/full_audit_graded.jsonl` (ticket result, miss/void/null counts over all sports, leg ticker, side, class, stat, game key, rung, ask, mid, outcome, ticker date). |
| `tk_place.jsonl` | 604 | E2. One row per combo ticker in `data/real_kalshi_combos.jsonl`: earliest placement time, stake, tag. |
| `pff_team.jsonl` | 32 | E3. Team pass-rush mix from the PFF snapshot `data/_guardian_paid_feeds/pff/2026-12-26/pass_rush_summary.csv`: rushers per dropback (`rpd`), non-lineman (LB+CB+S) rushers per dropback (`ndpd`), DB rushers per dropback, rank `ndr`. Season-to-date as of 2026-12-26 09:25 PT, so it is look-ahead for every game before Dec 26. |
| `legs410.jsonl` | 2,422 | E4. The panel: `tl_nfl` joined to game (schedule), team and opponent, placement timing against kickoff, as-of box-twin blitz and pressure ranks (`br`, `pr`, buckets `bb`, `pb`), QB response `resp`, PFF rank `pff_r` / bucket `pffb`, the backed team's own-defence rank `dbr`, stake and tag. |
| `tk410.jsonl` | 202 | T1. One row per ticket with every leg (all sports) and per-leg flag arrays (`HIB`, `HIBBAD`, `HIBPROT`, `S1`, `S1T`, `PFFHI`, `HIP`, `INGAME`, `LOBNOC`, `QBCAP3`). |
| `res_t2_rescue.json` | 10 | T2. Rescue counterfactual per flag. |
| `res_l1_cells.json` | 1 | L1. Unique pre-game priced legs by class cell and bucket (hit, ask, gap, game-clustered SE). |
| `res_l2_flags.json` | 9 | L2. Flagged vs eligible-unflagged legs per flag. |
| `res_u1_universe.json` | 5 | U1. Universe counterfactual on the CLA-316 2023–2025 charted panel. |
| `qbx.jsonl` | 2,166 | Q1. Starting QB passing yards and his prior-8-game mean (`l8`), `ratio = py / l8`. |
| `res_a1_attrib.json` | 9 | A1. Miss attribution by category (ticket-leg weighted). |
| `shadow_cla410_postmortem.jsonl` | 2,422 | Shadow output, schema `cla410.nfl05.postmortem.v1` (S1 below). |
| `cla410_postmortem.py` | 441 | Standard-library prototype of the flags, attribution, rescue counterfactual, permutation test, rules R1–R6 and the shadow builder. Not executed. R3 limit = ceil(0.40 × wave tickets); R4 limit = max(1, floor(0.50 × wave tickets)); in both, wave tickets = all NFL tickets in the placement window, not only those carrying the leg or cluster. |
| `test_cla410_postmortem.py` | | Unit tests with the jq values as expected outputs. Not executed. |

Inputs reused from earlier briefs: `R/CLA-295_scripts/full_audit_graded.jsonl` (568 graded tickets, Stage I audit with per-leg outcomes),
`R/CLA-221_scripts/sched221.jsonl` (2026 schedule with kickoff, spread, total, listed QBs),
`R/CLA-221_scripts/feat221_w16.jsonl` (week-16 as-of features), `R/CLA-221_scripts/legs221_timing.jsonl`,
`R/CLA-221_scripts/qb_pg.jsonl` (QB game rows 2020–2026 wk 16), `R/CLA-131_scripts/bzf.jsonl` (as-of box twin, weeks 1–16 of 2026),
`R/CLA-316_scripts/legs_scored.csv` and `tg_features.csv` (2023–2025 charted blitz panel).

## E1. NFL ticket-legs (tl_nfl.jsonl)

```
jq -c 'def mo: {"JAN":"01","FEB":"02","MAR":"03","APR":"04","MAY":"05","JUN":"06","JUL":"07","AUG":"08","SEP":"09","OCT":"10","NOV":"11","DEC":"12"}[.]; def dt: (capture("-(?<y>[0-9]{2})(?<m>[A-Z]{3})(?<d>[0-9]{2})") // null) | if . == null then null else "20" + .y + "-" + (.m|mo) + "-" + .d end; . as $T | ($T.legs | map(.t | dt)) as $ds | ($ds | map(select(. != null)) | max) as $mx | ($T.legs | map(select(.o == "miss")) | length) as $nm | ($T.legs | map(select(.o == "void")) | length) as $nv | ($T.legs | map(select(.o == null)) | length) as $nn | $T.legs[] | select(.sp == "nfl") | {tk: $T.ticket, slate: $T.slate_date, res: $T.result, nl: $T.n_legs, nm: $nm, nv: $nv, nn: $nn, maxd: $mx, sealed: ($mx >= "2026-12-27"), t, sd, cls, st, gk, pk, rung, a, m, o, d: (.t | dt)}' research/claude_architect/reports/CLA-295_scripts/full_audit_graded.jsonl > S/tl_nfl.jsonl
```

Printed: 2,422 rows, 0 sealed, 202 tickets; ticket results `no` 199, `yes` 2, `scalar` 1; game dates 2026-09-27 to 2026-12-26.
`result` is the settled side of the combo (`yes` = ticket won). `stake_usd` in the source is always 0.00, so stakes come from E2.

## E2. Placement time and stake per ticket (tk_place.jsonl)

```
jq -c 'select(((.ticker // .market_ticker) // "") | startswith("KXMVE")) | {tk: (.ticker // .market_ticker), pa: (.placed_at // .ts_pt // .ledgered_at // null), stake: (.stake // .cost_dollars // .cost // null), tag}' data/real_kalshi_combos.jsonl | jq -s -c 'group_by(.tk) | map({tk: .[0].tk, pa: (map(.pa|strings)|min), stake: (map(.stake|numbers)|first), tag: (map(.tag|strings)|first)}) | .[]' > S/tk_place.jsonl
```

604 combo tickers (the first, narrower version printed 515). Of the 202 NFL tickets, 6 have no placement time (their legs are labelled `unknown`) and 0 lack a stake.
The first version (only `ticker` + `placed_at`/`ts_pt`) missed 40 tickets; the `market_ticker` and `ledgered_at` fallbacks fixed that.

## E3. PFF team pass-rush mix (pff_team.jsonl)

```
jq -R -s -c 'def nm: {"ARZ":"ARI","BLT":"BAL","CLV":"CLE","HST":"HOU"}[.] // .; split("\n") | map(select(length>0) | gsub("\"[^\"]*\"";"X") | split(",")) | .[0] as $h | .[1:] | map(. as $r | reduce range(0; $h|length) as $i ({}; .[$h[$i]] = $r[$i])) | map({tm: (.team_name|nm), pos: .position, pr: ((.snap_counts_pass_rush // "0")|tonumber), pp: ((.snap_counts_pass_play // "0")|tonumber)}) | group_by(.tm) | map({tm: .[0].tm, pp: (map(.pp)|max), rush: (map(.pr)|add), nd: (map(select(.pos=="LB" or .pos=="CB" or .pos=="S")|.pr)|add), db: (map(select(.pos=="CB" or .pos=="S")|.pr)|add)} | . + {rpd: (.rush/.pp), ndpd: (.nd/.pp), dbpd: (.db/.pp)}) | (map(.ndpd)) as $v | map(. as $x | . + {ndr: (($v|map(select(. < $x.ndpd))|length)/31)}) | .[]' data/_guardian_paid_feeds/pff/2026-12-26/pass_rush_summary.csv > S/pff_team.jsonl
```

Denominator: the team maximum of `snap_counts_pass_play` (a full-time defender's pass plays), a dropback proxy.
Printed: lowest non-lineman rushers per dropback CIN 0.269, ATL 0.285, HOU 0.295; highest WAS 0.616, NYG 0.626, MIN 0.998; mean rushers per dropback 4.47.
PFF team codes mapped: ARZ→ARI, BLT→BAL, CLV→CLE, HST→HOU (others equal nflverse; `LA` is the Rams).

## E4. The panel (legs410.jsonl)

Inputs in this order: `R/CLA-221_scripts/sched221.jsonl R/CLA-131_scripts/bzf.jsonl R/CLA-221_scripts/feat221_w16.jsonl S/pff_team.jsonl S/tk_place.jsonl S/tl_nfl.jsonl`.

```
cat <inputs> | jq -n -c 'def kc: if . == "JAX" then "JAC" elif . == "LA" then "LAR" else . end; def tb: if . == null then null elif . < 0.3334 then "lo" elif . < 0.6667 then "mid" else "hi" end; def fam: if (. == "PASSYDS" or . == "PASSCOMP" or . == "PASSTDS") then "qb" elif (. == "RECYDS" or . == "REC") then "recv" elif (. == "RSHYDS" or . == "RRYDS") then "rush" elif . == "TD" then "td" else "game" end; def pt: if . == null then null elif test("Z") then ((.[0:19] + "Z") | fromdateiso8601) elif test(" PT") then (((.[0:10] + "T" + .[11:19] + "Z") | fromdateiso8601) + 28800) else (((.[0:19] + "Z") | fromdateiso8601) + ((capture("(?<o>[-+][0-9]{2}):[0-9]{2}$").o | tonumber) * (0 - 3600))) end; reduce inputs as $r ({G: {}, F: {}, P: {}, K: {}, out: []}; if ($r.away != null and $r.espn != null) then .G[($r.away | kc) + ($r.home | kc)] = {g: $r.g, a: $r.away, h: $r.home, w: $r.w, ko: ((($r.gameday + "T" + $r.gametime_et + ":00Z") | fromdateiso8601) + (if $r.gameday < "2026-11-01" then 14400 else 18000 end)), sp: $r.spread_line, tot: $r.total_line} elif ($r.tm != null and $r.g != null) then (if ($r.g | startswith("2026")) then .F[$r.g + "|" + $r.tm] = {br: $r.bz16r, pr: $r.prr, resp: $r.r_ypd, rsk: $r.r_sk, d: $r.d} else . end) elif ($r.ndpd != null) then .P[$r.tm] = $r.ndr elif ($r | has("pa")) then .K[$r.tk] = $r elif ($r.cls != null) then .out += [$r] else . end) | . as $S | $S.out[] | . as $l | (($l.gk // "")[7:]) as $code | ($S.G[$code] // null) as $gm | ($l.t | split("-")) as $p | (if $l.pk != null then $l.pk else ($p[2] // "") end) as $seg | (if $gm == null then null else [($gm.a), ($gm.h)] | map(select(. as $tt | $seg | startswith($tt | kc))) | sort_by(kc | length) | last end) as $tm | (if $gm == null or $tm == null then null elif $tm == $gm.a then $gm.h else $gm.a end) as $ot | ($l.st | fam) as $fm | (if $fm != "game" then $tm elif $l.st == "TOTAL" then null elif ($l.sd == "yes") then $tm else $ot end) as $bk | (if $bk == null or $gm == null then null elif $bk == $gm.a then $gm.h else $gm.a end) as $bo | (if $bk == null or $gm == null then {} else ($S.F[$gm.g + "|" + $bk] // {}) end) as $fo | (if $bo == null then {} else ($S.F[$gm.g + "|" + $bo] // {}) end) as $fd | ($S.K[$l.tk] // {}) as $kp | ($kp.pa | pt) as $pl | {tk: $l.tk, res: $l.res, nl: $l.nl, nm: $l.nm, nv: $l.nv, nn: $l.nn, stake: $kp.stake, tag: $kp.tag, t: $l.t, sd: $l.sd, cls: $l.cls, st: $l.st, fam: $fm, gk: $l.gk, pk: $l.pk, rung: $l.rung, a: $l.a, m: $l.m, o: $l.o, y: (if $l.o == "hit" then 1 elif $l.o == "miss" then 0 else null end), d: $l.d, g: ($gm.g // null), w: ($gm.w // null), team: $bk, opp: $bo, timing: (if $pl == null or $gm == null then "unknown" elif $pl >= $gm.ko then "in_game" else "pre_game" end), mbk: (if $pl == null or $gm == null then null else (($gm.ko - $pl) / 60 | round) end), br: $fo.br, pr: $fo.pr, resp: $fo.resp, bb: ($fo.br | tb), pb: ($fo.pr | tb), pff_r: (if $bo == null then null else $S.P[$bo] end), pffb: (if $bo == null then null else ($S.P[$bo] | tb) end), dbr: $fd.br, dbb: ($fd.br | tb), gmb: (if ($fo.br != null and $fd.br != null) then (($fo.br + $fd.br) / 2) else null end), spread: ($gm.sp // null), total: ($gm.tot // null)}' > S/legs410.jsonl
```

Meaning of the team fields: for a player prop `team` is the player's offence and `opp` the defence it faces, so `br`/`bb` is the
**opponent defence's** blitz rank (the box twin stores it on the offence row). For a GAME or SPREAD leg `team` is the backed team
(the suffix team on YES, the other team on NO); TOTAL legs have no team. `dbr`/`dbb` is the backed team's own defence (as faced by the opponent offence).

Printed check: 2,422 rows, 0 without a game, 0 team legs without a team, 0 props without a blitz bucket; timing
`pre_game` 2,130, `in_game` 246, `unknown` 46; weeks 3–16.

## V1. Validation (printed only)

Timing against CLA-221 (`legs221_timing.jsonl`) and twin against PFF:

```
cat R/CLA-221_scripts/legs221_timing.jsonl S/legs410.jsonl | jq -n -c 'reduce inputs as $r ({T: {}, agree: 0, dis: [], n: 0}; if ($r | has("tm_seg")) then .T[$r.ticker + "|" + $r.side] = $r.timing elif (.T[$r.t + "|" + $r.sd] // "unknown") != "unknown" and $r.timing != "unknown" then (.n += 1 | if .T[$r.t + "|" + $r.sd] == $r.timing then .agree += 1 else .dis += [[$r.t, .T[$r.t + "|" + $r.sd], $r.timing]] end) else . end) | {n, agree, ndis: (.dis|length), ex: (.dis|unique|.[0:4])}'
jq -s -c 'map(select(.fam != "game" and .br != null and .pff_r != null)) | group_by(.opp) | map({o: .[0].opp, br: (map(.br)|add/length), pf: .[0].pff_r}) | (length) as $n | (map(.br)|add/$n) as $mb | (map(.pf)|add/$n) as $mp | {n: $n, r: ((map((.br-$mb)*(.pf-$mp))|add) / (((map((.br-$mb)*(.br-$mb))|add) * (map((.pf-$mp)*(.pf-$mp))|add))|sqrt))}' S/legs410.jsonl
```

Printed: 195 comparable ticket-legs, 163 agree, 32 differ (all differences are one leg carried on tickets placed before and after kickoff;
CLA-221 kept one copy per leg, this panel times each ticket). Box twin rank vs PFF non-lineman rank across the 32 defences faced: r = 0.543.

## L1. Unique pre-game priced legs by cell (res_l1_cells.json)

```
jq -s -c 'def st: (length) as $n | (map(.y)|add) as $h | (map(.a)|add) as $sa | (($h - $sa)/$n) as $gap | (group_by(.g) | map((map(.y - .a)|add) as $s | (length) as $k | ($s - $k*$gap))) as $C | ($C|length) as $c | {n: $n, g: $c, hit: ($h/$n*1000|round/10), ask: ($sa/$n*1000|round/10), gap: ($gap*1000|round/10), se: (if $c > 1 then ((($C|map(.*.)|add) * $c/($c-1))|sqrt/$n*1000|round/10) else null end), brier: ((map((.y-.a)*(.y-.a))|add)/$n*10000|round/10000)}; map(select(.timing == "pre_game" and .y != null and .a != null)) | group_by(.t + "|" + .sd) | map(.[0] + {a: (map(.a)|add/length), copies: length}) | . as $U | (map(. + {grp: (if .cls == "game_line" then ("line_" + .st + "_" + .sd) elif .cls == "prop_no_ceiling" then ("noceil_" + .fam) else (.cls + "_" + .fam) end)})) as $V | {unique_pre: ($U|length), all: ($U|st), by_bb: ($V | map(select(.cls != "game_line")) | group_by(.bb) | map({b: .[0].bb} + st)), by_pffb: ($V | map(select(.cls != "game_line")) | group_by(.pffb) | map({b: .[0].pffb} + st)), cells: ($V | group_by(.grp) | map(select(length >= 15)) | map({grp: .[0].grp, all: st, bb: (group_by(.bb) | map({b: .[0].bb} + st | {b, n, g, hit, ask, gap, se})), pffb: (group_by(.pffb) | map({b: .[0].pffb} + st | {b, n, g, hit, ask, gap, se}))}))}' S/legs410.jsonl > S/res_l1_cells.json
```

Unique leg = ticker + side, ask averaged over copies; SE clusters on game. Printed: 776 unique legs, 77 games, hit 79.3% vs ask 81.6% (−2.3 ± 1.6).
Props by twin bucket: hi 292 legs −4.5 ± 2.9, mid 174 −1.3 ± 3.6, lo 246 −3.7 ± 2.4. By PFF bucket: hi 212 −6.3 ± 3.6, mid 252 −0.7 ± 2.1, lo 248 −3.8 ± 2.7.

## T1. Ticket table with flags (tk410.jsonl)

```
cat S/legs410.jsonl R/CLA-295_scripts/full_audit_graded.jsonl | jq -n -c 'def yp: (.sd == "yes" and (.cls == "prot_floor_yes" or .cls == "std_prop_yes")); def flags: [(if (yp and (.fam == "qb" or .fam == "recv") and .bb == "hi") then "HIB" else empty end), (if (yp and (.fam == "qb" or .fam == "recv") and .bb == "hi" and .resp != null and .resp <= (0 - 0.342)) then "HIBBAD" else empty end), (if (yp and .fam == "rush" and .br != null and .br >= 0.9) then "S1" else empty end), (if (yp and .fam == "rush" and .bb == "hi") then "S1T" else empty end), (if (yp and (.fam == "qb" or .fam == "recv" or .fam == "rush") and .pffb == "hi") then "PFFHI" else empty end), (if (yp and (.fam == "qb" or .fam == "recv") and .pb == "hi") then "HIP" else empty end), (if (yp and .fam == "recv" and .bb == "hi" and .cls == "prot_floor_yes") then "HIBPROT" else empty end), (if .timing == "in_game" then "INGAME" else empty end), (if (.sd == "no" and .cls == "prop_no_ceiling" and .bb == "lo") then "LOBNOC" else empty end)]; reduce inputs as $r ({L: {}, out: []}; if ($r | has("timing")) then .L[$r.tk + "|" + $r.t + "|" + $r.sd] = ($r + {f: ($r | flags)}) else .out += [$r] end) | . as $S | $S.out[] | select(.by_sport.nfl != null) | . as $T | ($T.legs | map(. as $l | ($S.L[$T.ticket + "|" + $l.t + "|" + $l.sd] // null) as $n | {t: $l.t, sd: $l.sd, sp: $l.sp, cls: $l.cls, a: $l.a, o: $l.o, f: ($n.f // []), team: $n.team, g: $n.g, fam: $n.fam, timing: $n.timing})) as $LG | ($LG | map(select(.sp == "nfl" and .sd == "yes" and (.fam == "qb" or .fam == "recv") and (.cls == "prot_floor_yes" or .cls == "std_prop_yes"))) | group_by(.g + "|" + .team) | map(sort_by(0 - (.a // 0)) | .[3:] | map(.t + "|" + .sd)) | add // []) as $XC | {tk: $T.ticket, res: $T.result, slate: $T.slate_date, nl: $T.n_legs, legs: ($LG | map(if ((.t + "|" + .sd) as $k | $XC | index($k)) != null then .f += ["QBCAP3"] else . end))}' > S/tk410.jsonl
```

Flag definitions (YES prop = side yes and class `prot_floor_yes` or `std_prop_yes`; passing = family qb or recv):

| Flag | Fires on |
|---|---|
| HIB | YES passing prop, opponent twin blitz rank ≥ 0.6667 |
| HIBBAD | HIB and QB response `resp` ≤ −0.342 yards per dropback |
| S1 | YES rushing prop, opponent twin rank ≥ 0.90 (CLA-316 S1 on the twin) |
| S1T | YES rushing prop, opponent twin bucket hi |
| PFFHI | YES qb/recv/rush prop, opponent PFF non-lineman rank ≥ 0.6667 (look-ahead before Dec 26) |
| HIP | YES passing prop, opponent twin pressure rank ≥ 0.6667 |
| HIBPROT | `*PROT` YES receiving floor and HIB |
| INGAME | bought at or after kickoff |
| LOBNOC | player NO ceiling against a blitz-light defence |
| QBCAP3 | the 4th and later YES passing legs behind one offence on one ticket, ranked by ask (null ask sorts as 0) |

Printed flag counts over ticket-legs: HIB 297, HIBBAD 59, HIBPROT 108, HIP 277, INGAME 246, LOBNOC 268, PFFHI 356, QBCAP3 70, S1 30, S1T 65.

## T2. Rescue counterfactual (res_t2_rescue.json)

```
cat S/tk_place.jsonl S/tk410.jsonl | jq -n -c 'reduce inputs as $r ({K: {}, T: []}; if ($r | has("pa")) then .K[$r.tk] = $r.stake else .T += [$r + {stake: .K[$r.tk]}] end) | .T as $T | ["HIB", "HIBBAD", "HIBPROT", "S1", "S1T", "PFFHI", "HIP", "INGAME", "QBCAP3", "LOBNOC"] | map(. as $F | ($T | map(. as $t | ($t.legs | map(select(.o == "miss")) | length) as $nm | ($t.legs | map(select(.o == null)) | length) as $nn | ($t.legs | map(select(.f | index($F) != null))) as $fl | {tk: $t.tk, res: $t.res, stake: $t.stake, nm: $nm, nn: $nn, nf: ($fl | length), fm: ($fl | map(select(.o == "miss")) | length), fh: ($fl | map(select(.o == "hit")) | length), rem_mult: ($t.legs | map(select((.f | index($F)) == null and .a != null and .a > 0)) | map(1 / .a) | reduce .[] as $x (1; . * $x)), rem_noask: ($t.legs | map(select((.f | index($F)) == null and .a == null)) | length), cut_mult: ($fl | map(select(.a != null and .a > 0)) | map(1 / .a) | reduce .[] as $x (1; . * $x))})) as $R | ($R | map(select(.nf > 0))) as $A | ($A | map(select(.nn == 0 and .nm > 0 and .nm == .fm))) as $RS | {flag: $F, tickets_with_flag: ($A | length), stake_with_flag: (($A | map(.stake // 0) | add // 0) * 100 | round / 100), flagged_ticketlegs: ($A | map(.nf) | add), flagged_miss: ($A | map(.fm) | add), flagged_hit: ($A | map(.fh) | add), lost_tickets_where_flag_missed: ($A | map(select(.res == "no" and .fm > 0)) | length), rescued: ($RS | length), rescued_stake: (($RS | map(.stake // 0) | add // 0) * 100 | round / 100), rescued_detail: ($RS | map({tk: .tk[19:], stake: ((.stake // 0) * 100 | round / 100), nm, fm, rem_mult: (.rem_mult | round), rem_noask, ask_payout: (((.stake // 0) * .rem_mult) | round)})), won_with_flag: ($A | map(select(.res == "yes")) | map({tk: .tk[19:], nf, cut_mult: (.cut_mult * 100 | round / 100)}))})' > S/res_t2_rescue.json
```

A ticket is rescued when it has no ungraded leg and every miss is a flagged leg. Printed (flag: tickets, stake, flagged ticket-legs, misses, hits, lost tickets where a flagged leg missed, rescued):
HIB 90, $261.46, 297, 107, 185, 59, **0**; HIBBAD 33, $74.11, 59, 27, 32, 16, 0; HIBPROT 46, $168.75, 108, 45, 58, 30, 0; S1 26, $126.62, 30, 7, 23, 7, 0;
S1T 39, $148.09, 65, 19, 46, 17, 0; PFFHI 64, $178.83, 356, 104, 247, 38, 0; HIP 67, $236.32, 277, 74, 198, 39, 0; INGAME 35, $134.87, 246, 76, 170, 25, 2 ($3.54, both tickets would have become 1x after removal);
QBCAP3 21, $115.96, 70, 14, 54, 11, 0; LOBNOC 55, $104.12, 268, 54, 214, 24, 3 ($3.00, all 1x after removal), and LOBNOC sits on 2 of the 3 winning tickets (5 and 7 legs; cut multiples 1.29 and 1.45).

## T3. Miss-count distribution and single-miss tickets (printed only)

```
cat S/tk_place.jsonl S/tk410.jsonl | jq -n -c 'reduce inputs as $r ({K: {}, T: []}; if ($r | has("pa")) then .K[$r.tk] = $r.stake else .T += [$r + {stake: .K[$r.tk]}] end) | .T | map(. + {nm: (.legs | map(select(.o == "miss")) | length), nn: (.legs | map(select(.o == null)) | length), nmn: (.legs | map(select(.o == "miss" and .sp == "nfl")) | length)}) | {tickets: length, stake: (map(.stake // 0) | add * 100 | round / 100), legs_mean: ((map(.nl) | add) / length * 10 | round / 10), nm_hist: (group_by(if .nm >= 6 then 6 else .nm end) | map({k: (.[0].nm | if . >= 6 then "6+" else tostring end), n: length})), single_miss: (map(select(.nm == 1 and .nn == 0)) | map(.legs[] | select(.o == "miss") | {sp, cls, f, a, timing})), nfl_miss_share: ((map(.nmn) | add) / (map(.nm) | add) * 1000 | round / 10), nfl_only_miss_tickets: (map(select(.nm > 0 and .nm == .nmn)) | length)}'
```

Printed: 202 tickets, $727.91 staked, 33.8 legs per ticket on average; misses per ticket 0: 3, 1: 7, 2: 11, 3: 18, 4: 20, 5: 24, 6+: 119.
The 7 single-miss tickets missed on NHL no-ceiling, NFL no-ceiling (pre-game, ask 0.97), NBA game line, three NBA YES props and one NFL YES prop (pre-game, ask 0.86); none carried a blitz flag.
NFL legs are 49.6% of all misses on these tickets; 71 tickets missed only on NFL legs.

## L2. Flagged against eligible unflagged legs (res_l2_flags.json)

```
jq -s -c 'def yp: (.sd == "yes" and (.cls == "prot_floor_yes" or .cls == "std_prop_yes")); def pg: (.fam == "qb" or .fam == "recv"); def el($F): if ($F == "HIB" or $F == "HIBBAD" or $F == "HIP") then (yp and pg) elif $F == "HIBPROT" then (yp and .fam == "recv" and .cls == "prot_floor_yes") elif ($F == "S1" or $F == "S1T") then (yp and .fam == "rush") elif $F == "PFFHI" then (yp and (pg or .fam == "rush")) elif $F == "PFFHIPG" then (yp and pg) elif $F == "LOBNOC" then (.sd == "no" and .cls == "prop_no_ceiling") else false end; def fl($F): if $F == "HIB" then .bb == "hi" elif $F == "HIBBAD" then (.bb == "hi" and .resp != null and .resp <= (0 - 0.342)) elif $F == "HIP" then .pb == "hi" elif $F == "HIBPROT" then .bb == "hi" elif $F == "S1" then (.br != null and .br >= 0.9) elif $F == "S1T" then .bb == "hi" elif ($F == "PFFHI" or $F == "PFFHIPG") then .pffb == "hi" elif $F == "LOBNOC" then .bb == "lo" else false end; def st: (length) as $n | if $n == 0 then {n: 0} else (map(.y)|add) as $h | (map(.a)|add) as $sa | (($h - $sa)/$n) as $gap | (group_by(.g) | map((map(.y - .a)|add) - (length)*$gap)) as $C | ($C|length) as $c | {n: $n, g: $c, hit: ($h/$n*1000|round/10), ask: ($sa/$n*1000|round/10), gap: ($gap*1000|round/10), se: (if $c > 1 then ((($C|map(.*.)|add) * $c/($c-1))|sqrt/$n*1000|round/10) else null end)} end; map(select(.timing == "pre_game" and .y != null and .a != null)) | group_by(.t + "|" + .sd) | map(.[0] + {a: (map(.a)|add/length)}) | . as $U | ["HIB", "HIBBAD", "HIP", "HIBPROT", "S1", "S1T", "PFFHI", "PFFHIPG", "LOBNOC"] | map(. as $F | ($U | map(select(el($F)))) as $E | ($E | map(select(fl($F)))) as $Y | ($E | map(select(fl($F) | not))) as $N | {flag: $F, flagged: ($Y | st), other: ($N | st), diff: (if ($Y|length) > 0 and ($N|length) > 0 then (($Y|st).gap - ($N|st).gap) else null end), top_games: ($Y | group_by(.g) | map({g: .[0].g, n: length, miss: (map(select(.y == 0))|length)}) | sort_by(0 - .n) | .[0:3])})' S/legs410.jsonl > S/res_l2_flags.json
```

Printed (flagged n, games, hit, ask, gap ± SE | unflagged gap ± SE):
HIB 67, 17, 62.7, 81.9, −19.2 ± 9.1 | −2.0 ± 5.1; HIBBAD 13, 4, 53.8, 82.4, −28.6 ± 18.3 | −7.5 ± 5.4; HIP 51, 17, 78.4, 82.9, −4.5 ± 8.6 | −11.3 ± 6.2;
HIBPROT 22, 4, 54.5, 87.0, −32.4 ± 5.9 | −2.8 ± 12.0; S1 4, 4, 75.0, 81.6, −6.6 ± 24.5 | −1.0 ± 10.9; S1T 10, 9, 80.0, 78.1, +1.9 ± 14.0 | −4.3 ± 14.1;
PFFHI 68, 17, 69.1, 82.6, −13.5 ± 6.4 | −5.1 ± 6.2; PFFHIPG 58, 15, 65.5, 83.1, −17.6 ± 6.4 | −4.4 ± 7.3; LOBNOC 169, 23, 78.1, 81.7, −3.6 ± 2.6 | −0.3 ± 2.3.
HIB's three largest games: LA_SEA wk 16 (11 legs, 0 misses), NE_KC wk 15 (10, 6), GB_CHI wk 16 (10, 6).

## G1. Team-game listing of YES passing props (printed only)

```
cat R/CLA-221_scripts/sched221.jsonl S/legs410.jsonl | jq -n -c 'reduce inputs as $r ({G: {}, L: []}; if ($r.away != null and $r.espn != null) then .G[$r.g] = {sc: (($r.away_score|tostring) + "-" + ($r.home_score|tostring)), sp: $r.spread_line, tot: $r.total_line} else .L += [$r] end) | . as $S | .L | map(select(.timing == "pre_game" and .y != null and .a != null and .sd == "yes" and (.cls == "prot_floor_yes" or .cls == "std_prop_yes") and (.fam == "qb" or .fam == "recv"))) | group_by(.t + "|" + .sd) | map(.[0] + {a: (map(.a)|add/length)}) | group_by(.g + "|" + .team) | map({gt: (.[0].g + "|" + .[0].team), bb: .[0].bb, br: (.[0].br*100|round/100), pff: .[0].pffb, resp: ((.[0].resp // 0)*100|round/100), n: length, miss: (map(select(.y == 0))|length), exp_miss: ((map(1 - .a)|add)*10|round/10), prot: (map(select(.cls == "prot_floor_yes"))|length), final: $S.G[.[0].g].sc, tot: $S.G[.[0].g].tot}) | sort_by(0 - .n) | .[] | select(.n >= 3)'
```

Largest clusters: LA at SEA (LA offence, twin hi) 11 legs 0 misses; SEA 10/1; MIN (vs WAS) 9/1; KC (vs NE, twin hi) 8/6, expected 1.1; CHI (vs GB, twin hi) 8/6, expected 1.3; WAS (vs MIN, twin hi, PFF top) 8/3, expected 1.0.
`sched221` has no final score for the Dec 26 games (`null-null`); their leg outcomes come from Kalshi settlement.

## P1. Cluster permutation test (printed only)

```
jq -s -c 'map(select(.timing == "pre_game" and .y != null and .a != null and .sd == "yes" and (.cls == "prot_floor_yes" or .cls == "std_prop_yes") and (.fam == "qb" or .fam == "recv"))) | group_by(.t + "|" + .sd) | map(.[0] + {a: (map(.a)|add/length)}) | group_by(.g + "|" + .team) | map({k: (.[0].g + "|" + .[0].team), mo: (.[0].d[0:7]), hib: (.[0].bb == "hi"), hip: (.[0].pb == "hi"), pff: (.[0].pffb == "hi"), bad: (.[0].bb == "hi" and (.[0].resp // 0) <= (0 - 0.342)), n: length, ex: ((map(select(.y == 0))|length) - (map(1 - .a)|add))}) | . as $C | ($C|length) as $N | [range(0; 4000)] | reduce .[] as $i ({s: 12345, d: {hib: [], hip: [], pff: [], bad: []}}; . as $st | (reduce range(0; $N) as $j ({s: $st.s, u: []}; (.s * 16807 % 2147483647) as $ns | .s = $ns | .u += [$ns])) as $R | .s = $R.s | ($R.u | to_entries | sort_by(.value) | map(.key)) as $ord | reduce ("hib", "hip", "pff", "bad") as $f (.; ($C | map(select(.[$f])) | length) as $k | .d[$f] += [($ord[0:$k] | map($C[.].ex) | add)])) | . as $P | ["hib", "hip", "pff", "bad"] | map(. as $f | ($C | map(select(.[$f])) | map(.ex) | add) as $obs | {flag: $f, clusters: ($C | map(select(.[$f])) | length), of: $N, obs_excess: ($obs*10|round/10), perm_mean: (($P.d[$f] | add / length)*10|round/10), p_one_sided: (($P.d[$f] | map(select(. >= $obs)) | length) / 4000), early_excess: ($C | map(select(.[$f] and .mo < "2026-12")) | map(.ex) | add // 0 | .*10|round/10), dec_excess: ($C | map(select(.[$f] and .mo == "2026-12")) | map(.ex) | add // 0 | .*10|round/10), nonflag_excess: ($C | map(select(.[$f] | not)) | map(.ex) | add | .*10|round/10)})' S/legs410.jsonl
```

Unit = team-game cluster of unique pre-game priced YES passing props; statistic = summed excess misses (misses − Σ(1 − ask)) over flagged clusters;
null = the same number of clusters drawn at random (Park-Miller, multiplier 16807, modulus 2147483647, seed 12345, 4,000 draws; each draw ranks the 61 clusters by fresh uniforms and takes the first k).
Printed: hib 21 of 61 clusters, excess 12.9 vs 5.2 under the null, one-sided p 0.0445 (early 3.8, December 9.1, unflagged 1.9);
hip 18, 2.3 vs 4.5, p 0.6715; pff 17, 10.2 vs 4.2, p 0.0858; bad 5, 3.7 vs 1.3, p 0.1625.

## U1. Universe counterfactual, 2023–2025 charted panel (res_u1_universe.json)

```
jq -R -s -c 'def st: (length) as $n | if $n == 0 then {n: 0, miss: 0} else (map(.yy)|add) as $h | (map(.pp)|add) as $sp | (($h - $sp)/$n) as $gap | (group_by(.g) | map((map(.yy - .pp)|add) - (length)*$gap)) as $C | ($C|length) as $c | {n: $n, g: $c, p: ($sp/$n*1000|round/10), hit: ($h/$n*1000|round/10), gap: ($gap*1000|round/10), se: ((($C|map(.*.)|add) * $c/($c-1))|sqrt/$n*1000|round/10), miss: ($n - $h)} end; def isf($F): if $F == "HIB_real" then .r5_bk == "hi" elif $F == "HIBBAD_real" then .flag_hi_bad == "1.0" elif $F == "HIP_real" then .prs_bk == "hi" elif $F == "S1_real" then ((.r5_rank|tonumber) >= 0.9 or (.r5|tonumber) >= 0.33) else .r5_bk == "lo" end; split("\n") | map(select(length>0) | split(",")) | .[0] as $h | .[1:] | map(. as $r | reduce range(0; $h|length) as $i ({}; .[$h[$i]] = $r[$i])) | map(. + {yy: (.y|tonumber), pp: (.p|tonumber)}) | . as $A | ["HIB_real", "HIBBAD_real", "HIP_real", "S1_real", "LOBNOC_real"] | map(. as $F | (if ($F == "HIB_real" or $F == "HIBBAD_real" or $F == "HIP_real") then ($A | map(select(.fam == "QB_py" or (.fam == "WRTE_recv" and .T == "0.9")))) elif $F == "S1_real" then ($A | map(select(.fam == "RB_ry" and .T == "0.9"))) else ($A | map(select(.fam | startswith("NO_")))) end | map(select(.r5_bk != "" and .flag_hi_bad != ""))) as $E | ($E | map(select(isf($F)))) as $Y | ($E | map(select(isf($F) | not))) as $N | ($Y|st) as $ys | ($N|st) as $ns | {flag: $F, flagged: $ys, other: $ns, passed_winners: ($ys.n - $ys.miss), misses_avoided: $ys.miss, net_misses_saved_vs_replacement: (($ys.miss - $ys.n * (1 - $ns.hit/100))*10|round/10)})' R/CLA-316_scripts/legs_scored.csv > S/res_u1_universe.json
```

Baseline is the CLA-316 model probability (no market prices exist for 2023–2025). `flag_hi_bad` is stored as `"1.0"`/`"0.0"`/`""`.
Printed (flagged n, games, p, hit | unflagged hit; passed winners; misses avoided; net misses saved vs a replacement at the unflagged hit rate):
HIB_real 835, 386, 92.5, 92.9 | 92.8; 776; 59; −1.1. HIBBAD_real 270, 144, 92.4, 94.8 | 92.6; 256; 14; −6.0. HIP_real 794, 369, 92.4, 91.3 | 93.6; 725; 69; +18.2.
S1_real 53, 53, 92.7, 83.0 | 93.5; 44; 9; +5.6. LOBNOC_real 2,443, 411, 93.6, 93.2 | 93.7; 2,277; 166; +12.1.

## Q1. QB yards ratio (qbx.jsonl)

```
jq -s -c 'map(select(.att != null and .att >= 1)) | map(. + {t: (.s * 100 + .w)}) | group_by(.pid) | map(sort_by(.t) | . as $a | range(0; length) as $i | $a[$i] as $r | select($r.s >= 2023) | ($a[0:$i] | map(select(.att >= 15 and ($r.s - .s) <= 1)) | .[-8:]) as $h | {k: ($r.g + "|" + $r.tm), s: $r.s, pid: $r.pid, nm: $r.nm, att: $r.att, py: $r.py, sk: $r.sk, nh: ($h|length), l8: (if ($h|length) >= 3 then ($h | map(.py) | add / length) else null end)}) | group_by(.k) | map(max_by(.att)) | map(. + {ratio: (if .l8 != null and .l8 > 0 then (.py / .l8) else null end)}) | .[]' R/CLA-221_scripts/qb_pg.jsonl > S/qbx.jsonl
```

The QB of a team-game is the passer with the most attempts; `l8` is his mean over his previous 8 games with 15+ attempts in the same or previous season (null under 3). `ratio` uses the realised game, so it is a post-mortem label, never a pre-game feature.
`qb_bust` = ratio below 0.6. Examples: Mahomes, NE at KC wk 15, 109 yards against 266.5 (0.41); Caleb Williams, GB at CHI wk 16, 120 against 275.9 (0.43). WAS at MIN and CIN at IND (Dec 26) have no box rows, so their ratio is null.

## Q2. Does a blitz-heavy opponent raise the QB-bust rate? (printed only)

2026, box twin:

```
cat S/qbx.jsonl R/CLA-131_scripts/bzf.jsonl | jq -c -n 'reduce inputs as $r ({Q: {}, out: []}; if ($r | has("ratio")) then .Q[$r.k] = $r elif ($r.g != null and $r.tm != null and $r.s == 2026 and $r.bz16r != null) then .out += [$r + {q: .Q[$r.g + "|" + $r.tm]}] else . end) | .out | map(select(.q.ratio != null)) | map(. + {bk: (if .bz16r < 0.3334 then "lo" elif .bz16r < 0.6667 then "mid" else "hi" end)}) | group_by(.bk) | map({bk: .[0].bk, n: length, mean_ratio: ((map(.q.ratio)|add/length)*1000|round/1000), bust60: ((map(select(.q.ratio < 0.6))|length) / length * 1000 | round / 10), bust75: ((map(select(.q.ratio < 0.75))|length) / length * 1000 | round / 10)})'
```

Printed: hi 142 team-games, mean ratio 0.937, bust (below 0.6) 12.7%, below 0.75 27.5%; mid 125, 1.105, 5.6%, 15.2%; lo 143, 1.019, 11.9%, 25.2%.

2023–2025, charted five-plus-rusher rank (CLA-316 `tg_features.csv`, QB changes excluded):

```
cat S/qbx.jsonl R/CLA-316_scripts/tg_features.csv | jq -R -s -c 'split("\n") | map(select(length>0)) | (map(select(startswith("{"))) | map(fromjson) | reduce .[] as $q ({}; .[$q.k] = $q)) as $Q | (map(select(startswith("{") | not)) | map(split(","))) as $R | $R[0] as $h | ($R[1:] | map(. as $r | reduce range(0; $h|length) as $i ({}; .[$h[$i]] = $r[$i]))) | map(select(.r5_rank != "" and .qb_change != "1" and .qb_change != "True")) | map(. + {q: $Q[.g + "|" + .tm], rk: (.r5_rank|tonumber), rs: (if .resp == "" then null else (.resp|tonumber) end)}) | map(select(.q.ratio != null)) | . as $A | {by_blitz: (group_by(if .rk >= 0.9 then "top10" elif .rk >= 0.6667 then "hi" elif .rk >= 0.3334 then "mid" else "lo" end) | map({bk: (.[0].rk | if . >= 0.9 then "top10" elif . >= 0.6667 then "hi" elif . >= 0.3334 then "mid" else "lo" end), n: length, mean_ratio: ((map(.q.ratio)|add/length)*1000|round/1000), sd: ((map(.q.ratio)|add/length) as $m | (map((.q.ratio - $m)*(.q.ratio - $m))|add/length|sqrt)*1000|round/1000), bust60: ((map(select(.q.ratio < 0.6))|length)/length*1000|round/10), bust75: ((map(select(.q.ratio < 0.75))|length)/length*1000|round/10)})), hib_badresp: ($A | map(select(.rk >= 0.6667 and .rs != null)) | group_by(if .rs <= (0 - 0.342) then "bad" elif .rs < 0.127 then "mid" else "good" end) | map({r: (.[0].rs | if . <= (0 - 0.342) then "bad" elif . < 0.127 then "mid" else "good" end), n: length, mean_ratio: ((map(.q.ratio)|add/length)*1000|round/1000), bust60: ((map(select(.q.ratio < 0.6))|length)/length*1000|round/10)}))}'
```

Printed: top tenth 150 team-games, ratio 1.046 (SD 0.326), bust 7.3%; hi (0.667–0.9) 284, 1.011 (0.304), 9.9%; mid 406, 1.009 (0.334), 9.9%; lo 434, 1.004 (0.322), 8.5%.
Within blitz-heavy opponents by QB response: bad 100, 1.006, 11.0%; mid 120, 1.048, 6.7%; good 210, 1.015, 9.5%.

## A1. Miss attribution (res_a1_attrib.json)

```
cat S/qbx.jsonl S/legs410.jsonl | jq -n -c 'reduce inputs as $r ({Q: {}, L: []}; if ($r | has("ratio")) then .Q[$r.k] = $r.ratio else .L += [$r] end) | . as $S | .L | map(. + {qr: (if .g != null and .team != null then $S.Q[.g + "|" + .team] else null end)}) | map(. + {yp: (.sd == "yes" and (.cls == "prot_floor_yes" or .cls == "std_prop_yes")), pg: (.fam == "qb" or .fam == "recv")}) | map(. + {cat: (if .timing == "in_game" then "1_in_game" elif .timing == "unknown" then "2_unknown_time" elif (.yp and .pg and .qr != null and .qr < 0.6) then "3_pass_yes_qb_bust" elif (.yp and .pg and .bb == "hi") then "4_pass_yes_hiblitz" elif (.yp and .pg) then "5_pass_yes_other" elif (.yp and .fam == "rush") then "6_rush_yes" elif (.yp and .fam == "td") then "7_td_yes" elif .cls == "prop_no_ceiling" then "8_no_ceiling" else "9_game_line" end)}) | map(select(.y != null)) | group_by(.cat) | map({cat: .[0].cat, tlegs: length, uniq: (map(.t + .sd) | unique | length), games: (map(.g) | unique | length), miss: (map(select(.y == 0)) | length), priced: (map(select(.a != null)) | length), miss_priced: (map(select(.a != null and .y == 0)) | length), exp_miss_priced: ((map(select(.a != null) | 1 - .a) | add // 0) * 10 | round / 10), tickets_hit: (map(select(.y == 0) | .tk) | unique | length)}) | map(. + {excess: ((.miss_priced - .exp_miss_priced) * 10 | round / 10)})' > S/res_a1_attrib.json
```

Categories are hierarchical in the order listed. Printed (ticket-legs, misses, priced, priced misses, expected priced misses, excess, tickets with a miss here):
in-game 246, 76, 165, 38, 29.6, +8.4, 25; unknown time 46, 15, 19, 8, 2.2, +5.8, 5; **passing YES in a QB-bust game 60, 41, 44, 31, 6.7, +24.3, 25**;
passing YES vs twin-hi blitz (no bust) 201, 57, 134, 33, 23.0, +10.0, 32; other passing YES 426, 73, 267, 43, 45.2, −2.2, 33; rushing YES 148, 47, 74, 22, 15.7, +6.3, 22;
TD YES 157, 80, 52, 25, 22.1, +2.9, 18; NO ceilings 732, 118, 649, 108, 95.9, +12.1, 43; game lines 395, 133, 97, 17, 24.4, −7.4, 40. Total priced excess +60.2.

## X1. Blitz split with and without QB-bust games (printed only)

```
cat S/qbx.jsonl S/legs410.jsonl | jq -n -c 'def st: (length) as $n | if $n == 0 then {n: 0} else (map(.y)|add) as $h | (map(.a)|add) as $sa | (($h - $sa)/$n) as $gap | (group_by(.g) | map((map(.y - .a)|add) - (length)*$gap)) as $C | ($C|length) as $c | {n: $n, g: $c, hit: ($h/$n*1000|round/10), ask: ($sa/$n*1000|round/10), gap: ($gap*1000|round/10), se: (if $c > 1 then ((($C|map(.*.)|add) * $c/($c-1))|sqrt/$n*1000|round/10) else null end)} end; reduce inputs as $r ({Q: {}, L: []}; if ($r | has("ratio")) then .Q[$r.k] = $r.ratio else .L += [$r] end) | . as $S | .L | map(. + {qr: (if .g != null and .team != null then $S.Q[.g + "|" + .team] else null end)}) | map(select(.timing == "pre_game" and .y != null and .a != null and .sd == "yes" and (.cls == "prot_floor_yes" or .cls == "std_prop_yes") and (.fam == "qb" or .fam == "recv"))) | group_by(.t + "|" + .sd) | map(.[0] + {a: (map(.a)|add/length)}) | {qb_bust: (map(select(.qr != null and .qr < 0.6)) | st), no_bust_hib: (map(select((.qr == null or .qr >= 0.6) and .bb == "hi")) | st), no_bust_other: (map(select((.qr == null or .qr >= 0.6) and .bb != "hi")) | st), bust_by_bb: (map(select(.qr != null and .qr < 0.6)) | group_by(.bb) | map({b: .[0].bb, n: length, games: (map(.g)|unique)})), qr_known: (map(select(.qr != null)) | length), all: length}'
```

Printed: QB-bust legs 25 in 8 games, hit 28.0% vs ask 83.3% (−55.3 ± 5.0); no-bust twin-hi 47 in 15 games, 76.6% vs 80.9% (−4.4 ± 8.0); no-bust other 89 in 29 games, 83.1% vs 81.9% (+1.3 ± 5.2).
20 of the 25 bust legs faced a twin-hi defence (GB_LA wk 12, KC_BUF wk 12, NE_KC wk 15, GB_CHI wk 16); 5 faced twin-lo. 127 of 161 legs have a known ratio.

## X2. QB change and same-team pair dependence (printed only)

```
cat R/CLA-131_scripts/bzf.jsonl R/CLA-221_scripts/feat221_w16.jsonl S/qbx.jsonl S/legs410.jsonl | jq -n -c 'reduce inputs as $r ({E: {}, Q: {}, L: []}; if ($r | has("ratio")) then .Q[$r.k] = $r elif ($r | has("timing")) then .L += [$r] elif ($r.g != null and $r.tm != null and $r.eqb != null and ($r.g | startswith("2026"))) then .E[$r.g + "|" + $r.tm] = $r.eqb else . end) | . as $S | .L | map(select(.timing == "pre_game" and .y != null and .a != null and .sd == "yes" and (.cls == "prot_floor_yes" or .cls == "std_prop_yes") and (.fam == "qb" or .fam == "recv"))) | group_by(.t + "|" + .sd) | map(.[0] + {a: (map(.a)|add/length)}) | map(. + {chg: (($S.Q[.g + "|" + .team].pid // null) as $p | ($S.E[.g + "|" + .team] // null) as $e | if $p == null or $e == null then null else ($p != $e) end), z: ((.y - .a) / ((.a * (1 - .a)) | sqrt))}) | {qb_change: (group_by(.chg) | map({chg: .[0].chg, n: length, games: (map(.g)|unique|length), hit: ((map(.y)|add)/length*1000|round/10), ask: ((map(.a)|add)/length*1000|round/10)})), pairs: (group_by(.g + "|" + .team) | map(select(length >= 2) | . as $c | [range(0; length) as $i | range($i + 1; length) as $j | ($c[$i].z * $c[$j].z)]) | add | {npairs: length, mean_zz: ((add / length) * 1000 | round / 1000)}), pairs_no_bust: (map(select(($S.Q[.g + "|" + .team].ratio // 1) >= 0.6)) | group_by(.g + "|" + .team) | map(select(length >= 2) | . as $c | [range(0; length) as $i | range($i + 1; length) as $j | ($c[$i].z * $c[$j].z)]) | add | {npairs: length, mean_zz: ((add / length) * 1000 | round / 1000)})}'
```

Printed: QB changed from the expected starter: 10 legs in 5 games, 80.0% vs 79.1%; unchanged 127 legs in 37 games, 73.2% vs 81.1%; unknown 24 legs in 2 games (Dec 26, no box rows).
Same-team pair correlation of standardised residuals: 0.644 over 307 pairs; 0.133 over 247 pairs once QB-bust team-games are dropped (2023–2025 universe in CLA-316: 0.098).

## C1. Per-ticket QB cluster caps (printed only)

Full count (all outcomes, rescue check):

```
jq -s -c '. as $T | [1, 2, 3] | map(. as $K | ($T | map(. as $t | ($t.legs | map(select(.sp == "nfl" and .sd == "yes" and (.fam == "qb" or .fam == "recv") and (.cls == "prot_floor_yes" or .cls == "std_prop_yes"))) | group_by(.g + "|" + .team) | map(sort_by(0 - (.a // 0)) | .[$K:]) | add // []) as $cut | {tk: $t.tk, nm: ($t.legs | map(select(.o == "miss")) | length), nn: ($t.legs | map(select(.o == null)) | length), cut: ($cut | length), cm: ($cut | map(select(.o == "miss")) | length), ch: ($cut | map(select(.o == "hit")) | length), cexp: ($cut | map(select(.a != null) | 1 - .a) | add // 0)})) as $R | {cap: $K, tickets_cut: ($R | map(select(.cut > 0)) | length), legs_cut: ($R | map(.cut) | add), misses_cut: ($R | map(.cm) | add), hits_cut: ($R | map(.ch) | add), exp_miss_cut: (($R | map(.cexp) | add) * 10 | round / 10), rescued: ($R | map(select(.nn == 0 and .nm > 0 and .nm == .cm)) | length), lost_tickets_misses_before: ($R | map(select(.cut > 0)) | map(.nm) | add), after: ($R | map(select(.cut > 0)) | map(.nm - .cm) | add)})' S/tk410.jsonl
```

Printed: cap 1 cuts 376 ticket-legs on 73 tickets (98 misses, 273 hits), rescues 0; cap 2 cuts 170 on 50 (45, 122), 0; cap 3 cuts 70 on 21 (14, 54), 0.

Priced legs only, kept vs cut:

```
jq -s -c '. as $T | [1, 2, 3] | map(. as $K | ($T | map(. as $t | ($t.legs | map(select(.sp == "nfl" and .sd == "yes" and .a != null and .o != null and (.fam == "qb" or .fam == "recv") and (.cls == "prot_floor_yes" or .cls == "std_prop_yes"))) | group_by(.g + "|" + .team) | map(sort_by(0 - .a) | {keep: .[0:$K], cut: .[$K:]}) ) as $G | {keep: ($G | map(.keep) | add // []), cut: ($G | map(.cut) | add // [])}) ) as $R | {cap: $K, kept: ($R | map(.keep) | add | {n: length, miss: (map(select(.o == "miss")) | length), exp: ((map(1 - .a) | add) * 10 | round / 10)}), cut: ($R | map(.cut) | add | {n: length, miss: (map(select(.o == "miss")) | length), exp: ((map(1 - .a) | add) * 10 | round / 10)})})' S/tk410.jsonl
```

Printed (n, misses, expected): cap 1 kept 285, 69, 45.9 / cut 228, 55, 39.8; cap 2 kept 417, 100, 70.0 / cut 96, 24, 15.6; cap 3 kept 476, 119, 80.1 / cut 37, 5, 5.6.
Kept and cut legs over-miss by about the same factor (1.4–1.5x), so a per-ticket cap does not improve leg calibration; its value is concentration (W1).

## W1. Wave concentration by team-game (printed only)

```
cat S/tk_place.jsonl S/qbx.jsonl S/tk410.jsonl | jq -n -c 'reduce inputs as $r ({K: {}, Q: {}, T: []}; if ($r | has("pa")) then .K[$r.tk] = $r elif ($r | has("ratio")) then .Q[$r.k] = $r else .T += [$r] end) | . as $S | [.T[] | . as $t | ($t.legs | map(select(.sp == "nfl" and .sd == "yes" and (.fam == "qb" or .fam == "recv") and (.cls == "prot_floor_yes" or .cls == "std_prop_yes") and .g != null)) | map(.g + "|" + .team) | unique) as $ks | $ks[] as $k | {k: $k, tk: $t.tk, stake: ($S.K[$t.tk].stake // 0), day: (($S.K[$t.tk].pa // "")[0:10]), misses_here: ($t.legs | map(select(.sp == "nfl" and (.g + "|" + .team) == $k and .o == "miss" and .sd == "yes")) | length)}] | group_by(.k) | map({k: .[0].k, qr: (($S.Q[.[0].k].ratio // null) | if . == null then null else (. * 100 | round / 100) end), tickets: length, stake: ((map(.stake) | add) * 100 | round / 100), tickets_killed_here: (map(select(.misses_here > 0)) | length), days: (map(.day) | unique)}) | sort_by(0 - .tickets) | .[0:12] | .[]'
```

Printed (tickets, stake, tickets with a YES miss in that cluster): SEA wk 16 19, $49.99, 3; KC wk 15 18, $30.02, **14**; WAS wk 16 16, $93.99, **15**; LA wk 16 15, $44.44, 1; MIN wk 16 13, $79.04, 6; DEN wk 16 11, $12.67, 0; BUF wk 16 9, $10.28, 2;
and five week-8 clusters on 8 tickets each ($14.32), of which BUF, IND and JAX each sat on all 8 losing tickets.

## K1. Repeated bust legs (printed only)

```
jq -s -c 'map(select(.o == "miss")) | group_by(.t + "|" + .sd) | map({leg: (.[0].t | split("-") | .[0][4:] + " " + .[1][7:] + " " + (.[2] // "")), sd: .[0].sd, tickets: (map(.tk) | unique | length), stake: ((map(.stake // 0) | add) * 100 | round / 100), ask: (map(.a // empty) | if length > 0 then (add / length * 100 | round / 100) else null end), bb: .[0].bb, pff: .[0].pffb, tim: (map(.timing) | unique | join("/")), d: .[0].d}) | sort_by(0 - .tickets) | .[0:15] | .[]' S/legs410.jsonl
```

Printed top: `KXNFLRECPROT` WAS at MIN S. Diggs (Dec 26) missed on 12 tickets ($58.93, ask 0.90, twin hi, PFF hi), and his `RECYDSPROT` floor on 7 more ($38.05);
then seven week-8 legs on 6–8 tickets each ($10–$14), the `PASSYDSPROT` C. Williams floor (Dec 25, 5 tickets, ask 0.93) and S. Kupp receiving yards (Nov 2, 5 tickets).
The `leg` string drops the `KX` prefix (`.[0][4:]` starts after `KXNF`).

## WF1. Chronological walk-forward of a bucket haircut on placed legs (printed only)

```
jq -s -c 'map(select(.timing == "pre_game" and .y != null and .a != null and .sd == "yes" and (.cls == "prot_floor_yes" or .cls == "std_prop_yes") and (.fam == "qb" or .fam == "recv" or .fam == "rush"))) | group_by(.t + "|" + .sd) | map(.[0] + {a: (map(.a)|add/length)}) | . as $U | ["2026-12-01", "2026-12-15"] | map(. as $cut | ($U | map(select(.d < $cut))) as $tr | ($U | map(select(.d >= $cut))) as $te | ["bb", "pffb"] | map(. as $f | (($tr | map(.y - .a) | add) / (($tr|length) + 50)) as $hp | (reduce ("hi", "mid", "lo") as $b ({}; .[$b] = ((($tr | map(select(.[$f] == $b) | .y - .a) | add) // 0) / (($tr | map(select(.[$f] == $b)) | length) + 50)))) as $hb | ($te | map(. as $r | {g, d0: ((.y - .a) * (.y - .a)), dp: ((.y - .a - $hp) * (.y - .a - $hp)), db: ((.y - .a - ($hb[$r[$f]] // $hp)) * (.y - .a - ($hb[$r[$f]] // $hp)))})) as $W | ($W|length) as $n | (($W | map(.db - .dp) | add) / $n) as $m | ($W | group_by(.g) | map((map(.db - .dp) | add) - (length) * $m)) as $C | ($C|length) as $c | {cut: $cut, feat: $f, train: ($tr|length), test: $n, test_games: $c, hb: ($hb | map_values(. * 1000 | round / 10)), hp: ($hp * 1000 | round / 10), brier_ask: (($W|map(.d0)|add)/$n*10000|round/10000), brier_pooled: (($W|map(.dp)|add)/$n*10000|round/10000), brier_bucket: (($W|map(.db)|add)/$n*10000|round/10000), dbr: ($m*100000|round/100000), t: ($m / ((($C|map(.*.)|add) * $c / ($c - 1)) | sqrt / $n) * 100 | round / 100)})) | add' S/legs410.jsonl
```

Haircuts shrink with 50 pseudo-legs. Both cut dates give the same split (no qualifying leg is dated Dec 1–14): train 102 legs (Oct–Nov), test 84 legs in 7 December games.
Training haircuts (points): twin hi −4.9, mid +1.6, lo −4.2; PFF hi −4.6, mid −1.7, lo −1.3; pooled −4.2.
Test Brier: ask 0.2095, pooled 0.2025, twin bucket 0.2025 (ΔBrier +0.00004, t 0.01), PFF bucket 0.2034 (+0.00094, t 0.21).

## S1. Shadow output (shadow_cla410_postmortem.jsonl)

```
cat S/qbx.jsonl S/tk410.jsonl S/legs410.jsonl | jq -n -c 'def nm: {"HIB": "HI_BLITZ", "HIBBAD": "HI_BLITZ_BAD_RESPONSE", "S1": "S1_RB_TOP_BLITZ", "HIP": "HI_PRESSURE", "INGAME": "IN_GAME", "PFFHI": "PFF_HI_BLITZ", "QBCAP3": "QB_CLUSTER_OVER_CAP3"}; def ypf: (.sd == "yes" and (.cls == "prot_floor_yes" or .cls == "std_prop_yes")); def pgf: (.fam == "qb" or .fam == "recv"); reduce inputs as $r ({Q: {}, F: {}, L: []}; if ($r | has("ratio")) then .Q[$r.k] = $r.ratio elif ($r | has("legs")) then reduce $r.legs[] as $l (.; .F[$r.tk + "|" + $l.t + "|" + $l.sd] = $l.f) else .L += [$r] end) | . as $S | ($S.L | map(select(ypf and pgf and .g != null)) | group_by(.tk + "|" + .g + "|" + .team) | reduce .[] as $c ({}; .[$c[0].tk + "|" + $c[0].g + "|" + $c[0].team] = ($c | length))) as $PT | ($S.L | map(select(ypf and pgf and .g != null)) | group_by(.g + "|" + .team) | reduce .[] as $c ({}; .[$c[0].g + "|" + $c[0].team] = ($c | map(.tk) | unique | length))) as $TG | ($S.L | group_by(.t + "|" + .sd) | reduce .[] as $c ({}; .[$c[0].t + "|" + $c[0].sd] = ($c | map(.tk) | unique | length))) as $RU | def tb: if . == null then null elif . < 0.3334 then "lo" elif . < 0.6667 then "mid" else "hi" end; $S.L[] | . as $l | (if .g != null and .team != null then ($S.Q[.g + "|" + .team] // null) else null end) as $qr | (ypf) as $yp | (pgf) as $pg | (if .timing == "in_game" then "1_in_game" elif .timing == "unknown" then "2_unknown_time" elif ($yp and $pg and $qr != null and $qr < 0.6) then "3_pass_yes_qb_bust" elif ($yp and $pg and .bb == "hi") then "4_pass_yes_hiblitz" elif ($yp and $pg) then "5_pass_yes_other" elif ($yp and .fam == "rush") then "6_rush_yes" elif ($yp and .fam == "td") then "7_td_yes" elif .cls == "prop_no_ceiling" then "8_no_ceiling" else "9_game_line" end) as $cat | (($S.F[.tk + "|" + .t + "|" + .sd] // []) | map(nm[.] // empty)) as $fl | {schema_version: "cla410.nfl05.postmortem.v1", generated_at_utc: "2026-12-28T05:45:00Z", ticket: .tk, leg_ticker: .t, side: .sd, leg_class: .cls, stat_family: .fam, game_id: .g, team: .team, opponent: .opp, timing: .timing, mins_before_kick: .mbk, ask: .a, outcome: .o, features: {def_blitz_rank_twin: .br, def_pressure_rank_twin: .pr, qb_resp_ypd: .resp, pff_nondl_rush_rank: .pff_r, pff_asof_ok: ((.d // "") >= "2026-12-26")}, buckets: {blitz: .bb, pressure: .pb, pff_blitz: .pffb}, flags: $fl, cluster: {team_game_key: (if .g != null and .team != null then .g + "|" + .team else null end), same_qb_yes_pass_legs_on_ticket: (if ($yp and $pg and .g != null) then $PT[.tk + "|" + .g + "|" + .team] else 0 end), tickets_carrying_team_game_pass_legs: (if .g != null and .team != null then ($TG[.g + "|" + .team] // 0) else 0 end)}, reuse: {tickets_carrying_this_leg: $RU[.t + "|" + .sd]}, postmortem: {qb_yards_ratio: $qr, qb_bust: (if $qr == null then null else ($qr < 0.6) end), miss_category: $cat}, promoted: false, action: "NONE", leg_adjust_pp: 0, max_stake_change_usd: 0}' > S/shadow_cla410_postmortem.jsonl
```

Contract check (printed): 2,422 rows; 2,422 with `promoted=false`, `action=NONE`, `leg_adjust_pp=0`, `max_stake_change_usd=0`;
flags HI_BLITZ 297, HI_BLITZ_BAD_RESPONSE 59, S1_RB_TOP_BLITZ 30, HI_PRESSURE 277, IN_GAME 246, PFF_HI_BLITZ 356, QB_CLUSTER_OVER_CAP3 70 (all equal the tk410 counts);
categories 1: 246, 2: 46, 3: 62, 4: 206, 5: 426, 6: 148, 7: 157, 8: 736, 9: 395 (A1 drops the 11 void/ungraded rows, hence 60/201/732 there);
182 rows with `pff_asof_ok`; 235 rows in QB-bust team-games; maximum leg reuse 12 tickets.
Recomputed from the shadow file: HIB unique pre-game priced legs 67 in 17 games, hit 62.7%, ask 81.9% (matches L2), and the A1 table (matches).

Field notes: `ask` and `outcome` are post-trade facts, so a pre-bet producer fills them as null / quote ask; `postmortem.*` is never available before kickoff.
`pff_asof_ok` is true for legs dated 2026-12-26 or later (snapshot 09:25 PT Dec 26, before the Dec 26 kickoffs); Dec 25 games are already in the snapshot.

## Traps met

1. **Reduce branch fall-through.** In E4 the first versions put every non-2026 `bzf.jsonl` row into the output branch (`.out += [$r]`) because the 2026 test sat in the same `elif`; the stream then died on `split` of a null ticker. Nest the season test inside the branch and only append rows that carry `cls`.
2. **Null game key.** Some legs have `gk` null; `$S.G[null]` stops jq with "Cannot index object with null". Use `($l.gk // "")[7:]` and `($S.G[$code] // null)`.
3. **Four `placed_at` formats** in `data/real_kalshi_combos.jsonl`: `YYYY-MM-DDTHH:MM:SS-08:00` (430), the same with microseconds (162), `...Z` (1) and `YYYY-MM-DD HH:MM:SS PT` (3); 8 null. `pt` in E4 handles all four; the offset sign must be negated to reach UTC.
4. **Timing is per ticket, not per leg.** 32 of 195 legs differ from CLA-221's labels because one leg sits on tickets placed before and after kickoff. Attribute timing to the ticket-leg.
5. **Kickoff offset.** Eastern to UTC is +4 h before 2026-11-01 and +5 h after; E4 switches on `gameday`.
6. **`flag_hi_bad` is a float string** (`"1.0"`), so `== "1"` silently selects nothing (first U1 attempt).
7. **Twin rank lives on the offence row.** `bzf.jsonl` row `tm` = offence, `d` = defence; `bz16r` is the defence's rank. A prop's `br` therefore describes its opponent.
8. **QBCAP3 ordering.** T1 ranks legs by `.a // 0`, so an unpriced leg (288 YES passing ticket-legs have no ask) is cut before any priced one. C1's priced variant avoids this.
