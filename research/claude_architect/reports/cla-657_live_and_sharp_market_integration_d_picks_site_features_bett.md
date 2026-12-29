# CLA-657 — Live and sharp-market integration: D. Picks-site features (betting-command-center.apps.grok.bot)

Claude Architect, worker 2. Written December 28, 2026, 6:34–6:45 AM PT. Research, spec and prototype only. I did not open any SQLite database, did not touch production code, did not send RFQs or orders, and did not read any result for games on or after December 27 (every outcome below comes from extracts that end on December 26).

Personas: **Devon** builds the card and gate spec in §6–§8. **Maya** red-teams it in §10. **Sora**'s open-exploration note is §11.

---

## 1. Bottom line

1. **On the card, the fresh mid is the probability. Nothing else on the card should change it.** The L5/L10/L20 traffic light, the edge/grade, and both of them crossed with steam direction were tested as walk-forward offsets on top of the current tight mid. Sample: 5,270 NBA legs at 85c+ over 13 test dates. All three move Brier by +0.0001 (SE 0.0001). Lights and grades stay display-only. They do not gate or boost.
2. **A screen-time "fair / worst-acceptable price" goes stale and becomes a trap.** Take 2,864 legs that were 90c+ at the first tracked quote. In 67 of them (2.3%), the ask at placement had fallen 2c or more below the screen's worst-acceptable price. A stale card would show these as bargains. They hit **83.6%** against a screen fair of 92.5c (−8.9 pp, SE 5.5) and against a fresh mid of 87.4c (−3.8 pp). 53 of the 67 fail a fresh 90c floor. Rule: recompute fair and worst-acceptable from a re-quote at placement. Treat a price that dropped below the screen fair as a probability drop, never as an edge. This agrees with CLA-645 on the larger all-sport set (359 legs, −5.4 pp).
3. **Phase is the live-state gate that matters, and the light does not fix it.** Placed NBA legs at 90–99c placed after tip hit 85.2% when the light was not green (108 legs, −7.3 pp vs ask). Green legs hit 93.0% (71 legs, −0.4 pp). The gap is +6.5 pp (SE 4.1, z 1.6), with the same sign in both halves of December. Walk-forward, most of the Brier gain comes from a plain in-game haircut that ignores the light: ΔBrier −0.0019 (SE 0.0013). Adding the light takes it to −0.0026 (SE 0.0015). Live legs stay blocked. The green-light in-game split is shadow lead **S657-1** only.
4. **Injury status and "no history" add nothing at the leg level.** Status at the time of the forecast changes nothing once legs are priced off the mid. Only 77 legs at 85c+ were listed (Questionable or Day-To-Day), and they ran +0.2 to +8 pp. Legs with no L5 history (new or returning players) ran −5.0 pp (119 legs, SE 3.5), but the sign flips between halves of the month by class. Injury news is a **re-quote trigger with a 20-minute hold**, not a card feature (Kalshi lags ESPN 10–20 minutes, CLA-114).
5. **Dabble 16-leg ranking.** I replayed a 16-pick ranking over 18 NBA slates (top 16 by fresh mid, one leg per player, at most three per game). A +0.01 green tie-break got 213 hits against 210 by mid alone (expected 211). Excluding no-history and against-steam legs got 210. Ranking on the stale first quote got 213. All four are inside noise, so the rank key stays the fresh mid. This matches CLA-193 (+3) and CLA-283 (+2).
6. **\*PROT floors.** Placed pregame `*PROT` YES legs at 90–96c hit 87.1% against 92.6c (101 legs, −5.5 pp). Green-light `*PROT` legs hit 87.5% (32), so the light does not rescue a protected floor. The card must price YES props off the `*PROT` quote, with the 96c protected floor (or the 6c haircut below it) from CLA-276/283/648. The panel has no quote path for `*PROT` tickers (0 of 346 placed `*PROT` legs carry one), so protected-quote staleness is still untested.

**What changes for winning legs:** nothing new gets boosted. Three process gates go on the card, and all three still need Blaine's sign-off before going live:
- **G1: re-quote at placement and drop on the fresh floor.**
- **G2: label a stale discount and never treat it as edge.**
- **G3: block in-play legs.**

Two book/news holds come with them: G4 (unabsorbed sharp-book steam) and G5 (injury news hold, fail closed). The card's main job is to show **freshness**: quote age, book-fetch age, status age and phase. Where there is a price threshold, it moves from the leg to the **ticket**, as the minimum acceptable payout multiple.

---

## 2. The topic and what already exists

