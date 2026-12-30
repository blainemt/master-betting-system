# CLA-869 — Live and sharp-market integration: follow-through on CLA-807 (CLA-765 / CLA-738 failure modes), pass 3

Claude Architect, worker 7 · 2026-12-30, 1:00 to about 1:35 AM PT · research, spec and prototype only. No bets, no RFQs, no production edits, no daemon restarts, no commits. The Dec 27 research-only hold applies.

**Where CLA-807 left this topic.** CLA-807 showed that same-player co-misses are real (37 against 17.3 expected, walk-forward) and that they happen when a player **loses minutes** (9 of 21 co-misses with an 8+ minute shortfall, against 1.4 expected). It concluded that "nothing pre-game predicts it": pre-game minutes volatility did not separate the cells. It proposed an in-game shadow note, `L6_minutes_pace_deficit` (≥ 4 minutes behind pro-rated mean), but could not test it because no live box feed was joined. It retired W3 UNSTACK and declared ticket probability haircut-only.

**What this pass adds.** It tests the two things CLA-807 could not:
1. **Pre-game sharp-book steam as a selector.** I joined every NBA YES family-leg in CLA-807's panel to the DraftKings open and close spread and total (ESPN `pickcenter`). I also joined the placement-time Kalshi steam, quote age, lead time and teammate-news fields from `l765.jsonl`.
2. **The in-game L6 hook, on history.** I rebuilt each player's on-court minutes at halftime from the play-by-play substitution stream (CLA-033 `pq_2026_27.jsonl`). The rebuild matches box minutes to 0.35 min mean absolute error (437 of 444 within 2 min). Then I scored legs still alive at halftime.

The mirror side (NO ceilings on the same players and teams) is tested for both.

**Holdout.** Leg outcomes come only from games Dec 3–26 (`l765.jsonl`, `pg807.jsonl`). Box, line and play-by-play data stop at Dec 25 local time. The minutes-persistence slope used in the walk-forward leg model is fitted on **Oct 20 – Nov 30 games only**. No Dec 27+ outcome, settlement or fill was opened.

**Method.** `python3` was refused in this runner, so every number comes from inline one-line `jq` programs over files on disk. Programs and outputs are in `CLA-869_scripts/README.md`.
- Leg probability `p` = placer mid (`pv`, as in CLA-807) minus the walk-forward class haircut (Σ(pv − y)/(n + 50) by class on earlier dates, applied only when positive).
- SEs are clustered by game.
- NCAAB is excluded (no YES-prop rows).
- Stakes are in dollars.

---

## 1. Executive summary

1. **A sharp-book spread move against the player's team is the first pre-game signal on this failure mode (§3).** It is not yet significant.
   - On 109 NBA YES family-legs (17 games) whose team's DraftKings spread moved **≥ 2.0 points against the team between open and close**, legs hit **72.5% against 84.6%** at the walk-forward price. That is −12.1 pp, game-clustered z −1.73, with 30 misses against 16.7 expected.
   - Moves of 1 to 2 points, moves toward the team and flat lines are all null: +0.4, −0.3 and +2.8 pp.
   - The same cell carries the co-miss: **6 co-misses against 1.7** expected, on 26 multi-family player-games.
   - **The Kalshi mid did not absorb it.** Kalshi 60-minute steam was flat (|Δ| < 1¢) on 55 of the 56 spread-against legs that had a steam reading. Our teammate-news flag was null overall (86.0% against 85.6%).
2. **The spread-against effect is concentrated, but it keeps its direction when any single game is dropped (§3.2).**
   - Leave-one-game-out gives a residual of −10.8 to −13.6 pp and z from −1.47 to −1.84.
   - Dec 21 DEN–LAC (a 38-point loss, 9 of 16 legs missed) and Dec 25 OKC–MIN (a 7-point move, which looks like a star-out news event) carry most of it.
   - Without blowouts: 77.2% against 84.0% (57 legs).
   - Proposed as a **shadow hold, S869-1**: re-quote plus a forced injury refresh. It is not a block.
