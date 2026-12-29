# CLA-598 scripts: red-zone snap share × live sharp market and injury news

Written 2026-12-28 by Claude Architect worker 5. Python and DuckDB are refused in this runner. Every number tagged [M] in the report came from one of the one-line `jq` programs below, run with absolute paths. `rz_live_gate.py` is a prototype that has **not been executed**.

`R/` = `/workspace/master-betting/research/claude_architect/reports/`.

## Inputs (read-only, all earlier extracts; no SQLite file was opened)

| File | From | Used for |
|---|---|---|
| `R/CLA-224_scripts/sn.jsonl` | CLA-224 | weekly offensive snap share per player (`op`), 2020–2026 |
| `R/CLA-134_scripts/tdpred.jsonl` | CLA-134 | walk-forward anytime-TD model `p` (uses the nflverse **closing** spread/total as `f.itt`), outcome `y` = TD **count** |
| `R/CLA-319_scripts/team_passtd_wf.jsonl` | CLA-319 | team passing-TD floor (`h` = team caught a TD pass), walk-forward 2-point ITT band rate `p0`, rushing-TD share `rsh` |
| `R/CLA-591_scripts/glx.jsonl` | CLA-591 | Odds API open (2–8 days out) and close (≤ 30 min) consensus ITT `oi`/`ci`, move `mv`, Pinnacle move `mvp`, total move `tlmv`, expected-starter flag `ok` (2021–2023) |
| `research/live_game/capture/2026-12-1*.jsonl`, `2026-12-2[0-6].jsonl` | live tape `live_state_v1` | NFL in-play staleness, only files dated before the Dec 27 seal |

Holdout: the sharp-line join covers the 2022–2023 seasons only. The tape read stops at the 2026-12-26 file. No game on or after 2026-12-27 is read.

## Outputs

| File | Rows | Content |
|---|---:|---|
| `snasof.jsonl` | 27,396 `k:"p"` + 2,214 `k:"t"` | `p`: player-game snap share `op` and strictly-prior last-4 mean `sn4` (same or previous season), 2020–2023. `t`: team-game flags `out_RB/WR/TE` = the previous game's top-snap player at that position (snap share ≥ 0.50) has no snap row in this game, plus that player's name key `ld_*` |
| `td_mv.jsonl` | 8,908 | `tdpred` rows 2022–2023 joined to the line moves (8,770 matched) and `sn4` (8,889 matched by team-game + first initial + surname) |
| `ptd_mv.jsonl` | 1,120 | team passing-TD floor rows 2022–2023 joined to the moves; `pc` = band rate at the Odds API close ITT, `po` = band rate at the open ITT, `p` = CLA-319 `p0` (nflverse close) |
| `out_a1_td_moves.json` | — | A1 results (player TD legs) |
| `out_a2_passtd_moves.json` | — | A2 results (passing-TD floor) |
| `rz_live_gate.py` | — | prototype gate, not executed |

Join check [M]: the tdpred ITT (nflverse close) agrees with the Odds API close ITT to a mean absolute 0.14 points on 8,770 rows. Baseline (RB/WR/TE, 2022–2023, with move): 7,700 rows, hit 22.9%, mean p 23.5%, Brier 0.1637.

## Programs (as run)

**P1 snap as-of and teammate-out flags → `snasof.jsonl`**
```
jq -s -c 'map(select(.s >= 2020 and .s <= 2023) | . + {t: (.s*100 + .w)}) as $A | ($A | group_by(.nk) | map(sort_by(.t) | . as $a | range(0; length) as $i | $a[$i] as $c | ($a[0:$i] | map(select(.s >= $c.s - 1)) | .[-4:]) as $h | {k: "p", g: $c.g, s: $c.s, w: $c.w, tm: $c.tm, nk: $c.nk, pos: $c.pos, op: $c.op, n4: ($h|length), sn4: (if ($h|length) > 0 then ($h|map(.op)|add)/($h|length) else null end)}) | .[]), ($A | group_by(.tm) | map(group_by(.g) | sort_by(.[0].t) | . as $G | range(1; length) as $j | $G[$j] as $cur | $G[$j-1] as $prev | ($cur | map(.nk)) as $names | {k: "t", g: $cur[0].g, s: $cur[0].s, tm: $cur[0].tm} + ([("RB","WR","TE") as $ps | ($prev | map(select(.pos == $ps)) | max_by(.op)) as $ld | if $ld == null then {} else {("out_" + $ps): (if ($names | index($ld.nk)) == null and $ld.op >= 0.5 then 1 else 0 end), ("ld_" + $ps): $ld.nk} end] | add)) | .[])' R/CLA-224_scripts/sn.jsonl > R/CLA-598_scripts/snasof.jsonl
```
Flag rates 2021–2023 [M]: 1,708 team-games; lead RB out 83, lead WR out 81, lead TE out 87.

