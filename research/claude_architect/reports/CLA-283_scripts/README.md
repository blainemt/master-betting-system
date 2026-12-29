# CLA-283 scripts: picks-site features prototype (shadow only)

Every number in the CLA-283 report came from single-line `jq` programs pasted inline in the parallel runner. **The runner refused `python3`, so `cla283_picks_site_features.py` and `test_cla283_picks_site_features.py` have NOT been executed.** The first command to run is, from this folder:

```
python3 -m unittest test_cla283_picks_site_features -v
python3 cla283_picks_site_features.py --selftest      # must print "selftest ok"
```

No database was opened, no parquet was read, no Dec 27 result was read (Dec 27 cards carry `result: null`). Nothing here places orders, sends RFQs or touches production code.

## Files

| File | Rows | What it is |
|---|---:|---|
| `lit_all.jsonl` | 15,790 | Input: tracked Kalshi legs Dec 3–27 (NBA 15,388, NHL 402) with ask, bid, `cal_p`, injury status, L5/L10/L20 hits at the leg's rung and side. Built by an earlier attempt of this brief (program not saved; same join as CLA-193 P2) |
| `in_ledger.jsonl` | 8,392 | Input: placed ticket legs Dec 1–25 (224 tickets, `ticket_id`, `ticket_n_legs`; ask only, no bid). Earlier attempt |
| `in_placed26.jsonl` | 465 | Input: placed legs Dec 26 (no ticket id, no stat). Earlier attempt |
| `in_dabble.jsonl` | 419 | Input: graded Dabble NBA legs Oct 21–Dec 25 with builder probability and lights at the Dabble line. Earlier attempt |
| `cards_all.jsonl` | 15,790 | **Superseded v1** cards from the earlier attempt. It let player NO ceilings into slots (`A_SLOT`) and applied the 6c protected haircut to standard-contract mids. Do not use |
| `cards_v2.jsonl` | 15,790 | Stage A output on `lit_all.jsonl` (schema `cla283.pick_card.v2`) |
| `cards_ledger.jsonl` | 8,857 | Stage A output on `in_ledger.jsonl` + `in_placed26.jsonl`, regenerated after the `$prop` fix |
| `cards_dec27_shadow.jsonl` | 1,310 | Dec 27 subset of `cards_v2.jsonl` (forward shadow, no results) |
| `picks_dec27_shadow.jsonl` | 16 | Stage E output for Dec 27 (schema `cla283.slot_pick.v1`, empty caps) |
| `stage_a_cards.jq` | 1 line | Card builder (final version, game-suffix guard first) |
| `stage_b_calibration.jq` | 1 line | Tier × period calibration on `cards_v2.jsonl` |
| `stage_b2_class_light_band.jq` | 1 line | Class, light and 96c band splits at anchor 0.90+ |
| `stage_b3_placed_band.jq` | 1 line | Placed-leg calibration by class and band on `cards_ledger.jsonl` |
| `stage_c_ticket_audit.jq` | 1 line | Ticket-level pre-bet audit replay. **See defect D2: this is the earlier version; the main thread ran a later one** |
| `stage_d_top16.jq` | 1 line | 16-leg picker per slate: card_p vs light vs model ranking |
| `stage_d2_dabble.jq` | 1 line | Dabble builder vs light Brier and bands on `in_dabble.jsonl` |
| `stage_e_slot_picker.jq` | 1 line | Slot picker with the switch-player exposure rule (hard-codes slate 2026-12-27 and empty caps) |
| `fixtures_in.jsonl` | 31 | 14 tracked rows + 11 ledger/placed rows + 5 extra ledger rows + 1 synthetic soccer row (OUT_OF_SCOPE). Parts: `fx_tracked.jsonl`, `fx_ledger.jsonl`, `fx_ledger2.jsonl`, `fx_synth.jsonl` |
| `fixtures_expected.jsonl` | 31 | `stage_a_cards.jq` run inline on `fixtures_in.jsonl` (the parity reference for the Python port) |
| `fixtures_picker.json` | 9 cards | Stage E fixture: player p1's safest rung is capped (whole player skipped, no tighter rung taken), game G2 has 4 candidates (3-per-game cap), one B_PROT_BAND card included, one C_80S card excluded. Expected picks verified by running the Stage E logic in jq (`ok: true`) |
| `cla283_picks_site_features.py` | 474 lines | Standard-library port: `build_card`, `select_slots`, `audit_ticket`, `dabble_rank`, CLI. Not executed |
| `test_cla283_picks_site_features.py` | 128 lines | unittest: fixture parity (1e-9), branch coverage, game-leg-with-stat, PROT twin and haircut, jq rounding, max ask, picker, 3-leg ticket audit, Dabble exactly 16 and raise on 15. Not executed |

