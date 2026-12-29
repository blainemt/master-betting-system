# Wave 6 Harvest Summary (Dec 27, 2026, ~4:35 AM PT)

All 3 Wave 6 lanes ran on Small Linux DAEX Cloud computers (free, 0 credits/hr) using `copilot / github-copilot/auto`, completed cleanly, passed all unit tests, and committed locally ONLY (NO push, NO PRs). All three branches are auto-backed up in `daex cloud backups`.

## Lanes & Results (27/27 unit tests pass)
- **Lane 14 — NFL QB accuracy, pressure & scramble prototypes (CLA-217..222)**
  - Computer: `lane1-placement-audit` (`tisa1c3qka`)
  - Chat: `9fc48711-5ea3-4eb7-a29f-97b17dd362a1`
  - Branch: `daex/lane14-nfl-qb-prototypes`
  - Local commit: `3c1bd29` (7 deliverables, LF-only, clean worktree)
  - Tests: **10/10 unit tests pass**
  - Key synthetic results: 160 strictly pre-holdout OOS rows; both leakage traps rejected; synthetic Brier **0.221631 → 0.217832**, ECE worsened and hit-rate CI crossed zero so audit honestly recommends **no promotion**. (Synthetic data only.)
  - Transcript saved: `transcripts/lane14_9fc48711.json` (8.6 KB)

- **Lane 15 — NFL skill-position usage, box rate & route-role prototypes (CLA-223..227)**
  - Computer: `lane2-combo-multiplier` (`00rgvozd9z`)
  - Chat: `8c156efd-2cd4-4205-89a4-473528bd1540`
  - Branch: `daex/lane15-nfl-skill-prototypes`
  - Local commit: `ac4ad07` (7 deliverables, LF-only, clean worktree)
  - Tests: **9/9 unit tests pass**
  - Key synthetic results: 560 synthetic legs strictly pre-holdout; future-dated snap-share row rejected; shrinkage trap verified. (Synthetic data only.)
  - Transcript saved: `transcripts/lane15_8c156efd.json` (7.8 KB)

- **Lane 16 — NBA player-tracking rebound, assist & shot-creation prototypes (CLA-228..235)**
  - Computer: `lane3-nba-ceiling-risk` (`6z9sbpegsu`)
  - Chat: `2b1d7576-9ed7-47f0-b3ae-48bc7a62c8e7`
  - Branch: `daex/lane16-nba-tracking-prototypes`
  - Local commit: `dc27411` (7 deliverables, LF-only, clean worktree)
  - Tests: **8/8 unit tests pass**
  - Key synthetic results: 180 examples through **2026-12-22** (pre-holdout); leakage & CLA-235 conservation failures demonstrated; mixed synthetic metrics reported honestly without claiming real-data lift.
  - Transcript saved: `transcripts/lane16_2b1d7576.json` (9.4 KB)

## Cumulative Waves 1–6
- **140/140 unit tests passing** across Lanes 1–16 (W1–W5: 113 + W6: 27).
- Zero DBs touched, zero secrets leaked, zero pushes to remote, zero holdout dates (Dec 28–Feb 25) touched.
