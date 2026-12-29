# CLA-752: Cross-sport transfer of CLA-720 (teammate-Out leg rules), pass 2

**Run:** 2026-12-28, 09:08–09:35 PT, Worker 6. **Type:** research, spec and prototype. Nothing here is live.

**What I did not do:** edit production code, place a bet, send or accept an RFQ, open any SQLite database or `-wal`/`-shm` file, touch a daemon, commit, or push.

**Holdout:** I read no result for any game on or after December 27, 2026. Tracker legs come from `e645.jsonl`, which ends on Dec 26, and every extract filters `d <= "2026-12-26"` again. The NFL placed legs are filtered to `slate_date <= 2026-12-26`. The NCAAB absence table ends on Dec 23.

**Tooling:** `python3` is refused in this runner, so every number below comes from inline jq. The Python prototype `CLA-752_scripts/shadow_752.py` was written but **not executed** (§8).

**Evidence tags:** [M] measured here · [R] from a named earlier report · [P] proposed, not tested.

## Executive summary

CLA-720 tested two NBA ideas:
- **S690-2:** a YES-floor penalty for legs quoted 3–6 hours after a 20+ minute teammate was ruled Out. Its placed-leg replication failed.
- **R6:** a shadow cap of 1 YES floor per team when that team has a teammate Out.

This pass asks whether either idea transfers to the other five core sports. Outside NBA there are no time-stamped injury feeds on disk. So I test the strongest version available: **oracle absence**, meaning a regular who in fact did not play. If even that is null against the last pre-tip mid, a faster or better news feed cannot help.

1. **The S690-2 timing idea transfers nowhere.**
   - Only NBA has stamped injury events.
   - The NHL lineup captures are gzip files this runner cannot read.
   - ESPN's NHL injury lists are written after the game [R CLA-553].
   - NCAAB, NCAAF and MLB have no pregame injury source on disk.

   So the age window is **NOT_EVALUATED** outside NBA. It is not a PASS.
2. **The realised-absence version is null on NHL player legs** [M]. NHL points NO legs at 85c+, 755 legs in 78 games, scored against the last clean mid:
   - One regular teammate not dressed: **+1.3 pp** (t 0.59).
   - Two or more not dressed: **+2.6 pp** (t 0.79).
   - None absent: **−2.2 pp** (t −1.0).

   The sign is the opposite of a usage story, where absences should make NO ceilings miss more. The opponent mirror is just as large (+2.0, t 1.18), so the pattern is noise around a calibrated mid.
3. **R6's conditioning does not transfer** [M].
   - **NHL.** Same-team NO legs are coupled whether or not a teammate is absent: ρ 0.133 with an absence (79 clusters) against 0.105 without (77 clusters). This reproduces CLA-583's 0.12.
   - **NBA placed legs (new test).** Flagged teams show ρ 0.037 against −0.044 for the rest, and **0 of 29 flagged clusters had 2 or more misses**.

   So "cap only when a teammate is Out" has no support in any sport.
4. **A correction to R6's rationale** [M, algebra]. On an all-or-nothing parlay with the marginals held fixed, **positive correlation between same-direction legs raises P(all hit)**: P(A and B) = pA·pB + ρ·σA·σB. For two NHL NO legs at 0.90 with ρ 0.12, that is 0.8208 against 0.8100, or **+1.3% relative**. Kalshi charges about +2.0% fill markup per same-game leg [R CLA-548], so the two roughly cancel. A team cap therefore cannot be justified by P(win). It is defensible only as an exposure or variance control, and CLA-720 was wrong to call it costless on win probability.
5. **One new shadow lead, research only: S752-1 (NCAAB).** In NCAAB game totals at 85c+, a game where a regular averaging **30+ minutes did not play** ran **+4.7 pp toward the under** relative to the mid (392 legs, 68 games, t 1.88) [M].
   - The sign is the same in both halves: Dec 3–14 +5.0 (t 1.19), Dec 15–26 +4.3 (t 1.87).
   - A walk-forward 5c under tilt on the second half lowers Brier from 0.03963 to 0.03785 (183 legs, 32 games).
   - The gain is **entirely on the NO side**, which went 90 for 90. YES legs got slightly worse.
   - Absences under 30 minutes go the **other way** (−2.6, t −1.13), so the dose is not monotone.
   - **NCAAB legs are barred from live tickets.** S752-1 is a research flag and does not reach any Kalshi or Dabble decision.
