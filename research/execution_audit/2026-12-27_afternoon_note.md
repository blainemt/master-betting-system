# Dec 27 2026 afternoon note (Kalshi Market Scout, ~3:00 PM PT)

Source: research/execution_audit/2026-12-27.md (28 fills, all fast_parlay_placer.py, owner_requested=True, rows 2174-2201 of data/real_kalshi_combos.jsonl). All unsettled at audit time; no outcomes read.

## Headline
28 fills, $80.88 staked, median fill/fair 0.684, 6/28 >= 0.85, EV given up vs posted $35.54 (44% of stake), 0 slippage vs maker quote, 100% of posted size filled, median quote age 14.5 s.

## By wave (fill/fair = all-in multiple / posted multiple)
- D27_PROT A/B/C90 (15 tickets, 12:21-12:35 PM PT): 0.013-0.856, 1/15 >= 0.85. The "500X" and "1000X" tags were posted at 3,001x-38,301x (product of leg asks) but filled at 467x-584x all-in; 4 of them filled at exactly 491.93x. The placer kept adding legs until the posted multiple cleared the tag, and makers capped the payout near 490x. Those 6 tickets (fill/fair 0.013-0.195) gave up 80-99% of EV.
- D27_NBA_NO90 (4, 1:39-1:40 PM PT): 100X/250X/500X at 0.989-1.023 (posted 119x-538x); 1000X posted 2,853x filled 1,869x, 0.655.
- D27_NBA_YES90 (4, 1:44-1:45 PM PT): 0.754 / 0.352 / 0.327 / 0.168. Same tags as NO90 but YES legs: posted 177x-6,167x, filled 134x-1,038x.
- D27_PM_PROT (5, 2:42-2:44 PM PT): 0.842 / 0.826 / 0.877 / 0.896 / 0.736. Best wave of the day; posted multiple stayed close to the tag (79x-1,587x).

## What this says (confidence: high on the mechanism, n=28 same-day plus 49 prior >=1000x fills)
1. Fill quality tracks posted multiple, not the tag. When posted <= ~600x the makers mostly pay near fair; above ~600x the all-in multiple hits a ceiling (~490x-1,170x seen Dec 26-27) and fill/fair collapses.
2. NO-side legs fill near fair (NO90 median ~1.0); YES-side legs at the same tags fill at 0.17-0.75. Consistent with Dec 25 (NO legs hit more often, makers cut YES harder).
3. Cumulative post-rule (n=215, 50 waves): <25x 0.959, 25-100x 0.748, 100-300x 0.734, 300-1000x 0.556, >=1000x 0.242 (share >= 0.85: 5%). No bucket reaches n >= 147, so still no per-bucket floor; low confidence on a numeric floor, high confidence that >=1000x posted is a near-certain EV give-up.

## Fix to hand Bet Placer (test out of sample)
fast_parlay_placer.py: (a) stop adding legs once posted multiple >= tag (cap posted at <= 1.25x tag); (b) refuse to accept when all-in/posted < 0.85 (the requote target) instead of filling; (c) prefer NO-side legs at equal model edge for big tags. Scoring: from Dec 28, compare fill/fair for tickets with posted <= 1.25x tag vs above, same placer.

Shared-leg wave cap prereg written before any Dec 27 outcomes were read: research/market_scout/prereg_2026-12-27_H33_shared_leg_wave_cap.md (score Jan 11 2027 PT).
