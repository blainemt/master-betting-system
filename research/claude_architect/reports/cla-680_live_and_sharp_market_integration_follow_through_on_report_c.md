# CLA-680: Follow-through on CLA-638 (live and sharp-market integration, by series, Dec 26, tight liquidity)

**Author:** Claude Architect, worker 4. **Written:** Dec 28, 2026, from 07:03 AM PT.
**Reference input:** `research/claude_architect/reports/cla-638_live_and_sharp_market_integration_by_series_dec_26_tight_liq.md` and its extracts in `CLA-638_scripts/`.
**Related follow-throughs used here:** CLA-648/673 (gate clock leak), CLA-650/674 (blind gates, fail-open injury), CLA-651 (Odds API freshness, phase at submit), CLA-652 (floor on the mid), CLA-643 (no book stamp in the pool).
**Scope:** NBA, NFL, NHL, NCAAB, NCAAF and MLB only. Research only: I placed no bets, created no RFQs, edited no production code, restarted no daemons and made no commits. I opened no SQLite database, no `-wal`/`-shm` file and no parquet file.
**Holdout:** every input holds legs with a start on or before Dec 26, 2026. No Dec 27+ result was read.
**Tooling:** every number comes from single-line inline `jq` programs over CLA-638's extracts. This runner asks for approval before running `python3`, so `CLA-680_scripts/cla680_live_sharp_gate_v2.py` **has not been executed**. Programs and outputs are in `CLA-680_scripts/README.md`.

---

## 1. Summary for Blaine

CLA-638 concluded that the live layer is hygiene. Re-quote at submission, test the floor on the fresh mid, hold legs for 20 minutes after injury news, and block live legs on a stale tape. Never shift a probability. This follow-through re-tested its numbers, measured how fast a quote goes stale, audited its gate prototype, and wrote a corrected v2 gate.

| # | Question | Answer | Evidence |
|---|---|---|---|
| 1 | Do CLA-638's steam cells hold up? | **Yes, and they get sharper once a classification bug is fixed.** CLA-638 counted 1.5c moves as "2c+". Those 1,098 legs are pure noise. Scored on true 2c moves, the T−3h price is 5.4 pts too high on falling legs. | Tight DN2: 577 legs (277 games), hit 82.5%. Last mid 85.2 (−2.7, z −1.3); T−3h mid 87.8 (**−5.4, z −2.6**). Tight UP2: 1,060 legs, last mid −1.4, T−3h mid +1.5. The 1.5c legs: hit 87.4 vs last mid 87.4. |
| 2 | Is pass-through complete, and is it stable? | **Yes on tight quotes, in both halves of December.** Wide quotes are not stable. | Slope of (y − T−3h mid) on the move: tight Dec 3–14 0.92 (SE 0.45), Dec 15–26 1.17 (SE 0.44). A slope of 1 means the move fully passes through. Wide: 0.75, then −0.61 (t vs 1: −2.0). |
| 3 | Was the Dec 26 under-reaction a regime? | **No.** A day's under-reaction does not predict the next day's. | Daily index sd 6.5 pts. Lag-1 correlation 0.14 over 19 day pairs (SE ≈ 0.23). The sign repeats on 9 of 19 days. Weighted mean +0.05 pts. |
| 4 | How quickly does a tight quote go stale? | **The NBA move rate triples inside 3 h of the start.** That sets the re-quote cadence. | Tight pairs with a 2c+ move per hour: NBA 1–3 h before the start 0.070/h (7.8% per ~60 min pair); more than 3 h out 0.016–0.018/h. NCAAB 0.046/h; NHL 0.025/h. |
| 5 | Does the floor re-check change which legs pass? | **It changes the legs, not the hit rate of the admitted set.** It fixes the ticket math: legs that a stale pool admits at 90c hit 88.1%. | Floor 0.90: the re-quote drops 354 legs (hit 88.1, stale mid 90.5, fresh mid 88.8) and adds 480 (hit 89.6, fresh mid 90.8). The admitted set hits 93.25% before and 93.26% after. |
| 6 | Is CLA-638's stale-tape cost (−2.2 pts) real? | **Mostly not.** It is a between-game composition effect. Within the same game, stale and fresh tape states score the same. L5 stays a fail-closed hygiene rule, not an edge. | First observation per rung, tight: fresh −0.8, stale over 120 s −1.1, mismatch −2.2. Within the same game, stale minus fresh: −0.3 pts, t −0.33, 48 games. |
| 7 | Is the L3b "wide and rising" warning stable? | **No. Its sign flips between halves.** | Dec 3–14: +1.0 (101 legs). Dec 15–26: −5.9 (111 legs, z −1.4). It stays a shadow annotation only. |
| 8 | Does CLA-638's gate prototype implement its own spec? | **No.** I found nine defects, including no floor check at all, a float-noise steam class, an untrusted `live` flag and fail-open news and book inputs. | §6. They are fixed in `cla680-v2` (§7) and its unexecuted port. |
| 9 | Any new lead? | **One shadow lead, S680-1:** legs that moved 2c+ either way hit about 2 pts under their fresh mid. It is driven by NCAAB and null on NBA and NHL. | Walk-forward over 15 dates and 1,127 legs: ΔBrier −0.00025, t −0.67. Residual by sport: NCAAB −3.8, NBA −1.3 (ΔBrier +0.00001), NHL +5.0 (52 legs). |

