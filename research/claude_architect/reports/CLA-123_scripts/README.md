# CLA-123 scripts and extracts

Written 2026-12-26 (PT) by Claude Architect, Worker 7. Read-only on `data/`, `research/forward_tracker/`,
`research/loss_autopsy/` and other reports' extracts; writes only into this folder. No SQLite, no network.
Python and DuckDB are refused in this runner, so every number in the report comes from the single-line `jq`
programs below, run by hand from the repo root. `weakest_leg_proto.py` was written and **never executed**.

`R` below stands for `research/claude_architect/reports` and `OUT` for `R/CLA-123_scripts` (shell variables are
refused by the runner; substitute the literal paths).

## Files

| File | Rows | What it is |
|---|---|---|
| `wl_panel.jsonl` | 25,712 | One row per graded Kalshi leg, Dec 3–25 2026 (NBA props 11,914; NCAAB lines 11,919; NHL points 1,879). Fields below |
| `wf_nba.jsonl` | 9,648 + 6 | Out-of-fold predictions of the 13-feature logistic for NBA (`pw`), plus one row per fold with `fold`, `ntr`, `w` (weights) |
| `wf_other.jsonl` | 9,511 + 12 | The same for NCAAB (7 folds) and NHL (5 folds), 7 features |
| `weakest_leg_proto.py` | – | Prototype of `score_leg`, `admissible`, `propose_swaps`. Never executed |

### `wl_panel.jsonl` fields

`s` sport, `m` market, `tk` ticker, `sd` side, `g` ESPN game id, `d` slate date (PT date of the tip), `e` event code,
`team`, `thr` threshold, `hit` (1/0).
Quotes: `lm`, `la` last pregame mid and ask; `fm` first mid; `pm` previous mid; `fa`/`fb` ask and bid of the latest tracker row
before tip; `n` number of quotes; `lead` minutes from last quote to tip; `span` minutes first to last quote; `pgap` minutes
previous to last quote.
Model: `c1`, `c0` production calibrated probability at last and first quote (NBA: anchored within 7 points of the mid);
`mp` raw model probability at the last quote; `mgage` minutes from model generation to that quote.
Injury (NBA only, and only when `cov` is true): `inj` tracker's own-player label; `ownh` ESPN class of the own player at
the snapshot (`NL`, `DTD`, `OUT`, null when he is not in the 15-minute table); `owngap` games missed immediately before;
`ownb10` prior-10 minutes; `dtd_tm`, `out_tm` teammates with prior-10 minutes of 20+ listed Day-To-Day / Out;
`dtd_op`, `out_op` the same for the opponent; `ntm` rows found for the team.
The snapshot horizon is the smallest of 360/180/90/60/30 minutes before tip that is at least `lead`; legs with
`lead > 360` have `cov` false.

## Programs

**P1 panel** (input order matters: quotes and status rows first, legs last)

