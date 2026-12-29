# CLA-330 — Leg-Selection Rules: Exact self-created share of all shot attempts

**Author:** Claude Architect (Worker 8) · **Date:** 2026-12-27 (PT) · **Catalog item:** NBA-08
(`research/discovery/niche_micro_stats_catalog.md:62`) · **Follows:** CLA-145 (walk-forward validation, verdict
null) and CLA-235 (shadow prototype)

Research, spec and prototype only. No bet, RFQ, database, daemon, production file, commit or push was touched.
Outcomes of games on or after December 27 were not opened: today's tickets are read for legs, quotes and stakes
only, through a field whitelist.

Evidence tags: **[V]** computed in this session by an executed program · **[R]** read from a repo file or an
earlier report · **[U]** not verified here.
Tooling: Python is refused in this runner. Every number tagged [V] comes from inline `jq` programs (saved in
`CLA-330_scripts/`). The Python port in that folder has **never been executed**.

Terms. A *rung* is the stat threshold of a leg ("10+ points"). *PROT* is a Kalshi protected series
(`KXNBAPTSPROT`, `KXNBAASTPROT` and so on). The *mid* is the average of bid and ask. A *tight quote* is two-sided
and under 5c wide. A *floor* is a YES leg priced or rated 85% or more; a *ceiling* is a NO leg. "± x" is one
standard error, clustered by date for real legs and by game for box-score rows. "Points" after a ± means
percentage points of hit rate unless the row says scoring.

---

## 1. Summary

**Self-created shot share gets no weight in leg selection. It does not change a probability, a rank, a veto or
a stake. Its only use is as a label that says which context checks apply to a leg, and three of those checks
are worth a forward test.**

1. **The stat is still a twin, and the twin is still null on its own.** No charted share is on disk [R]. The
   play-by-play twin (`scs20`) leaves floor Brier unchanged to five decimals (0.07266 with and without it, 1,441
   walk-forward floors) [V]. On 48 real-leg cells by creation tier, 3 reach two standard errors where chance
   gives 2.2, and none does at 90c+ (§4.1) [V].
2. **Placed protected points floors miss equally in every tier.** 152 placed `KXNBAPTSPROT` YES legs hit 76.3%
   against an 86.8% ask. High, mid and low creation tiers run 9 to 10 points under their ask alike. Creation
   tier does not say which protected floor will fail (§4.3) [V].
3. **Lead F1, star creators and the spread.** For players in the high tier averaging 20+ points, a history-only
   ladder was right when the team was favoured by 8+ (50 of 51 floors) and wrong when it was an 8+ underdog
   (38 of 44, rated 92.4%). Slope: −6.2 ± 2.4 points of hit rate per 10 points of spread, against −0.4 ± 1.0 for
   everyone else. Real Kalshi legs point the same way with no power: legs against the script hit 20 of 26 at an
   89.0% ask, legs with it 23 of 26 at 88.9%. Placed protected legs do not confirm it (3 of 6 on favourites).
   Shadow only (§4.4) [V].
4. **Lead F2, teammates' assist floors when the primary creator sits.** 52 real YES legs hit 82.7% against a
   91.9% ask (−9.2 ± 3.5), spread over 12 dates. The matching NO legs ran +3.8 ± 2.3. One of 24 cells in that
   pass. Shadow only (§4.5) [V].
5. **Lead F3, which stat to take from a star creator.** On the plain series, star creators' assist floors hit
   98 of 101 (97.0% against a 91.7% ask, +5.4 ± 1.7, same in both date halves, 26 players). Their points floors
   hit 73 of 86 (84.9% against 89.5%). This is the only price-level result here above three standard errors,
   and the class was defined on the same dates. Shadow only (§4.6) [V].
6. **The "finisher needs his creator" veto is rejected.** When the primary creator sits, high- and mid-creation
   teammates score 2.3 to 3.0 points above their own mean (z about 4). Low-creation teammates score exactly
   their mean (+0.07 ± 0.44), and their floors still hit 54 of 58. Kalshi points asks already carry the bump
   (§4.5) [V].
7. **Points floors on different players are independent, creator and finisher included.** Teammates
   −0.024 ± 0.015, primary creator with a teammate +0.001 ± 0.027, opponents +0.002 ± 0.016, across games
   +0.001 ± 0.005. No same-team restriction is needed (§4.7) [V].
8. **Right tail.** With the creator out, high- and mid-creation teammates reach 10 over their mean 13.1% of the
   time against 7.5%. A history-only ladder then overrates their NO ceilings (90.0% hit, rated 94.1%). The ask
   does not (57 of 64 at 89.8%). Use the mid, never a history number, on those legs (§4.8) [V].
9. **Dabble.** 153 graded NBA legs with a tier: high 66.7%, mid 63.5%, low 59.6%, about one standard error
   apart. No selection rule. The slip stays at exactly 16 legs (§4.9) [V].
10. **Today, concentration is the measurable issue, as CLA-326 found.** 28 tickets stake $80.88 on 296 distinct
    NBA prop legs and 123 players. 76 players each sit on more than 25% of the stake. One lead touches a large
    share: Julius Randle 10+ points as an 11.5-point underdog rides on $34.47. No leg today meets the tested
    definition of the creator-out assist flag (§4.10) [V].

Rule set `cla330.v1` (§5) is shadow-only. Every row carries `p_shift = 0` and `stake_delta_usd = 0`. A tagger
ran on today's tickets and wrote 296 leg rows and a slate audit [V]. Its first run used too wide an absence
window and flagged five assist legs that the evidence does not cover; a second read caught it and the
corrected files are the reference (§7.4).

**Decisions for Blaine** (nothing changes until he says yes):

- Whether F3, F1 and F2 go to paper tests on single contracts (§10). F3 is the one worth the slot.
- Whether to adopt a dollar cap per player per slate (§5.6, E1; the same 25% CLA-326 proposed).
- Whether legs carrying a forward-test flag should be limited to one ticket per wave while the test runs (E3).

---

## 2. Scope, data and method

Sport: NBA only. The stat has no counterpart in NFL, NHL, NCAAB, NCAAF or MLB. Products: Kalshi protected combos
on the 100x to 1000x ladders, and Dabble 16-leg slips.

| Source | Use | Size [V] |
|---|---|---|
| `CLA-235_scripts/wf235.jsonl`, `feat235.jsonl`, `pg235.jsonl` | Out-of-fold points ladder, as-of features, box lines | 2,507 player-games, 28 test dates (Nov 11–17, Dec 1–25), 184 games, four chronological folds |
| `CLA-141_scripts/tot141.jsonl` | Closing spread and total per game | 341 games; sign checked against box margins (home favourites won by 6.3 on average) |
| `CLA-145_scripts/legs145.jsonl` | Real plain-series Kalshi legs (points, threes, rebounds, assists), last pre-tip bid and ask, production probability, result | 9,892 legs, Dec 3–25, 15 dates; 4,389 after the one-leg rule below |
| `CLA-305_scripts/ticket_legs_rung.jsonl` | Every leg of 561 real tickets with ask and result | 152 distinct placed `KXNBAPTSPROT` YES legs on 6 dates; 67 join to a feature row |
| `CLA-088_scripts/legs_u.jsonl` | Graded Dabble legs | 476 NBA legs; 153 join, 13 dates |
| `CLA-235_scripts/fwd_dec26.jsonl` + Dec 26 scoreboard | Graded December 26 points legs, pre-game spread | 70 legs with an ask and features |
| `data/real_bets/2026-12-27_D27_*.json` | Today's 28 placement receipts. Fields read: tag, stake, ticker, series, side, player, rung, bid, ask, model probability, game, start time, injury status. No result field | 1,427 NBA prop slots, 296 distinct legs |
| `CLA-235_scripts/shadow_nba08_2026-12-27.jsonl` | The NBA-08 shadow feed for today (features through Dec 25) | 424 player rows |
| `data/raw/nba_v2/scoreboard/2026-12-27.json` | Today's pre-game spreads (file written 12:01 AM PT, before any tip; odds and team codes only) | 12 games |

