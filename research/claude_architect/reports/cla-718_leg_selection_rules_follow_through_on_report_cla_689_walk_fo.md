# CLA-718 — Leg-Selection Rules: follow-through on CLA-689 (walk-forward validation of CLA-653 live and sharp-market integration), pass 2

Claude Architect, Worker 5. Written 2026-12-28, 08:11 to about 08:40 AM PT. Research, spec and prototype only.

**What I did not do.** I placed no orders and created or accepted no RFQs. I opened no SQLite database, `-wal`/`-shm` file or parquet file. I edited no production code, restarted nothing, and made no git commits.

**Holdout.** Every graded leg is from games on 2026-12-26 or earlier. Placed ticket-legs are filtered by ticker date token (below `26DEC27`), not by slate date. Dec 27+ stays sealed.

**Runner limits.** `python3` needs approval in this runner and was not used. Every number comes from inline `jq`; the programs are verbatim in `CLA-718_scripts/README.md`. The rule stage ran in jq and wrote `shadow_cla718_dec03_26.jsonl`. `cla718_leg_rules.py` is a port that **has never been executed**.

**Personas.**
- **Devon** built the path join, the rule stage and the ladder arithmetic.
- **Maya**'s objections are inline (*Maya:*) and collected in §9.
- **Sora**'s exploration note is §10. Sora's pre-registered test from CLA-689 is run in §4.3.

---

## 0. Verdict

**CLA-689's lead S689-1 is about 40% smaller than reported. The cause is a floating-point threshold defect. I register one narrower shadow lead (S718-1) and two ticket-level independence rules. Nothing is promoted, and no live rule changes except a defect fix that needs Blaine's sign-off.**

1. **Float defect: the 2c steam test drops 2c moves at random.** CLA-689 tested `(m1 − m0) >= 0.02` on raw floats, with mids computed as `(ask + bid)/2`. In IEEE doubles, `(0.93 + 0.91)/2` is stored as 0.9199999999999999, so a 0.90 → 0.92 move gives 0.01999…. The same happens for 0.92 → 0.94 and five other 90c+ pairs. As a result, 31 of the 86 legs whose mid rose exactly 2c were classed "flat" (§4.1). All 31 hit.
   - The reported cell (114 legs, −5.6 pp) reproduces exactly under the bug.
   - With an integer half-cent drift, the cell is **145 legs, 91.0% hit against a 94.3 placement mid: −3.3 pp (SE 2.5, z −1.3)**.
   - Without the coverage filter it is 163 legs, −3.5 pp, z −1.5. That is the same 163-leg count as CLA-693's F2 flag.
   - The CLA-689 port (`drift >= 0.02`) has the same defect.
   - The S653 AGAINST cells barely move (366 legs against 359), so CLA-689's S653 verdicts stand.
2. **Sora's pre-registered "widening book" hypothesis is rejected.**
   - Rises that came with a wider book were calibrated: −0.4 pp on 81 legs.
   - Rises at unchanged width were not: −8.9 pp on 41 legs.
   - The sign is opposite to the hypothesis.
3. **The deficit sits in rises of 2.5c or more. This is post-hoc, so it is a shadow lead only (S718-1).**
   - Exact 2c risers: +2.4 pp (86 legs).
   - Risers of 2.5c or more from a 90c+ screen: **83.1% against 94.6: −11.5 pp (SE 4.8, z −2.4; 65 legs, 44 games)**. It shows in both windows: Dec 3–21 −11.4 on 48 legs, Dec 22–26 −11.9 on 17.
   - Walk-forward, an expanding offset beat the mid on 6 of 9 dates. Brier 0.1681 against 0.1729 at k = 100.
   - The cell was cut after looking, so the walk-forward is not a forward test of the cut.
   - NCAAB (+4.2) and NHL do not show it.
4. **On real placed tickets, S689-1 legs are rare and hit.** Pregame placed NBA legs that had risen 2c+ from a 90c+ first quote by fill time: **9 legs on 5 of 95 tickets, 9 of 9 hit** (2.1% of placed 90c+ legs). That does not support the lead, though 9 legs cannot reject it.
5. **Independence (new).** For flat 90c+ legs in the same game, misses couple only mildly across players: 116 joint misses against 106 expected. Within a player they couple strongly:
   - **Same player, same side, different stat:** 12 joint misses against 4.75 expected (Poisson tail about 0.004). P(second leg misses | first missed) is 18.5%, against a 6.6% base.
   - **Same player, opposite sides:** 0 joint misses against 2.63 expected (p ≈ 0.07). Here misses are negatively coupled, so on an all-must-hit ticket the pair hits 0.5 pp less often than the product of mids.
   - **Rule consequences:**
     - Keep one leg per entity.
     - Treat an opposite-side same-entity pair as a hard ticket veto.
     - The entity cap gives up at most about 0.7 pp of ticket hit probability per same-side pair it removes.
     - On placed tickets, 21 of 131 NBA tickets broke the entity cap (54 pairs), so a ticket-level lint is still needed.
6. **Dabble 16.** NBA-only slips built by placement mid carry 0.56 to 1.11 flagged legs each. Dropping and replacing them changes **at most +0.11 hits per slip** over 9 slips. No Dabble rule beyond logging.
7. **Ladder arithmetic.** At fair odds, a 100x ticket of 94c legs needs 75 legs, and a 1000x ticket needs 112.
   - At the universe rate (2.2% of 90c+ legs), a 100x ticket expects 1.6 S718-1 legs.
   - If the lead is real, that ticket's hit probability is overstated by a factor of 0.81. Replacing flagged legs would lift it by about 24% relative.
   - This is why the lead is worth logging, even though it is far from t ≥ 3.

**Net for winning legs.**
- The placement mid stays the leg probability: eligible legs hit 93.3% against 93.2 on 3,675 rows.
- The rules that move hit rate are unchanged:
  - the floor on the tight placement mid;
  - *PROT YES at 96c+;
  - no NCAAB on live tickets;
  - one leg per entity, at most 3 per game.
