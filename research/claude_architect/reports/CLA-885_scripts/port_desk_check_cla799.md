# Desk-check of the unexecuted CLA-799 prototype

Written December 30, 2026, about 2:45 to 3:00 AM PT, by a CLA-885 fork.

- **Method.** I read `CLA-799_scripts/cla799_live_sharp.py` (559 lines) and `test_cla799_live_sharp.py` (205 lines) in full against the CLA-799 README stage descriptions and the CLA-684 jq arithmetic. `python3` is refused in this runner, so **nothing was executed**, neither the original module nor the corrected copy.
- **Corrected copy.** `CLA-885_scripts/cla885_live_sharp.py`, schema `cla885.live_sharp_leg.v3`. Every change is marked `FIX D<n>`. It is also unexecuted: it has not been compiled, imported or tested.
- **Line numbers** refer to the CLA-799 files as they stood on disk at 2:45 AM PT on Dec 30 (module dated Dec 28 11:39, tests Dec 28 11:40).
- **Four jq checks ran** (results in the last section). No result for a game on or after Dec 27 was read.

## Verdict

32 defects: 6 HIGH, 15 MED, 11 LOW.

- **No defect changes a number in the CLA-799 report's gate tables.** Those came from the jq twin, and on `x799_legs.jsonl` the edge cases that separate the original from the corrected logic do not occur (0 null asks, 0 off-cent asks, 0 exact V1 ties, 0 band rows without a book line).
- **Two defects touch the report's return analysis** (D1, D2): the confirmed-return stamp is one snapshot early, so the `(open, tip]` return windows in CLA-799 section 6 include returns that were not yet confirmed at tip. The report's return splits were null, so no decision rests on them, but the counts are not strictly as-of.
- **Four defects would change a live admit or fill decision if this module were ever wired in** (D3, D4, D5, D6). All four are missing evidence passing as healthy. The module is shadow-only today, so nothing was admitted through them.

## Defects

