# PREREG: IDEA-254 / MR-32 — dud-game NB mixture (Scout #196) ported to NFL receptions, receiving yards, rushing yards alt floors — written Fri Dec 4 2026 (America/Los_Angeles), before any 2025 or 2026 outcome is scored with any mixture arm
Paper only. No live code or builder change in any outcome. Commit this file BEFORE fitting or scoring. Stored data only (ODDS_API_KEY deactivated, not used). DBs: `data/odds_hist.db` opened `mode=ro` (only for the S-DNP build, §3); 2026 anchors/rungs are the MR-29 pickles (`nfl_alt_dispersion_2026-12-04/holdout_anchors.pkl`, `holdout_rungs.pkl`, themselves built read-only from snapshots.db); no daemon; nothing pushed. Commits use `git commit --only <paths>`.

## 0. What I know before writing (stated so it cannot be hindsight)
- MR-31 (NBA points): mixture tied the existing Platt on the 2026-27 holdout, role gap -1.35 pp (INDETERMINATE), REPORT 91ef93b37. Prior for a port is weak.
- MR-29 (NFL, REPORT in `nfl_alt_dispersion_2026-12-04`): 2025 gate reproduced Scout (pooled r receptions 17.0, bucketed r for yardage); main-line Over drift (book no-vig p minus hit) was 2025 receptions -2.2 pp, rec yds -1.8, rush -1.8; 2026 -3.4/-2.0/-1.3. I have NOT run any mixture arm on NFL and have not computed any mixture-vs-flat comparison on 2025 or 2026.
- Structural point (counterargument #1 below): the mixture re-solves mu to the main-line no-vig p, so it cannot move the main-line level. It reshapes the left tail only. A flat -2 pp captures a level drift. Where the 2025 gap is mostly a level drift (as MR-29 suggests), flat -2 should beat the mixture. My honest prior is PASS ≈ 15%.
- Look count: 2025 NFL data have been looked at by Scout #191/#192, MR-29 (gate) and the 2025 reproduction in MR-29. This is look 1 of mixture arms on 2025 and look 1 on 2026; 2025 is therefore NOT a clean untouched sample for r (MR-29's bucket edges and r form were chosen with 2025 seen). Only the (d,c) fit and the flat-refit constant are fitted without 2025.

## 1. Model
X ~ (1-d)·NB(mu, r) + d·NB(c·mu, r), 0<=d<1, 0<=c<=1 (logit-parameterised, same code family as MR-31 `mixlib.py`).
- r is FROZEN from MR-29 and not refit: receptions pooled r; rec yds and rush yds bucketed r by main-line bucket (EDGES 0/30/45/60/80/inf, same fill rule). For the 2025 test r comes from `fits.json['gate'][mk]['fit2324']` (fit 2023-24); for 2026, `fits.json['final'][mk]` (2023-25).
- mu re-solved per player-game so the mixture's P(X >= floor(line)+1) equals the main-line consensus no-vig over probability p (bisection, mu in [0.01, 600], discard if |err|>1e-3).
- (d,c) are fitted by maximum likelihood of the observed integer outcome, per market x position group, on 2023-24 (2025 test) or 2023-25 (2026 frozen refit). Nelder-Mead on logits, two starts ([-2.5,-0.7], [-3.5,-2.0]). A group with < 400 training player-games falls back to the market-wide all-position (d,c).
- Position groups (position from nflverse weekly rows keyed (player_id, game_id); FB mapped to RB): receptions and rec yds: WR, TE, RB, OTH (anything else -> market-wide fit); rush yds: QB, RB, OTH (WR/TE/other -> market-wide fit). 2026 anchors have no player id: position by normalised player name from the latest nfl_week row 2023-26; unmapped -> OTH.

## 2. Arms (all see only the main line and its no-vig p; all floors thr = floor(line)+1-off >= 1)
| id | definition |
|---|---|
| PLAIN | MR-29 frozen NB: receptions pooled r; yardage bucketed r ("Y_BUCK") |
| FLAT2 | PLAIN minus 0.02 (clip [0,1]) — the comparator that decides the pass rule |
| MIX | the mixture above, (d,c) per market x position |
| MIXD | MIX minus delta, delta per market = max(0, -(in-sample hit - p gap of MIX on the training seasons, own p>=.80 synthetic floors)). A flat constant refit on 2023-24 (2026: 2023-25). Never adds probability |
| PLAIN_D (secondary, descriptive only) | PLAIN minus the analogous in-sample delta for PLAIN: the fairer "flat refit" comparator |
Offsets: receptions off 1..4; yardage off 5,10,...,40.
Legs and sets: each arm's OWN leg set = legs with arm p>=.80 and arm p<.999 (gap tables). Paired loss set C ("union") = legs where every arm has a valid p, PLAIN and MIX p<.999, and at least one of PLAIN/FLAT2/MIX/MIXD has p>=.80. Secondary loss set U50 = valid legs with PLAIN and MIX p in [.5,.999). Log loss clips p to [1e-4, 1-1e-4]. Brier and log loss are reported per arm on C and U50; differences are paired per leg.

## 3. Data
- Train/test table: MR-29 `lib.load_train()` (quotes_nfl.pkl, modal lines, p = mean no-vig over, 0.02<p<0.98, actual notna). Fit seasons 2023-24, test season 2025 (195 games).
- Scratches. PRIMARY = played-only (the pkl contains only players with a box row; scratches were dropped upstream). SENSITIVITY S-DNP: rebuild from `odds_hist.db` the 2025 (event, market, player) keys that were quoted in the final pre-tip snapshot but absent from the pkl, keep those whose normalised name appears on a game-team 2025 box row in any week (a true "dnp" candidate; names with no 2025 team are dropped as name failures), build modal line and p exactly as MR-29 (per book latest pre-commence snapshot, modal line over books, ties -> line with no-vig p nearest .5, p = mean no-vig over at that line; 95% line agreement with the pkl on overlapping keys, checked), outcome = 0 (every leg thr>=1 is a loss). Those rows are never used in any fit. Same treatment for 2026 via the MR-29 `asrc=='dnp0'` rows.
- Favorite (V-254a): `data/raw/nfl_games.csv` (nflverse close lines): the team with the shorter moneyline is the favorite (both ML stored for 2023-25 and for 206/272 2026 games); if ML missing use spread_line (positive = home favored, checked: corr .47 with result). |spread|<1 and no ML decisive -> "pickem", excluded from fav/dog cells and listed. Player team from nflverse weekly (player_id, game_id) (2026: `team` in the anchor table).

## 4. Metrics, bootstrap, Holm
- hit minus p (gap) on own p>=.80 legs by: market; p band (.80-.85,.85-.90,.90-.95,.95+); distance below main (receptions off 1/2/3/4; yardage <=10, 15-20, >=25); position group. Each cell n legs, games, gap, 95% CI.
- Paired Brier and log-loss differences (MIX-FLAT2, MIXD-FLAT2, MIX-PLAIN, MIX-PLAIN_D) per market and pooled over markets, on C and U50.
- Game-clustered bootstrap, B=2000, seed 20261203, resampling gid clusters (ratio-of-sums statistics as in MR-29 `cluster_stat`). CI = 2.5/97.5 percentiles; two-sided p = 2·min(P(b<=0),P(b>=0)) floored at 1/2001.
- Holm family F (2025, played-only, primary): per market (3): [log-loss MIX-FLAT2], [log-loss MIXD-FLAT2], [log-loss MIX-PLAIN], [gap of MIX = 0], [gap of MIXD = 0] = 15 two-sided tests. Everything else (bands, distance, position, S-DNP, V-254a, 2026, rungs, U50) is descriptive and outside Holm.

## 5. Pass / fail rule (fixed now)
Per market m (2025, played-only, set C): MIX passes if (i) paired log-loss(MIX) - log-loss(FLAT2) has a 95% CI with upper bound < 0 AND (ii) |gap_MIX| <= 1.0 pp (point estimate on own p>=.80 legs).
- PASS (for lab promotion consideration only): all three markets pass AND Holm adjusts the three log-loss MIX-FLAT2 tests below .05.
- PARTIAL: >=1 market passes but not all (named; no promotion, lab flag only if the market is stated).
- FAIL: no market passes (the mixture is not better than a flat 2 pp cut), reported with which clause failed.
- The same rule is reported for MIXD as co-reading; the headline verdict uses MIX; if MIXD and MIX disagree, the verdict says so.
- Scratch sensitivity: S-DNP results are shown next to primary; a PASS that disappears under S-DNP is labelled "scratch-dependent" (not a fail by itself, but confidence is capped at moderate-low).
- No live change in any outcome. A PASS/PARTIAL would only authorise a lab-only flag, default OFF, in a later step; no wiring to daily_plan or the builder.

## 6. Variant V-254a (favorite-team legs; one look, descriptive, outside Holm)
Same frozen 2023-24 fits, scored on 2025 legs split into favorite-team / underdog-team / pickem. Extra arm MIX_FAV: (d,c) refit on favorite-team training rows only, per market (position pooled, <400 rows -> market-wide), scored on 2025 favorite legs. Report gap, log-loss MIX/MIX_FAV vs FLAT2 on favorite legs, same pass clauses (descriptive).

## 7. 2026 (descriptive, "TOO SHORT": ~57 games with anchors, 72 with Kalshi rungs; no verdict is drawn from it)
Frozen 2023-25 fits (r from fits.json['final'], (d,c) and deltas refit 2023-25), scored on MR-29 holdout anchors (Pinnacle/Bovada) in the same synthetic-floor design, primary (box row) and S-DNP; favorite/dog split. Kalshi rungs (holdout_rungs.pkl, joined to the anchor line/p by event, market, player): selection min(arm p, ask) >= .80 and ask >= .825; after-fee return R = y - ask - 0.07·ask·(1-ask), mean per contract with game-clustered CI, per arm plus ask-only baseline; scratches via S-DNP as sensitivity. Descriptive only, no Holm. Also hit minus ask.

## 8. Known threats (stated before scoring)
1. Level drift vs shape: the mixture cannot fix a main-line level drift; FLAT2 can. A flat -2 pp wins by construction when the drift is ~2 pp.
2. 2025 is not clean (see §0); a pass on 2025 is optimistic and 2026 cannot confirm it (57 games).
3. NFL yardage already has very fat zero mass in NB with r<1 (bucketed r 0.7-2.4); the mixture's zero component may be weakly identified with r fixed (d, c, r trade off). Group-level (d,c) from ~500-1,500 rows can be noisy; I report per-season (2023 vs 2024) d,c stability.
4. Zero-yard games include players who played a few snaps or left injured: legitimate in the played-only set, but a "dud" term can be an injury/early-exit term, not a calibration term. S-DNP and per-minutes diagnostics are unavailable for NFL (no snap counts stored), so this cannot be split.
5. Training consensus is up to 10 books near close; 2026 anchors are Pinnacle/Bovada (covariate shift). S-DNP rebuild is approximate (95% line agreement).
6. Positions: nflverse position is as recorded that week (e.g. WR listed as RB); 2026 position by name is looked up from latest row.
7. Same-game legs correlate; clusters are games.

## 9. Confidence rubric for the REPORT
high >= 85%, moderate-high ~75%, moderate ~65%, low-moderate ~45%; games < 100 never "high"; 2026-only claims capped at low-moderate.
