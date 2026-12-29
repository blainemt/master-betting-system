# CLA-610: Live and sharp-market integration of the foul-trouble rate (catalog NBA-09)

Claude Architect, worker 8. Written 2026-12-28, 04:54–05:40 PT. Research only: no bets, no RFQs, no production code, no daemons touched. No SQLite database was opened. No game result dated 2026-12-27 or later was opened; the newest outcome used is from the 2026-12-25 slate.

Personas: **Devon** built the joins and the live re-pricer. **Maya** red-teamed every cell (section 8). **Sora**'s cross-domain angle is in section 9.

---

## 0. Verdict

**Do not let foul-trouble state shift any leg probability. That applies pre-game, on news, on steam and in-game.** Use it in three places only:

1. a **hard in-game veto** for extreme states (4+ fouls by half, 5 fouls with more than 6 minutes left);
2. a **staleness-gated, descriptive live tag**;
3. a **post-mortem tag**.

The one live fix worth keeping is not about fouls. When re-pricing a live floor at halftime, project the second half at **0.475–0.49 of the pre-game mean, not 0.5**. Walk-forward on 2,888 test legs in 40 games, this cut Brier by 0.0008 (game-clustered t 2.9). It is a generic live-pricing correction and is logged as a separate shadow lead (L610-H2S).

What was measured (Kalshi NBA points, rebounds and assists legs, Dec 3–25, 88 games, 7,905 graded legs). Everything below is my reading.

| Question | Answer | Evidence |
|---|---|---|
| Should 3 fouls at halftime haircut the remaining output? | **No** | Second-half output vs expectation: points 0.978 vs 0.982 clean; assists 0.954 vs 0.963; rebounds 0.828 vs 0.925 (−0.29 rebounds, z −1.1). Multiplier fitted on Dec 3–14 = 0.99–1.03. Walk-forward gain over the share-corrected base: t 1.16. |
| Should 2 fouls in Q1 haircut the rest of the game? | **No** | Rest-of-game residuals of the 2-in-Q1 cell minus clean: points YES −2.7 (SE 6.5); rebounds YES −0.7 (5.0); assists YES **+11.3 (4.6)**, which is the wrong direction for a haircut. |
| Where does foul trouble cost output? | **In the half it happens** | Players with 3+ first-half fouls already show 0.81 (assists), 0.86 (points) and 0.96 (rebounds) of expected first-half output. By halftime the cost is already in the box score that any live re-price starts from. |
| Does a pre-game foul-prone flag interact with Kalshi steam? | **No** | Flag × move interaction cells are within ±1.1 SE (section 3.5). Moved legs beat the last mid in both flag groups alike. |
| Does a pre-game foul-prone flag interact with teammate-Out news? | **No** (one shadow cell) | On YES floors the interaction is +3.2 (SE 4.1). NO ceilings: −5.3 (SE 2.9). Flagged players with a teammate out play *more* (minutes ratio 1.017 vs 0.976). |
| Oracle: if we had known the realised foul trouble, how much would YES 85¢+ floors have lost? | **About 3 pp, and about 5 legs in 2.5 weeks** | 123 legs with an early foul event hit 86.2% vs a 89.1% mid (−2.9, SE 3.1). 17 of the 130 YES misses had an event; about 12 were expected at the clean miss rate. |
| Can the live tape supply player foul state? | **No** | `live_state_v1` carries team fouls only. Player fouls need ESPN summary play-by-play, and in live play its score disagrees with the scoreboard on 31.9% of tape rows (section 3.8). |

This is the sixth foul-trouble brief. CLA-146, CLA-236, CLA-331 and CLA-425 covered NBA, and CLA-517 covered all six sports. Pre-game value was already closed. This brief closes the **live, news and steam** angles for NBA and specifies the only gate that survives.

**Nothing here is promotable.** Shadow leads: L610-H2S, a generic second-half share (t 2.9, needs t ≥ 3.0 forward); and L610-NO3, NO ceilings at 3+ fouls at the half (99 of 100 hit vs 95.4% re-priced). L610-NO3 is not actionable under the standing NO-ceiling rule.

---

## 1. Scope, data and leakage control

**Sports.** The executed tests are NBA, because that is where in-game player foul state is recorded and where Kalshi player legs exist on disk. Section 3.9 covers the other five core sports from earlier executed briefs. Soccer, tennis and UFC are out of scope.

**Sources** (all jq-readable extracts; `python3` is refused in this runner, so every number comes from inline jq):

| File | Rows | Use |
|---|---:|---|
| `CLA-331_scripts/legsx.jsonl` | 13,215 | Graded Kalshi NBA legs Dec 3–25: ask, bid, tracker `cp`, result, the CLA-236 as-of foul features `p.a`, and the forecast mean/SD `x.mean` / `x.sdv` |
| `CLA-236_scripts/stage_a_pg.jsonl` | 7,578 | Per player-game: fouls by period `q` (from play-by-play; matches the box on 97.3%), first- and second-half points, rebounds and assists `h` |
| `CLA-033_scripts/pq_2026_27.jsonl` | 7,631 | Per player-game, per-quarter points, rebounds, assists and fouls. Used for the end-of-Q1 state. Points match the box on only 89.6%; rebounds and assists match on 99%+ |
| `CLA-114_scripts/ft.jsonl` | 97,445 | Kalshi tracker quotes (pre-tip only): last mid and first quote inside T−6h |
| `CLA-114_scripts/ev.jsonl` | 1,878 | ESPN NBA status events with item stamps (teammate Out news) |
| `research/live_game/capture/2026-12-09..26.jsonl` | 15,239 in-play NBA rows | Live tape `live_state_v1`, used for staleness measurement only |

