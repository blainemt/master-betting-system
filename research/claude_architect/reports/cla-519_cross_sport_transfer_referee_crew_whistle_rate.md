# CLA-519: Cross-sport transfer of referee crew whistle rate (NBA-11 / NHL-08 / MLB-06 family)

**Author:** Claude (Chief Quant and Pre-Live Auditor). **Date:** 2026-12-28. **Status:** research, specification and prototype only. No bet, RFQ, production edit, daemon action, database access or git state change. Every game dated 2026-12-27 or later was dropped from every computation (holdout seal).

## Executive summary

1. **It transfers as a mechanism but not as a pre-bet edge.** In every sport where officials can be rated, the official's tendency persists weakly. A strictly prior crew index predicts the next game's whistle residual at r = 0.11 (NBA), 0.11 (NHL) and 0.20 (NCAAB). For NFL referees it is about 0.00 on totals, margins, blowouts and overtime over 27 seasons. [M]
2. **A three-link chain predicts the size of any crew effect on a leg:** crew → whistle (r1) × whistle → leg (oracle slope). It matches what was measured where samples are large. NHL NO Over 9.5: chain −0.25 points per SD, measured −0.23 (SE 0.40, 4,123 games). NBA 2023–26 crew-to-total-residual: chain r 0.026, measured 0.037 (3,517 games). [M]
3. **Even a perfect whistle forecast is worth only a few points on a 90% leg.** Moving from the lowest to the highest realised-whistle tercile shifts NO Over tails by −8.6 points (NBA close+20), −11.3 (NCAAB close+20) and −4.8 (NHL Over 9.5). The same shift is about zero for NCAAF penalties (close+21). A crew forecast captures only r1 of that, so the realistic effect is **≤1 point per SD on every 85%+ leg family**. [M]
4. **Two cells beat the chain, and neither can be promoted.** (a) NBA 2026-27, NO Over close+15: −5.9 points per crew SD. It has z −2.5, walk-forward Brier −0.0028 (4 of 5 folds) and 0 of 25 placebos as large, but it is 7× the chain. Three earlier seasons put it at −1.2 (SE 0.6), and the 88% rung (close+20) is null. (b) NCAAB YES Over close−20: +2.6 points per SD, z 2.9, walk-forward −0.0006 (3 of 4 folds). NCAAB crews are **not published before tip** (CLA-238), and NCAAB is excluded from live tickets. Both are log-only forward tests. [M]
5. **NFL, NCAAF and MLB are dead or parked.** NFL referee identity was null on six walk-forward tail families (2006–2025, 5,247 test games, Brier equal or worse in every family). NCAAF has no officials on disk (0 of 313 summaries), and realised penalties barely move totals (r 0.05). MLB plate-umpire work has seven prior nulls; the mechanism is worth 0.15–0.3 points, and the next evidence comes from the 2027 forward gates. [M, R]
6. **Recommendation:** no veto, no selector, no rung change in any sport. Keep a single cross-sport log-only tag (`cla519.official_whistle.leg.v1`, prototype included) capped at ±1.0 point. Use realised whistle in post-mortems only. Stop queuing per-sport crew briefs: this is the 14th referee/umpire brief.

Evidence tags: **[M]** measured in this session (scripts under `CLA-519_scripts/`). **[R]** re-read from an earlier report or extract. **[D]** arithmetic on M/R. **[U]** not verified.

---

## 1. Scope and standing rules

- Sports: NBA, NFL, NHL, NCAAB, NCAAF, MLB only. The prototype raises an error for any other sport (`cla519_shadow_proto.py`, `tag_leg`).
- Every Kalshi parlay keeps Protected Picks on, and *PROT stays mandatory on every YES player prop. The tagger lints `PROT_REQUIRED` and never removes protection.
- Dabble slips are exactly 16 legs. Nothing here changes the leg count, and a crew tag is never a reason to add or drop a leg.
- If a safer ceiling rung is at its exposure cap, switch players (or games for totals). A crew bucket is never a reason to take a tighter rung.
- The target is true hit probability and calibration, not quote EV. Stakes are in dollars.
- Research only. Databases were not opened. Inputs are JSONL/CSV extracts and ESPN JSON summaries.

## 2. Prior work this brief builds on (not re-derived)

