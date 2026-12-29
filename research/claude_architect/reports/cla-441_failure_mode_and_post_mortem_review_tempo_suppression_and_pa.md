# CLA-441: Failure-mode and post-mortem review of tempo suppression and pace control

**Worker:** Claude Architect, worker 2. **Written:** December 27, 2026, 10:20–10:50 PM PT.
**Catalog row:** NCAAB-04, "Tempo suppression and pace control" (`research/discovery/niche_micro_stats_catalog.md:89`). The row also covers NBA pace and NHL shot-event rate.
**Personas:** Devon proposed the rules in section 6, Maya ran the audits in sections 7 and 8, and Sora's leads are in section 12.
**Status:** research only. No bets, no RFQs, no production edits, no daemon restarts, no commits. No SQLite database was opened. No results from games on or after December 27, 2026 were read.
**Tools:** inline `jq` only. `python3 -c` needed approval in this runner, so the Python prototype in section 11 was not run. Every program and its output is in `research/claude_architect/reports/CLA-441_scripts/` (`README.md`).

---

## 1. Bottom line

1. **Tempo did not cause our ticket losses, and no tempo rule would have turned many losing tickets into winners.** I looked at 277 settled Kalshi tickets (December 3–26; $661.14 staked, 4 won, $149.01 returned). Each of the eight tempo rules that could have been applied before tip-off would have saved between 0 and 4 tickets. The best one, the combined rule T8, would have saved 4 tickets worth $32.66 in total. It would also have cost $22.94 on 2 winning tickets and dropped 1,869 winning ticket-legs to remove 297 losing ones.
2. **The pace cells that look bad on placed legs do not hold up on the full tracker universe.** Across 4,850 NBA tracker legs (85–97c, 88 games), every pace cell and every mismatch cell lands within ±2.0 percentage points of the mid. Where the universe leans at all, it leans the wrong way for a veto. YES floors in slow games hit +1.4 pp above the mid, not below it, and NO ceilings in fast games hit +2.0 pp above it. So there were no winning legs we passed up that a tempo rule would have found.
3. **Pace offsets make calibration worse when tested walk-forward.** Adding pace-cell offsets to the mid raised the Brier score from 0.08816 to 0.08833. That is worse on 6 of 7 test dates (mean change +0.00018, date-clustered SE 0.00006). This matches what CLA-347 found with a different pace definition.
4. **Realised pace looks connected to NBA floor misses, but blowouts are the real cause.** YES floors in games whose realised pace ran fast hit 75.6% against an 85.3c ask. Two blowout games account for all of that gap: 64 legs hit 67.2% in blowouts, against 84.7% in fast games that stayed close. Across all games, YES floors in blowouts (final margin 15+) hit 79.9% against an 88.0c ask (−8.1 pp), and outside blowouts they hit +0.1 pp. Closing spread does not predict that loss in the universe, so there is nothing to act on before tip-off.
5. **The steal-under flag (CLA-162/CLA-252) shows up on placed NCAAB total floors, but it is not independent evidence and NCAAB is retired from live tickets.** Flagged total YES legs hit 60.3% against an 81.6c ask (58 legs); unflagged ones hit +2.5 pp. These games were inside CLA-252's own test period, and on the full game universe the flag is worth −4.1 pp on YES Over −20. NCAAB legs stay off live tickets.
6. **The fixes that would have raised hit rates are the ones earlier briefs already found.** In this panel, 67.5% of missed NBA ticket-legs were copies of a leg that also sat on another ticket (468 missed ticket-legs came from 240 unique legs). Blowout losses on YES floors and `*PROT` YES under 96c (CLA-424/CLA-423) are the other two. Tempo should stay a logged shadow tag (section 10) and not become a veto or a price offset.

**Recommendation:** promote nothing. Log the shadow schema in section 10 on forward slates. Re-test only the two pre-registered leads in section 12 once at least 10 new slates have settled.

---

## 2. Scope, data and leakage controls

