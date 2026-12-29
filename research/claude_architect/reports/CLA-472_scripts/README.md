# CLA-472 scripts: picks-site features failure-mode and post-mortem review

Built 2026-12-27, 23:07 to about 23:40 PT. Python ran in this session, so every number in the report comes from the two scripts below. No SQLite database, parquet file or network source was opened. No result for a game dated Dec 27, 2026 or later was read. `prep_legs()` drops any leg whose ticker date token or slate is on or after `2026-12-27`. The maximum game date in `legs472.jsonl` is 2026-12-26.

## Run

```
python3 cla472_postmortem.py                 # writes results.json, legs472.jsonl, p5_ticket_rows.jsonl
python3 cla472_pick_card_shadow.py --selftest # prints "selftest ok"
python3 cla472_pick_card_shadow.py            # reads data/prewarm_pool/placer_compat_pool.json (quotes only)
```

## Inputs (read-only)

| Input | Rows used | Content |
|---|---:|---|
| `CLA-453_scripts/legs453.jsonl` | 10,953 | placed ticket-legs Dec 3–26 (277 tickets) with the bid and ask at placement, width, graded `y` and the logged model/cal p |
| `CLA-441_scripts/tk441.jsonl` | 277 | ticket headers: stake and `contracts` (payout if won) |
| `CLA-193_scripts/placed_lights.jsonl`, `placed_lights_dec26.jsonl` | 2,398 | as-of L5/L10/L20 hits for placed NBA props (box scores before 15:00Z on the slate date) |
| `CLA-283_scripts/cards_v2.jsonl` | 14,480 graded | tracked (offered) legs as pick cards; Dec 27 rows have a null result and are excluded |
| `CLA-088_scripts/legs_all.jsonl` | 1,146 | graded Dabble slip legs in 16-leg slips |
| `CLA-283_scripts/in_dabble.jsonl` | 419 | Dabble NBA legs with as-of lights |
| `data/prewarm_pool/placer_compat_pool.json` | 80 | Dec 28 candidate pool generated 23:11 PT Dec 27 (quotes only), for the shadow writer |

## Outputs

| File | Content |
|---|---|
| `legs472.jsonl` | 10,953 ticket-legs with `anchor` (mid if width ≤ 4c, else ask − 1c), `card` (6c cut on protected quotes under 96c), `max_ask_c`, `over_worst_c`, `grade`, `light`, `twin` |
| `results.json` | p0 inventory; p1 unique-leg rule cells (vs ask and vs card, by period); p1b band-matched; p2 ticket counterfactuals with a hypergeometric random-drop null; p2b the same, run on top of the adopted rule bundle; p3 protected floors by light and grade; p4 anchor/devig comparison; p5 ticket fair vs posted multiple; p6 offered-universe cells and p6b passed 96c+ winners per slate; p7 forward test; p8 Dabble; p9 miss attribution |
| `p5_ticket_rows.jsonl` | 229 fully priced tickets: posted multiple, fair multiple at card_p, ask multiple, EV ratio, P(clean), misses |
| `shadow_cards.jsonl`, `shadow_ticket.json` | `cla472.pick_card.v1` and `cla472.ticket_card.v1` shadow rows for the Dec 28 pool (ungraded) |

## Golden values

| Check | Value |
|---|---|
| ticket-legs / tickets / unique legs | 10,953 / 277 / 5,524 |
| clean tickets / at most one miss | 4 / 20 |
| priced tickets with every leg carded | 229; sum P(clean) 4.381; realized clean 1; EV ratio median 0.36; share below 1.0 = 1.000 |
| sum of expected misses at card vs realized (229 tickets) | 1,336.4 vs 1,343 |
| PROT YES under 96c (unique) | 684 legs, hit 0.8085 vs ask 0.874, −6.56 pp, z −2.83; rescues 26 vs 8.85 null |
| light red (unique placed) | 555 legs, +0.20 pp vs ask; rescues 1 vs 1.99 null |
| grade A (model ≥ mid + 5 pp) | 375 legs, −1.92 pp, z −0.74; rescues 9 vs 7.29 |
| paired Brier mid − ask (3,834 tight unique legs) | +0.00010, t 0.75; model − mid +0.00103, t 1.86 |
| passed 96c+ tight standard YES (offered, not placed) | 46 of 47 |
| Dabble full 16-leg slips | 54; hits per slip 10.48 vs pf 9.93 |
| Dec 28 shadow | 80 cards, 36 eligible, 27 slots, P(clean) 0.300, fair 3.34x, 88 legs needed for 50x |
