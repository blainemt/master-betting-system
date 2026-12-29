# CLA-569 — Cross-sport transfer: "Queued for Freebuff Pro" (EXT-001, EXT-002, EXT-003)

**Written:** 2026-12-28, 02:30–02:55 PST · **Status:** research only. Nothing is wired into live code. Shadow stake $0.00. 0 promotions.
**Scripts and outputs:** `research/claude_architect/reports/CLA-569_scripts/` (README has check values).

## Executive summary

1. The topic is a heading, not a hypothesis. `research/discovery/external_models_gap_audit_2026-12-23.md:64-67` lists three Freebuff queue IDs: EXT-001 (main line is a median, so alt rungs are mispriced), EXT-002 (per-stat decay half-lives, plus an NHL starting-goalie prior) and EXT-003 (sharp-trader execution: 50–70c entry band, nothing under 30c, resting NO orders against YES-heavy flow). All three are still `launched` in `research/freebuff_runs/queue/queue.json` and never produced a result. CLA-198 tested them in one sport each. This brief tests whether each idea carries across the six core sports.
2. **EXT-003 does not carry to any sport.** On 28,537 tight Kalshi legs, the 50–70c band hits at its mid in NBA (+0.7 ± 1.7 pp), NCAAB (+1.1 ± 1.6) and NHL (−2.4 ± 3.0). The source claimed +15–31% returns. In none of the three sports does the NO side at 80c+ beat its mid. A walk-forward band × side offset scores worse than the plain mid in all three (NBA Brier +0.00015 ± 0.00006). Our own placed YES losses come from `*PROT` YES under 96c (NBA −5.1 ± 1.1 pp, NFL −16.9 ± 6.7) and NCAAB standard YES (−5.2 ± 2.0). They do not come from market-wide YES-heavy flow.
3. **EXT-001's shape carries to player props in all four sports that have readable player data (NBA, NCAAB, NHL, NFL), but Kalshi already prices it.** Measured from a player's prior-20-game median, the right tail is fatter than a symmetric curve assumes. Two standard deviations out, NO ceilings hit 92.1–95.1% where a symmetric normal says 97.7%. YES floors hit 95.7–99.6%. The exception is NFL passing yards, where the tail runs the other way. At 2σ, a walk-forward side-specific table has a lower Brier score than the symmetric normal in 12 of 13 stat cells, by more than 2 SE in 9. On real Kalshi legs at 85c+, NO ceilings hit at their mid (NBA +0.3 ± 0.4, NHL −0.2 ± 1.1), so this is an audit guard, not an edge.
4. **EXT-002 half-lives transfer by data length, not by sport.** NFL is the only sport with several seasons of data. There, volume-driven stats want a 5-game half-life: rushing yards MSE −2.9% (z −3.6), passing yards −2.5% (z −3.3), receptions −1.1% (z −2.8) against a 10-game half-life. Receiving yards stays at 10. Within one season of NBA and NCAAB, the DARKO split (minutes short, rates long) beats the best single half-life by 0.2–0.7% MSE but does not beat a plain 10-game half-life. NHL is flat. The NHL goalie-start prior was already null on real legs (CLA-198). Its analogs in the other five sports are either priced (MLB leash, NCAAF opt-outs) or untestable (NFL inactives, NCAAB has no injury feed).
5. **Dabble.** Dabble lines sit nearer the player's prior mean than the median (NHL |line − mean| 0.37 vs 0.51, n 301). At a half-point line nearest the prior mean, the under wins 54–62% for every count stat except NBA points (50.9%). The Dabble engine already over-rates "less" (NHL 71.9% claimed against 59.4% hit). Blending in the prior-20 frequency helps a little but not significantly (NHL Brier −0.013 ± 0.010). Slips stay at 16 legs and nothing changes.
6. **Recommendations:** close EXT-001 and EXT-003 in the Freebuff queue as answered (I did not edit the queue, by brief rule). Narrow EXT-002 to an optional multi-season NBA/NHL fold job on Agent37. Log three shadow fields (S569-1/2/3, section 9). Standing ticket rules are unchanged.

---

## 1. What the topic is and what was already known

The auto-replenisher turns every heading of a discovery note into a brief (the "heading-as-topic" pattern from CLA-183). This heading holds three queue IDs:

```
## Queued for Freebuff Pro
- EXT-001 — Unabated median-to-mean inversion for alt-rung pricing
- EXT-002 — DARKO per-stat decay half-lives + NHL starting-goalie probability prior
- EXT-003 — Reverse-engineered sharp-trader execution: probe-then-maker accumulation,
            50–70c entry band, <30c exclusion, maker-NO tail vs YES-biased flow
```
(`research/discovery/external_models_gap_audit_2026-12-23.md:64-67`)

**Queue state, checked 02:50 PST Dec 28:** `research/freebuff_runs/queue/queue.json` still shows EXT-001, EXT-002 and EXT-003 as `launched`, with prompt files `EXT-001_unabated_median_to_mean_inversion_alt_rungs.txt`, `EXT-002_darko_per_stat_halflife_and_nhl_starting_goalie_prior.txt` and `EXT-003_reverse_engineered_sharp_trader_probe_maker_midband_no_tail.txt`. Per CLA-198 §2.1, the daemon closed all three sessions on Dec 23 with no report. EXT-002's script crashed in its NHL stage. Nothing has changed since.

**Already established in one sport (CLA-198, `reports/cla-198_walk_forward_validation_queued_for_freebuff_pro.md`), not re-derived here:**
- EXT-001 on **game totals, all six sports**: the closing total is a median everywhere. The over tail is fatter in NFL and MLB, absent in NBA and NCAAB, and too small to tell in NCAAF (309 games) and NHL (139). Kalshi's NFL ladder already prices the NFL gap (10.3%/7.7% at 17 points, against realized 10.4%/7.5%).
- EXT-002 in NBA: minutes want a 2-game half-life and rates want 20–40 games. The projection loses to the Kalshi mid at 90c+. NHL goalie prior: NO ceilings at 90c+ against a likely backup hit 77 of 80, the wrong sign.
- EXT-003 on NBA, NCAAB and NHL pooled: 50–70c returns −0.3 ± 1.6% at the ask.

