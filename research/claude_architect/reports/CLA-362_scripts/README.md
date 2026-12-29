# CLA-362 scripts: leg-selection rules from the GB-145 "Findings"

Worker 3, 2026-12-27. `python3` is refused in this runner, so every number in the report came from single-line inline `jq` programs. They ran against extracts that earlier briefs had already saved. No database was opened, no new extract was written, and no result for a game dated December 27 or later was read. Every program filters `d < "2026-12-27"`. The Python in report section 8 is a specification and **has not been executed**.

Run every program from `research/claude_architect/reports/`.

## Inputs

| File | Built by | Rows used |
|---|---|---|
| `CLA-206_scripts/tl2.jsonl` | CLA-206 | Unique priced, graded ticket-leg sides, ask 0.80–0.995: 6,602 in core sports, 6,079 excluding NCAAB. Ticket-level blocks are drawn from all 18,202 rows. |
| `CLA-079_scripts/obs.jsonl` | CLA-079 | 134 all-core fills with a rung target of 100, 250, 500 or 1000 (each ±band; see P2) |
| `CLA-361_scripts/tickets.jsonl` | CLA-361 | Targeted tickets with every leg priced and graded |
| `CLA-088_scripts/legs_u.jsonl` | CLA-088 | 869 unique graded Dabble legs with an engine probability `pf` |

## Shared definitions

- Residual: `r = a − y`, where `a` is the ask (or Dabble `pf`) and `y` is the 0/1 outcome. Weight: `v = a(1 − a)`.
- Entity `e`: the game code plus the player code (the third ticker segment) when the ticker has four or more segments. Otherwise it is the game code plus the series with `PROT` removed. One player across every stat and rung, or one game-market ladder, is one entity.
- Team `tm`: the first 3 characters of the player code (`GAME` for game-level markets).
- Pairwise residual correlation for a grouping `G`: `rho = Σ_days Σ_G [(Σr)² − Σr²] / Σ_days Σ_G [(Σ√v)² − Σv]`. Nested groupings are differenced: entity ⊂ team ⊂ game ⊂ date. The SE is clustered by date: `sqrt(D/(D−1) · Σ_d (num_d − rho·den_d)²) / Σ den`.

## Programs

**P1. Residual correlation: same entity, same team (another player), rest of game, cross-game (Kalshi).**

```
jq -s -c 'def blk: {s: (map(.r)|add), q: (map(.r*.r)|add), sv: (map(.v|sqrt)|add), vv: (map(.v)|add)}; def pn(G): (G|map(.s*.s-.q)|add); def pd(G): (G|map(.sv*.sv-.vv)|add); def est(rows): (rows | group_by(.d) | map(. as $D | ($D | group_by(.g) | map(blk)) as $G | ($D | group_by(.g + .tm) | map(blk)) as $M | ($D | group_by(.e) | map(blk)) as $E | {sn: pn($E), sd: pd($E), tn: (pn($M)-pn($E)), td: (pd($M)-pd($E)), on: (pn($G)-pn($M)), od: (pd($G)-pd($M))})) as $P | ($P|length) as $nd | def rr(a;b): (($P|map(.[a])|add)/(($P|map(.[b])|add)+1e-12)); def se(a;b): (rr(a;b)) as $r | ((($nd/($nd-1)) * ($P|map(pow(.[a] - $r*.[b];2))|add) | sqrt) / (($P|map(.[b])|add)+1e-12)); {days: $nd, legs: (rows|length), same_entity: [rr("sn";"sd"), se("sn";"sd")], same_team_other_player: [rr("tn";"td"), se("tn";"td")], other_side_or_game_market: [rr("on";"od"), se("on";"od")]}; [.[] | select(.a != null and .a >= 0.80 and .a <= 0.995 and (.y == 0 or .y == 1) and .d < "2026-12-27" and (.sp|IN("nba","nfl","nhl","cfb")))] | unique_by(.d + .m + .s) | map((.m|split("-")) as $p | . + {r: (.a - .y), v: (.a * (1 - .a)), e: (.g + ":" + (if ($p|length) >= 4 then $p[2] else ($p[0]|sub("PROT";"")) end)), tm: (if ($p|length) >= 4 then $p[2][0:3] else "GAME" end)}) as $X | {exNCAAB: est($X), nba: est($X|map(select(.sp=="nba"))), nhl: est($X|map(select(.sp=="nhl"))), nfl: est($X|map(select(.sp=="nfl")))}' CLA-206_scripts/tl2.jsonl
```

The cross-game term (date total minus the game sums) and the NCAAB and chronological-fold variants use the same body with `group_by(.d)` totals added and the row filter changed: `.sp=="cbb"`, `.d < "2026-12-01"`, `"2026-12-01" <= .d < "2026-12-14"` and `.d >= "2026-12-14"`.

**P2. Per-rung marginal credit and tick share on real fills.**

