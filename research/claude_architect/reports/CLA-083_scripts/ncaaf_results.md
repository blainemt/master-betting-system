# CLA-083 NCAAF part: rusher and receiver right-tail results

Computed 2026-12-26 19:20–19:45 PT with inline single-line `jq` only. No SQLite, parquet or network source. Files in this folder: `ncaaf_pg.jsonl` (panel), `ncaaf_oof.jsonl` (9 weight rows + 11,938 out-of-fold legs).

## 1. Data and what already exists

- Inputs: `CLA-062_scripts/pp.jsonl` (player x group x game), `gx.jsonl` (closing spread, total, group, layoff), `att.jsonl` (cross-check only).
- `data/raw/cfb/summary/` holds 313 game files; the CLA-062 extract covers 311. The two extra files (written 19:12 PT Dec 26) were **not added**.
- No opt-out list file and no player prop line history exist in `research/ncaaf_specialist/` (`leg_proposals.md:8,41`: "No posted CFB prop-line history"). The 165-row Kalshi series list has **no NCAAF player prop series**; the nearest are team series `KXNCAAFTEAMRSHYDS`, `KXNCAAFTEAMRSHATT`, `KXNCAAFTEAMRECYDS`. So no leg here can be compared with an ask.
- Prior findings (quoted, not re-derived): CLA-062 §3.2: non-playoff bowls lose 2.25 of 11 tracked starters per team against 1.07 in the regular season; top-three receivers absent 22.5% of postseason slots against 14.3%; RB1 10.9% against 8.4%; QB1 13.0% against 14.2%; receiving-yard share absent 25% against 17%; playoff first round shows no excess (0.63). CLA-029 §3.4: 0.95 skill starters missing per bowl team against 0.56 in a placebo week. CLA-029 §3.5: totals moved 4.42 points per QB1 absence (n = 20); other skill starters 0.63, interval spans zero.

## 2. Panel `ncaaf_pg.jsonl`

1,799 rows (1,539 present in the box score), 183 games, slate dates 2026-11-11 to 2026-12-26. Present rows by group: regular season 1,227 (426 rusher, 931 receiver), conference championships 97 (34, 74), postseason 215 (80, 156) from **23 games / 46 team-games**. Eligible players absent from the box (treated as void, dropped): regular 52 rushers and 154 receivers, championships 3 and 13, postseason 13 and 39.

