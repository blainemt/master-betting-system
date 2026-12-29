# CLA-352 — Leg-selection rules: barrel % and pull-air-ball % vs park and wind (MLB-03)

Claude Architect, Worker 8. Written December 27, 2026, 6:25–7:00 PM PT. Research and specification only: no bets, no RFQs, no production code, no SQLite database opened, results from December 27, 2026 onward not opened (all data here are MLB games of 2023–2025).

Catalog row: `research/discovery/niche_micro_stats_catalog.md:99` (MLB-03). Earlier briefs on the same row: CLA-167 (walk-forward validation, null) and CLA-257 (prototype, null). This brief turns the topic into a rulebook for Kalshi protected combos and Dabble 16-leg slips.

---

## 1. Verdict

**This feature produces no rule that adds, removes or re-prices a leg.** The rulebook below has four parts: hygiene rules that restate the standing orders for MLB legs, inclusion thresholds for MLB tail totals (new, measured, wind-blind), shadow flags logged at $0, and a list of rules tested and rejected. Nothing changes on a live ticket, and MLB has no games until late March 2027.

What the new work in this session found:

1. **A wind-out veto on NO Over tail totals does not clear the bar.** On 15,972 walk-forward ceiling legs (3,993 games, 2024–2025), legs in games with 10+ mph blowing out hit 91.9% against 93.2% predicted; the rest hit 93.6% against 93.4%. The gap is 1.5 points with a date-clustered standard error of 1.2 (z −1.3). At the 95%+ rungs it disappears (96.1% against 96.2%).
2. **The wind classes are not ordered.** Light wind out (under 10 mph) is the best class for ceilings (+1.1 points, z +1.6) and closed roofs are nearly as bad as strong wind out (−1.0, z −1.1). That is what noise looks like.
3. **Choosing the rung by wind fails forward.** A rule that picks the smallest rung whose past hit rate reaches a target, separately for wind-out games, never chose a safer rung than the wind-blind rule and in 2 of 6 cells chose a tighter one, losing 2.2 to 2.6 points.
4. **The wind-out flag is partly a park label.** Oracle Park and the Oakland Coliseum supplied 30% of all flagged games (60% and 46% of their own games). At those two parks, ceilings fell short by 3.0 points without the flag and 1.8 with it.
5. **Games on the same slate are independent.** Same-date pair correlation of run residuals is 0.0005 ± 0.005 (39,206 pairs). No weather-cluster cap is needed.
6. **The flag cannot be known from yesterday.** A park flagged wind-out today is flagged tomorrow 31% of the time (22% outside the two Bay parks). Every wind number here uses the first-pitch observation, so it is an upper bound on what a pre-game rule could get.
7. **A useful by-product: wind-blind distance thresholds for MLB total legs.** A NO Over needs a strike 7+ runs above the close to hit 92%, 8+ for 94.5% and 9+ for 96%. The training-chosen rung met its target in 6 of 6 test cells. The placer has vetted floors for NHL, NBA and NFL totals and none for MLB.

**Decision for Blaine: none needed now.** If MLB tail totals are wanted on tickets in 2027, the thresholds in §5.2 are the starting config, and they need his yes first. The wind flags have no realistic path to the forward t ≥ 3.0 bar (§9), so I recommend closing MLB-03 as a selector and stopping further briefs on it until pitch-level Statcast is restored.

---

## 2. What was run and what was not

| Tag | Meaning |
|---|---|
| [R] | Run in this session with `jq` on the files listed in §11. Programs and outputs are in `CLA-352_scripts/` |
| [P] | Taken from an earlier brief (CLA-121, CLA-167, CLA-257), not re-run |
| [J] | My judgment. No data behind the number |
| [N] | Not run or not testable on disk |

- **Python was refused in this runner** (`python3 <script>` returned "requires approval"), and so was `jq -f`. All analysis ran as inline `jq`. The Python in §7 has not been executed.
- **No MLB Kalshi or Dabble total or batter legs exist on disk** (off-season) [P]. Every total leg here is synthetic: a strike at a fixed distance from the closing total, scored against a market-only model (`M0`, CLA-121) or a class base rate, not against a Kalshi ask.
- **Barrel % and pull-air % cannot be rebuilt at season scale.** One day of pitch-level Statcast is readable; there is no batter-game table [P]. The batter half of the topic stays untested.
- **Wind is the first-pitch label** from the Stats API schedule ("Out To CF", "In From LF" …), not a forecast.
- **Games:** 6,352 regular-season games with a closing total: 2,359 (2023), 2,344 (2024), 1,649 (2025, through August 16). Folds: train 2023 → test 2024; train 2023–2024 → test 2025.
- **Check:** the rebuilt `M0` fold means match the stored CLA-121 values exactly (ceilings 0.06652084 and 0.06605842; floors 2024 0.06076423) [R].

---

## 3. Feature definitions

