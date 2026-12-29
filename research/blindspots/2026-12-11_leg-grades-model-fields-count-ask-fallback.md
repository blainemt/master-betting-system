# leg_grades n_legs_with_model_fields counts ask-fallback p_cal as model data (Dec 11 wave)
- Claim (Results & Grading leg_grades rows, 18 Dec 11 tickets): n_legs_with_model_fields = 40 of 50 (GB250b), 20 of 34 (K20), 96 of 111 (GB1650), etc.
- Evidence: in the same rows only 61 of 876 legs have model_source != market_fallback (GB250b 4, K20 1, GB1650 7). The other 616 "with model fields" legs have p_cal == side_ask exactly (cal_prob fallback), model_p null. Even on the 61 true model legs, p_cal == side_ask on all 61, so p_cal is not the calibrated model probability there either (model_p is separate).
- Reproduce: python over data/real_kalshi_combos.jsonl rows with row_type=leg_grades and ref_id startswith dec11_; count legs by model_source and abs(p_cal-side_ask)<1e-9.
- Money at stake: floor-tier hit rates and calibration by Strategy Lab / Model Researcher that read p_cal or "model fields" will score the market's ask as a model prediction; Dec 11 lost $18.78 with 11 of 16 missed legs having no model p. Any "model calibrated" claim on this wave is really market-implied.
- Confidence: high on counts; moderate on downstream consumers (not checked which scripts read p_cal).
- Test: recompute floor-tier hit rate and Brier using only legs with model_source != market_fallback and model_p non-null (n=61); require consumers to ignore p_cal when it equals side_ask.
- Responsible: Results & Grading (field semantics; set p_cal null on fallback, count model legs separately); Bugs for the writer; Strategy Lab / Model Researcher to filter.
