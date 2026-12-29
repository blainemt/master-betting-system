# CLA-056 queries

All numbers in the CLA-056 report labelled [V] came from the `jq` programs below, run from the repo root on 2026-12-26. `python3` and DuckDB were not approved in the session. In that runner `jq -f` is refused, so each program is pasted inline between single quotes. None of the programs contains an apostrophe.

Read-only sources: `research/forward_tracker/log.jsonl`, `research/forward_tracker/results.jsonl`, `research/loss_autopsy/legs_all.jsonl`. No SQLite file is touched.

Extract files in this folder are copies of repo data for the Dec 25 slate and can be deleted:

| File | Rows | Content |
|---|---:|---|
| `board_dec25_snapshots.jsonl` | 7,950 | Every pre-tip tracker snapshot for events containing `26DEC25` |
| `board_dec25_last.jsonl` | 747 | Last pre-tip snapshot per leg, plus `first_ask`, `n_snaps` |
| `results_dec25.jsonl` | 741 | Ticker and Kalshi result |
| `placed_dec25.jsonl` | 849 | Dec 25 rows of `legs_all.jsonl` |

## Q1. Build the extracts

```
grep 26DEC25 research/forward_tracker/log.jsonl | jq -c 'select(.logged_at < .tip) | {leg, ticker, side, sport, market, player, teams, tip, threshold, model_p, cal_p, ask, bid, spread, fee, edge, floor, model_floor, gap8, injury, proj_min, logged_at}' > board_dec25_snapshots.jsonl

jq -s -c 'group_by(.leg) | map(sort_by(.logged_at) | (.[-1] + {src: "board", n_snaps: length, first_ask: .[0].ask, first_logged: .[0].logged_at})) | .[]' board_dec25_snapshots.jsonl > board_dec25_last.jsonl

grep 26DEC25 research/forward_tracker/results.jsonl | jq -c '{src: "res", ticker, result, status}' > results_dec25.jsonl

jq -c 'select(.slate_date == "2026-12-25") | {src: "placed", tag, ticker, side, market, player, line, ask, model_p, cal_p, cal_use, spread, result, sport, minutes, actual, l5_min, l10_reach, starter, placed_in_game}' research/loss_autopsy/legs_all.jsonl > placed_dec25.jsonl
```

## Q2. Board join: taken versus passed (report §2.3)

Input: `cat board_dec25_last.jsonl results_dec25.jsonl placed_dec25.jsonl | jq -s -c '<program>'`

```
def mean(f): if length == 0 then null else (map(f) | add / length) end;
def r4: if . == null then null else (. * 10000 | round / 10000) end;
def summ: {n: length, hits: (map(.hit) | add), hit_rate: (mean(.hit) | r4), ask: (mean(.ask) | r4), bid: (mean(.bid) | r4),
  hit_minus_ask: (mean(.hit - .ask) | r4), hit_minus_mid: (mean(.hit - (.ask + .bid) / 2) | r4),
  ev_fee: (mean(.hit - .ask - .fee) | r4),
  flip_ev: (mean(if .hit == 1 then (0 - (1 - .bid)) - 0.07 * .bid * (1 - .bid) else .bid - 0.07 * .bid * (1 - .bid) end) | r4),
  games: (map(.teams) | unique | length), players: (map(.player + .teams) | unique | length)};
(map(select(.src == "res")) | map({key: .ticker, value: .result}) | from_entries) as $res
| (map(select(.src == "placed")) | map({key: (.ticker + ":" + .side), value: 1}) | from_entries) as $pl
| map(select(.src == "board"))
| map(. + {res: $res[.ticker], taken: ($pl[.leg] != null)})
| map(. + {hit: (if .res == null then null elif .res == "scalar" then null elif .res == .side then 1 else 0 end)})
| {board_legs: length, void: (map(select(.res == "scalar")) | length), wide: (map(select(.spread > 0.04)) | length),
   usable: (map(select(.spread <= 0.04 and .hit != null)) | summ),
   taken: (map(select(.spread <= 0.04 and .hit != null and .taken)) | summ),
   passed: (map(select(.spread <= 0.04 and .hit != null and (.taken | not))) | summ)}
```

Side splits, the reconstructed pass reasons and the eligibility proxy add `select` clauses to the same frame:

- reasons: `model_p < 0.80`, `cal_p < 0.75`, `edge < 0.01`, `ask > 0.95`, `ask < 0.70`, `injury` not null and not `"Not listed"`; sole-blocked is `reasons == [g]`.
- eligibility proxy: `model_p >= 0.80 and cal_p >= 0.75 and ask >= 0.70 and ask <= 0.95` and no injury tag.

## Q3. Flag lift table (report §2.4)

Same frame, restricted to usable graded legs, with `$nm` misses and `$nh` hits:

```
def flag(name; f): ($b | map(select(f))) as $f | ($b | map(select(f | not))) as $u
 | {flag: name, n: ($f | length),
    p_flag_miss: (($f | map(select(.hit == 0)) | length) / $nm | r4),
    p_flag_hit: (($f | map(select(.hit == 1)) | length) / $nh | r4),
    resid_flag: ($f | mean(.hit - (.ask + .bid) / 2) | r4),
    resid_unflag: ($u | mean(.hit - (.ask + .bid) / 2) | r4)};
flag("TRAP_GAP_8"; .model_p - .ask >= 0.08), flag("MODEL_LT_ASK_2"; .ask - .model_p >= 0.02),
flag("STEAM_AGAINST_4"; .first_ask - .ask >= 0.04), flag("STEAM_FOR_4"; .ask - .first_ask >= 0.04),
flag("LOW_PROJ_MIN_YES_24"; .side == "yes" and .proj_min != null and .proj_min < 24), flag("YES_SIDE"; .side == "yes")
```

