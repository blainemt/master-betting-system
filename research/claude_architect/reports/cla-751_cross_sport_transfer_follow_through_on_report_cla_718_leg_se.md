# CLA-751 — Cross-Sport Transfer: follow-through on CLA-718 (Leg-Selection Rules; CLA-689 walk-forward of CLA-653 live and sharp-market integration), pass 2

Claude Architect, Worker 8. Written 2026-12-28, 09:08 to about 09:45 AM PT. Research, spec and prototype only.

**What I did not do.** I placed no orders and created or accepted no RFQs. I opened no SQLite database, `-wal`/`-shm` file or parquet file. I edited no production code, restarted nothing, made no git commits and did not push.

**Holdout.** Every graded row is from a slate dated 2026-12-26 or earlier. Dec 27+ stays sealed.

**Runner limits.** `python3` needs approval in this runner and was not used. Every number comes from inline `jq`; the programs are in `CLA-751_scripts/README.md`. `cla751_unit_lint.py` is a port that **has never been executed**.

**Personas.**
- **Devon** built the unit × direction coupling model, the ticket lint and the factor arithmetic.
- **Maya**'s objections are inline (*Maya:*) and collected in §9.
- **Sora**'s note is §10. Sora's CLA-718 "model-chasing" test is run in §4.2.

---

## 0. Verdict

CLA-718 left three ideas: an integer drift fix (R0-INT), an NBA up-steam lead (S718-1), and a same-player coupling rule (T-ENTITY / T-OPP). This pass tested each across the six core sports. **One transfers mechanically, one does not transfer, and one generalises into a broader rule with sport-specific signs. Nothing is promoted.**

1. **R0-INT transfers to every sport, because it is price arithmetic, not sport behaviour.**
   - Observed misclassification of exact-boundary moves by a float test `(m1 − m0) >= k`: NBA 33 of 208 exact-2c moves (15.9%), NCAAB 10 of 51 (19.6%), NHL 1 of 11. At 1c: NBA 9.4% and NCAAB 8.6%.
   - On a full grid of tight quotes (§4.1), a float test drops **17% of exact-2c moves, 26% of exact-2.5c moves and 27% of exact-3c moves**. From a 90c+ screen those rates are **31%, 44% and 49%**.
   - NFL, NCAAF and MLB have no tracker paths, but any Kalshi drift gate built for them inherits exactly these rates. Use integer half-cents everywhere.
2. **S718-1 (≥ 2.5c up-steam from a 90c+ screen) does not transfer. It is also narrower within NBA than CLA-718 could check.**
   - NBA risers of 2.5c or more starting in the **85–90c band are calibrated**: −1.3 pp on 69 legs and −1.0 pp on 95 legs. Only risers starting at 90c+ show the deficit (−8.3 pp on 36 legs and −15.5 pp on 29).
   - NCAAB 90c+ risers of 2.5c or more hit 20 of 20 (+4.6 pp). NHL has 1 such leg.
   - **Sora's model-chasing test cannot separate the hypotheses.** On 59 of 65 S718-1 legs, the production `cal_p` also rose by at least 1 pt. In NCAAB, by contrast, risers with a flat model hit 44 of 44.
   - S718-1 stays an NBA-only shadow lead with a tighter scope note.
3. **CLA-718's same-entity coupling generalises to a "unit × miss-direction" model.** Each leg misses when its unit (player, team or game total) runs high (NO legs) or low (YES legs). Legs that share a unit and a miss direction miss together; legs that share a unit but point opposite ways rarely miss together. The size and sign depend on the sport:

   | Sport | Coupling | Joint misses vs independent (key source) | Holds in both windows? |
   |---|---|---|---|
   | NBA | Same player, same side, different stat | **3.0x** (73 vs 24.1); de-duplicated ticket pairs 4.2x | Yes: 3.1x, then 2.9x |
   | NBA | Same player, opposite side | **0.46x** (7 vs 15.4) | Yes: 0 vs 2.0, then 0.49x |
   | NBA | Different players in one game, either team | Tracker 0.78–0.89x against a 0.83–0.93x same-date placebo, so **no coupling** | Yes |
   | NHL | Same team, same direction (NO points ceilings) | **Tracker 2.26x (SE 0.59, 110 games)** against a 0.98x placebo; contracts 1.80x; ledger 1.76x | 3 of 4 windows. Fails on the 11-game Dec 22–26 tracker window (1 vs 3.2) |
   | NFL | Same team, opposite direction (e.g. QB YES pass-yards floor + WR NO receiving ceiling) | **0.21x** (3 vs 14.6); ledger 0.40x | Yes: 0 vs 2.0, then 0.21x |
   | NFL | Opposing teams, same direction | 0.45x pooled | **No**: 1.05x on 38 games, then 0.12x on 5 games. Not used |
   | NCAAB* | Opposed margin legs (A covers YES, B covers YES) | 0 vs 16.1 | Logical; research only |
   | NCAAB* | Spread × total, same game | Tracker 0.81x / 0.74x against a 0.91–1.11x placebo: **independent** | — |

   \*Research only; never on live tickets.
4. **Tail-total and spread boosters are not positively coupled with same-game legs in any sport.** Every team × game-total cell is at or below independence: NBA 0.53–0.74x, NHL 0–0.56x, NFL 0 of 2.7 expected, NCAAB 0.74–0.81x. The "independent booster" assumption holds. No new booster rule is needed.
5. **Size at the ticket level is small but consistent.** This is a second-order factor on placed tickets from Dec 1–26, using only the classes that held in both windows:
   - **NHL:** median **×1.061**, p90 ×1.31. 92 of 136 tickets carry same-team NO-ceiling pairs, median 9 pairs.
   - **NFL:** median ×1.000, p10 **×0.786**. 19 of 55 tickets carry same-team opposite-direction pairs, median 7 pairs.
   - **NBA:** median ×1.000, p90 ×1.48. 87 of 228 tickets carry same-player same-side pairs; 33 carry opposite-side pairs.