Method:

- **Leg probability.** The Kalshi mid, per CLA-265 and CLA-274 [R]. The box ladder is a reference only; it loses
  to the mid (CLA-235 §10.3 [R]).
- **One leg per player-game.** Box rows: the tightest multiple-of-5 points rung the out-of-fold base ladder
  rates 85%+ (`f85`, 1,441 legs), 90%+ (`f90`, 1,152) and the lowest NO ceiling rated 90%+ (`c90`, 2,499). Real
  legs: tight quotes only, then the tightest rung at the stated ask floor per player, game, market and side.
  This is the CLA-235 rule against stacked rungs [R].
- **Walk-forward.** Ladder weights for a test fold were fit on earlier folds only (CLA-145 fits, unchanged).
  Features use earlier games only. The "primary creator" for a game is picked from earlier games only.
- **Thresholds were not fitted here.** Tier cuts 0.19 and 0.34 are CLA-145's. The 20-point star line is CLA-234's.
  The 8-point spread line is CLA-326's. All three were set before this brief looked at any outcome, though
  CLA-145's cuts came from the same season.
- **Holdout.** Results through December 26 only.

Not on disk: a charted self-created share; box scores for Nov 18–30, Dec 22–24 and Dec 26; as-of injury files
for past slates. Because of the last gap, "creator out" in the backtest is a realised absence, not a listed one
(§11).

---

## 3. Definitions

| Name | Definition |
|---|---|
| `scs20` | The NBA-08 twin: (unassisted non-tip makes + misses weighted by the league unassisted share of their ESPN shot type) / all attempts, last 20 games before the slate (CLA-235 §3) |
| Tier | low if `scs20` < 0.19, high if ≥ 0.34, else mid |
| Star creator | high tier and a 20-game points mean of 20 or more |
| `scpg` | Self-created attempts per game: `sc36 × min20 / 36` |
| Primary creator | The team's highest `scpg` among players who appeared in its previous six games. The live tagger applies this as a date cut (December 15 for today's slate; §7.4) |
| Creator out | Backtest: the primary creator logged no minutes. Live: he is listed Out. "Fresh" is the first game missed; "continuing" is the second to sixth |
| Spread bucket | `fav8` if the player's team is favoured by 8 or more at the close, `dog8` if an underdog by 8 or more, else `close` |
| Against the script | A star creator's points YES floor on a `dog8` team, or his points NO ceiling on a `fav8` team |
| `p_leg` | The mid of the leg's own quote. The only probability the rules use |
| Hit − ask | Mean of (result − ask). Positive means the leg class beats its price |
| Efficiency `e` | `ln(ask) / ln(hit rate)`. Multiplier bought per unit of miss risk; 1.0 is a fairly priced leg |
| Stake share | Stake of all tickets holding any leg of the player ÷ the slate's total stake |

---

## 4. Evidence

### 4.1 Creation tier alone, real Kalshi legs [V]

Plain series, tight quotes, one leg per player-game, market and side, ask ≥ 90c, Dec 3–25 (15 dates):

| Market, side | High tier: legs, hit, ask, hit − ask | Mid tier | Low tier |
|---|---|---|---|
| Points YES | 84, 88.1%, 91.7%, −3.6 ± 3.3 | 38, 89.5%, 91.8%, −2.4 ± 4.3 | 8, 87.5%, 91.0%, −3.5 ± 13.8 |
| Points NO | 125, 88.0%, 92.2%, −4.2 ± 2.2 | 171, 92.4%, 93.2%, −0.8 ± 2.2 | 210, 95.2%, 93.9%, +1.3 ± 1.4 |
| Threes YES | 77, 94.8%, 91.3%, +3.5 ± 2.7 | 30, 93.3%, 91.4%, +2.0 ± 5.0 | 20, 90.0%, 91.8%, −1.8 ± 6.1 |
| Threes NO | 192, 93.2%, 92.9%, +0.3 ± 1.7 | 192, 93.2%, 93.2%, 0.0 ± 2.9 | 168, 93.5%, 93.1%, +0.3 ± 1.6 |
| Assists YES | 172, 94.2%, 93.6%, +0.6 ± 1.3 | 37, 83.8%, 92.5%, −8.7 ± 5.2 | 10, 90.0%, 95.0%, −5.0 ± 9.0 |
| Assists NO | 135, 89.6%, 93.4%, −3.8 ± 2.7 | 173, 94.2%, 94.3%, −0.1 ± 1.1 | 152, 93.4%, 94.9%, −1.5 ± 1.9 |
| Rebounds YES | 120, 90.0%, 92.1%, −2.1 ± 3.4 | 80, 90.0%, 92.7%, −2.7 ± 3.3 | 113, 94.7%, 92.5%, +2.1 ± 1.9 |
| Rebounds NO | 213, 94.4%, 93.9%, +0.5 ± 1.6 | 132, 93.9%, 94.0%, −0.1 ± 2.1 | 134, 96.3%, 93.7%, +2.6 ± 1.9 |

No cell reaches two standard errors. The largest, points NO on high-creation players (−4.2 ± 2.2), is the
35+ slice CLA-145 already traced to 20 legs and logged as a watch item [R].

The same table for the 85–95c band has three cells at two standard errors out of 24: points YES low tier
(+7.6 ± 3.5, 38 legs), rebounds YES low tier (+3.9 ± 1.7, 171 legs) and threes YES mid tier (+7.5 ± 3.1, 77 legs).
Across both bands that is 3 of 48 against 2.2 expected by chance.

### 4.2 Creation tier alone, walk-forward box floors [V]

| Tier | `f85`: legs, players, hit, rated, hit − rated | `f90`: legs, hit, rated, hit − rated |
|---|---|---|
| High | 651, 84, 90.8%, 91.0%, −0.2 ± 1.1 | 576, 94.6%, 94.4%, +0.2 ± 0.9 |
| Mid | 494, 67, 92.9%, 91.5%, +1.4 ± 1.1 | 407, 95.6%, 94.4%, +1.1 ± 1.0 |
| Low | 296, 44, 93.2%, 90.4%, +2.8 ± 1.4 | 169, 95.3%, 93.4%, +1.9 ± 1.6 |
| All | 1,441, —, 92.0%, 91.1% | 1,152 |

Brier score on the 1,441 `f85` floors: base ladder 0.07266, ladder with the twin 0.07266. This repeats
CLA-145 and CLA-235 on a fresh leg definition (85%+, one rung per player-game).

### 4.3 Placed protected points floors [V]

152 distinct `KXNBAPTSPROT` YES legs sat on real tickets across six slate dates. They hit 116 times: 76.3%
against a mean ask of 86.8%. That is the known protected-floor shortfall (the Dec 27 blind-spot pass put it at
z = −3.3 over 819 legs [R]). The question for this brief is whether creation tier sorts it.

67 of the 152 join to a feature row (two dates inside the walk-forward window):

| Split | Legs | Hits | Hit | Ask |
|---|---|---|---|---|
| High tier | 30 | 23 | 76.7% | 87.1% |
| Mid tier | 23 | 18 | 78.3% | 87.0% |
| Low tier | 14 | 10 | 71.4% | 80.8% |
| Star creator | 15 | 9 | 60.0% | 87.6% |
| Everyone else | 52 | 42 | 80.8% | 85.2% |
| Ask 96c or more | 2 | 2 | — | — |
| Ask under 96c | 65 | 49 | 75.4% | 85.4% |

