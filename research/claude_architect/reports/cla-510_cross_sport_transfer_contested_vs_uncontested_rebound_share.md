# CLA-510 — Cross-Sport Transfer: Contested vs Uncontested Rebound Share (catalog NBA-02)

Claude Architect, December 28, 2026. **Research, spec and prototype only.** No bet, RFQ, production edit, daemon action, commit or push was made. No SQLite database or `-wal`/`-shm` file was opened. Every input row is dated **December 24, 2026 or earlier**, so the December 27+ holdout stays sealed. Scope is the six core sports only.

**Evidence labels:** **[M]** measured in this run (programs in `CLA-510_scripts/README.md`); **[C]** carried from an earlier report, read but not re-run; **[P]** proposed design choice; **[H]** untested hypothesis.

---

## Executive summary

1. **The player statistic does not transfer.** A player's own contested-rebound share has no reliable counterpart in NHL, NFL, NCAAF or MLB. In the NBA it was rejected four times (CLA-139, 229, 324, 418): the contested part of a player's share has a reliability of 0.28, and rebound legs miss on volume and minutes, not on rebound type [C]. Its nearest analogs are NFL contested targets (null four times, CLA-137/227/322/416) and NHL opponent shot-blocking (null four times, CLA-150/240/335/429) [C].
2. **The opponent side of the idea does transfer, at box-score level.** An opponent that crashes the offensive glass turns your easy defensive rebounds into contested ones. **New this run, on NCAAB (2,755 games, independent of every NBA panel):** players collected **10% fewer defensive rebounds** per minute against top-tercile offensive-rebounding opponents. The ratio ran 1.000 / 0.955 / 0.899 across terciles, −0.30 ± 0.035 rebounds per player-game. The drop appears in November and December separately, inside every opponent-DREB tercile, and against 161 different opponents [M]. The NBA box effect in CLA-139 was −5.7% [C].
3. **At the leg level the effect is small, because 90% floors sit on 1+ and 2+ rungs.** Synthetic NCAAB legs, cut points fitted on November and scored on December, top tercile minus bottom tercile:
   - 80% floors: −3.4 ± 0.9 points, clustered by date.
   - 90% floors: −1.3 ± 0.7.
   - 10% NO ceilings: +3.4 ± 0.8.
   - A per-tercile recalibration improved Brier by only 0.0000–0.0002. These comparisons are against an own-rate Poisson, **not against a market price** [M].
4. **There is no market test, and the one market test that exists failed.** NCAAB player rebounds legs are not on disk, and NCAAB stays off live tickets. On real NBA Kalshi legs, CLA-139's opponent-crash flag failed its holdout (+4.2 ± 5.2) [C].
   - **Verdict:** keep the opponent-contest flag as a **log-only shadow field**. Promote nothing.
5. **New side lead (NCAAB totals, shadow only).**
   - When both teams crash the glass, the closing total rises about 4 points, yet games finish 15 or more points over the close less often: **13.3% against 19.7%**, z about −2.5, same sign in both months and in both conference tiers [M].
   - Tracked Kalshi NO-Over tail legs in those games hit 94.2% against a 89.4% mid (+4.9 ± 1.6, 142 games). The pattern across terciles is not monotone [M].
   - NCAAB is excluded from live tickets, so this is research only.
6. **Standing rules are unchanged.**
   - Protected Picks on every Kalshi ticket, and `*PROT` on every YES player prop.
   - No player NO-ceiling legs.
   - When a safer rung is capped, switch to another player, never to a tighter rung.
   - Dabble slips have exactly 16 legs.
   - Stakes are in dollars. Ledger: **28 tests, 0 promotions**.

---

## 1. Verdict by sport

| Sport | Analog of "contested vs uncontested rebound share" | Data | Tested? | Result | Status |
|---|---|---|---|---|---|
| **NBA** | The statistic itself (tracking `PtMeasureType=Rebounding`), its play-by-play twin, and the opponent side: as-of opponent offensive-rebound rate (`opp_orb`) | Twin from ESPN play-by-play; the tracking fields are **not on disk** | 4 briefs [C] | Player share: null on asks, refits, the post-mortem and the mechanism test. Opponent flag: box −5.7%; real YES legs −10.0 ± 3.3 in-sample, **+4.2 ± 5.2 holdout** | **Closed as a selector.** `OPP_CRASH` logged at weight 0 |
| **NCAAB** | Opponent `opp_orb` on player DREB, and `opp_drb` on player OREB. No tracking or play-by-play contested split is on disk | ESPN box OREB/DREB, 61,123 player-games (CLA-509 extract) | **Yes, new** [M] | Mechanism strong: −10% DREB, z about 8.5, both months, survives a double sort. Synthetic floor and ceiling legs move 1–3 points. No market prices to test against | **Shadow field.** Off live tickets. Use it in any future NCAAB rebounds model |
| **NCAAB totals** | Combined as-of ORB rate of both teams | Box + DraftKings close + tracked Kalshi total legs | **Yes, new** [M] | Close+15 overs 13.3% vs 19.7% (z −2.5). Kalshi NO-Over tail +4.9 ± 1.6 in the top tercile, not monotone | **Shadow lead.** Research only |
| **NHL** | Contested shot attempts (opponent blocks; blocked share of attempts). Faceoffs are pure contests but have no market | NHL API play-by-play extracts (CLA-150) | 4 briefs [C] | Block index r 0.16 game to game; null at 90%+; the walk-forward fails; misses are own-team goal bursts | **Closed.** No re-test |
| **NFL** | Contested-target share (PFF `contested_targets`, FTN `is_contested_ball`). Opponent side: coverage forced-incompletion rate | PFF snapshot (leaks look-ahead), FTN, NGS | 4 briefs [C] | Null on 90%+ floors. 80% of receiving misses are target-volume misses; drops and contested catches cause about 4% | **Closed.** Tag only |
| **NCAAF** | Contested catches / pass break-ups; team "havoc" | No player charting on disk; Kalshi has no NCAAF player props | No | — | **Spec only, low priority** (§5.5) |
| **MLB** | Uncontested outcomes (K, BB, HR: no fielder involved) vs contested balls in play. Opponent side: team fielding (OAA/DRS) on BABIP-driven hits props | Off-season; per-PA tables not on the box | No | — | **Spec only** for 2027 (§5.6). Expected effect is small |