**New extracts** (in `CLA-610_scripts/`; programs are in its README):
- `lv.jsonl`: 7,905 legs joined to their player-game. Outcome consistency is 7,903 of 7,905; half sums equal the full game on 7,887.
- `mv610.jsonl`: per-contract pre-tip move table.
- `p1_half.json`, `p1_q1.json`, `p3_wf.json`, `p2_steam.json`, `p4_news.json`: cell outputs.

**Leakage.**
- The pre-game features (`p.a.*`, forecast mean) are strictly earlier, as built and audited in CLA-236 (0 leak failures).
- The live state (fouls and stats at Q1 end or halftime) is information available at that moment. The outcome is the rest of the game.
- The walk-forward fits on Dec 3–14 and scores Dec 15–25.
- Teammate-Out news uses ESPN stamps before tip. The realised-minutes filter (`min == 0`) only keeps Out stamps that held; this is the same convention as CLA-602, and it is noted as a limitation.

**What is missing:**
- **No in-game Kalshi prop quotes exist on disk**. Only Dec 9–13 spread/total ladders survive (CLA-075). So live legs are scored against a re-pricing model, not a live market mid.
- The Odds API archive holds props only at the close (CLA-114), so sharp-book *prop* steam cannot be measured historically. Prop steam here is the Kalshi tracker's pre-tip move.

---

## 2. Feature definitions (exact)

All counts are personal fouls from ESPN play-by-play. Count `Personal Foul`, `Shooting Foul`, `Loose Ball Foul`, `Offensive Foul` and `Flagrant`. Exclude `Offensive Foul Turnover`, which duplicates `Offensive Foul`: counting both adds 1,329 fouls (CLA-236 trap).

| Name | Definition | Window / timing |
|---|---|---|
| `ftr_asof` | Shrunk share of the player's earlier games with 2+ fouls in Q1 or 3+ by halftime. Prior: 2025-26 rate, then the league as-of rate. CLA-236 field `a.ftr` | Strictly before tip; refreshed nightly |
| `FT_HI` | `ftr_asof >= 0.15` and `n_prior_games >= 8` | Pre-game |
| `f_q1` | Fouls in Q1 | Read at the end of Q1 (period 1 final) |
| `f_h1` | Fouls in Q1 + Q2 | Read at halftime |
| `f_q3` | Fouls through Q3 | Read at the end of Q3 |
| `LIVE_FT_STATE` | `C` clean (`f_h1 <= 2`); `T3` (`f_h1 == 3`); `T4` (`f_h1 >= 4`); `P5` (5 fouls with more than 6:00 game time left); `FO` (6 fouls, or fouled out) | Every live read |
| `need` | YES: rung − stat so far. NO: same; the leg wins if the final stat is below the rung | Live |
| `s_mk` | Share of the pre-game mean expected in the second half. Fitted on Dec 3–14: points 0.492, assists 0.481, rebounds 0.475 | Walk-forward constant |
| `p_live` | Rebounds and assists: Poisson with λ = `s_mk × mean`, P(R ≥ need). Points: normal with mean `s_mk × mean`, SD `max(1, sdv × sqrt(s_mk))`, continuity-corrected | Live |
| `TM_OUT` | At least one teammate with prior-10 mean minutes ≥ 20 carries an ESPN Out stamp before tip | Pre-game news |
| `MOVE` | Kalshi mid, last pre-tip quote minus the first quote inside T−6h: `dn` ≤ −2¢, `up` ≥ +2¢, else `fl` | Pre-game steam |
| `TAPE_SYNC` | Live tape `score_mismatch_sb_vs_pbp == false` and `last_play_age_s <= 60` and fetched under 60 s ago | Live staleness |

---

## 3. Results

Cells show n (legs), games, hit %, model or mid %, residual (hit − model) in pp, and the game-clustered SE.

### 3.1 Halftime: does 3 fouls at the half change the remaining output?

These are legs still alive at halftime (`need >= 1`), with no overtime. The model is `p_live` with share 0.5 (v0), so the residual includes the generic share error. Read the **difference between rows**.

| Market / side | State | n | games | hit | p_live | resid | SE |
|---|---|---:|---:|---:|---:|---:|---:|
| points YES | C | 580 | 86 | 69.0 | 71.1 | −2.2 | 1.9 |
| points YES | T3 | 49 | 34 | 63.3 | 65.1 | −1.8 | 6.2 |
| rebounds YES | C | 585 | 86 | 66.2 | 75.3 | −9.1 | 1.6 |
| rebounds YES | T3 | 45 | 34 | 51.1 | 69.9 | −18.8 | 7.6 |
| assists YES | C | 348 | 85 | 69.0 | 70.1 | −1.1 | 2.2 |
| assists YES | T3 | 23 | 19 | 65.2 | 58.8 | +6.4 | 10.6 |
| points NO | C | 1,643 | 86 | 83.0 | 81.4 | +1.6 | 0.9 |
| points NO | T3 | 120 | 46 | 89.2 | 85.8 | +3.4 | 3.2 |
| rebounds NO | C | 1,593 | 86 | 85.4 | 84.7 | +0.7 | 0.8 |
| rebounds NO | T3 | 115 | 45 | 84.3 | 83.8 | +0.6 | 3.6 |
| assists NO | C | 1,201 | 86 | 85.6 | 85.8 | −0.2 | 0.9 |
| assists NO | T3 | 89 | 43 | 92.1 | 88.5 | +3.7 | 2.3 |