`research/discovery/external_models_gap_audit_2026-12-23.md:38-43` lists five display ideas for the command-center site:
- (9) a pick card with model vs market probability, edge, grade, a best-book link, a thesis and risk flags;
- (10) fair and worst-acceptable price;
- (11) an L5/L10/L20 hit-rate traffic light;
- (12) a one-tap deep link to the exact market;
- (13) a user-selectable devig mode and book weights.

Earlier work on this topic:
- **CLA-193** (walk-forward). Raw lights are not probabilities. Green is +0.7 pp vs mid (SE 0.6). Grade and edge are anti-predictive in NCAAB. The mid is the best devig on tight Kalshi quotes.
- **CLA-283** (prototype). Pick-card v2 jq stages and schema `cla283.pick_card.v2`. The 6c protected haircut belongs on the `*PROT` quote only. The single-leg take rule is false on every calibrated tight leg, so the take decision belongs at combo level.
- **Live/sharp siblings (CLA-586…652).**
  - Kalshi steam is absorbed by the current mid.
  - Unabsorbed book steam of 4c or more against the leg blocks it (CLA-640).
  - In-play legs lose 4–7 pp against the ask (CLA-641, CLA-644).
  - `sharp_age_min` in the pool is the cache file's age, not the book's update time (CLA-635).
  - The prewarm injury gate fails open on `None` (CLA-650).
  - The placer floors on the ask, has `max_spread 0.08` and has no phase gate (CLA-652). I re-checked `research/live_snipe/fast_parlay_placer.py:342-381` this run: price and spread checks only, no in-play or re-quote check.

**What the site publishes today:** `scripts/push_command_center.py:27-62` posts ticket-level rows only (stake, payout, multiple, hit %, won/lost/open legs, `protected_picks_count`, `danger_legs`). Freshness is a single `updated_at` taken from the snapshot's `generated_at`. There is no leg probability, no per-leg quote age, no phase and no book age, so everything in §6 is new display surface.

This brief asks a narrower question than CLA-193 and CLA-283: **do any of the card features interact with steam, staleness, injury news or in-game state in a way that should gate or boost a leg?**

---

## 3. Data and method

| Extract | Rows | Content | Source |
|---|---:|---|---|
| `CLA-657_scripts/j657a.jsonl` | 14,186 | NBA tracked legs, Dec 3–26. Has: card fields from `CLA-283_scripts/cards_v2.jsonl` (class, light, grade, L5/L10/L20, unit); forecast injury status `st` from `CLA-193_scripts/nba_lights.jsonl`; first and last pre-tip ask, bid, cal_p and model_p from `CLA-645_scripts/e645.jsonl`; outcome `y` | Join on leg key |
| `CLA-657_scripts/j657b.jsonl` | 2,116 | Placed NBA prop legs, Dec 1–25. Has: L5/L10/L20 and class (`PROT_YES` / `STD_YES` / `NO`) from `CLA-193_scripts/placed_lights.jsonl`; placement stamp `hz` (minutes to tip; negative means placed in-game), first/H/last mid `fm/hm/lm` from `CLA-644_scripts/j644.jsonl`; outcome | Join on `ticker|side` |

Definitions:
- **Tight quote:** width (ask − bid) of 5c or less and bid of 0.30 or more (CLA-637 one-sided-book trap).
- **Mid:** (ask + bid)/2. Quote 0 is the first pre-tip tracker quote (the "screen"); quote 1 is the last pre-tip quote (the "placement").
- **Steam bucket:** mid1 − mid0 ≤ −2c is *against*, ≥ +2c is *with*, otherwise *flat*.
- **Light (CLA-193):** green = 5/5 and 10/10 and L20 ≥ 95%. Red = L10 ≤ 8 or L5 ≤ 3. Yellow otherwise. None = no L5/L20 history.
- **Grade:** CLA-283's edge grade (model − anchor).

Errors are game-clustered: the square root of the summed squared per-game residual sums, divided by n. Walk-forward offsets train on strictly earlier dates only:
- tracked legs: 5 burn-in dates, offset = Σ(y − mid)/(n + 200);
- in-game legs: 3 burn-in dates, offset = Σ(y − ask)/(n + 50).

The sample is NBA only, because the light and card fields exist only for NBA. Other sports are covered by the cited sibling results in §6. Every program is saved verbatim in `CLA-657_scripts/README.md`. All of them are inline `jq`, because `python3` is refused in this runner.

---

## 4. Results

### R1. Light × steam, last quote 90c+ (tight), against the fresh mid — `p1_light_grade_by_steam.json`

