# Coach Blaine: make the evidence earn its place

Round 132 fixed the denominator in synthetic data, but a self-asserted witness still gives us no trusted time, and its roster gate never checks first tip. Drilling the same favorable toy inputs again would be lazy. This round attacks those assumptions and builds a separate fail-closed offline gate; it does not claim to solve exchange semantics or market edge. The previous prompts produced explicit missing-slot accounting, but no actual bid, forecast, settlement or evidence of profit. Grade: useful plumbing, no cash-out advantage demonstrated.

1. Why could a roster be selected after the game has started?
2. What independently establishes the earliest constituent tip?
3. What happens if the roster commitment happens after tip but before the first slot?
4. Can a witness time be changed without invalidating the signature?
5. Can a signed statement be replayed for a different ticket or slot?
6. What does a signature establish when the signing key or clock is compromised?
7. Does source time describe the order book, or merely the response?
8. Can an old source snapshot arrive on time and masquerade as live?
9. Can a receipt precede source time, or a witness predate receipt?
10. Does a missing or invalid decision remain in the denominator?
11. If duplicate records disagree, can we cherry-pick the favorable one?
12. Can semantically identical timestamps bypass duplicate slots?
13. What happens on bad field types, including booleans and unhashable fields?
14. Are signatures bound to the exact bytes and the purpose of the message?
15. What happens when a malformed extra record appears?
16. What happens when the roster is modified after commitment?
17. Does the system distinguish no bid from a zero bid?
18. Can it establish full-position executable depth without venue semantics?
19. Is selling above or below the future outcome after costs?
20. Are remaining legs correlated through shared game scripts?
21. Are conditional forecasts frozen before, rather than after, the decision?
22. How does game-state-dependent missingness bias results?
23. Could transaction fees or stale spreads reverse a gross advantage?
24. Does a 1-cent adverse price shift erase a marginal result?
25. Are we comparing sale value with a hold payout, not an entry quote?
26. Is the same game appearing in multiple tickets accounted for in uncertainty?
27. Is a held-out result genuinely after its hypothesis and freeze?
28. Can any real 750x value be claimed without the actual fill and joint chance?

## Three-level drill

- Late roster: Why? A first decision slot can occur after games begin. What else? A favorable partial result can drive retrospective ticket inclusion. What would disprove vulnerability? A gate that verifies a separately witnessed roster commitment strictly before the independently sourced earliest tip. This round tests the mechanical ordering only; source and witness independence remain unresolved.
- Authenticity: Why? Boolean `witness_verified` is user-supplied. What else? A hash alone lets a submitter recompute changed content. What would make the mechanism fail? A pinned public key with a signed, domain-separated canonical statement; altered fields and wrong keys must fail. Authentic signatures alone do not prove an honest or independent clock.
- Staleness: Why? `asof <= received <= slot` admits arbitrarily old data. What else? Book timestamps can be old even when responses are fresh. What would disprove this mechanical gap? A prespecified, strict maximum snapshot age and adversarial boundary fixtures; actual source-time semantics still require independent verification.

## Five additional blind spots to carry forward

1. Book sequence resets at reconnect may make a recent delta look complete without a fresh snapshot.
2. Two syntactically different but equivalent timezone strings may split one logical slot.
3. A signed record reused in another study can authenticate the wrong context without domain separation.
4. Fee rounding per fill rather than per total position can change small-position economics.
5. Cross-game postponement or rule-driven voiding can alter both remaining-leg composition and cash-out comparability.

Selected drill: independently challenge round 132's synthetic gate and build/test a small offline signed-evidence wrapper with strict first-tip and freshness guards. Both favorable and unfavorable cash-out hypotheses remain untested, and no economic rule is selected.
