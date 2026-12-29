# CLA-568 — Cross-sport transfer: candidate X handles for the "AI & Betting Alpha" list

Claude Architect, Worker 6. Written 2026-12-28; the session started at 02:27 PT. Research only: no bets, no RFQs, no SQLite database opened, no production file edited, nothing committed or pushed. Every game used was played before 2026-12-27, so the sealed holdout was not opened.

## 1. Verdict

**Do not transfer this idea to any sport as a leg-probability input. It works only as audit material: a claims gate, a check for leaks in snapshot tables, and one shadow tag on early tickets. 0 promotions. Dollar exposure change: $0.**

- **What the topic is.** It is a three-line heading of `research/discovery/external_models_gap_audit_2026-12-23.md` (lines 59–62). It names two NHL analytics accounts (@MoneyPuckdotcom, @EvolvingHockey) and six unverified brands. CLA-197 tested it in NHL and NBA, and CLA-476 ran the post-mortem. Read across sports, the idea is: *follow the public modeler for each sport, because the numbers they publish add information to the leg.* I tested that idea in all 6 sports on files already on disk.
- **Process: what the X list has produced.** Of 73 posts of interest, 2 are about one of our sports (1 NBA, 1 NFL). None is about NHL, NCAAB, NCAAF or MLB. The other 71 are about prediction markets in general, AI or tooling. The list produces ideas for how we evaluate, not facts about players or games.
- **Content: does a public modeler's rating beat the close?** I built the kind of rating these accounts publish: a same-season, opponent-adjusted team rating with a scoring-rate total, using only games played earlier. I then tested its disagreement with the closing line, walk-forward.
  - **NFL** (5,680 games, 1999–2026): walk-forward change in margin MSE +0.09 ± 0.23, cover Brier +0.0005 ± 0.0003, tail Brier 0.0000–0.0001. Null or slightly worse.
  - **NCAAB** (1,213 games): margin MSE change +0.35 ± 0.35, home-blowout tail Brier +0.0008 ± 0.0002 (worse).
  - **NBA** (188 games): every cell null.
  - **MLB** (7,433 test games, 2022–2025, against the de-vigged moneyline and total): side Brier change under 0.00005; total +0.0001 ± 0.0001.
  - **NCAAB, KenPom-style feature:** the as-of efficiency-margin twin adds nothing either. Slope −0.08 ± 0.06. When the twin and the close disagree by 4+ points, the twin's side covers 50.0% of 478 games.
- **Timing: where the information goes.** Public-rating information is real, but the market absorbs it between the open and the close.
  - MLB moneylines move toward the rating (t 8.5) and so do MLB totals (t 10.6). NCAAB spreads move toward the rating at z 2.8.
  - Against the *open*, the remaining edge is small and not significant: MLB t 1.3; NCAAB +0.57 points per SD, z 1.6.
  - Against the *close* it is gone: MLB t 0.9; NCAAB z −1.4.
  - So following a modeler could matter only for legs bought early, and even then the evidence is below every bar we use.
- **Leak canary.** Backtesting an end-of-season table, which is what a modeler's posted standings or leaderboards are, makes the rating look good when it is not. Against the spread it picks 65.0% in NFL (as-of version 50.8%) and 58.0% in NBA (as-of 48.4%). Any test of a posted table has to run this canary. Earlier briefs found the same with the paid snapshots: KenPom and Cleaning the Glass (CLA-085), PFF (CLA-118) and MoneyPuck (CLA-197).
- **Leg level (from earlier briefs):** MoneyPuck features on NHL 90c+ legs are null (CLA-197). No placed ticket failed because of anything these handles posted (CLA-476). NBA hit-rate lights and team-total anchoring are null (CLA-197, CLA-561). PFF coverage and pressure fields are null (CLA-118).

## 2. What was tested, and why this reading

Following an account cannot change a hit rate by itself. Three things can be tested:

| Question | Test | Section |
|---|---|---|
| Does the list surface anything about our six sports? | Posts and posts of interest by sport, from the X scout log | 4 |
| Does the kind of number a public modeler publishes add to the market? | As-of team rating minus the close, walk-forward, per sport; KenPom-style twin in NCAAB | 5–7 |
| If it adds anything, when is it priced? | Open-to-close move against the rating gap; outcome residual against the open and against the close | 8 |
| Can a posted table be backtested honestly? | Final-season rating vs as-of rating on the same games | 9 |

The handles themselves still cannot be checked: web access is withheld in this runner. As in CLA-197, I name the public models and brands for each sport, not guessed account spellings.

## 3. The analog in each sport

