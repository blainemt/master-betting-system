# CLA-518 — Cross-sport transfer: opponent free-throw drawing and CTG usage

**Worker:** Claude Architect, worker 6 · **Written:** 2026-12-28, 00:22–00:50 PT · **Catalog row:** NBA-10 (`research/discovery/niche_micro_stats_catalog.md:64`), with neighbours NCAAB-01 (`:86`), NHL-06/07 (`:76-77`).
**Scope:** research only. No bets, RFQs, production edits, daemon actions, commits or SQLite access. Outcomes used through **2026-12-26 PT only**. Dec 27+ rows on disk were filtered out before any statistic (`d < "2026-12-27T08"` UTC for ESPN timestamps; `gd/dt/d < "2026-12-27"` for slate dates).
**Runner:** `python3` was refused at the start of this session, so every number below comes from inline `jq` run over JSON/JSONL extracts. Program bodies and outputs: `research/claude_architect/reports/CLA-518_scripts/` (README lists each body). The Python in §8 is a port I wrote by hand and never ran.

---

## 0. Verdict

| Sport | Analog of "opponent free-throw drawing × usage" | Does the opponent trait persist (as of game time)? | Effect on leg hit rate vs the price | Verdict |
|---|---|---|---|---|
| **NBA** (home) | Opponent FTA allowed per FGA × player FT dependence; CTG usage | Yes. CLA-147 measured a coefficient of 0.47 (t 4.0) | **None that survives a placebo.** The flagged cell runs −7.6 ± 3.1 pp against the ask, but rebounds, assists and threes for the same players dip by the same amount, and the dip is concentrated in Dec 15–26, Denver games and Protected legs | Reject; kept as a zero-dollar shadow |
| **NCAAB** | Opponent foul rate × player FT dependence | Yes, weak (CLA-344: r 0.33 with the realised rate) | Interaction −0.4 ± 2.9 pp on floors and null on the right tail. The +2 pp main effect is opponent quality, which the implied total already carries | Reject (NCAAB is also excluded from live tickets) |
| **NHL** | Opponent penalties taken × player power-play share (the usage analog) | Weak: game expected penalties vs realised r 0.16, expected vs realised PP goals r 0.10 | Floors: interaction +5.0 ± 6.4 pp (z 0.8). 2+ point tail: **opposite sign** (−3.2 ± 1.6 against penalty-prone opponents) and confounded by season date | Reject; the mirror is logged as a hypothesis |
| **NFL** | Opponent defensive penalty first downs × target/carry share | **No**: as-of r −0.04 for penalty first downs conceded, −0.15 for penalties committed (n 98 team-games, SE ≈ 0.10) | Not testable on legs (no persistence, and no player-level penalty data readable here) | Dead end on current data |
| **NCAAF** | Opponent penalties committed × usage | **Committed penalties persist** (r 0.20, n 485, z ≈ 4.5); penalties drawn do not (r 0.01) | +1 SD on the as-of index ≈ +0.55 penalties ≈ 5 yards. Far too small to move a leg | Dead end for legs |
| **MLB** | Opposing starter BB+HBP rate ("free bases") × batter walk drawing; lineup slot / expected PA as usage | Not testable here: `research/mlb_specialist/data/box_*` are empty on this box (archived) | The specialist models already include slot and expected PA (a top driver) and opponent context. The market beats the model on outs (`REPORT.md:190`) | Design only; offseason |

**Bottom line for winning legs:** in no core sport does the opponent's free-throw, penalty or free-base tendency, alone or crossed with a player's usage, give a leg hit probability that beats the Kalshi mid or ask out of sample. **No promotion is proposed.** Nothing changes for Protected star floors, tail-total boosters, Dabble 16-leg slips or combo construction. One addition is useful: a **post-mortem attribution tag** ("whistle shortfall") in §7 that marks when a miss came from the free-throw or power-play channel. CLA-237 found that 0 of 146 NBA floor misses had this cause. Keeping the tag stops the idea from being re-proposed after every bad night.

Multiple testing: this brief made about 40 looks (cells, contrasts and walk-forward variants), so the Holm threshold at α 0.05 is about z 3.2. The largest |z| was 2.45 (NBA flagged cell, placebo-matched) and was not adjusted for that.

---

## 1. Mechanism and why it should (or shouldn't) transfer

NBA-10 claims two things:
1. **Opponent free-throw allowance.** Some defences foul more, so a player who lives at the line (high FTA per point) gets extra "free" points against them. That should raise points floors and right tails.
2. **CTG usage stabilises floors.** High-usage players get more shots, so the points distribution should be tighter relative to the rung.

