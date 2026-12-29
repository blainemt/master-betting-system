# CLA-716 scripts: leg-selection rules from the 2026-12-26 discovery "Findings" (pass 2)

Every number in the report came from single-line inline `jq` programs (this runner asks for approval before `python3`). No database was opened. All graded inputs end on or before 2026-12-26; the Dec 28 04:31 PT pool is prices only (no results). `S` below = `/workspace/master-betting/research/claude_architect/reports/CLA-716_scripts`, `R` = `/workspace/master-betting/research/claude_architect/reports` (type them in full; shell variables are refused).

## Inputs (all earlier briefs' extracts)

| File | Rows | Used for |
|---|---:|---|
| `R/CLA-175_scripts/tl.jsonl` | 18,202 ticket-leg rows to Dec 26 (561 tickets) | N1, N1b, N4, N5 |
| `R/CLA-699_scripts/legs.jsonl` | 20,042 tracked test legs Dec 8–26 with 10 walk-forward candidate probabilities | N2 |
| `R/CLA-055_scripts/legs_graded.jsonl` | 704 Dabble slip legs (Oct 21–Dec 11) | N3 |
| `R/CLA-699_scripts/shadow_2026-12-28.jsonl` | 171 pool legs, Dec 28 04:31 PT | N6 worked examples |

## Outputs

| File | What |
|---|---|
| `n1_weighting.json` | 25 cls×ask-band cells: hit − ask under unique-leg, ticket-row and stake-dollar weights, date-clustered SE |
| `n2_topk.jsonl` | Per pool × date × K × sort key: top-K legs (one per game), hits, mid and ask sums, all-hit flag |
| `n4_class_band_split.json` | cls × band × period (TRAIN < Dec 14, TEST Dec 14–26): n, dates, ask, hit, Wilson 95% one-sided lower bound, non-NCAAB n and hit |
| `n5_tickets.jsonl` | 245 fully priced December tickets: misses, expected misses and P(0), P(1) miss at the ask (`A`) and at the trailing class×band shift (`C`), PROT<96 / NCAAB / <85c leg counts |

## Programs

N1 (weighting, F2):
```
jq -s -c 'def band: if . >= 0.96 then "96+" elif . >= 0.93 then "93-96" elif . >= 0.90 then "90-93" elif . >= 0.85 then "85-90" else "<85" end; def wm($R; w): ($R|map(w)|add) as $W | (($R|map(w*(.y - .a))|add)/$W) as $mu | ($R|group_by(.d)) as $G | ($G|length) as $D | ($G|map(map(w*((.y - .a) - $mu))|add)|map(.*.)|add) as $ss | {mu: ($mu*10000|round/100), se: (if $D > 1 then (((($D/($D-1))*$ss)|sqrt)/$W*10000|round/100) else null end)}; map(select(.d <= "2026-12-26" and .a != null and .a > 0 and .a < 1 and .y != null)) | map(. + {b: (.a|band), u: (.m + "|" + .s)}) | group_by(.cls + "|" + .b) | map(. as $R | ($R|group_by(.u)|map(.[0])) as $U | ($R|group_by(.u)|map(length)) as $reuse | {k: ($R[0].cls + "|" + $R[0].b), n_leg: ($U|length), n_row: ($R|length), usd: ($R|map(.stake)|add|round), dates: ($R|map(.d)|unique|length), reuse_mean: ((($reuse|add)/($reuse|length))*100|round/100), U: wm($U; 1), T: wm($R; 1), USD: wm($R; .stake)})' R/CLA-175_scripts/tl.jsonl > S/n1_weighting.json
```

N1b (reuse count, unique legs at ask 0.85+, ask = mean over tickets): see report §3.1; program identical in form to N1 with `group_by(.m + "|" + .s) | map({cls, d, a: mean, y, r: unique tickets, usd})`, buckets r = 1, 2–3, 4+.

N2 (top-K sort keys, F4):
```
jq -s -c 'def pick($rows; $key; $K): ($rows | map(. + {sk: (if $key == "bid" then (2*.m - .a) else .p[$key] end)}) | sort_by([(0 - .sk), .g, .a]) | reduce .[] as $r ({seen: {}, out: []}; if (.out|length) >= $K or (.seen[$r.g] != null) then . else {seen: (.seen + {($r.g): 1}), out: (.out + [$r])} end) | .out); map(select(.d <= "2026-12-26" and .m >= 0.85 and .m < 0.97)) | map(. + {pool: (if .sp == "ncaab" then "NCAAB" else "PROPS" end)}) | group_by(.pool + "|" + .d) | map(. as $R | (6, 16) as $K | ("mid","ask","bid","model","model_iso","min_model_mid","mid_iso") as $key | pick($R; $key; $K) as $S | {pool: $R[0].pool, d: $R[0].d, K: $K, key: $key, n: ($S|length), hits: ($S|map(.y)|add), sm: ($S|map(.m)|add), sa: ($S|map(.a)|add), allhit: (if ($S|length) == $K and ($S|all(.y == 1)) then 1 else 0 end), pm: ($S|map(.m)|reduce .[] as $x (1; . * $x))}) | .[]' R/CLA-699_scripts/legs.jsonl > S/n2_topk.jsonl
```
Aggregation: keep slates with n == K; paired per-date hit difference against the `mid` key; t = mean / (sd/sqrt(D)).

N3 (Dabble Murphy, era split, walk-forward cap): unique legs by `key` with `p` not null (537). Murphy bins 0.05 on `p`. Era A = before Nov 15 (243 legs, 7 dates), era B = Nov 28–Dec 11 (294 legs, 12 dates). Cap fitted on era A (hit rate of p ≥ 0.70 legs = 0.620) and scored on era B.

