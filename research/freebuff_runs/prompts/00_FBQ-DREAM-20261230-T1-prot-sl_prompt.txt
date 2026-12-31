# 00_FBQ-DREAM-20261230-T1-prot-slice-veto-reprice: PROT-slice veto/reprice on Kalshi high-price legs (chronological walk-forward)

**Auto-queued by:** `research/dreamer/nightly_dreamer.py` (dream pass 2026-12-30 PT, top next-day test).  
**Owners:** **Devon (Builder)** — build the isolated prototype and run the backtest. **Maya (Red-Team Auditor)** — red-team for leakage, exact fees, multiplicity, and maker adverse selection before any promotion.

## Objective / Hypothesis
The PROT-protected leg slice is overpriced: over the last 7d n=733 legs hit 0.8226 vs ask-implied price ~0.881 while flags show hit_rate_significantly_below_price, cumulative_surplus_leakage. Hypothesis: a pre-registered veto or probability haircut on this slice improves fee-adjusted EV vs taking all legs, out-of-sample.

Evidence feeding this spec: research/loss_autopsy/feature_improvement_queue.jsonl slice kalshi/PROT (id 0731a3db8fef8315, severity high); research/loss_autopsy/postmortems/postmortem_latest.md; master audit: 0 certified forward real-fee winners.

## Data & Fixed Split
Data: research/model_continuous/quote_time_log/log/*.parquet (ET slate_date via America/New_York, 15+ dates / 23k+ legs from quote_time_log + results.jsonl); research/freebuff_runs/_fbq711_work/f3_panel.parquet; research/loss_autopsy/counterfactuals_all.jsonl; read-only data/real_kalshi_combos.jsonl for ticket post-mortems only.

Fixed split: Derive/train slice stats through 2026-12-12; walk-forward test 2026-12-13..2026-12-26 ET (max_date <= 2026-12-26; Dec 27+ holdout sealed).

## Output Artifacts
research/freebuff_runs/dream_h1_prot_slice_veto_reprice.md, research/freebuff_runs/dream_h1_prot_slice_veto_reprice.json, per-row predictions CSV research/freebuff_runs/dream_h1_prot_slice_veto_reprice_preds.csv (delete after frozen_evaluator.py per disk hygiene).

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
