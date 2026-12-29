# Round 91 — NCAAB player as-of features

## Head-coach review
Round 90 improved team-side feature preparation but did not deliver a coefficient fit. This round adds the missing player-side form inputs and verifies their information cutoff; it does not complete the requested walk-forward. Synthetic validation is not predictive evidence.

## Delivered

[player_features.py](player_features.py) computes player points and minutes EWM3 and the last-five-versus-last-30 points difference using only recorded appearances before the target calendar date and known no later than the decision time. It requires five previous appearances, caps the computation at the most recent 30, returns missing features for insufficient history, and reports the latest observed team without assuming that observation proves current roster status. It rejects ambiguous same-day ordering, duplicate player-game appearances, invalid values and naive timestamps. Player appearances are not a full team schedule or a valid back-to-back measure. Team rest, coaching and opponent features require the separately supplied [round 90 extractor](../round_90/asof_features.py) and independently verified input histories.

Seven [synthetic tests](test_player_features.py) passed, covering target and future dates, late receipt, timestamp equality, identity isolation and trades, valid zeroes, prior-order EWM and trend, the 30-appearance limit, duplicate and same-day ambiguity, missing observation times, invalid values and naive timestamps. Run with `PYTHONDONTWRITEBYTECODE=1 python3 -m unittest discover -s research/codex_buckwild_2026-11-17/lanes/alt_line_coeffs/round_91 -p 'test_*.py' -v`. The synthetic engineering contract was committed before the tests in `7f510874f`.

## Verdict: NEEDS_FORWARD_DATA / historical scoring unfinished

No coefficient, effect size, confidence interval, adjusted p-value, market comparison or paper ROI was estimated. Round 90 identified the retrospective college player-appearance sample as closed after three looks, and noted that the examined archive lacks authenticated historical observation times. This round's explicit write scope also excludes the shared `research/codex_manager/look_ledger/FROZEN_LOOKS.jsonl`, although the requested historical score requires advance registration there. A separately authorized process must identify an eligible unclosed sample and defensible source timestamps, freeze and register the baseline, feature families, thresholds, folds and Holm family before scoring; it must not relabel a closed sample as a new window. Until then, the four-family college walk-forward remains unfinished. No local substitute for the shared registration was created.

No new scored cohort, live model change, 750x+ paper ticket or market edge was produced; the scoreboard has no new numerical result to add. No fwd_dec3 gate was checked and no sealed outcome, live database, real-bet data, placement code or protected process was accessed.