6. **New post-hoc NHL lead, S751-N1, for Blaine's 85%+ leg priority.**
   - NHL NO 2+/3+ points ceilings that start at 85–90c and whose tight mid **falls** before placement hit **95.7% against an 86.1 mid**: +9.6 pp, SE 1.7, 139 legs, 64 games, 14 dates.
   - Risers (−4.4 pp, 112 legs) and flat legs (−3.3 pp, 83 legs) run the other way.
   - Placed fills agree in direction: fallers 20 of 21 (95.2% against 86.5), flat 78.8% against 87.6, risers 73.3% against 88.0.
   - 131 of the 139 tracker legs are in sample (Dec 3–21), and the cell was found after looking. **Shadow only.**

**Net for winning legs.**
- The tight placement mid stays the leg probability in every sport.
- Existing rules keep their force: the floor on the tight placement mid, `*PROT` YES at 96c+, no NCAAB on live tickets, one leg per player, at most 3 legs per game.
- Proposed additions, all log-only until Blaine signs off:
  - R0-INT in every sport;
  - **U-NFL-SCRIPT**, a veto on same-team opposite-direction NFL pairs;
  - T-OPP extended to NFL and NHL player pairs;
  - a `coupling_factor` audit field next to `mid_product`.

---

## 1. Scope and compliance

- **Sports.**
  - NBA, NHL and NFL carry the tests.
  - NCAAB appears for research only. It is excluded from live tickets and Dabble by standing order.
  - NCAAF has 45 priced legs (no joint misses), and MLB has no priced legs (9 September game legs, all without an ask). For those two sports this report gives analogs and test plans only.
  - No soccer, tennis, UFC or other sport appears.
- **Standing rules built into every rule below:**
  - Protected Picks on every Kalshi parlay; `*PROT` on every YES player prop, with a 96c+ placement ask.
  - Dabble slips are exactly 16 legs; a vetoed leg is replaced, never dropped.
  - If a safer ceiling rung is at its exposure cap, switch to a different player; never step to a tighter rung.
  - Stakes in dollars; every shadow row carries `shadow_stake_usd: 0.0`.
- **Leakage control.**
  - Coupling cells use outcomes only to count joint misses. Expected values use pre-game mids or asks.
  - Window splits are chronological: contracts before Dec 10 vs Dec 10–25; tracker Dec 3–21 vs Dec 22–26.
  - Drift cells use the first and last pre-tip tracker quotes.
- **Metrics.**
  - Leg cells report hit rate, placement mid, the residual `r` (hit minus mid) with game-clustered SE, and legs, games and dates.
  - Pair cells report pairs, observed joint misses, expected joint misses, the ratio R, and a leave-one-game-out jackknife SE (tracker).
  - Ticket cells report the second-order factor exp(Σ (R − 1)·q_i·q_j).
  - Brier is not used for pair cells, because the target is a pair event, not a probability.

## 2. What is new in this pass

| CLA-718 open item | This pass |
|---|---|
| R0-INT found on NBA only | Float census for all tracker sports, plus a sport-agnostic grid (§4.1) |
| S718-1 checked on NBA/NCAAB/NHL at ≥ 2c only | Full drift × screen band × sport table; 85–90c boundary; Sora's model-move test run (§4.2) |
| Same-player coupling on NBA tracker legs only | Unit × direction model across NBA, NHL, NFL, NCAAB and NCAAF on three sources, with placebo, jackknife, top-game removal, de-duplication and window splits (§4.3) |
| Booster independence untested | Team × game-total pair cells in every sport (§4.4) |
| Ticket lint on 131 NBA tickets | Lint and coupling factor on 419 NBA/NHL/NFL placed tickets (§4.5) |
| — | New NHL 85–90c faller lead, S751-N1 (§4.6) |

## 3. Data

| Source | Rows used | Sports | Price | Notes |
|---|---:|---|---|---|
| `CLA-645_scripts/e645.jsonl` (tracker) | 15,581 at mid ≥ 0.85, tight last quote (c4); 7,727 with both quotes tight and screen mid ≥ 0.85 (d1) | NBA, NCAAB, NHL | Tight mid | Unselected universe; the cleanest coupling test |
| `CLA-057_scripts/dataset_a_dedup.jsonl` (settled contracts) | 6,229 at ask 0.80–0.995 | NBA 4,079 / NHL 1,031 / NFL 551 / NCAAB 523 / NCAAF 45 | Ask × per-sport k | Contracts that appeared on our tickets: a selected set |
| `loss_autopsy/legs_all.jsonl` (placed ticket-legs) | 9,823 graded legs on 267 tickets | NBA, NHL, NFL, NCAAB, NCAAF | Ask × k | Pairs de-duplicated by leg pair against copy inflation; overlaps heavily with the contract set |
| `CLA-638_scripts/placed_drift.jsonl` | 172 NHL fills joined to the first tracker quote | NHL | Fill mid | Used for S751-N1 |

**k** is observed misses divided by ask-implied misses per sport: NBA 1.03, NHL 0.92, NFL 1.20, NCAAB 1.23. It removes the ask's level bias, so that R measures coupling rather than ask miscalibration. The ask overstating hit probability is the known proxy-price trap.

## 4. Results

### 4.1 R0-INT: the float defect is sport-agnostic (`d1`, `f1`)

**Observed** (tracker; both quotes tight; screen mid ≥ 0.85):

| Sport | Exact +1c (fail) | Exact +2c (fail) | Exact +3c (fail) | Exact −2c (fail) |
|---|---|---|---|---|
| NBA | 572 (54, 9.4%) | 208 (33, 15.9%) | 50 (6, 12%) | 151 (10, 6.6%) |
| NCAAB | 151 (13, 8.6%) | 51 (10, 19.6%) | 14 (1) | 34 (0) |
| NHL | 59 (2) | 11 (1) | 1 (0) | 25 (1) |

**Grid** (every tight quote state: bid ≥ 0.30, width 1–5c, screen ask ≤ 0.99, screen mid ≥ 0.85; each quote pair counted once):

| Exact drift | Quote pairs | Float test fails | From 90c+ screen |
|---|---:|---:|---:|
| −2c | 171 | 15.8% | 23.6% |
| +1c | 157 | 8.9% | 15.2% |
| +2c | 145 | 17.2% | 31.3% |
| +2.5c | 129 | 25.6% | 43.5% |
| +3c | 132 | 26.5% | 49.3% |

