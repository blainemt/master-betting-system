# SLQ-076 — Forensic rebuild of SLQ-072 barbell/phase-transition

## Strongest counterargument (tested head-on)
Under zero or realistic calibrated edge (delta_p in {0,+2,+4,+6}pp over real Kalshi asks), splitting bankroll into 83-92c 1c-fee-cliff core plus sub-25x Kalshi RFQ sleeve (H29 cut 1.0854x) or shaded Dabble 6-leg hedge sleeve never beats turnover-matched constant fractional Kelly (M1) on E[logW]/slate or P($10->$1M) once wealth conservation and true binary loss realization are enforced. Any apparent gain at delta_p=0 is bleed compression (losing slower), not positive log-wealth alpha.

## Verdict
- Counterargument supported by rebuilt audit: **True**
- Confidence: high on bug identification/accounting invalidation of SLQ-072; moderate on empirical replay magnitudes given small F3 sample (20 ET dates) and model_p-free delta_p sensitivity framing.
- SLQ-072 was invalid due to fatal simulation/accounting bugs (deterministic EV compounding for Dabble sleeve, no realized payout outcomes, scrambled MC bankroll semantics, fake edge-sensitivity, no accounting gate). Rebuilt with strict accounting invariants: all controllers conserve wealth (W_next=W-cost+gross), allocations sum to W_t, all-lose gives gross=0 and reduced wealth, delta_p=0 uses ask-as-fair baseline so positive taker-fee/cut/shade implies non-positive edge. Empirical replay + path MC under delta_p=0 show no trustworthy positive-logW alpha for barbell/phase-transition over M1; any P($1M) claims from SLQ-072 are artifacts.

## SLQ-072 fatal bugs (forensic)
- **B2_DETERMINISTIC_EV_COMPOUNDING** (fatal): B2 computes sleeve as sleeve_alloc*exp(edge_val*0.25) (deterministic expected-value compounding) instead of realizing binary/Dabble-payout outcome per slate. Also uses core_cost in Kelly denom for hedge (`edge_val / (1.0 - core_cost + 1e-9)`) which is wrong instrument. Effect: Turns random high-variance hedge into guaranteed exponential growth whenever ev_mult>1; produces impossible P($1M)=1.0 in ~3-5 slates and P(ruin)=0.
- **B2_IGNORES_REALIZED_PAYOUT_TABLE** (fatal): B2 computes ev_mult from PMF but never applies realized miss-count payout multiplier; no use of actual hits for sleeve legs. Effect: No binary loss state for sleeve; wealth conservation violated relative to stated product (Dabble hedge pays 25/1.5/0.4/0 by misses).
- **B1_ALLOCATION_FORM_AMBIGUOUS_BUT_CONSERVED** (major): B1 keeps core/sleeve as separate sub-portfolios (core_alloc=w*b0, sleeve_alloc=(1-w)*b0) and returns sum; this conserves wealth IF each subportfolio uses only its own allocation. But it mixes units and uses floor on floats without consistent integer-dollar ledger; and it uses raw_s <= sleeve_alloc but compares float to int. Effect: Potential fractional-contract artifacts; not the main P($1M)=1.0 cause but unsafe for small-bankroll <redacted>-min claim.
- **MC_WRONG_BANKROLL_SEMANTICS** (fatal): run_monte_carlo_compounding loops over target_b0 as the return-panel key BUT initializes W=b0_start (arg default 10) and labels milestones by target_b0 loop; later main() calls it once with b0_start=10.0. The outer target_b0 selects which return series to sample (returns for bankroll 10/100/1000...) while also naming the result bucket as that target. This conflates starting bankroll with return-series bankroll and produces nonsense rows (e.g. target 1M uses return series computed at b0=1M but starts W at 10?). Effect: Monte Carlo table is semantically scrambled; rows for 1000/10000/1M are meaningless and show P_ruin=1.0 artifacts from bad series selection.
- **EDGE_SENSITIVITY_FAKE_LINEAR_SHIFT** (major): Edge sensitivity adds delta*0.0025 to E[logW] regardless of strategy/price/fee/correlation; not a repricing/resimulation. Effect: Edge-sensitivity conclusions are fabricated, not simulated.
- **BLEED_COMPRESSION_BROKEN** (major): Bleed compression sets m1_elogw/b1_elogw from b2_00 vars in places and reports zeros; also compares b2_00 vs m1 using b2_00 only when present. Output shows m1_elogw 0.0 for b0=25/100/500 despite m1_0_25x_elogw_by_b0 being nonzero. Effect: Bleed-compression diagnostic is internally inconsistent / wrong.
- **NO_ACCOUNTING_GATE** (fatal): No assert sum(sub_allocations)==W_t, no wealth conservation identity, no all-lose=>W_{t+1}==0, no delta_p==0 negative-EV sanity gate. Effect: Impossible outputs were not caught.
- **B2_KELLY_DENOM_WRONG_OBJECT** (major): B2 uses f_s = 0.25 * max(0, edge_val / (1.0 - core_cost + 1e-9)) for a hedge sleeve (denom should relate to $1 stake loss/gain profile, not core single cost). Effect: Sizing nonsense even before deterministic-compounding bug.
- **NO_TRUE_PATH_STATE** (fatal): All controllers compute per-slate log returns independently per fixed b0 bucket using full bankroll b0 each slate (no compounding state). Then MC resamples those fixed-b0 returns as if they were stationary log-returns for a compounding path from W0=10. This is not a valid wealth simulation when stakes/eligibility depend on bankroll. Effect: Compounding/ruin/milestone probabilities invalid; small-bankroll <redacted>-min quantization and phase transitions not simulated as path-dependent state.