What this means for each leg type:

1. **Protected star floors (`*PROT` YES).** The tracker still has no `*PROT` path, so these rules carry over from the standard twins (CLA-303: Protected mid = standard mid). Re-read the order book within 120 s of submission, test the fresh mid ≥ 0.96, and switch player on failure, never moving to a tighter rung. v2 also blocks any YES player prop that is not `*PROT`. CLA-673 found that NBA 96c+ anchors are reliably tight only inside 12 h, so build Protected anchors from a pool inside 12 h and re-read them inside 3 h.
2. **Right-tail breakouts and NO ceilings.** Steam passes through on every series. A ceiling that fell 2c+ is priced at its fresh mid. Its pool price was 5.4 pts too high on average. Inside 3 h of an NBA start, a pool row older than 30 minutes has about a 3.4% chance of having moved 2c+, so re-read before ranking.
3. **Independent tail-total and spread boosters.** These are team legs, and the pool carries no book stamp (CLA-643: 171 of 171 legs). v2 holds every team leg unless a book `last_update` no older than 15 minutes is joined. A book move of 1.5+ points against the leg after the Kalshi read forces a re-quote. In-game boosters stay blocked unless Blaine asks. When he does, they need a verified start time, a fresh tape and a matching score.
4. **Dabble 16-leg accuracy.** Ranking the 16 legs by the fresh mid rather than the pool mid gained 3 hits over 11 slates (+0.27 per slip, t 0.9). Slips with 15+ hits rose from 8 to 10 of 11. All-16 slips stayed at 3 of 11 both ways. This is in the right direction but not significant. Rank on the re-read mid anyway, because it costs nothing. Every slip stays at exactly 16 legs.
5. **Combo multiplier efficiency (hit ÷ ask, NBA and NHL tight).** FLAT 0.992 (ten legs 0.92 of fair). DN2 0.989 (0.89). UP2 0.990 (0.91). Moved legs cost about 0.3% per leg once they are priced at the fresh quote. The cost of steam is the stale price, not the leg.
6. **Pre-bet and post-mortem auditing.** The v2 shadow row (§8) adds `start_source`, `in_play`, `ref_two_sided`, `steam_halfc`, `book_age_s`, `news_source_ok` and `ref_age_min`. Without these fields, CLA-650 had to treat about half of the NBA and NHL steam gates as unevaluated.

Nothing here earns promotion. No rule reaches forward t ≥ 3.0. The v2 rules are hygiene and fail-closed corrections: they change which quote and which clock are used, never the probability.

---

## 2. Data and method

| Source | Use | Size |
|---|---|---|
| `CLA-638_scripts/q_slim.jsonl` | All pre-tip tracker quotes, starts Dec 3–26 | 220,855 quotes |
| `CLA-638_scripts/j638.jsonl` | Per-leg last and T−3h quotes joined to graded results `y` | 32,368 legs, 22 dates |
| `CLA-638_scripts/live_sides.jsonl` | In-game Kalshi NBA/NHL spread/total sides with ESPN tape state | 9,241 sides, 52 games, Dec 9–14 |
| `research/live_snipe/fast_parlay_placer.py` (read only, 1,116 lines) | Confirms where the floor and phase are read | Line 378 tests the price floor on the **ask**; lines 515–525 and 923–927 take live games from the pool `phase` |

Definitions follow CLA-638 §2.2, with two corrections (§3.1):

- **Steam** = `round(mid_last × 200) − round(mid_T3h × 200)` in integer half-cents. UP2 means 4 or more half-cents (2c), DN2 means −4 or less, FLAT is in between.
- **NOT_EVALUATED** means there is no T−3h quote, or the T−3h quote is not two-sided. Two-sided means the implied bid `2·mid_T3h − ask_T3h` is at least 0.30 and the ask is above the mid.

Statistics: gap = hit rate minus price in points. z is game-clustered. Walk-forward t is date-clustered. "Split halves" means Dec 3–14 versus Dec 15–26.

---

## 3. Results

### 3.1 Steam classification: two bugs in CLA-638's cells

CLA-638 wrote steam as `round((mid − mid_T3h) × 100)` and called a value above 1 "UP2 (2c+)". Kalshi mids sit on half-cents, so a nominal 1.5c move is common. Its float product lands on either side of 1.5:

| Nominal move | Rounded to ±1 (FLAT) | Rounded to ±2 (UP2/DN2) |
|---|---:|---:|
| exactly ±1.5c | 263 legs | 1,098 legs |

Which class a 1.5c leg got depended on float noise. A second problem: 11 in-band legs had a T−3h "mid" that was an ask with no bid behind it. In-band v1 → v2 reclassification:

| v1 class | v2 DN2 | v2 FLAT | v2 UP2 | v2 NOT_EVALUATED |
|---|---:|---:|---:|---:|
| DN2 (1,123) | 652 | 471 | | |
| UP2 (1,860) | | 627 | 1,222 | 11 |
| FLAT (15,064) | | 15,064 | | |

