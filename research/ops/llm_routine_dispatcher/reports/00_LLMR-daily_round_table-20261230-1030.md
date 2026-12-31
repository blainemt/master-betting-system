# Daily agent round table — 2026-12-30 10:30 PT slot (failover)

**Role:** Coordinator (Workforce/Scientist).
**Mode:** Research / analysis / coordination only. No bets, no orders, no RFQs, no Dabble slips, no live-model edits, no messages, no process changes, no SQLite opened, no git commit or push. All new files are inside `research/freebuff_runs/`; this report is at the requested dispatcher path and did not exist or appear in git before this write (`git ls-files --error-unmatch` failed).
**Scope:** NBA, NFL, NHL, NCAAB, NCAAF, MLB only. Each sport's data and models stay separate.
**Rules honored:** Protected Picks stay on for Kalshi parlays; Dabble slips are exactly 16 legs; stakes in dollars; nothing goes live without Blaine's explicit yes; forward promotion bar is t >= 3.0 unless stated; data cutoff for any backtest is on or before 2026-12-26. Dates after 2026-12-26 are quoted only from already-written grading/audit reports.

**Why this report is late:** Failover path. The Claude job `daily_round_table-20261230-1030` was rerouted to this Freebuff worker.

---

## 0. Coordinator summary and board decisions

### 0.1 Measured progress toward the targets (plain numbers)

- **Raw per-leg accuracy is above 75% on the tracked pool, but the price still wins.** Forward tracker report `research/forward_tracker/report_2026-12-30.md` (generated 10:04 PT): all graded legs n=37,827 / 1,107 games, hit 83.3% vs mean ask 84.1% (hit−ask −0.9pp, 95% CI [−1.4, −0.3]), EV after fee −$0.017 per contract, ROI −2.0% (SEED-MIX).
  - By sport: NBA 18,381 legs / 144 games, hit 82.5% vs ask 83.4%, ROI −2.2%. NCAAB 16,403 / 828, hit 84.2% vs ask 85.1%, ROI −1.9%. NHL 3,043 / 135, hit 82.7% vs ask 83.1%, ROI −1.5%.
  - NFL, NCAAF and MLB have no graded forward rows in this report.
- **Near-perfect alt lines are not there yet.** 95c+ band: 6,649 legs / 1,044 games, hit 94.7% vs ask 97.1%, hit−ask −2.4pp (CI [−3.2, −1.7], REAL negative), ROI −2.7%. That band is a cost center, not a safe floor.
- **Broad 85–95c is negative after fee.** 85–90c ROI −1.61% (date t −2.82); 90–95c ROI −2.53% (date t −6.05, BH q <= 0.05 negative), from the Dec 29 edge-research cycle.
- **Certified OOS edges: still 0.** The Dec 29 edge cycle reports 0 passed OOS, 7 promising-needs-OOS, 0 certified audit winners in 2,546 records (1,733 dead ends, 813 untested).
- **The most recent real-money day was a loss.** Dec 29 final: 36 tickets settled, 0 won at settlement, 1 early cash-out (`D29_RINSER_NBA`, +$0.9613), 35 lost, net −$148.9960 on $154.9338 stake (autopsy `autopsy_2026-12-30.md`). Dec 30 so far: 3 settled AM tickets lost (−$7.49), 17 open at the 16:07 PT check, cash <redacted>, from the CoS 13:00 sweep quoting the afternoon execution-audit note. Dec 30 execution: 13 distinct orders / $32.48 in the morning note, median fill/fair 0.845, EV given up $4.53; afternoon 17 fills / $42.47, median 0.838, EV given up $7.73.
- **The single largest measured bottleneck today is NCAAB calibration.** Blindspots pass 187 (15:32 PT): NCAAB `cal_gb200` sat above the 35-book no-vig consensus on 18 of 19 Dec 30 NCAAB legs; median +3.82pp; geometric-mean cal/sharp 1.039 per leg (≈1.36x ticket overstatement at 8 NCAAB legs, 1.84x at 16). The 7pp sharp gate and the new sharp trim caught 0 of it (0 sharp blocks across 38 receipts). NBA/NHL did not show this upward bias.

### 0.2 What changed on the board today

1. **NCAAB calibration bias (pass 187)** turns the model from "edge" into a one-sided overstatement on 18/19 legs. This is a fix candidate, not an edge claim.
2. **Execution audit (Dec 30 morning note):** ladder rungs do not match their tags (posted multiples 1.44x–19.35x on 50X–1000X tags); the MAX wave is 2 distinct combos under 5 rung labels; 15 combo-fill rows for 13 real orders; 100% of posted size filled; median fill/fair 0.845.
3. **Loss autopsy / miss patterns:** NCAAB became the main miss source on Dec 29 (318/369 = 86.2% vs ask 89.0%, S +10.24). NCAAB spread NO (80.6% vs 88.5%, BH q 0.043) and NCAAB game-total under (80.5% vs 90.8%, BH q 0.022) are the worst cells. Live NCAAB game-total unders: 10 distinct misses in 3 games (44.4% vs 88.5%).
4. **GB-200 lanes closed mostly negative on Dec 30.** NHL E_live_state: 16 rules CONFIRMED as 97%+ live-state hit rates, but no price and no ROI/EDGE claim; all 17 holdout misses came from one game (NSH@TB, 2026-12-29). NFL A_band: 0/76 confirmed. NCAAF near-locks: 0/204 pass and 0 rows at ask >= 0.97. NHL sub-markets: 0/27 confirmed. NCAAB minutes/rest: no positive rule. NBA minutes/rest (GB200-007-R3): 0 confirmed, 20 INCONCLUSIVE / 16 NOT CONFIRMED, holdout n=240 / 10 games / 2 dates, baseline 92.08% vs 90.27% (+1.82pp, p=0.59).
5. **Walk-forward validations rejected further candidates.** CLA-964 (MLB K ladders): reject for promotion; shadow lead S964-1 and a shadow veto flag for strikeout NO ceilings; sealed 2027 test registered. CLA-968 (319 looks), CLA-970, CLA-971 (independence holds; no new rule), CLA-972 (S943-1 rejected as hit-rate feature), CLA-973 (NBA forecast passes its error-share threshold at 10.2% vs 15% bar on first three slates; bid-floor gate D is only a lead, no panel reaches t=2).
6. **Execution research lanes are deprioritized.** Hypothesis ledger 2026-12-30: 14 families, 0 DOUBLE_DOWN, 6 WATCH, 4 DEPRIORITIZE, 4 RETIRED. WATCH: positive_correlation_stacks (best fwd t 2.14, EV +0.071), prop_markets_alt_lines (+0.042), environment_injury_schedule (dead-end 0.48), bankroll_kelly_compounding, longshot_right_tail, goalie_fatigue_alt_totals. RETIRED: 1q_1h_mispricing, microstructure_rfq_timing, matchup_dominant_side, calibration_probability_models.

### 0.3 Board decision: the five experiments to run next