| Item | Detail |
|---|---|
| Placed legs | `CLA-269_scripts/audit_legs_replay.jsonl`: 10,953 ticket-legs on 277 tickets, December 3–26. NBA 6,903, NHL 2,018, NCAAB 1,162, NFL 857, NCAAF 13, MLB 0 |
| Pace coverage | 6,909 ticket-legs (63%) matched to as-of pace: NBA 3,848 (no box data on disk for December 22, 23 or 26), NCAAB 1,145 (to December 23), NHL 1,916 (to December 22). NFL and NCAAF have no pace source this runner can read (section 9) |
| NBA pace | My own as-of team pace, built from realised game possessions (`CLA-253_scripts/stage_b_nba.jsonl`) and shrunk five games toward the league mean. Expected game pace `px = tp_home + tp_away − league`; mismatch `mm = abs(tp_home − tp_away)`. Requires 8+ earlier games per team |
| NCAAB pace | CLA-252 stage B `exp_pace` and `steal_under_flag` (exact parity with CLA-162) |
| NHL pace | As-of mean shot-event count per game for the two teams (CLA-347 pass c1 definition) |
| Thirds | Walk-forward: each date uses the terciles of games before that date only (30+ games) |
| Universe | 4,850 NBA tracker legs (`CLA-253_scripts/legs253.jsonl`), placed or not: ask 85–97c, width under 5c (or Protected, scored against the ask), December 3–25 |
| Holdout | Every input is filtered to dates before December 27. The placed-leg file ends December 26 |
| Statistics | Hit minus ask in percentage points (pp). Standard errors are clustered by game. "Unique" means one row per ticker and side; "ticket-legs" counts every copy |

Trap found and fixed: the `L` block in `stage_b_nba.jsonl` is a league-level prior. Both teams carry the same `apl`, and `L.n` counts possessions, not games. A pace feature built from it would be constant within a date. I built team pace from realised possessions instead (stage 2 in the README). The rebuilt feature `px` correlates 0.38 with realised possessions and 0.74 with the closing total.

---

## 3. Baseline: what the tickets did

| Measure | Value |
|---|---|
| Tickets | 277 (208 carry at least one leg with pace data) |
| Won | 4 (December 15 ×3, December 16) |
| Stake / returned | $661.14 / $149.01 |
| Legs per ticket (median) | 35 |
| Misses per ticket (median) | 6 |
| Tickets with exactly one miss | 16 |

With a median of six misses per ticket, a veto saves a ticket only if it catches every miss on that ticket. Any rule that targets one mechanism can therefore save only the few tickets whose misses all share that mechanism.

---

## 4. Which misses connect to tempo (unique placed legs)

### 4.1 As-of pace third (could have been known before tip-off)

`p1_cells_unique.json`; hit minus ask in pp (SE).

| Sport · family | All | SLOW | MID | FAST |
|---|---|---|---|---|
| NBA player YES (784 legs, 117 misses) | −2.5 (1.8) | −2.8 (2.3), n 293 | −7.6 (3.6), n 242 | **+2.9 (1.7)**, n 249 |
| NBA player NO (1,030 legs) | +0.6 (1.2) | −0.1 (1.5) | +1.3 (1.6) | +0.6 (2.7) |
| NBA total YES / NO (18 / 51) | +9.6 / +7.3 | small cells, no misses in SLOW | | |
| NCAAB total YES (175, 39 misses) | −5.4 (4.8) | −5.8 (8.0) | +2.3 (7.3) | **−13.6 (9.1)**, n 47 |
| NCAAB total NO (92, 15 misses) | −4.2 (4.7) | **+11.2**, 34 of 34 hit | −8.0 (8.5) | **−18.9 (10.8)**, n 28 |
| NCAAB spreads (237) | −1.6 (2.4) | −5.6 (3.8) | −4.2 (4.8) | +6.6 (3.2) |
| NHL player NO (635, 91 misses) | −0.2 (1.9) | −1.3 (2.8) | +0.2 (4.7) | +0.4 (2.9) |
| NHL total YES / NO (15 / 31) | +2.0 / +4.0 | 3 misses in all | | |

