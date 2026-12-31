# Sandbox bettor world status — 2026-12-30

Generated Dec 30, 2026 10:35 PM PT. All betting results are simulated or paper results.

## 1. Status

| Component | Status | Last activity | Scale | Health |
|---|---|---|---|---|
| Pro Bettor Paper-Trading League | running | Dec 30, 2026 10:35 PM PT | 6 planned captains; planned 6,000–10,000 strategy agents; 0 completed rounds | League build or simulation process is active. |
| Genetic Mutation Lab | stopped | never | 0 agents; 0 rounds | Not built. Included in the league rebuild. The separate GPU society does evolve agents through mutation. |
| Sportsbook vs Sharp-Bettor Arena | stopped | never | 0 agents; 0 rounds | Not built. Included in the league rebuild. |
| Betting Courtroom | stopped | never | 0 agents; 0 rounds | Not built. Included in the league rebuild. |
| Time-Machine Replay Dojo | stopped | never | 0 agents; 0 rounds | Not built. Included in the league rebuild. |
| Bug-Bounty & Edge-Case Hunter | stopped | never | 0 agents; 0 rounds | Not built. Included in the league rebuild. |
| Sandbox Tool Scout (support role) | running | Dec 30, 2026 10:25 PM PT | 1 crawler; 111 cycles | Collecting tools and data sources; findings await audit. |
| GPU bettor society | idle | Dec 30, 2026 3:24 AM PT | 36,864 agents / 18 markets in round 1; 20,480 plus tree guilds / 10 markets in round 2; 3 completed rounds | Completed batch experiment; not a continuously running world. |
| GPU society LLM advisory senators | idle | Dec 30, 2026 2:35 AM PT | 3 senators; 150 games in round 2, 104 in round 3 | Trials completed; blended LLM advice did not improve accuracy. |
| Ideas bot DeepSeek swarm = Spool shadow test | idle | Dec 30, 2026 10:31 PM PT | 5 specialists × 110 markets; 2 rounds; 2 forecast slates | Between slates; another forecast run is scheduled. |
| 50-ticket Shadow Arena | stopped | Dec 30, 2026 10:32 PM PT | 4 strategies; 50 paper tickets; 1 slate(s) | 0 tickets pending; no recurring run detected. |
| Nightly Dreamer (related idea generator) | running | Dec 30, 2026 2:49 AM PT | Nightly hypothesis generator; not a betting competition | Scheduler loop is present between nightly runs. |
| Older self-loop experiments | stopped | Dec 15, 2026 8:27 PM PT | 2 rounds | Historical component; not currently running. |
| Optimist/Pessimist experiment | stopped | Dec 15, 2026 8:37 PM PT | 2 persona agents | Historical component; not currently running. |
| Historical game simulator | stopped | Dec 28, 2026 12:26 AM PT | Game-simulation code and staged data | Historical component; not currently running. |
| Historical mass strategy search | stopped | Dec 15, 2026 8:38 PM PT | Bulk strategy backtests | Historical component; not currently running. |

### Compute lanes

| Lane | Status | Latest activity | Details |
|---|---|---|---|
| Agent37 | running | Dec 30, 2026 8:19 PM PT | 2 local batch controller(s); daemon up; watchdog: 1 running, 2 queued; balance <redacted> (Dec 30, 2026 10:33 PM PT) |
| Runpod | stopped | Dec 30, 2026 8:24 PM PT | Credits exhausted (estimated balance <redacted>); compute switched to Agent37. |
| Freebuff | running | Dec 30, 2026 10:35 PM PT | 4 active job(s); 17 queued brief(s); daemon up |
| OpenCode | running | n/a | 2 active job(s) |
| DAEX | running | n/a | Supervisor daemon present; remote job activity not inferred. |

## 2. Leaderboard

These are separate experiments, not one unified league. Alternate-line P&L assumes $1 staked per historical leg, before fees. Swarm P&L assumes one contract per qualifying leg, after fees.

