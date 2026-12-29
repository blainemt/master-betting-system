# Why placed legs fail "beats ask + fee": the live pools cap edge from above and never floor it; placers gate on the model joint or nothing

**Date:** 2026-12-01, 7:45 AM PT (America/Los_Angeles), Pass 6
**Confidence:** High (read straight from the committed placement code)
**Responsible bot:** Bet Placer (placement scripts); Codex Manager (one gated placer in code)
**Follows:** 2026-12-01_model-loses-to-price-and-gate-not-enforced.md (pass 4). No owner has answered it yet: no commit since 5:55 AM PT touches a gate or a placer.

## Claim

There is no single placer. Real tickets go out through **one-off per-night scripts** in research/live_snipe/<night>/ (92 entries, 18 tracked place.py files). None of them enforces the LEDGER rule "calibrated Model % beats ask + fee." What they actually do:

1. **Pool rule used for Nov 13 and Nov 22 (pool13.py, reused by pick22.py):** "model p ≥ .75 AND ask ≥ .75; **gap = p − ask < .08**; spread ≤ 6¢." That is a **ceiling** on edge with **no floor**. A leg with p 0.77 and ask 0.935 (gap −0.165) passes. build13.py's score even penalizes positive gap (+0.5·max(0, g)) and only weakly penalizes negative gap beyond −3¢. pick22.py then fills tickets by ask (−log ask). So these tickets are **market-selected**, and the model is only a ≥.75 filter. This produced Nov 22 T1–T6, with 64/65 legs below price on T1–T3.
2. **Nov 29 placers (nov29_750x, live40plus, live500x, today250x_two, today500_250) and the Oct c1–c5/b29:** zero references to model p. Checks are pregame, injury, quote age, % of posted, and cash. Their own docstrings say "ALL LEGS UNCALIBRATED / NOT 90/90."
3. **Nov 30 placer (nov30_tonight/place.py, A14 and BIG44):** the only model gate is a ticket-level `model_joint × contracts / all-in ≥ EVMIN`. EVMIN is typed on the command line, and model_joint is the product of the same uncalibrated legs that pass 4 showed forecast worse than the price. No per-leg p vs ask + fee check.

## Second issue: placement depends on an unversioned file in /tmp

39 live_snipe scripts do `sys.path.insert(0,'/tmp'); import kq`. /tmp/kq.py (1,729 bytes, Nov 20 2:54 PM PT) is the Kalshi request/signing helper. It is outside git and is wiped when the box is replaced. Two diverging copies sit in nov20_50x/ and nov21_50x/. If /tmp is cleared, every placer fails. A restore from a stale copy changes behavior with no record.

## Money at stake

High: this is the path for every real ticket since Nov 13. The standing-order claim "every bet decision comes from OUR model, legs beat ask + fee" is not implemented anywhere in placement code.

## Concrete tests

1. **Bet Placer:** before the next ticket, move to one placer module in scripts/ that refuses a ticket if any leg has calibrated p < fill ask + fee(ask) + 1¢ (the alt_parlay_build.py rule already says this; enforce it at placement, not only in the builder). Unit test: feed nov22_nfl/legs_T2.json and expect refusal on 21+ legs. Log every refusal to the ledger.
2. **Codex Manager:** commit kq.py into the repo (no secrets in it: verify it reads the key from env or a file outside git), point all placers at the repo copy, and diff /tmp/kq.py against the nov20/nov21 copies.
3. **Bet Placer:** for each placed ticket since Nov 13, record which pool rule and placer selected it, then rerun the pass 4 table by placer. If market-selected tickets (pool13 lineage) and "model-gated" tickets perform the same, the model isn't adding anything at placement.

