# CLA-651 — Live and sharp-market integration: Verdict

**Worker:** Claude Architect, worker 7. **Date:** December 28, 2026 (PT). **Status:** research and specification only. No bets, orders or RFQs. No SQLite. No production edits. No commits.
**Topic heading:** the "Verdict" of `research/discovery/2026-12-24_discovery.md`: *"No new edge. Two arXiv papers support parlay-markup and horizon-calibration hypotheses."* The two claims are (1) parlay overpricing grows with leg count, and (2) leg calibration departs from perfect as expiry approaches, step-like in the last 10 minutes (Moshrefi, arXiv:2607.14430; Le, arXiv:2602.19520).
**This brief:** test both claims against live sharp-book steam, injury news, Odds API freshness and in-game state. Then specify how each input gates a leg (or could boost it) before placement.
**Programs and the shadow-gate prototype:** `research/claude_architect/reports/CLA-651_scripts/` (README has every jq body and its check values).

---

## 0. Verdict (read this first)

1. **The discovery verdict stands for our legs. Neither paper effect is an edge, and both show up only as process costs.**
   - **Horizon / near-expiry step.** The current Kalshi mid stays calibrated all the way to expiry, both pregame and in-game. In-game 85–99.5¢ spread and total sides in the last 5 minutes of regulation hit 0.926 against a mid of 0.925 (229 sides, 24 games, residual 0.0 pp, SE 2.9). A walk-forward time-to-expiry offset makes Brier worse: +0.00068, SE 0.00092.
   - The step does exist, but in the **ask premium**, not in calibration. In NBA in-game ladders (157 games), the ask sits 0.7–0.9 pp above the hit rate from Q1 through Q4 6:00–3:00. That gap grows to 1.1 pp at 3:00–1:00 and 2.2 pp in the final minute.
   - **Leg-count markup.** Once the posted multiple is fixed, leg count adds nothing (CLA-375: ln-legs 0.026, SE 0.077; CLA-558: null in every sport, walk-forward). What does raise the markup is the **in-play share** of a ticket: +1.04 log credit per unit share (SE 0.21, CLA-641).
2. **Live and sharp inputs gate a leg; nothing boosts one.**
   - Steam is absorbed by the current Kalshi mid (CLA-635/638).
   - Injury news is priced after a 10–20 minute Kalshi lag (CLA-114).
   - Live state is priced at the ladder ask on average (157 games, ≥75¢: 0.892 hit vs 0.890 ask).
   - Every input therefore maps to **BLOCK / HOLD / REQUOTE**. The leg probability is `p_use = min(selection mid, current mid, model_p)`. There is no steam, news or live-state boost term, and the prototype hard-codes `boost = 0`.
3. **Four new concrete gates come out of this verdict.** Each is cheap and each is a process fix, not a pricing model.
   - **G1. Recompute phase at submission.** The pool's `phase` is stamped at pool-build time (`prewarm_pool.py:266`, `:1164`). The placer uses phase only to count live games for late-slate caps (`fast_parlay_placer.py:514–525`, `:923–927`) and never blocks a live leg. A 15-minute-old pool can therefore hand an in-play leg to a pregame ticket.
   - **G2/G4. Use real book stamps, not `sharp_age_min`.** Odds API game lines are fresh at fetch: across 3,507 market rows on Dec 28 the median book age is 0.3–0.5 min and the maximum is 6.9 min. The pool's `sharp_age_min` is the cache-file mtime (CLA-635), and the prop cache has been 720 min old (CLA-636). Freshness must come from each book's `last_update`, joined per leg, plus the pool age at submission.
   - **G6. Never buy in the final regulation minute,** even on an explicit live-only ticket. The ask premium costs about 1.4¢ extra per $1 contract there.
   - **Markup.** Keep in-play share at 0 on every Kalshi combo. At the observed mean in-play share of 37%, a $2.50 ticket posted at 100x returns about $170 instead of $250 when it hits (≈32% less credit, CLA-641).
