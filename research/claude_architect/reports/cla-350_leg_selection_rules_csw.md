# CLA-350 — Leg-Selection Rules: CSW % (catalog item MLB-01)

**Worker:** Claude Architect, Worker 6 · **Written:** December 27, 2026, about 6:15–7:00 PM PT · **Status:** research and shadow specification only. Nothing here changes a live ticket, a Dabble slip or production code.

**Evidence labels.** [M] measured in this session from files on disk. [R] reused from an earlier report, not re-run. [C] cited rule or standing order. [P] my proposal, untested.

**What ran.** Every number marked [M] came from single-line `jq` programs (Python and DuckDB are refused in this runner). The Python port beside this report was never executed.

---

## 1. What to do

CSW % (called strikes plus whiffs per pitch) does not pick winning strikeout legs once the Kalshi price is known. Tested against 26,098 real 2026 strikeout quotes, no CSW-family feature moves the hit rate of any leg class away from the pre-game mid. The rules below therefore use price and structure to select legs, and use CSW only as a tag for the post-mortem.

MLB is out of season until late March 2027, and the repo knows no MLB Protected strikeout series, so every rule here is a shadow rule for the 2027 season.

### 1.1 Rules

| # | Rule | Basis |
|---|---|---|
| R0 | **Venue gate.** A pitcher strikeout YES leg goes on a live Kalshi ticket only from a `*PROT` series whose rules text says "designated as protected". None is known today: the placer lists only `KXMLBGAME`, `KXMLBSPREAD`, `KXMLBTOTAL` and `KXMLBTEAMTOTAL`, and the December series table has no MLB row. Until one is listed, every strikeout leg is `live_ok = false` | [C] standing order, [M] code check |
| R1 | **Booked probability is the pre-game mid.** CSW, swinging-strike rate, strikeout rate and expected strikeouts never raise or lower it | [M] §4.1, §4.2 |
| R2 | **Inclusion (shadow).** A YES strikeout floor is eligible when (a) mid ≥ the requested probability floor (default 0.90), (b) quote width ≤ 3c, (c) the pitcher has an as-of reading (two or more earlier appearances of 50+ pitches) | [M] §4.3, §4.7 |
| R3 | **One rung per pitcher: the lowest listed rung that passes R2.** No rung cap. A cap at 3+ strikeouts was tested and dropped | [M] §4.3 |
| R4 | **If a pitcher is at an exposure cap, switch pitcher.** Never move to a tighter rung. Median supply is 7 eligible pitchers per slate | [C], [M] §4.7 |
| R5 | **CSW and swinging-strike tier are tags only.** They never promote a leg, never veto one, and never break a tie toward the high tier | [M] §4.2, §4.7 |
| R6 | **No NO strikeout ceilings.** NO legs at a NO ask of 85c+ hit 1.6 points under that ask, and no CSW tier rescues them | [C], [M] §4.1 |
| R7 | **No right-tail strikeout YES legs on tickets.** They are not Protected floors, and CSW does not find breakouts | [C], [M] §4.2 |
| R8 | **Same-game dependence.** Block a strikeout floor with a YES Over game total of the same game. A strikeout floor with the pitcher's own moneyline or spread, a NO Over tail total, or a low opposing team total of the same game counts as one exposure unit and is not an independent booster. Boosters come from other games | [M] §4.6 |
| R9 | **Opposing starters are independent.** Both strikeout floors of one game may sit on a ticket; the game still counts once against the dollar cap | [M] §4.6 |
| R10 | **Ticket budget.** Strikeout floors per ticket: at most 2 on 100x, 3 on 250x and 500x, 4 on 1000x. The sibling brief CLA-351 proposes 2 on every ladder; start the shadow lint at 2 (§5.4) | [P] |
| R11 | **Wave caps.** One pitcher on at most 25% of a wave's dollars; one game on at most 25%. On a wave of 8 tickets at $2.50 ($20), that is $5, two tickets | [P] |
| R12 | **September watch.** Tag strikeout floors from September 1 onward `SEPT_WATCH`; no veto yet | [M] §4.5 |
| R13 | **Dabble.** Slips stay exactly 16 legs and Blaine places them. A strikeout "more than" leg enters only when the Kalshi mid for the same rung is ≥ 0.90 and R2(c) holds; at most 8 strikeout legs per slip (start at 2, §5.4), one per pitcher, no CSW ordering | [C], [P], [M] §4.7 |
| R14 | **Audit.** Pre-bet lint codes in §8; post-mortem tags `SHORT_OUTING`, `CSW_COLLAPSE`, `ORDINARY_MISS` | [M] §4.8 |

### 1.2 Findings that matter

1. **YES strikeout floors settle at the mid.** 3,566 real legs at a YES ask of 85c+ hit 89.15% against a mean mid of 89.19c and a mean ask of 90.29c. The cost of a floor is the half-spread, about 1.1 points per leg. [M]
2. **CSW does not sort them.** Floors by swinging-strike third: low −0.2, middle +0.9, high −0.4 points against the mid. All 35 fitted slopes of CSW-family features on the mid have |z| ≤ 1.5. A monthly walk-forward tilt on swinging-strike rate made the Brier score worse (z +2.0). [M]
3. **Inside the eligible set the order is the reverse of the naive one.** Among the 1,182 picks of the rule stage, low-swinging-strike starters hit 95.5% (267 legs, +3.7 points against the mid, z 3.0, positive in both half-seasons) and high-swinging-strike starters 90.7% (495 legs, −1.5). I examined about 210 cells in this brief, so this is a lead for 2027, not a rule. It is enough to forbid a tie-break toward high CSW. [M]
4. **The rule stage is calibrated.** Picks hit 92.55% against a 92.04c mid and a 92.91c ask; Brier 0.0690 on the mid. Top-8 picks per slate all hit on 53.9% of 76 slates against a product of mids of 53.7%. [M]
5. **Pitchers are independent of each other; a pitcher is not independent of the game.** Opposing starters' floor residuals correlate 0.02 (SE 0.03). A missed floor goes with a lost game (own team wins 36.7% after a miss against 51.9% after a hit) and a high score (NO Over 12.5 hits 67.6% against 80.9%). [M]
6. **Missed floors are mostly short outings and same-day stuff collapses.** Of 323 missed floors, 18.9% were short outings and another 51.7% had same-start CSW 4+ points under the as-of rate. A short outing misses 43.6% of the time. Neither can be seen before the game. [M]

### 1.3 What the data does not support

- A CSW or swinging-strike inclusion threshold for floors. [M]
- A short-leash veto: floors on starters expected to face under 21.1 batters hit 92.2% (668 legs), above their ask. [M]
- A rung cap: lowest-listed rungs of 4+ strikeouts at a mid of 90c+ hit 92.7% (233 legs) against a 92.0c mid. [M]
- Quote width as an accuracy signal: width 1c −0.4, 2c +1.1, 3c −2.0, 4c+ +1.2 points against the mid. Width is a cost rule only. [M]
- An outcome table as a second key: floors that pass the expected-strikeout table hit −0.3 against the mid, floors that fail it +0.3. [M]
- A Poisson floor probability: it overstates the floor by 1.5 to 6.1 points in all twelve season-period cells. [M]

---

## 2. Scope, data and method

**Scope.** MLB only; CSW is a pitching statistic. The other five core sports have no CSW analogue in this brief. No soccer, tennis or UFC.

**Sources** (all under `research/claude_architect/reports/`):

| File | Content | Rows |
|---|---|---|
| `CLA-255_scripts/asof.jsonl` | One row per start, 2023–2026, with strictly prior CSW, called-strike, swinging-strike, whiff-per-swing and strikeout rates, expected batters faced, and realized strikeouts, batters and same-start CSW | 17,839 |
| `CLA-256_scripts/k_legs_2026.jsonl` | Real 2026 Kalshi strikeout quotes: date, game, pitcher, rung, result, pre-game YES bid, ask and mid | 28,034 |
| `CLA-063_scripts/games_pp.jsonl` | Stats API schedule rows 2023–2025 with probable pitchers and final scores | 7,303 |

