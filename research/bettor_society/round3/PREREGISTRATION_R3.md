# GB-210 Round 3 Preregistration (written before any Round 3 result was computed)

Written: Dec 30, 2026, ~2:30 AM PT. Holdout (>= 2026-12-28) stays locked.

## Candidates (nominated by Round 2 results)
1. NBA_PROP_3PM_HYBRID
2. NBA_PROP_AST_HYBRID
3. NCAAB_SPREAD_R2, including its real-book 0.87-0.92 alternate-spread edge at 20% coverage.

## Fresh confirmatory eras
Round 2 scored only the last 8 eras of each society as test eras.
- Props (12 eras): Round 2 test eras were 20244..20261. Fresh test eras: 20240 and 20241 (Jan-Feb 2024, Mar-Apr 2024), never scored as test before.
- NCAAB_SPREAD_R2 (7 half-season eras): Round 2 tested 4050..4054. Fresh test eras: 4049 (Feb-Apr 2024). Only one fresh era exists, so NCAAB also gets a preregistered secondary fresh split: the 2023-24 season re-cut into monthly eras (era = year*100 + month), tested months Dec 2023..Apr 2024.
- Procedure is byte-identical to Round 2 (evolve_society_r2_gpu.run_hybrid_society) except the test window starts at k=2 so the earlier eras become test eras. Only the fresh eras are used for the verdict; Round 2 eras are reported as replication only.

## Primary endpoint and gate (per candidate)
- Primary: Parliament main-line accuracy at 100% coverage vs the Current Model Baseline (regularized logistic + MLP) on the fresh test eras.
- Pass requires ALL: (a) Parl > Base on fresh eras, (b) fresh-era beat rate >= 60%, (c) BH-FDR < 0.10 across the preregistered primary family.
- Primary family for BH: the 3 candidates' fresh 100% tests (m=3). One-sided p from a paired test is not available, so the preregistered p is the two-sided normal approximation on the accuracy difference divided by 2 when the difference is positive (one-sided), matching the Round 2 z definition otherwise kept two-sided; we report both and gate on the one-sided positive-direction p with BH.
- Secondary (reported, not gating): 35% and 10% tiers.

## NCAAB real-book alt edge
- Real OddsAPI alternate spreads exist only from 2024-11-07, all inside Round 2 test eras, so no fresh real-alt sample exists. The real-alt edge is therefore re-tested on the Round 2 sample with a preregistered game-clustered bootstrap (resample games, 5000 reps) at 20% coverage, one-sided for edge > 0, and reported as replication, not fresh confirmation. It cannot by itself pass the promotion gate.

## Leg-type scorecard
Descriptive. Real OddsAPI 0.87-0.92 rungs, hit vs ask by sport x market x side x coverage tier, Wilson 95% CI. Proposal only; no live placer change.

## LLM senators with unstructured text
ESPN injury report text (shortComment/longComment) captured before game day, Dec 2026 pre-holdout NBA games. Small sample; descriptive.