4. **One shadow lead, with no promotion.** NHL in-game sides in the last 10 minutes of regulation went 85 of 86 against a 0.931 mid, mostly NO-side "no more scoring" rungs. Counted by game, that is 1 game with a miss against 2.2–5.2 expected (P ≈ 0.35 to 0.03). These are the same Dec 9–13 games as CLA-638's "0 of 24 after 30 min", so they are not independent confirmation. No readable in-game NHL quotes exist after Dec 13, so the lead cannot be forward-tested yet. Logged as **S651-1** (shadow only; live legs stay UNMODELED per `research/live_game/LIVE_LEG_STATUS.md`).
5. **Promotions: 0.** Across 78 looks in this brief, no cell has a valid t ≥ 3.0.

---

## 1. What the Dec 24 verdict asks, mapped to our pipeline

| Discovery claim | Our analogue | Live/sharp interaction tested here | Prior evidence reused |
|---|---|---|---|
| Parlay price above the product of leg prices; markup rises with leg count | RFQ credit share A/P on `KXMVE…` combos | In-play legs on a ticket (live state × markup) | CLA-375, 466, 558 (leg count null once the multiple is fixed); CLA-641 (in-play share +1.04 log) |
| Calibration is near 1 mid-life; departs near expiry (step in the last 10 min) | (a) Pregame quote age / minutes to tip; (b) in-game time left in regulation | Steam and re-quotes near tip; in-game clock; ask premium by clock | CLA-187, 375, 558 (pregame horizon flat); CLA-075, 124, 638 (in-game ask calibrated) |
| Slope ≈ 1.74 beyond one month (Le) | Not applicable: our legs are priced 0–48 h out | — | — |

The scope is the six core sports. In-game Kalshi quotes are readable only for NBA and NHL. NFL, NCAAF and MLB have no readable in-game quote file, and NCAAB in-game legs are excluded from live tickets anyway. Pregame tracker coverage is NBA, NCAAB and NHL.

---

## 2. Data, splits and holdout

| Panel | Rows used | Dates | Unit |
|---|---:|---|---|
| In-game Kalshi spread/total sides (`CLA-638_scripts/live_sides.jsonl`, from CLA-075 `kq_join`) | 2,570 first observations at mid 85–99.5¢ in the four-bucket split (2,463 with the last two buckets merged: NBA 1,890, NHL 573) | Dec 9–13 | first quote of each (ticker, side) inside each time bucket |
| NBA in-game candle grid (Live-Game Model `forward/dec2{3,5,6}_*/tables.md`) | 94,292 grid rows at ask ≥ 0.75; 157 games | Dec 10–26 | 5-min grid × rung × side, game-clustered bootstrap (their tables) |
| Pregame tracker legs (`CLA-635_scripts/st635.jsonl`) | 14,454 at last mid 85–99.5¢, width ≤ 5¢ | Dec 3–26 | one row per tracker leg |
| Odds API cache (`data/prewarm_pool/odds_cache/*.json`, Dec 28 04:31 PT) | 3,507 book × market rows | quotes only | per-book `last_update` |

Holdout: no result from a game on or after Dec 27 was opened. The Dec 28 odds cache contains only quotes and timestamps. `forward/dec27_2026-12-27/` was not opened. The walk-forward split (A2) is chronological: train on Dec 9–11 slates, test on Dec 12–13. Standard errors are clustered by game everywhere. Where a cell has one or zero miss games, cluster SEs are degenerate, so §3.1 also reports a game-level count test.

---

## 3. Results

### 3.1 In-game near-expiry calibration (A1, A1b, A2): no step on the mid

**A1. All in-game sides, mid 85–99.5¢, by regulation time left:**

