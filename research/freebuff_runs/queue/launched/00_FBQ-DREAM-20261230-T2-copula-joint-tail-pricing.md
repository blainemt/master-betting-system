# 00_FBQ-DREAM-20261230-T2-copula-joint-tail-pricing: Copula joint-tail pricing for same-game pairs under the real RFQ envelope

**Auto-queued by:** `research/dreamer/nightly_dreamer.py` (dream pass 2026-12-30 PT, top next-day test).  
**Owners:** **Devon (Builder)** — build the isolated prototype and run the backtest. **Maya (Red-Team Auditor)** — red-team for leakage, exact fees, multiplicity, and maker adverse selection before any promotion.

## Objective / Hypothesis
A frozen empirical copula (tail dependence) beats the product of marginals for same-game pair legs, and keeps positive net EV after exact Kalshi fee + empirical RFQ premium/haircut on Dec-2026 F3 real asks.

Evidence feeding this spec: ALPHA_DIGEST top item 'Modeling the Joint Distribution of Box Score Statistics: A Gaussian Copula Approach' (score 8.49, concepts: copula, joint distribution); GC-006 E1 historical same-player lifts 1.05-1.62 vs realized F3 1.017-1.106, product-of-asks +0.96% but RFQ/haircut -10.2% to -15.0%; ledger positive_correlation_stacks dead-end 0.97, best forward t=2.14.

## Data & Fixed Split
Data: research/freebuff_runs/_fbq711_work/f3_panel.parquet; research/freebuff_runs/fbq795_work/f3_panel.parquet; research/runpod_gpu/batch16_build/data/fs_parlay_legs.parquet (outcomes only, never for ROI); research/freebuff_runs/fbq404_work/shadow_sim.parquet (maker sim input).

Fixed split: Fit copula on 2023-24..2025-26 outcomes only; freeze; test on Dec-2026 F3 real asks 2026-12-03..2026-12-26 (18 ET dates, 57,566 side-legs), max_date <= 2026-12-26.

## Output Artifacts
research/freebuff_runs/dream_h2_copula_joint_tail_pricing.md, research/freebuff_runs/dream_h2_copula_joint_tail_pricing.json, per-row predictions CSV research/freebuff_runs/dream_h2_copula_joint_tail_pricing_preds.csv (delete after evaluation).

## Pass/Fail Gate
PASS (EDGE) only if OOS net fee-adjusted EV > 0 with date-cluster 95% CI lower bound > 0, BH q <= 0.05 over <= 12 pre-registered cells, n >= 50, and blind_recompute.py exits PROMOTE_OK; otherwise NO EDGE / INCONCLUSIVE.

## Non-Negotiable Hard Limits (MUST OBEY)
- Read-only SQLite only via URI `file:<path>?mode=ro` if absolutely needed; NEVER touch `master.db`, `pm.db`, `snapshots.db`, `odds_hist.db`, `-wal`/`-shm`; prefer existing derived parquet/jsonl.
- Never place/modify live orders or RFQs; never call trading APIs; never read or print credential files or API keys.
- Never edit live models, recorders, port 8787, or running processes; never git push (local commits only and only if asked).
- Research only; all new scripts/outputs inside `research/freebuff_runs/`; evaluation slate dates max 2026-12-26 (Dec 27+ and Dec 28-Feb 25 holdout sealed); never overwrite a git-tracked report (`git ls-files --error-unmatch` first).
- CoS-064 Guardrail 1: real-vig `consensus_main` or real Kalshi asks only; NEVER use `translated_main_fair` (fair == ask, zero-vig synthetic rows) for any ROI or EDGE claim.
- CoS-064 Guardrail 2: convert UTC timestamps to America/New_York ET `slate_date` before joining `quote_time_log` and box-score data; require full multi-date Dec-2026 F3 coverage (15+ ET dates, 23k+ legs from `quote_time_log` + `results.jsonl`), never single-date `real_kalshi_combos.jsonl` alone.
- CoS-064 Guardrail 3: any maker-priced ROI/EDGE claim must run `research/freebuff_runs/maker_fill_simulator.py` against `research/freebuff_runs/fbq404_work/shadow_sim.parquet` (raw `shadow_quotes.db` was offloaded by Backup Bot) for fill-conditional adverse-selection simulation (`E[y | ask_crosses_bid_pretip]`, strict `min ask <= L` at bid and bid+1c) so fill adverse selection (-0.81pp to -2.19pp) is priced in.
- CoS-108: offload heavy Python compute to Runpod first until exhausted, then Agent37 only, via (`research/agent37_fleet/agent37_runner.py run-batch ...`) and keep local Python lightweight (<512 MB RAM); read concise JSON summaries only.
- Disk hygiene: delete intermediate prediction dumps (`*_preds.csv`, `*_predictions.parquet`, etc.) after `frozen_evaluator.py` / `blind_recompute.py`; keep compact eval JSONs, report, and scripts only.

## Red-Team Checklist (Maya)
- [ ] Split is strictly chronological; no post-tip data or holdout leakage (ET slate_date joins only).
- [ ] Exact Kalshi fee and RFQ/maker fill assumptions re-checked from raw quotes.
- [ ] Multiplicity controlled (pre-registered cells, BH q <= 0.05).
- [ ] `frozen_evaluator.py` / `blind_recompute.py` rerun before any promote.
