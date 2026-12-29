# REPORT MR-32: IDEA-258 (NBA p>=.75 logit recalibration) and Scout #202 (role/star far-over shift) — Fri Dec 4 2026 (PT)
PREREG 23fe54466 (committed before any score). Paper only; served p and the 80% floor unchanged. Seed 20261203, 2000 game-clustered draws. Deviations: score_kalshi.py and score_b.py use their own rng stream (PREREG said one stream for A incl. Kalshi); posthoc_split.py is post hoc and labelled; 0 non-half modal lines exist, so the "unfiltered" sensitivity is vacuous.

## Counterarguments first
1. **The direction of IDEA-258 is wrong on this construct.** The fit is logit p' = +0.216 + 0.805·logit p (primary) / +0.229 + 0.799·logit p (final). The fixed point is p≈.75, so every p above .75 is pushed DOWN (.90 -> .88, .975 -> .97). Anchored-NB p in the Exp 193 construct is not compressed above .80; it is about 1-1.8 pp overconfident in every band, in every season. The "PASS" below is an overconfidence fix, not a stretch.
2. **Exp 195 scored the served p (50/50 blend of own forecast and book NB, last issuance); this tests anchored NB.** Nothing here can confirm or refute the +8.4 pp at .80-.90 on 2 days / 14 games. The two objects differ, and the Exp 195 sign flips between bands (+8, -2), which is also what noise gives. No evidence from this run supports a stretch of served p.
3. **Tailcal never touches these legs.** It is defined for strikes 0.5-1.5 sd above main; 0 of 197,504 p>=.75 floor legs are affected, so "tailcal-only" == raw anchored NB here. The comparison is recal vs raw NB, not vs a live correction.
4. **The pooled fit is a points-role effect.** Points are ~53% of legs and carry the whole gain; reb/ast/3PM are close to calibrated and the pooled recal over-corrects them (see post hoc).
5. **The 2026-27 anchors are single-book Pinnacle near-close; training is multi-book consensus.** Declared departure. 3PM is absent (no Pinnacle rows). r (artifact) was fit on 2023-24 so it is in-sample for those seasons (LOSO does not refit it).
6. **Part B's decision rule is on point estimates and the CIs on 256 games are ±1.4-1.8 pp.** A keep on that is weak evidence.

