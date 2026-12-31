# 00_FBQ-CLONE-20261230-2349-prot-always-on-1000x-floor-engine: *PROT always on: protected 85-95% floors into a 1000x parlay ladder with ease

**Auto-queued by:** `research/ops/blaine_clone_247.py` (Blaine-Clone cycle 21, 2026-12-30T23:49:42-0800).
**Owners:** Devon (Builder) + Maya (Red-Team) + Kai (RFQ/Cash-Out).
**Blaine DNA basis:** *PROT always on + 1000x parlays with ease.

## Objective / Hypothesis
Kalshi `*PROT YES` player floors priced 85-95c have a lower bust rate and better joint survival than same-priced unprotected legs; a ladder of 50x/100x/250x/500x/1000x built only from calibrated `*PROT YES` floors plus positively correlated same-game legs beats the current ladder on fee-adjusted forward OOS hit rate and net EV.

Test plan: Build chronological walk-forward calibration (train <= 2026-12-02, test 2026-12-03..2026-12-26 ET) of `*PROT YES` floors vs unprotected controls; joint-simulate ladder survival at 50x-1000x; test real Kalshi asks with exact taker fee `ceil(0.07*p*(1-p)*100)/100`; check RFQ haircut; no naive independence.

### Fleet state at queue time
- Freebuff queue: 11 pending prompt files, 18 queued items, min target 20
- Agent37: queue 2, status running, active 3, balance <redacted>, estimated spend $15.95211872
- DAEX: queue 3, active lanes 0/5, harvest 1

### Executive push from the Blaine-Clone
- PUSH: Freebuff queue thin (11 < target 20): fill it with big-vision EE² directives — think 1000x, not 5-idea nibbling.
- PUSH: DAEX lanes idle with 3 queued tasks: push 32GB DAEX to drain.
- PUSH: PAPER_TEST_READY has 0 approved candidates: push Maya+Devon to convert near-misses after real-fee red-team.
- PUSH: Agent37 rolling 24h spend $5.7889 > $3.0/day discipline ceiling: throttle paid compute.
- PUSH: Queued directives look too small (no 1000x/EE²/million-scale keywords): push the fleet to think 1000x.
Stop nibbling single-leg ideas: build the full 1000x ladder ease engine across all 6 sports.

## Data & Fixed Split
Data: research/model_continuous/quote_time_log/log/*.parquet; research/freebuff_runs/_fbq711_work/f3_panel.parquet; research/freebuff_runs/fbq795_work/f3_panel.parquet; research/freebuff_runs/fbq404_work/shadow_sim.parquet (maker sim input); data/real_kalshi_combos.jsonl (read-only ticket post-mortems only, never an ROI panel alone); research/live_tracker/latest.json; research/freebuff_runs/experiment_log.jsonl.

Fixed split: fixed chronological walk-forward: calibrate/train on data through 2026-12-02; evaluate on 2026-12-03..2026-12-26 ET (max_date <= 2026-12-26; Dec 27+ and Dec 28-Feb 25 holdout sealed); ET `slate_date` joins only.

## Output Artifacts
- Report: research/freebuff_runs/clone_prot-always-on-1000x-floor-engine.md
- Metrics JSON: research/freebuff_runs/clone_prot-always-on-1000x-floor-engine.json
- Per-row predictions for evaluator: research/freebuff_runs/clone_prot-always-on-1000x-floor-engine_preds.csv (delete after `frozen_evaluator.py` / `blind_recompute.py` per disk hygiene).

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