**Reading.**
- The defect depends only on the binary representation of `(ask + bid)/2`, so it is the same for every sport and every market type, including NFL, NCAAF and MLB player props and game lines.
- It is worse at high prices, which is exactly where our 90c+ legs sit.
- If anyone implemented S718-1 (2.5c) with floats, they would silently drop 44% of the exact-2.5c risers from 90c+.
- **Rule:** R0-INT applies to every sport: `round(mid·200)` integers. CLA-718's production grep found no live drift gate, so this is a research-gate and future-build rule.

### 4.2 S718-1 does not transfer (`d1`)

Residual `r` (hit − placement mid, pp) and SE by integer drift bucket. Both quotes tight, pre-tip, screen ask ≤ 0.99.

**Screen mid 90c+:**

| Drift | NBA legs, r (SE) | NCAAB* legs, r (SE) | NHL legs, r (SE) |
|---|---|---|---|
| ≤ −2.5c | 113, +1.7 (3.3) | 19, −19.4 (11.7) | 9, −12.6 |
| −2c | 82, +1.7 (2.8) | 19, −2.3 (7.3) | 13, −6.3 |
| −0.5 to −1.5c | 838, 0.0 (1.0) | 230, −0.3 (1.7) | 121, −0.1 (3.2) |
| 0 | 919, +1.5 (0.8) | 499, −0.6 (1.1) | 119, +0.7 (2.2) |
| +0.5 to +1.5c | 952, −1.2 (0.9) | 379, +1.9 (0.7) | 63, −2.1 (3.7) |
| +2c | 98, +1.8 (1.8) | 30, +0.4 (3.2) | 4, +6.0 |
| **+2.5c** | **36, −8.3 (6.6)** | 16, +4.7 | 1 |
| **≥ +3c** | **29, −15.5 (7.6)** | 4, +4.0 | 0 |

**Screen mid 85–90c (new boundary check):**

| Drift | NBA legs, r (SE) | NCAAB* legs, r (SE) | NHL legs, r (SE) |
|---|---|---|---|
| ≤ −2.5c | 151, −0.5 (3.1) | 24, +7.9 (5.9) | 15, **+16.2** |
| −2c | 69, −8.5 (5.1) | 15, +0.7 | 12, **+14.1** |
| −0.5 to −1.5c | 571, +0.7 (1.5) | 70, +2.0 (4.3) | 112, **+8.2 (2.1)** |
| 0 | 634, +2.7 (1.1) | 89, +3.4 (2.8) | 83, −3.3 (3.5) |
| +0.5 to +1.5c | 747, +0.1 (1.2) | 99, +5.5 (2.4) | 97, −5.7 (4.7) |
| +2c | 110, +1.7 (2.7) | 21, +5.8 | 7, +11.2 |
| +2.5c | 69, −1.3 (3.6) | 7, +9.9 | 6, +10.2 |
| ≥ +3c | 95, −1.0 (3.2) | 29, −1.4 (5.9) | 2 |

\*Research only.

**Sora's model-chasing test** (CLA-718 §10). Risers from 90c+, split by the production `cal_p` move between the screen and placement quotes (±1 pt):

| Cell | Model up: legs, r (SE) | Model flat: legs, r (SE) | Model down |
|---|---|---|---|
| NBA ≥ 2c | 121, −4.1 (2.7) | 42, −1.6 (3.7) | 0 |
| NBA ≥ 2.5c (S718-1) | 59, −11.6 (5.3) | 6, −11.2 (16.7) | 0 |
| NCAAB* ≥ 2c | 1 | **44, +4.0 (0.3), 44 of 44 hit** | 5, −15.1 |

A new model generation (`mg1 ≠ mg0`) appears on 143 of 163 NBA risers, with r −3.4 against −4.2 without one. That split does not separate them either.

**Reading.**
- **S718-1 is an NBA, 90c+-start effect.** The same rise from 85–90c is calibrated on 164 legs. The deficit looks tied to the level the leg reaches (94–95c after the rise) rather than to steam as such.
  - *Maya:* this is a second post-hoc narrowing on the same data. It does not strengthen the lead; it shrinks its scope. Pre-register `m_screen ≥ 0.90`, as CLA-718 did, and nothing more.
- **NCAAB is the mirror case.** When the market moves without our model, the market is right (44 of 44). When NBA's market and model move together, the move overshoots.
  - The consistent story is that an up-move confirmed by our own model is not independent information. Makers and our model may react to the same public projection update.
  - That is untestable in NBA today, because only 6 S718-1 legs have a flat model.
  - Sora's test is **inconclusive, not killed**. It needs forward NBA risers with a flat model, which arrive at about 0.3 per slate.
- **NFL, NCAAF and MLB** have no tracker quote paths, so S718-1 cannot be tested there. It is not carried over: no rule fires outside NBA.

### 4.3 The unit × direction coupling model (`c1`–`c4`, `l1`, `w1`, `w2`)

**Definitions.**
- `unit`: the player's team for player props (parsed from the ticker entity against the game token), the team for spread, moneyline and team-total legs, and `GAME` for full-game totals.
- `dir`: −1 for YES (misses when the unit is low), +1 for NO (misses when it is high).
- A same-entity pair is two legs on one player; nested rungs of one stat are excluded.

**(a) Tracker universe, mid ≥ 0.85, tight last quote, pre-tip** (`c4`; expected from mids; jackknife by game):

| Sport | Class | Pairs | Joint misses | Expected | R (SE) |
|---|---|---:|---:|---:|---|
| NBA (117 games) | Same team, same dir | 49,844 | 364 | 423.9 | 0.86 (0.08) |
| | Same team, opposite dir | 34,313 | 288 | 321.8 | 0.89 (0.11) |
| | Opposing teams, same dir | 56,473 | 378 | 485.5 | 0.78 (0.09) |
| | Opposing teams, opposite dir | 40,355 | 304 | 376.6 | 0.81 (0.10) |
| | *Placebo: adjacent game, same dir / opposite dir* | 190,271 / 135,192 | 1,503 / 1,049 | 1,624 / 1,257 | *0.93 (0.06) / 0.83 (0.06)* |
| **NHL** (110 games) | **Same team, same dir** | 2,607 | **59** | 26.1 | **2.26 (0.59)** |
| | Opposing teams, same dir | 2,740 | 20 | 27.8 | 0.72 (0.33) |
| | *Placebo, same dir* | 9,525 | 95 | 96.8 | *0.98 (0.25)* |
| NCAAB* | Same team, same dir (moneyline × spread) | 266 | 6 | 0.67 | 9.0 (3.4) |
| | Same team, opposite dir | 523 | 0 | 1.79 | 0 |
| | Opposing teams, opposite dir (A covers YES / B covers NO: same margin event) | 399 | 14 | 1.55 | 9.1 (3.7) |
| | **Opposing teams, same dir (opposed margins)** | 4,241 | **0** | 16.1 | 0 |
| | Team × total, opposite / same dir | 11,186 / 11,464 | 51 / 48 | 62.9 / 64.8 | 0.81 (0.22) / 0.74 (0.22) |
| | *Placebo, opposite / same dir* | 26,527 / 37,452 | 156 / 169 | 140.6 / 185.2 | *1.11 (0.20) / 0.91 (0.13)* |

