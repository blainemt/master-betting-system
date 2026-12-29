# CLA-326 scripts: leg-selection rules for NBA threes legs (catalog NBA-04, wide-open 3PA)

Built 2026-12-27 by Claude Architect Worker 7. Read-only on `data/`. Report:
`../cla-326_leg_selection_rules_wide_open_3pa_frequency_6_ft.md`.

**What ran and what did not.** `python3 -c "print(1)"` was refused in this runner, and so is `jq -f`. Every
number and every output file came from the jq programs below, pasted inline between single quotes.
`cla326_threes_rules.py` is a port of `stage_tagger.jq` and has **never been executed**. First step wherever
Python runs: `python3 cla326_threes_rules.py --selftest`.

**Holdout.** Outcomes through 2026-12-26 only. The Dec 27 receipts were read for legs, bid, ask and stake;
no result or settlement field was read.

Paths below are relative to `research/claude_architect/reports/`. `R` = `CLA-326_scripts`.

## Files

| File | Rows | What it is |
|---|---|---|
| `stage_tagger.jq` | | rule tagger `cla326.rules.v1`: ticket rows + slim shadow rows -> leg, ticket and slate rows |
| `cla326_threes_rules.py` | | Python port with `--selftest` and `swap_candidates`. Never executed |
| `tests/fixture_tagger.jsonl`, `tests/expected_tagger.jsonl` | 4 / 6 | one synthetic ticket of four legs plus three shadow rows; tagger output on it |
| `d27_tickets_threes.jsonl` | 28 | today's receipts reduced to `tag, ts_pt, slate_date, stake, n_legs, target_multiple, posted_mult, legs3[]` |
| `sh_slim_d27.jsonl` | 3,756 | CLA-231 shadow rows for Dec 27 reduced to the fields the tagger reads |
| `shadow_cla326_2026-12-27.jsonl` | 88 | tagger output: 59 leg rows, 28 ticket rows, 1 slate row |
| `p1_rows.jsonl` | 7,165 | out-of-fold box ladder rows, rungs 1 and 2, with team, opponent, `t36`, `wo36`, projected minutes |
| `p1_pair_dependence.jsonl` | 2 | pair correlations of rung-1 floors at cuts 0.80 and 0.70 |
| `p3b_volume_flag_real_legs.json` | 1 | volume flag, expanding cut-offs, flagged against the rest |
| `p3c_rule_cell_by_third.jsonl` | 11 | rung 1 at 85–95c by chronological third, with Brier scores |
| `p4_fwd26_threes.jsonl` | 35 | Dec 26 YES threes legs with volume flags built from games through Dec 25 |
| `p5b_ticket_threes_exposure.json` | 1 | real tickets: threes block size, block clean against asks, sole-miss counts |
| `p5c_copy_concentration.jsonl` | 28 | per slate: share of stake on the most-copied threes leg |
| `p9_real_leg_pairs.jsonl` | 6 | real-leg pair correlations (same player, teammates, opponents) |

## Check values

| Check | Value |
|---|---|
| `p1_rows.jsonl` | 7,165 rows, 3,581 at rung 1, 966 rung-1 rows with `p >= 0.8`, 0 unjoined, 31 dates, 205 games |
| Rung-1 YES legs, tight quote (`legs141.jsonl`) | 817 legs, hit 0.8250, ask 0.8235; 85–95c: 343 legs, hit 0.9155, ask 0.8906 |
| Placed protected rung 1 / rung 2+ | 109 legs hit 0.8899 at 0.8821; 19 legs hit 0.7368 at 0.8484 |
| Pair correlation, cut 0.80 | teammates −0.0218 (847 pairs), opponents −0.0284 (1,144), cross-game −0.0032 (17,238) |
| Same player threes x points (real legs) | 342 pairs, 0.3066 ± 0.0846 |
| Dec 26 preview cell | flagged 5 of 5, rest 4 of 7 |
| Today | 28 tickets, $80.8797, 59 distinct threes legs; tags: 19 `NO_CEILING`, 2 `RUNG2_PLUS`, 17 `MID_BELOW_FLOOR`, 23 `PLAYER_SHARE_OVER_25`, 19 `WO_VOLUME_HIGH`, 5 `WIDE_QUOTE`; 19 tickets `BLOCK_UNDER_BUDGET` |
| Fixture | leg tags 3 / 8 / 3 / 1, ticket tags 4, block product 0.43283 |
| `wo36` vs `t36` | r = 0.8006 on 4,555 eligible rows of `CLA-231_scripts/feat231.jsonl` (CLA-231 §7.4 says 0.989) |

