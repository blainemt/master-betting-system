# Prereg H27: live in-game Kalshi combo legs hit below their side ask

Registered Dec 17 2026 ~2:00 AM PT, before any post-Dec 16 live legs are looked at. Motivation: Dec 16 live legs hit 74.6% vs 80.5% ask (n=134), which is in-sample and not part of the test.

- Sample: every leg of a placed Kalshi combo whose tag or source marks it as in-game/live, slate dates Dec 17 2026 to Jan 10 2027. Score on or after Jan 11 2027.
- Metric: mean(hit) - mean(side_ask) at placement, one count per ticker+side (deduplicated), graded from Kalshi results via research/execution_audit/grade_legs.py.
- Test: one-sided, game-clustered bootstrap (10k). Supported if the gap is < 0 with p < 0.10 and n >= 60 unique legs. If n < 60 by Jan 11, report inconclusive and extend to Feb 1 2027.
- Control: pregame legs over the same dates, same metric.
- If supported: recommend no live legs in combos unless model_p beats ask by >= 5pp. If not: live legs are priced fairly and the only live problem is the maker cut (already shown).