```
cat R/CLA-114_scripts/ft.jsonl R/CLA-114_scripts/avail_h.jsonl R/CLA-090_scripts/legs_fl.jsonl | jq -n -c 'def ep: (.[0:19] + "Z" | fromdateiso8601) + 28800; def nrm: ascii_downcase | gsub("[^a-z]"; ""); foreach inputs as $r ({F: {}, A: {}}; if ($r | has("pmn")) then (if $r.t < $r.tip then (($r.tk + ":" + $r.sd) as $k | if ((.F[$k].t // 0) < $r.t) then .F[$k] = $r else . end) else . end) elif ($r | has("b10")) then .A[$r.g] += [$r] else . end; if ($r | has("fm")) then (. as $D | $r as $l | ($D.F[$l.tk + ":" + $l.sd]) as $f | ((($l.tip | ep) - ($l.lt | ep)) / 60) as $lead | ([360,180,90,60,30] | to_entries | map(select(.value >= $lead)) | .[-1].key) as $j | ($D.A[$l.gid] // []) as $A | (if $f then ($f.pl | nrm) else "" end) as $own | (if ($j != null and $f != null and ($A | length) > 0) then {cov: ($A[0].h[$j] != null), ownh: ($A | map(select((.nm | nrm) == $own)) | .[0].h[$j]), owngap: ($A | map(select((.nm | nrm) == $own)) | .[0].gap), ownb10: ($A | map(select((.nm | nrm) == $own)) | .[0].b10), dtd_tm: ($A | map(select(.b10 >= 20 and (.nm | nrm) != $own and .t == $f.tm and .h[$j] == "DTD")) | length), out_tm: ($A | map(select(.b10 >= 20 and (.nm | nrm) != $own and .t == $f.tm and .h[$j] == "OUT")) | length), dtd_op: ($A | map(select(.b10 >= 20 and .t != $f.tm and .h[$j] == "DTD")) | length), out_op: ($A | map(select(.b10 >= 20 and .t != $f.tm and .h[$j] == "OUT")) | length), ntm: ($A | map(select(.t == $f.tm)) | length)} else {cov: false} end) as $I | {s: $l.s, m: $l.m, tk: $l.tk, sd: $l.sd, g: $l.gid, d: $l.tip[0:10], e: $l.e, team: $l.team, thr: $l.thr, hit: $l.hit, lm: $l.lm, la: $l.la, fm: $l.fm, pm: $l.pm, c1: $l.c1, c0: $l.c0, n: $l.n, lead: ($lead | round), span: (((($l.lt | ep) - ($l.ft | ep)) / 60) | round), pgap: (((($l.lt | ep) - ($l.pt | ep)) / 60) | round), pl: ($f.pl // null), tm: ($f.tm // null), inj: ($f.inj // null), pmn: ($f.pmn // null), mp: ($f.mp // null), mgage: (if ($f != null and $f.mg != null) then ((($f.t - $f.mg) / 60) | round) else null end), fb: ($f.b // null), fa: ($f.a // null)} + $I) else empty end)' > OUT/wl_panel.jsonl
```

**P2 walk-forward logistic, NBA** (five Newton steps, ridge 1 on all terms but intercept and mid; first five dates train
only; test blocks of two dates)