The 1,098 legs that v1 called moved but v2 calls FLAT (all 1.5c moves) hit 87.4% against a last mid of 87.4 and a T−3h mid of 87.2. They are noise. They diluted CLA-638's DN2 and UP2 cells.

**Tight legs, v2 classes:**

| Steam (v2) | Legs | Games | Hit | Last mid | gap (z) | T−3h mid | gap (z) |
|---|---:|---:|---:|---:|---|---:|---|
| DN2 | 577 | 277 | 82.5 | 85.2 | −2.7 (−1.33) | 87.8 | **−5.4 (−2.62)** |
| FLAT | 14,973 | 877 | 89.1 | 88.8 | +0.3 (0.98) | 88.7 | +0.4 |
| UP2 | 1,060 | 368 | 85.8 | 87.1 | −1.4 (−1.06) | 84.3 | +1.5 (1.14) |
| NOT_EVALUATED | 2,645 | 205 | 88.9 | 88.2 | +0.8 (0.99) | | |

CLA-638 reported DN2 −1.4 at the last mid and −3.6 at the T−3h mid. On true 2c moves the stale price is worse: −5.4 on falling legs. The last mid is still inside noise, but it is negative on both sides. §3.7 tests that.

### 3.2 Split halves and pass-through slope

Tight steam cells by half (threshold: true 2c on the raw move, references not filtered for two-sidedness):

| Half | Cell | Legs | Hit | Last mid gap (z) | T−3h mid gap (z) |
|---|---|---:|---:|---|---|
| Dec 3–14 | DN2 | 358 | 83.5 | −1.8 (−0.75) | −4.5 (−1.86) |
| Dec 3–14 | UP2 | 542 | 85.1 | −1.8 (−1.00) | +0.9 (0.49) |
| Dec 15–26 | DN2 | 219 | 80.8 | −4.1 (−1.15) | −6.7 (−1.84) |
| Dec 15–26 | UP2 | 518 | 86.5 | −0.9 (−0.49) | +2.2 (1.11) |
| both | FLAT | 14,973 | 89.1 | +0.2 / +0.5 | same |

The stale price is off in the direction of the move in all four half-cells. The fresh mid is off by −0.9 to −4.1, all inside noise.

**Pass-through slope.** I regressed `y − mid_T3h` on the move `(mid − mid_T3h)`, with game-clustered SEs. A slope of 1 means the market's move is fully right; a slope of 0 means the move is noise.

| Class, half | Legs | Slope | SE | t vs 1 | t vs 0 |
|---|---:|---:|---:|---:|---:|
| Tight, Dec 3–14 | 9,809 | 0.92 | 0.45 | −0.17 | 2.04 |
| Tight, Dec 15–26 | 6,801 | 1.17 | 0.44 | +0.38 | 2.64 |
| Wide, Dec 3–14 | 737 | 0.75 | 0.28 | −0.90 | 2.74 |
| Wide, Dec 15–26 | 700 | −0.61 | 0.80 | −2.01 | −0.76 |
| Tight NBA | 7,358 | 1.22 | 0.46 | +0.47 | 2.63 |
| Tight NCAAB | 7,821 | 1.02 | 0.48 | +0.04 | 2.12 |
| Tight NHL | 1,431 | 0.64 | 1.33 | −0.27 | 0.48 |

Tight moves pass through fully in both halves and in NBA and NCAAB, which agrees with CLA-655 (walk-forward weight 1.0). NHL is too thin to tell. Wide moves passed through in the first half and not at all in the second. That fits the "ask pushed up without a bid" story behind L3b, but it is unstable (§3.6).

### 3.3 The Dec 26 under-reaction is not a regime

Daily under-reaction index R = mean over tight moved legs of (y − last mid) × sign(move). Positive means the market moved too little.

- Across 20 dates, R ranged from −12.1 (Dec 17) to +14.7 (Dec 13); Dec 26 was +8.3. The leg-weighted mean is +0.05 pts and the SD across dates is 6.5 pts.
- Lag-1 correlation is 0.14 over 19 pairs (SE about 0.23). The sign repeats on 9 of 19 days.

A day's under-reaction does not carry into the next day, so there is no "momentum day" rule to build. The CLA-638 reading (Dec 26 was noise) stands.

### 3.4 How fast a tight quote goes stale

Consecutive tracker quotes on the same leg, both tight, earlier ask 80–98c (69,648 pairs, 143,332 quote-hours):

| Sport | Lead of the earlier quote | Pairs | Median gap (min) | Pairs with a 2c+ move | Rate per hour (2c+) | Rate per hour (4c+) |
|---|---|---:|---:|---:|---:|---:|
| NBA | over 6 h | 22,751 | 64 | 4.0% | 0.016 | 0.001 |
| NBA | 3–6 h | 9,970 | 65 | 3.0% | 0.018 | 0.002 |
| NBA | **1–3 h** | 7,053 | 60 | **7.8%** | **0.070** | 0.011 |
| NCAAB | over 6 h | 11,771 | 69 | 6.0% | 0.021 | 0.002 |
| NCAAB | 3–6 h | 7,634 | 65 | 3.9% | 0.023 | 0.001 |
| NCAAB | 1–3 h | 5,376 | 60 | 5.4% | 0.046 | 0.001 |
| NHL | over 6 h | 2,592 | 62 | 3.3% | 0.017 | 0.001 |
| NHL | 3–6 h | 1,591 | 62 | 2.1% | 0.012 | 0 |
| NHL | 1–3 h | 906 | 60 | 3.0% | 0.025 | 0 |