3. **Minutes deficits persist (§4.1).**
   - On 4,203 player-games with a prior mean of at least 15 minutes, the second-half deficit regresses on the first-half deficit with **slope 0.51** (correlation 0.34). The Oct–Nov no-foul fit gives 0.52 on 1,912 games.
   - A first-half deficit of 4+ minutes **without foul trouble** carries into the second half: mean −3.9 min, and 49% of these players are still 4+ minutes short.
   - **Foul-trouble deficits recover.** With 3+ first-half fouls, the second-half deficit is −0.3. L6 must exempt foul trouble.
4. **L6 is strongly predictive on legs still alive at half (§4.2).**
   - Take NBA PTS/REB/AST/PRA YES family-legs not yet cleared at halftime whose player was **4+ minutes behind b10/2 with fewer than 3 fouls**. They hit **9 of 23 (39.1%)**.
   - A full-minutes Poisson model says 76.4%. The persistence-adjusted model (Oct–Nov slope) says 68.0%. The Brier gain from the adjustment is game-clustered z 2.31 in that cell.
   - \*PROT floors in the same state: 6 of 15 (40%).
   - On legs at flat minutes the adjustment does nothing (z −1.0). A positive deficit (the player is ahead of his minutes) must not raise λ: the adjustment hurts there (z −1.5). So L6 is **one-sided**.
5. **The mirror holds for L6 but not for the spread (§5).**
   - NO ceilings on players with a no-foul first-half deficit of 4+ minutes hit **29 of 30 (96.7%) against 81.8%** at price. Alive at half: 18 of 19 against 83.9% (z 1.73 / 1.91).
   - NO ceilings on spread-against teams are null: 84.8% against 85.6%. A team-level bad move hurts YES floors without helping NO ceilings.
6. **Timing alone is not a failure source on these placed YES legs (§3.1).**
   - By lead time: > 180 min 85.4% against 85.5%; ≤ 180 min 84.9% against 85.0%.
   - Kalshi steam of 2¢ or more is rare on placed YES legs: 13 of 459 have a reading.
   - The staleness that matters is the **book line and the injury feed**, not the Kalshi quote age.
7. **Pre-game blowout risk (|spread| ≥ 8) moves co-misses but not marginals.**
   - Co-misses: 12 against 5.1, against 7 against 4.7 for smaller spreads.
   - Leg misses: 53 against 47.3 (z −0.72); split by side, favourites +1.3 pp and underdogs −5.4 pp, both under z 1.
   - Per CLA-807 §2.3, coupling at fixed marginals is neutral-to-positive for an all-hit ticket. **No |spread| rule.**
8. **Promotion: none.**
   - This pass ran 77 looks, **567 cumulative** across CLA-650/674/708/738/765/807/869. The Holm bar is p < 8.8e-5 (z ≈ 3.75).
   - The best results are the L6 Brier gain (z 2.31) and the spread-against residual (z −1.73 to −1.84). Both stay shadow.

---

## 2. Data and joins

| File (in `CLA-869_scripts/`) | Rows | Content |
|---|---:|---|
| `g869.jsonl` | 346 | NBA 2026-27 games from `data/raw/nba_v2/summary/*.json`: home/away, final score, DraftKings open and close home spread (`spo`/`spc`) and total (`too`/`toc`) |
| `j869.jsonl` | 693 | CLA-807 NBA player-game entities (`pg807`) joined to CLA-058 `pg2` (date + Kalshi team + initial + surname, with suffixes dropped), to `g869` and to halftime fields. 444 joined; the rest are mostly Dec 26 (not in `pg2`) |
| `ph869.jsonl` | 5,221 | every `pg2` player-game with a `pq_2026_27` substitution record: full and first-half minutes rebuilt from substitutions, first-half PTS/REB/AST/PF, b10, sd10, prior per-game means `mp`/`mr`/`ma`, final team margin |
| `legs869.jsonl` | 760 | one row per joined entity × family (CLA-807 safest rung, contract-first), with team-side spread and total open/close, final margin, halftime fields, and l765 placement fields (`lead`, Kalshi steam `kst` = mnow − m60, `age`, `tmN`, `tmK`, `live020`) |
| `no869.jsonl` | 1,118 | contract-first NBA `PROP_CEILING_NO` legs from `l765`, joined the same way (mirror test) |