```
jq -s -c 'def lg: (if . < 0.02 then 0.02 elif . > 0.98 then 0.98 else . end) | (. / (1 - .)) | log; def sig: 1 / (1 + ((0 - .) | exp)); def clip($a; $b): if . < $a then $a elif . > $b then $b else . end; def dot($a; $b): reduce range(0; $a | length) as $i (0; . + $a[$i] * $b[$i]); def solve($A; $b): ($b | length) as $n | reduce range(0; $n) as $i ([$A, $b]; .[0] as $M | .[1] as $v | $M[$i][$i] as $piv | ($M[$i] | map(. / $piv)) as $row | ($v[$i] / $piv) as $vi | [[range(0; $n) as $r | if $r == $i then $row else ($M[$r][$i]) as $f | [range(0; $n) as $c | $M[$r][$c] - $f * $row[$c]] end], [range(0; $n) as $r | if $r == $i then $vi else $v[$r] - $M[$r][$i] * $vi end]]) | .[1]; def fit($R; $lam; $it): ($R[0].x | length) as $p | reduce range(0; $it) as $z ([0, 1] + [range(2; $p) | 0]; . as $w | (reduce $R[] as $r ({g: [range(0; $p) | 0], H: [range(0; $p * $p) | 0]}; $r.x as $x | (dot($w; $x) | sig) as $pr | ($pr * (1 - $pr)) as $v | ($r.hit - $pr) as $e | .g = [range(0; $p) as $a | .g[$a] + $e * $x[$a]] | .H = [range(0; $p * $p) as $k | .H[$k] + $v * $x[($k / $p | floor)] * $x[$k % $p]])) as $S | ([range(0; $p) as $a | $S.g[$a] - (if $a < 2 then 0 else $lam * $w[$a] end)]) as $g | ([range(0; $p) as $a | [range(0; $p) as $b | $S.H[$a * $p + $b] + (if $a == $b and $a >= 2 then $lam else 0 end)]]) as $H | solve($H; $g) as $dl | [range(0; $p) as $a | $w[$a] + $dl[$a]]); def feat: (if .sd == "yes" then 1 else 0 end) as $y | (.lm | lg) as $L | (if .mp != null then (((.mp | lg) - $L) | clip(0 - 1.5; 1.5)) else 0 end) as $G | (((.la - .lm) * 200) | clip(0; 8)) as $SP | (if .n >= 2 then ((.lm - .fm) * 10 | clip(0 - 1; 1)) else 0 end) as $ST | (if .lead >= 360 then 1 else 0 end) as $stale | (if (.inj != null and .inj != "Not listed") then 1 else 0 end) as $own | (if (.cov == true and .dtd_tm > 0) then 1 else 0 end) as $dt | (if (.cov == true and .out_tm >= 2) then 1 else 0 end) as $o2 | (if (.cov == true and .ownh == null) then 1 else 0 end) as $low | [1, $L, $y, $G, ($SP / 10), $ST, $stale, $own, ($dt * $y), ($dt * (1 - $y)), ($o2 * (1 - $y)), ($o2 * $y), ($low * $y)]; (map(select(.s == "nba") | . + {x: feat})) as $R | ($R | map(.d) | unique) as $D | range(5; $D | length; 2) as $i | $D[$i] as $d0 | $D[$i:$i + 2] as $te | ($R | map(select(.d < $d0))) as $tr | fit($tr; 1; 5) as $w | ({fold: $d0, ntr: ($tr | length), w: ($w | map(. * 1000 | round / 1000))}, ($R[] | select(.d as $d | $te | index($d)) | {tk, sd, d, g, s, m, hit, lm, la, c1, mp, lead, n, pw: (dot($w; .x) | sig)}))' OUT/wl_panel.jsonl > OUT/wf_nba.jsonl
```

The NCAAB and NHL fit is the same program with `feat` cut to the first seven terms (the model term uses `c1` for NCAAB
and `mp` for NHL) and an outer `("ncaab", "nhl") as $sp`.

**P3 frozen flags, holdout score and same-rung swap** (flags and adjustments fixed from Dec 3–12; rows after Dec 12 scored)

```
jq -s -c 'def r4: if . == null then null else (. * 10000 | round / 10000) end; def cl(f): (map(.d) | unique | length) as $D | length as $n | ((map(f) | add) / $n) as $mu | {mean: ($mu | r4), se: (if $D > 1 then ((((group_by(.d) | map((map(f - $mu) | add) | . * .) | add) * $D / ($D - 1) | sqrt) / $n) | r4) else null end)}; def wk: ((.mp != null and (.mp - .lm) <= (0 - 0.10)) or (.sd == "yes" and .cov == true and .ownh == null)); def st: ((wk | not) and ((.sd == "no" and .mp != null and (.mp - .lm) >= 0.10) or (.sd == "no" and .cov == true and .out_tm >= 2))); map(select(.s == "nba" and .d > "2026-12-12") | . + {w: wk, t: st} | . + {pr: ((.lm + (if .t then 0.03 else 0 end) - (if .w then 0.025 else 0 end)) | if . > 0.99 then 0.99 elif . < 0.01 then 0.01 else . end)}) | . as $H | {n: length, brier_mid: ((map((.hit - .lm) | . * .) | add) / length | r4), brier_rule: ((map((.hit - .pr) | . * .) | add) / length | r4), rule_minus_mid: cl(((.hit - .pr) | . * .) - ((.hit - .lm) | . * .)), swap: ((group_by(.d) | map(. as $Q | ($Q | map(select(.w))) as $W | reduce $W[] as $w ({u: {}, out: []}; . as $s2 | ($Q | map(select(.g != $w.g and .la <= ($w.la + 0.0001) and .la >= ($w.la - 0.0201)))) as $C0 | ($C0 | map(select(.t))) as $CS | ($CS | map(select($s2.u[.tk + .sd] | not))) as $C1 | if ($C1 | length) == 0 then . else (($C1 | max_by(.la)) as $r | .u[$r.tk + $r.sd] = true | .out += [{d: $w.d, ho: $w.hit, ao: $w.la, hi: $r.hit, ai: $r.la, hs: (($CS | map(.hit) | add) / ($CS | length)), hc: (($C0 | map(.hit) | add) / ($C0 | length))}]) end) | .out) | add) as $O | {swaps: ($O | length), hit_out: ($O | cl(.ho)), hit_in: ($O | cl(.hi)), hit_ctrl: ($O | cl(.hc)), ask_out: ($O | cl(.ao) | .mean), ask_in: ($O | cl(.ai) | .mean), in_minus_out: ($O | cl(.hi - .ho)), in_minus_ctrl: ($O | cl(.hi - .hc))})}' OUT/wl_panel.jsonl
```

