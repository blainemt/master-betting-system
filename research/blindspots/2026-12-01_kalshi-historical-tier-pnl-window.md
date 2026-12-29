# Kalshi /historical tier: the "missing pre-September history" is not missing, and the book P&L check will silently shrink as the cutoff moves

Date: 2026-12-01, 3:30 AM PT (America/Los_Angeles). Pass 2. Owner: Results & Grading (primary), Risk & Bankroll, Codex Manager (script change).

## Claim being tested
LEDGER.md "Book P&L walk (Dec 1, 2026, 3:05 AM PT)" says: "Implied lifetime P&L −$2,801.02 … the $2,171.63 gap is missing pre-September history, not a cash break." `scripts/jsonl_vs_api_coverage.py` walks P&L only from `/portfolio/fills` + `/portfolio/settlements`, and hardcodes a footnote for one Sep 24 ticket because "this pull's settlements endpoint no longer returns" it.

## Verdict
1. The history is **not missing**. Kalshi moved it to the historical tier. Read-only GETs at 3:28–3:35 AM PT:
   - `GET /trade-api/v2/historical/cutoff` → `trades_created_ts` and `market_settled_ts` = 2026-10-02T00:00Z, `orders_updated_ts` = 2026-11-17T00:00Z.
   - `GET /historical/fills` (all pages): **528 fills**, 2024-11-25 → 2026-09-26; **526 not in `/portfolio/fills`**, on 486 tickets (Feb–Sep 2026 mostly).
   - `GET /historical/positions` (all pages): **484 event positions**, realized P&L **−$1,991.26**, fees **$181.27**, net **−$2,172.53** on $4,659.75 traded; 6 winning events (+$350.90). This matches the LEDGER gap (−$2,171.63) to within $0.90. The gap is fully explained by tickets, not by a cash break.
   - Largest losers: KXWCGAME-26JUN20GERCIV −$145.15; KXNEXTTEAMNBA-26LJAM −$121.47 realized on $1,125 traded; a multigame extended parlay −$102.99.
2. **The window is a moving target.** The Sep 24 ticket vanishing from `/portfolio/settlements` is the cutoff at work, not an API glitch. When the cutoff advances past Oct 17 and then Nov 1, `jsonl_vs_api_coverage.py` will drop real tickets from its "API set" without error. On the Risk typed-ticket copy (Nov 30 9:44 PM pull) the shares that would disappear are:

| Ticket opened (PT) | Realized tickets | Staked | P&L |
|---|---:|---:|---:|
| Sep 26 – Oct 16 | 28 | $118.81 | −$93.73 |
| Oct 17 – Oct 31 | 67 | $349.20 | −$314.05 |
| Nov 1 – Nov 16 | 82 | $141.27 | −$139.13 |
| Nov 17 – now | 92 | $221.52 | −$76.67 |

   So the "window P&L" printed by the script will mechanically improve from −$629 toward −$77 as older tickets age out, and the coverage check will start reporting jsonl tickets "not in API". That is a fake improvement that a bot could report as progress.
3. `/portfolio/orders` already only goes back via its own cutoff (Nov 17 for updates); no script in `scripts/` calls any `/historical/` endpoint (grep). Any fill/RFQ/order audit that relies on live orders before Nov 17 is incomplete.

## Side check: jsonl backfill (0152bb35e) verified
Per-ticker sum of jsonl `pnl` over `settlement` **and** `close` rows = **−$629.39** on 271 tickets, zero per-ticker diffs vs the Risk typed tickets. Pass-1 finding #1 is fixed. Trap left: summing only `event=="settlement"` rows gives **−$718.58** (close rows carry the cash-out offsets). Any bot summing settlement rows alone overstates losses by $89.19.

## Money at stake
High on reporting integrity: lifetime realized trading loss is about **−$2,802** (−$2,172.53 historical + −$629.39 window), funded by **<redacted>** net deposits (245 deposits, including $413 in Oct and <redacted> in Nov). Bot reports that quote the window or the "bankroll" alone understate the burn by about 4.5x. Future: up to **−$552** of window losses (Sep 26–Nov 16 rows above) can silently drop out of the P&L check as the cutoff advances.

## Confidence
High (live read-only API, all pages, numbers reconcile to within $0.90). Unknown: which of the 484 historical events were Blaine's own manual bets vs bot tickets; the WC/NEXTTEAM events look manual, so do not use the historical tier as model OOS evidence without labeling.

## Reproduction
Scratch copies: `/workspace/scratch/blindspots_2026-12-01/p2/` (`raw_pull.json`, `hist_fills.json`, `hist_positions.json`). Signed GET helper as in `jsonl_vs_api_coverage.get_req()`; paginate `/trade-api/v2/historical/fills` and `/trade-api/v2/historical/positions` (`event_positions`) with `cursor`.

## Concrete test / fix
- Codex Manager / Results & Grading: extend `jsonl_vs_api_coverage.py` to union `/portfolio/fills` with `/historical/fills` (dedupe on `fill_id`) and settlements with `/historical/positions` for tickets older than `market_settled_ts`; remove the hardcoded SEP24 footnote. Pass condition: lifetime walk = cash + mark − net deposits to within $1, and the Sep 26–now window total stays −$629.39 when re-run after the cutoff advances (test by forcing a fake cutoff of Nov 1 and checking no ticket disappears).
- Risk & Bankroll: report lifetime realized P&L (−$2.8k) next to window P&L in every bankroll note; label historical-tier tickets manual vs bot before any calibration use.