N4 (class×band chronological split): unique legs (`m|s`), ask = max over tickets, TRAIN d < 2026-12-14, TEST Dec 14–26, Wilson one-sided z 1.6449.

N5 (ticket-level F1 test):
```
jq -s -c 'def band: ...; def clip: if . < 0.01 then 0.01 elif . > 0.999 then 0.999 else . end; map(select(.d <= "2026-12-26" and .y != null)) as $A | ($A|map(select(.a != null and .a > 0 and .a < 1))|group_by(.m + "|" + .s)|map({k: (.[0].cls + "|" + ((map(.a)|add/length)|band)), d: .[0].d, a: (map(.a)|add/length), y: .[0].y})) as $U | ($A|map(select(.d >= "2026-12-01"))|group_by(.tk)|map(select(all(.a != null and .a > 0 and .a < 1)))) as $T | ($T|map(.[0].d)|unique) as $Ds | (reduce $Ds[] as $D ({}; . + {($D): ($U|map(select(.d < $D))|group_by(.k)|map({key: .[0].k, value: {n: length, gap: ((map(.y - .a)|add)/length)}})|from_entries)})) as $TB | $T[] | . as $L | $L[0].d as $D | ($L|map(. as $r | ($TB[$D][$r.cls + "|" + ($r.a|band)] // {n: 0, gap: 0}) as $c | {pa: $r.a, pc: (($r.a + ($c.n/($c.n + 100))*$c.gap)|clip), y: $r.y})) as $P | def pb(f): ($P|map(f)|reduce .[] as $x (1; . * $x)) as $p0 | {p0: $p0, p1: ($p0 * ($P|map((1 - f)/f)|add))}; {tk: $L[0].tk, d: $D, tag: $L[0].tag, n: ($L|length), stake: $L[0].stake, prot: ((($L[0].tag // "")|test("PROT")) or ($L|any(.cls == "PROT_YES"))), miss: ($L|map(1 - .y)|add), em: ($P|map(1 - .pa)|add), emc: ($P|map(1 - .pc)|add), amean: (($P|map(.pa)|add)/($P|length)), n_prot_lt96: ($L|map(select(.cls == "PROT_YES" and .a < 0.96))|length), n_cbb: ($L|map(select(.sp == "cbb"))|length), n_lt85: ($L|map(select(.a < 0.85))|length), A: pb(.pa), C: pb(.pc)}' R/CLA-175_scripts/tl.jsonl > S/n5_tickets.jsonl
```
(The `maxpl` field in the saved file is a market-suffix count, always 1, and is not used.) The trailing shift uses only unique legs graded on dates before the ticket date, shrunk by n/(n+100).

N6 (pool replay): on `shadow_2026-12-28.jsonl`, width rounded to 4 dp (CLA-699 float fix); pass = mid ≥ 0.85 and width ≤ 0.04; `*PROT` YES also needs ask ≥ 0.96. Multiplier = exp(Σ −ln ask).

N7 (analytic rung table): n = ln M / (−ln p), P(all hit) = 1/M (the payoff that matters, since standard combos pay $0 on one miss, per CLA-401). Diagnostic only: P(≤1 miss) = P0 (1 + n (1 − p)/p).
```
echo '[100,250,500,1000]' | jq -c '. as $Ms | [0.85,0.90,0.93,0.95,0.97] as $ps | [$Ms[] as $M | $ps[] as $p | (($M|log) / (0 - ($p|log))) as $n | (1/$M) as $p0 | ($p0 * $n * (1 - $p)/$p) as $p1 | {M: $M, p: $p, legs: ($n*10|round/10), P0: ($p0*10000|round/10000), Ple1: (($p0 + $p1)*10000|round/10000), emiss: ($n*(1 - $p)*100|round/100)}]'
```

## Golden values

| Check | Value |
|---|---|
| N1 PROT_YES 90–93 / 93–96 hit − ask (unique, row, dollar) | −6.42 / −5.66 / −6.21; −9.10 / −10.22 / −8.96 pp |
| N1 largest weighting move | NO_CEIL 85–90: +0.96 (unique) to −3.02 (dollar, SE 3.87) |
| N1b PROT_YES 85+ dollar exposure on legs reused in 4+ tickets | $3,615 of $5,251 (69%) |
| N2 NCAAB K=16 model_iso vs mid | 0.913 vs 0.963 hit, t −3.21 (10 dates) |
| N3 Dabble Brier vs base-rate constant | 0.2372 vs 0.2351 (537 legs); REL 0.0069 > RES 0.0043 |
| N3 cap fitted on era A, scored on era B | 0.2326 vs raw 0.2308 (worse) |
| N5 tickets ≤1 miss realized / expected at ask / at shift | 18 / 23.13 / 23.48 (245 tickets) |
| N5 tickets with 21+ legs, ≤1 miss | 2 realized vs 9.67 expected at ask (192 tickets) |
| N5 excess misses per ticket, 21–35 / 36–60 / 61+ legs | +1.04 (SE 0.37) / +0.78 (0.28) / +1.35 (0.75); ≤20 legs −0.03 to −0.20 |
| N5 leg level, long tickets, PROT<96 / NCAAB / other (row) | −7.1 (SE 0.6) / −3.3 (2.0) / −1.0 (0.5) pp; other unique −0.2 |
| N6 Dec 28 04:31 pool: `*PROT` YES legs with ask ≥ 96¢ and ≤ 4¢ wide | 0 of 126 |
| N6 all 40 rule-compliant non-PROT legs together | 10.4x at the ask product |