**Join.** Quotes joined to as-of rows on game and pitcher: 26,098 of 28,034 legs matched (4,075 of 4,423 starts). The 1,936 unmatched legs belong to pitchers with fewer than two earlier 50+ pitch appearances (call-ups, returns, openers); they are kept and labelled `asof_ok = false`. Saved as `CLA-350_scripts/legs350.jsonl`. [M]

**As-of discipline.** Features come from starts strictly before the game date. Tier cut-offs for the 2026 quotes are frozen on 2023–2025 starts. For outcome tables on 2024–2026, cut-offs come from all earlier seasons.

**Chronological tests.** (i) Frozen 2023–2025 cut-offs scored on 2026 quotes. (ii) Five monthly folds inside 2026: fit on all earlier dates, score the next month. (iii) Outcome tables shown for 2023 beside 2024–2026. (iv) Half-season splits of every positive cell.

**Errors.** Standard errors are clustered by slate date; slope fits also by pitcher. z is the mean over its clustered SE.

**Multiple testing.** About 210 cells and fits were examined (§10). No correction is applied to the printed z values; read them against that count.

**Holdout.** Results for games from December 27, 2026 onward were not opened. MLB has no games in that window. The untouched holdout for every rule here is the 2027 season.

---

## 3. Feature definitions

All rates are as-of: starts strictly before the slate date. Definitions and shrinkage follow CLA-255 §3.2 [R].

| Name | Definition |
|---|---|
| `csw_s` | (called strikes + whiffs) / pitches, season to date, shrunk to the previous season's league mean. The stored whiff count includes foul tips and missed bunts, so this is the foul-tip-inclusive CSW |
| `sw_s` | whiffs / pitches (swinging-strike rate) |
| `cs_s` | called strikes / pitches |
| `whiff_s` | whiffs / swings |
| `k_s` | strikeouts / batters faced |
| `bf_exp` | expected batters faced (recent starts) |
| `lam` | `k_s × bf_exp`, expected strikeouts |
| `csw_trend` | last five starts minus season to date |

**Tiers** (cut-offs frozen on 13,272 starts of 2023–2025) [M]:

| Feature | Low below | High at or above | 2023–2025 mean |
|---|---|---|---|
| `sw_s` | 0.1079 | 0.1256 | 0.1178 |
| `csw_s` | 0.2737 | 0.2900 | 0.2821 |
| `cs_s` | 0.1567 | 0.1702 | 0.1638 |

The league level is stable: mean `csw_s` 0.2830, 0.2825, 0.2808, 0.2807 for 2023 to 2026.

**Leg classes** (from the pre-game quote):

| Class | Rule |
|---|---|
| `YES_FLOOR` | YES ask ≥ 0.85 |
| `YES_TAIL_NO_CEILING` | YES bid ≤ 0.15 (the NO side asks 85c+) |
| `MID_LADDER` | everything else |

**Width** is `round((ask − bid) × 100)` in whole cents. Comparing float widths against 0.03 misfiles exact 3c quotes; my first pass did that and its width cells are withdrawn (§10).

**Booked probability** is the mid, `(bid + ask) / 2`.

---

## 4. Results

### 4.1 Class calibration on real 2026 quotes [M]

Legs with an as-of row. "NO − NO ask" is the NO side's hit rate minus `1 − YES bid`.

| Class | Legs | Mean mid | YES hit | YES hit − mid (z) | YES hit − ask (z) | NO hit − NO ask (z) |
|---|---|---|---|---|---|---|
| YES floor, ask 85c+ | 3,359 | 0.8922 | 0.8931 | +0.09 (0.2) | −1.01 (−1.7) | not a NO leg |
| NO ceiling zone, bid ≤ 15c | 7,151 | 0.0877 | 0.0944 | +0.67 (1.6) | −0.28 (−0.7) | **−1.63 (−3.9)** |
| Mid ladder | 15,588 | 0.4800 | 0.4826 | +0.26 (0.4) | −0.54 (−0.9) | −1.06 (−1.8) |
| Rungs 8+ (overlaps the ceiling zone) | 7,449 | 0.1305 | 0.1396 | +0.91 (1.7) | −0.01 (0.0) | −1.83 (−3.3) |

With the 207 unmatched floor legs added: 3,566 floors, hit 89.15%, mid 89.19c, ask 90.29c, −1.14 against the ask (z −2.0).

Reading: the mid is the probability. YES floors cost the half-spread. NO ceilings lose more than the half-spread because the YES side runs slightly over the mid at high rungs. This agrees with CLA-259 and CLA-307 on the same quotes [R].

### 4.2 CSW-family features against the mid [M]

**Hit rate minus mid, in points, by frozen tier (legs; z).**

| Class | SwStr low | SwStr middle | SwStr high | CSW low | CSW middle | CSW high |
|---|---|---|---|---|---|---|
| YES floor | −0.20 (865; −0.2) | +0.88 (1,142; 0.9) | −0.39 (1,352; −0.4) | +1.38 (1,025; 1.3) | −0.97 (1,145; −1.0) | 0.00 (1,189; 0.0) |
| Ceiling zone (YES side) | +1.14 (2,069; 1.5) | +0.18 (2,469; 0.2) | +0.77 (2,613; 1.1) | +1.10 (2,440; 1.6) | −0.36 (2,357; −0.5) | +1.27 (2,354; 1.7) |
| Mid ladder | +1.51 (4,448; 1.4) | −0.21 (5,391; −0.2) | −0.28 (5,749; −0.3) | +1.85 (5,323; 2.0) | −0.82 (5,179; −0.8) | −0.31 (5,086; −0.3) |
| Rungs 8+ | +2.05 (1,114; 1.8) | +0.23 (2,304; 0.3) | +0.99 (4,031; 1.2) | +1.16 (1,386; 1.3) | +0.37 (2,461; 0.4) | +1.19 (3,602; 1.4) |

No row is monotone in the tier. Called-strike thirds on floors: −0.38, +1.32, −0.63.

NO ceilings by swinging-strike third, NO hit minus NO ask: low −2.09 (z −2.7), middle −1.12 (z −1.5), high −1.73 (z −2.5). Every tier loses.

**One-parameter slope on the mid.** Model: log-odds = log-odds(mid) + b × z(feature), z scaled by the 2023–2025 mean and the 20th–80th percentile spread. Newton fit; z by date cluster / by pitcher cluster.

| Zone | Legs | SwStr | CSW | Called | Whiff/swing | K rate |
|---|---|---|---|---|---|---|
| All | 26,098 | −0.018 (−0.7/−0.7) | −0.031 (−1.2/−1.1) | −0.016 (−0.6/−0.6) | −0.032 (−1.2/−1.1) | −0.020 (−0.8/−0.7) |
| YES floor 85c+ | 3,359 | −0.043 (−0.7/−0.8) | −0.047 (−0.8/−0.9) | +0.002 (0.0/0.0) | −0.057 (−0.9/−1.0) | −0.044 (−0.7/−0.7) |
| Ceiling zone | 7,151 | −0.004 (−0.1/−0.1) | +0.025 (0.5/0.4) | +0.043 (0.8/0.7) | −0.004 (−0.1/−0.1) | +0.009 (0.2/0.2) |
| Mid ladder | 15,588 | −0.018 (−0.7/−0.7) | −0.039 (−1.5/−1.5) | −0.029 (−1.0/−1.0) | −0.034 (−1.2/−1.2) | −0.023 (−0.8/−0.8) |
| Rungs 8+ | 7,449 | +0.010 (0.2/0.3) | +0.024 (0.6/0.6) | +0.029 (0.6/0.6) | +0.015 (0.3/0.4) | +0.010 (0.2/0.3) |
| To June 30 | 12,861 | −0.003 (−0.1) | −0.004 (−0.1) | 0.000 (0.0) | −0.018 (−0.5) | −0.015 (−0.4) |
| From July 1 | 13,237 | −0.033 (−0.8) | −0.058 (−1.4) | −0.033 (−0.8) | −0.046 (−1.1) | −0.025 (−0.6) |

Thirty-five slopes, largest |z| 1.5. Most are negative: if anything the market slightly over-weights these features.

**Monthly walk-forward tilt** (fit on all earlier 2026 dates, score the next month; 5 folds, 22,335 test legs). Brier change against the mid, ×10⁻⁴:

