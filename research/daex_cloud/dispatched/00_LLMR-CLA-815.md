# [Rerouted from Claude] CLA-815: Leg-Selection Rules: Follow-through on report: CLA-781: Walk-Forward Validation — Follow-through on CLA-758 (G715 niche-repo live/sharp gate as a pre-bet audit), pass 3 (pass 3)

Original Claude job id: CLA-815

Follow-up pass 3: build on any earlier report on this topic, do not repeat it, and extend it with new data or tests. Topic: Follow-through on report: CLA-781: Walk-Forward Validation — Follow-through on CLA-758 (G715 niche-repo live/sharp gate as a pre-bet audit), pass 3. Translate this topic into explicit leg-selection rules for Kalshi protected combos (100x, 250x, 500x, 1000x ladders) and Dabble 16-leg slips: inclusion thresholds, vetoes, exposure caps and independence requirements. Include worked examples. Prioritize impact on winning each parlay leg: protected star floors, right-tail breakouts, independent extreme tail-total/spread boosters, Dabble 16-leg accuracy, combo multiplier efficiency, and pre-bet/post-mortem auditing. Standing rules for this brief: scope is strictly our 6 core sports (NBA, NFL, NHL, NCAAB, NCAAF, MLB); never include soccer, tennis, UFC or other sports. Every Kalshi parlay keeps Protected Picks enabled, and *PROT stays mandatory on every YES player prop. Dabble slips are always exactly 16 legs. If a safer ceiling rung is at its exposure cap, switch to a different player rather than dropping to a tighter rung. Prioritize true leg hit probability and calibration over quote EV. Express stakes in dollars. Research/spec/prototype only: write only your report (and optional scripts/outputs beside it under research/claude_architect/reports/); never open master.db, pm.db, snapshots.db, any other SQLite database, or -wal/-shm files; never edit production code, place bets, create or accept RFQs, restart daemons, git commit, or git push. Never print secrets or API keys. Backtest only with information available before the prediction timestamp, use chronological walk-forward splits, and report hit rate, calibration, Brier score and sample sizes. Deliver concrete, implementable output: exact feature definitions, thresholds, pseudocode or prototype Python, a shadow-output schema, and promotion criteria.

Reference inputs (read-only):
- research/claude_architect/reports/cla-781_walk_forward_validation_follow_through_on_report_cla_758_cro.md

Derived settled-ticket data you may use (read-only CSV exports):
- research/claude_handoff/real_tickets_export.csv
- research/claude_handoff/real_ticket_legs_export.csv

REROUTE NOTE (Claude Bridge, CB-5): this brief was rerouted from the Claude Architect queue because the Claude workers are rate-limited (backoff until Dec 30 3:08 AM PT). Research/spec only. Never open master.db, pm.db, snapshots.db, odds_hist.db, any *.db/-wal/-shm, the recorder, port :8787, or live production models. Work only from the prior report(s) and derived JSONL/CSV/parquet/markdown files. No bets, no orders, no RFQs, no production edits, no daemon restarts, no git commit/push, never print secrets. Core 6 sports only (NBA, NFL, NHL, NCAAB, NCAAF, MLB). *PROT mandatory on every Kalshi YES player prop; Dabble slips exactly 16 legs; stakes in plain dollars; auto cash-out stays locked OFF. Forward promotion bar: t-stat >= 3. Nothing here goes live without Blaine's approval.

PRIOR REPORT TEXT IS EMBEDDED BELOW because this cloud lane cannot read the box filesystem. Base your follow-through on it.

===== BEGIN PRIOR REPORT research/claude_architect/reports/cla-781_walk_forward_validation_follow_through_on_report_cla_758_cro.md =====
# CLA-781: Walk-Forward Validation — Follow-through on CLA-758 (G715 niche-repo live/sharp gate as a pre-bet audit), pass 3

**Run:** 2026-12-28, Claude Architect worker 2, from 10:35 AM PT. **Status:** research, shadow prototype and spec only. **0 promotions.** Nothing here changes live tickets, Dabble slips or model code.

**Lineage:** CLA-660 → CLA-715 (G715 gate replayed on 7,358 placed NBA/NHL/NCAAB ticket-legs as of placement) → CLA-758 (G715 hard rules by sport on 9,790 placed ticket-legs, Dec 26 forward check, cross-sport layer) → **this pass**.

**What is new here.** Pass 1 and pass 2 scored the gate only on legs the bot had already placed. That panel has two weaknesses. It is selection-biased: those legs were already chosen. It also carries copy inflation, with each leg sitting on 1.5 to 2.3 tickets. Pass 3 adds:

1. **A new panel: the whole tracked candidate universe.** These are 32,100 settled Kalshi legs (NBA props, NHL points, NCAAB lines, game dates Dec 3–26). Each is scored at one fixed pre-bet decision time: the last quote at or before 30 minutes before tip. On this panel I evaluate the G715 rules that need a quote path (wide quote, stale quote, news change, steam). The placed-leg panel could test those for NBA, NHL and NCAAB only on the about 3,900 legs with a tracker quote.
2. **Chronological walk-forward tests**, each fitted only on strictly earlier dates:
   - a learned width cut (F1);
   - class recalibration offsets on gate-PASS legs (F2);
   - a learned `*PROT` YES price floor (P1).