**Bottom line.** What transfers is a **physical mechanism**, not a selection edge. In both basketball leagues, opponent pressure on the glass measurably cuts a player's rebound rate. In every sport where a market price could be checked, the price already absorbs the comparable effect, or the effect fails forward. It belongs in model features and audit annotations, not in leg vetoes.

---

## 2. The idea, generalized

The catalog item (NBA-02, `research/discovery/niche_micro_stats_catalog.md:56`) defines uncontested rebounds ÷ total rebounds and contested ÷ total, from NBA Stats `leaguedashptstats`. The bet-relevant claims hidden in it are:

- **(A) Player-share claim.** A player whose rebounds are mostly uncontested is a stable floor bet. A player whose rebounds are mostly contested is more volatile and more matchup-dependent.
- **(B) Opponent-contest claim.** Tonight's contest rate depends on the opponent. A team that crashes the offensive glass raises the contested share of your defensive rebounds and lowers your count.

General form for any sport:

> For a counting stat *S* earned against an opponent (rebound, catch, shot on goal, ball in play), split each event into **contested** (an opponent could take it away) and **uncontested**.
> - Claim (A): the player's as-of contested share predicts dispersion or bias of *S* beyond the market.
> - Claim (B): the opponent's as-of contest pressure predicts *S* beyond the market.

| Sport | Event | Contested part | Uncontested part | Opponent pressure measure |
|---|---|---|---|---|
| NBA / NCAAB | rebound | OREB; DREB off paint misses or blocks; tracking "within 3.5 ft" [U] | DREB off perimeter or FT misses | opponent ORB rate (pressure on your DREB) and DRB rate (pressure on your OREB) |
| NFL | reception | contested target (defender at the catch point) | open / schemed target (screens, separation) | coverage forced-incompletion rate, PBUs per target |
| NCAAF | reception | same, but uncharted | same | team PBU / havoc rate (box) |
| NHL | shot on goal | attempt exposed to a block | unblocked attempt | opponent block rate (CLA-150) |
| MLB | hit | ball in play (fielder can convert to an out) | home run (and K/BB, no fielder) | team fielding (OAA/DRS) |

---

## 3. What earlier briefs established (not re-derived)

**NBA, four briefs on NBA-02** [C]
- CLA-139 (play-by-play twin):
  - Brier change with the twin is +0.0001 or worse in every class.
  - Odd-even reliability: offensive-rebound share 0.77, contested share of defensive rebounds **0.28**.
  - Opponent by-product: box rebounds ÷ expected 0.936 vs 0.993 against top-tercile `opp_orb` (≥ 0.2936), with dose-response across sextiles.
  - Real YES legs −10.0 ± 3.3 points against the ask, but **holdout +4.2 ± 5.2** on 63 flagged legs never examined.
- CLA-229 / CLA-324:
  - The share flags have no dose-response, and `OPP_CRASH` on December 26 was 18/20 vs 36/40.
  - What separates rebound legs is price class: `*PROT` floors at 96c+ went 48/48, while 90–96c floors hit 85.8% against 92.4%.
- CLA-418:
  - On 317 placed tickets, every rebound leg that killed a ticket broke a structural rule: NO ceiling, non-`*PROT` YES, or `*PROT` under 96c.
  - Misses lose contested and uncontested rebounds in the same proportion (36% / 32% of the hit rate), so **the share is the one thing that does not move when a leg fails**.
  - Recommendation was to close NBA-02.

**NHL, four briefs on opponent shot-blocking (the contested-attempt analog)** [C]
- CLA-150: a defence's block rate persists at r 0.16. It correlates −0.57 with shots allowed, which production already uses (`models/v2/nhl/v3_features.py:53`, per CLA-150; not re-read here). Null at 90%+.
- CLA-240: fails the forward day.
- CLA-335: block labels fail walk-forward at 85c+ and 90c+.
- CLA-429: block vetoes rescue 4–7 of 255 lost tickets. 72.8% of player NO misses came on nights the player's team scored 4+ goals.

