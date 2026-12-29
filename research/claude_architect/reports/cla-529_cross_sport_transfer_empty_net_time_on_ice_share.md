# CLA-529: Cross-sport transfer of empty-net time-on-ice share

**Worker:** Claude Architect, worker 2 · **Written:** 2026-12-28, from 01:05 PT · **Catalog item:** NHL-10 (`research/discovery/niche_micro_stats_catalog.md:80`)
**Status:** research and shadow specification only. Nothing is promoted. There were no bets, RFQs, production edits, daemon restarts, commits or pushes. No SQLite database was opened. No result for a game on or after Dec 27, 2026 was opened. This complies with the Dec 27 12:36 PM PT research-only hard override in `CLAUDE.md`.
**Scripts and extracts:** `research/claude_architect/reports/CLA-529_scripts/` (`README.md` lists every program as run). All computation is inline `jq`, because `python3` needs approval in this runner. The Python in §8 is a prototype that has **not been executed**.

Evidence tags:
- **[M]** measured in this session from files on disk.
- **[R]** read from an earlier report or memory note (CLA-158, CLA-248, CLA-343 and CLA-437 are the four earlier NHL-10 briefs).
- **[U]** not verified.

---

## 0. Verdict

**The idea transfers as a mechanism but not as an edge, and it transfers with a different sign in each sport.**

NHL-10 is about the **end-game desperation state**. The trailing team gives up defence to gain offence by pulling its goalie. That creates two effects:
- **Cheap points for the leader** (empty-net goals).
- **Extra-attacker volume for the trailer** (six-on-five shots and points).

"Share" is how much of that state one player is exposed to. Every core sport has a version of the state:

| Sport | Desperation state | Leader's cheap points | Trailer's extra volume | Effect on the final margin (measured) |
|---|---|---|---|---|
| NHL | goalie pulled, last ~2 min | empty-net goal | six-on-five attempts | **widens**: an EN goal in 32.4% of games, always for the winner. 38% of 3+ goal margins needed one [R] |
| NBA | intentional fouling, last 2:00, lead 3–9 | leader free throws (3.77 FTA vs 1.73 in safe games) | hurried threes | **flat**: leads of 4–6 change −0.1 and leads of 7–9 change +0.4 after 2:00. Big leads shrink (−1.4 to −1.6, garbage time) [M] |
| NCAAB | same, with the one-and-one bonus | leader free throws (7.88 FTA vs 3.64) | hurried threes | **flat to slightly wider**: +0.5 for leads of 4–9 [M] |
| NCAAF | two-minute drill against prevent defence; the leader kneels | kneel-downs (66% of games), late field goals | passing volume | **shrinks**: leads change −0.6 to −1.5 after 2:00, and 7+ point shrinks outnumber 7+ point widenings in 3 of 4 lead buckets [M] |
| NFL | same as NCAAF | same | same | no play-by-play on disk. Game-level tails by spread are null [M] |
| MLB | no clock. The analog is **truncation**: the bottom 9th is skipped when the home team leads, and a walk-off ends the game | none (the leader stops batting) | none | **caps the home margin**: home winners win by 2+ 67.8% of the time vs 76.1% for road winners [M] |

**Three facts recur in every sport.**

1. **The state is barely forecastable before the game.**
   - NHL: pulled-goalie seconds from as-of context, r 0.11–0.12 [R].
   - NBA: P(lead ≤ 9 at 2:00) is 46%, 49% and 44% across closing-spread buckets (<4, 4–8, 8+). The spread does not forecast the state at all [M].
   - NCAAB is the exception. The probability falls from 66% to 12% as the spread grows. But the extra points (+2.4 per game) are already in the closing total (§3.3) [M].
2. **The cost per player-game is small.**
   - The state carries 4.8% of NBA player points [M] and 7.9% of NHL skater points (4.5% EN + 3.4% six-on-five) [R].
   - On 3,033 real Kalshi NBA points legs, last-2:00 points caused 52 of 355 NO-ceiling misses (14.6%). Leader free throws alone caused 18 (5.1%). They made only 21 of 836 YES-floor hits (2.5%) [M].
3. **The as-of share does not move hit rate against the price.**
   - NBA NO 85c+ points ceilings: top tercile of as-of window points −2.1 pp vs the ask (z −1.17, n 281), bottom tercile −0.9 (n 401). In the second half of the sample the bottom tercile is +0.5 [M].
   - NHL: Brier change −0.000003 ± 0.000006 on 90%+ legs [R].
   - Walk-forward spread-bucket tail models: **null in NFL** (8 looks, all |z| ≤ 1.3) and **null in NBA** (4 looks). In **NCAAB** the over-tail model was **worse out of sample** (ΔBrier +0.00100 ± 0.00037). Its 4–10 spread bucket fell from 20.6% to 11.5% [M].

**Two things are worth carrying forward. Neither is promoted.**
- **NHL** stays the only sport where the state reshapes the leg outcome: the margin "step" at 2–3 goals. Its live consequence is already captured by CLA-343/437: move NO spread legs from over 1.5/2.5 to the over-3.5 rung, or switch game; never take a tighter rung [R].
- **MLB home-favourite −1.5** realised 44.0% vs a de-vigged close of 45.0% (n 6,557, z −1.63). It was negative in 4 of 5 seasons (2022–2025: −1.0, −1.2, −1.3, −1.6 pp). The truncation mechanism is real and only partly priced. It is logged as shadow lead **F529-1** for a 2027 forward test on Kalshi MLB spread legs. It is not a rule.