6. **NFL, NCAAF and MLB cannot be tested yet** [M].
   - **NFL:** 187 unique placed player props, but only about 5 games, and the absence cell holds 1–2 games.
   - **NCAAF:** 49 placed legs (Dec 25–26).
   - **MLB:** no December legs.

   Each sport gets a test plan in §3.

**Verdict:** 0 promotions. This pass adds 26 ledger rows (about 79 looks), so the family now has about 186 looks. Holm then needs p < 0.00027 (|z| ≳ 3.6), and nothing here is close. The live leg rules for Kalshi 100x–1000x and Dabble 16 are unchanged.

---

## 1. What pass 2 adds

| Question | CLA-720 | CLA-752 (this pass) |
|---|---|---|
| Sports covered | NBA only. Other sports NOT_EVALUATED | All 6. Measured for NHL, NCAAB and NBA placed legs; NFL counted; NCAAF and MLB specified |
| News input | ESPN-stamped Out events, with ages | Oracle realised absence, defined per sport (§2), because stamped feeds are missing |
| R6 evidence | Tracker ρ 0.093 vs 0.026 (10 flagged clusters) | **Placed-leg** NBA ρ by Out status, plus NHL ρ by absence status |
| R6 rationale | "Costs no price" | Corrected: positive ρ helps P(all hit), so the cap is exposure control only (§5) |
| New leads | None | S752-1 NCAAB big-absence under tilt (shadow, research only) |

## 2. Analog definitions by sport

Everything is computed from box scores **before** the game being scored. Absence is realised (the player did not appear), so it is an oracle upper bound on any pregame news feed.

| Sport | "Regular" | "Absent" | Source on disk (read-only) | Legs scored |
|---|---|---|---|---|
| NBA | 20+ min teammate (`b10`) | ESPN Out stamp, with age [R CLA-720] | `CLA-114_scripts/ev.jsonl`, `CLA-690_scripts/placed690.json` | Tracker YES floors; placed legs vs ask |
| NHL | Dressed in **all** of the team's previous 5 boxes (at least 3 prior) | Not in this game's dressed list | `CLA-556_scripts/nhl_dressed.jsonl` (307 ESPN boxes) | Tracker `KXNHLPTS` legs (1,670 joined, 1,603 NO) |
| NCAAB | At least 3 of the last 5 games, averaging 25+ min in them (at least 3 prior) | No minutes in this game | `CLA-069_scripts/pbp_game_2027.jsonl` + `game_feats_2027.jsonl` (2,746 games, Nov 1–Dec 23) | Tracker total, spread and moneyline legs |
| NFL | At least 2 of the team's last 3 weeks, averaging 5+ carries plus targets | No row in this week | `data/_guardian_backfill/2026-12-26/nfl/nfl_week_2026.csv` (week 16 has 8 teams only) | Placed props from `research/loss_autopsy/legs_all.jsonl` vs ask |
| NCAAF | Same as NFL | Bowl opt-outs | `data/raw/cfb/summary/*.json` [R CLA-062] | 49 placed legs: not run |
| MLB | Lineup regular, 3+ PA per game | Scratch | Stats API schedules lack lineups [R CLA-063] | None in December |

**Look-ahead note.** Regular status uses earlier games only. Realised absence is known for certain only at tip or puck drop. A real feed would see only a subset of it, and later. A null here therefore bounds the feed version at null as well. A positive cell here does **not** imply a usable rule.

