# CLA-176 scripts and extracts

Report: `../cla-176_walk_forward_validation_marginal_effect_of_adding_one_leg_be.md`

Everything was run on 2026-12-27 as single-line inline `jq` from the repo root (the runner refuses `python3`, `duckdb` and `jq -f`). Nothing here opens a database or the network. Paths below are relative to `research/claude_architect/reports/`.

## Files

- `tl.jsonl` — 16,465 graded ticket-leg rows from the 527 graded core-sport tickets in `CLA-101_scripts/tickets.jsonl`. Fields: `tk`, `tag`, `ld` (slate), `n`, `nm`, `ng`, `stake`, `contracts`, `k` (market:side), `sp`, `ser`, `s`, `a` (side ask), `p`, `y`, `d` (leg date), `g` (game), `u`, `kg` (legs from the same game on that ticket), `cls`.
- `nested_pairs.jsonl` — 28 same-slate ticket pairs where one fully priced ticket's legs are a strict subset of the other's: `nadd`, `postedS`, `postedL`, `du` (log posted change), `dq` (log all-in price change), `same_share`, `add_asks`.
- `cla176_marginal_leg.py` — prototype of report section 7. **Never executed.** Run `python3 -I cla176_marginal_leg.py selftest` first.

## Class rule (`cls`)

```
if (.ser|endswith("PROT")) and .s == "yes" then "PROT_YES"
elif (.ser|test("GAME|SPREAD|TOTAL|MARGIN|1H|1Q|1P|WINNER|ML")) then
  (if .s == "no" and (.ser|test("TOTAL|SPREAD|MARGIN")) then "TAIL_NO" elif (.ser|test("TOTAL")) then "TOTAL_YES" else "TEAM_YES" end)
elif .s == "no" then "PLAYER_NO" else "PLAYER_YES_STD" end
```

Report names: PLAYER_NO = NO ceilings, PROT_YES = protected floors, TAIL_NO = tail total/spread/team-total NO, TOTAL_YES = total YES floors, PLAYER_YES_STD = standard YES props, TEAM_YES = moneyline or spread YES.

## Shared definitions

```
def cse: (group_by(.d) | map({s: (map(.y - .a)|add), n: length})) as $C | ($C|map(.n)|add) as $N | (($C|map(.s)|add)/$N) as $e | ($C|length) as $D | {n: $N, dates: $D, diff_pp: ($e*1000|round/10), se_pp: (if $D > 1 then (((($C|map((.s - $e*.n)*(.s - $e*.n))|add) * $D/($D - 1))|sqrt)/$N*1000|round/10) else null end)};
def reg: if . < 20 then "r1_lt20" elif . < 300 then "r2_20_300" elif . < 3000 then "r3_300_3000" else "r4_3000p" end;
def fit: (length) as $n | if $n < 8 then null else ((map(.u)|add)/$n) as $mu | ((map(.q)|add)/$n) as $mq | ((map((.u-$mu)*(.q-$mq))|add) / (map((.u-$mu)*(.u-$mu))|add)) as $b | {b: $b, a: ($mq - $b*$mu)} end;
```

Standard row filters: placed legs `select(.a != null and .a > 0.03 and .a < 0.995)`, leg date `(.d // .ld)`, unique leg = `group_by([.d, .k]) | map(.[0])`, solo = `kg == 1` (for unique legs: solo on at least half of its tickets). Price rows from `CLA-079_scripts/obs.jsonl`: `select(.all_core and .A != null and .P != null and .day != null and .A > 0 and .P > 0)`, `u = -ln A`, `q = -ln P`.

## Programs and golden values