| Sport | Public models of the MoneyPuck / Evolving-Hockey kind (brands; X handles not verified) | What they publish | On disk | Leak status |
|---|---|---|---|---|
| NHL | MoneyPuck, Evolving-Hockey, Natural Stat Trick | xG, GSAx, starter probability, RAPM/GAR | MoneyPuck skater CSVs for 2025-26 (finished) and a Dec 24 snapshot; Evolving-Hockey snapshot in `data/_guardian_paid_feeds/evolving_hockey/`; as-of xG twins (CLA-120) | The 2025-26 file is clean; the snapshots leak |
| NBA | DARKO, Dunks & Threes (EPM), Cleaning the Glass, BBall Index | Player impact, per-stat projections, team four factors | CtG and BBI snapshots (`_guardian_paid_feeds/`), 344 ESPN 2026-27 summaries with DraftKings close | Snapshots leak (CLA-085) |
| NFL | nflverse/nflfastR EPA, PFF, FTN, nfelo-style ratings | EPA per play, grades, team ratings | `data/raw/nfl_games.csv` (1999–2026 closes), weekly player CSVs, PFF snapshot | PFF snapshot leaks (CLA-118) |
| NCAAB | KenPom, Bart Torvik (T-Rank), EvanMiya, Haslametrics | Adjusted efficiency margin, tempo, game predictions | KenPom snapshot (leaks), as-of box twin reproducing KenPom raw rates at r ≥ 0.9993 (CLA-061), DraftKings open/close for 2,233 games | Twin is clean |
| NCAAF | SP+, FPI, CFBD | Opponent-adjusted efficiency, win probability | 311 games from Oct 27 only (`CLA-062_scripts/gx.jsonl`); no early-season schedule | Too few games for an as-of rating |
| MLB | FanGraphs (Steamer, ZiPS, Stuff+), Baseball Savant, BP PECOTA | Projections, pitch quality, expected stats | SBR open/close moneylines and totals 2021–2025 (10,453 games, `CLA-046_scripts/sbr_clean.jsonl`); one day of Statcast; no FanGraphs projection file | Clean (as-of built here) |

## 4. Process test: what the list surfaces, by sport

Source: `CLA-197_scripts/posts.jsonl` (2,038 posts, scan dates Dec 16–26; no scan since). Posts of interest come from `tracked_authors.json` (73 ids, all found). A post's sport comes from keywords in its text and query, so the split is approximate.

| Bucket | Posts | Authors | Posts of interest |
|---|---|---|---|
| NBA | 116 | 74 | 1 |
| NFL | 51 | 32 | 1 |
| NHL | 49 | 12 | 0 |
| NCAAF | 10 | 9 | 0 |
| NCAAB | 1 | 1 | 0 |
| MLB | 0 | 0 | 0 |
| Prediction markets in general | 293 | 180 | 25 |
| Betting in general (odds, props, parlays) | 217 | 170 | 3 |
| Excluded sports (soccer, tennis, UFC) | 26 | 22 | 1 |
| Other (AI, agents, tooling) | 1,275 | 734 | 42 |

(Saved as `t0_posts_by_sport.json`. An earlier version of the keyword classifier with a few more NBA names moved about 10 posts between buckets; it gave the same posts-of-interest counts.)

- 97% of posts of interest are not about any one of our sports. MLB has no post at all; NCAAB has one.
- The tracked-author tiers are `high` 18, `medium` 15, `low` 8, `harness` 2, `seed` 2, `lead` 1, `microstructure` 1. None is sport-specific.
- Adding the sport modelers would change the list's mix. It would not change what the list is good for. Their posts that were captured (four by MoneyPuck, CLA-197 §5) are season tables, which section 9 shows cannot be backtested as posted.

## 5. Content test: as-of public-style rating against the close (NFL, NCAAB, NBA)

### 5.1 Method

For each game, using only games on **earlier dates** in the same season:

```
MOV_t      = mean(points for − points against) over team t's prior games
R_t        = MOV_t + mean over t's prior opponents o of MOV_o        (one-step SRS)
P          = R_home − R_away + H     H = mean home margin of all prior non-neutral games (0 if neutral)
Q          = (PF_home + PA_away + PF_away + PA_home) / 2              per-game means
E          = closing expected home margin (NFL spread_line; NBA, NCAAB, NCAAF −home spread)
L          = closing total
x  = P − E      y  = (home − away) − E       (side disagreement, margin residual)
xT = Q − L      yT = (home + away) − L       (total disagreement, total residual)
```

Each team needs a minimum number of prior games: NFL 4, NCAAF 4, NBA 10, NCAAB 6, NHL 15, MLB 20.

**Walk-forward.** Rows are sorted by date and cut into five equal blocks. Block k (k = 2…5) is predicted from a fit on blocks 1…k−1. The tests:

- margin and total MSE of `a + b·x` against an intercept-only model;
- cover Brier of `Φ((a + b·x)/σ)` against `Φ(a/σ)`;
- four tail events at 1.5σ of the training residual: over tail, under tail, home blowout past the number, away blowout past the number. Each is scored by tercile-of-feature rates against the pooled training rate, with tercile cuts taken from training.

Standard errors cluster by date. Negative ΔMSE or ΔBrier means the rating helps.

### 5.2 Results

| Sport | Games | Window | Slope of E on P | Side slope b ± SE | Total slope b ± SE | WF ΔMSE side | WF ΔMSE total | WF ΔBrier cover | Test n |
|---|---|---|---|---|---|---|---|---|---|
| NFL | 5,680 | 1999-10 to 2026-12-26 | 0.60 | +0.077 ± 0.033 | −0.118 ± 0.056 | +0.086 ± 0.225 | −0.044 ± 0.111 | +0.0005 ± 0.0003 | 4,544 |
| NCAAB | 1,213 | 2026-11-20 to 12-23 | 0.67 | −0.043 ± 0.032 | −0.029 ± 0.097 | +0.351 ± 0.345 | +1.107 ± 0.834 | −0.0001 ± 0.0005 | 970 |
| NBA | 188 | 2026-11-10 to 12-26 | 0.65 | −0.271 ± 0.164 | −0.091 ± 0.212 | +2.83 ± 4.79 | +5.76 ± 5.17 | −0.0016 ± 0.0043 | 150 |
| NCAAF | 28 | — | — | — | — | — | — | — | untestable |
| NHL | 0 with a line | — | — | — | — | — | — | — | untestable (33 games joined to an ESPN line, all short of 15 prior games) |

- The closing line already contains 60–67% of the rating, so the rating is not ignored by the market.
- NFL's in-sample side slope (+0.077, z 2.3) does not survive walk-forward: ΔMSE is +0.09 and cover Brier is worse. Across 28 seasons an in-sample t of 2.3 is a weak signal.
- NFL's total slope is *negative* (−0.118, z −2.1). When the team scoring averages say "over", the game lands slightly under the close, so the averages overshoot. Fading them does not pay walk-forward either (ΔMSE −0.04 ± 0.11).

### 5.3 Tail booster cells (the events that decide extreme tail-total and spread NO legs)

ΔBrier is the tercile model minus the pooled rate, out of sample. Rates are for the test blocks; `pA` is the pooled training rate.

| Sport | Event (1.5σ) | ΔBrier ± SE | Low tercile rate | Mid | High | Pooled training rate |
|---|---|---|---|---|---|---|
| NFL | Over tail (kills NO Over) | +0.0001 ± 0.0001 | 6.6% | 7.6% | 7.9% | 8.4% |
| NFL | Under tail | 0.0000 ± 0.0000 | 4.5% | 3.8% | 5.3% | 4.5% |
| NFL | Home blowout past number | +0.0001 ± 0.0001 | 6.3% | 7.0% | 7.8% | 7.5% |
| NFL | Away blowout past number | 0.0000 ± 0.0000 | 6.0% | 6.7% | 5.7% | 6.4% |
| NCAAB | Over tail | +0.0002 ± 0.0002 | 5.9% | 5.8% | 5.5% | 7.5% |
| NCAAB | Under tail | +0.0002 ± 0.0003 | 6.8% | 5.3% | 6.6% | 6.0% |
| NCAAB | Home blowout | +0.0008 ± 0.0002 | 8.6% | 6.1% | 11.5% | 7.7% |
| NCAAB | Away blowout | −0.0001 ± 0.0001 | 7.2% | 6.9% | 5.9% | 6.9% |
| NBA | Over tail | +0.0001 ± 0.0015 | 9.6% (52) | 2.6% (38) | 1.7% (60) | 8.8% |
| NBA | Under tail | −0.0004 ± 0.0006 | 0.0% | 5.3% | 10.0% | 2.8% |
| NBA | Home blowout | +0.0031 ± 0.0021 | 9.5% | 2.1% | 11.7% | 10.2% |
| NBA | Away blowout | +0.0024 ± 0.0011 | 0.0% | 4.2% | 1.7% | 5.3% |

- NFL's over-tail rate rises with the rating's total gap (6.6 → 7.9%). The spread across terciles is 1.3 points on an event of about 7.5%. On a NO Over leg priced near 92c that is under 1 point of hit probability either way, and it does not beat the pooled rate out of sample.
- NCAAB's over-tail rate fell from 7.5% in training to 5.5–5.9% in the test blocks in all three terciles. That is drift over the season, not the rating. The NCAAB home-blowout cell is worse than pooled at z +4; a rating gap does not mark NCAAB blowouts.
- NBA runs *backwards* on totals: a higher rating total gap brings fewer over tails and more under tails. That is regression to the mean on 150 games, and it reads as noise.
- Nothing here would change which NO Over or spread-NO booster we take. The booster's base rates stay with the CLA-550 σ-rung table.