| Feature | All legs | 85c+ zone, both sides (9,063) | YES floors (3,027) | Fitted slope by fold |
|---|---|---|---|---|
| SwStr | +1.09 (SE 0.55, z +2.0, worse) | −0.03 (z −0.1) | +0.04 (z 0.1) | −0.060, +0.012, −0.003, +0.008, −0.014 |
| CSW | −0.17 (SE 0.27, z −0.6) | −0.05 (z −0.4) | −0.19 (z −0.8) | −0.013, +0.005, −0.004, −0.014, −0.026 |

This is the test CLA-255 left open (swinging-strike rate against real quotes). It is null. CLA-255's outcome result stands: swinging strikes add a little to a strikeout-rate baseline (log loss −0.00072 per leg, z −2.9 [R]). The Kalshi mid already contains it.

### 4.3 Floor cells: what does and does not sort real floors [M]

All 3,566 YES floors at ask 85c+ unless a cell needs the as-of row.

| Cell | Legs | Ask | Mid | Hit | Hit − ask (z) | Hit − mid (z) |
|---|---|---|---|---|---|---|
| Mid ≥ 90c | 1,627 | 93.3 | 92.1 | 92.9 | −0.4 (−0.7) | +0.8 (1.3) |
| Mid under 90c | 1,939 | 87.8 | 86.8 | 86.0 | −1.8 (−2.1) | −0.7 (−0.9) |
| Mid ≥ 90c, rung ≤ 3 | 1,394 | 93.3 | 92.1 | 92.9 | −0.4 (−0.6) | +0.8 (1.2) |
| Mid ≥ 90c, rung 4+ | 233 | 93.1 | 92.0 | 92.7 | −0.4 (−0.2) | +0.7 (0.4) |
| Mid under 90c, rung 4+ | 573 | 87.3 | 86.2 | 84.5 | −2.8 (−1.8) | −1.8 (−1.1) |
| Width 1c | 1,520 | 89.5 | 89.0 | 88.6 | −0.9 (−1.0) | −0.4 (−0.4) |
| Width 2c | 725 | 90.2 | 89.2 | 90.3 | +0.1 (0.1) | +1.1 (1.0) |
| Width 3c | 635 | 90.9 | 89.4 | 87.4 | −3.5 (−2.4) | −2.0 (−1.4) |
| Width 4c+ | 686 | 91.6 | 89.4 | 90.7 | −0.9 (−0.8) | +1.2 (1.1) |
| As-of row present | 3,359 | 90.3 | 89.2 | 89.3 | −1.0 (−1.7) | +0.1 (0.2) |
| No as-of row | 207 | 89.8 | 88.7 | 86.5 | −3.3 (−1.4) | −2.3 (−1.0) |
| `bf_exp` under 19.9 | 278 | 90.3 | 89.1 | 91.7 | +1.5 (0.8) | +2.6 (1.3) |
| `bf_exp` 19.9–21.1 | 390 | 90.5 | 89.4 | 92.6 | +2.0 (1.4) | +3.1 (2.2) |
| `bf_exp` 21.1–22.6 | 1,037 | 90.3 | 89.2 | 87.9 | −2.5 (−2.4) | −1.4 (−1.3) |
| `bf_exp` 22.6+ | 1,654 | 90.3 | 89.2 | 89.1 | −1.2 (−1.5) | −0.1 (−0.2) |
| Season starts 0–2 | 166 | 90.2 | 88.8 | 91.6 | +1.4 (0.6) | +2.7 (1.1) |
| Season starts 8+ | 2,583 | 90.3 | 89.3 | 88.9 | −1.5 (−2.3) | −0.5 (−0.7) |
| `k_s` low third | 852 | 90.2 | 89.1 | 89.6 | −0.7 (−0.6) | +0.5 (0.4) |
| `k_s` high third | 1,436 | 90.5 | 89.4 | 88.3 | −2.2 (−2.2) | −1.1 (−1.1) |
| CSW trend ≤ −1 point | 415 | 90.4 | 89.3 | 91.1 | +0.7 (0.5) | +1.8 (1.3) |
| CSW trend ≥ +1 point | 339 | 90.2 | 89.2 | 90.9 | +0.6 (0.4) | +1.7 (0.9) |

What I take from it:

- **Probability band.** Against the mid neither band is off. Against the ask the 85–90c band pays more (−1.8 against −0.4), because the same 1c half-spread is a larger share of a thinner cushion and the band is slightly under its mid.
- **Rung.** At a mid of 90c+ the lowest-listed rung of 4+ strikeouts is as good as rungs 2+ and 3+. The shortfall sits in 4+ rungs priced under 90c, which R2(a) removes anyway.
- **Width.** No ordering. Width matters only for what is paid (§5.1).
- **No reading.** Lower, on 207 legs, not significant. CLA-259 found the same direction on an overlapping cut (99 model-rated floors on pitchers with no velocity reading hit 82.8% against a mid of 87.9c [R]). I keep the veto as a precaution; it removes 6% of floors.
- **Leash, early season, CSW trend.** No veto is supported. Short-leash floors and falling-CSW floors both hit above their price.

### 4.4 Outcome table by expected strikeouts, and its failure as a second key [M]

Hit rate of "N+ strikeouts" by `lam` band. 2023 beside the walk-forward seasons 2024–2026 (13,665 starts).

| `lam` | Starts 2024–26 | 2+ (2023 / 2024–26) | 3+ (2023 / 2024–26) | 4+ (2023 / 2024–26) | 5+ 2024–26 |
|---|---|---|---|---|---|
| under 3.5 | 1,118 | 77.2 / 80.1 | 57.4 / 61.3 | 39.9 / 42.3 | 26.5 |
| 3.5–4.0 | 1,766 | 85.8 / 86.2 | 70.8 / 69.8 | 52.6 / 52.6 | 34.3 |
| 4.0–4.5 | 2,375 | 89.2 / 90.1 | 74.3 / 77.5 | 59.2 / 60.8 | 42.4 |
| 4.5–5.0 | 2,431 | 92.4 / 91.9 | 81.7 / 81.6 | 67.2 / 67.0 | 49.7 |
| 5.0–5.5 | 2,093 | 94.7 / 94.5 | 86.8 / 86.6 | 71.6 / 72.9 | 57.1 |
| 5.5–6.0 | 1,642 | 95.9 / 96.5 | 91.8 / 90.1 | 81.7 / 80.2 | 65.4 |
| 6.0–6.5 | 1,136 | 96.0 / 97.3 | 92.5 / 92.3 | 85.2 / 82.5 | 71.0 |
| 6.5+ | 1,104 | 98.1 / 98.5 | 95.6 / 94.9 | 87.7 / 89.1 | 79.2 |

The table is stable from 2023 to 2024–2026 (largest gap 3.9 points, most under 1.5). On outcomes alone: 2+ strikeouts reaches 90% at `lam` ≥ 4.0, 3+ at `lam` ≥ 5.5, 4+ only at 6.5+ and then 89%.

Swinging-strike third inside a `lam` band, 3+ strikeouts, 2024–2026: 4.5–5.0 high 87.6% (396) against low 81.1% (726); 5.0–5.5 high 87.7% against low 86.7%; 5.5–6.0 high 91.0% (1,001) against middle 88.3% (557); 6.0–6.5 high 92.8% against middle 89.8%. High-whiff starters hit a few points more at the same expected strikeouts on outcomes. Part of that is position inside the band. Whatever is real in it is already in the price (§4.2).

**As a second key on real floors** (key = rung 2 with `lam` ≥ 4.0, or rung 3 with `lam` ≥ 5.5):

| Set | Legs | Ask | Mid | Hit | Hit − mid (z) |
|---|---|---|---|---|---|
| Key pass | 1,287 | 92.2 | 91.1 | 90.8 | −0.3 (−0.4) |
| Key fail | 2,072 | 89.2 | 88.1 | 88.4 | +0.3 (0.5) |
| Key pass, ask 90c+ | 1,076 | 93.1 | 91.9 | 92.1 | +0.2 (0.3) |
| Key fail, ask 90c+ | 892 | 92.1 | 90.9 | 92.4 | +1.5 (1.6) |
| `lam` 0.5+ under its rung threshold | 926 | 88.1 | 87.0 | 87.0 | +0.1 (0.1) |
| `lam` 0.75+ over | 454 | 92.9 | 91.8 | 90.8 | −1.0 (−0.7) |

