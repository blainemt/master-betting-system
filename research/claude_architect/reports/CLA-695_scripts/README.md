# CLA-695 scripts: walk-forward validation of the CLA-646/672 source-status gate (pass 2)

Report: `../cla-695_walk_forward_validation_follow_through_on_report_cla_646_liv.md`.

Every number comes from inline jq. `python3` needs approval in this worker shell and was not run. `cla695_gate_wf.py` is an **unexecuted** stdlib port of the decision mapping and the walk-forward evaluators.

No SQLite database was opened. No result for a game dated 2026-12-27 or later was opened. The newest outcome used is from 2026-12-26.

## Inputs (reused, not rebuilt)

| File | Rows used | What it is |
|---|---:|---|
| `../CLA-461_scripts/tl3.jsonl` | 11,490 ticket-legs (Dec 1–26) | graded placed ticket-legs from `leg_grades`, with v4 status, ESPN tier at placement `tp`, phase `ph`, width `w`, ask `a` |
| `../CLA-185_scripts/panel.jsonl` | 29,841 graded tracker legs with a `c1` quote | unselected tracker legs (NBA, NCAAB, NHL; Dec 3–25), `c1` = latest quote at or before tip − 60 |
| `../CLA-672_scripts/abs2.jsonl` | 14,230 | corrected teammate-news class at tip − 60 (`cls`, in-force row) |

## Outputs

| File | Rows | What it is |
|---|---:|---|
| `pl695.jsonl` | 11,490 | placed ticket-legs with leg class `lc` and the v2 gate decision `dec` |
| `trk695.jsonl` | 29,841 | tracker legs with book gate decision (G3 / G4 / Q1 / PASS) at tip − 60 |
| `pl_news.jsonl` | 6,332 | placed NBA legs joined to the CLA-672 news class |
| `r1_folds.json` | – | kept / blocked / confirm by fold, and at ask 0.90+ |
| `r2_wf_offsets.json` | – | per-decision fold cells and expanding-window offset walk-forward (placed) |
| `r3_g5_threshold_wf.json` | – | expanding-window selection of the *PROT YES price floor |
| `r4_tracker_gates.json` | – | tracker gate cells by sport, by class at 0.90+, walk-forward offsets |
| `r5_tracker_detail.json` | – | one-sided book (G3) by fold against the ask and against (ask + bid)/2; wide book (G4) against the ask |
| `r6_tickets.json` | – | tickets grouped by gate mix (all pass / mixed / all block) |
| `r7_subticket.json` | – | sub-ticket counterfactual: drop G5, drop G1+G5, keep PASS only |
| `r8_subticket_detail.json` | – | PASS-only sub-tickets by fold, top payouts, multiplier band |
| `r9_dec26_unique.json` | – | Dec 26 forward day; unique-leg cells; PASS game totals by sport and side |
| `r10_placed_news.json` | – | placed legs by teammate-news class |
| `r11_reliability.json` | – | reliability by ask band, kept vs blocked; G1 live vs tipping; Brier / log loss |
| `cla695_gate_wf.py` | – | unexecuted port: decision mapping, offset walk-forward, threshold walk-forward, shadow row |

## Decision mapping (placed panel; first matching rule wins)

`pp` = player prop = `player_key != null and gl == false`.

| dec | rule |
|---|---|
| G0 | (`pp` and side yes and not `prot`) or sport ncaab |
| G1 | `ph` in {live, tipping} |
| G2 | `a == null` |
| G4 | `w != null and w > 0.085` (width over 8¢; w is in probability units) |
| G5 | `pp` and side yes and `a < 0.955` (under 96¢; only PROT legs reach this rule) |
| G6 | `tp` in {OUT, DOUBTFUL} |
| C1 | `tp == Q_FRESH` |
| C2 | NBA `pp` with `tp` in {OLD, NO_SNAP, null} |
| U | `ph == unknown` (start time unknown; cannot evaluate G1) |
| PASS | otherwise |

Leg class `lc`: `prot_yes`, `yes_unprot`, `no_ceil` (player prop NO), `game_tot` (series has TOTAL, not TEAMTOTAL), `team_tot`, `line` (spread, ML, other).

## Programs (exact; R = /workspace/master-betting/research/claude_architect/reports)