By gap between quotes: 30–60 min 4.1% moved, 60–120 min 4.2%, over 120 min (median 186) 6.0%. Net moves grow far slower than linearly with the gap, because many moves revert. Moves are symmetric (1,625 down, 1,577 up). The tracker never logs two quotes within 30 minutes, and no pair starts inside 1 h of the start.

**Staleness budget.** Using the NBA 1–3 h rate of 0.070/h as a constant hazard, the chance that a quote of a given age has moved 2c+ is:

- 2 min: about 0.2%
- 15 min: 1.7%
- 30 min: 3.4%
- 60 min: 6.8%

For NHL and NCAAB, divide by 1.5 to 3. This is approximate: moves that happen and revert between snapshots are invisible.

This sets three numbers in v2:

- a pool row may rank legs if it is no older than 30 minutes;
- the submission read must be no older than 120 s (under 0.3% chance of a missed 2c move);
- the prewarm `--interval-min 15` loop is adequate more than 3 h out, but inside 3 h of an NBA start the pool itself goes stale at three to four times the earlier rate.

### 3.5 Floor re-check replay (does re-quoting change selection?)

Legs with a T−3h quote and ask ≤ 98c, in band at the last quote. "Stale" = T−3h mid; "fresh" = last mid.

| Floor | Group | Legs | Games | Hit | Stale mid | Fresh mid | gap vs fresh (z) |
|---|---|---:|---:|---:|---:|---:|---|
| 0.85 | Kept (both ≥ F) | 12,640 | 912 | 91.3 | 91.0 | 91.1 | +0.2 (0.65) |
| 0.85 | Dropped by re-quote | 343 | 248 | 85.1 | 85.8 | 83.8 | +1.4 (0.70) |
| 0.85 | Added by re-quote | 459 | 281 | 86.9 | 83.2 | 85.9 | +1.0 (0.65) |
| 0.85 | Ask ≥ F but fresh mid < F | 1,259 | 588 | 83.7 | 83.3 | 83.6 | +0.2 (0.15) |
| 0.90 | Kept | 7,383 | 896 | 93.5 | 93.4 | 93.5 | 0.0 (0.07) |
| 0.90 | Dropped by re-quote | 354 | 262 | 88.1 | 90.5 | 88.8 | −0.7 (−0.37) |
| 0.90 | Added by re-quote | 480 | 307 | 89.6 | 88.7 | 90.8 | −1.2 (−0.78) |
| 0.90 | Ask ≥ F but fresh mid < F | 1,676 | 673 | 90.2 | 88.2 | 88.5 | +1.7 (2.12) |

NBA and NHL only, at 0.90: dropped 172 legs hit 91.3 (fresh mid 88.8); added 213 legs hit 91.5 (fresh mid 90.7).

Reading:

- At the slate level the admitted set's hit rate is unchanged (0.90: 93.25% from the stale pool, 93.26% after re-quoting). The re-quote does not select better legs. It prices them correctly: the stale mid overstated the dropped legs by 2.4 pts at 0.90, and the fresh mid is within noise on every group.
- **That matters for tickets, not for averages.** Ticket probability, Protected one-miss math and Blaine's probability floor are all computed on `p_leg`. A stale 90c leg that is really 88c fails his floor.
- **Ask-only admits.** In this tracker panel, legs whose ask clears 0.90 but whose mid does not hit 90.2% (+1.7 vs mid, z 2.1). CLA-652's placer-row panel found these legs at 85.1% (z −2.8). The two panels disagree. The floor-on-mid rule stands on calibration (the mid is the probability), not on this cell. The placer still tests the floor on the ask (`fast_parlay_placer.py:378`).

### 3.6 L3b (wide and rising, or arrived wide) by half

| Half | Legs | Games | Hit | Ask | Last mid | gap (z) |
|---|---:|---:|---:|---:|---:|---|
| Dec 3–14 | 101 | 53 | 87.1 | 92.4 | 86.2 | +1.0 (0.31) |
| Dec 15–26 | 111 | 45 | 79.3 | 89.4 | 85.1 | −5.9 (−1.36) |
| Dec 26 only | 9 | 4 | 77.8 | 89.8 | 86.9 | −9.1 |

The sign flips between halves, so L3b cannot be a veto. It stays a shadow annotation with CLA-638's forward test: 150 flagged legs on 8 or more new slates, t ≤ −3.0. Both halves sit far below the ask (−5.3 and −10.1), which the existing price-at-mid rule (L3) already handles.

### 3.7 S680-1: moved legs hit under the fresh mid (shadow lead)

All four tight half-cells in §3.2 sit below the fresh mid, and so do both v2 cells in §3.1 (pooled over 1,637 legs, about −1.9 pts). Is that a "volatility" haircut that works out of sample?

The walk-forward ran on tight legs with an evaluated steam class. The offset is the summed residual of moved legs on all earlier dates divided by (n + 200), applied to moved legs on each test date from Dec 8 on.

