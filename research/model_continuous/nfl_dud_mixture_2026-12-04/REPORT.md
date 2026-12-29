# REPORT: IDEA-254 / MR-32 — Scout #196 dud-game mixture ported to NFL receptions, receiving yards, rushing yards — Fri Dec 4 2026
Paper only; nothing live touched; nothing pushed; stored data only (ODDS_API_KEY not used; Codex CLI not needed). PREREG 1481aab9f (before any fit or score). Frozen fits + S-DNP build 817923b7d (before any 2025/2026 mixture scoring). This report + score/results: see the commit list at the end.
Files: PREREG.md, nlib.py, fit.py → fit_params.json (+fit_log.txt), build_dnp2025.py → dnp2025.pkl, score.py → results.json, show.py/show2.py → results_table.txt / results_table2.txt.

## Verdict
**FAIL under the pre-registered rule: no market passes. The mixture is not shown to beat a flat -2 pp cut. Nothing to promote, not even to the lab.**
- Clause (i), log loss MIX vs FLAT2 with CI upper bound < 0: fails in all 3 markets (all CIs straddle 0; pooled across markets -1.2e-4 [-12.6, +10.7]).
- Clause (ii), |gap| <= 1 pp: receptions fails (-1.19), rec yds passes (+0.33), rush fails (-1.40; MIXD -0.79 would pass).
- Holm (15 tests): nothing below .16.
- MIX and MIXD give the same verdict. The only comparison that is not a tie is MIX vs plain NB, which nobody ships (rec yds -68e-4 [-132,-15]).
**Confidence:** moderate-high (~80%) that the mixture has no log-loss edge over flat -2 pp for receptions and rushing; moderate (~60%) for receiving yards, where the mixture is the best-behaved arm but the edge over a flat refit is not significant (see below). 195 games gives CI half-widths of about ±12e-4 log loss and ±1.5 pp per cell, so a small real edge could hide inside them.
**One-line takeaway:** for NFL floors a "dud game" term does about what a flat 2-point cut does (it tied it in all three markets), so there is no reason to swap the flat cut for it.

