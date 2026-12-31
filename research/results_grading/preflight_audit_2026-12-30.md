# Pre-Flight Audit — 2026-12-30

Updated: Dec 30, 2026 ~3:20 PM PT (Results & Grading evening settlement check).

Scope: 3 Dec 30 tickets that settled at 11:28 AM PT: D30_AM_50X, D30_AM_100X, D30_AM_250X. All three lost.

## Sources checked
- `research/preflight/REJECT_LOG.jsonl`: **0** entries dated `2026-12-30` (625 lines, last dated `2026-12-23`).
- `research/preflight/2026-12-30_*.md`: **0** files.
- Placed receipts:
  - `research/preflight/receipts/2026-12-30/D30_AM_50X_e52f0e871259e9f2.json` — UNVERIFIED, 7 unverified checks, 0 blocks, 0 flags.
  - `research/preflight/receipts/2026-12-30/D30_AM_100X_8d45e39b2e71f904.json` — UNVERIFIED, 7 unverified checks, 0 blocks, 0 flags.
  - `research/preflight/receipts/2026-12-30/D30_AM_250X_2a468b5dacdb2862.json` — UNVERIFIED, 7 unverified checks, 0 blocks, 0 flags.

## Counts
| Item | Count |
|---|---:|
| False rejects (rejected or swapped out, then hit) | 0 |
| False passes (passed Pre-Flight, then missed) | 0 |
| Settled tickets with UNVERIFIED Pre-Flight | 3 |
| UNVERIFIED checks on those receipts | 21 |
| Settled tickets that skipped Pre-Flight | 0 |

False rejects are 0 because the reject log has no Dec 30 flags and these receipts have 0 blocks. False passes are 0 because none of the three settled tickets has a PASS verdict.

Each receipt's 7 unverified checks are: sharp_consensus on the Penn St. team total, sharp_consensus on the Kentucky spread, sharp_consensus on Jeremiah Fears 2+ assists, officials_context, weather_context, pace_context, and rfq_quote_shopping_log. The missed Auburn leg is not in that unverified list. On each receipt the Auburn NO leg checks are calibrated PASS, core_sport PASS, dup_no PASS, open_market PASS, sharp PASS.

Missed legs:
- D30_AM_50X: Auburn over 45.5 NO, side_ask 0.89. ESPN final Auburn 61, Louisville 17.
- D30_AM_100X: Auburn over 48.5 NO, side_ask 0.92. Same final.
- D30_AM_250X: Auburn over 48.5 NO, side_ask 0.92. Same final.

Still open, not graded here: D30_AM_500X and D30_AM_1000X are UNVERIFIED. Later Dec 30 fills include receipts marked BLOCK (D30_RERUN_50X/100X/250X/1000X and D30_MAX_*) and FLAG (GB214 live tickets and D30_TRUEMAX_1000X). Those tickets have not settled.

## Update: Dec 30, 2026 ~4:07 PM PT evening settlement check

No newly settled tickets since the 3:07 PM PT check. Settled Dec 30 counts are unchanged.

| Item | Count |
|---|---:|
| False rejects (rejected or swapped out, then hit) | 0 |
| False passes (passed Pre-Flight, then missed) | 0 |
| Settled tickets with UNVERIFIED Pre-Flight | 3 |
| UNVERIFIED checks on those receipts | 21 |
| Settled tickets that skipped Pre-Flight | 0 |

`research/preflight/REJECT_LOG.jsonl` still has 0 entries dated 2026-12-30 (625 lines, last dated 2026-12-23). No `research/preflight/2026-12-30_*.md` files.

Four later Dec 30 fills are still open and are not graded here: D30_PM_LADDER_100X, D30_PM_LADDER_250X, D30_PM_LADDER_R2_50X, D30_PM_LADDER_R2_1000X. Each placed receipt is FLAG.

Later finalization on an already-lost ticket from the Dec 25 bowl card: BOWL20_ML Kentucky wins YES missed (ESPN final Penn State 27, Kentucky 20; side_ask 0.62). The Dec 25 Pre-Flight log `research/preflight/2026-12-25_bowl20_ml_preflight.md` lists that leg in a price table and records no pass, reject, or swap verdict, so this miss is not counted as a false pass or a false reject.

