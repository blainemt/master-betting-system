# REPORT: out-of-sample test of Scout #196 (NBA dud-game mixture) — Fri Dec 4 2026
Paper/lab only; nothing live touched; no pushes; stored data only (ODDS_API_KEY deactivated). Commits: PREREG e32c8eece, frozen fit + score.py a7e3fafeb (both before holdout scoring), then this report. Holdout = 2026-27 Pinnacle latest pre-tip anchors, 256 games (Oct 21 - Dec 3 PT), 3,075 player anchors (1,856 role / 1,219 star), 30,857 synthetic-alt legs in universe U under treatment (b).

## Verdict
**INDETERMINATE under the primary rule (treatment b, void on scratches). Not promoted; kalshi_alt.py unchanged (step 4 skipped).** The mixture has the best Brier on U, but by 0.26e-4 over the #187 Platt (CI -1.65e-4..+1.13e-4, a tie), the role gap is -1.35 pp (needs within 1 pp; kill line is -1.5), and the star gap is +0.85 pp (inside 1 pp). Under the sensitivity treatment (a) the kill rule triggers (role -2.36 pp on 256 games) and the Platt has the best Brier. Confidence: moderate-high that the mixture does not beat Platt; moderate that it is not a free role-player fix; low-moderate on any Kalshi-price conclusion (see below).

