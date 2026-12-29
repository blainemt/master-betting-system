# CLA-762 — Cross-sport transfer: follow-through on CLA-713 (live gate v2 on placed legs), pass 2

Date: 2026-12-28, about 09:38–10:15 AM PT. Author: Claude Architect (Worker 2). This is research, spec and shadow prototype only.

What I did not do:
- I opened no database (no `*.db`, `-wal`, `-shm` or snapshot file) and made no network call.
- I sent no order or RFQ, edited no production file, restarted nothing and ran no git write.

Every graded outcome has a ticker date token between 26DEC03 and 26DEC26, so the Dec 27+ holdout stays sealed. `python3` was refused in this worker. Every number below comes from inline jq. The Python port in `CLA-762_scripts/` is **not executed**.

**Result: 0 promotions. 0 of 163 z-cells pass Bonferroni.**

## Executive summary

CLA-713 proposed four mechanisms:
- **S713-1:** a leg that moved before placement is re-quoted until it settles.
- **The `*PROT` 96c floor**, checked on the mid.
- **S713-2:** a cap on how often one leg is reused across tickets.
- **S713-3:** Dabble slips may carry 2 legs per game, from distinct players.

I tested whether each one transfers across NBA, NFL, NHL, NCAAB, NCAAF and MLB. I used four kinds of data that CLA-713 and CLA-735 did not use:
- placement-to-placement ("fill-to-fill") steam, which covers NFL;
- an NFL kickoff join, so NFL phase can be evaluated;
- a settle-time test on 22,267 tracker quote paths;
- same-game double-miss counts on tracker, placed and Dabble legs.

1. **S713-1 does not transfer, and it is weaker than reported even in NBA.**
   - **Tracker legs.** On the tracker universe, the first pregame move of 2c or more is calibrated at the post-move mid in every sport with quotes:

     | Sport | Gap at post-move mid | Legs | z |
     |---|---:|---:|---:|
     | NBA | +0.7 pp | 1,429 | 0.70 |
     | NCAAB | −0.9 pp | 1,361 | −0.83 |
     | NHL | +2.1 pp | 142 | 0.73 |

   - **Waiting does not help.** After a move, the price reverses by only 0.3–0.5c. The median wait is 60–65 minutes, and 20–29% of moved legs never settle before tip. The settled mid is no better calibrated (NBA −0.1, NCAAB −0.4, NHL +0.9 pp).
   - **Placed legs, counted once each** (the CLA-735 rule):

     | Cell | Gap | Legs | Games | z |
     |---|---:|---:|---:|---:|
     | NBA moved, all families | −3.3 pp | 265 | 59 | −1.56 |
     | NBA moved, legal families | −0.5 pp | 64 | | |
     | NCAAB moved | −3.2 pp | 70 | | |
     | NHL moved (all banned families) | −6.2 pp | 23 | | |

     CLA-713 reported −5.8 pp (z −2.33) because it counted each leg once per wave.
   - **Fill-to-fill steam** (the only steam measure available for NFL): moved legs ran −3.1 pp (105 legs, z −0.66) against −0.1 pp for flat legs (750).
   - **Verdict:** S713-1 stays a cheap safety re-quote in every sport. It is not a veto anywhere. Its hard-veto path should be closed.
2. **The `*PROT` 96c floor transfers to NFL, and NFL needs it more.**
   - `*PROT` exists only in NBA and NFL (CLA-542).
   - **NFL `*PROT` YES:** below 0.90 the gap is −15.4 pp (48 legs, 7 games). At 0.90–0.955 it is −18.2 pp (15 legs, 6 games). At 0.955 or above, 4 of 4 hit (1 game). Kappa is 2.21, so each NFL `*PROT` leg costs about twice the multiplier its price implies.
   - **NBA, counted once per leg:** 0.90–0.955 ran −2.2 pp (179 legs, z −0.88). CLA-713 reported −4.7 pp on 643 rows, again from copy inflation. At 0.955 or above, 32 of 32 hit.
   - The floor is a rule, not a fitted edge. Keep it as it is.