Cross-sport analogs of the "free points granted by the opponent's rule violations" channel:

| Sport | Opponent "free" resource | Player-side "drawing" trait | Usage analog | Leg types touched |
|---|---|---|---|---|
| NBA | Opponent FTA/FGA allowed, PF per 100 | FTA per point, FTA per 36 | CTG `Usage` / FGA + 0.44·FTA + TOV share | Points YES floors (*PROT), points tails, PRA |
| NCAAB | KenPom defensive `FTRate`, opponent fouls per possession | FTA per point | Shot share | Points floors, team totals, NO Over tails |
| NHL | Opponent minor penalties per 60 → power-play opportunities | Penalties drawn per 60 (`drawnByPlayerId`) | PP1 share / PP TOI share | 1+ point and SOG floors, 2+ point tails, game totals |
| NFL | Opponent defensive penalties (DPI, defensive holding, roughing) → penalty first downs, free yards | DPI drawn per deep target | Snap, target and carry share | Receiving/rushing yards floors, TD tails, team totals |
| NCAAF | As NFL | As NFL | As NFL | As NFL |
| MLB | Opposing starter BB+HBP per batter faced | Batter BB%, chase rate | Lineup slot → expected PA | Batter hits/TB floors (walks *subtract* hit chances), pitcher outs floors (walks raise pitch count), runs totals |

**Mirror and inverse (EE² axis 3).**
- *NHL:* a penalty-heavy game takes 5-on-5 time away from players who are not on the power play. Against a penalty-prone opponent the hypothesis should therefore **lower** non-PP players' floors.
- *MLB:* a wild starter gives the lineup more PAs (good for the team's total and for slots 1–3) but each PA ends in a walk more often (bad for a batter's hits floor). It also pushes up the starter's pitch count, which is bad for his outs floor.
- *NBA:* a foul-heavy game slows the game and lengthens it without adding possessions, and opposing bigs in foul trouble change rotations.

**Second-order book reaction (axis 4).** Opponent FT rate is published on every stats site and in KenPom and CTG. Books shade it through the team total, and Kalshi's player ladders are anchored to book props (CLA-284: the book loses to the Kalshi mid). Any residual edge would be small and sit in thin-cushion rungs, the same place CLA-332 found that usage matters.

---

## 2. Data used (all read-only, all pre-Dec 27)

| Sport | Source | Rows | Notes |
|---|---|---|---|
| NBA | `CLA-438_scripts/nba_legs438.jsonl` (placed ticket-legs with as-of opponent centred FTA allowed `o_cfa`, player `ftapg`, `ptspg`) | 1,453 unique YES player-prop markets at ask ≥ 0.85, Dec 1–26 | Deduplicated by market + side. 491 Protected |
| NBA | `CLA-504_scripts/nba_legs_rank504.jsonl` (priced Kalshi legs with strict as-of 8-game usage share `us`, production `cp` = mid-anchored price probability) | 1,492 YES legs, ask ≥ 0.85, width ≤ 5c | Usage = (FGA + 0.44·FTA + TOV) share |
| NCAAB | `CLA-344_scripts/pl344.jsonl` (player-games with earlier means `pm` points, `fm` FTA, opponent foul rate `opf`, implied team total `it`) | 6,624 regular-scorer games (`pm` ≥ 10, `mm` ≥ 20 min, ≥ 5 prior games) | Box score only; no price on these rows |
| NHL | `CLA-340_scripts/g340.jsonl` (expected `xpen`, `xppg` vs realised) | 504 regular-season games, Oct 15 – Dec 26 | |
| NHL | `CLA-340_scripts/elig340.jsonl` (skater-games, as-of points rate `r`, PP-points rate `a`, opponent penalties relative `orel`) | 1,297 star skater-games (`r` ≥ 0.85); 2,826 for the 2+ point tail (`r` ≥ 0.6) | Baseline = Poisson(r) |
| NFL | `data/raw/grading/espn_nfl_*.json` team stats (`firstDownsPenalty`, `totalPenaltiesYards`) → `CLA-518_scripts/nfl_g518.jsonl` | 89 games (Oct 23 – Dec 27; Dec 27 dropped) → 98 team-games with ≥ 2 earlier games in the set | Sparse: the file holds only graded games |
| NCAAF | `data/raw/cfb/summary/*[0-9].json` → `CLA-518_scripts/cfb_g518.jsonl` | 314 games → 485 team-games with ≥ 1 earlier game | Penalties committed only (no penalty first downs) |
| MLB | none usable: `research/mlb_specialist/data/box_bat`, `box_pit`, `features` are empty | — | Feature code was read: `features/starter_features.py:62` (`car_bbbf`), `batter_features.py:89-90` (slot, `exp_pa`) |

