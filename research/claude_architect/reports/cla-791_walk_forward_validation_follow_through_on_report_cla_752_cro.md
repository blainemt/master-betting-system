# CLA-791: Walk-forward validation of CLA-752 (cross-sport transfer of CLA-720 teammate-Out leg rules), pass 3

**Run:** 2026-12-28, Worker 7. **Type:** research, spec and prototype. Nothing here is live.

**What I did not do:** edit production code, place a bet, send or accept an RFQ, open any SQLite database or `-wal`/`-shm` file, touch a daemon, commit, or push.

**Holdout:** every extract filters game date ≤ 2026-12-26. NHL boxscores are filtered on `gameDate` first; NCAAB and NHL tracker legs come from CLA-752 extracts, which end on Dec 26 (NCAAB absences end Dec 23).
- **Disclosure:** while checking the schema I printed the header of one Dec 27 NHL boxscore (`2026020618.json`), which showed a final score. That game is excluded from every extract and computation. No other post-Dec 26 result was displayed.

**Tooling:** `python3` needed approval in this runner, so every number comes from inline jq. `CLA-791_scripts/wf_791.py` mirrors the programs and was **not executed**.

**Evidence tags:** [M] measured here · [R] from a named earlier report · [P] proposed, not tested.

## Executive summary

CLA-752 left three things open:
- **S752-1**, a research-only NCAAB under tilt for games where a 30+ mpg regular sits out. It scored t 1.88 on a single split, with the threshold picked after looking.
- **The NHL absence null**, which counted a fourth-line scratch the same as a top-line injury.
- **NHL tail-total boosters**, which were never tested.

This pass runs a **chronological rolling-origin walk-forward**: each test date uses only earlier dates, the offset is shrunk, and for NCAAB the threshold is picked inside each fold. It also builds a **TOI-weighted NHL absence table** from 493 NHL API boxscores.

1. **S752-1 does not improve calibration out of sample** [M].
   - **Variant A** picks the threshold in each fold, and it chose 30 mpg on 14 of 16 dates. On 309 flagged legs in 55 games, Brier went from 0.08741 to 0.08726 (paired t 0.09), and **log loss got worse**, 0.3183 → 0.3327.
   - **Variant B** freezes the threshold at 30. On 352 legs in 60 games, Brier went 0.07512 → 0.07437 (t 0.53), and log loss again got worse, 0.2815 → 0.2899.
   - The directional residual is still there (+4.9 pp, t 1.92), but a probability tilt cannot capture it. The 95c+ bucket gets worse (t −1.23), because the few misses land on legs the tilt pushed toward 0.995.
2. **TOI-weighted NHL absences are null on points NO legs** [M].
   - With a top-6 forward or top-4 defenceman out: 137 legs in 32 games, −0.3 pp against the mid (t −0.08).
   - Walk-forward tilt for own-team top absence: **Brier worse**, 0.06274 → 0.06508 (t −1.77).
   - At 90–95c the tilt is **clearly harmful**: those legs hit 98.0% against a 92.1 mid (dB t −4.76, 20 games).
   - The opponent-absence tilt is the only cell that helps: 0.13471 → 0.13334 (t 1.41). That is far from 3.0, and it contradicts CLA-752's opponent cell (+2.0 with the dressed-all-5 definition).
3. **NHL tail totals: null, and the sign flips** [M].
   - Over 440 games, the rate of games with 10+ goals is 9.8% with no top regular absent, 8.8% with one and 6.2% with two or more.
   - The halves disagree. Oct 22–Nov 30 runs 11.2% (no absence) vs 5.0% (absence). Dec 1–26 runs 7.6% vs 12.4%.
   - The DraftKings close sample has 41 games: +0.69 goals over the line with one top absence vs −0.28 with none (t ≈ 1.2).
   - No booster veto or booster add follows.