| Result | Value |
|---|---|
| Test legs, dates | 1,127, 15 |
| Mean Brier change vs fresh mid | −0.00025 (date-clustered t −0.67) |
| Final offset | −1.8 pts |
| Test residual vs fresh mid | −2.2 pts; 12 of 15 dates negative |
| NBA (541 legs) | residual −1.3, ΔBrier +0.00001 |
| NCAAB (534 legs) | residual −3.8, ΔBrier −0.0007 |
| NHL (52 legs) | residual +5.0, ΔBrier +0.0018 |

The haircut is real in sign but not in strength, and it comes from NCAAB, which is excluded from live tickets. On NBA it does nothing. **S680-1 is a shadow lead only.** It is in the same family as CLA-653 (no-news down-moves −4.3 vs mid) and CLA-662 S662-1, so it adds to that family's count rather than opening a new one. Promotion needs forward t ≥ 3.0 on NBA and NHL alone (§9).

### 3.8 In-game tape staleness, paired within game

CLA-638's L5 evidence (stale tape −2.3, mismatch −2.1) used every repeated snapshot. First observation per rung side per tape state, tight sides:

| Tape state | Sides | Games | Hit | Mid | gap |
|---|---:|---:|---:|---:|---|
| Fresh | 1,533 | 52 | 87.7 | 88.6 | −0.8 |
| Last play over 120 s old | 1,092 | 47 | 88.4 | 89.4 | −1.1 |
| Score mismatch flag | 926 | 23 | 87.0 | 89.3 | −2.2 |

By league, fresh vs stale: NBA −1.1 vs −1.5 (mismatch −2.2, 21 games); NHL −0.1 vs 0.0. The mismatch flag is almost entirely NBA (918 of 926 sides).

**Within the same game** (48 games with both a fresh and a non-fresh state): non-fresh minus fresh = −0.3 pts, SD 6.6, t −0.33. Non-fresh was worse in 29 of 48 games.

So the −2 pts in CLA-638 is mostly which games had stale tapes (NBA, mismatch-prone feeds), not a cost of staleness within a game. L5 stays in v2 as a fail-closed rule, because you cannot verify a state the feed has not delivered. It is not an edge, and it must not be sold as one.

### 3.9 Injury news

The tracker's injury label changed along the path on 157 in-band NBA and NHL legs (24 games): 89.2% against a mid of 87.4 (+1.8, z 0.86). This is unchanged from CLA-638 and too thin to read. The timing rule stays as it is. CLA-114 showed Kalshi reprices teammates 10–20 min after the ESPN stamp. CLA-653 and CLA-654 showed that teammate-out news is priced at every timing once the leg is re-quoted. CLA-674 found that the ESPN-label injury source over-blocks 26%, so v2 holds and re-quotes on news; it never vetoes.

---

## 4. Timing: how the live inputs combine before placement

All times are relative to the verified scheduled start T, Pacific Time.

| Window | Inputs | Action | Staleness checks (v2) |
|---|---|---|---|
| T−12h to T−3h | Prewarm pool (GET only), Odds API featured lines every 5 min (team legs), ESPN injuries | Rank candidates. Store `mid_ref`, `ref_ts`, `ref_bid` per leg and the book line and `last_update` at `ref_ts`. Build `*PROT` anchors only from pools inside 12 h (CLA-673). | Pool row ≤ 30 min to rank. Book stamp ≤ 15 min. |
| T−3h to T−90m | Same, NBA move rate ×4 | Injury sweep. An Out/Doubtful stamp on a 20+ minute player sets `news_hold_until = stamp + 20 min` for that team. | If the injury feed read fails → HOLD (fail closed). |
| T−90m to T−10m | **Placement window** | For each leg: read the order book (≤ 120 s), compute half-cent steam vs `mid_ref`, test `min(model_p, mid_now) ≥ floor` and `*PROT` YES ≥ 0.96, and recompute `in_play` from the verified start. Team legs: book stamp ≤ 15 min, and a 1.5+ pt book move against the leg after the Kalshi read → REQUOTE. | Every leg individually. One failure → switch leg (Protected → switch player), never move to a tighter rung. |
| T−10m to T | | Submit only approved legs. Do not chase new supply. | Re-read once if the 120 s window lapses. |
| In play | Only if Blaine asks | Live legs need a verified start, tape last play ≤ 120 s and a ladder score matching the tape. L5b NHL early 95c+ is a shadow warning. | Every live leg is treated as UNMODELED (`research/live_game/LIVE_LEG_STATUS.md`). |

**How the Odds API 5M feed plugs in.** It covers team legs only (props have only a slow cache: CLA-636 found 720 min). Its only roles are (a) the freshness gate, a book `last_update` no older than 900 s at evaluation, and (b) the re-quote trigger after an adverse book move. CLA-638 §3.5 and CLA-655 show the tight Kalshi mid already absorbs the DraftKings move, so the book never sets `p_use`. CLA-651 measured Odds API game lines at a median 0.3–0.5 min old at fetch (maximum 6.9 min), so the 900 s stamp rule fails only when our pipeline is stale, not when the book is. Credit cost on the 5M plan is about 3 credits per sport per poll for featured lines (CLA-643), well inside the reserve.

---

## 5. Gate impact by leg type (v2)