| Feature | Definition | Available pre-game? |
|---|---|---|
| `barrel_b` | Batter barrels (Statcast `launch_speed_angle` = 6) ÷ batted balls, strictly earlier games, shrunk to the league rate with 100 pseudo-balls [P] | Yes, once Statcast is restored |
| `pull_air_b` | Pulled fly balls and line drives ÷ batted balls with coordinates, shrunk with 120 pseudo-balls. Pulled = spray angle past 15° to the batter's pull side [P] | Same |
| `w_cf`, `w_lat` | Wind speed projected on the home-plate-to-centre-field line and across it [P] | Needs a forecast and a park-orientation table; neither is on disk |
| `w_pull` | 0.866 × `w_cf` ∓ 0.5 × `w_lat` by batting side [P] | Same |
| `wo` (signed wind out) | +mph for an "Out To" label, −mph for "In From", 0 for cross winds, calm and closed roofs | First-pitch label only |
| `wind_class` | `roof`; `out10` (`wo` ≥ 10); `in10` (`wo` ≤ −10); `out_lt10`; `in_lt10`; `calm_cross` | Same |
| Rung `k` | NO Over leg: strike = floor(close + k) + 0.5. YES Over leg: strike = floor(close − k) + 0.5 | Yes |
| `M0` | CLA-121 market-only logit: rung intercept, close level, half-run close, over price | Yes |

---

## 4. Evidence [R]

### 4.1 Veto replay on walk-forward tail-total legs (test 2024 + 2025)

Ceilings are NO Over at k = 6 to 9; floors are YES Over at k = 5 to 7. "Flagged" is `out10` for ceilings and `in10` for floors. z is clustered by date.

| Legs kept | Group | Legs | Games | Hit | Predicted | Excess | z | Brier |
|---|---|---|---|---|---|---|---|---|
| Ceilings, all | Unflagged | 14,136 | 3,534 | 93.55% | 93.38% | +0.16 | +0.4 | 0.0597 |
| | Flagged | 1,836 | 459 | 91.88% | 93.24% | −1.35 | −1.2 | 0.0733 |
| Ceilings, predicted 90%+ | Unflagged | 12,090 | 3,534 | 94.29% | 94.31% | −0.02 | −0.1 | 0.0534 |
| | Flagged | 1,540 | 459 | 93.18% | 94.29% | −1.11 | −1.1 | 0.0630 |
| Ceilings, predicted 95%+ | Unflagged | 5,176 | 3,103 | 96.29% | 96.24% | +0.06 | +0.2 | 0.0357 |
| | Flagged | 645 | 388 | 96.12% | 96.23% | −0.11 | −0.1 | 0.0372 |
| Floors, all | Unflagged | 11,427 | 3,809 | 94.71% | 94.13% | +0.57 | +1.8 | 0.0487 |
| | Flagged | 552 | 184 | 92.75% | 94.61% | −1.86 | −1.2 | 0.0651 |
| Floors, predicted 90%+ | Unflagged | 9,647 | 3,809 | 95.94% | 95.45% | +0.49 | +1.7 | 0.0384 |
| | Flagged | 487 | 184 | 94.46% | 95.57% | −1.11 | −0.8 | 0.0519 |
| Floors, predicted 95%+ | Unflagged | 5,762 | 3,762 | 97.74% | 97.22% | +0.52 | +2.1 | 0.0220 |
| | Flagged | 301 | 183 | 96.01% | 97.26% | −1.25 | −0.9 | 0.0381 |

Flagged minus unflagged excess: ceilings −1.52 ± 1.19 (z −1.3) on all legs, −1.09 ± 1.06 at 90%+, −0.16 ± 1.03 at 95%+. Floors −2.43 ± 1.57 (z −1.5) on all legs, −1.60 ± 1.48 at 90%+, −1.77 ± 1.38 at 95%+.

By season: flagged ceilings fell short in both (−1.45 in 2024 on 271 games, −1.21 in 2025 on 188). Flagged floors were +0.60 in 2024 (102 games) and −4.93 in 2025 (82 games); 2025 carries the whole floor result. The floor baseline itself drifted (+1.45 in 2024, −0.68 in 2025 on unflagged legs), so the positive z on unflagged floors is model drift, not a finding.

A veto would raise the pool hit rate of ceilings from 93.36% to 93.55% (+0.19 points) and drop 11.5% of games.

### 4.2 All six wind classes

| Class | Ceilings: legs / hit / predicted / z | Floors: legs / hit / predicted / z |
|---|---|---|
| Out 10+ mph | 1,836 / 91.88% / 93.24% / −1.2 | 1,377 / 94.70% / 94.14% / +0.7 |
| Out under 10 | 3,428 / 94.31% / 93.24% / +1.6 | 2,571 / 95.37% / 93.78% / +2.7 |
| Calm or cross | 4,768 / 93.67% / 93.36% / +0.4 | 3,576 / 94.32% / 94.09% / +0.4 |
| In under 10 | 2,364 / 93.44% / 93.43% / 0.0 | 1,773 / 94.02% / 94.28% / −0.3 |
| In 10+ mph | 736 / 93.48% / 93.59% / −0.1 | 552 / 92.75% / 94.61% / −1.2 |
| Roof closed or dome | 2,840 / 92.54% / 93.51% / −1.1 | 2,130 / 95.12% / 94.50% / +1.0 |

Ceilings do not get safer when the wind blows in, and light wind out is the best ceiling class. The largest cell in the brief (floors in light wind out, z +2.7) was not a hypothesis and is the size expected from the number of cells looked at (§4.10).

### 4.3 Park against wind

