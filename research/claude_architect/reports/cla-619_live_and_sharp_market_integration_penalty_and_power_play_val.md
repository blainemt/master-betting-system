# CLA-619: Live and sharp-market integration of NHL penalty and power-play value

**Worker:** Claude Architect, worker 6 · **Date:** Monday, December 28, 2026, 5:27 AM PT onward
**Catalog row:** NHL-07 (penalty and power-play value) in `research/discovery/niche_micro_stats_catalog.md`
**Scope:** research, spec and prototype only. No bets, RFQs, production edits, daemon restarts, commits or pushes. No SQLite database or `-wal`/`-shm` file was opened. Every game used was played before December 27, 2026, so the holdout stays sealed. Three Dec 27 games in the ESPN folder were filtered out by start time.
**Personas:** Devon built the passes, Maya red-teamed them (§10), and Sora's cross-domain notes are in §9.

---

## 0. Verdict

**KILL the power-play value as a live or steam-conditioned probability input.** It does not shift, boost or rescore any leg in any phase (pre-game, after news, or in-game). Keep three gates as **hygiene blocks**. They decide when a quote may be trusted. They make no claim to an edge.

1. **Steam-freshness block (pre-game, every NHL game leg and booster).** Price NHL total and booster legs only against a Kalshi quote taken after the latest sharp-book total update. The DraftKings open-to-close total move passes into the result (r 0.21, z 3.7, 317 games). The close beats the open on Brier in every chronological cell (§4.4).
2. **Lineup-news re-quote block (pre-game).** If a power-play regular is scratched, block legs on that team's skaters until a quote at least 20 minutes after the news. Do not shift any probability. The vacated-share effect is null against the mid once one game is dropped: −1.2 ± 4.0 pp (§4.5).
3. **Live freeze (in-game, shadow only, because every live leg is still UNMODELED).** Do not take an in-game NHL total quote in four cases:
   - within 90 s of a goal or penalty (wall clock);
   - while the state tape disagrees with the Kalshi ladder's settled rungs;
   - while a power play has at least 60 s left and the rung is within two goals of the current score;
   - in the 20 minutes before a confirmed lineup change, as in gate 2.

   On a pre-game booster rung (9–10 goals needed), a full power play is worth under 1c, which is under one tick of quote width. Mid-game rungs needing 3–5 goals move 1–2c, and on observed rows priced at 15c or less the shift averaged +0.6 pp. Only late rungs needing 1–2 goals move by several cents, and those are frozen. Adding the PP state to the mid made Brier worse (§4.2).

**One new shadow lead, not promotable: S619-1, "steam-up tail".** When the DraftKings implied total rose by more than 0.10 goals from open to close, 9+ goal games came in 5 to 13 pp above the Poisson value implied by the close. The sign held in both chronological halves: +5.0 on 64 games and +12.7 on 28. In combined z it is about 1.5 to 2, and the 10+ goal tail does not agree. The risk falls on NO Over 8.5 boosters. It needs Kalshi tail asks, not a Poisson proxy, before anyone tests it as a veto. Log it in the multiple-testing ledger. It has nothing to do with power plays: expected power-play chances do not predict the move (r −0.02).

This is the fifth look at NHL-07. CLA-155, CLA-245, CLA-340 and CLA-434 all rejected power-play features as leg selectors against the Kalshi mid. This brief adds the live, steam and news layers and finds the same answer in each. Sibling briefs CLA-617 and CLA-618 landed during this run and agree on every overlapping question (§4.7). CLA-618 also shows that Kalshi in-game spread mids already move about 3c at PP onset.

---

## 1. Executive summary (numbers)

| # | Question | Sample | Result | Use |
|---|---|---|---|---|
| R1 | How much is a live power play worth? | 267 games before Dec 9 | 5.58 power plays and 603 PP-seconds per game. Conversion 22.6%. Goals per 60 minutes: 8.16 in PP states vs 5.82 at even strength (empty-net goals included). A full 2:00 minor adds about **0.08 goals** | Size bound for every live rule |
| R2 | Does the in-game Kalshi NHL total mid ignore PP state? | 1,049 quote rows; 15 games; 149 rows in PP states (20 snapshots, 12 games) | Adding PP-state goals to the mid moves it **+0.96 pp on average (max +3.9 pp), +0.58 pp on tail rungs**. Brier: **mid 0.10966 vs adjusted 0.11252** (worse) | No live PP adjustment |
| R3 | Do whistles persist within a game? | 317 games, month-demeaned | P1 penalties → P2+P3 penalties r 0.074 (z 1.32), slope +0.105 penalties. P1+P2 → P3 r 0.099 (z 1.76). P1 penalties → later goals slope +0.15 (z 1.81). PP goals through P2 → P3 goals r 0.02 | No intermission whistle gate |
| R4 | Does sharp steam track power-play expectation? | 317 games, DraftKings open and close via ESPN | Expected PP chances vs open implied total r **0.175 (z 3.16)**, so the open prices it. Expected PP chances vs the move r **−0.018**. Move vs realized PP chances r 0.10 (z 1.8). Moneyline move vs PP differential r 0.02 | Steam is independent of PP value |
| R5 | Does steam pass through to the result? | 317 games | Move vs open residual r **0.206 (z 3.74)**, slope 1.80. Move vs close residual r 0.093 (z 1.67), slope 0.80. Close beats open on 9+ goal Brier in every cell (0.1597 vs 0.1638) | Steam-freshness block |
| R6 | Tail-total by move direction (S619-1) | 92 up / 132 flat / 93 down | 9+ goals: up **30.4% vs 23.1% close-Poisson**, flat 18.9 vs 19.9, down **11.8 vs 16.6**. 10+ goals: up 9.8 vs 14.0, down 8.6 vs 9.4 (no pattern) | Shadow lead only |
| R7 | Does a scratched PP regular's share pass to teammates? | 42 of 884 team-games; 665 teammate rows | PP-exposed teammates: excess PP points +0.054 ± 0.058 vs a baseline of +0.007. Second-unit teammates: +0.024 ± 0.018 vs −0.011. The share is redistributed (point ratio 1.45, noisy), but by **+0.03 to +0.05 PP points per player**, which is 1 to 2 pp on a 1+ point line | Re-quote, no shift |
| R8 | Are teammates' real Kalshi NO points legs mispriced after the scratch? | 109 NO legs, 11 games, 8 dates | All asks: −5.2 ± 6.9 pp vs mid. At 85c and up: 63 legs **−5.4 ± 5.7** vs +0.6 ± 1.1 on 1,156 other legs. **Dropping the worst game gives −1.2 ± 4.0** | Null; one game carries it |
| R9 | Feed staleness | 1,559 joined quote rows | In 9 rows the state tape was one goal behind the ESPN clock (goal 94 s earlier). The Kalshi ladder had already settled that rung at 99–100c | Kalshi leads the tape; check the ladder |

