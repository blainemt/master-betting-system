# CLA-097 scripts and reproduction

Every measured number in the CLA-097 report came from single-line `jq` programs pasted inline (the runner refuses `python3`, DuckDB and `jq -f`). No database was opened and no parquet was read. Run from the repo root. `S` stands for `research/claude_architect/reports/CLA-097_scripts` and must be written out in full when pasting, because the runner also refuses shell variables.

## Files

| File | What it is |
|---|---|
| `prebet_snapshot_v2_proto.py` | Prototype resolver, gates and deadline verdict. **Not executed in the authoring run.** First test: `python3 prebet_snapshot_v2_proto.py --selftest` must print `selftest ok` |
| `ft_dec26.jsonl` | Dec 26 forward-tracker rows: `l` leg, `t` logged_at, `tip`, `m` model_p, `c` cal_p, `cm` cal_method, `mv` model_version, `mg` model_generated, `a` ask, `b` bid (6,154 rows) |
| `ft_micro.jsonl` | One row per tracker leg with at least one pre-start quote (32,773 legs): `l`, `sport`, `mk`, `side`, `tip`, `n` quotes, `t_last`, `lead_min`, `a`/`b`/`c` last ask, bid, cal_p, `a_prev`, `gap_min` (minutes between the last two quotes), `a_first`, `span_min` |
| `wf_rows.jsonl` | 7,072 walk-forward test contracts: `date`, `y`, `ask`, `pcal`, `bd` ask band, `cell`, `p2` Platt on the ask, `p4` cell correction, `wa`/`wb` Platt coefficients used for that date, `cn` cell training count |

Assumptions: `logged_at` and `tip` carry the same UTC offset, so they compare as strings; `ask` and `bid` are on the leg's own side; game cluster key is the second part of the ticker.

## P1. Dec 26 tracker extract (report 2.2)

```
grep -h "26DEC26" research/forward_tracker/log.jsonl | jq -c '{src: "ft", l: .leg, t: .logged_at, tip, m: .model_p, c: .cal_p, cm: .cal_method, mv: .model_version, mg: .model_generated, a: .ask, b: .bid}' > S/ft_dec26.jsonl
```

## P2. Join the 73 excluded legs to the tracker through the non-protected twin (report 2.2)

```
cat research/leg_provenance/2026-12-26_kalshi_w3.json S/ft_dec26.jsonl | jq -s -c '(.[0].exclude | map({k: (.ticker | sub("PROT-"; "-")) , side, ask, tk: .ticker})) as $legs | (.[1:] | map(select(.t <= "2026-12-26T18:08:55-08:00")) | group_by(.l) | map(max_by(.t)) | reduce .[] as $r ({}; .[$r.l] = $r)) as $ft | (.[1:] | reduce .[] as $r ({}; .[($r.l | split("-")[1])] = $r.tip)) as $tips | [ $legs[] | . as $L | ($ft[($L.k + ":" + $L.side)]) as $f | {tk: $L.tk, side: $L.side, ask: $L.ask, g: ($L.tk | split("-")[1]), tip: ($f.tip // $tips[($L.tk | split("-")[1])]), ft_m: $f.m, ft_c: $f.c, ft_a: $f.a, ft_t: $f.t} ] | {n: length, matched_leg: (map(select(.ft_t != null))|length), tip_known: (map(select(.tip != null))|length), started: (map(select(.tip != null and .tip <= "2026-12-26T18:08:55-08:00"))|length), by_game: (group_by(.g) | map({g: .[0].g, n: length, tip: .[0].tip, matched: (map(select(.ft_t != null))|length)}))}'
```

Live state at the audit time (the tape is UTC; 6:08 PM PT is 02:08Z on Dec 27):

```
grep -h -E "2026-12-27T02:0[789]" research/live_game/capture/2026-12-2[67].jsonl | jq -c -R 'fromjson? | {league, short, start_utc, status, status_detail, sec_remaining, home_score, away_score, last_play_age_s, fetched_at}' | jq -s -c 'group_by(.short) | map(max_by(.fetched_at)) | .[]'
```

WSH @ MIN (NFL) has no tracker row; its start time came from the tape.

## P3. Walk-forward refit of the ask (report 3.4; writes `wf_rows.jsonl`)

