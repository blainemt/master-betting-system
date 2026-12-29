# CLA-656: Live and sharp-market integration × C. Simulation & Correlation

**Worker 4 · Dec 28, 2026 · research, spec and shadow prototype only.** No bets were placed, no RFQs were sent, no production code was edited, no daemons were touched and nothing was committed. No SQLite database was opened. Every graded row is from a game before Dec 27, 2026; the Dec 27+ holdout stays sealed. The one Dec 28 file read, `data/prewarm_pool/latest_pool.json` (04:31 PT), holds quotes only. Scope is the core 6 sports. NCAAB appears in the research panels but stays off live tickets.

Runner constraint: `python3` needed approval, so every number below came from inline jq over JSON/JSONL extracts. `CLA-656_scripts/cla656_simcorr_live_gate.py` is an **unexecuted** port of the jq shadow stage. Programs and golden values are in `CLA-656_scripts/README.md`.

---

## 0. Bottom line

1. **Steam does not spread to correlated legs in any way we can use.** A leg whose own quote stayed flat while its teammates' legs, its ladder or its game's side legs drifted shows a slope near zero: 8 of 8 cells in the final window and 7 of 8 in the steam window are within 1.1 SE. In NBA props (2,037 legs, 84 games), b = 0.88 ± 0.83 for 1¢ of teammate drift, so any effect is under 1¢. Group drifts are also small (SD 0.3 to 2.4¢), because Kalshi re-quotes a game's ladders together. **Rule: re-quote the whole game on steam or news, then use each leg's own fresh mid. Never shift a leg's p because a correlated leg moved.**
2. **There is no date-level factor at market mids.** The date-level over/under residual variance ratio is NBA 1.01 (17 dates), NHL 0.72 (14), NCAAB 1.26 (20, within noise). It is uncorrelated with date-level pre-game drift and has no lag-1 persistence. So the Dabble day-level excess (VR 2.13, CLA-471) comes from the **engine's** probabilities, not the slate. **A Dabble 16 slip priced at mid-consistent probabilities should be modelled as independent legs.** At VR 2.13 and 96.5% legs, P(3+ misses) is 6.2% against 1.7% independent.
3. **In-game NBA, the shared factor is the game script, and it hits both teams.** At halftime, a margin of 18+ points cuts second-half points for ppg ≥ 10 scorers by 1.35 (leader, z −3.2) and 0.89 (trailer, z −1.9). The effect holds in both date halves. Once state means are removed, teammates are uncorrelated (−0.05 to +0.02). Opponents' residuals correlate more as the margin grows: 0.026 close, 0.058 at 10–17, 0.094 ± 0.040 in blowouts. A walk-forward OLS with margin terms improves second-half points MSE by 0.26 (t −1.6) and 0.32 (t −1.9) on the larger fold but loses on the small fold. **Shadow lead S656-1 only.** For an 85% live points floor, the implied shift is about −8 pp for the leader and −5 pp for the trailer, if the live mid ignores the score. That condition is untested: only 31 placed live legs in 5 games had a halftime-state join.
4. **Halftime threes have no state problem.** The CLA-605 halftime Poisson `p1` is calibrated in blowouts (YES 0.618 vs 0.624; NO 0.906 vs 0.902), and same-game dependence conditional on `p1` is about 0 (team −0.04 ± 0.02, opponent +0.01 ± 0.02).
5. **Correlation changes ticket membership, never probability.** This is unchanged from CLA-282/380/471/563/642, and nothing here overturns it: correlation credit = 0, one leg per player, switch player when the safer rung is capped, at most 2 NHL NO-points legs per team, and MLB/NHL tail-total NO plus margin NO count as one exposure. Anti-aligned pairs are flagged at ticket level only (CLA-471: R4/R5 rescue 0 tickets).
6. **Shadow run on the Dec 28 04:31 PT pool (171 legs, 14 games):** BLOCK 122 (`*PROT` YES under 96¢ at the mid), HOLD_REQUOTE 49 (quotes over 2 h old at evaluation; no book-change stamp, so the steam gate is NOT_EVALUATED). **0 legs are eligible right now.** 76 `*PROT` legs are second legs on the same player; the builder must switch player instead.

Tested in this brief: 6 versions, 0 promoted (§9).

---

## 1. Questions and data

The brief asks how simulation and correlation should interact with (a) sharp-book steam and injury news from The Odds API 5-minute feed and (b) live in-game state, and how that should gate or boost legs before placement. Simulation and correlation can matter in three places:

