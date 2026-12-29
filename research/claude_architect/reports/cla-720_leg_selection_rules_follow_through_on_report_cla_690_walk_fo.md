# CLA-720: Leg-selection rules from CLA-690 (X handles × live/sharp integration), pass 2

**Run:** 2026-12-28, Worker 8. **Type:** research and specification. Nothing here is live.

**What I did not do:** edit production code, place a bet, send or accept an RFQ, open any SQLite database or `-wal`/`-shm` file, touch a daemon, commit, or push.

**Holdout:** I read no result for any game on or after December 27, 2026. Tracker legs end on Dec 26 and the filter is applied again in the jq extract. Placed legs run Dec 1–21.

**Tooling:** `python3` needed approval in this worker, so every number below comes from inline jq. The Python rule prototype was written but **not executed** (§10).

**Evidence tags:** [M] measured here · [R] from a named earlier report · [P] proposed, not tested.

## Executive summary

1. **CLA-690's leg rules stand: X posts change nothing on a leg.** No boost, no hold gate. The X-news hold gate cannot hold any leg at the measured capture lags, and even a perfect proxy channel did not raise hit rate [R CLA-690]. This pass adds no new X data. The scan and listener are still paused, and Dec 27+ results stay sealed.
2. **The new test of S690-2 fails.** S690-2 is CLA-690's only surviving lead: YES floors at 85c+ quoted 3–6 hours after a 20+ minute teammate was ruled Out. I scored the same flag on **real placed legs**, which are the legs our builder actually picks. They hit **95.8% against an ask of 91.0 (+4.8 pp, SE 4.5, 24 legs, 9 games)**. The tracker sample showed **−11.2 pp** (t −2.88, 99 legs, 19 games), which I reproduce exactly. The two samples disagree: heterogeneity Q = 7.2, p ≈ 0.007. Only 6 of the 23 unique placed tickers are in the tracker's flagged set. [M]
3. **The tracker effect looks like a game-cluster artefact.** Two findings point that way:
   - **Adjacent age windows alternate in sign.** In minutes since the teammate Out: 0–60 min +2.0, 60–180 min **+6.8 (t +3.55)**, 180–360 min −11.2, 360–720 min +1.6, 720–1,440 min −5.8.
   - **Dose goes the wrong way.** When the Out player averaged 34+ minutes, flagged legs show +7.3 pp (3 legs). With 2+ teammates Out the cell is −3.9, against −17.1 with one Out. A usage mechanism would predict bigger losses when a bigger player sits.

   Mechanism splits are mixed. Legs whose mid drifted **down** after the news were the worst (−30.3 pp, 17 legs). The "books over-lift teammates" story predicts the drift-up legs would be worst. [M]
4. **The walk-forward veto would have switched on for 3 test dates.** On those dates its 53 vetoed legs hit 81.1% against a mid of 89.8 (−8.7 pp, t −1.63, 9 games), and the kept set rose 1.5 pp. This is in-sample-informed: the rule's window was chosen on the same tracker panel. It is far from t ≥ 3. [M]
5. **Ticket and Dabble impact.**
   - **Kalshi ladders.** In a hypergeometric random-ticket model on tracker pools, the veto raises all-hit probability by 6.6–7.9% relative at 100–1000x. That is about **+$0.20 of expected gross payout on a $2.50 ticket at 100x**. With the placed-leg hit rates the sign flips, to about −6 to −9%. So the net effect is indeterminate.
   - **Dabble 16.** Flagged legs almost never reach the top 16, whose lowest mid is 95.5–97.5c. The veto swaps 1 leg on 5 full slates and changes **0 hits**. [M]
6. **Independence check.** Within the same team, the cross-player residual correlation of YES floors is 0.093 when the team has a flagged 3–6 hour teammate Out (10 clusters, 87 pairs). It is 0.026 with no Out (108 clusters) and −0.004 with an Out at other ages (55 clusters). The flagged figure is thin and not significant, but it is the cheapest possible lever. Capping flagged teams at **1 YES floor** costs no price, because we simply switch players. I propose it as a shadow lint only. [M]/[P]

**Verdict:** No rule from the X-handle or teammate-Out-age family is promoted, and 0 of 54 new ledger rows are promoted. The live leg rules for Kalshi 100x–1000x and Dabble 16 stay as they are (§8). **S690-2 is downgraded from "shadow veto lead" to "shadow flag, replication failed"**, and promotion now requires replication on placed legs (§11). One new shadow lint is proposed: a team-Out cap of 1 YES floor per team.