| Cell (test 2024 + 2025) | Legs | Games | Hit | Predicted | Excess | z |
|---|---|---|---|---|---|---|
| Ceilings, wind out 10+, Oracle Park + Oakland Coliseum | 472 | 118 | 92.16% | 93.96% | −1.80 | −0.8 |
| Ceilings, wind out 10+, every other park | 1,364 | 341 | 91.79% | 92.99% | −1.20 | −0.9 |
| Ceilings, those two parks, no flag | 376 | 94 | 90.69% | 93.68% | −2.99 | −1.1 |
| Ceilings, wind out 15+ | 488 | 122 | 91.39% | 93.22% | −1.83 | −0.7 |
| Floors, wind in 10+, Wrigley Field | 90 | 30 | 92.22% | 95.40% | −3.18 | −0.8 |
| Floors, wind in 10+, every other park | 462 | 154 | 92.86% | 94.46% | −1.60 | −1.0 |
| Ceilings, 85°F+ outdoors | 2,104 | 526 | 92.02% | 92.81% | −0.80 | −0.7 |
| Ceilings, 55°F or colder | 956 | 239 | 94.14% | 93.77% | +0.37 | +0.3 |

No dose response from 10 to 15 mph beyond noise, no park list worth a veto, no temperature tier.

### 4.4 Rung-distance thresholds, wind-blind against wind-aware

Hit rate of NO Over at floor(close + k) + 0.5, one leg per game:

| Fold | Group | Games | k=5 | k=6 | k=7 | k=8 | k=9 |
|---|---|---|---|---|---|---|---|
| Train 2023 | All | 2,359 | 85.29% | 89.15% | 92.50% | 94.53% | 96.02% |
| Test 2024 | All | 2,344 | 86.82% | 90.15% | 92.36% | 94.84% | 96.59% |
| Test 2024 | Wind out 10+ | 271 | 83.76% | 87.45% | 90.04% | 93.73% | 95.94% |
| Train 2023–24 | All | 4,703 | 86.05% | 89.64% | 92.43% | 94.68% | 96.30% |
| Test 2025 | All | 1,649 | 86.78% | 89.69% | 92.60% | 94.48% | 95.94% |
| Test 2025 | Wind out 10+ | 188 | 87.77% | 89.89% | 90.96% | 92.02% | 95.21% |

Hit rate of YES Over at floor(close − k) + 0.5:

| Fold | Group | Games | k=5 | k=6 | k=7 |
|---|---|---|---|---|---|
| Train 2023 | All | 2,359 | 88.85% | 93.68% | 97.33% |
| Test 2024 | All | 2,344 | 91.25% | 96.03% | 98.72% |
| Test 2024 | Wind in 10+ | 102 | 91.18% | 96.08% | 97.06% |
| Train 2023–24 | All | 4,703 | 90.05% | 94.85% | 98.02% |
| Test 2025 | All | 1,649 | 88.96% | 94.24% | 97.57% |
| Test 2025 | Wind in 10+ | 82 | 84.15% | 89.02% | 97.56% |

**Rule test: smallest rung whose training hit rate reaches the target.**

| Leg | Target | Season | Rung, blind / aware | Test hit, all games (blind) | Flagged games: blind / aware |
|---|---|---|---|---|---|
| NO Over | 90% | 2024 | 7 / 6 | 92.36% | 90.04% / 87.45% |
| NO Over | 90% | 2025 | 7 / 7 | 92.60% | 90.96% / 90.96% |
| NO Over | 93% | 2024 | 8 / 8 | 94.84% | 93.73% / 93.73% |
| NO Over | 93% | 2025 | 8 / 8 | 94.48% | 92.02% / 92.02% |
| NO Over | 95% | 2024 | 9 / 8 | 96.59% | 95.94% / 93.73% |
| NO Over | 95% | 2025 | 9 / 9 | 95.94% | 95.21% / 95.21% |
| YES Over | 90% | 2024 | 6 / 6 | 96.03% | 96.08% / 96.08% |
| YES Over | 90% | 2025 | 5 / 6 | 88.96% | 84.15% / 89.02% |
| YES Over | 93% | 2024, 2025 | 6 / 6 | 96.03%, 94.24% | 96.08%, 89.02% |
| YES Over | 95% | 2024, 2025 | 7 / 7 | 98.72%, 97.57% | 97.06%, 97.56% |

- The wind-blind NO Over rule met its target in all six test cells. The wind-aware rule moved the rung twice, both times to a tighter rung, because the 2023 wind-out sample happened to look safe.
- The wind-blind YES Over rule missed once (k = 5 in 2025: 88.96% against a 90% target). k = 6 held in both seasons.
- Using the wind-out class rate as a probability on the same k = 7 leg, instead of the all-games rate, improved Brier on flagged games by 0.0002 in each season (0.0903 → 0.0900 on 271 games; 0.0825 → 0.0822 on 188), each within about one standard error.
- On the k = 7 leg across both test seasons, `M0` scored Brier 0.0695 against 0.0697 for the plain class rate (3,993 games; 92.46% hit, 92.72% predicted). The close-conditional model is the better probability; the k table is the guard.

Three seasons pooled, wind-out minus the rest on ceilings: −0.2 points at k = 6, −1.7 ± 1.2 at k = 7, −0.9 ± 0.9 at k = 8, −0.3 ± 0.8 at k = 9. With 2023 included (where the sign was mixed) the gap at the 94%+ rungs is under one point.

### 4.5 Absolute strikes do not work as a guard for NO Over

Three seasons, 6,352 games, descriptive.

