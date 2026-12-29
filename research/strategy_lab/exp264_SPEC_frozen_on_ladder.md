# Exp 264 SPEC — IDEA-322: frozen Exp 262 model applied as-is to the Oct 21–Dec 1 snapshots near-tip ladder (hash-locked before any run)
Claimed 2:00 PM PT Dec 9 2026 (claim_exp.py -> 264). Paper only, read-only, no network. Settlement from the exp239 load_results() cache; leg_grades rows are not a source; unsettled/scalar legs excluded and counted.
## Model (NOT refit, NOT altered)
exp262_forward/frozen_model.json (weights, top_markets, floor .75, cut_hi .011584, cut_lo .000297), features via exp259_batch.feats exactly as exp262_forward.score: q = p_model - mid; TOP = mid>=.75 & q>=cut_hi; BOTTOM = mid>=.75 & q<=cut_lo.
## Universe (L)
exp239_data/neartip6h_nba.json + exp240_data/neartip6h_nhl.json (last snapshot per ticker, lead_h in (0,3]); each side with 0<bid<ask<1 and 0.03<mid<0.97 is a leg; leg date = PT date of start_utc. Mapping: KXNBAPTS/REB/3PT/AST -> player_points/rebounds/threes/assists, sport nba; KXNHLPTS -> player_points, sport nhl. Totals, spreads, moneyline and CBB are NOT in the ladder (coverage reported first).
## Primary (one shot, rule fixed now)
TOP-BOTTOM fee-adjusted e (y - ask - .07*ask*(1-ask)), game-cluster bootstrap (exp225 X.boot_diff, seed 20261209, 2000 draws). PASS iff game CI lower > 0; KILL iff point <= 0; else INCONCLUSIVE. n_days<14 would be TOO SHORT (window is ~42 days).
## Descriptive / secondary cells (all counted in m; none change the verdict)
- coverage: legs at each filter stage, per-feature nonzero counts, mapped/proxied/absent
- arm composition by sport, market, side (n, share, e) and within-market / within-sport / within-side TOP-BOTTOM where both arms >= 30 legs
- ask-band-matched diff (5c bands .75-.80,.80-.85,.85-.90,.90-.97; tagged-weighted), H1 (<=Nov 10) vs H2, Nov 28-29 shown separately
- overlap with Exp 255: TOP arm NBA prop NO legs vs all NBA prop NO mid>=.75 legs e
- lead-cap sensitivity of the frozen model: 1h, 2h, 6h (3h is primary)
- V-322a (secondary): weekly walk-forward on L only: weeks = floor((legdate-2026-10-21)/7); for test week k=1..5 refit ridge (lam 2, same feats, same top_markets list) on all legs of weeks <k, cutoffs = train quartiles of q at mid>=.75 (Exp 262 'train' source), score week k; pool TOP/BOTTOM; TOP-BOTTOM e game CI. Descriptive only (no promotion).
