# CLA-631 — Live and sharp-market integration: barrel % and pull-air-ball % vs park and wind (catalog row MLB-03)

Claude Architect, worker 5. Written 2026-12-28, 5:47–6:30 AM PT. Research, spec and prototype only. No bet placed, no RFQ, no production file edited, no daemon touched, no SQLite database opened, no commit or push. The newest game read is 2025-08-16, so the sealed Dec 27, 2026+ holdout was never touched. Personas: Devon built the tests, Maya's red-team is §10.

This is the seventh brief on MLB-03, after CLA-167 (walk-forward), CLA-257 (prototype), CLA-352 (leg rules), CLA-446 (post-mortem), CLA-497 (follow-through) and CLA-538 (cross-sport transfer). All six found nothing at team level beyond the closing total. This brief asks a different question: **how much of the weather effect the market absorbs between the open and the close, whether steam or live in-game state leaves anything over, and how a weather or steam gate should be timed.**

---

## 0. Bottom line

1. **Sharp books absorb about half of the weather effect between the open and the close, and the close leaves nothing you can use.** On 5,298 open-air games (2023–2025):
   - Runs over the **open** rise +0.019 per mph of wind blowing out (t 2.1) and +0.015 per °F (t 2.8).
   - The **open-to-close move** follows the weather: +0.0086 runs per mph (t 9.4) and +0.0071 per °F (t 12.0), with the same sign in all three seasons. That is 45% of the wind effect and 49% of the heat effect.
   - Runs over the **close**: +0.0105 per mph (t 1.2) and +0.0075 per °F (t 1.4). At 15 mph out that is +0.16 runs, about 0.3 points on a close+8 ceiling leg. This cannot be detected in our samples and is not a gate.
2. **A stale close is not a hazard.** When the total did not move from open to close, the wind slope on the close residual is 0.0000 ± 0.0126 per mph (3,542 games). The leftover weather effect sits in games where the line *did* move with the wind (+0.019 ± 0.015). So "the line never moved despite the wind" is not a veto signal.
3. **Live end-of-5 re-price: wind adds nothing.** NO Over live legs priced from an empirical late-run distribution by close band are calibrated: 94.77% hit against 94.81% predicted (20,772 legs, 4,011 games, game-clustered z −0.13, Brier 0.0483). No wind class moves this beyond |z| 1.3. Wind out 10+ with a hot first five innings (early runs ≥ 1.5 over pace) went 92.7% against 94.2% (603 legs, 145 games, z −0.8). Within-game wind persistence is not a live edge.
4. **New shadow lead (not a wind lead): big upward steam is under-absorbed.** When the close moved up 1+ run from the open (215 games, 9.6 mean close):
   - The final total beat the close by +0.62 runs more than games in the same close band. The sign held in all three seasons (+0.64, +0.93, +1.46 against flat-line games at +0.57, +0.47, +0.08).
   - YES Over at floor(close − 6) + 0.5 (F6): 125 of 127 hit (98.4%), against 92.2% for close-band-matched control legs (z 2.6). F5 went 93.7% against 86.4% (z 2.4).
   - A one-parameter tilt fitted on either season lowered the other season's Brier: 0.0220 → 0.0180 and 0.0155 → 0.0134.
   - 44% of these games have strong weather (wind out 10+ mph or 85 °F+), against 22% of all games. The ceiling shortfall sits in that weather subset: close+9 went 91.1% on 56 legs against about 96.3% (z −2.1). The weather subset with no steam is fine.
   - Not promotable. It does not survive Holm across the 163 looks in this brief (needs z ≈ 3.6). It is logged as shadow lead **S631-1** at $0.
5. **The batter-level legs are still blocked.** Pull-air × crosswind on batter legs (*PROT YES floors, home-run NO) needs pitch-level Statcast with spray coordinates. That data is still archived, so this brief has no batter test. MLB lineup and injury-news timestamps are not on disk either (no `data/raw/*mlb*` directory), so the news half of the brief is spec only (§5).
6. **What changes for live tickets: nothing.** The MLB season is closed until late March 2027. The placer has no vetted MLB game-total floors, and the CLA-352 distance thresholds stay the starting pregame config if Blaine ever approves MLB tail totals.

---