| NO Over | All | 2023 / 2024 / 2025 | Close ≤ 8 (2,479) | Close 8.5–9 (2,823) | Close > 9 (1,050) | Strike 6+ above close | Under 6 above |
|---|---|---|---|---|---|---|---|
| 13.5 | 85.19% | 83.59 / 86.48 / 85.63 | 89.31% | 85.30% | 75.14% | 90.29% (1,380) | 83.77% (4,972) |
| 14.5 | 88.57% | 87.03 / 89.80 / 89.02 | 92.21% | 88.59% | 79.90% | 90.89% (4,215) | 84.00% (2,137) |
| 15.5 | 91.50% | 90.46 / 92.24 / 91.93 | 94.39% | 91.60% | 84.38% | 92.34% (5,888) | 80.82% (464) |
| 16.5 | 93.72% | 92.84 / 94.54 / 93.81 | 96.01% | 93.91% | 87.81% | 94.08% (6,178) | 81.03% (174) |

The same strike is 94% at a low close and 84% at a high one. Distance from the close sets the hit rate, so an "Over 15.5+" floor of the kind used for NHL would be unsafe at Coors-type closes.

| YES Over | All | 2023 / 2024 / 2025 | Wind in 10+ (289) | Close ≤ 7.5 (1,380) | Close ≥ 8 (4,972) |
|---|---|---|---|---|---|
| 2.5 | 95.81% | 95.59 / 96.76 / 94.78 | 94.12% | 94.20% | 96.26% |
| 3.5 | 90.03% | 90.38 / 90.66 / 88.66 | 87.54% | 86.38% | 91.05% |
| 4.5 | 85.23% | 86.48 / 85.37 / 83.26 | 79.93% | 80.58% | 86.52% |

### 4.6 Right-tail team breakouts (either team scores 10+)

Base rate by closing-total bucket from earlier seasons, tested on 2024 + 2025: 13.25% of 3,993 games against 13.94% predicted.

| Class | Games | 10+ run game | Predicted | Excess | z |
|---|---|---|---|---|---|
| Wind out 10+ | 459 | 15.90% | 14.26% | +1.65 | +1.0 |
| Wind in 10+ | 184 | 10.33% | 12.85% | −2.53 | −1.1 |
| Out under 10 | 857 | 12.84% | 14.64% | −1.80 | −1.6 |
| Roof | 710 | 13.24% | 13.14% | +0.10 | +0.1 |

The signs are the physical ones for the two strong-wind classes and each is about one standard error. Light wind out goes the other way. Shadow flag only.

### 4.7 Dependence between games

| Pair set | Pairs | Correlation | SE |
|---|---|---|---|
| Same date, run residual (total − close, season-centred; SD 4.41 runs) | 39,206 | +0.0005 | 0.0052 |
| Same date, both outdoors | 26,068 | +0.0007 | 0.0069 |
| Same date, both wind out 10+ | 542 | +0.064 | 0.036 |
| Same date, both wind in 10+ | 95 | −0.19 | 0.10 |
| Same date, wind out 10+ × wind in 10+ | 335 | +0.04 | 0.08 |
| Same date, k = 7 ceiling busts against `M0` | 24,346 | +0.0116 | 0.0067 |
| Same date, k = 7 busts, both wind out 10+ | 397 | +0.032 | 0.054 |
| Same date, k = 5 floor misses against `M0` | 24,346 | +0.0065 | 0.0060 |
| Same park, consecutive days, run residual | 4,813 | +0.006 | 0.014 |
| Same park, consecutive days, both wind out 10+ | 170 | −0.03 | 0.08 |

- Cross-game legs on a slate are independent to within half a point of correlation. A correlation of 0.0116 across a 12.6-game slate inflates a date-clustered standard error by 6.5%; it does not change a ticket price.
- Two wind-out games on one slate show +0.06 ± 0.04 on runs and nothing on the tail events. Not enough to cap.
- Same game: nested strikes are fully dependent. A NO Over and a YES Over on one game both hit with probability 1 − a − b exactly (a, b = bust and miss probabilities), which is ab below the independent product: 0.4 point at a = 7%, b = 5%.
- Same-game batter legs: no batter-game table, so not measurable [N].
- Doubleheaders: one pair in the table; no estimate.

### 4.8 How often the flags fire

| | 2023 | 2024 | 2025 |
|---|---|---|---|
| Wind out 10+ | 9.5% | 11.6% | 11.4% |
| Wind in 10+ | 4.5% | 4.4% | 5.0% |
| Wind out 15+ / in 15+ | 3.0% / 0.8% | 2.9% / 0.7% | 3.3% / 0.6% |
| Roof closed or dome | 18.8% | 19.1% | 15.9% |

- 506 slate dates, 12.6 games on average; 49 dates had fewer than 8 games.
- Wind-out games per date: none on 29% of dates, one on 34%, two on 21%, three or more on 16% (maximum 8). Wind-in: none on 58%, one on 29%, two or more on 12%.
- Wind-out games were a quarter or more of the slate on 52 dates (10%).
- By month, wind out 10+: April 16.1%, May 11.7%, June 11.1%, July 8.6%, August 8.3%, September 7.0%.
- By park, wind out 10+: Oracle Park 59.7%, Oakland Coliseum 46.2% (not an MLB park since 2025), PNC Park 24.0%, Citizens Bank Park 20.9%, Citi Field 17.8%. Wind in 10+: Wrigley Field 21.7%, Comerica Park 12.2%, Yankee Stadium 11.6%, Citizens Bank Park 10.9%. Never flagged: Chase Field, Globe Life Field, Minute Maid Park, Tropicana Field.

A veto would never empty a slate. It would mostly remove San Francisco home games.

### 4.9 Can the flag be known before the bet?