## Programs (each is one line; paste between single quotes)

### Tagger

```
cat data/real_bets/2026-12-27_D27_*.json | jq -c '{tag, ts_pt, slate_date, stake, n_legs, target_multiple, posted_mult, protected_picks, legs3: [.legs[] | select((.series // "") | test("KXNBA3PT")) | {ticker, side, series, player, rung, ask: .side_ask, bid: .side_bid, model_p, rank_p, game_key, start_utc, phase, injury_status, protected}], nba_legs: ([.legs[] | select(.sport == "NBA")] | length), by_kind: ([.legs[] | .kind] | group_by(.) | map({k: .[0], n: length}))}' > R/d27_tickets_threes.jsonl
jq -c '{sh: 1, player_key, rung, side, p_base, wo36, tpa36, audit_status, injury_status, team, opponent, stale: ((.flags | index("STALE_BOX_TEAM")) != null), rated}' CLA-231_scripts/shadow_nba04_2026-12-27.jsonl > R/sh_slim_d27.jsonl
cat R/d27_tickets_threes.jsonl R/sh_slim_d27.jsonl | jq -n -c '<stage_tagger.jq>' > R/shadow_cla326_2026-12-27.jsonl
cat R/tests/fixture_tagger.jsonl | jq -n -c '<stage_tagger.jq>'          # compare with tests/expected_tagger.jsonl
```

### P1 rows and pair dependence

```
cat CLA-231_scripts/feat231.jsonl CLA-231_scripts/wf231_v2.json | jq -n -c 'reduce inputs as $r ({L: {}, F: []}; if ($r | has("folds")) then .F = [$r.folds[] | .fold as $f | .te[] | select(.k <= 2) | {date, gid, id, k, y, p: .p0, pp, fold: $f}] else .L[$r.gid + "|" + $r.id] = {n: $r.n, t: $r.t, o: $r.o, st: $r.st, t36: $r.t36, wo36: $r.wo36, pm: $r.pm, dat: $r.dat, das: $r.das} end) | .L as $L | .F[] | . + ($L[.gid + "|" + .id] // {})' > R/p1_rows.jsonl

jq -s -c 'def pst(key; cls): group_by(key) | map(. as $g | [range(0; length) as $i | range($i + 1; length) as $j | [$g[$i], $g[$j]] | select(.[0].id != .[1].id) | select(cls)] | select(length > 0) | {n: length, num: (map((.[0].y - .[0].p) * (.[1].y - .[1].p)) | add), den: (map((.[0].p * (1 - .[0].p) * .[1].p * (1 - .[1].p)) | sqrt) | add), bm: (map((1 - .[0].y) * (1 - .[1].y)) | add), ebm: (map((1 - .[0].p) * (1 - .[1].p)) | add), bh: (map(.[0].y * .[1].y) | add), ebh: (map(.[0].p * .[1].p) | add)}) | (map(.num) | add) as $N | (map(.den) | add) as $D | ($N / $D) as $rho | length as $G | {clusters: $G, pairs: (map(.n) | add), rho: $rho, se: (((map((.num - $rho * .den) | . * .) | add) * $G / ($G - 1) | sqrt) / $D), both_miss: (map(.bm) | add), exp_both_miss: (map(.ebm) | add), both_hit: (map(.bh) | add), exp_both_hit: (map(.ebh) | add)}; . as $all | [0.8, 0.7][] as $c | ($all | map(select(.k == 1 and .p >= $c))) as $R | {cut: $c, legs: ($R | length), hit: (($R | map(.y) | add) / ($R | length)), p: (($R | map(.p) | add) / ($R | length)), same_team: ($R | pst(.gid; .[0].t == .[1].t)), opp_team: ($R | pst(.gid; .[0].t != .[1].t)), cross_game: ($R | pst(.date; .[0].gid != .[1].gid))}' R/p1_rows.jsonl > R/p1_pair_dependence.jsonl
```