```
jq -s -c 'def lg: (. / (1 - .)) | log; def sg: 1 / (1 + ((0 - .) | exp)); def clip: if . < 0.01 then 0.01 elif . > 0.99 then 0.99 else . end; def band: if . < 0.80 then "a_lt80" elif . < 0.85 then "b_80_85" elif . < 0.90 then "c_85_90" elif . < 0.95 then "d_90_95" else "e_95p" end; def fit($rows): reduce range(0;12) as $i ({a:0,b:1}; . as $w | ($rows | map(((($w.a + $w.b * .x) | sg)) as $p | [($p - .y), (($p - .y) * .x), ($p*(1-$p)), ($p*(1-$p)*.x), ($p*(1-$p)*.x*.x)])) as $s | ($s|map(.[0])|add) as $g0 | ($s|map(.[1])|add) as $g1 | (($s|map(.[2])|add) + 0.001) as $h00 | ($s|map(.[3])|add) as $h01 | (($s|map(.[4])|add) + 0.001) as $h11 | ($h00*$h11 - $h01*$h01) as $det | {a: ($w.a - ($h11*$g0 - $h01*$g1)/$det), b: ($w.b - ($h00*$g1 - $h01*$g0)/$det)}); (map(select(.ask != null and .ask > 0 and .ask < 1)) | map(. + {x: (.ask|clip|lg), bd: (.ask|band), cell: (.sport + "|" + (if (.series|endswith("PROT")) then "PROT" else "STD" end) + "|" + .side + "|" + (.ask|band))})) as $all | ($all | map(.date) | unique) as $ds | [ $ds[] as $d | ($all | map(select(.date < $d))) as $tr | select(($tr|length) >= 500) | fit($tr) as $w | ($tr | group_by(.cell) | map({key: .[0].cell, value: {n: length, d: (((map(.y)|add) - (map(.ask)|add)) / length)}}) | from_entries) as $ct | $all[] | select(.date == $d) | . as $r | ($ct[$r.cell] // {n:0,d:0}) as $c | {date: $d, y, ask, pcal, bd, sport, side, cell, prot: (.series|endswith("PROT")), wa: $w.a, wb: $w.b, cn: $c.n, p2: (($w.a + $w.b * .x) | sg), p4: ((.ask + ($c.n / ($c.n + 100)) * $c.d) | clip)} ] | .[]' research/claude_architect/reports/CLA-057_scripts/dataset_a_dedup.jsonl > S/wf_rows.jsonl
```

The Platt fit is twelve Newton steps with a 0.001 ridge on the diagonal. Training rows for date `d` are all rows with `date < d`; dates with fewer than 500 training rows only train.

Scoring: `jq -s` over `wf_rows.jsonl` with `st(f) = {n, hit, mean f, Brier, log loss}` for `.ask`, `.p2`, `.p4` (all rows) and `.pcal` (rows where it exists), by `bd`, and the date-clustered Brier difference

```
def cdiff(f; g): (group_by(.date) | map({n: length, s: (map(((f - .y)*(f - .y)) - ((g - .y)*(g - .y))) | add)})) as $c | ($c|map(.n)|add) as $N | (($c|map(.s)|add)/$N) as $m | ($c|length) as $D | {diff: $m, se: ((($D/($D-1)) * ($c|map((.s - $m*.n) * (.s - $m*.n))|add) | sqrt) / $N), D: $D};
```

## P4. Per-leg quote table from the tracker (report 3 and 4; writes `ft_micro.jsonl`, about two minutes)

```
jq -c '[.leg, (.logged_at[0:19]), (.tip[0:19]), .ask, .bid, .cal_p, .sport, .market, .side]' research/forward_tracker/log.jsonl | jq -s -c 'def ep: (. + "Z" | fromdateiso8601); group_by(.[0]) | .[] | (map(select(.[1] < .[2] and .[3] != null)) | sort_by(.[1])) as $r | select(($r|length) >= 1) | ($r[-1]) as $L | (if ($r|length) >= 2 then $r[-2] else null end) as $P | {l: $L[0], sport: $L[6], mk: $L[7], side: $L[8], tip: $L[2], n: ($r|length), t_last: $L[1], lead_min: ((($L[2]|ep) - ($L[1]|ep)) / 60 | round), a: $L[3], b: $L[4], c: $L[5], a_prev: (if $P then $P[3] else null end), gap_min: (if $P then ((($L[1]|ep) - ($P[1]|ep)) / 60 | round) else null end), a_first: $r[0][3], span_min: ((($L[1]|ep) - ($r[0][1]|ep)) / 60 | round)}' > S/ft_micro.jsonl
```

## P5. Ask, mid, model and minimum against outcomes (report 3.1–3.3)

