# Injury / lineup lag study — does Kalshi lag sportsbooks, and is any stale window tradeable after fees?

Written Dec 16 2026. Research only. No database (`.db` / `.sqlite`) was opened. All inputs are derived files (parquet, csv, json, md) found by listing directories; all outputs are in `research/freebuff_runs/`.

## Verdict
**No tradeable stale window is shown, and the lag question is still not resolvable at minute scale.** The newer derived files after Dec 8 add a strong inventory of timestamped injury-report and lineup events (95 late NBA official events, 72 of them within 60 min of tip, plus ESPN NBA/NHL transitions and DraftKings game-line snapshots), but they contain **no Kalshi quotes and no book prop quotes after Dec 8**. The 60-second Kalshi/book capture from Dec 8–16 exists only in `shadow_quotes.db` (off-limits under the task rules) and has no derived CSV/parquet export. On the E3 cache through Dec 8, raw news transitions rarely move Kalshi in the expected direction, book quote refreshes arrive before Kalshi's next poll, and expected-value after Kalshi fee is negative in every group with confidence intervals at or below zero. Realized-outcome samples are small and contaminated by post-tip/in-game updates.

## 1. Capture inventory and what is usable

### 1a. Official NBA injury report editions (true publication slot, Dec 8–16)
Parsed 381 text editions (`research/availability/snapshots/*/nba_official/*.pdf.txt`). 48 half-hour editions per day for Dec 8, 9, 10, 11, 12, 13, 15; 45 for Dec 16 (ends 10:00 PM ET); **Dec 14 is missing**.

| measure | n |
|---|---:|
| same-day report transitions (pre-tip) | 152 |
| transitions within 180 min of tip | 95 |
| transitions within 60 min of tip | 72 |
| transitions within 30 min of tip | 29 |
| late (≤180 min) to **Out** | 53 (18 newly listed Out, 35 downgraded to Out: 27 Q→Out, 7 Doubtful→Out, 2 Avail/Probable→Out) |
| late (≤180 min) to **Available/Probable** | 38 (34 Q/D/Out→Available/Probable, 4 other→Available/Probable) |
| late (≤180 min) to Questionable/Doubtful | 4 |
| lead time for late Out moves | median 60 min (IQR 30–60, range 30–150) |

Late events by report day: Dec 8: 5; Dec 10: 26; Dec 11: 2; Dec 12: 19; Dec 13: 11; Dec 15: 4; Dec 16: 28. Examples on Dec 16: Curry Q→Out at 21:30Z (150 min before tip), Melton not listed→Out at 23:30Z (30 min), Hartenstein Q→Out at 02:30Z (30 min), Hyland Q→Out at 02:00Z (30 min). The 53 late Out count includes G-League/two-way roster listings; prop-relevant players are a subset.

### 1b. ESPN injury snapshots (Dec 8–16, ~30 min cadence)
Parsed 153 NBA + 153 NHL snapshots (`*_inj_*.json`). Median gap 29.8 min; **max gap 1,383 min (~23 h) across the Dec 13–15 capture gap**. NBA: 884 status transitions (255 newly listed Out, 191 newly listed Day-To-Day, 438 removed from report); to-Out events with a same-day tip n=255, 53 within 180 min, 24 within 60 min. NHL: 424 transitions (71 Out, 81 Day-To-Day, 48 Injured Reserve, 224 removed); to-Out with a tip n=71, 16 within 180 min, 11 within 60 min. ESPN's item `date` gives a source-update time, but snapshot detection adds up to ~30 min (and the gap loses whole windows).
**NCAAB:** all 152 ESPN NCAAB injury snapshots are empty. Only untimed Covers notes exist (Dec 16 extra HTML); there are no structured NCAAB injury timestamps and no NCAAB player-prop legs in the ticket pool (game lines only). No lag study is possible for NCAAB.

### 1c. Quote data available in derived files
- **Through Dec 8 23:19Z (E3 cache):** `ladder_*.parquet` 6,195,519 rows, `lines_*.parquet` 4,864,595 rows, `news_event.parquet` 15,951 rows. Kalshi ladder cadence median 6.6–21.5 min by window; book slots 11.5–39 min plus `news:` sweeps (E3 `step1_cadence.json`).
- **After Dec 8:** no Kalshi quotes and no book prop quotes in derived files. `research/availability/snapshots/*/nba_sb_*.json` / `nhl_sb_*.json` hold DraftKings **game lines** (moneyline/spread/total) at ~31 min median cadence (94 events with odds, 0 NCAAB). `clv_ledger.csv` has picks/closes through Dec 13 tips and graded results through Dec 9. `research/line_movement/shadow_logger/shadow_quotes.db` (STATUS Dec 16: 1,866,844 `kalshi_quotes` rows, 8,647,481 `book_quotes` rows) is **not opened**.

