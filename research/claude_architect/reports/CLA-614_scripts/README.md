# CLA-614 scripts: opponent shot-blocking rate (NHL-02) under live state, steam and news

Research only. Built 2026-12-28 by Claude Architect worker 3. Inline jq only (python3 refused in this runner); `cla614_block_live_gate.py` was **never executed**. No SQLite opened; no outcome dated 2026-12-27+ read (Dec 27 quote paths in `nhl_mv614.jsonl` are never joined to a result). `R = /workspace/master-betting/research/claude_architect/reports` (type absolute paths out; shell variables are refused).

## Files

| File | Rows | Content |
|---|---:|---|
| `nhl_mv614.jsonl` | 2,624 | NHL `player_points` tracker legs (Dec 3–27 quotes): `l k mk th pl tm sd gm d nq al bl ml tl cpl me te we` (late ask/bid/mid, minutes before tip of last quote, first mid inside T−6h and its width) |
| `nhl_live614.jsonl` | 79 | NHL live-tape games Dec 9–23: P2-end score (`h2`,`a2`), regulation-end score (`h3`,`a3`), final, `ok` (last P2 snap == first P3 snap), OT flag, in-play snap count, median play age, mismatch share |
| `nhl_blkout614.jsonl` | 1,200 | Defence team-games: as-of top-2 blockers, `fout` fresh absences, realised blocks `bm`, as-of totals `tg`/`tn`, attempts faced `att`, shooter SOG `shs`, shooter goals `gs` |
| `res_l1_mech.json` | | Report 3.1 mechanism table |
| `res_l1_goals.json` | | Report 3.1 score-state tables (note: `trail_share` and `g3_1plus` fields are a precedence bug, always 1; not quoted) |
| `res_t2_steam.json` | | Report 3.2 |
| `res_t3_news.json` | | Report 3.3 |
| `res_nba_f521.json` | | Report 3.4 and 3.5 mechanism (count fields ×100, i.e. 0.01 assists) |
| `res_nba_half.json` | | Report 3.5 halftime re-price |
| `res_tape.json` | | Report 4.3 tape quality |
| `cla614_block_live_gate.py` | | Unexecuted Python port of the annotation/gate logic with `--selftest` |

## Programs (as run; each one inline)

Shared helper (date-clustered mean and SE; NBA passes group by `.gid`):
```
def cs(f): length as $n | if $n < 2 then [null,null] else ((map(f) | add) / $n) as $m | (group_by(.d) | map((map(f) | add) - length * $m)) as $dd | ($dd | length) as $C | [($m*1000|round/10), (if $C > 1 then ((($dd | map(. * .) | add) * $C / ($C - 1) | sqrt) / $n * 1000 | round / 10) else null end)] end;
```

`nhl_mv614.jsonl`:
```
grep -h '"sport":"nhl"' /workspace/master-betting/research/forward_tracker/log.jsonl | jq -c 'select(.ask != null and .bid != null) | {l: .leg, k: .ticker, mk: .market, th: .threshold, pl: .player, tm: .team, sd: .side, gm: .teams, d: (.tip[0:10]), tip: ((.tip[0:19] + "Z") | fromdateiso8601), t: ((.logged_at[0:19] + "Z") | fromdateiso8601), a: .ask, b: .bid, cp: .cal_p, inj: .injury}' | jq -s -c 'map(select(.t < .tip)) | group_by(.l) | map(sort_by(.t) | {l: .[0].l, k: .[0].k, mk: .[0].mk, th: .[0].th, pl: .[0].pl, tm: .[0].tm, sd: .[0].sd, gm: .[0].gm, d: .[0].d, nq: length, al: .[-1].a, bl: .[-1].b, ml: ((.[-1].a + .[-1].b) / 2), tl: ((.[-1].tip - .[-1].t) / 60 | floor), cpl: .[-1].cp, e: (. as $q | map(select(.t >= ($q[0].tip - 21600))) | .[0])} | . + {me: (if .e then ((.e.a + .e.b) / 2) else null end), te: (if .e then ((.e.tip - .e.t) / 60 | floor) else null end), we: (if .e then (.e.a - .e.b) else null end)} | del(.e)) | .[]' > R/CLA-614_scripts/nhl_mv614.jsonl
```
(tip and logged_at are both `-08:00` in December, so the offset is dropped on both sides.)