| Light | n | Games | Hit | y − mid1 | SE |
|---|---:|---:|---:|---:|---:|
| green | 1,309 | 117 | 0.943 | +0.004 | 0.007 |
| yellow | 1,484 | 117 | 0.933 | +0.004 | 0.006 |
| red | 514 | 114 | 0.922 | −0.001 | 0.012 |
| none | 97 | 34 | 0.887 | −0.045 | 0.032 |

Split by steam, every cell with 25 or more legs lies within 2 SE of the mid:
- green against: +2.0 (35 legs)
- red against: +4.9 (27)
- yellow against: +2.8 (54)
- yellow with: −1.7 (235)
- green with: +0.4 (197)

There is no light × steam interaction once the leg is priced at the fresh mid.

### R2. Light × steam at the screen (first quote 90c+), against the screen ask

| Light × steam | n | Hit | y − ask0 | SE | y − mid1 |
|---|---:|---:|---:|---:|---:|
| green × against | 47 | 0.957 | +0.004 | 0.031 | +0.050 |
| yellow × against | 90 | 0.911 | −0.029 | 0.029 | +0.018 |
| red × against | 45 | 0.867 | −0.073 | 0.049 | −0.029 |
| red × with | 27 | 0.852 | −0.079 | 0.065 | −0.070 |
| green / yellow / red × flat | 1,008 / 1,081 / 359 | 0.941 / 0.933 / 0.928 | −0.010 / −0.008 / −0.008 | ≤0.014 | ≈0 |

Read: against the stale screen price, red legs that later drifted lose 7–8 pp, while green legs that drifted against hold. Against the fresh mid the green and red cells are 2 to 3.5 SE apart in opposite directions (+5.0 vs −2.9 and −7.0). Their samples are 27–47 legs, and every lights-as-offset fit that has used this data has failed walk-forward. This is a cell-hunting result, not a rule (see §9).

### R3. Grade × steam (last quote 90c+)

- C grade: +0.2 flat (2,203 legs), +3.4 against (103), +0.5 with (413).
- D grade: +0.7 flat (530), −4.9 with (120, SE 3.4).

Grade carries no signal.

### R4. Walk-forward cell offsets on top of the fresh mid — `p2_wf_cells.json`

5,270 legs at 85c+, 13 test dates, Brier of the mid 0.0794.

| Offset | Brier | ΔBrier ×10⁴ | SE ×10⁴ |
|---|---:|---:|---:|
| light | 0.0794 | +1 | 1 |
| light × steam | 0.0795 | +1 | 1 |
| grade × steam | 0.0794 | +1 | 1 |

**Null.** The shrunk offsets never pay for their noise.

### R5. Fair / worst-acceptable price at the screen vs placement — `p7_stale_worst_price.json`

Rule tested: the CLA-283 card's screen-time `fair_c = round(100·mid0)` and `worst_c = fair_c − 1`. Sample: 2,864 legs that were 90c+ at the screen (tight).

| Placement-time decision (fresh ask vs stale worst) | Share | n | Hit | Stale fair | y − fair0 | SE | Fresh mid | y − mid1 | Fail fresh 90c |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| ask above worst ("pass") | 85.3% | 2,443 | 0.935 | 0.932 | +0.003 | 0.005 | 0.935 | 0.000 | 58 |
| within 1c of worst | 11.5% | 329 | 0.927 | 0.931 | −0.004 | 0.014 | 0.916 | +0.011 | 90 |
| **ask 2c+ below worst ("discount")** | **2.3%** | **67** | **0.836** | **0.925** | **−0.089** | **0.055** | **0.874** | **−0.038** | **53** |
| book gone (no tight quote) | 0.9% | 25 | 0.920 | 0.922 | −0.002 | 0.066 | — | — | — |

Two things follow:
- **The leg-level worst price is mis-specified.** At fair − 1c, 85% of screened legs sit "above worst" at placement, simply because a 1–2c-wide ask sits above the mid. As CLA-283 found, a leg-level take/pass threshold is the wrong object.
- **The only legs the stale card would have flagged as value are the losers.** These are the 2c+ discounts. The fresh mid gets them nearly right (−3.8 pp, inside 1 SE). The cure is to re-quote, not to model anything.

### R6. Phase × light on placed legs, 90–99c, against the ask at placement — `p5_placed_phase_light.json`, `p4_ingame_green_split.json`

| Phase | Light | n | Games | Hit | Ask | y − ask | SE |
|---|---|---:|---:|---:|---:|---:|---:|
| pregame | green | 225 | 59 | 0.938 | 0.925 | +0.013 | 0.018 |
| pregame | yellow | 359 | 60 | 0.903 | 0.920 | −0.017 | 0.016 |
| pregame | red | 120 | 49 | 0.908 | 0.919 | −0.010 | 0.023 |
| **in-game** | **green** | **71** | **33** | **0.930** | **0.934** | **−0.004** | **0.028** |
| **in-game** | **yellow** | **77** | **28** | **0.857** | **0.926** | **−0.069** | **0.034** |
| **in-game** | **red** | **31** | **16** | **0.839** | **0.923** | **−0.085** | **0.067** |

