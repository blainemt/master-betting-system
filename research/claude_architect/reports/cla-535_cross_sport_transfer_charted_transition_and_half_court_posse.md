# CLA-535: Cross-sport transfer of charted transition and half-court possession types

Claude (Chief Quant & Pre-Live Auditor), December 28, 2026, 01:16–01:45 PT. Research only. No bets, no RFQs, no production edits, no databases opened. Games dated December 27, 2026 or later were skipped before their plays were read.

## Executive summary

1. **The idea is a transition or early-offence share set against a half-court or settled share. It has an analog in five of the six core sports, but nothing it produces beats the market price on any leg class in any sport.** I ran 80 new looks. No feature improved the walk-forward Brier score by 2 standard errors against the production model or the Kalshi mid. Promotions: **0**.
2. **NHL (new, 317 ESPN games).** I sorted unblocked attempts into rush (8 s window), turnover-rush, forecheck-turnover, rebound and settled. Rush attempts convert better (8.7% vs 7.2% goals per attempt). However, a team's rush share does not persist: split-half r is −0.05, and r is 0.09 for 232 players. Shot volume does persist (r 0.71). Against the production SOG and points pmfs, the best feature changed Brier by −0.00004 (z −0.26). Against the Kalshi mid on 749 tracked points legs, the best change was z −1.07. The rush index has no link to game totals (+0.07 goals per SD, z 0.47).
3. **NFL (new, 95 games).** The analog is situation-neutral tempo plus the ESPN "No Huddle" tag. Both are very stable team traits: no-huddle share split-half r 0.86, neutral snap gap 0.68. Neither predicts player rush or receiving rungs beyond the CLA-081 model (12 tests, max |z| 1.87). The game no-huddle index leans toward overs, +2.8 points per SD (z 1.98, 56 games), but all of that comes from weeks 14–16. I logged it as shadow lead **S-NFL-NH** for game totals only.
4. **NCAAF (new, 314 games).** Tempo is the most persistent trait measured here (split-half r 0.93). It predicts realised snaps (z 4.9) and correlates 0.52 with the closing total. It has no residual edge on the total (z −0.8): it is already priced.
5. **NBA and NCAAB** were covered earlier (CLA-163, 164, 253, 254, 348, 349). In both, transition share is predictable and null against the mid: 0 of 28 ask-defined cells, 0 of 50 continuous tests, and 0 of 63 tests on 90c+ Kalshi NCAAB legs. **MLB** has only a weak analog (the running game and pitcher tempo) and no in-season legs before April 2027. It is a spec only.
6. **What to do:** change nothing on live tickets. Protected Picks and `*PROT` YES stay as they are, the 96c+ `*PROT` YES rule stays, and Dabble stays at exactly 16 legs. Close the possession-type family for leg selection in all six sports. Keep one shadow writer (`cla535.ptype_xsport.v1`) and one game-level shadow lead (S-NFL-NH), with the forward criteria in section 8.

---

## 1. Scope, sources and compliance

- **Sports:** NBA, NFL, NHL, NCAAB, NCAAF, MLB only.
- **Reads (all JSON):**
  - ESPN NHL summaries: `data/raw/grading/espn_nhl_*.json`, 320 files. 317 games are kept, Oct 28–Dec 26 PT.
  - ESPN NFL summaries: `data/raw/grading/espn_nfl_*.json` plus `data/_guardian_backfill/2026-12-15/finals/nfl_summary/*.json`. 95 games are kept, weeks 7–16.
  - ESPN NCAAF summaries: `data/raw/cfb/summary/*[0-9].json`, 314 games.
  - nflverse `data/raw/nfl_games.csv`, for closing spread and total.
  - Sibling extracts: `CLA-068_scripts/joined.jsonl` (production v3 NHL SOG and points pmfs, 12,861 player-games), `CLA-152_scripts/legs_trk.jsonl` (1,879 tracked Kalshi NHL points legs, Dec 3–21) and `CLA-081_scripts/preds.jsonl` (NFL rush-yard, receiving-yard and reception rung probabilities).
  - Prior reports and memory notes for NBA and NCAAB.
