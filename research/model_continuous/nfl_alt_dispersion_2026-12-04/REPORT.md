# REPORT: NFL prop alt-floor pricing, frozen-fit 2026 holdout (Scout #191 / #192) — Fri Dec 4 2026
Paper only. PREREG commit 682a32949 (before any 2026 outcome was joined); frozen fits d8faba21d. Nothing pushed; snapshots.db opened `mode=ro`; no daemon or live artifact touched; ODDS_API_KEY not used (stored data only).
Files: PREREG.md, lib.py, fit.py/fits.json (2023-25 frozen fits + 2025 reproduction gate), build_holdout.py, score.py → results.json / results_table.txt, extras*.py (post hoc, labelled), results_preD3.json (before deviation D3).

## 0. Counterarguments first (what could make this wrong)
1. **n is too small.** Usable holdout = 57 NFL games with book anchors (Pinnacle/Bovada, weeks ~8-12) and 72 games with Kalshi rungs. Scout #191 asked for >=100 games, so its kill rule is "not evaluable". Every family-level 95% CI is 8-9 pp wide (±4 pp) at p>=.80; CIs for 'near-main' cells are 15-30 pp wide.
2. **Holdout books differ from training books.** Fits used a ~10-book US consensus (lead ~9 min). 2026 is Pinnacle + Bovada (two-sided), 44% of anchors have 2 books at the modal line; median lead 5-8 min (so lead is not the issue; S-LEAD90 changes little).
3. **Bovada mislabels stats** (QB passing yards filed under rush yards; RB rushing yards filed under reception yards). I found this only after the first scoring pass showed absurd Kalshi disagreements, and fixed it (deviations D1-D3 below). The yardage cells therefore carry a post-PREREG data-cleaning step; pre-D3 numbers are kept in results_preD3.json and the conclusions do not depend on it (same ordering, same verdict class).
4. **Scratches**: 6% of receptions anchors had no box-score row. The primary (like training) drops them. If Kalshi settles a scratched player's leg as a loss, every gap below worsens by ~3-4 pp (S-DNP). I could not verify Kalshi's settlement rule from stored data.
5. **Scout's #192 rules were picked on 2025**, so 2025 results are optimistic; only 2026 is clean.

## 1. Reproduction gate (2025, fit 2023-24) — passed with one disclosed difference
Pooled NB r: receptions 17.02, rec yds 1.09, rush 1.46 (Scout: 17.0 / 1.09 / 1.46). Receptions p-band gaps -3.4/-1.4/-1.1/-0.4 identical. Bucketed r matches Scout in buckets 0-3 (rec 0.79/1.66/2.18/2.58; rush 0.87/1.96/3.23/3.72). Bucket 80+ differs by PREREG rule: Scout fit it on 71 (rec) / 51 (rush) rows (r 3.66 / 5.13); my rule borrows the next-lower bucket when train rows <150 (2.58 / 3.72). Effect: Y_BUCK 2025 gaps -2.1 pp (rec) / -2.0 (rush) vs Scout's -2.9/-3.6/-2.6 at p>=.85 bands (same shape). Lognormal beat gamma on 2025 log loss for both markets, so Y_SKEW = lognormal.
Frozen 2023-25 fits (fits.json): receptions NB r=18.02; rec yds pooled r=0.99, bucketed r 0.70/1.63/2.31/2.44/2.44; rush pooled 1.39, bucketed 0.83/2.06/3.06/3.59/3.59.

## 2. Holdout facts
- Anchors (primary = player has a box-score row): receptions 727 player-games, rec yds 731, rush yds 365; 57 games each. Unmatched/no-box players: 48 / 48 / 4 (S-DNP), name-failures 6 / 7 / 4 dropped.
- Kalshi rungs: 18,622 rungs over 72 games (KXNFLREC 5.8k, KXNFLRECYDS 8.9k, KXNFLRSHYDS 3.9k), latest pre-tip snapshot (median 9-11 min before kickoff).
- Live path: daily_plan prices ONLY NFL receptions, floors k=1..3 (floor_cal r=8 + Platt), Book-NB is None for NFL (no size in SIZES), so Model % = floor_cal alone. Live NFL yardage is not priced at all.
- Main-line Over calibration drift (book no-vig p vs hit, primary): receptions 2023 +2.1 pp, 2024 -1.5, 2025 -2.2, **2026 -3.4** (-6.2 with scratches as misses); rec yds +2.0, -0.1, -1.8, **-2.0**; rush -3.0, -3.1, -1.8, **-1.3**. Overs hit less than book prices in every family; most of the floor gaps below are this level shift, not a dispersion-shape problem.

