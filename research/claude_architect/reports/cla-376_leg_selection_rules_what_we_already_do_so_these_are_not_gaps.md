# CLA-376 — Leg-Selection Rules: "What we ALREADY do (so these are NOT gaps)"

Claude Architect, Worker 2. Written 2026-12-27 (PT), evening. Research and specification only. I placed no bets, sent or accepted no RFQs, opened no SQLite database, edited no production code, restarted nothing, and did not commit or push. I read no result for any game on Dec 27 or later. The Dec 27–28 pool snapshot in section 6 is used for its pre-game quotes only. Under the 12:36 PM PT hold in `CLAUDE.md`, nothing here goes live until Blaine has seen it and said yes.

Reference input: `research/discovery/external_models_gap_audit_2026-12-23.md`, lines 5–19: a 12-row table of external ideas the audit says we already cover. Predecessors on the same table: CLA-188 (walk-forward validation) and CLA-278 (shadow prototype). This brief turns each row into leg-selection rules for Kalshi protected combos (100x, 250x, 500x, 1000x) and Dabble 16-leg slips, and checks the rules against placed tickets.

---

## 1. Verdict

"Already covered" is true of the research and false of the tickets. Each of the 12 rows has been studied, and each one implies a leg rule. On the 162 placed Kalshi tickets (Nov 30–Dec 25), only **9** met all five of the rules those studies imply. Those 9 had 0.39 fewer misses than their asks implied. The other 153 had **+0.67** misses more than their asks implied. In this brief, "excess misses" means realised misses minus the misses implied by the asks. The gap at the 9 tickets comes from two dates and proves nothing on its own. The breakdown by leg class, which does not depend on those 9 tickets, points the same way.

What the fresh tests show:

| # | Test (new in this brief unless marked) | Sample | Result |
|---|---|---|---|
| 1 | Per-class excess misses on placed tickets | 162 tickets, avg 34–42 legs | +0.61 excess misses per ticket. Protected YES floors (`*PROT`) under 96c account for **0.26**. Standard-series YES props add 0.15, game-total YES 0.14, NCAAB legs 0.14 (these groups overlap). The 30 tickets holding `*PROT` YES legs under 96c carried 20.5 such legs each and lost **1.42 misses** to them |
| 2 | Miss dependence by game vs by entity | 3,538 unique placed legs | Misses cluster by **entity**. An entity is one player, or one team's line ladder, in one game. Dispersion D = 1.67 by entity and 1.88 by game, against 1.02–1.03 for random groups of the same size. Once each entity is cut to one leg, D across entities in the same game is **1.11**, close to independent. The exception is NHL at **1.36** (58 games): a shadow lead, not a rule |
| 3 | Drift veto, walk-forward (audit row 7, Kalman / EWMA) | 9,915 tight 85c+ tracked legs, 16 forward dates | Vetoing a sport-and-market-family cell whose mid gap over the last 5 slate dates is −2 pp or worse **fails**. Flagged cells hit **+1.0 pp** over the mid on the next date (1,141 legs); unflagged cells +0.2 pp. They bounced back rather than kept sliding. **Reject** the veto; the monitor is a display only |
| 4 | Side bias (audit row 11) | 13,502 tight 85c+ tracked legs | No stable YES-vs-NO tilt. Gaps against the mid in the test window: YES −0.3 / −0.7 / +0.4 pp in the 85–90 / 90–95 / 95+ bands, NO −0.1 / +0.3 / +0.4. Replicates CLA-188 |
| 5 | Model as a selector (audit rows 6 and 8: simulators, matchup and minutes models) | 4,567 tight 85c+ tracked legs, Dec 17–26 | When `cal_p` is 5 pp or more above the mid, legs hit 88.2% against a mid of 89.5% and a model of 96.6%. When it is 5 pp or more below, they hit 92.3% against a mid of 92.3%. The model never selects. Replicates CLA-369 |
| 6 | Width (audit rows 3 and 10: steam/stale quotes, maker vs taker) | 13,777 tracked legs, mid 85c+ | Quotes 2c wide or tighter hit within 0.6 pp of the mid in all three windows. In the test window, quotes 3–5c wide hit 1.3 pp under the mid and 3.0 pp under the ask |
| 7 | Ticket efficiency from the half-spread (new arithmetic) | — | A ticket's win probability is `F^-(1+r̄)`, where F is the fair multiple at the ask and r̄ is the mean drag ratio (section 5.1). On the Dec 27–28 snapshot, a 99c `*PROT` floor quoted 4c wide has **r = 2.0**: it costs twice as much in win probability as it adds in multiple. A 93c NFL total NO quoted 1c wide has r = 0.07. Ranking by r, not by price, is the single biggest efficiency lever these rows imply |

**Rules, in one line each.** Section 5 gives the full table.

