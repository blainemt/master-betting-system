# Head-coach drill

Round 148 added dated source assertions, not active-coach histories or a coefficient. Round 105's adapter can retain a stale assignment if a correction changes team: fix that boundary before trusting any later study.

1. Can a correction change team identity? Yes.
2. Is filtering before version selection safe? No.
3. Can an assignment ID be reused? It must be globally stable; callers must guarantee it.
4. Does a later correction rewrite earlier decisions? No.
5. Can an unseen future correction affect a past decision? No.
6. What if same-time versions conflict? Fail closed.
7. Should exact duplicates fail? No, they add no new claim.
8. Can an interval end equal the decision? It is exclusive.
9. Can coverage expire before a decision? Return missing.
10. Can an unknown coach be treated as zero? No.
11. Can two simultaneous assignments be resolved by sorting? No; reject ambiguity.
12. Do article dates prove coverage? No.
13. Do historical web pages prove receipt times? No.
14. Can a future appointment count as a present one? No.
15. Can source changes leak through team filters? Yes; select versions globally first.
16. Do date-only timestamps suffice? No, require aware instants.
17. Are same-instant timezones comparable? Convert to UTC.
18. Can input data be modified? No.
19. Are point estimates model evidence? No; this is an adapter check.
20. Do complementary sides create independent observations? No.
21. Are market prices available here? No.
22. May a new season bypass a closed family? No.
23. Can the ledger outside the authorized round be edited? No.
24. What could invalidate the drill? Reused IDs, unsupported source coverage or retrospective corrections.

Ladder: Why fix ordering? Corrections can move an assignment to another team. What else? Equal-time contradictions and coverage boundaries can silently select a wrong coach. What would make the fix wrong? Non-global IDs or unauthenticated source assertions; reject conflicts and document both limitations. Focus: synthetic regression tests of the as-of extractor, no model outcome look.
