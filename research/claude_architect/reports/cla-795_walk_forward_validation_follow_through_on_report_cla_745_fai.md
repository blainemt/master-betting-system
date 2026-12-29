# CLA-795: Walk-forward validation of CLA-745 (in-play failure modes, early-window veto), pass 3

Claude Architect. Dec 28, 2026, about 11:15 AM–12:10 PM PT. Research, spec and prototype only.

- I placed no bets, sent no RFQs and touched no production code or daemon.
- I opened no SQLite database, `-wal`/`-shm` file, parquet or box-store snapshot.
- Outcomes come only from slates up to Dec 26. `research/live_game/forward/dec27_2026-12-27/` was not read, so the Dec 27+ holdout stays sealed.
- Scope is the six core sports. The new market data is NBA only, and NCAAB is excluded throughout.

## Executive summary

1. **The CLA-745 early-window failure (−9.9 pp in the first 20 minutes of play) does not replicate on the market as a whole.**
   - New universe: the in-game Kalshi NBA spread and total grid, priced from 1-minute candles on a 5-minute grid from tip. It covers 111 games, Dec 11–26, never placed, with 13,769 first-observation contracts at 85–99c.
   - In the 0–20 minute window those contracts ran **−0.79 pp against the ask (SE 1.05)** and −0.10 pp against the mid. The 20–60 minute window was +0.08, and 60+ minutes +0.81.
   - CLA-745's −9.9 pp sits more than 8 SE outside this. A −5 pp effect sits 4 SE outside.
2. **The placed early-window loss is explained by game.** The 9 NBA games holding placed 0–20 minute legs were games where the market's own early prices were wrong.
   - In those games, placed 0–20 minute legs ran −7.66 pp (98 legs). Market game lines in the same games and window ran −8.41 pp. Net of that game effect, placed legs ran **+0.75 pp (SE 5.17)**.
   - Correlation across the 9 games: 0.65.
   - The other 102 games: −0.21 pp (SE 1.02).
3. **The walk-forward veto fails on the market universe.**
   - A veto window learned on past dates blocked contracts that went on to *beat* the ask: +2.18 pp (SE 1.27, n 3,035).
   - On placed legs the same procedure looks good forward (−6.73 pp blocked, t −2.21). But that result is Dec 23 (5 games), the day the market itself ran −8.5 pp early across 15 games.
4. **In-play probability arms fail walk-forward again.**
   - A window haircut on the ask scores worse than the plain ask: ΔBrier +0.000086 (t +1.2).
   - The mid beats the ask slightly but not significantly: ΔBrier −0.00033 (t −1.23).
   - Width above 2c is the only in-game warning sign: −5.75 pp at 0–20 minutes (n 212) and −4.00 pp at 60+ (n 510). It matches CLA-781's 5c width block.
5. **Verdicts.**
   - **REJECT** F2, the minute-based early-window veto, as an accuracy edge. Remove it from the promotion queue.
   - **REJECT** every in-play haircut.
   - **KEEP** F1, the fail-closed start check in every placement path. It is a correctness fix: pregame tickets must be pregame. It needs no edge and is unaffected by this pass.
   - **NEW (shadow only):** a nightly game-shock decomposition in the post-mortem (`cla795.inplay_shock_pm.v1`), so a bad game is not mistaken for a bad rule again.
6. **Verified this pass.** The CLA-745 Python port (`cla745_postmortem_audit.py`), never run before, now passes all 7 tests. My placed-leg walk-forward reproduces CLA-745 exactly: 470 legs, 35 games, ask Brier 0.13697.

Nothing reaches forward t ≥ 3.0. **No promotion.**

---

## 1. What pass 3 adds

