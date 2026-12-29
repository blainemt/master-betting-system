# CLA-276 stage 4: scoring programs

Every table in section 6 of the report came from the single-line `jq` programs below, pasted inline (this runner refuses `jq -f`, `jq --arg`, `python3` and `duckdb`). Run from the repository root. `S` stands for `research/claude_architect/reports/CLA-276_scripts` and `R` for `research/claude_architect/reports`; type both in full where shell variables are refused.

Shared definitions (paste in front of a program that uses them):

```
def wl($k; $n; $z): if $n == 0 then 0 else ($k / $n) as $p | (($p + $z * $z / (2 * $n) - $z * ((($p * (1 - $p) / $n) + ($z * $z / (4 * $n * $n))) | sqrt)) / (1 + $z * $z / $n)) end;
def cumb: group_by(.d) | map({key: .[0].d, value: (. as $r | reduce range(80; 100) as $l ({}; .[($l | tostring)] = {n: ([$r[] | select(.ct >= $l)] | length), k: ([$r[] | select(.ct >= $l) | .y] | add // 0)}))}) | from_entries;
def lbat($cum; $ds; $l; $mode): ([$ds[] | ($cum[.][($l | tostring)] // {n: 0, k: 0})]) as $v | (($v | map(.n) | add) // 0) as $N | (($v | map(.k) | add) // 0) as $K | if $N == 0 then 0 elif $mode == "iid" then wl($K; $N; 1.2816) else (($K / $N) as $p | ($v | length) as $D | if $D < 2 then 0 else ($p - 1.2816 * ((($D / ($D - 1)) * ($v | map((.k - $p * .n) | . * .) | add)) | sqrt) / $N) end) end;
def ltt($cum; $ds; $tau; $mode): reduce range(97; 79; -1) as $l ({ok: true, lam: null}; if .ok then (lbat($cum; $ds; $l; $mode) as $lb | if $lb >= $tau then .lam = $l else .ok = false end) else . end) | .lam;
def st($C; $ds; $cats): reduce $cats[] as $c ({}; ([$ds[] | select($C[$c][.] != null)]) as $dc | .[$c] = {nd: ($dc | length), w: (if ($dc | length) >= 3 then ltt($C[$c]; $dc; 0.90; "iid") else null end), cl: (if ($dc | length) >= 3 then ltt($C[$c]; $dc; 0.90; "cl") else null end), lb: (if ($dc | length) >= 2 then lbat($C[$c]; $dc; 90; "cl") else null end), n90: ([$dc[] | $C[$c][.]["90"].n] | add // 0), k90: ([$dc[] | $C[$c][.]["90"].k] | add // 0)});
def cs(f): (map(f) | add / length) as $mu | (group_by(.d) | map((map(f) | add) - $mu * length)) as $r | {mu: $mu, se: (if ($r | length) > 1 then (((($r | length) / (($r | length) - 1)) * ($r | map(. * .) | add)) | sqrt) / length else null end)};
def topn($N): (sort_by(0 - .p)) as $s | if $N == 0 then 0 else $s[$N - 1].p as $v | ([$s[] | select(.p > $v)]) as $ab | ([$s[] | select(.p == $v)]) as $ti | ((($ab | map(.y) | add) // 0) + ($N - ($ab | length)) * (($ti | map(.y) | add) / ($ti | length))) end;
def sm: if length == 0 then {n: 0} else {n: length, k: (map(.y) | add), hit: ((map(.y) | add) / length), p: ((map(.p) | add) / length), gap: cs(.y - .p)} end;
```

`wl` is the one-sided Wilson lower bound. `lbat` is the lower bound of the legs priced at or above a cut (`"iid"` Wilson, `"cl"` date-clustered ratio estimator). `ltt` is the walk-down from 97c. `cs` is a mean with a date-clustered standard error. `topn` is the hits of the N highest-priced legs with ties shared.

## W1. Walk-forward states on the placed panel (`jq -s -c '<defs> <W1>' R/CLA-103_scripts/panel_plc.jsonl > S/wf_plc_cert.jsonl`)