| # | Agent / strategy | Paper P&L | ROI | Hit rate | Sample | Validation |
|---|---|---|---|---|---|---|
| 1 | NBA three-pointers hybrid parliament | n/a | n/a | 57.2% | 3,674 predictions | Fresh historical out-of-sample; baseline 54.1%; market 58.7%; live capped blend |
| 2 | NBA spread alternate lines, top 10% confidence | +$15.39 | +5.8% | 94.7% | 264 legs | Historical out-of-sample; real sportsbook prices, before fees; selected subset; basis for live ranking boost |
| 3 | NBA total alternate lines, top 10% confidence | +$6.56 | +2.5% | 91.7% | 265 legs | Historical out-of-sample; real sportsbook prices, before fees; selected subset |
| 4 | NCAAB spread alternate lines, top 10% confidence | +$1.65 | +1.2% | 90.6% | 138 legs | Historical out-of-sample; real sportsbook prices, before fees; selected subset |
| 5 | NCAAB moneyline parliament, top 35% confidence | n/a | n/a | 88.2% | 15,333 games | Historical out-of-sample; market on same games 87.8% |
| 6 | NCAAF moneyline parliament, top 35% confidence | n/a | n/a | 83.9% | 9,510 games | Historical out-of-sample; market on same games 67.7% |
| 7 | DeepSeek swarm, unmodeled markets, 85–95% band | +$0.81 | +4.7% | 94.7% | 19 contracts | Forward shadow, after fees; too few slates to validate |
| 8 | DeepSeek swarm, modeled markets, 85–95% band | +$1.17 | +9.9% | 100.0% | 13 contracts | Forward shadow, after fees; too few slates to validate |
| 9 | Shadow Arena: prot plus tail boosters | n/a | n/a | 26.7% | 15 tickets | Forward paper tickets; leg hit rate 93.0%; 1 slate(s), not validated |

### Forward swarm detail

110 forecasts (2026-12-30: 50, 2026-12-31: 60); 50 settled; cost $0.16. Latest grading: Dec 30, 2026 10:31 PM PT.

| Arm | Settled | Brier (lower is better) | Kalshi midpoint Brier | 85–95% hits | 85–95% ROI after fees |
|---|---|---|---|---|---|
| Arm A Unmodeled (All) | 30 | 0.11276 | 0.10926 | 18/19 | +4.7% |
| Arm A Periods | 14 | 0.12466 | 0.124 | 8/8 | +11.7% |
| Arm A Props | 16 | 0.10235 | 0.09635 | 10/11 | -0.3% |
| Arm B Model Only | 20 | 0.07961 | 0.07727 | 13/13 | +9.9% |
| Arm B Swarm Only | 20 | 0.0695 | 0.07727 | 13/13 | +9.9% |
| Arm B Walk-Forward Stack | 20 | 0.07961 | 0.07727 | 13/13 | +9.9% |

### Shadow Arena detail

| Strategy | Tickets won/lost/pending | Leg hit rate | Settled legs |
|---|---|---|---|
| prot star floors | 1/14/0 | 91.0% | 288 |
| prot plus tail boosters | 4/11/0 | 93.0% | 270 |
| right tail rockets | 0/10/0 | 15.6% | 45 |
| dabble16 v21 | 0/10/0 | 71.8% | 149 |

## 3. Ideas from the top bettors

Most GPU agents are numerical models; their ideas are inferred from learned feature weights. The DeepSeek swarm saves probabilities but not its written reasons.

| GPU strategy family | Round 1 elections won | Emphasis |
|---|---|---|
| MINUTES_ROLE_HAWK | 39 (24%) | Minutes, starting roles, rest, absences and blowout risk. |
| SHARP_MARKET_FOLLOWER | 35 (22%) | Line movement, sharp-versus-soft book disagreement and liquidity. |
| FORM_MOMENTUM_HUNTER | 25 (16%) | Recent form and sudden changes in efficiency. |
| CONTRARIAN_FADER | 17 (11%) | Fade overheated form and expect regression. |
| SIDE_FIRST_PURIST | 14 (9%) | Choose the main-line direction, then an alternate line in that direction. |
| MATCHUP_NERD | 13 (8%) | Offensive, defensive and physical matchups. |
| TAIL_ALT_HUNTER | 13 (8%) | High-probability alternate lines farther from the main line. |
| CALIBRATION_QUANT | 4 (2%) | Align predicted probabilities with observed frequencies. |