Correlation = sum of centred residual products over sum of `sqrt(p q p q)`; standard error from per-cluster
sums (games for same-game pairs, dates for cross-game pairs).

### P2 game environment (printed, not saved)

```
cat R/p1_rows.jsonl CLA-141_scripts/tot141.jsonl | jq -n -c 'reduce inputs as $r ({G: {}, R: []}; if ($r | has("ou")) then .G[$r.id] = $r else .R += [$r] end) | .G as $G | [.R[] | select(.k == 1 and .p >= 0.8) | ($G[.gid]) as $g | select($g != null and $g.ou != null and $g.sp != null) | ($g.mres - $g.sp) as $hm | . + {ou: $g.ou, tres: $g.tres, tm: (if .t == $g.h then $hm else (0 - $hm) end), fav: (if .t == $g.h then (0 - $g.sp) else $g.sp end), home: (.t == $g.h)}] as $R | def cl: length as $n | if $n == 0 then {n: 0} else ((map(.y - .p) | add) / $n) as $m | (map(.gid) | unique | length) as $K | (group_by(.gid) | map((map(.y - .p) | add) - $m * length) | map(. * .) | add) as $ss | {n: $n, games: $K, hit: ((map(.y) | add) / $n), p: ((map(.p) | add) / $n), d: $m, se: (if $K > 1 then (($ss * $K / ($K - 1)) | sqrt) / $n else null end)} end; {all: ($R | cl), post_total_low15: ($R | map(select(.tres <= -15)) | cl), post_total_high15: ($R | map(select(.tres >= 15)) | cl), post_lost15: ($R | map(select(.tm <= -15)) | cl), post_won15: ($R | map(select(.tm >= 15)) | cl), pre_fav8: ($R | map(select(.fav >= 8)) | cl), pre_dog8: ($R | map(select(.fav <= -8)) | cl), starter: ($R | map(select(.st)) | cl), bench: ($R | map(select(.st | not)) | cl)} | to_entries[]'
```

In `tot141.jsonl`, `sp` is the home spread (negative = home favoured), `tres` = total minus closing total,
`mres` = home margin plus `sp`. The report's other splits (`ou` bands, home/away, projected minutes) use the
same `cl` with a different `select`.

### P3 real plain-series legs (`CLA-141_scripts/legs141.jsonl`, `mk == "3"`)

Common filter: `.mk == "3" and .side == "yes" and .bid != null and (.ask - .bid) < 0.05`.

