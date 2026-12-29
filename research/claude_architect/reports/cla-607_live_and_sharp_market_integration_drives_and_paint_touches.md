# CLA-607 — Live and sharp-market integration: drives and paint touches (catalog NBA-06)

Worker 7, Claude Architect parallel runner, 2026-12-28 04:53–05:35 PT. Research, spec and prototype only. No bet placed, no RFQ, no production file edited, no daemon touched, no SQLite database or `-wal`/`-shm` file opened, no commit.

**Holdout.** Every outcome used is from games on or before 2026-12-25, so the Dec 27+ results stay sealed. Dec 26 has no ESPN summaries on disk, so no Dec 26 outcome is used either.

**Method.** `python3` and `duckdb` are refused in this runner, so every number comes from inline `jq` over JSON extracts. The Python gate prototype beside this report was **not executed**.

---

## 0. Bottom line

1. **Do not change any leg probability because of drives or paint touches, before tip or in game.** This holds alone and in combination with Kalshi steam, DraftKings line moves, injury news, or live first-half state.
   - About 180 looks were run on 9,466 graded Kalshi NBA prop legs (points, assists, threes; Dec 3–25; 109 games).
   - The best cell has z 3.05 and fails its walk-forward test (t 1.06).
   - The Bonferroni bar for 180 looks is |z| ≥ 3.6.
   - So the drive/paint family stays closed, as CLA-143, CLA-233, CLA-328, CLA-422 and CLA-514 found.

2. **Drives are inherited when a teammate is out, but the market already prices it.**
   - When the absent 20+-minute teammates averaged 4+ drives a game between them (VAC_DRV4), the remaining 20+-minute players gained +0.55 drives, +1.87 minutes, +1.71 points and +0.51 assists against their prior 8–20 games (242 player-games, 48 games).
   - This is the opposite of rebounds: CLA-602 found vacated rebound chances were *not* inherited.
   - Kalshi points legs in that state sit on their last mid: NO +0.6 ± 2.5 points (334 legs), YES −1.6 ± 3.5 (175).
   - The Out was stamped before the last quote on 90% of these legs, so the mid had already seen the news.

3. **What the live layer should do is re-quote, not re-weight.** Three timing results turn into gates (§5):
   - Kalshi mid moves of 2c or more pass through one-for-one on every market and side: the moved legs are calibrated at the new mid.
   - Last quotes taken more than 2 hours before tip overrate the leg by 2.0–3.5 points: 2–6 h is −2.0 ± 1.5 (915 legs), over 6 h is −3.5 ± 1.9 (336).
   - Quotes taken within 2 hours of tip are calibrated (4,494 legs, +0.2).
   - When a teammate's Out landed *after* the last quote, points NO ceilings ran −6.1 ± 4.5 (83 legs). The sign matches the +1.7-point mechanism.

4. **Live halftime: real in the box, worthless at leg level.**
   - Each first-half drive above the player's as-of expectation adds +0.29 ± 0.13 second-half points and +0.09 ± 0.04 assists, after controlling for first-half scoring. The sign is the same in both date halves.
   - But the second-half points SD is 5.4, so on unseen dates (Dec 15–25, 1,769 live legs, 40 games) the drive term makes Brier slightly *worse*: 0.1124 → 0.1129, t −1.07.
   - The halftime re-price without the drive term is the one to keep in shadow.
   - Its 95%+ bucket rates 98.6% and hits 97.6% (674 legs). That repeats CLA-124: no live YES floor is a 99% leg.

