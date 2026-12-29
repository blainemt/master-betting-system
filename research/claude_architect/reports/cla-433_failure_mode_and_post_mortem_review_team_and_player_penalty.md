# CLA-433 — Failure-mode and post-mortem review: team and player penalty-drawing rate (catalog NHL-06)

Claude Architect, Worker 2. Written December 27, 2026, about 10:07 to 10:40 PM PT. This is research only: no bet, RFQ, production edit, daemon action or commit was made. No SQLite database was opened. No result for a game on or after December 27, 2026 was read. All numbers come from inline `jq` over flat files that earlier briefs wrote. Python needed approval in this runner, so no Python ran. Programs, run order and golden values are in `CLA-433_scripts/README.md`.

## 1. Verdict

**Penalty-drawing information did not cause the losses on our placed NHL tickets, and no pre-bet penalty rule would have rescued one.**

- **The mechanism is real but only visible after the game.** NO player-ceiling legs whose own team drew 4+ power-play chances hit **72.9%** against an 85.0% ask. That is 122 unique placed legs, −15.2 points against the other legs, z −4.7. These legs are 33 of the 91 unique NO-prop misses. Across the full offered Kalshi universe, each realised own-team chance costs an 85c+ NO leg **1.7 points**.
- **The pre-bet forecast is too weak to use.** In December, the date-centred expected-chances index correlates **0.055** with realised own chances (CLA-154 found 0.148 over the season). A perfect forecast would be worth about 0.6 points per SD. The forecast we actually have is worth about 0.2–0.4 points. Detecting that at z 3 would take roughly 46,000 legs per arm.
- **Ticket counterfactuals.** Even an oracle that knew every team's realised power-play chances in advance and dropped the affected NO props rescues **0 of 147** NHL-bearing tickets. Those tickets carried a median of 6 misses each. Every pre-bet penalty rule tested rescues at most 1 ticket while dropping 425–774 winning ticket-legs.
- **The placed-leg "high index" cell is a selection artefact.** Placed NO legs on high-index teams ran −6.4 points against the mid. Unplaced legs offered on the same flag ran **+3.6**, and the full offered universe is flat. A veto would have pushed selection away from the passed winners.
- **Walk-forward Brier.** On 1,533 out-of-sample offered NO legs (10 dates), four pre-bet penalty features all score worse than the mid (0.12754): 0.12762 to 0.12806.
- **Bug found.** The CLA-244 shadow flag `PP_CHANCES_HIGH` (`xo/lo_r ≥ 1.08`) drifts upward through the season. The monthly mean index went 1.005, 1.037, 1.096, so the flag fired on **66%** of December placed NO legs. The shadow flag should be date-centred (§6.1) before it is counted toward its 30-date kill check.
- **Dabble:** one shadow lead only. Dabble *under* (less) legs on players who rarely take penalties (as-of `tk60` < 0.481) hit **57.6%** against a slip probability of 71.8% (125 legs, −15.4 points against other unders, z −2.3). The sign is the same in both halves (−17.6, −11.6). It is partly a role proxy: these players skate 1.5 minutes more per game. It is not promotable, and the Kalshi market prices the same flag (+1.2 points against the mid).
- **Standing-order fit.** No NHL `*PROT` series exists (CLA-341), and player NO ceilings are barred. So today the topic touches only Kalshi NHL game boosters (spread NO, totals, team totals), Dabble NHL props and auditing. The one rule that would have raised NHL ticket hit rates is the standing order already in force: dropping every NHL player NO ceiling. In replay it lifts the NHL-bearing ticket win count from **2 to 11 of 147**, at about $0 net cash on the same stakes (§5).

**Recommendation:** reject NHL-06 as a selector or veto for any leg class. Keep three zero-dollar post-mortem tags (`PP_CHANCE_GAME`, `PP_HEAVY_GAME`, `PEN_TAKEN`) for loss attribution. Fix the index drift in the CLA-244 shadow flag. Log the Dabble low-taker under lead (S3) as a shadow test with a TOI control (§8).

## 2. Scope, data and sample sizes

Sports: NHL only; this catalog row has no NBA/NFL/NCAAB/NCAAF/MLB counterpart. No soccer, tennis or UFC.

