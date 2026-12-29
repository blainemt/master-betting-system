# Coach as Blaine — round 129

Round 128 finally gave the joint model a fairer baseline and exposed its prior advantage as unreliable. Its prompts about product calibration led to a real diagnostic, not an improvement that can be deployed. The outstanding weakness is worse: the evaluation conditioned on player rows known only after kickoff. Drill that selection mechanism; do not mistake a missing stats row for injury or a void.

1. Who disappeared from the cohort after the previous three games?
2. Can short rest change the rate in either direction?
3. Does the rest calculation use scheduled game dates known beforehand?
4. Did we compare games, not pretend team sides are independent?
5. Are prior-team and player IDs stable through trades?
6. Can a missing QB have a completely different consequence from a missing receiver?
7. Is absence from this stats feed the same as being inactive? No.
8. Could a player be active without a stat or have a renamed ID?
9. Did we inspect both positive and negative changes?
10. Are duplicate player records treated as missing? Report them explicitly.
11. Are broken game frames excluded before knowing the selected player outcome?
12. Is selection of the prior leaders entirely based on earlier games?
13. Does the 2024 result hold in 2025?
14. Can rest and matchup or travel be confounded?
15. Could source revisions invalidate a real-time prediction?
16. Are repeated player and team dependence ignored by the game bootstrap?
17. Did we preserve the 2026 final season and forward tests?
18. Does this measure Kalshi settlement? No.
19. Are sized pregame asks and independent probabilities available?
20. Are quote fees and one-cent price stress accounted for if pricing exists?
21. Is the local multiplicity correction honest about prior searches?
22. Are real fill haircuts different from posted combinations?
23. What joint chance clears 750x and 1000x?
24. What evidence would change the model rather than merely add a caution?
25. Does the P4/P5 metadata show a complete, usable quote? Not by itself.
26. Are the requested forward cohorts sealed until their original gates?

## Question ladders

Why care about missing selected players? Postgame exclusion may overstate joint model quality. Why could this be systematic? Short-rest teams may have different availability or stat-recording patterns. What else could explain it? Team scheduling, roster turnover and feed construction. What would contradict the specific claim? A negative or near-zero short-minus-normal missing-row difference across chronological seasons, or an interval spanning both signs. Measure both directions, not causal effects.

Why check native asks? A better historical forecast does not pay for spread, fees, fills or voids. Why is this round not an economics test? No matched independent prospective prediction and authorized sized ask/settlement chain is in scope. What could change this? Freeze player eligibility and forecasts before the market quote, record rules and depth, and compare settled games after registration with the +1-cent stress.

Why audit capture metadata? Forward tests require pregame observations. Why is a timestamp insufficient? A file may contain no valid ask or have been copied later. What falsifies apparent coverage? Missing or late files or missing time bins. Log metadata and preserve payloads sealed.