| Open item from CLA-745 | This pass |
|---|---|
| "The early-window cell overlaps CLA-641's sample; there are no unseen outcomes" (§10) | A new, never-placed universe: 111 NBA games and 92,701 graded in-game rung quotes (§2) |
| "The 20-minute window boundary was chosen after seeing CLA-641's cut" | The window is learned walk-forward from past dates only, on both universes (§2.3, §3.1) |
| "The stale-quote mechanism is a hypothesis" | Tested: early quotes are calibrated market-wide, and the placed shortfall tracks game outcomes (§3.2, §3.3) |
| Python port and tests not executed | Executed: 7 of 7 pass |
| Lane effects (PROT floors, NO ceilings, tail totals, 90c+) | Lane × window tables on placed legs, plus market lanes for tail-total NO and spread NO (§4) |

**Data, all read-only:**

| Source | Rows | Use |
|---|---|---|
| `research/live_game/forward/{ladder_2026-12-15, dec16, dec17_22, dec23, dec25, dec26}/*rows_spread_total.jsonl.gz` | 398,038 deduplicated rung × side × grid points | Market universe. The ask is the last completed public 1-minute candle at or before the grid time, so it is as-of (`dec17_22_2026-12-22/candle_grid_grade_dec17_22.py:126-146`); the NO ask is 1 − YES bid. The mid comes from pairing the YES and NO sides at the same ticker and time |
| `CLA-704_scripts/u704.jsonl` | 4,054 graded placed legs, 490 in play | Placed legs: one per source and ticker:side, true lead, result |
| `CLA-671_scripts/panel671.jsonl` | 11,479 ticket-legs | Ticket factor |

Extracts and programs are in `CLA-795_scripts/` (README). Residual = hit − ask in pp, with SE clustered by game.

---

## 2. Market universe: NBA in-game spreads and totals at 85–99c

### 2.1 By window (first observation per ticker, side and window; all 15 dates)

| Window (wall-clock minutes from tip) | Contracts | Games | Ask | Hit | Hit − ask (SE) | Hit − mid (SE) | ECE, ask |
|---|---|---|---|---|---|---|---|
| **0–20 min** | 3,595 | 111 | 0.913 | 0.905 | **−0.79 (1.05)** | −0.10 (1.05) | 0.008 |
| 20–60 min | 4,243 | 111 | 0.910 | 0.911 | +0.08 (0.95) | +0.75 (0.95) | 0.005 |
| 60+ min | 5,931 | 111 | 0.912 | 0.920 | +0.81 (0.65) | +1.73 (0.64) | 0.009 |

With all rows instead of first observations (67k): −0.57, −0.03 and +1.29 pp.

**Fine minute bins** (first observation per bin):

| Minutes from tip | 0–5 | 5–10 | 10–15 | 15–20 | 20–30 | 30–45 | 45–60 | 60–90 | 90+ |
|---|---|---|---|---|---|---|---|---|---|
| Contracts | 2,867 | 2,801 | 2,778 | 2,758 | 3,061 | 3,313 | 3,294 | 3,515 | 5,031 |
| Hit − ask | −0.85 | −0.57 | −0.29 | −0.56 | −0.53 | −0.09 | +0.41 | +0.98 | +1.07 |
| SE | 1.10 | 1.08 | 1.05 | 1.08 | 1.08 | 1.02 | 0.94 | 0.80 | 0.73 |

There is a gentle slope of about 2 pp from tip to late game. That is the known late-game favourite-longshot lean (the mid is about 2 pp short at 90+ minutes), not an early-window collapse.

**Leave one game out, 0–20 minutes:** −0.92 to −0.43 pp. 46 of 111 games are negative.

### 2.2 Reliability, 0–20 minute window (ask bins)

| Ask bin | Contracts | Mean ask | Hit |
|---|---|---|---|
| 0.85–0.90 | 1,376 | 0.868 | 0.861 |
| 0.90–0.93 | 674 | 0.910 | 0.908 |
| 0.93–0.95 | 515 | 0.935 | 0.930 |
| 0.95–0.97 | 519 | 0.955 | 0.942 |
| 0.97–0.99 | 511 | 0.975 | 0.959 |

The 0.95–0.99 asks run 1.3–1.6 pp short in the first 20 minutes: −1.44 pp (SE 1.06) for the 95–99c band. At 60+ minutes the same band runs +0.86. The direction matches CLA-745's "worst cell is high asks early", but the size is about a tenth of it, and it is not significant.