## 3. Per-sport transfer table

| Sport | Analog of S690-2 / R6 | Data availability | Expected effect on leg hit probability | Test plan |
|---|---|---|---|---|
| **NBA** | Teammate Out age window; team-Out cap | Stamped ESPN events, tracker and placed legs | **0 ± 3 pp** on YES floors. Placed S690-2 legs +4.8 vs ask [R CLA-720]. Placed ρ shows no excess (§5) | Forward per CLA-720 §11: 60 flagged placed legs in 20 games. Window frozen at [180, 360) |
| **NHL** | Regular skater scratched; same-team cap | Dressed boxes (oracle only). Lineup HTML is gzip and unreadable here; ESPN injuries are post-game | **0 ± 2 pp** on points NO (§4.1). The coupling (ρ ≈ 0.12) is unconditional | Need stamped lineup captures (Daily Faceoff or Rotowire, decoded outside this runner). Then score 85c+ NO legs by scratch age at the quote, with the opponent mirror. Tail-total boosters stay on the 2:30 PM PT goalie and injury check (standing order) |
| **NCAAB** | Regular absent → game total | Box scores only. No pregame injury feed | Oracle: **+4.7 pp toward the under** for 30+ min absences (§4.2) | Research only, since NCAAB is barred live. Forward: 60 big-absence games with t ≥ 3, the dose monotone, and the YES side agreeing |
| **NFL** | Skill teammate inactive → teammate props | Weekly stats (oracle). Placed legs cover about 5 games | Unmeasurable now (§4.4) | Use Wed–Fri injury reports plus inactives (about 90 min before kickoff) as stamps. Score *PROT YES floors against the protected mid [R CLA-283]. Needs 20+ flagged games, about 1.5 seasons of Kalshi props at the current volume |
| **NCAAF** | Bowl opt-outs → props and totals | 49 placed legs. Opt-outs priced [R CLA-531] | ≈ 0, because priced | Bowl-season shadow only. Too few legs for a test this year |
| **MLB** | Late lineup scratch → teammate props and totals | No lineups on disk. Off-season | ≈ 0, because lineups post 2–4 h before first pitch and books react | 2027 spring: capture lineup posts with stamps. Score K and total legs against the last mid by scratch age |

## 4. Measured results [M]

All residuals are **hit − reference**. The reference is the **last clean mid** for tracker legs: width ≤ 5c, bid ≥ 0.30, ask ≤ 0.99, mid = (ask + bid)/2. For placed legs it is the **ask**. Standard errors are clustered by game, with a G/(G − 1) correction.

### 4.1 NHL points legs (tracker, Dec 3–26)

| Set (clean) | n | Games | Hit | Mid | Residual pp (SE) | t | Brier |
|---|---:|---:|---:|---:|---|---:|---:|
| NO, 85c+, all | 755 | 78 | 89.4 | 89.8 | −0.4 (1.4) | −0.29 | 0.0941 |
| NO, 85c+, no teammate absent | 384 | 60 | 87.5 | 89.7 | −2.2 (2.2) | −1.00 | 0.1098 |
| NO, 85c+, 1 teammate absent | 296 | 51 | 91.2 | 89.9 | +1.3 (2.2) | +0.59 | 0.0791 |
| NO, 85c+, 2+ teammates absent | 75 | 16 | 92.0 | 89.4 | +2.6 (3.3) | +0.79 | 0.0731 |
| NO, 85c+, **opponent** absent (mirror) | 392 | 61 | 91.8 | 89.8 | +2.0 (1.7) | +1.18 | 0.0740 |
| NO, 85c+, opponent none absent | 363 | 60 | 86.8 | 89.8 | −3.0 (2.3) | −1.30 | 0.1159 |
| NO, all prices, teammate absent | 821 | 61 | 83.2 | 81.9 | +1.3 (1.9) | +0.68 | 0.1304 |
| NO, strike 2, teammate absent | 610 | 61 | 84.1 | 83.3 | +0.8 (2.1) | +0.38 | 0.1259 |
| NO, strike 2, none absent | 600 | 60 | 86.5 | 83.5 | +3.0 (2.1) | +1.43 | 0.1129 |