3. **S713-2 (reuse cap) is NBA-only as a probability effect.**

   | Sport | Legs with more than 5 earlier copies | Gap | z |
   |---|---:|---:|---:|
   | NBA | 123 | −4.5 pp | −1.66 |
   | NHL | 80 | +2.3 pp | 0.42 |
   | NCAAB | 28 | −6.0 pp | |
   | NFL | 6 | n/a | |

   The NBA cell carries most of its loss in 10 h1 legs (−29.8 pp); h2 ran −2.3 pp. Keep it in every sport as an **exposure** cap. It is not a probability adjustment.
4. **S713-3 (Dabble cap of 2 per game, distinct players) transfers to NBA, NHL and NFL.** Same-game double misses match independence on tracker, placed and Dabble legs (tables in §4.5; the largest |z| is 0.99). NHL is the only possible exception:
   - **Tracker opposite-team points-NO pairs:** 47 double misses against 75.7 expected (z −2.16). This **does not replicate** on placed legs (48 against 45.1).
   - **NHL same-team pairs:** they flip sign between halves (h1 56 against 38.1, h2 6 against 12.9).

   Shadow **S762-4** asks Dabble NHL builds to take the second leg in a game from the other team. That is an exposure guard only.
5. **NFL phase is now evaluable.** The nflverse kickoff join matched 265 of 265 placed NFL legs. In-play NFL legs ran −8.5 pp (57 legs, 4 games, z −0.87), against −1.2 pp pregame (208 legs, 15 games). G4 can use `data/raw/nfl_games.csv` for NFL instead of returning `G4_PHASE_UNKNOWN`.
6. **NCAAF and MLB cannot be tested on Kalshi legs.**
   - NCAAF has 7 placed legs, none with a fill book. Its bowl ladder logs are gzip, which this runner cannot read.
   - MLB is out of season. Its only line history is in SQLite (CLA-754).
   - Each gets an analog and a test plan in §5.
7. **Deliverables:**
   - a sport-aware shadow port (`cla762_xsport_gate.py`: kickoff join, fill-to-fill steam, settle event, pair coupling, leg shadow row, Dabble 16 with the NHL team guard);
   - 7 unit tests;
   - extracts and a 163-cell ledger;
   - pre-registered promotion criteria (§8).

   Standing rules hold:
   - Protected Picks are on, with `*PROT` on every YES prop.
   - NCAAB stays off live tickets.
   - At a cap, switch player rather than drop to a tighter rung.
   - Dabble slips are exactly 16 legs or `NOT_BUILDABLE`.

---

## 1. Lineage and what is new

| Earlier work | What it established | What this pass adds |
|---|---|---|
| CLA-667 | Gates G1–G7; steam is a re-quote trigger on the tracker universe; per-sport steam walk-forward | Not repeated |
| CLA-713 | Gate v2 on 10,772 placed ticket-legs. Moved legs −5.8 pp (unique-wave). `*PROT` 0.90–0.955 −4.7 pp. Reuse 6–15 −3.0 pp. Dabble cap 2 per game | Each mechanism split by sport. Unique-leg recount. New steam source (fill-to-fill). Settle test. NFL phase |
| CLA-735 | Strict G7 mirror. Dedupe by leg (copy inflation about 1.9×). Build-time prior copies ≥5 −3.0 pp overall | Prior-copy cells by sport and half |
| CLA-746 | v3 gate keeps 3.3% of placed legs; copy inflation 2× to 3.7× | Confirms inflation drives both CLA-713 headline cells |
| CLA-754 | Book open→close: close calibrated in every move bucket in 5 sports | Kalshi-side counterpart (the settle test), at quote level |
| CLA-583 / CLA-549 | NHL teammate residual correlation 0.13; different players in the same game ≈ independent | Dabble-specific double-miss counts on three data sets, with an NHL team split |

## 2. Data

All inputs are derived JSONL already on disk.

- **`CLA-735_scripts/pl735b.jsonl`:** 10,772 placed ticket-legs (Dec 3–26) with strict G7 codes. I kept the 8,743 rows with valid books (bid ≥ 0.30 and width ≤ 8c). By sport:

  | Sport | Rows | Unique legs |
  |---|---:|---:|
  | NBA | 5,616 | 2,994 |
  | NHL | 1,669 | 709 |
  | NCAAB | 999 | 501 |
  | NFL | 459 | 265 |
  | NCAAF | 0 (7 rows, all without a fill book) | |

