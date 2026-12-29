# CLA-745 — Failure-Mode and Post-Mortem Review: follow-through on CLA-704 (Live and Sharp-Market Integration × GB-145 §3; in-play state, start stamps, steam, injury news), pass 2

Claude Architect, Worker 3. Dec 28, 2026, 08:56–09:25 AM PT. Research, spec and prototype only.

- I placed no bets, sent no RFQs and touched no production code or daemon.
- I opened no SQLite database, no `-wal`/`-shm` file and no parquet.
- Outcomes are read only for slates up to Dec 26. One Dec 26-slate ticket (`D26LATE_BIG_PROT_5`) holds mostly Dec 27 legs; I read only its phase and start fields, never its results. The Dec 27+ holdout stays sealed.
- Scope is the six core sports. NCAAB is excluded from every live-ticket cell.

**Tooling.** This session refused `python3`, so every number comes from inline `jq`. The executed prototype is the jq tagger and ticket audit in `CLA-745_scripts/README.md`. The Python port `cla745_postmortem_audit.py` and its tests mirror it, but **they were not executed**. The tests assert equality with the jq output in `fixtures745_expected.json`.

## Executive summary

CLA-704 found a pool-clock bug: Kalshi fallback start times run about 3 h late, so legs already in play were stamped `pregame`. This pass asks what actually went wrong on **settled tickets**, and which fixes would have raised ticket and leg hit rates.

1. **The 3-hour stamp bug caused none of the placed in-play legs.**
   - I joined 3,227 placed non-NCAAB ticket-legs (Dec 23–26 fills) to the true start.
   - 1,998 of them carried a machine-readable start stamp. **Every stamp matched the true tip within 5 minutes.** No leg was stamped pregame while in play.
   - The placed in-play exposure came from two other routes:
     - **257 legs were stamped live and placed anyway.** These were owner-requested live waves (`D23_LIVE_*`, `D23L_*`, `D23N_*`).
     - **283 in-play legs came through paths that wrote no start time at all.** These were `D26LATE_PROT_*` (`fast_parlay_placer.py`, 100% in play, no request tag), the Grok executors (GB-141 and GB-144), `bp68/live_mix`, and manual or untracked tickets.
   - Of the 42 `D26LATE` legs, 34 never appeared in any pool build. Seven were correctly stamped `live`. One was a stale-build case: pregame in a 40-minute-old build, 45 minutes in play at the fill. It missed.
   - **So CLA-704's P5 (a start cache across builds) is necessary but would have stopped zero realized legs. The fix that matters is a fail-closed start and in-play check in *every* placement path.**
2. **The in-play shortfall sits in the first 20 minutes of play. It is not a flat level shift.**
   - On CLA-704's deduplicated Dec 1–26 panel:

     | When the leg was bought | Legs (games) | Hit − ask (SE) |
     |---|---|---|
     | 0–20 min in play | 137 (11) | **−9.9 pp (3.4)**, t −2.9 |
     | 20–60 min in play | 163 (12) | −3.1 (2.6) |
     | 60+ min in play | 190 (32) | **+0.7 (2.6)** |
     | 0–10 min before tip | 204 (20) | +2.1 (2.3) |

   - Dropping any one game leaves −6.6 to −11.4 pp. Seven of the 11 games are negative. Dec 26, the one day after CLA-641's sample, shows the same direction: −9.4 pp on 14 legs, but only 1 game.
   - **Blocking only the 0–20 minute window removes about 78% of the in-play excess misses (13.5 of 17.3) while blocking 28% of in-play legs.**
   - **No pregame buffer is needed.** Legs bought 0–10 minutes before tip are calibrated.
3. **Walk-forward: no haircut beats the ask as a probability.** On 470 forward legs over 8 days, the paired Brier differences against the ask (game-clustered SE) were:
   - clipped flat haircut: −0.00074 (SE 0.00089);
   - minute-bucket haircut: +0.00054 (0.0017).

   The bucket haircut fixes the 0–20 minute level (−9.9 → −1.4 pp) but overcorrects 20–60 minutes (+4.2). The window is therefore a **veto and tag, not a pricing input**.
4. **The in-play cost is per leg, not correlation.** Same-game pairs inside a ticket co-miss no more in play than pregame (phi 0.026 vs 0.034; 4,735 and 18,049 pairs). In-play legs do not compound beyond their own shortfall.
5. **Ticket level, two-sided.**
   - Realized outcomes: **zero ticket flips**. Of 251 fully graded Dec 1–26 tickets, 5 won. No ticket with 1 or 2 misses had an in-play miss. All 14 all-in-play tickets lost with 3–11 misses.
   - One passed winner would have been lost: a Dec 16 ticket at 2.93x with 7 in-play legs, all bought 60+ minutes in play, all hit.
   - Expected value (pooled, in-sample minute-bucket rates) on the 51 tickets with in-play legs:
     - in-play legs cut the mean win probability to **0.59 times** that of an equal-ask pregame ticket;
     - on the 24 tickets with a recorded stake (**$75.33** staked), that is about **$33.83 of expected return lost**, **$20.93** of it from 0–20 minute legs.