**Maya's read.**
- **The direction is wrong for a usage mechanism.** Absences should raise the remaining skaters' points and make NO ceilings miss more. Instead the absence cells hit more.
- **The mirror is as large as the teammate cell.** That points to game-level noise, not anything specific to teammates.
- **Absences are not rare in NHL.** About 47% of team-games have at least one, mostly healthy scratches, so there is no rare-event pocket to exploit.
- **Strike 2 does not change the picture.** The CLA-583 strike-2 lead (+2.5) sits in the no-absence half (+3.0). It is not an absence effect.

### 4.2 NCAAB game lines (tracker, Dec 3–23 games)

At 85c+ clean, all classes: 7,714 legs, 701 games, hit 92.4, mid 92.4, residual +0.1 (t 0.25), Brier 0.0681. The mid is calibrated [consistent with R CLA-545].

| Class, 85c+ | No absence: n / residual / t | Any regular absent: n (games) / residual / t |
|---|---|---|
| Total NO (under side) | 1,383 / +0.7 / 0.50 | 492 (163) / −0.2 / −0.08 |
| Total YES (over side) | 1,371 / −0.9 / −0.75 | 467 (164) / −1.0 / −0.43 |
| Spread NO | 2,557 / −0.1 / −0.14 | 827 (172) / +0.2 / 0.20 |
| Spread YES | 272 / +3.8 / 3.17 | 158 (64) / +2.2 / 1.29 |
| Moneyline YES | 129 / +2.2 / 1.29 | 58 (58) / −1.9 / −0.59 |

Bands of 70–85c are null as well: total +2.6 (t 1.24), spread +0.5, moneyline +7.9 (t 1.3, 33 games).

**"Any absence" transfers as null in NCAAB.** Spread YES with no absence (+3.8, t 3.17) is a baseline cell, not an absence effect. It is ledgered and not pursued, because NCAAB is barred live and spreads were already examined in CLA-572 (S572-2).

**S752-1: big-absence total direction.** Directional residual = (y − mid) × (+1 for NO, −1 for YES), so positive means the game went under the market.

| Total legs, 85c+ | n | Games | Misses | Directional residual pp (SE) | t | Dec 3–14 | Dec 15–26 |
|---|---:|---:|---:|---|---:|---|---|
| No absence | 2,754 | 498 | 253 | +0.8 (1.0) | 0.80 | +0.7 | +0.9 |
| Absent player < 30 min | 567 | 100 | 59 | −2.6 (2.3) | −1.13 | −2.0 | −3.3 |
| **Absent player ≥ 30 min (S752-1)** | **392** | **68** | **34** | **+4.7 (2.5)** | **1.88** | **+5.0 (t 1.19)** | **+4.3 (t 1.87)** |
| S752-1 at 70c+ | 611 | 70 | 74 | +5.2 (2.6) | 2.00 | +6.9 | +3.3 |

By side, 85c+ big absence, full window:
- NO: 199 legs, hit 96.0 vs mid 91.1, Brier 0.0422.
- YES: 193 legs, hit 86.5 vs mid 91.0, Brier 0.1162.

**Walk-forward offset (second half, Dec 15–26).** I applied a fixed under tilt δ to the mid (clipped to [0.50, 0.995]). δ was not fitted on this half: the first half showed +5.0.

| δ | n (games) | Brier, mid | Brier, tilted | NO side: hit / mid / Brier mid → tilted | YES side: hit / mid / Brier mid → tilted |
|---|---|---:|---:|---|---|
| 2.5c | 183 (32) | 0.03963 | 0.03812 | 100 / 90.2 / 0.0105 → 0.0062 | 92.5 / 91.4 / 0.0679 → 0.0690 |
| 5c | 183 (32) | 0.03963 | 0.03785 | same / → 0.0032 | same / → 0.0714 |

