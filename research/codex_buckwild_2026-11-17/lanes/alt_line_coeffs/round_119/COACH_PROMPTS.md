# Head-coach drill — round 119

Round 118 found only a Brier improvement in a weak, unpriced college model; its log-loss comparison missed the Holm threshold and its sample is closed. It also used the wrong registered bootstrap seeds. Do not repeat those mistakes or call the finding a betting edge.

1. Can fatigue change NBA player points either way? Fit a signed coefficient.
2. Can recent scoring form help or hurt? Test both directions.
3. Does the opponent scoring-allowed proxy add information? Test it, while recognizing pace and player mix confounding.
4. Is coaching actually observable? Do not invent a timestamped historical coach feature.
5. Why use an older distinct set of NBA games? The 2024–25 player-appearance and early-2026 game samples are closed. What else? Encoded 2023 was used as initialization, so it is exposed. What would make this invalid? A previously scored overlapping 2023 player-appearance sample at its cap; stop if found.
6. Why not reset the family count? Different seasons do not reset it; this is a second term-family look.
7. Why enforce a two-day score lag? A date alone does not prove the game finished. What else? Corrections may arrive later. What invalidates a real-time claim? Missing receipt timestamps.
8. Why chronological monthly refits? To avoid target-month labels in training. What else? Check the boundary embargo. What would invalidate it? Any same-month or prior-day training label.
9. Are historical YES and NO independent? No, derive one from the other and count one binary event.
10. Are the manufactured thresholds traded contracts? Unknown; say so.
11. Are current-game results in the features? Synthetic perturbations must not change them.
12. Are invalid team mappings excluded? Require reciprocal teams and unambiguous date.
13. Are prior team points complete? Recorded player sums may omit participants; label the proxy.
14. Could trade, role or injury affect form? Yes, prior scoring does not model availability.
15. Can game clusters hide repeated-player dependence? Yes; disclose that limitation.
16. Are coefficient intervals causal? No, they are conditional predictive associations.
17. Does a successful coefficient imply OOS improvement? No; compare proper scores separately.
18. Is the no-clock or market comparison relevant here? No timed asks exist for this sample.
19. Does a lower Brier by itself justify production? No.
20. How many tests? Eight family-by-score tests, including coaching as unavailable.
21. Can model clipping or complementary sides make fake significance? Check probability bounds and correct event accounting.
22. Are all scoring seeds frozen and implemented exactly? Test and record them.
23. Is this a new forward look? No; never touch the sealed forward sets or gate.
24. Can this determine fees, fill or 1000x EV? No, without actual executable prices.
25. What next if it works? A fresh, priced prospective validation with stronger covariates; no promotion here.

Blind spots to investigate later: coach substitutions under foul trouble; same-day trade eligibility; lagged opponent pace; venue scorer stat correction; injury-related usage redistribution. None is assumed measured in this test.
