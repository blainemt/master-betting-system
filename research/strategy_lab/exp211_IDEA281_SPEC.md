# Exp 211 — IDEA-281 frozen gap8 prediction on the Dec 8 filled tickets (Strategy Lab; paper only)
Written before the freeze and before any Dec 8 ticket settled.

## Question
Do gap8 legs (model_p - side_ask >= .08) on real tickets hit below their price (ask + fee) more than non-gap8 legs?

## Frozen list (one per slate; V-281a)
Built by exp211_freeze_gap8.py --slate <date> from data/real_kalshi_combos.jsonl (read-only):
- Pool: legs of filled tickets (event == accept_fill, slate_date == slate).
- Unique leg = (ticker, side). Feature snapshot = occurrence on the earliest-placed ticket (min ts_pt). All occurrences are stored.
- gap8 = model_p - side_ask >= .08. Also recorded: gap_src = which of model_p / p_adj / cal_use individually clear side_ask by >= .08 (IDEA-278 question).
- IDEA-278 miss-removal signal R278 = gap8 AND side_ask < .80 (the one signal; see below).
- Ideas run 98 count to verify: 10 filled tickets, 237 unique legs, 31 gap8 (CBB 22, NHL 9).

## Grade (after every ticket on the slate has a graded_complete final regrade, n_unfinalized 0)
Membership comes from the frozen list only. Outcomes from missed_legs_final_regrade (missed legs = miss; voided legs excluded).
- e = y - side_ask - fee, fee = logged per-leg fee.
- Primary (IDEA-281): contrast = mean e(gap8) - mean e(non-gap8), game-clustered bootstrap B=2000 seed 20261208, 90% CI.
  Expectation: contrast <= -5pp. One slate is a single-night data point; it is appended to exp211_ledger_281_log.jsonl for a rolling count
  (rolling = pool of all frozen slates' unique legs; rolling contrast reported with the same game-clustered bootstrap; no promotion from one night).
- Secondary: misses removed / total misses and hits removed for no-gap8.
- IDEA-278 (folded in): R278 = gap8 AND side_ask < .80. Precision = misses among R278 legs / R278 legs.
  Pass for R278: precision > .19 (historical real-ticket ticket-leg miss rate, Dec 1-4) AND precision > that slate's own base miss rate, pooled over slates Dec 8+.
- IDEA-56 fields (date_min, date_max, n_days, n_games) reported with every grade; one slate = TOO SHORT.

## Not done
No live change. IDEA-279 is parked and not run.
