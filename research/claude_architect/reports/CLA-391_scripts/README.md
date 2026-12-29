# CLA-391 scripts

All programs are inline `jq` (python3 needed approval in the parallel runner). Run from `research/claude_architect/reports/`. Each is one line; outputs are redirected with `>` (a `| tee` was refused).

## 1. Player-record rows (`p_rows.jsonl`, 7,993 rows)

```
jq -s -c 'map(. + {mid: ((.ask+.bid)/2), w: (.ask-.bid)}) | map(select(.w <= 0.0501 and .mid >= 0.80)) | group_by(.player + "|" + .side) | map(. as $g | map(. as $r | ($g | map(select(.dt < $r.dt))) as $pr | ($g | map(select(.dt <= $r.dt and .ticker != $r.ticker))) as $lk | $r + {pn: ($pr|length), pg: (if ($pr|length)>0 then ($pr|map(.hit - .mid)|add)/($pr|length) else null end), ln: ($lk|length), lg: (if ($lk|length)>0 then ($lk|map(.hit-.mid)|add)/($lk|length) else null end)})) | add | .[] | {dt, player, side, market, ticker, thr, gid, mid, ask, hit, n20, R20, NM20, pn, pg, ln, lg}' CLA-053_scripts/nba_panel_box.jsonl > CLA-391_scripts/p_rows.jsonl
```

`pn`/`pg`: walk-forward record (dates strictly before). `ln`/`lg`: leak control (same date included, own ticker excluded).

## 2. Rule scoring (`out_player_record.json`)

Clustered-SE helper used in every scoring program:

```
def r2: .*100|round/100; def cse: if length < 2 then {n: length} else (length) as $n | (map(.hit - .mid)|add/$n) as $g | (group_by(.dt) | map(map(.hit - .mid - $g)|add)) as $s | ($s|length) as $k | {n:$n, k:$k, hit: (map(.hit)|add/$n*100|r2), mid: (map(.mid)|add/$n*100|r2), gap: ($g*100|r2), se: (if $k>1 then ((($s|map(.*.)|add)|sqrt)/$n*(($k/($k-1))|sqrt)*100|r2) else null end)} end;
```

Test set: `(map(.dt)|unique) as $D | map(select(.mid >= 0.85 and .dt >= $D[4]))` (Dec 7–25). Form: `emp = R20/n20` (YES) or `1 - R20/n20` (NO), `n20 >= 10`; cold `emp - mid <= -0.10`, hot `>= +0.05`.

## 3. Blend Brier grid (`out_form_blend_brier.json`)

`p = mid + beta*(emp - mid)` clipped to [0.01, 0.995], beta in {-0.2, -0.1, 0, 0.1, 0.2, 0.3}, Brier overall and by half (split at 2026-12-16).

## 4. Wave Monte Carlo (`wave_overlap_mc.jsonl`, 42 rows; about 1 minute)

```
jq -s -c 'def prod: reduce .[] as $p (1; . * $p); group_by(.slate) | map( . as $W | ([$W[].legs[].leg] | unique) as $U | (reduce range($U|length) as $i ({}; .[$U[$i]] = $i)) as $ix | (reduce ($W[].legs[]) as $l ({}; .[$l.leg] = $l.p_leg)) as $pm | ($U|map($pm[.])) as $P | ($P|length) as $n | ($W | map({s: .stake_usd, idx: (.legs|map($ix[.leg])), q: (.legs|map(.p_leg)|prod), won: (.legs|all(.y==1))})) as $T | (reduce range(1000) as $s ({x: 20391, any: 0, w: 0, w2: 0}; ([foreach range($n) as $j (.x; (1664525 * . + 1013904223) % 4294967296; [., ((. / 4294967296) < $P[$j])])]) as $d | ($d|map(.[1])) as $h | ($T | map(select(.idx | all($h[.]))) | length) as $nw | {x: $d[-1][0], any: (.any + (if $nw > 0 then 1 else 0 end)), w: (.w + $nw), w2: (.w2 + $nw * $nw)})) as $mc | {slate: $W[0].slate, n_t: ($T|length), n_u: $n, rows: ($T|map(.idx|length)|add), stake: ($T|map(.s)|add), Ew: ($T|map(.q)|add), p_any_indep: (1 - ($T|map(1 - .q)|prod)), p_any_mc: ($mc.any/1000), Ew_mc: ($mc.w/1000), sd_w_mc: (($mc.w2/1000 - ($mc.w/1000)*($mc.w/1000))|sqrt), sd_w_indep: ($T|map(.q*(1-.q))|add|sqrt), won: ($T|map(select(.won))|length)}) | .[]' CLA-277_scripts/ticket_inputs_replay.jsonl > CLA-391_scripts/wave_overlap_mc.jsonl
```

The `foreach` form keeps the LCG O(n) per draw. Building the hit array with `.h + [...]` is quadratic and too slow.

## 5. Pairwise overlap (`wave_pair_overlap.jsonl`)

`f_i = max_j sum(ln p over legs shared with j) / sum(ln p over legs of i)`; per wave mean of `f_i`, count with `f_i >= 0.5` and `>= 0.8`. Join with step 4 output via `cat a b | jq -s 'group_by(.slate) | map(add)'`.

## 6. Reuse accuracy (`out_reuse_accuracy.json`)

Unique `slate + leg`, `nt` = tickets on that slate holding it, excluding NCAAB and `PROT_YES`, ask 0.85–0.99, clustered by slate.

## Golden values

| Quantity | Value |
|---|---|
| Test legs (mid ≥ 0.85, width ≤ 5c, Dec 7–25) | 5,006; hit 91.19%, mid 90.59%, gap +0.60 (0.47) |
| P1 hot / cold | 1,207 at +1.13 (0.82) / 888 at +0.72 (1.49) |
| P1 leak hot / cold | 1,498 at +3.25 (0.69) / 1,076 at −2.38 (1.58) |
| P2 cold / hot / neutral | 447 at +2.54 (0.85) / 1,324 at +1.15 (0.81) / 2,985 at +0.45 (0.58) |
| Brier at beta 0 / +0.1 / −0.1 | 0.07762 / 0.07763 / 0.07772 |
| Wave MC: sum P(any) indep / overlap; realised | 10.03 / 9.09; 5 waves |
| Dec 26 wave | 23 tickets, $115.91, 0.478 → 0.329 (eta 0.69) |
| Reuse: solo / nt 2–3 / nt 4+ | +0.39 (0.52) / +0.89 (0.75) / +1.11 (1.52) |

## Runner notes

- `| tee`, `time jq …` and `cd …; cat …` chains needed approval. A plain `cd <reports>; jq … > file` worked.
- `cat` of several memory files in one call worked. `sed -n` with a `!p` address chained after `cd` did not.