## Q4. Cohort statistics on placed legs (report §2.5)

Input: `jq -s -c '<program>' research/loss_autopsy/legs_all.jsonl`

```
def mean(f): if length == 0 then null else (map(f) | add / length) end;
def r4: if . == null then null else (. * 10000 | round / 10000) end;
def stats: (mean(.hit - .ask)) as $m
 | {n: length, hits: (map(.hit) | add), h: (mean(.hit) | r4), a: (mean(.ask) | r4), r: ($m | r4),
    rho: ((mean(.hit) / mean(.ask)) | log | r4),
    se: (((group_by(.g) | map((map(.hit - .ask - $m) | add) | . * .) | add | sqrt) / length) | r4),
    games: (map(.g) | unique | length), slates: (map(.slate_date) | unique | length)};
map(select(.result == "hit" or .result == "miss"))
| (map(.tag) | unique | length) as $nt
| map(. + {hit: (if .result == "hit" then 1 else 0 end),
           g: (.slate_date + "|" + ((.ticker | split("-") | .[1]) // "x")),
           key: (.slate_date + "|" + .ticker + "|" + .side),
           gl: (.market | test("SPREAD|TOTAL|GAME|spread|total|moneyline")),
           prot: (.market | test("PROT"))})
| (map(select(.ask != null))) as $s
| ($s | group_by(.key) | map(.[0] + {ask: (map(.ask) | add / length)})) as $p
| def coh(name; f): {cohort: name, flag: ($p | map(select(f)) | stats), rest: ($p | map(select(f | not)) | stats),
                     slots_per_ticket: ((($s | map(select(f)) | length) / $nt) | r4)};
  [coh("NBA_PROP_YES_PROT"; .sport == "nba" and .side == "yes" and .prot),
   coh("NBA_PROP_YES_REG"; .sport == "nba" and .side == "yes" and (.gl | not) and (.prot | not)),
   coh("PROP_NO"; .side == "no" and (.gl | not)),
   coh("GAME_LINE"; .gl),
   coh("UNMODELED"; .model_p == null),
   coh("ASK_COPIED"; .model_p != null and (.model_p - .ask) < 0.0005 and (.ask - .model_p) < 0.0005),
   coh("TRAP_GAP_5"; .model_p != null and (.model_p - .ask) >= 0.05),
   coh("MODEL_LT_ASK"; .model_p != null and (.ask - .model_p) > 0.0005),
   coh("IN_GAME"; .placed_in_game == true),
   coh("ASK_LT_80"; .ask < 0.80),
   coh("LOW_L5MIN_YES_22"; .side == "yes" and .l5_min != null and .l5_min < 22),
   coh("EXACT_LOWLINE_NO"; .side == "no" and (.gl | not) and .line != null and .line <= 3)]
```

`se` is the cluster-robust standard error of the mean residual: square root of the sum over games of the squared within-game residual sums, divided by n.

## Q5. Expected survival lift (report §8.4)

Input: one JSON array with, per cohort, `k`, flagged residual `rf`, its SE `sf`, mean ask `af`, `qf = ln(h/a)`, and the same for the rest (`ru`, `su`, `qu`).

```
def r4: (. * 10000 | round / 10000);
.[] | (.ru - .rf) as $d | ((.sf * .sf + .su * .su) | sqrt) as $se
| (0.0004 / (0.0004 + $se * $se)) as $w | (.qu - .qf) as $dq
| {c, z: ($d / $se | r4), w: ($w | r4),
   esl_raw: (((.k * $dq) | exp) - 1 | r4),
   esl_shrunk: (((.k * $dq * $w) | exp) - 1 | r4),
   esl_p10: (((.k * ($dq * $w - 1.2816 * ($w | sqrt) * $se / .af)) | exp) - 1 | r4)}
```

`0.0004` is `τ²` with `τ = 0.02`.

## Q6. Ticket replay with a cohort removed (report §8.5)

Input: `jq -s -c '<program>' research/loss_autopsy/legs_all.jsonl`

```
def r4: if . == null then null else (. * 10000 | round / 10000) end;
def prod: reduce .[] as $x (1; . * $x);
map(select(.result == "hit" or .result == "miss"))
| map(. + {prot: (.market | test("PROT")), gl: (.market | test("SPREAD|TOTAL|GAME|spread|total|moneyline")),
           miss: (if .result == "miss" then 1 else 0 end)})
| (group_by(.tag)) as $t
| def rep(name; f):
    ($t | map({n: length, misses: (map(.miss) | add), d: map(select(f)),
               out_miss: ((map(select(f | not)) | map(.miss) | add) // 0)})
        | map(select(.d | all(.ask != null)))) as $e
    | {cohort: name, tickets: ($e | length), touched: ($e | map(select(.d | length > 0)) | length),
       base_surv: ($e | map(select(.misses == 0)) | length),
       cf_surv: ($e | map(select(.out_miss == 0 and (.n - (.d | length)) >= 2)) | length),
       cf_payout_equiv: (($e | map(select(.out_miss == 0 and (.n - (.d | length)) >= 2) | (.d | map(.ask) | prod)) | add) // 0 | r4)};
  [rep("NBA_PROP_YES_PROT"; .sport == "nba" and .side == "yes" and .prot),
   rep("PROP_NO"; .side == "no" and (.gl | not))]
```

## Known weaknesses

- `legs_all.jsonl` holds 217 of the 534 graded tickets and 213 of them lost.
- Board quotes are last pre-tip snapshots, not the quote at each ticket build.
- The game cluster key is the second segment of the ticker. Slate-level dependence is not modelled.
- `placed_in_game` is false on every Dec 25 row, while the Dec 25 post-mortem counts 18 `live` slots.
