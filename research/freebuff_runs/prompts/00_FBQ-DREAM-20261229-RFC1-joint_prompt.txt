# 00_FBQ-DREAM-20261229-RFC1-joint-gamescript-sim: Prototype + isolated benchmark: Joint Game-Script Simulation Layer (minutes x pace x blowout hazard x foul trouble)

**Auto-queued by:** `research/dreamer/nightly_dreamer.py` (dream pass 2026-12-29 PT, architectural RFC prototype (RFC-DREAM-20261229-01)).  
**Owners:** **Devon (Builder)** — build the isolated prototype and run the backtest. **Maya (Red-Team Auditor)** — red-team for leakage, exact fees, multiplicity, and maker adverse selection before any promotion.

## Objective / Hypothesis
Prototype RFC-DREAM-20261229-01 in isolation and run its pre-registered benchmark. Problem: Repeated threshold tweaks (blowout filters, margin cutoffs, spread gates) each patch one piece of the same game-script process; small marginal gains fail OOS.

Evidence feeding this spec: No shared joint simulator: prop models take point estimates of minutes/pace and ignore their dependence. Evidence: recent report failure tags: multiplicity_failure=390, fee_drag=375, maker_adverse_selection=253, rfq_premium_haircut=140; experiment_log last 14d rows=23749 invalid_fee=1798 discard=12152 keep=1119 paper_candidate=7; settled real tickets in window=207 win_rate=0.0435 net_pnl=-5.3032 roi=-0.008 GC-006 E2: blowout raises miss rate (11.22% vs 8.57%) but explains only ~9.2% of misses, while all spread/minute filters lose post-fee (-1.3% to -2.1%).

## Data & Fixed Split
Data: research/model_continuous/quote_time_log/log/*.parquet; research/freebuff_runs/_fbq711_work/f3_panel.parquet; research/freebuff_runs/fbq795_work/f3_panel.parquet; research/freebuff_runs/fbq404_work/shadow_sim.parquet; research/freebuff_runs/gc006_f3_coverage_audit.json; research/freebuff_runs/experiment_log.jsonl.

Fixed split: Fixed chronological split: build/calibrate on data through 2026-12-02; evaluate 2026-12-03..2026-12-26 ET (max_date <= 2026-12-26).

## Output Artifacts
research/freebuff_runs/dream_rfc_prototype_report.md, research/freebuff_runs/dream_rfc_prototype_results.json, prototype script(s) under research/freebuff_runs/dream_rfc_work/.

## Pass/Fail Gate
Pass/Fail: Prototype on NBA Dec-2026 real-ask F3 panel (`_fbq711_work/f3_panel.parquet`) via Agent37. PASS if OOS Brier improves >= 0.002 with date-cluster CI excluding 0 at the fee-neutral gate on 2026-12-03..2026-12-26.

## Non-Negotiable Hard Limits (MUST OBEY)
- Read-only SQLite only via URI `file:<path>?mode=ro` if absolutely needed; NEVER touch `master.db`, `pm.db`, `snapshots.db`, `odds_hist.db`, `-wal`/`-shm`; prefer existing derived parquet/jsonl.
- Never place/modify live orders or RFQs; never call trading APIs; never read or print credential files or API keys.
- Never edit live models, recorders, port 8787, or running processes; never git push (local commits only and only if asked).
- Research only; all new scripts/outputs inside `research/freebuff_runs/`; evaluation slate dates max 2026-12-26 (Dec 27+ and Dec 28-Feb 25 holdout sealed); never overwrite a git-tracked report (`git ls-files --error-unmatch` first).
- CoS-064 Guardrail 1: real-vig `consensus_main` or real Kalshi asks only; NEVER use `translated_main_fair` (fair == ask, zero-vig synthetic rows) for any ROI or EDGE claim.
- CoS-064 Guardrail 2: convert UTC timestamps to America/New_York ET `slate_date` before joining `quote_time_log` and box-score data; require full multi-date Dec-2026 F3 coverage (15+ ET dates, 23k+ legs from `quote_time_log` + `results.jsonl`), never single-date `real_kalshi_combos.jsonl` alone.
- CoS-064 Guardrail 3: any maker-priced ROI/EDGE claim must run `research/freebuff_runs/maker_fill_simulator.py` against `research/freebuff_runs/fbq404_work/shadow_sim.parquet` (raw `shadow_quotes.db` was offloaded by Backup Bot) for fill-conditional adverse-selection simulation (`E[y | ask_crosses_bid_pretip]`, strict `min ask <= L` at bid and bid+1c) so fill adverse selection (-0.81pp to -2.19pp) is priced in.
- CoS-108: offload heavy Python compute to Agent37 Tier 2 (`research/agent37_fleet/agent37_runner.py run-batch ...`) and keep local Python lightweight (<512 MB RAM); read concise JSON summaries only.
- Disk hygiene: delete intermediate prediction dumps (`*_preds.csv`, `*_predictions.parquet`, etc.) after `frozen_evaluator.py` / `blind_recompute.py`; keep compact eval JSONs, report, and scripts only.

## Red-Team Checklist (Maya)
- [ ] Split is strictly chronological; no post-tip data or holdout leakage (ET slate_date joins only).
- [ ] Exact Kalshi fee and RFQ/maker fill assumptions re-checked from raw quotes.
- [ ] Multiplicity controlled (pre-registered cells, BH q <= 0.05).
- [ ] `frozen_evaluator.py` / `blind_recompute.py` rerun before any promote.

## Roles
Devon (Builder): prototype the isolated module and run the benchmark. Maya (Red-Team Auditor): verify no live code was edited, check leakage/fees/multiplicity, confirm real-ask/RFQ evidence.
