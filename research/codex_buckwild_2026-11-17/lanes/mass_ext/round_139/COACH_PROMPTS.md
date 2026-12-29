# Coach: convert a priced capture into a falsifiable market question

R138B solved the missing-NO-depth coverage problem and froze 51 games, but it has no graded economics. The 26 prompts improved custody and exposed a schema assumption; they did not improve the model. Drill a different logical relationship with an immediate, fee-aware native-price screen; leave R138B sealed until its own release.

1. Could a favorite's winner YES and spread NO together be too cheap? Why might market makers update them at different times? What if the sizes are stale? What rules establish the claimed lower payoff?
2. Could the reverse pair be cheaper? Why is its maximum, rather than minimum, payout bounded? What would an inexpensive reverse pair fail to prove?
3. Do both contracts refer to the same team? Why can abbreviations collide? What if schedule matching is ambiguous? Reject it.
4. Does a spread win imply a winner win? Why does the threshold need to be positive? What if overtime, cancellations or void terms differ? Treat the bound as conditional.
5. Is the ask really native? Why is a midpoint insufficient? Can an observed ask prove a fill? No.
6. Is NO depth recorded? Why infer it from the YES bid? What if the native complement differs? Reject mismatch and label inference.
7. Does positive size persist? Why could it disappear? Can a snapshot prove simultaneous fill? No.
8. Is quote age a quote timestamp? Why might it be an unrelated update? What if no timestamp exists? Leave freshness unknown.
9. Can fees erase a discrepancy? Why calculate each leg separately? What if order-level rounding differs? Show unrounded proxy and conservative rounded proxy.
10. Can one cent erase it? Why stress both legs? What if a stressed price reaches a dollar? Exclude that stress result.
11. Why one selected pair per game? Could choosing the minimum over many rungs create selection bias? Can the positive fraction generalize? No.
12. Are all rungs distinct? Why could duplicate strikes contaminate choice? What if a market has bad metadata? Reject it.
13. Why independently map the schedule? Could identical event suffixes hide identity errors? What if a reschedule occurs? Require a unique match and pregame buffer.
14. Why capture one snapshot? Could retrying after observing prices bias the sample? What is the scope of a failure? Report it, not a null edge.
15. Why preserve source bytes? Could a transformation hide an error? Can the receipt authenticate exchange clocks or executable liquidity? No.
16. Why use both signed differences? Could the expected direction reverse? Does a negative bound prove efficient pricing? No.
17. Why freeze the economic family? Could a big grid be selected after results? How many real tests ran? Count only eligible tests.
18. Why use BH and BY? Are overlapping cells independent? Can this pass's correction cover other lanes? No.
19. Why cluster by game? Are team sides and rungs dependent? Can one day support stable day-cluster inference? No.
20. Why separate discovery and validation dates? Have other researchers already seen these dates? Does prospective custody make them globally blind? No.
21. Why leave holdout sealed? What if a prior agent looked? Can we silently replace it? No.
22. Why demand a calibrated independent forecast? Could a venue-derived spread estimate beat its own ask by construction? Does that prove model skill? No.
23. Why score log loss and calibration? Could apparent profit be variance? How do confidence intervals affect promotion? They must support a preregistered OOS gate.
24. Why not claim a 99% edge? Could mismatched rules create the gap? Do snapshots establish true probability? No.
25. Why not infer combo EV? Could dependence and fill haircut destroy standalone value? What actual maker-priced tickets did we observe? None.
26. Why target NCAAB now despite NBA priority? Did the newer main-loop order specify NCAAB first? What about NBA next? Resume new NBA data in a separately registered round.

Five candidate blind spots, novelty unverified: overtime asymmetry between spread and winner; ambiguous neutral-site team aliases; update-field semantics versus quote time; size inference from opposite-side bid; and rung-count selection bias. These are questions, not findings. Round-only scope prevents modifying the shared feature universe and playbook.
