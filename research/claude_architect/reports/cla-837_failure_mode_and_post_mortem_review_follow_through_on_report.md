# CLA-837: Failure-mode and post-mortem review of CLA-795 (in-play failure modes, early-window veto), pass 3: score state

Claude Architect, Worker 4 (The Architect/Professor; Maya's red-team lens on the CLA-795 leftovers). Dec 30, 2026, about 12:58–1:40 AM PT. Research, spec and prototype only.

**What I did and did not touch**
- I placed no bets, sent no RFQs, and touched no production code or daemon.
- I opened no SQLite database, `-wal`/`-shm` file or parquet.
- Outcomes come only from slates up to Dec 26. `research/live_game/forward/dec27_2026-12-27/` was not read, and every output has 0 rows dated Dec 27 or later, so the holdout stays sealed.
- Scope is the six core sports. The new data is NBA (market grid plus placed legs). NCAAB is excluded, and so are `cbb` tickets in the ticket passes.

**Tools.** `python3` needed approval in this runner, so every number here comes from inline `jq`. The Python stage in `CLA-837_scripts/` is an unexecuted port.

## Executive summary

CLA-795 left two open hypotheses: H-795-1 (early lead × early window) and H-795-2 (same-game early-leg cap). It also called the E9 early-window loss a game shock that could not be forecast. This pass joins the 111-game in-game Kalshi NBA grid to ESPN play-by-play score state as of each grid time. The join reproduces every settlement: 86,755 of 86,755 non-tied rows.

1. **H-795-1 is rejected.** On the 99 games outside E9, contracts betting that a 10+ point lead in the first 20 minutes holds ran **+0.13 pp vs the ask (SE 4.65; 230 contracts, 27 games)**. The preregistered failure line was ≤ −3 pp at t ≤ −3 on ≥ 40 games.
   - The mirror side (betting on a comeback) ran −5.06 pp (SE 5.40). If anything, early leads hold slightly more often than priced, not less.
2. **The placed early-window losses were not bought after big leads.** 54 of the 98 placed NBA 0–20 minute legs were bought with the leg's team within 4 points. That cell ran −8.26 pp (4 games); only 7 legs came after a 10+ point lead. The E9 loss is therefore neither a stale-quote effect (CLA-795) nor a lead-reversal effect (this pass). It remains a game shock that is visible only after the fact.
3. **H-795-2 is rejected.** Same-game pairs of early-window legs both missed 106 times against 109.4 expected (lift **0.97**), once the window's overall miss rate is allowed for.
   - That miss rate is real: 35 misses against 19.6 expected, s = 1.79.
   - The early-window problem is the level of misses, not extra clustering, so a same-game cap would not have helped.
   - Same-game *pregame* pairs did cluster: lift 1.27 across 155 games, consistent with CLA-282 and CLA-782.
4. **Ticket counterfactual.** Dropping every in-play leg would have turned 12 of the 50 lost in-play tickets into wins. Under ask calibration, 13.6 such rescues were expected. Dropping only the 0–20 minute legs rescues 1 ticket (0.53 expected).
   - So this fix raises the ticket hit rate only by shortening tickets and cutting their multiplier. It adds no accuracy.
   - Tickets whose pregame legs all hit won on their in-play legs at the fair rate: 1 win against 0.91 expected.
5. **A new lead from this pass: the score-state fair-value gap.**
   - Model: a walk-forward Brownian score-path model (σ 13–15 points for spreads, 16 for totals, both fitted on earlier dates only).
   - Alone it scores worse than the ask (ΔBrier +0.00043, SE 0.00060). Blended 50/50 with the mid it beats the mid slightly at 60+ minutes (−0.00060, SE 0.00043).
   - **As a veto it sorts losers.** With the threshold learned walk-forward (8–15 pp), contracts where the model sits that far below the mid hit **0.717 against an ask of 0.888: −17.1 pp (SE 7.25, t −2.36), 113 contracts, 36 games**. Kept contracts: +0.34 pp (SE 0.90). The result holds outside E9 (−17.1, 31 games) and in both date halves (−12.0 and −13.8 at the fixed 10 pp cut).
   - The gap buckets are monotone in both directions: −13.1, +0.3, +0.5, +1.5, +3.4 pp from most negative to most positive.
   - It works in the **60+ minute** window (−22.3 pp blocked, 32 games), not the early window, where it blocks only 8 contracts.
   - **The width check (§5.5) shrinks it.** A quarter of the model-low tail is wide quotes (width > 2c). On top of CLA-781's 5c width block, the walk-forward veto runs **−10.5 pp (SE 6.33, t −1.65, 35 games)**.
   - What survives is mostly an interaction: wide quotes are harmless when the model agrees (+0.15 pp, 1,153 contracts) and very bad when it sits 10+ pp below the mid (−30.6 pp, 42 contracts, 29 games, t −3.0). That cell was found after looking at width, so it is a lead, not evidence.
6. **Verdicts**
   - **REJECT** H-795-1 and H-795-2. **REJECT** dropping in-play legs as an accuracy fix.
   - **KEEP** F1, the fail-closed start check, as a correctness rule; it is unchanged.
   - **KEEP** F2 withdrawn.
   - **NEW (shadow only):** `cla837.score_state_gap.v1`, a model-gap veto and booster flag for explicitly requested in-play NBA game lines. It is mainly useful as a way to decide which wide quotes to block.

The largest preregistered |t| is 2.36. The post-hoc wide-and-gap cell reaches 3.0. Across a family of about 260 looks, Holm needs about 3.8. **No promotion.** Paper first, and nothing goes live without Blaine's yes.

---

## 1. What this pass adds over CLA-795

| CLA-795 open item | CLA-837 |
|---|---|
| H-795-1 "needs a grid joined to tape score state" (§3.3, §6) | Done: as-of score at every grid time for 108 of the 111 games, validated on all 86,755 settled non-tied rows (§2) |
| H-795-2 "same-game early cap", shadow | Tested on placed ticket-legs with a marginal-adjusted pair lift (§4.2) |
| "Placed early legs are bets that the early script persists" | Tested with the score at fill (§3) |
| "Ticket factor 0.571" (predicted, from trained residuals) | Realised two-sided ticket counterfactual: rescued losers against forfeited winners, observed vs expected (§4.1) |
| In-play probability arms fail | New arm: a score-state model independent of the quote. It fails as a price but works as a disagreement veto (§5) |

**Data, all read-only**

| Source | Rows | Use |
|---|---|---|
| `CLA-795_scripts/grid795.jsonl` | 92,701 | Kalshi NBA in-game spread and total rungs, Dec 11–26, 5-minute grid from scheduled tip, as-of 1-minute candle asks, YES and NO paired for the mid |
| `data/raw/nba_v2/summary/4019*.json` and `data/raw/grading/espn_nba_4019*.json` | 469 games (108 of the 111 grid games) | Score timeline from play `wallclock`; DraftKings `pickcenter` spread and total; final score |
| `CLA-704_scripts/u704.jsonl` | 465 NBA in-play placed legs (405 joinable, 31 games) | Score at fill |
| `CLA-671_scripts/panel671.jsonl` | 51 non-cbb tickets with in-play legs (2,476 ticket-legs) | Ticket counterfactuals, same-game pair lift |

**Conventions**
- Residual = hit − ask in pp, with SE clustered by game.
- Windows are wall-clock minutes from the grid's scheduled tip: 0–20, 20–60 and 60+.
- Market universe: ask in [0.85, 0.99). For state work, the first observation is taken per ticker, side, window and margin bucket, so a contract re-enters when the game state changes. CLA-795's first-observation-per-window rule puts about 70% of early rows at 0–0.
- E9 = the nine games holding placed 0–20 minute legs (CLA-795 §3.2). They are held out of every "non-E9" cell because they generated the hypothesis.

**Join validation**
- Every spread row (42,560) and total row (44,195) with a non-tied score settles exactly as the final score implies, so team mapping, strike parsing and side are right.
- One game (401910178) lacks wallclock on its last three scoring plays, which affects only its final minutes.
- Three grid games (401910169–171, 2,495 rows) have no play file and are dropped.

---

## 2. H-795-1: does an early lead make the early window dangerous? (market, 99 non-E9 games)

`persist` = the contract wins if the current leader keeps or extends the lead: YES on the leading team's spread, or NO on the trailing team's spread. `revert` is the mirror.

### 2.1 Spreads, by window × |margin| × direction (hit − ask, pp; SE)

| Window | \|margin\| | Persist: n (games), res (SE) | Revert: n (games), res (SE) |
|---|---|---|---|
| **0–20** | 0–4 | 179 (55), +2.58 (2.66) | 135 (38), −11.36 (7.69) |
| **0–20** | 5–9 | 456 (60), −0.22 (2.70) | 336 (60), −3.66 (3.95) |
| **0–20** | **10+** | **230 (27), +0.13 (4.65)** | 109 (27), −5.06 (5.40) |
| 20–60 | 5–9 | 729 (82), +0.09 (1.84) | 533 (82), −1.88 (2.76) |
| 20–60 | 10+ | 679 (62), +0.66 (2.58) | 294 (62), −4.17 (4.01) |
| 60+ | 5–9 | 849 (76), +2.08 (1.56) | 570 (76), +3.99 (1.16) |
| 60+ | 10+ | 1,163 (83), +0.62 (1.94) | 510 (84), −0.64 (2.46) |

All spreads, 0–20 minutes: −0.96 pp (SE 1.61, n 2,556). The tied state (0–4 points, no direction): +0.43 (SE 1.45, n 1,111).

### 2.2 Totals, pace direction

Here `persist` means betting that the current scoring pace continues against the pregame total. Only rows with at least 3 minutes elapsed are used.

| Window | \|margin\| | Persist | Revert |
|---|---|---|---|
| 0–20 | 5–9 | 398 (54), −0.31 (3.13) | 217 (47), +2.85 (3.19) |
| 0–20 | 10+ | 193 (25), −0.50 (4.92) | 104 (21), +4.72 (2.78) |
| 20–60, all margins | | ≈ +0.5 to +2.1 | ≈ −0.8 to +4.4 |

### 2.3 Verdict on H-795-1

- **Preregistered test** (CLA-795 §6): early-window contracts bought with |margin| ≥ 10 must run ≤ −3 pp vs the mid at t ≤ −3 on ≥ 40 games.
  - Observed persist side: +0.66 pp vs the mid (SE 4.65), 27 games. **Fails on sign, size and sample.**
  - The revert side (−5.06, t −0.94) points the other way: early leads hold *more* than priced. It is far from significant.
- **The E9 games show what the grid did on bad days.** Their 0–20 minute spreads ran −10.4 pp (259 contracts, 9 games) overall. Within that:
  - persist after a 10+ lead: −28.5 (4 games);
  - persist after a 5–9 lead: −14.9;
  - persist in a tied game: +8.7.
  - In those nine games the early leaders did collapse, but the same mechanism is absent from the other 99 games. That is the signature of an after-the-fact game shock, not a rule.

---

## 3. Placed NBA in-play legs: what was the score when we bought? (`pl.jsonl`)

`lt` = margin from the leg team's view at fill. The team is the first three letters of the outcome segment, and team-less totals are `nt`. Fill time = grid tip + minutes in play.

| Window | Trail 10+ | Trail 5–9 | Within 4 | Lead 5–9 | Lead 10+ | Totals (no team) | All |
|---|---|---|---|---|---|---|---|
| **0–20** n (g), res | 9 (3), −6.4 | 7 (2), −5.7 | **54 (4), −8.26 (2.55)** | 10 (2), +0.6 | 7 (1), −9.9 | 11 (2), −13.1 | **98 (9), −7.66 (2.64)** |
| 20–60 | 7 (2), +11.3 | 25 (5), −21.9 | 4 (1), +3.8 | 34 (4), +0.1 | 14 (2), +3.4 | 10 (2), +2.1 | 94 (8), −4.06 |
| 60+ | 10 (4), +10.3 | 19 (5), +4.1 | 46 (6), +2.6 | 14 (5), +14.9 | 15 (4), −9.0 | 6 (2), −18 | 110 (15), +2.40 |

Within the 0–20 minute, within-4-points cell: NO legs −10.48 (33 legs, 4 games), YES −4.76 (21 legs).

**Reading**
- More than half of the bad early-window legs were bought in **close games**, almost all D23 waves. They were mostly player NO ceilings and PROT YES floors on players whose teams then lost control of the game.
- "Bought after a big lead" covers only 7 of 98 legs, so H-795-1 could not have explained our losses even if it had held on the market.
- No feature known at fill time (minutes in play, score state, or CLA-795's pre-move) separates these legs from the calibrated 99-game market.

---

## 4. Two-sided ticket counterfactuals (`panel671`, 51 lost-or-won tickets with in-play legs, non-cbb)

These tickets are large: about 48 legs each, of which 18 are in play and 4.6 in the first 20 minutes. They won 1 time against 1.25 fair wins at the ask.

### 4.1 Rescued losers against forfeited winners

| Fix applied after the fact | Losers rescued (obs) | Expected at ask calibration | Winners touched | Reading |
|---|---|---|---|---|
| Drop all 0–20 min legs | **1** of 50 | 0.53 | 0 of 1 | 17 of the 18 early tickets also missed other legs |
| Drop all in-play legs | **12** of 50 | **13.59** | 1 of 1 (multiplier forfeited) | Rescues are what shorter tickets buy at fair prices, no more |
| Cap same-game early legs at 1 (keep the highest ask) | 1 of 18 eligible | — | 0 | Same as the first row |

- Of the 13 tickets whose pregame legs all hit (14.84 expected), the in-play legs then won 1 (0.91 expected). At ticket level, in-play legs were **not** worse than their asks on tickets that were still alive.
- The leg-level early excess (35 misses against 19.6 expected) sits on tickets that had already lost to pregame legs, mostly the Dec 21 and Dec 23 waves.
- **What would have raised ticket hit rates:** fewer legs. That is a multiplier choice for Blaine, not an accuracy fix. Under the standing order, *true leg probability first*, the honest statement is that no in-play rule tested here raises leg accuracy.

### 4.2 H-795-2: same-game early pair clustering

Unique legs per game and window; pairs within a game. "Scaled" expectation = Σ(1 − aᵢ)(1 − aⱼ) × s², where s = realised/expected misses in that window.

| Window | Legs | Games | Misses (exp) | s | Both-miss pairs | Expected (scaled) | **Lift** | Lift without top game |
|---|---|---|---|---|---|---|---|---|
| **0–20** | 163 | 12 | 35 (19.6) | 1.79 | 106 | 109.4 | **0.97** | 0.68 |
| 20–60 | 171 | 12 | 24 (18.7) | 1.28 | 41 | 50.8 | 0.81 | 0.72 |
| 60+ | 196 | 32 | 27 (28.8) | 0.94 | 24 | 27.7 | 0.87 | 1.12 |
| Pregame | 3,516 | 155 | 445 (428.9) | 1.04 | 1,226 | 966.7 | **1.27** | 1.07 |

Against raw asks, the early-window lift is 3.09. All of that excess is the 1.79× miss level, none of it extra pairing. **H-795-2 is rejected.** The pregame lift of 1.27 (1.07 without the top game) restates the known same-game stacking cost (CLA-282: −3.8 pp; CLA-782: NHL stack 1.50). Existing entity and game caps already cover it.

---

## 5. New: a score-state fair-value model as an independent pre-bet check

### 5.1 Model (exact definitions)

- r = (2880 − elapsed regulation seconds)/2880, with rows where r < 0.02 skipped (overtime or final seconds).
- **Spread**, YES event "team T wins by more than k":
  - μ_T = −(home DraftKings spread) × (+1 if T is home, −1 if away);
  - p = Φ((lead_T + μ_T·r − k)/(σ·√r)).
- **Total**, YES event "total > k": p = Φ((points + OU·r − k)/(τ·√r)).
- NO side = 1 − p, clipped to [0.005, 0.995].
- σ ∈ {9,…,19} and τ ∈ {12,…,26} are chosen to minimise Brier on all earlier dates, separately by market.
  - Walk-forward result: σ = 13–15 and τ = 16 (22 on the first test date).
  - These match the full-game residual SDs of the 469 games: 14.1 against the spread and 17.7 against the total. The spread sign was checked: mean(home margin + home spread) = −0.40.

### 5.2 Probability arms (test dates Dec 13–26; 20,103 contracts, 99 games)

| Arm | Brier | Δ vs ask (SE) | Δ vs mid (SE) |
|---|---|---|---|
| Ask | 0.06849 | — | |
| Mid | 0.06841 | −0.000078 (0.000183) | — |
| Model | 0.06891 | +0.000426 (0.000598) | +0.000504 (0.000595) |
| 50/50 model + mid | 0.06819 | | −0.000217 (0.000298) |
| 50/50 blend at 60+ min | 0.06101 vs mid 0.06161 | | **−0.000601 (0.000430)**, t −1.4 |
| 50/50 blend at 0–20 min, non-E9 | 0.06925 vs mid 0.06936 | | −0.000105 (0.000322) |

As a price, the model loses to the market everywhere. The market already prices score state.

### 5.3 As a disagreement flag: gap = p_model − mid (two-sided)

| Gap bucket | All windows: n (g), hit vs ask, res (SE) | 90c+ asks: n, res (SE) | 0–20 min, non-E9: n, res |
|---|---|---|---|
| < −10 pp | **164 (47), 0.756 vs 0.887, −13.06 (5.62)** | 58, −12.21 (6.37) | 12, +4.8 |
| −10 to −4 | 1,254 (97), +0.26 (2.14) | 599, −0.03 | 276, −1.57 |
| ±4 | 14,360 (99), +0.48 (0.91) | 10,713, +0.20 | 3,956, +0.72 |
| +4 to +10 | 3,923 (99), +1.54 (1.09) | **1,790, +2.17 (0.97)** | 338, −0.18 |
| > +10 | 402 (86), +3.41 (3.74) | 22, +3.68 | 10, +14.1 |

**Slope** of (y − mid) on the gap, game-clustered:

| Cut | Slope b | SE | t |
|---|---|---|---|
| All | 0.291 | 0.187 | 1.56 |
| Non-E9 | 0.228 | 0.197 | 1.16 |
| 60+ min | 0.337 | 0.166 | 2.03 |
| Dec 11–18 | 0.014 | 0.258 | 0.05 |
| Dec 19–26 | 0.565 | 0.263 | 2.15 |

The slope is unstable across halves. The tail cut below is the more stable result.

**The model-low tail (< −10 pp)**

| Cut | n (games) | res (SE) |
|---|---|---|
| 0–20 min | 13 (11) | −2.2 (10.7) |
| 20–60 min | 42 (19) | −6.3 (8.3) |
| **60+ min** | **109 (41)** | **−17.0 (6.6)** |
| Spread NO (tail-spread booster form) | 66 (30) | −18.9 (10.2) |
| Total YES floors | 83 (29) | −7.9 (5.0) |
| Non-E9 | 152 (42) | −12.9 (5.8) |
| Dec 11–18 | 63 (20) | −12.0 (7.7) |
| Dec 19–26 | 101 (27) | −13.8 (7.9) |

### 5.4 Walk-forward veto (threshold learned on earlier dates only)

The X chosen by test date runs 0.08 (Dec 15–16), 0.10 (Dec 17–23) and 0.15 (Dec 25–26).

| Set | n (games) | Hit | Ask | Hit − ask (SE) |
|---|---|---|---|---|
| **Blocked** | 113 (36) | 0.717 | 0.888 | **−17.13 (7.25)**, t −2.36 |
| Kept | 16,507 (82) | 0.922 | 0.918 | +0.34 (0.90) |
| Blocked, 60+ min | 76 (32) | 0.671 | 0.894 | −22.3 (8.46) |
| Blocked, non-E9 | 102 (31) | 0.716 | 0.887 | −17.11 (7.64) |
| Blocked, 0–20 min | 8 (5) | 0.875 | 0.875 | 0.0 |

**Maya's audit**
- **Leakage.** σ, τ and X are fitted on earlier dates. The score is as-of the grid time, from play wallclock ≤ ts. The pregame line is DraftKings `pickcenter`, which may be the ESPN close; that is known before tip.
- **Sample.** 36 games. t −2.36 is below 3.0 and far below the Holm bar of about 3.8.
- **Selection.** I chose the bucket edges (±4, ±10) before the first gap table and never moved them. The veto grid is fixed.
- **Proxy-price trap.** The ask is the as-of candle, not our fill. RFQ markup (CLA-671) sits on top.
- **Mechanism.** Late in a game, when the market still prices "no blowout cover" or "the Over floor" at about 0.89 while the score path says about 0.70, the score path was right. This looks like quote stickiness on deep rungs late in games. The overlap with CLA-795's wide-quote warning (−4.00 pp at 60+ minutes for width > 2c) is measured in §5.5.

### 5.5 Overlap with the width block

The features were rebuilt with the quote width kept (`mf2.jsonl`, `mpred2.json`, `p8_width_overlap.json`). The predictions are identical to the first run (Σ p_model = 18,617.65 in both). Width = YES ask + NO ask − 1 at the grid time.

| Cell | n (games) | Hit | Ask | Hit − ask (SE) |
|---|---|---|---|---|
| Gap < −10, width ≤ 2c | 122 (33) | | | −7.01 (5.06) |
| Gap < −10, width > 2c | 42 (29) | 0.595 | 0.902 | **−30.64 (10.13)** |
| Gap < −10, width ≤ 5c (left after the CLA-781 block) | 146 (42) | | | −7.47 (4.98) |
| Gap < −10, width > 5c | 18 (13) | | | −58.4 (13.6) |
| Width > 2c, gap ≥ −4 (model agrees) | 1,153 (96) | 0.911 | 0.909 | +0.15 (1.43) |
| Width > 2c, gap −10 to −4 | 95 (36) | | | −1.19 (3.59) |
| All width > 2c | 1,290 (98) | | | −0.95 (1.43) |
| All width ≤ 2c | 18,813 (99) | | | +0.73 (0.81) |
| **Walk-forward veto, width ≤ 5c only** (X = 0.08–0.10) | blocked 116 (35) | 0.776 | 0.881 | **−10.47 (6.33)**, t −1.65 |
| Same, kept | 16,293 (82) | 0.922 | 0.918 | +0.38 (0.90) |
| Gap < −10, width ≤ 2c, 60+ min | 70 (24) | | | −9.03 (5.85) |
| Gap < −10, width ≤ 2c, non-E9 | 115 (29) | | | −6.45 (5.10) |

**Reading**
- **The CLA-781 5c width block already removes the worst of V837's blocked set** (18 contracts at −58 pp). What V837 adds on top is −10.5 pp at t −1.65: a weak lead.
- **The mirror matters more.** On in-play NBA game lines, the in-game width block (CLA-795 §5.4: block when width > 5c on explicit live requests) costs nothing when the model agrees with the quote: wide quotes with gap ≥ −4 ran +0.15 pp. The width signal is concentrated in the 42 wide quotes the score path disagrees with.
- **A gap-conditioned width block** (block only when width > 2c *and* gap < −0.10) would have removed 42 contracts at −30.6 pp and kept 1,248 wide contracts that ran about at the ask.
  - This is a sharper in-play rule than a flat width cut.
  - It was found after looking (t −3.0 in sample), so it goes into shadow with a preregistered forward test (§7), not into a rule.
  - It does not change CLA-781's pregame width block, which was measured on pregame props.

---

## 6. Prototype: `cla837.score_state_gap.v1` (shadow only)

### 6.1 Where it runs

- **Shadow, beside the CLA-745/795 tagger**, on every NBA in-game spread or total quote at 85–99c.
- On explicit in-play requests from Blaine, it can later serve as a pre-bet audit line. It never applies to pregame tickets: F1 still requires them to be pregame.
- NFL and NHL ports need their own path SDs and play clocks. They are not built.

### 6.2 Pseudocode

The Python port in `CLA-837_scripts/cla837_score_state_gap.py` has **not been executed**.

```python
def score_state_gap(quote, game, score_asof, fits):
    # quote: ticker, side, ask, mid (YES/NO paired), ts; game: home code, DK spread (home), DK total
    # score_asof: last ESPN score change with wallclock <= quote.ts; fits: sigma, tau, veto_x from earlier dates only
    r = (2880 - score_asof.elapsed_reg_sec) / 2880
    if r < 0.02: return SKIP
    if quote.mkt == "SPREAD":
        team, k = parse_spread_ticker(quote.ticker)              # strike = number - 0.5
        sgn = +1 if team == game.home else -1
        num = sgn * (score_asof.home - score_asof.away) + (-game.spread_home * sgn) * r - k
        p = Phi(num / (fits.sigma * sqrt(r)))
    else:
        num = (score_asof.home + score_asof.away) + game.total * r - quote.strike
        p = Phi(num / (fits.tau * sqrt(r)))
    p = 1 - p if quote.side == "NO" else p
    gap = clip(p, .005, .995) - quote.mid
    return dict(p_model=p, gap=gap, flag_veto=gap < -fits.veto_x, flag_boost=gap > 0.04)
```

### 6.3 Shadow schema (nest under key `cla837` beside `cla745` and `cla795` in `research/live_sharp_gate/shadow/<slate>.jsonl`)

| Field | Type | Definition |
|---|---|---|
| `schema` | str | `cla837.score_state_gap.v1` |
| `ticker`, `side`, `ts` | str | Quote identity |
| `minutes_in_play`, `window` | int, str | Wall-clock minutes from tip; `ip_0_20`, `ip_20_60` or `ip_60p` |
| `abs_margin`, `r_left` | int, float | \|home − away\| as-of; share of regulation left |
| `sd_used` | int | σ (spread) or τ (total) from the walk-forward fit |
| `p_model`, `mid`, `ask`, `gap` | float | Model probability for the side; paired mid; ask; p_model − mid |
| `veto_x` | float | Walk-forward threshold (0.08–0.15 so far) |
| `flag_veto` | bool | gap < −veto_x |
| `flag_boost` | bool | gap > +0.04 (mirror: the market is too cheap) |
| `w_quote` | float | YES ask + NO ask − 1, for the width-overlap test |
| `status` | str | `SHADOW` or `SKIP_OT_OR_FINAL` |
| `outcome`, `res` | int, float | Filled at grading |

### 6.4 Post-mortem fields to add to the nightly game-shock decomposition (CLA-795 §5)

| Field | Definition |
|---|---|
| `lt_at_fill` | Margin from the leg team's view at fill (this pass's `pl.jsonl` rule) |
| `state_bucket` | `trail10`, `trail5`, `close`, `lead5`, `lead10` or `nt` |
| `pregame_all_hit` | True if every pregame leg on the ticket hit (ticket alive at tip) |
| `ip_only_loss` | Ticket lost only on in-play legs |
| `ip_only_loss_exp` | Π(pregame asks) × (1 − Π(in-play asks)) |

The nightly KPI is observed minus expected `ip_only_loss`. It separates "in-play legs cost us tickets" from "tickets were already dead".

---

## 7. Promotion criteria

| Item | Criterion | Status |
|---|---|---|
| F1 start check | As CLA-745 §9 and CLA-795 | Ready for review (correctness) |
| F2 minute veto | Unchanged from CLA-795: rejected | Rejected |
| H-795-1 lead × early window | — | **Rejected** (+0.13 pp, 27 games) |
| H-795-2 same-game early cap | — | **Rejected** (lift 0.97) |
| **V837 gap veto, on top of the 5c width block** | Pre-registered: fixed X = 0.10, all windows, NBA spreads and totals at 85–99c with width ≤ 5c, first observation per (ticker, side, window, margin bucket). On ≥ 60 **unseen** games (forward from the next unsealed slate, or the Dec 27+ holdout once Blaine opens it), blocked contracts must run ≤ −8 pp vs the ask at t ≤ −3.0. Kept contracts must not fall below −0.5 pp | Shadow. Current: −10.5 pp, t −1.65, 35 games (−17.1, t −2.36 without the width block) |
| **V837-W gap-conditioned width block** (in-play) | Pre-registered: block if width > 2c and gap < −0.10; keep wide quotes with gap ≥ −0.04. On ≥ 60 unseen games: blocked ≤ −10 pp at t ≤ −3, and kept wide quotes within ±2 pp of the ask | Shadow. Current, post hoc: −30.6 pp, t −3.0, 29 games; kept wide +0.15 |
| V837 boost flag (mirror) | gap > +0.04 at 90c+: ≥ +1.5 pp vs ask at t ≥ 3 on ≥ 60 unseen games | Shadow. Current: +2.17, t 2.2 |
| Blend arm (60+ min) | Beats the mid on forward Brier by > 2 SE on ≥ 60 unseen games | Not met (t −1.4) |

**Multiple testing.** This pass has 10 primary looks, including the two width-overlap tests, and about 75 descriptive cells (`CLA-837_scripts/multiple_testing_ledger.jsonl`). That takes the CLA-641/671/704/745/795/837 family to about 270 looks, and Holm needs |t| ≈ 3.8. The best preregistered |t| is 2.36. The post-hoc wide-and-gap cell is 3.0.

---

## 8. Lane impact

| Lane | Effect of this pass |
|---|---|
| **`*PROT` star floors** | No change. The early-window PROT loss (−15.0 pp in CLA-795) sits inside E9 close-game D23 legs and is not forecastable from score state. The standing rule holds: 96c+, and switch players rather than tighten the rung |
| **Right-tail breakouts** | Not testable: no 30–70c in-play YES legs were placed, and the grid has no props |
| **Tail-total and spread boosters** | **New veto lead.** Late-game spread NO at 85–99c (the tail-spread booster form) with a model gap < −10 pp ran −18.9 pp (66 contracts, 30 games). Total YES floors ran −7.9 (83, 29 games). Much of this is wide quotes (§5.5). Pregame boosters are unaffected and stay verified-start under F1 |
| **Dabble 16-leg** | Dabble records have no placement times, so not scorable. Fill to exactly 16 legs from verified-start pregame legs, with no NCAAB |
| **Combo multiplier efficiency** | Dropping in-play legs rescues tickets exactly as fair prices predict (12 against 13.6). Same-game early stacks carry no extra pair risk (0.97). Keep the existing pregame same-game caps (pregame lift 1.27) |
| **Pre-bet and post-mortem auditing** | Add `lt_at_fill`, `state_bucket` and the `ip_only_loss` observed-vs-expected KPI (§6.4), and the V837 shadow line for in-play requests |

---

## 9. Limitations

- **NBA only.** NFL and NHL in-play placed legs still have no market or score control, so the NFL 0–20 minute cell from CLA-745 (32 legs, 2 games) remains untested.
- **The grid has 5-minute resolution, and scheduled tip anchors the windows.** ESPN wallclock is about seconds behind real time. A late tip shifts `m` but not the score join, which uses absolute time.
- **The pregame line is the ESPN `pickcenter` DraftKings line**, which may be the close. It is known before tip, so there is no leak in play, but it was not audited against a book.
- **The overtime and final 58 seconds are skipped.** The model has no possession or foul-game term, so it understates late variance in close games. The −10 pp tail is mostly blowout states, where that matters less.
- **Placed-leg team parsing uses the first three letters of the outcome code.** This is correct for Kalshi's three-letter codes, and every leg mapped (0 nulls).
- **The ticket pass uses graded ticket-legs only.** All 51 tickets had a known outcome. The same tickets overlap CLA-641 to CLA-795.
- **Width was overwritten in `mf.jsonl` and `mpred.json`.** It was restored in `mf2.jsonl` and `mpred2.json`, whose predictions are identical, and the overlap is measured in §5.5.
- **The Python port is unexecuted.**

## 10. Reproduction

All programs, check values and file descriptions are in `research/claude_architect/reports/CLA-837_scripts/README.md`. Paste each jq body inline from the repo root.

Related briefs:
- CLA-795, CLA-745, CLA-704, CLA-671, CLA-641 (parents);
- CLA-781 (width block);
- CLA-282 and CLA-782 (same-game stacking);
- CLA-296 and CLA-736 (`*PROT` under 96c);
- CLA-298 (tail-total NO lead);
- CLA-075 and CLA-124 (live tape and cushions).