**What this brief adds:** EXT-003 split by sport, by side and on placed contracts in every sport (T1). EXT-001 moved from game totals to player props in four sports, plus Dabble's single line (T2, T4, T5). EXT-002 half-lives in four sports, including NFL's multi-season data (T3). The starter-prior idea mapped to each sport (§5.3).

---

## 2. Verdicts by idea and sport

| Idea | NBA | NCAAB | NHL | NFL | NCAAF | MLB |
|---|---|---|---|---|---|---|
| **EXT-003** 50–70c band / <30c exclusion | Null (+0.7 ± 1.7 vs mid; −0.1 vs ask) | Null (+1.1 ± 1.6; +0.4 vs ask) | Null (−2.4 ± 3.0) | Placed only: 50–70c YES 59.1% vs 59.2c ask (n 88). Null | Placed only, n < 10 per band | No asks on disk (9 placed contracts, all ask null) |
| **EXT-003** NO side beats YES at 80c+ | No (NO −0.2 ± 0.5, YES +0.5 ± 0.7) | No (NO +0.3 ± 0.6, YES −0.4 ± 1.0) | NO +1.6 ± 1.1 (this is the known NHL points-NO lead, CLA-545) | Placed: std NO −1.2 ± 1.7, std YES −1.7 ± 2.6 | Untestable | Untestable |
| **EXT-003** walk-forward band offset | Worse than mid (z +2.7) | Worse (z +1.6) | Worse (z +1.6) | Untestable (no tracker legs) | Untestable | Untestable |
| **EXT-001** props: right tail fatter than symmetric | Yes (ceilings 93.1–94.3% at 2σ) | Yes (92.8–95.1%) | Yes (92.1–94.1%) | Yes for receptions and yards (93.7–94.5%). **Reversed for passing yards** (floor 94.0%, ceiling 96.6%) | No player extract | No readable player boxes (`research/mlb_specialist/data/box_pit` is empty) |
| **EXT-001** market already prices it | Yes: ceilings +0.3 ± 0.4 vs mid at 85c+ | Kalshi NCAAB legs are game lines | Yes: ceilings −0.2 ± 1.1 | Kalshi ladder prices totals (CLA-198). Props untestable | — | Totals: over tail fatter (CLA-198), market not checked |
| **EXT-001** Dabble line anchor | Line nearer prior mean (0.58 vs 0.67) | — | Line nearer mean (0.37 vs 0.51) | n 40, not joined | — | — |
| **EXT-002** per-stat half-life | Volume 10, rate 80 beats single h (z −3.1 pts, −4.2 ast) but not h=10 | Pts volume 80, rate 20 beats single h (z −2.9), not h=10 | Flat (season mean ≈ h 10) | **h = 5 for rec, rush, pass (z −2.8 to −3.6 vs h 10)**; receiving yards h 10 | No extract | Specialist K/outs models have their own windows (not reopened) |
| **EXT-002b** "who plays" prior | DTD tag: cells n 27–90, noisy (CLA-557 S557-1) | No injury feed | Null, wrong sign (CLA-198) | Inactives at T−90 min. NFL tracker coverage 0% (CLA-557) | Opt-outs priced (CLA-531) | Starter announced; leash/opener priced (CLA-532, CLA-539) |

Overall: **0 promotions.** Three shadow fields are proposed (§9). The only results that reach Bonferroni significance are model-internal: the T2 side-table Brier gains and the NFL half-life. None of them is a gain against the Kalshi mid.

---

## 3. Data and method

Every input is a JSONL extract saved by an earlier brief. I opened no database, ran no recursive search over `data/`, and opened no result from Dec 27 onward. The NFL extract `CLA-066_scripts/pg.jsonl` ends at 2026 week 16 with 70 rows. It was written Dec 26 15:49, so it holds only the Dec 24–25 games, before the sealed window.

| Extract | Rows | Span | Used in |
|---|---:|---|---|
| `CLA-182_scripts/panel.jsonl`: graded tracker legs, last pre-game bid/ask | 31,103; 28,537 tight (width ≤ 5c, bid > 0) | Dec 3–25, 2026 (NBA, NCAAB, NHL) | T1 |
| `CLA-174_scripts/panel_dec26.jsonl` | 1,229 tight | Dec 26 (NBA, NHL) | T1 holdout date |
| `CLA-057_scripts/dataset_a_dedup.jsonl`: placed contracts | 9,751 | Sep 23 – Dec 25 | T1 placed |
| `CLA-053_scripts/box_rows.jsonl` NBA boxes | 7,606 | Oct 20 – Dec 26 (UTC), 2026-27 | T2–T5 |
| `CLA-069_scripts/pbp_game_2027.jsonl` NCAAB player boxes | 2,746 games | Nov 1 – Dec 23 | T2, T3, T5 |
| `CLA-068_scripts/games.jsonl` NHL skater boxes | 600 games | Sep 29 – Dec 22 (preseason dropped) | T2–T5 |
| `CLA-066_scripts/pg.jsonl` NFL weekly player rows | 2020 – 2026 wk 16 | multi-season | T2, T3, T5 |
| `CLA-055_scripts/legs_graded.jsonl` Dabble legs | 704 graded | Nov 28 – Dec 11 | T4 |

**Prop-eligible rows (T2/T3/T5).** For player-game *i*, I take the prior window (last 20 games in NBA and NHL, 15 in NCAAB, 16 in NFL), using games on strictly earlier dates only, and require at least 10 prior games. Eligibility uses window means as a stand-in for "this player gets a line": NBA min ≥ 20 plus a stat floor (pts ≥ 8, reb ≥ 3, ast ≥ 2, 3PM ≥ 1); NCAAB min ≥ 22 plus pts ≥ 8, reb ≥ 4, ast ≥ 2; NHL SOG ≥ 1.5, points ≥ 0.4; NFL targets ≥ 4 (WR/TE/RB) for receptions and receiving yards, carries ≥ 8 for rushing, attempts ≥ 20 (QB) for passing (`props_xsport.py`, `ELIG`).

