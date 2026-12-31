# CLA-941 scripts: walk-forward pass 4 on GB-145 §3 (live RFQ multiplier experiments)

Claude Architect Worker 2, 2026-12-30, 6:09–6:30 AM PT. Research only. Every number in the report comes from the single-line inline `jq` programs below (the runner refuses `python3` and `jq -f`). `rfq_price_check_shadow.py` was written but not executed. No SQLite database, `-wal`/`-shm` file, parquet or protected app was opened; no network call, quote request, order, production edit, daemon action or git state change.

Outcomes: leg results are used only where the ticker date token is `26DEC26` or earlier. Dec 27–29 fills: stake, payout, asks and phase labels only.

## Files

| File | Rows | What it is |
|---|---:|---|
| `t941_a.jsonl` | 254 | Graded tickets Dec 1–26 from `CLA-740_scripts/tk740.jsonl` joined to in-play counts in `CLA-772_scripts/tkj772.jsonl`: `lnr` (ln keep), `lnP` (ln posted), `ng` games, `maxg`, `nsg`, `n99`, `nlive`, `legs[]` |
| `t941_b.jsonl` | 171 | Fills Dec 23–29 from `CLA-884_scripts/fl.jsonl` (stake at least $0.50, payout present), same structure fields, no outcomes |
| `u941.jsonl` | 343 | Unified ticket panel: A rows before Dec 23 with asks, all B rows; `pC`, `pF`, `pG`, `pH` (expanding, fitted on earlier dates), `pFz`, `pGz`, `pHz` (frozen on Dec 26), `pB` (same-game constant), coefficient arrays `zF`, `zG`, `zH`; `aid` links a B row to its graded A ticket |
| `l941.jsonl` | 4,420 | Unique placed leg per slate: ask `a`, outcome `y`, series, side, sport, game, `nt` tickets, mean residuals `eF`, `eG`, `eC`, raw `eA`, mean `lnP`, `live` |
| `shadow_rfq_price_check_d27_29.jsonl` | 97 | Shadow rows, schema `cla941.rfq_price_check.v1`, outcome null |
| `rfq_price_check_shadow.py` | — | Prototype gate with `_self_test` (unexecuted) |
| `multiple_testing_ledger.jsonl` | 8 | Looks taken |

## Traps met

- `tk740.jsonl` lists graded legs only. On Dec 23–26, 17 of 58 tickets matched to `fl.jsonl` lacked 1–2 legs, so their ask product (and keep ratio) is overstated by up to 0.23 in logs. Use the fill row's full leg list where one exists.
- 12 `tk740` tickets have null asks; their ask product is 1 and their `ln keep` is +2 to +6. Filter `lnP > 0.3`.
- 10 `tk740` rows have a null fill multiple; `fl.jsonl` has rows with null payout and 8 top-ups under $0.50.
- A join key of slate date plus `round(fill multiple × 10)` matched 58 tickets across the two sources with identical ask products wherever the leg counts agreed.
- Model F predicts a keep above 1 under 25x posted and cannot follow the fill ceiling near 1,000x; use it for 25–2,000x only.
- The frozen model is fitted on tickets that include in-play ones, so it is biased +0.25 on unseen pregame fills in range.

## Stage programs (run with absolute paths, one line each)

**t941_a** — `cat CLA-772_scripts/tkj772.jsonl CLA-740_scripts/tk740.jsonl | jq -c -n '<body>' > t941_a.jsonl`

```
reduce inputs as $r ({nl:{}, out:[]}; if ($r|has("legs")) then .out += [$r] else .nl[$r.c] = $r.nlive end) | . as $S | $S.out[] | select(.fm != null and .ap != null and .fm > 0) | . as $t | ($t.legs | map(. + {g: (.l|split("-")[1]), ser: (.l|split("-")[0])})) as $L | ($L | group_by(.g) | map(length)) as $gc | {src:"tk740", d:$t.d, id:$t.c, n:$t.n, st:$t.st, fm:$t.fm, ap:$t.ap, lnr:(($t.fm * $t.ap)|log), lnP:(0 - ($t.ap|log)), ng:($gc|length), maxg:($gc|max), nsg:(($gc|map(select(. > 1))|add) // 0), n99:($L|map(select(.a >= 0.985))|length), nlive:($S.nl[$t.c]), nmiss:$t.nmiss, legs:($L|map({l, a, y, sp:.s, side, ser, g, mp, cal}))}
```

**t941_b** — `jq -c '<body>' CLA-884_scripts/fl.jsonl > t941_b.jsonl`

