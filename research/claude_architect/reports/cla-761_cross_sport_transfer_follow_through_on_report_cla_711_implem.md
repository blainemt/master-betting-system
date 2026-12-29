# CLA-761: Cross-sport transfer of CLA-711 (implementation prototype, follow-through on CLA-665: live and sharp-market integration, harvest coverage), pass 2

Claude Architect worker 4, December 28, 2026, 09:37 to about 10:05 AM PT. Research only. No bet, RFQ, order, database, production edit, daemon action or commit was made. Every graded row is dated December 26 or earlier: 0 sealed tickers were found in the placed panel (ticker date tokens checked). Pool-build *prices* for December 27–28 games were read only to count how often the gate's checks fire. No result for those games was opened.

Every number comes from inline `jq` on extracts saved by earlier briefs (CLA-711, CLA-754, CLA-558, CLA-704). The programs and outputs are in `CLA-761_scripts/`. `python3` is refused in this runner, so the v2.1 gate ran as `jq` only.

Roles:
- **Devon** split every CLA-711 test by sport, built the six-sport book-move analog and patched the gate (v2.1).
- **Maya** found two gate defects that affect every sport (§3.7). She also ran the per-sport walk-forwards that retire two in-sample cells.
- **Sora** tested the mirror case (the price moves *toward* the leg) and wrote §10.

---

## 0. Bottom line

1. **The one CLA-711 rule that transfers is "re-price to the current price, don't block".** It holds in every sport we can test, in both directions, on Kalshi quotes and on sportsbook lines.
   - **Kalshi tracker, NBA + NCAAB + NHL pooled.** Legs whose mid fell 2c+ missed their first mid by −3.8 pp (SE 1.6, n 542, 184 games), but hit their current mid at −0.6 (1.6). Legs whose mid rose 2c+ beat their first mid by +2.2 (1.3) and hit the current mid at −0.4 (1.2).
   - **Sportsbook favourites at 70%+ (DraftKings open to close; NBA, NCAAB, NCAAF, NFL, NHL).** Games where the line moved 4+ pp against the favourite: −8.6 pp (3.6) against the open, +0.1 (3.6) against the close (n 160). Moves of 4+ pp toward the favourite: +8.7 (3.4) against the open, +2.5 (3.0) against the close (n 154).
   - **MLB (2021–25).** There are only 32 favourites at 70%+ that moved 2+ pp against them. The direction is the same, but the sample is too small to show anything.
   - **Consequence.** `kalshi_steam → REPRICE` (CLA-711 §3.5) is the right rule in all six sports. It needs no sport-specific threshold. The current price is the leg probability. The old price is stale information, not a warning sign.

2. **Nothing else in CLA-711 transfers. All coverage and listing ideas stay at annotate-only in every sport.**
   - Corrected as-of breadth tiers are flat within each tracker sport.
   - Per-sport walk-forwards (expanding window, 8–13 test dates per sport) give a Brier change between −0.00049 and +0.00050 against the last mid. No arm beats the mid on 60% of days in any sport.
   - **W711-1 (a listing burst 2–6 h before tip) is an NBA-only cell.** It is −8.2 pp (SE 3.0, n 100, **9 games**) in NBA. NCAAB has n 6 and NHL n 8. Its NBA walk-forward offset makes Brier *worse* (+0.00031, better on 4 of 12 days). **W711-1 is retired as a probability input** and kept only as a shadow tag.
   - **One new in-sample cell appeared and failed.** NBA points legs in low-breadth games were −3.7 (1.7) against +0.9 (0.9) for the rest (z ≈ −2.4). The tier × market walk-forward rejects it (+0.00010 Brier, 5 of 12 days better).

3. **Maya found two gate defects that cut across sports. They are fixed in v2.1, which ran on the replay and the fixtures.**
   - **D1.** `prot_required` decided "player prop" with the regex `PROP|FLOOR|PLAYER`. That regex matches the game-line class `TOTAL_FLOOR_YES`. So the gate wrongly BLOCKed 255 game-total YES floors as "YES player prop without `*PROT`": NBA 57, NCAAB 179, NFL 6, NHL 13. **74 of them changed action** once fixed (NBA 55, NFL 6, NHL 13; NCAAB stays blocked by the standing exclusion). Those 74 legs hit at their price: NBA −2.7 pp vs ask (SE 8.3), NHL +1.5 (12.1), NFL 6 of 6.
   - **D2.** The same flag made the `entity` key for game-total floors rung-specific, so each line became its own entity. The Dabble picker and the exposure caps could then stack several rungs of one game total. NBA had 57 entities on 32 markets, NCAAB 179 on 97.
   - **The fix** is ticker shape. Every player-prop ticker in our 4,245 placed legs has 4 dash-separated parts (series-game-player-rung). Every game line has 3. The split agrees with the class label on all 4,245 legs, in all four sports present.

4. **Per sport, the v2 gate's blocks still line up with real misses, except in NHL.**

   | Sport | BLOCK vs ask | PASS vs ask | REQUOTE vs ask |
   |---|---|---|---|
   | NBA | **−3.4 (1.3), n 1,236** | +0.7 (0.9), n 1,191 | +2.5 (1.6), n 383 |
   | NCAAB (all BLOCK by standing order) | −2.8 (2.0), n 540 | — | — |
   | NFL | −8.4 (14.1), n 55, 5 games | +0.2 (3.0), n 129 | — |
   | NHL | −1.7 (3.5), n 70 | −0.8 (2.0), n 502 | +2.9 (4.0), n 118 |

   - The `*PROT` YES < 96c block is the largest contributor in both sports that have `*PROT` series: NBA −4.9 (2.2), n 507; NFL −37.3 (7.9), n 22, 2 games.
   - The width > 5c block is −8.5 (3.2) in NBA and −2.4 (3.6) in NHL.
   - This is the same in-sample consistency check as CLA-711, not a forward test.