**Splits.** Within each sport-stat cell, the first half of dates is the tune set and the second half is the test set. NFL dates are season-weeks. Standard errors are clustered by date.

**Benchmarks.** For Kalshi legs the benchmark is the tight mid. For model-internal tests (T2, T3) it is the symmetric normal (T2) or a 10-game half-life (T3). Hit rate, Brier score and sample sizes are reported throughout.

**Limits.** The NBA, NCAAB and NHL boxes cover one season (about 30–35 games per player), so half-lives of 40 or 80 games reduce to the season-to-date mean there. Player prop lines are not on disk for four sports, so in T2 the line is the player's prior median, a stand-in for a book line (§6.4).

---

## 4. EXT-003 across sports (T1, `bands_xsport.py`)

### 4.1 Price band by sport (tight tracker legs, Dec 3–25)

| Sport | Band | n | Games | Hit | Mid | Ask | Hit − mid (pp) | Hit − ask (pp) |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| NBA | 50–70 | 991 | 109 | 65.5 | 64.8 | 65.6 | +0.7 ± 1.7 | −0.1 ± 1.7 |
| NBA | 70–80 | 3,935 | 109 | 75.6 | 74.9 | 75.7 | +0.7 ± 0.6 | −0.1 |
| NBA | 80–90 | 5,206 | 109 | 85.2 | 85.1 | 86.0 | 0.0 ± 0.6 | −0.8 |
| NBA | 90–95 | 2,517 | 109 | 92.3 | 92.2 | 93.0 | +0.2 ± 0.5 | −0.7 |
| NBA | 95+ | 885 | 109 | 96.1 | 96.2 | 97.2 | −0.1 ± 0.7 | −1.1 |
| NCAAB | <30 | 12 | 11 | 8.3 | 25.3 | 26.2 | −16.9 ± 9.2 | −17.8 |
| NCAAB | 30–50 | 282 | 187 | 47.5 | 43.9 | 44.5 | +3.7 ± 3.3 | +3.0 |
| NCAAB | 50–70 | 1,605 | 631 | 63.1 | 62.0 | 62.7 | +1.1 ± 1.6 | +0.4 ± 1.6 |
| NCAAB | 70–80 | 2,049 | 677 | 76.8 | 75.1 | 75.9 | +1.7 ± 0.6 | +0.9 ± 0.6 |
| NCAAB | 80–90 | 3,503 | 692 | 85.0 | 85.3 | 86.3 | −0.2 ± 0.6 | −1.3 |
| NCAAB | 90–95 | 2,938 | 674 | 91.9 | 92.2 | 93.5 | −0.3 ± 0.6 | −1.5 |
| NCAAB | 95+ | 2,503 | 672 | 97.6 | 96.7 | 97.9 | +0.8 ± 0.4 | −0.3 |
| NHL | 50–70 | 239 | 86 | 62.8 | 65.2 | 65.9 | −2.4 ± 3.0 | −3.1 |
| NHL | 70–80 | 499 | 99 | 75.0 | 74.9 | 75.7 | +0.1 ± 2.5 | −0.7 |
| NHL | 80–90 | 874 | 99 | 87.9 | 85.3 | 86.2 | +2.5 ± 1.7 | +1.7 |
| NHL | 90–95 | 446 | 97 | 91.9 | 92.0 | 92.9 | −0.1 ± 1.3 | −1.0 |
| NHL | 95+ | 23 | 20 | 95.7 | 95.5 | 96.8 | +0.2 ± 4.8 | −1.2 |

The 50–70c band is at its mid in all three sports. The "+15–31%" claim does not transfer. The under-30c exclusion cannot be tested: tight under-30c legs barely exist (NCAAB 12, NBA 0, NHL 0), because our trackers do not log them. The one cell that clears two standard errors, NCAAB 70–80 (+1.7 ± 0.6, z 2.8), sits below the multiple-testing bar (§11) and is a game-line band that no ticket rule uses.

### 4.2 Side at 80c+ (the "resting NO against YES-heavy flow" claim)

| Sport | Side | n | Hit | Mid | Hit − mid | Hit − ask |
|---|---|---:|---:|---:|---:|---:|
| NBA | YES | 2,780 | 87.7 | 87.2 | +0.5 ± 0.7 | −0.3 |
| NBA | NO | 5,828 | 88.7 | 88.8 | −0.2 ± 0.5 | −1.0 |
| NCAAB | YES | 3,027 | 89.4 | 89.8 | −0.4 ± 1.0 | −1.6 |
| NCAAB | NO | 5,917 | 91.5 | 91.3 | +0.3 ± 0.6 | −0.9 |
| NHL | NO | 1,340 | 89.3 | 87.7 | +1.6 ± 1.1 | +0.7 |

The market shows no NO-side premium in NBA or NCAAB. NHL NO (all points-NO) is the same +1.6–1.8 pp lead CLA-174 and CLA-545 already logged. It is not new, and it is z 1.5 here.

### 4.3 Walk-forward band × side offset vs the mid

Offset = sum of (y − mid) in the cell over strictly earlier dates, divided by (n + 200). The first date is not scored.

| Sport | Brier diff, all legs | n | Brier diff, mid ≥ 85c | n |
|---|---:|---:|---:|---:|
| NBA | +0.000147 ± 0.000055 | 13,140 | +0.000063 ± 0.000041 | 6,039 |
| NCAAB | +0.000197 ± 0.000124 | 12,465 | +0.000119 ± 0.000073 | 7,216 |
| NHL | +0.000372 ± 0.000232 | 1,827 | +0.000551 ± 0.000407 | 834 |

Positive means worse than the mid. It is worse in every sport.

### 4.4 Dec 26 holdout date (tight legs, binomial SE)

| Cell | n | Games | Hit | Mid | Ask |
|---|---:|---:|---:|---:|---:|
| NBA 50–70 | 61 | 8 | 68.9 | 64.2 | 65.0 (SE 6.1) |
| NBA 85–95 | 378 | 8 | 90.2 | 89.8 | 90.7 (SE 1.6) |
| NBA 95+ | 62 | 8 | 95.2 | 96.1 | 97.2 (SE 2.5) |
| NHL 85–95 | 124 | 11 | 94.4 | 90.2 | 91.1 (SE 2.7) |

