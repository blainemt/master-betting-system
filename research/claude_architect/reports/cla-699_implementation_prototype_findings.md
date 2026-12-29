# CLA-699: Implementation Prototype for the 2026-12-26 Discovery "Findings" (pass 2)

Worker 8, Claude Architect. Written Dec 28, 2026, around 07:31–08:00 AM PT. This is research only. I placed no bets, sent or accepted no RFQs, opened no SQLite database, edited no production file, started or stopped no daemon, and committed and pushed nothing. Every graded row I used is dated Dec 26, 2026 or earlier. The Dec 27 and Dec 28 prewarm pools were read for **prices only**, and no result for any game on Dec 27 or later was opened. The Dec 27+ holdout stays sealed.

Scope is NBA, NFL, NHL, NCAAB, NCAAF and MLB only. NCAAB is measured as research and the engine blocks it for live tickets. Protected Picks stays on for every Kalshi parlay, and `*PROT` stays mandatory on every YES player prop: the engine blocks any unprotected YES player prop. Dabble slips are exactly 16 legs or no slip.

Prototype, data and programs: `research/claude_architect/reports/CLA-699_scripts/` (see `README.md` there).

---

## 0. Bottom line

1. **I built a working shadow engine for the Dec 26 Findings.** It is `lib.jq`, which ran here, plus `cla699_findings_engine.py`, a line-for-line Python port that was not run because this runner asks for approval before `python3`. It turns the CLA-682 verdicts into five readable outputs:
   - a per-leg audit row,
   - a benchmark-selected probability board (F3),
   - a `*PROT` level telemetry line (F1),
   - a ticket spread-drag line (F2 corollary),
   - a Dabble 16-leg selector.

   All 19 unit tests pass in jq. The engine has run on real files: the Dec 27 board from legs graded through Dec 25, and the Dec 28 04:31 prewarm pool with 171 legs.
2. **New test 1: the board, extended, still always picks the mid.** I added `ask` and `min(model, mid)` as candidates, pooled cells into classes, and added a one-day grading lag. That gives 3,456 windows, of which 333 have at least 10 dates and 300 legs. **0 of the 333 reach t ≥ 3**, and the best eligible t is 1.84. The ask never beats the mid in any eligible window (every t is negative). The Dec 27 board file picks `mid` in all 17 cells and classes.
3. **New test 2: an adaptive `*PROT` floor loses to the fixed 96¢ floor.** The adaptive rule picks the lowest ask floor that was calibrated on earlier dates. On the Dec 23, 25 and 26 test dates it certified 76 legs that hit 72 (94.7%, mean ask 97.1¢, so 2.4 pp short). The fixed 96¢ floor certified 82 legs that hit 82 (100%, mean ask 97.7¢). Keep the fixed floor.
4. **New test 3: the NCAAB model's gap to the mid is sorting, in every window.** In a rolling 7-day Murphy decomposition, resolution explains 99% to 130% of the Brier gap on all 8 windows from Dec 14 to 23. The model's reliability is *better* than the mid's in 7 of 8 windows. The gap is shrinking, from 0.0126 to 0.0073. For NBA/NHL ceilings and floors the model is within 0.0005 of the mid in every window.
5. **New finding from the live-format run: on the Dec 28 morning pool, the 96¢ `*PROT` rule rests on wide quotes.** 107 of 126 `*PROT` legs are quoted 5¢ or wider (mean 5.7¢). The 17 legs asking 96¢ or more have a **mean mid of only 94.6¢**, and just 4 have a mid of 96¢ or more. At the mid, a 4-leg `*PROT` 96¢+ ticket loses **11.6%** of its value to the spread, against 4.5% for a 6-leg tight tail ticket. Our placed history (91 of 91 at 96¢+) cannot say whether those legs were wide too, because placed rows carry no bid. I joined Dec 26 placed `*PROT` legs to the Dec 26 pool snapshots, but only 36 of 212 matched and only 2 were at 96¢+. **Data gap:** the placer and pre-bet audit should record bid and ask at placement on every leg. This is a shadow recommendation; I did not touch the placer.
6. **Verdict: nothing is promoted to live.** The engine is ready to run in shadow next to the parlay builder, the Dabble builder and the pre-bet audit (schemas in §5). For hit rate, the mid stays the leg probability and the 96¢ `*PROT` floor stays the research guidance.

---

## 1. What pass 1 did and what this pass adds