T3 minus C (approximate SE, treating the cells as independent):

| Market | YES | NO |
|---|---|---|
| points | +0.4 (6.5) | +1.8 (3.3) |
| rebounds | −9.7 (7.8) | −0.1 (3.7) |
| assists | +7.5 (10.8) | +3.9 (2.5) |

No contrast reaches |z| 1.6. T4 (4+ by half) has 2 to 7 legs per cell. All 26 T4 NO legs hit, and the few T4 YES legs went 3 of 6.

In the 80–99% live band (the region an 85%+ live leg would come from), the pattern is the same:
- rebounds YES T3: 77.8 vs 90.5 (n 18);
- points YES T3: 91.7 vs 84.6 (n 12);
- assists NO T3: 96.6 vs 93.1 (n 59, SE 2.3).

### 3.2 End of Q1: does 2 fouls in Q1 change the remaining output?

Same construction: remaining share 0.75, state `T2` = 2 fouls in Q1.

| Market / side | C resid (SE) | T2 n | T2 resid (SE) | T2 − C |
|---|---|---:|---|---|
| points YES | +1.2 (1.4) | 63 | −1.5 (6.3) | −2.7 (6.5) |
| rebounds YES | −5.2 (1.2) | 74 | −5.9 (4.8) | −0.7 (5.0) |
| assists YES | −1.6 (1.5) | 38 | +9.7 (4.3) | +11.3 (4.6) |
| points NO | +2.3 (0.9) | 133 | +4.4 (3.4) | +2.1 (3.5) |
| rebounds NO | +0.4 (1.0) | 122 | +0.7 (3.7) | +0.3 (3.8) |
| assists NO | −0.2 (1.0) | 98 | +3.2 (3.6) | +3.4 (3.7) |

The only |z| > 2 cell (assists YES, +11.3) points *against* a haircut. Among about 77 tested cells it is what chance produces (section 7.3). A coach sitting a 2-foul guard in Q1 does not take assists away from the rest of the game.

### 3.3 Mechanism: second-half output relative to expectation

These are unique player-games among the leg rows. `ratio` is realised second-half output divided by 0.5 × the pre-game mean. `h1r` is the same ratio for the first half. `minr` is game minutes divided by the prior-10 mean.

| Market | State | n | H2 ratio | H1 ratio | minutes ratio | H2 − exp (SE) |
|---|---|---:|---:|---:|---:|---|
| points | C | 979 | 0.982 | 1.041 | 1.016 | −0.12 (0.14) |
| points | T3 | 72 | 0.978 | **0.864** | 0.979 | −0.15 (0.53) |
| points | T4 | 4 | 0.955 | 0.302 | 0.889 | — |
| rebounds | C | 950 | 0.925 | 1.043 | 1.017 | −0.19 (0.06) |
| rebounds | T3 | 70 | 0.828 | 0.956 | 0.981 | −0.48 (0.25) |
| rebounds | T4 | 4 | 0.520 | 0.832 | 0.889 | −1.15 (0.47) |
| assists | C | 842 | 0.963 | 1.058 | 1.015 | −0.06 (0.05) |
| assists | T3 | 62 | 0.954 | **0.812** | 0.962 | −0.07 (0.14) |

Reading:
- The foul-trouble cost lands **in the first half**: points −17% and assists −23% relative to clean players.
- Second-half output for T3 players matches clean players for points and assists. Rebounds are lower by 0.29 (z −1.1). That is not reliable here, and it was absent in the training half (section 3.4).
- 4+ fouls at the half is the only state with a large second-half cost, but there are 4 player-games in 88 games. CLA-236 found the same: 9 of 1,977 starter games.

Two consequences:
- A live re-price that starts from the halftime box already carries most of the foul cost. An additional foul haircut would double-count it.
- Clean players' second half is also below 0.5 of the game mean (0.925–0.982), because of blowout and garbage-time minutes. That generic bias is the live fix that pays (section 3.4).

### 3.4 Walk-forward: does a foul multiplier improve a live halftime re-price?

Train on Dec 3–14 player-games; test on Dec 15–25 halftime-alive legs (2,888 legs, 40 games, 181 of them in state T3+).

| Model | Description | Test Brier | Δ vs previous | game-clustered t |
|---|---|---:|---:|---:|
| v0 | λ = 0.5 × mean | 0.10860 | — | — |
| v1 | λ = `s_mk` × mean (`s_mk` from train: points 0.492, assists 0.481, rebounds 0.475) | 0.10781 | −0.00079 | **2.91** |
| v2 | v1 × foul multiplier for `f_h1 >= 3` (train, shrunk n/(n+50): points 0.999, assists 1.026, rebounds 0.991) | 0.10779 | −0.00002 | 1.16 |

