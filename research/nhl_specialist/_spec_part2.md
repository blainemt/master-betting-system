
## 3. Five-mode NHL fat-tail taxonomy

**Attribution rule.** Each bust goes to the mode of its *decisive* event, in this priority: OT, then EN/pulled-goalie, then PP, else discrete. "Involved" and "necessary" shares are also reported. "Necessary" means that removing that event type would have kept the leg a hit.

### Shares of busts

**A. Real Kalshi prop busts ≥0.80 (94 NO legs: PTS 66, GOAL 18, AST 10)**

| Mode | Decisive share | Involved | Necessary |
|---|---|---|---|
| M1 discrete (EV goal / assist) | 53/94 = **56.4%** | — | — |
| M2 PP (decisive event on PP) | 22/94 = **23.4%** | 46/94 = 48.9% | 38/94 = 40.4% |
| M3 EN / pulled-goalie | 12/94 = **12.8%** | 18/94 = 19.1% | 14/94 = 14.9% |
| M4 3v3 OT | 6/94 = **6.4%** | 6/94 = 6.4% | 7/94 = 7.4% |
| Settlement mismatch | 1/94 = 1.1% | | |
| M5 context: opposing backup starter | 35/94 = 37.2% | | |
| M5 context: game total ≥ 8 | 50/94 = 53.2% | | |

- The decisive event was a secondary assist in 24/94 (25.5%). 44/94 (46.8%) included at least one secondary assist.
- ≥0.90 subset (23 busts): M1 13 (56.5%), M2 4 (17.4%), M3 3 (13.0%), M4 3 (13.0%).
- By family:
  - AST NO: 4 of 10 busts were EN-decisive.
  - GOAL NO: 13 of 18 were plain EV goals.

**B. Model points-NO rows ≥0.80 (1,408 busts, PBP-attributed)**

| Mode | ≥0.80 | 0.80–0.899 | ≥0.90 |
|---|---|---|---|
| M1 discrete | 973 = **69.1%** | 72.8% | 62.1% |
| M2 PP | 231 = **16.4%** | 15.5% | 18.0% |
| M3 EN | 164 = **11.6%** | 9.1% | 16.4% |
| M4 OT | 40 = **2.8%** | 2.5% | 3.5% |

Involved in ≥0.80 busts: secondary assist 46.0%, any PP 33.9%, any EN 16.7%, any OT 3.7%.

By line, ≥0.80:

| Line | M1 | M2 PP | M3 EN | M4 OT | Secondary assist involved |
|---|---|---|---|---|---|
| 0.5 | 93.7% | 3.1% | 3.1% | 0% | 35.0% |
| 1.5 | 60.1% | 22.2% | 13.9% | 3.8% | 49.3% |
| 2.5 | 40.6% | 27.6% | 25.3% | 6.5% | 61.8% |