---

## 1. What pass 2 adds

| Question | CLA-690 | CLA-720 (this pass) |
|---|---|---|
| X gate on legs | Rejected: proxy replay null, walk-forward selects no window | Carried as a rule: no X input to p, rank, rung or stake (§8 R2) |
| S690-2 on tracker legs | −11.2 pp, t −2.88, post-hoc, fails Holm | Reproduced exactly from a fresh jq join (check value §12) |
| S690-2 on **placed** legs | Not run | **+4.8 pp vs ask** (24 legs, 9 games). Replication fails (§2) |
| Dose and mechanism | Market split only | Price band, Out-player minutes, number of Outs, timing relative to first quote, mid drift, opponent mirror (§3) |
| Age-window robustness | 8 cells | 17-window scan plus a 6-cell age profile (§4) |
| Walk-forward | Offset only (Brier) | **Veto** walk-forward, with kept-set hit rate (§5) |
| Ticket impact | Gate swapped 2 Dabble legs | Hypergeometric 100/250/500/1000x all-hit model, plus a Dabble 16 replay with the veto (§6) |
| Independence | Not measured | Same-team cross-player correlation by Out status (§7) |
| Rules | Gate spec | Full leg-selection rule set with thresholds, caps, worked examples and a shadow schema (§8–§10) |

## 2. S690-2 on real placed legs [M]

**Source.** `CLA-690_scripts/placed690.json` holds 2,529 graded NBA legs placed Dec 1–21 in games that the ESPN event file covers. Each carries the relation and age of the most recent own or teammate (20+ minute) Out at placement.

**Method.** Residual = hit − **ask**, so the expected value is about −1 to −2 pp, which is the ask markup. Standard errors are clustered by game.

| Placed YES legs, ask ≥ 0.85 | n | Games | Hit | Ask | Residual (SE) | t |
|---|---:|---:|---:|---:|---|---:|
| All | 542 | 74 | 89.7 | 89.9 | −0.25 (1.7) | −0.15 |
| No Out in game | 394 | 60 | 88.1 | 89.8 | −1.7 (2.3) | −0.71 |
| Teammate Out 0–60 min | 27 | 6 | 96.3 | 90.6 | +5.7 | 2.71 |
| Teammate Out 60–180 min | 31 | 7 | 96.8 | 90.2 | +6.6 (3.8) | 1.75 |
| **Teammate Out 180–360 min (S690-2)** | **24** | **9** | **95.8** | **91.0** | **+4.8 (4.5)** | **+1.07** |
| S690-2, unique tickers | 23 | 9 | 95.7 | 91.2 | +4.5 (4.7) | 0.96 |
| S690-2, ask ≥ 0.90 | 17 | 7 | 94.1 | 92.1 | +2.1 | 0.34 |
| S690-2, rebounds only | 15 | 8 | 93.3 | 91.5 | +1.9 | 0.28 |
| Teammate Out 360+ min | 60 | 20 | 91.7 | 90.2 | +1.5 (5.3) | 0.28 |

**Tracker and placed results disagree.**

| Sample | Residual pp (SE) |
|---|---|
| Tracker (vs mid) | −11.2 (3.9) |
| Placed (vs ask) | +4.8 (4.5) |
| Inverse-variance pooled | −4.3 (2.95), t −1.47 |

The heterogeneity test gives Q = 7.2 (df 1, p ≈ 0.007). That Q is approximate, because the samples overlap: 7 of the 9 placed games are also tracker-flagged games. Even so, the legs differ. Only 6 of the 23 unique placed tickers appear in the tracker's flagged set, and the placed ages are measured at placement, not at the last tracker quote. Placed legs went 22 for 23 on unique tickers. The one miss is `KXNBAREB-26DEC16LALMIN-MINRGOBERT27-6`.

**Interpretation.** Whatever drove the tracker deficit did not reach the legs our builder chose. Those legs are the decision population for any live veto. A veto tuned on the tracker would have removed 23 legs that went 22 for 23.

## 3. Dose and mechanism splits of the tracker S690-2 set [M]

The base is the 99 flagged legs in 19 games, at last mid `m1`. Every cell here is a post-hoc sub-slice of a post-hoc lead.