The CTG snapshot itself (`cleaning_the_glass/*_12_26_2026.csv`) was not re-read. CLA-147 showed that its full-season columns leak and inflate effects 1.8–2.0×, and CLA-237 built the as-of twin (r 0.94–0.965 with the CTG file). Every NBA usage and FT number here uses as-of twins.

---

## 3. Results by sport

### 3.1 NBA (home sport): placed 85c+ YES props

**Calibration context** (1,453 unique placed YES props, ask ≥ 0.85):

| Ask band | n | Hit | Mean ask |
|---|---|---|---|
| 0.85–0.899 | 548 | 87.2% | 87.1% |
| 0.90+ | 905 | 90.9% | 93.0% |
| all | 1,453 | 89.5% | 90.8% |

The 90c+ band runs 2.1 pp below its ask. That matches the known *PROT-under-96c and ask-runs-high findings (CLA-103, CLA-296). Ask Brier on the panel is 0.0932.

**FT dependence × opponent FT allowance** (dependence = `ftapg/ptspg`, median split at 0.223; opponent `o_cfa` terciles at −1.03 / +0.74). Output: `res_nba_placed_dep_x_opp.json`.

| Market | Player | Opponent | n | Hit | Ask | Hit − ask |
|---|---|---|---|---|---|---|
| PTS | FT-dependent | stingy | 58 | 79.3 | 89.9 | **−10.6** |
| PTS | FT-dependent | mid | 43 | 86.0 | 90.1 | −4.1 |
| PTS | FT-dependent | generous | 44 | 88.6 | 89.7 | −1.1 |
| PTS | low-dependence | stingy | 28 | 85.7 | 88.9 | −3.2 |
| PTS | low-dependence | mid | 38 | 86.8 | 89.4 | −2.6 |
| PTS | low-dependence | generous | 39 | 87.2 | 90.0 | −2.8 |
| REB/AST/3PT/PRA (placebo) | FT-dependent | stingy | 207 | 84.5 | 91.3 | **−6.8** |
| placebo | FT-dependent | mid | 180 | 91.1 | 91.0 | +0.1 |
| placebo | FT-dependent | generous | 198 | 92.9 | 91.1 | +1.8 |
| placebo | low-dependence | stingy | 190 | 90.5 | 90.7 | −0.2 |
| placebo | low-dependence | mid | 221 | 93.2 | 91.2 | +2.0 |
| placebo | low-dependence | generous | 207 | 90.3 | 90.8 | −0.5 |

A first reading says the direction is right: FT-dependent players under-hit against stingy-whistle defences. But the **placebo markets, which have no free-throw channel, dip almost as much** (−6.8 vs −10.6). Drill-down on the 265 flagged legs (`res_nba_depHI_stingy_drill.json`):

- Mean −7.6 pp, date-clustered SE 3.1 (26 dates), z −2.45. That is below the Holm threshold.
- **Unstable over time:** Dec 1–14 −2.0 (147 legs), Dec 15–26 −14.5 (118 legs).
- **Concentrated:** DEN as opponent −21.3 on 43 legs; without DEN, −5.0 on 222. Protected legs −13.6 on 76; unprotected −5.2 on 189.
- This is the pattern CLA-438 already reported for the "stingy opponent" points dip: late December, Denver, Protected under 96c, with a placebo that matches.

**Walk-forward Brier.** Before each date, the cell's residual is learned from earlier dates only, shrunk by n/(n+50), and added to the ask, clipped to [0.5, 0.99]. Output: `res_nba_wf_placebos.json`. ΔBrier is in units of 10⁻³ on the full 1,453-leg panel, so negative is better.

| Flag variant | Flagged legs | ΔBrier ×10⁻³ |
|---|---|---|
| FT-dependent × stingy opponent (the hypothesis) | 265 | −0.6 |
| … points legs only | 58 | −0.1 |
| … placebo markets only | 207 | −0.4 |
| stingy opponent only | 483 | −0.4 |
| FT-dependent only | 730 | 0.0 |
| stingy × low-dependence | 218 | +0.1 |
| **Protected and ask < 0.96 (control, no FT content)** | 418 | **−0.5** |
| DEN opponent (control) | 56 | −0.3 |

