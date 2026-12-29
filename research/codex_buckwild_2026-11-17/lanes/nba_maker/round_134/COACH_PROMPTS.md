# Coach yourself: round 134

Round 133 stopped trade-volume reuse in a toy allocator, but it still could not certify the feed or one real fill. The best prior prompt—can the same trade be spent twice?—produced a check, not an economic improvement. The weak spot is that crossing-only or censored paths could still be reported as if their missing fills were harmless. Drill the uncertainty before chasing a positive point estimate.

1. What if every ambiguous winning order failed to fill?
2. What if every ambiguous losing order filled?
3. What if the reverse happened?
4. What if no ambiguous order filled at all?
5. What if even a noncrossing censored path had an unseen fill?
6. What if queue priority belongs to somebody else?
7. Can dependent orders all fill at once?
8. What if the same trade is claimed twice?
9. Can we bound per-intention profit without guessing a fill rate?
10. Is conditional profit per filled contract defined when nobody fills?
11. Can a favorable conditional average coexist with negative total profit?
12. Does an unknown settlement change the cohort?
13. Are fractional payouts and fee rounding represented exactly?
14. Is one contract the same quantity as the observed fractional volume?
15. What if a +1c order becomes marketable?
16. Must that stress have its own queue and path?
17. Can YES and NO order labels share the same underlying trade?
18. Does a halt or timestamp gap make the path uncertain?
19. Is a crossing enough to establish a fill? No.
20. Does a bound prove a live fill? No.
21. Are discovery and validation separated by date and preregistered?
22. Have we accounted for 32 cells and dependence within game and date?
23. Can an injury report only be used after its verified receipt?
24. Which effective maker fee schedule applies to this series and account?
25. Is the +1c fee stress actually an applicable fee or only a sensitivity?
26. Does a single-leg result prove a 750x ticket is positive EV? No.
27. What observation would overturn a negative interpretation as well as a positive one?
28. Can we reproduce a bound against independent exhaustive enumeration?

Selected drill: **partial identification of economics**. Why? Queue uncertainty makes fill labels unknown. What else? The losses and wins of ambiguous paths may be selected adversarially, and a censored noncrossing is also ambiguous. What would make this wrong? Treating the independent-subset envelope as simultaneously achievable despite trade sharing, or extrapolating it beyond a complete settled cohort. Therefore compute only mathematical outer bounds, separately for fixed intentions and conditional fills, and test against exhaustive enumeration on synthetic observations. No real outcomes or protected holdouts are read.

Second drill: future study. Why? A proof on synthetic subsets cannot authenticate a queue. What else? Date clustering, fee rounding, 32 tests and news timing still matter. What would make this wrong? Backfilling old outcomes after seeing them or presenting stress labels as real queue states. Preserve the existing forward preregistration and require genuinely prospective capture and independent validation.
