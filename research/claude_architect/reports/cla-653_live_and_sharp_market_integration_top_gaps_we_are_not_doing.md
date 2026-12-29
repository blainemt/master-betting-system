# CLA-653 — Live and sharp-market integration: "Top gaps we are NOT doing yet (prioritized)"

Claude Architect, Worker 6. Written 2026-12-28 (PT). Research, spec and prototype only.

**What I did not do.** I placed no orders and sent or accepted no RFQs. I opened no SQLite database, edited no production code, restarted nothing, and made no git commits.

**Holdout.** I read no graded result for any game on or after 2026-12-27. Every graded row ends on Dec 26 or earlier.

**Runner limits.** `python3` script runs are refused in this runner, so every number below comes from inline `jq` (saved in `CLA-653_scripts/README.md`). The Python in §8 and `CLA-653_scripts/cla653_gap_live_gate.py` is a port that **has never been executed**.

**Source topic.** The section of that name in `research/discovery/external_models_gap_audit_2026-12-23.md` lists thirteen ideas from public models and picks sites:

- DARKO per-stat half-lives
- MoneyPuck starting-goalie probability and talent-adjusted xG
- Dimers team-total anchoring
- Unabated median-to-mean inversion and move-recency book weighting
- the maker "optimism tax"
- no-news line moves
- five picks-site display features

CLA-189 already ran the walk-forward on that list and promoted nothing. Follow-up briefs on it were CLA-279, 377, 468 and 560. This brief asks the remaining question: **how each gap combines with sportsbook steam (the Odds API 5-minute feed), injury news and in-game state before placement.**

---

## 0. Bottom line

**Nothing is promotable. There are two new shadow leads, one infrastructure gap that blocks every sharp-book gate, and one negative result that removes a planned gate's accuracy rationale.**

1. **Gap 8 (no-news moves) splits Kalshi steam in two (shadow leads S653-1 and S653-2).** The panel is NBA legs screened at 85c+ on a clean book, in games where the ESPN injury feed was actually logged: 4,016 legs, 87 games, Dec 3–21.
   - Of these, 160 legs saw their mid fall by 2c or more with **no** 20+-minute player ruled Out in the game. They hit **82.5%** against a placement mid of 86.8 (**−4.3 pp**, SE 3.0) and a screening ask of 91.3 (−8.8 pp).
   - 114 legs fell after a **same-team** Out event. They hit **90.4%** against a placement mid of 86.2 (**+4.1 pp**, SE 3.2).
   - The two cells differ by −7.1 pp. That is z ≈ −1.7, with the same sign in both halves.
   - Unexplained moves under-react (they keep going); news-explained moves over-react.
   - The walk-forward offset is thin. On no-news AGAINST legs, Brier was 0.15179 against 0.15260 for the mid, better on 5 of 8 dates, on only 95 test legs. On news AGAINST legs the offset was worse (0.12208 against 0.11956).
   - Use: a **replace-preference flag** in shadow, never a price.
2. **Fresh news at the placement quote shows no accuracy loss.** Legs whose last quote came 0–20 minutes after an Out event in their game hit **+1.8 pp** over their mid (244 legs, 13 games, SE 2.4). For same-team events the figure is +0.6 (102 legs, SE 4.4).
   - The CLA-645 news hold (R6, "hold 20 minutes") stays as a cheap process rule. It has **no measured accuracy benefit** on this panel. Do not count it as edge.
3. **The NHL goalie-confirmation window does not move player-points mids.** On 820 NHL points legs quoted before 14:30 PT and re-quoted after, the mid moved by 1.0c on average. The pre-confirmation mid was calibrated (+0.3 pp, SE 1.8), and its Brier score was **no worse** than the post-confirmation mid (0.14741 against 0.14760).
   - Gap 2's starter prior matters only for **team-goals legs** (CLA-189: 5+ goals against 17.6% against 12.2%). That is the only place a goalie hold belongs.
   - The standing rule to wait for NHL goalie and injury reports (about 2:30 PM PT) for **Dabble** is unchanged.
4. **Gap 11 (last-10 red light) and gap 1 (per-stat half-lives) do not interact with live state.**
   - Red-light legs lose about the same against the mid whether or not the market moved: −1.4 flat, −3.1 with, +0.1 against, all SE ≥ 2.
   - The per-stat projection's gap to the mid carries no signal with news (slope 0.03 ± 0.19) or without it (0.10 ± 0.09).
   - Both stay audit fields.
5. **Gap 6 (recency-of-move book weighting) is still untestable, and it is now the top gap.**
   - The prewarm pool stores the cache-file age as `sharp_age_min` (CLA-635) and has no per-book `last_update` stamp (CLA-643).
   - The only per-game Odds API path on disk (`CLA-594_scripts/nfl_lines_v2.jsonl`) is consensus-only.
   - Until per-book move stamps are logged, no sharp-book gate (CLA-645 R7, CLA-643 F_NO_BOOK_STAMP) can be validated.
   - §5 and §8 give the exact capture spec.

