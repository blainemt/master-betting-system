# Four-platform documentation audit — Dec 26 2026 (~3:15 AM PT)

Scope: Claude Code / Claude Duet, OpenCode, Freebuff, Grok. Requested by Blaine at 3:08 AM PT Dec 26 2026:
"Read the Claude docs and make sure we're getting as much use out of it as possible as well as the OpenCode and Freebuff and grok docs and monitor them every week."

Guardrails observed: no database opened (master.db, pm.db, snapshots.db, -wal/-shm, box-store snaps), no recorder/:8787/live model touched, no secrets printed, local commit only (no push). Live auto-cash-out stays locked off.

Installed versions: Claude Code `2.1.337` (latest on npm: `2.1.358`), OpenCode `1.19.6` (latest), Freebuff `0.2.39` (latest).

## 1. Claude Code / Claude Duet

Sources: `claude --help`, `claude --version`, https://code.claude.com/docs/llms.txt, and the headless, model-config, CLI reference, sub-agents, worktrees, prompt-caching, hooks and changelog pages; Claude Duet announcement (https://claude.com/resources/articles/claude-duet).

Verified model routing on the installed CLI (1-turn probes, `modelUsage.canonicalModel` checked):

| `--model` value | Served model | Note |
|---|---|---|
| `fable` | `claude-fable-5-2` | Fable 5.2, the most capable tier |
| `opus` | `claude-opus-5-5` | matches the CLA-001 / CLA-000 run logs |
| `sonnet` | `claude-sonnet-5-5` | |
| `claude-sonnet-5-6` | `claude-sonnet-5-6` | works; CLI prints `[claude-code:unrecognized_model]` because 5.6 shipped in CLI 2.1.354 |
| `claude-opus-5-6` | `claude-opus-5-6` | same diagnostic; available without upgrading the CLI |

Other verified capabilities: `-p` headless, `--output-format json`, `--effort low|medium|high|xhigh|max` (all supported on Fable, Opus 4.7+, Sonnet 5+), `--fallback-model a,b` (primary retried each turn), `--append-system-prompt`, `--json-schema` structured output, `--max-budget-usd`, `--agents` custom subagents, `--worktree`, hooks via `--settings` (already used for the reports-only write guard), `--permission-prompts none`. Prompt cache writes on this subscription are 1-hour entries (`cacheCreationEphemeral1hInputTokens`), but each brief is an independent fresh session, so cross-run caching gives little here.

### Upgraded tonight
- `run_claude_architect.py`: per-brief model/effort routing. Precedence: CLI flag or env override > brief `model`/`effort` in `queue.json` > kind routing (audit/architecture/redesign → `fable` at `xhigh`; synthesis → `claude-sonnet-5-6` at `high`; other → `opus` at `high`). Adds `--fallback-model opus,sonnet` so a busy primary does not burn a paced slot. `--dry-run` prints the resolved route; `runs.jsonl` records the resolved model and effort.
- `queue.json`: CLA-002 and CLA-003 pinned to `fable`/`xhigh`, CLA-004 to `claude-sonnet-5-6`/`high`. **CLA-005 added** (priority 2, `redesign`, `fable`/`xhigh`, 80 turns): live-factor option-value Kalshi cash-out redesign covering continuation/option value via optimal stopping, live game state (foul trouble, blowout/bench risk, clock, pace, live injuries), correlated remaining legs, execution/fee/quote-floor realism, partial sales, big-upside protection ("never cash out early before a big-upside ticket can hit"), a plain-English HOLD/CONSIDER/CASH OUT explanation for manual monitoring, and shadow/replay promotion gates including the $35.60-vs-$375.71 case which must HOLD. Spec only; live stays locked.
- Order: CLA-002 (p2) → CLA-005 (p2, tie broken by id) → CLA-003 (p3) → CLA-004 (p4). Earlier queued briefs keep their place ahead of or beside the new one.
- README documents the routing.

### Not changed (and why)
- CLI upgrade 2.1.337 → 2.1.358: not needed for 5.6 access (verified), and an upgrade mid-overnight could change permission/hook behavior the runner depends on. Revisit on a Monday pass after a smoke test.
- Subagents / worktrees: briefs are read-only report writing; parallel subagents would multiply Max quota use without a clear gain. Worktrees matter only for writers.
- `--json-schema`: deliverables are long markdown reports; schema output adds nothing.
- Claude Duet: proactive agent on Opus 5.5, keeps working while away, Google Drive connector is the handoff path into `Claude_Duet_Betting_Research`. No CLI surface to tune; keep Gmail/Slack/Calendar disconnected as advised earlier.