- Test legs in state T3+: hit 83.4%, v1 80.4%, v2 80.4%. Brier 0.0895 (v1) vs 0.0891 (v2).
- The multiplier learned on training data is about 1 in every market. The in-sample rebound effect in section 3.3 came from the test half and did not exist in the training half.
- 85%+ band in the test half (selected on v1 ≥ 0.85):

| Side | Legs | hit | v1 | Brier v0 / v1 / v2 | In state T3+ |
|---|---:|---:|---:|---|---|
| NO | 1,488 | 95.5% | 95.6% | 0.04126 / 0.04124 / 0.04124 | 100 legs, hit 99.0% vs v1 95.4% (lead L610-NO3) |
| YES | 205 | 91.2% | 91.4% | 0.07921 / 0.07887 / 0.07888 | 6 legs, all hit |

**Verdict:** the foul multiplier is null. The generic second-half share is a real but small calibration fix: t 2.9, which is below the 3.0 bar and from one walk-forward split.

### 3.5 Pre-game steam × foul-prone flag

These are 7,034 legs with a T−6h quote and at least 8 prior games. The residual is against the last pre-tip mid.

| Side | Cell | n | games | hit | mid | resid | SE |
|---|---|---:|---:|---:|---:|---:|---:|
| NO | FT_HI, mid down | 50 | 26 | 74.0 | 77.4 | −3.4 | 5.7 |
| NO | FT_HI, flat | 1,024 | 86 | 84.6 | 83.8 | +0.7 | 1.3 |
| NO | FT_HI, mid up | 115 | 41 | 90.4 | 82.8 | +7.6 | 2.5 |
| NO | not flagged, down | 195 | 51 | 78.5 | 74.8 | +3.7 | 3.5 |
| NO | not flagged, flat | 2,760 | 88 | 83.8 | 83.9 | −0.1 | 0.8 |
| NO | not flagged, up | 297 | 73 | 85.9 | 81.7 | +4.2 | 2.1 |
| YES | FT_HI, down | 50 | 26 | 84.0 | 75.9 | +8.1 | 4.6 |
| YES | FT_HI, flat | 616 | 86 | 80.5 | 81.8 | −1.2 | 1.8 |
| YES | FT_HI, up | 24 | 14 | 79.2 | 79.9 | −0.7 | 9.1 |
| YES | not flagged, down | 119 | 48 | 80.7 | 76.6 | +4.1 | 3.1 |
| YES | not flagged, flat | 1,666 | 88 | 83.4 | 82.4 | +1.0 | 0.9 |
| YES | not flagged, up | 118 | 41 | 81.4 | 81.6 | −0.2 | 5.2 |

Flag minus unflagged within each move bucket:

| Side | down | flat | up |
|---|---|---|---|
| NO | −7.1 (6.7) | +0.8 (1.5) | +3.4 (3.3) |
| YES | +4.0 (5.6) | −2.2 (2.0) | −0.5 (10.5) |

All are within 1.1 SE. Moved legs over-hit their last mid in both groups. This matches the CLA-602 finding that moved NO ceilings beat the mid, and it has nothing to do with fouls. **Steam needs no foul-specific handling: re-quote at the current mid.**

### 3.6 Teammate-Out news × foul-prone flag

These are 7,253 legs with a width under 5¢ and at least 8 prior games; 3,443 have a teammate Out. The residual is against the mid at the graded quote.

| Side | FT_HI + TM_OUT | FT_HI only | TM_OUT only | neither | interaction (SE) |
|---|---|---|---|---|---|
| YES | −1.1 (2.8), n 365 | −1.6 (2.4), n 367 | −0.7 (1.3), n 937 | +2.0 (1.1), n 1,034 | +3.2 (4.1) |
| NO | −0.7 (1.8), n 582 | +3.3 (1.6), n 654 | +0.9 (1.0), n 1,559 | −0.4 (1.1), n 1,755 | −5.3 (2.9) |

The realised trouble event (`f_h1 >= 3` or `f_q1 >= 2`) occurred as follows, per unique player-game:

| Group | event rate | minutes ratio |
|---|---:|---:|
| FT_HI + TM_OUT | 17.4% | 1.017 |
| FT_HI, no TM_OUT | 14.1% | 0.976 |
| not flagged + TM_OUT | 8.7% | 1.065 |
| not flagged, no TM_OUT | 9.8% | 0.993 |

A teammate's absence lengthens the leash: more minutes, and slightly more events. That pushes against the foul-prone player's ceiling NO, which is the −5.3 cell (z −1.9). On YES floors there is no interaction.

**News handling:** re-quote after the news, never shift p. This is the same rule as CLA-114 and CLA-602. If a shadow tag is wanted, `FT_HI ∧ TM_OUT` marks a "longer leash" state, not a risk state.

### 3.7 Oracle and post-mortem: how much do realised foul states cost 85¢+ legs?

These are legs with a width under 5¢ and ask ≥ 85¢. State: `ev` = 2+ in Q1 or 3+ by half; `fo` = 6 fouls.