Golden values: `brier_mid` 0.1301, `brier_rule` 0.1298, `rule_minus_mid` −0.0003 (SE 0.0001); 361 swaps, `hit_out` 0.7839,
`hit_in` 0.8809, `hit_ctrl` 0.8198, `in_minus_ctrl` 0.0611 (SE 0.0139).

## Other passes (same files; filters as stated in the report)

| Report section | Input | Pass |
|---|---|---|
| 2 | `wl_panel.jsonl` | Each leg emits one record per signal bucket; `hit - lm` averaged per bucket with a date-clustered error |
| 3 | `wl_panel.jsonl` | Legs with `n >= 2 and span >= 60`, grouped by `lm - fm`; residuals to `fm`, `c0`, `lm` |
| 4.1 | `wf_nba.jsonl`, `wf_other.jsonl` | Brier, log loss (clip 0.01–0.99), tie-aware AUC, paired Brier difference by date, calibration bins of `pw`, buckets of `pw - lm` |
| 4.3 | `wl_panel.jsonl` | Period split at Dec 12 and Dec 19; teammates-out NO cell re-clustered by date, game, team, player |
| 4.4, 6.4 (c) | `wf_*.jsonl` + `research/loss_autopsy/legs_all.jsonl` | Join on ticker (after `sub("PROT-"; "-")`) and side; tickets with 5+ matched legs; within-ticket concordance; lowest-k swap with a once-per-slate replacement |
| 4.5 | `R/CLA-113_scripts/games_ncaab.jsonl` + `wl_panel.jsonl` | Moneyline legs joined by game id; home if the event code ends with the ticker suffix |
| 4.6 | `R/CLA-111_scripts/wf_slips.jsonl` | Slips with 16 graded, scored legs; tiers; within-slip concordance of `p` and of `pl // pm // p` |
| 4.7 | `wl_panel.jsonl` + `legs_all.jsonl` | Unique placed NBA legs by ticker and side; protected flag from `PROT-` in the ticker |
| 6.4 (b) | `wf_*.jsonl` | Lowest tenth of `pw - la` per date; candidates in another game with ask from 2c below to equal; three selectors |

## Traps met in this run

- The tracker has no `*PROT` tickers; a protected leg matches its standard sibling after `sub("PROT-"; "-")`.
- `wf_*.jsonl` mixes fold-weight rows and prediction rows; select on `.pw != null` or `.fold != null`.
- The placed-leg bucket "model near the mid" in report 4.7 runs from 5 points below to 3 above, not ±3.
- The Dec 3–12 screen also admitted "spread of 5c or more" as a strong cell; it reversed on the holdout and was left out.
  The holdout is therefore not fully clean.