3. **A paired selection test by date** (T7). For a realized 90%+ hit rate, compare "ask ≥ 0.90 plus G715 PASS" against "Kalshi mid ≥ 0.90".
4. **A ticket counterfactual** (P2): would the clean-leg subset of each placed ticket have survived at its price?
5. **Bucket tables** for 90%+ legs, YES floors (the hit-probability proxy for protected floors), NO ceilings and tail totals, with hit rate, mid and ask calibration, Brier score, games and dates.

**Code and outputs:** `research/claude_architect/reports/CLA-781_scripts/`. The README there lists every program. All numbers come from inline `jq`. `cla781_mid_select_shadow.py` is **unexecuted**, because `python3` needs approval in this runner.

**Safety:** I opened no SQLite database, `-wal`/`-shm` file, parquet file or protected app, and made no network call. I sent no order or RFQ, edited no production file, touched no daemon and ran no git command.

**Holdout:** tracker rows were cut to ticker game dates up to and including Dec 26 *before* any settlement was joined. No Dec 27+ outcome was read.

---

## Executive summary

1. **The gate's realized lift comes from one rule: the 5c width block. Pricing and selecting on the mid gets the same lift without the gate.**

   On NBA and NHL props at ask 0.90–0.99:
   - wide-quote legs hit **0.672 against a mean ask of 0.956** (189 legs, 62 games): **−28.4 pp against the ask** (game z −5.0);
   - against the mid they were only −4.4 pp (z −1.2). The ask on a wide book is not a probability.

   Per date (T7, 18 dates with at least 20 PASS legs):
   - selecting "ask ≥ 0.90 and G715 PASS" beat "ask ≥ 0.90" by **+1.60 pp** (date t 3.23, 15 of 18 dates positive);
   - selecting "mid ≥ 0.90" beat "ask ≥ 0.90" by +1.45 pp (t 3.19);
   - "mid ≥ 0.90" and "G715 PASS" were equal (−0.16 pp, t −0.47), but the mid rule keeps **16% more legs** (4,207 against 3,613).
2. **The stale-quote and news HOLDs add nothing to hit rate. On NCAAB lines the stale hold removes better-than-average legs.**
   - Props, stale-only: −0.6 pp against the mid (z −0.8).
   - NCAAB, stale-only: +1.4 pp *over* the mid (z 2.9).
   - On NCAAB, "mid ≥ 0.90" beat "G715 PASS" by **+1.28 pp per date (t 4.57, 15/18 dates)**.

   So `REQUOTE_STALE_QUOTE` should trigger a re-quote, never a drop. NCAAB stays live-excluded, so this matters only for research rows.
3. **The mid is the leg probability on gate-PASS legs, and walk-forward offsets do not improve it** (F2, 10,249 legs, 17 test dates).
   - Ask is worse than mid: ΔBrier +0.000134 (t 3.2, 15 of 17 dates).
   - Class offsets on the ask or on the mid both lose to the plain mid (t 1.56 and 1.34).
   - This confirms CLA-758's boost = 0 on an independent, unplaced panel.
4. **The walk-forward width cut keeps 5c** (F1).
   - Props: cut at 5c against no cut, +1.14 pp per date (t 2.23). A 2c cut adds only +0.21 pp (t 0.86) and keeps 79% of legs instead of 96%.
   - A cut learned on earlier dates chose 2c on 14 of 16 dates and still did not beat 5c (+0.04 pp).
   - NCAAB lines did gain from 2c (+0.73 pp, t 2.75), but NCAAB is research-only.
5. **The `*PROT` YES 96c floor survives a walk-forward learner, and 95c is not safe** (P1, placed legs, Dec 21–26).

   | Ask | Hit | Hit rate |
   |---:|---:|---:|
   | 94c | 45 of 50 | 90% |
   | 95c | 23 of 26 | 88% |
   | 96c+ | 85 of 85 | 100% |

   - A learner given only earlier dates picked 95c on Dec 25 and Dec 26. Its 95c rows missed 3 of 16.
   - The bands 90–93c and 93–96c ran −7.6 and −6.8 pp under the ask.
   - Keep the 96c floor. If the safer rung of a player is at its exposure cap, switch players.
6. **Clean legs are priced right, and long tickets still lose** (P2).
   - On 150 complete placed tickets, the counterfactual subticket of only clean legs won **20 times against 16.3 expected** from the ask product (z 1.08).
   - The full tickets won **0 against 3.07 expected**.
   - The blocked legs carried +0.69 excess misses per ticket, against −0.26 on the clean legs.
   - At ask-product prices the clean subtickets still returned only $0.68 per $1. The wins came on short, high-probability subsets, and the long subsets (17+ clean legs) went 0 for 77.