```
select(.stake != null and .payout != null and .stake >= 0.5) | . as $t | (.legs | map(. + {g: (.t|split("-")[1]), ser: (.t|split("-")[0])})) as $L | ($L|map(select(.a == null))|length) as $an | ($L|map(select(.a != null))) as $LA | select(($LA|length) > 0) | ($L|group_by(.g)|map(length)) as $gc | ($LA|map(.a|log)|add) as $la | {src:"fl884", d:.sd, id:.tag, n:($L|length), anull:$an, st:.stake, fm:(.payout/.stake), ap:($la|exp), lnr:(((.payout/.stake)|log) + $la), lnP:(0 - $la), ng:($gc|length), maxg:($gc|max), nsg:(($gc|map(select(. > 1))|add) // 0), n99:($LA|map(select(.a >= 0.985))|length), nlive:($L|map(select(.ph == "live"))|length), nph:($L|map(select(.ph != null))|length), tm:.tm, placer:.placer, tse:.tse, nprot:($L|map(select((.ser|endswith("PROT")) and .s == "yes"))|length), nno:($L|map(select((.ser|test("TOTAL|SPREAD|GAME")|not) and .s == "no"))|length), nline:($L|map(select(.ser|test("TOTAL|SPREAD|GAME")))|length), nncaab:($L|map(select(.ser|test("NCAAMB")))|length)}
```

**u941** — `cat t941_a.jsonl t941_b.jsonl | jq -c -n '<body>' > u941.jsonl`

```
def gj($M): ($M|length) as $n | reduce range(0; $n) as $i ($M; . as $m | ([range($i; $n)] | max_by(($m[.][$i]) | fabs)) as $p | (.[$i]) as $ri | .[$i] = .[$p] | .[$p] = $ri | (.[$i][$i]) as $piv | .[$i] |= map(. / $piv) | . as $m2 | reduce range(0; $n) as $k (.; if $k != $i then ($m2[$k][$i]) as $f | .[$k] = [range(0; $n + 1) as $j | $m2[$k][$j] - $f * $m2[$i][$j]] else . end)) | map(.[$n]); def ols($X; $y): ($X[0]|length) as $p | [range(0;$p) as $j | [range(0;$p) as $k | (reduce range(0; $X|length) as $i (0; . + $X[$i][$j] * $X[$i][$k]))] + [reduce range(0; $X|length) as $i (0; . + $X[$i][$j] * $y[$i])]] | gj(.); def xf: [1, .lnP, (.n|log)]; def xg: [1, .lnP, (.n|log), (.maxg|log)]; def xh: [1, .lnP, (.n|log), (.maxg|log), (.nlive / .n)]; def dot($b; $x): reduce range(0; $b|length) as $i (0; . + $b[$i] * $x[$i]); [inputs] as $R | ($R|map(select(.src == "tk740" and .lnP > 0.3))) as $A | ($R|map(select(.src == "fl884"))) as $B | (reduce $A[] as $a ({}; .[($a.d + "|" + (($a.fm * 10 | round) | tostring))] = {id: $a.id, nlive: $a.nlive})) as $AK | ([$A[] | select(.d < "2026-12-23") | {d, key: .id, aid: .id, n, lnP, lnr, ng, maxg, nsg, n99, nlive, src}] + [$B[] | . as $b | ($AK[($b.d + "|" + (($b.fm * 10 | round) | tostring))]) as $m | {d, key: .id, aid: ($m.id // null), n, lnP, lnr, ng, maxg, nsg, n99, nlive: (if $b.d < "2026-12-27" and $m != null then $m.nlive else $b.nlive end), src, tm, nprot, nno, nline, nncaab}]) as $U | ($U | map(.d) | unique) as $D | ($U | map(select(.d < "2026-12-27" and 12 > .lnP))) as $Z | ols($Z|map(xf); $Z|map(.lnr)) as $zf | ols($Z|map(xg); $Z|map(.lnr)) as $zg | ols($Z|map(xh); $Z|map(.lnr)) as $zh | [ $D[] as $d | ($U | map(select(.d < $d and 12 > .lnP))) as $T | (if ($T|length) > 19 then {f: ols($T|map(xf); $T|map(.lnr)), g: ols($T|map(xg); $T|map(.lnr)), h: (if ($T|map(select(.nlive > 0))|length) > 4 then ols($T|map(xh); $T|map(.lnr)) else null end), c: (($T|map(.lnr)|add) / ($T|length))} else null end) as $m | $U[] | select(.d == $d) | . + {ntr: ($T|length), pC: (if $m then $m.c else null end), pF: (if $m then dot($m.f; xf) else null end), pG: (if $m then dot($m.g; xg) else null end), pH: (if $m then (if $m.h then dot($m.h; xh) else dot($m.g; xg) end) else null end), pB: ((.n - .ng) * (0.94|log)), pFz: dot($zf; xf), pGz: dot($zg; xg), pHz: dot($zh; xh), cF: (if $m then $m.f else null end), zF: $zf, zG: $zg, zH: $zh} ] | .[]
```

**l941** — `cat u941.jsonl t941_a.jsonl | jq -c -n '<body>' > l941.jsonl`