## 6. MLB: as-of run-differential rating against the de-vigged moneyline and total

Walk-forward by season: train on all earlier seasons, test on the next. Model A is `logit(close p) + a`; model F adds `b·z`, where z is the standardized rating (side) or `Q − L` (total). Both are fit by Newton steps. The over event drops pushes. Games need 20 prior games per team.

| Season tested | Games | ΔBrier side | ΔBrier total (over vs de-vigged over price) |
|---|---|---|---|
| 2022 | 1,990 | 0.0000 | +0.0003 |
| 2023 | 2,057 | 0.0000 | 0.0000 |
| 2024 | 2,036 | 0.0000 | 0.0000 |
| 2025 | 1,350 | 0.0000 | −0.0001 |
| **All** | **7,433** | **0.0000 ± 0.0000** (base Brier 0.2419) | **+0.0001 ± 0.0001** (7,139) |

Last fitted coefficients: side b = +0.001 and total b = +0.011 logit per SD, which is close to zero.

Terciles of the rating's total gap, test seasons:

| Tercile | Games | Mean total residual (runs) | Total ≥ line + 3.5 |
|---|---|---|---|
| Low | 2,477 | +0.31 | 20.8% |
| Middle | 2,478 | +0.41 | 20.7% |
| High | 2,478 | +0.51 | 20.3% |

The residual leans the right way by 0.2 runs across terciles. The tail rate that decides a NO Over booster is flat (20.8 / 20.7 / 20.3%).

## 7. NCAAB: KenPom-style efficiency-margin twin against the close

`CLA-061_scripts/feat.jsonl` carries an as-of adjusted efficiency margin `em` for favourite and underdog. It is built from earlier box scores and reproduces KenPom's raw rates. The twin's predicted favourite margin is `(em_F − em_D) × n̂/100 + h`, with h = +3.2 when the favourite is at home, −3.2 when it is away, and 0 on neutral courts. Each team needs at least 5 prior games.

| Measure | Value |
|---|---|
| Games | 1,234 (from 2026-11-19) |
| Slope of the close spread on the twin | 1.06 (the market fully contains it) |
| Slope of the favourite's margin residual on (twin − close) | −0.083 ± 0.063 |
| Walk-forward ΔMSE (five blocks) | −0.08 ± 0.30 points² (n 987) |
| Twin and close differ by 4+ points: twin's side covers | 50.0% of 478 |

This is the closest analog on disk to "follow KenPom". It is priced. CLA-085 measured the leaky alternative: joining the Dec 26 KenPom snapshot to earlier games produces a total-residual correlation of 0.49 from the leak alone.

## 8. Timing: does the market move to the public number between open and close?

This is the one way a modeler's post could help a leg. If the number reaches the market late, a leg bought early on the wrong side of it loses value by the close.

| Sport | Games | Open-to-close move on rating gap | Outcome residual vs **open** on gap | Outcome residual vs **close** on gap |
|---|---|---|---|---|
| NCAAB spread (points; gap SD 7.9) | 1,213 | +0.115 ± 0.041 (z 2.8): +0.9 pts per SD toward the rating | +0.072 ± 0.046 (z 1.6): +0.57 pts per SD | −0.043 ± 0.032 (z −1.4) |
| MLB moneyline (logit; gap = rating residualized on the open, SD 0.81 runs) | 8,913 | +0.0119 ± 0.0014 per run (t 8.5) | +0.0082 ± 0.0062 win prob per run (t 1.3): +0.66 pp per SD | +0.0053 ± 0.0062 per run (t 0.9): +0.43 pp per SD |
| MLB total (runs; gap = Q − open total) | 8,913 | +0.059 ± 0.006 runs per run (t 10.6) | — | — |

- The market moves toward the public number before the close. The move is small: in MLB, about 0.3 points of win probability per run of gap.
- What remains against the open is below every bar we use (best t 1.6), and against the close it disappears.
- In NCAAB, 857 of 1,213 lines moved (mean absolute move 1.49 points). Among the 1,094 games where the gap was 4+ points, 28.9% moved toward the rating and 41.4% away from it. The positive slope therefore comes from the size of the moves toward the rating, not from how often they happen. That is another reason to keep this as an audit tag, not a rule.
- Kalshi legs are priced from the Kalshi mid at the moment we buy, and the mid follows the books (CLA-113: steam passes through one for one). For news, the measured lag is ESPN injury news reaching Kalshi 10–20 minutes later (CLA-114). That lag is a news-latency effect, not a modeler effect, and the X list carries no beat reporters.

