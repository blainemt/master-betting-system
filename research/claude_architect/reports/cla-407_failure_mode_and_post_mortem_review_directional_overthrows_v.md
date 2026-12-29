# CLA-407 — Failure-Mode and Post-Mortem Review: Directional Overthrows vs Underthrows (catalog item NFL-02)

Claude Architect, Worker 8. Written December 27, 2026, 9:23–10:00 PM PT. Research, spec and prototype only. No production code, database, order, RFQ, daemon or git state was touched. No SQLite file was opened. Results for games on or after December 27 were not opened: every ticket in this review has all of its legs on games dated December 26 or earlier, checked from the ticker date token, not from `slate_date`.

Reference input: `research/discovery/niche_micro_stats_catalog.md`, row NFL-02 ("Directional overthrows vs underthrows", status NEEDS SCRAPER). Earlier briefs on the same row: CLA-128 (walk-forward validation, null), CLA-218 (implementation prototype; built the play-by-play stand-in `dir_deep`), CLA-313 (leg-selection rules `cla313.v1`; direction null, structure rules shadow-only). This brief is the post-mortem: it takes real graded Kalshi tickets and asks whether the direction signal, or anything that sits close to it, explains the losses. It also asks what a fix would have cost in winners passed up.

---

## 1. Summary

1. **On real tickets, miss direction explains almost nothing.** The 87 graded December tickets that held an NFL leg (Dec 14–26, 3,759 legs, all lost) had 640 leg misses. NFL passing legs caused 136 of them (21%). Legs in a tree the stand-in flagged as "misses short" or "misses long", placed before kickoff, caused 14 (2.2%). **No ticket would have been saved by removing the flagged legs.** On no ticket were all the misses flagged legs, the only two one-miss tickets missed on non-NFL legs, and 71 of 87 tickets had five or more misses.
2. **The flagged legs did badly, but it was one game.** Flagged passing legs placed before kickoff hit 13 of 22 (59%) against asks of about 83 cents. Unflagged legs hit 84.8% (138 legs); on the 116 that have an ask, the hit rate was 1.8 points under a mean ask of 85.4 cents. But 17 of the 22 flagged legs came from one game, Green Bay at Chicago on December 25, where both teams were flagged. That game finished with 40 points against a 47.5 close. With three flagged trees in two games, no clustered test is possible.
3. **The walk-forward panel says the Christmas result was not predictable from the flag.** In the 2023–2026 panel, games where both quarterbacks were flagged had their 85%+ floors hit 94.0% against a predicted 92.8% (215 legs, 16 games). Floors behind a short-miss quarterback do miss slightly deeper: 0.484 of the line against 0.536 for unflagged, a difference of −0.052 with SE 0.049. That is not significant. CLA-313 rule **D0 stands: direction never adds, removes, re-rungs or re-sizes a leg. Stake impact $0.**
4. **The real failure modes in the same ledger lie next to this topic, not inside it.** Two of them came out of this review:
   - **Same-player stacking.** 37 of 66 tickets with NFL passing legs held one player two or more times (102 such player-units, 205 legs). Of the 30 such units with a miss, 12 missed on two or more legs together. Example: S. Diggs 15+, 20+ and 25+ receiving yards on December 26, all three missed, on 9 ticket copies. Keeping only the highest-ask leg per player per ticket removes 30 of 318 misses on the 40 affected tickets, at a median multiplier cost of 1.15× per ticket. It saves no ticket on its own.
   - **In-play NFL legs.** 156 of 864 NFL ticket-legs (21 tickets) were placed after kickoff. In-play passing legs with no flag hit 12.9 points under their ask (44 legs, Brier 0.187). Pre-game passing legs with no flag were 1.8 points under (138 legs, Brier 0.138).
5. **Two audit gaps limit every post-mortem on this ledger.** 291 of 864 NFL ticket-legs have no ask in the grade rows. 14 tickets have no recorded placement time. A fix is given and tested here: the Kalshi order id is a UUIDv7, and its first 48 bits match the recorded placement time within 58 seconds (median 2 s) on 56 tickets. It recovered timing for 14 more tickets.
6. **Rule set `cla407.v1` (§6) is shadow-only.** It keeps D0 and adds post-mortem fields: miss depth, in-play flag, same-player co-miss and a two-sided counterfactual per rule. It also adds one candidate selection rule, P1 (one leg per player per ticket), with promotion criteria. Every row carries `action = NONE` and `stake_change_usd = 0`. Nothing is promoted.

---

