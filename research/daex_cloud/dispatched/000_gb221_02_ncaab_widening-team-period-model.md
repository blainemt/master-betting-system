# GB-221 widening research 2: widening-team-period-model (NCAAB)

Build and test NCAAB widening models for team and period markets (spreads, totals, team totals, 1H/1Q lines) in the 0.85-0.95 ask band, including legs that currently have no in-house model_p. Walk-forward by date. Report added qualifying legs per slate and confirmation hit rate of added legs, with game-clustered intervals.

Focus: NCAAB. Analyze only NCAAB. If that sport is absent, stop and report the missing data.
Always default to widening: prefer model fixes that raise accuracy while keeping the leg pool wide over vetoes that shrink it.
Predeclare variants and record every tested variant in variant_ledger.csv. Research only; do not change live code.

max_date <= 2026-12-26. Research only.
