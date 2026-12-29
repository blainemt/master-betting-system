# CLA-700: Implementation Prototype — Follow-through on CLA-677 (CLA-644 live and sharp-market integration of "5. Status at 5:23 PM PT"), pass 2

**Author:** Claude Architect, Worker 2 · **Written:** Mon Dec 28 2026, from 07:31 PT · **Status:** research, spec and shadow only.

**Guardrails.** I opened no SQLite database: not `master.db`, `pm.db`, `snapshots.db` or `odds_hist.db`, and no `-wal`/`-shm` file. I placed no order, sent or accepted no RFQ, edited no production code, touched no daemon, and made no commit or push. The **research-only hold of Dec 27, 12:36 PM PT** applies. Nothing here goes into a live Kalshi ticket or a Dabble slip until Blaine has seen it and said yes.

**Holdout.** Every graded leg comes from a game dated Dec 26, 2026 or earlier. The pool replay reads only the Dec 26 prewarm pool files (pre-game quote metadata, no results) and the Dec 26 ESPN NBA scoreboard (only `shortName` and the scheduled `date`). No result for a Dec 27+ game was opened.

**Runner.** `python3` needs approval in this runner. Every number here comes from inline one-line `jq` programs.
- The v3 gate itself ran as a jq stage (`CLA-700_scripts/stage_v3.jq`) over all 22 Dec 26 pools in both ticket modes. Its output is saved as two 4,012-row shadow files.
- The Python port `cla700_phase_shape_gate_v3.py` and its tests `test_cla700_gate_v3.py` are **unexecuted**. They are checked against the jq outputs through `fixtures_expected.jsonl`.
- Program bodies and the values to reproduce are in `CLA-700_scripts/README.md` and `passes_v3.md`.

**Evidence tags.** **[M]** measured in this run · **[R]** taken from a named repo report · **[S]** spec or proposal.

---

## 0. Bottom line

1. **CLA-677's "uniform 3–5 pp in-game level shift" is mostly a quote-shape effect.** I split the same 436 unique in-game legs (42 games, 9 dates) by the book at placement [M]:

   | In-game book | Legs (games) | Hit | Ask | vs ask, pp (z) | vs mid, pp (z) |
   |---|---|---|---|---|---|
   | **Tight two-sided (≤ 4¢)** | 340 (30) | 0.871 | 0.888 | −1.7 (−0.88) | **−0.9 (−0.45)** |
   | Wide (5–7¢) | 53 (14) | 0.811 | 0.897 | −8.5 (−1.83) | −5.7 (−1.22) |
   | One-sided or empty | 43 (22) | 0.814 | 0.906 | −9.2 (−1.70) | — |
   | **All non-tight** | **96 (29)** | **0.813** | **0.901** | **−8.8 (−2.39)** | — |

   - Non-tight books are 22% of in-game legs and carry **59% of the shortfall** against the ask.
   - Tight in-game legs priced at the mid are calibrated within 1 pp, and the 90–96¢ cell hits **0.926 against a 0.921 mid**.
2. **On in-game legs, a floor on the tight mid works and a floor on the ask does not** [M]:

   | 90¢ floor applied to | Legs | Hit | Nominal | pp (z) |
   |---|---|---|---|---|
   | Ask (what the placer does) | 205 | 0.878 | 0.926 | −4.8 (−2.28) |
   | Tight two-sided mid | 121 | 0.926 | 0.921 | +0.4 (0.19) |
   | Legs only the ask floor admits | 84 | 0.810 | ask 0.89+ | **−11.2 (−2.52)** |

   This is the in-game version of the G1′ "floor on min(ask, tight mid)" rule (CLA-685/688/692) [R]. It explains why CLA-677 saw the loss in every leg family: every family carries some non-tight books.
3. **Walk-forward: shape-aware pricing beats CLA-677's `ask − 0.05`.** Same 360 test legs and 27 games as CLA-677 §3.4, parameters fit on strictly earlier dates [M]:

   | Arm | Price | ΔBrier vs ask | t |
   |---|---|---|---|
   | **p5** | Tight → mid, else ask − 0.05 | **+0.00238** | **2.54** |
   | p1 (CLA-677 L1′) | ask − 0.05 | +0.00209 | 1.18 |

   - p5 is the best of six arms, but it is still below t 3.0.
   - Reaching t 3 at this effect needs about **500 in-game legs**, against 2,300 for p1.
4. **Tight in-game legs are not fully clean, so pregame tickets still block in-game legs.**
   - Tight in-game legs ran −0.9 pp against the mid; pregame tight legs ran +1.5 (difference −2.4 pp).
   - The later half of the dates (Dec 18–25, 250 legs) ran **−2.8 pp against the mid** (z −1.14).
   - Keep L0 (block in-game on pregame tickets). The shape rule matters only on tickets Blaine explicitly asks to be live.
5. **The pool clock leak is real on disk, and the v3 trusted clock catches it** [M]. I replayed all 22 Dec 26 pools (19:19–23:53 PT, 4,012 legs):
   - **36 NBA legs from DET@CHI and PHX@DAL were labelled `pregame` up to 2 h 45 min after tip.** ESPN has both tipping at 17:00 PT. Ten of these legs had the Kalshi fallback clock; 26 came from three early pools that had no `start_source` field at all.
   - **181 MEM@LAC legs were labelled `pregame` within 15 minutes of tip.**
   - In every one of the 3,462 Odds API-matched legs, the Kalshi `occurrence_utc` sits **+3 h** (mean 2.83 h) after the Odds API commence time. This confirms CLA-649 on a new day.
   - The Odds API commence time runs **10.0–10.5 min after** ESPN's scheduled NBA tip, so the trusted clock should be **the earlier of the two**.
   - Under v3 at submit time (build + 15 min), 217 pool-`pregame` legs become live and 374 have no trusted clock. All 591 are blocked; v2 would have passed them.