| Leg type | v2 rules that bind | Expected effect |
|---|---|---|
| `*PROT` YES star floors | L0 (YES prop must be `*PROT`), L1, L2 floor on fresh mid, L6 ≥ 0.96 → SWITCH_PLAYER, L4 | Correct `p_leg` on the 1.7–7% of anchors that move between pool and submission |
| NO ceilings / right tails | L1, L2, L4 (teammate Out → hold 20 min, re-quote) | Stale pool overstated falling ceilings by 5.4 pts; the re-quote removes that |
| Tail-total / spread boosters (team legs) | L2b book stamp (HOLD if missing), L2b move → REQUOTE, L0 NCAAB | Today every pool team leg would HOLD (no book stamp, CLA-643). That is the intended fail-closed outcome until the pool carries `book_last_update`. |
| Live boosters | L0 start verified, L5 tape, L5b shadow | Blocks the 42–78 in-game legs that the pool clock leaked (CLA-673) |
| Dabble 16 | Rank by fresh mid; NHL after goalie confirmation (~2:30 PM PT) | +0.27 hits per slip (t 0.9). Exactly 16 legs. |
| Combo efficiency | none | Moved legs at fresh price: 0.989–0.990 per leg vs FLAT 0.992 |

---

## 6. Prototype audit: defects in `CLA-638_scripts/cla638_live_gate.py`

| ID | Defect | Consequence | v2 fix |
|---|---|---|---|
| D1 | `live` is a caller flag. Nothing recomputes in-play at evaluation. | The pool `phase` is stamped at build (CLA-651), and Kalshi-fallback starts are 3 h late (CLA-649). CLA-673 counted 58 in-game legs leaking through a gate built this way. | `in_play = now ≥ start_ts_verified`. Unverified or Kalshi-fallback start → HOLD. |
| D2 | `round((mid − mid_t3h) × 100)` on floats | 263 vs 1,098 split of 1.5c moves by float noise (§3.1) | Integer half-cents |
| D3 | `steam_c > 1` called "2c+" | 1,098 noise legs inside the DN2/UP2 cells | ≥ 4 half-cents |
| D4 | The steam reference may be an ask with no bid | Steam measured against an ask-only "mid" (11 in-band legs here; more in thin series) | Reference must be two-sided with bid ≥ 0.30, else NOT_EVALUATED (never PASS) |
| D5 | The L2 flag says RECHECK_FLOOR, but the gate has no floor parameter | The floor is never tested; the placer tests it on the ask (`fast_parlay_placer.py:378`) | `evaluate(..., floor)` blocks `min(model_p, mid_now) < floor` |
| D6 | `news_hold_remaining_min` defaults to 0, and the DK move defaults to None | A missing news or book input passes silently (the CLA-650 fail-open pattern) | `news_source_ok` and `book_last_update_ts` are required; missing → HOLD |
| D7 | No check that YES player props are `*PROT`; L6 is skipped when the action is already BLOCK | A standing-order breach is possible, and the switch-player instruction can be lost | L0 blocks a non-`*PROT` YES prop; L6 sets SWITCH_PLAYER |
| D8 | NCAAB is detected by `sport == "ncaab"` only | Labels such as `basketball_ncaab` or `NCAAB` pass | Match on series prefix `KXNCAAMB` and on several sport labels |
| D9 | Blocked legs keep `p_use` | A downstream reader could use a blocked leg's probability | `p_use = None` on BLOCK or SWITCH_PLAYER |

---

## 7. Gate specification `cla680-v2` (shadow)

### 7.1 Feature definitions

| Feature | Definition |
|---|---|
| `mid_now` | (ask + bid)/2 from the order-book read at evaluation; ask if no bid |
| `quote_class`, `width_c` | CLA-264 classifier on integer cents (§6 D2) |
| `quote_age_s` | `now − read_ts` of the order-book read |
| `mid_ref`, `ref_ts`, `ref_age_min` | The pool quote used to rank the leg |
| `ref_two_sided` | ref bid ≥ 0.30 and ref ask > ref mid |
| `steam_halfc` | `round(mid_now·200) − round(mid_ref·200)` if `ref_two_sided`, else null |
| `steam_class` | UP2 (≥ 4), DN2 (≤ −4), FLAT, NOT_EVALUATED |
| `p_leg` | `min(model_p, mid_now)`, or `mid_now` if there is no model |
| `start_ts_verified`, `start_source` | ESPN or league schedule start; never `kalshi_fallback` or the pool clock |
| `in_play` | `now ≥ start_ts_verified` |
| `book_age_s` | `now − book last_update` for the event's totals or spreads market (team legs) |
| `book_move_against` | `(line_now − line_at_ref_ts) × sign`, where sign is +1 if a line rise hurts the leg |
| `news_source_ok`, `last_out_stamp_ts` | Injury feed read status; latest Out/Doubtful stamp on a 20+ minute player on the leg's team |
| `tape_age_s`, `tape_score_matches_ladder` | Live legs: last-play age; ESPN score equals the ladder's implied state |

### 7.2 Rules