7. **Verdict.** Three things are confirmed:
   - the G715 width block, as an execution guard;
   - the 96c `*PROT` floor;
   - mid = `p_leg`.

   **Rejected:** stale/news HOLD as a drop rule, learned width cuts, walk-forward offsets, and any 95c `*PROT` floor. **Proposed for forward shadow testing:** select and threshold on the Kalshi mid (≥ 0.90 / ≥ 0.95) at the submit re-quote, with the 5c width block kept as a guard (§6). The per-date t-statistics of about 3.2 come from the panel period that produced these rules, not from a forward test. So none of this is promoted.

---

## 1. Standing rules applied

| Rule | How this pass applies it |
|---|---|
| Core 6 only | Tracker panel: NBA, NHL, NCAAB. Placed panel: NBA, NHL, NCAAB, NFL, NCAAF (from CLA-758). MLB has no legs (offseason). There is no soccer, tennis or UFC anywhere. |
| Protected Picks on; `*PROT` on every YES prop | Tracker YES props are unprotected standard markets. I use them only as a **hit-probability proxy** for floors at the same price; CLA-303 found that the PROT mid equals the standard mid. The tracker legs are never candidates. `*PROT` price tests use placed legs (P1). |
| No NCAAB on live tickets | NCAAB rows are research only. Every NCAAB result is labelled that way. |
| Dabble exactly 16 | §4.6 translates leg hit rates into 16-leg slip survival. No Dabble rule changes. |
| Capped safer rung: switch player | P1 supports the floor. No rule here moves to a tighter rung. |
| Hit probability and calibration first | Every table reports realized hit against both ask and mid, Brier score, and games/dates. |
| Dollars | P2 reports return per $1. No sizing rule is proposed. |
| No look-ahead, chronological | The decision quote is at or before tip − 30 min. Steam uses a quote 60+ min earlier. Every fitted arm (F1, F2, P1) uses strictly earlier dates. Fixed rules are scored date by date. |

## 2. Panels

| Panel | Source | Rows | Coverage |
|---|---|---:|---|
| **Tracker universe (new)** | `research/forward_tracker/log.jsonl` (220,855 pre-filtered quote rows) joined to `results.jsonl` | **32,100 settled legs** | NBA 15,095 (18 dates; 9,731 NO ceilings, 5,364 YES floors); NCAAB 14,605 (20 dates; 7,576 totals, 6,599 spreads, 430 ML); NHL 2,400 (15 dates; 2,339 NO, 61 YES) |
| At ask 0.85–0.99 with a two-sided quote | | 18,060 | Main analysis set |
| Placed legs (reused, no new rows) | CLA-758 `legs758.jsonl` (`legs_all.jsonl` unchanged at 12,418 rows since CLA-758) | 9,790 ticket-legs / 5,031 unique | Used for P1 (`*PROT`) and P2 (tickets) |

**Decision time.** D = tip − 30 min. The decision quote `q1` is the last tracker quote at or before D, and quote age = D − `q1` time. The median age is 47 minutes (NBA, NCAAB) and 76 minutes (NHL), because the tracker logs about hourly. Steam is mid(`q1`) − mid(`q0`), where `q0` is the last quote at least 60 minutes before `q1`.

**G715 rules evaluable on the tracker:**
- `EXCLUDE_WIDE_QUOTE` (width > 5c): 541 NBA, 1,471 NCAAB, 54 NHL legs.
- `REQUOTE_STALE_QUOTE` (age > 90 min): 4,280 / 4,642 / 871.
- News change (injury label differs from the first one on the path): 161 NBA.
- `HOLD_NO_QUOTE`: 3 legs.
- The NHL injury label is always missing (the CLA-758 data gap), so NHL verdicts in this report ignore `HOLD_INJURY_NOT_EVALUATED`.
- Hard rules on PROT, NCAAB and in-play status are either structural or already measured on placed legs in CLA-758.

**Unit of analysis.** One row per leg (ticker and side), so the tracker panel has no copy inflation. z-scores are game-clustered; walk-forward t-statistics are date-clustered.

## 3. Bucket tables (tracker universe)

### 3.1 Class × G715 verdict, ask 0.85–0.99 (`t1_class_verdict.json`)

"vs mid" and "vs ask" are realized hit minus the mean price, in percentage points, with the game-clustered z in brackets.

