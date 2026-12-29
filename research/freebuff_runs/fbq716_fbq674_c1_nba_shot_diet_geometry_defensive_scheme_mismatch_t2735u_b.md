# FBQ-716: NBA Scheme & Shot-Diet Geometry

## Verdict
**NO EDGE (fail-closed)**

The supplied derived inputs support a causal tactical diagnostic, but not a promotion claim. `fs_nba_base.parquet` has no `consensus_main`; its `nv_over` field is explicitly treated as a non-ROI diagnostic proxy. The F3 results file has ticker/result/status only and cannot be joined to quote rows by game/player.

## Results
- Joined NBA assist rows: 18,195; tactical features: 25.
- F1/F2 diagnostic pooled rows: 12,048; model-minus-proxy Brier: 0.011249967570240549; model-minus-proxy log loss: 0.023279328008322442.
- F3 quote ET dates observed: 22; full quote/results join: **FAIL**.
- Clustered bootstrap, fee-adjusted ROI, and maker adverse-selection simulation: not run, because the required real-vig/F3 join is absent and no ROI claim is permitted.

## Mechanism
The candidate block uses prior-only tactical interaction and shot-diet geometry proxies: rim concentration/protection, three-point share/help rotation, assist rate/help rotation, and defensive allowance rates. This diagnostic cannot establish that the mechanism beats a real-vig close.

## Guardrails
No SQLite was opened. No synthetic ask ROI or EDGE claim was made. No live process, recorder, trading API, or secret was accessed.

## Artifacts
- `fbq716_fbq674_c1_nba_shot_diet_geometry_defensive_scheme_mismatch_t2735u_b.py`
- `fbq716_fbq674_c1_nba_shot_diet_geometry_defensive_scheme_mismatch_t2735u_b.json`
- `fbq716_fbq674_c1_nba_shot_diet_geometry_defensive_scheme_mismatch_t2735u_b_preds.csv`