- **`data/raw/nfl_games.csv`** (nflverse, weeks 13–16 of 2026) gives the kickoff. The Kalshi token is YY + MON + DD + away + home, with JAX→JAC and LA→LAR. All 265 unique NFL legs matched.
- **`CLA-638_scripts/q_slim.jsonl`:** tracker quotes for NBA, NHL and NCAAB. It is joined to `CLA-667_scripts/legs667.jsonl` outcomes, which cover 24,761 graded tracker legs, all starting on or before Dec 26.
- **`CLA-088_scripts/legs_u.jsonl`:** graded Dabble slip legs. NBA has 523, NHL 451, NFL 109 and NCAAF ("cfb") 6.

**Definitions.** All are exact, and all appear in the port.

- **`p`:** the fill-book mid at placement. It is never raised.
- **Fill-to-fill steam** `f2f = round(100·(p_now − p_prev))`. Here `p_prev` is the mid of the same leg's latest earlier placement, at least 30 minutes older. It is known at submit time, and it is the only steam source for NFL, because the tracker has no NFL quotes.
- **Tracker steam** `sc` is CLA-713's `steam_c`: the fill mid minus the last tight tracker mid at placement − 90 min.
- **Moved** means |steam| ≥ 2c.
- **`prior`:** the number of strictly earlier placements of the same leg. It is known at build time.
- **Settle event.** Use the pregame tight tracker quotes (bid ≥ 0.30, width ≤ 5c).
  - The event is the first consecutive pair whose mid moves 2c or more, with the new mid in [0.80, 0.98].
  - The leg is "settled" at the first later quote within 1c of the quote before it.
  - FLAT controls are legs that never moved, priced at their middle quote.
- **Pair coupling.** Take one leg per (game, player) and count every distinct-player pair in the same game. "Both missed" is compared with Σ(1 − p_i)(1 − p_j). "Same team" means the first three letters of the Kalshi entity match.
- **Statistics:**
  - unique-leg hit rate, mean mid and gap in pp;
  - game-clustered z;
  - Brier where shown;
  - chronological halves h1 (Dec 3–15) and h2 (Dec 16–26).

## 3. Per-sport transfer map (analog, data, expected effect, test)

| Sport | Analog of the CLA-713 mechanisms | Data available now | Expected effect on leg hit probability | Test plan |
|---|---|---|---|---|
| **NBA** | Injury or rest news moves a `*PROT` floor or prop. Same-game player pairs feed Dabble 2 per game. Waves reuse legs | Tracker quotes, placed fills, Dabble slips | Post-move mid calibrated (+0.7). Moved placed legs −3.3 (all) and −0.5 (legal). Reuse 5+ −4.5 (z −1.66). Pairs independent | Executed (§4). Forward: S762-1, -2 and -4 shadow flags on dry runs |
| **NFL** | Inactives at T−90 min, weather and QB news. `*PROT` floors. Waves stacked by stem (CLA-755) | Placed fills (459 rows), nflverse kickoff, Dabble 109 legs. No tracker quotes | `*PROT` < 0.955 −14 to −18 pp (7 games). In-play −8.5. Fill-to-fill: only 25 legs, moved and flat both about −25 (a level problem, not a move problem) | Executed where possible. Forward: log `*PROT` NFL books at T−3h, T−90 and T−30 min |
| **NHL** | Goalie confirmation around 2:30 PM PT. Line-rush changes. Points NO, alt-spread NO, tail NO | Tracker (2,067 legs), placed 1,669 rows, Dabble 451 legs | Post-move mid +2.1 (calibrated). Reuse null (+2.3). Pairs: tracker opposite-team −, not replicated on placed legs | Executed. Forward: S762-4 team guard on Dabble NHL builds after the goalie report |
| **NCAAB** | Lineup and foul news. Game-line clusters. Research only (blocked live) | Tracker 11,529 legs, placed 999 rows | Post-move −0.9 (calibrated). Placed moved −3.2 (70, banned families). Reuse 5+ −6.0 (28) | Executed. Stays research only; no live use |
| **NCAAF** | Bowl opt-outs and coaching changes (large, discrete moves) | 7 placed legs without fill books. `ncaaf_specialist/ladder_log/*.csv.gz` (gzip, unreadable here). Book open/close in CLA-754 | Unknown on Kalshi. CLA-754 found the NCAAF book close calibrated after moves | Run `settle_event()` on the ladder logs in a Python-enabled runner, bowls Dec 13–26 only |
| **MLB** | Lineup posting and starter scratch about 3–4 h before first pitch. K floors (no `*PROT` in MLB, so MLB player YES props are not legal on Kalshi tickets). Tail-total NO with wind and park | Off-season. No 2026 Kalshi quote paths in jq-readable form; line history only in SQLite. `mlb_specialist/backtests/kalshi_edge2_*.json` hold K and outs rung reliability only | Expected like NBA news: the mid absorbs it within one quote. The tail NO cushion must be measured from the current total (CLA-754) | Spring 2027: add MLB series to the tracker, then run the same settle, reuse and pair passes on ≥ 300 moved legs |