The tiers run 9 to 10 points under their ask alike. Star creators look worse (9 of 15), but 15 legs on two
dates say nothing; by spread bucket they went 3 of 6 on 8+ favourites, 3 of 4 in close games and 3 of 5 on 8+
underdogs. Tier is not a filter for protected floors.

### 4.4 Star creators and the spread (lead F1) [V]

Walk-forward box floors for star creators, by the team's closing spread:

| Bucket | `f85`: legs, hits, hit, rated, hit − rated | `f90`: hits / legs | Scoring vs own mean | Games 10+ over mean | Games 8+ under mean |
|---|---|---|---|---|---|
| Favoured by 8+ | 51, 50, 98.0%, 91.9%, +6.1 ± 1.9 | 51 / 51 | +2.0 ± 1.2 | 19.6% ± 5.4 | 9.8% |
| Inside 8 | 198, 178, 89.9%, 91.4%, −1.5 ± 2.3 | 184 / 198 | −0.5 ± 0.6 | 8.1% ± 1.9 | 18.7% |
| Underdog by 8+ | 44, 38, 86.4%, 92.4%, −6.0 ± 5.0 | 39 / 44 | −2.2 ± 1.2 | 6.8% ± 3.8 | 18.2% |

- Favourite minus underdog: +12.1 ± 5.3 points of hit rate (z = 2.3). 18 and 15 players, 15 and 13 teams.
- Linear slope of (hit − rated) on the spread, per 10 points toward underdog: star creators −6.2 ± 2.4
  (`f85`) and −5.3 ± 2.0 (`f90`); all other players −0.4 ± 1.0 and −0.2 ± 0.9.
- By fold, favourites: 18/18, 13/13, 5/5, 14/15. Underdogs: 11/14, 8/8, 7/7, 12/15.
- Minutes do not explain it on average (−0.0, +0.3 and −0.6 against the 20-game mean). Three of the six
  underdog misses were short-minute games (18, 20 and 24 minutes); three were plain low scoring.
- Other tiers show nothing: mid tier on 8+ favourites −1.9 ± 2.8, low tier +2.6 ± 3.2.

This overturns one piece of folk wisdom. A star on a heavy favourite is not at extra floor risk from sitting
the fourth quarter. In this sample the risk sat with stars on heavy underdogs.

Does the price already know? Real plain-series legs, star creators, ask ≥ 85c, one per player-game:

| Leg | Bucket | Legs | Hits | Hit | Ask | Hit − ask |
|---|---|---|---|---|---|---|
| Points YES | Favoured by 8+ | 12 | 11 | 91.7% | 89.9% | +1.8 ± 7.5 |
| Points YES | Inside 8 | 63 | 54 | 85.7% | 89.4% | −3.7 ± 4.5 |
| Points YES | Underdog by 8+ | 11 | 8 | 72.7% | 89.0% | −16.3 ± 12.7 |
| Points NO | Favoured by 8+ | 15 | 12 | 80.0% | 89.0% | −9.0 ± 11.4 |
| Points NO | Inside 8 | 63 | 54 | 85.7% | 88.7% | −3.0 ± 4.6 |
| Points NO | Underdog by 8+ | 14 | 12 | 85.7% | 88.0% | −2.3 ± 7.6 |

Against the script (YES on an underdog, NO on a favourite): 20 of 26, 76.9% at an 89.0% ask. With the script:
23 of 26, 88.5% at 88.9%. Same direction as the box rows; 26 legs cannot carry a rule. All four markets
together, star-creator YES legs ran +2.3 ± 5.1 on 8+ favourites (54 legs) and −2.9 ± 6.0 on 8+ underdogs (38).

Two checks that did not help: December 26 had no star-creator points leg outside a close game (5 of 5 in
close games), and placed protected legs went 3 of 6 on favourites (§4.3).

Verdict: a lead with a mechanism (opponent strength moves star scoring by about ±2 points) and a consistent
sign in three samples, none of them decisive. It becomes flag S1 and forward test F1.

### 4.5 When the primary creator sits (lead F2) [V]

364 teammate player-games across 59 games had the team's primary creator out (142 fresh, 222 continuing).

**Who gets the points.** Scoring and minutes against the player's own 20-game mean:

| Teammate tier | Creator in: rows, scoring, minutes | Creator out: rows, scoring, minutes |
|---|---|---|
| High | 415, +0.39 ± 0.28, +0.3 | 89, **+3.05 ± 0.72**, +3.6 |
| Mid | 711, −0.06 ± 0.23, −0.2 | 132, **+2.34 ± 0.62**, +1.6 |
| Low | 709, +0.13 ± 0.19, +0.7 | 143, +0.07 ± 0.44, +1.4 |

The bump goes to teammates who create their own shots. Low-creation finishers get 1.4 more minutes and no
more points. This is the one place the stat sorts outcomes cleanly (z about 4 for both upper tiers).

**What it does to legs rated by a history-only ladder:**

| Leg | Teammates, creator in | High and mid tier, creator out | Low tier, creator out |
|---|---|---|---|
| `f85` floor: legs, hit, rated | 936, 91.6%, 91.0% (+0.6 ± 0.8) | 139, 94.2%, 90.7% (+3.6 ± 2.1) | 58, 93.1%, 90.4% (+2.7 ± 3.4) |
| `c90` NO ceiling: legs, hit, rated | 1,835, 94.8%, 94.2% (+0.6 ± 0.5) | 221, 90.0%, 94.1% (−4.0 ± 2.2) | 143, 95.8%, 94.3% (+1.5 ± 1.6) |

The primary creator's own floors are calibrated (308 legs, 92.2% against 91.5%). Low-creation teammates'
floors do not fail when he sits (54 of 58), so a "finisher without his creator" veto has no support.

**What the market does with it.** Real plain-series legs, ask ≥ 85c, teammates of an absent primary creator:

| Leg | Legs | Hits | Hit | Ask | Hit − ask | Hit − production probability |
|---|---|---|---|---|---|---|
| Points YES | 48 | 42 | 87.5% | 88.1% | −0.6 ± 5.1 | +0.7 ± 5.2 |
| Points NO | 109 | 100 | 91.7% | 90.7% | +1.1 ± 2.5 | +1.1 ± 2.6 |
| Points NO, high and mid tier only | 64 | 57 | 89.1% | 89.8% | −0.7 ± 4.0 | −0.8 ± 4.0 |
| Rebounds YES | 90 | 81 | 90.0% | 90.9% | −0.9 ± 2.5 | −0.3 ± 2.4 |
| Threes YES | 56 | 50 | 89.3% | 89.2% | +0.1 ± 4.9 | +0.4 ± 4.9 |
| **Assists YES** | 52 | 43 | 82.7% | 91.9% | **−9.2 ± 3.5** | −8.2 ± 3.5 |
| Assists NO | 77 | 73 | 94.8% | 91.0% | +3.8 ± 2.3 | +4.0 ± 2.3 |

Points, rebounds and threes are priced: the ask and the production probability both absorb the absence. The
assist floors are not. The 52 legs cover 12 dates (never more than nine legs on a date), 30 players; continuing
absences went 29 of 36 and fresh ones 14 of 16. With the creator in, teammates' assist floors ran +1.0 ± 1.4
(173 legs). A plausible reading is that the market lifts teammates' assist ladders for the extra ball-handling
and the made shots to pass to are the ones missing. That is a guess, not a measurement.

