# CLA-536: Cross-sport transfer of CSW % (called strikes plus whiffs)

Claude Architect, Worker 4. Written December 28, 2026, 01:16–01:45 PT. Research and specification only: no bets, no RFQs, no production edits, no SQLite access, no Dec 27+ outcomes. All computation was done with inline `jq` (Python and DuckDB are refused in this runner); the Python below is a port that has **not been executed**.

Personas: **Devon** builds the analogs and tests, **Maya** red-teams them (section 11), **Sora** logs contrarian follow-ups (section 12).

---

## 0. Verdict

**CSW does not give a leg selector in any of the six sports. There are 0 promotions and 0 new shadow leads strong enough to forward-test as selectors.**

The idea behind CSW is that a pitcher who often wins a pitch without contact will strike more batters out, and that this per-pitch rate settles faster than strikeout counts. Part of that idea carries over and part does not:

1. **The trait carries over.** Every sport has a per-trial "won without the offence getting a clean try" rate that settles in a fraction of a season:
   - NFL QB sack rate: split-half r **0.40**.
   - NFL defence sack rate: **0.31**.
   - NHL centre faceoff %: **0.51**.
   - NBA forced-turnover rate: 0.62 (CLA-502).
   - NBA and NCAAB block rate: 0.68 and 0.53 (CLA-521).

   Interception rate is the accuracy-type contrast and is noise (r **0.02**), as the earlier cross-sport briefs found.
2. **The effect on legs does not carry over.** Every analog I tested here against a real price or a fair baseline is null:

| Sport | Analog tested here | Benchmark | Result (test period) | n |
|---|---|---|---|---|
| NFL | QB's own as-of sack rate; opposing defence's as-of sack rate | Box-score baseline, walk-forward 2020–23 → 2024–26 (weeks ≤15) | 85%+ passing-yard floors: Brier 0.1021 → 0.1019 for both tilts (Δ −0.0001 ± 0.0002). The QB tilt keeps its sign out of sample (−3.9 yd per pp, t −2.05); the defence tilt does not (+2.8 → +0.8 yd per pp, wrong sign) | 308 test legs; 2,586 QB-games |
| NHL | Team as-of centre faceoff % | Next-game shots-on-goal share residual | b −0.14, t −1.72 (wrong sign) | 803 team-games |
| NBA | Opponent "stop without a shot" composite (forced-TOV z + block-rate z) | Kalshi mid, legs with mid ≥ 0.85, fit Dec 3–14 → score Dec 15–25 | Brier 0.0709 → 0.0709 (Δ −0.00006 ± 0.00015) | 2,157 test legs |
| NCAAB | Combined as-of stop rate ((opp TOV + blocks) per opp possession) | DraftKings closing total | Slope −0.02 pts per unit (t −0.18); Nov +0.06 vs Dec −0.07 | 1,386 games |
| MLB | (native) CSW and its parts | Kalshi mid, 28,034 strikeout quotes (CLA-350) | CSW-family slopes null (largest \|z\| 1.5); every CSW veto drops winners (CLA-444) | cited |
| NCAAF | Sacks + hurries | QB yards | r −0.04 (CLA-502) | 246, cited |

3. **One structural lesson is worth keeping.** In MLB the useful part of CSW is the swinging strike, which the pitcher owns. The called strike also depends on the umpire and the batter, and it is noise (CLA-255: called strikes per pitch correlate −0.04 with next-start strikeout rate). The same split shows up in the NFL:
   - Of the QB's dropback losses, his **own** sack rate carries forward with a stable sign.
   - The **defence's** sack-forcing rate flips sign out of sample.
   - The per-trial rate owned by the player on the leg is the half that carries. The opponent's half is priced or noise.

   This is a **rule for building features, not a rule for selecting legs.** The size of the effect is −0.8 pp on an 85% floor per 1 SD of sack rate. That is far below what the mid already absorbs and below any detectable size.

**What changes in operations: nothing.** Do not add any CSW-family feature (or its cross-sport analog) as a veto, tie-break or rung gate on Kalshi tickets or Dabble slips. Keep it as a post-mortem tag only, and only with the hit-side base rate reported next to it (CLA-444 rule).

---

## 1. What CSW is and what "transfer" means

**Definition (MLB-01, catalog line 97).** CSW = (called strikes + swinging strikes [+ blocked swinging strikes]) / pitches. Foul tips are left out of the strict version. The repo's legacy builder counts them, which adds 1.07 pp on average and 0–3.06 pp per starter (CLA-070).

**Why it works in MLB.** A strikeout is the 3rd strike won without the ball going into play. CSW counts those wins per pitch, and there are about 90 pitches per start against about 6 strikeouts, so it settles roughly 15× faster than strikeout counts. CLA-255 found that CSW adds −0.00031 log loss per leg to a strikeout-rate baseline (z −2.1). All of that gain is the swinging-strike part; the called-strike part is about 0. CLA-350 then found that against the **Kalshi mid** the whole family is null (35 fits, largest |z| 1.5). The market already knows.