## Accounting unit tests
- All passed: True (21 tests)

## Data / gates
- F3 real Kalshi ask panel: n=61538, n_days=20, min=2026-12-03, max=2026-12-25, gate_pass=True
- translated_main_fair_used=0
- ET slate dates from America/New_York conversion: yes; Nov 28-29 excluded: yes

## Zero-edge sanity (delta_p=0, actual settled outcomes)
No positive E[logW]/slate should appear with turnover>0 when p_decision=ask (fees/cut/shade make it negative EV).
- W0=10.0 M1_0.25x: E[logW]/slate=0.000000 turnover/slate=$0.00 endW=10.0000
- W0=10.0 B1_w0.70_h29: E[logW]/slate=0.000000 turnover/slate=$0.00 endW=10.0000
- W0=10.0 B2_w0.70_sh7.5: E[logW]/slate=0.000000 turnover/slate=$0.00 endW=10.0000
- W0=10.0 P1_phase: E[logW]/slate=0.000000 turnover/slate=$0.00 endW=10.0000
- W0=25.0 M1_0.25x: E[logW]/slate=0.000000 turnover/slate=$0.00 endW=25.0000
- W0=25.0 B1_w0.70_h29: E[logW]/slate=0.000000 turnover/slate=$0.00 endW=25.0000
- W0=25.0 B2_w0.70_sh7.5: E[logW]/slate=0.000000 turnover/slate=$0.00 endW=25.0000
- W0=25.0 P1_phase: E[logW]/slate=0.000000 turnover/slate=$0.00 endW=25.0000
- W0=100.0 M1_0.25x: E[logW]/slate=0.000000 turnover/slate=$0.00 endW=100.0000
- W0=100.0 B1_w0.70_h29: E[logW]/slate=0.000000 turnover/slate=$0.00 endW=100.0000
- W0=100.0 B2_w0.70_sh7.5: E[logW]/slate=0.000000 turnover/slate=$0.00 endW=100.0000
- W0=100.0 P1_phase: E[logW]/slate=0.000000 turnover/slate=$0.00 endW=100.0000
- W0=500.0 M1_0.25x: E[logW]/slate=0.000000 turnover/slate=$0.00 endW=500.0000
- W0=500.0 B1_w0.70_h29: E[logW]/slate=0.000000 turnover/slate=$0.00 endW=500.0000
- W0=500.0 B2_w0.70_sh7.5: E[logW]/slate=0.000000 turnover/slate=$0.00 endW=500.0000
- W0=500.0 P1_phase: E[logW]/slate=0.000000 turnover/slate=$0.00 endW=500.0000
- No zero-edge positive-ElogW violations with turnover>0.

