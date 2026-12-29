# CLA-620: Live and sharp-market integration of referee whistle rate (NHL-08)

**Worker:** Claude Architect, Worker 7 · **Date:** 2026-12-28 PT · **Catalog row:** NHL-08 "Referee whistle rate" (`research/discovery/niche_micro_stats_catalog.md:78`)
**Status:** research and shadow spec only. Nothing here changes live code, tickets or Dabble slips. The Dec 27 hard override (research only) applies.
**Engine:** inline `jq`. `python3` needed approval and was not run, so `CLA-620_scripts/nhl_whistle_live_gate.py` is a prototype that has not been executed. No SQLite, parquet or `-wal`/`-shm` file was opened. Games dated 2026-12-27 PT or later were dropped at extraction (13 ESPN files), so the holdout stays sealed.

**Relation to CLA-612.** CLA-612 (finished 05:25 PT today) covered the NBA-11 crew row against steam and live NBA whistle, and left NHL untested on both counts. Its two reasons were that NHL open lines were unreadable and that `live_state_v1` carries no NHL penalties. This brief fills both gaps. `data/raw/grading/espn_nhl_*.json` holds DraftKings **open and close** totals with prices, the officials, and every penalty play with its game clock for 317 pre-holdout NHL games. Those games join to the in-game Kalshi `KXNHLTOTAL` tape.

---

## 0. Answer first

1. **The sharp NHL total already prices the referee crew by the close, and leaves nothing over it.**
   - Crew z moves the DraftKings implied total from open to close by **+0.041 goals per z** (t 2.61, 251 games). The estimate holds when demeaned by date (+0.037, t 2.76), controlled for open-line reversion (+0.037, t 2.41), and against a cyclic-shift placebo (1 of 119 shifts as large).
   - The open does not contain the crew (z → open mean −0.02, t −1.1), which fits crews posting about 10 AM PT on game day.
   - After the close, crew z predicts nothing: final − close is **+0.04 goals per z (t 0.30)**.
   - The size of the move matches the mechanism. Crew z adds +0.29 penalty plays per game, and each penalty play is worth +0.13 goals beyond the close. That implies +0.037 goals per z, against the market's +0.041.
2. **In-game NHL penalty state does not beat the in-game Kalshi total mid** (15 games, 849 quotes, Dec 9–11).
   - Penalties-so-far z: residual slope −0.020 per z (game-clustered t −0.81).
   - A power play started in the last 120 game seconds: +0.006 (t 0.31).
   - First-observation 85–97c legs were calibrated overall and moved the wrong way by direction. Tailwind legs hit 86.4% against a mid of 90.5 (22 legs). Headwind legs hit 93.8% against 93.1 (16 legs).
   - Before any market comparison, first-period penalties do not predict P2+P3 goals beyond the close: +0.054 goals per penalty (t 0.81, 251 games).
3. **Gate or boost: none.** The crew never shifts `p`, never vetoes and never fails closed. The order of checks before placement stays: injury and goalie news, then re-quote on steam, then place.
   - On NHL slates the goalie wait (~2:30 PM PT) already falls 4+ hours after the crew post, so **re-quoting at placement takes in everything the crew is worth.** No crew wait exists or is needed.
