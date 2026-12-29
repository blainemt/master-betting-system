# CLA-647: Live and Sharp-Market Integration, "Not done"

Research only. I placed no bets and sent no RFQs. I opened no SQLite database, parquet file or `-wal`/`-shm` file, edited no production code, restarted no daemon and made no git commit or push. Every input row was filtered to dates before 2026-12-27, so the holdout stays sealed.

The run was on December 28, 2026, from 06:16 to 06:50 PT, as Claude Architect worker 3. `python3` needed approval and did not get it, so every number below comes from the inline `jq` passes recorded in `research/claude_architect/reports/CLA-647_scripts/README.md`. The prototype `cla647_steam_tail_gate.py` was **not executed**.

## Executive summary

1. **The topic is a status heading, not a hypothesis.** "Not done" is the last section of `research/discovery/2026-12-26_discovery.md:40-41`. It lists the sources the scout did not reach: Kaggle winners, r/sportsbook, r/NBAanalytics and other subreddits.
   - This is the heading-as-topic defect `auto_replenish.py` creates. Siblings already covered it: CLA-183 (walk-forward), CLA-273, CLA-371, CLA-462 and CLA-554 (cross-sport).
   - The sources are on disk anyway: `reddit_alpha/posts.jsonl` and the Kaggle summary in `2026-12-17_discovery.md:29-31`.
   - CLA-554 established the one mechanism from these sources that survives: the Kaggle 19th-place **empirical tail map**. It beats the production fixed-SD Normal on MLB and NHL totals.
   - This brief asks how that mechanism, and the r/sportsbook and r/NBAanalytics ideas, interact with **sharp steam, injury news and live state**. I tested exactly that.
2. **Steam does not change the shape of the tail beyond what the close and the total's level already carry (T1 and T1b, five sports, 12,305 test games).**
   - Conditioning the empirical map on the steam direction never beats the unconditional map. The cells range from MLB ΔBrier z −1.0 to +1.7, and the conditional arm is worse in every small-sample sport (NBA +0.0081, z 2.45; NCAAF +0.0099, z 4.14).
   - A one-parameter steam-dispersion rescale is also null (MLB z −0.46 and +1.08; NCAAB +0.63 and +2.10, worse).
   - Steam passes through to the mean, as found before: the correlation of steam with the residual from the close is 0.018 in MLB (z 1.8) and 0.006 in NCAAB.
3. **The steam effect on the raw NO Over tail is real in sign but is a level effect.**
   - In MLB, NO Over tail legs after up-steam hit 0.72 pp below the empirical map (SE 0.52), against +0.84 pp after down-steam (SE 0.42). The contrast is 1.6 pp, z 2.3, with the same sign in both chronological halves (−1.9 and −1.3 pp).
   - NCAAB (−1.5 vs −0.2) and NBA (−3.6 vs +2.7) show the same sign, as does the NHL S619-1 lead.
   - A **level-scaled empirical map**, using residuals divided by sqrt(close total / mean close total), absorbs it: the up-steam MLB gap falls to −0.06 and −0.28 pp. The level-scaled map also beats the plain empirical map on MLB floors (ΔBrier −0.00013, z −5.8).
   - Practical rule: **no steam term in tail probabilities. Use the closing line and the level-scaled empirical map, and use steam only as a quote-freshness gate.**
4. **The Normal versus the truth in up-steam MLB games.** The production Normal claims 0.952 on NO Over tails where up-steam games hit 0.923, so the Normal overstates by 2.9 pp (z −5.6). On booster legs that is the difference between a 95c leg and a 92c leg. The flag is shadow lead **S647-1**, built on CLA-554's tail map. MLB is out of season, so it can only be paper-tested from spring.
5. **Live halftime (T2, 1,114 NCAAB and 173 NBA games, 14,419 events).**
   - The projection matters far more than the shape. A naive "second half = close/2" Normal is badly miscalibrated in NCAAB:
     - YES Over: claims 0.872 against a 0.957 hit rate (ΔBrier +0.0085, z 11.3).
     - NO Over: claims 0.968 against 0.943, which is the CLA-627 "halftime NO Over overconfident" result.
   - A walk-forward projection fixes most of it: remaining points = 9.47 + 0.425·close + 0.091·first-half points, σ 12.6. NO Over is then within 0.6 pp.
   - The empirical shape on top fixes the leftover YES Over underconfidence (+1.4 pp, z 3.25, falls to −0.04 pp). Its Brier gain is not significant (z −1.26; 0.65/0.35 blend z −1.82).
   - NBA: everything is null on 27 dates.
   - Pregame steam versus the second-half residual is r 0.138 (z 1.8) in NBA and 0.017 in NCAAB. That is noise at this sample size.