**Decision.**
- Change no leg probability in any sport. Add no veto, tie-break or Dabble filter.
- Add one realised post-mortem cause, **DESPERATION_STATE**, to the CLA-437/509/517 tag family (schema `cla529.desperation.v1`, §9). That lets audits count how often end-game states decide a leg in each sport.
- Close "desperation-state exposure share" as a **pre-game feature** family in NBA, NCAAB, NFL and NCAAF. Keep the NHL margin-step rule and MLB F529-1 as the only open items.

Untouched: Protected Picks on every ticket, *PROT on every YES player prop, 16-leg Dabble slips, the switch-player rule (switch rather than take a tighter rung) and the NCAAB live exclusion.

---

## 1. Scope, data and leakage controls

**Sports.** NBA, NFL, NHL, NCAAB, NCAAF and MLB only. No other sport was touched.

| Source | Content | Used for | Rows |
|---|---|---|---|
| `data/raw/nba_v2/summary/*.json` | ESPN 2026-27 play-by-play (period, clock, running score, scoring value, play type, athlete) and box scores | NBA window extract `CLA-529_scripts/nba_end.jsonl`, `nba_pg.jsonl` | 344 games (Oct 20–Dec 26), 7,578 player-games |
| `CLA-077_scripts/nba_games.jsonl`, `nba_legs.jsonl` | DraftKings closing spread and total; 11,638 real Kalshi NBA prop legs with ask, production `cp`, result | NBA price tests | 344 games; 3,033 points legs joined |
| `CLA-061_scripts/feat.jsonl`, `pbp_marks.jsonl` | NCAAB DraftKings close (spread, total, residuals); score at 2:00 and end of regulation; late FTA and fouls | NCAAB mechanism and walk-forward | 2,225 lined games (Nov 1–Dec 23) |
| `data/raw/nfl_games.csv` | nflverse schedule: closing spread and total, scores, overtime | NFL tails | 4,587 games (2010 to Dec 23, 2026) |
| `data/raw/cfb/summary/*[0-9].json` (receipts excluded) | ESPN NCAAF drives and plays, pickcenter line | NCAAF window extract `CLA-529_scripts/cfb_end.jsonl` | 313 games (Oct 27–Dec 26) |
| `CLA-046_scripts/sbr_clean.jsonl` | MLB retail-consensus de-vigged close: moneyline, run line and cover probability, total and over probability | MLB truncation test | 10,453 games (2021 to Aug 2025) |
| CLA-158, CLA-248, CLA-343, CLA-437 reports and memory notes | NHL pulled-goalie state, margin ladder, ticket post-mortem | cited [R] | — |

**Leakage.**
- Pre-game inputs are closing lines, which are known before the game starts. Realised end-game states are used only to **describe the mechanism** (L2) and to compute **counterfactual grades**. They are never used as a pre-game feature.
- The NBA player as-of feature (`wpg`, window points per prior game) uses strictly earlier dates. All rows on a date are featurised before the state updates. Rows need at least 5 prior games.
- Walk-forward splits are chronological:
  - NCAAB: train November, test December.
  - NBA: train Oct 20–Nov 30, test Dec 1–26.
  - NFL: two splits, train 2010–2017 / test 2018–2026, and train 2010–2021 / test 2022–2026.
- Bucket rates are shrunk toward the pooled training rate with k = 20 pseudo-games. That constant was fixed before any test.

**Holdout.** NBA and NCAAF extracts end Dec 26. NCAAB ends Dec 23. NFL is cut at games before Dec 24, 2026; the Dec 24–26 games are excluded too, to stay clear of the week-16 trap. MLB seasons are complete. Nothing from Dec 27 onward was read.

**Market tests.**
- NBA legs are scored against **real Kalshi asks**.
- MLB run lines and totals are scored against **de-vigged retail-consensus closes**.
- NCAAB, NBA and NFL game tails are scored against **pooled empirical tail rates** around the closing line. That tests whether the spread proxy adds information beyond the close. It is not a test against alt-line prices, which are not on disk for these games.

---

## 2. The idea and the mechanism chain

The catalog definition is "seconds with the opposing goalie pulled / total player seconds; separately measure own goalie pulled; use the pregame spread to forecast late empty-net situations."

Its value to a leg needs three links:
- **L1, forecastability:** a pre-game quantity (spread, as-of share) predicts tonight's exposure to the state.
- **L2, cost:** the state changes the counting stat or margin enough to flip the leg.
- **L3, unpriced:** the ask or the closing line has not already absorbed L1.

The expected effect of a share flag is bounded by

> Δhit ≤ Δ(P(state) × share | flag) × P(state flips the grade)

The state produces three distinct leg effects. Each sport has a different mix:

| Effect | NHL | NBA / NCAAB | NFL / NCAAF | MLB |
|---|---|---|---|---|
| (a) cheap points for the leader | EN goal, +1 margin | free throws, about +1.5 per trip | kneel (−yards for QB rushing), clock-kill runs | none: the leader stops batting |
| (b) extra volume for the trailer | 6v5 attempts (D and PP1 assists) | rushed threes, extra possessions | two-minute-drill targets and attempts | none |
| (c) margin shape | step at 2–3 goals | none | backdoor compression | home margin capped (walk-off), skipped bottom 9th |
| Leg classes exposed | NO spread over 1.5/2.5; points NO ceilings (banned) | points NO ceilings (banned); totals right tail | QB/WR yardage NO ceilings; QB rushing floors; spread covers | home −1.5 run line; home team totals; home batter PA floors |

