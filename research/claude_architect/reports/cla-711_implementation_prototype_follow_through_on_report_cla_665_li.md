# CLA-711: Implementation prototype, follow-through on CLA-665 (live and sharp-market integration, harvest coverage), pass 2

Claude Architect worker 8, December 28, 2026, 07:58 to about 08:25 AM PT. Research only. No bet, RFQ, order, database, production edit, daemon action or commit was made. Every graded row is dated December 26 or earlier, and nothing from the sealed December 27+ holdout was opened.

Every number below comes from inline `jq` on extracts saved by earlier briefs. The programs and golden values are in `CLA-711_scripts/README.md`.

- **Ran:** the gate, written as a single `jq` program (`cla711_gate.jq`). It ran on 12 unit-test fixtures, on a 16-leg Dabble test and on a 4,245-leg replay of placed legs.
- **Not run:** the Python port (`cla711_gate.py`) and its unittest file. The runner refuses `python3`. The tests assert equality with the saved jq output.

Roles:
- **Devon** built the tie-correct as-of panels, the listing-burst test, the placement-time breadth join and the v2 gate.
- **Maya** found the counting bug in CLA-665's as-of breadth. She re-ran every CLA-665 and CLA-572 coverage lead on the corrected feature and red-teamed the replay.
- **Sora** tested her own CLA-665 contrarian idea (a listing burst means the leg should be re-quoted) and wrote the notes in §9.

---

## 0. Bottom line

1. **Coverage still adds nothing at any stage, before or during a game.** This pass corrected the feature, added three new tests and replayed a working gate. Every result agrees with CLA-665: annotate only, with a probability shift of 0. Zero promotions.

2. **CLA-665's as-of breadth had a counting bug** (Maya). Its `jq` program counted listed tickers with `bsearch(t) + 1`, which undercounts when several tickers share a first-seen stamp.
   - The bug hit 8,433 of 32,356 tracker legs (26%), by 3.8 tickers on average. It moved 4,133 legs (12.8%) to a different tercile.
   - With the corrected count, the low-breadth "mid moved 2c+ against" cell is **−0.7 pp vs the last mid (SE 3.5, n 122)**, against −0.5 (1.8) for the other games. CLA-665 reported +1.0 (3.6).
   - The conclusion stands: the −4.3 pp end-of-day cell was look-ahead. But the true as-of number is a plain null, not a flip to positive.
   - The CLA-665 Python prototype already counted ties correctly (`bisect_right`). Only the research panel was wrong.