```
jq -s -c '[.[] | select(.src=="fill" and .P != null and .A != null and .A > 0 and .all_core == true and .target != null and .day != null and .day < "2026-12-27") | . + {T: (if .target >= 80 and .target < 150 then 100 elif .target >= 200 and .target < 330 then 250 elif .target >= 400 and .target < 700 then 500 elif .target >= 750 and .target <= 1500 then 1000 else null end)} | select(.T != null)] | group_by(.T) | map(. as $g | ($g|map(.A/.P)|sort) as $c | ($g|map(1/.P/.T)|sort) as $o | ($g|map(0.0001/.P)|sort) as $tk | {T: $g[0].T, fills: length, days: ($g|map(.day)|unique|length), med_legs: ($g|map(.n)|sort|.[length/2|floor]), med_P: ($g|map(.P)|sort|.[length/2|floor]), credit_q25: $c[length/4|floor], credit_med: $c[length/2|floor], credit_q75: $c[3*length/4|floor], paid_over_rung_med: $o[length/2|floor], tick_pct_med: ($tk[length/2|floor]*100), gain92_med_pct: ($c[length/2|floor]*8), sub_tick_92_share: ($g|map(select((.A*0.08) < 0.00005))|length)})' CLA-079_scripts/obs.jsonl
```

**P3. Sub-tick legs by rung on placed tickets.** For each leg on a targeted ticket, it is sub-tick when removing it would raise the posted product by less than half a tick: `A·(1/a − 1) < 0.00005`, with `A` the product of all leg asks. Run it on `CLA-361_scripts/tickets.jsonl`. The body is in the report, section 4.2.

**P4. Calibration by class and ask band.** This uses the unique legs from P1, with NCAAF included. Each row has n, days, mean ask, hit rate, gap, the date-clustered SE of `y − a`, and the Brier score of the ask.

**P5. Fold stability of the compliant-leg flag.** `ok = sp != cbb and cls != YES_PROP and 0.85 <= a <= 0.985 and (cls != PROT_YES or a >= 0.96)`. Hit, ask, gap and Brier are reported for each fold (F1 Sep 23 – Nov 30, F2 Dec 1–13, F3 Dec 14–26).

**P6. Same-entity blocks: observed and independent double-miss counts.**

```
jq -s -c '[.[] | select(.a != null and .a >= 0.80 and .a <= 0.995 and (.y == 0 or .y == 1) and .d < "2026-12-27" and (.sp|IN("nba","nfl","nhl","cfb")))] | map((.m|split("-")) as $p | . + {e: (.g + ":" + (if ($p|length) >= 4 then $p[2] else ($p[0]|sub("PROT";"")) end)), dir: (if (.cls=="PROT_YES" or .cls=="YES_PROP") then "F" elif .cls=="NO_CEIL" then "C" else ("G" + .s) end)}) | group_by(.tk + .e) | map(select(length >= 2) | unique_by(.m + .s) | select(length >= 2) | {d: .[0].d, e: .[0].e, sp: .[0].sp, k: length, miss: (map(1-.y)|add), q: map(1-.a), mix: (if (map(.dir)|unique|length) > 1 then "mixed" else "same_dir" end)}) | group_by(.d + .e) | map(max_by(.k)) | map(. + {p0: (.q | reduce .[] as $x (1; . * (1-$x))), p1: (.q as $q | [range(0; $q|length)] | map(. as $i | $q[$i] * ($q | to_entries | map(select(.key != $i) | 1 - .value) | reduce .[] as $x (1; . * $x))) | add)}) | {entities: length, dates: (map(.d)|unique|length), obs2: (map(select(.miss>=2))|length), exp2: (map(1 - .p0 - .p1)|add), obs0: (map(select(.miss==0))|length), exp0: (map(.p0)|add), obs_miss: (map(.miss)|add), exp_miss: (map(.q|add)|add)}' CLA-206_scripts/tl2.jsonl
```

The by-fold and by-direction variants keep every distinct leg-set (`unique_by(.d + key)`) and do not reduce to the largest block per entity and date.

**P7. Stacked and single-entity leg calibration by fold.** A unique leg is "stacked" if, on any ticket, it shares an entity with another distinct leg.

**P8. Dabble residual correlation.** This is the P1 body on `CLA-088_scripts/legs_u.jsonl`, with `pf` in place of `a`, `hit` in place of `y`, entity = event + player, team = event + team, game = `ev`, and date = `date`. Legs are made unique by date + player + stat + line + side.

## Golden values

- P1, excluding NCAAB (43 days, 6,079 legs). Same entity 0.166 (SE 0.022); same team, other player 0.019 (0.010); rest of game 0.005 (0.004); cross-game 0.0001 (0.0017).
  - NHL same team, other player: 0.046 (0.015).
  - NCAAB same entity: 0.821 (0.075).
- P2. Median credit `A/P` is 0.78 at 100X, 0.60 at 250X, 0.47 at 500X and 0.48 at 1000X. Median tick share is 1.1%, 2.4%, 5.0% and 7.1%. At 1000X, a 92¢ leg was sub-tick on 20 of 39 fills.
- P6. 445 entity blocks on 21 dates. Observed 2+ misses: 27, against 7.1 expected if independent; same-direction blocks: 25 against 5.6. Observed misses: 125, against 100.6 expected.
- P8, Dabble (37 days, 869 legs). Same player 0.384 (0.058); same team, other player 0.060 (0.039); opponents in the same game 0.009 (0.012); cross-game 0.044 (0.022). NHL opponents: 0.144 (0.039).