---

## 3. Results by sport

### 3.1 NHL (source sport; four earlier briefs) [R]

- The state holds 4.5% (EN) + 3.4% (6v5) of skater points and 0.6% + 2.6% of shots, about 61 seconds per game (CLA-158).
- Pre-game predictability is weak: as-of context r 0.11–0.12, moneyline r 0.08 for seconds and 0.18 for EN goals (CLA-158/248).
- A pmf tilt by share changed Brier on 90%+ legs by −0.000003 ± 0.000006. Even with perfect foresight of tonight's seconds, Brier got worse (CLA-158).
- **The margin step is the one real effect.** An EN goal happens in 32.4% of games. 92 of 243 three-plus margins needed one. A normal margin formula (SD 2.3) predicts 14.8% for wins by 3+ against 18.9% observed (z 3.0, 317 games) (CLA-343).
- NO spread over 1.5/2.5 legs: 71.9% realised vs 80.7c asks (n 64, z −1.6). 12 of 35 misses were EN-made. The same games graded one rung looser hit 92.2% (CLA-437).
- Ticket level: removing every EN goal flips only 2 of 255 losing tickets. 65 of 93 pulled-goalie miss instances were player NO ceilings, which are banned on live tickets since Dec 27 (CLA-437).

### 3.2 NBA: the intentional-foul window [M]

**Window definition:** period ≥ 4, seconds left ≤ 120 (the same rule applies inside overtime periods). The margin before each play classifies the scoring team as leader or trailer.

**Mechanism (344 games).**

| Lead at 2:00 of Q4 | n | Window points (both teams) | Leader FT points | Leader FTA | Fouls in window | Total − close |
|---|---:|---:|---:|---:|---:|---:|
| 0–2 | 40 | 13.70 | 3.30 | 4.05 | 4.15 | +1.88 |
| 3–9 (foul-up) | 119 | 12.78 | 2.95 | 3.77 | 3.71 | +0.95 |
| 10+ (safe) | 185 | 10.08 | 1.34 | 1.73 | 2.26 | −1.36 |
| All | 344 | 11.44 | 2.12 | 2.71 | 2.98 | −0.19 |

The foul-up state adds about **+2.7 points** to the game compared with safe games, and the total residual follows (+0.95 vs −1.36). That is **effect (a)**.

**Margin after 2:00:**

| Lead at 2:00 | n | Leader's margin change to end of regulation | Lead widened by 3+ | Lead shrank by 3+ | Leader did not win in regulation |
|---|---:|---:|---:|---:|---:|
| 1–3 | 51 | −0.18 | 27.5% | 23.5% | 37.3% |
| 4–6 | 50 | −0.10 | 22.0% | 24.0% | 18.0% |
| 7–9 | 48 | +0.44 | 22.9% | 10.4% | 2.1% |
| 10–14 | 63 | −1.40 | 11.1% | 33.3% | 0 |
| 15+ | 122 | −1.58 | 16.4% | 45.1% | 0 |

There is no hockey-style step: fouling is margin-neutral. The only margin effect is garbage-time compression of big leads, which CLA-117 found priced.

**L1, pre-game forecast of the state:** P(lead ≤ 9 at 2:00) by absolute closing spread was 46.0% (<4, n 126), 48.6% (4–8, n 109) and 44.0% (8+, n 109). **The spread does not forecast the foul-up state.** Window points per game were flat at 11.1, 11.5 and 11.7.

**Player share (7,578 player-games; 5,221 with at least 5 prior games).**
- Window points are 4.8% of player points (0.53 per player-game; leader FTs 0.10).
- Persistence: the as-of window-points rate correlates r = 0.155 with tonight's window points, and the as-of leader-FT rate r = 0.149.

**Counterfactual on real legs.** There were 3,033 Kalshi NBA points legs joined on game id plus a letters-only name. Box grades agree 3,033 of 3,033.

| Leg class | n | Outcome | Caused or needed by any window points | Caused or needed by leader free throws |
|---|---:|---|---:|---:|
| NO ceilings | 1,983 | 355 misses | 52 (14.6% of misses) | 18 (5.1%) |
| YES floors | 1,050 | 836 hits | 21 (2.5% of hits) | 5 (0.6%) |

**L3 against the ask.** Terciles of as-of `wpg` (cuts 0.31 and 0.76 points per game) on legs with an ask:

| Leg class | Low tercile | Mid tercile | High tercile |
|---|---|---|---|
| NO ceilings, ask ≥ 0.85 | 90.5% vs 91.4c (−0.9, z −0.62, n 401) | 90.0% vs 91.0c (−1.0, n 351) | 87.9% vs 90.0c (−2.1, z −1.17, n 281) |
| YES floors, all asks | 75.5% vs 78.7c (−3.2, n 294) | 79.0% vs 81.0c (−1.9, n 329) | 82.5% vs 82.1c (+0.4, n 406) |

By half (before and after Dec 15):
- High-tercile NO legs: −2.3 then −1.9.
- Low-tercile NO legs: −1.9 then +0.5.