- **Not read:** any `*.db`, `-wal`/`-shm` or box-store snapshot, `master.db`, `pm.db`, `snapshots.db`, `odds_hist.db`, `lineups.db`. No recursive grep over `data/`.
- **Holdout:** every extractor sets `HOLD = '2026-12-27'` and skips such games before reading plays (`s1_nhl_extract.py:20`, `s3_nfl.py:12`, `s4_ncaaf.py:9`). Three NHL games and eight NFL games were skipped this way. Shadow rows are written as of Dec 26 at the latest, and the writer refuses `--asof` values of 2026-12-27 or later.
- **Writes:** this report and `research/claude_architect/reports/CLA-535_scripts/` only, which holds the scripts, extracts, results and a README with golden values.
- **Source change during this brief:** the NHL API play-by-play used by CLA-068/513/514 (`research/nhl/cos050_cos051_2026-12-22/phys/pbp/`) is gone from disk. The backup_bot commit `0c6fdef9d` (00:20 PT Dec 28) archived 8 GB to Drive, and that is probably where it went (not verified). I used the ESPN NHL summaries instead. They cover about half of the 2026-27 schedule, with coordinates, an elapsed clock and participants.

## 2. The idea and its cross-sport form

The catalog rows NCAAB-05 and NCAAB-06 (`research/discovery/niche_micro_stats_catalog.md:90-91`) split possessions by how they start. A possession either begins in transition (after a steal or defensive rebound, with a quick first action) or becomes a settled half-court set. The claim is that a team's or player's mix of the two changes the scoring rate, the variance or the player share beyond what the price already has.

The transfer test therefore asks three questions in every sport:

- **(a) Persistence.** Is the possession-type mix a stable trait, or just noise?
- **(b) Mechanism.** Does the type change how well possessions convert?
- **(c) Price.** Once (a) and (b) hold, does the trait add anything to the production model or the Kalshi mid on the legs we actually bet?

| Sport | Transition analog | Half-court analog | Label source on disk |
|---|---|---|---|
| NBA | Steal or defensive-rebound start, first action within 8 s | Possessions past 8 s, split by shot clock | Rebuilt from ESPN play-by-play (CLA-163/253/254). No Synergy file. |
| NCAAB | Same: TS/TD steal and rebound transition, EM early after a make | HE/HM/HL half court by clock | Rebuilt from ESPN play-by-play (CLA-164/254). No Barttorvik, Synergy or hoop-math file. |
| NHL | **Rush attempt:** previous event within 4 s (rush4) or 8 s (rush8) in the neutral or own zone. **Turnover-rush:** a takeaway or opponent giveaway outside the offensive zone within 6 s | **Settled:** cycle, point shots, set play. **Rebound:** an attempt within 3 s of a same-team attempt. **Forecheck:** a turnover inside the offensive zone within 6 s | Rebuilt from ESPN NHL plays (this brief). No All Three Zones / Sznajder tracking on disk. |
| NFL | **Up-tempo:** "No Huddle" tag and the neutral snap-to-snap gap. **Sudden change:** a drive after an opponent turnover or turnover on downs | Huddle, slow neutral tempo | ESPN play text (tag) and clock (this brief). FTN and PFF are outside the readable directory. |
| NCAAF | Neutral tempo (snap gap) | Slow tempo | ESPN NCAAF plays (this brief). |
| MLB | Running game (stolen-base attempts, taking the extra base) and pitcher tempo | Station-to-station | Out of season. One day of Statcast; schedule files without events. Spec only. |

## 3. Results by sport

### 3.1 NBA (earlier briefs, nothing new run here)

- **Persistence.** CLA-163: transition share is 15.9% of possessions. Team split-half reliability is 0.60 for transition share and 0.88 for offensive possession length. A player's transition-scoring share is 0.40.
- **Mechanism.** The process is predictable: the CLA-253 tercile event model scored Brier 0.2410 vs 0.2548 for climatology. Expected possession length correlates −0.76 with the closing total, so the market already uses it.
- **Price, continuous features.** CLA-163: 0 of 114 walk-forward tests better by 2 SE, and 18 worse. CLA-254: 0 of 50 better than the mid.
- **Price, ask-defined cells.** CLA-349: 0 of 28 on 5,922 tracked legs at 85c+.
- **Same-game dependence.** Residual correlation within the same game is ±0.10 or less in every possession-type class (CLA-349). It is ±0.02 across 182,000 pairs (CLA-348).
- **Right tail.** Points at 1.6× a player's average happened 11.0% of the time against 12.1% priced. No possession-type cell finds breakouts.
- **Tail totals.** The high-transition tier looked fat-tailed through Dec 1 and was not fat-tailed after Dec 2 (CLA-349).
- **Open shadow lead (CLA-349 S1).** `*PROT` YES legs priced under 96c on transition-dependent scorers hit 37 of 53 (ask 89.1c). The contrast is −15.9 points, z −2.6 clustered by game and −1.9 clustered by slate. The rule that already blocks `*PROT` YES under 96c also blocks every leg this lead would flag.