| Split | Cell | n | Games | Residual pp (SE) | t |
|---|---|---:|---:|---|---:|
| Price band | 85–90c | 50 | 17 | −9.6 (5.5) | −1.74 |
| | 90–96c | 45 | 19 | −12.0 (6.0) | −2.01 |
| | 96c+ (*PROT 96c+ proxy) | 4 | 3 | −22.4 (18.8) | −1.19 |
| Out player's minutes (`b10`) | 20–28 | 56 | 10 | −9.6 (4.3) | −2.26 |
| | 28–34 | 40 | 9 | −14.8 (8.5) | −1.73 |
| | 34+ (star) | 3 | 1 | +7.3 | n/a |
| Teammates Out | 1 | 55 | 12 | −17.1 (4.0) | −4.26 |
| | 2+ | 44 | 7 | −3.9 (5.9) | −0.65 |
| Timing | Out before the first quote | 56 | 9 | −7.8 (5.4) | −1.44 |
| | Out between first and last quote | 43 | 11 | −15.6 (5.6) | −2.76 |
| Mid drift `m1 − m0` | Up > 0.5c | 43 | 12 | −13.2 (6.6) | −2.00 |
| | Flat | 39 | 12 | −0.7 (4.8) | −0.14 |
| | Down > 0.5c | 17 | 10 | −30.3 (10.3) | −2.94 |
| Mirror (EE² axis 3) | YES floors, **opponent** Out 180–360 min | 101 | 18 | −4.9 (3.5) | −1.40 |

**Maya's read.**

- **Dose fails.** A usage-redistribution mechanism needs a bigger effect when a bigger player sits and when more players sit. Neither happens: the 34+ minute cell is positive, and 2+ Outs is weaker than 1 Out.
- **Drift fails.** The "books lift teammates on a usage heuristic and the boost falls short" story predicts the drift-up legs are worst. The drift-down legs are worst (−30.3) and flat legs are calibrated (−0.7).
- **The opponent mirror is also negative,** at −4.9, though not significantly. A teammate-specific mechanism would leave it near zero. A slate-level or game-level shock fits better.
- **The one-Out cell (t −4.26)** is a third-level slice on 12 games. With a t(11) reference its two-sided p is about 0.0013. Across the 107 cells now ledgered in this family (CLA-690's 53 plus this pass's 54 rows), Holm needs p < 0.05/107 ≈ 0.00047. It fails.
- **The *PROT-relevant 96c+ band has 4 legs.** It cannot inform a *PROT rule either way.

## 4. Age profile and window scan [M]

**Age profile.** YES floors at 85c+, residual against the last mid, by age of the most recent teammate Out (20+ min player) at the quote:

| Age at quote (min) | n | Games | Residual pp (SE) | t |
|---|---:|---:|---|---:|
| No teammate Out in game | 925 | 78 | +2.1 (0.9) | +2.25 |
| 0–60 | 160 | 25 | +2.0 (3.2) | +0.62 |
| 60–180 | 56 | 16 | **+6.8 (1.9)** | **+3.55** |
| **180–360 (S690-2)** | 99 | 19 | **−11.2 (3.9)** | **−2.88** |
| 360–720 | 61 | 10 | +1.6 (3.5) | +0.47 |
| 720–1,440 | 59 | 15 | −5.8 (4.6) | −1.27 |
| 1,440+ | 214 | 26 | +2.1 (1.8) | +1.14 |

**Scan.** A 180-minute window slid in 30-minute steps (`tracker720_out.json` → `scan_180min`):

| Window start (min) | 0 | 60 | 90 | 120 | 150 | **180** | 210 | 240 | 300 | 360 |
|---|---|---|---|---|---|---|---|---|---|---|
| Residual pp | +3.2 | +1.7 | −1.9 | −9.2 | −8.6 | **−11.2** | −9.6 | −6.2 | −3.7 | +1.6 |
| t | 1.27 | 0.46 | −0.36 | −1.76 | −2.12 | **−2.88** | −2.42 | −1.68 | −0.78 | 0.47 |

S690-2's window is the **maximum of the scan**, which adds a further layer of selection. Next to it sits a cell of the opposite sign that is just as "significant" (60–180 min, t +3.55). If a reader took the 60–180 cell at face value it would be a **boost** lead, and the rules forbid boosting from news, so it is logged and not used.

