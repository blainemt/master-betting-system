# Wave 10 Harvest Summary — Lanes 26, 27, 28 (Redirected from Wave 9 chats)

Completed: Dec 27, 2026, ~2:18 PM PT (local commits on DAEX Cloud computers only — NO push to remote, NO PRs, NO live DBs/secrets).

| Lane | Topic | Computer | Chat | Branch | Local Commit | Unit Tests | Key Result |
|---|---|---|---|---|---|---|---|
| 26 | Dominant-side safe alt lines | `lane1-placement-audit` (`tisa1c3qka`) | `1c13c6ca-d5cb-4495-a631-b620fcd6db32` | `daex/lane23-mlb-fatigue-tto-bum` | `875102a` | 14/14 pass | 6 deliverables under `outputs/lane26/` (LF-only, no `__pycache__`); honest finding: no profitable OOS strategy established from summary aggregates alone (missing exact dates/game rows); reusable CSV analyzer ready for leg-level walk-forward runs. |
| 27 | Role-locked player floors | `lane2-combo-multiplier` (`00rgvozd9z`) | `d9203587-7b91-46c1-9ad0-2341e7cfc969` | `daex/lane21-ncaab-micro-prototypes` | `553edfe` | 17/17 pass | 5 deliverables under `outputs/lane27/` (`REPORT.md`, `aggregate_results.json`, `lane27_analyze.py`, `test_lane27_analyze.py`, `variant_ledger.csv`); 144-row ledger, 73 non-empty OOS cells (36 positive ROI descriptive only; aggregates cannot support date counts, clustered t-stats, or BH correction). |
| 28 | Cross-game 3/5/8/12-leg tickets | `lane3-nba-ceiling-risk` (`6z9sbpegsu`) | `e31e7c74-d8f4-4058-bef5-9c35c094cf87` | `daex/lane25-devig-copula-calib` | `2ae60a0` | 14/14 pass | Clean worktree; 92 supplied period rows across NBA/NFL/NHL; all 78 ledger entries explicitly untestable as ticket variants from aggregates alone (72 tickets + 6 single-leg pool/band checks); reusable expanding walk-forward CSV analyzer ready. |

## Transcripts
- `transcripts/lane26_1c13c6ca.json` (1.3 MB, exported via `daex cloud chats read`)
- `transcripts/lane27_d9203587.json` (2.6 MB, exported via `daex cloud chats read`)
- `transcripts/lane28_e31e7c74.json` (2.0 MB, exported via `daex cloud chats read`)

Total Wave 10 unit tests: **45/45 passing**. Cumulative Waves 1–10: **253/253 unit tests pass** (Lanes 1–22 = 208 + Lanes 26–28 = 45; Wave 9 Lanes 23–25 were superseded/redirected into Wave 10 at ~12:43 PM PT).