This is one date, and it agrees with the pooled table within noise.

### 4.5 Placed contracts, 80–96c ask (Dataset A, date-clustered)

| Sport | Side | Class | n | Dates | Hit | Ask | Hit − ask |
|---|---|---|---:|---:|---:|---:|---:|
| NBA | YES | `*PROT` | 454 | 6 | 83.3 | 88.3 | −5.1 ± 1.1 |
| NBA | YES | standard | 1,427 | 33 | 88.8 | 88.3 | +0.5 ± 0.9 |
| NBA | NO | standard | 1,898 | 23 | 89.2 | 88.9 | +0.3 ± 0.7 |
| NFL | YES | `*PROT` | 36 | 3 | 69.4 | 86.3 | −16.9 ± 6.7 |
| NFL | YES | standard | 94 | 14 | 84.0 | 85.7 | −1.7 ± 2.6 |
| NFL | NO | standard | 354 | 9 | 86.4 | 87.6 | −1.2 ± 1.7 |
| NHL | NO | standard | 949 | 20 | 88.9 | 87.9 | +1.0 ± 1.2 |
| NHL | YES | standard | 47 | 9 | 91.5 | 87.1 | +4.4 ± 4.7 |
| NCAAB | YES | standard | 232 | 12 | 83.6 | 88.8 | −5.2 ± 2.0 |
| NCAAB | NO | standard | 276 | 10 | 89.1 | 89.5 | −0.3 ± 2.1 |
| NCAAF | YES | standard | 32 | 3 | 90.6 | 91.2 | −0.6 ± 9.9 |

MLB: 9 placed contracts, all with a null ask. NCAAF: 294 of about 340 placed contracts have a null ask.

**Reading.** Our placed YES legs under-perform. The cause is two known classes: `*PROT` YES under 96c (CLA-559, CLA-296) and NCAAB standard YES (already excluded from live tickets). Standard YES legs in NBA, NFL and NHL hit at the ask. The "YES-biased flow" premise has no market-level counterpart in any sport we trade. The only YES bias is our own selection.

### 4.6 Combo multiplier efficiency