| Brief | Sport | What it established [R] |
|---|---|---|
| CLA-148 | NBA/NHL/NCAAB/NFL | As-of crew indices; persistence r 0.05–0.26; NBA 90c+ walk-forward Brier 0.06698 (ask) vs 0.06715 (crew); NFL referee r −0.02 |
| CLA-156, CLA-246 | NHL | 1 SD crew = +0.20 PP chances, +0.06 goals; 17,789 legs Brier worse with crew; Dec 26 forward worse |
| CLA-238 | NBA/NHL/NCAAB | Shadow jq stages; season-centring trap; **NCAAB has no pregame officials** |
| CLA-341 | NHL | Perfect-whistle bound ≤0.4 points; NO Over 9.5 92.8/92.7/93.6 by bucket; no NHL Protected series exists |
| CLA-344 | NCAAB | Team-based expected-whistle NO Over close+20 lead (z 2.4); does not carry to NBA |
| CLA-427 | NBA/NHL | Only 3.6% of 1,155 placed-leg misses are whistle-consistent |
| CLA-095/121/170/199/216/260/355/449 | MLB | Umpire effect 0.15–0.3 points on 90% legs; seven nulls; U0 missing-assignment lead without mechanism |

This brief adds four things: a common-scale chain across sports; oracle bounds for NBA, NCAAB and NCAAF; NFL margin, blowout, overtime and season-to-season tests; and walk-forward plus placebo checks on the two cells that beat the chain.

## 3. Data used and availability per sport