### 3.2 NCAAB (earlier briefs)

- **Persistence.** CLA-164: transition-share split-half reliability is 0.71 (0.83 after Spearman-Brown), and late-clock share is 0.82.
- **Mechanism.** Steal transition scores 1.336 PPP and rebound transition 1.141, against 1.004 for late-clock half court. But half-court PPP and overall PPP correlate 0.975 across teams, and a type-mix expected PPP predicts no better than aggregate PPP (RMSE 0.1525 vs 0.1518).
- **Price.** 137 of 176 walk-forward tests raised Brier. On real Kalshi legs at 90c+, 0 of 63 tests beat the mid by 2 SE and 14 were worse.
- NCAAB legs stay excluded from live tickets in any case.

### 3.3 NHL (new): rush, forecheck and rebound vs settled attempts

**Classifier** (`s1_nhl_extract.py:120-160`). The attack direction for each team and period is the sign of the median x of that team's unblocked attempts with |x| > 25. A previous event's zone is read in the shooter's frame, with the blue line at x' = 25. The class labels are assigned at lines 132, 134, 148 and 152.

**Diagnostic** (`diag_nhl.py`, 10,134 attempts). Of the events within 4 s before an attempt:
- 2,334 were in the offensive zone, 94 in the neutral zone and 187 in the defensive zone.
- ESPN logs very few neutral-zone events, so a 4 s window tags only 2.1% of attempts as rush.
- The 8 s window, rush8, tags 7.5% and is the primary label. A charted rush share is usually quoted higher, but no charted file is on disk to check that (unverified).

**Table 3.3a: shares and conversion** (317 games, 26,418 unblocked attempts)

| Class | Share of attempts | Goals per attempt | SOG per attempt |
|---|---:|---:|---:|
| All | 100% | 7.59% | 65.7% |
| Rush8 | 7.51% | **8.67%** | — |
| Rush4 | 2.10% | 6.31% (n 555) | 75.3% |
| Turnover-rush | 0.84% | — | — |
| Rebound | 10.23% | — | — |
| Forecheck turnover | 4.86% | — | — |
| Settled | 82.8% | 7.25% | 65.7% |

The mechanism exists: rush8 attempts convert about 1.2× as often as settled ones.

**Table 3.3b: persistence** (split-half by game parity, 32 teams with 18–20 covered games each; 232 players with 20+ attempts per half)

| Trait | r (half vs half) | Spearman-Brown |
|---|---:|---:|
| Team attempts per game | 0.71 | 0.83 |
| Team attempts allowed per game | 0.54 | 0.70 |
| Team rush8 share | **−0.05** | — |
| Team rush8 per game | −0.04 | — |
| Team rush8 allowed per game | 0.07 | 0.14 |
| Team forecheck share | 0.35 | 0.52 |
| Team forecheck allowed per game | 0.21 | 0.35 |
| Team rebound share | 0.08 | 0.15 |
| Player rush8 share | **0.09** | 0.17 |
| Player attempts per game | 0.56 | 0.72 |

This is the same pattern as CLA-499 to 528: volume persists and type share is noise. Forecheck share is the only type trait with moderate persistence.

**Table 3.3c: game totals vs DraftKings close** (230 games, Nov 10–Dec 26, both teams with 5+ covered prior games; residual = goals − close)

| As-of game index | Slope (goals per SD) | z | Top-tercile residual | Over by 3+ (top / base) | 9+ goals (top / low tercile) |
|---|---:|---:|---:|---:|---:|
| Rush8 for + against, both teams | +0.07 | 0.47 | +0.34 | 20.8% / 21.3% | 20.8% / 15.8% |
| Forecheck for + against | +0.03 | 0.18 | +0.21 | 24.7% / 21.3% | 22.1% / 16.0% |
| Attempts for + against (placebo) | +0.08 | 0.44 | +0.08 | 21.8% / 21.3% | 20.5% / 17.1% |
| Goals for + against (placebo) | −0.11 | −0.68 | −0.07 | 20.8% / 21.3% | 20.8% / 19.7% |

