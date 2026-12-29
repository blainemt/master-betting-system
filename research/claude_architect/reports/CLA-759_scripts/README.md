# CLA-759 scripts: cross-sport transfer of the CLA-712 re-quote priority, v2 gate and *PROT series rule

Claude Architect worker 3, 2026-12-28, 09:30 to about 10:05 AM PT. Research, spec and prototype only.

- `python3` needed approval in this runner and `jq -f` is refused, so **every number in the report comes from the inline single-line jq programs below, run exactly as shown**. `stage_rq759_v3.jq` is the same stage text, saved for reading. `cla759_rq_priority_v3.py` and `test_cla759_rq_priority_v3.py` are a port and a unittest written against `fixtures759_expected.jsonl`; **they were not executed**.
- No SQLite database, `-wal`/`-shm` file, parquet file or protected app was opened. No network call, order or RFQ. No production file was edited, no daemon was touched, no git command was run.
- Holdout: outcomes are read only for legs on games before Dec 27 (`CLA-712_scripts/r712.jsonl` and `shadow_v2_research.jsonl` Dec 3–26; `CLA-715_scripts/placed_asof.jsonl` Dec 1–25; `research/loss_autopsy/legs_all.jsonl` filtered on slate date < Dec 27 **and** ticker date token not in 26DEC27–31). The prewarm pool builds (Dec 26 19:19 to Dec 28 04:31 PT) are read for **pre-start quotes only** (ask, bid, phase, start); no result field exists in them and none was joined.

`R` = `/workspace/master-betting/research/claude_architect/reports`, `S` = `R/CLA-759_scripts`. Type both in full when pasting (the runner refuses shell variables).

## Files

| File | Rows | What |
|---|---:|---|
| `snap759.jsonl` | 24,577 | `CLA-704_scripts/poolsnap704.jsonl` rows joined to the CLA-704 corrected start `se` = min(stamped start, `g0.se`) |
| `legs759.jsonl` | 1,050 | One row per leg: first pre-start sighting (screen) and last own pre-start sighting, game's last pre-start build, `vanish`, `dmid` (cents), widths in cents, lead at screen |
| `shadow759_pool.jsonl` | 1,050 | `cla759.rq_priority.v3` shadow rows for every pool leg (quote fields only) |
| `fixtures759.jsonl` | 15 | Constructed stage inputs (Protas STD, *PROT 96/4 and 95.5/3, NFL wide *PROT, late window, NCAAB, NCAAF early, MLB early, non-core) |
| `fixtures759_expected.jsonl` | 15 | Stage outputs for the fixtures; every case was checked by hand against the spec in the report (15/15) |
| `stage_rq759_v3.jq` | — | The stage program |
| `cla759_rq_priority_v3.py`, `test_cla759_rq_priority_v3.py` | — | Port and parity tests (**not executed**) |
| `multiple_testing_ledger.jsonl` | — | Looks counted in this brief |

## Builds

E1 `snap759`:
```
cat R/CLA-704_scripts/poolgate704.jsonl R/CLA-704_scripts/poolsnap704.jsonl | jq -n -c 'reduce inputs as $r ({G:{},R:[]}; if ($r|has("g0")) then .G[($r.gu|tostring)+"|"+$r.key] = $r.g0.se else .R += [$r] end) | .G as $G | .R[] | (.tk+":"+.s) as $k | {k:$k, gu, sp, kind, prot, gk, s, a, b, ph, su, se: ([.su, ($G[(.gu|tostring)+"|"+$k] // .su)]|min)}' > S/snap759.jsonl
```