## Counterarguments first (against FAIL, then against PASS)
1. Against FAIL: the test has little power. Paired log-loss CIs are about ±12-30e-4, so a 5e-4 true gain would not show. The verdict is "not demonstrated", not "proven equal". The rule was set before scoring (§5 PREREG) and I applied it unchanged.
2. Against FAIL (receiving yards): MIX is within 1 pp (+0.33), has the best gap of the non-flat arms, and beats the fairer flat comparator (plain minus its own 2023-24 refit, PLAIN_D) by -33e-4 [-75, +4], p=.09 on 2025; on the 2026 holdout it is -41e-4 [-108, +6] vs FLAT2. Direction is consistent on both samples, but neither CI excludes 0.
3. Against PASS: the mixture re-solves mu to the main line, so it cannot change the level. Where the 2025 gap is mostly level drift (main-over -1.8 to -2.2 pp, MR-29), flat -2 does the same job. The receptions result shows this: the mixture is almost unidentified (NLL gain 0.00008 per row) and leaves the plain gap (-1.19 vs plain -1.45), while flat -2 overshoots to +0.90.
4. Against PASS (identification): with r frozen, (d,c) absorb dispersion misfit. Receptions TE d=.63, c=.68 (2023-24) is a dispersion fix, not a dud term; rush QB d=.99, c=.12 is a relabelled "boom" component (1% chance of a ~8x game), not a dud. Per-season receptions d is unstable (.017 / .99 / .004 for 2023/24/25). Only receiving yards has a stable dud term: d .037 / .038 / .055, c = 0 (3.7% chance of a zero-yard game beyond the NB's own zeros), NLL gain 0.031 per row, WR/TE/RB all c=0. Rushing RB d .007-.011, c .02-.06, gain .006.
5. Against PASS: part of what a zero component absorbs is early exits/injury in played games. No snap counts are stored, so I cannot split it (unlike NBA minutes).
6. 2025 is not a clean sample for r (MR-29 chose the bucket form with 2025 seen). Only (d,c) and the delta were fit without 2025. 2026 is clean but 57 games.
7. Scratches (the PREREG's explicit sensitivity). Primary is played-only; S-DNP adds 390 scratched quoted players (126 games, 7% of quoted keys) as losses. Under S-DNP every arm is 4-7 pp overconfident and no market passes clause (ii). The mixture beats FLAT2 only for rec yds (-36e-4 [-52, -21]) and loses to it for receptions (+157e-4) and rush (+79e-4). That rec yds win is the zero component acting as scratch/injury protection (the gap is still -5.0). Nothing here validates the mixture as a scratch fix.

## Reproduction checks
PLAIN arm matches MR-29's frozen gate exactly: receptions n=3081 gap -1.45; rec yds bucketed n=3918 gap -2.12; rush bucketed n=2197 gap -2.01 (same as `fits.json` gate). mu solver agrees with MR-29 `mu_nb` to 4e-13. No 2025 anchors were dropped for the mixture (0 invalid solves).
(Note: pooled-r plain rush has gap +0.4 on n=1,624 in the gate; the task specified bucketed r, which is what PLAIN uses.)

## Main table: 2025 OOS, played-only, own p>=.80 legs, hit minus p (pp, game-clustered 95% CI), log loss on the common union set C
| market | arm | own legs | mean p | hit | gap pp [95% CI] | LL (C) | Brier (C) |
|---|---|---|---|---|---|---|---|
| receptions (195 games, C n=3,081) | PLAIN | 3081 | .907 | .892 | -1.45 [-2.64, -0.29] | .3195 | .09222 |
| | FLAT2 | 2860 | .894 | .903 | +0.90 [-0.25, +1.97] | .3197 | .09204 |
| | MIX | 3041 | .905 | .893 | -1.19 [-2.37, -0.05] | .3193 | .09216 |
| | MIXD | 3041 | .905 | .893 | -1.18 [-2.36, -0.04] | .3192 | .09216 |
| rec yds (195 games, C n=3,918) | PLAIN | 3918 | .891 | .870 | -2.12 [-3.67, -0.75] | .3840 | .11169 |
| | FLAT2 | 3407 | .883 | .880 | -0.35 [-1.88, +1.04] | .3775 | .11124 |
| | MIX (=MIXD, delta 0) | 3419 | .876 | .879 | +0.33 [-1.21, +1.74] | .3771 | .11121 |
| | PLAIN_D | 3766 | .889 | .872 | -1.63 [-3.17, -0.30] | .3804 | .11146 |
| rush yds (194 games, C n=2,197) | PLAIN | 2197 | .895 | .875 | -2.01 [-3.90, -0.18] | .3593 | .10577 |
| | FLAT2 | 1958 | .886 | .885 | -0.09 [-1.95, +1.73] | .3569 | .10537 |
| | MIX | 2133 | .894 | .880 | -1.40 [-3.26, +0.41] | .3577 | .10559 |
| | MIXD | 2035 | .890 | .882 | -0.79 [-2.68, +1.09] | .3567 | .10540 |

Paired log-loss differences, 1e-4 per leg [95% CI], set C (negative = first arm better):
| market | MIX - FLAT2 | MIXD - FLAT2 | MIX - PLAIN | MIX - PLAIN_D |
|---|---|---|---|---|
| receptions | -4.5 [-29.7, +24.6] | -4.5 [-29.7, +24.4] | -2.0 [-10.3, +5.7] | +1.6 [-6.0, +8.9] |
| rec yds | -3.9 [-19.4, +9.9] | -3.9 [-19.4, +9.9] | **-68.1 [-131.7, -14.8]** | -32.9 [-74.8, +4.2] |
| rush yds | +8.2 [-23.4, +43.6] | -1.8 [-15.2, +13.0] | **-15.5 [-32.2, -0.1]** | +7.7 [-9.9, +28.0] |
| pooled | -1.2 [-12.6, +10.7] | -3.6 [-12.5, +6.0] | -33.4 [-61.5, -9.2] | n/a |
(Brier and the U50 set give the same picture; see results_table.txt.) Holm over the 15 pre-registered tests: MIX-vs-PLAIN rec yds .165, everything else >= .60.

Fits (2023-24 train; full table in fit_params.json): receptions WR d=0, RB d=.017 c=.10, TE d=.63 c=.68 (a dispersion fit, see #4); rec yds WR d=.032, RB .068, TE .033, all c=0; rush RB d=.007 c=.03, QB d=.99 c=.12 (boom component); in-sample deltas: receptions .01 pp, rec yds 0 (MIX in-sample is +2.0 pp underconfident), rush .83 pp. v1 of the fit silently dropped unsolvable rows from the likelihood (found at the fit stage, before any scoring; v1 files are kept as `*_v1_dropped_rows_bug.*`); v2 returns a penalty instead.

## Where the gap sits (2025, own p>=.80; descriptive)
- Bands: rec yds PLAIN -3.0 / -3.6 / -2.6 in .85-.90 / .90-.95 / .95+; MIX -1.7 / +1.0 / -1.7 (n small at .95+). FLAT2 -2.0 / -0.8 / -1.3. Receptions MIX and PLAIN are alike (.80-.85 -3.5 vs -3.4). Rush MIX -1.9 / -2.4 / -0.4 / -0.7 (still short at .80-.90).
- Distance below main (rec yds): <=10 yds PLAIN -8.3, FLAT2 -6.9, MIX -6.3 [-11.8,-1.3] (n=202); 15-20 yds MIX -2.5 [-5.7,+0.5]; >=25 MIX +1.4. Rush: <=10 MIX +0.4 [-6.7,+6.6] (n=109), thin. The "near the main line" weakness MR-29 found is only partly cured by the mixture on rec yds (<=10 yds still -6 pp).
- Position: rec yds MIX WR -0.9, TE +2.4 [+0.1,+4.7], RB +1.9; receptions MIX WR -1.9 [-3.6,-0.3] (same as plain: WR d=0), RB -1.4, TE +0.6; rush RB -1.8, QB +0.5.

## Scratch handling (explicit)
Primary: played-only. S-DNP (2025): 390 extra anchors (186 rec yds / 170 receptions / 34 rush) from odds_hist.db rebuilt as MR-29 does, outcome 0 (every floor loses). Gap under S-DNP (MIX): receptions -6.25, rec yds -5.02, rush -4.74 (FLAT2 -4.20 / -5.70 / -3.38). No arm is within 1 pp in any market; verdict stays FAIL; table in results_table.txt. 2026 uses MR-29's `dnp0` rows the same way (S-DNP gaps -5.7 / -4.2 / -2.4 for MIX).

## V-254a: favorite-team legs (2025, one look, descriptive)
Favorite = shorter close moneyline (nflverse), spread if ML missing; 0 pick-ems. Favorites and dogs look alike for every arm, so no favorite-specific tail problem is visible in the NB shape on 2025: receptions favs PLAIN -1.32, MIX -1.00, FLAT2 +1.38; dogs -1.58 / -1.38 / +0.42. Rec yds favs MIX +0.50, dogs +0.16 (FLAT2 -0.20 / -0.51). Rush favs PLAIN -3.0, MIX -2.5, MIXD -1.9, FLAT2 -1.0; dogs -1.0 / -0.3 / +0.3 / +0.8. A favorites-only refit (MIX_FAV) is no better than MIX (log loss vs FLAT2: receptions -9 [-46,+31], rec yds -3 [-20,+12], rush +28 [-17,+79], all e-4). Favorite-team rush legs are the weakest cell (about -2.5 pp for MIX), but the dog/fav gap is inside noise (CI ±2.7 pp). So Ideas Bot's 2026 "favorites are worse" pattern (-22.8 vs -9.1 on the served path) is not reproduced as a calibration-shape problem on book-anchored NB probabilities; it points to the served-p pipeline.

## 2026 holdout (DESCRIPTIVE, TOO SHORT: 57 games with anchors, 72 with Kalshi rungs; frozen 2023-25 fits; no verdict drawn)
Synthetic floors, own p>=.80, primary (gap pp [CI]): receptions PLAIN -3.26 [-6.86,-0.07], FLAT2 -0.94 [-4.61,+2.37], MIX -2.76 [-6.25,+0.39], MIXD -2.38; rec yds PLAIN -2.43, FLAT2 -1.15, MIX -0.45 [-4.88,+3.46]; rush PLAIN -2.24, FLAT2 -1.45, MIX -1.96, MIXD -1.77. Log loss MIX-FLAT2 (1e-4): receptions +38 [-30,+115], rec yds -41 [-108,+6], rush +28 [-33,+95]. Same ordering as 2025: mixture ties flat except for a nominal rec-yds lead. Favorite and dog gaps are similar (receptions fav -2.6 / dog -3.0 for MIX).
Kalshi rung after-fee returns, y - ask - .07·ask·(1-ask), selection min(p, ask) >= .80 and ask >= .825, per contract (95% CI), primary:
| market | PLAIN | FLAT2 | MIX | MIXD | ask only |
|---|---|---|---|---|---|
| receptions (n 261 / 255 / 261 / 260; ask-only 261) | -6.68% [-11.95,-1.40] | -6.42% [-11.91,-0.97] | -6.68% [-11.95,-1.40] | -6.38% [-11.66,-1.11] | -6.68% |
| rec yds (n 207 / 196 / 197 / 197; ask-only 235) | -0.50% [-6.15,+4.47] | +0.17% [-5.54,+4.95] | +0.24% [-5.43,+5.00] | +0.24% | -1.18% [-6.46,+3.52] |
| rush yds (n 77 / 71 / 77 / 76; ask-only 92) | -1.66% [-9.19,+5.50] | -0.30% [-6.90,+6.15] | -1.66% | -0.56% | -3.39% [-10.57,+3.49] |
Every arm selects nearly the same Kalshi rungs (the ask filter dominates), so none moves returns by more than ~1.5 pp and all differences are inside ±6 pp. Receptions rungs lose about 6.5% after fees under every arm, including ask-only: no probability model fixes that market. Scratches as losses: receptions -7.3 to -7.6%, rec yds -1.5 to -2.1%, rush unchanged (n small). (MR-29 had 268 receptions pass legs; mine are 261 because I drop asks >= .995 and rows the mixture cannot solve; returns differ by 0.3 pp.)

## Deviations from PREREG / notes
- D1 (fit stage, outcome-blind): v1 likelihood dropped rows the mixture could not hit (p > 1-d at c~0), producing spurious gains > 1 nat per row. Replaced with an infeasibility penalty and refit; v1 files committed for transparency. No scoring had happened.
- D2: set C and the PREREG gap tables are as specified; U50 is secondary. The rung join keeps anchors with a solvable mixture (none lost in 2025; a few 2026 rungs lost).
- D3: S-DNP 2025 rebuild is approximate (95% line agreement with the pkl on overlapping keys; ties broken toward p nearest .5; 113 of 503 unmatched quoted keys had no game-team name match and were dropped).
- Look ledger: look 1 of the mixture on 2025 and on 2026; V-254a is one look; no variants added after scoring.
- Not changed: models/, scripts/, the live builder, daily_plan, NFL_FLOOR_HAIRCUT. Nothing pushed.

## Practical read for Sunday (no live change)
The flat -2 pp (receptions only, live) is not beaten by a mixture, and neither fixes NFL: on 2026 receptions both still leave -1 to -3 pp on book-anchored p and Kalshi rungs lose ~6.5% under any arm. Keep the existing guidance: treat NFL legs as uncalibrated, skip yardage floors within about 20 yards of the main line (the mixture does not cure that cell either), and recheck inactives before entry.
