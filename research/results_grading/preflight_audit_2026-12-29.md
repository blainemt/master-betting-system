# Pre-Flight Audit — 2026-12-29

Updated: Dec 29, 2026 ~11:42 PM PT (Results & Grading evening settlement check).

Scope: 36 Dec 29 tickets that have settled today, including `D29_NIGHT_2`, which settled at 10:06 PM PT.

## Sources checked
- `research/preflight/REJECT_LOG.jsonl`: **0** entries dated `2026-12-29` (625 lines, last dated `2026-12-23`).
- `research/preflight/2026-12-29_*.md`: **0** files.
- `research/preflight/receipts/2026-12-29/`: 6 receipts, all for the five morning `D29_OPEN_*` tickets (`D29_OPEN_1000X` has two). Every receipt verdict is **UNVERIFIED**, with 0 blocks. No receipt for any `D29_LIVE_*`, `D29_LIVE80_*`, or `D29_NIGHT_2` ticket.

## Counts
| Item | Count |
|---|---:|
| False rejects (rejected or swapped out, then hit) | 0 |
| False passes (passed Pre-Flight, then missed) | 0 |
| Settled tickets with UNVERIFIED Pre-Flight | 5 |
| UNVERIFIED checks on those receipts (latest receipt per ticket) | 335 |
| Settled tickets that skipped Pre-Flight | 31 |

False rejects are 0 because the reject log has no Dec 29 flags. False passes are 0 because no settled ticket has a PASS verdict.

UNVERIFIED check counts on the receipt used at placement:
- D29_OPEN_50X: 73
- D29_OPEN_100X: 38
- D29_OPEN_250X: 58
- D29_OPEN_500X: 81
- D29_OPEN_1000X: 85

Skipped:
- User-directed one-off skip: D29_RINSER_CBB, D29_RINSER_CBB_ML, D29_RINSER_CBB_ALT80, D29_RINSER_NBA.
- No receipt and no verdict on the fill row: D29_RINSER_CBB_ALT90, D29_RINSER_CBB_90FLOOR, D29_RETRY_500X, D29_RETRY_1000X, D29_RINSER_LOCKS75, D29_PM_50X, D29_PM_100X, D29_PM_250X, D29_PM_500X, D29_PM_1000X, D29_NBANHL_50X, D29_NBANHL_100X, D29_NBANHL_250X, D29_NBANHL_500X, D29_NBANHL_1000X, untracked `5UBI6HWBR`, D29_LIVE_50X, D29_LIVE_100X, D29_LIVE_250X, D29_LIVE_500X, D29_LIVE_1000X, D29_LIVE80_50X, D29_LIVE80_100X, D29_LIVE80_250X, D29_LIVE80_500X, D29_LIVE80_1000X, D29_NIGHT_2.

`D29_NIGHT_2` lost. Missed leg: Air Force/Utah full-game over 187.5 NO (side_ask 0.78). ESPN final/OT Air Force 98, Utah 95, total 193. The San Diego St./UCLA over 169.5 NO leg hit (total 169). Both legs had side asks under 0.80 (0.78 and 0.55). The fill note says the floor was lowered to model_p >= 0.80 per Blaine at 8:56 PM PT.

Build-process note: `D29_NIGHT_2` and the 10 earlier live tickets were placed with no Pre-Flight receipt. Legs priced under an 80% ask were accepted because the floor was applied to model_p, not to the ask. That is a placement-process issue, not a model-tail change.

## 11:13 PM PT check

No tickets settled after the 10:08 PM PT check. Fourteen Houston/Lakers player-prop markets finalized later; on the already-lost Dec 29 tickets those legs were hits, except Tari Eason 2+ rebounds YES, which voided (Kalshi scalar, Cancelled) on D29_OPEN_50X and D29_OPEN_1000X. No new miss, so false-reject, false-pass, UNVERIFIED, and skipped-Pre-Flight counts are unchanged.