| Panel | Source | Window | n |
|---|---|---|---|
| Placed NHL ticket-legs | `CLA-269_scripts/audit_legs_replay.jsonl` | Dec 3–26, 11 slate dates | 2,018 ticket-legs on 147 tickets ($306.98 staked) |
| Unique placed NHL legs with an ask | same, `group_by(ticker, side)` | | 778 (655 matched prop NO legs, 123 game legs) |
| Offered Kalshi NHL points legs | `CLA-154_scripts/kl154.jsonl` + `CLA-244_scripts/fwd26_legs.jsonl` | Dec 3–26, 15 dates | 2,428; 2,326 NO legs with width ≤ 5c; 442 of them placed |
| As-of penalty features | `CLA-244_scripts/stage_b_asof.jsonl` | Sep 29 – Dec 26 | 611 games, 21,995 skater-games |
| Graded Dabble NHL legs | `CLA-341_scripts/dabble_nhl_crew.jsonl` | Oct 28 – Dec 17, 31 dates | 404 with slip probability; 403 matched |

Placed NHL ticket-legs by class: 1,704 player NO ceilings (802 points, 641 goals, 261 assists), 95 alt-spread NO, 102 tail-total NO, 52 total/team-total YES floors, 35 moneyline legs, 30 points YES. 1,729 of 1,734 prop legs joined to a skater row. The 5 unmatched legs are all Dec 11.

The 147 NHL-bearing tickets won 2 (all-legs-hit definition; Protected Picks refunds are not modelled). The miss count per ticket had a median of 6: 6 tickets had 1 miss, 13 had 2, and 108 had 4 or more. Ten lost tickets missed only on NHL legs.

## 3. Feature definitions (exact, all strictly pre-game)

| Name | Definition | Source field | Cut points (November, fixed before any December leg) |
|---|---|---|---|
| `xo` | own expected power-play chances: shrunk own drawn rate × opponent's shrunk taken rate / league rate (CLA-154/244 builder) | stage_b `xo_h`, `xo_a` | — |
| `lo_r` | league chances per team-game over the last 150 games before the date | stage_b `lo_r` | — |
| `xr` (own index) | `(xo/lo_r) / mean over all team-games on that date of (xo/lo_r)` | built in P2b | L < 0.9502 ≤ M < 1.0488 ≤ H |
| `xrg` (game index) | `((xo_h+xo_a)/(2·lo_r)) / date mean of the same` | P2b | L < 0.9600 ≤ M < 1.0368 ≤ H |
| `dr60` | player's penalties drawn per 60, shrunk 200 minutes | stage_b `dr60` | L < 0.437 ≤ M < 0.654 ≤ H |
| `tk60` | player's penalties taken per 60, shrunk 200 minutes | stage_b `tk60` | L < 0.481 ≤ M < 0.671 ≤ H |

Realised (post-mortem only): `own_ppo` (own team's net power-play chances), `game_ppo` (both teams), `took` / `drew` (player's own penalties), `pim`.

## 4. Failure-mode findings

### 4.1 Miss attribution on placed NHL legs (after the fact)

Unique placed NO player-ceiling legs (655; hit 86.1% vs ask 86.0%) by the own team's realised power-play chances:

| Own chances | n | Hit | Ask | Gap | Misses |
|---|---|---|---|---|---|
| 0–1 | 157 | 91.7 | 85.7 | +6.0 | 13 |
| 2 | 201 | 88.6 | 85.5 | +3.0 | 23 |
| 3 | 175 | 88.0 | 87.4 | +0.6 | 21 |
| 4 | 62 | 72.6 | 83.1 | −10.5 | 17 |
| 5+ | 60 | 73.3 | 87.0 | −13.7 | 16 |

4+ vs the rest: −15.2 points (SE 3.3 date-clustered, z −4.7). A player who took a penalty in the game: −6.1 vs +1.3 (94 legs, z −2.0). One misconduct-level game (10+ PIM) among 655 legs, and it hit. Power-play variance moves misses between games rather than adding them. The 4+ cell has about 15 excess misses, and the 0–3 cells have about 16 fewer misses than their asks imply.

Tags over all 284 missed NHL ticket-legs (124 unique legs):

| Tag | Ticket-legs | Unique |
|---|---|---|
| Prop NO, own chances 4+ (`PP_CHANCE_GAME`) | 63 | 33 |
| Prop NO, rung 1 (any point / goal / assist) | 80 | 28 |
| Prop NO, other | 82 | 33 |
| Alt-spread NO (only 1 in a game with 8+ chances) | 23 | 11 |
| Moneyline YES | 16 | 6 |
| Tail-total NO | 7 | 5 |
| Total/team-total YES floor | 6 | 3 |
| Points YES | 7 | 5 |

