# Pre-Flight — 2026-12-25 DEN @ GSW (7:30 PM PT), readiness check

Generated 2026-12-25 ~6:15 PM PT by Bet Placer (BP-72, Memory Auditor `ask-ixfl64`). Read-only. No bets placed, no RFQs submitted.

## Dec 25 Pre-Flight gap (from `research/results_grading/preflight_audit_2026-12-25.md`, commit `994a6671c`)
- `research/preflight/REJECT_LOG.jsonl`: **0** entries dated `2026-12-25` (rechecked 6:15 PM PT).
- `research/preflight/2026-12-25_*.md`: **0** files before this one.
- **14 / 14** settled Dec 25 tickets skipped Pre-Flight (11 afternoon MIA@BOS tickets + `D25W3L_500`, `D25W3_1000`, `blaine_manual` 34LI2IMEF). Wave 4, Wave 4 PROT and Wave 5 also have no Pre-Flight log.
- Standing rule (BLAINE_STANDING_ORDERS.md, Dec 11 2026 9:28 PM PT): one-off or manual waves are not exempt. Every Kalshi wave, including any placed directly by Grok Bot, writes a Pre-Flight log before fills and needs the :8787 model up. This applies to every Dec 26+ wave.

## Readiness before DEN @ GSW tip (7:30 PM PT)
- **Model server :8787:** listening (python3). `GET /` -> 200, `GET /status` -> 200. `GET /health` -> 404 (no such route; use `/status`). The `/status` page reports "Ranked pregame legs: 0" and "Near-tip collector: stopped", so saved model evidence is thin; leg model_p must come from a fresh model read, not this page.
- **Live Kalshi cash (read-only):** **<redacted>**; portfolio value <redacted>; resting orders 0.
- **Availability (`research/availability/2026-12-25.md`, 6:09 PM PT full pass, official NBA `09_00PM ET`):**
  - DEN Out: Trevon Brazile, DeMar DeRozan, Rui Hachimura (illness), Spencer Jones.
  - GSW Out: Jimmy Butler III, De'Anthony Melton, Moses Moody, Kristaps Porzingis.
  - GSW Questionable: **Stephen Curry** (right elbow). Beat writers at 5:48 PM PT say he is expected to play; unconfirmed vs official active list. Treat Curry legs as Q until confirmed.
  - GSW Probable: Draymond Green (left abdominal).
  - Availability audit of 12 unsettled Dec 25 tickets: 0 Q/O/D/Out hits on DEN@GSW players.

## Required before any further Dec 25 / Dec 26+ placement
1. Write a Pre-Flight log here (or append `REJECT_LOG.jsonl`) before fills, including one-off and manual waves.
2. Confirm :8787 is up and use our model probability per leg.
3. Re-check availability right before entry (Curry Q).
4. After accept, run `verify_post_placement_fills` on the ticker's API fills and report any `extra_fills_detected` (Wave 4 PROT had 8 unlogged extra fills).
5. Receipts must carry a positive payout-multiple `target_multiple` (`validate_receipt_schema` now rejects null, <= 0, non-numeric).