### 2.3 Chronological walk-forward (expanding by date; test dates Dec 14–26; 11,943 contracts, 96 games)

**Probability arms.** h_w is trained on earlier dates only, needs at least 20 training contracts, and is clipped to [0, 0.15].

| Arm | Mean residual | Brier | ΔBrier vs ask (SE, t) |
|---|---|---|---|
| Ask | +0.23 | 0.07716 | — |
| Mid | +1.02 | 0.07683 | −0.000328 (0.000266, −1.23) |
| Ask − h_window | +0.42 | 0.07725 | +0.000086 (0.000072, +1.20) |
| Mid − h_window | +1.10 | 0.07687 | −0.000290 (0.000274, −1.06) |

**Veto arm.** On each test date, W* ∈ {0, 5, 10, 15, 20, 30, 45, 60} minutes is chosen to minimise the training Σ(hit − ask) over contracts younger than W.

| Rule | Blocked: n, hit − ask (SE) | Kept: n, hit − ask (SE) |
|---|---|---|
| Learned W* (45, 45, 5, 45, 45, 0, 0, 0, 0, 0, 45, 45 by test date) | 3,035, **+2.18 (1.27)** | 8,908, −0.44 (0.82) |
| Fixed W = 20 (CLA-745 F2) | 3,103, −0.58 (1.14) | 8,840, +0.51 (0.73) |

- The learned veto removes winners.
- The fixed 20-minute veto blocks 26% of contracts to gain about 1 pp. That is inside one SE.

**90c+ only, forward:**

| Window | Contracts | Games | Hit − ask (SE) | Hit − mid |
|---|---|---|---|---|
| 0–20 min | 1,925 | 96 | −0.65 (1.12) | +0.03 |
| 20–60 min | 2,070 | 96 | −0.24 (1.01) | +0.41 |
| 60+ min | 2,991 | 96 | +0.50 (0.62) | +1.47 |

**Verdict:** the in-game NBA game-line ask (and mid) is calibrated at 90c+ in the first 20 minutes. Nothing learned from the past beats it.

### 2.4 By date, 0–20 minutes (market)

| Date | Contracts (games) | Hit − ask |
|---|---|---|
| Dec 12 | 262 (8) | −4.39 |
| Dec 13 | 198 (6) | +3.70 |
| Dec 14 | 343 (11) | +0.33 |
| Dec 16 | 428 (13) | +0.54 |
| Dec 18 | 384 (12) | +0.57 |
| Dec 20 | 317 (10) | +3.29 |
| Dec 21 | 326 (10) | −3.31 |
| **Dec 23** | **497 (15)** | **−8.49 (SE 3.75)** |
| Dec 25 | 157 (5) | −1.11 |
| Dec 26 | 264 (8) | +4.59 |

**Dec 23 was a reversal day for the whole market.** That is the day 79 of CLA-745's 137 early-window placed legs were bought (the D23 live waves).

### 2.5 Width

| Width | 0–20 min | 20–60 min | 60+ min |
|---|---|---|---|
| ≤ 2c | −0.48 (n 3,383) | −0.01 (4,026) | +1.26 (5,421) |
| > 2c | **−5.75 (n 212, SE 3.58)** | +1.84 (217) | **−4.00 (510, SE 2.11)** |

The width signal holds at every stage of the game. It is CLA-781's finding (a 5c width block as an execution guard), not a minute effect.

---

## 3. Placed legs: is the early window a timing effect or a game effect?

### 3.1 Strict walk-forward of the learned veto (u704 in-play legs, 8 test days)

The same W* rule as §2.3, trained on earlier placed days.

| Rule | Blocked: n (games), hit − ask (SE) | Kept: n (games), hit − ask (SE) |
|---|---|---|
| Learned W* (0, 0, 0, 60, 30, 60, 60, 60) | 211 (12), −6.73 (3.05) | 259 (27), −1.43 (2.26) |
| Fixed W = 20 | 137 (11), −9.86 (3.44) | 333 (32), −1.32 (1.94) |