| Time left | n sides | games | mean mid | mean ask | hit | mid residual pp (SE) | ask residual pp | Brier (mid) | Brier (ask) |
|---|---:|---:|---:|---:|---:|---|---:|---:|---:|
| First half of regulation | 1,102 | 50 | 0.910 | 0.919 | 0.892 | −1.8 (1.8) | −2.7 | 0.0955 | 0.0958 |
| Second half, > 10 min left | 855 | 43 | 0.920 | 0.927 | 0.930 | +1.0 (1.5) | +0.3 | 0.0637 | 0.0636 |
| 10 to 5 min left | 384 | 31 | 0.928 | 0.936 | 0.924 | −0.4 (2.6) | −1.2 | 0.0689 | 0.0692 |
| Last 5 min | 229 | 24 | 0.925 | 0.936 | 0.926 | 0.0 (2.9) | −1.0 | 0.0669 | 0.0661 |

The last-10-minute cells match the mid. If anything, the paper's "departure near expiry" points the wrong way for us: the largest gap is early in the game (first half −1.8 on the mid, −2.7 on the ask), not late.

**A1b. By league, price band and market (mid residual pp, SE):**

| Cell | First half | Second half > 10 min | Last 10 min |
|---|---|---|---|
| NBA | −1.7 (2.3), n 827 | +0.4 (1.9), n 643 | −0.1 (2.3), n 420, 16 g |
| NHL | −2.2 (2.0), n 275 | +2.6 (2.0), n 212 | **+5.8, n 86, 20 g, 1 miss game** |
| 85–90¢ | −1.0 (2.2) | +1.6 (2.4) | +1.2 (2.8) |
| 90–95¢ | −3.1 (2.3) | −1.1 (2.3) | +2.0 (2.5) |
| 95–98¢ | −1.4 (1.9) | +2.7 (0.7)† | −0.5 (1.9) |
| SPREAD | −1.5 (2.3) | −0.2 (2.4) | −1.1 (3.4) |
| TOTAL | −2.2 (2.3) | +2.1 (1.6) | +3.1 (2.7) |

† A cluster SE of 0.7 with one miss game is degenerate; it is not a significant cell.

**A1c/A1d. The NHL late-game cell (shadow lead S651-1):**
- **Composition.** 52 spread sides at mid 0.929 hit 0.981. 34 total sides at 0.933 hit 34 of 34. Most are NO-side rungs ("margin does not grow" or "no more goals") with 1.5–10 minutes left.
- **Both date halves agree in sign.** Dec 9–12: 57 of 58 at 0.930. Dec 12–13: 28 of 28 at 0.931, but only 5 games.
- **Game-level count.** 20 games, 1 with a miss. If a game's legs move together, expected miss games are 2.2 and P(≤1) ≈ 0.35. If they are independent, expected is 5.2 and P(≤1) ≈ 0.03. The truth lies in between. Not significant once correlation is respected, and not independent of CLA-638.
- **Consistency with earlier work.** CLA-124 found Kalshi quotes NHL Tier-A cushion states at 99.8–99.9¢ and the empirical table loses to the ask. CLA-617 found the pregame-mid Poisson live re-price calibrated. The lead therefore lives only in the 85–95¢ band of late NHL states, which nothing has tested on fresh games.

**A2. Walk-forward time-to-expiry offset.** Per league × time-bucket, ridge 50, trained on Dec 9–11 (1,240 sides, 27 games), tested on Dec 12–13 (1,223 sides, 25 games).

| Arm | Test hit | Test mean p | Brier |
|---|---:|---:|---:|
| Mid | 0.922 | 0.917 | 0.07116 |
| Mid + time offset | 0.922 | — | 0.07184 |
| Δ (offset − mid) | | | **+0.00068 (SE 0.00092)**: null, wrong sign |

The fitted offsets flip sign between buckets (NBA first half −3.3, NHL second half +3.7). That is noise, not a step. The NHL late test slice went 42 of 42 at a 0.930 mid in 8 games: right direction, too small.

### 3.2 Where the expiry step does exist: the ask premium (A3, NBA candle grid)

These figures come from the Live-Game Model's frozen candle-grid grading (`forward/dec26_2026-12-26/tables.md`, "Combined 157"). They cover all prices, both sides, and exclude degenerate asks (≤ 0.01 or ≥ 0.99).