| Side | State | n | games | hit | mid | resid | SE | misses |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| YES | clean | 1,100 | 88 | 90.0 | 89.4 | +0.6 | 1.0 | 110 |
| YES | ev | 123 | 53 | 86.2 | 89.1 | −2.9 | 3.1 | 17 |
| YES | fo | 23 | 14 | 87.0 | 90.2 | −3.2 | 8.9 | 3 |
| NO | clean | 2,242 | 88 | 90.1 | 90.4 | −0.3 | 0.6 | 221 |
| NO | ev | 257 | 62 | 93.0 | 90.6 | +2.4 | 1.7 | 18 |
| NO | fo | 52 | 19 | 92.3 | 90.6 | +1.7 | 3.2 | 4 |

Even with perfect foresight of the event, YES 85¢+ floors lose only about 3 pp. Excess misses were about 4.7 (17 observed against 12.3 expected at the clean miss rate) plus about 0.7 from foul-outs. That is roughly 5 legs over 15 slates.

On a 3-leg ticket of 90¢ legs (fill near $1.37 per $1), removing those 5 legs would not have flipped any lost ticket in CLA-425's oracle (0 of 220).

**This is why a live foul tag belongs in the post-mortem, not the gate.**

### 3.8 Live-tape staleness: can a live gate read foul state safely?

NBA in-play rows of `live_state_v1`, Dec 9–26: 15,239 rows, 109 games.

| Measure | Value |
|---|---|
| Median gap between captures of one game | 46 s |
| `last_play_age_s` p50 / p90 / p99 | 56 s / 222 s / 872 s (p90 and p99 include timeouts and breaks) |
| Rows with `last_play_age_s` over 120 | 24.7% |
| Scoreboard score ≠ play-by-play score (all in-play rows) | 25.1% |
| … when the last play is under 60 s old (live action) | **31.9%** |
| … when the last play is 60–180 s old | 21.8% |
| … when the last play is 180 s or older | 7.7% |
| Team fouls present | 99.9% |
| Per-player fouls present | **0%**: the tape carries team fouls, a bonus estimate (`penalty_est`, which ignores the last-2-minute rule) and box team fouls only |

Implications:
- Player foul state must be read from the ESPN summary play-by-play, as in CLA-236 stage A, which matches the box on 97.3% of player-games.
- That play-by-play trails the scoreboard during live action about a third of the time. A foul committed in the last 30–60 seconds may be missing.
- The gate must therefore require `TAPE_SYNC`: scoreboard and play-by-play scores agree, the last play is under 60 s old, and the fetch is under 60 s old.
- Failing that, the gate treats the state as **unknown** and holds. It never assumes "clean".
- At period breaks (Q1 end, halftime) sync is the norm, which is exactly when the two live decision points fall.

### 3.9 Other core sports (from executed earlier briefs; not re-run here)

| Sport | Foul-trouble analogue | Live / news / steam status |
|---|---|---|
| NCAAB | 2 first-half fouls cost 2.3 minutes. The event is twice as common as in NBA (CLA-331). Halftime whistle predicts second-half points +0.82/SD (z 3.4), mechanism only (CLA-527) | **Excluded from live tickets** (standing order). The halftime NO-tail test gained −0.0002 Brier and was never compared with a live mid. Research shadow only |
| NHL | Penalties: 2+ minors, a major or a misconduct (5.4 vs 2.4% as-of). One minor costs about 6 s of TOI (CLA-517) | No live gate; the penalty kill absorbs the cost. Major or misconduct = ejection → veto that player's live YES legs. Team PP opportunities for tail totals are null (CLA-526) |
| NFL / NCAAF | No foul-out. Targeting ejections about 0.08 per game, on defenders (CLA-517) | Route to the injury / early-exit lint (CLA-509), not to a foul gate |
| MLB | "Trouble" analogue = short start (≤ 18 batters faced; 26 vs 11% as-of, z ≈ 10). The mid prices it (+1.0 ± 1.4 vs mid, CLA-517) | Offseason (no December games). Live analogue = pitch count by inning; spec only |

---

## 4. Integration spec: timing, staleness and gate/boost actions

### 4.1 Timeline per NBA game

| Time | Input | Staleness check | Action on foul-trouble state |
|---|---|---|---|
| T−24h to T−6h | Nightly as-of build (`ftr_asof`, `FT_HI`) from ESPN summaries up to yesterday | `asof_last_game_date` ≥ the player's last game; else `STALE_PLAYER_WINDOW` (CLA-236 found 353 of 424 stale when summaries were missing) | **None.** Tag only. |
| T−6h to T−20m | Kalshi mids (tracker), Odds API 5M featured and prop lines, ESPN injuries / official report | Odds API: `market_last_update` ≤ 10 min old. Kalshi quote ≤ 5 min old and width < 5¢. ESPN item: use the stamp, not our capture time; our archive lags a median 21 min (CLA-114) | Steam or news → **re-quote at the current mid**. No foul adjustment (sections 3.5, 3.6). |
| T−20m to tip | Final injury check, ticket build | Same, plus a confirmed starter list | `FT_HI` may break **ties** between two legs of equal mid and equal rung class: prefer the non-flagged player. This is a tie-break, not a filter. |
| End of Q1 | ESPN summary play-by-play (player fouls), live tape (score, clock) | `TAPE_SYNC` true at the period break; play-by-play foul count equals the box foul count in the summary | No shift for 2 fouls in Q1 (section 3.2). `P5`/`FO` cannot occur yet. |
| Halftime | Same | Same | Re-price with `s_mk` (L610-H2S, shadow). `T3` → no shift. `T4` → **VETO** new live YES legs on that player. |
| Q3 / Q4 | Same | `TAPE_SYNC` | `P5` with more than 6:00 left → **VETO** new live YES legs. `FO` → the leg is decided by the box. Kalshi settles on the final stat. |
| Final + 1 h | Box score, `leg_grades` | — | Post-mortem tag (section 6.2) |

