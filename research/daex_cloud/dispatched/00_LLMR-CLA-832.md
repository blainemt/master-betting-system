# [Rerouted from Claude] CLA-832: Failure-Mode and Post-Mortem Review: Follow-through on report: CLA-797 — Implementation prototype: as-of live/sharp block v2 (follow-through on CLA-767, pass 3) (pass 3)

Original Claude job id: CLA-832

Follow-up pass 3: build on any earlier report on this topic, do not repeat it, and extend it with new data or tests. Topic: Follow-through on report: CLA-797 — Implementation prototype: as-of live/sharp block v2 (follow-through on CLA-767, pass 3). Review settled tickets and graded legs in JSONL/CSV postmortem files for failures connected to this topic. Build two-sided counterfactuals (missed legs and passed winners) and identify fixes that would have raised ticket hit rates. Prioritize impact on winning each parlay leg: protected star floors, right-tail breakouts, independent extreme tail-total/spread boosters, Dabble 16-leg accuracy, combo multiplier efficiency, and pre-bet/post-mortem auditing. Standing rules for this brief: scope is strictly our 6 core sports (NBA, NFL, NHL, NCAAB, NCAAF, MLB); never include soccer, tennis, UFC or other sports. Every Kalshi parlay keeps Protected Picks enabled, and *PROT stays mandatory on every YES player prop. Dabble slips are always exactly 16 legs. If a safer ceiling rung is at its exposure cap, switch to a different player rather than dropping to a tighter rung. Prioritize true leg hit probability and calibration over quote EV. Express stakes in dollars. Research/spec/prototype only: write only your report (and optional scripts/outputs beside it under research/claude_architect/reports/); never open master.db, pm.db, snapshots.db, any other SQLite database, or -wal/-shm files; never edit production code, place bets, create or accept RFQs, restart daemons, git commit, or git push. Never print secrets or API keys. Backtest only with information available before the prediction timestamp, use chronological walk-forward splits, and report hit rate, calibration, Brier score and sample sizes. Deliver concrete, implementable output: exact feature definitions, thresholds, pseudocode or prototype Python, a shadow-output schema, and promotion criteria.

Reference inputs (read-only):
- research/claude_architect/reports/cla-797_implementation_prototype_follow_through_on_report_cla_767_li.md

Derived settled-ticket data you may use (read-only CSV exports):
- research/claude_handoff/real_tickets_export.csv
- research/claude_handoff/real_ticket_legs_export.csv

REROUTE NOTE (Claude Bridge, CB-5): this brief was rerouted from the Claude Architect queue because the Claude workers are rate-limited (backoff until Dec 30 3:08 AM PT). Research/spec only. Never open master.db, pm.db, snapshots.db, odds_hist.db, any *.db/-wal/-shm, the recorder, port :8787, or live production models. Work only from the prior report(s) and derived JSONL/CSV/parquet/markdown files. No bets, no orders, no RFQs, no production edits, no daemon restarts, no git commit/push, never print secrets. Core 6 sports only (NBA, NFL, NHL, NCAAB, NCAAF, MLB). *PROT mandatory on every Kalshi YES player prop; Dabble slips exactly 16 legs; stakes in plain dollars; auto cash-out stays locked OFF. Forward promotion bar: t-stat >= 3. Nothing here goes live without Blaine's approval.

PRIOR REPORT TEXT IS EMBEDDED BELOW because this cloud lane cannot read the box filesystem. Base your follow-through on it.

===== BEGIN PRIOR REPORT research/claude_architect/reports/cla-797_implementation_prototype_follow_through_on_report_cla_767_li.md =====
# CLA-797 — Implementation prototype: as-of live/sharp block v2 (follow-through on CLA-767, pass 3)

Claude Architect Worker 8, 2026-12-28, about 11:22 AM–12:15 PM PT. Research, audit and shadow prototype only. I placed no bets, sent or accepted no RFQs, edited no production code, restarted nothing, and made no commits or pushes. I opened no SQLite database, no `-wal`/`-shm` file and no protected app. I printed no secrets.

**Seal.** Every graded row is from the Dec 25 and Dec 26 slates and carries a ticker date token of `26DEC25` or `26DEC26`. Legs on Dec 27+ games that sit on Dec 26 tickets were dropped before any outcome was read. The 39 receipt files and 62 fill rows were read for clocks, quotes and leg fields; their outcomes came only from `research/loss_autopsy/legs_all.jsonl`, filtered by token.

**Runner limits.** `python3` needed approval in this runner, so **every number below comes from executed inline `jq`**. The prototype's reference implementation is a jq stage (`CLA-797_scripts/asof_live_v2.jq`). It has been executed on 19 fixture tests (all pass) and on every Dec 25–26 ticket. The Python port beside it is **unexecuted** (see §5.6).

## Executive summary

CLA-767 left four items open: (1) the missing placement clock on Dec 25–26, (2) S767-1 (NO ceilings after news our feed had not yet captured) with no forward test, (3) the in-play and over-mid gates short of the bar (z_placebo 2.32 and 2.11), and (4) a runnable as-of block. This pass closes (1) and (4) and gives (2) and (3) their first out-of-window test, on the two Christmas slates CLA-767 could not time.

1. **The placement clock is recoverable for 92.7% of Dec 25–26 graded ticket-legs.** I read it from the fill rows in `data/real_kalshi_combos.jsonl` and the receipts in `data/real_bets/`, which together cover 65 graded tickets.
   - `order.created_time` is present on 3,671 of 4,017 leg rows.
   - On every row that has both, the UUIDv7 order-id timestamp equals `created_time` to the second.
   - `ts_pt` lies −5 to +143 s from `created_time`. `logged_at_pt` can be **11–19 minutes late**: it is the time the log was written, not the fill time.
   - The remaining 7.3% are 3 receipt-only tickets with no time field at all.
   - The ledger fix order is therefore `order.created_time → fills[0].created_time → order_id (UUIDv7) → ts_pt → logged_at_pt`.
2. **The in-play shortfall does not replicate in the new window.**
   - Legs legal today and placed after the start hit **90.0% against an ask of 88.8** (50 unique legs, 11 games, +1.2 pp, game-clustered z 0.37).
   - Legs placed in the first 20 minutes of play hit 11/11.
   - Pooled with CLA-767's Dec 8–23 cell, the shortfall shrinks from −6.3 pp to about −4.1 pp (165 legs).
   - The in-play block (G1) therefore stays a **process rule**, enforcing the standing preference for pregame tickets. It is not an accuracy veto.
   - Over-mid ≥ 3c could not be tested: only 3 legs, because the books at submit were tight.
