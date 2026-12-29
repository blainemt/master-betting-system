# Wave16 W5 — Model % is ours

**SYSTEM READY (offline rebuild completed) · TONIGHT EMPTY · 0 admitted legs · 0 paper tickets. PAPER / not placed.** Pipeline completion does not establish ticket availability or calibrated confidence.

Model % is our model probability (`p_model` / `hit_prob`), never Kalshi implied probability or mid. Kalshi YES ask is price only. Rules remain model_p ≥0.89, 0<ask≤0.90, and model_p−ask≤0.15. No softer NBA rules; confirmed participation and all shared safety gates remain enforced.

Rebuilt at 2026-10-28T21:09:37.495951+00:00 using `python3 scripts/confident_picks_rebuild.py --date 2026-10-28 --output-dir research/loop_runs/confident_picks_wave16_2026-10-28`. [Full receipt](W5_rebuild.json) preserves inputs, counters, rejection reasons and paper tickets. Read-only cached databases; no snapshot append, external API requests, Kalshi orders, or paid inference. Odds API credits consumed: 0; last wave15 documented remaining budget was 10,258 (cached, not freshly verified). Treg spend: $0.

Cached counts: `{"admitted": 0, "ask90": 4017, "considered": 4728, "model89": 142, "model89_and_ask90": 28, "numeric_admitted": 25}`.

Retained board exclusions (overlapping): `{"Bench or back-to-back prop excluded": 12, "Current/projected blowout: minutes-dependent leg excluded": 53, "Kalshi yes ask must be > 0 and <= 0.90": 319, "Model % exceeds Kalshi ask by > 0.15 (market disagreement; long-shot by price)": 3, "Model probability must be >= 0.89 and <= 1": 310, "Prop requires a starter in the confirmed lineup": 414}`. Numeric qualification alone is insufficient for admission. Missing confirmed skaters need not be the only blocker. No live READY or calibration promotion is claimed; retain cal89 NOT-READY pending stronger evidence.

/status, /placeable and /hc share the explicit model/price/mid wording. Existing EMPTY and TICKETS READY (PAPER) gates are preserved. Curl verified HTTP 200 and the copy on all three routes using the current-source HTTP handler at localhost:8788, without starting its scheduler or recorder. The existing long-running :8787 process was not restarted and needs a normal restart to load this wording. [Verification receipt](W5_verification.json): 22 targeted tests passed, covering status, readiness transitions and rebuild behavior.

No admitted legs or paper ticket legs to list. Rebuild after genuine confirmation and revalidate quotes before considering execution.
