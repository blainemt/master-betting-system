# Exp 289 — V-334a: IDEA-334 off-curve rungs on NBA prop ladders (exploratory spec, NOT a formal prereg)
Hash-locked before any outcome is read. Mirrors Exp 281 (LOO definition, bins, fee, game CI) as the data allows. PAPER ONLY; snapshots.db mode=ro; settlement = settle_status caches + exp265 results + public GETs. Exp 281 files read-only (not modified). Nothing live.
## Universe and ladder
KXNBAPTS / KXNBAREB / KXNBAAST / KXNBA3PT (pooled; each (event, player) is one ladder). Per ladder: the latest snapshot slot with 0 < lead <= 3h (lead from the snapshot start_utc) and >= 5 quotes with 0 < yes_bid < yes_ask < 1 and mid in [.02,.98]. Game dates (ET, from the ticker) Nov 22-Dec 9 2026; Nov 28-29 (barred window) EXCLUDED from all cells. IN-SAMPLE, TOO SHORT label applies per cell if n_days < 14.
## LOO fit (deviation from Exp 281: MINO 4 instead of 5, because 95% of prop ladders have exactly 5 rungs, so Exp 281's >= 5 other rungs would drop nearly everything)
For each rung r: fit on the OTHER rungs only (>= 4, >= 3 distinct strikes): P(X > x) = 1 - C((x - mu)/sd), x = floor_strike, C = normal CDF ("normal") or Student-t df 5 CDF ("t5"); least squares on mids (scipy, starts mu in (min x, median x, max x), sd start 5 for points/rebounds/assists and 1.5 for threes; bounds mu [-5,90], sd [0.3,25]). With 4 points and 2 parameters the LOO fit has 2 degrees of freedom and is noisy; a normal/t5 is a poor shape for low counts (threes). Both limits are stated, not fixed.
Legs: both sides of every rung: YES ask = yes_ask, bid = yes_bid; NO ask = 1 - yes_bid, bid = 1 - yes_ask; keep 0 < bid < ask < 1 and .03 < mid < .97. P_side = P (yes) or 1 - P (no); residual = ask - P_side. Bins B1 <= -4c; B2 -4 to -2c; B3 -2 to 0; B4 > 0; "<= -2c" = B1 union B2; V-334c (in-sample only) residual >= +4c.
## Outcome and cells
y = 1 iff the rung settles to the leg side (unsettled excluded, never void); e = y - ask - .07*ask*(1-ask); mean e with 95% game-cluster bootstrap CI (M.mean_cell, game = kalshi event). Cells: side (yes, no) x fit (normal, t5) x (B1, B2, B3, B4, "<= -2c", V-334c) = 24 (m +24). Descriptive, not counted: by prop market, mean residual per bin, Nov 28-29 not shown.
## Overlap
Scout #256 (neighbor-rung interpolation, CBB/NBA tracker rungs mid .70-.97; NBA cheap n = 2) is NOT a test of prop ladders; Exp 281 (CBB spread/total) was not supported in-sample. State comparison in the result.
## Forward
A forward ledger is started only if a "<= -2c" cell has game-CI lower > 0 AND n >= 100 legs in-sample (then it would use the Exp 281 gate: >= 14 dates and >= 150 legs). Otherwise not started (stated).
## Counterargument
The LOO fit on 4 points is noisy, so residual bins mostly sort fit error (Exp 276: fit family moves tail P a lot); the market may know why a rung is cheap; ladders are dominated by threes (999 of 1,588 ladders with >= 5 quotes).