All four are null. The low-rush tercile's under-by-3 rate of 22.4%, against 14.3% in the top tercile, is not backed by the slope or by persistence. Do not use it as a booster filter.

**Table 3.3d: walk-forward vs production v3 pmfs** (CLA-068 `joined.jsonl`)

- Test dates are Nov 20–Dec 21, 22 in all. The model is refit on each test date using earlier dates only.
- The baseline is the production log-odds plus a fitted intercept. Each feature model adds one standardised slope (`s2_nhl_analysis.py:216`).
- ΔBrier is in units of 1e-4, feature minus baseline; negative means the feature helps. z is clustered by date.

| Leg | n | Hit / pmf | p_rush | opp_rushA | team_rushF | opp_fcA | p_rush × opp |
|---|---:|---|---|---|---|---|---|
| SOG floor (largest k with P ≥ 0.80) | 1,882 | 86.6% / 86.1% | −0.42 (z −0.26) | +2.14 (0.98) | +1.22 (0.62) | +1.77 (1.50) | +0.16 (0.13) |
| SOG right tail (smallest k with P ≤ 0.20) | 5,525 | 12.5% / 11.6% | +0.32 (0.88) | −0.00 (−0.01) | +0.52 (1.93) | +0.09 (0.69) | +0.33 (1.11) |
| Points 1+, forwards | 3,662 | 40.1% / 37.2% | +0.16 (0.16) | −0.26 (−0.57) | −0.06 (−0.09) | +0.19 (0.32) | +0.21 (0.20) |

None of these tests reaches the fidelity bar. A 92% leg needs about 0.30 logit per SD to gain 0.0005 Brier (CLA-164); the fitted slopes here are 0.03–0.07. The pmfs are 1–3 points low on tails and points in this window, which is a known level drift. Possession type does not explain it.

**Table 3.3e: tracked Kalshi NHL points legs vs mid** (CLA-152 `legs_trk.jsonl`; 1,468 of 1,879 joined; walk-forward test Dec 8–17, n 749 in YES terms)

- Hit rate is 17.4% against a mid of 19.2%. Brier is 0.1279 for the raw mid and 0.1285 for the recalibrated baseline.
- ΔBrier (1e-4): p_rush −3.0 (z −1.07), opp_fcA −5.8 (z −0.94), p_rush × opp −2.6 (z −1.04), team_rushF +1.2 (z 0.86), opp_rushA +12.3 (z 1.37). None reaches 2 SE.
- **Side ≥85c** (677 legs, bet-side mid and outcome), with game-clustered z:

| Feature tercile | Low | Middle | High |
|---|---|---|---|
| p_rush, hit vs mid | 88.8% vs 89.7% (z −0.36) | 88.0% vs 89.8% (z −0.83) | 90.4% vs 89.5% (z +0.47) |
| opp_rushA, hit vs mid | 91.0% vs 89.6% (z +0.68) | 88.3% vs 89.6% (z −0.43) | 88.1% vs 89.9% (z −0.66) |

- One walk-forward tercile cell (high-p_rush players, YES points) had z −2.4. It is 1 of 15 cells, and the aggregate test is z −1.07, so it is not a lead.

**NHL verdict: rejected for every leg class.** The rush label has a real mechanism but no persistent carrier. Forecheck share persists moderately and is still priced.

### 3.4 NFL (new): tempo and no-huddle vs huddle; sudden-change drives

**Definitions** (`s3_nfl.py`):
- **Snap:** a Rush, Pass Reception, Pass Incompletion, Sack, Passing or Rushing Touchdown, Interception Return or Fumble Recovery play.
- **Neutral:** quarters 1–3, score within 8, and not inside the last 2:00 of the second quarter (`s3_nfl.py:76`).
- **Neutral gap:** the clock seconds between consecutive snaps in one drive, counted only when the earlier snap was a Rush or Pass Reception (running clock) and no penalty or timeout came in between. Gaps are kept if 0 < gap ≤ 60 (`s3_nfl.py:81`).
- **No-huddle share:** the share of snaps whose ESPN text contains "No Huddle". All 95 games have tags, so the feed is consistent; the tag share correlates −0.38 with the team-game gap.
- **Sudden change:** a drive that follows an opponent drive ending in INT, FUMBLE or DOWNS.

**Table 3.4a: persistence** (32 teams, split-half by game parity)

