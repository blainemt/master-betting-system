# CLA-678: desk check of the unexecuted CLA-642 prototype `cla642_live_rule.py`

What was checked: the 269-line prototype `CLA-642_scripts/cla642_live_rule.py`, compared against:

- the CLA-642 report's §4 rules R0–R10, §6 pseudocode and §7.1 schemas;
- `shadow_cla642_pool_20261228_0431.jsonl` (171 rows: 70 BLOCK, 101 HOLD_REQUOTE, 0 ELIGIBLE);
- the README jq gate;
- the leg fields in `data/prewarm_pool/latest_pool.json` (generated 04:31 PT Dec 28, 171 legs).

How it was checked: by reading the code only. `python3` is refused in this runner, so the file was **not run**. By hand-trace, the built-in self-check in `__main__` would pass. It covers none of the defects below.

Facts about the pool that the findings rely on:

- **Quote fields.** The pool has `side_ask`/`side_bid`, not `ask`/`bid`. It has `start_utc` (an ISO string), not `start_ts`.
- **No per-leg timestamps.** There is no per-leg quote stamp (only the pool's `generated_pt`), no per-market book `last_update`, no sharp-move field and no `live_p`.
- **`sharp_age_min`** takes only the values `null` and `0.0`. It is the cache age.
- **`team` is set only on game lines** (45 legs). It is null on all 126 `*PROT` player legs.
- **`injury_status`** is null on 47 legs, 2 of them player legs.
- **Every leg has `phase` = `pregame`.** The phase is stamped when the pool is built and is not recomputed.

| # | Line(s) | Severity | Defect | Fix |
|---|---|---|---|---|
| 1 | 45–66, whole file | spec-gap (blocks reproduction) | There is no adapter from a pool leg to `Leg`. The pool's field names differ (`side_ask`/`side_bid` vs `ask`/`bid`, `start_utc` string vs `start_ts`, no `quote_ts`, no `sharp_book_last_update_ts`, no `sharp_move_pp_since_quote`). So the port cannot be run on the pool, and it cannot be checked for parity with the shadow jsonl. | Add `leg_from_pool(d, generated_ts)`. It should map `side_ask`/`side_bid`, parse `start_utc`, set `quote_ts = generated_ts` until per-leg stamps exist, and derive `team` from the ticker (see #2). |
| 2 | 58, 80–82, 164–166 | wrong-verdict | `team_key` uses `leg.team`, which the pool leaves null on every player leg. All NHL player NO legs in a game then share `game:GAME`, so the 2-per-team cap counts both teams together. That is twice as restrictive as the spec and the jq shadow, which used the first 3 letters of the ticker's player segment. | Use `team = ticker.split('-')[2][:3]` for player legs when `team` is missing, as the jq shadow does. |
| 3 | 133–136 | wrong-verdict | `SHARP_STALE` does not trigger HOLD_REQUOTE. A game line whose book is more than 30 minutes old therefore comes out ELIGIBLE. R4 makes ≤ 30 min a requirement, not a note. | Include `SHARP_STALE` in the hold set. |
| 4 | 120–124 | wrong-verdict (fail-open) | R4 is skipped when `sharp_book_last_update_ts` is None. The pool never carries that field, so R4 is never evaluated and game lines pass silently. This is the CLA-650 "blind gate" pattern. | For game-line leg types, a missing stamp should emit `SHARP_NOT_EVALUATED` and HOLD. |
| 5 | 108–112 | wrong-verdict | The live check trusts `leg.phase`. The pool's phase is fixed at build time (CLA-649/674), so a leg whose game has started at submit time still reads `pregame` and can be ELIGIBLE without a live p. | Set `in_play = now_ts >= start_ts or phase != "pregame"` and block on that (CLA-651: recompute `in_play` at submit). |
| 6 | 106–107 | wrong-verdict (fail-open) | A null or empty `injury_status` passes. Two player legs in today's pool have null status. This repeats the CLA-650 "injury gate fails open on None" defect on `*PROT` floors. | For player props, treat None or "" as `INJURY_NOT_EVALUATED` and HOLD. Only "Not listed" and "Active" pass. |
| 7 | 85–86, 102–103 | wrong-verdict (leak) | `is_player_prop` is `player is not None`, and `*PROT` is read only from the `protected` flag. A YES prop with a null player name passes YES_PROP_NOT_PROT. So does a leg flagged `protected` whose series is not `*PROT`. | Detect player props from `leg_type`/`kind` (`prot_prop`, `player_*`). Require the series to end in `PROT` **and** `protected` to be true for every YES player prop. |
| 8 | 211–212 | wrong-verdict | The Dabble team-side cluster is added to `hard`, so it fails the slip. Both the spec and the comment on line 212 call it a shadow-only rule. | Record it in a separate `shadow_flags` list that is excluded from the verdict. |
| 9 | 199–202 | wrong-verdict (Dabble) | `ticket_audit` applies `NON_ELIGIBLE_LEG` and `REQUOTE_TOO_OLD` to Dabble slips. Dabble legs have no Kalshi quote and no RFQ re-quote, so every Dabble slip fails unless the caller fakes the timestamps. | Skip the re-quote checks when `venue == "dabble"`. Gate Dabble legs on R1–R3 only, against Dabble board lines. |
| 10 | 195–198 | wrong-verdict (edge) | The venue match is case-sensitive. `venue="Kalshi"` or `"KALSHI"` skips both the Protected Picks check and the Dabble-16 check, and the audit returns PASS. | Normalise with `venue.lower()`. Hard-fail on any venue other than kalshi or dabble. |
| 11 | 31, 117–119 | spec-gap | The R2 NHL goalie hold is declared (`NHL_GOALIE_HOLD = True`) but never used. NHL legs before goalie confirmation (about 2:30 PM PT) are not held. | Add a `goalies_confirmed[game_key]` input. If an NHL leg's game is unconfirmed, flag `HOLD_NHL_GOALIE`. |
| 12 | 117–119 | spec-gap | R2 is per game only. That covers the "whole team" rule for NHL, but there is no way to say what kind of news fired: only Out/Doubtful should trigger, Questionable alone should not. Callers must pre-filter, and this is undocumented. | Take `game_news` as `{game_key: [(ts, status)]}` and filter on status inside the gate. |
| 13 | 125–126 | wrong-verdict risk | The units of `sharp_move_pp_since_quote` are ambiguous. If a caller passes a probability fraction (0.03), the leg never reaches the 2.0 threshold, so a real steam move is missed. | Rename the field to `..._pp`. Assert it is ≥ 0.5 when non-zero, or accept fractions and multiply by 100. |
| 14 | 120–122 | spec-gap | The game-line leg-type list leaves out `spread_yes`, `tail_total_yes`, `total_no`/`total_yes` and any other book-priced line, so R4 never runs on them. | Decide by `kind in {spread, total, team_total, moneyline}` instead of a list of leg types. |
| 15 | 129–130, 199 | wrong-verdict (minor) | `OUT_OF_BAND` is a flag only, so a 98–99¢ leg is ELIGIBLE. `build_ticket` filters it out, but `ticket_audit` does not, so a hand-built ticket with 98¢+ padding passes. | Hard-fail `OUT_OF_BAND` legs in `ticket_audit` for Kalshi tickets. |
| 16 | 69–74, 91 | crash | `mid` and `width` raise a TypeError when `bid` or `ask` is None. A one-sided book with a null bid is the trap CLA-637 describes. None occur in today's pool, but they do in other pools. | Treat a None bid as 0, so the width is wide and the leg is blocked. Treat a None ask as BLOCK `NO_QUOTE`. |
| 17 | 144–172 | spec-gap | The sequencer never calls `requote_guard` between adds, so R8 is not wired into the build loop. The sequence and the guard are only combined by hand. | Take a `requote(ticket)` callback. Call the guard after each add, and roll back the add if it rejects. |
| 18 | 145, 159 | spec-gap | `max_legs=12` and the `target_posted` stop mean `build_ticket` cannot build a 16-leg Dabble slip, and the Dabble team-side cap is never used during selection. | Add `venue`. For Dabble, stop at exactly 16 and apply the team-side cap during selection, never at audit time only. |
| 19 | 152, 160 | spec-gap (rung choice) | Within a unit, the first leg in kappa order wins. That can be a tighter, lower-mid rung of the same player when its kappa is lower. The standing order prefers the safest rung, and when that rung is capped it means switching player, never moving tighter. Per-rung exposure caps across tickets are not modelled. `used_units` does block a used player entirely, which switches player correctly. | Order by (unit, mid descending) and take the safest in-band rung per unit, then rank units by kappa. Add an `exposure_capped_units` input that removes the whole unit. |
| 20 | 164 | wrong-verdict (minor) | The NHL cap applies to every NHL player NO leg (SOG, saves, and so on), not only NO-points ceilings, which is where the +0.12 ρ was measured. | Restrict the cap to points series (`KXNHLPTS`) or a points `leg_type`, or document the broader scope as deliberate. |
| 21 | 223–246 | wrong-verdict | Postmortem `SAME_TEAM_CLUSTER` uses the team key from #2. Two misses on opposing teams in one game are then labelled a same-team cluster. | Fix #2 first. |
| 22 | 244–245 | cosmetic / schema | Postmortem rows lack `schema` and `ticket_id`, which the `cla642_postmortem.v1` schema in §7.1 requires. | Add both. |
| 23 | 137–141 | cosmetic / schema | Leg rows emit `minutes_to_start`, `p_leg` and `kappa`. The §7.1 schema and the shadow jsonl use `mins_to_start`, `mid`, `bid`, `phase`, `player`, `protected`, `series` and `team_rank`. A port-versus-jq diff would mismatch on every row. | Emit the §7.1 field names exactly. Keep `p_leg` as an alias. |
| 24 | 104 | cosmetic | Width is tested as `> 0.05 + 1e-9`, while the jq uses `> 0.0501`. The two agree on cent-quoted prices (0.99 − 0.94 = 0.05000000000000004 is not blocked by either). | None needed. Document that the two forms are equivalent on cent grids. |
| 25 | 180, 183 | cosmetic | A credit computed at exactly 1.00 can come out as 0.9999999 in floating point and wrongly reject a same-game add at the 1.00 bar. | Compare against `bar - 1e-9`. |
| 26 | 184–186 | spec-gap | Above 25x posted, the guard still applies the posted-credit bar. R8 says to judge against the fill there, and the guard only adds a note. | When posted is above 25x, return `accept=None` and `needs_fill_check=True`. |
| 27 | 213–214 | spec-gap | The audit reports only `p_ticket_indep`. It does not report P(≤1 miss), which is the Protected Picks pay-out condition (CLA-261/262), or the effect of NHL same-team ρ on it. | Add `p_le1_indep`. Optionally add a joint value that uses the exchangeable ρ for NHL same-team NO pairs. |
| 28 | leg_gate (no line) | spec-gap vs jq | The jq shadow emits `NHL_TEAM_CAP_SWITCH_PLAYER` per leg at gate time. The port enforces the cap only inside `build_ticket`. The flag sets therefore differ by design. | Document this, or emit `team_rank` in the gate output as the shadow does. |
| 29 | leg_gate (no line) | spec-gap | R9 is enforced only in the audit (`REQUOTE_TOO_OLD` at 60 s). It has no counterpart at the leg level. R10 has no anchor concept: nothing stops a `PROT_UNDER_96` leg from being the ticket's anchor. | Add an `anchor` role in `build_ticket` that requires ≥ 96¢ for `*PROT` YES. |

Thresholds that do match the spec: quote age 10 min, news hold 20 min, sharp age 30 min, sharp move 2 pp, live state 60 s, `*PROT` 96¢, band 85–97¢, width 5¢, credit 0.97 / 1.00, 25x, submit 60 s, NHL cap 2, Dabble 16 and cap 2.

## Summary

- **29 defects:**
  - 1 crash;
  - 15 wrong-verdict: 5 of them fail-open leaks to ELIGIBLE (#3–#7) and 2 Dabble audit failures (#8, #9);
  - 9 spec-gaps, one of which blocks reproduction (#1);
  - 4 cosmetic or schema.
- **Leaks that can make a leg ELIGIBLE wrongly:**
  - stale or missing sharp stamp on a game line (#3, #4);
  - an in-play leg still labelled pregame (#5);
  - null injury status on a player prop (#6);
  - a YES prop with no player name, or a leg flagged `protected` on a non-`*PROT` series (#7).

  NCAAB is always blocked. A wide quote is blocked unless the bid is None, which crashes the gate (#16).
- **Standing orders:** `build_ticket` never moves to a tighter rung on a capped player; the whole unit is skipped. It can still choose a tighter rung first, by kappa (#19). `ticket_audit` enforces Protected Picks on and Dabble = 16 only for lowercase venue strings (#10), and it wrongly fails Dabble slips on Kalshi re-quote checks and on the shadow cluster rule (#8, #9).