**Re-prioritised list for live and sharp integration (§5):**

1. Per-book move stamps and the recency consensus (gap 6).
2. A continuous injury-event log, with news attribution on every move (gap 8, S653-1/2).
3. The placement re-quote gate, still not in the placer (CLA-645 R1/R5; CLA-644: no phase gate).
4. A goalie hold for NHL team-goals legs only (gap 2).
5. Red light as an audit field (gap 11).
6. Per-stat half-lives as a model-rebuild item (gap 1).
7. Median inversion as a fallback pricer for stale rungs (gap 5).
8. Out of scope: maker NO tails (gap 7; no orders allowed). Rejected on prior evidence: team-total anchor, talent-adjusted xG, joint simulation.

---

## 1. Scope and compliance

- **Sports.** NBA (news, light, half-lives) and NHL (goalie window) carry the new tests. NCAAB, NFL, NCAAF and MLB enter only through re-used tables: CLA-645 steam cells and the CLA-640/113 sportsbook tail tables. No soccer, tennis, UFC or other sport appears anywhere.
- **Standing rules carried into every rule below:**
  - Protected Picks on every Kalshi parlay, and `*PROT` on every YES player prop.
  - `*PROT` YES needs a placement ask of 96c or more (CLA-184/274/296).
  - No NCAAB legs on live Kalshi tickets.
  - Dabble slips are exactly 16 legs. A flagged leg is replaced, never dropped.
  - If a safer ceiling rung is at its exposure cap, switch to a different player; never step to a tighter rung.
  - Stakes are in dollars. Every shadow row carries `shadow_stake_usd: 0.0`.
- **Leakage control.** Every feature uses only information time-stamped before the leg's last pre-tip quote: Out events with `d ≤ t_last`, and quotes before tip. Walk-forward offsets are fitted on earlier dates only and scored on the next date (expanding window, test dates from Dec 10).
- **Metrics.** Hit rate, hit minus mid (calibration residual), Brier score and sample sizes (legs, games, dates). SEs are clustered by game unless marked "naive".

## 2. What each gap is, and how it meets live state

| Audit # | Gap | Earlier verdict | Live / sharp / news interaction tested here | New result |
|---|---|---|---|---|
| 1 | Per-stat half-lives (DARKO) | CLA-189: minutes want 2–3 games and rates 40 games or flat; loses to the mid | Does the projection's gap to the mid carry signal after teammate news? | No (P6) |
| 2 | NHL starting-goalie probability | CLA-189: predictable (Brier 0.195 against 0.248); moves the 5+ goals-against tail, not the game total | Are pre-confirmation quotes on NHL props stale? | No for player points (P4) |
| 3 | Talent-adjusted xG | CLA-120: failed on tail totals | — | Not re-run |
| 4 | Team-total anchor (Dimers) | CLA-189: true at team level, null on legs | — | Audit field only |
| 5 | Median-to-mean inversion (Unabated) | CLA-189: ties the mid on floors when fitted walk-forward | Fallback pricer when a rung's quote is stale | Spec only (§6 G5) |
| 6 | Recency-of-move book weighting (Unabated) | Not testable | Needs per-book move stamps from the 5-minute feed | **Still not testable; top gap** |
| 7 | Maker NO tails against YES flow (Becker) | CLA-189: NO ≈ YES against the mid; execution untestable | — | Out of scope (no orders) |
| 8 | Probability-point moves with no news (Monster.Bet) | CLA-189: calibrated after 3+ point moves, using an injury **label** proxy | Kalshi move × time-stamped ESPN Out events | **S653-1/2 shadow leads** (P1, P5, P7) |
| 9–13 | Pick card, fair or worst price, traffic light, deep link, devig mode | Display items. The light is the only one with a measured effect (CLA-189 red −2.1) | Light × steam | Independent of steam (P3) |

## 3. Data

| File | Rows | Built from |
|---|---:|---|
| `CLA-645_scripts/e645.jsonl` (re-used) | 32,356 | Graded tracker legs, Dec 3–26: first and last pre-tip ask and bid, `cal_p`, outcome `y` |
| `CLA-114_scripts/ev.jsonl` (re-used) | 1,878 | ESPN NBA status transitions with status time, team, ESPN game id and last-10 minutes. 161 qualifying Out events in 82 games |
| `CLA-189_scripts/legs_feat.jsonl` (re-used) | 13,215 | NBA legs with last-5/10/20 shares and per-stat projection probability `qp` |
| `CLA-653_scripts/n653.jsonl` (new) | 15,312 | NBA e645 legs with news counts between the quotes, before the first quote, and minutes since the latest Out event at the last quote |
| `CLA-653_scripts/j653_light.jsonl` (new) | 12,395 | NBA e645 legs joined to the light (ambiguous keys dropped) |