E2 `legs759`:
```
jq -s -c 'map(select(.ph == "pregame" and (.se - 300) > .gu)) | (group_by(.gk) | map({key: .[0].gk, value: (map(.gu)|max)}) | from_entries) as $GL | group_by(.k) | map(sort_by(.gu) as $p | $p[0] as $f | $p[-1] as $l | ($GL[$f.gk]) as $gl | (($f.a + $f.b)*50) as $m0 | (($l.a + $l.b)*50) as $m1 | (($f.a - $f.b)*100|round) as $w0 | (($l.a - $l.b)*100|round) as $w1 | {k: $f.k, sp: $f.sp, kind: $f.kind, s: $f.s, prot: $f.prot, gk: $f.gk, n: ($p|length), gu0: $f.gu, se: $f.se, lead0_h: (($f.se - $f.gu)/3600), win_h: (($gl - $f.gu)/3600), a0: $f.a, b0: $f.b, m0: $m0, w0: $w0, a1: $l.a, b1: $l.b, m1: $m1, w1: $w1, last_gu: $l.gu, game_last_gu: $gl, vanish: ($gl > $l.gu), dmid: ($m1 - $m0), minmid: ($p|map((.a+.b)*50)|min)}) | .[]' S/snap759.jsonl > S/legs759.jsonl
```
Census: NBA 740 legs / 17 games, NFL 243 / 10, NHL 57 / 14, NCAAF 10 / 2. Pool floor is ask 0.80 (min ask in file 0.80).

## Analysis passes (one line each, as run)

P1 flag lift by sport x class on pool paths (includes `vanish` in `ev`; `ev_strict` excludes it):
```
jq -s -c 'def ev: (.dmid <= -1.9) or (.w1 > 5) or (.b1 < 0.3) or .vanish; def evs: (.dmid <= -1.9) or (.w1 > 5) or (.b1 < 0.3); def fl: (.w0 > 3) or (.lead0_h >= 12); def cell: length as $n | (map(select(ev))|length) as $e | (map(select(evs))|length) as $es | {n: $n, ev: $e, rate: (if $n > 0 then ($e/$n*1000|round/10) else null end), ev_strict: $es, rate_strict: (if $n > 0 then ($es/$n*1000|round/10) else null end)}; map(select(.win_h >= 0.5 and .w0 <= 5 and .b0 >= 0.3 and .m0 >= 89.9 and 99.6 > .m0)) | map(. + {cl: (if .kind == "prot_prop" then "prot_yes" elif (.kind|test("total")) and .s == "no" then "total_no" else "line_other" end)}) | group_by(.sp + "|" + .cl) | map({sp: .[0].sp, cl: .[0].cl, games: (map(.gk)|unique|length), all: cell, flag: (map(select(fl))|cell), noflag: (map(select(fl|not))|cell), wide: (map(select(.w0 > 3))|cell), early: (map(select(.lead0_h >= 12))|cell)}) | .[]' S/legs759.jsonl
```

P2 vanish diagnosis (are vanishes price-driven?):
```
jq -s -c 'map(select(.vanish and .win_h >= 0.5 and .m0 >= 89.9)) | group_by(.sp+"|"+.kind) | map({c: (.[0].sp+"|"+.[0].kind), n: length, last_mid_ge90: (map(select(.m1 >= 89.9))|length), last_mid_lt85: (map(select(85 > .m1))|length), h_before_start_med: (map((.se - .last_gu)/3600)|sort|.[length/2|floor]), gap_to_gamelast_med_h: (map((.game_last_gu - .last_gu)/3600)|sort|.[length/2|floor])}) | .[]' S/legs759.jsonl
```

P3 pool composition every 8th build:
```
jq -s -c 'map(select(.ph=="pregame")) | group_by(.gu) | map([.[0].gu, length, (map(select(.kind=="prot_prop"))|length), (map(select(.kind=="spread"))|length), (map(select(.kind|test("total")))|length)]) | . as $B | [range(0; ($B|length); 8)] | map($B[.])' S/snap759.jsonl
```