## 3. MAIN TABLE — F1: synthetic floors, p>=.80, hit minus p (negative = overconfident), game-clustered 95% CI (B=2000, seed 20261203), Holm over 10
| family | arm | legs | games | mean p | hit | gap pp | 95% CI pp | Holm p |
|---|---|---|---|---|---|---|---|---|
| receptions | REC_NB (pooled NB r=18, book-anchored) | 892 | 57 | .906 | .873 | **-3.26** | [-6.86, -0.07] | .43 |
| receptions | LIVE (floor_cal, k<=3) | 745 | 57 | .893 | .882 | **-1.06** | [-4.06, +1.78] | 1.0 |
| rec yds | Y_POOL | 836 | 57 | .884 | .864 | -2.07 | [-6.08, +1.59] | 1.0 |
| rec yds | Y_BUCK | 1063 | 57 | .891 | .866 | -2.43 | [-6.95, +1.62] | 1.0 |
| rec yds | Y_SKEW (lognormal) | 823 | 57 | .897 | .875 | -2.21 | [-6.16, +1.51] | 1.0 |
| rec yds | Y_BUCK-3 (Scout rule) | 866 | 57 | .878 | .872 | **-0.62** | [-5.00, +3.47] | 1.0 |
| rush yds | Y_POOL | 455 | 57 | .893 | .868 | -2.44 | [-6.67, +1.38] | 1.0 |
| rush yds | Y_BUCK | 620 | 57 | .893 | .871 | -2.24 | [-5.72, +1.08] | 1.0 |
| rush yds | Y_SKEW | 579 | 57 | .898 | .865 | -3.29 | [-6.96, +0.07] | .51 |
| rush yds | Y_BUCK-3 | 521 | 57 | .878 | .875 | **-0.28** | [-4.40, +3.43] | 1.0 |
Nothing survives Holm. Point gaps are all negative (as they were in 2025); the -3 pp subtraction brings the yardage arms to ~0 but it is a flat shift that I note equals the 2026 main-over drift, so it is partly mechanical.
Scratches as misses (S-DNP, descriptive): receptions REC_NB -6.2 [-10.1,-2.7], LIVE -4.7 [-7.9,-1.8]; rec yds Y_BUCK-3 -5.1 [-9.5,-1.1] (others -6 to -7); rush Y_BUCK-3 -0.5 [-4.5,+3.2].
Model quality, common leg set (Brier / log loss): receptions REC_NB .1193/.3971 vs LIVE .1202/.3966 (n 941, indistinguishable); rec yds (n 1237) Y_BUCK-3 .1291/.4266 < Y_BUCK .1294/.4353 < Y_SKEW .1298/.4402 < Y_POOL .1313/.4375 (the subtraction lowers loss only because the 2026 main-over drift is negative; no formal test); rush (n 674) Y_BUCK-3 .1254/.4116, Y_BUCK .1258/.4154, Y_SKEW .1280/.4315, Y_POOL .1315/.4360. Own-leg-set losses differ in leg sets and are not comparable. See results.json paired_loss.

## 4. Where the gap sits (descriptive; distance below main)
Receptions LIVE by k below main: 1 below -2.6 [-9.0,+4.2] (n111); 2-3 below -0.3 [-3.6,+2.9] (n511); 4 below -2.7 [-9.8,+2.9] (n123). REC_NB: -4.5 / -2.8 / -4.9.
Rec yds (post hoc pooled cuts, Y_BUCK / Y_BUCK-3): <=10 yds below main -5.2 [-14.7,+3.5] (n56) / -1.6 [-12.4,+8.1] (n45); 15-20 below **-5.8 [-12.0,-0.3] (n215) / -7.8 [-15.0,-0.9] (n141)**; >=25 below -1.3 [-6.5,+3.2] (n792) / +0.9 [-4.1,+5.3] (n680).
Rush yds: <=10 below **-16.3 [-29.9,-4.0] (n50, Y_BUCK)**; 15-20 -3.4 [-10.9,+3.7]; >=25 -0.5 [-4.5,+3.4] (n465) / +0.8 [-3.5,+4.9] (n412 BUCK-3). Rush 80+ main-line bucket n=13-27, hit 100%, too thin.
By main-line bucket (rec yds Y_BUCK-3): <30 -0.5 (n237), 30-45 0.0 (n389), 45-60 **-5.2** [-14.1,+3.5] (n178), 60-80 **+8.5** [-0.3,+15.2] (n62). Scout's "floors within 10 yds of main -7 to -14 pp" is confirmed in direction for 15-20 yds on rec yds and for <=10 on rush; the <=10 rec-yds cell is too thin to confirm.

