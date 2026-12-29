# CLA-771 scripts

Every number in the report comes from inline `jq` run on Dec 28, 2026, 10:07 to 10:20 AM PT. No SQLite, parquet or `-wal`/`-shm` file was opened. Inputs end Dec 26 (graded). The Dec 27+ holdout was not touched.

`cla771_live_rules.py` is a Python port of the shadow stage. **It has not been run** (`python3` needs approval in this runner).

## Inputs

| Input | Rows | Used for |
|---|---:|---|
| `../CLA-765_scripts/l765.jsonl` | 10,953 placed ticket-legs, Dec 3–26 | Placement-time book (`a`,`b`,`qc` from the CLA-557 receipt lineage via j650), tracker steam (`mnow`,`m60`), lead, news (`tmK`,`tmN`) |
| `../CLA-685_scripts/e685.jsonl` | 32,356 tracker legs, Dec 3–26 | S730-1 out-of-panel replication, Dabble-band mover calibration |
| `../CLA-764_scripts/live764.jsonl` | 1,475 placed legs joined to the ESPN tape | Scheduled-vs-actual tip delay by league |

## Outputs

| File | What |
|---|---|
| `u771.jsonl` | 5,524 unique placed legs (`d|tk|sd`, first placement), integer cents `ac`,`bc`, half-cent mid `m2`, `pf`, steam `s` in half-cents |
| `p1_steam_after_r4.json` | R4 on the placement book; Kalshi steam residual after R4 |
| `p2_timing_news_live.json` | Lead buckets, in-play elapsed × book shape, news in flight, booster classes |
| `p3_s7301_tracker_replication.json` | S730-1 on independent tracker legs |
| `p4_wf_brier_live_offsets.json` | Walk-forward Brier: ask, mid, floor, + steam / lead / news offsets |
| `p5_rule_replay_placement_book.json` | CLA-730 R0–R5 replay on the placement book, F = 90 and 85 |
| `p6_dabble_mover_calibration.json` | Dabble band (0.80–0.97), NBA+NHL, last mid by screen-to-last move |
| `p7_rung_supply_placement_book.json` | Per-slate posted multiple of PASS supply, all legs and one per game-line unit (`*PROT` per player-stat), F = 90 and 85 |
| `r771_shadow_replay.jsonl`, `r771_summary.json` | Executed `cla771.live_rules.v1` stage on all 5,524 unique legs |
| `multiple_testing_ledger.jsonl` | 9 families, 77 cells |
| `cla771_live_rules.py` | Python port, unexecuted |

## Programs (verbatim, run from `research/claude_architect/reports`)

### u771 build
```
jq -s -c 'map(select(.y!=null)) | group_by(.d+"|"+.tk+"|"+.sd) | map(min_by(.T)) | .[] | (if .a!=null then (.a*100|round) else null end) as $ac | (if .b!=null then (.b*100|round) else null end) as $bc | {d, tk, sd, sport, cls, game, y, T, lead, age, qc, tmK, tmN, live020, nt:1, ac:$ac, bc:$bc, tight:(.qc=="TIGHT"), m2:(if $ac!=null and $bc!=null then $ac+$bc else null end), pf:(if $ac!=null and $bc!=null and .qc=="TIGHT" then ([2*$ac, $ac+$bc]|min)/200 else null end), s:(if .mnow!=null and .m60!=null then ((.mnow*200|round) - (.m60*200|round)) else null end), h:(if .d < "2026-12-15" then "H1" else "H2" end)}' CLA-765_scripts/l765.jsonl > CLA-771_scripts/u771.jsonl
```