Side observation, not about power plays: on these five in-game slates (Dec 9–13), YES on NHL total rungs at 15c or less hit 1.2% against a 7.4% mid (256 rows, 15 games, game-clustered SE 2.2 pp). That is in-game tail NO legs winning more often than priced. It comes from five low-scoring slates, so it goes to the live-leg forward tracker and is not used here.

---

## 2. What was already settled (do not re-derive)

| Brief | Finding carried forward |
|---|---|
| CLA-155 | P(1+ PP point) = 1 − exp(−PP rate) is calibrated. Expected game penalties vs realized r 0.15, PP goals 0.05. Opponent penalty rate has the expected sign but cannot be confirmed (needs about 45,000 legs). 35.5% of lost Kalshi NO points legs were PP-driven. NO Over 9.5 hit 98.0% with no PP goal and 71.1% with three or more |
| CLA-245 | Nothing beats the ask. On Dec 26 the opponent-penalty Dabble shadow (S1) ran the wrong way (−16.5 ± 3.7) |
| CLA-340 | 0 of 16 PP vetoes beat the mid. Star 1+ point floors hit 83.0% ± 3.6 at 1.2+ points per game. **Same-unit PP pairs correlate 0.21 on 2+ points.** Tail totals do not move with expected PP goals. No NHL `*PROT` series exists |
| CLA-434 | 29.8% of NO ticket-leg misses were PP-driven, yet `pp1` ≥ 0.20 NO legs hit +3.2 ± 3.1 over the ask. A walk-forward PP offset loses on Brier. V1 veto ≈ placebo. Keep a log-only `mech` tag |
| CLA-339 / CLA-518 / CLA-526 | Expected PP chances are null against the DraftKings close on six NHL game-leg types. The whistle family is closed for legs in every core sport. The forecast → volume → total chain is priced |
| CLA-113 / CLA-114 | Steam passes through one for one in NBA, NCAAB and MLB (NHL untestable there). Kalshi NBA props move 10–20 min after an ESPN injury stamp. Re-quote; do not shift |
| CLA-124 / CLA-075 | Live tape traps (stale score); in-game Kalshi asks are calibrated at 90–99c; live cushion tables exist |

What is new here: (a) a leak-free penalty-interval state builder joined to real in-game Kalshi NHL quotes; (b) within-game whistle persistence; (c) the DraftKings NHL total open-to-close move (CLA-113 had no readable NHL opens; ESPN grading files carry them); (d) a vacated-PP-share news test against real Kalshi legs.

---

## 3. Data and leakage controls

| Source | Use | Notes |
|---|---|---|
| `data/raw/grading/espn_nhl_*.json` (320 files) | Penalty plays (`type.penaltyMinutes`, `penaltyType`, `team.id`, period, elapsed clock, `wallclock`), goals with `strength` (even, PP, SH, empty net), DraftKings `pickcenter[0]` total open and close line and odds, moneyline open and close | 317 games from Oct 28 to Dec 26 used; 3 Dec 27 games excluded (`utc ≥ 2026-12-27T08:00Z`). ESPN clock is elapsed time in the period (checked: goal clocks ascend with `sequenceNumber`) |
| `CLA-075_scripts/kq_join.jsonl` | In-game Kalshi NHL TOTAL ladder snapshots (bid and ask both sides, settlement) joined to the state tape | Dec 9–13 only; 28 games, 15 of them have an ESPN play file |
| `CLA-339_scripts/gm339.jsonl` | As-of expected PP chances per team (`xo_h`, `xo_a`) and realized chances | Strictly prior-date features (CLA-339 build) |
| `CLA-340_scripts/elig340.jsonl`, `legs340.jsonl` | As-of skater PP rate `a`, `pp1`, points rate `r`; 2,427 real Kalshi `KXNHLPTS` legs with ask, bid and result | Dec 3–21 and Dec 26 |
| `CLA-434_scripts/rg434.jsonl` | Full skater-game rosters, used to detect absences | 21,995 skater-games |

Leakage rules applied:
- **Live state is leak-free.** At game second `s`, a penalty counts as active only if `s0 ≤ s < s0 + duration`. A minor ends early only on an opposing PP goal **already scored** (`t ≤ s`). The nominal end is used for "seconds left" even when a later goal ends the power play in hindsight.
- Coincidental penalties at the same clock second cancel pairwise. Misconducts, game misconducts and fights paired with a fight are 0-duration or cancel.
- Goal and PP rates for the live adjustment came from games **before Dec 9** (267 games). The quote test covers Dec 9–13.
- Absence detection uses the **previous** team-game's `pp1` and the current roster. In live use the roster is the confirmed lineup, so this is available before the game.
- Within-game persistence uses month-demeaned counts. League penalties fell through the season (CLA-155 trap).
- What could not be leak-proofed: ESPN's DraftKings "close" may include a few seconds of in-game drift (CLA-062 saw this in NCAAF bowls). The steam tail cells (R6) use the close as the fresh line, so contamination would flatter the close, not S619-1.

