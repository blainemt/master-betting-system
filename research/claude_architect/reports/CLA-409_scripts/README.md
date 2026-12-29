# CLA-409 scripts: NFL-04 post-mortem (time to throw vs opponent pressure)

Written 2026-12-27 (PT). Research and shadow only. Report: `../cla-409_failure_mode_and_post_mortem_review_time_to_throw_vs_opponen.md`.

Nothing here opens a database, calls a trading API or edits production code. **Holdout:** the ticket extract drops every ticket that holds any leg dated 26DEC27 or later before the outcome fields are used. (An earlier draft of the extract, overwritten within the same minute, had no such filter and was used only for a series/date count. No Dec 27 outcome was read or used.)

## State

| Piece | State |
|---|---|
| jq passes E1, E2, C1 to C6 below | **Executed** inline in this session (`jq -f` and `python3` are refused in the parallel runner) |
| `c1_ticket_counterfactuals.jq` | Copy of the C1 inline body, not run as a file |
| `postmortem_nfl04.py` | **Not executed.** Standard-library port of E2, C1, C2b, C6 and the shadow writer, with `--selftest`. Desk-checked; first job is `python3 postmortem_nfl04.py --selftest` |

## Files

| File | Rows | What it is |
|---|---:|---|
| `nfl_tickets_raw.jsonl` | 208 | E1: graded tickets (`row_type = leg_grades`, `graded_complete = true`) with ≥1 `KXNFL` leg and no leg dated ≥ 26DEC27 |
| `tickets_enriched.jsonl` | 208 | E2: each ticket leg joined to its CLA-220 tag row (via `CLA-315_scripts/nfl_graded_legs.jsonl`, key ticker + side) |
| `leg_cells.jsonl` | 34 | C2: unique-leg calibration cells vs ask, game-clustered z |
| `results_cla409.json` | 1 | All printed outputs (C1, C3, C4, C5) copied verbatim |
| `postmortem_nfl04.py` | | Prototype (unexecuted) |

## Run (paste bodies inline in the runner; `-f` works elsewhere)

R = `/workspace/master-betting`, D = `$R/research/claude_architect/reports/CLA-409_scripts`, P = `$R/research/claude_architect/reports/CLA-315_scripts`.

**E1 ticket extract**
```
grep leg_grades R/data/real_kalshi_combos.jsonl | jq -c 'def dk: (split("-")[1] // "") as $s | ($s[0:2]) + ({"JAN":"01","FEB":"02","MAR":"03","APR":"04","MAY":"05","JUN":"06","JUL":"07","AUG":"08","SEP":"09","OCT":"10","NOV":"11","DEC":"12"}[$s[2:5]] // "99") + $s[5:7]; select(any(.legs[]?; .market_ticker|startswith("KXNFL"))) | select(.graded_complete == true) | select(all(.legs[]; (.market_ticker|dk) <= "261226")) | {t:.ticker, r:.ticket_result, n:.n_legs, h:.n_hit, m:.n_miss, v:.n_void, g:.graded_at, src:(.placement_sources[0].name // null), maxd:([.legs[].market_ticker|dk]|max), legs:[.legs[]|{tk:.market_ticker, side, o:.outcome, ask:.side_ask, ser:.series, sp:.sport_from_series}]}' > D/nfl_tickets_raw.jsonl
```

**E2 enrichment** (note: use `if $g==null then null else $g.svh end`, not `$g.svh // null`, which turns `false` into `null`)
```
cat P/nfl_graded_legs.jsonl D/nfl_tickets_raw.jsonl | jq -s -c 'def fam: if test("PASS") then "qb" elif test("RSH|RRYDS") then "rush" elif test("REC") then "rc" elif test("KXNFLTD") then "td" elif test("KXNFL") then "gm" else "oth" end; (map(select(has("legs")|not))|map({key:(.tk+"|"+.side), value:.})|from_entries) as $G | .[]|select(has("legs")) | . as $T | {t, r, n, h, m, v, maxd, legs:[.legs[] | ($G[.tk+"|"+.side]) as $g | {tk, side, o, ask, prot:(.ser|test("PROT$")), fam:(.ser|fam), d:(.tk|split("-")[1][0:7]), off:(if $g==null then null else $g.off end), st:(if $g==null then null else $g.st end), svh:(if $g==null then null else $g.svh end), hold:(if $g==null then null else $g.hold end), dpr:(if $g==null then null else $g.dpr end), timing:(if $g==null then null else $g.timing end)}]}' > D/tickets_enriched.jsonl
```

**C1 leg-rule ticket counterfactuals**: body in `c1_ticket_counterfactuals.jq` (run with `jq -s -c '<body> | .[]' D/tickets_enriched.jsonl`). Note C1 was run before the E2 `false`→`null` fix; only `svh` was affected and only R2/R3 read it, with `== true`, so C1 outputs are unchanged by the fix.