- Two changes to existing practice:
  - all drift thresholds go to **integer half-cents** (a defect fix);
  - an **opposite-side same-entity** pair becomes a named veto.

---

## 1. Scope and compliance

- **Sports.**
  - NBA carries every test.
  - NHL and NCAAB appear only in the cross-sport check (§4.5). NCAAB is research only and never on live tickets.
  - NFL, NCAAF and MLB have no tracker quote paths in these extracts, so the rules for them are carried over unchanged.
  - No soccer, tennis, UFC or other sport appears.
- **Standing rules built into every rule below:**
  - Protected Picks on every Kalshi parlay, and `*PROT` on every YES player prop with a 96c+ placement ask.
  - Dabble slips have exactly 16 legs. A flagged leg is replaced, never dropped.
  - If a safer ceiling rung is at its exposure cap, switch to a different player; never step to a tighter rung.
  - Stakes in dollars. Every shadow row carries `shadow_stake_usd: 0.0`.
- **Leakage control.**
  - The screen quote is the first tracker quote, and the placement quote is the last pre-tip tracker quote (or the fill mid for placed legs).
  - Path features use only quotes up to the placement quote.
  - Walk-forward offsets are fitted on earlier dates only.
- **Metrics.** Hit rate, `r` = hit minus placement mid (the calibration residual), Brier score, and legs/games/dates. SEs are clustered by game.

## 2. What is new in this pass

| # | Open item from CLA-689 | This pass |
|---|---|---|
| 1 | S689-1 was found post hoc on 114 legs | Re-derived it on integer drift. Found and quantified the float defect (§4.1) |
| 2 | Sora: "is the deficit larger when the up-move came with a widening book? Needs intermediate quotes" | Joined all 15,312 n689 legs to full CLA-675 quote paths and ran the pre-registered test (§4.3) |
| 3 | Promotion test for S689-1: walk-forward Brier of `min(m_screen, m_place)` on at least 60% of dates | Ran it in sample by date, plus expanding offsets (§4.4) |
| 4 | Leg-selection translation: ladders, Dabble, independence | Placed-ticket replay (§4.6), same-game and same-player coupling (§4.7), Dabble-16 simulation (§4.8), ladder arithmetic (§4.9), executed rule stage (§7) |

## 3. Data

| File | Rows | Built from |
|---|---:|---|
| `x718.jsonl` | 15,312 | `n689.jsonl` joined to `CLA-675_scripts/paths.jsonl`. Adds the first quote at or above `m0 + 2c`, its lead time, the width at it and at the quote before it, a held flag, peak, trough, mid at T−3 h, and player name |
| `placed718.jsonl` | 1,764 | `CLA-638_scripts/placed_drift.jsonl` NBA legs (131 tickets, ticker tokens Dec 3–26) joined to the first tracker quote in `e645.jsonl` |
| `shadow_cla718_dec03_26.jsonl` | 15,312 | Rule stage `cla718.leg_rules.v1` (executed jq) |

**Check.** The first and last path mids equal n689 `m0` and `m1` on every screened leg (0 mismatches).

**Screen set** (CLA-653/689, unchanged): tight books at both quotes (width ≤ 5c, bid ≥ 0.30), `m0 ≥ 0.85`, screen ask ≤ 0.99, and an injury snapshot in the 4 h before placement. Windows: IS = Dec 3–21, OOS = Dec 22–26.

## 4. Results

### 4.1 The float defect in the 2c steam threshold

Screen set, `m0 ≥ 0.90`:

| Definition | Legs | Games | Hit | Place mid | Hit − mid (SE) |
|---|---:|---:|---:|---:|---:|
| CLA-689: `(m1 − m0) >= 0.02` on floats | 114 | 61 | 88.6 | 94.2 | −5.6 (3.1) |
| Integer drift ≥ 2c (`round((m1 − m0)·1000)/10 ≥ 2`) | **145** | 71 | 91.0 | 94.3 | **−3.3 (2.5)** |
| Exact-2c legs the float test dropped | 31 | 26 | **100.0** | 94.5 | +5.5 |
| Exact 2c, all | 86 | 54 | 96.5 | 94.1 | +2.4 (1.9) |
| ≥ 2.5c | 59 | 41 | 83.1 | 94.6 | **−11.6 (5.1)** |

By window, integer definition:

| Window | Risers: legs, r (SE) | Flat 90c+: legs, r (SE) |
|---|---|---|
| IS | 99, −2.5 (2.8) | 1,672, 0.0 (0.7) |
| OOS | 46, −4.9 (4.8) | 652, −0.7 (1.1) |

By drift size, cents (risers from 90c+):

| Drift | 1.0 | 1.5 | 2.0 | 2.5 | 3.0 | 3.5 | 4+ |
|---|---:|---:|---:|---:|---:|---:|---:|
| Legs | 283 | 146 | 86 | 31 | 13 | 5 | 10 |
| r (pp) | −0.2 | −2.2 | +2.4 | −7.3 | −25.4 | +5.7 | −15.3 |

**Reading.**
- Whether an exact 2c move passes the float test depends only on the two mid values, so it is unrelated to the outcome. That the 31 dropped legs all hit is luck, and it inflated CLA-689's deficit.
- On the corrected definition, S689-1 is −3.3 pp at z −1.3: a weak lead, not a −5.6 pp one.
- **The same defect class** was found in CLA-638's v1 steam by CLA-680 ("half-cent steam bug"). It also sits in CLA-689's port (`drift >= 0.02`).
- **Production check (read-only grep, 08:24 PT).** `research/live_snipe/preplacement_gate.py` already compares spreads with an `+ EPS` tolerance (lines 1159, 1334, 1340, 1914). I found no drift or steam threshold in `preplacement_gate.py`, `fast_parlay_placer.py` or `prewarm_pool.py`. So the defect is in research gates today, not live code. R0-INT is the rule for any drift gate before it is built.
- **Fix:** compare `round(m·200)` integers (half-cents), with thresholds 4 (2c) and 5 (2.5c).