6. **Injury news and the r/NBAanalytics "X without Y" threads.** The dominant high-scoring recent r/NBAanalytics posts are teammate-out role-change studies (Daniels without Johnson, Hield without Powell, James without Brown). That mechanism is already measured:
   - CLA-609: vacated self-creation goes to creators, and the mid under-applies it (WF t 1.5).
   - CLA-602: big-out teammates' NO rebound ceilings are under-priced (WF t 1.0).
   - CLA-114: Kalshi lags ESPN by 10–20 minutes.

   I add no new probability term. The integration is a **news re-quote gate**: no placement within 20 minutes of a relevant injury timestamp unless the quote postdates it.
7. **Promotions: 0.** Deliverables:
   - The shadow gate spec and prototype (`cla647.steamtail.v1`, section 5).
   - Two shadow leads, S647-1 (level-scaled MLB/NHL tail flag) and S647-2 (NCAAB halftime projection for live re-price vetoes).
   - The multiple-testing ledger entry (72 looks, section 6).

   Nothing here may touch live tickets until Blaine signs off. The live hold of December 27 stays in force.

---

## 1. What "Not done" points to, and what it means for live/sharp integration

| Not-done item | On-disk material | Live/sharp angle tested here |
|---|---|---|
| Kaggle winners | `2026-12-17_discovery.md:29-31`. CLA-183 rejected clip/sharpen/blend. CLA-554 found the 19th-place empirical margin/total map beats the Normal in MLB (z −2.4/−14.9) and NHL, but not in single-season NBA/NCAAB/NCAAF. | Does the empirical map's edge depend on steam (T1)? Does the map work on **live halftime** state (T2)? |
| r/sportsbook | 268 threads. The top-scored are "Why Sportsbooks Didn't Move the Rams/49ers Line and Why Fading the Public Doesn't Work" and "Let's Talk About Teasers – Week 16 (2026)". | Line-move content: is steam information about the tail, or only about the mean (T1)? The teaser key-number content is S554-1 (NFL). The NFL open/close/final join is too thin on disk (section 6). |
| r/NBAanalytics | 771 threads. The recent high scorers are "X without Y" role-change posts, daily prop threads, and a projection-movers post. | Injury news inheritance: already measured (CLA-602/607/608/609). It integrates as a news re-quote gate (section 5). |
| Other subreddits | `catalog.md:100-136` | Closed by CLA-200/201/202 (null against the mid). Not re-run. |

The scout could not reach these sources live. Research workers are deliberately kept off the web (`run_claude_architect.py` disallows WebFetch and WebSearch), so I did not route around that. Kaggle write-ups beyond the 2026-12-17 summary remain **unverified**.

## 2. Data and design

**Games (T1).** The source is `CLA-113_scripts/games_*.jsonl`, with open total `to`, close total `tc` and final `ft`:

| Sport | Test games | Dates | Span | Close source |
|---|---|---|---|---|
| MLB | 10,112 | 804 | 2021-05-01 → 2025-08-16 | consensus expected total (a median, CLA-191) |
| NCAAB | 1,766 | 42 | 2026-11-12 → 2026-12-23 | DraftKings |
| NBA | 222 | 34 | 2026-11-05 → 2026-12-25 | DraftKings |
| NCAAF | 165 | 19 | 2026-11-19 → 2026-12-26 | DraftKings |
| NHL | 40 | 6 | 2026-12-10 → 2026-12-21 | ESPN implied total |

