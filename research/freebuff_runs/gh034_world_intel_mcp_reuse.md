# GH-034: Reuse marc-shade/world-intel-mcp in master-betting

## Verdict

**NO EDGE** (EDGE=False, DEPLOYABLE_FIX=False).

- Promotion cells (n>=50, >=15 ET dates, post-fee ROI>0 with both date & game CI lower bound>0, BH<=0.05, real executable asks): **0**.
- Primary family: 4 tests, BH<=0.05: 0, min BH q=0.24.
- F3 Dec-2026 coverage gate: **True** (18 ET dates / 47,345 legs, 2026-12-03..2026-12-22).

## What was ported (marc-shade/world-intel-mcp, MIT)

| Source (MIT, reviewed) | Ported implementation |
|---|---|
| `analysis/` — `intel_macro_composite` (weighted multi-signal verdict) | Consensus leg probability = w*p_model + (1-w)*p_kalshi_market, w fit on 2024-25 by Brier |
| `sources/prediction.py` — `intel_prediction_compare` (cross-venue price gap / match confidence) | De-vigged Kalshi YES/NO pair (ask_yes/(ask_yes+ask_no)) as market-implied probability vs model p |
| `sources/prediction.py` — `intel_prediction_settled` (settled-market Brier per venue) | Settled-leg Brier / log-loss / ECE for consensus vs model p vs Kalshi mid, per fold |
| `history` — dated observation history / three dates | Strict chronological season walk-forward (fit 2024-25, test 2025-26), Dec-2026 forward panel; Nov 28-29 excluded |
| `analysis/` — `intel_lagged_connections` BH/FDR | Benjamini-Hochberg q-values across market_short x fold ROI cells |

Reusable module: `research/freebuff_runs/gh034_world_intel_mcp_reuse.py` (self-contained, local, lightweight).

## Data, folds and guardrails

- **Season fit/test (strict chronological):** `fs_parlay_oos_NBA.parquet` real-vig two-sided asks; fit 2024-25 (73,686 legs / 162 dates), test 2025-26 (87,508 legs / 160 dates). Median overround train 0.0684 / test 0.0673; blend weight on model p = 0.8000.
- **Dec-2026 forward panel:** `corr_legs.parquet` 22,739 legs / 16 ET dates (2026-12-01..2026-12-16); `f3_audit.parquet` real Kalshi asks (`ask_valid`) 47,345 rows / 18 ET dates. max_date <= 2026-12-26; Nov 28-29 excluded.
- **CoS-064 / compute guards:** zero translated_main_fair / synthetic-ask ROI rows, real-vig consensus and real Kalshi asks only; exact Kalshi taker fee `ceil(0.07*p*(1-p))*100/100`; no SQLite opened, no bets/APIs/secrets/live processes; no maker ROI claim; local Python lightweight (<512 MB RAM), small printed/JSON summaries only.

## 2025-26 OOS calibration (season fold)

| variant | Brier | dBrier vs model | dBrier vs Kalshi | log-loss | ECE |
|---|---:|---:|---:|---:|---:|
| consensus (w=0.80) | 0.23743 | -0.000046 | -0.000216 | 0.66744 | 0.00420 |
| model p (baseline) | 0.23748 | 0.00000 | -0.000169 | — | — |
| Kalshi de-vigged market | 0.23765 | +0.000169 | 0.00000 | — | — |

## 2025-26 OOS fee-adjusted ROI (exact Kalshi taker fee)

| variant | n | selected | ROI post-fee | date 95% CI | game 95% CI | hit_rate | mean_ask |
|---|---:|---:|---:|---|---|---:|---:|
| consensus | 87,508 | 100 | -0.03% | [-0.08%, +0.00%] | [-0.06%, -0.00%] | 0.42 | 0.535634 |
| model p | 87,508 | 245 | -0.05% | — | — | — | — |
| Kalshi de-vigged | 87,508 | 0 | +0.00% | — | — | — | — |

## Dec-2026 executable real-ask ROI (forward panel)

| panel | n | Brier | log-loss | ECE | ROI post-fee | selected |
|---|---:|---:|---:|---:|---:|---:|
| corr_legs | 22,739 | 0.15528 | 0.47759 | 0.01099 | -0.91% | 6,150 |
| f3_audit (real asks) | 47,345 | 0.13092 | 0.42146 | 0.00594 | -1.19% | 14,907 |

## Multiplicity (BH across market_short x fold ROI cells)

| cell | n | dates | ROI | pre-fee ROI | p (date boot) | BH q |
|---|---:|---:|---:|---:|---:|---:|
| `OOS_2025_26__NBA_assists` | 17,402 | 160 | -0.01% | -3.75% | 0.240 | 0.28 |
| `OOS_2025_26__NBA_points` | 33,552 | 160 | -0.05% | -31.89% | 0.280 | 0.28 |
| `OOS_2025_26__NBA_rebounds` | 21,810 | 160 | -0.02% | -16.58% | 0.240 | 0.28 |
| `OOS_2025_26__NBA_threes` | 14,744 | 160 | -0.02% | -17.29% | 0.060 | 0.24 |

## Limits and next steps

- world-intel-mcp is real-time global-intelligence / price-infrastructure software, not an outcome-prediction model; porting its consensus/composite technique adds a market-implied signal to the model probability but does not create a verified post-fee edge on these panels.
- All ROI is computed on real executable Kalshi asks with the exact taker fee; no translated fair (fair==ask) rows are used for any ROI or EDGE claim.
- No maker-priced ROI/EDGE claim is made, so the FBQ-400 fill-conditional adverse-selection simulator is not required for any claim.
- Next: obtain multi-season raw per-book open snapshots to extend the cross-venue consensus to >=15 ET dates across seasons; keep world-intel-mcp strictly as a read-only price-normalization / consensus utility.

## Reproducibility

- Seed 20261229; date/gid cluster bootstrap; local lightweight Python only (no Agent37 offload required for this small panel; MemAvailable stayed >= 3 GiB).
- Guardrails: no SQLite, no bets/APIs/secrets/live processes, no git push, no overwrite of git-tracked reports.