```
reduce inputs as $r ({e:{}, A:[]}; if ($r|has("legs")) then .A += [$r] else (if $r.aid != null and $r.pF != null and $r.d < "2026-12-27" then .e[$r.aid] = {eF: ($r.lnr - $r.pF), eG: ($r.lnr - $r.pG), eC: ($r.lnr - $r.pC), eA: $r.lnr, lnP: $r.lnP, n: $r.n, maxg: $r.maxg, nlive: $r.nlive} else . end) end) | . as $S | [$S.A[] | . as $t | ($S.e[$t.id]) as $e | select($e != null) | $t.legs[] | select((.g | test("^26DEC(2[7-9]|3[01])|^27")) | not) | {d: $t.d, l, a, y, ser, side, sp, g, eF: $e.eF, eG: $e.eG, eC: $e.eC, eA: $e.eA, lnP: $e.lnP, tn: $e.n, tl: $e.nlive}] | group_by([.d, .l]) | map(.[0] as $f | {d: $f.d, l: $f.l, a: ((map(.a)|add)/length), y: $f.y, ser: $f.ser, side: $f.side, sp: $f.sp, g: $f.g, nt: length, eF: ((map(.eF)|add)/length), eG: ((map(.eG)|add)/length), eC: ((map(.eC)|add)/length), eA: ((map(.eA)|add)/length), eFmin: (map(.eF)|min), eFmax: (map(.eF)|max), lnP: ((map(.lnP)|add)/length), live: ((map(.tl)|add) > 0)}) | .[]
```

## Analysis passes (all `jq -s -c '<defs> …' l941.jsonl` or `u941.jsonl`)

Shared definitions:

```
def cls: if (.ser|endswith("PROT")) and .side == "yes" then "PROT_YES" elif (.ser|test("TOTAL|SPREAD")) then "TAIL_LINE" elif (.ser|test("GAME")) then "ML" elif .side == "no" then "NO_CEIL" else "YES_PROP" end;
def bk: if (0 - 0.25) > .eF then "1LO" elif .eF > 0.25 then "3HI" else "2MID" end;
def cell: length as $n | ((map(.y - .a)|add) / $n) as $m | ((group_by(.d) | map((map(.y - .a - $m)|add) | . * .) | add | sqrt) / $n) as $se | [$n, slates, mean ask, hit, $m, $se];
def slope: length as $n | ((map(.e)|add) / $n) as $me | ((map(.r)|add) / $n) as $mr | (map((.e - $me) * (.e - $me))|add) as $sxx | ((map((.e - $me) * (.r - $mr))|add) / $sxx) as $b | ((group_by(.d) | map((map((.e - $me) * ((.r - $mr) - $b * (.e - $me)))|add) | . * .) | add | sqrt) / $sxx) as $se | [$n, slates, $b, $se, $b / $se];
def wd: group_by(.d) | map(((map(.e)|add) / length) as $me | ((map(.r)|add) / length) as $mr | map(. + {e: (.e - $me), r: (.r - $mr)})) | add;
```

| Pass | Report section | What it does |
|---|---|---|
| P1 | §3.2 | On `u941` (`12 > .lnP`): bias, RMSE, median absolute error of `.lnr − p` for `0`, `pB`, `pC`, `pF`, `pG`, `pH`, `pFz`, `pGz`, `pHz`; cells: Dec 3–26 with `pF != null`, each of Dec 27/28/29, unseen all / `nlive == 0` / `nlive > 0` |
| P2 | §3.3, §3.4 | Unseen fills grouped by `lnP` cut-offs 3.22 / 5.7 / 7.6, by `maxg` (1, 2–3, 4+), by `n99 > 0`; geometric keep `exp(mean lnr)`, quartiles |
| P3 | §4.1 | `l941`: `cell` for 10 leg sets × `bk` |
| P4 | §4.2 | `slope` and `wd | slope` with `e = .eF`, `r = .y − .a` for 14 leg sets |
| P5 | §4.3 | Slate × bucket tables for `PROT_YES` and `TAIL_LINE`; sport split of the HI line cell; slopes without Dec 21, without Dec 8 and 17; `e = .eG` and `e = .eA` |
| P6 | §4.4 | Walk-forward Brier. For each slate from the fourth on: sums of `y − a` over earlier slates keyed by bucket, class, class × bucket; offset `sum / (n + 200)`; forecast clipped to [0.02, 0.995]; differences with slate-clustered SE |
| P7 | §4.5 | `cat u941 t941_a`: per ticket `exp = Σ(1 − a)`, `act = Σ(1 − y)`, by `bk`, pregame, rung |
| P8 | §5 | `cell` by rung depth (`lnP` cut-offs 4.6 / 6.9); `wd | slope` with `e = .lnP`, `e = .nt`, and `e = .eF` inside `6 > .lnP` / `.lnP >= 6` |
| P9 | §8.1 | Quantiles of `.lnr − .pF` on Dec 3–26; flags on unseen fills under the prototype rule (cut-offs `lnP` 3.2189, 5.7038, 7.6009; short floor `lnr < −0.28768`; `−0.621`, `+0.558`) |

Check values: walk-forward F RMSE 0.550 (224 tickets); unseen frozen F RMSE 0.721 (97); all-legs pooled slope −0.001 (SE 0.009, 4,420 legs); 90c+ class×bucket minus class +0.00011 (SE 0.00008, 1,736 legs); ticket miss ratios 1.150 / 1.177 / 1.167; frozen F coefficients 0.5629162, −0.2632843, 0.0597052.
