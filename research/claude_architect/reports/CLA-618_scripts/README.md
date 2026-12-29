# CLA-618 scripts: penalty-drawing rate × sharp steam × injury news × live state

Every number in the report comes from the inline `jq` programs below, run on 2026-12-28 between 05:26 and 05:40 PT by Claude Architect Worker 2. `python3` needed approval in this runner and was not run. `cla618_penalty_live_gate.py` is a prototype that has **not been executed**. No SQLite, parquet, `-wal` or `-shm` file was opened. All inputs are dated 2026-12-26 or earlier. The Dec 27+ holdout was not opened.

## Files

| File | Rows | What |
|---|---:|---|
| `t1_lines.jsonl` | 320 | DraftKings open and close for each NHL game in `data/raw/grading/espn_nhl_4*.json`: total line and over/under implied probabilities at open and close (`ou_o`, `oo_o`, `uo_o`, `ou_c`, `oo_c`, `uo_c`), and moneyline implied probabilities (`hm_o`, `am_o`, `hm_c`, `am_c`). |
| `res_t1_steam.json` | — | T1: expected-chance index vs realised chances, DK total move, total minus close, moneyline move and residual. |
| `live_rows.jsonl` | 5,346 | NHL in-game Kalshi spread/total rung quotes (Dec 9–13, 28 games), from `CLA-075_scripts/kq_join.jsonl`. Each quote is joined to NHL play-by-play penalties (`CLA-154_scripts/pen.jsonl`) and goals (`CLA-075_scripts/nhl_goals.jsonl`), using the ticker event code ↔ date + away + home, and to pregame expected chances (`CLA-339_scripts/gm339.jsonl`). Fields: `pp` (h/a/n, power play active at the state time), `ppf` (+1 PP for the YES side, −1 against, 0 none; any PP = +1 for a total Over), `chh` / `cha` (chances so far), `chx` (chances so far minus pregame expectation pro rata), `mid`, `w` (ask − bid), `y`. |
| `res_t3_pp_state.json` | — | T3a: hit minus mid by PP state, game-clustered. |
| `res_t3b_onset_jump.json` | — | T3b: change in mid between consecutive snapshots of a rung with no score change, by PP transition type. |
| `res_t3c_chances_so_far.json` | — | T3c: live Over residual on chances-so-far excess (third period onward). |
| `res_t2_lineup.json` | — | T2: lineup draw index change (who dressed) vs realised chances minus expected. |
| `pts_legs_fl.jsonl` | 1,620 | Graded Kalshi `KXNHLPTS` legs (Dec 3–25), with first and last pregame mids from `CLA-090_scripts/legs_fl.jsonl`, joined to own-team expected chances above league (`own`) and the leg-side tailwind (`tw` = `own` for YES, −`own` for NO). |
| `res_t4_kalshi_drift.json` | — | T4: Kalshi points-leg mid drift (first → last pregame) and residuals on the tailwind. |
| `res_t5_period3.json`, `res_t5b_period3_se.json` | — | T5: third-period chances given the chance differential and total through two periods (600 games), date-clustered. |
| `res_t5c_split.json` | — | T5 split by date (before / from Nov 15) and a walk-forward MSE of the third-period differential, early slope applied to later games. |
| `res_wf_live_pp.json` | — | Walk-forward: in-game PP offset fitted Dec 9–11, scored Dec 12–13. |
| `res_wf_pts_tw.json` | — | Walk-forward: tailwind offset on 80c+ points legs fitted Dec 3–14, scored Dec 15–25. |
| `cla618_penalty_live_gate.py` | — | Prototype shadow gate (unexecuted), schema `cla618.pen_live.leg.v1`. |

## Programs, in run order

Paths are relative to `/workspace/master-betting/research/claude_architect/reports/`. Each program was pasted inline as one line.

