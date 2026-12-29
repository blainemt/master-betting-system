# CLA-606 — Live and sharp-market integration: opponent corner and above-the-break 3 allowance (NBA-05)

Claude Architect. Written 2026-12-28 (PT), 04:51–05:35. Research, spec and prototype only. No bets, RFQs, production edits, daemon restarts or commits. No SQLite file was opened. No game with a slate date of 2026-12-27 or later was read.

## Executive summary

1. **Opponent zone allowance adds nothing to the live and sharp layer.** The zone index is NBA-05's log of corner-weighted plus above-the-break 3PA allowed. Neither the sportsbooks nor Kalshi price it: its correlation with book-minus-mid is −0.03, and with the books' open-to-close threes move it is 0.01 (585 legs). Within the halftime update it makes 2H forecasts slightly worse (ΔBrier +0.1 to +0.5 ×10⁻⁴), and its fitted sign is wrong. In-game it moves 2H attempts by about +0.10 per player, about 2.5%. **Verdict: shadow tag only. Never a veto and never a boost.**
2. **The sportsbook consensus loses to the Kalshi mid on threes legs.** Over 2,150 legs (Dec 15–26) the Brier scores are 0.1225 for the book and 0.1217 for the mid. At 85c+ they are 0.0755 and 0.0736. A 50/50 blend ties the mid. Use the books as a staleness and identity alarm, not as a price.
3. **Steam: re-quote, never shift.** One lead goes the opposite way to the usual steam story. NO ceilings whose book over-probability rose 5 pp or more hit 53 of 54 against a mean mid of 0.886: +9.5 ± 1.9 pp, against +0.7 ± 1.4 for flat legs. That is 22 team-games and 25 players. It reads as Kalshi over-reacting to prop steam. It is registered as forward test **F-606a**, not a rule.
4. **Live state dominates everything pre-game.** On real Kalshi threes legs at 80c+:
   - YES floors with 0 makes at half hit **64.6%** (175 legs).
   - NO ceilings already at half the rung or more hit **68.9%** (209 legs).
   - Cold NO ceilings hit 95.5% (1,300 legs).
   - Zone class does not separate any of these cells.
5. **Injury news:** fresh absences (≥ 20-minute players) on either roster do not move threes legs against the mid. The real risk is that a fresh absence makes the as-of zone state describe a different defence. The rule is: **re-quote after news, tag the zone state superseded, do not shift.**
6. **Deliverables:**
   - Fail-closed gate rules R0–R5 and the shadow schema `cla606.nba05_live.v1`.
   - An executed prototype, `nba05_live_gate.py`, whose self-test passes 7 of 7.
   - An Odds API 5M polling plan of about 150 credits per NBA slate.
   - Promotion bars: forward t ≥ 3.0 against the mid, after Blaine lifts the hold.
   - About 150 looks, 0 promotions.

---

## 1. Question and scope

How should NBA-05 combine with three inputs before an NBA threes leg goes on a Kalshi parlay or a Dabble slip?

- **NBA-05:** the opponent's corner and above-the-break three-point attempt allowance (`research/discovery/niche_micro_stats_catalog.md:59`).
- **(a)** sportsbook steam from The Odds API 5M feed.
- **(b)** injury news.
- **(c)** live in-game state.

The brief asks for timing, staleness checks, and whether each input gates a leg or boosts it.

Scope:

- The main subject is NBA threes ladders: `KXNBA3PT` and `KXNBA3PTPROT`, YES floors and NO ceilings.
- Points legs appear only where threes drive them.
- NCAAB has no Kalshi threes venue, and its 3PA-rate allowance was already null for legs (CLA-513).
- NFL, NHL, NCAAF and MLB appear only as transfers (§7.4).

Standing rules apply throughout:

- Protected Picks on every Kalshi parlay.
- `*PROT` on every YES player prop.
- Dabble slips are exactly 16 legs.
- If a safer rung is at its cap, switch players rather than drop to a tighter rung.
- True hit probability comes before quote EV.
- Stakes are in dollars.

This is the fifth NBA-05 brief, after CLA-142, CLA-232, CLA-421 and CLA-513. In this report:

- **[M]** marks a number measured in this session. Python ran this time.
- **[P]** marks a number taken from a prior brief.
- Hypotheses are labelled as such.

## 2. What earlier briefs established (not re-derived)