**Baseline note.** No-news tracker YES floors at 85c+ beat their mid by +2.1 pp (t 2.25). That is a general under-statement of YES floors in this panel. On placed legs, the same no-news set sits at −1.7 against the ask, which is the expected markup.

## 5. Walk-forward veto [M]

**Rule.** Before each test date from Dec 10 on, compute S690-2's game-clustered t on earlier dates only. The veto is on for the test date if the earlier cell has n ≥ 30 and t ≤ −2.

| Test date | Earlier n | Earlier residual / t | Veto on? | Flagged that date: n (games), residual |
|---|---:|---|---|---|
| Dec 10–16 (5 dates) | 10–28 | −20.3 to −8.4 / ≥ −1.7 | No | 25 legs in total |
| Dec 17 | 35 | −10.7 / −1.48 | No | 11 (2), −25.0 |
| Dec 18 | 46 | −14.1 / −2.38 | **Yes** | 21 (3), +0.7 |
| Dec 21 | 67 | −9.5 / −2.02 | **Yes** | 24 (4), −23.2 |
| Dec 25 | 91 | −13.1 / −3.30 | **Yes** | 8 (2), +10.5 |

| Set (veto dates only) | n | Games | Hit | Mid | Residual | t |
|---|---:|---:|---:|---:|---|---:|
| Vetoed | 53 | 9 | 81.1 | 89.8 | −8.7 | −1.63 |
| Kept | 359 | 24 | 93.0 | 89.9 | +3.1 | +1.85 |
| Kept vs all, hit rate | | | 93.0 vs 91.5 | | +1.5 pp | |

The window [180, 360) was chosen by CLA-690 on the full Dec 3–26 panel, so this walk-forward is optimistic. Even so, the test-date effect is t −1.63 on 9 games, and the three switched-on dates go +0.7, −23.2 and +10.5. On placed legs the same three dates (Dec 18, 21; Dec 25 is outside the placed window) contribute 5 flagged legs, all hits.

## 6. Ticket impact: Kalshi ladders and Dabble 16 [M]

### 6.1 Hypergeometric random-ticket model (tracker pool)

**Pool.** Each date's clean, covered NBA legs at 85c+, both sides: 5,103 legs over 15 dates, of which 99 are flagged (1.9%).

**Rung size.** A rung with multiplier X uses k = ⌈ln X / −ln m̄⌉ legs, where m̄ is the date's mean mid. With m̄ ≈ 0.905, that gives about 47, 56, 63 and 70 legs. Real tickets mix in higher-priced boosters and need fewer legs, so read the **relative** change, not the level.

**Model.** P(all hit) for a uniformly random k-subset is ∏ᵢ₌₀ᵏ⁻¹ (H − i)/(N − i), using the date's realized hits H out of N legs. I average it over dates.

| Rung | Mean k | P(all hit), base | P(all hit), veto | Relative | Δ expected gross on a $2.50 ticket |
|---|---:|---:|---:|---:|---:|
| 100x | 46.6 | 1.233% | 1.314% | +6.6% | +$0.20 |
| 250x | 56.1 | 0.493% | 0.526% | +6.6% | +$0.21 |
| 500x | 63.0 | 0.245% | 0.263% | +7.4% | +$0.23 |
| 1000x | 69.8 | 0.122% | 0.131% | +7.9% | +$0.24 |

This is an **upper bound**, because it scores the veto on the panel that discovered it.

**Placed-leg scenario.** Each flagged leg replaced by an unflagged placed leg multiplies P(win) by 0.897/0.958 = 0.936. At 1.9% prevalence a ticket holds 0.9–1.3 flagged legs, so the change is about −6% to −9% relative. **The sign of the ticket effect depends on which sample you believe**, so it is not a promotion case.

### 6.2 Dabble 16 replay

**Builder.** The top 16 by mid at 90c+, 1 per player, at most 2 per game. Flagged legs are removed and the slip is refilled from the same pool, so it stays at exactly 16.

| Full 16-leg slates | Lowest mid in slip | Flagged legs in pool | Flagged legs in base slip | Hits, base → veto |
|---|---|---:|---:|---|
| 5 (Dec 10, 12, 16, 18, 21) | 95.5–97.5c | 0–12 | 1 (Dec 16) | 78/80 → 78/80 |

Dabble's 16 legs sit above 95c, where the 85c+ flagged set barely reaches: 4 legs at 96c+ in the whole panel. **No Dabble rule change.**