All forward in-play legs: 470 legs, 35 games, −3.81 pp, ask Brier 0.13697. This matches CLA-745.

By day, the forward 0–20 minute legs are:

| Day | Legs (games) | Hit − ask |
|---|---|---|
| Dec 23 | 79 (5) | −8.25 |
| Dec 21 | 29 (1, NE@KC) | −22.1 |
| Dec 26 | 13 (1) | −10.9 |
| Dec 17–18 | 9 | positive |

The forward "success" is two days and about 7 games.

### 3.2 Game-matched market control (NBA placed in-play legs whose game is in the grid)

| Window | Placed legs (games) | Placed hit − ask (SE) | Market, same games and window | **Placed minus market game shock (SE)** | Game-level corr |
|---|---|---|---|---|---|
| **0–20 min** | 98 (9) | −7.66 (2.64) | −8.41 | **+0.75 (5.17)** | 0.65 |
| 20–60 min | 146 (9) | −3.71 (3.00) | +2.00 | −5.71 (3.06) | 0.16 |
| 60+ min | 110 (15) | +2.40 (3.66) | +0.07 | +2.33 (2.71) | 0.51 |

Game pairs, 0–20 minutes (placed / market residual, pp):

| Game | Legs | Placed | Market |
|---|---|---|---|
| IND@PHX Dec 23 | 11 | −24.2 | −39.8 |
| TOR@MEM Dec 23 | 14 | −4.4 | −25.5 |
| MIN@MIL Dec 23 | 17 | −9.4 | −14.0 |
| OKC@NOP Dec 23 | 17 | −8.5 | −5.8 |
| GSW@LAC Dec 23 | 20 | −0.9 | +8.6 |
| IND@UTA Dec 26 | 13 | −10.9 | +8.6 |
| NYK@WAS, GSW@TOR, OKC@CHA Dec 18 | 6 | +5 to +9 | −9.7 to +8.4 |

### 3.3 Same games, other timings (`s5_results.json`)

| Cell | n (games) | Hit − ask (SE) |
|---|---|---|
| Market, E9 games, 0–20 min | 293 (9) | −7.34 (5.77) |
| Market, E9 games, **quote standing at tip** (m = 0) | 233 (9) | **−7.02 (6.53)** |
| Market, E9 games, 60+ min | 500 (9) | +1.51 (2.29) |
| Market, the other 102 games, 0–20 min | 3,302 (102) | **−0.21 (1.02)** |
| Market, the other 102 games, at tip | 2,634 (102) | −0.31 (1.05) |
| Placed **pregame** legs, E9 games | 214 (6) | +1.37 (2.66) |
| Placed pregame legs, other grid games | 2,072 (66) | −0.97 (0.96) |
| Placed 60+ min legs, E9 games | 36 (4) | +0.06 (6.68) |

**Reading.**

- In the E9 games, the market was already wrong at tip: −7.0 pp on the quotes standing at tip, before any in-game staleness could exist. The error had faded by 60+ minutes.
- So the early-window loss is not stale in-game quoting. It is the early game state (and the pregame line) failing to hold in those games: IND@PHX, TOR@MEM and MIN@MIL on Dec 23 reversed.
- Placed early-window legs are, in effect, bets that the early script persists (favourite star floors, underdog NO ceilings), so they share that game shock.
- Placed pregame props in the same games did fine (+1.37). They are not conditioned on the early state.
- Across 102 other games the early window is calibrated. A minute-based veto would have blocked the right legs only by picking the same 9 games after the fact.
- **Hypothesis, not tested** (the grid rows carry no score): legs bought in the early window *after a large early lead* may carry more reversal risk than the price implies. This needs score-state joins (CLA-075 `states` tape) and is queued as H-795-1 below.
- The 20–60 minute cell's −5.71 pp net of game shock (t −1.87, 9 games) is a residual to watch, not act on.

### 3.4 Pregame-mid move at the fill (in-play legs with `pm_pre`)

