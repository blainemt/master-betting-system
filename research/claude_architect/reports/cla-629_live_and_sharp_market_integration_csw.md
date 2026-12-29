# CLA-629: Live and Sharp-Market Integration — CSW % (MLB-01)

**Worker 6, Claude Architect, 2026-12-28 (05:42–06:15 PT). Research, spec and shadow prototype only.** No orders, no RFQs, no production edits, no databases opened. Scope is MLB only, because CSW % is a pitching stat. The other five core sports are not affected. No soccer, tennis or UFC.

Builds on CLA-165 (validation), CLA-255 (per-start tables and decoder), CLA-350 (leg rules against real Kalshi quotes) and CLA-444 (post-mortem). Those briefs found that CSW adds nothing once the Kalshi mid is known. This brief asks a different question: **does CSW become useful when it is combined with live in-game state, sharp steam or injury news, and what timing and staleness rules should a K-leg gate follow?**

Tags: [M] measured here on data on disk; [C] computed from measured inputs; [P] prior brief, cited; [H] design choice or hypothesis; [U] unverified.

---

## 0. Verdicts

1. **Live CSW is noise. Bound it at a weight of 4% or less and never let it move a price [M].** Across 16,935 starts (2023–2026), a starter's same-start CSW varies from his as-of reading by only 0.000176 of variance more than pitch-count binomial noise. That is a day-form SD of **1.3 points at most** (1.2 for starters with 15+ prior starts). After 45 pitches, a Bayesian update puts **3.7% or less** of the weight on the live CSW reading. A starter running 20% CSW against a 29% baseline after three innings moves his remaining expected strikeouts by **0.05 or less**. That changes a live 3+ floor by about 1 point. The strikeouts he has already recorded move the same floor by about 9 points (§2.3).
2. **Live re-pricing must use strikeouts so far, batters faced and leash, not CSW [M/C].** Same-start K-rate form has an SD of up to 4.5 points, and CSW form explains at most 14% of it. A live K leg's probability is (strikeouts recorded) + Binomial(remaining batters, shrunk rate). The pmf of remaining batters comes from pitch count, score and the manager's hook tendency. CSW is a logged tag.
3. **CSW form does not carry from one start to the next [M].** The lag-1 correlation of a pitcher's residuals is −0.010 (15,819 pairs). A two-week-old season reading is as good as yesterday's, so the CSW reading needs no staleness discount. The staleness check that matters is on the Kalshi quote (point 6).
4. **Kalshi K-ladder steam passes through completely. Use the latest mid as the leg probability [M].** On 25,381 real 2026 legs, the pre-game mid is calibrated in every 6 h → pre move bucket (|z| ≤ 1.5 for all rungs, YES 85c+ floors and NO 85c+ ceilings). The 6 h mid is off in the direction of the later move by 3.6 to 7.2 points (z −3.7 to +4.3). Brier is 0.16135 for the pre-game mid and 0.16248 for the 6 h mid. For MLB K legs, "place early" therefore means after the lineups lock (60–30 minutes before first pitch), not at the 6 h mark.
5. **SwStr/CSW does not interact with steam [M].** The high-minus-low swinging-strike difference against the pre-game mid is null in every move-direction cell: nine cells, |z| ≤ 1.6. High-SwStr ladders drift up more often (26.5% up and 15.4% down, against 20.0% and 18.8% for low-SwStr starters), so **steam carries the SwStr signal into the mid**. The same holds for game totals: high-CSW matchups move down 36.6% of the time against 22.8% for low-CSW ones (2023–2025, 4,560 games), and the close is calibrated across CSW tiers (high-minus-low |z| ≤ 1.34).
6. **Staleness gate on the Kalshi quote: REQUOTE when the last quote is more than 90 minutes before first pitch [M].** 380 legs (1.5%) qualify. Their mid is off: YES 85c+ floors hit 97.5% against a 91.2c mid (120 legs, z 3.7), and NO ceilings hit 5 points below their mid. The effect fades in the second half of 2026 (25 legs: 92.0% against 91.6c), and stale legs had almost disappeared by August (4 in August, 3 in September). This is a **process gate (re-quote) only**, never a boost.
7. **Injury news (IL returns) is already priced [M].** Starts after 15–60 days off have 25.5% short outings against 4.8–6.6% for normal rest, and 0.79 fewer strikeouts than the as-of model expects. The Kalshi mid already discounts them, and slightly too much (all rungs 45.8% against 40.6c, z 1.35; YES 85c+ 97.1% against 89.6c, 35 legs). There is no veto and no boost. Openers and bullpen games (4 days of rest or fewer) get **SKIP_ROLE**: the floor is not a starter's floor.
8. **Most 85c+ floor misses are full-workload K misses [M].** 223 of 293 misses (76%) came with 18+ batters faced, and 14 (4.8%) were early exits under 9 batters. No pre-game CSW, steam or news gate can reach the 18+ group. It is the irreducible part of the mid's 10% miss rate.
9. **No promotion. Nothing touches live tickets [H].** There is still no Protected MLB strikeout series in the repo (CLA-350), so every K YES leg is shadow-only under the *PROT rule. The deliverable is a shadow gate (§7) with a 2027 forward test plan (§9). This brief adds about 120 looks to the CSW family's ledger (§10).