| ID | File:line | Sev | What happens | Fix (in the corrected copy unless noted) |
|---|---|---|---|---|
| D1 | py:299–304 | HIGH | `b2 = b1` when snapshot k+2 does not exist. A removal first seen in the **newest** snapshot is emitted as a confirmed `RETURN` on one snapshot. In live use the newest snapshot is always the last, so every one-snapshot flake fires as a return and can vanish on the next poll: the event history is not stable as-of. | `RETURN_PENDING` at first absence; `RETURN` only when a second snapshot confirms. |
| D2 | py:304 | HIGH | A confirmed `RETURN` is stamped at snapshot k+1, but it is only knowable at k+2. Backtest windows `(open, tip]` therefore see confirmed returns up to one cadence (30 min to several hours) early. The jq stage 3 uses the same stamp ("event time = snapshot k+1"), so the CLA-799 return counts (`r_own`, `r_own_out`, `r_opp`, `self_ret`) carry this look-ahead. | Confirmed event `ts` = snapshot k+2 time; `first_absent_ts` keeps k+1. |
| D3 | py:379, 196, 313–319, 504–506 | HIGH | The own-status check passes when `self_status` is `None`, and nothing in the module ever fills it: `InjuryFeed.last_status` has no caller and `replay_row` never sets it. A leg with no injury lookup at all reaches `R1_PASS`. The 24 `R1_PASS` rows in the report were never status-checked. | `resolve_self_status()`; `gate_live` returns `BLOCK_SELF_STATUS_UNVERIFIED` when `inj_poll_ts` is missing. The replay passes `require_injury_evidence=False` and writes `self_status_evidence = NOT_CHECKED_REPLAY`. |
| D4 | py:350–358 | HIGH | `needs_relint` skips any team that does not map (`if t`). A game with an unmapped code, any non-NBA game, or a ticket checked with no feed never returns REBUILD. | `relint_detail()` fails closed with reasons `no_feed`, `team_unmapped`, `event`; `needs_relint` returns its keys. |
| D5 | py:400–403 | HIGH | Staleness passes when `twin_ts` is `None` (checked only if present) and when `inj_poll_ts` is `None` more than 2 h before tip. The twin mid is the leg p of record, so a `*PROT` leg can pass with no twin read at all. | `twin_missing` for `*PROT` legs; `injury_poll_missing` at any lead. |
| D6 | py:188, 371, 489 | HIGH | `sport` defaults to `"NBA"` in `Leg` and in `dabble_slip_check`. A row with the sport omitted passes the core-6 check whatever the ticker is. A non-core leg flagged `is_player_prop=False` at 96c or more would reach `R1_PASS`. | Sport is read from the ticker series; unknown series → `BLOCK_SPORT`; supplied sport that disagrees → `BLOCK_SPORT_MISMATCH`; Dabble row with no sport → problem. The prefix table is my guess and must be checked against `series_table.json`. |
| D7 | py:228, 381, 389, 509 | MED | `ask` of `None` raises `TypeError` in `sharp_context`, `gate_live`, `gate_shadow` and `replay_row`; one bad row stops the batch. | `ask_ok()`; `BLOCK_ASK_MISSING`, `NOT_EVALUATED_ASK`, `v1_missing = "ask"`. |
| D8 | py:228, 234, 236, 381, 517, 520 | MED | Cent thresholds are compared as floats. `0.93 − 0.03` is exactly `0.9` but `0.95 − 0.03` is `0.9199999999999999`, so `pwf == ask − 0.03` vetoes at some asks and not at others (it matters only for a rounded `pwf`, such as the 4-decimal `pwf_open` in a shadow row). A computed ask such as `0.57 + 0.39` can also land a hair off 0.96. | Integer half-cents for the floor and band; `v1_veto()` with a 1e-9 epsilon. |
| D9 | py:200 | MED | `is_prot` is `"PROT" in series`: a substring test. It is limited to segment 1, so the Protas player-code trap does not fire, but any series with PROT inside its name would pass. | `series.endswith("PROT")`. |
| D10 | py:219, 149, 153, 176 | MED | `params.for_date` raises `KeyError` out of `sharp_context`; `prm.r[fam]` raises for a family with no parameters (the series table lists steals, blocks, PRA and turnovers); a rung with `p_over` of `None` raises in `main_line`. | `NOT_EVALUATED` with `v1_missing` of `params_asof`, `fam_params`; `_valid_rungs()`. |
| D11 | py:215–222 | MED | The L1 freeze is not persisted. The open is recomputed from whatever capture list the caller passes, so a rolling or pruned cache silently re-opens V1, which L1 forbids. `polled_at` of `None` also raises. | Optional `frozen_open` argument; the function returns the dict to persist. |
| D12 | py:307–311, 329–341 | MED | `window(team=None)` means every team. When a leg's team code does not map, `injury_context` reports league-wide events as teammate events. | `window` returns nothing for `None` unless `any_team=True`; an unmapped own team gives null fields. |
| D13 | py:283–298 | MED | Status changes have no flake guard. A player missing for one snapshot and listed again is logged as `NEW_OUT` or `NEW_DTD`, which inflates `own_change_to_out_after_open`. The return side has a persistence guard; the new-listing side does not. | Kind `REAPPEAR` when the status two snapshots back equals the current one. Re-lint still fires on it. |
| D14 | py:410–418 | MED | `dabble_flag` returns `OK` for a band leg with no book line at all, while a one-book leg gets a swap flag: less evidence passes. | `WARN_V1_UNEVALUATED`, reported under `warnings` (it does not fail the slip, since non-NBA legs have no V1 model). |
| D15 | py:458–481 | MED | `prebet_audit` returns PASS for an empty ticket. `if not protected_picks` lets the string `"false"` or `1` count as on. The defaults `relint_games=()` and `stale=()` let a caller who never ran those checks get PASS. | Empty → BLOCK; `protected_picks is True`; `None` defaults give REBUILD / RETRY_QUOTE with a `..._not_evaluated` reason. |
| D16 | py:471–474, 493–495 | MED | The same-player check needs a `player` name. Rows without one (all tracked rows) are never de-duplicated, in the audit or in the Dabble check. | `_player_key()`: ticker player segment first, normalised name second. |
| D17 | py:369–385, 469 | MED | Non-prop legs fall through to the 96c floor. A standing-order ticket with a tail-total booster under 96c is always BLOCKed by the audit, and a non-prop leg at 96c or more is labelled `R1_PASS`, a `*PROT` rule. | `OUT_OF_SCOPE_NON_PROP`; the audit lists such legs in `not_evaluated` and returns `PASS_PROPS_ONLY` at best. |
| D18 | py:379, 412 | MED | Only the exact strings `Out` and `Day-To-Day` block. Any other listed status passes. The Dec 21 snapshot holds only those two values, so there is no effect today. | Any listed status blocks. |
| D19 | py:364–366 | MED | The pregame check accepts any two numbers. A tip in milliseconds against a placement in seconds verifies every leg. The module also cannot tell a trusted tip from a pool fallback start (the known +170 min and +3 h defects). | `_epoch_ok()` rejects millisecond stamps; `tip_source` is carried and logged. Verifying the tip remains the caller's job. |
| D20 | py:398–403 | MED | A stamp in the future (clock skew) gives a negative age and passes every staleness test. | Ages must be between 0 and the cap. |
| D21 | py:491 | MED | `r.get("dabble_flag", "OK")`: a row that was never evaluated passes the slip check. | Missing flag → `not_evaluated` problem. |
| D22 | py:393 | LOW | `gate_shadow` labels every unevaluated band leg `NOT_EVALUATED_L2`, including one with no book line. | `NOT_EVALUATED_OTHER` for reasons other than one-book opens. |
| D23 | py:436 | LOW | `**inj` with `{}` (as the tests pass) leaves the injury fields out of the row; the schema says null. | Defaults filled first. |
| D24 | py:202–210 | LOW | `team_code` raises on a ticker with fewer than 3 segments. `opp_code` returns the first game code when the player code matches neither. Both assume 3-letter codes. | `None` in each case; `game_codes` property. |
| D25 | py:275 | LOW | The partial-pull filter uses the upper median. The jq program body is not in the README, so I cannot say whether it used the same one. With 30 snapshots at 28–30 teams the choice should not matter. | Not changed. **Cannot be decided without running.** |
| D26 | py:311, 345 | LOW | Player matching is exact string equality (no accent or case folding), and `self_return_72h` matches a name on any team. | `_norm()`; own-team filter. |
| D27 | py:423–442 | LOW | The row has no evaluation time and no record of which parameter row was used, so a post-mortem cannot check as-of. | `eval_ts`, `params_D`. |
| D28 | py:36, 545 | LOW | Unused import `field`; output file opened without a `with` block. | Cleaned. |
| D29 | test:36–38 | LOW | The fixture ticker carries date token `26DEC28` while `slate_date` is `2026-12-21`. It is synthetic and holds no result, but it is inconsistent and uses a sealed-date token. | Test file not edited (outside my write scope). Use `26DEC21`. |
| D30 | test, whole file | LOW | No test covers ask exactly 0.96, a `None` ask, an unmapped team, a removal in the final snapshot, an empty ticket, or a missing sport. Those are the cases D1 and D3–D7 fail on. | Add them (list below). |
| D31 | py:220; report §4 | LOW | The report says "freeze V1 at the first eligible open". The code and the jq twin freeze at the first two-way capture even when it has one book, so a later 2-book capture is never evaluated. The tested behaviour is the code's. | Not changed; the spec wording should say "first two-way capture". |
| D32 | py:322–325 | LOW | `_iso_to_epoch` reads the first 19 characters as UTC and ignores any offset suffix. Snapshots on disk end in `Z`, so there is no effect today. | Offsets are applied. |

