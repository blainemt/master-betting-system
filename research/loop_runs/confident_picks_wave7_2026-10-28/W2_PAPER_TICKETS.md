# Worker 2 — Paper confident tickets from placeable when legs admit

No push/orders/commit.

## Exclusive scope
- hc_scanner.py, ui_hc_scanner.py, ui_placeable.py, optional scripts/rebuild_freezes placeable
- tests
- research/loop_runs/confident_picks_wave7_2026-10-28/W2_SUMMARY.md

## Goals
1. When placeable has ≥2 admitted legs, HC should form paper 2–4 leg combos under existing combo_reasons (correlation, joint floor, EV).
2. UI: show paper ticket clearly as PAPER / not placed; show joint_p and estimated $10 return.
3. Fixture test with synthetic admitted NHL/NBA legs producing a combo.
4. If production 10-28 still 0 admitted, fixture still proves path; document.

Done: tests + summary.