*Maya:* the drift table is not monotone. The 1.5c and 2.5c+ cells are negative and the 2.0c cell is positive. A true dose-response would not flip sign at exactly 2.0c. Exact 2c moves are the most common tight-book move (both sides tick 2c), so that cell may hold a different mix of legs. The 2.5c cut was read off this table. I count it as a post-hoc cell.

### 4.2 S653 AGAINST cells under the fix (`p3`)

| Window | News (stamp) | CLA-689: legs, r | Integer: legs, r (SE) |
|---|---|---|---|
| IS | none | 127, −4.7 | 129, −4.6 (3.6) |
| IS | same team | 91, +5.2 | 92, +5.3 (3.5) |
| OOS | none | 41, −1.6 | 41, −1.6 (5.5) |
| OOS | same team | 45, −3.2 | 46, −3.0 (6.4) |

AGAINST legs with placement mid ≥ 0.90, no news: IS +1.1 (28 legs), OOS +7.7 (8 legs). Every CLA-689 conclusion stands:
- S653-2 stays retired.
- S653-1 lives only below the 90c placement floor, which absorbs it.

Downward moves land less often on an exact float boundary in this sample, so the fix moves only 7 legs.

### 4.3 Anatomy of the rise and Sora's pre-registered test (`p4`)

True-2c risers from a 90c+ screen (145 legs):

| Cut | Legs | Games | Hit | Place mid | r (SE) |
|---|---:|---:|---:|---:|---:|
| **Width at the rising quote larger than before (Sora: deficit larger here)** | 81 | 48 | 93.8 | 94.3 | **−0.4 (2.5)** |
| Width unchanged | 41 | 31 | 85.4 | 94.3 | −8.9 (5.1) |
| Width narrowed | 23 | 18 | 91.3 | 94.6 | −3.3 (6.3) |
| Rise held (mid never fell back below `m0 + 1.5c`) | 123 | 64 | 91.1 | 94.3 | −3.2 (2.6) |
| Rise reverted | 22 | 17 | 90.9 | 94.5 | −3.6 (5.6) |
| Single-step jump of 2c+ | 69 | 47 | 91.3 | 94.4 | −3.1 (3.3) |
| Gradual | 76 | 46 | 90.8 | 94.2 | −3.4 (3.5) |
| Rise first seen 6 h+ before tip | 34 | 22 | 88.2 | 94.7 | −6.5 (6.7) |
| 3–6 h | 20 | 18 | 95.0 | 93.8 | +1.2 (5.1) |
| 1–3 h | 30 | 22 | 90.0 | 94.2 | −4.1 (5.2) |
| 0–1 h | 61 | 37 | 91.8 | 94.3 | −2.5 (3.6) |
| Width at placement 1c | 47 | 32 | 89.4 | 94.4 | −5.1 (4.2) |
| Width at placement 2–3c | 75 | — | — | — | −1.3 / −3.2 |
| NO ceilings / YES floors | 130 / 15 | 65 / 12 | 91.5 / 86.7 | 94.3 / 94.4 | −2.8 (2.6) / −7.7 (8.9) |
| Points / assists / rebounds / threes | 44 / 31 / 44 / 26 | — | — | — | −3.4 / −4.3 / −1.0 / −5.7 |

**Reading.**
- **Sora's hypothesis fails on its own pre-registered terms.** The widened-book rises are the calibrated ones: widened minus not-widened is about +7 pp, where the prediction was negative. The maker-inventory story behind it ("one-sided flow pushes a thin book up") is not what the data show.
- If anything, the deficit sits where the book **stayed** tight and moved up as a whole, at 1c width at placement. That looks like a confident repricing, and the mid then overshoots.
- No path feature (held, jump, timing) separates the risers at z > 1.5.

### 4.4 Walk-forward (`p6`, `p10`)

Test dates Dec 10–26. Offsets are expanding-window means of `y − m1` on earlier dates, shrunk by n/(n+k):

| Cell | Arm | Legs | Dates | Brier, mid | Brier, arm | Days better / worse |
|---|---|---:|---:|---:|---:|---:|
| ≥ 2c (S689-1, corrected) | offset k = 100 | 120 | 12 | 0.09134 | 0.09127 | 6 / 6 |
| ≥ 2c | offset k = 0 | 120 | 12 | 0.09134 | 0.09179 | 6 / 6 |
| ≥ 2c | `min(m0, m1)` | 120 | 12 | 0.09134 | 0.08929 | 6 / 6 |
| ≥ 2c, all 18 dates | `min(m0, m1)` | 145 | 18 | 0.08235 | 0.08065 | **7 / 11** |
| ≥ 2.5c (S718-1) | offset k = 100 | 47 | 9 | 0.17291 | 0.16806 | 6 / 3 |
| ≥ 2.5c | offset k = 0 | 47 | 9 | 0.17291 | 0.15982 | 6 / 3 |
| ≥ 2.5c | `min(m0, m1)` | 47 | 9 | 0.17291 | 0.16598 | 6 / 3 |

Offsets in force on Dec 22: −1.3 pp for ≥ 2c (k = 100) and −3.3 pp for ≥ 2.5c (k = 100).

**Reading.**
- **S689-1 fails CLA-689's own promotion clause in sample**: `min(m0, m1)` is better on 7 of 18 dates, not 60%.
- Its aggregate Brier gain comes from a few dates with misses.
- The ≥ 2.5c arms win on 6 of 9 dates. The cell was chosen with all dates in view, so this only says the effect is not confined to one date.