Tooling: python3 needs approval in this runner, so every number comes from inline jq. The program bodies are saved in `CLA-619_scripts/README.md`. The Python prototype is unexecuted (§7).

---

## 4. Results

### 4.1 Size of a live power play (R1)

| Pre-Dec 9 (267 games) | Value |
|---|---|
| Power plays per game (both teams, after coincidental cancels) | 5.58 |
| PP-state seconds per game | 603 |
| PP conversion (PP goals per power play) | 22.6% |
| All goals per 60 min while a PP is active | 8.16 |
| All goals per 60 min at even strength (incl. empty net) | 5.82 |
| Extra goal rate in a PP state | 0.00065 per s (used 0.00074 per s, a deliberately generous figure that allows for empty-net goals inflating the even-strength rate) |
| Extra goals from a full 2:00 minor | about 0.08–0.09 |

The Dec 9–26 games (50) gave 22.7% conversion and 8.55 vs 5.72 goals per 60, the same picture.

What 0.09 goals does to a Poisson tail: dP(N ≥ n)/dλ is the Poisson pmf at n − 1, so the effect depends on how many goals the rung still needs.
Shift from a full 2:00 power play (+0.089 goals) on a rung with YES at 10c, by goals still needed (jq check):

| Goals needed | Remaining λ | Fair-price shift |
|---:|---:|---:|
| 9 (pre-game NO Over 8.5) | 5.43 | +0.75c |
| 6 | about 3.2 | about +1.0c |
| 3 | 1.10 | +1.85c |
| 2 | 0.53 | +2.87c |
| 1 | 0.105 | +7.65c |

- **Pre-game boosters** (9–10 goals needed): **under 1c**, below one tick of quote width before costs.
- **Mid-game rungs needing 3–5 goals:** 1–2c. That is the same size as the quote width, and live legs are UNMODELED anyway.
- **Late rungs needing 1–2 goals:** 3–8c. Those states are exactly where the tape and quote race each other, and this archive has too few of them to say whether Kalshi prices the PP. **The spec freezes them (G3c) and does not trade them.**

On the observed rows (R2) the shift averaged +0.96 pp, with a maximum of +3.9 pp, and +0.58 pp on rungs priced at 15c or less.

### 4.2 In-game Kalshi quotes vs power-play state (R2)

Method: for each in-game Kalshi NHL TOTAL rung (YES = final total > k) with a matching ESPN play file:
- compute mid m = (YES ask + YES bid)/2 and goals still needed n = k + 0.5 − current total;
- solve the remaining Poisson rate λ from m by bisection;
- add Δλ = 0.00074 × PP seconds left when a PP is active;
- re-price p1 = P(N ≥ n | λ + Δλ).

Rows were dropped when settled (n ≤ 0), at a mid outside 2–98c, with the tape's mismatch flag set, or where the tape total disagreed with ESPN's goal count at that clock (9 rows).

| Cell | Rows | Snapshots | Games | YES hit | Mid | Adjusted p1 | Residual vs mid | Game-clustered SE | Brier mid | Brier p1 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| All | 1,049 | 153 | 15 | 38.9% | 45.3% | 45.5% | −6.5 | 4.6 | 0.11388 | 0.11429 |
| Even strength | 900 | 133 | 15 | 38.9% | 44.9% | (= mid) | −6.1 | 4.8 | 0.11458 | 0.11458 |
| **PP active** | **149** | **20** | **12** | 38.9% | 47.8% | 48.7% | −8.9 | 5.7 | **0.10966** | **0.11252** |
| PP, tail rung (mid ≤ 15c) | 35 | 20 | 12 | 0.0% | 7.6% | 8.2% | −7.6 | 2.8 | 0.00690 | 0.00789 |
| Even strength, tail rung | 256 | 129 | 15 | 1.2% | 7.4% | — | −6.2 | 2.2 | 0.01636 | — |
| PP, near line (15–85c) | 75 | 20 | 12 | 28.0% | 43.3% | 44.7% | −15.3 | 10.9 | 0.19146 | 0.19683 |
| PP, penalty under 60 s old (wall clock) | 8 | 1 | 1 | 87.5% | 54.1% | 55.0% | +33.4 | — | 0.21320 | 0.20518 |
| PP, penalty over 60 s old | 141 | 19 | 11 | 36.2% | 47.4% | 48.4% | −11.3 | 5.8 | 0.10378 | 0.10726 |

Adjustment size on PP rows: mean +0.96 pp, range +0.03 to +3.9 pp.

Reading:
- The PP adjustment **makes Brier worse** on 149 PP rows. On these slates the mid already ran high, so raising Overs hurt. This sample (20 snapshots) cannot tell whether Kalshi prices the PP state. It can tell that the effect is too small to be worth placing on for boosters: a perfect PP model gains at most the adjustment size, which is under 1c on pre-game booster rungs and 1–2c on mid-game ones.
- The 45-second tape cadence caught only one snapshot within 60 s of a penalty. A "stale quote right after the call" test is not possible from this archive. The spec in §6 freezes that window rather than trading it.

### 4.3 Within-game whistle persistence (R3)

317 games. Counts are PP-creating penalties after coincidental cancels, demeaned within calendar month.

| Pair | r | z | Slope |
|---|---:|---:|---:|
| P1 penalties → P2+P3 penalties | 0.074 | 1.32 | +0.105 penalties per P1 penalty |
| P1+P2 penalties → P3 penalties | 0.099 | 1.76 | +0.070 |
| P1 penalties → P2+P3 goals | 0.102 | 1.81 | +0.148 goals |
| P1+P2 penalties → P3 goals | 0.097 | 1.74 | +0.070 |
| PP goals through P2 → P3 goals | 0.022 | 0.39 | +0.031 |
| Goals through P2 → P3 goals | 0.002 | 0.04 | +0.001 |
| Power play carried into P3 (63 games) | — | — | P3 goals 2.35 vs 2.13 (+0.22); P3 PP goals 0.30 |

