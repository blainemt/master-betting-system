# Exp 8: IDEA-29 price-band rule (PAPER ONLY, no shrink, builder untouched)
Run Sun Nov 29 2026 ~2:30 AM PT. Script `exp8_idea29_bands.py`; output `exp8_idea29_results.json`; forward arm frozen in `PREREG_IDEA29_ARM_2026-11-29.md` (2026-11-29 02:37:03 PST).

## Verdict: NOT SUPPORTED as a market bias; mid-band shortfall on our legs is in-sample and not significant. Confidence: low (~15%) that drop-<70c beats the current builder OOS; low (~10%) that it beats the category whitelist.
**Strongest counter (wins):** on ALL listed paper-trial legs the YES side sits below the ask by about 2-3 pts in **every** band (0.05-0.91), not specially at 0.50-0.70. That is the ask-side spread/vig, not a reverse favourite-longshot pocket. Dropping <70c legs changes hit-ask by only **-0.58 pts [-1.49, +0.35]** on the market universe.

## Replication (U1 = real ticket legs, unique date+ticker+side with hit & ask, n=1,896 — matches Ideas Bot)
| side, band | n | hit | ask | diff | game-clustered CI | night-clustered CI |
|---|---|---|---|---|---|---|
| YES .50-.70 | 140 | .5714 | .6116 | -.0402 | [-.1223, +.0521] | [-.1076, +.0298] |
| YES .70-.85 | 389 | .7738 | .7874 | -.0136 | [-.0630, +.0319] | [-.0549, +.0231] |
| YES .85+ | 528 | .9223 | .9025 | +.0198 | [-.0032, +.0408] | [-.0015, +.0418] |
| NO .50-.70 | 28 | .6071 | .6307 | -.0236 | [-.2150, +.1588] | [-.0730, +.3133] |
| NO .70-.85 | 327 | .7920 | .7935 | -.0014 | [-.0504, +.0494] | [-.0573, +.0397] |
| NO .85+ | 463 | .9201 | .9011 | +.0190 | [-.0052, +.0409] | [-.0149, +.0362] |
Every pooled cell's CI includes 0. YES .50-.70 spans 79 games / 13 nights.

By sport (U1, YES .50-.70): NBA n=85 +.0106 [-.083, +.118]; NFL n=24 -.1083 [-.324, +.117]; NHL n=26 -.1496 [-.343, +.087]; CBB n=4; CFB n=1. NFL YES .70-.85 n=44 -.1123 [-.236, +.018]; NFL NO .85+ n=76 +.0454 [+.009, +.066] (12 games, 2 nights). NBA YES .85+ n=409 +.0243 [-.0002, +.047]. All other sport cells cross 0 or are n<15.

## Chrono / OOS
- **The -4 pt YES mid-band is entirely early data:** 138 of 140 legs are dated <= Nov 20 (cut A late: n=2; cut B late: n=2). An OOS test on our ticket legs is impossible — model picks stopped using <70c YES legs.
- Late U1 (Nov 21-28): YES .70-.85 n=36 -.2106 [-.374, -.020]; YES .85+ n=80 +.0404 [-.013, +.085]; NO .85+ n=425 +.0267 [+.0035, +.0483] (5 nights).
- U2 (paper trial) YES .50-.70: early (<=Nov 20) -.0244 [-.048, -.0004], late -.0360 [-.065, -.008]; cut B late (Nov 25-27) -.0598 [-.101, -.020] — but YES .70-.85 and .85+ are also negative in the same windows (-.0251, -.0159; -.0347, -.0296).

## Critical counter test: paper-trial universe (U2 = all listed/graded legs, NBA/NHL/NFL, Nov 6-27, n=59,874, voids dropped)
| side, band | n | hit | ask | diff | game CI |
|---|---|---|---|---|---|
| YES .50-.70 | 5,598 | .5615 | .5906 | -.0291 | [-.0484, -.0116] |
| YES .70-.85 | 4,133 | .7498 | .7703 | -.0205 | [-.0366, -.0051] |
| YES .85+ (.85-.90 only) | 1,497 | .8497 | .8743 | -.0246 | [-.0441, -.0060] |
| NO .50-.70 | 6,414 | .5868 | .5963 | -.0095 | [-.0256, +.0065] |
| NO .70-.85 | 6,128 | .7725 | .7768 | -.0043 | [-.0169, +.0093] |
| NO .85+ | 3,545 | .8618 | .8757 | -.0139 | [-.0262, -.0007] |
Fine YES bins on U2: .05-.30 -.0179, .30-.50 -.0194, .50-.60 -.0220, .60-.70 -.0372, .70-.80 -.0211, .80-.85 -.0193, .85-.91 -.0246. Flat-ish, no reverse-FLB shape.
- **Drop-<70c contrast** C = (hit-ask | .50-.70) − (hit-ask | ≥.70), game-clustered: U2 both sides **-.0058 [-.0149, +.0035]**; YES -.0076 [-.0219, +.0071]; NO -.0017; NBA -.0007 [-.0106, +.0098]; NFL +.0086 [-.0233, +.0393]; **NHL -.0396 [-.0652, -.0128]** (only significant cell, found after looking at 3 sports x 3 sides — treat as a forward hypothesis, frozen as a secondary in the prereg). U1 both sides -.0453 [-.1207, +.0349].
- **Model-pick effect, not market:** at 85+, model-picked legs beat the ask (U1 YES +.0198, NO +.0190) while all-listed legs are below it (U2 YES -.0246, NO -.0139). That is selection at the top, in-sample.
- NFL on U2 (14 games, 7 nights): YES below ask in all bands (-.0958, -.1137, -.0682), NO above (+.0643, +.0296, +.0095). Matches the U1 NFL NO .85+ +.0454 direction. Too few games to act on.

## Today's 141 frozen NFL NO legs
5 asks <.70, 33 >=.85, 103 in .70-.85 (verified from the prereg csv). Drop-<70c would remove 5 of 141 legs; it is near-irrelevant to these tickets.

## Forward arm
Frozen: arm A = current, arm B = drop ask<.70; primary = game-clustered contrast C on post-freeze real legs AND on paper-trial legs; no verdict before 10 nights; kill rules in the prereg. Nov 29 is night 1 at most.