1. **Price walk-forward (report 3.2).** Test days = `$D[5:]`; per test day fit `q ~ u` by region on earlier days, score `|q − u|` (full-credit rule) and `|q − fit|`. Golden: 409 rows, 21 days, 255 test rows on 16 days; MAE rule 0.547, fit 0.286; by region rule 0.044 / 0.338 / 0.737 / 2.137, fit 0.056 / 0.262 / 0.455 / 0.324; last-fold fits (a, b) = (0.031, 0.968), (−0.070, 0.946), (1.952, 0.579), (4.995, 0.187).
2. **Slope stability (3.3).** Same `fit` slope on `select(.day < $c)` for each cut in `$D[5:]`. Golden fold ranges: 0.957–0.983, 0.852–0.983, 0.559–0.680, 0.187–0.241; full sample 0.993, 0.938, 0.571, 0.180.
3. **Stacking term (3.4).** Residual against the regional fit, GB-145 rows dropped, groups `max_per_game <= 3` and `> 3`; walk-forward group offset `Σres/(n + 5)`. Golden: 219 rows, MAE 0.325 against 0.315; same-day contrasts 9 of 10 positive.
4. **Solo against stacked (4.2).** Unique legs at 0.80+, `cls != "PROT_YES"`. Golden: solo n 619, −2.1 (1.3); stacked n 5,079, +0.2 (0.4).
5. **Walk-forward offsets (4.3).** Test dates `$D[5:]` (first 2026-11-01); cells `cls|band` and `cls|band|rel`; offset `Σ(y − a)/(n + 200)` on earlier dates; clip to [0.005, 0.995]. Golden: 7,282 legs, 41 dates, Brier 0.1181 for all three; at 0.90+ n 2,905, 0.0708 / 0.0707 / 0.0707.
6. **Mid-based efficiency (4.5).** `CLA-103_scripts/panel_trk.jsonl`, `select(.a >= 0.90 and .a < 0.995 and .m > 0.5 and .m < 0.999)`, `kh = ln a / ln m`, buckets at 0.6 / 0.8 / 0.9 / 0.95; predicted κ = `Σ ln a / Σ ln m`, realized κ = `mean(−ln a) / −ln(hit rate)`. Golden: n 9,567; predicted 0.476 / 0.745 / 0.859 / 0.932; realized 0.474 / 0.809 / 0.862 / 0.931.
7. **Build order (4.5).** `select(.sp != "ncaab")`, per date sort by `[−a, −kh]`, `[−kh, −a]` or `[a, −kh]`, take legs until `Σ −ln a >= 2.9957` (20x) or `1.6094` (5x), keep dates that reach the target.
   ```
   def take($L): reduce .[] as $r ({s: 0, sel: []}; if .s >= $L then . else (.s += (0 - ($r.a|log)) | .sel += [$r]) end) | .sel;
   ```
   Golden at 20x: 17 dates; legs 1,292 / 535 / 510; misses per ticket 3.706 / 3.059 / 2.765; expected survival at mids 0.0231 / 0.0399 / 0.0381.
8. **Ticket level (5.1, 5.2).** `group_by(.tk)`, `m = Σ(1 − y)`; priced tickets have every `a` non-null. Rules: `min_by(.a)`, `max_by(.a)`, lowest-ask `PROT_YES` else lowest ask, `max_by([.kg, (0 - .a)])`. Golden: 527 tickets with misses 0/1/2/3+ = 10 / 39 / 49 / 429; 383 priced with 7 / 35 / 44 / 297; winners after each rule 11 / 9 / 11 / 13; random expectation 2.74 extra.
9. **Nested pairs (3.5).** Per slate, pairs with `($S.ks - $L.ks)|length == 0` and `$S.n < $L.n`, price = `stake / contracts`.

## Traps

- The regional lines are discontinuous at 20x posted (2.931 against 2.764). A continuous curve (CLA-079) fits the same data; do not read a single leg that crosses 20x as losing 15% without a re-quote.
- Solo legs are mostly game-level legs (tail NO, total YES), so a solo-against-stacked gap is a class gap unless split by class.
- `kappa` is undefined when a cell has no miss; guard `hit >= 1` or jq stops with a division by zero.
- The build-order tickets are not de-duplicated by player or game. Expected survival at mids assumes independence.
- `*PROT` YES asks price a different contract (CLA-171). Use the standard twin's mid as the probability, not the `*PROT` mid.
- The Dec 26 fills kept more of the posted multiple than the earlier curve at every level above 20x (one day).