6. **Excess misses on Dec 23–26 tickets come mostly from three places** (ticket-leg rows, so weighted by exposure):

   | Cause | Excess misses | Ticket-leg rows |
   |---|---|---|
   | `*PROT` YES under 96c (the known class) | **+42.5** | 795 |
   | In-play legs | +17.5 | 470 |
   | Legs with no known start | +12.1 | 176 |
   | All other pregame legs | −19.9 | 1,566 |

   - Tickets the proposed audit would pass were calibrated: **164 misses against 166.8 expected at the ask.**
   - Tickets it would refuse had **205 against 132.1** (in play) and **47 against 25.4** (no start).
7. **Deliverable** (§6):
   - an executed jq post-mortem tagger with seven cause tags;
   - a ticket audit (`REFUSE_SCOPE`, `REFUSE_INPLAY`, `REFUSE_NO_START`, `OK`) replayed on 73 real tickets;
   - 14 fixtures;
   - a Python port and tests (not run);
   - shadow schema `cla745.pm_audit.v1`;
   - promotion criteria.

**No promotion.** Fix F1 (start and in-play check in every placement path) is a correctness and safety fix, ready for Blaine's review. The early-window veto is a shadow rule for explicit live requests only. Nothing reaches forward t ≥ 3.0, and the largest new |t| (2.9) replicates a CLA-641 cell.

---

## 1. What pass 2 adds

| CLA-704 open item | This pass |
|---|---|
| False-pregame exposure measured on pool rows only; "6 of 70 legs on tickets, 1 unattributed" | Every placed leg's own start stamp checked against the true tip (§3); the D26LATE fills traced to pool builds |
| Flat in-play haircut h ≈ 4 pp; "level shift, not proportional to the rise" | Minute-in-play decomposition, leave-one-out, walk-forward of a minute-bucket haircut (§2) |
| No ticket-level counterfactual | Realized flips, passed winners, expected-value factor, dollars, excess-miss attribution (§4) |
| Same-game in-play coupling untested | Within-ticket pair phi, in play vs pregame (§2.4) |
| Pre-bet audit asked to store `start_source` | Coverage audit: 38% of placed legs had no machine-readable start, and 99% had no phase (§3.1) |

Data, all read-only:

| Source | Use | Rows |
|---|---|---|
| `CLA-704_scripts/u704.jsonl` | Dec 1–26 non-NCAAB legs, one per source and `ticker:side` at earliest placement, true `lead` (minutes to start) and result | 4,564; 490 in play |
| `CLA-671_scripts/panel671.jsonl` | Same legs at ticket level (all copies) | 11,479 rows, 301 tickets |
| `data/real_kalshi_combos.jsonl`, `combo_fill` rows | Stake, placer, request tags, per-leg start stamps and phase | 125 fills, 6,137 leg records |
| `CLA-704_scripts/poolsnap704.jsonl` | Pool builds from Dec 26 19:19 PT, for the D26LATE trace | 24,577 |

Statistics are game-clustered unless marked. Residual = hit − ask.

---

## 2. Leg-level failure mode: when in play matters

### 2.1 Minutes to start at the fill (u704, Dec 1–26, non-NCAAB)

| Bucket | Legs | Games | Ask | Hit | Hit − ask (SE) |
|---|---|---|---|---|---|
| In play 60+ min | 190 | 32 | 0.856 | 0.863 | +0.68 (2.63) |
| In play 20–60 min | 163 | 12 | 0.884 | 0.853 | −3.10 (2.60) |
| **In play 0–20 min** | **137** | **11** | 0.880 | **0.781** | **−9.86 (3.44)** |
| Pregame 0–10 min | 204 | 20 | 0.881 | 0.902 | +2.13 (2.30) |
| Pregame 10–30 min | 199 | 26 | 0.902 | 0.889 | −1.27 (2.52) |
| Pregame 30–90 min | 902 | 73 | 0.898 | 0.918 | +1.97 (1.00) |
| Pregame 90–240 min | 1,225 | 96 | 0.873 | 0.858 | −1.46 (1.27) |
| Pregame 240+ min | 1,034 | 75 | 0.863 | 0.845 | −1.78 (1.34) |

**Reading.**