**Consequence for "prefer pregame tickets placed early" (standing order):** placing early is still right for injury news and for Protected Picks availability. There is a cheap audit to add: record, for each early game-line leg, whether it sits against the public-style rating, and measure its CLV. That is shadow tag S568-1 (section 12).

## 9. Leak canary: why a posted table cannot be backtested as posted

Same games and same closes, two versions of the rating. The as-of version uses only earlier games. The "final" version is the end-of-season table, which is what a modeler's posted standings or leaderboard is.

| Sport | Games | As-of: slope, r, ATS side hit | Final table: slope, r, ATS side hit |
|---|---|---|---|
| NFL | 5,680 | +0.077, r 0.03, **50.8%** | +1.20, r 0.44, **65.0%** |
| NBA | 188 | −0.27, r −0.10, **48.4%** | +1.03, r 0.30, **58.0%** |
| NCAAB | 1,213 | −0.04, r −0.03, **49.5%** | +0.34, r 0.22, **50.8%** (season only 7 weeks old) |

The final table "beats" the spread by 14 points in NFL only because it contains each game's own result. The same leak inflated the MoneyPuck Dec 24 snapshot (CLA-197: −0.00018 against +0.00012 clean), the PFF snapshot (CLA-118: 3–4× effects) and the KenPom/CtG snapshots (CLA-085). Any claim built on a handle's posted table must pass the canary in section 12.3.

## 10. Leg-level evidence from earlier briefs (not re-run here)

| Sport | Content | Leg result | Source |
|---|---|---|---|
| NHL | MoneyPuck 2025-26 skater features, as-of xG and GSAx twins | Best Brier change on 90c+ legs −0.00005 ± 0.00005 on a base of 0.068; snapshot leak looks better | CLA-197 |
| NHL | Starter-probability prior | NO Over 9.5 at 93.0 / 92.7 / 92.5% across terciles | CLA-197 |
| NHL | Placed legs vs handle content | No handle-linked failure; placed legs 778, hit 85.7% against an 85.7c ask | CLA-476 |
| NHL | Low prior-season ixG on NO 2+ points at 90c+ | Shadow flag; 138 of 142 vs a 93.3c ask (selected from 21 cells). Its forward test needs graded games from Dec 27 on, which are sealed | CLA-197, CLA-476 |
| NBA | Last-5/10 hit-rate lights (Outlier, Props.cash) | Null on floors and NO ceilings | CLA-197 |
| NBA | Team-total anchor (Dimers) | Worse on floors (+0.00077 ± 0.00042); redundant | CLA-197, CLA-561 |
| NBA | `*PROT` YES floors by light | Green 87.7% vs red 86.5%; a light does not rescue a protected floor | CLA-193 |
| NFL | PFF coverage and pressure | Null in 144 tests; the snapshot leak inflates effects 3–4× | CLA-118 |
| NCAAB | Market team-total anchor at stat level | Large at the stat level (z −7.4) because the market supplies opponent and pace; not a leg edge | CLA-561 |
| MLB | Per-stat half-lives (DARKO-style) | Gain of 0.01–0.3% RMSE; null against prices | CLA-561 |

## 11. Per-sport transfer: analog, data, expected effect on leg hit probability, test plan

Expected effects are bounds from sections 5–8 and the briefs cited, measured on the legs we buy. They are not point estimates of an edge.

### NBA
- **Analog.** DARKO / EPM / CtG / BBI player and team numbers.
- **Data.** 344 games with a close (188 testable); CtG/BBI snapshots, which leak; the player-level tracker panel (CLA-053).
- **Expected effect on legs.** About 0 pp on `*PROT` YES floors and NO ceilings: lights null, anchor worse, team rating null. Under 0.5 pp on tail totals and spreads at n 150, sign unstable.
- **Test plan.** (1) Rebuild the team-rating test on 2025-26 plus 2026-27 once a 2025-26 closing table exists; nothing new until then. (2) If a dated player-projection feed is ever saved before tip (DARKO-type), score it on 90%+ legs with the CLA-197 two-model harness. Gate: claims gate (12.2). (3) Never score a snapshot without the canary.

### NFL
- **Analog.** EPA, nfelo-style team ratings, PFF grades.
- **Data.** 28 seasons of closes (best on disk); PFF snapshot (leaks); weekly player CSVs.
- **Expected effect on legs.** About 0 pp on game-line legs (cover Brier +0.0005, worse). Over-tail rate spread 1.3 pp across terciles but no out-of-sample gain, so under ±1 pp on a NO Over booster. PFF null on receiving legs. `*PROT` YES runs −8.6 pp against the ask on 59 legs (CLA-550), and no public rating speaks to that.
- **Test plan.** (1) Swap the margin rating for an as-of EPA-per-play rating from the weekly CSVs (CLA-066 extract) and rerun sections 5–6 by season. Pre-register: walk-forward ΔBrier on cover ≤ −0.0005 with z ≤ −2 in both halves of the seasons. (2) Run the leak canary on any season-level EPA table.