**P1 — DK lines** (`cat data/raw/grading/espn_nhl_4*.json | jq -c '<P1>' > CLA-618_scripts/t1_lines.jsonl`)
```
def am: if . == null or . == "OFF" or . == "EVEN" then (if . == "EVEN" then 100 else null end) else tonumber end; def ip: if . == null then null elif . > 0 then 100 / (. + 100) else (0 - .) / ((0 - .) + 100) end; def ln: if . == null then null else (ltrimstr("o") | ltrimstr("u") | tonumber) end; (.header.id // .header.competitions[0].id) as $e | (.pickcenter // [])[0] as $p | if $p == null then empty else {e: $e, ou_c: ($p.total.over.close.line | ln), ou_o: ($p.total.over.open.line | ln), oo_c: ($p.total.over.close.odds | am | ip), uo_c: ($p.total.under.close.odds | am | ip), oo_o: ($p.total.over.open.odds | am | ip), uo_o: ($p.total.under.open.odds | am | ip), hm_c: ($p.moneyline.home.close.odds | am | ip), am_c: ($p.moneyline.away.close.odds | am | ip), hm_o: ($p.moneyline.home.open.odds | am | ip), am_o: ($p.moneyline.away.open.odds | am | ip)} end
```

**P2 — T1 steam absorption** (`cat CLA-618_scripts/t1_lines.jsonl CLA-339_scripts/gm339.jsonl | jq -s -c '<P2>'`)
The effective expected total is `E = line + (p_over_novig − 0.5) / 0.15`. The 0.15 is the approximate NHL probability mass on one integer total near 6. Slopes are within-date (date-demeaned) OLS with date-clustered sandwich errors. Games need 8+ prior games per team.
```
def nv(a; b): if a == null or b == null then null else a / (a + b) end; def ols($r; xf; yf): ($r | map({d: .d, x: xf, y: yf}) | map(select(.x != null and .y != null))) as $q | ($q | group_by(.d) | map((map(.x) | add / length) as $mx | (map(.y) | add / length) as $my | map(. + {xx: (.x - $mx), yy: (.y - $my)})) | flatten) as $z | ($z | map(.xx * .xx) | add) as $sxx | (($z | map(.xx * .yy) | add) / $sxx) as $b | ($z | group_by(.d) | map(map(.xx * (.yy - $b * .xx)) | add | . * .) | add | sqrt / $sxx) as $se | {n: ($q | length), b: $b, se: $se, t: ($b / $se)}; (map(select(has("oo_c"))) | map({key: .e, value: .}) | from_entries) as $L | [.[] | select(has("xo_h") and .eid != null and .nh >= 8 and .na >= 8) | . as $g | $L[.eid | tostring] as $l | select($l != null and $l.oo_c != null and $l.oo_o != null and $l.ou_c != null and $l.ou_o != null) | {d, xdev: (.xo_h + .xo_a - 2 * .lo_r), edge: (.xo_h - .xo_a), ch: (.ppo_h + .ppo_a), chd: (.ppo_h - .ppo_a), tot: (.hg + .ag), hw: (if .hg > .ag then 1 else 0 end), eo: ($l.ou_o + (nv($l.oo_o; $l.uo_o) - 0.5) / 0.15), ec: ($l.ou_c + (nv($l.oo_c; $l.uo_c) - 0.5) / 0.15), pho: nv($l.hm_o; $l.am_o), phc: nv($l.hm_c; $l.am_c)}] as $R | {games: ($R | length), ..., forecast_chances: ols($R; .xdev; .ch), forecast_chdiff: ols($R; .edge; .chd), total_move: ols($R; .xdev; .ec - .eo), total_resid_close: ols($R; .xdev; .tot - .ec), total_resid_open: ols($R; .xdev; .tot - .eo), real_ch_on_total_resid: ols($R; .ch; .tot - .ec), ml_move: ols(...; .edge; .phc - .pho), ml_resid_close: ols(...; .edge; .hw - .phc), ml_resid_open: ols(...; .edge; .hw - .pho)}
```

