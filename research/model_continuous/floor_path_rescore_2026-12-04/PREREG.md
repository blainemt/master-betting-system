# PREREG: rescore the LIVE floor path on the Exp 182 alt-line holdout (written Fri Dec 4 2026, before any scoring)
Paper only. Read-only on live code/data. No promotion, no live-code change. Commit before scoring.
Requested by Strategy Lab Exp 182 (a66d52dec, spec SHA 95efe051...) via Grok Bot / Blaine's standing research loop.

## 0. What "the live floor path" is (read from code, not from results)
scripts/daily_plan.py list_a computes the Kalshi floor "Model %" (p_live) as:
 1. mu = models.nba.feats(prior games of the player, running prior league rates)[stat]  (emin of last 10 x per-minute rate over last 25, shrunk to league with K_MIN=150 min). Prior-only.
 2. p_floor = engine.floor_cal.probability('nba','points',k,mu): if k in {10,15,20}: NB sf(k-.5, mu, r) with shipped r=6 (floor_cal_v1.json; posthoc_live=False for 10/15/20 so NO Platt); otherwise (k not in floors) p_floor = nb_sf(k-.5, mu, r=models/nba_coefficients.json r) which is r=2 for points.
 3. book_nb = engine.book_floor.book_floor_prob(main_line, de-vigged P(over main), k, 'points','nba') with NB size 8 (points), 12 reb, 12 ast, 5 3PM.
 4. p_live = 0.5*p_floor + 0.5*book_nb  (book_floor.blended, live since slate 2026-10-30).
Method names in this round: LIVE = step 4; FC = step 2 alone; BK = step 3 alone.
Stats: reb/ast/3PM use the same code with their own r (floor_cal: reb 4 [floors 2,4,6], ast 20 [2,4], 3PM 4 [1,2]; coef r reb 4, ast 2, 3PM 4; book size 12/12/5).

## 1. Leg set (must reproduce Exp 182 exactly)
Reuse Exp 182's construction (exp182_partB_alt_holdout.py): data/nba_factors/contracts.pkl, markets points/rebounds/assists/threes, half-line mains, holdout 2025-07-01..2026-04-12, alts d=2..8 below main (alt line >= .5), anchor = market_p (cross-book mean de-vig). kalshi_alt dispersion fit on dates <= 2025-06-30 per KA.bucket. Their set S182 = alts with kalshi_alt p >= .80 (points). Expected: n=21,092 legs, 432 games, 403 players, hit .8699, mean p .8922. Any mismatch is reported in REPORT.md, not hidden. The full universe U = all alt legs (any p).
Threshold/outcome: Kalshi k = alt_line + .5; y = actual >= k.

## 2. Pre-game info only / look-ahead control
- mu from models.nba.walk-equivalent over player_features.pkl rows (min>0, dnp==0) using games with date strictly before the leg's date; league rates are running prior-only (previous dates).
- Anchor (market_p) is the pregame cross-book de-vig used by Exp 182 (same as their anchor; deviates from live Pinnacle-first/median devig; cannot be fixed offline).
- LEAKAGE CAVEAT stated up front: the SHIPPED constants were chosen using data that overlaps the 2025-26 holdout (floor_cal r 8->6 was chosen on folds 2025-12..2026-04; nba_coefficients r=2 was fit on dates < 2026-01-01 which includes Oct-Dec 2025; book size 8 documented as "2023-25 fit"). So the shipped-constant replica (LIVE_shipped) is the FAITHFUL replica but is mildly favoured; a CLEAN replica (LIVE_clean) refits all three dispersions using only dates <= 2025-06-30: floor r by engine.floor_cal.fit_r (GRID) on walk rows (mu, actual points) for dnp==0 games with >=3 prior; coefficient r by models.nba.train() grid {2,4,8,15,30,60,1000} on pseudo lines (every 3rd row) for k not in floors; book size by one pooled KA.fit_dispersion over all pre-2025-07 points main rows. Both are scored; LIVE_shipped is primary for the decision rule; LIVE_clean is the leakage sensitivity.
- Not replicated (cannot be offline): injury/minutes/spread flags, quote-age flags, stack eligibility, Pinnacle-first anchor, real Kalshi ask. Live mu depends on the box-score history present in data/raw/nba_box at run time; here history is player_features.pkl (2023-24..2026-10-20).
- Legs where no mu exists (<3 prior games) are dropped from LIVE/FC (counted and reported); kalshi_alt still scores them. All paired comparisons use legs where all compared methods exist.