### NHL
- **Analog.** MoneyPuck / Evolving-Hockey xG, GSAx, starter probability.
- **Data.** Clean prior-season MoneyPuck file; leaky snapshots; 3,224 games with goals (2024-26) but only 33 joined to an ESPN line, so game-level tests against a market are impossible on disk. The rating does carry content: it correlates 0.16 with the home win over 2,475 games, but there is no market to test it against.
- **Expected effect on legs.** About 0 pp on 90c+ points NO (CLA-197). The low-ixG cell is a ranking tie-break only, and it waits for unsealed data.
- **Test plan.** (1) Archive NHL closing moneylines and totals daily (ESPN scoreboard already holds DraftKings lines) so section 5 can run; this is a data gap, not a model gap. (2) Grade the CLA-197 low-ixG flag only when the holdout policy allows Dec 27+ results.

### NCAAB
- **Analog.** KenPom / T-Rank adjusted efficiency.
- **Data.** Best twin on disk (r ≥ 0.9993 to KenPom raw rates); DraftKings open and close for 2,233 games.
- **Expected effect on legs.** About 0 pp against the close: slope −0.08 ± 0.06, 50.0% at 4+ point gaps. NCAAB is excluded from live tickets anyway, so this only affects Dabble and research. Against the open, the twin's information is +0.57 pts per SD (z 1.6), which is too weak to use.
- **Test plan.** Keep as a research row only. If Dabble ever takes NCAAB lines early, log the open-gap tag (S568-1) and score CLV. Do not use `--include-ncaab`.

### NCAAF
- **Analog.** SP+ / FPI.
- **Data.** Only 311 games from Oct 27. An as-of rating needs the whole season (28 games qualify).
- **Expected effect on legs.** Unknown; untested.
- **Test plan.** Needs a full 2026 FBS schedule with scores from week 1 (ESPN scoreboard archive or CFBD) before anything can be run. Bowl games add opt-outs (CLA-531: priced). Until then, no change.

### MLB
- **Analog.** FanGraphs projections, Statcast expected stats, team run differential.
- **Data.** 10,453 games with open and close (2021–2025); no projection files.
- **Expected effect on legs.** 0.0000 Brier on the side; +0.0001 on totals; flat over tail. The rating moves the line before the close (t 8.5 and 10.6) but leaves under 1 pp against the open (t 1.3). K floors and outs legs already have their own specialist (CLA-031/070), and pitcher-level projections were not tested here.
- **Test plan.** (1) Pitcher-level: as-of K% and CSW from the Statcast pipeline against Kalshi K rungs, already a family (CLA-536, CLA-537: null). (2) Season-level FanGraphs projections are pre-season numbers, so they are leak-free for April–May, and that window is the one worth a test once 2027 opens.

## 12. Spec (shadow and audit only)

### 12.1 Feature definitions

```
feature PUB_RATING_GAP (game lines; all six sports; computed pre-game only)
  inputs   : completed games of the same season with game date < slate date (no same-day games)
  MOV_t    = mean(points_for - points_against) over team t's prior games
  R_t      = MOV_t + mean_{o in prior opponents of t} MOV_o
  H        = mean home margin over all prior non-neutral games in the sport
  P        = R_home - R_away + (0 if neutral else H)
  Q        = (PF_home + PA_away + PF_away + PA_home) / 2
  gap_side = P - E_entry       E_entry = market expected home margin at leg entry
  gap_tot  = Q - L_entry
  min games: NFL 4, NCAAF 4, NBA 10, NCAAB 6, NHL 15, MLB 20 per team; else null
  MLB/NHL  : E_entry from the de-vigged moneyline; gap_side = P residualized on logit(p_entry)
```

```
tag S568-1 EARLY_AGAINST_RATING (audit only)
  universe : Kalshi game-line legs (spread, total, moneyline) and Dabble game lines,
             entry time >= 3 h before scheduled start
  side_dir : +1 if the leg wins when the home side outperforms E_entry, -1 otherwise (totals: over = +1)
  against  : side_dir * gap > 0 is "with", < 0 is "against"; |gap| >= 1 SD of the sport's gap
             (SD table: NFL 4.8 pts, NBA 5.1, NCAAB 7.9, NCAAF 8.9; MLB/NHL logit units from training)
  output   : tag only. No veto, no stake change, no probability offset.
```

### 12.2 Claims gate for any handle on the list (extends CLA-197 §9.2)