---

## 1. Data, timing conventions and method

### 1.1 Sources (all on disk, all jq-readable; no SQLite)

| Source | Content | Rows | Use |
|---|---|---|---|
| `CLA-255_scripts/asof.jsonl` [P] | 2023–2026 starts: strictly prior CSW, called-strike, swinging-strike, whiff and K rates, expected batters, last prior appearance date; realized K, batters, pitches, same-start CSW (`whiff` includes foul tips) | 17,839 | live-state bounds, rest |
| `CLA-350_scripts/legs350.jsonl` [P] | real 2026 Kalshi `KXMLBKS` pre-game quotes joined to as-of features | 28,034 (26,098 with reading) | news and steam tests |
| `CLA-166_scripts/kalshi_k_legs_2026_c.parquet` → **`CLA-629_scripts/k_path_2026.jsonl`** [M, new] | price path per leg: bid and ask 6 h before, ask 60 min before, last pre-game bid and ask with timestamp, candle count, listed first pitch | 28,034 | steam, timing, staleness |
| `CLA-046_scripts/sbr_clean.jsonl` [P] | 2021–Aug 2025 MLB open and close totals (consensus no-vig) | 10,453 | game-total steam |
| `CLA-444_scripts/g444.jsonl` + `CLA-352_scripts/g352.jsonl` [P] | both starters' as-of CSW per game (2023–2025), game keys | 4,663 / 6,352 | totals × CSW |

The new decode of the price-path columns uses the CLA-256 od+jq snappy decoder. Every dictionary and page check passes. Nulls: 46 in the 60 min ask and 870 in the 6 h bid and ask. The join to the CSW legs matched 26,076 legs, and the pre-game ask and result are identical in both sources for all of them.

### 1.2 What is not on disk, and how it is handled

- **The Odds API 5M feed for MLB player props.** There is no MLB book K-prop history: the historical harvester ran out of budget before reaching MLB (CLA-046 §1.1, §5.1 [P]). Book K-line steam is therefore **specified but untested** (§4.4). Two proxies are tested instead: the Kalshi ladder's own 6 h → pre path, and book consensus total moves for 2023–2025.
- **Live pitch-level tape at scale.** Pitch-level Statcast exists for one day only (2025-07-04, 30 starters; CLA-165 found r −0.02 between CSW over the first nine batters and later K rate [P]). The live test here is a **variance bound**: the most information same-day CSW could carry, computed from 16,935 full starts. A bound like this cannot be overturned by more pitch-level data. More data can only show the true value is lower still.
- **Lineup and probable-pitcher change timestamps.** Not recorded. The spec handles them through Kalshi market reopen and reset rules (§7.2, rule R0).

### 1.3 Method

Every feature is strictly as-of: the as-of rates use earlier starts only, the price path is pre-game, and rest is computed from the last prior appearance date. Hit rates are compared with the mid, the probability anchor established in CLA-184/274/350 [P]. z values are **date-clustered**: residuals are summed within each slate date, and z = Σ_d r_d / √Σ_d r_d². Tercile cuts are fitted on earlier data only (SwStr on slates before June 1, 2026; combined CSW on 2023). Nothing from December 27, 2026 onward was opened. Every MLB date used is in 2026 or earlier, and the MLB season ended on 2026-10-29.

---

## 2. Live in-game state

### 2.1 How much same-day form CSW can carry [M]

For each start with 50+ pitches (n = 16,935), the residual is r = act_csw − csw_asof. If the starter's true CSW that day equalled his as-of CSW, Var(r) would equal the binomial noise csw(1 − csw)/pitches plus the as-of estimation error. The excess over the binomial is therefore an **upper bound** on the variance of true day-form σ²_day.

| Cut | n | Var(r) | Binomial | Excess | SD_day (upper bound) |
|---|---|---|---|---|---|
| All | 16,935 | 0.002508 | 0.002332 | 0.000176 | **1.33 pts** |
| 2023 | 3,947 | 0.002614 | 0.002307 | 0.000307 | 1.75 |
| 2024 | 4,271 | 0.002471 | 0.002328 | 0.000143 | 1.20 |
| 2025 | 4,403 | 0.002465 | 0.002344 | 0.000121 | 1.10 |
| 2026 | 4,314 | 0.002492 | 0.002348 | 0.000143 | 1.20 |
| fewer than 6 prior starts | 1,325 | — | — | 0.000362 | 1.90 |
| 6–14 prior starts | 2,587 | — | — | 0.000221 | 1.49 |
| 15+ prior starts | 13,023 | — | — | 0.000148 | **1.21** |

The excess falls as prior starts accumulate, so part of it is estimation error and true day-form is smaller still. The 2023 figure is higher because the first season has the shortest priors.

**Posterior weight on a live CSW reading** (normal-normal, p = 0.29): w(n) = σ²_day / (σ²_day + p(1 − p)/n). With the pooled bound: **w(30) = 2.5%, w(45) = 3.7%, w(60) = 4.9%**. Even 60 pitches of live CSW deserve less than a twentieth of the weight.

### 2.2 Strikeout-rate form [M]