5. **The logging gap is worst in football.**
   - The steam and news checks were evaluable on **0 legs in every sport**.
   - Quote age was missing on 100% of NFL legs (184 of 184), 50% of NHL, 43% of NBA and 12% of NCAAB.
   - No NFL or NCAAF placed leg has a 60-minute mid or a pre-placement pool mid.
   - Pool builds show the Kalshi-steam REPRICE would fire on about 3–5% of pregame 85c+ legs (NBA 4.8%, NFL 2.9%, NCAAF 1 of 8 legs, NHL 0 of 10). The CLA-711 §5.6 fields (`first_mid`, `screen_ts`, `last_quote_ts`) are what make that check evaluable. They matter most for NFL, where no other source exists.

6. **Deliverable: `cla761.cov_live.v2_1`**, a shadow-only gate.
   - It adds the D1/D2 fix, an `is_player_prop` field, a per-sport `sport_caps` map (which inputs can exist for each sport), and a per-sport transfer and test plan (§4).
   - It ran in `jq` on the 4,245-leg replay: exactly the 74 expected action changes and 255 entity changes, nothing else.
   - It ran on 17 fixtures: the 12 CLA-711 fixtures give unchanged actions, and 5 new cross-sport fixtures cover NBA, NFL, NHL and MLB.
   - **Zero promotions.** 283 new looks; the best informative |z| is 2.7.

---

## 1. What CLA-711 left open, and what this pass adds

| CLA-711 item | This pass |
|---|---|
| §3.5 Kalshi steam REPRICE: pooled, NBA-dominated (n 121) | Split by sport and both directions on the tracker (§3.1), extended to five sports' book lines plus MLB (§3.2) |
| §3.2 W711-1 burst cell: pooled 16 games | Split by sport: NBA only; walk-forward fails (§3.4) |
| §3.1 corrected as-of tier: pooled | By sport and market, with walk-forward (§3.5) |
| §3.6 gate replay: pooled | By sport × action and by sport × failing check (§3.6) |
| §5 gate v2 unit tests: NBA/NHL/NCAAB fixtures only | Cross-sport fixtures found D1/D2. The gate is patched and re-run (§3.7, §6) |
| §8.5 "breadth covers only tracker sports" | Per-sport capability map, steam frequency from pool builds for NFL and NCAAF (§3.3, §4) |

Not repeated: the tie-count bug, S572-1, W665-1 and the in-play cap (CLA-711 §3.1, §3.3, §3.4, §3.6). None of them depends on sport splitting beyond what CLA-711 already reported.

## 2. Data, availability by sport, and method

| Sport | Kalshi quote path (tracker) | Placed legs (Dec 3–26, unique) | Book open/close | `*PROT` series | Testable here |
|---|---|---|---|---|---|
| NBA | Yes: 15,312 legs, 117 games, all player props | 2,810 | DK via ESPN, 147 favourites ≥ 70% (Oct 21–Dec 26) | Yes | Steam (Kalshi + book), burst, tier, gate |
| NCAAB | Yes: 14,615 legs, 735 games, game lines only | 540 (excluded live) | DK, 1,148 favourites ≥ 70% | No | Steam (Kalshi + book), burst, tier, gate |
| NHL | Yes: 2,429 legs, 110 games, player points only | 690 | DK, 18 favourites ≥ 70% | No | Steam (Kalshi; book too small), burst, tier, gate |
| NFL | **None** | 184 (35 games across ticket-legs) | DK, 149 favourites ≥ 70% (2024–26) | Yes | Book steam, gate; Kalshi steam frequency only (pool builds, no outcomes) |
| NCAAF | **None** | 6 (3 games) | DK, 124 favourites ≥ 70% (Oct 29–Nov 28) | No | Book steam; Kalshi frequency on 8 pool legs |
| MLB | **None** (no December games) | 0 | 10,453 games 2021–25 (CLA-558 `oc_mlb`), 296 favourites ≥ 70% | No | Book steam only |

Sources:
- tracker: `CLA-711_scripts/b711.jsonl` (tie-correct breadth)
- placed legs: `CLA-711_scripts/pl711.jsonl` and `replay_out.json`
- book lines: `CLA-754_scripts/gl754.jsonl` and `CLA-558_scripts/oc_mlb.jsonl`
- pool builds: `CLA-704_scripts/poolsnap704.jsonl` (88 builds, Dec 26–28)

Statistics:
- Residual `y − price`, clustered by game, with the SE floored at the binomial value (the CLA-711 helper).
- Brier is against the stated price.
- Tracker screen as in CLA-711: tight first and last quote (≤ 5c), bid ≥ 30c, first mid ≥ 85c, ask ≤ 99c.
- Book screen: the side favoured at the open with p_open ≥ 0.70, de-vigged two-way probability, ties dropped.
- Move bins: ≤ −4, (−4, −2], (−2, +2), [+2, +4), ≥ +4 pp, measured from the first price to the last.