| # | Experiment | Sport | Role | Why it is in the top five |
|---:|---|---|---|---|
| E1 | Sharp-consensus calibration shrink and per-ticket bias gate | NCAAB | Model Researcher (The Professor) | Largest measured error in live money: +3.82pp median over 35-book consensus on 18/19 legs; compounds 1.36x–1.84x per ticket. |
| E2 | Real-quote same-player dependence audit and frozen copula pricing | NBA (primary), NHL (separate) | Correlation Analyst (The Strategist) | Only repeatable dependence signal; needs the missing real same-game combo/RFQ quote panel; pricing input, not a claimed edge. |
| E3 | Goalie workload/rebound fatigue after heavy starts on alt totals | NHL | NHL Specialist (The Expert) | WATCH family; goalie-specific prior-only feature; alt-line/right-tail test on real asks. |
| E4 | Referee crew × pace × foul-prone star interaction on FT props/totals | NBA, NCAAB (separate) | Matchup Engineer (The Tactician) | Granular "officials" factor; crew data exists (108/113 F3 games with crew, 89 officials); prior tests were main-effect only. |
| E5 | Price sub-band × model-minus-price right-tail/alt-line gate | NCAAB | Right-Tail & Calibration Lead (The Marksman) | Lane lead GB200-017: 80–87c + model_p−price >= +0.05 vs 90–95c + model_p−price <= 0; needs real-ask confirmation. |

The full leak-free design, role, success criterion and kill rule for each are in section 3. All five keep the sport's data and model separate, use real Kalshi asks (or real-vig consensus) with the exact taker fee, use ET slate dates, and require pre-registration and a multiple-testing ledger before outcomes are seen. No maker ROI or EDGE claim is made; any future maker claim must run `maker_fill_simulator.py` on `shadow_sim.parquet` with the fill-conditional adverse-selection rule.

**Not promoted today:** no new edge, no new live gate change, no new ticket rule. The only live-relevant recommendation is the NCAAB calibration fix as a **DEPLOYABLE FIX candidate** to test in shadow and replay (E1); it goes live only with Blaine's yes.

---

## 1. Evidence base, rules and limits

### 1.1 Inputs read (read-only)

- Agenda: `research/ops/daily_output/round_table/2026-12-30.md`.
- Standing orders: `BLAINE_STANDING_ORDERS.md` (active rules block; 85% per-leg floor per Blaine Dec 30 8:34 AM PT; side-first; forward recalibration; protected picks; 16-leg Dabble; $2.50 stake schedule).
- Master findings: `research/freebuff_runs/MASTER_FINDINGS.md` (latest routine logs 12:45 PT and 16:50 PT; GB200-006-R5, 013-R2/R3, 014-R3, 015 refill1, 023-R1/R2, 025-R3, 032-R1, 033-R2, 034-R2/R3, 036-R1/R2; FBQ-AC1230-1..4; DISC-016/017).
- Dreamer: `research/dreamer/hypothesis_families_summary.md`, `DREAM_JOURNAL.md`, `CONTRARIAN_BACKLOG.md`.
- Morning brief: `research/ops/daily_output/briefs/latest.md` (2026-12-30 07:40 PT).
- Execution audit: `research/execution_audit/2026-12-30_morning_note.md`, `CUMULATIVE.md`.
- Blindspots: `BLINDSPOTS.md`, `2026-12-30_ncaab-cal-above-sharp-one-sided-bias-gate-blind.md` (pass 187), `2026-12-30_placer-fill-attribution-by-ticker-dup-rungs-d30.md` (pass 186).
- Loss autopsy: `MISS_PATTERNS.md`, `autopsies/autopsy_2026-12-30.md`.
- Walk-forward reports: CLA-964, 966, 967, 968, 969, 970, 971, 972, 973 (headlines and verdict tables).
- Lane reports: GB200-001, 007, 009, 017, 025, 033 fallback reports; GB200-007-R3 holdout eval; Dec 29 edge-research cycle `00_LLMR-edge_research-20261229-1515.md`.
- Grading/audit: `research/forward_tracker/report_2026-12-30.md`, `research/results_grading/preflight_audit_2026-12-30.md`, `leg_grades_summary.json`.
- CoS sweep: `00_FBQ-LLMR-chief_of_staff_sweep-20261230-1300.md` (used only for already-written execution and status numbers).

### 1.2 Guardrails that apply to every experiment below

- Real Kalshi asks or real-vig consensus only. Never use `translated_main_fair` rows for a taker or maker ROI claim (fair == ask, zero-vig). Gate and report real-vig `consensus_main` and real Kalshi asks separately.
- Exact taker fee `ceil(0.07*p*(1-p)*100)/100`; Dabble break-even reference is 0.5345 per leg where relevant.
- Convert UTC timestamps to America/New_York ET `slate_date` before joins (never slice raw UTC `[:10]`). Require multi-date `quote_time_log` + `results.jsonl` Dec-2026 F3 coverage (15+ dates, 23k+ legs); never single-date `real_kalshi_combos.jsonl`.
- Any maker-priced ROI or EDGE claim must run `research/freebuff_runs/maker_fill_simulator.py` against `research/freebuff_runs/fbq404_work/shadow_sim.parquet`. Note: that exact path is currently absent on disk; clean copies exist at `research/freebuff_runs/fbq_fs_20261228_0809_0007_v4_work/bundle/shadow_sim.parquet` and `research/freebuff_runs/gh031_work/input_clean/shadow_sim.parquet`. Use the clean copy and record the path in the pre-registration; do not look for the offloaded `shadow_quotes.db`.
- Strict fill-conditional adverse selection: `E[y | ask_crosses_bid_pretip]`, strict minimum ask <= L at bid and bid+1c.
- One look per pre-registered cell. Count every variant in the ledger before seeing outcomes. Apply BH/Holm across the family.
- 85% model and ask floor for daily Kalshi ladders; Protected Picks stay on; max ask 0.95; side-first.
- No promotion without 15+ fresh ET dates, exact fee, BH q <= 0.05, and a date/game-clustered CI lower bound > 0. Forward promotion bar is t >= 3.0.

---

## 2. Sport-by-sport board (data and models kept separate)

Each sport section gives: measured state, proposed ideas (each with an optimistic case and a skeptical critique), granular matchup factors, side-first selection, right-tail/alt-line breakout, and near-miss/inverse-side notes.

### 2.1 NBA