Same park on consecutive days (4,813 pairs): wind out 10+ follows wind out 10+ 30.7% of the time (553 pairs; base rate 10.3%), and 21.9% outside the two Bay parks (379 pairs). Any wind out follows 59.3% of the time. Wind in 10+ follows itself 17.6% of the time (216 pairs; base 4.3%). Signed wind correlates 0.30 day to day. A pre-game rule needs a same-day forecast with bearings and a park-orientation table; neither is on disk [P]. Until a forecast feed exists every wind row is tagged `WX_OBSERVED_NOT_FORECAST` and may not be scored for promotion.

### 4.10 Count of looks

This brief looked at about 93 cells: 8 flag-by-threshold cells and 12 wind-class cells (§4.1–4.2), 36 rung cells (§4.4), 20 park, team and temperature cells (§4.3, §4.6), 17 dependence cells (§4.7, §4.9). The two primary cells (wind out on ceilings, wind in on floors) were fixed in CLA-167 and CLA-257 and are already counted there; this brief adds no new primary hypothesis and about 91 secondary looks for the multiple-testing ledger. Largest secondary |z|: 2.7, on a cell nobody predicted. With 93 looks, four or five at |z| ≥ 2 are expected by chance; there were two distinct ones (the other is baseline drift on unflagged floors).

---

## 5. The rulebook

Status column: **ENFORCE** = already a standing order or placer behaviour, restated for MLB. **CONFIG** = measured here, wind-blind, needs Blaine's yes before it touches a live ticket. **SHADOW** = logged at $0. **REJECT** = tested, do not build.

### 5.1 Hygiene (all Kalshi tickets)

| ID | Rule | Status |
|---|---|---|
| H1 | Protected Picks stays on for every ticket. A YES player prop on an MLB batter or pitcher is eligible only as a `*PROT` market. If no `*PROT` market exists for that player and stat, skip the leg; do not use the plain series | ENFORCE |
| H2 | No batter NO ceilings on live tickets (NO home run, NO total bases N+), whatever the barrel, pull-air, park or wind reading. The placer already drops player NO ceilings. MLB-03 cannot rescue one | ENFORCE |
| H3 | Safest rung. If the safest eligible strike on a game or player is at its reuse cap, take a different game or player. Never move to a tighter strike on the same one | ENFORCE |
| H4 | The probability of any MLB leg is min(model, Kalshi mid). Barrel, pull-air, park and wind terms never raise it | ENFORCE |
| H5 | One total or team-total NO per game (placer pre-flight). Nested strikes never stack. A NO Over plus a YES Over on one game is priced as 1 − a − b | ENFORCE |
| H6 | No MLB batter YES leg is treated as a protected floor on the strength of barrel rate. Batter YES legs do not reach 85% (home run about 10%, 2+ total bases about 33%) [P] | ENFORCE |

### 5.2 Inclusion thresholds for MLB total legs (wind-blind)

Tier of a leg = the lowest of three tiers: the k-table tier, the model tier (`M0` or its successor), and the Kalshi mid tier.

| ID | Leg | 90% tier | 93% tier | 95% tier | Evidence |
|---|---|---|---|---|---|
| I1 | NO Over, strike = floor(close + k) + 0.5 | k ≥ 7 | k ≥ 8 | k ≥ 9 | Test hit 92.4% / 92.6%, 94.8% / 94.5%, 96.6% / 95.9% (2024 / 2025) |
| I2 | YES Over, strike = floor(close − k) + 0.5 | k ≥ 6 | k ≥ 6 | k ≥ 7 | Test hit 96.0% / 94.2% and 98.7% / 97.6%. k = 5 missed 90% in 2025 |
| I3 | No absolute-strike floor for NO Over | – | – | – | Over 15.5 is 94% at closes ≤ 8 and 84% above 9 |
| I4 | NO Over at k ≤ 6 is never a 90% leg | – | – | – | 89.2% to 90.2% in every fold |

Status: CONFIG. At a typical close of 8.5 these are NO Over 15.5, 16.5 and 17.5, and YES Over 2.5 and 1.5. Whether Kalshi lists MLB strikes that far out is unknown until the 2027 board opens [N]. If it does not, MLB has no 90%+ total NO leg and the booster slot goes to another sport.

### 5.3 Shadow flags ($0, annotation only)

| ID | Flag | Fires on | Shadow output | History |
|---|---|---|---|---|
| S1 | `MLB03_WIND_OUT_CEIL` | NO Over and team-total NO legs, open air, forecast wind-out component ≥ 10 mph | Annotation. Probability unchanged | 91.9% hit against 93.2% predicted, 459 games, z −1.2 |
| S2 | `MLB03_WIND_IN_FLOOR` | YES Over legs, forecast wind-in ≥ 10 mph | Shadow miss logit + 0.126 × min(mph, 15) / 10 [P] | 92.8% against 94.6%, 184 games, z −1.2; 2025 only |
| S3 | `MLB03_TEAM10_WIND_OUT` | Team-total NO at 9.5 or higher, wind out ≥ 10 mph | Annotation | 10+ run games 15.9% against 14.3%, 459 games, z +1.0 |
| S4 | `MLB03_PULLAIR_WIND_OUT` / `_IN` | Research rows for batter home-run and total-bases legs [P] | Annotation in the CLA-257 feed | Untested; needs Statcast |
| S5 | `MLB03_SHADOW_PREFERRED` | Two eligible total legs in the same tier with mids within 1c, one flagged | Logs which one the flag would have picked | New |

### 5.4 Rejected

