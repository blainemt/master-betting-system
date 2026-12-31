# 00_FBQ-DREAM-20261230-C1-stale-quote-latency: Contrarian prototype: Second-scale stale-quote latency on alt thresholds

**Auto-queued by:** `research/dreamer/nightly_dreamer.py` (dream pass 2026-12-30 PT, contrarian prototype rank 1 (FIN-04, Financial / options math)).  
**Owners:** **Devon (Builder)** — build the isolated prototype and run the backtest. **Maya (Red-Team Auditor)** — red-team for leakage, exact fees, multiplicity, and maker adverse selection before any promotion.

## Objective / Hypothesis
Prior velocity studies binned by 30 minutes and found ~0%. The residual may be a seconds-scale stale quote on the alt threshold, not the slow main-line drift. Test: Latency arbitrage: sharp-book main-line moves propagate to Kalshi alt thresholds with a measurable lag; trade the stale opposite side only when the move is large relative to spread and fee.

Evidence feeding this spec: Invented by dream pass 2026-12-30 (score 2.745, evidence fit: coverage_join_gap, maker_adverse_selection); see research/dreamer/CONTRARIAN_BACKLOG.md.

## Data & Fixed Split
Data: research/runpod_gpu/batch19_build/data/book_game_snapshots_dec.parquet; research/model_continuous/quote_time_log/log/*.parquet

Fixed split: Fixed chronological split: fit/calibrate on data through 2026-12-02; walk-forward test 2026-12-03..2026-12-26 ET (max_date <= 2026-12-26; Dec 27+ holdout sealed).

## Output Artifacts
research/freebuff_runs/dream_c1_stale-quote-latency_report.md, research/freebuff_runs/dream_c1_stale-quote-latency_results.json, per-row predictions research/freebuff_runs/dream_c1_stale-quote-latency_preds.csv (delete after evaluation).

## Pass/Fail Gate
PASS (EDGE) only if pre-registered cells clear date-cluster t >= 3.0, BH q <= 0.05, n >= 50 with real-fee positive EV; otherwise NO EDGE / INCONCLUSIVE. KILL if net EV <= 0 or events < 30 (low power).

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

## Roles
Devon (Builder): prototype and test the mechanism in isolation. Maya (Red-Team Auditor): adversarial review for leakage, fees, multiplicity and maker adverse selection.
