# MR-42 REPORT — does model_p rank legs inside a price band? (IDEA-291), fallback legs, book gap
Wed Dec 9 2026, ~1:55 AM PT. Paper only, in-sample (nothing here is out of sample; nothing promoted). PREREG.md was committed first. Code: `mr42_lib.py`, `run_A.py`, `run_B.py`, `run_C_rows.py`, `run_C.py`. Outputs: `results_A.json`, `results_B.json`, `results_C.json`, `results_extra.json`, `C_scout_rows.csv`. Seed 20261203, 2,000 game-clustered draws (Test B matched comparator: 500 draws, stated).

## Counterarguments first
- The test set is mostly tracker candidates (7,346 of 10,515 legs), not picks. Picks pass through the builder's floors, so the picked set (3,169 legs) has a narrower model_p range; that makes AUC harder to detect there. I report both.
- Strata use series (finer than "market type"), the conservative choice. Hit rate is 83.6%, so each stratum has few misses. On average 96% of legs in a stratum have a distinct model_p, so ties are not the issue; power is. Per-sport CIs are wide.
- Game clusters are few for some slices (NBA tracker: 18 games). A single game can dominate.

## Test A (primary): within-band AUC (stratified: sport × series × side × .05 ask band)
Unique legs with model_p, ask, graded: **10,515** (3,169 picked from leg_grades + 7,346 tracker candidates), 608 game clusters, 169,427 hit/miss pairs.

| set | n | model_p AUC [95% CI] | ask AUC [95% CI] | p_cal AUC |
|---|---:|---|---|---|
| **Pooled (primary)** | 10,515 | **.512 [.481, .542]** | .535 [.511, .558] | — |
| Pooled, p_cal subset | 8,493 | .509 [.474, .545] | .541 [.516, .565] | **.498 [.466, .532]** |
| CBB | 4,815 | .501 [.456, .545] | .555 [.524, .587] | |
| NBA | 3,900 | .549 [.514, .579] | .525 [.495, .557] | |
| NHL | 1,398 | .513 [.462, .563] | .487 [.438, .538] | |
| NFL | 370 | .434 [.297, .568] | .439 [.293, .580] | |
| CFB | 32 | n too small | | |
| prop / spread / total (all sports) | 5,278 / 2,189 / 2,714 | .531 [.498, .560] / .543 [.481, .605] / .471 [.405, .536] | .505 / .614 [.560, .664] / .515 | |
| picked only | 3,169 | .509 [.463, .552] | .516 [.453, .578] | |
| tracker only | 7,346 | .521 [.484, .558] | .541 [.513, .570] | |
| ask ≥ .80 only | 7,490 | .527 [.490, .563] | .545 [.515, .574] | |

- **Primary family, Holm:** A1 (model_p AUC > .50) p = .214, Holm .643; A2 (model_p AUC − ask AUC > 0) diff −.023 [−.062, +.016], p = .881; A3 (p_cal AUC > .50) p = .532. None significant.
- **Verdict: KILL for the model's within-band signal. The pooled CI [.481, .542] includes .50, and its lower bound is far below .52.** Recommendation per the prereg: the builder should stop treating model_p − ask as a ranking score within a band. Ask itself carries more within-band rank (.535, CI excludes .50) than model_p; p_cal has none (.498).
- NBA is the lone slice with a CI above .50 (.549 [.514, .579], raw one-sided p = .006). It is exploratory (5 sports, not a primary test, Holm over the 5 sports ≈ .03) and fragile: picked NBA legs show .503 [.437, .569] (1,568 legs, 120 games); tracker NBA candidates show .564 [.523, .599] on only 18 games. Confidence it is real: low. It is worth a forward check, not a promotion. NBA props only, ask ≥ .80: .568 [.521, .605], and its difference from ask AUC is +.022 [−.039, +.070].
- Spreads: ask AUC .614 vs model_p .543; the market is a better ranker than the model there.
- Sensitivities (all CI cover .50 except NBA): Dec 3–8 dates only .513 [.476, .549]; excluding market-like sources .514; first-ticket values .511.

**Top vs bottom half of model_p − ask within strata** (fee-adjusted return, y − ask − .07·ask·(1−ask)):
| set | top half | bottom half | top − bottom [CI] |
|---|---|---|---|
| pooled (10,222 legs) | −1.91% | −1.34% | **−0.58pp [−2.48, +1.29]** |
| picked only (2,888) | −2.15% | +0.25% | −2.40pp [−5.41, +0.48] |
| ask ≥ .80 (7,388) | −1.26% | −1.69% | +0.43pp [−1.50, +2.27] |
| CBB / NBA / NHL / NFL | −3.4% / −0.2% / −0.7% / −4.7% | −0.8% / −2.2% / −1.6% / +1.8% | −2.7 / +2.0 / +0.9 / −6.5pp, all CIs cross 0 |
Ranking by model_p − ask does not improve return (the point estimate for picked legs is negative), and the legs the model likes most are not better than the ones it likes least.

