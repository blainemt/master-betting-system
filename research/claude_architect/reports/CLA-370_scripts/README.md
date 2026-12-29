# CLA-370 scripts: source-status leg-selection rules

Research only. Nothing here places orders, sends RFQs, opens a database or touches live code.
Results cover slates through 2026-12-26. No result for a game on or after 2026-12-27 was opened.
Python was refused in this runner; every number in the report comes from the inline jq
programs below, run from the repo root with absolute paths. The Python in the report
(section 8) was never executed.

## Files written by this brief

| file | rows | what |
|---|---:|---|
| `nfl_labels.jsonl` | 20,000 | slim ESPN NFL injury entries from the 25 snapshots in `data/raw/nfl_v4/injuries_current_2026*Z.json` (ts, team, key, st, pos, d) |
| `nfl_ticket_legs.jsonl` | 2,712 | NFL ticket-legs from `CLA-300_scripts/combo_grades.jsonl` (tk, ga, mt, sd, o, a, ev) |
| `nfl_legs_labeled.jsonl` | 1,153 | unique NFL prop legs (ticker + side) with the ESPN label in force at 12:00 UTC of the game date |

Inputs reused unchanged: `CLA-300_scripts/shadow_hist_t60_v4_nba.jsonl` (15,686 NBA legs at
tip - 60 min with the frozen v4 cells) and `CLA-300_scripts/shadow_placed_ticket_legs_v4.jsonl`
(11,130 placed ticket-legs, Dec 1-26; contains no voided legs, see CLA-300 trap 2).

## Programs (bodies exactly as run; single line each)

P1 NFL label extract (`cat data/raw/nfl_v4/injuries_current_2026*Z.json | jq -c '<P1>' > nfl_labels.jsonl`):

```
(.timestamp | sub("\\.[0-9]+";"") | fromdateiso8601) as $ts | .injuries[] | .injuries[] | {ts: $ts, team: .athlete.team.abbreviation, key: (((.athlete.firstName // "")[0:1]) + ((.athlete.lastName // "") | ascii_upcase | gsub("[^A-Z]";"") | sub("(JR|SR|II|III|IV)$";""))) | ascii_upcase, st: .status, pos: .athlete.position.abbreviation, d: (.date // null)}
```

P2 NFL ticket legs (`jq -c '<P2>' CLA-300_scripts/combo_grades.jsonl > nfl_ticket_legs.jsonl`):

```
. as $t | .legs[] | select(.sp == "nfl") | {tk: $t.tk, ga: $t.ga, mt, sd, o, a, ev}
```

P3 NFL label join (`cat nfl_labels.jsonl nfl_ticket_legs.jsonl | jq -c -n '<P3>' > nfl_legs_labeled.jsonl`).
A first version that scanned the label list per leg took about 11 minutes; this lookup version runs in under a second.

```
def mon: {"SEP":"09","OCT":"10","NOV":"11","DEC":"12","JAN":"01"}; reduce inputs as $r ({D: {}, S: {}, T: []}; if ($r|has("st")) then .D[($r.ts|tostring) + "|" + $r.team + "|" + $r.key] = $r | .S[$r.ts|tostring] = $r.ts else .T += [$r] end) | .D as $D | (.S | [.[]] | sort) as $S | (.T | map(select(.mt | test("^KXNFL(GAME|SPREAD|TOTAL|TEAMTOTAL)-") | not)) | unique_by(.mt + .sd)) | .[] | (.mt | capture("^(?<s>[A-Z]+)-(?<y>[0-9]{2})(?<m>[A-Z]{3})(?<dd>[0-9]{2})(?<g>[A-Z]+)-(?<p>[A-Z]+)(?<j>[0-9]*)-(?<ln>[0-9.]+)")) as $c | ("20" + $c.y + "-" + mon[$c.m] + "-" + $c.dd + "T12:00:00Z" | fromdateiso8601) as $asof | ([2,3] | map(. as $k | $c.p[0:$k]) | map(select(. as $x | ($c.g | startswith($x)) or ($c.g | endswith($x)))) | .[0]) as $tm | ($c.p[($tm|length):]) as $key | ({"JAC":"JAX","WAS":"WSH"}[$tm] // $tm) as $etm | ($S | map(select(. <= $asof)) | max) as $sts | (if $sts then $D[($sts|tostring) + "|" + $etm + "|" + $key] else null end) as $lab | {mt, sd, o, a, prot: ($c.s | endswith("PROT")), date: ($asof | todate | .[0:10]), tm: $etm, key: $key, snap_age_h: (if $sts then (($asof - $sts)/3600 | round) else null end), st: ($lab.st // (if $sts then "NOT_LISTED" else "NO_SNAPSHOT" end)), lab_d: ($lab.d // null)}
```

P4 NFL hit minus ask by label, player-game clusters (`jq -s -c '<P4>' nfl_legs_labeled.jsonl`):