| Earlier brief | Did | This pass |
|---|---|---|
| CLA-682 (walk-forward, same reference input) | Tested all 7 Findings. Rejected all as live changes. Promoted F3 as a method rule and specified the board (§6.1) and `*PROT` telemetry (§6.2), as Python pseudocode it could not run | **Implements** both as runnable code with tests. Adds `ask`, `min_model_mid`, class pooling and a 1-day grade lag to the board backtest. Backtests an adaptive `*PROT` floor. Adds a rolling Murphy monitor. Runs the engine on the Dec 28 pool. Adds ticket spread drag and the Dabble selector |
| CLA-267 (Implementation Prototype "Findings", pass 1) | A prototype of the *GB-145* RFQ Findings list, a different source | Nothing repeated |
| CLA-125, CLA-643 | Wide quotes are a trap | Used as the `WARN_WIDE_QUOTE` threshold (5¢) |
| CLA-276, 296, 682 | `*PROT` YES under 96¢ fails | Used as `WARN_PROT_BELOW_96`. This pass shows the rule is about the ask, and that the mid of 96¢+ asks is often lower |

---

## 2. Data

| Input | Rows | Dates | Use |
|---|---:|---|---|
| `CLA-682_scripts/wf.jsonl` → `legs.jsonl` | 20,042 test legs; mid 0.90+: NCAAB 3,376, NO ceilings 2,362, NBA YES floors 612 | Dec 8–26 (16 dates) | Board, Murphy |
| `CLA-175_scripts/tl.jsonl` (unique placed legs) | 796 `*PROT` YES; all classes feed `calib_tables.json` | Oct–Dec 26 | `*PROT` floor test, history table |
| `data/prewarm_pool/pool_20261226T*.json` | 23 snapshots | Dec 26 19:19–23:53 | Quote join for Dec 26 placed `*PROT` |
| `data/prewarm_pool/latest_pool.json` | 171 legs (no results read) | Generated Dec 28 04:31 PT | Live-format shadow run |

The join of the model and mid rows was checked: 0 mismatches, and the counts match the CLA-682 goldens.

**Timing.** Every walk-forward fit uses only rows from earlier dates. The board's lag-1 variant drops the day before the scoring date, which stands in for grade-timestamp keying (CLA-682 limit 4). The pool run uses quotes stamped before tip-off.

---

## 3. New tests

### 3.1 Benchmark board with more candidates and a grade lag (F3)

Rule: the board picks `mid` unless some candidate beats it on paired Brier with t ≥ 3.0 over at least 10 dates and 300 legs, inside a 14-day window, using legs with mid 0.85+. t uses a date-clustered standard error. The 9 candidates are `ask, model, model_shift, model_platt, model_iso, min_model_mid, mid_shift, mid_platt, mid_iso`.

| Level | Grade lag | Windows | Eligible | t ≥ 3 | Best eligible |
|---|---:|---:|---:|---:|---|
| cell (14) | 0 days | 1,431 | 99 | **0** | 0.73 (`mid_iso`, NCAAB spread NO, Dec 21) |
| cell | 1 day | 1,359 | 126 | **0** | 1.84 (`model`, NBA assists NO, Dec 25) |
| class (3) | 0 days | 342 | 54 | **0** | 0.43 (`model`, NO ceilings, Dec 23) |
| class | 1 day | 324 | 54 | **0** | 0.14 (`mid_shift`, NCAAB, Dec 22) |

Range of t for each candidate across eligible windows (cell level, lag 0):

| Candidate | Max t | Min t | Windows with Δ < 0 |
|---|---:|---:|---:|
| ask | −0.73 | −1.42 | 0 of 11 |
| model | −1.68 | −6.05 | 0 of 11 |
| model shift / Platt / iso | −1.25 / −0.93 / −1.26 | −7.36 / −6.60 / −7.06 | 0 of 11 each |
| min(model, mid) | 0.19 | −5.58 | 3 of 11 |
| mid shift / Platt / iso | −0.21 / −0.39 / 0.73 | −1.48 / −1.60 / −2.63 | 0 / 0 / 4 of 11 |

1. **The ask is never a better leg probability than the mid** (t from −0.06 to −1.83 at class level). This confirms that "price at the mid" applies to selection, not just calibration.
2. `min(model, mid)`, the CLA-184 rule, is the only model-based candidate that ever ties the mid. It does not beat it.
3. The minimums matter. Without them, a 2-date window of 31 NCAAB spread-YES legs shows t = 1,786.9 for the ask. That is an artefact of the standard error on 2 clusters.