| Trait | r | Spearman-Brown |
|---|---:|---:|
| No-huddle share | **0.86** | 0.92 |
| Neutral gap (s) | **0.68** | 0.81 |
| Share of gaps ≤ 22 s | 0.42 | 0.59 |
| Snaps per game | 0.14 | 0.25 |
| Explosive (20+ yd) play rate | −0.49 | — |
| Sudden-change drives per game | −0.02 | — |
| Points per game | 0.25 | 0.40 |

Tempo is a stable team choice. Explosive rate and sudden-change counts are noise. Sudden-change drives scored 2.24 points per drive against 2.07 overall (324 drives), a small gain that most likely comes from field position (CLA-528 covers that).

**Table 3.4b: game totals vs nflverse close** (56 games, weeks 11–16)

| As-of index (both teams) | Corr with close total | Slope on total residual (pts/SD) | z | Slope on realised snaps | z |
|---|---:|---:|---:|---:|---:|
| Pace (−mean neutral gap) | 0.29 | +2.28 | 1.24 | +1.42 | 1.69 |
| No-huddle share | 0.19 | **+2.77** | **1.98** | +0.56 | 0.87 |
| Team pace on team-total residual (112 team-games) | — | +0.92 | 1.20 | — | — |

**Table 3.4c: no-huddle index terciles** (`s5_nfl_nh_cells.py`; cuts 0.101 and 0.159)

| Tercile | n | Mean residual | Over by 10+ | Under by 10+ |
|---|---:|---:|---:|---:|
| Low | 18 | +1.50 | 22.2% | 22.2% |
| Middle | 19 | −1.55 | 26.3% | 15.8% |
| High | 19 | **+5.13** | 21.1% | 15.8% |
| High, weeks 11–13 | 7 | +0.07 | 14.3% | 28.6% |
| High, weeks 14–16 | 12 | +8.08 | 25.0% | 8.3% |

The pace terciles look the same: mean residual +0.17 / −0.82 / +5.66, and over by 14+ 16.7% / 10.5% / 26.3%.

**Reading.** The over tilt rests on 19 games and is concentrated in the later weeks. It moves the mean but not the over-by-10 tail, which is what a NO Over booster depends on. At about 20 NFL looks in this brief it is not significant. I logged it as **shadow lead S-NFL-NH** (section 8).

**Table 3.4d: player rungs vs CLA-081 M2 model** (score test of one offset slope, clustered by game, weeks 10–16)

| Market and region | n (games) | Hit / model | Pace slope (z) | No-huddle slope (z) |
|---|---|---|---|---|
| Rush yards floor (p2 ≥ 0.6) | 346 (69) | 77.7% / 76.4% | +0.27 (1.44) | +0.17 (1.16) |
| Rush yards tail (0.03–0.25) | 779 (70) | 12.6% / 12.3% | −0.11 (−0.59) | −0.01 (−0.06) |
| Receiving yards floor | 797 (68) | 78.3% / 77.0% | −0.12 (−1.08) | +0.18 (1.87) |
| Receiving yards tail | 1,282 (68) | 14.0% / 12.7% | −0.10 (−0.76) | +0.08 (0.58) |
| Receptions floor | 770 (68) | 76.9% / 77.8% | −0.11 (−0.77) | +0.12 (1.18) |
| Receptions tail | 1,286 (68) | 9.7% / 10.8% | −0.15 (−1.03) | +0.13 (1.08) |

All 12 are null. The model already uses team volume and the closing total, and tempo is just one input to those. Snaps per game persist poorly (r 0.14), so the extra plays a fast-tempo team should run do not show up as a trait.

### 3.5 NCAAF (new): tempo

`s4_ncaaf.py` uses 314 ESPN summaries, with neutral defined as quarters 1–3 and a score within 14.

- **Persistence.** Neutral gap split-half r is **0.93** (Spearman-Brown 0.96) across 18 teams with 30+ gaps per half. This is the most stable possession trait measured in any sport.
- **Lined games.** 95 games (Nov 21–Dec 26) have as-of tempo for both teams.
  - The pace index predicts realised snaps: +5.25 per SD, z **4.87**.
  - It correlates 0.52 with the DraftKings close.
  - Its slope on the total residual is −0.91 points per SD (z −0.79). Over-by-17+ rates by tercile are 16% / 16% / 25%, mean residuals +4.95 / +1.28 / +2.13.