Penalty-connected misses (`PP_CHANCE_GAME` or `PP_HEAVY_GAME`): 64 of 284 ticket-legs (22.5%).

The six one-miss tickets are the near-misses where one fix could have flipped a ticket. Three missed on an NHL NO ceiling, with own-team chances of 3, 2 and 1, so none was power-play driven. The other three missed on NBA legs.

### 4.2 Pre-bet flags on placed legs

All contrasts are flag vs rest, gap against the ask, with date-clustered SE.

| Flag | Flag n, gap | Rest n, gap | Diff | z |
|---|---|---|---|---|
| Own index H, NO props | 315, −2.1 | 340, +2.5 | −4.6 | −1.55 |
| Player draw rate H, NO props | 235, +1.7 | 420, −0.5 | +2.2 | +0.67 |
| Player draw rate L, NO props | 198, −2.8 | 457, +1.6 | −4.4 | −2.20 |
| Player take rate H, NO props | 174, +3.1 | 481, −0.8 | +3.9 | +1.26 |
| Game index H, tail-total NO | 21, +9.5 | 22, −0.3 | +9.8 | +1.74 |
| Game index H, alt-spread NO | 21, −21.5 | 22, +8.4 | −29.9 | −2.28 |

None reaches |z| 3, and six tests were run on this panel alone.

The spread cell is falsified by its own mechanism. Its 9 misses came from 7 games, and 8 of the 9 had only **3–5 realised power-play chances**, so the whistle did not cause them. CLA-339 found expected chances null against the DraftKings close on 634 team-games for the same leg types.

The tail-total cell runs the wrong way for a whistle story: more expected chances, *more* NO Over hits.

### 4.3 Two-sided counterfactual: passed winners in the offered universe

Offered Kalshi NHL points NO legs, width ≤ 5c, gap against the mid:

| Own index | Placed n, hit, gap | Unplaced n, hit, gap | All n, gap |
|---|---|---|---|
| H | 175, 75.4%, **−6.4** | 721, 85.9%, **+3.6** | 896, +1.6 |
| M | 124, 87.9%, +6.4 | 449, 79.5%, −2.6 | 573, −0.7 |
| L | 143, 84.6%, +4.3 | 714, 83.1%, +0.2 | 857, +0.9 |

The placed H shortfall reverses in the unplaced legs that carry the same flag. A pre-bet H veto would have blocked 721 passed legs that beat their mid by 3.6 points. The cell is game clustering inside our own selections, not a property of the statistic. Player draw and take terciles are flat in the universe: −0.7 to +1.7 points.

### 4.4 Calibration, Brier and walk-forward

Offered NO legs by mid (width ≤ 5c):

| Mid bin | n | Hit | Mid | Ask | Brier (mid) | Brier (ask) |
|---|---|---|---|---|---|---|
| < 80 | 813 | 70.6 | 71.7 | 72.5 | 0.20336 | 0.20346 |
| 80–85 | 415 | 88.2 | 82.6 | 83.4 | 0.10796 | 0.10695 |
| 85–90 | 551 | 87.5 | 87.5 | 88.3 | 0.10947 | 0.10975 |
| 90–95 | 512 | 92.8 | 92.1 | 93.0 | 0.06733 | 0.06729 |
| 95+ | 35 | 97.1 | 95.7 | 97.0 | 0.02764 | 0.02725 |

At 85c+ the own index splits the legs H 89.4% (mid 90.0), M 89.7% (89.8) and L 91.5% (89.8); n 414 / 273 / 411. At 90c+ the split is H 92.5% (92.3), M 91.0% (92.2) and L 95.0% (92.4); n 214 / 133 / 200. M sits below H at 90c+, so the ordering is not monotone. A realised 4+ chance game at 85c+ hit 86.1% against an 89.9 mid (294 legs), and the rest hit 91.8%.

Walk-forward: expanding window, one-parameter logistic offset on `logit(mid)`, fit on earlier dates only, 10 test dates, 1,533 legs.

