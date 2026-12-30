# 00_FBQ-CLONE-20261228-2148-ee2-5-axis-extrapolation-sweep: EE² 5-axis extrapolation: push every live survivor across all sports, periods, mirrors, and the full stack

**Auto-queued by:** `research/ops/blaine_clone_247.py` (Blaine-Clone cycle 7, 2026-12-28T21:48:59-0800).
**Owners:** Devon (Builder) + Maya (Red-Team) + Sora (Roadmap).
**Blaine DNA basis:** EE² across everything.

## Objective / Hypothesis
Every surviving or near-miss mechanism in `hypothesis_families.jsonl` and recent reports generalizes along five axes — horizontal (6 sports, 1Q/1H/1P/F5, YES+NO), vertical (data->sim->calibration->RFQ->cash-out->audit), mirror/inverse, second-order book reaction, self-compounding 24/7 loop — and at least one axis yields a new fee-adjusted forward OOS t >= 3.0 edge.

Test plan: Pick the top 3 live mechanisms from the ledger; enumerate their 5-axis extrapolations (<= 60 formal cells with family-level FDR accounting); test on multi-date Dec-2026 F3 real asks with exact fees; retire dead cells in the ledger; no translated_main_fair; maker claims require fill-conditional adverse-selection simulation.

### Fleet state at queue time
- Freebuff queue: 18 pending prompt files, 22 queued items, min target 20
- Agent37: queue 0, status running, active 3, balance <redacted>, estimated spend $4.25072329
- DAEX: queue 2, active lanes 2/5, harvest 1

### Executive push from the Blaine-Clone
- PUSH: Freebuff queue thin (18 < target 20): fill it with big-vision EE² directives — think 1000x, not 5-idea nibbling.
- PUSH: PAPER_TEST_READY has 0 approved candidates: push Maya+Devon to convert near-misses after real-fee red-team.
- PUSH: Queued directives look too small (no 1000x/EE²/million-scale keywords): push the fleet to think 1000x.
Do not test 5 small things; extrapolate the winner along all 5 EE² axes at million-scale sweep.

## Data & Fixed Split
Data: research/model_continuous/quote_time_log/log/*.parquet; research/freebuff_runs/_fbq711_work/f3_panel.parquet; research/freebuff_runs/fbq795_work/f3_panel.parquet; research/freebuff_runs/fbq404_work/shadow_sim.parquet (maker sim input); data/real_kalshi_combos.jsonl (read-only ticket post-mortems only, never an ROI panel alone); research/live_tracker/latest.json; research/freebuff_runs/experiment_log.jsonl.

Fixed split: fixed chronological walk-forward: calibrate/train on data through 2026-12-02; evaluate on 2026-12-03..2026-12-26 ET (max_date <= 2026-12-26; Dec 27+ and Dec 28-Feb 25 holdout sealed); ET `slate_date` joins only.

## Output Artifacts
- Report: research/freebuff_runs/clone_ee2-5-axis-extrapolation-sweep.md
- Metrics JSON: research/freebuff_runs/clone_ee2-5-axis-extrapolation-sweep.json
- Per-row predictions for evaluator: research/freebuff_runs/clone_ee2-5-axis-extrapolation-sweep_preds.csv (delete after `frozen_evaluator.py` / `blind_recompute.py` per disk hygiene).

## Pass/Fail Gate
PASS (EDGE) only if pre-registered cells (<= 12) clear real-fee positive EV with date-clustered t >= 3.0, BH q <= 0.05, n >= 50, 95% bootstrap CI lower bound > 0, and `blind_recompute.py` exits PROMOTE_OK; otherwise NO EDGE / INCONCLUSIVE. Zero false positives: no promotion without Maya's 6-gate audit and real Blaine's explicit approval.

## Non-Negotiable Hard Limits (MUST OBEY)

- Read-only SQLite only via URI `file:<path>?mode=ro` if absolutely needed; NEVER touch `master.db`, `pm.db`, `snapshots.db`, `odds_hist.db`, `-wal`/`-shm`; prefer existing derived parquet/jsonl.
- Research & simulation only: never place/modify live orders or RFQs; never call trading APIs; never edit live models, recorders, port 8787, or running processes; never read or print credential files or API keys; no external messages.
- All new scripts/outputs inside `research/freebuff_runs/`; never overwrite a git-tracked report (`git ls-files --error-unmatch` first); local git commits only, never `git push`.
- Evaluation holdout seal: max evaluation slate date 2026-12-26 (Dec 27+ and Dec 28-Feb 25 holdout sealed).
- CoS-064 Guardrail 1: real-vig `consensus_main` or real Kalshi asks only; NEVER use `translated_main_fair` (fair == ask, zero-vig synthetic rows) for any ROI or EDGE claim.
- CoS-064 Guardrail 2: convert UTC timestamps to America/New_York ET `slate_date` before joining `quote_time_log` and box-score data; require full multi-date Dec-2026 F3 coverage (15+ ET dates, 23k+ legs from `quote_time_log` + `results.jsonl`), never single-date `real_kalshi_combos.jsonl` alone.
- CoS-064 Guardrail 3: any maker-priced ROI/EDGE claim must run `research/freebuff_runs/maker_fill_simulator.py` (available copy: `research/freebuff_runs/fbq667_work/maker_fill_simulator.py`) against `research/freebuff_runs/fbq404_work/shadow_sim.parquet` (raw `shadow_quotes.db` was offloaded by Backup Bot) for fill-conditional adverse-selection simulation (`E[y | ask_crosses_bid_pretip]`, strict `min ask <= L` at bid and bid+1c) so fill adverse selection (-0.81pp to -2.19pp) is priced in.
- CoS-108: offload heavy Python compute to Agent37 Tier 2 (`research/agent37_fleet/agent37_runner.py run-batch ...`) and keep local Python lightweight (<512 MB RAM); read concise JSON summaries only.
- Disk hygiene: delete intermediate prediction dumps (`*_preds.csv`, `*_predictions.parquet`, `*_oos_predictions.parquet`, etc.) after `frozen_evaluator.py` / `blind_recompute.py`; keep compact eval JSONs, report, and scripts only; never delete shared input parquets (`fs_*.parquet`, `ncaab_legs.parquet`, etc.).
- Blaine hard boundary: this directive drives research, simulation, sandboxes, and bottleneck fixes only; no live promotion without real Blaine's explicit approval.


## Red-Team Checklist (Maya)
- [ ] Chronological split clean; no post-tip or holdout leakage (ET `slate_date` joins only).
- [ ] Exact Kalshi fee `ceil(0.07*p*(1-p)*100)/100` and RFQ/maker fill assumptions re-checked from raw quotes.
- [ ] Multiplicity controlled (pre-registered cells, BH q <= 0.05); every variant logged.
- [ ] `frozen_evaluator.py` / `blind_recompute.py` rerun before any promote; raw dumps deleted.
- [ ] Hard human boundary respected: research only, no live bets/code/DBs/external messages.
