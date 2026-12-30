# 00_FBQ-DREAM-20261229-C1-minutes-vol-of-vol: Contrarian prototype: Volatility-of-volatility on player minutes

**Auto-queued by:** `research/dreamer/nightly_dreamer.py` (dream pass 2026-12-29 PT, contrarian prototype rank 1 (FIN-02, Financial / options math)).  
**Owners:** **Devon (Builder)** — build the isolated prototype and run the backtest. **Maya (Red-Team Auditor)** — red-team for leakage, exact fees, multiplicity, and maker adverse selection before any promotion.

## Objective / Hypothesis
The market prices alt lines off a point minutes projection; when minutes variance is high, deep-alt tails are systematically under/over-priced like options on a volatile underlying. Test: Price player minutes as a distribution (vol-of-vol) rather than a point estimate; high-dispersion games (doubtful tags, rotation churn, blowout risk) widen prop tails.

Evidence feeding this spec: Invented by dream pass 2026-12-29 (score 2.873, evidence fit: low_power_small_n, threshold_symptom_tuning, historical_to_realized_decay); see research/dreamer/CONTRARIAN_BACKLOG.md.

## Data & Fixed Split
Data: research/runpod_gpu/batch19_build/data/nba_box_player_games.parquet; research/model_continuous/quote_time_log/log/*.parquet; research/freebuff_runs/_fbq711_work/f3_panel.parquet

Fixed split: Fixed chronological split: fit/calibrate on data through 2026-12-02; walk-forward test 2026-12-03..2026-12-26 ET (max_date <= 2026-12-26; Dec 27+ holdout sealed).

## Output Artifacts
research/freebuff_runs/dream_c1_minutes-vol-of-vol_report.md, research/freebuff_runs/dream_c1_minutes-vol-of-vol_results.json, per-row predictions research/freebuff_runs/dream_c1_minutes-vol-of-vol_preds.csv (delete after evaluation).

## Pass/Fail Gate
PASS (EDGE) only if pre-registered cells clear date-cluster t >= 3.0, BH q <= 0.05, n >= 50 with real-fee positive EV; otherwise NO EDGE / INCONCLUSIVE. KILL if high-vol bucket does not beat price by a date-clustered t >= 2.5 after fee.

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
Devon (Builder): prototype and test the mechanism in isolation. Maya (Red-Team Auditor): adversarial review for leakage, fees, multiplicity and maker adverse selection.