## 4. Results

### 4.1 Does a moved price need to "settle"? (tracker, pregame, first move per leg)

| Sport | Cell | Legs | Games | Hit | Gap at move mid | z | Gap at settled mid (n) | Gap at last mid | Continuation (c) | Median delay |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| NBA | FLAT control | 5,276 | 92 | | 0.0 | −0.06 | | | | |
| NBA | MOVE | 1,429 | 92 | 87.1% | +0.7 | 0.70 | −0.1 (1,015) | +0.7 | −0.3 | 64 min |
| NBA | up / down | 840 / 589 | | | −0.4 / +2.2 | −0.27 / 1.73 | −1.4 / +1.7 | | −0.3 / −0.3 | |
| NBA | lead ≤ 90 min | 346 | 64 | 89.9% | +3.6 | 1.88 | (40) | +3.5 | | |
| NBA | h1 / h2 | 821 / 608 | | | −0.1 / +1.8 | | | | | |
| NCAAB | FLAT control | 5,361 | 632 | | −0.2 | −0.36 | | | | |
| NCAAB | MOVE | 1,361 | 508 | 86.2% | −0.9 | −0.83 | −0.4 (1,081) | −1.0 | −0.3 | 65 min |
| NCAAB | h1 / h2 | 925 / 436 | | | −0.2 / −2.5 | / −1.17 | | | | |
| NHL | FLAT control | 1,045 | 99 | | +2.7 | 2.42 | | | | |
| NHL | MOVE | 142 | 68 | 88.7% | +2.1 | 0.73 | +0.9 (113) | +2.5 | −0.5 | 60 min |

**Reading:**
- In all three quoted sports, the mid right after a move is as well calibrated as a flat mid.
- Continuation is −0.3 to −0.5c: a small reversal, smaller than a 1c tick on most books.
- Waiting until the price settles costs about an hour on the tracker clock, and loses 20–29% of moved legs to tip. It does not improve the price at which the leg is judged.
- So the mechanism CLA-713 proposed, a book still finding its level, does not hold on the quote universe. The placed-leg shortfall in §4.2 is a property of which legs the placer picked and how often it repeated them, not of moved prices.

The NHL FLAT control at +2.7 (z 2.42) is the known points-NO lean (CLA-545: NHL points NO mid about 1.8 low). It is not a steam effect, and those legs are player NO ceilings, which are banned live.

### 4.2 Placed legs: steam counted once per leg, by sport

**Tracker steam** (90-min screen):

| Sport | Flat gap (n) | Moved gap (n, games, z) | Moved, legal families | Moved, banned families |
|---|---|---|---|---|
| NBA | +0.5 (1,462) | −3.3 (265, 59, −1.56) | −0.5 (64, 18, −0.08) | −4.2 (201, −1.60) |
| NCAAB | −1.3 (378) | −3.2 (70, 52, −0.57) | — | −3.2 |
| NHL | +2.9 (315) | −6.2 (23, 18, −0.82) | — | −6.2 |

**Fill-to-fill steam** (new; this is the first source that reaches NFL):

| Sport | Re-placed legs | Flat gap (n) | Moved gap (n) | Moved gap scored at the earlier mid | Moved legal | Flat legal |
|---|---:|---|---|---|---|---|
| NBA | 596 | −1.1 (508) | −2.8 (88, z −0.57) | −2.1 | −5.3 (41) | −4.4 (209) |
| NFL | 25 | −25.0 (17) | −24.6 (8) | −25.1 | −36.3 (4) | −38.7 (12) |
| NHL | 156 | +4.3 (151) | +11.2 (5) | +12.8 | +8.5 (1) | −8.0 (4) |
| NCAAB | 78 | +3.5 (74) | +15.6 (4) | +18.3 | — | — |
| **Pooled** | **855** | **−0.1 (750)** | **−3.1 (105, 40 g, z −0.66)** | **−2.4** | **−7.7 (46)** | |