| Feature | Brier | Dates better than mid |
|---|---|---|
| Mid only | **0.12754** | — |
| Own index H flag | 0.12806 | 5 of 10 |
| Low-draw player flag | 0.12768 | 5 of 10 |
| High-take player flag | 0.12762 | 4 of 10 |
| Own index slope (`xr − 1`) | 0.12797 | 1 of 10 |

Bound: the realised slope is −1.7 points per own chance (85c+ legs, n 1,098). Pre-bet expected chances have an SD of 0.36 across December team-games, and the forecast correlation with realised chances is 0.055–0.148. A perfectly calibrated forecast moves a leg by about 0.6 points per SD; the one we have moves it 0.2–0.4.

### 4.5 Ticket counterfactuals (147 NHL-bearing tickets)

Each rule drops the NHL legs it selects. A lost ticket is rescued only if every kept leg hit and at least two legs remain. Payout after a drop is `contracts × Π(ask of dropped legs)`.

| Rule (pre-bet unless marked oracle) | Legs dropped | Misses dropped | Winners dropped | Tickets rescued | Rescued payout | Winner tickets shaved (cost) |
|---|---|---|---|---|---|---|
| R1 own index H on NO props | 851 | 106 | 745 | 1 | $11.22 | 1 ($22.36) |
| R2 low-draw player NO props | 516 | 91 | 425 | 1 | $15.17 | 1 ($14.45) |
| R3 game index H on spread NO | 50 | 21 | 29 | 0 | $0 | 1 ($0.53) |
| R1 + R3 | 901 | 127 | 774 | 1 | $11.22 | 2 ($22.89) |
| R7 rung-1 points/assist NO | 116 | 41 | 75 | 0 | $0 | 0 |
| **O1 oracle: NO props with own chances 4+** | 206 | 63 | 143 | **0** | $0 | 0 |
| O2 oracle: any NHL leg in an 8+ chance game | 152 | 33 | 119 | 0 | $0 | 0 |
| **R4 all NHL player NO ceilings (standing order)** | 1,704 | 225 | 1,479 | **9** | $28.95 on $10.89 staked | 2 ($29.72) |
| R0 no NHL legs at all | 2,018 | 284 | 1,734 | 9 | $28.95 | 2 ($31.08) |

