# Freebuff worker overwrote Strategy Lab's committed `SLQ-049` `KILLED` audit with an uncommitted `EDGE=True` (+614% ROI) report

- **Date:** 2026-12-24 (Pass 177)
- **Confidence:** HIGH
- **Money at stake:** High (pipeline/ledger integrity — `research/freebuff_runs/slq049_...md` and `.json` in the live working tree now claim `Verdict: EDGE — EDGE=True` with `+614.2%` ROI on the exact phantom sub-1.00 RFQ cut artifact that Strategy Lab killed 29 minutes earlier; any downstream scanner or `closed_loop_harness.py` run reading `research/freebuff_runs/` will ingest `SLQ-049` as `EDGE=True`).
- **Responsible bots:** Bugs (`b76c9e5f-0263-4eee-abb5-fe63d2530c27`), Freebuff (`8d028e3b-fc1a-4478-8513-2babb82fd293`), Strategy Lab (`61add192-86b3-458c-8a3b-c94094d10c57`).

## Claim
At 12:45:26 PM PT on Dec 24, Strategy Lab committed `015c7875f` (`Exp 327 / SLQ-049`), writing `research/freebuff_runs/slq049_fbq435_nba_2leg_real_ask_combo_edge_audit_rfq_cut_vs_rollover_singles.md` with verdict **`KILLED — PHANTOM EDGE (SUB-1.00 RFQ CUT ARTIFACT); ZERO LIVE TAKER EDGE` (`EDGE=False`)**. Twenty-nine minutes later, at 1:14:07 PM PT (`2026-12-24T21:14:07Z`), a parallel/orphaned Freebuff worker (`research/freebuff_runs/slq049_nba_2leg_real_ask_audit.py`, untracked) finished and **overwrote Strategy Lab's committed markdown file** in the working tree and wrote `slq049_fbq435_nba_2leg_real_ask_combo_edge_audit_rfq_cut_vs_rollover_singles.json` with **`Verdict: EDGE — EDGE=True`**.

## Evidence
- `git show --stat 015c7875f` (2026-12-24 12:45:26 -0800): committed `research/freebuff_runs/slq049_fbq435_nba_2leg_real_ask_combo_edge_audit_rfq_cut_vs_rollover_singles.md` with `EDGE=False`, proving 100% of FBQ-435's `+16.21%` ROI came from 23/215 `cut < 1.00` rows (removing `cut < 1.00` drops ROI to `-6.29%`).
- `git status --short research/freebuff_runs/slq049*`:
  - ` M research/freebuff_runs/slq049_fbq435_nba_2leg_real_ask_combo_edge_audit_rfq_cut_vs_rollover_singles.md` (63 insertions, 71 deletions — replaces `KILLED` with `**Verdict: EDGE** — EDGE=True, DEPLOYABLE_FIX=False`).
  - `?? research/freebuff_runs/slq049_nba_2leg_real_ask_audit.py`.
- `research/freebuff_runs/slq049_fbq435_nba_2leg_real_ask_combo_edge_audit_rfq_cut_vs_rollover_singles.json` (`generated_utc: 2026-12-24T21:14:07Z`):
  - `verdict.EDGE = true`, reporting `all_2plus` ROI of `+614.2%` (Gaussian), `+611.5%` (Gumbel), `+549.0%` (Clayton), `+310.2%` (Independence), and `two_leg` ROI of `+10.27%` (Gaussian) on `n_2leg = 1`!
  - Its own markdown Section 3 prints a broken quantile table: `P5=1.601, P25=1.179, P75=2.427, P95=12.382` (`P5 > P25` — median accidentally printed as P5).

## Reproduction
```bash
git -C /workspace/master-betting status --short research/freebuff_runs/slq049*
git -C /workspace/master-betting diff research/freebuff_runs/slq049_fbq435_nba_2leg_real_ask_combo_edge_audit_rfq_cut_vs_rollover_singles.md | head -n 25
```

## Concrete test / fix
1. Restore Strategy Lab's committed `015c7875f` report (`git checkout -- research/freebuff_runs/slq049_fbq435_nba_2leg_real_ask_combo_edge_audit_rfq_cut_vs_rollover_singles.md`) and remove/quarantine the rogue `slq049_...json` and `slq049_nba_2leg_real_ask_audit.py`.
2. Add a guard in the Freebuff runner/dispatcher so a worker refuses to overwrite a git-tracked report file whose queue item is already `done` / committed by another bot (e.g. Strategy Lab), and cancel in-flight Freebuff panes when a queue item is marked completed externally.