| Where | Question | Test |
|---|---|---|
| Pre-game, within a game | When correlated legs move and mine doesn't, is mine stale? | P1 (final hour), P2 (steam window) |
| Pre-game, across games | Is there a slate-wide over/under factor that steam predicts? This is the Dabble day-level problem. | P3 |
| In-game | Does live state create dependence or a mean shift that a live p must carry? | P4, P4b, P5, P6, P7 |

| Input | Rows | Window |
|---|---|---|
| `CLA-635_scripts/st635.jsonl` → `x656.jsonl` (H and L widths at most 5¢) | 27,322 legs (NBA props, NHL points, NCAAB spread/total/ML) | Dec 3–26 |
| `CLA-628_scripts/half_nba.jsonl` → `ht656_nba.jsonl` | 2,347 player-games, ppg ≥ 10, at least 5 prior games | Oct 20 – Dec 26 |
| `CLA-605_scripts/ht_legs.jsonl` | 1,393 threes legs open at the half | Dec 3–25 |
| `CLA-644_scripts/j644.jsonl` → `pl656_nba_state.jsonl` | 2,654 placed NBA legs joined to halftime state (of 4,498) | Nov – Dec 26 |

**Over-direction convention.** `o = +1` for YES on player props and totals and `−1` for NO. For spreads and moneylines, `o` is signed toward the first team in the event code. Over-residual: `e = (y − mid)·o`. Group drift is the mean of `(mid_t1 − mid_t0)·o` over **other units** in the group. Units are players (props), rungs (totals) or rung-teams (spread/ML). Groups are team (props), the TOT ladder (totals) or SIDE (spread and ML together).

---

## 2. What was already established (not re-tested)

| Finding | Source |
|---|---|
| The mid is the leg probability; it is calibrated at every horizon, width and phase. The ask is about 1 pp high. | CLA-103/184/274/648/652 |
| Kalshi steam is absorbed by the current mid; book steam passes through; walk-forward momentum is null | CLA-113/594/635/638 |
| Injury news is priced and acts as a re-quote trigger. Kalshi lags ESPN 10–20 min. | CLA-114/635/642 |
| No staleness contagion (non-directional): a flat leg hits at its mid when another leg in the game moves 3¢+ or a teammate's label changes | CLA-642 B1 |
| Steam/news games add no pairwise dependence | CLA-642 A1 |
| Same-team residual ρ: NHL +0.119 ± 0.030 (NO points), NBA ≈ 0; cross-game ≈ 0 | CLA-642 A2 |
| Four-factor copula loses to the product of asks; correlation overlay null walk-forward | CLA-282, CLA-380-O1, CLA-471 |
| Stacked same-player legs: the shortfall is all `*PROT` under 96¢ and unprotected YES | CLA-471 |
| total × margin coupling ∝ σ_M/μ_T (MLB 0.42, NHL 0.21, basketball ≈ 0) | CLA-563 |
| Live legs hit about 85% whatever the ask; legs placed after the start run −4.1 pp vs ask | CLA-641/644 |
| `sharp_age_min` is the cache file's age, and the Odds API `last_update` is the poll stamp, so the steam gates are blind | CLA-635/650 |

The new tests target what those leave open: the **directional** version of contagion, the **date-level** factor at market mids, and **in-game state dependence**.

---

## 3. Results

### 3.1 P1/P2: directional contagion (does correlated drift predict a flat leg?)

Each target leg (mid 0.80–0.97, widths at most 5¢) is regressed on `Dt`, the same-group drift of other units over the same window. Slope `b` is centred, with game-clustered SE.

**P2, steam window F→H (at least 2 h), outcome against the H mid:**

| Sport | Group | Own quote | n | Games | SD of `Dt` | b | SE | Hit / mid in flat-`Dt` bucket |
|---|---|---|---:|---:|---:|---:|---:|---|
| NBA | team (props) | flat | 2,037 | 84 | 0.7¢ | +0.88 | 0.83 | 0.899 / 0.891 (n 1,998) |
| NBA | team | moved | 2,270 | 84 | 0.9¢ | −0.97 | 0.98 | 0.867 / 0.877 |
| NHL | team | flat | 284 | 74 | 0.6¢ | −2.90 | 3.66 | 0.896 / 0.875 |
| NHL | team | moved | 221 | 67 | 0.8¢ | −1.02 | 1.61 | 0.898 / 0.867 |
| NCAAB | TOT ladder | flat | 154 | 78 | 0.8¢ | +1.28 | 2.09 | 0.960 / 0.895 |
| NCAAB | TOT ladder | moved | 145 | 75 | 2.4¢ | −0.31 | 1.65 | 0.902 / 0.879 |
| NCAAB | SIDE | flat | 260 | 168 | 1.6¢ | −0.90 | 1.10 | 0.925 / 0.927 |
| NCAAB | SIDE | moved | 276 | 166 | 1.6¢ | **+2.97** | **1.18** | 0.897 / 0.890 |

