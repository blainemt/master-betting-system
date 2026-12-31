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

## Update: Dec 30, 2026 ~5:08 PM PT evening settlement check

No newly settled Dec 29 tickets. The last unfinalized legs on two already-lost tickets that skipped Pre-Flight finalized as hits. ESPN final: Akron 81, Massachusetts 70, total 151.

- D29_RETRY_500X: Akron/Massachusetts full-game over 128.5 YES hit. Now graded_complete: 71 hit / 9 miss / 1 void / 0 unfinalized.
- D29_RETRY_1000X: Akron/Massachusetts full-game over 165.5 NO hit. Now graded_complete: 75 hit / 3 miss / 0 void / 0 unfinalized.

Counts unchanged: false rejects 0, false passes 0, 5 settled tickets UNVERIFIED, 31 settled tickets skipped Pre-Flight.

## Update: Dec 30, 2026 ~7:06 PM PT evening settlement check

No newly settled Dec 29 tickets. Two previously unfinalized Buffalo legs finalized as hits on four already-lost tickets that skipped Pre-Flight. ESPN final/SO: Florida 4, Buffalo 3.

- D29_NBANHL_100X: Buffalo/Florida full-game over 3.5 goals YES hit and Buffalo over 5.5 goals NO hit. Now 62 hit / 3 miss / 0 void / 6 unfinalized. Still not graded_complete.
- D29_NBANHL_250X: same two legs hit. Now 68 hit / 5 miss / 1 void / 7 unfinalized.
- D29_NBANHL_500X: same two legs hit. Now 82 hit / 5 miss / 1 void / 7 unfinalized.
- D29_NBANHL_1000X: same two legs hit. Now 76 hit / 4 miss / 1 void / 7 unfinalized.

Counts unchanged: false rejects 0, false passes 0, 5 settled tickets UNVERIFIED, 31 settled tickets skipped Pre-Flight.

## Update: Dec 30, 2026 ~8:10 PM PT evening settlement check

No newly settled Dec 29 tickets. Previously unfinalized Edmonton/Boston legs finalized as hits on four already-lost tickets that skipped Pre-Flight. ESPN final: Boston 1, Edmonton 4, total 5.

- D29_NBANHL_100X: Edmonton over 5.5 NO hit and Edmonton/Boston over 3.5 YES hit. Now 64 hit / 3 miss / 0 void / 4 unfinalized.
- D29_NBANHL_250X: those two plus Boston over 5.5 NO hit. Now 71 hit / 5 miss / 1 void / 4 unfinalized.
- D29_NBANHL_500X: same three hits. Now 85 hit / 5 miss / 1 void / 4 unfinalized.
- D29_NBANHL_1000X: same three hits. Now 79 hit / 4 miss / 1 void / 4 unfinalized.

Counts unchanged: false rejects 0, false passes 0, 5 settled tickets UNVERIFIED, 31 settled tickets skipped Pre-Flight.

## Update: Dec 30, 2026 ~10:10 PM PT evening settlement check

No newly settled Dec 29 tickets. The last unfinalized leg on four already-lost tickets that skipped Pre-Flight finalized as a hit: Toronto over 5.5 goals NO, side_ask 0.97 (Kalshi result no, expiration_value 2).

- D29_NBANHL_100X: now graded_complete, 68 hit / 3 miss / 0 void / 0 unfinalized.
- D29_NBANHL_250X: now graded_complete, 75 hit / 5 miss / 1 void / 0 unfinalized.
- D29_NBANHL_500X: now graded_complete, 89 hit / 5 miss / 1 void / 0 unfinalized.
- D29_NBANHL_1000X: now graded_complete, 83 hit / 4 miss / 1 void / 0 unfinalized.

The new leg is a hit, so it is not a false pass. Counts unchanged: false rejects 0, false passes 0, 5 settled tickets UNVERIFIED, 31 settled tickets skipped Pre-Flight. REJECT_LOG.jsonl still has 0 entries dated 2026-12-29.
