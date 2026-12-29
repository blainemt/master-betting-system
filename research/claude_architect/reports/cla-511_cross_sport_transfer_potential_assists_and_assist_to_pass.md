# CLA-511: Cross-sport transfer — potential assists and assist-to-pass %

Claude Architect, worker 7. Written December 28, 2026, 12:11–12:40 AM PT. Research only. No bets, RFQs, production edits, daemon restarts, commits or pushes. No SQLite database, `-wal`/`-shm` file or parquet file was opened, and `data/` was never scanned recursively. No result for a game on or after December 27, 2026 was used. The NHL play-by-play ends December 22, the NHL Kalshi legs end December 26, NFL rows stop at 2026 week 16, and NCAAB rows are filtered to `day < 2026-12-27`.

Source catalog row: `research/discovery/niche_micro_stats_catalog.md:57` (NBA-03). This is the fifth brief on NBA-03. The earlier four were all NBA-only:

- CLA-140: walk-forward validation.
- CLA-230: shadow prototype.
- CLA-325: leg-selection rules.
- CLA-419: post-mortem.

This brief asks whether the idea behind the stat carries over to the other five core sports.

Evidence tags:

- **[M]** = measured in this session by an inline `jq` program; bodies and golden values are in `CLA-511_scripts/README.md`.
- **[C]** = cited from an earlier report.
- **[P]** = proposal, not tested.

`python3` needed approval in this runner and was not used. The Python in §7 has **not been executed**.

---

## Executive summary