**Announcement check.** I compared mid drift from the first quote to the last, toward the under. It averaged +3.9c for big-absence legs and +3.5c with no absence. The drift is selection-driven, because the tracker logs legs as they rise into the band. Big-absence legs whose mid did **not** move toward the under ran +6.6 pp (214 legs). Those that moved ran +2.4 (178). That fits an "unannounced absence" story. But small absences that did not move ran −7.8, so the split is not clean. Descriptive only, with no SE.

**Maya's verdict on S752-1.**
- t 1.88 is a post-hoc threshold (30 min) on a post-hoc family.
- The dose is not monotone: small absences point the other way.
- In the second half the whole gain comes from one side: NO went 90 for 90 in 32 games, while YES hit **above** its mid (92.5 vs 91.4).
- The absence is an oracle, and NCAAB has no pregame injury feed for any live system to use.
- It is a shadow research flag. It cannot reach a live ticket.

### 4.3 NBA placed legs: R6 replication (new)

The data are 1,842 unique placed NBA legs (ticker plus side), Dec 1–21, scored against the ask. A team-game counts as flagged if any of its placed legs carries a teammate Out stamped before placement. I use one leg per player (highest ask) and clusters with at least 2 players.

| Set | Clusters | Pairs | ρ | Clusters with 2+ misses |
|---|---:|---:|---:|---:|
| YES 85c+, team has teammate Out | 29 | 114 | 0.037 | 0 |
| YES 85c+, no Out | 68 | 291 | −0.044 | 3 |
| Any side, team Out | 55 | 630 | −0.057 | 4 |
| Any side, no Out | 94 | 1,299 | −0.027 | 9 |

CLA-720's tracker figure (0.093 on 10 clusters) does not replicate on the legs the builder actually picks. **R6 fails its first replication.**

### 4.4 NFL placed props (oracle absence, vs ask)

- **Join.** 563 graded prop rows before the holdout. 365 joined to the weekly stats, because week 16 covers only 8 teams and 198 legs were dropped. After de-duplicating to unique ticker plus side, with the player present and an ask > 0, **187 legs in about 5 games** remain.
- **YES legs.**
  - No teammate absent: 43 legs, 4 games, 69.8 vs ask 83.5, −13.7 (t −0.79).
  - Teammate absent: 9 legs, 1 game, 9 of 9 hits.
- **NO legs.**
  - No absence: +1.7 (t 0.59).
  - Absence: +1.6 (t 0.57).
- **Status.** With 1–2 games per cell, this is **not evaluable**. The YES no-absence deficit is the known *PROT-under-96c and late-season floor effect [R CLA-105, CLA-296]. It is not about absences.

## 5. Ticket impact and the R6 correction

**Correlation algebra.** For two legs with fixed marginals p₁ and p₂ and correlation ρ, P(both hit) = p₁p₂ + ρ√(p₁(1 − p₁)p₂(1 − p₂)).

| Pair | ρ | P(both) independent | P(both) with ρ | Relative |
|---|---:|---:|---:|---:|
| NHL NO 0.90 + 0.90 (same team) | 0.12 | 0.8100 | 0.8208 | +1.3% |
| NBA YES 0.92 + 0.92 (same team, placed) | ≈ 0 | 0.8464 | 0.8464 | 0 |

**What this means for each format.**
- **Kalshi 100x–1000x.** A ticket pays only if every leg hits. Positive same-direction correlation helps P(win) for a given set of marginals. Kalshi's RFQ pricing charges for it, at about +2.0% fill markup per same-game leg [R CLA-548]. In NHL the two roughly cancel, and in NBA there is no correlation to sell. A team cap therefore cannot raise P(win). Its only legitimate role is to bound exposure to a single game shock, the variance of a wave, and the worst case of several tickets.
- **Dabble 16.** The same holds: correlation widens the spread of hit counts without moving the mean. Exactly-16 construction and the existing 2-per-game cap stay.
- **S752-1 dollar impact.** **$0 live.** NCAAB legs never reach a live ticket. On a hypothetical research ticket, a $2.50, 250x ticket holding one NCAAB under booster at 0.91 would gain about 0.05/0.91 ≈ +5% relative P(win) if the oracle effect were real and usable, which is about +$0.03 of expected gross. That is the upper bound.