The high-minus-low NO difference is −1.2 pp, under 1 SE. NO ceilings are banned on live tickets anyway. On YES floors the high-share players do slightly *better*, which is the wrong direction for a haircut. **Null.**

**Walk-forward tail test** (does a spread bucket beat the pooled tail rate around the close? train 210 games, test 134). Events: total ≥ close + 12 (O), total ≤ close − 12 (U), favourite beats the spread by 10+ (F), underdog beats it by 10+ (D).

| Event | ΔBrier (bucket − pooled) | SE |
|---|---:|---:|
| O | +0.00075 | 0.00086 |
| U | −0.00182 | 0.00225 |
| F | +0.00005 | 0.00177 |
| D | +0.00171 | 0.00271 |

**Null.**

### 3.3 NCAAB: the same window with the bonus [M]

NCAAB is research-only; it stays off live tickets.

**Mechanism (2,225 lined games):**

| Lead at 2:00 | n | Late points (2:00 to end of regulation) | Late FTA | Late fouls | Total − close | Favourite covers |
|---|---:|---:|---:|---:|---:|---:|
| 0–3 | 404 | 9.88 | 5.67 | 3.22 | +1.83 | 17.8% |
| 4–9 (foul-up) | 576 | 11.96 | 7.88 | 4.35 | −0.01 | 32.6% |
| 10+ | 1,245 | 8.67 | 3.64 | 2.11 | −0.61 | 64.0% |

Foul-up games add **+3.3 points** compared with safe games.

Leader's margin change after 2:00:

| Lead at 2:00 | n | Margin change | Leader did not win in regulation |
|---|---:|---:|---:|
| 1–3 | 357 | +0.03 | 42.0% |
| 4–6 | 311 | +0.49 | 11.6% |
| 7–9 | 279 | +0.57 | 1.1% |
| 10–14 | 335 | −0.29 | 0.6% |
| 15+ | 1,415 | +0.39 | 0 |

Free throws let the leader roughly hold serve, about half a point wider. There is no step.

**L1:** this is the one sport where the spread does forecast the state. P(lead ≤ 9 at 2:00) is 66.3% for spreads under 4, 59.7% for 4–9.5, 37.4% for 10–15 and 12.0% for 16+. Late points fall from 10.68 to 8.25.

**L3 against the close:** totals already absorb most of it. The mean total residual by spread bucket is +0.60 (<4, n 620), +0.18 (4–10, n 638) and −0.43 (10+, n 975). Tight minus big = +1.03 (z 1.18).

The **width** differs more than the mean:

| Spread bucket | Residual SD, all | SD, November | SD, December | Over by 15+, all | Over 15+, Nov | Over 15+, Dec | Under by 15+ |
|---|---:|---:|---:|---:|---:|---:|---:|
| < 4 | 17.56 | 17.61 | 17.49 | 19.4% | 18.8% | 20.2% | 18.2% |
| 4–10 | 17.00 | | | 16.5% | | | 19.3% |
| 10+ | 16.04 | 15.72 | 16.54 | 16.8% | 16.7% | 17.0% | 18.7% |

The tight-spread right tail is about 2–3 pp fatter, with the same sign in both months. This matches CLA-061's free-throw dispersion sign [R].

**Walk-forward** (train Nov 1,302 games, test Dec 931; three pre-registered spread buckets):

| Event | Train bucket rates | Test rates | ΔBrier ± SE |
|---|---|---|---|
| Over by 15+ | 18.8 / 20.6 / 16.8 | 20.2 / **11.5** / 17.0 | **+0.00100 ± 0.00037** (worse) |
| Under by 15+ | 18.5 / 17.8 / 19.1 | 17.8 / 21.0 / 18.0 | +0.00017 ± 0.00014 |
| Favourite beats spread by 10+ | 14.4 / 15.0 / 21.8 | 15.8 / 19.3 / 19.8 | +0.00046 ± 0.00090 |
| Underdog beats spread by 10+ | 23.6 / 24.3 / 19.3 | 19.8 / 21.7 / 15.9 | −0.00048 ± 0.00059 |

The tight bucket held (18.8 → 20.2). The middle bucket collapsed and the pre-registered model lost. A post-hoc two-bucket version (tight vs the rest) was **not run**: it would be a forked, data-chosen variant. It is logged as hypothesis H529-3 for a fresh season instead. **Null as a rule.**

### 3.4 NFL: tails by spread [M]

NFL play-by-play is gzip-only on disk and unreadable in this runner, so the window cannot be measured directly. The pre-game proxy (absolute closing spread) was tested on 4,587 games.

| Spread | n | Total − close | Residual SD | Over by 14+ | Under by 14+ | Favourite beats spread by 10+ | Underdog by 10+ | Overtime |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| < 3.5 | 1,708 | −0.17 | 13.18 | 13.9% | 14.4% | 18.8% | 21.8% | 6.1% |
| 3.5–7 | 1,842 | +1.18 | 13.42 | 16.9% | 12.2% | 24.2% | 18.8% | 6.8% |
| 7.5+ | 1,037 | +0.67 | 13.03 | 15.7% | 13.6% | 23.8% | 20.9% | 4.3% |

The big-spread over residual flips by era: −0.26 in 2010–17 and +1.42 in 2018–26.

Walk-forward ΔBrier (bucket − pooled):