**Dec 27 board** (`prob_board_2026-12-27.jsonl`, 14-day window, 1-day lag, data through Dec 25): `chosen = mid` in all 3 classes and all 14 cells. The best t anywhere is 1.37 (ask, NCAAB moneyline YES, 67 legs over 8 dates, not eligible).

### 3.2 Adaptive `*PROT` floor against the fixed 96¢ floor (F1 telemetry)

Rule tested: on each test date, use earlier placed `*PROT` YES legs to pick the lowest ask floor f in {0.90, 0.92, …, 0.97} such that legs at f or above number at least 30 and their hits are at least the sum of their asks. If none qualifies, the floor is 0.99.

| Test date | Training legs | Adaptive floor | Adaptive: n / hit / ask sum | Fixed 96¢: n / hit / ask sum | All at 90¢+ |
|---|---:|---:|---|---|---|
| Dec 23 | 328 | 0.99 | 8 / 8 / 7.92 | 33 / 33 / 32.24 | 107 / 95 |
| Dec 25 | 504 | 0.94 | 15 / 13 / 14.34 | 7 / 7 / 6.76 | 37 / 33 |
| Dec 26 | 584 | 0.95 | 53 / 51 / 51.53 | 42 / 42 / 41.08 | 116 / 107 |
| **Total** | | | **76 / 72 (94.7%) vs 97.1¢ ask** | **82 / 82 (100%) vs 97.7¢ ask** | 260 / 235 (90.4%) |

(Dec 22 and Dec 24 had no test legs at either floor.) The adaptive rule loosens to 94–95¢ as soon as one good day enters training, and the extra legs at 94–96¢ miss. **Keep the fixed 96¢ floor.** On the history, the `prot_tel` alerts never fire:
- The 96¢+ band is 91 of 91, so the binomial miss alert is silent.
- The 93–96¢ band hit 84.5% against a 93.8¢ ask and never recovered to its ask.

This is the expected outcome.

### 3.3 Rolling sorting monitor (F4)

The Murphy decomposition is recomputed on a trailing 7-day window. Gap = model Brier − mid Brier. Share = (mid resolution − model resolution) / gap.

| Window end | NCAAB legs | Gap | Model REL − mid REL | Resolution shortfall | Share from sorting |
|---|---:|---:|---:|---:|---:|
| Dec 14 | 4,138 | 0.01261 | +0.00002 | 0.01250 | 99% |
| Dec 16 | 3,654 | 0.01374 | −0.00031 | 0.01394 | 101% |
| Dec 17 | 3,637 | 0.01284 | −0.00030 | 0.01301 | 101% |
| Dec 18 | 3,967 | 0.01181 | −0.00051 | 0.01222 | 103% |
| Dec 19 | 2,376 | 0.01246 | −0.00081 | 0.01321 | 106% |
| Dec 21 | 2,337 | 0.01055 | −0.00125 | 0.01178 | 112% |
| Dec 22 | 3,822 | 0.00892 | −0.00121 | 0.01014 | 114% |
| Dec 23 | 3,226 | 0.00728 | −0.00211 | 0.00943 | 130% |

The NCAAB model is better calibrated than the mid in 7 of 8 windows and loses only on sorting. The gap fell by 42% over nine days, but it is still 0.0073 Brier. A calibrator cannot close it. Only new information can.

For NO ceilings and NBA YES floors, the gap is between −0.00044 and +0.00009 in every window. Production `cal_p` there is price-anchored and adds nothing either way.

**Monitor rule.** For each class and day, publish `gap`, `rel_gap`, `res_gap` and `share_res`. If `share_res` ≥ 80% and `gap` > 0.002, label the class `SORTING_GAP`, meaning "do not queue calibrator sweeps". If `rel_gap` > 0.002, label it `CALIBRATION_GAP`, meaning a calibrator might help and is eligible for the board.

### 3.4 Live-format run on the Dec 28 pool (F2 corollary, pre-bet audit)

`shadow_2026-12-28.jsonl` holds 171 legs from the 04:31 PT pool: 126 `*PROT` YES (NBA 124, NFL 2) and 45 tails (NHL 21, NBA 14, NCAAF 6, NFL 4). The pool had no NCAAB legs, no unprotected YES props and no NO ceilings.

| Class | n | PASS | WARN | Mean width | Mean half spread | 96¢+ asks | 96¢+ asks with mid ≥ 96¢ | Model − mid |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| `*PROT` YES | 126 | 0 | 126 | 5.7¢ | 2.9¢ | 17 (mean mid 94.6¢) | 4 | −2.6 pp (124 legs) |
| Tails | 45 | 45 | 0 | 2.1¢ | 1.1¢ | 22 | n/a | no model |