**P3 — live rows** (`cat CLA-154_scripts/pen.jsonl CLA-339_scripts/gm339.jsonl CLA-075_scripts/nhl_goals.jsonl CLA-075_scripts/kq_join.jsonl | jq -c -n '<P3>' > CLA-618_scripts/live_rows.jsonl`)
```
def ab: {"NJD":"NJ","TBL":"TB","SJS":"SJ","LAK":"LA"}[.] // .; def mon: {"10":"OCT","11":"NOV","12":"DEC"}; def code($d; $a; $h): ($d[2:4]) + (mon[$d[5:7]] // "X") + ($d[8:10]) + ($a | ab) + ($h | ab); reduce inputs as $r ({P: {}, G: {}, X: {}, Q: []}; if ($r | has("tk")) then (if $r.l == "nhl" and $r.per != null and $r.per <= 3 and $r.yes != null and $r.ya != null and $r.yb != null then .Q += [$r] else . end) elif ($r | has("goals")) then .G[$r.id | tostring] = $r.goals elif ($r | has("raw_h")) then .P[code($r.d; $r.a; $r.h)] = {gid: $r.gid, P: $r.P} elif ($r | has("xo_h")) then .X[$r.gid | tostring] = ($r.xo_h + $r.xo_a) else . end) | . as $S | $S.Q[] | . as $q | ($q.tk | split("-")[1]) as $cd | $S.P[$cd] as $pg | select($pg != null) | $pg.P as $pen | $S.X[$pg.gid | tostring] as $xo | ($S.G[$pg.gid | tostring] // []) as $gl | (3600 - $q.sr) as $el | [$pen[] | select(.c == 0 and .u > 0 and .t <= $el)] as $past | ($past | map(select(.sd == "a") | .u) | add // 0) as $chh | ($past | map(select(.sd == "h") | .u) | add // 0) as $cha | def active($sd; $ppside): [$past[] | select(.sd == $sd) | . as $p | select($el < ($p.t + 60 * $p.dur)) | select(($p.dur != 2) or ([$gl[] | select(.s == $ppside and .t > $p.t and .t <= $el)] | length == 0))] | length > 0; active("a"; "h") as $hpp | active("h"; "a") as $app | (if $hpp and ($app | not) then "h" elif $app and ($hpp | not) then "a" else "n" end) as $pp | ($q.sel | ascii_downcase) as $sl | (($q.ya + $q.yb) / 2) as $mid | (if $q.sel == "T" then (if $pp == "n" then 0 else 1 end) elif $pp == "n" then 0 elif $pp == $sl then 1 else (0 - 1) end) as $ppf | {e: $q.e, gid: $pg.gid, m: $q.m, sel: $q.sel, tk: $q.tk, k: $q.k, t: $q.t, per: $q.per, el: $el, lag: $q.lag, age: $q.age, mm: $q.mm, hs: $q.hs, as: $q.as, mid: $mid, ya: $q.ya, na: $q.na, w: ($q.ya - $q.yb), y: (if $q.yes then 1 else 0 end), pp: $pp, ppf: $ppf, chh: $chh, cha: $cha, chx: ($chh + $cha - ($xo // 6) * $el / 3600), xo: $xo}
```
The power-play state is taken at the **state row's** clock (`el = 3600 − sec_remaining`). The quote follows that state row by up to 120 s (`lag`). A minor ends early on a goal by the PP side. Majors and double minors run their full time (a double minor really ends one of its halves on a goal; that is ignored here). Overlapping penalties on both sides give `n`.

**P4 — T3a calibration by PP state** (`jq -s -c '<P4>' CLA-618_scripts/live_rows.jsonl`): `cl($R)` gives n, games, hit, mid, residual `y − mid`, and a game-clustered SE. Filter: `mm != true`, mid 0.05–0.95, width ≤ 0.05.
```
def cl($R): ($R | length) as $n | if $n == 0 then {n: 0} else ($R | map(.y - .mid) | add / $n) as $r | ($R | group_by(.e) | map(map(.y - .mid - $r) | add | . * .) | add | sqrt / $n) as $se | {n: $n, g: ($R | map(.e) | unique | length), hit: ($R | map(.y) | add / $n), mid: ($R | map(.mid) | add / $n), resid: $r, se: $se, t: (if $se > 0 then $r / $se else null end), brier_mid: ($R | map((.y - .mid) * (.y - .mid)) | add / $n)} end; map(select(.mm != true and .mid >= 0.05 and .mid <= 0.95 and .w <= 0.05)) as $A | {all: cl($A), total_pp: cl($A | map(select(.m == "TOTAL" and .ppf == 1))), total_ev: ..., spread_for: ..., spread_against: ..., spread_ev: ..., total_lag60_pp: ..., total_p3_pp: ..., total_p3_ev: ...}
```