**Measured state**
- Forward tracker: 18,381 legs / 144 games, hit 82.5% vs ask 83.4%, hit−ask −0.9pp, ROI −2.2% (SEED-MIX).
- Dec 29 distinct legs: NBA 284/319 = 89.0% vs ask 90.7%. NBA prop YES 89/96 = 92.7% vs 91.8% (S −0.90); NBA prop NO 66/74 = 89.2% vs 93.0% (S +2.80).
- GB200-007-R3 (minutes/role/rest, NBA): 139 variants tested, 0 confirmed; holdout 240 legs / 10 games / 2 dates, baseline 92.08% vs 90.27%, p=0.59.
- GB200-006-R5 (NBA sub-markets): 119 filters; 4 confirmed are mostly accuracy statements; combined Bonferroni across R3+R4+R5 (407 tests) = 0 pass. The small holdout cells (e.g., R5-010 30/30, all protected YES) are not an edge.
- Physicality/whistle studies FBQ-240, 298, 524, 761: NO EDGE. Crew data exists (3,662 games, 89 officials, 108/113 F3 games with crew).
- Retired family: `matchup_dominant_side`; DEPRIORITIZE: `ml_feature_models`; WATCH: `positive_correlation_stacks` (best fwd t 2.14, EV +0.071), `prop_markets_alt_lines` (+0.042), `longshot_right_tail`.

**Proposed ideas**

1. **Blowout-benching survival curve for starter props (SUR-02).**
   - *Optimistic case:* GC-006 E2 found blowout explains about 9.2% of misses, and static blowout filters lose after fee because they are crude. A minutes-survival model conditional on pregame spread, opponent, rest and backup availability can fix the low tail of starter props. NBA has 18,381 forward legs and large prop volume. Test lower-tail NOs and alt lines at real asks.
   - *Skeptical critique:* blowout is only 9.2% of misses; the market already prices spread-driven minutes risk; a prior minutes/rest lane (GB200-007) confirmed nothing; nhl/nba box data lack a reliable backup-availability field; high chance of another fee-drag null after multiplicity.
2. **Same-player multi-stat dependence: points+threes and all-UNDER stacks (Q12/Q18/0073), real-quote audit.**
   - *Optimistic case:* same-player dependence replicated in every fold (Dec-2026 F3 lifts 1.02–1.12; historical 1.05–1.62). It is the only repeatable dependence signal on file. If a real same-game combo/RFQ quote panel prices pairs near independence, the joint tail is mispriced. This is a pricing input, not a single-leg edge.
   - *Skeptical critique:* no real same-game combo/RFQ quote panel exists yet; empirical RFQ haircuts (2.47x–57.9x on historical combos) and exact fee likely erase the lift; prior copula studies (FBQ-AC1230-3) found copula adds no measurable value over independence; do not claim ROI without a real quote.
3. **Officials crew × pace × foul-prone star interaction on FT props/totals (GT-03).**
   - *Optimistic case:* crew data covers 108/113 F3 games and 89 officials. Prior local tests were main effects or player-fouls only; the interaction with pace and foul-prone stars is untested in the Dec-2026 real-ask panel. Free-throw props and totals can move on extreme crews.
   - *Skeptical critique:* FBQ-761, FBQ-298, FBQ-823 and FBQ-085 were all NO EDGE; closing lines likely include known referee assignments; crew samples are small and regress to the mean; another multiple-testing family on thin cells.

**Granular matchup factors:** height/physicality were tested in FBQ-240 (NO EDGE with roster descriptors and prior-only proxies; NBA raw v2 is current-season only). Recent form and usage/recent minutes are the most available granular features. Officials data are present but unproven. Motivation/milestone incentives (GT-02) and B2B+altitude+time-zone (GT-04) are untested contrarian leads; treat both as data gates until the box/player panel is validated.

**Side-first selection:** keep the model's main-line lean. Dec 29 near-miss examples show this is not cosmetic: Jalen Suggs 1+ threes YES (our side 0.857, ask 0.86) missed; the opposite NO was 0.143 vs ask 0.16 (model −1.7pp before fee), so the inverse side was still not value.

**Right-tail/alt-line breakout:** `*PROT` YES player props at 96c+ went 98/98 in the CLA-819 visible excerpt (95% lower bound 0.970) — a small-n, selected-band anchor, not an edge. The 95c+ forward band is negative (ROI −2.7%). Do not call it "near-perfect."

**Near-miss lines and inverse side (Dec 29, from the autopsy):**
- Cameron Boozer 4+ rebounds YES: actual 3 (margin −1); inverse "at most 3" NO would have hit. Placement model 0.863 vs ask; opposite 0.137 vs ask 0.15 (−1.3pp before fee). Do not trust the inverse side as automatic value.
- Zaccharie Risacher 3+ steals NO: actual 3 (margin −1); inverse YES would have hit. Our side 0.996 vs ask 0.92; opposite YES model 0.004 vs ask 0.07.
- Jalen Suggs 1+ threes YES: actual 0 (margin −1); inverse NO would have hit at 0.16 ask, still priced above model.
- Kenrich Williams 2+ rebounds YES: actual 1 (margin −1); inverse NO would have hit.
- Amen Thompson 6+ assists NO: actual 8 (margin −3; not a near miss but a large overshoot).
- Near-miss tags: `exact_hook_miss` 16, `near_line_miss` 15 across all sports on the Dec 29 slate; inverse-side near-miss studies (FBQ-FS-20261229-1749-0129 NBA props; -1803-0134 cross-sport) are NO EDGE in both directions. A one-point miss does not make the opposite side +EV.

**False-positive flags for NBA:** R5-010/R5-013 holdout cells are 30/30 protected+YES; R5D116 (`abs_spread <= 3 & three_in_four`) was +4.7pp in discovery but −16.3pp on the holdout (1 game); treat any small-cell holdout surprise as noise until it clears 15+ dates.

---

### 2.2 NFL

**Measured state**
- No graded forward-tracker rows yet.
- GB200-025-R3 (A_band_situations): 76 variants, 67 INCONCLUSIVE, 9 NOT CONFIRMED, 0 CONFIRMED; 6 frozen candidates; 0 Bonferroni passes.
- GB200-032-R1 (H_calibration): Kalshi 85–95c universe n=5,910 / 41 dates / 111 games, hit 90.39% vs ask 90.60% (−0.21pp); 0 confirmed; best map beats ask by +0.0000025 Brier, BH q≈1.0.
- FBQ-FS-20261229-1735-0124 (late-season rest/locked-seed starters): NO EDGE. FBQ-241 (physicality): NO EDGE. FBQ-951 (neutral-site/rest): NO EDGE.
- Missing data: real NFL period/F5 quote panel; charting pressures, contested catches, height/weight, CB coverage; officials crew data not built for 2026.

**Proposed ideas**

1. **NFL extreme alt totals/spreads + weather veto (ER4-22, carry).**
   - *Optimistic case:* extreme tails have thin cushions; wind/temp are already measured in the derived features; a clean weather veto can remove high-variance tails without touching the main line. This is a WATCH item, not a dead family.
   - *Skeptical critique:* extreme-tail cells are thin and prone to false positives; GB200-032-R1 shows the 85–95c baseline is already slightly negative; the market prices known weather; data gaps block a real-ask period panel.