P1 build `pl695.jsonl`:
```
jq -c 'select(.gd >= "2026-12-01" and .gd <= "2026-12-26") | ((.player_key != null) and (.gl|not)) as $pp | (if $pp and .sd=="yes" and .prot then "prot_yes" elif $pp and .sd=="yes" then "yes_unprot" elif $pp then "no_ceil" elif (.ser|test("TOTAL")) and (.ser|test("TEAMTOTAL")|not) then "game_tot" elif (.ser|test("TEAMTOTAL")) then "team_tot" else "line" end) as $lc | (if .a == null then null elif .w != null and (.a - .w) >= 0.30 then (.a - .w/2) else .a end) as $mid | (if ($pp and .sd=="yes" and (.prot|not)) or .sp=="ncaab" then "G0" elif .ph=="live" or .ph=="tipping" then "G1" elif .a == null then "G2" elif .w != null and .w > 0.085 then "G4" elif $pp and .sd=="yes" and .a < 0.955 then "G5" elif .tp=="OUT" or .tp=="DOUBTFUL" then "G6" elif .tp=="Q_FRESH" then "C1" elif .sp=="nba" and $pp and (.tp=="OLD" or .tp=="NO_SNAP" or .tp==null) then "C2" elif .ph=="unknown" then "U" else "PASS" end) as $dec | {d:.gd, g:.g, tk:.tk, tag:.tag, sp:.sp, lc:$lc, mt:.mt, sd:.sd, a:.a, mid:$mid, w:.w, ph:.ph, tp:.tp, o:.o, y:(if .o=="hit" then 1 elif .o=="miss" then 0 else null end), v:(.o=="void"), dec:$dec, stake:.stake, n:.n, tr:.tr}' R/CLA-461_scripts/tl3.jsonl > R/CLA-695_scripts/pl695.jsonl
```

P2 build `trk695.jsonl`:
```
jq -c 'select(.y != null and .c1 != null and .c1.a != null) | (if (.m|startswith("player")) then (if .sd == "yes" then "floor" else "ceil" end) elif .m == "total" then "tot" elif .m == "spread" then "spr" else "ml" end) as $c | (.c1.b // 0) as $b | (if $b >= 0.30 then (.c1.a + $b)/2 else .c1.a end) as $mid | (((.c1.a - $b)*100)|round) as $w | (((.tip - 3600 - .c1.t)/60)|round) as $age | {d, g, s, c:$c, sd, y, a:.c1.a, b:$b, mid:$mid, w:$w, age:$age, hi:($mid >= 0.895), dec:(if $b < 0.30 then "G3" elif $w > 8 then "G4" elif $age > 90 and $w > 5 then "Q1" else "PASS" end)}' R/CLA-185_scripts/panel.jsonl > R/CLA-695_scripts/trk695.jsonl
```

Cell helper (game-clustered SE; residual = y − price; price = ask on the placed panel, mid on the tracker panel):
```
def st: {n:length, g:(map(.g)|unique|length), hit:((map(.y)|add)/length*1000|round/10), px:((map(.a)|add)/length*1000|round/10), d:(((map(.y-.a)|add)/length)*1000|round/10), se:((group_by(.g)|map((map(.y-.a)|add))|map(.*.)|add|sqrt)/length*1000|round/10), br:((map((.y-.a)*(.y-.a))|add)/length*10000|round/10000)};
```

Folds: F1 = Dec 1–9, F2 = Dec 10–17, F3 = Dec 18–26 (`def fo: if .d <= "2026-12-09" then "F1" elif .d <= "2026-12-17" then "F2" else "F3" end;`).

Offset walk-forward (r2, r4). For each test date with at least 3 earlier dates in the cell: b = mean residual on earlier dates only; p = clip(price + b, 0.01, 0.995); ΔBrier = mean[(y − p)² − (y − price)²]; SE clustered by game; t = ΔBrier / SE. Negative ΔBrier means the cell carries out-of-sample information.
```
def wf(f): (map(select(f))) as $all | ($all|map(.d)|unique) as $dates | [ $dates[] as $D | ($all|map(select(.d < $D))) as $tr | ($all|map(select(.d == $D))) as $te | select(($tr|map(.d)|unique|length) >= 3 and ($te|length)>0) | (($tr|map(.y-.a)|add)/($tr|length)) as $b | $te[] | (([([.a+$b,0.995]|min),0.01]|max)) as $p | {d, g, y, a, db:(((.y-$p)*(.y-$p)) - ((.y-.a)*(.y-.a)))} ] | if length == 0 then null else {n:length, g:(map(.g)|unique|length), dates:(map(.d)|unique|length), oos:((map(.y-.a)|add)/length*1000|round/10), dB:((map(.db)|add)/length*1e5|round/1e5), se:((group_by(.g)|map(map(.db)|add)|map(.*.)|add|sqrt)/length*1e5|round/1e5)} | .t=(if .se > 0 then ((.dB/.se)*100|round/100) else null end) end;
```
(On the tracker panel, replace `.a` with `.mid` inside `wf`.)