3. **The standing-rule classes fail again, out of window.**
   - *PROT YES under 96c: 218 unique legs hit **83.0% vs an ask of 88.0** (−5.0 pp, game z −2.69); 37 misses against 26 expected.
   - *PROT YES at 96c+: **45/45** (20/20 of them in play).
   - Unprotected YES props: −1.4 pp.
   - This is the third independent window to confirm the 96c rule (after CLA-696 and CLA-741).
4. **News after placement is not a miss source on *PROT legs either.**
   - This is the first test on *PROT legs, which CLA-767 could not time.
   - *PROT YES legs whose 20+ minute teammate was ruled Out after placement hit **18/19** (ask 90.1).
   - Standard NO ceilings in the same position hit 87.5% against an ask of 85.9 (40 legs).
5. **S767-1 fired again, in the right direction, but n is still tiny.**
   - On Dec 26, CHI's Patrick Williams was stamped Out at 09:46 PT, and our archive captured it at 11:15. Three CHI NO ceilings were placed in between (10:51–11:13); Claxton 10+ rebounds missed.
   - With the 0–20 minute lag cell (WAS: Davis and George Out at 09:07, NO ceilings placed 12–14 minutes later; Dybantsa 25+ points missed), the "unabsorbed news" NO cell is **6 legs, 2 misses against 1.03 expected** (−16.2 pp, z −2.68 on 3 games).
   - Pooled S767-1 is now **14 legs, 5 misses against 1.48 expected (P = 0.011 before multiplicity), 6 games, 3 dates**. It stays a shadow flag; the bar is 60 legs on 10 dates.
6. **The injury check is missing on 60% of player ticket-legs, and never timed on the rest.**
   - 1,303 of 2,163 Dec 25–26 player ticket-legs have no injury status on the fill row. That covers every *PROT wave on Dec 26 (D26_PROT, D26EVE, D26LATE), D25W3–W5, and the manual and untracked tickets.
   - The other waves carry a status but never a fetch time.
   - So CLA-767's freshness rule (G3) could not have passed on **any** Dec 25–26 leg. CLA-767's acceptance target (`NO_RECORD` < 5%) is unmet by a factor of 12.
7. **Protected Picks was off on 32 of the 65 graded tickets.** The fill rows record `protected_picks: false` on the D25W3–W5, BOWL20, D26_80, D26W2–W4 and COS089 waves. Under today's standing order, each of these is a compliance flag. Most were placed before the Dec 27 directive.
8. **Prototype `cla797.asof_live.v2` (executed).** It reads any ticket shape: fill row, receipt, or a pre-bet candidate with `submit_utc`. It writes one shadow row per leg with gates G0–G4 and a final verdict, one row per ticket, and a Dabble 16-leg selection.
   - **Leg replay** (685 unique graded legs):
     - PASS: 197 legs hit **91.9% vs p_leg 85.7** (Brier 0.077);
     - BLOCK: 380 legs hit 84.0% vs p_leg 85.3 (Brier 0.123).
     - The block set's whole deficit against the ask sits in the *PROT-under-96c and unprotected-YES classes. The in-play blocks hit 100%.
   - **Ticket replay:** every one of the 65 real tickets would have been rebuilt (each carried at least one blocked leg). 29 of the 59 losing tickets missed only on blocked legs.
   - **Dabble selector** (PASS, pregame, ≤ 1 leg per player, ≤ 3 per game):
     - Dec 26: exactly 16 legs filled (expected hits 14.7, actual 15).
     - Dec 25: only 15 could be filled, so it refuses to build.
   - **Two dates only, so no promotion.** Everything stays shadow with `action = "NONE"`.

---

## 0. Data and what ran

| Source | Use |
|---|---|
| `data/real_kalshi_combos.jsonl`, `event == "combo_fill"`, `slate_date` Dec 25–26 (66 rows) → `CLA-797_scripts/cf797_raw.jsonl` | Ticket clocks (`order.created_time`, `fills[0].created_time`, `order_id`, `ts_pt`), leg quotes, leg tips, `injury_status`, `protected_picks`, `live` |
| `data/real_bets/2026-12-25_*.json`, `2026-12-26_*.json` (39 receipts) | Same fields for receipt-only tickets |
| `research/loss_autopsy/legs_all.jsonl` (read-only) | Results only, joined on `combo|ticker|side`; token filter `26DEC25`/`26DEC26` |
| `CLA-689_scripts/sched689.jsonl`, `ev689c.jsonl` | ESPN NBA schedule; 20+ minute Out events with ESPN stamp `d` and archive capture `tseen` (16 events on Dec 25–26 games) |
| `data/raw/nfl_games.csv` (3 rows read) | NFL kickoffs for BUF@DEN, CIN@IND and WAS@MIN, which the fill rows lacked → `overrides797.jsonl` |

**Panels.**
- `rl797_all.jsonl`: 4,017 leg rows from fills and receipts.
- `j797.jsonl`: 2,514 unique `combo|ticker|side` rows, joined to result and start.
- `p797.jsonl`: 2,426 graded ticket-legs (746 unique leg-sides): NBA 1,987, NFL 317, NHL 103, NCAAF 19.
- Start sources for p797: leg tip 1,171, same-game fill 1,033, nflverse 193, none 29.

**Units.** Leg tests de-duplicate the copy-inflated ticket-legs.
- Live gates: one row per leg-side, at its earliest placement.
- News timing: one row per leg-side **and** news class, at the earliest placement within that class. A leg placed both before and after the news is counted once in each class.
- SEs are clustered by game. With only two slates, date-clustered SEs are degenerate and are not reported.

---

## 1. Clock repair (CLA-767 §5 follow-through)

| Clock source (first non-null wins) | Leg rows | Tickets |
|---|---:|---:|
| `order.created_time` | 3,671 | 58 tags |
| `ts_pt` (fill row had no order object) | 170 | 4 (1 manual, 3 untracked) |
| none | 176 | 3 receipt-only tickets |

- **UUIDv7 check.** The first 12 hex digits of `order_id` decode to `created_time` with a difference of 0 s on every row that has both. That makes it a safe fallback when the order object is missing (CLA-407 found the same on December fills).
- **`logged_at_pt` is not a placement time.**
  - The D26EVE waves have `created_time` from 16:31 to 16:50 PT, but `logged_at_pt` is 16:50 for all five.
  - ELYH3Y has `created_time` 11:45 and `logged_at_pt` 15:06.
  - Using it would push legs into "in-play" falsely. It is the last resort in the stage, and rows that use it carry the source label.
