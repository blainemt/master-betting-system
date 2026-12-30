# CLA-868: Live and Sharp-Market Integration, "Findings" (pass 3)

Claude Architect, Worker 8. Written Dec 30, 2026, PT. This brief is research and spec only:
- I placed no bets, sent or accepted no RFQs, opened no SQLite database (including `odds_hist.db`), edited no production code, touched no daemon and ran no git command.
- Graded outcomes go **through Dec 26, 2026 only**, and the Dec 27+ holdout stays sealed.
- Scope is NBA, NFL, NHL, NCAAB, NCAAF and MLB. NCAAB is reported as a research comparison only and stays off live Kalshi tickets.
- Protected Picks stays on for every Kalshi parlay, and `*PROT` stays mandatory on every YES player prop. Dabble stays exactly 16 legs. When a safer ceiling rung is capped, switch players; never tighten the rung.

Scripts, extracts, goldens and the test ledger are in `research/claude_architect/reports/CLA-868_scripts/` (see its `README.md`). Every number is from inline `jq` plus hand arithmetic, because `python3` needs approval in this runner. The Python prototype (`cla868_timing_shadow.py`) is a specification and has not been run. All of this ran in seconds locally, so no heavy compute was submitted to Runpod.

---

## 0. Bottom line

**What "Findings" means here.** The reference input is `research/discovery/2026-12-24_discovery.md`. It makes three findings:
- **F1 (Moshrefi):** parlay overpricing grows with leg count, and leg calibration departs as expiry nears, step-like in the last 10 minutes.
- **F2 (Le):** calibration slope depends on horizon. It is near 1 at short horizons and about 1.74 beyond a month, and about half the raw slope variation is noise.
- **F3 (Kaggle):** use grouped CV, isotonic or clipped calibration, and probability clipping.

Earlier passes on these findings:
- CLA-780 tested them on **decision-time pregame mids** and closed the calibrator family (offsets, slopes and clips all lose to the mid).
- CLA-796 tested leg count on outcomes and found it is a price effect only.
- This topic's passes 1 and 2 (CLA-641, CLA-763) used other "Findings" lists and built the in-play, steam, news and start-source gates.

**This pass takes F1–F3 onto the two timing axes that no earlier brief measured:** time-to-start before the game (horizon) and elapsed game time after it.

Headline results:

1. **Waiting does not make the Kalshi mid more accurate. Placement timing is free.** I built a horizon panel of 32,356 settled tracker legs (NBA props, NHL points, NCAAB lines; Dec 3–26), with the last quote at 18 h, 9 h, 4.5 h, 2 h, 60, 30 and 10 minutes before the start.
   - Fresh, tight mids are calibrated at every horizon. Every group sits within ±1.6 pp of its mid; the largest |t| is 2.0 (A1).
   - On the *same legs*, the 9 h, 4.5 h or 2 h mid scores the same Brier as the T−30 mid. Per-date paired differences are ≤ 5×10⁻⁴, with |t| ≤ 1.3 on 13–18 dates (B4).
   - Le's long-horizon slope inflation does not appear within a day. Slopes run 0.81–1.24 with no trend in horizon.
   - **Rule: choose the selection time for news readiness and quote width, not for "closer is sharper".** This supports the standing order to place pregame tickets early, after injury checks.
2. **Kalshi pre-game drift is not a signal.** Between T−4.5 h and T−30, only 2.1% of prop legs and 1.5% of NCAAB legs moved 3c or more (B2).
   - Movers hit at about their *earlier* mid. Legs that moved against us went 38 of 43 at a 0.884 early mid and a 0.839 late mid.
   - Legs selected at 90c+ that later fell below 90c (2–15% of selections, depending on group and horizon) hit at their early mid when pooled. By horizon, the pooled residual was −0.4, −5.6, +2.0 and +1.6 pp at 60, 120, 270 and 540 minutes (B1).
   - **Rule: never boost or demote a leg on Kalshi drift. Re-price on the submit mid.** Book steam from The Odds API still passes through to the current mid (CLA-113/769), so the same rule covers it.