Paying the ask compounds across legs. At the 90–95c band averages, sixteen independent legs are worth (hit / ask)^16 of the stake: NBA 0.886, NHL 0.842, NCAAB 0.765. So a $10.00 stake buys $8.86, $8.42 or $7.65 of value at the asks, before any RFQ effect. Kalshi combo prices come from RFQ fills, not a product of asks (CLA-547: fill ≈ A + f, sport-blind), so this is a bound on what per-leg taker pricing costs, not a ticket price. A resting-order execution study (EXT-003's probe-then-maker step) remains untestable: no real resting fills are on disk, and research workers may not send RFQs or orders (GB-145).

---

## 5. EXT-002 across sports (T3, `props_xsport.py`)

### 5.1 Best half-life by sport and stat (tune half, then scored on the test half)

MSE is next-game squared error of an EWMA over at most 80 prior games, with h ∈ {2, 5, 10, 20, 40, 80} games. "Composite" = volume EWMA(h_v) × rate EWMA(h_r), where volume is minutes (NBA/NCAAB), targets, carries or attempts (NFL), and the grid is 6 × 6.

| Cell | Tune best h | Test MSE at h 10 | Best h − h 10 (test) | Composite (h_v, h_r) | Composite − h 10 | Composite − best single h |
|---|---:|---:|---:|---|---:|---:|
| NBA pts (n 1,068 test) | 80 | 45.33 | +0.58 ± 0.15 (**worse**) | (10, 80) | +0.26 ± 0.19 | −0.32 ± 0.10 |
| NBA reb | 80 | 7.165 | −0.010 ± 0.044 | (10, 80) | −0.043 ± 0.033 | −0.033 ± 0.028 |
| NBA ast | 40 | 4.924 | +0.010 ± 0.016 | (10, 80) | −0.025 ± 0.018 | −0.035 ± 0.008 |
| NBA 3PM | 80 | 2.279 | +0.017 ± 0.008 | = single | — | — |
| NCAAB pts (n 3,252) | 80 | 41.08 | +0.097 ± 0.051 | (80, 20) | +0.004 ± 0.033 | −0.093 ± 0.032 |
| NCAAB reb / ast | 80 | 7.89 / 4.55 | −0.013 / −0.005 (null) | = single | — | — |
| NHL SOG (n 3,593) | 80 | 2.336 | −0.005 ± 0.007 | no TOI on disk | — | — |
| NHL pts (n 4,038) | 80 | 0.647 | −0.005 ± 0.004 | — | — | — |
| **NFL rush yds** (n 2,199) | **5** | 1,217 | **−35.7 ± 9.8 (−2.9%)** | = single | — | — |
| **NFL pass yds** (n 1,623) | **5** | 7,274 | **−178 ± 55 (−2.5%)** | = single | — | — |
| **NFL receptions** (n 5,374) | **5** | 5.098 | **−0.057 ± 0.021 (−1.1%)** | = single | — | — |
| NFL rec yds | 10 | 1,094 | 0 (tune picked 10) | = single | — | — |

**What transfers:**
- The DARKO pattern of "minutes short, rate long" appears in NBA (10/80) and NCAAB points (80/20; NCAAB minutes are steadier). Its gain over the best single half-life is 0.2–0.7% of MSE. It does not beat a plain 10-game half-life on the later half of the season. In NBA points, the long half-life picked in October and November **lost** in December (+0.58 ± 0.15): within one season the best window drifts as more games accumulate.
- NFL is the only sport with several seasons of data. There, one short half-life (5 games) beats 10 for every volume-driven stat on later seasons, with z −2.8 to −3.6. Splitting volume from rate adds nothing in NFL: the composite grid always chose h_v = h_r, which is the single half-life.
- NHL: no information beyond the season mean, consistent with CLA-068/CLA-120, where production pmfs already sit at this level.

**What it means for legs.** A 1–3% MSE gain is a few tenths of a percentage point on a rung probability. CLA-189 and CLA-190 already showed that an NBA half-life projection loses to the Kalshi mid at 90c+, and NFL has 0% tracker coverage (CLA-557), so the NFL gain cannot yet be scored against prices. Expected effect on leg hit probability: under 0.5 pp, unverified against the market.

### 5.2 MLB and NCAAF

There are no readable per-game player boxes: `research/mlb_specialist/data/box_pit` and `box_bat` are empty, and no NCAAF player extract exists. The MLB specialist's K/outs walk-forward (`research/mlb_specialist/backtests/k_outs_walkforward.py`, results in `k_outs_results*.json`) uses its own rolling windows. I did not reopen it here, so the MLB half-life row is untested.

### 5.3 The "who plays" prior (EXT-002b) by sport

| Sport | Analog of the NHL goalie-start prior | Data on disk | Expected effect on leg hit | Status |
|---|---|---|---|---|
| NHL | Opposing starter probability | `CLA-190_scripts/nhl_goalie_start_wf.jsonl` | Measured null, wrong sign (CLA-198: 77/80 NO ceilings vs a likely backup) | Closed |
| MLB | Opener or bulk use, pitch-count leash | Specialist features; CLA-532/539 extracts | Leash SD predicts short starts, but K floors are priced (CLA-532) | Closed |
| NFL | Questionable or Doubtful tag, then inactives at T−90 min | Weekly CSVs; no tracker legs | Moves voids and teammate volume; CLA-524: snap jumps carry 64% | Untestable on legs (0% tracker coverage) |
| NBA | Day-to-day or questionable status, rest | `panel.jsonl` `inj` field | 80c+ cells n 27–90: NO + DTD −1.5, NO + Q +4.1, YES + DTD +6.8 vs mid. Noise-level. Availability mostly decides voids (CLA-553) | Shadow already (CLA-557 S557-1) |
| NCAAB | Starter or minutes availability | No injury feed (`inj` is None on all NCAAB legs) | Unknown | Untestable |
| NCAAF | Bowl opt-outs, QB transfers | CLA-531 | Priced | Closed |

---

## 6. EXT-001 across sports

### 6.1 Game totals (from CLA-198; not re-run)

The close is a median in all six sports. The mean sits above it by 0.42 runs in MLB and 0.45 points in NFL, and the gap is zero in NBA and NCAAB. For tail-total boosters this means a symmetric normal (`research/live_snipe/prewarm_pool.py:863-897`, `TOTAL_SD`) is right on NFL NO-over ceilings up to 17 points, 0.9 pp too high at 21, and 1.8–2.6 pp too low on NFL floors. MLB has the same shape. Kalshi's NFL ladder already prices it.

### 6.2 Player props: side-specific tails (T2)

Line stand-in L = the player's prior median M. σ = the prior-window SD. YES floor hit = y > M − kσ. NO ceiling hit = y < M + kσ. A symmetric normal claims Φ(k) on both sides (93.32% at k = 1.5, 97.72% at k = 2.0). "Side table" = the empirical hit rate on the tune half, scored on the test half.

| Cell | n | (μ − M)/σ | Floor 1.5σ | Ceiling 1.5σ | Floor 2σ | Ceiling 2σ | Side table − symmetric, Brier ×10⁴ at 1.5σ | At 2σ |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| NBA pts | 1,873 | 0.06 | 92.6 | 88.3 | 97.3 | 93.9 | −1.6 ± 7.2 | −0.2 ± 3.1 |
| NBA reb | 1,740 | 0.05 | 91.8 | 90.2 | 97.1 | 94.3 | +3.7 ± 4.8 | +6.0 ± 3.1 |
| NBA ast | 1,504 | 0.09 | 93.6 | 87.7 | 97.9 | 93.9 | −14.5 ± 4.9 | −6.6 ± 3.4 |
| NBA 3PM | 1,613 | 0.09 | 94.5 | 88.0 | 98.8 | 93.1 | −17.1 ± 4.1 | −9.4 ± 3.4 |
| NCAAB pts | 3,962 | 0.05 | 91.0 | 88.7 | 96.6 | 93.4 | −12.6 ± 2.8 | −10.1 ± 1.5 |
| NCAAB reb | 2,384 | 0.08 | 89.2 | 90.9 | 95.7 | 95.1 | +5.2 ± 3.3 | −1.2 ± 1.5 |
| NCAAB ast | 2,440 | 0.11 | 92.2 | 87.8 | 97.6 | 92.8 | −15.1 ± 3.5 | −11.1 ± 2.5 |
| NHL SOG | 6,621 | 0.12 | 94.4 | 89.4 | 98.8 | 94.1 | −9.4 ± 1.8 | −6.8 ± 1.9 |
| NHL pts | 7,377 | 0.32 | 96.8* | 86.4 | 99.6* | 92.1 | −23.6 ± 4.4 | −8.8 ± 3.3 |
| NFL receptions | 10,687 | 0.09 | 92.5 | 89.6 | 97.7 | 94.5 | −8.0 ± 1.8 | −6.0 ± 1.1 |
| NFL rec yds | 10,687 | 0.14 | 95.3 | 89.2 | 99.1 | 93.9 | −11.4 ± 1.9 | −8.9 ± 1.2 |
| NFL rush yds | 4,277 | 0.13 | 95.2 | 89.4 | 98.8 | 93.7 | −10.8 ± 2.6 | −10.0 ± 1.9 |
| NFL pass yds | 3,035 | −0.03 | 86.9 | 92.1 | 94.0 | 96.6 | −23.5 ± 6.0 | −7.4 ± 2.2 |

\* For many NHL point-getters M − kσ falls below 0, so that floor is no market. Treat the NHL points floor column as an upper bound.

**Findings:**
1. **The right tail is fatter in every count and yardage stat, in all four sports.** Two σ above the median, ceilings hit 92.1–95.1%, against 97.7% claimed by the symmetric curve. Floors hit 95.7–99.6%. Signs agree between tune and test halves in every cell (`props_xsport.json`, `*_tune` / `*_test`).
2. **NFL passing yards runs the other way.** The left tail is fatter (floor 94.0%, ceiling 96.6%): injury exits, blowout benchings and weather pull QB yardage down. Rebounds in NBA and NCAAB are fat on both sides, so σ from a 15–20-game window understates their spread.
3. At 2σ, a walk-forward side-specific table has a lower Brier score than the symmetric normal in 12 of 13 cells, by more than 2 SE in 9. The exception is NBA rebounds. Centring at the mean instead of the median also beats the symmetric curve, but the side table beats mean-centring on ceilings (`tab_vs_mu` columns in the JSON). This is the EXT-001 claim, carried from game totals to props.

### 6.3 Does the market price it? (Kalshi tracker, tight, mid ≥ 85c)

| Sport | Class | n | Hit | Mid | Hit − mid | Hit − ask |
|---|---|---:|---:|---:|---:|---:|
| NBA | NO ceiling | 4,385 | 91.3 | 91.0 | +0.3 ± 0.4 | −0.6 |
| NBA | YES floor | 1,840 | 91.0 | 89.7 | +1.3 ± 0.8 | +0.4 |
| NHL | NO ceiling | 960 | 89.6 | 89.8 | −0.2 ± 1.1 | −1.1 |

Yes. Kalshi ceiling mids already carry the fat right tail. The NBA floor cell (+1.3, z 1.7) is under the bar and conflicts with the placed-contract result (`*PROT` YES under 96c fails), so it is not a lead. **Consequence:** the T2 finding is a guard on any model or audit probability built from a symmetric σ, not a source of edge. It also matches the standing practice of reading the leg probability from the mid and of distrusting NO ceilings that look safe on a box-score model (CLA-321: NO ceilings 8 pp under the ask; CLA-550: count sports have a fat right tail).

### 6.4 Dabble single line (T4, T5)

**T4: where Dabble lines sit** (`dabble_line_anchor.py`; 400 graded Nov 28 – Dec 11 legs joined to strictly prior boxes):

| League | n | Mean (line − prior mean) | Mean (line − prior median) | Mean \|line − mean\| | Mean \|line − median\| |
|---|---:|---:|---:|---:|---:|
| NBA | 99 | −0.04 | +0.14 | 0.58 | 0.67 |
| NHL | 301 | +0.02 | +0.20 | 0.37 | 0.51 |

Dabble lines track the prior mean, not the median. Lines are half-points, so this is approximate.

**T5: under rate at the half-point line nearest the prior mean** (all prop-eligible player-games, prior data only):

| Cell | n | P(under) | E[y − prior mean] |
|---|---:|---:|---:|
| NBA pts | 1,873 | 50.9 ± 1.0 | +0.34 |
| NBA reb | 1,740 | 57.7 ± 1.2 | −0.15 |
| NBA ast | 1,504 | 54.5 ± 1.1 | +0.05 |
| NBA 3PM | 1,613 | 56.9 ± 1.0 | +0.02 |
| NCAAB pts / reb / ast | 3,962 / 2,384 / 2,440 | 54.0 / 61.8 / 59.0 | −0.24 / −0.44 / −0.10 |
| NHL SOG | 6,621 | 57.2 ± 0.6 | −0.09 |
| NHL pts | 7,377 | 59.9 ± 0.7 | −0.06 |
| NFL receptions / rec yds / rush yds / pass yds | 10,687 / 10,687 / 4,277 / 3,035 | 59.0 / 59.8 / 59.7 / 53.5 | −0.23 / −2.67 / −3.20 / −8.97 |

The under side of a mean-anchored line wins 54–62% in every count stat except NBA points. In NBA, NCAAB assists and NHL this comes from skew alone, since E[y − mean] ≈ 0. In NFL yardage and NCAAB rebounds part of it is a shortfall against the trailing mean: the eligibility screen selects players with a high trailing mean, and roles change. A real book line is a projection, not a trailing mean, so these are base rates, not leg probabilities.

**Is it already used?** Yes, and over-used. The Dabble engine picks "less" on 559 of 704 legs. Its claimed probability is too high (NHL less: claimed 71.9%, hit 59.4%, n 229; NBA less: claimed 63.0%, hit 57.1%, n 305). Walk-forward, blending the engine p 50/50 with the player's prior-20 frequency of landing on the picked side gives NHL Brier −0.0130 ± 0.0097 (n 270, 17 dates) and NBA −0.0026 ± 0.0072 (n 74). Both are null. **Expected effect on Dabble 16-leg accuracy:** none provable now. The direction says to shrink "less" probabilities toward a 0.57–0.62 base rate when ranking, not to pick more unders. Slips stay at exactly 16 legs.

---

## 7. Per-sport transfer sheets

Each sheet gives the analog, the data, the expected effect on leg hit probability, and the test plan. "Mid" means the tight Kalshi mid.

### NBA
- **Analogs:** EXT-001 → fat right tail on points, assists, 3PM and PRA ceilings. EXT-002 → minutes h 10 × rate h 80. EXT-003 → band and side null.
- **Data:** 2026-27 boxes (`CLA-053`); 14,341 tracker legs; Dec 26 legs; Dataset A.
- **Expected effect:** 0 pp against the mid on legs. Guard only: a symmetric-σ model overstates 2σ NO ceilings by about 3.5–4.6 pp.
- **Test plan:** (1) Join `cla569.ext_transfer.v1` rows to the forward tracker for every NBA NO-ceiling leg at 85c+. Score the mid against the side table at the leg's k bucket. Unit = player-game; cluster by date. Need at least 30 forward dates. (2) Re-score half-lives with the 2025-26 box (`data/nba_factors/summary_slim`) as a second-season fold.

### NCAAB
- **Analogs:** props as NBA (fat right tail on points and assists). Kalshi NCAAB legs are game lines, so EXT-001 applies through totals (zero gap, CLA-198).
- **Data:** 2,746 games of player boxes; 14,626 tracker game-line legs.
- **Expected effect:** none on live tickets. NCAAB legs stay excluded from live Kalshi tickets by standing order.
- **Test plan:** research only. Score the 70–80c game-line band (+1.7 ± 0.6) forward as a multiple-testing check. Expect it to regress.

### NHL
- **Analogs:** fattest right tail of all on points (2σ ceiling 92.1%). The goalie-start prior is closed. Half-life is flat.
- **Data:** 600 games of skater boxes; 2,136 tracker legs (all points NO); production pmfs (`CLA-068_scripts/prod.jsonl`).
- **Expected effect:** NO-ceiling probabilities from any symmetric rule run about 5.6 pp too high at 2σ. Production NHL pmfs are negative binomial or Poisson (CLA-068 README), so they already skew. The points-NO mid-low lead (+1.6) is CLA-545's, not new.
- **Test plan:** compare production pmf ceiling probabilities with the side table and with the mid, on points NO legs at 85c+, forward. Report the Brier difference against the mid.

### NFL
- **Analogs:** EXT-001 → right tail on receiving and rushing yards, **left tail on passing yards**. EXT-002 → h 5 for volume stats. EXT-003 → placed-contract result only.
- **Data:** weekly rows 2020 – 2026 wk 16; Kalshi NFL ladders snapshot (CLA-198); no NFL tracker legs.
- **Expected effect:** for `*PROT` YES receiving and rushing floors, a symmetric σ rule under-rates the floor by 0–1.4 pp at 2σ (receptions 0.0, rushing yards 1.1, receiving yards 1.4). Passing-yards floors are about 3.7 pp less safe than symmetric. This is the one sport-specific sign flip worth carrying into the audit. NFL `*PROT` YES under 96c still fails on placed legs (−16.9 ± 6.7, 3 dates).
- **Test plan:** (1) Start logging NFL prop legs in the forward tracker. This is the blocker: 0% coverage. (2) Shadow the h 5 projection and the side table on NFL prop ladders snapshot by snapshot, graded after kickoff. Score against the mid at the same rung.

### NCAAF
- **Analogs:** game-total skew (309 games, unresolved). Opt-out availability (priced).
- **Data:** too thin. 294 of about 340 placed contracts have no ask.
- **Expected effect:** unknown.
- **Test plan:** none worth compute until bowl-season ladders accumulate. Revisit with the 2027 season.

### MLB
- **Analogs:** over tail fatter on game totals (ceilings 86.3%, floors 92.7% at 5.25 runs; CLA-198). K-prop skew is likely but unmeasured here.
- **Data:** totals by game (CLA-113 `games_mlb.jsonl`); specialist backtests; no player boxes readable.
- **Expected effect:** for an MLB tail-total NO-over booster, the side table is about 6 pp less safe than the floor at the same distance. Never use MLB over-ceilings as "independent extreme" boosters without the side table. MLB is out of season now.
- **Test plan:** in season (Apr 2027), re-run T2 on pitcher K and outs from the specialist's box data with season folds 2024 → 2025 → 2026.

---

## 8. What this means for winning legs

- **Protected star floors (`*PROT` YES).** No change. The side tables say symmetric σ under-rates YES floors on right-skewed stats. Even so, `*PROT` YES under 96c still loses 5–17 pp to the ask on placed legs. The class rule (96c+ only, CLA-559/296) matters more than any distribution shape. Protected Picks stay on every Kalshi parlay, and `*PROT` stays mandatory on every YES player prop.
- **Right-tail breakouts.** The T2 table is the clearest statement of why NO ceilings are the riskier side: two σ from the median, the over tail holds 2–7× the mass of the under tail in count and yardage stats (NBA points 6.1% vs 2.7%; NFL receiving yards 6.1% vs 0.9%). If a ceiling leg is ever used and the safer rung is at its exposure cap, switch to a different player. Do not drop to a tighter rung.
- **Independent extreme tail-total boosters.** Carry the CLA-198 NFL/MLB side table into booster vetting. In NHL, the NO Over 9.5 booster depends on the over tail, which is the fat one, so the existing goalie, xG and referee filters stay necessary. Nothing here loosens them.
- **Dabble 16-leg accuracy.** Lines are mean-anchored. Unders win 54–62% as a base rate, and the engine already over-claims them. Shadow a shrink only (S569-3).
- **Combo multiplier efficiency.** Taker pricing costs 11–24% of a 16-leg ticket's value at 90–95c asks (§4.6). EXT-003's maker execution cannot be tested without real resting fills, and research workers may not place them.
- **Pre-bet and post-mortem audit.** Log `p_side_table`, `skew_sd`, `k_bucket`, `price_band` and `quote_role` per leg (§9). In a post-mortem, a NO-ceiling miss at k ≥ 1.5 on a right-skewed stat is an expected tail event, not a model failure.

---

## 9. Shadow output and prototype

Prototype: `CLA-569_scripts/cla569_shadow_proto.py` (`--selftest` passes). It is research only and imported by nothing.

**Schema `cla569.ext_transfer.v1`** (one row per candidate leg, written before placement, never read by live code):

| Field | Type | Definition |
|---|---|---|
| `schema` | str | `cla569.ext_transfer.v1` |
| `leg`, `sport`, `stat`, `side`, `as_of` | str | Ticker; core sport; stat key; `yes` (floor) or `no` (ceiling); quote time (UTC) |
| `mid`, `quote_width`, `quote_role_ask_minus_mid` | float | Tight mid; ask − bid; ask − mid |
| `price_band` | str | One of `0-30`, `30-50`, `50-70`, `70-80`, `80-90`, `90-95`, `95-100` |
| `ext003_band_offset` | float | Always 0.0 (offsets lost to the mid, §4.3) |
| `median_prior`, `mean_prior`, `sd_prior` | float | Over the player's last 20 games, strictly before `as_of` |
| `skew_sd` | float | (mean − median) / sd |
| `k`, `k_bucket` | float | Rung distance from the prior median in sd units (floor: (M − rung)/sd; ceiling: (rung − M)/sd). Bucket ∈ {1.0, 1.5, 2.0}, or null outside [0.75, 2.25) |
| `p_symmetric_normal` | float | Φ(k_bucket) |
| `p_side_table`, `side_table_n` | float, int | Walk-forward side table: cell hits plus 200 pseudo-counts at Φ(k), legs graded strictly before `as_of` |
| `gap_table_minus_symmetric_pp` | float | 100 × (p_side_table − p_symmetric_normal) |
| `proj_halflife`, `halflife_used` | float, [h_v, h_r] | Per-sport half-life projection (§5.1) |
| `p_use` | float | **Always the mid.** The shadow never changes it |
| `flags` | list | See below |
| `shadow_stake_usd` | float | 0.0 |

**Flags:**
- **S569-1** `symmetric_overstates_ceiling`: `side = no` and `gap_table_minus_symmetric_pp ≤ −2.0`. Audit only. It tells a reviewer that any model claim built on symmetric σ is too high for this ceiling.
- **S569-2** `nfl_short_halflife`: NFL volume stats. Show the h 5 projection beside production. Log only until NFL tracker coverage exists.
- **S569-3** `dabble_less_shrink`: on Dabble "less" legs, log p_shrunk = 0.5 × engine p + 0.5 × prior-20 frequency, for ranking comparison only.

**Pseudocode for the side table (walk-forward):**
```
table = {}                          # key (sport, stat, side, k_bucket) -> [hits, n]
for slate_date in chronological order:
    for leg in legs(slate_date):    # predict first, using only earlier-graded rows
        row = shadow_row(leg, history_before(leg.as_of), table)
        emit(row)
    for leg in graded(slate_date):  # update after the slate settles
        table.update(leg.sport, leg.stat, leg.side_class, leg.k_bucket, leg.hit)
```

---

## 10. Promotion criteria (none met)

A shadow field can be proposed to Blaine for live use only if **all** of these hold:
1. **Forward, against prices.** On legs not used to build the table, the field's probability beats the tight mid in Brier, with forward t ≥ 3.0, date-clustered, at 85c+ and at 90c+ separately, net of the 1–1.5 pp half-spread.
2. **Holdout.** It also wins on one untouched holdout block. The Dec 27+ results stay sealed until Backtest 05 is done.
3. **Stability.** The sign agrees in both halves of the forward window and in every sport where it is applied. Applying it to a sport where it is untested is not allowed.
4. **Ticket replay.** In a replay of the 16-leg ranking at fixed rules (Protected Picks on, `*PROT` on every YES prop, player switch at exposure caps), it adds at least 1 leg hit per 100 legs without raising same-player exposure.
5. **Multiple testing.** Every looked-at cell is in the ledger (§11) and the result survives Bonferroni.
6. **Sign-off.** Blaine sees it and says yes. Until then nothing touches live parlays, Dabble slips or live model code.

---

## 11. Multiple-testing ledger for this brief

| Test | Cells looked at |
|---|---:|
| T1 bands (3 sports × 7), side (6), class (6), walk-forward (6), Dec 26 (8), placed (≈ 60 band cells + 11 class rows) | ≈ 104 |
| T2 13 stats × 3 k × 3 comparisons | 117 |
| T3 13 stats × 3 contrasts | 39 |
| T4 + T5 Dabble and under rates | ≈ 30 |
| **Total** | **≈ 290** (Bonferroni two-sided 5% → \|z\| ≥ 3.9) |

Cells past |z| 3.9: T2 side-table and mean-centring gains (model-internal, against a stand-in line; e.g. NHL pts tab − sym at 1σ z −5.6, NFL rec yds at 1.5σ z −6.0) and the known `*PROT` YES under 96c placed result (NBA z −4.7). None is a gain against the Kalshi mid. NFL half-life (z −3.6) and the NBA DARKO composite (z −4.2 against the best single h, null against h 10) are model-side only. **Promotions: 0.**

---

## 12. Disposition for the Freebuff Pro queue (recommendation; queue not edited)

| Item | Recommendation | Reason |
|---|---|---|
| EXT-001 | Close as answered | Totals (CLA-198, six sports) and props (this brief, four sports) are both measured. The market prices both |
| EXT-002 | Narrow to one optional Agent37 job: 2025-26 → 2026-27 season folds for NBA and NHL half-lives and prop calibration on lowered YES and tail NO rungs, from the parquet panels | This is the only part no brief has covered. Leg value is expected at or under 0.5 pp |
| EXT-003 | Close as answered | Null in every sport with prices. The maker leg needs real resting fills, which research workers may not create |

---

## 13. Verified, hypothesized, not verified

**Verified (computed this run from files on disk):** every number in §4, §5.1, §6.2–6.4 and the T4/T5 tables. Script outputs: `bands_xsport.json`, `props_xsport.json`, `halfpoint_mean_line.json`, `dabble_line_anchor.json`. Queue status of EXT-001/002/003. `prewarm_pool.py` uses `_phi` only for team totals, margins and total alt lines (`research/live_snipe/prewarm_pool.py:837, 858, 863-904`). I found no symmetric-normal pricing of player props there (grep of `research/live_snipe/*.py`, Dec 28 02:45).

**Hypotheses, untested:** the NFL h 5 projection improving NFL prop legs against the mid; MLB K-prop skew; the NCAAF total tail shape; whether Dabble's line rule is "mean" by design or a projection that happens to sit near the trailing mean.

**Not verified / caveats:**
- In T2 the line is the player's prior median, not a book line. T2 measures distribution shape. The market check (§6.3) covers NBA and NHL only.
- The Dabble `pm` field is taken as the engine's claimed probability, following the CLA-055 extract. Its exact provenance was not re-checked.
- NBA box dates are UTC game times shifted 8 hours for the Dabble join. A few late games may join to the wrong slate date.
- Single-season data in NBA, NCAAB and NHL caps the half-life grid's meaning at about 30 games.
- Line numbers refer to files as read on Dec 28, 2026, 02:30–02:55 PST.

## 14. Safety statement

I opened no database (no `*.db`, `-wal`, `-shm` or snapshot), ran no recursive search of `data/`, and opened no game result from Dec 27, 2026 onward. I edited no production file and wrote only this report and files under `research/claude_architect/reports/CLA-569_scripts/`. I placed nothing, sent no RFQ, started or stopped no process, ran no state-changing git command, and read or printed no credential. Scope is the six core sports only.