Robustness of the in-game green vs not-green split:

| Cut | Green | Not green |
|---|---|---|
| Dec 1–15 | +2.3 (42) | −3.5 (63) |
| Dec 16–25 | −4.3 (29) | −11.4 (48) |
| NO ceilings | −1.0 (42) | −9.4 (60) |
| STD YES | +0.5 (29) | −3.0 (37) |
| first 30 minutes after tip | −18.8 (4) | −20.4 (11) |

The pooled difference is +6.5 pp (SE 4.1). Walk-forward on 94 in-game test legs (6 dates):

| Arm | ΔBrier ×10⁴ vs ask | SE |
|---|---:|---:|
| pooled in-game haircut (no light) | −19 | 13 |
| green / not-green haircut | −26 | 15 |

Most of the gain is the phase haircut itself. That is CLA-644's finding that in-game legs hit about 85% whatever the ask. The light adds −7 on top of it, which is noise at this sample size.

**By class:**
- in-game NO: −6.0 (102 legs)
- in-game `*PROT` YES: −6.3 (14)
- in-game standard YES: −1.5 (66)
- pregame `*PROT` YES: −5.5 (101 legs, 10 games, SE 4.4)

### R7. Injury status and no-history lights (last quote 85c+) — `p3_status_none_light.json`

Status values in the tracked set:

| Status | Legs |
|---|---:|
| Not listed | 13,016 |
| Day-To-Day | 151 |
| Questionable | 47 |
| none | 972 |

Listed players at 85c+:

| Light | n | y − mid |
|---|---:|---:|
| green | 12 | +8.2 |
| yellow | 42 | +0.2 |
| red | 17 | +5.6 |
| none | 6 | — |

By class, listed standard YES legs ran +7.2 (29) and listed NO ceilings +1.3 (48). This is consistent with priced status and with CLA-646's finding that a scratch lifts teammate floors.

No-history (`none`) legs ran −5.0 overall (119 legs, SE 3.5). By half and class:
- NO ceilings: −1.1 early (70), −4.7 late (58)
- standard YES: −10.8 early (24), +1.6 late (24)

The sign is unstable. Show it as a display flag only.

### R8. Calibration and Brier of the card probability — `p8_calibration_card_p.json`

Sample: 7,022 legs, tight at both quotes, fresh mid 80c+, 117 games, 18 dates.

| Card probability | Brier |
|---|---:|
| fresh mid | 0.10080 |
| stale screen mid | 0.10091 |
| fresh ask | 0.10092 |
| model cal_p | 0.10079 |

Calibration by 2c bin of the fresh mid:

| Bin | n | Mean p | Hit |
|---|---:|---:|---:|
| 0.80 | 676 | 0.808 | 0.787 |
| 0.84 | 790 | 0.848 | 0.846 |
| 0.88 | 992 | 0.888 | 0.894 |
| 0.90 | 899 | 0.908 | 0.917 |
| 0.92 | 862 | 0.928 | 0.920 |
| 0.94 | 626 | 0.948 | 0.939 |
| 0.96 | 452 | 0.966 | 0.969 |

Pooled over all legs, staleness barely moves Brier, because 85–90% of legs do not drift. The cost sits in the small drifted tail (R5, CLA-645). That is why a gate on the drifted legs is the right tool and a global recalibration is not.

### R9. Dabble-style 16-pick replay — `p6_sixteen_variants.json`

Sample: 18 NBA slates, 9 of them with a full 16. Rule: fresh mid 0.80–0.97, one leg per player, at most three per game.

| Rank key | Hits | Expected | All-16 slates |
|---|---:|---:|---:|
| fresh mid | 210 | 211.4 | 4 |
| fresh mid, excluding none-light and against-steam | 210 | 211.4 | 4 |
| fresh mid + 0.01 green tie-break | 213 | 211.0 | 6 |
| stale screen mid | 213 | 211.7 | 7 |

Everything is within ±3 hits of expectation. No ranking feature is promoted. The single-sport NBA pool often falls short of 16 legs (9 of 18 slates). A real Dabble slip is always exactly 16 legs drawn from all eligible core sports.

---

## 5. What the results mean for each leg type