- **Verdict: priced.** The market sets the NCAAF total from tempo.
- **Feed check.** The string "no huddle" appears in 53% of NCAAF snaps (21,820 of 41,001). That looks like a feed convention rather than a charting label (unverified), so I did not use it.
- **Effect on legs.** Pace could matter for player volume floors in bowls with opt-outs. That falls under the CLA-062 who-sat and layoff work, not possession type.

### 3.6 MLB (spec only; nothing run)

- **Analog.** "Transition" maps to the running game: stolen-base attempts per opportunity, first-to-third and second-to-home rates on singles, and the hit-and-run. "Half court" maps to station-to-station scoring. A second analog is pitcher tempo (seconds between pitches under the pitch clock). Its link to outcomes runs through fatigue and command, which CLA-517 already covers as short starts.
- **Data.**
  - `research/mlb_specialist/samples/sc.csv` has one day of Statcast. It has `on_1b`/`on_2b`/`on_3b` and events, but runner advances can only be read from changes in base state.
  - `research/freebuff_runs/fbq530_work/raw/sched_2023..2025.json` are schedules with line scores only.
  - No 2026 MLB Kalshi legs exist before Opening Day 2027.
- **Expected effect.**
  - **Totals:** a few tenths of a run.
  - **Hitter total-bases floors and hits YES:** none. Stolen bases do not count toward total bases.
  - **K floors:** none.
  - **Runs/RBI props:** a small positive effect for fast leadoff hitters, almost certainly priced.
- **Test plan for April 2027.**
  1. Pull the Statcast season files for 2024–2026 to a non-database parquet.
  2. Build the team SB-attempt rate per opportunity and the extra-base-taken rate as of each date.
  3. Run split-half persistence.
  4. Run the walk-forward link to the total residual vs the close, and to runs 1+ props vs the mid.
  5. Promote only under the gates in section 8.
- **Prior:** null. This is the "volume persists, conversion is noise" family again.

## 4. The cross-sport pattern

1. **Type labels that are a team's choice persist:**
   - NFL no-huddle 0.86
   - NCAAF tempo 0.93
   - NBA possession length 0.88
   - NCAAB late-clock share 0.82
   - NHL forecheck 0.35
2. **Type labels that depend on what the opponent gives up, or on chance, do not:**
   - NHL rush share −0.05
   - NFL explosive rate −0.49
   - NFL sudden-change counts −0.02
   - NCAAB transition PPP 0.34
3. **Every stable choice trait is a tempo trait, and tempo is in the closing total:**
   - NBA possession length r −0.76 with the total
   - NCAAF pace 0.52
   - NFL pace 0.29
4. Once tempo is priced, the type mix adds nothing to player legs in any sport. CLA-164's measurement explains why: type-mix expected PPP equals aggregate PPP.
5. The only residual that remains is a weak, late-season NFL game-total tilt.

## 5. Impact by leg class (what changes and what does not)

| Leg class | Effect of possession-type features | Action |
|---|---|---|
| Protected `*PROT` YES star floors (NBA, NHL, NFL) | Null in all three sports. The NBA S1 lead is shadow only and already covered by the 96c+ rule. | No change. Every Kalshi parlay keeps Protected Picks; every YES player prop stays `*PROT`. |
| Right-tail breakouts | Null: NBA 11.0% vs 12.1% priced; NHL tail-rung ΔBrier ≥ 0 for all five features; NFL tails \|z\| ≤ 1.1 | No breakout selector from this family. |
| Independent extreme tail-total and spread boosters (NHL NO Over 9.5 and similar) | NHL rush and forecheck indices null on over-by-3 and 9+ goals; NBA and NCAAB tail tiers unstable; NFL no-huddle tilt moves the mean, not the 10+ tail; NCAAF priced | No booster filter. S-NFL-NH logged so a future NFL NO Over booster can be checked against it. |
| Dabble 16-leg accuracy | No cell beats the price, and the slip must stay at exactly 16 legs | No change to Dabble slip construction. |
| Combo multiplier efficiency | Same-game residual correlation ±0.02 to ±0.10 by class (CLA-348/349); NHL and NFL not re-run (no same-game pair panel on disk for ESPN NHL) | No dependence penalty or credit. If a safer ceiling rung is at its exposure cap, switch players rather than tighten the rung (unchanged). |
| Pre-bet and post-mortem audit | CLA-253: possession tags do not explain misses (6.2% vs 7.0% miss rate on 90c+ NO) | Optional context columns only (section 7). Never a veto. |