4. **Calibration of the 90%+ legs tested here holds at the clean mid** [M]. The tilts do not help in any bucket: NHL NO 85c+ at 89.0 hit vs 89.8 mid, and NCAAB totals with no absence at −0.3 pp (t −0.26).

**Verdict: REJECT all three for promotion. 0 promotions.** This pass adds 10 ledger rows (48 looks), so the family is at about 234 looks. Holm then needs p < 0.00021 (|z| ≳ 3.7), and the best cell here is t 1.92.
- S752-1 stays a shadow research flag, and NCAAB stays barred from live tickets.
- The NHL absence analogs are **retired** for points NO and for tail totals until a stamped lineup feed exists.
- The live leg rules for Kalshi 100x–1000x (Protected Picks on, *PROT YES at 96c+) and Dabble 16 are unchanged.

---

## 1. What pass 3 adds

| Question | CLA-752 (pass 2) | CLA-791 (pass 3) |
|---|---|---|
| Validation | One split at Dec 15; threshold (30 mpg) and δ fixed after looking | Rolling origin over 16 NCAAB and 9 NHL test dates; threshold and offset estimated on earlier dates only |
| Scoring | Brier on the second half | Brier **and log loss**, paired game-clustered t on the Brier change, by side and price bucket |
| NHL absence | "Dressed in all of the last 5" with no TOI weight. About 47% of team-games flagged | **TOI-weighted**: top-6 F / top-4 D by prior mean TOI (18.5 min average for an absent top regular). 31% of team-games flagged |
| NHL tail totals | Not tested | 440-game tail rates by absence, plus 41 games against the DK close |
| Self-absent legs | Not removed | 11 legs where the leg's own player was absent are excluded |

## 2. Walk-forward design

- **Universe.** Tracker legs, clean last mid: width ≤ 5c, bid ≥ 0.30, ask ≤ 0.99, mid = (ask + bid)/2, mid ≥ 0.85.
  - NCAAB: total legs, Dec 3–23, 3,713 legs (2,852 on test dates).
  - NHL: `KXNHLPTS` NO legs, Dec 3–26, 648 legs after the join.
- **Folds.** Sort the tracker dates. The first 3 dates are warm-up only. For each later date D:
  1. Take every flagged leg with d < D. Compute the residual r (hit − mid, signed by direction) and the number of games G.
  2. Set offset = clamp(r · G/(G + 30), −0.05, +0.05). For NCAAB the tilt is forced to be ≥ 0 under variant A.
  3. Apply p′ = clip(mid + offset · dir, 0.50, 0.995) to the flagged legs on D. Unflagged legs keep p′ = mid.
- **NCAAB variant A.** Before step 1, choose T ∈ {25, 27.5, 30, 32.5, 35} mpg as the threshold with the highest prior t, among thresholds with at least 10 prior games. The tilt is on only if that t ≥ 1.
- **Direction.** NCAAB: dir = +1 for NO (under), −1 for YES (over). NHL: dir = +1 for every leg, since all are NO.
- **Metrics.** Hit, mean mid, mean p′, Brier(mid), Brier(p′), log loss, and a paired t on the per-leg Brier change, clustered by game with a G/(G − 1) correction. A positive `dB t` means the tilt helped.

## 3. NCAAB S752-1 walk-forward [M]

### 3.1 In-fold choices (variant A)

| Test date | Legs | Chosen T | Prior t | Tilt (c) | Flagged |
|---|---:|---:|---:|---:|---:|
| Dec 6 | 222 | 27.5 | 0.06 | 0 (off) | 0 |
| Dec 7 | 79 | 30 | 0.97 | 0 (off) | 0 |
| Dec 8 | 239 | 30 | 1.03 | 1.6 | 50 |
| Dec 9 | 185 | 30 | 1.27 | 1.8 | 13 |
| Dec 10 | 79 | 30 | 2.05 | 4.1 | 15 |
| Dec 11 | 72 | 27.5 | 1.13 | 2.5 | 5 |
| Dec 12 | 493 | 30 | 1.02 | 2.5 | 37 |
| Dec 13–19 (6 dates) | 781 | 30 | 1.18–1.22 | 2.6–2.8 | 57 |
| Dec 21 | 191 | 30 | 1.29 | 2.7 | 38 |
| Dec 22 | 452 | 30 | 1.25 | 2.4 | 82 |
| Dec 23 | 59 | 30 | 1.92 | 3.4 | 12 |