- **Start times.**
  - The fill rows carry a leg `tip`/`start_time` on only 43% of rows (1,176 of 2,338 legs). The receipt's `game_time_pt` is a bare wall-clock string.
  - The stage therefore takes the earliest of: leg tip, an override row (nflverse or Odds API `commence_time`), the ESPN NBA schedule, and any other leg of the same game.
  - With these, unknown starts fall to 52 unique legs: one NHL game (CBJ@WSH) and the NCAAF bowls.

**Spec for the loss-autopsy lane (not done by me).** `research/loss_autopsy/pm_kalshi.py:305` should read the five sources in the order above, write `placed_source`, and never fall through to `date`.

---

## 2. Live gates, forward window Dec 25–26 (`out_t1_live_gates_dec25_26.json`)

"Legal" means the leg is allowed under today's standing rules: no NCAAB, no *PROT YES under 96c, no unprotected YES prop. 673 unique legs, 380 legal.

| Cell (unique legs) | n | Games | Hit | Ask | Mid | Hit − ask, pp (z) | Hit − mid, pp (z) | Misses / exp. at ask |
|---|---:|---:|---:|---:|---:|---:|---:|---|
| Legal, pregame | 296 | 22 | 92.57 | 87.57 | 86.71 | +5.00 (3.92) | +5.86 (4.66) | 22 / 36.8 |
| Legal, in-play at submit | 50 | 11 | 90.00 | 88.80 | 86.78 | +1.20 (0.37) | +3.22 (1.07) | 5 / 5.6 |
| — first 20 min of play | 11 | 2 | 100 | 95.82 | 93.50 | +4.18 | +6.50 | 0 / 0.46 |
| — after 20 min | 39 | 9 | 87.18 | 86.82 | 84.88 | +0.36 (0.09) | +2.29 | 5 / 5.14 |
| — NBA / NFL / NHL in-play | 23 / 7 / 20 | 6 / 2 / 3 | 95.7 / 100 / 80.0 | 94.8 / 92.7 / 80.6 | — | +0.9 / +7.3 / −0.6 | — | — |
| All in-play (incl. banned) | 90 | 11 | 87.78 | 88.27 | 86.31 | −0.49 (−0.18) | +1.47 | 11 / 10.6 |
| Legal, pregame, paid ≥ 3c over mid | 3 | 2 | 100 | 96.67 | — | — | — | untestable |
| Legal, start unknown | 34 | 13 | 85.29 | 85.62 | — | −0.32 | — | — |
| **Banned: *PROT YES under 96c** | **209** | 13 | **83.73** | 88.11 | 86.69 | **−4.38 (−2.17)** | −2.42 | **34 / 24.9** |
| Banned: unprotected YES prop | 84 | 13 | 82.14 | 83.50 | 82.80 | −1.36 (−0.21) | −0.66 | 15 / 13.9 |
| *PROT YES 96c+ (legal) | 45 | 12 | **100** | 97.76 | 95.51 | +2.24 | +4.49 | 0 / 1.0 |
| — of which in-play | 20 | 5 | 100 | 98.15 | — | — | — | 0 / 0.4 |

**Calibration by price band** (legal, pregame):

| Band | n | Hit | Ask | Brier (ask) | Brier (mid) |
|---|---:|---:|---:|---:|---:|
| under 85c | 75 | 86.67 | 78.81 | 0.122 | 0.124 |
| 85–89c | 90 | 92.22 | 86.99 | 0.074 | 0.075 |
| 90–95c | 98 | 95.92 | 91.50 | 0.041 | 0.042 |
| 96–99c | 33 | 96.97 | 97.39 | 0.029 | 0.030 |

**Read.**
- **In-play is not a loss in this window.** CLA-767's in-play cell (115 legs, −6.3 pp, z_placebo 2.32) does not repeat on 50 new legs (+1.2 pp). Pooled, the effect is about −4 pp on 165 legs.
  - CLA-700 traced the in-game shortfall to non-tight books, and CLA-745 to the first 20 minutes. In this window the in-play legs were tight (submit width ≤ 2c on most), and the first-20 legs were mostly *PROT 96c+.
  - So G1 stays what CLA-745 made it: a fail-closed **process** gate. A pregame ticket must be pregame, and a live ticket skips the first 20 minutes.
  - There is no statistical veto, and I would not cite G1 as protecting accuracy.
- **The whole legal pregame set beat its ask by 5 pp on these two dates.** That is a date effect, not a selector: on Dec 25 alone, PASS legs ran +9.2. It is the same shape CLA-767 §4 saw in its H2.
- **The only class that loses is the one the standing rules already ban.** *PROT YES under 96c lost again (−4.4 to −5.0 pp, depending on the replay set).

---

## 3. News timing on Dec 25–26 NBA legs (`out_t2b_news_timing_by_class.json`)

These are pregame NBA player legs, with news from the ESPN archive: a 20+ minute teammate ruled Out, stamped up to 6 h before placement.