It is 1 of 24 cells in its pass, and 3 of those 24 reached two standard errors. It becomes flag S2 and
forward test F2, with no veto until then.

### 4.6 Which stat to take from a star creator (lead F3) [V]

Real plain-series YES legs, tight quotes, ask ≥ 85c, tightest rung per player-game, Dec 3–25:

| Star creators' floors | Legs | Players | Hits | Hit | Ask | Hit − ask | `e` |
|---|---|---|---|---|---|---|---|
| **Assists** | 101 | 26 | 98 | 97.0% | 91.7% | **+5.4 ± 1.7** | 2.84 |
| Points | 86 | 29 | 73 | 84.9% | 89.5% | −4.6 ± 4.9 | 0.68 |
| Rebounds | 91 | 23 | 81 | 89.0% | 90.3% | −1.3 ± 4.2 | 0.88 |
| Threes | 75 | 19 | 65 | 86.7% | 89.4% | −2.8 ± 4.2 | 0.79 |

Checks on the assists row:

- Date halves: 54 of 55 through December 12, 44 of 46 after.
- Rungs: 62 of 63 at 2+, 36 of 38 at 4+.
- By ask band: 36 of 37 at 85–90c (mean ask 87.4%), 31 of 33 at 90–95c (92.2%), 31 of 31 at 95c+ (96.3%).
  Everyone else's assist floors in the same bands: 75 of 87, 90 of 103 and 42 of 44. The gap is widest in the
  85–90c band, which is the band ladder tickets draw from.
- By date: 13 of the 15 dates were perfect. The three misses fell on three different dates and players.
- Clustered by player instead of date: +5.4 ± 1.7 (26 clusters).
- Against the production probability: +6.0 ± 1.7. The model shares the market's view, so this is not a model
  edge; it is a class the price underrates.
- It is specific to star creators. High-tier players under 20 points: 124 of 136 (91.2% against 91.5%).
  Everyone below the high tier and under 20 points: 70 of 83 (84.3% against 90.2%, −5.9 ± 3.5).

Why it might be real: a primary ball-handler's assist count has a hard floor set by how often he has the ball,
and it survives a bad shooting night; his points floor does not. Why it might not: the class was cut on the
same 15 dates, this brief made about 420 looks (§4.11), and the plain series is not the protected series
tickets must use. No placed protected star-creator assist sample was built here [U].

It becomes forward test F3. It is the lead most relevant to "protected star floors": if it holds, the star's
safest leg is his assist floor, not his points floor.

### 4.7 Independence [V]

Standardised residual products between `f85` points floors (1,441 legs, hit 92.0%, rated 91.1%):

| Pair type | Pairs | Clusters | Correlation | Both miss: seen / expected |
|---|---|---|---|---|
| Teammates, same game | 2,339 | 184 games | −0.024 ± 0.015 | 12 / 19.0 |
| Opponents, same game | 2,838 | 183 games | +0.002 ± 0.016 | 18 / 22.8 |
| Different games, same date | 45,187 | 27 dates | +0.001 ± 0.005 | 279 / 363.6 |
| Primary creator × a teammate | 936 | 183 games | +0.001 ± 0.027 | 6 / 7.2 |
| Teammates, high × low tier | 488 | 149 games | −0.043 ± 0.036 | 2 / 4.4 |
| Teammates, high × high | 379 | 162 games | −0.004 ± 0.048 | 4 / 3.3 |
| Teammates, mid × mid | 218 | 116 games | −0.072 ± 0.031 | 0 / 1.6 |

Reading:

- Points floors on different players do not fail together. If anything teammates are slightly negative: one
  ball, one set of shots.
- A creator and the finisher he feeds are not a correlated pair. They may share a ticket.
- Same player, two stats is a different matter. CLA-326 measured +0.31 ± 0.08 between one player's threes and
  points floors [R]. One player is one exposure unit.

### 4.8 Right tail [V]

- **Breakouts come from creators, and the mean already says so.** CLA-235 §8.4: 30+ games happened for 37 of 574
  high-tier chances, 27 of 573 mid and 2 of 427 low [R].
- **Creator out.** High- and mid-creation teammates reach 10 over their own mean in 13.1% ± 2.4 of games
  against 7.5% ± 0.8 with him in; games 8 under the mean fall from 8.2% to 4.5%. Low tier: 4.2% against 5.9%.
  The history-only NO ceiling on those teammates hit 90.0% against a 94.1% rating (§4.5). The real ask did not
  make that mistake.
- **Star creator on a heavy favourite.** 10-over-mean games 19.6% against 8.1% in close games (§4.4). His
  history-only NO ceiling went 43 of 48 (89.6%, rated 93.3%); real NO legs 12 of 15 at an 89.0% ask.
- No right-tail YES leg clears an 85% floor, so none belongs on a ladder ticket.
- Team-level self-created share does not pick tail-total boosters: CLA-145 found a 30-team correlation of 0.20
  (t = 1.1) and nothing walk-forward after December 7 [R].

### 4.9 Dabble [V]

153 of 476 graded NBA legs join to a tier (13 dates; every one sat on a 16-leg slip).

| Tier | Legs | Hit | Slip's own probability | More: legs, hit | Less: legs, hit |
|---|---|---|---|---|---|
| High | 54 | 66.7% | 63.8% | 15, 60.0% | 39, 69.2% |
| Mid | 52 | 63.5% | 61.2% | 29, 62.1% | 23, 65.2% |
| Low | 47 | 59.6% | 61.9% | 21, 66.7% | 26, 53.8% |

Each cell carries 7 to 13 points of standard error. The widest gap (Less on high tier against Less on low
tier, 15 points) is about 1.3 standard errors. No rule. Dabble main lines sit at the player's mean, where
CLA-235 found the ladder has no region and the tier no effect [R].

### 4.10 Today's tickets, pre-game facts only [V]

| Item | Value |
|---|---|
| Tickets, stake | 28, $80.88 |
| NBA prop slots, distinct legs, players | 1,427, 296, 123 |
| Slots by tier | high 34.1%, mid 36.1%, low 25.7%, no feature 4.1% |
| Players above 25% / 50% of the slate's stake | 76 / 47 |
| Largest shares | Yaxel Lendeborg 84.9% (5 legs, 23 tickets), Brandin Podziemski 84.8%, Desmond Bane 80.5%, Daniss Jenkins 79.3%, Zach LaVine 77.6%, Jalen Brunson 76.4% (6 legs, 21 tickets) |
| Teams whose primary creator is listed Out | IND (Tyrese Haliburton), OKC (Shai Gilgeous-Alexander) |
| Top creator out for six or more team games, outside the tested window | ATL (Jalen Johnson, last played Dec 12, six games missed), ORL (Franz Wagner, Dec 12, seven). Their current primary creators, Nickeil Alexander-Walker and Jalen Suggs, are not listed |
| Primary creator Day-To-Day | GS, LAC, LAL |
| Legs on teammates of an absent primary creator | 9 (IND 6, OKC 3) |
| Star-creator legs | 43 (11 assists YES, 5 points YES, 10 rebounds YES, 6 threes YES, 11 others) |
| Player NO ceilings (points, threes, assists, rebounds) | 36, all on owner-requested NO tickets |
| Legs whose mid is under the ticket's requested floor | 92 |
| Legs with a wide or one-sided quote | 28 |
| Most legs on one player on one ticket | 3 (one ticket); 2 on nine others |
| Star-creator legs per ticket | 2 to 16 |

Flags from the three leads:

| Flag | Leg | Mid | Tickets | Stake riding | Share |
|---|---|---|---|---|---|
| S1 against the script | Julius Randle 10+ points YES (BKN +11.5) | 93.0c | 11 | $34.47 | 42.6% |
| S1 against the script | Pascal Siakam 15+ points YES (IND +9.5; quote 6c wide) | 85.0c | 1 | $2.38 | 2.9% |
| S2 creator-out assists | None under the tested six-game window | — | — | — | — |
| A1 model above mid, creator out | Ivica Zubac 6+ rebounds YES (IND; model 96.8%) | 91.5c | 7 | $20.89 | 25.8% |
| S5 watch | Dylan Harper 35+ points NO, Brandon Miller 35+ points NO | 88.5c each | 2, 3 | $6.77, $10.02 | 8.4%, 12.4% |
| F3 class | 11 star-creator assist floors, e.g. Tyrese Maxey 2+ (96.0c, 8 tickets), Darius Acuff Jr. 4+ (93.5c, 8), Donovan Mitchell 2+ (95.0c, 6) | — | — | — | — |

The first run of the tagger used a 16-day absence window in place of six team games. It tagged five ATL and
ORL assist floors with S2, the largest being Anthony Black 2+ assists (mid 93.0c, 14 tickets, $40.78). Johnson
and Wagner have each missed six or more team games, so those legs sit outside the class the 43-of-52 record
describes. The exposure on that leg is real; the evidence does not apply to it.

No result for any of these is known or was looked up.

### 4.11 Ledger of looks in this brief

About 420 cells were read across 14 passes (§4.1: 48; creator-out box cells: about 80; tier and spread: about
75; pairs: 17; real-leg joins: about 110; right tail: 16; star stat choice: 16; placed protected: 17; Dabble:
about 35; December 26: 12). Chance alone gives about 19 cells at two standard errors and about one at three.

Cells at three standard errors or more: the scoring shift to high- and mid-tier teammates when the creator
sits (z 4.2 and 3.8; a mechanism on box scores, not a price edge) and star-creator assist floors against the
ask (z 3.2; one in-sample class). Cells between two and three: star creators on 8+ favourites (+6.1 ± 1.9), the
star-creator spread slope (z −2.6), creator-out assist floors (−9.2 ± 3.5), and about a dozen scattered cells
with no pattern. Nothing here meets the promotion bar of a forward t-statistic of 3.0.

---

## 5. Rule set `cla330.v1`

Status labels: **STANDING** restates an existing order or gate and changes nothing. **SHADOW** is logged with
zero weight and names its forward test. **POLICY** is a variance choice that needs Blaine's decision; it does
not claim to raise hit rate.

### 5.1 The topic: self-created share

| Rule | Status | Text | Evidence |
|---|---|---|---|
| T0 | SHADOW | The charted exact share has weight 0. Do not build the NBA-08 scraper | CLA-145: twin correlates 0.957 with the paid grade [R] |
| T1 | SHADOW | `scs20` and the tier never change a probability, a rank, a veto or a stake | §4.1, §4.2, §4.3 |
| T2 | SHADOW | The tier is a routing label. It decides only which of S1, S2, S3 and F3 apply to a leg | §4.4–4.6 |

### 5.2 Inclusion thresholds for a YES player floor

| Rule | Status | Text | Evidence |
|---|---|---|---|
| I1 | STANDING | YES player props come only from a `*PROT` series; Protected Picks on for the parlay | Standing order |
| I2 | STANDING | The player is not listed Out. Day-To-Day or Questionable is a WARN the placer must see | Pre-bet audit; CLA-235 §7.4 |
| I3 | SHADOW | Tight quote: two-sided, under 5c wide, bid at least 30c | CLA-125, CLA-213 [R] |
| I4 | SHADOW | The leg clears Blaine's requested floor on its **mid**. For a 90% ticket: mid ≥ 90c | Mid is the calibrated number [R]; 92 of today's 296 legs fail it |
| I5 | SHADOW | `p_leg` = mid in every tier. No bonus for a creator, no haircut for a finisher | §4.1–4.3 |
| I6 | SHADOW | When a star creator has both a points floor and an assist floor that pass I1–I4, the builder logs the assist floor as `F3_CANDIDATE`. No preference is applied until F3 passes | §4.6 |

### 5.3 Vetoes

| Rule | Status | Text | Evidence |
|---|---|---|---|
| V1 | STANDING | No player NO ceilings unless Blaine asks. Points NO at 35+ on a high-tier player is tagged S5 | Runbook; CLA-145 watch item |
| V2 | STANDING | Never two rungs of one player's stat on one ticket. If the safer rung is at its cap, switch player | Standing order; CLA-305 [R] |
| V3 | SHADOW | S1: a star creator's points YES on an 8+ underdog, or points NO on an 8+ favourite, is tagged. No veto until F1 passes | §4.4 |
| V4 | SHADOW | S2: a teammate's assists YES when the primary creator is listed Out is tagged. No veto until F2 passes | §4.5 |
| V5 | SHADOW | No veto on a low-creation player's floor because his creator is out | 54 of 58 (§4.5) |
| V6 | SHADOW | S4: points YES at 30+ on a low-tier player is an audit note | 2 of 427 [R] |
| V7 | SHADOW | No veto from creation tier alone, in any market | §4.1 |

### 5.4 Independence requirements

| Rule | Status | Text | Evidence |
|---|---|---|---|
| N1 | SHADOW | Points floors on different players count as independent, teammates included | §4.7 |
| N2 | SHADOW | A primary creator and a teammate he feeds may share a ticket | +0.001 ± 0.027 |
| N3 | SHADOW | All legs on one player are one exposure unit for §5.6. At most two per ticket, tagged `SAME_PLAYER_STACK` | CLA-326 +0.31 ± 0.08; CLA-282 [R] |
| N4 | SHADOW | Legs on teammates of one listed-out creator share one piece of news. They are tagged `creator_out` and counted together in the audit. No cap: their joint behaviour was not tested | §11 |
| N5 | SHADOW | A same-game tail-total booster may sit beside any of these legs. This stat neither qualifies nor disqualifies a game | CLA-145 team-level null [R] |

### 5.5 Right-tail legs and boosters

- B1. No right-tail YES points leg on a ladder ticket (it cannot clear an 85% floor).
- B2. When the primary creator is listed Out, a NO ceiling on a high- or mid-tier teammate is rated at its mid
  only. If the model probability exceeds the mid by 3c or more, the audit writes
  `A1_MODEL_ABOVE_MID_CREATOR_OUT` (the model may not have seen the news).
- B3. A star creator's NO ceiling on an 8+ favourite carries S1. Standing order V1 already keeps it off tickets
  unless Blaine asks.
- B4. Tail-total and alt-spread boosters are chosen by their own rules (BP-88, CLA-298). Nothing here feeds them.

### 5.6 Exposure caps in dollars (POLICY: need Blaine's decision)

These bound what one player or one unproven flag can cost a slate. They do not raise any ticket's win
probability.

| Cap | Proposed value | Today |
|---|---|---|
| E1. One player (all his legs), share of the slate's stake | 25%. On $80.88 that is $20.22 | 76 of 123 players above it; highest 84.9% |
| E2. Star-creator legs per ticket | No cap. Cross-game dependence is zero (§4.7) | 2 to 16 per ticket |
| E3. A leg carrying S1 or S2 while its forward test runs | One ticket per wave | Randle 10+ points on 11 tickets ($34.47). No S2 leg today |
| E4. When a cap binds | Take a different player's floor that passes I1–I4. Never the same player's tighter rung. Any tier is an acceptable replacement | Standing order; §4.1 |