```
# P3a rung x ask band
jq -s -c '[.[] | select(.mk == "3" and .side == "yes" and .bid != null and .ask != null and (.ask - .bid) < 0.05)] as $R | def band: if . < 0.8 then "a<80" elif . < 0.85 then "b80-85" elif . < 0.9 then "c85-90" elif . < 0.95 then "d90-95" else "e95+" end; def cl(f): (map(.dt) | unique | length) as $G | length as $n | ((map(f) | add) / $n) as $m | (group_by(.dt) | map((map(f) | add) - $m * length) | map(. * .) | add) as $ss | {dates: $G, mean: $m, se: (if $G > 1 then (($ss * $G / ($G - 1)) | sqrt) / $n else null end)}; $R | group_by([(if .thr >= 3 then 3 else .thr end), (.ask | band)]) | map({thr: (if .[0].thr >= 3 then 3 else .[0].thr end), band: (.[0].ask | band), n: length, hit: ((map(.hit) | add) / length), ask: ((map(.ask) | add) / length), mid: ((map((.ask + .bid) / 2) | add) / length), cp: ((map(.cp) | add) / length), d_ask: cl(.hit - .ask), d_mid: cl(.hit - (.ask + .bid) / 2)}) | .[]' CLA-141_scripts/legs141.jsonl

# P3b volume flag, expanding cut-offs (66.7th percentile of legs asked 80c+ on earlier dates, 60+ legs)
jq -s -c '[.[] | select(.mk == "3" and .side == "yes" and .bid != null and (.ask - .bid) < 0.05 and .t36 != null)] as $R | ($R | map(.dt) | unique) as $D | def q66(f): (map(f) | sort) as $s | $s[(($s | length) * 2 / 3) | floor]; def mean0: if length == 0 then null else (add / length) end; def cmp(fl): map(select(fl)) as $F | map(select(fl | not)) as $N | ($F | length) as $nf | ($N | length) as $nn | if ($nf == 0 or $nn == 0) then {nf: $nf, nn: $nn} else (($F | map(.hit - .ask) | add) / $nf) as $mf | (($N | map(.hit - .ask) | add) / $nn) as $mn | (group_by(.dt) | map(((map(select(fl)) | map(.hit - .ask - $mf) | add // 0) / $nf) - ((map(select(fl | not)) | map(.hit - .ask - $mn) | add // 0) / $nn))) as $dg | ($dg | length) as $G | {nf: $nf, hitf: ($F | map(.hit) | mean0), askf: ($F | map(.ask) | mean0), nn: $nn, hitn: ($N | map(.hit) | mean0), askn: ($N | map(.ask) | mean0), diff: ($mf - $mn), se: ((($dg | map(. * .) | add) * $G / ($G - 1)) | sqrt), dates: $G} end; [$D[] as $d | ($R | map(select(.dt < $d and .ask >= 0.8))) as $prior | select(($prior | length) >= 60) | ($prior | q66(.t36)) as $ct | ($prior | q66(.wo36)) as $cw | $R[] | select(.dt == $d) | . + {ft: (.t36 > $ct), fw: (.wo36 > $cw), ct: $ct, cw: $cw}] as $T | {n_test: ($T | length), r1_80_95_t36: ($T | map(select(.thr == 1 and .ask >= 0.8 and .ask < 0.95)) | cmp(.ft)), r1_80_95_wo36: ($T | map(select(.thr == 1 and .ask >= 0.8 and .ask < 0.95)) | cmp(.fw)), r1_90plus_wo36: ($T | map(select(.thr == 1 and .ask >= 0.9)) | cmp(.fw)), r1_80_90_wo36: ($T | map(select(.thr == 1 and .ask >= 0.8 and .ask < 0.9)) | cmp(.fw)), r2up_80_95_wo36: ($T | map(select(.thr >= 2 and .ask >= 0.8 and .ask < 0.95)) | cmp(.fw)), r1_fixed435: ($T | map(select(.thr == 1 and .ask >= 0.8 and .ask < 0.95)) | cmp(.wo36 > 4.353))}' CLA-141_scripts/legs141.jsonl > R/p3b_volume_flag_real_legs.json
```

The difference's standard error is the date-clustered linearisation of (flagged mean − rest mean).
P3c (`p3c_rule_cell_by_third.jsonl`) is the P3a filter with `thr == 1 and ask in [0.85, 0.95)`, split by the
date's index in the sorted date list (first, middle, last third), adding Brier against ask, mid and `cp`.
The NO-ceiling table is the same `cl` on `side == "no" and ask >= 0.9`, grouped by `thr`.

### P4 Dec 26 preview

```
cat CLA-231_scripts/ga231.jsonl CLA-236_scripts/fwd26_legs.jsonl | jq -n -c 'reduce inputs as $r ({P: {}, L: {min: 0, t3: 0, s3: 0}, dmax: "", legs: []}; if ($r | has("P")) then (.dmax = ([.dmax, $r.date] | max)) | reduce $r.P[] as $p (.; .P[$p.id] = ((.P[$p.id] // {min: 0, t3: 0, s3: 0, g: 0}) | .min += $p.min | .t3 += $p.t3 | .s3 += $p.s3 | .g += 1) | .L.min += $p.min | .L.t3 += $p.t3 | .L.s3 += $p.s3) else .legs += [$r] end) | .L as $L | .P as $P | .dmax as $dmax | .legs[] | select(.ser != null) | select(.ser | test("3PT")) | select(.side == "yes") | ($P[.id // "x"]) as $h | . + {dmax: $dmax, g: ($h.g // null), wo36: (if $h then 36 * ($h.s3 + 100 * $L.s3 / $L.min) / ($h.min + 100) else null end), t36: (if $h then 36 * ($h.t3 + 100 * $L.t3 / $L.min) / ($h.min + 100) else null end)} | . + {fw: (if .wo36 then .wo36 > 4.353 else null end), ft: (if .t36 then .t36 > 6.479 else null end)}' > R/p4_fwd26_threes.jsonl
```