The same calculation on K per batter (15+ batters, 6+ prior starts, n = 15,319): excess variance 0.002007, so **SD_day ≤ 4.48 points**. Weight on the live K rate: **9.3% after 9 batters, 12.0% after 12**. This bound also includes pregame-knowable effects (opponent lineup, umpire, park), so the true live weight is lower. It is still 3 to 4 times the CSW weight per unit of evidence. CSW excess variance times the same-start slope squared (1.28², §2.3) is **at most 13.6%** of the K-rate excess. Most of a strikeout "off day" is not visible in CSW.

Same-start slope of K/PA on CSW: 1.28 (correlation 0.65). This is an upper bound on the causal mapping because the two counts share pitches. The cross-sectional slope of the as-of K rate on as-of CSW is 1.75 [M].

### 2.3 Worked live example [C]

A starter with a pregame K rate of 0.25 and a pregame CSW of 0.29 has faced 12 batters with 0 strikeouts and a 20% CSW on 45 pitches. About 12 batters remain on the leash model, and the leg is YES 3+ strikeouts.

| Input | Shift in K/PA | Live P(3+ in 12 remaining) |
|---|---|---|
| Pregame rate only | — | 0.609 |
| Shrunk K-so-far (w = 0.114) | −0.028 → 0.222 | **0.517** (−9.2 pts) |
| Add CSW (w = 0.031 at 15+ priors, β 1.28) | further −0.0036 at most | about −1.1 pt at most |

So a live gate that watches strikeouts and batters faced captures about 90% of the in-game rate information. CSW adds about 1 point at most. Remaining batters (the leash) is the dominant live input, with the same order of effect as the 41% short-outing share of YES 2+ misses in CLA-255 [P]. In this brief's priced 85c+ panel, though, only 24% of misses were short (§6.1).

### 2.4 Relation to earlier live findings [P]

This matches the NHL and NBA live briefs: a pregame-mid count model re-priced on live counts is calibrated (CLA-617), and in-game micro-stat shares do not persist through a game (CLA-605 threes, CLA-611 whistle, CLA-527). For MLB the persistence is shown directly by the variance bound above.

---

## 3. News: injuries, rest, role

### 3.1 Outcomes by days of rest, 2023–2026 [M]

| Rest | n | Short outing (< expected − 6 batters) | Batters vs expected | Pitches | K vs as-of model | CSW residual |
|---|---|---|---|---|---|---|
| 4 or fewer (opener, bullpen game, piggyback) | 175 | 78.3% | −9.9 | 32.8 | −2.10 | +0.1 pt |
| 5 | 5,740 | 6.6% | +0.1 | 86.8 | −0.02 | −0.3 |
| 6 | 8,128 | 4.8% | +0.3 | 87.9 | −0.04 | −0.3 |
| 7–9 | 2,313 | 8.6% | −0.3 | 85.3 | −0.06 | −0.2 |
| 10–14 | 357 | 11.2% | −1.0 | 82.3 | −0.27 | 0.0 |
| **15+ (IL return, long layoff)** | 1,126 | **25.5%** | **−3.5** | 69.5 | **−0.79** | −0.1 |

A layoff hits workload, not stuff: CSW residuals stay within 0.3 points in every bucket. **News changes the leash, so CSW is the wrong channel for news.**

### 3.2 Does the Kalshi mid price it? 2026 real legs [M]

| Rest | All rungs n (dates) | Hit vs mid | z | YES 85c+ n: hit vs mid | z | NO 85c+ n: NO hit vs NO mid |
|---|---|---|---|---|---|---|
| 4 or fewer | 37 (4) | 16.2% vs 36.2c | −1.84 | 1: 0/1 | — | 13: 100% vs 92.1c |
| 5–6 | 21,066 (175) | 42.59% vs 42.59c | 0.01 | 2,442: 89.84% vs 89.83c | 0.02 | 5,357: 90.97% vs 91.80c |
| 7–9 | 3,586 (153) | 45.4% vs 42.8c | 2.11 | 424: 92.5% vs 89.9c | 1.82 | 911: 90.5% vs 91.7c |
| 10–14 | 470 (27) | 39.4% vs 45.2c | −1.42 | 66: 87.9% vs 90.4c | −0.52 | 115: 98.3% vs 91.0c (z −3.19 on the YES side) |
| **15–60** | 382 (50) | 45.8% vs 40.6c | 1.35 | 35: **97.1% vs 89.6c** | 2.16 | 100: 92.0% vs 91.9c |
| more than 60 | 557 (49) | 41.3% vs 39.0c | 0.94 | 31: 90.3% vs 90.0c | 0.07 | 135: 88.1% vs 91.7c |

Reading. The market discounts IL returns (mid 40.6c on all rungs, against 42.6c for normal rest), and if anything slightly too much. A veto on IL returns would drop floors that hit 97%. The 7–9 bucket includes the All-Star-break restart, and its +2.6 points (z 2.1) is one of 18 rest cells; it does not survive the multiplicity correction in §10. The 10–14 NO-ceiling cell (z −3.19, 115 legs, 27 dates) is the largest single cell. It is a short-layoff second start, so no mechanism is known. **Logged as a shadow lead (L629-2), not a rule.**

