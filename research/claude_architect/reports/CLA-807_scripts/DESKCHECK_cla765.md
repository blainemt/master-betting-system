# Desk-check: `CLA-765_scripts/cla765_live_wave_gate.py` (198 lines, unexecuted)

CLA-807 packaging fork, 2026-12-28. Read against `CLA-765_scripts/stage_wave_v2.jq` (the executed twin) and CLA-765 report §9. Python was refused in this runner, so nothing here was executed; each item is by reading. Line numbers refer to the file as of 10:01 AM PT Dec 28.

## Confirmed known defects

| # | Lines | Defect | Effect | Fixed in `cla807_wave_gate.py` |
|---|---|---|---|---|
| D1 | 97–101 | `elif holds and decision in ("PASS", "REPLACE"): decision = "REQUOTE"`. A hold downgrades REPLACE to REQUOTE. That breaks the precedence in report §9.3 (BLOCK > REPLACE > REQUOTE > PASS). | A sub-96¢ \*PROT leg with a stale injury feed is re-quoted and can come back as PASS instead of being replaced. | `_stricter()` rank, `live_leg_checks_v2` |
| D2 | 103 | The R96 re-check after L4 runs only when `decision == "PASS"`. | A REQUOTE leg whose memory price is < 0.96 is not marked REPLACE. After the re-poll it can pass at the higher current mid. | yes, applies unless BLOCK |
| D3 | 169–183 | In `unstack_w3`, `used` is seeded only with entities from groups already processed, not with every entity on the ticket. | A replacement can carry the entity of a group processed later, which creates a new stack or W1E collision. | W3 action retired (note only) |
| D4 | 177–183 | `unstack_w3` silently drops an extra leg when no candidate exists. It does not log `w3_unresolved`, although report §6.1 says it should. | The ticket gets shorter with no audit trail. | retired |
| D5 | 150–161 | `wave_audit_v2` output lacks `slate`, `miss_on_shared_ent` and `stack_comiss`, which the jq stage emits and schema §9.6 lists. | No parity with `wave_audit_v2_hist.jsonl`. | v3 row matches jq field for field |

## Additional defects found

| # | Lines | Defect | Effect |
|---|---|---|---|
| D6 | 124–131 | `wave_audit_v2` does not group by slate. `n_t`, `tickets_by_tk` and `tickets_by_ent` pool every leg passed in. | Called on more than one slate, reuse counts and the W1E threshold are wrong. The jq stage groups by slate (min `d` per ticket). |
| D7 | 120–123 | `pv` and `pm` must be supplied by the caller. The jq stage derives `pv = p2 // mid // a` and computes price memory itself (first timed placement per slate+ticker). | There is no reference implementation of L4 on raw legs, so callers must re-implement it. |
| D8 | 154 | `top_ent` uses `max(reuse_ent, key=...)`, which returns the **first** maximum in dict insertion order. jq `max_by` returns the **last** maximum in ticker-sorted order. | `top_ent` differs from the jq output on ties. |
| D9 | 159–160 | `y_ticket`/`misses` are `None` when any leg is ungraded; jq gives 0 and the count of `y==0`. | Parity break. This is arguably the better behaviour; v3 mirrors jq for parity and flags it in the README. |
| D10 | 82 | `p_leg = row.get("p_leg", mid)` returns `None` when the key exists with value None. | L4 and the R96 re-check are both skipped for that leg. |
| D11 | 61–67 | L1 reads `row.get("team")`. v3.1 leg rows built from tickers do not necessarily carry `team`. | When the field is missing, every NBA/NHL/NFL YES prop gets `L1_injury_feed_missing` and REQUOTE. That fails safe, but it blocks the whole pool. Derive the team from ticker segment 2 (letters before the player initial) or require the field. |
| D12 | 106–107 | The `live765` block holds only blocks, holds and notes. Report §9.6 promises `inj_feed_age_min`, `news_seen_age_min`, `minutes_live`, `first_wave_mid`, `p_leg_pm`, `steam60_book`, `steam_age_min` and `steam_book`. | Shadow-schema gap. v2 adds `minutes_live`, `first_wave_mid` and `p_leg_pm`. |
| D13 | 141–143 | The stack test uses the full series name, as the jq stage does. So a `KXNBAREB` and a `KXNBAREBPROT` on one player count as a two-series stack, although they are the same stat. | Same-stat rungs counted as stacks. CLA-807 uses the family (PROT stripped) and counts nested rungs separately; on history `n_nested` = 0 within tickets. |
| D14 | 148 | Decision order is R96 > W1E > W3. Report §9.3 says production should apply W3 before W1E. | Spec/implementation mismatch (acknowledged in CLA-765 §12). Moot now that W3 is retired. |
| D15 | 178–180 | `unstack_w3` candidates: same `cls` only, with no slate, sport, game-time or availability check. It picks the **highest** mid ≥ the extra's. | On history this swaps a 68¢ extra for a 92¢ leg on average (`w3swap807.jsonl`), so the swap is not multiplier-neutral. It can also pick a contract from another slate. |
| D16 | 171–172 | Non-YES legs are grouped under `("_", ticker)`, but `used.add(entity(ls[0]))` adds their ticker. A NO ceiling on the same player as a stacked YES is not treated as the same player. | An opposite-side same-player pair (TOPP) goes undetected. v2 adds the TOPP note. |
| D17 | 76 vs report §9.1 | L3 blocks live minutes 0–20 only (correct per §4 evidence: pregame 0–20 is +0.6). The §9.1 timeline says "T − 20 min → T + 20 min". | Spec inconsistency. v2 follows §9.3: 0 ≤ minutes_live < 20. |

## `__main__` check (by hand)

- Ticket A: AST\*PROT 0.89 + REB\*PROT 0.95 → `n_stack` 1, R96 → REBUILD_R96 ✓.
- `max_reuse_ent` 2 (A, B) ✓.
- Ticket C: 0.97 and n_t = 3, so W1E needs ≥ 3; max_ent is 1, so OK ✓.

Both assertions would pass.
