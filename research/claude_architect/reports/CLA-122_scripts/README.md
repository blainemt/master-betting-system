# CLA-122 scripts and extracts

Everything was run on 2026-12-26 as single-line inline `jq`. Python was not run in this session. Paths are relative to the repo root. Nothing here opens a database or the network.

## Files

- `ticket_miss.jsonl` — 527 graded real Kalshi combo tickets (from `CLA-101_scripts/tickets.jsonl`, filter `gc == true`, no `cwbb` leg, 2+ graded legs). Fields: `tk`, `tag`, `ld` slate date, `n` graded legs (hit or miss), `m` misses, `nv` voids, `stake`, `contracts` (dollar payout if it wins), `ok` (every graded leg has an ask), `p0` (product of asks), `S` (sum of `(1 − a)/a`), `nprot`, `miss1` (the single missed leg when `m == 1`).
- `wf_tickets.jsonl` — 4,240 walk-forward replay tickets built from `CLA-087_scripts/tracked.jsonl`. Fields: `pol` (`player1`, `game1`, `samegame`), `k` legs, `d` slate (`26DEC08`), `i` chunk index, `m` misses, `p0h`/`Sh` (calibrated), `p0a`/`Sa` (asks), `ng` games, `ny` YES legs, `mph`, `mask`.
- `cla122_one_miss_shadow.py` — prototype of report section 9. **Not executed.** First test: `python3 cla122_one_miss_shadow.py --selftest` must print `selftest ok`.

## Definitions

```
band:  0 below 0.85 | 1 0.85-0.90 | 2 0.90-0.93 | 3 0.93-0.96 | 4 0.96+
off[side, band] = sum(y - ask) / (n + 200) over slates strictly before the test slate
p_hat = clip(ask + off; 0.50; 0.995)
P0 = prod p ;  S = sum (1-p)/p ;  E2 = (S^2 - sum r^2)/2
W1 = P0 (1 + S) ;  W2 = P0 (1 + S + E2)
```

## Programs

**Per-ticket table** (`jq -s -c '…' CLA-101_scripts/tickets.jsonl > ticket_miss.jsonl`):

```
map(select(.gc == true and (.legs|any(.sp == "cwbb")|not))) | map(. as $t | ($t.legs | map(select(.o == "hit" or .o == "miss"))) as $L | ($L | all(.a != null and .a > 0 and .a < 1)) as $ok | {tk: $t.tk, tag: $t.tag, ld: $t.ld, n: ($L|length), m: ($L|map(select(.o=="miss"))|length), nv: ($t.legs|map(select(.o=="void"))|length), stake: ($t.stake // 0), contracts: ($t.contracts // 0), ok: $ok, p0: (if $ok then ($L|map(.a|log)|add|exp) else null end), S: (if $ok then ($L|map((1 - .a)/.a)|add) else null end), nprot: ($L|map(select(.ser|test("PROT")))|length), miss1: (if ($L|map(select(.o=="miss"))|length) == 1 then ($L|map(select(.o=="miss"))|.[0]|{m, s, a, sp, ser}) else null end)}) | map(select(.n >= 2)) | .[]
```

**Walk-forward ticket forecast on real tickets** (report 4.2): class = `prot` for a `*PROT` YES leg, else the side; unique legs per `[ld, market:side]`; offsets per slate date from earlier dates; test tickets from the sixth date. `fc(f)` returns `[P0, W1, W2]`:

```
def fc(f): (map(f|log)|add|exp) as $p0 | (map((1 - f)/f)) as $r | ($r|add) as $e1 | ((($e1*$e1) - ($r|map(.*.)|add))/2) as $e2 | [$p0, ($p0*(1+$e1)), ($p0*(1+$e1+$e2))];
```

**Replay tickets** (`jq -s -c '…' CLA-087_scripts/tracked.jsonl > wf_tickets.jsonl`):

```
def band: if . < 0.85 then 0 elif . < 0.90 then 1 elif . < 0.93 then 2 elif . < 0.96 then 3 else 4 end; def clip: if . < 0.5 then 0.5 elif . > 0.995 then 0.995 else . end; def chunk($k): . as $L | [range(0; ((($L|length)/$k)|floor)) as $i | $L[($i*$k):(($i+1)*$k)]]; def tk($pol; $k; $d): to_entries | map(.key as $i | .value | {pol: $pol, k: $k, d: $d, i: $i, m: (map(1 - .y)|add), p0h: (map(.ph|log)|add|exp), Sh: (map((1 - .ph)/.ph)|add), p0a: (map(.ask|log)|add|exp), Sa: (map((1 - .ask)/.ask)|add), ng: (map(.g)|unique|length), ny: (map(select(.side=="yes"))|length), mph: (map(.ph)|add/length), mask: (map(.ask)|add/length)}); (map(select(.ask >= 0.75 and .ask <= 0.985)) | map(. + {b: (.ask|band), sl: .g[0:7]})) as $R | ($R|map(.sl)|unique) as $S | $S[5:][] as $s | ($R|map(select(.sl < $s))) as $tr | ($tr | group_by(.side + (.b|tostring)) | map({key: (.[0].side + (.[0].b|tostring)), value: ((map(.y - .ask)|add)/(length + 200))}) | from_entries) as $off | ($R | map(select(.sl == $s and .ask >= 0.85 and .ask <= 0.97)) | map(. + {ph: ((.ask + ($off[.side + (.b|tostring)] // 0))|clip)})) as $te | ($te | group_by(.g + "|" + .pl) | map(max_by(.ph)) | sort_by([0 - .ph, .tk])) as $P | ($te | group_by(.g) | map(max_by(.ph)) | sort_by([0 - .ph, .tk])) as $G | ($P | group_by(.g) | map(sort_by([0 - .ph, .tk]))) as $SG | (3,4,5,6,8,12,16,24,32) as $k | (($P | chunk($k) | tk("player1"; $k; $s)), ($G | chunk($k) | tk("game1"; $k; $s)), ($SG | map(chunk($k)) | add // [] | tk("samegame"; $k; $s))) | .[]
```