4. **Production note (Blaine's call, not implemented).** On the nine December pregame games where the BP-88 NHL referee veto would fire, the DK total had already moved +0.039 goals, against −0.017 on kept games. A veto applied on top of a re-quoted price double-counts a signal the close already holds. This adds a fifth line of evidence to CLA-612 §6 (downgrade it to a tag, or fail open and fix name matching).
5. **What to wire, in shadow only:**
   - the `cla620.nhl_whistle_live.leg.v1` row (§5);
   - a monthly **market-absorption monitor** (crew z → DK move slope, §7.2). If the market ever stops pricing the crew, that is the one condition under which the family should be reopened.

---

## 1. Prior evidence used (not re-derived)

| Brief | Finding |
|---|---|
| CLA-148 / CLA-156 | NHL crew index persists (r ≈ 0.09–0.10 with next-game power-play rate). It adds no walk-forward Brier gain on 17,789 production legs (0.05384 vs 0.05392). |
| CLA-246 | Pregame crews come from scoutingtherefs and are fetched before puck drop. Name-alias bug: Luxmore and L’Ecuyer. A crew term fitted on Dec 8–18 legs made Dec 26 worse (0.12126 → 0.12428). |
| CLA-341 | **Bound:** a perfect whistle forecast moves NO Over 9.5 by ≤ 0.4 pts for a HIGH crew. There is no NHL Protected series, so no NHL player prop can sit on a Kalshi ticket. NHL legs on tickets are `KXNHLSPREAD` NO and team or game totals. Dabble NHL slope +2.0 ± 2.4 pts per z. |
| CLA-427 | 3.6% of placed NBA/NHL misses are whistle-consistent. |
| CLA-527 | NHL split-half whistle reliability is 0.23, and the controlled second-half-on-first slope is +0.29 (no compensation). There were no per-period NHL goals on disk, so the in-game NHL link stayed untested. |
| CLA-612 | NBA: the crew does not move the DK total (t 1.2). Live NBA whistle is null against the in-game mid. Crews post a median 5.5 h before NHL puck drop. |
| CLA-113 / CLA-114 | Steam of 2pp+ passes through about one for one. Kalshi reprices 10–20 min after an ESPN Out stamp. Re-quote; never shift `p` by hand. |
| CLA-075 | In-game Kalshi 90–99c asks are well calibrated. A confident state model was wrong whenever it disagreed with the ask. |

---

## 2. Data and leakage controls

| Input | Rows | Window (PT) | Notes |
|---|---:|---|---|
| `data/raw/grading/espn_nhl_*.json` → `g620.jsonl` | 317 games | Oct 28 – Dec 26 | Officials in all 317. DK `pickcenter[0].total.over/under.open/close` line and odds. About 100,000 plays (2,020 penalty plays on the 317 games); penalty plays defined in the README. |
| CLA-427 `gt.jsonl` NHL crew z → `j620.jsonl` | 251 joined | same | As-of crew rating (strictly prior dates, season-centred). The identity is the post-game crew, but it equals the pregame crew: r = 1.000 against CLA-246 `ref_z` on the 50 joined December games. 11 games lack `ppo60`. |
| CLA-246 `shadow_ref_games_dec2026.jsonl` | 50 joined | Dec 8 – 26 | Pregame `ref_z`, `ref_fetched_at`, `prod_veto_would_fire`. |
| `data/_guardian_close_capture/nhl/*.jsonl` | 43 joined | Dec 8 – 14 | 5-min DK snapshots, **only from 40 min before puck drop**. |
| CLA-075 `kq_join.jsonl` NHL TOTAL → `l620.jsonl` | 1,550 quotes; 849 used | Dec 9 – 11 | In-game Kalshi bid/ask per rung, joined to the state row `lag` s earlier. Only 15 of the 28 tape games have a graded ESPN summary. |

Leakage rules:
- Features use only information stamped before the quote. That means the crew rating snapshot from before the slate, and penalties with game clock ≤ the state's elapsed time.
- Outcomes are the final totals.
- Dec 27+ was not opened.
- The cyclic-shift placebo uses step 1 (CLA-148 trap).
- ESPN `clock.displayValue` counts **up** within an NHL period. Checked: goal wallclocks rise with the clock.

Implied mean: the two DK prices are devigged, then the Poisson mean `μ` is solved so that P(X > line) equals the devigged over probability (40-step bisection). This puts open and close on one scale when the line moves (56 of 317 games moved a half-goal). Poisson overstates the 10+ tail (CLA-084), so pp conversions below are upper bounds for NO Over 9.5.

---

## 3. Results

### 3.1 T1: does the sharp NHL total absorb the crew? (pre-bet steam integration)

| Regression (per unit crew z) | n | Slope (goals) | SE | t |
|---|---:|---:|---:|---:|
| z → open implied mean | 251 | −0.021 | 0.019 | −1.13 |
| **z → open-to-close move** | 251 | **+0.041** | 0.016 | **2.61** |
| · date-demeaned | 251 | +0.037 | — | 2.76 |
| · controlling open reversion (open → move −0.19, t −3.5) | 251 | +0.037 | 0.015 | 2.41 |
| · before Dec 8 | 201 | +0.042 | 0.017 | 2.41 |
| · Dec 8 onward | 50 | +0.042 | 0.036 | 1.17 |
| z → final − open | 251 | +0.081 | 0.140 | 0.58 |
| **z → final − close** | 251 | **+0.040** | 0.135 | **0.30** |
| · before Dec 8 / Dec 8 on | 201 / 50 | +0.067 / −0.043 | | 0.44 / −0.15 |

Cyclic-shift placebo on the move slope: 1 of 119 shifts reached |t| ≥ 2.61 (placebo t SD 0.97). Move by crew tercile is monotone:

| Crew tercile | Mean z | Open → close move | Final − close | Games |
|---|---:|---:|---:|---:|
| Low | −1.33 | −0.041 | +0.030 | 84 |
| Mid | −0.22 | −0.017 | +0.081 | 84 |
| High | +1.07 | +0.026 | −0.060 | 83 |

**Mechanism chain**, all on the same 251 games:

| Link | Slope | t |
|---|---:|---:|
| crew z → penalty plays | +0.285 per z | 1.60 |
| crew z → power-play opportunities per 60 | +0.466 per z | 3.54 (240 games) |
| penalty plays → final − close | +0.131 goals per penalty | 2.88 |
| power-play goals per penalty play | 0.200 | — |
| **implied crew effect on goals** | **+0.037 per z** | |
| **market move** | **+0.041 per z** | 2.61 |

My reading:
- The market moves on the crew by about as much as the crew is worth. There is no leftover over the close: the point estimate is +0.04 goals per z, and the high tercile is the most negative cell.
- Translated to legs at μ ≈ 6.4, the absorbed move is about 0.65 pp per z on Over 6.5 (dP/dμ 0.159) and at most 0.34 pp per z on NO Over 9.5 (dP/dμ 0.082, Poisson upper bound).
- The 95% interval on the leftover is −0.22 to +0.30 goals per z. CLA-341's empirical ≤ 0.4-pt bound for a perfect whistle forecast already caps the NO Over 9.5 case well inside that.
- **Integration rule: re-quote at the current price after the crew posts; the crew adds nothing on top.**
- Caveats:
  - The ESPN "open" carries no timestamp. The open-line null (t −1.1) is consistent with it being set before crews post, but this is not proven.
  - A goalie-news confound would have to correlate with the crew to explain the move, which is implausible. The placebo rules out a slate-level artefact.
  - The Dec 8+ sub-sample (50 games) has the same slope but is underpowered.

### 3.2 T2: timing and staleness

| Check | Result |
|---|---|
| Crew post vs puck drop (CLA-612) | Median lead 5.5 h; fetch mostly 10 AM PT (62 of 87), 15 at 8 AM, 10 at 3 PM |
| DK drift in the last 40 min before puck drop vs crew z (Dec 8–14) | 43 games, only 8 with any price change; mean absolute change in over probability 0.25 pp; slope +0.0015 per z (SE 0.0008). The crew is already absorbed by T−40 min. |
| BP-88 NHL veto vs steam (Dec 8–26 pregame crews) | Veto fires: move **+0.039**, final − close +0.127, 1 Over 9.5 in 9. Kept: move −0.017, final − close −0.243, 3 in 36. Crew missing: 5 games, 1 in 5. |
| Goalie and injury news | Goalie confirmations land after morning skate. The Dabble rule waits until ~2:30 PM PT on NHL slates. Kalshi reprices 10–20 min after an ESPN Out (CLA-114). |

My reading:
- **For NHL the crew is never the binding timing constraint.** Any NHL leg placed after the goalie and injury check is placed 4+ hours after the crew post, at a price that already holds the crew.
- Placing earlier, at the open, leaves the leg exposed to the unabsorbed crew effect. That is +0.08 goals per z against the open (t 0.58), about 1.3 pp per z on Over 6.5 and ≤ 0.7 pp on NO Over 9.5.
- That exposure is small, symmetric across crews, and fully handled by the re-quote step. It does not justify moving placement later than the goalie check already does.

### 3.3 T3: live in-game whistle vs the in-game Kalshi total mid

Feature: `pen_z = (n_pen_so_far − 6.33·el/3600) / sqrt(6.33·el/3600)`, where `el` is regulation game seconds elapsed (≥ 600, periods 1–3). `pp_active` counts penalty plays in the last 120 game seconds. The outcome residual is YES − mid on each `KXNHLTOTAL` rung with a mid in (0.03, 0.97).

| Feature | Rows | Games | Slope | Game-clustered SE | t |
|---|---:|---:|---:|---:|---:|
| `pen_z` | 849 | 15 | −0.020 | 0.025 | −0.81 |
| `pp_active` | 849 | 15 | +0.006 | 0.019 | 0.31 |
| `pen_z`, period 2 | 323 | 13 | −0.023 | 0.030 | −0.79 |
| `pen_z`, period 3 | 133 | 12 | −0.024 | 0.032 | −0.75 |

By date (Dec 9 / 10 / 11) the slope is +0.008 / −0.027 / +0.061. The sign changes.

First observation of each 85–97c side leg, by whistle direction relative to the leg (more penalties = more goals = tailwind for YES Over, headwind for NO Over):

| Bucket | Legs | Games | Hit % | Mid % | Ask % | Brier at mid |
|---|---:|---:|---:|---:|---:|---:|
| Headwind (`pen_z` against the leg, abs ≥ 1) | 16 | 7 | 93.8 | 93.1 | 94.5 | 0.0628 |
| Neutral | 71 | 13 | 97.2 | 90.8 | 92.0 | 0.0303 |
| Tailwind | 22 | 8 | 86.4 | 90.5 | 91.6 | 0.1166 |
| **All** | **109** | **15** | **94.5** | **91.0** | 92.3 | **0.0525** |

By side: NO legs 96.9% hit vs 90.3 mid (65 legs); YES legs 90.9% vs 92.1 (44). The 15 games ran low (mean YES residual −0.075). That is a slate cluster, not a whistle effect.

Mechanism without the market (251 games):
- P1 penalties → P2+P3 penalties: +0.199 per penalty (t 2.00). The whistle persists within a game, as CLA-527 found.
- P1 penalties → P2+P3 goals beyond 0.673 × close mean: +0.054 per penalty (t 0.81).
- P1 goals → P2+P3 goal residual: +0.091 (t 0.99).
- Bound: a P1 penalty z of +2 (about +2.9 penalties) implies about +0.58 more later penalties, so about +0.08 goals. That is ≤ 1.2 pp on Over 6.5 and ≤ 0.6 pp on NO Over 9.5, before the market prices any of it.

My reading: **there is no NHL in-game whistle rule.** The live mid is calibrated on these quotes and does not under-react to penalties already called or to an active power play. Even the market-free mechanism is below the 1-pp action floor. This matches the NBA live result in CLA-612. With 15 games on 3 dates the test is weak, and the result supports "no evidence" rather than "proven absent". The mechanism bound, though, says a tighter test could not find a usable edge.

### 3.4 Impact by leg family

| Leg family | Crew pre-bet | Crew + steam | Live whistle | Action |
|---|---|---|---|---|
| Protected star floors (`*PROT` YES) | n/a for NHL: no NHL Protected series exists (CLA-341), so no NHL player prop can sit on a Kalshi ticket | — | — | None. `*PROT` stays mandatory on every YES prop in other sports. |
| Right-tail breakouts (NHL skater points/SOG; Dabble only) | +0.2 PP chances per SD ≈ 0.1–0.5 pts per leg (CLA-156); null walk-forward | Crew priced in game totals | No in-game prop tape | None |
| Independent extreme tail-total boosters (NHL NO Over 9.5 / 8.5; team totals) | ≤ 0.4-pt bound (CLA-341); veto null | **Close absorbs the crew (+0.041 goals/z, t 2.6), leftover +0.04 (t 0.3)**; vetoed games already shaded up | Null (t −0.81) | Re-quote, never veto. Shadow tag only. Do not let crew data shrink booster supply: if a booster game is capped or removed, **switch game, never a tighter rung**. |
| Spreads (`KXNHLSPREAD` NO) | No directional crew mechanism (crew z is not team-signed) | — | — | None |
| Dabble 16-leg accuracy | Slope +2.0 ± 2.4 pts per z (CLA-341) | Totals priced | — | Last tie-break only, between candidates whose mids are within 1c. Never a reason to drop a leg. The slip stays exactly 16 legs, finalised after the 2:30 PM PT goalie check. |
| Combo multiplier efficiency | A fail-closed veto removes booster games (3 of 11 slates under 4 booster games) | Veto double-counts the move | — | Keep supply. Crew data must not change leg count or rung. |
| Pre-bet audit | Production crew index is frozen at 12/8; alias bug | Steam snapshot age | Live state age | Staleness flags (§6). |
| Post-mortem | 3.6% of misses whistle-consistent (CLA-427) | — | Realised penalties +0.131 goals each (t 2.9) | Tag `pp_shortfall` / `pp_excess` for attribution only. |

Stakes: this brief proposes no stake changes. In dollars, every shadow row carries `stake_delta_usd = 0`.

---

## 4. Integration spec: order of checks before placement

The pseudocode is reference logic; `nhl_whistle_live_gate.py` implements it (not executed). Only steps 2–3 can change what is placed, and they act through a re-quote, never a hand shift of `p`.

```
for leg in nhl_candidate_pool:                  # pregame unless Blaine approves in-game legs
    # 1. Price anchor (standing rule)
    p = min(model_p, kalshi_mid); flag WIDE if ask - bid > 5c           # CLA-125
    # 2. Injury / goalie news (dominant)
    if material_out_or_goalie_change_age_min < 20:  action = HOLD_REQUOTE  # CLA-114
    # 3. Sharp steam (Odds API 5M)
    if steam_snapshot_age_min > 10: re-pull; mark steam_fresh = false
    elif 100*(p_open - p_now) >= 2:  action = REQUOTE                   # take the new mid
    # 4. Crew (tag only; the close already holds it)
    bucket = crew_bucket(crew_z, fetched_at, snapshot_date < slate, ref_n >= 25, alias-normalised names)
    tag(bucket, direction)                      # never shifts p, never vetoes, never fails closed
    # 5. Live state (only with Blaine-approved in-game legs; UNMODELED per LIVE_LEG_STATUS.md)
    if in_play:
        if last_play_age_s > 120 or score_mismatch: tag LIVE_STALE
        else: tag pen_z bucket and pp_active
    # 6. Write shadow row; ticket rules unchanged (Protected Picks on; *PROT on every YES prop;
    #    switch player/game rather than a tighter rung when a safer rung is capped)
```

### Exact feature definitions

| Field | Definition |
|---|---|
| `crew_z` | CLA-246 `ref_z`: the mean of the two referees' shrunk power-play-per-60 ratings (K = 100, season carry 0.6), centred and scaled on rated games of the current season strictly before the slate date, from the latest snapshot dated before the slate. |
| `crew_bucket` | HIGH if z ≥ 1.0; LOW if z ≤ −1.0; MID otherwise. MISSING if there is no pregame crew, the identity is post-game, either referee has < 25 rated games, or a name does not resolve after NFKD + alphanumeric normalisation + alias table. STALE if fetched > 18 h before evaluation or the rating snapshot is dated on or after the slate. |
| `crew_direction` | HIGH = tailwind for YES game/team-total Overs, headwind for NO Over tails; LOW the reverse; spreads `n/a`. |
| `open_to_now_mean_move` | Poisson-implied mean from the devigged 5M over/under price at the current line, minus the same at the earliest snapshot of the day. |
| `steam_pp_against` | 100 × (p_open − p_now) for the leg's side at the leg's rung, after converting a line change through the implied mean (CLA-113 trap). |
| `steam_fresh` | 5M snapshot age ≤ 10 min, and not computed across the puck-drop boundary (pool rows with `phase: live` are post-start). |
| `injury_requote_pending` | A goalie change or a 15+ minute skater going Out on either team, with an ESPN or official stamp under 20 min old. |
| `live_pen_z` | Periods 1–3 with el ≥ 600 s: (penalty plays with clock ≤ el − 6.33·el/3600) / sqrt(6.33·el/3600). Penalty plays as in the README (no fighting or misconduct-only plays). |
| `live_pp_active` | Count of penalty plays with el − 120 < clock ≤ el. |
| `live_tag` | LIVE_STALE if `last_play_age_s` > 120 or there is a score mismatch; else LIVE_PP_ACTIVE, LIVE_WHISTLE_HIGH (≥ 1), LIVE_WHISTLE_LOW (≤ −1) or LIVE_NEUTRAL. |

### Shadow output schema `cla620.nhl_whistle_live.leg.v1` (one JSONL row per leg evaluation)

```
{schema, leg_id, ticker, side: yes|no, sport: "NHL", market: TOTAL|TEAMTOTAL|SPREAD,
 leg_class: tail_total|team_total|spread|dabble, ts_utc, kalshi_mid, kalshi_ask, p_leg, p_shift: 0.0,
 crew_z, crew_bucket: HIGH|MID|LOW|MISSING|STALE, crew_direction: tailwind|headwind|neutral|n/a,
 steam_pp_against, steam_fresh: bool, open_to_now_mean_move,
 live_pen_z, live_pp_active, live_tag: PREGAME|LIVE_NEUTRAL|LIVE_PP_ACTIVE|LIVE_WHISTLE_HIGH|LIVE_WHISTLE_LOW|LIVE_STALE,
 action: SHADOW_TAG_ONLY|REQUOTE|HOLD_REQUOTE, reasons: [str],
 # appended at grading:
 outcome: 0|1|null, pen_plays_actual, miss_cause: pp_shortfall|pp_excess|other|null}
```

Suggested path: `research/claude_architect/reports/CLA-620_scripts/shadow/<slate>.jsonl`, written by a research worker from pool files only (no orders, no RFQs). `miss_cause = pp_excess` when a NO Over leg misses and realised penalty plays exceed 6.33 + 2·sqrt(6.33) ≈ 11; `pp_shortfall` when a YES Over leg misses with fewer than 2.

---

## 5. Staleness checks (pre-bet audit)

1. **Frozen production crew index.** The crew numbers in `research/context/<date>.json` are stamped 12/8 and are not refreshed (CLA-341). Flag `index_age_days > 7` and treat any crew rule as STALE.
2. **Name aliasing.** Normalise with NFKD and strip punctuation. That fixes Frederick L’Ecuyer's typographic apostrophe; keep an alias for "T.J. Luxmore" → "Thomas John Luxmore". Without this, `check_nhl_referees` (`research/live_snipe/tail_total_boosters.py:899`) fails closed on 10 December games (CLA-246).
3. **Snapshot ordering.** Score a pregame crew with the latest rating snapshot dated before the slate, never the end state.
4. **Steam window.** Use 5M snapshots ≤ 10 min old. The guardian close capture starts only about 40 min before puck drop, so the day's first 5M snapshot (or the ESPN open) is the reference "open". A move from that reference is what the crew and news produced.
5. **Live state.** The state row must be ≤ 120 s old with no score mismatch. The quote must be joined to the state at `t − lag`, not to the nearest row after the quote.

---

## 6. Recommendation for the production NHL veto (Blaine's decision; not implemented)

This brief adds one line of evidence to CLA-612 §6.
- Vetoed games' DK totals were already shaded up (+0.039 goals vs −0.017 on kept games, 9 vs 36 games).
- The crew is priced into the close in general (§3.1).
- A veto applied after a re-quote therefore double-counts, and it removes booster supply for no measured accuracy.

The earlier evidence:
- NO Over 9.5 hit 93.3% on vetoed games vs 92.7% kept (3,042 games).
- In December, vetoed games lost 1 of 13 vs 5 of 64 kept.
- The theoretical bound is ≤ 0.4 pt.

Options in order of preference, each needing Blaine's yes:
- (a) downgrade the veto to a tag;
- (b) fail open on a missing crew;
- (c) at least fix the name normalisation.

None of these is a research promotion.

---

## 7. Promotion criteria and forward monitor

### 7.1 For any crew or whistle leg rule

A rule may leave shadow only if **all** of these hold:
1. It is registered in the multiple-testing ledger before its forward window opens. This brief adds **31 looks** to the whistle family, which now stands at roughly 180+ looks across 18 briefs.
2. It is forward-tested on data opened only after Blaine approves: ≥ 30 games and ≥ 150 first-observation legs. It must beat the **Kalshi mid** (not the ask) on Brier at **forward t ≥ 3.0** with game-clustered SE.
3. The effect is ≥ 1.0 pp of hit rate at the leg's price band, survives a step-1 cyclic-shift placebo, and has the same sign in every chronological fold.
4. It uses only pregame data we have (NHL has pregame crews; NCAAB does not, and NCAAB stays excluded).
5. Blaine sees it and says yes.

**Current status:** no candidate meets 2 or 3. Nothing in this brief is a candidate.

### 7.2 Market-absorption monitor (EE² second-order and self-compounding axes; zero Grok)

The one way this family could become useful is if the market **stops** pricing the crew. Register a monthly monitor:
- **M620-ABSORB:** the slope of DK open → close implied-mean move on pregame `crew_z`, alongside the slope of crew z on realised power-play opportunities per 60.
- **Healthy** (no action): the move slope is ≥ 50% of the mechanism slope (crew → penalties × 0.131).
- **Re-open trigger:** across ≥ 150 games the move slope falls under 25% of mechanism (|t| < 1) while the crew-to-power-play link holds (t ≥ 3). Only then would a pre-bet crew rule have leftover to capture, and it would still need §7.1.

Inputs:
- the daily ESPN grading summaries (already fetched);
- `research/context/<date>.json` crews;
- the jq programs in `CLA-620_scripts/README.md`.

It needs no database and no credentials.

---

## 8. Verdict, limits and family status

- **NHL crew + steam:** the sharp close absorbs the crew (mechanism-sized move, t 2.6; leftover t 0.3). **NHL live whistle:** null against the in-game Kalshi mid (15 games); the market-free mechanism is below 1 pp. Together with CLA-612 (NBA), both catalog rows (NBA-11, NHL-08) are closed for pre-bet, steam-integrated and live use.
- **Queue guidance:** queue no further referee or whistle briefs in any core sport. The exceptions are a readable NCAAB in-game Kalshi tape plus pregame NCAAB officials (with the NCAAB exclusion lifted by Blaine), or an M620-ABSORB re-open trigger.
- **Limits:**
  - 251 lined games in one season.
  - The ESPN open has no timestamp.
  - The live sample is 15 games on 3 dates, and only total rungs: there is no in-game NHL spread-by-whistle mechanism and no in-game prop tape.
  - Poisson conversions overstate the 10+ tail.
  - NFL, NCAAF and MLB whistle/umpire live integration was not re-tested. CLA-148 and CLA-527 found no persistence or usable link there, and the live state has no penalty fields for them.

Files in `CLA-620_scripts/`:
- `results.json`: every number above.
- `README.md`: programs, definitions and traps.
- `g620.jsonl`, `j620.jsonl`, `gp620.jsonl`, `l620.jsonl`.
- `nhl_whistle_live_gate.py`: prototype, not executed.