## 3. Methods scored (same legs)
LIVE_shipped, LIVE_clean, FC_shipped, BK_shipped, KA_raw (kalshi_alt), KA_cut (KA_raw -.02, -.03 for high-CV; cuts exactly as Exp 182, clipped to [1e-6,1-1e-6]). Anchor: contracts.pkl holds ONLY main lines, so there is NO market price for alt legs; the "anchor" comparison is therefore (a) hit vs market_p on the main lines of the same player-games (descriptive anchor calibration) and (b) item 4 below with real Kalshi asks. This is a limitation, stated in REPORT.

## 4. Cells, bins, CVs
Family PRIMARY = NBA points. SECONDARY (descriptive+confirmatory count in Holm) = rebounds, assists, 3PM.
Bins: p_m >= .80 and p_m >= .90, where p_m is the method's own p (OWN selection, what the live path would actually pick). MATCHED view = S182 legs (selected by KA_raw p >= .80), each method scored on the same legs, sub-binned by KA_raw p (>= .80, >= .90) AND by own p. Reliability bins: .80-.85,.85-.90,.90-.95,.95+.
High-CV (two definitions, both reported): HI_T (primary; Scout #181/#163 tiers) = prior in-season points mean tier [14,18),[18,22),[22,26),[26,99) with cv=prior sd/prior mean (>=8 prior games same season), high iff cv >= the tier's upper-tercile cut from data/exp181_fixed_params.json (fixed from 2023-25; research/strategy_lab/exp181_fixed_params.json); players outside the tiers are not high. HI_G = Exp 182's global top tercile cut (cut from 2023-25 fit rows). KA_cut uses HI_G (as Exp 182 did, to keep it comparable).
Gap = mean p - hit (pp); positive = overconfident.

## 5. Statistics
Game-clustered bootstrap (cluster = gid), B=2000, seed 20261203, one RNG stream consumed in the fixed order written in the script; player-clustered (pid) CI with the same B and seed. Paired differences (log loss, Brier) game-clustered on identical legs. Fee-free (no trading return here; this is calibration). Holm adjustment within this round across the CONFIRMATORY family: for LIVE_shipped: own-selection points cells {>=.80, >=.90, HI_T>=.80, HI_T>=.90}, matched points cells {>=.80,>=.90}, and secondary own >=.80 for reb/ast/3PM = 9 tests; two-sided bootstrap p for H0 gap=0. All other numbers are descriptive.

## 6. DECISION RULE (fixed now)
Applied to LIVE_shipped, points, OWN selection p>=.80, all legs, game-clustered 95% CI of the gap:
- OVERCONFIDENT -> gap > 1.5pp AND CI lower bound > 0: recommend a points-floor haircut/dispersion fix as a CANDIDATE for a forward test (not promoted; no live change).
- ABSORBED -> gap <= 0.7pp (point estimate): the live path already absorbs the Exp 182 problem; the issue is only in kalshi_alt.py. (If CI upper bound > 1.5pp it is reported as "absorbed, weakly").
- Anything else (0.7 < gap <= 1.5, or > 1.5 with CI containing 0) = INDETERMINATE; say so.
The matched-view verdict and LIVE_clean verdict are reported with the same rule; if they disagree with the primary, REPORT says so and the primary stands only as labelled. Also reported: the same rule at p>=.90 and HI_T (descriptive).

## 7. Item 4 (descriptive only, IDEA-235)
graded_complete receipts' legs since Nov 28 2026 (data/real_kalshi_combos.jsonl final-regrade rows + exp180_leg_results.json leg outcomes + cal_use/ask from receipts as in exp177): per family and band (<.85,.85-.90,.90+ by ask), hit minus cal_cap, hit minus raw cal_use, hit minus ask, n, date-clustered and game-clustered CI. Legs counted once. Whatever dates actually exist are stated (3 nights => TOO SHORT).

## 8. Reporting
REPORT.md leads with counterarguments; confidence labelled high/moderate/low/unknown; script and results JSON committed. Look ledger: this is look 1 of this specific live-path rescore; no variants are added after seeing results; clean-replica and matched views are pre-declared here.
