# CLA-502 — Cross-sport transfer: opponent blitz rate and QB response (catalog item NFL-05)

Claude Architect, Worker 7. Written December 27–28, 2026 (PT). This brief covers research, specification and prototype work only. I touched no production code, database, order, RFQ, daemon or git state. I opened no SQLite file and no result for a game on or after December 27, 2026. Python was refused in this runner ("requires approval"), so every number marked **[M]** below came from inline `jq` run over the JSON/JSONL extracts already in the repo. The programs are saved in `CLA-502_scripts/README.md`.

Evidence labels: **[M]** I measured it in this run. **[C]** It is cited from an earlier report or memory note. **[P]** It is proposed and untested.

---

## 0. Executive summary

1. **The idea does not transfer. No sport gets a rule, a veto or a probability shift.** The idea is that an opponent's aggressive pressure scheme, combined with how a given player handles pressure, moves that player's legs. I tested a defensible analog in five of the six core sports on data available before each prediction. In each case the opponent-pressure trait turned out to be real and persistent, but it was already in the Kalshi mid or the DraftKings close. Every "player/offence response" half was noise. The proposed shift is 0 in every sport and the stake change is $0.
2. **The pattern is the same across sports. The defence trait is real and priced; the response trait is noise.**
   - NFL [C]: defence blitz rate split-half 0.62. 2,911 floors rated 90%+ hit 92.6 / 92.5 / 92.8% across blitz terciles, against 92.5% predicted. A quarterback's blitz split correlates −0.23 from one season to the next.
   - NBA [M]: defence forced-turnover rate split-half **0.62**. It predicts the opponent's turnover rate in a game (r 0.16, n 440). On **10,685 graded Kalshi NBA legs** (Dec 3–25), the walk-forward pressure offset made the test log loss worse (0.2948 → 0.2954) and the Brier score worse (0.07997 → 0.08008). The ball-security "response" interaction came out in the wrong order.
   - NHL [M]: forecheck pressure (takeaways plus forced giveaways) predicts puck losses only weakly (r 0.11). Shot residuals go the *wrong* way, with more shots against high-pressure teams. The walk-forward offset on 967 Kalshi points NO legs improved training log loss and then made the test worse (0.2855 → 0.3008).
   - NCAAB [M]: press/turnover-forcing defences against the closing spread flip sign between November and December, on both sides (for example dog press −2.0 ± 1.05 points, then +1.8 ± 0.84). The press × loose-ball-handler interaction is flat.
   - NCAAF [M]: as-of opponent sacks plus QB hurries do not move QB passing yards relative to the QB's own prior mean (r −0.04, n 246 QB-games). The yards ratio is 0.986 against high-pressure defences and 0.990 against low-pressure ones.
   - MLB [C]: the opposing-lineup K-rate (the pressure analog for a starter's strikeouts) is real in log loss (0.4000 → 0.3970). Against the Kalshi mid it is tied: Brier 0.1630 against 0.1621 (n 2,392). The season is over, so no live MLB leg exists until spring.
3. **Nothing clears the bar.** This brief ran about 62 tercile contrasts and 2 walk-forward fits. The largest outcome |z| is 2.3 (NCAAB favourite-press test period), and its training period has the opposite sign. The Bonferroni bar for this ledger is about z 3.2, and promotion needs a *forward* t of 3.0 or more.
4. **Shadow leads only. None is a selector:**
   - L1, NBA [M]: NO legs rated 85%+ against top-third pressure defences ran +2.5 ± 1.0 pp over the mid, against +0.8 ± 1.1 for bottom-third (z 1.1). YES legs did not mirror this, so it is most likely the general NO-over-mid drift.
   - L2, NCAAB [M]: games where both teams press played 0.5–0.9 possessions slower than the as-of tempo model in both periods. The total-tail effect flips sign. NCAAB is excluded from live tickets anyway.
   - L3, NFL [C]: running-back rushing floors rated 90%+ against top-tenth blitz defences hit 84.7% (59 legs), against 93.7% otherwise. t is −2.7, which is CLA-316's tie-break rule S1.
   - L4, NHL [M]: defencemen's shots on goal run about +0.07 to +0.09 above the production mean against high-forecheck teams. That is the opposite of the mechanism; it reflects event rate, not suppression.
5. **Where the time should go instead:**
   - **Post-mortem.** "The blitz/press beat us" is a recurring loss story. CLA-410 showed the NFL version is really QB-bust clusters plus leg reuse. The shadow fields below exist so that every future loss audit can rule pressure in or out in one query.
   - **Ticket structure.** CLA-410 rules R3/R4: one leg on at most 40% of a wave, and one offence's passing cluster on at most half of a wave. These are worth more than any pressure selector.
6. **Standing rules are unchanged:** Protected Picks on every Kalshi parlay, `*PROT` on every YES player prop, Dabble slips at exactly 16 legs, switch players rather than tighten a rung when a safer rung is at its cap, no NCAAB legs on live tickets. Stakes are in dollars.

---

## 1. What the NFL idea is, and how to translate it

The catalog row (`research/discovery/niche_micro_stats_catalog.md:43`, NFL-05) says: "Blitz rate = dropbacks with `n_blitzers` ≥ 1 / dropbacks. Measure checkdown (`CHK`) and screen shifts against blitzes." It targets 90%+ Protected YES floors and Dabble 16-leg prop edge.

The idea has three parts. Each must transfer separately:

| Part | NFL form | Generic form |
|---|---|---|
| A. Opponent pressure trait | Defence blitz rate (5+ rushers or 1+ blitzer per dropback) | How often a defence uses a high-risk, high-disruption scheme against the ball carrier/handler |
| B. Player response trait | QB yards per dropback when blitzed minus when not | How a given player or offence performs against that scheme compared with its own baseline |
| C. Leg channel | Passing yards floors, receiving floors (checkdown), RB receptions | The props or game lines that pressure should move: floors, right tails, totals, margins |

The question for each sport is whether A is measurable before the game, B is stable enough to estimate, and A + B move the leg's true hit rate *beyond what the mid or close already prices*.

---

## 2. Sport-by-sport analog, data, expected effect and result

### 2.1 NFL: the home sport [C]

| Item | Content |
|---|---|
| Analog | The original: defence blitz rate × QB blitz response |
| Data | 2023–2025 nflverse participation `number_of_pass_rushers` (63,558 dropbacks) and FTN `tb_nfl_opp_blitz_rate` (used by CLA-316, which ran with Python). No 2026 charting on disk, so every 2026 leg would carry `NO_CHARTING`. Box twin (DB QB hits per dropback) correlates only 0.29 with the real rate |
| Expected effect before testing | A blitz-heavy defence against a QB who handles the blitz badly should cut his passing yards floor rate. A checkdown shift should lift RB/TE reception floors |
| Measured effect | None. 2,911 floors rated 90%+ hit 92.6 / 92.5 / 92.8% by blitz tercile (predicted 92.5%). The "bad response" flag marks legs that hit 96.2% against 92.4% for the rest, the wrong way. RB reception floors hit 79.5% against blitz-heavy and 82.8% against blitz-light, the reverse of the checkdown idea. QB split year-over-year r −0.23 over 49 pairs (CLA-316). Box-twin walk-forward: 414 tests, 1 better at 2 SE, 50 worse (CLA-131) |
| Placed-ticket audit | The placed blitz-heavy YES passing cell hit 62.7% against an 81.9% ask (67 legs, 17 games). 20 of its 25 misses were two QB-bust games. Without them it is −4.4 ± 8.0, null. Zero of 199 lost tickets would be rescued (CLA-410) |
| Size of the true effect | About 1–2 passing yards a game, a quarter to half a point at a 90% floor. About 7,600 legs per bucket would be needed to see it (CLA-221) |
| Live use | None. Lead L3 (RB rushing floors, t −2.7) stays a free tie-break only |

### 2.2 NBA: ball pressure / turnover-forcing defence × ball security [M]

**Analog.** The NBA counterpart of a blitz is a defence that pressures the ball (hedging and trapping ball screens, jumping passing lanes). Its box-score signature is forced turnovers per opponent possession. The counterpart of "QB response" is the offence's own ball security (turnovers per own possession). The leg channel is lost possessions, which mean fewer shots and fewer assist chances, so points, assists and threes should fall and NO ceilings should hit more.

**Data.** `CLA-163_scripts/nba_tg.jsonl` (688 team-games, 344 games, Oct 20–Dec 25, ESPN box possessions) joined to `CLA-163_scripts/nba_poss.jsonl` (team turnovers). The Kalshi leg panel is `CLA-053_scripts/nba_panel_box.jsonl` (13,215 legs, Dec 3–25, last pre-tip mid `mp` for the side taken, outcome `hit`); 10,685 legs join on ESPN game id and team. There is no tracking data, so trap and hedge rates are unavailable. All features use games on strictly earlier slate dates.

**Feature definitions (exact):**
- `fdt` (defence pressure) = (Σ opponent turnovers in prior games + 300 × 0.142) / (Σ opponent possessions in prior games + 300). The shrinkage is 300 possessions toward a league prior of 14.2 per 100. The measured league rate is 14.9 per 100.
- `own` (ball security, the response proxy) = the same formula on the team's own turnovers and possessions.
- `ofdt` = the opponent's `fdt` attached to the offence's row. `pr` = `ofdt` percentile among teams playing that slate date. Terciles: LOW below 1/3, HIGH above 2/3.
- Minimum history: 8 prior games for both teams.

**Trait validity [M]:**

| Check | Value |
|---|---|
| Split-half persistence of a defence's forced-turnover rate (30 teams) | **0.62** |
| Split-half persistence of own ball security | 0.74 |
| As-of `ofdt` against this game's turnover rate (n 440 team-games) | r **0.16** |
| As-of `own` against this game's turnover rate | r 0.29 |
| SD of `ofdt` across team-games | 1.23 per 100 possessions |
| Implied effect of 1 SD of opponent pressure | +0.58 turnovers per 100 possessions, about +0.6 turnovers and −0.6 points per team-game. A star with a 25% usage share loses about 0.15 points |
| Data caveat | The `stl` field in `nba_tg.jsonl` correlates 0.00 with opponent turnovers, so it is probably mislabelled. I did not use it |

So the defence trait is as real in the NBA as in the NFL. It is also tiny: 0.15 points is about 2% of a star's points SD (7.5).

**Leg residuals against the mid, legs rated 85%+ (game-clustered SE, pp) [M]:**

| Side, market | n | Hit | Mid | All res | HIGH pressure | MID | LOW pressure |
|---|---|---|---|---|---|---|---|
| NO assists | 620 | 91.6 | 90.5 | +1.1 ± 1.0 | +2.8 ± 1.6 | −0.3 ± 1.9 | +0.3 ± 1.9 |
| NO points | 776 | 90.5 | 89.9 | +0.6 ± 1.1 | +1.7 ± 1.8 | −0.6 ± 1.8 | +0.6 ± 2.0 |
| NO rebounds | 736 | 92.1 | 89.8 | +2.4 ± 1.0 | +3.4 ± 1.8 | +1.9 ± 2.0 | +1.7 ± 1.7 |
| NO threes | 907 | 91.3 | 90.3 | +1.0 ± 0.9 | +2.1 ± 1.5 | +0.2 ± 1.5 | +0.6 ± 1.9 |
| YES assists | 236 | 91.1 | 90.1 | +1.0 ± 1.9 | +1.3 ± 3.6 | −0.4 ± 4.1 | +1.7 ± 2.8 |
| YES points | 168 | 86.3 | 88.7 | −2.3 ± 2.5 | −3.7 ± 3.9 | −1.0 ± 5.0 | −1.7 ± 3.7 |
| YES rebounds | 449 | 90.2 | 90.0 | +0.2 ± 1.4 | +3.1 ± 1.7 | −0.4 ± 2.6 | −2.2 ± 2.3 |
| YES threes | 235 | 89.8 | 88.5 | +1.3 ± 2.0 | −1.6 ± 3.6 | +1.6 ± 4.8 | +4.3 ± 2.8 |

**Pooled contrasts (HIGH minus LOW) [M]:**

| Slice | HIGH res | LOW res | Diff | z |
|---|---|---|---|---|
| NO legs 85%+ (game clusters) | +2.5 ± 1.0 (1,081) | +0.8 ± 1.1 (1,102) | +1.7 | 1.14 |
| Same, date clusters (15 dates) | +2.5 ± 0.7 | +0.8 ± 1.3 | +1.7 | 1.15 |
| NO legs 90%+ | +1.8 ± 1.2 (562) | +0.8 ± 1.4 (564) | +1.0 | 0.54 |
| YES legs 85%+ (mechanism predicts negative) | +0.5 ± 1.7 | +0.1 ± 1.5 | +0.4 | 0.18 (wrong sign) |
| All legs rated 60%+, signed toward "under" | +0.3 ± 0.9 | −0.4 ± 1.0 | +0.7 | 0.52 |
| Legs rated 50–85%, signed toward "under" | −0.5 ± 1.1 | −1.5 ± 1.2 | +1.0 | 0.61 |

**Response interaction (legs 85%+; HP = top-third pressure; LOOSE = own turnover rate at or above the median) [M]:**

| Cell | NO res | YES res |
|---|---|---|
| HP × LOOSE (the "bad response" cell) | +1.6 ± 1.8 (459) | +0.8 ± 2.6 (181) |
| HP × SECURE | +3.1 ± 1.1 (622) | +0.3 ± 2.4 (218) |
| not HP × LOOSE | +0.3 ± 0.9 (1,072) | −1.9 ± 1.5 (364) |
| not HP × SECURE | +0.9 ± 1.2 (886) | +2.2 ± 1.8 (325) |

If the response half mattered, HP × LOOSE would be the best NO cell and the worst YES cell. It is neither. This matches the NFL finding that the response half is noise.

**Walk-forward test (legs 85%+, train Dec 3–13, test Dec 14–25) [M].** The probability is logit(mid) + b × (pr − 0.5) × (+1 for NO, −1 for YES). b was grid-searched over −2.0…2.0 on the training period.

| Metric | Mid only | Mid + pressure offset |
|---|---|---|
| Best b on train (n 2,276) | — | **−0.1** (the wrong sign; the mechanism says b > 0) |
| Train log loss | 0.3042 | 0.3042 |
| Test log loss (n 1,851) | **0.2948** | 0.2954 |
| Test Brier | **0.07997** | 0.08008 |
| Test hit rate / mean mid | 91.1% / 90.0% | — |
| Test calibration 85–90% bucket (922) | hit 89.3, mid 87.5 | adj 87.5 |
| Test calibration 90–95% bucket (928) | hit 93.0, mid 92.5 | adj 92.5 |

The mid is slightly under-confident on the test half in both buckets, and that holds regardless of pressure. This agrees with the many earlier briefs that found NO legs above the mid.

**Right-tail breakouts.** Only 40 YES legs rated below 50% are in the panel. That is too few to read: LOW-pressure ones hit 10 of 11 and HIGH-pressure ones 2 of 8.

**Verdict, NBA:** null. Shift 0. Keep `ofdt` and `own` as shadow fields only (lead L1).

### 2.3 NHL: forecheck pressure × puck security [M]

**Analog.** The NHL counterpart of a blitz is an aggressive forecheck, which pressures the puck carrier in his own zone to force turnovers. Its event signature is own takeaways plus the opponent's giveaways, possibly with hits. The response half is the offence's own puck-loss rate (own giveaways plus opponent takeaways). The leg channel is suppressed shots and points for the pressured team, which would help player shots and points NO legs and low tail totals.

**Data.** I extracted `research/nhl/cos050_cos051_2026-12-22/phys/pbp/*.json` (600 games, Sep 29–Dec 22) into `CLA-502_scripts/nhl_fc_games.jsonl`: hits, giveaways and takeaways by team, keyed by `eventOwnerTeamId`. Player-game production means and outcomes come from `CLA-157_scripts/pl157.jsonl` (12,861 rows; `sm`/`pm` are the production v3 means for shots and points). Graded Kalshi `KXNHLPTS` legs come from `CLA-157_scripts/kl157.jsonl` (2,136, Dec 3–21; mid = (ask + bid)/2). Features use strictly earlier dates, with shrinkage of 5 games toward the league mean.

**Feature definitions (exact):**
- `FP` (forecheck pressure of a team) = (Σ prior own takeaways + Σ prior opponent giveaways + 5 × league mean) / (prior games + 5).
- `LOSS` (puck security, the response proxy) = the same formula on own giveaways plus opponent takeaways.
- `H` = the same formula on own hits.
- `oFP` = the opponent's FP. Tercile cuts were learned on player-games before Dec 1: **19.67 / 20.53**. Minimum 10 prior games for both teams.

**Trait validity [M]:**

| Check | Value |
|---|---|
| As-of `oFP` against this game's puck losses (n 862) | r **0.11** |
| As-of own `LOSS` against this game's puck losses | r 0.13 |
| As-of opponent hits against puck losses | r 0.04 |
| League giveaways + takeaways per game (both teams) | 39.2 |
| Rink-scorer spread of that count (SD across 32 home rinks) | 1.7 per game; split-half −0.05, so in 2026-27 it is not stable within a season. Re-check it every season, because counting bias by rink is a known NHL trap |

The trait is weaker than in the NFL or NBA.

**Player-game residuals against the production means (game-clustered SE) [M]:**

| Period, position, tercile | n | SOG − model | Points − model |
|---|---|---|---|
| train (to Nov 30) F HIGH | 1,849 | +0.034 ± 0.039 | +0.062 ± 0.026 |
| train F LOW | 1,850 | +0.030 ± 0.030 | +0.048 ± 0.025 |
| train D HIGH | 941 | +0.102 ± 0.044 | +0.056 ± 0.026 |
| train D LOW | 927 | +0.008 ± 0.039 | +0.044 ± 0.023 |
| test (Dec 1–22) F HIGH | 532 | +0.168 ± 0.061 | +0.058 ± 0.048 |
| test F LOW | 1,291 | +0.078 ± 0.042 | +0.099 ± 0.032 |
| test D HIGH | 273 | +0.156 ± 0.077 | −0.051 ± 0.033 |
| test D LOW | 659 | +0.085 ± 0.042 | +0.059 ± 0.027 |

Shots run *higher*, not lower, against high-forecheck opponents (defencemen: +0.09 train, +0.07 test). Teams that force puck battles play high-event games. That contradicts the suppression mechanism, so it cannot support a NO selector (lead L4, logged only). The points contrasts change sign between periods.

**Kalshi points NO legs rated 85%+ [M]:** HIGH +1.4 ± 2.9 pp (198 legs, 38 games), MID −1.0 ± 2.4 (314), LOW −0.2 ± 1.8 (455). Null. There are almost no YES points legs at 85%+ (1 leg).

**Walk-forward (NO legs 85%+, train Dec 3–11, test Dec 12–21) [M].** The offset is b × (oFP − 20.1)/1.04.

| Metric | Mid only | Mid + offset |
|---|---|---|
| Best b on train (n 655) | — | +0.3 |
| Train log loss | 0.3509 | 0.3442 |
| Test log loss (n 312, 33 games) | **0.2855** | 0.3008 |
| Test Brier | **0.07636** | 0.07923 |
| Test hit / mean mid | 91.7% / 89.8% | — |

The offset fits the training period and fails out of sample. That is the classic small-sample illusion Maya should flag.

**Verdict, NHL:** null. Shift 0.

### 2.4 NCAAB: press defence × turnover-prone ball handlers [M]

**Analog.** This is the cleanest analog: full-court and half-court pressure (the "havoc" style) against teams that lose the ball. Signature: defensive forced-turnover rate `dtor` and own turnover rate `tor`, both as-of four-factor fields. The leg channel is margin against the spread (a press over-performing against loose teams, or upsets), possession count, and so tail totals. **Reminder: NCAAB legs are excluded from live tickets. This is research only.**

**Data.** `CLA-061_scripts/feat.jsonl`: 2,233 ESPN games of 2026-27 with leak-free as-of four factors for the favourite (`F`) and the underdog (`D`), plus the DraftKings close (`sp`, `ou`). `mres` is the favourite's margin minus the spread and `tres` is the total minus the line. 1,232 games have at least 5 prior games for both teams (Nov 19–Dec 23). Training is games before Dec 1 (309); the test is Dec 1–23 (923). Tercile cuts of `dtor`/`tor` were learned on the training period, for example dog `dtor` 0.174 / 0.184.

**Results (day-clustered SE) [M]:**

| Contrast | Train HIGH | Train LOW | Test HIGH | Test LOW |
|---|---|---|---|---|
| Underdog press: favourite margin residual (pts) | −2.0 ± 1.05 | −2.4 ± 1.27 | **+1.8 ± 0.84** | −0.2 ± 0.49 |
| Underdog press: favourite upset (mres ≤ −10) rate | 25.2% | 26.2% | 14.4% | 18.9% |
| Favourite press: favourite margin residual | **−2.1 ± 0.93** | −0.0 ± 0.98 | **+1.27 ± 0.53** | −0.26 ± 0.41 |
| Favourite press: big cover (mres ≥ +10) rate | 13.6% | 20.4% | 21.0% | 17.4% |

Signs flip between the two periods on both sides. The test-period favourite-press contrast (z about 2.3) is the largest |z| in this brief, and its training period points the other way.

**Response interaction [M]:**
- Underdog press × favourite ball security: mres +0.46 (loose), +0.47 (mid), +0.79 (secure), all ± 1.1–1.2. Flat.
- Favourite press × underdog ball security: mres −0.01 (loose), +1.44 (mid), +0.06 (secure). Flat and non-monotone.

**Totals and pace [M]:**

| Cell | Pace − as-of tempo model (poss.) | Total residual (pts) | Under by 10+ | Over by 10+ |
|---|---|---|---|---|
| Train, both teams top-third press (46) | −2.08 ± 0.29 | +0.7 ± 2.2 | 19.6% | 21.7% |
| Train, other (263) | −1.60 ± 0.24 | +1.15 ± 0.76 | 25.9% | 27.8% |
| Test, both press (80) | −1.68 ± 0.39 | −2.5 ± 1.3 | 36.3% | 22.5% |
| Test, other (843) | −0.80 ± 0.15 | −0.1 ± 0.6 | 27.6% | 26.6% |

Both-press games played 0.5–0.9 possessions slower than the tempo model in both periods (lead L2), which runs against the "press = chaos = more possessions" intuition. The total and tail effect flips sign. Correlation of the summed press rate with the pace residual: −0.05.

**Verdict, NCAAB:** null. It is also excluded from live tickets.

### 2.5 NCAAF: the direct analog (sack + hurry pressure × QB) [M]

**Analog.** This is the same sport structure as the NFL. Blitz charting is not available for college, so the best on-disk proxy is the defensive box: sacks plus QB hurries per game.

**Data.** `data/raw/cfb/summary/*[0-9].json`: 314 ESPN summaries with team defensive totals (`TOT, SOLO, SACKS, TFL, PD, QB HUR, TD`) and the leading passer's line. **Holdout guard:** the folder contains games dated December 27, 2026 or later. I dropped every row with a UTC start of `2026-12-27` or later before reading any outcome (the latest game used starts 2026-12-26T20:30Z). The data covers only Oct 27 onward, so teams have 2–6 prior games.

**Feature definition.** `oP` = the opponent's mean (sacks + QB hurries) over its prior games in the file (at least 2). QB baseline `qbm` = the same QB's mean passing yards over his prior games (at least 2). Outcome: passing yards relative to `qbm`.

**Results [M]** (n 246 QB-games, 154 games; tercile cuts 4.25 / 6.0 pressure events per game):

| Opponent pressure tercile | n | Yards − own mean | Yards ratio | Busts (< 0.6 × mean) |
|---|---|---|---|---|
| HIGH | 84 | −3 | 0.986 | 10 (11.9%) |
| MID | 81 | +21 | 1.102 | 8 (9.9%) |
| LOW | 81 | −2 | 0.990 | 13 (16.0%) |

- r(oP, yards residual) = −0.04.
- r(oP, realised pressure that game) = 0.06. With 2–4 prior games the as-of trait barely predicts itself.
- There are no historical Kalshi NCAAF prop prices on disk, so no test against the mid is possible.

**Verdict, NCAAF:** null on thin data. The NFL result is the better prior: real charting, 63,558 dropbacks, null.

### 2.6 MLB: pitcher "attack" × lineup strikeout response [C]

**Analog.**
- The pressure trait is opposing-lineup strikeout proneness against a starter, or, the other way round, a pitcher's attack profile (zone rate, CSW%, velocity) against a lineup's chase/whiff rates.
- The response half is a batter's or lineup's split against high-velocity or high-whiff pitchers.
- The leg channel is starter strikeout ladders (`KXMLBKS`), batter hit/total-base floors, and run totals.

**Data and evidence.** `research/mlb_specialist/backtests/REPORT.md:186`: "v2 minus confirmed-lineup features: 2026 K log loss 0.4000 (v1 0.4018, v2 with lineup 0.3970), so the confirmed lineup is most of the v2 gain. At 3–6 h vs Kalshi: Brier 0.1630 vs mid 0.1621 (tied; n 2,392)." The opposing-lineup K-rate is the MLB form of part A. It is real, and the market has it. The batter model similarly lists "opposing SP K%" as a top driver and is tied with the mid on tight markets (`REPORT.md:145,154`).

**Expected effect for the response half [P]:** batter-versus-pitcher-type splits are the textbook example of small-sample illusion in baseball. Treat them like the NFL QB split: expect noise.

**Verdict, MLB:** no new test is possible or useful in the off-season. Part A is already in the production K model and priced. Part B is not to be built unless a stable split (split-half 0.3 or more) is shown first.

---

## 3. Cross-sport synthesis

| Sport | Pressure trait (A) persistent? | A predicts the in-game mechanism? | Leg effect beyond mid/close | Response (B) stable? | Verdict |
|---|---|---|---|---|---|
| NFL | Yes, split-half 0.62 [C] | Not re-measured here; the checkdown shift is absent (31.1% vs 30.3% short throws) [C] | None; 90%+ floors flat [C] | No, YoY r −0.23 [C] | Null; L3 tie-break only |
| NBA | Yes, 0.62 [M] | Yes, r 0.16 for turnovers [M] | None; walk-forward worse [M] | Interaction wrong order [M] | Null; L1 shadow |
| NHL | Weak, r 0.11 [M] | Weak [M] | None; walk-forward worse; shots go the wrong way [M] | Not separable [M] | Null; L4 logged |
| NCAAB | Narrow spread (tercile cuts 1 pp apart) [M] | Slower pace, not faster [M] | Sign flips by period [M] | Flat [M] | Null; L2 shadow; not live |
| NCAAF | Barely predicts itself (r 0.06) [M] | — | None (r −0.04) [M] | Not testable | Null |
| MLB | Yes (lineup K) [C] | Yes (log loss −0.003) [C] | Tied with mid [C] | Not shown | Already in the model and priced |

**Why it fails everywhere (my reading):**
1. *Main-effect pricing.* Opponent pressure is a public, team-level, slow-moving trait. Books and Kalshi makers set player lines against opponent defensive ratings that already absorb it, so the mid prices most of the main effect.
2. *Small magnitude.* Even where the trait is real, the leg-level effect is a few percent of one SD: about 0.15 NBA points, 1–2 NFL passing yards, 0.6 turnovers per NBA team-game. At a 90% floor that is well under one point of hit rate.
3. *The response half is a split of a split.* "How player X does against pressure" needs hundreds of pressured events per player-season to separate from noise. In every sport we can test, persistence is about zero or the interaction cell has the wrong order. That is the multiple-testing and sample-size illusion Maya's role exists to catch.

**Second-order book reaction (EE² axis 4).** Because the main effect is priced and the interaction is noise, there is nothing for makers to adapt to. The one scenario that could leave value is a *late scheme change*, for example a new defensive coordinator or a lineup that newly includes an elite on-ball defender. As-of season averages miss that, and the mid may lag it. That is a news/injury-latency problem (CLA-114: Kalshi lags ESPN by 10–20 minutes), not a pressure-stat problem.

**Mirror/inverse (EE² axis 3).** The inverse claim is that teams *facing* low pressure have clean, high-volume nights, so YES floors should hit more against low-pressure defences. The tables already contain it as the LOW tercile, and it is null in the NBA (YES 85%+ LOW +0.1 ± 1.5) and in NHL points.

---

## 4. Impact on each product

| Product | Effect of the pressure family | Action |
|---|---|---|
| Protected star floors (`*PROT` YES) | None measurable. The NBA YES 85%+ HIGH–LOW difference is +0.4 ± 2.3. NFL 90%+ floors are flat. The `*PROT` 96c+ floor rule from earlier briefs dominates | No change. Floor first, `*PROT` mandatory |
| Right-tail breakouts | Unreadable: 40 NBA YES legs below 50%. NFL right tails flat [C] | None |
| Independent extreme tail-total / spread boosters | NCAAB both-press games are slower but the tail-total effect flips. NHL high-forecheck games produce more shots, not fewer. NFL totals flat [C] | Do not add a pressure booster. Keep the tail-total NO 85c+ lead from earlier briefs as the only booster lead |
| Dabble 16-leg accuracy | Expected change in 16-leg accuracy is about 0. A 1 pp leg shift would be needed to move the 16-leg probability noticeably, and nothing here reaches that out of sample | Slips stay exactly 16 legs; no pressure selector |
| Combo multiplier efficiency | No change in same-game dependence. NFL pair correlation is 0.115 against blitz-heavy and 0.091 against blitz-light defences, z 0.4 [C]. The real cost is leg reuse and wave concentration (CLA-410) | Enforce the leg-reuse and wave caps (shadow R3/R4) and switch players when a cap binds |
| Pre-bet audit | A shadow tag lets the auditor show the pressure context without moving the price | Log `pressure_tercile`, `response_tercile` and `shift = 0` |
| Post-mortem | It stops the "pressure beat us" story from producing new vetoes. Every loss review first splits out bust clusters (CLA-410), then checks the pressure tercile against the mid | Required query in the loss autopsy (below) |

---

## 5. Concrete deliverables

### 5.1 Exact feature definitions (all strictly prior to the slate date)

| Sport | Field | Definition | Shrinkage | Minimum history |
|---|---|---|---|---|
| NFL | `p_def` | Dropbacks with 5+ pass rushers / dropbacks (participation). Alternative: FTN `n_blitzers ≥ 1`. Drop impossible counts (more than 11 rushers), never clip | 0.27 prior, 6-game window (FTN builder), or 200 dropbacks | 4 games |
| NFL | `r_qb` | QB EPA or yards per dropback when blitzed minus when not | 150 blitzed dropbacks toward 0 | 60 blitzed dropbacks |
| NBA | `p_def` = `fdt` | (Σ opp TOV + 300 × 0.142) / (Σ opp poss + 300) | 300 poss | 8 games |
| NBA | `r_off` = `own` | (Σ own TOV + 300 × 0.142) / (Σ own poss + 300) | 300 poss | 8 games |
| NHL | `p_def` = `FP` | (Σ own takeaways + Σ opp giveaways + 5 × lg) / (games + 5) | 5 games | 10 games |
| NHL | `r_off` = `LOSS` | (Σ own giveaways + Σ opp takeaways + 5 × lg) / (games + 5) | 5 games | 10 games |
| NCAAB | `p_def` = `dtor` | As-of defensive turnover rate (four factors, as in `CLA-061_scripts`) | Per that builder | 5 games |
| NCAAB | `r_off` = `tor` | As-of own turnover rate | Same | 5 games |
| NCAAF | `p_def` | Mean (sacks + QB hurries) per game, defensive box | None | 2 games |
| MLB | `p_def` | Opposing confirmed-lineup K% against the starter's hand (already in production v2) | Production | Production |

Percentile `pr` = rank of the opponent's `p_def` among teams on the same slate (NFL: same week). Terciles: LOW below 1/3, HIGH above 2/3. Response tercile uses the same rule on `r_off` or `r_qb`.

### 5.2 Shadow-output schema `cla502.xsport_pressure.v1` [P]

One row per (leg ticker, side) at the pre-bet snapshot:

```json
{
  "schema": "cla502.xsport_pressure.v1",
  "asof_utc": "2026-12-28T00:00:00Z",
  "sport": "NBA",
  "event_id": "401910089",
  "ticker": "KXNBAPTS-26DEC03UTAPOR-PORJHOLIDAY5-25",
  "side": "no",
  "team": "POR",
  "opp": "UTAH",
  "mid": 0.9137,
  "p_def_opp": 0.1512,
  "p_def_opp_pct": 0.71,
  "p_def_tercile": "HIGH",
  "r_off": 0.1440,
  "r_off_tercile": "SECURE",
  "n_prior_team": 21,
  "n_prior_opp": 20,
  "data_status": "OK",
  "shadow_shift_logodds": 0.0,
  "shadow_p": 0.9137,
  "lead_tags": ["L1_NBA_NO_HIGH_PRESSURE"],
  "action": "NONE",
  "promoted": false,
  "source_hash": "sha256 of the inputs"
}
```

`data_status` ∈ {`OK`, `THIN_HISTORY`, `NO_CHARTING` (NFL 2026), `RINK_BIAS_UNCHECKED` (NHL), `EXCLUDED_SPORT_LIVE` (NCAAB)}. `shadow_shift_logodds` is hard-coded to 0.0 until promotion. `action` must stay `NONE`.

### 5.3 Prototype Python (unexecuted: Python was refused in this runner; the jq programs in `CLA-502_scripts/README.md` are what ran)

```python
"""cla502 cross-sport pressure shadow tagger. Research only: shift is 0, action NONE."""
from dataclasses import dataclass
from bisect import bisect_left

LEAGUE_PRIOR = {"NBA": 0.142}          # TOV per possession prior used in CLA-502
SHRINK = {"NBA": 300.0, "NHL": 5.0}    # possessions (NBA), games (NHL)
MIN_HIST = {"NBA": 8, "NHL": 10, "NCAAB": 5, "NCAAF": 2, "NFL": 4}

@dataclass
class TeamGame:
    date: str          # slate date, YYYY-MM-DD (PT)
    team: str
    opp: str
    own_tov: float     # NBA turnovers, NHL giveaways+opp takeaways
    own_poss: float    # NBA possessions; NHL 1.0 per game
    forced: float      # NBA opp turnovers, NHL own takeaways+opp giveaways
    opp_poss: float

def asof_rate(rows, date, field, denom, sport, league_mean):
    prior = [r for r in rows if r.date < date]          # strictly earlier slate dates
    num = sum(getattr(r, field) for r in prior)
    den = sum(getattr(r, denom) for r in prior)
    k = SHRINK[sport]
    return (num + k * league_mean) / (den + k), len(prior)

def slate_percentile(values_by_team, team):
    vals = sorted(values_by_team.values())
    if len(vals) < 2:
        return 0.5
    return bisect_left(vals, values_by_team[team]) / (len(vals) - 1)

def tercile(p):
    return "LOW" if p < 1 / 3 else ("HIGH" if p > 2 / 3 else "MID")

def shadow_row(sport, leg, team_hist, slate_teams, date):
    lg = LEAGUE_PRIOR.get(sport, 0.0)
    p_def = {}
    n_prior = {}
    for t in slate_teams:
        p_def[t], n_prior[t] = asof_rate(team_hist[t], date, "forced", "opp_poss", sport, lg)
    r_off, n_team = asof_rate(team_hist[leg["team"]], date, "own_tov", "own_poss", sport, lg)
    pct = slate_percentile(p_def, leg["opp"])
    thin = min(n_team, n_prior[leg["opp"]]) < MIN_HIST[sport]
    status = "THIN_HISTORY" if thin else ("EXCLUDED_SPORT_LIVE" if sport == "NCAAB" else "OK")
    return {
        "schema": "cla502.xsport_pressure.v1", "sport": sport,
        "ticker": leg["ticker"], "side": leg["side"], "team": leg["team"], "opp": leg["opp"],
        "mid": leg["mid"], "p_def_opp": p_def[leg["opp"]], "p_def_opp_pct": pct,
        "p_def_tercile": tercile(pct), "r_off": r_off,
        "n_prior_team": n_team, "n_prior_opp": n_prior[leg["opp"]],
        "data_status": status, "shadow_shift_logodds": 0.0, "shadow_p": leg["mid"],
        "action": "NONE", "promoted": False,
    }
```

Unit tests to write when Python is allowed [P]:
1. A game on the slate date never enters its own feature (strict `<`).
2. With no prior games the rate equals the league prior.
3. `shadow_p == mid` and `action == "NONE"` for every row.
4. NCAAB rows always carry `EXCLUDED_SPORT_LIVE`.
5. Percentile of the max team is 1.0 and of the min team 0.0.
6. Parity with `CLA-502_scripts/nba_tgf502.jsonl` on 5 sampled team-games (`fdt`, `own`).

### 5.4 Post-mortem query (to run in every loss autopsy) [P]

```
for each lost ticket:
  1. split out QB/star bust team-games first (stat < 0.6 × own last-8 mean)   # CLA-410
  2. for the remaining missed legs: residual = hit − mid by p_def_tercile
  3. report "pressure-attributable" only if HIGH−LOW residual < −3 pp with game-clustered |z| ≥ 2
     AND the bust-excluded cell agrees in sign
  4. otherwise tag cause = {bust_cluster, leg_reuse, wave_concentration, in_game_buy, other}
```

### 5.5 Promotion criteria (all required) [P]

1. The family is pre-registered in the multiple-testing ledger, with this brief's roughly 62 contrasts plus 2 walk-forward fits counted. The same goes for CLA-131 (414), CLA-221 (16) and CLA-316 (about 116).
2. Forward test on legs placed or quoted *after* registration: game-clustered t of 3.0 or more on the residual against the **mid** (not the ask), with the sign agreeing in both halves of the forward window.
3. Test log loss **and** Brier both beat the mid-only baseline on an untouched holdout. The Dec 27+ sealed set stays sealed for this purpose.
4. The effect survives (a) excluding bust clusters, (b) a pace/total control (NCAAB, NHL), and (c) a NO-side-only general drift control, so that "NO legs above the mid" is not counted as a pressure effect.
5. Size needed: at the NBA's SE of about 1.0 pp per tercile with about 1,100 legs and 55 games, detecting a 1 pp effect at t = 3 needs an SE of about 0.33 pp, about 9× more games (roughly 500 per tercile, about a full season). For NHL points NO legs it would take about 3 seasons.
6. Paper-test on single contracts first. Then Blaine's explicit sign-off. Until all of the above, `shadow_shift_logodds = 0`, `action = NONE`, and no change to live parlays, Dabble slips or model code.

### 5.6 Test plan per sport (forward, shadow only)

| Sport | Plan | Earliest readable |
|---|---|---|
| NFL | Pull 2026 participation or FTN charting into the allowed directory. Re-run CLA-316's leg tests, plus L3 on Kalshi rushing ladders (`data/raw/weekend_football/`) against the mid | When 2026 charting lands; playoffs too few |
| NBA | Log `cla502` rows daily on all Kalshi NBA legs. Re-score L1 with a NO-side drift control (NO legs not facing high pressure as the comparison) every 14 days | Roughly late February for 1 pp at t 3 |
| NHL | Same, plus a rink-bias check per season. Track L4 against SOG ladders | 2027-28 season |
| NCAAB | Research only. Re-check L2 pace on the March slate against the close | March 2027 (research only) |
| NCAAF | No further work unless charting appears. Bowls are too few | — |
| MLB | No new feature. If revisited, first show split-half 0.3 or more for batter-vs-pitcher-type splits on 2024–2025 | Spring 2027 |

---

## 6. Maya's red-team notes on this brief

- **Proxy-price trap avoided.** NBA and NHL residuals are against the **mid** (`mp`, or (ask + bid)/2), not the ask. The NBA panel's `mp` is the side mid at the last pre-tip quote (CLA-053).
- **Leakage.** Every team feature uses strictly earlier slate dates. One minor exception: the NHL shrinkage target is the full-period league mean of each count. That is a league-level constant and no team outcome enters it, but a strict build should use expanding league means. Tercile cuts are either slate-relative (NBA) or learned on training-period rows only (NHL, NCAAB). The NBA percentile uses only the cross-section of teams on the slate, not outcomes.
- **Sample-size illusion caught twice.** NHL's offset improved training log loss by 0.007 and lost 0.015 out of sample. NCAAB's favourite-press contrast reached z 2.3 in December after z −1.6 in November.
- **Mixed-side drift.** NBA NO legs 85%+ beat the mid in every pressure tercile (+0.8 to +2.5 pp). Any "high pressure helps NO" claim must beat the NO-side baseline, which it does only at z 1.1.
- **Data defects found.** The `stl` field in `CLA-163_scripts/nba_tg.jsonl` correlates 0.00 with opponent turnovers, so treat it as suspect. The NCAAF summary folder holds sealed Dec 27+ games, so any reuse must filter by start time first, as done here.
- **Not tested.** True NBA trap/hedge rates (no tracking data), NHL forecheck from shift or tracking data (not on disk), NFL 2026 charting (outside the allowed directory), MLB pitch-level splits (one day of Statcast on disk).

---

## 7. Multiple-testing ledger entry

| Family | Tests in this brief | Max \|z\| | Out-of-sample result |
|---|---|---|---|
| NBA ofdt × market × side terciles | 24 cells / 8 contrasts | 1.2 | Walk-forward worse |
| NBA pooled contrasts | 7 | 1.15 | — |
| NBA response interaction | 8 cells / 4 contrasts | 1.1 | Wrong order |
| NBA right tail | 5 | not readable (n 40) | — |
| NHL player-game SOG/points terciles | 8 contrasts | 1.6 | Wrong-sign mechanism |
| NHL Kalshi points NO | 1 + 1 walk-forward | 0.5 | Walk-forward worse |
| NCAAB spread/upset/total contrasts | about 25 | 2.3 (sign flips) | Fails across periods |
| NCAAF | 2 | 0.6 | — |
| **Total** | **about 62 contrasts + 2 walk-forward fits** | **2.3** | **0 promotions** |

---

## 8. Files

`research/claude_architect/reports/CLA-502_scripts/`:
- `nba_tg502.jsonl`: 688 NBA team-games with own/opponent turnovers and possessions.
- `nba_tgf502.jsonl`, `nba_tgj502.jsonl`: as-of `fdt`, `own`, opponent fields.
- `nba_legs502.jsonl`: 10,685 graded Kalshi NBA legs with pressure fields.
- `nhl_fc_games.jsonl`: 600 NHL games with hits, giveaways and takeaways by team.
- `nhl_tf502.jsonl`: 1,200 team-games with as-of FP, LOSS and H.
- `nhl_rows502.jsonl`: 12,861 player-games plus 2,136 Kalshi legs joined.
- `cfb_raw502.jsonl`: 314 NCAAF team-defence and passer lines. **Contains sealed Dec 27+ rows. Filter `d < "2026-12-27"` before use.**
- `res_ncaab.json`, `res_ncaab_pace.json`, `res_ncaaf.json`, `res_nba_wf.json`, `res_nhl_wf.json`, `res_nba_tail.json`: result files.
- `README.md`: every program that produced the numbers above.

Inputs reused: `CLA-053_scripts/nba_panel_box.jsonl`, `CLA-163_scripts/nba_tg.jsonl` + `nba_poss.jsonl`, `CLA-157_scripts/pl157.jsonl` + `kl157.jsonl`, `CLA-061_scripts/feat.jsonl`, `research/nhl/cos050_cos051_2026-12-22/phys/pbp/*.json`, `data/raw/cfb/summary/*.json`, `research/mlb_specialist/backtests/REPORT.md`, and the CLA-131 / 221 / 316 / 410 reports.
