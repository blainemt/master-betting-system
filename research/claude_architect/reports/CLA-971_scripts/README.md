# CLA-971 scripts: follow-through on CLA-944 (GB-145 practical rule, walk-forward)

Claude Architect Worker 3, 2026-12-30, 7:46 to about 8:15 AM PT. Research only.

- Every number came from inline single-line `jq` with absolute paths. `python3 -c` needs approval in this runner, so `cla971_rule_shadow.py` is **unexecuted**.
- No SQLite database, `-wal`/`-shm`, parquet or protected app was opened. No network call, order or RFQ. No production file edited, no daemon touched, no git command.
- **Seal.** Outcomes come only from `CLA-781_scripts/g781.jsonl` (Dec 26 and earlier) and from `CLA-884_scripts/fx.jsonl` field `y`, which is empty for ticker tokens after `26DEC26`; placed-leg passes also filter `"26DEC27" > .tok`. From `data/real_kalshi_combos.jsonl` only `combo_fill` rows and pre-game fields were read (asks, bids, leg lists, stake, potential payout, target, audit fields).

Paths: `G` = `CLA-781_scripts/g781.jsonl`, `FX` = `CLA-884_scripts/fx.jsonl`, `L` = `data/real_kalshi_combos.jsonl`, `S` = this directory.

## Files

| File | Rows | Built from | What |
|---|---:|---|---|
| `b971.jsonl` | 14,498 | G | In-band legs (mid 0.85–0.97, width ≤ 5c), every leg per player. Fields: l, d, g, s, cls, m, a, y, grp, ent |
| `seeds971.jsonl` | 320 | b971 | 20 seeds × 16 cells (grp, type, K): T tickets, W survivors, E adjusted expected, E0 product of mids, ratio, se (date-clustered), hy, hm |
| `vr971.jsonl` | 60 | b971 | 20 seeds × 3 groups: `w` all same-game pairs, `same` same-team, `opp` opposite-team, `x` different game same date (each `[rho, se]`), `vr_game`, `vr_date` |
| `wf971.jsonl` | 219 | b971 | NHL walk-forward stack rows: kind (team / game), d, k legs, w survived, p0 product of mids, pa bias-adjusted, p1 pair term, rho (prior-only), bias |
| `wf971_nba.jsonl` | 309 | b971 | Same for NBA props (placebo) |
| `split971.json` | 1 | b971 | NHL pair correlations and team stacks by window (Dec 3–14, Dec 15–26) and mid cut (band, 90c+), bias removed inside each block |
| `fr971.jsonl` | 167 | FX | Per fill: sd, tag, tse, n, G, E, L (in-play slots), stake, payout, ap, mp (null if any bid missing), fm, p, posted, eff, lmk, ncaab, surv (pre-seal, null if any leg ungraded), nb |
| `fk971.jsonl` | 5 | L | Dec 30 fills: structure, ap, mp, eff, lmk, ret_hat, quote count, frozen forecasts hatA, hatM1, hatH, hatF, hatS943 |
| `cla971_rule_shadow.py` | — | — | Shadow layer `cla971.rule_wf_shadow.v2`, unexecuted |
| `multiple_testing_ledger.jsonl` | 10 | — | About 160 looks in 10 families, none promoted |

## Programs

Shared defs:

```
def h: reduce explode[] as $c (7; (. * 31 + $c) % 1000003);
def chunks($k): . as $a | [range(0; ((length / $k) | floor)) | $a[(. * $k):(. * $k + $k)]];
team:  ((.ent // "zz")[0:3]) as $e3 | (.g[7:]) as $gt | (if (($gt | startswith($e3)) or ($gt | endswith($e3))) then $e3 else ((.ent // "zz")[0:2]) end)
```

**b971**
```
jq -c 'select(.m != null and .w != null and 5 >= .w and .m >= 0.85 and 0.97 >= .m) | (.l | split(":")[0] | split("-")) as $p | {l, d, g, s, cls, m, a: .a1, y, grp: (if .s == "nba" then "nba_prop" elif .s == "nhl" then "nhl_prop" else "ncaab_line" end), ent: (if .prop then $p[2] else .mk end)}' G > S/b971.jsonl
```

**Seed scramble** (seed 0 = CLA-944 hash, unchanged):
```
[inputs | . + {h0: ((.l + "x944") | h)}] as $B | range(0; 20) as $s | (7919 + 104729 * $s) as $mult
| ($B | map(. + {hk: (if $s == 0 then .h0 else ((.h0 * $mult) % 1000003) end)}) | group_by([.grp, .d, .g, .ent]) | map(sort_by(.hk) | .[0])) as $U
```