6. **Dec 26 is new evidence. CLA-677 could not use it, because `j650` has no `lead` for any Dec 26 row.** I timed the Dec 26 tickets against the trusted clock [M]:
   - **14 placed Dec 26 tickets carried about 200 in-game ticket-leg rows.**
   - The generic `D26_PROT_250X/500X/1000X` waves (placed 14:16–14:20 PT) carried CHA@ATL and IND@UTA legs up to **110 min after tip**.
   - The `D26EVE_*` waves (16:31–16:50) carried TOR@ORL legs 32–50 min in.
   - The four `D26LATE_*` waves (20:08–20:15) were **100% in-game**: MEM@LAC and three NHL West games.
   - Two untracked tickets at 18:36 and 18:43 carried DET@CHI, PHX@DAL and WAS@MIN legs up to 2 h in.

   On that day's 46 unique in-game legs (7 games), the shortfall **did not appear**: they hit 0.935 against a 0.908 ask (+2.7, z 0.67).
   - The shape ordering held: tight books 0.955 (22 legs) against non-tight 0.917 (24).
   - **Both haircut arms lost to the ask that day:**

     | Price | Brier (46 legs) |
     |---|---|
     | Ask | 0.0639 |
     | p5 | 0.0649 |
     | p1 | 0.0690 |

     p5 lost less than p1. One day of 7 games is noise-level evidence, but it is the first out-of-sample look, and it argues against any live haircut being promoted.
7. **Dollar impact [M→S].** These are per-leg expected-return multipliers (hit ÷ ask, in-game, 80–99¢):

   | In-game leg | Multiplier | Cost on a $5 ticket |
   |---|---|---|
   | Tight book | 0.981 | about **$0.10** per leg |
   | Non-tight book | 0.902 | about **$0.49** per leg |

   - The 42 graded tickets with in-game legs averaged 12.6 tight and 5.7 non-tight in-game legs.
   - That costs about **$2.83 of a $5 ticket's expected return**, and **71%** of it comes from the non-tight legs.
   - Blocking only non-tight in-game books would leave about $1.08 of the loss.
8. **Recommendation [S], 0 promotions.**
   - **L0-LS matters in practice:** on Dec 26 the late-slate waves were entirely in-game.
   - **L0″** trusted clock: min(ESPN scheduled start, Odds API commence with a date-token check). Never trust the Kalshi `occurrence_utc` or a pool leg with no `start_source`. Fail closed.
   - **QS-L:** on a live ticket, an in-game leg needs a tight two-sided book and is priced and floored on its mid.
   - **p5** is the shadow display price.
   - Pregame tickets keep the in-game block.
   - The CLA-677 v2 prototype has 12 more defects (V1–V12, §6). The two that matter most: it would hold **100%** of real pool legs on quote age, and it would never price a live leg. v3 fixes all 12.

---

## 1. What CLA-677 left open, and what pass 2 tests

CLA-677 widened CLA-644's in-game panel from 155 to 436 legs and found a smaller −3.3 pp shortfall. It found the shortfall "uniform" across families, and proposed:
- **L0′:** a submit-time phase recompute on a trusted clock;
- **L1′:** `ask − 0.05` as the live display price;
- a v2 prototype, which was not executed.

Pass 2 asks four new questions and does not re-run CLA-677's cells:

| # | Question | Section |
|---|---|---|
| G1 | Is the in-game shortfall a phase effect or a quote-shape effect (wide, one-sided or empty books at placement)? | §3.1–3.3 |
| G2 | Does a shape-aware live price beat `ask − 0.05` under walk-forward? | §3.4 |
| G3 | Does the pool clock leak appear in real pool files, and would the trusted clock catch it? | §3.5 |
| G4 | Does the v2 prototype work on real pool rows? Build and run a v3 that does | §5, §6 |
| G5 | Did placed Dec 26 tickets (untimed in `j650`) carry in-game legs, and how did those legs do out of sample? | §3.5b |

## 2. Data and definitions

| Source | Rows | Use |
|---|---|---|
| `CLA-650_scripts/j650.jsonl` | 10,953 ticket-leg rows on 277 tickets, games Dec 3–26. Fields: `a` ask, `b` bid, `mid`, `qc` quote class at placement, `lead` minutes from placement to start, `y` result | In-game panel (436 unique legs, the same filter as CLA-677) |
| `data/prewarm_pool/pool_20261226T*.json` | 22 pools, 4,012 legs (NBA 2,001, NFL 1,375, NHL 624, NCAAF 12) | Clock audit and gate replay. Each leg carries `start_utc`, `start_source`, `sharp_commence_utc`, `occurrence_utc`, `phase`, `side_ask`, `side_bid`, `spread`. The document carries `generated_pt` |
| `data/raw/nba_v2/scoreboard/2026-12-26.json` | 8 games | ESPN scheduled tip (trusted clock). Only `shortName` and `date` read |

- **Unique in-game contract.** Earliest placement per `ticker+side`, 0.80 ≤ ask ≤ 0.99, NCAAB excluded, `lead ≤ 0`. This gives 436 legs, the same count as CLA-677.
- **Quote shape** uses j650's `qc`:
  - TIGHT: bid and ask present, width 1–4¢. Every TIGHT row in j650 has a bid of at least 0.76.
  - WIDE: `WIDE_5_7C`.
  - ONE-SIDED: `WIDE_BID_BACKED` (8¢+), `EMPTY_BOOK` and `NO_BID`.

  The v3 gate reproduces this on pool rows as: TIGHT = bid ≥ 0.30 and width ≤ 0.045; WIDE = width in (0.045, 0.075]; ONE-SIDED otherwise.
- **Statistics.** Residual `y − p`. SE clustered by game. Walk-forward fits use strictly earlier dates only.

## 3. Results

### 3.1 The in-game shortfall by quote shape [M]

The in-game table is in §0.1. The pregame legs from the same file are the control:

| Pregame book | Legs (games) | Hit | Ask | vs ask, pp (z) | Mid | vs mid, pp (z) |
|---|---|---|---|---|---|---|
| Tight | 2,414 (136) | 0.896 | 0.890 | +0.6 (0.79) | 0.881 | +1.5 (1.97) |
| Wide (5–7¢) | 304 (44) | 0.829 | 0.887 | −5.8 (−2.48) | 0.859 | −3.0 (−1.29) |
| One-sided or empty | 259 (28) | 0.884 | 0.903 | −1.9 (−0.96) | — | — |

**Where the in-game shortfall comes from.** In leg units against the ask, the in-game shortfall is 436 × −0.033 = −14.4 legs:

| Book | Contribution (legs) |
|---|---|
| Tight | −5.8 |
| Wide | −4.5 |
| One-sided | −4.0 |

Against the tight mid, the tight-book contribution falls to −3.1 legs.

- **Share of non-tight books.** Non-tight books are about the same share of placed legs in both phases: 22% in-game and 19% pregame.
- **One-sided books are where in-game hurts.** In-game they run −9.2 pp, against −1.9 pregame. Wide books are bad in both phases: −8.5 in-game, −5.8 pregame.
- **Non-tight in-game legs, leave one date out (7 dates):** z runs from −1.48 to −2.76. By chronological half, the early half (Dec 8–17, 35 legs) runs −3.6 and the late half (Dec 18–25, 61 legs) runs −11.8 (z −2.41).
- **Non-tight in-game legs by sport:**

  | Sport | Legs (games) | vs ask, pp (z) |
  |---|---|---|
  | NBA | 64 (16) | −10.1 (−2.13) |
  | NHL | 25 (12) | −6.8 (−0.95) |
  | NFL | 7 (1) | −4.0 |

### 3.2 Tight in-game legs against the mid [M]

| Cut | Legs (games) | Hit | Mid | pp (z) |
|---|---|---|---|---|
| Mid 80–85¢ | 81 (19) | 0.815 | 0.826 | −1.1 (−0.27) |
| Mid 85–90¢ | 138 (26) | 0.855 | 0.874 | −1.9 (−0.78) |
| **Mid 90–96¢** | **121 (25)** | **0.926** | **0.921** | **+0.4 (0.19)** |
| NBA | 288 (24) | 0.872 | 0.883 | −1.1 (−0.51) |
| NFL | 33 (3) | 0.848 | 0.870 | −2.2 (−0.96) |
| NHL | 19 (3) | 0.895 | 0.844 | +5.0 (0.61) |
| Width 1¢ | 200 (29) | 0.870 | 0.880 | −1.0 (−0.36) |
| Width 2–4¢ | 140 (25) | 0.871 | 0.879 | −0.7 (−0.26) |
| 0–20 min after tip | 125 (14) | 0.864 | 0.881 | −1.7 (−0.50) |
| 20–60 min | 119 (7) | 0.857 | 0.882 | −2.5 (−0.86) |
| 60+ min | 96 (17) | 0.896 | 0.875 | +2.1 (0.61) |
| Early half, Dec 8–17 | 90 (10) | 0.922 | — | +4.4 (1.91) |
| **Late half, Dec 18–25** | **250 (20)** | **0.852** | — | **−2.8 (−1.14)** |

- **Leave one date out (8 dates):** z −0.77 to −0.11.
- No tight in-game book had a mid of 96¢ or more.
- **Reading.** Inside tight books, the mid is calibrated in every band, sport, width and minutes-since-tip cell, and no cell reaches |z| 1. The late-half −2.8 pp and the −2.4 pp gap to pregame tight legs are the only warning signs. Both are below significance, but both are the wrong sign for promoting in-game legs to pregame tickets.

### 3.3 In-game legs by family × quote shape [M]

| Family | Tight: legs (games), vs mid pp (z) | Non-tight: legs (games), vs ask pp (z) |
|---|---|---|
| Booster NO (tail total, alt spread) | 44 (10), −1.8 (−0.50) | 17 (12), −3.6 (−0.45) |
| Prop NO ceiling | 150 (21), −0.8 (−0.29) | 38 (11), **−10.5 (−1.99)** |
| `*PROT` floor YES under 96¢ | 31 (5), −3.0 (−0.51) | 19 (4), −5.8 (−1.04) |
| Unprotected YES prop | 78 (22), +1.3 (0.42) | 18 (9), **−17.1 (−2.00)** |
| Other (moneyline, total and spread YES) | 37 (9), −3.2 (−0.35) | 4 (4), all hit (z degenerate) |

- In every family, the non-tight cell is worse than the tight cell.
- The `*PROT` under-96¢ class stays negative even in tight books (−3.0). This is consistent with the standing 96¢ rule (CLA-296/452) [R], which stays in v3.
- No in-game `*PROT` leg at 96¢ or more was ever placed (CLA-677) [R].

### 3.4 Walk-forward: live price arms [M]

Test dates are the in-game dates after the first two (Dec 16–25): 360 legs, 27 games, 284 of them tight. The walk-forward haircuts are `h = Σ(base − y)/(n + 20)` over strictly earlier in-game legs, computed separately for tight and non-tight books. Ask Brier: 0.1339.

| Arm | Definition | Mean p | ΔBrier | t | Brier |
|---|---|---|---|---|---|
| p1 | `ask − 0.05` (CLA-677 L1′) | 0.838 | +0.00209 | 1.18 | 0.1319 |
| p2 | Tight → mid, else ask | 0.881 | +0.00038 | 1.16 | 0.1336 |
| p3 | p2 minus the class walk-forward haircut | 0.880 | +0.00115 | 1.33 | 0.1328 |
| p4 | `ask − h` (CLA-677 p3, reproduced) | 0.877 | +0.00065 | 0.97 | 0.1333 |
| **p5** | **Tight → mid, else ask − 0.05** | **0.870** | **+0.00238** | **2.54** | **0.1316** |
| p6 | Tight → mid − walk-forward h_tight, else ask − 0.05 | 0.876 | +0.00201 | 1.94 | 0.1319 |