```
map(select(.o == "hit" or .o == "miss") | select(.a != null and .snap_age_h != null)) | map(. + {h: (if .o=="hit" then 1 else 0 end)}) | group_by(.st) | map(. as $g | ($g | group_by(.date + .key) | map({r: (map(.h - .a) | add), m: length})) as $cl | {st: $g[0].st, legs: length, pg: ($cl|length), yes: (map(select(.sd=="yes"))|length), hit: (map(.h)|add/length*1000|round/1000), ask: (map(.a)|add/length*1000|round/1000), d_pp: ((map(.h - .a)|add/length)*1000|round/10), se_pp: (($cl | map(.r * .r) | add | sqrt) / length * 1000 | round / 10), brier_ask: (map((.a - .h)*(.a - .h))|add/length*10000|round/10000)})[]
```

P5 NFL truncation check (`jq -s -c '<P5>' nfl_labels.jsonl`): every team has exactly 25 entries per snapshot, newest first.

```
. as $all | (map(.ts) | unique) as $T | ($all | map(select(.ts == $T[-4]))) as $late | ($all | map(select(.ts == $T[14]))) as $early | ($late | map(.team + "|" + .key)) as $lk | {early_snap: ($T[14] | todate), late_snap: ($T[-4] | todate), early_out_ir: ($early | map(select(.st == "Out" or .st == "Injured Reserve")) | length), vanished: ($early | map(select((.st == "Out" or .st == "Injured Reserve") and ((.team + "|" + .key) as $k | $lk | index($k) | not))) | length), late_oldest_entry: ($late | group_by(.team) | map(map(.d) | min) | sort | {min: .[0], median: .[16], max: .[-1]})}
```

P6 NBA rule-group calibration (`jq -s -c '<P6>' CLA-300_scripts/shadow_hist_t60_v4_nba.jsonl`):

```
def avg: if length == 0 then null else (add / length * 10000 | round / 10000) end; def summ: {n: length, void: (map(select(.void == true))|length), s: (map(select(.void != true and .result != null))|length), hit: (map(select(.void != true and .result != null) | .result) | avg), p: (map(select(.void != true and .result != null) | .p_ref) | avg), brier: (map(select(.void != true and .result != null) | (.p_ref - .result) * (.p_ref - .result)) | avg)}; map(select(.p_ref != null and .p_ref >= 0.85 and .phase == "pre")) | map(. + {grp: (if (.void_cell | test("^OUT")) then "MUST_SWAP" elif (.swap_priority == "should") then "SHOULD_SWAP" else "PASS" end), band: (if .p_ref < 0.90 then "85-90" elif .p_ref < 0.95 then "90-95" else "95+" end), third: (if .slate <= "2026-12-10" then "T1" elif .slate <= "2026-12-18" then "T2" else "T3" end)}) | (group_by([.grp, .band]) | map({g: .[0].grp, b: .[0].band} + summ))[], (map(select(.grp == "PASS")) | group_by([.third, (.p_ref >= 0.90)]) | map({t: .[0].third, p90: (.[0].p_ref >= 0.90)} + summ))[]
```

P7 Player concentration per slate (`jq -s -c '<P7>' CLA-300_scripts/shadow_placed_ticket_legs_v4.jsonl`):

```
map(select(.ticket != null)) | group_by(.slate) | map({slate: .[0].slate, tickets: (map(.ticket)|unique|length), stake: (map({t: .ticket, s: (.placed_stake_usd // 0)}) | unique_by(.t) | map(.s) | add | . * 100 | round / 100), max_player_tickets: (map(select(.player_key != null)) | group_by(.player_key) | map(map(.ticket)|unique|length) | max), live_legs: (map(select(.phase == "live"))|length)}) | .[-10:][]
```

P8 After-tip vs pre-game, unique legs, game clusters (`jq -s -c '<P8>' CLA-300_scripts/shadow_placed_ticket_legs_v4.jsonl`):

```
map(select(.ticket != null and .result != null and .ask_paid != null and (.phase == "live" or .phase == "pre"))) | group_by(.phase) | map(.[0].phase as $ph | (group_by(.ticker + .side) | map({h: .[0].result, a: (map(.ask_paid)|add/length), g: (.[0].ticker | split("-") | .[1])})) as $u | ($u | group_by(.g) | map(map(.h - .a) | add)) as $cl | {phase: $ph, uniq: ($u|length), games: ($cl|length), hit: ($u|map(.h)|add/length*1000|round/1000), ask: ($u|map(.a)|add/length*1000|round/1000), d_pp: (($u|map(.h - .a)|add/length)*1000|round/10), se_game_pp: (($cl|map(.*.)|add|sqrt)/($u|length)*1000|round/10)})[]
```

## Traps met

1. `cd dir && jq ... > file` is refused; use absolute paths on both sides of the redirect.
2. The first P3 draft scanned 20,000 label rows per leg and took about 11 minutes; build a keyed lookup with `reduce` first.
3. Month map must include SEP (one placed NFL leg is from September).
4. `map(select(.ts == (map(.ts) | ...)))` evaluates the inner `map` on each element; bind the whole array with `. as $all` first.
5. ESPN NFL snapshot entries carry `Active` for players who were on the report and were cleared. It is a status, not "not listed".