2. **NFL 85–95c calibration map vs ask (a deployable pricing fix, not an edge).**
   - *Optimistic case:* hit 90.39% vs ask 90.60% is only −0.21pp; a small shrink from raw model p to the ask/calibrated map could improve ticket joint math in the same way the NCAAB ask/0.94–0.95 fix was proposed. It is cheap to test.
   - *Skeptical critique:* no map meaningfully beats the ask (BH q≈1.0); this is a calibration-only fix and must not be labeled EDGE; multiple maps already tested.
3. **NFL size/physicality mismatch with better charting inputs (WR/CB, OL/DL).**
   - *Optimistic case:* FBQ-241 used only prior YPC/YPR/aDOT proxies because height/weight, pressure and contested-catch data were missing. With real charting features the tail could differ from the market's simple model.
   - *Skeptical critique:* markets price obvious size and matchup edges; proxies already showed nothing; adding new data needs a new pre-registered family; risk of a coverage-join false positive (historical_to_realized_decay).

**Granular matchup factors:** physicality/height is a data gate (no verified charting inputs in the local derived files). Recent form/usage is present (opportunity/usage rolling columns). Motivation (locked seeds, playoff scenarios, late-season rest) was tested and was NO EDGE. Officials are a data gap for NFL.

**Side-first selection:** apply the model's side-first lean before any tail filter. Do not flip to the inverse side just because a leg missed by one point.

**Right-tail/alt-line breakout:** ER4-22 extreme alt totals + weather is the only carried WATCH; do not test new tail cells until the real-ask panel and weather columns are verified pregame.

**Near-miss lines and inverse side:** the Dec 29 autopsy has no NFL legs; the 2026-12-30 forward tracker has no NFL rows. No NFL near-miss line exists in the current graded reports. Do not invent one.

**False-positive flags for NFL:** any "confirmed" small-sample rule on 1–2 games is noise; the 0.97+ near-lock lane is empty (no rows); calibration fixes are not edges.

---

### 2.3 NHL

**Measured state**
- Forward tracker: 3,043 legs / 135 games, hit 82.7% vs ask 83.1%, hit−ask −0.4pp, ROI −1.5% (no SEED flag).
- Dec 29 distinct legs: NHL 57/60 = 96.4% vs ask 91.6% (S −2.62) — recovered after a weak Dec 28.
- GB200-013-R3 (E_live_state): 35 frozen rules; 16 CONFIRMED as 97%+ live-state hit rates, 15 NOT CONFIRMED, 4 INCONCLUSIVE. No price, no ROI/EDGE claim. Holdout 2,100 dedup states / 18 games / 2 dates; all 17 holdout misses from one game (NSH@TB 2026-12-29).
- GB200-014-R3 (F_submarkets): 27 new variants; 0 confirmed. GB200-015 refill1 (G_minutes_rest): 0/39 confirmed; holdout 42 legs / 17 games / 2 dates, 90.48% vs 90.31% (+0.17c, p=0.9742).
- FBQ-963 (physicality), FBQ-957 (linemate zeros), FBQ-956 (PP-promotion unders): NO EDGE. FBQ-987 (SOG/points overdispersion by role D vs F, PP vs non-PP) is in progress (script written; no result yet).
- Family status: `goalie_fatigue_alt_totals` WATCH (12 versions, dead-end 1.00); `environment_injury_schedule` WATCH (0.48 dead-end); `longshot_right_tail` WATCH.

**Proposed ideas**

1. **Goalie workload/rebound fatigue after heavy starts (SUR-04) on alt team totals/unders.**
   - *Optimistic case:* the market and model treat a confirmed starter as binary; heavy 40+ save starts plus short rest or B2B may depress next-start save% and lift goals against; goalie-specific fatigue is not in the main model. NHL alt totals (ER4-24) are a WATCH lane.
   - *Skeptical critique:* `goalie_fatigue_alt_totals` has 12 versions and a 1.00 dead-end rate; GB200-015 found no confirmed rest/minutes rule; starter confirmation noise and small samples (42–100 legs) will make any cell fragile; B2B and travel are already in the market.
2. **NHL live-state 97%+ rules as info only, not a priced edge.**
   - *Optimistic case:* 16 rules confirmed at 97%+ live-state hit rates on discovery and holdout; they can be used as live-state calibration inputs or as a veto for opposite-side live bets.
   - *Skeptical critique:* no price is attached; all 17 holdout misses came from one game; the live-markets family is DEPRIORITIZED (in_game_live_markets 88% dead-end); a 97% hit rate at a 97% price is not an edge. Flag as a likely false positive if anyone quotes it as an edge.
3. **SOG/points overdispersion by role (FBQ-987 in progress) for shot-prop alt tails.**
   - *Optimistic case:* role-specific overdispersion (D vs F, PP vs non-PP) can price lower and upper tails better than a single Poisson/negative-binomial; role is pregame-known.
   - *Skeptical critique:* prior NHL prop studies are NO EDGE; the F3 sample is much smaller than NBA/NCAAB; overdispersion may be an outcome-only fit and not beat the market ask; multiplicity across roles and lines.

**Granular matchup factors:** physicality (FBQ-963) is NO EDGE so far. Schedule/rest and travel are in the features. Goalie workload is the fresh angle. Officials for NHL are not auditioned. Recent form is in the features. Motivation is not modeled.

**Side-first selection:** keep the model's lean; the live-state rules must never be used to take the opposite side without a priced edge.

**Right-tail/alt-line breakout:** ER4-24 NHL extreme alt totals 85–95c (WATCH); ER4-09 same-team NO blowout stacks (WATCH); FBQ-968 goalie saves vs opponent skater SOG stack (correlation family, check before reuse).

**Near-miss lines and inverse side (Dec 29, from the autopsy):**
- Philadelphia over 1.5 goals YES: actual 1 (margin −1); inverse "under 1.5" NO would have hit. At placement our side 0.85 vs ask 0.86, sharp 0.885; opposite NO 0.15 vs ask 0.16 (model −1.0pp before fee). Again, the near-miss does not make the inverse side +EV.

**False-positive flags for NHL:** the 16 live-state confirmations are accuracy-only; the single-game miss cluster shows concentration risk; small-goalie-sample fatigue cells should be treated as false positives unless they clear the pre-registered bar.

---

### 2.4 NCAAB

**Measured state**
- Forward tracker: 16,403 legs / 828 games, hit 84.2% vs ask 85.1%, hit−ask −0.9pp, ROI −1.9%.
- Dec 29 distinct legs: NCAAB 318/369 = 86.2% vs ask 89.0% (S +10.24). NCAAB spread NO: 80.6% vs 88.5%, S +8.17, BH q 0.043. NCAAB game-total under: 80.5% vs 90.8%, S +7.90, BH q 0.022. Live NCAAB game-total under: 44.4% vs 88.5% (10 distinct misses in 3 games), BH q 0.000 (tiny n, high concentration). NCAAB moneyline YES 75.7% vs 83.2% (S +2.77, q 0.250).
- Blindspots pass 187 (Dec 30): cal_gb200 above 35-book no-vig on 18/19 legs, median +3.82pp, geo-mean 1.039; NBA/NHL no upward bias.
- GB200-017 lane report: within NCAAB 80–95%, the strongest stable signal is price sub-band × model-minus-price gap: 80–87c with model_p − price >= +0.05 hit above price across discovery folds; 90–95c with model_p − price <= 0 underperformed. Secondary: pregame NCAAB legs in 80–95% hit closer to price than live legs; live legs with small lead_h underperform; rest/B2B no reliable NCAAB effect.
- GB200-023-R2 (G_minutes_rest): 93 rules; 0/29 frozen candidates positive; 14 confirmed negative-edge; holdout baseline 87.33% vs 87.99% (−0.66pp, 2 ET dates).
- FBQ-AC1230-1 (V11 depth+cushion): NOT CERTIFIED, KILL. FBQ-AC1230-3: copula adds no measurable value over independence.

