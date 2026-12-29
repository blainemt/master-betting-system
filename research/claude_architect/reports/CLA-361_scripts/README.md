# CLA-361 scripts: leg-selection rules from the marginal effect of adding one leg

Worker 7, 2026-12-27. Every number in the report came from single-line inline `jq` programs run on files already on disk. `python3` is refused in this runner, so the Python in the report is a spec and has **not been executed**. No database was opened. No result for a game dated December 27 or later was read.

## Files

| File | Rows | Built from | Content |
|---|---|---|---|
| `wf_floor_by_day.jsonl` | 61 | `CLA-079_scripts/obs.jsonl` | Walk-forward dollar floor `f` per placement day: median of `P − A` over all-core fills at 20x posted or more on strictly earlier days. Matches CLA-266 (0.001525 entering Dec 27). |
| `tickets.jsonl` | 162 | floor file + `obs.jsonl` + `CLA-176_scripts/tl.jsonl` | Fully priced, fully graded core-sport tickets placed Nov 30 – Dec 26 with a recorded fill price `P`: legs in submitted order (`i`), ask, outcome, class, same-game count `kg`, stake, target, walk-forward `f`. 5,784 ticket-legs, 16 placement days. |
| `prune_replay.jsonl` | 162 | `tickets.jsonl` | Per ticket: five pruning orders (H highest ask first, POS last-submitted first, SG most same-game first, PROT protected first, LOW lowest ask first) under the walk-forward floor; kept legs, modeled paid multiple, realized win, expected survival at ask and at ask − 1c. |

## Programs (paste inline; `jq -f` is refused)

1. Floor by day (exact body): `jq -s -c '[.[] | select(.day != null and .A != null and .P != null and .all_core == true and (1/.A) >= 20) | {d: .day, x: (.P - .A)}] as $r | (([range(1;31)] | map("2026-11-" + (if . < 10 then "0" else "" end) + tostring)) + ([range(1;32)] | map("2026-12-" + (if . < 10 then "0" else "" end) + tostring))) | map(. as $D | ($r | map(select(.d < $D) | .x) | sort) as $xs | {d: $D, n: ($xs | length), f: (if ($xs|length) > 0 then $xs[(($xs|length)/2|floor)] else null end)}) | .[]' CLA-079_scripts/obs.jsonl > CLA-361_scripts/wf_floor_by_day.jsonl` (use absolute paths on both sides).
2. Ticket join: `cat wf_floor_by_day.jsonl obs.jsonl CLA-176_scripts/tl.jsonl | jq -n -c 'reduce inputs as $r ({o:{},t:{},f:{}}; if ($r|has("tk")) then .t[$r.tk] += [$r] elif ($r|has("ticker")) then .o[$r.ticker] = {...} else .f[$r.d] = $r.f end) | ...'`; keeps tickets whose leg count equals `n`, every ask non-null and positive, every outcome 0 or 1, placement date Nov 30 – Dec 26, and a fill price.
3. Prune replay (walk-forward floor): greedy single pass over the ordered legs; drop a leg if `A/a + f <= P/0.95` (modeled paid multiple stays at 95% or more of the actual fill multiple).
4. Prune replay (own-quote residual): same, with `f_t = P − A` from the ticket's own fill (known at RFQ time, before acceptance).
5. Target prune: tickets with a numeric target; `A* = 1/(0.95·T) − f`, `T` replaced by `0.95/f` when `1/T <= f`.
6. Leg-level gaps: by ask band, submitted-position quartile, class, same-game count; date-clustered SE `sqrt(D/(D−1)·Σ_d (s_d − n_d·m)^2)/N`.
7. Unique-leg reuse: group ticket-legs by (placement day, ticker); `r` = tickets carrying the leg; reuse contrast ex-NCAAB with a date-clustered SE of the difference.
8. Band drag on the tracked panel `CLA-103_scripts/panel_trk.jsonl`: ask 0.70–0.995, mid present, `ask − mid <= 0.025`; per band `kappa_real = ln(mean ask)/ln(hit)` and `drag_per_lnX = ln(hit/ask)/ln(1/ask)`; folds split at Dec 14; NCAAB reported separately.
9. Walk-forward band offset: for each test day from the 4th, offset = Σ(y − mid)/(n + 100) on earlier days for 95–98c and 98c+ separately; Brier of `mid + offset` against `mid` on that day.
10. Dabble calibration: `CLA-088_scripts/legs_all.jsonl`, `size == 16`, graded, `pf` present: by `pf` band, league, side; hits per complete slip.

## Golden values

- Tickets 162, ticket-legs 5,784, wins 2, expected wins at ask 5.71, at ask − 1c 4.95.
- Own-quote prune: 193 legs dropped (3.3%), they hit 180 (93.3%) at mean ask 0.936; wins 2 → 2.
- Reuse contrast ex-NCAAB: single-use legs +0.7 pp vs ask (n 1,428), reused legs −2.2 pp (n 950), difference −2.9 pp, SE 1.7, 11 days.
- Tracked panel ex-NCAAB `kappa_real`: 70–80c 1.03, 80–85c 0.95, 85–90c 0.97, 90–95c 0.95, 95–98c 0.77, 98c+ 0.31.
- Walk-forward offset Brier (×1e4 paired difference vs mid): 95–98c +1.06 (worse), 98c+ −2.61 (7 of 12 days better).
- Dabble: 1,040 legs on 67 slips, mean `pf` 0.663, hit 0.650; 49 complete slips, none 16 of 16, best 15.