**model_source of the testable picked set:** 2,725 of 3,169 have no model_source recorded; the rest are small groups (blend50 124, NFL production 80+20, joint-team-scores 115, NBA production 51, NHL ~35). Of 4,173 graded picked legs with an ask, 3,170 (76%) have model_p and 1,003 do not: 677 with no source, 68+5 market_fallback, 54 live_ingame, ~155 older Codex / NFL-conservative / rerender models, ~41 market-mid fallbacks. By sport (no model_p): NBA 554, NFL 227, NHL 126, CBB 75, CFB 21. So the "model_p missing on most picked legs" worry applies to 24% of graded picked legs with an ask (the 47-of-485 in Exp 219 refers to a different date set); the NBA/NFL gap is the largest. The testable set is skewed toward legs with a model, and the missing ones are disproportionately NFL and NBA.

## Test B: market_fallback legs
- All 77 market_fallback legs exist for game date **Dec 8 only**. A rule chosen on pre-Dec-6 data and evaluated on Dec 6–8 cannot be run. Pre-Dec-6 NHL NO props with no recorded model are ~15 and from a different builder.
- **All 31 fallback NHL NO props (goal 18, assist 13) are from one game (SEA @ SJ).** 27/31 = 87.1%, mean ask .9335, hit − ask −6.3pp, fee-adjusted return −6.7%. Effective independent games = 1, so a game-clustered CI is undefined. A naive Wilson CI ignoring clustering is 71.1%–94.9% for the hit rate (too narrow: the misses are correlated with that game's scoring); it includes the ask.
- All fallback legs together: 72/77 = 93.5% vs ask .913 (+2.2pp, return +1.6%, CI −4.3% to +8.5% over 6 games). Non-NHL fallback legs went 45/46 (the single miss is an NBA steals prop; the other 4 misses are NHL). Fallback legs are not uniformly bad.
- Comparators with real model_p, same sport/side/band: picked NHL NO props (n=728, 103 games) hit − ask +0.9pp [−2.4, +4.1]; tracker NHL NO candidates with ask ≥ .85 (n=432, 38 games) −2.7pp [−7.0, +1.2]. The matched-comparison CIs in results_B.json are degenerate because the fallback group is one game; do not read them.
- **Verdict: R1 (exclude fallback NHL NO props) and R2 (haircut) cannot be validated. n = 31 legs from 1 game; "not supported" under the prereg rule (no valid CI), and the date also triggered the question, so it is not out of sample.** The in-sample break-even haircut is 6.3pp. A 6pp haircut would have dropped 1 of 31 legs and left 27/30 at ask .936. Even model-based NHL NO candidates at ask ≥ .85 ran −2.7pp vs ask on Dec 3–8, so the NHL NO shortfall may be a price-band or slate effect rather than a fallback effect. Forward test per the prereg: Dec 9+ fallback NHL NO props, ≥ 100 legs and several games. Confidence the fallback-specific penalty is real: low. Confidence the evidence is too thin to act on: high.

## Test C (exploratory): devigged DK gap
Joinable: my copy of Scout's pipeline reproduces their 4,583 legs / 4,450 scored exactly; all 4,450 join to tracker model_p; 327 were also picked.
- Within-band AUC, all 4,450 legs (236 games): book-implied pb .549 [.505, .593]; ask .546 [.513, .580]; model_p .499 [.452, .548]. **pb − ask AUC difference +.004 [−.028, +.035].** The book price ranks within a band no better than the ask itself, so the gap adds no signal. Spreads: pb .604, ask .599; totals pb .509, ask .507.
- Picked subset (327 legs, 82 games): pb .529 [.407, .634], model_p .397 [.264, .541], ask .488; too small.
- Legs ≥ 3¢ rich vs book before fee (821 legs): hit − ask −0.75pp. (Scout's −3.9% ROI used a fee-inclusive gap with 1,489 legs; definitions differ, not re-derived here.)
- Verdict: no within-band ranking value in the DK gap. Confidence: moderate.

## Confidence
- Model_p adds no detectable within-band ranking pooled: moderate-high (CI .481–.542 is consistent with a true value up to about .54, so small signal is not excluded; it is excluded at .52+).
- Do not infer the model is useless: calibration and level information (what level of p to demand) is outside what a within-band AUC measures.
- NBA slice signal real: low. Fallback NHL NO penalty real: low. DK gap adds ranking: low-moderate that it does not.