Two-thirds of the hypothesis's small gain comes from markets with no free-throw channel. A control flag with no FT content ("Protected under 96c") does almost as well. The free-throw-specific part (points legs only) is −0.1 × 10⁻³, which is nothing.

**Usage (CTG twin) on priced legs** (`res_nba_usage_terciles.json`; 1,492 YES legs, ask ≥ 0.85, width ≤ 5c; residual vs production `cp`, game-clustered SE):

| Market | Usage tercile | n | Hit | Mid (cp) | Hit − mid | SE | Dec 1–14 / Dec 15–26 |
|---|---|---|---|---|---|---|---|
| PTS | high (≥ 0.152) | 120 | 87.5 | 89.0 | −1.5 | 3.1 | +2.3 / −6.5 |
| PTS | mid | 101 | 87.1 | 88.3 | −1.2 | 3.6 | −0.9 / −1.4 |
| PTS | low (< 0.107) | 78 | 89.7 | 86.9 | +2.9 | 3.3 | +1.4 / +4.1 |
| other | high | 379 | 91.0 | 90.0 | +1.0 | 1.7 | +0.7 / +1.5 |
| other | mid | 396 | 90.7 | 89.7 | +0.9 | 1.6 | +3.3 / −1.8 |
| other | low | 418 | 90.0 | 89.7 | +0.3 | 1.4 | −1.0 / +1.9 |

Usage does not make 85c+ YES floors safer. If anything the high-usage points cell is the weakest, as CLA-237 found (83.5% vs 91.1% at 90c+). This agrees with CLA-332: once a points floor has a cushion (20-game mean ÷ rung) of 2.5 or more, usage adds nothing to it, and the market already prices thin cushions.

### 3.2 NCAAB: FT dependence × opponent foul rate (box-score floors and tails)

Floor rung = ⌊0.6 × prior mean points⌋. The rows are box-score outcomes with no price, so this tests the mechanism, not edge against the market. Tercile cuts come from the full sample, a mild look-ahead on the band edges only. The difference-in-differences does not depend on it. Terciles: dependence (`fm/pm`) at 0.217 / 0.311; opponent foul rate `opf` (centred) at −0.0076 / +0.0102. Outputs: `res_ncaab_dep_x_opf.json`, `res_ncaab_tail.json`.

| Player | Opponent | n | Floor hit | Nov 14–Dec 9 / Dec 10–23 | FTA realised | FTA prior | Implied team total | Tail (≥ 1.5× mean) |
|---|---|---|---|---|---|---|---|---|
| FT-dependent | foul-prone | 743 | 82.2 | 82.8 / 81.3 | 4.96 | 5.67 | 76.4 | 11.2 |
| FT-dependent | disciplined | 718 | 80.4 | 80.2 / 80.6 | 4.33 | 5.61 | 74.6 | 12.0 |
| low-dependence | foul-prone | 714 | 80.4 | 80.3 / 80.6 | 2.71 | 2.13 | 75.3 | 15.5 |
| low-dependence | disciplined | 770 | 78.2 | 78.0 / 78.5 | 2.37 | 2.12 | 74.0 | 13.8 |

- The mechanism does pass through on attempts: a foul-prone opponent adds +0.63 FTA to FT-dependent players and +0.34 to others.
- It does **not** pass through to floor hits. The interaction (difference in differences) is (82.2 − 80.4) − (80.4 − 78.2) = **−0.4 pp ± 2.9**. The +2 pp main effect matches a +1.3 to +1.8 point higher implied team total. Foul-prone teams are weaker teams, and the market total already carries that (CLA-344: z −0.1 with the implied-total control).
- On the right tail the interaction is negative (−0.8 vs +1.7), so null.
- CLA-344's one NCAAB lead, **high expected whistle → NO Over at close + 20 tail totals** (walk-forward z 2.4), stays the only whistle effect anywhere. It is shadow-only, and NCAAB is excluded from live tickets in any case.

### 3.3 NHL: opponent penalties × power-play usage

**Does the trait persist?** (`g340.jsonl`, 504 games):

| Pair | r |
|---|---|
| expected penalties (as of) vs realised penalties | 0.160 (z ≈ 3.6) |
| expected PP goals vs realised PP goals | 0.103 |
| realised PP goals vs game total | 0.433 |
| **expected PP goals vs game total** | **0.022** |

Power-play goals drive totals after the fact, but the pre-game expectation has no information about the total. This repeats CLA-340's tail-total null.

