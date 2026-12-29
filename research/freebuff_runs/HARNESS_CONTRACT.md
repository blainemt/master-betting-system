# Research Harness Contract (single-writer rules)

Applies to every research worker and scout: Freebuff sessions, OpenCode daemon/cron workers,
GitHub Code Scout, X Quant Researcher, web/discovery scouts, Ideas, and any agent editing
`research/freebuff_runs/`. Adapted from the multi-agent harness fixes (parallel read-only scouts,
single-writer ownership, evidence-gated "done").

## 1. Parallel read-only scouts
- Scouts (GitHub, X, web, discovery) may run concurrently and are **read-only** on shared state:
  they may read `MASTER_FINDINGS.md`, `queue/queue.json`, and data, and write only their own
  output folder (e.g. `research/discovery/github_scout/`, `research/discovery/x_research/`).
- A scout proposes work by creating its own `queue/<PREFIX>-NNN_<slug>.txt` prompt and registering it
  in `queue.json` **only through `queue_lock.py`**. Scouts never edit other workers' files.

## 2. Single-writer ownership per shared file
| Shared file | Who may write | How |
|---|---|---|
| `queue/queue.json` | Any worker, but only via the lock helper | `import queue_lock` → `with queue_lock.locked() as q:` ... `queue_lock.save(q)`, or `queue_lock.update_item(id, status=...)`; CLI: `python3 queue_lock.py set-status <ID> <status>` |
| `MASTER_FINDINGS.md` | The findings owner (grader / coordinator) only, one append at a time | Only after `python3 verify_study_evidence.py <study>` exits 0 |
| Live Kalshi/Dabble orders | **Bet Placer only** | Research workers never place, amend, or cancel orders, send RFQs, or call order/quote endpoints |
| Study artifacts (`fbqNNN_*`, `ghNNN_*`, `xresNNN_*`) | The worker that claimed that queue item | Nobody else edits them |

`queue_lock.py` takes `fcntl.flock` on `queue/.queue.lock` **and** the legacy `queue/.claim.lock`
(so it is exclusive with older code that only locks `.claim.lock`), writes atomically
(tmp file + fsync + `os.replace`), and always writes canonical `json.dumps(q, indent=2)` with no
trailing newline. Never hand-edit or reformat `queue.json`, and never write it with a different indent.
Claiming a prompt file (`queue/*.txt` → `queue/launched/`) stays an atomic `os.rename`.

## 3. Explicit handoffs
- Ideas/scouts → workers: a prompt file in `queue/` plus a `queue.json` item with `status: "queued"`,
  `prompt_file`, and `output_report`.
- Worker → grader: the claimed prompt in `queue/launched/` (+ `.claim.json`), the report
  `output_report` (.md) and metrics JSON/CSV named in the item.
- Grader → findings: run the verifier on the report/JSON/study dir; if PASS, append a short summary
  (OOS metric, 95% CI, n, verdict, artifact paths, `verify_study_evidence: PASS`) to
  `MASTER_FINDINGS.md`. If FAIL, set the item back with the verifier's missing-evidence lines; do not promote.

## 4. Done means verified evidence
- A study is **done** only when its report and artifacts exist, are non-empty, contain out-of-sample /
  walk-forward / holdout metrics with sample size n ≥ 50, contain no NaN/Inf, and every referenced
  artifact exists. Check: `python3 research/freebuff_runs/verify_study_evidence.py <study_dir_or_json_or_md>`
  (exit 0 = PASS, non-zero = FAIL with exact missing-evidence lines).
- A worker saying "finished", a status of `done_*`, or a verdict line is not evidence by itself.
- Never invent numbers; every claimed metric must be reproducible from a saved artifact.

