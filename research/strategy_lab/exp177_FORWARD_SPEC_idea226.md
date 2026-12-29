# Exp 177 / IDEA-226 — FROZEN exploratory forward spec: CBB spread NO, dog vs favourite
Written Thu Dec 3 2026 ~10:00 PM PT, BEFORE any Dec 4 fill (ladder starts ~10:20 AM PT). Frozen once hashed (exp177_PREREG_SHA256.txt). Never edit; addenda go in separate files. Paper only; no RFQs, no orders, no builder change.

## Status of the hypothesis (frozen caveats)
- EXPLORATORY and POST-HOC. The dog/favourite split came out of Exp 176 IDEA-225 (in-sample, Nov 1-27, 27 days, game-clustered): dog-NO d -0.0365 [-0.0566, -0.0189] (2,106 legs / 851 games); favourite-NO d -0.0065 [-0.0222, +0.0084] (2,714 / 941). The split was found after seeing the shortfall, so the in-sample CIs are not evidence; only this forward window is.
- The CBB spread shortfall is Nov 14-27 heavy (late-November), so it may be a regime, not a side effect.
- Receipt legs are floor-passing, selected legs: not representative of all spread NO legs.
- Favourite classification is imperfect (the older chalk heuristic agreed ~93% with the main-line rule). Misclassification biases the two sides toward each other (against a pass).
- Counted as 2 tests in the non-grid m (dog clause, favourite clause). The chalk_capture check is an EXTRA, counted 0, and cannot satisfy or overturn the primary.

## Primary universe (receipts)
Every spread NO leg on CBB (KXNCAAMBSPREAD) receipt tickets with ts_pt PT date Dec 4 to Dec 17 2026 inclusive (14 PT nights). A leg is the unique ticker (a ticker reused across tickets is scored once; its night and event are fixed by the game date in the ticker). NO = the leg side is NO; YES spread legs are out of scope.

## Favourite rule (frozen; implemented in exp177_idea226_logger.py)
At FIRST LOG of the ticker (before any result), public GET of the event's spread ladder:
1. Keep rungs with status active, yes_bid > 0, yes_ask < 1, ask - bid <= 0.10. Rung code <TEAM><k> = TEAM wins by at least k points (threshold k - 0.5).
2. Put both teams on one margin axis: A = alphabetically first team code, rung at +(k-0.5) with P = yes mid; B rung at -(k-0.5) with P = 1 - yes mid. Main margin m* = linear interpolation where P crosses 0.5 (needs both teams present and a bracket). Favourite = A if m* > 0 else B.
3. ML fallback (Exp 176): if the ladder does not bracket 0.5, favourite = the team with the higher mid in the event's GAME (moneyline) market, if both sides are two-sided (spread <= .10) and mids differ.
4. No-favourite exclusion: neither works -> class UNCLASSIFIED, excluded from both sides, count reported. A leg first seen at or after tip - 3h is UNCLASSIFIED_late (no stale-ladder tagging after the market has moved to the game), also excluded.
5. A NO leg on the favourite's rung is `fav`; on the other team's rung it is `dog`.
Logged per leg: ask (Exp 157 v2 `ask_of`, NO rule: side_ask, else 1 - bid_at_place), cal_p (cal_use), class, source (spread/ml), main margin, outcome (from Kalshi finalized/settled result). Look scores hit minus mean ask (d) by side.
Operational risk: classification only works if the cycle runs the logger before tip - 3h. Unclassified share is printed; if > 30% of legs the verdict line is printed with a DEGRADED note (reporting only, not a gate).

## Scoring (one look)
- ONE LOOK: Fri Dec 18 2026, 7:00 AM PT with `python3 exp177_idea226_look.py` (writes exp177_idea226_look_results.json). DEVIATION from the ask (Thu Dec 17 7:00 PM PT): Dec 17 CBB games settle after 7 PM, so a Dec 17 7 PM look cannot contain 14 settled nights. No peeking before; dry runs (env overrides) write DRYRUN-named files and are not looks.
- Game-clustered bootstrap (resample games), B 4000, seed 226. d = hit - mean ask. hi90 = 90th pct of bootstrap d; lo90 = 10th pct.
- PASS iff dog-NO hi90 < 0 AND favourite-NO lo90 >= -0.01, AND power gates: >= 14 PT nights with settled classified legs, and per side >= 150 legs and >= 60 games. Below gates: TOO SHORT (nights) or TOO THIN (legs/games), no call. Any CI half-width wider than +/-25% of the mean ask is also TOO THIN (not binding at these n).
- Every verdict prints date_min / date_max / n_days / n_games.
- A PASS is only a recommendation for the builder owner (avoid or de-weight dog-NO CBB spread legs). We never change the builder.