3. **A listing burst does not predict a miss** (Sora's hypothesis, null). In 36% of tracker legs, the game gained 20%+ more Kalshi markets between the leg's first and last quote. That is common for NCAAB (49%) and less so for NBA (24%).
   - Legs screened at 85c+ on the first quote hit their first-quote mid in burst games (0.0 pp, SE 0.9, n 1,500, 272 games), in games with some growth (+0.2) and in games with no growth (+0.8).
   - The one cell that looks like the hypothesis (first quote 2–6 h out, then a burst) is −7.0 pp (SE 3.5, 16 games, z −2.0). It is below the multiple-testing bar.
   - Markets listed *after* the last quote are 2.6% of legs. Those legs are −1.0 pp (SE 1.3) vs the last mid. That is also null.

4. **The two older coverage leads fail the as-of re-check** (Maya's §8.1 request in CLA-665).
   - **S572-1 (NBA rebound NO in low-breadth games):** +2.3 pp vs mid (SE 1.7) as-of, against +0.7 for the rest. The difference has z ≈ 0.8.
   - **S572 placed NBA prop-ceiling NO, low tier:** +2.6 (1.6) vs +1.3 (1.2) at placement-time breadth. That is null, not the +4.1 / z 3.34 reported earlier.
   - **W665-1 (`*PROT` YES floors before the game, low tier):** shrinks from +6.0 (SE 2.7) to +2.9 (SE 5.1, 9 games) once breadth is measured at the placement timestamp. It stays a watch item.

5. **One v1 rule is changed.** The CLA-665 v1 gate blocked any leg whose Kalshi mid had fallen 4c+. The evidence does not support a block.
   - Those legs hit **+1.6 pp vs the current mid** (SE 3.6, n 121). They miss their *first* mid by −4.1 pp.
   - The right action is to re-price to the current mid and re-check the probability floor. Their current mid averages 83.6c, so at an 85c floor most of them fail the floor anyway.
   - The block now belongs to the CLA-640 rule: a book move against the leg that Kalshi has not followed (u ≤ −4c).

6. **The v2 gate's blocks line up with real misses on our own placed legs.** This was tested on 4,245 unique placed legs (Dec 3–26):

   | Gate action | n | Hit vs ask (pp) | SE |
   |---|---:|---:|---:|
   | BLOCK | 1,913 | −3.4 | 1.1 |
   | PASS | 1,831 | +0.2 | 0.8 |
   | REQUOTE | 501 | +2.6 | 1.4 |

   The blocks come from rules earlier briefs set: `*PROT` YES under 96c −6.2, width over 5c −6.1, NCAAB −2.7, YES player prop without `*PROT` −2.4. This is an in-sample consistency check on overlapping December data, not a forward test. **Coverage strata are flat in the same replay** (pregame tiers 1–3: +0.6, +0.6, +1.6 pp vs mid).

7. **The real gap is in what we log, not in coverage.** In the replay, **0 of 4,245 placed legs** had every input the gate needs.
   - No leg had a screening mid (needed for Kalshi steam), a bookmaker stamp or a news timestamp.
   - Quote age was missing on 1,827 legs.
   - The pre-bet audit can only report these checks as NOT_EVALUATED. The cheapest real improvement is to write those inputs into each pre-bet snapshot (§5.6).

8. **Deliverable.** A working gate and shadow schema, `cla711.cov_live.v2` (§5). It includes consumer views for the parlay builder, the Dabble 16-leg builder and the pre-bet audit. It logs coverage only and leaves probability unchanged on coverage.

---

## 1. What pass 1 (CLA-665) left open, and what this pass adds

| CLA-665 open item | This pass |
|---|---|
| §3.6: as-of breadth flips the LO × against cell to +1.0 | Recounted with ties handled correctly: −0.7 (§3.1) |
| §8.1: re-check S572-1 with as-of breadth | Done: null (§3.3) |
| §6: W665-1 watch item used end-of-day breadth on placed legs | Re-measured at the placement timestamp (§3.4) |
| §9.1 (Sora): "listing burst ⇒ re-quote" | Tested as-of: null (§3.2) |
| §5.4: prototype unexecuted | The gate ran in jq on fixtures and on a placed-leg replay (§3.6, §5) |
| §5.3: Kalshi steam BLOCK attributed to CLA-640 | CLA-640 blocks unabsorbed *book* steam, so the rule is corrected (§3.5) |
| §5.5: schema had no consumer views | Parlay, Dabble-16 and audit views added (§5.4) |

Not repeated here: the staleness, news and harvest-topic passes (CLA-665 §3.2, §3.3, §3.7). They do not depend on the breadth count. Their conclusions stand.

## 2. Data and method

| Panel | Source | Rows | Span | Sports |
|---|---|---:|---|---|
| `b711` tracker legs | `CLA-645_scripts/e645.jsonl` | 32,356 (7,734 in the two-quote screen; 7,798 in the first-quote screen) | Dec 3–26, 22 dates, 691 games in screen | NBA 15,312; NCAAB 14,615; NHL 2,429 |
| `pl711` placed legs | `CLA-650_scripts/j650.jsonl` | 10,953 ticket-legs; 3,498 unique with breadth on both definitions; 4,245 unique in the replay | Dec 3–26 | NBA, NCAAB, NHL with breadth; NFL in the replay without breadth |

- **Breadth.** `gmb(t)` is the number of distinct Kalshi tickers for the game whose first tracker quote is at or before `t`. It is computed at four times:
  - `g0`: the leg's first quote
  - `g1`: the last quote
  - `gT`: tip
  - `gE`: end of log, which is CLA-572/665's end-of-day count; it differs from `gT` on 15 legs
- **Terciles.**
  - Tracker panel: leg-weighted within sport × date, as in CLA-665, so the results compare directly.
  - Placed panel and gate: game-level among same-sport, same-date games listed at `t`. At least 3 such games are required, otherwise `gq = 0`.
  - `LO` = tercile 1.
- **Clock.** e645 stamps are PT clock strings parsed as Z. Placement stamps (`-08:00`, ` PT`, or blank on 181 rows) were read as PT clock, which puts them on the same clock.
- **Statistics.**
  - Residual `y − mid`, clustered by game token, with the SE floored at the binomial value.
  - Brier is against the last mid.
  - The walk-forward uses an expanding window, test dates from Dec 10, offsets shrunk with k = 50, clipped to [0.005, 0.995].
- **Why the mid.** Earlier briefs established that the mid is the calibrated leg probability (CLA-103, 184, 274, 648, 652). Every test asks whether breadth adds anything beyond it.

## 3. Results

### 3.1 Maya: the counting bug, and the corrected steam cell (`q1_breadth_defs.json`)

`jq`'s `bsearch(t)` returns the index of *some* element equal to `t`. Adding 1 counts the stamps at or before that index. The tracker logs many tickers at the same poll, so ties are common and the count comes out short. The fix searches for `t + 0.5`, which is exact for integer stamps.

| Measure | Value |
|---|---:|
| Legs where the corrected `g1` exceeds CLA-665 `gma` | 8,433 of 32,356 (26.1%) |
| Legs where it is lower | 0 |
| Mean undercount | 3.83 tickers |
| Tercile agreement, CLA-665 as-of vs corrected | 28,223 (87.2%) |
| Tercile agreement, end-of-day vs corrected as-of | 28,095 (86.8%); CLA-665 reported 78.1% for end-of-day vs buggy as-of |

Residual vs the last mid, legs whose mid moved 2c+ against them (screen n 7,734):

| Breadth definition | LO against | REST against |
|---|---|---|
| End of day (CLA-572/665) | −4.3 (3.3), n 133, 46 games | +0.7 (1.9), n 398 |
| As-of, CLA-665 bsearch | +1.0 (3.6), n 123 | −1.1 (1.8), n 408 |
| **As-of, corrected** | **−0.7 (3.5), n 122, 54 games** | **−0.5 (1.8), n 409** |
| As-of at the first quote | −1.3 (3.1), n 155 | −0.3 (1.9), n 376 |

About half of the gap between the end-of-day and CLA-665 as-of terciles was this bug, not look-ahead. The other half (13.2% of legs) is real look-ahead from markets listed after the last quote. On the corrected feature the cell is a plain null, with no difference between tiers.

### 3.2 Sora: listing burst as a re-quote trigger (`q2_listing_burst.json`)

**Hypothesis (pre-registered in CLA-665 §9.1).** A leg quoted before its game's market list filled out was quoted before lineup certainty. So its residual against its *own* (first) quote should be negative, while the later mid absorbs the gap.

**As-of test.** Growth = `g1/g0 − 1`, which is known at the last quote. Bins: none (< 5%), some (5–20%), burst (≥ 20%). Screen: tight first quote, first mid 85c–99c (n 7,798).

| Growth bin | vs first mid | vs last mid (tight at last quote) | Mean drift m1 − m0 |
|---|---|---|---:|
| none | +0.8 (0.5), n 3,656, 521 games | +0.7 (0.5), n 3,626 | 0.0c |
| some | +0.2 (0.6), n 2,642 | +0.2 (0.6), n 2,618 | 0.0c |
| burst | **0.0 (0.9), n 1,500, 272 games** | +0.1 (0.8), n 1,490 | 0.0c |

By lead time of the first quote:

| First quote | none | some | burst |
|---|---|---|---|
| ≤ 2 h | +0.7 (0.9), n 1,515 | +5.0 (2.8), n 52 | — |
| 2–6 h | +1.9 (1.0), n 941 | −0.7 (1.5), n 467 | −7.0 (3.5), n 114, 16 games |
| > 6 h | +0.1 (0.8), n 1,200 | +0.2 (0.6), n 2,123 | +0.5 (1.0), n 1,386 |

By sport, burst vs first mid: NBA −0.8 (1.2), NCAAB +1.3 (1.6), NHL +2.3 (2.6).

**Look-ahead version, diagnostic only.** Legs whose game gained 10%+ more markets after the last quote, i.e. `gT ≥ 1.1·g1`, 545 legs: −1.0 (1.3) vs the last mid. All other legs: +0.5 (0.4).

**Verdict: null.** Most bursts happen with the first quote 6 h+ before tip, as the market list fills out during the day, and those legs are calibrated. The 2–6 h burst cell (z −2.0, 16 games) is the only cell in the hypothesis direction. It is logged as watch item **W711-1**. The existing quote-age re-quote rule (> 90 min) already re-quotes those legs, because a 2–6 h-old first quote is stale by construction. So no new trigger is needed.

### 3.3 S572-1 re-check: NBA rebound NO by breadth (`q4_s572_and_wf.json`)

All NBA rebound NO tracker legs tight at the last quote, no price floor, as in CLA-572:

| Breadth | LO | REST | Difference |
|---|---|---|---|
| End of day | +2.7 (2.0), n 579, 31 games | +0.6 (0.9), n 1,877 | +2.1 |
| As-of, corrected | +2.3 (1.7), n 675, 73 games | +0.7 (1.0), n 1,781 | +1.6, z ≈ 0.8 |

NBA rebound NO legs beat the mid slightly in every tier. That is the known player-NO-ceiling class pattern. Player NO ceilings stay off live tickets ("no player NO ceiling traps"), so this has no betting use either way. **S572-1 is retired.**

### 3.4 Placed legs with breadth measured at placement (`q3_placed_asof.json`)

There are 3,498 unique placed legs (5,845 ticket-legs) with both breadth definitions. The LO/REST label agrees on 3,131 (89.5%).

| Phase × tier | End of day, vs ask | At placement, vs ask | At placement, vs mid |
|---|---|---|---|
| Pregame LO | −0.9 (1.4), n 758 | −0.2 (1.6), n 700 | +0.8 (1.6) |
| Pregame REST | −0.8 (1.0), n 2,289 | −1.0 (0.9), n 2,347 | 0.0 (0.9) |
| In play LO | −2.3 (2.5), n 187 | −3.3 (2.7), n 176 | −1.9 (2.7) |
| In play REST | −3.0 (2.3), n 264 | −2.4 (2.2), n 275 | −0.9 (2.2) |

Leads, residual vs mid:

| Cell | End of day | At placement |
|---|---|---|
| W665-1: `*PROT` YES floor, pregame LO | +6.0 (2.7), n 65, 7 games | +2.9 (5.1), n 73, 9 games |
| W665-1: REST | −4.8 (3.3), n 264 | −4.3 (3.2), n 256 |
| S572 p5: NBA prop-ceiling NO pregame, LO | +1.4 (2.3), n 297 | +2.6 (1.6), n 303 |
| S572 p5: REST | +1.7 (1.1), n 930 | +1.3 (1.2), n 924 |

**Composition is real, not look-ahead.** At placement time, NBA in-play ticket-legs sit 313 of 1,060 (30%) in the LO tier, 168 of 1,356 in the middle tier and 81 of 1,451 in the high tier. That matches CLA-665's end-of-day 30%. The audit must keep stratifying by phase before tier.

### 3.5 Kalshi steam: block or re-price?

Legs that passed the 85c+ first-quote screen and whose mid then fell 4c+ (n 121, 63 games):

| Residual vs | pp (SE) |
|---|---|
| First (screening) mid, 89.2c | −4.1 (3.5) |
| Current mid, 83.6c | **+1.6 (3.6)** |

By sport vs current mid: NBA +1.0 (4.0), n 103; NCAAB +2.9 (9.4), n 15; NHL n 3.

The current mid already holds the information (steam passes through: CLA-113, 647). The v1 rule `steam_k ≤ −0.04 → BLOCK` cited CLA-640, but CLA-640's block is for *book* steam that Kalshi has *not* followed (u ≤ −4c; z −3.39 there). v2 therefore uses:
- `kalshi_steam`: `steam_k ≤ −0.02` → REPRICE. Then `p_leg` = the current mid, re-checked against Blaine's probability floor.
- `book_steam`: unabsorbed `u = book_move60 − kalshi_steam60`. If `u ≤ −0.04`, BLOCK. If `−0.04 < u ≤ −0.02`, REPRICE to `min(mid, book_p_now)`, as CLA-640 specifies. The book stamp must be ≤ 10 min old.

### 3.6 Replay of the v2 gate on placed legs (`q5_replay_summary.json`)

Setup: 4,245 unique placed legs (earliest placement per ticker and side), Dec 3–26. Flags: `allow_live = true` (so the in-play check does not mask the others) and `p_floor = 0`.

| Action | n | Games | Hit | Mean mid | vs mid | vs ask | Brier (mid) |
|---|---:|---:|---:|---:|---|---|---:|
| BLOCK | 1,913 | 275 | 83.7 | 83.1 | +0.7 (1.4) | **−3.4 (1.1)** | 0.14206 |
| PASS | 1,831 | 141 | 88.0 | 86.9 | +1.1 (0.8) | +0.2 (0.8) | 0.10128 |
| REQUOTE | 501 | 99 | 89.6 | 86.3 | +3.3 (1.4) | +2.6 (1.4) | 0.08704 |

Legs that fail each check (a leg can fail more than one):

| Failing check | n | vs ask | vs mid | Note |
|---|---:|---|---|---|
| `prot_yes_mid` (`*PROT` YES under 96c) | 529 | **−6.2 (2.4)** | −3.8 (2.4) | Confirms CLA-276/296 |
| `width` > 5c | 400 | **−6.1 (2.4)** | +8.9 (4.6) | Wide mid is far below the ask; ask anchor trap |
| `ncaab_excluded` | 546 | −2.7 (2.0) | +1.6 (2.2) | Standing exclusion |
| `prot_required` (YES player prop without `*PROT`) | 847 | −2.4 (1.6) | −1.5 (1.6) | Standing order |
| `wide_ask_96` (96c+ ask, > 4c wide) | 69 | −1.3 (2.5) | +15.1 (4.4) | CLA-701; small n |
| `bid_floor` (bid < 30c) | 120 | +2.2 (2.6) | +43.3 | One-sided books; mid undefined |
| `quote_age` > 90 min → REQUOTE | 886 | +0.8 (1.1) | +2.2 (1.1) | Not a probability penalty (as CLA-665) |

Pass-through legs (not BLOCKed, mid ≥ 85c): hit 91.6%, +1.6 pp vs mid (SE 0.8, n 1,664, 124 games).

Coverage strata in the same replay, vs mid:

| Phase | gq 0 | gq 1 (LO) | gq 2 | gq 3 |
|---|---|---|---|---|
| Pregame | +1.1 (1.9) | +0.6 (1.7) | +0.6 (1.4) | +1.6 (1.4) |
| In play | −8.4 (6.0), n 55 | +1.3 (3.3) | +4.9 (3.1) | +4.2 (3.7) |

No tier pattern.

**In-play cap.** On the 528 in-play legs, capping p at 0.85 makes Brier worse than the mid: 0.14545 vs 0.14450. For in-play legs with mid ≥ 85c (n 307): hit 87.0% vs mid 89.6%, Brier 0.11371 capped vs 0.11207 at the mid.
- The cap overshoots. These legs miss their mid by about 2.6 pp, not by 4.6 pp.
- The cap stays in v2 because it is the standing conservative rule (CLA-644; CLA-640 L1 uses live mid − 4c), and in-play adds stay blocked unless Blaine asks.
- This is logged as **W711-2** for a forward re-test.

**Input coverage (the operational finding).** `steam_k`, `book_steam` and `news` were NOT_EVALUATED on all 4,245 legs, and `quote_age` on 1,827. The audit was complete on 0 legs. The validated sharp and news checks have never been evaluable from what the placer logs.

### 3.7 Walk-forward

Over 15 test dates (Dec 10–26), 6,338 screened legs, Brier vs the last mid 0.07544:

| Arm | Offset key | Δ Brier | Days better |
|---|---|---:|---:|
| A | sport × steam bin (reproduces CLA-665) | +0.00010 | 8 / 15 |
| B | sport × listing-growth bin | +0.00017 | 5 / 15 |
| C | sport × corrected as-of tier | +0.00010 | 8 / 15 |

Neither breadth nor listing growth improves on the mid.

## 4. Impact on each leg class

| Leg class | Change from this pass | Evidence |
|---|---|---|
| `*PROT` YES star floors | None from coverage. The 96c+ rule is re-confirmed on our own fills: −6.2 pp vs ask below 96c (529 legs). W665-1 weakens to +2.9 (SE 5.1) | §3.4, §3.6 |
| Right-tail breakouts | None. There are no YES-ceiling cells at 85c+ in the panel | — |
| Extreme tail-total / spread boosters | None. Book steam blocks when u ≤ −4c and re-prices from −2 to −4c (CLA-640). Coverage never vetoes, so the NHL NO Over tail lead (CLA-389) is untouched | §3.5 |
| Dabble 16 | The picker ranks by `p_leg` (the mid, or a re-priced mid), one leg per player or game market, and returns exactly 16 or INSUFFICIENT. In-play legs and NCAAB are excluded. On NHL slates, run it after the ~2:30 PM PT goalie report | §5.4 |
| Combo multiplier efficiency | None directly. Block-class legs (wide, `*PROT` under 96c, non-`*PROT` YES props) cost 2.4–6.2 pp vs ask. They are also the legs that waste multiplier | §3.6 |
| Pre-bet audit | Log the v2 row. Report `complete = false` and list the NOT_EVALUATED checks rather than PASS. Stratify by phase, then tier | §3.6 |
| Post-mortem | Coverage-stratified post-mortems need the placement-time tier, not end-of-day. Keep in-play and pregame apart | §3.4 |

Stakes: nothing here changes a stake. The shadow row costs $0 per ticket. Live tickets use Blaine's requested dollar stake, and the placer is always run with `--stake`.

## 5. Prototype and specification: `cla711.cov_live.v2` (shadow only)

### 5.1 Files (all in `CLA-711_scripts/`)

| File | Status |
|---|---|
| `cla711_gate.jq` | **Ran.** Reads a batch and returns `{schema, n, rows, dabble16}` |
| `fx_batch.json` → `fx_out.json` | **Ran.** 12 fixture legs plus golden output |
| `replay_batch.json` → `replay_out.json` | **Ran.** 4,245 placed legs |
| `cla711_gate.py` | Stdlib port; **not executed** |
| `test_cla711_gate.py` | unittest; asserts equality with `fx_out.json` and the Dabble cases; **not executed** |

### 5.2 Input contract (`batch`)

```
{now_ts, p_floor, allow_live, sport_flags{sport:bool}, harvest_live_hi{sport:int},
 first_seen{game_token:[epoch first-quote stamps per ticker]},
 sport_date{game_token:"sport|YYYY-MM-DD"},
 legs:[{id, ticker, side, sport, cls, tip_ts, bid, ask, now_ts?, screen_ts?, first_mid?,
        mid_60? | steam60?, last_quote_ts? | quote_age_min?, book_p_now?, book_p_60?,
        book_stamp_ts?, same_team_out_ts?, live_p?}]}
```

- `first_seen` must contain only stamps the caller observed. The gate counts those at or before `now`, so tickers listed later are ignored automatically.
- `tip_ts` must come from the ESPN or Kalshi schedule, not the pool's `start_utc`, which runs 3 h late (CLA-303, 649).
- All stamps must be on one clock.

### 5.3 Checks (worst wins: BLOCK/FAIL > HOLD > REQUOTE > REPRICE > PASS)

| Check | Rule | Result | Source |
|---|---|---|---|
| `core_sport` | sport ∈ {nba, nfl, nhl, ncaab, ncaaf, mlb} | FAIL | Standing order |
| `ncaab_excluded` | sport = ncaab | FAIL | Standing order (live tickets) |
| `prot_required` | YES player prop on a non-`*PROT` series | FAIL | Standing order |
| `prot_yes_mid` | `*PROT` YES with mid < 0.96 | FAIL | CLA-276/296; −6.2 vs ask here |
| `width` | ask − bid > 0.05 | FAIL | CLA-125/652 |
| `wide_ask_96` | ask ≥ 0.96 and width > 0.04 | FAIL | CLA-701 |
| `bid_floor` | bid < 0.30 | FAIL | CLA-637 |
| `p_floor` | `p_leg` < Blaine's floor | FAIL | Request |
| `quote_age` | > 90 min | REQUOTE | CLA-629/658 |
| `kalshi_steam` | mid − first mid ≤ −0.02 | REPRICE (p = current mid) | §3.5 |
| `book_steam` | u ≤ −0.04 → BLOCK; −0.04 < u ≤ −0.02 → REPRICE to min(mid, book p); stamp ≤ 10 min | BLOCK / REPRICE | CLA-640 |
| `news` | same-team Out ≤ 20 min old | HOLD | CLA-653/114 |
| `in_play` | lead ≤ 0: BLOCK unless `allow_live`; else p = min(mid, live_p or 0.85) | BLOCK / LIVE_P_CAPPED | Standing rule; CLA-644 |
| `coverage`, `listing_burst` | Log `gmb_asof`, `gq_asof`, `gmb_at_screen`, `listing_growth` | ANNOTATE_ONLY | This brief |

Missing inputs give NOT_EVALUATED, never PASS. `p_shift_cov` is fixed at 0.

Builder-level rule, outside the gate: **if a safer ceiling rung is at its exposure cap, switch to a different player, never a tighter rung.** The gate's `entity` field (game token + player code) is the key the builder caps on.

### 5.4 Output row (one JSON object per leg per decision)

| Field | Type | Note |
|---|---|---|
| `schema` | str | `cla711.cov_live.v2` |
| `id`, `decided_at`, `ticker`, `side`, `sport`, `cls`, `game_token`, `entity` | | `entity` = game + player for player props, game + series otherwise |
| `gmb_asof`, `gq_asof`, `n_peer_games` | int | Tie-correct count; game-level tercile; 0 if fewer than 3 peer games |
| `gmb_at_screen`, `listing_growth` | int, float/null | Annotation |
| `sport_flag`, `harvest_live_threads_hi` | bool/null, int/null | Annotation |
| `lead_min`, `in_play` | float, bool | Recomputed at decision |
| `mid`, `width`, `steam_k`, `steam60`, `quote_age_min`, `book_move60`, `book_age_min`, `book_unabsorbed`, `news_age_min` | float/null | |
| `p_leg` | float | Mid, re-priced or capped |
| `p_shift_cov` | 0 | Asserted |
| `checks`, `not_evaluated`, `action`, `reasons` | | |
| `consumers.parlay_builder` | `{eligible, p_leg, rank_key}` | eligible = PASS or REPRICE |
| `consumers.dabble16` | `{eligible, rank_key}` | Also requires pregame |
| `consumers.prebet_audit` | `{action, phase, stratum, complete}` | `stratum` = `PRE|gq1` etc. |
| (later) `y` | int | Joined after settlement, never at decision |

Batch-level `dabble16`:
```
{status: OK_16 | INSUFFICIENT, n_legs, legs, mean_p, joint_p_indep}
```
It takes the 16 highest `p_leg` eligible legs with distinct `entity`. `joint_p_indep` is the product. It is an upper bound, because same-game legs correlate (NHL same-team rho +0.12, CLA-640 index).

### 5.5 Unit tests (ran in jq; Python equivalents written)

| Fixture | Expectation | Result |
|---|---|---|
| L1: three tickers tied at `now` plus one listed later | `gmb_asof` 4, `gq` 2, growth 3.0; quote 100 min old → REQUOTE; Kalshi −5c → REPRICE | Pass |
| L2: 97c ask, 5c wide | BLOCK `wide_ask_96` | Pass |
| L3: `*PROT` YES at 95c mid | BLOCK `prot_yes_mid` | Pass |
| L4: non-`*PROT` YES points prop | BLOCK `prot_required` | Pass |
| L5: NCAAB | BLOCK `ncaab_excluded` | Pass |
| L6: book −5c, Kalshi flat | BLOCK `book_steam` | Pass |
| L7: book −3c, Kalshi flat | REPRICE, `p_leg` 0.90 | Pass |
| L8: same as L7 but book stamp 20 min old | `book_steam` NOT_EVALUATED, PASS, audit incomplete | Pass |
| L9: same-team Out 10 min ago | HOLD | Pass |
| L10: in play, `allow_live` false | BLOCK, `p_leg` 0.85 | Pass |
| L11: soccer | BLOCK `core_sport` | Pass |
| L12: clean NHL tail NO | PASS, `gq` 3 | Pass |
| Dabble: 17 legs over 16 players | OK_16, distinct 16, joint 0.6206 | Pass |
| Dabble: 15 legs | INSUFFICIENT | Pass |
| Dabble: 17 legs, one in play | INSUFFICIENT (15) | Pass |

### 5.6 Logging fix (recommendation for whoever owns the placer; not done here)

This is the highest-value item in the brief. Write these fields into each immutable pre-bet snapshot:
- `first_mid` and `screen_ts` (from the pool build)
- `last_quote_ts`
- `book_p_now`, `book_p_60` and the bookmaker `last_update` (not the poll time; CLA-646)
- `same_team_out_ts`
- the schedule `tip_ts`

Today the audit cannot evaluate any steam or news check on a single placed leg. This changes no live behaviour by itself. It makes the already-validated checks auditable.

## 6. Promotion criteria

Nothing is proposed for promotion. The coverage and listing-growth fields stay ANNOTATE_ONLY until all of these hold:

1. The feature is computed with the tie-correct as-of count at the decision timestamp.
2. A forward test on post-Dec-26 dates that Blaine has released: at least 20 slate dates, 300 legs and 60 games in the cell.
3. Game-clustered t ≥ 3.0 vs the current mid, in the pre-registered direction.
4. A walk-forward Brier gain on at least 60% of test dates, beyond the steam-only arm.
5. Holm correction across this brief's 127 looks plus CLA-665's 132 and the earlier coverage briefs.
6. Paper-test on single contracts. Then Blaine sees it and says yes.

The v2 gate itself is a research prototype. Its non-coverage checks restate rules from earlier briefs. The two rule changes here also need Blaine's review before any production gate adopts them:
- Kalshi steam moves from BLOCK to REPRICE.
- Book steam adopts CLA-640's −4c / −2c split.

Watch items, logged through shadow rows only:

| Item | In-sample | Re-test when |
|---|---|---|
| W665-1: `*PROT` YES floor, pregame LO tier | +2.9 (5.1), 9 games | 300 legs, 60 games |
| W711-1: first quote 2–6 h out, then a listing burst | −7.0 (3.5), 16 games | 300 legs, 60 games |
| W711-2: in-play cap at 0.85 overshoots (mid − 2.6 pp fits better) | Brier +0.00095 vs mid | 20 forward dates of in-play legs, if Blaine authorises live adds |

## 7. Multiple-testing ledger

| Pass | Looks | Best informative cell | Above \|z\| 3.54 (Bonferroni, 127)? |
|---|---:|---|---|
| Q1 breadth definitions and the −4c cell | 13 | eod LO against −4.3 (z −1.3) | No |
| Q2 listing burst | 34 | 2–6 h burst −7.0 (z −2.0) | No |
| Q3 placed as-of | 34 | W665-1 eod LO +6.0 (z 2.3) | No |
| Q4 S572-1 and walk-forward | 7 | eod LO +2.7 (z 1.4) | No |
| Q5 gate replay | 39 | BLOCK vs ask −3.4 (z −3.0) | No. `bid_floor` vs mid z 18.7 is an artifact: one-sided books have no meaningful mid |
| **Total** | **127** | | **0 promotions** |

The cumulative coverage family (this brief, CLA-665, CLA-201/291/389/480/572) now exceeds 259 looks. The Bonferroni bar for any future coverage claim is |z| ≥ 3.73.

## 8. Maya's audit of this pass

1. **Rules and replay share data.** The replay grades rules whose thresholds were set on December data that overlaps it. The BLOCK −3.4 pp is a consistency check, not out-of-sample evidence.
2. **Tie rule.** Integer stamps make `bsearch(t + 0.5)` exact. If future stamps are fractional, use `bisect_right`, as the Python port does.
3. **Tercile basis differs between panels.** The tracker tables use leg-weighted terciles, kept for comparability with CLA-665. The gate and placed panel use game-level terciles. Both are as-of. Neither showed an effect.
4. **Placement stamps.** 181 placed rows have no timezone suffix and were read as PT. The replay keeps the earliest placement per ticker and side, so in-play legs placed later on the same ticker are dropped.
5. **Breadth covers only tracker sports.** NFL legs enter the replay with `gq 0`. MLB has no December games. NCAAF has 13 placed rows and no breadth.
6. **Other CLA-665 tables.** Its P2, P3, P4 and P9 tables used the buggy as-of count or end-of-day breadth. Their nulls are unlikely to change, because the corrected steam cell moved by 1.7 pp in the null direction. They have not been recomputed.
7. **CLA-572 `a1_legs_cov.jsonl`** still carries end-of-day breadth. Do not reuse it for any coverage claim.

## 9. Sora: contrarian notes (for `CONTRARIAN_BACKLOG.md`; not written there by this brief)

1. **Listing order as a lineup clock.** The order in which Kalshi lists player series (points, then rebounds, then threes) may track when lineups are confirmed. A player whose series is listed last in a game may be a late scratch risk. This is testable as-of from `first_seen` per series and ESPN status changes (n653). Prior: null, because news is already priced (CLA-653).
2. **Logging gap as an attack surface.** Our fills carry no book stamp or news stamp, so any loss after a news move cannot be told apart from variance. A one-week shadow log with the §5.6 fields would show, for the first time, how often we fill into unabsorbed book steam.
3. **Re-price, don't block.** The re-price result (§3.5) suggests a general rule: when any state input changes, re-quote and re-screen at the current mid rather than vetoing. Hypothesis: across all REQUOTE and REPRICE triggers, legs re-screened at the current mid are calibrated. If so, the gate reduces to a single "is the quote current and tight" check plus the standing-order class rules.

## 10. Files

All in `research/claude_architect/reports/CLA-711_scripts/`:
- **Panels:** `b711.jsonl` (tie-correct breadth at four times) and `pl711.jsonl` (placed legs with breadth at placement)
- **Results:** `q1_breadth_defs.json`, `q2_listing_burst.json`, `q3_placed_asof.json`, `q4_s572_and_wf.json`, `q5_replay_summary.json`
- **Gate:** `cla711_gate.jq` (ran), `fx_batch.json`, `fx_out.json`, `replay_batch.json`, `replay_out.json`
- **Python port:** `cla711_gate.py` and `test_cla711_gate.py` (not executed)
- **Programs and golden values:** `README.md`