NBA's ratios all sit below 1, including the placebo. That is a level effect: the 85c+ tracker legs hit slightly above their mids, so they miss less often than expected. Compare classes against the placebo, not against 1. Against the placebo, **NBA shows no between-player coupling within a game, NHL same-team legs couple about 2.3x, and NCAAB spread × total pairs are independent.**

**(b) Settled contracts on our tickets** (`c3`; ask × k; selected legs). Player-player pairs:

| Sport | Class | Pairs | Games | Joint | Expected | R | R without top game |
|---|---|---:|---:|---:|---:|---:|---:|
| NBA | Same player, same side, different stat | 2,085 | — | 73 | 24.1 | **3.03** | — |
| NBA | Same player, opposite side | 1,408 | — | 7 | 15.4 | **0.46** | — |
| NBA | Same team, same dir | 12,820 | 195 | 225 | 152.5 | 1.48 | 1.23 |
| NBA | *Same-date placebo (c2)* | 445,079 | — | 5,267 | 4,710 | *1.12* | — |
| NHL | Same team, same dir | 2,941 | 95 | 44 | 24.5 | **1.80** | 1.39 |
| NHL | Opposing teams, same dir | 3,217 | 91 | 41 | 27.2 | 1.51 | 1.07 |
| NHL | *Placebo (c2)* | 31,141 | — | 269 | 363.4 | *0.74* | — |
| NFL | **Same team, opposite dir** | 681 | 16 | **3** | 14.6 | **0.21** | 0.07 |
| NFL | Opposing teams, same dir | 2,158 | 43 | 18 | 39.6 | 0.45 | 0.38 |
| NFL | Opposing teams, opposite dir | 862 | 15 | 45 | 19.1 | 2.36 | **0.79** |
| NFL | Same team, same dir | 1,856 | 49 | 46 | 32.5 | 1.41 | **0.77** |
| NFL | *Placebo (c2)* | 17,299 | — | 381 | 388.7 | *0.98* | — |

**(c) Window split** (`w1`: contracts, IS before Dec 10, OOS Dec 10–25; `w2`: tracker, IS Dec 3–21, OOS Dec 22–26):

| Cell | IS: joint / expected (R) | OOS: joint / expected (R) | Persistent? |
|---|---|---|---|
| NBA same player, same side, different stat | 15 / 4.8 (3.14) | 58 / 20.4 (2.85) | **Yes** |
| NBA same player, opposite side | 0 / 2.0 (0) | 7 / 14.4 (0.49) | **Yes** |
| NBA same team, same dir (contracts) | 28 / 30.9 (0.91) | 199 / 130.3 (1.53) | No (and the tracker shows 0.87 / 0.81) |
| NHL same team, same dir (contracts) | 22 / 14.1 (1.56) | 22 / 14.9 (1.48) | **Yes** |
| NHL same team, same dir (tracker) | 58 / 22.9 (2.53) | 1 / 3.2 (0.31) | OOS too thin: 11 games, 7 misses on 135 legs |
| NFL same team, opposite dir | 0 / 2.0 (0) | 3 / 14.6 (0.21) | **Yes** |
| NFL opposing teams, same dir | 15 / 14.3 (1.05) | 3 / 24.6 (0.12) | **No**: carried by 5 OOS games |
| NFL opposing teams, opposite dir | 1 / 2.6 (0.38) | 44 / 17.3 (2.54) | **No** |

**(d) Placed tickets, de-duplicated leg pairs** (`l1`):

| Sport (tickets) | Class | Tickets with ≥ 1 | Unique pairs | Joint / expected (R) |
|---|---|---:|---:|---|
| NBA (228) | Same player, same side, different stat | 87 | 430 | 30 / 7.1 (4.21) |
| NBA | Same player, opposite side (T-OPP) | 33 | 99 | 1 / 1.5 (0.65) |
| NBA | Same team, same dir | 208 | 4,690 | 95 / 71.0 (1.34) |
| NHL (136) | Same team, same dir | 94 | 1,429 | 31 / 17.7 (1.76) |
| NHL | Opposing teams, same dir | 97 | 1,522 | 31 / 19.5 (1.59) |
| NFL (55) | Same team, opposite dir | 23 | 291 | 4 / 10.1 (**0.40**) |
| NFL | Opposing teams, same dir | 34 | 1,102 | 12 / 22.7 (0.53) |
| NFL | Same player, opposite side | 9 | 24 | 2 / 0.69 (2.9) |
| NFL | Same player, same side, different stat | 29 | 80 | 4 / 1.9 (2.06) |

**Reading.**
- **NBA.** The only structural channel is the player, through minutes and role, exactly as in CLA-718.
  - Same-team coupling appears only on our placed legs (1.34–1.48x) and only in one window. The unselected tracker shows none.
  - The likely cause is shared selection: one thesis, such as "this team's pace is down", produces several legs that miss together when it is wrong. That is an exposure-concentration fact about our picks, not a property of the games.
  - It is logged, not ruled.
- **NHL.** One goal credits up to three skaters on the scoring team, so same-team NO points ceilings miss together. That is the hockey analog of CLA-718's same-player channel.
  - It shows in all three sources: 2.26x tracker, 1.80x contracts, 1.76x ledger.
  - It holds in 3 of 4 windows; the failing window has only 7 misses.
  - Opposing-team coupling is unresolved: 0.72 tracker against 1.5–1.6 placed.