P4 *PROT YES eligibility drift by sport:
```
jq -s -c 'def c(f): (map(select(f))|length); map(select(.kind == "prot_prop" and .m0 >= 89.9 and ((.last_gu - .gu0) >= 1800))) | group_by(.sp) | map({sp: .[0].sp, n: length, games: (map(.gk)|unique|length), w0_dist: (group_by(.w0)|map([.[0].w0, length])), drop2: c(.dmid <= -1.9), up2: c(.dmid >= 1.9), wide1: c(.w1 > 5), onesided1: c(0.3 > .b1), elig0: c(.m0 >= 95.9 and 4.1 > .w0), elig0_lost: c(.m0 >= 95.9 and 4.1 > .w0 and ((95.9 > .m1) or (.w1 > 4))), elig0_lost_mid: c(.m0 >= 95.9 and 4.1 > .w0 and (95.9 > .m1)), notelig0_gained: c(((95.9 > .m0) or (.w0 > 4)) and .m1 >= 95.9 and 4.1 > .w1), notelig0: c((95.9 > .m0) or (.w0 > 4)), elig_wide0: c(.m0 >= 95.9 and 4.1 > .w0 and .w0 > 3), elig_wide0_lost: c(.m0 >= 95.9 and .w0 == 4 and ((95.9 > .m1) or (.w1 > 4))), elig_early0: c(.m0 >= 95.9 and 4.1 > .w0 and .lead0_h >= 12), elig_early0_lost: c(.m0 >= 95.9 and 4.1 > .w0 and .lead0_h >= 12 and ((95.9 > .m1) or (.w1 > 4)))}) | .[]' S/legs759.jsonl
```

P5 *PROT events by screen width / lead / mid band (event = drop 2c or last book > 5c):
```
jq -s -c 'def c(f): (map(select(f))|length); map(select(.kind == "prot_prop" and .m0 >= 89.9 and ((.last_gu - .gu0) >= 1800))) | map(. + {ev: ((.dmid <= -1.9) or (.w1 > 5)), wb: (if 4 > .w0 then "w<=3" elif .w0 == 4 then "w=4" elif .w0 == 5 then "w=5" else "w>=6" end), lb: (if 6 > .lead0_h then "L<6h" elif 12 > .lead0_h then "L6-12h" else "L>=12h" end), mb: (if 93.9 > .m0 then "m90-93" elif 95.9 > .m0 then "m94-95" else "m96+" end)}) | {by_w: (group_by(.wb)|map([.[0].wb, length, c(.ev), c(.w1 > 4.1 or 95.9 > .m1|not)])), by_lead: (group_by(.lb)|map([.[0].lb, length, c(.ev)])), by_mid: (group_by(.mb)|map([.[0].mb, length, c(.ev)])), by_sp_w: (group_by(.sp + "|" + .wb)|map([.[0].sp, .[0].wb, length, c(.ev)])), elig_last: c(.m1 >= 95.9 and 4.1 > .w1), elig_first: c(.m0 >= 95.9 and 4.1 > .w0), elig_any_build_proxy: c(.m1 >= 95.9 or .m0 >= 95.9)}' S/legs759.jsonl
```
(The fourth element of each `by_w` entry is a precedence mistake and is not used in the report.)

P5b *PROT drop-only events by screen width:
```
jq -s -c 'def c(f): (map(select(f))|length); map(select(.kind == "prot_prop" and .m0 >= 89.9 and ((.last_gu - .gu0) >= 1800))) | map(. + {wb: (if 4 > .w0 then "w<=3" elif .w0 == 4 then "w=4" elif .w0 == 5 then "w=5" else "w>=6" end)}) | group_by(.wb) | map([.[0].wb, length, c(.dmid <= -1.9), c(.dmid >= 1.9), c(.w1 > 5), c(.w0 > 5 and .w1 > 5), (map(.dmid)|add/length*10|round/10)])' S/legs759.jsonl
```

P6 outcome-bearing flag test by sport x class on CLA-712 screen rows (Dec 3–26):
```
jq -s -c 'def fl: (.wd > 3.01) or (.lh >= 12); def se($R): ($R|length) as $n | if $n == 0 then {n:0} else ($R|map(.y - .m0)|add/$n) as $mu | ($R|group_by(.g)|map((map(.y - .m0 - $mu)|add) as $s | $s * $s)|add) as $v | {n: $n, g: ($R|map(.g)|unique|length), ev: (($R|map(select(.ea))|length)/$n*1000|round/10), hit: (($R|map(.y)|add)/$n*1000|round/10), y_m0: ($mu*1000|round/10), se: (($v|sqrt)/$n*1000|round/10)} end; map(. + {cl: ((if (.mk|test("moneyline|spread|total|game")) then "line" else "prop" end) + "_" + (if .no == 1 then "no" else "yes" end))}) | group_by(.s + "|" + .cl) | map(. as $R | {s: .[0].s, cl: .[0].cl, flag: se($R|map(select(fl))), noflag: se($R|map(select(fl|not)))}) | .[]' R/CLA-712_scripts/r712.jsonl
```
Check: `ea` totals 290 (tr 138 of 1,658; te 152 of 2,973), matching CLA-712 §4.