**Rule: IL_RETURN is a tag. There is no veto and no boost. Rest of 4 days or fewer means SKIP_ROLE.** An opener's K ladder is not a starter floor, and its mids are off by 20 points (only 37 legs).

### 3.3 Probable-pitcher changes and scratches [H]

There are no timestamps on disk. The rule follows CLA-090's `reopen` convention [P]. When a pitcher market goes missing and reopens, or the listed probable changes, the baseline resets: no steam is credited across the gap, the as-of CSW reading must be the **new** pitcher's, and the leg is re-quoted (R0, §7.2). A scratched starter after placement is a void or settlement question for the post-mortem (void = multiplier waste, per CLA-398 [P]). The pre-bet check is that the probable appears in the official lineup feed.

---

## 4. Sharp steam

### 4.1 Kalshi K-ladder price path [M]

Path facts (26,076 legs): the last pre-game quote is a median of 15 minutes (mean 25) before listed first pitch (range 5–555), with 16 candles on average. The 6 h → pre move (mid where both 6 h sides exist, otherwise ask) is 0c on 7,369 legs, ±1c on 8,455 and ±2c on 4,480. 1,121 legs moved −4c or more and 1,772 moved +4c or more.

**Pass-through by move bucket** (25,381 legs with a 6 h bid and ask):

| Class | Move bucket | n | Hit | Mid pre | Mid 6 h | Res vs pre (z) | Res vs 6 h (z) |
|---|---|---|---|---|---|---|---|
| All rungs | −4c or more down | 1,121 | 42.3% | 43.4 | 48.9 | −1.1 (−0.61) | **−6.6 (−3.35)** |
| | −3 to −2c | 3,271 | 43.7 | 45.1 | 47.3 | −1.4 (−1.50) | −3.6 (−3.66) |
| | flat | 15,256 | 42.0 | 41.3 | 41.2 | +0.8 (1.51) | +0.8 (1.57) |
| | +2 to +3c | 3,961 | 43.9 | 43.1 | 40.9 | +0.8 (0.91) | +3.0 (3.36) |
| | +4c or more up | 1,772 | 48.9 | 47.9 | 41.8 | +1.0 (0.71) | **+7.2 (4.31)** |
| YES 85c+ | −3 to −2c | 265 | 88.3 | 88.5 | 90.5 | −0.2 (−0.10) | −2.2 (−1.16) |
| | flat | 2,065 | 90.6 | 90.1 | 90.0 | +0.5 (0.71) | +0.6 (0.78) |
| | +2 to +3c | 414 | 90.3 | 89.8 | 87.8 | +0.6 (0.35) | +2.6 (1.62) |
| | +4c or more up | 169 | 88.8 | 89.7 | 81.3 | −1.0 (−0.38) | +7.5 (2.50) |
| NO 85c+ (YES-side numbers) | −4c or more | 127 | 8.7 | 8.1 | 15.6 | +0.6 (0.22) | −6.9 (−2.14) |
| | flat | 4,617 | 9.0 | 8.0 | 8.0 | +0.9 (1.89) | +1.0 (1.96) |
| | +4c or more | 182 | 11.0 | 10.6 | 6.0 | +0.4 (0.18) | +5.0 (2.07) |

Pass-through slope β = Σ(y − m6h)(mid − m6h)/Σ(mid − m6h)²: **1.26** on all rungs (H1 1.30, H2 1.18), 0.69 on YES 85c+ (H1 0.84, H2 0.34, n 2,931) and 1.23 on NO 85c+. β near 1 means the pre mid absorbs the move fully. The YES-floor β under 1 means upward floor moves earned less than their full move. In that class the pre mid is still the right anchor (residual −1.0, z −0.4) and the 6 h mid is not.

**Rule R2: the leg probability is the latest mid. A move since selection is re-applied one for one by re-quoting, never extrapolated.** This matches CLA-113 (one for one) and CLA-090 §1.3 [P].

### 4.2 Timing [M]

| Forecast | Brier (same legs) |
|---|---|
| Mid 6 h before | 0.16248 |
| Ask 60 min before | 0.16145 |
| Ask at last pre-game quote | 0.16134 |
| Mid at last pre-game quote | **0.16135** |

The value of waiting comes almost entirely in the last 6 to 1 hours, which is when lineups post (MLB lineups usually post 2–4 h before first pitch [U]). For YES 85c+ floors, hit minus ask is −0.69 pts at the pre quote and −0.94 at 6 h on the same legs. Selecting at 6 h (mid ≥ 0.85, 2,862 legs) costs −1.41 pts against the 6 h ask. **Placement window for MLB K legs: after the confirmed lineup and the injury check, about 60–30 minutes before first pitch. Do not place at 6 h** [M]. The standing "place early after injury checks" order is unchanged. For MLB, "after injury checks" means after lineups.

### 4.3 CSW or SwStr × steam [M]

Swinging-strike terciles (cuts 0.1096 and 0.1296 from slates before June 1), move direction at ±2c, residual against the pre mid:

| Class | Move | n high / low | Res high | Res low | high − low z |
|---|---|---|---|---|---|
| All rungs | down | 1,239 / 1,524 | −0.5 | −1.5 | 0.47 |
| | flat | 4,669 / 4,971 | −0.5 | +1.5 | −1.61 |
| | up | 2,135 / 1,619 | +1.9 | +2.5 | −0.29 |
| YES 85c+ | down | 102 / 89 | +0.5 | −2.8 | 0.68 |
| | flat | 694 / 613 | −0.7 | +1.0 | −0.98 |
| | up | 212 / 160 | +0.7 | +3.5 | −0.96 |
| NO 85c+ | down | 208 / 288 | +0.3 | −0.2 | 0.18 |
| | flat | 1,426 / 1,494 | +0.5 | +1.7 | −0.92 |
| | up | 374 / 332 | +2.5 | +0.8 | 0.72 |

Every cell is null. Contrarian cells, where the move goes against the SwStr tier, are null too: high-SwStr YES floors that moved down showed +0.5 pts (SE 2.9), and low-SwStr floors that moved up showed +3.5 (SE 2.1). The second is CLA-350's low-SwStr floor lead (+3.7, z 3.0 [P]) again, on overlapping legs, so it is **not independent confirmation**.

Move share by tier: high SwStr 26.5% up and 15.4% down (mean +0.52c); low SwStr 20.0% and 18.8% (+0.06c). **The SwStr information that exists arrives through steam before first pitch.** A SwStr tilt added on top of the mid double-counts it.

### 4.4 Book steam: The Odds API (specified, untested for K props) [H]

- Feed: `baseball_mlb` events, markets `pitcher_strikeouts` and `pitcher_strikeouts_alternate` (alternate key unverified [U], CLA-090 §2.3 [P]), 5-minute cadence before first pitch. Budget about 1,116 credits per event per CLA-090. Cap and burst rules unchanged.
- Feature `book_k_move` = consensus de-vigged P(Over line) at T−35 min minus at the first snapshot after the probable is confirmed. Books: at least 3, each moving at least 1 pp in one direction (CLA-090 multi-book filter [P]). A reopen resets the baseline.
- Credit rule (inherited, not re-tested here): downward moves only, at β 0.85 (CLA-090 MLB moneylines, β 0.74–0.95 across four seasons [P]). Upward moves are logged and not credited. Until a K-prop forward test exists, the credit is **0**: the gate logs it and uses the Kalshi mid.

### 4.5 Game totals: steam × combined starter CSW (tail-total boosters) [M]

Join of 4,560 games (2023–2025). Combined-CSW terciles use 2023 cuts (0.2772 and 0.2895). A move is a change of at least 0.5 run from open to close. The over rate is compared with the close no-vig price, net of the pooled over bias (−1.16 pts).

| | Share down | Share up | Mean move (runs) |
|---|---|---|---|
| High combined CSW | **36.6%** | 15.0% | −0.13 |
| Mid | 30.5% | 20.7% | −0.05 |
| Low | 22.8% | **29.5%** | +0.04 |

| Steam | n | Over residual vs close, net of bias (SE) | High − low within cell (z) |
|---|---|---|---|
| down | 1,285 | −0.2 (1.4) | −0.5 pts (−0.16) |
| flat | 2,123 | −1.0 (1.0) | −0.3 (−0.11) |
| up | 965 | +2.6 (1.6) | +5.8 (1.34) |

**The total market moves with CSW, and the close is calibrated across CSW tiers.** The NO Over close+7 rate is 9.0–10.6% in low-CSW games against 6.4–7.2% in high-CSW games, but that difference follows the higher totals in low-CSW games. CLA-444 showed it dies under component and K-rate controls [P], and steam does not change it (low tier 10.6 / 9.0 / 10.0% for down, flat and up moves). **Rule: combined CSW never selects or boosts a tail-total booster. Price the booster off the close (CLA-121/352 parity and distance rules [P]).** The steam-up residual (+2.6, SE 1.6; out of sample 2024–25, z 1.58) is a totals-steam question, not a CSW one. It is noted for the totals family only.

---

## 5. Staleness checks

| Object | Check | Finding | Rule |
|---|---|---|---|
| As-of CSW reading | lag-1 residual correlation | −0.010 (15,819 pairs) [M] | no age discount; require 2+ prior starts with 50+ pitches (CLA-255 universe) |
| As-of reading, small sample | excess variance by prior-start count | 1.9 pts below 6 starts, 1.2 pts at 15+ [M] | shrink with constant of about 500 pitches (CLA-165 [P]); tag `EARLY_SEASON` below 6 starts |
| Kalshi last quote | minutes before listed first pitch | at most 10: 10,790 legs z 0.94; 11–30: 2,892 z −0.48; 31–90: 11,326 z 0.44; **more than 90: 373 legs, 48.5% vs 43.2c, z 2.85** [M] | **REQUOTE** when the last quote is more than 90 min old |
| Kalshi candle count | candles before first pitch | 4–10: z −0.11; 11–25: z 1.09; 26+: 187 legs, z −1.50 [M] | none (null) |
| Listed first pitch | rain delays, doubleheaders | not testable [U] | follow the latest `commence_time`; key doubleheaders by event id (CLA-090 [P]) |