The threshold is stable at 30, so the post-hoc choice in CLA-752 was not the main problem. The prior t never reaches 2.1.

### 3.2 Scores on the walk-forward test legs

| Set | n | Games | Hit | Mid | p′ | Brier mid → p′ | dB t | Log loss mid → p′ |
|---|---:|---:|---:|---:|---:|---|---:|---|
| All test legs (A) | 2,852 | 514 | 90.7 | 90.9 | 90.9 | 0.08296 → 0.08295 | 0.09 | 0.3013 → 0.3028 |
| **A flagged** | **309** | **55** | 90.3 | 91.0 | 91.0 | **0.08741 → 0.08726** | **0.09** | **0.3183 → 0.3327** |
| A flagged, NO (under) | 156 | 52 | 93.6 | 90.9 | 93.4 | 0.06164 → 0.06186 | −0.08 | 0.2500 → 0.2812 |
| A flagged, YES (over) | 153 | 54 | 86.9 | 91.0 | 88.5 | 0.11367 → 0.11316 | 0.26 | 0.3879 → 0.3851 |
| A flagged, Dec 6–14 | 126 | 23 | 81.7 | 91.1 | 91.3 | 0.15679 → 0.15839 | −0.41 | 0.5175 → 0.5654 |
| A flagged, Dec 15–23 | 183 | 32 | 96.2 | 90.8 | 90.8 | 0.03963 → 0.03829 | 1.19 | 0.1812 → 0.1724 |
| **B flagged (T = 30)** | **352** | **60** | 91.8 | 91.1 | 91.1 | **0.07512 → 0.07437** | **0.53** | **0.2815 → 0.2899** |
| B flagged, NO | 179 | 57 | 96.6 | 91.1 | 93.3 | 0.03698 → 0.03598 | 0.47 | 0.1789 → 0.1977 |
| B flagged, YES | 173 | 60 | 86.7 | 91.0 | 88.8 | 0.11460 → 0.11409 | 0.28 | 0.3877 → 0.3853 |

### 3.3 Calibration by price bucket (A flagged)

| Mid bucket | n | Games | Hit | Mid | p′ | Brier mid → p′ | dB t |
|---|---:|---:|---:|---:|---:|---|---:|
| 85–90c | 106 | 48 | 86.8 | 87.4 | 87.8 | 0.11438 → 0.11327 | 0.46 |
| 90–95c | 166 | 54 | 92.2 | 92.0 | 91.8 | 0.07277 → 0.07177 | 0.76 |
| 95c+ | 37 | 21 | 91.9 | 96.3 | 96.7 | 0.07580 → 0.08221 | **−1.23** |

### 3.4 Directional residual on the test dates (no tilt)

Positive means the game went under the market.

| Class | n | Games | Misses | Residual pp (SE) | t |
|---|---:|---:|---:|---|---:|
| Big absence, T = 30 (Dec 6–23) | 352 | 60 | 29 | +4.9 (2.6) | 1.92 |
| Big, Dec 6–14 | 169 | 28 | 22 | +5.6 (4.8) | 1.17 |
| Big, Dec 15–23 | 183 | 32 | 7 | +4.3 (2.3) | 1.86 |
| Small (25–30 mpg) | 476 | 83 | 50 | −2.3 (2.6) | −0.86 |
| No absence | 2,024 | 371 | 186 | −0.3 (1.1) | −0.26 |

Big-absence under (NO) legs went 83 of 89 in the first half and 90 of 90 in the second.