Flags: `WARN_PROT_BELOW_96` 109, `WARN_WIDE_QUOTE` 107 (all `*PROT`), `INFO_MODEL_MID_GAP` 64.

The placed-history column `hist_band_hit` tells the builder what each ask band has hit: `*PROT` 96¢+ 100% (91 legs), 93–96¢ 84.5% (129), 90–93¢ 86.3% (160); tails 96¢+ 100% (22), 93–96¢ 93.1% (203).

**Combo multiplier efficiency** (`ticket()`; illustrative tickets, not recommendations):

| Ticket | Legs | Π mid | Π ask | Value lost to spread |
|---|---:|---:|---:|---:|
| Top 6 PASS legs, one per game (all tight tails) | 6 | 0.8546 | 0.8949 | 4.5% |
| Top 4 `*PROT` 96¢+ asks, one per game | 4 | 0.8404 | 0.9509 | **11.6%** |

At the mid, each `*PROT` leg returns 0.968 of its ask and each tail 0.989. Whether the mid or the ask is the better probability for wide `*PROT` quotes is open:
- The placed 96¢+ history (91 of 91) is above both prices.
- On tracked legs the mid is calibrated at every width (CLA-682 §4.1).
- The Dec 26 join found too few legs to tell: 36 of 212 matched a pool quote, and 2 were at 96¢+ (2 of 2 hit). By mid band, 96¢+ hit 3 of 3, 93–96¢ 2 of 2, 90–93¢ 8 of 9, and under 90¢ 17 of 22.

The 04:31 quotes are also early-morning quotes, and widths at placement time may be tighter.

**Dabble proxy.** On the same pool, `dabble16()` (one leg per player, at most 4 per game, BLOCK legs skipped) fills 16 legs, with expected hits 15.47 and P(all 16) = 0.583 assuming independence. This only shows the selector working. Real Dabble slips rank Dabble's own no-vig board (CLA-682 §5.5: raw no-vig beats every shift).

---

## 4. The prototype

### 4.1 Feature definitions (per leg)

| Field | Definition | Threshold / rule | Source finding |
|---|---|---|---|
| `mid` | (side_ask + side_bid) / 2 if bid > 0, else null | | F2 |
| `width` | side_ask − side_bid, rounded to 4 dp | `WARN_WIDE_QUOTE` if ≥ 0.05 | F2, CLA-125 |
| `half_spread` | ask − mid | Feeds ticket drag | F2 |
| `p_leg` | `mid`; ask only if there is no bid (`p_source = ask_fallback`, `WARN_NO_BID`) | Board choice; `mid` on every cell today | F1, F3 |
| `cls` | `prot_yes_floor` → PROT_YES; spread/team_total/total → TAIL; moneyline → ML; other NO → NO_CEIL; other YES → YES_PROP | | |
| `ask_band` | <85, 85–90, 90–93, 93–96, 96+ (on the ask) | | |
| `hist_band_hit`, `_n`, `_ask` | Placed hit rate of `cls|ask_band` through Dec 26 (`calib_tables.json`) | Informational | F1, F7 |
| `model_mid_gap` | model_p − mid | `INFO_MODEL_MID_GAP` if \|gap\| ≥ 0.03. A re-quote check, not a probability (CLA-645) | F4 |
| flags | `BLOCK_UNPROT_YES_PROP` (player YES with `protected != true`), `BLOCK_NCAAB_LIVE`, `WARN_PROT_BELOW_96` (PROT_YES with ask < 0.96), `WARN_WIDE_QUOTE`, `WARN_NO_BID`, `INFO_MODEL_MID_GAP` | `audit` = BLOCK if any BLOCK flag, else WARN if any WARN flag, else PASS | Standing rules |

### 4.2 Core logic (jq is the reference; the Python port matches it)

