# CLA-587 — Cross-Sport Transfer follow-through on CLA-544 ("By sport")

**Worker 4, Claude Architect. Written Dec 28, 2026, 03:53–04:45 PT. Research only.** I placed no bets, created or accepted no RFQs, edited no production code, restarted nothing, and opened no SQLite database. I read no result for any game dated Dec 27, 2026 or later. ESPN scoreboard files were read only up to `2026-12-26.json`. Python needed approval in this runner, so every number comes from inline `jq` programs. They are saved in `CLA-587_scripts/README.md` and their outputs sit beside them.

---

## 0. Bottom line

CLA-544 left two shadow leads and one open gap. S544-1 is that core-4 full-game and team total NO at 85¢+ beat the ask by about 6 pp. S544-2 is that NHL player-points NO at 80–85¢ beat the mid by 6.3 pp. The gap: S544-1 had **no check outside our own placed legs** in NBA or NHL. This follow-through fills that gap with sportsbook data. It joins every placed total leg to the DraftKings closing line and asks whether Kalshi priced the tail cheaply.

1. **Kalshi priced core-4 extreme-total NO legs at the book-implied tail, so S544-1 has no pricing mechanism.** 75 placed NBA and NHL total NO legs at 85¢+ joined to a book line or an exact-score baseline. Their mean ask was 0.895 and the book-implied probability 0.886, so the ask was 0.9 pp *richer* than the book. Yet they hit 72/75 (0.960). By sport, at 85¢+:
   - NBA full-game total: ask 0.890, book normal 0.880, book empirical 0.886, hit 26/28.
   - NBA team total: ask 0.889, book 0.869, hit 18/18.
   - NHL full-game total: ask 0.904, exact-score baseline 0.902, hit 28/29.

   The hits beat the book by +4.9, +13.1 and +6.4 pp (game-clustered z 0.93, 2.24, 1.94). The book model loses to the ask on Brier in NBA and wins in NHL, and no ΔBrier reaches |z| 1.5. **Kalshi pays nothing extra here.** The excess came from outcomes, not from a cheap price.
2. **The full set of games shows no thin right tail big enough to explain +6 pp.** I scored NO Over (close + kσ) by walk-forward over every game with a closing line: 263 NBA, 2,112 NCAAB, 231 NCAAF, 4,314 NFL and 6,261 MLB. At k = 1.0 to 1.5 (placed legs sat at about 1.2σ), the hit rate minus Φ(k) was:

   | Sport | Hit − Φ(k), k = 1.0 to 1.5 | z |
   |---|---|---|
   | NBA | +0.4 to +1.9 pp | ≤ 1.0 |
   | NCAAB | +0.2 to +1.2 pp | — |
   | NCAAF | +0.2 to +2.0 pp | — |
   | NFL | −0.5 to −1.4 pp | down to −3.5 |
   | MLB | −1.8 to −1.9 pp | −3.6 to −4.8 |

   A shrinkage estimate that combines the games-universe prior (+0.5 ± 1.5 pp) with the placed-leg result (+6.4 ± 2.5 pp) puts the **forward edge at about +2.1 ± 1.3 pp**. Proving +2 pp to t ≥ 3 would take about 1,800 legs. I therefore **retire S544-1 as an accuracy lead** and keep it as an audit tag only (§6).
3. **The mirror side is structural and already priced.** Totals are right-skewed. In every count sport except NCAAB, the low side (Under NO, the total-floor YES side) hits above normal: MLB +3.2 to +4.6 pp, NBA +2.9 to +3.8, NFL +1.3 to +1.9 and NCAAF +1.6 to +3.2, against NCAAB +0.2 to +1.2. Kalshi asks on placed NBA total and team-total YES legs match the empirical, skew-aware book tail (ask 0.886 vs 0.882 empirical). That leaves nothing to harvest, but it gives a **2027 MLB rule**: an MLB total NO priced off a normal tail is about 2 pp too optimistic; an MLB total floor YES is about 3–4 pp better than normal.
4. **NCAAB placebo: Kalshi NCAAB extreme-total NO asks were about 8 pp richer than the book.** 72 placed NCAAB total NO legs at 85¢+:

   | Measure | Value |
   |---|---|
   | Mean ask | 0.899 |
   | Book normal | 0.816 |
   | Book empirical | 0.823 |
   | Book on opening line | 0.813 |
   | Hit | 0.875 (63/72) |
   | Hit vs ask | −2.4 pp, z −0.50 |
   | Hit vs book | +5.9 pp, z 1.03 |

   Every join was checked against outcomes (198/198 agree). This is a price mechanism behind CLA-544's "class does not transfer to NCAAB" finding: we paid about 4–5 pp more than the games universe says these legs are worth (+1.2 pp over normal at 1σ). I could not time-stamp these legs, so in-game placement is a possible cause I could not test. It strengthens the standing NCAAB exclusion and changes no rule.
