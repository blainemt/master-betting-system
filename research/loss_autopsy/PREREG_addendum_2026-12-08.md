# Addendum to PREREG_filters_2026-12-08.md — written Tue Dec 8 2026, 4:33 PM PT (from `date`), before S14/S15 are scored

Disclosure: added AFTER seeing (pooled, all dates) that missed legs cluster inside single games (e.g. Dec 3 WSH@MIA had 13 distinct missed legs; Dec 3 SJS@NYR 7; several CBB games had 2–3 total-over rungs miss together). The TRAIN/TEST split, threshold rule and pass bar are unchanged from the original prereg.

- S14 max_legs_per_game (ticket structure): keep at most k legs from any one game per ticket (keep the k with the highest side ask, drop the rest); k ∈ {1, 2, 3}. Scored on tickets saved (every remaining leg hit, ≥1 left), legs dropped (missed vs hit), winning tickets touched.
- S15 one_rung_per_quantity (ticket structure): at most one leg per (game, stat quantity) — e.g. one CBB total rung per game, one rung per player-stat — keeping the highest-ask rung. No grid.