**Maya's read.**
- **The residual and the scoring rule disagree.** A +4.9 pp directional edge should be worth about 2·δ·r ≈ 0.0025 of Brier at δ = 2.5c. The realised gain is 0.0008, and log loss worsens in every flagged NO cell. The misses are game-clustered: whole games go over and take out every NO leg in them. So a per-leg tilt pays more in its misses than it earns on its hits.
- **The first half fails.** With honest folds, Dec 6–14 flagged legs hit 81.7 against a 91.1 mid, and the tilt worsens Brier. All of the gain comes from Dec 15–23, the same window CLA-752 used to argue for it.
- **The 95c+ bucket is harmed**, which is exactly where a booster would sit.
- **The dose is still not monotone.** Small absences point the other way (−2.3).
- **Decision.** Reject promotion and keep the shadow flag. The power estimate from CLA-752 still holds: about 270 big-absence games are needed for t 3.

## 4. NHL TOI-weighted absences [M]

### 4.1 Feature definitions (exact)

- **Team-game skaters.** From `data/raw/nhl_box/<gid>.json`: `playerByGameStats.{home,away}Team.{forwards,defense}`.
  - Key = team abbrev + first initial + surname, uppercased, letters only. This matches the tracker `pk`, e.g. `BUFJDOAN`.
  - TOI is `mm:ss` converted to seconds.
- **Regular.** In at least 3 of the team's last 5 prior games. The team needs at least 3 prior games.
- **Top regular.** The top 6 forwards or top 4 defencemen among regulars, ranked by prior mean TOI.
- **Absent.** A regular not in this game's skater list. This is oracle, realised absence.
- **Features.**
  - `tt`: top regulars absent from the leg's team.
  - `ta`: all regulars absent from the leg's team.
  - `ttoi`: the absent regulars' prior TOI summed, in minutes.
  - `ot`: top regulars absent from the opponent.
  - `self`: the leg's own player is absent. Those legs are excluded.
- **Coverage.**
  - 890 team-games have enough history. 86% have at least one regular absent, but only **31% have a top regular absent**.
  - An absent top regular averaged **18.5 min** of TOI; all absent regulars averaged 13.4.
  - 1,451 of 1,670 tracker legs joined. 11 were self-absent.

### 4.2 Raw cells, points NO at 85c+ (Dec 3–26)

| Set | n | Games | Hit | Mid | Residual pp (SE) | t | Brier |
|---|---:|---:|---:|---:|---|---:|---:|
| All | 648 | 76 | 89.0 | 89.8 | −0.8 (1.6) | −0.48 | 0.0970 |
| No top teammate absent | 504 | 70 | 89.3 | 89.7 | −0.5 (1.8) | −0.26 | 0.0957 |
| 1 top teammate absent | 137 | 32 | 89.8 | 90.1 | −0.3 (3.9) | −0.08 | 0.0894 |
| 2+ top teammates absent | 7 | 2 | 57.1 | 89.1 | −32 (21) | −1.51 | 0.3370 |
| Absent teammate TOI ≥ 30 min | 109 | 26 | 89.0 | 90.2 | −1.2 (3.5) | −0.35 | 0.0975 |
| Opponent: no top absent | 446 | 67 | 90.8 | 89.8 | +1.0 (2.1) | 0.48 | 0.0836 |
| Opponent: 1+ top absent | 202 | 37 | 85.1 | 89.8 | −4.7 (2.4) | −1.97 | 0.1264 |

| Mid bucket | No top teammate absent: n / hit / mid / t | 1+ absent: n / hit / mid / t |
|---|---|---|
| 85–90c | 256 / 87.9 / 87.4 / 0.19 | 62 / 79.0 / 87.4 / −1.25 |
| 90–95c | 237 / 90.3 / 92.0 / −0.76 | 78 / 94.9 / 91.9 / +1.29 |
| 95c+ | 11 / 100 / 95.5 / (all hit) | 4 / 100 / 95.4 / (all hit) |