**Star 1+ point floors** (`res_nhl_star_floor.json`; skaters with as-of rate `r` ≥ 0.85; Poisson baseline 1 − e^−r; opponent `orel` terciles fixed on Oct 20 – Nov 19 rows; PP usage split at `a` median 0.348):

| PP usage | Opponent penalties | n | Hit | Poisson base | Hit − base |
|---|---|---|---|---|---|
| high | high | 322 | 68.7 | 65.8 | +2.9 |
| high | low | 156 | 67.9 | 64.8 | +3.1 |
| low | high | 282 | 60.6 | 61.6 | −1.0 |
| low | low | 194 | 65.5 | 61.3 | +4.2 |

The interaction is +5.0 ± 6.4 pp (z 0.8), so null. The sign hints at the **mirror** described in §1: non-PP skaters do worse against penalty-prone opponents (−5.2 ± 4.5). The Poisson baseline runs about 2 pp low throughout. No star floor here reaches 85%, and no NHL `*PROT` series exists (CLA-340), so even a real effect would not reach a protected anchor.

**2+ point right tail** (`res_nhl_tail2.json`; `r` ≥ 0.6; base = P(Poisson(r) ≥ 2)):

| PP usage | Opponent penalties | n | Hit | Base | PP points per game |
|---|---|---|---|---|---|
| high (`a` ≥ 0.25) | high | 906 | 23.8 | 23.2 | 0.35 |
| high | low | 502 | 26.9 | 22.5 | 0.37 |
| low | high | 909 | 16.4 | 16.3 | 0.19 |
| low | low | 509 | 19.4 | 16.6 | 0.22 |

The sign is **opposite** to the hypothesis (pooled −3.2 ± 1.6 pp against penalty-prone opponents). Realised PP points are not even higher against penalty-prone opponents (0.35 vs 0.37). League penalties fell through the season (CLA-340 trap), so the high-penalty tercile is mostly October–November games and the low tercile mostly December. The contrast is therefore confounded by date and was not walk-forwarded. It is logged in §9 as a mirror hypothesis only.

### 3.4 NFL: penalty first downs as the free-throw analog

`nfl_tg518.json`: 98 team-games with at least 2 earlier games in the graded set (32 teams, at most 7 prior games each). Each correlation is the as-of mean of earlier games against the next game.