| Event | 2010–17 → 2018–26 | 2010–21 → 2022–26 |
|---|---|---|
| O | +0.000026 ± 0.00024 | −0.00021 ± 0.00026 |
| U | +0.000047 ± 0.00011 | −0.000001 ± 0.00018 |
| F | −0.00044 ± 0.00044 | −0.00035 ± 0.00061 |
| D | −0.00021 ± 0.00017 | +0.00030 ± 0.00034 |

All |z| ≤ 1.3. **Null.**

The player version is trailing-team pass volume for QBs and WRs, and kneel-downs for the leading QB's rushing. Game script is the most heavily priced NFL prop input (spread → pass rate). No prop prices are on disk to test L3, so this is **design only** (§7).

### 3.5 NCAAF: the two-minute window [M]

313 ESPN games (Oct 27–Dec 26). The last 2:00 adds only 2.58 points per game.

| Lead at 2:00 | n | Late points | Leader's margin change | Widened by 7+ | Shrank by 7+ | Games with a kneel |
|---|---:|---:|---:|---:|---:|---:|
| tied | 20 | 3.30 | 0 | 0 | 0 | 45.0% |
| 1–3 | 40 | 3.98 | −1.13 | 7.5% | 17.5% | 65.0% |
| 4–8 | 65 | 2.72 | −1.52 | 4.6% | 13.8% | 78.5% |
| 9–16 | 58 | 2.66 | −0.55 | 12.1% | 8.6% | 75.9% |
| 17+ | 130 | 1.94 | −0.63 | 7.7% | 12.3% | 59.2% |

Football's desperation state **compresses** margins. The trailing offence scores against prevent defence more often than the leader scores a "cheap" pick-six or late field goal. That is the mirror of hockey's empty net. The kneel appears in 207 of 313 games (66%). It is a known small negative on the leading QB's rushing line, and a post-mortem cause for QB rushing NO floors.

### 3.6 MLB: truncation instead of a desperation state [M]

10,453 games (2021 to Aug 2025).

**Mechanism.** Given a win, home teams won by 2+ in 67.8% of games (n 5,585 home wins) against 76.1% for road teams. The bottom 9th is not played when the home team leads, and a walk-off ends the game at the winning run. Together they cost the home winner about 8 pp of 2+ margins.

**L3 against the de-vigged close.** Home team −1.5 when the home team is favoured:

| Season | n | Covered | Close | z |
|---|---:|---:|---:|---:|
| 2021 | 1,127 | 46.1% | 45.8% | +0.15 |
| 2022 | 1,419 | 43.8% | 44.8% | −0.79 |
| 2023 | 1,455 | 43.7% | 44.9% | −0.88 |
| 2024 | 1,493 | 43.5% | 44.8% | −0.99 |
| 2025 (to Aug) | 1,063 | 43.0% | 44.6% | −1.09 |
| **Pooled, all home-favourite lines** | **6,557** | **44.0%** | **45.0%** | **−1.63** |
| Road-favourite games, home line | 3,896 | 55.5% | 54.9% | +0.87 |

The home −1.5 run line is about 1 pp too generous at close. The gap has the same sign in 4 of 5 seasons and grows slowly.

Overs against the de-vigged close by home moneyline: −0.6 (under 0.45), −1.2 (0.45–0.55), −0.9 (0.55–0.62) and **−2.2 (0.62+, n 1,926, z −1.98)**. Every bucket is under, so most of that is a general over bias. The heavy-home-favourite excess is about −1.2 pp and not significant.

This is the most transferable result of the brief. **Shadow lead F529-1:** for Kalshi MLB spread legs in 2027, prefer the NO side of "home favourite wins by 2+", and give home −1.5 YES no credit above the mid. Forward test only (§10).

---

## 4. Cross-sport synthesis: why the transfer fails, and where it survives

**The bound.** The share flag can matter only through Δ(exposure) × P(state flips the grade).
- NBA: the share's persistence is r 0.155, and the window flips about 2.6% of NO legs (52 / 1,983) and 2.0% of YES legs (21 / 1,050). Top against bottom tercile then moves the flip rate by at most about 1 pp, which is what we observed (−1.2 pp).
- NHL: the state flips about 5% of 1+ point floors and about 1.4% of placed NO legs [R].
- At a residual SD of about 0.3 per leg, a 1 pp tercile effect needs about 10,000 legs per tercile for t = 3. No sport supplies that in a season.

**Where it survives.** It survives only where the state changes the **shape of a game-level distribution** that a simple pricing formula ignores:
- **NHL** margin step at 2–3 goals. Our own pool's normal-margin formula misses it [R: CLA-343].
- **MLB** home-margin cap. The close prices most of it; the residual is about 1 pp, F529-1.
- **NCAAB** tight-game right-tail width. It is real in-sample but failed walk-forward as a three-bucket rule.

Basketball fouling adds to totals but not margins. Football's state compresses margins. Neither creates a step that a normal or empirical model around the close misses.

---

## 5. Impact on each objective