Reading: the whistle persists weakly. One extra P1 penalty brings about 0.1 extra later penalties, which is worth about 0.02 goals mechanically. The observed +0.15 later goals per P1 penalty is mostly a "loose game" type effect, and it is not significant (z 1.8). It is the same non-persistence CLA-611 found for NBA first-half whistles. **No intermission gate on penalty counts.** A power play carried into a period is a known state with a known size (§4.1). The live freeze covers it, and it is not traded.

### 4.4 Sharp steam: DraftKings NHL total open → close (R4, R5, R6)

Implied total λ comes from the devigged Over price at the posted line, using Poisson P(N ≥ line + 0.5) solved for λ. The move is λ_close − λ_open (mean −0.03, SD 0.285 goals; 122 of 317 games moved more than 0.2 goals).

| Correlation (317 games) | r | z | Slope |
|---|---:|---:|---:|
| Expected PP chances vs open λ | 0.175 | 3.16 | +0.09 goals per chance |
| Expected PP chances vs move | −0.018 | −0.31 | — |
| Expected PP chances vs close residual (final − λ_close) | 0.028 | 0.50 | — |
| Move vs realized PP chances | 0.101 | 1.81 | — |
| Move vs realized penalties | 0.048 | 0.86 | — |
| Move vs realized PP goals | 0.188 | 3.40 | (tracks total goals, see next rows) |
| Moneyline move vs PP-chance differential | 0.022 | 0.39 | — |
| Move vs open residual (final − λ_open) | **0.206** | **3.74** | **1.80** |
| Move vs close residual | 0.093 | 1.67 | 0.80 |
| Realized PP goals vs close residual | 0.458 | 9.14 | 0.98 |

Reading:
1. The open already prices expected whistle (z 3.2). Steam does not move toward it, and the close leaves nothing (r 0.03). **Penalty and power-play value is not a steam predictor and not a post-steam residual.**
2. The move carries real information about the final total (z 3.7 against the open). The close is still slightly under-moved (slope 0.80, z 1.7). A quote set before the move is the risk. That is why gate 1 exists.
3. Realized PP goals explain the close residual (r 0.46). That only says how a total misses (CLA-155, CLA-434), not whether.

**Tail cells (S619-1).** Observed rate vs Poisson at λ_close and λ_open:

| Move | Games | 9+ goals observed | Close-Poisson | Open-Poisson | 10+ observed | Close-Poisson |
|---|---:|---:|---:|---:|---:|---:|
| All | 317 | 20.2% | 19.8 | 20.1 | 9.1% | 11.6 |
| Up (> +0.10) | 92 | **30.4%** | 23.1 | 19.9 | 9.8% | 14.0 |
| Flat | 132 | 18.9% | 19.9 | 20.0 | 9.1% | 11.6 |
| Down (< −0.10) | 93 | **11.8%** | 16.6 | 20.6 | 8.6% | 9.4 |

Chronological halves (Oct 28–Nov 30 vs Dec 1–26):

| Cell | Games | 9+ observed | Close-Poisson | Brier close | Brier open |
|---|---:|---:|---:|---:|---:|
| H1 up | 64 | 28.1% | 23.1 | 0.2053 | 0.2086 |
| H1 down | 60 | 10.0% | 17.0 | 0.0957 | 0.1035 |
| H2 up | 28 | 35.7% | 23.0 | 0.2462 | 0.2603 |
| H2 down | 33 | 15.2% | 15.9 | 0.1234 | 0.1272 |
| H1 all | 212 | 20.3% | 19.9 | 0.1604 | 0.1639 |
| H2 all | 105 | 20.0% | 19.6 | 0.1584 | 0.1636 |

- **Close beats open on Brier in all six cells.** Steam freshness is the robust part: a NO Over 8.5 booster priced off a pre-move line is wrong by about the move.
- S619-1 is that "up" games run further above the close than Poisson says (H1 +5.0, H2 +12.7) and "down" games further below (H1 −7.0, H2 −0.7). The up side has the same sign in both halves. The 10+ tail does not follow; the Poisson proxy overstates 10+ by about 2.5 pp overall (ESPN totals include the shootout goal, 47 of them). The 9+ up-minus-down contrast against the close is about 12 pp with an SE near 6, so z is about 2, and this is one of about 50 looks in this brief. **Shadow lead only.** It must be re-tested on real Kalshi NO Over 8.5 / 9.5 asks.

### 4.5 Lineup news: a scratched power-play regular (R7, R8)

Definition: a skater with `pp1` ≥ 0.20 (as-of chance of a PP point) in his team's previous game who is not on the current roster. VA is the summed as-of PP points rate `a` of all such absentees. Sample: 42 of 884 eligible team-games.

| Teammate cell | Rows | Team-games | As-of PP rate | Realized PP points | Excess | SE (team-game) | Points excess | SE |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| No absence, PP-exposed (`pp1` ≥ 0.10) | 5,008 | 842 | 0.236 | 0.243 | +0.007 | 0.011 | +0.063 | 0.018 |
| **Absence, PP-exposed** | 234 | 42 | 0.245 | 0.299 | **+0.054** | 0.058 | +0.100 | 0.085 |
| No absence, low PP (`pp1` < 0.10) | 8,542 | 842 | 0.043 | 0.031 | −0.011 | 0.003 | −0.031 | 0.009 |
| **Absence, low PP** | 431 | 42 | 0.041 | 0.065 | **+0.024** | 0.018 | +0.019 | 0.042 |
| Absence with VA ≥ 0.25, PP-exposed | 179 | 33 | 0.257 | 0.291 | +0.033 | 0.056 | +0.029 | 0.083 |

