# PREREG: out-of-sample test of Web Research Scout #196 (NBA dud-game mixture) — written Fri Dec 4 2026, before any holdout scoring
Paper/lab only. No live code touched, no daemons, DBs opened mode=ro, no Odds API (key deactivated; stored data only).
Source claim: research/scout/FINDINGS.md #196, research/web_scout/scout196_dud_mixture.py/.out.txt (context #183/#186/#187/#195).

## 0. Model under test
X ~ (1-d)·NB(mu, r) + d·NB(c·mu, r). r = kalshi_alt artifact dispersion (models/lab/artifacts/kalshi_alt_dispersion.json, bucket = 10-unit main-line bucket, unchanged). mu re-solved (bisection) so P(X > main) = main-line no-vig p. Group role = main line < 15, star = main line >= 15. P(X >= k) for integer thresholds k = floor(main)+1-off, off = 1..12, k >= 1 ("synthetic alts").

## 1. Data (frozen here; features built before outcomes were joined)
- TRAIN (2023-25; season code = start year, so 2025 = 2025-26): data/engine/quotes_nba.pkl, market player_points, modal line, mean no-vig p over books per (gid,pid), actual from the repo's joined box scores (scout #196 construction). Half-lines only (book_floor also rejects integer lines); p in (.02,.98). Minutes/DNP flag joined from data/nba_factors/player_features.pkl (build_data.py). Verified pre-scoring: 100% of 19,787 training rows match a played box row (min>0, dnp=0): scratches are already absent from training (voided upstream), so the "d refit on minutes>0 games only" is the same sample; zero-point games in training have median 14 minutes. Diagnostic refit (outcome-conditioned, NOT a decision input): d on games with min >= 10.
- HOLDOUT (2026-27 only): data/snapshots.db line_snapshot, source Pinnacle, NBA player_points, scheduled slots T-6h/T-2h/T-60m/T-15m/T-3m, two-sided single line; latest slot with lead >= 0 per (event, player) (anchors_F_snapshot.pkl = lead_time_calib_2026-12-04/anchors_F.pkl, captured 2026-12-04 04:22 PT; games Oct 21 - Dec 3 PT). Half-lines only, p in (.02,.98). Latest-slot mix is mostly T-60m/T-15m/T-3m (3,076 player anchors, 256 games, 1,856 role / 1,220 star). Actuals: ESPN box JSON (data/raw/grading + lead_time_calib box_cache), models.grade_evidence matched_rows/explicit_dnp; minutes from the MIN column.
- Seen before this PREREG (disclosure): scout's 2025 results; the lead_time_calib REPORT scored plain-NB + #187 Platt on these same F anchors (all slots pooled, hit-minus-p about +0.5pp, i.e. Platt slightly underconfident, near-close). The mixture, scout-frozen constants and LIVE arm were NOT scored on holdout before this commit.

## 2. Fit then freeze
(d,c) per group by maximum likelihood of actual points on TRAIN (2023-25), parametrised d=logistic(w0), c=logistic(w1), Nelder-Mead from two starts [-2.5,-0.7] and [-3.5,-2.0], maxiter 600, best NLL kept. Frozen to fit_params.json BEFORE holdout scoring (score.py reads it; no refit afterwards). Extra arm MIX_SCOUT uses scout's published constants (role d=.024 c=0; star d=.012 c=.215) as a sensitivity arm (not part of the decision rule).
Code check (not decision input): the same script reproduces scout's 2023-24-fit / 2025-test numbers (role d=.024 c=0, Brier .14489 plain / .14322 mixture) before any holdout scoring.