1. **Probability = mid** of a two-sided quote 5c wide or tighter. Use no devig, no model blend and no side tilt. With no Kalshi quote (Dabble), use the power-devig median across books. *(Rows 1, 2, 11.)*
2. **Admit on the mid ≥ 0.85.** Anchor legs need mid ≥ 0.90 and width ≤ 2c. Any width ≥ 6c is a veto. *(Rows 1, 3, 10.)*
3. **`*PROT` YES player floors only at an ask of 96c or more.** If the safest rung fails this or is capped, switch to a different player; never drop to a tighter rung. YES props on standard series are vetoed, and so are player NO ceilings. *(Standing orders; row 12 audit.)*
4. **One leg per entity per ticket.** Entity = game + team or player code. On NHL, at most 3 entities per game (shadow). *(Row 5, copulas and game script.)*
5. **Fill by ascending drag ratio r** until the rung's fair multiple is reached. If the admitted pool cannot reach it, report CAPACITY_SHORT and build nothing. *(Rows 10, 12.)*
6. **Tail-total boosters:** game-total NO legs on tight quotes only. An NHL NO-Over leg counts as a 90%+ leg only from a mid of 0.93, and only after starting goalies are confirmed. Game-total YES legs are not admitted as boosters. *(Rows 4, 9.)*
7. **Dabble 16:** exactly 16 legs, ranked by power-devig no-vig probability, one per entity. NHL legs wait for the goalie reports (about 2:30 PM PT). *(Rows 1, 2, 5, 9.)*
8. **No model veto, no drift veto, no steam feature, no copula repricing.** These rows are covered and studied, and none of them moves leg accuracy beyond the mid. *(Rows 5–8.)*

No rule here makes these tickets profitable. At a 100x posted rung with tight quotes (r̄ = 0.1), a $5 ticket returns about **$2.18** in expectation and wins about 0.44% of the time. The rules raise the chance of winning and cut the leak at each rung (section 5.4); they do not create an edge.

---

## 2. How the heading becomes rules

The heading is a table. Each row says "external idea X: we already do it (study IDs)". For a leg-selection brief, the useful question per row is: **what does the studied idea tell a builder to admit, veto, cap or rank, and is the live ticket stream obeying it?**

| # | Audit row | What the studies found (cited) | Leg rule it implies | Rule ID |
|---|---|---|---|---|
| 1 | Shin / power / additive devig | For two outcomes the mid is the additive devig and also the Shin devig. It is calibrated within 0.3 pp at 90c+ (CLA-188, 11,428 legs). Live code still uses the proportional devig, the worst of the four (`prewarm_pool.py:622`) | Leg probability = mid. With no quote, use power devig | R1 |
| 2 | Sharp/fresh-book consensus weighting | Weighting by freshness nets to zero walk-forward (CLA-191) | Median across books; no weighting | R1b |
| 3 | Steam / stale quotes | Four NO EDGE studies. A line move passes through to tail legs one for one (CLA-113). Wide quotes under-hit (CLA-125, CLA-363, test 6 here) | Width veto at 6c. Re-quote at build time | V1, V2 |
| 4 | NB2 / ZIP tails, market dispersion | The live normal tail over-states NHL NO-Over ceilings by 4.8 pp (CLA-278) and MLB ceilings by 2.5 pp (CLA-188) | Price tail boosters at the mid. NHL NO-Over counts as 90%+ only from 0.93. The MLB count-shape engine waits for the season | B1–B3 |
| 5 | Copulas / game script | No copula beats one leg per game (CLA-104, CLA-087). Dependence lives per entity (CLA-362, test 2 here) | One leg per entity; NHL ≤ 3 entities per game (shadow) | I1, I2 |
| 6 | Possession / Monte Carlo sims | FBQ-367 NO EDGE; FBQ-421 has no result | Model is logged and never selects | R3 |
| 7 | Kalman / state-space | FBQ-305 has no result. The filter recovers 8% of the Brier gap (CLA-188). The drift veto fails (test 3) | No drift veto; display only | — |
| 8 | Defence vs position, minutes, usage | NO EDGE beyond the market (FBQ-166/172/177/393). Kalshi lags ESPN injury news by 10–20 min (CLA-114) | Model logged only. Injury status re-checked at build | R3, V5 |
| 9 | NHL goalie SV% / backup, xG | Starter prior predicts 5+ goals against, not 10+ totals (CLA-189). xG fails on tail totals (CLA-120) | NHL legs held until starting goalies are confirmed; no xG selector | V6 |
| 10 | Maker vs taker, fee bands | Taker stays the execution of record (SLQ-026). The half-spread is a per-leg cost (CLA-295) | Rank by drag ratio r; prefer width ≤ 2c | E1 |
| 11 | Kalshi favourite-longshot bias / longshot NO | No stable side gap (CLA-188, test 4 here) | No side tilt | — |
| 12 | 5-gate risk engine | `placer_gate.py` and `prebet_audit.py` exist. The audit's 7 pp model-vs-sharp block removes 27% of legs with no hit-rate difference (CLA-278) | Lint on the rules above, plus a capacity gate. Drop the model-disagreement block as a selector | L1, C1 |