Definitions (window W = the team's previous up to 4 games strictly before kickoff, minimum 2; a player needs 2+ appearances in W and under 10 pass attempts in W):

| Field | Definition |
|---|---|
| `mcar, mry, mrec, mrecy` | W sums / games the player appeared in (`gp`) |
| `xcar, xry, xrec, xrecy` | W maxima |
| `ru`, `rc` | rusher = `mcar >= 6`; receiver = `mrec >= 2` |
| `shcar`, `shrecy` | player W carries / team W carries; player W receiving yards / team W receiving yards |
| `isrb1`, `iswr3` | most W carries among non-QBs; top three by W receiving yards excluding RB1 |
| `v.vcar`, `v.vrecy` | share of team W carries / receiving yards owned by players with no row in tonight's box |
| `v.rbsat`, `v.qbsat`, `v.wrsat` | RB1 absent tonight (0/1), QB1 (most W attempts) absent, count of top-three receivers absent |
| `tsp`, `tot`, `itt` | team closing spread (negative = favoured), closing total, `tot/2 - tsp/2` |
| `of.ora`, `of.opa` | opponent's mean rush / pass yards allowed over all its earlier games on file (min 2; 124 rows null) |
| `lay`, `last`, `grp`, `sd` | days since previous game, played the team's last game, reg/ccg/post, slate date (kickoff − 10 h) |
| `car, ry, rec, recy` | outcomes (0 when present without a row in that group) |

Cross-check against `att.jsonl`: QB flag equal on 1,799 of 1,799 rows, RB1 flag 1,778, receiver count 1,753; mean absolute gap in absent shares 0.014.

**Leak note.** Vacancy and sat flags use tonight's box score. They are known only after kickoff and stand in for an opt-out / inactive list published before the game. The reason for absence is unknown.

## 3. Legs and model

- Rungs: rush yards 25, 40, 50, 60, 75, 100, 125, 150; receiving yards 25, 40, 50, 60, 75, 100, 125; receptions 2, 3, 4, 5, 6, 8.
- Regions: breakout (`up`) = rung >= 1.25 x mu and rung >= mu + 15 yards (mu + 1.5 receptions); floor (`fl`) = rung <= 0.6 x mu; else `mid`. mu = prior mean floored at 0.
- `p0` (shape): logistic on `[1, z, z^2]`, `z = ln(rung / (mu + c))`, c = 10 yards or 1 reception, ridge 0.5.
- `p1` (context): shape + `[vac share, sat (RB1 flag for rushers, receiver count for receivers), (itt − 28)/7, opponent z ((ora − 160)/50 or (opa − 230)/60; 0 when null), tsp/10, QB1 out]`, ridge 2.
- One model per market, fitted on all three regions. 7 Newton steps. Expanding folds: train to Nov 21 → test Nov 24–28; train to Nov 28 → test championships (Dec 4–5); train to Dec 5 → test postseason (Dec 12–26). A postseason flag and layoff cannot be trained walk-forward (no postseason rows in any training set), so the sixth context term is QB1 out.
- Standard errors are clustered on slate date (16 dates; the championship fold has 2, so its errors are unreliable). Rungs repeat within a player-game.

Frozen weights (fold 3, trained on Nov 11 – Dec 5):

| Market | Train legs | `w0` [1, z, z²] | `w1` context: vac, sat, itt, opp, tsp/10, QB out |
|---|---:|---|---|
| Rush yards | 3,680 | −0.982, −1.949, 0.002 | 1.575, 0.157, −0.117, 0.228, −0.245, 0.041 (shape −1.247, −2.017, 0.001) |
| Receiving yards | 7,035 | −0.900, −2.158, −0.313 | 1.435, 0.059, 0.122, 0.071, −0.085, −0.155 (shape −1.072, −2.172, −0.312) |
| Receptions | 6,030 | −0.890, −3.115, −0.401 | 1.043, −0.006, 0.036, 0.185, −0.038, −0.248 (shape −0.958, −3.097, −0.354) |

Sign stability over the three folds: vacancy positive 9 of 9, spread negative (favourites up) 9 of 9, opponent positive 9 of 9, QB out negative for both receiving markets 6 of 6, sat positive 8 of 9, implied team total mixed.

## 4. Walk-forward results (11,938 legs: 6,008 up, 4,422 mid, 1,508 floor)

| Cell | Legs | Player-games | Observed | `p0` | `p1` | Brier `p0` | Brier `p1` | Log loss `p0` | Log loss `p1` | Brier diff `p1 − p0` (SE) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Up, all | 6,008 | 924 | 9.87% | 10.49% | 10.82% | 0.0846 | 0.0841 | 0.2957 | 0.2935 | −0.0005 (0.0005) |
| Up, rush yards | 1,280 | 314 | 9.06% | 13.96% | 13.69% | 0.0799 | 0.0785 | 0.2886 | 0.2828 | −0.0014 (0.0008) |
| Up, receiving yards | 2,795 | 686 | 9.91% | 9.34% | 9.73% | 0.0843 | 0.0838 | 0.2930 | 0.2905 | −0.0005 (0.0005) |
| Up, receptions | 1,933 | 676 | 10.35% | 9.87% | 10.49% | 0.0881 | 0.0882 | 0.3044 | 0.3049 | +0.0001 (0.0004) |
| Floor, all | 1,508 | 603 | 75.66% | 75.12% | 74.97% | 0.1742 | 0.1709 | 0.5255 | 0.5165 | −0.0034 (0.0008) |
| Floor, rush yards | 458 | 226 | 71.18% | 71.88% | 71.46% | 0.1963 | 0.1894 | 0.5770 | 0.5606 | −0.0069 (0.0032) |
| Floor, receiving yards | 555 | 334 | 71.71% | 69.95% | 70.05% | 0.1981 | 0.1940 | 0.5832 | 0.5720 | −0.0041 (0.0011) |
| Floor, receptions | 495 | 321 | 84.24% | 83.92% | 83.74% | 0.1271 | 0.1277 | 0.4132 | 0.4135 | +0.0006 (0.0012) |
| Mid, all | 4,422 | 948 | 44.12% | 43.04% | 43.23% | 0.2304 | 0.2281 | 0.6531 | 0.6482 | −0.0023 (0.0007) |

The rush shape arm over-predicts breakout rungs by 4.9 points (SE 1.0) pooled.

By fold (fold 2 = conference championships, fold 3 = bowls and playoff):

| Cell | Fold | Legs | Player-games | Observed | `p0` | `p1` | Brier `p0` | Brier `p1` | Observed − `p0` (SE) |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Up, all | Nov 24–28 | 4,049 | 618 | 9.73% | 10.51% | 10.88% | 0.0840 | 0.0831 | −0.8 (0.3) |
| Up, all | Championships | 576 | 95 | 9.20% | 11.10% | 10.83% | 0.0807 | 0.0805 | −1.9 (1.9) |
| Up, all | **Postseason** | 1,383 | 211 | 10.56% | 10.18% | 10.64% | 0.0879 | 0.0886 | +0.4 (0.9) |
| Up, rush | Nov 24–28 | 842 | 204 | 8.79% | 15.04% | 15.00% | 0.0790 | 0.0770 | −6.3 (0.4) |
| Up, rush | Championships | 125 | 33 | 4.00% | 12.45% | 11.76% | 0.0442 | 0.0445 | −8.5 (1.5) |
| Up, rush | **Postseason** | 313 | 77 | 11.82% | 11.63% | 10.95% | 0.0967 | 0.0961 | +0.2 (2.3) |
| Up, receiving (both) | Nov 24–28 | 3,207 | 474 | 9.98% | 9.32% | 9.80% | 0.0854 | 0.0847 | +0.7 (0.3) |
| Up, receiving (both) | Championships | 451 | 73 | 10.64% | 10.73% | 10.57% | 0.0908 | 0.0905 | −0.1 (1.5) |
| Up, receiving (both) | **Postseason** | 1,070 | 153 | 10.19% | 9.76% | 10.55% | 0.0853 | 0.0864 | +0.4 (1.2) |
| Floor, all | Nov 24–28 | 1,036 | 406 | 77.90% | 75.22% | 75.32% | 0.1640 | 0.1614 | +2.7 (0.9) |
| Floor, all | Championships | 179 | 74 | 62.57% | 75.40% | 74.82% | 0.2356 | 0.2278 | −12.8 (0.8) |
| Floor, all | **Postseason** | 293 | 123 | 75.77% | 74.61% | 73.83% | 0.1729 | 0.1694 | +1.2 (4.0) |
| Floor, rush | **Postseason** | 99 | 50 | 65.66% | 71.47% | 69.24% | 0.2219 | 0.2161 | −5.8 (5.3) |
| Floor, receiving (both) | **Postseason** | 194 | 74 | 80.93% | 76.21% | 76.17% | 0.1478 | 0.1456 | +4.7 (6.3) |

**Sample size, plainly.** The postseason test is 23 games, 211 breakout-region player-games (77 rushers) and 123 floor player-games. The championship fold is 10 games on 2 dates. Context (`p1`) did not beat shape on postseason breakout legs (Brier 0.0886 against 0.0879). Nothing here is a validated bowl effect.

Calibration of `p0`, all regions and folds (predicted / observed / legs): 2.6 / 2.4 / 1,644; 7.5 / 6.5 / 1,510; 14.8 / 14.4 / 2,158; 27.1 / 28.0 / 2,228; 42.4 / 42.8 / 1,590; 59.9 / 60.6 / 1,662; 76.9 / 77.3 / 854; 88.5 / 89.9 / 257; 94.6 / 97.1 / 35.

Postseason only: 2.8 / 1.0 / 396; 7.5 / 6.7 / 357; 14.7 / 16.8 / 495; 27.2 / 31.4 / 478; 42.5 / 44.8 / 353; 59.5 / 62.6 / 345; 76.4 / 78.5 / 195; 88.9 / 93.2 / 44; 94.4 / 100 / 5.

`p1`, breakout region: 2.7 / 1.9 / 1,660; 7.5 / 6.6 / 1,481; 14.5 / 14.2 / 2,095; 24.3 / 20.8 / 753; 38.1 / 47.4 / 19.

## 5. Flags in the breakout region (observed against `p0`)

Rush yards. Baseline for the cell: 9.1% observed against 14.0% predicted (lift 0.65), so read each lift against 0.65.

| Condition | Legs | Player-games | Observed | `p0` | Observed − `p0` (SE) | Lift |
|---|---:|---:|---:|---:|---:|---:|
| Absent carry share 0 | 156 | 37 | 4.5% | 13.5% | −9.0 (2.3) | 0.33 |
| 0 to 0.10 | 527 | 130 | 7.0% | 14.2% | −7.1 (1.4) | 0.50 |
| 0.10 to 0.25 | 346 | 90 | 13.6% | 14.2% | −0.6 (2.3) | 0.96 |
| 0.25 to 0.40 | 129 | 31 | 5.4% | 13.9% | −8.5 (4.1) | 0.39 |
| 0.40+ | 122 | 26 | 14.8% | 12.9% | +1.8 (4.5) | 1.14 |
| RB1 sat | 100 | 21 | 15.0% | 12.9% | +2.1 (2.4) | 1.17 |
| RB1 played | 1,180 | 293 | 8.6% | 14.0% | −5.5 (1.0) | 0.61 |
| QB1 out | 173 | 43 | 8.1% | 13.8% | −5.7 (2.4) | 0.59 |
| QB1 in | 1,107 | 271 | 9.2% | 14.0% | −4.8 (1.2) | 0.66 |
| Implied team total under 21 | 320 | 75 | 4.7% | 14.0% | −9.3 (2.6) | 0.33 |
| 21 to 25 | 331 | 82 | 11.2% | 14.2% | −3.0 (2.0) | 0.79 |
| 25 to 29 | 270 | 70 | 7.4% | 14.0% | −6.6 (2.3) | 0.53 |
| 29 to 33 | 204 | 48 | 9.8% | 13.8% | −4.0 (2.3) | 0.71 |
| 33 to 37 | 104 | 24 | 17.3% | 12.3% | +5.0 (5.0) | 1.41 |
| 37+ | 51 | 15 | 11.8% | 15.6% | −3.9 (5.8) | 0.75 |
| Opponent rush allowed, lowest fifth (under 101.7) | 252 | 61 | 4.8% | 14.1% | −9.3 (1.6) | 0.34 |
| second fifth | 258 | 65 | 12.0% | 14.2% | −2.2 (2.6) | 0.85 |
| third fifth | 254 | 58 | 9.4% | 12.9% | −3.4 (3.3) | 0.73 |
| fourth fifth | 256 | 66 | 10.9% | 14.3% | −3.4 (2.5) | 0.76 |
| highest fifth (187.3+) | 260 | 64 | 8.1% | 14.3% | −6.2 (1.7) | 0.57 |
| Spread −14 or shorter (big favourite) | 122 | 32 | 18.0% | 14.4% | +3.6 (2.4) | 1.25 |
| −13.5 to −7 | 192 | 47 | 10.9% | 13.5% | −2.6 (3.2) | 0.81 |
| −6.5 to −0.5 | 320 | 82 | 9.1% | 14.1% | −5.1 (1.7) | 0.64 |
| 0 to +6.5 | 325 | 78 | 7.7% | 14.1% | −6.4 (1.9) | 0.55 |
| +7 to +13.5 | 213 | 48 | 3.3% | 13.5% | −10.2 (2.8) | 0.24 |
| +14 or longer | 108 | 27 | 11.1% | 14.2% | −3.1 (6.1) | 0.78 |
| Layoff under 10 days | 956 | 234 | 7.9% | 14.7% | −6.7 (0.5) | 0.54 |
| 10 to 19 days | 177 | 43 | 10.7% | 11.7% | −0.9 (2.9) | 0.92 |
| 20+ days | 147 | 37 | 14.3% | 12.0% | +2.3 (3.2) | 1.19 |
| Missed the team's last game | 64 | 14 | 10.9% | 12.7% | −1.7 (5.3) | 0.86 |

Receiving yards and receptions pooled. Cell baseline 10.1% against 9.6% (lift 1.06).

| Condition | Legs | Player-games | Observed | `p0` | Observed − `p0` (SE) | Lift |
|---|---:|---:|---:|---:|---:|---:|
| Absent receiving-yard share 0 | 212 | 28 | 3.3% | 8.9% | −5.6 (0.5) | 0.37 |
| 0 to 0.10 | 1,375 | 218 | 8.0% | 10.1% | −2.1 (0.9) | 0.80 |
| 0.10 to 0.25 | 2,087 | 306 | 10.4% | 9.4% | +1.0 (0.8) | 1.10 |
| **0.25 to 0.40** | 806 | 116 | 16.4% | 9.5% | +6.8 (2.0) | 1.72 |
| 0.40+ | 248 | 32 | 4.4% | 8.5% | −4.1 (1.5) | 0.52 |
| No top-three receiver sat | 2,873 | 441 | 9.1% | 9.9% | −0.8 (0.7) | 0.92 |
| **One sat** | 1,647 | 233 | 12.6% | 9.2% | +3.4 (1.3) | 1.37 |
| Two or three sat | 208 | 26 | 4.3% | 7.8% | −3.5 (1.6) | 0.56 |
| QB1 out | 591 | 88 | 8.6% | 9.7% | −1.0 (2.3) | 0.89 |
| QB1 in | 4,137 | 612 | 10.3% | 9.5% | +0.8 (0.4) | 1.08 |
| Implied team total under 21 | 1,031 | 151 | 11.8% | 9.5% | +2.3 (1.1) | 1.24 |
| 21 to 25 | 1,283 | 175 | 7.9% | 9.1% | −1.2 (0.8) | 0.87 |
| 25 to 29 | 1,188 | 180 | 10.6% | 9.7% | +0.9 (1.3) | 1.10 |
| 29 to 33 | 694 | 113 | 8.1% | 10.0% | −1.9 (1.3) | 0.81 |
| 33 to 37 | 351 | 50 | 15.1% | 9.6% | +5.5 (2.6) | 1.58 |
| 37+ | 181 | 31 | 10.5% | 10.3% | +0.2 (3.0) | 1.02 |
| Opponent pass allowed, lowest fifth (under 171.4) | 923 | 139 | 8.9% | 9.6% | −0.8 (1.7) | 0.92 |
| second fifth | 964 | 146 | 7.3% | 9.9% | −2.6 (0.9) | 0.74 |
| third fifth | 948 | 135 | 12.9% | 9.2% | +3.6 (1.4) | 1.39 |
| fourth fifth | 947 | 134 | 10.1% | 9.3% | +0.8 (1.2) | 1.09 |
| highest fifth (248.5+) | 946 | 146 | 11.3% | 9.7% | +1.6 (0.7) | 1.17 |
| Spread −14 or shorter | 415 | 67 | 13.0% | 10.2% | +2.8 (2.0) | 1.28 |
| −13.5 to −7 | 783 | 115 | 8.8% | 9.6% | −0.8 (1.5) | 0.91 |
| −6.5 to −0.5 | 1,178 | 178 | 10.3% | 9.5% | +0.8 (1.4) | 1.09 |
| 0 to +6.5 | 1,219 | 176 | 8.6% | 9.4% | −0.8 (1.5) | 0.92 |
| +7 to +13.5 | 721 | 102 | 11.5% | 9.4% | +2.1 (1.4) | 1.22 |
| +14 or longer | 412 | 62 | 10.9% | 9.9% | +1.1 (1.9) | 1.11 |
| Layoff under 10 / 10–19 / 20+ days | 3,575 / 542 / 611 | 536 / 78 / 86 | 10.1% / 10.9% / 9.5% | 9.5% / 9.6% / 9.6% | +0.5 (0.3) / +1.3 (1.2) / −0.1 (1.7) | 1.06 / 1.13 / 0.99 |
| Missed the team's last game | 387 | 51 | 7.2% | 9.5% | −2.3 (1.9) | 0.76 |

Reading:
- **Receivers: a moderate vacancy raises breakouts; a wipe-out does not.** One top-three receiver out, or 25–40% of receiving yards absent, lifts the breakout rate to 12.6% and 16.4% against 9–10% predicted. With two or more out, or 40%+ absent, the rate falls to 4.3–4.4% (26 and 32 player-games). A single threshold at 0.25 mixes the two; use a band.
- **Rushers: RB1 sat is the usable flag** (15.0% against 8.6%; only 21 player-games). The carry-share bands are not monotone.
- **Game script beats matchup for rushers.** Favourites of 14+ hit 18.0%; underdogs of 7 to 13.5 hit 3.3%. Opponent rush yards allowed shows nothing beyond a low rate against the stingiest fifth.
- QB1 out and layoff show no reliable effect. Layoff 20+ days exists only in the postseason.
- Implied team total 33–37 is high in both groups, but the 37+ band is not, so it fails the both-sides band check.

## 6. Floors (floor region, `p0 >= 0.85`)

| Cell | Legs | Player-games | Observed | `p0` | Misses | Observed − `p0` (SE) |
|---|---:|---:|---:|---:|---:|---:|
| All | 292 | 237 | 90.8% | 89.3% | 27 | +1.5 (1.5) |
| Rush yards | 55 | 47 | 90.9% | 89.3% | 5 | +1.6 (3.7) |
| Receiving yards | 13 | 13 | 92.3% | 85.8% | 1 | +6.5 (2.7) |
| Receptions | 224 | 193 | 90.6% | 89.4% | 21 | +1.2 (1.4) |
| Nov 24–28 | 209 | 166 | 91.4% | 89.3% | 18 | +2.1 (0.8) |
| Championships | 34 | 29 | 82.4% | 88.7% | 6 | −6.3 (9.7) |
| **Postseason** | 49 | 42 | 93.9% | 89.5% | 3 | +4.4 (4.0) |
| QB1 out | 34 | 28 | 91.2% | 89.8% | 3 | +1.4 (3.9) |
| QB1 in | 258 | 209 | 90.7% | 89.2% | 24 | +1.5 (1.5) |
| Player missed the team's last game | 7 | 7 | 71.4% | 87.7% | 2 | −16.3 (18.5) |
| Player played last game | 285 | 230 | 91.2% | 89.3% | 25 | +1.9 (1.3) |
| Underdog by 10+ | 40 | 32 | 92.5% | 89.7% | 3 | +2.8 (2.9) |
| Others | 252 | 205 | 90.5% | 89.2% | 24 | +1.3 (1.8) |
| `p0 >= 0.90` | 120 | 112 | 94.2% | 92.3% | 7 | +1.8 (2.3) |

Only 35 of 11,938 legs reach `p0 >= 0.93` (97.1% observed). With a four-game window, almost no college floor clears a 0.93 bar; the floor supply is receptions 2+ for high-volume receivers and little else. The returning-player cell is 7 legs.

## 7. NO-ceiling legs (breakout region, `p0 <= 0.10`, so model NO >= 0.90)

| Cell | Legs | Player-games | YES rate | `p0` | NO hit rate | YES − `p0` (SE) |
|---|---:|---:|---:|---:|---:|---:|
| All | 3,154 | 744 | 4.3% | 5.0% | 95.7% | −0.6 (0.3) |
| Rush yards | 390 | 169 | 1.0% | 6.7% | 99.0% | −5.7 (0.9) |
| Receiving (both) | 2,764 | 611 | 4.8% | 4.7% | 95.2% | +0.1 (0.3) |
| Vacancy share >= 0.25 | 713 | 169 | 6.0% | 4.9% | 94.0% | +1.2 (0.9) |
| Vacancy share < 0.25 | 2,441 | 586 | 3.9% | 5.0% | 96.1% | −1.2 (0.4) |
| A starter sat (RB1 or receiver) | 1,176 | 252 | 5.6% | 4.6% | 94.4% | +1.0 (0.9) |
| None sat | 1,978 | 508 | 3.6% | 5.2% | 96.4% | −1.6 (0.6) |
| Implied team total >= 30 (top fifth) | 662 | 165 | 4.5% | 5.0% | 95.5% | −0.5 (1.0) |
| Under 30 | 2,492 | 579 | 4.3% | 5.0% | 95.7% | −0.7 (0.4) |
| Vacancy or high total | 1,265 | 307 | 5.1% | 5.0% | 94.9% | +0.1 (0.9) |
| Neither | 1,889 | 445 | 3.9% | 5.0% | 96.1% | −1.1 (0.6) |
| Postseason | 753 | 182 | 3.7% | 5.0% | 96.3% | −1.3 (0.7) |
| Rush, RB1 sat | 36 | 16 | 0.0% | 6.5% | 100% | −6.5 (0.6) |
| Rung at or below the window maximum | 72 | 64 | 5.6% | 8.3% | 94.4% | −2.8 (2.0) |
| Rung above the window maximum | 3,082 | 741 | 4.3% | 4.9% | 95.7% | −0.6 (0.3) |

Vacancy costs a NO-ceiling leg about 2 points of hit rate (94.0% against 96.1%); a sat starter costs the same (94.4% against 96.4%). High implied team total costs nothing. None of these cells were priced; no ask exists.

## 8. Usage redistribution

Backs with prior mean carries 6+ who are not RB1 (present rows; "other" = regular season plus championships):

| Cell | Team-games | Rows | Prior carries → actual | Prior rush yards → actual |
|---|---:|---:|---|---|
| RB1 sat, other; lead remaining back | 20 | 20 | 7.7 → 13.0 (6 of 20 gained 8+ carries) | 37.9 → 53.9 |
| RB1 sat, postseason; lead remaining back | 4 | 4 | 8.3 → 12.0 (1 of 4 gained 8+) | 49.4 → 47.5 |
| RB1 sat, other; all eligible backs | 20 | 25 | 7.5 → 11.7 | 38.9 → 50.4 |
| RB1 sat, postseason; all eligible backs | 4 | 5 | 8.0 → 12.0 | 46.6 → 52.8 |
| RB1 played, other; non-RB1 backs | – | 173 | 8.7 → 7.8 | 44.2 → 36.9 |
| RB1 played, postseason; non-RB1 backs | – | 34 | 8.8 → 7.8 | 44.7 → 45.6 |
| RB1 himself, other | – | 262 | 14.3 → 12.9 | 74.7 → 63.2 |
| RB1 himself, postseason | – | 41 | 14.1 → 11.2 | 71.2 → 55.5 |

Receivers (prior mean receptions 2+):

| Top-three receivers sat | Group | Team-games | Rows | Prior receptions → actual | Prior receiving yards → actual |
|---|---|---:|---:|---|---|
| 0 | other | 179 | 681 | 3.8 → 3.3 | 46.5 → 40.3 |
| 1 | other | 95 | 295 | 3.5 → 3.4 | 42.9 → 44.6 |
| 2+ | other | 14 | 29 | 3.4 → 3.1 | 36.3 → 41.0 |
| 0 | postseason | 20 | 87 | 3.6 → 3.5 | 46.5 → 43.7 |
| 1 | postseason | 19 | 60 | 3.2 → 3.4 | 38.4 → 39.4 |
| 2+ | postseason | 3 | 9 | 2.6 → 1.8 | 28.4 → 18.8 |
| Remaining top-three, none sat | other / post | – | 478 / 58 | 4.2 → 3.7 / 4.2 → 4.0 | 56.3 → 48.0 / 57.4 → 51.6 |
| Remaining top-three, one or more sat | other / post | – | 180 / 36 | 4.1 → 4.1 / 3.6 → 4.0 | 57.8 → 56.9 / 50.0 → 50.1 |

A back behind an absent RB1 gains about 5 carries and 16 yards against a baseline that loses about 1 carry and 7 yards. A receiver with one top-three teammate out holds his mean while the baseline regresses by about 6 yards. Postseason RB1s who played lost 2.9 carries and 15.7 yards against their window (41 rows).

## 9. Caveats

- One season, 6.5 weeks of usable games (files start Oct 27), 16 slate dates. The postseason sample is 23 games.
- Absence is read from the box score (post-kickoff knowledge, reason unknown). A live version needs a timestamped opt-out / availability feed (CLA-029 schema).
- Rows are conditional on appearing in the box; absent eligible players are dropped as voids.
- Opponent yards allowed are raw means, not schedule-adjusted. Scaling constants (28, 7, 160, 50, 230, 60) are fixed round numbers. The top-fifth cuts for implied team total (30) and opponent allowed were taken from the test legs.
- Quarterbacks (10+ pass attempts in the window) are excluded from both groups.
- No market price exists for any leg, so nothing here says a flag beats a book or a Kalshi ask.
- Not computed: prior-window frequency arm; bootstrap; a split of non-playoff bowls from the four playoff games; a continuous-control check of the receiver vacancy band; extension to the two newest summary files.

## 10. Programs

All passes are single-line `jq -s` programs run from the repo root.

1. **Panel**: `cat CLA-062_scripts/pp.jsonl gx.jsonl att.jsonl | jq -s -c '<build>' > ncaaf_pg.jsonl`. Rows are told apart by `has("grp")` (games), `has("qbsat")` (cross-check) and `has("v")` with group passing, rushing or receiving. Team-games are grouped on `e|t`, sorted by kickoff `k`; the window is `map(select(.k < $c.k)) | .[-4:]`; ids starting with `-` (the team row) are dropped from players and kept in team totals.
2. **Fit**: `jq -s -c '<fit>' ncaaf_pg.jsonl > ncaaf_oof.jsonl`. Uses the `fit`, `solve`, `dot`, `sig` definitions printed in `CLA-082_scripts/README.md` section 2 unchanged; block = 0 to Nov 21, 1 to Nov 28, 2 to Dec 5, 3 later; `range(1; 4)` test blocks.
3. **Evaluation**: `jq -s` over `ncaaf_oof.jsonl` rows with `has("p0")`, using `cs(f)` from the same README (returns null with under 2 dates). Bands use `group_by` on the count of cut points at or below the value.

Row format of `ncaaf_oof.jsonl`: `mk` (ry, recy, rec), `rg`, `b`, `e`, `id`, `sd`, `grp`, `k`, `mu`, `y`, `p0`, `p1`, `raw{n, t, vac, sat, qbsat, itt, tsp, opr, lay, last, gp, nw, rb1, wr3, v, xw, car, mcar, rec, mrec}`.
