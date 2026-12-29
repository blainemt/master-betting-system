# CLA-665: Live and sharp-market integration, harvest coverage

Claude Architect worker 7, December 28, 2026, 06:40–07:05 AM PT. Research only: no bet, RFQ, order, database, production edit, daemon action or commit. Every graded row is dated December 26, 2026 or earlier; nothing from the sealed December 27+ holdout was opened. Every number comes from inline `jq` on extracts saved by earlier briefs; programs, outputs and golden values are in `research/claude_architect/reports/CLA-665_scripts/README.md`. The prototype `cla665_coverage_live_gate.py` has **not been executed** (python script runs are refused in this runner).

Roles: **Devon** built the coverage × live-state panel, the cells and the walk-forward. **Maya** red-teamed it and found that the only interesting cell came from look-ahead in the breadth feature. **Sora** audited what the Reddit harvest itself covers about live betting, steam and news, and wrote the contrarian notes in §9.

---

## 0. Bottom line

1. **Harvest coverage should not gate, boost or re-price any leg, before or during a game.** That holds for steam, quote age, injury news and in-play state alike. This is the sixth brief on the topic. CLA-201, 291, 389, 480 and 572 closed the pre-game forms; this one closes the live and sharp-book forms.
2. **Coverage does not change how well the Kalshi mid absorbs steam.** Tested on 7,734 tight tracker legs at 85c+ (NBA, NCAAB and NHL, Dec 3–26, 691 games). Coverage here is game market breadth (GMB): the number of distinct Kalshi markets listed for the game, split into terciles within sport and date.
   - With breadth counted as of the decision time, low-breadth legs whose mid moved 2c+ against them hit +1.0 pp vs the last mid (SE 3.6, n 123). The rest hit −1.1 pp (SE 1.8, n 408).
   - Flat legs: −0.6 vs +1.1 pp.
3. **The one lead the first pass found was look-ahead, and it is dead.** Using end-of-day breadth, low-breadth "steam against" legs hit −4.3 pp vs the mid (SE 3.3), and both halves of December were negative (−6.2, −2.2).
   - End-of-day breadth counts markets listed *after* the leg's last quote. Recounting only markets that existed at that quote flips the cell to +1.0 pp (§3.6).
   - Any coverage feature has to be computed as of the decision time. The prototype enforces this.
4. **Quote staleness and injury news do not interact with coverage either.**
   - Screening on a first quote 6h+ before tip costs −0.6 pp in low-breadth games and +0.6 pp elsewhere (SE 0.9 and 0.5).
   - NBA no-news down-moves: −6.6 pp (SE 4.8) in low-breadth games vs −2.1 pp (SE 2.9) elsewhere. The difference has z −0.8, and it is the CLA-653 effect again.
   - Fresh same-team Out news (60 min or less): −0.6 vs +3.1 pp.
5. **On placed legs, coverage changes nothing in any phase.** Tested on 3,939 unique legs, Dec 3–26.
   - In-play legs miss their ask by about the same amount in low-breadth and other games: −2.4 pp (SE 2.5) vs −3.0 pp (SE 2.3).
   - Low-breadth NBA games hold 30% of in-play NBA placements (397 of 1,306 ticket-legs) against 3% in high-breadth games. That is a composition fact for the audit, not a probability effect.
6. **Walk-forward adds nothing.** Over 15 test dates (6,338 legs), every coverage-conditioned offset left Brier vs the last mid (0.07544) unchanged or worse:
   - steam only: +0.00010
   - coverage × steam: +0.00013
   - coverage only: +0.00009
   - single low-breadth × against cell: −0.00003, built on the look-ahead feature
7. **The real gap is in the harvest, not the market.** The Reddit harvest has almost nothing on live or steam topics for the thin sports:

   | Sport | Live-betting threads | High-signal | Steam threads | High-signal |
   |---|---:|---:|---:|---:|
   | NHL | 1 | 0 | 6 | 3 |
   | NCAAF | 0 | 0 | 4 | 1 |
   | NCAAB | 2 | 0 | 5 | 2 |

   Coverage should steer what the research harvester reads next, not what we bet (§5.6).
8. **Zero promotions. No live behaviour changes until Blaine says yes.** This brief made 132 looks (Bonferroni bar |z| ≥ 3.55). No informative cell passes; the only cells above the bar are 100%-hit cells of 2–22 legs with near-zero SE.

   The deliverable is the shadow schema `cla665.cov_live.v1` (§5). It logs as-of coverage beside the live/sharp checks that earlier briefs validated, and its coverage probability shift is fixed at 0.