| ID | Rule | Why |
|---|---|---|
| X1 | Pick the rung by wind class | Chose a tighter rung in 2 of 6 cells, lost 2.2–2.6 points (§4.4) |
| X2 | Barrel × park or barrel × wind composite on totals | Null in three studies; power × park made ceilings worse [P] |
| X3 | Temperature tiers | −0.8 and +0.4 points, z under 1 (§4.3) |
| X4 | Park veto lists | The two Bay parks fell short with and without the flag (§4.3) |
| X5 | Absolute-strike floors for NO Over | §4.5 |
| X6 | Prefer NO Over when the wind blows in | Wind-in ceilings: −0.1 point (§4.2) |
| X7 | Weather-cluster leg caps | Same-date correlation 0.0005 ± 0.005 (§4.7) |
| X8 | Rank Dabble batter legs by barrel or pull-air rate | No row-level evidence; the one model that added these terms got worse [P] |

### 5.5 Exposure and independence

| ID | Rule | Status |
|---|---|---|
| E1 | Legs on different MLB games multiply as independent. No cap on the number of MLB games on a ticket for dependence reasons. No per-game leg cap is added (standing rule 7) | ENFORCE |
| E2 | Legs on the same game: totals are nested (H5). Batter legs sharing a team-game are assumed dependent; the lint warns at three or more and does not block [J] | SHADOW |
| E3 | Cross-ticket reuse. An MLB total leg follows the existing reuse cap for non-lock legs. A flagged leg (S1–S3) is logged with the tickets and dollars riding on it | ENFORCE + SHADOW |
| E4 | Shadow recommendation: a flagged total leg on at most one ticket of a wave [J] | SHADOW |
| E5 | No multi-day rule. Run residuals at one park on consecutive days correlate 0.006 ± 0.014 | – |

Dollar view of E3 and E4 for a five-ticket wave at $2.50 a ticket ($12.50): a 90%-tier leg busts 7.4% of the time. On all five tickets it costs 0.074 × $12.50 = $0.93 of stake per wave in expectation and, more to the point, kills the whole wave at once. On two tickets it puts $5.00 at risk; on one, $2.50.

### 5.6 The four ladders

| Ladder | MLB total legs allowed | Notes |
|---|---|---|
| 100x | 93% and 95% tiers | Anchors come from other classes; a total leg is a booster |
| 250x | 93% and 95% tiers | Same |
| 500x | 90%, 93% and 95% tiers | A 90%-tier leg only when the mid is also 90c+ |
| 1000x | 90%, 93% and 95% tiers | The top rung takes every eligible leg (placer wave build); flagged legs are logged, not removed |

The flag does not change any ladder today. Swapping one flagged ceiling for an unflagged one would be worth a factor 0.9355 / 0.9188 = 1.018 on a ticket's hit chance if the effect were real: on a $2.50 ticket paying 250x ($625) with a 0.40% hit chance, about $0.05.

### 5.7 Dabble 16-leg slips

| ID | Rule | Status |
|---|---|---|
| D1 | Exactly 16 legs. No MLB-03 rule adds or removes a leg | ENFORCE |
| D2 | Batter legs are not chosen or ranked by barrel %, pull-air %, park or wind (X8) | ENFORCE |
| D3 | If the slip carries an MLB total or alternate total, use the §5.2 k thresholds | CONFIG |
| D4 | Copy the MLB-03 flags beside each MLB leg; warn at three or more batter legs from one team-game [J] | SHADOW |
| D5 | Finalize MLB legs after lineups and roof status are posted, as NHL slips wait for goalies [J] | CONFIG |

### 5.8 Pre-bet audit and post-mortem

Pre-bet checks per MLB leg: `asof_ok` (features end before the slate date); `wx_source` is a forecast, or the row is tagged `WX_OBSERVED_NOT_FORECAST`; roof state known; tier computed from all three sources; H1, H2 and H5 pass; H3 replacement was a different game or player. A failed hygiene check blocks the leg. A flag never blocks.

Post-mortem tags per graded leg: `CEIL_BUST_FLAGGED`, `CEIL_BUST_UNFLAGGED`, `FLOOR_MISS_FLAGGED`, `FLOOR_MISS_UNFLAGGED`, `WIND_FORECAST_MISS_5MPH`, `ROOF_STATE_CHANGED`, `TIER_SOURCE_DISAGREE` (model and k-table tiers differ by two or more).

---

## 6. Worked examples (real 2025 games, from `shadow_rules_2025.jsonl`) [R]

**1. Yankee Stadium, March 27, 2025. Close 8, over priced 47.8%, wind out 17 mph at first pitch, 48°F.**
NO Over 15.5 is k = 7: k-table tier 90% (class rate 92.4%), `M0` 95.3%. Tier = 90% unless the mid is lower. `MLB03_WIND_OUT_CEIL` fires; action is log only. NO Over 14.5 (k = 6) is rejected by I4 although `M0` rates it 93.5%: the row is tagged `TIER_SOURCE_DISAGREE`. Final total 6; every ceiling hit.

**2. Wrigley Field, April 5, 2025. Close 6.5, wind in 10 mph, 49°F.**
YES Over 1.5 is k = 5. `M0` rates it 96.3%, but I2 needs k ≥ 6, and the next strike down (0.5) is unlikely to be listed. No floor leg comes from this game; by H3 the builder takes a different game. `MLB03_WIND_IN_FLOOR` fires: shadow miss probability moves from 3.73% to 4.21%. Final total 8.