**Scoring the replays** (slate-clustered SE of a per-ticket quantity `f`):

```
def cse(f): (group_by(.d) | map({s: (map(f)|add), n: length})) as $C | ($C|map(.n)|add) as $N | (($C|map(.s)|add)/$N) as $e | ($C|length) as $D | [$e, (if $D > 1 then ((($C|map((.s - $e*.n)*(.s - $e*.n))|add) * $D/($D - 1))|sqrt)/$N else null end)];
return standard = cse((if .m==0 then 1/.p0a else 0 end) - 1)
return one-miss = cse((if .m<=1 then 1/(.p0a*(1+.Sa)) else 0 end) - 1)
```

**Double-miss lift** (report 6). Dedupe to one leg per `g|pl|series` (highest ask in 0.85–0.97), `q` = miss rate of the sport × side × band cell. Per group: observed same-side pairs `M(M−1)/2`, expected `((Σq)² − Σq²)/2`; mixed sides `M_y·M_n` and `Σq_y·Σq_n`. Levels: player (`g|pl`), team (`g|pl[0:3]`, NBA only), game (`g`), slate (`g[0:7]`); each relationship is the difference between adjacent levels.

**Theory** (`jq -n`): `def W($p; $n; $j): reduce range(0; $j+1) as $i ({c: 1, s: 0}; .s += (.c * pow(1 - $p; $i) * pow($p; $n - $i)) | .c = (.c * ($n - $i) / ($i + 1))) | .s;` with bisection for the per-leg probability or the real-valued leg count at a target multiple.

## Golden values

| Check | Value |
|---|---|
| `ticket_miss.jsonl` | 527 tickets; misses 0 / 1 / 2 = 10 / 39 / 49; stake $1,292.15; mean legs 31.24; mean misses 5.39 |
| Ask-complete subset | 381 tickets; expected no-miss 14.08, observed 7; expected exactly-one 26.10, observed 34; one-miss counterfactual $456.32 against $59.06 |
| Walk-forward real tickets | 354 tickets, 38 dates, first test date 2026-11-01; observed [5, 33, 73]; raw [12.67, 35.72, 70.95]; Brier raw [0.0152, 0.0456, 0.0966] |
| One-miss tickets | 39 on 23 dates, 34 distinct killing legs; lowest-ask leg killed 5 of 33 |
| `wf_tickets.jsonl` | 4,240 rows; `player1` k=8: 223 tickets, no miss 110 (113.44 / 128.95), one or fewer 187 (190.98 / 198.25), returns −0.1211 (0.0645) and −0.0573 (0.0169) |
| Replay leg pool | 1,836 legs, 13 slates; ask 0.9285, p_hat 0.9148, hit 0.9112; spread > 3c: n 313, hit 0.8786, ask 0.9308 |
| Double-miss lift | 5,876 legs; NBA same player YY 9 / 3.432, NN 70 / 29.118, YN 8 / 16.245; NHL same game NN 99 / 67.192 |
| Theory | W(0.9; 8; 0) 0.43046721; W(0.9; 8; 1) 0.81310473; W(0.9; 8; 2) 0.96190821 |
| Equal payout, asks 0.92, true 0.903 | 10x: legs 27.62 / 47.16 / 64.84; EV ratio 0.597 / 0.493 / 0.426 |
| Dependence, 8 legs at 0.92 | one-miss 0.8702; pair lift 2.5 → 0.8675; pair lift 0.49 → 0.8712 |

## Traps

- A text search for `1MISS` matches NCAAB tickers such as `…DEC01MISSVT…` (Ole Miss). The only real records of the collection are `research/market_scout/sweep21_tennis_depth_2026-12-09.json` (`combos.mve_collections_open_2026_12_09`), `research/new_markets/RANKED.md:103` and `research/discovery/all_sport_booster_universe.md:9`.
- `contracts` on a no-miss ticket is a face payout; it ignores void scaling and cash-outs.
- The replay rows for different `k` reuse the same legs, so they are not independent tests.
- The base-rate Brier in the tables is in-sample `p(1 − p)`, which flatters the constant forecast.
- `grep -o -E ".{0,300}…"` (brace quantifiers) was refused by the harness; use `jq` paths instead.