**Dollar view.** The family changes no ticket, so the expected dollar effect is $0.00.

## 6. Exact feature definitions

```
NHL (ESPN plays; attempt = type id 505/506/507; shootout excluded)
  dir(team, period) = sign(median x of team's attempts with |x| > 25), else -dir(opponent)
  x'(event)         = x(event) * dir(shooting team, period)
  prev              = immediately preceding play in the same period
  REB      : prev.type in {505,506,507,508} and prev.shooting_team == team and dt <= 3
  RUSH4    : not REB and dt <= 4 and x'(prev) < 25
  RUSH8    : not REB and dt <= 8 and x'(prev) < 25          # primary
  TO_RUSH  : RUSH4 and a Takeaway(team) / Giveaway(opp) within 6 s at x' < 25
  FC       : not REB/RUSH4 and a Takeaway(team) / Giveaway(opp) within 6 s at x' >= 25
  SETTLED  : otherwise
  team as-of (games before date D, >= 5 covered): rushF = rush8/g, rushA = opp rush8/g, fcF, fcA, attF, attA
  player as-of (>= 5 covered games): p_rush = (rush8 + 30*league_share) / (att + 30)
NFL (ESPN plays)
  neutral     : quarter in 1..3, |score diff| <= 8, not Q2 <= 2:00
  gap         : clock(prev snap) - clock(snap), prev snap in {Rush, Pass Reception}, same drive, no interruption, 0 < gap <= 60
  nh_share    : snaps with "No Huddle" in text / snaps
  team as-of  : mean gap and nh_share over >= 2 earlier games
  game index  : NH_IDX = nh_share(home) + nh_share(away), raw shares; tercile cuts 0.101 / 0.159
NCAAF: as NFL with |score diff| <= 14; as-of over >= 3 earlier games
```

The walk-forward routine (`s2_nhl_analysis.py:202-300`):

```
for each test date D >= start:
    train = rows with date < D ; test = rows with date == D
    a0    = argmax loglik( y ~ offset(logit p) + a )
    for f in features:
        z = (f - mean_train) / sd_train
        (a, b) = argmax loglik( y ~ offset(logit p) + a + b*z )
        p_f = sigmoid(logit p + a + b*z_test)
    dBrier_f = sum_D [ sum_test (p_f - y)^2 - (p_b - y)^2 ] / n
    z_f      = sum_D d_D / sqrt( G/(G-1) * sum_D (d_D - mean d)^2 )    # date-clustered
```

## 7. Shadow output schema (`cla535.ptype_xsport.v1`)

Written by `CLA-535_scripts/cla535_shadow.py`. `--selftest` passes; the Dec 26 file has 64 rows. Shadow only: no production reader, no gate input. NBA and NCAAB stay on CLA-254 `cla254.ptype.v1`.

| Field | Type | Sports | Meaning |
|---|---|---|---|
| `schema` | str | all | `cla535.ptype_xsport.v1` |
| `sport`, `asof`, `team`, `games` | str, date, str, int | all | Rows use games dated on or before `asof`. For slate D, write with `asof = D-1`. |
| `rush_share_for` / `_against` | float | NHL | Rush8 share of attempts, shrunk with 300 pseudo-attempts |
| `forecheck_share_for` / `_against` | float | NHL | Forecheck-turnover share |
| `rebound_share_for` | float | NHL | Rebound share |
| `att_pg_for` / `_against` | float | NHL | Unblocked attempts per game, the persistent volume context |
| `nohuddle_share`, `nohuddle_share_raw` | float | NFL | No-huddle share, shrunk with 3 games, and raw |
| `neutral_gap_s`, `snaps_pg` | float | NFL | Tempo context |
| `flags` | list[str] | all | Empty on team rows. Game rows from `game_flag_nfl()` may carry `NFL_NH_HI`. |
| `status` | str | all | `shadow_null` for NHL (failed), `shadow` for NFL |
| `note` | str | all | Human-readable provenance |

Game-row form: `{schema, sport:"NFL", kind:"game", home, away, nh_index, flags:["NFL_NH_HI"]|[], status:"shadow", action:"log only…"}`.

## 8. Shadow lead and promotion criteria

**S-NFL-NH (game totals only)**