| Source | Finding used here |
|---|---|
| CLA-142 [P] | Corner = ESPN `y ≤ 9`; heaves `y > 33` dropped. Attempt allowance persists (slope 0.61; corner 0.66, ATB 0.55). Accuracy allowed does not. The vendor snapshot leaks (makes-allowed slope 0.05 → 0.82). Null on 90%+ threes and points legs. Zone weighting equals a flat index. |
| CLA-232 [P] | Date-keyed as-of builder. The H1 flag (YES 1+ at 0.90–0.93, `lz ≥ +0.03`) failed on unseen legs (10 of 13 flagged). Protected threes hit 87.5% against 87.0c (priced right). |
| CLA-421 [P] | Zone allowance explains no ticket losses. Threes YES misses are accuracy (25 of 44). A LO-zone veto on YES floors would drop 239 winners to avoid 57 misses. |
| CLA-326 [P] | Rung-1 threes floors are at their ask. Different players' floors are independent. BP-59 refuses plain `KXNBA3PT` NO at 80c+ only (`research/live_snipe/preplacement_gate.py:160,349-350`, re-read 2026-12-28). `KXNBA3PTPROT` NO passes it. |
| CLA-113 / CLA-114 [P] | Game-line moves pass through one for one, and re-priced legs are calibrated. A game-line move does not predict NBA props. Kalshi teammate mids finish moving 10–20 min after an ESPN Out stamp. Our archive sees the item a median 21 min late. Re-quote, do not shift. |
| CLA-284 / CLA-586 [P] | Sportsbook prop prices lose to the Kalshi mid. The mid is the leg probability. |
| CLA-601 [P] | Template for this brief family (NFL-11). Steam is an identity alarm. The halftime table is the dominant live feature. |

## 3. Data

| Input | Rows | Window | Role |
|---|---:|---|---|
| `data/odds_api_historical/event_odds/sport=nba/kind=open` | 85 events | Dec 16–26 PT | Main `player_threes` about 24 h before tip (no game totals in the open) |
| `…/kind=close` | 85 events | same | `player_threes` plus `player_threes_alternate` about 5 min before tip; 10 books (FanDuel, Fanatics, Caesars, Bovada, DraftKings, BetRivers, BetMGM, BetOnline, MyBookie, Circa). **No Pinnacle.** |
| `CLA-606_scripts/oa_threes.jsonl` [M] | 1,088 player-events | same | No-vig consensus ladder P(threes ≥ k): median over books, median 9 books per player (p10: 4) |
| `CLA-232_scripts/legs232.jsonl` | 4,037 eligible threes legs | Dec 1–26 | Tracked legs (width < 5c, mid = (ask+bid)/2) and placed contracts (ask only), with `lz`, staleness fields, outcome |
| `CLA-606_scripts/half606.jsonl` [M] | 3,643 player-games | Nov 4 – Dec 25 | First- and second-half threes by zone from ESPN play-by-play, joined to as-of features from `CLA-142_scripts/feat142.jsonl` |
| `CLA-606_scripts/legs606_book.jsonl` [M] | 2,150 legs (1,729 tracked, 421 placed) | Dec 15–26 (7 slates with legs) | Legs joined to the close ladder and the open-to-close move |

Checks [M]:

- My re-implemented `lz` (`cla606_analysis.py`, `zone_index`) matches CLA-232's at **r = 0.9994** on 3,126 legs (mean absolute difference 0.0014). The definition: `lz = log(cs·idx_corner + (1−cs)·idx_atb)`, where `cs` is the player's last-20 corner share shrunk 20 attempts toward 0.276, and each `idx` is the opponent's as-of zone 3PA per FGA allowed relative to league.
- The halftime extract's makes match the box exactly on average (1.463 against 1.466 per player-game). A first run double-counted above-the-break attempts through a dictionary key clash; I fixed that before any number below.

Unless stated otherwise, SEs are clustered by team-game (`sd + opp`). The Odds API window has only seven slates, so the date-clustered SEs in `cla606_results.json` rest on 4–9 clusters for several cells. **Any cell with fewer than 10 clusters is marked unreadable.**

## 4. Results

### 4.1 Sportsbook consensus against the Kalshi mid (threes legs, Dec 15–26) [M]

