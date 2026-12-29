# Coaching drill — round 104

Round 103 built a player adapter but still has no fitted coefficient or market result. Its coach identity can be stale and is categorical, so it cannot safely supply a numeric tenure feature. The priority drill is a time-bounded, version-aware coaching input, with no outcome scoring.

1. What changed? A coach observation is not proof of current assignment.
2. Why? A departure may have occurred since the observation.
3. What prevents invented continuity? Require an as-of coverage assertion through the decision.
4. What can invalidate that assertion? A later known correction or conflicting active assignment.
5. How do we handle delayed corrections? Use only versions known by decision, never future versions.
6. Can the start date be leaked? Require it to be supplied by an eligible version.
7. Could an already-ended tenure be treated as active? Enforce the effective interval at decision.
8. Do local dates cause boundary errors? Compare timezone-aware instants in UTC.
9. Are exact boundaries specified? Start inclusive, end exclusive, coverage inclusive.
10. Can unknown be zero? No; missing tenure stays missing.
11. Are inconsistent versions silently reconciled? No, reject conflicting latest versions.
12. Can a future decision use the target outcome? This extractor takes no outcomes.
13. Does an old archive prove what was known? No, receipt and coverage are caller assertions.
14. Can old observations be stale? Yes, so require a coverage assertion through decision.
15. Is a long tenure necessarily helpful? No, estimate either direction in a permitted study.
16. Is a change of coach causal? No, roster and opponent changes can confound it.
17. Are interim and assistant coaches identical? No; this drill handles explicitly designated head coaches only.
18. Can two teams' assignments contaminate each other? Filter by team.
19. Can a coach appear in conflicting assignments? Reject multiple active assignments for the same team.
20. Can resliced closed samples become fresh? No.
21. Does this prove an edge or 750x ticket value? No, no prices or outcomes are scored.
22. What is next? Find an eligible sample, authentic versioned assignments and authorized ledger registration before a fit.

Question ladder: Why is coach identity insufficient? The last observed coach may have left. What else is needed? Evidence of the effective assignment interval and coverage through the decision. What would make this wrong? The source could silently correct the record or falsely assert coverage; those are provenance limitations this component cannot solve.

Five untested context ideas for a later eligible study: interim appointment status, coaching changes during tournaments, travel after a midseason change, style discontinuity after assistant promotion, and coach-specific rotation depth after overtime. None is claimed predictive or tested here.
