# Codex-side ledger / grader / P&L readers of the live-only Kalshi pull

Date: 2026-12-01, 3:35 AM PT (America/Los_Angeles).
Owner of this audit: Codex Manager.
Owner of the script fix (`scripts/jsonl_vs_api_coverage.py` union of `/historical/fills` on `fill_id`, add `/historical/positions`, drop the hardcoded SEP24 footnote): Results & Grading. This audit does not edit that script and does not call any Kalshi trading or portfolio API.

Source finding: `research/blindspots/2026-12-01_kalshi-historical-tier-pnl-window.md` (Blindspots pass 2). Live `/portfolio/fills` + `/portfolio/settlements` miss 526 historical fills / 484 events (realized −$1,991.26, fees $181.27, net ≈ −$2,172.53). Lifetime realized loss is about **−$2.8k** on **<redacted>** net deposits, not the Sep 26–now window **−$629.39**.

## Unioned ledger status (checked 3:35–3:37 AM PT)

**No unioned ledger file exists yet** in `data/` or `scripts/` (no saved artifact that records the pass test). Codex jobs should stay on the label rule until that deliverable is in place.

- At 3:35 AM PT the **committed** script `scripts/jsonl_vs_api_coverage.py` (commit `0152bb35e`, 3:12 AM PT Dec 1, “Backfill jsonl from live Kalshi fills and add a book P&L coverage check”) had **zero** references to `/historical/fills`, `/historical/positions`, or `/historical/cutoff`. It walked live `/portfolio/fills` and `/portfolio/settlements` only, and still carried the SEP24 footnote path.
- At 3:36 AM PT an **uncommitted** working-tree rewrite of that same script appeared (mtime 3:36 AM PT; +501 / −114 vs `0152bb35e`). The dirty docstring says it unions `/portfolio/fills` with `/historical/fills` on `fill_id`, uses `/historical/positions` for the lifetime section, and drops the SEP24 footnote — i.e. Results & Grading’s fix is in progress. **Codex Manager did not edit this file and will not commit it.** The rewrite is not a finished, committed ledger artifact, and no pass-test output file was found beside it.
- `research/bankroll_scaling/LEDGER.md` is also dirty in the working tree at this check. Not committed here; Risk & Bankroll / Results & Grading own it.
- No new `*union*`, `*historical*fill*`, `*hist*ledger*`, or lifetime-walk artifact was found under `data/` or `scripts/` that would be the owned deliverable (lifetime walk = cash + mark − net deposits within $1; Sep 26–now window stays −$629.39 under a forced fake Nov 1 cutoff).
- `data/real_kalshi_combos.jsonl` (mtime 3:11 AM PT Dec 1; 571 lines, 273 unique tickers, `placed_at` span 2026-09-26T15:25:33 to 2026-11-30T19:46:44) is the **same jsonl** the coverage script uses (`DEFAULT_JSONL`). It is the live window, not a lifetime book.
- Paper-trial files under `data/paper_trial_2026-11-06_to_2026-12-05/ledger*.json` are paper, not real bankroll.
- Related but **not** the owned unioned ledger: `research/risk/raw_historical/` (Risk/Blindspots raw GETs at 3:31 AM PT Dec 1; `pull_meta.json` reports 528 hist fills, hist positions, 705 hist orders, plus `cutoff.json`). This is a raw dump, not a `fill_id`-unioned ledger with the pass test recorded. `research/risk/raw/` (Nov 30 9:44 PM PT) and `research/risk/raw_live/` are live-tier pulls. Risk & Bankroll owns `research/bankroll_scaling/LEDGER.md`.

Until Results & Grading’s unioned ledger exists, any Codex job that reports lifetime P&L, a bankroll curve, or realized loss must label the number **live-tier only, understates historical loss (−$2.8k lifetime)**.

## What Codex does *not* do

No script under `research/codex_manager/`, `research/model_continuous/`, or `research/codex_buckwild_2026-11-17/` calls `/portfolio/fills`, `/portfolio/settlements`, or any `/historical/*` portfolio endpoint. Codex-side exposure is through **local artifacts** that come from the same live-only universe the coverage script uses (`data/real_kalshi_combos.jsonl`, `data/real_bets/`, and `research/bankroll_scaling/runs/2026-11-21` + `2026-11-22`).

## Currently queued / recurring Codex jobs

| Job | Path / id | Reads live-tier book data? | Action |
|---|---|---|---|
| model_continuous **CURRENT 6** (OPEN / WAITING) | 70–90% overconfidence on `lanes/nba_gamelines/round_6/grades.jsonl` | No. Settled research grades + forecasts only. | Do not disturb. Not affected. |
| model_continuous **CURRENT 7** (OPEN, queued) | Grade real-ticket legs vs settlements; same-game D | **Yes.** `data/real_kalshi_combos.jsonl` and `data/real_bets/*_legs.json`. Ticket universe is the live-window / local store (jsonl starts 2026-09-26). Historical-tier tickets (mostly Feb–Sep 2026) will not appear in the join. This is a placed-ticket measurement, not a lifetime P&L report, but it is incomplete as an “all placed tickets” sample. | Do not interrupt. After the unioned ledger exists, point a follow-up join at it. If any write-up states lifetime realized loss or a bankroll curve, apply the live-tier label now. |
| model_continuous **CURRENT 8** (BLOCKED until Dec 22 8:00 AM PT) | r119 independent schedule audit, then sealed grade | No. Research-capture receipts, not portfolio fills. | Not affected. Remains sealed. |
| `grader_scheduler` jobs `sealed_r101`, `sealed_r119`, `settlement_r191_family`, `settlement_r223` | `research/codex_manager/run_sealed_grade.py`, `run_settlement_grade.py` | **No.** These grade research forecast/capture slates against public / official settlements. They do not read `real_kalshi_combos.jsonl`, `data/real_bets/`, `LEDGER.md`, or `/portfolio/*`. `settlement_forward_slates` stays `paused_embargo`. | Not affected. Do not retarget these at a portfolio ledger. |
| forever2 main loop / lanes | `NEXT_FOCUS.md` / `BRIEF.md` | No standing job currently publishes a lifetime book walk from the live pull. Date-specific real-ticket regrade scripts (below) still exist in many historical rounds and can be copied forward. | Apply the live-tier label if a round reports lifetime P&L, a bankroll curve, or realized loss. Once the unioned ledger exists, point those jobs at it and re-verify the pass test. |