| Set | n | Hit | Mid | Book | Brier mid | Brier book | Brier 50/50 | ΔBrier book − mid ×10⁴ |
|---|---:|---:|---:|---:|---:|---:|---:|---|
| All | 2,150 | .848 | .840 | .821 | .12173 | .12254 | .12170 | +8.1 ± 8.8 (date); +12.9 ± 8.1 (team-game, mid ≥ .80) |
| Tracked | 1,729 | .838 | .827 | .813 | .12792 | .12807 | .12779 | +1.6 ± 4.0 |
| Placed (ask) | 421 | .888 | .892 | .856 | .09631 | .09980 | .09673 | +34.9 ± 33.0 |
| Mid ≥ .85 | 1,148 | .920 | .906 | .880 | .07358 | .07545 | .07400 | +18.7 ± 11.8 |
| YES ≥ .85 | 304 | .911 | .894 | .891 | .08083 | .08194 | .08094 | +11.0 ± 15.1 |
| NO ≥ .85 | 844 | .923 | .910 | .876 | .07097 | .07312 | .07150 | +21.5 ± 12.4 |
| Mid ≥ .90 | 640 | .934 | .931 | .904 | .06131 | .06189 | .06119 | +5.7 ± 10.5 |

Gap bins (mid ≥ .80, team-game clusters):

| Gap | n | Hit − mid |
|---|---:|---|
| book below mid by 3c or more | 536 | −0.9 ± 1.6 |
| within 3c | 943 | +1.5 ± 1.4 |
| book above mid by 3c or more | 14 | unreadable |

Reading:

- The book never beats the mid, and the blend only ties it. This matches CLA-284.
- The book's low bias on NO ceilings (0.876 against 0.910 mid against 0.923 hit) is partly my flat 0.96 strip on one-sided alternate rungs. It is also the over-side favourite-longshot margin. Either way, **book disagreement is not a veto signal**: legs where the book sat 3c or more under the mid hit at their mid.

Does the zone already sit in either price? [M]

- corr(`lz`, book − mid) on YES legs = −0.026.
- corr(`lz`, open-to-close book move toward the leg) = 0.006 (585 legs).

Neither book nor Kalshi tilts toward high-allowance matchups, and nothing in the residuals says either should (§4.3).

### 4.2 Steam: open-to-close book move on the leg's rung [M]

`mv_leg` is the change in the books' no-vig P(over) at the main line from the ~24 h open to the ~5 min close, signed toward the leg. A main-line change counts as ±15 pp (a proxy). Mid ≥ .80, team-game clusters:

| Side | Move toward the leg | n (clusters) | Hit | Hit − mid |
|---|---|---:|---:|---|
| NO | against, 5 pp or more | 54 (22) | 53 of 54 | **+9.5 ± 1.9** |
| NO | flat (under 5 pp) | 667 (108) | — | +0.7 ± 1.4 |
| NO | with, 5 pp or more | 49 (24) | — | −6.5 ± 6.9 |
| YES | against, 5 pp or more | 11 (9) | — | unreadable |
| YES | flat | 338 | — | +1.0 ± 2.0 (date) |
| YES | with, 5 pp or more | 32 | — | +1.2 ± 5.4 (date) |

Facts about the NO-against cell [M]:

- 25 players and 6 slates. The leg sources are 15 placed and 39 tracked.
- Rungs 4+ and 5+ make up 46 of 54 legs.
- 27 of 54 are main-line changes, so the 15 pp proxy carries half the cell.
- Its contrast with flat NO legs is +8.8 ± 2.4 (z ≈ 3.7).
- Zone class does not split it: LO and HI both sit near +11–12, on 4–5 clusters each, unreadable.

Reading (hypothesis): when books push a shooter's over, Kalshi's high-rung NO ceilings cheapen more than the player's real tail moves. The opposite cell has the matching sign, though noisy. Together they suggest Kalshi over-reacts to prop steam, the mirror of CLA-594's "late moves do not pass through" in the NFL.

Three reasons this is a lead and not a rule:

1. One week of data.
2. The proxy move.
3. The tracker quote time against the book's close time is not aligned: the Kalshi mid may predate part of the move.

Registered as **F-606a**.

### 4.3 Zone class against the mid [M]

Book-joined window (Dec 15–26), mid ≥ .80, team-game clusters:

| Cell | n | Hit − mid | Hit − book |
|---|---:|---|---|
| YES HI (`lz ≥ +0.03`) | 123 | −5.2 ± 5.3 | −5.5 |
| YES LO (`lz ≤ −0.03`) | 104 | **+7.3 ± 3.2** | +6.7 |
| NO HI | 296 | −0.1 ± 2.3 | +3.4 |
| NO LO | 274 | −0.3 ± 2.5 | +3.1 |

Full panel (Dec 1–26), mid ≥ .80, date clusters:

