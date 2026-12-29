# Desk-check of `CLA-774_scripts/cla774_live_gate_v4.py` against the real pool schema

CLA-801 packaging fork, Dec 28, 2026. Line numbers refer to the file as read at about 11:45 AM PT (209 lines). The port was never executed. Its v4 rules were run here in jq over 103 prewarm snapshots (`p3_v4_gate_by_snapshot.jsonl`, Dec 26 19:19 to Dec 28 11:40 PT, quotes only).

Pool facts the port does not handle:
- Pool legs carry no per-leg quote stamp, only the snapshot `generated_pt`.
- `sharp_age_min` is `0.0` on every sharp leg and `null` on the rest. It reflects cache mtime (CLA-635), not book age.
- `sharp_info` holds `fetched` counts and source paths, with no timestamps.
- `start_utc` uses a `+00:00` offset.
- `start_source` is either `odds_api_commence` or `kalshi_occurrence_datetime(unreliable)`.
- `injury_status` is one of `Not listed`, `Active` or null.
- In the 11:21 build, all 148 `prot_prop` legs have `protected` true.

| # | Where | Severity | Defect | Fix in v4.1 (`cla801_live_gate_v41.py`) |
|---|---|---|---|---|
| 1 | :45, :101 | **Critical** | `quote_ts` defaults to None and `H_QUOTE_STALE` fires on every gate call. The pool has no quote stamp, so every non-blocked leg is HOLD at build. In jq over 103 snapshots this gave **0 ELIGIBLE**. `ladder()` always returns `RUNG_INFEASIBLE` at a 1.0x ceiling, and `dabble16()` always returns `DABBLE16_SHORT`. | `Ctx.stage`. S1 applies only at `stage="place"`. At build, the quote time is the pool scan. |
| 2 | :50–52, :76, :94, :110–115 | **High** | `gate()` appends to the leg's own `block`/`hold`/`flag` lists and sets `leg.verdict`. A second gate call on the same Leg, as in the S2 placement re-gate, duplicates codes and can never clear a build-time block or hold. Re-gating cannot work. | Frozen `Leg`. `gate()` returns a new `Verdict` with tuples (`test_purity`). |
| 3 | :95–96 | **High** | `H_NHL_GOALIES_UNCONFIRMED` is unconditional, with no release input. NHL legs can never become ELIGIBLE. That contradicts CLA-774 §2.6, which admits NHL after the ~2:30 PM PT confirmation. | `goalies_confirmed: Optional[bool]` overrides a time proxy: generated PT ≥ 14:30 on the game's PT date. |
| 4 | :99 | **High** | `H_INJURY_CHANGED` compares raw strings, with None mapped to "Not listed". A leg with status "Active" and no `injury_status_at_build` counts as changed. This brings back the Active hold that I1 removed. On average 0.24 non-blocked Active legs per snapshot; 25 leg-instances across the 103 builds. A Not listed → Active clearance also holds. | Both statuses go through `CLEAR_INJURY` normalisation. The rule fires only at `stage="place"` and only when the build status is known. |
| 5 | :103 | Medium | S3 needs `sharp_fetch_ts`, which the pool never provides. Per-leg `sharp_age_min` is 0.0 or null. `uses_sharp_input` defaults to False, so the rule is inert. If a caller set it True without a stamp, every booster would be held. | Build-level sharp age = minutes since the last snapshot with `sharp_info.fetched > 0` (`sharp_age_by_snapshot`). Hold `prob_source == "sharp"` legs when the age is > 40 or unknown. |
| 6 | :105 | Low | I3 is inert: `news_in_snapshot` defaults to True and no news feed is wired. CLA-708 measured ESPN detection lag at a median of 128 min, so the rule could not fire in time anyway. | Not ported as a hold. Documented as inert until a feed with a known lag exists. |
| 7 | :114 | Medium | The S2 flag is recomputed from `start − now` on every call. At placement it measures placement lead, not build lead, and the build time is never recorded. | Flag set only at `stage="build"`. `verdict_at_build` is carried into the placement shadow row. |
| 8 | :113 | Cosmetic | `F_WIDE_5_8C` is also set on blocked legs. | Flag only when there is no block. |
| 9 | :156, :162 | Medium | There is no 50X rung. The 1000X target is None, so that rung is always "feasible" and takes the whole pool. | Finite targets 50→110, 100→220, 250→650, 500→1600, 1000→3400 posted (`LADDER_TARGETS`). Every rung goes through `rung_check`. |
| 10 | :199–208 | Medium | `shadow_row` omits fields that CLA-774 §4.3 promises: `quote_ts`, `sharp_fetch_ts`, `start_source`, `verdict_at_build`/`verdict_at_place`, `flipped`, `replaced_by`, `stake_usd`. There is no ticket-row function at all. | `shadow_leg_row` (`cla801.leg_gate.v41`) and `shadow_ticket_row` (`cla801.ticket.v41`). |
| 11 | (missing) | Medium | There is no re-gate/replace function, although S2 is the main rule. `capped()` cannot exclude a flipped player, so a naive refill could take another rung of that same player, which the standing order forbids. | `regate_and_replace()` excludes flipped players' keys from the refill (`test_regate_switches_player`). |
| 12 | :25–28 | Low | `_ts` slices `[:19]` and drops the offset. That is correct for `+00:00` start times, but a PT-offset string such as `generated_pt` (−08:00) lands 8 h off. `strptime` raises on the space-separated stamps found in tracker files (CLA-641). | `parse_epoch` uses `fromisoformat`, accepts `Z` and space separators, and honours the offset. |
| 13 | :189 | Low | The Dabble tie-break is (−mid, width, ticker). The executed jq uses (−mid, width, pool order), so the 16th leg can differ on ties. | Stable sort on (−mid, width) in input order, matching the jq. Pinned by the fixture parity test. |
| 14 | :137, :22 | Low | `NHL_GAME_CAP == GAME_CAP`, so the NHL branch does nothing. CLA-678 retired the NHL team cap anyway. | Single `GAME_CAP = 2`. |
| 15 | :68–69 | Low | `player_key` raises IndexError on a prop ticker with fewer than three segments. | Falls back to the whole ticker. |
| 16 | :77 | Low | `B_INGAME` trusts `start_utc` even when `start_source` is the unreliable Kalshi fallback, whose stamps run ~3 h late (CLA-704). Such a leg in play shows HOLD (`H_START_UNTRUSTED`), not BLOCK. It is still never placed. | Kept for jq parity; noted. Fail-closed either way. |
| 17 | :79, :15 | Low | The sport test is case-sensitive, so a lowercase `nba` from tracker-style rows is blocked as non-core. | Callers must pass pool-style uppercase; the adapter documents this. |
| 18 | :128–129 | Low | `tau()` divides by `log(ask)`. Ask 1.0 gives ZeroDivisionError and mid 0 gives ValueError if it is called outside the ELIGIBLE set. `ladder()` only calls it on ELIGIBLE legs, so this is latent. | Same guard (callers pass ELIGIBLE or non-blocked legs only, where ask ≤ 0.99 and width ≤ 8c). |

Not defects: PROT detection uses `kind`, not a ticker substring, so the Protas trap is avoided. The one-sided book case (bid 0, so mid = ask/2) is blocked by the width test. The Poisson-binomial index is correct (d[k] = P(k misses)).