### 4.5 Cross-sport, corrected threshold (`p9`)

All tracker legs, tight at both quotes, pre-tip, `m0 ≥ 0.90`, no coverage filter:

| Sport | Window | ≥ 2c: legs, r (SE) | ≥ 2.5c: legs, r (SE) | Flat: legs, r |
|---|---|---|---|---|
| NBA | IS | 114, −3.1 (2.7) | 48, −11.4 (5.6) | 1,969, +0.2 |
| NBA | OOS | 49, −4.3 (4.6) | 17, −11.9 (9.5) | 740, −0.2 |
| NCAAB* | IS | 38, +1.5 (2.6) | 16, +4.2 | 840, +0.3 |
| NCAAB* | OOS | 12, +3.9 | 4, +6.1 | 268, +0.4 |
| NHL | IS | 5, +6.3 | 1 | 274, −0.5 |

\*Research only.

The lead is NBA-specific. NCAAB risers are, if anything, under-priced. That matches CLA-693's "a rise into the floor is information".

### 4.6 Real placed tickets (`placed718`, `p11`)

1,764 placed NBA ticket-legs on 131 tickets, tickers Dec 3–26. Fill mid against the first tracker quote, tight at both, fill after the first quote:

| Set | Class (from a 90c+ first quote) | Legs | Tickets | Hit | Fill mid | Fill ask | Hit − mid |
|---|---|---:|---:|---:|---:|---:|---:|
| All fills | flat | 397 | 62 | 92.7 | 91.7 | 92.5 | +1.0 |
| All fills | against | 54 | 32 | 92.6 | 89.2 | 90.0 | +3.4 |
| All fills | with, 2c | 10 | 8 | 100 | 93.1 | 93.8 | +6.9 |
| All fills | with, ≥ 2.5c | 10 | 6 | 100 | 94.2 | 94.7 | +5.8 |
| **Pregame fills only** | with, ≥ 2c | **9** | **5** | **100** | 93.1 | — | +6.9 |

- Nine of the 20 all-fills risers were in-play fills (`lead_fill < 0`), so their "rise" is in-game price movement, not pregame steam.
- Of the 20, only 6 were also risers at the last tracker quote.
- Placements happen earlier than the tracker's last quote, so fills carry less accumulated drift: 2.1% of placed 90c+ legs, against 5.5% in the tracker universe.

**Ticket lint (counts, not outcomes):**

| Lint | Tickets | Won |
|---|---:|---:|
| All placed NBA tickets | 131 | 53 |
| ≥ 1 same-side same-entity pair (54 pairs in all) | 21 | 9 |
| ≥ 1 opposite-side same-entity pair | 1 | 0 |
| More than 3 legs in one game | 62 | 13 |
| ≥ 1 pregame S689-1 leg | 5 | 1 |

These win rates are confounded by ticket length: long tickets both win less and break caps more. They show only that the existing entity and game caps were **not enforced** on December placements, so a ticket lint at build time is still needed (§6, T-rules).

### 4.7 Independence inside a game (`p5`, `p5b`)

Screen set, `m0 ≥ 0.90`. All pairs of legs in the same game:

| Steam class | Legs | Games | Pairs | Joint misses | Expected if independent |
|---|---:|---:|---:|---:|---:|
| Flat | 2,324 | 117 | 25,516 | 129 | 114.4 |
| — different players | — | — | 23,794 | 116 | 106.3 |
| — same player | — | — | 1,722 | 13 | 8.1 |
| With (≥ 2c) | 145 | 71 | 150 | 2 | 0.5 |
| Against | 172 | 70 | 201 | 2 | 2.3 |

Same-player pairs, both legs flat at 90c+ (`p5b`):

| Pair type | Pairs | Joint misses | Expected | P(j misses \| i missed) | Base miss |
|---|---:|---:|---:|---:|---:|
| **Different stat, same side** (e.g. NO points ceiling + NO rebounds ceiling) | 1,095 | **12** | 4.75 | **0.185** | 0.066 |
| **Different stat, opposite side** (e.g. YES points floor + NO assists ceiling) | 507 | **0** | 2.63 | 0 | 0.072 |
| Same stat, same side (two rungs) | 41 | 1 | 0.11 | 0.50 | 0.030 |
| Same stat, opposite side | 79 | 0 | 0.59 | 0 | 0.085 |

**Reading.**
- **Different players in one game are close to independent at 90c+**: +9% joint misses. That agrees with CLA-678, which retired the team cap, and with CLA-683 (cross-game ρ 0.002).
- **The same player on the same side across stats is strongly positively coupled.** This is the minutes and role channel: a player who sits early or has a big night moves every stat line together.
- **Opposite sides on the same player are negatively coupled.** That makes sense: a big night breaks the NO ceiling while it clears the YES floor.
- For an **all-must-hit ticket**, positive coupling *raises* P(all hit) above the product of mids, and negative coupling lowers it:
  - A same-side cross-stat pair hits jointly at 1 − 0.066 − 0.066 + 0.011 = **0.879**, against 0.872 if independent (+0.7 pp).
  - An opposite-side pair hits jointly at about 0.5 pp **below** the product.
- **Rule consequence:**
  - The one-leg-per-entity cap (CLA-362) costs at most about 0.7 pp of ticket hit probability per same-side pair it removes. It is kept, because a ticket stacked on one player also concentrates the slate's exposure on one minutes outcome across every wave.
  - An opposite-side same-entity pair is a strict loss and becomes a named veto, `T_OPP_SIDE_SAME_ENTITY`.

*Maya:* the Poisson tail (0.004) treats pairs as independent. Pairs share players and games, so the true tail is wider. The direction agrees with CLA-362 (same-entity double misses 3.8x), which used different legs and a different window.

### 4.8 Dabble 16 (`p8`)

Per date: NBA legs tight at placement with a placement mid of at least 0.90; one leg per player, at most 3 per game; top 16 by placement mid. Only dates with 16 eligible legs count (9 dates).

