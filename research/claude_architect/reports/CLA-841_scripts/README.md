# CLA-841 scripts (post-mortem pass 3 on the CLA-720 / 752 / 791 teammate-Out and absence family)

Report: `../cla-841_failure_mode_and_post_mortem_review_follow_through_on_report.md`.

Every number came from **inline jq** run by Worker 2 on 2026-12-30 (python3 needs approval in this runner). `pm841.py` mirrors the programs and was **not executed**; run `python3 -I <abs path>/pm841.py --selftest` first. No SQLite file, `-wal`/`-shm`, protected app or network call was used. No Dec 27+ outcome was read: the base panel ends on Dec 26, the NHL absences filter `d <= "2026-12-26"`, the NCAAB absences end on Dec 23.

`R` = `/workspace/master-betting/research/claude_architect/reports`, `S` = `R/CLA-841_scripts`.

## Inputs (read-only)

| File | Use |
|---|---|
| `R/CLA-773_scripts/j773.jsonl` | 10,953 graded placed ticket-legs on 277 tickets, Dec 3–26: `y`, ask `a`, bid `b`, placer mid `mid453`, stake, `unit`, `cls` |
| `R/CLA-791_scripts/nhl_abs791.jsonl` | NHL team-games with TOI-weighted top regulars absent (oracle, from the box) |
| `R/CLA-752_scripts/ncaab_legs752.jsonl` | NCAAB game-level absent regulars (`na`, `amax` = largest absent prior mpg), via game token |
| `R/CLA-708_scripts/j708n.jsonl` | NBA placed props × stamped ESPN Out/Doubtful news: `tm`, `tmN`, `tmA` (age, min), `tmK`, `opN` |
| `data/real_kalshi_combos.jsonl` | fill payout check only (`combos841.jsonl`); only 1 ticket had a clean single fill with stake, so dollar figures use the posted multiplier |

## Outputs

| File | Rows | What |
|---|---:|---|
| `nhl841.jsonl` | 2,018 | Placed NHL legs × own/opp/game top absences (`own`, `opp`, `gtop`, `gtoi`, `owntoi`, `self`, player key `pk`) |
| `ncaab841.jsonl` | 1,162 | Placed NCAAB legs × `na`, `amax`, `big` (amax ≥ 30), `small` (25–30) |
| `p841.jsonl` | 10,953 | Combined panel: base fields + `nhl{}` / `ncaab{}` / `nba{}` objects. **Overwrites** an undocumented scratch file of the same name from an earlier interrupted attempt |
| `combos841.jsonl` | — | `{t, stake, mp, pa}` from KXMVE fills (payout check) |
| `multiple_testing_ledger.jsonl` | 10 rows, 77 looks | 0 promoted |
| `pm841.py` | — | Prototype (not executed), 7 self-test asserts |

## Program shapes

1. **nhl841.** `cat nhl_abs791 j773 | jq -n -c 'reduce inputs …'`. Key `d|team`. Kalshi game token → two codes by trying a 3+3 then 2+3/3+2 split against the 32 Kalshi codes; map `LA→LAK, NJ→NJD, SJ→SJS, TB→TBL`. Leg team = the code that ticker segment 3 starts with (longest). Player key = API code + rest of segment 3 with trailing digits stripped. `own`/`opp` = number of `abs[]` with `top==true`.
2. **ncaab841.** `cat ncaab_legs752 j773 | jq -n -c 'reduce …'`, game map keyed by ticker segment 2 (the game token); `na`/`amax` are game-level (1 of 712 games has two values).
3. **p841.** `cat nhl841 ncaab841 j708n j773 | jq -n -c 'reduce …'`, branch on `has("gtop")`, `has("big")`, `has("tmNew")`, join on `ticket|tk`.
4. **Leg cells.** Unique contracts (`group_by(d|tk|sd)`, first row), residual `y − a`, game-clustered SE × √(G/(G−1)).
5. **Ticket counterfactual.** Per ticket: n legs, M misses, k flagged, mx flagged misses. Rescued = M > 0 and mx = M. Placebo = Σ Π_{i<M} (k−i)/(n−i). Swap = Π_{flagged} price if mx = M (flagged legs replaced by unflagged legs hitting at their price).
6. **Walk-forward.** Dates sorted, 3 warm-up. Offset = clamp(r·G/(G+30), ±0.05) from flagged contracts with d < D; p′ = clip(p + off·dir, 0.01, 0.995); p = mid, else ask. NCAAB dir = +1 for NO, −1 for YES.

## Traps

- **NJ–OTT, Dec 3 (`2026-12-03|NJD`, `|OTT`) has an empty skater list in `nhl_abs791`**: all 10 top regulars "absent" on both teams, and 14 placed points-NO contracts (16 ticket-legs) look self-absent. Exclude `own == 10 or opp == 10`. Any oracle absence join needs a "≥ 18 skaters dressed" guard.
- `j773.mid453` is null on some rows; use `mid // a`.
- `real_kalshi_combos.jsonl` stake is null on 48 matched tickets; do not compute fill efficiency from it.
- jq: `{k:.[0].sport+"|"+…}` needs parentheses around the concatenation inside an object constructor.