Live Kalshi placement is **not** authorised. `LIVE_LEG_STATUS.md` keeps every live leg UNMODELED until a registered rule beats the live ask out of sample on 30+ games and 150+ first-observation legs, and the current hard override is research only. The live rows above are a shadow spec for when Blaine approves in-game work.

### 4.2 What each pipeline does with this topic

| Pipeline | Gate / boost | Rule |
|---|---|---|
| **Protected star floors (`*PROT YES`)** | Neutral | Keep the existing rule: `*PROT` YES only at 96¢+ (CLA-276/296). Protected settlement covers players who never enter in the first half. It does **not** cover foul benching or a foul-out after entering (CLA-331 receipt text). The oracle cost is about 3 pp (section 3.7), already inside the ask's calibration. No foul shift. |
| **Right-tail breakouts (YES upper rungs)** | Neutral pre-game | `FT_HI` breakout candidates hit no differently. Live: `T4` / `P5` veto applies. |
| **Independent extreme tail-total / spread boosters** | None from player fouls | NBA game whistle is null for tail totals (CLA-146, CLA-527). Team-foul bonus state on the tape is not a booster input (`penalty_est` ignores the last-2-minute rule). Do not use it. |
| **Dabble 16-leg** | Neutral | Dabble slips are pre-game and placed by Blaine. The foul flag is null on Dabble legs (CLA-146). Use `FT_HI` only as the same tie-break. The slip stays exactly 16 legs. |
| **Combo multiplier efficiency** | No effect | No leg probability moves, so no multiplier is bought or lost. Never swap a priced leg for a lower-mid leg because of `FT_HI`. If the safer ceiling rung for a player is at its exposure cap, switch to a different player; do not move to a tighter rung. |
| **Pre-bet audit** | Tag | Write `ft_hi`, `asof_last_game_date`, `stale_player_window` and `tm_out` into the immutable pre-bet snapshot (schema 6.1). |
| **Post-mortem** | Tag | Write `live_ft_state` at Q1 end, halftime and the end of Q3, plus `foul_cost_attrib` (section 6.2). Replace `pm_counterfactual.py:46`'s box-fouls ≥ 5 rule, which has recall 3/31 (CLA-425), with the early-state definition. That is a proposal only; production code is untouched. |

### 4.3 Odds API 5M budget for the inputs above

Props are billed per event as markets × regions per call (`research/FREE_ODDS_SOURCES.md:225-243`).

| Schedule | Credits per slate |
|---|---:|
| 10-game NBA slate, 3 prop markets, 1 bookmaker group, every 5 min from T−3h (36 sweeps × 30) | 1,080 |
| Every 2 min in game for 2.5 h (75 sweeps × 30) | 2,250 |
| **Total** | **about 3,300** |

That is about 100,000 credits a month, or 2% of the 5M plan. The foul gate itself needs **no** Odds API credits, because its inputs are ESPN play-by-play and the live tape.

---

## 5. Pseudocode and prototype

Prototype: `research/claude_architect/reports/CLA-610_scripts/cla610_foul_live_gate.py`. It is **not executed**: `python3` is refused in this runner. Its numbers are copied from the jq runs above.

```
def live_foul_gate(leg, pbp, tape, asof, now):
    # leg: {player_id, market in {points,rebounds,assists}, side, rung, pre_mean, pre_sd, mid_now?}
    # 1. staleness
    if not tape_sync(tape, now):          # sb score == pbp score, last_play_age <= 60, fetched <= 60 s
        return HOLD("STALE_TAPE")
    if pbp.box_fouls(player) != pbp.pbp_fouls(player):
        return HOLD("FOUL_COUNT_MISMATCH")
    f = pbp.fouls_by_period(player)       # exclude 'Offensive Foul Turnover'
    state = classify(f, tape.period, tape.sec_remaining)   # C, T2Q1, T3, T4, P5, FO
    # 2. hard vetoes (YES only; NO ceilings are not placed on Kalshi)
    if leg.side == 'yes' and state in {'T4', 'P5'}:
        return VETO(state)
    # 3. re-price (shadow): generic second-half share, no foul multiplier
    s = S_MK[leg.market] if tape.is_halftime else remaining_share(tape)   # 0.492 / 0.481 / 0.475 at half
    p = rest_of_game_prob(leg, stat_so_far, s)          # Poisson (reb/ast) or normal (pts)
    # 4. never exceed the live ask anchor (CLA-075 trap: model >> ask = model error)
    p_out = min(p, leg.mid_now) if leg.mid_now else p
    return SHADOW(p_out, state, tags)
```

Pre-game:

```
def pregame_foul_tag(player, asof):
    ft_hi = asof.ftr >= 0.15 and asof.n >= 8
    return {'ft_hi': ft_hi, 'stale': asof.last_game_date < player.last_game_date,
            'action': 'TIEBREAK_ONLY'}    # never shifts p, never filters
```

---

## 6. Shadow-output schemas

### 6.1 `cla610.ft_live.v1`: one row per leg per read (pre-game, Q1 end, halftime, Q3 end)

| Field | Type | Meaning |
|---|---|---|
| `schema` | str | `cla610.ft_live.v1` |
| `read_ts_utc` | str | Time of the read |
| `phase` | str | `PRE`, `Q1E`, `HALF`, `Q3E` |
| `event_id`, `player_id`, `player_name`, `team` | str | Keys (ESPN ids) |
| `ticker`, `market`, `side`, `rung` | str/int | Kalshi leg |
| `mid_now`, `ask_now`, `width_now`, `quote_age_s` | num | Kalshi quote at the read; null in game until a live prop tape exists |
| `pre_mean`, `pre_sd` | num | Forecast at the last pre-tip generation |
| `ftr_asof`, `ft_hi`, `n_prior`, `asof_last_game_date` | num/bool/int/str | Pre-game features |
| `tm_out`, `tm_out_names` | bool/list | Teammate-Out news before tip |
| `move_6h_c` | num | Kalshi mid move T−6h → now, in cents |
| `odds_market_last_update_age_s` | num | Odds API freshness at the read |
| `f_q1`, `f_h1`, `f_q3`, `f_now` | int | Player fouls |
| `live_ft_state` | str | `C`, `T2Q1`, `T3`, `T4`, `P5`, `FO`, `UNKNOWN` |
| `tape_sync`, `last_play_age_s`, `sb_pbp_mismatch` | bool/num/bool | Staleness |
| `stat_so_far`, `need` | int | Live |
| `p_live_v0`, `p_live_v1` | num | Re-price at share 0.5 and at `s_mk` |
| `action` | str | `NONE`, `TIEBREAK`, `HOLD_STALE`, `VETO_T4`, `VETO_P5` |
| `shadow_only` | bool | Always true until promotion |

### 6.2 `cla610.ft_pm.v1`: one row per graded leg (post-mortem)

| Field | Meaning |
|---|---|
| `ticker`, `side`, `hit`, `ask`, `mid` | Graded leg |
| `live_ft_state_q1e`, `_half`, `_q3e`, `final_pf` | States |
| `min`, `b10`, `min_short` | Minutes vs prior-10 mean; `min_short = b10 − min ≥ 6` |
| `foul_cost_attrib` | `FOUL_BENCH` (event and `min_short`), `FOUL_NO_MIN_LOSS`, `MIN_SHORT_NO_FOUL`, `OTHER` (the CLA-236 tags), plus `FOUL_OUT` |
| `pre_ft_hi`, `pre_action` | What the pre-bet snapshot said |

---

## 7. Promotion criteria and ledger

### 7.1 Leads

| Lead | What would promote it | Status |
|---|---|---|
| **L610-H2S**: second-half share `s_mk` in live halftime re-pricing | Forward test on games opened only after Blaine approves (the Dec 27+ holdout stays sealed): 30+ games and 300+ halftime-alive legs. Game-clustered t ≥ 3.0 for the Brier gain over share 0.5. **And** a comparison against a live Kalshi prop mid once one is captured. Gate passes only if `p_live_v1` is no worse than the live mid. | Shadow. In-sample walk-forward t 2.91 on one split. |
| **L610-NO3**: NO ceilings when `f_h1 >= 3` | Same bar, plus permission for in-game NO ceilings. The standing rule says "No player NO ceiling traps", and Kalshi NO ceilings are not placed. | Not actionable. 99/100 vs 95.4% on 100 test legs in about 30 games. Logged for Maya. |
| **VETO_T4 / VETO_P5** | A safety veto, not an edge. It may run in shadow from day one. Promotion to a live gate needs Blaine's in-game approval and 20+ forward vetoed legs with hit ≤ the live mid | Spec; the sample is too small to measure (4 player-games of T4 in 88 games) |
| `FT_HI` pre-game tie-break | None needed. A tie-break between equal-mid legs cannot lower expected hit probability | Allowed as ranking only, after Blaine sees this |

### 7.2 Size needed

A 3 pp YES-floor effect at p ≈ 0.9 (σ ≈ 0.30) needs (3 × 0.30 / 0.03)² ≈ **900 flagged legs** for t 3. The realised-event (oracle) group supplies about 8 per slate, and a pre-game flag carries only a fraction of that effect. CLA-517 computed 7,000 to 1,000,000 flagged legs. That is why the pre-game flag can never promote.

### 7.3 Multiple-testing ledger

Count these toward the program ledger:

| Family | Cells |
|---|---:|
| Halftime cells (6 market-sides × 3 states) | 18 |
| Q1 cells | 18 |
| Mechanism cells | 9 |
| Walk-forward comparisons | 2 |
| Steam cells | 12 |
| News cells | 8 |
| Event-rate cells | 4 |
| Oracle cells | 6 |
| **Total** | **77** |