## 1. Data, scope and constraints

| Source | Rows used | What it gives |
|---|---:|---|
| `CLA-352_scripts/g352.jsonl` + `CLA-497_scripts/g497_rescued_ath.jsonl` | 6,476 games | first-pitch wind class, signed wind out `wo`, roof, temperature, close total `tl` and over price `tp`, final total, CLA-121 market-only tail probabilities (2024–2025) |
| `CLA-046_scripts/sbr_games.jsonl` | joined 6,476 of 6,476 | SBR **open** total `tol` and price, per-book closing totals |
| `CLA-121_scripts/ls.jsonl` | 6,474 with line scores | runs in innings 1–5 per side (live state at end of 5) |
| `CLA-257_scripts/gw.jsonl` | 6,476 | wind projected onto the centre-field line `w_cf` and sideways `w_lat` |

Joined table: `CLA-631_scripts/j631.jsonl` (README pass 1). Seasons: 2023 (2,359 games), 2024 (2,342), 2025 (1,773, ending 2025-08-16, the SBR scrape's end). 5,298 open-air games.

**What is not available.**
- **The Odds API 5-minute MLB path.** The odds parquet is zstd-compressed and unreadable with the tools allowed here. SBR gives two snapshots, open and close. "Steam" in this brief therefore means open-to-close, and the timing curve inside the day is not measured.
- **Wind forecasts.** The wind label is the first-pitch observation, so every result here is an upper bound on what a forecast-based gate could do.
- **Pitch-level Statcast, MLB lineups and injury timestamps** are not on disk.
- **2026 MLB weather.** It has not been pulled, so the 2026 Kalshi strikeout legs (`CLA-446_scripts/k_park_2026.jsonl`) cannot be scored against wind.

**Tools.** `python3 -c` needed approval, so everything ran as inline `jq`: date-clustered OLS, empirical CDFs, and bisection for logit tilts. Every program is in `CLA-631_scripts/README.md`.

**Sports scope.** MLB is the topic. §9 covers transfer to the other five core sports. No soccer, tennis or UFC.

---

## 2. What was already known (do not re-derive)

- At team level, barrel, power and park × wind tilts are null against the closing total (CLA-167, CLA-032, FBQ-530). The one unconfirmed lead was wind in at 10+ mph on floors (z 1.4).
- Wind toward a batter's pull line = 0.866 × centre-field wind ∓ 0.5 × sideways wind. The only new information MLB-03 can add over the specialist batter model is batting side × signed sideways wind (CLA-257).
- Wind-blind distance thresholds for MLB totals held forward: NO Over at floor(close + k) + 0.5 needs k = 7 / 8 / 9 for about 92 / 94.5 / 96%, and YES Over needs k ≥ 6. A wind-out veto and wind-aware rung choice both fail (CLA-352).
- Park rules lose in both directions. An as-of park strikeout factor is wrong-signed, and park cells reverse between halves of 2026 (CLA-446, CLA-497).
- The only placed MLB ticket (2026-09-23, nine moneylines) was a construction loss, not a weather loss (CLA-446).
- The CLA-121 floor baseline was 1.41 points too pessimistic in 2024 and 0.89 points too optimistic in 2025. Compare classes against matched controls, not against the raw baseline.

---

## 3. Results

### 3.1 How much weather the market absorbs between open and close

Date-clustered OLS on open-air games. `mv` = close − open, `ro` = final − open, `rc` = final − close. Because ro = mv + rc, each slope on `ro` equals the `mv` slope plus the `rc` slope.

| Regressor | runs over open (`ro`) | open → close move (`mv`) | runs over close (`rc`) | share absorbed |
|---|---|---|---|---:|
| signed wind out, per mph | +0.0191 ± 0.0090 (t 2.11) | +0.0086 ± 0.0009 (t 9.44) | +0.0105 ± 0.0089 (t 1.18) | 45% |
| centre-field projection, per mph | +0.0241 ± 0.0110 (t 2.18) | +0.0102 ± 0.0011 (t 9.15) | +0.0139 ± 0.0109 (t 1.28) | 42% |
| temperature, per °F | +0.0146 ± 0.0052 (t 2.80) | +0.0071 ± 0.0006 (t 11.99) | +0.0075 ± 0.0052 (t 1.44) | 49% |

By season, the `mv` slope on wind is +0.0086 / +0.0070 / +0.0107 (t 5.8 / 4.6 / 6.4) and the `rc` slope is +0.0067 / +0.0114 / +0.0141 (t 0.5 / 0.7 / 0.8). Temperature `rc`: +0.0112 / +0.0096 / +0.0021.

**Reading.** The books move the total toward the weather between the opener and first pitch. That is a real market mechanism (t ≈ 9–12). The part left over the close has the physical sign every season but is never significant. Its point size, +0.16 runs at 15 mph out or +0.11 runs at 85 °F against 70 °F, is worth about 0.2–0.3 points on a close+8 ceiling leg. Using MLB's total SD of about 4.3 runs (`prewarm_pool.py:863`), the tail density near close+8 is about 0.018 per run. Detecting 0.3 points at t ≥ 3 would need roughly 30,000 flagged legs. **Weather is not a closing-line gate.**

**Implication for timing.** A bet placed at the open faces the full +0.019 runs per mph. One placed near first pitch faces about half of it. If Blaine ever wants MLB tail totals, early placement is the weather-exposed side, which is the reverse of the NBA/NHL "place early after injury checks" rule. The cost is still small: about 0.6 points on a close+8 ceiling at 15 mph out.

### 3.2 Is a stale close a hazard? (no)

Close residual `rc` on signed wind out, split by whether the line moved:

| Move group | games | slope per mph |
|---|---:|---|
| flat (close = open, or no wind) | 3,542 | +0.0000 ± 0.0126 |
| moved with the wind | 1,054 | +0.0194 ± 0.0152 (t 1.27) |
| moved against the wind | 702 | +0.0158 ± 0.0217 (t 0.73) |

The hypothesis was that a close which never moved despite strong wind is stale and under-prices the wind. The data say the reverse. Flat-line games carry no wind residual, probably because the opener already used a forecast. Whatever residual exists sits in games where the books moved, which fits partial absorption of new information rather than a stale quote. **No stale-close veto.**

### 3.3 Steam × wind on pregame tail legs (2024–2025, CLA-121 market-only baseline)

Pooled over all steam buckets, the rungs are calibrated: close+8 NO Over 94.70% against 94.77% (4,115 legs), close+9 96.33% against 96.27%, close−6 YES Over 95.26% against 94.56%. The F6 baseline itself runs pessimistic, as noted in §2.

Wind × steam cells, hit against baseline (excess in points, independent-null z):

| Cell | n | close+8 NO Over | close+9 NO Over | close−6 YES Over |
|---|---:|---|---|---|
| out10, line flat | 221 | 94.1 / 94.8 (−0.6) | 96.8 / 96.3 (+0.6) | 96.4 / 94.8 (+1.6) |
| out10, line up | 157 | 94.9 / 94.5 (+0.4) | 96.8 / 96.1 (+0.8) | 95.5 / 93.4 (+2.1) |
| out10, line down | 105 | 89.5 / 94.8 (−5.2, z −1.7) | 92.4 / 96.2 (−3.9, z −1.5) | 96.2 / 95.4 (+0.8) |
| in10, line flat | 79 | 96.2 / 94.9 (+1.3) | 97.5 / 96.4 (+1.1) | 92.4 / 95.1 (−2.7) |
| in10, line down | 74 | 94.6 / 95.2 (−0.6) | 94.6 / 96.6 (−2.0) | 93.2 / 95.5 (−2.2) |

The only cell over |z| 1.5 is wind out 10+ with the line bet down: 11 misses where 5.5 were expected. A plausible story is that the line was bet down for a pitcher or lineup reason while the wind still played. It is one cell of 18, and the CLA-352 wind-out veto already failed walk-forward. **Logged, not a rule.**

### 3.4 Shadow lead S631-1: big upward steam is under-absorbed

Close residual by open-to-close move bucket (all 6,474 games):

| Bucket | games | final − close | final − open | by season (final − close) |
|---|---:|---|---|---|
| down 1+ | 265 | +0.43 ± 0.25 | −0.60 | +0.20 / +0.64 / +0.26 |
| down 0.5 | 1,621 | +0.42 ± 0.11 | −0.08 | +0.45 / +0.38 / +0.44 |
| flat | 3,097 | +0.39 ± 0.08 | +0.39 | +0.57 / +0.47 / +0.08 |
| up 0.5 | 1,276 | +0.43 ± 0.13 | +0.93 | +0.33 / +0.51 / +0.51 |
| **up 1+** | **215** | **+0.94 ± 0.31** | **+2.00** | **+0.64 / +0.93 / +1.46** |

The baseline +0.4 is the known mean-over-median skew: the MLB total is a median (CLA-191). Downward steam is fully absorbed. Upward steam of 1+ run is not. Matched on close band, the up1 excess is +0.53 (close 8–8.5, n 53), +0.29 (9–9.5, n 83) and +1.08 (≥ 10, n 78). Weighted, that is about +0.62 runs.

**Note the truncation.** The CLA-046 clean filter drops any game whose total moved 2+ runs, so "up 1+" here means up 1.0 or 1.5 only.

Leg outcomes (2024–2025, 127 up1 games with baseline probabilities):

| Rung | up1 hit | CLA-121 q | band-matched control hit | gap vs control | z vs control |
|---|---|---|---|---:|---:|
| F6 YES Over close−6 | 98.43% (125/127) | 93.20% | 92.17% | +6.3 | 2.6 |
| F5 YES Over close−5 | 93.70% | 87.61% | 86.37% | +7.3 | 2.4 |
| C8 NO Over close+8 | 92.91% | 93.98% | 94.08% | −1.2 | −0.6 |
| C9 NO Over close+9 | 93.70% | 95.69% | 96.35% | −2.7 | −1.6 |

By season, F6 went 98.6% (72 legs, 2024) and 98.2% (55 legs, 2025), against q of 93.6% and 92.7%.

**Walk-forward tilt (README pass 7).** An offset on logit(q) was fitted on one season and applied to the other:

| Cell | train → test | δ (logit) | test hit | test q | tilted p | Brier base → tilted |
|---|---|---:|---:|---:|---:|---|
| F6 up1 | 2024 → 2025 | +1.59 | 98.18% | 92.72% | 98.40% | 0.0220 → 0.0180 |
| F6 up1 | 2025 → 2024 | +1.46 | 98.61% | 93.58% | 98.42% | 0.0155 → 0.0134 |
| F5 up1 | 2024 → 2025 | +0.54 | 94.55% | 86.25% | 91.45% | 0.0655 → 0.0566 |
| F5 up1 | 2025 → 2024 | +1.03 | 93.06% | 88.65% | 95.62% | 0.0635 → 0.0638 |
| C9 up1 × weather | 2024 → 2025 | −0.29 | 87.50% | 95.58% | 94.18% | 0.1140 → 0.1114 |
| C9 up1 × weather | 2025 → 2024 | −1.13 | 93.75% | 95.24% | 86.65% | 0.0587 → 0.0639 |
| C8 up1 × weather | 2024 → 2025 | −0.40 | 87.50% | 93.67% | 90.87% | 0.1105 → 0.1069 |
| C8 up1 × weather | 2025 → 2024 | −0.75 | 90.63% | 93.49% | 87.19% | 0.0876 → 0.0899 |

**The MLB-03 link.** 56 of the 127 up1 games (44%) had wind out 10+ mph or 85 °F+ in open air, against 1,413 of 6,474 (22%) overall. The floor gain holds both with weather (98.2%) and without it (98.6%). The ceiling shortfall is only in the weather subset: close+8 went 89.3% and close+9 91.1% (z −1.5 and −2.1 against matched controls), while the non-weather up1 ceilings ran 95.8% and 95.8% against q of 94.3% and 95.9%.

So when the books steam a total up on weather, they move it only part of the way. That fits §3.1's 45–49% absorption. The ceiling half fails the reverse fold, so it rests on 56 games and is not a rule.

**Status.** Shadow lead S631-1 has two arms:
- (a) a YES Over floor boost at close−6 when steam is up 1+ run;
- (b) a NO Over ceiling veto at close+8/+9 when steam is up 1+ run and strong weather.

Both are $0 and log-only. About 70 up1 games a season (215 over 2.7 seasons) gives roughly 70 F6 legs a season. Reaching forward t ≥ 3 at a +5-point gap needs about 3 seasons of forward data, or a faster path through the 5-minute steam feed, which defines steam more finely (§5).

### 3.5 Live in-game state: the end-of-5 re-price

**Model.** For test season Y, the late-run distribution L = final − runs through five comes from all earlier seasons in the same close band (≤ 7.5, 8–8.5, 9–9.5, ≥ 10). For every half-run rung, live NO Over p = P(L ≤ floor(R − r5)) and live YES Over p = 1 − that. Legs with live p between 0.85 and 0.99 are scored. Games shorter than nine innings are dropped.

| Slice | side | legs | games | hit | p | excess | game-clustered z | Brier |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| all | NO Over | 20,772 | 4,011 | 94.77 | 94.81 | −0.04 | −0.13 | 0.0483 |
| all | YES Over | 3,729 | 3,553 | 89.76 | 90.84 | −1.09 | −2.13 | 0.0917 |
| 2024 | NO | 11,341 | 2,280 | 95.08 | 94.53 | +0.55 | +1.57 | 0.0454 |
| 2025 | NO | 9,431 | 1,731 | 94.40 | 95.14 | −0.74 | −1.64 | 0.0517 |
| 2024 / 2025 | YES | 2,114 / 1,615 | | 90.02 / 89.41 | 91.00 / 90.64 | −0.98 / −1.23 | −1.48 / −1.55 | |

By wind class (NO Over / YES Over excess, game-clustered z):

| Class | NO legs | NO excess (z) | YES legs | YES excess (z) |
|---|---:|---|---:|---|
| calm/cross | 6,213 | +0.11 (0.21) | 1,131 | −0.85 (−0.93) |
| wind in 10+ | 925 | −0.31 (−0.25) | 163 | −3.67 (−1.33) |
| wind in < 10 | 3,013 | −0.04 (−0.05) | 538 | −2.77 (−1.92) |
| wind out 10+ | 2,399 | +0.59 (+0.77) | 442 | −0.58 (−0.39) |
| wind out < 10 | 4,617 | −0.23 (−0.38) | 809 | −0.21 (−0.20) |
| roof | 3,605 | −0.37 (−0.54) | 646 | −0.90 (−0.75) |

Other slices:
- **Early-run band (runs through 5 minus 5/9 of the close).** NO Over goes lo −0.63 (z −1.26), mid +0.57 (+1.35), hi −0.14 (−0.25). This is a band-model shape, not a signal.
- **Steam.** Up1 live YES floors went 94.81% against 90.52% (135 legs, z +1.97). That is S631-1 again, seen live.
- **Wind out 10+ and a hot first five.** NO Over 92.70% against 94.17% (603 legs, 145 games, z −0.84).

**Reading.**
1. A pregame close plus the runs on the board prices live NO Over legs correctly. Wind adds nothing in-game, in either direction.
2. The live YES Over side of this simple model runs 1.1 points rich in both seasons. That is a shortfall of the baseline, probably the skipped bottom of the ninth when the home team leads, not a market finding. Any live YES Over floor priced this way needs a −1.1-point haircut until it is modelled.
3. Wind in shows the physical sign on live YES floors (−2.8 to −3.7 points), but z stays below 2 on 700 legs.

### 3.6 Injury and lineup news (spec only)

In MLB, news means a confirmed batting order (posted roughly 1–4 hours before first pitch), a starting-pitcher scratch, or a late scratch of a star bat. None of these has timestamps on disk. The relevant prior finding is from other sports: Kalshi lags ESPN by 10–20 minutes on injury news (CLA-114, NBA). §5 sets the gate order. Weather moves before news, so a news-driven re-quote must refresh the weather inputs too.

---

## 4. Impact on winning each leg

| Leg type | Effect of this brief | Action |
|---|---|---|
| **Protected star floors (*PROT YES batter props)** | No batter test is possible yet (Statcast archived). In-game wind does not re-price team scoring, so there is no reason to expect a batter-floor wind boost the market misses. S631-1 suggests an up-steamed game environment favours same-game batter YES floors; this is untested. | Keep *PROT mandatory on every YES player prop. No MLB batter wind rule. Log `steam_up_1` beside batter floors for the 2027 shadow. |
| **Right-tail breakouts** | The weather-steamed ceilings fall short (−5 points, 56 legs); everything else is calibrated. | Shadow only. Do not chase weather-steamed overs as a breakout. |
| **Independent extreme tail-total boosters** | MLB still has no vetted booster. CLA-352 distances (k = 7/8/9) stay the starting config. Same-slate MLB games are independent (CLA-352), so weather does not cluster boosters. | If Blaine approves MLB boosters in 2027: S631-1(b) is a log-only veto on close+8/+9 NO Over when steam is up 1+ and weather is strong. Never drop to a tighter rung; switch games instead. |
| **Dabble 16-leg accuracy** | A 1-point leg error is about 1 point of slip miss probability per affected leg. Wind is not worth a Dabble swap. | Always exactly 16 legs. On MLB slates, prefer floors in up-steamed games only once S631-1 passes forward. |
| **Combo multiplier efficiency** | Weather is about 45% absorbed by the close, so early placement buys no wind edge and carries roughly 2× the weather exposure. | For MLB tail legs, place after the last weather refresh (T−90 to T−30 min). This is the opposite of the NBA/NHL early-placement rule. |
| **Pre-bet audit** | Snapshot fields in §7. | Add `wx_unabsorbed_runs` and `steam_mv` to immutable pre-bet snapshots as info only. |
| **Post-mortem** | Tag misses as `weather_steamed_ceiling`, `steam_up_floor`, `live_yes_floor_model_haircut` or `other`. | Use the CLA-446 tagger (`cla446.mlb03.pm.v1`) with the new tags. |

---

## 5. Timing and staleness specification (for the 2027 season)

**Clock (PT, relative to scheduled first pitch T0):**

| Time | Step | Input | Staleness check |
|---|---|---|---|
| T−24h | Opener logged | Odds API consensus total and price (median of 3+ books, half-run normalised) | Record `open_ts`, the first observation of the event |
| T−24h, −6h, −3h, −90m, −30m | Weather refresh | Open-Meteo forecast at the park (wind speed, bearing, temperature); roof status | Forecast issue time < 3 h old. Wind bearing must be projected with the park-orientation table (not yet built) |
| every 5 min from T−6h | Steam tracker | Odds API 5-minute consensus total | Last update < 15 min old with 3+ books, else `steam_stale` (no steam-based gate) |
| T−4h to T−1h | News | Confirmed lineup, starting pitcher, star scratch | A scratch voids batter legs. A pitcher change re-arms the steam tracker with the post-news line as the new reference |
| T−30m | Freeze | Kalshi KXMLBTOTAL book | Quote < 2 min old, width ≤ 5c (CLA-125), mid used as leg probability (min(model, mid) rule) |
| End of 5th | Live re-price (research only) | Live score from the Stats API line score | Score feed < 60 s old (stale-score trap, CLA-124) |

**Rules:**
1. Every weather and steam gate is a *pre-bet log* only. Nothing gates a live leg.
2. The first-pitch wind label is post-mortem only. It is a look-ahead for any bet placed before T0.
3. If the 5-minute feed is stale, use the latest SBR-style open/close equivalent; never interpolate.
4. A wind forecast of 10+ mph out with consensus steam < +0.25 run is *not* a veto (§3.2).

---

## 6. Feature definitions

| Feature | Definition | Window |
|---|---|---|
| `open_total` | first consensus main total seen for the event (median across books; if books straddle a half-run, take the one with over price nearest 0.50) | first observation |
| `steam_mv` | consensus total at prediction time − `open_total` | as of prediction time |
| `steam_up_1` | `steam_mv` ≥ 1.0 | as above |
| `wo_fc` | forecast wind speed × cos(angle between wind travel direction and home plate → centre field); 0 under a closed roof | latest forecast < 3 h old |
| `w_pull_fc(hand)` | 0.866 × centre-field wind ∓ 0.5 × sideways wind (− for RHB, + for LHB; CLA-257) | as above |
| `T_fc` | forecast temperature at first pitch, °F | as above |
| `wx_strong` | open air and (`wo_fc` ≥ 10 or `T_fc` ≥ 85) | as above |
| `wx_full_runs` | 0.019 × `wo_fc` + 0.0146 × (`T_fc` − 70) | coefficients from §3.1, refit every season |
| `wx_absorbed_runs` | min(max(`steam_mv`, 0), `wx_full_runs`) when same sign, else 0 | |
| `wx_unabsorbed_runs` | `wx_full_runs` − `wx_absorbed_runs` | info only |
| `live_p_no(R)` | P(L ≤ floor(R − r5)), L from the empirical late-run distribution of prior seasons in the same close band | end of 5th |
| `live_p_yes(R)` | 1 − `live_p_no(R)` − 0.011 (model haircut, §3.5) | end of 5th |

---

## 7. Gate pseudocode and shadow schema

```python
# cla631_mlb03_live_gate.py  (spec; LOG_ONLY; never imported by the placer)
CLOSE_BANDS = [(0, 7.5), (8, 8.5), (9, 9.5), (10, 99)]

def mlb03_pregame_tags(game, leg, now):
    tags = []
    if game.roof_closed:
        wo_fc, T_fc = 0.0, None
    else:
        fc = game.latest_forecast(max_age_h=3, asof=now)
        if fc is None:
            tags.append("wx_stale")
            wo_fc, T_fc = None, None
        else:
            wo_fc, T_fc = fc.wind_out_mph, fc.temp_f
    steam = game.consensus_total(asof=now, max_age_min=15, min_books=3)
    if steam is None:
        tags.append("steam_stale"); mv = None
    else:
        mv = steam.total - game.open_total
    wx_strong = (wo_fc is not None and not game.roof_closed
                 and (wo_fc >= 10 or (T_fc or 0) >= 85))
    if mv is not None and mv >= 1.0:
        if leg.side == "yes" and leg.kind == "total_over" and leg.rung <= floor(steam.total - 6) + 0.5:
            tags.append("S631_1a_steam_up_floor")          # shadow boost, $0
        if leg.side == "no" and leg.kind == "total_over" and leg.rung >= floor(steam.total + 8) + 0.5 and wx_strong:
            tags.append("S631_1b_weather_steamed_ceiling")  # shadow veto, $0
    return tags  # never changes leg probability or selection

def live_end_of_5(game, rung, hist_by_band):
    L = hist_by_band[band(game.close_total)]               # prior seasons only
    cap = floor(rung - game.runs_through_5)
    p_no = 0.0 if cap < 0 else sum(1 for x in L if x <= cap) / len(L)
    return {"p_no": p_no, "p_yes": max(0.0, 1 - p_no - 0.011)}  # research only
```

**Shadow schema `cla631.mlb03.live.v1`** (one JSON line per candidate MLB total leg per evaluation):

```json
{"schema":"cla631.mlb03.live.v1","ts":"2027-04-02T17:35:00Z","game_pk":0,"ticker":"KXMLBTOTAL-…","side":"no","rung":17.5,
 "open_total":8.5,"open_ts":"…","steam_total":9.5,"steam_mv":1.0,"steam_books":5,"steam_age_min":4,
 "wo_fc":12.0,"w_cf_fc":10.4,"w_lat_fc":-6.0,"T_fc":88,"fc_issue_ts":"…","roof_closed":false,
 "wx_full_runs":0.48,"wx_absorbed_runs":0.48,"wx_unabsorbed_runs":0.0,
 "kalshi_mid":0.955,"kalshi_width":0.02,"quote_age_s":40,
 "tags":["S631_1b_weather_steamed_ceiling"],"live":{"r5":null,"p_no":null,"p_yes":null},
 "mode":"LOG_ONLY","stake_usd":0.0,
 "graded":{"final_total":null,"hit":null,"wind_label_first_pitch":null}}
```

---

## 8. Promotion criteria (all required; Blaine's yes last)

1. **Forward data only.** MLB 2027 regular-season games after Blaine approves the shadow. The Dec 27, 2026+ holdout stays sealed.
2. **Sample.** S631-1a needs at least 150 flagged F6 legs and 40 games with a real Kalshi KXMLBTOTAL quote at the flagged rung. S631-1b needs at least 120 flagged ceiling legs.
3. **Statistic.** Game-clustered forward t ≥ 3.0 on (hit − Kalshi mid), with no parameter fitted on forward data. Walk-forward Brier gain against the mid must be positive with t ≥ 3.0.
4. **Steam definition locked before the season.** Use the 5-minute consensus with the §6 definition. No re-tuning of the 1.0 threshold after the fact; each alternative threshold tried counts as a new look.
5. **Robustness.** Same sign by month half, excluding Coors and the Bay parks, and with and without `wx_strong`.
6. **Ledger.** Count every version in the multiple-testing ledger. This brief adds 163 looks to MLB-03. Holm-adjusted p < 0.05 across the MLB-03 family.
7. **Paper first.** Single-contract paper tracking for 2 weeks or more before any ticket-builder change. Protected Picks stay on, and no player NO ceilings are used.

---

## 9. Other core sports

- **NFL.** The weather-absorption design in §3.1 carries over directly: `nfl_games.csv` has wind and an opener-like spread and total. CLA-538 found the wind main effect on QB passing yards stable (−25 to −33 yards at 15+ mph). The next NFL question is how much of it the close absorbs. It needs a 2027 forecast cache, because 2026 wind is blank.
- **NCAAF.** No weather in the ESPN summaries, so it cannot be tested.
- **NBA, NHL, NCAAB.** These are indoor sports, so weather does not apply. The steam-absorption asymmetry (up steam under-absorbed) is a generic test worth one look per sport. Earlier work found NFL early moves pass through (CLA-594) and DraftKings absorbs about 24% of the NCAAB whistle (CLA-623). NCAAB stays off live tickets.

---

## 10. Red-team notes (Maya)

1. **Look-ahead on weather.** The wind label is observed at first pitch. Every weather slope is an upper bound for a forecast gate. The 45% absorption share would fall further if forecasts are noisier than the observation.
2. **Truncated steam.** CLA-046's filter dropped moves of 2+ runs and run lines that were not ±1.5, removing the 16 most extreme Coors games of 2023–25. "Up 1+" is really "up 1.0–1.5".
3. **The SBR opener is not a sharp opener.** Its timestamp is unknown and it may be one book's first post. The steam measured here mixes information arrival with the opener's own error. If the opener is simply soft, S631-1 is about opener error, which the 5-minute feed may not reproduce.
4. **Baseline drift.** The CLA-121 floor baseline is mis-centred by season, so the F6 lead is quoted against close-band-matched controls (+6.3), not just against q (+5.2).
5. **Small cells.** The ceiling arm rests on 56 games and fails the reverse fold. The floor arm has 2 misses in 127 legs. A two-miss swing changes its rate by 1.6 points.
6. **Multiplicity.** 163 looks. Under Holm, only the market-mechanism slopes survive (the open-to-close move on wind and heat, t 9–12). No leg rule survives.
7. **The live model is mine, not the market's.** The live calibration in §3.5 tests a close-band empirical model, not Kalshi live quotes, because no MLB live Kalshi tape is on disk. The YES-side −1.1 points is a property of that model.

---

## 11. Multiple-testing ledger entry

| Pass | Looks | Survivors (Holm, 163) |
|---|---:|---|
| 1 descriptive by wind class | 24 | none |
| 2 absorption slopes (9 pooled + 18 by season) | 27 | open-to-close move on wind (2 forms) and on heat |
| 3 stale-close and steam × wind cells | 36 | none |
| 4 steam residuals and up1 legs | 20 | none |
| 5 band-matched controls | 16 | none |
| 6 live end-of-5 | 32 | none |
| 7 walk-forward tilts | 8 | none |
| **Total** | **163** | 3 mechanism slopes; 0 leg rules; 0 promotions |

---

## 12. Reproduction

All programs, inputs and outputs are in `research/claude_architect/reports/CLA-631_scripts/` (`README.md`, `j631.jsonl`, `p3_steam_wind.json`, `p6_live5.json`). Run from the repo root with inline `jq`. No database is needed. Pass 6 takes about 3 minutes.

**Next steps (for Blaine's approval, none urgent before March 2027):**
1. Restore pitch-level Statcast with spray coordinates for the batter pull-air × crosswind test.
2. Start an MLB 2027 forecast cache (Open-Meteo at T−24h to T−30m) and build the park-orientation table.
3. Log the 5-minute Odds API MLB total path from opening day so S631-1 can run in shadow mode.