**seeds971** (after `$U`; tickets as in CLA-944)
```
($U | group_by([.grp, .d]) | map(. as $D | ($D | group_by(.g) | map(sort_by(.hk))) as $G | (3, 4, 8) as $k
  | ([range(0; ($G | map(length) | max)) as $r | [$G[] | .[$r] | select(. != null)] | sort_by(.hk) | chunks($k) | .[]] | map({grp: $D[0].grp, d: $D[0].d, type: "IND", K: $k, ms: map(.m), ys: map(.y)})),
    ([$G[] | chunks($k) | .[]] | map({grp: $D[0].grp, d: $D[0].d, type: "SG", K: $k, ms: map(.m), ys: map(.y)}))) | add) as $TX
| ($TX | group_by([.grp, .type, .K]) | map({s: $s, grp: .[0].grp, type: .[0].type, K: .[0].K} + cellstat) | .[])

def cellstat: . as $T | ([$T[].ys[]]) as $Y | ([$T[].ms[]]) as $M | (($Y | add) / ($Y | length)) as $hy | (($M | add) / ($M | length)) as $hm | ($hy - $hm) as $dd
  | ($T | map({d, w: (if (.ys | all(. == 1)) then 1 else 0 end), e: (reduce .ms[] as $m (1; ([0.995, ($m + $dd)] | min) as $pp | . * $pp)), e0: (reduce .ms[] as $m (1; . * $m))})) as $R
  | ($R | map(.w) | add) as $W | ($R | map(.e) | add) as $E | ($R | map(.e0) | add) as $E0
  | ($R | group_by(.d) | map(((map(.w) | add) - (map(.e) | add)) | . * .) | add | sqrt) as $sd
  | {T: ($T | length), W: $W, E: $E, E0: $E0, ratio: ($W / $E), se: ($sd / $E), hy: $hy, hm: $hm};
```

**vr971** (after `$U`, per group `$A`)
```
bias $dd = mean(y) - mean(m);  p = min(0.995, m + $dd);  r = y - p;  v = p(1 - p)
per game:  sr = Σ r, sr2 = Σ r², ss = Σ sqrt(v), sv = Σ v,
           tn = Σ over teams ((Σ r)² - Σ r²),  td = Σ over teams ((Σ sqrt(v))² - Σ v)
per date:  wn = Σ games (sr² - sr2), wd = Σ games (ss² - sv), tn, td, g2 = Σ games sr², gs2 = Σ games ss², sr, ss, sv
def rho(n; d): ($DD | map(n) | add) as $N | ($DD | map(d) | add) as $D | ($N / $D) as $r | [$r, (($DD | map((n - $r * d) | . * .) | add | sqrt) / $D)];
w = rho(.wn; .wd)   same = rho(.tn; .td)   opp = rho(.wn - .tn; .wd - .td)   x = rho((.sr * .sr) - .g2; (.ss * .ss) - .gs2)
vr_game = Σ g2 / Σ sv        vr_date = Σ dates sr² / Σ g2
```

**wf971** (group `nhl_prop` or `nba_prop`, seed 0, one leg per player)
```
def tt: map(((1 - .m) / .m) | sqrt) as $t | ((($t | add) as $a | $a * $a) - ($t | map(. * .) | add)) / 2;
def pn: (map(.y - .m) as $r | (($r | add) as $a | $a * $a) - ($r | map(. * .) | add));
def pd: (map((.m * (1 - .m)) | sqrt) as $s | (($s | add) as $a | $a * $a) - ($s | map(. * .) | add));
team-game rows $TG: {d, g, n, pn, pd, tt, p0: Π m, pa: Π min(0.995, m + $dd), mn: min m, w}
  ($dd = mean(y) - mean(m) over legs on the test dates, i.e. dates[4] onward: a look-ahead benchmark)
for each test date index i from 4:  $rho = Σ pn / Σ pd over team-games with d earlier than dates[i]
  team stack (n > 1):  p1 = min(mn, p0 × (1 + $rho × tt))
  game stack (legs in game > 1):  p0, pa multiplied over the two teams;  p1 = min(mn, p0 × (1 + $rho × Σ teams tt))
score: Brier per stack; t = mean diff × n / sqrt(Σ dates (Σ diff)²); obs/exp SE = sqrt(Σ dates (wins - exp)²) / exp
```