## 2. Prior result (E3, Dec 8) remains the benchmark
E3 found median bracket 40–71 min wide on every lag measurement, no visible Kalshi lag at that resolution, and negative net edge after fee: Pinnacle-referenced mean net edge IS −1.1c (n=224, 95% CI −1.44c to −0.75c), OOS −1.6c (n=48, CI −2.46c to −0.95c), gross +0.9c/+0.4c vs a ~2.0c fee; control ≈−3.5c. Late-scratch ground truth was n=1 `starter_scratched` and 3 `goalie_confirmed`. The new period does not add the derived quotes needed to redo that test.

## 3. Direction and size of moves after news (E3 cache, through Dec 8)

Method (`injury_lag_e3.py`): deduplicated news status transitions for NBA/NHL players (n=3,796: NBA injury 2,689, NBA lineup_confirmed 905, starter_scratched 1, NHL injury 198, goalie_confirmed 3). For each event, last Kalshi prop quote within 60 min before `first_seen_at` vs first/last quote within 3 h after; book prop over/under pairs (Bovada/Pinnacle/FanDuel) same-line same method. Matched: 957 Kalshi events (17,602 ticker legs, 903 event×player clusters) and 896 book events. **Caveat:** `news_event.first_seen_at` is recorder capture time, not source publication; generic report-membership flips (active↔out/questionable) are not all same-game scratches.

| news group | Kalshi events | Kalshi median abs move (event, last) | Kalshi legs moving ≥1 pp | share of moved legs in expected direction | median signed move among moved legs | book events | book median abs move | book dir-ok |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| injury worsen (to Out/Q/Doubtful) | 102 | 1.5 pp (IQR 0.75–2.87) | 64% | **37%** | +1.5 pp (wrong sign) | 27 | 0.0 pp (26% nonzero; 86% of nonzero right sign, n=7) | 15% all / 86% nonzero |
| injury improve (to Active) | 97 | 2.0 pp (IQR 1.0–10.0) | 73% | 52% | +1.0 pp | 64 | 1.02 pp | 30% |
| lineup confirmed (projected→confirmed) | 757 | 13.5 pp (IQR 6.75–20.0) | 83% | 51% (direction not meaningful for this event) | +1.0 pp | 803 | 0.0 pp | 22% |

Reading: **generic status transitions do not produce a clean expected-direction move in Kalshi** (only 37% of moved worsen legs fell). Large lineup-confirmed moves are final-minutes pregame trading, not a directional lineup effect. Book lines mostly do not change on these transitions; when they do move on worsen news, the sign is usually right but n=7 events.

### Who moves first
Timing (`injury_lag_e3.py`): Kalshi pre-quote age median 166 s (injury) / 200 s (lineup); Kalshi first post-news quote delay median **873 s (14.5 min)** injury / 468 s (7.8 min) lineup. Book first post-news quote delay median **63 s** injury / 14 s lineup (news-triggered book sweep), book pre-quote age 1319 s / 914 s.
Among 626 events where both venues later moved ≥1 pp: **book moved first in 82.8%**, Kalshi first 17.3%; median `Kalshi_move − Book_move` = **+11.8 min** (p25 +2.8, p75 +24.9). For injury_status only (n=48 both moved): Kalshi first 33.3%, median +7.5 min (p25 −1.7, p75 +26.5). This measures the first observable post-news quote/move, and is dominated by capture design (book has news sweeps; Kalshi polls every ~8–15 min). It shows Kalshi's first print is later, but cannot separate true reaction lag from polling cadence; E3's bracket limitation still applies.

### Edge after Kalshi fee (optimistic entry at pre-news quote)
Entry = Kalshi ask of the expected side in the last quote before news (median age 166 s); fair = Kalshi mid at last quote up to 3 h after; fee = ceil(0.07·P·(1−P)·100)/100 per contract; bootstrap 95% CI clustered by event×player.