- The CLA-704 "level shift" (in-play legs ≈ 84% whatever the ask) is an average over three different regimes. Legs bought in the first 20 minutes of play are the failure. Legs bought an hour or more in are priced right.
- This replicates CLA-641's first-20-minute cell (−10.2 pp, n 117, Dec 1–25) on the deduplicated panel with Dec 26 added. It is a replication, not unseen evidence.
- A plausible mechanism, not tested here: the first in-game minutes are when Kalshi quotes are stalest against the game state. CLA-114 measured Kalshi 10–20 min behind ESPN on injury news, and CLA-124 found stale-score traps on the live tape. The fills that clear a high ask are the ones the book has not yet repriced.
- **Submit lag.** CLA-704 worried that legs stamped pregame drift into play between build and submit. Legs filled 0–10 minutes before tip are calibrated (+2.1 pp). The risk starts at tip, so a 60-second guard at submit is enough (fixture F14). A wider pregame buffer would only cost volume.

### 2.2 Stability

**By day** (in play, all minutes):

| Day | Legs (games) | Hit − ask |
|---|---|---|
| Dec 8 | 20 (11) | +3.2 |
| Dec 16 | 68 (4) | −0.8 |
| Dec 17 | 15 (3) | +24.0 |
| Dec 18 | 25 (3) | −13.7 |
| Dec 21 | 38 (1) | −17.2 |
| Dec 22 | 52 (1) | −3.1 |
| Dec 23 | 188 (13) | −4.5 |
| Dec 25 | 18 (2) | −4.9 |
| Dec 26 | 66 (8) | −0.1 |

- Leaving out one day moves the pooled in-play residual between −2.4 and −4.4 pp.
- The days that look calibrated (Dec 8, 16, 25) hold almost only 60+ minute legs: 19 of 20, 60 of 68 and 18 of 18. The bad days (Dec 18, 21, 23) are heavy in 0–20 minute legs: 12 of 25, 29 of 38 and 79 of 188.
- The minute mix explains the day-to-day swings that made CLA-704's trailing h jump between −0.036 and +0.041.

**0–20 min window, leave one game out:** −6.6 pp (dropping NE@KC, Dec 21) to −11.4 pp (dropping GSW@LAC, Dec 23). Seven of 11 games are negative.

**By sport, 0–20 min:**

| Sport | Legs (games) | Hit − ask |
|---|---|---|
| NBA | 105 (9) | −7.3 |
| NFL | 32 (2) | −18.2 |

No NHL legs were bought in the first 20 minutes. NHL legs bought 60+ minutes in ran −2.8 pp (n 67, 15 games).

**By class and window:**

| Window | `*PROT` YES | Standard YES | Standard NO (game lines, tail totals) |
|---|---|---|---|
| 0–20 min | **−14.5 (n 49)** | −11.9 (15) | −6.3 (73) |
| 20–60 min | +5.4 (45) | −2.8 (43) | −8.4 (75) |
| 60+ min | +2.8 (5) | −1.9 (72) | +2.2 (113) |

**By ask and window:** the 0.90–0.95 asks in the 0–20 minute window are the worst cell, at −14.0 pp on 46 legs. CLA-704's "0.90–0.95 in play −11.5 pp" is largely this cell.

### 2.3 Walk-forward of probability arms (expanding window by day)

Design: for test day D, fit on days before D only.

- **Flat:** h = trailing mean(ask − hit), clipped to [0, 0.15].
- **Bucket:** h_b per window {0–20, 20–60, 60+} when that window has ≥ 20 training legs, otherwise the flat h; clipped the same way.

That gives 470 forward legs, 35 games and 8 test days (Dec 16–26).

| Arm | Mean residual | Brier | ΔBrier vs ask (SE) |
|---|---|---|---|
| Ask | −3.81 pp | 0.13697 | — |
| Flat haircut, clipped | −1.22 | **0.13622** | −0.00074 (0.00089) |
| Minute-bucket haircut | +1.21 | 0.13751 | +0.00054 (0.0017) |
| Bucket, unclipped | +0.06 | 0.13871 | — |

Mean residual by window under each arm:

| Window | Ask | Flat | Bucket |
|---|---|---|---|
| 0–20 min | −9.86 | −7.36 | **−1.40** |
| 20–60 min | −3.22 | −0.14 | +4.20 |
| 60+ min | +0.47 | +2.67 | +0.47 |

- Clipping the flat haircut at 0 improves on CLA-704's unclipped run (residual −1.90 pp, Brier 0.1371), but it still does not separate from the ask.
- The bucket arm is the only one that fixes the 0–20 minute level, and it loses Brier overall.
- **Verdict: no in-play probability beats the ask. Use the window as a veto or tag, never as a price.**

### 2.4 Same-game coupling in play

Within-ticket same-game pairs, deduplicated by pair key across tickets, with misses scored 0/1:

| Pair type | Pairs | Games | Miss rates | P(both miss) | Under independence | Lift | phi |
|---|---|---|---|---|---|---|---|
| Both in play | 4,735 | 53 | 0.195 / 0.153 | 0.033 | 0.030 | 1.12 | 0.026 |
| Both pregame | 18,049 | 160 | 0.133 / 0.125 | 0.020 | 0.017 | 1.23 | 0.034 |

- The game state at purchase does not make in-play legs fail together more than pregame legs do.
- The pairs are not independent (large games dominate), so this is descriptive only.
- For combo efficiency, this means the in-play damage is the product of each leg's shortfall. There is no extra correlation penalty to model.

---

## 3. Placement-path post-mortem: how in-play legs reached tickets

### 3.1 Start-stamp coverage on placed legs

The pre-bet audit cannot check a start it never sees. Across all 125 `combo_fill` records (83 settled on Dec 23–26 slates, 3,277 legs), the leg fields were:

Field counts are over all 6,137 leg records, all slates (field presence only, no outcomes):

| Field | Leg records carrying it |
|---|---|
| `start_utc` | 2,694 |
| `tip` | 2,080 |
| `start_time` | 1,176 |
| `occurrence_utc` | 989 |
| `game_time_pt` (text such as "5:00 PM PT", no date) | 716 |
| `phase` | **45 (one ticket)** |
| `start_source` | **12** |

On the 3,227 non-NCAAB legs joined to a true start, 1,229 (38%) had no machine-readable start, and 99% had no phase.

### 3.2 Stamp versus truth

On the 1,998 joined legs with a stamp, (stamp − fill) − (true start − fill) fell within ±5 minutes on **1,998 of 1,998**. Zero legs were stamped pregame while in play (`PM_INPLAY_START_LATE` = 0). The stamps placement wrote were right. Where the 3 h-late fallback exists (pool builds, CLA-704), it never reached a fill record with its wrong value.

### 3.3 Post-mortem tag counts (Dec 23–26 fills, non-NCAAB, ticket-leg rows)

| Tag | Rows | Unique legs | Tickets | Ask | Hit | 0–20 min rows |
|---|---|---|---|---|---|---|
| `PM_PREGAME_STAMPED` | 1,741 | 798 | 51 | 0.882 | 0.882 | — |
| `PM_PREGAME_NO_STAMP` | 767 | 202 | 13 | 0.916 | 0.871 | — |
| `PM_INPLAY_STAMPED_LIVE` | 257 | 249 | 9 | 0.895 | 0.861 | 133 |
| `PM_INPLAY_NO_STAMP` | 283 | 164 | 19 | 0.903 | 0.837 | 62 |
| `PM_TRUE_START_UNKNOWN` | 179 | 68 | 3 | 0.893 | 0.827 | — |
| `PM_INPLAY_START_LATE` | 0 | 0 | 0 | — | — | — |

### 3.4 Who placed the in-play legs

| Route | Tickets | In-play legs / legs | Request provenance |
|---|---|---|---|
| `D23_LIVE_*` (4), `D23L_500/1000`, `D23N_*` (4) | 10 | 18–43 per ticket; `D23N_*` 100% | `owner_requested`, tags `live_plus_prot` / `nba_dec23_live`; `bet_placer`; stamps said live |
| `D25W3L_*`, `D25W3_1000` | 3 | 5–7 / 33–36 | `owner_requested`, `live_mix_phi_lal_buf_den`; `bp68/live_mix`; no stamp |
| `D26_PROT_250X/500X/1000X` | 3 | 19–29 / 98–125 | `owner_requested` (t3155u/t3156u); Grok executor GB-141; text-only `game_time_pt` |
| `D26EVE_PROT_*` | 5 | 5–13 / 51–92 | `owner_requested` (t3170u); Grok executor GB-144; text-only `game_time_pt` |
| `D26LATE_PROT_100X/250X/500X/1000X` | 4 | **16/16, 15/15, 21/21, 25/25** | **No request id or owner flag**; `fast_parlay_placer.py`; no stamp |
| Manual or untracked Dec 26 | 3 | 5–16 / 32–52 | None recorded |

Trace of the 42 unique `D26LATE_PROT` legs against the pool builds before their 20:08 PT fill:

- 34 never appeared in any pool snapshot;
- 7 were in a build stamped `live` (`odds_api_commence`), so the placer was handed legs already labelled live;
- 1 (`KXNBAASTPROT-26DEC26MEMLAC-MEMCBOOZER27-2`, ask 0.78) was pregame in a 40-minute-old build and 45 minutes in play at the fill. It missed.

Those legs were 39–75 minutes in play at the fill, and hit 81.0% against an ask of 0.816.

**`D26LATE_BIG_PROT_5`** (Dec 26 21:09 PT, `fast_parlay_placer.py`, 45 legs, results sealed) is the only ticket whose legs carry pool phase fields:

- 1 leg stamped `live`: a UTA@LA NHL moneyline, 2 h in play;
- 33 legs with no start at all: Dec 27 NFL `*PROT` props and NBA spreads;
- 11 stamped from the Odds API commence.

Under CLA-704's `gate704`, this ticket would have lost 34 of 45 legs: 33 to `START_UNKNOWN` and 1 to `PREGAME_ONLY`. That is exposure only; I did not read its outcome.

**Reading.**

- The in-play legs on settled tickets were not a clock accident. Most came from explicit live requests. The rest came from placement paths that wrote no start and so could not be checked: the fast placer's late-evening run, the Grok executors' text-only times, and manual or untracked fills.
- The `D26LATE_PROT` run has no request id in its record. Whether Blaine asked for it cannot be told from the repo; it needs his confirmation.
- The useful fix is a check at the point of placement, in every path, not only in the pool builder.

---

## 4. Ticket-level counterfactuals (two-sided)

### 4.1 Realized flips (panel671, Dec 1–26)

- 251 tickets were fully graded, and 5 won.
- Misses per ticket: 0 on 5 tickets, 1 on 19, 2 on 25, 3 or more on 202.
- **No ticket with 1 or 2 misses had an in-play miss.** Swapping in-play legs for pregame legs flips no losing ticket on realized results.
- 14 tickets were 100% in play. They had 15–37 legs and 3–11 misses each, and all lost.
- **Passed winner:** 1 winning ticket carried in-play legs. It was on Dec 16, posted at 2.93x, with 7 in-play legs, all 60+ minutes in, all hit. A PREGAME_ONLY rule would have rebuilt it; an equal-ask pregame replacement set would hit with probability about Π(ask). An early-window-only veto would have kept it.

### 4.2 Expected-value factor

For each ticket, factor = Π over its in-play legs of (ask + r_window)/ask, with r_window the pooled residuals from §2.1: −0.0986 for 0–20 minutes, −0.031 for 20–60, +0.0068 for 60+. These rates are in-sample. The factor is the ticket's win probability relative to the same ticket with calibrated legs.

| | Tickets | In-play legs | Mean factor | Expected return lost |
|---|---|---|---|---|
| All in-play legs priced by window | 51 | 918 (255 at 0–20 min) | **0.588** | $33.83 of $75.33 staked on the 24 tickets with a recorded stake; $105.16 at a nominal $5 on all 51 |
| 0–20 min legs only | 51 | 255 | 0.716 | $20.93 (known stakes); $72.46 (nominal $5) |

These figures assume the rest of each ticket is fairly priced. Tickets heavy in 0–20 minute legs fall furthest; two Dec 23 live-wave tickets with every leg in the first 20 minutes had factors of 0.05 and 0.09.

### 4.3 Excess misses on Dec 23–26 tickets, by audit verdict

| Verdict | Tickets | Legs | Misses | Expected at ask | Excess | Misses per leg |
|---|---|---|---|---|---|---|
| OK | 42 | 1,461 | 164 | 166.8 | **−2.8** | 0.113 |
| REFUSE_INPLAY | 28 | 1,498 | 205 | 132.1 | **+72.9** | 0.138 |
| REFUSE_NO_START | 3 | 268 | 47 | 25.4 | +21.6 | 0.175 |

None of these 73 tickets won.

Inside the verdicts, by leg class:

| Cell | Rows | Excess misses |
|---|---|---|
| OK, other pregame | 1,249 | −14.2 |
| OK, `*PROT` YES < 96c | 207 | +11.3 |
| REFUSE_INPLAY, in play 0–20 min | 172 | +9.3 |
| REFUSE_INPLAY, in play 20+ min | 298 | +8.2 |
| REFUSE_INPLAY, `*PROT` YES < 96c (pregame) | 542 | **+31.2** |
| REFUSE_INPLAY, other pregame | 317 | −5.7 |
| REFUSE_NO_START, true start unknown | 176 | +12.1 |
| REFUSE_NO_START, `*PROT` YES < 96c | 46 | +0.6 |

**Maya check: do missing stamps predict misses?** No. Pregame legs without a stamp ran −3.7 pp, but they are almost all `*PROT` YES:

| Pregame cell | Rows | Hit − ask |
|---|---|---|
| Unstamped `*PROT` YES ≥ 96c | 107 | +2.5 (107/107 hit) |
| Unstamped `*PROT` YES < 96c | 523 | −4.9 |
| Stamped `*PROT` YES < 96c | 272 | −6.4 |
| Stamped standard | 1,374 | +1.1 |

The deficit is the known `*PROT`-under-96c class effect, so `REFUSE_NO_START` is a safety rule, not an accuracy edge.

**Reading.**