Relative to their baselines, PP-exposed teammates gain about +0.047 PP points and second-unit teammates about +0.035 (z about 1.9). The team's PP points are redistributed at about 1.45 times VA (noisy). Second-unit promotions take a visible share. The size per player is +0.03 to +0.05 points, which is 1 to 2 pp on P(1+ point). That is the same order as CLA-609's NBA vacated-share inheritance, where the mid under-applied it at walk-forward t 1.5.

Real Kalshi legs for teammates in those team-games (`legs340` join on game and player):

| Cell | Legs | Games | Hit | Mid | Residual | SE (game) |
|---|---:|---:|---:|---:|---:|---:|
| NO, any ask, absence | 109 | 11 | 78.0% | 83.2% | −5.2 | 6.9 |
| NO, ask ≥ 85c, absence | 63 | 11 | 84.1% | 89.5% | −5.4 | 5.7 |
| NO, ask ≥ 85c, no absence | 1,156 | 110 | 89.4% | 88.9% | +0.6 | 1.1 |
| NO, ask ≥ 85c, absence, worst game dropped | 60 | 10 | — | — | **−1.2** | 4.0 |
| YES, absence | 3 | 2 | 1 of 3 | 73% | — | — |

One game carries the dip. **No veto and no shift.** The news rule is to re-quote, as with NBA (CLA-114): Kalshi moves 10–20 minutes after the news, and the pre-news and re-quoted mids have equal Brier once the move lands. The NHL lag has not been measured; the 20-minute figure is carried over from NBA and is marked unverified.

### 4.6 Feed staleness (R9)

9 of 1,559 joined rows had the state tape one goal behind ESPN's play clock (goal wall clock 94 s before the quote, tape lag 37 s). In every one of them the Kalshi ladder had already re-priced: rungs up to 3.5 showed YES bid 99c, ask 100c. **Kalshi leads our tape.** The live staleness check must compare the tape against the ladder's settled rungs (highest rung with YES bid ≥ 99c), as CLA-124 found for NBA. It must never trust the tape alone.

### 4.7 Cross-check with sibling briefs that landed during this run

Two neighbouring live/sharp briefs finished while this one was running (5:34–5:38 AM PT). I read their memory notes, not their full reports. They use overlapping sources with different features, so they are partly independent replications.

| Question | This brief | CLA-618 (penalty drawing, NHL-06) | CLA-617 (projected PP1 unit, NHL-05) | Agreement |
|---|---|---|---|---|
| Does Kalshi price live PP state? | TOTAL rungs, 15 games, 20 PP snapshots: PP adjustment worsens Brier; size ≤ 3.9c | All 28 games, joined via the Kalshi event code to `CLA-154_scripts/pen.jsonl`: **spread mids move about +3c toward the PP side at onset (about the theoretical value)**; live PP offsets fail walk-forward on 2 of 3 markets | — | Yes. Kalshi already re-prices PP onset, so G3c stays a freeze and is not an opportunity |
| Within-game whistle | Volume persists weakly (r 0.07–0.10, z ≤ 1.8) | Volume does not persist (t 0.8). **The call differential evens up: the P3 chance differential reverts −0.16 per unit (t −5.4, both halves)** | — | Yes on volume. Evening-up concerns direction, not volume, and is priced through the score-state mid (CLA-618 found no live offset that survives). No intermission gate |
| Sharp steam vs penalty expectation | Expected PP chances vs DK move r −0.02; vs close residual r 0.03 | Chance index vs DK total move t −1.0; vs total minus close t 0.19 | Books' open→close within 1 pp by PP1 class | Yes, three different indices all null |
| Vacated PP share | 42 team-games; real NO legs −1.2 ± 4.0 without the worst game | Lineup draw loss ≤ 0.25 chances, ≤ 0.6 pp on any leg | Vacancies (12 games) null | Yes |
| Live re-price baseline | (Poisson on the in-game mid) | — | A pregame-mid Poisson scaled by time left is calibrated at the 2nd intermission (91.2 vs 91.2, n 1,713) | Supports using the mid, not a PP model |

Two notes for anyone extending this:
- CLA-618's 28-game join is the better live sample. A re-run of §4.2 on TOTAL rungs should reuse its `live_rows.jsonl` rather than this brief's 15-game `live619.jsonl`.
- CLA-618 notes that in-game ladder snapshots are 300–700 s apart, so PP reaction speed cannot be measured from this archive. G3's 90-second event freeze is therefore a design choice, not a measured lag.

---

## 5. Impact on winning each parlay leg

