# Round 100: coaching review

Round 99 ended without a report or empirical score; it did correctly refuse to reuse closed samples. Round 98 built a coherent event-probability interaction but left clustered inference unfinished. The next useful drill is to make that model's uncertainty calculation reproducible and test it; a synthetic result is engineering evidence, not a basketball result.

1. Are YES and NO probabilities complementary?
2. Does a contract count once if represented on both sides?
3. Are all legs from one game resampled together?
4. Does a sampled game retain the same multiplicity in every later training fold?
5. Do feature scaling and model fits rerun in each bootstrap draw?
6. Is the evaluation fold strictly later than training?
7. Are labels known before the training cutoff?
8. Does the cutoff remain fixed when its first game is not resampled?
9. Do unequal numbers of contracts per game receive the intended row-weighted score?
10. Does a duplicate side silently alter the result?
11. Are probabilities always finite and strictly between zero and one?
12. Are log loss and Brier reported with correct direction?
13. Does a constant feature or optimizer failure stop inference?
14. Are too many failed draws reported rather than silently discarded?
15. Is a degenerate bootstrap refused instead of producing a spurious p-value?
16. Is multiplicity explicitly stated for the proposed inference?
17. Does changing future outcomes leave earlier fits unchanged?
18. Are empirical timestamps genuinely available before decisions?
19. Is a sample or family already closed even under another name?
20. Are quoted asks actually timestamped and executable?
21. Are voids, DNPs, and participation conditioning addressed?
22. Can an unpriced forecast establish a 750x ticket edge? No.
23. Is this candidate a selected-side effect? No; it is favorite orientation.
24. Has a true independent forward test demonstrated improvement? No.

Question ladder: Why might a promising interaction be false? Shared game shocks make rows dependent. What else? Model fitting and feature standardization add uncertainty. What would falsify the inference implementation? Duplicate representations, future perturbations, or independent game resampling changing earlier fits would expose it. Drill: refit the coherent model in a game-cluster bootstrap and test those properties on synthetic inputs only.
