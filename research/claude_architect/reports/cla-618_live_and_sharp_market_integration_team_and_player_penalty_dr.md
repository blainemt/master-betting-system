# CLA-618: Live and sharp-market integration of team and player penalty-drawing rate

**Worker:** Claude Architect, Worker 2 · **Date:** 2026-12-28 PT · **Catalog row:** NHL-06 (`research/discovery/niche_micro_stats_catalog.md:76`)
**Status:** research and shadow spec only. Nothing here changes live code, tickets or Dabble slips. The Dec 27 hard override (research only) applies.
**Engine:** inline `jq`. `python3` needed approval in this runner and was not run, so `CLA-618_scripts/cla618_penalty_live_gate.py` has **not been executed**. No SQLite, parquet, `-wal` or `-shm` file was opened. Every input row is dated 2026-12-26 or earlier, and the Dec 27+ holdout was not opened.
**Scope:** core 6 only. NHL is tested directly. NBA, NFL, NCAAB, NCAAF and MLB rest on the earlier cross-sport briefs (§3.7).

---

## 0. Answer first

1. **Penalty-drawing rate should not gate, boost or reprice any leg, before placement or in game.** It adds nothing once DraftKings steam, injury news and the Kalshi mid are known.
   - **Pregame (T1).** The as-of expected power-play chance index does forecast realised chances weakly (+0.48 chances per unit, t 2.0, 317 games). But the sharp market ignores it, and is right to:
     - it does not move the DraftKings total from open to close (−0.03 goals per unit, t −1.0);
     - it does not predict final total minus close (+0.05 goals, t 0.19);
     - the moneyline shows the same: move t −0.2, residual t 1.1.
   - **Kalshi drift (T4).** NHL points mids drift slightly toward the index during the day: +0.42c per unit, t 2.9, 1,620 legs, 94 games. That is about 0.2c per SD. After the last pregame quote nothing is left (t 0.6). The walk-forward offset gains 0.0004 Brier on 168 test legs, and the *first* quote beats both.
   - **Lineup and injury news (T2).** A dressed lineup missing its drawers costs at most about 0.25 power-play chances (t 1.2, not monotone). That is ≤ 0.06 goals, which is ≤ 0.5 pp on an NHL NO Over 9.5 and ≤ 0.6 pp on a NO points ceiling.
2. **Live, the Kalshi in-game ladder already prices a power play in progress.**
   - At PP onset, spread mids move **+3.1c toward the PP side** and **−1.4c against the penalised side**, relative to even-strength drift (t ≈ −3.9 on the "against" side). That matches the theoretical value of about 2–3c.
   - Rungs quoted during a PP are calibrated against the mid. Totals: +3.7 pp (t 0.5, 254 rungs, 20 games). Spreads for the PP side: +10.6 pp (t 0.8, 17 games).
   - A walk-forward PP offset (fit Dec 9–11, test Dec 12–13) **made Brier worse on 2 of 3 markets** and flipped sign on totals.
3. **One real in-game mechanism, not a leg rule: referees even up.**
   - After a team has drawn 2+ more calls, the next call goes its way only **22%** of the time (115 calls), against 49% when level.
   - The third-period chance differential reverts at **−0.16 per unit** of the first-two-period differential (t −5.4, 600 games). The slope is stable: −0.15 before Nov 15, −0.17 after. Walk-forward MSE drops 5%.
   - Total whistle does **not** persist within a game (P3 total chances on P1–P2 total: +0.02, t 0.8).
   - So **never extrapolate an early power-play count** into a live boost for a team's floors or Over legs. The value of this is about 1c on a spread rung, below the 1 pp action floor, and NHL in-game prop quotes are not readable, so it stays a shadow tag.
4. **What changes a ticket before placement is unchanged:** injury news (hold about 20 min after a material Out, then re-quote) and sharp steam (re-quote at the current mid on a 2 pp+ move against). The penalty index only ever writes a tag.
5. **Wire in shadow only:**
   - the `cla618.pen_live.leg.v1` row (§7);
   - the `pp_chance_game` post-mortem tag (realised own chances ≥ 4 on a NO or headwind leg, from CLA-154/244);
   - a staleness flag on the penalty state file.