## Counterarguments first (against promoting AND against killing)
1. Against promotion: the "gain" is almost all against plain NB (Holm p=.0035), which nobody ships. Against the shipped alternative (Platt) it is a tie on Brier and log loss (dLL -3.0e-4, CI -9.4e-4..+2.9e-4). Platt actually has the closer role gap (-0.74 [-1.84,+0.30]) but over-corrects stars (+1.49 [+0.04,+2.83], outside Scout's own 1 pp band, so Platt would also fail the rule).
2. Against promotion: the role gap is not fixed where the money is. Mixture role gap by band (b): .80-.90 -2.34, .90-.95 -1.55, .95+ -0.20. The mixture removes the extreme-tail overconfidence (dud mass matters when p>.95) but leaves the .80-.95 legs about 1.5-2.3 pp overconfident. Our floor is .80, so those bands are the live ones.
3. Against promotion (post hoc, descriptive): the residual sits in main 10-15 (mixture -1.85 [-3.21,-0.56], n=7,087, 255 games). For main<10 the mixture gap is -0.07 [-1.76,+1.52] (n=2,771, 237 games) vs plain -2.32 and Platt +0.72. So the zero-mass term does what Scout said for true role players (<10) and not for 10-15.
4. Against killing: the role gap point estimate -1.35 pp has CI [-2.46,-0.27]; the kill line (-1.5) is inside the CI. Holm p for role gap is .069 (not significant after adjustment). 256 games is more than the 150-game bar, so this is a real read, but the rule's own outcome is INDETERMINATE.
5. Against killing / treatment dependence: under (a) (scratches counted as losses) the rule says KILL, but (a) is not a fair test of a term trained on played games only; Platt also has role -1.76 there.
6. Anchor mismatch: training anchors are 13-book consensus near close; the holdout anchor is Pinnacle alone at the latest stored slot (T-60m/T-15m/T-3m mix; 134 anchors at T-6h). The Platt was fit on the consensus anchor too, so this hits both arms, but a mixture constant fit on consensus could behave differently on a single-book anchor. Not testable with stored data.
7. Holdout only has 11-12 players per game (Pinnacle coverage), ~60% role, and Oct-Dec only (Scout #183 saw Dec-Jan role overconfidence larger). Legs inside a game are correlated; CIs are game-clustered (B=2000, seed 20261203).

## Code check
fit.py reproduces Scout #196 exactly on its own construction (fit 2023-24, test 2025): role d=.024 c=0, star d=.012 c=.215; Brier plain .14489 / mixture .14322; role gap -.0278 -> -.0077; star -.0031 -> +.0044. So the holdout result is not a code discrepancy.

## Frozen fit (2023-25, half-lines, 13,530 role / 6,257 star player-games), fit_params.json
role d=0.0241 c=0 (NLL 3.04408 vs plain 3.06670); star d=0.0126 c=0.207 (3.44392 vs 3.45365). Per-season role d: .0253/.0226/.0246 (stable); star d .0144/.0081/.0132, c .25/.13/.19 (noisy). Scout's 2023-24 constants are within noise of these; MIX_SCOUT scores identically to MIX (Brier .14539 both).

## Main table (treatment b, void; U = 30,857 legs; own-selection p>=.80; hit-p in pp, game-clustered 95% CI)
| Arm | Brier (U) | LogLoss (U) | Role gap (n) | Star gap (n) |
|---|---|---|---|---|
| PLAIN NB | .14573 | .45297 | -3.41 [-4.55,-2.32] (10,237) | +0.09 [-1.37,+1.46] (7,199) |
| PLATT #187 | .14542 | .44940 | -0.74 [-1.84,+0.30] (9,286) | +1.49 [+0.04,+2.83] (6,703) |
| MIX refit | **.14539** | .44910 | -1.35 [-2.46,-0.27] (9,858) | +0.85 [-0.61,+2.23] (7,006) |
| MIX scout consts | .14539 | .44909 | -1.36 [-2.47,-0.28] | +0.82 [-0.63,+2.20] |
| LIVE (main<10 only) | main<10 common legs: .15753 vs plain .15585, platt .15565, mix .15536 (n=5,376) | .4819 vs .4755/.4732/.4723 | -3.14 [-5.14,-1.32] (2,943 legs, 237 games) | n/a |
Paired differences (Brier, 1e-4): MIX-PLATT -0.26 [-1.65,+1.13] p=.70; MIX-PLAIN -3.43 [-5.32,-1.61] p=.0005; PLATT-PLAIN -3.17 [-6.19,-0.19]. Holm (7-test family F1): MIX-PLAIN .0035; role gap MIX .069; star gap PLATT .20; everything else >.6.
Decision: MIX best Brier (yes, by a hair), role within 1 pp (no: -1.35), star within 1 pp (yes) => not PROMOTE; role < -1.5 (no) => not KILL => INDETERMINATE. LIVE: reconstructed approximately (history = player_features to Oct 20 + the 256 holdout boxes; games outside that set are missing); it is the worst arm on main<10 (it matches the earlier finding that the live floor path is overconfident for role players).
Reliability (b), role: PLAIN -4.33/-3.77/-2.66, PLATT -0.67/-0.11/-1.24, MIX -2.34/-1.55/-0.20 for bands .80-.90/.90-.95/.95+. Star: PLATT +2.11 [+0.16,+4.00] in .80-.90, MIX +1.05, PLAIN +0.47.

## Confound check (prespecified): scratches / zero minutes
- Training sample is already minutes>0: all 19,787 training rows match a played box row (min>0, dnp=0); scratches are voided upstream. So "d refit on minutes>0 only" = the same fit (role d=.0241). The zero-point games in training have median 14 minutes; 4.88% of role player-games are 0-point games, split as 0.27pp of games with <5 min, 2.25pp with 5-15 min, 2.37pp with >=15 min (fit_log.txt). So the mass is mostly played-minutes zero-point games, not scratches.
- Outcome-conditioned diagnostic (not a decision input): refit on min>=10 games only: role d=.0169 (-30%), star d=.0109 (-14%). About 70% of d survives excluding short-minute games.
- Holdout: DNP/0-minute share of listed anchors is 1.02% role, 1.07% star (32 DNP of 3,075); 95 anchors (3.1%) had no matched box row and are excluded in both treatments.
- Scoring twice (MIX vs PLAIN Brier gain): (a) all listed -5.46e-4 [-7.38,-3.46]; (b) void -3.43e-4 [-5.32,-1.61]. The gain survives in (b) (63% retained, CI excludes 0), so it is not vanishing: about 37% of the (a) gain over plain is scratch-loss absorption, about 63% is a real played-game tail. MIX vs PLATT: +0.48e-4 [-0.89,+1.83] in (a) (Platt marginally better) and -0.26e-4 [-1.65,+1.13] in (b): a tie either way, so there is no gain over Platt to lose or keep.
- So: the dud mass is NOT mainly a scratch-risk term. But it is also not additive to Platt.

## Kalshi rungs (exploratory; fee-adjusted y - ask - 0.07*ask*(1-ask)); legs min(p,ask)>=.80 and ask>=.825
Ladder matched to 2,801 of 3,075 anchors (snapshot within ±20 min of the anchor, before tip), 10,200 rung rows, 9,831 legs with outcomes (b), 241 games.
| Selection | (b) n / hit / ask / return [95% CI] | (a) n / return [CI] |
|---|---|---|
| ask>=.825 only | 1,005 / .884 / .880 / -0.42% [-2.62,+1.66] | 1,016 / -1.39% [-3.47,+0.65] |
| PLAIN | 980 / .884 / .881 / -0.49% [-2.54,+1.68] | 990 / -1.40% |
| PLATT | 893 / .887 / .885 / -0.49% [-2.71,+1.63] | 902 / -1.39% |
| MIX | 949 / .885 / .883 / -0.47% [-2.64,+1.50] | 959 / -1.41% [-3.49,+0.70] |
| MIX scout | 950 / .885 / .883 / -0.46% | 960 / -1.40% |
| LIVE (main<10 only) | 87 / .874 / .857 / +0.77% [-5.94,+7.01] | 88 / -0.22% [-7.16,+6.24] |
Marginal sets: selected by PLAIN but not MIX 31 legs, -1.16% [-14.9,+11.3]; MIX but not PLATT 56 legs, -0.16% [-8.5,+7.9]; MIX but not PLAIN 0. Read: the ask filter dominates (min(p,ask) with ask>=.825 leaves nearly the same legs under every arm), and none of the arms moves return by more than a few hundredths of a pp; CIs are about ±2 pp. Nothing here can distinguish the arms. Hit rate .884 vs mean ask .880: asks at >=.825 are roughly fair in this sample; after fees the return is -0.4% (b) to -1.4% (a), CI includes 0.
Main<10 rungs only (n small): ask-only 108 legs +1.52%; PLAIN 94 +1.66%; MIX 71 +1.59%; PLATT 31 +8.6% (n too small); LIVE 87 +0.77%.

## Secondary (exploratory, labelled): rebounds; threes not testable
Threes: no Pinnacle player_threes rows exist in line_snapshot, so no same-design anchor; dropped. Rebounds (one group, frozen d=.0134 c=.362; NLL gain only .0003): Brier plain .11265 vs mix .11264 (diff -1.4e-5 [-9.0e-5,+6.9e-5]); own p>=.80 gap plain -0.19 [-0.98,+0.59] pp (n=7,587), mix +0.29 [-0.50,+1.05] (n=7,504). Rebounds are already calibrated on NB; the mixture is a no-op there.

## Takeaway (plain English)
The "dud-game" fix is real for true role players (under 10 points: it takes the overconfidence from -2.3 pp to about 0), but it is no better than the simple recalibration we already have, still leaves players with 10-15 point lines ~1.9 pp too confident, and does nothing measurable to returns at Kalshi prices, so it is not adopted.

## Limitations
Holdout is Pinnacle-only, near-close (not the early-entry timing); Oct-Dec 2026 only; LIVE arm is an approximate reconstruction; scratch settlement on Kalshi is unconfirmed (treatment a assumes loss); 95 players unmatched to boxes excluded; Kalshi rung joins use the nearest snapshot within 20 min; one look at the holdout, no variants added after scoring (the main<10 vs 10-15 split is post hoc and labelled). Look ledger: look 1 of the mixture on 2026-27.

## Files
PREREG.md, build_data.py, fetch_snap.py, fit.py/fit_log.txt/fit_params.json (frozen before scoring), fit_reb.py, live_arm.py, score.py, score.log/results.txt/results.json, score_reb.py/results_reb.json, posthoc_split.py/results_posthoc_split.json, mixlib.py, boxlib.py.

Not committed (size/regenerable): ladder.pkl (140 MB), train_*.pkl, pin_rt_raw.pkl; rebuild with build_data.py / fetch_snap.py.