| Objective | Effect | Action |
|---|---|---|
| Protected star floors (*PROT YES) | Window or EN points make 0.6–2.5% of NBA YES hits [M] and about 5% of NHL 1+ floors [R]. High-share players hit floors no worse, slightly better (+0.4 vs −3.2) [M] | **No haircut, no tie-break.** *PROT stays mandatory on every YES player prop |
| Right-tail breakouts | The NBA closer's late FTs are 0.10 points per player-game, too small to create a breakout tail [M] | None |
| Independent extreme tail-total and spread boosters | NHL NO spread over 1.5/2.5 is the live exposure; use the over-3.5 rung or switch game [R]. NCAAB tight-game over tails are fatter, but NCAAB is off live tickets and the rule failed walk-forward [M]. MLB home −1.5 is about 1 pp rich, F529-1 [M]. NFL/NBA null [M] | Keep the CLA-343/437 NHL rung rule (shadow). F529-1 shadow only |
| Dabble 16-leg accuracy | No per-leg lift in any sport. A Dabble slip's miss count is driven by many independent legs, and a 1 pp state effect on 1–2 legs is below noise | None. Slips stay exactly 16 legs |
| Combo multiplier efficiency | Same-game pairing: NHL NO spread with NO Over 8.5/9.5 correlates only 0.05–0.11 [R]. NBA window points are total-adding and margin-neutral, so a points NO ceiling and a game-total NO share the foul-up risk. That is relevant only to banned NO ceilings | None for legal leg classes |
| Pre-bet / post-mortem audit | The state explains 14.6% of NBA NO-ceiling misses and 34% of NHL NO-spread misses [M, R] | **Add the DESPERATION_STATE post-mortem cause** (§9) |

---

## 6. Feature definitions (exact)

All "window" features are **realised** (post-game, audit only) unless marked *pre-game*.

| Name | Sport | Definition |
|---|---|---|
| `win_sec` | NBA, NCAAB, NCAAF, NFL | Last 120 game-clock seconds of the 4th quarter (or 2nd half in NCAAB) plus the last 120 seconds of every overtime period |
| `lead_at_win` | same | Home minus away score after the last play with ≥ 120 s left in regulation (NCAAB: the `m2` mark) |
| `foulup_state` | NBA, NCAAB | 3 ≤ abs(`lead_at_win`) ≤ 9 (NBA); 4 ≤ abs(`lead_at_win`) ≤ 9 (NCAAB) |
| `win_pts[player]` | NBA, NCAAB | Sum of `scoreValue` of scoring plays inside `win_sec` with the player as `participants[0]` |
| `lead_ft_pts[player]` | NBA, NCAAB | Part of `win_pts` from free throws while the player's team led before the play |
| `trail_pts[player]` | NBA, NCAAB | Part of `win_pts` scored while the player's team trailed before the play |
| `wpg` (*pre-game*) | NBA, NCAAB | Sum of `win_pts` over strictly earlier games ÷ games played (minutes > 0); require ≥ 5 games |
| `p_close_state` (*pre-game*) | NCAAB | Empirical P(abs(`lead_at_win`) ≤ 9) by abs(closing spread) bucket {<4, 4–9.5, 10–15, 16+}, fitted on strictly earlier dates |
| `kneel_flag[team]` | NFL, NCAAF | Any play in the game with "kneel" in its text by that team's offence |
| `lead_change_2m` | NBA, NCAAB, NFL, NCAAF | Leader's margin at the end of regulation minus at `win_sec` start |
| `en_sec`, `own_pull_sec`, `en_pts[player]`, `x6_pts[player]` | NHL | As CLA-158/248: seconds with the opposing / own goalie pulled (from `situationCode` or box seconds), points scored into an empty net / at six-on-five |
| `trunc_home` | MLB | Home team did not bat in the bottom 9th (home lead after the top of the 9th), or the game ended on a walk-off |
| `home_fav_rl` (*pre-game*) | MLB | Home de-vigged moneyline > 0.5 and the market is home −1.5 |

**Counterfactual grade** `ycf` (realised): grade the leg after removing the window or empty-net contribution.
- YES floor: (stat − `win_pts`) ≥ threshold.
- NO ceiling: (stat − `win_pts`) < threshold.
- NHL spread: margin minus EN goals.
- A leg is **state-decided** when `ycf ≠ y`.

---

## 7. Test plan per sport (what would change the verdict)

| Sport | Test | Data needed | Pass bar |
|---|---|---|---|
| NHL | Forward NO-spread rung test: over 3.5 vs 2.5 on the same games, graded by the margin ladder (CLA-343 `g343.jsonl` format) | ESPN finals after Dec 26 (unseal only by schedule) | Over-3.5 realised ≥ ask + 2 pp over ≥ 60 forward legs, game-clustered t ≥ 3 |
| NBA | Repeat §3.2 L3 with 2025-26 play-by-play (`data/nba_factors/summary_slim`, no clock coordinates needed) as a second season | Season with Kalshi asks | High-minus-low NO tercile gap ≤ −3 pp at t ≥ 3 in both seasons. Otherwise closed |
| NCAAB | H529-3: two-bucket tight-spread over-tail width, refit on Nov–Dec 2026, scored on Jan–Mar 2027 | `data/cbb/summaries` going forward | ΔBrier < 0 at t ≥ 3 on ≥ 1,500 test games. Research only (NCAAB off live tickets) |
| NFL | Play-by-play window (two-minute drill share of targets) when `play_by_play_*.csv.gz` becomes readable; QB/WR yardage NO ceilings vs book prop closes | nflverse pbp, prop closes | Requires a price; with no price it is design only |
| NCAAF | Kneel and backdoor tag on QB rushing and spread legs | ESPN summaries | Post-mortem counts only; no pre-game rule |
| MLB | F529-1: home-favourite −1.5 YES vs mid on 2027 Kalshi spread legs; check 2025 Sep–Oct when available | Kalshi MLB spread series asks, 2027 | Realised − mid ≤ −1 pp at t ≥ 3 over ≥ 2,000 legs, untouched holdout month |

