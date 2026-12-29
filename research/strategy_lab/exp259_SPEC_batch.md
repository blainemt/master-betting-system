# Exp 259-262 SPEC (written 1:06 PM PT Dec 9 2026, before any outcome of these cuts was read). PAPER, read-only. Exploratory.
Common: e = y - a - 0.07a(1-a) at the ask, in cents. CIs: game-cluster bootstrap 2000 draws, seed 20261209 (exp225 X.boot_mean / X.boot_diff); OLS coefficients: 1000-draw game-cluster bootstrap. Every cell prints date_min/date_max/n_days/n; n_days<14 = TOO SHORT. leg_grades rows never used as settlements or prices. Settlement: Kalshi public results (tracker results cache + exp239 cache + public GET). Script: exp259_batch.py (hash in exp259_SHA256.txt).

## Exp 259 — IDEA-319 replication of V1p (p < ask - 2pp)
A (primary). Universe: Exp 252 tracker near-tip legs (last tracker row per (ticker, side) with 0<lead<=3h; exp252.rows filter: ask .78-.97, model_p present), leg dates 2026-12-03..2026-12-09, settled. p = cal_p if present else model_p (Exp 217 V1p definition). R = p < ask - 0.02; K = the rest.
  Primary statistic: e(R) - e(K), game-clustered CI. RULE: veto SUPPORTED iff CI upper < 0; KILLED if CI upper >= 0.
  Secondary (descriptive): e(R) alone (the Exp 217 statistic), one-leg-per-game version of the contrast, OLS e ~ R + ask band (.78-.85/.85-.90/.90-.97) + side + sport, and p = model_p only.
B. Exp 217 universe on the legs both loaders price: I = (ticker, side) priced in the leg_grades loader (membership only) AND in exp258_noLG_loader; ex Dec 8, p non-null; all values (y, ask, p) from the clean loader. Statistic = Exp 217 removal() removed-leg e with CI. Also the same on clean-only priced legs (added candle-priced legs) and on all clean legs; and p = model_p-only on I.
C. V-319a: the primary contrast by sport (ncaab first, then nba, nhl).

## Exp 260 — IDEA-320 NBA prop NO, wide (>2c) vs tight (<=2c)
Exp 255 window was 2026-10-21..2026-12-01 on the Exp 239/240 snapshots ladder. This test uses the tracker near-tip legs (same near_tip_rows rule, lead<=3h) with leg dates 2026-12-02..2026-12-09 (tracker has 12-03 onward) -> no overlap. NBA props KXNBAPTS/REB/AST/3PT, side NO, ask .75-.97 (Exp 255 band), spread = ask - bid at that row.
  Raw: e(wide) - e(tight), game CI. Adjusted (primary): OLS e ~ wide + ask band (.75-.80/.80-.85/.85-.90/.90-.97) + rung (rank of the strike within the (game, player, stat) tracker ladder, scaled 0-1) + stat dummies; wide coefficient with game-cluster CI.
  RULE: KEEP iff adjusted wide coefficient <= -2c AND its CI upper < 0. Otherwise not kept.
  Descriptive: by stat; YES side same split (context).
  V-320b: on the Exp 256 placed-leg table (spread at placement, no leg_grades): NO legs wide vs tight (all sports; NBA props only); raw diff and band-adjusted OLS.
  V-320a: NHL props NO (KXNHLPTS) same split, tracker. CBB props are not in the tracker (skip).

## Exp 261 — IDEA-321 final-minus-close control variate (secondary scorer only)
Slices: Exp 253 T_tracker (CBB totals, Dec 3-9, lead<=6h, ask .70-.97) and R2_recorder (Dec 1-6), built with exp253 functions unchanged, including its game exclusion set (games on our tickets; the exclusion uses leg membership only). Legs with a mapped book close only. Cells: over (yes) and under (no) for each slice.
  CV1: z = s*(final_total - close - mu_hist), s=+1 over/-1 under, mu_hist from exp253 hist_params. CV2: z = y - p_book (Exp 253 normal model). Adjusted mean = mean(e) - beta*mean(z), beta = cov(e,z)/var(z) re-estimated in every bootstrap draw (game cluster).
  Report: raw mean and CI, adjusted mean and CI, CI width ratio, point shift. Assumption check: mean(final - close) on the slice games (with SE) vs mu_hist, and by season in history; historical calibration of the normal p_book at strikes close+k, k in {-15,-10,-5,0,5,10,15}.
  No verdict on edges; it is a method check. Promote as a secondary scorer only if width shrinks >=20% AND the close-unbiasedness check holds (slice mean residual within 2 SE of mu_hist).

## Exp 262 — Scout #254 market-offset residual ranking
Reproduce independently (own code): tracker near-tip (lead<=3h) rows with settled tracker result, 0.03<mid<0.97; train on the first 3 settle days, test on the last 3; ridge logistic (lam 2) with logit(mid) offset and the scout's features. Report LL (mid, #238 adjusted mid, model) with paired game bootstrap, and the mid>=.75 top/bottom residual quartile hit-ask and e at the ask.
Leakage checks: (1) features are quote-time only; (2) quartile cutoffs from the test set (scout) vs from the training set (forward-usable); (3) split by settle day vs by leg date; (4) fee-adjusted e.
Primary: top-minus-bottom quartile e (mid>=.75, train-derived cutoffs), game-clustered CI.
V-308a spec curve: cutoff share {20,25,33}% x mid floor {.70,.75,.80} x cutoff source {train, test} x scheme {first3/last3, walk-forward by settle day (train on all earlier days, test each later day)} = 36 specs; statistic top-minus-bottom e. FREEZE a forward shadow (frozen weights, train-derived cutoffs, from Dec 10) only if >=75% of specs share the sign AND >=25% have CI clearing 0. Test slices are <14 days -> TOO SHORT label regardless.