**P1, final window H→L (at least 30 min), outcome against the L mid:** the SD of `Dt` is 0.3–1.2¢ and all 8 slopes are within 1.1 SE. For example, NBA flat: b −0.54 ± 1.42 (n 2,988); NCAAB total flat: +1.25 ± 1.59 (n 1,822).

Reading:
- Group drifts are tiny. Kalshi moves a game's ladders together, so there is rarely a "stale rung while the others moved" state to exploit. In NBA, only 39 of 2,037 flat legs had teammate drift of 2¢ or more in either direction.
- The one cell at |t| ≥ 2 is NCAAB SIDE among legs that already moved (t 2.5). It is 1 of 16 cells, it sits on an NCAAB market that never goes on a live ticket, and it is in-sample. It is logged as a dead end, not a lead.
- The largest plausible effect is |b|·SD(Dt) ≤ about 1¢ of probability. The Brier change from such an offset is bounded by about (0.01)² = 0.0001, below every Brier gain that has survived walk-forward here. **Closed.**
- The level differences (for example NBA flat 0.899 vs 0.891) reflect the side mix and are known. NO legs sit slightly above the mid (CLA-184/273); this is not contagion.

### 3.2 P3: date-level over/under factor (the Dabble day-factor question)

For each date, F is the mean over games of the game-mean over-residual (centred on the sport mean). The null variance is V0 = Σ_g ē_g²/G².

| Sport | Dates | Legs | VR = ΣF²/ΣV0 | SD of F | corr(F, date drift F→L) | corr(F, YES share) | lag-1 |
|---|---:|---:|---:|---:|---:|---:|---:|
| NBA | 17 | 8,022 | 1.01 | 2.6 pp | −0.36 | −0.14 | 0.06 |
| NCAAB | 20 | 7,828 | 1.26 | 3.5 pp | 0.16 | 0.37 | −0.07 |
| NHL | 14 | 1,302 | 0.72 | 4.1 pp | −0.28 | −0.06 | 0.17 |

With 14–20 dates, the SE of VR is about √(2/k) ≈ 0.32–0.38, and the SE of each correlation is about 0.23–0.27. Every entry is consistent with no date factor. **Market-mid legs carry no slate-level over/under factor, and pre-game drift does not predict one.**

What this means for Dabble 16: CLA-471 found Dabble miss variance of 2.13, concentrated by day (Oct 29–30). CLA-642 I1 found Dabble engine errors clustering by team-side. The dependence is therefore an engine property. A Dabble leg priced at `min(engine p, mid-consistent p)` (CLA-184) should behave as independent. Beta-binomial over 16 legs:

| Leg p | VR | P(16/16) | P(15/16) | P(3+ misses) |
|---|---:|---:|---:|---:|
| 0.950 | 1.00 | 0.440 | 0.371 | 4.3% |
| 0.950 | 2.13 | 0.585 | 0.216 | 9.8% |
| 0.965 | 1.00 | 0.566 | 0.328 | 1.7% |
| 0.965 | 2.13 | 0.689 | 0.176 | 6.2% |

Overdispersion *raises* the all-hit probability but more than triples the chance of a slip that misses 3 or more. If the Dabble payout pays at 15/16, overdispersion is harmful on net. That is the case for anchoring Dabble leg probabilities to the mid rather than modelling day factors.

### 3.3 P4/P4b/P6: in-game NBA second half by halftime state

There are 2,347 player-games (ppg ≥ 10, as-of). The residual is `r = H2 points − player's prior H2 mean`. State is the team's halftime margin.

**P4 state means (game-clustered z):**

| Halftime state | Leading: n / games / mean r / z | Trailing: n / games / mean r / z |
|---|---|---|
| Close (\|m\| < 10) | 633 / 145 / **+0.64** / 3.77 | 617 / 144 / −0.03 / −0.16 |
| Mid (10–17) | 346 / 76 / −0.40 / −1.79 | 319 / 75 / +0.13 / 0.37 |
| Blowout (≥ 18) | 148 / 34 / **−1.35** / −3.19 | 153 / 35 / **−0.89** / −1.86 |

**P4b split at Nov 25:** blowout leader −1.93 then −0.88; blowout trailer −1.36 then −0.41; close leader +0.61 then +0.66. Every sign holds in both halves.

**P4 residual dependence after removing state means** (pair algebra as in CLA-642 A2, game-clustered SE):