```
jq -s -c 'def r4: (.*10000|round/10000); def r6: (.*1000000|round/1000000); def ab: if . < 0 then (0 - .) else . end; def mn(a; b): if a < b then a else b end; def st(f): length as $n | if $n == 0 then {n: 0} else (map(.hit - f)|add/$n) as $r | (group_by(.gk) | map(map(.hit - f - $r)|add)) as $c | {n: $n, games: ($c|length), hit: (map(.hit)|add/$n|r4), p: (map(f)|add/$n|r4), gap: ($r|r4), se: ((($c|map(.*.)|add)|sqrt)/$n|r4), brier: (map((.hit - f)*(.hit - f))|add/$n|r4)} end; (map(select(.ticker != null and (.result == "yes" or .result == "no"))) | reduce .[] as $r ({}; .[$r.ticker] = $r.result)) as $R | map(select(.l != null)) | map(. + {res: $R[(.l | split(":")[0])]}) | map(select(.res != null and .a != null and .b != null and .c != null)) | map(. + {hit: (if .res == .side then 1 else 0 end), gk: (.l | split("-")[1]), day: .tip[0:10], mid: ((.a + .b)/2)}) | map(. + {pm: mn(.mid; .c), d: (.c - .mid)}) | . as $A | {n: length, src: {ask: st(.a), mid: st(.mid), cal: st(.c), min_mid_cal: st(.pm)}, floors: ([0.80, 0.85, 0.90, 0.93] | map(. as $F | {F: $F, ask: ($A|map(select(.a >= $F))|st(.a)), mid: ($A|map(select(.mid >= $F))|st(.mid)), cal: ($A|map(select(.c >= $F))|st(.c)), min: ($A|map(select(.pm >= $F))|st(.pm))})), model_over_mkt: ([0.02, 0.04, 0.07] | map(. as $T | {T: $T, vs_cal: ($A|map(select(.d > $T))|st(.c)), vs_mid: ($A|map(select(.d > $T))|st(.mid))}))}' research/forward_tracker/results.jsonl S/ft_micro.jsonl
```

Variants used in the report: the date-clustered Brier difference `cdiff` from P3 keyed on `.day`; `by_sport` as `map(select(.pm >= 0.85)) | group_by(.sport)`; the under-market side as `select(.d < (0 - $T))`; the three-block table (3.5) by adding `wk: (if .tip[0:10] < "2026-12-10" then "1" elif .tip[0:10] < "2026-12-17" then "2" else "3" end)` and grouping on it.

## P6. Spread, quote age and lead (report 4.1, 4.2)

Same join and `st` as P5, without requiring `.c`, then

```
def gb: if . <= 20 then "a_le20m" elif . <= 45 then "b_21_45m" elif . <= 75 then "c_46_75m" elif . <= 150 then "d_76_150m" elif . <= 360 then "e_151_360m" else "f_gt360m" end;
def sb: (. * 100 | round) as $s | if $s <= 1 then "a_1c" elif $s == 2 then "b_2c" elif $s <= 4 then "c_3_4c" else "d_ge5c" end;
by_gap:    map(select(.a_prev != null and .gap_min != null)) | group_by(.gap_min|gb) -> n, mean |a - a_prev|, share |move| >= 0.0199, share >= 0.0499, share (a - a_prev) <= -0.0199
by_spread: map(select(.b != null and .a >= 0.80 and .a < 0.97)) | group_by((.a - .b)|sb) -> st(.a), st((.a + .b)/2)
by_lead:   map(select(.a >= 0.80 and .a < 0.97)) | group_by(.lead_min|gb) -> st(.a)
```

## P7. Provenance outputs (report 2.1)

```
cat research/leg_provenance/2026-12-*.json | jq -s -c 'map(select(.counts != null)) | {files: length, cand: (map(.counts.candidates)|add), allowed: (map(.counts.allowed)|add), nonempty: (map(select(.counts.candidates > 0))|length), zero_allowed_nonempty: (map(select(.counts.candidates > 0 and .counts.allowed == 0))|length), by_venue: (group_by(.venue)|map({v: .[0].venue, files: length, cand: (map(.counts.candidates)|add), allowed: (map(.counts.allowed)|add), zero: (map(select(.counts.candidates > 0 and .counts.allowed == 0))|length)})), rules: (map(.counts.excluded_by_rule | to_entries[]) | group_by(.key) | map({r: .[0].key, n: (map(.value)|add)})), warn: {legs: (map((.allowlist + .exclude)[])|length), no_tip: (map((.allowlist + .exclude)[] | select((.warnings // []) | index("NO_TIP_TS")))|length), q_mtime: (map((.allowlist + .exclude)[] | select((.warnings // []) | index("QUOTE_TS_FROM_FILE_MTIME")))|length), allow_no_book: (map(.allowlist[] | select(.input_timestamps.book_line == null))|length), allow_n: (map(.allowlist[])|length), allow_cal_src_null: (map(.allowlist[] | select(.sources.cal_source == null))|length)}}'
```

## P8. Placed-ledger checks (report 3.6, 4.6)

Unique placed legs by probability source: `jq -s` over `research/loss_autopsy/legs_all.jsonl`, `select(.result == "hit" or .result == "miss") | select(.ask != null) | group_by([.ticker, .side]) | map(.[0])`, class = `market_fallback`, `live_ingame`, no model otherwise, or model; then n, dates, hit, mean ask. PROT share: `select(.player != null and .side == "yes") | group_by(.date)` counting `.market | endswith("PROT")`. Dabble slip sizes: `cat research/dabble_tracking/slips/2026-12-*.json | jq -c '{id: (.slip_id // .title), n: ((.legs // [])|length)}'`.