**NFL, four briefs on contested targets** [C]
- CLA-137: PFF contested share is null even with its snapshot leak, and is unrelated to drop rate (r 0.04).
- CLA-322: role size (snap share, targets) is what separates receiver floors. Contested and route role never promote a leg.
- CLA-416: of missed YES receiving floors, 80% were target-volume misses and 2 of 46 were catch shortfalls.

**Pattern across all three sports.** The "who wins the contest" part is mostly noise at one-season samples. The opponent-pressure part is a real but small physical effect that markets largely price. Misses come from volume, minutes and game-script shocks.

---

## 4. New test: does the opponent-contest mechanism replicate in NCAAB?

### 4.1 Why NCAAB, and the data

NCAAB is the only core sport besides the NBA with a direct rebound analog, and its games share no rows with any NBA panel. That makes it a clean **out-of-league replication** of CLA-139 §6. Its team-to-team spread in offensive-rebound rate is also about twice the NBA's (November tercile cuts 0.295 / 0.345 against the NBA's 0.256 / 0.294), so the test has more power.

| Input | Rows | Notes |
|---|---:|---|
| `CLA-509_scripts/ncaab_pg.jsonl` (read-only) | 61,123 player-games, 2,755 games, Nov 1 – Dec 24 | ESPN box `min`, `oreb`, `dreb` per player. Extracted by the concurrent CLA-509 worker; I re-used it because shell globs over `data/cbb/summaries/` were refused in this runner |
| `CLA-044_scripts/analysis_2027.jsonl` | 2,757 games | DraftKings close total and spread, final total, `tot_resid` = final − close, conference tier |
| `CLA-119_scripts/kal_tot2.jsonl` | tracked Kalshi NCAAB total legs, Dec 3–23 | side, threshold offset from close, last pregame mid, result |