## 2. Scope, data and method

**Sports.** NFL-02 is an NFL quarterback statistic. NCAAF has no charting on disk. NBA, NHL, NCAAB and MLB have no counterpart. The leg-level analogue of the topic, which side of the line a leg missed on and by how far, is reported for NFL props only. No soccer, tennis or UFC.

**Inputs (read-only files).**

| File | Use |
|---|---|
| `data/real_kalshi_combos.jsonl`, rows with `row_type = leg_grades` | Graded legs per ticket: outcome, `side_ask`, model fields, `expiration_value`, `order_id` |
| `data/real_kalshi_combos.jsonl`, rows with `event = combo_fill` | Placement time (`ts_pt`) and stake |
| `research/loss_autopsy/legs_all.jsonl` (NFL rows) | Placement time, ask and stake (from `ticket_pnl` on losers) for Dec 1–25 |
| `data/real_bets/2026-12-*.json` | Pre-bet receipts: asks and `cost_dollars` (no outcomes are read from these) |
| `data/_guardian_backfill/2026-12-26/nfl/nfl_games.csv` | Kickoff time (ET), closing total, finals for weeks 13–16 |
| `reports/CLA-218_scripts/features_team_game.jsonl` | As-of direction stand-in `dir_deep` per team-game (expected starter's previous 10 games) |
| `reports/CLA-313_scripts/panel.jsonl` | 65,467 walk-forward rung legs 2022–2026 with flag, line, actual and base-rate probability |

**Tooling.** `python3` is refused in this runner. Every number below comes from single-line `jq` programs, which are saved or described in `CLA-407_scripts/README.md`.

**Ticket set.** All leg-grade rows with at least one `KXNFL` leg and every leg dated on or before December 26. Duplicate grading passes were collapsed to the pass with the fewest unfinalized legs, and all 208 remaining tickets are fully graded. This review uses the 87 tickets with December NFL legs (Dec 14–26): 864 NFL ticket-legs, 501 distinct legs (ticker plus side). The 120 earlier tickets (September–November) are left out.

**Direction tag per leg.** The tree (team) is parsed from the ticker against the 32 Kalshi team codes (JAC→JAX and LAR→LA for nflverse). The tag is the CLA-218 as-of row for that team and week. `DIR_SHORT` means `dir_deep` at or below the 10th percentile of all earlier team-games (−0.3269 for weeks 15–16, −0.3258 for week 14). `DIR_LONG` means at or above the 90th (+0.3143 / +0.3150). `QB_NO_HISTORY` means the expected starter has under 150 attempts in his window. The two December 26 games (CIN at IND, WAS at MIN) have no week-16 row. They use the week-15 row, as of week 14, and are marked `lagged`. Neither game was flagged on that row.

**Timing.** A leg is `PRE` if its ticket was placed before that game's kickoff and `LIVE` if after, or if the ticket tag contains `LIVE`. Otherwise it is `UNK`. Placement time comes from the fill row, then the ledger, then the order-id timestamp.

**What "predicted" means.** For real legs the forecast is the pre-bet ask (`side_ask`); CLA-103/184/274 found the mid, or the ask less about 1 point, to be the best-calibrated leg probability. For panel legs it is the class base rate from earlier seasons (CLA-313 §3).

---

## 3. Where the December tickets actually died

| Item | Value |
|---|---|
| Tickets / legs / leg misses | 87 / 3,759 / 640 (median 36 legs per ticket) |
| Tickets won | 0 |
| Ticket miss count: 1 / 2 / 3–4 / 5–9 / 10+ | 2 / 5 / 9 / 48 / 23 |
| NFL ticket-legs / misses | 864 / 208 (24.1%) |
| NFL passing ticket-legs (QB and receiving) / misses | 582 / 136 |
| Flagged-tree passing legs placed pre-game / misses | 36 / 14 |
| Known stakes | $203.42 on 61 tickets (26 tickets have no stake record) |

The two one-miss tickets had no NFL leg among their misses. Of the five two-miss tickets, one had both misses on NFL passing legs (a $4.99 ticket on December 25, 14 legs): M. Stafford 1+ passing touchdown and S. Darnold 175+ passing yards (he finished on 173). Both were pre-game legs in unflagged trees.

**Timing of the NFL legs.**

| Timing | Ticket-legs | Misses | Miss rate | Tickets touched |
|---|---:|---:|---:|---:|
| PRE | 523 | 103 | 19.7% | 59 |
| LIVE | 156 | 47 | 30.1% | 21 |
| UNK | 185 | 58 | 31.4% | 14 |

Ticket counts overlap, because one ticket can hold pre-game legs on one game and in-play legs on another that had already started.

---

## 4. Evidence

### 4.1 Direction tag against outcome on real legs (distinct legs, pre-game, NFL passing)

| Tag | Legs | Hit | Legs with ask | Mean ask | Hit minus ask | Brier vs ask | Games |
|---|---:|---:|---:|---:|---:|---:|---:|
| `DIR_NONE` | 138 | 84.8% | 116 | 0.854 | −1.8 pts | 0.138 | 6 |
| `DIR_SHORT` | 11 | 72.7% | 6 | 0.823 | −15.7 pts | 0.236 | 2 |
| `DIR_LONG` | 11 | 45.5% | 11 | 0.837 | −38.3 pts | 0.389 | 1 |
| `QB_NO_HISTORY` | 20 | 90.0% | 18 | 0.882 | +0.7 pts | 0.099 | 3 |

By ask band (legs with an ask only):

| Band | Tag | Legs | Hit | Mean ask | Hit minus ask | Brier |
|---|---|---:|---:|---:|---:|---:|
| 90c+ | `DIR_NONE` | 36 | 33 | 0.924 | −0.8 | 0.076 |
| | `QB_NO_HISTORY` | 11 | 10 | 0.916 | −0.7 | 0.085 |
| | `DIR_LONG` | 2 | 1 | 0.940 | −44 | 0.434 |
| | `DIR_SHORT` | 1 | 1 | 0.920 | +8 | 0.006 |
| 85–90c | `DIR_NONE` | 38 | 31 | 0.874 | −5.8 | 0.155 |
| | `QB_NO_HISTORY` | 3 | 3 | 0.870 | +13 | 0.017 |
| | `DIR_LONG` | 1 | 1 | 0.880 | +12 | 0.014 |
| 50–85c | `DIR_NONE` | 42 | 33 | 0.775 | +1.0 | 0.176 |
| | `DIR_LONG` | 8 | 3 | 0.806 | −43.1 | 0.425 |
| | `DIR_SHORT` | 5 | 3 | 0.804 | −20.4 | 0.282 |
| | `QB_NO_HISTORY` | 4 | 3 | 0.795 | −4.5 | 0.198 |

Reading:

- **The 85%+ and 90%+ pools hardly touched flagged trees.** Five flagged legs were priced at 85 cents or more, and four of them hit. The losses sit in the 50–85 cent band, which is where the tickets' booster-style legs and higher rungs live.
- **Clusters, not legs, are the sample.** The flagged pre-game legs come from three trees: Chicago (`DIR_LONG`, 11 legs, 5 hit), Green Bay (`DIR_SHORT`, 6 legs, 4 hit), both on December 25, and Jacksonville (`DIR_SHORT`, 5 legs, 4 hit, December 14, no asks recorded). A game-clustered interval with two games is meaningless, so none is reported.
- **Unflagged legs are close to calibrated before kickoff** (−1.8 points). This matches CLA-313's panel result, where unflagged floors came within 0.2 points.

### 4.2 Was Green Bay at Chicago foreseeable from the flag?

Green Bay (`dir_deep` −0.384) at Chicago (+0.407), December 25: both quarterbacks were flagged, in opposite directions. Final 19–21, 40 points against a closing total of 47.5. Passing floors on both sides failed together, which is what a low-scoring game does to every passing leg, whatever the quarterback's miss profile.

Test on the walk-forward panel (2023 week 15 to 2026 week 16, floors with base rate 85%+):

| Game type | Floor legs | Games | Hit | Predicted | Hit minus predicted |
|---|---:|---:|---:|---:|---:|
| Both quarterbacks flagged | 215 | 16 | 94.0% | 92.8% | +1.1 pts |
| Own quarterback flagged only | 1,275 | 218 | 92.9% | 92.5% | +0.4 |
| Opponent flagged only | 1,056 | 174 | 93.8% | 92.6% | +1.3 |
| Neither | 5,527 | 565 | 93.4% | 92.6% | +0.8 |

Games with two flagged quarterbacks did not do worse. Christmas was a game script, a low total, that the flag did not see. CLA-313 §4.6 already covers that kind of risk: passing floors in one game are tied to each other and to that game's total.

### 4.3 Miss direction and depth: overthrows and underthrows of the line

The leg-level version of this topic asks whether a leg missed by falling short (a YES floor under its line) or by overshooting (a NO ceiling over it), and by how much.

**Real December passing legs (distinct legs):**

| Side, timing | Legs | Misses |
|---|---:|---:|
| YES, pre-game | 98 | 22 |
| YES, in-play | 34 | 13 |
| YES, unknown | 84 | 27 |
| NO, pre-game | 74 | 7 |
| NO, in-play | 21 | 4 |
| NO, unknown | 3 | 1 |

YES floors made up 62 of the 74 passing misses. NO legs missed far less often (12 of 98) and, where the value is known, missed by landing exactly on the line (two `REC` NO legs at 5 and 9 receptions, settled at the threshold).

**How deep the YES misses were**: Kalshi `expiration_value` is recorded for 68 of 372 distinct prop legs. On the 27 YES misses with a value:

| Shortfall (actual / line) | Legs |
|---|---:|
| 0 (no catch or no TD) | 4 |
| under 0.5 | 11 (including the 4 zeros) |
| 0.5 to 0.8 | 10 |
| 0.8 or more (near miss) | 6 |
| Mean ratio | 0.486 |

Most YES misses were deep busts, not near misses. That points to game script and usage, not to a quarterback throwing a little long or a little short.

**Panel (85%+ floors that missed):**

| Flag | Misses | Games | Mean actual/line | SD | Zero outcomes |
|---|---:|---:|---:|---:|---:|
| Short-miss | 59 | 36 | 0.484 | 0.353 | 18 (30.5%) |
| Unflagged | 429 | 243 | 0.536 | 0.345 | 97 (22.6%) |
| Long-miss | 44 | 27 | 0.531 | 0.345 | 11 (25.0%) |

Short minus unflagged: −0.052 (SE 0.049, unclustered). Behind a short-miss profile, misses are a touch deeper, but the difference is within one standard error. Panel miss rates in the same pool: short 7.2% (818 legs), unflagged 6.5% (6,583), long 6.5% (672).

### 4.4 Two-sided counterfactuals on the real tickets

For each rule, every NFL leg it would have removed is taken off its ticket. A ticket is **saved** if every miss it had is among the removed legs. **Passed winners** are removed legs that hit; each one costs its price in multiplier. "Multiplier lost" is the product of 1/ask over the removed winners on a saved ticket.

| Rule | Tickets touched | Ticket-legs removed | Misses removed (saves) | Hits removed (passed winners) | Miss rate of removed | Tickets saved |
|---|---:|---:|---:|---:|---:|---:|
| R1 pre-game passing in `DIR_SHORT` tree | 7 | 18 | 4 | 14 | 22% | 0 |
| R2 pre-game passing in `DIR_LONG` tree | 5 | 18 | 10 | 8 | 56% | 0 |
| R3 either flag | 7 | 36 | 14 | 22 | 39% | 0 |
| R4 passing behind `QB_NO_HISTORY` | 21 | 70 | 13 | 57 | 19% | 0 |
| R5 every NFL passing leg (upper bound for the topic) | 66 | 582 | 136 | 439 | 23% | 4 |
| R6 YES `*PROT` under 96c (NFL) | 43 | 212 | 63 | 149 | 30% | 0 |
| R7 every in-play NFL leg | 21 | 156 | 47 | 109 | 30% | 0 |
| R8 passing legs under 85c | 28 | 134 | 36 | 96 | 27% | 0 |
| P1 one leg per player per ticket (keep highest ask; passing and rushing) | 40 | 127 | 30 | 97 | 24% | 0 |

Base rates for comparison: all NFL ticket-legs 24.1% miss; all ticket-legs 17.0%.

Reading:

- **No direction rule saves a ticket.** The tickets lost on many legs at once, and the flagged legs were a small part of those misses.
- R2 removes legs that missed 56% of the time, but all of them are Chicago on one afternoon (§4.2).
- R5's four "saved" tickets would no longer be the same tickets: three are untracked tickets with 5, 8 and 9 misses, all on NFL passing legs. The fourth is the $4.99 two-miss ticket. Most removed winners on those four have no recorded ask, so their multiplier cost cannot be computed.
- **R6 and R7 remove legs that missed 30% of the time against a 24% NFL base rate.** These are the clearest leg-level failure modes in the ledger, and neither depends on the direction feed. R6 repeats CLA-269/296 (*PROT YES under 96c weaker than its price). R7 repeats the in-play trap CLA-217 and CLA-396 described.
- **P1 is the cheapest fix per miss removed.** Its removed legs miss at about the NFL base rate, but they miss together with the leg that stays (§4.5). A ticket loses nothing extra when a second same-player leg misses, but it pays a median 1.15× in multiplier to carry it.

### 4.5 Same-player co-misses on real tickets

| Item | Value |
|---|---|
| Tickets with NFL passing legs | 66 |
| Tickets holding one player twice or more | 37 |
| Such player-units / legs | 102 / 205 |
| Units with at least one miss | 30 |
| Units where two or more legs missed together | 12 (40% of units with a miss) |
| Same leg on both the `*PROT` and plain series in one ticket | 0 |

When a stacked player missed one leg, he missed another 40% of the time. CLA-313 measured the same thing on the panel: a same-player correlation of 0.55, with both legs missing 7.4% of the time against 1.2% if independent. A clear real case is December 26: Diggs at 15+, 20+ and 25+ in one game, all three missed. That breaks the spirit of the standing order to switch players instead of moving along one player's ladder.

### 4.6 Swap counterfactual: passed winners in the same slate

Each flagged pre-game leg with an ask (17 legs, all from Green Bay at Chicago) was matched to unflagged pre-game passing legs on the same date, same side, with an ask within 5 cents (the other December 25 games).

| Group | Legs | Hits | Mean ask |
|---|---:|---:|---:|
| Flagged, as placed | 17 | 9 (52.9%) | 0.832 |
| Same-slate alternatives (expected hits from their pooled rate) | 17 matched | 15.4 (90.4%) | 0.840 |

Swapping into another game on Christmas would have gained about 6.4 legs on these tickets. That is a statement about one game going under its total, not about the flag (§4.2). The swap does say something reusable: **when a ticket's passing legs come mostly from one game, the whole block rides on that game's script.** CLA-313's exposure caps E1/E2 exist for this reason.

### 4.7 Ledger of looks in this brief

| Block | Looks | Survived as a selection rule |
|---|---:|---:|
| Direction tag × timing × band on real legs (§4.1) | 15 | 0 (2 clusters) |
| Both-flagged game type, panel (§4.2) | 4 | 0 |
| Miss depth, real and panel (§4.3) | 5 | 0 |
| Ticket counterfactuals (§4.4) | 9 | 0 promoted; P1, R6 and R7 kept as shadow candidates |
| Same-player co-miss (§4.5) | 1 | Supports P1 |
| Swap (§4.6) | 1 | 0 |

Thirty-five looks, to be added to the multiple-testing ledger as CLA-407. CLA-313 counted 67 looks on this row, and CLA-128 and CLA-218 added their own. No direction effect on this row has had an interval that excludes zero.

---

## 5. Failure modes, ranked by impact on winning a parlay leg

| Rank | Failure mode | Evidence here | Fix | Status |
|---|---|---|---|---|
| 1 | Too many legs for the hit rates held (median 36 legs; 71 of 87 tickets missed 5+) | §3 | Leg count is set by the target multiplier. At an average leg probability of 0.9, a 36-leg ticket wins about 2.3% of the time. The CLA-394 tick grid and CLA-305 rung audit are the tools | Outside this topic; reported only |
| 2 | In-play NFL legs placed as if pre-game | R7: 30% miss vs 24%; unflagged in-play passing legs −12.9 pts vs ask | Pre-bet audit tags any leg whose game has started (`IN_PLAY_LEG`) | Already a BLOCK in the audit per CLA-396; the ledger shows such legs still got through |
| 3 | Same player stacked across rungs or markets | §4.5: 12 of 30 stacked units with a miss had a co-miss | P1: one leg per player per ticket; on a capped rung, switch players | Shadow candidate (§7) |
| 4 | *PROT YES under 96c | R6: 30% miss on 212 ticket-legs | Already a standing research finding (CLA-269/296/394) | Not re-tested here |
| 5 | One game's passing block on many tickets | §4.2, §4.6 | CLA-313 E1/E2 caps | Blaine's decision |
| — | QB miss direction | §4.1–4.4: 2.2% of misses, no saved ticket, panel null | D0: tag only | Unchanged |

---

## 6. Rule set `cla407.v1` (shadow only)

All rules write tags and counterfactual fields. None changes a leg, ticket, rung or stake.

| Rule | Statement | Threshold | Today's evidence |
|---|---|---|---|
| D0 (kept from CLA-313) | Direction (stand-in or charted) never adds, removes, re-rungs or re-sizes a leg | — | §4.1–4.4 |
| PM1 | Every graded NFL prop leg gets `miss_side` (`UNDER_LINE` for a YES miss, `OVER_LINE` for a NO miss) and `miss_depth = actual / line` from `expiration_value` | — | §4.3 |
| PM2 | Every graded leg gets `timing` (`PRE`, `LIVE`, `UNK`) from placement time against kickoff. Placement time order: fill `ts_pt`, then the ledger's `placed`, then the UUIDv7 order-id timestamp | Order-id time within 120 s of a known time, or the field is null | Validated: max error 58 s on 56 tickets |
| PM3 | Every ticket gets `stacked_units` (players held 2+ times) and `stacked_co_miss` (units with 2+ misses) | — | §4.5 |
| PM4 | Every ticket gets a two-sided counterfactual per named rule: `rm_hits`, `rm_misses`, `saved`, `mult_lost` | Rules R1–R8 and P1 as in §4.4 | §4.4 |
| P1 (candidate) | One leg per player per ticket among NFL passing and rushing props. Keep the leg with the highest mid. Never move to a tighter rung on the same player; take a different player in a different tree | — | §4.4, §4.5 |
| A1 (audit data) | Leg-grade rows must carry `side_ask` and the ticket must carry `placed_ts`. A graded ticket missing either is `PM_INCOMPLETE`, not `UNVERIFIED` | — | 291 of 864 NFL ticket-legs had no ask; 14 tickets had no time until PM2 |

**By product.**

- **Kalshi protected ladders.** Protected Picks on for every ticket and *PROT on every YES player prop, unchanged. P1 applies the same way at every rung. On a 1000× ticket that needs more legs, P1 forces more distinct players and so more trees. That is the trade CLA-313 §5.7 sized: about 2–4 points of block survival.
- **Dabble.** The builder takes NBA and NHL legs only (`DABBLE_SPORTS`, per CLA-218/313), so these NFL rules are dormant there. If NFL props return, keep exactly 16 legs, one leg per player, refill from backups after any removal, and log direction tags only.
- **Boosters.** All 12 distinct NFL game-total legs on the December tickets hit: 6 pre-game (3 NO Over, 3 YES Over), 5 in-play and 1 of unknown timing. None was a tail rung far from the close, so this says nothing about extreme tail boosters. CLA-313 B1 stands: a NO Over in a game whose quarterback floor is on the same ticket is not independent.

---

## 7. Prototype

### 7.1 Post-mortem stage (pseudocode; the jq that produced §3–4 is the specification)

```
for ticket in graded_tickets where max(leg_date) < sealed_date:
    placed = fill.ts_pt or ledger.placed or uuid7_ms(ticket.order_id)      # PM2
    for leg in ticket.legs:
        leg.tree   = parse_team(leg.ticker, known_codes)                   # None for game-level legs
        leg.dir    = direction_row(leg.tree, week).tag                     # D0: tag only
        leg.timing = "LIVE" if "LIVE" in ticket.tag else
                     "UNK"  if placed is None or kickoff[leg.game] is None else
                     "PRE"  if placed < kickoff[leg.game] else "LIVE"
        if leg.outcome == "miss" and leg.is_prop and leg.exp_value is not None:
            leg.miss_side  = "UNDER_LINE" if leg.side == "yes" else "OVER_LINE"   # PM1
            leg.miss_depth = leg.exp_value / leg.line
    ticket.stacked = group legs by player, keep groups of size >= 2               # PM3
    for rule in RULES:                                                            # PM4
        rm = [l for l in ticket.nfl_legs if rule(l)]
        ticket.cf[rule] = {rm_hits, rm_misses, saved = (ticket.n_miss > 0 and rm_misses == ticket.n_miss),
                           mult_lost = prod(1/l.ask for l in rm if l.hit and l.ask)}
```

### 7.2 Python core (written for the port; not executed, because Python is refused in this runner)

```python
TEAM_CODES = ["ARI","ATL","BAL","BUF","CAR","CHI","CIN","CLE","DAL","DEN","DET","GB","HOU","IND",
              "JAC","KC","LV","LAC","LAR","MIA","MIN","NE","NO","NYG","NYJ","PHI","PIT","SEA","SF",
              "TB","TEN","WAS"]

def uuid7_epoch_s(order_id: str) -> float:
    """First 48 bits of a UUIDv7 are Unix milliseconds."""
    return int(order_id.replace("-", "")[:12], 16) / 1000.0

def parse_team(ticker: str):
    parts = ticker.split("-")
    if len(parts) < 3:
        return None
    game, code = parts[1][7:], parts[2]
    pair = next(((a, b) for a in TEAM_CODES for b in TEAM_CODES if a + b == game), None)
    if pair is None:
        return None
    hits = [t for t in pair if code.startswith(t)]
    return max(hits, key=len) if hits else None

def timing(placed_s, kickoff_s, tag: str) -> str:
    if "LIVE" in (tag or ""):
        return "LIVE"
    if placed_s is None or kickoff_s is None:
        return "UNK"
    return "PRE" if placed_s < kickoff_s else "LIVE"

def counterfactual(ticket_legs, n_miss_ticket, rule):
    rm = [l for l in ticket_legs if rule(l)]
    rm_miss = sum(l["o"] == "miss" for l in rm)
    mult = 1.0
    for l in rm:
        if l["o"] == "hit" and l.get("ask"):
            mult *= 1.0 / l["ask"]
    return {"rm_n": len(rm), "rm_misses": rm_miss, "rm_hits": sum(l["o"] == "hit" for l in rm),
            "saved": n_miss_ticket > 0 and rm_miss == n_miss_ticket, "mult_lost": round(mult, 4)}

def p1_one_leg_per_player(ticket_legs):
    """Return the legs P1 would drop: all but the highest-ask leg per player (props only)."""
    by_player = {}
    for l in ticket_legs:
        if l["cls"] in ("pass_qb", "pass_rec", "rush"):
            by_player.setdefault(player_code(l["t"]), []).append(l)
    drop = []
    for legs in by_player.values():
        legs.sort(key=lambda l: -(l.get("ask") or 0))
        drop.extend(legs[1:])
    return drop

def player_code(ticker: str) -> str:
    code = ticker.split("-")[2]
    return code.rstrip("0123456789")
```

---

## 8. Shadow-output schema

**`cla407.pm_leg.v1`**: one row per graded ticket-leg.

| Field | Type | Meaning |
|---|---|---|
| `combo`, `tag`, `ticker`, `side`, `series` | string | Identity |
| `cls` | string | `pass_qb`, `pass_rec`, `rush`, `td`, `game_total`, `spread`, `team_total`, `moneyline` |
| `game`, `tree`, `unit` | string or null | Kalshi game code, team code, player code |
| `ask`, `ask_src` | number or null, string | Pre-bet ask and where it came from (`grade`, `ledger`, `receipt`) |
| `placed_ts`, `placed_src`, `kickoff_ts`, `lead_h`, `timing` | | PM2 |
| `dir`, `dir_deep`, `window_attempts`, `dir_row_lagged` | | D0 tag and its source row |
| `outcome` | string | `hit`, `miss`, `void` |
| `exp_value`, `line`, `miss_side`, `miss_depth` | | PM1 |
| `action`, `leg_adjust_pp`, `stake_change_usd` | | Always `NONE`, 0, 0 |

**`cla407.pm_ticket.v1`**: one row per graded ticket. Fields: `combo`, `tag`, `stake_usd` (null if unknown), `n_legs`, `n_miss`, `nfl_legs`, `nfl_miss`, `passing_miss`, `flagged_miss`, `stacked_units`, `stacked_co_miss`, `cf` (object keyed by rule: `rm_n`, `rm_hits`, `rm_misses`, `saved`, `mult_lost`), `pm_status` (`OK` or `PM_INCOMPLETE`), `action = NONE`, `stake_change_usd = 0`.

Example row, built from the December 26 ledger fields (values as computed):

```json
{"schema":"cla407.pm_leg.v1","combo":"KXMVECROSSCATEGORY-…","ticker":"KXNFLRECYDSPROT-26DEC26WASMIN-WASSDIGGS3-15","side":"yes","cls":"pass_rec","game":"WASMIN","tree":"WAS","unit":"WASSDIGGS3","ask":0.88,"ask_src":"grade","timing":"PRE","dir":"DIR_NONE","dir_row_lagged":true,"outcome":"miss","miss_side":"UNDER_LINE","action":"NONE","leg_adjust_pp":0,"stake_change_usd":0}
```

The extract files in `CLA-407_scripts/` (`dec_nfl_legs_v2.jsonl`) carry these fields under short names (`t`, `s`, `o`, `g`, `team`, `dd`, `natt`, `lagged`).

---

## 9. Promotion criteria

Nothing reaches a live ticket, a Dabble slip or model code until Blaine has seen it and said yes. The standing bar is a forward, out-of-sample, cluster-robust t of 3.0 or more, a ledger entry, a paper test on single contracts, and the December 28–February 25 holdout left untouched.

| Rule | Needs | Kill rule |
|---|---|---|
| D0 | Stays "no action". It is reopened only if a charted direction source appears and passes CLA-218 §8 | Drop the stand-in tags at week 8 of 2027 if no label source exists |
| PM1–PM4, A1 | Research-side logging only. No promotion is needed to run them in shadow. Moving A1 into the live audit as a warning needs Blaine's yes | — |
| P1 | 300+ real stacked player-units from 40+ NFL games, graded. The dropped legs' **joint** miss with the kept leg must be at least 3 times the independent product, with t ≥ 3.0 clustered by game. The multiplier cost must be shown in dollars at the requested stake. A paper test on single contracts is not meaningful for a pair rule; use a paper ticket replay instead | If the joint-miss ratio is under 1.5 after 300 units, drop P1 |
| R6 (PROT under 96c) | Covered by CLA-394's G1 gate and its own promotion path | — |
| R7 (in-play) | Already an audit BLOCK. The task is to find why in-play legs still reached tickets (CLA-396) | — |

**Registered before any December 27+ result was opened.** For the next NFL slates whose results are released for research: (a) pre-game passing legs in flagged trees will hit within ±3 points of unflagged legs relative to ask, pooled over 10+ flagged trees; (b) stacked player-units with a miss will show a co-miss share of 30% or more.

---

## 10. What was verified, what was not, and limits

**Verified in this session**

- Every number in sections 3–4, from the saved extracts and inline `jq` passes.
- Order-id timestamps against 56 known placement times: maximum gap 58 s, median 2 s.
- No ticket in the review has a leg dated December 27 or later (filtered on the ticker date token; the latest is 26DEC26).
- Grading completeness: all 87 tickets have zero unfinalized legs in the pass used.

**Not verified**

- Miss direction itself (no source on disk; NEEDS SCRAPER). Every "direction" result is about the CLA-218 stand-in.
- Direction rows for the two December 26 games are the lagged week-15 rows (as of week 14). A current row could flag a team that the lagged row did not.
- Stakes for 26 tickets, asks for 291 ticket-legs, and `expiration_value` for 304 of 372 distinct prop legs are missing from the files read.
- The Python in §7.2 was not run.
- Whether the in-play legs were placed by design (the `LIVE` tickets) or by accident (CLA-396's D26LATE case). The tag says which tickets were meant to be live; the other in-play legs came from tickets placed after one of their games had started.

**Limits**

- **Small, clustered sample.** Flagged pre-game legs came from three trees in two games. Every flag-level number in §4.1 is descriptive.
- **Ticket counterfactuals remove legs without rebuilding the ticket.** A real builder would refill to the target multiplier with other legs, and those legs could miss too. "Saved" is an upper bound.
- **Ask as forecast.** Earlier briefs found the ask about 1 point above the true leg probability. "Hit minus ask" therefore reads about 1 point pessimistic for every group equally.
- **Ledger traps.** `legs_all.jsonl` counts cash-outs as wins. This review takes outcomes only from the Kalshi leg-grade rows, and uses the ledger for times, asks and stakes only.
- All arithmetic is in `jq`; there was no independent re-implementation.

---

## 11. Files

All under `research/claude_architect/reports/CLA-407_scripts/`.

| File | Rows | Content |
|---|---:|---|
| `nfl_tickets_graded.jsonl` | 277 | Leg-grade rows with an NFL leg, all legs ≤ Dec 26 (before de-duplication) |
| `nfl_tickets_dedup.jsonl` | 208 | One graded pass per ticket, with `unf` and `nmiss` |
| `fills_slim.jsonl` | all fills | Combo, stake, tag, placement `ts`, multiplier |
| `la_nfl_slim.jsonl` | NFL ledger rows | Times, asks, stakes from `legs_all.jsonl` |
| `receipts_slim.jsonl` | 67 | Pre-bet receipt asks and costs (no outcomes) |
| `kickoffs.jsonl` | 61 | Kalshi game code to kickoff (UTC epoch), weeks 13–16 |
| `order_times.jsonl` | 571 | UUIDv7 order-id timestamps per combo |
| `exp_values.jsonl` | | Kalshi settlement values for Dec 14–26 NFL legs |
| `dec_nfl_ticket_legs.jsonl` | 864 | December NFL ticket-legs with tree, class and direction tag |
| `dec_nfl_legs_v2.jsonl` | 864 | Same, with ask fill, stake, placement time, kickoff, timing |
| `README.md` | | Program bodies and command shapes |
