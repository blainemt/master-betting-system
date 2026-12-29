# Exp 172 A — prereg: lead neighbourhood of NFL receptions NO, ask < .70 (SMALL_LEADS #9 / grid U2 NFL)
Written Dec 3 2026 ~6:02 PM PT, BEFORE any Kalshi candle for this test is fetched or scored. Paper / offline, read-only public market GETs only.

Lead (in-sample, k_legs.parquet): NFL player_receptions NO, ask < .70: Nov 15-29 2026, 14 model-covered games, +0.144/contract (late +0.151 [+0.049, +0.243]).

Data: Kalshi public API. Settled events of KXNFLREC, KXNFLRECYDS, KXNFLRSHYDS, KXNFLPASSYDS with event-date 2026-09-01..2026-12-02 (2026 season; Aug = preseason excluded; 2025 events are not served by the candle endpoint). Kickoff = occurrence_datetime - 3h (checked on MNF/1 PM games). Price = last 60-min candle with end_period_ts <= kickoff; NO ask = 1 - yes_bid.close, YES ask = yes_ask.close. Keep a side if its ask in [0.02, 0.98] and yes_ask - yes_bid <= 0.10. y from market result (scalar/void dropped).
r per contract = y - a - 0.07 a (1-a) (unrounded fee, same as leg_selection_grid.py). Game-cluster bootstrap B=4000, 95% CI, seed 172.

Slices: INDEP = games (event game code) NOT present in k_legs.parquet NFL rows (disjoint from the lead's data). OVERLAP = games present in k_legs (reproduction check only; ask agreement vs k_legs reported).
Cells (scored on INDEP; m += 6):
- L0 receptions NO ask < .70 (lead)
- N1 receptions NO ask .70-.90
- N2 reception_yds NO ask < .70
- N3 rush_yds NO ask < .70
- N4 pass_yds NO ask < .70
- N5 receptions YES ask < .70 (mirror; same markets, not independent support; reported, not counted toward agreement)
Rule: REPLICATED only if L0 INDEP CI lower > 0 AND >= 3 of N1-N4 have positive point estimate AND L0 INDEP z >= 3.75 (non-grid Bonferroni, m 285 before this exp). Otherwise NOT REPLICATED. Also report L0 by month (Sep / Oct / Nov) on INDEP. No cell here can be a WINNER (not a forward slice; spec needs n_days >= 14 forward).
Deviation from lead definition disclosed: k_legs held only model-covered rungs at its own quote time; this universe is all rungs at the last pre-kick hourly candle with a spread filter.