| State | Players | Games | Teammate ρ | Opponent ρ |
|---|---:|---:|---|---|
| Close | 1,381 | 160 | −0.050 ± 0.017 | +0.026 ± 0.015 |
| Mid | 665 | 77 | +0.022 ± 0.027 | +0.058 ± 0.020 |
| Blowout | 301 | 35 | −0.010 ± 0.029 | +0.094 ± 0.040 |

Teammates compete for shots in close games (a small negative ρ). Opponents share the game's second-half pace and garbage time, and that sharing grows with the margin.

**P6 walk-forward OLS, H2 points.** M0 uses the prior H2 mean and the H1 surprise. M1 adds lead ≥ 18, trail ≥ 18 and close lead. M2 adds |m|/10 on top of M1. Ridge 1 on non-intercept terms.

| Fold | Train / test | M0 MSE | ΔMSE M1 | ΔMSE M2 | M1 coefficients (lead18, trail18, close lead) |
|---|---|---:|---|---|---|
| 1 | 1,155 / 203 (Nov 20 – Dec 4) | 26.95 | +0.461 ± 0.545 | +0.484 ± 0.541 | −1.69, −1.16, +0.78 |
| 2 | 1,358 / 989 (Dec 5–26) | 24.31 | **−0.256 ± 0.158** | **−0.323 ± 0.169** | −1.49, −0.98, +0.63 |

The pooled ΔMSE for M1 is about −0.13, and fold 2 reaches t −1.6 (M1) and −1.9 (M2). Coefficients are stable in sign and size across folds. The H1 surprise coefficient is only 0.011–0.018: first-half scoring barely carries into the second half, consistent with CLA-605/611. **Shadow lead S656-1, not promoted: forward t is below 3 and the live-mid comparison has not been run.**

Converting to a live leg, with residual SD 5 points and a normal floor: a live 85% points floor becomes about 77% if the team leads by 18+ at the half and about 80% if it trails by 18+. A 90% floor becomes about 84% and 86%. This matters only if the **live Kalshi mid ignores the score**, which is unlikely and untested. The live NBA ask premium (0.7 → 2.2 pp in the final minute, CLA-651) and the 85% live hit rate (CLA-644) say only that something is missing in live pricing.

### 3.4 P5: halftime threes (CLA-605 `p1`) by blowout

| Side | State | n | Games | Hit | Halftime p1 | Pregame mid | z (vs p1) | Brier p1 | Brier pregame mid |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|
| NO | blowout ≥ 15 | 308 | 22 | 0.906 | 0.902 | 0.887 | 0.33 | 0.0583 | 0.0831 |
| NO | close | 951 | 66 | 0.913 | 0.902 | 0.890 | 1.19 | 0.0631 | 0.0782 |
| YES | blowout ≥ 15 | 34 | 22 | 0.618 | 0.624 | 0.855 | −0.07 | 0.2091 | 0.2813 |
| YES | close | 100 | 55 | 0.650 | 0.650 | 0.853 | 0.00 | 0.2260 | 0.2671 |

Same-game ρ conditional on `p1`: blowout team −0.040 ± 0.023 and opponent +0.010 ± 0.016; close −0.019 ± 0.014 and +0.004 ± 0.012. **The state shift is a points/minutes effect, not a threes effect.** A make-count halftime model needs no margin term, and threes legs open at the same half can be treated as independent given `p1`.

### 3.5 P7: placed NBA legs by realized halftime state (attribution only)

Halftime state is post-placement information for pregame legs, so this is a post-mortem dimension, not a gate.

| Class | Close | Mid 10–17 | Blowout leader | Blowout trailer |
|---|---|---|---|---|
| `prop_no_ceiling` | 749 legs: +3.3 pp vs ask, z 2.57 | 435: −4.1, z −1.88 | 107: −3.9, z −0.99 | 87: +2.8, z 1.11 |
| `std_prop_yes` | 458: +1.7, z 0.97 | 205: −2.0 | 40: +5.7, z 3.29 (13 games) | 46: −10.0, z −1.13 |
| `prot_floor_yes` | 199: −1.6 (10 games) | 83: −13.3 (3 games) | 14 (1 game) | 14 (1 game) |

The YES-floor shortfall on blowout trailers (−10 to −17 pp) matches P4's trailer effect, but blowout leaders run the other way. Cells are 1–14 games. Live placed legs: 31 legs in 5 games (close: 0.76 hit vs 0.897 ask). **The only output here is a post-mortem field, `ht_state`, so script-driven misses can be counted on future tickets.**

---

## 4. Integration spec: timing, staleness, and gate/boost by leg class

### 4.1 Timeline per slate (PT)