- **NFL.** The robust sign is the zero-sum split inside one offence. A team's YES floor and another of its players' NO ceiling rarely both miss (0.21x, and 0.40x de-duplicated), because both misses need the offence to be simultaneously weak and strong.
  - The cross-team "game script" cells look large pooled but flip between windows, so they are not used.
  - NFL same-player opposite-side pairs go the "wrong" way on the ledger (2 vs 0.69, 24 pairs) and the right way on contracts (0 vs 1.8). That is unresolved, and T-OPP is kept on mechanism.
- **NCAAB** (research only). Margin legs are logical duplicates or logical opposites. A ticket that holds "A covers YES" and "B covers NO" is one bet counted twice (9x). "A covers YES" with "B covers YES" is an opposed pair (0 of 16 expected joint misses). Spread × total is independent.

*Maya:*
- Pair counts are not independent: one game with 6 misses contributes 15 pairs. That is why every cell reports games, top-game removal and, on the tracker, a jackknife.
- The contract set and the ledger share most legs, so they are one confirmation, not two. The tracker is the only independent universe, and it has no NFL.
- The NFL claims rest on 16 games (same team, opposite direction). Treat them as a mechanism-backed lint, not a measured effect.

### 4.4 Booster independence (`c3`, `c4`, `l1`)

Team × game-total pairs (a player or team leg against a full-game total leg in the same game):

| Sport | Source | Same dir: joint / expected | Opposite dir: joint / expected |
|---|---|---|---|
| NBA | Contracts (player × total) | 17 / 32.1 (0.53) | 27 / 36.4 (0.74) |
| NBA | Ledger, de-duplicated | 2 / 6.8 | 4 / 5.9 |
| NHL | Contracts | 3 / 5.4 | 0 / 2.9 |
| NHL | Ledger | 0 / 2.5 | 0 / 1.1 |
| NFL | Contracts + ledger | 0 / 5.3 | 0 / 2.7 |
| NCAAB* | Tracker | 48 / 64.8 (0.74, SE 0.22) | 51 / 62.9 (0.81, SE 0.22) |

**Reading.**
- No sport shows a booster that misses together with same-game legs. CLA-087 found zero cross-game coupling, and that independence now extends within the game too.
- Ratios below 1 cost at most (1 − R)·q_i·q_j, about 0.3 pp per pair at q = 0.1. That is below what can be measured here.
- **No booster rule change.** Boosters stay vetted on goalies, xG and referees as before. Prefer a booster in a game with no other legs only for exposure reasons.

### 4.5 Ticket-level size (`l2`)

Factor = exp(Σ (R_c − 1)·q_i·q_j) over within-game player pairs on each placed ticket. It uses only the persistent classes, with R fixed at conservative values: NBA same-player same-side 3.0 and opposite-side 0.5; NHL same team, same dir 1.5; NFL same team, opposite dir 0.3. q = 1 − ask.

| Sport | Tickets | Median legs (this sport) | Factor p10 / median / p90 | Tickets with a negative pair (median count) | Tickets with a positive pair (median count) |
|---|---:|---:|---|---|---|
| NBA | 228 | 23 | 1.000 / 1.000 / 1.48 | 33 (2) | 87 (6) |
| NHL | 136 | 11 | 1.000 / **1.061** / 1.31 | 0 | 92 (9) |
| NFL | 55 | 7 | **0.786** / 1.000 / 1.000 | 19 (7) | 0 |

**Reading.**
- On an all-must-hit ticket, positive miss coupling raises P(all hit) above the mid product, and negative coupling lowers it.
- NHL same-team NO-ceiling stacks are therefore a mild help, about +6% relative at the median. That holds only if makers price combos multiplicatively; CLA-670 found that they do.
- NFL same-team opposite-direction pairs are a cost: −21% relative or worse on 10% of NFL tickets.
- The approximation is second-order. It overstates both tails when Σ |log| > 0.1, so read the p10 and p90 as direction, not size.

### 4.6 S751-N1: NHL 85–90c NO points ceilings after a fall (`d2`, `p1`)

| Cell (NHL, screen mid 85–90c, both quotes tight) | Legs | Games | Dates | Hit | Screen mid | Placement mid | r (SE) |
|---|---:|---:|---:|---:|---:|---:|---|
| **Fell** (any drop) | 139 | 64 | 14 | **95.7** | 87.3 | 86.1 | **+9.6 (1.7)** |
| Fell 0.5–1.5c | 112 | 56 | 14 | 94.6 | 87.3 | 86.5 | +8.2 (2.1) |
| Fell, IS (Dec 3–21) / OOS (Dec 22–26) | 131 / 8 | 58 / 6 | 13 / 1 | 95.4 / 100 | — | 86.1 / 86.4 | +9.3 / +13.6 |
| Fell, rung 2+ / 3+ | 115 / 24 | 59 / 21 | — | 95.7 / 95.8 | — | 86.0 / 86.6 | +9.6 / +9.2 |
| Flat | 83 | 47 | 15 | 84.3 | 87.7 | 87.7 | −3.3 (3.5) |
| Rose | 112 | 60 | 15 | 83.9 | 87.3 | 88.3 | −4.4 (4.1) |
| **Placed fills**, fell from an 85–90c first quote | 21 | — | — | 95.2 | — | 86.5 (fill) | +8.7 |
| Placed fills, flat / rose | 33 / 15 | — | — | 78.8 / 73.3 | — | 87.6 / 88.0 | −8.8 / −14.7 |

All 139 are NO legs, the NHL tracker's dominant side. Pooled over the three classes, the band is roughly calibrated: 88.9% hit against about 87.3. The anomaly is the direction split.

**Reading.**
- A tight NHL points ceiling whose mid drifts down looks like noise that the market over-weights. The steamed-up ones under-deliver.
- That is the opposite of NBA, where moves are mostly calibrated (CLA-645/689).
- It matters for Blaine's 85%+ research priority. These legs sit below the 0.90 live floor, so the lead changes nothing live unless Blaine's floor is 0.85.

*Maya:*
- This was found by scanning a 64-cell table. The nominal z of 5.6 does not survive honest accounting: the Holm bar for this topic is now z 3.97, and the cell has a near-twin (the 112-leg sub-cell).
- 131 of 139 legs are in sample, and the placed fills share the same dates, so they confirm selection, not time.
- Register it now and test only on dates Blaine unseals.

