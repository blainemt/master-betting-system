# Exp 249 SPEC (claimed 11:57 AM PT Dec 9 2026 via claim_exp.py; hash-locked in exp249_SHA256.txt BEFORE prewarm/score): IDEA-316 leg reuse vs hit on real-ticket legs (Scout #251), with and without the p_cal - ask gap
Paper only, read-only. Script exp249_reuse.py (`prewarm`, `score`); addendum script exp233_reuse_addendum.py (separate file; the frozen exp233 ledger is untouched).
## Legs
Real tickets: data/real_kalshi_combos.jsonl rows with a legs list and no `event` field (leg_grades and other event rows skipped); ticket id = row ticker or order_id; later rows for the same ticket replace earlier ones. Plus the Exp 237 backfill tickets (exp237_backfill/raw/combo_legs.json, asks from raw/candle_asks.json at the ticket's placed_at). Leg = (market ticker, side). Reuse count = number of distinct real tickets containing the leg (a leg belongs to one slate, so this is per slate). Unit = unique leg; ask = combos side_ask from the first combos row carrying it, else the backfill candle ask at the earliest ticket; p_cal = first numeric combos p_cal (None for backfill legs). y = Kalshi public result (shared cache + batch public GETs, no cap); the combos `outcome` field is not used; scalar dropped. Game = ticker event code. Ask kept in (0.02, 0.99).
## Models (logistic, IRLS; game-clustered sandwich SEs, 95% CI = coef +/- 1.96 SE)
M1 all legs: hit ~ 1 + logit(ask) + log(1+reuse). M2 p_cal subset: same. M3 p_cal subset: + (p_cal - ask). Report the reuse coefficient in M1, M2, M3 and the gap coefficient in M3.
## Tables
Ask < .80 vs >= .80 x reuse 1 / 2-3 / 4-7 / 8+: n, games, date range, n_days, hit - ask (pp) and e at ask after fees (c), game-clustered CIs.
## Reading (pre-stated, descriptive; expected underpowered)
CAP-SUPPORTED iff M3 reuse coefficient < 0 with CI excluding 0. CURSE-NOT-CONCENTRATION iff M2 reuse < 0 with CI excluding 0 and M3 reuse CI covers 0. Otherwise NO EVIDENCE either way (expected).
## Cal caveat: pick_log cal_p equals raw model_prob since Nov 30; placement-file cal_p equals p_adj Dec 3-8; so "gap" is a mix of raw-model and adjusted-model gaps.
## Addendum: exp233_reuse_addendum.py writes exp249_forward/exp233_reuse_addendum.jsonl, one row per exp233 forward frozen (ticker, side), keyed by ticker|side and the exp233 row's own hash/frozen_at if present, with reuse count from real tickets at run time (append-only; rerun after each exp233 freeze). Scored only at the exp233 look with M1-M3.
## V-316a (spec only): the same reuse split inside Exp 244 ARM-Y legs once ARM-Y has data (reuse from real tickets joined by ticker|side).
## m: 3 reuse coefs + 1 gap coef + 16 table cells (8 cells x 2 metrics) = 20.