5. **S544-2 (NHL points NO 80–85¢) is one rung in one 5¢ window, most likely a threshold artefact.** I split the cell by rung with CLA-560's ticker-level leg table:
   - 325 of its 350 legs are **2+ points NO**, which is star and top-six players, not the depth skaters CLA-544 guessed. They hit 0.883 against a mid of 0.813 (+7.0 pp, z 3.25). Production `cal_p` was 0.834 (+4.9 pp short of the hit, z 2.36).
   - In 2.5¢ ask bands on the same rung, the gap sits only at 0.80–0.85 (+6.3 and +7.7 pp). The bands around it are neutral or negative: 0.775 −1.9, 0.85 +2.2, 0.875 −2.6, and 0.65–0.80 −1.4 on average.
   - Across the whole rung from 0.65 to 0.95 (1,430 legs), the mean is +1.6 pp vs the mid.

   The NHL had no games Dec 24–26, so no unsealed forward data exists. I **downgrade S544-2 to a watch item**: no shadow flag unless a forward test confirms a band-free version of it (§6.4).
6. **Port desk-check.** CLA-544's unexecuted `by_sport_transfer_shadow.py` matches the jq on the S544-1 set: 107 legs, 103 hits, and no legs in the 0.99–0.995 gap its 0.99 cap would drop. It has two defects to fix before any use: an `ML` substring regex that turns every future MLB prop into a game line (the CLA-491 parser bug), and an S544-2 flag scored against the ask instead of the mid.
7. **Promotions: 0.** No live rule changes. The mid stays the leg probability in every sport, `*PROT` stays mandatory on YES props with a 96¢ floor, NCAAB stays off live tickets, and boosters stay at one per game.

---

## 1. What this follow-through tests

CLA-544 tested whether "sport" is a useful partition for booster legs. It found sport-level shifts null and one class lesson (tail-total NO 85¢+) that held in NBA and NHL but failed in NCAAB. Its own limitations (§7 there) named the gap this brief closes: *"The offered panel covers only NBA props, NCAAB lines and NHL points: no NHL/NBA game lines and no NFL. So S544-1 has no unselected-universe check in the core-4."*

The tracker log has no game-line quotes. `CLA-298_scripts/ft_slim.jsonl` (103,384 pre-tip quotes, Dec 3–27) holds only `KXNBAREB/3PT/PTS/AST` and `KXNHLPTS`, and the GB-145 folder holds counts, not per-market quotes. So no unselected *Kalshi* universe of total markets exists on disk. The substitute here is the **sportsbook universe**. If Kalshi under-priced extreme total NO, the ask should sit below a book-implied probability, and the book tail should hold up across all games, not only on the legs we picked.

| Hypothesis | Falsifiable form | KPI | Result |
|---|---|---|---|
| H5: price mechanism | On placed total NO 85¢+ legs, book-implied q > ask | mean q − ask > 0 and hit − q ≈ 0 | **Rejected.** q − ask = −0.3 to −2.0 pp in NBA/NHL; hit − q +4.9 to +13.1 |
| H6: thin tails in the full games universe | Walk-forward NO Over (L + kσ) hit > Φ(k) at k ≈ 1.2 | +5 pp, z ≥ 3 | **Rejected.** Best is NBA +1.9 pp at 1.25σ (z ≈ 1.0) |
| H7: NCAAB placebo is a pricing gap | NCAAB ask > book q | ask − q > 0 | **Supported.** +8.3 pp (normal), +7.6 (empirical) |
| H8: S544-2 is a real price-level edge | the gap holds across neighbouring 2.5¢ bands of the same rung | no neighbouring band below −3 pp | **Rejected.** Only 0.80–0.85 (2+ pts rung); neighbours run −2.6 to +2.2; `cal_p` sees +2.2 pp of it |
| H9: mirror (floor YES) is structural | Under NO hit > Φ(k) in count sports | > 0 in 4+ sports | **Supported** in MLB, NBA, NFL and NCAAF; priced on placed NBA legs |

---

## 2. Data

| Source | Rows used | Role |
|---|---|---|
| `CLA-295_scripts/wf_plc.jsonl` | placed total and team-total legs at 0.80–0.995: NBA 247, NHL 74, NCAAB 249 | ask, outcome, game key, strike from ticker |
| `CLA-085_scripts/nba_feat.jsonl` | 344 NBA games, Oct 20–Dec 25 | DraftKings open and close total and spread, final score, tip time |
| `CLA-044_scripts/analysis_2027.jsonl` + `CLA-587_scripts/ncaab_abbr.jsonl` (new, from `data/cbb/summaries`) | 2,233 lined NCAAB games; 2,761 id→abbreviation rows | DraftKings close and open total, final total; ESPN abbreviations for the Kalshi join |
| `CLA-084_scripts/feat.jsonl` | 4,535 NHL games 2023-10 to 2026-12-22, exact final scores | empirical NHL total and team-goal tails, strictly earlier dates |
| `CLA-550_scripts/a3_games_unified.jsonl` | 18,178 games, six sports (NHL without a line) | universe tail calibration |
| `CLA-103_scripts/panel_trk.jsonl` | 1,275 NHL points NO legs at 0.80–0.99 | S544-2 decomposition (ask, mid, production `cal_p`) |
| `data/real_kalshi_combos.jsonl` (`combo_fill` rows) | 399 total-leg fills, order ids | placement timing (Dec 23–26 only; earlier backfilled tickets carry no order id) |
| `data/raw/nhl_v2/espn/2026-11-*.json` to `2026-12-26.json` | 163 NHL games | start times (Dec 27+ files not read) |