## Update: Dec 30, 2026 ~5:08 PM PT evening settlement check

No newly settled tickets since the 4:07 PM PT check. Settled Dec 30 counts are unchanged.

| Item | Count |
|---|---:|
| False rejects (rejected or swapped out, then hit) | 0 |
| False passes (passed Pre-Flight, then missed) | 0 |
| Settled tickets with UNVERIFIED Pre-Flight | 3 |
| UNVERIFIED checks on those receipts | 21 |
| Settled tickets that skipped Pre-Flight | 0 |

No open Dec 30 ticket has a finalized missed leg. Later finalizations on already-lost Dec 29 retry tickets are recorded in `preflight_audit_2026-12-29.md`.


## Update: Dec 30, 2026 ~6:08 PM PT evening settlement check

No newly settled tickets since the 5:08 PM PT check. Settled Dec 30 counts are unchanged.

| Item | Count |
|---|---:|
| False rejects (rejected or swapped out, then hit) | 0 |
| False passes (passed Pre-Flight, then missed) | 0 |
| Settled tickets with UNVERIFIED Pre-Flight | 3 |
| UNVERIFIED checks on those receipts | 21 |
| Settled tickets that skipped Pre-Flight | 0 |

research/preflight/REJECT_LOG.jsonl still has 0 entries dated 2026-12-30 (625 lines, last dated 2026-12-23). No research/preflight/2026-12-30_*.md files.

Later finalization on the three already-lost Dec 30 morning tickets: Oakland wins by over 14.5 points NO missed on D30_AM_50X, D30_AM_100X, and D30_AM_250X (ESPN final Oakland 72, Green Bay 57; side_ask 0.88). On the D30_AM_50X receipt that leg's checks are calibrated PASS, core_sport PASS, dup_no PASS, open_market PASS, sharp PASS. The ticket verdict is UNVERIFIED, and the same is true of the D30_AM_100X and D30_AM_250X receipts, so this miss is not counted as a false pass. Bucknell wins by over 17.5 points NO hit on the same three tickets.

No open Dec 30 ticket has a finalized missed leg.

## Update: Dec 30, 2026 ~7:06 PM PT evening settlement check

No newly settled tickets since the 6:08 PM PT check. Settled Dec 30 counts are unchanged.

| Item | Count |
|---|---:|
| False rejects (rejected or swapped out, then hit) | 0 |
| False passes (passed Pre-Flight, then missed) | 0 |
| Settled tickets with UNVERIFIED Pre-Flight | 3 |
| UNVERIFIED checks on those receipts | 21 |
| Settled tickets that skipped Pre-Flight | 0 |

research/preflight/REJECT_LOG.jsonl still has 0 entries dated 2026-12-30 (625 lines, last dated 2026-12-23). No research/preflight/2026-12-30_*.md files.

Later finalization on the three already-lost Dec 30 morning tickets: Jeremiah Fears 2+ assists YES hit on D30_AM_50X, D30_AM_100X, and D30_AM_250X (ESPN box score 3 assists; side_ask 0.93). A hit is not a false pass. No open Dec 30 ticket has a finalized missed leg.

## Update: Dec 30, 2026 ~8:10 PM PT evening settlement check

No newly settled tickets since the 7:06 PM PT check. Settled Dec 30 counts are unchanged.

| Item | Count |
|---|---:|
| False rejects (rejected or swapped out, then hit) | 0 |
| False passes (passed Pre-Flight, then missed) | 0 |
| Settled tickets with UNVERIFIED Pre-Flight | 3 |
| UNVERIFIED checks on those receipts | 21 |
| Settled tickets that skipped Pre-Flight | 0 |

research/preflight/REJECT_LOG.jsonl still has 0 entries dated 2026-12-30 (625 lines, last dated 2026-12-23). No research/preflight/2026-12-30_*.md files.