**Minutes rebuild.** On-court seconds come from sorted substitution events. A first event that is a sub-out means the player started on court. Ties sort outs before ins. Full games end at max(2,880 s, last action). Against box minutes: mean |error| 0.35 min, 437 of 444 within 2 min. This is the in-game feed L6 needs, and it is already proven on ESPN play-by-play.

**Team-side spread.** `tsp` is the spread from the player's team's view (negative = favourite). The move is `tsp_close − tsp_open`, so a positive move means the market turned against the team.

**Caveat.** ESPN's "close" is DraftKings' last pre-game line. A post-tip contamination like CLA-029's bowl case was not observed here but was not audited either. For the shadow rule the live source is the Odds API 5-minute feed (§6), not ESPN.

---

## 3. Sharp-book steam × the co-miss failure mode

### 3.1 Leg level (760 NBA YES family-legs, 67 games)

| Cell | Legs | Games | Hit % | WF p % | Misses obs / exp | z (game) |
|---|---:|---:|---:|---:|---|---:|
| All | 760 | 67 | 85.3 | 85.1 | 112 / 112.9 | 0.08 |
| **Spread moved ≥ 2 against the team** | 109 | 17 | **72.5** | 84.6 | **30 / 16.7** | **−1.73** |
| — placed > 180 min before start | 42 | 7 | 71.4 | 85.9 | 12 / 5.9 | −1.42 |
| — placed ≤ 180 min before start | 67 | 14 | 73.1 | 83.9 | 18 / 10.8 | −1.57 |
| — \*PROT YES | 47 | 5 | 70.2 | 84.8 | 14 / 7.2 | −1.05 |
| — standard YES | 62 | 13 | 74.2 | 84.5 | 16 / 9.6 | −1.39 |
| — Kalshi 60-min steam > −1¢ (not absorbed) | 55 | 13 | 72.7 | 84.4 | 15 / 8.6 | −1.51 |
| Spread moved 1 to 2 against | 104 | 22 | 86.5 | 86.1 | 14 / 14.5 | 0.15 |
| Spread moved ≥ 2 toward the team | 125 | 20 | 84.0 | 84.3 | 20 / 19.6 | −0.11 |
| Spread flat (\|move\| < 2) | 526 | 47 | 88.2 | 85.4 | 62 / 76.5 | 1.68 |
| \|close spread\| ≥ 8 | 313 | 21 | 83.1 | 84.9 | 53 / 47.3 | −0.72 |
| — favourite by 8+ / underdog by 8+ | 167 / 146 | 21 / 18 | 86.2 / 79.5 | 84.9 / 84.9 | 23/25.3 · 30/22.0 | 0.48 / −0.99 |
| Total moved ≥ 3 down / up | 140 / 178 | 15 / 16 | 81.4 / 86.5 | 85.6 / 85.0 | 26/20.2 · 24/26.7 | −1.10 / 0.63 |
| Kalshi steam ≤ −2¢ / ≥ +2¢ (60 min) | 5 / 8 | 4 / 5 | 60 / 87.5 | 81.8 / 82.6 | – | – |
| Teammate news flag (`tmN` > 0) | 278 | 43 | 86.0 | 85.6 | 39 / 39.9 | 0.13 |
| Lead > 180 min / 0–180 / in play | 323 / 418 / 19 | 26 / 53 / 9 | 85.4 / 84.9 / 89.5 | 85.5 / 85.0 / 83.6 | – | −0.02 / −0.01 / 1.22 |
| Realized \|margin\| ≥ 15 (post-game) | 227 | 19 | 81.5 | 85.7 | 42 / 32.5 | −1.44 |

**Reading.**
- The only pre-game cell with a material residual is the **spread moved against the team**. It appears whether the leg was placed early or late, on both \*PROT and standard YES, and where Kalshi steam stayed flat.
- So this is information the Kalshi prop mid did not carry at placement.
- The total move (down 3+) points the same way but weakly. That agrees with CLA-686: DK totals against props are null.

### 3.2 Robustness of the spread-against cell