`res_l1_mech.json` (on `R/CLA-150_scripts/tg150.jsonl`):
```
jq -s -c 'def g(o; k): (o[k] // 0); def tot(o; t): (["ev","pp","sh","ot"] | map(g(o; . + "_" + t)) | add); def cs(f): <3-decimal variant>; [ .[] | . as $r | (["H","A"][]) as $s | $r[$s] as $o | {d: $r.d, g: $r.gid, s12: g($o;"p12_s"), m12: g($o;"p12_m"), b12: g($o;"p12_b"), s: tot($o;"s"), m: tot($o;"m"), b: tot($o;"b")} | . + {a12: (.s12 + .m12 + .b12), s3: (.s - .s12), m3: (.m - .m12), b3: (.b - .b12)} | . + {a3: (.s3 + .m3 + .b3), bs12: (if .a12 > 0 then .b12 / .a12 else null end)} ] | map(select(.a12 >= 20)) | <attempt terciles, then bs12 terciles inside each; per cell n, bs12, s12, cs(.s3), cs(.a3), sum(b3)/sum(a3), sum(s3)/sum(a3)>'
```

`nhl_live614.jsonl`:
```
grep -h '"league":"nhl"' <capture 2026-12-09, 12-1[0-9], 12-2[0-3]> | jq -R -c 'fromjson? | {e: .event_id, su: .start_utc, h: .home_abbr, a: .away_abbr, st: .status, p: .period, c: .clock_sec, hs: .home_score, as: .away_score, f: .is_final, age: .last_play_age_s, mm: .score_mismatch_sb_vs_pbp, fa: .fetched_at}' | jq -s -c 'def mp: {"LA":"LAK","NJ":"NJD","SJ":"SJS","TB":"TBL","UTAH":"UTA"}[.] // .; group_by(.e) | map(sort_by(.fa) | <l2 = last in-play P2 snap, f3 = first in-play P3 snap, f4 = first in-play P4+ snap, fin = first final>; ok = l2,f3,fin present and l2 score == f3 score; h3/a3 = f4 score if OT else final) | .[]'
```

`res_l1_goals.json`: `cat tg150.jsonl nhl_live614.jsonl | jq -s`; join tape game to tg150 on `home@away` and `d == su[0:10]` or the day before; per side `lead2`, `g3` (regulation P3 goals), `a3`, `bs12`; group by state, by bs12 (cuts 0.21/0.27) and by state × (bs12 < 0.24).

`res_t2_steam.json`: `cat R/CLA-240_scripts/kl240.jsonl R/CLA-614_scripts/nhl_mv614.jsonl | jq -s`; lookup kl240 on `k + ":" + sd` (rows with `w` and `idx` non-null); keep paths with `me != null and d <= "2026-12-26"`; terciles of `idx` on the joined panel; move buckets ±2c; residuals `w - ml`, `w - me`.

`nhl_blkout614.jsonl` (on `R/CLA-240_scripts/stage_a_games.jsonl`, sorted by date): reduce with per-team player state `{gp, bm}`, last roster and games count; before each game, top-2 skaters by bm/gp with gp ≥ 10, `fout` = top-2 in last roster and not dressed today; then update state. Attempts faced = sum of the shooting side's `(ev|pp|sh|ot)_(s|m|b)`.

`res_t3_news.json`: `cat nhl_blkout614.jsonl kl240.jsonl | jq -s`; panel `ntop == 2 and tn >= 10`; `eb = tg/tn`; legs joined on `d + ":" + opp` (or the day before); residual vs `(ask+bid)/2`.

`res_nba_f521.json`: `cat R/CLA-610_scripts/mv610.jsonl R/CLA-610_scripts/lv.jsonl R/CLA-521_scripts/nba_legs521b.jsonl | jq -s`; key `gid _ lettersonly(lower(name)) _ thr _ side`; terciles on `odbr` at 0.09567 / 0.10540 (CLA-521); game-clustered `cs`.

`res_nba_half.json`: same join with `lv`; `need = thr - h1 >= 1`, no OT; `p_live = 1 - P(Poisson(mean * 0.4805) >= need)`; `hot = h1 >= mean*0.5 + 1`; `te = d > 2026-12-14`.

`res_tape.json`: one `jq -s` pass over `nhl_live614.jsonl` (median of per-game median play age, mismatch share).

## Golden values

| Check | Value |
|---|---|
| Mechanism sides | 1,191 |
| Tape games / ok | 79 / 65 |
| Quote paths / joined graded / Dec 26 | 2,624 / 2,261 / 277 |
| idx cuts | 0.977859 / 1.022401 |
| Scratch panel / fresh out | 880 / 57 |
| NBA assists NO joined / mid ≥ .90 | 1,362 / 451 |
| Halftime legs / p_live ≥ .90 | 1,297 / 830 |
| F521-1 residual lo / hi | −5.0 ± 2.1 / +4.2 ± 1.0 |
| Halftime residual lo / hi | −0.6 ± 1.1 / +0.5 ± 1.0 |