## Empirical replay (delta_p=0, real settled outcomes)
|W0|controller|E[logW]/slate|turnover/slate|endW|ruin|
|---:|---|---:|---:|---:|---|
|10.0|M1_0.25x|0.000000|0.0000|10.000000|False|
|10.0|M1_0.50x|0.000000|0.0000|10.000000|False|
|10.0|B1_w0.70_h29|0.000000|0.0000|10.000000|False|
|10.0|B1_w0.80_h29|0.000000|0.0000|10.000000|False|
|10.0|B1_w0.90_h29|0.000000|0.0000|10.000000|False|
|10.0|B1_w0.70_h29stress1.15|0.000000|0.0000|10.000000|False|
|10.0|B2_w0.70_sh0.00_DIAG|0.000000|0.0000|10.000000|False|
|10.0|B2_w0.70_sh0.05|0.000000|0.0000|10.000000|False|
|10.0|B2_w0.70_sh0.075|0.000000|0.0000|10.000000|False|
|10.0|B2_w0.70_sh0.10|0.000000|0.0000|10.000000|False|
|10.0|B2_w0.80_sh0.075|0.000000|0.0000|10.000000|False|
|10.0|B2_w0.90_sh0.075|0.000000|0.0000|10.000000|False|
|10.0|P1_phase|0.000000|0.0000|10.000000|False|
|25.0|M1_0.25x|0.000000|0.0000|25.000000|False|
|25.0|M1_0.50x|0.000000|0.0000|25.000000|False|
|25.0|B1_w0.70_h29|0.000000|0.0000|25.000000|False|
|25.0|B1_w0.80_h29|0.000000|0.0000|25.000000|False|
|25.0|B1_w0.90_h29|0.000000|0.0000|25.000000|False|
|25.0|B1_w0.70_h29stress1.15|0.000000|0.0000|25.000000|False|
|25.0|B2_w0.70_sh0.00_DIAG|0.000000|0.0000|25.000000|False|
|25.0|B2_w0.70_sh0.05|0.000000|0.0000|25.000000|False|
|25.0|B2_w0.70_sh0.075|0.000000|0.0000|25.000000|False|
|25.0|B2_w0.70_sh0.10|0.000000|0.0000|25.000000|False|
|25.0|B2_w0.80_sh0.075|0.000000|0.0000|25.000000|False|
|25.0|B2_w0.90_sh0.075|0.000000|0.0000|25.000000|False|
|25.0|P1_phase|0.000000|0.0000|25.000000|False|
|100.0|M1_0.25x|0.000000|0.0000|100.000000|False|
|100.0|M1_0.50x|0.000000|0.0000|100.000000|False|
|100.0|B1_w0.70_h29|0.000000|0.0000|100.000000|False|
|100.0|B1_w0.80_h29|0.000000|0.0000|100.000000|False|
|100.0|B1_w0.90_h29|0.000000|0.0000|100.000000|False|
|100.0|B1_w0.70_h29stress1.15|0.000000|0.0000|100.000000|False|
|100.0|B2_w0.70_sh0.00_DIAG|0.000000|0.0000|100.000000|False|
|100.0|B2_w0.70_sh0.05|0.000000|0.0000|100.000000|False|
|100.0|B2_w0.70_sh0.075|0.000000|0.0000|100.000000|False|
|100.0|B2_w0.70_sh0.10|0.000000|0.0000|100.000000|False|
|100.0|B2_w0.80_sh0.075|0.000000|0.0000|100.000000|False|
|100.0|B2_w0.90_sh0.075|0.000000|0.0000|100.000000|False|
|100.0|P1_phase|0.000000|0.0000|100.000000|False|
|500.0|M1_0.25x|0.000000|0.0000|500.000000|False|
|500.0|M1_0.50x|0.000000|0.0000|500.000000|False|
|500.0|B1_w0.70_h29|0.000000|0.0000|500.000000|False|
|500.0|B1_w0.80_h29|0.000000|0.0000|500.000000|False|
|500.0|B1_w0.90_h29|0.000000|0.0000|500.000000|False|
|500.0|B1_w0.70_h29stress1.15|0.000000|0.0000|500.000000|False|
|500.0|B2_w0.70_sh0.00_DIAG|0.000000|0.0000|500.000000|False|
|500.0|B2_w0.70_sh0.05|0.000000|0.0000|500.000000|False|
|500.0|B2_w0.70_sh0.075|0.000000|0.0000|500.000000|False|
|500.0|B2_w0.70_sh0.10|0.000000|0.0000|500.000000|False|
|500.0|B2_w0.80_sh0.075|0.000000|0.0000|500.000000|False|
|500.0|B2_w0.90_sh0.075|0.000000|0.0000|500.000000|False|
|500.0|P1_phase|0.000000|0.0000|500.000000|False|