A post is logged as a gradable claim only if all of these hold:
1. It states a probability, a projected stat with a line, or a spread or total number.
2. It names a game in NBA, NFL, NHL, NCAAB, NCAAF or MLB. Anything else is dropped, including soccer, tennis and UFC.
3. `created_at` is before that game's start.
4. The ledger stores the Kalshi mid and the book line at `created_at` and at close. This lets the timing test (section 8) run per handle: did the market move to the claim after it was posted?

Everything else is logged and not triaged.

### 12.3 Snapshot leak canary (required before any posted table is scored)

```
for a table T with an as-of date t_T, scored on games g:
  if any g.date <= t_T: compute the same feature from an as-of twin (prior games only)
  report ATS side hit and Brier for both versions on the same games
  FAIL if snapshot - twin > 3 pp ATS, or snapshot Brier gain > 2x twin gain, or a sign flip
  a FAIL marks every result from T as leaky; it may not enter the multiple-testing ledger as evidence
```

Calibration values from section 9: NFL +14.2 pp (fail), NBA +9.6 pp (fail).

### 12.4 Shadow-output schema

`research/shadow/s568_pub_rating_gap.jsonl`, one row per eligible leg:

| Field | Type | Meaning |
|---|---|---|
| `schema` | string | `cla568.pub_rating_gap.v1` |
| `slate_date`, `sport` | string | Six core sports only |
| `leg`, `market`, `side` | string | Ticker or Dabble leg id; `spread`, `total`, `ml`; side |
| `entry_ts`, `start_ts` | ISO time | `entry_ts < start_ts` required |
| `hours_before` | number | (start − entry) in hours |
| `E_entry`, `L_entry`, `p_entry` | number or null | Market at entry |
| `P`, `Q`, `nh`, `na` | number, int | Rating values and prior-game counts |
| `gap_side`, `gap_tot`, `gap_sd` | number | Gaps and the sport's SD |
| `tag` | `with`, `against`, `neutral` or null | S568-1 |
| `E_close`, `L_close`, `p_close` | number or null | Filled at start |
| `clv` | number or null | Close minus entry in probability points for the leg's side |
| `result` | 1, 0 or null | Filled by the grader, only once the holdout policy allows |
| `canary` | string | `asof` always; a snapshot-sourced row is rejected |

### 12.5 Prototype (pseudocode; the jq programs in the scripts README are the executed reference)

```python
MIN_G = {"nfl": 4, "ncaaf": 4, "nba": 10, "ncaab": 6, "nhl": 15, "mlb": 20}
GAP_SD = {"nfl": 4.81, "nba": 5.12, "ncaab": 7.88, "ncaaf": 8.87}

def ratings_asof(games, slate_date):
    """games: completed same-season games with date < slate_date."""
    T = {}
    for g in games:
        for t, o, pf, pa in ((g.h, g.a, g.hs, g.as_), (g.a, g.h, g.as_, g.hs)):
            s = T.setdefault(t, {"n": 0, "m": 0.0, "pf": 0.0, "pa": 0.0, "op": []})
            s["n"] += 1; s["m"] += pf - pa; s["pf"] += pf; s["pa"] += pa; s["op"].append(o)
    mov = {t: s["m"] / s["n"] for t, s in T.items()}
    R = {t: mov[t] + sum(mov[o] for o in s["op"]) / len(s["op"]) for t, s in T.items()}
    nonneu = [g for g in games if not g.neutral]
    H = sum(g.hs - g.as_ for g in nonneu) / len(nonneu) if nonneu else 0.0
    return T, R, H

def tag_leg(leg, T, R, H, sport):
    th, ta = T.get(leg.home), T.get(leg.away)
    if not th or not ta or min(th["n"], ta["n"]) < MIN_G[sport]:
        return None
    P = R[leg.home] - R[leg.away] + (0.0 if leg.neutral else H)
    Q = (th["pf"] / th["n"] + ta["pa"] / ta["n"] + ta["pf"] / ta["n"] + th["pa"] / th["n"]) / 2
    gap = (P - leg.E_entry) if leg.market != "total" else (Q - leg.L_entry)
    sd = GAP_SD.get(sport)                      # MLB/NHL: logit-unit SD from training
    if sd is None or abs(gap) < sd:
        tag = "neutral"
    else:
        tag = "with" if leg.side_dir * gap > 0 else "against"
    return {"P": P, "Q": Q, "gap": gap, "gap_sd": sd, "tag": tag}
```

For totals, use the total-gap SD table (NFL 3.03, NBA 4.67, NCAAB 5.27, NCAAF 5.23, MLB 0.91 runs) in place of `GAP_SD`. This was not executed (Python is refused in this runner) and does not touch production code.

### 12.6 Promotion criteria