## 2. OpenCode

Sources: `opencode --help`, `opencode run --help`, `opencode models [--verbose]`, https://opencode.ai/docs/llms.txt, Go plan, models, agents, CLI pages. Local config `~/.config/opencode/opencode.jsonc` only disables snapshots.

- Go Plus limits (docs): 5-hour limit = 20% of monthly allowance, weekly = 50% (resets Monday 00:00 UTC), monthly resets each billing cycle. When limited, docs say use a free model — which our tiering already does.
- `opencode run` already used headless with `--auto --format json -m`. `--variant` (reasoning effort) exists; Go models expose variants such as `high`/`max`. Not enabled globally: higher effort spends more of the shared Go Plus allowance per step, so it should be tried on a sample before adoption.
- Free catalog today: 8 usable `$0` models (deepseek-v4.1-flash-free, flint-v1.1-free, hy4-flash-free, iceman-free, mimo-v2.6-flash-free, muse-ember-1.1-free, nemotron-3.5-lightning-free, nemotron-3.5-super-vl-free) plus `opencode-go/iceman-contributor-free` (blocked by privacy setting). More than the "4 free fallback models" assumed earlier.

### Upgraded tonight
- `research/freebuff_runs/opencode_tiers.py`: removed `opencode/subq-savant-1.4-free` and `opencode-go/subq-savant-1.4-free` from `FREE_MODELS`. Neither is in today's `opencode models` catalog, and their Dec 26 01:33 AM PT attempts failed with "Unexpected server error" (fail_count 8 and 10). They are recorded in `FREE_MODELS_FAILED`. Takes effect on the next runner launch; running jobs are unaffected.

## 3. Freebuff

Sources: `freebuff --help` (login, doctor, `--continue`, `--cwd`, `--trust-agents`; no headless prompt flag and no model flag), https://freebuff.com/llms.txt, CLI and models docs.

- Freebuff picks the model per task by default; the CLI exposes no model selector, so the tmux-driven `run_freebuff.py` cannot pin a model. Default at full access is DeepSeek V4.1 Flash Fast.
- Concurrency: `nonstop_daemon.py` already targets the Pro ceiling of 7 slots with 1 slot of headroom for model_continuous. Seven `fb_*` tmux sessions were active during the audit.
- No safe high-ROI flag change found. Already maxed for our use.

## 4. Grok

- `https://docs.grok.com/llms.txt`: identical to the Dec 23 baseline except two lines where backticks lost their backslash escaping. No capability change.
- Release notes: newest item is December "Ramp limits" (sudden usage spikes can return 429 `slow_down`). Nothing that changes the betting/research workflow. Grok Bot routines, Pages and skills docs are unchanged in the index.

## 5. Baselines saved for the weekly Monday monitor

- `last_llms_txt.txt` — Grok docs index (refreshed)
- `grok_release_notes.md`
- `claude_code_llms_txt.txt`, `claude_code_changelog.md`
- `opencode_llms_txt.txt`, `opencode_models_catalog.txt` (`opencode models` output; catches free-model additions/removals)
- `freebuff_llms_txt.txt`

Monday check: diff each file against the fresh fetch, re-run `claude --version` / `opencode --version` / `freebuff --version`, re-probe model aliases if the Claude CLI changed, and diff `opencode models` for free-model churn.

## Top takeaways
1. Claude architecture/audit briefs now run on Fable 5.2 at `xhigh` instead of Opus 5.5 at `high`; synthesis runs on Sonnet 5.6.
2. Opus 5.6 and Sonnet 5.6 are reachable from CLI 2.1.337 by full model ID, so no CLI upgrade is required to use them.
3. CLA-005 queues the live-factor cash-out redesign right after CLA-002; live auto-cash-out remains locked.
4. OpenCode free overflow no longer wastes attempts on two delisted subq-savant free models; 8 free models remain.
5. Freebuff and Grok docs show no new leverage; Freebuff is already at its 7-slot ceiling.