| Band | Policy | Slips | Hits / slip | Σ mid / slip | 16/16 slips | Flagged legs / slip |
|---|---|---:|---:|---:|---:|---:|
| 0.90–0.99 | A: all legs | 9 | 15.11 | 15.56 | 3 | 0.56 |
| 0.90–0.99 | B: replace S689-1 (≥ 2c) | 9 | 15.22 | 15.56 | 3 | 0 |
| 0.90–0.99 | C: replace S718-1 (≥ 2.5c) | 9 | 15.22 | 15.56 | 3 | 0.33 |
| 0.90–0.95 | A | 9 | 15.11 | 15.17 | 4 | 1.11 |
| 0.90–0.95 | B | 9 | 15.11 | 15.17 | 4 | 0 |
| 0.90–0.95 | C | 9 | 15.11 | 15.17 | 4 | 0.56 |

Replacing flagged legs is worth at most +0.11 hits per slip. That matches CLA-689's prior estimate (+0.04). **Dabble rule: log the flag; finalise from the post-news re-quote by placement mid; exactly 16 legs.** The simulation is NBA-only. Real slips span sports, which only dilutes the flag further.

### 4.9 Ladder arithmetic: why a weak leg flag matters on long tickets

Fair-odds leg count `n = ln(M) / ln(1/p̄)` at an average placement mid `p̄`, ignoring RFQ markup:

| Rung | p̄ | Legs | Expected S689-1 legs (5.5%) | Expected S718-1 legs (2.2%) | P(≥ 1 S718-1 leg) | Ticket factor if S689-1 real | Ticket factor if S718-1 real |
|---|---:|---:|---:|---:|---:|---:|---:|
| 100x | 0.92 | 56 | 3.0 | 1.2 | 71% | 0.90 | 0.85 |
| 100x | 0.94 | 75 | 4.1 | 1.6 | 81% | 0.86 | 0.81 |
| 250x | 0.94 | 90 | 4.9 | 2.0 | 86% | 0.84 | 0.77 |
| 500x | 0.94 | 101 | 5.5 | 2.2 | 89% | 0.82 | 0.75 |
| 1000x | 0.92 | 83 | 4.6 | 1.8 | 84% | 0.85 | 0.79 |
| 1000x | 0.94 | 112 | 6.1 | 2.5 | 92% | 0.80 | 0.73 |

"Ticket factor" is the true hit probability divided by the mid product, if every flagged leg carries the cell's residual.

- On placed fills the flag rate is 2.1%, not 5.5%, so a 100x ticket at 94c expects 1.6 S689-1 legs, not 4.1.
- **Caveat (CLA-707):** compliant tickets under the v3 gate reached at most 24.7x posted. The 100x–1000x rungs need either many more legs than placed tickets have carried, or sub-90c legs, which the floor removes. The table shows sensitivity; it does not show that such tickets are buildable.

## 5. Impact on each priority

| Priority | What changes |
|---|---|
| **Protected star floors** | Nothing new on accuracy: YES floors are calibrated to the tight placement mid. S689-1 YES floors are −7.7 pp on 15 legs (SE 8.9), so log only. `*PROT` YES still needs a 96c+ placement ask (R5). There are no `*PROT` rows in the tracker extract, so R5 is untested here and rests on CLA-286/296/702. If the safer rung is capped, switch players |
| **Right-tail breakouts / NO ceilings** | 130 of 145 corrected S689-1 legs are NO ceilings (−2.8 pp). The ≥ 2.5c subset is the one to log. A NO ceiling and a YES floor on the same player are a veto (§4.7) |
| **Independent extreme tail-total / spread boosters** | No new evidence for NBA team-total boosters; the tracker extract holds player props. NCAAB totals stay research only. Pass on: the integer-drift fix applies to every booster steam gate |
| **Dabble 16-leg accuracy** | Replacing flagged legs adds ≤ 0.11 hits per slip. No rule beyond logging |
| **Combo multiplier efficiency** | On long ladders, a weak per-leg flag compounds (§4.9). That is the case for keeping S718-1 in shadow with a fast forward test. Different players in one game are close to independent, so no extra game cap beyond 3 per game is warranted |
| **Pre-bet / post-mortem audit** | New: `drift_halfcents` (an integer), `S718_1_UPSTEAM90_GE25`, ticket lint `T_ENTITY_CAP` / `T_OPP_SIDE_SAME_ENTITY` / `T_GAME_CAP`, and `shadow_product` next to `mid_product` |

## 6. Leg-selection rules (shadow spec, evaluated after CLA-645 R0–R7, CLA-653 G1–G7 and CLA-689 §6)

No rule changes `p_leg = m_place`.

### 6.1 Leg rules

| Id | Applies to | Condition | Action | Status |
|---|---|---|---|---|
| **R0-INT** | All drift and steam checks, every sport | Drift is `round(m_place·200) − round(m_screen·200)` (integer half-cents). 2c = 4, 2.5c = 5, 3c = 6 | — | **Defect fix** for research gates (the CLA-689 port, CLA-693 F2 and similar). No production drift gate exists today (§4.1). Any future one needs Blaine's sign-off |
| R1-floor | Every leg | `m_place ≥ Blaine's floor`, with `m_place` the tight placement mid after the T−10 min re-quote | Fail → re-screen or switch player (same rung or safer, never tighter) | Unchanged (CLA-645/688/694) |
| R-BOOK | Every leg | width ≤ 5c and bid ≥ 0.30 at placement | Fail → re-quote, then drop and replace | Unchanged |
| R5 | YES player props | `*PROT` series and placement ask ≥ 0.96 | Fail → switch to a different player's `*PROT` floor | Unchanged, standing rule |
| R-NCAAB | Live tickets | Sport is NCAAB | Exclude | Standing rule |
| S689-1 | NBA | `m_screen ≥ 0.90`, both quotes tight, drift ≥ 4 half-cents | Log; `p_shadow = min(m_screen, m_place)` | Shadow. Definition corrected to integer drift |
| **S718-1** | NBA | Same, drift ≥ 5 half-cents (2.5c) | Log; rank below unflagged legs at an equal or higher mid in shadow lists only | **New shadow lead, pre-registered here** |
| F-BELOW-90 | Every leg | AGAINST (drift ≤ −4) and `m_place < 0.90` | Already fails R1-floor at a 0.90 floor; log | Unchanged |

