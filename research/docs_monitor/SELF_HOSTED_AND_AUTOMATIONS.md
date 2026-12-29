# Self-Hosted Worker, Cloud Agent Automations & Multi-Repo Map (GB-120)

Written 2026-12-23 ~8:10 PM PT from the Grok Build docs (My Machines, Self-Hosted Machines, Automations, Access other repositories).
Zero live betting wiring. Nothing here places, cancels, or modifies bets. Nothing was pushed.

## 0. Current state (checked on the shared box)

| Item | Finding |
|---|---|
| `cursor-agent` on the box | **Not installed** (`cursor-agent: command not found`). Not needed on the box; it is installed on Blaine's Mac. |
| `/workspace/master-betting` remotes | **None.** `git remote -v` is empty, branch `master`. The repo exists only on the box (`.git` pack ~3.8 GiB). **No GitHub repo named `master-betting` exists** under `blainemt`. |
| `/workspace/betting-streamlit` remote | `origin https://github.com/blainemt/betting-streamlit.git` (**public**). Live tracker, refreshed by auto-commits. |
| `mlbbm` | `https://github.com/blainemt/mlbbm` (**private**). Local checkout is on the Mac at `/Users/blainetanner/Developer/mlbbm`; not present on the box. Treat as read-only / do not touch if dirty. |
| Box capacity | 15 GiB RAM, 0 swap, 8 vCPU. Heavy 50k-draw sims compete with `app.py`, the recorder, and Freebuff slots. |

**Blocker for cloud automations on `master-betting`:** Cloud Agents and Automations clone from a hosted Git remote. `master-betting` has none, so the two automations below can only act on `master-betting` code after one of these happens:
1. Blaine creates a **private** GitHub repo (e.g. `blainemt/master-betting`) and pushes it. Pushing is his call; we never push. The 3.8 GiB history may need a shallow/fresh export or Git LFS review first.
2. Or run the nightly job on a **My Machines** worker (`blaine-mac`) that has a copy of `master-betting`, or keep running it locally on the box via cron/systemd (free, no Cloud Agent needed).
3. Or mirror only the research/simulator subset into a small private repo.