**Definitions** (all as-of: state is emitted for a whole date before that date's games update it):
- Team *T* as-of offensive-rebound rate `orb_T = ΣOREB_T / (ΣOREB_T + Σ DREB of T's opponents)`, and defensive-rebound rate `drb_T = ΣDREB_T / (ΣDREB_T + Σ OREB of T's opponents)`. Both use player-credited rebounds over T's earlier games. League ORB rate is 0.298.
- For a player on team *T* facing *O*: `opp_orb = orb_O` and `opp_drb = drb_O`. A team needs at least 5 earlier games; a player needs at least 5 earlier games and 60 earlier minutes.
- Terciles are frozen on November team-games (n = 886): `opp_orb` 0.2947 / 0.3446 and `opp_drb` 0.6993 / 0.7416. `opp_orb` and `opp_drb` correlate +0.43 (good rebounding teams are good at both ends).

### 4.2 Team-level mechanism [M]

Realized team DREB rate against the opponent's as-of ORB tercile (2,782 team-games). `own_asof` is the team's own as-of DREB rate. "log5" combines own rate and opponent rate with the league rate.

| Month | Tercile | n | Mean `opp_orb` | Realized DREB rate | Own as-of | Realized − own | Realized − log5 |
|---|---|---:|---:|---:|---:|---:|---:|
| Nov | T0 | 295 | 0.255 | 0.735 | 0.710 | +0.025 ± 0.006 | −0.017 ± 0.005 |
| Nov | T1 | 295 | 0.319 | 0.706 | 0.721 | −0.015 ± 0.006 | +0.004 ± 0.006 |
| Nov | T2 | 296 | 0.386 | 0.670 | 0.717 | **−0.047 ± 0.006** | +0.038 ± 0.006 |
| Dec | T0 | 646 | 0.259 | 0.744 | 0.714 | +0.030 ± 0.004 | −0.008 ± 0.004 |
| Dec | T1 | 720 | 0.319 | 0.706 | 0.718 | −0.012 ± 0.004 | +0.008 ± 0.004 |
| Dec | T2 | 530 | 0.378 | 0.664 | 0.716 | **−0.053 ± 0.005** | +0.025 ± 0.005 |

**Reading.**
- A defence facing a top-tercile crasher keeps 8 points less of the available defensive rebounds than one facing a bottom-tercile team. That is about 2.8 fewer team DREB per game.
- Raw-rate log5 **over-corrects** (the sign flips), because extreme early-season as-of rates are partly noise. A production version must shrink `opp_orb` toward the league mean (§7.1).

### 4.3 Player-level rate at actual minutes [M]

Players with actual minutes ≥ 10 and as-of mean minutes ≥ 15. "Ratio" is Σ actual ÷ Σ (as-of per-minute rate × minutes actually played). Using actual minutes isolates the rate from minutes shocks. Excess per player-game is clustered by team-game.

| Month | Tercile | Player-games | Team-games | DREB ratio | OREB ratio | Total ratio | DREB excess | Total excess |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| Nov | T0 | 1,811 | 294 | 0.978 | 0.966 | 0.974 | −0.07 ± 0.04 | −0.11 ± 0.06 |
| Nov | T1 | 1,812 | 295 | 0.910 | 0.910 | 0.910 | −0.27 ± 0.04 | −0.38 ± 0.05 |
| Nov | T2 | 1,818 | 296 | **0.883** | 0.881 | 0.882 | −0.35 ± 0.04 | −0.49 ± 0.05 |
| Dec | T0 | 4,070 | 645 | 1.011 | 0.956 | 0.995 | +0.03 ± 0.03 | −0.02 ± 0.04 |
| Dec | T1 | 4,567 | 720 | 0.973 | 0.941 | 0.964 | −0.08 ± 0.03 | −0.15 ± 0.03 |
| Dec | T2 | 3,320 | 530 | **0.908** | 0.873 | 0.898 | −0.27 ± 0.03 | −0.42 ± 0.04 |
| All | T0 / T1 / T2 | 5,881 / 6,379 / 5,138 | | **1.000 / 0.955 / 0.899** | 0.959 / 0.932 / 0.876 | 0.988 / 0.949 / 0.893 | | |

- T2 minus T0 DREB excess: −0.30 ± 0.035 rebounds per player-game (z about −8.5). Nov −0.28, Dec −0.30.
- Minutes against baseline do not differ by tercile (+1.1 / +1.2 / +1.3), so this is not a minutes effect.
- The whole panel runs under 1.0 in November because early-season as-of rates are inflated by weak opponents. The comparison across terciles inside a month is the test.

### 4.4 Double sort: crash pressure vs general opponent rebounding strength [M]

OREB also falls against high-`opp_orb` teams, which hints at an opponent-quality confound. The table splits players by both opponent rates (DREB ratio / OREB ratio).

| Opponent DREB tercile ↓ / ORB tercile → | O0 | O1 | O2 |
|---|---|---|---|
| D0 (weak defensive glass) | 1.046 / 1.026 (2,727) | 0.963 / 0.998 (1,815) | **0.927** / 0.958 (980) |
| D1 | 0.975 / 0.899 (2,033) | 0.959 / 0.933 (2,713) | **0.910** / 0.875 (1,768) |
| D2 (strong defensive glass) | 0.938 / 0.911 (1,121) | 0.942 / 0.867 (1,851) | **0.881** / 0.842 (2,390) |

- **Within every DREB row, a player's DREB falls with opponent ORB pressure:** −11%, −7% and −6%.
- **Within every ORB column, a player's OREB falls with opponent DREB strength.** The mechanism is symmetric: each end of the glass is contested by the matching opponent skill.
- A residual cross-effect (OREB also dips with `opp_orb` inside the D0 row) is consistent with general opponent size or quality. It is smaller than the main effect.

**Concentration** [M]:
- 161 distinct opponents are in the top tercile.
- Of the 95 with 30 or more player-games, 83 (87%) hold players below their own DREB rate.
- CLA-139's NBA gap rested on nine opponents. This one does not depend on a few teams.

### 4.5 Synthetic legs: does the mechanism move leg probabilities? [M]

There are no NCAAB player rebounds markets on disk, so legs are built from the box. They use only information available before tip:
- Base mean `m = (as-of rebounds per minute) × (as-of mean minutes)`, for players with as-of mean minutes ≥ 20.
- `m0 = 0.9465 m`, the November global ratio. `m1 = m ×` the November tercile ratio: T0 0.9868, T1 0.9377, T2 0.9147.
- **F90 / F80**: the highest rung *k* with Poisson P(X ≥ k | m0) ≥ 0.90 / 0.80. **C10**: the lowest *k* with P ≤ 0.10, bet as NO (the leg wins if X < k).
- Rungs are low: F90 is 1+ on 46% of legs and 2+ on 28%; F80 is 1+ or 2+ on 61%; C10 sits around 6–8.

**Walk-forward:** logit shifts are fitted on November only and scored on December.
- Arm A: one global shift (a calibration fix for Poisson overdispersion).
- Arm B: one shift per `opp_orb` tercile.

| Family | Dec legs | Nov shift: global / T0 / T1 / T2 | Brier A | Brier B | Δ (B − A), team-game clustered |
|---|---:|---|---:|---:|---:|
| F90 YES floor | 7,719 | −0.70 / −0.50 / −0.75 / −0.80 | 0.0868 | 0.0868 | −0.0000 ± 0.0001 |
| F80 YES floor | 8,836 | −0.40 / −0.25 / −0.40 / −0.55 | 0.1348 | 0.1345 | −0.0002 ± 0.0001 |
| C10 NO ceiling | 9,172 | −0.55 / −0.65 / −0.50 / −0.45 | 0.1046 | 0.1044 | −0.0001 ± 0.0001 |

December calibration by tercile (hit / Arm A / Arm B):

| Family | T0 | T1 | T2 |
|---|---|---|---|
| F90 | 90.7% / 88.7% / 90.6% (2,612) | 90.7% / 88.8% / 88.3% (2,941) | 89.6% / 89.0% / 88.0% (2,166) |
| F80 | 84.9% / 82.3% / 84.3% (2,988) | 83.8% / 82.3% / 82.3% (3,351) | 81.6% / 82.4% / 80.2% (2,497) |
| C10 | 86.4% / 88.7% / 87.7% (3,115) | 88.5% / 88.7% / 89.2% (3,468) | 89.7% / 88.7% / 89.6% (2,589) |

**T2 minus T0 residual** (hit minus Arm A), two cluster choices:

| Family | Nov (team-game) | Dec (team-game) | Dec (date, 24 dates) | Dec sextiles, low → high `opp_orb` |
|---|---:|---:|---:|---|
| F90 | −2.2 ± 1.3 | −1.3 ± 0.9 | −1.3 ± 0.7 | +3.7, +0.4, +2.0, +1.9, +0.5, +0.9 |
| F80 | −4.9 ± 1.5 | **−3.4 ± 1.0** | **−3.4 ± 0.9** | +3.7, +1.6, +2.4, +1.0, −0.6, −0.7 |
| C10 | +2.4 ± 1.2 | **+3.4 ± 0.9** | **+3.4 ± 0.8** | −4.2, −0.5, −1.1, 0.0, −0.3, +2.6 |

**Reading.**
- The direction holds in both months on all three families. For floors the effect is mostly an advantage *against soft* opponents (the lowest sextile), more than a penalty against crashers.
- **At the 90% floor it is about one point.** A 7–10% rate change barely moves P(X ≥ 1 or 2) for a player expecting 5 rebounds.
- The Brier gain from tercile shifts is at most 0.0002. Against the NBA ask, CLA-139 already showed the comparable effect does not lower Brier (0.0652 → +0.0001) [C].
- **The comparison is against an own-rate Poisson, not a market.** CLA-152 (NHL power-play share) is the standing warning: a significant slope against an own-rate ladder (−0.88 ± 0.19) went to +0.06 ± 0.30 against the Kalshi mid [C]. Expect the same here until shown otherwise.

### 4.6 Right tail [M]

The C10 rows are the right-tail breakout region (base about 10% exceedance at rungs 6–8). In December, exceedance against soft-glass opponents (T0) ran 13.6% against 11.3% after recalibration, and 10.3% against top-tercile crashers.
- For **YES breakout** rebounds legs, a soft opponent is the favourable matchup, worth about 2–3 points of exceedance at a 10% rung.
- Standing orders forbid player NO ceilings on live tickets, so the C10 result has only one use: a YES-breakout ranking tag [H].

### 4.7 Totals: crash-vs-crash games [M]

Game feature `c = orb_home + orb_away`, both as-of. November terciles 0.603 / 0.681. 1,380 lined games.

| Tercile | Games | Close | Final | Final − close | SD | ≥ close + 15 | ≥ close + 20 | ≤ close − 15 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| T0 | 463 | 145.8 | 146.6 | +0.7 ± 0.8 | 16.9 | 19.7% | 13.4% | 18.6% |
| T1 | 541 | 148.3 | 149.1 | +0.7 ± 0.7 | 16.9 | 18.3% | 12.0% | 17.7% |
| T2 | 376 | 150.0 | 149.3 | −0.7 ± 0.8 | 16.2 | **13.3%** | **8.5%** | 18.6% |

- The over-tail difference T2 − T0 is −6.4 ± 2.6 points at +15 and −4.9 ± 2.1 at +20.
- By month (≥ close + 15): Nov 24.7 / 18.1 / 17.3; Dec 17.3 / 18.4 / 10.6.
- Within conference tier: non-power 19.8 / 19.7 / 14.9; power 19.0 / 15.7 / 11.3.
- The under tail is flat.
- **Interpretation [H].** The market raises the total about 4 points for crash-vs-crash games (more second chances) and slightly over-shoots: they are also the more physical, lower-efficiency games, and early as-of ORB rates are noisy (the same log5 over-correction as §4.2). The right tail is what gets trimmed.

### 4.8 Tracked Kalshi NCAAB total legs (Dec 3–23, mid ≥ 0.80) [M]

| Family | Tercile | Legs | Games | Hit | Mid | Hit − mid (game-clustered) |
|---|---|---:|---:|---:|---:|---:|
| NO Over, threshold ≥ close + 5 | T0 | 712 | 212 | 89.9% | 89.5% | +0.4 ± 2.1 |
| | T1 | 855 | 257 | 86.5% | 88.9% | −2.4 ± 2.1 |
| | T2 | 504 | 142 | **94.2%** | 89.4% | **+4.9 ± 1.6** |
| YES Over, threshold ≤ close − 5 | T0 | 670 | 214 | 90.0% | 88.8% | +1.2 ± 1.7 |
| | T1 | 880 | 265 | 86.7% | 89.0% | −2.3 ± 2.0 |
| | T2 | 536 | 146 | 87.3% | 89.5% | −2.2 ± 2.5 |

- The T2 NO-Over cell is +4.9 points against the mid at z 3.0. But T2 − T0 is only +4.5 ± 2.6, and T1 is negative, so there is **no dose-response**.
- The December box rows in §4.7 and these legs share games, so they are not independent evidence. The only independent piece is November's box over-tail (17.3% vs 24.7%, about z −1.5).
- This is the third NCAAB NO-Over tail lead in the ledger, after CLA-344's whistle lead (z 2.4) and CLA-119's tempo-clash YES-Over lead [C]. These may be one underlying effect (physical, low-efficiency games) seen through three proxies. Test them jointly before crediting any one (§8, G3).

### 4.9 What this replication does and does not show

| Claim | Status |
|---|---|
| Opponent ORB pressure lowers a player's DREB rate | **Replicated out of league** (NBA −5.7% [C]; NCAAB −10%, z about 8.5, 161 opponents) [M] |
| It is not just opponent quality | Survives the double sort; a smaller quality cross-effect remains [M] |
| It moves 90% floor legs | About 1 point; inside noise at the 90% level [M] |
| It beats a market price | **Not shown anywhere.** NBA holdout failed [C]; NCAAB player prices not on disk |
| It matters for NCAAB totals | Over-tail lead, not monotone on Kalshi legs [M] |

---

## 5. Per-sport analog, data, expected effect and test plan

### 5.1 NBA
- **Analog:** the statistic itself. Opponent `opp_orb` (CLA-139 definition, cut 0.2936). Mirror: opponent `opp_drb` on OREB-heavy bigs.
- **Data:** ESPN play-by-play twin on disk. Tracking contested counts are not on disk, and web access was not used in this runner.
- **Expected effect on leg hit probability:** −3 to −4 points on YES floors at rung 4+ against crashers, from the box panel [C]. About 1 point at the 90% rungs (this run's NCAAB leverage result agrees). Zero on NO ceilings, which are banned anyway.
- **Test plan:** the CLA-139 §8.5 T1 gate stands (300 new flagged YES legs with tight quotes, 15 slates, 8 opponents). Add the mirror arm: OREB-share bigs (`orsh_z10` top tercile) facing a top-tercile `opp_drb`.
- **If true tracking fields arrive:** rerun with daily dated snapshots only. A season-to-date snapshot leaks the game's own result.

### 5.2 NCAAB
- **Analog and data:** §4. Box OREB/DREB only; no contested split. ESPN NCAAB play-by-play could support a miss-type twin like CLA-139's, but CLA-139's reliability result (0.28) predicts it would be noise.
- **Expected effect:** as §4.5. Useful as a **model feature** if an NCAAB rebounds model is ever built.
- **Test plan:** none for live use, because NCAAB stays off live tickets by standing order. Keep the shadow field. If Kalshi or Dabble NCAAB rebounds prices ever reach disk, run G2 (§8).

### 5.3 NHL
- **Analog:** contested shot attempts (opponent blocks). Faceoff win share is the purest contest stat but has no market. Goalie rebounds fall under shot conversion (CLA-149: the gain is volume).
- **Expected effect:** none beyond shots allowed. CLA-150 found the block index correlates −0.57 with shots allowed [C].
- **Test plan:** none. It is closed after four nulls. Keep CLA-429's rule: stratify NHL post-mortems by own-team goals.

### 5.4 NFL
- **Analog:** contested-target share (receiver side); opponent forced-incompletion rate (pressure side).
- **Data:** PFF (snapshot look-ahead leak), FTN `is_contested_ball`, NGS separation.
- **Expected effect:** none on 90%+ floors. Volume causes 80% of misses [C].
- **Test plan:** none for selection. Allowed use: a YES-breakout tie-break for high-separation receivers, which CLA-322 already lists as tie-break or demote only.

### 5.5 NCAAF
- **Analog:** team pass break-ups plus forced fumbles per opponent dropback (contest pressure on an offence).
- **Data:** box team stats if extracted; no player charting; no Kalshi NCAAF player props (CLA-505 [C]).
- **Expected effect:** small, team-level only, on totals and alt spreads.
- **Test plan [P]:** as-of opponent PBU rate tercile against `tot_resid` and alt-spread tails, with Nov–Dec walk-forward. Low priority.

### 5.6 MLB (2027 season)
- **Analog:** a hitter's uncontested share = (HR + BB) ÷ PA, against contested balls in play. Opponent pressure = team fielding (OAA/DRS) on BABIP.
- **Expected effect:** a team-fielding spread of about ±10 runs per season is about ±0.008 BABIP, or about ±0.03 hits per game for one hitter. That is under 1 point on a 1+ hits floor. Pitcher strikeout floors are "uncontested" by fielders and so carry less defence variance, but the market prices them by strikeout rate already.
- **Test plan [P]:** once 2027 per-PA data exists, compare 1+ hits floors on high-BIP-share hitters against top- and bottom-tercile fielding teams, walk-forward by month, against the Kalshi mid. Expect null.

---

## 6. Impact by priority

| Priority | Finding | Action |
|---|---|---|
| Protected star floors (`*PROT` YES) | Box effect about 1 point at 90% rungs; NBA market test failed holdout [C/M] | No change. Price class still governs: `*PROT` rebounds floors at 96c+ only (CLA-324/418) [C]. Log `opp_orb` |
| Right-tail breakouts | A soft opponent (bottom `opp_orb` tercile) lifts exceedance about 2–3 points at a 10% rung [M] | Shadow YES-breakout ranking tag only [H] |
| Tail-total / spread boosters | NCAAB crash-vs-crash NO-Over tail lead (+4.9 ± 1.6, not monotone); NBA team-level twin null (CLA-139 §5.6) [C] | Shadow. NCAAB remains off live tickets |
| Dabble 16-leg accuracy | No graded NCAAB rebound legs; 104 NBA rebound legs, all main lines near 55–62% [M/C] | None. Slips stay at exactly 16 legs. Log `opp_orb` on rebound legs |
| Combo multiplier efficiency | No quote changes | See the dollar example below |
| Pre-bet / post-mortem audit | Cheap fields from data the audit already reads | Add `opp_orb`, `opp_drb` and terciles as annotations (§7.4) |

**Dollar illustration (arithmetic, not a backtest).** Take an 8-leg $5.00 ticket priced at 0.95 per leg (product 0.663). Suppose one leg is an NBA rebounds floor against a crasher and is truly 1 point weaker, the 90%-rung size from §4.5.
- The ticket lands 65.6% of the time instead of 66.3%, so its expected value falls from $5.00 to $4.95.
- At the rung-4+ size of 3.5 points (CLA-139 box [C]), it falls to $4.82.
- Switching to a different player's floor at the same price costs nothing if the effect is false. That is the standing rule anyway: switch player, never move to a tighter rung.

---

## 7. Specification

### 7.1 Feature definitions

| Field | Definition |
|---|---|
| `orb_T` | ΣOREB_T ÷ (ΣOREB_T + Σ opponents' DREB vs T), player-credited, over T's games on dates strictly before the slate |
| `drb_T` | ΣDREB_T ÷ (ΣDREB_T + Σ opponents' OREB vs T) |
| `opp_orb`, `opp_drb` | the opponent's `orb` / `drb`; null if the opponent has fewer than 5 earlier games |
| `opp_orb_shr` [P] | `(ΣOREB + k·L) / (ΣOREB + ΣoDR + k)` with `k = 100` rebound chances (about 3 games) and league rate `L` (0.298 NCAAB; 0.272 NBA, player-credited). Use it in any probability model, because raw rates over-correct (§4.2); `k` is a proposal, not fitted |
| `reb_rate_asof` | player's (ΣOREB + ΣDREB) ÷ Σ minutes, at least 5 games and 60 minutes |
| `exp_reb_base` | `reb_rate_asof × pmin_asof` |
| `crash_mult` [P] | NCAAB: T0 1.043, T1 0.991, T2 0.966 (November tercile ratios ÷ 0.9465). NBA: from CLA-139 sextiles. **Shadow only** |
| `game_orb` | `orb_home + orb_away` (totals lead) |

### 7.2 Frozen thresholds

| Flag | Sport | Rule |
|---|---|---|
| `flag_opp_crash` | NCAAB | `opp_orb ≥ 0.3446` |
| `flag_opp_soft` | NCAAB | `opp_orb < 0.2947` |
| `flag_opp_crash` | NBA | `opp_orb ≥ 0.2936` (CLA-139, unchanged) |
| `flag_opp_glass` (mirror) | NCAAB | `opp_drb ≥ 0.7416` (pressure on the player's OREB) |
| `flag_crash_crash` | NCAAB totals | `game_orb ≥ 0.681` |

Cuts are stored at four decimals (CLA-139 trap: rounding moved rows). No flag blocks, warns on or resizes a leg.

### 7.3 Pseudocode

```
for slate_date in sorted(dates):
    for row in player_rows(slate_date):                 # features from earlier dates only
        p = asof.player(row.player)                     # >= 5 games, >= 60 minutes
        o = asof.team(row.opp)                          # >= 5 games
        if p and o:
            emit(shadow_row(row, p, o, cuts[sport]))    # action = "log_only"
    asof.update(all rows of slate_date)                 # after the whole date is emitted

post-mortem (nightly, results already settled and not in the sealed window):
    attach graded {reb, oreb, dreb, min}; compute ratio actual / (rate * actual minutes)
    weekly: tercile table of §4.3 and residual contrast of §4.5 on new rows only
```

The Python port is `CLA-510_scripts/cla510_opp_crash_shadow.py`. It has a `--selftest` and has **not been executed** (python3 refused here).

### 7.4 Shadow-output schema `cla510.oppcrash.v1`

```json
{"schema": "cla510.oppcrash.v1", "sport": "NCAAB", "slate_date": "2026-12-24",
 "game": "4019xxxxx", "team": "XXX", "opp": "YYY", "player": "1234567",
 "prior_games": 11, "pmin_asof": 27.4, "reb_per_min_asof": 0.2171, "exp_reb_baseline": 5.949,
 "opp_orb_asof": 0.3581, "opp_drb_asof": 0.7322, "opp_games_prior": 12,
 "opp_orb_tercile": "T2", "opp_drb_tercile": "T1",
 "flag_opp_crash": true, "flag_opp_soft": false,
 "action": "log_only", "promoted": false, "leg_adjust_pp": 0.0, "max_stake_change_usd": 0.0,
 "graded": {"reb": null, "oreb": null, "dreb": null, "min": null}}
```

When a priced leg exists, add `ticker`, `side`, `rung`, `prot`, `bid`, `ask`, `mid`, `cal_p`. Totals rows use `{"schema": "cla510.crashtotal.v1", "game", "game_orb", "flag_crash_crash", "close_total", "ticker", "side", "offset", "mid", "action": "log_only"}`.

---

## 8. Promotion criteria (written before any forward data)

Standing rules apply to every gate:
- Paper-test first, and count every version in the multiple-testing ledger.
- Keep the December 27+ holdout untouched until Blaine opens it.
- A forward t-statistic of 3.0 or more is required.
- Nothing reaches live tickets, Dabble or model code without Blaine's yes.

**G1 — NBA `OPP_CRASH` on `*PROT` YES rebounds floors.** This is the CLA-139 T1 gate, unchanged: 300 new flagged tight-quote legs, 15 slates, 8 opponents.
- Pass requires all three: hit − ask ≤ −4 points; a date-clustered t ≤ −3.0; Brier at least as good as the ask in expanding refits.
- Futility: the gap is above −2 points after 150 flagged legs.
- If it passes, propose "switch player" for flagged rung-4+ floors. Never a tighter rung, and never without protection.

**G2 — NCAAB player rebounds** (only if priced legs reach disk and Blaine lifts the NCAAB exclusion).
- At least 400 flagged legs on 20 or more dates.
- Pass: T2 − T0 hit − mid ≤ −3 points at t ≤ −3.0 **and** the sextile ordering is monotone in at least 4 of 5 steps.
- Until then it is a model feature only.

**G3 — NCAAB crash-vs-crash NO-Over tail.**
- Joint test with CLA-344's whistle lead and CLA-119's tempo-clash lead, so as not to triple-count one effect.
- At least 300 new tracked NO-Over legs at close + 5 or more, in 120 or more new `flag_crash_crash` games.
- Pass: hit − mid ≥ +3 points with a game-clustered t ≥ 3.0, holding after controlling for the other two flags, with T1 between T0 and T2.
- Research only while NCAAB is excluded from live tickets.

**G4 — player contested-share statistic (all sports).** Closed. Reopen only if NBA tracking contested counts arrive as dated daily snapshots and pass an odd-even reliability of 0.5 or more at 40 defensive rebounds per half (CLA-229 §8 [C]).

**Sunset:** gates not met by the end of the 2026-27 regular season close with whatever sample exists.

---

## 9. Multiple-testing ledger (this brief)

| Block | Tests |
|---|---:|
| Team-level residual (own, log5) | 2 |
| Player ratio by tercile (DREB, OREB, total) | 3 |
| Double sort (DREB by ORB, OREB by DRB) | 2 |
| Walk-forward Brier, three families | 3 |
| T2 − T0 residual contrasts, three families × two months | 6 |
| Concentration check | 1 |
| Totals tails (+15, +20, −15, −20) | 4 |
| Tier-split totals | 1 |
| Close/pace/spread confound | 1 |
| Kalshi totals, two families | 2 |
| Right-tail C10 reading, NCAAB Dabble count, date-cluster robustness (re-estimates, counted once) | 3 |
| **Total** | **28** |

Promotions: **0**. With 28 tests the family-wise 5% bar is about |z| ≥ 3.1. The player DREB mechanism (z ≈ 8.5), the date-clustered F80/C10 contrasts (z ≈ 3.8 / 4.3) and the Kalshi T2 NO-Over cell (z 3.0, but with no dose-response) clear it, or nearly, **against own-rate baselines only**. None has a market-price test that clears it.

---

## 10. Limits and what was not verified

- **No market test for the player mechanism in NCAAB.** Synthetic legs use an own-rate Poisson with a calibration shift. Markets usually price opponent rebounding (KenPom carries ORB% and DRB%).
- **Data reuse.** Player rows come from CLA-509's extract, which I did not rebuild. Re-reading `data/cbb/summaries/*.json` needed shell globs or `find -exec`, both refused. Spot checks passed: 2,755 games; 52,914 OREB and 124,635 DREB credited; league ORB rate 0.298. I did not verify each row against ESPN.
- **Player-credited rebounds only.** Team rebounds are excluded, so the rates sit below vendor ORB%. Cuts apply to this definition only.
- **One season, two months.** November is partly a non-conference cupcake schedule. The December replication is the stronger half.
- **Shared games.** The §4.7 December box rows and the §4.8 Kalshi legs overlap.
- **No position field** in the NCAAB extract, so the NBA position split (centres and guards hit hardest) could not be replicated.
- **Blocked in this runner:** `python3`, shell globs and `find -exec` over `data/cbb/summaries/`, process substitution, `jq --slurpfile`, and compound shell commands. The Python prototype is unexecuted.
- **Not re-read here:** `models/v2/nhl/v3_features.py:53` (cited from CLA-150) and the NBA tracking endpoint headers, which remain unverified.
- **Sealed data.** No result for a game dated December 27, 2026 or later was opened. The latest input row is December 24 (NCAAB box) / December 23 (Kalshi totals).

---

## 11. Files

All under `research/claude_architect/reports/CLA-510_scripts/`:

| File | Rows | Content |
|---|---:|---|
| `tg510.jsonl` | 5,510 | Team-game rebounds with as-of `own_orb`, `own_drb`, `opp_orb`, `opp_drb` |
| `pg510.jsonl` | 26,772 | Player-games with as-of rates joined to opponent features |
| `legs510.jsonl` | 37,256 | Synthetic F90 / F80 / C10 legs with `p0` (base) and `p1` (tercile-adjusted) |
| `cla510_opp_crash_shadow.py` | — | Shadow writer, schema `cla510.oppcrash.v1`, `--selftest`; **not executed** |
| `README.md` | — | Verbatim jq programs, cuts, fitted shifts and golden values |

Inputs read without modification: `CLA-509_scripts/ncaab_pg.jsonl`, `CLA-044_scripts/analysis_2027.jsonl`, `CLA-119_scripts/kal_tot2.jsonl`, `CLA-088_scripts/legs_u.jsonl`, and the CLA-139 / 324 / 418 / 416 / 322 / 505 reports.