| Leg class | Effect of this topic | Rule |
|---|---|---|
| **Protected star floors** (`*PROT` YES) | No NHL `*PROT` series exists (CLA-340, CLA-434). In other sports the mandatory `*PROT` YES rule and its 96c floor stand. PP value does not raise or lower an NHL 1+ point floor beyond the mid; a full power play is worth about 1 pp to a PP1 skater | No PP input. If an NHL `*PROT` series appears, NHL player YES legs must be `*PROT` and the standard 96c rule applies |
| **Right-tail breakouts** (YES 2+/3+ points) | PP is how 2+ point games happen (CLA-155: two-thirds of rung-3 NO losses PP-driven), but it is priced. Vacated PP share gives +0.03 to +0.05 points (R7) | No boost. Same-unit PP pairs correlate 0.21 (CLA-340): one leg per PP unit per ticket |
| **Independent extreme tail-total boosters** (e.g. NO Over 9.5 goals) | A live PP is worth under 1c on pre-game booster rungs and 1–2c mid-game (R1, R2). Pre-game PP expectation is priced (R4). **Steam is the risk** (R5): price only after the latest sharp total update. S619-1 says up-moved games are where NO Over 8.5 is weakest | Gate 1 (steam freshness) is hard. S619-1 is logged in shadow. Goalie, xG and referee filters for boosters are unchanged |
| **Spread and puck-line legs** | Moneyline move does not track PP differential (r 0.02). The "PP-edge predicts winner" result (CLA-339) is priced at the close | No PP input |
| **Player NO ceilings** | The standing order against NO ceiling traps applies. Where the NO-leg gate admits one, the vacated-share news needs a re-quote (gate 2), not a shift | Gate 2. If the safer rung is at its exposure cap, switch player, never tighten the rung |
| **Dabble 16-leg** | NHL Dabble Less legs vs low-penalty opponents failed forward (CLA-245: −16.5 on Dec 26). No PP filter changes leg choice | Slips stay exactly 16 legs. On NHL slates wait for goalie and lineup confirmation (about 2:30 PM PT) so gate 2 can fire before Blaine finalizes. No PP-based swaps |
| **Combo multiplier efficiency** | A stale booster wastes multiplier on a leg with lower true probability. A PP-unit stack doubles correlated risk | Gates 1–2 cut stale legs. Unit cap per ticket |
| **Pre-bet audit** | Add the steam age, news age, PP-unit overlap and ladder-vs-tape check to the immutable pre-bet snapshot | Shadow schema §8 |
| **Post-mortem** | PP goals explain the total residual (r 0.46) and about 30% of NO misses, but do not predict them | Keep the CLA-434 `mech` tag; add `steam_dir` and `vac_pp` tags |

---

## 6. Spec: timing, staleness and gates

### 6.1 Feature definitions (exact)

Pre-game (per game g, team T, skater i):
- `xo_g` = expected PP-creating penalties for both teams, as of the previous date (CLA-339 `xo_h + xo_a`). Logged, not used.
- `lam_open_g`, `lam_now_g`: Poisson λ solved from the devigged sharp-book Over price at the posted total line, from The Odds API 5-minute feed (`totals` market; DraftKings plus a two-book quorum when available). `lam_open_g` is the first snapshot of the day; `lam_now_g` is the latest one.
- `steam_g` = `lam_now_g − lam_open_g` (goals). Classes: `up` if > +0.10, `down` if < −0.10, else `flat`.
- `sharp_age_s` = now − `book_last_update` of the snapshot behind `lam_now_g`.
- `kalshi_age_s` = now − time of the Kalshi orderbook read for the leg.
- `kalshi_after_steam` = true if the Kalshi read is later than the latest sharp total update that moved `|Δλ|` ≥ 0.05.
- `pp1_i` = 1 − exp(−a_i), with a_i the as-of PP points per game (CLA-245 definition).
- `pp_unit_i` = PP1 if `pp1_i` ≥ 0.20, PP2 if 0.10 ≤ `pp1_i` < 0.20, else none.
- `vac_pp_T` = Σ a_j over skaters j with `pp1_j` ≥ 0.20 in T's previous game who are absent from T's confirmed lineup (ESPN or NHL lineup, goalie and lineup report about 2:30 PM PT on NHL slates).
- `news_age_s` = now − earliest timestamp at which the lineup change was visible in our feeds.

In-game (state at game second s, from the live tape plus ESPN plays, leak-free):
- Penalty intervals as in §3. `pp_side` ∈ {home, away, ev}. `pp_left_s` = nominal seconds left on the power-play side's longest active interval against the opponent.
- `last_event_age_s` = quote time − max(wall clock of the latest goal, wall clock of the latest PP-creating penalty).
- `ladder_total` = largest k with a Kalshi YES bid ≥ 99c on an Over-k rung, plus 0.5 (a lower bound on the true total).
- `tape_ok` = (tape total ≥ `ladder_total`) and not `score_mismatch_sb_vs_pbp` and tape `last_play_age_s` < 120.
- `need_n` = k + 0.5 − current total; `near_line` = `need_n` ≤ 2.
- `pp_dp` = P(N ≥ n | λ_mid + 0.00074 × `pp_left_s`) − mid. Logged only.

### 6.2 Gates (all shadow until promoted; none changes a probability)

| Gate | Phase | Applies to | Condition | Action |
|---|---|---|---|---|
| G1 steam freshness | pre-game | NHL game total, team total and booster legs | `kalshi_after_steam` false, **or** `sharp_age_s` > 900 or missing, **or** `kalshi_age_s` > 300 | BLOCK (re-quote, then re-evaluate) |
| G1b steam tail (S619-1) | pre-game | NO Over 8.5 / 9.5 boosters | `steam_g` = up | LOG ONLY (`s619_flag`); no veto until §8 is met |
| G2 lineup news | pre-game | all legs on skaters of team T, and that game's totals | `vac_pp_T` > 0 and `news_age_s` < 1200 | BLOCK until a Kalshi quote at least 20 min after the news; then accept at the new quote, no shift |
| G2b unit cap | pre-game | YES or NO player-point legs on one ticket | two legs with the same team and both `pp_unit` = PP1 | LINT FAIL: keep the higher-mid leg and switch the other to a different player (never a tighter rung) |
| G3 live event freeze | in-game | any live NHL leg (UNMODELED) | `last_event_age_s` < 90 | NO-TRADE |
| G3b ladder-vs-tape | in-game | any live NHL leg | `tape_ok` false | NO-TRADE; re-poll |
| G3c PP near-line | in-game | live NHL totals | `pp_side` ≠ ev and `pp_left_s` ≥ 60 and `near_line` | NO-TRADE (mid can move 2–4c) |
| G4 post-mortem tags | after settlement | all NHL legs | — | `mech` (CLA-434), `steam_dir`, `vac_pp`, `pp_driven` = would the leg have won with PP goals removed |