**P5 — T3b onset jump**: consecutive snapshots of the same rung ≤ 450 s apart, same period, no score change, previous mid 0.03–0.97. The pair type is `onset` (n → PP), `ev` (n → n), `pp` (PP → PP) or `end` (PP → n). The mean change in mid is game-clustered. Every gap between snapshots of a rung is ≥ 300 s (median 417 s), so no tighter window exists.

**P6 — T3c chances so far**: Over-rung residual on `chx`, elapsed ≥ 1,200 s, pooled OLS with a game-clustered SE, plus buckets at ±1 chance.

**P7 — T2 lineup** (`jq -s -c '<P7>' CLA-244_scripts/stage_b_asof.jsonl`): `ld` = Σ over dressed skaters with ≥ 5 prior games of `dr60 × (ptoi / n) / 3600`, i.e. expected draws per game. `base` = mean `ld` over the team's previous ≤ 10 games (needs ≥ 5). `delta = ld − base`. The outcome is realised own chances minus the team-level expected chances (`R.ppo_* − xo_*`). Within-date OLS, date-clustered.

**P8 — T4 Kalshi drift** (`cat CLA-339_scripts/gm339.jsonl CLA-090_scripts/legs_fl.jsonl | jq -c -n '<join>' > CLA-618_scripts/pts_legs_fl.jsonl`, then a `jq -s` OLS with game-clustered SE). The join maps the Kalshi event code to date + away + home exactly as in P3.

**P9 — T5 period-3 reversion** (`jq -s -c '<P9>' CLA-154_scripts/pen.jsonl`): `x` = home minus away chances before 2,400 s, `y` = the same in 2,400–3,600 s; `xt`, `yt` are totals. OLS with date-clustered SE.

**P0 — next-call evening-up** (`jq -s -c '<P0>' CLA-244_scripts/stage_a2_espn.jsonl`; 317 ESPN games; output printed only, see report §3.5)
```
[.[] | select(.P != null) | [.P[] | select(.c == 0 and .u > 0)] | sort_by(.t) | . as $L | range(1; length) as $i | {prev: $L[$i-1].sd, cur: $L[$i].sd, diff: (([$L[0:$i][] | select(.sd == "h")] | length) - ([$L[0:$i][] | select(.sd == "a")] | length))}] | {n: length, p_same: ((map(select(.prev == .cur)) | length) / length), base_home: ((map(select(.cur == "h")) | length) / length), by_diff: (group_by([.diff, 2] | min | [., (0 - 2)] | max) | map({d: ([.[0].diff, 2] | min | [., (0 - 2)] | max), n: length, p_next_home: ((map(select(.cur == "h")) | length) / length)}))}
```
Result: `{"n":1430,"p_same":0.386,"base_home":0.486,"by_diff":[{-2: n 197, 0.685}, {-1: 399, 0.602}, {0: 385, 0.491}, {1: 334, 0.317}, {2: 115, 0.217}]}` (`diff` = home calls minus away calls so far; `p_next_home` = share of next calls against home).

**P10 / P11 — walk-forward**: the live offset is the mean `y − mid` per (market, `ppf`) on Dec 9–11, applied to Dec 12–13 rows clipped to [0.01, 0.99]. The points tailwind offset is `lm + b·(tw − mean tw)`, fitted on 80c+ legs dated ≤ Dec 14 and scored on Dec 15–25.

## Traps found

- `data/raw/grading/espn_nhl_*.json` has **no** Dec 12–13 NHL games, so `CLA-244_scripts/stage_a2_espn.jsonl` cannot be joined to the Dec 12–13 in-game tape. Join `CLA-154_scripts/pen.jsonl` (NHL play-by-play to Dec 22) through the ticker code instead: all 28 games join.
- jq precedence: `$pp == $q.sel | ascii_downcase` parses as `($pp == $q.sel) | ascii_downcase` and fails with "explode input must be a string". Bind `($q.sel | ascii_downcase) as $sl` first.
- An object value written as `diff: (a) - (b)` fails to compile; wrap the whole value in parentheses.
- In-game ladder snapshots of a rung are 300–700 s apart (none under 300 s), which is longer than most power plays in wall time. The tape cannot measure how fast Kalshi reprices a power play, only the average change across one.