**The transferable mechanism, stated so each sport can test it.**

> A per-trial rate at which the player on the leg (or the unit opposing them) ends a trial without the offence getting a clean attempt settles faster than the count stat a prop settles on. Shrunk properly, it should forecast that count better than the count's own history.

Two tests per sport follow from that:
- **T1, persistence.** Is the rate a trait? Measured by split-half reliability, with an accuracy-type rate shown next to it as the control.
- **T2, leg lift.** Does the as-of rate move the hit probability beyond the price (or, where no prices are readable, beyond a fair baseline), walk-forward?

---

## 2. Analog map across the six sports

| Sport | CSW analog: per-trial "win without contact" | Owner | Prop it should move | Data in repo (jq-readable) | Prior expectation | Tested here |
|---|---|---|---|---|---|---|
| **MLB** | CSW, split into called (CS) and swinging (SwStr) | Pitcher (SwStr); pitcher + umpire + batter (CS) | Pitcher strikeout floors and NO ceilings; tail totals | `CLA-255_scripts/pg_20xx.jsonl`, `asof.jsonl`; `CLA-350_scripts/legs350.jsonl` (28,034 Kalshi K quotes) | Small; priced | Cited (CLA-165, 255, 350, 444) |
| **NFL** | Sack rate per dropback (sack is the strikeout of a dropback); incompletion rate | QB (own sack rate); pass rush (defence sack rate) | QB passing-yard floors; team totals | `data/raw/nfl_week_2020..2025.csv` + `_guardian_backfill/2026-12-26/nfl/nfl_week_2026.csv` | Small; QB-owned half persists | **Yes** (T1 + T2 walk-forward) |
| **NCAAF** | Sacks + TFL per dropback / play | Pass rush | QB yards, team totals | `data/raw/cfb/summary` (**holds sealed Dec 27+ games: filter on start time**) | Null (CLA-502 r −0.04) | Cited |
| **NHL** | Faceoff win % (a per-trial duel, settles fast); shot attempts that never reach the net (CLA-520) | Centre | Centre SOG/points; team SOG/goal totals | `data/raw/nhl_box/*.json` (500 games; **% only, no counts**) | Weak mechanism | **Yes** (T1 + mechanism T2) |
| **NBA** | Possession ended with no shot or a failed shot: forced TOV + blocks per opponent possession | Defence | Opponent star points/rebounds/assists floors; totals | `CLA-502_scripts/nba_legs502.jsonl` (`ofdt`), `CLA-521_scripts/nba_legs521b.jsonl` (`odbr`) — 10,685 Kalshi legs Dec 3–25 | Priced | **Yes** (T2 vs Kalshi mid, walk-forward) |
| **NCAAB** | Same composite per possession | Defence | Team/game totals, tails | `CLA-520_scripts/ncaab_tg.jsonl` + `ncaab_asof.jsonl` (DK close) | Null; earlier signs flip Nov→Dec | **Yes** (T2 vs DK close) |

---

## 3. Data, leakage controls, methods

- **Holdout.** No outcome on or after Dec 27, 2026 PT was read:
  - NFL 2026 is capped at **week 15**. Week 16 is Dec 24–28 and was excluded whole.
  - NHL rows are filtered to `gameDate < 2026-12-27`. One date in the file, Dec 27, was dropped.
  - NCAAB uses `d < "2026-12-27"` on the UTC tip. That also drops Dec 26 PT late tips, which is conservative.
  - The NBA leg extracts end Dec 25.