| NBA clock slice | rows | games | hit | mean ask | ask − hit (pp) |
|---|---:|---:|---:|---:|---:|
| Q1 | 87,731 | 137 | 0.490 | 0.497 | 0.7 |
| Q2 | 109,289 | 144 | 0.479 | 0.486 | 0.7 |
| Q3 | 65,557 | 143 | 0.470 | 0.478 | 0.8 |
| Q4 12:00–6:00 | 24,344 | 123 | 0.463 | 0.472 | 0.9 |
| Q4 6:00–3:00 | 11,573 | 120 | 0.453 | 0.462 | 0.9 |
| Q4 3:00–1:00 | 5,698 | 97 | 0.442 | 0.453 | 1.1 |
| **Q4 1:00–0:00** | 3,948 | 77 | 0.410 | 0.432 | **2.2** |
| ask ≥ 0.75 (all clock) | 94,292 | 157 | 0.892 | 0.890 | −0.2 |

**Reading.** The book is calibrated at the mid, and the half-spread is what steps up in the final minute. Taking the ask with under a minute left costs about 1.4 pp more than at any earlier clock point. That is the paper's "step-like in the last 10 minutes", compressed into our last minute, and it is a cost rather than an edge.

**Forward days only** (row-weighted from the per-day tables, ask ≥ 0.75): Dec 23 0.842 vs 0.889 (15 games), Dec 25 0.873 vs 0.891 (5), Dec 26 0.921 vs 0.892 (8). That is 0.871 vs 0.890 over 28 games, −1.9 pp. Day-to-day spread runs from −4.7 to +2.9, and the tables give no game-clustered SE for it.

**Why placed live legs still lose.** In-game ladder sides are calibrated at the ask on average. Yet placed in-game legs hit 0.846 against a 0.901 ask (CLA-635), and 0.842 at 90¢+ asks (CLA-644). The difference is selection. Placements chased asks that had already risen (+5.6¢ over the last pregame ask, CLA-641), and the ranking uses the live ask alone (`prewarm_pool.py:1046–1047`, `leg_rank_p` returns `side_ask` for `phase == "live"`).

### 3.3 Pregame "expiry" (A4): the last quote before tip is calibrated at every lead

Tracker legs, last mid 85–99.5¢, width ≤ 5¢, by minutes from that last quote to tip:

| Sport | ≤ 10 min | 10–30 min | 30–60 min | > 60 min |
|---|---|---|---|---|
| NBA | — | 0.910 vs 0.906, +0.3 (0.9), n 1,360 | 0.909 vs 0.905, +0.4 (0.6), n 2,453 | 0.917 vs 0.906, +1.1 (0.6), n 2,110 |
| NCAAB | 0.971 vs 0.911, n 35, 4 g | 0.908 vs 0.919, −1.1 (1.3), n 938 | 0.919 vs 0.917, +0.2 (0.6), n 3,542 | 0.937 vs 0.933, +0.5 (0.5), n 3,084 |
| NHL | — | 0.941 vs 0.894, n 68, 9 g | 0.900 vs 0.897, +0.2 (1.5), n 408 | 0.890 vs 0.898, −0.7 (1.7), n 456 |

There is no pre-tip step. This agrees with CLA-375 (mids at 6h or less within 0.6 pp; 12h+ tight 90–95¢ −1.4 pp, shadow) and CLA-558 (horizon Platt within 1 SE per sport). The tracker almost never quotes inside the final 10 minutes before tip, so that cell is too thin (35 legs) to say anything.

### 3.4 Leg-count markup vs in-play markup (reused, re-read for this verdict)

| Evidence | Estimate | Verdict |
|---|---|---|
| CLA-375 credit regression (339 tickets, date-clustered) | ln-multiple 0.244 (SE 0.042); **ln-legs 0.026 (SE 0.077)** | Leg count adds nothing once the multiple is fixed |
| CLA-558 per-sport walk-forward | ln n null in every sport; same-game share slope fails walk-forward | Family closed |
| CLA-641 within-day fill markup (147 fills, 12 days) | **+1.04 log per unit in-play share (SE 0.21)** | The live-state interaction is real and large |
| CLA-466 rungs above 25x | 0 of 473 won vs 3.38 implied; credit share 0.48–0.73 | Multiple, not leg count, drives the haircut |

