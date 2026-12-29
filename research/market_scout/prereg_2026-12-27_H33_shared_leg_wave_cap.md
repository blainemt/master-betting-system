# Prereg H33: shared-leg cap per wave (written Dec 27 2026 ~3:00 PM PT, before reading any Dec 27+ leg outcomes or ticket results)

Origin: Dec 26 GB-144 D26EVE_PROT wave, 4 of 5 tickets died on one shared leg (Quickley 1+ 3PT). See research/execution_audit/2026-12-26_evening_note.md.

## Hypothesis
Within a wave (same placer, same slate, placed within 90 min), legs shared by >= 50% of the wave's tickets concentrate risk: P(>= 2 tickets in a wave lost on the same single leg) is materially higher than under a simulated wave where any one leg may appear in at most 2 tickets (rest replaced by the next-best unused leg by model_p at the same price band).

## Data / window
Waves placed Dec 27 2026 through Jan 10 2027 PT in data/real_kalshi_combos.jsonl (combo_fill rows with leg lists), graded with Kalshi-finalized leg results (Results & Grading leg_grades). Ex-post leg results are used only for scoring, never for wave selection.

## Metrics (fixed now)
1. Share of waves with >= 2 tickets killed by the same leg (a leg "kills" a ticket if it is the ticket's only missed leg, or the earliest-settling miss).
2. Correlated-loss index: for each wave, max over legs of (# tickets the leg killed) / (# tickets in wave).
3. Counterfactual: substitute capped legs with each ticket's unused candidates at nearest ask (from logged RFQ leg pools when available); compare wave-level all-lost rate. If candidate pools aren't logged, report metric 1-2 only (descriptive) and say so.

## Pass / fail
PASS (recommend cap of 2 tickets per leg per wave to Bet Placer as a hard rule) if, across >= 15 waves with >= 3 tickets, >= 25% of waves have one leg killing >= 2 tickets AND the counterfactual lowers the all-lost-wave rate by >= 10 pts. Below 15 waves: descriptive only, low confidence. Expected-value cost of the cap (posted multiple shortfall from substitutes, net of fees) must be reported alongside.

## Score date
Jan 11 2027 PT (after Jan 10 slates settle).