- p5 wins on both the size and the stability of the gain.
  - **The gain comes from the non-tight legs.** Haircutting non-tight books by 5¢ captures most of the improvement.
  - **Leaving tight legs at the mid avoids p1's 3.8 pp under-pricing of the 85–90¢ cell** (CLA-677 §3.4).
- Adding a walk-forward haircut to the tight legs (p6) makes things slightly worse. That fits §3.2: tight books are already calibrated.
- **Sample need:** (3 / 2.54)² × 360 ≈ **500 in-game legs** for t 3, against about 2,300 for p1.
- **v3 as a gate is stricter than p5 as a price.** It blocks non-tight in-game legs outright rather than haircutting them, so p5's `ask − 0.05` branch is a display and post-mortem value only.

### 3.5 Pool clock audit and gate replay (Dec 26 pools) [M]

**Clock sources across the 22 pools:**

| Source | Legs |
|---|---|
| `odds_api_commence` | 3,462 |
| No `start_source` field (the 19:19, 19:20 and 19:22 pools only) | 505 |
| `kalshi_occurrence_datetime(unreliable)` | 45 |

- **Kalshi clock against Odds API clock:** on all 3,462 matched legs, `occurrence_utc − sharp_commence_utc` rounds to +3 h (mean 2.83 h).
- **ESPN against Odds API (NBA, 3 matched games, 143 legs):** the Odds API commence time is 10.0, 10.3 and 10.5 min after the ESPN scheduled tip.

**NBA pool phase against the ESPN tip at build time:**

| Pool clock | Pool label | ESPN says | Legs | Games | Pools |
|---|---|---|---|---|---|
| Kalshi fallback | pregame | **already started** | 10 | DET@CHI, PHX@DAL | 19:27, 19:45 |
| No source | pregame | **already started** | 26 | DET@CHI, PHX@DAL | 19:19–19:22 |
| Kalshi fallback | pregame | starts within 15 min | 33 | MEM@LAC | 19:27 |
| No source | pregame | starts within 15 min | 107 | MEM@LAC | 19:19–19:22 |
| Odds API | pregame | starts within 15 min | 41 | MEM@LAC | 2 pools |
| Odds API | live | started | 102 | 3 games | 11 pools |

DET@CHI and PHX@DAL tipped at 01:00Z (17:00 PT). At 19:19–19:45 PT both were in their final quarter, yet the pool labelled those legs pregame. The no-source pools carried `start_utc = 04:00Z`, which is the Kalshi time. **Both untrusted clocks were wrong in the direction that admits in-game legs.**

**v3 replay, pregame mode** (`t_submit` = build + 15 min, floor 0.85, all 4,012 legs):

| Outcome | Legs |
|---|---|
| Block | 2,131 |
| Hold | 424 |
| Pass | 1,457 |
| `pool_phase_stale: pregame → live` | **217** (DET@CHI 20, PHX@DAL 16, MEM@LAC 181) |
| `pool_phase_stale: pregame → unknown` (no trusted clock) | **374**, across 34 games |

- **Block reasons** (not exclusive):

  | Reason | Legs |
  |---|---|
  | `prot_yes_under_96c` | 1,305 |
  | `below_floor_on_p_shadow` | 1,016 |
  | `in_game_on_pregame_ticket` | 431 |
  | `start_clock_untrusted` | 374 |
  | `live_non_tight_book` | 112 |

- **Holds:** `requote_non_tight_book` 1,312 and `quote_stale` 431. The `quote_stale` hold fires only on live legs, whose 15-minute-old quote exceeds the 2-minute live cap.
- **Stale legs by pool:** 19:19 43, 19:20 44, 19:22 46, 19:27 42, 19:28 37, 19:45 5, and none after 19:45.
- **Pool book shape** (pregame by the trusted clock): 1,895 tight, 1,171 wide and 141 one-sided. That is 37% wide, because the pool and the placer admit spreads up to 8¢ (CLA-675) [R].
- **Passes by family:** booster NO 1,063, team-total YES 356, moneyline YES 19 and `*PROT` floor YES 19. Most `*PROT` legs are blocked by the 96¢ rule.

**v3 replay, live mode** (`t_submit` = build time, so the quote is fresh):

- **287 in-game legs:** 240 tight, 41 wide and 6 one-sided.
- **195 pass:**

  | Family | Legs | Mean p_shadow |
  |---|---|---|
  | Booster NO | 112 | 0.961 |
  | `*PROT` floor YES | 41 | 0.974 |
  | Moneyline YES | 17 | 0.924 |
  | Team-total YES | 17 | 0.966 |
  | `game_total_no` (unmapped family, fixed in the port) | 8 | 0.947 |

- **Blocks:** `prot_yes_under_96c` 52, `live_non_tight_book` 47 and below floor 29.
- On passing legs the mid sits 0.8¢ under the ask on average.

### 3.5b Dec 26: the first out-of-sample in-game day [M]

**How the legs were timed.** `j650` holds 1,718 Dec 26 ticket-leg rows on 38 tickets, all with `lead = null`, so CLA-677 could not use them. I timed them as `ld = start_trusted − ticket ts`:
- The start comes from the ESPN NBA scoreboard (all 8 games), or else from the earliest trusted start in the v3 shadow rows (`dec26_starts.jsonl`, 9 evening games).
- 1,491 rows were timed. 176 rows have a blank `ts`. The seven early NHL games and CIN@IND are untimed, because no trusted clock is on disk for them.

| Ticket wave (placed, PT) | In-game legs | In-game games | Furthest past start |
|---|---|---|---|
| `D26_PROT_250X/500X/1000X` (14:16–14:20) | 15 / 20 / 21 | CHA@ATL, IND@UTA | 110 min |
| `D26EVE_PROT_MAX/100X/250X/500X/1000X` (16:31–16:50) | 5 / 8 / 11 / 10 / 13 | TOR@ORL | 50 min |
| `untracked_…32KXFZM2M` (18:36), `…ODN7H3D7K` (18:43) | 16 / 6 | DET@CHI, PHX@DAL, WAS@MIN, MIN–UCF | 127 min |
| `D26LATE_PROT_100X/250X/500X/1000X` (20:08–20:15) | 16 / 15 / 21 / 25 (**all legs**) | MEM@LAC, UTA@LA, VAN@CGY, VGK@SJ | 66 min |