```python
def leg_row(leg, cal):            # per leg -> shadow row (schema 4.3)
def board(rows, D, win=14, lag=1, min_dates=10, min_legs=300, t_bar=3.0):
    # rows: graded legs with p = {source: prob}, mid included
    # window [D-win-lag, D-1-lag], mid >= 0.85, paired Brier vs mid, date-clustered SE
    # chosen = mid unless some source has K >= 10, N >= 300 and t >= 3 (then the max t)
def prot_tel(rows, D):            # last 5 placed *PROT dates before D
    # alert_hi_miss if P(X <= hits | n, mean ask) < 0.05 in the 96c+ band
    # alert_93_96_recovered if 5 dates, n >= 30 and hits >= sum of asks in 93-96c
def ticket(legs):                 # p_ticket_indep = prod p_leg; spread_drag = 1 - prod mid / prod ask
def dabble16(rows, gcap=4):       # skip BLOCK; sort by p_leg; one per player; <= gcap per game;
                                  # exactly 16 or SHORT_NO_SLIP with no legs
def murphy(rows):                 # 0.02 bins; brier, rel, res, unc
```

Full code: `CLA-699_scripts/lib.jq` (executed) and `cla699_findings_engine.py` (not executed; `python3 -m unittest cla699_findings_engine`).

### 4.3 Shadow-output schemas

All outputs are JSONL in the research tree only. Proposed path: `research/claude_architect/shadow/`.

**`cla699_findings_shadow.v1`**, one row per pool leg. Read by the parlay builder, the Dabble builder and the pre-bet audit.

| Field | Type | Consumer |
|---|---|---|
| `schema`, `pool_generated_pt`, `ticker`, `game_key`, `sport`, `cls`, `leg_type`, `side`, `protected`, `player` | string / bool | all |
| `ask`, `bid`, `mid`, `width`, `half_spread` | number | pre-bet audit, ticket drag |
| `p_leg`, `p_source`, `board_choice` | number / string | parlay ranking, Dabble ranking |
| `model_p`, `sharp_p`, `model_mid_gap` | number or null | audit (re-quote trigger) |
| `ask_band`, `hist_band_hit`, `hist_band_n`, `hist_band_ask` | | builder and audit display |
| `flags` | string[] | audit |
| `audit` | PASS / WARN / BLOCK | builders must skip BLOCK. WARN means a human look or a substitute leg |

**`cla699_prob_board.v1`**, one row per class or cell per slate (`prob_board_<date>.jsonl`): `level, cell, date, window_days, grade_lag_days, chosen, t_best, n_legs, n_dates, delta_vs_mid{source: {delta, se, t, K, N}}, fit_pick, data_through`.

**`prot_tel.v1`**, one row per slate: `date, n_dates, hi{n, hit, ask}, band_93_96{n, hit, ask}, p_hi_low, alert_hi_miss, alert_93_96_recovered`.

**`ticket.v1`**, one row per candidate ticket (pre-bet audit): `n_legs, n_games, p_ticket_indep, cost_ask, ev_ratio_vs_ask_product, spread_drag, min_p, n_block, n_warn, verdict`. `p_ticket_indep` assumes independent legs. Same-game structure is CLA-104/282's job, not this one.

**`dabble16.v1`**, one row per slate: `status (OK | SHORT_NO_SLIP), n_legs (16 when OK), exp_hits, p_all16_indep, legs[]`.

**`murphy_monitor.v1`**, one row per class per day: `D, n, gap, rel_gap, res_gap, share_res, label (SORTING_GAP | CALIBRATION_GAP | NONE)`.

### 4.4 Unit tests

There are 19 tests, all passing in jq. The list and the exact checks are in the README. They cover:
- mid, width and half spread on a wide `*PROT` quote;
- the 96¢ flag;
- the unprotected-YES and NCAAB blocks;
- the tight-tail pass;
- the no-bid fallback;
- the Murphy identity;
- the binomial tail (n 10, h 7, p 0.95 → 0.011504);
- the board leaving the mid only with 10+ dates (a 6-date window at t 15.9 keeps the mid);
- the `*PROT` miss alert (15 of 20 at 97¢ → p 0.00026);
- ticket drag (0.020514);
- Dabble exactly-16, short slate, one leg per player, game cap and BLOCK skip;
- the month-boundary date shift;
- the 5¢ float guard.

**Bug found and fixed during the run.** In floating point, 0.96 − 0.91 = 0.04999…, so exact 5¢ quotes were flagged inconsistently (88 wide flags instead of 107 on the Dec 28 pool). Width and model gap are now rounded to 4 dp before the comparison, and T19 locks this in. The same trap applies to any production check written as `ask - bid >= 0.05`.

---

## 5. Impact on winning each leg

