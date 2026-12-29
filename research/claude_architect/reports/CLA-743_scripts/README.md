# CLA-743 scripts

Post-mortem follow-through on the Dec 28 7:00 AM Chief of Staff sweep. All numbers came from inline `jq`. `python3` was refused by the runner, so `cla743_reuse_guard.py` has not been executed.

## Files

| File | What it is |
|---|---|
| `g743_raw.jsonl` | One row per combo ticker taken from the newest per-leg grade row (no `event` field, legs carry `outcome`) in `data/real_kalshi_combos.jsonl`. There are 604 tickers, and each has the date tokens of its legs. |
| `g743_clean.jsonl` | `g743_raw` with four filters applied: (1) drop any ticket with a leg dated 2026-12-27 or later (holdout); (2) drop tickets with an unfinalized leg; (3) drop tickets with a `cwbb` leg (outside the core 6 sports); (4) drop void legs. 571 tickets remain, 302 of them on Dec 1–26. |
| `g743_model.jsonl` | `cal_use` / `model_p` for each ticket-leg, used for the model-gap test. |
| `ftf743.jsonl` | Pre-seal `combo_fill` rows with `fill_to_fair` and `prebet_audit_verdict` (Dec 23–26). |
| `fills_dec.txt`, `graded.txt` | Coverage check: placed Dec tickets vs. tickets with leg-grade rows. |
| `cla743_reuse_guard.py` | Shadow prototype of G-REUSE plus the ledger label lint. **Not executed.** |

## Key definitions used in the jq programs

- A unique leg is the pair (`slate_date`, `market_ticker:side`). `m` is the number of Dec 1–26 tickets that carry that leg on that slate date.
- `a` is the `side_ask` on the first copy of the leg (the mean and minimum across copies were also tested). `y` is 1 for a hit and 0 for a miss.
- Class: PROT_{side} if the series name contains PROT; GAME / SPREAD / TOTAL from the series name; otherwise PROP_{side}. Ask band: <85, 85–89, 90–95, 96+.
- Stratified reuse effect D: inside each class×band cell with at least 20 legs where m ≤ 3, take each leg with m ≥ 4, compute its residual r = (y − a) − mean(y − a over the m ≤ 3 legs of the cell), and average r over all such legs. The clustered SE is sqrt(sum over games of (sum of r)^2) / N.
- Placebo: inside each (date, cell), sort the legs by the reversed ticker string and rotate the `hi` flag by floor(n/2).