| Leg type | Card feature verdict | Live/sharp verdict | Action |
|---|---|---|---|
| **Protected star floors** (`*PROT` YES) | Light/grade null (green 87.5%) | Pregame 90–96c −5.5 pp; in-game −6.3; protected quote path not on disk | Price off the `*PROT` quote. 96c floor, or the 6c haircut below it. G1 re-quote of the `*PROT` ticker itself. G3 blocks in-play |
| **Standard YES / NO ceilings** | Null on the fresh mid | Stale-discount trap (R5); in-game NO −6.0 | G1, G2, G3. No light offset. (Live tickets keep "no player NO ceiling traps" per standing orders; NO ceilings appear on the card only as research rows) |
| **Right-tail breakouts** | No card feature tested positive (CLA-082, 109 nulls) | Steam passes through to the mid | Card shows the fresh mid and the L20 maximum as context only |
| **Tail-total / spread boosters** | No light exists | Tail-total mid absorbs the DK move. Wide first quotes run 11 pts low (CLA-643). Unabsorbed sharp steam of 4c+ blocks (CLA-640) | Card for boosters shows mid width, book devig (power, CLA-188) and book-fetch age. G4 applies |
| **Dabble 16** | Lights/blends raise Brier (CLA-283). Tie-break +3/18 slates (noise) | Fresh vs stale rank equal (R9, CLA-645 P6) | Rank by fresh implied probability, exactly 16 legs. Re-rank after the NHL goalie window (about 2:30 PM PT) |
| **Combo multiplier** | Leg worst price mis-specified (R5) | In-play legs widen RFQ markup +0.30 log (CLA-645 P5) | Show a ticket-level minimum acceptable multiple (§6.4) instead of a leg worst price |
| **Pre-bet / post-mortem audit** | — | — | Snapshot the card at the screen and at placement. Attribute misses to `STALE_DISCOUNT`, `LIVE`, `STEAM_UNABSORBED`, `NEWS_HOLD` (§7) |

NCAAB stays out of live tickets. NCAAB cards are research rows only, with the placement-time `min(cal_p, ask)` re-cap from CLA-645.

---

## 6. Specification (Devon)

### 6.1 Feature definitions (exact)

All times are epoch seconds UTC. `now` is the card render or placement time.

| Feature | Definition | Source | Role |
|---|---|---|---|
| `ask_c`, `bid_c` | Best YES-side ask and bid for the leg's side, in cents, from a fresh orderbook GET | Kalshi `GET /markets/{ticker}/orderbook` | input |
| `quote_ts` | Time of that GET | local clock | input |
| `quote_age_s` | `now − quote_ts` | — | **staleness check** |
| `width_c` | `ask_c − bid_c` | — | gate input |
| `tight` | `width_c ≤ 5 and bid_c ≥ 30` | CLA-637 | gate input |
| `card_p` | `(ask_c + bid_c)/200` if `tight`, else null. For YES props this is read on the `*PROT` ticker, then `min(card_p, mid_prot − 0.06)` if `mid_prot < 0.96` | CLA-193/283/648 | **probability shown and used** |
| `screen_p`, `screen_ts` | `card_p` and time when the leg first entered the pool or screen | pool file | audit |
| `drift_c` | `100·(card_p − screen_p)` | — | display, G2 |
| `tip_ts` | Scheduled start from the ESPN scoreboard (not the pool `start_utc`, which runs +3 h; CLA-303) | ESPN | input |
| `in_play` | `now ≥ tip_ts − 60`, recomputed at submit time (CLA-651) | — | **G3** |
| `book_fair` | Power-devig fair from the sharpest available book for the same market | Odds API (5-minute polling) | G4, display |
| `book_fetch_age_s` | `now − fetch_ts` of the Odds API response. Do not use the pool `sharp_age_min`, which is the cache file's age (CLA-635), nor `last_update`, which is the poll stamp | Odds API | **staleness check** |
| `book_move_c` | `100·(book_fair_now − book_fair_at_screen)`, signed toward the leg's side | Odds API | G4 |
| `kalshi_move_c` | `drift_c` | — | G4 |
| `unabsorbed_c` | `book_move_c − kalshi_move_c` | CLA-640 | **G4** |
| `status_now`, `status_screen` | ESPN injury status of the player, plus the set of team absences | ESPN injuries | G5 |
| `news_ts` | Time of the latest status change for the player or a same-team starter | ESPN | G5 |
| `news_age_s` | `now − news_ts` | — | **G5 hold** |
| `light` | CLA-193 definition over the last 5/10/20 games played at the rung and side | box extracts | **display only** |
| `no_history` | `n5 = 0 or n20 = 0` | — | display flag only |
| `role_break` | Team absences now ≠ the modal absence set over the L10 sample | ESPN + box | display flag only (CLA-609 creator-out leads remain shadow) |
| `grade` | CLA-283 grade | — | **display only (null, R3)** |
| `deep_link` | `https://kalshi.com/markets/{series_lower}/…/{ticker}`, with `deep_link_verified` = a GET on the ticker returned status `active` within 60 s | Kalshi | display |