**Dollar meaning.** At the observed average in-play share of 37%, credit falls by exp(−1.04 × 0.37) = 0.68. A $2.50 ticket posted at 100x pays about $170 instead of $250 when it hits. Removing in-play legs removes that drag. Leg count can then be chosen for hit probability alone.

### 3.5 Sharp-book freshness (A5): the 5-minute feed is fresh at fetch; the pool is the stale link

Per-book Odds API `last_update` age at the Dec 28 04:31 PT fetch:

| Sport | book × market rows | books | median age (min) | p90 (min) | max (min) | rows older than 30 min |
|---|---:|---:|---:|---:|---:|---:|
| NBA | 364 | 35 | 0.5 | 1.0 | 3.2 | 0 |
| NHL | 606 | 33 | 0.4 | 0.8 | 6.9 | 0 |
| NFL | 1,270 | 33 | 0.3 | 0.9 | 3.1 | 0 |
| NCAAF | 1,267 | 25 | 0.4 | 0.8 | 3.9 | 0 |

The feed itself is not the staleness risk. The risk sits downstream:
- `sharp_age_min` is one value per file: the cache mtime age, not the book update time (CLA-635; written at `prewarm_pool.py:765–860`).
- The prop sharp cache has been up to 720 minutes old (CLA-636).
- The pool is reused for up to its 15-minute loop interval.

A leg's real "sharp age" at submission is therefore (submission time − pool build) + (pool build − book `last_update`), and for props the prop cache's own age. Only that sum may decide whether book steam is trusted.

### 3.6 Steam and news (reused; these set the gate semantics)

| Input | Finding | Gate semantics |
|---|---|---|
| Kalshi steam (mid move since selection) | Absorbed by the current mid; walk-forward momentum offset null in NBA, NCAAB and NHL (CLA-635); the T−3h mid is off in the direction of the move (CLA-638) | Re-quote, then price at min(selection mid, current mid) (CLA-375) |
| Book steam not yet in the Kalshi mid | Unabsorbed ≥ 4¢ against the leg: −8% EV (CLA-640); book steam passes through one for one (CLA-113) | BLOCK, only with a real book stamp ≤ 10 min old |
| Injury/news label change | Priced; Kalshi lags ESPN by 10–20 min (CLA-114); news is a re-quote trigger (CLA-635 P3) | HOLD 20 min, then re-quote; leg player OUT → BLOCK; never boost a teammate |
| Quiet quote (no change > 90–120 min) | Losses concentrate in moved legs and one-sided books (CLA-607, 629, 637) | REQUOTE, never shift |
| Live tape | Stale tape (last play > 120 s or mismatch flag) costs −2.1 to −2.3 pts (CLA-638) | BLOCK on live-only tickets |

---

## 4. Gate specification (implementable)

### 4.1 Feature definitions

| Feature | Exact definition | Source |
|---|---|---|
| `lead_min` | `(start_utc − now_submit) / 60`, recomputed at submission | pool `start_utc`; verify with tape `status` when `start_source` contains "unreliable" |
| `in_play` | `lead_min ≤ 0` | derived |
| `mid_now`, `width` | `(side_ask + side_bid)/2` and `side_ask − side_bid` from the placer's own `refresh_leg` GET | Kalshi market GET (placer) |
| `mid_sel` | mid when the leg first entered the pool for this wave | pool snapshot that first contained the ticker |
| `quote_age_min` | `now_submit − quote_ts` of the refresh | placer refresh |
| `pool_age_min` | `now_submit − generated_pt` | pool header |
| `book_age_min` | `now_submit − min(last_update)` over the books used for the leg's sharp p | Odds API cache, joined per event and market (not `sharp_age_min`) |
| `prop_cache_age_min` | `now_submit − mtime(prop cache)` | prop cache file |
| `unabsorbed_steam` | `(book_p_now − book_p_sel) − (mid_now − mid_sel)`, both on the leg's side | Odds API devigged (power devig, CLA-188) |
| `news_age_min` | minutes since the latest ESPN status change for the leg's player, a same-team starter, or an NHL goalie | ESPN injuries / guardian archive |
| `tape_stale` | `last_play_age_s > 120 or score_mismatch_sb_vs_pbp` | live_state_v1 tape |
| `sec_remaining` | regulation seconds remaining | tape |
| `p_use` | `min(mid_sel, mid_now, model_p if present, 0.85 if in_play)` | derived |