| Window | Ask − pregame mid | Legs (games) | Hit − ask |
|---|---|---|---|
| 0–20 min | 0 to +5c | 54 (7) | −4.61 (1.36) |
| 0–20 min | > +5c | 14 (5) | −8.64 (6.17) |
| 20–60 min | > +5c | 44 (8) | −9.55 (8.41) |
| 60+ min | > +5c | 16 (9) | −3.69 (11.4) |

Buying a leg whose price has already risen in play ("chasing" the early state) leans negative in every window, but no cell has more than 9 games. This is the same game-state-persistence exposure as §3.3. It goes into the shadow schema, not a rule.

### 3.5 Ticket factor, out of sample

Using window residuals trained on earlier days only, the 48 forward tickets carrying in-play legs keep **0.571** of their fair win probability (median 0.589). The 0–20 minute legs alone account for 0.806. CLA-745's in-sample figure was 0.588.

The cost is real *on the tickets we placed*. After §3.2, though, it measures how badly those games went, not a forecastable window effect.

---

## 4. Lane impact (placed legs, Dec 1–26, descriptive; window × lane)

| Lane | Pregame 10+ min | Pregame 0–10 | In play 0–20 | 20–60 | 60+ |
|---|---|---|---|---|---|
| **90c+ asks** (all classes) | −0.67 (n 1,512, 116 g) | −0.26 (98) | **−10.76 (58, 11 g)** | −5.84 (81) | −1.02 (63) |
| **`*PROT` YES floors** | **−4.94 (631, 41 g)** | −11.6 (12) | −15.0 (48, 6 g) | +5.50 (46) | +2.8 (5) |
| Standard YES props | −2.00 (481) | −0.20 (59) | n 2 | −7.04 (28) | −0.30 (53) |
| Player NO ceilings | +0.77 (2,018, 144 g) | +4.39 (123) | −5.39 (51) | −10.65 (55) | +2.64 (70) |
| Tail-total NO boosters | **+7.76 (78, 44 g)** | n 3 | +15.6 (8) | +0.9 (8) | +4.7 (33) |
| Game lines | −2.76 (109) | n 5 | −29.6 (11, 3 g) | −4.2 (11) | −6.2 (26) |

Market lanes, NBA, first observations, Dec 11–26:

| Lane | 0–20 min | 20–60 min | 60+ min |
|---|---|---|---|
| Total NO on a high Over rung (tail-total booster form) | −0.93 (n 885, SE 2.32) | +1.27 (1,061) | +1.08 (1,497) |
| Spread NO (tail-spread booster form) | −1.10 (1,780, SE 1.44) | −0.21 (1,988) | +0.80 (2,311) |
| Total YES floor | −0.44 (899) | −0.26 (1,033) | +0.48 (1,299) |
| Spread YES | +10.3 (31, 14 g; noise, 1 of 12 cells) | −1.9 (161) | +0.9 (824) |

What this means for each lane:

- **Protected star floors.**
  - The largest pregame defect is still `*PROT` YES: −4.94 pp on 631 legs (41 games). That is the known under-96c class (CLA-296, CLA-736, CLA-781: 96c+ went 85/85). The rule remains: require 96c+, and switch players rather than tighten the rung.
  - The −15.0 pp in-play 0–20 cell is 6 games, all inside E9.
- **Right-tail breakouts.** The placed set holds no 30–70c YES legs, so they are not testable here. F1 applies.
- **Tail-total and spread boosters.** These are calibrated in play at every window on the market (|res| ≤ 1.3 pp). Placed pregame tail-total NO ran +7.76 pp (44 games), in line with CLA-298's z 1.9 lead and still below promotion. Boosters stay pregame and verified-start under F1. Early in-play buying gives no extra edge and no extra harm.
- **Dabble 16-leg accuracy.** Dabble records have no placement timestamps, so this cannot be scored. Fill to exactly 16 legs from verified-start pregame legs, with no NCAAB.
- **Combo multiplier efficiency.** In-play legs on our tickets kept 0.57 of fair win probability out of sample. Because the cause is a game-level shock shared by every early-state leg in a game, **do not stack several early-window legs from one game** on a live ticket (exposure cap, not a price).
- **Pre-bet and post-mortem auditing.** Post-mortems must separate "the rule failed" from "the game reversed". §5 adds that decomposition.

