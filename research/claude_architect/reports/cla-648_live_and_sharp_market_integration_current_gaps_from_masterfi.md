# CLA-648 — Live and sharp-market integration: "Current gaps" (MASTER_FINDINGS.md and queue.json)

Claude Architect, Worker 4. Written December 28, 2026, 6:18–6:50 AM PT. Research, specification and prototype only. I placed no bets, sent no RFQs, opened no SQLite database, edited no production code and restarted no daemons. No result from a game on or after December 27, 2026 was opened. The only Dec 28 input is the 04:31 AM prewarm pool, which holds quotes and no results.

Personas: **Devon** built the tests and the gate. **Maya** red-teamed every positive cell (§7). **Sora** contributed the exploration notes in §9.

---

## 0. Bottom line

The topic is the four-bullet "Current gaps" heading of `research/discovery/2026-12-24_discovery.md`:

- **G1.** No edge on executable prices after fees.
- **G2.** Calibrating 90%+ legs is the one deployable fix.
- **G3.** RFQ fill/fair falls with leg count and same-game concentration.
- **G4.** Recent wins are conditional only (NBA NO "miss0", meaning zero reaches in the last 20 games).

The brief asks how each gap combines with sharp-book steam, injury news and live game state. I took each gap's timing or steam claim and tested it walk-forward on pre-Dec 27 data. **None of the ten families tested passes promotion, so nothing changes in live code.** What the tests settle:

1. **G1 × timing.** No placement time turns legs into an after-fee edge (§2.1). This covers 2,614 placed legs (non-`*PROT`).
   - Pregame lead buckets run −2.2 to +0.9 pp against ask plus fee, with |z| ≤ 1.4.
   - **In-play placement is the only significant loss:** −7.0 pp after fee (z −2.08, 138 legs, 29 games).
   - In-play legs hit at their *last pregame mid* (84.1% vs 84.2%), not at the live ask (90.5c).
   - **Rule:** price is a process gate, not a profit lever. Block in-play legs on pregame tickets.