**C. Spreads and totals**
- Favorite +1.5 busts ≥0.80 (20):
  - EN-necessary (the dog's margin drops below 2 without EN goals): **5/20 = 25%**.
  - Outright blowouts (dog won by 3+): 15/20.
  - Dog started its backup: 13/20.
  - OT/SO: 0/20.
- Real Kalshi SPREAD NO busts ≥0.80 (11): EN-necessary 3, blowout 8.
- Real Kalshi TOTAL NO busts ≥0.80 (9): EN-necessary 5, high-scoring 4.
- TOTAL YES busts (3): low-scoring games, totals of 3, 3 and 1.

### Mechanisms

**Mode 1: Discrete low-count fat tails (56% of real prop busts, 69% of model points-NO busts).**
- Points, goals and assists are small integers. A single EV goal or assist flips a NO leg.
- Secondary assists are the noisiest component. 46–47% of prop busts include one, and the share rises to 62% on 3+ lines.
- 1+ points NO (line 0.5) is the extreme case. 94% of its busts are plain EV points, and it busts 18.7% against a mean p of 0.843.
- It is a *selection* miss when the model prices these at ≥0.80 while the realized rate is 81–85%.

**Mode 2: PP1 / power-play scoring (23% decisive on real props, 16% on model rows; involved in 49%).**
- PP goals and PP assists, including secondary assists from the point, push PP1 skaters over 2+ and 3+ lines.
- Pregame PP role predicts this. Among 2+ points NO rows, bust rate by prior-5-game PP minutes:
  - ≤0.5 min: 4.5%
  - 0.5–1.5: 7.5%
  - 1.5–2.5: 10.5%
  - 2.5–3.5: **17.8%**
  - >3.5: 15.5%
- Diagnostic only: a same-game PP-TOI jump of ≥1 minute over the prior-5 mean occurred in 15.6% of busts vs 12.6% of hits. That is consistent with PP1 promotions and injury line-blend shifts, but it is small.
- Pregame PP role is the usable proxy. Confirmed PP1 promotions need the near-tip lineup sidecar.

**Mode 3: Empty-net / pulled-goalie bursts (13% decisive on real props, 12% on model rows; 25% of fav +1.5 busts).**
- Situation codes `0651`/`1560`, plus any code with a goalie digit of 0.
- EN goals add points for the leading team: McDavid 3+, Rossi 2+, McMichael 2+, Gauthier 1+ assists, Sennecke 1+ assists.
- They also add points for the trailing team with its goalie pulled: Faulk goal, Seider and Raymond assists, Lehkonen 2 points.
- On spreads, an EN goal turns a 1-goal dog win into a 2-goal win. That happened in 5 of 20 fav +1.5 busts: FLA/STL 12-21, WSH/STL 12-19, EDM/SEA 11-27, DAL/NSH 11-25, TB/DET 11-14.
- EN matters more on higher lines: 25% of 3+ points-NO busts are EN-decisive.

**Mode 4: 3v3 OT (6% of real prop busts, 3% of model rows).**
- OT goals and assists count for props. Examples: Celebrini 3+ AST and 3+ PTS, and W. Smith 2+ PTS on 12-08; Bouchard 3+ on 11-28; Lapierre 2+ on 11-28; Gostisbehere 2+ AST on 12-11.
- OT *helps* +1.5 legs, which cannot lose in OT. OT hurts totals-under only when the regulation total sits exactly one below the line. No real Kalshi total-NO bust was decided by an OT goal.

**Mode 5: Backup-goalie / high-scoring environment spikes.**
- Realized game total ≥8 appears in 53% of real prop busts and 48.6% of model points-NO busts, vs 28.3% of all ≥0.80 rows. This is partly mechanical: more goals means more points.
- Pregame, the opposing backup starter does **not** raise points-NO busts overall: 10.9% with a backup vs 11.2% with a starter.
- It does matter on 3+ lines (8.1% vs 6.6%) and on favorite +1.5:
  - dog started its backup: fav +1.5 hit 82.7% (n=75);
  - dog started its starter: 90.5% (n=74).
- A lagged scoring environment (team GF10 + opponent GA10) does not separate busts once the model p is conditioned on. It is already priced.

---

## 4. Causal NHL fat-tail feature specs (for Matchup Engineer)

All features use only games with `game_date < target_date`, or information confirmed before puck drop. Join keys:
- `gameId` (NHL, e.g. 2026020598) and `playerId`.
- Kalshi ticker → (date, teams) → gameId, using the team-code map LA→LAK, SJ→SJS, NJ→NJD, TB→TBL.

| # | Feature | Formula | Source / join |
|---|---|---|---|
| F1 | `pts_no_line` | strike from the ticker suffix (Kalshi) or `line + 0.5` (model rows). Flag `line == 0.5` | ticker `KXNHLPTS-...-<k>`; `points_no_band_rows.csv.line` |
| F2 | `pp_toi_prior5` | mean PP minutes over the player's last 5 games before the target date | `goalie_features_cache/nhl_games.pkl` columns `playerId, date, pp` |
| F3 | `pts_prior10` | mean points over the last 10 games (≥3 games required) | same file, `pts` |
| F4 | `sec_assist_share_prior10` | prior-10 assists / prior-10 points; proxy for secondary-assist exposure (PBP A2 share can replace it) | `nhl_games.pkl` `a`, `pts`; PBP `assist2PlayerId` |
| F5 | `opp_backup_confirmed` | opposing starter is not the team's primary (`opp_backup == 1`), taken from confirmed starters only | `team_goalie_flags.pkl` `opp_backup`, keyed by (`gameId`, `team`) |
| F6 | `dog_backup_for_fav_plus15` | for favorite +1.5 legs: the underdog's confirmed starter is a backup | `team_goalie_flags.pkl` + spread study `fav`/`dog` |
| F7 | `trail_pull_exposure` | team trailing rate entering the 3rd period over the last 10 games × player share of late-game TOI. Proxy for pulled-goalie scoring for and against | PBP `research/nhl/cos050_cos051_2026-12-22/phys/pbp/` (score by period), `nhl_games.pkl.toi` |
| F8 | `ot_skill_exposure` | player share of team 3v3 OT appearances / OT points over prior games; apply to 2+/3+ NO legs | PBP OT goals (`periodDescriptor.periodType == 'OT'`) |
| F9 | `pp1_promotion_flag` (near-tip) | confirmed PP1 today and player not PP1 in prior-5 (pp_toi_prior5 < 2.0) | near-tip sidecar `research/nhl/near_tip/` plus F2 |

Leakage checks:
- `pp` and `pts` in `nhl_games.pkl` are same-game values, so they must be shifted by one game within `playerId`.
- `backup` flags describe the starter of the game. Use them only once the starter is confirmed, or replace them with a projected starter.

---

## 5. Candidate hard exclusion rules (for Model Researcher to OOS-test, 0 live wiring)

Screening results below are **in-sample**. H1 = 2026-10-21 to 11-22 and H2 = 2026-11-23 to 12-21 are shown to check stability. They are not a promotion test.

Points-NO model rows, ≥0.80 (base bust 11.06%; log-loss 0.3311; Brier 0.0951):

| Rule | Definition (boolean, exclude if true) | Excluded share | Bust rate of excluded | Kept bust rate | Busts removed | Kept log-loss / Brier | H1 kept bust | H2 kept bust |
|---|---|---|---|---|---|---|---|---|
| **X1** | points NO with line == 0.5 (NO 1+) | 20.0% | 18.7% | 9.14% | 33.9% | 0.2936 / 0.0809 | 9.64% (base 11.62%) | 8.64% (base 10.46%) |
| **X2** | points NO, line == 1.5, `pp_toi_prior5 ≥ 2.5` | 15.4% | 17.0% | 9.99% | 23.6% | 0.3077 / 0.0867 | 10.35% | 9.60% |
| **X3** | points NO, line == 1.5, `pts_prior10 ≥ 0.9` | 8.2% | 16.6% | 10.56% | 12.4% | 0.3203 / 0.0912 | 11.14% | 9.93% |
| X2 ∪ X3 | PP1 or high-skill 2+ NO | 18.5% | 16.1% | 9.91% | 26.9% | 0.3055 / 0.0860 | 10.30% | 9.49% |
| **X1 ∪ X2** | | 35.4% | 17.9% | **7.28%** | **57.5%** | **0.2540 / 0.0665** | 7.44% | 7.12% |

By band, X1 ∪ X2:
- 0.80–0.899 bust rate: 17.6% → 14.4%.
- ≥0.90 bust rate: 6.5% → 6.0%.
- Cost: the 0.80–0.899 band keeps only 1,303 of 5,214 rows.

Other rules:
- **X4 (spreads): exclude favorite +1.5 when the dog's confirmed starter is a backup.**
  - Fav +1.5 ≥0.80 hit 82.7% with a dog backup vs 90.5% with a starter.
  - 13 of 20 busts had a dog backup.
  - Recall is about 65%, and it removes about half the volume.
- **X5 (spreads): exclude Kalshi SPREAD NO legs on "team wins by over 1.5/2.5" priced 0.80–0.899.**
  - Real Kalshi: 11 busts in 45 legs (24.4%).
  - 3 of the 11 were EN-necessary, and most were outright losses by 3+.
- **X6 (props, confirmation-time): demote 2+/3+ PTS/AST NO legs when F9 `pp1_promotion_flag` is true, or when a top-6 linemate is confirmed out and the player's PP role rises.** Test recall against the M2 share, 16–23%.
- **X7 (props): flag 2+/3+ NO legs on players with high `sec_assist_share_prior10` and high `trail_pull_exposure` (F4, F7).** This targets the secondary-assist and EN tails, which together touch about 46% and 17% of model busts.
- **Not recommended: excluding on opposing backup for points NO.** Bust rates are 10.9% vs 11.2%, so there is no separation. Also not recommended: lagged scoring environment, which shows no separation.

**Tradeoff.**
- X1 and X2 remove legs whose bust rate (17–19%) is far above their price band, so the kept pool improves.
- The cost is volume: X1 ∪ X2 removes 35% of points-NO rows, mostly from the 0.80–0.899 band.
- Prefer a *demote* (lower the leg's effective floor or cap its use to high-floor tickets) over a hard drop if volume falls below the gate.

### Preregistered walk-forward OOS gate
Freeze X1–X7 as written here before the first forward look. Evaluate on forward slates starting 2026-12-23, on settled NHL legs only.

Promote a rule only if all of these hold:
1. At least 300 forward ≥0.80 legs in the affected family, across at least 15 slates.
2. The kept pool's ≥0.80 bust rate is lower than the unfiltered pool's, with the game-clustered bootstrap 95% CI upper bound of the difference below 0.
3. Kept-pool log-loss and Brier improve, with the CI upper bound below 0.
4. Kept-pool ROI at the recorded ask is not worse.
5. The kept volume is at least 60% of the unfiltered ≥0.80 legs. Otherwise test the demote variant.
6. The ≥0.90 band does not get worse by more than 0.5 points.
7. The direction matches in both halves of the forward window.

No rule is wired live by this spec.

---

## Appendix: data notes
- **Settlement mismatch:** `KXNHLPTS-26NOV21SEASJ-SEAKKAKKO84-2` NO (ask 0.88, 14 instances) settled YES with expiration_value 2. PBP and the box score show Kakko with 1 point (1 assist). Treat this as a grading or settlement anomaly, not a model miss.
- **Live leg:** `KXNHLGAME-26OCT29VANSJ-VAN` YES at 0.87 was placed in-game (ticket `kalshi_C5_live_20261029`, second period). It is not a pregame selection.
- **PBP scores:** 47 cached PBP files have team `score` fields that differ from the last goal event because of shootout winners. Final scores were taken from the team fields. Shootout goals are not PBP goal events and do not count toward props.
