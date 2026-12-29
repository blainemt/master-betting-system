# Exp 293 — IDEA-336 NBA prop YES gap >= 6pp forward positive filter, locked now (exploratory spec, NOT a formal prereg). PAPER ONLY, TEST ONLY.
Claimed 293 (owner strategy-lab-exec-2300). Hash-locked before any forward data exists (first eligible game date Dec 10). Read-only on forward_tracker, snapshots.db (mode=ro), exp279_forward/frozen.jsonl. Settlement: settle_status; unsettled excluded.
## Primary (forward, game date PT >= 2026-12-10 and < today)
Population: Exp 286 definition exactly: tracker NBA prop legs (points/rebounds/assists/threes), smallest lead 0-3h, ask .70-.97, ask > bid, mid .03-.97, model_p present, side yes. P_ladder = normal fit on the latest 0-3h pre-tip snapshot slot (>= 4 rungs mid .02-.98, includes the rung, no LOO; exp286_v333a.ladders/fit). gap = model_p - P_ladder. FLAGGED: gap >= 0.06. REST: gap < 0.06.
Write-once ledger exp293_forward/frozen.jsonl per (ticker, side).
P1 PRIMARY = mean e(FLAGGED) - mean e(REST), e = y - a - 0.07 a(1-a), game CI. Gate (once, LOOK_P1.json): >= 14 dates AND >= 100 FLAGGED. KEEP iff CI lower > 0; KILL iff point <= 0; else INCONCLUSIVE.
Descriptive: flagged mean e, hit, hit - model_p, hit - P_ladder; flagged split ask < .80 / .80-.85 / >= .85 (IDEA-60 check); by market.
## V-336a (cell 2): CBB SPREAD YES tracker legs from exp279_forward/frozen.jsonl (gap = model_p - ladder P, Exp 279), FLAGGED gap >= 0.06 minus REST. Gate 14 dates AND 100 flagged -> LOOK_V336a.json.
## m: 2 cells.
## Counterargument up front
46 legs, 6 dates, bin chosen after seeing Exp 286 (post-hoc); IDEA-60 found model-above-ask legs at ask >= .85 lost; many flagged legs sit under the .80 floor, so even a KEEP is not directly bettable.