## 5. Cross-sport transfer table

| Sport | CLA-718 idea → analog here | Data available now | Expected effect on leg / ticket hit | Test plan |
|---|---|---|---|---|
| **NBA** | R0-INT; S718-1 (90c+ start only); T-ENTITY / T-OPP | Tracker Dec 3–26 (15,312 legs), contracts, ledger | S718-1: −8 to −15 pp on about 2.1% of 90c+ legs (65 of 3,067). Same-player same-side pairs raise ticket hit; opposite-side pairs lower it by about 0.5 pp per pair | Forward S718-1 on unsealed slates (§9). Log `coupling_factor` on every ticket. Count forward risers with a flat model for Sora's test |
| **NHL** | R0-INT; **same team = shared goal events**; S751-N1 | Tracker (2,429 points legs, Dec 3–26), contracts (Oct–Dec), ledger | Same-team NO-ceiling stacks: ×1.06 median ticket factor. S751-N1: +8 to +10 pp on 85–90c fallers | Forward 2026-27 slates from the first unsealed date: same-team R with jackknife (kill below 1.2 after 60 games), and S751-N1 as in §9. Add GOAL and AST series to the tracker so a cross-stat same-player test becomes possible |
| **NFL** | R0-INT; **same offence, opposite directions (zero-sum)** | Contracts (Sep–Dec, 551 priced legs, 60 games), ledger (55 tickets). No tracker paths | Same-team opposite-direction pairs: about −0.7 pp joint hit per pair at q = 0.12; ×0.79 on the worst 10% of NFL tickets | Box-score twin from `data/raw/nfl_week_*.csv`: on each player's expanding-quantile thresholds, count joint exceedances for QB-WR and RB-WR pairs within an offence, to measure the coupling on an unselected universe. Forward: log U-NFL-SCRIPT hits on Week 17–18 and playoff tickets |
| **NCAAB** (research only) | R0-INT; margin-leg logic (duplicates and opposites); S718-1 mirror (risers informative) | Tracker (14,615 game-market legs), contracts, ledger | No live effect: NCAAB is excluded. In research, opposed margin pairs are near-certain joint-hit losses | Keep as the research control for "market-only moves are informative" |
| **NCAAF** | R0-INT; NFL-style offence split; blowout backup minutes | 45 priced legs, 21 games, 0 joint misses; bowls in progress | Expect NFL-like signs, with more blowout script | Bowl and CFP slates (game markets only on Kalshi); collect at least 40 games before any cell |
| **MLB** | R0-INT; unit = pitcher vs opposing lineup: pitcher K YES floor + opposing batter NO total-bases ceiling share a unit (same direction, positive); pitcher K YES + opposing batter YES hits floor are opposed (negative) | None: 9 game legs from Sep 23, no asks. Offseason | Unknown; mechanism predicts NFL-like opposed pairs between a pitcher and the opposing lineup | Start-of-season tracker capture of the MLB `*PROT` and standard series. Pre-register the unit map (pitcher → opposing lineup) before Opening Day |

## 6. Rules (shadow spec; evaluated after CLA-645 R0–R7, CLA-653 G1–G7, CLA-689 §6 and CLA-718 §6)

No rule changes `p_leg = m_place`.

### 6.1 Leg rules

| Id | Applies to | Condition | Action | Status |
|---|---|---|---|---|
| **R0-INT (all sports)** | Every drift or steam comparison | `dh = round(m_place·200) − round(m_screen·200)`. 2c = 4, 2.5c = 5, 3c = 6 | — | Defect fix for research gates; any production gate needs Blaine's sign-off |
| S718-1 | **NBA only** | `m_screen ≥ 0.90`, both quotes tight, `dh ≥ 5` | Log; rank below unflagged legs in shadow lists only | Shadow, unchanged. Scope note: does not apply to 85–90c starts or to other sports |
| **S751-N1** | **NHL** points ceilings, NO side | `0.85 ≤ m_screen < 0.90`, both quotes tight, `dh ≤ −1` | Log `p_shadow = m_screen`. Never added to a live ticket below Blaine's floor | **New shadow lead, pre-registered** |
| R1-floor, R-BOOK, R5 (`*PROT` YES ≥ 96c), R-NCAAB | As in CLA-718 | — | — | Unchanged standing rules |

### 6.2 Ticket rules (Kalshi protected combos, all rungs; Dabble 16)

| Id | Sport | Condition | Action |
|---|---|---|---|
| T-ENTITY | All | Two player legs on one entity, same side | Keep the higher-mid leg; refill from a different player at the same or a safer rung, never a tighter rung |
| **T-OPP (extended)** | **All sports with player props** | Two legs on one entity, opposite sides | Veto the pair; keep the higher-mid leg; refill as in T-ENTITY |
| **U-NFL-SCRIPT** | NFL (and NCAAF by analogy, log only) | Two player legs on the same team, opposite directions: a YES floor with a NO ceiling on a teammate | Veto the pair; keep the higher-mid leg; refill from another game or the same direction |
| U-NHL-STACK | NHL | Same-team, same-direction player legs | No veto. Log the count. The T-GAME cap (≤ 3 per game) still binds |
| U-MARGIN | NCAAB research, and any spread/moneyline legs | Two margin legs in one game that are logical duplicates (A YES with B NO) or opposed (A YES with B YES) | Duplicate: keep one. Opposed: veto |
| T-GAME | All | More than 3 legs in one game | Drop the lowest-mid excess leg and refill from another game |
| T-PROT | All Kalshi parlays | Protected Picks enabled; every YES player prop `*PROT` | Standing rule |
| T-AUDIT | All | Every ticket | Log `mid_product`, `coupling_factor`, `shadow_product`, `pair_classes`, `n_s718`, `n_s751` |

**Dabble 16.**
- Exactly 16 legs.
- T-ENTITY, T-OPP, U-NFL-SCRIPT and T-GAME apply; a vetoed leg is replaced by the next eligible leg at or above the floor.
- On NHL slates, finalise after the 2:30 PM PT goalie and injury report.
- No NCAAB legs.

### 6.3 Pseudocode