P6b NHL NO by window:
```
jq -s -c '{ea_tot: (map(select(.ea))|length), by_w: (group_by(.w)|map([.[0].w, length, (map(select(.ea))|length)])), nhl: (map(select(.s=="nhl" and .no==1)) | group_by(.w + "|" + (((.wd > 3.01) or (.lh >= 12))|tostring)) | map({k: (.[0].w + "|" + (((.[0].wd > 3.01) or (.[0].lh >= 12))|tostring)), n: length, g: (map(.g)|unique|length), hit: ((map(.y)|add)/length*1000|round/10), y_m0: ((map(.y - .m0)|add)/length*1000|round/10), y_m1: ((map(.y - .m1)|add)/length*1000|round/10), wide: (map(select(.wd > 3.01))|length)}))}' R/CLA-712_scripts/r712.jsonl
```

P7 v2 replay DROP vs KEEP/FLAG by sport x class (screen ask 0.895–0.995):
```
jq -s -c 'map(select(.ask_screen != null and .ask_screen >= 0.895 and 0.995 > .ask_screen and .y != null and (.action == "DROP" or .action == "KEEP" or .action == "FLAG"))) | map(. + {act: (if .action == "DROP" then "DROP" else "KEEPFLAG" end)}) | group_by(.sport + "|" + .leg_class + "|" + .act) | map(. as $R | length as $n | ($R|map(.y - .ask_screen)|add/$n) as $mu | ($R|group_by(.game_id)|map((map(.y - .ask_screen - $mu)|add) as $s | $s * $s)|add|sqrt/$n) as $se | {k: (.[0].sport + "|" + .[0].leg_class + "|" + .[0].act), n: $n, g: (map(.game_id)|unique|length), hit: ((map(.y)|add)/$n*1000|round/10), ask: ((map(.ask_screen)|add)/$n*1000|round/10), y_ask: ($mu*1000|round/10), se: ($se*1000|round/10), y_pleg: (($R|map(select(.p_leg != null))|map(.y - .p_leg)|add) / ([($R|map(select(.p_leg != null))|length),1]|max)*1000|round/10)}) | .[]' R/CLA-712_scripts/shadow_v2_research.jsonl
```

P8 placed legs at placement by sport x class (unique legs, earliest placement, lead > 5 min, ask ≥ 0.80):
```
jq -s -c 'def st($R): ($R|length) as $n | if $n == 0 then {n:0} else ($R|map(.y - .a)|add/$n) as $mu | ($R|map(.y - .m1)|add/$n) as $mu1 | ($R|group_by(.g)|map((map(.y - .a - $mu)|add) as $s | $s * $s)|add) as $v | {n: $n, g: ($R|map(.g)|unique|length), hit: (($R|map(.y)|add)/$n*1000|round/10), ask: (($R|map(.a)|add)/$n*1000|round/10), y_ask: ($mu*1000|round/10), se_ask: (($v|sqrt)/$n*1000|round/10), y_mid: ($mu1*1000|round/10)} end; map(select(.a1 != null and .b1 != null and .b1 > 0 and .tip != null and .a != null and .a >= 0.8)) | map(. + {m1: ((.a1 + .b1)/2), w1: (((.a1 - .b1)*100)|round), lead: ((.tip - .pt)/3600)}) | map(select(.lead > 0.083)) | group_by(.l) | map(min_by(.pt)) | map(. + {fl: ((.w1 > 3) or (.lead >= 12))}) | group_by(.s + "|" + .cls) | map(. as $R | {s: .[0].s, cls: .[0].cls, flag: st($R|map(select(.fl))), noflag: st($R|map(select(.fl|not)))}) | .[]' R/CLA-715_scripts/placed_asof.jsonl
```
P8b pooled (same filters; `st` reports y − mid with game-clustered SE): see the report §4.3; program is P8 with `. as $A | {all: st($A), flag: st($A|map(select(.fl))), noflag: st($A|map(select(.fl|not))), flag_ex_ncaab: st($A|map(select(.fl and .s != "ncaab"))), noflag_ex_ncaab: st($A|map(select((.fl|not) and .s != "ncaab")))}` in place of the final group_by, and `st` clustering on `.y - .m1`.