---

## 1. Topic, and what "live and sharp integration" means for it

"Harvest coverage" is the status table at `research/discovery/reddit_alpha/catalog.md:98`. It counts threads, high-signal threads and threads with captured comments per subreddit. It is a harvester status table, not a betting hypothesis. That is the same heading-as-topic trap CLA-201 named. Earlier briefs turned it into testable forms:

| Brief | Form | Verdict |
|---|---|---|
| CLA-201 | Sport coverage tier as a logit offset | Null: Brier +0.00002 vs the mid on 6,131 legs |
| CLA-291 | As-of sport flag (miss share ≥ 5% and coverage-to-miss ratio < 0.25) | Null: placed +0.48 pp (SE 1.36) |
| CLA-389 | Coverage veto as a leg-selection rule | Capacity fail: it deletes the NHL half of the tail-total NO lead |
| CLA-480 | Post-mortem rescue by dropping flagged legs | 16 rescues vs 18.0 random; flag = sport identity |
| CLA-572 | Game-level breadth (GMB) and NCAAB attention tier | Null walk-forward. Two after-the-fact leads (S572-1 NBA rebound NO, S572-2 NCAAB), both below the bar |

The sport-level flag is on for every NHL, NCAAB and NCAAF leg on every December date and off for NBA and NFL (CLA-480). Crossing it with live state just crosses sport with live state, and those are already tested sport by sport in CLA-586–658. So this brief uses the **game-level** form from CLA-572 (GMB tercile, `LO` = bottom tercile within sport × date). It asks the four live and sharp questions in the brief:

- **Q1 Steam.** When the Kalshi mid moves 2c+ between the first and last pre-tip quote, does the last mid under-absorb the move in thinly covered games?
- **Q2 Staleness.** Does screening on an old quote cost more in thin games?
- **Q3 News.** Do unexplained down-moves or fresh Out news behave differently in thin games? (NBA only; ESPN status data.)
- **Q4 In-game state.** Do placed in-play, 60-minute steam and quote-age legs behave differently in thin games?

## 2. Data, timing and method

| Panel | Source extract | Rows | Span | Sports |
|---|---|---:|---|---|
| Tracker legs `c665` | `CLA-645_scripts/e645.jsonl` + `CLA-653_scripts/n653.jsonl` | 32,356 (7,734 in screen) | Dec 3–26, 22 dates | NBA 15,312, NCAAB 14,615, NHL 2,429 |
| Placed legs `pl665` | `CLA-650_scripts/j650.jsonl` | 10,953 ticket-legs, 3,939 unique legs in the test | Dec 3–26, 14 dates | NBA, NCAAB, NHL (NFL, NCAAF and some NBA/NHL have no breadth, `gq 0`) |
| Harvest threads | `reddit_alpha/posts.jsonl` + `CLA-291_scripts/stage_b_thread_tags.jsonl` | 6,187 posts | through the Dec 27 06:33 harvest | all six core sports mapped |

