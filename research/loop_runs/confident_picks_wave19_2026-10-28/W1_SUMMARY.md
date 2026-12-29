# Wave19 W1 — confirm → rebuild → paper tickets

Completed locally; no orders and no push.

- Fixed NHL frozen-role alias disagreement: explicit cached confirmation now replaces `starter`, `pregame_starter`, and `in_lineup` together. Old `starter=False` can no longer discard a confirmed admitted leg. Scratch/projected/unknown evidence still fails closed. NBA behavior is unchanged.
- Fixed ticket destination: rebuild writes `TICKETS_READY.md` beside its requested report, rather than unconditionally into Wave17. The dump uses the same freshness evaluation time as the report. Every displayed leg uses the shared model-probability resolver; ask and gap gates are unchanged.
- Audited handoff: confirmed_in=0 waits; positive confirmation rebuilds every poll even with unchanged evidence, writes append-only placeable when admitted, and records paper ticket history. Failed rebuilds retry on later polls.
- Added temporary SQLite integration coverage for projected → appended confirmed evidence → 28 admitted legs → 2/3/4-leg tickets, real handoff receipts, repeated snapshot idempotence, frozen source preservation, model % rendering, and stale role aliases. No production DB writes from tests; network is blocked in the integration fixture.
- Clarified existing default cadence: >60m 900s, (30,60]m 180s, (15,30]m 60s, <=15m 30s. Tests cover exact boundaries, waking at boundaries, and post-tip cadence. HTTP robots/backoff remains authoritative.

## Live receipt location

`W1_neartip_receipts` is a committed relative directory symlink to `../confident_picks_wave15_2026-10-28`. It exposes the original poller's log, neartip_last.json, and future handoff/report/ticket outputs in Wave19 without changing its output directory, restarting it, or touching its instance lock. PID 140391 remained active. Rebuild modules are imported on the first confirmed handoff; the poll loop itself retains its already-correct cadence.

Last inspected capture still had confirmed_in=0 / projected=580; no live confirmation or live ticket success is claimed. Confirmations must precede the cached quote and puck drop under existing evidence rules: confirmation after an old quote requires a later quote, and stale asks keep paper availability NOT-READY. No evidence cutoff was relaxed.

## Validation

- Path suite: 138 passed (near-tip, confirm-to-ticket, confirmed lineup, rebuild, dump, placeable, HC scanner, parlay rules, quote freshness).
- Final near-tip/lineup regression run after added cases: 35 passed.
- `http://127.0.0.1:8787` returned HTTP 200 before and after changes.
- Read-only cached Odds API quota: 10,255 remaining at 2026-10-28T21:23:01.289761+00:00; this work made no Odds API requests.
- Concurrent unrelated worktree changes were left untouched and excluded from W1 staging.