| Source / side | LO | MID | HI |
|---|---|---|---|
| tracked YES | 136, +3.7 ± 3.2 | 233, +1.9 ± 2.2 | 148, +1.5 ± 2.0 |
| tracked NO | 461, −0.3 ± 2.0 | 629, +0.5 ± 1.2 | 391, +1.4 ± 1.9 |
| placed YES | 87, +2.1 ± 4.8 | 139, +1.7 ± 2.8 | 85, −1.3 ± 4.5 |
| placed NO | 112, +3.2 ± 1.1 | 209, +0.7 ± 1.4 | 136, −1.2 ± 1.5 |

Reading:

- No cell has the mechanism's sign at any strength. If high allowance helped YES floors, HI would be above LO, and it is the reverse in both windows.
- With a fresh zone state (opponent's last game 3 days ago or less), YES LO is +7.7 ± 1.9 (170 legs, z 4.0, §4.5). That repeats CLA-421's result that a LO veto drops winners.
- Hypothesis: the mid shades down players facing low-allowance defences a little too much. That would be **F-606b**: an anti-veto check, never a boost before a forward test.

### 4.4 Live in-game state [M]

**(a) Does the zone index improve a halftime update?** I fitted a walk-forward Poisson model of 2H makes:

- Inputs: log expected half attempts (pre-game rate × minutes / 2), log(1H 3PA + 0.5) and |halftime margin|/10, with or without `lz`.
- Split: train on slates before Dec 8 (1,967 player-games), test from Dec 8 (1,676 player-games, 97 games).
- Score: final threes ≥ k given the first-half makes.

| Rung | Legs still alive | ΔBrier (+lz − base) ×10⁴ |
|---|---:|---|
| 1+ | 882 | +0.49 ± 0.73 |
| 2+ | 1,366 | +0.09 ± 0.58 |
| 3+ | 1,569 | +0.32 ± 0.39 |

The `lz` coefficient is −0.13, the wrong sign. The base model is calibrated (rung 2+: mean p .262 against hit .269; 3+: .157 against .166).

**(b) Second-half attempts residual** against pre-game expectation, by zone class:

- LO −0.02 ± 0.04, MID +0.11 ± 0.04, HI +0.08 ± 0.05.
- The HI−LO gap is +0.10 attempts per player-half.
- Own-team 1H 3PA at least 3 above its season mean gives a 2H residual of +0.13 ± 0.06, against −0.03 ± 0.05 when 3 or more below. In-game volume persists weakly. This is descriptive, with an in-sample normaliser.

**(c) Real Kalshi threes legs at halftime** (2,159 tracked and placed legs at mid ≥ .80 joined to `half606`, team-game clusters):

| Cell | n | Hit | Hit − mid |
|---|---:|---:|---|
| YES, rung reached at half | 439 | 100% | +12.8 |
| YES, 0 makes at half | 175 | **64.6%** | −21.5 ± 5.0 |
| — of which HI zone / LO zone | 46 / 61 | 58.7% / 73.8% | −28.2 ± 10.3 / −12.2 ± 7.3 |
| — of which 1H 3PA ≥ 3 / ≤ 1 | 71 / 47 | 56.3% / 61.7% | −30.6 / −23.1 |
| NO, cold (under 50% of rung) | 1,300 | 95.5% | +6.0 ± 0.7 |
| NO, hot (50% of rung or more, not reached) | 209 | **68.9%** | −18.9 ± 3.8 |
| — of which HI / LO | 54 / 58 | 66.7% / 72.4% | −21.0 / −16.2 |

Reading:

- Halftime makes carry almost all the in-game information.
- Zone class does not rescue a cold YES floor. If anything, HI is worse.
- Attempts without makes do not rescue a floor either.

Because auto cash-out stays locked off, the live table matters for three things only:

1. In-game ticket entry, if Blaine ever asks for live tickets.
2. Post-mortem attribution: "volume never came" against "late collapse".
3. Not adding a live leg whose state cell sits below the 85% floor.

### 4.5 Injury news and zone-state staleness [M]

Fresh absence means a player with 20 or more minutes in his team's previous game on disk (within 4 days) is not in tonight's box. `vac3` is his share of the team's previous-game 3PA. Results use 2,780 legs, mid ≥ .80, date clusters:

| Cell | YES | NO |
|---|---|---|
| Own team `vac3 ≥ 0.15` | 85, +5.6 ± 3.6 | 211, −0.1 ± 3.0 |
| Own team no absence | 395, +2.8 ± 1.3 | 996, +1.6 ± 0.8 |
| Opponent lost a 20+ min player | 183, +2.3 ± 3.0 | 450, +1.3 ± 1.3 |
| Opponent intact | 364, +4.0 ± 1.5 | 912, +1.0 ± 1.2 |
| Opponent lost × HI zone | 71, −6.3 ± 6.2 | 158, −1.0 ± 2.6 |
| Opponent lost × LO zone | 43, unreadable (almost every leg hit) | 139, +2.9 ± 2.7 |

Zone-state staleness, from `d_opp` (days since the opponent's last game in the state):

| Side | Fresh (≤ 3 days) | Stale (≥ 6 days) |
|---|---|---|
| YES | 594, +2.1 ± 1.0 | 56, −1.8 ± 7.8 |
| NO | 1,492, +0.4 ± 1.0 | 63, −0.5 ± 5.9 |

The "missing opponent games on disk" field is ≥ 3 for 790 of 804 YES legs, because of the Nov 18–30 summary gap. Almost every zone state in December is built with holes. That is a data-quality fact, not a signal.

Reading: injury news does not interact with the zone index in any readable cell.

The one rule that follows comes from mechanism plus CLA-114: the zone index describes tonight's defence only if that defence's rotation is intact. When a 20+ minute player on either roster goes out fresh:

- the leg is re-quoted, because Kalshi reprices 10–20 minutes after the ESPN stamp;
- the zone tag is marked `ZONE_STATE_SUPERSEDED`;
- nothing is shifted.

## 5. Multiple testing

| Block | Looks |
|---|---:|
| 4.1 sets × (Brier, residual) and gap bins | 17 |
| Zone-in-price correlations | 2 |
| 4.2 steam cells, mid and book versions, plus team-game recompute and contrast | 22 |
| 4.3 zone cells (two windows, mid and book) | 24 |
| 4.4 live: ΔBrier, residual cells, reach cells (27, descriptive), leg cells | 45 |
| 4.5 injury and staleness | 34 |
| Parity and coverage checks | 4 |
| **Total** | **≈ 148** |

The Holm–Bonferroni bar at α = 0.05 with about 150 looks is |z| ≈ 3.6.

Two cells reach it nominally:

- the NO ceiling against steam contrast (z ≈ 3.7);
- YES LO with a fresh state (z 4.0).

Both are in-sample. Both rest on 20–22 clusters, where clustered SEs run optimistic. Neither has the mechanism's sign. Neither is promoted. Record this brief as **148 tested versions, 0 promotions**. NBA-05 now carries well over 400 looks across CLA-142, 232, 421, 513 and 606.

## 6. Specification: live, sharp and injury integration for NBA threes legs

### 6.1 Feature definitions (exact)

| Field | Definition | Source and timing |
|---|---|---|
| `lz` | `log(cs·ic + (1−cs)·ia)`, where `cs = (c3a_L20 + 20·0.276)/(c3a_L20 + ab3a_L20 + 20)` is the player's shrunk corner share, `ic = (D.c3a/D.fga)/(L.c3a/L.fga)` and `ia = (D.ab3a/D.fga)/(L.ab3a/L.fga)`. D is the opponent's allowed sums over all earlier games; L is league sums on earlier slates. Null if `D.fga < 200`. | ESPN play-by-play; corner `y ≤ 9`, heaves `y > 33` or `y < −8` dropped. `CLA-232_scripts/stage_b_asof_state.jq` |
| `zone_class` | HI if `lz ≥ +0.03`, LO if `lz ≤ −0.03`, else MID | — |
| `zone_state_last_game_days` | Days since the opponent's last game included in D | Stage B `d_opp` |
| `book_p_open`, `book_p_now` | Median over books of no-vig P(threes ≥ k): over/under pairs de-vigged multiplicatively; a one-sided over price × 0.96 (flag `one_sided`) | Odds API `/v4/sports/basketball_nba/events/{id}/odds`, markets `player_threes,player_threes_alternate` |
| `mv_leg` | `book_p_now − book_p_open`, signed toward the leg (YES +, NO −) | Same |
| `nbk` | Books quoting the player | Same; require ≥ 4 |
| `book_mlu` | Latest `market_last_update` among those books | Same |
| `itt_move_pool` | Team implied total now minus at pool build, from consensus main spread and total | Featured `spreads,totals` |
| `fresh_out_minutes[team]` | Sum of previous-game minutes of players with ≥ 20 min who are OUT / INACTIVE tonight | Official NBA report edition or ESPN injuries, with snapshot time |
| `q_minutes_team[team]` | Same sum for players listed QUESTIONABLE / GTD | Same |
| `final_report_in_window` | An official report edition stamped inside T-90 has been read | `preplacement_gate.py:3341-3342` (BP-85 constants, re-read 2026-12-28) |
| `m1`, `a1` | First-half threes made and attempted | ESPN play-by-play or the Kalshi live tape at the end of Q2 |
| `quote_age_s` | now − Kalshi orderbook fetch time | `kq.req` GET only |

### 6.2 Timing and polling (Odds API 5M plan)

Cost rule (from `research/FREE_ODDS_SOURCES.md:241`, not re-verified): markets × region groups per call, with one group per ten named books. Two threes markets cost 2 credits per event call. A typical NBA slate has about 10 games.

| Window (PT) | Featured lines | Threes props (per event) | Credits per slate |
|---|---|---|---|
| Morning (open capture, about T-10 h) | 1 whole-slate call | 1 call | 2 + 20 |
| T-6 h, T-3 h | 1 whole-slate call each | 1 call each | 4 + 40 |
| T-90 to tip (after the official report editions) | every 10 min | at T-90, T-60, T-30, T-10 | 18 + 80 |
| In game | none | none (the Kalshi tape is the live source) | 0 |
| **Total** | | | **≈ 165** |

That total is a negligible share of 5,000,000 a month, so freshness binds, not cost. The market reference describes prop markets updating at about one-minute intervals (unverified). **Pinnacle does not appear in the NBA prop archive**, so "sharp" here means a 4–10 book retail consensus with Circa occasionally present.

Injury timing:

- Official NBA report editions run through the afternoon. The decisive ones are inside T-90.
- Kalshi teammate mids finish moving 10–20 minutes after an ESPN stamp (CLA-114). Wait 20 minutes after any new Out on either roster before taking a quote as settled.

### 6.3 Gate rules (fail-closed; pre-registered)

| Rule | Trigger | Action | Why |
|---|---|---|---|
| R0 staleness | Kalshi quote > 60 s old or missing a bid; OR book `market_last_update` > 30 min old; OR injury snapshot > 90 min old (pre-game) | HOLD | The mid is the leg probability only when fresh. 30/90 match `research/preflight/prebet_audit.py:67,70`. Use those shared constants, not per-topic ones. |
| R1 unresolved Questionable | `q_minutes_team ≥ 20` on either roster AND NOT `final_report_in_window` | HOLD until the T-90 edition, then re-evaluate | A GTD rotation player changes both usage and the opponent's defence. Our archive sees news a median 21 min late. |
| R2 fresh absence | `fresh_out_minutes ≥ 20` on either roster | REQUOTE once 20 min have passed since the stamp; tag `ZONE_STATE_SUPERSEDED` | §4.5: no shift is supported. CLA-114: re-quote beats shifting. |
| R3 steam | `abs(mv_leg) ≥ 0.05` since pool build, OR `abs(itt_move_pool) ≥ 1.5` | REQUOTE (no shift). For NO with `mv_leg ≤ −0.05`, tag `F606A_CEILING_AGAINST_STEAM` (shadow) | §4.1–4.2: the book never beats the mid. Steam-against NO legs out-hit their mid in one week. |
| R4 zone tags | Always | TAG `NBA05_ZONE_{HI,MID,LO}`, plus `ZONE_STATE_STALE` if `zone_state_last_game_days > 6` | §4.3: never a veto. LO-zone YES floors beat their mid. |
| R5 live state | In-game leg only | Look up the §4.4(c) cell. If the cell's hit rate is under 0.85, HOLD. Never auto cash-out. | §4.4. `LIVE_ENABLED` is never created. |

No rule raises a probability, and no rule moves a stake. Tags only break ties at equal mid (± 1c): prefer a different player over a tagged one.

### 6.4 Pseudocode

```
for leg in pool where series in {KXNBA3PT, KXNBA3PTPROT}:
    g = ctx[leg.game]
    if stale(leg.quote, 60s) or stale(g.book_mlu, 30m) or (pregame and stale(g.injury_ts, 90m)): HOLD; continue
    if pregame and max(g.q_minutes[team], g.q_minutes[opp]) >= 20 and not g.final_report_in_window: HOLD; continue
    if max(g.fresh_out[team], g.fresh_out[opp]) >= 20: REQUOTE after stamp+20m; tag ZONE_STATE_SUPERSEDED
    if abs(signed(book_p_now - book_p_open, leg.side)) >= 0.05 or abs(g.itt_move_pool[team]) >= 1.5: REQUOTE
    tag NBA05_ZONE_<class>; if zone_state_last_game_days > 6: tag ZONE_STATE_STALE
    if in_game: p_cell = LIVE_TABLE[cell(leg.side, m1, k)]; if p_cell < 0.85: HOLD
    rank key = (-fresh_mid, n_tags)          # tags only break ties
    write shadow row (schema cla606.nba05_live.v1); never touch the live pool
```

Prototype: `CLA-606_scripts/nba05_live_gate.py` (`evaluate_leg`). Its **self-test was executed and passes 7 of 7** fixture cases:

- tag-only pass;
- stale quote → HOLD;
- stale sharp + GTD + fresh absence + team-total steam → HOLD;
- NO ceiling against steam → REQUOTE + F-606a tag;
- live zero-at-half YES → HOLD at 0.646;
- cold live NO with a stale zone state → TAG;
- hot live NO → HOLD at 0.689.

It has not been run on a live pool, and should not be until Blaine approves a shadow path.

### 6.5 Shadow-output schema `cla606.nba05_live.v1` (one JSON line per threes leg evaluated)

| Field | Type | Note |
|---|---|---|
| `schema`, `ts_utc` | str | — |
| `ticker`, `side`, `k`, `player_id` (ESPN id), `team`, `opp`, `game` | — | Kalshi codes GSW/NYK/SAS/UTA/NOP/WAS map to ESPN GS/NY/SA/UTAH/NO/WSH (CLA-421 trap) |
| `mid`, `ask`, `quote_age_s` | float | GET only |
| `sharp_age_min`, `injury_age_min` | float | R0 |
| `lz`, `zone_class`, `zone_state_last_game_days` | float/str/int | R4 |
| `book_p_open`, `book_p_now` | float | R3 |
| `in_game`, `m1`, `p_live_table` | bool/int/float | R5 |
| `action` | `PASS` / `TAG` / `REQUOTE` / `HOLD` | — |
| `reasons`, `tags` | list[str] | — |
| `promoted` (always false), `p_shift` (always 0), `stake_delta_usd` (always 0.00) | — | Safety invariants asserted in the self-test |
| Post-game: `y`, `final_threes`, `m1`, `a2`, `miss_cause` (`VOLUME` / `ACCURACY` / `MINUTES` / `LATE_COLLAPSE`) | — | Filled by the grader, using CLA-421's failure-cause tag |

Write to `research/claude_architect/reports/CLA-606_scripts/shadow/`, or to a path Blaine approves.

## 7. Impact by objective

### 7.1 Protected star floors (Kalshi, `*PROT` YES)

- The zone index does not move 90%+ threes floors in any window (§4.3), and the fresh-state LO cell runs the wrong way. **Do not veto LO-zone floors.**
- `*PROT` YES stays at 96c+ per the standing class rules (CLA-276/296).
- R0–R2 apply to every protected floor. The re-quote after fresh news is the only change that touches them.
- Same-player threes × points stacks correlate +0.31 (CLA-326). Keep one per player per ticket.

### 7.2 Right-tail breakouts

- High-allowance matchups do not produce more right-tail threes: the 3+/4+ reach cells show no gradient (§4.4b).
- The only right-tail-relevant signal here is market-side (F-606a). Over-steam on a shooter cheapens his high NO ceilings beyond his real tail.
- For Sora's backlog, the mirror is: are YES breakout rungs (4+, 5+) overpriced after over-steam? That needs the same forward data.

### 7.3 Independent tail-total and spread boosters

- NBA-05 has no totals signal: CLA-142 was null against the close, and zone weighting equals a flat index.
- R3's team-total steam re-quote should also apply to any NBA tail-total booster on that game (`research/live_snipe/tail_total_boosters.py`). That is a cross-reference, not a change.
- Threes legs are independent across players (CLA-326), so a threes NO ceiling does not conflict with a game tail-total NO in a measurable way.

### 7.4 Dabble (exactly 16 legs)

- Use the tags only to break ties while filling 16. Never pad and never drop below 16.
- On NBA-heavy slates, finalise after the T-90 report editions (R1), the same discipline as the NHL goalie wait.
- Transfers to other core sports:
  - R0, R1 and R3 carry over directly: NHL goalie confirmation, MLB lineups, NFL inactives.
  - NBA-05's zone index itself does not transfer (CLA-513 closed NFL, NCAAB and NCAAF).
  - The NHL defencemen point-shot lead stays shadow-only, and Kalshi has no NHL SOG venue.

### 7.5 Combo multiplier efficiency

- No rule changes a price, so multipliers are unchanged.
- The efficiency gain is avoiding stale quotes. After a fresh absence or a 5 pp steam, a leg priced on the pre-news quote carries a probability that no longer exists.
- If the safer rung is at its exposure cap, switch players. An R3 or R4 tie-break also switches players, never rungs.

### 7.6 Pre-bet and post-mortem auditing

The immutable pre-bet snapshot should store:

- `book_p_open`, `book_p_now`, `nbk`, `book_mlu`;
- `fresh_out_minutes`, `q_minutes_team`, `final_report_in_window`;
- `lz`, `zone_class`, `zone_state_last_game_days`;
- the R0–R5 actions.

The grader adds `m1`, `a2` and `miss_cause`. The halftime split separates "volume never came" from "late collapse" without play-by-play guesswork. Never use `--skip-audit`.

## 8. Promotion criteria (all required; Maya's gates)

1. **Forward only, against the fresh Kalshi mid**, on slates after Blaine lifts the research-only hold. The Dec 27+ holdout stays sealed.
2. **F-606a** (NO ceiling against steam):
   - at least 150 graded NO threes ceilings at mid ≥ .85 with `mv_leg ≤ −0.05`, across at least 40 team-games and 12 slates;
   - hit − mid ≥ +3 pp at team-game clustered **t ≥ 3.0**;
   - the flat-move control within ±1 pp of its mid;
   - the Kalshi quote stamped after the book snapshot it is compared to.
3. **F-606b** (LO-zone YES floors above mid):
   - at least 300 graded YES threes floors at mid ≥ .85 in the LO class with a fresh state;
   - hit − mid ≥ +2 pp at t ≥ 3.0.
   - Even if it passes, the only allowed use is "do not veto". A boost needs a separate Blaine sign-off.
4. Paper-test on single contracts first. No parlay or Dabble use before Blaine says yes. Log each version in the multiple-testing ledger (this brief: 148 looks).
5. R0–R3 are safety rules: they hold or re-quote and never re-price. They may go to Blaine as gate hardening without the edge bar, as one shared constant set across topics.
6. **Sunset:** if F-606a or F-606b is not met by 2027-02-28, retire its tag. If R4's zone tags show |hit − mid| under 1 pp by zone class across 1,000 forward legs, retire NBA-05 from the live layer entirely.

## 9. Limitations

- **One week of sportsbook data.** 85 events and seven slates with legs. Cells with fewer than 10 clusters are unreadable.
- **Coarse open-to-close move.** The open is about 24 h before tip and carries the main line only. The move is a proxy (±15 pp per line change), and intermediate snapshots do not exist, so steam timing inside the day cannot be measured.
- **Tracker quote time not aligned with the book close.** Kalshi tracked mids are the tracker's pre-tip quotes, and I did not align their timestamps to the book's close. A mid captured before part of the steam would inflate F-606a.
- **Book bias from the one-sided margin strip.** The flat 0.96 factor biases the book low on NO ceilings. A better de-vig (power or Shin on full ladders) might narrow the Brier gap, but CLA-188/281 already showed that tight mids beat de-vig arms.
- **Absences are inferred from the box.** A player missing from tonight's box with ≥ 20 min last game is treated as out. ESPN lists only dressed players (CLA-058). Game gaps on disk (Nov 18–30, Dec 22, 23, 26) make some "previous games" unavailable, and those rows are dropped.
- **Halftime state from play-by-play, not the live tape.** The live table comes from ESPN play-by-play after the fact. The Kalshi live tape samples every 45 s or so, so a live implementation must check its own staleness (CLA-124 stale-score trap).
- **Runner allowed Python this session.** Every number was produced by the scripts in `CLA-606_scripts/` and two inline `jq` passes, quoted in §4.2 and §4.4(c) and summarised in the README.

## 10. Files

All under `research/claude_architect/reports/CLA-606_scripts/`:

- `README.md`: run order, traps.
- `probe_oddsapi.py`, `extract_oddsapi_nba.py`: Odds API parquet probe and extract. Outputs `oa_markets.json`, `oa_games.jsonl`, `oa_threes.jsonl`.
- `cla606_analysis.py`: all §4 tables except the two jq passes. Outputs `cla606_results.json`, `half606.jsonl`, `legs606_book.jsonl`, logs `run1.log` (pre-fix) and `run2.log`.
- `nba05_live_gate.py`: shadow gate prototype, schema `cla606.nba05_live.v1`, `--selftest` (executed, PASS).

Reference state: `research/live_snipe/preplacement_gate.py` lines 160, 349–350 and 3341–3342, and `research/preflight/prebet_audit.py` lines 67 and 70, as read at about 05:10 PT on 2026-12-28.