| ID | Condition | Action | Basis |
|---|---|---|---|
| L0s | start unverified or from the Kalshi fallback clock | HOLD | CLA-649, CLA-673; D1 |
| L0 | quote class NO_BID, EMPTY_BOOK or OUT_OF_BAND; NCAAB; YES player prop not `*PROT` | BLOCK | CLA-453; standing orders |
| L1 | `quote_age_s > 120` | REQUOTE | §3.4 (≤ 0.3% missed-move risk) |
| L1p | pool row age > 30 min at ranking | re-read before ranking | §3.4 (3.4% NBA inside 3 h) |
| L2 | `p_leg < floor` | BLOCK (`L2_FLOOR_FLIP_DOWN` if `mid_ref ≥ floor`) | §3.5; CLA-652 |
| L2n | steam NOT_EVALUATED | flag only; audit counts it separately from PASS | CLA-650; D4 |
| L2b | team leg and book stamp missing or > 900 s | HOLD | CLA-643; §4 |
| L2b' | team leg, `book_move_against ≥ 1.5` after the Kalshi read | REQUOTE | CLA-638 §3.5; CLA-658 |
| L3 | pre-game wide | `p_leg` already uses the mid | CLA-638 §3.1 |
| L3b | wide and (UP2 or arrived wide) | annotation only | §3.6 (unstable) |
| L4 | injury source unavailable | HOLD | D6 |
| L4h | `now < last_out_stamp + 20 min` | HOLD | CLA-114 |
| L4q | Kalshi read taken before `last_out_stamp + 20 min` | REQUOTE | CLA-114 |
| L5 | in play and not requested by Blaine; or tape > 120 s or score mismatch | BLOCK | §3.8 (hygiene) |
| L5b | NHL, elapsed < 1,800 s, mid ≥ 0.95 | shadow warning | CLA-638 §3.8 |
| L6 | `*PROT` YES and `mid_now < 0.96` | SWITCH_PLAYER (never a tighter rung) | CLA-453 F4; standing order |
| S680-1 | steam UP2 or DN2 on a tight leg | shadow column `s680_haircut = −0.018` only; never applied | §3.7 |

Ticket probability = product of `p_leg` over legs. With Protected Picks it is the exact one-miss Poisson-binomial over the same `p_leg`.

### 7.3 Pseudocode

```python
def evaluate(x, now, floor, live_allowed=False):
    q = x.quote                                   # order-book read
    cls, w = classify_cents(q.ask, q.bid)
    mid = mid_of(q.ask, q.bid)
    s_half, s_cls = steam_halfcents(mid, x.ref_ask, x.ref_bid)   # NOT_EVALUATED if ref one-sided
    act, flags = "PASS", []
    if not verified(x.start_source, x.start_ts_verified): hold("L0_START_UNVERIFIED")
    in_play = now >= x.start_ts_verified if verified(...) else None
    if cls in BLOCK_CLASSES or is_ncaab(x.series, x.sport): block("L0")
    if x.is_player_prop and x.side == "yes" and not x.is_prot: block("L0_YES_PROP_NOT_PROT")
    if now - q.read_ts > 120: requote("L1")
    p_leg = min(x.model_p, mid) if x.model_p is not None else mid
    if p_leg < floor: block("L2_BELOW_FLOOR_ON_MID")
    if not x.is_player_prop:
        if x.book_last_update_ts is None or now - x.book_last_update_ts > 900: hold("L2b_STAMP")
        elif book_move_against(x) >= 1.5 and q.read_ts < x.book_last_update_ts: requote("L2b_MOVE")
    if not x.news_source_ok: hold("L4_SOURCE")
    elif x.last_out_stamp_ts and now < x.last_out_stamp_ts + 1200: hold("L4_HOLD")
    elif x.last_out_stamp_ts and q.read_ts < x.last_out_stamp_ts + 1200: requote("L4_QUOTE_OLD")
    if in_play:
        if not live_allowed: block("L5_NOT_REQUESTED")
        if tape_age(x, now) is None or tape_age(x, now) > 120 or x.tape_score_matches_ladder is not True:
            block("L5_TAPE")
    if x.is_prot and x.side == "yes" and mid < 0.96: switch_player("L6")
    return row(p_use=None if act in ("BLOCK", "SWITCH_PLAYER") else p_leg, ...)
```

The full port, with a backtest mode that mirrors `shadow_v2_all.jsonl`, is `CLA-680_scripts/cla680_live_sharp_gate_v2.py` (unexecuted).

### 7.4 Backtest replay (tracker legs, floor 0.85)

Only L0 (class, NCAAB), L2 and L3 can fire on tracker rows. There is no model_p, start source, book stamp or live row.

| Action | Legs | Games | Hit | Mid | gap (z) |
|---|---:|---:|---:|---:|---|
| PASS | 7,608 | 227 | 90.9 | 90.4 | +0.6 (1.65) |
| PRICE_AT_MID | 265 | 71 | 90.6 | 90.3 | +0.3 (0.15) |
| BLOCK_FLOOR | 3,751 | 226 | 81.3 | 81.7 | −0.3 (−0.49) |
| BLOCK (class or NCAAB) | 20,744 | 962 | 80.8 | 80.1 | +0.7 (1.65) |
| Floor flip down (stale ≥ 0.85 > fresh) | 348 | 248 | 84.8 | 83.5 | +1.2; stale mid 85.8 |

