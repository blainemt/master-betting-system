# Credential Map — Betting Company

Written Dec 30, 2026, ~10:45 PM PT (GB-223). **Names only. Never print, log, copy or commit a secret value.**
Secrets are environment variables injected into agent sessions on the shared box. Some long-running daemons were started from environments that lack some names (see audit below), so a lane that cannot see a name should report the **name** it is missing, never a value.

## Services and env var names
| Service | Env var names / access | Used for |
|---|---|---|
| Kalshi trading | `KALSHI_API_KEY_ID`, `KALSHI_PRIVATE_KEY` | Placing orders / RFQ accepts. **Bet Placer only.** Note: the stored PEM uses spaces where newlines belong; load it through the placer helper (`research/live_snipe/kq.py`), which normalizes it. |
| Kalshi read-only | `KALSHI_READONLY_API_KEY_ID`, `KALSHI_READONLY_PRIVATE_KEY` | Balances, positions, fills, market data for scouts, trackers, graders. Never place orders with these. |
| Odds API | `ODDS_API_KEY` | Sportsbook odds, lines, consensus. |
| DeepSeek | `DEEPSEEK_API_KEY` | Cheap research/failover LLM (`research/ops/deepseek_fallback_runner.py`). |
| OpenCode | `OPENCODE_API_KEY` | OpenCode research lane on the box (`research/freebuff_runs/opencode_daemon.py`). |
| Routine webhooks | `ROUTINE_WEBHOOK_SECRET_39FEC49F85C0`, `ROUTINE_WEBHOOK_SECRET_FCA28FB3EF3C` | Triggering scheduled routines. Ops only. |
| KenPom (+ CtG, BBall Index, Evolving Hockey, PFF) | Signed-in browser session; daily 6:15 AM PT paid-feed snapshot routine writes `data/_guardian_paid_feeds/`. No env var. | NCAAB tempo/efficiency, NBA pace, matchups. |
| Runpod | Runpod connector (no env var on the box) | Heavy compute until credit runs out. No top-ups. |
| Agent37 | Agent37 account via fleet daemon (`research/agent37_fleet/`, `research/freebuff_runs/fbq_agent37_247_work/`) | Heavy compute going forward. |
| DAEX | DAEX CLI/account on the box; model providers are signed in **on the DAEX cloud computers** (OpenCode Console key, Copilot, Claude) | Cloud research lanes. |
| Freebuff | Freebuff sessions on the box (no env var) | Research workers. |
| Claude Duet | Claude account, Duet promo credit | Research briefs handed off in Drive. |
| Google Drive | Google Drive connector | Weekly backup, docs, Duet queue. Never share folders. |
| GitHub | `gh` CLI login (account blainemt) | Daily private mirror at 2 AM PT. Local commits only otherwise; never push from task lanes. |

## By department and role
| Department / role | Needs | Must not use |
|---|---|---|
| **Bet Placer** (Trading) | `KALSHI_API_KEY_ID`, `KALSHI_PRIVATE_KEY` (placement); `ODDS_API_KEY` | — |
| Slate Planner, Pre-Flight Checker, Live Parlay Sniper (Trading) | `KALSHI_READONLY_*`, `ODDS_API_KEY` | Trading key |
| Kalshi Market Scout, Live Tracker (Trading) | `KALSHI_READONLY_*` | Trading key |
| Dabble Picks, Dabble Board Checker | `ODDS_API_KEY` | Kalshi trading key |
| Risk & Bankroll, Results & Grading, Loss Autopsy, Forward Tracker, Leg Provenance Checker (Risk) | `KALSHI_READONLY_*`, `ODDS_API_KEY` | Trading key |
| Pessimist, Blindspots (Risk / red team) | Read-only data; prepaid compute (Agent37, Freebuff, OpenCode `OPENCODE_API_KEY`, `DEEPSEEK_API_KEY`) | Trading key |
| Model Researcher and sport specialists, Right-Tail & Calibration, Matchup Engineer, Correlation Analyst, Live-Game Model (Modeling) | `ODDS_API_KEY`, `KALSHI_READONLY_*` (market data), paid-feed snapshots (KenPom etc.), Agent37 | Trading key |
| Injury & Lineup Watcher, Line Movement Watcher, Officials & Context | `ODDS_API_KEY`, `KALSHI_READONLY_*`, paid-feed snapshots | Trading key |
| Strategy Lab, Edge Scout, Ideas, Thinker, Web Research Scout, New Markets Scout (Research) | `DEEPSEEK_API_KEY`, `OPENCODE_API_KEY`, Freebuff, Agent37, `ODDS_API_KEY` | Trading key |
| Freebuff, Claude Bridge, Codex Manager (research workforce) | Freebuff sessions, `OPENCODE_API_KEY`, `DEEPSEEK_API_KEY`, Claude Duet | Trading key |
| Data Guardian (Data & Ops) | Paid-feed snapshots, `ODDS_API_KEY`, `KALSHI_READONLY_*` | Trading key |
| Backup | Google Drive connector | — |
| GitHub mirror (Ops) | `gh` login | — |
| Issues, Bugs | Fleet supervisor view; no betting credentials needed | Trading key |
| Runpod GPU Lead, Agent37 Fleet Lead, DAEX Cloud Lead | Runpod connector; Agent37 account; DAEX account and cloud-computer provider sign-ins | Trading key |
| Memory Keeper, Memory Auditor, Chief of Staff | Repo files, memory service | — |
| Grok Bot (COO) | Places bets: `KALSHI_API_KEY_ID`, `KALSHI_PRIVATE_KEY`; all read-only sources | — |