**P2 TD legs × moves × snaps → `td_mv.jsonl`**
```
cat R/CLA-591_scripts/glx.jsonl R/CLA-598_scripts/snasof.jsonl R/CLA-134_scripts/tdpred.jsonl | jq -n -c 'reduce inputs as $r ({G:{}, P:{}, T:{}, L:[]}; if ($r|has("oi")) then .G[$r.g+"|"+$r.tm] = {oi:$r.oi, ci:$r.ci, mv:$r.mv, mvp:$r.mvp, tlmv:$r.tlmv, ok:$r.ok, plu:$r.plu} elif $r.k == "p" then (if $r.s >= 2022 then .P[$r.g+"|"+$r.tm] += [$r] else . end) elif $r.k == "t" then .T[$r.g+"|"+$r.tm] = $r elif ($r.kind == "p" and ($r.s == 2022 or $r.s == 2023)) then .L += [$r] else . end) | . as $S | .L[] | . as $l | ($l.g+"|"+$l.tm) as $key | ($l.sn | split(".")) as $parts | ($parts[0] | ascii_downcase | .[0:1]) as $ini | ($parts[1:] | join("") | ascii_downcase | gsub("[^a-z]";"")) as $sur | (($S.P[$key] // []) | map(select((.nk|startswith($ini)) and (.nk|endswith($sur)))) | first) as $m | ($S.T[$key] // {}) as $t | ($S.G[$key]) as $gx | {s:$l.s, w:$l.w, g:$l.g, tm:$l.tm, pos:$l.pos, sn:$l.sn, pid:$l.pid, y:$l.y, y1:(if $l.y >= 1 then 1 else 0 end), p:$l.p, itt:$l.f.itt, opsh:$l.f.opsh, tdtilt:$l.f.tdtilt, sn4:($m.sn4 // null), op:($m.op // null), nk:($m.nk // null), out_rb:($t.out_RB // null), out_wr:($t.out_WR // null), out_te:($t.out_TE // null), is_ld:(($m.nk // "x") as $nk | ([$t.ld_RB, $t.ld_WR, $t.ld_TE] | index($nk)) != null), oi:($gx.oi // null), ci:($gx.ci // null), mv:($gx.mv // null), mvp:($gx.mvp // null), tlmv:($gx.tlmv // null), ok:($gx.ok // null)}' > R/CLA-598_scripts/td_mv.jsonl
```

