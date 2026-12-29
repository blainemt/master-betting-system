# Exp 291 — IDEA-335 CBB total OVER veto when model mean_total >= book close + 3 (exploratory spec, NOT a formal prereg). PAPER ONLY.
Claimed 291 (owner strategy-lab-exec-2300). Hash-locked before any result. Read-only on exp288_forward/frozen.jsonl, exp279_forward/frozen.jsonl, forward_tracker log/results, cbb_track forecasts.jsonl, data/cbb closing_lines/games parquet. Settlement: settle_status (Kalshi public GET); unsettled excluded, never void.
## Primary (forward only, tip date PT >= 2026-12-10)
Population: Exp 288 frozen legs (tracker CBB TOTAL legs, smallest lead 0-3h, ask .70-.97, close present, game final), side yes (= OVER) only. gap = mean_model - close (points). VETOED: gap >= 3.0. KEPT: gap < 3.0. Threshold 3.0 is Ideas' number, fixed; not tuned.
e = y - a - 0.07 a (1-a) at the logged ask. P1 PRIMARY = mean e(KEPT) - mean e(VETOED), game-cluster bootstrap 95% CI (boot_diff, 2000 draws, seed 20261209).
Look gate (once, written to exp291_forward/LOOK_P1.json): >= 14 tip dates AND >= 150 VETOED legs. KEEP veto iff CI lower > 0; KILL iff point <= 0; else INCONCLUSIVE.
Control (cell 2): same split on side no (UNDER) legs, KEPT(gap<3) minus "VETOED"(gap>=3) — descriptive control, not a decision.
Descriptive per arm: mean e, hit, hit - p_model, hit - p_close, mean gap; gap buckets <0, 0-3, 3-5, >=5 (desc, no decision).
## IDEA-305 family overlap (OVER legs)
flag305 = tracker model_p - ask >= 0.03; flag333 = exp279 frozen gap (model_p - ladder P) >= 0.03 (join on ticker, side; legs absent from Exp 279 counted). Report n, both, only_335, only_other, phi, jaccard, P(305|335), corr(continuous gap, model_p-ask).
## V-335a (cell 3, forward, own write-once ledger exp291_forward/spread_frozen.jsonl)
Tracker CBB SPREAD legs (same filters as Exp 279 tracker rows: smallest lead 0-3h, ask .70-.97, model_p present), side yes only, tip >= Dec 10, game final, close present. Team orientation: tracker leg p = P(team margin > X) under N(m_team, sd_margin) with m_team = +mean_margin (home) or -mean_margin (away) of the latest pre-tip forecast; orientation = the one reproducing tracker model_p (abs diff smaller; require < .05 else 'orientation_unresolved', excluded). close team margin = -home_spread (home) or +home_spread (away), lowest-priority close row. gap = m_team - close_team. VETOED gap >= 3.0. Cell = KEPT minus VETOED e, same gate (14 dates, 150 vetoed) -> LOOK_V335a.json.
## In-sample retro (labelled IN-SAMPLE, Dec 3-9, TOO SHORT; does not set thresholds)
Same cells on Exp 288 in-sample population; plus P1 with Dec 4 and Dec 8 dropped (Scout #274 caveat 2). Not independent of Scout #274/#271/#273 or Exp 288.
## m: 3 cells (P1, under control, V-335a).
## Counterargument stated up front
Scout #274 caveat 2: dropping Dec 4 and Dec 8 shrinks the 3+ bucket from -4.28 to -2.83; slope under 2 se; buckets not monotone. Much of the model miss is shared with the close (Exp 288), so the veto may only catch a December day effect. Overlap with 305 (model_p - ask) is mechanical: a higher mean_total raises model_p on overs.