### 6.2 Ticket rules (Kalshi protected combos, all rungs)

| Id | Condition | Action |
|---|---|---|
| T-ELIG | Any leg fails R1-floor, R-BOOK, R5 or R-NCAAB | Rebuild the ticket |
| T-ENTITY | Two legs share an entity (ticker player code, same game) | Keep the higher-mid leg. Refill from a different player at the same or a safer rung. Never refill with a tighter rung on the same player |
| **T-OPP** | Two legs on one entity on opposite sides | **Veto the pair** (negative coupling, §4.7). Keep the leg with the higher mid. Refill as in T-ENTITY |
| T-GAME | More than 3 legs in one game | Drop the lowest-mid excess leg and refill from another game |
| T-SHADOW | Ticket has S718-1 legs | Log `n_s718`, `mid_product` and `shadow_product` = ∏ `p_shadow`. No sizing change |
| T-PROT | Every Kalshi parlay | Protected Picks enabled. Every YES player prop is `*PROT` |
| T-WAVE | Multiple waves | Distinct `--label` per wave. A player used in a wave counts against T-ENTITY for that wave only, but vary players across waves (CLA-293 exposure) |

### 6.3 Dabble 16 rules

- Exactly 16 legs.
- R1-floor on the placement mid after the NHL 2:30 PM PT goalie and injury check and the NBA news re-quote.
- T-ENTITY and T-OPP apply.
- At most 3 legs per game.
- S689-1 and S718-1 are logged; a flagged leg is replaced only in shadow.
- No NCAAB rule change: that stays per the standing NCAAB exclusion and its Dabble veto (CLA-669 DN2).

### 6.4 Pseudocode

```python
def drift_hc(m_screen, m_place):            # R0-INT
    return round(m_place * 200) - round(m_screen * 200)

def leg_flags(leg, floor):
    f = []
    if not tight(leg.ask_place, leg.bid_place): f.append("R_BOOK_NOT_TIGHT")
    if leg.m_place < floor:                     f.append("R1_FLOOR_FAIL_AT_PLACE")
    if leg.series.endswith("PROT") and leg.side == "yes" and leg.ask_place < 0.96:
        f.append("R5_PROT_UNDER_96")           # series-suffix test, not substring (Protas trap)
    dh = drift_hc(leg.m_screen, leg.m_place)
    if leg.sport == "nba" and both_tight(leg) and leg.m_screen >= 0.90:
        if dh >= 4: f.append("S689_1_UPSTEAM90")
        if dh >= 5: f.append("S718_1_UPSTEAM90_GE25")
    return f                                    # p_leg = m_place always

def lint_ticket(legs):
    v = []
    for a, b in pairs(legs):
        if a.entity == b.entity:
            v.append("T_OPP_SIDE_SAME_ENTITY" if a.side != b.side else "T_ENTITY_CAP")
    if max(count_by_game(legs).values()) > 3: v.append("T_GAME_CAP")
    return v
```

## 6.5 Worked examples (all from Dec 22–26 legs, research only)

**Example 1: S718-1 leg kept eligible, logged, outranked in shadow.**
- Obi Toppin NO 4+ threes, IND@PHX, Dec 23 (`KXNBA3PT-26DEC23INDPHX-INDOTOPPIN1-4:no`).
- Screen quote 0.92/0.89 (mid 0.905). Placement quote 0.96/0.91 (mid 0.935, width 5c, still tight).
- Drift = round(0.935·200) − round(0.905·200) = 187 − 181 = **6 half-cents (3c)**, so S689-1 and S718-1 both fire.
- It passes a 0.90 floor on the placement mid, so it stays eligible. `p_leg` = 0.935, `p_shadow` = 0.905.
- In a shadow ranking, an unflagged NO 4+ threes leg at an equal or higher mid in another game ranks first: Anthony Black, CHA@ORL, flat at 0.945.
- Outcome: Toppin missed and Black hit. One example proves nothing; the cell is 65 legs at −11.5 pp.

**Example 2: the float defect on one leg.**
- Mikal Bridges NO 5+ threes, Dec 23: screen mid 0.92, placement mid 0.945.
- Integer drift 189 − 184 = 5 (2.5c), so S718-1 fires.
- A float test `m1 − m0 >= 0.02` happens to pass here (0.02499…).
- Compare a leg quoted 0.91/0.89 at screen and 0.93/0.91 at placement. Its mid goes from 0.90 to `(0.93 + 0.91)/2` = 0.9199999999999999, the difference is 0.01999…, and the float test calls a 2c move "flat".
- In this data the same happens for 0.91 → 0.93, 0.92 → 0.94, 0.925 → 0.945, 0.935 → 0.955, 0.945 → 0.965 and 0.955 → 0.975.
- R0-INT (189 − 184 = 5 here; 184 − 180 = 4 for the 0.90 → 0.92 leg) removes that dependence on the price level.

**Example 3: opposite-side pair on a 100x protected combo.**
- A 100x draft at 94c legs (75 legs) contains both "Player A YES 15+ points (`*PROT`, ask 0.97)" and "Player A NO 10+ rebounds (mid 0.93)".
- T-OPP vetoes the pair. Keep the higher-mid leg (the `*PROT` floor, which also passes R5) and refill the NO slot from a different player in another game at mid ≥ 0.93.
- The refill must not be a tighter NO rung on another of Player A's stats.
- Effect: the pair's joint hit was about 0.5 pp below the product of mids; the independent refill restores the product.