| Time | Action | Simulation/correlation role |
|---|---|---|
| T−24 h to T−6 h | First pool build. Quotes are ranked at the mid. | None. First-quote horizon is calibrated (CLA-642 D1). |
| T−6 h to T−90 min | 5-minute Odds API polls build the book-change log (§5, F3). ESPN injury poll. | Count same-game exposure. No p shift. |
| NHL ≈ 2:30 PM PT / NBA T−90 to T−30 min | Goalie and injury reports. **Any status change in a game → HOLD_REQUOTE for the whole game** (NHL: the whole team). Wait 20 min for Kalshi to catch up with ESPN (CLA-114), then re-pull the orderbook. | Re-run the ticket lint on the fresh mids. |
| T−30 min to T−2 min | Final re-quote. Quote age at submit must be 10 min or less. Game steam sync: if any Kalshi leg in the game moved 3¢+ in the last 60 min, or the sharp consensus moved 2 pp+, re-quote every leg in that game. | **Never** shift a leg's p for a correlated leg's move (P1/P2). |
| In play | Default: BLOCK (`LIVE_NEEDS_STATE_P`). Allowed only with a live p that carries state (shadow S656-1 for NBA points floors from Q3 on). | Opponent ρ rises with margin (P4), so flag anti-aligned cross-team pairs in lopsided games. |
| Post-game | Post-mortem fields: `ht_state`, `same_game_k`, `anti_pairs`, `alt_player_used`, quote vintage. | Feeds the S656-1 forward test and the CLA-471 counterfactuals. |

### 4.2 Gate/boost table by the brief's priorities

| Priority | Gate (blocks or holds) | Boost (changes rank or allocation, never p) | Evidence |
|---|---|---|---|
| Protected star floors (`*PROT` YES) | `PROT_UNDER_96` on the mid. Injury or status change in the game → HOLD. In play → BLOCK. | None from correlation. Rank by fresh mid. One leg per player: if the safer rung is capped, **switch player** (`ALT_SAME_PLAYER_SWITCH_PLAYER`). | CLA-471 36/36 at 96¢+; CLA-306 |
| Right-tail breakouts | Same-player stacks are not allowed (stack legs −3.8 pp at the ask, CLA-282). Treat as YES `*PROT` only. | Teammate drift adds nothing (P2). Creator-out context stays a shadow (CLA-609). | P2; CLA-282/609 |
| Extreme tail-total/spread boosters | MLB/NHL tail-total NO plus margin NO in the same game = **one exposure** for caps. Game exclusivity per booster stays shadow (BX1). | Cross-game boosters are independent at the mid (cross-game ρ ≈ 0, date VR ≈ 1). Spread boosters across games freely. | P3; CLA-563/642 |
| Dabble 16 | Exactly 16 legs. Leg p = min(engine, mid-consistent). Shadow cap: at most 2 legs per team-side (CLA-642 I1). Shadow lint: same-side share across the slip (D563-SIDE). | Prefer legs with a market mid over engine-only legs. The day factor is in the engine, not the slate (P3). | P3; CLA-471/563/642 |
| Combo multiplier efficiency | Correlation credit 0. | Prefer cross-game legs. Positive same-game dependence raises P(all hit) only slightly, and RFQ makers already charge for it (CLA-268, CLA-471 fill efficiency). | CLA-268/380/471 |
| Pre-bet audit | Steam gate `NOT_EVALUATED` (not PASS) when the book-change stamp is missing. Quote-age hold. | n/a | CLA-650 |
| Post-mortem | Add `ht_state` (§3.5), `anti_pairs`, `same_game_k`. | n/a | P7 |

---

## 5. Feature definitions (exact)

