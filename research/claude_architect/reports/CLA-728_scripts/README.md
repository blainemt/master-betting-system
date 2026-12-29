# CLA-728 scripts: leg-selection rules from the CLA-695 source-status walk-forward (pass 2)

Report: `../cla-728_leg_selection_rules_follow_through_on_report_cla_695_walk_fo.md`.

Every number in the report comes from inline jq run on December 28, 2026, 08:26–08:40 PT. `python3` needs approval in this shell, so `cla728_leg_rules.py` is an **unexecuted** stdlib port of the rules. No SQLite database was opened. No result for a game dated December 27 or later was opened. The pool snapshots (`CLA-646_scripts/pool_legs.jsonl`) include Dec 26–28 quotes but no outcomes.

## Inputs (reused, not rebuilt)

| File | Rows | Used for |
|---|---:|---|
| `../CLA-577_scripts/tickets.jsonl` | 565 tickets (299 with an ask on every leg and a fill price, Nov 1–Dec 26) | RFQ markup vs. leg count and log multiplier; payout saturation |
| `../CLA-577_scripts/ticket_px.jsonl` | 443 | fill price per contract, joined to `pl695` by ticket segment `tk` |
| `../CLA-695_scripts/pl695.jsonl` | 11,490 placed ticket-legs (Dec 1–26) | within-game dependence; leg multiplicity; wave exposure |
| `../CLA-646_scripts/pool_legs.jsonl` | 24,577 pool legs in 88 snapshots (Dec 26–28 quotes) | compliant supply under family caps; worked example |
| `../CLA-088_scripts/legs_u.jsonl`, `legs_all.jsonl` | 962 / 1,425 graded Dabble legs (Oct 21–Dec 25) | Dabble no-vig calibration, folds, slip products, same-game pairs |

## Programs (R = /workspace/master-betting/research/claude_architect/reports)

Shared prefix for the ticket programs, called T below:
`[.[] | select(.n == .na and .n > 0 and .px > 0 and .px < 1 and .gd >= "2026-11-01")] | map({gd, n, L: (.legs|map(-(.a|log))|add), y: ((.px|log) + (.legs|map(-(.a|log))|add))})`
`L` = ln(fair multiplier at the ask); `y` = ln(fair / realized) = log markup.

- **P1 markup by band:** `jq -s -c 'T | group_by(L band) | map({…, med_y_per_L, med_y_per_leg, realized_mult_med, fair_mult_med})' R/CLA-577_scripts/tickets.jsonl`.
- **P2 OLS y ~ 1 + n + L, 10x < fair < 1000x, date-clustered sandwich:** a 3×3 cofactor inverse in jq (`inv3`), meat = Σ over dates of (Σe, Σe·n, Σe·L) outer products. Output: β = (−0.1088, 0.0039, 0.0757), SE = (0.1713, 0.0030, 0.0332), N 189, 31 dates.
- **P3 walk-forward:** fit on gd < 2026-12-01 (73 tickets), score Dec (116 tickets). Models: 3-parameter; CLA-577's per-leg 0.0137·n; per-leg fitted (0.0134); per-log-multiplier fitted (0.0845·L); zero. Test MSE 0.1642 / 0.1740 / 0.1704 / **0.1174** / 0.2783. Paired test: dd = (y − 0.0137n)² − (y − 0.0845L)², mean 0.0566, date-clustered SE 0.0242, t 2.34, 66% of tickets better.
- **P4 payout ÷ fair by band:** `map({fm: (L|exp), rm: (1/px)}) | group_by(fm band) | map({mean_ev: mean(rm/fm), q25, med, q75, med_rm, share_rm_ge_target})`.
- **P5 within-game dependence:** `pl695`, graded, 0.5 < ask < 0.995, de-duplicated by `mt|sd` (first placement). Residual r = y − a, v = a(1 − a). For every pair in a game: ρ = Σ r_i r_j / Σ √(v_i v_j); SE by game cluster of (Σ r_i r_j − ρ Σ √(v_i v_j)). Player = `mt` segment 3 with the trailing line digits stripped. Classes by leg kind, side and same-player flag; folds F1 ≤ Dec 9, F2 ≤ Dec 17, F3 after.
- **P6 markup vs same-game share:** `cat ticket_px.jsonl pl695.jsonl | jq -n 'reduce inputs …'` keyed on `tk`; per ticket the share of leg pairs in one game (`sgp / C(n,2)`); 121 tickets with every ask and fair < 1000x.
- **P7 leg multiplicity:** unique legs, `nt` = distinct tickets carrying the leg; kept (PASS/U) vs blocked; game-clustered SE. Wave exposure = Σ stakes of tickets carrying a leg ÷ the date's stake (stake null → 0).
- **P8 supply:** pool legs with phase pregame, bid ≥ 0.30, width ≤ 0.08, not NCAAB, *PROT YES ask ≥ 0.955; family = `P:<player>`, `L:<game>` (spread or ML), `T:<game>` (any total); safest leg per family (max mid); per snapshot Σ ln(1/ask), n; realized = L − (−0.1088 + 0.0039 n + 0.0757 L). The CLA-705 `c2` cap (one per player, ≤ 2 non-prop per game) is reproduced at the 85¢ floor: median 10.2× (CLA-705: 10.17×).
- **P9 Dabble:** `legs_u` with `q` (Dabble no-vig, 565 legs): band calibration with event-clustered SE; folds split at the median date (2026-11-29); Brier of q vs. `pf` vs. a constant. `legs_all`: slips with 16 rows; Π q per fully priced slip; same-event pairs within a slip, ρ as in P5 with q as the price.

## Recorded outputs

- Markup bands (P1): see report §4.1.
- Saturation (P4): fair 1–3k → median realized 625×; 3–10k → 769×; 10–100k → 833×; 100k+ → 1,250×; max observed 2,000× (px 0.0005).
- Supply (P8, final family definition): 80¢ floor median fair 14.5×, p90 197×, max 289×; realized-100× reachable in 7 of 88 snapshots; 85¢ floor max fair 132×, realized-100× in 0 of 88; 90¢ floor max 40×.

## Files

- `cla728_leg_rules.py`: unexecuted port (per-leg vetoes, family caps, realized-target rung builder, exposure check, Dabble 16-leg builder, shadow rows `cla728.leg_rules.v1` and `cla728.ticket_plan.v1`).
- `README.md`: this file.