## Access audit — Dec 30, 2026, ~10:25–10:40 PM PT
No values were printed. Status codes and presence checks only.

| Credential / lane | Test | Result | Owner |
|---|---|---|---|
| Kalshi read-only | GET /portfolio/balance with `KALSHI_READONLY_*` | **Works** (HTTP 200) | Risk / scouts |
| Kalshi trading | GET /portfolio/balance with `KALSHI_API_KEY_ID`/`KALSHI_PRIVATE_KEY` via placer loader | **Works** (HTTP 200). A naive PEM loader fails on this key because the PEM is space-separated; use the placer helper. | Bet Placer |
| Kalshi read-only listener | `data/logs/kalshi_readonly_listener/listener.log` | **Works**; connected 10:30 PM PT. Two HTTP 403 websocket rejects at 12:35 and 1:06 AM PT, recovered. | Kalshi Market Scout |
| Odds API | /v4/sports quota check | **Works** (HTTP 200; ~2.94M requests remaining). Backfill job is stopped on its own phase cap, not auth. | Data Guardian |
| DeepSeek | GET /models | **Works** (HTTP 200). Failover runner is at its daily cap, not an auth failure. | Research |
| OpenCode (box) | GET opencode.ai/zen/v1/models | **Works** (HTTP 200, 144 models). Daemon running jobs. | Freebuff / OpenCode lane |
| KenPom | Paid-feed refresh status 10:06 PM PT | **Works**; snapshot for 2026-12-30 present (captured 6:39 AM PT). CtG, BBall Index, Evolving Hockey, PFF also current for Dec 30. | Data Guardian |
| Agent37 | Daemon log | **Works**; balance ~$96.24, 5 active at 10:32 PM PT. No auth errors. | Agent37 Fleet Lead |
| Runpod | Fleet health 10:30 PM PT | **Works / reachable**, job running; credit nearly used, no top-up. | Runpod GPU Lead |
| Freebuff | nonstop daemon log | **Works**; 4 active workers, launching jobs. No auth errors. | Freebuff |
| DAEX account | LANES.md 10:26 PM PT | **Works** (account CLI, cloud status). | DAEX Cloud Lead |
| DAEX lanes 4 and 5 (32 GB OpenCode/Claude chats) | `research/daex_cloud/daex_247_daemon.log` | **Failing auth**: "Reconnect this chat with an OpenCode Console key before sending." | **Blaine** (DAEX settings) |
| DAEX lanes 1–3 (small computers) | LANES.md | **Failing**: Claude, Codex, OpenCode and Copilot need sign-in on the cloud computers; OpenCode free models fail with "Turn on DAEX Free Models in DAEX first." Dispatches finish in 2–3 minutes with no result. | **Blaine** (DAEX sign-in) |
| Claude CLI workers | drain loop | Paused on purpose until Jan 6, 2027 (plan limit). Not an auth failure. | Claude Bridge |
| Claude Duet | usage pacing | Underused ($9.23 of $500 at 4:32 PM PT); briefs not started. Not an auth failure. | Claude Bridge |
| Google Drive | Connector search | **Works** | Backup |
| GitHub | `gh auth status` | **Works** (logged in as blainemt, repo scope) | Ops |

### Env visibility across processes
Checked process environments for variable **names** only. `KALSHI_READONLY_*` is present in the DAEX daemon, the read-only listener, the auto-grader and some Freebuff workers, but absent from the fleet supervisor and processes it starts (Agent37 daemon, OpenCode daemon, cash-out shadow, Claude workers). Those processes do have the trading key names and the Odds/DeepSeek/OpenCode names. No lane log showed a failure caused by the missing read-only names. Read-only jobs in those processes should use `KALSHI_READONLY_*` when present and public endpoints otherwise; they should not switch to the trading key. Restarting daemons to refresh env was not done here because live daemons are owned by Issues.

## Fixes made
- None to credentials or lane configs: every key that should work on the box works, and the failures are DAEX cloud-computer sign-ins only Blaine can do.
- Documented the trading-key PEM format quirk so lanes load it through the placer helper.

## Needs Blaine (sign-in only)
See [`BLAINE_SIGNIN_QUEUE.md`](BLAINE_SIGNIN_QUEUE.md).