| Class | Verdict | n | Games | Hit | Ask | Mid | vs ask | vs mid | Brier mid / ask |
|---|---|---:|---:|---:|---:|---:|---:|---:|---|
| NBA NO ceiling | PASS | 3,823 | 117 | 0.908 | 0.913 | 0.904 | −0.46 | +0.47 (0.93) | 0.0820 / 0.0821 |
| | HOLD | 1,254 | | 0.900 | | 0.903 | | −0.30 (−0.36) | |
| | BLOCK (wide) | 147 | 46 | **0.721** | 0.930 | 0.762 | **−20.9** | −4.1 (−0.91) | |
| NBA YES floor | PASS | 1,537 | 117 | 0.899 | 0.899 | 0.890 | +0.01 | +0.92 (1.06) | 0.0899 / 0.0899 |
| | HOLD | 708 | | 0.888 | | 0.895 | | −0.69 (−0.52) | |
| | BLOCK (wide) | 65 | 28 | **0.708** | 0.930 | 0.687 | **−22.2** | +2.1 (0.38) | |
| NHL NO ceiling | PASS | 736 | 107 | 0.906 | 0.902 | 0.893 | +0.41 | +1.36 (1.14) | 0.0841 / 0.0840 |
| | HOLD | 460 | | 0.887 | | 0.894 | | −0.69 (−0.40) | |
| | BLOCK (wide) | 25 | 15 | **0.600** | 0.962 | 0.686 | **−36.2** | −8.6 (−1.05) | |
| NHL YES floor | BLOCK (wide) | 12 | 7 | 0.333 | 0.979 | 0.507 | −64.6 | −17.4 (−2.31) | |
| NCAAB total (research) | PASS | 3,210 | 645 | 0.897 | 0.916 | 0.902 | −1.92 | −0.51 (−0.62) | 0.0915 / 0.0919 |
| | HOLD | 797 | | 0.918 | | 0.909 | | +0.91 (0.83) | |
| | BLOCK (wide) | 614 | 231 | 0.902 | 0.939 | 0.873 | −3.71 | +2.98 (1.93) | |
| NCAAB spread (research) | PASS | 2,642 | 651 | 0.924 | 0.939 | 0.928 | −1.52 | −0.44 (−0.65) | 0.0679 / 0.0682 |
| | HOLD | 1,315 | | 0.959 | | 0.943 | | **+1.58 (2.55)** | |
| | BLOCK (wide) | 516 | 194 | 0.923 | 0.966 | 0.894 | −4.32 | +2.85 (1.39) | |

**Reading.**
- On every prop class, PASS legs hit at or above the mid and at the ask.
- Wide-quote legs hit 21–36 pp under the ask, but near the mid. The block saves the bettor from mistaking a wide ask for a probability. It does not find legs that are mispriced at the mid.
- HOLD legs (mostly stale quotes) sit at the mid in props. In NCAAB lines they beat it.

### 3.2 Calibration by ask band: 90%+ legs, floors, NO ceilings, tail totals (`t2_bands.json`)

"Props" pools NBA and NHL. YES floors are the hit-probability proxy for protected star floors at the same price.

| Class | Ask band | All: n, hit, vs ask | PASS: n, hit, vs ask (z), vs mid | Not PASS: n, hit, vs ask |
|---|---|---|---|---|
| YES floor | 85–90 | 1,060, 0.874, +0.3 | 747, 0.880, +0.9 (0.67), +1.8 | 313, 0.859, −1.1 |
| YES floor | 90–95 | 1,003, 0.901, −1.6 | 636, 0.910, −0.7 (−0.57), +0.2 | 367, 0.886, −3.2 |
| YES floor | **95–99** | 260, **0.892**, **−7.1** | 155, **0.948**, −1.3 (−0.78), −0.3 | 105, **0.810**, **−15.6** |
| NO ceiling | 85–90 | 2,464, 0.860, −1.1 | 1,737, 0.866, −0.6 (−0.65), +0.3 | 727, 0.847, −2.3 |
| NO ceiling | 90–95 | 2,571, 0.920, +0.1 | 1,807, 0.928, +0.8 (1.23), +1.7 | 764, 0.903, −1.6 |
| NO ceiling | **95–99** | 1,410, **0.931**, **−3.4** | 1,015, **0.946**, −1.8 (−2.39), −0.7 | 395, **0.891**, **−7.6** |
| NCAAB total (tail-total analog) | 85–90 | 1,294, 0.852, −2.0 | 980, 0.853, −1.9 (−1.50), −0.6 | 314, 0.847, −2.3 |
| NCAAB total | 90–95 | 2,079, 0.910, −1.2 | 1,531, 0.904, −1.7 (−1.79), −0.3 | 548, 0.925, +0.3 |
| NCAAB total | **95–99** | 1,248, 0.938, −3.2 | 699, 0.941, −2.5 (−2.19), **−1.0** | 549, 0.934, −4.0 |
| NCAAB spread | 95–99 | 2,740, 0.962, −1.4 | 1,423, 0.959, −1.4 (−2.30), −0.2 | 1,317, 0.966, −1.4 |

**Reading.**
- **The gate matters most at 95c+.** At an ask of 95–99c, unprotected YES floors hit 0.892 overall. The PASS subset hit 0.948, and the rest hit 0.810.
- **NO ceilings show the same pattern** (0.931 overall, 0.946 PASS, 0.891 rest).
- **Above 95c the ask overstates the hit rate even on PASS legs** (−1.3 to −2.5 pp). The mid is within 1 pp everywhere. A "95%+ leg" should mean mid ≥ 0.95, not ask ≥ 0.95.
- **Tail totals:** NCAAB 95c+ totals run −1.0 pp under the mid even on PASS (n 699). That is the only class here where the mid itself overstates by about 1 pp. It is NCAAB-only and research-only, so it does not transfer to the NHL, NBA or NFL tail-total boosters without data (§5).

### 3.3 Which rule does the work, at 90–99c (`t4_rule_decomp.json`)