**Definitions (all computed from training folds only):**
- Residual `r = ft − tc`. Steam `s = tc − to`, in points, runs or goals.
- Fold: calendar month for MLB, ISO week otherwise. Train on all strictly earlier folds. Burn-in is 200 games (MLB, NCAAB) or 80 (others).
- `σ = sqrt(mean r²)` on the training data. This is the production shape: `prewarm_pool.py` prices alt totals with a fixed-SD Normal.
- Steam bucket `b`: `u` if `s > 0.75·RMS(s)`, `d` if `s < −0.75·RMS(s)`, `f` otherwise. RMS(s) is about 0.40 runs (MLB), 2.8 pts (NCAAB), 3.0 (NBA), 3.6 (NCAAF) and 0.20 goals (NHL).
- Events for k ∈ {1.25, 1.5, 1.75, 2, 2.5}:
  - "up" = `r < kσ`, a NO Over leg at close + kσ (the tail-total booster).
  - "dn" = `r > −kσ`, a YES Over floor at close − kσ.
  - The Normal claims 0.894–0.994, mean 0.952.
- Arms:
  - **N**: Normal(0, σ).
  - **E**: empirical CDF of training residuals, with +0.5/+1 smoothing.
  - **EC**: E within the steam bucket.
  - **NB**: Normal with the bucket's mean and SD.
  - **ES**: E at `t/ρ_b`, where `ρ_b` = the bucket's mean |r| ÷ the overall mean |r|.
  - **EL**: E on `r/sqrt(tc/mean_tc)` evaluated at `t/sqrt(tc_g/mean_tc)`.
- Scoring: ΔBrier = arm − reference, with a date-clustered SE. Hit gaps use the same SE.

**Halftime (T2).** The source is `CLA-627_scripts/ht627.jsonl` (first-half points `s1` from ESPN play-by-play, joined to the DraftKings close).
- Target: `rem = ft − s1`, including OT, because Kalshi settles on the full game.
- Projection fitted by OLS on the training weeks: `rem ~ 1 + tc + s1`.
- Arms: **N** = fitted projection plus Normal(σ_e); **N0** = `tc/2` plus Normal; **E** = fitted projection plus empirical residual CDF; **B** = 0.65 E + 0.35 N.
- Strikes are `floor(tc) + 0.5 + j` for j = −30…45 in steps of 3, on both sides. An event is kept when N is between 0.85 and 0.995.

## 3. Results

### 3.1 T1: steam-conditioned tail map

Selected cells (full table: `CLA-647_scripts/res_t1_cells.jsonl`). In the table, "hit" is the realised rate. N, E and EC are mean claimed probabilities. ΔBrier is shown as the mean with its z.

| Sport | Side | Bucket | Events | Games | Hit | N | E | EC | ΔBrier E−N | ΔBrier EC−E |
|---|---|---|---|---|---|---|---|---|---|---|
| MLB | up (NO Over) | d | 11,815 | 2,363 | 0.939 | 0.952 | 0.930 | 0.938 | −0.00008 (−0.4) | −0.00002 (−0.2) |
| MLB | up | f | 29,345 | 5,869 | 0.932 | 0.952 | 0.930 | 0.928 | −0.00035 (−2.9) | +0.00002 (+0.8) |
| MLB | up | u | 9,400 | 1,880 | **0.923** | 0.952 | 0.930 | 0.926 | −0.00082 (−3.5) | +0.00023 (+1.7) |
| MLB | dn (YES floor) | d | 11,815 | 2,363 | 0.986 | 0.952 | 0.982 | 0.985 | −0.00149 (−11.8) | −0.00002 (−1.0) |
| MLB | dn | f | 29,345 | 5,869 | 0.982 | 0.952 | 0.983 | 0.982 | −0.00111 (−12.2) | 0.00000 (+0.9) |
| MLB | dn | u | 9,400 | 1,880 | 0.981 | 0.952 | 0.983 | 0.978 | −0.00106 (−6.3) | +0.00005 (+1.4) |
| NCAAB | up | d | 1,705 | 341 | 0.950 | 0.952 | 0.952 | 0.928 | +0.00006 (+0.7) | +0.00086 (+1.5) |
| NCAAB | up | f | 5,760 | 1,152 | 0.954 | 0.952 | 0.952 | 0.965 | +0.00002 (+0.5) | +0.00013 (+0.9) |
| NCAAB | up | u | 1,365 | 273 | 0.937 | 0.952 | 0.952 | 0.930 | +0.00011 (+0.9) | −0.00011 (−0.2) |
| NBA | up | u | 195 | 39 | 0.918 | 0.952 | 0.954 | 0.940 | +0.00010 (+0.4) | +0.00209 (+1.2) |
| NBA | dn | u | 195 | 39 | 0.959 | 0.952 | 0.950 | 0.875 | −0.00010 (−0.2) | +0.00809 (+2.5) |
| NCAAF | up | u | 100 | 20 | 0.970 | 0.952 | 0.939 | 0.883 | +0.00064 (+0.9) | +0.00992 (+4.1) |

