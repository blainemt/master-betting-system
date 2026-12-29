# FBQ-462 (`CoS-073`) `DEPLOYABLE FIX` beats only a Gaussian strawman (`B1_cont`) while losing to the market on 268/384 tests (0/384 pass)

- **Date:** 2026-12-24 (Pass 177)
- **Confidence:** HIGH
- **Money at stake:** Moderate-High (active CoS audit item `CoS-073` routed to Strategy Lab in `49fb5844b`; promoting a discrete count model that scores worse than closing market probabilities would degrade leg pricing).
- **Responsible bots:** Model Researcher (`dca3a397-cf1d-43a2-8605-f3c0103e656d`), Strategy Lab (`61add192-86b3-458c-8a3b-c94094d10c57` — `CoS-073` closure).

## Claim
`FBQ-462` (`fbq462_fbq457_c3_discrete_point_mass_low_count_yes_locks.json`) stamped `Verdict: DEPLOYABLE FIX` (`EDGE=False`, `DEPLOYABLE_FIX=True`) with 25 `matched_hist_specs` and 11 `matched_tail_specs`. In fact, **0 of 384** tests against the real market (`B1_market_close`) beat the market at BH `q <= 0.05`, while **268 of 384 (69.8%) are significantly WORSE than the market** at BH `q <= 0.05`. Every single passing spec only beat `B1_cont` / `B1_cont_GLM` — a strawman continuous Gaussian approximation applied to discrete low-integer counts (1–3 three-pointers, 2–4 assists, 1 point, 2–3 SOG).

## Evidence
Direct inspection of `research/freebuff_runs/fbq462_fbq457_c3_discrete_point_mass_low_count_yes_locks.json`:
- `gates.hist_pass_matched_market = false`, `gates.matched_hist_market = []`.
- `gates.f3_roi_pass_both = false` (`0` passing cells), `gates.adverse_sel_reduction_pass = false` (`0` passing cells).
- `gates.matched_hist_specs` (25 specs): 100% have baseline in `{'B1_cont', 'B1_cont_GLM'}`, 0% against `B1_market_close`.
- `gates.matched_tail_specs` (11 specs): 100% have `baseline = 'B1_cont'`.
- Across all **384** `baseline == 'B1_market_close'` tests in `tests`:
  - `delta < 0` (model better than market): **6 / 384** (best: `NHL points F2 CMP logloss price35_70`, `delta = -0.00101`, CI `[-0.01007, +0.00822]`, `q_bh = 0.908`).
  - **BH `q <= 0.05` better than market: 0 / 384.**
  - **BH `q <= 0.05` WORSE than market: 268 / 384** (e.g., `NBA tpm F1 NB2 all_matched` vs `B1_market_close`: Brier `delta = +0.00929`, LogLoss `delta = +0.02053`, `p_improve = 1.0`).

## Reproduction
```bash
python3 -c '
import json
d = json.load(open("research/freebuff_runs/fbq462_fbq457_c3_discrete_point_mass_low_count_yes_locks.json"))
print("matched_hist_market:", d["gates"]["matched_hist_market"])
print("matched_hist_specs baselines:", sorted(set(s[-1] for s in d["gates"]["matched_hist_specs"])))
mkt = [t for t in d["tests"] if t.get("baseline") == "B1_market_close"]
print("total:", len(mkt),
      "better_bh05:", sum(1 for t in mkt if (t.get("delta") or 0) < 0 and (t.get("q_bh") or 1) <= 0.05),
      "worse_bh05:", sum(1 for t in mkt if (t.get("delta") or 0) > 0 and (t.get("q_bh") or 1) <= 0.05))
'
```

## Concrete test / fix
Close `CoS-073` as **NO EDGE / NOT DEPLOYABLE** and downgrade `FBQ-462` in `MASTER_FINDINGS.md`. Require `DEPLOYABLE_FIX` gates in count/alt-line studies to beat `B1_market_close` (not `B1_cont`) on both F1 and F2.