## Test file: what would happen and what must change

Reading the 17 tests against the **original** module, I found none that must crash or whose expected value is impossible. Whether the 8 `pwf` fixtures match to 7 decimals cannot be decided without running; the arithmetic is the same as the jq, and one fixture (threes YES, rung 1) equals a real placed row in `x799_legs.jsonl` to all printed digits.

Against the **corrected** module the test file needs these edits (it is not in my write scope, so they are listed, not made):

1. Import `cla885_live_sharp` and save the file as `test_cla885_live_sharp.py`.
2. `leg()` helper: add `inj_poll_ts=900` and change the ticker and game token to `26DEC21`. Without the poll stamp, `gate_live` returns `BLOCK_SELF_STATUS_UNVERIFIED` where two assertions expect `R1_PASS` and `V3_TIMING_UNVERIFIED`.
3. `test_staleness`, first case: add `twin_ts=950, inj_poll_ts=900`. Second case: expect `["ask_stale", "injury_poll_stale", "twin_missing"]`.
4. `test_prebet_audit`: pass `relint_games=[]` and `stale=[]` wherever PASS or RETRY_QUOTE is expected.
5. `test_dabble_slip`: add `"sport": "NBA"` to each row.
6. New cases: ask 0.96 gives `R1_PASS`; `pwf` equal to ask − 0.03 vetoes at asks 0.93 and 0.95; a removal in the last snapshot gives `RETURN_PENDING` only; an unmapped game gives REBUILD; an empty ticket gives BLOCK; a second call with `frozen_open` and an empty capture list keeps `pwf_open`.