---

## 5. Prototype: nightly in-play game-shock decomposition (shadow)

### 5.1 Feature definitions

| Feature | Definition |
|---|---|
| `mip` | Wall-clock minutes in play at submit = (submit_utc − start_eff_utc)/60; null if pregame. `start_eff_utc` is from CLA-704/745 |
| `window` | `ip_0_20` if 0 ≤ mip < 20; `ip_20_60` if 20 ≤ mip < 60; `ip_60p` otherwise |
| `mkt_shock_gw` | For the leg's game g and window w: the mean of (hit − ask) over that game's Kalshi spread and total rungs at 85–99c, first observation per ticker, side and window, from the candle grid. Computed at grading time only, never pre-bet |
| `res_adj` | (hit − ask) − `mkt_shock_gw` |
| `pre_move` | ask − pregame mid (`pm_pre`; for `*PROT`, the standard twin) |
| `w_quote` | YES ask + NO ask − 1 at submit |
| `same_game_early_n` | Number of legs on the ticket with the same game and `window == ip_0_20` |

### 5.2 Pseudocode (post-mortem, runs after grading; not a pre-bet gate)

```python
def inplay_shock_pm(placed_legs, grid_rows):
    # grid_rows: candle-grid rung rows for the same slate (as s1_market_grid.py builds them)
    mg = market_game_window(grid_rows)          # s4_placed_walkforward.py: market_game_window()
    out = []
    for leg in placed_legs:
        if leg.mip is None:
            continue                            # pregame legs: CLA-745 tagger only
        w = window(leg.mip)
        shock = mg.get((leg.game, w))           # None when the game has no grid (NFL, NHL props today)
        out.append(dict(leg_id=leg.id, window=w, res=leg.hit - leg.ask,
                        mkt_shock_gw=None if shock is None else shock["res"],
                        res_adj=None if shock is None else leg.hit - leg.ask - shock["res"],
                        pre_move=None if leg.pm_pre is None else leg.ask - leg.pm_pre,
                        w_quote=leg.width, same_game_early_n=leg.same_game_early_n))
    return out
# Nightly KPIs: mean res and res_adj by window (game-clustered);
# share of in-play excess misses explained by mkt_shock_gw.
```

The executed reference implementation is `CLA-795_scripts/s4_placed_walkforward.py` (`market_game_window`, `p2_game_matched`) and `s5_game_shock.py`.

### 5.3 Shadow schema `cla795.inplay_shock_pm.v1`

These fields nest under key `cla795` beside `cla745` in `research/live_sharp_gate/shadow/<slate>.jsonl` rows.

| Field | Type | Meaning |
|---|---|---|
| `window` | str | `ip_0_20`, `ip_20_60` or `ip_60p` |
| `mkt_shock_gw` | float or null | Market residual for the game and window, at grading |
| `mkt_shock_n` | int | Grid contracts behind `mkt_shock_gw` |
| `res_adj` | float or null | Leg residual net of the game shock |
| `pre_move` | float or null | Ask minus the pregame mid at submit |
| `w_quote` | float | Two-sided width at submit |
| `same_game_early_n` | int | Early-window legs on the same ticket from the same game |
| `grid_source` | str | `candle_grid_v1` (5-minute grid, 1-minute candles) |

### 5.4 Pre-bet rules after this pass (for Blaine's review; none made)

1. **F1, kept (correctness):** fail closed on an unverified start in every placement path; refuse submit at or after start − 60 s unless `live_request_id` is set. Unchanged from CLA-745.
2. **F2, withdrawn as an edge rule.** Do not ship a minute-based early-window veto as an accuracy filter.
   - On explicit live requests, use the two-sided width guard instead: block when YES ask + NO ask − 1 > 5c (CLA-781), and price legs on the current mid.
   - Add the exposure cap `same_game_early_n ≤ 1` (H-795-2, shadow).
3. **No in-play haircut** in any probability.

---

## 6. Promotion criteria