- **As-of.** Every feature uses only games strictly before the prediction game in the same season (cumulative sums emitted before the row's own values are added). League constants for the NFL come from 2020–2023 only.
- **Walk-forward.** NFL: fit 2020–2023 → test 2024, 2025, 2026 (weeks ≤ 15). NBA: fit Dec 3–14 → test Dec 15–25. NCAAB: Nov vs Dec sign check (too short for a fit/test fold beyond that).
- **Shrinkage (NFL).**
  - QB yards per dropback: m = 150 dropbacks toward the league mean.
  - QB sack rate: m = 200.
  - Defence sack rate and yards per dropback: m = 200.
  - Defence incompletion rate: m = 150 attempts.
- **Sample filters (pre-game, no look-ahead).**
  - NFL: QB with ≥ 3 prior games, as-of ≥ 25 dropbacks per game, and a defence with ≥ 3 prior games.
  - NHL: centre-games with time on ice ≥ 13 min and 0 < FO% < 1. Counts are not in the box, so FO% is a game-level proportion. The team version weights by time on ice.
  - NCAAB: both teams with ≥ 5 prior games.
- **Standard errors.**
  - NFL and NHL OLS are iid. Each row is one team-game, so clustering by game would change little.
  - NBA cells use binomial SE on the mid. The legs cluster in about 50 games per tercile, so true SEs are about 1.5× larger. That only strengthens the nulls.

---

## 4. Results by sport

### 4.1 NFL (fresh): sack rate is the "strikeout of a dropback"

**T1, persistence** (odd vs even weeks within a season, regular season 2020–2026 w ≤ 15; ≥ 150 dropbacks per half, mean about 257 per half):

| Rate | QB split-half r (n = 188 QB-seasons) | Defence split-half r (n = 224 team-seasons) |
|---|---|---|
| Sack rate (sacks / dropbacks) — **CSW analog** | **0.40** | **0.31** |
| Incompletion rate | 0.32 | 0.33 |
| "Defence win" = (sacks + incompletions) / dropbacks — closest full CSW analog | 0.41 | 0.36 |
| Interception rate — accuracy control | **0.02** | 0.17 |
| Yards per attempt | 0.54 | — |
| Yards per dropback | 0.56 | 0.21 |
| Dropbacks per game (volume) | 0.50 | — |

The CSW pattern reproduces. The no-contact-win rates are traits; turnover luck is not. On the defence side, the CSW-type rates (0.31–0.36) are **more** reliable than yards per dropback allowed (0.21). That was the reason to expect a lift. There was none.

**T2, effect on passing yards** (n = 2,586 QB-games; residual = yards − as-of baseline, where baseline = QB shrunk yards per dropback × as-of dropbacks per game × opponent shrunk yards per dropback allowed / league; residual SD 80.8 yd):

| Feature (pp deviation from league 6.26%) | Pooled slope, yd per pp (t) | Train 2020–23 | Test 2024–26 |
|---|---|---|---|
| QB's own as-of sack rate | −2.50 (−2.01) | −2.22 (−1.34) | **−3.88 (−2.05)** |
| Opponent defence's as-of sack rate | +2.51 (+1.70), wrong sign | +2.81 (+1.46) | +0.81 (+0.35) |
| Opponent defence's as-of incompletion rate | +1.20 (+1.81) | +1.98 (+2.34) | −0.14 (−0.13), flips |

SD of the QB sack-rate deviation is 1.28 pp, so 1 SD moves the baseline by about −2.8 yd. For an 85% floor (z ≈ 1.04, residual SD 80 yd), that is a **−0.83 pp** change in hit probability.

**T2 on legs, walk-forward.** For each test-period QB-game, I took the highest Kalshi-style rung in {150, 175, …, 300} whose baseline probability is ≥ 0.85, then scored the train-fitted tilts.

| Arm | n | Hit | Mean p | Brier | Δ Brier vs base (SE) |
|---|---|---|---|---|---|
| Base (no CSW analog) | 308 | 88.64% | 87.82% | 0.1021 | — |
| + QB sack-rate tilt (b = −2.22) | 308 | — | — | 0.1019 | −0.0001 (0.0002) |
| + Defence sack-rate tilt (b = +2.81) | 308 | — | — | 0.1019 | −0.0001 (0.0002) |

By QB sack-rate tercile (test):

| Tercile | Mean sack rate | Hit | Base p | Tilted p |
|---|---|---|---|---|
| Low | 4.96% | 89.2% | 87.7% | 88.4% |
| Mid | 6.04% | 91.3% | 87.8% | 87.9% |
| High | 7.19% | 85.4% | 88.0% | 87.5% |

The high-sack tercile runs −2.5 pp under its baseline (n 103, SE ≈ 3.3 pp, z ≈ −0.8). That is the right sign and not detectable. The defence sack-rate terciles are not monotone (89.2 / 85.4 / 91.3).

By season (test): 2024 89.0% vs 87.8%; 2025 92.2% vs 87.7%; 2026 85.6% vs 87.9%.

A side note on the baseline, not on CSW: the normal-residual baseline is shaped wrong by rung. Rung 150 hit 91.4% against a forecast of 87.9% (n 208), and rung 200 hit 73.7% against 87.2% (n 19). Any NFL passing-yard floor model must be calibrated **per rung**. This repeats the house rule that the mid is the leg probability.

**NFL verdict.** The trait is real, and the QB-owned half keeps its sign out of sample. The effect is about 1 pp per SD, the Brier change is null, and no Kalshi passing-yard quotes were joinable in this runner (`legs_all.jsonl` has 28 passing rows, none usable). **No selector.** Shadow field only.

### 4.2 NHL (fresh): faceoff % is a duel trait with no forward link

- 3,226 qualifying centre-games, Oct 16 – Dec 26, 2026; 101 centres with ≥ 8 games in each half.
- **Persistence.** FO% split-half r **0.51**, which approaches SOG's 0.63 on the same players. The SD of true FO% between players is about 5.6 pp.
- **Same game** (963 team-games). The team's time-on-ice-weighted centre FO% goes with its share of shots on goal: +0.135 SOG-share per unit FO% (t 4.29), and +0.07 goal-share (t 1.07). This is not forward evidence. Score effects and zone state cause faceoff location, so the link is partly reverse causation.
- **As-of → next game** (803 team-games, ≥ 5 prior games). The residual on next-game SOG share is b = −0.14 per unit as-of FO% (t −1.72). That is the **wrong sign**.
- **Mechanism bound.** Even taking the same-game slope at face value, 1 SD of as-of team FO% (3.75 pp) moves SOG share by 0.5 pp, about **0.3 shots per team per game**. On a 2+ or 3+ SOG floor that is under 0.1 pp per player.
- **Verdict.** A trait without a lever. There is no Kalshi SOG venue (CLA-520), and points and goal legs would need a far larger effect. **Closed.**

The other NHL CSW-type analog, the share of shot attempts that never reach the net, was settled in CLA-520. Only the blocked share for forwards beats the production SOG pmf, as a model or Dabble re-ranker.

### 4.3 NBA (fresh, against the Kalshi mid): opponent "stop without a shot"

- **Composite.** z(opponent as-of forced-TOV rate `ofdt`) + z(opponent as-of block rate `odbr`), averaged. The two parts correlate 0.11.
- **Panel.** 10,685 Kalshi NBA legs Dec 3–25 (points, rebounds, assists, threes), from the CLA-502 and CLA-521 extracts joined on game + player + market + threshold + side. 4,803 have mid ≥ 0.85.

| Side (mid ≥ 0.85) | Composite tercile | n | Hit | Mid | Hit − mid (pp, SE) | Dec 3–14 | Dec 15–25 |
|---|---|---|---|---|---|---|---|
| NO | Low stop | 1,134 | 91.80% | 90.80% | +1.0 (0.9) | +0.6 | +1.5 |
| NO | Mid | 1,134 | 91.09% | 90.91% | +0.2 (0.8) | −0.3 | +0.7 |
| NO | High stop | 1,134 | 92.24% | 90.96% | +1.3 (0.8) | +0.1 | +2.7 |
| YES | Low stop | 467 | 89.08% | 89.75% | −0.7 (1.4) | −0.6 | −0.8 |
| YES | Mid | 467 | 93.79% | 89.87% | +3.9 (1.4) | +3.7 | +4.1 |
| YES | High stop | 467 | 90.36% | 89.40% | +1.0 (1.4) | +1.3 | +0.5 |

- The NO side is flat across terciles. The rise in the late half is the known NO-side drift, which is present in every tercile.
- The YES side is **not monotone**: high minus low is +1.7 ± 2.0 pp, and that runs *opposite* to the story that a strong stop defence suppresses floors.
- The +3.9 pp middle cell is what a fishing expedition produces. It is the largest |z| (about 2.8, or about 1.9 with game clustering) among roughly 70 looks in this brief. I do not register it.
- **Walk-forward.** Per-side tercile shifts were fit on Dec 3–14 (2,646 legs) and applied to Dec 15–25 (2,157 legs). Brier is **0.0709 vs 0.0709** (Δ −0.00006, SE 0.00015).
- **Verdict.** Null against the mid, as CLA-502 found for forced TOV and CLA-521 for blocks. CLA-521's shadow lead F521-1 (assists NO 90c+ against low-block opponents) is not strengthened by adding forced TOV. Keep F521-1 as is.

### 4.4 NCAAB (fresh, against the DraftKings close): stop rate and tail totals

- **Panel.** 1,386 D-I games, Nov 16 – Dec 23, both teams with ≥ 5 prior games. The feature is the combined as-of stop rate: (opponent TOV + own blocks) per 100 opponent possessions, summed over both teams. Mean about 47.8, SD 5.1.

| Test | Result |
|---|---|
| OLS total residual (actual − close) on the combined stop rate | −0.02 pts per unit (t −0.18) |
| November (n 455) / December (n 931) | +0.06 (t 0.40) / −0.07 (t −0.64): the sign flips again (as in CLA-502's press test) |
| TOV part alone / block part alone | −0.03 (t −0.26) / +0.01 (t 0.07) |
| Under busts ≤ −15 by tercile (low / mid / high stop) | 91 / 87 / 76 of 462 (19.7 / 18.8 / 16.5%) |
| Over busts ≥ +15 by tercile | 85 / 85 / 71 of 462 |
| Same, December only, under / over | 56 / 61 / 59 and 52 / 57 / 41 of about 310 |

- High-stop games show fewer tails in **both** directions overall: 31.8% vs 38.1% of games beyond ±15, z ≈ −2.0. Nearly all of that comes from November (30.9% vs 45.7%). December is 32.2% vs 34.8% (z −0.7).
- **Verdict.** Null for the mean. The "variance squeeze" in both tails fails the December check. NCAAB is also excluded from live tickets. Logged for Sora only (section 12).

### 4.5 MLB (native; cited, not re-run)

| Finding | Source |
|---|---|
| Strict CSW 27.03% vs legacy builder 28.10% (foul tips); per-starter gap 0 to 3.06 pp | CLA-070 |
| CSW over a strikeout-rate baseline: −0.00031 log loss per leg (z −2.1). The gain is all swinging strike: CS/SwStr entered separately give −0.00072 (z −2.9) with CS ≈ 0. CS per pitch vs next-start K rate r −0.04 | CLA-255 (121,725 legs, 2024–26 folds) |
| 90%+ zone unchanged: floors 94.17% → 94.16%; NO ceilings 95.71% → 95.74% | CLA-255 |
| Against the Kalshi mid: 35 fits, largest \|z\| 1.5. Walk-forward SwStr tilt worsens Brier (z +2.0). YES floors at ask 85c+ hit 89.15% vs 89.19c mid (3,566 legs) | CLA-350 |
| Low-SwStr starters inside rule picks: 95.5% vs mid (+3.7, z 3.0); tier, rung and expected Ks move together, so the carrier is unknown. **Never tie-break toward high CSW.** | CLA-350 (shadow) |
| Every as-of CSW-family veto removes legs at or above their mid; the low-CSW veto drops 927 winners for 98 misses. Same-day CSW collapse tags 43% of misses but also 12.7% of hits | CLA-444 |
| No MLB Protected strikeout series exists in the placer, so every MLB K YES leg is shadow-only under the standing orders | CLA-350 |

MLB is out of season. Nothing here is live before 2027.

### 4.6 NCAAF (cited)

Sacks + hurries against QB yards: r −0.04 (n 246; CLA-502). Two traps: ESPN NCAAF box "rushing" includes sacks (CLA-503), and `data/raw/cfb/summary` holds sealed Dec 27+ bowl games. Bowl season makes as-of defence rates stale: 3–5 weeks off, with opt-outs. **Closed** for 2026 bowls. Revisit in 2027 weeks 4–12 only if the NFL QB-owned half ever clears a forward gate.

---

## 5. Impact on each priority

| Priority | Effect of the CSW family | Action |
|---|---|---|
| **Protected star floors (`*PROT YES`)** | NFL: −0.8 pp per SD on 85% floors (QB-owned), Brier null. NBA: opponent stop composite null against the mid. MLB: no Protected K series. | No change. The rules that already stand still decide: `*PROT YES` needs 96c+, the mid is the leg probability, and switch player beats a tighter rung. |
| **Right-tail breakouts** | No mechanism. High-CSW MLB ceilings run 0.8 pp *under* their rating (CLA-255). NFL low-sack QBs are not a breakout signal (tercile hit 89.2% vs 87.7%, n 102). | None. |
| **Independent extreme tail-total / spread boosters** | NCAAB both-tail squeeze fails December. MLB low combined-starter CSW dies under controls (CLA-444). NHL FO% has no lever. | None. NHL `NO Over 9.5` booster filters stay goalie, xG and referee based. |
| **Dabble 16-leg accuracy** | All 16 legs at 0.90 hit 18.53% of the time. A real +0.5 pp per leg would lift that to 20.25%, but no CSW analog shows a forward lift of even 0.5 pp. | No re-ranker. Exactly 16 legs, NHL slates after the 2:30 PM PT goalie reports, as before. |
| **Combo multiplier efficiency** | None. A selector that does not change hit probability against the mid only adds variance to which legs get chosen. | None. |
| **Pre-bet and post-mortem auditing** | Useful only as a two-sided tag. A same-day CSW collapse (MLB), a QB sacked ≥ 2 SD above his as-of rate (NFL), or a stop-rate spike (NBA) explains misses *and* appears on hits. | Add as `pm_tag` fields with hit-side base rates (schema in section 8). Never a veto. |

---

## 6. Exact feature definitions

All are as-of: computed from games strictly before the prediction game, same season unless stated.

```
# MLB (strict CSW; legacy variant kept for ablation)
csw_strict  = (CS + SWSTR + SWSTR_BLOCKED) / N_pitches
csw_legacy  = (CS + SWSTR + FOUL_TIP + MISSED_BUNT) / N_pitches
swstr_p     = shr(Σ SWSTR, Σ N; μ = league by role, m0 fitted on restored data, start 600)
cs_p        = shr(Σ CS,    Σ N; same)                 # stored, expected ≈ 0 weight

# NFL (QB-owned and defence-owned halves of the "dominance per dropback")
db          = pass_attempts + sacks_suffered
q_sk        = (Σ sacks + Lsk·200) / (Σ db + 200)          # Lsk = 0.0626 (2020–23)
q_defwin    = (Σ (sacks + att − cmp) + Ldw·200) / (Σ db + 200)
d_sk        = (Σ sacks forced + Lsk·200) / (Σ opp db + 200)
d_inc       = (Σ (opp att − opp cmp) + Linc·150) / (Σ opp att + 150)
q_ypd       = (Σ pass_yds + Lypd·150) / (Σ db + 150)      # Lypd = 6.712
d_ypd       = (Σ opp pass_yds + Lypd·200) / (Σ opp db + 200)
base_yds    = q_ypd · (Σ db / games) · d_ypd / Lypd
eligibility : prior games ≥ 3 (QB and defence), as-of db/game ≥ 25, regular season

# NHL
fo_team     = Σ_c fo%_c · toi_c / Σ_c toi_c   over centres with toi ≥ 13 min and 0 < fo% < 1
fo_asof     = mean of fo_team over prior games (≥ 5)
# replace with counts (faceoffWins/faceoffTaken) when the pbp archive is restored from Drive

# NBA
stop_comp   = ( z(opp forced-TOV per 100 poss, as-of) + z(opp blocks / opp 2PA, as-of) ) / 2
              z on the slate-window pool; tercile cut ±0.43

# NCAAB
stop_rate_t = (opp TOV + own BLK) / (opp FGA − opp ORB + opp TOV + 0.44·opp FTA)
stop_comb   = 100 · (stop_rate_A + stop_rate_B), both teams ≥ 5 prior games
```

---

## 7. Prototype (Python port, not executed: Python is refused in this runner; the executed versions are the jq programs in `CLA-536_scripts/README.md`)

```python
"""cla536_csw_xsport_shadow.py — shadow-only CSW-family tags. Never gates a ticket."""
import json, math
from collections import defaultdict

LSK, LYPD, LINC = 0.0625811, 6.712047, None   # NFL constants fitted 2020–2023 only
B_QSK = -2.22                                  # yd per pp, train fit; shadow only
RESID_MU, RESID_SD = -9.57, 80.08              # train residual of base_yds

def phi(z): return 0.5 * (1 + math.erf(z / math.sqrt(2)))

def nfl_asof(rows):
    """rows: QB-week dicts (s, w, pid, op, att, cmp, yds, sk) sorted by (s, w).
    Yields rows with strictly-prior QB and opposing-defence sums."""
    q = defaultdict(lambda: dict(sk=0, db=0, yds=0, n=0))
    d = defaultdict(lambda: dict(sk=0, db=0, yds=0, n=0))
    by_week = defaultdict(list)
    for r in rows: by_week[(r["s"], r["w"])].append(r)
    for key in sorted(by_week):
        wk = by_week[key]
        for r in wk:   # emit before update: no same-week leakage
            qa, da = q[(r["s"], r["pid"])], d[(r["s"], r["op"])]
            yield {**r, "q": dict(qa), "d": dict(da)}
        for r in wk:
            db = r["att"] + r["sk"]
            for acc in (q[(r["s"], r["pid"])], d[(r["s"], r["op"])]):
                acc["sk"] += r["sk"]; acc["db"] += db; acc["yds"] += r["yds"]; acc["n"] += 1

def nfl_leg(row, rung):
    q, d = row["q"], row["d"]
    if q["n"] < 3 or d["n"] < 3 or q["db"] / q["n"] < 25: return None
    q_ypd = (q["yds"] + LYPD * 150) / (q["db"] + 150)
    d_ypd = (d["yds"] + LYPD * 200) / (d["db"] + 200)
    q_sk  = (q["sk"] + LSK * 200) / (q["db"] + 200)
    d_sk  = (d["sk"] + LSK * 200) / (d["db"] + 200)
    base  = q_ypd * (q["db"] / q["n"]) * d_ypd / LYPD
    p0 = phi((base + RESID_MU - (rung - 0.5)) / RESID_SD)
    pq = phi((base + RESID_MU + B_QSK * (q_sk - LSK) * 100 - (rung - 0.5)) / RESID_SD)
    return dict(q_sk=q_sk, d_sk=d_sk, base=base, p0=p0, p_tilt=pq, dp_pp=100 * (pq - p0))

def shadow_record(sport, leg, feats, mid, tag_thresholds):
    """Emit one cla536.csw_xsport.leg.v1 row. `mid` is the Kalshi mid (leg probability)."""
    return {
        "schema": "cla536.csw_xsport.leg.v1", "sport": sport,
        "ticker": leg.get("ticker"), "side": leg.get("side", "yes"),
        "asof_utc": leg["asof_utc"], "tip_utc": leg["tip_utc"],
        "mid": mid, "features": feats,
        "p_shadow": None if feats.get("p_tilt") is None else feats["p_tilt"],
        "pm_tags": [t for t, f in tag_thresholds.items() if f(feats)],
        "action": "NONE",            # hard-coded: shadow only, never VETO/PROMOTE
    }
```

**Pseudocode for the post-mortem tag (two-sided, required by CLA-444):**

```
for each settled leg L in sport S:
    z = (realized_rate(L.player_or_unit, game) − asof_rate) / sqrt(asof_rate·(1−asof_rate)/trials)
    tag "csw_collapse" if z ≤ −2   (MLB SwStr; NFL QB sacks: z ≥ +2 on sack rate)
    report for each tag: share_of_misses, share_of_hits, lift = share_of_misses / share_of_hits
    a tag is informative only if lift ≥ 2 AND the as-of version moves hit−mid (it does not; see §4)
```

---

## 8. Shadow-output schema: `cla536.csw_xsport.leg.v1`

| Field | Type | Notes |
|---|---|---|
| `schema` | str | `cla536.csw_xsport.leg.v1` |
| `sport` | enum | `MLB, NFL, NHL, NBA, NCAAB, NCAAF` (no others) |
| `ticker`, `side` | str | Kalshi ticker, or the Dabble leg id with `venue` |
| `venue` | enum | `kalshi`, `dabble` |
| `asof_utc` | ISO | Latest data timestamp used; must be < `tip_utc` |
| `tip_utc` | ISO | |
| `mid`, `bid`, `ask`, `width_c` | num | `width_c = round((ask−bid)·100)` (CLA-350 float trap) |
| `features` | obj | One of: `{csw_strict, swstr_p, cs_p}`, `{q_sk, d_sk, q_defwin, base_yds}`, `{fo_asof}`, `{stop_comp, ofdt, odbr}`, `{stop_comb}` |
| `p_shadow` | num/null | Baseline-plus-tilt probability; never used for selection |
| `dp_vs_mid_pp` | num | `100·(p_shadow − mid)` |
| `pm_tags` | list | Post-game only: `csw_collapse`, `sack_spike`, `stop_spike` |
| `pm_tag_hit_base_rate` | obj | Share of **hits** carrying each tag in the same window (required) |
| `action` | const | `"NONE"` |
| `looks_ledger_id` | str | `CLA-536` (about 70 looks, section 10) |

Rows go to `research/claude_architect/reports/CLA-536_scripts/shadow_*.jsonl` only. Nothing reads them into the placer, the prewarm pool or Dabble.

---

## 9. Test plan and promotion criteria (forward only, 2027)

Nothing here is a candidate. These gates exist so a future brief does not re-open the family on weaker evidence.

| Gate | Requirement |
|---|---|
| G0, data hygiene | As-of timestamps < tip. Dec 27, 2026+ sealed until Blaine opens it. NFL weekly CSVs: drop the week that holds the seal date. NHL: faceoff **counts** from restored pbp, not %. MLB: strict CSW, with the legacy variant stored |
| G1, persistence | Split-half r ≥ 0.30 at the trial count used (met: NFL QB 0.40, NHL 0.51; defence 0.31 is marginal) |
| G2, beats the price | Leg panel against the **Kalshi mid** (not ask, not a box baseline), date- or game-clustered. Each tercile needs ≥ 4,050 legs to detect 2 pp at t ≥ 3 with p ≈ 0.9 (16,200 for 1 pp). Sign is stable in each half and each month |
| G3, walk-forward Brier | Δ Brier < 0 with z ≤ −3 on a pre-registered fold. Same direction on the untouched holdout (opened only with Blaine's yes) |
| G4, mechanism | Effect size consistent with the mechanism bound (NFL ≤ 1 pp per SD; NHL ≤ 0.1 pp). A larger measured effect is presumed to be a different carrier (rung, tier, expected volume) until shown otherwise |
| G5, paper-test | Single contracts, $1 stakes in plain dollars, ≥ 300 settled legs per arm, all versions counted in the multiple-testing ledger |
| G6, Blaine sign-off | Required before any live use. Even then, only as a Dabble substitute order or `*PROT` floor tie-break, never as a veto that removes legs at or above the mid |

**Registered forward checks (cheap, run on accrual; shadow only):**
- **F536-1 (NFL).** QB as-of sack-rate tilt on 2027 passing-yard floors at mid ≥ 0.85, against the Kalshi mid. Kill if after 600 legs Δ(hit − mid) between the high and low terciles is > −1 pp.
- **F536-2 (NCAAB).** Both-tail squeeze (|total − close| ≥ 15) in the high combined-stop tercile, Jan–Feb 2027. Kill if not z ≤ −2 in both months. Research only, given the NCAAB live exclusion.

---

## 10. Multiple-testing ledger (CLA-536)

| Block | Looks | Max \|z\| |
|---|---|---|
| NFL split-half rates (QB 7, defence 5) | 12 | — (descriptive) |
| NFL residual OLS (3 features × pooled/train/test) | 9 | 2.34 (defence incompletion, train; flips in test) |
| NFL floor walk-forward (2 arms, 6 terciles, 4 rungs, 3 seasons) | 15 | 0.8 |
| NHL (persistence 2, same-game 2, as-of 1) | 5 | 1.72 forward (same-game 4.29 is not a forward test) |
| NBA composite (6 cells × full/early/late, 1 walk-forward) | 19 | about 2.8 (YES middle tercile, non-monotone) |
| NCAAB (5 OLS, 18 tail counts, both-tail squeeze 3) | 26 | 2.6 (November squeeze only) |
| **Total** | **about 86** | about 2.8. The expected max \|z\| under the null for this many looks is about 2.5–3.0 |

Add these to the CSW family count: CLA-350 (about 210 cells) plus CLA-444 (101 looks) plus CLA-536 (about 86).

---

## 11. Maya (red team): what could make these nulls wrong, or the trait claims wrong

1. **The NFL baseline is not the market.** Beating a box-score baseline would not have been enough, and failing to beat it is weaker evidence than failing against the mid. Still, the measured effect (−0.8 pp per SD) sits under the mechanism bound, so a market test can only shrink it. The conclusion holds.
2. **Survivor filter in the NFL.** Rows need ≥ 1 dropback in the game. A QB benched or injured before his first dropback drops out. On Kalshi that leg would void rather than lose, so the filter matches settlement. Early-exit games with few dropbacks remain and count as misses, which is correct.
3. **The NFL split-half pairs odd and even weeks.** Opponent schedules are not balanced by halves, so the defence's r of 0.31 includes schedule noise. The QB's r of 0.40 includes his offensive line, which is a trait of the team, not of the player. Neither caveat helps the leg case.
4. **NHL faceoff % without counts.** A game-level % weights a 3-for-4 game like a 12-for-16 game. That lowers the measured reliability, so the true r is likely above 0.51. The forward link is wrong-signed regardless. Restored pbp counts could change the trait number, not the verdict, given the 0.3-shot bound.
5. **NBA cells cluster in about 50 games per tercile.** The binomial SEs are about 1.5× too small. The one cell with z about 2.8 falls to about 1.9 and is non-monotone. Rejected.
6. **NCAAB `ncaab_tg` possessions use FGA − ORB + TOV + 0.44·FTA from team boxes.** Team rebounds and turnovers are assigned per ESPN's conventions, which shifts levels but not ranks. The as-of feature is ranked, so the conclusion stands.
7. **Holdout.** NFL 2026 week 16 (Dec 24–28) was excluded whole, rather than splitting by date. This drops valid Dec 24–26 games too, which is conservative. No Dec 27+ row was read.

---

## 12. Sora (open exploration): 3 contrarian follow-ups

Copied into this report. I did not edit `research/dreamer/CONTRARIAN_BACKLOG.md` or `research/alpha_scanner/EXPLORATION_LOG.md`, because the brief allows writing only this report and its scripts.

1. **Variance, not mean.** In NCAAB, high-stop matchups had fewer ±15 tails in *both* directions in November (30.9% vs 45.7%), and December was weaker (32.2% vs 34.8%). If a stop-heavy game compresses possession-level outcomes, it should tighten the **distribution** around the close, not move the close. Test: the residual SD of the total by combined stop tercile, Jan 2027 forward. For tail-total NO boosters, a lower SD is the relevant lever. This is a hypothesis for Maya; NCAAB stays off live tickets.
2. **Owner-split rule as a generic feature filter.** In both MLB (swinging vs called) and the NFL (QB sack rate vs defence sack rate), the half owned by the player on the leg keeps its sign, and the half owned by the opponent or context does not. Before any future cross-sport brief builds an opponent-side feature, require the owner-side twin to pass G1–G2 first. That is a cheap pre-filter that would have saved several briefs in the CLA-499–528 family.
3. **Sack-rate hazard inside a game (survival framing).** A QB's in-game sack hazard after an early sack may cluster: offensive-line injury, script change. If the clustering is strong, live (not pregame) passing-yard floors after a 1st-quarter multi-sack start are mispriced. Test from NFL pbp when `play_by_play_*.csv.gz` is readable (this runner refuses gunzip). Tag: survival model, live-only, research.

---

## 13. Files

`research/claude_architect/reports/CLA-536_scripts/`:

| File | Rows | Contents |
|---|---|---|
| `nfl_qb_weeks.jsonl` | 4,240 | QB-week regular season 2020–2026 (2026 weeks ≤ 16 present; analyses drop week 16) |
| `nfl_qb_asof.jsonl` | 4,232 | Strictly-prior QB sums and opposing-defence sums (2026 week 16 removed) |
| `nfl_qb_feat.jsonl` | 2,586 | Eligible rows with shrunk features and `base` |
| `nhl_centre_games.jsonl` | 5,864 | Centre-game rows (FO%, SOG, TOI, team/opp SOG and goals); **includes 2026-12-27 rows, which every program filters out** |
| `nba_stop_composite_cells.json` | — | NBA tercile cells against the mid |
| `ncaab_stop_games.jsonl` | 1,386 | NCAAB games with as-of stop rates and the DK close |
| `README.md` | — | Inline jq programs exactly as run |

Inputs reused (read-only):
- `CLA-502_scripts/nba_legs502.jsonl`
- `CLA-521_scripts/nba_legs521b.jsonl`
- `CLA-520_scripts/ncaab_tg.jsonl` and `ncaab_asof.jsonl`
- `data/raw/nfl_week_*.csv`
- `data/_guardian_backfill/2026-12-26/nfl/nfl_week_2026.csv`
- `data/raw/nhl_box/*.json`

No SQLite file, no `-wal`/`-shm`, nothing on port `:8787`, and no production file was opened for writing.

---

## 14. Limitations

- No Kalshi NFL passing-yard quotes or NHL faceoff-linked legs were joinable, so NFL and NHL were judged against fair baselines and mechanism bounds, not prices.
- NHL faceoff counts are missing: the pbp archive is on Drive (`data/raw/nhl_pbp/ARCHIVED_TO_DRIVE.md`).
- The NBA panel covers 23 days.
- The Python prototype is unexecuted.
- MLB and NCAAF conclusions are cited, not re-run.