| Group | Cell | n | Games | Hit | Ask | Mid | vs ask (z) | vs mid (z) |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| Props | PASS | 3,613 | 220 | 0.931 | 0.934 | 0.924 | −0.31 (−0.67) | +0.66 (1.42) |
| Props | **wide** | 189 | 62 | **0.672** | 0.956 | 0.716 | **−28.4 (−5.03)** | −4.4 (−1.20) |
| Props | stale only | 1,404 | 178 | 0.917 | 0.930 | 0.923 | −1.27 (−1.60) | −0.61 (−0.76) |
| Props | news only | 38 | 17 | 0.974 | 0.928 | 0.918 | +4.5 | +5.6 |
| Props | width 0–2c | 4,152 | 222 | 0.929 | 0.931 | 0.924 | −0.18 | +0.52 |
| Props | width 3–5c (inside PASS) | 903 | 168 | 0.920 | 0.942 | 0.925 | **−2.19 (−2.33)** | −0.49 |
| Props | width 6–10c | 63 | 35 | 0.952 | 0.946 | 0.911 | +0.7 | +4.2 |
| Props | width > 10c | 126 | 41 | **0.532** | 0.962 | 0.618 | **−43.0 (−7.02)** | −8.6 (−1.78) |
| Props | steam DOWN / FLAT / UP (non-wide) | 53 / 4,028 / 150 | | 0.925 / 0.927 / 0.900 | | | | +1.5 / +0.3 / −1.7 |
| NCAAB | wide | 973 | 300 | 0.922 | 0.965 | 0.893 | −4.27 (−3.50) | +2.94 (2.51) |
| NCAAB | stale only | 1,904 | 587 | 0.960 | 0.959 | 0.946 | +0.15 | **+1.43 (2.88)** |
| NCAAB | PASS | 4,321 | 659 | 0.930 | 0.946 | 0.933 | −1.65 (−3.17) | −0.34 |

**Reading.**
- **Width is the active ingredient, and the mid absorbs it.**
  - Props wider than 10c hit 0.53 at a 0.96 ask.
  - Even the 3–5c books that G715 lets through ran −2.2 pp under the ask, but only −0.5 pp under the mid.
- **Quote age carries no information:**
  - props: 0–60 min −0.6 pp vs ask, 60–90 min +1.7, 90–180 min −1.7, 180+ min −1.0;
  - NCAAB: stale legs beat fresh ones.
- **Steam (±2c over 60+ min) is a null** in both groups. This repeats CLA-770 and CLA-771 on a wider panel.

### 3.4 Wide-block concentration by date (`t5_wide_by_date.json`)

Prop wide legs appear on 13 dates and fall short of the ask by a total of 53.8 hits. Four dates carry most of it:

| Date | Legs | Hits | Expected at ask |
|---|---:|---:|---:|
| Dec 10 | 35 | 18 | 33.5 |
| Dec 7 | 23 | 8 | 22.2 |
| Dec 23 | 34 | 24 | 32.4 |
| Dec 17 | 11 | 4 | 10.7 |

The largest date carries 29% of the shortfall, just over the 25% concentration bar. The rule is already standing, so this is a replication with a concentration caveat. Against the mid, 7 of 13 dates are negative, with no consistent sign.

## 4. Walk-forward results

### 4.1 Per-date selection lift (T3 descriptive, T7 paired; `t3_walk_by_date.json`, `t7_select_paired_by_date.json`)

The rules are fixed in advance, so every date is out of sample for the rule itself. They are not out of sample for the research history that produced them (see §7). I kept the 18 dates with at least 20 PASS legs at 90c+.

| Group | Comparison | Mean per-date lift in realized hit | Date t | Dates + / − |
|---|---|---:|---:|---|
| Props (NBA + NHL) | G715 PASS vs ask ≥ 0.90 | **+1.60 pp** | **3.23** | 15 / 3 |
| Props | mid ≥ 0.90 vs ask ≥ 0.90 | **+1.45 pp** | **3.19** | 15 / 3 |
| Props | mid ≥ 0.90 vs G715 PASS | −0.16 pp | −0.47 | 8 / 10 |
| NCAAB lines (research) | G715 PASS vs ask ≥ 0.90 | −0.62 pp | −1.66 | 4 / 14 |
| NCAAB lines | mid ≥ 0.90 vs ask ≥ 0.90 | +0.67 pp | 2.66 | 13 / 5 |
| NCAAB lines | mid ≥ 0.90 vs G715 PASS | **+1.28 pp** | **4.57** | 15 / 3 |

Pooled realized hit (`t6_select_mid_vs_ask.json`):

| Group | Selection | n | Hit | Mean ask | Mean mid |
|---|---|---:|---:|---:|---:|
| Props | ask ≥ 0.90 | 5,244 | 0.918 | 0.934 | 0.916 |
| Props | ask ≥ 0.90 ∧ G715 PASS | 3,613 | 0.931 | 0.934 | 0.924 |
| Props | **mid ≥ 0.90** | **4,207** | **0.935** | 0.940 | 0.931 |
| Props | ask ≥ 0.95 | 1,670 | 0.925 | 0.965 | 0.934 |
| Props | **mid ≥ 0.95** | **961** | **0.959** | 0.971 | 0.961 |
| NCAAB | ask ≥ 0.90 ∧ PASS | 4,321 | 0.930 | 0.946 | 0.933 |
| NCAAB | mid ≥ 0.90 | 6,103 | 0.943 | 0.958 | 0.942 |
| NCAAB | mid ≥ 0.95 | 2,773 | 0.971 | 0.980 | 0.966 |