---

## 1. Prior evidence this brief builds on (not re-derived)

| Brief | Finding |
|---|---|
| CLA-154 | Expected vs realised chances r 0.148. Real Kalshi NO points legs, flagged minus unflagged −3.8 pp (SE 3.2), 0/24 Brier tests at \|z\| 2. One *realised* own-team chance costs a 90c+ NO points leg 2.3 pp (z −3.1). |
| CLA-244 | Rolling league level and 48,000-s shrinkage calibrate player draw/take probabilities. `PP_CHANCES_HIGH` failed its first forward day (all 15 dates −1.5 pp, SE 3.0). |
| CLA-339 | Expected chances against the DK close on six NHL game-leg types: no slope past \|z\| 1.4. Flag-adverse real legs hit 93.5% vs 84.4% ask. |
| CLA-340 | Star 1+ point floors 83–86%. No `*PROT` NHL series exists. Same-unit PP pairs correlate 0.21 on 2+ points. |
| CLA-433 | Post-mortem: no oracle penalty flag rescues a ticket. |
| CLA-525 | Cross-sport family closed: MLB walk drawing persists but K floors move the wrong way. NFL DPI is a post-mortem tag. |
| CLA-612 | Crew whistle + steam + live: closed. The NBA in-game whistle is absorbed by the mid. NHL in-game penalties were reported untestable live because `live_state_v1` has no penalty fields; **this brief closes that gap** by joining play-by-play penalties to the in-game ladder tape. |
| CLA-113 / CLA-114 | DK moves of 2 pp+ pass through about one for one. Kalshi props reprice 10–20 min after an ESPN Out stamp. |
| CLA-617 (landed during this run) | NHL PP1 unit live/sharp. A pregame-mid Poisson scaled by time left is calibrated at the second intermission (91.2 vs 91.2, 1,713 NO legs). PP1 skater × opponent 4+ penalties in P1–P2 gives −5.5 ± 4.0 pp and fails two-way walk-forward. That fits §3.5: early penalties do not carry forward, so a live "many power plays so far" rule has nothing to work with. |

New questions here: (a) does the sharp market absorb the penalty index, (b) does lineup or injury news move it enough to matter, (c) does the live Kalshi ladder price a power play in progress, and (d) what in-game penalty dynamics matter for live legs?

---

## 2. Data and leakage controls

| Input | Rows | Window | Leakage note |
|---|---:|---|---|
| `CLA-339_scripts/gm339.jsonl` (as-of `xo_h`, `xo_a`, rolling league `lo_r`) | 611 games | Sep 29 – Dec 26 | Built from games strictly before each date (CLA-244 by-date state). |
| `data/raw/grading/espn_nhl_4*.json` → `t1_lines.jsonl` (DK open and close) | 320 | Oct 28 – Dec 26 | The ESPN close is about 5 min before puck drop. Effective total `E = line + (p_over_novig − 0.5)/0.15`. |
| `CLA-154_scripts/pen.jsonl` (NHL play-by-play penalties, chance units, coincidental flags) | 600 games | to Dec 22 | Used only up to the in-game clock of each quote (P3), or as realised outcomes. |
| `CLA-075_scripts/kq_join.jsonl` NHL rows → `live_rows.jsonl` | 5,346 rung quotes | Dec 9–13, 28 games | State row ≤ 120 s before the quote. Regulation only. Score-mismatch rows dropped. Width ≤ 5c in all tests. |
| `CLA-090_scripts/legs_fl.jsonl` NHL points → `pts_legs_fl.jsonl` | 1,620 legs | Dec 3–25, 94 games | First and last *pregame* mids. The index is as-of the slate date. |
| `CLA-244_scripts/stage_b_asof.jsonl` skater rows | 21,995 | to Dec 26 | Prior-game `dr60`, `ptoi`, `n`. "Dressed" is the post-game box, which proxies the pregame lineup (see limits). |

