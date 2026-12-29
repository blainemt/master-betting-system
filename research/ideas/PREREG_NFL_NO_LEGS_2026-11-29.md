# PREREG: Sunday Nov 29 2026 NFL NO legs (frozen before kickoff)

Written by Ideas Bot 2026-11-29 ~2:20 AM PST, before the first kickoff (10:00 AM PT). Commit time is the proof of order.
Leg table: PREREG_NFL_NO_LEGS_2026-11-29_legs.csv (sha1[:12] f9ff0ed23a94), 141 unique legs from the 4 placed tickets kalshi_nov29_NFL1000x_T1..T4 (all NO side; series {'KXNFLPASSYDS': 8, 'KXNFLRECYDS': 45, 'KXNFLRSHYDS': 25, 'KXNFLTD': 63}). live_ask on all 141; paper_model_p on 78 (yard legs only; no model p for anytime-TD).

## Frozen questions (score only after all games settle)
1. Per series (KXNFLTD, KXNFLRECYDS, KXNFLRSHYDS, KXNFLPASSYDS) and pooled: mean(hit) - mean(live_ask) for NO legs. Report with a game-clustered bootstrap CI (10 games), not a leg-level one.
2. Yard legs with paper_model_p: Brier and log loss of paper_model_p vs live_ask on the same legs.
3. Price band check for IDEA-29: hit - ask for legs with ask < 0.70 vs >= 0.85.
4. Ticket outcome: number of legs missed per ticket (0 needed to win).

## Frozen decision rules
- One slate cannot promote anything (standing orders Nov 29: promotion needs a preregistered rule scored on later games). This is slate 1 of a forward NFL NO-leg sample; results go into the IDEA-20 category table and IDEA-29 band table only.
- A category is a candidate only if hit - ask > 0 with the clustered CI excluding 0 after >= 6 NFL slates.
- Paper model counts as better than the ask only if it wins log loss on >= 4 of 6 slates.
- Exclusions: void/cancelled legs dropped and counted; no other exclusions, no re-grading thresholds.