**Join coverage and validation.**

| Sport | Placed legs | Joined | Validation (ticker strike vs final score) |
|---|---|---|---|
| NBA | 247 | 138 | 137/138 agree |
| NCAAB | 249 | 198 | 198/198 agree |
| NHL | 74 | 74 | exact-score baseline needs no line |

- **NBA:** 109 legs did not join. The NBA summary folder has a gap from Nov 16–30 (CLA-085 trap), and the Dec 23 and Dec 26 games are absent from `nba_feat`. ESPN scoreboards carry no odds on final events, so they could not fill the gap.
- **NCAAB:** joined by exact away+home or home+away abbreviation concatenation within ±1 day; 51 legs had codes that did not concatenate.
- **NFL and NCAAF** (19 and 19 total legs, 4 NO at 85¢+) were not joined: too few to change any conclusion.

**Strike convention.** `KX…TOTAL-<gk>-N` is Over N − 0.5 (`research/live_snipe/tail_total_boosters.py:12-14`). NO hits when the total is ≤ N − 1. Team totals are `…-<TEAM>N`.

**Leakage controls.** The σ and empirical residual distributions use only games dated strictly before the leg's game date. The closing line is a mild look-ahead against a placement-time ask, so every NBA and NCAAB cell is repeated on the **opening** line (`q_open`), which is always pre-placement. The two agree within 1.2 pp in every 85¢+ cell, and within 0.3 pp in the NO cells. No Dec 27+ outcome enters any table.

---

## 3. Methods

- **Book-implied leg probability `q`.**
  - **NBA and NCAAB:** `q = Φ((N − 0.5 − L)/σ)` for NO Over, and `1 − Φ(…)` for YES. `L` is the DraftKings close for the full game. For team totals, L is the implied team total: home `(ou − sp)/2`, away `(ou + sp)/2`, where `sp` is the home spread (negative means home favoured; checked: home teams with `sp > 3` won 23.6%). `σ` is the SD of `final − close` over strictly earlier games (at least 60 for NBA and 100 for NCAAB, else a fixed fallback; the minimum prior count on 85¢+ legs was 160 for NBA and 1,247 for NCAAB). `q_emp` swaps Φ for the empirical residual CDF of earlier games, which captures skew.
  - **NHL:** `q_unc` is the empirical share of earlier games (all seasons since 2023-24, exact scores) with total ≤ N − 1 for NO, or ≥ N for YES. Team totals use team goals. NHL lines exist on disk only for Nov 27–Dec 21, and 4 of 74 legs matched one, so NHL `q` is line-blind. NHL totals cluster at 5.5–6.5, and the extreme strikes (N = 9, 10) sit where the line matters least.