```
(map(select(.a >= 0.5 and .a < 1) | . + {ct: ((.a * 100 + 0.000001) | floor), c5: (if .prot then "PROT_YES" elif (.fam | test("SPREAD|TOTAL|GAME|WIN")) then ("LINE_" + .sd) elif .sd == "yes" then "YES_PROP" else "NO_PROP" end)} | . + {cs: (if .prot then "PROT_YES" else (.sp + "|" + .c5) end)})) as $R | ($R | map(.d) | unique) as $D | ($R | group_by(.c5) | map({key: .[0].c5, value: cumb}) | from_entries) as $C5 | ($R | group_by(.cs) | map({key: .[0].cs, value: cumb}) | from_entries) as $CS | range(10; ($D | length)) as $i | $D[$i] as $td | $D[0:$i] as $ds | ($R | map(select(.d == $td))) as $te | st($C5; $ds; ($te | map(.c5) | unique)) as $m5 | st($CS; $ds; ($te | map(.cs) | unique)) as $ms | $te[] | $m5[.c5] as $x | $ms[.cs] as $z | {d, sp, fam, sd, prot, a, y, g, ct, c5, cs, nd5: $x.nd, w5: $x.w, cl5: $x.cl, lb5: $x.lb, nds: $z.nd, ws: $z.w, cls: $z.cl, lbs: $z.lb, n90s: $z.n90, k90s: $z.k90}
```

## W2. Walk-forward states on the tracked panel (`... R/CLA-186_scripts/base.jsonl > S/wf_trk_cert.jsonl`)

```
(map(select((.a - .m) <= 0.0251 and .m >= 0.5) | . + {ct: ((.m * 100 + 0.000001) | floor), cs: (.sp + "|" + (if (.fam | test("spread|total|moneyline|SPREAD|TOTAL|GAME|WIN")) then ("LINE_" + .sd) elif .sd == "yes" then "YES_PROP" else "NO_PROP" end))})) as $R | ($R | map(.d) | unique) as $D | ($R | group_by(.cs) | map({key: .[0].cs, value: cumb}) | from_entries) as $CS | range(7; ($D | length)) as $i | $D[$i] as $td | $D[0:$i] as $ds | ($R | map(select(.d == $td))) as $te | st($CS; $ds; ($te | map(.cs) | unique)) as $ms | $te[] | $ms[.cs] as $z | {d, sp, fam, sd, a, m, c, y, g, ct, cs, nds: $z.nd, ws: $z.w, cls: $z.cl, lbs: $z.lb, n90s: $z.n90, k90s: $z.k90}
```

## W3. Equal-count scoring, placed (`jq -s -c '<defs> <W3>' S/wf_plc_cert.jsonl`); report definitions A, B, C are `v0`, `v1`, `v2`

```
def ok($v): if $v == "v0" then (.nd5 >= 3 and .w5 != null and .w5 <= 90) elif $v == "v1" then (.nds >= 3 and .cls != null and .cls <= 90) elif $v == "v1b" then (.nd5 >= 3 and .cl5 != null and .cl5 <= 90) elif $v == "v2" then (.nds >= 3 and .lbs != null and .lbs >= 0.90) else (.nd5 >= 3 and .lb5 != null and .lb5 >= 0.90) end; (map(. + {p: .a})) as $A | ("v0","v1","v1b","v2","v2b") as $v | ($A | map(. + {ok: ok($v)} | . + {kp: (if .ok then (.ct >= 90) else (.ct >= 95) end), fl: ((.ok | not) and .ct >= 90 and .ct < 95)})) as $R | ($R | group_by(.d) | map((map(select(.kp)) | length) as $N | {kh: (map(select(.kp) | .y) | add // 0), eq: topn($N), n: $N})) as $pd | ($pd | map(.kh - .eq)) as $df | ($df | length) as $Dn | (($df | add) / $Dn) as $dm | {v: $v, naive: ($R | map(select(.ct >= 90)) | sm | {n, k, hit, p}), kept: ($R | map(select(.kp)) | sm), eq_hits: ($pd | map(.eq) | add), diff_legs: ($df | add), diff_se: ((($Dn / ($Dn - 1)) * ($df | map((. - $dm) * (. - $dm)) | add)) | sqrt), flagged: ($R | map(select(.fl)) | sm), unfl_9095: ($R | map(select(.ok and .ct >= 90 and .ct < 95)) | sm), fl_cls: ($R | map(select(.fl)) | group_by(.c5) | map({c: .[0].c5, n: length, k: (map(.y) | add), p: ((map(.p) | add) / length)}))}
```

For the tracked panel use `p: .m`, `ok` built from `nds`/`ws` (v0), `nds`/`cls` (v1), `nds`/`lbs` (v2), and group flagged legs by `.cs`.

## W4. Brier effect of a 2-point haircut on flagged legs (both files as arguments)

