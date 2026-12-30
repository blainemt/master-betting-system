# CLA-837 scripts: follow-through on CLA-795 (in-play failure modes), score-state pass

Dec 30, 2026, about 12:58–1:35 AM PT. Research only. All passes are inline `jq` run from `/workspace/master-betting`. `python3` needed approval in this runner, so it was not run, and the Python file here is an **unexecuted** port.

**Data rules.** No SQLite database, `-wal`/`-shm` file or parquet was opened. Outcomes come from slates up to Dec 26 only. `research/live_game/forward/dec27_2026-12-27/` was not read, and no row dated Dec 27 or later appears in any output (checked: `mpred.json` has 0 such rows; the dates in `gj.jsonl` run from Dec 11 to Dec 26).

## Files

| File | Rows | What |
|---|---|---|
| `grid_events.txt`, `summ_events.txt`, `avail_events.txt` | — | Event-ID lists. The first two were left by an earlier attempt that was cut off by a provider lockout |
| `games_raw.jsonl` → `games.jsonl` | 667 → 469 | One row per NBA game from `data/raw/nba_v2/summary/4019*.json` plus `data/raw/grading/espn_nba_4019*.json`, keeping the copy with the most plays. Fields: home and away abbreviations, DraftKings `pickcenter` spread (home, negative = home favoured) and total, final score, and the score timeline `sc` = [epoch of play wallclock, home, away, period] at each score change |
| `gj.jsonl` | 92,701 | `CLA-795_scripts/grid795.jsonl` joined as-of to the score at each grid time (last score change with wallclock ≤ grid `ts`). Adds `hs`, `as`, `am` (\|margin\|), `lead` (from the contract team's view), `k` (strike), `persist`, `cush`, `pts`, `proj`, `ou`, `sp`, `H`. `nog` marks 2,495 rows from the 3 grid games with no play file. **Note:** the grid's `w` field is the quote width; later passes overwrite `.w` with the window label |
| `p1_amb_persist.json` | — | H-795-1 on the CLA-795 universe (first observation per ticker, side and window) |
| `p2_amb_persist_mkt.json` | — | H-795-1 primary: first observation per ticker, side, window and margin bucket, split by market and E9 |
| `t0.jsonl` | 111 | Grid tip epoch per game key (`m == 0`) |
| `pl.jsonl` | 465 | Placed NBA in-play legs from `CLA-704_scripts/u704.jsonl`, with the score at fill (fill = t0 + minutes in play) and `lt` = margin from the leg team's view |
| `p3_placed_state.json` | — | Placed in-play legs by window × margin bucket × side |
| `mf.jsonl` | 21,817 | Score-state model features: `r` = share of regulation left, `num` = margin-or-points path numerator |
| `mpred.json` | 20,103 | Walk-forward score-state model predictions `pmod` (σ for spreads and τ for totals fitted on earlier dates only) |
| `p4_model_brier.json` | — | Paired Brier: model, mid, 50/50 blend against the ask |
| `p5_gap.json`, `p6_slope.json`, `p7_veto_wf.json` | — | Gap buckets (two-sided), residual-on-gap slope, and the walk-forward gap-veto threshold |
| `mf2.jsonl`, `mpred2.json` | 21,817; 20,103 | The same as `mf.jsonl` and `mpred.json`, with the quote width kept as `wq` plus `tk` and `m`. The predictions are identical (Σ pmod 18,617.65 in both) |
| `p8_width_overlap.json` | — | Gap tail × width; walk-forward veto restricted to width ≤ 5c |
| `multiple_testing_ledger.jsonl` | 1 summary row | Looks counted this pass |
| `cla837_score_state_gap.py` | — | Unexecuted Python port of the shadow stage (§6 of the report) |

## Check values

- Join check: 42,560 of 42,560 spread rows and 44,195 of 44,195 total rows with a non-tied score settle the same way as the final score implies. One grid game (401910178) has its last 3 scoring plays without wallclock, which affects only its final minutes.
- H-795-1 (99 non-E9 games, spreads, 0–20 min, \|margin\| ≥ 10, betting the leader holds): n 230, 27 games, +0.13 pp vs ask (SE 4.65).
- Walk-forward σ: 13–15 points for spreads, 16 points for totals (22 on the first test date).
- Model gap < −0.10 (model 10+ pp under the mid): n 164, 47 games, −13.06 pp vs ask (SE 5.62).
- Walk-forward veto: blocked 113, 36 games, hit 0.717 vs ask 0.888, −17.13 pp (SE 7.25); kept 16,507, +0.34 (SE 0.90).
- Width overlap: the walk-forward veto within width ≤ 5c blocks 116 contracts in 35 games at −10.47 pp (SE 6.33). Width > 2c with gap < −0.10: 42 contracts, −30.64 pp (SE 10.13). Width > 2c with gap ≥ −0.04: 1,153 contracts, +0.15 pp.

## Programs (paste inline, one per call, from the repo root)

Helper `cell` (game-clustered mean residual) used throughout:

```
def cell: (length) as $n | if $n == 0 then {n:0} else (map(.y - .ask)|add/$n) as $mu | (group_by(.e) | map(map(.y - .ask - $mu)|add)) as $gs | ($gs|length) as $G | {n:$n, g:$G, res:($mu*10000|round/100), se:((($gs|map(.*.)|add) * $G/([$G-1,1]|max) | sqrt)/$n*10000|round/100)} end;
```

**S1 games** (`games_raw.jsonl`, then `jq -s -c 'group_by(.e) | map(max_by(.np)) | .[] | select(.np > 50)'` → `games.jsonl`):

```
cat data/raw/nba_v2/summary/4019*.json data/raw/grading/espn_nba_4019*.json | jq -c 'select(.header != null) | (.header.competitions[0]) as $c | {e: .header.id, h: ([$c.competitors[] | select(.homeAway=="home") | .team.abbreviation][0]), a: ([$c.competitors[] | select(.homeAway=="away") | .team.abbreviation][0]), ou: (.pickcenter[0].overUnder // null), sp: (.pickcenter[0].spread // null), np: ((.plays // []) | length), fh: ([$c.competitors[] | select(.homeAway=="home") | .score][0]), fa: ([$c.competitors[] | select(.homeAway=="away") | .score][0]), sc: ([(.plays // [])[] | select(.wallclock != null) | [(.wallclock[0:19] + "Z" | fromdateiso8601), .homeScore, .awayScore, .period.number]] | reduce .[] as $p ([]; if length == 0 or (.[-1][1] != $p[1] or .[-1][2] != $p[2]) then . + [$p] else . end))}'
```

**S2 as-of score join** (`gj.jsonl`): `cat games.jsonl ../CLA-795_scripts/grid795.jsonl | jq -n -c '…'`, with a `foreach` that stores each game's timeline, then for each grid row binary-searches (`bsearch`) the last score change at or before `ts`. Kalshi codes map to ESPN codes as GSW→GS, NOP→NO, NYK→NY, SAS→SA, UTA→UTAH, WAS→WSH. Spread strike `k` = ticker number − 0.5, and the YES event is "team wins by more than k". `persist` for spreads = (YES and team leads) or (NO and team trails). For totals, `proj` = points × 2880 / elapsed seconds (null under 180 s), and `persist` = (YES and proj > pregame total) or (NO and proj < pregame total). Its outputs were validated by the join check above. Body:

```
cat research/claude_architect/reports/CLA-837_scripts/games.jsonl research/claude_architect/reports/CLA-795_scripts/grid795.jsonl | jq -n -c 'def mp: {"GSW":"GS","NOP":"NO","NYK":"NY","SAS":"SA","UTA":"UTAH","WAS":"WSH"}; foreach inputs as $r ({}; if ($r|has("sc")) then .[$r.e] = ($r + {tt: ($r.sc|map(.[0]))}) else . end; if ($r|has("sc")) then empty else (.[$r.e]) as $G | if $G == null then ($r + {nog: true}) else ($r.ts | fromdateiso8601) as $t | ($G.tt | bsearch($t)) as $b | (if $b >= 0 then $b else (-1 - $b) - 1 end) as $i | (if $i < 0 then [0,0,0] else [$G.sc[$i][1], $G.sc[$i][2], $G.sc[$i][3]] end) as $s | ($s[0] - $s[1]) as $hm | (2880 - ($r.sr // 2880)) as $el | {d:$r.d, e:$r.e, tk:$r.tk, mkt:$r.mkt, side:$r.side, cls:$r.cls, m:$r.m, el:$el, ask:$r.ask, mid:$r.mid, w:$r.w, y:$r.y, hs:$s[0], as:$s[1], ou:$G.ou, sp:$G.sp, H:$G.h} + (if $r.mkt == "SPREAD" then ($r.tk | split("-") | .[2]) as $suf | ($suf | gsub("[0-9]";"")) as $tm | (mp[$tm] // $tm) as $tmE | (if $tmE == $G.h then 1 elif $tmE == $G.a then -1 else 0 end) as $sg | ($hm * $sg) as $ld | (($suf | gsub("[A-Z]";"") | tonumber) - 0.5) as $k | {tmok: ($sg != 0), lead: $ld, k: $k, am: ($hm|fabs), persist: (if $ld == 0 then null else (($r.side == "YES" and $ld > 0) or ($r.side == "NO" and $ld < 0)) end), cush: (if $r.side == "YES" then $ld - $k else $k - $ld end)} else ($s[0] + $s[1]) as $pts | (if $el >= 180 then ($pts * 2880 / $el) else null end) as $pj | {k: $r.line, am: ($hm|fabs), pts: $pts, proj: $pj, persist: (if $pj == null or $G.ou == null then null else (($r.side == "YES" and $pj > $G.ou) or ($r.side == "NO" and $pj < $G.ou)) end), cush: (if $r.side == "YES" then $pts - $r.line else $r.line - $pts end)} end) end end)' > research/claude_architect/reports/CLA-837_scripts/gj.jsonl
```

S3 body (`jq -s -c '…' gj.jsonl > mf.jsonl`):

```
def mp: {"GSW":"GS","NOP":"NO","NYK":"NY","SAS":"SA","UTA":"UTAH","WAS":"WSH"}; ["26DEC18GSWTOR","26DEC18NYKWAS","26DEC18OKCCHA","26DEC23GSWLAC","26DEC23INDPHX","26DEC23MINMIL","26DEC23OKCNOP","26DEC23TORMEM","26DEC26INDUTA"] as $E9 | map(select(.nog != true and .ask >= 0.85 and .ask < 0.99 and .sp != null and .ou != null) | . + {w: (if .m < 20 then "a0_20" elif .m < 60 then "b20_60" else "c60p" end), gk: (.tk|split("-")|.[1]), amb: (if .am < 5 then "0-4" elif .am < 10 then "5-9" else "10+" end), r: ((2880 - .el) / 2880)} | select(.r >= 0.02)) | group_by([.tk,.side,.w,.amb]) | map(min_by(.m)) | map(. as $x | ($x.gk as $k | $E9 | index($k) != null) as $e9 | if $x.mkt == "SPREAD" then ($x.tk | split("-") | .[2] | gsub("[0-9]";"")) as $tm | ((mp[$tm] // $tm) == $x.H) as $home | ((0 - $x.sp) * (if $home then 1 else -1 end)) as $mu | {d:$x.d, e:$x.e, gk:$x.gk, e9:$e9, w:$x.w, mkt:$x.mkt, side:$x.side, ask:$x.ask, mid:$x.mid, y:$x.y, r:$x.r, am:$x.am, persist:$x.persist, num: ($x.lead + $mu * $x.r - $x.k)} else {d:$x.d, e:$x.e, gk:$x.gk, e9:$e9, w:$x.w, mkt:$x.mkt, side:$x.side, ask:$x.ask, mid:$x.mid, y:$x.y, r:$x.r, am:$x.am, persist:$x.persist, num: ($x.pts + $x.ou * $x.r - $x.k)} end) | .[]
```

(The run that produced `mf.jsonl` also wrote a stray `wd` field equal to the window label. It is unused.)

**S3 model features** (`mf.jsonl`): universe ask ∈ [0.85, 0.99), `r` = (2880 − elapsed)/2880 ≥ 0.02, first observation per (ticker, side, window, margin bucket). Spread: `num` = lead + (−home spread × ±1) × r − k. Total: `num` = points + pregame total × r − k.

**S4 walk-forward model** (`mpred.json`):

```
def Phi($x): if $x < 0 then 1 - Phi(0 - $x) else (1 / (1 + 0.2316419 * $x)) as $t | 1 - (0.3989422804 * ((0 - $x * $x / 2) | exp)) * ($t * (0.319381530 + $t * (-0.356563782 + $t * (1.781477937 + $t * (-1.821255978 + $t * 1.330274429))))) end; def pm($s): (Phi(.num / ($s * (.r | sqrt)))) as $p | (if .side == "NO" then 1 - $p else $p end) | ([[., 0.005] | max, 0.995] | min);
```

For each test date (from the third date on), σ ∈ {9,…,19} (spreads) and τ ∈ {12,14,…,26} (totals) minimise Brier on all earlier dates.

**S5 walk-forward veto** (`p7_veto_wf.json`): on each test date, X ∈ {0.04, 0.06, 0.08, 0.10, 0.15} minimises the training mean (y − ask) over contracts with pmod − mid < −X (at least 20 blocked); block test contracts with pmod − mid < −X.

**Ticket passes** (printed, not saved): `CLA-671_scripts/panel671.jsonl`, excluding cbb, grouped by (d, tk). The expected count of tickets "lost only on in-play legs" = Σ Π(pregame asks) × (1 − Π(in-play asks)). The same-game pair lift uses unique legs (`m:s`) per game and window, scaled by that window's realised/expected miss ratio `s`.