## 5. Kalshi rungs and the ask (72 games, real asks; fee-adjusted R = y - ask - .07*ask*(1-ask))
Pass filter: min(arm p, ask) >= .80 and ask >= .825. One-sided H0: mean R <= 0; Holm over 10 cells.
| family | arm | pass legs | games | hit | mean ask | mean p | mean R (per contract) | 95% CI | ROI | Holm |
|---|---|---|---|---|---|---|---|---|---|---|
| receptions | REC_NB | 268 | 57 | .817 | .879 | .879 | **-6.95%** | [-12.5, -1.5] | -7.9% | 1.0 |
| receptions | LIVE | 221 | 70 | .828 | .894 | .863 | **-7.24%** | [-12.5, -2.3] | -8.1% | 1.0 |
| rec yds | Y_POOL | 69 | 38 | .855 | .865 | .821 | -1.8% | [-14.4, +7.2] | -2.1% | 1.0 |
| rec yds | Y_BUCK | 217 | 57 | .848 | .856 | .868 | -1.7% | [-8.6, +4.2] | -2.0% | 1.0 |
| rec yds | Y_SKEW | 163 | 56 | .883 | .861 | .842 | **+1.4%** | [-5.3, +7.1] | +1.7% | 1.0 (p_one .32) |
| rec yds | Y_BUCK-3 | 194 | 56 | .861 | .858 | .844 | -0.6% | [-7.9, +5.1] | -0.7% | 1.0 |
| rush yds | Y_POOL | 32 | 22 | .812 | .873 | .842 | -6.8% | [-23.3, +6.4] | -7.8% | 1.0 |
| rush yds | Y_BUCK | 80 | 43 | .850 | .865 | .866 | -2.3% | [-10.4, +5.6] | -2.7% | 1.0 |
| rush yds | Y_SKEW | 76 | 42 | .868 | .865 | .859 | -0.5% | [-7.9, +6.8] | -0.6% | 1.0 |
| rush yds | Y_BUCK-3 | 66 | 40 | .864 | .869 | .846 | -1.4% | [-10.8, +6.2] | -1.5% | 1.0 |
Calibration of the arm on rungs with p>=.80 (hit - p): LIVE -4.2 [-9.5,+0.9] (n277); REC_NB -5.4 [-11.3,0.0] (n329); rec yds Y_BUCK -6.4 [-14.2,+0.8] (n338), Y_BUCK-3 -3.9 [-12.8,+4.1] (n260); rush Y_BUCK 0.0 [-7.3,+6.7] (n138). Brier / log loss vs the ask on rungs with ask>=.80: no arm is better than the ask (all CIs include 0; LIVE and Y_POOL/rush POOL are nominally worse, rush Y_POOL dBrier +.011 [+.0004,+.021]).
**Market-level fact (post hoc, descriptive):** simply buying every Kalshi NFL rung with ask>=.825 lost money in this sample: receptions n356 hit .832 vs ask .883, R **-5.8% [-10.9,-1.2]**; rec yds n319 -0.9%; rush n129 -3.3%; pooled n783 hit .847 vs ask .869, R -3.0% [-6.7,+0.4]. Counting scratches as losses: pooled -5.3% [-9.3,-1.5], n805. Reception favorites at .825+ are the weak spot; this is not an artifact of any arm.

