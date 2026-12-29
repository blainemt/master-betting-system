# CLA-110 helper files

Built 2026-12-26 PT with single-line inline `jq`. Python and DuckDB are refused in the research runner, so no parquet file was read and the Python prototype here was **not executed**. No database was opened, no production file was edited. `R/` stands for `research/claude_architect/reports/`, `S/` for `R/CLA-110_scripts/`.

## Files

| File | Rows | Built from | Content |
|---|---:|---|---|
| `tg.jsonl` | 6,448 | `R/CLA-060_scripts/goalie_games.jsonl` + `R/CLA-084_scripts/feat.jsonl` | One row per team-game, 2024-25 to 2026-12-22, with strictly pre-game goalie features and the exact game result |
| `gm.jsonl` | 3,223 | `tg.jsonl` | One row per game: `gid, s, d, tot, ot, sc10` and a block per side (`H`, `A`) |
| `sk_legs.jsonl` | 79,000 | `R/CLA-083_scripts/nhl_legs.jsonl` | Skater rung legs kept for this brief: points 1+, 2+, 3+; shots 2+ to 5+; goals 1+. Fields `st, k, sd, b, g, id, t, D, y, p0, mu` |
| `sk_by_goalie.jsonl` | 112 | `sk_legs.jsonl` + `tg.jsonl` | Report §5.1: ladder residual by opposing-goalie class |
| `sk_wf.jsonl` | 48 | same | Report §5.2: November-trained class offsets scored on December |
| `cla110_goalie_risk_proto.py` | | report §7 to §9 | Prototype feature builder, decision functions and shadow row. Not executed; run `--selftest` first |

### `tg.jsonl` fields