### Cell function (P1, P2; P3 swaps `.pf` for `.m1` and `.game` for `.g`)
Game-clustered SE of the mean residual: `sqrt(Σ_g (Σ_i r_i − n_g·r̄)²) / n`.
```
def cell(f): map(select(f)) as $x | ($x|length) as $n | if $n < 3 then {n:$n} else ($x|map(.y)|add/$n) as $h | ($x|map(.pf)|add/$n) as $p | ($x|map(.ac/100)|add/$n) as $q | ($h-$p) as $r | ($h-$q) as $ra | ($x|group_by(.game)) as $G | (($G|map(pow((map(.y - .pf)|add) - length*$r;2))|add|sqrt)/$n) as $se | (($G|map(pow((map(.y - .ac/100)|add) - length*$ra;2))|add|sqrt)/$n) as $sa | {n:$n, g:($G|length), hit:($h*1000|round/1000), pf:($p*1000|round/1000), ask:($q*1000|round/1000), d_pf:($r*1000|round/10), z_pf:(if $se>0 then ($r/$se*100|round/100) else null end), d_ask:($ra*1000|round/10), z_ask:(if $sa>0 then ($ra/$sa*100|round/100) else null end)} end;
```
P1 base filter: `map(select(.tight and .lead!=null and .lead>0 and .ac!=null and .ac>=85 and .ac<=99))`. R4 at 90: `.ac>=90 and .m2>=180`; at 85: `.m2>=170`. Steam down 1c: `.s<=-2`; 2c: `.s<=-4`.

P2 adds `map(.pf = (if .pf!=null then .pf else .ac/100 end))` so non-tight in-play legs are scored against the ask.

### P4 walk-forward
```
jq -s -c 'map(select(.tight and .lead!=null and .lead>0 and .ac!=null and .ac>=85 and .ac<=99)) | map(. + {fd:(.s!=null and .s<=-2), fl:(.lead>360), fn:(.tmN!=null and .tmN>=1), mm:(.m2/200)}) | . as $all | ($all|map(.d)|unique) as $D | [range(5; $D|length) as $i | $D[$i] as $t | ($all|map(select(.d < $t))) as $tr | ($all|map(select(.d == $t))) as $te | (($tr|map(select(.fd))) as $z | if ($z|length)==0 then 0 else ($z|map(.y-.pf)|add)/(($z|length)+50) end) as $od | (($tr|map(select(.fl))) as $z | if ($z|length)==0 then 0 else ($z|map(.y-.pf)|add)/(($z|length)+50) end) as $ol | (($tr|map(select(.fn))) as $z | if ($z|length)==0 then 0 else ($z|map(.y-.pf)|add)/(($z|length)+50) end) as $on | $te | map(. as $r | {d:$t, y:.y, A:(.ac/100), B:.mm, C:.pf, D:([([.pf + (if .fd then $od else 0 end), 0.995]|min), 0.01]|max), E:([([.pf + (if .fl then $ol else 0 end), 0.995]|min), 0.01]|max), F:([([.pf + (if .fn then $on else 0 end), 0.995]|min), 0.01]|max), G:([([.pf + (if .fd then $od else 0 end) + (if .fl then $ol else 0 end) + (if .fn then $on else 0 end), 0.995]|min), 0.01]|max), od:$od, ol:$ol, on:$on}) | .[]] | . as $T | ($T|length) as $N | {N:$N, dates:($T|map(.d)|unique|length), hit:($T|map(.y)|add/$N), arms:(["A","B","C","D","E","F","G"] | map(. as $k | ($T|map(pow(.y - .[$k];2))|add/$N) as $b | ($T|group_by(.d)|map((map(pow(.y - .[$k];2) - pow(.y - .C;2))|add))) as $pd | {arm:$k, meanp:(($T|map(.[$k])|add/$N)*10000|round/10000), brier:($b*100000|round/100000), dB_vs_C_e4:((($pd|add)/$N)*10000*100|round/100), se_e4:((($pd|map(.*.)|add|sqrt)/$N)*10000*100|round/100), better:($pd|map(select(.<0))|length), worse:($pd|map(select(.>0))|length)})), final_offsets:($T|last|{od, ol, on})}' CLA-771_scripts/u771.jsonl
```

### P5 rule replay (primary reason, F = 90 or 85)
```
def prim(F): if .sport=="ncaab" then "BLOCK_RESEARCH_ONLY_SPORT" elif .cls=="STD_PROP_YES" then "BLOCK_YES_PROP_WITHOUT_PROT" elif .cls=="PROP_CEILING_NO" then "BLOCK_PLAYER_NO_CEILING" elif (.cls=="PROT_FLOOR_YES" and (.ac==null or .ac<96)) then "BLOCK_PROT_UNDER_96C" elif (.lead==null) then "HOLD_START_UNVERIFIED" elif (.lead<=1) then "BLOCK_IN_PLAY" elif (.tight|not) then "REQUOTE_OR_DROP_BOOK" elif (.ac < F or .m2 < 2*F) then "DROP_FLOOR" else "PASS" end;
```
Applied to `map(select(.ac==null or .ac>=85))`.