| Half | No top absent: n / residual / t | 1+ absent: n / residual / t |
|---|---|---|
| Dec 3–14 | 425 / −1.1 / −0.53 | 125 / −3.6 / −0.82 |
| Dec 15–26 | 79 / +2.9 / 0.93 | 19 / +9.8 / (5 games, all hit) |

The bucket signs flip (85–90 negative, 90–95 positive), and so do the halves. Weighting by TOI does not reveal a hidden top-six effect.

### 4.3 Walk-forward tilts (9 test dates, Dec 6–26)

Offsets estimated on earlier dates ran −1.0 to −2.8c for own-team top absence, every one of them negative, i.e. "NO legs miss more".

| Tilt | Flagged n | Games | Hit | Mid | p′ | Brier mid → p′ | dB t | Log loss mid → p′ |
|---|---:|---:|---:|---:|---:|---|---:|---|
| Own top absent | 88 | 22 | 93.2 | 90.1 | 88.2 | 0.06274 → 0.06508 | **−1.77** | 0.2435 → 0.2563 |
| Own top absent, 90c+ | 51 | 20 | 98.0 | 92.1 | 90.1 | 0.02295 → 0.02602 | **−4.76** | 0.1305 → 0.1491 |
| Own absent TOI ≥ 30 min | 84 | 19 | 91.7 | 90.0 | 89.0 | 0.07719 → 0.07811 | −1.78 | 0.2906 → 0.2949 |
| Opponent top absent | 127 | 25 | 84.3 | 90.2 | 88.5 | 0.13471 → 0.13334 | 1.41 | 0.4468 → 0.4402 |
| Opponent top absent, 90c+ | 67 | 22 | 88.1 | 92.3 | 90.7 | 0.10748 → 0.10721 | 0.26 | 0.3809 → 0.3785 |
| Unflagged (reference) | 188 | 22 | 94.7 | 89.5 | 89.5 | 0.05467 (unchanged) | — | 0.2315 |

**Maya's read.**
- **The own-team signal reversed out of sample.** At 90c+ the tilt is harmful at t −4.76. A veto built on it would have removed legs that went 50 for 51.
- **The opponent tilt is the only positive.** Its sign contradicts CLA-752's opponent cell under the other regular definition (+2.0, t 1.18). Two definitions with opposite signs mean noise, not a mechanism.
- **Decision.** Retire the NHL absence analogs for points NO.

## 5. NHL tail-total boosters [M]

The booster in question is NHL NO Over 9.5, which hits when the game has 9 goals or fewer. Top absences are combined across both teams, and both teams need at least 3 prior games.

| Set | Games | Mean goals | P(≥ 8) % | Games ≥ 10 | P(≥ 10) % |
|---|---:|---:|---:|---:|---:|
| All, Oct 22–Dec 26 | 440 | 6.38 | 26.6 | 39 | 8.9 |
| 0 top absent | 204 | 6.31 | 26.5 | 20 | 9.8 |
| 1 top absent | 171 | 6.54 | 26.9 | 15 | 8.8 |
| 2+ top absent | 65 | 6.15 | 26.2 | 4 | 6.2 |
| Any top D absent | 124 | 6.56 | 28.2 | 12 | 9.7 |
| Any top F absent | 153 | 6.27 | 24.8 | 9 | 5.9 |
| Oct 22–Nov 30: 0 / 1+ absent | 125 / 139 | 6.54 / 6.24 | 31.2 / 25.2 | 14 / 7 | 11.2 / 5.0 |
| Dec 1–26: 0 / 1+ absent | 79 / 97 | 5.96 / 6.71 | 19.0 / 28.9 | 6 / 12 | 7.6 / 12.4 |