- **Timing.** e645 times are tracker PT clock strings parsed as Z, used consistently on one clock. `lead1` is minutes from the last pre-tip quote to tip. `span` is minutes from the first to the last quote.
- **Leakage controls.**
  - Outcomes are used only as labels.
  - The walk-forward fits on dates strictly before each test date.
  - Breadth is tested both end-of-day (as CLA-572 built it) and **as-of** (only tickers first quoted at or before the leg's last quote). See §3.6 for why that matters.
- **Screen.** Tight on both quotes (width ≤ 5c, bid ≥ 30c) with first-quote mid 85c–99c, the same screen as CLA-645 and CLA-653. This is the 85%+ and 90%+ band the December 27 research priority targets.
- **Statistics.**
  - Residual `y − mid`, clustered by game token.
  - The SE is floored at the binomial value (√(h(1−h)/n)) so that 100%-hit cells do not report SE ≈ 0. P1 lacked the floor; its two such cells are flagged.
  - Brier vs the last mid. The walk-forward offset is the shrunk mean residual (k = 50), on an expanding window from Dec 10, clipped to [0.005, 0.995].
- **Why the mid.** Earlier briefs established that the mid is the calibrated leg probability (CLA-103, 184, 274, 648, 652). The ask is about 1 pp high. Every test asks whether coverage adds anything beyond the mid.

Overall calibration of the screen set (end-of-day tercile):

| Set | n | Games | Dates | Hit | Mid | Ask | Brier (mid) | Brier (ask) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Tracker, LO | 1,874 | 182 | 20 | 90.3 | 90.8 | 91.7 | 0.08610 | 0.08619 |
| Tracker, REST | 5,860 | 509 | 22 | 91.9 | 91.2 | 92.1 | 0.07330 | 0.07329 |
| Tracker, all | 7,734 | 691 | 22 | 91.5 | 91.1 | 92.0 | 0.07640 | 0.07641 |
| Placed unique, LO | 1,034 | 83 | 13 | 86.0 | 86.4 | 87.5 | 0.11161 | 0.11206 |
| Placed unique, REST | 2,905 | 214 | 13 | 86.4 | 86.2 | 87.4 | 0.11360 | 0.11418 |

The low-breadth tracker legs carry a higher Brier because their mix holds more 85–90c legs, not because they are miscalibrated. Calibration by band with as-of breadth (`p9`):

| As-of tier | Band | n | Games | Hit | Mid | Gap (pp) | SE | Brier |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| LO | 85–90 | 820 | 179 | 87.2 | 87.6 | −0.4 | 1.2 | 0.11189 |
| LO | 90–95 | 828 | 179 | 90.8 | 92.2 | −1.4 | 1.1 | 0.08372 |
| LO | 95–99 | 447 | 217 | 96.6 | 96.7 | −0.1 | 0.9 | 0.03232 |
| REST | 85–90 | 1,978 | 297 | 89.2 | 87.6 | +1.6 | 0.8 | 0.09628 |
| REST | 90–95 | 2,189 | 338 | 92.2 | 92.2 | 0.0 | 0.6 | 0.07209 |
| REST | 95–99 | 1,170 | 404 | 97.6 | 96.5 | +1.1 | 0.5 | 0.02339 |

Low-breadth legs sit 0.1–1.4 pp under the mid and the rest sit 0–1.6 pp over it. This is the same small tier gap CLA-572 found. A walk-forward offset could not exploit it (§3.5, arm C, +0.00009).

## 3. Results

### 3.1 Q1: coverage × Kalshi steam (end-of-day tercile, `p1`)

Residual vs the last mid, pp (SE clustered by game):

| Sport | Tier | Against (≤ −2c) | Flat | With (≥ +2c) |
|---|---|---|---|---|
| all | LO | −4.3 (3.3), n 133 | −0.3 (0.8), n 1,622 | +1.5 (2.8), n 119 |
| all | REST | +0.7 (1.9), n 398 | +0.9 (0.4), n 5,060 | −1.5 (1.4), n 402 |
| NBA | LO | −3.8 (3.6), n 106 | 0.0 (0.9), n 1,170 | +0.4 (3.5), n 91 |
| NBA | REST | 0.0 (2.2), n 299 | +0.7 (0.5), n 3,534 | −2.5 (1.6), n 313 |
| NCAAB | LO | −12.7 (11.4), n 16 | 0.0 (1.7), n 295 | +8.2 (n 22, all hit) |
| NCAAB | REST | 0.0 (4.9), n 62 | +1.3 (0.9), n 1,086 | +0.6 (3.3), n 76 |
| NHL | LO | +3.5 (9.4), n 11 | −3.2 (3.2), n 157 | −6.0 (15.2), n 6 |
| NHL | REST | +7.4 (3.9), n 37 | +1.0 (1.7), n 440 | +9.6 (n 13, all hit) |

The difference-in-differences (LO against − REST against) is −5.0 pp with SE 3.8, z −1.3. Mean drift in the against cells is the same in both tiers (−3.1c vs −3.2c), so thin games do not see bigger moves. The two "all hit" cells have SE ≈ 0 under pure clustering. They carry no information (n 22 and 13).

### 3.2 Q2: coverage × quote staleness (`p2`)

| Arm | Tier | ≤ 2 h | 2–6 h | > 6 h |
|---|---|---|---|---|
| Screened on the **first** quote, residual vs first mid | LO | +0.7 (2.0), n 424 | −1.4 (1.9), n 286 | −0.6 (0.9), n 1,174 |
| | REST | +0.9 (0.9), n 1,143 | +0.9 (0.9), n 1,236 | +0.6 (0.5), n 3,535 |

| Arm | Tier | Last quote ≤ 60 min before tip | 60–120 | > 120 |
|---|---|---|---|---|
| Residual vs last mid | LO | −0.3 (1.0), n 1,165 | −1.5 (1.9), n 287 | −0.3 (1.4), n 422 |
| | REST | +0.6 (0.5), n 3,604 | +2.1 (0.8), n 920 | +0.1 (0.8), n 1,336 |

By sport, first-quote screen more than 6 h out: NBA LO −0.1 / REST +0.2; NCAAB −1.0 / +1.3; NHL −3.9 (SE 4.0) / +2.0.

Staleness costs nothing extra in thin games. The re-quote rules already validated (quote older than 90 min; CLA-629, 637, 658) do not need a coverage-dependent threshold.

### 3.3 Q3: coverage × injury news, NBA (`p3`)

| Tier | News between quotes | Against | Flat | With |
|---|---|---|---|---|
| LO | none | −6.6 (4.8), n 71 | +0.4 (1.0), n 968 | +2.5 (3.0), n 74 |
| REST | none | −2.1 (2.9), n 178 | +0.7 (0.6), n 2,950 | −2.1 (2.1), n 220 |
| LO | same team | +3.3 (6.7), n 29 | −1.6 (3.8), n 97 | n 5 |
| REST | same team | +4.3 (3.7), n 83 | +0.7 (1.6), n 299 | −3.9 (4.9), n 47 |
| LO | latest same-team Out ≤ 60 min before last quote | −0.6 (2.7), n 198 | | |
| REST | same | +3.1 (1.6), n 248 | | |

News-explained down-moves hit at or above the mid in both tiers. That matches CLA-653: news is priced, and it is a re-quote trigger, not an edge. The no-news down-move deficit is larger in thin games (−6.6 vs −2.1), but the difference has z −0.8 on 19 games. "none" includes games with no ESPN status coverage, so a missing news feed and an absence of news are mixed. That is a further reason not to act on it.

### 3.4 Q4: placed legs × in-game state and 60-minute steam (`p4`)

Unique placed legs, bid ≥ 30c:

| Cut | Tier | Pregame | In play |
|---|---|---|---|
| vs ask | LO | −1.4 (1.4), n 848 | −2.4 (2.5), n 186 |
| | REST | −0.8 (0.9), n 2,642 | −3.0 (2.3), n 263 |
| vs mid, NBA | LO | +1.4 (1.6), n 543 | −1.4 (2.6), n 184 |
| | REST | +0.2 (1.0), n 1,857 | −1.1 (2.5), n 211 |
| vs mid, NHL | LO | −4.2 (3.8), n 166 | none |
| | REST | +3.2 (2.0), n 440 | −2.6 (6.8), n 39 |
| vs mid, NCAAB | LO | −2.1 (3.4), n 139 | n 2 |
| | REST | −2.7 (2.7), n 345 | −6.2 (11.8), n 13 |
| `*PROT` floor YES vs mid | LO | +5.0 (3.4), n 92 | 0.0 (5.7), n 37 |
| | REST | −3.8 (2.6), n 366 | −13.3 (9.7), n 20 |

- **60-minute steam at placement is nearly absent.** Only 5 LO and 6 REST pregame legs moved 3c+ against in the hour before placement. The live-steam block (CLA-640) therefore rarely fires on our own fills, in any coverage tier.
- **Quote age above 90 min.** LO +3.4 (2.1), n 228. REST +1.4 (1.5), n 583. Both are null, and they have the opposite sign to a staleness penalty.
- **In-play legs** lose 2–3 pp vs the ask in both tiers. That is the known live-leg gap (CLA-641, 644, 655) and it does not depend on coverage.
- **Composition.** NBA low-breadth games hold 397 of 1,306 in-play ticket-legs (30%). The shares are 265 of 2,441 in the middle tier and 96 of 2,898 in the high tier. Most NBA live placements landed in games with fewer listed markets. The audit should log this, because a coverage-stratified post-mortem would otherwise mistake the live-leg gap for a coverage effect.

### 3.5 Walk-forward (`p5`)

15 test dates (Dec 10–26), 6,338 screened legs, Brier vs the last mid 0.07544.

| Arm | Offset key | Brier | Δ vs mid | Days better / worse |
|---|---|---:|---:|---|
| A | sport × steam | 0.07554 | +0.00010 | 8 / 7 |
| B | sport × tier × steam | 0.07557 | +0.00013 | 6 / 9 |
| C | sport × tier | 0.07553 | +0.00009 | 9 / 6 |
| D | LO × against vs rest (single cell) | 0.07541 | −0.00003 | 10 / 5 |
| E | B with k = 200 | 0.07550 | +0.00006 | 6 / 9 |

Adding coverage to the steam offset makes Brier worse (B vs A). D is a 0.04% Brier gain built on a cell that §3.6 shows to be look-ahead.

### 3.6 Maya: the look-ahead in end-of-day breadth (`p8`)

CLA-572's GMB counts every ticker the tracker ever logged for the game before tip. A leg quoted at 9 AM can therefore be ranked "high breadth" because of markets listed at 3 PM. Those late listings are information that arrives after the decision.

Recount: `gma` = tickers first quoted at or before the leg's last quote. The as-of tercile agrees with the end-of-day tercile on 25,276 of 32,356 legs (78.1%).

| As-of tier | Against | Flat | With |
|---|---|---|---|
| LO | **+1.0 (3.6), n 123** | −0.6 (0.7), n 1,939 | −1.7 (3.3), n 102 |
| REST | −1.1 (1.8), n 408 | +1.1 (0.4), n 4,743 | −0.6 (1.4), n 419 |

The −4.3 pp cell disappears. The original cell was also concentrated in NBA player NO ceilings (points −11.6 on 24 legs, threes −4.0, assists −5.6; `p6`). That class stays off live tickets anyway ("no player NO ceiling traps").

**Rule for any future coverage feature:** compute it as of the decision timestamp, from data first seen before that timestamp. The prototype does this (`gmb_asof`, a bisect over first-seen times).

### 3.7 Sora: what the harvest covers about live, steam and news (`p7`)

Keyword pass over 6,187 harvested threads, mapped to core sports through the CLA-291 tags. "High-signal" means alpha score ≥ 12. "With comments" means at least one top comment was captured.

| Sport | Live threads (hi / with comments) | Steam threads (hi / cm) | News threads (hi / cm) | Latest live thread |
|---|---|---|---|---|
| NBA | 18 (9 / 0) | 14 (6 / 1) | 78 (30 / 6) | Dec 20 |
| MLB | 16 (7 / 2) | 8 (7 / 2) | 32 (20 / 5) | Dec 22 |
| NFL | 11 (3 / 0) | 10 (6 / 2) | 34 (12 / 1) | Dec 26 |
| NHL | 1 (0 / 0) | 6 (3 / 1) | 14 (5 / 1) | Dec 21 |
| NCAAB | 2 (0 / 0) | 5 (2 / 1) | 4 (4 / 1) | Mar 30 |
| NCAAF | 0 | 4 (1 / 0) | 3 (1 / 0) | none |
| not sport-mapped | 35 (8 / 1) | 42 (25 / 7) | 60 (14 / 2) | Dec 25 |

The "stale/latency" regex over-matches ("seconds", "lag"), so it is listed only in `p7`, not here.

In-play is the leg state with the largest measured gap (in-play placements −4.1 to −10 pp vs ask; CLA-641, 655). Yet the harvest holds no high-signal live-betting thread at all for NHL, NCAAB or NCAAF. This is real under-coverage. It is a harvest problem with a harvest fix (§5.6). It is not a reason to shade any leg.

## 4. Impact on each leg class we care about

| Leg class | What coverage × live/sharp changes | Evidence |
|---|---|---|
| `*PROT` YES star floors | Nothing. Keep the 96c+ protected-mid rule and the in-play cap. The LO pregame +5.0 vs REST −3.8 split (z ≈ 2.0 for the difference, 7 vs 22 games) is reported as a watch item only | §3.4 |
| Right-tail breakouts (YES ceilings / ladders) | Nothing. The tracker screen at 85c+ holds few right-tail YES legs; no coverage cell exists for them | CLA-082/083 nulls stand |
| Independent extreme tail-total / spread boosters | Nothing. Coverage would cut the NHL NO Over tail lead (CLA-389) without a gain. NCAAB is excluded live | §3.1 NHL and NCAAB cells, n ≤ 37 |
| Dabble 16-leg slips | Nothing. Thin-game legs hit within 0.1–1.4 pp of the mid, which is not enough to reorder a 16-leg slip. Keep ranking by mid | §2 band table |
| Combo multiplier efficiency | Nothing directly. Low-breadth NBA games carry 30% of in-play NBA ticket-legs, and in-play legs carry the RFQ markup (CLA-641). The lever is the existing phase gate, not coverage | §3.4 composition |
| Pre-bet audit | Log as-of coverage beside each live/sharp check, at zero shift. Report NOT_EVALUATED rather than PASS when steam or news inputs are missing (CLA-650) | §5 |
| Post-mortem | Stratify misses by coverage *within* phase; never pool in-play and pregame, because the composition confound in §3.4 would show a fake coverage effect | §3.4 |

Stakes: nothing here changes a stake. The annotation costs $0 per ticket. The standing defaults (Blaine's requested stake per ticket; the placer default is $5 unless `--stake` is passed) are unaffected.

## 5. Specification: `cla665.cov_live.v1` (shadow only)

### 5.1 Feature definitions

| Feature | Definition | Source | Timing |
|---|---|---|---|
| `gmb_asof` | Distinct Kalshi market tickers for the game token whose first logged quote ≤ decision time `t` | Tracker / prewarm pool quote log | At `t`, never end-of-day |
| `gq_asof` | Tercile of `gmb_asof` among candidate legs of the same sport and slate date at `t`. 1 = LO | Derived | At `t` |
| `sport_flag` | CLA-291 as-of sport flag with hysteresis (on while ratio < 0.35 and miss share ≥ 4%) | Harvest + ledger | Daily, before the slate |
| `harvest_live_hi` | High-signal live-betting threads for the sport (the §3.7 regex) | `posts.jsonl` | Daily |
| `lead_min` | (tip − t) / 60, tip from the ESPN/Kalshi schedule. Not the pool `start_utc`, which runs 3 h late (CLA-303, 649) | Schedule | Recomputed at submit |
| `in_play` | `lead_min ≤ 0` | Derived | Recomputed at submit (CLA-651) |
| `steam_k` | Current mid − first screened mid, on the leg's side | Kalshi orderbook GETs | At `t` |
| `steam60` | Current mid − mid 60 min earlier | Quote log | At `t` |
| `quote_age_min` | t − time of the last orderbook snapshot used | Quote log | At `t` |
| `book_move60` | Devigged consensus p now − 60 min ago (power devig, CLA-188) | Odds API, polled every 5 minutes | Only if `book_age_min ≤ 30` |
| `book_age_min` | t − bookmaker `last_update`. Where that equals the poll stamp (CLA-646), use poll age and require two polls ≥ 55 min apart | Odds API | At `t` |
| `news_age_min` | t − latest same-team ESPN Out event for a player averaging 20+ minutes | ESPN injuries | At `t` |
| `live_p` | In-play model probability when available; else capped at 0.85 (CLA-644) | Live state | At `t` |

### 5.2 Timeline per leg

1. **T−24h to T−6h.** Daily: compute `sport_flag` and `harvest_live_hi`. These are annotations.
2. **Screen (any time pregame).** Tight width ≤ 5c, bid ≥ 30c, mid as the leg probability. NCAAB is excluded from live tickets. `*PROT` YES requires a protected mid of 96c+.
3. **Every 5 min (Odds API) and every Kalshi re-quote.** Update `steam_k`, `steam60`, `book_move60` and `news_age_min`. Recompute `gmb_asof` and `gq_asof`.
4. **Submit (T−x, or in play).** Recompute `lead_min` and `in_play`. Run the checks in §5.3. Write one shadow row per leg.
5. **After settlement.** Join the outcome. The post-mortem stratifies by `gq_asof` × phase.

### 5.3 Checks and actions (coverage is never one of them)

| Check | Rule | Action | Source of the threshold |
|---|---|---|---|
| width | ask − bid ≤ 0.05 | FAIL → BLOCK | CLA-125, 652 |
| bid_floor | bid ≥ 0.30 | FAIL → BLOCK | CLA-637 |
| prot_yes | `*PROT` YES needs protected mid ≥ 0.96 | FAIL → BLOCK | CLA-276, 296 |
| quote_age | ≤ 90 min | else REQUOTE | CLA-629, 658 |
| kalshi_steam | `steam_k` > −0.04 | else BLOCK | CLA-640 |
| book_steam | book down ≥ 3 pp in 60 min while the Kalshi mid moved < 1.5c | REQUOTE | CLA-658 |
| news | same-team Out ≤ 20 min old | HOLD, then re-quote | CLA-653, 114 |
| in_play | `live_p` present, else p capped at 0.85 | LIVE_P_CAPPED | CLA-644, 641 |
| coverage | log `gmb_asof`, `gq_asof`, `sport_flag`, `harvest_live_hi` | ANNOTATE_ONLY, `p_shift_cov = 0` | this brief and CLA-201/291/389/480/572 |

Any missing input yields `NOT_EVALUATED` for that check, never `PASS`. The action is the worst of the checks, in the order BLOCK > HOLD > REQUOTE > PASS.

### 5.4 Pseudocode

```
for leg in candidates(t):
    gmb = count(first_seen[leg.game] <= t)          # as-of only
    gq  = tercile(gmb, [gmb of same-sport candidates at t])
    p   = leg.mid
    if in_play(t): p = min(p, leg.live_p or 0.85)
    checks = {width, bid_floor, prot_yes, quote_age, kalshi_steam, book_steam, news, in_play}
    checks["coverage"] = "ANNOTATE_ONLY"; p_shift_cov = 0
    action = worst(checks)
    write_shadow(leg, t, gmb, gq, sport_flag, harvest_live_hi, live_state, checks, action, p)
```

The full stdlib version is in `CLA-665_scripts/cla665_coverage_live_gate.py`. It is unexecuted. Its `__main__` fixture asserts that `gmb_asof` ignores a ticker listed after `t`, that a 5c steam-against leg is BLOCKed and that a 100-minute-old quote gets REQUOTE.

### 5.5 Shadow-output schema (`cla665.cov_live.v1`, one JSON line per leg per decision)

| Field | Type | Note |
|---|---|---|
| `schema` | str | `cla665.cov_live.v1` |
| `decided_at` | int | epoch s, true UTC |
| `ticker`, `side`, `sport`, `cls`, `game_token` | str | `sport` must be one of the six core sports |
| `gmb_asof`, `gq_asof` | int | as-of breadth and tercile (0 = no breadth data) |
| `sport_flag` | bool | CLA-291 with hysteresis |
| `harvest_live_threads_hi` | int | §3.7 count |
| `lead_min`, `in_play` | float, bool | recomputed at decision |
| `mid`, `width` | float | |
| `steam_k`, `steam_k_bin`, `steam60` | float/null, str, float/null | bin against / flat / with / NOT_EVALUATED |
| `quote_age_min`, `book_move60`, `book_age_min`, `news_age_min` | float/null | |
| `p_leg` | float | mid, or the capped live p |
| `p_shift_cov` | float | always 0.0 (asserted) |
| `checks` | object | per-check PASS / FAIL / BLOCK / HOLD / REQUOTE / NOT_EVALUATED / ANNOTATE_ONLY |
| `action`, `reasons` | str, list | |
| (post-settlement) `y` | int | joined later, never at decision |

### 5.6 Harvest-side action (research operations, not betting)

These are proposals for the harvester owner to review. This brief has not edited `harvest_reddit_alpha.py`.

1. **Rotate the pull order.** The harvester walks `SUBREDDITS` in insertion order with baseball first, so short passes are 100% MLB (CLA-291). Start each pass at the sport with the lowest `harvest_live_hi`.
2. **Add targeted queries for live betting and steam in the thin sports.** For example, NHL "live betting", "in-game", "empty net", "pulled goalie"; NCAAB "halftime", "live line"; NCAAF "live betting", "line movement". Also add r/hockeygoalies, r/CFBAnalysis and r/collegehockey, which are currently tagged `other` (CLA-201).
3. **Stop rule.** Stop once every core sport in season has at least 5 high-signal live threads with comments, or after 2 passes that add none. NCAAF and NHL currently have 0.

## 6. Promotion criteria

Nothing is proposed for promotion. If a future brief wants coverage to shift a probability or veto a leg in any live/sharp state, it must meet all of these:

1. The feature is computed as of the decision time (no end-of-day breadth).
2. The forward test runs on dates after Dec 26 that are not part of the sealed holdout or of Backtest 05, opened only once Blaine releases them. It needs at least 20 slate dates, at least 300 legs in the cell and at least 60 games.
3. Forward game-clustered t ≥ 3.0 on the leg residual vs the current mid, in the pre-registered direction.
4. A walk-forward Brier gain vs the mid on at least 60% of test dates, and still a gain after the steam-only arm (A) is included (coverage must add beyond steam).
5. It passes Holm correction across this brief's 132 looks plus every earlier harvest-coverage look (CLA-201, 291, 389, 480, 572).
6. Paper-test on single contracts first. Then Blaine sees it and says yes.

**Watch item (not a lead).** W665-1: `*PROT` YES floors pregame, as-of LO vs rest, residual vs the protected mid. In sample: +5.0 (3.4, 7 games) vs −3.8 (2.6, 22 games). Expected forward result: null. Log it through the shadow rows only. Re-test when the cell reaches 300 legs in 60 games.

## 7. Multiple-testing ledger

| Pass | Looks | Best informative cell | Passes \|z\| ≥ 3.55? |
|---|---:|---|---|
| P1 coverage × steam | 24 | REST flat +0.9 (z 2.1) | No (two 100%-hit cells with n ≤ 22 excluded) |
| P2 staleness | 18 | REST last quote 60–120 min +2.1 (z 2.6) | No |
| P3 NBA news | 22 | REST fresh news +3.1 (z 1.9) | No |
| P4 placed | 33 | NHL REST pregame +3.2 (z 1.6) | No (REST with-steam n 14, all hit, excluded) |
| P5 walk-forward | 5 | D −0.00003 | No |
| P6 split halves and families | 18 | LO against H1 −6.2 (z −1.3) | No |
| P8 as-of re-test | 6 | REST flat +1.1 (z 2.5) | No |
| P9 calibration bands | 6 | REST 85–90 +1.6 (z ≈ 2.0) | No |
| **Total** | **132** | | **0 promotions** |

The recurring "REST flat legs beat the mid by about 1 pp" is the tight-quote, no-move class sitting slightly above its mid. CLA-648 and CLA-652 already covered it. It is not a coverage effect: the as-of LO flat cell is −0.6.

## 8. Maya's audit: what could still be wrong

1. **Look-ahead in breadth.** Found and fixed (§3.6). The CLA-572 GMB panel (`a1_legs_cov.jsonl`) has the same defect. S572-1 (NBA rebound NO in low-breadth games) should be re-checked with as-of breadth before anyone cites it again.
2. **News coverage is partial.** `n653` counts only events in `ev.jsonl` (ESPN status transitions for players averaging 20+ minutes). "No news" includes "no feed". The NCAAB and NHL news cells are untestable from these extracts.
3. **Sample size.** The steam-against cells hold 123–133 low-breadth legs in about 46 games. At SE ≈ 3.5 pp, a real 3 pp effect would take about 4× the data to reach t 3.
4. **Placed-leg steam is barely observed.** Only 11 pregame placements moved 3c+ in the prior hour. The live-steam block has never been stress-tested on our own fills.
5. **Sport scope.** Breadth exists only for NBA, NCAAB and NHL tracker legs. NFL, NCAAF and MLB have no pre-bet breadth panel, and MLB has no December games. For NFL and NCAAF the analog is the number of Kalshi markets listed per game at `t`, or the number of Odds API bookmakers quoting the prop at `t`. Expect a null; every tested sport has a calibrated mid.
6. **Keyword harvest audit.** Regex topic tags over-match (stale) and under-match (slang). The counts for the thin sports are so small (0–2 live threads) that a better tagger could not change the conclusion.
7. **Clock.** e645 times sit on one clock (PT strings parsed as Z). Within-panel lead and span are consistent. Joining them to true-UTC sources needs the +28,800 s shift (CLA-653, 654).

## 9. Sora: contrarian notes (for `CONTRARIAN_BACKLOG.md`; not written there by this brief)

1. **Listing time as information.** The look-ahead in §3.6 means that *when* Kalshi lists more markets for a game carries information. Late listings follow lineup certainty. Hypothesis: a leg whose game gains 20%+ more tickers after its quote is a leg quoted before lineup confirmation, and its residual vs the *later* mid should be zero while its residual vs its own quote is negative. That would become a re-quote trigger ("listing burst ⇒ re-quote"). It is testable as-of with `asof_gq.jsonl` by comparing `gma` at quote time against `gma` 60 min later.
2. **Coverage as a hazard covariate for in-play legs.** In-play NBA placements cluster in low-breadth games. A survival model of time-to-bust for in-play legs, with breadth as a covariate, could separate "thin game" from "live leg" risk. The prior is null, because coverage is not a probability feature anywhere else.
3. **Harvest as an alert lag.** Measure, by sport, how many days a Reddit high-signal thread on a market quirk precedes the quirk disappearing from the Kalshi mid. If NBA quirks die within 1 day and NHL quirks last 5+, the harvest has value for the thin sports only as a timing signal. Testable from `posts.jsonl` dates against the dated CLA findings ledger.

## 10. Files

All under `research/claude_architect/reports/CLA-665_scripts/`:
- `c665.jsonl`: panel
- `pl665.jsonl`: placed join
- `asof_gq.jsonl`: as-of breadth
- `p1_cov_x_steam.jsonl`, `p2_cov_x_staleness.json`, `p3_cov_x_news_nba.json`, `p4_placed_cov_x_live.json`, `p5_wf_offsets.json`, `p6_against_lo_robustness.json`, `p7_harvest_live_topics.jsonl`, `p8_asof_breadth.json`, `p9_calibration_asof.jsonl`: result tables
- `README.md`: exact programs and golden values
- `cla665_coverage_live_gate.py`: unexecuted shadow-gate prototype