Bonferroni at α 0.05 needs |z| ≥ 3.2. Nothing reaches it: the best are +2.5 (wrong direction) and 2.9 (L610-H2S, not a foul effect). Record the whole set as **six versions** in `hypothesis_families.jsonl`: NBA-09 live-Q1, live-half, live-WF, steam, news, oracle. All are null except H2S, which is shadow.

---

## 8. Maya's red-team notes

1. **Selection of legs.** The legs are Kalshi ladders that existed pre-game, not a random sample of player-games. T3 players are more often bigs and guards with high foul rates. Mitigation: the mechanism table (3.3) uses unique player-games and agrees with the leg cells.
2. **Base-model miscalibration.** v0 under-hits rebound YES floors by about 9 pp at halftime, consistent with CLA-602's finding that Poisson λ = 0.5 × mean is overconfident. Because the foul contrast is a difference against the same base, the base error cancels to first order. The share fix (v1) removes part of it. Points use a normal approximation; a negative-binomial version was not tried.
3. **Overtime excluded.** Overtime legs (a few percent) were dropped from the live cells. A live rule must treat overtime as extra time with share > 0.
4. **Play-by-play points.** The Q1 points state uses CLA-033, where points match the box on only 89.6%. The Q1 points cells are the least reliable. Halftime points use CLA-236 `h`, which matches on all but 2 rows.
5. **News filter look-ahead.** `TM_OUT` keeps only Out stamps whose player then played 0 minutes. Live, a Questionable-to-Out flip after the read would be missed. The interaction is null either way.
6. **No live market.** Every live number is against a model, not a live ask. The CLA-075 trap applies: model ≫ ask in a live state is a model error. Hence `p_out = min(p, mid_now)`.
7. **Holdout.** Dec 27 capture rows and Dec 27 `data/cbb/summaries` exist on disk. Neither was read for outcomes. The tape staleness pass used only Dec 9–26 files.
8. **Small cells.** T4 has 4 player-games and P5 was never isolated. The vetoes rest on mechanism (minutes ratio 0.889, rebounds ratio 0.52) and common sense, not on measured leg lift. They are labelled as safety vetoes, not edges.

---

## 9. EE² and Sora's contrarian angle

- **Horizontal.**
  - NHL: penalty trouble is absorbed by the penalty kill.
  - NFL/NCAAF: no foul-out; use the exit lint.
  - MLB: the pitch count is the live analogue (spec only).
  - NCAAB: the strongest mechanism, but excluded.
  - Periods: Q1-end and halftime were tested. Q3-end `P5` is the only remaining live cell and needs a forward sample.
- **Vertical.**
  - Data: ESPN play-by-play fouls.
  - Simulation: the share-corrected re-price.
  - Calibration: walk-forward.
  - Pricing: min with the live mid.
  - Audit: the post-mortem tags.
  - Cash-out stays locked OFF; nothing here touches it.
- **Mirror.** A foul-troubled player's *teammate* gains the benched minutes. CLA-331 found that a realised foul-trouble game for the opposing starting centre lifts a star by +1.9 ± 0.75 points, but the pre-game flag on that centre shows nothing. Live, `T4` on an opposing centre is a candidate trigger for the star's live YES floor. Shadow only, and it needs the live prop tape.
- **Second-order market reaction.** Kalshi live prop makers (when quoting) likely reprice on the scoreboard and minutes, not on foul counts. Our data says fouls carry nothing beyond the box at the break, so there is no exploitable lag to model. The one asymmetry is NO ceilings at T3 (L610-NO3), which is banned on our side.
- **Self-compounding.** Wire `cla610.ft_live.v1` into the zero-Grok shadow loop: a halftime read per game from the ESPN summary, a nightly forward score of v0 vs v1, and an automatic alert when forward t on L610-H2S crosses 3.0.
- **Sora's contrarian hypotheses** (for `research/dreamer/CONTRARIAN_BACKLOG.md`; not logged by this worker, because the brief allows writing the report only):
  1. **Hazard view of foul-outs.** A player's foul hazard per minute rises with the foul count, and so does the coach's benching hazard. That is a two-state competing-risks model. Test whether `P5` with more than 6 min left predicts fewer than 3 more minutes.
  2. **Bonus-state possession inflation for tail totals.** Late-Q4 team fouls in the bonus add free throws. The tape's `penalty_est` is wrong in the last 2 minutes, so rebuild it from play-by-play before testing NBA NO Over tails.
  3. **Referee-crew × foul-prone big.** CLA-527 found crew effects of about 0.9 fouls per game in NBA, so this interaction is predicted dead. Log it as a dead-end check.

---

## 10. Reproducibility and limitations

- Programs: `CLA-610_scripts/README.md` holds every jq body as run (one line each). Inputs are listed in section 1. All runs took seconds to under 2 minutes.
- Not executed: `cla610_foul_live_gate.py` (python3 refused). Its constants are copied from `p3_wf.json`.
- Limitations:
  - one NBA season slice (15 slates with legs);
  - no in-game Kalshi prop quotes;
  - no historical sharp-book prop timestamps (the Odds API archive has close-only props);
  - an ESPN capture lag of a median 21 minutes for injury news;
  - live tape player fouls absent.

**Bottom line for Blaine:** foul trouble needs no gate before placement. A live floor needs only two hard vetoes and a correct second-half share. Its other place is the post-mortem.