- **Generic waves carried in-game legs.** As CLA-677 found for December, waves not labelled live carried them anyway.
- **The late-slate waves were built entirely from games in progress.** This is the L0-LS defect (CLA-677 §3.7) on a placed day.

Unique 80–99¢ contracts, NCAAB excluded:

| Cell | Legs (games) | Hit | Reference | pp (z) |
|---|---|---|---|---|
| In-game, all | 46 (7) | 0.935 | Ask 0.908 | +2.7 (0.67) |
| In-game, tight | 22 (7) | 0.955 | Mid | +8.8 (2.87) |
| In-game, non-tight | 24 (7) | 0.917 | Ask | −2.1 (−0.35) |
| Pregame, tight | 164 (12) | 0.848 | Mid | −3.2 (−1.32) |
| Pregame, non-tight | 76 (8) | 0.934 | Ask | +4.2 (3.44) |

**Brier on the 46 in-game legs:**

| Price | Brier |
|---|---|
| Ask | 0.0639 |
| p5 | 0.0649 |
| p1 | 0.0690 |

**Reading.**
- Dec 26 runs against the December pattern in both phases: pregame tight books missed and non-tight ones over-hit. That looks like a single-slate outcome cluster of 7–12 games, not a structural reversal.
- For this brief, it means:
  - The in-game penalty is not guaranteed on any given night.
  - No live haircut should be promoted; p5 is a shadow display only.
  - The shape *ordering* (tight ≥ non-tight in-game) held again.
- Pooling Dec 26 into the walk-forward test set (406 legs) leaves p5 at about +0.0020 ΔBrier and p1 at about +0.0013. That is arithmetic on the two cells, with no new t-stat.

### 3.6 Ticket-level cost by shape [M→S]

| Leg type (80–99¢, unique legs) | Hit ÷ ask |
|---|---|
| In-game, tight | 0.981 |
| In-game, non-tight | 0.902 |
| Pregame, tight | 1.007 |
| Pregame, wide | 0.935 |

- **Exposure.** 42 of the 192 non-NCAAB tickets with known lead times carried in-game legs. Those 42 tickets held 769 in-game ticket-leg rows (all asks): 528 tight and 241 non-tight, and 33 of the tickets had at least one non-tight in-game leg.
- **Cost on a $5 ticket**, for the average ticket with in-game legs (12.6 tight and 5.7 non-tight in-game legs):

  | Legs | Expected return lost |
  |---|---|
  | One non-tight in-game leg | 5 × (1 − 0.902) ≈ **$0.49** |
  | One tight in-game leg | about **$0.10** |
  | The average ticket, all in-game legs | 5 × (1 − 0.981^12.6 × 0.902^5.7) ≈ **$2.83** |

  This is in line with CLA-677's $2.56, which assumed a single 0.963 multiplier. **71%** of the log loss comes from the non-tight legs. Removing them alone would cut the loss to about $1.08. L0 removes the rest on pregame tickets.
- These multipliers come from the unique 80–99¢ panel and are applied to all ticket-leg rows, so they are an approximation.

## 4. How this combines with Odds API steam, injury news and live state [S]

**Principle (kept from CLA-644/677).** Every live or sharp input is a timestamped hold, block or re-quote trigger. Only the current Kalshi two-sided quote prices a leg. Pass 2 adds two things: the **book shape at submit** as the price gate, and a **two-source trusted clock**.

