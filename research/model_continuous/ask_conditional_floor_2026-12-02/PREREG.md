# PREREG: is served model_p informative CONDITIONAL on the Kalshi ask? (Dec 2, 2026, 10:3x PM PT)

Model Researcher. Written and committed BEFORE any scoring on this question. Paper only, descriptive, exposed sample.
Question (standing order faa18a30b): "calibrated model p >= 0.80 per leg is enough even when the ask is lower (e.g. 0.75)".
Blindspots (9e365d99b) found the rule case (model >= .80 and ask < .80) hit 73.4% vs ask 74.9% vs model 83.3%.

## Status of the sample
`research/mass_search/data/k_legs.parquet`, Nov 6-27 Pacific dates (main) is CLOSED (72 looks under id `klegs_reliability_075_095_nov6_27`, plus
every other round on it). This is ONE pre-declared descriptive exposed look. It may only be used to make the 80% floor MORE conservative
(never to relax it, never to promote anything). No variants after seeing results: every cell below is fixed now. If the script is changed
after the real run, the change is logged and the earlier output kept. Every cell/model is registered in `look_ledger` under the SAME sample id
(same data), round `ask_conditional_floor_20261202`. Holm is applied inside each family below AND the shared ledger Holm is shown.

## Data and exclusions (identical to reliability_075_095_2026-12-02/reliability.py `load_universe()`; imported, not copied)
Settled win/loss only (voids excluded by the builder), (ticker, side) unique, raw-saturated rows dropped (model_p_raw >= 0.999 or <= 0.001),
finite SERVED model_p (serve_p_or_nan: NaN if raw <= 0.05 or >= 0.95), ask in (0,1). Scalar settlements are as already in `y` (builder).
NFL is excluded here (14 games, THIN, not in the question). NCAAB not in k_legs. Cluster = `game`. THIN if n_games < 30.
Bootstrap: game-clustered, B = 2000, seed 20261203 (a fresh `default_rng(20261203)` per cell/model).
Windows: MAIN = Nov 6-27 (all inference). BARRED = Nov 28-29 (sanity check only, never used for fitting, not registered, not Holm).
Gap d = served model_p - ask. y = leg wins.

## (A) Gap strata, sample S75 = served model_p >= 0.75
Strata (nested where noted): s1 d <= 0; s2 0 < d <= 0.03; s3 0.03 < d <= 0.05; s4 d > 0.05; s5 d > 0.10 (subset of s4); plus
RULE = model_p >= 0.80 and ask < 0.80; plus ALL = no gap filter.  (7 rows per group.)
Groups (22, all NBA+NHL): ALL (NBA+NHL pooled); league pooled (nba, nhl); league x side (nba-yes, nba-no, nhl-yes, nhl-no);
NBA family x side (5 families x 2); NBA family pooled over sides (5).  NHL families: only points exist.
Per row: n, n_games, n_days, hit, mean ask, mean model, hit-ask and hit-model in points, game-clustered 95% CI of each, THIN flag.
Formal cells = 22 x 7 = 154. Two metrics per cell (hit-ask, hit-model) -> 308 ledger looks. Holm within each metric across the 154 cells
(empty cells count p=1). Barred window: the pooled, league x side and RULE rows only.

## (B) Regressions: hit ~ a + b*logit(ask) + c*logit(model_p)  (and ask-only hit ~ a0 + b0*logit(ask))
Logit inputs clipped to [0.01, 0.99]. Unpenalized logistic (IRLS, ridge 1e-8 on slopes only for numerical safety), game-weight bootstrap
(resample games with replacement, refit) for 95% percentile CIs of b, c, b+c, a0, b0. Test c = 0 by bootstrap two-sided p (floor 1/2001); Holm across all models.
Primary sample R1 = S75 (model_p >= 0.75, MAIN). Secondary sample R2 = all served-p legs (0.05-0.95, MAIN), pooled/side only, wide-range check.
Models (19): R1: P_ALL, P_YES, P_NO, L_NBA, L_NHL, NBA family x side (10), P_FE (pooled, family x side intercepts, common b and c);
R2: P_ALL, P_YES, P_NO.  A model is ELIGIBLE only if n >= 300, n_games >= 30 and min(wins, losses) >= 30; ineligible models are listed, not fitted.
OOS: chronological split fixed now: train Nov 6-17 (8 dates), test Nov 18-27 (10 dates). Models fit on train only, evaluated on test legs with
log loss and Brier for four predictors: ASK (p = ask), MODEL (raw served p), ASKFIT (ask-only logistic, train), ASKMODEL (ask+model logistic, train).
Report test n/games, and game-clustered bootstrap (test games only, train fixed) 95% CIs for dLL(ASKMODEL-ASKFIT), dLL(MODEL-ASK), dLL(ASKFIT-ASK) and
the Brier equivalents. Negative dLL = first predictor better. Registered looks: c, and dLL(ASKMODEL-ASKFIT) (x1 per model).

## (C) Ask-conditional calibrated p
For (model, ask) = (0.80, 0.75), (0.85, 0.80), (0.90, 0.85), (0.80, 0.70): p*_ASKMODEL from the full-MAIN fit of each eligible R1 model, and p*_ASKFIT
(ask-only), with bootstrap 95% CIs (refit per draw). Also the EMPIRICAL window: S75 legs with |model-m0| <= 0.02 and |ask-a0| <= 0.02:
n, n_games, hit, game-clustered CI, THIN flag. P_FE prediction uses the sample share of family x side cells as the intercept mix.
Registered looks: 100*(p*_ASKMODEL - m0) and 100*(window hit - m0) per eligible model/point.

## (D) Floor definition per family (mechanical rule, fixed now)
Per eligible R1 family x side model (NBA fam x side; NHL = L_NHL):
- ASK_CONDITIONAL if the 95% CI of c includes 0.
- else SHRINK if p*_ASKMODEL(0.80, 0.75) < 0.78 or the s4 (d > 0.05) hit-model point < -0.03.
- else RAW (c CI excludes 0, p*(0.80,0.75) >= 0.78, s4 hit-model >= -0.03). If the s4 stratum is THIN, RAW is downgraded to SHRINK.
- Ineligible family/side: ASK_CONDITIONAL using P_FE (conservative default).
Effective ask floor: smallest ask on a 0.005 grid (0.50-0.99) at which the fitted p*_ASKMODEL at reference model m = 0.80, 0.85, 0.90
reaches 0.80 (point) and at which the bootstrap 2.5th-percentile p* reaches 0.80 (conservative); ask-only floor likewise from ASKFIT. 
Recommended effective floor: RAW/SHRINK -> point ASKMODEL floor at m = 0.85; ASK_CONDITIONAL -> ASKFIT floor. The conservative (2.5th pct) floor is reported alongside.
SHRINK multiplier = family hit / family mean model on S75 MAIN (descriptive, same as reliability shrink_factors).
"No ask <= 0.99 reaches 0.80" is reported as NONE.

## Counts declared (the script asserts these)
A: 154 formal cells x 2 metrics = 308 looks. B: 19 models x (c + dLL) = 38 looks max. C: <= 16 eligible R1 models x 4 points x 2 = <= 128 looks.
Total <= 474 looks, all registered with the shared ledger (ineligible/empty -> effect None, counts as p=1).

## Confidence language
Exposed, closed, one month, 17 days, heavy within-day dependence; CIs are game-clustered only. Result may be used ONLY to tighten the floor.
