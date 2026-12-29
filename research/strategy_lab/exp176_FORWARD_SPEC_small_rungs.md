# Exp 176 / IDEA-223 FROZEN EXPLORATORY forward spec: do small rungs (50-130x) fill well enough, and beat 750x/1000x per dollar, on fresh nights?
Written Thu Dec 3 2026 ~8:05 PM PT, before any Dec 4+ receipt exists (latest receipt in data/real_kalshi_combos.jsonl is Dec 3 PT). Exploratory, NOT a formal registry prereg; SHA-256 values are in exp176_PREREG_SHA256.txt (this spec, the logger, the look script, and the Exp 157 v2 ask_of file it imports). Paper/offline, read-only on receipts, no network, no orders, no daemon.

## Claim under test (Exp 174, TOO SHORT, 2 nights)
(A) Tickets that fill at 50-130x get a fill/posted ratio R close to what they post, and (B) a night's leg pool built into three game-disjoint ~50/80/130x tickets has a model-predicted EV per $1 at least 1.25x that of the 750x+1000x pair at the same stake. Exp 174 showed B on Dec 2 and Dec 3 (about 2x) but A is already weak on those two nights (dry run, same data, plumbing only): median R 0.589 on 19 fills in the filled 50-130x band, 2 nights, so condition A as written is currently NOT met on the nights that generated the idea.

## Data and logging (no new process)
- Ladder fills = rows of data/real_kalshi_combos.jsonl with a `legs` list, PT date of ts_pt in the window, filled_allin_mult and posted_mult present, n_legs >= 3, latest row per ticket (mve ticker). High-payout fill ("H") = label contains "high-payout" OR posted_mult >= 30 (so a relabel cannot drop a ladder rung).
- Logger exp176_forward_logger.py (hashed, read-only on receipts, not a daemon; the cycle routine runs it once per cycle) appends to exp176_forward_log.jsonl one line per new or changed fill dated >= 2026-12-04: ticket, tag, night, ts_pt, n_legs, nhl_share, cbb_share, n_games, games, posted_mult, filled_allin_mult, R = filled/posted, stake_allin, target_multiple, label. The look script reads the receipts directly (the log is the audit trail and is cross-checked at the look).
- A "night" = PT calendar date of ts_pt. Fills are placed 10:20 AM - 5:45 PM PT in Dec 1-3.

## One look
- When: Thursday Dec 17 2026, 7:00 PM PT. Window = PT nights 2026-12-04 through 2026-12-17 inclusive = 14 nights. Deviation to flag: a Dec 17 6:00 AM PT look would contain only 13 full nights (Dec 4-16), which cannot satisfy ">= 14 distinct nights" or "10 of 14", so the look is at 7:00 PM PT on Dec 17, after that day's ladder (placed by about 5:45 PM PT in Dec 1-3). Nobody inspects Dec 4+ R, fills or shape numbers before the look; the logger only appends lines.
- Command (the only official run): `python3 research/strategy_lab/exp176_forward_look.py` -> exp176_forward_look_results.json. Env overrides (F176_START, F176_END) exist for plumbing only, label output DRY RUN, and are never official.
- The look prints date_min, date_max, n_days (distinct PT nights with fills and the game-date days), n_games, n_fills. n_days < 14 = TOO SHORT. n_fills in the 50-130x band < 30 or fewer than 10 nights in it = TOO THIN.

## Valid night, and a night with too few fills
A PT night is VALID only if it has >= 3 H fills AND its leg pool (distinct (ticker, side) legs on that night's H tickets with an ask and a cal_use) has >= 100 legs and >= 10 games AND the V-205a refit exists AND the 3-ticket and 750x/1000x shapes can be built. Otherwise the night is listed as "too few fills / pool" and is NOT counted as a pass or a fail night. The pass rule needs 14 valid nights. If fewer than 14 of the Dec 4-17 nights are valid, the Dec 17 output is TOO SHORT with no pass/fail call, and one deferred look is allowed: the first PT date on which 14 valid nights exist since Dec 4 (latest Dec 31), using the first 14 valid nights, same script with F176_END changed in the deferred call and that change recorded here by amendment. No look in between.

## Statistics (frozen)
1. V-205a refit on window fills only (all fills, n_legs >= 3): R = filled/posted on n_legs, share_NHL, share_CBB (M1) and + ln posted (M2), fill-ticket bootstrap B 4000, seed 223.
2. Condition A: median R over H fills whose filled_allin_mult is in [50, 130] (primary), pooled over the window; night-clustered bootstrap CI (B 4000, seed 223). Secondary, descriptive: posted_mult in [50,130]; all fills (not just H) in the filled band. PASS A: point median R >= 0.75. (Selection on filled multiple is a known bias; the secondary posted-band median is printed beside it.)
3. Condition B: per valid night, rebuild from that night's H leg pool at the same stake as that night's H tickets (the Exp 174 builder, copied into the look script, clamped variant: predicted fill capped at the largest fill observed in the window, R_hat = M2 refit at its median residual): S_three (50/80/130x) and S_big (750x + 1000x). EV per $1 = sum over tickets of p x fill x stake share, on two probability measures: cal_cap (product of min(cal_use, ask)) and ask (product of v2 asks). A night PASSES if EV(S_three) / EV(S_big) >= 1.25 on BOTH measures. PASS B: >= 10 of the 14 valid nights pass. S_mid (30/130x) vs S_big and S_one are printed descriptively.
4. OVERALL PASS = A and B and 14 valid nights and not TOO THIN. FAIL = 14 valid nights, enough fills, and not (A and B). Anything else = TOO SHORT / TOO THIN, no call.

## Caveats (stated up front)
- EV in B is MODEL-PREDICTED (the shapes are not placed, no RFQ is sent): R_hat comes from a regression of R on legs, NHL share and ln(posted), and a ln-posted slope makes small tickets look better by construction. B is nearly mechanical, so A (a real observed number) is the informative half.
- Leg choice in the shapes uses the same cal_use that scores them (in-sample selection, so cal and ask end up close).
- Shape tickets above the largest observed fill are UNREACHABLE and are built at the cap; their count is printed.
- A pass supports ADDING small rungs to the ladder. It does not support cutting the 750x/1000x rungs and is not a rung cut or a sizing instruction; Bet Placer / Risk decide. A fail is not evidence the big rungs work.
- Nights in the window are not independent (same sports mix, same leg-selection rule).

## Counting
Two planned forward tests (A, B) count toward non-grid m. Grid m 3,613 unchanged.