## 3. Arms (identical legs)
PLAIN (NB, artifact r); PLATT (#187 group Platt on logit of PLAIN: role a=.132 b=.780, star a=.017 b=.917); MIX (refit frozen); MIX_SCOUT; LIVE (only main < 10 legs, see 3b).
Universe U = legs where PLAIN, PLATT and MIX p are all in (.5,.999) (scout used each arm's own set; this is a declared deviation so Brier compares like with like).
3b LIVE reconstruction (main < 10 only; approximate): p_live = .5·floor_cal.probability('nba','points',k,mu) (coef r from models/nba_coefficients.json when k not in floors 10/15/20) + .5·book_floor_prob(main,p,k,'player_points','nba') (NB size 8). mu = prior-only models.nba.feats replica (as floor_path_rescore): history = player_features.pkl (to 2026-10-20) + all holdout-event boxes with an earlier UTC date. Games not in the Pinnacle-covered 256 are missing from history (stated limitation). Scored own-selection p>=.80 and on matched legs.

## 4. Two outcome treatments (score both, always)
(a) ALL listed players: explicit DNP or 0 minutes counted y=0 on every leg of that player (a Kalshi combo-leg loss on scratch is an assumption: settlement of scratches is unconfirmed).
(b) Void treatment (repo grading rule): exclude DNP and 0-minute players.
'nomatch'/'nobox' players are excluded under both (counted). (b) is the decision basis because training excluded scratches and the repo grades scratches as void; (a) is the sensitivity.

## 5. Metrics and inference
- On U: Brier and log loss per arm. On own-selection p>=.80 per arm: hit - p by group (role/star) and by band [.80,.90),[.90,.95),[.95,1); n legs, n games.
- Game-clustered bootstrap (cluster = gid), B = 2000, seed 20261203, one np.random.default_rng stream consumed in the order of score.py; paired ΔBrier/ΔLL on identical legs.
- Holm within this round across the confirmatory family F1 (7 tests, two-sided bootstrap p=(count+1)/(B+1)): ΔBrier MIX-PLATT, ΔBrier MIX-PLAIN, ΔLL MIX-PLATT, role gap MIX = 0, star gap MIX = 0, role gap PLATT = 0, star gap PLATT = 0. Everything else (bands, LIVE, MIX_SCOUT, secondary) is descriptive/exploratory and labelled.

## 6. Decision rule (Scout's, fixed; applied under (b), reported under (a))
- PROMOTE-TO-LAB iff MIX has the lowest Brier on U among PLAIN/PLATT/MIX (point estimate) AND role gap (hit-p, own p>=.80) in [-1,+1] pp AND star gap in [-1,+1] pp.
- KILL iff role gap < -1.5 pp with >= 150 games contributing role legs at p>=.80.
- Otherwise INDETERMINATE. Reported with CI: "CI-supported" additionally requires ΔBrier MIX-PLATT CI excluding 0 after Holm. Too few games (<150 role-game cells) is stated rather than forced.
- Confound verdict: gain = ΔBrier(MIX-PLAIN) and (MIX-PLATT). Gain "vanishes" in (b) if its 95% CI includes 0 or it keeps < 50% of its (a) magnitude. If it vanishes in (b) but not (a), report: the mixture is a scratch-risk term, not a performance-tail term. Also report d refit on minutes>0 games (identical sample here, plus the min>=10 diagnostic) and the share of holdout role/star anchors that were DNP/0-min.

## 7. Kalshi-rung returns (descriptive, exploratory; fee-adjusted y - ask - 0.07·ask·(1-ask))
Source kalshi_ladder_snapshot (NBA PROP:player_points, ticker threshold k = floor_strike+.5, yes_ask). For each holdout anchor (event, player, anchor fetched_at) take the ladder snapshot (single fetched_at) nearest to the anchor time within ±20 min and before tip; all rungs k with 1 <= k <= floor(main)+1 form legs. Selection per arm: min(p_arm, ask) >= .80 AND ask >= .825 (ask <= .995). Report n, games, hit, mean ask, mean fee-adjusted return with game-clustered CI under (a) and (b) for PLAIN, PLATT, MIX, MIX_SCOUT, LIVE (main<10) and an ask-only baseline (ask >= .825); plus legs selected by MIX but not PLAIN and vice versa. No promotion decision rests on this.

## 8. Secondary (exploratory, labelled): rebounds and threes
Same fit/freeze/score with one (d,c) per market (no role/star split, no Platt arm: only PLAIN vs MIX), artifact r by line bucket, Pinnacle two-sided latest pre-tip anchors from snapshots.db (built by fetch_snap.py). Outcomes via (b) only. Not in Holm.

## 9. Integration (only if rule = PROMOTE-TO-LAB under (b))
Add the mixture to models/lab/kalshi_alt.py behind a flag, default OFF, Platt kept as fallback; lab only, not wired to daily_plan. Look ledger: this is look 1 of the mixture on 2026-27; no variants added after scoring.

## 10. Addendum before scoring (data availability, no results seen)
fetch_snap.py found Pinnacle two-sided NBA anchors for rebounds only (16,614 rows); no Pinnacle player_threes rows exist in line_snapshot, so threes cannot be scored on the same anchor design and is dropped (stated, not substituted). Secondary = rebounds only.
