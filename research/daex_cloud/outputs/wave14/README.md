# Wave 14 harvest — Lanes 41–44

Harvested Dec 28, 2026, about 8:30 AM PT. Local copies only. No git push.
Lanes 42–44 were rebuilt from the saved cloud chat transcripts (write/edit events, plus the Lane 43 shell heredocs) and regenerated JSON by rerunning the lane scripts. Lane 41 was harvested earlier, about 6:44 AM PT.

| Lane | Chat | Provider | Tests | Commit | Harvest |
|---|---|---|---|---|---|
| 41 Reconcile Lane 37 reachability | d99e40b1 | claude | 17/17 | none (shared worktree) | lane41/ |
| 42 Guard holes NaN stake and *PROT | dc89a570 | opencode | 17/17 | none (shared worktree) | lane42/ |
| 43 Fill/fair floor and GB-145 16-leg conflict | d99e40b1 | claude | 15/15 | none (shared worktree) | lane43/ |
| 44 MLB TTO quick-hook rules (CLA-353) | 1268827b | opencode | 16/16 | edf9aaf39fad2eaf615f4420862422286959009f | lane44/ |

Wave 14 local tests: 65/65 pass (17+17+15+16).

## Findings (synthetic only)
- Lane 42: Lane 37 guard findings reproduced 4/4, zero disputed. stake=float('nan') bypasses the Lane 33 exposure cap in 21/21 feasible cells. Lowercase side="yes" and a missing side are accepted without *PROT. Lane 34/38 eligibility gates already reject those malformed inputs.
- Lane 43: Lane 37 fill/fair point reproduces: 11 of 21 routed cells fall below .60 under the penalised model, and 0 of 21 under independence. Net-of-fee basis gives 13 below .60. All 21 Lane 33 routes exceed 16 legs and are vetoed by the CLA-304 leg cap. Disputed only the location of the joint floors: they are in the CLA-305 booster table, not in evaluate_gb145.
- Lane 44: synthetic MLB TTO quick-hook rule engine, 16/16. outputs/lane31/ was not on that computer, so no dispute against Lane 31. Holdout dates from 2026-12-27 onward are rejected. No real edge claimed.