```
def okp($v): if $v == "v0" then (.nd5 >= 3 and .w5 != null and .w5 <= 90) elif $v == "v1" then (.nds >= 3 and .cls != null and .cls <= 90) else (.nds >= 3 and .lbs != null and .lbs >= 0.90) end; def okt($v): if $v == "v0" then (.nds >= 3 and .ws != null and .ws <= 90) elif $v == "v1" then (.nds >= 3 and .cls != null and .cls <= 90) else (.nds >= 3 and .lbs != null and .lbs >= 0.90) end; . as $A | ("v0","v1","v2") as $v | ("plc","trk") as $s | ($A | map(select(.ct >= 90 and ((has("m") and $s == "trk") or ((has("m") | not) and $s == "plc"))) | . + {p: (if $s == "trk" then .m else .a end)} | . + {fl: (((if $s == "trk" then okt($v) else okp($v) end) | not) and .ct < 95)} | . + {q: (if .fl then (.p - 0.02) else .p end)})) | {v: $v, s: $s, n: length, nfl: (map(select(.fl)) | length), brier_p: (map((.p - .y) * (.p - .y)) | add / length), brier_q: (map((.q - .y) * (.q - .y)) | add / length), d: cs(((.q - .y) * (.q - .y)) - ((.p - .y) * (.p - .y)))}
```

## W5. Protected-floor table and walk-forward haircut (`jq -s -c '<cs> <W5>' S/ledger.jsonl`)

Band table: `map(select(.src == "plc" and .ct >= 85 and .c5 == "PROT_YES"))`, bands 85-89, 90-94, 95, 96+, each with `n`, hits, mean `.p` and `cs(.y - .p)`. Comparison classes use the same dates as the `PROT_YES` legs.

```
(map(select(.src == "plc" and .c5 == "PROT_YES" and .ct >= 90 and .ct < 95))) as $R | ($R | map(.d) | unique) as $D | [$D[] as $td | ($R | map(select(.d < $td))) as $E | (if ($E | length) >= 30 then (($E | map(.p - .y) | add) / ($E | length)) else null end) as $h | $R[] | select(.d == $td) | . + {h: $h, q: (if $h == null then .p else (.p - $h) end), q6: (.p - 0.06)}] | map(select(.h != null)) | {n: length, k: (map(.y) | add), brier_ask: (map((.p - .y) * (.p - .y)) | add / length), brier_q: (map((.q - .y) * (.q - .y)) | add / length), brier_q6: (map((.q6 - .y) * (.q6 - .y)) | add / length), d_q: cs(((.q - .y) * (.q - .y)) - ((.p - .y) * (.p - .y))), d_q6: cs(((.q6 - .y) * (.q6 - .y)) - ((.p - .y) * (.p - .y))), gap_ask: cs(.y - .p), gap_q: cs(.y - .q)}
```

## W6. Sixteen-leg slates (`jq -s -c '<W6>' S/wf_trk_cert.jsonl`)

```
def ok1: (.nds >= 3 and .cls != null and .cls <= 90); def pick16: group_by(.g) | map(sort_by([(0 - .m), .a]) | .[0]) | sort_by([(0 - .m), .g]) | .[0:16]; group_by(.d) | map(select((map(.g) | unique | length) >= 16)) | map(. as $day | {d: .[0].d, base: ($day | pick16 | {k: (map(.y) | add)}), alt: ($day | map(select(ok1 or .ct < 90 or .ct >= 95)) | pick16 | {k: (map(.y) | add)})}) | {days: length, base_k: (map(.base.k) | add), alt_k: (map(.alt.k) | add)}
```

## W7. Ticket-level Kelly check (`jq -s -c '<W7>' R/CLA-274_scripts/replay_tickets_dec.jsonl`)

```
map(select(.venue == "kalshi" and .multiple_used != null and .prod_ask != null and .n_priced == .n_legs)) | {n: length, wins: (map(select(.won)) | length), exp_ask: (map(.prod_ask) | add), exp_anchor: (map(.p_win_anchor) | add), kpos_ask: (map(select((.prod_ask * .multiple_used) > 1)) | length), kpos_anchor: (map(select((.p_win_anchor * .multiple_used) > 1)) | length), kpos_ask_stake1000: (map(select((.prod_ask * .multiple_used) > 1) | ((.prod_ask * .multiple_used - 1) / (.multiple_used - 1)) * 1000) | add // 0), stake: (map(.stake_usd) | add), paid: (map(select(.won) | .payout_usd) | add // 0), mean_ln_eff: (map((.prod_ask * .multiple_used) | log) | add / length)}
```

## W8. Forward day and today

Dec 26 (`S/shadow_legs_2026-12-26_graded.jsonl`): flagged and unflagged legs per definition are `select(.flag_uncertified_sub95)`, `select(.flag_v0)`, `select(.flag_v2)`; kept legs are `select(.score_c >= (if <ok> then 90 else 95 end))`; equal count uses `topn` with `.ask` as the price. Dec 27 (`S/shadow_legs_2026-12-27.jsonl`): group by `.leg_class`; predicted hits are the sum of `.p_ref`.