`dmax` on every row is 2026-12-25: no Dec 26 game is in `ga231.jsonl`, so the features are as-of. Note that the
`g` field of a `fwd26_legs.jsonl` row (game id) is overwritten here by the player's prior game count.
Cell: `.prot and .k == 1 and .ask >= 0.8 and .ask <= 0.95`, split on `.fw` (control: `.ft`).

### P5 real tickets (`CLA-305_scripts/ticket_legs_rung.jsonl`)

```
# P5a unique placed YES threes legs, hit against ask
jq -s -c '[.[] | select((.m | test("KXNBA3PT")) and .s == "yes" and .y != null and .a != null)] | group_by(.m) | map({m: .[0].m, ld: .[0].ld, prot: .[0].prot, th: .[0].th, y: .[0].y, a: ((map(.a) | add) / length)}) as $U | def cl: (map(.ld) | unique | length) as $G | length as $n | if $n == 0 then {n: 0} else ((map(.y - .a) | add) / $n) as $m | (group_by(.ld) | map((map(.y - .a) | add) - $m * length) | map(. * .) | add) as $ss | {n: $n, dates: $G, hit: ((map(.y) | add) / $n), ask: ((map(.a) | add) / $n), d: $m, se: (if $G > 1 then (($ss * $G / ($G - 1)) | sqrt) / $n else null end)} end; {prot_r1: ($U | map(select(.prot and .th == 1)) | cl), prot_r2up: ($U | map(select(.prot and .th >= 2)) | cl), plain_r1: ($U | map(select((.prot | not) and .th == 1)) | cl), plain_r2up: ($U | map(select((.prot | not) and .th >= 2)) | cl)} | to_entries[]' CLA-305_scripts/ticket_legs_rung.jsonl

# P5b threes block per ticket
jq -s -c 'def prodl: reduce .[] as $x (1; . * $x); [group_by(.tk)[] | select(all(.[]; .y != null and .a != null)) | . as $L | ($L | map(select((.m | test("KXNBA3PT")) and .s == "yes"))) as $T | {tk: $L[0].tk, ld: $L[0].ld, stake: $L[0].stake, n: ($L | length), nba: ($L | map(select(.sp == "nba")) | length), win: (all($L[]; .y == 1)), miss: ($L | map(select(.y == 0)) | length), n3: ($T | length), n3miss: ($T | map(select(.y == 0)) | length), maxgame: ($T | group_by(.lad | split("|") | .[0]) | map(length) | max // 0), pa: ($L | map(.a) | prodl), pa3: ($T | map(.a) | prodl), w3: (all($T[]; .y == 1))}] as $K | def bk: if .n3 == 0 then "0" elif .n3 == 1 then "1" elif .n3 == 2 then "2" elif .n3 <= 4 then "3-4" else "5+" end; {tickets: ($K | length), by_n3: ($K | map(select(.nba > 0)) | group_by(bk) | map({n3: (.[0] | bk), tickets: length, wins: (map(select(.win)) | length), three_set_clean: (map(select(.w3)) | length), exp_three_clean_ask: (map(.pa3) | add), sole3: (map(select(.miss == 1 and .n3miss == 1)) | length)})), by_maxgame: ($K | map(select(.n3 >= 2)) | group_by(.maxgame) | map({maxgame: .[0].maxgame, tickets: length, three_set_clean: (map(select(.w3)) | length), exp_three_clean_ask: (map(.pa3) | add)}))}' CLA-305_scripts/ticket_legs_rung.jsonl > R/p5b_ticket_threes_exposure.json

# P5c share of each slate's stake on one threes leg
jq -s -c '[.[] | select(.y != null)] | group_by(.ld) | map(. as $D | ($D | group_by(.tk) | map(.[0].stake) | add) as $S | ($D | group_by(.tk) | length) as $NT | ($D | map(select((.m | test("KXNBA3PT")) and .s == "yes")) | group_by(.m) | map({m: .[0].m, y: .[0].y, copies: length, share: ((map(.stake) | add) / $S)})) as $U | select(($U | length) > 0) | {ld: $D[0].ld, tickets: $NT, stake: $S, n3: ($U | length), max_share: ($U | map(.share) | max), max_copies: ($U | map(.copies) | max), missed: ($U | map(select(.y == 0)) | length), share_any_missed3: (($D | group_by(.tk) | map(select(any(.[]; (.m | test("KXNBA3PT")) and .s == "yes" and .y == 0)) | .[0].stake) | add // 0) / $S)}) | map(select(.tickets >= 5)) | .[]' CLA-305_scripts/ticket_legs_rung.jsonl > R/p5c_copy_concentration.jsonl
```