### 4.2 Thresholds and verdict order

| Gate | Condition | Verdict | Evidence |
|---|---|---|---|
| G0 | non-core sport; NCAAB on a Kalshi ticket; YES prop not `*PROT`; `*PROT` YES ask < 0.96; player NO-ceiling trap | BLOCK | standing orders; CLA-635/296 |
| G1 | `in_play` on a pregame Kalshi ticket or a Dabble slip | BLOCK | CLA-641 (−4.1 pp, first 20 min −10.2); CLA-644; markup +1.04 log |
| G1 | `start_source` unreliable and `lead_min < 180` without tape confirmation of pre-game status | BLOCK | CLA-375, CLA-303 (+3h start trap) |
| G3 | `width > 0.05` or `bid < 0.30` | BLOCK | CLA-125, CLA-637 |
| G4 | `unabsorbed_steam ≤ −0.04` and `book_age_min ≤ 10` | BLOCK | CLA-640 |
| G4 | `book_age_min > 10` or `prop_cache_age_min > 60` | ignore book input (flag) | §3.5, CLA-636 |
| G5 | leg player OUT | BLOCK | CLA-114 |
| G5 | `news_age_min < 20` | HOLD, then REQUOTE | CLA-114, CLA-638 |
| G6 (live-only tickets) | `tape_stale` | BLOCK | CLA-638 |
| G6 (live-only tickets) | `0 < sec_remaining ≤ 60` | BLOCK | §3.2 (ask premium 2.2 pp) |
| G2 | `quote_age_min > 5`, `pool_age_min > 15`, or quote unchanged > 90 min | REQUOTE | CLA-607, 629, 637 |
| G7 (Dabble) | `p_use < 0.92` | BLOCK | CLA-466 |
| Boost | none | `boost = 0` | §3.1–3.6 |

Verdict precedence is BLOCK > HOLD > REQUOTE > ELIGIBLE. A REQUOTE leg is re-evaluated once on the fresh GET. If the re-quote moves `mid_now` by 2¢ or more against the leg, `p_use` follows it down; a rise is not credited.

### 4.3 Timeline for one pregame wave

```
T-hours   prewarm builds pool (GET only); record mid_sel, generated_pt, per-leg book last_update
T-90m     NHL: wait for goalie confirmations (~2:30 PM PT on NHL slates); NBA: last injury sweep
T-30..0   placer: refresh_leg GET for every leg  -> quote_age_min, mid_now, width
          recompute lead_min/in_play from start_utc (+ tape check when start_source unreliable)
          join Odds API stamps -> book_age_min; compute unabsorbed_steam
          news check -> news_age_min; HOLD legs re-enter after 20 min and a re-quote
          p_use = min(mid_sel, mid_now, model_p)
          apply G0..G7; build rungs only from ELIGIBLE legs; in-play share must be 0
          write immutable pre-bet snapshot including every gate row (never --skip-audit)
post      grade each shadow row (y, graded_ts); post-mortem attributes each miss to gate state
```

### 4.4 Pseudocode (core)