| Sport | Official analog | Pre-bet availability | Data used here [M] | Gaps |
|---|---|---|---|---|
| NBA | 3-person crew; fouls per 48 | official.nba.com about 9 AM ET; on disk in `research/context/<date>.json` from Dec 8. Pregame equals postgame crew in 59/60 (CLA-148) | `CLA-148_scripts/nba_crew.jsonl` (4,004 games, 3,517 rated) + `CLA-085_scripts/nba_feat.jsonl` closes (344 games, 2026-27) | No NBA closes before 2026-27 in jq/py-readable extracts |
| NHL | 2 referees; PP chances per 60 | scoutingtherefs.com, about 8:30–10:35 AM PT (CLA-341) | `CLA-341_scripts/gz.jsonl` (4,535 games, 4,123 rated), `CLA-148_scripts/nhl_crew.jsonl` | Ratings stop Nov 28 in `ref_history`; alias traps (Luxmore, L'Ecuyer) |
| NCAAB | 3-person crew; fouls | **None pregame** (post-tip on ESPN) | `CLA-148_scripts/ncaab_crew.jsonl` (2,696; 1,226 rated) + `CLA-061_scripts/feat.jsonl` closes | Excluded from live tickets anyway |
| NFL | Referee (crew chief) | Weekly assignments are public midweek [U on repo source] | `data/raw/nfl_games.csv` (7,506 games with close; 7,340 with a referee; 6,885 rated with n ≥ 8) | Penalty counts not readable (play-by-play not on disk); 2026 referee filled for 65 games |
| NCAAF | Conference crews | Not published in a feed we hold | `data/raw/cfb/summary/*.json` (313 completed games Oct 27–Dec 26 with close and penalty counts) | `gameInfo.officials` empty in 313 of 313 |
| MLB | Plate umpire; called-strike zone | Morning of / rotation, tiered (CLA-095 §6) | Not re-run (season over; CLA-355 `st355.jsonl` covers 2026) | 2027 only |

## 4. The cross-sport chain (new, common scale)

Definitions (all strictly prior to the game):
- `cw`: as-of crew whistle index (NBA/NCAAB fouls per 48 or 40; NHL season-centred crew z on PP chances per 60). Carry-over is 0.6 per season, with shrinkage as in CLA-148/CLA-246.
- `ew`: realised whistle residual after league and team adjustment (NHL: realised PP chances per 60, `y`).
- Oracle slope: linear-probability slope of the tail-leg indicator on z-scored *realised* whistle. It gives the value of a perfect whistle forecast.
- Implied crew effect = r1 × oracle slope. Measured crew effect = slope of the tail indicator on z-scored `cw`.

### 4.1 Link 1: persistence [M]

| Sport | n rated | r(cw, ew) | r(cw, total residual) | Notes |
|---|---|---|---|---|
| NBA | 3,517 | 0.112 | 0.037 (team-adjusted); 0.099 vs close (306, 2026-27) | chain implies 0.112 × 0.235 = 0.026 [D] |
| NHL | 4,123 | 0.106 (crew z vs PP/60) | −0.039 (CLA-148 goal index) | |
| NCAAB | 1,226 | 0.200 | 0.069 vs close (1,213) | chain implies 0.200 × 0.2525 = 0.050 [D] |
| NFL | 6,885 | n/a (no penalty counts) | total-minus-close 0.002; margin-vs-spread −0.006; blowout +0.007; overtime −0.026 | season-to-season referee means (408 pairs, ≥10 games each): total −0.04, margin −0.03, blowout +0.09 |
| NCAAF | — | no officials | — | conference split-half of penalties r 0.17 (10 conferences, 255 games) |

NFL referees do not carry any outcome tendency, on any outcome, for one season or across seasons. That extends CLA-148's total-only result to margins, blowouts and overtime.

### 4.2 Link 2: oracle bounds (perfect whistle forecast) [M]

Hit rate by tercile of *realised* whistle (low / mid / high):

| Sport, leg | n | Base | Low | Mid | High | Slope per SD (SE) |
|---|---|---|---|---|---|---|
| NBA NO Over close+15 | 344 | 78.8% | 86.8 | 78.3 | 71.3 | −7.5 (2.2) |
| NBA NO Over close+20 | 344 | 88.4% | 92.1 | 89.6 | 83.5 | −4.3 (1.7) |
| NBA YES Over close−20 | 344 | 89.5% | 85.1 | 89.6 | 93.9 | +4.2 (1.6) |
| NHL NO Over 9.5 | 4,535 | 92.6% | 94.9 | 92.7 | 90.2 | −2.3 (0.4) |
| NHL YES Over 3.5 | 4,535 | 87.0% | 83.9 | 86.8 | 90.2 | +2.5 (0.5) |
| NCAAB NO Over close+20 | 2,195 | 89.0% | 93.7 | 90.9 | 82.4 | −5.8 (0.7) |
| NCAAB YES Over close−20 | 2,195 | 88.9% | 83.7 | 89.6 | 93.4 | +4.7 (0.7) |
| NCAAF NO Over close+21 (penalty count) | 313 | 89.5% | 89.4 | 89.4 | 89.5 | −1.5 (1.7) |
| NCAAF NO Over close+14 (penalty count) | 313 | 79.9% | 79.8 | 84.6 | 75.2 | −3.8 (2.3) |

Reading:
- Basketball whistles matter most, because free throws are cheap, near-certain points and fouls stop the clock.
- NHL is about half that size.
- NCAAF penalties are close to irrelevant to totals: r with total-minus-close is 0.05, and +0.7 points per SD. Flags move yardage both ways and do not create possessions.
- For player props, the oracle is smaller still. CLA-427 found realised whistle wrong-way in 44.6% of misses against 34.3% of hits, but the crew headwind ratio was only 1.14 [R].

### 4.3 Link 3: measured crew effect against the chain [M, D]

| Sport, leg | Implied (r1 × oracle), points/SD | Measured crew slope (SE), n | Verdict |
|---|---|---|---|
| NHL NO Over 9.5 | −0.25 | −0.23 (0.40), 4,123 | **matches chain** |
| NHL NO Over 8.5 | −0.34 | −0.66 (0.59), 4,123 | consistent |
| NHL YES Over 3.5 | +0.26 | +0.69 (0.53), 4,123 | consistent |
| NBA NO Over close+15 (2026-27) | −0.84 | −5.92 (2.33), 306 | 7× chain: see §5.1 |
| NBA NO Over close+20 | −0.48 | −0.04 (1.78), 306 | null |
| NBA YES Over close−20 | +0.47 | +3.95 (1.69), 306 | fails walk-forward (§5.1) |
| NBA 2023–26 proxy NO tail (team-adjusted residual < 88th pct) | ≈ −0.8 | −1.21 (0.57), 3,211; same sign in 3 of 3 seasons | consistent with chain |
| NCAAB NO Over close+20 | −1.17 | −0.86 (0.92), 1,213 | consistent |
| NCAAB YES Over close−20 | +0.94 | +2.58 (0.89), 1,213 | 2.7× chain: see §5.2 |
| NFL six tail families (referee total/blowout index) | ≈ 0 | −0.4 to +0.2 (SE 0.4–0.5), 6,885 | null |

**Rule that falls out:** for any official-based idea in any core sport, the honest prior for a pre-bet leg effect is r1 × oracle. That is ≤ 0.5 points per SD at the 88–93% rungs we actually bet. Cells that beat it by several times on a few hundred games have so far always shrunk back (NHL in CLA-156/246, NBA in CLA-427, MLB in CLA-355/449).

## 5. The two cells that exceed the chain

### 5.1 NBA, crew index vs NO Over close+15 (pre-bet observable) [M]

- 306 rated 2026-27 games (Oct 20–Dec 25). Crew terciles hit NO Over close+15 at a slope of −5.9 points per SD; total minus close moves +1.69 points per SD (SE 0.98).
- Expanding walk-forward by week (5 folds, 186 test games): Brier 0.18734 → 0.18455 (−0.0028), better in 4 of 5 folds.
- Cyclic-shift placebo (steps 1–25): placebo SD 2.1 points; 0 of 25 as large in absolute value.
- By month: Oct −5.9 (4.5), Nov −2.4 (4.1), Dec −9.4 (3.6).
- Against it:
  - The 88% rung (close+20) is flat: −0.04, walk-forward worse in 3 of 5 folds.
  - The YES floors fail walk-forward: close−15 +0.0070, close−20 +0.0084 Brier, driven by an October-only slope.
  - Three earlier seasons on a team-adjusted proxy give −1.2 ± 0.6, in line with the chain and a fifth of the 2026 value.
  - CLA-238 found no gain on 1,832 NBA 90c+ prop legs; CLA-427 found the NBA high-crew cells were game clusters.
- NBA game totals do reach tickets: 338 of 18,202 placed ticket-legs are `KXNBATOTAL` (`CLA-305_scripts/ticket_legs_rung.jsonl`). But close+15 is a 79% rung, below the 85%+ band.
- **Verdict:** registered as forward test F519-NBA. Shadow only, shrunk to −1.2 points per SD for any logged number.

### 5.2 NCAAB, crew index vs YES Over close−20 (not pre-bet observable) [M]

- 1,213 rated games (Nov 12–Dec 24). Slope +2.6 points per SD (z 2.9); crew terciles 86.1 / 89.6 / 91.6%.
- Walk-forward (4 weekly folds, 781 test games): Brier 0.10540 → 0.10486 (−0.0006), better in 3 of 4 folds. Placebo: 0 of 25 as large. Same sign in Nov (+2.0 ± 1.3) and Dec (+2.5 ± 1.2). Without overtime games: +2.9 ± 0.9 (1,153).
- The likely mechanism is coherent: NCAAB crews are not announced before tip, so closes cannot price them (r(cw, total − close) 0.069, t 2.4, versus 0.099 in NBA where crews are public but the sample is a quarter the size).
- It is still unusable now:
  - The index needs the crew, which is visible only once the game starts.
  - NCAAB legs are excluded from live Kalshi tickets.
  - No graded Dabble NCAAB leg exists (CLA-344 [R]).
- Interaction to test before anyone reuses CLA-344: CLA-344's *team-based* expected whistle points the other way on NO Over close+20 (more whistle-prone teams went *under* the tail more often, z 2.4). Team foul style appears priced or over-priced, while crew identity is unpriced. Both must enter one model, or the two leads will cancel each other.
- **Verdict:** forward test F519-NCAAB. Log-only and post-tip. Deployable only if a pregame NCAAB assignment source is found and Blaine lifts the NCAAB exclusion.

### 5.3 Multiple-testing ledger for this brief

Leg-level crew looks: NBA 4, NHL 4, NCAAB 4, NFL 6, so 18. Mechanism looks: 4 NFL persistence, 3 NFL season-to-season, 2 NCAAF oracle, 1 conference split, so 10. Total 28.

Bonferroni at 18 leg looks needs |z| ≥ 2.99. The best cells read z 2.9 (NCAAB, not pre-bet) and z 2.5 (NBA). **Zero promotions.** Both are below the program's forward t ≥ 3.0 promotion bar and must be re-earned on unseen dates.

## 6. Per-sport transfer verdicts and expected effect on each leg class

Points are hit-probability points per 1 SD of the official index, pre-bet. A dash means no rateable mechanism.

| Leg class | NBA | NHL | NCAAB | NFL | NCAAF | MLB |
|---|---|---|---|---|---|---|
| Protected star floors (*PROT YES) | +0.1 to +0.3 (FTA arithmetic; CLA-148 slope +1.2 ± 0.8 not significant) | no NHL Protected series exists (CLA-341) | not pre-bet | 0 | — | K floors +0.15 to +0.3 (CLA-095) |
| Right-tail breakouts | ≤ +0.3 | ≤ +0.2 (PP1 ceilings move ~2 points even with exact PP time, CLA-156) | not pre-bet | 0 | — | ≤ +0.3 |
| Tail-total boosters (NO Over) | −0.5 at 88% rung (chain); 2026 cell −5.9 at 79% rung unconfirmed | −0.25 on Over 9.5 (chain = measured); **no veto** | −1.2 chain, post-tip only | 0 (6 families null) | ~0 (oracle flat at close+21) | −0.2 (CLA-121) |
| Tail floors (YES Over) | +0.5 chain; 2026 cell fails walk-forward | +0.3 | +2.6 measured / +0.9 chain, post-tip only | 0 | — | — |
| Spread / margin tails | not measured here | — | — | 0 (fav/dog −10 vs spread null) | — | — |
| Dabble 16-leg accuracy | tie-break at most; never changes the 16 | CLA-341 Dabble slope +2.0 ± 2.4 | none graded | 0 | — | log-only tag |
| Combo multiplier efficiency | crew does not change same-game joint failure (CLA-341: 30.6/31.2/30.5%) | same | — | — | — | no umpire game cap (CLA-355) |
| Pre-bet / post-mortem audit | log crew z and realised whistle; only 3.6% of misses are whistle-consistent (CLA-427) | same | post-tip tag | drop | drop | MLB06 lint tag |

## 7. Shadow specification

### 7.1 Feature definitions

- `official_z` (NBA, NHL, NCAAB): `(crew_index − μ_season) / σ_season`, where μ and σ come from rated games of the current season **strictly before the slate date**. Score with the latest rating snapshot dated before the slate, never the end state (CLA-238 traps).
  - Crew index = mean over crew members of `Σ residual / (n + K)`, with 0.6 carry-over per season.
  - K = 100 (NHL, CLA-156 grid). For NBA and NCAAB, use the CLA-148 constants; do not re-tune.
- `official_status`:
  - `PUBLISHED_PREGAME`: crew timestamp is before `decision_ts`.
  - `POSTGAME_PROXY`: research backfill only, never logged as pre-bet.
  - `MISSING`
  - `NOT_COVERED`: NCAAB pregame, NCAAF, NFL.
- Buckets: HIGH z ≥ 1.0, LOW z ≤ −1.0, MID otherwise. Name aliasing: apply the NHL alias table (Luxmore, typographic apostrophes) before lookup.
- `implied_shift_pp = clip(r1 × oracle_slope(family) × clip(z, ±2.5), ±1.0 point)`, using the r1 and oracle constants in §4. For player-prop families the shift is 0, because the chain gives under 0.3 points and nothing validated it.

### 7.2 Shadow output schema `cla519.official_whistle.leg.v1`

```json
{"schema":"cla519.official_whistle.leg.v1","decision_ts":"ISO-8601","sport":"NBA|NHL|NCAAB|NFL|NCAAF|MLB",
 "ticker":"str","side":"yes|no","family":"NO_OVER_TAIL|YES_OVER_FLOOR|PLAYER_FLOOR|PLAYER_CEILING|SPREAD_TAIL",
 "game_key":"str","mid":0.0,"official_status":"PUBLISHED_PREGAME|POSTGAME_PROXY|MISSING|NOT_COVERED",
 "official_z":0.0,"official_bucket":"HIGH|MID|LOW|NONE","chain_r1":0.0,"oracle_slope":0.0,
 "implied_shift_pp":0.0,"p_shadow":0.0,"action":"LOG_ONLY","prot_lint":"OK|PROT_REQUIRED",
 "outcome":null,"graded_ts":null}
```

`action` is always `LOG_ONLY`. The row never feeds selection, vetoes, rung choice, stake or Dabble composition.

### 7.3 Prototype

`CLA-519_scripts/cla519_shadow_proto.py` (executed; self-test passes). It contains the chain constants, the ±1.0-point cap, the core-six guard and the PROT lint. Example: an NBA NO Over leg at a 0.90 mid with a HIGH crew (z 1.8) logs −0.87 points, `p_shadow` 0.8913, `LOG_ONLY`.

Pseudocode for the post-mortem tag (realised whistle, never pre-bet):

```
for leg in graded_legs:
    g = game_row(leg.game_key)                      # realised whistle residual ew, crew z
    wrong_way = sign(ew) == harmful_sign(leg.family, leg.side)
    leg.tag = "WHISTLE_CONSISTENT_MISS" if (not leg.hit and wrong_way and crew_z*harmful_sign>0) else None
report share of misses tagged; CLA-427 baseline 3.6%
```

## 8. Test plan and forward tests (registered, all log-only)

| ID | Sport | Hypothesis | Window | Pass rule | Retire rule |
|---|---|---|---|---|---|
| F519-NBA | NBA | Crew z slope on NO Over close+15 and close+20 vs the **Kalshi mid** (not the close) is negative | first 400 rated games with a pregame crew and a quoted `KXNBATOTAL` leg, dates after 2026-12-26 (holdout stays sealed for research until opened under the program's rules) | forward t ≤ −3.0 on the pre-registered close+20 family **and** walk-forward Brier gain vs mid > 0 in ≥ 4 of 5 folds | |t| < 1 at 400 games |
| F519-NCAAB | NCAAB | Crew z slope on YES Over close−20 is positive, jointly with the CLA-344 team-whistle term | rest of 2026-27 season, post-tip tag | t ≥ 3.0 joint model; plus a verified **pregame** assignment source | no pregame source by 2027-03-01, or |t| < 1 |
| F519-NHL | NHL | none: chain = measured; keep CLA-341 bound | — | — | retired now |
| F519-NFL | NFL | none: 27 seasons null on every outcome | — | — | retired now |
| F519-NCAAF | NCAAF | none: no officials, and the oracle is flat | — | — | retired now |
| MLB | MLB | CLA-095 §9 chain gates in 2027 (prior → called strikes → K/BB → runs) | 2027 season | per CLA-095 | forward t < 1 on 2027-11-15 (CLA-355) |

Method requirements for every forward look:
- Information strictly before `decision_ts`.
- Chronological expanding folds.
- Report hit rate, calibration by decile, Brier against the mid, n legs and n games.
- Cluster SEs by game.
- Cyclic-shift placebo with step 1 (step sizes that divide the game count return to the identity, a CLA-148 trap).
- Every look goes in the multiple-testing ledger, with one untouched holdout.

## 9. Promotion criteria (unchanged program gates, applied here)

Promotion requires all of the following:
1. Forward t ≥ 3.0 on unseen dates against the **Kalshi mid** (the mid is the leg probability; CLA-274).
2. Brier gain in at least 4 of 5 forward folds.
3. Effect size within 2× of the chain bound, or a named second mechanism that is measured separately.
4. A pre-bet assignment timestamp before the decision on ≥ 95% of tagged legs.
5. Blaine's explicit sign-off.

Even after promotion, the term may only shift a probability by at most ±1.0 point. It may never veto a leg, remove *PROT or Protected Picks, change Dabble's 16 legs, or substitute a tighter rung.

## 10. What was not verified

- The NFL weekly-assignment publication time, and whether any repo fetcher stores it [U]. This does not matter while referee identity is null.
- NBA closing totals before 2026-27 were not available in readable extracts, so the three-season check uses a team-adjusted residual tail, not a close-relative tail [M, caveat].
- The NCAAF conference proxy assumes crews are conference-assigned in conference games [U]. The team-level split-half in `results.json` uses only 5 teams and should be ignored.
- The NBA 2026 cell was scored against the DraftKings close in `nba_feat.jsonl`, not Kalshi quotes [M, caveat].

## 11. Files

`research/claude_architect/reports/CLA-519_scripts/`:
- `cla519_analysis.py`: chain, oracle bounds, NFL walk-forward, NCAAF. Output in `results.json`.
- `cla519_checks.py`: walk-forward, placebo, monthly and three-season checks. Output in `checks.json`.
- `cla519_shadow_proto.py`: tagger and self-test.
- `peek.py`, `peek2.py`: schema checks.
- `run_stdout.txt`, `checks_stdout.txt`.

All scripts read only earlier extracts, `data/raw/nfl_games.csv` and `data/raw/cfb/summary/*.json`, and drop dates ≥ 2026-12-27.