## Power (stated before data; normal approximation, sd of leg hit ~0.22, design effect ~1.05 for legs sharing a game)
- Receipts rate: the Dec 3 dry run had 38 CBB spread NO receipt legs in 18 games on one night; at that pace 14 nights give roughly 530 legs / 250 games, perhaps 265 legs / 125 games per side if split evenly (one night of evidence, so the real count could be about half or double). Standard error of d per side ~0.014, so hi90 = d + 1.28 x 0.014 = d + 0.018.
- Dog clause (hi90 < 0) needs the observed d below -0.018: power about 90% if the true dog d is the in-sample -0.0365, about 55% if it is half that (-0.018 to -0.02).
- Favourite clause (lo90 >= -0.01) needs observed d >= +0.008: if the favourite's true d is the in-sample -0.0065, power only about 15%. Joint PASS power at the in-sample values is therefore about 13% (receipts). This is a deliberately hard bar: a receipts PASS is unlikely even if the split is real; a FAIL on receipts alone is weak evidence.
- chalk_capture EXTRA: Dec 2 alone had 200 dog / 238 favourite CBB legs (56 games on the dog side); at that pace 14 days give roughly 2,800 / 3,300 legs and 800 games per side, se of d ~0.005 per side, hi90 margin ~0.006. Dog clause power ~100%; favourite clause (needs d >= -0.004) about 30% at a true -0.0065. Much larger, but a different leg population (tight books, ask >= .88, not floor-passing receipt legs).

## EXTRA parallel check (labelled; counted 0; cannot pass or fail the primary)
chalk_capture tight-book universe from Dec 4 (as the Exp 166 forward): spread NO rows on CBB from chalk_capture snapshots, spread (ask - bid) <= .05, ask >= .88, the snapshot nearest 5 h before occurrence, occurrence PT date Dec 4-17, favourite by the older chalk heuristic (a YES row >= .88 marks that team the favourite; else the team with the larger minimum NO strike; ties unclassified), settled from settled.jsonl. The same pass rule and gates (>= 14 days, >= 300 legs, >= 100 games per side) are printed as a labelled extra. FLAG: capture.py floors at .88, but the Exp 166 spec text says ask >= .80; this check uses .88 because that is what the data holds and is NOT the Exp 166 universe; ML ask >= .90 descriptive sub-rows stay as the Exp 166 spec says.

## V-226a (descriptive only, no pass rule)
- Forward: same split (same logger) on NBA (KXNBASPREAD) and NFL (KXNFLSPREAD) spread NO receipt legs, plus NBA/NFL in chalk_capture. Reported with n, d, CI, labelled DESCRIPTIVE; expected thin (NFL few games Dec 4-17).
- Retro: Nov caches. Receipt legs cannot be classified retrospectively (no stored pre-tip ladder), so the receipt retro is not feasible; the chalk_capture Dec 2 dry run is the only retro-style baseline (CBB dog d -0.005, n 200 / 56 games; fav n 238; NBA dog +0.030, n 119 / 11 games; TOO SHORT, 1 day). No Nov NBA/NFL spread read-only cache was located (no recursive search of data/ per the standing rule, so absence is unconfirmed); if the owner names one, it is scored in a separate descriptive addendum, not in this look. Not a test.

## Files (hashed in exp177_PREREG_SHA256.txt)
exp177_FORWARD_SPEC_idea226.md, exp177_idea226_logger.py, exp177_idea226_look.py, exp157_floor_tier_score_v2.py (imported, frozen). Logger: one run per cycle, append-only exp177_idea226_forward_log.jsonl, read-only on receipts, public unauthenticated GETs only. Look script: read-only.
