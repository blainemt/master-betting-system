# FBQ-955: Distributional CLV model: predict sharp-book consensus movement rather than Kalshi ask drift

**Verdict: INCONCLUSIVE** (confidence: moderate)

## Strongest counterargument first
Even if de-vigged sharp consensus movement is weakly predictable from pre-move price/line context, Kalshi asks may already incorporate it and taker fees+spread can erase gains; the executable real-ask evaluation is limited to legs where both venues overlap (small n) and no ROI cell clears the gate.

## Data and guardrails
- source: feature_mart prop_lines parquet partitions (read-only); sharp_event_odds.parquet (read-only); quote_time_log snap parquet (read-only); forward_tracker results.jsonl; fbq404_work shadow_sim.parquet

## Target and model
- n legs: 22641
- base n: 21936
- base mse_model: 35.76456183158287
- base mse_zero: 51.36298636327049
- base mse_improve_pct: 30.368998448349583
- base top_decile_n: 2194
- base top_decile_mean_y: 1.773677971552609
- base dir_acc: 0.4799416484318016

## Feature discovery (WF OOS add-one, global BH/Holm)
- cand_entry_vig|delta_mse: estimate=-0.07944102937293707 p=0.052996607640532094
- cand_entry_vig|topdecile_y: estimate=-0.12005887282415206 p=0.052996607640532094
- cand_hours_before_commence|delta_mse: estimate=0.0006194003225061806 p=0.0
- cand_hours_before_commence|topdecile_y: estimate=0.00404725835684383 p=0.0

## Execution (real Kalshi asks, exact taker fee)
{
  "status": "no_executable_legs"
}

## F3 audit
{
  "n_settled_joined": 34844,
  "et_dates": 23,
  "gate_15_dates": true,
  "gate_23k_legs": true
}

## Maker sim diagnostic (E[y | fill])
{
  "fill_at_L": {
    "n_fill": 1260,
    "n_unfilled": 8729,
    "y_fill": 0.526984126984127,
    "y_unfilled": 0.5025776148470615,
    "y_all": 0.5056562218440285,
    "adverse_pp": -2.1327905140098524
  },
  "fill_at_L_plus_1c": {
    "n_fill": 6686,
    "n_unfilled": 3303,
    "y_fill": 0.5023930601256357,
    "y_unfilled": 0.5122615803814714,
    "y_all": 0.5056562218440285,
    "adverse_pp": 0.3263161718392804
  },
  "ask_crosses_bid_pretip": {
    "n_cross": 1260,
    "n_uncross": 8729,
    "y_cross": 0.526984126984127,
    "y_uncross": 0.5025776148470615,
    "adverse_pp_cross_minus_uncross": -2.440651213706546
  }
}

## Verdict details

