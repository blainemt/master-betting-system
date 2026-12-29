# CLA-633: Live and sharp-market integration — velocity and spin decline (MLB-05)

- **Author:** Claude (Chief Quant & Pre-Live Auditor), 2026-12-28, about 05:47–06:20 AM PT. Research, specification and prototype only.
- **Sport scope:** MLB only. Velocity and spin are pitcher metrics; no other core sport has the mechanism. Cross-sport analogues were covered in CLA-540 and are not repeated here. No soccer, tennis, UFC or other sport appears anywhere in this report.
- **Builds on:** CLA-169 (validation), CLA-259 (decoded per-start velocity, shadow feed), CLA-307 (frozen 0.16 tilt, gate P6), CLA-354 (leg rules), CLA-448 (post-mortem), CLA-090 (Odds API 5M steam scanner), CLA-046 (MLB book history), CLA-629 (decoded Kalshi strikeout price paths).
- **Labels:** **[M]** measured in this run; **[V]** read from a repo file or earlier report; **[H]** design choice; **[U]** not verified in this run.
- **What ran:** `python3` (stdlib only) on JSONL extracts under `research/claude_architect/reports/`. Three analysis scripts, one gate prototype and 15 unit tests, all executed. No SQLite database or `-wal`/`-shm` file was opened, no production file was edited, and no API, order, RFQ or git-state command was run. One `grep` was refused by the permission layer (it needed an approval this session can't give); I read the same thresholds from the CLA-259 report instead.

## Executive summary

1. **Kalshi does not price velocity change, even late.** Between about 6 hours before first pitch and the last pre-game quote, the strikeout ladder moves only 0.009 log-odds per mph of three-start velocity change (z 2.9; 3,576 pitcher-games). The outcome tilt is 0.27 per mph, so the market absorbs about 3% of the signal in that window. Big decliners' ladders do not move at all (−1 mph or more: +0.003, SE 0.008). Measured against the 6-hour mid the tilt is 0.278; against the final mid it is 0.269 (z 4.8–5.0, 23,012 legs) [M].
2. **Velocity and Kalshi steam are separate pieces of information.** A 6-hour move passes through to outcomes about one for one (coefficient 1.27 against the 6-hour mid, SE 0.19). The velocity × move interaction is zero (z 0.19). Fitted on April–June and scored on July–September, the interaction model adds nothing over the frozen 0.16 tilt (ΔBrier −0.00005, z −0.26). The frozen tilt still helps on every steam bucket and in all six months (pooled z −3.46, the CLA-307 figure reproduced) [M]. **For timing, this means nothing is gained by waiting for the market to "confirm" velocity.** It never does.
3. **The lock zone is where it matters, and there it is weak and unstable.** YES strikeout floors at 85c+ on decliners (≥0.5 mph down) hit 86.6% against a 90.4c ask (−3.8 pp, n 531). The sign flips between halves: +1.3 pp in April–June, −6.8 pp in July–September. Gainer NO ceilings run −3.1 pp against the ask, negative in both halves (−4.1, −1.8), but NO ceilings as a whole already run −1.6 pp [M]. Neither result reaches the forward t ≥ 3.0 bar.
4. **New, path-based: YES floors at 85c+ whose mid moved ≥ 2c in either direction over the last 6 hours hit 3.2 pp under the ask (n 581).** Flat floors hit −0.5 pp (n 2,746). The sign is the same in both halves (moved minus flat −3.4 and −2.3 pp; pooled z about −1.6). This is a re-quote/switch-pitcher signal, separate from velocity. Shadow only [M].
5. **Velocity drop as an injury-news lead.** After a start ≥ 2 mph below a pitcher's baseline, 20.6% of next starts come 11+ days later and 11.8% never come that season. The steady-start rates are 7.6% and 1.4%. For −1 to −2 mph the rates are 12.7% and 4.0% (z about 4.5 against steady; starts before Sept 1, 2023–2026) [M]. The velocity is public days before the IL news, so this works as a **probable-confirmation hold**: no early placement on that pitcher. It is not a price edge.
6. **Book game lines move a little with velocity, and outcomes don't follow.** Retail moneylines move 0.011 log-odds per mph of net starter velocity from open to close (z 5.4). Totals drop 0.03 runs per mph (z −3.6). Velocity does not predict moneyline results against the open (z −0.9) or the close (z −1.2), nor totals against the close (z −0.4; 3,475–3,630 games, 2023–Aug 2025) [M]. **There's no booster use: tail-total and spread boosters ignore velocity.**
7. **The deliverable is a shadow gate (`cla633.mlb05.velo_live.shadow.v1`) with tests.** It combines the velocity class, feature freshness, the IL-precursor hold, the 6-hour Kalshi path, quote age, Odds API `pitcher_strikeouts` steam, the live first-inning fastball delta (informational only) and the *PROT check. Nothing is promoted. Live tickets are mostly unaffected anyway: standing orders already ban player NO ceilings, and *PROT YES strikeout floors need 96c+, where only about 400 2026 legs existed. The main effects would land on Dabble MLB legs and the pre-bet and post-mortem audits, from Opening Day 2027.

---

## 1. Scope, data and safety

| Item | Detail |
|---|---|
| Period | MLB 2023 – Sept 2026 (offseason now). No MLB game exists on or after 2026-12-27, so the sealed holdout is not touched |
| Kalshi legs | `CLA-259_scripts/legs259.jsonl` (28,034 real 2026 strikeout YES-over quotes with the as-of velocity change `d3`, flags, final pre-game bid/ask, outcome) joined on (date, game_pk, pitcher, rung) to `CLA-629_scripts/k_path_2026.jsonl` (same rows: `yes_bid_6h`, `yes_ask_6h`, `yes_ask_60m`, `tip_ts`, `quote_ts`, `n_pre_candles`). 28,026 matched, 8 dropped for mismatched ask/outcome; 26,400 have a 6-hour quote with spread ≤ 10c; 24,331 have `d3` [M] |
| Starts | `CLA-259_scripts/ev.jsonl`, 19,174 starts with as-of velocity features and outcomes [V] |
| Book lines | `CLA-046_scripts/sbr_clean.jsonl` (retail open/close moneyline, 2021–Aug 2025) joined to `CLA-121_scripts/feat.jsonl` (game table with starters, open and close total) on date + home team, doubleheaders and duplicate keys dropped: 6,062 games joined, 3,475 with both starters' `d3` [M] |
| Not on disk | Any sportsbook strikeout-prop history (CLA-046 §4.4 [V]; `data/odds_api_historical/` has no MLB folder at top level [M]); any in-game Kalshi strikeout price; pitch-level Statcast beyond one day (`CLA-070_scripts/sc_slim.jsonl`); any Dabble MLB leg (graded Dabble table covers Nov 28–Dec 11) [V] |
| Velocity definition | CLA-259's as-of construction (report lines 63–93) [V]: `d3` = mean primary-fastball start velocity over the last three starts within 60 days (needs two) minus the mean over starts 4–11 back (needs three, ≤ 400 days), minus a 21-day league drift. The pooled source mixes four-seamers and sinkers. **No spin column exists per start**, so "spin decline" stays untested beyond one day (CLA-169 [V]) |

Definitions used throughout: "price" for a YES floor is the YES ask; for a NO ceiling it is `1 − yes_bid`. "Mid" is the side's mid. Gaps are hit rate minus price in percentage points, with SEs clustered by pitcher-game. Regressions are offset logits on `logit(mid)`, clustered by pitcher (219) or date (173). `dv = clip(d3, ±2)`.

---

## 2. What was already known (do not re-derive)

| Fact | Source |
|---|---|
| Three-start change persists: r 0.56, slope 0.74 into the next start | CLA-259 [V] |
| Mechanism: after a ≥1 mph decline, strikeout rate −1.5 to −1.7 pts; batters faced unchanged (no early hook) | CLA-259 [V] |
| Mid-ladder tilt 0.25–0.27 per mph vs Kalshi mid; frozen 2023–25 coefficient 0.16 scores z −3.4 on 2026 | CLA-259, CLA-307 [V] |
| Velocity class does not move moneyline/totals vs close; same-game starter floors independent (r 0.02) | CLA-354 [V] |
| Decliner's safer rung fails (85.7% at 94.8c): switch pitcher, never step down | CLA-354 [V] |
| Ticket-level velocity veto dead against a placebo; 8-leg K NO-ceiling tickets z −3.5 | CLA-448 [V] |
| Steam thresholds: FLAG 2 pp against, BLOCK 4 pp book or 5c Kalshi; book moves pass through ~0.85 | CLA-090 [V] |
| Within one start, fastball fades ~0.4 mph from pitches 1–25 to 76–100; fade by pitch 60 does not predict later strikeout rate (r +0.07) | CLA-169 (one day, 30 starters) [V] |

---

## 3. Findings

### 3.1 The Kalshi ladder does not absorb velocity [M]

One row per pitcher-game: the mean over rungs (mid 8–92c at both times) of `logit(final mid) − logit(6h mid)`, regressed on `dv`.

| Model | n | Slope (log-odds per mph) | SE | z |
|---|---|---|---|---|
| Clustered by pitcher | 3,576 | +0.0086 | 0.0029 | 2.94 |
| Clustered by date | 3,576 | +0.0086 | 0.0032 | 2.72 |

Mean absolute ladder move: 0.075 log-odds. 25.7% of pitcher-games move ≥ 0.10.

Dose by velocity band (mean ladder move, SE):

| Band | n | Move |
|---|---|---|
| ≤ −1.0 mph | 142 | +0.0031 (0.0078) |
| −1.0 to −0.5 | 478 | −0.0032 (0.0049) |
| steady | 2,329 | +0.0080 (0.0021) |
| +0.5 to +1.0 | 479 | +0.0196 (0.0057) |
| ≥ +1.0 | 148 | +0.0035 (0.0080) |

Reading: the small pooled slope comes from mild gainers. The market makes no move against decliners in the last 6 hours. Kalshi strikeout makers set the ladder from something that ignores recent velocity, and nobody trades it into line before first pitch.

### 3.2 Velocity tilt before and after the late path; steam pass-through [M]

Same 23,012 legs (mid 3–97c at both times), offset logit:

| Offset | dv coefficient (SE, z) | Move coefficient (SE, z) |
|---|---|---|
| 6-hour mid | 0.278 (0.056, 4.96) | — |
| Final mid | 0.269 (0.056, 4.83) | — |
| 6-hour mid + move | 0.266 (0.056, 4.79) | 1.274 (0.190, 6.69) |
| Final mid + move | 0.266 (0.056, 4.79) | 0.274 (0.190, 1.44) |

- The velocity coefficient is the same whichever price it is scored against.
- The late Kalshi move passes through at least one for one. The extra 27% continuation is not significant, and it matches CLA-113's "one for one" [V].
- Chronological walk-forward of the interaction: fitted on Apr–Jun (10,476 legs): dv 0.268 (z 3.54), move 0.444 (z 1.87), dv × move 0.081 (z 0.19). Scored on Jul–Sep (12,536 legs):

| Model vs the final mid | ΔBrier | SE | z |
|---|---|---|---|
| Interaction model | −0.000519 | 0.000375 | −1.38 |
| Frozen 0.16 tilt | −0.000468 | 0.000207 | −2.26 |
| Interaction vs frozen 0.16 | −0.000051 | 0.000195 | −0.26 |

### 3.3 The frozen 0.16 tilt by steam, quote age, month and zone [M]

Frozen tilt `p = sig(logit(mid) + 0.16·dv)`, scored on 2026 (coefficient fitted on 2023–25 only; forward-honest). ΔBrier < 0 means the tilt beats the mid.

| Cut | n | ΔBrier (z) | In-cell slope (z) |
|---|---|---|---|
| All | 24,161 | −0.000568 (−3.46) | — |
| All, P1 0.25 | 24,161 | −0.000676 (−2.66) | — |
| 6-hour path aligned with velocity (≥ 2c) | 2,268 | −0.001466 (−2.50) | 0.337 (3.29) |
| Path against velocity | 1,906 | −0.001164 (−1.63) | 0.300 (2.41) |
| Flat path or \|dv\| < 0.25 | 18,962 | −0.000405 (−2.68) | 0.243 (4.00) |
| No 6-hour quote | 1,025 | −0.000487 (−0.76) | 0.239 (1.27) |
| Last quote ≤ 10 min before first pitch | 10,297 | −0.000789 (−3.06) | 0.331 (3.71) |
| 10–30 min | 2,767 | −0.000402 (−0.96) | 0.214 (1.62) |
| > 30 min | 11,097 | −0.000405 (−1.70) | 0.223 (2.92) |
| YES ask ≥ 85c | 3,210 | −0.000171 (−1.52) | 0.272 (2.40) |
| NO ask ≥ 85c | 6,506 | −0.000119 (−1.62) | 0.225 (2.30) |
| Mid 10–90c | 18,778 | −0.000710 (−3.45) | 0.269 (4.92) |

By month, ΔBrier is negative in all six (Apr −0.00075, May −0.00106, Jun −0.00019, Jul −0.00031, Aug −0.00054, Sep −0.00069). The tilt is strongest on the freshest quotes, so a late quote does not wash it out.

### 3.4 The 85c+ lock zone: velocity class × 6-hour path [M]

YES strikeout floors (hit / price, gap vs ask, SE, n):

| Velocity class | All paths | Flat (< 2c) | Mid fell ≥ 2c | Mid rose ≥ 2c |
|---|---|---|---|---|
| All | 89.2 / 90.3, −1.14 (0.56), 3,566 | −0.53 (0.62), 2,746 | −4.25 (2.45), 221 | −2.48 (1.81), 360 |
| Decliner (dv ≤ −0.5) | 86.6 / 90.4, **−3.80** (1.66), 531 | −3.69 (1.92), 399 | 80.4 / 88.4, −7.9 (5.8), 46 | −5.6 (5.3), 46 |
| Steady | 89.4 / 90.3, −0.88 (0.72), 2,126 | +0.05 (0.77), 1,668 | −3.64 (3.21), 125 | −3.17 (2.41), 220 |
| Gainer (dv ≥ 0.5) | 91.3 / 90.4, +0.89 (1.26), 553 | +1.21 (1.34), 433 | −4.3 (6.5), 31 | −0.9 (3.9), 63 |
| No `d3` | 88.2 / 90.1, −1.86 (1.77), 356 | −2.37 (2.20), 246 | — | — |

NO strikeout ceilings:

| Velocity class | All paths | Flat | Moved against leg | Moved toward leg |
|---|---|---|---|---|
| All | 90.4 / 92.1, −1.64 (0.43), 7,596 | −1.72 (0.48), 5,813 | −1.62 (1.19), 821 | −0.20 (1.24), 565 |
| Decliner | 92.4 / 92.2, +0.16 (0.99), 1,126 | +0.38 | −3.7 (3.6), 111 | +1.6 (2.7), 87 |
| Steady | 90.5 / 92.0, −1.49 (0.57), 4,288 | −1.76 | +0.24 | −0.80 |
| Gainer | 89.0 / 92.1, **−3.07** (1.16), 1,174 | −2.63 (1.27) | 84.8 / 90.5, −5.7 (3.3), 145 | −3.3 (4.1), 85 |
| No `d3` | 89.7 / 92.3, −2.62 (1.19), 1,008 | −3.06 | −1.51 | +3.4 |

Chronological halves (gap vs ask):

| Cell | Apr–Jun | Jul–Sep |
|---|---|---|
| YES floor, decliner | **+1.34** (2.07), 196 | **−6.81** (2.31), 335 |
| YES floor, steady | −0.38 (1.06), 904 | −1.25 (0.99), 1,222 |
| NO ceiling, gainer | −4.05 (1.56), 673 | −1.76 (1.72), 501 |
| NO ceiling, steady | −1.36 (0.80), 2,066 | −1.62 (0.81), 2,222 |
| NO ceiling, decliner | +0.63 (1.38), 545 | −0.28 (1.42), 581 |

Reading:
- The decliner floor gap is a second-half result. The same instability showed up in CLA-354 as a missing dose-response and a star split that flips sign. That is not a promotable veto.
- Gainer NO ceilings are worse than steady in both halves (−2.7 pp and −0.1 pp), but most of the gap is the class-wide NO-ceiling shortfall.
- Decliner NO ceilings sit at the ask. They are not a boost, because the standing orders ban player NO ceilings on live tickets.

### 3.5 Path volatility on YES floors at 85c+ [M]

| Half | Moved ≥ 2c (either way) | Flat | Moved minus flat |
|---|---|---|---|
| Apr–Jun | 87.0 / 89.5, −2.53 (1.95), 299 | 91.6 / 90.8, +0.86 (0.87), 1,134 | −3.4 (z about −1.6) |
| Jul–Sep | 85.5 / 89.3, −3.82 (2.18), 282 | 88.8 / 90.3, −1.51 (0.85), 1,612 | −2.3 (z about −1.0) |

Both directions are bad. A floor whose mid rose into the zone is as weak as one that fell. My reading is that a moving ladder marks unsettled information (lineup, umpire, weather, news), and the 85c+ price under-states that uncertainty. This is consistent with CLA-090's stale-number result in other sports [V]. It is independent of velocity: the steady class shows the same pattern. Shadow tag `PATH_UNSETTLED_6H`.

### 3.6 Staleness: quote age and trading depth [M]

- **Quote age** (scheduled first pitch minus last pre-game candle): 10th percentile 5 min, median 15, 75th and 90th percentiles 40 min.
- **Candles per leg:** median 16; 97% of lock-zone legs have 7 or more.
- **Gaps vs ask by quote age:**
  - YES floors: ≤ 10 min −1.16 (n 1,499); 10–30 min −1.91 (385); > 30 min −0.94 (1,682).
  - NO ceilings: −1.89, −0.99, −1.57.
- Quote age is not a velocity-specific risk. Keep the general 60-minute re-quote gate from CLA-607 [V].
- In the replay, YES floors quoted more than 60 min out hit +2.2 pp over ask (n 194), and NO ceilings −3.4 (n 253). Both samples are small and pull in opposite directions.

### 3.7 Book game lines: absorption and outcomes [M]

`net = dv(home starter) − dv(away starter)`; 3,475 games, clustered by date (442).

| Test | Coefficient | SE | z |
|---|---|---|---|
| Moneyline move, logit(close) − logit(open), on net | +0.0113 per mph | 0.0021 | 5.44 |
| Total line move, close − open (runs), on dv sum | −0.030 runs per mph | 0.0083 | −3.63 |
| Home win vs open price, on net | −0.037 | 0.041 | −0.89 |
| Home win vs close price, on net | −0.048 | 0.041 | −1.17 |
| Total runs minus close total, on dv sum (3,630) | −0.037 runs per mph | 0.085 | −0.43 |
| Over vs close price, on dv sum (3,485) | −0.050 | 0.040 | −1.25 |

Books shade game lines in the direction velocity implies, and outcomes show no velocity effect at either price. The strikeout effect (−1.5 points of strikeout rate) is too small to move runs. **No gate or boost for MLB tail totals, run lines or moneylines.**

### 3.8 Injury-news analogues [M]

MLB has no ESPN-style injury feed in our stack. The relevant news events are a **probable change or scratch**, an **IL placement after a bad start**, and a **return from the IL or a call-up** with no velocity history.

Drop in the most recent start (that start's fastball mean minus base, drift-adjusted). Starts before Sept 1, 2023–2026:

| Drop | n | Next start 11+ days later | No further start that season |
|---|---|---|---|
| ≤ −2.0 mph | 102 | 20.6% (SE 4.0) | 11.8% |
| −2.0 to −1.0 | 980 | 12.7% (1.1) | 4.0% |
| −1.0 to −0.5 | 1,706 | 7.9% (0.7) | 1.3% |
| −0.5 to +0.5 | 5,819 | 7.6% (0.4) | 1.4% |
| ≥ +0.5 | 2,955 | 7.7% (0.5) | 1.8% |

The drop includes in-game injury exits, where a short start shows a low velocity. Either way, the reading is public as soon as Statcast posts it, while the IL move or skipped turn comes days later. When such a pitcher is listed for the next turn, the listing is more likely to change. The rule is to **hold until the probable is confirmed close to first pitch**, never to place early.

- **Return or call-up with no velocity reading** (flag `MISSING`): YES floors at 85c+ hit 85.6% vs a 90.2c ask (−4.5 pp, SE 2.6, n 188). NO ceilings −2.3 pp (n 558). At 95c+, missing-velocity NO ceilings hit 92.8% vs 96.4c (n 362).
- Long rest alone is not the issue: YES floors with 11+ days of rest hit 90.2% at 90.2c (n 123; `CLA-629_scripts/legs629_rest.jsonl`).

### 3.9 Last start vs three-start change [M]

On legs vs the final mid:
- Alone: `d3` 0.266 (z 4.92); `d_last` 0.205 (z 4.45).
- Together: `d3` 0.186 (z 2.44), `d_last` 0.105 (z 1.62).

Keep `d3` as the primary feature. `d_last` adds a little and is noisier.

### 3.10 The 95c+ band (the *PROT-eligible zone) [M]

| Class | YES floors hit / ask, n | NO ceilings hit / ask, n |
|---|---|---|
| Decliner | 89.6 / 95.6, 67 | 95.7 / 96.3, 392 |
| Steady | 94.0 / 95.6, 215 | 94.2 / 96.1, 1,373 |
| Gainer | 97.4 / 95.7, 78 | 94.3 / 96.3, 387 |
| No `d3` | 94.4 / 95.8, 36 | 92.8 / 96.4, 362 |

The decliner YES floor sits 4.4 pp below steady (z about −1.1). The direction matches CLA-448's ticket finding, but the sample is tiny: 396 YES floor legs at 95c+ in the whole 2026 season.

### 3.11 Live in-game state: what can and cannot be said [V]

- No in-game Kalshi strikeout prices exist on disk. `k_path_2026.jsonl` is pre-game only, and the last candle is 5–60 min before first pitch.
- Pitch-level velocity exists for one day only. On that day, CLA-169 found that fade by pitch 60 does not predict later strikeout rate (r +0.07). Faded starters threw 5.4 fewer pitches afterwards (SE 4.7).
- Live velocity is therefore specified as **capture plus an informational tag only** (§4, §7). It is never a placement input: live auto-cash-out stays locked off, and our tickets are pregame.

---

## 4. Timing and staleness specification [H]

All times relative to scheduled first pitch (T). The feature is pre-game. The market does not move toward it (§3.1), so there is no race against Kalshi, only against news.

| Time | Step | Check | Fails → |
|---|---|---|---|
| Previous start + ≥ 2 h | Rebuild `d3`, `d_last`, `last_drop` from Statcast for that start (CLA-259 stage B definitions) | `feature_built_ts > last_start_end_ts`; source row count for that start ≥ 12 primary fastballs | `VELO_FEATURE_PREDATES_LAST_START`, `dv = null` |
| T − 24 h to T − 6 h | Shadow pool build: tag every MLB strikeout leg | Last start ≤ 14 days before slate | `VELO_LAST_START_GT14D` (treated as missing) |
| T − 6 h | Snapshot the Kalshi ladder (`mid_6h`) and the Odds API `pitcher_strikeouts` consensus (5M scanner, CLA-090 cadence) | Spread ≤ 10c for `mid_6h` | `NO_6H_QUOTE` (info) |
| T − 6 h to T − 90 min | Probable watch: if `last_drop ≤ −1.0`, require a confirmed probable | Probable confirmed (lineup card or MLB Stats API probable unchanged) within 90 min of T | `IL_PRECURSOR_UNCONFIRMED_PROBABLE` → **HOLD** (do not include in an early ticket) |
| T − 90 to T − 10 min | Placement window for MLB strikeout legs (after lineups) | Last Kalshi quote ≤ 60 min old; book snapshot ≤ 10 min old; \|mid − mid_6h\| < 2c on 85c+ YES floors; book move against < 2 pp | `QUOTE_OLDER_THAN_60M`, `PATH_UNSETTLED_6H`, `BOOK_STEAM_AGAINST_FLAG/BLOCK` |
| T to end | Live capture only: first-inning and running primary-fastball mean vs `v_base` | ≥ 10 fastballs | `LIVE_VELO_DOWN` at ≤ −1.5 mph (info, post-mortem only) |

**Placement guidance (all shadow):**
- MLB strikeout legs are an exception to "place early after injury checks". The probable and the lineup are the injury check, and they firm up only within a few hours of first pitch.
- Velocity itself argues for no delay, because the market never absorbs it. So place in the T − 90 to T − 10 min window.
- Never place a pitcher under an IL-precursor hold before confirmation.

---

## 5. Gate and boost logic by product [H]

| Product | Rule (shadow until promoted) | Evidence |
|---|---|---|
| **Protected star floors (Kalshi *PROT YES strikeout floors)** | *PROT required on every YES player prop (`PROT_MISSING_ON_YES_PROP` = veto). Only 96c+ *PROT floors are eligible (house rule, CLA-296). Decliner (dv ≤ −0.5) → `FLOOR_DECLINER_SWITCH_PITCHER`: switch to another pitcher at a similar ask. **Never** step to a safer rung on the same decliner (85.7% at 94.8c, CLA-354), and if the safer rung is at its exposure cap, switch player. Missing velocity → veto as an anchor | §3.4, §3.8, §3.10 |
| **Right-tail breakouts** (high strikeout rungs, low price) | Rank-only: frozen 0.16 tilt (gainers up, decliners down). Never a stake input; no new leg added because of it | §3.3 (mid-ladder z −3.45) |
| **Independent extreme tail-total / spread boosters** | No velocity input. Velocity does not predict totals, run lines or moneylines against the close | §3.7 |
| **Player NO ceilings** | Already banned on live tickets by standing order. Gainer `CEILING_GAINER` and missing-velocity tags kept for research and post-mortem only | §3.4, CLA-448 |
| **Dabble 16-leg slips (MLB legs, from 2027)** | Slip stays exactly 16 legs. Velocity can swap a leg, never change the count: drop a decliner's over / gainer's under at the main line and fill the slot with the next-best independent leg. IL-precursor hold applies; wait for confirmed probables, as with the NHL goalie wait | §3.2, CLA-307 main-line direction 55.3% on 1,285 [V] |
| **Combo multiplier efficiency** | Swaps are price-matched (within 1c of the vetoed leg's ask), so the multiplier is unchanged. Ticket-level velocity veto is not used for selection (dead vs placebo, CLA-448) | CLA-448 [V] |
| **Pre-bet audit** | Attach the shadow row to the immutable pre-bet snapshot: `dv`, class, tags, `p_mid`, `p_tilt`, `mid_6h`, book move, probable confirmation time | §7 |
| **Post-mortem** | For every MLB strikeout miss record whether it was tagged `FLOOR_DECLINER`, `PATH_UNSETTLED_6H`, `IL_PRECURSOR` or `LIVE_VELO_DOWN`. Report the tag's miss share vs its leg share with a placebo tag (`(pitcher_id + day) % 4`) | CLA-448 method [V] |

Severity order: `SHADOW_VETO` > `SHADOW_HOLD` > `SHADOW_WATCH` > `INFO` > `PASS`; `NO_SIGNAL` for any non-MLB leg.

---

## 6. Exact feature definitions

| Feature | Definition | Available |
|---|---|---|
| `d3` (`d_l3`) | CLA-259: mean `v_start` of the primary fastball over the previous three starts within 60 days (needs 2), minus the mean over starts 4–11 back (needs 3, ≤ 400 days), minus 21-day league drift `Σ change / (count + 60)` | After the previous start posts |
| `dv` | `clip(d3, −2, +2)`; null if `d3` is null or the feature is stale | Pre-game |
| `d_last` | `v_last − mean(starts 2–9 back) − league_drift_last` | Pre-game |
| `last_drop` | Previous start's `v_start − v_base − league_drift_last` | Pre-game |
| Velocity class | decliner dv ≤ −0.5; gainer dv ≥ +0.5; else steady; `MISSING` with CLA-259 reason | Pre-game |
| `mid_6h` | (yes_bid + yes_ask)/2 at the leg's rung at T − 6 h, spread ≤ 10c | T − 6 h |
| `path_move` | side mid now − side `mid_6h` | Placement |
| `quote_age_s` | T − last Kalshi quote time | Placement |
| `book_move_pp_against` | Odds API `pitcher_strikeouts` (and `_alternate`) no-vig consensus at the leg's line, first pull after T − 6 h vs latest, signed against our side; CLA-090 steam definition (≥ 3 book families, ≥ 1.5 pp props) | Placement (5M feed) |
| `probable_confirmed_ts` | Latest time the probable was seen unchanged on the MLB Stats API schedule / lineup card | Placement |
| `live_fb_delta` | Running mean of primary-fastball release speed in this game (≥ 10 pitches) − `v_base` | In game (capture only) |
| `p_tilt` | `sig(logit(yes_mid) + 0.16·dv)` for YES; `1 −` that for NO | Pre-game |

---

## 7. Shadow-output schema `cla633.mlb05.velo_live.shadow.v1`

```json
{
  "schema": "cla633.mlb05.velo_live.shadow.v1",
  "action": "none_shadow_only",
  "stake_usd": 0,
  "rating_source": "market_mid",
  "slate_date": "2027-04-01",
  "sport": "MLB",
  "venue": "kalshi | dabble",
  "market": "K_FLOOR_YES | K_CEIL_NO | K_MAIN",
  "side": "yes | no",
  "ticker": "string",
  "rung": 3,
  "pitcher_id": 0,
  "game_pk": 0,
  "ask_side": 0.96,
  "p_mid": 0.955,
  "p_tilt": 0.951,
  "dv": -0.62,
  "d_last": -0.40,
  "last_drop": -1.2,
  "velo_class": "decliner | steady | gainer | missing",
  "missing_reason": null,
  "mid_6h": 0.97,
  "path_move": -0.015,
  "quote_age_s": 900,
  "book_move_pp_against": 0.8,
  "probable_confirmed_ts": 1806000000,
  "live_fb_delta": null,
  "tags": ["FLOOR_DECLINER_SWITCH_PITCHER", "IL_PRECURSOR_CONFIRMED"],
  "verdict": "SHADOW_VETO",
  "feature_built_ts": 0,
  "snapshot_ts": 0,
  "result": null,
  "graded_ts": null
}
```

Write one row per candidate leg per pool build to `research/claude_architect/reports/CLA-633_scripts/shadow/<slate>.jsonl` in shadow mode (proposed path; nothing writes it yet). Rows are immutable. Grading appends a second row with `result` and `graded_ts`; the first row is never edited.

---

## 8. Prototype and replay [M]

Files in `research/claude_architect/reports/CLA-633_scripts/`:

| File | What it is | Ran |
|---|---|---|
| `analysis.py` | Join, absorption, tilt, walk-forward, lock-zone cells, staleness, book absorption → `results.json` | Yes |
| `analysis2.py` | IL precursor, d1 vs d3, totals residual, dose, chronological halves → `results2.json` | Yes |
| `cla633_velo_live_gate.py` | `evaluate(leg, velo, news, book, live)` → shadow row (stdlib only; not wired into anything) | Yes (via tests and replay) |
| `test_cla633_velo_live_gate.py` | 15 unit tests (PASS path, non-MLB, *PROT, decliner veto and lock-zone boundary, gainer NO ceiling, missing, path, IL hold and confirm, stale feature, quote age, book FLAG/BLOCK, live info, scratch, tilt cap) | **15/15 pass** |
| `replay_2026.py` | Gate on 2026 legs at 85–99c → `replay_2026_summary.json` | Yes |

One test initially failed on my own expectation (a confirmed IL precursor gives `INFO`, not `PASS`). I corrected the test, not the code.

The replay is in-sample: the class thresholds come from CLA-169/259, and the path tag was chosen in this brief on the same legs. News, book and live inputs do not exist for 2026, so it is not a forecast.

| Side / verdict | n | Hit | Price | Gap (SE) |
|---|---|---|---|---|
| YES PASS | 1,585 | 90.3 | 90.4 | −0.08 (0.79) |
| YES INFO | 532 | 90.0 | 90.5 | −0.43 (1.32) |
| YES SHADOW_WATCH | 562 | 88.1 | 89.9 | −1.83 (1.42) |
| YES SHADOW_VETO | 887 | 87.3 | 90.3 | −3.02 (1.23) |
| NO PASS | 5,029 | 91.0 | 92.0 | −1.03 (0.51) |
| NO SHADOW_WATCH | 1,189 | 89.7 | 92.6 | −2.96 (1.08) |
| NO SHADOW_VETO | 1,177 | 89.0 | 92.1 | −3.05 (1.16) |

Pseudocode for wiring in shadow mode (proposed, not implemented):

```
for leg in pool where sport == "MLB" and market in K_*:
    velo = velo_store.asof(leg.pitcher_id, slate_date)        # built after last start posts
    news = probables.latest(leg.game_pk, leg.pitcher_id)
    book = steam_scanner.leg_move(leg, window="6h")           # CLA-090 5M scanner output
    row  = cla633.evaluate(leg, velo, news, book, live=None)
    append_immutable(shadow_path(slate_date), row)            # never alters pool order or stakes
```

---

## 9. Promotion criteria and multiple-testing ledger [H]

Nothing here can reach live parlays, Dabble slips or live model code without Blaine seeing it and saying yes. All gates are scored on **2027 forward data only**, on single contracts first.

| Gate | Promote if (all required) | Kill if |
|---|---|---|
| **Q1 `PATH_UNSETTLED_6H`** (YES K floors 85c+) | ≥ 600 tagged legs; moved-minus-flat gap ≤ −2.0 pp; pitcher-game-clustered t ≤ −3.0; same sign in both halves of 2027; placebo tag (random 2c-equivalent share) null | Gap > −0.5 pp after 600 legs |
| **Q2 IL-precursor HOLD** (process rule) | Tagged starts' probable-change or scratch rate ≥ 2× untagged with z ≥ 3.0; floors on confirmed tagged starts not worse than untagged by > 1 pp | Change rate < 1.5× after 300 tagged starts |
| **Q3 decliner floor veto at 96c+ *PROT** | ≥ 300 tagged *PROT legs; gap vs ask ≤ −2.0 pp, t ≤ −3.0; ticket-level replay beats the CLA-448 placebo | Sign flip between 2027 halves (as in 2026) |
| **Q4 book K-prop steam × velocity** | After ≥ 1 season of 5M `pitcher_strikeouts` capture: books move toward velocity on decliners (slope > 0, t ≥ 3) **and** Kalshi lags (residual tilt vs Kalshi persists, t ≥ 3) | Kalshi absorbs book moves one for one |
| **P1, P6** (CLA-307) | Unchanged: P1 frozen 0.25 tilt on 10–90c, P6 2027 85c+ zone 8,000 quotes, z ≤ −3.0 | Unchanged |
| **Live `LIVE_VELO_DOWN`** | Not a placement gate. Promote to post-mortem attribution only once ≥ 500 tagged starts show a later-inning strikeout deficit with t ≥ 3 | — |

**Multiple-testing ledger entry for CLA-633:**
- About 120 looks: 2 absorption fits, 5 dose bands, 6 tilt fits, 1 walk-forward interaction, 19 frozen-tilt cuts, about 50 lock-zone cells, 10 half cells, 4 path halves, 12 staleness cells, 2 missing cells, 6 book tests, 5 IL bands, 3 d1/d3 fits, 8 95c+ cells, and the replay.
- Under Holm at about 120 looks, the only results above z 3.5 are mechanism or market-behaviour facts. These are the tilt (a replication of CLA-259/307, not a new test), book moneyline absorption (z 5.4), total-line absorption (z −3.6) and the IL-precursor rate (z about 4.5).
- **No leg-level edge result survives.** The untouched holdout is 2027 data.

---

## 10. Gaps and unverified items

1. **No sportsbook strikeout-prop history** on disk [V]. Q4 needs the 5M scanner to capture `pitcher_strikeouts` and `pitcher_strikeouts_alternate` from Opening Day 2027. Market keys come from CLA-090's Sept 2026 probe [V]; I did not re-check them.
2. **No spin per start**, and the velocity source pools four-seamers and sinkers (CLA-169 defects [V]). "Spin decline" is untested beyond one day.
3. **No in-game Kalshi strikeout prices and only one day of pitch-level data.** Live claims are design only.
4. **Kalshi rules for a scratched probable** (void, settle or relist) are not verified here [U]. The HOLD exists so the question never arises at placement.
5. **Statcast posting lag** after a start (I assumed ≥ 2 h) is unverified [U].
6. **Which 2026 MLB strikeout markets were *PROT-designated** is not recorded in these extracts [U]. The 96c+ band is used as the proxy.
7. **The `last_drop` IL-precursor table uses each start's realised mean**, which is known only after that start. That is correct for the next start's gate, but it also counts in-game injury exits.
8. **The 6-hour quote is a single snapshot.** A sub-hour path (`yes_ask_60m` has no bid) was not used for mids.

---

## 11. Files

- Report: `research/claude_architect/reports/cla-633_live_and_sharp_market_integration_velocity_and_spin_decline.md`
- Scripts and outputs: `research/claude_architect/reports/CLA-633_scripts/` (`analysis.py`, `analysis2.py`, `results.json`, `results2.json`, `cla633_velo_live_gate.py`, `test_cla633_velo_live_gate.py`, `replay_2026.py`, `replay_2026_summary.json`)
- Inputs read (read-only): `CLA-259_scripts/legs259.jsonl`, `CLA-259_scripts/ev.jsonl`, `CLA-629_scripts/k_path_2026.jsonl`, `CLA-629_scripts/legs629_rest.jsonl`, `CLA-121_scripts/feat.jsonl`, `CLA-046_scripts/sbr_clean.jsonl`, the CLA-259/307 reports and READMEs, `research/discovery/niche_micro_stats_catalog.md:101`, `research/FREE_ODDS_SOURCES.md:234-241`