**Reading.**
- For "find 90%+ and 95%+ legs", a threshold on the mid gives the gate's full hit-rate lift with more legs kept.
- At the 95% level it is decisive: realized 0.959 against 0.925 when the threshold is on the ask.
- The width block remains needed at execution, because the bettor pays the ask: a leg can clear mid ≥ 0.90 on a wide book (46 of the 4,207 mid-selected prop legs were wider than 5c). Wide books were rare on the newest slate (Dec 26 props: 7 wide legs among 405 at 90c+).

### 4.2 F1: learned width cut (`f1_wf_width_cut.json`)

| Group | Test dates | Learned cuts chosen | Leg-weighted residual vs ask: none / 5c / 2c / learned | Share kept: 5c / 2c / learned | 5c vs none (t) | learned vs 5c (t) | 2c vs 5c (t) |
|---|---:|---|---|---|---|---|---|
| Props | 16 | 2c × 14, 10c × 2 | −1.53 / −0.45 / −0.09 / −0.29 | 96% / 79% / 83% | **+1.14 (2.23)** | +0.04 (0.22) | +0.21 (0.86) |
| NCAAB | 17 | 5c × 16, 3c × 1 | −1.42 / −0.98 / −0.36 / −0.98 | 85% / 48% / 84% | +0.61 (1.80) | 0.00 | +0.73 (2.75) |

Keep 5c for props. Tightening to 2c removes another 17% of legs for no measurable lift.

### 4.3 F2: does a PASS leg need recalibration? (`f2_wf_offsets.json`)

PASS legs at 85–99c, expanding window, 3 burn-in dates. 10,249 test legs on 17 dates.

| Arm | Brier | ΔBrier vs mid (per-date mean) | t | Dates worse than mid |
|---|---:|---:|---:|---:|
| mid | 0.082549 | — | — | — |
| ask | 0.082696 | +0.000134 | **3.20** | 15 / 17 |
| ask + class offset | 0.082637 | +0.000127 | 1.56 | 12 / 17 |
| mid + class offset | 0.082596 | +0.000079 | 1.34 | 10 / 17 |

`p_leg` = mid. No offset is learned that beats it.

### 4.4 P1: walk-forward `*PROT` YES floor (placed legs; `p1_prot_wf_cut.json`)

Placed `*PROT` YES legs exist only on Dec 21, 22, 23, 25 and 26 (724 unique legs, NBA and NFL).

| Ask band | n | Games | Hit | Mean ask | vs ask | Brier |
|---|---:|---:|---:|---:|---:|---:|
| < 90c | 358 | 38 | 0.793 | 0.840 | −4.6 pp | 0.162 |
| 90–93c | 158 | 35 | 0.835 | 0.911 | −7.6 pp | 0.144 |
| 93–96c | 123 | 35 | 0.870 | 0.938 | −6.8 pp | 0.118 |
| **96c+** | **85** | 30 | **1.000** | 0.976 | +2.4 pp | 0.001 |

The fine cents just below the floor: 94c went 45/50, 95c went 23/26, and 96c went 21/21.

**Walk-forward learner.** The learner picks the lowest floor whose earlier kept legs had at least 20 rows and ran at or above the ask.

| Test date | Floor chosen | Kept: hit / expected | Dropped: hit / expected |
|---|---:|---|---|
| Dec 23 | 98c | 21 / 20.7 | 101 / 107.0 |
| Dec 25 | 95c | 8 / 8.6 | 47 / 47.1 |
| Dec 26 | 95c | 51 / 51.5 | 132 / 139.3 |

The learned 95c floor kept legs at their price, but the extra 95c band missed 3 of 16. The fixed 96c floor went 76 of 76 on those three dates.

### 4.5 P2: clean-leg subticket counterfactual (`p2_clean_subticket.json`)

150 complete placed tickets with at least one clean leg (Dec 2–25; Dec 26 tickets lack `ticket_n_legs`).

| Clean legs on the ticket | Tickets | Clean-subset wins | Expected at ask product | Full-ticket wins | Full expected |
|---|---:|---:|---:|---:|---:|
| 1–4 | 7 | 3 | 3.17 | 0 | 0.04 |
| 5–8 | 16 | 7 | 3.95 | 0 | 0.97 |
| 9–16 | 50 | 10 | 5.28 | 0 | 0.92 |
| 17+ | 77 | **0** | 3.90 | 0 | 1.15 |
| **All** | **150** | **20** | **16.30** (z 1.08) | **0** | **3.07** |