```python
def leg_verdict(leg, now, ticket_kind):
    lead = minutes(leg.start_utc, now)              # recomputed, never pool phase
    if ticket_kind in ("kalshi_pregame", "dabble") and lead <= 0: return BLOCK("G1_in_play")
    if "unreliable" in leg.start_source and lead < 180 and not tape_confirms_pregame(leg): return BLOCK("G1_unverified")
    q = refresh(leg)                                # placer's existing GET
    if q.ask - q.bid > 0.05 or q.bid < 0.30: return BLOCK("G3")
    if leg.book_age_min is not None and leg.book_age_min <= 10:
        if (leg.book_p_now - leg.book_p_sel) - (q.mid - leg.mid_sel) <= -0.04: return BLOCK("G4")
    if news_age(leg) < 20: return HOLD("G5")
    p_use = min(leg.mid_sel, q.mid, leg.model_p or 1.0)
    if ticket_kind == "dabble" and p_use < 0.92: return BLOCK("G7")
    return ELIGIBLE(p_use, boost=0.0)
```

The full prototype is `CLA-651_scripts/cla651_verdict_gate.py` (stdlib only, unexecuted, shadow output to stdout, no API calls).

### 4.5 Impact by leg class

| Leg class | What changes | Expected effect on leg hit probability |
|---|---|---|
| Protected star floors (`*PROT` YES) | Ask ≥ 0.96 stays the eligibility rule. G1 and G5 apply. Projected minutes never move along a tracker path (CLA-638), so news is the only intraday risk. | Removes the in-play and news-window misses. The under-96¢ shortfall (−6 pp) is handled by G0, not by timing. |
| Right-tail breakouts | Not boosted by steam or news. Creator-out leads stay shadow (CLA-608/609). | No change; no live input carries accuracy. |
| Independent extreme tail-total/spread NO boosters | Over-tail discordance between open and close ≈ 0 (CLA-558), so boosters are horizon-neutral. Count boosters on fresh `p_use` (CLA-636). G4 blocks a booster when an unabsorbed book total move goes against it. | Keeps the CLA-636 fresh-count gain; no horizon offset. |
| Dabble 16 | Pregame only (G1). `p_use ≥ 0.92` (G7). NHL slips wait for goalie reports. Same-team NHL NO-points cap of 2 (CLA-642). | Moves the slip toward CLA-466's leg-level fix; in-game legs never enter. |
| Combo multiplier efficiency | In-play share 0 removes the +1.04 log markup. Leg count is free once the multiple is fixed. | ≈ +47% credit (1/0.68) on tickets that would have carried 37% in-play legs. |
| Pre-bet audit | Each gate row goes into the immutable pre-bet snapshot. | The audit can show *why* each leg was eligible. |
| Post-mortem | Each miss is tagged with gate state (lead, news age, book age, quote age). | Separates process misses (gate would have blocked) from price misses. |

---

## 5. Shadow-output schema (`shadow_cla651_<YYYYMMDDTHHMM>.jsonl`, one row per leg per evaluation)

| Field | Type | Meaning |
|---|---|---|
| `gate_version` | str | `cla651_v1` |
| `ts_eval` | ISO UTC | evaluation time (submission time in replay) |
| `ticket_kind` | enum | `kalshi_pregame`, `kalshi_live`, `dabble` |
| `ticker`, `side`, `sport`, `game_key`, `series`, `player`, `is_prop` | str/bool | leg identity |
| `start_utc`, `start_source`, `lead_min`, `in_play` | str/float/bool | recomputed phase |
| `ask`, `bid`, `width`, `mid_now`, `mid_sel`, `model_p`, `p_use` | float | prices and the probability used |
| `quote_age_min`, `pool_age_min`, `book_age_min`, `news_age_min` | float/null | freshness |
| `unabsorbed_steam` | float/null | book move minus Kalshi move, side-signed |
| `tape_stale`, `sec_remaining` | bool/float/null | live-only tickets |
| `verdict` | enum | `BLOCK`, `HOLD`, `REQUOTE`, `ELIGIBLE` |
| `block`, `hold`, `requote`, `flags` | list[str] | gate codes (G0–G7) |
| `boost` | float | always 0.0 under this verdict |
| `y`, `graded_ts` | int/null, ISO | filled after settlement by the grader |

---

## 6. Promotion criteria (unchanged house rules, made specific)