**Proposed ideas**

1. **Sharp-consensus calibration shrink and per-ticket bias gate (E1).**
   - *Optimistic case:* if 18/19 legs are above a 35-book no-vig consensus by a median 3.82pp, shrinking `cal_p` to `min(cal_p, sharp_p)` or blocking tickets with mean(cal − sharp) > +1.5pp removes a large, one-sided, compounding error. It is a cheap deployable fix with direct dollar impact on long tickets.
   - *Skeptical critique:* the consensus is not yet graded on outcomes; the 19 Dec 30 legs are one slate; the bias could be a single sloppy calibration map and not persistent after a refit; the gate could cut many good tickets; must not be called an edge. Test on a 15+ date panel, not one slate.
2. **Price sub-band × model-minus-price right-tail/alt-line gate (E5).**
   - *Optimistic case:* GB200-017 reports 80–87c + model_p−price >= +0.05 hit above price across discovery folds; if it survives a real-ask holdout with exact fee, it can improve the 85–95c band (current 85–90c forward ROI −2.0%). NCAAB has the largest volume after NBA (16,403 forward legs).
   - *Skeptical critique:* the "model_p − price >= +0.05" condition may be exactly the +3.8pp calibration bias in disguise; the lane report is discovery-fold only; 90–95c underperformance may be the known 95c+ cost center; live legs drag the band and must be separated; multiple-testing risk across sub-bands.
3. **NCAAB same-game spread×total positive-correlation stacks (ER4-02).**
   - *Optimistic case:* positive_correlation_stacks is the best WATCH family (fwd t 2.14, EV +0.071); a slow-paced game tends to produce a lower total and a closer/favorite-cover link; the structural correlation can raise joint survival above independence product.
   - *Skeptical critique:* the two losing NCAAB cells on Dec 29 (spread NO, total under) are exactly the likely stack legs; real combo/RFQ markup and fee can erase the lift (NHL FBQ-003 analog found all stresses negative); no verified NCAAB same-game combo quote panel.

**Granular matchup factors:** height/physicality (FBQ-240) is NO EDGE for NCAAB; roster height/weight coverage is 84–95% for 2025–2027, absent for 2023–24, and the audit evaluated spread/total only. Officials/referee crew is a real data opportunity (see E4). Recent form and rest: rest/B2B shows no reliable NCAAB effect. Motivation: conference/bowl/NIT context is untested; do not trust a story without a pre-registered test.

**Side-first selection:** NCAAB spread NO is the weakest cell (80.6% vs 88.5%). Side-first plus the sharp-consensus bias gate should remove legs where the model's main-line lean is the bias. Keep spread YES and total YES separate from NO.

**Right-tail/alt-line breakout:** NCAAB right-tail ceiling props (ER4-26) are data-gated (missing real-ask panel); alt spread cushions (FBQ-FS-20261229-1735-0123) are FAIL, not an edge. The price-sub-band lane above is the only live candidate.

**Near-miss lines and inverse side (Dec 29, from the autopsy):**
- Vanderbilt wins by over 35.5 points YES: actual 35 (minimum 36, margin −1); inverse "under 35.5" NO would have hit. Archived model 0.973 vs ask 0.84; opposite NO 0.027, no opposite ask recorded. The archive probability was overconfident; this is a calibration-bias case, not an inverse-value case.
- Stephen F. Austin wins YES: lost by 1 (margin −1); our side 0.901 vs placed price 0.77–0.78; 3 of 5 recent comparable games went against our side.
- Kenrich Williams 2+ rebounds YES: actual 1 (margin −1); our side 0.857 vs ask, opposite NO 0.143 vs ask 0.16.
- Exact-hook and near-line misses total 16 and 15 distinct misses across all sports on the Dec 29 slate, so the hook effect is real descriptively but inverse-side studies are NO EDGE.

**False-positive flags for NCAAB:** the 18/19 sharp-gap is a red flag against `cal_gb200`, not an edge; the 97%+ NCAAF-style discovery rows and small-sample live-unders (10 misses in 3 games) are concentration traps; any rule that survives only in discovery folds is not confirmed.

---

### 2.5 NCAAF

**Measured state**
- No graded forward-tracker rows.
- GB200-033-R2 (A_band_situations): 1,842 new variants; 56 pass discovery (1 KEEP + 55 AVOID), all INCONCLUSIVE because there is no official holdout. Band baseline hit 87.41% vs ask 90.06% (−2.65pp). Strongest KEEP (Spread + leg line <= 7 + side=no + 60m quote + width <= 1c): n=298, hit 97.99% vs ask 89.35% (+8.64pp), 3/3 folds, Bonferroni pass, no 2026 holdout. Official holdout rows >= 2026-12-28: 0.
- GB200-034-R3 (near-locks): 0/204 pass BH q=0.10 or Bonferroni; Kalshi 2026 extract has 0 rows with ask >= 0.97 and 0 official holdout rows.
- GB200-036-R1/R2 (D_correlation): same-team same-side spread partner +2.16pp within 85–95c (n=5,446 vs 5,352; cluster p=8.3e-06); 2-leg same-team same-side spread joint 87.40% vs independence 80.17% (+7.24pp) and vs ask product 81.52% (+5.88pp). Hardest spread-ladder leg underperforms: 84.21% vs ask 87.02% (−2.80pp, n=1,514). 0 confirmed; no holdout.
- FBQ-FS-20261229-1749-0128 (blowout garbage-time usage): INCONCLUSIVE (2026 season only). ER4-11 (bowl roster shocks): KILL (data).

**Proposed ideas**

1. **NCAAF same-team same-side spread partner correlation stack (D_correlation).**
   - *Optimistic case:* joint 87.40% vs independence 80.17% is a large lift, and the hardest single ladder leg still hits 84.21% (near the 85% floor). Bowl season has many spread/alt-spread markets. If real quotes price pairs as independent, a small same-team spread stack could help the 50x–1000x ladder math.
   - *Skeptical critique:* no 2026 holdout rows; official holdout is empty; real combo/RFQ markup and fee are not in the lift; see the NHL FBQ-003 negative stress; bowl opt-outs/portal shocks are unmodeled; the hardest leg is below its ask.