## 6. Leg-selection rules (live behaviour unchanged)

| Rule | Status | Change from CLA-720 |
|---|---|---|
| R1. `p_leg` = clean last mid. *PROT YES at 96c+. Protected Picks always on. Core 6 only. No NCAAB legs live | In force | None |
| R2. No X or news input to p, rank, rung, count or $ stake | In force | Now stated for all 6 sports. The oracle version is null in NHL, NCAAB "any" and the NBA placed legs |
| R3. Place after each sport's injury, goalie or lineup check, and re-check at placement | In force | Per-sport timing: NBA latest report; NHL about 2:30 PM PT goalies; NFL inactives about 90 min before kickoff; MLB lineup post |
| R4. S690-2 flag (NBA) | Shadow log only | No other sport has stamps: NOT_EVALUATED |
| R5. One leg per player. Switch players, never rungs | In force | None |
| R6. Team-Out cap | **Demoted** from shadow lint to **exposure note** | The Out condition fails in NBA placed legs and NHL. The P(win) rationale is corrected (§5) |
| R6′ [P]. NHL same-team props ≥ 2 → lint `NHL_SAME_TEAM_PROPS_k` | Shadow lint | Unconditional coupling ρ ≈ 0.12. For exposure only; no P(win) claim |
| R8. Boosters: vetted independent extreme tail totals only | In force | S752-1 is a research flag on NCAAB totals and is not a booster input |

## 7. Shadow-output schema [P]

Path: `research/leg_rules_shadow/<slate_date>.jsonl`, one row per candidate leg. It extends CLA-720 §10.

| Field | Type | Meaning |
|---|---|---|
| `slate_date`, `ticket_label`, `kind` | string | `kalshi_100/_250/_500/_1000`, `dabble16`, `research` |
| `ticker`, `sport`, `side`, `market`, `game_id`, `team`, `player_key` | string | Leg identity |
| `mid`, `ask`, `width`, `is_prot` | number / bool | Price state |
| `route` | enum | `evaluated`, `oracle_only`, `no_absence_source`, `out_of_scope`, `in_play` |
| `n_abs_stamped` | int | Regular teammates absent with a stamp at or before `quote_utc` |
| `n_abs_oracle` | int | Same, from the post-game box (filled at grading) |
| `abs_max_usage` | number | Largest absent regular's usage (mpg, touches, PA) |
| `s690_2` | bool | NBA only, as in CLA-720 R4 |
| `s752_1`, `s752_1_dir` | string / int | NCAAB totals at 85c+ with an absent regular ≥ 30 mpg: `under_tilt`, ±1 |
| `lints` | array | `NCAAB_ON_LIVE_TICKET`, `NHL_SAME_TEAM_PROPS_k` |
| `prod_decision` | `UNCHANGED` | Always |
| `quote_utc`, `evaluated_utc` | int | For look-ahead audits |

**Post-mortem join.** After grading, add `y` and the residuals against `mid` and `ask`. Report the flagged and unflagged cells by sport, separately for tracker and placed legs, with game-clustered SEs.

## 8. Prototype

`CLA-752_scripts/shadow_752.py` (**not executed**; run `python3 -I <abs path>/shadow_752.py` first) contains:
- `clean_mid(leg)`: width ≤ 5c, bid ≥ 0.30, ask ≤ 0.99.
- `leg_shadow(leg, team_games)`: the per-sport regular thresholds (`REG_USAGE`) and the look-ahead guard, under which a stamped absence counts only if `stamp_utc ≤ quote_utc`. It also routes oracle-only cases and computes S690-2 (window frozen at [180, 360)) and S752-1.
- `ticket_lints(legs, rows)`: NCAAB-on-live-ticket and NHL same-team props.
- A 5-assert self-test.

