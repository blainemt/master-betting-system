# CLA-486 desk check of the CLA-450 Python port and jq stages

Written Dec 27, 2026, about 23:30–23:45 PT, by a fork of Claude Architect Worker 7. The Python port `CLA-450_scripts/cla450_combo_elig_lint.py` (261 lines) was **read, not executed**: the runner refuses Python. I traced it by hand against the stage 1 and shadow-lint jq programs in `CLA-450_scripts/README.md` and against report section 10. Every row count below comes from a single-line jq pass over `CLA-450_scripts/legs450.jsonl` (10,953 ticket-legs, 277 tickets) or `shadow_cla450_pool_20261228.jsonl` (78 rows). No CLA-450 file was edited.

## A. Port defects (Python vs jq or report spec)

1. **`ticket_lint` T2 ignores T1** (`cla450_combo_elig_lint.py:200-201`).
   - The port computes `T1_audit_block`, but the verdict is `block` only on hard flags.
   - The report's pseudocode (10.3) and rule A1 put any leg with no snapshot ask first, as `block`.
   - **Changes a verdict.** On the placed panel, 17 of 277 tickets have a missing-ask leg and no hard flag. The port says `pass` for all 17; the spec says `block`.
   - Port verdicts: block 212 / demote 40 / pass 25. Spec verdicts: 229 / 40 / 8.
   - Fix: `"block" if hard or T1 else ...`.
2. **The NO-ceiling rule is hard in the pool lint but absent from the ticket lint** (`:135-136` vs `:183`).
   - `shadow_pool_row` (and the jq shadow program) blocks a player NO ceiling as `H4_PLAYER_NO_CEILING`.
   - `ticket_lint` leaves E4 out of `hard`.
   - Report 10.1 has no H4 row and says no rule demotes NO ceilings beyond the standing order.
   - **Changes a verdict.** If the ticket lint followed the pool lint, 28 of the 218 tickets that carry an E4 leg would move from pass/demote to block. The Dec 28 pool has 0 NO ceilings, so no pool row changes.
   - Decide one policy and use it in both places.
3. **The ticket lint has no G2** (`:184`).
   - `gate` holds only E6. Alt-spread NO under 90¢ (report G2) never demotes a ticket, although the ledger class `ALT_SPREAD_NO` exists.
   - Verdict-latent. On the placed panel, 0 tickets have G2 as their only demotion reason.
   - Fix: `cls == "ALT_SPREAD_NO" and ask < 0.90` → gate.
4. **Substring match on "floor" for H2/H3** (`:130`).
   - `is_prop_floor = "prop" in lt or "floor" in lt`, which is the same as the jq `test("prop|floor")`.
   - Any game- or team-level total floor whose `leg_type` contains "floor" (for example a future `total_floor_yes`) would be hard-blocked as an "unprotected YES prop". NHL ones would also get H3.
   - Verdict-latent. 0 rows today, because the pool's leg types are `prot_yes_floor`, `spread_no`, `tail_total_no`, `team_total_no` and `team_total_yes`.
   - Fix: match an explicit set of prop leg types.
5. **Null ask diverges from the jq** (`:137-143`).
   - In jq, `null < 0.80` is true. A pool leg with no `side_ask` therefore gets `H5_SUB80`, and also `G1_PROT_SUB96` if it is a protected floor.
   - The port guards with `ask is not None`, so the same leg passes. Neither outcome is the intended one: the spec (A1) wants a missing ask to block as an audit gap.
   - 0 rows affected in the Dec 28 shadow file. Add an explicit `A1_NO_ASK` hard flag in both versions.
6. **`H0_NON_CORE_SPORT` exists only in the port** (`:128-129`).
   - This is documented in its own note. 0 rows affected. Cosmetic for parity diffs.
7. **`flag_ticket_legs` output fields** (`:113-115`).
   - The port copies every input field and adds `gr`, `gn` and `f`. It never writes `ser`, `fam` or `twin`, which `legs450.jsonl` carries.
   - Cosmetic. The suggested diff compares only `f`, which is fine, but a whole-row diff would fail.
