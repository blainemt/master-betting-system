# Exp 233 SPEC (full spec written 8:03 AM PT Dec 9 2026; number claimed by stub): IDEA-305 placed-leg veto forward ledger + V-305b; V-305a (Dabble) queued
Number note: the brief asked for 232/233; Exp 232 was already claimed at 7:58 AM PT by the scout237 independence run (exp232_SPEC_scout237_independence.md), so placed-leg veto = Exp 233 and late tips = Exp 234.
Paper only. Script exp233_placed_veto.py (freeze --date D | score | insample). Outputs exp233_placed_veto_insample.json/.md, exp233_forward/. Hash-locked in exp233_SHA256.txt BEFORE freeze/score/insample.
## Placed-leg source (no leg_grades)
Placed ticket = a jsonl row in data/real_kalshi_combos.jsonl with event accept_fill / accept_fill_reconstructed, or a placed row (no event, has order_id). Rows with row_type == "leg_grades" are skipped entirely (LEG_GRADES.md: they are not settlements). Leg lists with model_p and ask are joined to the ticket by combo ticker (or the combo-code suffix in the file name) from: data/real_bets/*.json receipts and legs files, research/live_snipe/*/placed*.json, and jsonl placed/accept_fill rows that carry legs. So the Exp 231 placed-leg proxy (leg_grades p_cal) is replaced by the placement files themselves.
Fields: model_p = placement-time model_p; cal_p = placement-time cal_p (else p_cal) = V-305b; ask = side_ask, else ask, else live_ask (first present; side_ask agrees with leg_grades side_ask on ~89-99% of legs). Leg date = ticker date. Unique leg = (leg ticker, side) across tickets.
Legs whose model_source/p_source is market_fallback or live_ingame have no real model p: they are kept only if model_p is present; counts of model_source are printed.
Settlement: Kalshi public unauthenticated GET via exp225 settle (+ pools cache). jsonl settlement rows are not used for y.
## Vetoes and scoring
VETOED = model_p - side_ask >= 0.03 (IDEA-305); V-305b = cal_p - side_ask >= 0.03. KEPT = the rest of the legs with that p present; p-missing legs are reported as unclassifiable. Per unique leg, e = y - a - 0.07a(1-a) at the placement ask a, in cents; game-clustered bootstrap 2000 (seed 20261209), date-clustered also. Report KEPT, VETOED, KEPT minus VETOED overall and within side_ask bands .80-.86, .86-.92, .92-.99 ([lo, hi), last band up to .99]. All legs (not one per game), as asked.
## Forward arm
freeze --date D appends placed legs dated D (idempotent). score grades settled forward rows (legdate >= 2026-12-09). One-shot look: >=150 settled vetoed legs AND >=10 dates; otherwise REFUSED. Supported iff KEPT-VETOED CI lower > 0 overall AND in >=2 of the 3 ask bands. Second look refused.
## In-sample descriptive
Nov 30-Dec 8 placed legs, labelled IN-SAMPLE DESCRIPTIVE (the +12.91c was found here, Exp 231, on leg_grades p_cal). Band split shows whether the band control kills it. Not counted as a new confirmation.
## V-305a (Dabble) queued
research/dabble_tracking (read-only): picks_log.jsonl has model_p, market_novig_p, multiplier; slips/*.json have model_p. Not wired in: no per-leg Dabble price in probability terms is recorded (multiplier is per slip) and per-leg grading is slip-level only. Queued until graded picks carry a model p and a leg price.
## m
Starts 3,843. Cells counted by registry. Forward look pre-registered: counted when taken.
