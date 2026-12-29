# CLA-577 scripts

Follow-through on CLA-553 (cross-sport transfer of "Source status"). Every program below ran as a single-line jq call from the repo root (python3 needs approval in this runner). Paths are relative to `/workspace/master-betting`. Inputs: `data/real_kalshi_combos.jsonl` (read-only JSONL, not a database), `research/claude_architect/reports/CLA-461_scripts/tl3.jsonl`, `CLA-370_scripts/nfl_legs_labeled.jsonl`, `CLA-556_scripts/fb_phase2.jsonl`. No leg dated Dec 27 or later is in `tl3.jsonl`.

## Outputs

| File | Rows | Content |
|---|---|---|
| `lg_meta.jsonl` | 833 | One row per non-correction `leg_grades` row: combo ticker `tk` (full), tag, `ps` (placement_sources), `naskl` (legs with `side_ask`), `nl`, `src`, `mff` (ask provenance) |
| `ticket_px.jsonl` | 443 | Per ticket middle segment `tk`: fill price per contract `px` = cost / contracts (min over fill rows), `pxmax`, row count, event kinds |
| `tickets.jsonl` | 565 | Per ticket: n legs, legs with ask `na`, sports, `px`, Σ ln(ask) `sla`, mean ask `ma`, hits / misses / voids, the leg rows |

Join key: `tl3.tk` equals `split("-")[1]` of the combo ticker (`KXMVECROSSCATEGORY-<tk>-<suffix>`).

## Programs

P1 (lg_meta):
```
grep -F '"row_type": "leg_grades"' data/real_kalshi_combos.jsonl | jq -c 'select(.is_correction != true) | {tk: .ticker, tag, ps: .placement_sources, nmf: .n_legs_with_model_fields, nl: .n_legs, lf: .legs_from, src: .source, oid: .order_id, mff: ([.legs[].model_fields_from] | unique), naskl: ([.legs[] | select(.side_ask != null)] | length)}' > research/claude_architect/reports/CLA-577_scripts/lg_meta.jsonl
```

P2 (ask completeness by sport): join `lg_meta` to `tl3` on the middle segment; classify each ticket as `ticket_all_ask`, `ticket_no_ask`, `ticket_partial`; group by sport.

P3 (no-ask tickets by month and placement source): same join, tickets with `naskl == 0`, grouped by month and `placement_sources` names (`#row` numbers collapsed).

P4 (ticket_px):
```
grep -v -F '"row_type": "leg_grades"' data/real_kalshi_combos.jsonl | jq -c 'select(((.cost // .fill_cost // null) | type) == "number" and ((.contracts // .count // null) | type) == "number") | {mt: (.market_ticker // .ticker // ""), ev: (.event // .mode // "x"), cost: (.cost // .fill_cost), c: (.contracts // .count)} | select(.mt | test("-S2026")) | select(.c > 0) | {tk: (.mt|split("-")[1]), ev, px: (.cost / .c)}' | jq -s -c 'group_by(.tk) | map({tk: .[0].tk, px: (map(.px)|min), pxmax: (map(.px)|max), nrow: length, evs: (map(.ev)|unique)}) | .[]' > research/claude_architect/reports/CLA-577_scripts/ticket_px.jsonl
```

P5 (tickets): `cat ticket_px.jsonl tl3.jsonl | jq -n -c 'reduce inputs …'` dispatching on `has("px")`; per ticket n, na, sla, ma, nh, nm, nv, sports.

P6 (price gap calibration): tickets with all asks and a consistent price (`pxmax < 1.05 px`): `gpl = (ln px − Σ ln a) / n`; medians overall, by month, by leg count; Jensen term mean(a) − exp(mean ln a).

P7 (walk-forward proxy test): fit median gpl on Sep–Nov (0.0162), predict Dec mean ask as `exp(ln(px)/n − g) + 0.0026`, score against the true mean ask.

P8 (priced vs unpriced tickets vs implied price, by month): ticket-clustered SE = sqrt(Σ_t (hits_t − ahat_t·settled_t)²) / Σ settled.

P9 (NBA placement-time tier `tp`): unique legs by tier with voids, void kind, settled hit, ask; listing of every listed-tier leg.

P10 (void table scoring): CLA-553 prior table vs pooled constant, Brier and log-likelihood on 3,580 unique NBA legs with `tp`.

P11 (listed tier by placement path): `untracked_or_manual` = ticket with zero recorded asks; unique legs, ticket-legs, tickets and player-games.

P12 (NFL status by path): join `nfl_legs_labeled.jsonl` (key `mt:sd`) to `tl3` and `lg_meta`.

P13 (voids by sport and path): player-game = event token + ticker player token with the trailing jersey digits stripped.

P14 (December calibration by sport): unique settled legs Dec 1–26 with an ask; ask bins <80, 80–85, 85–90, 90–95, 95+; Brier at the ask and at the base rate.

P15 (NCAAF phase gap by month): `CLA-556_scripts/fb_phase2.jsonl` grouped by month: legs, unknown phase, missing order id, ask present.

The full bodies of P2, P3, P5–P15 are in this session's transcript; each is a one-line jq program of under 2,000 characters built from the join pattern in P5. Re-derive from the definitions above if needed.
