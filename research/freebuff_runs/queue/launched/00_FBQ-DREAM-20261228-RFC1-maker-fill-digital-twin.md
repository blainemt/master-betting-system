# 00_FBQ-DREAM-20261228-RFC1-maker-fill-digital-twin: Prototype + isolated benchmark: Maker-Fill Digital Twin: adverse-selection-priced shadow fills as first-class evaluator output

**Auto-queued by:** `research/dreamer/nightly_dreamer.py` (dream pass 2026-12-28 PT, architectural RFC prototype (RFC-DREAM-20261228-01)).  
**Owners:** **Devon (Builder)** — build the isolated prototype and run the backtest. **Maya (Red-Team Auditor)** — red-team for leakage, exact fees, multiplicity, and maker adverse selection before any promotion.

## Objective / Hypothesis
Prototype RFC-DREAM-20261228-01 in isolation and run its pre-registered benchmark. Problem: Maker studies quote ROI without fill probability or adverse selection, yet fills happen preferentially when informed flow crosses the bid.

Evidence feeding this spec: No shared fill simulator wired into the evaluator; raw shadow_quotes.db was offloaded, so studies must use shadow_sim.parquet or they skip the sim. Evidence: recent report failure tags: multiplicity_failure=377, fee_drag=333, maker_adverse_selection=298, rfq_premium_haircut=139; experiment_log last 14d rows=23395 invalid_fee=1798 discard=11801 keep=1117 paper_candidate=7; settled real tickets in window=207 win_rate=0.0435 net_pnl=-5.3032 roi=-0.008

## Data & Fixed Split
Data: research/model_continuous/quote_time_log/log/*.parquet; research/freebuff_runs/_fbq711_work/f3_panel.parquet; research/freebuff_runs/fbq795_work/f3_panel.parquet; research/freebuff_runs/fbq404_work/shadow_sim.parquet; research/freebuff_runs/gc006_f3_coverage_audit.json; research/freebuff_runs/experiment_log.jsonl.

Fixed split: Fixed chronological split: build/calibrate on data through 2026-12-02; evaluate 2026-12-03..2026-12-26 ET (max_date <= 2026-12-26).

## Output Artifacts
research/freebuff_runs/dream_rfc_prototype_report.md, research/freebuff_runs/dream_rfc_prototype_results.json, prototype script(s) under research/freebuff_runs/dream_rfc_work/.

## Pass/Fail Gate
Pass/Fail: Re-run FBQ-865 / GC-006 maker claims through the wrapper. PASS if fill-conditional EV reproduces the published -0.81pp..-2.19pp range within tolerance and every maker claim without the sim is flagged.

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