| group | legs | clusters | mean net (last) | 95% CI | positive share |
|---|---:|---:|---:|---|---:|
| injury worsen | 1,793 | 93 | **−6.3c** | −7.2c to −5.5c | 6.2% |
| injury improve | 1,615 | 91 | **−3.7c** | −5.2c to −2.0c | 19.1% |
| lineup confirmed (assumed +) | 14,177 | 757 | **−0.87c** | −1.78c to +0.01c | 36.5% |
| all legs, first post quote | 17,602 | 903 | −3.61c | −3.82c to −3.41c | 5.9% |

Mean fee ≈1.6c. Every upper CI bound is ≤ +0.01c. This is not a tradeable stale window.

### Official Dec 8 true timestamps
`injury_official_events.csv` has 7 same-day pre-tip events on Dec 8 across 2 games. Only **1** matched Kalshi props (Ty Jerome Q→Out at 18:00Z; 20 tickers): median mid move +5.25 pp (wrong sign), net −10.1c on 20 legs from 1 cluster; **0** matched book prop pairs. n=1 cannot support a lag estimate. Kalshi prop coverage that night was 2 games / 31 players.

## 4. Newer period Dec 9–16: DraftKings game-line response (book only)
`injury_dk_news.py`: 152 official late/pre-tip NBA transitions checked, 139 matched to DraftKings game-line snapshots with pre/post quotes (median snapshot gap 31 min; Out pre age 390 s / post delay 28.5 min; Available pre age 420 s / post delay 24 min; game-clustered bootstrap by ESPN event).

| status transition | events / games | Δ team win prob, first snapshot (pp) | Δ team win prob, last snapshot (pp) | Δ spread strength (points) | zero-change first | dir-ok all |
|---|---:|---|---|---|---:|---:|
| to **Out** | 72 / 32 | −0.64 (−1.90 to +0.27) | −0.47 (−1.78 to +0.73) | −0.22 (−0.75 to +0.29) | 50% | 35% (zeros included) |
| to **Available** | 48 / 29 | +0.37 (−0.04 to +1.00) | +0.30 (−0.18 to +0.96) | +0.17 (−0.15 to +0.58) | 60% | 38% (zeros included) |

Typical status changes move the DraftKings game line by less than 1 pp and often not at all; only star-level news moves it visibly (e.g. Curry Q→Out Dec 16: GSW win prob −7.06 pp, spread −3.0 pts; Dec 16 SAS@TOR Wembanyama/Harper confirmations/outs: Toronto −6.68 pp, −4.0 pts). Multiple players in the same game share the move; the game-clustered CIs include zero. **No Kalshi quotes exist in derived files for this period, so neither lag nor edge can be tested.**