- **F1 `p_leg`.** `quote_class` is `ONE_SIDED` if bid < 0.30, `TIGHT` if ask − bid ≤ 0.05, `WIDE_5_7C` if ≤ 0.07, otherwise `WIDE_BID_BACKED`. `p_leg = (ask + bid)/2` unless the class is `ONE_SIDED`, in which case `p_leg = ask`. This avoids the CLA-471 empty-book trap.
- **F2 `game_kalshi_move_60m`.** max over Kalshi legs in the game of `|mid_now − mid_{now−60m}|`, using legs with width at most 5¢ at both ends.
- **F3 `book_change_utc[event, market, outcome, book]`.** Keep a ring buffer of 5-minute Odds API polls. Use the most recent poll time at which the American price differs from the previous poll. This replaces the poll stamp and the cache mtime, neither of which is a book update time (CLA-635/650). If fewer than 2 polls exist, the value is `null` and the gate is `NOT_EVALUATED`.
- **F4 `sharp_move_60m[event]`.** Max over spread, total and ML of `|p_devig_now − p_devig_{now−60m}|`, using power devig (CLA-188) at the median of books whose F3 changed within 60 min.
- **F5 `news_flag[event]`.** Any ESPN status transition (`fi → li` style) for a player on either team within 60 min. For NHL, scope it to the team.
- **F6 `same_player_rank`.** Rank of the leg by `p_leg` within `(game_key, player_key)`. `player_key` is the third ticker segment with digits stripped. Rank > 1 → `ALT_SAME_PLAYER_SWITCH_PLAYER`.
- **F7 `anti_aligned`.** A `*PROT` YES prop on team T in the same ticket as a spread NO "T wins by over X". The flag is ticket-level. For deep tails (spread NO at 95¢+), the joint cost is under 0.2 pp, so it is lint only.
- **F8 `nhl_no_team_count`.** NHL player NO-points legs per (game, team) on a ticket. Cap 2.
- **F9 `ht_state`.** Team margin at the half: `close` (< 10), `mid` (10–17), `blowLead` (≥ 18), `blowTrail` (≤ −18). Live use is shadow only; post-mortem use always.
- **F10 `p_live_state` (shadow, S656-1).** For NBA points YES floors in Q3 or later: `Φ(Φ⁻¹(p_live_mid) + d/5)`, with d = −1.49 (blowLead), −0.98 (blowTrail), +0.63 (close lead), else 0. Logged beside the live mid and never used for placement.

---

## 6. Pseudocode

```
for game in slate:
    legs = pool[game]
    if any(news_flag[game]) or game_kalshi_move_60m[game] >= 0.03 or sharp_move_60m[game] >= 0.02:
        HOLD_REQUOTE(game); wait until max(news_time + 20 min, now); refresh orderbooks
    for leg in legs:
        leg.p = p_leg(leg.ask, leg.bid)            # F1, no correlation, steam or news shift
        block if PROT YES and leg.p < 0.96
        block if sport == NCAAB
        block if phase == live and no live state p
        hold  if quote_age > 10 min
        not_evaluated(steam) if book_change_utc missing   # never PASS
ticket builder (unchanged objective: maximise product of p at the target rung):
    one leg per player (F6), switching player when the safer rung is capped
    NHL NO points <= 2 per team (F8)
    MLB/NHL tail-total NO + margin NO in one game = one exposure unit
    anti-aligned pairs (F7): drop the game leg first if the pair is kept for structural reasons
    p_ticket = product(leg.p)      # corr_credit = 0
log shadow: p_live_state (F10) for in-play NBA points floors; ht_state post-game
```

---

## 7. Shadow output

### 7.1 Schema (`shadow_cla656_*.jsonl`, one row per pool leg)

| Field | Type | Meaning |
|---|---|---|
| `gen_utc` | ISO string | Time of the pool snapshot |
| `brief` | `"CLA-656"` | |
| `ticker`, `game_key`, `sport`, `kind`, `side`, `player`, `team`, `phase`, `start_utc` | | From the pool; `team` is parsed from the ticker (NBA props and game lines) |
| `ask`, `bid`, `width` | float | Side quotes |
| `quote_class` | enum | F1 |
| `p_leg`, `p_source` | float, `mid`/`ask` | F1 |
| `corr_credit` | 0 | Always 0 |
| `block[]` | `PROT_UNDER_96`, `NCAAB_OFF_TICKET`, `YES_PROP_NOT_PROT`, `LIVE_NEEDS_STATE_P`, `OWN_INJURY_TAG_HOLD` | |
| `flag[]` | `ALT_SAME_PLAYER_SWITCH_PLAYER`, `ANTI_ALIGNED_WITH_OWN_TEAM_SPREAD_NO`, `ANTI_ALIGNED_DROP_GAME_LEG_FIRST`, `NHL_TAIL_MARGIN_ONE_EXPOSURE` | |
| `hold[]` | `REQUOTE_STALE_QUOTE_GT10MIN`, `REQUOTE_GAME_STEAM_SYNC`, `STEAM_GATE_NOT_EVALUATED_NO_BOOK_STAMP` | |
| `verdict` | `BLOCK` > `ALT_ONLY` > `HOLD_REQUOTE` > `ELIGIBLE` | Precedence |
| Live rows add `p_live_mid`, `p_live_state`, `ht_state` | | F9/F10 shadow |

### 7.2 Dec 28, 04:31 PT pool (S1, jq stage as run)