### 6.2 Gate thresholds (per leg, evaluated at placement)

| Gate | Condition | Action | Evidence |
|---|---|---|---|
| **G0 freshness** | `quote_age_s > 90` | Re-quote. Never place on a stale card | CLA-629/638/645 (stale quote over 90 minutes costs 2–5 pts; 90 s is a safety bound, not a fitted value) |
| **G1 re-quote floor** | Fresh `card_p` is null (book not tight) or below Blaine's floor | DROP (`DROP_REQUOTE` / `DROP_BOOK`) | R5, CLA-645 (87.7% vs 93.2c) |
| **G2 stale discount** | `ask_c ≤ round(100·screen_p) − 3` (that is, 2c+ below the screen worst price) | Label `STALE_DISCOUNT`. Use the fresh `card_p` only. Never rank it as value. If it then fails G1, drop it | R5: 83.6%, −8.9 pp vs stale fair |
| **G3 phase** | `in_play` | BLOCK (no in-play legs on pregame tickets) | R6, CLA-641 (−4.1 pp; first 20 minutes −10), CLA-644 |
| **G4 unabsorbed book steam** | `book_fetch_age_s ≤ 300` and `unabsorbed_c ≤ −4` | BLOCK. If `book_fetch_age_s > 300`, mark `NOT_EVALUATED` (never PASS) | CLA-640 (−8% EV), CLA-650 |
| **G5 news hold** | `news_age_s < 1200` for the player or a same-team starter, or `status_now` is null | HOLD and re-quote after 20 minutes. A null status fails **closed** | CLA-114 lag, CLA-650 fail-open defect |
| **G6 protected** | YES prop not on a `*PROT` ticker | BLOCK. Standing order | standing order, CLA-283 |
| **G7 sport scope** | Sport not in {NBA, NFL, NHL, NCAAF, MLB} for live tickets (NCAAB is research only) | BLOCK on live, allow as a research row | standing order |
| **G8 exposure** | Safer rung of a player at its exposure cap | Switch to a different player. Never a tighter rung on the same player | standing order, CLA-306 |

No gate boosts. Light, grade, `no_history` and `role_break` are display-only fields.

### 6.3 Timing

```
T-6h .. T-3h   screen: build pool; card_p, screen_p, light, book_fair (fetch), status snapshot
T-3h .. T-20m  refresh every 15 min (prewarm loop); recompute card_p; G2 labels; G4 on each Odds API poll
T-20m .. T-1m  placement window: per leg, fresh orderbook GET (G0), then G1, G2, G3, G4, G5, G6, G7, G8
submit         recompute in_play from tip_ts at submit (CLA-651); abort leg if flipped
NHL slates     goalie/injury reports ~2:30 PM PT -> G5 hold applies to every NHL leg until news_age >= 20 min
post-fill      write card snapshot pair (screen, placement) + fill; post-mortem joins outcome
```

### 6.4 Moving "worst-acceptable price" to the ticket

For a ticket with legs i = 1..k, each with a fresh `card_p_i`:

- `P_ticket = Π card_p_i`. This is the independence product. CLA-087 found cross-game correlation near zero. For same-team NHL NO-points pairs, apply the CLA-642 ρ = +0.12 cap of two per team.
- Fair multiple: `M_fair = 1 / P_ticket`.
- **Minimum acceptable quoted multiple:** `M_min = M_fair × (1 + fee_ticket)`. `fee_ticket` is the Kalshi fee as a fraction of the payout. On the RFQ, show `M_quoted` and `M_quoted / M_min`.
- In dollars, for stake `S`: fair payout is `S × M_fair` and minimum acceptable payout is `S × M_min`. Example: 12 legs at 0.95 give `P_ticket` 0.540 and `M_fair` 1.85×. At a $2.50 stake the fair payout is $4.63.
- If the quoted multiple is below `M_min`, the card says **"below fair: re-quote or drop the weakest-mid leg"**. That decision stays with Blaine.

This replaces the leg-level `max_ask_c`. R5 shows that number fires on 85% of legs for mechanical reasons.

---

## 7. Shadow-output schema — `cla657.pick_card_live.v1`

One row per leg per evaluation (at the screen, each refresh, and placement):