## Run commands (jq; `jq -f` is refused in the runner, so paste the file body inline)

Run from the repo root; `S` = `research/claude_architect/reports/CLA-283_scripts`.

```
jq -c '<stage_a_cards.jq>' S/lit_all.jsonl > S/cards_v2.jsonl
cat S/in_ledger.jsonl S/in_placed26.jsonl | jq -c '<stage_a_cards.jq>' > S/cards_ledger.jsonl
jq -s -c '<stage_b_calibration.jq>' S/cards_v2.jsonl
jq -s -c '<stage_b2_class_light_band.jq>' S/cards_v2.jsonl
jq -s -c '<stage_b3_placed_band.jq>' S/cards_ledger.jsonl
jq -s -c '<stage_c_ticket_audit.jq>' S/cards_ledger.jsonl
jq -s -c '<stage_d_top16.jq>' S/cards_v2.jsonl
jq -s -c '<stage_d2_dabble.jq>' S/in_dabble.jsonl
jq -s -c '<stage_e_slot_picker.jq>' S/cards_v2.jsonl > S/picks_dec27_shadow.jsonl
jq -c '<stage_a_cards.jq>' S/fixtures_in.jsonl > S/fixtures_expected.jsonl
```

Python equivalent (once allowed): `python3 cla283_picks_site_features.py --in lit_all.jsonl --out cards.jsonl --picks-out picks.jsonl --slate 2026-12-27 [--caps caps.json]`, where `caps.json` maps `expo_key` (`unit|stat`) to `true` when that rung is at its exposure cap.

## Rules encoded in Stage A (`cla283.pick_card.v2`)