Every test counts in the multiple-testing ledger (§10). Backtest 05 stays first. The Dec 27+ holdout stays sealed.

---

## 8. Prototype (Python, not executed)

The file is to be saved as `CLA-529_scripts/cla529_desperation_tag.py` if a Python-enabled worker picks this up. The block below is the specification. It reads ESPN summary JSON (NBA, NCAAB, NCAAF) or a CLA-248-style NHL goal list, and writes post-mortem rows. It never touches a database.

```python
"""CLA-529 desperation-state post-mortem tagger (research only, NOT EXECUTED).

Reads ESPN summary JSON for NBA/NCAAB/NCAAF, CLA-248 NHL goal rows, or MLB
linescores, plus graded leg rows; emits cla529.desperation.v1 rows.
No database access. No network. No order placement.
"""
from __future__ import annotations
import json, re, sys
from dataclasses import dataclass, asdict

WINDOW_S = 120
FOULUP = {"nba": (3, 9), "ncaab": (4, 9)}

def clock_s(txt: str) -> float:
    txt = (txt or "0").strip()
    if ":" in txt:
        m, s = txt.split(":", 1)
        return int(m) * 60 + float(s)
    return float(txt)

def final_period(sport: str) -> int:
    return {"nba": 4, "ncaab": 2, "ncaaf": 4, "nfl": 4}[sport]

def window_plays(summary: dict, sport: str):
    comp = summary["header"]["competitions"][0]
    home = next(c for c in comp["competitors"] if c["homeAway"] == "home")["id"]
    plays = summary.get("plays") or [p for d in summary.get("drives", {}).get("previous", []) for p in d.get("plays", [])]
    lastp = final_period(sport)
    out, lead_at = [], None
    for p in plays:
        per, s = p["period"]["number"], clock_s(p.get("clock", {}).get("displayValue"))
        h, a = float(p.get("homeScore", 0)), float(p.get("awayScore", 0))
        sign = 1 if (p.get("team") or {}).get("id") == home else -1
        v = float(p.get("scoreValue", 0)) if p.get("scoringPlay") else 0.0
        before = (h - a) - v * sign
        if per == lastp and s >= WINDOW_S:
            lead_at = h - a
        if per >= lastp and s <= WINDOW_S:
            pid = ((p.get("participants") or [{}])[0].get("athlete") or {}).get("id")
            out.append(dict(sign=sign, v=v, before=before, pid=pid,
                            ft="Free Throw" in (p.get("type") or {}).get("text", ""),
                            kneel=bool(re.search(r"kneel", p.get("text", ""), re.I))))
    return home, lead_at, out

def player_window_points(wp):
    agg = {}
    for r in wp:
        if r["pid"] is None or r["v"] <= 0:
            continue
        a = agg.setdefault(r["pid"], {"win_pts": 0.0, "lead_ft_pts": 0.0, "trail_pts": 0.0})
        a["win_pts"] += r["v"]
        if r["ft"] and r["before"] * r["sign"] > 0:
            a["lead_ft_pts"] += r["v"]
        if r["before"] * r["sign"] < 0:
            a["trail_pts"] += r["v"]
    return agg

def counterfactual(side: str, stat: float, thr: float, part: float) -> int:
    x = stat - part
    return int(x >= thr) if side == "yes" else int(x < thr)

@dataclass
class TagRow:
    schema: str
    sport: str
    game_id: str
    leg_id: str
    side: str
    market: str
    threshold: float
    realised: float
    y: int
    state: str          # FOULUP | EMPTY_NET | SIX_ON_FIVE | KNEEL | TRUNC_HOME | NONE
    state_part: float   # stat units contributed inside the state
    ycf: int
    state_decided: bool
    lead_at_window: float | None
    note: str = ""

def tag_leg(leg: dict, sport: str, lead_at, agg) -> TagRow:
    part = agg.get(leg["athlete_id"], {}).get("win_pts", 0.0) if sport in ("nba", "ncaab") else leg.get("state_part", 0.0)
    ycf = counterfactual(leg["side"], leg["realised"], leg["threshold"], part)
    lo_hi = FOULUP.get(sport)
    state = ("FOULUP" if lo_hi and lead_at is not None and lo_hi[0] <= abs(lead_at) <= lo_hi[1] else leg.get("state", "NONE")) if part else "NONE"
    return TagRow("cla529.desperation.v1", sport, leg["game_id"], leg["leg_id"], leg["side"], leg["market"],
                  leg["threshold"], leg["realised"], leg["y"], state, part, ycf, ycf != leg["y"], lead_at)

def selftest():
    assert clock_s("1:38") == 98 and clock_s("12.4") == 12.4
    assert counterfactual("no", 25, 25, 3) == 1 and counterfactual("yes", 25, 25, 3) == 0
    wp = [dict(sign=1, v=1, before=4, pid="7", ft=True, kneel=False),
          dict(sign=-1, v=3, before=5, pid="9", ft=False, kneel=False)]
    agg = player_window_points(wp)
    assert agg["7"]["lead_ft_pts"] == 1 and agg["9"]["trail_pts"] == 3
    print("selftest ok")

if __name__ == "__main__":
    if "--selftest" in sys.argv:
        selftest()
```

