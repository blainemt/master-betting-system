# CLA-455 scripts: post-mortem of the marginal effect of adding one leg

Report: `../cla-455_failure_mode_and_post_mortem_review_marginal_effect_of_addin.md`

All numbers come from inline single-line `jq` programs run from the repo root on 2026-12-27 (PT). `cla455_marginal_add_gate.py` was **not executed** (the runner needs approval for `python3`). Run its self-check with `python3 -I research/claude_architect/reports/CLA-455_scripts/cla455_marginal_add_gate.py` on a machine where Python is allowed.

No database, network, order or RFQ endpoint was touched. No result for games on or after 2026-12-27 was opened.

## Inputs (existing extracts, read-only)

- `R/CLA-176_scripts/tl.jsonl`: 16,465 graded ticket-legs, 527 tickets, Sep 23 – Dec 25. 383 tickets have every leg priced and graded.
- `R/CLA-266_scripts/stage_c_loo_2026-12-26.jsonl`: 1,449 Dec 26 ticket-legs, 34 tickets (ask, class, outcome; no stake).
- `R/CLA-182_scripts/panel.jsonl`: 31,103 tracker-universe legs, Dec 3–25 (ask, mid, outcome), used for the placed-against-passed comparison.

`R` = `research/claude_architect/reports`.

## Outputs

| File | Rows | Content |
|---|---|---|
| `cf_tickets.jsonl` | 2,298 | 383 tickets × 6 drop rules (R0–R5): kept legs, won, price model, return |
| `loo_legs.jsonl` | 13,076 | Leave-one-out record for every priced ticket-leg: `sole_miss`, `ret_with`, `ret_without`, ask-implied `edv` |
| `greedy_grid.jsonl` | 36 | 18 greedy rebuild arms × 2 eras |
| `multiple_testing_ledger.jsonl` | 17 | Every variant tested in this brief |

## Price model (used for all dollar columns)

`P` = stake / contracts (what was paid per contract, fee included); `A` = product of asks on the ticket; `A_k` = product of the kept legs.
If `P >= A`: `P' = A_k + (P − A)` (the ticket's own additive dollar floor, CLA-266). Otherwise: `P' = A_k · P / A`.
Sensitivity columns: fair (`P' = A_k`) and 7% markup (`P' = A_k / 0.93`).

## Key programs (paste between single quotes; each is one line)

Greedy rebuild (the `build` function used for `greedy_grid.jsonl`):

```
def build($cap; $K; $comp): reduce .[] as $l ({legs:[], gc:{}}; if (.legs|length) >= $K then . elif ($comp and ($l|bad)) then . elif ((.gc[$l.g] // 0) >= $cap) then . else .legs += [$l] | .gc[$l.g] = ((.gc[$l.g] // 0) + 1) end) | .legs;
```

with legs sorted by descending ask, and `def bad: (.sp == "cbb") or ((.cls == "PROT_YES" or .cls == "PLAYER_YES_STD") and .a < 0.96);`.

Veto classes (first match wins): `V1` ask < 0.80, `V2` sport `cbb`, `V3` class `PLAYER_NO`, `V4` class `PROT_YES` or `PLAYER_YES_STD` with ask < 0.96. Dec 26 uses `NO_CEIL` for `V3` and `YES_PROP` for standard YES props.

Add-k curve: legs sorted by descending ask, prefix of length k = 1…40, `s` = all prefix legs hit, `p` = product of prefix asks, ratio = Σs / Σp by k bucket.

Slate-clustered z: per slate residual `r_d = wins_d − Σ p`, `z = Σ r_d / sqrt(Σ r_d²)`.

## Golden values

1. Priced tickets Sep 23 – Dec 25: 383; wins 7; ask-implied 14.08; staked $578.80; returned $59.06. One-miss tickets 35 (30 distinct missed legs).
2. Dec 26: 34 tickets, 2 wins, ask-implied 2.80, 5 one-miss tickets behind 3 legs.
3. Veto arm Dec 1–25: 92 tickets, 668 legs, 53 wins vs 48.41; ask-matched control 56 vs 60.80.
4. V2+V4-only arm Dec 1–25: 200 tickets, 24 wins vs 18.53; control 21 vs 31.37. Sep–Nov: 16 vs 20.95; control 22 vs 25.29.
5. `cap1_K10_askonly`: Sep–Nov 67 vs 67.5; Dec 1–25 99 vs 96.5; Dec 26 29 vs 20.57; median posted 2.2x (Dec).
6. Actual tickets, slate-clustered z Dec 1–25: −2.53 (17 slates, 1 positive).

## Traps

- `tl.jsonl` classes MLB props as `TEAM_YES` (CLA-266 trap); no MLB legs are on priced tickets after October, so no December number changes.
- Ticket-legs repeat across tickets; count unique `(date, leg)` before reading a leg hit rate. Prefix rows of one ticket overlap; use slate-clustered z, not row z.
- Counterfactual tickets use only the legs that were actually placed. Passed pool legs are compared separately (`CLA-182_scripts/panel.jsonl`).