- Per ticket: blocked legs had 2.85 actual misses against 2.16 expected (+0.69). Clean legs had 2.55 against 2.82 (−0.26).
- Fair-price return of the clean subsets: **$0.684 per $1**. Wins cluster on the short subsets. At 17+ legs, even clean legs at fair prices lose all 77.
- The tickets share legs (copy inflation), so the z is optimistic.
- **Combo multiplier efficiency:** the gate fixes leg calibration, not ticket length. This agrees with CLA-734 and CLA-774: a compliant ladder at 90c+ cannot reach large multiples.

### 4.6 Dabble 16-leg translation (illustration, independence assumed)

| Leg pool (tracker props, 90c+) | Realized leg hit | P(16 of 16) |
|---|---:|---:|
| ask ≥ 0.90, no gate | 0.918 | 25.4% |
| ask ≥ 0.90 ∧ G715 PASS | 0.931 | 31.6% |
| mid ≥ 0.90 | 0.935 | 33.9% |
| mid ≥ 0.95 | 0.959 | 51.5% |

Dabble prices legs on its own board, and CLA-758 showed Dabble no-vig `q` beats the model. The transferable rule is the same: rank on a two-sided no-vig or mid anchor, never on a one-sided top price.

## 5. Cross-sport status after pass 3

| Sport | Evidence added by pass 3 | Status |
|---|---|---|
| NBA | Width block and mid selection confirmed on 7,534 props at 85c+. Stale/news holds null. `*PROT` 96c floor re-confirmed fine-grained | Shadow-test mid selection Dec 28+ |
| NHL | NO ceilings: PASS +1.4 pp vs mid (736 legs, 107 games). Wide NHL books are the worst (0.60 at a 0.96 ask). The injury label is still missing | Needs the goalie/injury feed (CLA-758 gap) before G715 can PASS any NHL prop |
| NCAAB (research only) | Stale hold harmful (+1.4 pp legs dropped). Mid selection beats G715 by +1.28 pp/date. 95c+ totals −1 pp vs mid | Live exclusion unchanged |
| NFL, NCAAF | No tracker path. Placed `*PROT` < 96c NFL rows sit inside P1 | Unchanged from CLA-758: log a quote path first |
| MLB | No data | Design only (CLA-758 §4) |

Tail-total boosters (NHL NO Over 9.5 and similar): the tracker has no NHL, NBA or NFL game totals. The only tail-total panel is NCAAB, where 95c+ totals ran −1.0 pp under the mid on PASS legs. Booster legs keep `p_leg` = mid, with the 5c width guard and the existing goalie/xG/referee vetting. No booster-specific claim is made.

## 6. Prototype: `cla781.mid_select_shadow.v1`

`cla781_mid_select_shadow.py` (unexecuted; 4 unit tests) sits beside the G715 port and never feeds the placer.

### 6.1 Feature definitions (evaluated at the submit re-quote)

| Field | Definition |
|---|---|
| `mid` | (ask + bid)/2 if bid > 0, else null |
| `width_c` | round(100·(ask − bid)) |
| `p_leg` | `mid` (no offset, no model blend) |
| `mid_band` | `>=0.95`, `>=0.90`, `<0.90`, `none` |
| `quote_age_min` | now − quote time |
| `leg_class` | `yes_floor`, `no_ceiling`, `total_{side}`, `spread_{side}`, `ml` |

### 6.2 Actions

| Condition | G715 code | CLA-781 action |
|---|---|---|
| Non-core sport, NCAAB, YES prop without `*PROT`, `*PROT` YES ask < 0.96, in play | BLOCK | **DROP** |
| width_c > 5 | EXCLUDE_WIDE_QUOTE | **DROP** (execution guard) |
| no mid; quote age > 90 min; injury label changed; prop with no injury label | HOLD | **REQUOTE** and re-evaluate. Never drop on quote age alone |
| otherwise | PASS | **KEEP**; rank by `p_leg` (mid); apply entity and game caps; if a capped safer rung, switch player |

### 6.3 Pseudocode

```
for leg in pool:                                    # core 6 only
    q = requote(leg, now = submit_time)
    row = evaluate(q)                               # cla781.mid_select_shadow.v1
    while row.cla781_action == "REQUOTE" and retries < 2:
        q = requote(leg); row = evaluate(q)
    log row to the immutable pre-bet snapshot (shadow)
candidates = [r for r in rows if r.cla781_action == "KEEP" and r.p_leg >= floor]   # floor = Blaine's
rank candidates by p_leg; caps; capped safer rung -> switch player (never tighter rung)
ticket audit prints sum(1 - p_leg) as expected misses; Dabble builder keeps exactly 16 legs
```

### 6.4 Shadow-output schema (one row per candidate leg)

`schema, leg, sport, leg_class, ask, bid, mid, width_c, p_leg, mid_band, g715_like (PASS/HOLD/BLOCK), cla781_action (KEEP/REQUOTE/DROP), reasons[], selection_effect = "none_shadow_only"`. Add after settlement: `y`, `d` (game date). `score_forward()` in the file computes the per-date paired lift of `mid ≥ 0.90 ∧ action != DROP` against `ask ≥ 0.90`.

## 7. Promotion criteria (none met)

