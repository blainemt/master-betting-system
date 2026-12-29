# START HERE - Weekly Recovery & Pickup Guide

Built {{NOW_PT}} from git commit {{COMMIT}}. Archive: {{ARCHIVE}} ({{ARCHIVE_MB}} MB, {{N_FILES}} files).

This folder is the weekly "pick it back up" kit for Blaine's master-betting system. If the computer (box) that runs it is ever replaced or files are lost, everything needed to restart the code, research and rules is here.

## 1. What is in this folder

| File | What it is |
|---|---|
| START HERE - Weekly Recovery & Pickup Guide (this doc) | Plain-English guide to the system and how to resume |
| MASTER_FINDINGS | Latest combined research findings from the Freebuff / OpenCode research runs |
| {{ARCHIVE}} | Compact snapshot of the repo: code, scripts, model code and configs, standing orders, research notes, Freebuff/OpenCode queue and studies, Dabble tracking files |
| MANIFEST.txt | Build date, git commit, file counts and sizes, what was left out and why |
| SHA256SUMS.txt | Checksums to confirm downloads are intact |

Left out on purpose: databases (master.db, odds_hist.db, pm.db, snapshots.db and WAL files), parquet/pickle files, logs, git history, caches, anything over 10 MB, and every secret or key file. Databases are backed up separately by the Backup bot into the Drive backup folders listed in section 7.
Note on data/real_kalshi_combos.jsonl (real Kalshi combo ticket log): {{COMBOS_NOTE}}.

## 2. What the system is

- **master-betting repo** at /workspace/master-betting: Python code for sports models (NBA, NFL, NHL, NCAAB and others), odds/line capture, calibration, parlay construction, grading and reporting.
- **Kalshi workflow**: parlays only, placed by the Bet Placer bot on its own judgment before games start, based on our own calibrated model probabilities (not Kalshi prices). Every ticket is logged with receipts and verified against the live Kalshi account after placing.
- **Dabble workflow**: 16-pick slips (Hedge or All-In) are prepared by the research bots and sent to Blaine about 30 minutes before the first game; Blaine places Dabble slips himself.
- **Live tracker**: research/live_tracker/compute.py refreshes each open Kalshi ticket and Dabble slip (chance to hit, alive/busted/settled, Dabble Hedge payout-by-hits tiers) and publishes to the public page https://blainemt.github.io/betting-streamlit/ via tracker_loop.sh.
- **Share folder**: the separate "Algo Pass Off" Drive folder holds a shareable daily briefing and code snapshot that Blaine shares himself.

## 3. Standing rules and hard limits (summary; full text in BLAINE_STANDING_ORDERS.md inside the archive)

- Money is always in plain dollars, never units. Tickets are $1 until the model is dialed in. Each round of new Kalshi bets uses only part of the bankroll.
- Parlays only. Bets come from our model. Every leg should be at least 80% on our calibrated model. Recheck injuries right before placing. Place early, before games start, never live.
- No deposits or withdrawals. No messages sent outside the team without Blaine.
- No unverified claims: an edge counts only after strict walk-forward out-of-sample testing, clustered confidence intervals, multiple-testing correction, enough days, and survival after fees and RFQ haircuts. Never fit on the evaluation window.
- Databases are read-only for research (open with ?mode=ro). Never touch master.db, odds_hist.db, pm.db, snapshots.db, WAL files, the recorder, kalshi_refresh_loop.sh, stall_watchdog, the :8787 app, forever2.sh, or live models.
- Git: commit locally only, never push.
- Never print, write or share secret values.
- Blaine's suggestions are ideas to test, not automatic rules. Keep researching nonstop and extrapolate from each finished result.

## 4. Active research engines (as of {{DATE}})