2. **NCAAF bowl motivation / opt-out / transfer-portal roster shocks.**
   - *Optimistic case:* bowl season has real motivation and roster-shock asymmetry that regular-season models miss; if pregame roster news is timestamped, the market may lag.
   - *Skeptical critique:* ER4-11 was killed for missing data; 2026 NCAAF data cover one season (336 games); no historical props; roster shocks are hard to pre-register and easy to overfit after seeing a lineup.
3. **NCAAF near-lock alt spread NO (GB200-033-R2 strongest KEEP) as a shadow-only candidate.**
   - *Optimistic case:* +8.64pp over ask on n=298 with 3/3 folds and Bonferroni pass is a genuinely strong discovery signal.
   - *Skeptical critique:* zero holdout, zero rows at ask >= 0.97, and 1,842 variants tested; this is a classic multiple-testing false-positive candidate. Do not deploy; put it in shadow and wait for 15+ fresh ET dates.

**Granular matchup factors:** motivation (bowl/opt-outs) is the obvious angle but is data-blocked; height/physicality and officials are missing; recent form is only team-level.

**Side-first selection:** the strongest discovery cell is side=no on spread; keep side-first and do not flip a side without a priced edge.

**Right-tail/alt-line breakout:** alt spread cushions near 90–95c are the right area; current NCAAF real-ask coverage is too thin (no holdout rows). Wait for the bowl-season quote panel.

**Near-miss lines and inverse side:** no NCAAF signed-margin −1 near-miss line in the Dec 29 autopsy. The only bowl card record is the Dec 25 `BOWL20_ML` Kentucky wins YES miss (Penn State 27, Kentucky 20; side_ask 0.62), not a one-point near miss. D30 tickets share a PSU–UK NCAAF team total leg across 3 games — that is concentration risk, not a near-miss signal.

**False-positive flags for NCAAF:** 97.99% on 298 discovery rows with no holdout; 0/204 near-locks after correction; one-season data. Trust none of it until forward scoring.

---

### 2.6 MLB

**Measured state**
- Off-season; no graded forward-tracker rows; no 2026 MLB total market quotes locally.
- FBQ-822 (BUM-style umpire skill): INCONCLUSIVE; the proxy cannot add information beyond market pricing; 2025-to-2026 in-zone stability fell to −0.05.
- FBQ-FS-20261229-1856-0149 (umpire zone/totals): NO EDGE. Umpire features had positive outcome-only slopes in all three folds, but no fold survived multiplicity; RMSE gain tiny/mixed; market slopes insignificant (p 0.28/0.38, q >= 0.47). 2025 real-vig SBR consensus beat every new model on Brier/logloss (p 0.014–0.048). No 2026 totals data.
- CLA-964 (EXT-001, full-season MLB K ladders): 3,862 ladders, 184 dates (Mar 25–Sep 27 2026). At 90–95c, NO ceilings hit 92.6% vs 93.5c mid (−0.91 ± 0.43pp); YES floors hit 93.1% vs 92.1c (+0.94 ± 0.61pp). Walk-forward correction removes about 70% of both gaps on later months; Brier gain t −1.1 to −1.4. Reject for promotion; shadow lead S964-1 and shadow veto flag for strikeout NO ceilings; sealed 2027 test registered.
- FBQ-823 (cross-sport official skill tails): NO EDGE.

**Proposed ideas**

1. **MLB strikeout ladder YES floor vs NO ceiling (S964-1 shadow).**
   - *Optimistic case:* the full-season quoted ladder shows the market's tail prices match the mean reading while results match the median reading; YES floors are the side with room (hit minus bid +2.11pp); this is the only full-season quoted-ladder lead on file.
   - *Skeptical critique:* the gap is under 1pp; exact fee and half-spread consume it; resting NO adverse selection was measured at −1.8pp on legs that fill; walk-forward Brier gain is t −1.1 to −1.4, far below the t 3.0 bar; no 2026 quotes exist now; wait for the sealed 2027 test.
2. **MLB F5/full-game totals with umpire/ABS and park/weather features.**
   - *Optimistic case:* umpire zone and ABS-challenge effects are physically real and could shift K/BB tails; a new season with the ABS data and real MLB total asks would open ER4-25/ER4-29.
   - *Skeptical critique:* no local 2026 MLB totals, no original ABS calls, and every prior MLB umpire study was NO EDGE; the market already prices park/weather and known umpires; data gate blocks any test now.
3. **MLB K/BB prop lower-tail NO ceiling with a shadow veto.**
   - *Optimistic case:* CLA-964's NO-ceiling gap (hit 92.6% vs 93.5c) is a consistent directional warning; a shadow veto can avoid buying overpriced NO ceilings.
   - *Skeptical critique:* the effect is small and not promotion-grade; the market mid may be the better estimate after a 70% walk-forward correction; no live market to verify.

**Granular matchup factors:** umpires/officials are the MLB-specific factor, but every formal test is NO EDGE and 2026 data are missing; height/physicality is not a natural MLB feature here; recent form/rest (pitcher rest) needs a real-quote panel; motivation (playoff race) is not testable in December.

**Side-first selection:** in the K-ladder study the YES floor is the side with room, consistent with side-first; keep the model lean and do not blindly buy NO ceilings.

**Right-tail/alt-line breakout:** K-strikeout alt ladders are the tested vehicle; the shadow direction is YES floors at 90–95c, NOT NO ceilings. A sealed 2027 test already exists; do not run a new look on the same data.

**Near-miss lines and inverse side:** no MLB legs on the Dec 29 slate; the umpire study tested signed near-miss strata and found no signal. No near-miss line to invert now.

**False-positive flags for MLB:** umpire main effects and zone geometry are repeatedly null; a positive outcome-only slope without market-fold significance is not an edge. The S964-1 lead is shadow-only.

---

## 3. The five experiments to try — detailed design

Every experiment below is research-only. It is pre-registered before any outcome is read. Each cell counts toward a ledger. Each uses ET `slate_date` joins, real Kalshi asks or real-vig consensus with exact taker fee, and evaluation data <= 2026-12-26. Dec 27+ data stay sealed and may only be described from already-written grading reports.

### E1 — NCAAB sharp-consensus calibration shrink and per-ticket bias gate
- **Role:** Model Researcher (The Professor). Support: Right-Tail & Calibration Lead for reliability curves; Bugs/Data Guardian for the replay join.
- **Hypothesis:** `cal_gb200` overstates NCAAB leg probability relative to the 35-book no-vig consensus; shrinking to `min(cal_p, sharp_p)` or gating ticket mean(cal − sharp) > +1.5pp improves fee-adjusted EV and calibration.
- **Leak-free test:**
  1. Freeze the rule on paper before touching outcomes: (a) shrink `cal_adj = min(cal_p, sharp_p)` where a sharp read exists; (b) ticket gate: block or shrink tickets with mean(cal − sharp) > +1.5pp over legs with a sharp read.
  2. Build a 15+ ET-date Dec-2026 NCAAB panel (<= 2026-12-26) from `quote_time_log` + `results.jsonl` + `cal_gb200` forecast files; require the full F3 coverage gate (15+ dates, 23k+ legs) and separate pregame vs live; use real-vig `consensus_main`/sharp_p only (no `translated_main_fair`).
  3. Walk-forward: fit the shrink relation on dates 1–10, test on dates 11–15+; score Brier, log-loss, reliability slope, and realized hit vs mean(cal_adj), mean(sharp_p) and mean(ask).
  4. Read-only replay on already-written D29/D30 receipts (no new outcome look) to count surviving tickets and consensus-EV.
