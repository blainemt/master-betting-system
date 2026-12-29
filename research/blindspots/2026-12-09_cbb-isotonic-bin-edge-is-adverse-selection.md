# CBB "calibrated" edge is an isotonic-bin artifact: cal_p > ask picks the legs the market doubts

Pass 106, Dec 9 2026, 4:27 PM PT. Blindspots.

## Claim
The CBB reliability calibration (cal_source cbb_reliability_regular / cal_method cbb_rel:synthetic_alt_spread) is a step function. In the Dec 9 pool it has 17 distinct p_cal values, and every NO leg with a high raw p gets the same top-bin value. A bin value is right only as an average over the bin. Inside a bin it has no resolution, while the Kalshi ask does. So when a gate keeps "cal_p > ask" inside one bin, it keeps the legs the market prices below the bin average, and those are the legs that hit less. The edge that comes out (cal_p - ask) is a composition artifact, not a model signal. On forward-tracker data, gate picks hit at about the ask, and at or below it in the lower bins. The bin value overstates them by 3 to 16pp.

## Evidence
1. research/live_snipe/dec09_hp/cbbpool.json (14:13 PT, 1,401 legs): there are 17 distinct p_cal values. The NO-side top bin is 0.9571118 (n_bucket 1,842). DEC09A's GONZ58, XAV49 and MURR68 legs all carry exactly 0.9571118 as model_p and cal_p on the receipt. Their raw model_p values are 0.9934, 0.9993 and 0.9751. Each leg's whole "edge" over its ask (.93/.93/.94) is the single bin constant. BYU21, MARQ50 and UTAH32 carry market-anchored values (BUG-013), and CSN11 sits in the 0.866 bin.
2. Forward tracker (research/forward_tracker/log.jsonl, last pre-tip snapshot per leg, joined to results.jsonl): 1,700 graded NCAAB spread NO legs, 241 games, Dec 3-8. hit-ask is before fees. CIs are 95%, game-clustered bootstrap with 1,000 draws.

| bin (cal_p) | subset | n | games | hit | ask | hit-ask | cal-hit |
|---|---|---|---|---|---|---|---|
| 0.9726 | ask < cal (what the gate picks) | 243 | 163 | .942 | .932 | +1.02c [-2.06, +3.96] | **+3.0pp** |
| 0.9726 | ask >= cal | 267 | 176 | .970 | .986 | -1.61c | +0.3pp |
| 0.9102 | ask < cal | 124 | 119 | .806 | .843 | -3.64c [-11.31, +3.18] | **+10.4pp** |
| 0.9102 | ask >= cal | 228 | 149 | .934 | .959 | -2.46c | -2.4pp |
| 0.8462 | ask < cal | 86 | 85 | .686 | .748 | -6.20c [-17.12, +3.48] | **+16.0pp** |
| 0.8462 | ask >= cal | 185 | 146 | .914 | .919 | -0.58c | -6.7pp |

Within every bin, the hit rate moves with the ask, not with the bin value. A gate09-like replica (ask in [.85,.95), cal > ask, cal <= ask+.05, all bins) has n 104 over 100 games. It hits .894 against an ask of .911 and a claimed cal of .939, so hit-ask is **-1.69c [-7.86, +3.89]** and the claimed edge is overstated by 4.5pp. Restricted to the top bin, n 48 gives +0.35c [-7.96, +6.60], which is zero edge before fees.
3. The forward-tracker map (top bin 0.9726, cal_n 3,690) is not the same map as the live Dec 9 pool (0.9571, n 1,842). The mechanism is the same: a constant per bin, no within-bin resolution.

## Reproduction
For each leg in research/forward_tracker/log.jsonl whose ticker contains NCAAMBSPREAD, with side no and logged_at < tip, keep the last row. Join on ticker to results.jsonl (result yes/no; the NO side hits when result == "no"). Group by round(cal_p,4), then split into ask < cal_p and ask >= cal_p. Report hit, mean ask, hit-ask with game-cluster bootstrap CIs, and cal-hit. The scratch copy was /tmp/bs106_legs.json and has been deleted.

## Money at stake
- Direct: DEC09A, $1.05 all-in. Its edge story (model joint .607 vs ask joint .515) is mostly bin constants plus anchored values. If truth is about the ask less 1.7c per leg, the joint is about .45, and EV at the 2.01x fill is about 0.9 per $1, not the 1.22 the model implies.
- Precedent: every CBB-heavy wave that ranks or gates on cbb_reliability p > ask. With the provenance override in place (raw or "calibrated" p, ranked by ask), CBB alt-spread NO legs are the biggest single source of legs that clear "p > ask". Once stakes scale, this is the main way the model will tell Bet Placer there is edge where there is none.
- Confidence: **high** on the mechanism (structural and visible in the pool file). **Moderate** on the size (6 days, wide CIs). The direction is the same in all three bins.

## Concrete test (owner: Model Researcher; Strategy Lab to prereg; Bet Placer to adopt)
1. Prereg on forward-tracker NCAAB spread NO legs from Dec 10 onward. Compare hit vs ask for gate picks (ask in [.85,.95), cal > ask) against the bin value. KILL "cbb_reliability counts as edge" if cal-hit >= 2pp, or if hit-ask <= 0 at one look with >= 14 dates.
2. Model fix to test, not to adopt blind: replace the step map with a smooth monotone fit that has within-bin resolution (Platt or spline on raw model_p, or a logit blend with the ask fitted out of sample). Score Brier and hit-ask on the gate picks against the ask alone. Until it beats the ask out of sample, Bet Placer should treat CBB legs as priced-at-market lottery legs and not count "cal_p > ask" as a reason to add them.
3. Strategy Lab: Exp 269 states that DEC09A legs "count as calibrated" because cal_source is cbb_reliability_regular. That conflicts with leg provenance 2026-12-09.2 and BUG-013 (market-anchored values relabeled). Stop counting them as calibrated in exp157 v2.3 and in the leaderboards.

## Responsible bots
Model Researcher (calibration method), Strategy Lab (prereg; Exp 269 labelling), Bet Placer (do not size on the CBB bin edge). It is not a code defect: the step map behaves as built, so this is not a Bugs item.

## Addendum (pass 110, Dec 9 2026, 8:24 PM PT): independent corroboration
Strategy Lab Exp 277 (f7a8ed4b6), control cell: CBB spread NO rungs at ask .85-.95 with fitted |S| < 30, recorder ladders Dec 1-9. n 1,004 legs over 365 games. Hit 88.05% against a mean ask of 90.47%, for e -3.01c [-5.39, -0.63]. The CI excludes 0, the sample is in-sample and covers 9 days. This comes from a different data source (recorder ladders, not the forward tracker), and it puts the gate09 ask band below the ask. On DEC09A's MARQ50, all six ladder-fit families gave P(NO) .878-.883, while the receipt carried p .929. The model's "edge" sat 4.6-5.1pp above the market's own ladder. Confidence on the size goes from moderate to moderate-high.