- **Freebuff nonstop daemon**: research/freebuff_runs/nonstop_daemon.py keeps up to 5 Freebuff sessions working the shared queue research/freebuff_runs/queue/ (queue.json plus FBQ-*.txt prompts).
- **OpenCode Go Plus paced daemon**: research/freebuff_runs/opencode_daemon.py with run_opencode.py pulls from the same queue with atomic claims. Usage is watched by opencode_usage.py against opencode_budget.json (holds new work when the rolling 5-hour, weekly or monthly usage gets high).
- **Local scheduler**: research/freebuff_runs/opencode_cron.py runs recurring ops jobs locally (pure Python/bash checks, plus a few budget-capped OpenCode jobs) without using Grok Bot.
- **Ideas, Strategy Lab, Assistant Coach loops**: Ideas adds FBQ-* hypotheses to the queue; Strategy Lab adds SLQ-* strategy experiments and writes deployable specs under research/freebuff_runs/specs/; Assistant Coach audits progress and logs to research/coaching/COACHING_LOG.md.
- Findings roll up into research/freebuff_runs/MASTER_FINDINGS.md (copied into this folder).

## 5. Active sport models and key scripts

- models/: nba.py, nfl.py, nhl.py and their *_coefficients.json, hierarchical and situational variants, game-line models (gamelines_certified.py, gamelines_empirical.py), props, calibration and backtest harness (harness.py, iterate.py).
- scripts/: capture, grading, scanning and reporting scripts.
- research/freebuff_runs/: full-season studies (full_season_*_edge.md), correlation, RFQ execution, reliability, calibration and Dabble Hedge EV studies, plus the queue.
- research/dabble_tracking/: Dabble board, slips, builders and results ledger.
- research/live_tracker/: live tracker compute and publishing.
- BLAINE_STANDING_ORDERS.md: the full standing orders.

## 6. How to rebuild and resume on a new box

1. Download {{ARCHIVE}}, MANIFEST.txt and SHA256SUMS.txt from this folder. Check them: run "sha256sum -c SHA256SUMS.txt".
2. Extract: "mkdir -p /workspace && zstd -dc {{ARCHIVE}} | tar -xf - -C /workspace". This creates /workspace/master-betting with the code and docs.
3. If git history is wanted, it is not in this kit; the code files themselves are complete for running. Larger database backups live in the Drive backup folders (section 7) and can be pulled back if needed.
4. Install Python 3.13 and packages the code imports (numpy, pandas, scikit-learn, scipy, zstandard, cryptography, requests). Install the zstd tool.
5. Restore secrets from the secret store / Vault as environment variables. They are never stored in this folder. Needed names:
   - the Kalshi API key id and the Kalshi private key (for reading the account and placing orders)
   - the OpenCode API key (for OpenCode Go Plus research workers)
   - the DeepSeek API key (optional)
   - the routine webhook secret
   - the Odds API key is no longer active (access ended Dec 8 2026); odds capture uses free plain fetches first and Firecrawl as fallback.
6. Read BLAINE_STANDING_ORDERS.md and MASTER_FINDINGS first.
7. Restart research: start the Freebuff nonstop daemon and the OpenCode daemon from research/freebuff_runs/, and the local scheduler opencode_cron.py. Check the queue in research/freebuff_runs/queue/queue.json for pending work.
8. Restart the live tracker loop so the public tracker page updates again.
9. Reconnect Google Drive for backups and this weekly kit.

## 7. Other backups in Google Drive (<redacted-email>)

- Master Betting Backups: full and incremental archives (latest full Nov 29 2026), plus "Master Betting App - Rebuild Guide".
- master-betting archive: cold archive, snapshot copies, raw data archives, box archive, and the Algo Pass Off share folder.
- master-betting-archive: older Nov 4-5 2026 capture and database archives.
- Sports-research-archive: NHL, NFL, MLBBM and sports-betting archives (Dec 7 2026).
- Blaine Memory Archive: frequent snapshots of standing orders, instructions and compliance notes.

## 8. Weekly update

This folder is refreshed every Sunday by rebuilding the kit with research/ops/weekly_recovery/build_recovery_kit.sh, checking the secret scan shows zero hits, and updating these files in place so the links stay the same.
