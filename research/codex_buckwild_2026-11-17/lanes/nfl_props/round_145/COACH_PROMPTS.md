# Coach as Blaine — round 145

Round 144 found four invalid kickoff times, but its schedule comparison did not prevent a later unsafe capture. Its previous prompts surfaced a genuine operational risk, not a calibrated probability or an edge. Drill: make rejection criteria explicit and challenge them with counterexamples, without touching R139's frozen protocol or collector. Score outcomes only after their existing seals open. The lane has at least two unscored frozen cohorts, so no new scientific study may open.

1. What if a placeholder kickoff looks precise? Require the source's affirmative time-valid flag.
2. What if the flag is missing rather than false? Reject, not assume true.
3. What if a flag is a string rather than a boolean? Reject it.
4. What if source clocks disagree by thirteen hours? Reject until independently reconciled.
5. What if two schedule sources share upstream data? Agreement is not independence proof.
6. What if independent timestamps are old? Record capture times; a stale agreement is not current confirmation.
7. What if timezone conversion crosses a date boundary? Compare aware UTC instants and derive PT date explicitly.
8. What if the 10-minute boundary is exact? Follow the collector's strict rejection at equality.
9. What if the listing completes later than our schedule snapshot? Compare kickoff with listing completion, not request start.
10. What if local clock uncertainty consumes the margin? Reject unless the conservative bound leaves more than ten minutes.
11. What if the listing timestamp precedes the schedule response? Reject inconsistent chronology in the advisory gate.
12. What if the game ID or sides are ambiguous? Reject rather than fuzzy-match.
13. What if a game is rescheduled after an earlier manifest? Preserve R139's invalidation rule and never replace it.
14. What if an earlier zero-row manifest exists? It still counts as an authoritative first manifest.
15. What if a manifest is uncommitted or differs from Git? Reject; do not recover by overwriting it.
16. What if separate jobs race to create manifests? Preflight alone is not a lock; require exclusive creation and coordinated execution.
17. What if a public listing is delayed or stale? The capture response time is not book-update time.
18. What if ask size is present but cancels before execution? It is displayed liquidity, not a fill.
19. What if the player's adjacent rung has an unusual inactive settlement? Identical text is necessary but not sufficient for final compatibility.
20. What if our 0.80 survival equation goes the other way? Keep both YES and NO tests and allow negative or null effects.
21. What if all nine players share one game script? Cluster by physical game, not player.
22. What if +1c reverses apparent value? Compute stressed fees on released actual data, never hypothetical outcomes.
23. What if the only 750x quote was never made? Maker payout and joint EV are unknown, not model-generated facts.
24. What if coverage filenames exist but prices are empty? A filename is only evidence of a file, not executable coverage.
25. What if schedule audit finds no bug? Say so and retain the uncertainty; synthetic checks are not economic results.
26. What if weather and roster news shift both reception mean and variance? Test a pregame timestamped feature in a future eligible study.
27. What if a receiving role changes after another player's designation? Same-game dependence can go either way and needs a frozen study.
28. What if travel plus an unusually early local kickoff affects reception volume? Timestamp the schedule and test both signs after lane capacity opens.
29. What if a particular stat correction reverses a rung? Finality and settlement rules matter more than the first box score.
30. What if we try to treat a sealed cohort as available? Stop; the published release and complete finality gates control.

## Three-level question ladders

- Placeholder → why dangerous? Ten minutes is measured from the wrong kickoff → what else? source fields can be missing, stale or inconsistent → what falsifies safety? a true flag with a contradictory independently dated kickoff must still be rejected.
- First capture → why irreversible? first unique matched listing, even empty, is authoritative → what else? a prior uncommitted or duplicate manifest and a race can hide it → what falsifies safety? a preflight check succeeding while a concurrent process writes later; no claim of race freedom.
- Apparent edge → why might it vanish? the forecast is market-derived and untrained → what else? size is not a fill, fees and correlated players magnify error → what falsifies it? negative out-of-sample, game-clustered fee-inclusive results on the frozen cohort after release.

## Five proposed blind spots (not yet validated)

1. Source time-validity flag changes after an archived placeholder becomes official.
2. Clock uncertainty plus network response duration at the strict ten-minute cutoff.
3. A same-team opponent rematch causing a pair-only schedule matcher to conflate game identities.
4. An empty but authoritative first-manifest racing a second collector.
5. A player listed active but never appearing, invoking nonbinary settlement despite matching rung text.

These are proposed factors and guard hypotheses, not observed economic signals. Because the user's lane scope permits only round files and specific shared logs, do not modify the shared feature universe or playbook in this round. The best actionable drill is an offline schedule/chronology guard audit of already-open R139; no new preregistration or cohort.