E1 is the same cap CLA-326 proposed from threes legs; this brief reaches it from points and assists legs. It
is one decision, not two.

### 5.7 By product

Legs needed to reach a ladder multiple at a given mean ask, before the RFQ haircut: `ln(multiple) / −ln(ask)`.

| Ladder | Legs at a 90c mean ask | Legs at 93c | Rule notes |
|---|---|---|---|
| 100x | 44 | 64 | I1–I5 on every YES prop; E1 across the wave |
| 250x | 53 | 77 | Same |
| 500x | 59 | 86 | Same |
| 1000x | 66 | 96 | Same; this is where copied legs pile up, so E1 binds first here |
| Dabble 16 | — | — | D1: exactly 16 legs. D2: tier and flags are display only. D3: one leg per player |

At these leg counts a class that runs 5 points under its ask is expensive: forty such legs at a 90c ask cut a
ticket's chance of coming clean by a factor of about ten against the same legs hitting at their ask
((0.85 / 0.90)^40 = 0.10). That is the case for
testing F3 properly: the points-to-assists swap would move a star's leg from the 0.68 class to the 2.84 class
if it holds.

### 5.8 Combo multiplier efficiency

`e = ln(ask) / ln(hit rate)`. Above 1 the leg adds more multiplier than miss risk.

| Leg class | Ask | Hit | `e` | Sample |
|---|---|---|---|---|
| Star creator, assists floor (plain series) | 91.7% | 97.0% | 2.84 | 101 legs; in-sample class |
| Low tier, points NO at 90c+ | 93.9% | 95.2% | 1.28 | 210 legs |
| Star creator, rebounds floor | 90.3% | 89.0% | 0.88 | 91 legs |
| Star creator, threes floor | 89.4% | 86.7% | 0.79 | 75 legs |
| High tier, points floor at 90c+ | 91.7% | 88.1% | 0.68 | 84 legs |
| Star creator, points floor | 89.5% | 84.9% | 0.68 | 86 legs |
| Placed protected points floor, all tiers | 86.8% | 76.3% | 0.52 | 152 legs |
| Teammate assists floor, creator out | 91.9% | 82.7% | 0.44 | 52 legs |

Only the first row is far from 1 in the good direction, and it is unconfirmed. The last two are the costly
classes; the protected one is a known standing issue that tier does not sort.

---

## 6. Worked examples (pre-bet information only; no outcome for today is known here)

### 6.1 With the script: Jalen Brunson 15+ points YES

NY is favoured by 11.5. Brunson is the team's primary creator (`scs20` 0.530, 26.6 points a game): a star
creator on a heavy favourite. Mid 91.5c (ask 93, bid 90). Passes I1–I4 on a 90% ticket. No flag.
The leg sits on 16 tickets, $48.05. Brunson in total (six distinct legs on 21 tickets) carries 76.4% of the
slate. Under E1 that would be held to $20.22, about seven tickets; the rest take a different player (E4).

### 6.2 Against the script: Julius Randle 10+ points YES

BKN is an 11.5-point underdog; Randle is its primary creator (`scs20` 0.408, 20.9 points a game). Mid 93.0c,
model 95.8%. Passes I1–I4. Flag `S1_STAR_CREATOR_AGAINST_SCRIPT`. The rule set does not veto it. What the
record says: history-only floors like this hit 38 of 44, and real legs of this kind 8 of 11. It rides on 11
tickets and $34.47. Under E3 it would be on one.

### 6.3 Two forces on one leg: Pascal Siakam 15+ points YES

IND is a 9.5-point underdog (S1), and its primary creator Tyrese Haliburton is listed Out, which in history
lifts a high-tier teammate by about 3 points. Quote 82 bid, 88 ask: 6c wide, so I3 warns. Model 76.9% against
a mid of 85.0c. The rules resolve it the same way every time: `p_leg` is the mid, the warnings are logged,
nothing is repriced. One ticket, $2.38.

### 6.4 Where the absence window matters: Anthony Black 2+ assists YES

ORL's top creator Franz Wagner is listed Out and last played December 12, seven team games ago. The tested
class stops at the sixth game missed; after that the team's next creator (Jalen Suggs, not listed) counts as
primary. So this leg carries no S2 flag. Black (mid tier) at 2+ assists has a mid of 93.0c and sits on 14
tickets, $40.78, half the slate. The 43-of-52 record does not describe it, and whether long absences behave
like short ones is untested. E1 is the rule that speaks to this leg, not S2.

### 6.5 A capped rung: switch player

Suppose Brunson 15+ is at its cap. The standing order forbids moving to Brunson 20+. The switch helper lists
other quoted floors that pass I1–I4 with no flag. From today's legs: Jaylen Brown 10+ points YES (PHI −8.5,
mid 92.5c, a star creator with the script, on one ticket so far). Tier is not a reason to prefer or avoid a
replacement (§4.1).

### 6.6 A NO ceiling: Dylan Harper 35+ points NO

Owner-requested NO ticket. Harper is high tier at 19.0 points a game, SA −5.5. Ask 90, bid 87, mid 88.5c:
below a 90% floor on the mid (I4). Model 95.3%, 6.8c above the mid. Flags: S5 watch, V2 note. The one
`A1_MODEL_ABOVE_MID_CREATOR_OUT` today is a floor, not a ceiling: Ivica Zubac 6+ rebounds YES (IND, Haliburton
out), model 96.8% against a mid of 91.5c, on 7 tickets.

### 6.7 Post-mortem: a star-creator underdog miss

December 21: a star creator's 10+ floor, team an 11.5-point underdog. He scored 7 in 18 minutes against a
32-minute norm. The feed's `miss_tag` reads `minutes`; the S1 flag was computable before tip. Of the six
star-creator underdog misses in the walk-forward window, three were minutes and three were scoring.

### 6.8 A Dabble slip

Sixteen legs, always. The builder may print the tier beside each NBA leg. It does not add, drop or reorder a
leg for it: high-tier legs hit 66.7% and low-tier 59.6% on about 50 legs each, well inside noise (§4.9).

---

## 7. Prototype

### 7.1 What ran

| Stage | Program | Input | Output [V] |
|---|---|---|---|
| Build | `build_rows330.jq` | CLA-235 ladder replay, features, box lines; CLA-141 closing lines | `rows330.jsonl`: 2,507 player-games with `f85`, `f90`, `c90`, team spread, primary creator and his status |
| A | `stage_a_leg_rules_cut1215_fixed.jq` (reference); `stage_a_leg_rules.jq` (first run) | Pre-game scoreboard odds, the NBA-08 feed, candidate legs | `shadow_cla330_2026-12-27_cut1215_fixed.jsonl` (reference) and `shadow_cla330_2026-12-27.jsonl` (first run, absence window too wide): 296 rows each, every leg joined to a feed row (11 without features) |
| B | `stage_b_audit.jq` | Stage A rows, ticket legs | `audit_2026-12-27_cut1215_fixed.json` (reference) and `audit_2026-12-27.json` (first run): slate totals, per-player stake share, per-ticket counts |
| Analysis | `passes.md` | `rows330.jsonl` and the leg tables in §2 | `p1`–`p8` result files |

Parity [V]: each of the three programs was run a second time from its saved text and compared byte for byte
with the stored output. `rows330.jsonl`, `shadow_cla330_2026-12-27.jsonl` and `audit_2026-12-27.json` are
identical. All 296 feed joins were checked against the receipt's player name: 291 direct, 5 through the
position-suffix retry, no wrong player and no team mismatch.

### 7.2 Logic