The jq programs that produced every number in §3 are in `CLA-529_scripts/README.md` and are the executed reference implementation of `window_plays` and `player_window_points` for NBA and NCAAF.

---

## 9. Shadow-output schema `cla529.desperation.v1`

One row per graded leg in the post-mortem pass. This is audit only and is never read by the placer or the pool.

| Field | Type | Meaning |
|---|---|---|
| `schema` | str | `cla529.desperation.v1` |
| `sport` | str | `nba`, `ncaab`, `nfl`, `ncaaf`, `nhl`, `mlb` |
| `game_id`, `leg_id` | str | ESPN or NHL game id; Kalshi ticker plus side |
| `side`, `market`, `threshold` | str, str, num | Leg definition |
| `realised`, `y` | num, int | Final stat / margin and the grade |
| `state` | str | `FOULUP`, `EMPTY_NET`, `SIX_ON_FIVE`, `KNEEL`, `TRUNC_HOME`, `NONE` |
| `state_part` | num | Stat units (points, goals, yards, runs) earned inside the state |
| `ycf`, `state_decided` | int, bool | Grade without the state part; whether the state flipped the grade |
| `lead_at_window` | num/null | Leader margin at the start of the state window |
| `wpg_asof` | num/null | NBA/NCAAB pre-game as-of window-points rate (logged, not used) |
| `ticket_ids` | list | Tickets carrying the leg (for reuse exposure, as CLA-437) |
| `written_at` | str | ISO time; must be after the game's final |

Weekly aggregate: state-decided share of misses by sport × leg class, with a game-clustered SE. Watch thresholds (alert only):
- NHL NO spread over 1.5/2.5: state-decided share of misses > 40%.
- MLB home −1.5 YES: realised − mid < −3 pp over 200 legs.

---

## 10. Hypotheses for Maya, and the multiple-testing ledger

| ID | Hypothesis | Status |
|---|---|---|
| F529-1 | MLB home-favourite −1.5 YES is about 1 pp over its de-vigged price because of bottom-9th truncation and the walk-off cap | Shadow lead; pooled z −1.63, 4 of 5 seasons negative. Needs a 2027 Kalshi forward test |
| H529-2 | NBA high-`wpg` players' points NO ceilings miss more than the ask | Null (−1.2 pp vs low tercile, < 1 SE); NO ceilings banned. **Closed** |
| H529-3 | NCAAB tight-spread (< 4) games have a fatter over-tail (+2–3 pp at close + 15) | In-sample consistent across months; the pre-registered three-bucket rule failed walk-forward. Retest on a fresh season only, research only |
| H529-4 | NFL/NCAAF desperation state compresses margins (backdoor), so favourite alt-spread YES legs are rich | NCAAF mechanism measured (−0.6 to −1.5 margin change); the NFL game-level proxy is null. Needs prop or alt-line prices |
| H529-5 | Kneel-downs make the leading QB's rushing NO floors miss | Post-mortem count only |

**Ledger.** Versions tested in this brief (each counts once):
- NBA: as-of tercile on NO 85c+ and on YES (2); tails O/U/F/D (4).
- NCAAB: tails O/U/F/D (4).
- NFL: tails × 2 splits (8).
- MLB: run line pooled (1); totals by home moneyline (1).

That is **20 looks**. Bonferroni at 20 puts the two-sided 5% bar at |z| ≥ 3.0. Nothing here comes close: the largest market-facing |z| is 1.98 (MLB heavy-home overs, explained mostly by a general over bias) and 1.63 (F529-1). Descriptive mechanism tables are not counted.

## 11. Promotion criteria (unchanged house bar)

A candidate from this brief can reach Blaine only if it meets all of these:
1. Forward, real-fee t ≥ 3.0 against the Kalshi mid (not against our model).
2. Chronological walk-forward with one untouched holdout month, scored on hit rate, calibration (reliability by decile), Brier and log-loss, with sample sizes.
3. It survives Maya's six gates: fees, leakage, sample size, proxy-price, multiple testing (ledger above) and the empty-book mid anchor.
4. Paper-tested on single contracts first.

A passing candidate becomes a **shadow** leg-probability adjustment first. Never a veto on *PROT YES floors, never a reason to step to a tighter rung, never an NCAAB live leg, and Dabble stays at 16 legs.

## 12. Files

| File | Rows | What |
|---|---:|---|
| `CLA-529_scripts/nba_end.jsonl` | 344 | Per NBA game: lead at 2:00, end-of-regulation margin, window points/leader FT/FTA/trailer points by side, window fouls, per-player window points, box names, points and minutes |
| `CLA-529_scripts/nba_pg.jsonl` | 7,578 | NBA player-games with window points, leader FT points, trailer points and a name key for joins |
| `CLA-529_scripts/cfb_end.jsonl` | 313 | NCAAF per game (one game with an ESPN UTC date of Dec 27 was dropped from the file unread; every analysis pass had already filtered it out): margin and total at 2:00 and at the end of regulation, kneel count, ESPN spread and total |
| `CLA-529_scripts/README.md` | — | Every program as run |

Line references (`niche_micro_stats_catalog.md:80`) are to the file as read at 01:05 PT on Dec 28.