- Class: series ending `PROT` → `PROT_YES`; else a player prop (series does not end TOTAL/SPREAD/GAME, and either `stat` is non-null or the series ends in a prop stat code) → `STD_YES` (yes) or `NO_CEIL` (no); else `GAME_YES` / `GAME_NO`.
- Quote: width ≤ 5c with a bid → `tight`, anchor = mid; no bid → `ask_only`, anchor = ask − 1c; wide or no ask → no anchor.
- Tier: no anchor → `X_NO_ANCHOR`; player NO → `N_NO_CEIL_VETO` (display only, standing order); YES props need 0.96+ for `A_SLOT`, 0.90–0.96 is `B_PROT_BAND`; game legs need 0.90+; then `C_80S` (0.80+) and `D_BELOW_80`.
- `card_p` = anchor, except a `PROT_YES` quote under 96c is cut by 6c (the haircut belongs to the protected contract's own price; the standard mid is calibrated in the 90–96c band).
- `max_ask_c` = largest integer cent P with P/100 + 0.07·(P/100)·(1 − P/100) ≤ card_p (worst acceptable taker price, unrounded fee). `take_ok` = ask in cents ≤ `max_ask_c`. With a calibrated mid this is false on every tight leg, which is why ranking is by `card_p`, not edge.
- Light (display only): needs 10+ of the last 10 and 20 games; green = 5/5, 10/10 and L20 ≥ 95%; red = L10 ≤ 8 or L5 ≤ 3; else yellow.
- Grade on `model_p − anchor`: A ≥ +5 pp, B ≥ +2, C ≥ 0, D ≥ −2, F below.
- `placement_ticker`: standard YES prop → series + `PROT`, same suffix (verified against Dec 26 tickers). `deep_link` is the series page and is unverified.
- `slot_eligible` = `A_SLOT` and not NCAAB (no CBB legs on live tickets).

## Golden values

| Check | Value |
|---|---|
| `cards_v2.jsonl` tiers | A_SLOT 64, B_PROT_BAND 876, C_80S 2,122, D_BELOW_80 2,226, N_NO_CEIL_VETO 9,895, X_NO_ANCHOR 607 (15,790) |
| `cards_ledger.jsonl` tiers (after `$prop` fix) | A_SLOT 721, B_PROT_BAND 867, C_80S 1,921, D_BELOW_80 733, N_NO_CEIL_VETO 4,347, X_NO_ANCHOR 268 (8,857) |
| `cards_ledger.jsonl` classes | GAME_NO 1,148, GAME_YES 698, NO_CEIL 4,429, PROT_YES 1,456, STD_YES 1,126 |
| Placed PROT_YES 90–96c, Dec 17–25 | n 180, hit 0.8556, anchor (ask − 1c) 0.9196, card 0.8596 |
| Placed PROT_YES 90–96c, Dec 26 | n 69, hit 0.8841, card 0.863 |
| Placed PROT_YES 96c+ | 64 of 64 |
| Top 16 per slate (18 slates) | by card_p 211 of 219 (expected 212.6); by light 213 of 219 |
| Dabble Brier (299 legs with L10) | builder 0.2378 (all 380: 0.2378), half blend 0.2447, shrunk 0.2469, raw L10 0.2637 |
| Ticket audit (224 tickets) | verdicts 0_CLEAN 13, 1_NO_CEIL 48, 2_STD_YES 61, 3_NCAAB 102; all legs hit 1; at most one miss 22; summed predicted survival 5.5361; median legs 35 |
| Dec 27 shadow | 1,310 cards; 5 A_SLOT; 16 picks; product of card_p 0.4515 |
| Fixtures | 31 rows; picker fixture `ok: true` |

## Desk-check notes (Python port vs jq)

- jq `round` rounds half away from zero; the port uses `jround`, not Python `round`.
- jq `//` replaces only null and false; the port's `alt()` keeps 0 and "".
- jq `null < 1` is true; every numeric comparison in the port is guarded by a None check in the same places the jq guards them (`anchor`, `card_p`, `ask`).
- `.inj != null and .inj != "Not listed"`: a null injury field raises no flag in both.
- `ask_only` anchor is `r4(ask − 0.01)` and the protected haircut is `r4(anchor − 0.06)` in both.
- `group_by` / `sort_by` / `reverse` order (stable sort, jq type order, then reversed) is reproduced by `jq_sort_by` / `jq_group_by`, so ties break the same way.
- **D1 (fixed):** `slot_eligible` did not check `in_scope`. It is now `A_SLOT and in_scope and not NCAAB` in `stage_a_cards.jq` and in the port. The synthetic soccer fixture row now expects `slot_eligible: false`; that one field was hand-edited in `fixtures_expected.jsonl` rather than regenerated. No real input row is out of scope, so `cards_v2.jsonl` and `cards_ledger.jsonl` (built before the fix) are unchanged.
- **D2 (fixed):** `stage_c_ticket_audit.jq` now holds the final ticket-audit program (with `legs_dist`, `noslot_med`, `mean_miss`). The expected-vs-realized misses split is in `stage_c2_expected_misses.jq`.
- **D3:** `stage_e_slot_picker.jq` hard-codes slate 2026-12-27 and empty caps; the port takes `caps` as an argument and leaves slate filtering to the caller.