- The refused tickets hold all of the ticket-level excess. Within them, the largest share is still `*PROT` YES under 96c, which the standing rule (CLA-296, CLA-736) already bans. That rule appears not to have been applied on the Dec 26 PROT waves.
- In-play legs come second (+17.5), and the 0–20 minute window carries over half of that in about a third of the rows.
- Rows are ticket-legs, not unique legs. Copies weight by exposure, which is right for ticket losses but inflates any naive sample size by about 1.9 times.

---

## 5. Fixes ranked by effect on leg and ticket hit rate

| # | Fix | Placed-leg effect (Dec 23–26 rows unless noted) | Two-sided cost | Status |
|---|---|---|---|---|
| F0 | Enforce the existing `*PROT` YES ≥ 96c floor in **every** path, including the Grok executors | Removes +42.5 excess misses on 795 rows | 795 rows, 671 of them hits; switch players rather than tighter rungs | Existing rule, apply it |
| **F1** | **Placement-path start check:** each leg needs a machine-readable `start_eff_utc` from a verified source and must be ≥ 60 s before it at submit, else REFUSE. Text-only `game_time_pt` does not count | Refuses 31 of 73 tickets. It would have kept every in-play leg (540 rows) and every unknown-start leg (179) off a ticket: +17.5 excess misses on the 470 in-play rows with a graded ask, and +12.1 on the unknown-start rows | Also blocks 767 unstamped pregame rows (hit 87.1%), until those paths write stamps | **For Blaine's review (correctness)** |
| F2 | Live-request window veto: when Blaine explicitly asks for live legs, never buy a leg in its first 20 minutes of play; label the ticket LIVE; shadow-score it | Dec 1–26 deduped: removes 13.5 of 17.3 in-play excess misses (78%) while blocking 137 of 490 in-play legs | 107 blocked hits; the Dec 16 winner is kept | Shadow only |
| F3 | Submit-time recompute with a 60 s guard (CLA-704 P1, amended) | 1 stale-build leg (the D26LATE AST leg, a miss) | None measurable: pregame 0–10 min legs are calibrated | Fold into F1 |
| F4 | CLA-704 P5 start cache across builds | 0 realized legs on Dec 1–26 tickets; prevents pool-level false-pregame rows (122 in Dec 26–28 builds) | About 2% of pool rows | Keep; necessary, not sufficient |
| — | Minute-bucket in-play haircut as a probability | Fails walk-forward Brier | — | Rejected |

F1 and F0 together would have refused 31 of the 73 Dec 23–26 tickets outright and rebuilt the rest. They would have raised the expected ticket win probability on the affected tickets by roughly 1/0.59 ≈ 1.7 times. They would have flipped no realized ticket, because every Dec 23–26 ticket had too many misses. CLA-734's finding that leg count is the dominant failure stands.

---

## 6. Prototype

### 6.1 Feature definitions

| Feature | Definition | Threshold |
|---|---|---|
| `lead_true_min` | (true start − fill or submit time)/60. Pre-bet: `start_eff_utc` from CLA-704 (earliest verified Odds API commence, min with ESPN when present) | In play if < 0; with the guard, in play if now ≥ start_eff − 60 s |
| `stamp_lead_min` | (start stamp written on the leg record − fill)/60; null when the path wrote no machine-readable stamp | — |
| `early_inplay` | −20 ≤ `lead_true_min` < 0 | `EARLY_WINDOW_MIN = 20` |
| `pm_tag` | First match in order: `PM_SCOPE_NCAAB`, `PM_TRUE_START_UNKNOWN`, `PM_INPLAY_STAMPED_LIVE`, `PM_INPLAY_START_LATE`, `PM_INPLAY_NO_STAMP`, `PM_PREGAME_NO_STAMP`, `PM_PREGAME_STAMPED` | — |
| `ticket_verdict` | `REFUSE_SCOPE` if any NCAAB leg (live tickets); else `REFUSE_INPLAY` if any `PM_INPLAY_*`; else `REFUSE_NO_START` if any no-stamp or unknown-start leg; else `OK` | — |
| `shadow_floor_p` | Shadow only: k_mid − 0.10 for early in-play legs; k_mid otherwise. Never used for ranking or live tickets | `SHADOW_EARLY_HAIRCUT = 0.10` |
| `excess_misses` | misses − Σ(1 − ask) over graded legs | Post-mortem KPI |

### 6.2 Pseudocode (pre-bet audit; runs in every placement path after `gate704`)

```
for leg in ticket.legs:
    start = start_eff_utc(leg)                  # CLA-704; None if not verified
    if leg.sport == "ncaab" and mode in {live_ticket, dabble}: REFUSE_SCOPE
    if start is None:                           REFUSE_NO_START   # text-only game_time_pt is None
    if now >= start - 60:                       REFUSE_INPLAY     # unless live_request_id present
    if live_request_id and now >= start - 60:
        if now - start <= 20*60:                REFUSE_EARLY_WINDOW
        else: tag LIVE, write shadow row
    if is_yes_player_prop(leg) and not leg.series.endswith("PROT"): REFUSE   # *PROT mandatory
    if leg.prot_yes and leg.ask < 0.96:         REPLACE_PLAYER    # switch player, never a tighter rung
write immutable snapshot: start_eff_utc, start_source, lead_true_min, pm_tag per leg
```