- **Definition.** NH_IDX ≥ 0.159 (raw as-of no-huddle shares of both teams, at least 2 prior games each).
- **Current evidence.** +5.1 points mean residual in 19 games, slope z 1.98, carried by weeks 14–16.
- **Use while in shadow.** Log it next to any NFL NO Over tail-total booster candidate as context. Never veto a leg with it, never add one because of it, and never resize because of it.
- **Promotion requires all of the following, on games not yet opened.** Dec 27+ games are sealed until Blaine lifts the research hold, so this cannot start now.
  1. At least 40 new flagged games with the frozen cut, including the 2027 postseason or later seasons.
  2. The forward mean residual of flagged games minus unflagged games has **t ≥ 3.0** with game-level errors, and the over-by-10+ rate is at least 8 points above the unflagged rate.
  3. The effect survives a control for the closing total and for each team's points-per-game residual.
  4. On real Kalshi NFL total legs, the flag must improve Brier against the mid on the NO Over side at 85c+ asks, with at least 60 one-per-game legs.
  5. It is registered in the multiple-testing ledger under this brief's look count (section 9), paper-tested on single contracts first, and promoted only after Blaine sees it and says yes.

**NHL rush, forecheck and rebound shares and NBA/NCAAB type cells.** No lead. Do not re-test these labels without a charted source (All Three Zones, Synergy) that lifts persistence above r 0.5 for the share in question. Binomial noise alone caps NCAAB transition-share reliability at 0.87 (CLA-164), and the ESPN NHL feed logs too few neutral-zone events for a 4 s rush label.

**Family status.** I recommend marking the possession-type family (reconstructed or charted transition vs half court) **closed for leg selection in all six sports** in `hypothesis_families.jsonl`, with S-NFL-NH as its only open shadow item. I did not edit that file: this brief is read-only outside the report.

## 9. Multiple-testing ledger (this brief)

| Block | Looks |
|---|---:|
| NHL persistence (10 traits) and conversion table | 11 |
| NHL totals (4 indices × slope and tercile) | 8 |
| NHL production walk-forward (3 legs × 5 features) | 15 |
| NHL Kalshi walk-forward (5) and side ≥85c cells (2 × 3) | 11 |
| NFL persistence (7), sudden-change premium (1) | 8 |
| NFL totals slopes (7), nh and pace tercile tables (2), early/late split (2) | 11 |
| NFL player rung score tests (6 × 2) | 12 |
| NCAAF persistence and link (4) | 4 |
| **Total** | **80** |

At 80 looks, the single z 1.98 is what chance would produce. The family adds about 600 looks across CLA-163/164/253/254/348/349/535.

## 10. Verified vs unverified

**Verified** (computed in this session, reproducible from `CLA-535_scripts/`):
- Every NHL, NFL and NCAAF number above.
- The NHL extractor's SOG total of 17,355 from plays, against 17,349 in the box.
- The holdout skips (3 NHL games and 8 NFL games of Dec 27 PT or later).
- The shadow writer self-test and the Dec 26 rows.

**Taken from earlier reports and memory notes** (not re-run): every NBA and NCAAB number in 3.1–3.2.

**Unverified:**
- That the archived NHL API play-by-play went to Drive (inferred from the backup_bot commit message).
- That charted rush shares run higher than the ESPN-based 7.5%.
- The meaning of the NCAAF "no huddle" string.
- That the ESPN NHL subset (about half of games) is representative. It is a scheduled-feed subset, not a random sample.

**Limitations:**
- About 20 covered games per NHL team makes player shares noisy, although volume reached r 0.56 on the same sample.
- The NFL test covers 56 lined games and 6 weeks.
- No NHL or NFL same-game pair panel was rebuilt.
- MLB is untested.

## 11. Files

`research/claude_architect/reports/CLA-535_scripts/` holds `README.md` (golden values and run order), `s1_nhl_extract.py`, `s2_nhl_analysis.py`, `s3_nfl.py`, `s4_ncaaf.py`, `s5_nfl_nh_cells.py`, `cla535_shadow.py`, the probes and diagnostics, and these outputs:
- extracts: `nhl_types_games.jsonl`, `nfl_tempo_games.jsonl`
- results: `res_nhl535.json`, `res_nfl535.json`, `res_ncaaf535.json`, `res_nfl_nh_cells535.json`
- run logs: `s2_stdout.txt`, `s3_stdout.txt`
- shadow feed: `shadow_cla535_2026-12-26.jsonl`
