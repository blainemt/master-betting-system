# GB-221 widening research 1: widening-inhouse-model (NBA)

Find NBA legs in the 0.85-0.95 ask band that fail today's strict qualifying test (no in-house model_p, or model_p >= 0.85 but below ask + fee) and test whether an in-house widening model (price-band base rates by stat family and side, plus minutes/role, rest and recent-form features) can price them at >= 85% out of sample. Report how many legs per slate would be ADDED to the qualifying pool and the confirmation hit rate of the added legs. Goal: widen the qualifying pool, not shrink it.

Focus: NBA. Analyze only NBA. If that sport is absent, stop and report the missing data.
Always default to widening: prefer model fixes that raise accuracy while keeping the leg pool wide over vetoes that shrink it.
Predeclare variants and record every tested variant in variant_ledger.csv. Research only; do not change live code.

max_date <= 2026-12-26. Research only.
