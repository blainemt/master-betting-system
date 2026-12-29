# Coach as Blaine — round 132

Round 131 found 661 structured injury-note entries but could not establish an on-time player-game assertion or a priced prediction. Its content-type drill improved storage understanding, not model performance. Its useful prompt was whether a note names a player; it still did not distinguish repeated or conflicting claims. This round drills whether automated keyword labeling can silently turn mixed, conditional language into a falsely certain injury state. No promotion from counts.

1. Are supposedly adverse labels actually conditional? Test both misclassification and correct certainty.
2. Can `out` mean ruled out or merely an unrelated phrase? Literal matching can overcount or miss.
3. Can `starting` reflect a past or upcoming game? Both alternatives matter.
4. Can a single note contain both availability and unavailability? Inspect overlap, not a forced state.
5. Do two entries for one name disagree? They may also describe the same status consistently.
6. Can the same person field represent two people? Matching names can over-merge or split.
7. Does a multi-game show mention the wrong event? An apparent assignment can be correct or wrong.
8. Are teammates beneficiaries or competitors? An absence can raise or lower usage.
9. Does pace amplify or erase a minutes shock?
10. Does blowout risk make an apparent extra-usage over worse?
11. Do late returnees take minutes or increase team pace?
12. Could a coach's rest language be deliberate uncertainty rather than actionable news?
13. Does a shared source make several shows look independent or genuinely corroborate it?
14. Can date-only publication make after-tip material look early, or be safely bounded before a late tip?
15. Is the local scrape actually the first receipt, or was another independently witnessed copy earlier?
16. Is a source scraped before tip but extracted after the quote decision?
17. Does quote cancellation wipe out the apparent edge or does depth persist?
18. Does a changed tip invalidate the advertised lead or make it more conservative?
19. Does the opposite side have an executable ask and compatible settlement?
20. Do fees and a one-cent move erase a real model edge, or does it survive?
21. Are same-game beneficiary props positively correlated or do they compete for volume?
22. Can a maker cap erase the joint edge, or does an authenticated fill preserve it?
23. Does hype imply overpricing or genuine information?
24. Does a public split signal information or overreaction?
25. Which missing observations are truly zeros and which are collector outages?
26. Does better language parsing help OOS scores or overfit old articles?
27. Are 750x and 1000x break-even probabilities beaten after actual fill and fee, or not?
28. What single missing receipt would turn a historical record into an actual decision-time example?

## Three-level question ladders and selection

- Why care about dual-polarity words? A naive status tag may be overconfident. What else? Historical and conditional statements mix player states. What would make this wrong? Human adjudication could find the matched tokens refer to different people, time, or meanings. Test fixed lexical co-occurrence only; do not infer truth or semantic contradiction.
- Why group a normalized name within a document? The same player can appear in multiple entries. What else? Name collisions and repeated text can exaggerate disagreement. What would make this wrong? Stable IDs plus source-span adjudication could separate identities and confirm chronology. Count repeats and literal opposing token hits; never call them verified conflicting status.
- Why not score market outcomes from these notes? The prior on-time receipt proxy was zero. What else? Missing derivation completion and sized native prices create further lookahead/execution gaps. What would make this wrong? Independently timestamped original and extraction receipts plus exact-side market history could establish eligible records. Until then both directions remain untested.

Selected: bounded F6 lexical ambiguity and repeated-player feasibility. This is descriptive on exposed historical data, not an independent outcome test.