- **Success criterion:** on held-out dates, `cal_adj` Brier <= `cal_p` and log-loss <= `cal_p`, BH q <= 0.05 on the pre-registered cells, and the surviving-ticket consensus-EV is >= the ungated set; in the forward shadow, realized hit is closer to mean(sharp_p) than mean(cal_p) and sharp Brier <= cal Brier.
- **Kill rule:** if sharp_p is not better than cal_p on held-out Brier/log-loss, or the bias is not repeatable across dates, stop and treat pass 187 as a one-slate artifact. Never label a calibration fix as EDGE.

### E2 — Real-quote same-player dependence audit and frozen copula pricing
- **Role:** Correlation Analyst (The Strategist). Support: Strategy Lab for the pre-registered cell budget; Forward Tracker for the quote panel manifest.
- **Hypothesis:** same-player same-game legs are positively dependent beyond independence; a frozen empirical copula (or Gaussian/t) raises joint survival and stays positive after exact fee and the real RFQ premium.
- **Leak-free test:**
  1. Freeze copula family and parameters on seasons before 2026-12-01 (training only; no Dec-2026 outcomes). Pre-register cells (e.g., NBA points+threes; NBA points+rebounds/assists; NHL SOG+points) and count them.
  2. Build the real same-game combo/RFQ quote panel from derived quote logs for ET dates <= 2026-12-26 with >= 15 dates and >= 23k legs (F3 coverage gate). Use real asks + exact fee + empirical RFQ premium (FBQ-853). No synthetic ask, no `translated_main_fair`.
  3. Any maker-priced quote: run `maker_fill_simulator.py` on `shadow_sim.parquet` (clean copy path recorded) with fill-conditional adverse selection (`E[y | ask_crosses_bid_pretip]`, strict min ask <= L at bid and bid+1c).
  4. Compare joint survival and net EV of copula vs independence vs product-of-asks; date/game-clustered bootstrap; BH/Holm.
- **Success criterion:** at least one pre-registered cell has net EV > 0 after fee + RFQ premium with date/game-clustered CI lower > 0, t >= 2.5, BH q <= 0.05 on >= 15 dates. Otherwise the result is a **pricing input only** (no trade).
- **Kill rule:** if no real quote panel exists or no cell clears the bar, KILL the trade claim and keep the dependence lift as a model input only.

### E3 — NHL goalie workload/rebound fatigue after heavy starts on alt totals
- **Role:** NHL Specialist (The Expert). Support: Matchup Engineer for goalie/rest features.
- **Hypothesis:** after a 40+ save start with short rest or a B2B, next-start goals against/save% degrade more than the market prices; alt team-total under/over or opponent over cells can capture it.
- **Leak-free test:**
  1. Build a strictly prior-only feature: goalie prior start save count, shots faced, rest days, B2B, three-in-four, opponent shot environment. Freeze the cell grid (thresholds 35/40/45 saves, rest 0/1/2+) and ledger count before outcomes.
  2. Train/fit on historical seasons <= 2025-26; test on Dec-2026 F3 real Kalshi asks on ET dates <= 2026-12-26 (quote_time_log; require 15+ dates; do not pool with NBA/NCAAB). Confirm the goalie start is pregame-known; drop late/unconfirmed starts.
  3. Separate alt team-total under vs opponent over vs full-game total; exact taker fee; date/game-clustered bootstrap; BH/Holm.
- **Success criterion:** at least one cell with n >= 30, net EV > 0 after fee, t >= 2.5, BH q <= 0.05, and a date-clustered CI lower > 0. Any maker quote requires `maker_fill_simulator.py` on `shadow_sim.parquet` with the adverse-selection rule.
- **Kill rule:** if n < 30 or t < 2.5 or the Brier gain does not exceed 0.002 OOS, KILL. Do not repeat goalie fatigue variants without new data.

### E4 — Referee crew × pace × foul-prone star interaction (NBA and NCAAB, separate models)
- **Role:** Matchup Engineer (The Tactician). Support: Officials & Context (The Scouts) for crew assignments.
- **Hypothesis:** crew whistle tendency interacts with team pace and foul-prone player archetype; FT props and totals misprice on extreme crews (GT-03).
- **Leak-free test:**
  1. Use only prior-date, shrunk crew deviations (fouls/100 poss, FTA/100 poss; shrink K=8) and prior-date player archetype (FTA rate, touch/usage). No same-game assignment leakage; missing crew counts as league mean and must be reported.
  2. Freeze interaction cells on historical folds <= 2025-26; pre-register the grid. Evaluate on Dec-2026 F3 real asks <= 2026-12-26 (15+ ET dates, 23k+ legs for the NBA/NCAAB panel; keep sports separate). Check F3 crew coverage (currently 108/113 games with crew; report the gap).
  3. Use exact fee, real-vig consensus/real ask, date/game-clustered bootstrap, BH/Holm across the family.
- **Success criterion:** at least one pre-registered cell with net EV > 0 after fee, date/game-clustered CI lower > 0, t >= 2.5, BH q <= 0.05 on >= 15 dates. Report separately for NBA and NCAAB.
- **Kill rule:** if crew data are missing for the test dates or no cell clears the bar, record DATA_GAP/KILL. Prior main-effect nulls (FBQ-298, 524, 761, 823) mean this is a fresh interaction only; do not recycle the old family counts.

### E5 — NCAAB price sub-band × model-minus-price right-tail/alt-line gate
- **Role:** Right-Tail & Calibration Lead (The Marksman). Support: Model Researcher for the cal_p source.
- **Hypothesis:** NCAAB 80–87c legs with model_p − price >= +0.05 hit above price across discovery folds, while 90–95c legs with model_p − price <= 0 underperform; a frozen gate improves fee-adjusted EV vs taking all 80–95c legs.
- **Leak-free test:**
  1. Pre-register the exact cells: sub-bands 80–85, 85–87, 87–90, 90–95; feature = model_p − side ask; thresholds >= +0.05 and <= 0; separate pregame vs live; side-first only; count every cell.
  2. Freeze on discovery dates (earliest Dec-2026 dates <= 2026-12-26), test on later dates (still <= 2026-12-26); require >= 15 ET dates total and F3 coverage (23k+ legs). Use real Kalshi asks, exact fee, and the sharp-consensus calibration gate from E1 as a control (so the "edge" is not just the +3.8pp bias).
  3. Grade hit−ask, Brier, and net EV; date/game-clustered bootstrap; BH/Holm.