1. **The idea, sport-neutral.** A player's count stat (assists, points, receiving yards, team totals) splits into three parts:
   - **volume**: chances created (potential assists, team shots while he plays, targets);
   - **share**: how much of the team's output runs through him;
   - **conversion**: how often those chances finish (teammates' shooting %, yards per target).

   The catalog's hope was that conversion is luck, that it regresses, and that removing it gives a truer leg probability.
2. **In NBA the idea has failed four times [C].**
   - One game of assists is about 75% share, 17% on-floor volume and 10% teammate conversion.
   - The conversion-luck correction moves a 93% leg under one point.
   - Every walk-forward haircut made Brier worse.
   - The real losses came from reusing the same assists legs across tickets, not from the stat.
3. **NHL is the closest analog, measured here [M].** I used primary/secondary assists and team shooting % in the skater's games, from 600 games of play-by-play.
   - Team goals ÷ team shots in a skater's games is noise: split-half r = 0.16 across 529 skaters.
   - His share of team goals is stable: r = 0.77.
   - Primary assists (r 0.56) repeat only a little better than secondary assists (r 0.48).

   This is the same pattern as NBA: share is skill, conversion is luck. **None of it beats the price.** On 1,275 Kalshi NHL points NO legs priced 85%+ (Dec 3–26):
   - conversion luck T3 − T1: −1.2 ± 2.4 pp (z −0.5);
   - secondary-assist share: +2.5 ± 2.1 (z 1.2);
   - point share: −2.0 ± 3.7 (z −0.6).

   A walk-forward luck offset made test Brier worse (0.07848 → 0.07897, n 368).
4. **NFL shows the mirror case [M].** For WR/TE, the "assist" is the target and the "conversion" is yards per target. Conversion is partly skill, not luck:
   - Receivers in the top yards-per-target tercile gained 1.083× their volume-implied yards. The bottom tercile gained 0.866×.
   - But one-game yards per target barely persists (r 0.09), while targets persist strongly (r 0.53).
   - Adding conversion to volume lifts the correlation with next-game yards from 0.421 to 0.442. A plain 8-game yards mean gets 0.434.

   Nothing new for a 90%+ floor. Earlier receiving briefs (CLA-118, CLA-500) already cover this channel against the mid.
5. **NCAAB team totals [M].** Joint as-of three-point conversion luck correlates r = 0.035 with total minus the DraftKings close (1,234 games).
   - The top tercile went 15+ over the close in 19.9% of games. The bottom tercile did so in 13.9% (z ≈ 2.3). The sign was the same in November and December.
   - This is the wrong direction for "luck regresses". It fails the multiple-testing bar (about 48 looks, Holm z about 3.3).
   - NCAAB is excluded from live tickets anyway. **Logged as a research lead for the NO-Over tail-booster veto list only.**
6. **NCAAF and MLB.** Specification only.
   - Kalshi has no NCAAF player props.
   - The MLB analog is whiff/CSW as "potential strikeouts" and two-strike putaway as conversion. The MLB specialist's v2 features already use whiff/CSW. Their K model ties the Kalshi mid and never beats it [C]. The 2027 season has no data yet.
7. **Verdict.** The decomposition is real in every sport, but the market already prices the part that persists, and the part that is luck is too small to move a 90%+ leg.
   - No veto, haircut, stake change or Dabble change is proposed. **Stake change $0.**
   - What does transfer is the CLA-419 lesson: cap how often one player's count leg is reused across tickets, and switch players rather than tightening a rung.
   - One shadow-only schema (`cla511.conv_share.v1`) is specified so any later sport can log the three-part split without new design work.

Protected Picks stays on for every Kalshi parlay, and `*PROT` stays mandatory on every YES player prop. Dabble slips stay at exactly 16 legs. If a safer ceiling rung is at its exposure cap, switch players rather than drop to a tighter rung.

---

## 1. Verdict by sport

| Sport | Analog of potential assists (volume) / assist-to-pass (conversion) | Data on disk | Measured here | Expected effect on leg hit probability | Status |
|---|---|---|---|---|---|
| NBA | True potential assists and passes made (NBA Stats tracking). Twin: teammate attempts while on floor × prior share; conversion = teammate FG% | Twins only (CLA-140 `pg140.jsonl`); real tracking not on disk | [C] 4 briefs | < 1 pp on 90%+ assists floors; share collapse is the real miss mode and is not predictable pre-tip | **Closed.** No veto (CLA-419) |
| NHL | Team shots while the skater plays (volume), his share of team goals (share), team SH% in his games (conversion). Primary vs secondary assists as a skill/luck split | 600 games pbp (scorer, A1, A2), production v3 points pmf, 2,424 Kalshi points legs | [M] §3 | Conversion luck is noise (r 0.16) but already absent from the price: −1.2 ± 2.4 pp on NO 85%+ | **Null.** Shadow log only |
| NFL | Targets (volume), target share (share), yards per target / catch rate (conversion). QB: attempts × aDOT vs completion | `CLA-081_scripts/feat.jsonl` (13,424 WR/TE rows 2020–2026) | [M] §4 | Conversion partly skill (between players), noise within a player game to game; +0.02 r over volume | **Null for floors.** Covered by CLA-118/500 |
| NCAAB | Team assisted-make share (volume of created shots), team 3P% / eFG luck (conversion) → game total | `CLA-061_scripts/feat.jsonl` (2,233 games with as-of four factors, DK close) | [M] §5 | Tail lead +6.0 pp on 15+ overs in top tercile (z 2.3), wrong sign for "luck regresses" | **Lead, research only.** NCAAB excluded from live tickets |
| NCAAF | QB completion % over expected (conversion), pass attempts (volume), receiver target share | `CLA-500_scripts/cfb_rg.jsonl`, `CLA-498_scripts/cfb_pass.jsonl` | [C] | Completion % split-half 0.43 (most reliable of all sports) but Kalshi has no NCAAF player props | **Spec only** (game-total use) |
| MLB | Whiff%/CSW% and two-strike counts reached (volume of K chances), putaway % (conversion); batter: runners on base per PA (RBI chances) vs RBI conversion | Specialist backtests 2024–2026; no 2027 data | [C] | K model with whiff/CSW ties the Kalshi mid (Brier +0.0007 ± 0.0013 at 3–6 h) | **Spec only**, test at 2027 opening |

---

## 2. Why the idea should transfer (and why it mostly will not pay)

The NBA decomposition (CLA-140 [C]) is

```
assists = on_floor_teammate_attempts × share_of_teammate_makes_assisted_by_him × teammate_FG%
          (volume)                     (share)                                   (conversion)
```

In every sport the same identity holds with different nouns:

| Sport | Count | Volume | Share | Conversion |
|---|---|---|---|---|
| NBA | assists | teammate FGA on floor | assisted share of teammate makes | teammate FG% |
| NHL | points | team SOG in his games (on-ice not available) | (G + A1 + A2) / team goals | team goals / team SOG |
| NFL | receiving yards | team pass attempts | target share | yards per target |
| NCAAB | game total | possessions × FGA per possession | — | eFG%, 3P% |
| NCAAF | QB passing yards | attempts | — | completion %, yards per completion |
| MLB | pitcher Ks | batters faced × two-strike rate | — | putaway % |

The prior from four NBA briefs and three sibling cross-sport briefs (CLA-498, CLA-502, CLA-505 [C]) is "trait real and priced, response noise". The tests below check that prior sport by sport against the price, not against a box-score baseline.

---

## 3. NHL (measured)

### 3.1 Data

- 600 regular-season games through December 22, 2026: 3,763 non-shootout goals; 3,516 have a primary assist and 2,856 a secondary [M].
- 21,600 skater-games. Primary plus secondary assists from play-by-play equal the box assists on **all 21,600** rows [M].
- As-of window: the last 20 games dated strictly before the game, minimum 5.
- Production join: 12,383 skater-games (Oct 21–Dec 21) with the v3 points pmf from `data/predictions` (via CLA-068 `joined.jsonl`). The outcome agrees on every row.
- Kalshi join: 2,424 `KXNHLPTS` legs (CLA-340 `legs340.jsonl`, Dec 3–26).
  - 2,123 are joined to that game's exact strictly-prior window.
  - 301 (Dec 22–26, games not in the pbp) use the player's latest window, which is stale by up to four days.
  - The price probability `cp` is the CLA-340 mid.

### 3.2 Feature definitions (exact)

- `luck_z = (TG − 0.115·TS) / sqrt(0.115·TS)`. TG and TS are team goals and team SOG summed over the skater's last 20 prior games. 0.115 is the pooled league ratio.
- `a2f = A2 / (G + A1 + A2)`, where A2 is secondary assists in the window.
- `ipp = (G + A1 + A2) / TG`. This is a point-share proxy, not true on-ice IPP: shift charts are not on disk.
- Tercile cuts were fixed on production rows before December 1 and reused unchanged on the Kalshi legs:

| Feature | Cut 1 | Cut 2 |
|---|---|---|
| `luck_z` | −0.436 | 0.357 |
| `a2f` | 0.167 | 0.353 |
| `ipp` | 0.093 | 0.179 |

### 3.3 Reliability (split-half, odd vs even games, 529 skaters with 24+ games) [M]

| Rate | r |
|---|---|
| SOG per game | 0.815 |
| Point share of team goals (ipp) | 0.773 |
| Assist share of team goals | 0.658 |
| Goals per game | 0.590 |
| Primary assists per game | 0.559 |
| Secondary assists per game | 0.478 |
| **Team SH% in his games (conversion)** | **0.156** |

These are between-player correlations and include defencemen, which inflates every row equally. The order is what matters:

- Volume and share are traits.
- Team conversion in a skater's games is close to noise. This is the hockey version of the CLA-140 finding that teammate FG% is luck.
- Secondary assists are noisier than primary, but only by 0.08. This is less than the hockey-analytics folklore suggests, because a defenceman's role produces steady secondary assists.

### 3.4 Against the production points pmf [M]

Residual = hit − predicted, in percentage points. SE is clustered by date. All dates are Oct 21–Dec 21. The test-window cells are Dec 1–21.

| Feature | Tercile | 1+ pts n | 1+ pts hit / pred | res | NO on 2+ (all) res | NO on 2+ at P ≥ 0.85, Dec | 3+ pts YES, Dec res |
|---|---|---|---|---|---|---|---|
| luck_z | T1 (unlucky) | 4,053 | 34.3 / 32.4 | +2.0 ± 1.0 | −1.3 ± 0.7 | −0.7 ± 0.9 (n 1,124) | +0.2 ± 0.5 |
| | T2 | 3,965 | 36.9 / 34.1 | +2.7 ± 1.0 | −1.3 ± 0.5 | −1.5 ± 0.9 | +0.8 ± 0.6 |
| | T3 (lucky) | 4,365 | 37.3 / 34.8 | +2.5 ± 1.0 | −1.6 ± 0.6 | −1.3 ± 0.7 (n 1,303) | +0.8 ± 0.4 |
| a2f | T1 | 3,616 | 33.8 / 31.9 | +1.9 ± 0.8 | −1.4 ± 0.4 | −1.5 ± 0.4 | +0.4 ± 0.3 |
| | T2 | 4,332 | 41.7 / 38.4 | +3.3 ± 0.9 | −2.1 ± 0.6 | −1.6 ± 0.9 | +1.3 ± 0.4 |
| | T3 | 4,026 | 34.5 / 32.5 | +2.0 ± 0.8 | −0.7 ± 0.5 | −0.4 ± 0.6 | +0.1 ± 0.2 |
| ipp | T1 | 4,087 | 21.8 / 20.5 | +1.3 ± 0.8 | −0.6 ± 0.3 | −1.5 ± 0.5 | +0.4 ± 0.2 |
| | T2 | 4,165 | 33.5 / 31.3 | +2.2 ± 0.9 | −1.0 ± 0.5 | −0.7 ± 0.8 | +0.4 ± 0.2 |
| | T3 | 4,131 | 53.2 / 49.5 | +3.7 ± 0.9 | −2.6 ± 0.8 | −1.4 ± 1.4 | +1.1 ± 0.5 |

Read:

- The production pmf under-predicts points by 2–3 pp everywhere. That is a level bug in production, already known from CLA-068 [C], not a conversion effect.
- Under the "luck regresses" hypothesis, lucky skaters (luck T3) should under-perform their prediction. They over-perform it by the same amount as unlucky ones. **No regression gradient.**
- The ipp gradient on 1+ points (+3.7 vs +1.3) scales with the predicted level. On the December high-confidence NO cell it vanishes (−1.4 vs −1.5).

### 3.5 Against the Kalshi price (the decisive test) [M]

Kalshi NHL points legs by side and rung, as joined:

| Leg | n | Hit | Mean `cp` |
|---|---|---|---|
| NO 1+ | 354 | 67.8% | 71.9% |
| NO 2+ | 1,730 | 85.1% | 85.3% |
| NO 3+ | 278 | 88.1% | 91.4% |
| YES 1+ | 61 | 73.8% | 72.8% |

NO legs priced 85%+ (n 1,275) by tercile (hit / cp / residual ± date-clustered SE):

| Feature | T1 | T2 | T3 | T3 − T1 (game-clustered) | First half (Dec 3–14) T3 − T1 | Second half (Dec 15–26) T3 − T1 |
|---|---|---|---|---|---|---|
| luck_z | 90.2 / 90.7 / −0.5 ± 1.3 (n 387) | 89.1 / 90.4 / −1.3 ± 1.0 (349) | 88.7 / 90.3 / −1.7 ± 1.4 (539) | **−1.2 ± 2.4, z −0.49** | +1.1 | −5.8 |
| a2f | 89.3 / 90.5 / −1.3 ± 1.7 (354) | 87.5 / 90.3 / −2.8 ± 1.5 (544) | 91.7 / 90.5 / +1.2 ± 1.4 (375) | **+2.5 ± 2.1, z 1.19** | +2.4 | +2.6 |
| ipp | 92.7 / 91.7 / +1.1 ± 3.0 (55) | 89.6 / 91.4 / −1.8 ± 1.5 (482) | 88.8 / 89.7 / −1.0 ± 1.2 (738) | **−2.0 ± 3.7, z −0.56** | −4.7 | +3.3 |

Read:

- **Conversion luck.** The hypothesis predicts a positive T3 − T1: lucky recent points inflate the price, so the NO should be cheap. The result is −1.2 ± 2.4 and flips sign between halves. Null.
- **Secondary-assist share.** This is the only cell with the same sign in both halves (+2.4, +2.6). It is not monotone (T2 is the worst tercile) and sits at z 1.2. Null at any honest bar.
- **Point share.** Null. The T1 cell has only 55 legs.
- **Walk-forward offset.** `logit(p) = logit(cp) + b·clip(luck_z, ±3)` was fitted on Dec 3–14 (n 907, b = +0.126) and tested on Dec 15–26 (n 368). Brier went from 0.07848 at the price to 0.07897 with the offset. **Worse.**
- **Overall.** The 85%+ NO points legs hit about 89.3% against a 90.5% mean price. This is the general −1 to −1.5 pp NO-side drift that CLA-340 and CLA-502 already logged [C]; it is not a conversion effect.

### 3.6 Right tail (breakouts)

3+ points YES against production, December: the lucky tercile ran +0.8 ± 0.4 pp against T1's +0.2 ± 0.5. Base rates are about 2%. This is a contrast of 0.6 pp on roughly 1,300 rows per cell, a z of about 1. Kalshi offers almost no NHL 3+ points YES legs, so nothing there can be bet anyway.

---

## 4. NFL (measured, receiving)

Source: `CLA-081_scripts/feat.jsonl`, 13,424 WR/TE player-games (2020 to 2026 week 16) [M].

- `tgt8` = mean targets over the last 8 games (at least 4 prior games).
- `ypt8` = (receiving yards + 156) / (targets + 20), shrunk to 7.8 yards per target.

| Quantity | r |
|---|---|
| tgt8 → next-game targets (volume persistence) | 0.527 |
| ypt8 → next-game yards per target (conversion persistence) | 0.089 |
| tgt8 × league ypt → next-game yards | 0.421 |
| tgt8 × ypt8 → next-game yards | 0.442 |
| 8-game yards mean → next-game yards | 0.434 |

Next-game yards ÷ (tgt8 × 7.92), by ypt8 tercile (cuts 7.30 / 8.31):

| Tercile | n | Mean tgt8 | Realised ÷ volume-implied |
|---|---|---|---|
| T1 | 4,474 | 5.40 | 0.866 |
| T2 | 4,475 | 5.79 | 0.957 |
| T3 | 4,475 | 6.09 | 1.083 |

Read: the NFL is the **mirror case**.

- In the NBA and NHL the "assister" depends on someone else's conversion, which is luck. In the NFL the receiver is the converter, and his conversion carries real between-player information (depth of target, YAC role): a 22% gap between terciles.
- Within a player, one game of yards per target is close to noise (r 0.09).
- Volume × shrunk conversion adds 0.02 r over volume alone and beats a plain 8-game mean by only 0.008. CLA-081 [C] already includes `eff` and `adot` in its rung model. CLA-118 and CLA-500 [C] found receiving conversion twins null against the mid.

Nothing here moves a `*PROT` receiving floor. RB rows were excluded: in CLA-081, `vol8`/`eff` for RBs are carries and yards per carry, and mixing positions gives r(vol8, next targets) = −0.009, a Simpson artifact.

QB analog (attempts × aDOT as potential yards, completion % as conversion): CLA-066 and CLA-498 [C] measured NFL completion %/CPOE split-half at 0.21. That is noise, the same as the NBA's teammate FG%. No new run.

---

## 5. NCAAB (measured, team totals)

Source: `CLA-061_scripts/feat.jsonl`, 1,234 games dated before December 27 where both teams have 5+ as-of games [M].

- `luck3` = Σ over both teams of (as-of 3P% − league) + (as-of 3P% allowed − league).
- Target: total minus the DraftKings close.

- r(luck3, total − close) = 0.035.

By tercile, with cuts from the full sample:

| Tercile | n | Mean (total − close) | 15+ over the close | 15+ under the close |
|---|---|---|---|---|
| T1 | 411 | −0.72 | 57 (13.9%) | 81 (19.7%) |
| T2 | 411 | +0.30 | 69 (16.8%) | 73 (17.8%) |
| T3 | 412 | +0.41 | 82 (19.9%) | 76 (18.4%) |

With cuts fixed on November and applied to both months:

| Month | T1 over-15 | T3 over-15 | T1 n | T3 n |
|---|---|---|---|---|
| Nov | 15.5% | 20.2% | 103 | 104 |
| Dec | 13.5% | 18.8% | 312 | 352 |

Read:

- The upper tail is fatter when both teams' recent three-point conversion has run hot: +6.0 pp, unclustered z ≈ 2.3, same sign in both months. The under tail is flat.
- This is the opposite of "conversion luck regresses and the close over-reacts". The close seems to under-react to three-point form in the right tail. Mean totals barely move (+1.1 points).
- It is one of about 48 looks in this brief, below the Holm bar (z ≈ 3.3), and NCAAB is excluded from live tickets.
- **Use:** research-only candidate veto for NO-Over extreme-tail boosters, so that we avoid selling the over tail in high-`luck3` games. Pre-registered in §8.

NBA team totals: CLA-140 [C] found team shooting luck and assist rate do not move NBA totals against the close (188 games). No new run.

---

## 6. NCAAF and MLB (specification only)

**NCAAF.**

- NCAAF completion % is the most reliable accuracy rate across sports: split-half 0.43 (CLA-498 [C]).
- As-of target share has R² 0.351 (CLA-504 [C]), and P(3+ targets) is only 87% for the top receiver.
- Kalshi lists no NCAAF player props, so the only use is game totals: passing-game conversion as a total-tail input.
- Test plan: as-of team completion % over expected (completion % minus a league-by-depth baseline) for both teams, against bowl/regular-season closing totals, using `CLA-062_scripts/gx.jsonl`. Pass if the 14+ over/under tail contrast holds at z ≥ 3 on 2025 and 2026 separately. Expected effect: under 1 pp on any 85%+ tail-total leg.

**MLB.**

- Volume = two-strike counts reached per batter faced (from whiff% and CSW%). Conversion = putaway % (K ÷ two-strike PA).
- The MLB specialist's v2 K model already contains whiff%, CSW% and rolling 3/5-start versions. It improved K log loss 1.2–1.6% per season, yet ties the Kalshi mid (Brier model − mid +0.0007 ± 0.0013 at 3–6 h; the blend never beats the mid out of sample) [C].
- Proposal [P]: when the 2027 season opens, compute putaway luck = (K − expected K from two-strike PAs × career putaway %) over the last 5 starts, shrunk at k = 150 two-strike PAs, and test it as an offset on K floor rungs priced 85%+ against the mid.
- Batter analog: RBI = runners on base per PA (volume) × driven-in rate (conversion), with the lineup slot fixing the volume. Expected effect: none at 85%+, because RBI floors are not offered that high.

---

## 7. Prototype: cross-sport three-part decomposition (shadow only) [P]

### 7.1 Feature definitions

For a player i, date D, window W = last N games strictly before D (NBA N = 20, NHL N = 20, NFL N = 8 weeks, MLB N = 5 starts):

| Field | NBA | NHL | NFL (WR/TE) | MLB (SP) |
|---|---|---|---|---|
| `vol` (per game) | teammate FGA while on floor | team SOG in his games | targets | two-strike PA |
| `share` | his assists ÷ teammate makes on floor | (G + A1 + A2) ÷ team goals | targets ÷ team attempts | — |
| `conv` | teammate FG% on floor | team goals ÷ team SOG | yards per target | K ÷ two-strike PA |
| `conv_lg` | league teammate FG% | 0.115 (2026-27 pooled) | 7.92 | league putaway % |
| `luck_z` | (makes − conv_lg·FGA)/sqrt(conv_lg(1−conv_lg)·FGA) | (TG − 0.115·TS)/sqrt(0.115·TS) | (yds − 7.92·tgt)/(sd_ypt·sqrt(tgt)) | (K − lg·PA2)/sqrt(lg(1−lg)·PA2) |
| `a2f` (NHL only) | — | A2 ÷ points | — | — |

Clip `luck_z` to ±3. A count corrected for conversion luck is `mu_adj = vol × share × (w·conv + (1 − w)·conv_lg)`, with `w = n_events / (n_events + k)`:

| Sport | k |
|---|---|
| NBA | 400 teammate FGA |
| NHL | 300 team SOG |
| NFL | 60 targets |
| MLB | 150 two-strike PA |

Flags (thresholds fixed in advance, shadow only):

- `CONV_HOT`: `luck_z ≥ +1.0`. `CONV_COLD`: `luck_z ≤ −1.0`.
- `SHARE_THIN` (NBA, NHL): share in the bottom tercile of the sport's December cuts. These are NHL ipp < 0.093 and the CLA-325 BARE class for NBA.
- `A2_HEAVY` (NHL): `a2f ≥ 0.353`.
- `TAIL3_HOT` (NCAAB games, research only): `luck3` in the top tercile of cuts fixed before the slate (December cuts −0.005 / 0.004).

### 7.2 Pseudocode / prototype Python (unexecuted)

```python
# cla511_conv_share.py — shadow-only, unexecuted in this runner. No bets, no RFQs, no live model edits.
import json, math
from dataclasses import dataclass, asdict

SCHEMA = "cla511.conv_share.v1"
K_SHRINK = {"NBA": 400, "NHL": 300, "NFL": 60, "MLB": 150}
CONV_LG = {"NHL": 0.115, "NFL": 7.92}   # NBA, MLB filled from the as-of league table

@dataclass
class Window:
    sport: str
    n_games: int
    vol_events: float    # teammate FGA / team SOG / targets / two-strike PA, summed
    made: float          # teammate makes / team goals / receiving yards / Ks, summed
    own_count: float     # assists / points / targets / -, summed
    team_count: float    # teammate makes / team goals / team attempts / -, summed
    a2: float = 0.0      # NHL secondary assists
    sd_unit: float = 0.0 # NFL per-target yards SD (about 9.5)

def luck_z(w: Window, lg: float) -> float:
    if w.vol_events <= 0:
        return 0.0
    if w.sport == "NFL":
        z = (w.made - lg * w.vol_events) / (w.sd_unit * math.sqrt(w.vol_events))
    elif w.sport == "NHL":
        z = (w.made - lg * w.vol_events) / math.sqrt(lg * w.vol_events)
    else:
        z = (w.made - lg * w.vol_events) / math.sqrt(lg * (1 - lg) * w.vol_events)
    return max(-3.0, min(3.0, z))

def decompose(w: Window, lg: float) -> dict:
    g = max(w.n_games, 1)
    vol = w.vol_events / g
    share = (w.own_count / w.team_count) if w.team_count > 0 else None
    conv = (w.made / w.vol_events) if w.vol_events > 0 else None
    k = K_SHRINK[w.sport]
    wt = w.vol_events / (w.vol_events + k)
    conv_adj = (wt * conv + (1 - wt) * lg) if conv is not None else lg
    return {"vol": vol, "share": share, "conv": conv, "conv_adj": conv_adj,
            "luck_z": luck_z(w, lg),
            "a2f": (w.a2 / w.own_count) if (w.sport == "NHL" and w.own_count > 0) else None}

def flags(d: dict, sport: str, share_cut: float | None) -> list[str]:
    out = []
    if d["luck_z"] >= 1.0: out.append("CONV_HOT")
    if d["luck_z"] <= -1.0: out.append("CONV_COLD")
    if share_cut is not None and d["share"] is not None and d["share"] < share_cut:
        out.append("SHARE_THIN")
    if sport == "NHL" and d["a2f"] is not None and d["a2f"] >= 0.353:
        out.append("A2_HEAVY")
    return out

def shadow_row(leg: dict, w: Window, lg: float, share_cut: float | None, built_utc: str) -> dict:
    d = decompose(w, lg)
    return {"schema": SCHEMA, "built_utc": built_utc, "slate_date": leg["slate_date"],
            "sport": w.sport, "ticker": leg["ticker"], "side": leg["side"], "rung": leg["rung"],
            "player_id": leg.get("player_id"), "price_mid": leg["mid"], "ask": leg.get("ask"),
            "window_games": w.n_games, "window_last_date": leg.get("window_last_date"),
            **{k: (round(v, 4) if isinstance(v, float) else v) for k, v in d.items()},
            "flags": flags(d, w.sport, share_cut),
            "action": "LOG_ONLY", "stake_change_usd": 0.0}
```

The executed reference for NHL is the `jq` chain P1–P3 plus the luck formula in `CLA-511_scripts/README.md`. A port must reproduce:

- the split-half golden values for P4;
- `b = 0.1256` with test Brier 0.07848 / 0.07897 for P9.

### 7.3 Shadow output schema `cla511.conv_share.v1` (JSONL, one row per offered leg)

| Field | Type | Notes |
|---|---|---|
| `schema` | str | `cla511.conv_share.v1` |
| `built_utc` | str | Must be before the earliest game start on the slate |
| `slate_date`, `sport`, `ticker`, `side`, `rung` | | Ticker date token is the seal key (CLA-396 trap) |
| `player_id` | str/int | ESPN or NHL id; join on the ticker token, not a letters-only name (accent trap, CLA-325) |
| `price_mid`, `ask` | float | Mid is the leg probability (CLA-274/184 rule) |
| `window_games`, `window_last_date` | int, str | Staleness: flag if `window_last_date` is more than 4 days before the slate (the pbp archive has holes, CLA-230) |
| `vol`, `share`, `conv`, `conv_adj`, `luck_z`, `a2f` | float | §7.1 |
| `flags` | list[str] | `CONV_HOT`, `CONV_COLD`, `SHARE_THIN`, `A2_HEAVY`, `TAIL3_HOT` |
| `action` | str | Always `LOG_ONLY` |
| `stake_change_usd` | float | Always 0.0 |

Post-mortem row (after settlement, written by a separate job, never before tip):

| Field | Meaning |
|---|---|
| `result` | 0/1 |
| `realised_vol`, `realised_share`, `realised_conv` | the three parts from the box |
| `miss_part` | Which part fell most below its as-of value. The CLA-140/419 split was share 22, minutes 9, team volume 8, one-off 6, other 2. |

---

## 8. Test plan and promotion criteria

**Forward test (shadow).** Start on the first slate after this report; do not use December 27+ results for research until the seal lifts.

1. **NHL `CONV_HOT` / `CONV_COLD` on Kalshi points NO legs at mid ≥ 0.85.**
   - About 53 legs a day, so a 2 pp contrast at t = 3 needs about 2,000 legs (about 40 slates).
   - Pre-registered contrast: HOT − COLD residual (hit − mid), game-clustered.
   - Sunset: March 15, 2027.
2. **NHL `A2_HEAVY`.** Same panel. This is the only same-sign-both-halves cell. Expected +2.5 pp; it needs t ≥ 3.0 forward.
3. **NCAAB `TAIL3_HOT`** (research only; no live use while NCAAB is excluded). 15+ over-close rate in the top `luck3` tercile vs the bottom tercile, on games after December 26 once unsealed. About 330 games per tercile give t = 3 at a 6 pp gap.
4. **MLB putaway luck.** First 30 days of the 2027 season, K floors at mid ≥ 0.85.
5. **NFL.** Nothing new to forward-test. CLA-118/500 cover it.

**Promotion bar.** All must hold before Blaine sees a proposal; nothing goes live without his sign-off:

- forward t ≥ 3.0 on the pre-registered contrast, game-clustered;
- same sign in both halves of the forward window;
- walk-forward Brier against the mid improves with a 95% interval that excludes zero;
- survives Holm across every version listed in the ledger below;
- for veto use, the leg hit-rate gain must survive replay on placed tickets (CLA-419 style), counting each leg once per ticket.
- One untouched holdout (the last 20% of forward dates) is opened only once.

---

## 9. Impact on the six priorities

| Priority | Effect |
|---|---|
| Protected star floors (`*PROT` YES) | None. Conversion luck does not move 90%+ floors in any sport. The binding risk stays share collapse and leg reuse (CLA-419). Keep `*PROT` YES at 96c+ per the standing research rule. |
| Right-tail breakouts | NHL 3+ points: about 0.6 pp contrast on a 2% base, not offered. NFL: conversion already in CLA-081. No action. |
| Independent extreme tail-total / spread boosters | NCAAB `TAIL3_HOT` is a research lead for vetoing NO-Over tails (z 2.3, not significant). NHL team conversion luck on totals was covered by CLA-500 [C]. |
| Dabble 16-leg accuracy | No change. Slips stay at exactly 16 legs. |
| Combo multiplier efficiency | No change. The useful transfer is CLA-419's: cap how many tickets one count leg can join across waves, and switch players when a safer rung is at its cap. |
| Pre-bet / post-mortem auditing | Add the `miss_part` post-mortem field (§7.3) so misses in any sport are labelled volume, share or conversion. |

---

## 10. Multiple-testing ledger (this brief)

Each row counts one look.

| Block | Looks |
|---|---|
| NHL split-half reliabilities | 7 |
| NHL production terciles (3 features × 4 regions) | 12 |
| NHL Kalshi terciles (3 features × 4 slices) | 12 |
| NHL contrasts | 3 |
| NHL offset | 1 |
| NFL correlations and tercile | 6 |
| NCAAB correlation, tercile, halves | 3 |
| **Total** | **44** (rounded up to about 48 with exploratory checks) |

The Holm threshold for the smallest p is about z 3.3. **No cell passes.** The largest effects are:

| Cell | z | Note |
|---|---|---|
| NCAAB tail | 2.3 | Unclustered |
| NHL a2f | 1.2 | |

---

## 11. Limits

- NHL `ipp` is a team-goal share, not on-ice IPP. Shift charts are not on disk (CLA-068 [C]).
- NHL legs from December 22–26 (301 legs) use a window that is up to four days stale.
- NBA true tracking (potential assists, passes made) is still not on disk. All NBA evidence uses twins.
- The NCAAB DraftKings close comes from ESPN summaries; it was not audited against a second book.
- Kalshi `cp` is the CLA-340 mid probability, not a fill price. A contrast against the ask would add about 1c to every NO residual.
- One season, one league-year for NHL/NCAAB; the NFL rows span 2020–2026.

## 12. Files

All under `research/claude_architect/reports/CLA-511_scripts/`. The README holds the programs, field definitions and golden values.

- `nhl_goals511.jsonl`, `nhl_pg511.jsonl`, `nhl_asof511.jsonl`, `nhl_prod511.jsonl`, `nhl_legs511.jsonl` (reusable: NHL primary/secondary assists per skater-game, strictly-prior 20-game windows, and production/Kalshi joins).
- `res_nhl_prod_terciles.jsonl`, `res_nhl_legs_terciles.jsonl`, `res_nhl_legs_contrasts.jsonl`, `res_nfl_volume_vs_conversion.json`, `res_ncaab_conv_luck_totals.json`, `res_ncaab_conv_luck_halves.json`.