- **Universe tails (H6, H9).** For each sport with a closing total, games are processed in date order. σ is the SD of `r = T − L` over strictly earlier dates, with a burn-in of 80 games. NO Over hits when `r < kσ`; Under NO hits when `r > −kσ`. Compare with Φ(k), with binomial SE `sqrt(Φ(1 − Φ)/n)`.
- **Scores.** Hit − ask, hit − q and ΔBrier (q vs ask), each with a game-clustered z (as in CLA-544). Cells that hit 100% get exact binomial tails, because the clustered z is degenerate there.
- **Shrinkage.** Normal-normal: prior +0.5 ± 1.5 pp (the universe NO Over excess at 1.0–1.5σ in NBA, NCAAF and NFL, centred and widened), and likelihood +6.4 ± 2.49 pp (CLA-544's z 2.57). Posterior mean = (0.5/2.25 + 6.4/6.20)/(1/2.25 + 1/6.20) = **+2.07 pp**, SD 1.29.
- **Multiple-testing ledger.** B1: 19 cells × 3 statistics = 57. B2: 5 sports × 3 k × 2 sides = 30. B3 (S544-2): 3 cells × 2, plus a rung split of 9 cells × 2, plus 12 fine bands = 36. Timing: 2. **Total 125 looks**, family `by_sport_transfer` (continuing CLA-544's 125). The Bonferroni 5% two-sided bar at 125 looks is |z| ≥ 3.55. Only universe skew cells (MLB, NFL) clear it, and those are structural facts about score distributions, not leg selectors.

---

## 4. Results

### 4.1 B1 — placed total legs against the book-implied tail

`CLA-587_scripts/res_b1_bookq_cells.jsonl`. Cells by sport | subclass | side | band (80 = 0.80–0.85; 85+ = 0.85–0.995).

| Cell | n | Games | Hits | Ask | Book q | q (open line / season) | Hit − ask (z) | q − ask | Hit − q (z) | Brier ask / q (z ΔB) |
|---|---|---|---|---|---|---|---|---|---|---|
| NBA total NO 85+ | 28 | 19 | 26 | 0.890 | 0.880 (emp 0.886) | 0.882 | +3.9 (0.75) | −1.0 | +4.9 (0.93) | 0.0652 / 0.0674 (+0.40) |
| NBA team-total NO 85+ | 18 | 7 | 18 | 0.889 | 0.869 (emp 0.871) | 0.870 | +11.1 (2.28) | −2.0 | +13.1 (2.24) | 0.0133 / 0.0201 (+1.44) |
| NHL total NO 85+ | 29 | 28 | 28 | 0.904 | 0.902 | 0.897 | +6.1 (1.62) | −0.3 | +6.4 (1.94) | 0.0400 / 0.0311 (−0.82) |
| **Core pooled NO 85+** | **75** | **≤54** | **72** | **0.895** | **0.886** | — | **+6.5** | **−0.9** | **+7.4** | — |
| NBA total NO 80–85 | 15 | 15 | 14 | 0.819 | 0.808 | 0.800 | +11.4 (1.59) | −1.2 | +12.6 (1.72) | 0.0769 / 0.0803 |
| NHL total NO 80–85 | 23 | 23 | 19 | 0.817 | 0.804 | 0.793 | +0.9 (0.11) | −1.3 | +2.2 (0.27) | 0.1422 / 0.1578 |
| NBA total YES 85+ | 12 | 9 | 11 | 0.886 | 0.870 (emp 0.882) | 0.858 | +3.1 (0.36) | −1.6 | +4.7 | 0.0816 / 0.0836 |
| NBA team-total YES 85+ | 16 | 10 | 13 | 0.903 | 0.875 | 0.881 | −9.0 (−0.69) | −2.7 | −6.3 | 0.1641 / 0.1611 |
| NBA total YES 80–85 | 16 | 16 | 16 | 0.815 | 0.783 | 0.786 | +18.5 (exact p 0.038) | −3.2 | +21.7 | 0.0343 / 0.0480 |
| NHL total YES 85+ | 6 | 6 | 6 | 0.907 | 0.819 | 0.840 | +9.3 (exact p 0.56) | −8.8 | +18.1 | — |
| **NCAAB total NO 85+** | **72** | **49** | **63** | **0.899** | **0.816 (emp 0.823)** | **0.813** | **−2.4 (−0.50)** | **−8.3** | **+5.9 (1.03)** | **0.1124 / 0.1593 (+2.33)** |
| NCAAB total YES 85+ | 98 | 58 | 85 | 0.906 | 0.882 (emp 0.890) | 0.877 | −3.9 (−0.82) | −2.3 | −1.5 (−0.32) | 0.1161 / 0.1155 (−0.25) |
| NCAAB total YES 80–85 | 26 | 25 | 18 | 0.821 | 0.800 | 0.788 | −12.8 (−1.24) | −2.1 | −10.8 | 0.2261 / 0.2316 |

The remaining six cells (NBA team-total 80–85 both sides, NCAAB total NO 80–85 with 2 legs, three NHL team-total cells with 1–5 legs) are in the output file. None changes the reading.

Reading:
- **No cheap price in NBA or NHL.** In every core 85¢+ NO cell the ask sits at or slightly above the book tail (q − ask = −0.3 to −2.0 pp). Kalshi charges book-fair or a little more, so the +6 pp hit excess is pure outcome surplus. That makes it the kind of edge that regresses.
- **Distance.** Placed core legs sat 1.15–1.22σ from the line on average (13.2 points for NBA team totals, 21.4 for NBA full totals). That is a mid-tail rung, not an extreme one. At that distance, a 6 pp thinning of the tail would show up clearly in 263 NBA games (SE 1.9 pp). It does not (§4.2).
- **NBA team totals:** 18/18 at 85¢+ is the strongest cell (exact upper p at the ask = 0.889¹⁸ = 0.12), but it comes from only 7 games, which double-count.
- **NCAAB:** the Kalshi ask is far above the book tail; the hit lands between them. With the book as the yardstick, NCAAB extreme-total NO legs cost about 8 pp more than they are worth on the line, and about 2.4 pp more than they actually paid.

### 4.2 B2 — universe tail calibration at the placed-leg distance (walk-forward)

`CLA-587_scripts/res_b2_universe_sigma.jsonl`. NO Over (L + kσ) and Under NO (L − kσ) hit rates against Φ(k):

| Sport | Games | k = 1.0: Over NO / Under NO (Φ 0.841) | k = 1.25 (Φ 0.894) | k = 1.5 (Φ 0.933) | SE at 1.25 |
|---|---|---|---|---|---|
| NBA | 263 | 0.837 / 0.878 | 0.913 / 0.932 | 0.947 / 0.962 | 1.9 pp |
| NCAAB | 2,112 | 0.853 / 0.843 | 0.901 / 0.906 | 0.935 / 0.941 | 0.7 |
| NCAAF | 231 | 0.861 / 0.857 | 0.896 / 0.926 | 0.948 / 0.957 | 2.0 |
| NFL | 4,314 | 0.836 / 0.854 | 0.886 / 0.913 | 0.919 / 0.948 | 0.5 |
| MLB | 6,261 | 0.823 / 0.873 | 0.875 / 0.937 | 0.915 / 0.979 | 0.4 |
| NHL | — | no closing total in the files; exact-score tail in §4.1 matches the ask within 0.3 pp | | | |

Reading:
- **The Over-side tail is close to normal everywhere.** NBA runs +0.4 to +1.9 pp, NCAAB +0.2 to +1.2, NCAAF +0.2 to +2.0, NFL −0.5 to −1.4 and MLB −1.8 to −1.9. No sport is near the +6 pp that S544-1 would need. This agrees with CLA-550's σ-rung table at k = 1.5 to 2.5.
- **Skew is the cross-sport structure that transfers.** Totals have a fat right tail and a thin left tail in MLB (Under NO +3.2 to +4.6 pp over Φ, z > 6), NBA (+2.9 to +3.8), NFL (+1.3 to +1.9) and NCAAF (+1.6 to +3.2). NCAAB is nearly symmetric (+0.2 to +1.2).
  - Practically: total NO Over legs are slightly overrated by a normal tail in MLB and NFL, and total floor YES legs (Over a low line) are underrated by one in MLB, NBA, NFL and NCAAF.
  - Kalshi already prices the NBA skew. Placed NBA total YES asks (0.886) equal the empirical tail (0.882), not the normal one (0.870).
  - No in-season MLB Kalshi total quotes exist on disk, so the MLB check waits for 2027.

### 4.3 B3 — S544-2 decomposition (NHL player-points NO)

`CLA-103_scripts/panel_trk.jsonl`, NHL `player_points`, side NO:

| Ask band | Legs | Games | Hit | Ask | Mid | Production `cal_p` | Hit − mid (z) | Hit − cal (z) | Brier mid / cal |
|---|---|---|---|---|---|---|---|---|---|
| 80–85 | 325 | 93 | 0.877 | 0.822 | 0.814 | 0.836 | +6.3 (2.73) | +4.1 (1.83) | 0.1114 / 0.1095 |
| 85–90 | 435 | 96 | 0.869 | 0.871 | 0.863 | 0.879 | +0.6 (0.34) | −1.0 (−0.52) | 0.1147 / 0.1146 |
| 90+ | 515 | 94 | 0.920 | 0.924 | 0.915 | 0.925 | +0.6 (0.41) | −0.5 (−0.36) | 0.0736 / 0.0736 |

Production sees part of the 80–85¢ gap (+2.2 pp over the mid), and only in that band.

**Rung split** (`CLA-560_scripts/nhl_tl_legs.jsonl`: 2,100 KXNHLPTS legs, last pre-tip quote, rung `th`, production `cp`; output `res_b3_nhlpts_rung_split.jsonl`):

| Band, rung | Legs | Games | Hit | Mid | `cp` | Hit − mid (z) | Hit − cp (z) | Hit − mid after Dec 12 |
|---|---|---|---|---|---|---|---|---|
| 80–85, 1+ pt NO | 10 | 9 | 0.800 | 0.743 | 0.791 | +5.7 (0.50) | +0.9 | +18.0 |
| **80–85, 2+ pts NO** | **325** | **95** | **0.883** | **0.813** | **0.834** | **+7.0 (3.25)** | **+4.9 (2.36)** | **+11.3** |
| 80–85, 3+ pts NO | 15 | 13 | 0.733 | 0.815 | 0.849 | −8.2 (−0.59) | −11.6 | −31.5 |
| 85–90, 2+ pts NO | 392 | 95 | 0.865 | 0.862 | 0.877 | +0.3 (0.16) | −1.2 | −0.2 |
| 85–90, 3+ pts NO | 65 | 46 | 0.862 | 0.868 | 0.888 | −0.6 | −2.6 | +5.0 |
| 90+, 2+ pts NO | 435 | 97 | 0.922 | 0.913 | 0.925 | +0.8 (0.62) | −0.3 | +3.4 |
| 90+, 3+ pts NO | 157 | 78 | 0.892 | 0.920 | 0.930 | −2.8 (−0.93) | −3.8 | +0.6 |

**Fine bands, 2+ pts NO, quote width under 5.5¢** (`res_b3b_nhlpts2_fine_bands.jsonl`): hit − mid by 2.5¢ ask band.

| Band | 0.65 | 0.675 | 0.70 | 0.725 | 0.75 | 0.775 | **0.80** | **0.825** | 0.85 | 0.875 | 0.90 | 0.925 |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| Legs | 24 | 23 | 55 | 53 | 99 | 83 | 170 | 155 | 237 | 155 | 234 | 142 |
| Hit − mid (pp) | −7.3 | −20.0 | +7.6 | −8.6 | +3.7 | −1.9 | **+6.3** | **+7.7** | +2.2 | −2.6 | +1.4 | −0.1 |

The rung-wide mean is +1.6 pp over 1,430 legs. The excess lives in one 5¢ window, and the adjacent bands swing ±8 pp. That is the CLA-085 threshold-artefact pattern: a cell that passes a split-half check and still disappears on a finer grid. The lead is the 2+ point rung for scorers, which makes a favourite–longshot story (YES 2+ points over-bought at 15–20¢) possible, but the band pattern does not support a price-level rule. **S544-2 is downgraded to a watch item.**

### 4.4 Placement timing (limitation check)

`combo_fill` rows carry UUIDv7 order ids only for tickets placed Dec 23–26. Earlier tickets were API backfills with no order id and no placement time. Of the 410 joined legs, 8 could be timed (all NBA, all pre-game, median 11 hours before tip). So I **cannot** tell whether the NCAAB ask–book gap comes from in-game placement. CLA-459 found 42% of Dec 26 ticket-legs were placed in-game, so it is plausible. It stays an untested explanation (§7).

### 4.5 Port desk-check (`CLA-544_scripts/by_sport_transfer_shadow.py`, still unexecuted)

| Check | Result |
|---|---|
| S544-1 membership: game line, total or team total, NO, ask ≥ 0.85, core-4 | 107 legs, 103 hits. The port's `eligible()` caps at ask < 0.99 and T4 at < 0.995, but no leg falls between, so the counts are identical. No 1H/1Q totals are in the set. |
| Walk-forward order | Groups by game date and scores before adding, same as jq T1b. OK. |
| **D1 `GAME_LINE_RE` contains `ML`** | Any series with the substring "ML" (every `KXMLB…` prop, for example K or hits ladders) is classed as a game line. This is the CLA-491 MLB parser bug again. Fix: match the series *suffix* (`…GAME`, `…TOTAL`, `…SPREAD`, `…WINMARGIN`, `…ML$`) or keep an explicit list. |
| **D2 S544-2 scored against the ask** | `flag_cells(legs, "a")` scores `F_NHLPTSNO80` against the ask, but the lead is defined against the mid. Fix: anchor on `m` when present. |
| D3 `binom_upper` with p ∈ {0, 1} | `log(0)` raises. Guard with `0 < p < 1`. Minor. |
| D4 `prot_no` class | Not a class in the jq (`wf_plc` carries `cls`), so it appears only on pool rows without `cls`. Harmless for logging. |

---

## 5. Per-sport transfer card (updated)

| Sport | Analog | Data | Measured now | Expected effect on leg hit probability | Test plan |
|---|---|---|---|---|---|
| **NBA** | Total and team-total NO at 85¢+ as boosters; total floor YES as the mirror | 138 placed legs joined to DK close/open; 263-game universe | Ask ≈ book (−1.0 / −2.0 pp); hit +4.9 / +13.1 over the book; universe Over NO +0.4 to +1.9 | Forward +2 pp at most on NO (posterior 2.1 ± 1.3); floor YES priced at the empirical tail | SPRT on F_TTNO85 (§6.4); rank by mid; one booster per game |
| **NHL** | Total NO Over 8.5/9.5 boosters (no `*PROT` series) | 74 placed legs; 4,535 exact-score games | Ask 0.904 ≈ exact baseline 0.902; hit 28/29 | ≈0 from price; goalie and xG filters remain the only route to an edge (CLA-560 R560-1: live TOTAL_SD 2.2 over-claims). S544-2: 2+ pts NO, single 5¢ window | Line-conditional NHL baseline once DK NHL closes are archived daily; S544-2 band-free forward check only |
| **NFL** | Weather-filtered total NO / floor YES | 4,314-game universe; 9 + 10 placed legs, not joined | Over NO −0.5 to −1.4 (fat right tail); Under NO +1.3 to +1.9 | NO Over boosters about 1 pp worse than normal implies; floors about 1.5 pp better | If Kalshi NFL total quotes are archived, compare ask with the empirical tail; no NFL shift before 100+ games |
| **NCAAB** | Placebo arm for S544-1 | 198 placed legs joined; 2,112-game universe | Ask 0.899 vs book 0.816 (+8.3 pp rich); hit 0.875; universe +1.2 at 1σ | Negative: we overpaid about 4–5 pp vs the universe | Keep NCAAB off live tickets; log ask − q_book in shadow to see if the gap is timing (in-game) or pricing |
| **NCAAF** | Bowl total boosters | 231-game universe; 19 placed legs | Over NO +0.2 to +2.0, Under NO +1.6 to +3.2 (n 231) | Too small to act; bowl season ends in January | Pool into the SPRT only with a separate NCAAF line |
| **MLB** | 2027 total boosters and run-line floors | 6,261-game universe; 0 Kalshi legs | Over NO −1.8 to −1.9 (z −3.6 to −4.8); Under NO +3.2 to +4.6 | NO Over at a normal-implied 85–93% is about 2 pp too high; floor YES about 3–4 pp better | Opening 2027 slates: score the first 300 offered MLB total legs at 85¢+ against `q_emp` and the mid before any MLB booster goes live |

---

## 6. Implementable output

### 6.1 Feature definitions

| Feature | Definition | Source and timing |
|---|---|---|
| `N` | integer strike from the ticker's last token; Over N − 0.5 | ticker |
| `L_book` | DK full-game total; team total = `(ou ∓ sp)/2` (minus for home with home spread `sp`) | latest pre-placement book line; research uses close plus open as a sensitivity check |
| `sigma_wf` | SD of `final − L_book` over the sport's games dated strictly earlier (team-score residuals for team totals); minimum 60 games, else fallback NBA 17.5 / team 12.0, NCAAB 17.5 | as-of |
| `q_book_norm` | `Φ((N − 0.5 − L_book)/sigma_wf)` for NO; `1 −` that for YES | — |
| `q_book_emp` | empirical CDF of earlier residuals at `N − 0.5 − L_book` (skew-aware; preferred) | — |
| `q_book_nhl` | share of earlier exact-score games with total ≤ N − 1 (NO) or ≥ N (YES) | 2023-24 onward |
| `gap_ask_book` | `ask − q_book_emp` (NHL: `ask − q_book_nhl`) | — |
| `dist_sig` | `(N − 0.5 − L_book)/sigma_wf` | — |
| `F_TTNO85` | game line, total or team total, NO, ask ≥ 0.85, sport in {nba, nhl, nfl, ncaaf} | unchanged from CLA-544 |
| `F_TTNO85_PLACEBO` | same with sport = ncaab | research only |
| `F_NHLPTSNO80` | NHL player points, NO, ask in [0.80, 0.85); scored against the **mid** | unchanged definition, corrected anchor |
| `W_BOOK_RICH` | `gap_ask_book ≥ 0.05` (the ask is 5+ pp above the book tail) | audit warning only |

### 6.2 Pseudocode — shadow writer (no live effect)

```
for leg in build_pool(slate):                         # pregame only; start_utc checked
    if not is_total(leg): continue
    p_leg = mid if leg.bid >= 0.30 else ask           # standing anchor; unchanged
    L     = book_line(leg.game, leg.subclass, at=leg.built_at)   # never a later quote
    sig   = sigma_wf(sport, subclass, before=leg.game_date)
    qn    = phi((leg.N - 0.5 - L)/sig);  qe = emp_cdf(sport, subclass, leg.N - 0.5 - L, before=leg.game_date)
    if leg.side == "yes": qn, qe = 1 - qn, 1 - qe
    if sport == "nhl": qe = exact_score_tail(leg.N, leg.side, before=leg.game_date); qn = None
    flags = [F for F in (F_TTNO85, F_TTNO85_PLACEBO) if F(leg)]
    if leg.ask - qe >= 0.05: flags.append("W_BOOK_RICH")
    write_shadow(cla587.book_tail_shadow.v1, leg, p_leg, L, sig, qn, qe, leg.ask - qe, flags)
nightly (unsealed slates only): update SPRT state for F_TTNO85 and F_TTNO85_PLACEBO (§6.4)
```

### 6.3 Shadow-output schema (`cla587.book_tail_shadow.v1`)

```json
{
  "schema": "cla587.book_tail_shadow.v1",
  "built_at": "2027-01-03T17:05:00Z",
  "slate_date": "2027-01-03",
  "ticker": "KXNBATOTAL-27JAN03BOSNYK-249",
  "side": "no",
  "sport": "nba",
  "subclass": "total",
  "game_key": "27JAN03BOSNYK",
  "N": 249,
  "L_book": 226.5, "L_book_source": "dk_latest_pre_build", "L_book_at": "2027-01-03T16:50:00Z",
  "sigma_wf": 17.4, "n_prior": 512,
  "dist_sig": 1.26,
  "q_book_norm": 0.896, "q_book_emp": 0.905,
  "ask": 0.90, "bid": 0.88, "mid": 0.89,
  "p_leg": 0.89, "p_leg_source": "mid",
  "gap_ask_book": -0.005,
  "flags": ["F_TTNO85"],
  "placed_pre_tip_min": null,
  "live_effect": "none",
  "outcome": null
}
```

### 6.4 Promotion and retirement criteria

S544-1 is **retired as an accuracy lead** and kept as audit tag `F_TTNO85`. The only way back is a sequential test on forward legs from unsealed slates:

- **SPRT.** H0: hit = ask. H1: hit = ask + 3 pp. α = β = 0.05, boundaries ±ln 19 = ±2.94. Per leg, log LR on a hit = ln((a + 0.03)/a) and on a miss = ln((0.97 − a)/(1 − a)). At a = 0.90 that is +0.033 / −0.357. Expected length is about 535 legs under H1 and about 475 under H0: around 50 slates at about 10 independent NBA + NHL games per slate. Count one leg per game (take the first by build time) so legs stay independent.
- **Decision rules.**
  - **Accept H1:** report to Blaine. It changes booster *ranking* only, never the leg probability.
  - **Accept H0:** close the family.
  - **Running placebo:** the NCAAB arm must not accept H1. If it does, the "edge" is a booster-pricing artefact.
- **Gate on price.** A forward F_TTNO85 leg counts only if `gap_ask_book ≤ +0.02`. Legs where Kalshi charges well above the book are where NCAAB lost.
- **S544-2 (watch item, not a shadow flag).** Re-open it only if a **band-free** version holds on forward legs. That version: 2+ points NO across ask 0.75–0.90, scored against the mid, with game-clustered t ≥ 3 on at least 400 legs and 100 games, and no 2.5¢ sub-band below −3 pp. Until then it has no flag. It is below the 85% focus, and the NHL has no `*PROT` series.
- **W_BOOK_RICH.** Audit warning only. It is worth a test as a pre-bet veto on non-NCAAB totals: with gap ≥ +0.05, forward hit − ask must be ≤ −3 pp at t ≤ −2.5 on 200+ legs.
- **Ledger.** Add this brief's 125 looks to family `by_sport_transfer` (250 in total with CLA-544). Survivors: F_TTNO85 as a SPRT audit tag only, W_BOOK_RICH as an audit warning. S544-2 is a watch item.

### 6.5 Port fixes (for whoever executes `by_sport_transfer_shadow.py`)

```python
GAME_LINE_SUFFIX = ("GAME", "TOTAL", "TEAMTOTAL", "SPREAD", "WINMARGIN", "1HTOTAL", "1QTOTAL", "1HSPREAD")
def is_game_line(series):  # replaces GAME_LINE_RE (D1)
    return series.endswith(GAME_LINE_SUFFIX) or re.search(r"(?<![A-Z])ML$", series) is not None
# D2: flag_cells(..., anchor="m") for F_NHLPTSNO80 when every row has a mid
# D3: binom_upper: return 1.0 if k == 0 else (0.0 if p <= 0 else (1.0 if p >= 1 else ...))
```

Before using it, run it on `CLA-295_scripts/wf_plc.jsonl` and check that `--score` reproduces CLA-544's `res_t1b_wf_placed.json` to 5 decimals, and the S544-1 count of 107/103.

---

## 7. Limitations

- **No Kalshi total-market universe.** B1 uses placed legs only (selected by our builder). B2 uses books, not Kalshi. The claim "Kalshi priced at the book" therefore holds for the legs we bought, not for every rung offered.
- **NBA coverage is 56%** (138 of 247). Missing legs cluster on Nov 22–28 and Dec 23/26. The S544-1 cells here (28 + 18) are subsets of CLA-544's 41/43 and 26/27.
- **The NHL baseline is line-blind.** 4 of 74 legs matched an ESPN line. A line-conditional NHL tail needs daily DK NHL closes, which are on disk only for Nov 27–Dec 21 (and Dec 4–15 at 5-minute cadence in `data/_guardian_close_capture/nhl`).
- **Placement time is unknown for 402 of 410 joined legs**, so the NCAAB ask–book gap may be in-game pricing (CLA-459: 42% of Dec 26 ticket-legs were in-game).
- **Closing-line look-ahead.** The close postdates some placements. The opening-line `q` agrees within 1.2 pp in every 85¢+ cell (within 0.3 pp in the NO cells).
- **S544-2 rung split** uses CLA-560's last-pre-tip leg table (2,100 legs). It overlaps CLA-544's `panel_trk` cell (325 vs 350 legs in the 80–85 band) but is not the same row set.
- **Not executed:** any Python. The CLA-544 port was desk-checked only.

---

## 8. Files

- Report: `research/claude_architect/reports/cla-587_cross_sport_transfer_follow_through_on_report_cla_544_cross.md`
- `research/claude_architect/reports/CLA-587_scripts/`:
  - `README.md`: programs.
  - Extracts: `ncaab_abbr.jsonl` (NCAAB id → ESPN abbreviations), `nhl_sb_times.jsonl` (NHL start times and lines to Dec 26).
  - Joined legs: `nba_total_legs_bookq.jsonl`, `nhl_total_legs_bookq.jsonl`, `ncaab_total_legs_bookq.jsonl`.
  - Timing: `total_leg_fill_times.jsonl`, `total_legs_timed.jsonl`.
  - Results: `res_b1_bookq_cells.jsonl`, `res_b2_universe_sigma.jsonl`, `res_b3_nhlpts_rung_split.jsonl`, `res_b3b_nhlpts2_fine_bands.jsonl`.
  - Unused: `nba_sb_lines.jsonl` (scoreboard finals had no odds).