The oracle shows the ceiling: even perfect penalty knowledge flips no ticket, because the tickets that failed had other misses too. R4, which is already the standing order, is the only rule that changes ticket hit rate: 2 → 11 of 147 (1.4% → 7.5%). Cash is about neutral on the same stakes (+$28.95 rescued, −$29.72 off the two winners' multipliers). That fits the brief's priority of true hit probability over quote EV. This repeats the CLA-340 and CLA-424 conclusion that the leg *family* and ticket size are the levers, not a micro-stat.

### 4.6 Dabble NHL props (16-leg accuracy)

Dabble NHL legs in 16-leg slips hit 69.4% against slip probability 69.5% (373 legs), so they are calibrated overall. By market: points under 54.4% vs 66.8% (68 legs), shots under 57.1% vs 65.2% (105), assists under 77.5% vs 77.5% (120), goals under 97.1% vs 91.7% (34).

| Cell (signed: + favours the slip pick) | Flag n, mean | Rest n, mean | Diff | z | Early (Oct 28–Nov) | December |
|---|---|---|---|---|---|---|
| Own index H, signed by over/under | 150, +10.3 | 253, +2.0 | +8.3 | 1.49 | −3.2 (z −0.4) | +21.6 (z 3.3) |
| Unders on low-take players (`tk60` < 0.481) | 125, −14.2 | 201, +1.2 | −15.4 | −2.28 | −17.6 (z −2.2) | −11.6 (z −1.1) |
| Points unders on low-take players | 25, −34.9 | 42, 0.0 | −34.9 | −3.46 | — | — |
| Realised own chances 4+, signed | 106, +11.4 | 297, +2.8 | +8.6 | 1.34 | — | — |

- The index cell flips sign between halves, so it is rejected.
- The low-take under cell holds its sign in both halves but does not reach z 3 overall. Its z −3.46 points subcell was picked after the fact from 4 markets, so it is not evidence.
- Low-take players average 17.5 minutes of ice time against 16.0 for high-take players (r −0.15 between `tk60` and TOI). Part of the cell is therefore "Dabble unders on top-six skaters", a role effect.
- Kalshi's NO points legs on the same flag sit at +1.2 points against the mid. The miss is in the Dabble slip probability, not in the hockey.

## 5. Fixes ranked by impact on winning each leg

1. **Keep the standing order that removes NHL player NO ceilings** (already live policy). Replay: 225 missed ticket-legs removed, NHL-bearing ticket wins 2 → 11. No penalty refinement adds to this: O1 ≤ R4 on every count.
2. **No penalty-based veto or selector** for Kalshi NHL game boosters. Spread NO, tail-total NO and team-total legs show no whistle mechanism in their misses (§4.2). Keep using the existing booster gates (CLA-341: switch game, never a tighter rung).
3. **Dabble:** do not use any penalty feature for Dabble selection. Put the low-taker under cell into a shadow test with an ice-time control. If it survives, the fix belongs in the slip probability for skater unders (a role/TOI term), not in a penalty rule.
4. **Auditing:** add the three post-mortem tags so future NHL losses are attributed in seconds. Fix the CLA-244 index drift so its forward kill check counts the right legs.

Not caused by this topic, but visible in the same data:
- Rung-1 NO legs (any point / assist) hit 57.6% vs a 71.0% ask and 50% vs 85.3%.
- Leg reuse: the McDavid 3+ points NO miss (Dec 3) sat on 13 tickets and the O'Reilly 2+ NO miss on 12 (see CLA-339/340/424).

Both are already covered by standing orders and earlier briefs.

## 6. Prototype

### 6.1 Date-centred index (replaces `xo/lo_r ≥ 1.08`)

```python
# Unexecuted port of P2b; jq in CLA-433_scripts/README.md is the reference.
def date_centred_index(games_on_date):
    """games_on_date: list of dicts with xo_h, xo_a, lo_r, all strictly pre-game."""
    raw = [(g["xo_h"] / g["lo_r"], g["xo_a"] / g["lo_r"]) for g in games_on_date]
    m = sum(a + b for a, b in raw) / (2 * len(raw))
    out = []
    for g, (h, a) in zip(games_on_date, raw):
        xrg = ((g["xo_h"] + g["xo_a"]) / (2 * g["lo_r"])) / m
        out.append({"gid": g["gid"], "xrh": h / m, "xra": a / m, "xrg": xrg,
                    "xrh_b": bucket(h / m, 0.9502, 1.0488),
                    "xra_b": bucket(a / m, 0.9502, 1.0488),
                    "xrg_b": bucket(xrg, 0.9600, 1.0368)})
    return out

def bucket(x, lo, hi):
    return None if x is None else ("L" if x < lo else "M" if x < hi else "H")
```

Edge rule: on a date with fewer than 4 games, centre on the last 14 days of team-games instead (no such date occurred Dec 3–26). The cut points are frozen at the November terciles and re-estimated only by an explicit, ledgered version bump.

### 6.2 Post-mortem tagger (`CLA-433_scripts/stage_pm_tag.jq`, ran on 2,018 rows)

```python
def pm_tags(leg):
    t = []
    prop_no = leg["kind"] == "prop" and leg["side"] == "no"
    if prop_no and (leg.get("own_ppo") or 0) >= 4: t.append("PP_CHANCE_GAME")
    if (leg.get("game_ppo") or 0) >= 8:           t.append("PP_HEAVY_GAME")
    if (leg.get("took") or 0) > 0:                t.append("PEN_TAKEN")
    if (leg.get("pim") or 0) >= 10:               t.append("MISCONDUCT_EXIT")
    if prop_no and leg["rung"] == "1":            t.append("RUNG1_TIGHT")
    return t
```

Output counts on Dec 3–26: `PP_CHANCE_GAME` 206, `PP_HEAVY_GAME` 152, `PEN_TAKEN` 226, `RUNG1_TIGHT` 671, `MISCONDUCT_EXIT` 1. 152 of 284 missed ticket-legs carry at least one tag.

Realised chances come from `stage_a2_espn.jq` (CLA-244), which rebuilds net chances from ESPN penalty plays. It matched ESPN's official count on 609 of 634 team-games.

### 6.3 Shadow-output schema `cla433.nhl06_pm.v1` (one row per ticket-leg)

```json
{"schema":"cla433.nhl06_pm.v1","ticket":"S2026…","tk":"KXNHLPTS-26DEC16NYICOL-COLNROY10-2","side":"no",
 "cls":"PROP_CEILING_NO","ser":"PTS","rung":"2","game_date":"2026-12-16","gid":2026020548,"team":"COL","home":1,
 "ask":0.90,"y":0,
 "pre":{"xr":0.971,"xr_bucket":"M","xrg":0.92,"xrg_bucket":"L","dr60":0.509,"tk60":0.519,"flags":[]},
 "post":{"own_ppo":3,"opp_ppo":3,"game_ppo":6,"drew":0,"took":1,"pim":2,"tags":["PEN_TAKEN"]},
 "action":"SHADOW_ONLY_ZERO_DOLLARS"}
```

This is the real row for the one-miss ticket `S20267EJDBIRETADOPK3R` (Dec 16). `pre` must be written before the first leg of the slate is placed, and the `pre` block of a stored row is never rewritten. `post` is filled by the grader after final. Dabble rows use the same schema with `side` = `more`/`less` and `ask` replaced by `pf`.

## 7. Promotion and kill criteria

Nothing here is proposed for promotion. Shadow tests, criteria fixed now:

| Test | Arm | Promote only if (all) | Kill if |
|---|---|---|---|
| S1 date-centred own index H, NO legs, offered universe (not placed) | gap vs mid, flagged minus rest | forward t ≤ −3.0 on ≥ 30 new dates and ≥ 1,500 flagged legs; walk-forward Brier better than mid on ≥ 60% of dates; same sign in both halves; Blaine sign-off | after 30 dates, t > −1.0 or Brier worse than mid |
| S2 game index H, Kalshi NHL booster legs | hit vs mid | as above with ≥ 300 flagged booster legs | after 30 dates or 300 legs, t > −1.0 |
| S3 Dabble unders on `tk60` < 0.481 | hit − pf, with as-of TOI/60 in the slip model as control | forward t ≤ −3.0 on ≥ 30 new Dabble dates *after* the TOI control; both halves same sign | TOI control removes ≥ 70% of the gap, or forward t > −1.0 |

All arms are paper only. No result from December 27, 2026 onward may be opened before the backtest-05 holdout rules allow it. Each test counts as one version in the multiple-testing ledger.

## 8. Multiple-testing ledger entries (this brief)

16 pre-bet tests: 6 placed-leg contrasts (§4.2), 4 walk-forward features (§4.4), 2 Dabble cells (index, low-take unders) plus 4 low-take subcells by market (§4.6). A Bonferroni z bar at 16 tests is about 2.95. The highest pre-bet |z| is 3.46, the post-hoc points-under subcell (25 legs), and the 3.3 December half of the Dabble index cell, which reverses in the other half. Neither counts as a pass. Realised-information cells (own chances 4+, penalty taken) are attribution, not tests.

## 9. Maya (red-team) audit of this report

- **Look-ahead.** The November cut points were applied to October Dabble legs (the early half), a small look-ahead in cut placement only. It does not apply to any Kalshi leg (all Dec 3+). The date centring uses only pre-game values for all teams on that date.
- **Price anchor.** Placed-leg tables use the ticket ask (the only quote in the audit replay). Universe tables use the mid after the 5c width filter. At 85c+ the ask runs about 0.9 points above the mid, consistent with CLA-103.
- **Clustering.** All standard errors cluster by date. Ticket-level outcomes are not independent across waves, because the same leg sits on many tickets, so ticket counts are descriptive.
- **Protected Picks.** Ticket "won" means every leg hit. A Protected Picks refund on one miss is not modelled, which understates rescued value for R4.
- **Sample.** 11 placed slate dates and 15 offered dates. The universe panel overlaps CLA-154 and CLA-244 legs, so §4.4 is not independent of their nulls. It is the same answer on a corrected index.

## 10. Sora note (open exploration, 3 bullets for `EXPLORATION_LOG.md`, not written there by this worker)

- Penalty variance is a *redistribution* risk. It moves misses between games, not their total, so it matters for same-game stacking. A same-team NO pair was 0.155 residual-correlated in CLA-154 and 0.21 for power-play pairs in CLA-340. It barely matters for single-leg pricing.
- Hypothesis for Maya: Dabble skater unders are mispriced for heavy-TOI forwards. Test `pf` calibration by as-of TOI/60 tercile, which is independent of penalties.
- Dead end: whistle-driven alt-spread NO misses. The flagged games' misses had low realised power-play counts.