```
team_spread[t]  = closing spread from the pre-game scoreboard (negative = favoured)
bucket          = fav8 if spread <= -8 ; dog8 if spread >= 8 ; close otherwise ; na if missing
primary[t]      = feed row with max(sc36 * min20 / 36) among players with features
                  who appeared in the team's previous six games
                  (the jq stage applies this as a date cut; see 7.4)
for each distinct (ticker, side) among the candidate legs:
    f      = feed row for (game code, player token)      # retry without a trailing position code
    tier   = f.features.tier ; star = tier == high and pts_mean20 >= 20
    cout   = primary[f.team] is listed Out and is not this player
    mid    = (ask + bid) / 2 ; floor = 0.90 if any holding ticket's tag has "90" else 0.85
    flags  = []
    I1  YES leg on a non-PROT series                        -> I1_PROT_REQUIRED
    I2  f listed Out / Day-To-Day or Questionable           -> I2_PLAYER_LISTED_OUT / _DTD
    I3  no bid, width >= 5c, or bid < 30c                   -> I3_WIDE_OR_ONE_SIDED_QUOTE
    I4  mid < floor                                         -> I4_MID_BELOW_REQUESTED_FLOOR
    S1  star and points and (YES on dog8 or NO on fav8)     -> S1_STAR_CREATOR_AGAINST_SCRIPT
    S2  cout and assists YES                                -> S2_CREATOR_OUT_TEAMMATE_AST_YES
    S3  cout and points NO and tier != low                  -> S3_CREATOR_OUT_TEAMMATE_PTS_NO
    S4  points YES at 30+ and tier == low                   -> S4_LOW_CREATION_30PLUS_YES
    S5  points NO at 35+ and tier == high                   -> S5_PTS_NO_35PLUS_HIGH_CREATION_WATCH
    V2  NO on points, threes, assists or rebounds           -> V2_PLAYER_NO_CEILING
    A1  cout and model_p - mid >= 0.03                      -> A1_MODEL_ABOVE_MID_CREATOR_OUT
    emit row with p_leg = mid, p_shift = 0, stake_delta_usd = 0, action = NONE
F3 class (derived, no flag): star and assists YES.
```

Stage B sums stakes of the tickets holding any leg of a player (each ticket once) and divides by the slate's
stake. It also counts flags, star-creator legs and same-player legs per ticket.

### 7.3 Python port

`leg_rules_nba08.py` and `test_leg_rules_nba08.py` mirror stages A and B. The tests compare the port with `jq`
outputs on synthetic fixtures (3 games, 17 feed rows, 20 leg slots on 3 tickets, 19 distinct legs) that fire
every flag at least once, plus the suffix retry, a missing spread and a creator excluded by recency.
**The port and its tests have not been executed** (Python is refused in this runner). Run
`python3 -m unittest test_leg_rules_nba08 -v` in the folder before trusting them. The port takes the slate date
as an argument and still uses the 16-day cut described below; it needs the six-game count before any use. The
`jq` stage hard-codes December 27 and its date cut.

### 7.4 Defects found in the stages

A second read of the stage programs against constructed cases found one defect that changed today's output and
several that did not. Full list: `CLA-330_scripts/README.md`.

**The absence window was too wide [V].** The backtest picks the primary creator from the team's previous six
games. The first tagger run used "last game within 16 days" instead. For ATL and ORL those differ: Jalen
Johnson and Franz Wagner last played December 12, and their teams have played six and seven games since
(checked against the games on disk plus the two dates the feed lists as missing). With the cut moved to
December 15, which matches six games for all four teams with a listed-out creator:

| Item | First run | Corrected |
|---|---|---|
| Rows that differ | — | 33 of 296 (16 ATL, 17 ORL) |
| Legs on teammates of an absent primary creator | 42 | 9 (IND 6, OKC 3) |
| S2 flags | 5 | 0 |
| A1 flags | 3 | 1 (Zubac rebounds YES) |
| S1, S5, I3, I4 and every other flag | unchanged | unchanged |
| Audit: creator-out slots across tickets | 158 | 21 |
| Audit: slate totals, tier and market shares, stake shares | unchanged | unchanged |

The corrected files are the reference and every number in §4.10 uses them. A date cut is still a stand-in: a
scheduled version must count team games. The other defects, none of which changes today's rows or audit:

