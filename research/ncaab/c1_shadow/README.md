# NCAAB C1 Defensive Calibration Shadow Logger

**Status:** PAPER SHADOW CALIBRATION LABEL ONLY. **NO-GO for live wiring or shadow-wiring into any decision path.**

Per Model Researcher **MR-68** (`bffde90c9`, `research/model_researcher/cos059_and_specialist_reviews_2026-12-23/REPORT.md`) and **CoS-059**:
- C1 removes the model-vs-ask Brier gap (+0.0106 for tracker `cal_p`, +0.0072 for official `B0`) and improves reliability slope from 0.65–0.74 to ~0.955, landing at **parity** with the ask (`dBrier vs ask -0.00017 [-0.00095, +0.00063]`, `n=10,145`, Dec 8–22).
- No candidate has a positive real-ask ROI with CI above 0 (`C1` taker ROI `+1.44% [-2.92, +5.43]`).
- This logger runs **strictly standalone** and appends a separate `p_c1_shadow_yes` label to `shadow_log.jsonl` alongside `p_official_yes`, `mid`, `ya`, and `yb`. Zero live files, models, calibrations, DBs, or capture loops are modified.

## Frozen parameters
`c1_params_pre_dec3.json` stores the exact MR-68 structural coefficients fit on `17,961` games strictly through `2026-12-02` (never refit on the Dec 2026 development window or the K3 forward holdout).

## Freshness & safety gates (fail-closed)
- Latest frozen forecast age `<= 4.0 h`
- Latest `quotes.jsonl` run_id age `<= 60 min` (memory-lean tail read)
- Strict pre-tip: `observed_at < start_utc`
- Two-sided book required: `0 < yb < ya < 1`
- Kalshi ladder anchor required: `>= 3` strikes with `0.03 < mid < 0.97` (fails closed when absent; never falls back to the official mean)
- Idempotent dedup on `(ticker, run_id)`

## Confirmatory gate (K3)
Untouched forward holdout starting **2026-12-23 PT** (`>= 14` PT dates and `>= 300` games), scored per `research/ncaab/ask_gap_diagnosis/FIX_SPEC_FOR_MODEL_RESEARCHER.md`.