P9 PROT substring flag in CLA-715 placed extract:
```
jq -s -c 'map(select(.prot == true)) | map(. + {ser: (.l|split("-")[0])}) | {prot_rows: length, series_prot: (map(select(.ser|endswith("PROT")))|length), name_only: (map(select((.ser|endswith("PROT"))|not)) | {n: length, legs: (map(.l)|unique)})}' R/CLA-715_scripts/placed_asof.jsonl
```

P10 ticker scan for PROT inside the player code (all sports):
```
grep -h -o -E "KX[A-Z0-9]+-[0-9]{2}[A-Z]{3}[0-9]{2}[A-Z0-9]*-[A-Z0-9]*PROT[A-Z0-9]*" data/real_kalshi_combos.jsonl research/forward_tracker/log.jsonl research/loss_autopsy/legs_all.jsonl S/snap759.jsonl | sort | uniq -c
```
P11 series that contain PROT: `grep -h -o -E "\"(KX[A-Z0-9]*PROT[A-Z0-9]*)-" data/real_kalshi_combos.jsonl S/snap759.jsonl | sort | uniq -c`

P12 substring tests in production code (read only): `grep -n -E "\"PROT\" in|PROT\" in|in tk|in ticker|in str\(" research/live_snipe/preplacement_gate.py research/live_snipe/fast_parlay_placer.py research/live_snipe/prewarm_pool.py`

P13 *PROT width and eligibility by hours to start (all pre-start builds, ask ≥ 0.90):
```
jq -s -c 'map(select(.kind == "prot_prop" and .ph == "pregame" and (.se - 300) > .gu and .a >= 0.9)) | map(. + {h: ((.se - .gu)/3600), w: (((.a - .b)*100)|round), m: ((.a + .b)*50)}) | map(. + {hb: (if 2 > .h then "a:<2h" elif 6 > .h then "b:2-6h" elif 12 > .h then "c:6-12h" elif 24 > .h then "d:12-24h" else "e:24h+" end)}) | group_by(.sp + "|" + .hb) | map({sp: .[0].sp, hb: .[0].hb, rows: length, legs: (map(.k)|unique|length), w_med: (map(.w)|sort|.[length/2|floor]), w_le4: ((map(select(4 >= .w))|length)/length*1000|round/10), elig96: ((map(select(4 >= .w and .m >= 95.9))|length)/length*1000|round/10), elig_legs: (map(select(4 >= .w and .m >= 95.9))|map(.k)|unique|length)}) | .[]' S/snap759.jsonl
```