**C1b K4 / cap-2 ticket counterfactuals**
```
jq -s -c 'def yt: ((.fam=="qb" or .fam=="rc") and .side=="yes" and .off!=null); def k4: reduce (sort_by(-(.ask // 0))[]) as $l ({keep:[], rem:[]}; if ([.keep[]|select(.fam=="qb")]|length)>=1 then .rem += [$l] elif $l.fam=="qb" then (if (.keep|length)==0 then .keep += [$l] else .rem += [$l] end) elif (.keep|length) < 2 then .keep += [$l] else .rem += [$l] end) | .rem; def cap2: sort_by(-(.ask // 0)) | .[2:]; def run($name; f): [ .[] | . as $T | ([$T.legs[]|select(yt)] | group_by(.off) | map(f) | add // []) as $X | {m:$T.m, touched:(($X|length)>0), rh:($X|map(select(.o=="hit"))|length), rm:($X|map(select(.o=="miss"))|length), xa:[$X[]|select(.ask!=null)|{y:(if .o=="hit" then 1 else 0 end), ask}]} ] as $R | ($R|map(.xa[])) as $XA | {rule:$name, tickets_touched:($R|map(select(.touched))|length), removed:($R|map(.rh+.rm)|add), saved_misses:($R|map(.rm)|add), passed_winners:($R|map(.rh)|add), flipped:($R|map(select(.m>0 and .rm==.m))|length), to_one_miss:($R|map(select(.m>1 and (.m-.rm)==1))|length), with_ask:($XA|length), hit_with_ask:(($XA|map(.y)|add)/($XA|length)*1000|round/10), mean_ask:(($XA|map(.ask)|add)/($XA|length)*1000|round/10)}; run("R12_K4_qb_hub_caps"; k4), run("R13_offence_cap2"; cap2)' D/tickets_enriched.jsonl
```

**C2 unique-leg cells** (`leg_cells.jsonl`): helper `cell($name; f)` computes n, games, hit, mean ask, gap, game-clustered SE = sqrt(Σ_g (Σ_g(y−ask) − gap·n_g)²)/n, z, Brier of the ask; over `P/nfl_graded_legs.jsonl` filtered to `ask != null`. Cells: side × `*PROT` × ask band; YES 80c+ split by `svh`, `dpr ≥ 1`, `hold ≥ 1`, `hold ≤ −1`, `NO_QB_HISTORY`, family; NO 80c+ splits.

**C3 walk-forward** (unique YES legs, ask ≥ 0.80): dates sorted as YYMMDD; for each date with ≥ 20 earlier legs, shift = Σ(y − ask)/(n + 20) over earlier legs of the same cell, p = clamp(ask + shift, 0.01, 0.99). Cells: m1 global, m2 `dpr ≥ 1`, m3 `hold ≥ 1`, m4 `*PROT` and ask < 0.96, m5 `*PROT`. Paired Brier difference vs ask, game-clustered t.

**C4** instance-weighted (ticket-leg rows) hit vs ask for the C1b K4 removed/kept split and the tag cells. **C5** per-offence breakdown of the four worst games. **C6** failure-mode classifier on the 153 unique missed QB/receiver legs (first match wins): FM3 player NO ceiling → FM1 offence collapse (offence-game with ≥ 3 unique YES legs, ≥ 3 misses, ≥ 1 QB miss) → FM2 `*PROT` < 96c → FM4 no ask → FM5 pressure tag (`svh` or `dpr ≥ 1`) → FM6 isolated.

## Golden values

- E1: 208 tickets, 6,831 ticket legs (2,428 NFL), 1,296 misses; misses by family qb 52, rc 222, rush 86, td 131, game lines 154, other sports 651. Max leg date 261226.
- C3: n 103 legs, 19 games, 11 test dates; Brier(ask) 0.17575; m1 −0.00616 (t −0.81), m2 −0.00673 (−0.82), m3 −0.00902 (−0.83), m4 −0.00794 (−0.81), m5 −0.00663 (−0.67).
- C6: FM1 41, FM2 7, FM3 43, FM4 36, FM5 9, FM6 17 (153). Pressure-tagged: 50 of 153 misses vs 219 of 688 legs.

## Traps

- `ticket_result` for a single-leg ticket is the market result, not win/loss: five `r = "yes"` singles were NO legs that lost. Use `n_miss` for ticket outcome.
- `jq … > file` after `cd` is refused; use absolute paths with no `cd`. `/tmp` redirects were refused too.
- Ticket legs repeat across tickets (142 unique YES 80c+ legs sit in 381 ticket-leg rows). Unique-leg and instance-weighted cells can disagree in sign (heat cell: +0.7 pp unique, −11.1 pp instance-weighted), because one bad game's legs were copied onto many tickets.