| Time | Action | Source and staleness |
|---|---|---|
| T_build | Screen only. Record `start_source`; a leg with none, or with the Kalshi fallback, is `untrusted` | Pool `generated_pt` is the only quote stamp (V1) |
| T_submit − 5 min | Re-read the Odds API events list (no credit cost per `research/FREE_ODDS_SOURCES.md:225–243`, not verified live) and the ESPN scoreboard. `start_trusted = min(ESPN scheduled, Odds API commence)`, with the commence date within 36 h of the ticker date token | Neither available → block `start_clock_untrusted` |
| T_submit − 5 min | Re-fetch Kalshi side bid and ask for every candidate leg; classify shape | Pregame quote ≤ 90 min (Q1); live ≤ 2 min (LQ) |
| T_submit − 5 min | ESPN injury label diff (N1); stamped bookmaker `last_update` for any `sharp_p` (X1) | Not in the pool today, so `NOT_EVALUATED`, never PASS (CLA-650) [R] |
| T_submit | Pregame ticket: every leg `mins_to_start ≥ 2`, else block (L0″). Non-tight book → hold and re-quote | — |
| T_submit, live ticket (only on Blaine's explicit request) | In-game leg must be **tight**, else block (QS-L). Price and floor on the **mid**; `p_shadow` = p5 | Kalshi quote ≤ 2 min old |
| Late slate | Count live games and source legs on the recomputed phase only (L0-LS) | — |
| T+1 day | Post-mortem by phase × shape × family × band against `p_shadow` | Join on `ticker:side` |

**Odds API budget.** The clock re-read is an events-list call. The CLA-677 §4.1 arithmetic stands: one in-play ticket polled at 1-minute cadence for 3 hours costs about 10,800 credits, well inside the roughly 165,000 credits a day of the 5M plan [R, unverified].

### 4.1 By leg family

| Family | Rule under v3 |
|---|---|
| **Protected star floors (`*PROT` YES)** | Pregame only on pregame tickets, ask ≥ 96¢ (unchanged). In-game on a live ticket: tight book, mid ≥ floor, ask ≥ 96¢. Live mode passed 41 such legs on Dec 26 (§3.5), with no graded evidence at that price (0 ever placed). |
| **Right-tail breakouts** | Same as floors. If the safer rung is at its exposure cap, **switch players**, never take a tighter rung. |
| **Independent extreme tail-total and spread NO boosters** | Pregame. NHL only after goalie confirmation (about 2:30 PM PT). Trusted clock required, because the pool's `start_utc` can carry the +3 h Kalshi time. In-game tight boosters ran −1.8 pp against the mid (44 legs), so they are not payout-free in-game; block them on pregame tickets. |
| **Dabble 16-leg slips** | At finalisation, recompute every leg's phase on the trusted clock. Replace any leg that is in-game or has an untrusted clock with the highest-`p_shadow` passing pregame leg from a **different player** not already on the slip, so the slip stays at **exactly 16** (`dabble16_replace`, which raises if that is impossible). Rank by the tight mid, not the ask (CLA-664/688) [R]. |
| **Combo multiplier efficiency** | Non-tight in-game legs cost ×0.90 each, and tight pregame legs are close to free (×1.007). Re-quote after each addition. |
| **Pre-bet audit** | `ticket_audit` **fails** a pregame ticket if any leg has `phase != pregame` or an untrusted clock at `t_submit`. The immutable snapshot records `clock_source`, `start_trusted_utc`, `espn_odds_gap_min`, `quote_shape`, `quote_clock` and `kalshi_implied_started`. |
| **Post-mortem** | Report per run: in-game share, the shape mix of placed legs, and counts of `pool_phase_stale`, `start_clock_untrusted` and `kalshi_clock_implies_started`. |

## 5. Rules, features and thresholds (v3) [S]

| ID | Rule | Exact feature | Threshold | Change vs CLA-677 v2 | Evidence |
|---|---|---|---|---|---|
| **L0″** | Trusted clock and phase at submit | `start_trusted = min(espn_start, odds_commence)`. `odds_commence` counts only if `start_source == "odds_api_commence"` and \|commence − token date 20:00Z\| < 36 h. Kalshi or missing source → none | `mins_to_start = (start_trusted − t_submit)/60`. Below 2 → live; none → `unknown`, block | Adds ESPN, takes the minimum, adds the date check (V3/V4), blocks the no-source format | §3.5: 36 legs already started, 181 inside 15 min |
| L0 | Pregame ticket blocks in-game legs | `phase == live` | — | Unchanged | CLA-677; §3.2 late half −2.8 |
| **QS-L** | Live ticket: in-game legs need a tight book | `quote_shape` at `t_submit` | Must be TIGHT: bid ≥ 0.30 and width ≤ 0.045 | New; replaces the haircut | §3.1 non-tight −8.8 (z −2.39) |
| **PRICE** | Shadow price | `p_shadow = (bid + ask)/2` if TIGHT, else `ask − 0.05` | — | Was `ask − 0.05` for every live leg | §3.4 p5, t 2.54 |
| **FLOOR** | Floor on the shadow price | `p_shadow ≥ floor`, where floor is Blaine's request (0.85 in the replay) | — | Was on the ask | §3.3 ask floor −4.8, mid floor +0.4 |
| Q3′ | Pregame non-tight book | WIDE or ONE-SIDED | Hold and re-quote | Unchanged in substance | CLA-675/692 [R] |
| Q1 / LQ | Quote age | `t_submit − quote time`. Quote time falls back to the pool's `generated_pt`, with `quote_clock` recorded | 90 min pregame, 2 min live | Fallback added (V1) | — |
| PROT | `*PROT` YES under 96¢ | `side_ask` | Below 0.96 → block | Unchanged | CLA-296 [R] |
| ML-NO | Moneyline NO | `leg_type`, `side` | Block | New (V5) | Placer parity |
| L0-LS | Late slate | Distinct live games on the recomputed phase | Source only pregame rows | Unchanged | CLA-677 §3.7 |
| N1, X1 | Injury lag and sharp veto | Not in the pool | `NOT_EVALUATED` | Explicit (V8) | CLA-650 [R] |
| Diagnostic | `kalshi_clock_implies_started` | `occurrence_utc − 3 h ≤ t_submit` and phase is pregame or unknown | Flag only | New | §3.5 (+3 h on every one of 3,462 legs) |

**Pseudocode** (matches `stage_v3.jq` and `cla700_phase_shape_gate_v3.py`):

```
t_submit = generated_pt (live mode) or generated_pt + 15 min (pregame mode), unless given with an explicit offset
for leg in pool.legs:
    family = map(leg_type)                       # game_total_no / spread_no / tail_total_no / team_total_no -> booster_no
    shape  = NOQUOTE if ask missing
             ONESIDED if bid missing or bid < 0.30 or width > 0.075
             WIDE if width > 0.045
             else TIGHT
    p      = mid if TIGHT else ask - 0.05
    espn   = espn_starts[sport, game_key]        # side file
    odds   = commence if start_source == odds_api_commence and |commence - token_date| < 36 h
    start  = min(espn, odds) if any else None
    phase  = unknown if start is None else (pregame if start - t_submit >= 2 min else live)
    blocks = ncaab | unknown clock | live on pregame ticket | ask missing | live and not TIGHT
             | PROT YES ask < 0.96 | p < floor | moneyline NO
    holds  = pregame and not TIGHT (requote) | quote age > 90 pregame or > 2 live
    flags  = pool_phase_stale:<pool>-><phase> ; kalshi_clock_implies_started
    gates  = {L0, QS, PRICE, N1: NOT_EVALUATED, X1: NOT_EVALUATED}
    action = block if blocks else hold if holds else pass
ticket_audit(rows): FAIL if ticket_mode == pregame and any(row.phase != pregame)
```

## 6. Desk-check of the CLA-677 v2 prototype [M by reading]

A reviewer fork read `CLA-677_scripts/cla677_phase_live_gate_v2.py` in full and traced its selftest by hand.
- **All six selftest assertions should pass.** The missing-ask path blocks without crashing.
- **On real pool rows, v2 fails:**

| ID | Line | Defect | Consequence | Fix in v3 |
|---|---|---|---|---|
| **V1** | 107 | Reads `quote_ts`, which pool legs never carry | **Every real leg is held** for `quote_age_unknown` (100% hold) | Fall back to the pool's `generated_pt`; record `quote_clock` |
| **V2** | 250 + 173 | `t_submit` defaults to now + 15 min in live mode | Every live leg fails the 2-minute live quote cap, so **L1′ never prices anything** | Live default = quote time; pregame default = build + 15 min |
| V3 | 87–89 | `espn_start_utc` is never written by the pool | The ESPN fallback never fires | `--espn-starts` side file and a scoreboard loader |
| V4 | 87 | Odds API commence from the team-name fallback (pool 1148–1159) has no date check | A repeat matchup can supply a trusted wrong clock | 36 h date-token check |
| V5 | 76–80 | Moneyline NO passes | Looser than the placer | Block |
| V6 | 76–77 | Team-total YES is caught as `game_line_yes` by substring match | Over-blocks | Exact `leg_type` map |
| V7 | 131–138 | Placer rules not mirrored (status, `fetch_ok`, date token, extreme-tail check, PROT `rules_secondary`, which the pool strips) | Passes some legs the placer rejects | Mirror what the pool carries; PROT text is `NOT_EVALUATED` |
| V8 | 177–199 | Injury, sharp-stamp and steam fields do not exist in the pool | N1 and X1 are always `NOT_EVALUATED` (correct but inert) | Copy `injury_status`; plan a side-file join |
| V9 | 250 | A `--t-submit` with no offset is read as UTC | An 8 h shift if a PT time is typed | Reject times with no offset |
| V10 | 251 | `--pool` without `--out` crashes | Crash | `--out` required |
| V11 | 164–166 | The live haircut flag is set on blocked legs | Inflated post-mortem counts | Flag only non-blocked rows |
| V12 | 143–148 | Holds above 5¢ while the placer admits 8¢ | 6–8¢ legs all held (intended) | Separate reason id |

**Code state:** `fast_parlay_placer.py` is still 1,116 lines and `prewarm_pool.py` still 1,290, as read at about 07:35 PT.
- `standing_rule_problems` (placer lines 342–383) still has no phase or start check.
- `count_live_games` (514–525) still reads the pool phase.
- The late-slate switch is at 920–924.
- In the pool, `leg_rank_p` is at 1041–1050, with the live-ask return at 1046–1047.
- The phase recompute (1160–1172) still uses pool build time (`now_pt()`, line 1112).

## 7. Prototype files (`CLA-700_scripts/`)

| File | What | Ran? |
|---|---|---|
| `stage_v3.jq` | The v3 gate stage: ESPN scoreboard plus pool files → one shadow row per leg | **Yes**, both modes over 22 pools |
| `shadow_v3_dec26_pregame.jsonl`, `shadow_v3_dec26_live.jsonl` | 4,012 rows each | Output |
| `passes_v3.md` | Every analysis pass body with its key output values | Yes (jq) |
| `cla700_phase_shape_gate_v3.py` | Stdlib port with the fixes above, plus `late_slate_live_games`, `late_slate_source`, `dabble16_replace` and `ticket_audit`; CLI `--pool --out --mode --floor --lag-min --espn-starts --t-submit --selftest` | **No** (python needs approval) |
| `test_cla700_gate_v3.py` | 33 unittest cases (the port is 494 lines and also has `time_ticket_legs`): every reason id, both modes, DET@CHI and MEM@LAC real cases, ESPN/Odds API min clock, date mismatch, offset error, Dabble 16 replacement, late slate, ticket audit, fixture parity | **No** |
| `fixtures_pool_legs.jsonl`, `fixtures_expected.jsonl` | Real Dec 26 pool rows paired with their jq shadow rows | Built from jq output |
| `README.md`, `multiple_testing_ledger.jsonl` | How to run, golden values, looks | — |

Intended differences between port and jq stage:
- The port maps `game_total_no` to `booster_no`.
- The port raises `kalshi_clock_implies_started` on unknown-phase legs as well as pregame ones.
- The port keys ESPN starts by sport plus the full `game_key`. The jq keyed by team suffix and was restricted to NBA games dated 26DEC26, so no cross-sport collision occurred in the replay.

## 8. Shadow-output schema `cla700.phase_shape_gate.v3` [S]

One JSONL row per pool leg per run. The parlay builder, the Dabble 16-leg builder and the pre-bet audit read the same row.

| Field | Type | Meaning |
|---|---|---|
| `schema` | str | `cla700.phase_shape_gate.v3` |
| `pool_generated_pt` | ISO (PT, with offset) | Pool build time; also the fallback quote clock |
| `t_submit` | ISO UTC | Clock the gate was evaluated on |
| `ticket_mode` | str | `pregame` or `live` |
| `ticker`, `side`, `sport`, `series`, `game_key`, `family` | str | Leg identity. Family is one of `prot_floor_yes`, `booster_no`, `team_total_yes`, `moneyline_yes`, other |
| `phase` | str | `pregame`, `live` or `unknown`, recomputed at `t_submit` |
| `phase_pool` | str | The pool's build-time label |
| `clock_source` | str | `espn+odds_api`, `espn_scoreboard`, `odds_api_commence`, or the untrusted source name / `none` |
| `start_trusted_utc` | ISO UTC or null | min(ESPN, Odds API) |
| `mins_to_start` | float or null | From the trusted clock at `t_submit` |
| `espn_odds_gap_min` | float or null | Odds API commence minus ESPN start (10 min for NBA on Dec 26) |
| `kalshi_implied_started` | bool | `occurrence_utc − 3 h ≤ t_submit` |
| `ask`, `bid`, `width` | float | Kalshi side quote |
| `quote_shape` | str | `TIGHT`, `WIDE`, `ONESIDED`, `NOQUOTE` |
| `quote_age_min`, `quote_clock` | int, str | Age, and `pool_generated` when there is no per-leg stamp (port only) |
| `p_shadow` | float | Mid if TIGHT, else ask − 0.05 |
| `gates` | obj | `L0`, `QS`, `PRICE` ∈ {PASS, HOLD, BLOCK}; `N1`, `X1` = `NOT_EVALUATED` (port only) |
| `blocks`, `holds`, `flags` | list[str] | Reason ids from §5; flags include `pool_phase_stale:<a>-><b>` and `kalshi_clock_implies_started` |
| `injury_status` | str or null | Copied from the pool (port only) |
| `action` | str | `pass`, `hold` or `block` |

**Consumers:**
- **Parlay builder:** keep only `action == pass`; rank by `p_shadow`.
- **Dabble builder:** `dabble16_replace`.
- **Pre-bet audit:** `ticket_audit`, plus a snapshot of every row on the ticket.
- **Post-mortem:** join `ticker:side` → `y`. Report hit, mean `p_shadow` and Brier by phase × shape × family × band.

## 9. Promotion criteria [S]

Nothing goes live without Blaine's sign-off. Every rule is counted in the ledger (about 70 looks in this pass), and the Dec 27+ holdout stays sealed until Blaine releases it.

| Rule | Promote when |
|---|---|
| **L0″ + L0-LS + `ticket_audit`** | A process control, so it needs **Blaine's yes, not a t-stat**. The evidence: 217 stale and 374 untrusted-clock legs in real Dec 26 pools, with both untrusted clocks erring toward admitting in-game legs. On top of that, 14 placed Dec 26 tickets carried in-game legs, including four late-slate waves that were entirely in-game. Forward check after approval: on placed pregame tickets, `pool_phase_stale`, `start_clock_untrusted` and in-game share are all 0, and the ESPN/Odds API gap stays under 15 min. |
| **QS-L + FLOOR on the mid (live tickets)** | Forward ΔBrier of p5 against the ask with t ≥ 3.0 (game-clustered) on about 500 new in-game legs. Tight-book calibration within 2 pp in the 85–90 and 90–96¢ bands. Non-tight in-game legs stay below their ask. The forward legs can come from tracker in-game quotes graded in shadow; nothing needs to be placed. |
| Pregame non-tight hold (Q3′) | Already supported by CLA-675/685/692 [R]. Converge on their G1′ "floor on min(ask, tight mid)" placer rule rather than a separate rule. |
| N1, X1 | Need stamped inputs before they can be evaluated. Never PASS while blind. |
| In-game legs on pregame tickets | **Stay blocked.** Reopen only if tight in-game legs match pregame tight legs (difference ≥ −1 pp) on 500+ forward legs. |

## 10. Limitations

- **Small in-game sample.** 436 legs, 42 games, 9 dates. Non-tight in-game legs number 96 across 29 games, and no single cell clears |z| 3.
- **Quote class is the placement-time book recorded in j650** (CLA-650). Asks on backfilled tickets may be fill-price proxies (CLA-577) [R].
- **The Dec 26 out-of-sample day has 46 in-game legs from 7 games.** It also leaves 7 early games untimed. It is one slate, and its pregame cells moved opposite to December, so treat it as a sanity check, not a test.
- **The pool replay covers one evening** (Dec 26, 19:19–23:53 PT). The pools on disk start at 19:19, so the 14:16 and 16:31 waves cannot be traced to a specific pool. The ESPN side clock covered only NBA; NHL, NFL and next-day legs relied on the Odds API commence time. The 505 no-source legs come from an older pool format, and the current builder writes `start_source`.
- **The Odds API–ESPN 10-minute gap** is measured on only 3 NBA games.
- **Ticket multipliers** come from the unique 80–99¢ panel but are applied to all ticket-leg rows, so the dollar figures are approximate.
- **The Python port and its tests have not been run.** The jq stage has. The packaging review traced the port against the stage by hand and found it matches on all 25 real fixture legs. Fixture parity is checked on action, phase, shape, `p_shadow`, blocks, holds, clock source, family and minutes to start.
- **Known gaps in v3:**
  - It blocks NCAAB but does not yet block sports outside the core six. The Dec 26 pools held none.
  - V7 (the remaining placer-rule mirrors) is still open.
  - In pregame mode, the 431 `quote_stale` holds are all on live legs that are already blocked, so they are double counts, not real holds.
  - MEM@LAC turns live at a 19:34 submit only because the trusted start takes the earlier of the two clocks. On the Odds API commence alone it would still read pregame.
- **Code line numbers** refer to `fast_parlay_placer.py` (1,116 lines) and `prewarm_pool.py` (1,290 lines) at about 07:35 PT on Dec 28.

## 11. Looks ledger

| Pass | What | Looks | Largest \|z\| |
|---|---|---|---|
| Q1 | Phase × quote-shape cells against the ask and the mid | 12 | 2.48 |
| Q2 | Walk-forward live price arms | 6 | 2.54 |
| Q3 | Tight in-game cells by band, sport, width and time since tip; leave one date out | 26 | 0.86 |
| Q4 | Non-tight leave one date out and by sport | 10 | 2.76 |
| Q5 | Floors, difference against pregame, chronological halves | 11 | 2.52 |
| Q6 | Family × shape | 10 | 2.00 (one degenerate 4-leg cell excluded) |
| A1–A4 | Pool clock audit and replay | Descriptive | — |
| D26 | Dec 26 out-of-sample cells and Brier | 8 | 3.44 (pregame non-tight, against the December sign) |

The total is about **83 looks**, so the Bonferroni line is |z| ≈ 3.4. **No betting signal clears it in the expected direction.**
- The best price arm (p5, t 2.54) and the largest December cell (non-tight leave-one-date-out, 2.76) are both below it.
- The one cell at 3.44 is a Dec 26 pregame cell from 8 games whose sign runs against the rest of the evidence. I read it as slate clustering. The recommended changes rest on process logic: block what cannot be timed or priced, and price on the two-sided mid where the book is tight. That logic agrees with the independent CLA-685/688/692 results on pregame legs. Per-pass notes are in `CLA-700_scripts/multiple_testing_ledger.jsonl`.