Standing orders add four rules that do not come from the table: `*PROT` on every YES prop at an ask of 96c or more (P1), no player NO-ceiling traps (V3), no NCAAB on live Kalshi tickets (V4), and exactly 16 Dabble legs (D1).

---

## 3. Data, split and tooling

| Source | Rows | Dates | Used for |
|---|---|---|---|
| `CLA-361_scripts/tickets.jsonl` | 162 placed Kalshi tickets; 5,784 leg instances; 3,538 unique legs with an ask | Nov 30–Dec 25 (16 dates) | Tests 1, 2; class gaps (4.4); compliance (4.5) |
| `CLA-274_scripts/panel_trk26.jsonl` | 26,977 graded tracked legs (NBA 12,886; NCAAB 11,919; NHL 2,172); last pre-game bid and ask, `cal_p`, result | Dec 3–26 (21 dates) | Tests 3–6 |
| `CLA-374_scripts/d_pool_dec28.jsonl` | 46-leg pool snapshot (quotes only) | Games of Dec 27–28 | Worked examples |
| Earlier reports (cited by ID) | — | — | Numbers not re-run here |

- **Split.** Train Dec 3–16, test Dec 17–25, holdout Dec 26, the same split as CLA-369. The drift veto (test 3) is walk-forward by construction: each date is scored with a flag built only from the 5 slate dates before it. Results for Dec 27 onward stay sealed.
- **Tight** = own-side ask minus bid of 5c or less, with a bid above zero. **Mid** m = (ask + bid) / 2.
- **Gap** = hit rate minus stated probability, in pp. Negative means the stated number was too high.
- **Dispersion D** = Σ_groups (misses − expected misses)² / Σ_groups Σ a(1−a), with expected misses taken at the ask. Under independence and calibration, D ≈ 1. Its rough null SE is √(2/G) for G groups. I also built a null by cutting legs into pseudo-random groups within each date, which keeps date effects and miscalibration (P3 in the README).
- **Placed legs are the builder's picks,** not a random draw. Class gaps on them mix price error with selection.
- **Tools.** `python3` was refused in this runner. Every number comes from the inline `jq` programs P1–P10 in `CLA-376_scripts/README.md`, which also gives check values. The Python prototype has **not been executed**.
- **Scope.** NBA, NFL, NHL, NCAAB, NCAAF and MLB only. The ticket file labels NCAAB `cbb`.

---

## 4. Results

### 4.1 Leg probability: mid vs ask, by side and band (tracked legs, tight, mid 85c+)

| Window | Side | 85–90 n / gap vs mid | 90–95 n / gap | 95+ n / gap | Brier, mid vs ask (90–95) |
|---|---|---|---|---|---|
| Train | YES | 1,051 / +0.9 | 1,089 / −0.4 | 366 / +1.6 | 0.07657 vs 0.07687 |
| Train | NO | 2,330 / +0.6 | 2,510 / −0.3 | 1,589 / +0.1 | 0.07381 vs 0.07395 |
| Test | YES | 506 / −0.3 | 537 / −0.7 | 189 / +0.4 | 0.07835 vs 0.07842 |
| Test | NO | 932 / −0.1 | 1,092 / +0.3 | 736 / +0.4 | 0.06897 vs 0.06916 |
| Holdout | YES | 67 / −3.7 | 61 / −0.3 | 6 / +3.8 | 0.07451 vs 0.07436 |
| Holdout | NO | 178 / +2.4 | 196 / +2.6 | 67 / −0.5 | 0.04895 vs 0.04838 |

By sport and family over all dates, the mid gap ranges from −0.4 pp (NCAAB totals) to +1.2 pp (NBA threes, NCAAB moneylines). The ask gap runs about 0.9 pp lower in every cell. The mid is the leg probability (R1). The one-date holdout is noisy in both directions and gives no reason for a side tilt.

### 4.2 Drift veto (audit row 7), walk-forward

Cell = sport × market family (8 cells). For each date from the sixth slate date on, a cell is flagged if its legs over the previous 5 slate dates (at least 100 legs) hit 2 pp or more under their mids.

| | Cell-dates | Legs on the scored date | Trailing gap | Gap on the scored date |
|---|---|---|---|---|
| Flagged | 8 (7 dates) | 1,141 | −2.3 pp | **+1.0 pp** |
| Not flagged | 81 (16 dates) | 8,774 | +0.3 pp | +0.2 pp |

Flagged cells bounced back. A veto on this flag would have removed legs that went on to hit above their mids. This is one tested version, and it is rejected. CLA-369 reached the same conclusion from day-to-day SDs (2.1 pp with no level bias).

### 4.3 Where dependence lives (audit row 5)

Unique placed legs with an ask: 3,538.

| Grouping | Groups (≥ 2 legs) | Legs | Misses / expected at ask | D | Null D | Rough z vs null |
|---|---|---|---|---|---|---|
| Same game, all legs | 329 | 3,510 | 522 / 499.7 | **1.88** | 1.02 (groups of 11) | ≈ 11 |
| Same entity | 827 | 2,369 | 371 / 332.6 | **1.67** | 1.03 (groups of 3) | ≈ 13 |
| Same game, one leg per entity | 307 | 1,946 | 237 / 244 | **1.11** | 1.02 | ≈ 1.1 |