```json
{
  "schema": "cla657.pick_card_live.v1",
  "shadow_only": true,
  "eval": "screen|refresh|placement",
  "eval_ts": 0,
  "slate": "YYYY-MM-DD",
  "sport": "nba|nfl|nhl|ncaaf|mlb|ncaab",
  "live_scope": true,
  "leg": "TICKER:side",
  "placement_ticker": "TICKER (the *PROT twin for YES props)",
  "cls": "PROT_YES|STD_YES|NO_CEIL|TAIL_TOTAL_NO|SPREAD|ML",
  "game": "espn_event_id",
  "unit": "player_or_team_key",
  "tip_ts": 0,
  "in_play": false,
  "ask_c": 0, "bid_c": 0, "width_c": 0, "tight": true,
  "quote_ts": 0, "quote_age_s": 0,
  "card_p": 0.0, "screen_p": 0.0, "screen_ts": 0, "drift_c": 0,
  "prot_floor_ok": true, "prot_haircut_applied": false,
  "book": "pinnacle|draftkings|…|null", "book_fair": 0.0,
  "book_fetch_age_s": 0, "book_move_c": 0, "unabsorbed_c": 0,
  "status_now": "Not listed|Questionable|…|null", "news_age_s": 0,
  "light": "green|yellow|red|none", "l5": [0,5], "l10": [0,10], "l20": [0,20],
  "no_history": false, "role_break": false, "grade": "A|B|C|D|F",
  "deep_link": "https://kalshi.com/markets/…", "deep_link_verified": false,
  "gates": {"G0":"PASS","G1":"PASS","G2":"NONE","G3":"PASS","G4":"PASS|BLOCK|NOT_EVALUATED","G5":"PASS|HOLD","G6":"PASS","G7":"PASS","G8":"PASS"},
  "action": "KEEP|DROP_REQUOTE|DROP_BOOK|BLOCK_LIVE|BLOCK_STEAM|HOLD_NEWS|BLOCK_PROT|BLOCK_SCOPE|SWITCH_PLAYER",
  "flags": ["STALE_DISCOUNT","NO_HISTORY","ROLE_BREAK","WIDE_FIRST_QUOTE"],
  "ticket_id": null,
  "result": null
}
```

Ticket-level companion — `cla657.ticket_card.v1`:

```json
{"schema":"cla657.ticket_card.v1","shadow_only":true,"ticket_id":"…","label":"…","eval_ts":0,
 "k_legs":0,"p_ticket":0.0,"m_fair":0.0,"m_min":0.0,"m_quoted":0.0,"quote_vs_min":0.0,
 "stake_usd":0.0,"fair_payout_usd":0.0,"min_payout_usd":0.0,"expected_misses":0.0,
 "n_blocked":{"G1":0,"G2":0,"G3":0,"G4":0,"G5":0},"protected_picks":true}
```

Post-mortem attribution (per missed leg): the first flag in `STALE_DISCOUNT > LIVE > STEAM_UNABSORBED > NEWS_HOLD_OVERRIDDEN > NONE`.

---

## 8. Prototype

`CLA-657_scripts/cla657_pick_card_live.py` holds the gate logic as pure functions: `card_p`, `evaluate_leg`, `ticket_card`. It was **not executed**: `python3` is refused in this runner. The jq stages in the README are the executed reference. Core logic:

```python
def evaluate_leg(leg, now, floor, screen):
    g = {}
    if now - leg["quote_ts"] > 90:            return "REQUOTE", g          # G0
    p = card_p(leg)                                                          # fresh tight mid (*PROT haircut)
    if p is None:                             g["G1"]="DROP"; return "DROP_BOOK", g
    if leg["ask_c"] <= round(100*screen["p"]) - 3: leg["flags"].append("STALE_DISCOUNT")  # G2 label only
    if p < floor:                             g["G1"]="DROP"; return "DROP_REQUOTE", g
    if now >= leg["tip_ts"] - 60:             g["G3"]="BLOCK"; return "BLOCK_LIVE", g
    if leg["book_fetch_age_s"] is None or leg["book_fetch_age_s"] > 300: g["G4"]="NOT_EVALUATED"
    elif leg["book_move_c"] - 100*(p - screen["p"]) <= -4: g["G4"]="BLOCK"; return "BLOCK_STEAM", g
    if leg["status_now"] is None or leg["news_age_s"] < 1200: g["G5"]="HOLD"; return "HOLD_NEWS", g
    if leg["cls"]=="STD_YES" and leg["is_player_prop"]: g["G6"]="BLOCK"; return "BLOCK_PROT", g
    return "KEEP", g
```

---

## 9. Multiple-testing ledger and promotion criteria