Against the DK close (last capture before puck drop, Dec 4–11, 41 games):
- Goals minus line: −0.28 with no top absent (18 games), +0.69 with one (21), +2.0 with two or more (2).
- With a top defenceman absent: +1.14 (11 games). The SD is 2.6 goals, so the 0-vs-1 difference has t ≈ 1.2.

**Read.** The tail rate moves opposite ways in the two halves, the 440-game dose runs the wrong way for "absences mean more goals", and the priced sample is 41 games. Absences are null as a booster veto or add. The standing order (goalie and injury check around 2:30 PM PT, then filters on goalies, xG and referees) is unchanged.

## 6. Other sports

| Sport | Status after pass 3 | Why |
|---|---|---|
| NBA | No new test. CLA-720 already ran a date-by-date walk-forward of S690-2 (`CLA-720_scripts/wf720_out.json`), and CLA-752 showed R6 fails on placed legs | Repeating it would add looks without new data |
| NFL | NOT_EVALUABLE | 187 placed props in about 5 games [R CLA-752 §4.4]. A walk-forward needs at least 20 flagged games |
| NCAAF | NOT_EVALUABLE | 49 placed legs; bowl opt-outs are priced [R CLA-531] |
| MLB | NOT_EVALUABLE | Off-season; no lineups on disk |

## 7. Impact on winning parlay legs and tickets

| Format / leg type | Effect of the tested rules | Dollar view |
|---|---|---|
| Kalshi *PROT YES star floors (NBA) | None tested here. Rules unchanged (*PROT at 96c+, Protected Picks on) | $0 |
| NHL points NO ceilings (not used live; standing order says no player NO ceiling traps) | An own-absence veto would have dropped legs that hit 93.2% (98.0% at 90c+) | Negative if adopted |
| NHL NO Over 9.5 tail-total booster | No absence signal (§5) | $0 |
| NCAAB under boosters | Barred live. The walk-forward tilt gives no Brier or log-loss gain | $0 live. The research ceiling from CLA-752 (+$0.03 on a $2.50 250x ticket) now looks optimistic |
| Dabble 16 | No change. A per-leg tilt of about ±2.5c on a few legs moves a 16-leg slate's expected hit count by under 0.1 leg | $0 |
| Pre-bet audit / post-mortem | Add the oracle TOI-absence fields to post-mortems (§8) so the forward sample grows | Logging only |

**Correlation note** [R CLA-752 §5]. With fixed marginals, positive same-team correlation raises P(all hit). Section 4's game-clustered misses are the same phenomenon seen from the scoring rule: they make a per-leg tilt costly. They are not a reason to cap legs for P(win).

## 8. Shadow-output schema extension [P]

This extends CLA-752 §7, appended to `research/leg_rules_shadow/<slate_date>.jsonl`. Every row has `prod_decision` = `UNCHANGED`.

| Field | Type | Definition |
|---|---|---|
| `nhl_top_abs_own` | int | Top-6 F / top-4 D regulars absent from the leg's team. Stamped version: lineup capture at or before `quote_utc`. Oracle version: filled at grading |
| `nhl_top_abs_opp` | int | Same, for the opponent |
| `nhl_abs_toi_own_min` | number | Absent regulars' prior mean TOI, summed, in minutes |
| `nhl_abs_source` | enum | `stamped_lineup`, `oracle_box` |
| `s752_1_wf_tilt` | number | NCAAB only: the variant-B offset in force on the slate date (research) |
| `s791_flags` | array | `NHL_OWN_TOP_ABS`, `NHL_OPP_TOP_ABS` (log only) |
| `self_absent` | bool | The leg's own player did not dress. Drop the leg from all scoring |

**Post-mortem job (daily, zero Grok).**
1. Grade the legs and fill the oracle fields.
2. Append a walk-forward row per flag to `CLA-791_scripts/wf_*`: date, n, games, Brier mid vs p′, log loss.
3. Raise an alert only if the cumulative paired dB t reaches 3.0 **and** log loss improves.

## 9. Prototype