The jq programs that produced every table are inline in `CLA-752_scripts/README.md`.

## 9. Promotion criteria

**S752-1 (NCAAB big-absence under tilt).** Research only. NCAAB stays barred live unless Blaine changes that order. Before it may even feed a research booster model:
1. **A pregame source.** A stamped NCAAB availability feed, scored on feed-visible absences only, not the oracle.
2. **Forward data.** At least 60 big-absence games on forward slates. A directional residual ≥ +3 pp with game-clustered t ≥ 3.0 against the last clean mid.
3. **Both sides agree.** The YES side shows a deficit of the same sign, at t ≥ 1 on its own.
4. **A monotone dose.** The 25–30 min band is no larger than the 30+ min band and has the same sign.
5. **Ledger and approval.** Holm across the full family in `multiple_testing_ledger.jsonl`, one untouched holdout, and Blaine's sign-off.

**NHL absence analogs.** Retired for points NO. Reopen only with stamped lineup captures, using the same criteria with a 60-game minimum.

**R6 / R6′.** No P(win) promotion path exists, by the algebra in §5. As an exposure rule it needs Blaine's decision on risk appetite, not a t-stat.

**NFL, NCAAF and MLB.** Test plans are in §3. The minimum is 20 flagged games per sport before any cell is read.

**Power.** At SE ≈ 2.5 × √(392/n), S752-1 needs n ≈ 1,550 legs (about 270 big-absence games) for t 3 at +4.7 pp. That is more than a full NCAAB season of tracker data at the current rate. Realistically it will stay a shadow flag.

## 10. Limits

- **Oracle absence is not a feature anyone can use pregame.** Nulls are informative, because they bound any feed. Positives are not.
- **The NHL "regular" definition has no TOI weighting.** A fourth-line scratch counts the same as a top-line injury, so a top-six-only effect could hide. There are no TOI or position columns in the dressed extract.
- **The NCAAB key joins on ESPN game id only.** Spread and moneyline legs are not attributed to a side, so those cells are game-level.
- **NFL week 16 covers 8 teams in the stats backfill**, so 198 Dec 25–26 legs were dropped. The NFL cells have 1–5 games.
- **Correlation estimates use the moment estimator from CLA-720 §7, with no CIs.** NBA placed clusters are small (29 flagged).
- **Python was not run.** Every statistic comes from jq.
- **Check values.** NHL ρ (all NO) 0.120 reproduces CLA-583's 0.12. NCAAB 85c+ panel hit 92.4 vs mid 92.4.

## 11. Files

All under `research/claude_architect/reports/`:

| Path | What |
|---|---|
| `cla-752_cross_sport_transfer_follow_through_on_report_cla_720_leg_se.md` | This report |
| `CLA-752_scripts/README.md` | Inputs, programs and check values |
| `CLA-752_scripts/ncaab_abs.jsonl` | 2,746 NCAAB games: regulars and absences per team, as of prior games |
| `CLA-752_scripts/ncaab_legs752.jsonl` | NCAAB tracker legs × game absences |
| `CLA-752_scripts/nhl_abs.jsonl` | 307 NHL games: regulars (dressed in all of the last 5) and absences |
| `CLA-752_scripts/nhl_legs752.jsonl` | 1,670 NHL points legs × team and opponent absences |
| `CLA-752_scripts/nfl_placed_raw.jsonl`, `nfl_legs752.jsonl` | NFL placed props, and the same props × weekly-stats absences (last line holds coverage) |
| `CLA-752_scripts/multiple_testing_ledger.jsonl` | 26 rows, 0 promoted |
| `CLA-752_scripts/shadow_752.py` | Shadow tagger prototype (not executed) |