Reading:
- In MLB the empirical map beats the Normal in **every** steam bucket. On floors the empirical map is up to 3.4 pp more realistic: the Normal claims 0.952 and the floors hit 0.981–0.986. This replicates CLA-554 on a sample that has open lines.
- The steam-conditional CDF adds nothing in MLB and overfits elsewhere.
- NBA, NCAAB, NCAAF and NHL single-season samples: E is no better than N (CLA-554 found the same).

### 3.2 T1b: is the up-steam shortfall a steam effect or a level effect?

| Sport | ΔBrier ES−E up | ΔBrier ES−E dn | ΔBrier EL−E up | ΔBrier EL−E dn | ρ_d / ρ_f / ρ_u |
|---|---|---|---|---|---|
| MLB | −0.00001 (−0.5) | +0.00001 (+1.1) | −0.00006 (−1.4) | **−0.00013 (−5.8)** | 0.96 / 1.01 / 1.03 |
| NCAAB | +0.00003 (+0.6) | +0.00008 (+2.1) | +0.00005 (+1.0) | −0.00001 (−0.1) | 1.01 / 0.99 / 1.05 |
| NBA | 0.00000 (0.0) | +0.00024 (+0.8) | +0.00002 (+0.3) | −0.00008 (−1.0) | 1.05 / 0.95 / 1.16 |
| NCAAF | +0.00057 (+1.4) | −0.00034 (−2.5) | +0.00001 (0.0) | +0.00022 (+1.9) | 0.78 / 1.05 / 1.07 |
| NHL | +0.00311 (+1.5) | +0.00151 (+2.1) | +0.00072 (+2.7) | +0.00024 (+0.5) | 0.56 / 1.06 / 1.14 |

Next, the MLB NO Over tail hit minus each arm, split into chronological halves at 2023-06-15:

| Half | Up-steam: hit − E | Down-steam: hit − E | Up-steam: hit − N | Up-steam: hit − EL |
|---|---|---|---|---|
| Early (4,685 up events) | −0.62 pp (0.69) | +1.29 pp (0.59) | −2.90 pp (0.69) | −0.06 pp (0.70) |
| Late (4,715 up events) | −0.82 pp (0.76) | +0.48 pp (0.59) | −2.91 pp (0.76) | −0.28 pp (0.76) |

Interpretation:
- Up-steam games have slightly wider residuals (ρ_u > 1 in all five sports). That is mainly because up-steam leaves a higher close total, and scoring variance rises with the level: Poisson-like in MLB and NHL, possession-driven in basketball.
- Once residuals are scaled by sqrt(level), the up-steam gap disappears. The bucket-specific rescale (ES) does no better than EL and costs a parameter per bucket. So steam carries no tail information beyond the close it produced.
- This agrees with CLA-113 (one-for-one pass-through), CLA-594 (early moves pass through), CLA-635 (Kalshi steam absorbed by the current mid) and CLA-619 (S619-1 is plausibly the same level effect in NHL). It also agrees with two siblings that landed this morning: CLA-643 (the Kalshi tail-total mid absorbs the DraftKings move) and CLA-645 (screened 90c legs that steam moves against are calibrated to the current mid, not the screen ask). So the gate's job is to make sure the quote *is* current, not to model steam.