## 5. Hard limits
- Never touch `master.db`, `odds_hist.db`, `pm.db`, `snapshots.db` or their WAL files; open DBs read-only (`?mode=ro`).
- Never kill or restart `fb_*` Freebuff sessions, `kalshi_refresh_loop.sh`, `stall_watchdog`, the `:8787` server, or running daemons.
- Never print, log, or commit secrets. Local git commits only (`git commit --only <files>`); never push.

## 6. Frozen evaluator, experiment log, and blind recomputation (XRES-004 / XRES-005)
- `frozen_evaluator.py` (**FROZEN — research workers import or run it, never edit it**; only the harness/coordinator
  owner changes it and bumps `HARNESS_VERSION`). It owns:
  - strict chronological walk-forward splits (`check-split`, `walk-forward`; raises on any train timestamp >= test
    timestamp, or a game/group id shared by train and test);
  - the exact Kalshi fee schedule: `ceil(rate * C * P * (1-P) * 100) / 100` dollars per order, taker rate 0.07,
    maker rate 0.0 standard / 0.0175 maker-fee series / 0.035 combo maker series;
  - canonical metrics: Brier, Brier skill vs market, log-loss, ECE (10 bins), flat-$1 ROI pre/post fee (plus
    one-contract ROI), Wilson 95% CI on hit rate, row and game/date-cluster bootstrap 95% CI on ROI, CLV, n and
    cluster effective n;
  - Bonferroni / Benjamini-Hochberg correction using the count of variants tried (`multiplicity`).
  - Usage: `python3 frozen_evaluator.py eval --preds <file> --study-id <ID> --variant-id <V> [--status keep|discard]
    [--col p_model=<col>] [--log <path>]`. Input columns: `outcome`, `date`, `p_market`, optional `p_model`,
    `p_close`, `fee_type`, `split`, `gid`.
- `experiment_log.jsonl` is **append-only**. It is written only by `frozen_evaluator.py` (fcntl.flock, O_APPEND).
  Every variant a worker tries, including discards and crashes, gets one row (timestamp PT, study_id, variant_id,
  family, status keep|discard|crash, n, brier, roi_post_fee, p_value, predictions sha256). Workers that crash before
  evaluation log it with `python3 frozen_evaluator.py log --study-id <ID> --variant-id <V> --status crash`.
  Never edit, reorder, or delete lines. Multiplicity counts use distinct variant ids and include failures.
- `blind_recompute.py` (XRES-005) is the independent promotion check:
  `python3 blind_recompute.py --preds <raw predictions> --claimed <study metrics .json> [--claims-path a.b] [--tol 0.005]`.
  It reads only the raw rows and the numeric claims (markdown narratives are refused) and recomputes metrics through
  `frozen_evaluator.py`. Exit 0 = `PROMOTE_OK`; non-zero = `PROMOTE_BLOCKED` with exact diffs. Promotion requires
  `verify_study_evidence.py` PASS **and** `blind_recompute.py` PROMOTE_OK (claims within tolerance, n >= 50,
  chronological split clean). Use `--claims-path` to point at the headline slice when a study JSON holds many cells.
- `validate_queue_brief.py` (upgrade #3) checks queue briefs for the 5 required sections: Objective/Hypothesis,
  Data & Fixed Split, Output Artifacts, Pass/Fail Gate, Hard Limits.
  `python3 validate_queue_brief.py <prompt.txt>` or `--all` (`--strict` requires explicit headings). Exit 1 prints a
  fix hint for each missing section. Scouts should run it before registering a new prompt through `queue_lock.py`.
  Read-only; it never edits prompts or `queue.json`.

## Full-Season Walk-Forward Primary Window (Blaine, Dec 16 2026)
- Every study must evaluate **full multi-season walk-forward folds** (2023-24 -> 2024-25, 2023-24..2024-25 -> 2025-26, plus 2026-27 YTD) as the primary evaluation window.
- Never use a 7-day or 16-day window as the primary pass/fail gate; treat Dec 2026 real-ask legs as a secondary forward execution sanity check (with full-season empirical ask/spread transfer where real asks are unavailable).
