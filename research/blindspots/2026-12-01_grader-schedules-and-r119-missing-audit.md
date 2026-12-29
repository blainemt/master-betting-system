# Grader schedules: settlement job paused; r119 missing the independent schedule audit

**Date:** 2026-12-01, 3:00 AM PT (America/Los_Angeles)
**Rank:** 8
**Confidence:** High
**Responsible bot:** Codex Manager; Results & Grading

## Claim

The project-owned grader scheduler is alive, but the job that was supposed to start grading captured forward slates at **6:00 AM PT Dec 1** is **paused** and will not fire. The r119 sealed grade is correctly blocked until **Dec 22, 2026, 8:00 AM PT**, and an early dry-run correctly refused to open receipts — but even after that seal, grading will fail because `research/codex_manager/grades/r119_independent_schedule.json` **does not exist**. That audit must not be invented from receipts before the seal.

## Evidence

`research/codex_manager/grader_queue.json` (created Nov 30, 9:53 PM PT) and a running `grader_scheduler.py` (pid 2949333 at the time of this pass).

| Job | fire_after | Status | What this pass found |
| --- | --- | --- | --- |
| sealed_r101 | 2026-12-22T16:00:00Z = Dec 22, 8:00 AM PT | queued, last_run null | Seal is in the future. Correct. |
| sealed_r119 | same | queued, last_run null | Early run `grades/r119_REFUSED_SEALED_20261201T055322Z.json` at 2026-12-01T05:53:22Z (Nov 30, 9:53 PM PT): "r119 window is sealed until 2026-12-22T16:00:00+00:00; no receipts or settlements were opened." Correct refusal. `run_sealed_grade.py` then requires `r119_independent_schedule.json` with `independent_verified`, source, and audit_note. **That file is not on disk.** Codex log already says: do not invent it, do not build it from receipts before the seal. r119 `worker.py` does not self-grade. |
| settlement_forward_slates | first fire 2026-12-01T14:00:00Z = Dec 1, **6:00 AM PT**, daily through Dec 9, 6:00 AM PT | **`paused_embargo`** | Rounds 191/209/202/213/217/223 vs public Kalshi settlements. Pause reason: "Round 792: source preregs prohibit partial outcome reads before complete forward windows and settlement; r223 additionally seals until Dec 11 noon PT." Codex log (same night) left it paused and called the integrity call sound. Consequence: **it will not fire at 6:00 AM PT Dec 1.** |

The embargo may be the right call for r223 (sealed to Dec 11). It is a blunt instrument if it also blocks rounds whose forward windows are already complete and whose preregs do not share r223's seal. That split was not verified against each round's prereg this pass; that is the test.

## Money at stake

Low direct cash. The cost is delayed OOS grades — exactly the work that is already lagging preregs (see that finding). r119's lit-NO capture is wasted if Dec 22 arrives and the scheduler still cannot grade.

## Concrete test

1. Codex Manager: read each of r191/r209/r202/r213/r217/r223 preregs and split the settlement job so rounds whose windows are complete, and whose preregs do not forbid a partial read, can grade on schedule without opening r223. Leave r223 paused until Dec 11 noon PT. Do not unpause the bundled job by default if that would violate a seal.
2. Codex Manager / Results & Grading: after the Dec 22 8:00 AM PT seal — not before — commission an **independent** schedule audit for r119, write `grades/r119_independent_schedule.json` with `independent_verified`, a named source, and an audit note, then let `run_sealed_grade.py r119` run. Do not fabricate that file from receipts now.

## Status

Confirmed. Scheduler is up; one job is correctly sealed; one job is paused and will miss its Dec 1 morning fire; r119 has a second, still-unmet gate after the seal.