P14 one-hour drift hazard (pairs of builds 55–90 min apart, mid ≥ 90 at the first):
```
jq -s -c 'map(select(.ph == "pregame" and (.se - 300) > .gu and .a >= 0.85)) | map(. + {m: ((.a + .b)*50), cl: (if .kind == "prot_prop" then "prot_yes" elif (.kind|test("total")) and .s == "no" then "total_no" elif (.kind|test("total")) then "total_yes" else .kind + "_" + .s end)}) | group_by(.k) | map(sort_by(.gu) as $p | [range(0; ($p|length)) as $i | $p[$i] as $r | ([$p[] | select(.gu >= ($r.gu + 3300) and ($r.gu + 5400) >= .gu)] | first) as $n | select($n != null and $r.m >= 89.9) | {sp: $r.sp, cl: $r.cl, h: (($r.se - $r.gu)/3600), w: (((($r.a - $r.b)*100))|round), d: ($n.m - $r.m)}]) | flatten | map(. + {hb: (if 3 > .h then "lt3h" elif 12 > .h then "3-12h" else "12h+" end)}) | group_by(.sp + "|" + .cl + "|" + .hb) | map({k: (.[0].sp + "|" + .[0].cl + "|" + .[0].hb), pairs: length, drop2_per_h: ((map(select(-1.9 >= .d))|length)/length*1000|round/10), rise2_per_h: ((map(select(.d >= 1.9))|length)/length*1000|round/10), drop2_wide: ((map(select(.w > 3))) as $W | if ($W|length) > 0 then [($W|length), (($W|map(select(-1.9 >= .d))|length)/($W|length)*1000|round/10)] else null end), drop2_narrow: ((map(select(3 >= .w))) as $N | if ($N|length) > 0 then [($N|length), (($N|map(select(-1.9 >= .d))|length)/($N|length)*1000|round/10)] else null end)}) | map(select(.pairs >= 20)) | .[]' S/snap759.jsonl
```

P15 standing-order scope census of placed ticket-legs (Dec 1–26, no sealed tickers):
```
jq -s -c 'map(select(.ticker != null and .side != null and (.slate_date // "") < "2026-12-27")) | map(. + {ser: (.ticker|split("-")[0]), tok: (.ticker|split("-")[1][0:7])}) | map(select((.tok|test("^26DEC(2[7-9]|3[01])")|not))) | map(. + {sp: (if .sport == "cbb" then "ncaab" else .sport end), prop: (.player != null), sprot: (.ser|endswith("PROT")), subprot: (.ticker|test("PROT"))}) | map(. + {gate: (if .sp == "ncaab" then "G8_NCAAB" elif .prop and .side == "yes" and (.sprot|not) then "G9_YES_NOT_PROT" elif .prop and .side == "no" then "G10_NO_CEILING" else "ELIGIBLE" end)}) | group_by(.sp) | map(. as $R | {sp: .[0].sp, ticket_legs: length, unique_legs: (map(.ticker + ":" + .side)|unique|length), by_gate: (group_by(.gate)|map([.[0].gate, length, (map(select(.result == "hit"))|length), (map(select(.result == "miss"))|length)])), prot_yes_series: (map(select(.sprot and .side == "yes"))|length), substring_not_series: (map(select(.subprot and (.sprot|not)))|length), dates: ([(map(.slate_date)|min), (map(.slate_date)|max)])}) | .[]' research/loss_autopsy/legs_all.jsonl
```

P16 placed unique legs by sport x class x ask band (non-NCAAB, game-clustered SE on y − ask):
```
jq -s -c 'map(select(.ticker != null and .side != null and (.slate_date // "") < "2026-12-27" and (.result == "hit" or .result == "miss") and .ask != null)) | map(. + {ser: (.ticker|split("-")[0]), gk: (.ticker|split("-")[1]), tok: (.ticker|split("-")[1][0:7])}) | map(select((.tok|test("^26DEC(2[7-9]|3[01])")|not))) | group_by(.ticker + ":" + .side) | map(min_by(.placed // "")) | map(. + {sp: (if .sport == "cbb" then "ncaab" else .sport end), y: (if .result == "hit" then 1 else 0 end), cl: (if .player != null then (if .side == "yes" then (if (.ser|endswith("PROT")) then "prot_yes" else "std_yes" end) else "prop_no" end) else "line_" + .side end), ab: (if 0.895 > .ask then "a<90" elif 0.955 > .ask then "a90-95" else "a96+" end)}) | map(select(.sp != "ncaab")) | group_by(.sp + "|" + .cl + "|" + .ab) | map(. as $R | length as $n | ($R|map(.y - .ask)|add/$n) as $mu | ($R|group_by(.gk)|map((map(.y - .ask - $mu)|add) as $s | $s * $s)|add|sqrt/$n) as $se | {k: (.[0].sp + "|" + .[0].cl + "|" + .[0].ab), n: $n, g: (map(.gk)|unique|length), hit: ((map(.y)|add)/$n*1000|round/10), ask: ((map(.ask)|add)/$n*1000|round/10), y_ask: ($mu*1000|round/10), se: ($se*1000|round/10)}) | map(select(.n >= 10)) | .[]' research/loss_autopsy/legs_all.jsonl
```