| Defect | Effect | Today |
|---|---|---|
| A scoreboard line with two tokens whose second is not a number (for example a pick'em written as two words) makes the `jq` stage drop every spread read before it | Those teams become `na` and S1 cannot fire. Silent | All 12 lines parsed. The port skips the event instead |
| Numerals are removed from the ticker token, so two teammates with the same initial and surname share a key | The later feed row wins | One such pair on the slate (two Oklahoma City players, both listed Out); no leg sits on it |
| The requested floor is a substring test on the ticket tag | A tag such as `…_900X` would read as a 90% ticket | Only the intended tag families contain `90` |
| Only `Out`, `Day-To-Day` and `Questionable` are recognised | A `Doubtful` player would pass unflagged and would not set `creator_out` | No other status in today's feed |
| A Day-To-Day primary creator does not set `creator_out` | S2 and S3 stay silent for his teammates | Three teams (GS, LAC, LAL) |
| The NO-ceiling note covers points, threes, assists and rebounds | Steals, blocks and double-double NO legs are not tagged | 48 distinct legs |
| A player listed Out can still carry S1 | Two independent flags on one leg | None today |

Fix the absence window and the spread-line defect before any scheduled run; the rest are documented behaviour.

---

## 8. Shadow-output schema (`cla330.rules.v1`)

One JSON line per distinct (ticker, side) on the slate. File: `CLA-330_scripts/shadow_cla330_<slate>.jsonl`.

| Group | Fields | Notes |
|---|---|---|
| Identity | `schema`, `mode`, `slate_date`, `ticker`, `side`, `series`, `mk`, `prot`, `player`, `team`, `game`, `rung` | `mode` is always `shadow`; `mk` is pts, 3pt, ast, reb, pra, stl, blk, dd2 or td3 |
| Quote | `ask`, `bid`, `mid`, `model_p`, `requested_floor` | as read at placement; `mid` null when there is no bid |
| Creation | `tier`, `scs20`, `scpg`, `pts_mean20`, `star_creator`, `feed_status` | from the `cla235.nba08.v1` feed; null without features |
| Context | `injury_status`, `team_spread`, `sb`, `pc_name`, `pc_injury`, `is_pc`, `creator_out` | `sb` is fav8, close, dog8 or na |
| Exposure | `n_tickets`, `stake_riding` | tickets holding this leg; dollars |
| Rules | `flags[]` | the names in §7.2, plus `NO_FEED_ROW` and `NO_FEATURE` |
| Control | `p_leg`, `p_shift`, `stake_delta_usd`, `action` | `p_leg` = mid; the last three are always 0, 0, `NONE` |
| Post-mortem (back-filled) | `result`, `actual`, `minutes`, `miss_tag` | null before the game; `miss_tag` per CLA-235 §3 |

Audit file `cla330.audit.v1` (`audit_<slate>.json`): `tickets`, `slate_stake`, `nba_prop_slots`, `unique_legs`,
`slot_share_by_tier[]`, `slot_share_by_mk[]`, `players[]` (`player`, `team`, `tier`, `star`, `sb`, `is_pc`,
`creator_out`, `legs`, `tickets`, `stake`, `share`) and `per_ticket[]` (`tag`, `stake`, `props`, `star_legs`,
`creator_out_legs`, `s1`, `s2`, `s5`, `i4`, `max_legs_one_player`, `players_3plus`, `same_team_max`).

Join keys for consumers: `ticker` + `side` for the builder and the pre-bet audit; `player` + `slate_date` for
the Dabble builder; ESPN athlete and event ids come through the NBA-08 feed.

---

## 9. Pre-bet audit and post-mortem use

**Pre-bet, per ticket.** The audit prints, and does not block on:

1. Any I1 or I2-Out flag. These are standing rules; the existing gate owns the block.
2. Count of legs whose mid is under the requested floor (I4) and with wide quotes (I3).
3. Every S1, S2 and S3 leg with its stake riding across the wave.
4. `A1_MODEL_ABOVE_MID_CREATOR_OUT` legs: the model may be pricing a role that changed today.
5. Players above the E1 share, largest first.
6. Teams with a listed-out primary creator and the number of legs on their players.

**Post-mortem, per slate.** Back-fill `result`, `actual`, `minutes` and `miss_tag`, then report:

- F1: with-script and against-script star-creator points legs: legs, hits, mean ask.
- F2: creator-out teammate assist floors against all other assist floors.
- F3: star-creator assist floors against star-creator points floors, protected series only.
- Misses by `miss_tag` (minutes, volume, role, efficiency) and by flag.
- Stake held by tickets that contained a missed flagged leg.

The forward counts go in the multiple-testing ledger as three hypotheses (F1, F2, F3), with this brief's
roughly 420 looks recorded against them.

---

## 10. Promotion criteria

Common gates for every flag:

1. Forward data only: slates after December 27, flags written before tip, quotes two-sided and under 5c wide.
2. One leg per player-game, market and side. Stacked rungs do not count (CLA-235 gate 8).
3. Cluster-robust t of 3.0 or more on (hit − mid), with date clusters and with player clusters.
4. Same sign in both halves of the forward dates.
5. The effect survives a regression with ask, rung and the player's points mean (player-clustered z ≥ 2).
6. Then a paper test on single contracts, then Blaine's yes. Nothing is live before that.

| Test | Hypothesis | Unit | Rough sample for t = 3 at the in-sample effect | Pace seen in Dec 3–25 | Kill rule |
|---|---|---|---|---|---|
| F3 | Star-creator assist floors at 85c+ beat their mid by 3+ points, and beat the same players' points floors | Protected and plain series logged separately; promotion on the protected series | About 225 legs (effect 5 points, hit near 95%) | 6.7 plain-series legs a date: about 34 slates | Under +2 points at 250 legs |
| F1 | Star-creator points legs against the script hit 5+ points under their mid; with-script legs do not | Real legs plus the box-score shadow for every star-creator game | About 150 legs (effect 10 points) | 1.7 a date: about 90 slates. The box shadow reaches 150 star-creator games in 8+ spreads much sooner | Gap under 4 points at 150 legs |
| F2 | Teammates' assist floors with the primary creator listed Out, within his first six games missed, hit 5+ points under their mid | Real legs; "Out" from the injury list at flag time | About 160 legs (effect 9 points) | 3.5 a date: about 46 slates | Under 4 points at 160 legs |

What promotion would mean, in order of caution:

- F3: a tie-break. When a star creator has an assist floor and a points floor that both pass I1–I4, take the
  assist floor. No stake change.
- F1 and F2: a veto only (a leg removed, never a stake raised), reviewed after 100 vetoed legs.
- Stakes: $0 change at every stage defined here.

Standing today: every gate fails or is untested. F3 clears gate 3 in-sample only (t = 3.2 on the plain series).

---

## 11. What was verified, what was not, and limits

Verified in this session [V]: every table in §4; the spread sign convention; the join counts; the tagger and
audit outputs for today.

Not verified [U]:

- The Python port (never executed).
- F3 on the protected series. The sample here is the plain `KXNBAAST` series.
- Whether today's flagged legs differ from the rest. No Dec 27 outcome was opened.

Limits:

- One partial season. 28 walk-forward dates for box rows; 15 dates for real legs; two dates for the joined
  placed protected legs. Players repeat across dates; both date and player clusters are shown where it matters.
- "Creator out" in the backtest is a realised absence. Most NBA absences are listed before tip, but a late
  scratch would not have been knowable. Fresh absences (the riskiest for this) are 142 of 364 rows; the F2 cell
  shows the same sign in fresh and continuing absences.
- The box ladder knows nothing about opponent, spread or injuries. §4.4 and §4.5 box results measure what a
  history-only number misses, not what the market misses. The real-leg tables are the test of the market, and
  they are small.
- Closing spreads were used as the pre-game spread. The line a builder sees hours earlier can differ by a
  point or two around the 8-point cut.
- The twin is not the charted statistic. ESPN credits an assist on about half of made pull-up shots [R].
- Tier cuts and the star line were set on this season's data by earlier briefs.
- Today's feed rows are stale by 2 to 67 days because recent box scores are missing from disk [R]; the primary
  creator for a team is therefore picked from games through December 25 at the latest.
- The live tagger applies the six-game absence window as a date cut. The first cut (16 days) was too wide for
  two teams and was corrected (§7.4). Absences longer than six team games are outside everything tested here.
- The requested floor is inferred from the ticket tag ("90" in the tag means 0.90, otherwise 0.85).
- Standard errors shrink toward zero in cells where every leg hit, and equal zero in cells with one date. No
  such cell is quoted with an error here; the result files contain several, so read them with that in mind.
- The spread-slope errors in §4.4 leave out the small-sample cluster factor used elsewhere. With 169 to 184
  game clusters that understates them by under 1%.
- Stake shares are shares of the 28 tickets' total stake. Those tickets also hold legs from other sports.

---

## 12. Files

`research/claude_architect/reports/CLA-330_scripts/`

| File | Content |
|---|---|
| `rows330.jsonl` | 2,507 walk-forward player-games: floors, ceiling, spread, primary creator and status |
| `p1_creator_out.jsonl`, `p2_tier_spread.jsonl`, `p3_pairs.jsonl`, `p4_slopes_folds.jsonl` | Box-row passes (§4.2, §4.4, §4.5, §4.7) |
| `p5_real_legs_creator_out.jsonl`, `p5b_real_legs_checks.jsonl`, `p5c_real_points_context.jsonl` | Real-leg joins (§4.4, §4.5) |
| `p6_right_tail.jsonl`, `p7_star_floor_stat_choice.jsonl`, `p8_placed_prot_points.jsonl` | §4.8, §4.6, §4.3 |
| `d27_nba_prop_legs.jsonl` | Today's NBA prop slots from the receipts, whitelisted pre-bet fields |
| `shadow_cla330_2026-12-27_cut1215_fixed.jsonl`, `audit_2026-12-27_cut1215_fixed.json` | Tagger and audit outputs for today (reference) |
| `shadow_cla330_2026-12-27.jsonl`, `audit_2026-12-27.json` | First run with the wider absence window, kept for comparison |
| `build_rows330.jq`, `stage_a_leg_rules.jq`, `stage_a_leg_rules_cut1215_fixed.jq`, `stage_b_audit.jq`, `passes.md`, `passes_p7.md` | The programs as run |
| `leg_rules_nba08.py`, `test_leg_rules_nba08.py`, `tests/` | Python port, tests and fixtures; not executed |
| `README.md` | Commands, inputs, parity checks, known limits |

Related: `cla-145_walk_forward_validation_exact_self_created_share_of_all_shot.md`,
`cla-235_implementation_prototype_exact_self_created_share_of_all_sho.md`,
`cla-326_leg_selection_rules_wide_open_3pa_frequency_6_ft.md` (the same exposure cap, reached from threes legs),
and `research/discovery/niche_micro_stats_catalog.md` rows NBA-07 and NBA-08.