The saved P5b and P5c files carry a few more summary fields than these trimmed programs print.

### P9 real-leg pairs

```
jq -s -c 'def pst(pairs): map(. as $g | [pairs] | select(length > 0) | {dt: $g[0].dt, n: length, num: (map((.[0].hit - .[0].p) * (.[1].hit - .[1].p)) | add), den: (map((.[0].p * (1 - .[0].p) * .[1].p * (1 - .[1].p)) | sqrt) | add), bh: (map(.[0].hit * .[1].hit) | add), em: (map(.[0].p * .[1].p) | add), ea: (map(.[0].ask * .[1].ask) | add)}) | group_by(.dt) | map({n: (map(.n) | add), num: (map(.num) | add), den: (map(.den) | add), bh: (map(.bh) | add), em: (map(.em) | add), ea: (map(.ea) | add)}) | (map(.num) | add) as $N | (map(.den) | add) as $D | ($N / $D) as $rho | length as $G | {dates: $G, pairs: (map(.n) | add), rho: $rho, se: (((map((.num - $rho * .den) | . * .) | add) * $G / ($G - 1) | sqrt) / $D), both_hit: (map(.bh) | add), exp_mid: (map(.em) | add), exp_ask: (map(.ea) | add)}; [.[] | select(.side == "yes" and .bid != null and (.ask - .bid) < 0.05 and .ask >= 0.8) | . + {p: ((.ask + .bid) / 2)}] as $R | {same_player_3x_pts: ($R | group_by([.dt, .player]) | pst(. as $h | ($h[] | select(.mk == "3" and .thr == 1)) as $a | ($h[] | select(.mk == "p")) as $b | [$a, $b])), teammates_3x3: ($R | map(select(.mk == "3" and .thr == 1)) | group_by([.dt, .gid, .team]) | pst(. as $h | range(0; $h | length) as $i | range($i + 1; $h | length) as $j | [$h[$i], $h[$j]])), opponents_3x3: ($R | map(select(.mk == "3" and .thr == 1)) | group_by([.dt, .gid]) | pst(. as $h | range(0; $h | length) as $i | range($i + 1; $h | length) as $j | [$h[$i], $h[$j]] | select(.[0].team != .[1].team)))} | to_entries[]' CLA-141_scripts/legs141.jsonl
```

## Traps

- A jq closure argument cannot see a `$variable` bound inside the function that calls it. Pass the group as
  `.` and bind it in the caller (`pst(. as $h | ...)`).
- `map(.y) | add` returns null when every `y` is null, and null divided by a count aborts the pass. Filter
  ungraded rows (`.y != null and .a != null`) before any mean, and guard empty arms.
- Leg quotes differ between tickets placed minutes apart. The leg row's `ask` and `bid` are means; the
  `WIDE_QUOTE`, `EMPTY_BOOK` and `MID_BELOW_FLOOR` tags use each ticket's own quote (`any`).
- The ticket floor is read from the tag (`90` in the tag means a 90% ticket, anything else 85%). Pass the floor
  explicitly before using the tagger on tickets with other naming.
- BP-59 (`research/live_snipe/preplacement_gate.py:160`, function at 336–350) refuses threes NO legs on the
  plain series only. Protected-series NO legs pass it.
- Receipts in `data/real_bets/` hold every leg with `side_ask`, `side_bid`, `series`, `rung`, `game_key`,
  `start_utc`, `phase` and `leg_type`: a ready pre-bet source. Do not read result fields for a sealed date.
- CLA-231 shadow rows cover rungs 1–6 only and one row per player key; a rung-7 leg or an unlisted player gets
  `NO_SHADOW_ROW`.

## Timing

About 40 minutes of wall clock and roughly 45 tool turns; no background jobs.