Fifteen Dec 30 positions were cashed out between 7:34 PM PT and 8:36 PM PT. They are not formally settled, so they are not counted in the settled-ticket table. None of those cashed-out markets has a finalized missed leg. Placement receipts on the cashed-out tickets were FLAG, BLOCK, or UNVERIFIED, not PASS.

Two positions remain open: D30_PM_LADDER_100X and D30_PM_LADDER_250X, both FLAG. Neither has a finalized missed leg.

Later finalizations on the three already-lost Dec 30 morning tickets were hits: Boston spread NO and Boston/Chicago team totals. A hit is not a false pass. Those three tickets remain UNVERIFIED.


## Update: Dec 30, 2026 ~9:10 PM PT evening settlement check

Five Dec 30 markets formally settled at 9:16 PM PT: D30_GB214_LIVE_RETRY_250X settled YES; D30_PM_LADDER_100X, D30_PM_LADDER_250X, D30_PM_LADDER_R2_50X, and D30_PM_LADDER_R2_1000X settled NO.

research/preflight/REJECT_LOG.jsonl still has 0 entries dated 2026-12-30 (625 lines, last dated 2026-12-23). No research/preflight/2026-12-30_*.md files.

| Item | Count |
|---|---:|
| False rejects (rejected or swapped out, then hit) | 0 |
| False passes (passed Pre-Flight, then missed) | 0 |
| Settled tickets with UNVERIFIED Pre-Flight | 3 |
| UNVERIFIED checks on those UNVERIFIED receipts | 21 |
| Settled tickets with FLAG Pre-Flight | 5 |
| UNVERIFIED checks on the 5 FLAG receipts | 54 |
| Settled tickets that skipped Pre-Flight | 0 |

The five newly settled receipts are FLAG, not PASS, so the Shamet miss is not counted as a false pass. On each of the four tickets that carried Landry Shamet 1+ threes YES, that leg's checks were calibrated PASS, core_sport PASS, open_market PASS, player_status PASS, prot_yes_player_prop PASS, and sharp UNVERIFIED. Injury status on the receipt: Not listed. The FLAG itself was duplicate NO-leg reuse across tickets, not a Shamet reject.

UNVERIFIED checks on the FLAG receipts: D30_PM_LADDER_100X 10, D30_PM_LADDER_250X 8, D30_PM_LADDER_R2_50X 13, D30_PM_LADDER_R2_1000X 12, D30_GB214_LIVE_RETRY_250X 11. Total 54.

D30_GB214_LIVE_RETRY_250X settled YES with 18 hits and no miss.

Later finalizations on the three already-lost morning tickets were hits, so they do not change the false-pass count. Those three remain UNVERIFIED.


## Update: Dec 30, 2026 ~9:34 PM PT formal settlements of earlier cash-outs

Twelve more Dec 30 markets formally settled at 9:34 PM PT, all previously cashed out. Seven markets settled YES with every leg hit. Five D30_RERUN markets settled scalar because Kevin Durant 2+ rebounds YES was void. No new missed leg.

| Item | Count |
|---|---:|
| False rejects (rejected or swapped out, then hit) | 0 |
| False passes (passed Pre-Flight, then missed) | 0 |
| Settled tickets/markets with UNVERIFIED Pre-Flight | 6 |
| Settled markets with FLAG Pre-Flight | 8 |
| Settled markets with BLOCK Pre-Flight | 6 |
| Settled tickets that skipped Pre-Flight | 0 |

Dec 30 settled markets now: 3 morning UNVERIFIED + 5 at 9:16 PM PT FLAG + 12 at 9:34 PM PT. The 9:34 group is 3 UNVERIFIED (D30_AM_500X, D30_AM_1000X, D30_RERUN_500X), 6 BLOCK markets (D30_RERUN_50X/100X/250X/1000X and the two MAX markets), and 3 FLAG (D30_GB214_LIVE_500X, D30_GB214_LIVE_1000X, D30_TRUEMAX_1000X).

None of these receipts is PASS, so there is no false pass. REJECT_LOG.jsonl still has 0 entries dated 2026-12-30. The BLOCK receipts were placed anyway; that is a build-process issue, not a model miss. Those tickets were cashed out at a profit and did not miss a leg.
