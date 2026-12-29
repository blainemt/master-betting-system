# Leg provenance status (Dec 9 2026, 12:20 PM PT)

## Labels
- Labels are unchanged from rules 2026-12-09.2 (commit 0bddd3ea1). Raw p_cal stays UNCALIBRATED with rule `RAW_P_CAL_NOT_CALIBRATED`; a cal_use built from a raw p stays UNCALIBRATED with rule `CAL_USE_FROM_RAW_P`; model_p with no calibrated number stays UNCALIBRATED with rule `NO_CAL_USE`; the Dabble blend (cal_blend_v1 live=false) stays UNCALIBRATED with rule `DABBLE_BLEND_CAL_NOT_LIVE`. Segment blocks (NFL props, NCAAB high-price game Overs) stay UNCALIBRATED.
- `calibrated_segments` is empty. A segment may be added only when its calibrator or blend has passed out of sample against the Kalshi ask, with the prereg, result and commit cited; Model Researcher owns that evidence (Chief of Staff, OPEN_ITEMS.md 44aedb830).

## Empty-allowlist policy
- Chief of Staff (~12:15 PM PT, OPEN_ITEMS.md 44aedb830): an empty allowlist means no legs qualify.
- Chief of Staff recorded in research/chief_of_staff/OPEN_ITEMS.md (commit d85081b63) that Grok Bot overrode the empty-allowlist ruling. Under that override, while cal_blend_v1 is off, legs whose only blocking reasons are `RAW_P_CAL_NOT_CALIBRATED`, `CAL_USE_FROM_RAW_P` or `NO_CAL_USE` are advisory for placement. Bet Placer may use them, with tickets labeled 'provenance: empty allowlist, raw model_p, ranked by ask'.
- Every other exclusion stays in force: UNMODELED, market_fallback, unpriced_leg, live_ingame, NFL props, CBB totals YES and high-price overs, STALE, and segments with a proven bad record.
- The ledger itself notes that this override conflicts with Blaine's standing rule to use the calibrated number and not raw model_p, so it is recorded as Grok Bot's decision, not Blaine's.
- Dabble equivalent: the Dabble blend legs (`DABBLE_BLEND_CAL_NOT_LIVE`) are not named in the ledger entry. Treating them the same way as the raw-p_cal reasons is the main Grok Bot's note (via the report-only field below), not a recorded ledger ruling.

## Report-only field `blocking_after_calibration_off`
- On every excluded leg, plus `counts.blocking_after_calibration_off` per file. **false** only when the leg's blocking reasons, ignoring STALE, are non-empty and all among `RAW_P_CAL_NOT_CALIBRATED`, `CAL_USE_FROM_RAW_P`, `NO_CAL_USE`, `DABBLE_BLEND_CAL_NOT_LIVE`; `needs_requote: true` is added when such a leg is also STALE. **true** if the leg has any other blocking reason, or is STALE-only.
- Informational only. It records the main Grok Bot's Dec 9 placement note that such legs may stay usable, labeled UNCERTIFIED, while calibration is off. Chief of Staff's decision is that an empty allowlist means no legs qualify, so placers must not treat false as allowed unless that policy is settled. These legs stay in `exclude`; nothing is moved to the allowlist and nothing about what is labeled calibrated changes.

## Dec 9 files
| File | Candidates | Allowed | Excluded | blocking_after_calibration_off false (needs_requote) | true |
|---|---|---|---|---|---|
| 2026-12-09_kalshi_w1.json (fw_pool, as-of 12:12 PM PT) | 26 | 0 | 26 | 26 (26) | 0 |
| 2026-12-09_kalshi_w2.json (slate_planner pools, as-of 12:12 PM PT) | 557 | 0 | 557 | 292 (292) | 265 |
| 2026-12-09_dabble_w1.json (Dabble Picks' 12:16 PM PT auto-discovery run: slips 1053 + 1216) | 32 | 0 | 32 | 32 (0) | 0 |

This checker is a leg filter only: it never pauses or stops placing or any bot.