## Checked and found correct

- `nbsf`, `solve_mu`, `_clip` and `pwf` match the CLA-684 jq programs term for term (44 bisection steps on [0.001, 3n+30], clip at 1e-6, side shift on the log-odds).
- `ParamsTable.for_date` is as-of: latest row with `D ≤` slate date, `KeyError` when none. No separate `params_for_date` function was needed.
- `main_line` matches the jq `min_by` rule (closest to 0.5, then most books).
- L3 holds: only captures with `polled_at < now`, two-way, same slate.
- L2 holds: a one-book open gives `NOT_EVALUATED`.
- The partial-pull filter matches the README rule (drop below median − 3 teams).
- Missing tip or placement gives `V3_TIMING_UNVERIFIED`; the `9999999999` placement sentinel also fails closed.
- `gate_live` order matches the report's table; `prebet_audit` order is BLOCK, REBUILD, RETRY_QUOTE, PASS as the report states.
- `dabble_slip_check` enforces exactly 16 legs.
- The steam rescue never admits; `steam_rescue_status` is `KILLED_OOS_CLA799`.
- No environment read, network call, SQLite access or order code in either file.

## jq checks run for this desk-check

1. `x799_legs.jsonl` tickers: 8 series, all `KXNBA…`, 4 of them ending in `PROT`; 30 team codes, all present in `KALSHI_TO_ESPN_NBA`; every game token is 13 characters; 0 rows where the player code matches neither game code.
2. `data/raw/nba_v2/injuries/2026-12-21_T1445.json`: keys `injuries, season, status, timestamp`; timestamp `2026-12-21T22:45:46Z`; 29 teams; statuses `Out` (95) and `Day-To-Day` (23) only; the path `injuries[].injuries[].athlete.displayName` exists. This matches what `InjuryFeed` expects.
3. Float behaviour: `0.93 − 0.03` prints `0.9` and `0.9 ≤` it is true; `0.95 − 0.90` is `0.04999999999999993`.
4. `x799_legs.jsonl` (3,841 rows): 0 null asks; 0 asks off the cent grid; 0 rows with `pwf` within 2e-9 of ask − 0.03; 0 band rows with a null book count or null `pwf`; 24 placed rows meet the R1 conditions, matching the report. So the corrected `replay_row` should reproduce the CLA-799 `gate_live`, `gate_shadow`, `v1_state` and `dabble_flag` values on this file. **That parity is by construction and has not been run.**

## Not done

- No execution of either module or of the tests.
- The test file was not rewritten.
- The return splits in CLA-799 section 6 were not recomputed with the D2 stamp.
- The series-prefix table in the corrected module was not checked against the full Kalshi series list.