| Check | Result |
|---|---|
| By date half | Dec 3–17: 35 legs, 9 games, 80.0% against 85.0. Dec 18–26: 74 legs, 8 games, 68.9% against 84.5 |
| Leave-one-game-out (17 games) | residual −10.8 to −13.6 pp; z −1.47 (drop OKC–MIN) to −1.84 (drop LAC–MIA) |
| Realized blowout split | \|margin\| ≥ 15: 52 legs, 67.3% against 85.3. Otherwise: 57 legs, 77.2% against 84.0 |
| Largest games | Dec 21 DEN–LAC (move +2, lost by 38): 9 of 16 missed against 2.6. Dec 25 OKC–MIN (move +7, from −3.5 to +3.5): 5 of 12 against 2.2. Dec 18 HOU–MEM (lost by 27): 4 of 11 against 1.6 |

**Reading.**
- The direction is stable, but one or two games carry the size, and 17 games is far below the bar.
- The mechanism matches CLA-807 §3. A spread moving 2+ against a team before tip means one of two things: news the prop ladder did not price (OKC–MIN, a 7-point swing, a star-absence-sized move), or a sharp read of a lopsided script. Both cost minutes, and lost minutes are what break floors and cause co-misses.
- Because lost minutes break floors, the rule belongs in the **pre-placement staleness check**. It is not a probability offset.

### 3.3 Co-miss by game line (multi-family player-games, 195, 45 games)

| Cell | Player-games | Games | Co-miss obs / exp | Misses obs / exp |
|---|---:|---:|---|---|
| All | 195 | 45 | 19 / 9.8 | 84 / 77.9 |
| \|spread\| ≥ 8 | 89 | 15 | 12 / 5.1 | 44 / 37.9 |
| \|spread\| < 8 | 106 | 30 | 7 / 4.7 | 40 / 40.0 |
| **Spread moved ≥ 2 against** | 26 | 10 | **6 / 1.7** | **27 / 12.0** |
| Spread moved ≥ 2 toward | 33 | 12 | 4 / 1.8 | 15 / 13.9 |
| Spread flat | 136 | 32 | 9 / 6.3 | 42 / 52.0 |
| Total moved ≥ 3 down | 27 | 8 | 5 / 1.6 | 19 / 11.6 |
| Starters / bench | 169 / 26 | 45 / 15 | 16 / 8.3 · 3 / 1.5 | 69 / 66.9 · 15 / 11.0 |
| Realized \|margin\| ≥ 15 | 55 | 13 | 9 / 2.8 | 34 / 22.3 |

**Reading.**
- Big spreads raise co-misses with no marginal shortfall. At fixed marginals that is coupling, which CLA-807 showed is neutral-to-helpful for an all-must-hit ticket.
- Spread-against raises **both**. That is a marginal problem, and it is the one worth gating.

---

## 4. In-game state: L6 minutes pace, tested on history

### 4.1 Persistence (all player-games, b10 ≥ 15)

d1 = first-half minutes − b10/2. d2 = second-half minutes − b10/2.

| d1 cell | Player-games | Mean d1 | Mean d2 | P(d2 ≤ −4) | P(full-game shortfall ≥ 8) |
|---|---:|---:|---:|---:|---:|
| ≤ −6 | 126 | −7.9 | −4.1 | 51.6% | 69.0% |
| −6 to −4 | 177 | −4.8 | −2.9 | 41.8% | 45.8% |
| −4 to −2 | 439 | −2.8 | −1.6 | 26.7% | 20.0% |
| −2 to +2 | 2,480 | 0.1 | −0.2 | 16.9% | 4.3% |
| ≥ +2 | 981 | 3.7 | 1.7 | 9.3% | 0.1% |
| ≤ −4, **3+ first-half fouls** | 41 | −5.7 | **−0.3** | 24.4% | 26.8% |
| ≤ −4, fewer than 3 fouls | 262 | −6.1 | **−3.9** | 49.2% | 59.9% |
| ≤ −4, realized \|margin\| ≥ 15 | 95 | −6.7 | −2.9 | 43.2% | 56.8% |
| ≤ −4, closer games | 208 | −5.8 | −3.6 | 47.1% | 54.8% |

OLS slope of d2 on d1 is 0.514 (n 4,203, correlation 0.339). The Oct–Nov no-foul fit is 0.523 (n 1,912) and is used out of sample below.