The table neither promotes nor demotes a priced floor, the same result CLA-306 found for NBA models [R]. It stays in the shadow row as `lam` for information.

**A Poisson floor is over-confident.** Taking the highest rung with Poisson P(K ≥ rung | `lam`) ≥ 0.85 as "the floor", realized hit rates sit under the Poisson value in every one of twelve season-period cells, by 1.5 to 6.1 points (pooled about 88% realized against 90.4% stated). Short outings make strikeout counts wider than Poisson. Do not rate a floor with a Poisson formula.

### 4.5 Calendar [M]

Outcome floors (Poisson-85% rung as a fixed yardstick), realized hit rate and short-outing rate (6+ batters under `bf_exp`):

| Season | Mar–Apr hit (n) | May–Aug hit (n) | Sep–Oct hit (n) | Short outings May–Aug | Short outings Sep–Oct |
|---|---|---|---|---|---|
| 2023 | 88.2 (481) | 87.6 (2,880) | 86.5 (813) | 7.9% | 13.3% |
| 2024 | 89.0 (771) | 86.5 (2,989) | 88.3 (725) | 7.3% | 11.6% |
| 2025 | 85.4 (837) | 88.8 (3,048) | 86.0 (726) | 6.6% | 12.5% |
| 2026 | 87.7 (867) | 88.7 (3,003) | 84.2 (697) | 7.3% | 14.2% |

Short outings nearly double from September in all four seasons. The floor hit rate is lower in September than in May–August in three of four seasons; pooled 86.3% (2,961) against 87.9% (11,920), a gap of 1.7 points (unclustered z about −2.4).

On real 2026 quotes, September floors at ask 85c+ hit 86.0% against a 90.0c ask (528 legs, −4.0, z −2.2; −3.1 against the mid, z −1.8). Inside the rule-stage picks: September 91.0% of 200 against a 92.0c mid (−1.0, z −0.5).

Reading: a real, small outcome effect with a clear mechanism (September workload management). One season of quotes says the market under-prices it; the eligible set shows a third of that. It is a tag and a gate (G3), not a veto.

### 4.6 Independence [M]

**Real 2026 legs, one leg per starter, residual = result − mid.**

| Pair or cluster | Games | Residual correlation (SE) | Both hit: realized / product of mids |
|---|---|---|---|
| Opposing starters, floor legs | 1,101 | +0.020 (0.030) | 78.8% / 78.5% |
| Opposing starters, main-line legs | 2,044 | +0.042 (0.022) | 25.3% / 24.7% |
| Opposing starters, ceiling-zone legs | 1,826 | −0.030 (0.023) | 1.2% / 1.3% |

Design effect (variance of the summed residual over its independent-legs value): floors by date 1.05, floors by game 1.01, main-line legs by date 0.99. Strikeout legs of different pitchers are independent to the precision available, including the two starters of one game.

**Outcomes 2023–2025: a starter's floor against his game** (12,446 starter-games with a probable-pitcher match; floor = Poisson-85% rung; 1,382 misses).

| Same-game leg | P(leg hits) | Given floor hit | Given floor miss | phi (z) | Joint ÷ product |
|---|---|---|---|---|---|
| Own team wins | 50.2% | 51.9% | 36.7% | +0.096 (10.7) | 1.034 |
| Own team not losing by 3+ | 73.0% | 74.8% | 58.8% | +0.114 (12.7) | 1.024 |
| Opponent scores ≤ 6 | 77.1% | 79.5% | 57.7% | +0.163 (18.2) | 1.031 |
| NO Over 10.5 (total ≤ 10) | 67.0% | 68.8% | 52.5% | +0.109 (12.1) | 1.027 |
| NO Over 12.5 (total ≤ 12) | 79.4% | 80.9% | 67.6% | +0.103 (11.5) | 1.019 |
| NO Over 13.5 (total ≤ 13) | 85.1% | 86.4% | 75.0% | +0.101 (11.3) | 1.015 |
| YES Over 4.5 (total ≥ 5) | 85.7% | 84.9% | 92.0% | −0.064 (−7.2) | 0.991 |
| YES Over 5.5 (total ≥ 6) | 75.8% | 74.8% | 84.4% | −0.071 (−7.9) | 0.986 |
| Opposing starter's floor | 88.2% | 88.4% | 86.2% | +0.021 (1.5) | 1.003 |

A missed strikeout floor is usually a starter who was hit early. The same event loses his team the game and pushes the total up. So:

- A strikeout floor with a YES Over of the same game is negatively dependent: block the pair (R8).
- A strikeout floor with the pitcher's own side, a NO Over tail or a low opposing team total wins or loses together. The joint hit rate is 1.5 to 3.4% above the product, which helps a ticket slightly, but the second leg is not an independent booster and the pair is one exposure unit (R8).
- These are outcome dependences, not price-conditioned ones. Kalshi's same-game price treatment is not measured here.

### 4.7 Rule-stage replay on 2026 quotes [M]

Stage v1 (R2 + R3: mid ≥ 0.90, width ≤ 3c, as-of row, lowest passing rung), run over all 28,034 quotes.

| Verdict | Legs | Ask | Mid | Hit | Hit − ask (z) | Hit − mid (z) |
|---|---|---|---|---|---|---|
| `ELIGIBLE_SHADOW` (the picks) | 1,182 | 92.9 | 92.0 | 92.55 | −0.4 (−0.5) | +0.5 (0.7) |
| `BELOW_PROB_FLOOR` | 1,816 | 87.8 | 86.8 | 86.2 | −1.6 (−1.9) | −0.6 (−0.7) |
| `WIDE_QUOTE` | 353 | 94.5 | 92.4 | 94.3 | −0.2 (−0.2) | +2.0 (1.6) |
| `VETO_NO_READING` | 207 | 89.8 | 88.7 | 86.5 | −3.3 (−1.4) | −2.3 (−1.0) |
| `SAFER_RUNG_PICKED` | 8 | 92.1 | 91.2 | 100 | too few | too few |
| `LOG_ONLY` (not a floor) | 24,468 | not scored here | | | | |

Picks: Brier 0.0690 on the mid, 0.0691 on the ask. To June 30: 93.0% of 442. From July 1: 92.3% of 740. Rung 4+ picks: 91.6% of 179 against a 92.0c mid. Rung ≤ 3: 92.7% of 1,003.

At a requested floor of 85% (same rule with mid ≥ 0.85, rungs ≤ 3): 1,912 legs, hit 90.6% against a 89.9c mid and a 90.8c ask.

**Supply.** Picks exist on 165 of 184 slates: median 7 per slate, quartiles 3 and 10, maximum 21. A pitcher almost never has two rungs above 90c (8 cases), so "safest rung" is in practice "the one listed rung".

**Tiers inside the picks** (hit − mid in points):

| Cell | Legs | Mid | Hit | Hit − mid (z) | Mean rung | Mean `lam` |
|---|---|---|---|---|---|---|
| SwStr low | 267 | 91.9 | 95.5 | **+3.7 (3.0)** | 2.1 | 4.3 |
| SwStr low, to June 30 | 122 | 92.0 | 95.1 | +3.1 (1.7) | 2.2 | 4.4 |
| SwStr low, from July 1 | 145 | 91.8 | 95.9 | +4.1 (2.6) | 2.0 | 4.2 |
| SwStr middle | 420 | 92.0 | 92.9 | +0.9 (0.8) | 2.5 | 5.0 |
| SwStr high | 495 | 92.2 | 90.7 | −1.5 (−1.2) | 3.2 | 6.0 |
| SwStr high, to June 30 | 178 | 92.3 | 92.1 | −0.1 (−0.1) | 3.2 | 6.0 |
| SwStr high, from July 1 | 317 | 92.2 | 89.9 | −2.3 (−1.5) | 3.3 | 6.1 |
| CSW low | 325 | 91.8 | 94.8 | +3.0 (2.4) | 2.1 | 4.3 |
| CSW high | 425 | 92.2 | 92.2 | 0.0 (0.0) | 3.3 | 6.2 |
| `bf_exp` under 21.9 | 402 | 92.0 | 94.5 | +2.5 (2.4) | 2.5 | 4.7 |
| `bf_exp` 23+ | 422 | 92.1 | 92.4 | +0.3 (0.3) | 2.9 | 5.7 |

