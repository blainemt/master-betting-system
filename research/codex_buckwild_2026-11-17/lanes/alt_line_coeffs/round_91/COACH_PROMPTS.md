# Coach review — round 91

Round 90 made a conservative team extractor, but supplied no player feature or historical coefficient test. Its synthetic success is not a model result. Build the missing player piece without inventing historical availability.

1. Do we support both sides eventually? Yes; one underlying player feature, not a duplicated observation.
2. Can target-day box scores leak? Exclude the full league-local date.
3. Can future scores leak? Exclude all later dates.
4. Can an old correction leak? Require the specific version's observation time.
5. Can an unknown timestamp be silently assumed? No.
6. Can a duplicate player/game inflate the history? Reject it.
7. Can two games on the same date be ordered by ID? No; reject ambiguity.
8. Can a player trade transfer another player's history? Only match the requested stable player ID.
9. Does previous team membership matter? Return prior observed team; do not assume current membership.
10. Can missing stats become zeros? No, preserve missingness or reject invalid values.
11. Is a zero valid? Yes, if explicitly reported as a played game.
12. Can DNPs create fake zeroes? No; require positive recorded minutes.
13. Can inactivity establish team rest? No; player appearances are not a schedule.
14. Can fatigue be derived by EWM minutes alone? No; label workload as a proxy.
15. Can a hot player cool off? Yes; test both signs in a separately registered look.
16. Is a short streak always meaningful? No; require five prior observations.
17. Do minutes and points move together? Possibly; output both without claiming causation.
18. Can a coach lookup imply current assignment? No; use timestamped team inputs, and warn they can go stale.
19. Can matchup be computed from the target game? No; use independent prior team history.
20. Do absent games mean no games occurred? No; source completeness must be established independently.
21. Are the archived player rows an untouched sample? No; the previously used sample is closed.
22. Are synthetic tests a discovered edge? No.
23. Are historic asks and fill prices available? Not in this engineering test.
24. Should multiple legs from one game be treated as independent? No; cluster future inference by game.
25. Should feature selection follow historical scores? No; freeze and register before any score.
26. Does no market comparison prove ticket profitability? No.
27. Can a player change roles without changing team? Yes, making long history potentially stale.
28. Are stat corrections always timestamped? No; reject unverified as-of provenance.

Ladder 1: Why player EWM? Recent role may shift expected production. What else? Opponent, pace, roster and minutes can drive it. What falsifies it? A preregistered walk-forward that fails versus the same baseline after game clustering and Holm correction.

Ladder 2: Why require timestamps? A prior-date fact can still arrive later. What else? Archived corrections may replace older versions. What falsifies the extractor's as-of claim? Any late observation or target-day row changing its output.

Ladder 3: Why track minutes? Workload can moderate fatigue and scoring. What else? Injury or rotation policy may dominate it. What falsifies a fatigue interpretation? When measured team schedules or future evidence show the proxy does not predict fatigue.