Same game, one leg per entity, by sport:

| Sport | Games | Legs | D |
|---|---|---|---|
| NBA | 97 | 938 | 0.95 |
| NCAAB | 142 | 317 | 1.02 |
| NFL | 10 | 82 | 1.02 |
| NHL | 58 | 609 | **1.36** (rough z ≈ 1.8) |

Reading:

- Almost all of the clustering is **within an entity**: nested rungs of one ladder, several stats of one player, or a team's spread and team total. That is exactly what tickets stack. On average, a placed ticket carried **3.4 legs beyond one per entity**, and 66 of 162 tickets stacked at least once.
- Across different entities in the same game, NBA, NCAAB and NFL legs behave as independent. One leg per game is therefore not required. One leg per entity is.
- NHL keeps some dependence across entities, which fits a game script driven by goals: spreads, team totals and player points in a low-scoring game move together. With only 58 games this is a lead, so the NHL cap is a shadow rule (I2).

### 4.4 Placed legs by class and ask band (unique legs)

| Class | < 90c n / hit / ask | 90–95c n / hit / ask | 96c+ n / hit / ask |
|---|---|---|---|
| `*PROT` YES floor | 183 / 76.0 / 82.7 (**−6.8**) | 113 / 85.0 / 92.2 (**−7.3**) | 7 / 100 / 96.1 |
| Standard YES prop | 406 / 79.8 / 77.8 | 227 / 90.7 / 91.9 | 9 / 88.9 / 96.6 |
| Player NO | 976 / 83.2 / 82.6 | 717 / 91.9 / 92.2 | 35 / 91.4 / 96.5 (−5.1) |
| Tail-total NO | 288 / 82.3 / 83.0 | 180 / 93.3 / 92.2 (+1.1) | 10 / 100 / 96.3 |
| Game-total YES | 173 / 75.7 / 80.0 (−4.3) | 93 / 86.0 / 92.6 (**−6.5**) | 2 / 100 / 96.0 |
| Team YES | 87 / 78.2 / 76.1 | 26 / 96.2 / 92.1 | 6 / 100 / 96.7 |

`*PROT` YES under 96c remains the worst leg class on any ticket (CLA-269, 297, 359, 369 found the same). At 90–95c its efficiency is κ = 85.0 / 92.2 = 0.922. That gives a drag ratio of r ≈ 1.0, so the leg costs as much in win probability as it adds in multiple. Game-total YES at 90–95c is nearly as bad and is not a booster. Tail-total NO is the one booster class running at or above its ask.

### 4.5 Ticket compliance with the rules the "already done" rows imply

Five checks per ticket: no `*PROT` YES under 96c (P1), no standard-series YES prop (P1), no NCAAB leg (V4), no game-total YES (B2), and no second leg on any entity (I1).

| | Tickets | Expected misses at ask | Excess misses (realised − expected) |
|---|---|---|---|
| All five rules met | 9 (Dec 16–17 only) | 4.72 | **−0.39** |
| At least one rule broken | 153 | 4.96 | **+0.67** |
| Holding `*PROT` YES under 96c | 30 (Dec 21–25) | — | +1.67 total, of which +1.42 from those legs |

How often each rule was broken: a standard-series YES prop on 91 tickets, an NCAAB leg on 93, a game-total YES on 84, an entity stack on 66, and a `*PROT` YES under 96c on 30.

On a ticket with about 5 expected misses, P(zero misses) behaves roughly like e^(−expected misses). So each excess miss multiplies the win probability by about 0.37. The average +0.61 excess across all tickets is a factor of about **0.54**, and the +1.67 on the 30 tickets holding `*PROT` YES under 96c is a factor of about **0.19**.

The 9 compliant tickets come from two dates. Their −0.39 cannot be separated from those dates, and I do not use it as evidence. The per-class rows in 4.4 carry the case.

---

## 5. The rules

### 5.1 Feature definitions

| Feature | Definition |
|---|---|
| `a`, `b` | Own-side Kalshi ask and bid at build time: the last pre-game quote, re-fetched within 5 minutes of building |
| `w` | `a − b`, in dollars |
| `m` = `p_leg` | `(a + b)/2` when `b > 0` and `w ≤ 0.05`. Otherwise, for Dabble only: the median of power-devig probabilities across book pairs. Otherwise none |
| `entity` | `game_code + "|" + third ticker segment with trailing digits removed` (see README). One player, or one team's line ladder, per game. A game total maps to `game|` |
| `κ` (efficiency) | `m / a` |
| `r` (drag ratio) | `ln κ / ln a`. The share of a leg's log-multiple that it hands back in win probability. Ticket win probability = `F^-(1+r̄)`, with `r̄` the mean of r weighted by each leg's `−ln a` |
| `F` (fair multiple) | `1 / Π a` over the ticket's legs |
| `F_need(rung)` | Fair multiple needed to post a rung (CLA-369, 223 fills): 100x → 140, 250x → 400, 500x → 1,000, 1000x → 3,000 (cap-dominated; no fill posted above 1,429x) |
| `tier` | ANCHOR if `m ≥ 0.90` and `w ≤ 0.02`; CORE if `m ≥ 0.85` and `w ≤ 0.05` |
| `wave_share(leg)` | Share of the wave's tickets that already hold this exact ticker |

