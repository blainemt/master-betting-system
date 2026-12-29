# Exp 292 — IDEA-337 rich-rung veto: ask >= leave-one-out ladder fit + 4c (exploratory spec, NOT a formal prereg). PAPER ONLY.
Claimed 292 (owner strategy-lab-exec-2300). Hash-locked before any result. Read-only on exp281_forward/frozen.jsonl, exp281_data/extract_since_dec1.json, exp279_forward/frozen.jsonl, snapshots.db (mode=ro), forward_tracker, placed receipts (exp233_placed_veto.collect). Settlement: settle_status; unsettled excluded.
## Definition
resid = ask - P_fit(side), P_fit from the Exp 281 (CBB) / Exp 289 (NBA props) leave-one-out ladder fit, NORMAL family primary (the family Ideas quoted), t5 beside. RICH: resid >= 0.04. YES and NO of the same rung are never pooled.
## Forward populations (tip/game date PT >= 2026-12-10, game date < today)
CBB SPREAD and CBB TOTAL: all rungs of the Exp 281 frozen events (exp281_idea334.legs_event). NBA props (KXNBAPTS/REB/AST/3PT): own write-once ledger exp292_forward/nba_frozen.jsonl, one row per (event, player, series) = latest snapshot slot 0-3h pre-tip with >= 5 rungs mid .02-.98 (Exp 289 ladder rule).
## Cells (6 primary + 1 pooled = 7)
Per sport x side (CBB_SPREAD, CBB_TOTAL, NBA_PROPS) x (yes, no): KEPT(resid<.04) minus VETOED(resid>=.04) mean e at the ask (fee-adj), game CI. POOLED: all six together (Ideas' keep rule). Descriptive per VETOED cell: mean e, hit, mean P_fit, hit - P_fit (pp, game CI), mean resid.
Look gate per cell (once, exp292_forward/LOOK_<cell>.json): >= 14 dates AND >= 150 VETOED legs. KEEP iff CI lower > 0; KILL iff point <= 0; else INCONCLUSIVE. Final keep also needs "not a copy of 305" (phi < 0.5 on tracker legs).
## What we actually pick
(a) Tracker legs (engine candidates): share RICH and overlap with flag305 (model_p - ask >= .03): CBB via exp279 frozen g305 join on (ticker, side), NBA via tracker log rows (model_p - ask). phi, jaccard, both/only counts.
(b) V-337b placed receipts since Nov 22 (Nov 28-29 shown separately, never pooled): placed legs on CBB spread/total (Dec 1+ only; recorder starts Dec 1) and NBA props, resid = placement ask - LOO fit P from the near-tip snapshot ladder (time mismatch caveat). Count RICH, settle, e, hit - P_fit.
## In-sample (labelled IN-SAMPLE; CBB Dec 1-9, NBA Nov 22-Dec 9 excl. Nov 28-29) descriptive only: VETOED hit - P_fit for the six cells, and KEPT minus VETOED. Already seen by Exp 281/289 (V-334c); not evidence.
## Counterargument up front
If the fit is right, a rung priced above it loses at the ask almost by construction (resid >= 4c means ask > fair by 4c); the cell is only useful if it catches legs we actually pick (placed/tracker count). Scout #256: mild-rich neighbor rungs (0.5-2c) hit better. Exp 276: fit family moves tail P a lot, so part of resid is fit error (t5 beside).