`CLA-791_scripts/wf_791.py` (not executed; run `python3 -I <abs path>/wf_791.py --selftest` first):
- `nhl_absences(team_games)`: the §4.1 features, using prior games only, with a holdout assert.
- `walk_forward(legs, flag, direction)`: rolling origin with shrinkage K = 30 and a ±5c cap.
- `score(rows)`: Brier, log loss, and the paired game-clustered dB t.
- `shadow_row(...)`: the §8 fields.
- A self-test with 4 asserts.

Pseudocode for the evaluator, as run in jq:

```
for D in sorted(dates)[3:]:
    P = [l for l in legs if l.d < D and flag(l)]
    r, G = clustered_mean((l.y - l.m) * dir(l) for l in P)
    off = clamp(r * G / (G + 30), -0.05, 0.05)
    for l in legs on D: p' = clip(l.m + off * dir(l), 0.50, 0.995) if flag(l) else l.m
score(p' vs l.m): Brier, log loss, paired clustered t
```

## 10. Promotion criteria (unchanged in spirit, tightened)

A teammate-Out or absence feature may move from shadow to a research booster model only if **all** of these hold:
1. **A stamped pregame source.** Scoring uses only absences visible at `quote_utc`, never the oracle box.
2. **Forward walk-forward evidence.** On at least 60 flagged forward games after Dec 26, the paired Brier t is ≥ 3.0 **and log loss improves**. A directional residual alone is not enough; §3 shows it can be positive while the tilt loses.
3. **No harmful bucket.** No mid bucket (85–90, 90–95, 95+) has dB t ≤ −1.
4. **Both halves of the forward window have the same sign.**
5. **Ledger and approval.** Holm across the full family (about 234 looks now) in `multiple_testing_ledger.jsonl`, one untouched holdout, and Blaine's sign-off. NCAAB features additionally need Blaine to lift the NCAAB live bar.

## 11. Limits

- **Oracle absence.** The NHL and NCAAB absences are realised, not stamped. Nulls bound a feed version; positives do not transfer to one.
- **NHL tracker dates are thin.** There are 12 tracker dates and only 98 legs from Dec 15 on, so the second-half NHL cells cover 5–12 games.
- **NHL name key.** Team + initial + surname letters can collide, e.g. two players with the same initial and surname. The 86% join rate is the cost; misses are not biased toward absences.
- **NCAAB absences stop at Dec 23.** Dec 24–26 legs are not scored.
- **The DK close sample is 41 games.**
- **Statistics come from jq only.** Python was not run.
- **Check values.**
  - The NCAAB big-absence directional residual reproduces CLA-752's sign and size: +4.9 here vs +4.7 there; the windows differ because of the warm-up.
  - The NHL NO 85c+ all-leg residual is −0.8 here vs −0.4 in CLA-752; the joined subset differs.

## 12. Files

All under `research/claude_architect/reports/`:

| Path | What |
|---|---|
| `cla-791_walk_forward_validation_follow_through_on_report_cla_752_cro.md` | This report |
| `CLA-791_scripts/README.md` | Inputs, program shapes and traps |
| `CLA-791_scripts/nhl_tg.jsonl` | 986 NHL team-games with skater TOI (to Dec 26) |
| `CLA-791_scripts/nhl_abs791.jsonl` | TOI-weighted regulars and absences |
| `CLA-791_scripts/nhl_legs791.jsonl` | 1,451 NHL points legs × own and opponent absences |
| `CLA-791_scripts/wf_nhl791.jsonl`, `wf_s752.jsonl` | Walk-forward test legs with offsets and adjusted p |
| `CLA-791_scripts/nhl_tot791.jsonl` | 41 NHL games × DK close total × absences |
| `CLA-791_scripts/multiple_testing_ledger.jsonl` | 10 rows, 48 looks, 0 promoted |
| `CLA-791_scripts/wf_791.py` | Prototype (not executed) |