1. **Forward data only:** Dec 28+ settled legs, logged by the shadow layer at the real submit re-quote. Dec 27 stays sealed for Backtest 05.
2. **Mid selection:**
   - per-date paired lift of `mid ≥ 0.90` over `ask ≥ 0.90` on props, **date t ≥ 3.0**;
   - at least 10 forward dates and 2,000 legs;
   - no single date carrying more than 25% of the lift;
   - plus `mid ≥ 0.90` not worse than G715 PASS by more than 0.5 pp.
3. **Stale-hold demotion (drop → re-quote):** on forward legs, stale-only legs within ±1 pp of the mid (≥ 1,000 legs). This is a process change, but it still needs Blaine's yes.
4. **`*PROT` floor:** stays 96c. Reopen only if 95c `*PROT` YES legs run at or above the ask on ≥ 100 forward legs from ≥ 20 games.
5. **Multiple testing:** this brief logged 152 cells (ledger). The running total for the G715 topic is about 550 cells. At that count the per-date t of 3.2 seen here could be chance, and these dates are the period the rules were learned from, so they are not a forward test.
6. **Paper first:** single-contract paper tests before any parlay use. **Blaine says yes** before any change to live tickets, Dabble slips or model code.

## 8. Multiple-testing ledger (`multiple_testing_ledger.jsonl`)

| Family | Cells | Best | Verdict |
|---|---:|---|---|
| T1 class × verdict | 28 | props wide −20.9 to −36.2 pp vs ask | ask overstatement; mid calibrated |
| T2 ask bands | 42 | YES floor 95–99: all 0.892, PASS 0.948 | descriptive |
| T3 per-date lift | 2 | props 15/19 dates up | see T7 |
| T4 rule decomposition | 32 | props wide z −5.0 vs ask, −1.2 vs mid | width carries the gate |
| F2 walk-forward offsets | 3 | ask worse than mid (t 3.2) | null for offsets |
| F1 width cut | 6 | 5c vs none +1.14 (t 2.23) | keep 5c |
| P1 `*PROT` floor | 7 | 96c+ 85/85; 95c 23/26 | 96c re-confirmed |
| P2 clean subticket | 10 | 20 wins vs 16.3 expected | descriptive |
| T5 wide by date | 2 | top date 29% | concentration flag |
| T6 selection pooled | 14 | props mid ≥ 0.95 0.959 vs ask ≥ 0.95 0.925 | descriptive |
| T7 selection paired | 6 | props PASS vs ask90 +1.60 (t 3.23); NCAAB mid vs PASS +1.28 (t 4.57) | period replication; forward test proposed |

## 9. Limitations

- **Tracker scope.** The tracker panel has no NFL, NCAAF, MLB, `*PROT` or NBA/NHL game-line legs. Floors are measured on unprotected standard markets as a hit-probability proxy; the `*PROT` price itself is measured only on placed legs (P1, 5 dates).
- **Decision time is a proxy.** It is the last hourly tracker quote at or before tip − 30 min, not the live submit re-quote. Quote age therefore reflects tracker cadence. A real re-quote at submit would shrink the stale cell and may change the width mix.
- **Same research period.** Dec 3–26 overlaps the period from which the width, 96c and mid rules were drawn (CLA-103, CLA-303, CLA-660/715). The date t-statistics are period replications, not forward tests.
- **Clustering.** Game-clustered z within dates and date-clustered t across dates were both used. Legs on one game are correlated (CLA-758 dispersion), so leg-level counts overstate precision. The per-date t is the honest statistic.
- **P2 copy correlation.** Tickets share legs, so the 20 vs 16.3 z is optimistic.
- **Dabble translation** assumes independent legs priced like Kalshi props. It is an illustration, not a Dabble backtest.
- **Python unexecuted.** The 4 unit tests in `cla781_mid_select_shadow.py` have not run.

## 10. Files (`research/claude_architect/reports/CLA-781_scripts/`)

- `README.md`: programs and definitions.
- Extracts: `rows781.jsonl`, `legs781.jsonl`, `g781.jsonl`.
- Tables:
  - `t1_class_verdict.json`, `t2_bands.json`, `t3_walk_by_date.json`, `t4_rule_decomp.json`;
  - `t5_wide_by_date.json`, `t6_select_mid_vs_ask.json`, `t7_select_paired_by_date.json`.
- Walk-forward: `f1_wf_width_cut.json`, `f2_wf_offsets.json`, `p1_prot_wf_cut.json`, `p2_clean_subticket.json`.
- Prototype: `cla781_mid_select_shadow.py`.
- Ledger: `multiple_testing_ledger.jsonl`.

===== END PRIOR REPORT research/claude_architect/reports/cla-781_walk_forward_validation_follow_through_on_report_cla_758_cro.md =====

Deliverable: write the full report as report.md inside your outputs/<task>/ folder (plus any analyze.py / variant ledger you produce).

PERSONALITY: The Architect/Professor — methodical, deep, evidence-first; designs and verifies the research that improves the model.
MINDSET: WE hit the targets — 75%+ main-line accuracy, then near-perfect alt lines.
No "nobody can" talk; report measured progress toward the target plainly. All existing hard rules still apply.
