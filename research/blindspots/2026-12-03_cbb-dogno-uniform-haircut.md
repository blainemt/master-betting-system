# CBB spread haircut is uniform; Exp 176 says the shortfall is in dog-NO, not fav-NO

Pass 64, 2026-12-03 ~8:35 PM PT. Blindspots Bot.

## Claim
The pending build5 patch (research/codex_manager/build5_floor_haircut/, "not applied") sets CBB spread and total cal_use = min(ask, p_cal_regular) - 0.02 for every leg. Exp 176 (9ee0fad61) split the Nov 1-27 tight-book shortfall with a game-clustered bootstrap:
- NO on the dog: d -0.0365 [-0.0566, -0.0189], 2,106 legs / 851 games (hit .895 vs ask .931). Worst in [0,14) points from the main margin, at -0.0555.
- NO on the favourite: d -0.0065 [-0.0222, +0.0084], 2,714 / 941 g. The CI contains 0.
- Fav-NO minus dog-NO: +0.030 [+0.005, +0.056].
- Totals: over -0.0192, under -0.0133. No side difference and no distance gradient.

A flat -0.02 under-penalizes dog-NO by about 1.7 pts (3.5 pts near the line) and over-penalizes fav-NO by about 1.4 pts. The builder will still prefer near-line dog-NO legs over fav-NO legs at equal asks, which is backwards. Exp 176's cycle note and the LARGE_PARLAY_EDGE entry route the forward spec, V-94a and V-220c, but they do not route the dog/fav split to the builder or to the Exp 166 forward look.

## Caveats (checked)
- The split is descriptive, retrospective and in sample: one test among a non-grid m of 315 (Bonferroni z 3.78). The fav-minus-dog CI lower bound is +0.005, which would not survive Bonferroni.
- The spread shortfall comes entirely from Nov 14-27 (-0.0274). Nov 1-13 is -0.0006. Time instability is as plausible as a stable dog-NO effect.
- 1,075 spread legs had no main line, so their favourite was taken from the ML.

## Money at stake
Small right now: cash was about <redacted> and Dec 3 finished 0 of 30. Live Dec 1-3 CBB spread NO legs went 10 of 13 against 10.8 at the ask. Once deposits resume, this becomes structural for any CBB-padded rung, because high-ask spread NOs are the CBB legs the builder still selects (pass 56). Confidence: moderate on the split, low on whether it persists.

## Concrete test (who)
- Strategy Lab: add dog-NO vs fav-NO as a labelled sub-row in the frozen Exp 166 forward look (Dec 4+). Use the same game-clustered CI and record it as descriptive so the frozen spec is unchanged. Decide the haircut shape only from forward data.
- Codex Manager (build5 dry run): compute a side-aware variant, dog-NO = min(ask, p_cal_regular) - 0.035 and fav-NO = min(ask, p_cal_regular), and diff its selections against the uniform -0.02 patch on the next slate. Apply nothing until the forward look reads.