No gate or lead from this brief enters live placement, Dabble selection or live model code until Blaine has seen it and said yes. To be promotable:

1. **Pre-registration.** Freeze `cla651_v1` thresholds and the S651-1 definition before any forward game is graded. Count every variant in the multiple-testing ledger.
2. **Process gates (G1, G2/G4 stamps, G6 final minute).** These are standing-order hygiene with no probability claim. Shadow them for at least 7 slates. Report how many legs each gate would have blocked and the forward hit rate of the blocked set versus the kept set (game-clustered). Recommend them to Blaine when the blocked set's forward residual against `p_use` is ≤ 0 with 30+ games.
3. **Any probability-changing rule (S651-1, any time-to-expiry offset).**
   - Forward, real-ask, fee-inclusive.
   - Game-clustered t ≥ 3.0 on at least 30 games and 150 first-observation legs per (rule × series) cell, out of sample.
   - Brier and log loss intervals entirely below the ask (`LIVE_LEG_STATUS.md`).
   - Holm-adjusted across the ledger, with one untouched holdout window.
   - Paper-tested on single contracts first.
4. **Data prerequisite for S651-1.** A readable in-game NHL ladder export after Dec 13. The candle-grid rows exist only as `.jsonl.gz`, which this runner cannot read. Until that export exists, S651-1 cannot be tested and stays shadow.

---

## 7. Multiple-testing ledger (this brief)

| Pass | Looks | Best raw z | Valid? | Holm outcome (78 looks, first threshold z ≈ 3.4) |
|---|---:|---|---|---|
| A1 time buckets × {mid, ask} | 8 | −1.5 (ask, first half) | yes | fail |
| A1b league/band/market × time | 25 | 4.8 (NHL late, cluster SE) / 3.9 (95–98¢ mid-game) | **no**: degenerate SE, ≤ 1 miss game | fail |
| A1c NHL market/half splits | 13 | — (exact counts) | — | fail |
| A1d game-level counts | 6 | NHL late P ≈ 0.03–0.35 | yes | fail |
| A2 walk-forward offset | 1 | ΔBrier +0.00068 (SE 0.00092) | yes | fail (wrong sign) |
| A3 candle-grid table reads | 11 | descriptive | — | n/a |
| A4 pregame lead buckets | 10 | +1.8 (NBA > 60 min) | yes | fail |
| A5 book age | 4 | descriptive | — | n/a |
| **Total** | **78** | | | **0 promotions** |

Register: **S651-1** (NHL in-game, regulation ≤ 10 min left, side mid 0.85–0.98, both markets). Hypothesis: the mid under-states the hit rate. It is shadow only, cannot be placed, and is UNMODELED.

---

## 8. Limitations

- In-game Kalshi quotes readable by jq cover only Dec 9–13 (about 50 NBA/NHL games: 24 NBA and 26 NHL in the first-half bucket). There are no in-game prop quotes, and no NFL, NCAAF or MLB in-game ladders.
- The NBA candle-grid figures are someone else's frozen graded tables. I could not re-cut them by price band × clock because the row files are gzipped.
- A3 mixes all prices. The final-minute ask premium for 85%+ sides alone is not separately measured.
- The odds-cache freshness check is a single fetch, Dec 28 04:31 PT, 6–15 h before most starts. Book stamps near tip, when lines move fastest, were not available.
- Pregame horizon results reuse tracker legs, which over-represent NBA and NCAAB. NHL pregame cells are thin.

## 9. Reproduction

Run from `research/claude_architect/reports/` with the jq bodies in `CLA-651_scripts/README.md`; check values are listed there. No pass needs network, SQLite or credentials.

## 10. Bottom line for the next Kalshi ticket or Dabble slip

- Keep every leg pregame, re-checked at submission rather than at pool build.
- Use the current Kalshi mid, never a risen one.
- Treat book steam as a veto only when it carries a book timestamp under 10 minutes old.
- Hold 20 minutes after news.
- Keep `*PROT` YES at 96¢ or higher.
- Don't expect any live or sharp input to raise a leg's probability; on our data none does.
