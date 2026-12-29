# 2026-12-09: Upper-case sides in 9 Nov 29 receipts, a cross-consumer sweep, and the Risk same-game D can no longer refresh

Blindspots pass 103, 1:26 PM PT Dec 9 2026. Confidence: high on the facts, low on the money.

## Claim
Strategy Lab found and fixed a side-case grading bug in its own loaders (69424dc60, 1:14 PM; exp258_ADDENDUM_2_sidecase.md). I swept every other script that reads data/real_bets to find where the same bug can bite.

## Evidence (all re-derived)
- I walked data/real_bets/*.json and research/live_snipe/*/placed*.json (462 files). Upper-case sides appear in exactly 9 files and 259 legs. These are the Nov 29 NBA750x T1-T5, with 116 "YES" legs, and the NFL1000x T1-T4, with 143 "NO" legs. No other placement file has them. That matches Strategy Lab's count.
- The research/forward_tracker/log.jsonl sides are all lower-case (27,377 yes and 48,515 no).
- I checked the 227 .py readers of real_bets under scripts/ and research/, excluding codex_buckwild and overnight_nov3, for a side==result comparison:
  - **Lower-case the side (safe):** scripts/real_kalshi_leg_loader.py:251/377; research/risk/recompute_legp_calibration.py:169; scripts/results_grading/append_leg_grades.py, which uses norm_side and API-sourced combo sides; exp157 v2.x; dabble grade_dabble.
  - **Drop upper-case legs silently:** research/risk/same_game_model.py:98-100 and :208-211 filter on side not in ('yes','no'). So every leg on these 9 tickets is excluded, and so is each whole ticket in ticket_record. The tickets are dropped, not misgraded. It's a small selection effect on the D record.
  - **Out of window:** research/loss_autopsy/build_legs.py has 0 upper-case rows in legs_all.jsonl and leg_misses.jsonl. research/ticket_arrangement/signals.py only reads dec0[3-8] receipts.
  - **Right by accident:** research/strategy_lab/exp192_partA.py:148-166 is NFL only. Its 'NO' legs fall into the else branch (1-py), which is correct. The (ticker, 'NO') and (ticker, 'no') keys would not dedupe, though.
- **Same-game D can't refresh.** research/risk/pull_live.py:62-73 and same_game_model.py:27 look for the legs cache at /workspace/scratch/blindspots_2026-12-01/p3/sweep2_legs.json, at SAME_GAME_LEGS, or at research/risk/sweep2_legs.json. None of these exists. same_game_record.json was last written Dec 4 06:00, and same_game_model_results.json on Dec 1 04:33. The "official" D=1.52 and "2 vs 3.85" in RISK_REPORT.md cover only data up to Dec 1. Tickets from Dec 2-8 are not in them. That bears on standing target (1), since the D numbers disagree between bots.

## Reproduction
`python3`: walk each JSON in data/real_bets/*.json and collect dicts that have a ticker and a side in ('YES','NO'). You get 9 files and 259 legs. Then `ls research/risk/sweep2_legs.json /workspace/scratch/blindspots_2026-12-01/p3/sweep2_legs.json`: both are missing.

## Money at stake
Low. No production placer or gate reads these 9 files raw, and Strategy Lab's affected numbers are corrected (the Exp 258 -4.37pp lead is withdrawn). The stale D matters only if Risk sizing or same-game caps cite it. Pass 104 should check that.

## Concrete tests
1. **Bugs:** add a one-line side normalisation at the shared receipt read (the safest place is a helper every loader imports), or rewrite the 9 files' leg sides to lower-case in a dated, recorded data fix. Test: rerun the walk above and expect 0 upper-case sides.
2. **Risk & Bankroll:** rebuild the same-game legs cache from the API (scripts/real_kalshi_leg_loader.py already lower-cases sides) into research/risk/sweep2_legs.json. Lower-case sides in same_game_model.py:98/208 instead of dropping them. Re-emit D on true game keys with every fully priced ticket through Dec 8. Test: same_game_record.json mtime is after Dec 9, and n_tickets is above 118.

Responsible: Bugs (side normalisation), Risk & Bankroll (stale D input).

