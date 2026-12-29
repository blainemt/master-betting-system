# Coach prompts — round 129

Round 128 failed ten contrasts and never established a tradable price. Its strongest improvement was a negative control for opponent style, not a model upgrade. Fix the next bottleneck: test time-ordered within-player shape against a proper recent-history baseline, and measure whether it survives different seasons.

1. Is a hot assist streak predictive or just regression? Why? Which past-only contrast tests it? What if role changed?
2. Does recent minutes volatility predict threshold probability? Why might that change tails? What if volatility only proxies minutes average?
3. Do alternating assist games reflect opponent dependence? Why? What if randomness generates the same pattern? Can out-of-sample loss distinguish them?
4. Does one exceptional assist game inflate the recent mean? Why? What if repeated exceptional games mean a true role? Does a top-game concentration feature add to the mean?
5. Do recent zero-assist games signal a low-usage mixture? Why? What if ordinary low-rate players naturally have zeros? Condition on their full prior mean.
6. Does a last-three versus previous-seven shift add to an all-ten mean? Why? What if the gap is noise? Fit once before validation.
7. Are forecast comparisons paired on identical players? If not, is apparent gain selection bias? Can the dates and games remain clustered?
8. Did our target player actually appear? That is retrospective selection. Can we prove availability ahead of time? No: economic gate remains shut.
9. Can a scorer's generosity be separated from opponent style? Not by these features; do not call correlations scorer causation.
10. Does the prior sample contain roster changes? Track this as a limitation; avoid pretending the team history is continuous.
11. Are the data complete and corrected as of each game? Unknown; do not claim real-time custody.
12. Can a feature beat a model without beating the ask? Yes: require the native sized exact-side price for economic evidence.
13. What happens at +1 cent and with fees? Compute only when an authenticated price exists.
14. Are both 3+ and 5+ equally sensitive? Test them as distinct prespecified endpoints and correct the entire family.
15. What happens if the signal reverses? Test both signs and report the sign, not only the story.
16. Are samples independent across players? No; cluster dates, retaining all players and games in each cluster.
17. Are repeated teams and seasons a concern beyond date clustering? Yes; inference is developmental, not certification.
18. What was selected because we already saw 2025–26? The entire lane explored it; label this replay, not fresh OOS proof.
19. Can this beat a 750x maker quote? Unknown without actual quote and joint calibration; never manufacture either.
20. Do both seasons agree? Require both signs plus a corrected pooled test for a developmental lead.
21. Is the 2026–27 season sealed? Yes; do not inspect it.
22. What about official close and first-half lines? No matched prices here; reserve those endpoints as unavailable.
23. Are unrelated lane edits in the shared git index? Yes; use an isolated index and commit only this round.
24. What do we drill next? Freeze active-player forecasts and exact-side quote capture before future outcomes, if authorized and technically available.

Five ORIGINAL proposals this round: assist momentum, assist dispersion, assist lag-one alternation, single-game assist concentration, and minutes dispersion. These are working hypotheses; archive-wide novelty is unverified. Their mechanisms could go either way.