3. **The in-play loss sits at the start of the game, the opposite of F1's near-expiry step.** Unique in-play legs on placed tickets (NBA, NFL, NHL), Dec 1–26, run −4.3 pp overall (599 legs, 47 games). By elapsed share of game time (C1, C3):

   | Elapsed share | Legs | Games | Hit − ask | Note |
   |---|---:|---:|---:|---|
   | < 25% | 256 | 15 | **−8.4 pp** (SE 2.3) | Negative on **6 of 6** dates |
   | 25–75% | 287 | | −1.4 / −0.5 pp | |
   | ≥ 90% | 21 | | +10 pp | 21 of 21 hit |
   | < 25%, Dec 17+ only | 246 | 13 | −7.8 pp (SE 2.3) | |
   | ≥ 25%, Dec 17+ only | 255 | 23 | −1.4 pp | |

   - Early-game `*PROT` legs ran −12.1 pp (90 legs, 9 games).
   - **G-LIVE-EARLY:** if Blaine ever reopens an in-play exception path, the first 25% of game time stays a hard block. On live tickets G-LIVE-ALL (CLA-763) already blocks all in-play legs, so this changes no live behaviour today.
4. **F3 on the live slice: no calibrator.** I fitted walk-forward, date-grouped in-play offsets (early vs later bucket), which improve Brier from 0.1332 to 0.1314 overall (501 test legs, 7 dates). They win only 3 of 7 dates and lose on the largest one (Dec 23, 244 legs). Clipping at 0.95 does nothing (0.1332). This confirms CLA-763: block in play, and do not price it.
5. **Fill-price timing (F1's markup axis) is null within a day.** Pooled, tickets whose first game starts 4+ h away paid about +0.30 log points more markup at equal posted multiplier (133 pregame fills). That gap is a date effect: on the two days with both early and late fills, the early fills were *not* worse. **Choose timing for accuracy and news, not price.**
6. **Tracker quote age is not an accuracy signal** (B3). At T−30, prop quotes 2–6 h old hit +0.6 pp against their mid (1,488 legs), and quotes 6 h+ old hit −0.3 pp. This replicates CLA-781/801: a stale quote is a re-quote trigger, never a drop.

**No promotion.** I logged 180 cells in 10 families. The only cell with |t| > 3 is early-game in play (t −3.65 pooled, −3.4 after Dec 17). Its 25% cut was chosen after looking at five buckets, it rests on 13–15 game clusters, and it fails Holm under a cluster t with 14 degrees of freedom (p ≈ 0.003 against a bar of 0.00028). It strengthens a veto that is already proposed and adds no new live action.

**In dollars.**
- One early-game in-play leg at the forward −7.8 pp, on an 88.6c ask, multiplies ticket hit probability by 0.809/0.886 = 0.913. That is about **$0.44 lost per $5 of expected payout per such leg**, and two such legs cost about $0.83.
- Selecting at T−9 h instead of T−30 has no measurable cost. The same-leg Brier difference is −5×10⁻⁴ at 9 h and +2×10⁻⁴ at 4.5 h, both inside noise.

---

## 1. Relation to earlier work

| Brief | What it established | What pass 3 adds |
|---|---|---|
| CLA-641 (pass 1) | In-play −4.1 pp; gates G-LIVE-1/2, G-CUSHION, G-NEWS, G-STEAM, G-SYNC | Elapsed-fraction phase split; the loss is early-game, not near expiry |
| CLA-763 (pass 2) | G-LIVE-ALL (LTT certifies no minutes-in threshold), G-REBUY, G-START-SRC, G-PROT-NOSHARP | Shows *where* the in-play loss sits (first 25% of game time); walk-forward phase offsets rejected; pregame horizon panel |
| CLA-780 / 796 | Dec 24 Findings on decision-time mids and on ticket leg count: calibrators lose; leg count is price only | Same findings on the **time axis**: horizon slope and level flat; F1's expiry step is absent pregame and reversed in play; fill markup does not depend on placement lead within a day |
| CLA-781 / 801 / 607 | Stale hold null on props; "quote age free inside final hours"; last quote > 2 h before tip −2 to −3.5 pts | Paired same-leg proof that a fresh mid from 2–9 h out is as accurate as the T−30 mid; tracker age null at T−30 |
| CLA-769 / 805 | Steam-against loss is selection; mid absorbs steam | Kalshi pre-game drift ≥ 3c is rare and not predictive in the tracked universe |
| CLA-778 | Submit quote binds; Dabble start ≥ finalize + 15 min | Timing rule: select early, re-read at submit, re-price on the submit mid |

---

## 2. Data

| Extract | Rows | Source and definition |
|---|---:|---|
| `hz868.jsonl` | 32,356 | `CLA-781_scripts/rows781.jsonl` (220,855 tracker quotes, game dates ≤ Dec 26) joined to `forward_tracker/results.jsonl` (finalized yes/no). Per leg and horizon H: the last quote logged at or before tip − H, its age at the anchor, and the injury label |
| Ticket-legs | 9,761 + Dec 26 | `CLA-641_scripts/tl_lead.jsonl`, `CLA-763_scripts/tl26_lead2.jsonl`: `lead` = (start − ticket time) in minutes, ask `a`, `hit` |
| Fills | 230 | `CLA-641_scripts/fills_rows.jsonl`: `r` = paid price / Π ask, `post` = 1/Π ask; joined to ticket-legs by `mve` = `tk` |

**Definitions.**
- Mid = (ask + bid)/2 with bid > 0. "Tight" means width ≤ 5c. "Fresh" means the tracker quote is ≤ 120 min old at the anchor.
- Residual = y − p. SE is clustered by game key.
- In-play unique leg = `ticker:side`, earliest in-play copy.
- Elapsed fraction = minutes since start ÷ typical wall-clock length (NBA 140, NHL 150, NFL 195).

**Coverage.**
- The tracker has **no in-play quotes**: every `logged_at` precedes the tip.
- It covers NBA props (standard, not `*PROT`), NHL player points (almost no YES floors at 85c+) and NCAAB lines. It has no NFL, NCAAF or MLB.
- CLA-808 showed the `*PROT` mid equals the standard twin's mid (74% within 1c). So the NBA standard YES-floor panel is the proxy for protected star floors.

**No look-ahead.**
- Horizon quotes are stamped before the anchor time, which precedes the start.
- Walk-forward fits use strictly earlier dates.
- The injury label at H is compared with the last pre-tip label, which is also known before the start.

---

## 3. Pregame horizon (F1 expiry step, F2 horizon slope)

### 3.1 Level and slope by horizon (A1; fresh tight quotes, mid 0.85–0.99)

| Group | 18 h | 9 h | 4.5 h | 2 h | 60 m | 30 m | 10 m |
|---|---|---|---|---|---|---|---|
| NBA prop NO (ceilings): n, hit − mid | 594, +0.9 | 1,868, +0.4 | 2,586, +1.2 | 2,551, +0.6 | 3,315, +0.6 | 3,730, +0.2 | 3,889, +0.3 |
| NBA prop NO: Brier / slope | .0770 / 0.95 | .0797 / 0.90 | .0734 / 0.95 | .0778 / 0.90 | .0768 / 0.94 | .0797 / 0.95 | .0785 / 0.95 |
| NBA prop YES (floors): n, hit − mid | 222, −1.1 | 833, −0.3 | 1,096, +0.4 | 1,018, −0.3 | 1,277, +0.5 | 1,450, +1.2 | 1,505, +1.4 |
| NBA prop YES: Brier / slope | .1019 / 0.86 | .0951 / 0.81 | .0893 / 0.99 | .0957 / 0.91 | .0892 / 0.96 | .0833 / 0.98 | .0822 / 1.03 |
| NHL prop NO: n, hit − mid | — | 464, +2.2 | 617, +0.6 | 646, +1.4 | 669, +1.6 | 683, +1.5 | 704, +1.2 |
| NHL prop NO: slope | — | 1.24 | 1.14 | 1.21 | 1.23 | 1.23 | 1.19 |
| NCAAB line: n, hit − mid | 475, +0.5 | 2,129, −0.3 | 3,674, +0.1 | 4,463, −0.1 | 4,811, −0.3 | 5,529, −0.3 | 5,748, −0.3 |
| NCAAB line: slope | 1.03 | 0.96 | 1.03 | 1.03 | 0.99 | 0.98 | 0.98 |

Game-clustered SEs run 0.5–1.8 pp. The largest |t| is 2.0 (NBA NO at 4.5 h).

Reading:
- **No F1 step near the start.** The T−10 mid is as calibrated as the T−30 mid in every group.
- **No F2 horizon inflation within a day.** The NBA YES-floor slope dips to 0.81–0.86 at 9–18 h, and its Brier rises from 0.082 to 0.10. That is a different leg set at each horizon (fewer, earlier-listed legs), and the paired test in §3.2 shows it is composition, not the clock.
- NHL NO ceilings have slope > 1 (the mid is under-confident) and run +1.2 to +2.2 pp at every horizon. That is a level effect with |t| ≤ 1.3, the same lead CLA-083/CLA-110 left as shadow.

### 3.2 Same legs, early vs late (B1, B4)

Legs with fresh tight quotes at both H and T−30, selected at mid_H 0.90–0.99:

| Group, H | Legs | Hit | vs mid_H | vs mid_T−30 | Fell below 90c by T−30 | Fallers: hit − mid_H |
|---|---:|---:|---:|---:|---:|---:|
| NBA NO, 9 h | 810 | 0.931 | −0.1 | −0.0 | 57 (7.0%) | +2.1 |
| NBA NO, 4.5 h | 1,159 | 0.940 | +0.7 | +0.7 | 57 (4.9%) | +0.7 |
| NBA NO, 2 h | 1,242 | 0.934 | +0.1 | 0.0 | 55 (4.4%) | −5.0 (SE 4.5) |
| NBA YES, 9 h | 207 | 0.913 | −1.2 | −1.3 | 19 (9.2%) | +9.7 |
| NBA YES, 4.5 h | 298 | 0.903 | −2.2 | −2.1 | 25 (8.4%) | +1.6 |
| NBA YES, 2 h | 325 | 0.889 | −3.6 (SE 1.8) | −3.6 | 21 (6.5%) | −9.4 (SE 7.9) |
| NHL NO, 4.5 h | 183 | 0.945 | +2.5 | +2.7 | 28 (15.3%) | +9.7 |
| NCAAB line, 4.5 h | 1,856 | 0.935 | −0.3 | −0.3 | 86 (4.6%) | +0.4 |
| NCAAB line, 2 h | 2,449 | 0.934 | −0.5 | −0.5 | 80 (3.3%) | −9.0 (SE 4.4) |

Per-date paired Brier difference, Brier(mid_H) − Brier(mid_T−30), with date-clustered t (B4):

| H | Props: dates / legs / mean / t / early worse | NCAAB: dates / legs / mean / t / early worse |
|---|---|---|
| 9 h | 13 / 2,143 / −5×10⁻⁴ / −1.29 / 4 of 13 | 13 / 1,492 / −2×10⁻⁴ / −0.48 / 4 of 13 |
| 4.5 h | 16 / 3,052 / +2×10⁻⁴ / +0.67 / 9 of 16 | 17 / 2,711 / −1×10⁻⁴ / −0.46 / 8 of 17 |
| 2 h | 16 / 3,306 / +1×10⁻⁴ / +0.38 / 8 of 16 | 18 / 3,486 / 0 / −0.04 / 10 of 18 |

Reading:
- **On the same legs, the late mid adds nothing.** A leg's shortfall, such as NBA YES −3.6 pp at 2 h, belongs to the leg set and shows up equally at T−30.
- The pooled faller residual against the early mid is −0.4, −5.6, +2.0 and +1.6 pp at 60, 120, 270 and 540 minutes. That is sign-unstable, so falling below the floor is not a loss signal.
- Injury-label changes after H are rare in the tracker: 14–18 NBA NO legs and 2–4 NBA YES legs per horizon. NHL labels are never written (CLA-781), so this panel cannot test news timing. News stays a hold and re-quote trigger (CLA-114/708).

### 3.3 Kalshi drift T−4.5 h → T−30 (B2)

| Group | Move | Legs | Games | Hit | Early mid | Late mid | hit − early | hit − late |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| Props | ≤ −3c (against) | 43 | 24 | 0.884 | 0.884 | 0.839 | 0.0 | +4.5 |
| Props | flat | 3,000 | 179 | 0.915 | 0.904 | 0.905 | +1.1 | +1.0 |
| Props | ≥ +3c (toward) | 22 | 17 | 0.818 | 0.875 | 0.911 | −5.7 | −9.3 |
| NCAAB | ≤ −3c | 26 | 20 | 0.923 | 0.886 | 0.850 | +3.7 | +7.3 |
| NCAAB | ≥ +3c | 16 | 15 | 0.813 | 0.881 | 0.916 | −6.9 | −10.3 |

Moves partly revert: the late mid scores a worse Brier than the early mid in all four moved cells. The SEs are 5–10 pp, so this is null, not a contrarian signal. **Do not treat Kalshi drift as steam.** CLA-769's placed-leg "steam-against" loss came from selection; it does not show up here in the tracked universe.

### 3.4 Quote age at T−30 (B3)

| Group | ≤ 30 m | 30–120 m | 2–6 h | > 6 h |
|---|---|---|---|---|
| Props: n, hit − mid | 3,443, +0.5 | 2,421, +0.7 | 1,488, +0.6 | 384, −0.3 (SE 1.5) |
| NCAAB: n, hit − mid | 3,542, 0.0 | 1,987, −0.9 | 1,324, +1.2 | 496, +0.6 |

Tracker age measures the tracker's poll gap, not market staleness. It carries no accuracy signal, so it should trigger a re-read, not a drop.

---

## 4. In play by game phase (F1 inverted; F3 calibrators)

### 4.1 Elapsed fraction (C1)

| Elapsed share | Legs | Games | Dates | Ask | Hit | Hit − ask (SE) | Brier |
|---|---:|---:|---:|---:|---:|---:|---:|
| < 0.25 | 256 | 15 | 6 | 0.888 | 0.805 | **−8.4 (2.3)** | 0.1555 |
| 0.25–0.5 | 199 | 12 | 4 | 0.873 | 0.854 | −1.9 (2.2) | 0.1181 |
| 0.5–0.75 | 88 | 18 | 6 | 0.845 | 0.841 | −0.5 (4.3) | 0.1402 |
| 0.75–0.9 | 35 | 8 | 3 | 0.869 | 0.800 | −6.9 (6.9) | 0.1531 |
| ≥ 0.9 | 21 | 11 | 3 | 0.900 | 1.000 | +10.0 | 0.0122 |

By sport, for the < 0.25 cell:

| Sport | Legs | Games | Hit − ask |
|---|---:|---:|---:|
| NBA | 175 | 11 | −5.7 pp |
| NFL | 72 | 3 | −12.5 pp |
| NHL | 9 | 1 | −27.8 pp |

NHL also ran −13.7 pp at 0.75–0.9 (18 legs).

By date, the < 0.25 cell ran −23.5, −1.8, −13.7, −15.4, −4.4 and −2.4 pp on Dec 8, 17, 18, 21, 23 and 26. The ≥ 0.25 cell was negative on 6 of 8 dates, and its forward pool (Dec 17+) is −1.4 pp.

Further cuts (C3):

| Cell | Legs | Games | Hit − ask (SE) |
|---|---:|---:|---:|
| Early, `*PROT` | 90 | 9 | −12.1 (5.9) |
| Early, non-`*PROT` | 166 | 12 | −6.3 (2.3) |
| Early, ask ≥ 90c | 133 | 14 | −7.8 (3.3) |
| First 20 minutes | 205 | 12 | −7.7 (2.2) |
| 20 minutes to 25% of game | 51 | 8 | −10.9 (5.1) |
| Later, `*PROT` | 54 | 4 | +0.7 (1.5) |

Reading:
- Moshrefi's moneyline result is that calibration breaks near expiry. Our placed in-play props and lines are worst right after the start, while game state is thin and the ask has repriced on little information (CLA-763 §4.2: hit flat in the jump).
- Near expiry they hit everything. The ≥ 0.9 cell had only 21 legs, none at 97c+.
- This locates CLA-763's G-LIVE-ALL evidence. The early phase alone carries most of the in-play shortfall: 256 × −8.4 ≈ −21.5 expected hits, out of the −25.8 total on 599 legs.

### 4.2 Walk-forward calibrators (C2)

The calibrators are expanding-window and date-grouped, with 2 burn-in dates. Offsets are Σ(y − a)/(n + 50), clipped to [0.5, 0.995].

| Test date | Legs (early) | Early offset | Later offset | Brier ask | Bucket offset | Pooled offset | min(a, 0.95) |
|---|---:|---:|---:|---:|---:|---:|---:|
| Dec 17 | 16 (4) | −0.039 | −0.007 | 0.0905 | 0.0932 | 0.0993 | 0.0906 |
| Dec 18 | 25 (25) | −0.038 | +0.014 | 0.2084 | 0.1995 | 0.2077 | 0.2069 |
| Dec 21 | 60 (60) | −0.066 | +0.014 | 0.2223 | 0.2065 | 0.2165 | 0.2224 |
| Dec 22 | 52 (0) | −0.101 | +0.014 | 0.1130 | 0.1140 | 0.1125 | 0.1131 |
| Dec 23 | 244 (128) | −0.101 | +0.002 | 0.1232 | 0.1239 | 0.1220 | 0.1231 |
| Dec 25 | 18 (0) | −0.075 | −0.009 | 0.1452 | 0.1444 | 0.1428 | 0.1452 |
| Dec 26 | 86 (29) | −0.075 | −0.011 | 0.0949 | 0.0955 | 0.0953 | 0.0957 |
| **Pooled** | 501 | | | **0.1332** | 0.1314 | 0.1321 | 0.1332 |

The bucket offset wins 3 of 7 dates. It loses on Dec 23, the largest date, where the early legs ran −4.4 pp against a fitted −10.1. The level is real but its size is unstable, as with CLA-763's base rate (0.78–0.86). **Verdict: block, do not calibrate.**

---

## 5. Combo multiplier efficiency vs placement lead (F1 markup axis, D1)

The sample is 133 all-pregame fills with ≥ 80% of legs timed. The residual is ln(paid / Π ask) − 0.2834·ln(posted), using CLA-641's day-fixed-effect slope.

| Time to first start | Fills | Days | Mean legs | Median posted | Mean ln r |
|---|---:|---:|---:|---:|---:|
| < 60 min | 75 | 8 | 41.6 | 326× | 0.558 |
| 60–240 min | 29 | 6 | 31.6 | 145× | 0.371 |
| 240+ min | 29 | 4 | 40.8 | 225× | 0.713 |

After the posted-multiplier adjustment, the 240+ bucket sits about 0.30 log points above the other two pooled. Within the days that have more than one bucket, the gap does not hold:

| Day | < 60 min | 60–240 min | 240+ min |
|---|---:|---:|---:|
| Dec 3 | −0.66 | −1.02 | −0.93 |
| Dec 8 | −1.21 | −1.32 | — |
| Dec 17 | −1.32 | −0.90 | — |
| Dec 21 | −0.24 | −1.17 | −0.81 |

The pooled gap comes from Dec 11, which had 18 fills, all in the 240+ bucket. **Null: placement lead does not move the RFQ markup within a day.** The 29 fills that included in-play legs carried ln r 1.20 at ln posted 6.51, which is CLA-641/777's in-play tax.

---

## 6. Integration spec (deltas to CLA-641 §4 and CLA-763 §6)

### 6.1 Timeline

| Window (PT, relative to each game's trusted start) | Action |
|---|---|
| T−18 h → T−10 m | **Selection window.** Choosing early carries no calibration penalty (§3). Pick the time by news readiness and width: NBA injury-report updates; NHL goalie confirmation around 2:30 PM PT; NFL inactives 90 min before kickoff; MLB lineups. Selection uses the mid, and `*PROT` YES needs 96c+ |
| Selection → submit | Record `mid_select`, the injury label and width. No boost or demote on drift (§3.3) |
| Submit | **T-REQUOTE.** Re-read every leg's Kalshi quote at submit; the submit quote binds (CLA-778). Re-quote on any of: no submit quote, width > 5c, or an injury label different from selection. Re-price the ticket on the submit mids (joint p = Π mid, CLA-796). A `*PROT` leg that drops below 96c at submit is swapped for a different player's 96c+ floor, never a tighter rung |
| Odds API sharp input | Game-line `sharp_p` (≤ 30 min cache age) feeds CLA-641's G-STEAM on boosters only. Book steam passes to the mid (CLA-113), so the leg probability stays the current Kalshi mid. `*PROT` floors stay `NO_SHARP` (CLA-763) until a T−90/T−15 prop fetch is funded |
| T → final | G-LIVE-ALL (CLA-763) on live tickets and Dabble. Shadow records the elapsed fraction; **G-LIVE-EARLY** (< 25%) is a hard block in any future exception path |

### 6.2 Features

| Feature | Definition |
|---|---|
| `minutes_to_start` | (trusted start − t)/60, where the trusted start is CLA-763's `start_src_ok` start |
| `horizon_bucket` | ≤ 10, 30, 60, 120, 270, 540, 1080 min, > 1080, `IN_PLAY`, `UNKNOWN` |
| `elapsed_frac` | (t − start)/60 ÷ {NBA 140, NHL 150, NFL 195, NCAAF 210, MLB 170, NCAAB 125} |
| `mid_select`, `mid_submit` | Kalshi (ask + bid)/2, bid > 0, at selection and at submit |
| `drift_select_to_submit` | `mid_submit − mid_select`; flag `DRIFT_3C` at ≥ 3c (telemetry) |
| `news_since_select` | Injury label at submit ≠ label at selection |
| `width_submit` | ask − bid at submit |

### 6.3 Gate order (after CLA-763 `pass2_pregate`)

| ID | Condition | Action |
|---|---|---|
| T-PHASE / G-LIVE-EARLY | `IN_PLAY` and `elapsed_frac < 0.25` | BLOCK, including in any exception path (live tickets are already blocked by G-LIVE-ALL) |
| T-START | `UNKNOWN` start | BLOCK (same as G-START-SRC) |
| T-REQUOTE | no `mid_submit`, `width_submit > 0.05`, or `news_since_select` | REQUOTE, then re-run all upstream gates on the new quote |
| T-DRIFT | \|drift\| ≥ 3c | Telemetry only; p_leg = `mid_submit` |
| T-HORIZON | any | Telemetry only; no horizon calibrator |

Prototype: `CLA-868_scripts/cla868_timing_shadow.py` (`timing_annotate`, `ticket_timing_summary`, and 6 tests, all unexecuted). It returns `PASS`, `REQUOTE`, `BLOCK` or `SHADOW_ONLY` with flags, never touches orders, and assumes upstream gates have already enforced the 96c `*PROT` floor and the NCAAB exclusion.

### 6.4 Shadow-output schema (`cla868.timing_shadow.v1`, one row per leg per ticket/slip)

| Field | Type | Meaning |
|---|---|---|
| `gate_version` | str | `"cla868-p3"` |
| `slate_date`, `ticket_label`, `lane` | str | Lane is `kalshi` or `dabble` |
| `leg` | str | `ticker:side` |
| `sport`, `is_prot`, `cls` | str/bool/str | `cls` is `prot_yes_floor`, `no_ceiling`, `tail_total_no`, `spread`, `ml` and so on |
| `select_ts`, `submit_ts`, `start_ts`, `start_source` | ISO/str | Timing inputs |
| `minutes_to_start`, `horizon_bucket`, `elapsed_frac` | float/str/float | §6.2 |
| `mid_select`, `mid_submit`, `width_submit`, `drift_select_to_submit` | float | §6.2 |
| `injury_select`, `injury_submit`, `news_since_select` | str/str/bool | §6.2 |
| `action`, `flags` | str/list | Layer output |
| `p_leg` | float | `mid_submit` (else `mid_select`) |
| Ticket row: `n_block`, `n_requote`, `n_live_early`, `n_drift3c`, `joint_p_mid`, `min_minutes_to_start` | int/float | `ticket_timing_summary` |
| Post-mortem: `y`, `miss_cause` | int/str | `miss_cause` is one of `in_play_early`, `in_play_later`, `requote_skipped`, `news`, `drift`, `none`; filled after unseal only |

### 6.5 Effect on each lane

- **Protected star floors.**
  - Use the 96c `*PROT` mid floor. Select whenever the injury picture is set: the standard-twin panel shows no gain from waiting (NBA YES at 4.5 h vs T−30, paired Brier +2×10⁻⁴).
  - Re-read at submit. Up to 9% of 90c+ YES floors cross 90c within 9 h, and CLA-801 found `*PROT` at 96c fails 18% of re-reads within 20 min, so the submit re-read is the binding check.
  - Early-game in-play `*PROT` ran −12.1 pp. Never add a `*PROT` leg after tip.
- **Right-tail breakouts.** These sit at 30–70c, outside this panel. G-LIVE-ALL and G-LIVE-EARLY apply. There is no evidence for a horizon edge, so they are selected on the same timeline.
- **Independent extreme tail-total and spread boosters.** These are the only legs with fresh Odds API inputs, so G-STEAM runs on them at submit. NCAAB lines (the research proxy for game lines) are calibrated at every horizon and Kalshi drift is uninformative. Boosters can therefore be locked early, subject only to the submit re-read and to the NHL goalie confirmation before NHL tail-total NO legs.
- **Dabble 16.**
  - Finalizing early has no accuracy cost (§3.2). At 16 legs and a 0.91 mean mid, P(all 16) ≈ 0.221 whether the mids come from T−9 h or T−30.
  - Keep the NHL goalie wait (a news gate, not calibration) and CLA-778's start ≥ finalize + 15 min.
  - Never fill a slot with an in-play leg. One early-game leg at −7.8 pp cuts P(all 16) from 0.221 to about 0.202.
  - A blocked leg is replaced by the next pregame leg from a different player, so the slip stays at 16.
- **Combo multiplier efficiency.** Within a day, placement lead does not change the fill markup (§5). Waves can be scheduled for news and accuracy alone. In-play legs carry the in-play RFQ tax (ln r 1.20 vs about 0.56 pregame at higher posted), which G-LIVE-ALL removes.
- **Pre-bet and post-mortem audit.**
  - The pre-bet snapshot adds `mid_select`, `mid_submit`, drift, `news_since_select` and `elapsed_frac`.
  - Post-mortems report unique-leg rates (CLA-763 §4.3) and attribute misses using `miss_cause`.
  - A miss on a leg that drifted ≥ 3c is **not** attributed to the drift unless the forward shadow later shows drifted legs underperforming their submit mid.

---

## 7. Promotion criteria

1. **G-LIVE-EARLY** (inside G-LIVE-ALL). It needs ≥ 150 unique early-phase shadow legs on ≥ 8 slates after unseal, with ≥ 20 game clusters. Unique-leg hit − ask must be ≤ −3 pp with a game-clustered forward t ≤ −3.0, and the 0.25 cut must be re-chosen by LTT on pre-test data only. The rule only matters if Blaine reopens an in-play exception path.
2. **"Select early" timing default.** It needs 10 forward slates of shadow `mid_select`/`mid_submit` pairs, including `*PROT` legs, which the tracker lacks today. The mean per-date paired Brier difference must stay within ±0.001 with |t| < 2, and selection-to-submit fallers must not underperform `mid_submit` (t > −2). This confirms an existing standing order rather than adding a new one.
3. **T-REQUOTE.** This is a structural guard. Promote after 5 slates with zero tickets submitted on a stale, wide or news-changed leg.
4. **No horizon or in-play calibrator.** The family is closed: CLA-780 on decision mids, CLA-763 and this brief on the live slice. Do not refit unless a new forward source (for example the funded `*PROT` prop fetch) appears.
5. **Multiple testing and paper first.** Add these 180 cells (10 families, `CLA-868_scripts/multiple_testing_ledger.jsonl`) to the shared ledger and run Holm across all live/sharp briefs. Paper-test on single contracts before any multi-leg use. Nothing moves to live tickets or Dabble without Blaine's yes.

---

## 8. Multiple-testing ledger (summary)

| Family | Cells | Strongest cell | Result |
|---|---:|---|---|
| A1 horizon level | 28 | NBA NO 4.5 h +1.2 (t 2.0) | null |
| A1 horizon slope | 25 | NBA YES 9 h 0.81 | composition (B4 null) |
| B1 early selection | 64 | NCAAB fallers 2 h −9.0 (t −2.05) | null; sign-unstable across H |
| B2 Kalshi drift | 6 | NCAAB toward −10.3 vs late (t −1.1) | null |
| B3 quote age | 8 | NCAAB 2–6 h +1.2 (t 2.0) | null |
| B4 paired Brier by date | 6 | props 9 h t −1.29 | null |
| C1 in-play elapsed | 27 | < 0.25: −8.4 (t −3.65) | post hoc bucket; fails cluster-t Holm |
| C2 WF in-play offsets | 3 | bucket 0.1314 vs 0.1332 | rejected (3 of 7 dates) |
| C3 early forward cells | 8 | Dec 17+ < 0.25: −7.8 (t −3.4, 13 games) | not a clean forward test |
| D1 fill ratio vs lead | 5 | 240+ pooled +0.30 | date effect; within-day null |

Holm across 180 cells needs p < 0.00028. Under a normal approximation the early-in-play cell gives p ≈ 0.00026, a borderline pass. With 15 game clusters (t on 14 degrees of freedom, p ≈ 0.003) it fails. **Nothing is promoted.**

---

## 9. Limitations

- **Tracker coverage.** NBA standard props, NHL points and NCAAB lines only; no `*PROT`, NFL, NCAAF or MLB, and no in-play quotes. The star-floor conclusion rests on the twin-mid identity (CLA-808).
- **Fresh-quote filter.** Requiring age ≤ 120 at both H and T−30 drops legs the tracker polled rarely. B3 shows those legs are calibrated too, but the paired result is conditional on the filter.
- **Scratches.** Legs on players ruled out late may be voided rather than finalized, which would drop them from the panel. The tracker's injury labels are too sparse to measure that cost (14–18 label changes per horizon), so the news hold and the submit re-read remain the protection.
- **In-play sample.** 599 unique legs on 47 games. The early cell rests on 15 games, and 72 of its legs come from 3 NFL games. The elapsed fraction uses typical durations, not the game clock.
- **No Odds API history.** The only approved odds history is a SQLite file, and this brief forbids opening any SQLite database. Book-steam timing is therefore carried from CLA-113/594/769, not re-tested.
- **Fill sample.** 133 pregame fills on 12 days; the within-day comparison rests on 4 days.
- **Holdout.** Nothing from Dec 27 or later is graded. Every forward criterion above waits for Blaine to unseal.

---

## 10. Reproduction

Every program is in `CLA-868_scripts/README.md` (X1, A1, B1–B4, C1–C3, D1) with goldens. Run them inline with `jq` from the repo root using absolute paths. The full pass takes under 3 minutes on the box, so no offload is needed.

Related briefs: CLA-641, CLA-763 (passes 1–2); CLA-780, CLA-796 (Dec 24 Findings, pregame); CLA-781, CLA-801, CLA-607 (quote age); CLA-769, CLA-805, CLA-113 (steam); CLA-778 (submit binds; Dabble timing); CLA-808 (`*PROT` twin mid); CLA-114, CLA-708 (news latency).