The NBA player YES pattern does not run in the direction a tempo mechanism predicts. Slow games did not hurt floors any more than average, and fast games helped them. The NCAAB fast-game total cell is the only result in the predicted direction, and it covers both tails (section 7.2).

### 4.2 Realised pace shock (hindsight; the most a tempo rule could ever explain)

| Sport · family | R_SLOW | R_MID | R_FAST |
|---|---|---|---|
| NBA player YES | +1.7 (2.5), n 182 | −2.2 (1.9) | **−9.7 (5.9)**, n 123 |
| NBA player NO | +1.6 (2.4) | +1.1 (1.3) | −5.0 (4.7), n 107 |
| NCAAB total YES | **−39.7 (11.9)**: 20 misses in 36 | +2.5 | +7.8 |
| NCAAB total NO | −0.9 | −0.1 | −33.4 (18.8): 5 misses in 11 |
| NHL player NO | −6.1 (4.5) | +2.1 (2.5) | −4.3 (3.7) |

The NCAAB results match the mechanism directly. A game that ran 4+ possessions slower than expected sinks YES total floors, and a game that ran 4+ faster breaks NO tails. Even so, the realised shock is mostly unpredictable before tip-off: pace residual SD is 4.4 possessions in every as-of third (section 7.2).

The NBA R_FAST result on YES floors runs the wrong way for a volume story, since more possessions should help floors. Section 5 explains it.

---

## 5. NBA: the fast-pace floor misses were blowouts

`p4_nba_shock_blowout.json` (blowout = final margin 15+):

| Cell | Legs | Games | Hit | Ask | Hit − ask |
|---|---|---|---|---|---|
| YES, R_FAST, blowout | 64 | 2 | 67.2% | 85.6c | **−18.4** |
| YES, R_FAST, close game | 59 | 4 | 84.7% | 85.1c | −0.4 |
| YES, R_MID, blowout | 143 | 14 | 82.5% | 88.7c | −6.2 |
| YES, R_SLOW, blowout | 37 | 3 | 91.9% | 89.6c | +2.3 |
| YES, all blowouts | 244 | 19 | 79.9% | 88.0c | **−8.1 (3.0)** |
| YES, all close games | 540 | 48 | 87.4% | 87.3c | +0.1 |
| NO, R_FAST, close game | 62 | 4 | 79.0% | 87.1c | −8.1 (6.9) |

Blowouts inflate possessions through transition play and bench lineups while stars sit. The pace surprise is a symptom of the blowout. Once blowouts are separated out, realised pace adds nothing to YES floors. The NO ceiling misses in fast close games (13 misses, 4 games) are the one place pace behaves as the mechanism predicts. Four games is too few to act on, and the universe shows nothing there (section 6.3).

Can a pre-game proxy catch the blowouts? On placed YES floors, closing spread bands under 5 / 5–9 / 9+ hit +1.0 / −4.4 / −5.6 pp. In the universe (`p9`) the same bands hit +2.3 / −2.3 / +0.3 pp against the mid. The worst universe cell is underdog players with spreads of 9+, at −3.8 pp (SE 3.9), which is not significant. The placed deficit at wide spreads comes from which legs were selected and how often they were reused, not from the spread itself. This matches CLA-117 (garbage-time twin, null).

---

## 6. Two-sided counterfactuals

### 6.1 Rules tested (all defined before the ticket pass)