At the same 92c price, a 2+ strikeout floor on a contact pitcher hit more often than a 3+ or 4+ floor on a strikeout pitcher. Tier, rung and `lam` move together here, so I cannot say which carries it. This is the opposite of "prefer high CSW". With about 210 cells examined, a z of 3.0 is a lead (gate G1), not a finding. It was not visible in the wider 85c+ floor set (§4.2), which is a second reason for caution.

**Ticket and slip survival** (top-k picks per slate by mid; slates with at least k picks):

| k | Slates | All k hit | Product of mids | Product of asks | Payout multiple at the asks |
|---|---|---|---|---|---|
| 2 | 154 | 87.0% | 87.3% | 89.1% | 1.12 |
| 3 | 140 | 77.1% | 80.9% | 83.4% | 1.20 |
| 4 | 123 | 71.5% | 75.0% | 77.9% | 1.28 |
| 6 | 103 | 66.0% | 63.6% | 67.4% | 1.48 |
| 8 | 76 | 53.9% | 53.7% | 57.9% | 1.73 |

All within about one binomial SE of the product of mids (SE 3.3 to 5.7 points). Multiplying mids is the right ticket probability for strikeout floors of different pitchers.

Tie-break sensitivity: mids tie at the cut on many slates. With the earlier tie-break (high swinging-strike tier first) the same table reads 87.7%, 76.4%, 71.5%, 65.0%, 52.6%, so the tie-break alone moves a row by up to 1.3 points. CLA-351 reports the same trap on asks [R].

### 4.8 Post-mortem attribution [M]