## 7. Independence: same-team correlation by Out status [M]

**Method.** YES floors at 85c+, one leg per player (the highest mid), grouped by game and team, keeping groups with at least 2 players. I estimate ρ = Σ(S_g² − Σe²) / Σ((Σs)² − Σs²), where e = y − mid and s = √(mid·(1 − mid)).

| Team status | Clusters | Pairs | ρ | Clusters with ≥ 2 misses |
|---|---:|---:|---:|---|
| Teammate Out 180–360 min (flagged) | 10 | 87 | **0.093** | 3 of 10 |
| Teammate Out at another age | 55 | 520 | −0.004 | 3 of 55 |
| No teammate Out | 108 | 935 | 0.026 | 6 of 108 |
| All | 173 | 1,542 | 0.020 | 12 of 173 |

Same-team YES floors are close to independent overall [consistent with R CLA-348]. In the flagged set, 3 of 10 clusters had 2+ misses. At the flagged miss rate of about 21%, with about 4.6 legs per cluster, independence alone predicts about 25%. So the excess is small and the evidence is thin. The cap in §8 R6 costs nothing in price, because switching players keeps the same rung safety. That is the only reason it is proposed, and it is proposed as a **shadow lint**.

## 8. Leg-selection rules

**R1, R2, R3, R5, R7 and R8 restate rules already in force or already established.** R4 and R6 are this pass's shadow additions [P]. Nothing below changes live behaviour without Blaine's yes.

### R1. Inclusion: leg probability and price floor
- Leg probability `p_leg` = **clean last mid**. Clean means width ≤ 5c, bid ≥ 0.30 and ask ≤ 0.99 [R CLA-690 §4.1; R price-anchor index]. The ask is the cost, not the probability.
- Apply Blaine's requested probability floor to `p_leg`. Apply the placer's `--min-price` to the ask. Both must pass.
- **YES player props must be `*PROT` markets with `p_leg` ≥ 0.96** [R CLA-276, CLA-296: *PROT under 96c ran −6 pp]. Protected Picks stays on for every Kalshi parlay.
- **Core 6 sports only.** **No NCAAB legs on live tickets.** No soccer, tennis or UFC.

### R2. X-handle and news inputs
- X posts never change `p_leg`, rank, rung, count or $ stake [R CLA-661, CLA-690].
- **No X-news hold gate.** It cannot hold at lags ≥ 20 min, and its proxy replay was null.
- The v2 logger (CLA-690) may run in shadow only.

### R3. Injury timing
- Place pregame tickets **after** each game's latest injury and goalie check, then re-check at placement. CLA-690 found that 26 placed 90c+ legs with news **after** placement ran −11 pp. Only timing reaches those legs; a faster feed does not.
- Own-player GTD/Questionable: exclude. The tracker stops quoting such players anyway [R CLA-114].
- On NHL slates, finalize after the goalie and injury reports, around 2:30 PM PT (standing order).

### R4. S690-2 teammate-Out-age flag (shadow only)
- `s690_2 = side == yes and p_leg ≥ 0.85 and any captured 20+ min teammate Out with ESPN stamp age in [180, 360) min at evaluation`.
- **Log only. No veto, no haircut and no rank change.** The placed-leg replication failed (§2).

### R5. One leg per player; switch players, never rungs
- At most 1 YES floor per player per ticket.
- If a safer rung on a player is at its exposure cap, **switch to a different player** whose `p_leg` is at least the capped leg's `p_leg` − 1c. Never drop to a tighter rung on the same player [R CLA-306, CLA-305: safest rung +14.6 pp].

### R6. Team-Out independence cap (shadow lint) [P]
- **At most 1 YES player floor per team** when that team has a captured 20+ min teammate Out on the slate (any pregame age). Excess legs are switched to other teams under R5.
- Shadow lint only, until the criteria in §11 are met.

### R7. Game and slate exposure
- At most 2 legs per game on Dabble.
- On Kalshi, keep the existing entity and game caps and the wave allocator [R CLA-305, leg-rules index].
- For multiple waves, use a distinct `--label` and vary players. Check existing tickets so no exact leg id repeats [R CLA-293].