**Reading:**
- On legal families, moved and flat NBA legs run about the same (−5.3 against −4.4). Both are the `*PROT` < 96c deficit (§4.3), not steam.
- In NFL the whole re-placed set is about 25 pp short whether or not it moved. That is a level failure, mostly `*PROT` < 96c, spread over only 2–3 games, so a single game script can dominate it. I did not attribute misses by game.
- Scoring moved legs at the *earlier* fill mid is no better than scoring them at the current mid (−2.4 against −3.1). So re-using an older price would not have helped either.

### 4.3 `*PROT` YES by submit mid (unique legs)

| Sport | < 0.90 | 0.90–0.955 | ≥ 0.955 | Pregame < 0.955 | In-play < 0.955 | Kappa |
|---|---|---|---|---|---|---:|
| NBA | −0.6 (417, 35 g) | −2.2 (179, 36 g, z −0.88) | 32 of 32 hit (16 g) | −1.7 (465) | +4.9 (50) | 1.07 |
| NFL | −15.4 (48, 7 g) | −18.2 (15, 6 g) | 4 of 4 (1 g) | −14.1 (51, 6 g) | −27.5 (11) | 2.21 |

- Every `*PROT` placement is in Dec 21–26, so there is no early/late replication. NHL, NCAAB, NCAAF and MLB have no `*PROT` series.
- **NBA magnitude.** Counted once per leg, NBA's below-floor deficit is about half what CLA-713 printed. It is still negative in both bands, and the floor stands.
- **NFL magnitude.** NFL's deficit is large but rests on 7 games. CLA-748 found −16.9 pp independently, which is the same sign and size.
- **Kappa 2.21** means an NFL `*PROT` leg at 0.90 costs about as much ticket win probability as a leg at 0.79.
- **Effect on live tickets:** keep the 0.955 mid floor for both sports. On NFL, add no `*PROT` leg below it even if the ask is ≥ 96c.

### 4.4 Reuse across tickets (S713-2) and NFL phase

Each leg is scored at its last placement, which carries the largest build-time prior count:

| Sport | prior = 0 | 1–4 | 5+ | 5+, h1 / h2 | 5+, legal |
|---|---|---|---|---|---|
| NBA | +1.2 (1,902, z 1.51) | −0.5 (969) | **−4.5 (123, 18 g, z −1.66)** | −29.8 (10) / −2.3 (113) | −3.7 (63) |
| NHL | +2.8 (409) | −2.0 (220) | +2.3 (80, 15 g) | +2.3 / +1.3 (4) | −10.5 (5) |
| NCAAB | −3.4 (299) | −0.4 (174) | −6.0 (28) | −6.0 / — | — |
| NFL | −2.2 (163) | −2.8 (96) | −22.6 (6, 1 g) | — / −22.6 | −22.6 (6) |

**Reuse.** The reuse effect does not transfer to NHL, which has the opposite sign. In NBA it is concentrated in 10 legs from h1. Treat the cap as an exposure rule in every sport, because one miss voids every ticket that carries the leg (CLA-401). It is not a probability shift.

**NFL phase from the kickoff join** (unique legs):

| Phase | Gap | Legs | Games |
|---|---:|---:|---:|
| Pregame | −1.2 | 208 | 15 |
| In-play | −8.5 | 57 | 4 |
| Pregame, legal | −11.2 | 63 | |

The legal pregame cell is almost all `*PROT` < 96c. NBA in-play ran −1.1 (230 legs). NHL legal families have no tracker tip, so they still need the ESPN or NHL schedule join that CLA-556 and CLA-704 describe.

### 4.5 Same-game coupling for Dabble 2 per game (S713-3)

Pairs are distinct players in the same game, with one leg per player.

**Tracker props** (mid 0.80–0.98):