**3. A slate with three wind-out games (16% of dates), 13 games, a five-ticket wave at $2.50.**
Ten unflagged games supply total legs under I1. The three flagged games stay eligible; each flagged leg is logged with its tickets and dollars. Under shadow rule E4 each would sit on one ticket ($2.50 at risk) instead of five ($12.50). Live tickets are built as today.

**4. A Dabble slip with five MLB batter legs, three of them Giants hitters at Oracle Park with wind out 12 mph.**
The slip stays at 16 legs. No leg is added or dropped for barrel rate or wind (D2). The lint writes one warning: three batter legs share a team-game (D4). The rows carry `MLB03_WIND_OUT_CEIL` for the game and null batter fields until Statcast is restored.

**5. A star slugger, barrel rate in the top tenth, hitter's park, wind out.**
YES home run is roughly a 15% leg, not a floor (H6). NO home run is a player NO ceiling and is dropped (H2). A `*PROT` YES leg on him, if Kalshi lists one, is priced at min(model, mid) and gets no credit for barrel rate (H4). MLB-03 changes nothing.

---

## 7. Prototype

The executed version of the total-leg rules is `jq` stage R (§11), which wrote `shadow_rules_2025.jsonl` and reproduces the §4.4 test numbers exactly (for example 92.60% on 1,649 k = 7 legs and 90.96% on the 188 flagged ones). The Python below is the same logic for the builder side. **Not executed.**

```python
K_TIERS_NO_OVER = {7: "T90", 8: "T93", 9: "T95"}      # I1
K_TIERS_YES_OVER = {6: "T93", 7: "T95"}               # I2 (k=6 also serves T90)
ORDER = ["NONE", "T85", "T90", "T93", "T95"]

def tier_of(p):
    return "T95" if p >= .95 else "T93" if p >= .93 else "T90" if p >= .90 else "T85" if p >= .85 else "NONE"

def k_of(leg_class, strike, close):
    import math
    if leg_class == "TOTAL_NO_OVER":      # strike = floor(close + k) + 0.5
        return math.ceil(strike - 0.5 - close)
    return math.floor(close - (strike - 0.5)) # strike = floor(close - k) + 0.5

def k_tier(leg_class, k):
    table = K_TIERS_NO_OVER if leg_class == "TOTAL_NO_OVER" else K_TIERS_YES_OVER
    best = "NONE"
    for kk, t in sorted(table.items()):
        if k >= kk:
            best = t
    return best

def wind_class(roof_closed, wo_mph):
    if roof_closed: return "roof"
    if wo_mph >= 10: return "out10"
    if wo_mph <= -10: return "in10"
    return "out_lt10" if wo_mph > 0 else "in_lt10" if wo_mph < 0 else "calm_cross"

def rule_row(leg, game, p_model, mid):
    """leg: {leg_class, strike, side, is_player_prop, is_prot}; game: {close, roof_closed, wo_mph, wx_source}"""
    flags, block = [], []
    if leg.get("is_player_prop"):
        if leg["side"] == "yes" and not leg.get("is_prot"): block.append("H1_NOT_PROT")
        if leg["side"] == "no": block.append("H2_PLAYER_NO_CEILING")
        return {"tier": "NONE" if block else tier_of(min(p_model, mid)), "flags": flags, "block": block}
    k = k_of(leg["leg_class"], leg["strike"], game["close"])
    tiers = [k_tier(leg["leg_class"], k), tier_of(p_model), tier_of(mid)]
    tier = min(tiers, key=ORDER.index)
    if abs(ORDER.index(tiers[0]) - ORDER.index(tiers[1])) >= 2: flags.append("TIER_SOURCE_DISAGREE")
    wc = wind_class(game["roof_closed"], game["wo_mph"])
    if leg["leg_class"] == "TOTAL_NO_OVER" and wc == "out10": flags.append("MLB03_WIND_OUT_CEIL")
    if leg["leg_class"] == "TOTAL_YES_OVER" and wc == "in10": flags.append("MLB03_WIND_IN_FLOOR")
    if game["wx_source"] != "forecast": flags.append("WX_OBSERVED_NOT_FORECAST")
    return {"k": k, "tier": tier, "p_leg": min(p_model, mid), "wind_class": wc,
            "flags": flags, "block": block, "action": "LOG_ONLY", "dollars_changed": 0}

def wave_exposure(tickets):
    """tickets: [{label, stake, legs:[{ticker, game_id, flags}]}] -> dollars riding on each flagged leg"""
    out = {}
    for t in tickets:
        for l in t["legs"]:
            if any(f.startswith("MLB03_") for f in l.get("flags", [])):
                e = out.setdefault(l["ticker"], {"tickets": 0, "dollars": 0.0})
                e["tickets"] += 1; e["dollars"] += t["stake"]
    return out
```

Unit checks to run first when Python is available: `k_of("TOTAL_NO_OVER", 15.5, 8.5) == 7`, `k_of("TOTAL_NO_OVER", 15.5, 8) == 7`, `k_of("TOTAL_YES_OVER", 2.5, 8.5) == 6`, `k_of("TOTAL_YES_OVER", 1.5, 6.5) == 5`; the Yankee Stadium row returns tier T90 with one MLB-03 flag; the Wrigley row returns `NONE`.

---

## 8. Shadow-output schema `cla352.mlb03.rules.v1`

One JSONL row per game per slate, written before first pitch. It extends the CLA-257 feed (`cla257.mlb03.v1`), which keeps the batter rows.