Timing on a standard NHL slate (Pacific):
1. About 10:00 AM: first pool build. Record `lam_open_g` from the first Odds API snapshot of the day.
2. Every 5 min: refresh `lam_now_g`. G1 re-evaluates every candidate total or booster leg on each refresh.
3. About 2:30 PM: goalie and lineup confirmations. G2 runs, and the Dabble 16 is finalized after this.
4. Ticket placement from about 2:50 PM, only on legs that passed G1 and G2 on a quote under 5 min old. Pre-game placement stays preferred.
5. In-game: G3 rules log only; no live NHL legs are placed.

### 6.3 Pseudocode

```
for leg in candidate_legs(slate, sport="NHL"):
    g = leg.game
    snap = odds5m.latest(g, market="totals")           # sharp book
    lam_now  = poisson_lambda(snap.line, devig(snap.over, snap.under))
    lam_open = odds5m.first_of_day(g).lambda
    steam    = lam_now - lam_open
    k_read   = kalshi.orderbook_time(leg.ticker)
    flags = []
    if leg.kind in {"total","team_total","booster"}:
        last_move = odds5m.last_update_with_abs_move(g, min_dl=0.05)
        if k_read < last_move.t or now - snap.book_last_update > 900 or now - k_read > 300:
            flags.append("BLOCK_G1_STEAM_STALE")
        if leg.side == "no" and leg.k in {8.5, 9.5} and steam > 0.10:
            flags.append("LOG_S619_STEAM_UP")
    vac = sum(a_j for j in prev_game_pp1_ge_020(team(leg)) if j not in confirmed_lineup(team(leg)))
    if vac > 0 and now - news_time(team(leg)) < 1200 and k_read < news_time(team(leg)) + 1200:
        flags.append("BLOCK_G2_LINEUP_REQUOTE")
    emit shadow_row(leg, steam, lam_open, lam_now, vac, flags, p_used = leg.mid)   # probability = mid, unchanged

for ticket in candidate_tickets:
    pp1_legs = [l for l in ticket.player_legs if pp_unit(l.player) == "PP1"]
    for team, legs in groupby(pp1_legs, team):
        if len(legs) > 1: flags.append("LINT_G2B_PP_UNIT")   # switch player, never tighten rung
```

The live branch (G3) runs only in the shadow logger. The state builder is `build_pp_state()` in the prototype.

---

## 7. Prototype

`CLA-619_scripts/cla619_pp_live_gate.py` is unexecuted: python3 needs approval in this runner. It holds:
- `penalty_intervals()` (coincidental cancel, durations);
- `pp_state()` (leak-free state at second s);
- `poisson_tail()` / `solve_lambda()`;
- `steam_lambda()` (devig plus Poisson λ from American odds);
- `gate_pregame()`, `gate_live()`, `lint_ticket()` and a JSONL shadow writer;
- `--selftest` with fixtures built from the R1/R2/R9 cases.

The jq programs that produced every number are in `CLA-619_scripts/README.md`. Re-running them on the saved extracts reproduces the `res_*.json` files.

---

## 8. Shadow output schema (`cla619.nhl07.live.v1`)

One JSON line per (leg, evaluation time):

| Field | Type | Meaning |
|---|---|---|
| `schema` | str | `cla619.nhl07.live.v1` |
| `ts` | ISO str | evaluation time (UTC) |
| `slate_date` | str | Pacific date of the game (not the ticket) |
| `ticker`, `side`, `rung` | str, str, num | Kalshi leg |
| `leg_kind` | str | `player_points`, `total`, `team_total`, `booster`, `spread`, `winner` |
| `phase` | str | `pre`, `live` |
| `mid`, `ask`, `bid`, `kalshi_age_s` | num | quote used; the probability in use is always `mid` |
| `lam_open`, `lam_now`, `steam`, `steam_class`, `sharp_age_s`, `kalshi_after_steam` | num / str / bool | G1 inputs |
| `xo` | num | expected PP chances (logged only) |
| `pp1`, `pp_unit` | num, str | skater PP exposure |
| `vac_pp`, `news_age_s`, `absentees` | num, num, [str] | G2 inputs |
| `pp_side`, `pp_left_s`, `last_event_age_s`, `ladder_total`, `tape_ok`, `need_n`, `pp_dp` | live state (null pre-game) | G3 inputs |
| `flags` | [str] | e.g. `BLOCK_G1_STEAM_STALE`, `LOG_S619_STEAM_UP`, `BLOCK_G2_LINEUP_REQUOTE`, `LINT_G2B_PP_UNIT`, `NOTRADE_G3_EVENT`, `NOTRADE_G3_TAPE`, `NOTRADE_G3_PP_NEAR` |
| `decision` | str | `PASS`, `BLOCK`, `LOG` (shadow; never sent to the placer) |
| `outcome`, `pp_driven`, `mech` | int / bool / str | filled at settlement for the post-mortem |

---

## 9. Promotion criteria

Nothing here is promoted. The criteria below are what each piece would need, all on real Kalshi quotes, chronological, after Dec 27 (forward), with one untouched holdout slate block kept back:

| Item | Criterion |
|---|---|
| G1 steam freshness (block) | It changes no probability, so it is a hygiene rule. Blaine's sign-off is still needed before wiring. Evidence to show: over 30+ NHL slates, blocked-then-requoted legs vs legs taken on a stale quote, Brier of the stale quote vs the re-quote at settlement. Adopt if the re-quote's Brier is lower with game-clustered t ≥ 3.0 |
| G1b / S619-1 (tail veto) | At least 150 NO Over 8.5/9.5 legs with real asks in `steam = up` games across 30+ slates. Hit minus mid ≤ −3 pp with forward game-clustered t ≤ −3.0, and a band-matched placebo veto (CLA-434 method) beaten in at least 95% of draws. Logged now as one tested version in the multiple-testing ledger |
| G2 lineup re-quote | Same standard as G1, plus a measured NHL lag: median minutes from lineup news to a ≥ 2c Kalshi move on teammates' legs. The block length is reset to the 90th percentile of that lag |
| Any PP probability shift (live or pre-game) | Already failed five times. Re-open only if an in-game NHL prop quote export exists and a PP-state model beats the mid on at least 150 first-observation legs across 30+ games (the `LIVE_LEG_STATUS.md` rule) with t ≥ 3.0 |
| Vacated-share boost | Walk-forward t ≥ 3.0 on at least 300 teammate legs across 40+ team-games with a scratched PP regular. Currently 63 legs, 11 games, −1.2 ± 4.0 without the worst game |