The Dec 12–13 NHL games are missing from the ESPN grading files. The in-game join therefore goes through NHL play-by-play keyed by the Kalshi event code (date + away + home), and all 28 tape games join (README trap 1).

---

## 3. Results

### 3.1 T1: does the sharp market absorb the penalty index? (pregame steam)

317 games with 8+ prior games per team, 44 dates. Within-date OLS, date-clustered SE. `xdev` = (xo_h + xo_a) − 2·lo_r, with SD 0.61 chances. `edge` = xo_h − xo_a.

| Regression | Slope | SE | t |
|---|---:|---:|---:|
| Realised total chances on `xdev` | +0.483 chances | 0.245 | 1.97 |
| Realised chance differential on `edge` | +0.450 | 0.234 | 1.92 |
| **DK total move (close − open) on `xdev`** | −0.030 goals | 0.030 | −1.00 |
| **Final total − close on `xdev`** | +0.050 goals | 0.264 | 0.19 |
| Final total − open on `xdev` | +0.021 goals | 0.267 | 0.08 |
| Final total − close on *realised* chances (after the fact) | +0.231 goals/chance | 0.073 | 3.17 |
| DK moneyline move (no-vig home p) on `edge` | −0.0008 | 0.0043 | −0.20 |
| Home win − close p on `edge` | +0.076 | 0.070 | 1.09 |
| Home win − open p on `edge` | +0.075 | 0.069 | 1.09 |

My reading:
- The chain is index → chances (×0.48) → goals (×0.23). That gives 0.068 goals per SD of `xdev`.
  - On an NHL total near 6.2, P(total = 9) ≈ 0.076, so an NO Over 9.5 leg moves about **0.5 pp per SD**.
  - The 95% upper bound on the over-close coefficient (0.57 goals per unit) caps it below 3 pp per SD.
- The market does not move on the index and leaves nothing on the table. There is nothing for steam to absorb, so **steam re-quote dominates**, as with the crew (CLA-612).
- Realised chances matter after the fact (t 3.2), which is why the post-mortem tag is worth keeping.

### 3.2 T2: lineup and injury news (does a missing drawer move the index?)

`ld` = Σ over dressed skaters of `dr60 × avg TOI` (expected draws per game). `delta` = ld − the team's mean over its previous ≤ 10 games. The outcome is realised own chances minus team-level `xo`. 902 team-games.

| Quantity | Value |
|---|---:|
| SD of `delta` | 0.172 draws/game |
| Slope of (realised − expected) on `delta` | +0.32 (SE 0.26, t 1.22) |
| `delta` ≤ −0.15 (a drawer out; 182 team-games): mean residual | −0.43 |
| −0.15 < `delta` < 0.15 (570) | −0.18 |
| `delta` ≥ +0.15 (150) | −0.26 |