## Part A main table (IDEA-258). Universe U = floor legs with p>=.75 (points off 1-10, reb/ast off 1-5, 3PM off 1-2); y played-only unless stated
| Fold | n legs / games | dLL RECAL−TC (×1e-4) [95% CI] | dLL RECAL−FLAT | Holm-adj p (R−TC / R−FLAT) | RECAL own-p bands .75-.80 / .80-.85 / .85-.90 / .90-.95 / .95+ (gap pp) | TC bands (gap pp) | admitted p'>=.80: TC / FLAT / RECAL |
|---|---|---|---|---|---|---|---|
| PRIMARY fit 2023-24 → test 2025 | 65,615 / 432 | **−21.46 [−30.94, −11.97]** | +1.92 [−0.00, +3.97] (RECAL worse than FLAT) | .002 / .052 | −0.56 / +0.62 / +0.41 / +0.33 / −0.55 | −1.19 / −0.92 / −1.32 / −1.57 / −1.78 | 55,427 / 52,342 / 53,321 |
| LOSO test 2023 | 64,396 / 422 | −20.60 [−30.23, −11.42] | +1.43 [−0.54, +3.46] | | −1.22 / +0.15 / +0.40 / +0.25 / −0.27 | −1.55 / −1.07 / −1.56 / −1.77 / −1.58 | 54,106 / 51,093 / 52,362 |
| LOSO test 2024 | 67,493 / 438 | −21.08 [−29.63, −11.91] | +1.90 [−0.22, +4.21] | | −0.24 / −0.18 / +0.29 / +0.43 / −0.31 | −0.52 / −1.41 / −2.01 / −1.48 / −1.60 | 56,736 / 53,541 / 54,630 |
| LOSO pooled | 197,504 / 1,292 | −21.05 [−26.55, −15.54] | +1.75 [+0.61, +2.95] (RECAL worse) | .002 / .005 | −0.66 / +0.19 / +0.36 / +0.34 / −0.38 | −1.08 / −1.14 / −1.63 / −1.60 / −1.66 | |
| 2026-27 synthetic (b), final fit 2023-25 | 27,210 / 256 | −21.37 [−35.82, −7.56] | +4.06 [+0.61, +7.79] (RECAL worse) | .007 / .0165 | −0.97 / +0.59 / +0.67 / +0.27 / −0.38 | −1.06 / −1.11 / −1.70 / −1.25 / −1.64 | 23,263 / 21,960 / 22,351 |
| 2026-27 synthetic (a) scratch=loss | 27,513 / 256 | −48.46 [−67.07, −30.60] | +5.40 [+1.70, +9.40] | | −1.75 / −0.46 / −0.30 / −0.69 / −1.44 | −1.87 / −2.05 / −2.68 / −2.21 / −2.70 | 23,524 / 22,209 / 22,604 |
FLAT arm (probability shift −1.49 pp primary, −1.46 pp final) band gaps on 2025: +0.21 / +0.88 / −0.16 / −0.22 / −0.26. Thin bands (n<100): none. Holm FA = {R−TC primary .002, R−FLAT primary .052, R−TC LOSO .002, R−FLAT LOSO .005}; the 2026-27 family of 2 (R−TC, R−FLAT) is descriptive.
**Admitted-leg change (the costly side):** RECAL adds 0 legs at p'>=.80 in every fold and drops 3.8% (2025: 2,106 of 55,427; those dropped legs hit .799 vs TC p .805, gap −0.7 pp [−2.3, +1.1]); FLAT drops 5.6% and adds 0. On 2026-27 RECAL drops 3.9% (912 legs hit .776 vs .805, −2.8 pp [−5.5, −0.1]). Raw .75-.80 legs (10,188 in 2025) are not promoted to .80 by either arm.
**By market, 2025 OOS** (RECAL−TC dLL ×1e-4; TC gap at p>=.80 → RECAL own-p>=.80 gap): points −40.70 [−55.11, −26.97]; −1.97 [−2.59, −1.31] → −0.35. Rebounds −4.25 [−18.39, +8.36]; −1.12 → +0.55. Assists +11.85 [−4.80, +27.73]; −0.24 → +1.60. Threes −8.43 [−24.10, +7.19]; −1.39 → +0.52.
**Kalshi rungs at the live floor** (2026-27, min(p',ask)>=.80 and ask 0.825-0.995, fee-adjusted return, (b); 6,284 of 6,871 anchors matched to a ladder, 10,022 floor rungs, 241 games): ask-only 4,070 legs hit .9027 return −0.52% [−1.44, +0.45]; TC 4,032 / −0.59% [−1.52, +0.40]; FLAT 3,953 / −0.60% [−1.57, +0.33]; RECAL 3,985 / −0.60% [−1.51, +0.31]; TC-not-RECAL 47 legs +0.45% [−10.4, +9.5]; RECAL adds 0. Scratch=loss (a): all arms −1.31% to −1.38%. The ask filter dominates; the arms drop 1.2-2.0% of admitted rungs and cannot be separated on return.

### Post hoc split (not in PREREG; labelled; posthoc_split.py)
| | fit a / b / flat | 2025 OOS own p>=.80 gap TC → FLAT → RECAL | 2026-27 (b) own p>=.80 gap TC → FLAT → RECAL |
|---|---|---|---|
| Points | +0.40 / 0.69 / −1.97 pp | −1.97 [−2.60,−1.34] → −0.17 → +0.35; dLL R−TC −46.5e-4 [−66.3,−26.1], R−FLAT −2.2 [−5.8,+1.6] | −2.24 [−3.21,−1.21] → −0.33 → +0.08; dLL R−TC −46.5e-4 [−76.5,−17.9], R−FLAT +3.9 [−2.0,+9.9] |
| Reb/ast/3PM | −0.05 / 0.97 / −0.94 pp | −0.85 [−1.33,−0.38] → +0.10 → +0.04; dLL R−TC −5.8e-4 [−10.5,−0.9] | −0.25 [−0.97,+0.43] → **+0.83 [+0.17,+1.48]** → +0.67; dLL R−TC +2.0e-4 [−5.9,+9.7] |
Points p>=.80 TC gap by role (line<15) / star: 2025 −2.90 [−3.67,−2.17] (n 20,440) / +0.12 [−1.08,+1.42] (n 9,158); 2026-27 −3.54 [−4.72,−2.38] (n 9,173) / +0.20 [−1.57,+1.87] (n 4,883). The overconfidence is points-role, matching MR-26 / #187 Platt, not a high-p phenomenon. A non-points shift fit on history overshoots on 2026-27 (+0.7 to +0.8 pp).

### Part A verdict
- **P1 (dLL R−TC CI < 0): met. P2 (all five RECAL bands within ±2 pp on 2025): met (max |gap| .62). Pre-registered result: PASS vs raw NB, but "FLAT suffices"**: RECAL does not beat FLAT on 2025 (CI touches 0, +1.92e-4) and is significantly worse than FLAT pooled LOSO and on 2026-27. LOSO robust (3 of 3 folds negative, pooled CI < 0).
- **Interpretation: the hypothesis as stated (compression above .80 → stretch) is rejected on the anchored-NB construct.** What passes is a downward overconfidence correction that is concentrated in points role players; it admits fewer legs, never more. It does not test the served p, and it is not a reason to change the floor. A forward sealed look would need served-p receipts with main_line, not NB.
- Confidence: ~90% that anchored-NB p>=.75 is not compressed (n 197,504 legs, 1,292 games, every band negative); ~80% that the pooled PASS is mostly the known points-role overconfidence; ~70% that a flat/points-role shift is adequate and the second parameter adds nothing; ≤25% that any of this transfers to served-p Exp 195 behaviour (untested).

## Part B (Scout #202) — points far-over rungs 0.5-1.5 sd above main, 2026-27 synthetic (b)
Shifts refit on 2023-25 (fit_b.json): S1 single −3.32 pp (0.5-1.0 sd) / −3.69 (1.0-1.5); K role −2.28 / −2.91, star −4.87 / −4.86 (role n 78,665, star 52,406 rungs); Kg role −2.59, star −4.87. S0 is the shipped −4.03 / −3.51 (fit on 2025-07..2026-06, so 2025 is not OOS for it).
| Arm | role gap pp [CI] (n 10,916) | star gap pp [CI] (n 9,576) | Brier | dBrier vs S0 (×1e-4) [CI] | vs S1 | Holm (vs S0) |
|---|---|---|---|---|---|---|
| plain NB | −2.18 [−3.62,−0.80] | −4.84 [−6.51,−3.09] | | | | |
| S0 shipped single | +1.58 [+0.28,+2.97] | −1.07 [−2.66,+0.63] | .13383 | | | |
| S1 refit single | +1.32 [−0.07,+2.69] | −1.33 [−2.97,+0.38] | .13380 | | | |
| **K role/star × bin** | **+0.41 [−0.93,+1.86]** | **+0.03 [−1.60,+1.75]** | .13364 | −1.91 [−4.55,+0.41] | −1.60 [−4.19,+1.00] | .45 |
| Kg role/star | +0.41 [−0.90,+1.83] | +0.03 [−1.70,+1.77] | .13364 | −1.94 [−4.27,+0.50] | −1.63 [−4.12,+0.95] | .45 |
256 games, group CI half-widths 1.4-1.7 pp (≤2). (a) scratch=loss: same ordering (K role +0.21, star −0.15; dBrier −1.79 [−4.26,+0.70]).
S0 fails the kill test (role +1.58 > 1 pp, 256 games per group, so the single shift does NOT already have both groups within 1 pp).
History LOSO (shifts refit without the held season): K−S1 Brier 2023 −2.17e-4 [−3.61,−0.78] (Holm .003); 2024 −0.47 [−2.60,+1.75]; 2025 −0.64 [−2.68,+1.53]. On 2025 S0 is in-sample (its window), K role −0.74, star +0.02. Plain-NB gaps by season reproduce the scout (role −2.0/−2.7/−3.1, star −5.4/−4.3/−4.9).
**Verdict: KEEP by the pre-registered point-estimate rule (both groups within 1 pp, Brier below S0 and S1), NOT CI-supported (Holm .45), economically negligible (≈2e-4 Brier).** Role/star keying is real in the sense that plain NB gaps differ (−2.2 vs −4.8) and the single shift over-corrects role (+1.6) and under-corrects star (−1.1). Confidence the keying is real ~65%; confidence it matters for anything the 80% floor admits: ~0% (far-over rungs have p about .16, hit .15-.18; none are 80% legs; it only matters for priced long-shot singles). The mixture (#196) was not added.

## One plain-English line
The model's NBA probabilities are not too timid at the top, they are about 1.5 points too confident (mostly points props for role players), so a "stretch" would hurt; a small downward shift helps on paper but a flat cut does as well, and the far-over shift by role/star is slightly better than the single shift but too small to matter for any 80% leg.

## Files
PREREG.md, fetch.py, lib.py, build.py (+build.log), fit.py (+fit.log, fit_params.json, fit_b.json), score_a.py (results_a.json/.txt), score_kalshi.py (results_kalshi.json/.txt), posthoc_split.py (results_posthoc_split.txt), score_b.py (results_b.json/.txt). Not committed (regenerable): *.pkl. Look ledger: look 1 of both rules on 2026-27.