| Sport | Pairs | Games | Double misses: observed / expected | z |
|---|---:|---:|---|---:|
| NBA | 6,898 | 92 | 20 / 22.7 | −0.51 |
| NHL, all | 8,519 | 99 | 109 / 126.8 | −0.78 |
| NHL, same team | 3,436 | | 62 / 51.0 | 0.70 |
| NHL, same team h1 / h2 | | | 56 / 38.1, 6 / 12.9 | 1.17 / −2.06 |
| NHL, opposite team | 5,083 | | **47 / 75.7** | **−2.16** |
| NHL, opposite team h1 / h2 | | | 42 / 55.9, 5 / 19.8 | −1.14 / −2.76 |

All NHL tracker prop pairs are points NO + points NO.

**Placed props** (`*PROT` YES, standard YES, ceiling NO):

| Sport | Pairs | Games | All: observed / expected (z) | Same team | Opposite team |
|---|---:|---:|---|---|---|
| NBA | 5,283 | 93 | 75 / 88.3 (−0.99) | 36 / 41.3 | 39 / 47.0 |
| NFL | 501 | 12 | 11 / 13.9 (−0.57) | 2 / 4.0 | 9 / 9.9 |
| NHL | 3,676 | 54 | 96 / 78.2 (0.66) | 48 / 33.1 (0.85) | 48 / 45.1 (0.22) |

**Graded Dabble slips.** The expected value uses the date × league miss rate.

| League | Pairs | Slips | Observed / expected | Same team |
|---|---:|---:|---|---|
| NBA | 766 | 50 | 125 / 128.1 | 27 / 26.1 |
| NHL | 437 | 44 | 73 / 70.5 | 13 / 14.4 |
| NFL | 11 | 4 | 1 / 1.8 | |

**Reading:**
- Distinct-player pairs in one game are independent within noise in NBA, NFL and NHL, on all three data sets. The CLA-713 cap of 2 per game with distinct players transfers.
- **NHL opposite-team cell.** The tracker opposite-team deficit is mechanically plausible: one team's goals are the other team's goals against, so the misses on points-NO legs are anti-correlated. It fails to replicate on placed legs, though.
- **Why it matters for a 16-of-16 slip.** A shortfall in double misses lowers P(both hit) = 1 − m_i − m_j + P(both miss). The tracker size, −0.56 pp per pair, would cut a 16-leg all-hit probability by about 5% relative across 8 such pairs.
- That is why the shadow guard S762-4 is an exposure option, not a rule. Mean Dabble hits are unaffected by correlation, so 16-leg *accuracy* does not change; only the all-hit probability and the variance do.

### 4.6 Combo multiplier efficiency by sport (kappa = ln hit ÷ ln mid, unique legs, families with n ≥ 30)

| Sport | Family | n | Kappa | Gap |
|---|---|---:|---:|---:|
| NBA | `*PROT` YES | 627 | 1.07 | −0.9 |
| NBA | Tail-total NO | 59 | 0.63 | +5.4 |
| NBA | Alt-spread NO | 90 | 1.29 | −3.9 |
| NBA | Total-floor YES | 46 | 1.33 | −4.5 |
| NFL | `*PROT` YES | 66 | **2.21** | −15.3 |
| NHL | Alt-spread NO | 35 | 1.53 | −8.8 |
| NCAAB | Tail-total NO (research only) | 65 | 1.77 | −9.3 |
| NBA / NFL / NHL | Prop ceiling NO (banned) | 1,534 / 130 / 620 | 0.86 / 0.91 / 0.90 | +1.3 to +1.6 |

The NBA tail-total NO (0.63) and NHL alt-spread NO (1.53) values agree with CLA-574 and CLA-735. NFL `*PROT` is the worst legal family in any sport. Banned ceiling NO legs run slightly *over* their mid, which is already known (CLA-545 and CLA-735); they stay banned by standing order.

## 5. Sport-specific test plans for the untested pieces

- **NCAAF (bowls, Dec 13–26 only).**
  - In a runner where Python is available, read `research/ncaaf_specialist/ladder_log/ladders_*.csv.gz`.
  - Rebuild per-ticker quote paths and run `settle_event()` with the tight-book rule. Join outcomes from `data/raw/cfb/summary/*[0-9].json`, final scores only.
  - Report the same §4.1 columns.
  - **Pass condition:** the move-mid gap lies within ±3 pp, with |z| < 2 on ≥ 150 moved legs. Otherwise S713-1 gets an NCAAF-specific review.
  - The opt-out channel predicts large single moves. Report the subset with |move| ≥ 5c separately.
