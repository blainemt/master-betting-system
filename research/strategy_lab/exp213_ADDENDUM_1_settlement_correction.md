# Exp 213 ADDENDUM 1 — settlement-status correction (written 6:53 PM PT Dec 8 2026)
Exp 213 (EXPERIMENT_LOG, heading stamped "~6:05 PM PT") said no Dec 8 ticket had settled. That was wrong. Exp 213 relied on data/real_kalshi_combos.jsonl settlement rows only, and the ledger lagged Kalshi.
The Exp 213 text and files are not edited. Also: that heading used "~", which breaks CHECKLIST item 1 (5th repeat); this addendum is stamped from `date '+%-I:%M %p'`.

Facts from Kalshi PUBLIC unauthenticated GET /markets (checked 6:48 PM PT, exp214_dec08_settlement_check.py, output exp214_dec08_settlement.json). Times are the combo market settlement_ts converted to PT:
- BBa NO 5:16 PM, BCb NO 5:16 PM, BFa NO 5:16 PM, BGa NO 5:16 PM, CCa NO 6:02 PM, BAa NO 6:03 PM, CBa NO 6:13 PM, DAa NO 6:26 PM, HAa NO 6:36 PM: 9 of 10 settled, all LOST. QBa was still active.
- The combos ledger had settlement rows for only 6 of the 9 at the time of the check (BAa, BBa, BCb, BFa, BGa, CCa); CBa, DAa and HAa were settled on Kalshi but missing from the ledger.
- A combo goes NO at its first missed leg, and leg markets finalize at each game's end, so only part of each ticket's legs are finalized: BAa 3/24, BBa 20/40, BCb 21/50, BFa 9/30, BGa 28/55, CBa 18/39, CCa 19/43, DAa 5/33, HAa 13/31 (81 of 237 unique legs). Missed-leg counts below are therefore lower bounds.
- Missed legs (unique, 15): CBB total OVER Bucknell@UMBC 119.5 / 120.5 / 122.5, Bethune-Cookman@Virginia 133.5 / 141.5, Omaha@Texas Tech 121.5 / 130.5, Bryant@Kentucky 121.5 / 128.5; CBB spread NO Syracuse 22.5, Hofstra 6.5, Evansville 5.5, Wake Forest 41.5, Delaware State 12.5; NBA Paul George PTS 10+ YES (HAa).
- Exp 213 scout-215 result (n 36, not replicated) is unaffected; it used the tracker, not Dec 8 settlements.