| Trait | r (as of → next) |
|---|---|
| penalties committed | −0.146 |
| penalty first downs conceded (opponent's `firstDownsPenalty`) | −0.037 |
| penalties drawn | −0.092 |

The mean is 1.68 penalty first downs conceded and 6.0 penalties per team-game. On this sample the trait does not persist (SE ≈ 0.10). The published view is that NFL team penalty rates are only modestly stable within a season, so a real but small persistence (r ≈ 0.2) cannot be ruled out with 98 rows. A player-level "DPI drawn" trait needs play-by-play: nflverse `penalty_player_id` and `penalty_type`. `play_by_play_*.csv.gz` is unreadable in this runner (no gzip reader allowed). **Dead end for now.** §6 has the test plan.

### 3.5 NCAAF: penalties committed persist, the effect is tiny

`cfb_g518.jsonl` → 485 team-games (138 teams):

| Trait | r (as of → next) | n |
|---|---|---|
| penalties committed (count) | 0.199 (0.219 with ≥ 2 priors, n 347) | 485 |
| penalty yards committed | 0.217 | 485 |
| penalties drawn (opponent's count) | 0.009 | 485 |

Committing penalties is a trait, and drawing them is not. That matches the NBA, where defensive FT allowance persists more than offensive drawing (CLA-147). The size is the problem. The committed-penalty SD is 2.77 per team-game (mean 5.90, n 628), so r 0.2 means a team at +1 SD on the as-of index commits about 0.55 extra penalties, or about 5 yards. NCAAF team-total SDs are around 14 points, so this is invisible at the leg level. No NCAAF leg test is warranted. Bowl season is also short, and neutral-site officiating crews break any regular-season referee link.

### 3.6 MLB (design only)

No usable box data is on disk. What the specialist code shows:
- The starter model already has career BB per batter faced (`starter_features.py:62`, `car_bbbf`). The batter model uses confirmed slot and expected PA as top drivers (`REPORT.md:145`).
- On outs the Kalshi mid beats the model: Brier 0.2488 vs mid 0.2406 at first pitch (`REPORT.md:190`). An opponent walk-drawing feature would have to beat a market that already wins.

Expected effects, if tested:

| Leg | Feature | Expected sign |
|---|---|---|
| Starter outs floor (e.g. 12.5+) | Opposing lineup BB% weighted by slot, as of game time | High-walk lineup → more pitches per out → **lower** outs-floor hit. Expected size 1–2 pp at the 85% rung |
| Starter K YES floor | same | Ambiguous: more batters faced, but deeper counts |
| Batter 1+ hit floor (slots 1–3) | Opposing starter BB+HBP per batter faced | Two effects cancel: more PAs (+), more walks per PA (−). Net about 0 |
| Team runs total NO Over tail | Both starters' walk rates | Walks cluster runs. Tail effect plausible but priced through the total |

---

## 4. Impact on each production lane

| Lane | Change |
|---|---|
| Protected star floors (`*PROT` YES) | **None.** Usage and opponent FT allowance do not separate 85c+ or 90c+ floor outcomes once the ask is known. Keep the existing rules: mid as the leg probability, *PROT YES at 96c+, cushion ≥ 2.5 for points (CLA-332) |
| Right-tail breakouts | None. NCAAB and NHL tails are null or wrong-signed. NBA tails were not separately priced in this panel |
| Independent extreme tail-total boosters | None new. NHL expected PP goals carry no total information (r 0.02). NCAAB's whistle → NO Over lead stays shadow-only and off live tickets. The NBA whistle effect is opposite in sign (CLA-344, z −1.0) |
| Dabble 16-leg accuracy | None. The flag would cut legs of FT-dependent players against stingy defences, but the placebo shows that cut would be fitting a December/Denver/Protected artefact |
| Combo multiplier efficiency | Adding this filter would shrink the eligible pool by about 18% (265 of 1,453 YES legs) for no out-of-sample hit gain, forcing lower-priced substitutes. **Do not add** |
| Pre-bet audit | No gate change. Optionally show `whistle_ctx` (§7) as information only |
| Post-mortem | **Add the attribution tag** (§7) so misses caused by the free-throw or power-play channel are counted. The NBA prior from CLA-237 is 0 of 146 |

---

## 5. Exact feature definitions (for the shadow log)

All windows use games with start time strictly before the forecast `generated_at`. Shrink to the league with K pseudo-games.

```
NBA
  opp_fta_allow_idx  = (opp FTA allowed / opp FGA faced, last 20 games) / league rate; shrink K=5
  ft_dep             = player FTA per game / player points per game, last 20 games (min 5 games)
  usage_twin         = (FGA + 0.44*FTA + TOV) / team (FGA + 0.44*FTA + TOV), last 8 team games, minutes-weighted
  flag_nba           = ft_dep >= 0.223 AND opp_fta_allow_idx in bottom tercile (expanding cut)
NCAAB
  opp_foul_rate      = opp PF per possession (season to date, exclude zero-attempt games, CLA-344 trap) - league
  ft_dep             = prior mean FTA / prior mean points (>= 5 games)
NHL
  opp_pen_rel        = opp minor penalties per 60 (exclude coincidental/fighting) / league, expanding
  pp_usage           = PP points rate (a) or PP TOI share
  player_draw60      = penalties drawn per 60 (drawnByPlayerId)
NFL / NCAAF
  opp_pen_fd_conc    = mean of opponents' firstDownsPenalty vs this defence, as of (NFL only)
  opp_pen_committed  = mean penalties committed, as of
MLB
  opp_lineup_bb      = sum over confirmed slots of batter BB% (shrunk, vs SP hand) * slot PA weight
  sp_free_base       = starter (BB + HBP) / batters faced, career + season, shrunk
```

---

## 6. Test plan per sport (pre-registered, for any future rerun)

| Sport | Data needed | Test | Pass bar |
|---|---|---|---|
| NBA | Existing (CLA-147/237/438 extracts) plus forward graded legs from Dec 28 on | Forward shadow of `flag_nba` vs the mid on unique YES legs with 85c+ ask, **with the placebo-market cell computed next to it** | Points cell beats the mid by ≥ 3 pp at forward z ≥ 3.0, **and** the placebo cell is within 1 pp of the mid, **and** both forward halves show the same sign, **and** no single opponent supplies more than 25% of the effect |
| NCAAB | Research only (live excluded) | Keep CLA-344's whistle → NO Over shadow | z ≥ 3.0 forward; even then, research only |
| NHL | `elig340`-style rows plus forward rows | Walk-forward Poisson-residual model with `opp_pen_rel × pp_usage` and a **month control** | Interaction z ≥ 3.0 with the month control; real `KXNHLPTS` YES legs only (no NO ceilings) |
| NFL | nflverse pbp (`penalty_type`, `penalty_player_id`, `defteam`), readable only where gzip is allowed | Persistence of team DPI and defensive holding drawn, then receiver yards floor residual vs Kalshi mid | Persistence r ≥ 0.3 first; a leg test only then |
| NCAAF | — | none (effect ≈ 5 yards) | — |
| MLB | Restore `box_bat`, `box_pit` from the Drive archive; Kalshi K/outs candles 2026 | Add `opp_lineup_bb` to `k_outs_walkforward.py` in a **research copy**; compare outs-floor Brier vs mid at first pitch | Beats the mid's Brier (0.2406) on 2026 out-of-sample and gains ≥ 1 pp at the 85% rung, t ≥ 3.0 |

All tests are chronological walk-forward, use only pre-game inputs, are counted in the multiple-testing ledger, and keep the Dec 27+ results sealed until the forward window is defined.

---

## 7. Shadow output schema (zero-dollar)

Schema id `cla518.xsport_whistle.v1`, one JSONL row per candidate leg, written beside the pool (never read by the placer):

| Field | Type | Meaning |
|---|---|---|
| `schema` | str | `cla518.xsport_whistle.v1` |
| `generated_at` | ISO str | Forecast time (all inputs strictly before) |
| `sport` | str | nba / ncaab / nhl / nfl / ncaaf / mlb |
| `ticker`, `side` | str | Kalshi market and side |
| `is_prot` | bool | Protected market |
| `ask`, `bid`, `mid` | float | At `generated_at` |
| `market_class` | str | PTS / REB / AST / 3PT / PRA / SOG / PTS_NHL / TOTAL / … |
| `placebo` | bool | true if `market_class` has no free-throw or power-play channel (REB, AST, 3PT, BLK) |
| `opp_idx` | float | `opp_fta_allow_idx` / `opp_foul_rate` / `opp_pen_rel` / `opp_lineup_bb` |
| `player_dep` | float | `ft_dep` / `player_draw60` / null |
| `usage` | float | `usage_twin` / `pp_usage` / slot PA weight |
| `flag` | bool | sport flag per §5 |
| `whistle_ctx` | str | `stingy` / `neutral` / `generous` (tercile, expanding cuts) |
| `model_version` | str | `cla518.v1` |
| *post-settle:* `result` | 0/1 | |
| *post-settle:* `miss_cause` | str | `ft_shortfall` (NBA/NCAAB: realised FTA < prior FTA − 2 and points short ≤ 2 × FTA shortfall), `pp_shortfall` (NHL: zero PP points with team PP opportunities < expected − 1.5), `minutes`, `shooting`, `other` |

`miss_cause` is the post-mortem attribution tag recommended in §0 and §4.

---

## 8. Prototype (Python; written by hand, **never executed**: python3 refused in this runner)

```python
"""cla518 cross-sport whistle shadow logger (prototype, research only).
Reads candidate legs + as-of feature rows; writes JSONL shadow rows. Never places or alters orders."""
import json, math
from dataclasses import dataclass

SCHEMA = "cla518.xsport_whistle.v1"
PLACEBO = {"REB", "AST", "3PT", "BLK"}
NBA_DEP_CUT = 0.223           # median FTA/points on Dec 1-26 placed legs
SHRINK_K = 50                 # walk-forward offset shrink n/(n+K)

def tercile_ctx(x, cuts):
    lo, hi = cuts
    return "stingy" if x < lo else ("generous" if x >= hi else "neutral")

def shadow_row(leg, feat, cuts, generated_at):
    sport = leg["sport"]
    opp = feat.get("opp_idx"); dep = feat.get("player_dep")
    ctx = tercile_ctx(opp, cuts[sport]) if opp is not None else None
    flag = False
    if sport == "nba" and dep is not None and ctx == "stingy":
        flag = dep >= NBA_DEP_CUT
    return {
        "schema": SCHEMA, "generated_at": generated_at, "sport": sport,
        "ticker": leg["ticker"], "side": leg.get("side", "yes"), "is_prot": leg["ticker"].endswith("PROT") or leg.get("prot", False),
        "ask": leg.get("ask"), "bid": leg.get("bid"),
        "mid": (leg["ask"] + leg["bid"]) / 2 if leg.get("ask") is not None and leg.get("bid") is not None else None,
        "market_class": leg["market_class"], "placebo": leg["market_class"] in PLACEBO,
        "opp_idx": opp, "player_dep": dep, "usage": feat.get("usage"),
        "flag": flag, "whistle_ctx": ctx, "model_version": "cla518.v1",
    }

def miss_cause(sport, box, prior):
    """Post-settle attribution for a missed YES floor."""
    if sport in ("nba", "ncaab"):
        fta_short = prior["fta"] - box["fta"]
        if fta_short > 2 and (box["rung"] - box["pts"]) <= 2 * fta_short:
            return "ft_shortfall"
        if box["min"] < 0.75 * prior["min"]:
            return "minutes"
        return "shooting"
    if sport == "nhl":
        if box["ppp"] == 0 and box["team_ppo"] < prior["xppo"] - 1.5:
            return "pp_shortfall"
        if box["toi"] < 0.8 * prior["toi"]:
            return "minutes"
        return "other"
    return "other"

def walk_forward_offset(history, date):
    """Shrunk mean residual (y - ask) of flagged legs strictly before date."""
    tr = [h["y"] - h["ask"] for h in history if h["date"] < date and h["flag"]]
    if not tr:
        return 0.0
    return (sum(tr) / len(tr)) * len(tr) / (len(tr) + SHRINK_K)
```

The `walk_forward_offset` logic matches the jq program behind `res_nba_wf_placebos.json`. That jq program is the reference: any port must reproduce its ΔBrier values (−0.6, −0.4, 0.0, +0.1, −0.1, −0.4, −0.5, −0.3, each × 10⁻³) on `nba_legs438.jsonl`.

---

## 9. Exploration and contrarian notes (Sora → Maya)

- **NHL mirror (hypothesis):** against penalty-prone opponents, non-PP skaters lose 5-on-5 time, so their 1+ point floors run about 5 pp under baseline (z −1.2) and 2+ point tails about 3 pp under (z −2.0, date-confounded). Test: add a month control and real `KXNHLPTS` YES legs. Maya's first check is whether low-penalty opponents are simply December games, where the Poisson baseline runs lower.
- **NBA "style suppression" (hypothesis):** FT-dependent players (drivers, post bigs) against disciplined defences under-hit on *every* market, not just points (−6.8 pp placebo). If real, the mechanism is defensive scheme (walls, no reach-ins), not free throws. Concentrated in DEN and Dec 15–26, so it is a forward shadow only, with a placebo built in.
- **MLB wild-starter outs floor:** the clearest untested analog with a sign that can be argued in advance. Blocked on restoring the archived box tables.
- **Dead ends:** NFL team penalty persistence (r ≈ 0 on 98 rows); NCAAF committed-penalty persistence is real but about 5 yards in size; NCAAB FT dependence × foul rate is fully explained by implied total.

---

## 10. Promotion criteria (unchanged standing rules plus this brief's)

Nothing here is promoted. A future promotion of any whistle feature would need all of the following:
1. Forward t ≥ 3.0 against the **mid**, not the ask, on unique legs.
2. The placebo-market cell computed side by side is within 1 pp of the mid.
3. The same sign in both forward halves, with no opponent or team above 25% of the effect.
4. A Holm-adjusted pass across every version in the ledger (this brief adds about 40 looks).
5. Blaine's explicit sign-off.

Live constraints are unchanged: Protected Picks on every ticket, `*PROT` on every YES player prop, no NCAAB live legs, no player NO ceiling traps, Dabble exactly 16 legs, and when the safer rung is capped, switch player rather than tighten the rung. Stakes in dollars.

---

## 11. Reproducibility

`research/claude_architect/reports/CLA-518_scripts/`:
- `nfl_g518.jsonl`, `nfl_tg518.json`: NFL team-game penalty extracts (Dec 27 filtered at use)
- `cfb_g518.jsonl`: NCAAF team penalties per game (Dec 27 filtered at use)
- `res_nba_placed_dep_x_opp.json`, `res_nba_depHI_stingy_drill.json`, `res_nba_wf_brier.json`, `res_nba_wf_placebos.json`, `res_nba_usage_terciles.json`
- `res_ncaab_dep_x_opf.json`, `res_ncaab_tail.json`
- `res_nhl_star_floor.json`, `res_nhl_tail2.json`
- `README.md`: every jq body, in run order

Inputs reused: `CLA-438_scripts/nba_legs438.jsonl`, `CLA-504_scripts/nba_legs_rank504.jsonl`, `CLA-344_scripts/pl344.jsonl`, `CLA-340_scripts/g340.jsonl` and `elig340.jsonl`, `data/raw/grading/espn_nfl_*.json`, `data/raw/cfb/summary/*.json`. No SQLite file, parquet, network source, production file or daemon was touched.