Stale-quote detail (S2): 380 legs across 101 dates, 278 games and 153 pitchers. The largest date holds 18 legs, so the effect is not one slate. YES 85c+ floors: 120 legs at 97.5% against 91.2c (z 3.67), H1 98.9% against 91.1c (95 legs), H2 92.0% against 91.6c (25 legs). NO 85c+ ceilings: 180 legs, YES side 11.7% against 6.3c (z 2.01). Monthly: April 118, May 90, June 94, July 67, August 4, September 3. My reading: thin early-season makers left quotes standing through lineup news. The state almost vanished once liquidity improved. CLA-607 found the opposite sign on stale NBA quotes (−2 to −3.5 pts [P]), so the sign is not stable across sports. **Re-quote, never bet the direction.**

---

## 6. Impact on each leg class

### 6.1 Protected star floors (YES 85c+ strikeout floors)

- Status: **shadow-only**. No MLB `*PROT` strikeout series exists in the repo (CLA-350 [P]). The standing order requires *PROT on every YES player prop, so no K floor can go on a live ticket until such a series exists and Blaine approves.
- Leg probability = latest mid (R2). Eligible-at-pre-mid YES 85c+ in the replay: 2,878 legs, 89.96% against 89.79c (z 0.26). The gate keeps calibration; it does not add accuracy.
- Miss anatomy (2,999 85c+ YES legs with realized batters, 293 misses): fewer than 9 batters, 14 misses against 5 hits; 9–14, 35 against 37; 15–17, 21 against 94; **18+, 223 against 2,570** [M]. Given 18+ batters, the floor hit 92.0%.
- Safer rung beats a tighter rung on the same pitcher (+7.9 pts, fairly priced, CLA-444 [P]). If the safer rung is at its exposure cap, **switch pitchers, never tighten**.
- September floors: −3.2 pts against the mid in the replay (444 legs, z −1.50), consistent with CLA-350 and CLA-444 [P]. Kept as the `SEPTEMBER` tag and gate P6, not a veto.

### 6.2 Right-tail breakouts (high K rungs, YES 9+)

CSW and SwStr are priced at every rung (CLA-350, 35 slope fits null [P]). Steam passes through (§4.1). A live breakout chase (for example 6 K through 4 innings) needs the live re-price of §2.3 against the Kalshi live ask. Live Kalshi K trading data are not on disk, so this is untested. CSW so far contributes 4% or less of the weight. **No rule.**

### 6.3 Independent extreme tail-total and spread boosters

Combined CSW is absorbed by total steam and the close (§4.5). Opposing starters' K legs are independent (residual correlation 0.02 [P]). A starter's floor is not independent of his game (after a missed floor, NO Over 12.5 hits 67.6% against 80.9% [P]), so **never pair a starter's K YES floor with a NO Over tail on the same game** (existing CLA-350 lint, retained as rule R6).

### 6.4 Dabble 16-leg slips

MLB K legs may fill Dabble slots during the 2027 season. They must be exactly 16 legs, and Blaine places slips himself. Rules: anchor on the latest mid, apply the same REQUOTE and SKIP_ROLE gates, at most one leg per pitcher, and no pitcher K floor plus same-game NO Over tail. There is no Dabble MLB price history, so there is no accuracy claim beyond the Kalshi calibration. A 90c floor has about a 10% miss rate, which is costly on a 16-leg slip; prefer the CLA-350 rule-stage picks (mid at least 0.90, width at most 3c, lowest rung: 92.6% against 92.0c [P]).

### 6.5 Combo multiplier efficiency

Re-quoting stale legs and avoiding 6 h placement removes systematic mispricing that is invisible at selection time. The 6 h mid on moved legs is off by 3.6–7.2 points, and on a 10-leg ticket that compounds. The multiplier itself does not change. Ticket hit-probability estimates become honest: use the product of pre mids, and the CLA-350 top-8 per slate hit 53.9% against a 53.7% product [P].

### 6.6 Pre-bet audit and post-mortem

Pre-bet: the snapshot records `quote_age_min`, `move_6h_c`, `rest_days`, `swstr_asof`, `flags` and `action`. Post-mortem tags (two-sided, per CLA-444 [P]): `SHORT_OUTING` (fewer than expected − 6 batters), `EARLY_EXIT` (fewer than 9 batters), `FULL_WORKLOAD_MISS` (18+ batters), `CSW_COLLAPSE` (5+ points under as-of; also report its rate among hits, 12.7% [P]), `STALE_QUOTE_AT_BUY`, `STEAM_AGAINST_AFTER_BUY` (mid moved 4c or more against the position between buy and first pitch).

---

## 7. Gate specification

### 7.1 Timeline (Pacific Time, relative to listed first pitch T)

| Time | Step | Inputs |
|---|---|---|
| T − 6 h | build candidate pool; record the 6 h mid as the **baseline, never the probability** | Kalshi ladder, as-of CSW/SwStr/K rate, rest days |
| T − 4 to −2 h | probable and lineup confirmed; on reopen or probable change → R0 reset | MLB Stats API lineup, Kalshi market status |
| T − 2 h onward | book K steam logged (2027 Odds API, 5-minute polls) | `pitcher_strikeouts` consensus |
| **T − 60 to −30 min** | **placement window**: re-quote, apply the gate, snapshot, place (when live betting is permitted) | latest bid/ask with timestamp |
| T − 5 min | last check: re-quote any leg whose last quote is older than 90 min | — |
| In game | live re-price, shadow only: K so far, batters faced, pitch count, score → leash pmf → P(floor) | MLB live feed |