Identity and outcome: `gid, s` (season start year), `d, t, o, hr` (`H`/`R`), `st, stn` (starter id and name), `gga` (goals charged to the team's goalies), `sa` (shots against), `ng` (goalies used), `st_toi` (starter seconds), `xga` (exact goals against, empty-net and shootout goal included), `tot` (exact game total), `ot`, `sc10`.

Pre-game features (state is updated only after the row is written):

- `n`: team games this season before this one. `rest`: days since the previous game. `b2b2`: previous game was yesterday. `b2b1`: next game is tomorrow (schedule knowledge).
- `n1id`: goalie with the most starts in the team's previous 10 games this season, ties to the most recent start. `n1share`: his share of those starts. `isn1`: starter is that goalie. `n1prev`: that goalie started the previous game. `stprev`: the starter started the previous game.
- `alt`: most recent starter this season who is not `n1id`.
- `st_sgs`: starter's starts this season before this game. `gp_share`: starter's appearances this season ÷ the largest appearance count on his team (null when that count is under 5). This is the as-of version of `load_goalie_roles` in `research/live_snipe/tail_total_boosters.py`; under 0.5 is "backup".
- `st_lgs`, `st_lsa`: starter's starts and shots faced in the whole log before this game (the log begins October 2024, so use it only from 2025-26 on).
- `qst`, `qn1`, `qalt`: `(GA_before + 600·lgr) / (SA_before + 600)` for the starter, the No.1 and the alternate. `lgr` is the running league rate from games already written (0.100 until 5,000 shots).
- `st_rest`: days since the starter's last appearance. `st_b2b`: the starter also started yesterday.

Checks: 5,968 rows have `n >= 5`; the No.1 started 55.9% of them, 29.4% on a second leg and 62.1% with no back-to-back on either side, matching CLA-060 §2.4.

## Programs

### `tg.jsonl`

```
cat R/CLA-060_scripts/goalie_games.jsonl R/CLA-084_scripts/feat.jsonl | jq -s -c 'def dd($a; $b): ((($a+"T00:00:00Z")|fromdateiso8601) - (($b+"T00:00:00Z")|fromdateiso8601))/86400; (map(select(has("gs")))) as $GG | (map(select(has("tot"))) | reduce .[] as $f ({}; .[($f.gid|tostring)] = $f)) as $F | ($GG | group_by([.gid,.t]) | map({gid: .[0].gid, s: .[0].s, d: .[0].d, t: .[0].t, o: .[0].o, hr: .[0].hr, ga: (map(.ga)|add), sa: (map(.sa)|add), ng: (map(select(.toi > 0))|length), st: ((map(select(.gs==1))|.[0]) // (max_by(.toi))), ids: (map(select(.toi>0))|map(.id)), rows: map({id, ga, sa, gs, toi})})) as $TG | ($TG | group_by([.s,.t]) | map(sort_by(.d) | . as $L | [range(0; length) as $i | {k: (($L[$i].gid|tostring)+":"+$L[$i].t), nx: (if $i+1 < ($L|length) then $L[$i+1].d else null end)}]) | flatten | reduce .[] as $r ({}; .[$r.k] = $r.nx)) as $NX | $TG | sort_by([.d,.gid]) | reduce .[] as $r ({T: {}, G: {}, lg: {ga: 0, sa: 0}, out: []}; (.T[$r.t] // {s: 0}) as $T0 | (if $T0.s == $r.s then $T0 else {s: $r.s, games: [], gp: {}, gs: {}} end) as $T | ($T.games|length) as $n | ($T.games[-10:] | map(.st)) as $S | (if $n == 0 then null else ($S | to_entries | group_by(.value) | map({id: .[0].value, c: length, last: (map(.key)|max)}) | sort_by([.c, .last]) | last) end) as $n1 | (if $n == 0 then null else $T.games[-1] end) as $pv | (if $pv == null then null else dd($r.d; $pv.d) end) as $rest | $NX[(($r.gid|tostring)+":"+$r.t)] as $nx | (if .lg.sa >= 5000 then (.lg.ga/.lg.sa) else 0.1 end) as $lgr | . as $S0 | def gst($id): ($S0.G[($id|tostring)] // {ga: 0, sa: 0, gs: 0, gp: 0, last: null, lastst: null}); def q($id): gst($id) as $g | (($g.ga + 600*$lgr)/($g.sa + 600)); ($r.st.id) as $sid | gst($sid) as $g | (if $n1 == null then null else ([$T.games[] | select(.st != $n1.id)] | last | .st) end) as $alt | ([$T.gp[]] | max // 0) as $top | (($F[($r.gid|tostring)]) // null) as $f | .out += [{gid: $r.gid, s: $r.s, d: $r.d, t: $r.t, o: $r.o, hr: $r.hr, st: $sid, stn: $r.st.n, gga: $r.ga, sa: $r.sa, ng: $r.ng, st_toi: $r.st.toi, st_ga: $r.st.ga, st_sa: $r.st.sa, n: $n, rest: $rest, b2b2: ($rest == 1), b2b1: ($nx != null and dd($nx; $r.d) == 1), n1id: (if $n1 == null then null else $n1.id end), n1share: (if $n1 == null then null else ($n1.c / ($S|length)) end), isn1: ($n1 != null and $n1.id == $sid), n1prev: ($n1 != null and $pv != null and $pv.st == $n1.id), stprev: ($pv != null and $pv.st == $sid), alt: $alt, st_sgs: ($T.gs[($sid|tostring)] // 0), gp_share: (if $top >= 5 then (($T.gp[($sid|tostring)] // 0)/$top) else null end), st_lgs: $g.gs, st_lsa: $g.sa, qst: q($sid), qn1: (if $n1 == null then null else q($n1.id) end), qalt: (if $alt == null then null else q($alt) end), alt_lgs: (if $alt == null then null else gst($alt).gs end), lgr: $lgr, st_rest: (if $g.last == null then null else dd($r.d; $g.last) end), st_b2b: ($g.lastst != null and dd($r.d; $g.lastst) == 1), xga: (if $f == null then null elif $r.hr == "H" then $f.ag else $f.hg end), tot: (if $f == null then null else $f.tot end), ot: (if $f == null then null else $f.ot end), sc10: (if $f == null then null else $f.sc10 end)}] | .T[$r.t] = {s: $r.s, games: ($T.games + [{d: $r.d, st: $sid}]), gp: (reduce $r.ids[] as $i ($T.gp; .[($i|tostring)] = ((.[($i|tostring)] // 0) + 1))), gs: ($T.gs | .[($sid|tostring)] = ((.[($sid|tostring)] // 0) + 1))} | .G = (reduce ($r.rows[] | select(.toi > 0)) as $x (.G; (.[($x.id|tostring)] // {ga: 0, sa: 0, gs: 0, gp: 0, last: null, lastst: null}) as $o | .[($x.id|tostring)] = {ga: ($o.ga + $x.ga), sa: ($o.sa + $x.sa), gs: ($o.gs + $x.gs), gp: ($o.gp + 1), last: $r.d, lastst: (if $x.gs == 1 then $r.d else $o.lastst end)})) | .lg.ga += $r.ga | .lg.sa += $r.sa) | .out[]' > S/tg.jsonl
```

### `gm.jsonl`

```
jq -s -c 'group_by(.gid) | map(select(length == 2 and .[0].tot != null) | (map(select(.hr == "H"))|.[0]) as $h | (map(select(.hr == "R"))|.[0]) as $a | select($h != null and $a != null) | def sd($x): {t: $x.t, st: $x.st, n: $x.n, isn1: $x.isn1, sh: (if $x.n > 0 then ($x.st_sgs/$x.n) else null end), gps: $x.gp_share, lgs: $x.st_lgs, q: $x.qst, qn1: $x.qn1, qalt: $x.qalt, n1share: $x.n1share, n1prev: $x.n1prev, b2b2: $x.b2b2, b2b1: $x.b2b1, stb2b: $x.st_b2b, strest: $x.st_rest, ng: $x.ng, sttoi: $x.st_toi, xga: $x.xga, rest: $x.rest}; {gid: $h.gid, s: $h.s, d: $h.d, tot: $h.tot, ot: $h.ot, sc10: $h.sc10, H: sd($h), A: sd($a)}) | .[]' S/tg.jsonl > S/gm.jsonl
```

### `sk_legs.jsonl`

```
jq -c 'select((.st == "pts" and (.k == 1 or .k == 2 or .k == 3)) or (.st == "sog" and (.k >= 2 and .k <= 5)) or (.st == "gls" and .k == 1)) | {st, k, sd, b, g, id, t, D, y, p0, mu}' R/CLA-083_scripts/nhl_legs.jsonl > S/sk_legs.jsonl
```

## Passes (report section, inputs, method)

| Section | Input | Method |
|---|---|---|
| 3.1, 3.2 | `gm.jsonl` | Count of sides matching a class (`isn1` false; `gps < 0.5`; `sh < 0.35`), then `n`, mean, variance and tail shares of `tot`. Rows need `n >= 5` on both sides (`n >= 10` for the season-share class; both `gps` non-null for the builder class) |
| 3.3 | `tg.jsonl` | Rows with `n >= 10`. Team prior mean `tm = (sum of earlier xga this season + 10·3.05) / (games + 10)`, via `foreach` in date order. Class means of `xga`, `xga − tm` with a plain standard error, save rate `1 − Σgga/Σsa`, tail shares, starter pulled = `ng > 1 and st_toi < 3000` |
| 3.4 | `gm.jsonl` | Relief = `ng > 1` on either side |
| 3.5 table test | `tg.jsonl` | Folds 2025 and 2026; training = earlier seasons. Cell = slot : No.1-share band : `n1prev`. `P(backup)` per cell shrunk with 20 pseudo-rows. Bust rates for dual-backup games (shrunk with 50 pseudo-games at the base rate) and for the rest. `pC` uses the actual configuration, `pU = r01 + p_h·p_a·(r2 − r01)`. Brier differences with a date-clustered error `sqrt(C/(C−1)·Σ_d (a_d − μ·n_d)²)/N` |
| 3.5 regression | `tg.jsonl` | One-variable OLS of `tot` on `gq = qst_h + qst_a`, on the expected mix `Σ p·qn1 + (1−p)·qalt` and on `qn1_h + qn1_a`; fitted on earlier seasons, scored by test mean squared error. Weak-pair cut = 80th percentile of the training seasons |
| 3.7 | `R/CLA-073_scripts/nhl_espn_odds.jsonl` + `gm.jsonl` | Order-free team key and a one-day date window (ESPN codes TB, SJ, LA, NJ mapped) |
| 4.2 | `tg.jsonl` | Same cell table scored on `isn1`; Brier against the training base rate; calibration in five bands |
| 5.1 | `sk_legs.jsonl` + `tg.jsonl` | Join on game id; the opposing row is the one whose team differs. `y − p0` by class with errors clustered by date; `dd` = class residual minus non-class residual |
| 5.2 | same | Offsets learned on legs dated before 2026-12-01 and added to `p0` for later legs; Brier against `p0` plus the global offset |
| 5.3 | `R/CLA-060_scripts/ft_legs.jsonl` + `ft_results.jsonl` + `tg.jsonl` | Last pre-game ask above zero, result yes or no, joined on tip date and opposing team; errors clustered by game |
| 5.4 | `tg.jsonl` | As 3.3 with shots against and a 28-shot prior |
| 6.5 | `R/CLA-094_scripts/slate_2026-12-26.jsonl` + `goalie_games.jsonl` | Each named goalie matched on first initial plus the first four letters of the surname; share, rolling No.1 and quality as of Dec 22 |

## Traps met

- An object value of the form `key: (expr) as $x | ...` is a jq syntax error; wrap the whole binding in parentheses.
- The rolling No.1 is unstable for tandems (a 5–5 split flips on the most recent start). Use it for starter prediction, and use the games-played share for the backup label.
- `st_lgs` counts starts since October 2024 only. Every goalie looks inexperienced early in 2024-25, so experience bands use 2025-26 onward.
- A class offset learned in November flipped sign in December for points against back-to-back opponents (−6.2 points in training, +4.2 in the test). Class offsets on six weeks of data are not stable enough to apply.