### 5.2 Rule table (thresholds fixed before any shadow data)

| ID | Type | Rule | Evidence |
|---|---|---|---|
| R1 | Probability | `p_leg = m`; Dabble uses the power-devig median; proportional devig is never used | 4.1; CLA-188, 278 |
| R3 | Probability | `cal_p` and any simulator or matchup output is logged, never used to rank, admit or veto | Test 5; CLA-369 |
| A1 | Admission | `m ≥ 0.85` (CORE); anchors `m ≥ 0.90` and `w ≤ 0.02` | 4.1; CLA-357 (85–94c band) |
| V1 | Veto | `w ≥ 0.06` | Test 6; CLA-125, 363 |
| V2 | Veto | Quote older than 5 minutes at build → re-fetch; if the mid moves 3c or more on re-fetch, re-run admission | CLA-113, 268 |
| P1 | Veto | A YES player prop is admitted only on a `*PROT` series at `a ≥ 0.96` (standard-series YES → `VETO_YES_PROP_NOT_PROT`; `*PROT` under 96c → `VETO_PROT_LT96`) | 4.4; CLA-369 (85 of 85 at 96c+) |
| P2 | Switch rule | If the safest admitted rung of a player is capped or vetoed, skip the player; never take a tighter rung of the same player | Standing order; CLA-305, 306 |
| V3 | Veto | Player NO ceilings are not admitted on live tickets (standing order: no player NO-ceiling traps) | 4.4 (96c+ −5.1 pp) |
| V4 | Veto | NCAAB on live Kalshi tickets | Standing order |
| V5 | Veto | Player listed OUT, doubtful or questionable at build, or status changed within 20 minutes of build | CLA-114 |
| V6 | Hold | NHL legs wait until both starting goalies are confirmed (about 2:30 PM PT) | Standing order; CLA-189 |
| B1 | Booster | Tail-total and alt-spread boosters: game-total NO or spread NO legs with `m ≥ 0.90`, `w ≤ 0.02`, at most one booster per game | 4.4; CLA-364 |
| B2 | Veto | Game-total YES legs are not boosters | 4.4 (90–95c −6.5 pp) |
| B3 | Booster | NHL NO-Over (team or game total) counts as a 90%+ leg only at `m ≥ 0.93`; MLB count-shape engine (CLA-188) stays shadow until a forward MLB slate | CLA-278 (−4.8 pp normal; −2.8 pp ladder) |
| I1 | Independence | At most one leg per entity per ticket | 4.3 (D 1.67) |
| I2 | Independence (shadow) | NHL: at most 3 entities per game per ticket | 4.3 (D 1.36, z ≈ 1.8) |
| X1 | Exposure | One ticker on at most 50% of a wave's tickets; when it is capped, apply P2 (switch player) | CLA-361 (reused legs −2.9 pp lead), CLA-326 |
| X2 | Exposure | Dollar exposure per entity across live tickets ≤ $25 or 50% of the wave's total stake, whichever is less (worked in 6.3) | Concentration control; not a tested accuracy rule |
| E1 | Efficiency | Fill legs in ascending `r` (ties broken by higher `m`) until `Π(1/a) ≥ F_need(rung)` | 5.4; test 7 |
| C1 | Capacity | If the admitted, de-duplicated pool cannot reach `F_need`, verdict `CAPACITY_SHORT`: build nothing, and never relax A1, V1 or P1 to fill | CLA-356, 358 |
| L1 | Audit | Pre-bet lint fails any ticket breaking R1–I1; post-mortem records excess misses per class and per entity | 4.5 |

### 5.3 Pseudocode