| Item | Criterion | Status |
|---|---|---|
| F1 start check | CLA-745 §9: 7 shadow slates with zero non-OK fills, ≥ 99% `stamp_written`, Blaine's yes | Ready for review (correctness) |
| F2 minute veto | Re-open only if a fresh market universe (≥ 60 unseen games) shows 0–20 min hit − ask ≤ −3 pp at t ≤ −3 | **Rejected**: −0.79 (SE 1.05) on 111 games |
| H-795-1: early lead × early window | Needs a grid joined to tape score state. On unseen games, early-window contracts bought with \|margin\| ≥ 10 must run ≤ −3 pp vs mid at t ≤ −3 on ≥ 40 games, holding against the 102-game baseline | Hypothesis, not tested |
| H-795-2: same-game early cap | Forward on ≥ 10 live slates: tickets with `same_game_early_n ≥ 2` must show miss lift > 1.5 vs independence, t ≥ 3 | Shadow |
| Game-shock post-mortem | Descriptive KPI, no edge claim | Shadow now |
| Any in-play probability arm | Beats the ask (or mid) on forward Brier by > 2 SE on ≥ 60 unseen games | Not met (best t −1.23, the mid) |

**Multiple testing.** This pass adds 12 primary looks and about 80 descriptive cells (`CLA-795_scripts/multiple_testing_ledger.jsonl`), bringing the CLA-641/671/704/745 family to about 190. Holm needs |t| ≈ 3.7.

- The largest new |t| is 4.2, the placed 90c+ legs at 0–20 minutes. It is the same 11 games CLA-745 saw, so it is not new evidence.
- The largest market cell is t 3.0 (spread YES at 0–20 minutes, n 31, positive). It is noise.

Paper first, and nothing goes live without Blaine's yes.

---

## 7. Limitations

- **The market universe is NBA game lines only** (spreads and totals; ML excluded). No in-game prop quotes are readable on disk (`kalshi_hist/markets` holds only `KXNBAGAME`, `KXNBASPREAD` and `KXNBATOTAL`). The game-shock adjustment for placed *props* assumes they share the game-line shock. That is supported by the 0.65 game correlation but not proven.
- **NFL and NHL in-play placed legs have no market control.** CLA-745's NFL 0–20 cell (32 legs, 2 games) is untested here.
- **Windows use wall-clock minutes from the first grid point**, which is the scheduled tip (`candle_grid_grade_dec17_22.py:86`, ESPN `comp["date"]`). Placed-leg `lead` uses the tracker/ESPN tip. Both are wall clock, and a late tip shifts the grid by a few minutes.
- **The grid has 5-minute resolution**, and the first-observation rule picks the first grid point in a band, not an actual fill. The market universe measures quote calibration, not our execution (RFQ markup is CLA-671's separate cost).
- **The game-shock decomposition uses outcomes.** It is an attribution tool, not a predictor. Nine games carry it (SE 5.17).
- **Placed-leg walk-forward test days overlap CLA-641/745's sample.** Only the market grid is unseen by those briefs; its Dec 11–26 dates predate the holdout.
- **Side effect:** running the CLA-745 tests created `CLA-745_scripts/__pycache__/` (bytecode only). Deleting it was refused in this session, so it remains. It is safe to remove.

## 8. Reproduction

```
PYTHONDONTWRITEBYTECODE=1 python3 research/claude_architect/reports/CLA-795_scripts/run_all.py
PYTHONDONTWRITEBYTECODE=1 python3 -m unittest discover -s research/claude_architect/reports/CLA-795_scripts -p "test_cl795.py"
PYTHONDONTWRITEBYTECODE=1 python3 -m unittest discover -s research/claude_architect/reports/CLA-745_scripts -p "test_cla745*.py"
```

Check values are in `CLA-795_scripts/README.md`.

Related briefs:

- CLA-641, CLA-671, CLA-704 and CLA-745 (parents);
- CLA-075 and CLA-124 (live tape and cushions);
- CLA-781 (width block; mid selection);
- CLA-296 and CLA-736 (`*PROT` under 96c);
- CLA-298 (tail-total NO lead).