P17 *PROT mid ceiling by sport in the pool:
```
jq -s -c 'map(select(.kind == "prot_prop" and .ph == "pregame" and (.se - 300) > .gu)) | map(. + {m: ((.a + .b)*50), w: (((.a - .b)*100)|round)}) | group_by(.sp) | map({sp: .[0].sp, rows: length, legs: (map(.k)|unique|length), max_mid: (map(.m)|max), mid_ge96_rows: (map(select(.m >= 95.9))|length), ask_ge96_rows: (map(select(.a >= 0.955))|length), ask_ge96_w_gt4: (map(select(.a >= 0.955 and .w > 4))|length), series: (map(.k|split("-")[0])|unique)}) | .[]' S/snap759.jsonl
```

P18 NCAAF bowl daily Kalshi quotes (`research/ncaaf_specialist/stale_line_checks.md`, pre-kickoff rows):
```
grep -h -E "^- 2026-12-[0-9]{2} \| .* mid [0-9.]+ \(" research/ncaaf_specialist/stale_line_checks.md | jq -R -s -c '[split("\n")[] | select(length > 0) | [capture("^- (?<d>2026-12-[0-9]{2}) \\| (?<bowl>[^|(]+) \\((?<ko>[0-9-]+ [0-9:]+) PT\\) .* mid (?<m>[0-9.]+) \\((?<b>[0-9.]+)/(?<a>[0-9.]+)\\)")] | first | select(. != null)] | map(. + {m: (.m|tonumber), b: (.b|tonumber), a: (.a|tonumber)}) | map(select(.d < .ko[0:10])) | group_by(.bowl) | map(sort_by(.d) as $p | {bowl: $p[0].bowl, n: ($p|length), w0: (($p[0].a - $p[0].b)*100|round), m0: $p[0].m, m1: $p[-1].m, maxabs: ($p | map((.m - $p[0].m)|fabs)|max), dlast: (($p[-1].m - $p[0].m)*100|round)}) | . as $B | {bowls: length, obs: (map(.n)|add), w0dist: (group_by(.w0)|map([.[0].w0, length])), wide: ($B|map(select(.w0 > 3))|{n: length, ev2: (map(select((.dlast|fabs) >= 2))|length)}), narrow: ($B|map(select(3 >= .w0))|{n: length, ev2: (map(select((.dlast|fabs) >= 2))|length)}), wide_ge2: ($B|map(select(.w0 >= 2))|{n: length, ev2: (map(select((.dlast|fabs) >= 2))|length)}), narrow_1: ($B|map(select(2 > .w0))|{n: length, ev2: (map(select((.dlast|fabs) >= 2))|length)})}'
```

P19 v3 stage: `jq -c '<body of stage_rq759_v3.jq>' S/legs759.jsonl > S/shadow759_pool.jsonl` and the same on `S/fixtures759.jsonl > S/fixtures759_expected.jsonl`. Summary:
```
jq -s -c 'map(select(.mid_c >= 89.9)) | group_by(.sport + "|" + .leg_class) | map({k: (.[0].sport + "|" + .[0].leg_class), n: length, hint: (group_by(.hint)|map([.[0].hint, length])), rq: (group_by(.rq_priority)|map([.[0].rq_priority, length])), wait_then_ok: (map(select(.hint == "WAIT_TIGHTEN" and .x_m1 >= 95.9 and 4 >= .x_w1))|length), ok_then_fail: (map(select((.hint == "OK" or .hint == "REQUOTE_FIRST") and .leg_class == "prot_yes" and (95.9 > .x_m1 or .x_w1 > 4)))|length)}) | .[]' S/shadow759_pool.jsonl
```
