# CLA-612: Live and sharp-market integration of referee crew whistle rate

**Worker:** Claude Architect, Worker 5 · **Date:** 2026-12-28 PT · **Catalog rows:** NBA-11, NHL-08 (`research/discovery/niche_micro_stats_catalog.md`)
**Status:** research and shadow spec only. Nothing here changes live code, tickets or Dabble slips. The Dec 27 hard override (research only) applies.
**Engine:** inline `jq`; Python was not run. `CLA-612_scripts/crew_live_gate.py` is a prototype that has not been executed. No SQLite, parquet or `-wal`/`-shm` file was opened. Every input row is dated before 2026-12-27.

---

## 0. Answer first

1. **Crew whistle should not gate, boost or reprice any leg, before placement or in game.** This brief adds three new tests to the 16 earlier referee/umpire briefs. None of them finds a crew or whistle signal that beats the Kalshi mid or the DraftKings close.
   - **T1 (sharp absorption).** NBA crew z does not move the DraftKings total from open to close (t 1.2, 342 games) and does not predict total minus close (t 0.7).
   - **T3 (live).** In-game NBA whistle (FTA Poisson excess) does not beat the in-game Kalshi total mid. The slope is −0.028 per z (game-clustered t −1.84), the wrong sign, and the sign changes across the 3 dates and 20 games.
2. **One real but unusable finding: in NCAAB, the sharp market partly prices the crew.** Crew z (ESPN post-game officials, rated strictly as-of, controlled for team foul style) moves the DraftKings total by +0.27 points per unit (t 4.2, 1,566 games). It still leaves +0.99 points per unit in final minus close (t 2.5). That is about 1 pp of hit rate on a 90% tail total, and it halves after Dec 5 (t 1.3).
   - It cannot be used. NCAAB officials are not published before the game (none on disk), NCAAB is excluded from live tickets, and t is below 3.0.
3. **Timing.** Crews land about 10 AM PT, a median 6.0 h (NBA) and 5.5 h (NHL) before tip.
   - Because the crew carries no measurable leg value, **never delay a ticket to wait for the crew.** Place early after the injury check, as the standing orders say.
   - The only pre-placement actions that change what is placed come from **steam and injury news**: re-quote at the current mid, and hold about 20 minutes after a material Out. Crew data never shifts p.