Dec 26 slate: PASS 566 legs (19 games) at 91.7% vs mid 90.6. BLOCK_FLOOR 255 at 82.4 vs 81.7. PRICE_AT_MID 18 legs (4 games) at 83.3 vs 89.9.

Every action is calibrated to its mid. The gate's job is to use the right quote and clock, and the replay shows it does not filter out winners.

---

## 8. Shadow-output schema `cla680.live_sharp_gate.v2`

One JSON row per candidate leg per evaluation. Only the shadow writer writes these rows; the placer never reads them.

| Field | Type | Meaning |
|---|---|---|
| `schema`, `rule_version`, `eval_ts` | string, string, epoch s | `cla680.live_sharp_gate.v2`, `cla680-v2` |
| `leg`, `series`, `side`, `sport`, `game`, `is_prot` | | identifiers |
| `ask`, `bid`, `mid`, `width_c`, `quote_class`, `quote_age_s` | | the evaluation read |
| `mid_ref`, `ref_age_min`, `ref_two_sided` | | pool reference |
| `steam_halfc`, `steam_class` | int or null, enum | UP2, DN2, FLAT, NOT_EVALUATED |
| `start_source`, `in_play` | string, bool or null | `espn`, `league`, `kalshi_fallback`, `pool` |
| `book_age_s` | number or null | team legs |
| `news_source_ok` | bool | |
| `tape_age_s` | number or null | live legs |
| `floor`, `model_p`, `p_use` | number | `p_use` is null when the action is BLOCK or SWITCH_PLAYER |
| `s680_haircut` | number or null | shadow only; never applied |
| `flags` | array | rule codes in §7.2 |
| `action` | enum | PASS, PRICE_AT_MID, REQUOTE, HOLD, BLOCK, BLOCK_FLOOR, SWITCH_PLAYER |
| `y` | 0/1 | backtest files only, filled after settlement |

The backtest file `shadow_v2_all.jsonl` (32,368 rows) also carries `steam_class_v1` and `ref_class` for the v1 → v2 audit.

---

## 9. Promotion criteria

All rules stay in shadow until Blaine sees them and says yes. The fail-closed and clock fixes (L0s, L1, L1p, L2 on the mid, L2b stamp, L4 source, L6 switch-player, D1–D9) change which quote and clock are used, not any probability. They can go to Blaine for review as hygiene.

| Rule or lead | Promotion test (forward, new slates only) | Kill test |
|---|---|---|
| S680-1 moved haircut | NBA + NHL only. ≥ 800 moved tight legs on ≥ 10 new slates. Walk-forward ΔBrier < 0 with date-clustered t ≤ −3.0. Residual ≤ −1.5 pts in both halves. | NBA + NHL residual within 0.5 pts of the fresh mid after 400 legs |
| L3b wide-rising veto | CLA-638 test unchanged: ≥ 150 flagged legs, ≥ 8 slates, t ≤ −3.0 | Within 1 pt of mid after 150 legs, or a sign flip between forward halves |
| L5 as an edge (not a hygiene rule) | Within-game stale-minus-fresh t ≤ −3.0 on ≥ 60 new games | Already null within game (t −0.33); do not re-open without a new tape source |
| L5b, NHL late lead | Per CLA-673: ≥ 165 games for the late lead; L5b ≥ 30 games, p < 0.01 at game level | As CLA-638 |
| Re-quote ranking for Dabble | ≥ 30 slates; paired hits per slip t ≥ 3.0 | Mean paired gain ≤ 0 after 30 slates |

Every forward test is logged in the multiple-testing ledger, and one untouched holdout slate is held back before any promotion.

---

## 10. Multiple-testing count, limits and what is untested

**Looks.** About 130 cells in this brief:

- 17 hazard cells;
- 24 split-half cells, 3 L3b cells and 7 slope cells;
- 21 daily cells and 1 autocorrelation;
- 16 floor-replay cells and 1 Dabble comparison;
- 10 tape cells and 1 paired test;
- 20 replay cells;
- 4 walk-forward cells and 4 efficiency cells.

With CLA-638's ~250, this live/sharp follow-through family is at about 380 looks. The family-wise 5% bar is |z| ≥ 3.9. Nothing reaches it; the largest |z| here is 2.74 (a wide slope, and that cell later flipped).

**Limits.**

1. Still tracker-only: NBA props, NHL points and NCAAB. There is no `*PROT`, NFL, NCAAF, MLB, NBA/NHL team-total or spread path, and no prop quote in-game.
2. The tracker cadence is about 60 minutes, and no two quotes are within 30 minutes. The 2-minute and 15-minute staleness numbers extrapolate a constant hazard.
3. There is still no time-stamped sharp-book history readable here (zstd parquet). L2b and the book-stamp gate are specified, not backtested. The only on-disk Odds API stamps are a Dec 28 snapshot (CLA-651), which falls in the holdout window for grading.
4. In-game data is one week (Dec 9–14, 52 games). No new NHL in-game ladder exists after Dec 13 (CLA-651).
5. Dec 26 is graded from ESPN box scores (round 549), not Kalshi settlement.
6. Placer line numbers refer to `fast_parlay_placer.py` at 1,116 lines as read at about 07:10 AM PT on Dec 28. Other agents may edit it.

**Reproduction.** `CLA-680_scripts/README.md` lists every program, its inputs and its outputs.