### R8. Boosters (tail-total and spread)
- Unchanged. Only vetted, independent extreme tail totals, such as NHL NO Over 9.5 filtered by goalies, xG and referees.
- No news gate applies, because there is no proxy: NOT_EVALUATED. Their 90c+ mids are calibrated (NCAAB total NO 93.4 vs 93.2, n 1,106) [R CLA-690 §9].
- Cross-game legs are independent [R CLA-087].

### Ladder-specific application

| Ticket | Anchors | Boosters | R4 | R6 | Notes |
|---|---|---|---|---|---|
| Kalshi 100x | Winning-side YES legs plus *PROT YES floors at 96c+ | 0–1 vetted tail total | Log | Lint | The fewest legs, so a single flagged leg weighs most here. Log it |
| Kalshi 250x | Same | 1–2 | Log | Lint | |
| Kalshi 500x | Same | 1–2 | Log | Lint | |
| Kalshi 1000x | Same | 2–3 | Log | Lint | Has the most legs, so R6 conflicts arise most often. Always switch players, never rungs |
| Dabble 16 | Top-16 by `p_leg`, exactly 16 | n/a | Log | Lint | Flagged legs rarely reach 95c+. Refill to exactly 16 from the vetted pool |

Booster counts follow CLA-305 and the booster index [R]. Stakes are in plain dollars and are set by Blaine; these rules never change stake.

## 9. Worked examples (pre-Dec 27 data only)

**Example A: Kalshi 250x candidate, R6 lint (Dec 16, LAL @ MIN).** The candidate pool holds three Minnesota YES rebound floors:

| Leg | Last mid | Teammate Out age |
|---|---|---|
| `MINTLYLES41-2` | 0.935 | 408 min |
| `MINRGOBERT27-6` | 0.93 | 292 min (S690-2 flag) |
| `MINLBALL1-2` | 0.92 | 408 min |

- R4 logs `s690_2 = true` on the Gobert leg only.
- R6 keeps the highest `p_leg` on Minnesota (Lyles, 0.935). Under R5 it switches the other two to non-MIN players at mid ≥ 0.92 and ≥ 0.91, chosen from other games.
- Realized: Gobert missed and the other two hit.

This one example happens to favour R6, but it is illustrative and not evidence. The measured case is §7.

**Example B: *PROT floor at 96c+ with the flag.** A YES floor at mid 0.965 carries a 4-hour-old teammate Out.
- R1 passes: it is a `*PROT` market at 96c+.
- R4 logs the flag.
- Nothing else changes. The 96c+ flagged cell has 4 legs, and no rule can be built on it.

**Example C: Dabble 16 (Dec 16).**
- The base top-16 has one flagged leg.
- The shadow-veto slip swaps it for the 17th-ranked unflagged leg from a different game (still at most 2 per game, 1 per player).
- Both slips go 16 of 16.
- The production slip is unchanged, and the shadow row records `swap_candidate`.

**Example D: placement timing.** A $2.50, 500x ticket built at 11:00 AM PT has a NBA game whose injury report is due later. Under R3, wait for that report or drop the game's legs. Do not build in an X-news hold. The stake stays at $2.50.

## 10. Prototype and shadow schema

`CLA-720_scripts/leg_rules_720.py` implements:
- `leg_shadow(leg)`: R4 flag plus NOT_EVALUATED routes for non-core sports, in-play legs and non-NBA legs.
- `ticket_shadow(legs, kind)`: lints for *PROT on YES props, NCAAB on live tickets, non-core sports, Dabble ≠ 16, the R6 team cap and same-player double rungs.
- `switch_player(...)`: R5 replacement.

It carries the look-ahead guards from CLA-690 D4/D5: an Out counts only if it was captured, and stamped, before the quote. It has a 10-assert self-test. **It was not executed in this session**, so run `python3 -I <abs path>/leg_rules_720.py` first. Nothing imports it.

**Shadow rows.** Path: `research/leg_rules_shadow/<slate_date>.jsonl` [P]. One row per candidate leg:

| Field | Type | Meaning |
|---|---|---|
| `slate_date`, `ticket_label`, `kind` | string | `kalshi_100` / `_250` / `_500` / `_1000` / `dabble16` |
| `ticker`, `sport`, `side`, `market`, `game_id`, `team`, `player_key` | string | Leg identity |
| `mid`, `ask`, `width`, `is_prot` | number / bool | Price state at evaluation |
| `route` | enum | `evaluated`, `out_of_scope`, `in_play`, `no_news_proxy` |
| `tm_out_ages_min` | array | Captured 20+ min teammate Out ages, from the ESPN stamp |
| `s690_2` | bool | R4 flag |
| `r6_team_cap_rank` | int | Rank of this leg within its flagged team (1 = kept) |
| `swap_candidate` | string or null | Ticker that R5 would substitute |
| `prod_decision` | `UNCHANGED` | Always |
| `evaluated_utc`, `quote_utc` | int | Clocks, for look-ahead audits |