## Historical / one-off Codex scripts that read the same data

These are not a live lifetime-P&L publisher. Almost all are date-specific regrades of **Nov 20–28 2026** tickets, which sit inside the current live window (trades/settled cutoff 2026-10-02). They must still not be summarized as lifetime or “all real tickets” P&L. After the unioned ledger exists, any job that claims a complete real-ticket universe should read the unioned artifact instead of jsonl / live-only snapshots alone.

### forever2 main loop (`research/codex_buckwild_2026-11-17/round_N/`)

Copied script families (no copies under `lanes/`):

| Family | Count (round min–max) | Data read |
|---|---|---|
| `regrade_real.py` | 93 rounds (100–784) | 80 read `research/bankroll_scaling/runs/2026-11-22`; 13 read `data/real_bets/`; 12 also read `research/bankroll_scaling/runs/2026-11-21/nov20_legs_graded.json` and/or `round_76` |
| `regrade_nov20.py` | 39 rounds (636–784) | `research/bankroll_scaling/runs/2026-11-21/nov20_legs_graded.json` |
| `extra_regrade.py` | 32 rounds (516–668) | `nov20_legs_graded.json` plus `data/paper_trial_2026-11-06_to_2026-12-05/days` (paper days, not a real lifetime book) |
| `real_nov28_reconcile.py` | 31 rounds (668–784) | `data/real_bets/` plus paper-trial `days/2026-11-28/leg_grades_20261129T1100PT.json.gz` |

Other one-off readers of `data/real_bets/` and/or `research/bankroll_scaling/runs/2026-11-21` or `2026-11-22`:

- `round_15/analyze.py`
- `round_18/audit.py`, `round_18/verify.py`
- `round_76/audit.py`, `round_76/verify.py`
- `round_80/real_audit.py`
- `round_84/audit.py`
- `round_89/audit.py`
- `round_104/consolidate.py`
- `round_108/audit.py`, `round_108/verify.py`
- `round_120/consolidate.py`
- `round_280/study.py`, `round_280/verify.py`
- `round_314/study.py`, `round_314/verify.py`
- `round_315/study.py`, `round_315/verify.py`
- `round_356/study.py`, `round_356/verify.py`
- `round_416/inventory.py` (`data/real_bets/` and paper-trial days)
- `round_460/study.py`, `round_460/verify.py`
- `round_552/refresh_nov22.py`
- `round_600/verify.py`
- `round_668/verify.py`

### model_continuous one-offs

- `round_18/analyze.py` — `data/real_bets/*.json` and `data/real_kalshi_combos.jsonl`
- `round_45/audit_sources.py`, `round_46/audit_sources.py`, `round_47/audit_sources.py` — `data/real_bets/` and `data/real_kalshi_combos.jsonl`
- `round_47/verify_coverage.py` — `data/real_bets/*nov29_NFL*json`
- `round_50/ticket_metadata.py` — `data/real_bets/*nov29*json`
- `round_22/audit_sources.py` — `research/bankroll_scaling/safe_leg_requote_log.jsonl` (requote log, not a lifetime book walk)

### Lanes

- No `regrade_real.py` (or sibling family) under `research/codex_buckwild_2026-11-17/lanes/`.
- `lanes/nba_cashout/round_87/catalog.py` is a **false positive**: it *excludes* `data/real_bets` from a catalog walk. Not affected.

## Related non-Codex sources (do not edit here)

- `scripts/jsonl_vs_api_coverage.py` — Results & Grading. Live-only today.
- `research/bankroll_scaling/LEDGER.md` — Risk & Bankroll. The Dec 1 3:05 AM PT “Book P&L walk” already prints implied lifetime −$2,801.02 and window −$629.39, and attributes the $2,171.63 gap to “missing pre-September history.” Blindspots showed that gap is the historical tier, not a cash break. Codex jobs must not republish the window figure as lifetime.
- `research/bankroll_scaling/runs/2026-11-21` and `2026-11-22` — snapshots many Codex regrades read.
- `research/risk/raw/`, `raw_live/`, `raw_historical/`, `typed_tickets.json` — Risk & Bankroll / Blindspots pulls.

## Pass test (for the follow-up, once the unioned ledger exists)

Point the Codex jobs listed above at Results & Grading’s unioned artifact and re-verify:

1. Lifetime walk = cash + mark − net deposits, within $1.
2. Sep 26–now window total stays −$629.39 when a fake Nov 1 cutoff is forced (no ticket disappears from that window).

Do not invent the ledger, do not call Kalshi portfolio APIs, and do not move money to perform this test.