G5 threshold walk-forward (r3). Candidates 0.80–0.98. On each test date, chosen = the smallest candidate c for which earlier-date PROT YES pregame legs with ask ≥ c number at least 30 and have mean residual ≥ 0. If no candidate qualifies, the fallback is 0.99. Dec 24 (3 legs) is dropped.
```
jq -s -c '[0.80,0.85,0.88,0.90,0.92,0.93,0.94,0.95,0.96,0.97,0.98] as $C | map(select(.y != null and .a != null and .lc=="prot_yes" and .dec != "G1" and .d != "2026-12-24")) as $P | ($P|map(.d)|unique) as $D | [ $D[1:][] as $T | ($P|map(select(.d < $T))) as $tr | ($P|map(select(.d == $T))) as $te | ([ $C[] as $c | ($tr|map(select(.a >= $c - 0.0001))) as $k | select(($k|length) >= 30 and (($k|map(.y-.a)|add)/($k|length)) >= 0) | $c ] | min // 0.99) as $cs | ($te|map(select(.a >= $cs - 0.0001))) as $kt | ($te|map(select(.a >= 0.9549))) as $k96 | {test:$T, chosen:$cs, n_test:($te|length), all_d:(($te|map(.y-.a)|add)/($te|length)*1000|round/10), kept_n:($kt|length), kept_hit:(if ($kt|length)>0 then (($kt|map(.y)|add)/($kt|length)*1000|round/10) else null end), kept_d:(if ($kt|length)>0 then (($kt|map(.y-.a)|add)/($kt|length)*1000|round/10) else null end), blk_n:(($te|length)-($kt|length)), blk_d:(($te|map(select(.a < $cs - 0.0001))) as $b | if ($b|length)>0 then (($b|map(.y-.a)|add)/($b|length)*1000|round/10) else null end), fixed96_n:($k96|length), fixed96_d:(if ($k96|length)>0 then (($k96|map(.y-.a)|add)/($k96|length)*1000|round/10) else null end)} ]' R/CLA-695_scripts/pl695.jsonl
```

Sub-ticket counterfactual (r7, r8). Tickets with an ask on every leg, voids removed. A sub-ticket keeps the legs whose decision passes the filter (at least 2). It wins if no kept leg missed. Payout = stake / Π(kept asks) × exp(−0.0137 × k), where 0.0137 is the RFQ log markup per leg (CLA-577). Expected payout at the ask = stake × exp(−0.0137 × k).
```
def sub(keep): map(select(keep and .o != "void")) as $k | if ($k|length) < 2 then null else {won:(($k|map(select(.o=="miss"))|length)==0), prod:($k|map(.a)|reduce .[] as $x (1; . * $x)), nk:($k|length)} end;
```
Filters: `all` = true; `nog5` = `.dec != "G5"`; `nog1g5` = `.dec != "G5" and .dec != "G1"`; `pass` = `.dec=="PASS" or .dec=="U" or (.dec|startswith("C"))`.

News join (r10):
```
cat R/CLA-672_scripts/abs2.jsonl R/CLA-695_scripts/pl695.jsonl | jq -c -n 'reduce inputs as $r ({N:{},out:[]}; if ($r|has("cls")) and ($r|has("l")) then .N[$r.l] = {cls:$r.cls, rel:$r.rel, mid1:$r.mid} elif ($r|has("dec")) then (if $r.sp=="nba" and $r.y != null and $r.a != null then .out += [$r] else . end) else . end) | .N as $N | .out[] | . + {news:($N[.mt + ":" + .sd].cls // "unmatched"), rel:($N[.mt + ":" + .sd].rel // null)}' > R/CLA-695_scripts/pl_news.jsonl
```

The r1, r4–r6 and r9–r11 aggregations are `jq -s -c` group-bys over these files, built from the helpers above. Their outputs are saved under the names in the table.

## Port notes (`cla695_gate_wf.py`, unexecuted)

- `decide()` adds the v3 G3 rule (bid < 0.30 → BLOCK) between G2 and G4. `pl695.jsonl` rows carry no bid, so G3 never fires on them, and the port reproduces the jq decisions on that file.
- `g5_threshold_walkforward()` drops test dates with fewer than 10 protected legs. That stands in for the explicit Dec 24 exclusion in the jq.
- `_selftest()` holds 16 assertions. Run `python3 cla695_gate_wf.py --selftest` before any use.

## Traps met

1. `CLA-209_scripts/asof.jsonl` is no longer on disk; that folder now holds only `pf.jsonl`, the README and the v2 script. `CLA-672_scripts/abs2.jsonl` still carries the corrected in-force NBA quote, and `CLA-185_scripts/panel.jsonl` carries `c1` (in force at tip − 60) for NBA, NCAAB and NHL.
2. The tracker holds only 14 `*PROT` legs, so G5 can be tested only on placed legs.
3. G4 fires on just 4 placed ticket-legs because the placer's spread filter already removes wide books. G6 fires on none: the 3 DOUBTFUL legs fall to an earlier gate.
4. The CLA-470 anchor (mid = ask when bid < 0.30) is what makes one-sided books look like −40 pp misses. Against (ask + bid)/2 they are close to calibrated (r5).
5. The tracker has no Dec 26 rows, so the Dec 26 forward check uses the placed panel only.