```python
def drift_hc(m_screen, m_place):                          # R0-INT, every sport
    return round(m_place * 200) - round(m_screen * 200)

def leg_flags(leg):
    f, dh = [], drift_hc(leg.m_screen, leg.m_place)
    if leg.sport == "nba" and both_tight(leg) and leg.m_screen >= 0.90 and dh >= 5:
        f.append("S718_1_UPSTEAM90_GE25")
    if (leg.sport == "nhl" and leg.series.startswith("KXNHLPTS") and leg.side == "no"
            and both_tight(leg) and 0.85 <= leg.m_screen < 0.90 and dh <= -1):
        f.append("S751_N1_NHL_FALLER")
    return f                                               # p_leg = m_place always

def unit_dir(leg):
    unit = "GAME" if leg.is_full_total else (leg.team if leg.is_player else leg.market_team)
    return unit, (-1 if leg.side == "yes" else +1)

def lint_ticket(legs, sport):
    v = []
    for a, b in same_game_pairs(legs):
        (ua, da), (ub, db) = unit_dir(a), unit_dir(b)
        if a.is_player and b.is_player and a.entity == b.entity:
            v.append("T_OPP" if a.side != b.side else "T_ENTITY")
        elif sport == "nfl" and a.is_player and b.is_player and ua == ub and da != db:
            v.append("U_NFL_SCRIPT")
        elif is_margin(a) and is_margin(b):
            v.append("U_MARGIN_DUP" if margin_same_event(a, b) else "U_MARGIN_OPPOSED")
    if max_legs_per_game(legs) > 3:
        v.append("T_GAME")
    return v
```

`CLA-751_scripts/cla751_unit_lint.py` implements the ticket lint and factor (unexecuted).

### 6.4 Worked examples (all research only; stakes as Blaine requests)

1. **NFL veto.** A draft holds "BUF QB YES 225+ passing yards" and "BUF WR NO 90+ receiving yards".
   - Same unit (BUF) and opposite directions, so U-NFL-SCRIPT fires.
   - Keep the higher-mid leg. Refill with a same-direction leg on BUF, or a leg in another game, at mid ≥ the floor.
   - With 7 such pairs at q ≈ 0.12, the factor is exp(7 × (0.3 − 1) × 0.0144) = **0.932**.
   - On a $2.50 ticket at 20x ($50 payout) with a 0.050 mid product, the true hit probability is about 0.0466. That is about **$0.17 of expected value per ticket** lost to the pairs.
2. **NHL stack.** Three COL skaters on NO 2+ points ceilings at mids of 0.88–0.92.
   - U-NHL-STACK logs 3 pairs; no veto. The factor is about exp(3 × 0.5 × 0.0144) = 1.022.
   - A fourth COL leg would break T-GAME (≤ 3 per game), so take the fourth from another game.
3. **S751-N1 shadow.** An NHL NO 2+ points ceiling quoted 0.89/0.86 at screen (mid 0.875) and 0.87/0.85 at placement (mid 0.86).
   - `dh = 172 − 175 = −3`, so the flag fires and `p_shadow` = 0.875.
   - The placement mid of 0.86 fails a 0.90 floor, so the leg is not placed. The flag only accrues forward evidence. If Blaine runs an 85% floor, the leg stays eligible at `p_leg` = 0.86.
4. **T-OPP in NBA.** "Player A YES 20+ points (`*PROT`, ask 0.97)" with "Player A NO 6+ assists (mid 0.93)".
   - T-OPP vetoes the pair. Keep the `*PROT` floor (it passes R5).
   - Refill the NO slot from a different player in another game. Never use a tighter rung on Player A.
5. **Capped safer rung.** Player B's NO 5+ threes is at its exposure cap. Do not step to B's NO 4+. Switch to another player's NO 5+ threes in a game with fewer than 3 legs that does not create an opposite-direction pair.

## 7. Prototype

- **Executed:** every jq program in `CLA-751_scripts/README.md`. The ticket lint ran over all 419 NBA/NHL/NFL placed tickets (`l1`, `l2`).
- **Unexecuted:** `cla751_unit_lint.py` (standard library only).
  - Reads candidate tickets as JSONL and writes `cla751.unit_lint.v1` rows.
  - First check once `python3` is allowed: parity of `pair_classes` against `l1` on the Dec 1–26 ledger, and of `coupling_factor` against `l2`.
  - The port keys NCAAB as `ncaab`; the ledger uses `cbb`. Map it before the parity run.

## 8. Shadow output schema

**Leg rows** extend `cla718.leg_rules.v1` to `cla751.leg_rules.v1`. Proposed path: `research/live_tracker/shadow/cla751_leg_rules_<date>.jsonl`. Nothing has been written there.

| Field | Type | Meaning |
|---|---|---|
| (all `cla718.leg_rules.v1` fields) | — | Unchanged; `drift_halfcents` is now computed for every sport |
| `unit` | str | Team code, or `GAME` for full totals |
| `miss_dir` | int | −1 (YES: misses when low) / +1 (NO: misses when high) |
| `flags` | [str] | Adds `S751_N1_NHL_FALLER` |
| `p_shadow` | num | `m_screen` if S751-N1 fires; `min(m_screen, m_place)` if S689-1 fires; else `m_place` |