## 6. VERDICT
**Which NFL families are fit for ~80% floors before Sunday Dec 6?**
Applying the PREREG rule (FIT = >=40 games, gap >= -1.5 pp, CI lower >= -4 pp, no n>=40 distance cell below -6 pp; UNFIT = gap < -2 pp with CI upper < 0, or < -4 pp):
- **Receptions, pooled book-anchored NB (REC_NB): UNFIT** (-3.3 [-6.9,-0.1]; and main >=6.5 cell -8.3 pp). Haircut if forced: >=4 pp (after a 4 pp cut the matched legs hit +1.0 pp above p; after 3 pp -0.1).
- **Receptions, live floor_cal k<=3 (LIVE): INCONCLUSIVE, not FIT** (-1.1 [-4.1,+1.8], lower bound misses -4 by 0.06 pp). On the real Kalshi rungs it is -4.2 [-9.5,+0.9] and the pass-filter legs lose 7.2% per contract. Recommended haircut: **4-5 pp** (4 pp: legs with p-4 >= .80 hit +2.5 pp above [−0.1,+5.0], n605) and re-check inactives immediately before entry (scratches cost another ~3.6 pp if Kalshi books them as losses). That means require live Model % >= ~.84-.85 to treat a reception leg as an 80% leg.
- **Receiving yards: NOT FIT.** The Scout arm Y_BUCK-3 is -0.6 [-5.0,+3.5] pooled (lower bound fails -4), fails Scout's own #192 test (main-line bucket 45-60 -5.2, 60-80 +8.5), and floors 15-20 yds below main are -7.8 [-15.0,-0.9]. Only the post hoc cut ">=25 yds below main" looks calibrated (+0.9 [-4.1,+5.3], n680) with the 3 pp subtraction; treat as a hypothesis, 3 pp haircut, no promotion.
- **Rushing yards: INCONCLUSIVE at best.** Y_BUCK-3 -0.3 [-4.4,+3.4]; floors <=10 yds below main -16 pp (do not use); >=25 yds below +0.8 [-3.5,+4.9] (post hoc). n of rungs passing the filter is 66-80, CI ±8-10 pp per contract. No 80+ main-line floors.
- Passing Scout's #191 kill rule (receptions miss >2 pp with CI excluding 0, n>=100 games): **not evaluable (57 games)**; the pooled-NB arm would trip it on direction and CI (-3.3 [-6.9,-0.1]) but not on n.

**Does any arm beat the ask? No.** No F2 cell is positive after Holm (best: rec yds Y_SKEW +1.4% [-5.3,+7.1], p_one .32, unadjusted). Receptions arms lose 7% per contract with CIs excluding 0. The only arms with point ROI >0 are indistinguishable from noise and sit on ~160 legs.
If n is the question: 57 games (anchors) / 72 (rungs) is below the 100-game bar; family-level CI half-widths are ±4 pp for synthetic p>=.80 gaps and ±6-8 pp per contract for rung returns. This is a 5-week window (about weeks 8-12 of 2026); it cannot confirm a 1-2 pp effect.

**Confidence:** moderate (about 65%) that receptions need a >=3-4 pp haircut and that no arm has an edge over the ask; moderate-low (about 40%) that Y_BUCK-3 for yardage floors >=25 yds below main is calibrated within 2 pp (post hoc, thin); low (about 25%) on rushing. Confidence in "no arm beats the ask" is high-moderate (about 80%) because even the optimistic cells are ~0 and the receptions cells are significantly negative.

**Takeaway for Sunday NFL legs:** don't count any NFL leg as a clean 80% leg; if a reception floor (1-3 catches) is used anyway, require live Model % of about .85+ and a fresh inactives check, skip yardage floors within about 20 yards of the main line, and do not expect to beat the Kalshi ask on any of these.

## 7. Deviations from PREREG (all outcome-blind except where stated), fully disclosed
- D1: rush-yds quotes with line > 132 (train max 115.5) dropped as mislabelled (Bovada QB passing yards in the rush market). Also receptions > 9.8, rec yds > 125 (none dropped).
- D2: several two-sided lines at the same fetch -> keep the one with no-vig p closest to .5 (ties lower line).
- D3 (added AFTER seeing 2026 rung vs book disagreements, before looking at arm-vs-outcome conclusions): if Pinnacle and Bovada lines differ by > max(10, 35% of the smaller) drop the Bovada quote (46 rec-yds cases: Bovada RB rushing yards filed as receiving yards). results_preD3.json has the pre-D3 scoring: same ordering, rec yds Y_BUCK-3 -1.2 vs -0.6 post, Y_BUCK -3.4 vs -2.4.
- D4: rung "primary" initially mixed scratch-as-zero rows; fixed to box-score rows only before the final scoring (S-DNP carries them).
- Post hoc, not in Holm: distance-pooled cuts, haircut grid, main-line-over drift, ASK_ONLY market-level returns, LIVE@anch (extras*.py).
- Y_SKEW uses lognormal (chosen on 2025 log loss as pre-specified). F1 LIVE and REC_NB legs are not the same leg sets (LIVE only k in 1..3; matched k<=3 REC_NB is -3.1 [-6.7,+0.1]).
