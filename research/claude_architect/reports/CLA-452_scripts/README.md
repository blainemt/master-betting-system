# CLA-452 scripts and extracts (by-sport failure-mode review)

All numbers in the report come from inline `jq` programs run from `/workspace/master-betting`. Python and DuckDB were not available in the parallel runner. `by_sport_shadow.py` is an untested prototype that was never run.

No SQLite database was opened. Every input is a JSONL file, and every game is dated Dec 26, 2026 or earlier. No Dec 27+ result was read.

| File | Source | What it holds |
|---|---|---|
| `tickets.jsonl` | `research/loss_autopsy/legs_all.jsonl` | 224 placed Kalshi tickets (Dec 1–25), one row per ticket with legs `{t, sd, sp, cls, a, r, mk}`; `cbb` renamed `ncaab` |
| `res_placed_cells.jsonl` | `CLA-295_scripts/wf_plc.jsonl` (`kind=="leg"`) | Unique placed legs by sport × class × side: hit, ask, hit−ask (pp), game-clustered z, Brier at ask; sub-panels for ask 85+, 90+, games ≤ Dec 15 and games after Dec 15 |
| `res_placed_bands.jsonl` | same | `*PROT` YES by ask band (lt90 / 90–96 / 96+); 85c+ game lines by sport, series group and side; NO ceilings by ask band; YES legs by band |
| `res_rules_wf.json` | same | Candidate fixes F1 (PROT under 96c), F3 (tail-total NO 85c+), spread NO 85c+, NO ceilings 85c+, std YES, game-line YES 90c+, each split early (≤ Dec 15) and late (Dec 16–26) |
| `res_offered_cells.jsonl` | `CLA-103_scripts/panel_trk.jsonl` | Offered tracker legs at ask 0.85–0.99 (Dec 3–25) by sport × family × side: hit vs ask and mid, Brier for ask, mid and cal_p, model-filter split (`cal_p < ask` against `cal_p ≥ ask`) |
| `res_ticket_sport.json` | `tickets.jsonl` | By sport: ticket-legs, misses, expected misses at the ask, one-miss tickets; drop-cell rescue counts |
| `res_ticketleg_cells.jsonl` | `tickets.jsonl` | Ticket-leg value factor `VF = Σy/Σask` and log-EV drag per ticket by sport × class (PROT split at 96c) |
| `res_reuse.json`, `res_reuse_split.json` | `tickets.jsonl` | Hit−ask by number of tickets that carried the same leg (1, 2–3, 4–6, 7+), with and without sub-96c PROT, by period and by sport |
| `res_ticket_fix_replay.json` | `tickets.jsonl` | Replay of the fixed rule set (drop sub-96c `*PROT` YES and NCAAB legs): clean tickets, at most one miss, expected clean count at the ask, median multiple, gross dollars back at 1/Πask |
| `res_dabble_sport.json` | `CLA-088_scripts/legs_u.jsonl` (`in16==true`) | Graded Dabble 16-leg slip legs by sport, side, stat and period, compared with the logged `pf` probability and Dabble no-vig `q` |
| `by_sport_shadow.py` | — | Shadow-writer prototype (schemas in report §9) |

## Conventions

- **Game-clustered z.** Residual `r = y − ask`. The z is `mean(r) / (sqrt(Σ_g R_g²) / n)`, where `R_g` is the sum of `r` over game `g` (`gk` in `wf_plc`, `g` in `panel_trk`). Where every leg in a cell hit, this z is degenerate. In that case the report gives the exact binomial tail instead.
- **Class** is taken from the series prefix. `PROT` gives `prot_floor_yes` or `prot_no`. Any of `GAME`, `SPREAD`, `TOTAL`, `WINMARGIN`, `1H`, `1Q` or `ML` gives `game_line`. Other NO legs are `prop_no_ceiling` and other YES legs are `std_prop_yes`.
- **Held-to-settlement outcome.** Ticket results use `ticket_n_missed`, never `ticket_won`, because three "wins" were cash-outs (see memory note `loss-autopsy-ledger-traps`). The fully priced subset is 215 tickets.

## Key programs (single line each; paste inline)

Placed cells (writes `res_placed_cells.jsonl`):
```
jq -s -c 'def st: (length) as $n | (map(.y - .a)|add/$n) as $d | (group_by(.gk)|map(map(.y - .a)|add)) as $G | {n:$n,G:($G|length),hit:((map(.y)|add/$n)*1000|round/1000),ask:((map(.a)|add/$n)*1000|round/1000),d_pp:($d*1000|round/10),z:(if ($G|map(.*.)|add)>0 then ($d/(($G|map(.*.)|add|sqrt)/$n))*100|round/100 else null end),brier:((map(pow(.y - .a;2))|add/$n)*10000|round/10000)}; map(select(.kind=="leg" and .a!=null))|group_by([.sp,.cls,.sd])|map({k:"\(.[0].sp)|\(.[0].cls)|\(.[0].sd)"} + st + {a85:(map(select(.a>=0.85))|if length>0 then st else null end), a90:(map(select(.a>=0.90))|if length>0 then st else null end), early:(map(select(.d<="2026-12-15"))|if length>0 then st else null end), late:(map(select(.d>"2026-12-15"))|if length>0 then st else null end)})|.[]' research/claude_architect/reports/CLA-295_scripts/wf_plc.jsonl
```

Ticket table (writes `tickets.jsonl`):
```
jq -s -c 'def cls: (.ticker|split("-")[0]) as $s | if ($s|test("PROT")) then (if .side=="yes" then "prot_floor_yes" else "prot_no" end) elif ($s|test("GAME|SPREAD|TOTAL|WINMARGIN|1H|1Q|ML")) then "game_line" elif .side=="no" then "prop_no_ceiling" else "std_prop_yes" end; group_by(.combo)|map({tk:.[0].combo,tag:.[0].tag,d:.[0].date,n_legs:.[0].ticket_n_legs,n_rows:length,n_missed:.[0].ticket_n_missed,won:.[0].ticket_won,legs:map({t:.ticker,sd:.side,sp:(if .sport=="cbb" then "ncaab" else .sport end),cls:cls,a:.ask,r:.result,mk:.market})})|.[]' research/loss_autopsy/legs_all.jsonl
```

The remaining programs follow the same pattern: the same `st` helper with game clustering, grouped by the keys that appear in each output file. They are not copied here verbatim. To rebuild them, use the field names in each output row. Unique legs come from `wf_plc` with `kind=="leg"`, offered legs from `panel_trk` with `a` in [0.85, 1) and non-null `m` and `c`, and the ticket passes use `tickets.jsonl` restricted to fully priced tickets. For the fix replay, a leg is "bad" if `(.cls=="prot_floor_yes" and .a<0.96) or .sp=="ncaab"`. A ticket counts as rescued if all its misses are bad legs. Its counterfactual return is `1/Π(ask)` over the non-bad legs that hit.