```
for leg in candidates:
    if sport not in CORE6: VETO_SPORT
    if venue == kalshi and sport == ncaab: VETO_NCAAB_LIVE
    if cls in {PLAYER_YES_STD}: VETO_YES_PROP_NOT_PROT
    if cls in {PLAYER_NO_CEIL}: VETO_PLAYER_NO_CEILING
    if injury_flag: VETO_INJURY
    if sport == nhl and not goalies_confirmed: HOLD_GOALIE
    refresh quote if age > 5 min
    p = mid if bid > 0 and width <= 5c else (power_median(books) if venue == dabble else None)
    if p is None: VETO_UNPRICED
    if width >= 6c: VETO_WIDTH
    if cls == PROT_YES and ask < 0.96: VETO_PROT_LT96        # then P2: switch player
    booster_ok = not (cls == TAIL_NO and sport == nhl and p < 0.93)   # B3: CORE at most
    if cls == TOTAL_YES and role == booster: VETO_TOTAL_YES_BOOSTER
    if p < 0.85: VETO_MID_LT85
    tier = ANCHOR if p >= 0.90 and width <= 2c else CORE
    r = ln(p/ask) / ln(ask)

ticket(rung):
    need = ln(F_need[rung]); have = 0; used_entities = {}
    for leg in admitted sorted by (r asc, p desc):
        if leg.entity in used_entities: continue                 # I1
        if wave_share(leg) >= 0.5: used_entities += leg.entity; continue   # X1 then P2
        if leg.sport == nhl and nhl_entities(leg.game) >= 3: continue      # I2 (shadow)
        take leg; have += -ln(ask)
        if have >= need: break
    verdict = BUILD if have >= need else CAPACITY_SHORT
    log P_win_mid = prod(p), expected misses = sum(1-p), r_bar
```

The full port is in `CLA-376_scripts/cla376_leg_rules.py` (not executed).

### 5.4 Ladders: what each rung costs under these rules

Win probability at calibrated mids is `P = F_need^-(1+r̄)`. Expected return per $1 is roughly `posted × P`. Rows use the CLA-369 rung map.

| Posted rung | F_need | Expected misses at ask (≈ ln F) | Legs needed at mean ask 0.92 / 0.95 | P(win), r̄ = 0 | r̄ = 0.1 | r̄ = 0.2 | Return on $5, r̄ = 0.1 |
|---|---|---|---|---|---|---|---|
| 100x | 140 | 4.9 | 59 / 96 | 0.71% | **0.44%** | 0.27% | **$2.18** |
| 250x | 400 | 6.0 | 72 / 117 | 0.25% | 0.14% | 0.08% | $1.72 |
| 500x | 1,000 | 6.9 | 83 / 135 | 0.10% | 0.05% | 0.03% | $1.25 |
| 1000x | 3,000 | 8.0 | 96 / 156 | 0.033% | 0.015% | 0.007% | $0.75 |

What follows for the builder:

- **The lower rung is always the more efficient ticket.** The RFQ haircut deepens with F, and the half-spread drag compounds with leg count. At the same dollars, five $5 tickets at 100x beat one $25 ticket at 1000x on expected return ($10.90 against $3.75 at r̄ = 0.1).
- **r̄ is the lever the builder controls.** Moving from r̄ = 0.2 (3–4c-wide legs) to r̄ = 0.1 (1–2c-wide legs) raises the 100x win probability by 1.6 times.
- **A `*PROT` YES leg at 90–95c (r ≈ 1.0) is expensive.** Ten of them on a 100x ticket multiply P(win) by κ^10 = 0.922^10 = **0.44**. The $5 ticket's expected return falls from $2.18 to about $0.97.
- **1000x** is priced off a cap rather than a fair multiple (no fill above 1,429x). Build it only if Blaine asks for it by name, and report its expected return beside it.

### 5.5 Dabble 16-leg rules

| ID | Rule |
|---|---|
| D1 | Exactly 16 legs; a builder that finds fewer refuses (`REFUSE_NOT_16`) and never pads with legs below threshold |
| D2 | `p_leg` = power-devig median across books (R1). Admit at `p_leg ≥ 0.70` on Dabble's own line, ranked by `p_leg`. The 0.70 floor is set just under the CLA-369 slate average (11.4 of 16 ≈ 0.71) and has not been tuned |
| D3 | One leg per entity (I1). NHL: at most 2 entities per game. NCAAB is allowed on Dabble at `p_leg ≥ 0.90` only (CLA-369 NCAAB cap) |
| D4 | NHL slates are finalised only after the goalie and injury reports (about 2:30 PM PT) |
| D5 | Model value logged only. Ranking by `min(model, no-vig)` is a shadow lead (CLA-369: 76 vs 68 legs on 6 slates), not a rule |
| D6 | Report expected hits, P(16 of 16) as the product of the 16 probabilities, and the three weakest legs |

Expected accuracy (CLA-369, 19 slates): the top 16 by no-vig averaged **11.4 hits against 11.1 expected**. No slate went 16 of 16, and 4 went 14 or better. At a mean leg probability of 0.72, P(16 of 16) = 0.72^16 ≈ 0.5%. Dabble accuracy comes from the no-vig ranking and from cutting stacked entities. No feature in the 12 rows adds to it.

---

## 6. Worked examples (Dec 27–28 pool snapshot, quotes only)

Shadow rows: `CLA-376_scripts/shadow_leg_rule_pool_dec27_28.jsonl` (46 legs: 31 ADMIT, 8 VETO_MID_LT85, 7 VETO_WIDTH).

### 6.1 Protected star floors