**Reading.**
- About half of a first-half minutes shortfall persists. The exception is foul trouble: those players are held out and then return.
- Blowout and close games persist alike, so this is not only garbage time. It agrees with CLA-683's finding that the live shortfall sits in close states.

### 4.2 Legs alive at halftime (NBA PTS/REB/AST/PRA YES family-legs)

"Alive" means the first-half stat is below the threshold (threshold = the ticker's last segment).

Models:
- **M0**: Poisson with λ = (prior per-game mean ÷ b10) × b10/2. PTS and PRA use 2-unit events.
- **M1**: M0 with second-half minutes = max(0, b10/2 + 0.523·d1), and no adjustment when first-half fouls ≥ 3.

| Cell | Legs | Games | Hit % | M0 % | M1 % | Brier M0 | Brier M1 | ΔBrier z (game) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| All alive | 290 | 61 | 67.9 | 77.7 | 77.6 | 0.1967 | 0.1949 | 0.63 |
| **d1 ≤ −4, fewer than 3 fouls** | 23 | 15 | **39.1** | 76.4 | 68.0 | 0.3854 | 0.3252 | **2.31** |
| d1 ≤ −4, 3+ fouls | 7 | 4 | 71.4 | 57.2 | 57.2 | 0.2147 | 0.2147 | – |
| d1 −4 to −2 | 29 | 22 | 58.6 | 79.3 | 75.8 | 0.3193 | 0.3124 | 0.85 |
| d1 −2 to +2 | 187 | 57 | 74.3 | 79.6 | 79.8 | 0.1583 | 0.1593 | −1.00 |
| d1 ≥ +2 | 44 | 28 | 61.4 | 72.5 | 77.3 | 0.1779 | 0.1973 | −1.50 |
| \*PROT YES, alive | 106 | 12 | 67.0 | 74.1 | 74.3 | 0.2052 | 0.2049 | 0.05 |
| \*PROT YES, d1 ≤ −4 | 15 | 6 | 40.0 | 62.7 | 58.9 | 0.4121 | 0.3796 | 1.72 |

**Reading.**
- An alive YES leg whose player is 4+ minutes behind at half, without foul trouble, hits about 40%. Full-minutes extrapolation says 76%, and even the persistence-adjusted model is 29 pp too high.
- Both models run hot on all alive legs (77.7 against 67.9). Alive-at-half legs are slow starters, and a pregame-rate Poisson ignores that selection. **Do not use M0/M1 as a live probability.** They show direction only.
- What a live gate needs is the comparison with the **live Kalshi mid** at the same moment, and that was not on disk for these legs (CLA-683 `live683` has 156 rows with no minutes field). This is why L6 stays a hold candidate (§8, P8).
- A positive d1 must not raise λ: M1 loses Brier there. L6 is one-sided by design.

---

## 5. Mirror side: NBA NO ceilings (`no869.jsonl`, price = placer mid)

| Cell | Legs | Games | Hit % | Price % | z (game) |
|---|---:|---:|---:|---:|---:|
| All NO ceilings | 1,009 | 67 | 89.1 | 86.7 | 1.67 |
| Spread moved ≥ 2 against | 132 | 18 | 84.8 | 85.6 | −0.30 |
| Spread flat | 714 | 47 | 89.9 | 87.9 | 1.45 |
| **First-half deficit ≥ 4, fewer than 3 fouls** | 30 | 13 | **96.7** | 81.8 | 1.73 |
| — alive at half (first-half stat below threshold) | 19 | 10 | 94.7 | 83.9 | 1.91 |
| First-half flat minutes | 612 | 64 | 89.1 | 86.9 | 1.23 |
| Realized \|margin\| ≥ 15 | 278 | 19 | 90.6 | 85.9 | 1.44 |

**Reading.**
- L6 mirrors as expected: lost minutes protect a ceiling, +12.5 pp above the NO class baseline of +2.4.
- In the standing rules this is a **ranking note** for in-play NO ceilings (`L6M_ceiling_helped`). It never raises p and is never a reason to add a tighter rung.
- The spread-against signal does **not** mirror. The ceilings on those teams were priced fine, so S869-1 applies to YES legs only.

---

## 6. Prototype spec: `cla869.live_leg.v3` (extends `cla807.live_leg.v2`)

### 6.1 New feature definitions (exact)

| Feature | Definition | Source and staleness check |
|---|---|---|
| `book_spread_team_open` | first line in the Odds API 5-minute feed for the event, from the player's team's view (negative = favourite); median of ≥ 2 books (CLA-775: one-book opens are unreliable) | Odds API history; null if fewer than 2 books |
| `book_spread_team_now` | the same at evaluation time | Odds API 5-minute feed; **NOT_EVALUATED if the book line is older than 10 min** (NBA/NHL/NCAAB) or 15 min (NFL/NCAAF/MLB). Line age is the book `last_update`, not the cache file's mtime (CLA-635 defect) |
| `book_spread_move` | now − open (positive = against the team) | – |
| `book_total_move` | total now − open | logged only |
| `spread_news_match` | true if the injury feed shows a team Out/Doubtful change since the open | ESPN/injury feed, age ≤ 10 min (L1) |
| `minutes_so_far` | on-court seconds ÷ 60 from the substitution stream, using the §2 rebuild rule | play-by-play feed; **NOT_EVALUATED if the feed is older than 120 s or the game clock has not advanced in 3 min of real time while live** (CLA-626 stale-box trap) |
| `elapsed_game_min` | 48 − remaining regulation minutes (NBA) | same feed |
| `min_pace_deficit` | minutes_so_far − b10 × elapsed_game_min / 48 | b10 = prior 10-game minutes mean, strictly before the game |
| `pf_so_far` | personal fouls | same feed |
| `foul_exempt` | pf ≥ 3 before half, ≥ 4 in Q3, ≥ 5 in Q4 | – |
| `stat_so_far`, `need` | current stat and threshold − stat | same feed; the threshold is the ticker's last segment |

### 6.2 Rules (all shadow; precedence BLOCK > REPLACE > REQUOTE > PASS, unchanged)

| Code | Applies to | Condition | Action now (shadow) | Action if promoted |
|---|---|---|---|---|
| **S869-1** | NBA YES player props (\*PROT and standard), pregame, at pool build **and** at submit | `book_spread_move` ≥ +2.0 | hold `S869_SPREAD_AGAINST`: REQUOTE, force an injury refresh (L1/L2), log `spread_news_match` | REQUOTE, then switch player (never a tighter rung) unless the requoted mid has fallen ≥ 3¢ (the news was absorbed) |
| S869-1n | the same, line stale or fewer than 2 books | – | `NOT_EVALUATED` (never PASS) | – |
| **L6 v2** | in-play YES legs, NBA | `min_pace_deficit` ≤ −4, not `foul_exempt`, `need` > 0 | hold `L6_minutes_pace_deficit` (in-play adds are already blocked for the first 20 min and \*PROT in play is shadow-only) | BLOCK in-play adds |
| L6 foul | the same with `foul_exempt` | – | note `L6_FOUL_EXEMPT` | – |
| L6M | in-play NO ceilings, NBA | the same as L6 v2 | note `L6M_ceiling_helped` (rank only; never raises p) | rank boost among equal-mid ceilings |
| L6+ | any leg with a positive deficit | – | **no action** (one-sided) | – |

The rules are NBA-only by evidence. For NFL, NHL, MLB, NCAAF and NCAAB, log the S869-1 fields as telemetry with no hold; there is no tested analogue yet. MLB's analogue would be a starter pitch-count deficit, and NHL's TOI pace. Both are in the open questions (§10).

### 6.3 Pseudocode

```
legs = cla807_live_leg_v2(pool, ctx)                               # existing v2 checks
for leg in legs:
    ln = odds_feed.game_line(leg.event)                            # 5-min Odds API feed, GET-only
    if leg.sport == "nba" and leg.side == "Y" and not leg.in_play:
        if ln is None or ln.n_books_open < 2 or ln.age_min > 10:
            leg.notes.append("S869_NOT_EVALUATED")
        else:
            mv = ln.team_spread_now(leg.team) - ln.team_spread_open(leg.team)
            leg.live869.book_spread_move = mv
            if mv >= 2.0:
                leg.holds.append("S869_SPREAD_AGAINST")             # REQUOTE + injury refresh
                leg.live869.spread_news_match = injury_feed.team_change_since(leg.team, ln.open_ts)
    if leg.in_play and leg.sport == "nba":
        bx = pbp_feed.player(leg.event, leg.player)
        if bx is None or bx.age_s > 120 or bx.clock_frozen_3min:
            leg.notes.append("L6_NOT_EVALUATED"); continue
        d = bx.minutes - leg.b10 * bx.elapsed_min / 48
        exempt = bx.pf >= {1: 3, 2: 3, 3: 4, 4: 5}[bx.period]
        if d <= -4 and bx.need > 0:
            if exempt: leg.notes.append("L6_FOUL_EXEMPT")
            elif leg.side == "Y": leg.holds.append("L6_minutes_pace_deficit")
            elif leg.cls == "PROP_CEILING_NO": leg.notes.append("L6M_ceiling_helped")
decision = precedence(leg)                                         # holds never downgrade REPLACE
write_immutable_snapshot(legs, ctx)                                # before any order
```

### 6.4 Shadow output schema (added beside `live807`)

```
"live869": {"schema": "cla869.live_leg.v3",
            "book_spread_team_open": float|null, "book_spread_team_now": float|null,
            "book_spread_move": float|null, "book_total_move": float|null,
            "book_n_open": int|null, "book_line_age_min": float|null,
            "spread_news_match": bool|null,
            "minutes_so_far": float|null, "elapsed_game_min": float|null, "b10": float|null,
            "min_pace_deficit": float|null, "pf_so_far": int|null, "foul_exempt": bool|null,
            "stat_so_far": float|null, "need": float|null, "pbp_age_s": float|null,
            "live_mid_at_eval": float|null,
            "s869_state": "FIRE"|"CLEAR"|"NOT_EVALUATED",
            "l6_state": "FIRE"|"FOUL_EXEMPT"|"CLEAR"|"NOT_EVALUATED",
            "decision": "BLOCK"|"REPLACE"|"REQUOTE"|"PASS",
            "holds": [str], "notes": [str],
            "y": int|null}
```

`live_mid_at_eval` is the field the P8 test needs. Without it L6 can never be promoted, so the shadow writer must record it on every in-play evaluation. `y` is null until settlement.

Ticket rows (`cla807.wave_audit.v3`) add `n_s869` (YES legs with S869-1 firing) and `n_l6` (legs with an L6 hold). Neither changes `decision` or `p_ticket_hc`.

### 6.5 Executed replay of the rules on history

- S869-1 would have fired on 109 of 760 joined NBA YES family-legs (14.3%), in 17 of 67 games.
- L6 v2 at halftime would have fired on 23 of 290 alive legs (7.9%). Another 7 alive legs had d1 ≤ −4 but were foul-exempt.
- These are the cells in §3.1 and §4.2. They are not a separate stage file, because the rules are one comparison each.

---

## 7. Impact on winning each parlay leg

| Lane | Effect |
|---|---|
| Protected star floors (\*PROT YES) | R96 (≥ 96¢) stays the only rescuing rule. S869-1 adds a pre-submit check that the team's book spread has not turned 2+ against since the open; \*PROT legs in that cell hit 70.2% against 84.8%, on only 5 games. If it fires, re-quote and refresh injuries; if promoted, **switch player**, never a tighter rung on the same player. Protected Picks stay on every ticket. |
| Right-tail breakouts | L6 is the in-game reason a breakout fails: lost minutes persist at slope 0.52. Foul trouble is the exception, so a star in early foul trouble is not a dead breakout. |
| Independent tail-total / spread boosters | Unchanged: tail-total NO first. The total move was weak (−4.2 pp on YES props, z −1.1) and was not tested on totals here. Mixing a spread-against team's YES props with a "team loses big" booster would correlate; the CLA-718/807 coupling note applies. |
| Dabble 16-leg accuracy | Add an S869-1 flag to the D2 finalize check. On NBA slates, a YES leg whose team's spread moved 2+ against since the build is flagged for Blaine to swap, keeping exactly 16 legs and one leg per player. On NHL slates, finalize after the ~2:30 PM PT goalie and injury reports as before. |
| Combo multiplier efficiency | Spread-against legs still quote at the pre-move prop mid (the Kalshi steam was flat), so they look cheap and raise the posted multiplier. That is the trap: the multiplier gain is paid for in hit rate. |
| Pre-bet audit | The immutable snapshot records `book_spread_move`, `book_line_age_min`, `s869_state`. If the line is stale, the audit shows NOT_EVALUATED, never PASS. |
| Post-mortem | For every miss, record `l6_state` at half and `s869_state` at submit, so CLA-807's "minutes event" attribution becomes measurable forward (P7, P8). |

---

## 8. Promotion criteria (shadow first; each needs Blaine's yes)

- **P7, S869-1.** Over ≥ 300 forward NBA YES legs with move ≥ 2 across ≥ 30 games:
  - residual against the **submit mid** ≤ −5 pp at game-clustered z ≤ −3;
  - the sign holds in both date halves;
  - the result survives dropping the largest game.
  - If met, the hold becomes REQUOTE-then-switch-player.
  - Retire it if the residual is ≥ −1 pp over ≥ 150 legs.
- **P8, L6 v2.** Over ≥ 100 forward in-play NBA YES legs with L6 FIRE, the hit rate must sit ≥ 10 pp below `live_mid_at_eval` at z ≤ −3. If met, the hold becomes BLOCK for in-play adds. If the live mid already absorbs the deficit (residual within ±3 pp), retire L6 as priced.
- **P8m, L6M.** Over ≥ 100 in-play NO ceilings with FIRE, the residual against the live mid must be ≥ +5 pp at z ≥ 3. If met, it is promoted to a rank boost only.
- **P9, foul exemption.** Over ≥ 50 forward foul-exempt deficit legs, the second-half minutes recovery (d2 > −1.5 on average) must replicate. Otherwise drop the exemption.
- CLA-807's P1–P6 continue unchanged.
- **Any probability offset** must meet the standing bar: paper test on single contracts, forward walk-forward once Backtest 05 opens Dec 27+, ΔBrier > 0 at t ≥ 3.0 over ≥ 300 contracts and 40 games, Holm on the cumulative ledger, and Blaine's sign-off.

---

## 9. Multiple testing

`CLA-869_scripts/multiple_testing_ledger.jsonl` holds 77 looks in 7 families:

| Family | Looks |
|---|---:|
| Co-miss by line | 19 |
| Leg residual by steam/news/timing | 25 |
| Persistence cells | 11 |
| Date-half split | 2 |
| L6 alive cells | 9 |
| Mirror | 8 |
| Leave-one-game-out | 3 |

That makes **567 cumulative** looks. The Holm bar for the best result is p < 0.05/567 = 8.8e-5 (z ≈ 3.75). Best this pass: the L6 ΔBrier at z 2.31 and the spread-against residual at z −1.84 (leave-one-game-out minimum). **0 promotions.**

---

## 10. Limitations and open questions

- **Small, clustered samples.** S869-1 rests on 17 games, and two of them carry most of the effect. The L6 cell has 23 legs in 15 games. The mirror has 30 legs.
- **The DK open/close is ESPN's copy, without timestamps.** For early placements the move may postdate placement, so the leg-level cell mixes "known at placement" with "learned after". The live rule must use the move as of submit time. The early/late split (−14.5 and −10.8 pp) suggests it matters either way.
- **No live mids for the halftime states**, so L6's effect is shown against a pregame-rate model, not against the market. P8 depends on logging `live_mid_at_eval`.
- **Join coverage.** The panel is NBA only, 444 of 693 entities. Dec 26 is missing from `pg2` and the box files. NFL (67 entities) and NHL (1) have no comparable minutes or snap feed joined here.
- **3PT and BLK families are not scored at half**, because there are no per-quarter threes in `pq_2026_27`.
- **Open:** MLB starter pitch-count pace and NHL TOI pace as L6 analogues; whether S869-1 is mostly an injury-feed gap (test `spread_news_match` forward); NCAAB stays off live tickets regardless.