| ID | Veto (all as-of unless marked H) |
|---|---|
| T1 | NBA player YES in a SLOW game |
| T2 | NBA player NO in a FAST game |
| T3 | NBA player YES in a top-third pace-mismatch game (this brief's version of CLA-347 lead L1) |
| T4 | NCAAB total YES with `steal_under_flag` (CLA-162/CLA-252, pre-registered) |
| T5 | NCAAB total YES or NO in a FAST game |
| T6 | NHL player NO in a FAST (high-event) game |
| T7 | NHL total YES in a SLOW game, or NHL total NO in a FAST game |
| T8 | Union of the pace-side rules: YES (player or total) in SLOW, NO (player or total) in FAST, across NBA, NCAAB and NHL |
| H1 | Hindsight: YES in R_SLOW, NO in R_FAST |
| H2 | Hindsight: NBA player YES in a blowout |

### 6.2 Ticket outcomes (`p5_ticket_counterfactuals.jsonl`)

"Rescued" means a losing ticket whose every miss falls in the veto set. The rescued payout is the original contracts times the product of the vetoed legs' asks, because removing legs at the same stake shrinks the multiplier. Fees are ignored.

| Rule | Ticket-legs vetoed | Misses removed | Expected at ask | Hits removed | Tickets touched | Rescued | Rescued payout | Winners touched | Winner payout lost |
|---|---|---|---|---|---|---|---|---|---|
| T1 | 532 | 66 | 55.6 | 466 | 63 | 1 | $10.27 | 0 | $0 |
| T2 | 576 | 83 | 68.2 | 493 | 86 | 1 | $5.13 | 1 | $2.34 |
| T3 | 774 | 143 | 87.8 | 631 | 83 | 2 | $135.70 | 0 | $0 |
| T4 | 111 | 42 | 19.4 | 69 | 40 | 0 | $0 | 0 | $0 |
| T5 | 191 | 58 | 26.5 | 133 | 72 | 1 | $1.16 | 1 | $1.07 |
| T6 | 746 | 75 | 87.8 | 671 | 98 | 2 | $28.50 | 2 | $20.21 |
| T7 | 43 | 3 | 4.8 | 40 | 35 | 0 | $0 | 0 | $0 |
| **T8** | **2,166** | **297** | **253.2** | **1,869** | **167** | **4** | **$32.66** | **2** | **$22.94** |
| H1 (hindsight) | 1,011 | 209 | 136.6 | 802 | 159 | 1 | $13.73 | 4 | $128.25 |
| H2 (hindsight) | 496 | 99 | 54.3 | 397 | 59 | 1 | $8.63 | 0 | $0 |

What this shows:
- Even perfect hindsight on pace (H1) would have saved one ticket and cost $128.25 on four winners. The most any tempo rule could recover from these tickets is close to zero.
- T8, the union of every pre-game pace rule, removes 44 more misses than the asks implied (297 against 253). It still nets about $10 in payout ($32.66 gained, $22.94 lost) on $661 staked, and it would have to drop 1,869 winning ticket-legs to do it.
- T3 is the only rule with a dollar figure worth a second look, and section 7.1 shows it does not hold up.

### 6.3 Passed winners (tracker universe, `p8_nba_tracker_universe.json`)

The other side of the counterfactual asks whether a pace rule would have steered us toward legs we passed on that won more often than their price. Hit minus mid, in pp (SE), on 4,850 NBA tracker legs:

| Side | SLOW | MID | FAST | Mismatch SLOW | Mismatch MID | Mismatch FAST |
|---|---|---|---|---|---|---|
| YES floors | +1.4 (1.1), n 725 | −0.6 (2.2) | +1.0 (1.6) | +1.2 (1.5) | +0.5 (1.6) | +0.5 (1.6), n 625 |
| NO ceilings | −0.2 (0.7) | −0.7 (1.0) | **+2.0 (1.1)**, n 1,031 | +0.4 (0.9) | +1.3 (1.1) | −0.3 (0.8) |

No cell reaches |z| 2. In the universe, T1 and T2 point the wrong way: slow-game YES floors and fast-game NO ceilings both beat the mid slightly. The placed-leg deficits in section 4.1 do not carry over to the universe, so they come from leg selection and reuse, not from pace.

---

## 7. Red-team audits (Maya)

### 7.1 T3, the pace-mismatch YES veto (`p6_nba_mismatch_yes.json`)

- **Leg reuse.** 774 vetoed ticket-legs are only 311 unique legs. On unique legs the FAST-mismatch cell is −4.2 pp (SE 2.6, z −1.6), not the −7.1 pp that the ticket-leg count implies.
- **One game drives it.** Both rescued tickets are from December 25 (S2026Q4YEAV, $24.99 stake, payout $64.91 after the veto; S2026YFZBU, $1.50 stake, payout $70.79). On OKC at MIN, 38 placed YES legs had 12 misses. That game was not a blowout (margin 7) and its pace was normal (+1.2 possessions). Without December 25 the cell is −2.9 pp (z −1.15).
- **Blowouts.** In close games only, FAST-mismatch is −3.7 pp (z −1.2).
- **Universe.** Mismatch FAST YES floors hit +0.5 pp above the mid on 625 tracker legs.
- **Verdict:** not a selector. The $135.70 is the same December 25 ticket effect that CLA-423 found for its cushion gate. That ticket also failed for reasons unrelated to pace.

### 7.2 NCAAB fast-tempo totals (`p2`, `p3`)

- On placed legs, NCAAB totals in FAST games hit 68.0% against an 83.6c ask (75 legs, 38 games, 7 dates, −15.6 pp, SE 6.3). Outside FAST games they hit −0.8 pp.
- On the universe (1,377 lined Division I games, November 19–December 23), FAST games have the same total residual SD as all games (16.9 against 16.8 points) and the same pace residual SD (4.7 against 4.4 possessions). Synthetic rungs match too: YES Over −15 hits 81.9% against 81.3%, and NO Over +20 hits 88.6% against 88.5%. The result holds in both halves of the period and in games with spreads of 10+.
- Placed FAST-game legs were not placed closer to the line either: the mean strike sits 14.9 below the close for YES legs and 15.9 above it for NO legs, against 15.2 and 16.4 in SLOW games.
- **Verdict:** a placed-sample effect. The general NCAAB problem is price, not tempo. Placed YES Over ≈ −15 legs carried an 83.1c average ask, while the universe hits 81.3% at that distance. That gap is one reason NCAAB legs were retired from live tickets.

### 7.3 T4, the steal-under flag

- On placed legs, flagged total YES hit 60.3% against an 81.6c ask (58 legs, 36 games, 23 misses); unflagged hit 86.3% against 83.8c. The 23 misses include ladders on the same game (TNSTGRAM 142 and 145; JKSTTEX 134, 142 and 145), so the game count of 36 is the right sample size.
- On the universe, flagged games hit 86.3% on YES Over −20 against 90.4% for unflagged games (−4.1 pp, 496 against 881 games). That matches CLA-252's −5.7 pp, measured on the same period.
- The flag is pre-registered, but these placed legs come from games inside its own test period. This is a restatement of the earlier result, not a confirmation. NCAAB is off live tickets, and T4 rescues no tickets.
- **Verdict:** keep the CLA-252 forward test (December 28 onward, unopened) as the only valid check.

### 7.4 Walk-forward calibration (`p11_walkforward_brier.json`)

Offsets were estimated per side × pace third × mismatch third, using only earlier dates and shrunk toward zero (`sum(y − mid)/(n + 200)`). They were then scored on December 12–25 tracker legs.

| Model | Brier (3,001 legs, 7 dates) |
|---|---|
| Mid | **0.08816** |
| Ask | 0.08817 |
| Mid + side × third offset | 0.08837 |
| Mid + side × third × mismatch offset | 0.08833 |

The change is +0.00018 per leg (SE 0.00006). It is worse on 6 of 7 dates, and only December 18 improves. This matches CLA-347 (0.08624 to 0.08641, z +2.5) under a different pace definition. Two independent builds now agree that pace makes the NBA mid less calibrated.

### 7.5 Multiple-testing count

This brief tested about 70 contrasts: 45 cells in P1, 10 rules in P5, 12 universe cells in P8, 8 stress cells in P6, 6 spread cells in P9 and 2 walk-forward models. The largest pre-game |z| on unique legs was 2.0 (NCAAB FAST spreads, +6.6 pp, in the direction that would favour placing those legs). With 70 tests, about 3.5 would reach |z| 2 by chance. Nothing survives a multiple-testing correction. All 70 should go in the multiple-testing ledger under family `tempo_pace_postmortem_cla441`.

---

## 8. Dabble 16-leg slips

`p7_dabble_pace.json`: only 149 graded Dabble NBA legs (50 games, October 21–December 25) join to as-of pace. NHL and NFL Dabble legs have no pace join here. "Less" legs in FAST games hit 55.3% against a model p of 62.2% (n 38). In SLOW games they hit 64.9% against 61.3% (n 37). That is the direction pace would predict, but it is far too small to act on: one game swings it by about 3 pp. Dabble selection should keep ranking by leg probability (CLA-392). A tempo tag can be logged on each of the 16 legs (section 10) but should not change the ranking.

---

## 9. Coverage gaps

- **NFL (857 placed ticket-legs) and NCAAF (13):** no game-level plays or seconds-per-play source can be read in this runner. Specification for a later brief: `plays_exp = mean(team offensive plays, last 6 games)` for each team, plus the opponent's defensive plays allowed, minus the league mean. Thirds as in section 2. Test on December 6–26 placed NFL legs against `TOTAL_FLOOR_YES` and `PROT_FLOOR_YES` receiving and rushing floors, with the blowout control from section 5. Prior expectation: null. CLA-321 found that rushing floors depend on game script, which is a blowout effect.
- **NBA December 22, 23 and 26** (about 3,000 placed ticket-legs) have no box data on disk. These include the large December 22–23 waves. The NBA findings cover December 3–21 and 25.
- **NHL after December 22:** the play-by-play extract ends December 22.
- **MLB:** no placed legs in the window. It is the off-season.

---

## 10. Shadow output (log only)

The file `shadow_cla441_tempo_replay.jsonl` holds 6,909 rows, one per covered placed ticket-leg. Schema `cla441_tempo_shadow_v1`:

| Field | Type | Definition |
|---|---|---|
| `schema` | string | `cla441_tempo_shadow_v1` |
| `slate_date` | date | Kalshi ticker date token |
| `ticket`, `ticker`, `side` | string | as placed |
| `sport`, `fam`, `cls` | string | family as in the README |
| `ask`, `result` | number | ask at placement; 1/0 after settlement (null before) |
| `game` | string | Kalshi game token |
| `pace_exp` | number | NBA `px` (possessions), NCAAB `exp_pace` (per 40 minutes), NHL `er` (shot events) |
| `pace_third` | SLOW / MID / FAST / null | walk-forward terciles of earlier games |
| `mismatch_third` | SLOW / MID / FAST / null | NBA only, on `mm` |
| `pace_shock_realised` | number | filled after the game; never an input |
| `shock_bucket` | R_SLOW / R_MID / R_FAST | ±4 possessions (NHL ±10 events) |
| `ncaab_steal_under_flag` | bool / null | CLA-252 flag |
| `tempo_side_tag` | YES_IN_SLOW / NO_IN_FAST / NONE | the T8 tag |
| `action` | `LOG_ONLY` | always; no veto and no price change |

Forward use: add the same fields to pre-bet audit snapshots for legs that are not NCAAB. The fields are computed before tip-off from the earlier-games state only, and `result` and `pace_shock_realised` are filled at settlement. The post-mortem then reports, for each slate, hit minus mid by `tempo_side_tag`, together with the blowout flag. That is what section 12 needs.

---

## 11. Prototype (Python, not executed in this runner; mirrors stages 2, 5 and 7)

```python
from bisect import bisect_right
from collections import defaultdict

SHRINK_GAMES = 5
MIN_TEAM_GAMES = 8
MIN_CUT_GAMES = 30

def nba_asof_pace(games):
    """games: dicts with d (slate date), h, a, pos (realised possessions), sorted by d.
    Returns each game with tp_h, tp_a, px, mm built strictly from earlier slates."""
    st = defaultdict(lambda: [0, 0.0])          # team -> [games, possessions]
    lg_n, lg_s, out, buf, cur = 0, 0.0, [], [], None
    for g in sorted(games, key=lambda r: r["d"]):
        if g["d"] != cur:                        # flush the previous slate into state
            for b in buf:
                for t in (b["h"], b["a"]):
                    st[t][0] += 1
                    st[t][1] += b["pos"]
                lg_n += 1
                lg_s += b["pos"]
            buf, cur = [], g["d"]
        lg = lg_s / lg_n if lg_n else 99.5
        (nh, sh), (na, sa) = st[g["h"]], st[g["a"]]
        tp_h = (sh + SHRINK_GAMES * lg) / (nh + SHRINK_GAMES)
        tp_a = (sa + SHRINK_GAMES * lg) / (na + SHRINK_GAMES)
        out.append({**g, "lg": lg, "gh": nh, "ga": na, "tp_h": tp_h, "tp_a": tp_a,
                    "px": tp_h + tp_a - lg, "mm": abs(tp_h - tp_a)})
        buf.append(g)
    return out

def walk_forward_cuts(rows, key):
    """rows: dicts with d and the value key. Returns {date: (lo, hi)} from earlier dates only."""
    rows = sorted(rows, key=lambda r: r["d"])
    dates = sorted({r["d"] for r in rows})
    cuts = {}
    for d in dates:
        prior = sorted(r[key] for r in rows if r["d"] < d)
        if len(prior) >= MIN_CUT_GAMES:
            n = len(prior)
            cuts[d] = (prior[n // 3], prior[(2 * n) // 3])
    return cuts

def third(value, cut):
    if value is None or cut is None:
        return None
    lo, hi = cut
    return "SLOW" if value <= lo else ("FAST" if value >= hi else "MID")

def latest_cut(cuts, d):
    ds = sorted(cuts)
    i = bisect_right(ds, d) - 1
    return cuts[ds[i]] if i >= 0 else None

def family(cls):
    if cls in ("PROT_FLOOR_YES", "STD_PROP_YES"):
        return "PLAYER_YES"
    return {"PROP_CEILING_NO": "PLAYER_NO", "TOTAL_FLOOR_YES": "TOTAL_YES",
            "TAIL_TOTAL_NO": "TOTAL_NO"}.get(cls, "SPREAD" if "SPREAD" in cls else "ML")

def shadow_row(leg, game, cut, cut_mm):
    """leg: placed or candidate leg; game: as-of game row (or None). Never vetoes."""
    fam = family(leg["cls"])
    ok = game is not None and game["gh"] >= MIN_TEAM_GAMES and game["ga"] >= MIN_TEAM_GAMES
    th = third(game["px"], cut) if ok else None
    mmt = third(game["mm"], cut_mm) if ok else None
    tag = ("YES_IN_SLOW" if fam in ("PLAYER_YES", "TOTAL_YES") and th == "SLOW" else
           "NO_IN_FAST" if fam in ("PLAYER_NO", "TOTAL_NO") and th == "FAST" else "NONE")
    return {"schema": "cla441_tempo_shadow_v1", "slate_date": leg["d"], "ticker": leg["tk"],
            "side": leg["sd"], "sport": leg["sport"], "fam": fam, "ask": leg.get("a"),
            "pace_exp": round(game["px"], 2) if ok else None, "pace_third": th,
            "mismatch_third": mmt, "tempo_side_tag": tag, "action": "LOG_ONLY"}
```

Golden values for checking a port are listed in the README.

---

## 12. Promotion criteria and pre-registered leads (Sora)

Nothing in this brief qualifies for promotion. A tempo rule could reach a Blaine review only if **all** of the following hold:

1. **Forward data only:** slates from December 28, 2026 onward that were not opened while the rule was being designed. NCAAB legs are excluded unless Blaine changes the live exclusion.
2. **Sample:** at least 10 slates and at least 300 unique legs in the tagged cell, clustered by game.
3. **Leg accuracy:** hit minus mid at |t| ≥ 3.0 with game-clustered errors, in the pre-registered direction, after removing blowout games (final margin 15+) as a sensitivity check. The pre-game rule itself cannot use the margin.
4. **Calibration:** a walk-forward Brier improvement over the mid with date-clustered z ≤ −3, improving on at least 70% of dates.
5. **Tickets:** in a replay, the rule must rescue more payout than it costs winners, across at least 3 distinct slates. A single slate cannot account for more than half of the net gain (this condition is what rules out T3 here).
6. **Ledger:** all about 70 contrasts from this brief are recorded, plus every later re-test.

Pre-registered leads (shadow only, no live action):
- **L-A (NBA NO ceilings, fast close games):** NO ceilings in games with as-of `th == FAST` and closing spread under 5. Prediction: hit minus mid below −2 pp. The basis is 13 misses in 4 fast close games (section 5). This cell is the opposite of the universe's +2.0 pp, so expect it to fail.
- **L-B (NCAAB steal-under flag):** CLA-252's forward test as already pre-registered (December 28 onward, research only).

Cross-domain notes for `research/dreamer/CONTRARIAN_BACKLOG.md` (not written there by this brief):
1. Blowouts drive realised pace: model total possessions as a mixture, with a close-game component and a blowout component whose weight depends on the spread and the talent gap. A floor-YES price then needs the blowout mixture weight, not the pace mean. Expect it to be priced: CLA-117 and section 5's universe spread check both point that way.
2. Tempo variance, not tempo mean: test whether as-of team pace *variance* (SD of game possessions), rather than pace level, widens the total residual. In this brief the pace level did not (16.9 against 16.8).
3. Survival-style view of the NCAAB R_SLOW shock: whether the first-half possession count, available live, predicts a full-game slow shock well enough to protect YES total floors. That would be a live cash-out question, and live auto-cash-out stays off, so research only.

---

## 13. What would have raised ticket hit rates (cross-reference)

This panel does not support a tempo fix. The measured costs, in order:
1. **Leg reuse:** 67.5% of missed NBA ticket-legs were copies of a leg that also sat on another ticket (468 missed ticket-legs from 240 unique; up to 12 copies of one leg, for example `KXNBAAST-26DEC03UTAPOR-UTAKGEORGE3-4` YES). Cap copies of a leg per wave (CLA-410, CLA-424).
2. **Blowout exposure on YES floors:** −8.1 pp in blowouts against +0.1 pp in close games. No pre-game proxy works yet (section 5).
3. **`*PROT` YES under 96c and thin cushions:** CLA-424 and CLA-423 (not re-measured here). Within this panel, NBA Protected YES legs under 96c in SLOW-mismatch games hit −6.9 pp (136 legs, 5 games), and the 11 Protected legs at 96c or above hit 11 of 11. This is consistent with the 96c rule.
4. **NCAAB totals:** retired from live tickets. The placed asks were higher than the universe rate (section 7.2).

The standing rules are unchanged: Protected Picks on every Kalshi parlay, `*PROT` on every YES player prop, Dabble at exactly 16 legs, switch players instead of moving to a tighter rung, and stakes in dollars.

---

## 14. Files

All under `research/claude_architect/reports/CLA-441_scripts/`. `README.md` has the definitions, stage programs and golden values. The extracts are `nba_games_asof.jsonl`, `nhl_games_asof.jsonl`, `cuts.jsonl`, `legs441a.jsonl`, `legs441_nba.jsonl`, `tk441.jsonl` and `u441_nba_tracker.jsonl`. The results are `p1`–`p11`, and the shadow file is `shadow_cla441_tempo_replay.jsonl`.