Walk-forward:
- For each test date from Dec 10, an offset per cell is fitted on earlier dates only: Σ(y − m1)/(n + 50).
- It is added to the last mid and clipped to [0.005, 0.995].
- Brier change is measured against the last mid. Runs are per sport.

## 3. Results

### 3.1 Kalshi steam, both directions, by sport (`t1_steam_mirror_by_sport.json`, `t1b_steam_pooled.json`)

Residual in pp (SE), n. "vs m0" = against the first (screening) mid; "vs m1" = against the current mid.

| Sport | Mid move | n (games) | vs m0 | vs m1 | Brier m0 → m1 |
|---|---|---|---|---|---|
| NBA | ≤ −4c | 108 (48) | −5.9 (4.3) | **−0.3 (4.4)** | 0.1435 → 0.1399 |
| NBA | −4 to −2c | 307 (92) | −3.4 (1.8) | −1.0 (1.9) | 0.1137 → 0.1127 |
| NBA | flat | 4,661 (117) | +0.6 (0.4) | +0.5 (0.4) | 0.0779 → 0.0779 |
| NBA | +2 to +4c | 395 (98) | +1.9 (1.6) | −0.5 (1.4) | 0.0830 → 0.0827 |
| NBA | ≥ +4c | 42 (29) | −4.3 (7.2) | −9.0 (7.2) | 0.1409 → 0.1484 |
| NCAAB | ≤ −4c | 15 (12) | −2.2 (9.3) | +2.9 (9.5) | 0.1156 → 0.1190 |
| NCAAB | −4 to −2c | 63 (54) | −6.4 (4.7) | −3.9 (4.7) | 0.1390 → 0.1362 |
| NCAAB | flat | 1,371 (444) | +1.1 (0.8) | +1.0 (0.8) | 0.0476 → 0.0474 |
| NCAAB | +2 to +4c | 95 (74) | +5.2 (3.0) | +2.8 (2.6) | 0.0424 → 0.0406 |
| NCAAB | ≥ +4c | 13 (12) | +5.0 (9.2) | −0.2 (7.3) | 0.0726 → 0.0687 |
| NHL | ≤ −4c | 4 | — | — | — |
| NHL | −4 to −2c | 45 (33) | +1.3 (4.5) | +3.7 (4.9) | 0.0895 → 0.0910 |
| NHL | flat | 595 (105) | −0.1 (1.5) | +0.1 (1.5) | 0.0904 → 0.0909 |
| NHL | ≥ +2c | 20 (14) | — | — | small |

Pooled over the three sports (n 7,734):

| Move | vs m0 | vs m1 | Brier m0 → m1 |
|---|---|---|---|
| against ≥ 2c (n 542, 184 games) | **−3.8 (1.6)** | −0.6 (1.6) | 0.1199 → 0.1185 |
| flat (n 6,627) | +0.6 (0.4) | +0.6 (0.4) | 0.0728 → 0.0727 |
| toward ≥ 2c (n 565, 195 games) | +2.2 (1.3) | −0.4 (1.2) | 0.0791 → 0.0790 |

Reading:
- In NBA and NCAAB the move carries information in both directions, and the current mid has absorbed it. In NHL the sample of moved legs is small (n 69) and nothing is visible.
- Of the 542 against-moved legs, 188 fell below 85c, so a re-check at an 85c floor removes them. The 354 that stayed at 85c+ hit their current mid at −1.0 (1.8).
- The mirror cell NBA ≥ +4c is −9.0 (7.2) vs the current mid on 42 legs (z −1.25). It is the only hint of overshoot, and it is not significant. Sora's question is whether to *cap* re-pricing upward. Answer: no evidence for a cap. Re-price both ways (see §10.1).

### 3.2 Book-line analog in all sports (`t7_book_steam_reprice_six_sport.json`, `t7b_book_steam_mlb_pooled.json`)

DK moneyline favourites at 70%+ at the open, residual in pp (SE):

| Sport | Move ≤ −4 pp: vs open / vs close (n) | Move ≥ +4 pp: vs open / vs close (n) | Brier open → close, all |
|---|---|---|---|
| NBA | −12.5 (10.7) / −2.8 (10.1) (20) | +23.5 (10.6) / +17.8 (9.5) (16) | 0.1773 → 0.1690 |
| NCAAB | −7.2 (5.4) / −0.9 (5.4) (69) | +7.1 (5.0) / +1.9 (4.5) (67) | 0.0972 → 0.0963 |
| NCAAF | −9.0 (9.3) / +0.8 (9.4) (23) | +5.6 (8.4) / −0.7 (7.4) (24) | 0.1446 → 0.1433 |
| NFL | −9.6 (6.8) / +1.8 (6.9) (47) | +7.1 (6.3) / −0.6 (5.5) (46) | 0.1846 → 0.1775 |
| NHL | n 1 | n 1 | 0.1781 → 0.1738 (18 games) |
| MLB | −13.1 (21.6) / −8.4 (21.7) (5); −4 to −2: −13.3 (9.4) / −10.7 (9.4) (27) | n 4 | 0.2010 → 0.2012 (flat cell, n 223) |
| **Pooled, excluding MLB** | **−8.6 (3.6) / +0.1 (3.6) (160)** | **+8.7 (3.4) / +2.5 (3.0) (154)** | |
| Pooled, all six | −8.7 (3.6) / −0.2 (3.6) (165) | +9.2 (3.3) / +3.1 (3.0) (158) | |