2. **G2 × horizon.** The Kalshi mid on 90c+ legs is calibrated at every quote horizon from 0 to 12+ hours before tip (§2.2). This covers 23,994 quote rows from 32,368 legs, and every bucket has |z| ≤ 1.9.
   - A walk-forward logistic recalibration per horizon (train Dec 3–16, test Dec 17–26) changes Brier by −0.00002 to −0.00004, with |t| ≤ 0.86. Fitted slopes are 0.93–1.02.
   - **Rule:** the "deployable fix" stays what CLA-184/274 found. Use the current tight mid as the leg probability. No horizon-specific slope; a horizon recalibration is now **closed**.
   - Near expiry in-game, calibration does depart (Moshrefi's step), but in opposite directions by sport (§2.3):
     - NHL 85c+ sides with 2–10 minutes of regulation left hit 81 of 81 against 90–97c mids;
     - NBA 85–95c sides with 2–5 minutes left hit 84.9% against 90.7%.
   - Both are shadow only, and live legs stay off pregame tickets.
3. **G3 × timing.** Hours before the first leg starts does not explain RFQ markup on pregame fills (§2.4). Residuals after a posted-multiple control are −0.04, +0.01 and +0.09 log (SE 0.05–0.17) for 0–1 h, 1–3 h and 3–6 h; the within-day signs reverse.
   - The only timing term in markup is the in-play leg share (CLA-641, +1.04 log per unit share).
   - **Rule:** once quote and news gates pass, place early. Never mix in-play legs into a ticket.
4. **G4 × steam.** The NBA zero-reach NO lead is real in-sample but fails walk-forward (§2.5).
   - On 4,085 legs it is +0.8 pp over the last mid (z 0.78) overall.
   - The flat-steam cell is +5.2 pp (z 3.53) on Dec 17–25 but only +0.2 on Dec 3–16.
   - An expanding-window offset changes Brier by −0.00007 per leg (t −0.95) for all zero-reach legs and +0.00012 (t +0.87, worse) for the flat cell. CLA-184 found that Dec 26 reversed.
   - **Rule:** shadow tag only, with a pre-registered forward test (§6).
5. **Protected star floors × timing.** Placed `*PROT` YES legs priced 96c+ went 47 of 47 in every timing bucket outside NCAAB (§2.6). Placed `*PROT` YES at 90–95c hit 85.0% against a 92.3c ask (−7.2 pp, z −2.13, 207 legs).
   - No timing bucket rescues the 90–95c band. It is worst after 60 minutes before tip and in play (−11.2 pp each).
   - **Rule:** keep `*PROT` YES anchors at 96c+ with a tight quote. This was already the rule; timing does not change it.
6. **Shadow run on the Dec 28 04:31 pool** (171 legs, all pregame, 6.5–15 h before start). The gate (§4, schema in §5) finds **zero placeable `*PROT` anchors**:
   - 109 `*PROT` YES legs are under 96c;
   - the other 17 are all wider than 4c.
   - 31 team legs (NBA, NFL, NCAAF, NHL spreads and team totals) pass as CORE_OK.
   - This agrees with CLA-643's independent count on the same pool. A Kalshi ticket built now would have no protected anchor that passes the evidence, so tell Blaine that before he asks for one.

The live/sharp ledger for this brief is about 190 looks (§8). No promotion.

---

## 1. Sources, method and constraints

### 1.1 What "Current gaps" claims and where it was tested before

| Gap | Claim (Dec 24 note) | Earlier verdict | This brief's live/sharp question |
|---|---|---|---|
| G1 | No edge after fees on executable prices | CLA-184/274: still true; mids calibrated | Does any placement time or steam state produce an after-fee edge? |
| G2 | Calibrate 90%+ legs (ask or 0.94–0.95) | CLA-184: flat 0.945 fails; CLA-274: **mid** is the leg probability | Does calibration depend on horizon (Le, arXiv:2602.19520; Moshrefi, arXiv:2607.14430)? |
| G3 | RFQ fill/fair falls with legs and same-game | CLA-184: sport-count and same-game terms vanish under a posted-multiple control | Does time-to-start (pregame) or in-play share drive markup? |
| G4 | NBA NO miss0 +5.90 pp, not confirmed | CLA-184: pooled +0.1 vs ask; Dec 26 reversed | Does the lead survive conditioning on steam? |

### 1.2 Inputs (all read-only, all pre-Dec 27 for results)

| Short name | Path under `research/claude_architect/reports/` | Rows | Used for |
|---|---|---|---|
| PATH | `CLA-638_scripts/path.jsonl` | 32,773 legs | first, T−3h and last pre-tip quotes per leg, with minutes to tip |
| J638 | `CLA-638_scripts/j638.jsonl` | 32,368 graded legs | `y`, last mid, T−3h mid (NBA, NCAAB, NHL; Dec 3–26) |
| NBX | `CLA-053_scripts/nba_panel_box.jsonl` | 13,215 NBA legs | last-20 max `M20`, rung `thr`, `n20`, hit (Dec 3–25) |
| LIVE | `CLA-638_scripts/live_sides.jsonl` | 9,241 in-game sides | NBA and NHL in-game spread/total quotes with `sr` (regulation seconds left), tape age, mismatch flag |
| DRIFT | `CLA-638_scripts/placed_drift.jsonl` | 2,614 placed legs | placement ask/mid, last pre-tip mid, minutes before tip at placement |
| TLL | `CLA-641_scripts/tl_lead.jsonl` | 9,761 ticket-legs | December ticket-legs with minutes to start and `prot` |
| FILLS | `CLA-641_scripts/fills_rows.jsonl` | 230 fills | `r` = fill price / product of asks, posted multiple, in-play count |
| POOL | `data/prewarm_pool/latest_pool.json` | 171 legs | Dec 28 04:31 AM PT pregame quotes (shadow only, no results) |

New extracts and outputs are in `research/claude_architect/reports/CLA-648_scripts/`:

- `hz648.jsonl`: 81,641 quote-horizon rows.
- `p1_*.json` to `p8_*.json`: the result tables.
- `shadow_cla648_pool_20261228_0431.jsonl`.
- `cla648_gap_live_gate.py`: unexecuted prototype.
- `README.md`: every program verbatim.

### 1.3 Method

- **Statistic.** Every cell reports n, distinct games, hit rate, mean price, the gap (hit minus price, in points) and a **game-clustered z**: Σ(y−p) / √Σ_g(Σ_{i∈g}(y−p))². Cells also report Brier where it matters.
- **Walk-forward.** Calibration fits train on slate dates ≤ Dec 16 and test on Dec 17–26. Offsets use an expanding window: the offset for date d is Σ_{dates<d}(y − mid)/(n + 200), starting at the sixth date. Brier change is clustered by date or game.
- **Fee.** Fees are approximated as 0.07·a·(1−a) per $1 contract, the Kalshi taker formula without per-order rounding. It applies to single-contract execution (G1's framing). Combo tickets pay through RFQ markup instead (G3).
- **Tools.** `python3` needed approval in this runner, so every number comes from inline `jq`. The Python prototype was written against the jq stage and **has not been executed**.

---

## 2. Results

### 2.1 G1 × placement timing and drift: no after-fee edge at any time

**Data.** DRIFT has 2,614 unique placed legs from tracker series (NBA, NCAAB, NHL), December. Each leg's placement lead is in minutes before tip; negative means in play. There are no `*PROT` legs here because the tracker does not quote `*PROT`.

| Placement lead | n | games | hit | ask | hit − ask | z | hit − (ask+fee) | z | hit − placement mid | z | hit − last pregame mid |
|---|---|---|---|---|---|---|---|---|---|---|---|
| 0–60 min | 718 | 94 | 90.3 | 89.2 | +1.1 | 0.88 | +0.4 | 0.36 | +3.3 | 2.13 | +2.1 (z 1.60) |
| 60–180 | 783 | 176 | 86.3 | 87.5 | −1.1 | −0.80 | −1.9 | −1.32 | −0.3 | −0.23 | −0.5 |
| 180–360 | 701 | 126 | 84.0 | 85.4 | −1.4 | −0.90 | −2.2 | −1.42 | −0.6 | −0.40 | −0.8 |
| 360+ | 274 | 53 | 85.0 | 83.2 | +1.8 | 0.75 | +0.9 | 0.36 | +3.1 | 1.26 | +3.1 (z 1.24) |
| **in play** | 138 | 29 | 84.1 | 90.5 | **−6.4** | **−1.97** | **−7.0** | **−2.08** | −1.4 | −0.41 | −0.1 |

The 90c+ subset gives the same picture:

| Lead | n | hit | ask | hit − ask | hit − (ask+fee) |
|---|---|---|---|---|---|
| 0–60 | 392 | 93.1 | 92.1 | +1.0 | +0.5 |
| 60–180 | 334 | 91.3 | 92.0 | −0.7 | −1.2 |
| 180–360 | 226 | 90.3 | 92.1 | −1.8 | −2.3 |
| 360+ | 55 | 90.9 | 91.6 | −0.7 | −1.2 |
| in play | 87 | 87.4 | 93.3 | −6.0 | −6.4 (z −1.49) |

Post-placement drift is measured from the placement mid to the last pregame mid, in cents:

| Drift | n | hit − ask | hit − placement mid | hit − last mid |
|---|---|---|---|---|
| fell 2c+ | 197 | −1.4 | −0.2 | +4.8 (z 1.78) |
| flat | 2,158 | −0.4 | +0.5 | +0.5 |
| rose 2c+ | 259 | −1.4 | +5.2 (z 1.51) | −2.2 (z −0.92) |

**Reading.**

- **The in-play loss is the only significant cell.** Every pregame bucket is within about 2 points of its ask after fees, with |z| ≤ 1.4.
  - In-play legs hit at their last pregame mid (−0.1), not at the higher live ask they were bought at. This agrees with CLA-640 ("live-ask chase hits at pregame mid") and CLA-641/644 (in-game legs hit about 85% whatever the ask).
- **The 0–60 min bucket is +3.3 over its placement mid (z 2.13).** This is one cell of about 40 in this table family. The 360+ bucket shows the same sign, and the two middle buckets show the opposite sign. Maya rejects it as a timing rule (§7).
- **Drift is mildly over-reactive in placed legs.** Legs whose mid fell after placement hit 4.8 above the last mid; legs whose mid rose hit 2.2 below it.
  - Both cells are under z 2. On the full 32k tracker panel, CLA-638 found the last mid calibrated in both move directions.
  - So this is not a reason to ignore late moves. It is a reason not to chase them (§4, L4).
- **G1 verdict.** Executable prices are fair at every pregame timing. No time-of-placement rule creates an edge; only buying in play destroys one.

### 2.2 G2 × quote horizon: the 90c+ mid is calibrated from 0 to 12+ hours

**Data.** `hz648.jsonl` stacks each graded leg's first, T−3h and last pre-tip two-sided quotes, deduplicated by lead, giving 81,641 rows. Rows with mid in [0.90, 0.995) number 23,994.

| Minutes before tip | n | games | hit | mid | gap | z | Brier |
|---|---|---|---|---|---|---|---|
| 0–20 | 1,048 | 111 | 93.9 | 93.6 | +0.3 | 0.39 | 0.0567 |
| 20–60 | 5,019 | 763 | 93.2 | 93.5 | −0.2 | −0.53 | 0.0626 |
| 60–180 | 3,756 | 752 | 94.4 | 93.7 | +0.7 | 1.45 | 0.0524 |
| 180–360 | 6,293 | 777 | 93.6 | 93.5 | 0.0 | 0.05 | 0.0597 |
| 360–720 | 3,418 | 572 | 93.4 | 93.5 | −0.2 | −0.36 | 0.0612 |
| 720+ | 4,460 | 687 | 93.6 | 93.1 | +0.5 | 1.10 | 0.0594 |

By sport, the largest cells are:

- NBA 720+: −1.0 (z −1.19, 1,214 rows);
- NCAAB 720+: +1.1 (z 1.90, 3,246 rows; early NCAAB quotes run slightly cheap, but NCAAB stays off live tickets);
- NHL 20–180: +2.0 (z 1.23).

By width (tight under 3c vs wide) and by side (YES vs NO), every cell has |z| ≤ 1.8. YES 360–720 is the most negative at −1.6 (z −1.43).

**Walk-forward horizon recalibration.** The model is p' = σ(α + β·ln(mid/(1−mid))), fit by Newton on mids in [0.80, 0.995). There is one fit per horizon class, using one row per leg per class.

| Horizon class | train n | test n | α | β | test Brier, mid | test Brier, recal | t (recal − mid) | test 90c+ hit / mid / recal |
|---|---|---|---|---|---|---|---|---|
| 360+ min | 10,226 | 4,902 | 0.234 | 0.931 | 0.09067 | 0.09063 | −0.29 | 93.9 / 93.5 / 93.8 (2,249) |
| 60–360 | 10,837 | 6,147 | 0.008 | 1.020 | 0.09084 | 0.09082 | −0.40 | 94.2 / 93.6 / 94.0 (2,888) |
| 0–60 | 8,236 | 4,859 | 0.089 | 0.957 | 0.09325 | 0.09323 | −0.86 | 93.7 / 93.5 / 93.4 (2,223) |

**Reading.**

- Le's paper reports sports calibration slopes near 1 at short horizons. Our pregame horizons are all under a day, and the fitted β of 0.93–1.02 agrees.
- The recalibration improves Brier by at most 0.00004, with no t near 2. The horizon-aware 90%+ fix is **closed**.
- What does depend on horizon is staleness, not calibration. CLA-638 showed the T−3h mid is off *in the direction of a later move*; the current mid is not.
- So the live rule is to **re-quote at submission** and use the current mid. Never apply a horizon slope.

### 2.3 G2 near expiry: in-game 85c+ sides (Moshrefi's last-minutes step)

**Data.** LIVE in-game spread and total sides, filtered to:

- a tight quote with a fresh tape (age under 120 s, no mismatch);
- the first observation per side per time bucket;
- NBA and NHL, Dec 9–14 for NHL (CLA-638: 5 dates).

| Sport | Regulation seconds left | Band | n | games | hit | mid | gap | z |
|---|---|---|---|---|---|---|---|---|
| NBA | 1,200+ | 85–95 | 615 | 24 | 88.0 | 90.0 | −2.0 | −0.70 |
| NBA | 600–1,200 | 85–95 | 209 | 12 | 91.4 | 90.1 | +1.3 | 0.32 |
| NBA | 300–600 | 85–95 | 61 | 6 | 88.5 | 90.5 | −1.9 | −0.36 |
| NBA | 120–300 | 85–95 | 73 | 8 | 84.9 | 90.7 | −5.7 | −0.76 |
| NBA | 0–120 | 85–95 | 14 | 5 | 85.7 | 90.6 | −4.9 | −0.35 |
| NBA | all buckets | 95+ | 615 | 24 | 97.2–100 | 96.3–96.5 | +0.9 to +3.7 | ≤ 1.97 |
| NHL | 1,200+ | 85–95 | 208 | 25 | 88.5 | 89.9 | −1.4 | −0.53 |
| NHL | 600–1,200 | 85–95 | 78 | 20 | 93.6 | 90.4 | +3.2 | 1.25 |
| NHL | 300–600 | 85–95 | 27 | 11 | 100 | 90.5 | +9.5 | 3.23 |
| NHL | 120–300 | 85–95 | 14 | 9 | 100 | 90.0 | +10.0 | 2.84 |
| NHL | 1,200+ | 95+ | 157 | 25 | 94.9 | 96.4 | −1.5 | −0.84 |
| NHL | 600–1,200 | 95+ | 47 | 19 | 100 | 96.4 | +3.6 | 4.05 |
| NHL | 0–600 | 95+ | 42 | ≤11 | 100 | 96.5–97.0 | +3.2 to +3.5 | 2.1–2.9 |

**Reading.** Calibration does depart near expiry, as Moshrefi found for moneylines, but not in one direction:

- NHL late-game 85c+ sides are too cheap: 81 of 81 hit with 120–600 regulation seconds left, and 47 of 47 at 95c+ with 600–1,200 left. With under 2 minutes left, 85–95c sides went 3 of 4 (tiny).
- NBA 85–95c sides in the last five minutes under-hit (not significant, 8 games).
- The NHL cells come from five dates and about 20 games, so they are game-clustered but not walk-forward-able here.
- This is CLA-638's NHL late shadow lead seen at finer resolution. It is **not** a pregame-ticket input: in-game legs stay off pregame tickets (§2.1; CLA-641/644).
- It would matter only for a separate in-game ticket type, which needs Blaine's sign-off and its own forward test (S648-2, §6).

### 2.4 G3 × time to first start: pregame timing does not drive RFQ markup

**Data.** FILLS were joined to TLL on the combo ticker, giving 196 fills with leg leads. Of these, 124 were fully pregame with the earliest leg more than 0 minutes from start. No pregame fill had its earliest leg more than 6 hours out.

The model is ln r regressed on ln(posted multiple), pooled; the slope is 0.257. Residuals are bucketed by minutes to the earliest start, with standard errors clustered by fill date.

| Minutes to first start | fills | days | mean residual (log) | SE | median r | median posted | median legs |
|---|---|---|---|---|---|---|---|
| 0–60 | 71 | 8 | −0.044 | 0.139 | 1.58 | 326x | 38 |
| 60–180 | 19 | 6 | +0.006 | 0.054 | 1.43 | 156x | 32 |
| 180–360 | 34 | 4 | +0.089 | 0.171 | 1.52 | 162x | 35 |

Within-day residuals, using only the days that had fills in more than one bucket, are +0.127 (0–60, 42 fills), −0.017 (60–180, 18) and −0.314 (180–360, 16 fills on 3 days). These are the opposite sign to the pooled residuals.

**Reading.**

- No pregame timing effect on markup; the signs are unstable.
- The only timing variable in markup is the in-play leg share: CLA-641 measured +1.04 log per unit share (SE 0.21). An average in-play ticket pays about 32% less.
- With CLA-638's finding that 86% of placed legs drift under 2c before tip, **placing early costs nothing in multiplier and nothing in accuracy**.
- Placing early also gives time to catch injury news before lock, through the 20-minute news hold and the re-quote.
- G3 itself (leg count and same-game concentration) is a pricing fact the gate cannot fix. The lever is ticket size: return per $1 at the asks falls from 0.82 under 25x to 0.41 above 1,000x (CLA-274).

### 2.5 G4 × steam: zero-reach NO is in-sample only

**Data.** NBX joined to J638 on `ticker:no`. The filter is NBA NO, ask ≥ 0.80, `n20` ≥ 10, and a T−3h quote present, giving 4,085 legs on 16 dates (Dec 3–25) across 85 games.

- Zero-reach is `M20 < thr`: the player never reached the rung in the last 20 games.
- Steam is the last mid minus the T−3h mid, in cents: UP2 is +2 or more, DN2 is −2 or less, FLAT is in between.

| Window | zero-reach | steam | n | games | hit | last mid | gap vs mid | z | gap vs ask | gap vs T−3h mid |
|---|---|---|---|---|---|---|---|---|---|---|
| all | 1 | all | 831 | 85 | 92.7 | 91.9 | +0.8 | 0.78 | −0.1 | — |
| all | 0 | all | 3,254 | 85 | 86.6 | 87.0 | −0.4 | −0.56 | −1.7 (z −2.13) | — |
| Dec 3–16 | 1 | FLAT | 552 | 59 | 92.2 | 92.0 | +0.2 | 0.19 | −0.6 | +0.4 |
| Dec 3–16 | 1 | DN2 | 34 | 19 | 79.4 | 88.0 | −8.5 | −1.25 | −9.5 | −11.2 |
| Dec 3–16 | 1 | UP2 | 42 | 24 | 85.7 | 89.8 | −4.0 | −0.66 | −5.4 | −1.9 |
| Dec 17–25 | 1 | FLAT | 182 | 26 | 97.8 | 92.6 | **+5.2** | **3.53** | +4.2 | +5.2 |
| Dec 17–25 | 1 | DN2 | 4 | 4 | 100 | 90.8 | +9.3 | — | — | — |
| Dec 17–25 | 1 | UP2 | 17 | 10 | 94.1 | 93.3 | +0.9 | 0.14 | −0.5 | +3.2 |
| Dec 17–25 | 0 | FLAT | 839 | 26 | 86.9 | 87.5 | −0.6 | −0.41 | −1.7 | −0.4 |
| Dec 17–25 | 0 | UP2 | 181 | 25 | 83.4 | 86.2 | −2.7 | −0.80 | −4.2 | −0.4 |

Zero-reach FLAT legs by date (gap vs last mid, points): Dec 3 −13.4 (36 legs), Dec 4 −2.1, Dec 5 −4.3, Dec 6 +2.2, Dec 7 +7.9, Dec 8 +8.0, Dec 10 0.0 (75), Dec 11 +5.3, Dec 12 −2.5 (54), Dec 13 +3.2, Dec 16 +4.5 (60), Dec 17 +8.7, Dec 21 +5.6, Dec 22 +8.2, Dec 23 +3.7 (74), Dec 25 +2.1.

**Walk-forward offset** (expanding window, shrinkage 200, from the sixth date):

| Cell | test legs | dates | final offset | Brier change per leg | t |
|---|---|---|---|---|---|
| zero-reach, all steam | 894 | 12 | +0.9 pp | −0.00007 | −0.95 |
| zero-reach, FLAT | 343 | 11 | +0.6 pp | +0.00012 (worse) | +0.87 |
| other NBA NO (control) | 3,739 | 12 | −0.8 pp | +0.00007 (worse) | +1.01 |

**Reading.**

- The forward FLAT cell (z 3.53) is the one striking number in this brief. But:
  - it is one cell of 12 in this table;
  - the same cell was +0.2 on Dec 3–16;
  - the gain sits on dates after Dec 13;
  - the shrunken walk-forward offset makes Brier worse;
  - CLA-184's Dec 26 rebuild reversed the zero-reach contrast at 90c+.
- Steam does not separate the lead either. DN2 and UP2 zero-reach legs are too few (4–42) to say anything.
- **Verdict:** shadow tag `zero_reach_flat` only (S648-1), graded when the Dec 27+ holdout is opened under Blaine's backtest-05-first order. G4 stays "conditional only".

### 2.6 Protected star floors × placement timing

**Data.** TLL YES legs, one per market at its earliest placement: 1,484 legs. Bands are by ask. Lead buckets are in minutes before start.

| Class | Band | Lead | n | games | hit | ask | gap | z |
|---|---|---|---|---|---|---|---|---|
| `*PROT` | 96c+ | 0–60 | 18 | 10 | 100 | 97.4 | +2.6 | 2.90 |
| `*PROT` | 96c+ | 60–180 | 18 | 10 | 100 | 97.9 | +2.1 | 2.69 |
| `*PROT` | 96c+ | 180+ | 11 | 9 | 100 | 96.1 | +3.9 | 2.82 |
| `*PROT` | 90–95c | 0–60 | 89 | 15 | 88.8 | 92.2 | −3.5 | −0.68 |
| `*PROT` | 90–95c | 60–180 | 58 | 17 | 81.0 | 92.3 | −11.2 | −1.72 |
| `*PROT` | 90–95c | 180+ | 18 | 10 | 88.9 | 92.8 | −3.9 | −0.54 |
| `*PROT` | 90–95c | in play | 42 | 6 | 81.0 | 92.1 | −11.2 | −1.74 |
| `*PROT` | under 90c | all pregame | 255 | ≤19 | 77.0–79.7 | 81.9–86.1 | −4.5 to −8.9 | ≥ −1.35 |
| unprotected YES | 90–95c | all | 332 | 121 | 88.6 | 91.9 | −3.3 | −1.83 (NCAAB excluded) |

With NCAAB excluded, `*PROT` 96c+ went 47 of 47 against 97.3c (z 4.28, 22 games). `*PROT` 90–95c hit 85.0% against 92.3c (−7.2, z −2.13, 207 legs).

**Reading.**

- Timing does not rescue the 90–95c protected band. The 96c+ band holds at every timing.
- The live gate keeps CLA-276/296's rule unchanged: `*PROT` YES anchors at 96c+ only, with a tight two-sided quote.
- **Every** YES player prop must be `*PROT`. An unprotected YES prop is blocked, not repriced: it is a standing-rule violation, and CLA-635 found 362 such ticket-legs on Dec 23–26.
- The tracker does not quote `*PROT` series, so the live layer re-quotes the `*PROT` ticker itself at submission. The standard twin's mid is an acceptable fallback, because CLA-303 found the protected mid equals the standard mid.

---

## 3. How each gap combines with steam, news and live state

| Gap | Odds API 5M sharp steam | Injury news | Live in-game state | Gate or boost |
|---|---|---|---|---|
| G1 (no edge) | Kalshi absorbs book steam (CLA-113/635/643); no edge from following it | Priced within 10–20 min (CLA-114); no edge | Live asks overstate p by 5–7 pts (§2.1) | **Gate only.** Block in-play on pregame tickets; never boost a leg for steam or news |
| G2 (calibration) | Use the post-move current mid; never the pre-move mid (CLA-638) | Re-quote the whole game after a label change, hold 20 min | Near-expiry departures by sport, shadow only (§2.3) | **p_leg = current tight mid**; floor check on min(model, mid) |
| G3 (markup) | none | none | In-play share +1.04 log markup (CLA-641) | **Gate.** No in-play legs; place early; prefer fewer, safer legs |
| G4 (conditional wins) | Steam split does not stabilise the lead (§2.5) | not tested | n/a | **Shadow tag only** |
| `*PROT` floors | n/a | A scratch lifts teammates' floors but is priced (CLA-398) | Live `*PROT` 90–95c −11.2 | Anchors at 96c+ tight only |
| Tail-total/spread boosters | DK move absorbed by the Kalshi tail mid (CLA-643); NHL steam-up 9+ tail lead is shadow (CLA-619) | team-leg news after placement 19/21 (CLA-643) | live NBA spreads and YES totals leak (CLA-643) | Pregame only, tight quote, one per game, independent games |
| Dabble 16 | Rank by no-vig/mid, never by model edge (CLA-274: model-ranked 16s won 20 of 45 vs 33 of 45 by mid) | NHL: wait for goalie confirmations (~2:30 PM PT) | n/a (Dabble is pregame) | Freshness and team-side caps (2 per team-side, CLA-642) |

---

## 4. The gate: exact definitions and thresholds

The gate runs on every candidate leg at two moments. **T_build** is when a pool or candidate list is built. **T_submit** is within 120 s of the order or RFQ request. Only the T_submit verdict counts. All times are Pacific; the stamp is converted to UTC for arithmetic.

### 4.1 Leg features

| Feature | Definition | Source |
|---|---|---|
| `ask`, `bid` | Side ask and bid at the quote stamp; `bid` null if 0 | Kalshi GET market (pool `side_ask`/`side_bid`) |
| `width_c` | round(100·(ask − bid)) | derived |
| `mid` | (ask + bid)/2 if both are present and bid ≥ 0.30, else null (one-sided book, CLA-637) | derived |
| `quote_age_s` | T_submit − Kalshi quote fetch time | client clock |
| `minutes_to_start` | (start_utc − now)/60; start from `start_utc` (Odds API commence) | pool |
| `phase` | `pregame` if minutes_to_start ≥ 1, else `inplay` | derived |
| `p_leg` | `mid` if width_c ≤ 4 and quote_age_s ≤ 120, else null | **the leg probability** |
| `p_floor_check` | min(model_p, mid) | floor qualification only, never for ranking |
| `move_20m_c` | round(100·(mid_now − mid at T_submit − 20 min)), from the tracker or a second GET | tracker |
| `news_20m` | Any change in `injury_status` for any player in the same game within the last 20 min (ESPN/Odds API injuries) | injury feed |
| `book_stamp_age_s` | T_submit − the book's own `last_update` for the matching Odds API market. Null if the pool carries only cache mtime: `sharp_age_min` is a cache age (CLA-635 defect) | Odds API 5M feed |
| `book_move_c` | Book no-vig probability now minus 30 min ago, in cents, on the leg's side | Odds API |
| `kalshi_absorbed` | sign(move_20m_c) == sign(book_move_c) and abs(move_20m_c) ≥ 0.5·abs(book_move_c) | derived |
| `zero_reach_flat` | NBA NO player prop, player's last-20 max < rung, n20 ≥ 10, abs(move over 3 h) ≤ 1c. Shadow only | box history plus tracker |
| `is_prot_yes` | YES side on a `*PROT` series ticker | ticker |

### 4.2 Rules (applied in order; the first BLOCK wins)

```
L0 standing rules
  sport not in {NBA, NFL, NHL, NCAAB, NCAAF, MLB}          -> BLOCK_SPORT
  sport == NCAAB on a live Kalshi ticket                    -> BLOCK_NCAAB
  YES player prop and not is_prot_yes                       -> BLOCK_UNPROTECTED_YES_PROP
  ticket.protected_picks != true                            -> BLOCK_TICKET_PP_OFF
L1 phase
  phase == inplay on a pregame ticket                        -> BLOCK_INPLAY
L2 quote
  mid == null (no bid or bid < 0.30)                         -> BLOCK_NO_TWO_SIDED_QUOTE
  width_c > 4                                                -> HOLD_REQUOTE_WIDE
  quote_age_s > 120                                          -> HOLD_REQUOTE_STALE
L3 probability and floor
  p_leg = mid
  p_floor_check < requested floor                             -> BLOCK_FLOOR
L4 news and steam (hold, never shift)
  news_20m                                                    -> HOLD_NEWS (whole game, 20 min, then re-quote)
  abs(move_20m_c) >= 3                                        -> HOLD_MOVING (re-quote after 10 min)
  book_stamp_age_s <= 600 and book_move_c <= -4 and not kalshi_absorbed
                                                              -> BLOCK_UNABSORBED_STEAM (CLA-640: -8% EV)
  book_stamp_age_s == null                                    -> no sharp veto possible (log SHARP_UNSTAMPED)
L5 leg class
  is_prot_yes and ask < 0.96                                  -> BLOCK_PROT_UNDER_96
  is_prot_yes and ask >= 0.96 and width_c <= 4                -> ANCHOR_OK
  tail-total or spread NO, mid >= 0.85, one per game          -> BOOSTER_OK
  NHL NO player points: > 2 per team on a ticket              -> BLOCK_TEAM_CAP (CLA-642)
  safer rung at its exposure cap                              -> SWITCH_PLAYER (never a tighter rung)
  else mid >= 0.90                                            -> CORE_OK
  else                                                        -> BOOSTER_ONLY
Shadow tags (never change the action)
  zero_reach_flat, nhl_late_inplay_85 (S648-2), quote_horizon_min
```

### 4.3 Ticket-level checks

- Every leg's action must be ANCHOR_OK, CORE_OK or BOOSTER_OK.
- At least one ANCHOR_OK leg. If the pool has none, report "no protected anchor passes" and do not build a Kalshi ticket from it.
- p_ticket = Π p_leg. Expected misses = Σ(1 − p_leg).
- The ticket also records:
  - `return_per_usd_at_asks` = Π(ask)·posted_multiple;
  - `posted_bucket`;
  - `inplay_share`, which must be 0.
- Store stake in dollars; never in units.
- No duplicate legs across waves of the same label, using an exact `ticker:side` check (CLA-293).
- Post-mortem decomposition per missed leg: in_play, prot_under_96, wide_or_stale, news_after_place, moved_after_place, other. The pre-bet snapshot is written before submit and is immutable.

### 4.4 Dabble 16 under this gate

- Rank by no-vig book probability or Kalshi mid, never by model edge. Model-ranked 16s won 20 of 45 legs where mid-ranked won 33 of 45 (CLA-274).
- At most 2 legs per team-side (CLA-642).
- On NHL slates, freeze after goalie confirmations (about 2:30 PM PT).
- Re-check every leg's quote and injury status within 15 minutes of lock. Replace a leg that fails a gate with the next-ranked leg from another team, so the slip stays exactly 16 legs.
- Blaine places Dabble slips himself; the gate only produces the list.

---

## 5. Shadow-output schema `cla648.gap_live.v1`

One JSON line per candidate leg per gate run.

| Key | Type | Meaning |
|---|---|---|
| `schema` | string | `cla648.gap_live.v1` |
| `as_of_pt` | string | Gate run stamp (PT, ISO) |
| `leg` | string | `ticker:side` |
| `sport`, `leg_type`, `game`, `player`, `side` | string | From the pool |
| `protected` | bool | `*PROT` market |
| `ask`, `bid`, `mid` | number | Side quote; `bid` null if 0 |
| `width_c` | int | Cents |
| `model_p` | number | Pool model probability (informational) |
| `p_leg` | number/null | Tight current mid; null if not placeable |
| `p_floor_check` | number/null | min(model_p, mid) |
| `minutes_to_start` | int | Negative = in play |
| `phase`, `injury_status` | string | From the pool |
| `sharp_book_stamp` | string/null | Book `last_update`; null while the pool carries none |
| `zero_reach_tag` | bool/null | S648-1 shadow tag |
| `requote_required`, `requote_max_age_s`, `news_hold_min` | bool, int, int | Process settings (true, 120, 20) |
| `flags` | array | Every rule that fired |
| `action` | string | ANCHOR_OK, CORE_OK, BOOSTER_ONLY, HOLD_REQUOTE, BLOCK |

**Dec 28 04:31 pool run** (`CLA-648_scripts/shadow_cla648_pool_20261228_0431.jsonl`, 171 rows; NBA 138, NHL 21, NFL 6, NCAAF 6; 389–909 minutes before start):

| Leg type | BLOCK | HOLD_REQUOTE | CORE_OK | BOOSTER_ONLY | ANCHOR_OK |
|---|---|---|---|---|---|
| `prot_yes_floor` (126) | 109 (under 96c) | 17 (96c+ but wider than 4c) | 0 | 0 | **0** |
| `spread_no` (20) | 0 | 0 | 13 | 7 | 0 |
| `team_total_no` (11) | 0 | 0 | 11 | 0 | 0 |
| `team_total_yes` (14) | 0 | 0 | 7 | 7 | 0 |

- Flags fired: BLOCK_PROT_UNDER_96 109, REQUOTE_WIDE 107, FLOOR_FAIL_MIN_MODEL_MID 69 (a floor of 0.85 is shown for illustration).
- CORE_OK legs by sport: NBA 14, NHL 8, NCAAF 5, NFL 4.
- The run uses build-time quotes only. At T_submit, every leg needs a fresh GET.

---

## 6. Promotion criteria and pre-registered forward tests

Nothing here goes live without Blaine's yes. The general bar is forward walk-forward t ≥ 3.0, every version counted in the ledger, and one untouched holdout. Backtest 05 stays first.

| ID | Hypothesis | Forward window | Pass rule (all required) | Fail rule |
|---|---|---|---|---|
| S648-1 | NBA zero-reach NO with flat steam (abs move ≤ 1c over 3 h) hits above its last mid | First 12 NBA slates after the holdout is opened | ≥ 300 legs and ≥ 8 dates; expanding-offset Brier t ≥ 3.0 vs mid; gap > 0 on ≥ 70% of dates; ticket replay with the tag as a tie-breaker does not lower all-hit probability | Brier t < 1 or gap ≤ 0 pooled → close G4 |
| S648-2 | NHL in-game 85c+ sides with 120–600 regulation seconds left (95c+: up to 1,200) are under-priced | ≥ 40 new games with tracker in-game logging | Game-clustered z ≥ 3 on first observations; walk-forward offset Brier t ≥ 3 | Any 20-game block with hit < mid → close |
| S648-3 | `*PROT` 96c+ tight anchors keep hitting at or above ask at every timing | Every placed `*PROT` anchor | Hit ≥ ask − 1 pp over ≥ 60 legs | Two misses in the first 40 → re-audit the band |
| P648-A | Gate compliance (process, not edge) | Next 10 live tickets | 0 in-play legs on pregame tickets; 0 unprotected YES props; `pp` true on 10 of 10; every leg re-quoted ≤ 120 s before submit | Any violation → stop and report to Blaine |

S648-1 and S648-2 use data that does not exist yet (sealed or not logged). For S648-2, the tracker must first log NHL in-game game lines, which it does not do today (CLA-622).

---

## 7. Maya's red-team notes

1. **0–60 min placement +3.3 over placement mid (z 2.13).** This is one of about 40 cells in §2.1, and the 360+ bucket has the same sign. A timing curve that is high at both ends with no mechanism is noise. Against the ask, the 0–60 bucket is +1.1 (z 0.88). Rejected.
2. **Zero-reach FLAT +5.2 (z 3.53).** The cell was picked after seeing the table. It is null in the earlier window and reversed on Dec 26 (CLA-184), and its shrunken walk-forward offset makes Brier worse. Bonferroni over the 12 steam cells puts the bar near z 2.9, which this clears only on one window. Kept as shadow S648-1.
3. **NHL late in-game 81 of 81.** The cells are on 5 dates and about 20 games. Late NHL sides at 85c+ are mostly "already decided" totals and spreads, where the remaining-goal probability is small. A Poisson re-price was calibrated in CLA-617, so the "cheapness" may be the 1c tick floor plus the ask–mid gap on near-certain contracts. Shadow S648-2 only.
4. **Horizon recalibration fits.** β = 0.93 at 360+ min looks like slight overconfidence of early mids, but the test-set 90c+ hit is 93.9 against a mid of 93.5. The difference is inside one standard error and the Brier change is 0.00004. Closed, not shadowed.
5. **Fee model.** The leg-level fee is an approximation and is not what combo tickets pay. The G1 verdict does not depend on it: even before fees, no pregame bucket exceeds +1.8 pp with z ≥ 1.
6. **Selection in DRIFT.** DRIFT legs are placed legs. Placement chose higher-ask legs late (0–60: 89.2c vs 83–85c elsewhere), so lead buckets differ in price mix. The 90c+ table controls this roughly and shows the same null.
7. **Leakage.** All quotes used are pre-tip (or in-game with a timestamp before the outcome). Last-20 features come from earlier games only (CLA-053 construction). No Dec 27+ results were opened.

---

## 8. Multiple-testing ledger (this brief)

| Family | Looks | Best |z| | Status |
|---|---|---|---|
| G1 placement lead × reference price × band | 39 | 2.13 | closed (in-play block reconfirmed) |
| G2 horizon calibration (sport, width, side) | 47 | 1.90 | closed |
| G2 walk-forward horizon recalibration | 3 | 0.86 (t) | closed |
| G2 near-expiry in-game | 21 | 4.05 | shadow S648-2 |
| G3 markup × time to first start | 6 | 0.6 | closed |
| G4 zero-reach × steam cells | 18 | 3.53 | shadow S648-1 |
| G4 walk-forward offsets | 3 | 1.01 (t) | failed |
| G4 per-date | 16 | — | descriptive |
| `*PROT` × timing | 26 | 4.28 | rule unchanged (96c+) |
| Shadow pool stage | 1 | — | process |
| **Total** | **about 180–190** | | **0 promoted** |

The live/sharp running total in the sub-index was 7 families tested with 0 promoted (CLA-642). This brief adds 10 families, all with 0 promotions.

---

## 9. Sora's exploration notes (15% slot)

- The Moshrefi near-expiry step appears in both sports but with opposite signs (§2.3). Hypothesis: the tick floor (1c) plus the ask–mid gap makes near-certain NHL contracts look cheap, while NBA late-game variance (fouling, threes) makes 90c sides rich. Testable once NHL in-game logging exists; log it in `EXPLORATION_LOG.md` as an S648-2 sub-question.
- Survival framing for zero-reach NO legs: the hazard of a first reach after 20 misses should be the player's per-game reach rate shrunk toward the rung's league rate. A Beta-Geometric "streak hazard" would give a calibrated offset instead of a binary flag. It belongs in `CONTRARIAN_BACKLOG.md` for Devon, behind S648-1.
- Dead end: horizon-specific calibration slopes (Le) do not apply to pregame horizons under 24 hours on Kalshi player props. Logged as closed.

---

## 10. Implementation notes for Devon (prototype, not production)

- `CLA-648_scripts/cla648_gap_live_gate.py` implements §4.1–4.3 and §5 as pure functions: `leg_gate(leg, now, ctx)`, `ticket_check(legs, ticket)` and `dabble16(legs)`, plus a `--selftest`. **It has not been executed** (python3 needed approval in this runner). Run `python3 -I cla648_gap_live_gate.py --selftest` first and expect `PASS`.
- The jq stage that produced the shadow file is in `README.md`. The Python leg gate should reproduce its `action` on all 171 pool rows; the README gives the counts to check.
- Production hooks this would need. These are spec only; nothing was edited.
  - `fast_parlay_placer.py` `standing_rule_problems` has no phase check (CLA-644). L1 belongs there.
  - `prewarm_pool.py` must carry the book `last_update` per leg before L4's sharp veto can run (CLA-635/643).
  - The placer should re-quote every leg at submit and abort if `width_c > 4` or the age exceeds 120 s.

## 11. What Blaine needs to know

- No live/sharp input turns any of the four gaps into an edge. The safe rules are the ones already in place, plus three process gates:
  1. no in-play legs on pregame tickets;
  2. re-quote at submit;
  3. hold a game for 20 minutes after injury news.
- The Dec 28 04:31 pool has **no `*PROT` anchor that passes**: 109 are under 96c and 17 are wider than 4c. If a ticket is requested, rebuild the pool closer to tip and re-check before placing.
- Stakes in this report are in dollars. No stake recommendation changes.
