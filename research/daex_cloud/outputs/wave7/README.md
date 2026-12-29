# Wave 7 Harvest Summary — Lanes 17, 18, 19

Completed: Dec 27, 2026, ~6:23 AM PT (local commits on DAEX Cloud computers only — NO push to remote, NO PRs, NO live DBs/secrets).

| Lane | Topic | Computer | Chat | Branch | Local Commit | Unit Tests | Key Result |
|---|---|---|---|---|---|---|---|
| 17 | NBA foul-trouble, opp FT drawing & ref whistle rate (CLA-236..238) | `lane1-placement-audit` (`tisa1c3qka`) | `909c3b09-6c8f-430b-85ff-3911fd3d7886` | `daex/lane17-nba-foul-ref-prototypes` | `c0dc58a` | 8/8 pass | 2,560 pre-holdout rows; leakage/signal checks pass; honest no-promote (log loss & ECE worsened, CI crosses 0). |
| 18 | NHL SOG conversion, opp shot-blocking, arena scorer bias, PP1 & penalty drawing (CLA-239..244) | `lane2-combo-multiplier` (`00rgvozd9z`) | `d40673a9-2b1a-4a83-b7ee-f76817ebc0d3` | `daex/lane18-nhl-sog-pp1-prototypes` | `7459fea` | 10/10 pass | 6,720 LF-only rows; Dec 28–Feb 25 holdout excluded; worktree clean. |
| 19 | Cross-sport core-6 `*PROT` validator, exposure-cap substitution router, Dabble 16-leg correlation & slip guards | `lane3-nba-ceiling-risk` (`6z9sbpegsu`) | `1d51e329-3b67-449e-a203-b1879131ce35` | `daex/lane19-slip-guardrails` | `47fa4e1` | 9/9 pass | 1,440 pre-cutoff rows across all 6 core sports; clean worktree. |

**Wave 7 total: 27/27 unit tests pass.** Cumulative Waves 1–7: **167/167 unit tests pass** across Lanes 1–19.

Transcripts saved in `outputs/wave7/transcripts/`:
- `lane17_909c3b09.json` (13 KB)
- `lane18_d40673a9.json` (14 KB)
- `lane19_1d51e329.json` (13 KB)