| Field | Type | Notes |
|---|---|---|
| `schema`, `row_type`, `sport` | string | `cla352.mlb03.rules.v1`, `game`, `mlb` |
| `slate_date`, `game_pk`, `venue`, `first_pitch_utc` | | |
| `roof` | bool | Closed roof or dome |
| `wx_source` | string | `forecast` or `observed_first_pitch_label` |
| `wind_out_mph`, `wind_class`, `temp_f` | | §3 |
| `close_total`, `close_over_prob` | number | At the build time, not the close, once live |
| `asof_train_max_season` | int | Last season in the class-rate table |
| `legs[]` | array | `leg_class`, `strike`, `k`, `p_class`, `p_m0`, `mid`, `tier`, `flags[]`, `block[]`, `action`, `graded_hit` |
| `exposure` | object | Per flagged leg: tickets and dollars in the wave |
| `protected_picks_required` | bool | Always true |
| `dollars_changed` | number | Always 0 while in shadow |

Example row: any line of `CLA-352_scripts/shadow_rules_2025.jsonl` (1,649 games; `mid`, `block` and `exposure` are absent there because no Kalshi board exists for those dates).

---

## 9. Promotion and kill criteria

**Bar (Blaine, December 27):** forward out-of-sample t ≥ 3.0 with date clustering, every tested version in the multiple-testing ledger, paper test on single contracts, then his yes.

| Item | Promote when | Kill when |
|---|---|---|
| I1–I4 distance thresholds | Kalshi lists the strikes; 300+ forward legs per tier hit within 2 points of the tier; mid-anchored Brier no worse than the mid alone | A tier runs 3+ points under its label after 300 legs |
| S1 wind out on ceilings | t ≥ 3.0 on forecast-sourced rows, same sign in two seasons | End of 2027: excess shortfall under 0.5 point on about 280 flagged games → drop the flag |
| S2 wind in on floors | Same bar | End of 2028: under 0.5 point on about 220 flagged games |
| S3 team 10+ runs | Same bar | End of 2027 with S1 |
| S4 batter pull-air × wind | The CLA-167 §8.3 test on restored Statcast, then the same bar | If the restored-seasons test shows under 1.0 point |

**The wind flags have no realistic path to the bar.** A 1.35-point shortfall on a 93% leg (SD 0.255 per game) needs a standard error of 0.45 points for t = 3, which is about 3,200 flagged games. The flag fires on about 280 games a season, so that is eleven seasons. On run residuals it is no better: a 0.25-run effect against an SD of 4.41 runs needs about 2,800 games. I recommend treating S1–S3 as bookkeeping and not queueing further MLB-03 briefs until S4's data exists.

**One cheap test that is possible:** 28,034 real 2026 Kalshi strikeout legs with quotes are on disk (`CLA-256_scripts/k_legs_2026.jsonl`), but the 2026 schedule with weather is not cached. Pulling it (one Stats API schedule call per month) would allow the first test of any wind flag against real Kalshi mids. Wind is not expected to move strikeouts much, so this is a control more than a lead.

---

## 10. Limits

- Synthetic legs against a market-only model. No Kalshi ask, spread or fill is involved; nothing here is an EV claim.
- Wind is observed at first pitch. A forecast is noisier, so every wind effect would shrink.
- The 2025 fold ends August 16. Oakland Coliseum is in the 2023–2024 data and is no longer a venue.
- The floor baseline drifts by season (+1.45, −0.68 points); floor cells are read as flagged-minus-unflagged within season.
- Batter-level barrel and pull-air rates, same-game batter dependence, park home-run factors by batting side and forecast bearings are all absent from disk.
- Dollar figures in §5.5 and §5.6 are arithmetic illustrations, not measured returns.
- The Python in §7 was not executed. `M0` and the k-table disagree on some integer-close legs (example 1); the rule takes the lower tier and logs the disagreement.

---

## 11. Files

All under `research/claude_architect/reports/CLA-352_scripts/`.

| File | Contents |
|---|---|
| `README.md` | How each stage was run and what it reads |
| `g352.jsonl` | 6,352 games: wind class, close, final total, `M0` bust and miss probabilities by rung (2024–2025) |
| `stage1_games.jq`, `stage_a_rule_replay.jq`, `stage_b_dependence.jq`, `stage_c_capacity.jq`, `stage_d_rungs.jq`, `stage_e_park_split.jq`, `stage_f_absolute_strikes.jq`, `stage_r_shadow_rows.jq` | The programs, run inline (`jq -f` is refused in this runner) |
| `res_a_rule_replay.jsonl` | §4.1, §4.2 |
| `res_b_dependence.json` | §4.7, §4.9 |
| `res_c_capacity.json` | §4.8 |
| `res_d_rungs.jsonl` | §4.4 |
| `res_e_park_split.json` | §4.3, §4.6 |
| `res_f_absolute_strikes.jsonl` | §4.5 |
| `shadow_rules_2025.jsonl` | 1,649 example rows in the §8 schema, with graded results |

Read, not modified: `research/discovery/niche_micro_stats_catalog.md`; CLA-121, CLA-167 and CLA-257 reports and extracts (`CLA-121_scripts/feat.jsonl`, `wf_ceiling.json`, `wf_floor.json`; `CLA-257_scripts/gw.jsonl`, `wf257.jsonl`); `research/live_snipe/FAST_PARLAY_PLACER.md`; `BLAINE_STANDING_ORDERS.md`.