| Leg | Ask / bid | Width | Mid | Verdict | r |
|---|---|---|---|---|---|
| Cameron Boozer REB `*PROT` (rung 2) | 0.99 / 0.95 | 4c | 0.970 | ADMIT, CORE | **2.03** |
| Joel Embiid double-double `*PROT` | 0.99 / 0.93 | 6c | 0.960 | VETO_WIDTH | — |
| Quentin Grimes STL `*PROT` (rung 2) | 0.97 / 0.90 | 7c | 0.935 | VETO_WIDTH | — |
| Malik Nabers REC YDS `*PROT` 40+ | 0.82 / 0.75 | 7c | 0.785 | VETO (mid < 0.85, and `*PROT` under 96c) | — |

Boozer passes every veto, but r = 2.0 puts him at the bottom of the fill order. He enters a ticket only if the cheaper legs run out first. Nabers fails P1: the builder switches to a different NFL receiver whose safest `*PROT` rung is at 96c or more, and does not try a tighter rung of Nabers. Embiid and Grimes are vetoed on width; re-query them at build time, and admit them if the quote tightens to 5c or less.

### 6.2 Boosters and the entity rule

| Leg | Ask / bid | Mid | Tier | r | Note |
|---|---|---|---|---|---|
| NFL NYG–DET total NO 71 (over 70.5) | 0.93 / 0.92 | 0.925 | ANCHOR | 0.074 | Best booster on the board (B1) |
| NHL EDM–WSH: EDM wins by 3+, NO | 0.86 / 0.85 | 0.855 | ANCHOR | 0.039 | Cheapest log-multiple. Entity `EDM` also holds the EDM team total 6+ NO (r 0.415); I1 keeps only this spread leg |
| NHL VAN team total 6+ NO | 0.98 / 0.92 | 0.950 | — | — | VETO_WIDTH (6c) |
| NBA NOP–TOR: TOR spread NO and TOR team total 133+ NO | 0.98 / 0.96; 0.97 / 0.93 | 0.97; 0.95 | ANCHOR; CORE | 0.508; 0.684 | Same entity `TOR`; I1 keeps the spread leg |
| NHL NSH–FLA: NSH team total 6+ NO | 0.95 / 0.90 | 0.925 | CORE | 0.520 | Fails the NHL B3 floor (0.925 < 0.93), so it is not a 90%+ booster. Entity `NSH` also holds the NSH spread NO (0.89 / 0.87, r 0.097), which I1 keeps instead. All NHL legs wait for confirmed goalies (V6) |

I1 collapsed 7 such pairs on this board (listed by P10 in the README).

### 6.3 Capacity gate

After vetoes and one leg per entity, the snapshot holds 24 legs over 14 games. Their fair multiple is **3.2x at the ask** (4.5x at the mid). Expected misses at the mid are 1.44. That is far short of the 140x a posted 100x ticket needs, so the verdict for every rung is **CAPACITY_SHORT**. Report "pool cannot reach 100x under the rules", and do not relax a threshold. A full pregame pool is larger. CLA-358 found the strict Dec 27 pool reached about 23x, which is still short of 100x. CLA-363 found that 100x needs about 3 legs per game across a full slate.

Dollar exposure check (X2), as a worked example only. A wave of four $5 tickets has $20 in total. The cap on any one entity is min($25, 50% × $20) = $10, so no entity may appear on more than 2 of the 4 tickets. This matches X1.

### 6.4 Dabble 16

The snapshot has no Dabble lines. Apply D1–D6 to the Dabble board with power-devig probabilities. If fewer than 16 entities clear 0.70, the builder refuses and Blaine decides whether to place a slip.

---

## 7. Shadow-output schema

One row per candidate leg (`cla376.leg_rule.v1`):

| Field | Type | Meaning |
|---|---|---|
| `schema`, `shadow_only`, `stake_usd` | str, bool, null | Always `"cla376.leg_rule.v1"`, `true`, `null` |
| `venue` | str | `kalshi` or `dabble` |
| `slate`, `ticker`, `side`, `sport`, `game`, `entity`, `cls` | str | Identity; `entity` as in 5.1 |
| `ask`, `bid`, `width_c` | float, float, int | Quote at build |
| `quote_ts` | str | Time of the quote used |
| `p_leg`, `p_src` | float, str | `mid` / `power_median` / `unpriced` |
| `kappa_proxy`, `r` | float | m/a and the drag ratio |
| `tier` | str | `ANCHOR` / `CORE` / null |
| `verdict` | str | `ADMIT` or one of `VETO_SPORT`, `VETO_NCAAB_LIVE`, `VETO_YES_PROP_NOT_PROT`, `VETO_PLAYER_NO_CEILING`, `VETO_INJURY`, `HOLD_GOALIE`, `VETO_UNPRICED`, `VETO_WIDTH`, `VETO_PROT_LT96`, `VETO_TOTAL_YES_BOOSTER`, `VETO_MID_LT85` |
| `booster_ok` | bool | False for an NHL NO-Over leg with `p_leg` < 0.93 (B3): it may fill as CORE but never counts as a 90%+ booster |
| `model_p_logged` | float/null | `cal_p`, for the record only |
| `y` | int/null | Result, filled after settlement only |