```
jq -c '"2026-12-28T12:31:10Z" as $gen | .legs as $L | ($L | map(. + {seg:(.ticker|split("-")[2]), tw:((.side_ask // 0) - (.side_bid // 0))} | . + {tm:(if .kind=="prot_prop" then (if .sport=="NBA" then .seg[0:3] else null end) else (.seg|gsub("[0-9]";"")) end), pid:(if .kind=="prot_prop" then (.seg|gsub("[0-9]";"")) else null end), qc:(if (.side_bid // 0) < 0.30 then "ONE_SIDED" elif .tw <= 0.05 then "TIGHT" elif .tw <= 0.07 then "WIDE_5_7C" else "WIDE_BID_BACKED" end)} | . + {p_leg:(if .qc=="ONE_SIDED" then .side_ask else ((.side_ask + .side_bid)/2) end)})) as $M | ($M | map(select(.kind=="spread" and .side=="no")) | map(.game_key + "|" + .tm)) as $SPNO | ($M | map(select(.pid != null)) | group_by(.game_key + .pid) | map({key:(.[0].game_key + .[0].pid), value:(max_by(.p_leg)|.ticker)}) | from_entries) as $PRIM | ($M | map(select(.sport=="NHL" and (.kind=="team_total" or .kind=="spread") and .side=="no")) | group_by(.game_key) | map(select(length>1)) | map(.[0].game_key)) as $NHLC | $M[] | . as $r | (if (.kind=="prot_prop" and .side=="yes" and .p_leg < 0.96) then ["PROT_UNDER_96"] else [] end) as $b1 | (if (.sport=="NCAAB") then ["NCAAB_OFF_TICKET"] else [] end) as $b2 | (if (.phase=="live") then ["LIVE_NEEDS_STATE_P"] else [] end) as $b3 | (if ((.injury_status // "") | test("Out|Doubtful|Questionable|Day-To-Day";"i")) then ["OWN_INJURY_TAG_HOLD"] else [] end) as $b4 | ((if (.pid != null and $PRIM[.game_key + .pid] != .ticker) then ["ALT_SAME_PLAYER_SWITCH_PLAYER"] else [] end) + (if (.kind=="prot_prop" and .tm != null and ($SPNO | index($r.game_key + "|" + $r.tm)) != null) then ["ANTI_ALIGNED_WITH_OWN_TEAM_SPREAD_NO"] else [] end) + (if (.kind=="spread" and .side=="no" and ([$M[] | select(.kind=="prot_prop" and .game_key==$r.game_key and .tm==$r.tm)] | length) > 0) then ["ANTI_ALIGNED_DROP_GAME_LEG_FIRST"] else [] end) + (if (($NHLC|index($r.game_key)) != null and .sport=="NHL" and .side=="no") then ["NHL_TAIL_MARGIN_ONE_EXPOSURE"] else [] end)) as $fl | ["REQUOTE_STALE_QUOTE_GT10MIN", "STEAM_GATE_NOT_EVALUATED_NO_BOOK_STAMP"] as $hold | (($b1 + $b2 + $b3 + $b4)) as $blk | {gen_utc:$gen, brief:"CLA-656", ticker, game_key, sport, kind, side, player, team:.tm, phase, start_utc, ask:.side_ask, bid:.side_bid, width:((.tw*100|round)/100), quote_class:.qc, p_leg:((.p_leg*10000|round)/10000), p_source:(if .qc=="ONE_SIDED" then "ask" else "mid" end), corr_credit:0, block:$blk, flag:$fl, hold:$hold, verdict:(if ($blk|length)>0 then "BLOCK" elif ($fl|index("ALT_SAME_PLAYER_SWITCH_PLAYER")) != null then "ALT_ONLY" else "HOLD_REQUOTE" end)}' data/prewarm_pool/latest_pool.json
```

Result: 171 legs in 14 games. **BLOCK 122** (all `PROT_UNDER_96`: 122 of the 124 NBA `*PROT` YES legs have a mid under 96¢, mostly asks of 0.96–0.99 with bids 3–6¢ lower). **HOLD_REQUOTE 49.** Quote classes: TIGHT 83, WIDE_5_7C 67, WIDE_BID_BACKED 21, ONE_SIDED 0.

Flags:
- `ALT_SAME_PLAYER_SWITCH_PLAYER` on 76 legs.
- `ANTI_ALIGNED_WITH_OWN_TEAM_SPREAD_NO` on all 124 props, because every NBA team in the pool has a deep spread NO at 97–98¢. Joint cost is under 0.2 pp, so this is lint only.
- `ANTI_ALIGNED_DROP_GAME_LEG_FIRST` on 8 spread legs.
- `NHL_TAIL_MARGIN_ONE_EXPOSURE` on 14 NHL NO legs (7 games with both team-total NO and spread NO).