### P6 Dabble mover calibration (e685)
Filter `ok0 and ok1`, both quotes present, `lead1>0`, NBA or NHL; `m2 = a1c+b1c`, `k0 = a0c+b0c`, `mv = m2−k0` (half-cents); band `0.80 ≤ m2/200 ≤ 0.97`; one row per ticker (`group_by(.l) | map(.[0])`).

### Shadow stage `cla771.live_rules.v1`
`prim` (F = 90, no argument) plus live actions:
```
[ (if .lead==null then "L0_HOLD_START_UNVERIFIED" else empty end), (if .s==null then "L2_STEAM_BLIND" elif .s<=-2 then "L2_REQUOTE_STEAM_AGAINST" elif .s>=2 then "L2_FLAG_STEAM_WITH" else empty end), (if .tmK==false then "L3_HOLD_NEWS_IN_FLIGHT" else empty end), (if .lead!=null and .lead>360 then "L4_FLAG_EARLY_GT6H" else empty end), (if .lead!=null and .lead>1 and .lead<=10 then "L4_LATE_WINDOW" else empty end), (if .lead!=null and .lead<=1 then "L5_BLOCK_IN_PLAY" else empty end), (if .lead!=null and .lead<=1 and .tight and .lead<=-60 then "L5_SHADOW_LIVE_TIGHT_60P" else empty end)]
```
Decision: any `BLOCK_*` primary → BLOCK; PASS + L3 → HOLD; PASS + L2 against → REQUOTE; PASS → PASS; `REQUOTE_*`/`HOLD_*` primary → REQUOTE; else DROP.

### Tip delay (live764)
`map(select(.matched and .lead!=null and .live_min_tape!=null and .lead<0)) | group_by(.lg)`; delay = `(−lead) − live_min_tape` minutes (actual tip minus scheduled start).

## Pass 2b (re-run, Dec 28 10:33 PT): placement-book provenance → `p8_placement_book_provenance.json`

Source: `data/real_kalshi_combos.jsonl`, rows matching `"placed": *true`, `select((.paper|not) and .slate_date != null and .slate_date < "2026-12-27")`. Only leg books and timestamps were read; no `leg_grades`, and no record dated Dec 27 or later. Times use `def ep(s): try (s[0:19]+"Z"|fromdate) catch null;`. All stamps are −08:00, so differences are exact.

- `x771b_build_vs_place.jsonl`: legs with `yes_ask_at_place`. The side book at place is `pa = 100 − yes_bid_at_place` and `pb = 100 − yes_ask_at_place` for NO legs, and `yes_*_at_place` for YES legs. The build book is `side_ask // ask` and `side_bid // bid`. `lag = (ep(ts_pt) − ep(pool_built))/60`.
- `x771b_combo_leg_books.jsonl`: every placed leg as `{src:"c", ticket: ((.ticker // .mve) | split("-") | .[1]), tk, sa, sb, lag}`.
- Identity join: `cat x771b_combo_leg_books.jsonl l765.jsonl | jq -n 'reduce inputs as $r ({c:{},l:[]}; if $r.src=="c" then .c[$r.ticket+"|"+$r.tk]=[$r.sa,$r.sb,$r.lag] else .l += [[…]] end) | …'`, comparing `round(100·a)` and `round(100·b)`.
- `x771b_fresh_panel.jsonl`: l765 rows with a known `lag`, unique by `d|tk|sd` (`min_by(.T)`), with fields `ac, bc, mnow, tage (= l765 age), lag, lead, y`.
- Freshest-quote test: filter `lead>0, 80 ≤ ac ≤ 99`; `mr = (ac+bc)/200`. Compare Brier of `mnow` against `mr`. The game-clustered SE of the per-leg difference is `sqrt(Σ_g (Σ d − n_g·d̄)²)/n`. Cells: `tage<lag` (tracker fresher), `tage>lag`, `lag` buckets 0–15/15–45/45–90/90+, and `|round(200·mnow) − (ac+bc)| ≥ 2`.
- `x771b_live_fields.jsonl`: legs with `live_ask`, compared to the build book.