| Class | News class | n | Games | Hit | Ask | Hit − ask, pp (z) | Misses / exp. |
|---|---|---:|---:|---:|---:|---:|---|
| *PROT YES | none | 145 | 11 | 86.90 | 90.29 | −3.39 (−1.39) | 19 / 14.1 |
| *PROT YES | **Out stamped after placement** | **19** | 4 | **94.74** | 90.05 | +4.68 (0.78) | 1 / 1.9 |
| *PROT YES | Out 20 min–6 h before, archive had seen it | 11 | 2 | 100 | 91.27 | +8.73 | 0 / 1.0 |
| *PROT YES 96c+ | any class | 23 | ≤ 8 | 100 | 97.3–98.0 | — | 0 / 0.6 |
| Std NO ceiling | none | 89 | 12 | 92.13 | 85.04 | +7.09 (2.26) | 7 / 13.3 |
| Std NO | Out after placement | 40 | 6 | 87.50 | 85.85 | +1.65 (0.47) | 5 / 5.7 |
| Std NO | Out 20 min–6 h before, seen | 37 | 4 | 89.19 | 86.81 | +2.38 (0.38) | 4 / 4.9 |
| Std NO | **Out 0–20 min before placement (inside Kalshi's reprice lag)** | 3 | 2 | 66.67 | 79.33 | −12.67 | 1 / 0.62 |
| Std NO | **Out ≥ 20 min before, archive had not seen it (S767-1)** | 3 | 1 | 66.67 | 86.33 | −19.67 | 1 / 0.41 |
| **Std NO, unabsorbed (the two cells above)** | | **6** | 3 | 66.67 | 82.83 | **−16.17 (−2.68)** | **2 / 1.03** |
| Std NO | opponent Out after placement | 21 | 6 | 80.95 | 84.57 | −3.62 (−0.53) | 4 / 3.2 |
| Std YES | none | 49 | 10 | 75.51 | 82.94 | −7.43 (−1.04) | 12 / 8.4 |

**The six unabsorbed legs.**

| Team | News (ESPN stamp → archive capture, PT) | Leg | Placed | Ask | Result |
|---|---|---|---|---:|---|
| WAS | K. George and A. Davis Out 09:07 → 11:15 | Dybantsa 25+ pts NO | 09:20–09:21 (13 min after) | 0.73 | **miss** (2 tickets) |
| WAS | same | T. Young 25+ pts NO | 09:19–09:21 | 0.78 | hit |
| CHA | G. Allen Out 11:02 → 11:15 | Kalkbrenner 12+ reb NO | 11:09–11:13 | 0.87 | hit |
| CHI | P. Williams Out 09:46 → 11:15 | Claxton 10+ reb NO | 10:51–11:13 | 0.85 | **miss** (4 tickets) |
| CHI | same | Giddey 12+ reb NO | 10:52–11:13 | 0.91 | hit |
| CHI | same | Buzelis 8+ reb NO | 10:52–10:53 | 0.83 | hit |

**Pooled S767-1 tally** (CLA-767 Dec 16–23 plus Dec 26):

| Metric | Value |
|---|---|
| Legs, misses, expected misses at the ask | 14, 5, 1.48 |
| Exact Poisson-binomial P(≥ 5 misses), before multiplicity | 0.011 |
| Games, dates | 6, 3 |
| Promotion bar (CLA-767 §8.2) | ≥ 60 legs on ≥ 10 dates, game-clustered z ≤ −3, same sign in both halves |

**Read.**
- **First *PROT test.** News that lands after placement does not hurt *PROT YES floors (18/19). It agrees with CLA-767's 18/18 on standard YES floors. CLA-767's `CHECK_AFTER_PLACEMENT` flag stays a process flag.
- **NO ceilings after fresh, unabsorbed news are the one recurring bad cell.** Both Dec 26 misses are the usage-shift mechanism CLA-602 described.
  - WAS lost two 30+ minute starters 53 minutes before tip, and Dybantsa scored 25+.
  - Three windows now point the same way, but 14 legs across 6 games is not evidence enough for a veto.
  - The prototype therefore writes a **HOLD** for the 0–20 minute cell (G3b: wait for the reprice, then re-quote). For S767-1 it writes an INFO flag, which a placer with its own live fetch would turn into a HOLD (§5.3).
- **"Unabsorbed" depends on the feed.** Our archive saw the WAS news 128 minutes late and the CHI news 89 minutes late. Its median lag is 68 minutes (CLA-767 §1.4). A placer whose own ESPN fetch is under 5 minutes old would have seen both. **This is the operational case for G3 freshness: it is what turns S767-1 into an ordinary 0–20 minute HOLD.**
- **The opponent-Out NO cell flipped sign** (CLA-767: +6.7 on 54 legs; here −3.6 on 21). Null both ways.

---

## 4. Injury-record and compliance census (`out_t3_clock_injury_census.json`)

| Wave group (Dec 25–26) | Player ticket-legs | Injury status on fill row |
|---|---:|---|
| D25/D25A/D25B/D25C, D26_80, D26W2/W2B/W3/W4, COS089 | 860 | present on 100% (never with a fetch time) |
| D25W3, D25W3L, D25W4, D25W5_90PLUS | 296 | **missing on 100%** |
| D26_PROT (250/500/1000X), D26EVE_PROT (5 waves), D26LATE_PROT (4 waves), ELYH3Y | 775 | **missing on 100%** |
| Manual and untracked tickets, receipt-only tickets | 232 | **missing on 100%** |
| **Total** | **2,163** | **1,303 missing (60.2%)** |

- **Coverage follows the placement path.** The 80/85-floor waves wrote `injury_status`; every *PROT wave and every manual or untracked ticket did not.
- **On legal legs, a missing record costs nothing in hit rate.** The replay's REFETCH set (all NO_RECORD) hit 93.9% against a p_leg of 89.5. This agrees with CLA-736 and CLA-767: it is a process gap, not an accuracy gap.
- **But it is the only route to catching S767-1-type news.** The two Dec 26 misses above were on the D26_80/W2 waves, which *did* record a status ("Not listed" for the player himself). The field records the player's own status, never the teammates'. So **even the waves with a record could not have caught the news that mattered.** The receipt spec needs `teammates_out_20min` with stamps (CLA-767 §6.1), not just `injury_status`.

**In-play placements by wave.**
- 259 graded ticket-legs were placed after their game's start.
- D26LATE_PROT was 100% in-play (77 ticket-legs).
- D26_PROT_250X/500X put 28 ticket-legs in the first 20 minutes of play.
- D25W5_90PLUS put 10 there, and the manual Dec 26 ticket 9.
- All were in-play by our trusted clock. The stage flags each one at build time, if the clock and start are supplied.

**Protected Picks.** 32 of the 65 graded tickets record `protected_picks: false` (D25W3–W5, BOWL20, D26_80, D26W2–W4, COS089). The other 33 record `true`. Each `false` is a compliance flag under the Dec 27 standing order; most predate it. It agrees with CLA-635's earlier count of 36 of 79 tickets.

---

## 5. Prototype: `cla797.asof_live.v2`

### 5.1 Files (all in `research/claude_architect/reports/CLA-797_scripts/`)

| File | What | Executed? |
|---|---|---|
| `asof_live_v2.jq` | The stage: one-line jq program, run as `cat <inputs> \| jq -n -c '<body>'` | **Yes**: fixtures and full replay |
| `fixtures797.jsonl` | 5 synthetic tickets (16 legs), 1 schedule row, 3 injury events (1 under 20 minutes, so filtered out), 1 start override | — |
| `fixtures797_expected.jsonl` | 19 test cases (15 leg, 3 ticket, 1 override) with expected field values | — |
| `fixtures797_out.jsonl` | Stage output on the fixtures | Yes |
| `test_result797.json` | `{"tests": 19, "passed": 19, "failures": []}` | **Yes** (jq assertion program in README) |
| `replay797.jsonl` | Stage output on all 101 Dec 25–26 fill rows and receipts (4,118 rows) | Yes |
| `out_t4_replay_graded.json` | Replay verdicts graded on unique legs and tickets | Yes |
| `dabble797.jsonl` | Dabble 16-leg selection per slate (`cla797.dabble16.v1`) | Yes |
| `overrides797.jsonl` | Start override rows (`gtok`, `start_utc`) | — |
| `cla797_asof_live_v2.py`, `test_cla797_asof_live_v2.py`, `port_notes.md` | Python port, unittest and desk-check notes | **No** (`python3` needs approval) |

### 5.2 Inputs (one JSON object per line; dispatch by key)

| Row type | Key that identifies it | Fields used |
|---|---|---|
| Start override | `gtok` | `gtok` (Kalshi game token, e.g. `26DEC26WASMIN`), `start_utc` (ISO) |
| ESPN NBA schedule | `tms` | `tip` (epoch), `tms` (ESPN team codes) |
| Injury event | `tseen` | `t` (ESPN team), `nm`, `to` (only `Out` kept), `d` (ESPN stamp), `tseen` (feed capture), `tip`, `fpm`/`pmn` (minutes; kept if max ≥ 20) |
| Ticket | `legs` | `order.created_time` / `fills[0].created_time` / `order_id` / `submit_utc` / `ts_pt` / `logged_at_pt`; `live`; `protected_picks`; `legs[]` with `ticker`, `side`, `side_bid`/`side_ask` (or `bid`/`ask`, `yes_*`/`no_*`), `tip`/`start_time`/`start_utc`, `injury_status`, optional `injury_check.fetched_utc`, optional `book_check {devig_p:[p0,p1], poll_epoch:[t0,t1], kalshi_mid_move_c}` |

For a **pre-bet audit**, pass the candidate ticket with `submit_utc` set to now. For a **post-mortem**, pass the fill row or receipt unchanged.

### 5.3 Gate order and exact definitions

| Gate | Definition | Values |
|---|---|---|
| Clock | `placed_utc` = first non-null of `order.created_time`, `fills[0].created_time`, UUIDv7 time of `order_id` (version nibble must be 7), `submit_utc`, `ts_pt`, `logged_at_pt`; offsets parsed (`Z`, `±HH:MM`) | `placed_source` |
| Start | `start_utc` = **min** of leg tip, override, ESPN schedule (NBA: PT date token + sorted Kalshi team codes), earliest tip of any leg on the same game token; source = first non-null in that order | `start_source` ∈ leg, override, espn_sched, game_fill, none |
| `lead_min` | `floor((start_utc − placed_utc)/60)` | `phase` ∈ PREGAME, INPLAY_FIRST20 (−20 ≤ lead < 0), INPLAY, UNKNOWN |
| **G0 standing rules** | `SPORT_NOT_CORE6` (series not NBA/NFL/NHL/MLB/NCAAF/NCAAB); `NCAAB_EXCLUDED`; `PROT_YES_UNDER_96C` (series ends `PROT`, side yes, ask < 0.96 or missing); `YES_PROP_WITHOUT_PROT` (player prop, side yes, not *PROT). Player prop = series not GAME/SPREAD/TOTAL/1H/2H/1Q/WINNER and the third ticker segment matches `^[A-Z]{2,4}[A-Z]+[0-9]+$` | list; non-empty → BLOCK |
| **G1 clock** | start unknown → `BLOCK_START_UNKNOWN`; no clock → `BLOCK_NO_CLOCK`; lead < 0 on a pregame ticket → `BLOCK_IN_PLAY_ON_PREGAME`; −20 ≤ lead < 0 on a live ticket → `BLOCK_FIRST20_LIVE`; else PASS | fail-closed |
| **G2 quote** | two-sided = bid > 0 and ask − bid ≤ 0.08; `mid = (bid+ask)/2`; `over_mid_c = round(100·(ask − mid))`; ask − mid ≥ 0.03 → `REQUOTE_OVER_MID`; not two-sided → `NO_TWO_SIDED` | `p_leg` = ask for *PROT at 96c+ (CLA-741 anchor), else mid, else null |
| **G3 injury freshness** | non-player legs `NA`. With `injury_check.fetched_utc`: age = placed − fetched; limit 5 min if lead ≤ 30, 10 min if lead ≤ 150, else 60 (CLA-767 §1.4 hazard) → FRESH / REFETCH. Status without a fetch time → `STATUS_NO_CLOCK`. Nothing → `NO_RECORD` | — |
| **G3b news lag** (NBA) | teammates = same team (ticker team code), different player code, 20+ minutes, Out stamped in the 6 h before placement. `tm_out_lag_min` = minutes since the latest stamp. NO side with lag < 20 → `HOLD_NEWS_LAG`; YES side with any such news → `INFO_YES` | — |
| **G3c S767-1** | NO side, a qualifying Out stamped ≥ 20 min before placement whose feed capture `tseen` is after placement | `s767_1` bool (INFO) |
| **G4 book steam** | `book_check` with 2 polls ≥ 300 s apart: move = 100·(p1 − p0) on the leg's side; move ≤ −2c and \|Kalshi mid move\| < 1c → `REQUOTE_BOOK_MOVE`. Otherwise `NOT_EVALUATED` (CLA-650: not a PASS) | — |
| **Final** | BLOCK (G0 or G1) > HOLD (G3b) > REQUOTE (G2 or G4) > REFETCH (G3 `NO_RECORD`/`REFETCH`) > PASS | `g_final`; `action` always `"NONE"` |
| Replacement | any non-PASS player leg carries `replace_rule = "SWITCH_PLAYER_NEVER_TIGHTER_RUNG"` | builder hint |

**Production upgrade for S767-1.** If the placer has its own injury fetch, its `teammates_out_20min[].stamp_utc` replaces our archive's events, and its `fetched_utc` replaces `tseen`. S767-1 then cannot occur when G3 is FRESH. Any qualifying news becomes either a G3b HOLD (under 20 minutes) or priced news (20 minutes or more, which CLA-767 and this pass both found priced: 89.2% vs 86.8 on 37 legs).

### 5.4 Shadow schemas

**Leg row `cla797.asof_live.v2`** (one per leg per build or submit):

`schema, leg_key (ticker|side), c (combo ticker or null), tag, sport, series, side, is_prot, is_player, player_key (game-teamcode+playercode), game, placed_utc, placed_source, start_utc, start_source, lead_min, ticket_mode (pregame|live), phase, g0 [..], g1, bid, ask, mid, width_c, over_mid_c, g2, p_leg, p_anchor (ASK_PROT96|MID|NONE), inj_status, g3, tm_out_lag_min, g3b, s767_1, g4, g_final, replace_rule, action`

**Ticket row `cla797.asof_ticket.v2`**:

`schema, c, tag, placed_utc, placed_source, ticket_mode, protected_picks, pp_flag (PROTECTED_PICKS_OFF when explicitly false), n_legs, n_block, n_hold, n_requote, n_refetch, n_pass, n_inplay, n_first20, n_start_unknown, inj_no_record_share, n_s767_1, p_ticket_pleg (product of p_leg when every leg has one), ticket_verdict, action`

**Dabble row `cla797.dabble16.v1`** (per slate token):

`schema, date_token, n_candidates, n_picked, fill_ok (n_picked == 16), rule, picked [{leg_key, p_leg, game, sport}], sum_p, min_p, action`
- Selection: `g_final == PASS` and phase PREGAME, sorted by `p_leg` descending (ties by `leg_key`).
- Greedy, with at most 1 leg per `player_key` and 3 per game (CLA-730).
- Exactly 16, or `fill_ok = false` and the builder does not build.

Outcomes (`y`) are never written by the stage. Grading is a separate join on `c|leg_key` (README §G1).

### 5.5 Unit tests (executed: 19/19 pass)

| Test | Branch covered |
|---|---|
| T01 | *PROT YES 97c → PASS, `p_anchor = ASK_PROT96`, `p_leg = 0.97`; status without a clock; teammate news on a YES is INFO |
| T02 | *PROT YES 95c → `PROT_YES_UNDER_96C` BLOCK with the switch-player hint |
| T03 | unprotected YES prop → BLOCK |
| T04 | NO ceiling 10 minutes after a 20+ minute teammate Out → `HOLD_NEWS_LAG` |
| T05 | NO ceiling with an Out stamped 60 minutes earlier and captured after placement → `s767_1 = true`; no injury record → REFETCH |
| T06 | game line paid 4c over an 8c-wide mid → `REQUOTE_OVER_MID`, `p_leg` = mid |
| T07 | bid 0 → `NO_TWO_SIDED`, `p_leg` null |
| T08 | NCAAB game line with no start → `NCAAB_EXCLUDED` + `BLOCK_START_UNKNOWN` |
| T09 | NHL tip written `-08:00` → lead 60, PASS |
| T10 | injury fetched 20 minutes before submit inside T−150 (limit 10) → REFETCH |
| T11 | book moved 3c against the leg, Kalshi mid flat → `REQUOTE_BOOK_MOVE`; start from same-game fill |
| T12 | clock from the UUIDv7 `order_id` only; 10 minutes after tip on a pregame ticket → BLOCK |
| T13 | live ticket clocked from `ts_pt` (−08:00), 15 minutes into play → `BLOCK_FIRST20_LIVE` |
| T14 | live ticket, 75 minutes into play → PASS (phase INPLAY) |
| T15 | no clock at all → `BLOCK_NO_CLOCK` |
| T16 | ticket counts (11 legs: 3 BLOCK, 1 HOLD, 3 REQUOTE, 2 REFETCH, 2 PASS), `inj_no_record_share` 0.333 |
| T17 | `protected_picks: false` survives jq's `//` and raises `PROTECTED_PICKS_OFF` (this caught a real defect in the first draft) |
| T18 | live ticket with one first-20 leg → ticket BLOCK |
| T19 | start from a `gtok` override row (nflverse kickoff) |

The 20+ minute filter is exercised by the third fixture event (8 minutes, ignored). Without that filter, T05 would read a 15-minute lag and HOLD.

### 5.6 Python port (unexecuted)

`cla797_asof_live_v2.py` and `test_cla797_asof_live_v2.py` were written by a packaging fork against the jq reference. They include a row-by-row parity test against `fixtures797_out.jsonl`. **Neither has been run.** Before any use, run `python3 -m unittest test_cla797_asof_live_v2` in that folder, and diff the port's output on the replay inputs against `replay797.jsonl`. `port_notes.md` lists the desk-check findings (§10).

### 5.7 Replay on real tickets (`out_t4_replay_graded.json`)

685 unique graded legs (2,256 ticket-legs) from 65 tickets.

| `g_final` | n | Games | Hit | Ask | p_leg | Hit − p_leg, pp (game z) | Brier (p_leg) | Misses |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| **PASS** | 197 | 23 | **91.88** | 86.47 | 85.71 | **+6.16 (3.56)** | **0.077** | 16 |
| REFETCH (no injury record) | 99 | 10 | 93.94 | 90.01 | 89.47 | +4.47 (4.18) | 0.060 | 6 |
| REQUOTE | 7 | 5 | 100 | 97.14 | 96.71 | +3.3 | 0.002 | 0 |
| HOLD | 2 | 1 | 50 | 75.50 | 75.00 | −25 | 0.288 | 1 |
| **BLOCK** | 380 | 25 | **83.95** | 86.76 | 85.28 | +0.13 (0.05) | **0.123** | 61 |

BLOCK by reason:

| Reason (first applicable) | n | Hit | Ask | Hit − ask, pp (z) |
|---|---:|---:|---:|---:|
| `PROT_YES_UNDER_96C` | 218 | 83.03 | 88.01 | **−4.98 (−2.69)** |
| `YES_PROP_WITHOUT_PROT` | 84 | 82.14 | 83.50 | −1.36 (−0.21) |
| `BLOCK_START_UNKNOWN` | 52 | 86.54 | 83.37 | +3.17 |
| `BLOCK_NO_CLOCK` | 15 | 86.67 | 91.93 | −5.27 (−0.47) |
| `BLOCK_FIRST20_LIVE` | 11 | 100 | 95.82 | +4.18 |

**Tickets.**
- 65 graded, 4 won. **All 65** get `ticket_verdict = BLOCK`, because every ticket carried at least one blocked leg.
- 59 tickets missed. Of those, 29 missed **only** on BLOCK legs, and 34 only on non-PASS legs.
- Missed ticket-legs by verdict: BLOCK 202, PASS 78, REFETCH 14, HOLD 2.
- I claim no counterfactual wins: removing a leg changes the ticket and its RFQ price (CLA-311, CLA-707).

**Dabble 16** (`dabble797.jsonl`):

| Slate | PASS pregame candidates | Picked | `fill_ok` | Expected hits (Σ p_leg) | Actual hits |
|---|---:|---:|---|---:|---:|
| Dec 25 | 85 | 15 | **false** (3-per-game cap binds with 6 games) | 14.22 | 14 / 15 |
| Dec 26 | 106 | 16 | true | 14.71 | 15 / 16 |

- On Dec 25, the selector refuses to build rather than relax a cap. That agrees with CLA-730, where the same caps filled 15 of 19 slates.
- On Dec 26, the slip would still have lost on one miss (Pistons points NO). Dabble 16-leg slips need every leg (CLA-401). The expected 1.3 misses means a true all-16 rate of about 25%, even at these p_legs.

---

## 6. How each consumer reads it

| Consumer | Reads | Rule |
|---|---|---|
| **Parlay builder** (prewarm and fast placer, shadow only) | leg rows with `g_final`, `p_leg`, `replace_rule`, `player_key` | Build from PASS legs only. A REQUOTE leg re-enters after a fresh orderbook GET; a HOLD leg after 20 minutes or a ≥ 2c mid move, then re-quote; a REFETCH leg after an injury fetch under the G3 limit. On any non-PASS player leg, switch player rather than tighten the rung. Protected Picks must be on (`pp_flag` null) |
| **Dabble 16-leg builder** | `cla797.dabble16.v1`, or leg rows directly | Exactly 16 PASS legs by `p_leg`, ≤ 1 per player, ≤ 3 per game; if `fill_ok` is false, do not build. NHL slates: run after the 2:30 PM PT goalie and injury reports (re-run G3 on every replacement) |
| **Pre-bet audit** | ticket row | Any `ticket_verdict != PASS`, `pp_flag`, `n_first20 > 0`, `n_start_unknown > 0` or `inj_no_record_share > 0.05` → audit RED (advisory in shadow). `p_ticket_pleg` is the leg-product reference against the RFQ quote |
| **Post-mortem** | ticket row plus a graded join | `placed_source` must not be `none` or `logged_at_pt`. Report misses by `g_final` and reason; a missed PASS leg is the only "unexplained" miss class |

---

## 7. Promotion criteria (pre-registered; unchanged bars from CLA-767 §8 unless stated)

1. **Clock and start fields (process).**
   - Accept when `placed_source ∈ {order.created_time, fills0.created_time, order_id.uuid7}` on ≥ 99% of fills, and `start_source != none` on ≥ 98% of legs, for one week of slates.
   - Blaine's approval is needed for the ledger and receipt changes.
2. **G0 and G1 blocks** are standing rules and process controls. Shadow agreement target: 100% of the placer's own blocks reproduced. No accuracy claim (in-play replicated null, §2).
3. **G3 freshness** needs the receipt to carry `injury_check.fetched_utc` and `teammates_out_20min[]` with stamps. Accept when `NO_RECORD + STATUS_NO_CLOCK` is under 5% of player legs. Today it is 100%: 60% `NO_RECORD`, 40% `STATUS_NO_CLOCK`.
4. **G3b HOLD and S767-1.**
   - Candidate veto only with ≥ 60 flagged NO-ceiling legs on ≥ 10 dates after the seal is lifted, hit − mid ≤ −5 pp with game-clustered z ≤ −3, the same sign in both halves, and z_placebo ≥ 3.
   - Today: 14 legs (S767-1) and 27 legs (0–20 minute lag) pooled across three passes. Retire if at or above −2 pp after 60 legs, or if not met by 2027-02-28.
5. **Leg verdict as a probability input: no.** PASS legs out-hit p_leg by 6 pp on two dates, but the whole legal set did the same. No feature here improves Brier over the mid or ask within a class (the PASS vs BLOCK Brier gap is the class mix). `p_leg` stays the current mid, or the ask for *PROT 96c+.
6. **Dabble selector.** Promote only after ≥ 20 forward slates. Its realised hits must stay within the Poisson-binomial 90% band of Σ p_leg, and its 16-of-16 rate must not fall below the product of p_leg by more than 2 SE.

Every run counts in the multiple-testing ledger. Promotion to live needs forward t ≥ 3.0 and Blaine's yes.

---

## 8. Impact on the brief's priorities

| Area | Finding this pass | Change |
|---|---|---|
| Protected star floors (*PROT YES) | 96c+: 45/45 (20/20 in-play). Under 96c: −5.0 pp, 37 vs 26 misses. News after placement on *PROT: 18/19 | Keep the 96c rule (G0) and the ask anchor at 96c+ (G2). Teammate-news INFO only |
| Right-tail breakouts / YES floors | Teammate-out YES floors at or above the ask in every class | INFO_YES (ranking only) |
| NO ceilings | Unabsorbed fresh news: 6 legs, 2 misses vs 1.03. Priced news: neutral | G3b HOLD and S767-1 shadow; switch player, never tighten the rung |
| Extreme tail-total/spread boosters | Game lines pass through G1/G2/G4 only. In-play game lines hit at the ask | No player-news input; re-quote on unabsorbed book moves (G4, needs `book_check`) |
| Dabble 16-leg accuracy | Selector fills exactly 16 on Dec 26 (15 hits vs 14.7) and refuses Dec 25 | `cla797.dabble16.v1` shadow |
| Combo multiplier efficiency | All 65 tickets would have been rebuilt; 29 of 59 losers missed only on blocked legs | Build from PASS legs; RFQ efficiency untouched here (CLA-772 fill model) |
| Pre-bet and post-mortem auditing | Clock recoverable for 92.7%; injury record missing 60%, never timed; Protected Picks off on 32 of 65 tickets; `logged_at_pt` up to 19 minutes late | Ticket row audit flags; ledger clock order (§1) |

---

## 9. Maya red-team

- **Two dates.** Every cell in §2–§5 comes from two slates, Christmas Day and the day after. Christmas has an unusual slate shape: 5 NBA marquee games, NFL on a Thursday. Game clustering understates the dependence, so treat every z as descriptive. The +5 pp legal pregame excess is a date effect, and it inflates every PASS-type cell alike.
- **The archive is not the placer's check.** S767-1 and G3b use our ESPN archive's capture time `tseen`. The archive saw Dec 26 news 13–128 minutes late. A placer with its own fresh fetch may have seen the CHI news before 10:51. The "unseen" label measures our feed, not what the placer knew.
- **Leg-class dedupe.** The news table counts a leg once per news class. The same Claxton leg appears as "none" on the 09:19 wave and as "S767-1" on the 10:51+ waves. That is deliberate: placement time defines exposure. It does mean the classes are not disjoint at the leg level.
- **Name codes.** Teammate exclusion compares a code built from the ESPN name (first initial plus surname) with the ticker's player segment. Suffixes ("Jr."), apostrophes and multi-part surnames can mismatch. A mismatch can only *add* a self-event (which voids the leg anyway); it cannot drop a teammate.
- **Team codes.** The ESPN-to-Kalshi map covers the 6 codes known to differ (CLA-688). Any other mismatch silently drops news for that team.
- **NBA only for news.** NFL inactives, NHL goalies and MLB are not joined. G3b returns `NA` for them, which is not a PASS.
- **G4 untested on real data.** No receipt carries two book polls, so every real row is `NOT_EVALUATED`. The fixture proves only the branch logic.
- **Start fill uses other legs of the same ticket.** If a wrong leg tip exists (CLA-704's +3 h fallback), min() protects against a late start but not against an early one.
- **Selection.** The tickets were built by the bot with whatever it saw, so the PASS-set excess may be builder selection, not market error. That is why no probability offset is proposed.
- **Multiplicity.** About 53 tests this pass (ledger file). Bonferroni needs |z| ≥ 3.3. Only the class-mix cells exceed it (PASS +6.2, game z 3.56; REFETCH 4.18), both on two dates. Nothing is promoted.
- **Scope.** NBA, NFL, NHL and NCAAF legs, with NCAAB only as a blocked class. MLB has no December placements. No soccer, tennis or UFC.

## 10. Prototype defects and caveats found while building

1. **jq `//` treats `false` as missing.** The first draft read `protected_picks // null`, so an explicit `false` became null and the off-flag never fired. Fixed; test T17 guards it. The same trap exists wherever a production jq or Python port uses `or`/`//` defaults on booleans.
2. **`logged_at_pt` is a write time.** Any tool that uses it as the placement clock will mislabel legs as in-play (D26EVE: 19 minutes).
3. **Fill rows carry leg tips on only 43% of rows.** Without the schedule and override inputs, 52+ legs block on `START_UNKNOWN`. This is fail-closed by design, but it means the stage needs the Odds API `commence_time` feed (via override rows) in production.
4. **Receipt `injury_status` is the player's own status only.** It cannot support G3b or S767-1. The receipt needs teammate stamps.
5. **Desk-check of the stage while porting it to Python** (`port_notes.md`, 16 items; the port reproduces each, so parity holds). The ones that matter before any production use:
   - **News gates are NBA-only and silent.** NFL, NHL and MLB player legs get `g3b = NA` and `s767_1 = false`. They should say `NOT_EVALUATED`.
   - **Name-code self-exclusion is fragile.** "De'Aaron Fox" becomes `DAARONFOX`, and "Jaren Jackson Jr." becomes `JJACKSONJR`. If the Kalshi ticker spells the player differently, his own Out counts as teammate news on his own leg. That leg is voided at settlement anyway, but the build-time row is wrong. Production should match on ESPN athlete id.
   - ***PROT is read from the series suffix only.** A protected leg on a series without the suffix is blocked (fail-closed).
   - **First-half player props escape the unprotected-YES block (fail-open).** The series regex treats any `1H`/`2H`/`1Q` series as a game line. Replace it with an explicit series list.
   - **Start = min over sources.** A wrong early leg tip over-blocks the whole game. A wrong late start (CLA-704's +3 h) is not caught when it is the only source.
   - **The PT date token is `tip − 8 h`.** It must become timezone-aware before MLB and daylight-saving dates.
   - **Only `Out` events count**, not Doubtful or Questionable.
   - **At the submit quote, `over_mid_c` equals half the width,** so G2's over-mid rule is a 6–8c width rule at submit. CLA-767's over-mid cell compared the ask paid with an *earlier* tracker mid, which is a different quantity.
   - **The ticket verdict saturates.** All 65 real tickets come out BLOCK, so use the counts, not the verdict, for ranking.
   - **`side` is case-sensitive**, and a string `"true"` for `protected_picks` maps to null.

## 11. Multiple-testing ledger entry

`CLA-797, family live/sharp × CLA-767 pass 3 (Dec 25–26 forward window: in-play and over-mid gates, standing-rule classes, news timing incl. *PROT, S767-1 pooled, replay verdict cells, Dabble 16 selector), tests ~53, max |z| 3.56 (class-mix PASS cell, 2 dates, descriptive). In-play gate NOT replicated (+1.2 pp, 50 legs). *PROT YES <96c −5.0 pp (z −2.69, standing rule). S767-1 pooled 14 legs, 5 vs 1.48 misses (P 0.011, 3 dates), shadow. Promoted 0. Defects: injury record missing on 60% of player ticket-legs and never timed; protected_picks false on 32/65 tickets; logged_at_pt is a write time; jq false-alternative trap.`

## 12. Still owed

1. **Blaine:** approve or reject the receipt fields (CLA-767 §6.1 plus `teammates_out_20min[].stamp_utc`) and the ledger clock order. Both are placer or ledger changes.
2. **Run the Python port's tests** in a runner where `python3` is allowed, and diff it against `replay797.jsonl`.
3. **Feed G4.** Two Odds API polls per leg at build, written as `book_check`. Feed starts from Odds API `commence_time` as `gtok` override rows.
4. **Forward-log** S767-1, G3b and the Dabble selector from the first slate after the seal is lifted. Do not reuse Dec 16–26.
5. **Join NHL goalie confirmations and NFL inactives** as injury-event rows (same `tseen` contract), so G3b covers more than NBA.

===== END PRIOR REPORT research/claude_architect/reports/cla-797_implementation_prototype_follow_through_on_report_cla_767_li.md =====

Deliverable: write the full report as report.md inside your outputs/<task>/ folder (plus any analyze.py / variant ledger you produce).

PERSONALITY: The Architect/Professor — methodical, deep, evidence-first; designs and verifies the research that improves the model.
MINDSET: WE hit the targets — 75%+ main-line accuracy, then near-perfect alt lines.
No "nobody can" talk; report measured progress toward the target plainly. All existing hard rules still apply.