**Post-mortem join.** After grading, append `y` and the residual against `mid` and against `ask`. The nightly report shows the flagged-leg residual on tracker and on placed legs **separately**, with game-clustered SEs.

## 11. Promotion criteria

**S690-2 veto.** CLA-690 §13 still applies, with these additions:

1. **Placed-leg replication.** On forward placed legs only: at least 60 flagged legs in at least 20 games, a residual against the ask ≤ −5 pp, and game-clustered t ≤ −2. **Today: +4.8 pp, 24 legs, 9 games. FAIL.**
2. **No tracker/placed heterogeneity.** Q p > 0.10 on the forward samples. **Today: p ≈ 0.007. FAIL.**
3. **Dose consistency.** The effect is no weaker for 28+ minute Outs than for 20–28 minute Outs, and the opponent mirror is not as large as the teammate effect.
4. **Window lock.** [180, 360) is frozen. No re-scan on forward data.
5. **Ticket test.** The hypergeometric relative lift is positive using **placed-leg** hit rates.
6. Holm across the full family in `multiple_testing_ledger.jsonl` (107 rows today), with a t(G − 1) reference. One untouched holdout. Blaine's sign-off.

**R6 team-Out cap (shadow lint to live).**

1. On forward slates, at least 60 flagged team clusters.
2. A cluster-bootstrap 95% CI for ρ(flagged) − ρ(no Out) that excludes 0.
3. A switch-player replay showing no loss of kept-leg mean `p_leg` greater than 0.3c.
4. Blaine's sign-off.

**Power.** At a true −5 pp with SE ≈ 4.5 × √(24/n), placed t = 2 needs n ≈ 100 flagged placed legs. At the observed ~1.2 per slate, that is about 80 NBA slates, roughly the rest of the regular season.

## 12. Limits

- **The two samples are not independent.** Placed and tracker share 7 of the 9 placed games. Placed ages are measured at placement, using the most recent Out only. Tracker ages are measured at the last quote, using any Out in the window. Q is approximate.
- **Placed legs repeat across tickets.** I report legs and unique tickers. Unique tickers give the same result (+4.5 pp).
- **The ladder model is stylized.** It uses random subsets of an 85c+ pool. Real tickets are built greedily, mix boosters and have fewer legs. Read only the relative change.
- **NBA only.** There is no news proxy on disk for NFL, NHL, NCAAF or MLB outside the protected databases. Those rows are NOT_EVALUATED, not PASS.
- **Python was not run.** All statistics are from jq, using game-clustered SEs with a G/(G−1) correction. Cells under 10 games are unreliable.
- **Check values** match CLA-690 exactly. 90c+ panel: 2,751 legs, 87 games, hit 93.42, mid 93.22, Brier 0.06127. S690-2: 99 legs, 19 games, −11.2, t −2.88.

## 13. Files

All under `research/claude_architect/reports/`:

| Path | What |
|---|---|
| `cla-720_leg_selection_rules_follow_through_on_report_cla_690_walk_fo.md` | This report |
| `CLA-720_scripts/README.md` | Inputs, outputs, check values, jq shape |
| `CLA-720_scripts/e720.jsonl` | NBA tracker legs × ESPN teammate and opponent Outs |
| `CLA-720_scripts/tracker720_out.json` | §3–§4 tables and the scan |
| `CLA-720_scripts/placed720_out.json` | §2 table |
| `CLA-720_scripts/wf720_out.json` | §5 walk-forward veto |
| `CLA-720_scripts/ladder720_out.json` | §6.1 per-date hypergeometric rungs |
| `CLA-720_scripts/dabble720_out.json` | §6.2 Dabble replay |
| `CLA-720_scripts/rho720_out.json` | §7 correlation |
| `CLA-720_scripts/multiple_testing_ledger.jsonl` | 54 rows, 0 promoted |
| `CLA-720_scripts/leg_rules_720.py` | Shadow rule prototype (not executed) |