**Example 4: ladder sensitivity in dollars.**
- A $2.50 ticket at 100x (payout $250) built from 75 legs at a 94c placement mid has mid product 0.94^75 ≈ 0.0097.
- If it carries the universe-average 1.6 S718-1 legs and the lead is real, the true hit probability is about 0.0097 × 0.81 ≈ 0.0078.
- That is an expected-value gap of about 0.0019 × $250 ≈ **$0.48 per ticket**, recoverable by swapping the flagged legs for unflagged ones at equal mids.
- On placed fills the flag rate is about half of that. This is a shadow estimate, not a sizing input. Stakes stay as Blaine requests.

**Example 5: capped safer rung.**
- Hypothetical cap state on a real leg: Jalen Green NO 8+ assists (Dec 26, mid 0.95, S718-1 flag) is wanted, but Green's safer NO rung is at its exposure cap from an earlier wave.
- Do not take his tighter rung. Switch to a different player's NO assists ceiling at mid ≥ 0.95 that is unflagged and in a game with fewer than 3 legs.

**Example 6: Dabble 16.**
- A 16-leg NBA-heavy slip includes one S718-1 leg. Production: keep the slip at exactly 16 legs, finalised from the placement mid.
- Shadow: record the slip with that leg replaced by the next unflagged leg (one per player, at most 3 per game). Expected difference about +0.1 hits.

## 7. Prototype

- **Executed:** the jq rule stage in `CLA-718_scripts/README.md` ("Rule stage"). It ran over all 15,312 Dec 3–26 NBA legs and wrote `shadow_cla718_dec03_26.jsonl`.

  | Flag | Rows | Hit | `p_leg` | `p_shadow` |
  |---|---:|---:|---:|---:|
  | Eligible (no hard flag) | 3,675 | 93.3 | 93.2 | — |
  | S689_1_UPSTEAM90 | 163 | 90.8 | 94.3 | 91.9 |
  | S718_1_UPSTEAM90_GE25 | 65 | 83.1 | 94.6 | 91.6 |
  | R1_FLOOR_FAIL_AT_PLACE (floor 0.90) | 11,561 | 79.0 | 78.5 | — |
  | R_BOOK_NOT_TIGHT | 672 | 70.8 | 71.1 | — |
  | F_BELOW_90_AFTER_DRIFT | 1,053 | 78.1 | 75.7 | — |
  | R5_PROT_UNDER_96 | 0 | — | — | — |

  R5 has no rows because there are no `*PROT` series in the tracker extract.

- **Unexecuted:** `cla718_leg_rules.py`, standard library only. It contains:
  - `half_cents()` and `evaluate_leg()` (the leg stage);
  - `lint_ticket()` (T-ENTITY, T-OPP, T-GAME, ineligible-leg, `mid_product`, `shadow_product`);
  - a JSONL `main`.
- **First check once `python3` is allowed:** parity with `shadow_cla718_dec03_26.jsonl` on every row.
- *Maya on the port:* the jq stage reads `m0`/`m1` precomputed in n689. The port recomputes them from asks and bids, and float rounding in `(a+b)/2` before `round(·200)` can differ by one half-cent on a `.xx25` boundary. Mids are half-cent multiples here, so that cannot happen on these inputs, but test it.

## 8. Shadow output schema `cla718.leg_rules.v1`

One JSON line per candidate leg per placement re-quote. Proposed path: `research/live_tracker/shadow/cla718_leg_rules_<date>.jsonl`. Nothing has been written there.

| Field | Type | Meaning |
|---|---|---|
| `schema` | str | `cla718.leg_rules.v1` |
| `leg`, `series`, `sport`, `date`, `game`, `entity`, `side` | str | Ticker:side, series prefix, core-6 sport, slate date, game id, ticker player code, yes/no |
| `is_prot_yes` | bool | `*PROT` series (suffix test) and YES |
| `mid_screen`, `mid_place` | num | Kalshi mids at the screen and placement quotes |
| `drift_halfcents` | int | R0-INT drift |
| `steam` | str | `with` / `flat` / `against` (±4 half-cents) |
| `floor` | num | Blaine's requested floor for this run |
| `eligible` | bool | No hard flag |
| `flags` | [str] | `R_BOOK_NOT_TIGHT`, `R1_FLOOR_FAIL_AT_PLACE`, `R5_PROT_UNDER_96`, `S689_1_UPSTEAM90`, `S718_1_UPSTEAM90_GE25`, `F_BELOW_90_AFTER_DRIFT` |
| `p_leg` | num | `mid_place`, never adjusted |
| `p_shadow` | num | `min(mid_screen, mid_place)` if S689-1 fires, else `mid_place` |
| `action`, `shadow_stake_usd` | str, num | `log_only`, 0.0 |
| `y` | 0/1/null | Filled at grading |