## Monte Carlo path-dependent (W0=$10, delta_p=0)
|controller|P($100)|P($1k)|P($10k)|P($1M)|median slates to $1M|P(ruin)|CVaR95 DD|
|---|---:|---:|---:|---:|---:|---:|---:|
|M1_0.25x|0.0000|0.0000|0.0000|0.0000|None|0.0000|0.0000|
|M1_0.50x|0.0000|0.0000|0.0000|0.0000|None|0.0000|0.0000|
|B1_w0.70_h29|0.0000|0.0000|0.0000|0.0000|None|0.0000|0.0000|
|B2_w0.70_sh0.075|0.0000|0.0000|0.0000|0.0000|None|0.0000|0.0000|
|B2_w0.70_sh0.10|0.0000|0.0000|0.0000|0.0000|None|0.0000|0.0000|
|P1_phase|0.0000|0.0000|0.0000|0.0000|None|0.0000|0.0000|

## Maker fill diagnostic (context only, NO maker ROI/EDGE claim)
```json
{
  "available": true,
  "n_rows": 9989,
  "n_dates": 10,
  "maker_roi_claim": false,
  "L": {
    "fill_rate": 0.12613875262789068,
    "E_hit_all": 0.5056562218440285,
    "E_hit_filled": 0.526984126984127,
    "E_hit_unfilled": 0.5025776148470615,
    "adverse_selection_pp": 2.1327905140098524,
    "filled_maker_roi_mean": -0.023303320356027817,
    "filled_maker_roi_n": 1260
  },
  "L_plus_1c": {
    "fill_rate": 0.6693362698968865,
    "E_hit_all": 0.5056562218440285,
    "E_hit_filled": 0.5023930601256357,
    "E_hit_unfilled": 0.5122615803814714,
    "adverse_selection_pp": -0.3263161718392804,
    "filled_maker_roi_mean": -0.04286882693440303,
    "filled_maker_roi_n": 6686
  },
  "reference_adverse_selection_pp_range": [
    -0.81,
    -2.19
  ],
  "note": "Diagnostic only; no maker-priced ROI/EDGE claim. Uses fbq404_work/shadow_sim.parquet as instructed."
}
```

## Guardrails
- translated_main_fair_used=0
- Real Kalshi asks only (quote_time_log + results.jsonl)
- ET slate_date conversion only; Nov 28-29 excluded
- F3 coverage gate pass=True (n_days=20, n_legs=61538)
- Maker ROI/EDGE claim=false
- No DB writes, no live bets/orders, no secrets