## 5. Realized outcomes of legs affected by late scratches
- **Lineup backtest (Dec 3–8, `LINEUP_BACKTEST.md` / `lineup_signal_tests.csv`):** no flag passes fit-then-test. NBA YES with ≥15% minutes drop: fit excess +0.277 (n=2), test −0.145 (n=8, 5 games, 95% CI −0.606 to +0.204); NBA NO ≥15% drop test +0.056 (n=21, CI −0.147 to +0.166). NBA YES `teammate_newly_out`: fit −0.101 (n=25, 1 game), test −0.044 (n=108, 6 games, CI −0.188 to +0.096). NHL points NO with ≥10% TOI drop: fit +0.027 (n=46), test +0.142 (n=20, 11 games, CI +0.025 to +0.222) — tentative but 20 legs; NHL NO ≥15% drop test +0.169 (n=5, CI +0.123 to +0.249) — tiny. Verdict there: tentative, unproven, not a rule.
- **Dec 8 placed-ticket legs hit by availability news (`injury_outcomes.py`, joined to `clv_ledger.csv`):** 5 unique legs: Keldon Johnson 2+ REB YES **hit**; Dylan Harper 2+ REB YES **miss**, 2+ AST YES **miss**; Mackie Samoskevich 2+ PTS NO **hit**; Porter Martone 2+ PTS NO **void**. Summary 2 hit / 2 miss / 1 void, against the Dec 8 baseline of 520 graded legs at 83.6% hit (434/519). Not a clean pregame-scratch test: Keldon Johnson's status update was post-tip (he played 16 min), and others were Day-To-Day/near-tip alerts. n too small.
- **H10b forward scratch props (scored Dec 16):** 16 qualifying markets across 4 player-events (Tyrese Haliburton, Klay Thompson, Draymond Green, De'Anthony Melton); cost 7.55, P&L −1.90 at C=1, ROI −25.2% (reported 95% CI −37.9% to −16.0%). All triggered legs were in-game exits or post-tip scratches; **0 pregame scratch events** triggered. Rejected as a rule.
- **Low-alt YES / minutes-collapse direct outcome:** the sample is the lineup-backtest rows above; no new box-score/minutes join exists for Dec 9–16 in the listed derived files.

## 6. Exactly what capture is missing
1. **Kalshi and book prop quotes after Dec 8.** They are captured at ~60 s in `shadow_quotes.db` (`kalshi_quotes`, `book_quotes`, `news_events`, `windows`, `meta_ticker`) but no derived CSV/parquet export exists; the task rules forbid opening the `.db`/`.sqlite` files. Needed: read-only derived export of `kalshi_quotes` (ts, ticker, yes/no bid/ask + size), `book_quotes` (ts, book, sport, event, market, side, points, price, src_age), `meta_ticker` (tip_ts, ticker, event), and `windows`/`news_events` (anchor, publish_ts, publish_quality, sport, team, player), ideally covering all 14 nights. Only derived analysis exists so far: `shadow_book_lead/IS_night2_2026-12-10.md` has **n=1 tradeable IS event** through Dec 9 PT (Dec 8 KXNHLGAME-26DEC08COLSTL; book_move 0.0152, Kalshi entry 0.52 → exit 0.51, net −5.0c after fees); OOS (Dec 15–21) is not scored yet. Capture also has a gap from Dec 13 3:30 PM PT to Dec 15 10:02 PM PT (DB corruption/disk-full recovery documented Dec 15), so Dec 15 OOS is partly lost.
2. **True source publication times.** Official NBA report editions give 30-min slots but Dec 14 reports are missing and Dec 16 ends 10 PM ET; ESPN snapshots are ~30 min with a 23 h gap and are membership-based; NHL scratches in the shadow logger are detect-time only; NCAAB has no injury feed (all ESPN snapshots empty) and only untimed Covers notes on Dec 16. Beat-reporter/team-announcement timestamps are needed for minute-scale lag.
3. **Outcomes linked to pregame scratches.** Existing graded legs stop at Dec 9; lineup backtest covers Dec 3–8 (n=2–46 per flag); H10b had 0 pregame triggers. Needed: box-score player minutes/TOI for Dec 9 onward joined to a pregame status-change table, plus Kalshi DNP/void rule confirmation.
4. **Prop-level book quotes after Dec 8.** Availability scoreboards provide only DraftKings game lines at ~31 min resolution; without Kalshi props and book props on the same event/market/line there is no lag or post-fee edge estimate for Dec 9–16.

## Files produced (all in `research/freebuff_runs/`)
- `injury_parse_official.py` → `injury_official_events.csv`, `injury_official_summary.json`
- `injury_lag_e3.py` → `injury_news_lag_events.csv`, `injury_news_lag_kalshi_legs.csv`, `injury_official_dec8_quotes.csv`, `injury_news_lag_summary.json`
- `injury_dk_news.py` → `injury_dk_news_events.csv`, `injury_dk_news_summary.json`
- `injury_espn_inventory.py` → `injury_espn_events.csv`, `injury_espn_summary.json`
- `injury_outcomes.py` → `injury_outcomes_summary.json`

## 5-line summary
1. New derived data adds 95 late NBA official injury-report transitions (53 to Out; median 60 min before tip), plus ESPN NBA/NHL transitions, but no derived Kalshi or book prop quotes after Dec 8.
2. E3 cache through Dec 8 shows no clean expected-direction Kalshi move after generic news (only 37% of moved worsen legs fall); book quote refreshes arrive earlier (median 14–63 s vs Kalshi 8–15 min), but that is mostly capture cadence.
3. Optimistic pre-news Kalshi entry loses after fee: injury worsen −6.3c (95% CI −7.2c to −5.5c), improve −3.7c (−5.2c to −2.0c), lineup confirmed −0.87c (−1.78c to +0.01c).
4. Post-Dec 8 DraftKings game lines barely move on status changes (Out −0.64 pp first snapshot, CI −1.90 to +0.27; Available +0.37 pp, CI −0.04 to +1.00); realized scratch-leg samples are tiny (Dec 8 placed hits 2 hit/2 miss/1 void; H10b forward n=16 markets, ROI −25.2%).
5. To resolve lag/tradeability, export the 60 s `shadow_quotes.db` tables to derived files (or run `analyze_book_lead_v3.py`), add true publication timestamps and box-score outcomes; verdict: **no tradeable stale window shown; current derived data cannot resolve minute-scale lag**.
