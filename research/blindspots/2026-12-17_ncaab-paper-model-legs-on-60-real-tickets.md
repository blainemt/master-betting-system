# NCAAB paper-model legs on 60 real tickets: standing-order cap never enforced, raw p over-states hits by 5-10 pp

Pass 172, 2026-12-17 9:23 AM PT. Blindspots.

## Claim
Real tickets priced NCAAB legs off `cbb_track_travel_v1_2026-11-30`, which its own frozen file (research/cbb_track_2026-11-30/frozen_model.json) flags `unpromoted: true, live_use_forbidden: true, paper_only: true`. Standing order line 201 caps legs from a paper-mode model at 2 per real ticket (Nov 29). 55 of the 60 placed tickets that carried those legs broke the cap (up to 48 such legs on one ticket). Graded against Kalshi's own final results, the raw model p over-states the hit rate by 5.2 pp overall and by 10.1 pp exactly where it was used as an edge signal (model >= ask). No code path enforces the 2-leg cap. The only guard is the slate_planner notes string and the CoS-037 pool exclusion. The Dec 16 live_snipe builders read research/ncaab/calibration/calibrated_slate_preview_*.csv directly and bypassed both.

## Evidence (re-derived today)
- Source chain: research/model_continuous/quote_time_log/snapshot_quote_log.py:39,373 reads research/cbb_track_2026-11-30/shadow/quotes.jsonl (model_source "ncaab_shadow:<model_id>"). scripts/slate_planner.py:626-641 tags these rows `UNCALIBRATED_paper_model` and notes "paper-mode model: max 2 legs/ticket (Nov 29 order)". This is a note, not a gate.
- data/real_kalshi_combos.jsonl, placed=true and not paper. NCAAB legs with model_p present, excluding market_fallback, live and mid sources: 60 tickets (Dec 3-16), $64.21 all-in. 55 tickets ($57.73) had more than 2 such legs. 52 are settled: 0 won, P&L -$60.73.
- 427 unique ticker+side legs, all finalized on the public Kalshi API (GET /markets?tickers=, 9:3x AM PT today). Bootstrap is clustered on 116 events, 2,000 draws:

| slice | n | hit | raw model | p_cal | ask | hit-ask [95%] | hit-model [95%] |
|---|---:|---:|---:|---:|---:|---|---|
| all | 427 | .817 | .869 | .822 | .849 | -3.1 [-8.4,+1.8] | -5.2 [-10.7,-0.2] |
| model >= ask | 252 | .778 | .879 | .814 | .821 | -4.3 [-12.5,+3.2] | -10.1 [-18.1,-2.6] |
| model < ask | 175 | .874 | .856 | .833 | .888 | -1.4 [-7.2,+3.7] | +1.8 [-4.1,+7.0] |
| TOTAL yes (overs) | 216 | .759 | .854 | .828 | .845 | -8.5 [-17.8,+0.1] | -9.5 [-19.1,-0.7] |
| SPREAD no | 140 | .871 | .902 | .821 | .873 | -0.2 | -3.0 |

  This independently matches QA-0757 finding 1 (CBB model-over-ask -6.2 pp), on a different leg set: unique NCAAB model legs graded from the live API rather than leg_grades rows.
- research/ncaab/calibration/RESULTS.md, written Dec 16 at 5:20 PM PT: "No NCAAB leg family is certified... every NCAAB leg remains UNCALIBRATED and must stay out of the calibrated pool." D16_NBANCAAB_1000 was placed at 5:27:45 PM PT, 7 minutes later. It had 15 such legs, with p_cal = shadow_platt_p from that FAILED calibrator, raw_ev 0.031, ladder_override true, and lost $5.00. D16_MIX85_500 (6:20 PM, 2 legs, raw_ev 0.14) lost $2.50. Blaine's 5:04 PM ask was conditional ("once you recalibrate or calibrate ncaab"). The 5:21 PM "Do your best for a 500x and 1000x" is the override that was cited. The stake choice is Blaine's. Labelling the failed calibrator's output as p_cal is not.

## Not a leak from FBQ-077/094
FBQ-094's same-game f_tempo leak sits in fs_parlay_models.py research panels. The served model's ridge uses only travel, time-zone shift and back-to-back features (research/cbb_track_2026-11-30/fit_eval.py:403-422), on top of the price-free cbb_v2 mean margin and total. I didn't audit the cbb_v2 base features (confidence unknown). So the overconfidence above is not explained by f_tempo.

## Reproduction
Filter the jsonl as above, dedupe on ticker+side, fetch `https://api.elections.kalshi.com/trade-api/v2/markets?tickers=<50 at a time>`, hit = result==side, and bootstrap on ticker.split('-')[1].

## Money at stake
Realized: $60.73 lost on 52 settled tickets (0 wins). Going forward, every NCAAB-inclusive ticket. Blaine's Dec 16 orders ask for NBA+NCAAB 500x/1000x pairings, so this source is about to be used more.

## Confidence
High that the cap was broken and is unenforced, and that raw p over-states hits (CI excludes 0). Moderate that model>=ask selection is worse than the ask (the CI crosses 0 vs ask, but excludes 0 vs model).

## Concrete tests / fixes
1. Bugs: hard gate in kq/place paths and leg_provenance_check. Count legs whose model_source/cal_status maps to an uncertified model (ncaab_shadow, UNCALIBRATED_*, *_OVERRIDE, shadow_platt). Refuse a ticket with more than 2 unless approval.override explicitly names the paper-cap waiver. Test: replay Dec 3-16 receipts, and 55 tickets should fail.
2. Model Researcher / Codex Manager: score cbb_track_travel_v1 raw p on all quotes.jsonl rows Dec 1-16 with finals, game-clustered by family x side x band. If TOTAL-yes hit-ask stays < -3 pp at 90%, ban NCAAB overs from real tickets until a calibrator passes.
3. Bet Placer: never put a FAILED calibrator's output in p_cal. Log it as shadow_p and keep EV gates on certified p, or on the ask.