**Definitions.**

- Mid `m = (ask + bid)/2`. Clean book: width ≤ 5c and bid ≥ 0.30.
- Screen set: clean at both quotes, first mid ≥ 0.85, first ask ≤ 0.99. That is 5,513 NBA legs (117 games, 18 dates).
- Steam: AGAINST if `m_last − m_first ≤ −0.02`, WITH if `≥ +0.02`, otherwise FLAT.
- **Out event:** a status change into "Out" from a status that was not Out, for a player averaging 20+ minutes over his last 10 games, time-stamped by ESPN.
- News class between the quotes: `same_team` (an Out event on the leg's team), `opp_team` (only on the opponent) or `no_news`.
- **Coverage trap (found here).** `ev.jsonl` has no rows for the panel's Dec 22, 23 and 26 games and only partial rows for Dec 25. So "no news" on those dates means "unknown". The headline tables (P7) keep only games present in `ev.jsonl`: 4,016 legs, 87 games, 15 dates. The all-games version (P1/P5) is reported for comparison; it dilutes the no-news cell (−3.1 instead of −4.3).

---

## 4. Results

### 4.1 Gap 8 × news: unexplained down-moves continue, news-explained down-moves overshoot (P7, covered games)

Screen set, covered games (`p7_covered_games_news_moves.json`):

| Steam | News between quotes | Legs | Games | Hit | Screen ask | Screen mid | Place mid | Hit − screen ask | Hit − place mid (SE) |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|
| against | none | 160 | 46 | 82.5 | 91.3 | 89.8 | 86.8 | −8.8 | **−4.3 (3.0)** |
| against | opponent | 46 | 18 | 87.0 | 91.7 | 90.2 | 87.4 | −4.8 | −0.5 (5.8) |
| against | same team | 114 | 26 | 90.4 | 91.5 | 90.0 | 86.2 | −1.1 | **+4.1 (3.2)** |
| flat | none | 2,623 | 86 | 91.6 | 91.9 | 90.8 | 90.8 | −0.3 | +0.7 (0.6) |
| flat | opponent | 385 | 27 | 90.9 | 92.2 | 91.0 | 91.1 | −1.3 | −0.2 (1.3) |
| flat | same team | 391 | 29 | 91.0 | 92.2 | 91.0 | 91.0 | −1.1 | +0.1 (1.6) |
| with | none | 181 | 51 | 91.7 | 90.2 | 88.9 | 91.5 | +1.6 | +0.2 (1.7) |
| with | opponent | 61 | 19 | 90.2 | 90.6 | 89.3 | 91.9 | −0.4 | −1.7 (4.6) |
| with | same team | 55 | 21 | 85.5 | 89.9 | 88.7 | 91.3 | −4.4 | −5.9 (5.3) |

The AGAINST cells by half (Dec 3–13 against Dec 14–21):

| News | H1 legs | H1 hit − place mid | H2 legs | H2 hit − place mid |
|---|---:|---:|---:|---:|
| none | 121 | −5.1 (3.2) | 39 | −1.8 (7.2) |
| opponent | 24 | +0.9 (7.9) | 22 | −1.9 (9.1) |
| same team | 59 | +3.8 (5.1) | 55 | +4.5 (4.1) |

The no-news AGAINST effect in more detail:

| Cut | Legs | Hit | Place mid | Hit − place mid (SE) |
|---|---:|---:|---:|---:|
| NO ceilings | 113 | 82.3 | 86.9 | −4.6 (3.6) |
| YES floors | 47 | 83.0 | 86.7 | −3.7 (5.9) |
| Fell 3c+ | 68 | 77.9 | 85.1 | −7.2 (5.3) |
| By market, all games (P5): points | 73 | 82.2 | 86.3 | −4.1 (4.7) |
| assists | 67 | 83.6 | 86.6 | −3.0 (4.3) |
| threes | 61 | 83.6 | 86.7 | −3.1 (5.1) |
| rebounds | 54 | 85.2 | 87.0 | −1.8 (4.9) |

**Walk-forward.** The offset is fitted on earlier dates, shrunk by n/(n+100), and scored on each later date:

| Cell | Test legs | Dates | Brier, mid | Brier, offset | Days better / worse |
|---|---:|---:|---:|---:|---:|
| No-news AGAINST, covered, k = 100 | 95 | 8 | 0.15260 | 0.15179 | 5 / 3 |
| No-news AGAINST, covered, k = 0 | 95 | 8 | 0.15260 | 0.15153 | 4 / 4 |
| News AGAINST, covered, k = 100 | 116 | 7 | 0.11956 | 0.12208 | 2 / 5 |
| No-news AGAINST, all games, k = 100 | 188 | 12 | 0.13970 | 0.13987 | 7 / 5 |

**Reading.**

- The sign agrees across sides, markets, halves and the 3c cut.
- The mechanism is plausible. A move with no public Out event is information the market is still absorbing (the player's own minutes or role, a late scratch below the 20-minute bar, sharp action). A move that follows an Out event is the crowd re-pricing a known shock, and it overshoots on teammates' legs, which CLA-602/607/609 found mostly inherit vacated volume at the priced rate.
- But the walk-forward gain is 0.0008 of Brier on 95 legs, and the all-games version is a wash.
- This agrees with CLA-645, whose NBA AGAINST cell at the last mid was −0.2 pp: the two halves cancel in the pooled cell. It does not contradict CLA-189 either. CLA-189 selected on the **last** mid ≥ 0.85 and used an injury-label proxy, which drops many of these legs.
- **Verdict: shadow leads S653-1 (no-news AGAINST, −) and S653-2 (news-explained AGAINST, +). Not a price.**

### 4.2 News recency at the placement quote: no stale-quote loss (P2)

NBA legs, clean last book, last mid 0.85–0.99 (`p2_news_age_at_last_quote.json`):

| Minutes since the latest Out event in the game | Legs | Games | Hit | Last mid | Hit − last mid (SE) |
|---|---:|---:|---:|---:|---:|
| 0–20 | 244 | 13 | 92.2 | 90.4 | +1.8 (2.4) |
| 20–60 | 550 | 18 | 91.3 | 90.4 | +0.9 (1.5) |
| 60–180 | 334 | 20 | 92.5 | 90.6 | +1.9 (1.7) |
| 180+ | 1,790 | 39 | 89.9 | 90.5 | −0.6 (0.7) |
| None logged | 3,827 | 80 | 91.5 | 90.6 | +0.9 (0.4) |
| Same team, 0–20 | 102 | 12 | 91.2 | 90.6 | +0.6 (4.4) |

- CLA-114 measured that Kalshi lags ESPN by 10–20 minutes. But the tracker's quotes inside that window are not mis-priced on the legs that survive to the log.
- The tracker drops Out and Doubtful legs, so the affected player's own legs are absent. The panel cannot see that case, and it is exactly the case the hold protects.
- **Rule consequence:** keep the 20-minute news hold (R6) as a process guard for the affected player and same-team starters only. It carries no accuracy offset, and it must not be extended to opponent news.

### 4.3 Gap 2 × goalie-confirmation timing: NHL player-points mids do not move (P4)

NHL player-points legs, tip at 15:30 PT or later, clean books at both quotes (`p4_nhl_goalie_window.json`):

| First quote | Last quote | Legs | Games | Hit | Mid, first | Mid, last | Mean abs. move | Hit − first mid (SE) | Brier, first | Brier, last |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| before 14:30 | after 14:30 | 820 | 90 | 80.6 | 80.3 | 80.0 | 1.0c | +0.3 (1.8) | 0.14741 | 0.14760 |
| before 14:30 | before 14:30 | 507 | 83 | 82.2 | 82.1 | 81.9 | 0.7c | +0.1 (1.8) | 0.13785 | 0.13775 |
| after 14:30 | after 14:30 | 105 | 18 | 83.8 | 81.0 | 81.0 | 0.2c | +2.8 (4.5) | 0.13296 | 0.13281 |

NO ceilings at 85c+ that crossed the window: 319 legs, hit 89.7, first mid 89.6, last mid 89.4. Brier was 0.0924 at the first quote and 0.0933 at the last.

- Goalie confirmation is not news for skater points props. The market prices them the same before and after.
- CLA-189 showed the starter prior moves only the team's goals-against tail. So **a goalie hold applies only to NHL team-goals legs** (team totals, game totals with one-sided goalie risk, spreads). It does not apply to player points.
- No such Kalshi legs carry quote paths on disk, so the team-goals hold is specified (G4) but not tested.

### 4.4 Gap 11 × steam: the red light is independent of the move (P3)

NBA legs, clean last book, last mid 0.90–0.99, last-10 share known (`p3_light_x_steam.json`):

| Light | Steam | Legs | Games | Hit | Last mid | Hit − last mid (SE) |
|---|---|---:|---:|---:|---:|---:|
| green | flat | 712 | 87 | 95.1 | 93.9 | +1.2 (0.7) |
| green | with | 126 | 55 | 95.2 | 93.6 | +1.6 (1.9) |
| green | against | 29 | 21 | 93.1 | 92.1 | +1.0 (4.7) |
| yellow | flat | 419 | 85 | 94.0 | 93.1 | +0.9 (1.2) |
| yellow | with | 97 | 48 | 89.7 | 92.6 | −2.9 (3.0) |
| yellow | against | 22 | 18 | 90.9 | 91.3 | −0.4 (6.2) |
| red | flat | 198 | 78 | 90.9 | 92.3 | −1.4 (2.0) |
| red | with | 45 | 33 | 88.9 | 91.9 | −3.1 (4.9) |
| red | against | 12 | 9 | 91.7 | 91.5 | +0.1 (7.8) |

Red moved legs flip sign between halves: −6.2 on 42 legs, then +8.3 on 15. Red flat legs went from −2.7 (97 legs) to −0.2 (101).

Steam neither confirms nor cancels the light. The CLA-189 promotion test (450+ new red legs) stands as written, with no steam conditioning.

### 4.5 Gap 1 × news: per-stat projections carry no signal after teammate news (P6)

OLS slope of (y − last mid) on (`qp` − last mid). Clean last book, last mid 0.85–0.99, naive SEs:

| News state | Legs | Mean (`qp` − mid) | Mean (y − mid) | Slope (SE) |
|---|---:|---:|---:|---:|
| No same-team Out event in the last 6 h | 3,493 | −3.1 pp | +1.1 pp | 0.10 (0.09) |
| Same-team Out event in the last 6 h | 708 | −2.6 pp | +0.1 pp | 0.03 (0.19) |
| Same-team Out event between the quotes | 110 | −2.3 pp | +7.2 pp | −0.27 (0.36) |

- The half-life projection is built from past box scores. It does not know about tonight's absence, and it carries no information in either state.
- The 110-leg "between" cell (+7.2 pp over the mid, mostly NO legs) is the same overshoot as S653-2 in §4.1, seen from another side.
- **Rule:** the model-minus-mid tie-break (CLA-645) is disabled for a leg with a same-team Out event in the last 6 hours. It never moves `p_leg`.

### 4.6 Re-used live and sharp results this spec relies on

| Fact | Source |
|---|---|
| At the last clean quote, 90c+ legs are calibrated to the mid in every steam bucket. Screened legs that later steam against lose 5.4 pp against the screen ask | CLA-645 §3.1–3.2 |
| Sportsbook open→close moves pass through one-for-one, and the close is calibrated. Boosters that fell 4+ pts hit 84.3% against an open of 89.9 (all six sports pooled excluding NCAAB; MLB 2022–25 the same) | CLA-640/113, CLA-645 §3.6 |
| Pool `sharp_age_min` is the cache-file age; the pool has no per-book stamp; prop sharp cache 720 minutes | CLA-635, CLA-643, CLA-636 |
| In-play legs run −4 to −5.5 pp against the live ask and widen the RFQ markup (+0.30 log forward) | CLA-635/640/641/645 |
| Single-sport tickets price −0.35 log cheaper than multi-sport ones at an equal posted multiple (forward z ≈ −4) | CLA-645 §3.5 |
| Dabble 16 finalized from the post-news re-quote gains +0.25 to +0.7 hits per slip | CLA-645 §3.9 |
| `*PROT` YES under 96c hit 80.6% at an 87.3c ask (701 rows); at 96c+, 89 of 89 | CLA-286 |

---

## 5. Prioritised gaps for live and sharp integration (what we are still not doing)

Ranked by expected effect on leg hit probability and by what each one unblocks.

| Rank | Gap | Why it is ranked here | Deliverable |
|---|---|---|---|
| **1** | **Per-book move stamps and the move-recency consensus (audit gap 6)** | Every sharp-book gate is currently unvalidatable: R7 HOLD_SHARP, the booster book-stamp flag, and the sharp-disagree flag. A fresh quote that has not moved is old information, and file age is not book age | Capture spec G1 (§6), consensus `cons_tau{15,30,60,120}` (§8) |
| **2** | **A continuous injury-event log, and news attribution on every move (gap 8)** | S653-1/2 are the only new leg-level signals here. The research event log stopped after Dec 21, so nothing can be shadow-scored forward without it | G2 attribution, flags S653_1/S653_2, coverage bit `news_covered` |
| **3** | **A placement re-quote gate in the placer** | Already specified (CLA-645 R0–R7) but not implemented: CLA-644 found no phase gate. This is where the 5.4 pp phantom probability on stale screens is lost | Process rule. Needs Blaine's sign-off, not a t-test |
| **4** | **A goalie hold for NHL team-goals legs only (gap 2)** | The starter prior moves only the goals-against tail. The player-points window is null (§4.3) | G4 |
| 5 | Red light as an audit field (gap 11) | Only CLA-189 item with a right-signed gap; independent of steam | Field `l10`, flag `F_RED_LIGHT` |
| 6 | Per-stat half-lives (gap 1) | Real box-score gain, no leg gain, no news interaction | Model-rebuild queue (EXT-002) |
| 7 | Median inversion as a stale-rung fallback (gap 5) | Useful only where a rung has no fresh two-sided quote | G5, logged only |
| — | Maker NO tails (7) | Execution study; research workers may not send orders or RFQs | Out of scope |
| — | Team-total anchor (4), talent xG (3), joint simulation (C), display items (9, 12, 13) | Null or not probability inputs | Audit-only (`team_min_sum`) or none |

## 6. Gate and boost rules (exact thresholds)

These rules are evaluated **after** CLA-645 R0–R7, which stay as written:

| CLA-645 rule | Effect |
|---|---|
| R0 | Block live legs |
| R1 | Re-quote at placement |
| R2 | NCAAB cap |
| R5 | `*PROT` YES needs 96c+ at placement |
| R6 | News hold |
| R7 | Sharp hold |

None of the CLA-653 rules changes `p_leg = m_place`.

| Id | Input | Condition | Action (shadow) |
|---|---|---|---|
| **G1 feed staleness** | Odds API 5-minute feed | Feed fetch age > 6 min, **or** a book's own `last_update` > 10 min, **or** no per-book `last_change` stamp | `F_STALE_FEED` / `F_NO_MOVE_STAMP`. Every sharp-derived hold and flag is switched **off** for that leg; nothing is blocked on missing sharp data |
| **G1b sharp move unmatched** | Per-book move stamps | Fresh books (update ≤ 10 min) moved ≥ 4 devigged pts against the leg within 60 min, and the Kalshi mid moved < 2c | `H_SHARP_UNMATCHED`: re-quote in 10 min (refines R7 with real move stamps) |
| **G2 news attribution** | ESPN status log with the per-game coverage bit | Kalshi mid fell ≥ 2c since screening. Then: no 20+-minute Out event in the game in the window → `S653_1_NONEWS_AGAINST`; a same-team or opponent event → `S653_2_NEWS_AGAINST`; feed not covering the game → `S653_NEWS_UNKNOWN_AGAINST` | Log only. **Proposed (not live):** with S653-1, prefer replacing the leg with another player's leg at a mid at least as high, if one is available. A Dabble slip stays at 16; never step to a tighter rung on the same player |
| **G3 model tie-break off** | Same-team Out event ≤ 360 min before placement | — | Do not use `q_per_stat − mid` or `cal_p − mid` for within-tier ranking |
| **G4 NHL goalie hold** | NHL team-goals legs (team total, game total, spread, moneyline) | Goalie not confirmed and P(No.1 starts) between 0.30 and 0.75 | `H_GOALIE_UNCONFIRMED`: re-quote after confirmation. NHL player points are exempt for Kalshi. The Dabble 2:30 PM PT wait still applies to all NHL legs |
| **G5 stale-rung fallback** | Rung last two-sided quote > 90 min old, main (35–65c) rung fresh | — | Log `p_inv_median` (CLA-189 §6.1, dispersion refit weekly on earlier dates). The leg stays unquoted for placement: re-quote or switch player |
| **G6 red light** | `l10 ≤ 0.8` and mid ≥ 0.90 | — | `F_RED_LIGHT`, log only |
| G7 in-game | `t_place ≥ tip` | — | Inherited from CLA-645 R0 (`BLOCK_LIVE` in pregame combos and Dabble finalization) |

**Boosts.** None. No CLA-653 signal raises a leg above its placement mid. Up-moves with no news hit their mid (+0.2 pp, 181 legs). Up-moves after same-team news ran −5.9 pp (55 legs, SE 5.3), so they are not boost material either.

### Timing protocol (PT)

1. **Screen** (T−24 h to T−6 h). Store the screen quote and the per-book snapshot with `last_update` **and** `last_change`. Store the coverage bit of the injury feed for the game.
2. **News window.** Poll ESPN status every 5 minutes for every game with a candidate leg (NBA until 30 minutes before tip). Attribute each Kalshi move of 2c or more to the nearest preceding Out event in the game (G2).
3. **NHL.**
   - Team-goals legs wait for goalie confirmation (G4).
   - Kalshi player-points legs may be priced before confirmation.
   - Dabble NHL legs wait until about 2:30 PM PT (standing rule).
4. **Re-quote at T_place − 10 min.** Do one Kalshi orderbook GET pass and one read of the Odds API 5-minute feed. Apply R0–R7, then G1–G6.
5. **Place within 5 minutes of the re-quote.** If a status change lands in between, re-quote again.
6. **Post-mortem.** Grade every shadow row. Report S653-1/2 cells, red-light cells and G1 coverage share weekly.

## 7. Impact on each priority

| Priority | What changes |
|---|---|
| **Protected star floors** | YES floors in the no-news AGAINST cell hit −3.7 pp against the place mid (47 legs). Any `*PROT` floor whose mid fell under 96c already fails R5. One that fell but stays at 96c+ gets S653-1 logged, and replacing it with another player's 96c+ floor is preferred in shadow. If the safer rung is capped, switch players |
| **Right-tail breakouts / NO ceilings** | NO ceilings carry most of S653-1 (−4.6 pp on 113 legs). NO ceilings on teammates of a player ruled Out carry S653-2 (+4.1 pp on 103 legs): the market overshoots and they hit more often than the mid says. Log both; neither is a price |
| **Independent extreme tail-total / spread boosters** | Price off the current devigged book or Kalshi mid. Boosters need G1 move stamps before any sharp hold can be trusted. NHL team-goals boosters wait for goalie confirmation (G4) |
| **Dabble 16-leg accuracy** | Finalize from the post-news re-quote (CLA-645). Under G2, the 16th-leg choice should prefer a non-S653-1 leg at an equal or higher mid. Exactly 16 legs, always |
| **Combo multiplier efficiency** | Unchanged: no in-play legs, prefer single-sport tickets. No CLA-653 rule changes leg count or stake. Stakes stay in dollars at Blaine's request |
| **Pre-bet and post-mortem audit** | New fields: `news_class`, `news_covered`, `feed_fetch_age_min`, per-book move ages, `cons_tau*`, `l10`, `q_per_stat_minus_mid`, `p_n1_start`. A post-mortem can then tell "lost on an unexplained move" (S653-1) apart from "lost at a calibrated price" |

---

## 8. Prototype

### 8.1 Pseudocode

```
for leg in candidates (after CLA-645 R0–R7):
    m0, m1 = screen mid, placement mid
    window = [t_screen, t_place]
    nc = "unknown" if not injury_feed_covered(leg.game, window)
         else "same_team" if out_event(leg.game, team=leg.team, b10>=20, in window)
         else "opp_team"  if out_event(leg.game, b10>=20, in window)
         else "no_news"
    flags = []
    if feed.fetch_age_min > 6:                       flags += F_STALE_FEED
    if no book has last_change stamp:                flags += F_NO_MOVE_STAMP
    if m1 - m0 <= -0.02:                             flags += {S653_1, S653_2, UNKNOWN}[nc]
    if fresh books moved >= 4 pts against within 60 min and |m1-m0| < 0.02 and feed fresh:
                                                     holds += H_SHARP_UNMATCHED
    if nhl and team-goals leg and goalie unconfirmed and 0.30 <= p_n1 <= 0.75:
                                                     holds += H_GOALIE_UNCONFIRMED
    if l10 <= 0.8 and m1 >= 0.90:                    flags += F_RED_LIGHT
    cons_tau[t] = sum_b w_b * p_b / sum_b w_b,  w_b = exp(-move_age_b / t),  t in {15,30,60,120}
    p_leg = m1                                       # never adjusted
    write shadow row; grade after settlement
```

### 8.2 Python port

The full port is in `CLA-653_scripts/cla653_gap_live_gate.py` (never executed). Its core attribution and consensus functions:

```python
def news_class(leg, window_min):
    if not leg.news_covered:
        return "unknown"
    ev = [e for e in leg.events if e.t_min_ago <= window_min and e.b10 >= 20.0]
    if any(e.team == leg.team for e in ev):
        return "same_team"
    return "opp_team" if ev else "no_news"

def recency_consensus(books, tau):
    num = den = 0.0
    for q in books:
        if q.last_update_min > 10.0 or q.last_change_min is None:
            continue
        w = math.exp(-q.last_change_min / tau)
        num += w * q.p_devig
        den += w
    return None if den == 0 else num / den
```

### 8.3 What to test once G1 stamps exist (gap 6 pre-registration)

- **Target.** The Kalshi mid at placement and the leg outcome, on legs that have per-book stamps.
- **Arms.**
  - `cons_flat`: the mean of fresh books.
  - `cons_tau{15,30,60,120}`.
  - The Pinnacle-only devig.
- **Primary metric.** Brier against the outcome, on 85c+ legs, with a walk-forward choice of τ (choose on earlier dates only).
- **Secondary metric.** The share of the next Kalshi move (over 30 minutes) explained by `cons_tau − m`.
- **Kill rule.** If no arm beats `cons_flat` by 0.0005 Brier on 400+ legs over 10+ dates, drop gap 6. Keep the stamps for the G1 staleness checks.

## 9. Shadow output schema `cla653.gap_live.v1`

One JSON line per candidate leg per placement re-quote. Proposed path: `research/live_tracker/shadow/cla653_gap_live_<date>.jsonl`. Nothing has been written there by this brief.

| Field | Type | Meaning |
|---|---|---|
| `schema` | str | `cla653.gap_live.v1` |
| `leg`, `sport`, `leg_class`, `is_prot_yes` | str, str, str, bool | Ticker:side, core-6 sport, class, protected YES prop |
| `t_screen`, `t_place`, `lead_min_place`, `live` | int, int, int, bool | Epoch seconds (UTC); minutes to tip; started |
| `mid_screen`, `mid_place`, `drift` | num | Kalshi mids and their move |
| `news_class`, `news_covered` | str, bool | `no_news` / `same_team` / `opp_team` / `unknown`; injury feed live for this game over the window |
| `feed_fetch_age_min`, `sharp_move_against_pts` | num/null | Odds API feed age; largest fresh devigged move against the leg in the last 60 minutes |
| `cons_flat`, `cons_tau15`, `cons_tau30`, `cons_tau60`, `cons_tau120` | num/null | Book consensus arms (gap 6) |
| `l10`, `q_per_stat_minus_mid` | num/null | Gap 11 and gap 1 audit fields |
| `p_n1_start`, `goalie_confirmed` | num/null, bool/null | NHL only |
| `flags`, `holds` | [str] | `F_STALE_FEED`, `F_NO_MOVE_STAMP`, `S653_1_NONEWS_AGAINST`, `S653_2_NEWS_AGAINST`, `S653_NEWS_UNKNOWN_AGAINST`, `F_RED_LIGHT`; `H_SHARP_UNMATCHED`, `H_GOALIE_UNCONFIRMED` |
| `p_leg` | num | `mid_place` (never adjusted) |
| `action`, `shadow_stake_usd` | str, num | `log_only`, 0.0 |
| `y` | 0/1/null | Filled at grading |

## 10. Promotion criteria and multiple-testing ledger

**Ledger.** 100 cells or versions tested in this brief (`CLA-653_scripts/multiple_testing_ledger.jsonl`):

| Pass | Cells |
|---|---:|
| P1 | 21 |
| P2 | 20 |
| P3 | 13 |
| P4 | 6 |
| P5 | 16 |
| P6 | 3 |
| P7 | 21 |

None is promoted. S653-1 and S653-2 are the two shadow leads. Their best single z (−1.4 and +1.3, and −1.7 for the difference) is nowhere near a Holm-adjusted bar over 100 cells.

**S653-1 / S653-2 (as a replace-preference rule, never a price).** All of the following must hold:

1. A pre-registered definition, exactly as in G2: 2c move, 20+-minute Out event, coverage bit required.
2. Forward data from the first date the event log is continuous. The Dec 27+ results stay sealed until Blaine unseals that window.
3. Forward **t ≥ 3.0** on the no-news AGAINST residual against the place mid, or on the no-news minus news difference. At −4 pp and about 0.37 SD per leg, that needs roughly 750 no-news AGAINST legs. At the observed rate of about 11 covered legs per NBA slate, that is about 70 slates. Extending G2 to NHL and NCAAB status feeds is the only faster route.
4. A walk-forward Brier gain on ≥ 60% of forward dates.
5. One untouched holdout slate.
6. Single-contract paper tests first.
7. Blaine's explicit yes before any live use.

**Kill.** Drop S653-1 if 300 forward covered no-news AGAINST legs show hit − mid above −1.0 pp.

**Gap 6 consensus.** See §8.3. It needs G1 stamps first.

**G4 goalie hold.** It is a process hold and needs no t-test, but it still needs Blaine's sign-off. It is validated once 200+ NHL team-goals legs with quote paths show the pre-confirmation mid worse than the post-confirmation mid by 0.002 Brier.

**Red light.** Unchanged from CLA-189 §8.4.

## 11. Limits and traps

- **News coverage.** `ev.jsonl` (CLA-114) does not cover the panel's Dec 22–26 games. Without the coverage filter the no-news cell is diluted (−3.1 instead of −4.3). Any live version needs an explicit per-game coverage bit.
- **News definition.** Only 20+-minute players turning Out count. The leg's own player moving to Questionable, and bench scratches, sit inside "no news". That is part of what S653-1 may be picking up, and a richer status feed could explain the effect away.
- **Selection.** The tracker logs model ≥ 0.70 legs that are not Out or Doubtful, so the injured player's own legs are missing. P2 therefore cannot test the most important R6 case.
- **Scale.** The cells are small: 160, 114 and 95 walk-forward legs, from 46, 26 and 8 dates' worth of games. Treat the signs as hypotheses.
- **Quote timing.** First and last tracker quotes stand in for screen and placement times (CLA-645 §11).
- **NHL timing.** The P4 window uses 14:30 PT as a proxy for goalie confirmation, not actual confirmation stamps. Matinees (tip before 15:30) were excluded.
- **Light join.** It matches on game, market, rung, side and last ask and bid. 445 ambiguous keys were dropped, and threes have no light.
- **SEs.** P6 SEs are naive.
- **Prototype.** The Python was never run.

## 12. Reproduction

Every program is in `research/claude_architect/reports/CLA-653_scripts/README.md`. Outputs beside it:

- `n653.jsonl`
- `j653_light.jsonl`
- `p1_move_by_news.json`
- `p2_news_age_at_last_quote.json`
- `p3_light_x_steam.json`
- `p4_nhl_goalie_window.json`
- `p5_nonews_robust_wf.json`
- `p6_halflife_proj_x_news.json`
- `p7_covered_games_news_moves.json`
- `multiple_testing_ledger.jsonl`
- `cla653_gap_live_gate.py`