Multiple-testing ledger entry for this brief: about 50 looks (8 live cells and 1 adjustment, 7 persistence correlations, 10 steam correlations, 4 tail cells plus 6 half cells, 5 inheritance cells, 6 real-leg cells). Two exceed |z| 2.5: open prices expected whistle (expected and priced) and steam passes through (supports G1 only). S619-1 counts as one tested version.

---

## 10. Maya's red-team notes

1. **The live sample is tiny.** There are 20 PP snapshots in 12 games over five slates, so R2 cannot show Kalshi ignores PP state. The claim made is narrower and holds without the sample: the maximum possible gain is the adjustment size, which is under 1c on pre-game booster rungs and 1–2c on rungs needing 3–5 goals (R1 table). Late rungs needing 1–2 goals can move 3–8c; whether Kalshi prices them is unknown, and G3c freezes them. The negative Brier change is reported but not leaned on.
2. **Poisson for NHL totals.** NHL totals are slightly overdispersed and ESPN finals count shootout winners as a goal. The 10+ cell is off by 2.5 pp overall. S619-1 compares cells against the same proxy (a difference in differences), and the "close beats open" result does not depend on the proxy's level. S619-1 still needs real Kalshi asks.
3. **ESPN's DraftKings close may be contaminated.** It would favour the close, which is what G1 already assumes. It would not create the up/down tail asymmetry.
4. **Selection in absences.** "Absent from the roster" includes trades, call-downs and healthy scratches as well as injuries. Healthy scratches of PP regulars are rare, so the bias is small. Vacated cells are 42 team-games, and the real-leg dip is one game.
5. **Multiple testing.** About 50 looks; the expected number of |z| ≥ 2 false positives is about 2.5. S619-1 is at about z 2 and is treated as noise until it passes forward.
6. **Fee and price traps.** No EV claim is made. Gates block or re-quote and never raise a leg's probability, so there is no fee or proxy-price inflation to check. The 0.85 − 0.80 floating-point trap (CLA-245) applies to any quote-width check in the prototype; widths are rounded to cents first.
7. **Holdout.** No Dec 27+ result was opened. The ESPN folder holds three Dec 27 games and they were filtered by UTC start before any pass.

**Sora's cross-domain notes (EE² mirror and second order):**
- *Mirror.* The short-handed side: 29 SH goals in 267 games (about 0.11 per game) are the inverse of the PP lift, about 1/10 its size. No leg use.
- *Second-order book reaction.* Kalshi's in-game NHL total makers appear to quote from score and clock. The PP state is worth 1–2c or less on rungs needing 3+ goals, so makers have little reason to model it there, and we cannot profit from their not doing so. Late near-settlement rungs are the one place a PP-aware maker would differ, and we do not trade those. Sharp books already price expected whistle at the open (R4), so there is nothing for steam to correct.
- *Horizontal.* The same structure (whistle priced pre-game, non-persistent in-game, live state too small for tails) holds in NBA (CLA-611, CLA-612), NCAAB (CLA-527) and NFL/NCAAF (CLA-518). MLB has no PP analogue. The family stays closed in all six core sports.
- *Self-compounding.* The useful automation is the shadow logger (§8) for G1 and G2. It will measure the real NHL news lag and the steam-stale Brier gap without any Grok usage.

---

## 11. Reproduction

All under `research/claude_architect/reports/CLA-619_scripts/`:

| File | Rows | Content |
|---|---:|---|
| `esp619.jsonl` | 320 | ESPN NHL games: teams, finals, DraftKings total and moneyline open/close, penalties (period, elapsed s, minutes, type, team, wall clock, strength), goals (strength, wall clock). Filter `utc < 2026-12-27T08:00Z` |
| `kq_nhl.jsonl` | 5,511 | NHL rows of CLA-075 `kq_join.jsonl` (in-game Kalshi SPREAD and TOTAL rungs with state) |
| `live619.jsonl` | 1,559 | TOTAL rungs (regulation periods, 15 games) joined to leak-free PP state, goal and penalty ages, ESPN goal count |
| `n619.jsonl` | 14,215 | `elig340` skater-games plus `VA`, `nabs` and absentee names (absent PP regulars from the team's previous game) |
| `res_L1_live_pp_state.json` | — | §4.2 |
| `res_A3_within_game.json` | — | §4.3 |
| `res_S1_steam.json`, `res_S1b_tail_by_move.json`, `res_S1c_tail_halves.json`, `res_S2_steam_vs_whistle.json` | — | §4.4 |
| `res_N1_vacated_pp.json` | — | §4.5 (real-leg cells are printed by pass N2 in the README) |
| `cla619_pp_live_gate.py` | — | unexecuted prototype with `--selftest` |
| `README.md` | — | every jq program body, run order, traps |

---

## 12. Bottom line for Blaine

- Do not let penalty or power-play numbers move any NHL leg's probability, before or during the game. Five briefs now agree they are priced. During a game, a power play moves a deep-tail booster rung (one still needing 6+ goals) by under a cent.
- Do make sure every NHL total or booster leg is priced on a Kalshi quote taken after the latest sharp total move (G1), and re-quote after a power-play regular is scratched (G2). These are shadow rules for now. Wiring them needs your yes.
- One lead to watch: NO Over 8.5 boosters in games where the sharp total rose since the morning. Logged only.