One floor per starter (highest rung at ask 85c+), 2,865 starters, 323 misses. Short outing = 6+ batters under `bf_exp`. Collapse = same-start CSW 4+ points under `csw_s` (a loose cut, about 0.85 SD at 90 pitches; CLA-255's `csw_surprise_z ≤ −1.5` is stricter [R]).

| | Missed floors (323) | Hit floors (2,542) |
|---|---|---|
| Short outing | 18.9% (of which also collapse 8.4%) | 3.1% |
| Collapse only | 51.7% | 18.8% |
| Neither | 29.4% | 78.1% |
| Mean batters against expected | −2.2 | +0.6 |
| Mean CSW against as-of | −5.2 points | +0.3 points |

Miss rate: short outing 43.6%; collapse without short outing 25.9%; neither 4.6%; not short 9.6%.

Both tags describe the game, not the forecast. CSW belongs in the post-mortem: a missed floor with held CSW and a full outing is ordinary variance; a run of `CSW_COLLAPSE` tags on one pitcher is a reason to look at his next as-of reading, not to change a rule.

---

## 5. Rules by product

### 5.1 Kalshi protected combos (100x, 250x, 500x, 1000x)

**Live tickets.** No strikeout leg until R0 clears. MLB team legs (moneyline, spread, totals) are outside this brief except for R8. Protected Picks stays on for every ticket.

**Shadow tickets** (2027 season):

| Step | Rule |
|---|---|
| Inclusion | R2: mid ≥ requested floor (default 0.90), width ≤ 3c, as-of row present. Probability booked = mid |
| Rung | R3: lowest listed rung that passes. One strikeout leg per pitcher per ticket |
| Ordering | By mid, highest first; ties by narrower width, then by game and pitcher id. No CSW key |
| Vetoes | No as-of reading; any NO strikeout leg; any strikeout YES above the floor zone (right tail) |
| Same game | R8 and R9. Block floor + YES Over. Floor + own side, NO Over tail or low opposing team total = one unit, and that second leg does not count toward the booster budget |
| Boosters | Tail-total and spread boosters come from games with no strikeout floor on the ticket. Their own selection rules are in CLA-121 and CLA-305 [R] |
| Budget | R10: strikeout floors ≤ 2 on 100x, 3 on 250x and 500x, 4 on 1000x |
| Wave caps | R11: one pitcher ≤ 25% of wave dollars, one game ≤ 25%. At the cap, switch pitcher (R4) |
| Tags | `SEPT_WATCH`, `RUNG_4_PLUS`, `SWSTR_LOW` / `SWSTR_HIGH`, `CSW_TREND_DOWN`: logged, never acted on |

**Multiplier efficiency** [M arithmetic on §4.7 rows]. A leg's share of its fair multiplier is ln(1/ask) ÷ ln(1/mid).

| Set | Ask | Mid | Multiplier per leg | Share of fair multiplier |
|---|---|---|---|---|
| Picks (width ≤ 3c) | 0.9291 | 0.9204 | 1.076 | 88.7% |
| Wide quotes (4c+) | 0.9453 | 0.9238 | 1.058 | 71.0% |
| Under the floor (85–90c mid) | 0.878 | 0.8677 | 1.139 | 91.7% |

That is the whole case for the width rule: a 4c+ quote hits as often but pays 71% of its fair multiplier against 89%. Three picks multiply a ticket by about 1.20 and keep about 77–81% of its survival. Strikeout floors are anchors; the ladder multiple comes from the boosters.

**Protected price.** No Protected strikeout quote exists on disk. On NBA the Protected ask ran about 1.8c over the standard ask at the same mid [R, CLA-303]. If MLB matches, a 92c-mid floor would ask about 94.7c and keep about 65% of its fair multiplier. Measure this on the first day a Protected series is listed (gate G0) before any use.

### 5.2 Dabble 16-leg slips

- Always exactly 16 legs; Blaine places them. [C]
- No graded Dabble MLB leg exists in the repo (the graded ledger covers November 28 to December 11; the board files end November 14). Every Dabble statement here is arithmetic on Kalshi-priced legs. [M]
- A slip of 16 legs at the pick rate of 92.55% survives 29.0%. At 90.7% (the high-swinging-strike cell) 21.0%; at 95.5% (the low cell) 47.9%. One point of per-leg hit rate is worth about 5 points of slip survival in this range. [M arithmetic]
- Eight strikeout floors survived together on 53.9% of slates, equal to the product of their mids. The legs are independent across pitchers, so the slip probability is the product. [M]
- Rule R13: a strikeout "more than" leg enters a slip only when the Kalshi mid for the same rung is ≥ 0.90 and the pitcher has a reading. At most 8 per slip, one per pitcher. Fill by mid, highest first. No CSW ordering.
- R8 applies inside a slip: no strikeout floor with a same-game Over; a same-game side or Under counts as one unit.
- Median supply is 7 eligible pitchers per slate, so a full 16-leg slip cannot be built from strikeout floors alone on most days.

### 5.3 Protected star floors, right tail and boosters

- **Star floors.** No star rule. High-strikeout starters' floors were the weaker ones at equal price (`k_s` high third −1.1 against the mid; high-swinging-strike picks −1.5). A famous strikeout pitcher is not a safer floor than his price says.
- **Right tail.** YES legs at 8+ strikeouts hit 13.96% against a mean ask of 13.97c on 7,449 legs: priced at the ask, no CSW selector (slope +0.010, z 0.2). They are not Protected floors and stay off tickets (R7).
- **NO ceilings.** Never (R6).
- **Boosters.** R8 is this brief's only booster rule: independence from any strikeout floor on the ticket means a different game.

### 5.4 Reconciliation with the sibling brief CLA-351 (chase rate, same 2026 quotes)

CLA-351 finished while this brief was being written. Its numbers are [R]; I did not re-run them.

| Topic | CLA-351 | This brief | Position |
|---|---|---|---|
| Opposing starters' floors | residual correlation +0.015 (523 pairs at 90c+) | +0.020 (1,101 pairs at 85c+) | Agree: independent |
| Block probability | product of mids prices 2 to 6 leg blocks | same for 2 to 8 | Agree |
| Mid by price | calibrated in every ask cent 90 to 97 | calibrated by band, rung and width | Agree |
| Low rung against high rung at one price | 2+ beats 4+ by 3.9 points (z 1.7) | low swinging-strike picks (mean rung 2.1) +3.7 against the mid (z 3.0) | Probably one effect seen twice on the same legs; it is not two confirmations |
| Strikeout floors per ticket | 2 on every ladder | 2 / 3 / 3 / 4 (R10) | Untested judgement on both sides. Start the shadow lint at 2 everywhere; treat R10 as the outer bound |
| Wave caps | pitcher 30%, game 40% | pitcher 25%, game 25% (R11) | Untested. Start at 25% / 25% |
| Strikeout legs per Dabble slip | 2 | up to 8 (R13) | Independence is not the constraint (§4.7). Start at 2; 8 is the outer bound |

Where the two briefs differ, the difference is a default, not a measurement. The shadow rows log `k_floor_count` and dollar shares so the 2027 results can settle it. The two lint stages (`stage_ticket_lint.jq` here, `stage_l_lint.jq` there) should be merged into one before either is used.

---

## 6. Worked examples

### 6.1 One real slate through the leg stage: July 18, 2026 [M]

Twenty-two YES floors at ask 85c+ on 12 games. Stage output (all 22 happened to hit that day, so this shows mechanics, not accuracy):

| Rank | Game | Pitcher | Rung | Bid/Ask | Mid | Width | `lam` | SwStr tier | Verdict |
|---|---|---|---|---|---|---|---|---|---|
| 1 | 824657 | 671737 | 3+ | 92/93 | 0.925 | 1c | 6.31 | high | `ELIGIBLE_SHADOW` |
| 2 | 824008 | 669373 | 5+ | 91/94 | 0.925 | 3c | 6.66 | high | `ELIGIBLE_SHADOW`, tag `RUNG_4_PLUS` |
| 3 | 824979 | 669372 | 2+ | 91/94 | 0.925 | 3c | 5.01 | middle | `ELIGIBLE_SHADOW` |
| 4 | 823763 | 676974 | 3+ | 90/93 | 0.915 | 3c | 6.01 | high | `ELIGIBLE_SHADOW` |
| 5 | 823116 | 657277 | 3+ | 90/92 | 0.910 | 2c | 5.12 | low | `ELIGIBLE_SHADOW` |
| none | 824169 | 669432 | 2+ | 91/95 | 0.930 | 4c | 4.22 | middle | `WIDE_QUOTE` |
| none | 823116 | 693433 | 3+ | 90/94 | 0.920 | 4c | 5.59 | high | `WIDE_QUOTE` |
| none | 822790 | 663436 | 2+ | 89/90 | 0.895 | 1c | 4.56 | middle | `BELOW_PROB_FLOOR` |
| none | 824008 | 680570 | 3+ | 86/89 | 0.875 | 3c | none | none | `VETO_NO_READING` |
| none | 824657 | 671737 | 4+ | 84/86 | 0.850 | 2c | 6.31 | high | `BELOW_PROB_FLOOR` (same pitcher as rank 1) |

Twelve further rows were `BELOW_PROB_FLOOR`, `WIDE_QUOTE` or `VETO_NO_READING`. `live_ok` is false on every row (R0).

Reading the stage: rank 1 beats ranks 2 and 3 at the same mid on width. Rank 2 is a 5+ rung, eligible because it is the pitcher's lowest listed rung above the floor. The wide 2+ at a 0.930 mid would cost 95c for a 93% leg.

### 6.2 Three shadow tickets through the ticket lint [P, rules from §4.6]

Wave: 8 tickets at $2.50, $20 in total.

**Ticket A (250x), passes.** Strikeout floors of ranks 1, 3 and 5 (three games), plus moneyline and tail-total legs from two other games. Three strikeout floors is within budget. Booked survival of the strikeout block: 0.925 × 0.925 × 0.910 = 0.779. No same-game pair. Verdict `PASS`.

**Ticket B (500x), blocked.** Rank 1 floor (game 824657) plus YES Over 6.5 of game 824657. Finding `BLOCK K_FLOOR_WITH_YES_OVER_SAME_GAME`: on outcomes the Over hits 7 to 10 points more often when the floor misses. Fix: take the Over from another game.

**Ticket C (1000x), warned.** Rank 4 floor (game 823763), that pitcher's team moneyline, and NO Over 12.5 of game 823763 entered as a "booster". Finding `WARN K_FLOOR_SAME_GAME_DEPENDENT` twice. The three legs are one exposure unit: a starter hit early loses all three (after a missed floor the team wins 36.7% and the NO Over 12.5 hits 67.6%). The NO Over leg does not count toward the independent-booster budget. Fix: keep the floor and the moneyline as a designed pair if wanted, and move the tail total to a game with no strikeout floor on the ticket.

### 6.3 Exposure cap: switch pitcher, not rung [C, P]

Rank 1 (pitcher 671737, 3+ at a 0.925 mid) is already on two of the eight tickets: $5 of $20, at the 25% cap. A third ticket wants a strikeout anchor.

- Wrong: add the same pitcher's 4+ rung (mid 0.850). It is below the floor, tighter, and fully dependent on the legs already held.
- Right: take rank 2 or rank 3 (0.925 mid, another pitcher). Finding text `PITCHER_OVER_CAP → SWITCH_PITCHER_NOT_RUNG`.

With a median of 7 eligible pitchers per slate the switch is nearly always available. On the 19 slates with no eligible pitcher, the ticket simply carries no strikeout floor.

### 6.4 Dabble slip arithmetic [M arithmetic]

A summer slate offers 7 eligible strikeout floors at a mean mid of 0.92. The slip needs 16 legs.

- Seven strikeout legs: 0.92⁷ = 0.558.
- Nine further legs from other markets at 0.92 each: 0.92⁹ = 0.472. Slip survival 0.263.
- Replacing two 0.92 legs with two 0.88 legs (for example strikeout floors under the 0.90 floor): 0.263 × (0.88/0.92)² = 0.241. Two weak legs cost 2.2 points of survival, about one slip in twelve of those that would have survived.
- Do not fill to 16 with sub-floor strikeout legs; fill with 0.90+ legs from other markets or other sports.

### 6.5 Post-mortem [M definitions]

A missed 3+ floor on a starter with `bf_exp` 23.4 and `csw_s` 0.282:

- He faced 15 batters (gap −8.4): tag `SHORT_OUTING`. No CSW conclusion; 43.6% of short outings miss.
- He faced 24 batters with same-start CSW 0.231 (gap −5.1 points): tag `CSW_COLLAPSE`. The stuff was absent that day.
- He faced 24 batters with CSW 0.290 and 2 strikeouts: tag `ORDINARY_MISS` (CLA-255's `CSW_HELD_K_SHORT`). Variance at a 92% leg; expected about once in twelve.

---

## 7. Prototype

### 7.1 Stages

| Stage | Program | Input | Output |
|---|---|---|---|
| Join | `join_legs.jq` | as-of rows + strikeout quotes | `legs350.jsonl` |
| Leg rules | `stage_rules_leg.jq` | `legs350.jsonl`-shaped rows for a slate | leg rows, schema `cla350.mlb01.csw_rules.leg.v1` |
| Ticket lint | `stage_ticket_lint.jq` | a wave of tickets | ticket rows and one wave row |
| Replay | `pass_k_replay_summary.jq`, `pass_l_pick_tiers.jq` | graded leg rows | summaries |
| Post-mortem | `pass_j_postmortem.jq`; tag rule of CLA-255 stage D | graded leg rows + realized start | tag rates |

### 7.2 Pseudocode

```python
P_FLOOR, MAX_WIDTH_C, PROT_LISTED = 0.90, 3, False   # PROT_LISTED flips only at gate G0

def leg_verdict(leg):                      # leg: slate, game_pk, pitcher, rung, bid, ask, asof row or None
    mid     = (leg.bid + leg.ask) / 2
    width_c = round((leg.ask - leg.bid) * 100)          # whole cents, never a float compare
    cls = "YES_FLOOR" if leg.ask >= 0.85 else ("YES_TAIL_NO_CEILING" if leg.bid <= 0.15 else "MID_LADDER")
    reasons = []
    if cls != "YES_FLOOR":        reasons.append("NOT_A_FLOOR")
    else:
        if leg.asof is None:      reasons.append("VETO_NO_READING")
        if mid < P_FLOOR:         reasons.append("BELOW_PROB_FLOOR")
        if width_c > MAX_WIDTH_C: reasons.append("WIDE_QUOTE")
    tags = []
    if leg.slate[5:7] >= "09":                        tags.append("SEPT_WATCH")
    if leg.rung >= 4:                                 tags.append("RUNG_4_PLUS")
    if leg.asof and leg.asof.csw_trend <= -0.01:      tags.append("CSW_TREND_DOWN")
    if leg.asof: tags.append({"H": "SWSTR_HIGH", "L": "SWSTR_LOW"}.get(tier(leg.asof.sw_s, 0.107911, 0.12555)))
    return cls, mid, width_c, reasons, [t for t in tags if t]

def pick_per_pitcher(legs_of_pitcher):     # R3: lowest passing rung
    ok = [l for l in legs_of_pitcher if not l.reasons]
    return min(ok, key=lambda l: l.rung) if ok else None

def rank_slate(picks):                     # no CSW key
    return sorted(picks, key=lambda l: (-l.mid, l.width_c, l.game_pk, l.pitcher))

def ticket_lint(ticket, wave):
    f = []
    ks = [l for l in ticket.legs if l.kind == "k_floor"]
    for l in ks:
        if l.side == "no":                           f.append(("BLOCK", "K_NO_SIDE"))
        elif "PROT" not in l.series:                 f.append(("BLOCK", "K_YES_NOT_PROT"))
        if not l.asof_ok:                            f.append(("BLOCK", "K_FLOOR_NO_READING"))
        if abs(l.booked_p - l.mid) > 0.005:          f.append(("WARN",  "BOOKED_P_NOT_MID"))
    if len({l.pitcher for l in ks}) < len(ks):       f.append(("BLOCK", "TWO_RUNGS_ONE_PITCHER"))
    for k in ks:
        for o in ticket.legs:
            if o is k or o.game_pk != k.game_pk: continue
            if o.kind == "game_total" and wins_on_high_score(o):
                f.append(("BLOCK", "K_FLOOR_WITH_YES_OVER_SAME_GAME"))
            elif (o.kind in ("moneyline", "spread") and o.side == "yes" and o.team_side == k.pitcher_side) \
              or (o.kind == "game_total" and not wins_on_high_score(o)) \
              or (o.kind == "team_total" and o.team_side != k.pitcher_side and not wins_on_high_score(o)):
                f.append(("WARN", "K_FLOOR_SAME_GAME_DEPENDENT"))
            elif o.kind == "k_floor" and o.pitcher != k.pitcher:
                f.append(("INFO", "OPPOSING_STARTERS"))
    if len(ks) > {100: 2, 250: 3, 500: 3, 1000: 4}[ticket.ladder]:
        f.append(("WARN", "K_FLOOR_BUDGET"))
    return f

def wave_lint(wave):                       # dollars, not units
    total = sum(t.stake_usd for t in wave)
    for pitcher, usd in dollars_by_pitcher(wave).items():
        if usd / total > 0.25: yield ("WARN", "PITCHER_OVER_CAP", pitcher, "SWITCH_PITCHER_NOT_RUNG")
    for game, usd in dollars_by_game(wave).items():
        if usd / total > 0.25: yield ("WARN", "GAME_OVER_CAP", game)
```

### 7.3 Shadow-output schemas

**Leg row, `cla350.mlb01.csw_rules.leg.v1`** (one per quoted rung; written before first pitch):

| Field | Type | Meaning |
|---|---|---|
| `slate`, `game_pk`, `pitcher`, `rung` | string, int, int, int | key |
| `cls` | string | `YES_FLOOR`, `YES_TAIL_NO_CEILING`, `MID_LADDER` |
| `booked_p` | number | pre-game mid (round to 4 places on write) |
| `yes_bid`, `yes_ask`, `width_c` | number, number, int | quote; width in whole cents |
| `asof_ok` | bool | as-of row present |
| `csw_s`, `sw_s`, `cs_s`, `k_s`, `bf_exp`, `lam` | number or null | as-of features |
| `sw_tier`, `csw_tier` | `L`, `M`, `H` or null | frozen 2023–2025 cut-offs |
| `tags` | string array | `SEPT_WATCH`, `RUNG_4_PLUS`, `CSW_TREND_DOWN`, `SWSTR_HIGH`, `SWSTR_LOW` |
| `reasons` | string array | every failed rule |
| `shadow_verdict` | string | `ELIGIBLE_SHADOW`, `SAFER_RUNG_PICKED`, `VETO_NO_READING`, `BELOW_PROB_FLOOR`, `WIDE_QUOTE`, `LOG_ONLY` |
| `pick`, `rank` | bool, int or null | one pick per pitcher; rank inside the slate |
| `live_ok` | bool | `pick` and a listed Protected series (false today) |
| `result_y` | 0, 1 or null | filled by the grader after settlement |

**Ticket row, `cla350.mlb01.csw_rules.ticket.v1`:** `ticket_id`, `ladder`, `stake_usd`, `verdict` (`BLOCK`, `WARN`, `PASS`), `findings` (array of `{level, code, game_pk, pitcher}`), `k_floor_count`, `exposure_units` (distinct games), `booked_ticket_p` (product of leg mids).

**Wave row, `cla350.mlb01.csw_rules.wave.v1`:** `slate`, `wave_usd`, `pitcher_usd_share` (map), `game_usd_share` (map), `findings`.

**Post-mortem row, `cla350.mlb01.csw_rules.pm.v1`:** leg key, `booked_p`, `result_y`, `act_k`, `act_pa`, `bf_gap`, `act_csw`, `csw_gap`, `csw_surprise_z`, `pm_tag` (`HIT`, `SHORT_OUTING`, `CSW_COLLAPSE`, `CSW_HELD_K_SHORT`, `ORDINARY_MISS`), and the pre-game `tags`.

### 7.4 What is and is not executed

- Executed in `jq` on real data: the join, the leg stage over all 28,034 quotes, every analysis pass, the replay summaries.
- Not executed: any Python. `csw_leg_rules.py` and its tests are a port for whoever has an interpreter.
- The ticket lint ran only on constructed fixtures; no real 2026 ticket holds a strikeout leg (the one MLB ticket on file has moneyline legs only [R]).
- Stage version history, for the multiple-testing ledger: version 0 had a rung cap at 3 and a tie-break toward the high swinging-strike tier; both were removed after their own evidence check (§4.3, §4.7). The numbers in this report are from the final rule set (stage v1).

**Stage defects found by a fixture review, fixed in `stage_rules_leg_v2.jq`.** A helper agent built 17 + 3 fixture rows and checked each verdict by hand. I then compared v1 and v2 on all real quotes myself: 0 verdict differences, 0 pick differences, 10 rank differences, 4 tag differences [M].

| # | v1 defect | Effect on the 2026 replay |
|---|---|---|
| 1 | Empty input crashes | none |
| 2 | A null `csw_trend` on a pitcher with a reading is tagged `CSW_TREND_DOWN` (in jq, null compares below any number) | 0 rows |
| 3 | Rank sorts on the float mid, so 0.945 and 0.9450000000000001 do not tie and width never breaks the tie | 10 ranks on 4 slates; top-k all-hit rates unchanged (`res_m_v2_survival.json`) |
| 4 | A null bid or ask would crash; v2 labels the row `NO_QUOTE` | 0 rows |
| 5 | When a pitcher's lower rung fails only on width, the next rung is picked with no marker | 4 picks, all hit; v2 adds the tag `SAFER_RUNG_WIDE` |

v2 is the version to port. It compares the mid in tenths of a cent and widths in whole cents. Every table in §4.7 is the same under v2.

The ticket lint fixture uses `KXMLBKSPROT` as a placeholder series name; no such series is known to exist. The lint treats a NO on an Under as a high-score leg, the same as a YES on an Over.

---

## 8. Pre-bet audit and post-mortem

**Pre-bet lint** (shadow until R0 clears; a `BLOCK` would stop a ticket, a `WARN` is logged):

| Code | Level | Trigger |
|---|---|---|
| `K_YES_NOT_PROT` | BLOCK | strikeout YES leg from a series without `PROT` |
| `K_NO_SIDE` | BLOCK | any strikeout NO leg |
| `TWO_RUNGS_ONE_PITCHER` | BLOCK | two strikeout legs on one pitcher |
| `K_FLOOR_NO_READING` | BLOCK | no as-of row |
| `K_FLOOR_WITH_YES_OVER_SAME_GAME` | BLOCK | floor plus a same-game total leg that wins on a high score |
| `K_FLOOR_SAME_GAME_DEPENDENT` | WARN | floor plus own side, low total or low opposing team total of the same game |
| `K_FLOOR_BUDGET` | WARN | more strikeout floors than R10 allows |
| `BOOKED_P_NOT_MID` | WARN | booked probability more than 0.5c from the mid |
| `PITCHER_OVER_CAP`, `GAME_OVER_CAP` | WARN | more than 25% of wave dollars; action `SWITCH_PITCHER_NOT_RUNG` |
| `OPPOSING_STARTERS` | INFO | two floors, one game, different pitchers |

The audit also records the immutable pre-bet snapshot of each leg row. This adds to the existing pre-bet audit and never replaces it; `--skip-audit` stays forbidden on live tickets. [C]

**Post-mortem.** After settlement, join each graded leg to the realized start and write the `pm` row. Weekly, report: pick hit rate against mean mid and mean ask; miss mix by `pm_tag`; hit rate by `sw_tier`, by `SEPT_WATCH`, by `asof_ok`. Expected mix from 2026: about 19% of misses short outings, about half same-day CSW collapses on the loose cut.

---

## 9. Promotion criteria and forward test

Nothing is proposed for promotion. Standing rule: no research change reaches live tickets or slips until Blaine has seen it and said yes, with a forward t-stat of at least 3.0. [C]

| Gate | Claim | 2027 test, fixed now | Pass | Kill |
|---|---|---|---|---|
| G0 | A Protected strikeout series exists and its price is usable | First 300 Protected quotes: log ask − standard ask at the same mid | Listed, rules text matches, premium measured | Not listed: all strikeout legs stay shadow |
| G-class | Rule-stage picks are a calibrated 90%+ class | `ELIGIBLE_SHADOW` picks, hit − mid | ≥ 600 picks, hit − mid ≥ −1.0 point and date-clustered z > −2.0 | z ≤ −3.0 at any checkpoint of 300+ picks |
| G1 | Low-swinging-strike picks beat the mid | `SWSTR_LOW` picks, hit − mid, frozen cut-off 0.1079 | z ≥ 3.0 on ≥ 400 legs with hit − mid ≥ +2.0 points | hit − mid ≤ 0 after 250 legs |
| G2 | No-reading floors are weak | `VETO_NO_READING` rows, hit − mid | Keep the veto unless disproved | hit − mid ≥ 0 on 200 legs: drop the veto |
| G3 | September floors are under-priced | September 2027 floors at ask 85c+, hit − ask | Pooled 2026 + 2027 z ≤ −3.0 → propose a September haircut to Blaine | 2027 alone ≥ −1.0 point |
| G4 | High-swinging-strike picks are over-priced | `SWSTR_HIGH` picks, hit − mid | z ≤ −3.0 on ≥ 600 legs | hit − mid ≥ 0 after 400 legs |

Power, stated plainly. A 92% leg has a per-leg SD of 0.27. G1 at the 2026 effect size (+3.7) needs about 480 legs for z 3.0; 2026 produced 267 such picks, so two seasons. At half that effect it needs about 1,900 legs and will not resolve. G2 produces about 200 legs a season and can only disprove the veto, not confirm it. G-class resolves by about June 2027.

Paper-test order: single contracts first, shadow rows only, every version of the stage counted in the ledger (§10).

---

## 10. Limitations and ledger

- **One season of prices.** All price evidence is 2026. Outcome tables span 2023–2026.
- **No Protected quotes.** The 2026 quotes are from the standard strikeout series. The Protected premium for MLB is unknown.
- **One pre-game quote per leg.** The snapshot time relative to lineup and weather news is not in the file. Fill prices on combos are not modelled.
- **Foul-tip-inclusive CSW.** Strict CSW needs a re-pull; CLA-255 measured the two as near-identical in level [R].
- **No lineup or opponent term.** The as-of features describe the pitcher only.
- **Same-game dependence is outcome-based** and uses a Poisson-85% rung as the floor yardstick, not the market's floor. Kalshi's price for same-game combinations is not measured.
- **No Dabble MLB data.** Section 5.2 is arithmetic.
- **No real ticket with a strikeout leg exists**, so the ticket lint is tested on fixtures only.
- **Withdrawn numbers.** My first width cells compared float widths with 0.03 and misfiled exact 3c quotes. A first candidate rule built on them ("rung ≤ 3, ask 90c+, width ≤ 3c", +0.5 against the ask) is withdrawn; `res_e_floor_cells.json` width rows and the last rows of `res_h_two_key.jsonl` are superseded by `res_h2_width_cents.jsonl`.

- **Duplicate quote rows.** Eleven leg keys (date, game, pitcher, rung) appear twice in the quote file, 22 rows of 28,034. They were not removed; none is a pick.
- **Float boundaries checked.** The leg stage compares the stored mid with 0.90 and the ask and bid with 0.85 and 0.15 as floats. On the real quotes no row sits on the wrong side of a boundary for that reason (106 floors at a mid of exactly 0.90 all pass; zero ask or bid edge cases) [M]. A port should still compare in whole tenths of a cent.

**Multiple-testing ledger (this brief).**

| Pass | Cells or fits |
|---|---|
| A: class × feature × tier | 40 |
| B: slopes (7 zones × 5 features) | 35 |
| C: outcome table and tier splits | about 30 |
| D: pair correlations and design effects | 8 |
| E + H2: floor cells | 45 |
| F: monthly walk-forward | 6 |
| G: same-game dependence | 11 |
| H: second-key cells | 14 |
| I: calendar cells | 12 |
| K + L: replay, tier and survival cells | about 37 |
| Stage versions | 2 |
| **Total** | **about 210** |

Largest |z| among selection cells: 3.0 (low-swinging-strike picks) and −3.9 (NO ceilings as a class, a repeat of CLA-259 and CLA-307). The dependence z values in §4.6 (7 to 18) are structural, not selection claims.

---

## 11. Files

All under `research/claude_architect/reports/CLA-350_scripts/`.

| File | Content |
|---|---|
| `legs350.jsonl` | 28,034 real 2026 strikeout quotes joined to as-of features |
| `shadow_mlb01_rules_2026_replay.jsonl` | Leg-stage output for every quote, graded (final stage version) |
| `res_a_tiers.jsonl`, `res_b_slopes.jsonl`, `res_f_monthly_wf.json` | §4.1, §4.2 |
| `res_e_floor_cells.json`, `res_h2_width_cents.jsonl`, `res_h_two_key.jsonl` | §4.3, §4.4 (width rows of the first and last file superseded) |
| `res_c_outcome_rungs.json`, `res_i_month_outcomes.jsonl` | §4.4, §4.5 |
| `res_d_independence_real.json`, `res_g_game_dependence.json` | §4.6 |
| `res_k_replay_summary.json`, `res_l_pick_tiers.json` | §4.7 (`res_k` was written by the version with the rung cap removed but the old tie-break; survival rows in the report are from `res_l`) |
| `res_j_postmortem.json` | §4.8 |
| `stage_rules_leg.jq`, `stage_rules_leg_v2.jq`, `shadow_mlb01_rules_2026_replay_v2.jsonl` | Leg stage v1 (as run for this report) and v2 (defects fixed, §7.4), with the v2 replay |
| `res_m_v2_survival.json`, `res_sims_v2.json` | Survival rows recomputed on v2 (mine and the helper's; identical all-hit rates) |
| `stage_ticket_lint.jq`, `tests/fixture_tickets.json`, `tests/golden_ticket_lint.jsonl` | Ticket and wave lint, run on 6 constructed tickets only |
| `join_legs.jq`, `pass_*.jq`, `README.md` | Program bodies and command shapes for every pass |
| `tests/fixture_legs*.jsonl`, `tests/golden_stage_rules_leg*.jsonl` | Leg-stage fixtures and expected outputs |
| `csw_leg_rules.py`, `test_csw_leg_rules.py` | Python port of both stages and 14 tests. **Never executed** |

The `.jq` files, fixtures, README and Python port were packaged by a helper agent from the programs run in this session.

Reused inputs: `CLA-255_scripts/asof.jsonl`, `CLA-256_scripts/k_legs_2026.jsonl`, `CLA-063_scripts/games_pp.jsonl`.
