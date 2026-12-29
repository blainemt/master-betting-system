# Exp 214 — CBB leg filters derived from the Dec 8 misses, tested OOS on Dec 3-7 tracker legs (Strategy Lab; paper only; exploratory)
Written 6:51 PM PT Dec 8 2026 and hash-locked before any Dec 3-7 outcome was joined to these filters.

## Provenance and in-sample warning
- Dec 8 settlement (Kalshi public GET, exp214_dec08_settlement.json): 9 of 10 Dec 8 combos settled NO (QBa still active). The unique missed legs so far (81 of 237 unique legs finalized when checked) include
  CBB total OVER: Bucknell@UMBC 119.5 / 120.5 / 122.5, Bethune-Cookman@Virginia 133.5 / 141.5, Omaha@Texas Tech 121.5 / 130.5, Bryant@Kentucky 121.5 / 128.5;
  CBB spread NO ("X wins by over N" is NO): Syracuse 22.5, Hofstra 6.5, Evansville 5.5, plus Wake Forest 41.5 and Delaware State 12.5; and one NBA leg (Paul George PTS 10+ YES).
- The four filters below were chosen by reading the Dec 8 table of finalized CBB ticket legs. The Dec 8 data is therefore IN-SAMPLE for every filter (the 122.5 and 12.5 cuts were set to cover the missed lines). Dec 3-7 is the OOS test.
- Disclosure: earlier Strategy Lab work (Exp 202, 207, 208) already looked at Dec 3-7 tracker aggregates for gap8 across all sports, so F3 is not blind. I have not looked at Dec 3-7 outcomes for F1, F2, F4 or for any CBB-only cut of these filters.
- A book-split flag is not available in the tracker (no per-book prices), so it is not tested. Tempo is proxied by the total line only.

## Population P (OOS test, Dec 3-7)
Forward-tracker rows with sport ncaab, src live (no seed import), last pre-tip snapshot per (ticker, side), cal_p >= 0.75 (tracker floor '75' or '80'), 0.70 <= ask <= 0.95, leg date (from ticker) 2026-12-03..2026-12-07,
graded finalized in forward_tracker/results.jsonl (y = 1 if result == side). Markets: moneyline, spread, total. Game cluster = tracker event ticker.

## Filters (a filter DROPS the leg when true; features exist on every tracker row)
- F1 LOWLINE_OVER: market total AND side yes (over) AND line <= 122.5. Mechanism: low-total (slow-tempo) games leave less room above a floor rung; over legs priced from the model look too safe.
- F2 ALL_OVER: market total AND side yes (all CBB total overs). Mechanism: the over side as a class hits below price (9 of 34 finalized Dec 8 over legs missed).
- F3 CBB_GAP8: tracker gap8 flag true (model_p - ask >= .08) on CBB legs. Mechanism: the model's edge over price is the model's own error, not signal (Exp 202/207 on all sports; the Dec 8 spread-NO misses Syracuse, Hofstra, Evansville are all gap8).
- F4 SMALL_MARGIN_NO: market spread AND side no AND line <= 12.5. Mechanism: a "wins by over N" NO leg with small N is close to a game-outcome bet, and model margin variance is too tight there (Hofstra 6.5, Evansville 5.5, Delaware State 12.5).

## Statistics (each filter, on P)
- IDEA-56 fields: n legs, n games, n days, date_min, date_max; n_days < 14 labelled TOO SHORT; 95% CI width > 12pp labelled TOO THIN.
- Removed vs kept hit rate; misses dropped / total misses; hits dropped / total hits; precision of removal (miss share of removed legs) vs base miss rate.
- PRIMARY: mean e of removed legs, e = y - ask - 0.07*ask*(1-ask) (unrounded fee), game-clustered bootstrap B=2000 seed 20261208, 95% CI. One-sided p = share of bootstrap means >= 0 (floored at 1/2001). Holm across the 4 filters.
- Kept-leg hit rate (game-clustered 95% CI) and implied k-leg ticket hit = kept_hit^k for k = 40, 50, 60 vs keep-all hit^k (CI by transforming the bootstrap hit-rate interval; independence assumed, which overstates, as in Exp 207).
- OOS pass (exploratory, never a promotion): removed-leg e <= -3pp AND 95% CI upper < 0 AND Holm p < 0.05 AND kept hit above keep-all. With n_days = 5 the verdict is capped at LEAD (TOO SHORT) even if all hold.
- Dec 8 in-sample report (descriptive only): finalized Dec 8 CBB ticket legs, misses removed / hits removed per filter.

## Eval gate (CoS-024)
Each filter is applied to eval_set/cases.json (drop = filter true; line from the ticker suffix minus 0.5, market from family, gap8 from the case flag; non-CBB cases kept) and scored with eval_set/grade.py. Only 4 of 21 cases are NCAAB, so the gate mostly measures
whether a CBB-only rule moves the set at all.

## Also in this cycle (descriptive, not part of the Exp 214 verdict)
- Dec 8 IDEA-281 interim: gap8 vs non-gap8 on the legs finalized so far, labelled INTERIM and not the preregistered look, which needs final regrades on all 10 tickets.
- Dec 9 slate freeze via exp211_freeze_gap8.py --slate 2026-12-09 only if Dec 9 filled tickets exist and are unsettled.
