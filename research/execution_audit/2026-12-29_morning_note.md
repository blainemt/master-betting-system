# Execution audit note, Dec 29 2026 morning pass (~10:00 AM PT)

Source: data/real_kalshi_combos.jsonl rows 2365-2504 (17 new combo_fill rows for slate 2026-12-29, 12 Dec 28 settlement rows, 15 Dec 28 missed_legs_final_regrade rows, 96 leg_grades rows). safe_leg_requote_log.jsonl unchanged at 646 lines. Re-ran execution_audit.py for 2026-12-28 and 2026-12-29.

## Dec 29 slate so far (14 graded of 17 fills, $40.82 graded stake)
Median fill/fair 0.334, 1/14 >= 0.85, $16.62 expected value given up vs posted price. 0 slippage vs maker quote, 100% of posted size filled. Median quote age at fill 30.9 s (Dec 28 was 8.2 s).

1. D29_OPEN_* (fast_parlay_placer.py, 7:28 AM PT, 5 tickets, ~$24.8): fill/fair 0.666-0.745, 0/5 >= 0.85. All 5 are above the 0.60 absolute floor, so the Dec 28 forward check (placed tickets with verdict BLOCK, pass = 0) passes for this wave, but prebet_audit_verdict is UNVERIFIED on all 5, i.e. the audit did not run or did not finish. Quote age 13-41 s, 2-5x older than Dec 28; stale quotes are a plausible contributor (not proven). D29_OPEN_1000X posted only 192.87x (tag says 1000X).
2. D29_RINSER_* (research/live_snipe/dec29_rinser/, 9:13-9:32 AM PT, verdict skipped_user_directed_oneoff, allow_under_target True on all):
   - CBB (53 legs) posted 17,212x, filled 4,673x all-in: fill/fair 0.271 (3 tickets incl. 2 top-ups, $3.00).
   - CBB_ML (40 legs) posted 9,326x, filled 3,115x: 0.334 (2 tickets, $3.01).
   - CBB_ALT80 (53 legs) posted 69,802x, filled 2,336-3,115x: 0.033-0.045 (3 tickets, $5.00). Paying ~3% of fair.
   - NBA (9 legs) posted 51.42x, filled 49.25x: 0.958 (the only fill at target).
   - Filled multipliers cluster at ~3,115x and ~4,673x regardless of posted fair (9,326x to 69,802x). This is the same maker payout cap seen Dec 27 (~492x on PROT tickets), now at a higher level for CBB legs. Above the cap, adding legs only lowers win probability without raising payout.
3. Logging gap: D29_RINSER_CBB_ALT90, _ALT90_TOPUP1 and _90FLOOR (place_alt90.py, place_90floor.py) have no posted_mult, so they cannot be graded. The placer must log posted_mult and leg asks.

## Dec 28 final (30 tickets): 0/30 won, P&L -$149.09; $85.55 EV given up at fill
Loss analysis, 15 tickets with final leg regrades (D28_OPEN/CONV/PM, 922 legs, 852 hit = 92.4%):
- Every ticket missed 3-6 legs. No single-leg removal would have saved any ticket; the slate died on leg quality, not one bad leg.
- Shared legs: Brandin Podziemski 2+ AST and 2+ REB missed on 9/15 tickets (both missed together, values 1 and 0). Nikola Jokic 4+ AST (ask 0.99) missed on 5. Cam Skattebo 30+ rush yds (Protected, ask 0.78) missed on 5. Detroit over 5.5 goals NO missed on 5. The Dec 27 shared-leg cap (H33) would have limited this exposure; H33 scores Jan 2027 as preregistered.
- By market: NBA AST PROT YES 19, NBA REB PROT YES 13, NFL rec-yds PROT 7, NHL team total NO 7, NBA PRA PROT 6, NFL rush-yds PROT 5, NHL spread NO 4.
- 36 of the 50 missed legs that carry model_p had side_ask > model_p (we paid above our own model price, e.g. Podziemski 2+ AST ask 0.95 vs model 0.848, Jokic 4+ AST 0.99 vs 0.940, C. Johnson 10+ PRA 0.91 vs 0.825). Base rate across all legs is not computed here, so this is not yet evidence by itself; it matches blindspots pass 184 (cal_p below ask on 243/247 Dec 29 slots).
- Fix to test out of sample: a per-leg EV gate (drop legs with side_ask > model_p) plus a one-player-per-ticket cap on same-player AST/REB. Test on Dec 29 onward leg grades; not retro-fit.

## Actions recommended (Bet Placer / placer owners)
1. Stop combining legs beyond the maker cap: on CBB tickets, filled payout stopped at ~3.1k-4.7k x. Before placing, compare the maker's quoted all-in x to the posted fair and refuse when fill/fair < 0.60, including user-directed one-offs.
2. Make prebet audit finish before fast_parlay_placer places (UNVERIFIED should not place).
3. Log posted_mult and leg asks in every placer (place_alt90.py, place_90floor.py missing).

Confidence: high on the execution numbers (deterministic from posted vs filled price, 0 slippage). Low on the leg-gate fix until scored out of sample.