| Segment | What the engine does | Evidence |
|---|---|---|
| Protected star floors (`*PROT` YES) | WARN below 96¢ ask; WARN wide quotes; history band shown | Fixed 96¢ floor 82 of 82 vs adaptive 72 of 76 (§3.2). Dec 28: only 4 of 17 96¢+ asks have a mid of 96¢+ (§3.4) |
| Right-tail breakouts | Not covered by any of the seven Findings | — |
| Extreme tail-total and spread boosters | PASS when tight; history: 96¢+ 22 of 22, 93–96¢ 93.1% (203) | Tails are the low-drag legs (1.1¢ half spread) |
| NO ceilings | Classed and banded. Placed 96¢+ NO ceilings hit 95.5% vs 97.1¢ ask (265 legs, z ≈ 1.3) | Watch only. No player NO ceiling traps per standing rules |
| Dabble 16-leg | Exactly 16 or no slip, one per player, game cap, BLOCK skipped | Rank by the Dabble no-vig p, not a shifted one (CLA-682 §5.5) |
| Combo multiplier efficiency | `spread_drag` per ticket | 4 wide `*PROT` legs lose 11.6% at the mid vs 4.5% for 6 tight tails |
| Pre-bet audit | BLOCK/WARN flags, re-quote trigger on model gap, ticket drag | Ready for shadow |
| Post-mortem | Board, `prot_tel`, Murphy monitor | Board says mid; Murphy says the NCAAB work must add resolution |

---

## 6. Promotion criteria

1. **Leg probability source (board).** A non-mid source goes live only if it has forward t ≥ 3.0 against the mid on paired Brier, with at least 10 dates and 300 legs keyed on grade timestamp. Its certified 0.90+ legs must also hit at least as often as mid 0.90+ legs at equal count per slate, and it must pass on the untouched holdout. Today: 0 of 333 eligible windows pass.
2. **`*PROT` floor changes.** The floor may move below 96¢ only if `alert_93_96_recovered` is true (5 dates, 30 or more legs, hits at least the ask sum), and the change must then be confirmed forward. It moves above 96¢ only if `alert_hi_miss` fires. Today neither fires.
3. **Spread-drag gate.** A pre-bet `spread_drag` cap, for example WARN above 8%, can be promoted only after placed legs carry the bid at placement and a 10-date forward panel shows that wide-quote legs hit at or below their mid. This needs the data fix in §0.5.
4. **Ledger.** This pass adds about 40 comparisons to the multiple-testing ledger: 9 candidates × 4 board variants and 1 floor rule. The Murphy monitor is descriptive. With CLA-682's 60, the Findings topic stands at about 100. Nothing is near a corrected bar.
5. **Blaine's approval** is required before any of this reaches live parlays, Dabble slips or live model code.

---

## 7. Verdicts by Finding (after pass 2)

| # | Finding | CLA-682 | CLA-699 implementation |
|---|---|---|---|
| F1 | Prior shift beats Platt/iso | Reject | `prot_tel` line built. The adaptive floor loses to the fixed 96¢ |
| F2 | Calibration error is in thin contracts | Reject (the error is the ask's half spread) | `WARN_WIDE_QUOTE`, `half_spread`, `spread_drag` built. Wide `*PROT` quotes are 85% of the Dec 28 `*PROT` pool |
| F3 | Select against benchmarks, not fit | Promote as a method rule | Board built and extended: 0 of 333 eligible windows leave the mid |
| F4 | The gap is sorting | Accept as a diagnosis | Rolling monitor built: 99–130% sorting on every NCAAB window |
| F5 | Conformal tooling | Reject (CLA-186) | Not implemented |
| F6 | Hobby repos | No action | — |
| F7 | Favourites calibrated | Consistent | `hist_band_hit` shows it per class and band |

---

## 8. Limits

1. **Python not run.** The port mirrors `lib.jq`, but nobody has executed it. Run its 19 tests before any import.
2. **Short `*PROT` history.** 6 placed dates. The floor test has 3 informative test dates.
3. **No bid on placed rows.** Whether the mid prices wide `*PROT` quotes correctly cannot be measured yet (§3.4).
4. **Pool timing.** The Dec 28 pool is from 04:31 PT. Widths near placement may be tighter.
5. **Three sports in the tracked panel** (NBA, NCAAB, NHL). NFL and NCAAF appear only in placed and pool rows. MLB has no priced legs on disk.
6. **The grade lag is a proxy.** The 1-day lag stands in for grade-timestamp keying.

## 9. Files

`research/claude_architect/reports/CLA-699_scripts/`: `README.md`, `lib.jq`, `cla699_findings_engine.py`, `legs.jsonl`, `calib_tables.json`, `prob_board_2026-12-27.jsonl`, `shadow_2026-12-28.jsonl`.