Reading:
- The book close absorbs the move in NBA, NCAAB, NCAAF and NFL. This replicates CLA-565, which covered MLB, NCAAB, NCAAF and NHL, and adds NBA and NFL at the 70%+ favourite level.
- MLB favourites at 70%+ are rare (296 in five seasons). The 32 against-moved ones miss even their close by about 10 pp (SE 9), which is noise at that n.
- **For our legs: in every sport, the price that holds the information is the *latest* one.**
  - Re-pricing a Kalshi leg to its current mid is correct.
  - Re-pricing a booster to the current book (CLA-640's `min(mid, book_p_now)` for unabsorbed moves) is the right direction.
  - Blocking on an *absorbed* move discards legs that are fairly priced.
- The "toward" cells beat even the close (pooled +2.5, SE 3.0). That is not significant, and it fits slight under-reaction. It is not usable at this n.

### 3.3 How often the checks would fire, by sport (`t8_pool_steam_frequency.json`, `t9_placed_steam60_by_sport.json`)

These are pregame pool legs (Dec 26–28 builds) that were tight and 85c+ at their first build and appeared in at least two builds an hour or more apart. **Prices only; no outcomes.**

| Sport | Legs (games) | Median span | Mid −2c+ | Mid −4c+ | Mid +2c+ |
|---|---|---|---|---|---|
| NBA | 248 (16) | 8.1 h | 4.8% | 0.4% | 9.3% |
| NFL | 103 (10) | 9.1 h | 2.9% | 0% | 4.9% |
| NCAAF | 8 (2) | 20.4 h | 1 of 8 | 0 | 1 of 8 |
| NHL | 10 (9) | 20.4 h | 0 | 0 | 1 of 10 |

- On the tracker (NBA, NCAAB, NHL; first to last quote), 7.0% of screened legs moved 2c+ against and 7.3% moved 2c+ toward.
- On placed legs, the 60-minute Kalshi move before placement was 2c+ against on only 1.5% (NBA 23, NCAAB 8, NHL 5). Those cells are too small to grade (t9).
- Practical size: the REPRICE rule touches about 1 leg in 20–30 across sports. In NFL it can only be evaluated once the placer logs `first_mid` and `screen_ts`.

### 3.4 Listing burst by sport: W711-1 is NBA-only and fails walk-forward (`t2_burst_by_sport.json`, `t4_wf_by_sport.json`)

Residual vs first mid, first-quote screen:

| Sport | Burst share | none | some | burst | 2–6 h first quote, then burst |
|---|---|---|---|---|---|
| NBA | 18.8% | +0.6 (0.7), n 2,390 | +0.4 (0.6), n 2,136 | −0.8 (1.2), n 1,045 | **−8.2 (3.0), n 100, 9 games** |
| NCAAB | 17.8% | +1.3 (1.0), n 915 | +0.4 (1.5), n 367 | +1.3 (1.6), n 278 | +9.3 (11.8), n 6 |
| NHL | 26.5% | +0.9 (1.7), n 351 | −3.6 (3.4), n 139 | +2.3 (2.6), n 177 | −4.8 (9.4), n 8 |

- NHL has one in-sample cell at −7.4 (3.3), n 73, 15 games: first quote ≤ 2 h before tip, no growth. It points the opposite way to the burst hypothesis and is noise under 283 looks.
- Walk-forward, arm B (offset by burst bin × lead bin), Δ Brier vs last mid: NBA +0.00031 (4 of 12 days better), NCAAB +0.00005 (7 of 13), NHL −0.00049 (5 of 8; 406 legs).
- **Verdict.** W711-1 is 9 NBA games. Its offset hurts out of sample, and the existing quote-age REQUOTE already covers those legs. It is retired as a probability input and kept as an annotation tag (`listing_growth`).

### 3.5 Corrected as-of breadth tiers by sport (`t3_asof_tier_by_sport.json`, `t4_wf_by_sport.json`)

Residual vs last mid, two-quote screen:

| Sport | Tier 1 (LO) | Tier 2 | Tier 3 | LO × moved 2c+ against |
|---|---|---|---|---|
| NBA | 0.0 (0.8), n 1,571 | −0.4 (0.7), n 1,900 | +1.1 (0.6), n 2,042 | +1.5 (3.6), n 102 |
| NCAAB | +0.1 (1.6), n 341 | +1.6 (1.1), n 612 | +0.7 (1.5), n 604 | −12.5 (12.7), n 12 |
| NHL | −2.6 (3.0), n 161 | +2.5 (2.3), n 179 | +1.0 (1.9), n 324 | −7.5 (14.3), n 10 |

By market, LO vs rest:
- NBA points: −3.7 (1.7) vs +0.9 (0.9)
- NBA assists: +1.5 vs −0.8
- NBA rebounds: −0.1 vs +0.1
- NBA threes: +1.9 vs +1.2
- NCAAB moneyline, spread and total: all within ±1.7

Walk-forward:

| Sport | Arm A, steam bin | Arm C, tier | Arm D, tier × market |
|---|---|---|---|
| NBA | +0.00012 (6/12 days better) | +0.00007 (5/12) | +0.00010 (5/12) |
| NCAAB | −0.00001 (8/13) | +0.00021 (5/13) | +0.00032 (4/13) |
| NHL | +0.00050 (0/8) | +0.00026 (3/8) | +0.00026 (3/8) |

The NBA points LO cell does not survive (arm D). Arm A's NCAAB −0.00001 is a tie, not a gain. Breadth stays annotate-only in every sport.

### 3.6 Gate replay by sport (`r761.jsonl`, `t5_replay_by_sport.json`, `t10_nonblocked_by_sport_class.json`)

There are 4,224 of the 4,245 replay legs with outcome, ask and mid; the 21 dropped include all 6 NCAAF legs.

Failing checks by sport, residual vs ask (a leg can fail more than one):

| Check | NBA | NCAAB | NFL | NHL |
|---|---|---|---|---|
| `prot_yes_mid` (`*PROT` YES < 96c) | **−4.9 (2.2), n 507** | n/a | **−37.3 (7.9), n 22, 2 games** | n/a (no `*PROT`) |
| `width` > 5c | **−8.5 (3.2), n 289** | +5.3 (4.3), n 47 | −10.8, n 5 | −2.4 (3.6), n 57 |
| `prot_required` (as v2 coded it) | −2.5 (1.6), n 621 | −4.8 (4.7), n 179 | +14.6 (6.9), n 29 | +1.5 (12.1), n 13 |
| `wide_ask_96` | −1.4 (2.7), n 48 | n 7 | n 1 | −4.1 (5.2), n 13 |
| `bid_floor` | n 24 | n 47 | — | −3.1 (3.6), n 49 |
| `ncaab_excluded` | — | −2.8 (2.0), n 540 | — | — |

Non-blocked legs at 85c+ mid: NBA hit 92.4%, +2.1 vs mid (0.8), n 1,221; NHL 89.5%, +0.1 (1.9), n 352; NFL 90.9%, n 88, 3 games.

By class, among non-blocked legs, vs ask:
- Tail-total NO: NBA +6.2 (3.9), n 78; NHL +5.8 (8.0), n 20; NFL 7 of 7. These are the known CLA-389 / F574-1 direction; nothing new here.
- Player NO ceilings: NBA +1.1 (0.9), n 1,389; NHL +0.1 (2.0), n 571; NFL +1.2 (3.1), n 113.

The `prot_required` rows above mix true player props with the D1 game totals. §3.7 separates them.

### 3.7 Maya: two gate defects that cut across sports (`t6_total_floor_prot_defect.json`, `replay_out_v2_1.json`)

**D1. `prot_required` misfires on game-total floors.**
- **Cause.** `$pp = (cls | test("PROP|FLOOR|PLAYER"))` matches `TOTAL_FLOOR_YES`.
- **Affected tickers.** `KXNBATOTAL`, `KXNBA1HTOTAL`, `KXNCAAMBTOTAL`, `KXNFLTEAMTOTAL` and `KXNHLTOTAL` YES floors were all BLOCKed as "YES player prop without `*PROT`".

| Sport | TOTAL_FLOOR_YES legs | Action changes once fixed | Changed legs vs ask |
|---|---:|---:|---|
| NBA | 57 | 55 → PASS | −2.7 (8.3), hit 83.6% at ask 86.3 |
| NCAAB | 179 | 0 (still `ncaab_excluded`) | — |
| NFL | 6 | 6 → PASS | 6 of 6, ask 84.3 |
| NHL | 13 | 13 → PASS | +1.5 (12.1), ask 83.1 |

The standing order applies to *player props*: YES player props must be `*PROT`. Game-total YES floors were wrongly in its scope, and they hit at their price.

**D2. The entity key is rung-specific for game-total floors.** Because `$pp` was true, `entity = game + ticker part 3`, which is the line (for example `-101` or `-DEN11`). Each rung of one game total became its own entity: NBA 57 entities on 32 markets, NCAAB 179 on 97. The Dabble picker ("one leg per player or game market") and any cap keyed on `entity` could take two rungs of the same total.

**Fix (v2.1).**
- `$pp = (ticker parts > 3) or cls ∈ {PROT_FLOOR_YES, STD_PROP_YES, PROP_CEILING_NO}`.
- Ticker shape alone separates the classes perfectly on our data:

| Class | Ticker parts |
|---|---|
| PROP_CEILING_NO (2,213), PROT_FLOOR_YES (537), STD_PROP_YES (592) | all 4 |
| ALT_SPREAD_NO, MONEYLINE_*, SPREAD_YES, TAIL_TOTAL_NO, TOTAL_FLOOR_YES | all 3 |

**v2.1 replay result.**
- Exactly 74 action changes, all BLOCK → PASS, all TOTAL_FLOOR_YES. Actions: BLOCK 1,839, PASS 1,905, REQUOTE 501.
- 255 entity changes, all TOTAL_FLOOR_YES. Nothing else changed.

**Trade-off Maya flags.** With D2 fixed, a YES total floor and a NO tail on the same total series now share one entity. That blocks bracket pairs (YES total ≥ X with NO total ≥ Y on the same game). CLA-548 found 0 double misses in bracket pairs (lead L548_BR). If that lead is ever promoted, the entity key needs a `side|direction` suffix for brackets. Until then the conservative key stays.

**Not a defect (checked by sport).** In NHL, NCAAF and MLB, *every* YES player prop fails `prot_required`, because those sports have no `*PROT` series (CLA-542). This is the standing order working as intended. It means the only player-prop legs open in those sports are NO ceilings, and those carry the rung rule in §6.4.

### 3.8 Input coverage by sport

| Sport | Legs | `quote_age` NOT_EVALUATED | Steam / book / news evaluable | Audit complete |
|---|---:|---:|---|---:|
| NBA | 2,810 | 1,220 (43%) | 0 | 0 |
| NCAAB | 540 | 63 (12%) | 0 | 0 |
| NFL | 184 | **184 (100%)** | 0 | 0 |
| NHL | 690 | 346 (50%) | 0 | 0 |

## 4. Cross-sport transfer, sport by sport

The idea under test has three parts. (a) Re-price on any price move, never block on an absorbed one. (b) Market breadth and listing growth add nothing beyond the current price. (c) The audit must know which inputs exist.

| Sport | Analog | Data now | Expected effect on leg hit probability | Test plan |
|---|---|---|---|---|
| **NBA** | Kalshi mid moves on `*PROT` floors and props; breadth = props listed per game | Tracker (15k legs), placed (2.8k), DK lines | (a) Re-price both ways; legs stay calibrated to the current mid (−0.3 to −1.0 pp against). (b) Breadth 0. W711-1 retired. The `*PROT` < 96c block keeps −4.9 pp vs ask off tickets | Forward: shadow rows on every pool build; grade REPRICE legs vs current mid after Blaine releases dates; ≥ 300 moved legs, 60 games |
| **NFL** | Same Kalshi mechanism on `*PROT` floors, team totals and spreads; book steam from DK/ESPN | No tracker; placed legs lack every quote-time input; pool builds Dec 26+ only; DK lines 2024–26 | (a) Book close absorbs moves (−9.6 → +1.8 pp). Kalshi steam is expected to behave the same, but it is untested. `*PROT` < 96c −37 pp on 2 games, so that block matters most here. D1 fix re-opens 6 team-total floors | Log `first_mid`, `screen_ts`, `last_quote_ts` from the pool build (§5.6 of CLA-711). Grade from week 17 on once released. Gate frequency is about 3% REPRICE |
| **NHL** | Kalshi points-NO mid moves; tail-total NO boosters; book steam on totals | Tracker (2.4k points legs), placed (690), DK (18 big favourites only) | (a) Too few moved legs (n 69) to see either way. No reason to expect a difference. (b) Breadth 0. D1 fix re-opens 13 total floors. No `*PROT`, so YES props stay blocked | Accumulate moved legs to n ≥ 300 before any NHL-specific statement. Book-total steam test via the ESPN NHL closes (CLA-585) on tail-total lines |
| **NCAAB** | Kalshi game-line moves; book steam | Tracker (14.6k), DK (1.1k favourites) | (a) Holds both ways (Kalshi −6.4 → −3.9; book −7.2 → −0.9). Research only: NCAAB stays excluded from live tickets | Research shadow only. Re-test only if Blaine lifts the exclusion |
| **NCAAF** | Bowl lines: Kalshi mid vs DK daily line | No tracker; 6 placed legs; DK Oct–Nov (124 favourites); pool builds for 3 bowls | (a) Book close absorbs (−9.0 → +0.8). Kalshi part untestable | Use the daily bowl line table (`research/ncaaf_specialist/stale_line_checks.md`) plus pool builds to grade REPRICE after the bowls settle and are released |
| **MLB** | Moneyline/run-line steam; K-prop Kalshi mids in season | Book 2021–25 (CLA-558); no Kalshi MLB quotes; season starts late March | (a) Favourites ≥ 70% are rare. The book flat cell is calibrated (−0.1 pp). The against-moved n is too small. Expect the NBA/NFL pattern | Opening week: log pool-build mids for MLB legs. Grade the REPRICE rule after 20 slates. No `*PROT`, so YES K props stay blocked |

Leg classes the brief prioritises:

| Leg class | Effect of this pass |
|---|---|
| `*PROT` YES star floors (NBA, NFL only) | The < 96c block re-confirmed in both sports. A floor whose mid rises past 96c re-prices into eligibility, and one that falls re-prices out. Both by current mid |
| Right-tail breakouts | None. No YES-ceiling cells at 85c+ exist in any panel |
| Extreme tail-total / spread boosters | Book-move re-pricing transfers in five sports. Boosters get `p = min(mid, current book p)` only for unabsorbed moves (CLA-640). Coverage never vetoes. D1 restores game-total YES floors in NBA, NFL and NHL |
| Dabble 16 | D2 fix: one leg per game-total market. Picker still returns exactly 16 or INSUFFICIENT. On NHL slates, run after the ~2:30 PM PT goalie report |
| Combo multiplier efficiency | Re-price before ranking, so the multiplier is computed on the current mid, not a stale screen price |
| Pre-bet / post-mortem audit | `sport_caps` states per sport which checks *can* be evaluated. NFL audits must show steam as NOT_EVALUATED (no source), not PASS. Post-mortems stratify by sport, then phase, then tier |

Stakes: nothing here changes a stake. Shadow rows cost $0. Live tickets keep Blaine's requested dollar stake via `--stake`.

## 5. Walk-forward and calibration summary

| Arm | NBA Δ Brier | NCAAB | NHL | Promotable? |
|---|---|---|---|---|
| A: steam-bin offset on current mid | +0.00012 | −0.00001 | +0.00050 | No: the mid already holds it |
| B: burst × lead offset | +0.00031 | +0.00005 | −0.00049 (406 legs) | No |
| C: as-of tier offset | +0.00007 | +0.00021 | +0.00026 | No |
| D: tier × market offset | +0.00010 | +0.00032 | +0.00026 | No |
| Brier of last mid (baseline) | 0.08213 (4,675 legs, 12 dates) | 0.05061 (1,257, 13) | 0.07527 (406, 8) | — |

The replacement that *does* help is re-pricing itself: last mid vs first mid on moved legs. Brier falls in NBA against-moves (0.1435 → 0.1399), NCAAB (0.1390 → 0.1362) and the pooled book cells (0.2184 → 0.2071).

## 6. Prototype: `cla761.cov_live.v2_1` (shadow only)

### 6.1 Files (`CLA-761_scripts/`)

| File | Status |
|---|---|
| `cla761_gate_v2_1.jq` | **Ran** (inline body) |
| `fx761_batch.json` → `fx761_out.json` | **Ran.** 17 fixtures (CLA-711's 12 plus L13–L17) |
| `replay_out_v2_1.json` | **Ran** on `CLA-711_scripts/replay_batch.json` (4,245 legs) |
| Python | Not written. CLA-711's unexecuted `cla711_gate.py` needs the same two-line change (§6.2) |

### 6.2 Exact changes from v2

```
# v2 (defect):
($L.cls // "") | test("PROP|FLOOR|PLAYER")                     -> $pp
# v2.1:
(($p|length) > 3) or (($L.cls // "") | test("^(PROT_FLOOR_YES|STD_PROP_YES|PROP_CEILING_NO)"))   -> $pp
# new output fields: is_player_prop, sport_caps {trk, bk, prot}, consumers.prebet_audit.steam_evaluable_by_source
# schema strings: cla761.cov_live.v2_1 / cla761.batch.v2_1
```

Python port, for whoever packages it (unexecuted):

```python
PLAYER_CLASSES = {"PROT_FLOOR_YES", "STD_PROP_YES", "PROP_CEILING_NO"}
SPORT_CAPS = {"nba": dict(trk=True, bk=True, prot=True), "nfl": dict(trk=False, bk=True, prot=True),
              "nhl": dict(trk=True, bk=True, prot=False), "ncaab": dict(trk=True, bk=True, prot=False),
              "ncaaf": dict(trk=False, bk=True, prot=False), "mlb": dict(trk=False, bk=True, prot=False)}

def is_player_prop(ticker: str, cls: str | None) -> bool:
    return len(ticker.split("-")) > 3 or (cls or "") in PLAYER_CLASSES

def entity(ticker: str, cls: str | None) -> str:
    p = ticker.split("-")
    return f"{p[1]}-{p[2]}" if is_player_prop(ticker, cls) else f"{p[1]}-{p[0]}"
```

`sport_caps.trk` means a Kalshi quote-path source exists for steam. Today that is the forward tracker for NBA, NCAAB and NHL. `bk` means a book line source exists. `prot` means `*PROT` series exist, so YES player props can be placed at all.

### 6.3 Fixture results (ran)

| Fixture | Expectation | Result |
|---|---|---|
| L1–L12 (CLA-711) | Same actions as `fx_out.json` | All 12 identical |
| L13: NBA total YES ≥ 215, 94c | PASS, entity `26DEC21DENLAC-KXNBATOTAL`, `is_player_prop` false | Pass |
| L14: NBA total YES ≥ 210 (same game) | PASS, **same entity as L13** | Pass. Dabble takes L14 only |
| L15: NFL team total YES | PASS; `sport_caps.trk` false | Pass |
| L16: NHL YES points, non-`*PROT` | BLOCK `prot_required` | Pass |
| L17: MLB YES strikeouts, non-`*PROT` | BLOCK `prot_required`; `trk` false | Pass |
| Dabble on the 17 fixtures | INSUFFICIENT (5 eligible distinct entities) | Pass |

### 6.4 Builder rules carried with the gate (all sports)

1. **Re-price, then re-screen.** `p_leg` = current mid (or `min(mid, book_p_now)` for unabsorbed book moves of −2 to −4c; BLOCK at ≤ −4c). Then re-check Blaine's probability floor. Never use the screening mid after a move.
2. **Ceiling rungs.** For `PROP_CEILING_NO` (the only player-prop class open in NHL, NCAAF and MLB), if the safer rung for a player is at its exposure cap, switch to a different player. Never drop to a tighter rung on the same player. The key is `entity` = game + player.
3. **One leg per game-total market** (D2), until a bracket rule is promoted.
4. **Dabble** stays at exactly 16 legs or INSUFFICIENT. NCAAB and in-play legs are excluded.

### 6.5 Shadow-output schema additions (per leg row)

| Field | Type | Definition |
|---|---|---|
| `is_player_prop` | bool | Ticker parts > 3 or player class |
| `sport_caps` | `{trk, bk, prot}` | Static per sport, as above |
| `consumers.prebet_audit.steam_evaluable_by_source` | bool | `sport_caps.trk`; if false, a NOT_EVALUATED steam check is structural, not a logging miss |
| (post-settlement) `y`, `resid_vs_mid`, `resid_vs_first_mid` | int, float | Joined after settlement only |

## 7. Promotion criteria

No promotion is proposed. Two kinds of change need Blaine's review.

**Defect fixes D1/D2.** These correct the prototype's own scope bug. They are not a new edge. Before any production gate copies v2's player-prop test:
- Blaine reviews them.
- The placer's pre-bet audit is checked for the same regex.

**REPRICE in all six sports.** Already proposed in CLA-711. The promotion bar per sport:
1. ≥ 300 moved legs and ≥ 60 games on released forward dates.
2. Current-mid residual within ±2 pp, with game-clustered |t| < 2 (calibration holds).
3. The first-mid residual in the predicted direction with t ≥ 3.0.
4. Paper-tested on single contracts, then Blaine says yes.

Today only NBA approaches the sample (415 against-moved legs, but in-sample).

Coverage, breadth and listing growth stay ANNOTATE_ONLY in every sport under CLA-711 §6. The Bonferroni bar is now |z| ≥ 3.9 (cumulative coverage family about 542 looks).

Watch items after this pass:

| Item | Status |
|---|---|
| W711-1 burst 2–6 h | **Retired** as a probability input. NBA-only (9 games); walk-forward worse. Tag kept |
| W711-2 in-play cap overshoot | Unchanged (CLA-711) |
| W761-1 NBA mid rise ≥ 4c overshoot (−9.0, SE 7.2, n 42) | Shadow only. Re-test at n 300 |
| W761-2 book "toward" moves beat the close (+2.5, SE 3.0, n 154) | Shadow only. Possible under-reaction |

## 8. Multiple-testing ledger

| Pass | Looks | Best informative cell | \|z\| |
|---|---:|---|---:|
| T1 steam × sport (vs m0, vs m1) | 30 | NBA −4 to −2c vs m0, −3.4 (1.8) | 1.9 |
| T1b pooled | 6 | against vs m0, −3.8 (1.6) | 2.4 |
| T2 burst × sport × lead | 41 | NBA 2–6 h burst, −8.2 (3.0) | 2.7 |
| T3 tier × sport × market | 34 | NBA points LO vs rest, diff −4.6 | 2.4 |
| T4 walk-forward | 12 | none better | — |
| T5 replay by sport | 46 | NBA width vs ask, −8.5 (3.2) (known rule) | 2.7 |
| T6 D1 defect cells | 7 | — | < 1 |
| T7 / T7b book analog | 80 | pooled toward vs open, +8.7 (3.4) (mechanism, expected) | 2.6 |
| T9 placed steam60 | 27 | — | < 1.5 |
| **Total** | **283** | | Bonferroni bar 3.75: **0 cells pass** |

## 9. Maya's audit of this pass

1. **The "vs first price" residuals are the mechanism, not an edge.** They show that the stale price is wrong, which is why we re-price. The usable claim is only that the *current* price is calibrated, and that claim is a null by construction (t near 0).
2. **Sport is confounded with market type on the tracker.** NBA = player props, NCAAB = game lines, NHL = player points. "Transfers across sports" here also means "transfers across leg classes". The football and MLB evidence is book moneylines, not Kalshi legs.
3. **The book analog uses 70%+ favourites, not 85%+.** Book moneylines at 85%+ are rare outside NCAAB. The direction transfers; the leg-level size does not have to.
4. **MLB fails to confirm** on 32 against-moved games (−10.7 vs close, SE 9.4). It is noise at that n, but it is the one cell where the close did not absorb the move. Re-test on in-season Kalshi data.
5. **Pool-build frequencies (§3.3) read Dec 27–28 prices** (pre-game quotes only, no results). If Blaine reads the holdout lock as covering quotes too, drop §3.3. No conclusion depends on it.
6. **D1 was invisible in CLA-711's fixtures** because none of them was a game-total YES floor. v2.1 adds L13–L15 so that the next port cannot regress.
7. **The replay is still in-sample.** The per-sport BLOCK cells check rules set on overlapping December data.

## 10. Sora: contrarian notes (for `CONTRARIAN_BACKLOG.md`; not written there by this brief)

1. **Re-price upward too, and use it as a supply source.** About 7–9% of 85c+ legs rise 2c+ before tip (tracker 7.3%, NBA pool 9.3%). These legs stay calibrated at the higher mid. Legs that were 82–84c at screening and rise past 85c are a pool the current screen never sees. Test: re-screen sub-floor legs at every pool build; grade the ones that cross the floor against their current mid.
2. **The 2–6 h NBA burst cell may be one bad slate,** not a mechanism: 9 games, possibly one or two dates. If a later forward window shows it again *within* those dates' injury news, it belongs to the news check (HOLD), not to coverage.
3. **Book-toward under-reaction.** Pooled across five sports, favourites the book moved toward by 4+ pp beat even the close by +2.5 (3.0). If Kalshi lags the book (CLA-114: Kalshi trails ESPN by 10–20 min), a *toward* book move that Kalshi has not followed is the positive twin of CLA-640's block. That is a candidate REPRICE-up input for boosters: `p = max(mid, book_p_now − haircut)`. Prior: weak; the mid usually follows (CLA-113).

## 11. Files

All in `research/claude_architect/reports/CLA-761_scripts/`:
- **Results:** `t1_steam_mirror_by_sport.json`, `t1b_steam_pooled.json`, `t2_burst_by_sport.json`, `t3_asof_tier_by_sport.json`, `t4_wf_by_sport.json`, `t5_replay_by_sport.json`, `t6_total_floor_prot_defect.json`, `t7_book_steam_reprice_six_sport.json`, `t7b_book_steam_mlb_pooled.json`, `t8_pool_steam_frequency.json`, `t9_placed_steam60_by_sport.json`, `t10_nonblocked_by_sport_class.json`
- **Joined replay:** `r761.jsonl` (4,245 rows: action, failing checks, outcome, ask, mid)
- **Gate:** `cla761_gate_v2_1.jq`, `fx761_batch.json`, `fx761_out.json`, `replay_out_v2_1.json`
- **Programs:** `README.md`