**split971**: the vr971 block applied to NHL legs filtered by `"2026-12-15" > .d` or not and by `.m >= 0.9` or not; team stacks = groups of `[d, g, tm]` with 2+ legs; `pa` uses the block's own bias.

**fr971**
```
jq -c -n '[inputs] | group_by([.tag, .tse]) | map(select((.[0].tag | test("TOPUP") | not) and (map(.a) | all(. != null)) and .[0].stake > 0 and .[0].payout > 0)) | .[] | (map(.a | log) | add | exp) as $ap | (if (map(.b) | all(. != null and . > 0)) then (map(((.a + .b) / 2) | log) | add | exp) else null end) as $mp | (.[0].payout / .[0].stake) as $fm | ((1.07 - ((1.1449 - (0.28 / $fm)) | sqrt)) / 0.14) as $p | {sd: .[0].sd, tag: .[0].tag, tse: .[0].tse, n: length, G: (map(.g) | unique | length), E: (map([.g, (.pl // (.t | split("-")[0]))]) | unique | length), L: (map(select(.ph == "live" or (.lead != null and 0 > .lead))) | length), stake: .[0].stake, payout: .[0].payout, ap: $ap, mp: $mp, fm: $fm, p: $p, posted: (1 / $ap), eff: ($fm * $ap), lmk: (($ap / $p) | log), ncaab: (map(select(((.sp // "") | ascii_downcase) == "ncaab")) | length), surv: (if (map(.y) | all(. != null)) then (if (map(.y) | all(. == 1)) then 1 else 0 end) else null end), nb: (map(select(.b == null or .b == 0)) | length)}' FX > S/fr971.jsonl
```

**fk971** (Dec 30 fills; frozen coefficients from CLA-944 and CLA-943)
```
select(.event == "combo_fill" and .slate_date == "2026-12-30"); legs: a = side_ask, b = side_bid, g = ticker field 2, entity = ticker field 3 for prot_prop legs else series
hinge = max(0, ln(posted / 250))
hatA = -0.0014 n - 0.5474 hinge                     hatM1 = -0.0106 n
hatH = -0.0219 ln(posted) ln(n / G) - 0.4847 hinge  hatF = -0.0676 ln(posted) ln(n / G)
hatS943 = -0.106 max(0, ln(posted) - ln 20) ln(n / G)
```

**Return per dollar (report 4.2):** `cat S/fr971.jsonl S/fk971.jsonl`, keep `L == 0` and `mp != null`; `rh = fm × mp`; toll = −ln(rh)/n × 100; spread part = −ln(mp/ap)/n × 100; maker part = −ln(eff)/n × 100; stacked = `(n − G)/n ≥ 0.2`; posted bands 25, 250, 1,000. The Dec 30 rows carry no stake field; 2.498 was used for each (ledger stakes 2.4971–2.4988).

**Placed legs by crowding (report 3.4):** from FX, pregame non-top-up tickets with every ask present; per slot `c` = slots on the same ticket with the same `g`; keep `y != null and "26DEC27" > .tok`; buckets c = 1, 2–4, 5+; dedupe by `[t, s]` inside a cell (mean ask); SE = sqrt(Σ games (Σ (y − a − mean))²) / n.

**Audit census (report 4.4):** `combo_fill` rows with a slate date and a tag without TOPUP; ratio = `(filled_mult // fill_multiple) / target_multiple` where target > 0 (one row has target 0); fallback = `prob_floor_note` contains "fallback".

## Traps met

- **Seed suffixes do nothing on a polynomial hash.** `h(l + "s3")` is `h(l) × 31² + c` modulo the prime, so every seed with the same suffix length sorts legs in the same cyclic order. The first run reported a seed SD of 0.001. Multiply the base hash by a seed constant instead.
- Seeds share all legs and dates. Seed SD is assembly noise; use the date-clustered SE for inference.
- NHL has one in-band leg per player per game, so `vr971` rows for NHL are identical across seeds.
- `target_multiple` is 0 on one ledger row; guard the division.
- A leg can be "solo" on one ticket and stacked on another, so crowding cells overlap by leg.
- `eff` above 1 on short tickets is quote width (Dec 30: 3.6–3.8c mean width on the 4- and 5-leg tickets).
- A raw bias-free pair numerator barely moves with a common leg drift (bias² against p(1 − p)), but the stack observed ÷ expected does; always show the bias-adjusted benchmark beside the product of mids.
- Sibling notes matter: CLA-958 had read the same NHL stacks at 90c+ as drift. The window split in `split971.json` reconciles the two.