One row per planned ticket (`cla376.ticket_plan.v1`): `rung`, `fair_needed`, `fair_built`, `feasible`, `verdict` (`BUILD` / `CAPACITY_SHORT_DO_NOT_BUILD`), `n_legs`, `exp_miss_mid`, `p_win_mid`, `r_bar`, `legs[]`, `skipped[]` (with reasons `WAVE_CAP_SWITCH_PLAYER`, `NHL_GAME_CAP_SHADOW`), and `lint[]`. After settlement it adds `misses`, `excess_miss`, and `excess_by_class{}`.

One row per Dabble slip (`cla376.dabble16.v1`): `verdict`, `n` (must be 16), `exp_hits`, `p_16_of_16`, `weakest[3]`, `legs[]`.

---

## 8. Prototype

`CLA-376_scripts/cla376_leg_rules.py` implements `entity_key`, `power_devig`, `leg_probability`, `admit`, `build_ticket` (greedy, one leg per entity, switch-player on cap, capacity verdict), `build_dabble16` (refuses anything but 16) and `lint_ticket`. It has no network, credential or database access, and `build_ticket` sorts by ascending `r` (E1). Before use, a later session must run it and check it against README check values P1–P10.

---

## 9. Promotion criteria (fixed now, before any shadow data)

These rules are mostly restatements of verdicts already reached. Only the items below are new enough to need a forward test. Every tested version goes into the multiple-testing ledger, and the Dec 27+ holdout stays sealed until the test is scored once.

| Item | Shadow period | Promote if (all must hold) | Kill if |
|---|---|---|---|
| I1 one leg per entity | ≥ 40 placed or shadow-built tickets over ≥ 8 slate dates | Forward D for same-entity legs ≥ 1.3, with z ≥ 3.0 against a within-date null; and compliant tickets' mean excess misses at least 0.3 below non-compliant tickets, with date-clustered t ≥ 3.0 | Forward same-entity D < 1.1 |
| I2 NHL ≤ 3 entities per game | ≥ 120 NHL games with ≥ 2 entities | Forward cross-entity D ≥ 1.2, z ≥ 3.0 | D < 1.1 after 120 games |
| E1 fill by ascending r | ≥ 30 shadow ticket pairs (r-ordered vs price-ordered) on the same pools | Mean forward excess misses on r-ordered tickets no worse than price-ordered (t ≥ −1), with r̄ lower by ≥ 0.05 | r-ordered tickets run +0.3 excess misses or worse |
| X2 dollar cap | Not an accuracy rule | Blaine's decision | — |

Nothing here is promoted to live by this brief. Promotion needs Blaine's yes after the forward test, with a forward t-stat of 3.0 or more.

---

## 10. Multiple-testing ledger (this brief)

| # | Test | Versions | Outcome |
|---|---|---|---|
| 1 | Placed-leg class × band gaps | 1 (descriptive) | Replicates CLA-361/369 |
| 2 | Dispersion by game / entity / cross-entity, plus 2 null sizes | 3 + 2 nulls | Entity dependence strong; cross-entity null except an NHL lead |
| 3 | Drift veto, 5-date trailing, −2 pp, n ≥ 100 | 1 | Rejected |
| 4 | Side × band by window | 1 (replication) | No tilt |
| 5 | Model-vs-mid buckets | 1 (replication) | Model never selects |
| 6 | Width buckets by window | 1 (replication) | ≤ 2c calibrated |
| 7 | Ticket compliance composite (five rules) | 1 | Directional; 9 compliant tickets too few |

Total: 9 looks (5 new: 3 dispersion groupings, the drift veto and the compliance composite; 4 replications), 0 promotions.

---

## 11. Limits

- The placed-ticket file ends Dec 25 and comes from one builder's picks. The class gaps mix pricing error with selection.
- The 9 compliant tickets come from two dates; their −0.39 is not evidence.
- The dispersion SEs are rough (√(2/G) under a χ² approximation, with groups of unequal size). The NHL lead rests on 58 games.
- The tracked panel has no `*PROT` tickers and no NFL, NCAAF or MLB legs. Protected-floor evidence comes from placed legs and from CLA-269/297/369.
- The rung map (CLA-369) comes from 223 December fills, and the 1000x rung is cap-dominated.
- The worked-example pool is a 46-row extract, not a full slate.
- MLB is out of season, and the MLB tail rule has no forward slate before late March 2027.
- The Python was not executed.

---

## 12. Files

- `research/claude_architect/reports/cla-376_leg_selection_rules_what_we_already_do_so_these_are_not_gaps.md` — this report
- `research/claude_architect/reports/CLA-376_scripts/README.md` — jq programs P1–P10 with check values
- `research/claude_architect/reports/CLA-376_scripts/cla376_leg_rules.py` — prototype (not executed)
- `research/claude_architect/reports/CLA-376_scripts/shadow_leg_rule_pool_dec27_28.jsonl` — 46 shadow leg rows for the worked examples