### 7.2 Rules

| ID | Condition | Action |
|---|---|---|
| R0 | probable changed, or Kalshi market reopened | `RESET_REQUOTE`: drop the baseline, re-read as-of features for the new pitcher |
| R1 | last quote more than 90 min before first pitch | `REQUOTE`; never placed on that quote |
| R2 | always | leg probability = latest mid; YES floor needs mid at least Blaine's floor; *PROT floor rule 96c+ (CLA-276 [P]) once a series exists |
| R3 | rest 4 days or fewer | `SKIP_ROLE` |
| R4 | rest 15–60 days | tag `IL_RETURN`; no change |
| R5 | \|mid_pre − mid_6h\| at least 4c | tag `STEAM_4C`; no change (pass-through) |
| R6 | ticket holds a pitcher's K YES floor and a same-game NO Over tail | lint `SAME_GAME_K_TAIL`; drop the tail |
| R7 | September or October | tag `SEPTEMBER` (gate P6 from CLA-307 [P]) |
| R8 | CSW/SwStr values | logged only; `csw_live_weight_cap` 0.04; never a tie-break toward high CSW (CLA-350 [P]) |
| R9 | safer rung on the same pitcher at its exposure cap | switch pitcher; never move to a tighter rung |

### 7.3 Feature definitions

- `csw_asof` = (called strikes + swinging strikes, foul tips included) / pitches over strictly prior starts this season, shrunk toward the league mean with a 500-pitch constant. `swstr_asof` is the same with swinging strikes only.
- `rest_days` = date of this start − date of the last prior appearance (any appearance of 50+ pitches in the CLA-255 universe).
- `mid_6h` = (bid + ask)/2 at the candle nearest T − 6 h; `move_6h_c` = round(100 × (mid_pre − mid_6h)).
- `quote_age_min` = (listed first pitch − timestamp of the last pre-game quote)/60.
- `width_c` = round(100 × (ask − bid)). Compare in integer cents; this avoids the float-width trap from CLA-350 [P].
- Live: `w_k(n) = σ_K² / (σ_K² + k(1 − k)/n)` with σ_K = 0.045 (a cap). `k_live = (1 − w_k)·k_pre + w_k·K_so_far/BF_so_far`. `P(floor) = Σ_b pmf_BF_remaining(b) · P(Binomial(b, k_live) ≥ rung − K_so_far)`.

### 7.4 Pseudocode

```
for leg in mlb_k_candidates(slate):
    q = latest_quote(leg)                          # bid, ask, ts
    if market_reopened(leg) or probable_changed(leg): emit(RESET_REQUOTE); continue
    if (first_pitch(leg) - q.ts) > 90 min:         emit(REQUOTE); continue
    if rest_days(leg.pitcher) <= 4:                emit(SKIP_ROLE); continue
    p = (q.bid + q.ask) / 2                        # R2: latest mid is the probability
    flags = tags(rest, move_6h, september, swstr, early_season)
    emit(ELIGIBLE_AT_PRE_MID, p, flags, prot_status="NO_MLB_PROT_K_SERIES_SHADOW_ONLY")
ticket_lint: SAME_GAME_K_TAIL, one leg per pitcher, safer-rung cap -> switch pitcher
```

The executed jq stage and the unexecuted Python port are `CLA-629_scripts/` S1 and `csw629_live_sharp_gate.py`.

### 7.5 Shadow output schema `cla629.mlb01.live_sharp.leg.v1`

| Field | Type | Meaning |
|---|---|---|
| schema | str | constant |
| slate_date, game_pk, pitcher_id, rung | str/int | keys |
| side | "yes"/"no" | "no" when mid ≤ 0.15 |
| p_leg | float | latest mid for the chosen side |
| mid_pre, bid, ask, width_c | float/int | quote at decision time |
| mid_6h, move_6h_c | float/int or null | baseline and move |
| quote_age_min | float | staleness |
| rest_days, csw_asof, swstr_asof, k_rate_asof, bf_exp | numbers or null | as-of features |
| flags | list[str] | STALE_QUOTE, STEAM_4C, IL_RETURN, OPENER_OR_BULLPEN, SEPTEMBER, NO_CSW_READING, PROBABLE_CHANGED |
| action | str | ELIGIBLE_AT_PRE_MID, REQUOTE, RESET_REQUOTE, SKIP_ROLE, SHADOW_NO_READING |
| csw_live_weight_cap | float | 0.04 |
| prot_status | str | NO_MLB_PROT_K_SERIES_SHADOW_ONLY until a series exists |
| y | int | added at grading |
| live fields (2027) | | `bf_so_far, k_so_far, pitches_so_far, csw_so_far, w_k, k_live, p_floor_live, kalshi_live_mid` |

---

## 8. Shadow replay on 2026 (26,076 legs) [M]

| Action | n | YES hit | Mid | z vs mid |
|---|---|---|---|---|
| ELIGIBLE_AT_PRE_MID | 25,659 | 42.89% | 42.56c | 0.72 |
| REQUOTE | 380 | 48.95% | 43.40c | 3.06 |
| SKIP_ROLE | 37 | 16.2% | 36.2c | −1.84 |