- **MLB (spring 2027).**
  - Before Opening Day, add `KXMLB*` game, total and team-total series to the forward tracker.
  - Log lineup-post time from the Stats API schedule (`gameDate`, lineups when posted), and settle-test the 2–4 h window before first pitch.
  - For tail-total NO boosters, measure the cushion from the current total (CLA-754 R-booster), never from the open.
  - No `*PROT` series exists for MLB, so no MLB player YES prop can go on a Kalshi ticket. MLB K and outs legs stay Dabble and research only.
- **NFL forward.**
  - Log the `*PROT` NFL orderbook at T−3h, T−90 and T−30 min for every Sunday slate, so the tracker steam and settle tests can run on NFL.
  - Use the nflverse kickoff for G4 on every leg.
- **NHL forward.** Run Dabble NHL builds after the ~2:30 PM PT goalie report with S762-4 logged. Count opposite-team versus same-team double misses on ≥ 20 slates.

## 6. Spec changes to CLA-713 gate v2 (shadow)

| Item | CLA-713 v2 | CLA-762 change | Evidence |
|---|---|---|---|
| G2 steam / S713-1 | `steam_c ≤ −4`, unsettled → REQUOTE; moved → `S713_1_moved`; hard veto path pre-registered | Keep the REQUOTE as a *safety refetch only* (one orderbook refetch, no wait-for-settle loop). **Close the hard-veto path in all sports.** Add `f2f_c` as a second steam source where no tracker screen exists (NFL, NCAAF, MLB) | §4.1, §4.2 |
| G4 phase | Unknown phase → BLOCK | Per-sport phase source: tracker tip (NBA, NHL, NCAAB), nflverse kickoff (NFL), ESPN cfb `startDate` (NCAAF), Stats API `gameDate` (MLB). Still BLOCK when no source resolves | §4.4 |
| `*PROT` floor | 0.96 on mid | 0.955 on mid in NBA and NFL. Flag `PROT_SERIES_NOT_LISTED_FOR_SPORT` if a `*PROT` family row appears for any other sport | §4.3 |
| S713-2 reuse | > 5 tickets per leg per slate | Same threshold, computed **at build time** (`prior_copies`), all sports, exposure flag only | §4.4 |
| Dabble | `dabble16()`, ≤ 2 per game | Same, plus NCAAB excluded and the optional NHL opposite-team guard (S762-4). Exactly 16 or `NOT_BUILDABLE` | §4.5 |

### 6.1 Pseudocode

```text
for leg in candidate_legs:                       # dry-run shadow only
    lead = phase_source[sport](leg.game)         # tracker / nflverse / cfb / statsapi
    trk  = tracker_mid(leg, placement - 90 min)  # None outside NBA/NHL/NCAAB
    f2f  = own_last_fill_mid(leg, older_than = 30 min) on this slate
    row  = xsport_leg_shadow(XSportLeg(..., p_use = submit_mid, lead_min = lead,
                             steam_trk_c = cents(submit_mid - trk), f2f_c = cents(submit_mid - f2f),
                             prior_copies = count(earlier tickets on this slate holding leg)))
    if "S713_1_MOVED_REQUOTE_ONLY" in row.flags: refetch orderbook once; re-run with the new mid
    if "PROT_BELOW_955_MID" in row.flags: SWAP to a different player whose safer rung is not capped
    write row to the immutable pre-bet snapshot (selection_effect = none)
dabble = dabble16_xsport(ok_rows, max_per_game = 1) or retry with max_per_game = 2
         (NHL: run after the goalie report; log S762-4 both on and off)
assert dabble.n_legs in (0, 16)
```

## 7. Shadow-output schema (`cla762.xsport_leg.v1`)