The precedence in the stage (BLOCK, then ALT_ONLY, then HOLD) meant no leg was ALT_ONLY that wasn't already blocked. This agrees with CLA-635's independent shadow (BLOCK 122 of 171).

---

## 8. Promotion criteria

All of these need Blaine's explicit yes. Paper-test on single contracts first.

| ID | Candidate | Status | Promotion test (forward, on data the fit never saw, Dec 27+ results stay sealed until Backtest 05 releases them) |
|---|---|---|---|
| R656-A | Game-level re-quote on steam/news, no p shift, NOT_EVALUATED when F3 is missing | Spec (operational) | No probability claim. Ship as an audit rule once Blaine approves. Check: forward re-quoted legs calibrated to the fresh mid (\|z\| < 2). |
| S656-1 | Live NBA points-floor state shift (F10) | Shadow | ≥ 300 in-play NBA points-floor quotes from Q3 on, ≥ 40 games, joined to live score. (a) Blowout cells hit ≤ live mid − 3 pp with game-clustered t ≤ −3. (b) Brier(F10) < Brier(live mid), with paired game-clustered t ≥ 3. (c) Sign stable across two forward halves. |
| S656-2 | Anti-aligned cross-team flag in lopsided live games (opponent ρ 0.094) | Shadow lint | Same live join. Pair joint hit vs product of live mids ≤ −2 pp, t ≥ 3 over ≥ 150 pairs. |
| D656-1 | Dabble leg p = min(engine, mid) with independence | Supports CLA-184 | Forward Dabble miss-count VR ≤ 1.3 on ≥ 30 slips once legs are mid-anchored, against ≥ 2.0 for engine-only legs. |
| Closed | Directional contagion offsets (P1/P2); date-factor gate (P3); threes halftime margin term (P5) | Dead | Re-open directional contagion only with a per-player co-move panel (not team means) at walk-forward t ≥ 3. |

---

## 9. Multiple-testing ledger (this brief)

| # | Version | Result |
|---|---|---|
| 1 | P1 directional contagion H→L (8 cells, one family) | null |
| 2 | P2 directional contagion F→H (8 cells, one family) | null; 1 cell at t 2.5, expected by chance |
| 3 | P3 date-level factor, predictable from drift | null |
| 4 | P5 halftime threes margin term | null (p1 already calibrated) |
| 5 | P6 M1 state dummies (walk-forward) | fold 2 t −1.6, fold 1 worse → shadow S656-1 |
| 6 | P6 M2 M1 + \|m\|/10 (walk-forward) | fold 2 t −1.9, fold 1 worse → not separately pursued |

That makes 6 tested and 0 promoted, to be added to the running live/sharp ledger. P4, P4b and P7 are descriptive and were not fitted as rules.

---

## 10. Limits

- **No live-quote × live-state join.** S656-1 compares against the player's prior H2 mean, not against the live Kalshi mid, so the market may already price the score. Only 31 placed live legs (5 games) joined to halftime state. Before any live use, build the join from the live tape (`CLA-075` sources) and ESPN play-by-play wall clock.
- `half_nba` covers 344 of about 457 NBA games, and the placed-leg join matched 2,654 of 4,498 NBA legs (team-code mapping GS/NO/NY/SA/UTAH/WSH plus coverage).
- The tracker panel has no NBA/NHL game lines and no NFL/NCAAF/MLB legs, so directional contagion between props and game lines and in football/baseball is untested here. CLA-594/607/608 cover book-to-prop pass-through for NFL and NBA points.
- With 14–20 dates, the date-factor test can only rule out a large factor (VR ≥ about 1.7).
- Group drift averages over units, and a single big teammate move can be diluted. The per-player version is the only open variant (§8).

---

## 11. Handoff

- **Devon (builder):** build the F3 book-change ring buffer (5-minute polls) and the live-tape × ESPN-score join needed for S656-1 and S656-2. Keep the ticket lint (F6–F8) in the builder's selection step, not in p.
- **Maya (red team):** check P6 for as-of leakage. `p2g` and `ppg` come from strictly earlier games in `ht656_nba.jsonl`, but verify dates in the earlier games where team-game rows have duplicate `dt` values. Check whether "close lead +0.6" is a team-quality artifact (leading teams' scorers).
- **Sora (explorer):** NHL/MLB in-game analogue. Do score effects (trailing teams' shot surges) create the same opponent-ρ rise for player points and SOG? CLA-563's σ_M/μ_T law says NHL and MLB should show it more than basketball does.

Files: `research/claude_architect/reports/CLA-656_scripts/` (README, extracts, P1–P7 outputs, shadow JSONL, unexecuted `cla656_simcorr_live_gate.py`).