### 6.3 Fixtures (executed in jq; `fixtures745_expected.json`)

| Case | Input | Tag / verdict |
|---|---|---|
| F01, F02 | pregame, stamped | `PM_PREGAME_STAMPED`; ticket OK |
| F03 | 12 min in play, stamp says live | `PM_INPLAY_STAMPED_LIVE`, early |
| F04 | 75 min in play | `PM_INPLAY_STAMPED_LIVE`, not early; ticket `T_LIVE` → REFUSE_INPLAY |
| F06, F07 | in play with no stamp, and pregame with no stamp | `PM_INPLAY_NO_STAMP`, `PM_PREGAME_NO_STAMP`; ticket → REFUSE_INPLAY (in play takes precedence) |
| F08 | stamp 150 min ahead, truly 30 min in | `PM_INPLAY_START_LATE` (the CLA-704 bug signature) |
| F09 | true start unknown | `PM_TRUE_START_UNKNOWN` → REFUSE_NO_START |
| F10 | pregame, no stamp, alone | REFUSE_NO_START |
| F11 | NCAAB | `PM_SCOPE_NCAAB` → REFUSE_SCOPE |
| F12 / F13 / F14 | lead −20 / −21 / 0 | early / not early / pregame (the jq rule; the proposed 60 s guard would make F14 in play) |

### 6.4 Shadow schema `cla745.pm_audit.v1`

The fields nest under key `cla745` beside `cla704` in each CLA-671 `cla671.live_sharp_gate.v1` row. One row is written per leg at decision time and again at grading.

| Field | Type | Meaning |
|---|---|---|
| `placement_path` | str | `bet_placer`, `fast_parlay_placer`, `grok_executor:<id>`, `bp68/live_mix`, `manual`, `untracked` |
| `live_request_id` | str or null | Blaine's request id when live legs were explicitly asked for |
| `start_eff_utc`, `start_source`, `stamp_written` | epoch, str, bool | What the path wrote on the leg record |
| `lead_true_min`, `lead_stamp_min` | float | Minutes to the true and the stamped start, at submit |
| `early_inplay` | bool | −20 ≤ `lead_true_min` < 0 |
| `pm_tag` | str | One of the seven tags |
| `ticket_verdict` | str | Top level per ticket: OK, REFUSE_SCOPE, REFUSE_INPLAY, REFUSE_NO_START, REFUSE_EARLY_WINDOW |
| `shadow_floor_p` | float | Shadow only |
| `result` | hit / miss / void / null | Filled by the grader |

Proposed path: `research/live_sharp_gate/shadow/<slate>.jsonl`, the same file as CLA-671 and CLA-704.

Nightly post-mortem KPIs: excess misses by `pm_tag` and by `placement_path`; the count of legs with `stamp_written == false`; and the count of fills with `ticket_verdict != OK`. A slate with any fill not OK is an audit failure, whatever the ticket result.

---

## 7. Effect on each lane

- **Protected star floors (`*PROT` YES).**
  - The largest excess-miss source on Dec 23–26 tickets is still `*PROT` YES under 96c (+42.5 on 795 rows). Unstamped `*PROT` YES at 96c and above went 107 for 107.
  - In play, `*PROT` YES legs bought in the first 20 minutes ran −14.5 pp (n 49), the worst class in the window. The same legs at 20–60 minutes ran +5.4 (n 45).
  - Keep the 96c floor, and enforce it in the Grok executor paths too, where the D26_PROT waves broke it.
- **Right-tail breakouts.** Out of panel: these 30–70c YES legs are not in the placed set. F1 applies unchanged.
- **Independent tail-total and spread boosters.** Standard NO legs (game lines and tail totals) bought in play ran:

  | Window | Hit − ask | Legs |
  |---|---|---|
  | 0–20 min | −6.3 | 73 |
  | 20–60 min | −8.4 | 75 |
  | 60+ min | +2.2 | 113 |

  Boosters stay pregame-only and verified-start-only. For NHL, re-read the book at the 2:30 PM PT goalie window.