Until then, the automations can target `betting-streamlit` (e.g. the tracker's data/publish pipeline) but not the model code.

## 1. Mac setup: connect Blaine's Mac as a My Machines worker

How it works: the worker opens an **outbound** HTTPS connection to Grok Build. The agent loop runs in the cloud, but terminal commands and file edits run on the Mac. No inbound ports, no firewall changes. The Mac keeps its own tools, Python env, and local data.

Run this one block in Terminal on the Mac:

```bash
# 1. Install the Cursor CLI (provides cursor-agent)
curl https://cursor.com/install -fsS | bash
export PATH="$HOME/.local/bin:$PATH"   # if cursor-agent is not found afterwards
cursor-agent --version

# 2. Sign in with the same account used in the Grok Build web app (browser login)
cursor-agent login

# 3. Check the checkout exists (and note whether it is dirty; do not modify it)
ls -d /Users/blainetanner/Developer/mlbbm && git -C /Users/blainetanner/Developer/mlbbm status --short | head

# 4. Optional: confirm Python deps for the sims
python3 -c "import numpy, duckdb; print(numpy.__version__, duckdb.__version__)"

# 5. Start the long-lived worker named blaine-mac
#    Add more --worker-dir lines for other checkouts you want reachable
#    (e.g. a master-betting copy) — each path must exist.
cursor-agent worker \
  --name "blaine-mac" \
  --worker-dir /Users/blainetanner/Developer/mlbbm \
  start

# Troubleshooting / preflight (auth, repo labels, visibility):
# cursor-agent worker debug
```

Keep the Terminal window open (or run it under `caffeinate -i` / a launchd agent so the Mac does not sleep). Then in the **Grok Build web app**, open the "Run in" menu next to the composer and pick **blaine-mac** under My Machines.

Notes:
- Worker credentials must be personal (browser login or personal user API key). Service-account keys only start pool workers.
- Each worker directory's Git remote is registered as routing metadata. `mlbbm` has one; a `master-betting` copy with no remote will not be matched by repo-based triggers but is still usable from a task started on the machine.
- A machine-targeted agent gets **one** repo. Multi-repo runs on self-hosted machines need an any-repo pool.
- Outbound hosts needed: `api2.cursor.sh`, `api2direct.cursor.sh`, `api3.cursor.sh`, `downloads.cursor.com`, `agent-stores.s3.us-east-1.amazonaws.com`, `cloud-agent-artifacts.s3.us-east-1.amazonaws.com`.
- Heavy local work (50k-draw vectorized NumPy sims, DuckDB sweeps, nightly retrains) costs zero AI tokens once the scripts exist; the agent only writes and evaluates them.
- Safety: the worker gives agents shell access to the Mac as Blaine's user. Scope tasks to research folders and keep `mlbbm` read-only if it has local changes.

## 2. Cloud Agent Automations

Create in Grok Build web app -> Agents Window -> **Automations** (or `/automate`). For cron/webhook triggers the default is **no repository**, so explicitly pick the repository (or a multi-repo environment) or the run cannot edit code or open PRs. Automations bill as cloud-agent usage.

The docs do not state which timezone cron uses. Enter `30 3 * * *` first and check the first run's timestamp; if runs land at 3:30 UTC (7:30 PM PT), switch to UTC: `30 11 * * *` during PST (UTC-8) and `30 10 * * *` during PDT (UTC-7).

### (a) Nightly Isolated Simulator Calibration & Continuous-Learning Retrain

- **Name:** Nightly sim calibration + continuous-learning retrain
- **Trigger:** Scheduled, cron `30 3 * * *` (3:30 AM PT, after all games settle)
- **Run on:** Managed isolated Cloud VM (not the shared box)
- **Repositories:** `master-betting` (blocked until it has a private remote; see section 0). Optionally a multi-repo environment with `betting-streamlit` if the run should refresh exported tracker metrics.
- **Tools:** Open pull request (default). No Slack, no betting tools.

Prompt (paste as-is):

```text
Nightly research job for the betting model. RESEARCH ONLY.

Hard rules:
- Zero live betting wiring: never place, cancel, or modify orders; never call Kalshi/Dabble/PrizePicks order endpoints; never change scripts/place_combo.py or any live-placement config.
- Never push to main/master. Work on a new branch nightly/<YYYY-MM-DD> and open a PR only if the gate below passes.
- All heavy compute runs locally in Python, NumPy, and DuckDB (free). Do not call paid APIs.
- Do not touch the mlbbm checkout if it has uncommitted changes.

Steps:
1. Build/refresh the nightly full-board dataset: every line on the board for yesterday's slate (not only legs we bet), from research/model_continuous/quote_time_log, research/forward_tracker/results.jsonl, and research/line_movement/shadow_logger/shadow_quotes.db (read-only). Join final outcomes.
2. Attribution: for every line, label HIT/MISS on each side and tag causes symmetrically (minutes/blowout, foul trouble, OT, injury/usage redistribution, pace, physicality/size, shooting variance, coach rotation, scheme/shot diet, rest/travel, stakes, line movement). Write to research/continuous_learning/nightly/<date>/.
3. Run the joint game simulator (50,000 draws per game; also the quasi-MC/Sobol, importance-sampling, Markov possession, exact discrete convolution, and analog block-bootstrap variants if present) and score calibration against realized box scores: log loss, Brier, PIT/coverage of tails, alt-rung hit rates for YES floors and extreme NO ceilings.
4. Retrain the continuous-learning model walk-forward on full seasons (2023-24, 2024-25, 2025-26, 2026-27 YTD). Short recent windows are a secondary sanity check only.
5. Gate for a PR (all must hold out-of-sample):
   - Improvement vs the current production baseline on log loss and Brier in every WF fold, or in all but one with no fold worse by more than noise.
   - Game- and date-clustered bootstrap 95% CIs (B=1,000) exclude zero.
   - Benjamini-Hochberg and Holm adjusted q <= 0.05 across all variants tried tonight.
   - Tail safety: bust rate on >=90% legs does not increase; no regression on real-ask Kalshi evaluation (realized - ask, taker ROI with exact ceil fees) where asks exist. Never use synthetic translated_main_fair asks for ROI.
   - Tests pass.
6. If the gate passes: open a PR titled "nightly retrain <date>: <summary>" with a table of fold metrics, CIs, q-values, and tail-bust deltas. Do not merge.
   If it fails: open no PR; commit the nightly report to the branch only if useful, and record why in research/continuous_learning/nightly/<date>/REPORT.md.
7. Final message: PASS/FAIL, key metrics vs baseline, PR link if any, and the top 3 new miss/hit causes.
```

### (b) Scraper / Parser Self-Healing Automation

- **Name:** Data capture self-healing
- **Triggers:**
  - Webhook: after saving, copy the webhook URL and click "Generate auth header". A capture monitor POSTs on failure:
    ```bash
    curl --request POST \
      --url https://api2.cursor.sh/automations/webhook/YOUR_AUTOMATION_ID \
      --header 'Authorization: Bearer YOUR_WEBHOOK_API_KEY' \
      --header 'Content-Type: application/json' \
      --data '{ "context": "Capture failure: <script> exit <code> at <PT time>; log tail: <...>" }'
    ```
    The webhook API key is a secret; store it in the box environment, never commit it.
  - Scheduled weekly audit: `0 9 * * 1` (Mondays 9:00 AM PT).
  - Optional GitHub: CI completed / Workflow run completed, if capture checks are added to a repo.
- **Repositories:** `master-betting` capture scripts (`scripts/capture_game_lines.py`, `scripts/*capture*`, `scripts/*refresh*`, `research/model_continuous/quote_time_log/`) once it has a remote; `betting-streamlit` for `export_snapshot.py` / `publish*.sh` failures.

Prompt (paste as-is):

```text
Diagnose and repair a data capture/parsing failure. RESEARCH/DATA ONLY.

Hard rules:
- Zero live betting wiring: never place, cancel, or modify orders or touch placement scripts.
- Never push to main/master; fix on a branch and open a PR. Do not delete or rewrite captured historical data.
- Prefer free plain HTTP fetches; do not add paid API usage.

Steps:
1. Read the webhook context (script, exit code, time, log tail). For the weekly audit, scan recent capture logs and outputs for failures, empty files, schema drift, stale timestamps, and row-count drops > 50% vs the trailing 7-day median.
2. Reproduce the failure locally. Identify root cause: site/API layout change, auth/rate limit, network, schema change, parser bug, lock/disk issue.
3. If the source changed: update the parser with a fixture from the new response and add a regression test. If transient (network/rate limit/lock): do not change code; report it.
4. Validate: rerun the capture in dry-run/output-to-temp mode, confirm non-empty, schema-valid output, and run existing tests.
5. If fixed and validated: open a PR "self-heal: <script> <cause>" with root cause, diff summary, and validation output. If not fixable safely: open no PR and report the blocker.
6. Final message: failure, root cause, fix or blocker, PR link if any.
```

## 3. Multi-repo access map

| Repo | URL | Visibility | On box | Role |
|---|---|---|---|---|
| master-betting | **none (local only)** | n/a | `/workspace/master-betting` | Model, sims, research, capture scripts, trackers |
| betting-streamlit | https://github.com/blainemt/betting-streamlit | public | `/workspace/betting-streamlit` | Read-only Streamlit + static live tracker (`docs/`) |
| mlbbm | https://github.com/blainemt/mlbbm | private | Mac only: `/Users/blainetanner/Developer/mlbbm` | MLB local research app (safe-local, no live wagering) |

How Cloud Agents span repos:
- **Multi-repo environment:** when creating an automation or cloud environment, choose "Multi-repo environment" and select the repos (or reuse a saved environment). The agent checks out all of them and can change several in one run, e.g. update model output in `master-betting` and the tracker export in `betting-streamlit`.
- **Access other repositories on demand:** a Cloud Agent or Project that needs another repo asks for access; repos are allowed automatically when Blaine can push to them. Access lasts for that agent/project until removed (visible in the "Run on" menu).
- **Self-hosted:** on My Machines, register several roots by repeating `--worker-dir`. A machine-targeted agent still gets one repo; multi-repo self-hosted runs need an any-repo pool (`--clone-git-repos` checks out all environment repos).
- `master-betting` cannot join a multi-repo environment until it has a hosted remote (section 0).

## 4. Ready vs needs Blaine

Ready now (done on the box):
- This playbook, with the Mac command block and both automation specs.

Needs Blaine's Mac terminal:
- Install `cursor-agent`, `cursor-agent login` (browser), start `blaine-mac`, keep it running.

Needs Grok Build web UI:
- Pick `blaine-mac` under My Machines for runs.
- Create the two automations, select repositories explicitly, generate the webhook auth header for (b).

Decision needed (Blaine):
- Whether to create a private remote for `master-betting` (and push it). Without it, cloud automations cannot work on the model code.
