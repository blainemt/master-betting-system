# dec11_hp (Dec 11 2026) — copy of dec10_hp code, Step A fixes by Bet Placer (executor), 2:10-2:40 PM PT

Code only copied from dec10_hp (no placed_*.json / rfq_quotes / logs). dec11_gb untouched.

## Step A fixes
1. Receipt gate string = `bp_guard.gate_string(TGT, NMAX, POSTED)` built from the actual target and gates (pp4 hard-coded "500x/1000x" text removed).
2. BUG-034: research/bugs/pp3_pp4_realized_model_floor.patch applied (paths dec10_hp -> dec11_hp) to pp3.py + pp4.py. pp4 DRY now also writes a dry receipt (DRY_OUT, default dry_<TAG>.json) run through finalize_ticket_floor. Test: DRY with MODEL_FLOOR unset -> model_floor 0.806 / 0.928, source realized_min.
3. Receipt adds chosen_quote_core {id, created_ts, no_contracts_fp, no_bid_dollars, allin, pct_of_posted_allin}, quote_age_s (ticket + per leg + per fill), order_initial_count_fp, fills_core[], requote_seconds, n_quotes, fill_fair_target, per_ticker_spend_checks, ev_gate, screen_removals, lock_file.
4. Per-ticker spend guard (bp_guard.check_spend): GET /portfolio/fills?ticker=<mve> + /portfolio/orders?ticker=<mve>; spent = sum(count*yes_price + fee_cost) (+ resting remaining). Runs before the RFQ create and again right before the accept. Refuses spent > 0, spent + all-in > $1.10, all-in outside $1.00-$1.10. One O_EXCL lock file per combo ticker in locks/ (kept after an accept; removed only when nothing was accepted).
   Tested: mock second order (fill or resting order) refused; lock second acquire refused; live read-only GET on today's K10a combo ticker refused ("already has spend $1.0489").
5. Leg screen in pp4 build(): spread > 20c or raw model p < 0.50 (or missing) -> POOL_DROPS['spread_or_lowp'] + screen_removals. Also ask floor (ASK_FLOOR, default 0.85) and gap veto (p > ask + 0.05) enforced in build().
6. Fill floor: only quotes with pct_of_posted_allin >= 0.50 are eligible; polling keeps requoting until fill/fair >= 0.85 or WAIT (default 120 s) runs out; > 30 legs needs >= 30 s and >= 2 quotes. EV gate before accept: prod(cal_use) * contracts / all-in >= EV_MIN (1.05); a leg without cal_use refuses.
pp3.py: floor patch applied; live placement disabled (exit 30) because it lacks the Step A guards — use pp4.py.
Tests: tests/test_dec11_hp_stepA.py (10 pass).

## 2:10 PM PT run: NOTHING PLACED — see BP_RUN_2026-12-11.md