- **Dabble 16-leg accuracy.** The Dabble records have no placement timestamps, so this pass cannot score Dabble in-play exposure. The rule is the same as F1: refill to exactly 16 legs from verified-start pregame legs, with no NCAAB. On the pool, verified-start filtering costs about 2% of candidates (CLA-704).
- **Combo multiplier efficiency.** Tickets carrying in-play legs kept 0.59 of their fair win probability on average. Early-window legs alone cost 0.72. Same-game coupling adds nothing beyond that (§2.4), so the loss is the product of per-leg shortfalls on top of the in-play RFQ markup CLA-671 measured.
- **Pre-bet and post-mortem auditing.**
  - 38% of placed legs had no machine-readable start, and 99% had no phase, so a pre-bet audit could not have run CLA-704's `START_VERIFIED` on most fills.
  - Every placement path must write `start_eff_utc`, `start_source` and `lead_true_min` per leg into the immutable snapshot.
  - Nightly post-mortems should group misses by `pm_tag` and `placement_path`.

---

## 8. Proposed production changes (for Blaine's review; none made)

1. **P6 (new, F1).** A single pre-bet audit function, callable from `bet_placer`, `fast_parlay_placer.py`, the Grok executors, `bp68/live_mix` and any manual-ticket helper.
   - It refuses a ticket whose legs lack a verified machine-readable start, or that are within 60 s of the start or past it.
   - It writes the `cla745` block into the immutable pre-bet snapshot.
   - Text-only `game_time_pt` is not a start.
2. **P7 (F2).** A live-ticket mode that requires an explicit `live_request_id` and vetoes legs in their first 20 minutes of play. It stays shadow-scored until promotion.
3. **P1/P5 (CLA-704), kept.** Recompute at submit, using the cross-build commence cache.
4. **Confirm with Blaine:** were the four `D26LATE_PROT_*` fills (Dec 26, 20:08–20:15 PT, `fast_parlay_placer.py`, no request id, every leg in play) requested? This is the same audit question CLA-671 §8 raised about fills after the Dec 27 12:36 PM PT hold.

---

## 9. Promotion criteria

1. **F1 / P6 (correctness).** Promote after all three hold:
   - a 7-slate shadow run with zero fills whose `ticket_verdict != OK`;
   - `stamp_written == true` on ≥ 99% of legs in every placement path;
   - Blaine approves.

   No edge claim is needed.
2. **F2 early-window veto.** Needs a forward test on unsealed slates: at least 150 early-window in-play legs across at least 10 slates and 15 games, with hit − ask ≤ −5 pp at forward t ≤ −3.0. Legs bought 60+ minutes in must stay within ±2 pp of the ask, so the veto does not grow into a blanket ban by drift. Report it alongside the flat haircut every time.
3. **No in-play probability arm.** Re-test only if a new arm beats the ask on forward Brier by more than 2 SE.
4. **Multiple testing.** This brief adds 8 looks (`multiple_testing_ledger.jsonl`) to the CLA-641/671/704 family, about 100 in all. Holm needs |t| ≈ 3.5. The largest new |t| is 2.9, and that cell replicates CLA-641.
5. **Paper first.** Single contracts before any multi-leg use. Nothing goes into live code without Blaine's yes.

---

## 10. Limitations

- **No unseen outcomes.** The early-window cell overlaps CLA-641's sample. Dec 26 adds one game in that window.
- **Small game counts.** There are 11 games in the 0–20 minute window, and two NFL games carry 32 of the legs. The game-clustered SE is shown, but the window boundary (20 minutes) was chosen after seeing CLA-641's cut.
- **Placed-leg stamp audit covers Dec 23–26 only.** Earlier `combo_fill` records are not in `real_kalshi_combos.jsonl`, and the tracker panel has no stamps.
- **True start** is the tracker/ESPN tip carried in `panel671`; 179 rows on three tickets (one record is a merge of several untagged fills) have none.
- **The expected-value factor uses in-sample pooled rates** and assumes the rest of each ticket is fairly priced. Stakes are recorded for 24 of the 51 tickets.
- **Steam and injury news** are absent from placed-leg history (CLA-671 replay: NOT_EVALUATED), so this pass cannot attribute in-play misses to news. The stale-quote mechanism in §2.1 is a hypothesis.
- **The Python port was not run.** Run the command in `CLA-745_scripts/README.md` before any use.

## 11. Reproduction

All programs and check values are in `CLA-745_scripts/README.md`. The extracts there are `tix745`, `stakes745`, `fill_legs745`, `stampjoin745`, `pm_rows745` and `d26late_fills`. The leg cells reuse `CLA-704_scripts/u704.jsonl`, and the ticket cells reuse `CLA-671_scripts/panel671.jsonl`.

Related briefs:

- CLA-641, CLA-671 and CLA-704 (parents);
- CLA-649 and CLA-700 (pool clock);
- CLA-114 (injury-news latency);
- CLA-124 (stale-score tape);
- CLA-296 and CLA-736 (`*PROT` under 96c);
- CLA-734 (leg count is the failure);
- CLA-715 and CLA-735 (as-of placement gate, copy inflation).