5. **Three shadow-only watch flags** to log, never to act on:
   - `OPP_BIG8` (opponent's absent players averaged 8+ rebounds between them) on assists YES floors: +6.7 ± 2.2 vs mid, 91 legs, 22 games. It is positive in both halves, but the walk-forward t is 1.06 and the box shows no assist gain (−0.07), so there is no mechanism.
   - `VAC_DRV4` on assists NO ceilings: +3.4 ± 2.5, walk-forward t 1.16.
   - `KAL_DN2` on assists YES floors (mid fell 2c+ in the last 6 h): +10.0 ± 4.4, 42 legs, walk-forward t 1.75.

**Ticket, stake and Dabble impact today: none.**
- Protected Picks stays on and `*PROT` stays mandatory on every YES player prop.
- Dabble stays exactly 16 legs, ranked by mid.
- When a safer rung is at its cap, switch to another player.
- Stake change: $0. Nothing here is a candidate for Blaine's sign-off yet.

---

## 1. Scope and how this fits the earlier briefs

| Brief | What it settled | What CLA-607 adds |
|---|---|---|
| CLA-143 | Play-by-play twins for drives, paint attempts and foul trips; null on real legs and on NBA/NCAAB tail totals | — |
| CLA-233 | Shadow feed `cla233.nba06.v1`; S1 foul-drawer flag not confirmed | Reuses `legs233.jsonl` (as-of features on 13,215 legs) |
| CLA-328 | Flags retired as selectors; floors depend on team result | — |
| CLA-422 | Ticket misses are minutes events, not drive collapses | Timing gates aimed at minutes news |
| CLA-514 | Cross-sport zone attack (slot, inside runs, rim share) is a dead family | Other sports stay spec-only (§7) |
| CLA-113 / CLA-114 | Steam passes through; Kalshi reprices 10–20 min after an ESPN Out stamp | Adds the drive-feature interaction and quote age |
| CLA-602 | Same live/sharp template on rebounds | Same template on drives; finds the opposite inheritance |

**Question asked here.** Does a drive/paint profile change how a leg should react to:
- (a) a Kalshi price move,
- (b) a sharp-book (DraftKings) game-line move,
- (c) teammate or opponent injury news,
- (d) live first-half state?

And what staleness checks should run before placement?

**Sports.** Core six only. The tests are NBA, because only NBA has a drive/paint twin with graded Kalshi legs. NCAAB stays off live tickets. NFL, NHL, NCAAF and MLB get spec notes only, based on CLA-514.

---

## 2. Data (all jq-readable; nothing sealed)

| Extract (`CLA-607_scripts/`) | Rows | Built from | Content |
|---|---:|---|---|
| `mv607.jsonl` | 11,238 | CLA-114 `ft.jsonl` (tracker quotes) | One row per NBA non-rebound contract and side:<br>• last pre-tip mid `ml`, ask `al`, width `wl`, minutes before tip `tl`<br>• first quote inside T−6h `me` / `te`<br>• projected minutes `pmn`, injury label |
| `j607.jsonl` | 9,466 | `mv607` × CLA-233 `legs233.jsonl` on ticker + side | Graded legs with as-of drive/paint features `f`. `ask == al` on all 9,466, so the graded ask is the last tracker quote |
| `j607b.jsonl` | 9,466 | + CLA-114 `ev.jsonl` + CLA-233 `stage_a_pg.jsonl` | Absences, using Out stamps before tip that held (realised minutes 0) for players with prior-10 minutes ≥ 20:<br>• teammates: `nout`, `vdrv` (sum of their as-of drives per game), `vpts`<br>• opponents: `nopp`, `oreb`, `odrv`<br>• `tm_pre_q` / `op_pre_q`: absences stamped before the last quote |
| `j607c.jsonl` | 8,551 | `j607b`, width ≤ 5c | Adds flags `dt3` (drive36 tercile; cuts 2.137 / 3.464), `hh` (A = Dec 3–14, B = Dec 15–25), `vhi`, `ohi`, `mk2` |
| `half607.jsonl` | 7,578 | 344 ESPN summaries `data/raw/nba_v2/summary/*.json` (Oct 20–Dec 25) | Per player-game:<br>• first- and second-half points, assists, driving FGA, lane FGA, fouls, first-half FT trips<br>• box minutes, points, assists |
| `ht607.jsonl` | 4,670 | `half607` × `j607c` (points and assists legs) | Halftime leg panel |
| `res_*.json` | — | — | Every result table quoted below |

**Validation of `half607`.**

| Check | Matches the box |
|---|---|
| Points, half split summed | 7,576 of 7,578 |
| Assists | 7,545 of 7,578 |
| Personal fouls | 6,508 of 7,578 (86%) |

Treat first-half fouls as approximate.

The drive count uses ESPN's "Driving …" shot types, the same definition as CLA-143 and CLA-233. It has r = 0.82 against the vendor rim-creation grade (CLA-143). NBA tracking drives are not on disk.

**Leakage controls.**
- Features are as-of (strictly earlier slates).
- An absent player's drive and rebound means use only games before the slate.
- Realised minutes = 0 is used only to keep Out stamps that held. The live definition (§5) uses the status at evaluation time instead.
- The halftime model is fitted on Dec 3–14 legs and scored on Dec 15–25.

**Class baseline at the last mid** (width ≤ 5c, with a T−6h quote; 8,551 legs, game-clustered SE):

| Market–side | n | Hit % | Last mid % | Residual (pts) | SE |
|---|---:|---:|---:|---:|---:|
| points NO | 2,072 | 82.6 | 82.7 | −0.1 | 0.8 |
| points YES | 1,044 | 79.2 | 80.5 | −1.3 | 1.3 |
| assists NO | 1,486 | 83.5 | 84.1 | −0.6 | 1.0 |
| assists YES | 807 | 85.0 | 83.2 | +1.8 | 1.3 |
| threes NO | 2,164 | 84.4 | 83.9 | +0.5 | 0.8 |
| threes YES | 978 | 81.7 | 80.1 | +1.6 | 1.2 |
| **all** | **8,551** | **82.9** | **82.7** | **+0.2** | **0.4** |

The last mid is the leg probability. That matches every earlier brief.

---

## 3. Pre-tip results

### 3.1 Kalshi steam × drive tercile (`res_a1_steam_by_drive.json`)

The move is last mid minus the first quote inside T−6h. "dn2" means it fell 2c or more; "up2" means it rose 2c or more.

| Market–side | Move | n | Games | Residual | SE | Hi-drive residual (n) | Lo-drive residual (n) |
|---|---|---:|---:|---:|---:|---|---|
| points YES | dn2 | 79 | 46 | +0.6 | 3.7 | +1.0 ± 6.9 (26) | −0.4 ± 7.0 (26) |
| points YES | up2 | 73 | 39 | −2.4 | 4.3 | +9.7 ± 5.6 (23) | −8.2 ± 8.4 (27) |
| points NO | dn2 | 132 | 52 | −0.5 | 3.9 | +8.8 ± 6.8 (41) | +2.7 ± 5.9 (45) |
| points NO | up2 | 204 | 73 | −1.9 | 3.4 | −5.6 ± 6.4 (54) | −2.5 ± 5.8 (86) |
| assists YES | dn2 | 42 | 31 | **+10.0** | 4.4 | +11.3 ± 6.0 (15) | +7.3 ± 10.0 (15) |
| assists YES | up2 | 36 | 26 | +3.4 | 6.5 | — | — |
| assists NO | dn2 | 85 | 41 | −0.5 | 4.4 | +2.7 ± 8.6 | −0.3 ± 9.1 |
| assists NO | up2 | 134 | 62 | +2.4 | 2.8 | +0.1 ± 5.8 | +9.2 ± 3.6 (48) |
| threes YES | up2 | 48 | 32 | +8.2 | 5.4 | — | — |
| threes NO | dn2 / up2 | 88 / 134 | — | +0.7 / +0.7 | 4.2 / 3.4 | — | — |

**Reading.**
- Moved legs are calibrated at the *new* mid on every market and side except assists YES dn2. That cell is z 2.3, with a walk-forward t of 1.75 (§3.4).
- The drive tercile adds nothing inside a moved bucket: SEs run 6–10 points and the signs flip between the up2 and dn2 rows.
- In the flat bucket, points NO by tercile is non-monotone (hi +2.9 ± 2.0, mid −4.9 ± 1.8, lo +2.4 ± 1.2). That is a noise shape, not a gradient.

**Rule:** Kalshi steam is information to re-quote on, never a reason to shift p.

### 3.2 Sharp-book (DraftKings) game-line moves × drive tercile (`res_d1_dk_moves.json`)

This uses CLA-113 `games_nba.jsonl` open/close lines. "fav_more" means the player's team spread moved 1.5+ toward that team.

| Market–side | Total up 2+ | Total down 2+ | Team became bigger favourite | Team became bigger dog |
|---|---|---|---|---|
| points NO | +0.4 ± 1.6 (584)<br>hi +1.8 ± 3.5<br>lo +4.6 ± 2.4 | −0.3 ± 1.7 (544)<br>hi +2.4 ± 4.1 | +0.8 ± 2.0 | −0.8 ± 2.6 |
| points YES | −0.6 ± 2.4 (301)<br>hi −2.4 ± 3.6 | −3.4 ± 2.1 (308)<br>hi −1.3 ± 4.4 | −4.5 ± 2.7 (154)<br>hi −6.7 ± 5.7 | −4.5 ± 3.7 |
| assists NO | −0.7 ± 1.8<br>hi −3.9 ± 3.1 | +1.0 ± 1.7<br>hi +6.6 ± 3.1 (138) | −3.5 ± 2.5 | +3.3 ± 2.2 |
| assists YES | +1.0 ± 2.1 | −0.3 ± 2.5 | +2.1 ± 2.8 | −3.8 ± 3.7 |

Each move bucket covers about 29 games.
- Nothing reaches |z| 2.2.
- The hi-drive assists NO cell on a falling total (+6.6 ± 3.1) is one cell out of 40 in this table.
- Points YES runs −4.5 under *both* spread directions, so it is the class's −1.3 base plus noise, not a spread effect.
- This repeats CLA-113 ("a game-line move does not predict NBA prop legs") and CLA-602 (rebounds).

### 3.3 Injury news: vacated drives and opponent bigs (`res_b1_news_cells.json`, `res_b2_mechanism.json`, `res_b4_opp_mechanism.json`)

Flag definitions:
- `VAC_DRV4`: the sum of absent 20+-minute teammates' as-of drives per game is 4 or more.
- `OPP_BIG8`: the sum of absent 20+-minute opponents' as-of rebounds per game is 8 or more.

The as-of ranges are what make these thresholds meaningful:
- Among legs with any teammate out, the vacated-drive median is 3.0 and the 90th percentile is 6.6.
- Among legs with any opponent out, the opponent-rebound median is 5.4 and the 90th percentile is 11.3.

**Leg residuals against the last mid:**

| Market–side | No teammate out | Vacated drives under 4 | VAC_DRV4 | VAC_DRV4, hi-drive player |
|---|---|---|---|---|
| points NO | −0.2 ± 1.0 (1,349) | −0.9 ± 1.8 (479) | +0.6 ± 2.5 (334, 33 g) | +4.4 ± 4.6 (82) |
| points YES | −2.1 ± 1.7 (694) | −1.0 ± 2.6 (270) | −1.6 ± 3.5 (175) | +1.9 ± 5.2 (56) |
| assists NO | −0.8 ± 1.3 (950) | −2.1 ± 1.5 (388) | +3.4 ± 2.5 (240) | **+10.8 ± 4.8 (73)** |
| assists YES | +2.2 ± 1.6 (538) | +3.4 ± 2.4 (204) | −5.8 ± 3.9 (124) | −5.5 ± 6.0 (59) |

| Market–side | No opponent out | Opponent rebounds out under 8 | OPP_BIG8 | OPP_BIG8, hi-drive player |
|---|---|---|---|---|
| points NO | −0.5 ± 1.1 | +0.3 ± 1.3 | +0.1 ± 3.2 (218) | +4.3 ± 6.2 |
| points YES | −2.1 ± 1.8 | −0.8 ± 2.0 | −1.9 ± 3.1 (122) | −4.3 ± 6.8 (41) |
| assists NO | −1.2 ± 1.4 | +1.0 ± 1.4 | −0.1 ± 2.4 (178) | +6.1 ± 5.6 |
| assists YES | −0.1 ± 1.7 | +2.7 ± 2.6 | **+6.7 ± 2.2 (91, 22 g)** | **+10.2 ± 3.0 (41)** |

**Box mechanism.** The table covers players with 20+ prior minutes, games Nov 15–Dec 25, and deltas against each player's prior 8–20 games.

| State | Player-games | Games | Δ drives | Δ minutes | Δ points | Δ assists | Δ drives/36 |
|---|---:|---:|---:|---:|---:|---:|---:|
| No teammate out | 1,183 | 127 | +0.02 | −0.16 | −0.20 | −0.07 | 0.00 |
| Vacated drives under 4 | 420 | 62 | +0.28 | +1.46 | +0.79 | +0.27 | +0.21 |
| **VAC_DRV4** | **242** | **48** | **+0.55** | **+1.87** | **+1.71** | **+0.51** | **+0.46** |
| No opponent out | 1,097 | 127 | +0.18 | +0.71 | +0.39 | +0.13 | — |
| Opponent rebounds out under 8 | 517 | 75 | +0.12 | +0.44 | +0.31 | +0.06 | — |
| OPP_BIG8 | 231 | 33 | +0.06 | −0.55 | −0.31 | −0.07 | — |

**Reading.**
- **Drives are inherited.** Remaining players take +0.46 drives per 36 on top of +1.9 minutes. Usage moves, unlike rebounding (CLA-602: on-floor chances fell −2.5 per 36).
- **The mid already carries the inheritance.** Points legs in VAC_DRV4 sit within 1–2 points of the last mid on both sides.
  - 90% of the Outs were stamped before the last quote.
  - Kalshi reprices teammates 10–20 minutes after the ESPN stamp (CLA-114).
- **OPP_BIG8 on assists YES has no box mechanism.** Realised assists are −0.07, and minutes fall by 1.3 relative to the no-absence state, which reads like blowout risk when a weakened opponent is beaten easily. A +6.7 hit-rate lift without more assists is a sampling result.
- **VAC_DRV4 on assists NO contradicts its own box.** Realised assists *rise* (+0.51), yet NO ceilings hit above the mid. The mid fell only 0.6c on average, so this is not market over-reaction either. Treat it as noise.

### 3.4 Robustness splits and walk-forward (`res_b3` splits printed in the runs; WF below)

**Splits.**
- **OPP_BIG8, assists YES:**
  - by date half: Dec 3–14 +9.8 ± 3.2 (38 legs, 9 games); Dec 15–25 +4.5 ± 2.8 (53, 13 games);
  - absence stamped before the quote: +6.3 ± 2.3 (73);
  - opponent rebounds out ≥ 10: +8.7 ± 2.2 (62, 14 games); ≥ 6: +5.2 ± 2.7 (144);
  - all other assists YES: +0.7 ± 1.4 (775);
  - rungs: 59 legs at 2+, 27 at 4+, 5 at 6+.
- **VAC_DRV4, assists NO:**
  - by date half: +2.6 ± 3.5 (153, 20 games); +4.8 ± 3.1 (87, 13 games);
  - by drive tercile: hi +10.8, mid −0.8, lo +0.9 (non-monotone);
  - vacated drives ≥ 6: +5.1 ± 4.5.

**Walk-forward.**
- Method: fit the shift on Dec 3–14 flagged legs, shrink it by n/(n+100), cap at 0.995, and score on all Dec 15–25 legs of the market–side.
- t is computed over per-game summed Brier gains across 61 test games, zeros included.

| Rule | Train n | Raw train residual | Applied shift | Test flagged n | Brier at mid | Brier with shift | WF t |
|---|---:|---:|---:|---:|---:|---:|---:|
| OPP_BIG8 → assists YES | 38 | +9.8 | +2.7 | 53 | 0.123060 | 0.122869 | 1.06 |
| VAC_DRV4 → assists NO | 153 | +2.6 | +1.6 | 87 | 0.117502 | 0.117375 | 1.16 |
| VAC_DRV4 → assists YES (negative) | 78 | −3.4 | −1.5 | 46 | 0.123060 | 0.122797 | 1.46 |
| OPP_BIG8 and hi-drive → points YES | 16 | +6.2 | +0.9 | 25 | 0.170408 | 0.170487 | −1.00 |
| KAL_DN2 → assists YES | 16 | +9.4 | +1.3 | 26 | 0.123060 | 0.122920 | 1.75 |

None reaches t 2, let alone the 3.0 promotion bar. All five go to the shadow ledger as watch flags.

---

## 4. Live in-game results (`res_c1_halftime_fit.json`, `res_c2_halftime_eval.json`)

### 4.1 Does first-half driving predict second-half production?

The OLS fit is per unique player-game, using players with a points or assists leg:

`y = H2 stat − 0.5 × pre-game mean × fa`, where `fa = 0.8` if the player had 3+ first-half fouls, else 1.

Regressors:
- `x1 = H1 stat − 0.5 × mean`
- `x2 = H1 driving FGA − 0.5 × drive36 × projected minutes / 36` (the drive surplus)

| Market | Sample | n | b(x1) | b(x2) drive surplus | SE(b2) |
|---|---|---:|---:|---:|---:|
| points | Dec 3–14 | 596 | 0.110 | +0.204 | 0.177 |
| points | Dec 15–25 | 471 | 0.043 | +0.401 | 0.204 |
| points | pooled | 1,067 | 0.082 | **+0.292** | 0.133 |
| assists | Dec 3–14 | 494 | 0.082 | +0.116 | 0.059 |
| assists | Dec 15–25 | 404 | 0.084 | +0.062 | 0.058 |
| assists | pooled | 898 | 0.081 | **+0.091** | 0.041 |

Other fitted quantities:
- The drive surplus has an SD of 1.07 (points rows) and 1.13 (assists rows).
- Second-half SDs are 5.35 points and 1.69 assists.
- The fitted dispersion φ (variance / mean of second-half output) is 2.9 for points and 1.22 for assists.

**Interpretation.** A player with two more first-half drives than usual projects about +0.6 second-half points. That is the right sign and it holds in both halves, but it is roughly 1/9 of a second-half SD. First-half scoring itself carries little forward (b about 0.08–0.11): there is no hot hand worth pricing.

### 4.2 Leg-level halftime re-price, walk-forward

All three models use Normal tails with continuity correction and variance φ × μ.

| Model | Second-half mean μ₂ |
|---|---|
| M0 | 0.5 × mean × fa |
| M1 | M0 + intercept + b1 × x1 (fitted on Dec 3–14) |
| M2 | M1 + b2 × drive surplus |

Legs are scored only if still live at half (stat < k for both sides).

| Window | Legs | Games | Hit % | Brier, pre-game mid | Brier M0 | Brier M1 | Brier M2 | t(M2 vs M1) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Dec 3–14 (fit window) | 2,197 | 48 | 80.0 | 0.1518 | 0.1110 | 0.1105 | 0.1102 | 0.75 |
| **Dec 15–25 (unseen)** | **1,769** | **40** | **81.7** | **0.1418** | **0.1122** | **0.1124** | **0.1129** | **−1.07** |

**M2 calibration on unseen dates:**

| Rated band | Legs | Mean rated % | Hit % |
|---|---:|---:|---:|
| 85–90 | 166 | 87.7 | 82.5 |
| 90–95 | 175 | 92.8 | 93.7 |
| 95+ | 674 | 98.6 | 97.6 |

**By market on unseen dates (M1):**

| Market–side | Legs | Hit % | M1 rated % |
|---|---:|---:|---:|
| points YES | 275 | 66.9 | 70.4 |
| points NO | 772 | 84.7 | 83.3 |
| assists YES | 154 | 70.8 | 68.9 |
| assists NO | 568 | 87.9 | 86.0 |

**Reading.**
- Any halftime state beats the pre-game mid by 0.03 Brier. That is simply information arriving.
- The drive term adds nothing out of sample.
- Even the simple re-price is about 1 point overconfident at 95%+ and about 5 points overconfident at 85–90%.
- So:
  - log M1 in shadow only;
  - haircut it by 1 point at 95%+ and 5 points at 85–90%;
  - never treat a live points/assists floor as a 99% leg, which agrees with CLA-124.

---

## 5. Gate and boost specification (pre-placement)

The decision rule here is: **gate on timing, re-quote on news, boost nothing.**

### 5.1 Inputs and timing

| Input | Source | Refresh | Staleness limit |
|---|---|---|---|
| Kalshi leg quote (bid/ask/width) | Kalshi GET orderbook/market (GET-only) | At build and again ≤ 60 s before each placement | Age ≤ 120 min at build; re-fetch at placement |
| Sharp-book game lines (DK/FD spread, total, h2h) | The Odds API 5M featured markets: `bookmakers[].last_update`, `markets[].last_update` | Every 5 min in the T−3h window; 30 min before that | `last_update` age ≤ 15 min inside T−90 min |
| Injury status | Official NBA injury report editions plus ESPN injuries (CLA-114 sources) | Every 5 min in T−90 min; 30 min before that | Status age ≤ 20 min inside T−90 min |
| Drive/paint as-of features | CLA-233 stage B (`stage_b_asof.jq`) on summaries strictly before the slate | Nightly | Newest summary ≤ 2 slates old; otherwise mark `OK_STALE` |
| Live state (for in-game legs only) | ESPN play-by-play / live tape | Every poll | Cross-check the score against the previous poll and the Kalshi ladder (CLA-124 stale-score trap) |

The Odds API fields are from the CLA-114 archive notes. Billing and endpoint details are unverified here because web access is withheld in this runner.

### 5.2 Gate stages (in order)

**G0 — quote freshness (all NBA prop legs).** The rule is the same for every leg, whatever its drive profile:
- `quote_age_min > 120` → `REQUOTE`.
- Evidence: legs whose last tracker quote was taken 2–6 h before tip ran −2.0 ± 1.5; over 6 h, −3.5 ± 1.9.
- Caveat: the tracker stops quoting players with news, so part of this is selection. That makes the gate *more* necessary, not less.

**G1 — news after quote.**
- If any teammate or opponent with prior-10 minutes ≥ 20 changed status after `quote_ts` → `REQUOTE`, then wait 20 minutes after the status stamp before accepting the new quote (CLA-114: Kalshi is fully moved by 10–20 minutes).
- Evidence: points NO ceilings with a teammate Out after the quote ran −6.1 ± 4.5 (83 legs). The mechanism is +1.7 points when vacated drives ≥ 4.
- Do **not** shift p. CLA-114 found pre-news and post-news mids have the same Brier once re-quoted.

**G2 — sharp-line drift.**
- If the DK/FD total moved 2+ points, or the team spread moved 1.5+ points, since `quote_ts` → `REQUOTE`.
- Steam passes through to tail legs one-for-one (CLA-113), and prop legs are calibrated at the moved mid (§3.1). The risk is only a stale Kalshi price.

**G3 — Kalshi move.**
- If |mid now − mid at T−6h| ≥ 2c → accept the current mid as p and log `KAL_MOVE`. Never fade or chase it.
- The assists YES dn2 watch flag is logged only.

**G4 — drive/paint context (shadow only).** Compute and log `VAC_DRV4`, `OPP_BIG8`, `DRV_T3` and `DRV_SURPLUS_H1`. Action is always `NONE`.

**G5 — existing ticket rules.** These are unchanged and apply after G0–G4:
- Protected Picks on; `*PROT` on every YES player prop; `*PROT` YES needs a 96c+ quote (CLA-276/296).
- No player NO ceilings on Kalshi tickets.
- Switch player rather than taking a tighter rung.
- Exposure and wave caps.
- No NCAAB legs.

### 5.3 Effect on each leg type

| Leg type | Drive/paint effect | Live/sharp effect | Action |
|---|---|---|---|
| Protected star floors (`*PROT` YES) | None. Drivers do hit floors more, but the mid prices it (CLA-143/328). Dec 26 high-drive *PROT* legs went 82.0% vs 93.3% (CLA-328) | G0/G1 re-quote. Minutes news is the real miss source (CLA-422) | No boost; re-quote. Keep the 96c rule |
| Right-tail breakouts (YES high rungs) | VAC_DRV4 lifts points by +1.7 on average, already priced | Re-quote after news; never pre-empt the move | None. Shadow-log VAC_DRV4 as a context tag |
| Independent extreme tail totals/spreads | NBA totals null vs drives/paint (CLA-143); DK moves pass through | G2 re-quote | None from this family |
| Dabble 16-leg | No tercile ordering on Dabble legs (CLA-233) | Prefer early injury-checked lines; on game days with late news, rebuild after the 20-min settle | Rank by mid; always exactly 16 legs |
| Combo multiplier efficiency | — | Re-quoting avoids paying a stale-price multiple on a leg whose fair p dropped 2–6 points | Gate only |
| Pre-bet / post-mortem audit | Log flags | Log quote age, news-after-quote, line drift | Schema §6 |

Stakes: no change ($0 delta). The placer's `--stake` remains whatever Blaine requests.

### 5.4 Pseudocode

```
for leg in candidate_legs (NBA player props):
    q = kalshi_quote(leg)                       # GET only
    age = now - q.ts
    news = status_changes(team, opp, since=q.ts, min_prior10=20)
    drift = oddsapi_drift(game, since=q.ts)     # DK/FD total and spread
    flags = []
    if age > 120 min:                 flags += ["G0_STALE_QUOTE"]
    if news:                          flags += ["G1_NEWS_AFTER_QUOTE"]
    if drift.total >= 2 or drift.spread >= 1.5: flags += ["G2_SHARP_DRIFT"]
    if any G0/G1/G2:
        wait until max(news.stamp) + 20 min; q = kalshi_quote(leg); re-run G0..G2 once
        if still flagged: action = "HOLD_REQUOTE" (leg not eligible this wave)
    p = q.mid                                   # never shifted by drive/paint
    shadow = drive_paint_context(leg)           # VAC_DRV4, OPP_BIG8, DRV_T3; action NONE
    if abs(q.mid - mid_T6h) >= 0.02:  flags += ["G3_KAL_MOVE"]   # log only
    apply existing ticket rules (PROT, 96c, switch-player, caps, no NCAAB)
    write shadow row (§6)
```

In game (shadow only): at half, `p_live = M1(leg)` with the §4.2 haircut. Log `drive_surplus_h1` and `p_live_m2` for monitoring.

---

## 6. Shadow-output schema `cla607.nba06_live.v1`

One JSON row per candidate leg per evaluation. The output is inert: `promoted=false`, `action` ∈ {`NONE`, `HOLD_REQUOTE`}.

| Field | Type | Definition |
|---|---|---|
| `schema` | str | `cla607.nba06_live.v1` |
| `eval_ts` | ISO UTC | Evaluation time |
| `slate`, `event_id`, `ticker`, `side`, `market`, `k` | — | Leg identity |
| `player_id`, `player`, `team`, `opp` | — | ESPN ids/abbreviations |
| `tip_ts` | ISO UTC | Scheduled tip |
| `quote_ts`, `quote_age_min`, `bid`, `ask`, `mid`, `width` | — | Kalshi quote used |
| `mid_t6h`, `kal_move_c` | float | First mid inside T−6h; move in cents |
| `news_after_quote` | list | `{player_id, status_from, status_to, stamp, prior10_min, rel: teammate/opponent}` |
| `vac_drv` | float | Sum of absent 20+-minute teammates' as-of drives per game (status Out at eval) |
| `opp_reb_out` | float | Sum of absent 20+-minute opponents' as-of rebounds per game |
| `drive36`, `drive36_tercile` | float, str | As-of drive rate; cuts 2.137 / 3.464 (Dec panel) |
| `dk_total_drift`, `dk_spread_drift`, `odds_last_update_age_min` | float | Odds API 5M featured lines since `quote_ts` |
| `flags` | list | `G0_STALE_QUOTE`, `G1_NEWS_AFTER_QUOTE`, `G2_SHARP_DRIFT`, `G3_KAL_MOVE`, `VAC_DRV4`, `OPP_BIG8`, `KAL_DN2_AST_YES`, `FEATURES_OK_STALE` |
| `p_leg` | float | Always the current mid |
| `live` | obj/null | `{period, clock, stat_h1, drive_surplus_h1, fouls_h1, p_live_m1, p_live_m1_haircut, p_live_m2}` |
| `action` | str | `NONE` or `HOLD_REQUOTE` |
| `promoted` | bool | Always false |
| `source_versions` | obj | Feature build, quote and odds snapshot ids |

Post-mortem join key: `ticker + side + slate`. After settlement, append `result`, `realised_min`, `realised_drives`, `teammate_out_realised` from the box.

---

## 7. Other core sports (spec only)

- **NCAAB:** rim share is null on spreads (CLA-514, t 1.19), and NCAAB is excluded from live tickets. The G0–G2 timing gates apply unchanged to tail totals, where CLA-113 showed steam passes through −4 to −6 points.
- **NFL:** the inside-run share shadow flag (`NFL_RB_INSIDE_HEAVY`, CLA-514; weeks 13–16 only) stays shadow. The gates follow the CLA-591–601 NFL live/steam briefs: QB identity and an inactive-list re-quote.
- **NHL:** inner-slot share is null against the production pmf and the mid (CLA-514). Goalie confirmation remains the timing gate.
- **NCAAF and MLB:** there is no drive/paint analogue with a tested mechanism. MLB is spec only (2027 holdout).

---

## 8. Promotion criteria (any flag or the halftime model)

All of the following must hold, and Blaine must approve before anything is opened or promoted:

1. A pre-registered rule from this report, with thresholds unchanged: `VAC_DRV4` with vacated drives ≥ 4, `OPP_BIG8` with opponent rebounds out ≥ 8, `KAL_DN2` at 2c, and M1/M2 as specified. Log it in the multiple-testing ledger as about 180 looks plus each forward version.
2. Forward data only from slates opened after Blaine's approval. Dec 27+ stays sealed for research until he says otherwise, and one untouched holdout is kept.
3. At least 150 flagged legs over at least 40 games, with the forward Brier gain over the mid at **t ≥ 3.0** clustered by game, and the same sign in both forward halves.
4. A concordant box mechanism. OPP_BIG8 currently fails this (assists −0.07).
5. A paper test on single contracts before any parlay use. *PROT and 96c rules still apply.
6. The live halftime model must also show calibration within 1 point in the 90%+ bands on 300+ forward legs before it may set a live leg probability.

None of the five flags meets criterion 3 today; the best is t 1.75.

---

## 9. Multiple testing, limits, honest caveats

- **About 180 looks:**
  - 72 steam cells
  - 48 news cells
  - 40 DK cells
  - 15 robustness splits
  - 5 walk-forward rules
  - 4 halftime fits/evaluations
  - plus the staleness cells

  Bonferroni at α 0.05 needs |z| ≥ 3.6. The largest is 3.4 (OPP_BIG8 × hi-drive, 41 legs).
- **One season, 23 graded dates, 109 games.** Flag cells span 9–33 games, so game-clustered SEs are rough.
- **Drives are ESPN "Driving" shot types**, not NBA tracking drives (passes, turnovers and fouls off drives are missed). Foul parsing matches the box on 86%.
- **The tracker "last quote" is the graded ask.** Quote age partly reflects when the tracker stopped quoting, which is a selected sample. The G0 gate is still the safe direction.
- **The `.min == 0` filter uses realised minutes** to keep Outs that held. A live implementation must use the status at evaluation time, which adds false Outs (about 2–30% depending on status class, CLA-114).
- **Cross-check with sibling briefs that landed during this run:**
  - CLA-609 (self-created share, live/sharp) found that teammate absences lift creators' points by about +4 and that the mid under-applies it, with walk-forward t 1.5. That agrees in direction with the VAC_DRV4 box mechanism here and is also below the bar.
  - CLA-608 reports its halftime Normal re-price as calibrated. Here the 85–90% band ran 5 points overconfident on 166 unseen legs. The two specifications differ, so reconcile them before using either live.
- **Not testable from readable files:** Odds API props latency (props sit only at the close in the archive, CLA-114), and in-game Kalshi prop quotes.

---

## 10. Reproduction

All extracts, result files, programs and the unexecuted prototype are under `research/claude_architect/reports/CLA-607_scripts/`. Its `README.md` lists every program as run (inline jq, absolute paths). `cla607_drive_live_gate.py` implements §5.2 and §6 and has **not been executed** (python3 refused).

Personas:
- **Devon** built the gates and the halftime model.
- **Maya's** objections are recorded above: no mechanism for OPP_BIG8, a box that contradicts VAC_DRV4 on assists NO, the out-of-sample Brier loss for the drive term, selection in quote age, and the look count.
- **Sora's** note: the inheritance asymmetry (drives inherited, rebound chances not) is the structural takeaway. Usage stats follow absences, while opportunity stats depend on the teammate mix. Pricing already knows the first part.
