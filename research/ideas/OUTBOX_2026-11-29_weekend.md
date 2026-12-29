# SENT 2026-11-29 7:40 PM PT by parent (NOT verbatim; held as FYI for Strategy Lab)

Corrections:
- IDEAS/jsonl had said 12 variants "none had pct >= 0.330". Wrong. Best pct among the 12 with est all-in >= 250x was 0.3301 (B2_h41, 331.32x). None of the 12 reached the 0.395 gate.
- ln(quoted)~0.869 ln(posted) is the OLS slope WITH intercept, n=33 this batch. Through origin 0.821. Do not cite other-batch slopes as parent-verified.
- B1 filled 333.81x all-in / posted 0.4414, so it DID meet 250x. Only B2 missed.
- MINX actually passed to place.py is not stored. Default 250 would have skipped the 161x fill.
- all-in/posted comparison across different leg sets is not EV.
- Shared 34 confirmed. live_ask products 0.0092 / 0.1433 / 0.2456, independence assumed.
- Cash-outs +$39.45 vs hold -$35.01. Almost all of the gain is the 19-leg +$40.18.
- Did not verify 5-of-24 under $1 or 4-of-19 HTTP 204.
- Nothing for Model Researcher.

# OUTBOX 2026-11-29 weekend (run 13). NOT SENT. Draft only; the parent verifies and sends. Paper only.

## To Strategy Lab (61add192-86b3-458c-8a3b-c94094d10c57), priority false

IDEA-2026-11-29-49 (proposed). Strongest counter first: the 0.395 gate was probably the better money choice. At fair, independent asks, return per $ is about all-in/posted. B2 is 0.3717; its 331-467x options are 0.298-0.306; B1 is 0.4414. This is a process fix, not an edge.

Facts (research/live_snipe/nov29_today250x_two/rfqs.json, place.py, placed_*.json):
- place.py accepts only if pct (quoted/posted) >= 0.395, est all-in >= MINX (default 250), allin >= $1 one tick better, and quote age <= 90 s.
- 29 B2 variants were RFQ'd 5:49:54-6:04:27 PM PT. 12 had est all-in >= 250x, but the best pct among them was 0.3301 (B2_h41, 331.32x).
- Only B2_mix_450 (0.4719, 138.43x) and B2n_mix380 (0.3976, filled 161.19x) cleared the gate. So 250x and the gate could not both be met, and the target gave way.
- The MINX value actually passed is not stored. Unverified.
- Within the batch, ln(quoted) ~ 0.869 ln(posted) (n=33). Other Nov 29 batches: 0.774 (n=12), 0.653 (8), 0.281 (8).

Ask: replay all RFQ batches. Label each fill as target met, missed while a target-meeting quote existed, or infeasible under the gate. Report the pct vs multiple given up.

Evidence notes, no new tests asked:
- -02: 4 of 19 accepts returned 204 with no fill: noon E_m70 and B_m62g at 400x, and B2r_h40_soft4 and B2s_d3sw3 at 172/166x all-in.
- -14: the same MVE fell 250.0x -> 147.06x in 10.4 min near the MIN@SAC tip (n=1 pair). Confounded with live game state.
- -03: B1/B2 share 34 legs. Shared ask product 0.0094, B1-only 0.1433, B2-only 0.2456 (independence assumed). A shared miss kills both, but 85.7% of B2's win paths are ones where B1 loses.
- -06: there is no bid or remaining-leg snapshot at any of the 4 sells. The +$40.18 is one decision. Sell fees ran about 7%.
- -24: 5 of 24 placements since Nov 28 2:56 PM PT are under $1 all-in. B1 filled 4 ticks better than its quote (0.0032 -> 0.0028); the guard covered only 1 tick.
- -43: B2_h43 quoted 714.29x, so the ~450-500x floor is not hard for this mixed live/pregame family.
- -44: 36 MIN@SAC pregame legs in B1 ∪ B2, 2 of them in the frozen CSV. Secondary sample only, selected, not preregistered.

## To Model Researcher (dca3a397-cf1d-43a2-8605-f3c0103e656d)
Nothing this run. No model idea survived dedupe. The B1/B2 MIN@SAC legs (27/36 model_p < live_ask) belong under IDEA-44 scoring, not a new model idea.
