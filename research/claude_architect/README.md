# Claude Architect — frontier Chief Quant & Pre-Live Auditor (Claude Max 5x)

Created Dec 26 2026 (PT). Claude Code CLI `2.1.337` at `/home/box/.local/bin/claude`, signed in with the
Claude Max subscription (`planTier: max_5x`). This directory is the **frontier tier** of the research compute split.

## 3-tier compute split

| Tier | Engine | Role |
|---|---|---|
| Volume | **Freebuff Pro** (7/7, 24/7, auto top-up) — `research/freebuff_runs/` | High-volume backtests, crawling/harvesting, transcript & doc distillation, sweeps |
| Parallel dev | **OpenCode Go Plus** — `research/freebuff_runs/run_opencode.py`, `opencode_daemon.py` | Parallel open-weight development, implementation of specs, parameter sweeps |
| Frontier | **Claude Max 5x** — `research/claude_architect/` (this dir) | Hard statistical architecture, pre-live Kalshi / cash-out code & leakage audits, highest-signal alpha synthesis |

Claude is reserved for the hardest ~5–10% of work. It writes **specs and audit reports**; Freebuff and OpenCode
implement and backtest them. Claude never edits production code, places bets, or touches live processes.

## Files

- `queue.json` — briefs (`CLA-*`), ordered by `priority`. Statuses: `queued`, `running`, `completed`, `failed`, `rate_limited`.
- `run_claude_architect.py` — zero-Grok-token runner (plain Python; calls `claude -p` headless).
- `reports/` — one markdown report per brief (`reports/CLA-00N_*.md`).
- `write_guard_hook.py`, `claude_settings.json` — PreToolUse hook that confines Claude's writes to `reports/`
- `runs.jsonl` — structured run log (one JSON object per attempt: id, model, rc, duration, turns, cost-equivalent, outcome).
- `state.json` — pacing state (last run end, backoff-until after rate limits, consecutive rate limits).
- `logs/` — raw `claude` stdout/stderr per attempt.
- Lock: `/tmp/claude_architect.lock` (fcntl, single instance).

## Usage

```bash
cd /workspace/master-betting
python3 research/claude_architect/run_claude_architect.py --status
python3 research/claude_architect/run_claude_architect.py --dry-run            # show next brief + exact claude command
python3 research/claude_architect/run_claude_architect.py --once               # run the next queued brief by priority
python3 research/claude_architect/run_claude_architect.py --brief CLA-001      # run one specific brief
python3 research/claude_architect/run_claude_architect.py --brief CLA-001 --force   # rerun even if completed
```

Useful knobs (env or flags): `CLAUDE_ARCHITECT_MODEL` (override; default is per-brief routing, see below), `--cooldown-min` (default 20 min between
runs), `--max-runs-5h` (default 6 starts per rolling 5 h), `--timeout` (default 2700 s), `--effort`
(low|medium|high|xhigh|max; override, default is per-brief routing). `--max-turns` is accepted by 2.1.337 (hidden flag, verified) and is
passed per brief (`max_turns` in queue.json, default 60).

Exit codes: 0 ok / nothing to do / pacing hold, 1 run failed, 2 bad usage, 3 another instance holds the lock,
4 rate-limited (backoff recorded), 5 timeout.

## Headless command used (verified on 2.1.337)

```
claude -p --output-format json --model opus --effort high --max-turns 60 \
  --permission-mode acceptEdits --permission-prompts none \
  --settings research/claude_architect/claude_settings.json \
  --tools "Read,Grep,Glob,Write,Edit,Bash" \
  --allowedTools "Read,Grep,Glob,Bash(python3 *),Bash(git log *),Bash(git show *),Bash(git ls-files *),Bash(ls *),Bash(wc *),Bash(head *),Bash(rg *)" \
  --disallowedTools "Bash(git push *),Bash(git commit *),Bash(git checkout *),Bash(git reset *),Bash(rm *),Bash(curl *),WebFetch,WebSearch" \
  --no-session-persistence -- "<prompt>"
```

`--permission-prompts none` means anything not explicitly allowed is denied instead of hanging on a prompt.
Writes are confined to `reports/` by the PreToolUse hook `write_guard_hook.py` (configured in
`claude_settings.json`), which blocks Write/Edit outside `reports/` including `..` traversal.

Why not `dontAsk`: on 2.1.337, path-scoped `Write(/abs/path/**)` allow rules were not honored (both via
`--allowedTools` and via settings `permissions.allow`), so the first CLA-001 run finished its audit but could not
save the report. The drafted report was recovered verbatim from the denied Write payload in the run log.
`acceptEdits` lets Write/Edit through, and the hook enforces the reports-only boundary.

Fallback: if a run ends without its report but Claude's final message is a substantial markdown document, the
runner saves that message as the report and marks `salvaged_from_final_text: true` in `runs.jsonl`.

Variadic flags (`--tools`, `--allowedTools`) swallow a trailing
prompt, so the prompt always goes after `--`.

## Guardrails (also embedded in every prompt)

- Never open `master.db`, `pm.db`, `snapshots.db`, `odds_hist.db`, any `*.db`/`-wal`/`-shm`, box-store snaps,
  the recorder, port `:8787`, or live production models. Work from source code, docs, and derived files only.
- Never print, read, or write secrets or environment variables.
- Read-only on the rest of the repo; write only the brief's report under `research/claude_architect/reports/`.
- Never `git commit` or `git push` (the runner itself does not commit either).
- No bets, no trading API calls, no live cash-out actions.

## Adding briefs

Append an item to `queue.json` with `id`, `priority`, `kind` (`audit`|`architecture`|`synthesis`), `title`,
`brief`, `inputs` (paths Claude should read), `report`, `status: "queued"`.

## Model and effort routing (docs audit, Dec 26 2026 ~3:15 AM PT)

Precedence: `--model` / `--effort` flag or `CLAUDE_ARCHITECT_MODEL` / `CLAUDE_ARCHITECT_EFFORT` env > brief fields
`model` / `effort` in `queue.json` > routing by `kind` > default `opus` / `high`.

| kind | model | effort |
|---|---|---|
| `audit`, `architecture`, `redesign` | `fable` (= `claude-fable-5-2`, verified) | `xhigh` |
| `synthesis` | `claude-sonnet-5-6` (verified served; CLI 2.1.337 prints an `unrecognized_model` diagnostic because 5.6 shipped in 2.1.354) | `high` |
| other | `opus` (= `claude-opus-5-5` on 2.1.337) | `high` |

Every run also passes `--fallback-model opus,sonnet` (override per brief with `fallback_model`) so a busy or
unavailable primary model does not waste a paced slot. `--dry-run` prints the resolved route.