| Idea | Evidence | Live status / next step |
|---|---|---|
| Combine specialized NBA three-point agents using recent shooting volume, missing teammates and bookmaker disagreement. | 57.2% vs baseline 54.1% on 3,674 fresh historical props; market favorite 58.7%. | Live: default-enabled blend, capped at a 2 percentage-point change. It still trails the market. |
| Favor NBA alternate spreads when the side-first model has a strong main-line lean. | Top 10%: 94.7% on 264 legs, ROI +5.8%. All: 86.4% on 2,642. Before fees. | Live ranking boost. |
| Trust college basketball alternate totals less until pace modeling improves. | 84.7% hit rate vs 89.5% average price on 1,738 legs. | Live ranking penalty and a veto on college total YES legs. |
| Split NBA alternate lines by side: confident away-team spreads and overs when pace supports scoring. | NBA away spreads, top 20%: 92.4%, n=170, ROI +3.2%; NBA overs, top 10%: 95.7%, n=115, ROI +6.9%. Before fees. | Test next in a preregistered forward shadow test; these splits were discovered by examining results. |
| Use player absences and recent minutes to predict rebounds. | Round 1 rebound parliament hit 56.6% on 16,509 games; opponent absences were its largest rebound weight (+0.49). | Test next with confirmed pregame lineups and rebound tracking. |
| Pick NHL winners with expected-goal share and back-to-back fatigue. | Round 1: 57.0% vs recorded market baseline 50.2% on 12,488 games; roughly equal to the existing model. | Test next against verified pregame prices and confirmed goalies; check the unusually weak market baseline. |
| Give spread and total models new sports information. | Round 1–2 spreads and totals stayed near 50–52% across all games; adding tree models earned no round 2 promotion. | Test next: lineups, defensive matchups, pace, referees and KenPom college pace. |
| Use five cheap DeepSeek specialists, followed by peer revision, to forecast uncovered markets. | Average distance from Kalshi midpoint: 1.5 percentage points. Unmodeled Brier 0.11276 vs midpoint 0.10926; modeled-market Brier 0.0695 vs midpoint 0.07727. | Shadow only; preregistration prohibits direct live promotion. Future tests should add sports context and save reasons. |
| Do not blend LLM injury-text or persona votes into the GPU parliament. | Round 3, 104 NBA games: numeric parliament 56.7%, injury-text senate 43.3%. | Rejected; not promoted. |
| Pair protected player floors with independent extreme-tail legs rather than using only high-rung breakout bets. | Shadow Arena: floor-plus-tail tickets won 4/15; breakout tickets won 0/10. | Repeat on new forward slates before drawing conclusions. |

## 4. Stalled, broken, and repair history

- The six-captain Pro Bettor League has no completed leaderboard.
- The Jan 1 Spool forecast run depends on a background waiter, which would not survive a box restart.
- The separate 50-ticket Shadow Arena is stopped; no recurring run is scheduled.

### Recorded repairs

- Dec 30, 2026 10:31 PM PT: Fixed the Spool grader's fee formula, which charged 100 times the preregistered Kalshi fee, changed its significance threshold to the preregistered BH q <= 0.05, and regraded all available forecasts.
- Dec 30, 2026 10:31 PM PT: Requeued the failed Pro Bettor League and its five arenas on Freebuff as 00_FBQ-PRO_BETTOR_SANDBOX_LEAGUE_RETRY; heavy computation is limited to Agent37 with a $1 cap.
- Dec 30, 2026 10:31 PM PT: Started a one-shot background waiter to generate the required third Spool forecast slate on Jan 1, 2027 at 9:45 AM PT, within the existing $15 cap.
- Dec 30, 2026 10:32 PM PT: Graded the outstanding Dec 26 Shadow Arena tickets, restored 20 earlier Dabble leg grades that the regrade had lost, and changed the grader to preserve previously settled grades.

## Sources and regeneration

- research/sandbox_league/, research/bettor_society/, research/spool_shadow/, research/shadow_arena/
- Compute: research/compute_lanes_gb175/watchdog_state.json, research/runpod_gpu/runpod_budget_state.json, local processes and user crontab.
- Live wiring: research/live_snipe/promoted_mainline_models.py and research/live_snipe/leg_policy_v2.json.
- Regenerate weekly: python3 research/sandbox/sandbox_status.py (or --stdout to print without writing).
- GPU historical results exclude the Dec 28–Feb 25 final holdout. Spool is a separate forward shadow test beginning Dec 30.