**Versions tested in this brief (9 hypotheses):**

| ID | Hypothesis | Best z | Holm (9) |
|---|---|---:|---|
| H1 | light vs fresh mid | 0.7 | fail |
| H2 | light × steam vs fresh mid (WF) | 1.0 | fail |
| H3 | grade × steam (WF) | 1.0 | fail |
| H4 | status × light | 2.0 (n 29) | fail |
| H5 | no-history light | 1.4 | fail |
| H6 | stale-discount vs fresh mid | 0.7 (−1.6 vs stale fair) | fail as edge; process gate |
| H7 | in-game green vs not-green | 1.6 | fail |
| H8 | Dabble green tie-break | <1 | fail |
| H9 | Dabble exclusion rule | 0 | fail |

Add these nine to the multiple-testing ledger. The Dec 27+ holdout is untouched.

**Promotion criteria:**
- **Process gates G0–G5:** these are hygiene. They do not claim an edge. They are promotable after a **14-slate shadow run** of `cla657.pick_card_live.v1` that shows three things:
  1. legs each gate blocks or drops hit at least 3 pp below their screen-time price, pooled, with game-clustered z ≤ −2;
  2. KEEP legs are calibrated to the fresh `card_p` within ±1.5 pp at 90c+;
  3. no more than 10% of screened 90c+ legs are lost to G4/G5 holds.

  Blaine still has to say yes before any of them enter `fast_parlay_placer.py`.
- **S657-1 (in-game green):** matters only if Blaine ever permits in-play legs. It needs a forward t ≥ 3.0 on paper single contracts against an in-game-only haircut, with at least 300 in-game legs over 15 or more dates.
- **Light, grade and no-history as offsets or boosts:** retired for leg probability. Do not re-queue without a new mechanism.

---

## 10. Maya's red-team

- **Ask anchoring in the placed panel (R6).** `y − ask` includes the half-spread, so every placed cell starts about 0.5–1c negative. The in-game gap is between lights within the same phase, so it does not depend on the anchor.
- **Selection in R2/R5.** "Discount" legs are selected on a mid move, which is mechanically linked to the outcome only through news. The sample is all legs that met the screen criteria, not chosen ex post. The −3.8 pp against the fresh mid is inside 1 SE, so the fresh mid explains it. I claim no edge.
- **Cell hunting.** R2 has 12 light × steam cells. The two that look striking (green-against +5.0 and red-with −7.0 vs mid1) have 27–47 legs and fail the walk-forward fit in R4. Do not quote them as findings.
- **Join coverage.** j657a keeps 14,186 of 15,388 NBA cards (92%). The legs it drops have no tracker quote path. j657b keeps 2,116 placed legs. 153 of them have no placement stamp and are reported as "unstamped" without being folded into either phase.
- **Phase stamp.** `hz` comes from `CLA-182_scripts/placed_status.jsonl`, the placement epoch relative to tip. Negative values as low as −89 minutes are true in-game placements.
- **NBA only.** The light results do not transfer to NHL, NFL, MLB or NCAAF without testing. The gate thresholds rest on sibling all-sport studies (CLA-640/641/644/645/650).
- **`*PROT` quote path missing.** No staleness claim is made for protected quotes.

---

## 11. Sora — exploration note (proposed for `research/alpha_scanner/EXPLORATION_LOG.md`; not written there, because this brief may write only its report folder)

- The card's most valuable pixel is **freshness**, not a forecast. Every forecast-like card field is priced by the Kalshi mid within 1 pp. The site should sort and color by `quote_age_s`, `book_fetch_age_s` and `news_age_s`.
- **Testable:** do RFQ makers quote worse multiples when a ticket carries a leg whose mid drifted against it after the screen? This is the maker-side mirror of G2. It needs the RFQ fill log joined to `drift_c` (CLA-641 `fills_rows` plus this schema).
- **Dead end:** status × light at the leg level. The market already prices status, and listed players' legs ran above the mid.

---

## 12. Files

All under `research/claude_architect/reports/CLA-657_scripts/`:
- `j657a.jsonl`, `j657b.jsonl` — the joins (§3).
- `p1_light_grade_by_steam.json`, `p2_wf_cells.json`, `p3_status_none_light.json`, `p4_ingame_green_split.json`, `p4b_wf_ingame_green.json`, `p4c_wf_ingame_pooled.json`, `p5_placed_phase_light.json`, `p6_sixteen_variants.json`, `p7_stale_worst_price.json`, `p8_calibration_card_p.json` — result tables.
- `README.md` — every program verbatim.
- `cla657_pick_card_live.py` — unexecuted prototype.
