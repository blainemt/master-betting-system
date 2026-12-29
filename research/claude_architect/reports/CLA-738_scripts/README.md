# CLA-738 scripts

All passes ran as inline one-line `jq` programs (python3 needed approval in this runner). R = `/workspace/master-betting/research/claude_architect/reports`.

| File | Rows | What |
|---|---:|---|
| `j738.jsonl` | 10,953 | j650 placed legs (Dec 3–26) + CLA-708 news fields `tmN`, `tmA`, `tmNew`, `T` joined on `ticket|tk` |
| `prot738.jsonl` | 1,892 | placed NBA *PROT floors with `selfMin` (own as-of minutes), `outMax` (max as-of minutes of absent teammates on qualifying CLA-646 runs), `outN`, `outKnown`, stat `st` |
| `wave_audit_hist.jsonl` | 277 | `cla738.wave_audit.v1` rows for every historical ticket |
| `stage_wave_v1.jq` | 1 line | wave audit stage (run with `jq -s -c '<body>' j738.jsonl`) |
| `multiple_testing_ledger.jsonl` | 5 | 50 looks; 224 cumulative |

## Passes

1. **Join** (`j738.jsonl`): `cat R/CLA-708_scripts/j708n.jsonl R/CLA-650_scripts/j650.jsonl | jq -n -c 'reduce inputs as $r ({N:{},L:[]}; if ($r|has("tmN")) then .N[$r.ticket+"|"+$r.tk] = $r else .L += [$r] end) | .N as $N | .L[] | . as $l | ($N[$l.ticket+"|"+$l.tk] // {}) as $n | {ticket,tag,d,ts,tk,sd,sport,cls,game,y,p2,a,b,mid,qc,lead,prot,tmN:($n.tmN // null),tmA:($n.tmA // null),tmNew:($n.tmNew // null),T:($n.T // null)}'`
2. **Ticket counterfactual + placebo** (report §3): rule defs `G708: (.sport=="ncaab") or (.cls=="STD_PROP_YES") or (.sport=="nfl" and .lead!=null and .lead<0)`; `R96: (.cls=="PROT_FLOOR_YES" and (.p2==null or .p2<0.96))`; `WID: ((.qc // "")!="TIGHT")`; `S7: (.cls=="PROT_FLOOR_YES" and (.tmN // 0)>0)`; `INP: (.lead!=null and .lead<0)`. Placebo `def pr($n;$k;$m): if $m>$k then 0 else reduce range(0;$m) as $i (1; . * (($k-$i)/($n-$i))) end` per ticket with n legs, M misses, k flagged. Halves split on ticket first-leg date `< 2026-12-16`.
3. **Near-miss list** (§4.1): `group_by(.ticket) | map(select(misses<=2))`, shared contracts via `group_by(.tk)` of missed tickers.
4. **Reuse calibration** (§4.3): `group_by(.d + "|" + .tk)`; bucket by distinct tickets 1 / 2 / 3–5 / 6+; game-clustered SE.
5. **Swap counterfactual** (§5): per Dec 16–26 ticket, `pq = q^NR` if the only misses are R96 legs; multiplier divisor `prod(q/p2)` over R96 legs; q ∈ {0.965, 0.98}.
6. **Minutes join** (`prot738.jsonl`, §6): `cat R/CLA-646_scripts/nba_out_events.jsonl R/CLA-058_scripts/pg2.jsonl R/CLA-708_scripts/j708n.jsonl | jq -n -c` with pg2 key = first initial + surname letters (uppercase), key match by mutual `startswith`, as-of = mean of the last ≤ 10 `min` values with game `ts < T − 6 h` (min 3 games). Teammate runs follow CLA-708 (`e ≤ T`, `e ≥ T − 24 h`, `run_end ≥ T − 6 h`, not self).
7. **Cells** (§6.1–6.3): band 0.85–0.97, `group_by(.tk) | map(min_by(.T))` FIRST, then classify; residual `y − p2`; SE clustered by game.
8. **Walk-forward** (§6.3): CLA-708 §4.3 program with the cell `tmN>0 and (st=="AST" or st=="PTS")`; offset = Σ(y − p2) on prior dates / (n + 50); clip 0.01–0.995.
9. **Pool supply** (§6.4): `shadow_v3_pools.jsonl` rows with `delay_min==0`, `cls=="PROT_FLOOR_YES"`, `side=="yes"`, `phase_place=="pregame"`, sport not NCAAB, mid 0.96–0.99; per pool counts, distinct players among non-BLOCK, S708-1 note share.
10. **Wave audit** (§8.2): `stage_wave_v1.jq` body inline, slate = min leg date per ticket.

## Checks

- j738: 277 tickets, 4 winners, median 35 legs; ticket|tk keys unique in both inputs.
- Contract-first S708-1 cell reproduces CLA-708 exactly: 135 contracts, −3.9 (SE 2.7); no-news 313, −1.2.
- Wave audit: 277 rows; REBUILD_R96 104, DIVERSIFY_W1 33, OK 140; W1 true on 47.