**S568-1 as a pre-bet warning** (it never becomes a veto or an offset). All of these must hold:
1. At least 300 tagged early game-line legs (`against` plus `with`) over at least 20 dates, with every sport counted separately. NCAAB counts for Dabble only.
2. `against` legs have mean CLV ≤ −1.0 probability point, with a date-clustered 95% upper bound below 0.
3. `against` legs' realized hit rate minus entry price is at least 2 points worse than `with` legs, z ≤ −2, in both halves.
4. Forward t-stat ≥ 3.0 on criterion 3 (standing promotion bar). Blaine must sign off before anything changes on a ticket.

**Kill rule:** after 150 tagged `against` legs, stop if mean CLV is above 0 or the hit-rate gap is positive.

**Handle as a probability source:** unchanged from CLA-197 §9.5. That means at least 200 graded pre-game claims over at least 20 dates, a Brier score below our last pre-game mid at z ≤ −2 in both halves, and the snapshot canary passed. No account is close.

### 12.7 Impact on the brief's priorities

| Priority | Finding |
|---|---|
| Protected star floors (`*PROT` on every YES player prop) | No public rating separates them (CLA-193 lights; NFL/NBA `*PROT` deficits come from price, not rating). `*PROT` stays mandatory; no change. |
| Right-tail breakouts | No player-level public number tested here. MoneyPuck and lights are null (CLA-197). |
| Independent extreme tail-total/spread boosters | Rating terciles do not beat pooled tail rates in NFL, NCAAB, NBA or MLB (section 5.3, 6). Keep the CLA-550 σ-rung table. When a safer rung is at its exposure cap, switch to another game or player; never drop to a tighter rung. |
| Dabble 16-leg accuracy | Game-line rating null against the close, so it cannot improve a 16-leg slip. Dabble NHL features do not sort legs (CLA-476). Slips stay at exactly 16 legs. |
| Combo multiplier efficiency | No leg moves above its price, so no multiplier gain. |
| Pre-bet and post-mortem auditing | This is where the list helps: the claims gate (12.2), the snapshot canary (12.3) and S568-1 CLV logging (12.4). |

## 13. Multiple-testing ledger

37 versions in this brief, plus 3 diagnostic canary rows:
- section 5: 3 sports × 7 walk-forward metrics = 21, plus 2 in-sample slopes × 3 = 6;
- section 6: 2 plus 1 tercile table;
- section 7: 2;
- section 8: 5;
- section 9: 3 diagnostic rows, which are not evidence and are not counted.

No cell was selected for promotion.

## 14. Limits

- Handles were not checked on X; brand names are listed, not account spellings.
- The ratings are a simple one-step SRS plus scoring averages. KenPom, SP+ and DARKO are better than this. The NCAAB KenPom-style twin covers the best-known case, and the market contains it fully (slope 1.06). A better rating would show a larger move toward it before the close, not necessarily more edge left against the close.
- Sport tags in the X log come from keywords and are approximate. The posts-of-interest count (2 of 73) is robust because it covers so few posts.
- NBA has 188 testable games, NCAAF 28 and NHL 0 with a line. Those rows are underpowered or untestable, not null.
- NHL moneylines were converted from the favourite price only, with a flat 2.2-point vig cut. Only 33 games joined, and none was used in a test.
- MLB doubleheaders share a date|home|away key in the timing join, so one of the two games may be lost or mismatched (at most about 1% of rows).
- The open-to-close test uses books' lines, not Kalshi quotes. Kalshi follows the books (CLA-113), but Kalshi's own open-to-close path was not measured.
- No result from games on or after Dec 27, 2026 was opened. The CLA-197 forward test therefore remains pending.

## 15. Files

`research/claude_architect/reports/CLA-568_scripts/`:

| File | Rows | Content |
|---|---|---|
| `g_nfl.jsonl`, `g_nba.jsonl`, `g_ncaab.jsonl`, `g_ncaaf.jsonl`, `g_mlb.jsonl`, `g_nhl.jsonl` | 7,506 / 344 / 2,757 / 311 / 10,453 / 3,224 | Unified game tables `{sp,s,d,h,a,hs,as,E,L,neu}` (MLB/NHL `pm`; MLB `tp`) |
| `r_nfl.jsonl`, `r_ncaab.jsonl`, `r_mlb.jsonl`, `r_small.jsonl` | same | Plus as-of `P, Q, Rh, Ra, H, nh, na` (`r_small` = NBA, NCAAF, NHL) |
| `t1_rating_vs_close.json` | 5 | Section 5 results |
| `t1_mlb.json` | 1 | Section 6 results |
| `t2_ncaab_kenpom_twin.json` | 1 | Section 7 results |
| `t3_leak_canary.json` | 3 | Section 9 results |
| `README.md` | — | Programs as run, check values |