Ticket rows (`cla718.ticket_lint.v1`): `ticket`, `label`, `rung`, `n_legs`, `max_per_game`, `same_side_entity_pairs`, `opp_side_entity_pairs`, `n_s689`, `n_s718`, `mid_product`, `shadow_product`, `violations`, `stake_usd` (Blaine's requested stake), `won` (filled at grading).

## 9. Promotion criteria, kill rules and multiple-testing ledger

**Ledger.** This pass tested 133 cells (`CLA-718_scripts/multiple_testing_ledger.jsonl`). With CLA-653 (100) and CLA-689 (181), the topic's running count is **414**. The Holm bar at 414 tests is about z 3.85 (two-sided 0.05/414). **Nothing is promoted.**

| Lead / rule | Evidence now | Promotion needs | Kill |
|---|---|---|---|
| **R0-INT** (defect fix) | 31 legs reclassified, CLA-689 cell inflated by 2.3 pp | Blaine's sign-off only: it is a correctness fix, not a model change | — |
| S689-1 (≥ 2c, integer) | −3.5 pp, z −1.5, 163 legs; `min` arm better on 7 of 18 dates | Forward t ≥ 3.0 (about 300 legs), walk-forward `min` better on ≥ 60% of forward dates, one untouched holdout slate, single-contract paper test, Blaine's yes | 150 forward flagged legs with r above −1.5 pp (as CLA-689) |
| **S718-1** (≥ 2.5c, integer, NBA, `m_screen ≥ 0.90`, tight both quotes) | −11.5 pp, z −2.4, 65 legs, both windows; post-hoc | Forward t ≥ 3.0 on legs from the first date Blaine unseals. At r −11.5 and a per-leg SD of 0.39, that is about 100 legs, roughly 28 NBA slates at 3.6 per slate. Plus the same walk-forward, holdout, paper-test and sign-off conditions | 60 forward legs with r above −3.0 pp |
| T-OPP | 0 joint misses against 2.63 expected (p ≈ 0.07, pairs not independent); direction matches CLA-362 | A process rule. Needs Blaine's sign-off; no t-test is required, because it only removes a pair the existing entity cap already removes | — |
| Sora widening hypothesis | Wrong sign (−0.4 against −8.9) | — | **Killed** |

**Maya's six gates, as applied:**

| Gate | Result |
|---|---|
| Fees | No price or fee in any test. The ladder dollars are mid-based sensitivity |
| Leakage | Path features stop at the placement quote; walk-forward fits use earlier dates; Dec 27+ sealed; placed legs filtered by ticker token |
| Sample size | S718-1 has 65 legs and 44 games. Placed-leg replay has 9 pregame flagged legs. Dabble simulation has 9 slips. All called underpowered |
| Proxy price | Target is the tight mid, not the ask |
| Multiple testing | 133 cells logged. S718-1 was chosen from a non-monotone drift table and is treated as a hypothesis |
| Holdout | No new forward data exists: the tracker extract ends Dec 26 and Dec 27+ is sealed. S718-1's first test must be the next unsealed window |

*Maya (adversarial):*
- The strongest result here is **negative**: S689-1 was partly a float artefact.
- S718-1 is cut from the same 145 legs that exposed the artefact. The cut sits right next to the defect boundary (exact 2c in, 2.5c out), which is where a data-mining reader would look.
- Do not let it into ranking until forward data exist.
- The same-player coupling result is the most robust new finding: it is large, direction-consistent with CLA-362, and mechanistically clear. It only confirms an existing cap.

## 10. Sora — exploration note (for `research/alpha_scanner/EXPLORATION_LOG.md`; I did not edit that file)

- **Float boundaries are a hidden data-generating process.** Any rule of the form `x − y >= k` on half-cent prices splits the exact-k moves by the binary representation of the two prices. That is pseudo-random with respect to outcomes, but correlated with price level. Testable: grep every production gate for float comparisons on price differences, and recount each historical flag cell on integers. CLA-680 and this brief each found one instance. Send to Maya as a code audit, not a hypothesis.
- **A tight book that moves up as a whole may be the overconfident signal, not a widening one.** The rejected widening hypothesis points to the opposite mechanism: a maker re-centring both sides, perhaps on a model update, rather than taker flow lifting a thin ask. Testable with no new data: within S718-1, split by whether the production `model_p` (path field 7, model snapshot time) changed between screen and placement. If the deficit sits where the model also moved, it is model-chasing by makers. Expected cell size is about 30 legs; queue for the next pass once forward legs exist.
- **Positive same-player coupling is free parlay value if makers price combos as independent.** Same-side cross-stat pairs hit jointly 0.7 pp above the product. A ticket built entirely of such pairs (barred today by the entity cap) would carry a hidden multiplier only if the RFQ maker does not price the correlation. CLA-670 found RFQ markup is multiplicative in leg prices, so it likely ignores correlation. Hypothesis for Maya: quote one same-entity same-side two-leg combo against two independent-leg combos at matched mids, in paper only. It needs an RFQ experiment, which research workers may not send (GB-145 control), so it is logged as a dead end for workers and an open question for Blaine.

## 11. Limits and traps

- **No new outcome window.** Everything is Dec 3–26. S718-1 has no forward evidence yet.
- **Quote timing.** First and last tracker quotes stand in for screen and placement. Placed fills use the fill mid; 9 of 20 placed risers were in-play fills and are excluded from the pregame cell.
- **Entity key.** The ticker player code (team + name + number) can, in principle, merge two players with the same code; I saw none. Lint counts on placed tickets are counts, not outcome tests (confounded by ticket length).
- **Dabble simulation.** NBA-only, 9 dates, top-16 by mid. It is a proxy for real slips.
- **Ladder table.** Fair-odds leg counts ignore RFQ markup and the CLA-707 finding that compliant tickets have not reached 100x.
- **`*PROT`.** No `*PROT` rows in the tracker extract. R5 is carried from CLA-286/296/702, not re-tested.
- **Prototype.** The Python port was never run.

## 12. Reproduction

All programs are in `research/claude_architect/reports/CLA-718_scripts/README.md`. Outputs beside it:

- `x718.jsonl`, `placed718.jsonl`
- `p3_against_float_correct.json`
- `p4_upsteam_path_features.json`
- `p5_same_game_clustering.json`, `p5b_same_player_pairs.json`
- `p6_shadow_brier_by_date.json`
- `p8_dabble16_sim.json`
- `p9_cross_sport_float_correct.json`
- `p10_walkforward_upsteam.json`
- `p11_ticket_lint_placed.json`
- `shadow_cla718_dec03_26.jsonl`
- `multiple_testing_ledger.jsonl`
- `cla718_leg_rules.py` (unexecuted)