8. **`family_of` vs jq `fam`** (`:46-54`).
   - The port strips a sport prefix even without `KX`, includes `MLB`, and replaces every "PROT". The jq strips only after `KX`, has no MLB, and its `sub` replaces only the first "PROT".
   - Cosmetic: 0 rows differ, since there are no non-KX tickers, no MLB tickers and no family holding a second PROT. Twins are only defined for NBA/NFL in any case.
9. **`posted_mult_naive` skips unpriced legs** (`:179-181`).
   - It understates the multiple on the 17+ tickets with a null ask. Cosmetic, because those tickets should block under fix 1.
10. **Stale section references** (`:14`, `:33`, `:172`).
    - They cite "section 9" and "section 7". The rules are in report section 10. Cosmetic.

The selftest (`:205-231`) traces as passing by hand, including the E6+E7 rank on G1, the exposure key `tk|sd` and the pool soft list. It does not cover defects 1–5.

## B. Defects in the jq stage itself

11. **Tie order decides E7** (README stage 1, `sort_by(0 - (.a // 0))`).
    - In 455 ticket-game blocks the top ask is tied (1,136 legs at that tied top ask). Which leg becomes `gr = 0` is just ledger input order (jq's sort is stable).
    - So 681 ticket-legs carry or lack E7 arbitrarily. The block's E7 count is unchanged, but the per-leg E7 calibration and the p6 "first leg from its game" substitution rates mix in arbitrary labels.
    - Fix: break ties by a deterministic key (for example ticker), or treat every leg at the top ask as primary.
12. **All-null blocks** (same line).
    - 216 multi-leg blocks (1,287 legs) have no ask on any leg, so `gr` is pure input order. That gives 1,071 E7 labels with no price basis.
    - There are 0 mixed blocks where a null-ask leg outranks a priced one: null sorts as 0, last.
    - E7 should be null, not true or false, when the block has no asks.
13. **E3 is not "all NHL"** (report 3.1/10.1).
    - E3 is 30 NHL `PTS` legs plus 3 NFL `PASSCOMP` legs. NFL passing completions have no protected series in the twin list.
    - The report text says "all NHL YES props". Cosmetic wording, but H3 (NHL-only) in the pool lint would not catch NFL PASSCOMP. H2 would, because the series does not end in PROT, so there is no verdict change.
14. **E2/E3/E6 key on `cls` only.**
    - I checked against the series name: 0 legs where a series containing PROT disagrees with a PROT class. No defect on this data. The port should still key protection on the series suffix, as report H2 says, because pool legs carry `leg_type` and not `cls`.
15. **W3 boundary.**
    - `(.spread // 0) > 0.05` is strict. 14 of the 78 shadow rows sit at exactly 0.05 and are not flagged; 20 are flagged.
    - It is consistent with "over 5¢" in the report. A 5¢-inclusive rule would flag 34.
16. **Pool file moved on.**
    - `data/prewarm_pool/placer_compat_pool.json` now holds 83 legs (36 protected floors, 12 team-total NO), not the 78 the README's golden values refer to.
    - The shadow lint cannot be reproduced from the live file. `shadow_cla450_pool_20261228.jsonl` (generated 22:38:07 PT) is the frozen record, and its golden values reproduce: eligible 43, demote 35, W3 20, 0 null asks.
17. **R5 exposure cap is not applied in either shadow lint.**
    - The pool rows have no wave or ticket context. R5 exists only in the port's `ticket_lint` (with a caller-supplied `exposure` map). The report's 10.6 shadow counts therefore exclude R5 by construction.

## Severity summary

| ID | Changes a verdict on real data | Rows |
|---|---|---|
| 1 T2 ignores T1 | yes | 17 tickets |
| 2 H4 hard in pool lint, absent in ticket lint | yes, if unified as hard | 28 tickets |
| 3 no G2 in ticket lint | latent | 0 tickets |
| 4 "floor" substring | latent | 0 rows |
| 5 null ask: jq blocks, port passes | latent | 0 rows |
| 11 tie order E7 | label noise | 681 ticket-legs |
| 12 all-null E7 | label noise | 1,071 ticket-legs |
| 6–10, 13–17 | cosmetic or documentation | — |