**P3 A1 analysis → `out_a1_td_moves.json`** (RB/WR/TE only; SE clustered by team-game; `po` = p re-priced at the open ITT with the fold's own ITT coefficient, 0.2387 for 2022 and 0.2312 for 2023 per 5 ITT points; `pc` = same at the Odds API close)
```
jq -s -c 'def lg: (. / (1 - .)) | log; def sig: 1 / (1 + ((0 - .) | exp)); def r4: . * 10000 | round / 10000; def cl: (group_by(.g+"|"+.tm) | map({a: (map(.y1 - .p) | add), n: length})) as $C | ($C | map(.n) | add) as $N | (($C | map(.a) | add) / $N) as $m | {n: $N, tg: ($C|length), hit: ((map(.y1)|add)/$N | r4), p: ((map(.p)|add)/$N | r4), d_pp: ($m*1000|round/10), se_pp: ((($C | map((.a - $m*.n)*(.a - $m*.n)) | add) | sqrt) / $N * 1000 | round / 10)}; map(select(.pos != "QB" and .mv != null and .itt != null)) | map(. + {bi: (if .s == 2022 then 0.2387 else 0.2312 end)} | . + {po: ((.p|lg) + .bi*(.oi - .itt)/5 | sig), pc: ((.p|lg) + .bi*(.ci - .itt)/5 | sig), mb: (if .mv <= -1 then "dn" elif .mv >= 1 then "up" else "flat" end), st: (if .sn4 == null then "na" elif .sn4 < 0.4 then "lo" elif .sn4 < 0.7 then "mid" else "hi" end), bf: ((.pos=="RB" and .out_rb==1 and (.is_ld|not)) or (.pos=="WR" and .out_wr==1 and (.is_ld|not)) or (.pos=="TE" and .out_te==1 and (.is_ld|not)))}) as $D | {brier: ..., brier_by_s: ..., mv: ($D | group_by(.mb) | map({k: .[0].mb} + cl)), dn15, up15, snap_x_mv, pos_x_mv, benef, benef_pos, yes45 (p >= 0.45), no85 (p <= 0.15)}' R/CLA-598_scripts/td_mv.jsonl
```
(The `...` parts are the same `group_by` + `cl` pattern on the named cut; the full text is in the session log.)

Follow-ups run on `td_mv.jsonl`: snap jump `op − sn4` by position × beneficiary flag; low-snap (`sn4 < 0.40`) cell by season × position.

**P4 line move when a lead skill player is out** (team-games 2021–2023 joined to `glx`)
```
cat R/CLA-591_scripts/glx.jsonl R/CLA-598_scripts/snasof.jsonl | jq -n -c 'reduce inputs as $r ({G:{}, T:[]}; if ($r|has("oi")) then .G[$r.g+"|"+$r.tm] = $r elif $r.k == "t" and $r.s >= 2021 then .T += [$r] else . end) | .G as $G | [.T[] | . as $t | $G[$t.g+"|"+$t.tm] as $x | select($x != null) | {out: (if $t.out_RB == 1 then "RB" elif $t.out_WR == 1 then "WR" elif $t.out_TE == 1 then "TE" else "none" end), mv: $x.mv, tl: $x.tlmv, ok: $x.ok}] | group_by(.out) | map({k: .[0].out, n: length, mv: (mean), se, dn1: (share mv <= -1), tl: (mean tlmv)})'
```

**P5 passing-TD floor join → `ptd_mv.jsonl`** (band = clamp(floor((ITT − 13)/2), 0, 8), same as CLA-319 a6; band rates looked up per season from the walk-forward `p0` column)
```
cat R/CLA-591_scripts/glx.jsonl R/CLA-598_scripts/snasof.jsonl R/CLA-319_scripts/team_passtd_wf.jsonl | jq -n -c 'reduce inputs as $r ({G:{}, T:{}, L:[]}; if ($r|has("oi")) then .G[$r.g+"|"+$r.tm] = $r elif $r.k == "t" then .T[$r.g+"|"+$r.tm] = $r elif ($r|has("p0")) then .L += [$r] else . end) | . as $S | (.L | map({key: ((.s|tostring) + "|" + .b), value: .p0}) | from_entries) as $BR | .L[] | select(.s == 2022 or .s == 2023) | . as $l | $S.G[$l.g+"|"+$l.tm] as $x | select($x != null) | ($S.T[$l.g+"|"+$l.tm] // {}) as $t | ((([0, ([8, ((($x.oi - 13)/2)|floor)]|min)]|max))|tostring) as $bo | ((([0, ([8, ((($x.ci - 13)/2)|floor)]|min)]|max))|tostring) as $bc | {g: $l.g, tm: $l.tm, s: $l.s, y1: $l.h, ptd: $l.ptd, itt: $l.itt, oi: $x.oi, ci: $x.ci, mv: $x.mv, mvp: $x.mvp, tlmv: $x.tlmv, ok: $x.ok, rsh: $l.rsh, p8: $l.p8, p: $l.p0, po: $BR[($l.s|tostring) + "|" + $bo], pc: $BR[($l.s|tostring) + "|" + $bc], out_rb: ($t.out_RB // null), out_wr: ($t.out_WR // null), out_te: ($t.out_TE // null)}' > R/CLA-598_scripts/ptd_mv.jsonl
```

**P6 A2 analysis → `out_a2_passtd_moves.json`**: Brier of `p`, `pc`, `po`; 85%+ pool at close and at open; move cells priced at `pc` (SE iid by team-game; one row per team-game); `mv <= -2.5` alarm; `ok`; rushing-share tilt (`rsh` ≥ 0.45 run, < 0.35 pass) × move; teammate-out. Season splits run as a follow-up.

**P7 cross-season logistic** (Newton 8 steps, ridge 0.001, the `dot/solve/step/fit` helper from CLA-134 P-fit): feature sets `[1, (ci−22)/4]`, `[1, (oi−22)/4]`, `[1, (ci−22)/4, mv]`, `[1, (ci−22)/4, mv, pass_tilt]`; train one season, score the other.

**P8 NFL tape staleness** (files 2026-12-10 … 2026-12-26 only)
```
cat .../capture/2026-12-1*.jsonl .../capture/2026-12-2[0-6].jsonl | grep "\"league\":\"nfl\"" | jq -c -R -s 'split("\n") | map(fromjson? // empty) | map(select(.status == "in")) | group_by(.event_id) | map(sort_by(.fetched_at) | ... consecutive fetched_at gaps and runs with unchanged sb_situation.lastPlay.id, halftime excluded ...)'
```

## Traps found

- `tdpred.y` is a touchdown **count**; every hit rate here uses `y1 = (y >= 1)` (CLA-319 trap, re-checked: baseline Brier 0.1637 on this subset).
- `tdpred.f.itt` is the nflverse **close**, so the TD model is already priced at the close. A move test on it asks "does the move add anything beyond the close", not "does a stale line hurt".
- The NFL tape has **no `last_play_age_s`** for NFL rows (0 of 4,737 in-play rows), unlike NBA. Staleness has to come from `fetched_at` gaps and an unchanged `lastPlay.id`.
- `sb_situation.isRedZone` is present on 4,736 of 4,737 in-play NFL rows and true on 1,161 (24.5%); `possession` is present on 4,028 (85%). Possession is missing during kicks, reviews and breaks; do not read a missing possession as "not in the red zone".
- The lead-out flag is a box-score proxy (no snap row = did not play). It is known before kickoff in practice from the T−90 inactive list, but the archive has no timestamp for when the news landed.
- `cd … && …` with a redirect is refused in this runner. Use absolute paths and run `mkdir -p` as its own call.