**Ticket rows** `cla751.unit_lint.v1`:
- `ticket`, `label`, `rung`, `sport`, `n_legs`
- `pair_classes` (dict of counts), `vetoes` (list of [leg, leg, class])
- `mid_product`, `coupling_factor`, `shadow_product`
- `n_s718`, `n_s751`
- `stake_usd` (Blaine's requested stake), `action: "log_only"`, `shadow_stake_usd: 0.0`
- `won` (filled at grading)

## 9. Promotion criteria, kill rules and multiple-testing ledger

**Ledger.** This pass tested 280 cells (`CLA-751_scripts/multiple_testing_ledger.jsonl`, including the replaced l2 run and the post-hoc d2 anatomy). With CLA-653 (100), CLA-689 (181) and CLA-718 (133), the topic's running count is **694**. The two-sided Holm bar is about **z 3.97**. **Nothing is promoted.**

| Lead / rule | Evidence now | Promotion needs | Kill |
|---|---|---|---|
| R0-INT (all sports) | Mechanical; 9–49% of boundary moves misclassified by floats | Blaine's sign-off only (correctness fix) | — |
| T-OPP extended | NBA 0.46x (both windows), CLA-718 0 vs 2.6; NFL mixed (0 vs 1.8 / 2 vs 0.7) | Process rule; Blaine's sign-off | NFL: if 30 forward opposite-side pairs give R ≥ 1.5, drop it for NFL |
| **U-NFL-SCRIPT** | 0.21x on 16 games, 0.40x de-duplicated; both windows | Box-score twin on an unselected universe with R ≤ 0.6 (game-clustered, 2020–2025 seasons), then Blaine's sign-off. Process rule; no t-test, because it only removes pairs | Twin R ≥ 0.85 |
| U-NHL-STACK (log) | 2.26x tracker, 1.8x contracts; 3 of 4 windows | Not a veto. Before it could ever be a *preference* rule: forward same-team R ≥ 1.5 with jackknife z ≥ 3 against the placebo, plus a paper RFQ-free check that makers price combos multiplicatively (CLA-670) | Forward R < 1.2 after 60 games |
| S718-1 (NBA) | Unchanged from CLA-718: −11.5 pp, 65 legs. Scope narrowed: 85–90c starts are calibrated | As in CLA-718: forward t ≥ 3.0 (about 100 legs), walk-forward, holdout, paper test, Blaine's yes | 60 forward legs with r above −3.0 pp |
| **S751-N1 (NHL)** | +9.6 pp, SE 1.7, 139 legs, 64 games; post-hoc; 131 legs in sample | Forward t ≥ 3.0 on unsealed dates. At r = +9.6 and per-leg SD ≈ 0.2, that is about 40 legs (about 10 legs per week at the current tracker rate). Walk-forward Brier of `m_screen` against `m_place` better on ≥ 60% of forward dates; one untouched holdout slate; single-contract paper test; Blaine's yes | 40 forward legs with r below +3 pp |
| Sora model-chasing | Inconclusive (6 NBA S718-1 legs with a flat model) | 30 forward NBA risers with a flat model | — |

**Maya's six gates, as applied:**

| Gate | Result |
|---|---|
| Fees | No fee or price-EV claim. Factors are probability ratios; the dollar figures are mid-based sensitivity |
| Leakage | Expected values use pre-game mids or asks; window splits are chronological; Dec 27+ sealed |
| Sample size | NFL rests on 16 games; the NHL OOS tracker window has 7 misses; S751-N1 has 8 OOS legs. All called underpowered |
| Proxy price | The ask is corrected by a per-sport k, and the tracker uses tight mids. The k correction assumes uniform ask bias within a sport |
| Multiple testing | 280 cells logged; S751-N1 is post-hoc and treated as a hypothesis only |
| Holdout | No forward data exists; every lead's first test is the next unsealed window |

*Maya (adversarial):*
- The cleanest cross-sport result is again a **structural** one, not a predictive one. Who shares a unit with whom is knowable before the game and mechanistically obvious (goals credit teammates; one offence cannot be both weak and strong). Those rules are cheap and safe.
- The predictive leads (S718-1, S751-N1) are both post-hoc cells cut from drift tables, and they have opposite signs in different sports. That is what noise looks like as well as what sport-specific microstructure looks like. Only forward data separates the two.

## 10. Sora — exploration note (for `research/alpha_scanner/EXPLORATION_LOG.md`; I did not edit that file)

- **"Unit × direction" is a factor model of the parlay.** Each leg loads ±1 on one latent per unit: minutes for an NBA player, goal events for an NHL team, play volume and script for an NFL offence. A ticket's true P(all hit) is the mid product times a correlation term that is predictable before the game.
  - Testable now: fit one latent-loading per sport by pairwise composite likelihood on the tracker. Compare ticket log loss under independence and under the fitted model on Dec 1–26 ledger tickets.
  - Expect gains only for NHL and NFL. Send to Maya.
- **Mean reversion of small NHL moves.** S751-N1 says thin-volume NHL prop books mis-learn from small prints.
  - Mirror test: do NHL risers of 0.5–1.5c from 85–90c under-hit by a matching amount on placed fills? Placed fills say yes (73% against 88%).
  - Second-order reaction: if makers learn this, the edge should shrink after Kalshi's NHL prop volume grows. Track the cell's r by week.
- **Dead end:** using NFL cross-team "game script" as a selector. It looks large pooled (0.45x, 2.4x) but flips sign between windows, and the OOS window is 5 games. Revisit only with a full season of unselected NFL box-score twins.

## 11. Limits and traps

- **No new outcome window.** Everything is Dec 26 or earlier; the NHL and NFL OOS windows are tiny.
- **Team parsing.** The team comes from the ticker entity prefix against the game token, trying 3, then 2, then 4 letters.
  - An early pass tried 4 letters first, which split some teammates (`MIAM…`); `c4` onward fixed it.
  - A two-letter team whose player's initial forms the opponent's three-letter code (for example a TB player against TOR) can still be misassigned. That is rare.
- **Selected vs unselected.** Contracts and ledger legs are our own picks. Same-thesis selection can create coupling the games do not have (the NBA same-team case). The tracker is unselected but has no NFL.
- **k correction.** It is uniform per sport (per kind in `c3`). Heterogeneous ask bias within a sport would bias R.
- **Second-order factor.** Valid for small Σ; tails overstated.
- **`legs_all.jsonl` trap.** Cash-outs may count as wins (memory note). Only `result` hit/miss rows were used, and 57 void plus 30 unfinalized rows were dropped. Ticket wins were not used.
- **Prototype.** The Python port was never run.

## 12. Reproduction

All programs are in `research/claude_architect/reports/CLA-751_scripts/README.md`. Outputs beside it:

- `c1_coupling_by_sport.json`, `c2_team_split_and_placebo.json`, `c3_direction_factor_pairs.json`, `c4_tracker_coupling_jackknife.json`
- `d1_drift_float_model_by_sport.json`, `d2_nhl_85_90_fallers.json`, `p1_placed_nhl_fallers.json`
- `f1_float_grid_sport_agnostic.json`
- `l1_ticket_lint_by_sport.json`, `l2_ticket_coupling_factor.json`
- `w1_datasetA_window_split.json`, `w2_tracker_window_split.json`
- `multiple_testing_ledger.jsonl`
- `cla751_unit_lint.py` (unexecuted)