My reading:
- There is a hint that losing drawers costs about 0.25 chances (−0.43 vs −0.18). But the gain bucket is also below the middle, so the response is not monotone, and the slope has t 1.2.
- Even taken at face value: 0.25 chances × 0.23 goals = 0.06 goals, which is **≤ 0.5 pp on a tail total**. For a NO points ceiling on the depleted team it is about **+0.6 pp** (CLA-154's 2.3 pp per realised chance × 0.25).
- Both are below the 1 pp action floor. **Injury news matters through the Kalshi re-quote (CLA-114), not through the penalty index.** Do not recompute the index on lineup news. Hold and re-quote.

### 3.3 T3: live: does the in-game Kalshi ladder price a power play?

**(a) Calibration by PP state** (game-clustered; mid 5–95c; width ≤ 5c):

| Cell | Rungs | Games | Hit % | Mid % | Hit − mid (pp) | t | Brier at mid |
|---|---:|---:|---:|---:|---:|---:|---:|
| All rungs | 2,787 | 28 | 35.8 | 36.1 | −0.3 | −0.08 | 0.1632 |
| Total Over, PP active | 254 | 20 | 48.4 | 44.7 | +3.7 | 0.47 | 0.1784 |
| Total Over, even | 1,298 | 28 | 38.6 | 43.9 | −5.3 | −0.95 | 0.1684 |
| Total Over, PP, period 3 | 52 | 8 | 50.0 | 40.2 | +9.8 | 1.11 | 0.1304 |
| Spread, PP for YES side | 90 | 17 | 41.1 | 30.5 | +10.6 | 0.82 | 0.2189 |
| Spread, PP against YES side | 101 | 19 | 30.7 | 30.5 | +0.2 | 0.02 | 0.1460 |
| Spread, even | 1,044 | 28 | 29.2 | 25.3 | +3.9 | 0.79 | 0.1498 |

**(b) Re-pricing at PP onset.** Consecutive snapshots of a rung, same period, no score change. Every gap is ≥ 300 s (median 417 s), so this is an average across the PP, not a reaction time.

| Pair type | Pairs | Games | Mean Δmid (c) | SE | Clock s |
|---|---:|---:|---:|---:|---:|
| Total Over, even → even | 439 | 26 | −3.10 | 0.26 | 128 |
| Total Over, even → PP | 79 | 13 | −2.16 | 0.92 | 138 |
| Spread, even → even | 366 | 27 | −0.78 | 0.16 | 128 |
| Spread, even → PP for YES side | 22 | 10 | +2.34 | 1.47 | 129 |
| Spread, even → PP against YES side | 40 | 13 | −2.13 | 0.31 | 156 |

Relative to the even-strength drift, PP onset adds +0.9c to Over rungs (SE ≈ 0.95), +3.1c to spreads for the PP side and −1.4c against (t ≈ −3.9).

The theoretical value of a fresh 2-minute PP is about +0.11 goals of margin and +0.08 goals of total. At typical rung densities that is about 2–3c on spreads and about 2c on totals. **The ladder moves by about the right amount on spreads.** On totals the move is under-powered: it cannot be told apart from either full or half absorption.

**(c) Chances so far.** Over-rung residual on chances-so-far minus the pregame pro-rata expectation (elapsed ≥ 20 min; 1,055 rungs, 27 games): −0.95 pp per chance (SE 2.7, t −0.35). Buckets: ≥ +1 chance 44.4 vs 43.0 mid (187), ≤ −1 37.5 vs 40.6 (379). The live market does not owe anything to a "tight whistle" game.

### 3.4 T4: does the Kalshi points market drift toward the index during the day?

1,620 graded `KXNHLPTS` legs, 94 games, Dec 3–25. `tw` = own-team (xo − lo_r) signed for the leg (YES +, NO −); SD 0.46. Game-clustered.

| Regression / cell | n | Value | t |
|---|---:|---|---:|
| Last − first pregame mid on `tw` | 1,620 | +0.42c per unit (SE 0.14) | 2.94 |
| Hit − last mid on `tw` | 1,620 | +2.5 pp per unit (SE 3.9) | 0.64 |
| Hit − first mid on `tw` | 1,620 | +2.9 pp per unit (SE 4.0) | 0.74 |
| 80c+ legs: drift on `tw` | 1,037 | +0.29c per unit | 1.95 |
| 80c+ legs: calibration | 1,037 | hit 90.1, last mid 87.6, first mid 87.9; Brier 0.09159 (last) / 0.09129 (first) | — |
| 80c+ headwind (`tw` ≤ −0.4) | 395 | hit 88.9 vs last mid 87.6 | — |
| 80c+ tailwind (`tw` ≥ +0.4) | 41 | hit 90.2 vs 87.0 | — |

My reading:
- The Kalshi prop market absorbs a sliver of the index over the day (0.2c per SD). That is real (t 2.9) and economically nil, and nothing is left after the last quote.
- Headwind legs, which are NO ceilings on high-PP teams, do **not** under-hit: 88.9 vs 87.6. That is the same wrong-direction result CLA-339 found.

### 3.5 T5: in-game penalty dynamics (mechanism)

Next call against home, by calls so far (home minus away), from 1,430 sequential non-coincidental calls in 317 ESPN games:

| Home − away calls so far | ≤ −2 | −1 | 0 | +1 | ≥ +2 |
|---|---:|---:|---:|---:|---:|
| Calls | 197 | 399 | 385 | 334 | 115 |
| Next call against home | 68.5% | 60.2% | 49.1% | 31.7% | 21.7% |

The same team is called twice in a row 38.6% of the time (base 48.6% home).

Third-period chances against the first two periods (600 games, date-clustered):

| Regression | Slope | SE | t |
|---|---:|---:|---:|
| P3 chance differential on P1–P2 differential | −0.160 | 0.029 | −5.43 |
|  · games before Nov 15 (325) | −0.153 | 0.043 | −3.60 |
|  · games from Nov 15 (275) | −0.169 | 0.039 | −4.32 |
| P3 total chances on P1–P2 total | +0.022 | 0.028 | 0.78 |

Walk-forward: the early slope applied to the later games cuts the MSE of the P3 differential from 1.080 to 1.024.

My reading:
- Referees even up, strongly and stably. A team that has had the early power plays should expect *fewer* than average later.
- Whistle volume does not persist inside a game.
- For live legs this means: **never treat "team X has had 4 PPs" as a tailwind for X's floors or Over legs in the third period.** If anything it is a mild headwind.
- The value is about 0.3 chances, about 0.06 goals, about 1c on a spread rung. No in-game NHL prop tape is readable to test NO points ceilings directly, so this is a mechanism and a shadow tag only.

### 3.6 Walk-forward summary (chronological; Brier vs the Kalshi mid)

| Rule | Train | Test | Test n (games) | Test hit / mid | Brier mid | Brier rule | Verdict |
|---|---|---|---:|---|---:|---:|---|
| Live PP offset, Over totals | Dec 9–11 (offset −10.6 pp) | Dec 12–13 | 148 (9) | 56.8 / 42.8 | 0.2140 | 0.2511 | worse; sign flips |
| Live PP offset, spread for PP side | Dec 9–11 (+7.3 pp) | Dec 12–13 | 58 (8) | 44.8 / 32.4 | 0.2633 | 0.2505 | better, 8 games |
| Live PP offset, spread against | Dec 9–11 (+9.5 pp, wrong way) | Dec 12–13 | 52 (9) | 25.0 / 33.6 | 0.1304 | 0.1559 | worse |
| Pregame tailwind offset, 80c+ points legs | Dec 3–14 (b +2.0 pp/unit) | Dec 15–25 | 168 (17) | 92.3 / 87.2 | 0.07457 | 0.07417 | +0.0004, noise; first mid 0.07342 beats both |
| Period-3 differential reversion | before Nov 15 | from Nov 15 | 275 games | — | MSE 1.080 (zero) | MSE 1.024 | mechanism holds; no market test |

**Multiple-testing count for this brief: 31 looks** (T1 9, T2 1, T3a 9, T3b 4, T3c 1, T4 5, T5 2; the walk-forward rows reuse fitted cells). Together with CLA-154/244/339/433/525 the NHL-06 family is above 200 looks. Nothing reaches forward t ≥ 3.0 against the mid.

### 3.7 Other core sports (carried, not re-tested)

| Sport | Penalty-drawing analogue | Live / sharp status |
|---|---|---|
| NBA | Player FTA / foul-drawing rate | CLA-612: the in-game whistle is absorbed by the total mid (t −1.8, wrong sign). CLA-608: points steam priced. CLA-530: foul matchup sub-additive. No rule. |
| NCAAB | Team foul-drawing style | CLA-344 NO Over tail lead z 2.4 (shadow). CLA-612: crew partly absorbed by the close. Excluded from live tickets. |
| NFL / NCAAF | DPI and holding drawn | CLA-525: DPI is a receiver trait that costs the drawer about 13 yd. Post-mortem tag only. No live penalty fields in `live_state_v1`. |
| MLB | Walk drawing by the lineup | CLA-525: persists, but K floors move the wrong way (+1.7 pp). An outs-floor forward test is queued for 2027. No in-game MLB tape. |

---

## 4. Exact feature definitions

| Field | Definition |
|---|---|
| `team_pp_index` | `xo_team / lo_r`. `xo_team` is the CLA-244 stage-B expected chances for the team (own shrunk draw rate × opponent shrunk take rate / league), and `lo_r` is the rolling league chances per team-game over the last 150 games. Use the state file whose `asof` is **strictly before** the slate date. |
| `pp_bucket` | HIGH if index ≥ 1.08, LOW if ≤ 0.92, MID otherwise. MISSING if either team has < 8 games. STALE if the state's `asof` ≥ the slate date, or the state is > 2 days old on a slate day. |
| `pp_tailwind` | `direction × (index − 1)`. Direction is +1 for YES player floors and breakouts, Over totals, and spread YES; −1 for NO ceilings and NO Over totals. For totals the index is the mean of the two teams. |
| `lineup_draw_delta` | Σ over announced dressed skaters (≥ 5 prior games) of `dr60 × (ptoi/n)/3600`, minus the team's mean over its previous ≤ 10 games. `LINEUP_DRAW_DROP` if ≤ −0.15. |
| `steam_pp_against` | 100 × (p_open − p_now) for the leg side from the Odds API 5M feed (devigged). Totals and spreads convert price to an effective line first (CLA-113). |
| `steam_fresh` | 5M snapshot age ≤ 10 min at evaluation. |
| `injury_requote_pending` | A skater with average TOI ≥ 15 min (or a confirmed starting-goalie change) on either team is ruled Out, and the ESPN or official stamp is < 20 min old. |
| `live_pp_state` | At game second `el = 3600 − sec_remaining`: a team is on the PP if a non-coincidental, chance-bearing opponent penalty started at `t ≤ el` with `el < t + 60·dur`, and, for a minor, the PP side has not scored since `t`. h/a/n; overlapping penalties on both sides count as n. |
| `live_chdiff_so_far` | Own minus opponent chances so far (team-signed). |
| `live_expected_rest_chdiff` | From el ≥ 2,400: −0.16 × `live_chdiff_so_far` (the T5 slope; mechanism only). |
| `live_tag` | LIVE_STALE if `last_play_age_s` > 120 or a score mismatch; otherwise LIVE_PP_FOR / LIVE_PP_AGAINST / LIVE_EVEN. |

---

## 5. Integration spec: timing, staleness and order of checks

### 5.1 Timeline on an NHL slate day (PT)

| Time | Information | Action |
|---|---|---|
| Overnight → 6 AM | Penalty state rebuilt from games through yesterday (CLA-244 stage A2/B) | Write `pp_bucket` for every pool leg. Tag only. |
| Morning skate, about 9–11 AM local | Projected lines and scratches | No penalty-index action (T2 ≤ 0.6 pp). Kalshi re-quotes the news itself. |
| About 2:30 PM PT | Goalie and injury confirmations (standing order for Dabble NHL slates) | Injury hold: 20 min after a material Out, then re-quote at the new mid. |
| Pre-placement (any time) | 5M steam snapshot | Stale (> 10 min) → re-pull. ≥ 2 pp against → re-quote. Never hand-shift p. |
| Puck drop → final | Live state + penalties | Only if Blaine approves in-game legs: LIVE_STALE check, PP tags. Every live leg stays UNMODELED (`LIVE_LEG_STATUS.md`). |

**Never delay a ticket to wait for penalty or lineup information.** Place early after the injury check, as the standing orders say.

### 5.2 Order of checks (reference logic; the prototype implements it in shadow)

```
for leg in candidate_pool:                         # pregame unless Blaine approves in-game
    p = min(model_p, kalshi_mid)                   # 1. price anchor; width <= 5c (CLA-125)
    if material_out_age_min < 20: HOLD_REQUOTE     # 2. injury news dominates (CLA-114)
    if steam_age_min > 10:        re-pull 5M; treat steam as unknown
    elif steam_pp_against >= 2:   REQUOTE          # 3. take the new mid (CLA-113)
    tag(pp_bucket, pp_tailwind, lineup_tag)        # 4. penalty index: never shifts p, never vetoes
    if in_play:                                    # 5. live (approval needed)
        if last_play_age_s > 120 or score_mismatch: tag LIVE_STALE
        tag(live_pp_state, live_chdiff_so_far, live_expected_rest_chdiff)
    write shadow row                               # ticket rules unchanged
```

Ticket rules this never touches: Protected Picks on every Kalshi parlay; `*PROT` on every YES player prop (no NHL `*PROT` series exists, so NHL player YES floors cannot go on tickets at all); no player NO ceiling traps; when a safer rung is at its exposure cap, switch player rather than tightening the rung; Dabble exactly 16 legs; NCAAB excluded live.

### 5.3 Staleness checks for the pre-bet audit

1. **Penalty state date.** Flag `pp_state_asof ≥ slate_date` (look-ahead) and `pp_state_age_days > 2` (stale).
2. **Source coverage.** `data/raw/grading/espn_nhl_*` lacked Dec 12–13, and NHL play-by-play stops on Dec 22. Record `pp_source` (pbp / espn / missing) and count `unres` games. A team whose last 3 games are unresolved goes to MISSING.
3. **League level.** Use the rolling 150-game league mean, never the cumulative one: chances fell from 3.18 per team-game in October to about 2.72 in December (CLA-154/244).
4. **Steam freshness.** 5M snapshots ≤ 10 min old. Never compute a move across an in-play boundary (`phase: live` pool rows; CLA-339).
5. **Live state.** State row ≤ 120 s old, no score mismatch. The ladder tape refreshes a rung only every 300–700 s, so any live quote older than 120 s is treated as stale whatever the PP state.

---

## 6. Impact by leg family

| Leg family | Pregame index | Index + steam / injury | Live | Action |
|---|---|---|---|---|
| Protected star floors (`*PROT` YES) | NHL: no `*PROT` series (CLA-340). NBA/NFL analogues priced (CLA-608/525) | Nothing left after the close or the last mid | No in-game prop tape | None. The `*PROT` ≥ 96c rule matters far more. |
| Right-tail breakouts (PP-unit skaters, 2+ points) | Index null on legs (CLA-154/244) | Kalshi drift +0.2c/SD, nothing after | Evening-up says early PPs do not continue | Do not extrapolate an early PP count. Same-unit pair dependence (CLA-340, 0.21) is the real constraint. |
| Tail-total boosters (NHL NO Over 9.5) | ≤ 0.5 pp per SD, DK ignores it, t 0.19 over close | Lineup ≤ 0.5 pp | Whistle volume does not persist (t 0.8); PP repriced | No veto and no boost. Keep the booster supply intact. |
| Spreads / puck lines | Moneyline residual t 1.1 | — | Ladder moves about 3c toward the PP side, calibrated | None |
| Dabble 16 | Nothing (CLA-154) | — | — | Last tie-break only, among candidates with mids within 1c. Never drop a leg for it; the slip stays exactly 16. |
| Combo multiplier efficiency | A veto would shrink the pool for no accuracy | — | — | Never let the index remove a leg. If a safer rung is capped, switch player or game. Ticket stakes are unchanged (the shadow is $0). |
| Pre-bet audit | Staleness flags (§5.3) | Steam and injury holds as today | LIVE_STALE | Shadow row per leg |
| Post-mortem | Realised chances explain misses (t 3.2 on totals; 2.3 pp per chance on NO points) | — | — | `miss_cause = pp_chance_game` when realised own chances ≥ 4 on a NO or headwind leg |

---

## 7. Shadow output schema `cla618.pen_live.leg.v1`

One JSONL row per leg evaluation. Suggested path: `research/claude_architect/reports/CLA-618_scripts/shadow/<slate>.jsonl`. It is written from pool files only: no orders, no RFQs, $0.

```
{schema, leg_id, ticker, side, sport, leg_class: prot_floor|right_tail|tail_total|spread|dabble|other,
 ts_utc, kalshi_mid, kalshi_ask, quote_width, p_leg,
 team_pp_index, opp_pp_index, pp_tailwind, pp_bucket: HIGH|MID|LOW|MISSING|STALE,
 lineup_draw_delta, lineup_tag: NONE|LINEUP_DRAW_DROP,
 steam_pp_against, steam_fresh: bool, injury_requote_pending: bool,
 live_tag: PREGAME|LIVE_PP_FOR|LIVE_PP_AGAINST|LIVE_EVEN|LIVE_STALE,
 live_pp_state: h|a|n|null, live_chdiff_so_far, live_expected_rest_chdiff,
 action: PASS|REQUOTE|HOLD_REQUOTE|SHADOW_TAG_ONLY, reasons: [str],
 # appended at grading:
 outcome: 0|1|null, realised_own_chances, miss_cause: pp_chance_game|other|null}
```

The prototype `cla618_penalty_live_gate.py` (unexecuted) implements §4–§5:
- `evaluate()` builds the row;
- `live_pp_state()` mirrors program P3;
- `grade()` adds the post-mortem tag;
- the CLI refuses to write outside `research/claude_architect/reports/`.

Its `pp_index()` is a simplified re-implementation of the CLA-244 stage-B formula. In use, read `xo_*` from the stage-B state rather than recomputing it. Parity has not been tested.

---

## 8. Promotion criteria (for any penalty-drawing rule)

A rule may leave shadow only if **all** of these hold:
1. It is registered in the multiple-testing ledger before its forward window opens. This brief adds 31 looks.
2. A forward test on data opened only after Blaine's approval (Dec 27+ is sealed) shows a Brier below the Kalshi mid at **forward t ≥ 3.0**, game-clustered:
   - pregame: ≥ 30 dates and ≥ 300 legs;
   - live: ≥ 30 games and ≥ 150 first-observation legs (`LIVE_LEG_STATUS.md`).
3. The effect is ≥ 1.0 pp at the leg's price band, has the same sign in every chronological fold, and survives a cyclic-shift placebo.
4. It beats the *first* pregame mid as well as the last. T4 shows the first mid can win, so a rule that only beats a late quote is capturing drift, not edge.
5. Blaine sees it and says yes.

**Current status:** no candidate meets 2 or 3. Worth a passive forward tag only:
- LIVE_PP_FOR on spreads (8 test games, Brier better);
- the period-3 reversion tag (a mechanism with no market test).

---

## 9. Verdict, limits and queue guidance

**Verdict:**
- **Pregame index + steam:** closed. The market ignores the index, correctly, with t 0.19 over the close.
- **Index + injury/lineup:** ≤ 0.6 pp. Re-quote on the news; never recompute.
- **Live:** the Kalshi ladder prices a power play in progress on spreads, and the walk-forward offsets fail.
- **New mechanism:** referees even up (t −5.4, stable), which argues against extrapolating early power plays. It is a shadow tag only.
- **Production:** no change proposed.

**Limits:**
- The live sample is 28 games on 5 dates, and rung snapshots are ≥ 300 s apart, so reaction speed inside a PP cannot be measured.
- NHL in-game prop quotes are not readable, so the evening-up effect on NO points ceilings is untested against a price.
- "Dressed" lineups come from the post-game box. A real pregame lineup feed could differ on late scratches.
- The effective-line conversion uses a fixed 0.15 per goal.
- The ESPN close is about 5 min before puck drop, not the true close.
- One season only.

**Queue guidance:** do not queue more penalty-drawing or whistle briefs in any core sport unless one of these appears:
- a readable in-game NHL prop tape with ≤ 60 s quote refresh;
- a pregame confirmed-lineup feed with timestamps;
- a Blaine-approved in-game placement lane.

**Files** (`CLA-618_scripts/`):
- `README.md`: programs P0–P11 and the traps;
- extracts: `t1_lines.jsonl`, `live_rows.jsonl`, `pts_legs_fl.jsonl`;
- `res_*.json`: every number above;
- `cla618_penalty_live_gate.py`: prototype, not executed.