4. **What to wire, in shadow only:**
   - the `cla612.crew_live.leg.v1` shadow row, to keep measuring forward;
   - the post-mortem `miss_cause` tags `ft_shortfall` / `pp_shortfall` (from CLA-427);
   - a staleness flag on the production crew index, which is stamped 12/8 and is not refreshed.
   - Production change to consider (Blaine's call): the BP-88 NHL referee veto has never shown support (CLA-148/246/341). It fails closed on two referees' games because of a name-matching bug, which costs booster supply for no accuracy.

---

## 1. Prior evidence this brief builds on (not re-derived)

| Brief | Finding (sample) |
|---|---|
| CLA-148 | NBA 90c+ legs walk-forward Brier: 0.06698 at the ask vs 0.06715 with a crew term (2,374 legs). NHL veto: NO Over 9.5 hit 93.3% vetoed vs 92.7% kept (3,042 games). |
| CLA-156 | NHL production legs: Brier 0.05384 vs 0.05392 with a crew term (17,789 OOS legs; all 8 leg types worse). |
| CLA-238 | NBA 90c+ legs: Brier 0.06535 at the mid vs 0.06544 with a crew term (1,832 OOS legs). The crew raises fouls by +0.90 per 48 per z, which is real but tiny. |
| CLA-246 | A crew term fitted on Dec 8–18 NHL NO legs made Dec 26 worse: 0.12126 → 0.12428 (279 legs). |
| CLA-341 | **Bound:** even a perfect NHL whistle forecast moves NO Over 9.5 by at most 0.4 pts for a HIGH crew. Crew bucket beat a pooled base rate by at most 0.0002 Brier (33 folds). |
| CLA-344 | NCAAB high expected whistle (team style) → NO Over tail lead, walk-forward z 2.4, shadow only. |
| CLA-427 | Only 42 of 1,155 placed NBA/NHL leg misses (3.6%) are whistle-consistent. |
| CLA-527 | NCAAB halftime whistle → second-half points +0.8 pts/SD (z 3.4), mechanism only. Never compared with a live mid. NBA/NFL/NCAAF null. |
| CLA-113 / CLA-114 | DraftKings moves of 2pp+ pass through about one for one; re-priced at the close, legs are calibrated. Kalshi props reprice 10–20 min after an ESPN Out stamp. Re-quote; never shift p. |

The new question for this brief: **does the crew add anything once (a) sharp steam and (b) live in-game state are known, and what should the timing and staleness rules be?**

---

## 2. Data and leakage controls

| Input | Rows | Window | Leakage note |
|---|---:|---|---|
| `CLA-427_scripts/gt.jsonl` (NBA crew z, season-centred, as-of) | 352 | 2026-10-20 → 12-25 | Ratings use strictly prior dates. Identity is the post-game crew; pregame equalled post-game in 59/60 NBA checks (CLA-148). |
| `CLA-113_scripts/games_nba.jsonl`, `games_ncaab.jsonl` (DK open/close/final) | 344 / 2,233 | same | The ESPN close is about 5 min before tip (CLA-113). |
| `CLA-238_scripts/crew_ncaab.jsonl` (`zw` as-of) | 2,727 | 2026-11-01 → 12-24 | **The NCAAB identity is post-game only.** No pregame officials exist, so any NCAAB result is mechanism evidence, not a feature. |
| `CLA-344_scripts/g344.jsonl` (team expected whistle `w`) | 1,730 | 11-09 → 12-23 | As-of team rates. |
| `CLA-238_scripts/pregame_crews.jsonl` (fetch time vs tip) | 613 | Dec 8–26 | — |
| `research/live_game/capture/2026-12-09..14.jsonl` + `CLA-075_scripts/kq_join.jsonl` | 4,971 states, 7,470 rungs | Dec 9–13 (20 NBA games) | State row ≤ 120 s before the quote. Only Q2–Q4 with 300 < sec_remaining < 2280, which excludes late intentional fouling and overtime. |

The Dec 27+ holdout was not opened. NHL open/close could not be tested: `games_nhl.jsonl` has open = close (`espn_last`) and uses ESPN ids, while the crew file uses NHL ids.

---

## 3. Results

### 3.1 T1: does the sharp market already price the crew? (pre-bet steam integration)

Regression of crew z on the DraftKings move (close − open), on final − close (what the crew adds over the close) and on final − open (what an early, stale placement is exposed to):

| Sport | n | z → move (pts/unit, t) | z → final − close (pts/unit, t) | z → final − open (pts/unit, t) |
|---|---:|---|---|---|
| NBA | 342 | +0.18, t 1.17 | +0.64, t 0.70 | +0.82, t 0.89 |
| NCAAB, raw (date-demeaned) | 1,566 | +0.24, t 3.81 | +0.92, t 2.31 | — |
| NCAAB, controlled for team style `w` | 1,566 | **+0.27, t 4.21** | +0.99, t 2.48 | +1.26, t 3.11 |
|  · conference games | 165 | +0.06, t 0.34 | | |
|  · non-conference games | 1,401 | +0.29, t 4.22 | | |
|  · before Dec 5 | 801 | | +1.36, t 2.29 | |
|  · Dec 5 onward | 765 | | +0.69, t 1.28 | |

My reading:
- **NBA:** no evidence the market moves on crew news, and no evidence it should.
  - The 95% upper bound on the over-close effect is about +2.4 pts per z. On a 90% total tail (residual SD 17.3) that is at most about 2.4 pp, and the point estimate is about 0.6 pp.
  - CLA-148/238 already showed this does not survive walk-forward on legs.
- **NCAAB:** crew z is a strong predictor of realised whistle (r 0.30, t 12.7), and the market absorbs about 21% of its total effect between open and close (0.27 / 1.26).
  - The absorption shows up only in non-conference games, which fits sharp money reacting to tip-day officiating or venue news. It could also be a venue or region confound: crews are assigned regionally.
  - What is left over the close (+0.99 pts per unit, ≈ +1.0 pp on a 90% tail with residual SD ~17.5) is the same size as the CLA-344 team-style lead. It decays over the season and never reaches t 3.0.
  - It is **not usable**: there is no pregame identity, the sport is excluded live, and the multiple-testing count is high.
- **Integration rule:** whatever crew information exists is already partly in the close. Re-quoting at the close captures it, and the leftover is below the 1-pp action floor in every testable sport. **Steam re-quote dominates; crew adds nothing on top of it.**

### 3.2 T2: timing of crew information

| Sport | Crews | Fetch hour PT (count) | Lead to tip, min (min / q25 / median / q75 / max) |
|---|---:|---|---|
| NBA | 89 | 08: 5, 10: 82, 15: 2 | 27 / 327 / 360 / 391 / 573 |
| NHL | 87 | 08: 15, 10: 62, 15: 10 | 53 / 324 / 330 / 453 / 603 |
| NCAAB | 437 slots | — | no officials on disk (`not_covered_ncaab`) |

- Crews are known about 5.5–6 h before tip. The standing order (pregame, early, after injury checks) can be met either before or after the crew posts.
- Since T1 shows crew information is worth ≤ 1 pp, **there is no reason to wait for it.**
- Injury news is the timing driver. The CLA-114 rules stand: material Outs reprice Kalshi props within 10–20 min, and our archive sees the item a median 21 min after the ESPN stamp.

### 3.3 T3: live in-game whistle vs the in-game Kalshi total mid (NBA)

Feature: `tx = (FTA_so_far − r·elapsed) / sqrt(r·elapsed)`, with r = 42.8 FTA per 48 combined (in-sample). `wx` is the same with fouls (38.6 per 48). The outcome residual is `y − mid` on each YES-Over rung.

| Feature | Rows | Games | Slope (residual per z) | Game-clustered SE | t |
|---|---:|---:|---:|---:|---:|
| `wx` fouls | 5,015 | 20 | −0.010 | 0.036 | −0.28 |
| `tx` FTA | 5,015 | 20 | −0.028 | 0.015 | −1.84 |

By date, the FTA slope is −0.010 (Dec 10, 9 games), −0.048 (Dec 12, 6) and +0.032 (Dec 13, 5). It changes sign.

First observation of each 85–97c side leg, by whistle direction relative to the leg (headwind = whistle running against the side):

| Bucket | Legs | Games | Hit % | Mid % | Ask % | Brier at mid |
|---|---:|---:|---:|---:|---:|---:|
| Headwind, FTA z ≥ 1 | 102 | 15 | 97.1 | 89.6 | 90.6 | 0.0357 |
| Neutral | 238 | 18 | 85.7 | 89.9 | 90.7 | 0.1214 |
| Tailwind, FTA z ≤ −1 | 82 | 13 | 96.3 | 90.0 | 90.8 | 0.0376 |
| **All** | **422** | **20** | **90.5** | **89.85** | 90.7 | **0.0844** |

My reading:
- The in-game mid is calibrated overall (90.5 hit vs 89.85 mid), matching CLA-075.
- The buckets are non-monotone: both extremes over-hit and the neutral bucket under-hits. That is a game-cluster pattern (a few neutral-whistle games with late runs), not a whistle effect.
- The live market appears to absorb the observable whistle fully. If anything it over-reacts slightly to free throws already shot (negative slope), but not significantly.
- **There is no in-game whistle rule for NBA.** The NCAAB halftime mechanism (CLA-527) stays untestable against a live mid: there is no readable NCAAB in-game Kalshi tape, NCAAB is excluded, and in-game placement is not approved.
- NHL in-game penalties are not in `live_state_v1`, so NHL is untestable live.

### 3.4 Impact by leg family

| Leg family | Crew pre-bet | Crew + steam | Live whistle | Action |
|---|---|---|---|---|
| Protected star floors (`*PROT` YES) | Foul-prone players under HIGH crews hit 94.4% (107 legs, CLA-148); no veto | No interaction | No in-game prop tape | None. The `*PROT` YES ≥ 96c rule matters about 100× more (CLA-296/518). |
| Right-tail breakouts | No support (CLA-238/427) | — | — | None |
| Tail-total boosters (NHL NO Over 9.5, NBA/NCAAB extremes) | NHL veto null (93.3 vs 92.7; ≤ 0.4-pt bound); NBA pace veto unsupported | NCAAB: market absorbs about 21% of the crew; leftover ≈ 1 pp, t 2.5, not usable | NBA null (T3) | Shadow tag only. Consider retiring or fixing the fail-closed NHL veto (§6). |
| Spreads | No mechanism | — | — | None |
| Dabble 16 | NHL slope +2.0 ± 2.4 pts per z (352 legs, CLA-341) | — | — | Last tie-break only, among candidates whose mids are within 1c; never a reason to drop a leg. Slip stays exactly 16. |
| Combo multiplier efficiency | Vetoes remove booster supply (3 of 11 NHL slates under 4 booster games) | — | — | Do not let crew data shrink the pool. If a safer rung is capped, switch player or game, never a tighter rung. |
| Pre-bet audit | Crew index staleness unflagged | — | — | Add a staleness flag (§5). |
| Post-mortem | 3.6% of misses whistle-consistent | — | Realised whistle wrong-way in 44.6% of misses vs 34.3% of hits | Wire `miss_cause` tags (`ft_shortfall`, `pp_shortfall`) for attribution only. |

---

## 4. Integration spec: order of checks before placement

The pseudocode below is reference logic; `crew_live_gate.py` implements it in shadow. Every step writes to the shadow row, and only steps 2–3 can change a ticket.

```
for leg in candidate_pool:                       # pregame unless Blaine approves in-game
    # 1. Price anchor
    p = min(model_p, kalshi_mid)                 # standing rule; quote width <= 5c (CLA-125)
    # 2. Injury news (dominant, CLA-114)
    if material_out_age_min < 20:  action = HOLD_REQUOTE   # wait for the Kalshi reprice
    # 3. Sharp steam (Odds API 5M, CLA-113)
    if snapshot_age_min > 10:      re-pull; treat as unknown
    elif p_open - p_now >= 2pp:    action = REQUOTE        # take the new mid; never shift p by hand
    # 4. Crew (tag only)
    bucket = crew_bucket(crew_z, fetched_at, snapshot_date < slate, rated_games >= 25)
    tag(bucket, direction)                       # never shifts p, never vetoes, never fails closed
    # 5. Live state (only if Blaine approves in-game legs)
    if in_play:
        if last_play_age_s > 120 or score_mismatch: tag LIVE_STALE
        tag(live_fta_z bucket)                   # UNMODELED per LIVE_LEG_STATUS.md
    # 6. Write shadow row; ticket rules unchanged (Protected Picks on, *PROT on every YES prop)
```

### Exact feature definitions

| Field | Definition |
|---|---|
| `crew_z` | Season-centred as-of crew whistle z (CLA-238 `zs`): the mean of members' shrunk prior-game whistle residuals (K = 100, carry 0.6 for NHL per CLA-156). It is centred and scaled on rated games of the current season strictly before the slate date, using the latest snapshot dated before the slate. |
| `crew_bucket` | HIGH if z ≥ 1.0; LOW if z ≤ −1.0; MID otherwise. MISSING if there are no refs, the source is post-game, or rated games < 25. STALE if fetched more than 18 h before evaluation or the snapshot is dated on or after the slate. |
| `crew_direction` | HIGH is a tailwind for YES floors, breakouts and Over tails, and a headwind for NO Over tails. LOW is the reverse. |
| `steam_pp_against` | 100 × (p_open − p_now) in leg-probability points, from the 5M feed. Totals and spreads convert price moves to an effective line first (CLA-113 trap). |
| `steam_fresh` | 5M snapshot age ≤ 10 min. |
| `injury_requote_pending` | A 20+ minute player on either team goes Out, and the ESPN or official stamp is under 20 min old. |
| `live_fta_z` | NBA only, periods 1–4, elapsed ≥ 600 s: (FTA − 42.8/2880 · elapsed) / sqrt(that). |
| `live_tag` | LIVE_STALE if last_play_age_s > 120 or there is a score mismatch; otherwise ±1.0 thresholds on `live_fta_z`. |

### Shadow output schema `cla612.crew_live.leg.v1` (one JSONL row per leg evaluation)

```
{schema, leg_id, ticker, side, sport, leg_class: prot_floor|right_tail|tail_total|spread|dabble,
 ts_utc, kalshi_mid, kalshi_ask, p_leg, crew_z, crew_bucket: HIGH|MID|LOW|MISSING|STALE,
 crew_direction: headwind|tailwind|neutral|n/a, steam_pp_against, steam_fresh: bool,
 injury_requote_pending: bool, live_fta_z, live_tag: PREGAME|LIVE_NEUTRAL|LIVE_WHISTLE_HIGH|LIVE_WHISTLE_LOW|LIVE_STALE,
 action: PASS|REQUOTE|HOLD_REQUOTE|SHADOW_TAG_ONLY, reasons: [str],
 # appended at grading:
 outcome: 0|1|null, realised_whistle_resid, miss_cause: ft_shortfall|pp_shortfall|other|null}
```

Suggested path: `research/claude_architect/reports/CLA-612_scripts/shadow/<slate>.jsonl`. A research worker would write it from pool files only, with no orders and no RFQs.

---

## 5. Staleness checks (pre-bet audit)

1. **The production crew index is frozen.** The `research/context/<date>.json` crew index is stamped 12/8 and is not refreshed daily (CLA-341). Flag `crew_index_age_days`; any crew-based rule must treat an index older than 7 days as STALE.
2. **Name aliasing.** "T.J. Luxmore" vs "Thomas John Luxmore", and Frederick L’Ecuyer's typographic apostrophe, leave the production index null. As a result `check_nhl_referees` fails closed on those games (10 December games, CLA-246). Normalise names with Unicode NFKD, strip punctuation, and keep an alias table.
3. **Snapshot ordering.** Score a pregame crew with the latest rating snapshot dated before the slate, never the end state (CLA-238).
4. **Steam freshness.** Use 5M snapshots no older than 10 min. Ignore moves computed across an in-play boundary: pool rows with `phase: live` carry post-start information (CLA-341).
5. **Live state.** Use a state row no older than 120 s and no score mismatch. Use the 45-second capture cadence with no gap over 2 min.

---

## 6. Recommendations for the production NHL veto (Blaine's decision; not implemented)

`tail_total_boosters.py:899 check_nhl_referees` vetoes high-penalty crews and fails closed when crew data is missing.

Evidence across four briefs:
- vetoed games 93.3% vs 92.7% kept (3,042 games);
- in December pregame crews, vetoed games lost 1 of 13 vs 5 of 64 kept, with 1 of 10 failing closed;
- a ≤ 0.4-pt theoretical bound;
- the veto leaves 3 of 11 slates with fewer than 4 booster games.

Options, in order of preference:
- **(a)** downgrade the veto to a tag;
- **(b)** keep it but fail open on a missing crew;
- **(c)** at minimum, fix the name normalisation.

None of these is a research promotion. Each reduces a supply cost that has no accuracy benefit behind it. It needs Blaine's yes.

---

## 7. Promotion criteria (for any future crew or whistle rule)

A rule may leave shadow only if **all** of these hold:
1. It is registered in the multiple-testing ledger before the forward window opens. This brief adds **21 looks** to the whistle family; the family total is now above 150.
2. Forward test on data opened only after Blaine's approval (Dec 27+ is sealed): ≥ 30 games and ≥ 150 first-observation legs (live: `LIVE_LEG_STATUS.md`), Brier lower than the Kalshi mid at **forward t ≥ 3.0**, with game-clustered standard errors.
3. The effect is ≥ 1.0 pp of hit rate at the leg's price band. It survives a cyclic-shift placebo (step 1) and a chronological split with the same sign in every fold.
4. It needs no pregame data we do not have. NCAAB would need pregame officials and Blaine lifting the NCAAB exclusion.
5. Blaine sees it and says yes.

**Current status:** no candidate meets criterion 2 or 3. The NCAAB crew-over-close residual (t 2.5, decaying) and the CLA-344 team-style NO Over lead (z 2.4) are the only items worth a passive forward tag.

---

## 8. Verdict and family status

- **Pre-bet crew:** closed (16 briefs). **Crew + steam:** the market already absorbs what little there is (NCAAB about 21%, NBA nothing to absorb). **Live whistle:** NBA null against the in-game mid on 20 games; NHL and NCAAB untestable.
- **Queue guidance:** do not queue further referee or whistle briefs in any core sport unless one of these appears: a readable NCAAB in-game Kalshi tape, pregame NCAAB officials, or a Blaine-approved in-game placement lane.
- **Limits:** live sample is 20 games on 3 dates; NCAAB identity is post-game; NHL open lines are unreadable; the NFL/NCAAF/MLB live whistle was not tested (no whistle fields in the live state, and MLB has no in-game capture). The CLA-148 note that NFL crew identity has no persistence (r −0.02) stands.

Files: `CLA-612_scripts/` — `results.json` (every number above), `README.md` (programs and traps), `st_nba.jsonl`, `live_nba_tot.jsonl`, `live_nba_feat.jsonl`, `crew_fetch_lead.jsonl`, `crew_live_gate.py` (prototype, not executed).