| Flag | All rungs n (z) | YES 85c+ n: hit vs mid (z) | NO 85c+ n: YES side vs mid (z) |
|---|---|---|---|
| STALE_QUOTE | 380 (3.06) | 120: 97.5 vs 91.2 (3.67) | 180: 11.7 vs 6.3 (2.01) |
| STEAM_4C | 2,893 (0.19) | 187: 88.8 vs 89.5 (−0.29) | 309: 10.0 vs 9.6 (0.28) |
| IL_RETURN | 382 (1.35) | 35: 97.1 vs 89.6 (2.16) | 100: 8.0 vs 8.1 (−0.04) |
| OPENER_OR_BULLPEN | 37 (−1.84) | 1 | 13: 0 vs 7.9 (−1.87) |
| SEPTEMBER | 3,841 (0.43) | 444: 86.5 vs 89.7 (−1.50) | 861: 10.2 vs 8.7 (1.12) |

The gate's eligible set stays calibrated. The REQUOTE set is the miscalibrated part, and the gate does not bet its direction.

---

## 9. Promotion criteria (2027 MLB season; nothing goes live without Blaine's yes)

| Gate | Requirement |
|---|---|
| P0 prerequisite | a Kalshi MLB strikeout series with Protected Picks support is listed and mapped in the placer. Without it, K YES legs stay shadow under the *PROT order |
| P1 R1 REQUOTE (process) | forward log of 2027 stale-quote incidence and calibration. Adopt as a process rule on Blaine's sign-off: it re-reads the price and does not change a probability. If stale YES 85c+ legs again beat the mid, forward t ≥ 3.0 on 150+ legs and Maya's audit are required before any directional use |
| P2 live re-price | 2,000+ live leg-snapshots over 30+ slates. Brier of `p_floor_live` against the Kalshi live mid with date-clustered paired t; adoption as a shadow overlay needs t ≥ 3.0 in favour **and** calibration slope 0.9–1.1. The CSW term is tested as a separate arm and stays off unless it alone clears t ≥ 3.0 |
| P3 book K steam | 2027 Odds API `pitcher_strikeouts` snapshots. Test β of the Kalshi K mid on the book move, and leg outcomes against the pre mid in book-move buckets. Credit a downward move only if residual against the mid ≤ −2 pts with t ≤ −3.0 forward |
| P4 holdout | September 2027 is untouched until P1–P3 are scored; the Dec 27, 2026+ seal still applies |
| P5 ledger | every arm counted in `hypothesis_families.jsonl` (CSW family, about 450 looks cumulative) |

The L629 leads (L629-1 stale-quote direction, L629-2 short-layoff NO-ceiling cell, L629-3 totals steam-up residual) each need t ≥ 3.0 forward on new data plus a stated mechanism.

---

## 10. Multiple testing, red-team (Maya), limits

**Looks in this brief: about 120.** That is rest cells 18, pass-through cells and slopes 39, SwStr × steam 16, totals 15, timing and staleness 14, replay flags 18. A Bonferroni two-sided 5% threshold for 120 looks is |z| ≈ 3.5. Only the stale-quote YES 85c+ cell (3.67) clears it nominally, and it fails the second half (92.0 against 91.6) and almost disappears after July. Everything else is below 3.5. Family total: CLA-165, CLA-255 (6 arms), CLA-350 (about 210), CLA-444 (101) and CLA-629 (about 120), so roughly 450 looks with no promotion.

Maya's audit points:
1. *The variance bound depends on the binomial noise model.* Pitches within a start are not independent: sequencing and counts add over-dispersion. Over-dispersion **raises** the null variance, so the true excess is smaller and the bound is conservative. The conclusion only gets stronger.
2. *The same-start β 1.28 is mechanical.* Agreed. It is used only as an upper bound on CSW's live effect.
3. *Selection in the 6 h baseline.* 695 legs have no 6 h quote; they are excluded from pass-through and kept in the replay with a null `move_6h_c`.
4. *Rest is computed from starter-universe appearances only.* Minor-league rehab starts are invisible, so some IL returns look like long layoffs (the more-than-60 bucket mixes those with season boundaries). This direction blurs, not inflates, the IL cell, and the cell is priced anyway.
5. *The total join uses date, runs and close-total keys.* Keys seen twice in SBR were dropped. The SBR close already passed the CLA-046 in-game-price filter, but the pooled over bias of −1.16 pts suggests a residual vig or shading effect, so residuals are reported net of it.
6. *Quote age is measured against the listed first pitch.* A rain delay inflates the age. Delayed games would then land in REQUOTE, which is the safe direction.
7. *Live findings are bounds, not a test on live Kalshi K prices.* There are no live MLB K prices on disk. P2 is the first real test.

---

## 11. Files

`research/claude_architect/reports/CLA-629_scripts/`: `README.md` (programs), `README_decode_path.md`, `k_path_decode_checks.txt`, `k_path_2026.jsonl`, `legs629_rest.jsonl`, `legs629_path.jsonl`, `g629_steam.jsonl`, `shadow_cla629_2026_replay.jsonl`, `csw629_live_sharp_gate.py` (unexecuted). Stakes: none. This brief recommends no dollar change to any ticket.