```json
{"schema":"cla762.xsport_leg.v1","leg":"KXNFLRSHYDSPROT-26DEC25LARSEA-SEAKWALKER9-60:yes",
 "sport":"nfl","family":"PROT_FLOOR_YES","game":"26DEC25LARSEA","entity":"SEAKWALKER9",
 "p_use":0.935,"lead_min":185,"phase_source":"nflverse_schedule",
 "steam_trk_c":null,"f2f_c":-2,"prior_copies":3,
 "flags":["PROT_BELOW_955_MID","S713_1_MOVED_REQUOTE_ONLY"],
 "shadow":{"S762_1_moved_any":true,"S762_2_reuse_over_cap":false,"S762_3_prot_floor_fail":true},
 "selection_effect":"none","promotion_status":"SHADOW_ONLY"}
```

The ticker in this example is illustrative.

Two companion schemas:
- **Pair rows** (`cla762.same_game_pair.v1`): `all`, `same_team` and `opp_team`, each with `{n, games, obs, exp, z}`.
- **Dabble rows** (`cla762.dabble16_xsport.v1`): `status`, `n_legs` (16 or 0), `legs`, `max_per_game`, `expected_hits`, `p_all16_indep`, `promotion_status`.

## 8. Promotion criteria (pre-registered; the holdout stays sealed until Blaine signs off)

1. **S762-1 (moved-leg flag, any sport).** As a refetch it needs only Blaine's approval and zero false BLOCKs on fixtures; it never vetoes. The hard-veto path is **closed**. Reopening it in any sport needs all of the following:
   - ≥ 300 moved legal-family legs, ≥ 60 games and ≥ 8 dates in that sport;
   - a gap at the *post-refetch* mid of ≤ −3 pp with game-clustered |t| ≥ 3.0;
   - a walk-forward Brier gain with date t ≥ 3.0.
2. **S762-2 (reuse).** This is an exposure flag in all sports. As a probability rule it would need ≥ 200 unique legs with prior > 5 in one sport, forward, a gap ≤ −2 pp with t ≥ 3.0, and the same sign in both halves. NBA h2 (−2.3 on 113 legs) does not qualify.
3. **S762-3 (`*PROT` floor 0.955 on the mid).** This is already standing policy. Tightening it to a higher NFL floor needs ≥ 150 NFL `*PROT` legs at 0.955 or above on ≥ 20 games, with a gap ≥ 0.
4. **S762-4 (NHL Dabble opposite-team guard).** It needs ≥ 20 NHL slates. Opposite-team double misses must fall below 0.8× independence with |z| ≥ 3 **on placed or slipped legs**, not on tracker legs alone. Every slip must still be exactly 16 legs.
5. **Ledger** (`CLA-762_scripts/multiple_testing_ledger.jsonl`).
   - There are 163 z-cells, plus about 15 looks without a z (Dabble pair counts and kappa). Bonferroni at α 0.05 needs |z| ≥ 3.63.
   - The largest non-degenerate |z| is 2.76 (NHL opposite-team pairs, h2), followed by 2.42 (NHL FLAT control, the known points-NO lean).
   - The zero-miss cells are not evidence: NBA `*PROT` ≥ 0.955 (z 3.53), NHL settle h2 (20 legs) and f2f h1 (8 legs).
   - **0 survivors, 0 promotions.** Every version tested here is counted in the ledger.

## 9. What I could not verify

- **Execution.** `python3` was refused in this worker. The port and its 7 tests were written against the jq stages but **not executed**. Run `python3 -I -m unittest test_cla762_xsport_gate` from the scripts folder before using it.
- **Fill-to-fill coverage.** It needs a leg to be re-placed at least 30 minutes later, so it covers only 855 of the 4,469 unique valid legs. NFL has 25, which is too few for any NFL steam claim.
- **Tracker cadence.** The tracker samples roughly hourly, so "settled within 1c" on the tracker is slower than a production orderbook refetch. The calibration result does not depend on that, but the delay figures do.
- **Team labels.** The same-team test uses the first three letters of the Kalshi entity. Two-letter team codes (for example `LA`, `NJ`, `SJ`, `TB`) can be mislabelled. The NHL result depends on that split, which is one more reason S762-4 stays shadow-only.
- **Fill books and times.** Placed-leg mids are the fill book. Placement `ts` is the ticket log time, not the exchange fill time. 2,029 placed rows without valid books were excluded.
- **Coverage.** There are no NCAAF Kalshi books with fills and no MLB data in season. Their rows in §3 are plans, not results.
- **Files written.** Nothing outside `CLA-762_scripts/` and this report was written.