### 3.3 T2: live halftime state, projection versus shape

Full table: `res_t2_cells.jsonl`. Gap = hit − claimed, in pp, with z. ΔBrier against N is the mean with its z.

| Sport | Side | Events | Games | Hit | N | N0 (tc/2) | E | Gap N | Gap E | ΔBrier E−N | ΔBrier B−N | ΔBrier N0−N |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| NCAAB | NO Over | 6,959 | 1,108 | 0.943 | 0.949 | **0.968** | 0.940 | −0.6 (−1.0) | +0.3 (+0.5) | 0.00000 (0.0) | −0.00004 (−0.7) | +0.00048 (+1.6) |
| NCAAB | YES Over | 5,376 | 1,042 | 0.957 | 0.943 | **0.872** | 0.958 | +1.4 (+3.3) | −0.0 (−0.1) | −0.00021 (−1.3) | −0.00020 (−1.8) | **+0.00854 (+11.3)** |
| NBA | NO Over | 1,201 | 173 | 0.950 | 0.949 | 0.952 | 0.932 | +0.1 (+0.1) | +1.8 (+1.4) | +0.00025 (+0.4) | +0.00007 (+0.2) | −0.00098 (−1.7) |
| NBA | YES Over | 883 | 166 | 0.959 | 0.940 | 0.938 | 0.951 | +1.9 (+1.6) | +0.8 (+0.7) | −0.00017 (−0.5) | −0.00015 (−0.7) | −0.00064 (−1.4) |

NCAAB by band, NO Over: in the 95–99.5 band N claims 0.979 against a 0.969 hit rate (−0.96 pp, z −2.0), while E claims 0.963 (+0.6 pp). YES Over: N is underconfident in every band (+1.4 to +2.0 pp), and E is within 0.1 pp in every band.

