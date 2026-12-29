# Exp 112 / 110 / 111 and Exp 107 correction — 2026-12-02 ~12:12 AM PT

Paper only. Exploratory/unregistered. No builder/placer change. No Nov 28-29 rule picking.

## Exp 107 descriptive correction (IDEA-144)

jsonl is 583 rows. T1a settled NO at 10:40:41 PM PT Dec 1, pnl −$1.0145. Forced shorts are 1 win, 2 losses: +0.8722 −1.0149 −1.0145 = **−$1.1572**, not −$0.1427. HP floor still blocks the three H losses (−$3.1187) and 0 wins. Still not enough to adopt a cap. Formal verdict unchanged: INCONCLUSIVE, high confidence.
IDEA-56 confirm: date_min=2026-11-20, date_max=2026-11-27, n_days=7, n_games=86, TOO SHORT.

## IDEA-147 (Exp 112) — FROZEN / NOT YET SCOREABLE, high confidence

Exp 108 script + seed 145 frozen as `exp112_idea147_frozen_overlap.py` (SHA-256 5af05fda…f15e76f9) and `exp112_idea147_frozen_spec.md`. Metric: P(at least one ticket hits), disjoint vs overlap, matched eq_EV, night-clustered CI. 14 new included nights starting Dec 2; shape not re-picked. Fewer-shared-games within 0.01 cal_EV is a paper-only candidate tiebreak only. Do not adopt a hard max-1-shared-game rule (Exp 108 CIs include 0). Included nights so far: 0.

## IDEA-148 (Exp 110) — spec written, backfill complete

Receipt-field spec for the placer owner: `exp110_idea148_receipt_field_spec.md`. Backfill (research/strategy_lab only, not the data/ ledger): 97 Nov 20-30 tickets; 0/97 have cal_joint or cal_EV_filled; those fields are not recomputable from frozen legs (no cal_p). 84/97 have legs, 60 ask_joint, 58 model_joint, 97 allin_mult, 97 label, 13 no legs. No Codex queue needed.

## Scouts 136/137 (Exp 111) — UNSCOREABLE, high confidence

Union fills 826/828 taker, 2 maker. Combo 802/802 taker, 0 maker. Both makers are tiny Nov 25 NFL rec-yds NO sells (1.00 and 0.11 contracts). IDEA-56 maker arm: date_min=2026-11-25, date_max=2026-11-25, n_days=1, n_games=2, TOO SHORT. No CLV computed. No follow-Polymarket work.