- **Success criterion:** the frozen cell beats the 80–95c baseline in hit−ask by a date-clustered CI lower > 0 and in net EV > 0 after fee, with BH q <= 0.05 and >= 15 dates; the effect must remain after the E1 calibration control.
- **Kill rule:** if the cell disappears after subtracting the sharp-consensus bias or fails the hold-out date split, KILL. Do not promote from discovery folds alone.

---

## 4. Near-miss lines and inverse-side registry (from already-written reports)

A line that barely hit means the opposite side would have easily hit. That is a descriptive observation, not an edge. The Dec 29 autopsy tags 16 exact-hook misses and 15 near-line misses. Concrete examples:

| Sport | Leg (our side) | Result | Signed margin | Inverse side | Was inverse +EV at placement? |
|---|---|---|---:|---|---|
| NCAAB | Vanderbilt wins by over 35.5 — YES | won by 35 | −1 | Under 35.5 NO | Archived our side 0.973 vs ask 0.84; opposite no ask; no value shown |
| NCAAB | Stephen F. Austin wins — YES | lost by 1 | −1 | Opponent wins NO | Our side 0.901 vs placed 0.77–0.78; 3/5 recent comparable went against; no inverse ask |
| NCAAB | Kenrich Williams 2+ rebounds — YES | 1 rebound | −1 | At most 1 NO | Our side 0.857; opposite NO 0.137 vs ask 0.15 (−1.3pp) |
| NBA | Cameron Boozer 4+ rebounds — YES | 3 rebounds | −1 | At most 3 NO | Our side 0.863; opposite NO 0.137 vs ask 0.15 (−1.3pp) |
| NBA | Zaccharie Risacher 3+ steals — NO | 3 steals | −1 | 3+ steals YES | Our side 0.996 vs ask 0.92; opposite YES 0.004 vs ask 0.07 |
| NBA | Jalen Suggs 1+ threes — YES | 0 threes | −1 | 1+ threes NO | Our side 0.857; opposite NO 0.143 vs ask 0.16 (−1.7pp) |
| NHL | Philadelphia over 1.5 goals — YES | 1 goal | −1 | Under 1.5 NO | Our side 0.85 vs ask 0.86; opposite NO 0.15 vs ask 0.16 (−1.0pp) |

**Read:** in every listed case the inverse side was **still priced above the model**, so the miss does not create value. Cross-sport and NBA near-miss inversion studies (FBQ-FS-20261229-1803-0134, -1749-0129) are NO EDGE in both directions. Do not build a strategy on "it barely missed, so take the other side." The correct use is a calibration/guardrail check: if a leg misses by 1 repeatedly, verify that the tail distribution and the price are not overconfident (as in the Vanderbilt and NCAAB extreme-margin cases).

---

## 5. False-positive flags (do not trust as edges)

1. **NCAAB `cal_gb200` "edge" on Dec 30** — it is a one-sided +3.82pp bias above 35-book consensus, not an edge. Shrink or gate it (E1).
2. **95c+ safe floor** — hit 94.7% vs ask 97.1%, hit−ask −2.4pp (REAL negative), ROI −2.7%. It is a cost center.
3. **NCAAF GB200-033-R2 strongest KEEP (+8.64pp, n=298)** — discovery only, zero official holdout rows, 1,842 variants tested. Treat as a false-positive candidate until forward scoring.
4. **GB200-007-R3 `R5D116 abs_spread <= 3 & three_in_four`** — discovery +4.7pp, holdout −16.3pp on one game. Small-cell noise.
5. **GB200-006-R5 NBA holdout cells (R5-010/R5-013)** — 30/30 or small n, all protected YES; not an edge.
6. **NHL 16 CONFIRMED live-state 97%+ rules** — no price, all 17 holdout misses from one game, live-markets family DEPRIORITIZED. Accuracy is not EV.
7. **NCAAB live game-total unders 44.4% vs 88.5%** — 10 misses in 3 games; too small and concentrated to trust as a stable rule; the general direction is a warning, not a case.
8. **Dec 30 ticket tags** — 50X–1000X labels had real posted multiples of 1.44x–19.35x; 15 combo-fill rows were 13 orders; 2 MAX combos under 5 rungs. Ticket-level "success" can be a logging illusion unless order-level fills are used.
9. **Dec 29 "1 win"** — the only win was an early cash-out (+$0.9613); all 35 other tickets lost at settlement. Do not repeat "1W" without the cash-out context.
10. **Near-miss inversion** — rejected in both directions; do not use a one-point miss as an edge signal.
11. **S964-1 MLB K ladder** — shadow lead only; walk-forward Brier gain t −1.1 to −1.4; sealed 2027 test. Do not promote.
12. **`translated_main_fair` rows and any market where fair == ask** — banned for ROI/EDGE claims; use real-vig consensus or real asks separately.

---

## 6. Data gates and what would change the verdicts

- **NFL:** no graded forward rows; no real period/F5 quote panel; missing charting/pressure/height/weight and coaches/coverage data. Needs a verified real-ask NFL panel and a pregame feature audit.
- **NCAAF:** empty 2026 holdout rows (>= 2026-12-28); one-season data; no historical props; bowl opt-out/portal data absent. Needs multi-season odds and a pregame roster-news log.
- **MLB:** off-season; no 2026 total market quotes; no original ABS calls. Needs 2027 real-ask quotes + ABS/umpire data.
- **NHL:** real-ask sample is 3,043 forward legs (thin); goalie start confirmation and workload data need a clean pregame join; SOG overdispersion result pending (FBQ-987).
- **NBA/NCAAB:** quote and prop coverage are good; the gaps are lineups/height for historical folds, referee crew histories per game, and real same-game combo/RFQ quotes for E2.
- **Cross-sport:** a unified real-fill cost envelope (RFC-DREAM-20261230-01) and a single ET slate-date quote panel with a pre-registered cell budget (RFC-DREAM-20261230-02) would stop the repeated fee_drag and multiplicity failures. These are internal architecture fixes; they are not Blaine-facing.

---

## 7. Compliance check

- No bets, orders, RFQs or Dabble slips created or modified.
- No live-model or production code edited.
- No messages sent.
- No SQLite database opened (no `master.db`, `pm.db`, `snapshots.db`, `odds_hist.db`, `-wal`/`-shm`).
- No process started, stopped or killed; port 8787 not called.
- No credential files read; no environment variables or secrets printed.
- No git commit, push or state change.
- Only derived markdown/JSON/CSV/parquet files on disk were read; no raw UTC date slicing; forward dates after 2026-12-26 quoted only from already-written grading/audit reports.
- Report path was untracked and absent before this write; no existing report was overwritten or modified.
- Stakes are in plain dollars. Protected Picks stay on for Kalshi parlays; Dabble slips remain exactly 16 legs. Nothing here goes live without Blaine's explicit yes.