The last fold's fitted coefficients:
- NCAAB: rem = 9.47 + 0.425·tc + 0.091·s1, σ 12.6. With `tc` 145 and a first half on pace (s1 = 67), that projects 77.2 second-half points against `tc/2` = 72.5. The second half really is about 5 points bigger in NCAAB (late fouling and free throws). This is the CLA-628 "+5 NCAAB H2 intercept" result, reproduced walk-forward.
- NBA: rem = 11.06 + 0.476·tc − 0.043·s1, σ 13.4. Fitting three parameters on 60–170 games slightly overfits, so `tc/2` is as good there (N0 vs N z −1.7 / −1.4, in N0's favour).
- The weight on first-half points is close to zero in both sports, so a hot or cold first half carries almost no information about the second half beyond the close. This agrees with CLA-626/627 (no pace persistence).

Steam at halftime: corr(pregame steam, H2 residual) is r = 0.138 (z 1.8, n 173) in NBA and 0.017 (z 0.56, n 1,114) in NCAAB. No term.

## 4. What this means for each leg type

| Leg type | Integration rule (shadow) | Evidence |
|---|---|---|
| **Protected star floors (`*PROT` YES player props)** | No steam or news probability term. Gates only: (a) the quote must postdate the last relevant injury timestamp by 20 min or more (CLA-114); (b) the book must not be one-sided (bid < 0.30 ⇒ anchor is the ask; CLA-637); (c) re-quote if the last quote is more than 90 min old (CLA-629/637); (d) never place after start (CLA-641: −4.1 pp vs ask). Keep `*PROT` YES at 96c+ (CLA-276/296). | CLA-602/607/608/609 steam and news pass through on YES floors; this brief adds no exception. |
| **Right-tail breakouts / NO ceilings** | Same gates. For the teammate-out context (the r/NBAanalytics "X without Y" theme), use the CLA-609 VSC flag and the CLA-602 big-out flag as shadow-only boosters. Do not boost on news alone. | CLA-602 (WF t 1.0), CLA-609 (WF t 1.5): below 3.0. |
| **Independent extreme tail-total boosters (NO Over / YES floor)** | (1) Price with the **level-scaled empirical map** on the closing line (MLB, NHL); keep the Normal or mid elsewhere. (2) Shadow-veto a booster if the Normal minus the level-scaled empirical probability is 2 pp or more (S647-1). (3) No steam bucket or steam term. (4) Steam is a freshness gate: if the Odds API line moved after the Kalshi quote time, re-quote. If steam of 4c or more against the leg has not been absorbed into the Kalshi mid, block (CLA-640, −8% EV). | T1/T1b; CLA-554; CLA-640. |
| **Extreme spread boosters** | Same freshness and unabsorbed-steam gates. NFL key-number lead S554-1 is unchanged; steam × key-number is untestable on disk (section 6). | — |
| **Live/halftime re-price vetoes** | Never place in play. When reviewing a live ticket (for audit, or for Blaine's manual cash-out decisions; auto cash-out stays OFF), price NCAAB second-half totals with the fitted projection (S647-2), never `tc/2`. In NBA, `tc/2` + Normal is fine. | T2; CLA-627/628/641. |
| **Dabble 16-leg accuracy** | Any totals leg on a Dabble slip uses the same pre-tip freshness gates. In NCAAB, the second-half asymmetry means a Dabble "2H over" style leg priced as half the game total is wrong by about 5 points. Slips stay exactly 16 legs. If a gate removes a leg, replace it with the next-best independent leg in a different game rather than shortening the slip. | T2. |
| **Combo multiplier efficiency** | Gates remove legs whose quote is stale relative to steam or news. Those are the legs where the realised hit falls below the ask (CLA-637/640), so removing them raises joint-hit accuracy at the cost of a few multiplier points. Replacement order: switch to a different game or player first. If a safer ceiling rung is at its exposure cap, switch player rather than drop to a tighter rung. | Standing rule; CLA-306. |
| **Pre-bet and post-mortem audit** | Log a `cla647.steamtail.v1` row per leg at the pre-bet snapshot (immutable). The post-mortem joins realised outcomes and attributes misses to `normal_overstates`, `quote_predates_steam`, `news_requote_window`, `stale_or_one_sided_book` or `in_play_state`. | Section 5. |

## 5. Implementable spec

### 5.1 Feature definitions

All of these are computed at the decision timestamp `T_dec` (pre-bet snapshot time), using only data stamped before `T_dec`.

| Feature | Definition | Source |
|---|---|---|
| `close_line` | Latest sharp-book (Pinnacle-first, else consensus) full-game total or spread at `T_dec` | Odds API 5M feed snapshot |
| `open_line` | First observed line for the event | same |
| `steam` | `close_line − open_line` (logged only; **not** a probability input) | — |
| `steam_ts` | Time of the last line change of 0.5 pt or more (basketball/football), 0.5 run (MLB) or a 0.25-goal implied move (NHL) | same |
| `book_update_ts` | Book's own `last_update` field, **not** the cache file mtime (CLA-635 sharp-age defect) | same |
| `quote_ts` | Kalshi orderbook fetch time for the leg | `kq` GET |
| `last_injury_ts` | Latest ESPN or Odds API injury-status change for any player on either roster with ≥ 15% minutes / usage (or a goalie, pitcher or QB) | ESPN injuries / guardian archive |
| `res_train`, `tc_train` | Residuals `ft − tc` and closes for the sport, strictly before the slate date; at least 200 games (MLB, NCAAB) or 80 | game tables |
| `σ` | `sqrt(mean(res_train²))` | — |
| `p_normal` | NO Over at strike K: `Φ((K − close)/σ)`; YES Over: `1 − Φ(...)` | — |
| `p_emp_level` | `(count(res/√(tc/m̄) < (K − close)/√(close/m̄)) + 0.5)/(n + 1)` (NO Over); mirrored for YES | T1b EL |
| `p_half` (NCAAB, live audit only) | `Φ((K − s1 − (9.47 + 0.425·close + 0.091·s1))/12.63)` for NO Over; refit weekly | T2 |

### 5.2 Gates and thresholds (fixed now, before any forward test)

```
for leg in candidate_pool:
    row = shadow_row(leg)
    if leg.kind == "total" and sport in {mlb, nhl} and n_train >= MIN:
        if p_normal - p_emp_level >= 0.02:   row.flag_normal_overstates = True   # S647-1
    if steam_ts and quote_ts < steam_ts:     row.gate_quote_stale_vs_steam = True # requote
    if steam_against_leg_c >= 4 and (mid_at_steam_start - mid_now)*100 < 4:
                                              row.gate_unabsorbed_steam = True    # block (CLA-640)
    if news.affects_leg and quote_ts < last_injury_ts + 20 min:
                                              row.gate_news_requote = True        # requote (CLA-114)
    if now - quote_ts > 90 min or bid < 0.30: row.gate_book_age = True            # requote (CLA-629/637)
    if game_state in {in, half}:              row.gate_inplay = True              # veto (CLA-641)
    decision = VETO_SHADOW if (unabsorbed or inplay or flag_normal_overstates)
               else REQUOTE if (stale_vs_steam or news or book_age)
               else PASS
    write row (append-only, cla647.steamtail.v1)
```

The prototype is `CLA-647_scripts/cla647_steam_tail_gate.py` (not executed; it writes shadow rows only).

### 5.3 Shadow-output schema `cla647.steamtail.v1`

| Field | Type | Notes |
|---|---|---|
| `schema` | str | `"cla647.steamtail.v1"` |
| `ticker`, `sport`, `side`, `strike` | str/str/str/float | Core 6 sports only |
| `ask`, `mid` | float | At `quote_ts` |
| `p_normal`, `p_emp`, `p_emp_level` | float or null | Tail totals only |
| `steam`, `steam_bucket` | float, `u`/`f`/`d` | Logged for audit; not used in p |
| `flag_normal_overstates` | bool | S647-1 |
| `gate_quote_stale_vs_steam`, `gate_unabsorbed_steam`, `gate_news_requote`, `gate_book_age`, `gate_inplay` | bool | |
| `halftime_p` | float or null | NCAAB live audit only (S647-2) |
| `decision_shadow` | `PASS`/`REQUOTE`/`VETO_SHADOW` | Never enforced while shadow |
| `reasons` | list[str] | |
| `t_dec`, `quote_ts`, `steam_ts`, `book_update_ts`, `last_injury_ts` | ISO UTC | Every timestamp is needed for the leak audit |
| `outcome` (post-mortem join) | 0/1/null | Filled after settlement, never before |

### 5.4 Promotion criteria (all required; Blaine's yes is still needed after these)

1. **S647-1 (level-scaled empirical flag, MLB/NHL tail totals):**
   - 300 or more forward flagged **real Kalshi NO Over / YES-floor quotes** (with the ask and the mid at quote time) on dates after the sealed holdout.
   - Flagged legs must hit at least 2 pp below their mid, with a date-clustered t of at least 3.0, and the effect must hold after Holm across the 72-look ledger family.
   - The level-scaled empirical probability must have a lower Brier than the mid on those legs.
   - Until MLB resumes, the NHL alone qualifies (CLA-554 used a proxy residual for NHL; it needs the real close).
2. **S647-2 (NCAAB halftime projection):** an audit-only tool, so it is promoted to the post-mortem pipeline once 2 more forward weeks keep YES Over calibration within 1 pp. It never authorises in-play placement.
3. **Gates:**
   - The re-quote and block gates already rest on measured effects (CLA-114/629/637/640/641).
   - Promotion as *enforced* gates needs a 4-week forward shadow in which gated legs hit at least 3 pp below ungated legs at matched ask (t ≥ 3.0).
   - Fewer than 10% of otherwise-eligible tickets may be lost.
4. The paper single-contract test comes first. One untouched holdout is kept. Every version is logged in the multiple-testing ledger.

## 6. Multiple testing, limits and what is still not done

- **Looks counted: 72.**
  - T1: 5 sports × 2 sides × 3 arm contrasts = 30.
  - T1b: 5 × 2 × 2 = 20.
  - Bucket contrasts: 5 × 2 = 10.
  - T2: 2 × 2 × 3 = 12.
  - Bonferroni at 72 looks needs |z| ≥ 3.2.
- **Survivors:**
  - MLB E vs N (z −3.9 and −17.3), a replication of CLA-554.
  - MLB EL vs E on floors (z −5.8).
  - NCAAB halftime N0 vs N on YES Over (z 11.3, the naive baseline is worse).
  - NCAAB halftime YES Over Normal underconfidence (z 3.25; does not survive Bonferroni).
  - **No steam-specific effect survives.** The 1.6 pp up/down MLB contrast is z 2.3.
- **These are not Kalshi legs.** T1 and T2 score line-relative events on sportsbook closes, not real Kalshi asks. The mid is the leg probability (CLA-274/586), and CLA-554 showed the Kalshi ask is not beaten by isotonic recalibration. Whether Kalshi tail-total rungs already price the level-scaled shape is untested. That is why S647-1 requires real Kalshi quotes.
- **Discrete outcomes:** MLB and NHL finals are integers, and the arms use continuous distance thresholds. The empirical arms absorb this; the Normal does not. Part of the "E beats N" result is therefore the integer lattice. That is fine for pricing, but it means the Normal's failure is partly a discretisation artefact.
- **NFL:** only 35 games in `CLA-113_scripts/games_nfl.jsonl` have an open total. The 823-event Odds API path file `CLA-594_scripts/nfl_lines_v2.jsonl` has open/close spreads and totals but no finals or ESPN ids, and I did not build the join in this run. NFL steam × tail, and steam × key number (S554-1), stay **not done**.
- **NHL:** 40 test games, so it is underpowered. The S619-1 NHL steam-up 9+ tail lead is consistent with the level effect but untested with EL.
- **NCAAF:** 165 games; noise.
- **Live in-game (not halftime):** this run tested halftime only. Live NBA total rungs (CLA-612/627 `live627_tot.jsonl`) show that the live Kalshi ladder already re-prices state (CLA-617/638), and placements after start lose (CLA-641). No live placement is proposed.
- **Odds API 5M feed staleness:** the gate requires the book's own update time. The pool's `sharp_age_min` is the cache mtime (CLA-635 defect), so that field must be fixed upstream before the freshness gate can run on real data. The fix is a production change and needs Blaine's sign-off.
- **Holdout:** no row on or after 2026-12-27 was read.

## 7. Files

- `CLA-647_scripts/README.md`: every jq body used and the input provenance.
- `t1_events.jsonl`, `res_t1_cells.jsonl`: T1.
- `t1b_events.jsonl`, `res_t1b_arms.jsonl`: T1b.
- `t2_halftime_events.jsonl`, `res_t2_cells.jsonl`: T2.
- `cla647_steam_tail_gate.py`: shadow gate prototype (not executed).

## 8. Verdicts

| Item | Verdict |
|---|---|
| Steam-conditioned tail probability (any sport) | **KILL**: the close plus level absorbs it |
| Level-scaled empirical tail map (MLB, NHL totals) | **SHADOW (S647-1)**: needs real Kalshi quotes, t ≥ 3.0 |
| Naive `tc/2` halftime pricing in NCAAB | **REJECT** in any live audit tool |
| Fitted NCAAB halftime projection | **SHADOW (S647-2)**: audit only |
| News, steam, quote-age and in-play gates | **SHADOW**: enforce only after a 4-week forward test and Blaine's yes |
| r/NBAanalytics teammate-out theme | Already covered (CLA-602/609); no new term |
| r/sportsbook fade-the-public and steam content | Null: steam passes through to the mean (r 0.006–0.018) |
| Promotions to live | **0** |
