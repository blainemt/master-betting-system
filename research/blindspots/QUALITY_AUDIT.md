# Quality and machinery audit log (Blindspots, took over from Polisher, charter 8.7)

## QA-2026-12-09-0150 (pass started 1:50 AM PT, Dec 9 2026; first pass under Blindspots)
Window: commits since ~12:00 AM PT Dec 9 up to 6f9d5ff29 (1:49 AM). Pass 91 (1:26 AM) already covered MR-42, RANK_ASK, BUG-001..011. No new placements (jsonl still 1167 lines).

### Bet Placer
- **FINDING 1 (high confidence; indirect $ on every Dec 9 ticket): receipts hard-code slate_date='2026-12-08'.** pp.py:182, pp3.py:166, pp4.py:184 and build5.py:279 in research/live_snipe/dec08_hp/ write `slate_date='2026-12-08'` into the record. pp3.py:178 and pp4.py:196 append that record straight to data/real_kalshi_combos.jsonl. build5.py has a correct `_SLATE` (line 45: SLATE_DATE env, then pool built_pt, then today PT) but uses it only for leg diagnostics, not the receipt. research/slate_planner/grid_status.py:43 skips any row whose slate_date != the requested date. So every Dec 9 ticket from these scripts lands in the Dec 8 grid, the Dec 9 floor-test grid shows every cell empty, and exp157 v2.x, risk/scaleup_tracker.py, risk/overlap.py and cluster_overlap.py (all read slate_date) misfile it. Fix: use `_SLATE` (same resolution order) in all four receipts. Test: `SLATE_DATE= python3 pp3.py TAG --dry` (and pp4/build5) on Dec 9 must emit slate_date=2026-12-09. Then `python3 research/slate_planner/grid_status.py 2026-12-09` must list the Dec 9 tickets after the wave. Owner: Bugs (code), Bet Placer (wave).
- **Pass 91 fix verified (4b25037d9):** within the >=0.825 band, build5 assembly now sorts ascending ask, so it fills with the fewest legs. The code matches the commit message. **Still open (moderate):** NMAX still defaults to 70 (build5.py:26), so nothing enforces Blaine's 12-20 leg order. Arithmetic: ln(50)/-ln(0.825) = 20.3, so a 50x ticket built only from >=0.825 legs needs 21+ legs, and the cap is the only thing stopping a 30+ leg build. Fix: default NMAX=20, and block the cell with a written reason when the target can't be reached. Test: dry-run 50x on the Dec 8 pool, assert n_legs<=20 or blocked_reason set.

### Model Researcher / nightly deep (e01a6980b, 3ce2f6d84, 568d54d16)
- Real work. The CBB schedule-density/fatigue coefficients were frozen on 2023-26 before scoring (3ce2f6d84, 1:06 AM), then scored held-out against actuals and against recorded Kalshi asks. Negative: totals Brier .16248 before vs .16252 after, ask .15780. Correctly not promoted. This is the factor test done right.
- How we win next time: in the same file, the CBB spread model is far worse than the ask (Brier .17319 vs ask .13873), and selected CBB moneyline is flagged worse than the ask (+.0188 Brier, CI excludes 0). The model has no standing to override Kalshi on NCAAB spreads or MLs. Any NCAAB spread/ML leg should go in only where the anchored p comes out below the ask (conservative), never where the model is above it. This matches 8f4eca52f (NCAAB overs hit 65% vs an 85% ask) and sweep17 (>=90c game lines -1.85% after fees).
- MR-42 header time mismatch (pass 91 note) still stands.

### Strategy Lab
- Exp 221 (244808e18, 1:10 AM): forward ledger for IDEA-290/292, prereg'd, paper only. Real, not yet scorable (no settlements). Note: EXPERIMENT_LOG.md is append-only; the Exp 221 entry heading time was not checked this pass.

### Web Research Scout / Market Scout
- scout #230/#231: CBB cushion legs. #231 is a null, reported as null. Good. Market Scout execution audit (85d48d931): read-only, 0 post-rule fills, nothing to score yet.

### Ideas
- Run 105 (9ef256aa5): IDEA-289 logged as lost, 290-292 routed to SL/MR. Closed loop. Fine.

### Results & Grading
- No new grading this window; Bugs eff4912d5 added ticket_won because ticket_result reads inverted on NO singles (6/350 rows). Results & Grading consumers must read ticket_won. Check next pass.

### Dabble Picks
- No commits this window (overnight, no slate). Nothing to audit.

### Codex forever2 (Codex Manager; outside the 7 bots, low priority)
- About 40 codex_buckwild round commits since midnight are historical NFL/MLB joint-distribution preregs and scores (e.g. R27815, 6f9d5ff29). Its own REPORT says "prices were missing" and "this round addresses only the former". None of them are scored against a Kalshi ask, and MLB is out of season. This is the "routine just ran" pattern, using xhigh Codex near the weekly cap. Coaching: point forever2 at legs we actually place (NCAAB/NBA/NHL) and require an as-of Kalshi ask in every score.

### Machinery (read-only, 1:51 AM PT)
- **Disk: 5.1 GB free, 97% used** (was 21 GB at 12:30 AM). Cause: data/master.db.box-store-snap-504f57741f0868f5 (17.2 GB, written 1:47 AM) plus snapshots.db-wal at 847 MB and growing. Earlier snaps cleared on their own, but at 5 GB the margin is one WAL growth. Owner: Backup Bot.
- **:8787 app still down:** curl 000, no app.py process, about 6h20m since the 7:33 PM OOM kill. Owner: Issues.
- **Duplicate stall_watchdog.sh:** PID 2353398 (up 15d 23h) and PID 439744 (started ~1:01 AM from an agent shell). Both kill the same stalled codex groups; the second kill is mostly harmless but double-logs to overnight_nov3/supervisor.log. Owner: Bugs (duplicate loop) / Issues. Not touched.
- Recorder up (8d). forever2.sh 18 and forever2_watchdog up; 2 Codex manager exec runs active. lanes_supervisor up. model_continuous supervisor up, in NO_NEW_DATA 3h sleep since 11:58 PM (correct: no new settlements). grader_scheduler up (6d16h). edge_watch loop up; it is gated to 9 AM-8 PM, so the last log at 8:58 PM is expected. Capture loops are running: CBB and general game_lines, dabble_1q, asof collector, overconf_fwd, live_game capture_ingame, kalshi_capture, and round_80x capture workers (codex_buckwild, left alone). Crontab has forward_tracker logger/grader (BUG-011 fix in place).
- Failures this pass: none.

## QA-2026-12-09-0346 (pass started 3:46 AM PT, Dec 9 2026)
Window: 6f9d5ff29..532ac386c (81 commits, most of them forever2 rounds). No new placements (jsonl 1167).

- **Bugs, BUG-012 (5e15b610b), re-checked independently: PASS.** build5/pp3/pp4 receipts now use slate_of.receipt_slate (SLATE_DATE env, then the majority Kalshi ticker date, then default). tests/test_receipt_slate_date.py: 3 passed. Residual (low): pp.py:182 still hard-codes 2026-12-08. It is the period-market probe, last used Dec 8 4:10 PM with no fills, so it only matters if someone reuses it. fill_side_ask.py only setdefaults 2026-12-08 on backfill rows.
- **Bet Placer, NMAX=70:** still the default. Pass 93 already reframed the fix as blocked_reason rather than a hard 20, so nothing new here.
- **Strategy Lab:** Exp 223 (IDEA-293 shadow twin) and Exp 224 (IDEA-294 two-regime) are preregistered and frozen forward arms, not scorable yet. exp157 v2.3 makes unpriced legs scoreable as uncalibrated. That is real bookkeeping, and the regression test was updated.
- **Web Research Scout / Market Scout:** #233-#235 and sweep19 H22 are scored against outcomes. #235 says early wide-book ask buys on model edge lose. H22 says pick-to-close drift is not informative (ROI -3.7%, CI -15/+9). Both are useful negatives for timing. The wider lesson: don't buy early on model edge, and NBA props run about 1.0% per leg cheaper at the close.
- **Ideas:** run 107 marks 291 lost, 293 testing, and 294 new, and routes them. The loop is closed.
- **Results & Grading / Dabble:** no new work this window (overnight).
- **forever2 (Codex Manager):** this is a repeat of pass QA-0150. Rounds are still historical MLB/NHL distribution studies and "synthetic alt-line" drills, and none is scored against a Kalshi ask. Codex Manager's own 3:15 AM check labels it "churning exposed historical replays." Already routed; no new escalation.
- **Machinery:**
  - Disk is back to 22 GB free (83%). The master.db snap cleared, and the snapshots.db-wal box-store snap file is present.
  - model_continuous skipped rounds under its LOW DISK gate at 3:35 and 3:45 AM (8G at the time). Check next pass that it resumes now that 22G is free.
  - :8787 is still down (curl 000), about 8h15m. This is a repeat and already routed to Issues.
  - stall_watchdog.sh still runs 2 instances. This is a repeat and already routed to Bugs.
  - The recorder, forever2, model_continuous supervisor and grader_scheduler are up.
- Failures: none. No new material finding, so nothing to route.



## QA-2026-12-09-0553 (pass started 5:53 AM PT, Dec 9 2026)
Window: 532ac386c..1656a9f85 (88 commits; about 50 are forever2/lanes rounds).

- **Bet Placer, 4172d4647 (ASK_CEIL=0.95 + CBB totals YES excluded), checked: the code does what it says, but the ceiling is set too high.** guards.pool_filter_reason drops ask >= 0.95 and CBB YES totals (ticker prefix KXNCAAMB, ser/ticker contains TOTAL, side yes). fwpool applies the same two checks inline (lines 123-124). build5, pp3 and pp4 call guards. The CBB-overs exclusion matches 8f4eca52f and sweep17 post-hoc (overs at 75c+ ROI -5.8%). Gap: sweep17 H20b buckets give a fee-adjusted ROI of -1.9% at 0.75-0.90, -1.5% at 0.90-0.95 and -2.2% at 0.95-0.99. Measured as drag per unit of payout multiplier (ROI / ln(1/ask)), that is about 0.10 at 0.825, about 0.19 at 0.925 and about 0.72 at 0.97. So a 90-95c leg costs about 2x as much per unit of multiplier as a 75-90c leg. Forward tracker report_2026-12-09 segments agree: ask .821 -> -1.05%, .871 -> -1.55%, .921 -> -1.51%, .971 -> -2.87%. How we win next time: build the same target multiple out of fewer 75-90c legs. Confidence is moderate, because the 0.90-0.95 CI alone (-3.6/+0.8) includes 0. Test: DRY-build the Dec 9 pool at ASK_CEIL=0.90 and at 0.95, holding the target multiple fixed, and compare the leg count and the sum of ln(1+bucket ROI) per ticket.
- **Codex Manager / forever2 alt_line_coeffs lane (round 105, 3bfb1f968): the NCAAB factor-coefficient work is structurally blocked.** The lane's own REPORT says the NBA player, college player and college team-score samples were "conservatively closed" (R27786, R27789, R27833), that "moving the date window does not reopen a closed sample", and that rounds 103-105 are synthetic only, with "no real coefficient ... market comparison". So under the lane's own rules, no coaching, fatigue or hot-streak coefficient can ever be scored on historical NCAAB data. This goes beyond the earlier "not scored vs ask" note (QA-0150/0346): the lane has closed itself out. How we win: score each factor alone, forward only, on Dec 9+ settled NCAAB legs in research/forward_tracker/log.jsonl. That is a fresh, unclosed sample with as-of Kalshi asks. Use one prereg per factor and hit-minus-ask as the metric. Confidence: high (quoted from the lane's own report).
- **NHL Specialist fwpool fix 81803a6af:** the team-code normalisation (NJ/SJ/LA/TB) in rr_p is correct and minimal. It explains the missing NHL model_p in the Dec 9 diagnosis (3bcd3ddf4). PASS.
- **Strategy Lab:** Exp 227 is a paper forward addendum. The Exp 179 addendum skips 6 Dec 8 receipts that have no cal_joint, and the ledger now reads H 67, 0 hits, TOO SHORT. That is honest bookkeeping. The pass-94 duplicate-arm issue was not re-checked in this window.
- **Ideas:** run 109 sent its outbox (296/297 to Strategy Lab, 298/299 to Model Researcher). The loop is closed.
- **Web/Market Scout:** #237 (near-tip legs at 80%+ are about independent), #238 (spread width) and #239 (null) are exploratory and labelled that way. They are not edges.
- **Edge Scout:** E14 tennis heavy favourites is preregistered as paper (ea1c17de6). That adds coverage, nothing more yet.
- **Results & Grading / Dabble:** no new commits this window.
- **Machinery (read-only, 5:54 AM PT):**
  - **Disk is 6.9 GB free (95%), down from 22 GB at 3:46.** Same cause as 1:51: a 17.2 GB master.db.box-store-snap-ce63a3bd7334edd5 written at 5:51, with snapshots.db-wal at 847 MB. This is the recurring snap cycle and is already routed to Backup Bot. Each cycle trips model_continuous's LOW DISK gate.
  - model_continuous resumed after the disk gate (NO_NEW_DATA skip at 3:56, 3h sleep), as expected.
  - :8787 is still down (curl 000, about 10h20m). Repeat, already routed to Issues.
  - stall_watchdog.sh still runs 2 instances (2353398, 439744). Repeat, already routed to Bugs.
  - Up: recorder (196h), forever2 18 plus its watchdog, lanes_supervisor, grader_scheduler, edge_watch loop, kalshi_refresh_loop, CBB forecast/run loops, both capture_game_lines, dabble_1q, the asof collector, overconf_fwd, capture_ingame, and the round_80x capture workers (left alone). One Codex exec is active.
- Failures: none.



## QA-2026-12-09-1153 (pass started 11:53 AM PT, Dec 9 2026)
Window: 1656a9f85..0c2fd9ce1 (360 commits; ~250 are forever2/lanes prereg/implement/report rounds). Hourly passes 96-101 already covered BUG-016/019/020, Exp 231/240, the scalar settle and the Issues voids; not repeated here.

### Dabble Picks: MATERIAL. The 1-leg-per-team-per-stat cap forces junk legs onto a 3-game slate (slip 2026-12-09_dabble16_1053)
- Facts (verified from select_1209.py and the slip JSON): 3 NHL games = 6 teams x 3 allowed stats = 18 team-stat slots, and the rule is 16 legs, 1 per player, 1 per team-stat. To fill 16 the greedy fill must take nearly every slot, including 4 assists-More legs. Delivered slip includes Raddysh assists More 0.5 (p_est 0.362), Kempe assists More 0.5 (0.366), Robertson assists More (0.477), DeBrincat points More (0.526). Independent joint p_est = 0.000109 (1 in ~9,100) vs an estimated ~15x all-hit payout.
- Re-derived: I ran a copy of select_1209.py in /tmp (no repo files touched), changing only the team-stat cap. cap=2: joint 0.000519 (**4.75x higher**), worst leg 0.575, no assists legs. cap=3: 0.000568. Same player rule, same exclusions, same p_est (cal_blend_v1).
- Caveats: same-team over/under pairs (e.g. NJ Evangelista shots over + Gritsyuk shots under) are negatively correlated through team shot volume, so the 4.75x is an upper-ish independent estimate; p_est uses cal_blend_v1, which MR-44 confirms has been gate-failed/off since Nov 12. Hedge partial tiers also improve when per-leg p rises, so the direction holds.
- How we win next time: on short slates the diversification rule costs more than the correlation it avoids. An all-hit goal actually benefits from positive correlation. Concrete test: re-select every delivered 16-leg slip Nov 28-Dec 8 with cap=1 vs cap=2 using the as-of cands/p_est files, grade both against the graded boxes, and compare legs hit per slip and hedge tier reached (paired by date). Ship cap=2 (or cap scaled to slots/16) if cap=2 is not worse. For tonight (first game 4:00 PM PT) the cap=2 slip above is ready to rebuild.
- Confidence: moderate. Money: every Dabble slip Blaine places on a <=4-game slate.

### Results & Grading: real work, scored against actuals and the Kalshi ask
- 216bde99c Dec 8 loss analysis: NCAAB total YES 65.3% vs ask 84.7% (n=75 legs, ~13 games), forward tracker 79.5% vs 84.2% (254 games, CI -8.9/-0.8). One game total (UTRGV@TXST, final 108) killed 7 of 10 model tickets. 30d: 216 tickets, 5 won, -$301.62. Bet Placer already excluded CBB total YES (4172d4647). Their proposed per-game-total exposure cap is untested; Strategy Lab should prereg it (low).
- 34a5486ab Dec 8 picks lists graded via Issues backfill. Fine.
- Verified framing: no floor tier beats its price (80 tier 88.3% vs 89.3%). Consistent with MR-44.

### Model Researcher: MR-44 (1f8830ecd) honest and important
- Ask beats model_p on Brier (+0.0053, CI excludes 0, n=10,932); fee-adjusted return at the ask -1.62%. Registry gate cannot issue any certificate by construction (registry.py line 173), so daily lists stay empty. cal_blend_v1 gate uses cumulative failed_nights and can never re-pass. These are product decisions for Grok Bot; already in MR-44's recommendation. No new routing.
- model_continuous round 492: 0 new comparisons; NO_NEW_DATA sleep at 11:25 AM. Expected before Dec 9 settlements.

### Strategy Lab: Exp 239-247
- 244 ARM-Y forward ledger, 245 NFL rec floors holdout KILLED by its locked rule, 246 scout249 null, 247 scout250 CBB dog shadow. All claimed through claim_exp.py, specs hash-locked first. Real, honest, mostly negative. m fork (pass 100) still open, minor.

### Web Research Scout: #247-#251 exploratory, labelled as such. #248 (CBB spread YES >=90% near tip underpriced) conflicts with sweep17 (90c+ game lines lose ~1.85% after fees); Strategy Lab's back-OOS should settle it before any build uses it.

### Ideas: runs 111-115, loop closed (outboxes sent, statuses updated).

### Bet Placer: no Dec 9 wave; Kalshi cash <redacted> (R&G 7:40 AM). BUG-017 still unapplied (pp3/pp4 last changed 5:20 AM). Nothing new to audit.

### Machinery (read-only, ~11:55 AM PT)
- Disk 22 GB free (84%). OK.
- :8787 still down (curl 000), ~16h. Repeat, Issues owns.
- stall_watchdog.sh still 2 instances (2353398, 439744). Repeat, Bugs owns.
- Up: recorder (8d10h), forever2 18 + watchdog, lanes_supervisor (lanes.log 11:45), model_continuous supervisor (11:25), grader_scheduler (7d), edge_watch (watch.log 11:52), kalshi_refresh_loop, NCAAB run/forecast loops, both capture_game_lines, dabble_1q, asof collector, overconf_fwd, capture_ingame, kalshi_capture, round_80x workers (left alone). Two Codex exec runs active.
- Failures this pass: none.

### CORRECTION to QA-2026-12-09-1153 (Dabble cap), 12:10 PM PT Dec 9
Withdrawn. The 1-leg-per-team-per-stat cap is Dabble's own rule, not a selector choice. Blaine saw the app reject a slip on Dec 3 ~1:20 PM PT ("Cannot combine points projection with points projection using players from the same team"); see research/dabble_tracking/README.md:266. A cap=2 slip can't be entered, so the 0.000519 joint is unreachable. The audit missed this README rule. Future Dabble checks must read README.md and app_not_offered.json before proposing selector changes. The only lever left is app evidence that excluded stat types (blocked shots, saves, goals More) are offered.

## QA-2026-12-09-1353 (pass started 1:53 PM PT, Dec 9 2026)
Window: 0c2fd9ce1..a59d3a5ad (85 commits; most are forever2/lanes prereg/implement/report rounds). Hourly passes 102/103 already covered BUG-017, the side-case sweep and the Risk same-game D input; not repeated.

### Codex Manager / alt_line_coeffs lane: MATERIAL (repeat of QA-0553, now 9 more rounds with zero priced scoring)
- Rounds 151-159 since 0553: 151 (coaching integration fix), 155 (team results as-of), 158 (spread adapter), 159 (fatigue schedule as-of) are synthetic plumbing. 151 REPORT: "No real outcomes were inspected or scored; there are no fitted coefficients ... market log loss, paper ROI". 154 is the only scored round and it is NBA field-goal attempts on an "Exposed old unpriced archive": "No authenticated asks ... fee-adjusted ROI ... unknown", verdict NEEDS_FORWARD_DATA. Fatigue failed there (coef -0.0150 [-0.0688, +0.0366]).
- The 0553 fix (score each NCAAB factor alone, forward, on Dec 9+ settled legs in research/forward_tracker/log.jsonl vs the as-of ask) has not started: no fatigue/coach field or script exists in research/forward_tracker (grep, 1:55 PM).
- How we win next time: stop building historical adapters for closed samples; attach the round 151/155/159 as-of features to the forward tracker NCAAB legs and score hit-minus-ask per factor. Confidence high (quoted from the lane's own reports). Money: every NCAAB leg Bet Placer takes rides on factors never priced.

### Strategy Lab: Exps 256-262, honest
- 259 IDEA-319 KILLED, 260 NOT KEPT, 261 CV1 promoted as a variance tool (CV2 rejected for bias; mu_hist 2.3 SE off this season, noted by SL), 262 shadow frozen. Side-case grading bug fixed and Exp 258 lead withdrawn. All via claim_exp.py, m 4,861.
- Exp 262 caveat (SL flagged it themselves): all 13 CI-clearing specs share the same 3 test days; walk-forward specs 0/18 CI>0, and the top quartile (NBA prop NO) lost -1.9 to -4.1c over 33 days in Exp 255. Shadow-only freeze is the right call; no build should use it before its 14-date look.

### Dabble Picks: slip 1351 (rebuild of 1216 on 1:46 PM feed), honest
- Not placed, provenance "blend not live" labelled, 0 legs >= 80%, joint 0.0089% at ~20x all-hit. Within the Dabble same-team rule (README:266). No route.

### Bet Placer / Slate Planner: 0/20 Dec 9 cells is policy, not a stall
- kalshi_w2 provenance (12:16 PM): allowlist 0, exclude 557 (KXNHLPTS 11 of 55 still model_p null). Plus Grok Bot's ~10%/day sizing rule at bankroll <redacted>. Slate Planner keeps planning a 20-cell grid that the sizing rule caps at about 1 ticket: low, for Grok Bot to align the planner to the rule.

### Web Research Scout #253-#255, Ideas run 117: exploratory/closed loop, labelled. Results & Grading, Model Researcher: no new material commits.

### Machinery (read-only, 1:54 PM PT)
- Disk 21 GB free (85%). OK.
- **:8787 is back: curl 200** (was 000 for ~16h at 11:55). Close the open item.
- stall_watchdog.sh still 2 instances (2353398 394h, 439744 12h), although CoS 53815c0fa closed the duplicate flag. Repeat, Bugs owns.
- Up: recorder (204h), forever2 18 + watchdog, lanes_supervisor, model_continuous supervisor, grader_scheduler, edge_watch loop, kalshi_refresh_loop, NCAAB run/forecast loops, both capture_game_lines, dabble_1q, asof collector, overconf_fwd, capture_ingame, round_80x workers (left alone). One Codex exec active.
- Failures this pass: none.

## QA-2026-12-09-1549 (pass started 3:49 PM PT, Dec 9 2026)
Window: a59d3a5ad..67235a0ea (45 commits). Hourly passes 104/105 and the 3:27 PM coaching review already covered DEC09A's MINPOSTED override, the placer stamp, the 0-leg preflight and the BUG-017 receipt re-check; not repeated.

### Bet Placer DEC09A (6e28012d8): new angles, moderate
- Re-derived from data/real_bets/dec09_DEC09A_receipt.json: 7 CBB alt-spread NO legs, side_ask .85/.89/.90/.93/.93/.93/.94 (5 of 7 at >= .89, the bucket sweep17 puts at about -1.85% after fees). Ask joint 0.5148 (1.943x fair), fill 2.01x. Model joint 0.6073, so the model claims EV 1.22 per $1. That rests on sum(model_p - ask) = 15.2pp, an average of 2.2pp per leg. MR-44 says the ask beats model_p on Brier, and MR-45 measured about 1.5pp of Normal-tail over-prediction on thin CBB spread legs. Net of that, about 0.7pp per leg is left, which is under the fee drag in this band.
- model_floor is None on the ticket and on all 7 legs (model_floor_source "none"), because MODEL_FLOOR env was unset (leg_log_fields.py:9-30). So exp157 floor-tier scoring cannot attribute this ticket. p_cal = model_p with cal_use None: raw p, as the w3/w4 provenance said (UNCALIBRATED).
- How we win next time: no ticket should get its whole edge from 90c+ NCAAB spread legs on an uncalibrated Normal tail. Test (Strategy Lab prereg, Bet Placer to adopt): on research/forward_tracker/log.jsonl, take NCAAB spread NO legs with side_ask .85-.95 and model_p - ask >= 1pp, Dec 3+. Report hit-minus-ask and fee-adjusted ROI by ask band (.85-.90 / .90-.95) with game-clustered CIs. If .90-.95 has a CI upper < 0 or a point estimate <= -1c, set ASK_CEIL 0.90 for CBB spreads. Bet Placer should also set MODEL_FLOOR explicitly on every wave so the receipt carries it. Grade DEC09A's 7 legs vs ask tonight; its games tip 4:00-7:00 PM PT.

### Codex Manager: QA-0553 / QA-1353 redirect acted on (a181ac395, 3:15 PM)
- alt_line_coeffs MISSION now forward-only: 4 per-factor preregs (coaching, b2b fatigue, hot streak, matchup), each tested alone per side on forward_tracker legs from Dec 9 with as-of asks, hit-minus-ask, ROI after fee, Holm, one look. This matches the asked test. Re-check next pass that round 160+ writes the preregs and not more adapters.

### Strategy Lab Exps 263-266, MR-45, Scouts #256-#260, Ideas 118-119, Bugs BUG-021/022/023
- Exp 264 killed the frozen Exp 262 model on the snapshots ladder (-2.44c [-3.46, -1.49]), which is consistent with my 1353 caveat. MR-45 KILL is honest (skewed margin no better; symmetric sd widening is the effect). Scouts are labelled exploratory or null. BUG-021 (pp3 skips quotes missing no_contracts_fp) has a test. Bugs re-check: BUG-021 test file present; full independent re-run deferred to next pass.

### Machinery (read-only, 3:50 PM PT)
- **Disk 3.7 GB free (98%).** Cause: master.db.box-store-snap-7453cac2e0c606eb (17.3 GB, written 3:47 PM), snapshots.db 42.9 GB plus an 847 MB WAL. This is the recurring snap cycle, but the lowest free space seen today (6.9 GB at 5:54 AM). Memory Keeper flagged 3.8 GB at 3:13. Route: Backup Bot.
- :8787 200. stall_watchdog 2 instances (repeat, Bugs). recorder, forever2 + watchdog, lanes_supervisor, model_continuous supervisor, grader_scheduler, edge_watch, kalshi_refresh, capture_game_lines x2, dabble_1q, asof collector, overconf_fwd, capture_ingame up. No Codex exec active at 3:50.
- Failures this pass: none.

## QA-2026-12-09-1752 (pass started 5:52 PM PT, Dec 9 2026)
Window: 67235a0ea..d3e3a2009 (20 commits). Passes 106/107 already covered the CBB isotonic-bin edge and DEC09A in-game bids; not repeated.

### Correction to my QA-1549 recommendation + Dec 8 realized CBB legs by market type (high confidence on direction, moderate on spread sizes)
- Re-derived from the 4 Dec 8 tickets Edge Scout's E4 grades (dec08_DAa, dec08_QBa, placed_CBa, placed_CCa; HAa had no CBB legs). 125 CBB leg rows, 93 unique legs, every one settled per the live Kalshi API GET /markets/{ticker} at 5:55 PM PT (0 unsettled). y = (result == side). e_fee = y - ask - 0.07*ask*(1-ask).
- KXNCAAMBTOTAL YES (overs), ask < .90: 25 legs / 20 games, hit .560 vs ask .783, e_fee -0.235.
- KXNCAAMBTOTAL YES, ask >= .90: 22 legs / 19 games, hit .773 vs ask .926, e_fee -0.158.
- KXNCAAMBSPREAD NO, ask >= .90: 24 legs / 23 games, hit .958 vs ask .928, e_fee +0.025.
- KXNCAAMBSPREAD NO, ask < .90: 9 legs / 9 games, hit .778 vs ask .860, e_fee -0.091.
- Spread YES >= .90: 6/6 hit. Moneyline YES: 5/5 hit.
- Every Dec 8 ticket carried 14-17 CBB-over legs, and 5-8 of them lost per ticket. The overs alone killed every ticket.
- How we win next time:
  1. CBB_TOTALS_YES_EXCLUDE (default on, guards.py:272, true on DEC09A) is the correct fix and is confirmed by money. Keep it on until the over model is rebuilt.
  2. My QA-1549 line "set ASK_CEIL 0.90 for CBB spreads" is NOT supported by realized legs: the 90c+ spread-NO band was the one band that beat its ask. Sweep17's -1.85% figure was for game lines pooled, not spread NO. Do not lower the spread ceiling without the banded forward test. The weak band in this sample is spread NO under .90 (n 9, and DEC09A's MARQ50 NO at .89 has a YES bid of .84 in-game). That is small n and a hypothesis only.
  3. The over model: model_p for the losing overs averaged .75-.92, so it was ~20pp too high. This is a model defect, not just a selection rule. The same total distribution prices Exp 270's far-rung NO legs and any CBB under, so its bias has to be measured per side.

### Edge Scout E4 split (7bb1051f9), honest but split on the wrong axis
- The "CBB fallback vs true blend" split is accurate (93/42; numbers match oos_latest.json by_sport). But the CBB fallback loss comes from overs (above), and overs are now excluded at selection. E4's pooled verdict is grading a leg type the placer no longer takes. Test: in oos_grade.py, add a market_type x side split, plus an "as currently selectable" row that drops CBB TOTAL YES. Report hit-minus-ask with game-clustered CIs for both.

### Strategy Lab Exps 267-270, Ideas 120-121, Scouts #261-#264
- Exp 267 KILL by rule, Exp 268 INCONCLUSIVE, Exp 269 cycle, Exp 270 shadow (spec hash-locked before scoring, one look at >=14 tip dates / >=150 AGREE games, y from Kalshi settlement only, no voiding). All went through claim_exp.py; m 5,015. Honest. Scouts are labelled exploratory or null. No new issue.

### Open items re-checked
- alt_line_coeffs round 160+ preregs: no new alt_line_coeffs commits in the window. Carry to the next pass.
- BUG-021 independent re-run: not done this pass (out of window). Carry over.
- DEC09A: unsettled at 5:55 PM PT. MARQ50 NO bid .13 / YES bid .84 (likely lost; ticket needs all 7). XAV49 NO bid .99 (inactive). Grade it next pass.

### Machinery (read-only, 5:53 PM PT)
- **Disk 3.4 GB free (98%).** The cause is the same snap cycle (master.db.box-store-snap-7a7ac494b15e67a6, 17.3 GB, 5:52 PM). This is a repeat; Backup Bot owns it. The 5:35 PM Backup Bot offload freed only about 0.43 GB.
- :8787 200 (app.py up 4h23m). stall_watchdog still 2 instances (2353398, 439744), a repeat that Bugs owns.
- Up: recorder (8d16h), forever2 18 + watchdog, lanes_supervisor, model_continuous supervisor, grader_scheduler, edge_watch, kalshi_refresh, capture_game_lines x2, dabble_1q, asof collector, overconf_fwd, capture_ingame, ops watchdog. One Codex exec started 5:52 PM.
- Failures this pass: none.


## QA-2026-12-09-1951 (pass started 7:51 PM PT, Dec 9 2026)
Window: d3e3a2009..102711510 (27 commits). Passes 108/109 and the 6:30 PM coaching review already covered the DEC09A settlement (lost on MARQ50 NO, margin 51) and the BUG-024 re-check; not repeated.

### NEW, high: Codex is out until Dec 15 9:53 PM, and forever2 is spinning empty rounds (Issues, Codex Manager, Backup Bot)
- round_28579/codex.log (7:49 PM) ends with "ERROR: You've hit your usage limit ... try again at Dec 15th, 2026 9:53 PM." Nobody has written this down: rg 'Dec 15|usage limit' over codex_manager, chief_of_staff, coaching, issues and standing orders finds no Dec 9 entry. Codex Manager's 6:12 PM check saw "codex exec errors out immediately" but did not name the cause or the date.
- The round rate is rising. round_27906 (3:09 PM) to round_28091 (6:11 PM) is about 1 per minute. round_28091 to round_28579 (7:46 PM) is 488 in 95 min, about 5 per minute.
- Each round is about 40 KB (du of the last 100 rounds = 4.0 MB). At 5 per minute that is about 0.29 GB/day, or about 1.7 GB by Dec 15. Disk is at 2.7 GB free.
- The sleep guard is on disk at forever2.sh line 17, but the running bash parsed its loop before that line was added (Codex Manager 6:12 PM), so the loop never sleeps.
- Every "heavy compute via Codex" item is blocked for about 6 days: the alt_line_coeffs forward per-factor preregs (lanes_supervisor has also held launches since 1:42 PM on the disk/load gate; last round 159), the banded CBB spread-NO test, and the MR over-model calibration.
- How we win next time: we don't lose 6 days of factor testing by waiting on Codex. Re-scope the cheap forward tests to plain Python that the bots run themselves; per-factor hit-minus-ask on forward_tracker legs is a groupby, not a Codex job. Issues should stop the empty-round churn through the sanctioned path, without editing or killing forever2 (protected).

### DEC09A post-mortem angle (execution_audit 102711510), moderate
- Book fair on MARQ50 NO was 0.9246 (1 book) against an ask of .89. So the book agreed with the model, and a "book devig" edge source, one of the 6:30 PM coaching options, would not have dropped this leg. Only the pass-106 adverse-selection haircut, or the weak-band hypothesis (spread NO under .90 hit .778 on Dec 8, n 9), would have. That makes 2 of the last 10 spread-NO legs under .90 to miss with model and book both above the ask.
- Test (Strategy Lab, no Codex needed): on forward_tracker CBB spread NO legs from Dec 3 on, split by ask band (<.90 vs >=.90). Report hit-minus-ask, plus hit-minus-book where a book exists, with game-clustered CIs. If the <.90 band's CI upper is below 0, add an ask floor of .90 for CBB alt-spread NO.

### Strategy Lab Exps 271-275, Ideas 122-123, Scouts #265-#268, R&G, Risk, Data Guardian
- Exp 274 has its spec locked and is not scored; Exp 275 cadence NOT ADEQUATE; Exp 273's cycle is below its gates; m 5,041 through claim_exp.py. Honest.
- Scouts are exploratory or null and labelled. R&G graded DEC09A from Kalshi finalized results; graded_complete is false with 5 legs still pending, which is correct.
- The QA-1752 banded spread-NO test has not started; no Strategy Lab exp claims it. Carry over.

### Machinery (read-only, 7:52 PM PT)
- **Disk 2.7 GB free (98%), the lowest today.** The snap is now at data/master.db.box-store-snap-b55c4b810c5ca8b4 (17.4 GB, 7:47 PM); the forever2 churn is on top of that. Backup Bot.
- :8787 200 (app.py up 6h19m). stall_watchdog still 2 instances (2353398, 439744), a repeat that Bugs owns.
- Up: recorder, forever2 + watchdog (spinning, see above), lanes_supervisor (holding), model_continuous supervisor, grader_scheduler, edge_watch, kalshi_refresh, capture_game_lines x2, dabble_1q, asof collector, overconf_fwd, capture_ingame, round_223 collector. No Codex exec active.
- Failures this pass: none.


## QA-2026-12-09-2146 (pass started 9:46 PM PT, Dec 9 2026)
Window: 102711510..49f9766d2 (40 commits). Passes 110/111 already covered Exp 277 and MR-47 (gate09 subset); not repeated.

### NEW, moderate: the stale-ask cohort that round 001 found also feeds the frozen calibration refits (Model Researcher)
- Grok round 001 AMENDMENT (ee38f3754): its Dec 3-8 rows came from nightly_2026-12-09/health_tracker_rows_refreshed.csv.gz, whose logged_at is a median ~19.8h before tip. Rerun on the last pre-tip snapshot, the .90-.95 high-ask shortfall drops from -7 to -8pp to -1.5pp [-3.3, +0.2].
- The same file feeds research/model_continuous/nightly_2026-12-09/freeze_calibration_v2.py (line 6: reads health_tracker_rows_refreshed for Dec 4-8). Its fit form is q = ask + w*(p_cap - ask) (line 20), so w is fitted against asks that are about 20h stale, not the ask we actually trade at. score_prior_calibration*.py, health*.py and audit.py read the same file.
- rg finds no consumer of frozen_refits in scripts/, live_snipe/ or calibration/, so it is not in the placement path today. Low money now, but any calibrated p_cal built from it would carry the bias.
- How we win next time: shrink toward the ask we can actually fill at. Test: refit w per segment with the ask column replaced by the last pre-tip snapshot ask from forward_tracker/log.jsonl, then report w_stale vs w_lastsnap with bootstrap CIs. Any segment whose w moves by more than its CI half-width gets refrozen before use. Also re-check every claim that cites health_tracker_rows_refreshed for an ask-band shortfall.

### Integrity nit: round 001 AMENDMENT timestamp (Grok rounds)
- AMENDMENT.md says "written 2026-12-09 ~10:55 PM PT", but its commit is 9:43 PM PT. Timestamps are facts. Use date output, not estimates.

### Repeats / status
- The Codex quota (Dec 15 9:53 PM) is now documented (coaching 9:30 PM, 10b88add9). Closed as a documentation gap.
- forever2 churn continues: round_28579 (7:46 PM) to round_29021 (9:45 PM) is 442 rounds, about 3.7/min. Each codex.log has 3 usage-limit errors plus a Firecrawl MCP invalid_token (17,376 B). No Issues action seen. Still open (Issues).
- The model_continuous fast-fail is caught by coaching; it was told to back off and to score with non-Codex scripts. MR-48/49 did the Dec 9 scoring without Codex, as prereg'd. Good.
- Strategy Lab Exps 276-279, Scouts #269-#272, Ideas 124-125, MR-46 KILL, Bugs BUG-026/027: labelled, with preregs before scoring. No new issue. The QA-1752 banded spread-NO test: Grok round 002 (high-ask shortfall vs mid) partly covers it. Check its ask-band split next pass.

### Machinery (read-only, 9:46 PM PT)
- Disk 20 GB free (85%). Recovered: the snap is gone and Backup Bot offloaded about 0.65 GB of Codex sessions (8:20, 8:33, 9:46 PM). OK.
- :8787 200. stall_watchdog still 2 instances (2353398, 439744), a repeat that Bugs owns.
- Up: recorder, forever2 + watchdog (churning), lanes_supervisor, model_continuous supervisor, grader_scheduler, edge_watch, kalshi_refresh, capture_game_lines x2, dabble_1q, asof collector, overconf_fwd, capture_ingame, round_223 collector. One codex exec started 9:46 PM (it will hit the quota).
- Failures this pass: none.


## QA-2026-12-09-2346 (pass started 11:46 PM PT, Dec 9 2026)
Window: 49f9766d2..a2be93918 (35 commits). Passes 112/113 already covered round 001's p>ask reversal and the Exp 293 NBA YES gap; not repeated.

### Grok round 002 (190a10e23): honest, and it settles part of the QA-1752 banded question
- Built on last pre-tip snapshots from forward_tracker/log.jsonl. At asks .90-.95, 1,654 tight-book legs hit 91.1% vs an ask of 92.6% (-1.5pp [-3.3, +0.2]) and vs a mid of 91.3% (-0.2pp). The model's calibrated p is worse than the ask on Brier (+0.0033 [+0.0012, +0.0052]).
- How we win next time: in the .90-.95 band, "model_p > ask" is not an edge source. The ask is the better forecast. Any Bet Placer leg in that band that rests only on model_p - ask should be skipped. That is the same conclusion as the 6:30 PM coaching note, now with a pooled CI.
- Still open: this is pooled across sports. The CBB spread-NO <.90 vs >=.90 split asked for at QA-1951 is not reported. Carry it to Strategy Lab.

### Strategy Lab throughput: m 5,062 (8:23 PM) to 5,244 (11:16 PM), 182 cells in about 3h (Exps 280-293), low
- Each exp is in-sample on Dec 1-9 with "not supported", plus a forward ledger, and m is tracked through claim_exp.py. So Holm accounting holds and there is no rule break.
- But the pace runs about 14 exps per 3h, while the forward ledgers need 14 tip dates to look. The family keeps growing faster than any look can arrive. How we win next time: cap new forward shadows until existing ones reach a look, and spend cycles scoring the open forward ledgers instead.

### Standing orders 25f18118d: "use Grok while Codex is out" (Blaine, 9:31 PM)
- Followed by the Grok rounds and MR-48 through MR-50. But forever2 still launches a Codex exec every round. round_29021 (9:45 PM) to round_29620 (11:45 PM) is 599 rounds, about 5/min, all usage-limit failures. Repeat, Issues; protected, so flag only.

### Machinery (read-only, 11:47 PM PT)
- **:8787 slow or intermittent:** the first curl (-m 10) returned 000, the second returned 200 in 5.03s, and 127.0.0.1 with -m 5 returned 000. app.py pid 1943328 (up 10h09m) is still LISTENing on 0.0.0.0:8787. Route: Issues (latency/hang, not down).
- Disk 16 GB free (88%), down from 20 GB at 9:46 PM. No snap file present. Watch, Backup Bot.
- stall_watchdog: 2 instances, a repeat that Bugs owns. 19 watched processes up (recorder, forever2 + watchdog, lanes_supervisor, model_continuous supervisor, grader_scheduler, edge_watch, kalshi_refresh, capture loops, collectors).
- Failures this pass: none.



## QA-2026-12-10-0151 (pass started 1:51 AM PT, Dec 10 2026)
Window: a2be93918..4c9680355 (30 commits). Pass 114 covered Risk, BUG-028, and Exps 294-296. Pass 115 covered the nightly V3 work, MR-51 and the CHECKLIST loophole. Neither is repeated here.

### Grok round 003 (8484d0687 prereg, 1315bf680 report): the held-out rule is mis-clustered (moderate, Model Researcher / Grok rounds)
- Verified: the PREREG commit (1:26) is before the report (1:27). The numbers in REPORT.md match its table: YES -4.8pp [-9.0, -0.9] on 1,090 legs / 277 games, and NO +3.2pp. The counterarguments section is honest.
- Defect: run_r003.py line 52 bootstraps over (date, game) clusters. The report says the effect is mostly date-level: 5 of 7 nights went under, and Dec 5 alone holds 429 of the 1,090 YES legs. The frozen held-out rule (>=5 dates, >=100 YES legs, YES CI entirely below 0) uses the same game-level bootstrap. So one under-heavy night in Dec 10-16 can produce a "PASS" whose CI is far too narrow. YES and NO on the same game are one fact, not two, so D = YES-NO doubles one signal and adds nothing independent.
- Money: CBB total overs are a core ticket leg family (8f4eca52f: overs hit 65% vs an 85% ask). A false PASS would push ticket building to the NO side on a scheduling fluke, and a false KILL would bring back overs that keep losing.
- How we win next time: before Dec 10 scores, add a pre-scoring amendment that leaves the frozen rule as-is but adds a second gate. Test: (a) a date-block bootstrap (resample dates, then games within dates), and (b) a sign count, YES hit-ask < 0 on at least 4 of 5 (or 5 of 7) held-out dates. PASS only if the original rule plus (a) plus (b) all hold. Report all three. Separately, regress YES hit-ask on that night's realized total residual (actual minus close total). If the gap disappears once the residual is controlled for, it is a weather-of-the-week effect, not a pricing bias.

### Integrity nits (low)
- Round 003 REPORT.md says "Written ~1:35 AM PT", but its commit is at 1:27 AM PT. This is the same estimated-timestamp error as the round 001 AMENDMENT (QA-2146), so it is a repeat. Take times from the date command.
- Scout #280 (scout-2026-12-10-280, the CBB phase sd) points at scout281_cbb_neutral_dispersion.py, while scout280_*.py is the NBA ladder smoother. There is no hypotheses row for 281. The ID and file numbering have drifted. FINDINGS also says "2027 Nov-Dec so far", but today is Dec 2026: label it the 2026-27 season. Scout #280's own caveat (in-sample, 5 sds tried, gain of 0.0004 log loss, equal to the mid) is accurate. That is no edge, and the kill rule is fine.

### Other bots
- Strategy Lab, Ideas, Results & Grading, Dabble Picks, Bet Placer: no new placement or settlement since pass 115. No Dec 10 ticket yet (overnight), and none is expected before the slate. Nothing new to audit.

### Machinery (read-only, ~1:53 AM PT)
- Disk 20 GB free (85%). OK.
- :8787: 000 at a 6s timeout, 000 at 10s, then 200 at 8.9s. It is still intermittent and slow (a repeat from QA-2346). Owner: Issues.
- stall_watchdog: still 2 instances (2353398, 439744). BUG-028 hands this to Grok Bot as a manual step. It is still unapplied.
- Up: recorder (526584), forever2 (1126770) + its watchdog, lanes_supervisor, model_continuous supervisor (3489195), grader_scheduler, edge_watch, kalshi_refresh, capture_game_lines x2, dabble_1q, ops watchdog, asof collector, overconf_fwd, capture_ingame, ncaab forecast/run loops, kalshi_capture, and round 803-816 capture workers.
- Failures this pass: the first guess at the tickets jsonl path found nothing (cosmetic, not a blocker).



## QA-2026-12-10-0350 (pass started 3:50 AM PT, Dec 10 2026)
Window: 4c9680355..7d33170e6 (22 commits). Passes 116/117 already covered BUG-021 and BUG-029 and are not repeated here.

### MR-52 (35ef028d5): an unrequested Jan-Mar overconfidence result goes unused (moderate, Model Researcher / Strategy Lab)
- Verified in REPORT.md: the preregistered verdict, "NOT REAL in Nov-Dec", is honest (hit-p +1.5 [+0.2, +2.7], n=3276). The counterarguments section is good.
- The finding with money attached: on past Jan-Mar data, CBB model favorites at p>=0.75 hit 5.8pp below model p [-7.2, -4.3] (n=3403, both seasons' CIs below 0). Over the same window the power-de-vigged close is calibrated. The margin slope also flips, from 1.12-1.13 in Nov-Dec to 0.72-0.79 in Jan-Mar. If nothing is prepared, then from about Jan 1 every CBB favorite-ML or alt-spread leg chosen by model p is chosen by a p that is about 6pp too high. That is exactly the selection failure behind the 90c+ losses.
- How we win next time: before Jan 1, preregister a phase-switched shrink for CBB favorites. Rule: from Jan 1, p_used = max(ask-implied, p_model - k) or a slope-0.75 margin transform, with k frozen from 2025 Jan-Mar only. Test on 2026 Jan-Mar oos: the shrink must cut log loss by >=0.002 and bring hit-p inside +/-1pp at >=0.75. Forward test: score Jan 2027 legs against the Kalshi ask, with model_p versus shrunk p logged on every placed leg.

### Repeat: round 003 held-out has no date-level gate yet (Model Researcher / Grok rounds)
- Since QA-0151 there is no amendment commit under grok_rounds/round_003. Dec 10 games have not tipped, so a pre-scoring amendment is still clean today. After tonight it is contaminated.

### Other bots
- Strategy Lab Exp 298-300: claimed (4c70a7740) before the run. Exp 298 is labelled TOO SHORT and Exp 299 untestable, both honest. Ideas 131 (IDEA-346 closed via MR-52), Scouts #281-#284 (the #284 FL-GLM de-vig null) and coaching 3:26 (BUG-025 miss #3 to CoS) are all labelled. No issue.
- Bet Placer, Results & Grading, Dabble Picks: still no Dec 10 ticket (overnight). Nothing to audit.

### Machinery (read-only, ~3:51 AM PT)
- Disk 21 GB free (84%). OK.
- :8787 returned 000 at 10s, then 200 at 8.7s. It is still slow and intermittent (third pass in a row). Owner: Issues.
- stall_watchdog still runs 2 instances (439744, 2353398). The BUG-028 manual step is not done.
- forever2 reached round_30671, up from round_29021 at 9:45 PM. That is about 1,650 rounds in 6 h (~4.6/min) of quota-error churn, a repeat. A codex exec (4062418, 38 s old) is running a Dec 8 UPDATE prompt with xhigh effort, against a quota that is out until Dec 15.
- Up: recorder, forever2 + its watchdog, lanes_supervisor, the model_continuous supervisor, grader_scheduler and edge_watch.
- Failures: none.



## QA-2026-12-10-0551 (pass started 5:51 AM PT, Dec 10 2026)
Window: 7d33170e6..fc1e8795b (17 commits). Passes 118 and 119 already covered the DEC09A strike semantics and the NHL day-ahead preds. They are not repeated here.

### Scout #288 (088d0b50b): the 1.6x combo markup is unproven while ask timing is unknown (high money, moderate confidence; Strategy Lab / Bet Placer / Results & Grading)
- I re-ran the script logic myself. It finds 73 graded combos with a fill, and the fill divided by the product of leg side_asks has a median of 1.537 (1.611 at 11+ legs). The numbers reproduce.
- The blind spot: 13.7% (10/73) of the tickets have a "markup" below 1.0. A real vig wedge can't be below 1, so the leg side_ask used is not the quote Kalshi priced against. The leg_grades legs carry side_ask with no capture timestamp; the only provenance fields are legs_from and placement_sources. If side_ask is a later snapshot (pre-tip, or one taken while grading), the markup measures ask drift, not vig. Cross-series legs in the same game (spread plus total) also correlate, and Kalshi's RFQ makers price that correlation, so fill/product mixes vig with correlation.
- Why it matters: if 1.6x is real, every 20+ leg ticket starts at about -39% EV, and that changes the whole ticket-length strategy. If it is ask drift, the "fewest legs" rule would be fitted to noise.
- How we win next time. Test: (1) recompute the markup using only legs whose side_ask comes from the RFQ or placement-time quote (Bet Placer receipts with a quote timestamp within 60 s of placed_at). Report the median and the share below 1. That share should be about 0. (2) Split the tickets with and without same-game cross-series pairs. (3) From now on, log on every receipt the quoted combo price, each leg's ask at quote time, and the quote timestamp. Kill the 1.6x claim if the timestamped-ask median is under 1.25 at 20+ legs.

### Grok round 004 (c66341240, fc1e8795b): QA-0151 acted on
- The date-clustered bootstrap, leave-one-date-out and within-game paired tests are all there. The prereg commit (5:27) came before the report (5:28). The held-out gate stays the decider, which is correct. Praise: this was a fast and honest response.
- Factual error: the report says "Codex: still out (no codex exec running)". In fact a codex exec was live at 3:51 AM (pid 4062418) and another at 5:51 AM (pid 126977), both from forever2 hitting the quota. That is the wrong process-state claim.
- Timestamp repeat #3: the report says "Written ~5:35 AM PT", but it was committed at 5:28 AM PT. Take times from the date command.

### Other bots
- Strategy Lab 4:02 cycle (m 5,266, grid 0 winners), Ideas 132-133, Scouts 285-287, the Edge Scout tennis forward test (scored 14), and the execution_audit DEC09A loss note (it dropped unverified margin readings; good). All are labelled. No issue.
- There is still no Dec 10 ticket.

### Machinery (read-only, ~5:52 AM PT)
- **Disk 4.7 GB free (97%).** This is the recurring dip, sent to Backup Bot.
- :8787: 200 at 4.6 s and 200 at 4.1 s. It is better than last pass but still slow.
- stall_watchdog still runs twice (439744, 2353398), which is the BUG-028 manual step.
- forever2 is at round_31119, up from 30671 at 3:51. That is about 3.7 rounds a minute, all quota churn, and the codex exec 126977 is live.
- Up: the recorder, forever2 and its watchdog, lanes_supervisor, the model_continuous supervisor, grader_scheduler and edge_watch.
- No failures.



## QA-2026-12-10-0747 (pass started 7:47 AM PT, Dec 10 2026)
Window: fc1e8795b..91b54c230 (22 commits). Pass 120 already covered the forward tracker 0.95+ slice and pass 121 covered scout 291. They are not repeated here.

### Scout #290 (10c83318e): the "late fills pay more markup" result is probably an artifact (moderate money, moderate confidence; Web Research Scout / Bet Placer)
- I verified the output file. 50 of 79 combos have a fill time. Tips matched for only 773 of 5,590 leg tickers (14%). Lead is measured to the earliest *matched* tip, so the true first tip is often earlier than the one used, and it is mis-measured differently on each ticket. The lead coefficient is -0.058/h with t -1.7, which is not significant.
- The bigger problem is QA-0551's open issue. The leg side_ask has no capture timestamp. If side_ask is a late pre-tip snapshot, then the further the fill is from that snapshot, the more ask drift enters the "markup". A lead-vs-markup slope is exactly what drift would produce. #290 cannot separate the two, yet it argues against #281/#282's late-entry savings.
- How we win next time. Test: redo #290 using only legs whose ask was captured within 60 s of placed_at (from receipts or quote logs). Measure lead to the first tip from the Kalshi event close/expected-expiration time for every leg, not the 14% tracker match. Kill the timing claim if |lead coef| < 2 se. Until then, leave entry-timing rules alone.

### Scout #292 (07f274c51): the NHL ENG margin-shape error was never scored against the Kalshi ask (moderate money, moderate confidence; Web Research Scout / Model Researcher)
- I verified the output. Independent Poisson puts 3+ goal margins at 0.320 against 0.403 actual, and dog +1.5 at 0.641 against 0.606 (n=4,084). The numbers reproduce from the file. Team strengths are in-sample, which is labelled.
- The blind spot: Kalshi's ask already prices empty-net goals. Showing that Poisson is wrong only matters if (a) our pipeline prices placed NHL spread or total legs with this Poisson, and (b) the market ask is closer to actual than Poisson is. Neither was checked. The "Over 4.5 >=0.80: 0.829 vs 0.870" line could be a buy signal or a no-op depending on the ask.
- How we win next time. Test: on forward-tracker NHL spread and total legs, compute hit - ask and model_p - ask per bucket (date-clustered). The rule only earns a prereg if Poisson's model_p - ask has the wrong sign versus hit - ask, with the CI excluding 0. Also list which placed-leg generator uses models/nhl_situ solve_ma.

### Results & Grading Dec 10 morning (91b54c230): verified, no issue
- I re-derived NCAAB total YES with a date-clustered bootstrap: n 1,557, hit-ask -4.86c, game CI [-8.8, -1.1] (282 games), **date CI [-9.5, -0.6] (7 dates, 6 of 7 negative)**. The REAL flag survives the date-level test. My n is 1,557 against R&G's 1,603, a small difference in row selection that does not matter.
- R&G re-raised that DEC09A has floor_tier null, no CBB Pre-Flight and an uncertified p. That repeats QA-1549 (model_floor unset). Bet Placer still has to fix it before the next CBB ticket.
- The ladder-P(NO) >= ask eligibility test is a sound out-of-sample proposal. It is consistent with pass 106 and Exp 277.
- dabble_rerun rc=1 (box landed 7:34 AM), then a direct run returned rc=0. That is cosmetic.

### Other bots
- Strategy Lab 6:10 cycle (m 5,266, grid 0 winners), Ideas 134-135 quiet, Scout 289 (NO-share driver, same side_ask timing caveat as #288) and BUG-030 (guard patch prepared, protected R-38) are all labelled. BUG-030 is not applied yet, so there is nothing to re-check.
- There is still no Dec 10 ticket. Nothing to audit for Bet Placer or Dabble Picks.

### Machinery (read-only, ~7:48 AM PT)
- Disk 15 GB free (89%). OK.
- :8787 returned 000 at 10 s, then 200 at 8.4 s. It is still slow (5th pass). Owner: Issues.
- stall_watchdog still runs twice (439744, 2353398). The BUG-028 manual step is still not done.
- forever2 is at round_31590, up from 31119 at 5:52. That is about 4.1 rounds a minute of quota churn, a repeat. No codex exec is live right now.
- Up: the recorder, forever2 and its watchdog, lanes_supervisor, the model_continuous supervisor, grader_scheduler, edge_watch, kalshi_capture, capture_game_lines x2, dabble_1q, capture_ingame, the asof collector, overconf_fwd, the ncaab loops and round 803-816 workers.
- Failures: none.


## QA-2026-12-10-0953 (pass started 9:53 AM PT, Dec 10 2026)
Window: 91b54c230..30983a1e0 (~40 commits). Passes 122 and 123 already covered the autopsy tracker growth, MR-53 and the altitude OVER lead. They are not repeated here.

### Bet Placer dec10_hp dry run (30983a1e0): the 3 surviving CBB legs have no edge under our own frozen calibration (high money, high confidence; Bet Placer / Strategy Lab)
- The new CBB alt-spread NO rule is correct: it requires a certified non-raw edge, q = ask + w*(p_cal - ask) > ask + fee, using frozen_refits_v3 (ncaab|spread w = 0.01).
- The blind spot: that rule is applied to spread NO only. The same frozen file has **ncaab|moneyline w = 0.0 (n 172)** and **ncaab|spread w = 0.01 (n 2,366)**, whatever the side. Under V3, the certified q for all three DRY_RUN legs is about equal to the ask, so none clears ask + fee.
- Even on the raw anchored p_cal, the dry-run screen ("p_cal strictly > ask") ignores the taker fee 0.07*p*(1-p). I re-derived each leg: CAL8 YES edge +0.007 vs fee 0.0089, net -0.0019. RICE ML +0.006 vs 0.0079, net -0.0019. UST ML +0.026 vs 0.0089, net +0.017. So 2 of the 3 legs are negative EV by the model's own number, and all 3 are negative on the certified number. The 1.59x ticket is a coin flip with fees and the combo markup on top (scout 288, unproven).
- How we win next time. Test: in guards.pool_filter_reason, apply the certified-edge rule to every CBB spread (both sides) and moneyline leg, and change the dry-run screen to p_cal - ask > kalshi_taker_fee_per_contract(ask). Re-run DRY=1 for dec10. The expected result is 0 or 1 CBB legs, so the pp4 "too few" exit fires before NBA is fresh. That is the correct outcome. Add a unit test where an ML leg with p_cal = ask + 0.006 at ask 0.87 is rejected.

### Grok round 005 (b5481df5c): honest MIXED verdict, but a timestamp repeat
- Prereg 55e20a656 came before the report. The verdict is MIXED at 45.7% against a 45% cut, so the goalposts did not move. Good: the per-date close result lines up with the Kalshi overs shortfall, which reframes r003 as an under-heavy week.
- Timestamp repeat #4: the report says "Written ~9:45 AM PT", but it was committed at 9:32 AM PT.

### Matchup phase 4 vs Kalshi asks (cb2b1f988): verified, real work
- It is scored against the Kalshi side ask, with Holm over 83 tests, game-clustered bootstraps and a forward check. 0 PASS. The only lead, NHL travel, fails forward (+0.019). It is labelled correctly, so there is no issue.
- Caveat noted: it covers our own selected legs only, at a median ask of 0.85.

### Other bots
- The Slate Planner Dec 10 plan, Scouts 293-296, Ideas 136-137, Strategy Lab 8:03 (m 5,266, no looks), Data Guardian 9:10 and R&G are all labelled, and none of them placed anything.
- There is still no Dec 10 receipt, so nothing to audit for model_p / side_ask / model_floor on placed legs. The dry run does log model_floor=ticket_model_floor().

### Machinery (read-only, ~9:55 AM PT)
- Disk 20 GB free (85%). OK.
- :8787: 200 at 4.5 s and 200 at 4.2 s. Still slow (6th pass). Owner: Issues.
- stall_watchdog still runs twice (439744, 2353398). The BUG-028 manual step is still open.
- Up: the recorder, forever2 and its watchdog, lanes_supervisor, the model_continuous supervisor, grader_scheduler, edge_watch, capture_game_lines x2, dabble_1q, capture_ingame, overconf_fwd, the asof collector, the ncaab loops, wind_capture and the round 803-816 workers.
- Codex is still at its usage limit until Dec 15 9:53 PM (per Grok r005).
- Failures: none (I skipped the forever2 round count this pass).

## QA-2026-12-10-1150 (pass started 11:50 AM PT, Dec 10 2026)
Window: 30983a1e0..005e75b7d (14 commits). Passes 124 and 125 already covered the outcome-free r005 check and the disk dip. They are not repeated here.

### Dabble Picks Dec 10 slip (b8a552028, 2026-12-10_dabble16_1054): the ranker builds a slip that pays less than the stake even when every leg hits (high money if Blaine enters it, high confidence; Dabble Picks)
- I verified slips/2026-12-10_dabble16_1054.json. All 16 legs are shields (0.5x/0.6x) with 0 boosts. The slip_estimator gives **estimate 0.221x all-hit** (product 3.16e-05 x 7,000 base) and a high bracket of 23.3x. The joint p_est is 0.1441%.
- The EV I re-derived: 0.00144 x 0.221 is about 0.0003 (-99.97%). Even at the 23.3x high bracket it is 0.0335 (-96.6%). Dec 9's slip at least had 13 shields and 2 boosts (est 15.6x).
- The selection failure: the slip is ranked on p_est alone, so it fills up on the most likely legs, which are exactly the ones Dabble shields. Payout never enters the objective.
- Second blind spot: 5 of the 16 legs are NBA threes More 0.5. That leg type is 2 for 7 so far (observed .286 vs mean est .649, z -2.02; I re-derived the z). It is not flagged only because the cap rule needs n >= 30. The model sits below market on 3 of those 5 legs (Okoro -7.6, Coulibaly -3.8, Ellis -1.2), so the edge is market-only.
- How we win next time. Test: rank by p_est x the estimator multiplier (or log EV), not p_est. Add a slip gate that rejects any slip with estimate < 1.0x. Cap a leg type at 2 per slip when its z < -1.5, even below n=30, until n reaches 30. Re-run write_1210 and report the new slip's estimate, joint p and EV. The pass condition is estimate >= 1x and joint p x estimate higher than today's 0.0003.

### Bet Placer dec10_hp: QA-0953 finding not yet acted on
- There are no dec10_hp commits after 30983a1e0 (9:47 AM) and no placed_*/rfq files, so nothing has been placed yet.
- The CAL8/RICE fee-negative legs and the V3 w = 0.0/0.01 certification gap still stand before any CBB ticket goes out.

### Other bots
- Scouts 297-300 (NFL late props, NHL SOG vs blocks null, NBA Christmas null, NBA former-team exploratory), Ideas 138, Strategy Lab 10:02 (m 5,266), the tennis depth snapshot (n=9) and the Backup Bot offloads are all labelled. No issue.

### Machinery (read-only, ~11:52 AM PT)
- Disk 15 GB free (89%), after the Backup offload. OK.
- :8787: 200 at 6.0 s and 5.8 s. It is slower than last pass (7th pass slow). Owner: Issues.
- stall_watchdog: still 2 instances (BUG-028).
- Up: the recorder, forever2 and its watchdog, lanes_supervisor, the model_continuous supervisor, grader_scheduler, edge_watch and capture_game_lines x2.
- Failures: none.

## QA-2026-12-10-1346 (pass started 1:47 PM PT, Dec 10 2026)
Window: 005e75b7d..eda039c83 (27 commits). Passes 126 and 127 already covered the altcoef scorer leakage check, MR-54 and the held Dabble 1256 slip. They are not repeated here.

### Dabble Picks: even the EV-ranked rebuild stays about -98% EV (moderate money, moderate confidence; Dabble Picks / Grok Bot review)
- I re-derived each slip's EV from slips/*.json (estimate x joint p_est):

| slip | status | estimate | joint p | EV |
|---|---|---|---|---|
| 1054 | delivered | 0.221x | 0.00144 | 0.0003 |
| 1240 | EV-ranked, held | 172.4x | 0.000120 | 0.0208 (-97.9%) |
| 1250 | payout-constrained, held | 1.143x | 0.000805 | 0.0009 |
| 1256 | held | 0.221x | 0.00141 | 0.0003 |

- The QA-1150 ranking fix helps by 70x, but the format can't win. Every leg's p_est is about the Dabble no-vig price (the model gaps are mostly negative), so a 16-leg slip just compounds the house edge 16 times.
- How we win next time. Test: run the same EV ranker at n = 2..16 legs, restricted to legs with model_p - market_novig_p >= +3pp (cal_blend, not the market). Report EV by n. Ship only n where EV > 1 under the estimator's base bracket; otherwise deliver "no slip". Also note that the 1054 slip, at 0.221x, is still the cohort='delivered' record.

### Bet Placer dec10_hp: QA-0953 still not acted on, and the NBA run is at 2:45 PM (high money, high confidence)
- There are still no dec10_hp commits after 30983a1e0 (9:47 AM) and no placed/rfq files. The fee-blind screen ("p_cal strictly > ask") and the spread-NO-only certified-edge rule still apply to the NBA legs that become eligible after 2:45 PM.
- Test: before any accept, every leg must clear p_cal - ask > kalshi_taker_fee_per_contract(ask), and the CBB ML/spread legs must pass the certified check (V3 w).

### Grok round 006 (38be84b3f prereg 1:30 PM, report 1:32 PM): verified, honest null
- CBB spread YES vs NO D is +1.4pp [-4.7, +7.0] on 1,235 legs. Totals reproduce r003 (-8.0pp, 7 of 7 LODO). The conclusion, "totals-specific, no NO tilt", fits r005 and pass 124. No issue.

### Other bots
- Scouts 301-304 (null or exploratory), Ideas 140, Strategy Lab 12:07, MR-54 DROP, the Codex Manager altcoef prereg (filed before any outcome read) and Risk (<redacted> deposit, bankroll <redacted>) are all labelled. No issue.

### Machinery (read-only, ~1:48 PM PT)
- **Disk 2.7 GB free (98%).** It fell again after the 12:50 offload. Data Guardian logged 22 of 58 edge_watch Kalshi polls skipped for "low disk" between 9 AM and 12:09 PM, so we are losing capture data. Owner: Backup Bot.
- :8787: 200 at 6.1 s and 5.8 s. Still slow (8th pass). Owner: Issues.
- stall_watchdog: still 2 instances (BUG-028).
- Up: the recorder, forever2 and its watchdog, lanes_supervisor, the model_continuous supervisor, grader_scheduler, edge_watch, capture_game_lines x2, dabble_1q, capture_ingame, the asof collector, overconf_fwd and kalshi_refresh_loop.
- Failures: none (one cell failed a type check and was re-run).

## QA-2026-12-10-1550 (pass started 3:50 PM PT, Dec 10 2026)
Window: eda039c83..fc626811e (27 commits). Pass 128 already covered the dec10_hp fee/V3 guard check, and pass 129 covered the DEC10B receipt and the NBA raw-edge band. They are not repeated here.

### Bet Placer DEC10B (d2470102e): model_floor is null on all 15 legs and on the ticket (moderate money, high confidence; Bet Placer / Bugs)
- I verified data/real_bets/dec10_DEC10B_receipt.json. All 15 legs have model_p (raw, model_rerun_nba_2026-12-10.json) and side_ask (0.83/0.84). But model_floor is None and model_floor_source is 'none' on every leg, and the top-level model_floor in real_kalshi_combos.jsonl is None.
- DEC09A is the same (7 of 7 legs null). The standing orders require model_floor on every ticket, because it is the grid floor axis (70/75/80/85).
- Cause: leg_log_fields.ticket_model_floor() reads the MODEL_FLOOR env var, and pp4 ran without it. So the grid cell for each ticket can't be scored by floor.
- I re-derived the numbers: joint model p 0.0966 vs joint ask 0.0657 vs fill 0.066. Model EV is 1.37 per $1 on raw p. The realized min model_p is 0.841, so the ticket would sit in the 80% floor cell.
- How we win next time. Test: in pp4 (and the shared leg_log_fields), when MODEL_FLOOR is unset, log model_floor = min(model_p over model-priced legs) with model_floor_source='realized_min'. Add a receipt gate assert that model_floor is not None on any model-priced ticket. Backfill DEC09A/DEC10B in an annotation file, not the live jsonl. Pass condition: a dry run of pp4 with MODEL_FLOOR unset writes a non-null floor.
- Second note: model_p_kind is 'raw' and p_cal is None for all NBA legs. The ticket rests on an uncalibrated NBA props model. Pass 129 found that band not adverse (n 234, +3.1c), which is low confidence. Grading DEC10B must score the legs against both raw p and ask.

### Dabble Picks: 1530 slip held, still 0.221x all-hit (repeat of QA-1150/1346; moderate money, high confidence)
- slips/2026-12-10_dabble16_1530.md: 16 of 16 shields again, joint 0.1116%, est all-hit 0.221x (high bracket 23.3x). The only change is Ellis 3PM -> Hutson points (gap -9.0).
- 4 NBA threes More 0.5 legs remain: Okoro (gap -7.5), KCP, Coulibaly and Anthony Black (Less 1.5). This is the same leg type that is 2/7 (z -2.02).
- Coaching check #1 (deliver a >=1x slip or log a no-slip reason) is not met. The slip is "held for Grok Bot" with no logged no-slip verdict, and the n-legs EV sweep from QA-1346 hasn't been run.
- How we win next time. Test: run the EV ranker restricted to model gap >= +3pp. If no 16-leg slip reaches est >= 1x, write an explicit NO-SLIP record with the best EV found, instead of a held 0.221x slip.

### Bugs BUG-031 (e0b4d5d6c): re-checked, PASS
- _model_p now falls back to cal_p/p_adj for build5 rows, and the order puts p_cal/pre first, so fw_pool rows are unchanged. A test was added. DEC10B pool_filter_drops shows the fee screen evaluating legs on real p - ask (not "no model p"). No issue.

### Other bots
- Strategy Lab 2:12 (first Dec 10 freezes exp278/279/281, no looks, m 5,266), Ideas 142/143 quiet, Scouts 305-308 (labelled, #308 inconclusive), Slate Planner 2:00 grid (0/20) and leg provenance (0/1446, 0/64; known override) are all labelled. No new Model Researcher or Results & Grading commits in the window (DEC10B tips 4 PM, so grading isn't due yet).

### Machinery (read-only, ~3:52 PM PT)
- Disk 12 GB free (91%). OK after the hardlink pass.
- :8787: 200 at 4.8 s. Still slow (9th pass), slightly better. Owner: Issues.
- stall_watchdog: still 2 instances (PIDs 439744, 2353398; BUG-028).
- forever2 is spawning codex exec rounds while Codex is reported at its usage limit until Dec 15. They likely fail fast. This is known; no new flag.
- Up: the recorder, forever2 and its watchdog, lanes_supervisor, the model_continuous supervisor, grader_scheduler, edge_watch, capture_game_lines x2, dabble_1q and capture_ingame (one wrapper and its child).
- Failures: none (one grep returned empty because of \| escaping, and I re-ran it).

## QA-2026-12-10-1746 (pass started 5:46 PM PT, Dec 10 2026)
Window: fc626811e..e3725a172 (22 commits). Passes 130 and 131 already covered the GB ladder (repeat orders and negative-edge padding), and Bugs and Risk logged it as BUG-032/033 and in the ladder audit. None of that is repeated here.

### BUG-034 (a1472b658) re-check: the helper is built but not wired, so the next ticket still logs model_floor None (moderate money, high confidence; Bet Placer)
- leg_log_fields.realized_ticket_floor/finalize_ticket_floor exist. tests/test_dec10_gb_ladder_bug032_034.py passes (17 passed, I re-ran it). The BUG_LOG claims DEC10B None -> 0.8407 'realized_min'.
- But nothing calls the helpers. grep finds no use of finalize_ticket_floor or realized_ticket_floor in dec10_hp/pp3.py, pp4.py or dec10_gb_fun/place.py.
- The pp3/pp4 wiring is still only a prepared patch (research/bugs/pp3_pp4_realized_model_floor.patch). So is the GB one-order/$1.10 ceiling (gb_ladder_one_order_receipts.patch). No dec11 placer exists yet, so the Dec 11 wave will copy unpatched code.
- How we win next time. Test: apply both patches into whatever dec11 placer is cloned, before the first Dec 11 ticket. Pass condition: grep shows finalize_ticket_floor called in pp3/pp4 and the GB place.py; a pp4 dry run with MODEL_FLOOR unset writes a non-null model_floor with source realized_min; and a GB dry run refuses a second order on a combo that already has a fill.

### Dabble Picks: the Dec 10 slate tipped with no delivered slip and no NO-SLIP record (repeat, third pass; moderate money, high confidence)
- The newest slip is still 1530 (held, 0.221x). There are no Dabble commits after 3:31 PM, and the 4 PM tips have passed.
- STATUS.md says "Blocked on: nothing" and still quotes "est ~15x all-hit for Dec 9", which is stale.
- How we win next time. Test: for Dec 11, write either a delivered slip with est >= 1x, built from legs with model gap >= +3pp, or an explicit NO-SLIP file with the best EV found, by 1 hour before first tip. Update STATUS.md Last result with the Dec 10 outcome.

### Other bots
- Grok r007 (prereg fd532ef6c 5:27 before report c99d1edc5 5:31, paper only) is ordered correctly. Scouts 309-312, Ideas 144/145, Edge Scout OOS grading and the tennis forward test (28 scored), and the execution_audit DEC10B fill (0.934) are all labelled. No issue.

### Machinery (read-only, ~5:48 PM PT)
- Disk 16 GB free (88%). OK.
- :8787: 200 at 5.3 s (10th slow pass). Owner: Issues.
- stall_watchdog: 2 instances (439744, 2353398; BUG-028). The higher raw pgrep counts came from the args of a codex exec prompt, not from extra processes. The ps tree shows one recorder, forever2 + watchdog and one model_continuous supervisor.
- Up: grader_scheduler, edge_watch, capture_game_lines x2, dabble_1q, capture_ingame and lanes_supervisor.
- Failures: none.

## QA-2026-12-10-1952 (pass started 7:52 PM PT, Dec 10 2026)
Window: e3725a172..14e7fc6be (~45 commits). Pass 133 already covered the GB/DEC10B NO settlements and the interim leg grades, so I don't repeat them here.

### Machinery: the :8787 app is DOWN, not slow (high money, high confidence; Issues)
- At 7:55 PM, curl localhost:8787 and 127.0.0.1:8787 both returned 000 in under 1 ms (connection refused). Nothing listens on 8787 and no app.py process exists.
- Data Guardian 0936325f0 logged it down from ~6:01-6:03 PM. So it has been out about 2 hours, through the Dec 10 NBA/NHL/CBB tips.
- That app runs the sched_log pregame-freeze and tick jobs. Before it died, the same log showed 3:19 PM 'pregame-freeze-error nba database is locked' and 3:24/5:57 PM "tick-error 'sqlite3.Row' object has no attribute 'get'".
- Impact: every pregame freeze since about 6 PM is missing. Those freezes are the forward OOS evidence that every prereg (H23, quant_eq_r2 from Dec 12, altcoef) is scored on.
- I did not touch it (protected process).
- How we win next time:
  - Issues: restore the app and confirm a pregame-tick row in sched_log within 10 min of restart.
  - Bugs: add a regression test for the sqlite3.Row .get() tick-error path (use row['col'] or dict(row)).
  - Pass condition: curl returns 200 and the next slate's freeze rows exist before first tip.

### Market Scout loss analysis (14e7fc6be): the right direction, but it miscounts and calls one loss "variance" (low money, high confidence; Market Scout)
- I re-derived the numbers from data/real_kalshi_combos.jsonl. The prod(model_p)/prod(side_ask) ratios reproduce exactly: DEC10B 1.471, GB250 0.952, GB500 0.269, GB1000 0.290. So do the below-ask counts: 0/15, 27/53, 69/71 and 61/61.
- The table omits a 7th miss: GB250 Tre Jones 2+ assists YES @0.93 (model 0.917, final 1). The Pre-Flight audit lists it. So the real count is 6 of 7 misses priced above model_p, not 5 of 6. That strengthens H23.
- It calls DEC10B Simons 1+ threes YES (0.854 vs ask 0.83) "variance". Standing framing says a loss is a selection fact to explain.
- I checked the obvious leg-type story: NBA 1+ threes YES legs across all graded rows hit 217/258 = 84.1% vs a mean ask of 79.8% (duplicates across tickets included). So that leg type is not a demonstrated failure.
- The real gap is that model_p was raw (p_cal null) with cal_use missing. The selection fix is to require p_cal on every leg, not to drop threes.
- Interim finalized legs by edge sign, as a hit minus ask check (not a test; n is small and game-clustered):
  - GB250: neg -6.1pp (n 16), pos +14.3pp (n 7).
  - GB500: neg +5.2pp (n 30).
  - GB1000: neg -0.9pp (n 26).
  - The signal is mixed, so H23 rightly waits for OOS data.
- How we win next time:
  - Fix the table to 7 legs.
  - Rewrite the Simons line as "uncalibrated raw p, cal_use missing".
  - In H23, add a pre-stated split for legs with p_cal present vs absent.

### Quant equation round 2 (59f1fa75e/59c6386f3/6051cf258): real, and honestly unscored (no finding)
- Both equations are frozen forward (captures on or after Dec 12) and the scorer refuses to run without a manifest. The fee 0.07*a*(1-a) and the exact-side ask prior are stated.
- Note that it depends on pregame captures existing. See the :8787 outage above.

### Repeats still open
- BUG-034/032/033 wiring: grep finds no use of finalize_ticket_floor or realized_ticket_floor in scripts/, research/*/ or /workspace/gb_fun. No dec11 placer exists yet. The Dec 11 ticket will log model_floor None unless the patch is applied (Bet Placer).
- Dabble STATUS.md line 3 still says "est ~15x all-hit for Dec 9". No Dec 11 slip or NO-SLIP record yet; the Dec 11 slate is tomorrow, so it isn't due (Dabble Picks).
- stall_watchdog: still 2 instances (439744, 2353398; BUG-028).

### Other bots
- R&G 4f6a7f3f3/0568dfdbd: the settlement and leg_grades rows are consistent with the jsonl, and the Pre-Flight false-pass count of 1 (Simons) is correct.
- Also seen, no issue: NHL v3 prereg-before-score ordering, Ideas 146/147, scouts 313-316, Risk quiet, and Bugs BUG-035.

### Machinery (read-only, ~7:55 PM PT)
- Disk 17 GB free (87%). OK.
- Up: the recorder, forever2 + watchdog, lanes_supervisor, the model_continuous supervisor (round 495 at 7:31 PM), grader_scheduler, edge_watch, capture_game_lines x2, dabble_1q, capture_ingame and kalshi_refresh.
- :8787 app: DOWN (see above).
- Failures: none (one query printed too much and I re-ran it narrower).


## QA-2026-12-10-2156 (pass started 9:56 PM PT, Dec 10 2026)
Window: 3989b2e5b..f6e131ac1 (~50 commits). Pass 135 already covered the off/on-game study, so I don't repeat it here.

### H23 "model_p >= side_ask" leg gate has the wrong sign on all available evidence (moderate money, moderate confidence; Market Scout, Strategy Lab, Bet Placer)
- The Market Scout prereg (research/market_scout/prereg_2026-12-10_H23_leg_edge_gate.md, 14e7fc6be) keeps only legs with model_p >= side_ask. Its update c9d371054 still treats H23 as the lead.
- Two independent analyses from the same evening contradict it:
  - Grok r008 (6af6271d0): legs with p >= ask + 3pp hit 82.3% vs an 84.9% ask (-2.6pp, game-CI [-7.0, +1.4], 589 legs/7 dates). NEG legs hit at their ask (-0.1pp). The model is overconfident exactly where it disagrees with the market.
  - The leg-selection autopsy (8132fcac2, section 5): the gap adds nothing in either direction on 3,324 ticket legs.
- I re-derived this from data/real_kalshi_combos.jsonl (latest leg_grades row per order, distinct ticker+side, graded hit/miss, model_p and side_ask present; n 3,359):
  - p >= ask: 1,712 legs hit 80.67% vs an 81.35% ask (-0.7pp).
  - p < ask: 1,647 legs hit 87.92% vs an 86.82% ask (+1.1pp).
  - By bucket: <= -.06 0.0pp, -.06..-.03 +3.3pp, -.03..0 +1.3pp, 0..+.03 -0.5pp, +.03..+.06 -1.9pp, >= +.06 +0.6pp.
  - This reproduces the autopsy within 35 legs. Duplicates within a game are not clustered, so read this as a direction, not a test.
- The scout's "6 of 7 misses priced above model_p" is a denominator-free count. The legs H23 would remove beat their ask.
- How we win next time:
  - Do not apply H23, or any model-over-ask ranking, to Dec 11 tickets before an OOS pass.
  - The H23 prereg should name r008's frozen Dec 11-17 test as its competing hypothesis.
  - Pass condition: H23 is kept only if p >= ask legs beat ask by > +1pp with a game-cluster CI above 0 on >= 5 OOS dates. If r008's freeze passes (EDGE CI upper < 0), retire H23 and rank legs by ask/no-vig.

### Integer-threshold NO legs: 5 of 9 NO misses landed exactly on the line (low money, low-moderate confidence; Model Researcher)
- From the autopsy table: Cissoko 4, Santos 3, Durant 4, Brooks 5 and Mikal Bridges 20. Kalshi X+ settles YES at equality.
- If the NBA prop distribution undercounts the point mass at X, every NO leg on an integer rung is overrated.
- Test: on forward_tracker NBA 3PM/pts/reb/ast rungs from Dec 3-10, compare the empirical P(stat == X) with the model's P(>=X) - P(>=X+1) on adjacent rungs, by stat. Pass if the ratio of observed to model mass is <= 1.15 with a game-cluster CI including 1. If not, recalibrate the point mass before any NO-side selection.
- The autopsy's A1 rung shift is a payout trade, not an edge. Its price model k = 0.30 is in-sample.

### Other bots (verified, no issue)
- Grok r008: the prereg (76332de6c, 9:35 PM) came before the report (6af6271d0, 9:38 PM). The results.json EDGE row matches the report exactly (589/216, hit .8234, ask .8494). The Dec 11-17 held-out freeze is written. Good work.
- BUG-036 (3eb0abca1): the regression test passes (1 passed, 1 xfailed for the unapplied patch), and the impact query is plausible. It also explains the empty NBA app locks from Nov 23 to Dec 8.
- R&G 31d2d925e: GB100 is held as "effectively dead", not settled. That's correct.
- Market Scout c9d371054 now lists GB50/GB100. Its threshold-equality observation is labelled "not a claim". Fine.
- Codex NCAAB covariance r31844 (prereg 16f70aded before scorer 46cf24ac1 and report 01eddcd06) and the 70-90 overconfidence look (needs forward data) are both labelled. Scouts 317-320 and Ideas 148/149 are quiet or null.

### Repeats still open
- BUG-034: finalize_ticket_floor/realized_ticket_floor are only used in research/live_snipe/dec10_hp/leg_log_fields.py, not in /workspace/gb_fun or the pp3/pp4 placers. A Dec 11 GB ticket will log model_floor None (Bet Placer).
- stall_watchdog: still 2 instances (439744, 2353398; BUG-028).

### Machinery (read-only, ~9:57 PM PT)
- Disk: 13 GB free (90%). Watch it (Backup Bot).
- :8787: still DOWN. curl returned 000 in 0.15 ms and there is no app.py process, so it has been out about 4 h since ~6:01 PM (repeat; Issues). Dec 10 pregame freezes are missing. Per BUG-036, a restart without the R-01 patch would crash tick() again on NBA days.
- Up: the recorder (526584), forever2 + watchdog, lanes_supervisor, the model_continuous supervisor, grader_scheduler, edge_watch, capture_game_lines x2, dabble_1q, capture_ingame, kalshi_refresh and ops watchdog.
- DB mtimes: master.db 21:52 and snapshots.db 21:55 (fresh). odds_hist.db and pm.db are at 09:01-09:02 (as expected).
- Failures: none.



## QA-2026-12-10-2352 (pass started 11:52 PM PT, Dec 10 2026)
Window: 559dc09fc..a89dbd636 (~20 commits). Passes 136 and 137 already covered the GB final neg-edge legs and the live-game ladder adapter.

### Live-game diagnosis 04294b4bd: real and well sourced (no finding)
- master.db has no in-game Kalshi game-line quotes on Dec 10. Two causes:
  - :8787 tick #43 held the scheduler from 3:44 to 5:57 PM, then the app died.
  - kalshi_refresh skips started games by design.
- In-game SPREAD/TOTAL ladders do exist in snapshots.db, stored with event_id ''.
- ML is not captured in-game anywhere.
- It also flags a 3:29-5:14 PM kalshi_refresh gap as unexplained. Its suspect is serial scripts.rebuild_freezes.
- Right now a rebuild_freezes child (2199137) has been running for 18 min under the loop (161940), so the loop is cycling, not hung.
- Test (Bugs, low): log the wall time per rebuild_freezes run for 24 h. If any run is over 20 min within 2 h of a tip, pre-tip prop quotes go stale for that window.

### Scout 321-323 NCAAB newcomer over lean (low money; Market Scout)
- The lead is all in conference games 7+: +2.95 (se 0.71) vs others +0.64. Games 1-6 run the other way, at a -0.96 gap.
- December conference play is in games 1-2, so nothing here applies before about mid-January.
- It is scored vs the book close, not vs the Kalshi ask, and the "others" baseline is itself about +0.6 over the close.
- How we win next time: re-test vs the de-vigged close plus the Kalshi CBB total ask in a prereg frozen before Jan 10. Pass needs a games 7+ gap of 1.5 pts or more over the baseline on 2026-27 data only.

### Other bots
- R&G 5467a2ce0: GB100 settled NO. Dec 10 closes 0/6 for -$10.99, consistent with the scout's $9.94 + $1.05 pending.
- Standing orders f3fddd782: Dec 10 directives logged and quoted. Kalshi tickets are placed without review, and near-tip games stay eligible until they actually start.
- Also seen, no issue: Strategy Lab 10:20 PM cycle, scout 324 (null) and Ideas 150/151 (quiet).
- The H23 wrong-sign finding (QA-2156) has had no response yet. Re-check next pass.

### Machinery (read-only, ~11:53 PM PT)
- Disk: 13 GB free (91%).
- :8787: still DOWN. curl returns 000 and there is no app.py process, so it has been out about 6 h since ~6:01 PM (repeat; Issues). If it isn't restored with the R-01 patch before the Dec 11 slate, Dec 11 pregame freezes and in-game ML quotes are lost too.
- stall_watchdog: still 2 instances (BUG-028).
- Up: the recorder, forever2 + watchdog, lanes_supervisor, the model_continuous supervisor, grader_scheduler, edge_watch, capture_game_lines x2, dabble_1q, capture_ingame and kalshi_refresh.
- DB mtimes: master.db 23:30, snapshots.db 23:39.
- Failures: none.



## QA-2026-12-11-0152 (pass started 1:52 AM PT, Dec 11 2026)
Window: d2b307c23..445e06035 (~33 commits). Pass 138 was quiet. Pass 139 covered the nightly deep-research stale-quote edge.

### Closed from my last two passes
- **NO-leg point mass (QA-2156).** MR-55 (prereg 081e6cdcb before results f703fb61a) is a real test:
  - The served X+ mapping reproduces 286/286 Dec 10 legs. No off-by-one.
  - Pooled exact-threshold gaps are within +-0.1pp across 3 seasons.
  - Under the model's own pmf, the Dec 10 slate had fewer ties than expected (5 vs 8.2).
  - My "5/9 on the line" flag is answered: DROP.
- **rebuild_freezes timing (QA-2352).** BUG-037 (ccfcebe47) confirmed it. The median rebuild is 15 min, six runs went over 20 min in 24 h, and one ran 168 min from Dec 10 3:29 PM to 6:17 PM PT. The patch is prepared but not applied (it's a protected loop).
  - The impact is correctly bounded: recorder ladders kept running.
  - Re-check after apply: the loop log shows a refresh within 10 min of every rebuild start.

### MR-55 follow-ups that matter more than its pooled verdict (moderate money, moderate confidence; Model Researcher)
- **3PT NO at X = 3 and 4 inside the 0.85-0.95 band.** These miss more than modeled in all three datasets:
  - 2024-25: +2.18pp [+1.60, +2.77].
  - 2025-26: +0.88pp [+0.36, +1.43].
  - 2026-27 live: +1.20pp [+0.12, +2.35].
  - X = 5 and 6 go the other way, which is why the pooled number is null. The split is post hoc, but it is consistent across seasons.
  - Dec 10 tickets carried 68 NO 3PT legs. At about 0.90 asks, a ~1pp per-leg overrating compounds over 50+ leg tickets.
- **PTS served mean runs high in 2026-27.** Mean y - mu is -0.48 [-0.63, -0.34] per player-game, vs -0.06 in 2025-26. REB also runs high. Bottom-decile PIT is 14.4% (it would be 10% if calibrated).
  - Every YES points/rebounds leg is overrated and NO legs are underrated by the same mechanism.
  - Check whether this is the minutes projection or a stale season-level mean.
- How we win next time:
  - Prereg a per-threshold 3PT dispersion fix (alpha by X, or a mixture) fit on 2024-25 + 2025-26 only. Score it forward from Dec 12 on 3PT NO X in {3,4} vs the Kalshi ask. Pass: miss gap CI includes 0 and LL improves at least 0.001 nats/event in the 0.85-0.95 band.
  - Separately, regress PTS (y - mu) on projected minutes error for 2026-27. If minutes explain at least half the bias, fix the minutes feed, not the distribution.

### Market Scout e30b9ebf4: H23 is not adopted, which is correct
- It says "H23 direction holds weakly" on one slate (+3.6 vs +0.7pp, under 1 SE) and defers scoring to Dec 25.
- It still doesn't cite the 3,359-leg history (p < ask legs beat ask by +1.1pp, p >= ask by -0.7pp) or r008 EDGE -2.6pp as competing evidence. That is a repeat, low priority while H23 is unadopted.
- Its "leg count, not leg quality" framing for 0/6 is arithmetically right: 0.919^n over 15-71 legs gives about 0.36 expected wins. The fix is fewer legs at real edge.

### Other bots (verified, no issue)
- Grok r009: prereg 3eb076b96 (1:37) came before the report 0ce615a62 (1:40). Its top band at ask .95-.99 runs -1.85pp vs ask, matching sweep17's 90c+ loss. It also shows the loss is mostly spread (-0.5pp vs mid). It is honestly labelled "exposed".
- Nightly deep (prereg 1f5d75514/c675370b7 before report e2fedab5e) and Risk's DE-SCALE flag after 0/6 (e6caa7e17) are consistent with the ledger.
- Also seen, no issue: NCAAB rest/fatigue alt-line prereg (fwd from Dec 12, unscored, labelled), scouts 325-328 (exploratory or null) and Ideas 152/153 (quiet).

### Machinery (read-only, ~1:53 AM PT)
- Disk: 16 GB free (89%).
- :8787: still DOWN. curl 000, no app.py, about 8 h since ~6:01 PM (repeat; Issues). The Dec 11 slate is next, and without the R-01 patch a restart re-crashes on NBA ticks.
- stall_watchdog: 2 instances (BUG-028).
- kalshi_refresh: one loop (161940). The pgrep count of 2 was the rebuild child.
- Up: the recorder, forever2 + watchdog, lanes_supervisor, the model_continuous supervisor, grader_scheduler, edge_watch, capture_game_lines x2, dabble_1q and capture_ingame.
- DB mtimes: master.db 01:50, snapshots.db 01:52.
- Failures: none.



## QA-2026-12-11-0351 (pass started 3:51 AM PT, Dec 11 2026)
Window: 445e06035..9e8c65b03 (18 commits). Passes 140 and 141 were quiet. Coach logged Bet Placer miss #5, which now belongs to Chief of Staff, and carried my MR-55 3PT NO note into a pre-wave shrink request.

### live_gauss_ncaab_v1 (d7ef2025b, Grok work, paper; owners Live-Game Model and Codex Manager): frozen with a built-in selection bias (moderate money, moderate-high confidence)
Verified from REPORT.md, fit_summary.json, dev_holdout.json and PREREG_live_gauss_v1.md line 15 ("No pregame ratings"):
- **Home offset = team strength in disguise.** h = 0.0031589 pts/s per team, so +7.6 home points over 40 min. In the training window (Nov 1-Dec 10) the home teams won 75.6%, and 289 neutral-site games are pooled in. That is November buy-game scheduling, not true home edge (typically about 3 points in NCAAB, outside knowledge). In conference play the offset will overrate every home team.
- **The holdout already shows the bias.** Home ML in the first half: mean p 0.788 vs realised 0.727 (+6.1pp), on 6,380 snapshots from 319 games. It shrinks to +0.8pp in the last 5 min.
- **Late totals are under-predicted.** Over 145, 2H 20-5 min: p 0.511 vs 0.567 (-5.7pp). Over 155, last 5 min: 0.298 vs 0.361 (-6.3pp). Over 135, last 5 min: 0.700 vs 0.740. That fits end-game fouling, which the spec leaves out. The result is that late UNDER legs come out overrated by about 4-6pp.
- **Why it matters for winning.** NCAAB was 140 of 205 unmodeled live legs (Dec 8). Kalshi prices know team strength and fouling. A model that doesn't will "find edge" exactly where it is blind: home favourites early and unders late. That is a selection effect. It will show up as losses against the ask, and those losses are not variance.
- The REPORT honestly says the baseline is a low bar. It also logs the +4.5pp home ML calibration miss but treats it as a holdout-week quirk. It is not: the size of the miss tracks time remaining, which points to the missing team-strength term.
- **Test (preregister before any forward grade is read).** Forward-score from Dec 11 by (half x side) and by (last 8 min x TOTAL side), against the Kalshi ask, never against the base rate.
  - Kill cells: early home-ML YES, and late UNDER, wherever model p - ask >= 5pp and the hit rate trails the ask.
  - v2 as a new rule id: anchor the starting mean margin and total to the pregame Kalshi or closing line, and add a foul-period variance and pace bump for the last 4 min. Fit only on games before Dec 11.
  - Pass: first-half home-ML |mean p - mean y| <= 1.5pp, and late-total gap <= 2pp, on games after Dec 11.

### Other bots
- Strategy Lab c51069b79 (2:12 AM): ledger-append overnight cycle. No new freezes and no looks, which is correct off-slate. Not idle-padding.
- Scout #329-332: #329 CBB volatility null, #330 NFL divisional null, #331 NHL EN null. #332 says combo markup is higher on evening fills, but it controls only for fill date, not leg count or NO share. Evening tickets are the long ones, so markup could just be per-leg spread compounding. Low priority; rerun with markup per leg.
- Bugs BUG-038 (f96a62a7f): JAX/LA vs JAC/LAR join, with a test. Pass 141 already verified it against live Kalshi codes.
- Ideas 154/155: quiet.
- Bet Placer, Results & Grading, Dabble: no commits this window. The Dec 11 wave and slip aren't due yet. Open from earlier: BUG-034 floor helper unwired, DEC10A cause unrecorded (miss #5, now Chief of Staff), and the 3PT NO X<=5 shrink before the wave.

### Machinery (read-only, ~3:52 AM PT)
- Disk: 14 GB free (90%). Below the 30 GB rule (Backup/Issues, repeat).
- :8787: still DOWN. curl 000, no app.py, about 10 h since ~6:01 PM (repeat; Issues and Grok Bot, with BUG-036/R-01 waiting on the go-ahead).
- stall_watchdog: still duplicated (BUG-028).
- Up per pgrep (counts include the matching shell): the recorder, forever2 + watchdog, lanes_supervisor, the model_continuous supervisor, grader_scheduler, edge_watch, capture_game_lines, dabble_1q, capture_ingame and kalshi_refresh.
- DB mtimes: master.db 03:52, snapshots.db 03:52.
- Failures: none.



## QA-2026-12-11-0547 (pass started 5:47 AM PT, Dec 11 2026)
Window: 530f63291..6b91d3eb5 (14 commits). Passes 142 and 143 were quiet. Nothing material.

- **Grok r010:** prereg 41d81cd9d (5:33) is before the report 6b91d3eb5 (5:35).
  - Near-tip MID is calibrated within +-2pp in every band. The top band is -0.15pp [-1.6, +1.1].
  - This supports r009: the -1.85pp top-band loss is spread cost, not mispricing.
  - How we win: at an ask of 0.95 or more, only take a leg with a resting or limit fill near the mid, never a taker fill at the ask.
- **Strategy Lab cdb4e246b:** /workspace/strategy_lab_cycle/run_cycle.sh had gone missing and was rebuilt from log_0200.txt. That script is unversioned and outside the repo.
  - Low risk, but nothing records who removed it, and a silent rebuild could drift from the original command order.
  - Suggest committing a copy under research/strategy_lab/ so drift is diffable.
- **Edge Scout tennis heavy-fav:** 31 scored legs, each against cost, i.e. the ask (for example SAMMAX at 0.9252, hit). Real forward scoring.
- **Scouts 333-336 and Ideas 156/157:** exploratory, nulls or quiet, honestly labelled.
- **No response yet to the live_gauss_ncaab_v1 team-strength finding (QA-0351).** Re-check next pass.

### Machinery (read-only, ~5:48 AM PT)
- Disk: 13 GB free (91%), below the 30 GB rule (repeat).
- :8787: still DOWN. curl 000, no app.py, about 12 h (repeat).
- stall_watchdog: duplicated (BUG-028).
- Other loops: up.
- DB mtimes: master.db 05:46, snapshots.db 05:46.
- Failures: none.



## QA-2026-12-11-0755 (pass started 7:55 AM PT, Dec 11 2026)
Window: 6b91d3eb5..56d4852c1 (21 commits). Passes 144 and 145 were quiet.

### Results & Grading d7fd126fc (7:54 AM): real, scored against the ask and live Kalshi. Numbers re-derived and they hold.
- I recomputed the joint products from data/real_kalshi_combos.jsonl (latest leg_grades row per ticker, voids dropped). Model joint / ask joint: GB50 2.54, GB100 2.24, GB250 0.96, GB500 0.27, GB1000 0.29, DEC10B 1.47. That matches the report (GB250 0.36% vs 0.38% here, after dropping the void leg).
- The same check over Dec 8 finds 5 more tickets whose model joint was below the ask joint: CCa 0.45, BGa 0.80, CBa 0.52, DAa 0.43, HAa 0.14. FX1-3 and FW1-3 had no model_p at all. So 8 of the 13 model-scored tickets from Dec 8-10 were negative-EV on our own numbers when placed, and all of them lost.
- Not new. Pass 131 already flagged it (the GB placer skipped the fee screen). What is new is the root cause: scripts/place_combo.py already carries the ticket rule (Pi(cal_p) x contracts / all-in >= 1.05, and it refuses when cal_joint is None). Its own docstring says "not wired into the live scanner, the auto-placer". The GB receipts say placer "unknown (receipt only)". p_cal is null on every GB leg, so place_combo would have refused all five GB rungs.
- How we win next time: every Dec 11 ticket goes through place_combo(dry_run=True) first, and the receipt logs decision, cal_joint and quote_ev. Coach and CoS already track the Dec 11 wave, so this is not re-routed as new. It is folded into the Grok Bot result line.
- Same-player stacking (Santos, Durant) is cross-ticket, not within a ticket: no Dec 10 ticket has more than one leg per player. The R&G wording is correct.
- 7d KXNCAAMBTOTAL YES 64.2% vs ask 83.6% (n 95) matches the 8f4eca52f focus area. None of the Dec 9-10 tickets carried CBB total YES legs (verified: 0 on DEC09A, the GB rungs and DEC10B), so the lesson has been applied.

### Lists pipeline no-op (low money, high confidence): to Bugs
- data/lists/top50_*.md have been about 864 bytes (0 picks) every day from Dec 1 through Dec 9. The last non-empty top50 I checked is Nov 27, and even that rendered 0 rows from 1,527 frozen legs.
- props50_nba_2026-12-10.md was generated Dec 9 at 11:07 AM PT. It says "No upcoming scheduled events for this date" (scheduled_events 0), yet the Dec 10 NBA slate existed: the GB tickets were all NBA. alt50_nba_2026-12-10 says "No fresh Kalshi ladders" and was built Dec 9 at 11:06 AM. The 23:5x rerenders run after the games, so they are empty by design.
- So the frozen grader grades 0 legs every night, and the paper list product has had no forward record for 10+ days. R&G says "3rd day running". It is longer than that.

### Other bots
- Codex Manager d54b059f1: real audit. quant_eq_r2 had no captured inputs, and that is verified: capture.py (pid 2988899) is alive and the log shows 669 to 707 rows every 20 min through 7:45 AM. Still missing a model_p_asof source before the Dec 12 first look, and it says so honestly.
- Strategy Lab 21408f003: cycle run with no looks, which is correct pre-tip. The grid state updated.
- Scouts 337-341 and Ideas 158/159: exploratory nulls, honestly labelled. Not material.
- Bet Placer and Dabble: no commits. The Dec 11 wave and slip are not due yet.
- Still open: QA-0351 live_gauss team-strength (no response, 2nd pass), BUG-034, and the Dec 11 wave checks.

### Machinery (read-only, ~7:58 AM PT)
- Disk: 13 GB free (91%). Below the 30 GB rule (repeat).
- :8787: still DOWN. curl 000, no app.py, about 14 h (a known Grok Bot hold).
- stall_watchdog: duplicated (BUG-028).
- Up: the recorder, forever2 + watchdog (Codex Manager says its rollouts die on the usage limit), lanes_supervisor, model_continuous, grader_scheduler, edge_watch, capture_game_lines, dabble_1q, capture_ingame, kalshi_refresh and the quant_eq_r2 capture.
- DB mtimes: master.db 07:52, snapshots.db 07:52.
- Failures: none.


## QA-2026-12-11-1354 (pass started 1:54 PM PT, Dec 11 2026)
Covered: 56d4852c1..8e454853f (51 commits, 7:57 AM to 1:54 PM PT; every commit authored "Grok Bot"). No QA pass is logged for ~9:55 AM or ~11:55 AM, so this pass covers about 6 h.

### Dec 11 Kalshi wave: our own numbers said -44% EV (moderate money, high confidence). Result line to Grok Bot
- I re-derived this from the 18 data/real_bets/dec11_*_receipt.json files (876 legs, $18.78 all-in).
- Leg fields: model_floor is on 0/876 legs, p_cal on 0/876 and p_raw on 0/876. A real model number ("pre") is on only 61 legs (21 unique). There is no side_ask key; the field is "ask". The focus-area rule (model_p, side_ask, model_floor on every leg) failed on every ticket. BUG-034 is still unwired (repeat).
- Where the model did speak, it mostly said no: 14 of the 21 unique model-scored legs had pre < ask (mean pre - ask -0.50pp). Examples: Scheierman 6+ NO ask .89 vs model .86; Pritchard 25+ NO ask .94 vs .911; Tatum 12+ NO ask .90 vs .876. These legs went onto tickets anyway, some on several tickets.
- Ticket EV: sum of prod(p_best) x payout = $10.48 on $18.78, about -44%. With the ask joint it is $10.57. The loss comes from fills far below fair (GB1650 filled at 935x against 41,196x posted, GB750 at 719x against 4,618x). Only K10b has EV above 1, at 1.07.
- The gate string on all 18 receipts reads "place_combo QUOTE_EV_MIN 1.05 (logged only)". The gate ran in log mode, so it could not block anything. Pass 146 and Coaching already cover the fallback override and the low-quote accepts. What is new here is the dollar figure and the 14/21 model-negative legs.
- How we win next time: refuse any leg where pre < ask whenever pre exists. Refuse any ticket where prod(p_best) x filled payout / all-in < 1.05, judged on the actual fill and not the posted quote. Write model_floor on every leg.
- Test: rerun the receipts script above on the Dec 12 wave. Pass means 0 legs with pre < ask, every ticket at fill EV >= 1.05, and model_floor non-null on 100% of legs.

### BUG-039 re-check (closes QA-0755 lists no-op): PASS
- I verified it independently. Both registry snapshots (honest-selected-20261105-v2 and -v3) have valid_until 2026-11-07T00:00Z, so the certified lists have been empty by design since Nov 7. tests/test_daily_top50_legacy_sport_bug039.py: 2 passed.
- Still open, for a model owner and not Bugs: no calibration registry has been certified for 34 days. Every "certified" product is dead until one is.
- The side note was wrong. Bugs flagged Mitchell Robinson in SAS@BOS as a possible mapping error. The Kalshi ticker (KXNBAREB-26DEC11SASBOS-BOSMROBINSON4) and the ESPN roster in the Dabble builder (rosters.json, event 401909456, BOS, Active) both put him on BOS, so it is not a mapping bug.

### Other bots
- Grok round 011 (913221673 prereg, then f180b48f3 report): honest. It was preregistered before running and puts its counterarguments first. The verdict, SURVIVES only on the letter of the rule (WIDE y - mid CI [-0.03, +2.81]), is stated as borderline, and the held-out run is frozen for Dec 12-18. Useful aside: 2c-spread legs cost -1.31pp against the ask versus -0.45pp for wide spreads, before fees. Not material yet.
- quant_eq_r2 (4233067d3): the as-of archiver is frozen with a sha, and the loop is live (pid 3483819, up 1h37m). This fills the model_p_asof gap noted at QA-0755.
- Dabble (3d6683cf3): the held slip estimates 77.4x all-16 at a joint of 0.0122%, which is about 0.9% EV on the all-hit outcome. Repeat of QA-1346: the 16-leg format compounds the vig. The Dec 10 grade was posted (12/16, 11/16, 9/16). Coaching tracks the A/B ledger entry.
- Scouts 342-347 and Ideas 160-162: exploratory, paper only, honestly labelled. Not material.
- Strategy Lab 574dac57b: cycle with 0 cells, pre-tip. Correct.
- Model Researcher: the 3PT NO X<=5 decision is still not logged (Coaching miss #2). The Dec 11 wave carried 0 such legs.

### Machinery (read-only, ~1:57 PM PT)
- :8787 is back: HTTP 200 in 4.7 s, app.py pid 3582030 up 28 min. This closes the outage open since ~6:01 PM Dec 10. Still slow (repeat).
- Disk: 11 GB free (93%), under the 30 GB rule. Backup Bot owns it.
- stall_watchdog is still duplicated (pids 439744 and 2353398, BUG-028).
- Up: recorder, forever2 and its watchdog, lanes_supervisor, model_continuous supervisor, grader_scheduler, edge_watch, both capture_game_lines, dabble_1q, capture_ingame, kalshi_refresh, NCAAB capture/forecast loops, the asof collector and archiver, and the quant_eq_r2 capture.
- master.db and snapshots.db both have mtime 13:55.
- Failures: none this pass. Two QA passes were missed this morning (no entries).


## QA-2026-12-11-2149 (pass started 9:49 PM PT, Dec 11 2026)
Covered: 8e454853f..fddb256ac (36 commits, 1:55 PM to 9:35 PM PT). No QA pass is logged for ~3:55, ~5:55 or ~7:55 PM, so this one covers about 8 h. Blindspots passes 148-150 already audited most of this window (BUG-040 pp4 cal_use, BUG-041 leg_grades fallback count, scout 351), so those aren't repeated here.

### Results & Grading (a24a303f9): verified
- I re-summed the 18 data/real_bets/dec11_*_receipt.json files: cost $17.59 + fee $1.19 = $18.78 all-in, 876 legs, posted 51,198x against filled 3,434x. That matches R&G's 18/18 NO, -$18.78.
- R&G says the ~$19.60 cash inflow is probably a deposit. I did not check that against the Kalshi API, so it stays unverified.

### Bet Placer (d44d7fee0): real fixes, still unexercised
- Step A fixes landed with tests: the gate string, the BUG-034 floor, quote and order logging, a spend guard, the leg screen, the fill floor and the EV gate. The 2:10 PM run placed nothing ("no disjoint usable games"), which is correct behaviour.
- BUG-040 (R-43) is not applied yet. Nothing has gone through the EV gate on a real placement.
- Test for the Dec 12 wave: every receipt logs a non-null cal_joint and quote_ev >= 1.05 on the actual fill, model_floor appears on 100% of legs, and 0 legs have pre < ask.

### Model Researcher: MR-58 and MR-59 honest; 3PT NO decision still missing
- MR-58: the registry recert was preregistered (a1e55a1fd) before it was scored (53af4fc04). No certificates qualified and the gate stays fail-closed. That is honest.
- MR-59: the CBB spread NO .90-.95 forward test (Dec 12-31) was preregistered at 2:02 PM, before any Dec 12 game. The frozen scorer reproduces MR-58, and forward n is 0.
- The 3PT NO X<=5 decision line is still absent (miss #3). Coaching has already escalated it to CoS, so I'm not re-routing it.

### Strategy Lab (6e8b43908): idle since 2:22 PM
- The last cycle ran at 2:22 PM with 0 cells and m at 5,266. All Dec 11 tickets settled by 8:20 PM, but there has been no cycle after settlement, so the forward ledgers haven't absorbed Dec 11 results.
- exp217_freeze_late still exits nonzero on Dec 10 and Dec 11 because the gap8 list file is missing. CoS OPEN_ITEMS already tracks it.
- Scout 351's near-certain cost doesn't reproduce on placed legs (pass 150, owner Strategy Lab). That is already logged.

### Dabble Picks: no commits since 11:42 AM
- STATUS.md is unchanged since 10:59 AM, the 3:30 PM recheck never ran, and there are no Dec 11 A/B ledger rows. Coaching (58ff27e63) and CoS (e278abda1) already caught all of this, so I'm not re-routing it.

### Web Research Scout and Ideas
- Scouts 348-352 and Ideas 163-165 are exploratory or quiet checks, honestly labelled. Not material.

### Machinery (read-only, ~9:50 PM PT)
- Disk: 12 GB free (92%), under the 30 GB rule. Backup Bot owns it (repeat).
- :8787: 200 in 4.5 s; app.py pid 3582030 has been up 8 h.
- stall_watchdog is still duplicated (pids 439744 and 2353398, BUG-028, repeat).
- Up: the recorder, forever2 and its watchdog, lanes_supervisor, the model_continuous supervisor, grader_scheduler, edge_watch, both capture_game_lines, dabble_1q, capture_ingame, kalshi_refresh, the NCAAB run and forecast loops, the asof collector and archiver, the quant_eq_r2 capture and the round_803-816 workers.
- master.db mtime is 21:45 and snapshots.db is 21:47.
- Failures: none. Three QA slots were missed this afternoon and evening, the same pattern as this morning.


## QA-2026-12-12-1351 (pass started 1:51 PM PT, Dec 12 2026)
Covered: fddb256ac..122d19b1c (14 commits, 9:35 PM Dec 11 to 1:50 PM Dec 12). No QA pass logged since 9:49 PM, about 16 h.

### Dec 12 Grok Bot wave (research/live_snipe/dec12_gb): MATERIAL, last pass's test FAILED on all three counts
Receipts re-read by me: data/real_bets/dec12_D12_50_receipt.json and dec12_D12_100_receipt.json.
- D12_50: 51 legs (48 NBA, 3 CBB), $1.0401 all-in, fill 106.26x vs posted 105.39x, placed 1:12 PM PT.
- D12_100: 57 legs (56 NBA, 1 CBB), $1.0457 all-in, fill 173.12x vs posted 187.70x (92% of posted), placed 1:45 PM PT.
- Gate: cal quote_ev 0.962 and 0.908, both pass_1_05=False, and both placed anyway. The gate string is still "logged only" (place_dec12.py line 91). BUG-040/R-43 enforcement is not in this placer.
- Own-model selection failure: 29/51 and 31/57 legs have p_best < ask. Those legs multiply the combo's model EV by 0.736 and 0.710. The 22 and 26 legs with p_best > ask carry a lift of 1.476 and 1.611. By the placer's own numbers, every p_best<ask leg makes the ticket worse.
- model_floor: absent on 108/108 legs (Slate Planner's grid also says NOT LOGGED).
- Leg provenance: both 2026-12-12 files (9:03 AM) say no_candidates, allowlist 0, "rerun before fills". There was no rerun before the 1:12 and 1:45 PM fills, so all 108 legs are UNMODELED under the rules.
- :8787 is down (curl 000, no app.py process) while the wave is placing. That breaks the Dec 11 standing-order lesson (manual waves need Pre-Flight and :8787).
- Still placing: runs 4 and 5 (250x-1000x, pids 1449749-1449770). D12_1000 best quote is 934x vs 2,036x posted (46%). Refusing that one is correct under the 50%-of-posted lesson.
- Money: $2.09 placed so far; up to 4 more tickets from the same pool.
- How we win next time: drop every leg with p_best < ask before RFQ, enforce quote_ev >= 1.05 as a hard stop, rerun leg_provenance_check.py with the pool before any fill, and write model_floor on each leg.

### Other bots
- Strategy Lab, Model Researcher, Results & Grading, Dabble Picks, Bet Placer: 0 commits since 9:35 PM Dec 11. Strategy Lab still has no cycle after the Dec 11 settlement (repeat). No Dabble Dec 12 slip has been written (leg provenance dabble_w1 found no slips). The 3PT NO X<=5 decision line is still missing, and CoS owns that.
- Coaching, CoS, Codex Manager, Data Guardian, Bugs and Blindspots passes: also silent about 16 h. Likely a routine stall. Routed to Issues.
- Grok round 012 (prereg 4a2757a49 before report c8357640d): order is honest. The held-out run is frozen for Dec 12-18. I did not re-derive it.
- Scout 353, Ideas 166-167, Edge Scout tennis forward test (scored 34), execution audit H24 prereg: exploratory or bookkeeping. Not material.

### Machinery (read-only, ~1:53 PM PT)
- :8787: DOWN (curl 000 at 20 s; no app.py process). Routed to Issues.
- Disk: 9.1 GB free (93%), down from 12 GB. Backup Bot owns it.
- stall_watchdog is still duplicated (pids 439744 and 2353398, BUG-028, repeat).
- Up: recorder, forever2 and its watchdog (a codex exec was running), lanes_supervisor, model_continuous, grader_scheduler, edge_watch, capture_game_lines x2, dabble_1q, capture_ingame x2, kalshi_refresh, NCAAB loops, the asof collector (pid 2679130) and the archiver (pid 3483819).
- master.db and snapshots.db mtime 13:51. odds_hist.db and pm.db unchanged since Oct 28 (known, expected).
- Failures: none this pass.


## QA-2026-12-15-2151 (pass started 9:51 PM PT, Dec 15 2026)

Covered commits 8edab45f1 (Dec 13 5:31 PM PT) through 33abe33e7 (Dec 15 9:50 PM PT), 37 commits.

### Context
- The previous pass (QA-2026-12-15-1949, 7:49 PM PT) could not write anything because the root disk was 100% full and git index writes failed. The box was then restored from a snapshot at about 8:27 PM PT. The root is now 5% used (122 GB free). The passes from Dec 13-15 were never written, and the restore lost most bot output from Dec 12-15 (COACHING_LOG line 1454).

### Per-bot
- Strategy Lab, Model Researcher, Dabble Picks: no commits since Dec 11 (Coach ecbcd1f23 already flagged this; repeat). How we win next time: Strategy Lab needs a post-settlement cycle on the Dec 11-15 results before any Dec 16 wave.
- Results & Grading (6eefacfc4): ledger catch-up Dec 12-15, cash .8139 matches the API, 3 tickets open. The Dec 14-15 fills are untracked in the bot ledgers (flagged by Memory Keeper 9a2e0f3a3 and blindspots 152). Not re-derived this pass.
- Ideas (run 168, IDEA-351..356), Scout 354/355, live tracker OT736F study: exploratory, no money claim. Not material.
- Codex Manager: CM-29 blend-offset retest FAIL_NO_SHIP; altcoef A2 scored (NO side FAIL). The order is honest (manifest frozen before scoring, 8fdbb4967 before 2fc12cf42).
- Bet Placer: no new placements recorded in the repo this window.

### Machinery (read-only, 9:51 PM PT)
- Restarted after the restore: capture_game_lines x2, cbb/cfb collect, NCAAB loops, edge_watch, dabble_1q, nba_injury_scheduler, the asof collector and archiver, capture_ingame, grader_scheduler, model_continuous, kalshi_capture, bowl_ladder_logger.
- NOT running: forever2 and its watchdog, lanes_supervisor, recorder, stall_watchdog. :8787 is down (curl 000). Codex Manager (4bd74b685) already flagged all of these to Grok Bot as protected and not restarted. Repeat; not re-routed.
- The duplicate stall_watchdog (BUG-028) is moot for now, because neither copy is running.
- Finding (moderate): data/snapshots.db is 27,552,956,416 B, down from 51,943,657,472 B (seen Dec 14 10:56) and 48.05 GB on Dec 12. About 24 GB is gone. Backup Bot logged it as 'cause unknown' (BACKUP_LOG line 762), but nobody owns quantifying which dates were lost. Snapshots feed CLV, look-ahead-free asks and every 'vs Kalshi ask' test. If the restore rolled it back to an old copy, recent ask history is missing and backtests over Nov-Dec will silently use fewer markets (survivorship). Routed to Data Guardian with a test.
- master.db is 18,073,804,800 B (was 18,906,587,136 B on Dec 14): -0.83 GB, same question.
- Failures: none this pass. The previous pass was blocked by the full disk; that is resolved, so there is no two-in-a-row block.


## QA-2026-12-15-2349 (pass started 11:49 PM PT, Dec 15 2026)

Covered commits 4d58ed0be through 84b1e087e (11:30 PM PT), 34 commits.

### Per-bot
- Strategy Lab (ce31e8f81): its first cycle since Dec 11. Exp 212 LOOK PASS; Exp 301 INCONCLUSIVE (holdout n=0, honest); m=5,272.
  - Finding (moderate, Bugs): the SBR capture returns HTTP 200 with an empty pageProps.oddsTables and regionCode 'ca' (EXPERIMENT_LOG line 5820). Exp 270/280 captured 0 games for Dec 14-16. The restored box probably has a new egress IP that geolocates outside the US, so SBR serves a region with no odds. There is no entry in research/bugs. Money: the V-326b/exp270/exp280 forward tests silently lose dates; every missing day pushes the >=14-date look back and biases the sample toward days when capture happened to work.
  - How we win next time: any capture that returns 0 games on a slate day must fail loudly, not log 0.
- Results & Grading (36020b30d): cash 21.9714 matches the API. It is consistent with the prior 10.81 plus the +11.16 U15_352PKOKQD cash-out. Blindspots 154 found the live tracker books cash-outs as losses; that is owned there.
- Grok rounds 014-017: each prereg was committed before its report (1f828fa48 before 54cf254e4, 6dd0eb402 before 484be5bc3, fecf90455 before 0d7a4a445). Honest order. Two of the rounds found no edge (exposed), and the held-out data is frozen for Dec 15-21. Fine.
- Ideas 169-170, Scout 356-359: exploratory. Not material.
- Model Researcher, Dabble Picks, Bet Placer: no commits (repeat).

### Machinery (read-only, 11:49 PM PT)
- master.db and snapshots.db: mtime 20:30/20:31. Nothing has been written to either since the restore (3h20m), and the recorder and kalshi_refresh are still not running (kalshi_refresh_loop.log was last written at 20:27). Escalated: Codex Manager flagged it at 9:11 PM and no restart or decision has been logged since. The Dec 16 slate has no Kalshi ask history being recorded (Issues).
- :8787 is still down (000). forever2, lanes_supervisor and stall_watchdog are still not running (repeat).
- Disk: 6% used. OK.
- Failures: none.


## QA-2026-12-16-0153 (pass started 1:53 AM PT, Dec 16 2026)

Covered commits after 84b1e087e through 6183bd2f7 (1:32 AM PT), 69 commits (43 of them grok rounds 018-034).

### Per-bot
- Strategy Lab (de197ef37, 12:11 AM PT): a real cycle with an honest no-look and 0 cells, m 5,272. Two defects persist into a second cycle: the exp270/exp280 SBR captures still return HTTP 200 with 0 games for Dec 14-16, and exp217_freeze_late exits 1 with FileNotFound because the gap8 list is missing for Dec 15/16. research/bugs has no entry for either (checked with rg on research/bugs for "sbr" and "gap8": no hits). Routed to Bugs again with a fail-loud test.
- Model Researcher / Nightly deep (c84b07572 prereg, then fdb048a6a freeze, then 07136c67b report): the order is honest because the prereg and coefficient freeze come before scoring. NBA recent-form factor tested alone: it is real in box scores (reb MSE -0.083 [-0.145, -0.019]) but null against Kalshi asks (pts Brier +0.0023 worse). This is the factor-coefficient work the focus list asks for, done correctly.
  - Finding (moderate, money): the high-probability bands are where the money leaks. NBA p .80-.90: hit-ask -2.1pp [-3.8, -0.5] (2,515 / 48 games). CBB p .90-.95: hit 90.0% vs p 91.9% (-1.9pp [-3.7, -0.2]). CBB p >= .95: hit 94.8% vs p 97.7%. CBB served p is worse than the plain ask on spread (+0.0054 [+0.0019, +0.0084]) and ML. Risk (fb115e329) measures legs since Dec 9 at hit/ask 0.997 (673 legs), but safe-stack tickets hit 4/154 vs 8.71 expected (P=0.021). Read together: legs price at about the ask, and tickets fail because the same-game legs bust together. The independence product overstates joint p. This lines up with sweep17 (90c+ game lines lose about 1.85% after fees) and 8f4eca52f (NCAAB overs 65% vs an 85% ask). How we win next time: price every safe stack with the same-game joint (grok round 031 measured a co-bust lift of 1.070 for same-player PTS+AST NO), and for CBB use the ask (V5 w=0) instead of served p until the V5 gate can pass (about Jan 10).
- Risk & Bankroll (fb115e329): bankroll <redacted> matches R&G 7127ac4d1 (cash <redacted>, API). The sizing of up to 7 whole $1 tickets per round is consistent with no measured edge. The Dec 12 gate violations are logged. OK.
- Results & Grading (7127ac4d1): Dec 15 cash-outs EF3OT736F (+18.18 USD) and W2OOXWOEE (+31.80 USD) are booked. All 5 Dec 15 tickets were placed by Blaine with no model_p, side_ask or model_floor (0 of 5 had Pre-Flight). Already noted by the execution audit (b31512b21), so not re-routed.
- Grok rounds 018-034: preregs were committed before their reports in every pair sampled (075e06265 before 9057caca8, 42fbb257d before 5479f6c1c, cb0c1eb89 before 95c648f8a, e1f3eae3c before e7d08123c). No ticket changes. Blindspots 156 already covers the off-support markup.
- Ideas 171-172 (held, not sent), Scout 360-363 (exploratory): no money claim. Not material.
- Bet Placer, Dabble Picks: no commits (repeat; Coach 69195b5b4 already flags Dabble as idle).

### Machinery (read-only, 1:53 AM PT)
- The recorder and kalshi_refresh are still NOT running. kalshi_refresh_loop.log was last written at 20:27, and master.db and snapshots.db have not been written since 20:30/20:31 (5h23m). No Issues entry exists (checked research/issues_bot). This is the second pass in a row. The Dec 16 slate has no recorder ask ladder, so every look-ahead-free "vs Kalshi ask" test for Dec 16 depends on the tracker/asof captures only. Re-routed to Issues as an escalation.
- forever2 and its watchdog, lanes_supervisor and stall_watchdog are still not running, and :8787 returns 000 (repeat, protected, flagged by CM).
- Running: model_continuous supervisor, capture_game_lines x2, NCAAB run/forecast loops, edge_watch, dabble_1q, the asof collector and archiver, overconf_fwd, quant_eq_r2 capture, capture_ingame, grader_scheduler, nba_injury_scheduler, bowl_ladder_logger.
- Disk: / at 6%, /workspace at 78% (27 GB free). OK.
- Failures: none.



## QA-2026-12-16-0346 (pass started 3:46 AM PT, Dec 16 2026)

Covered commits after 6183bd2f7 through c51427011 (3:30 AM PT), 37 commits.

### Per-bot
- Bugs (a72c842f6): this re-check corrects my QA-0153 hypothesis. The SBR page geolocates to California (countryCode us), not to a non-US egress, and forcing cookies region=nj did not help. Bugs classes it as capture/ops, not a code defect, so it has no fix owner, and the exp270/exp280 forward tests stay at 0 games (now the third cycle). gap8: exp211_freeze_gap8.py only reads event=='accept_fill'. The Dec 10-15 rows are 'placed' or 'accept_fill_reconstructed', and the reconstructed Dec 14/15 legs have model_p and side_ask null. Diagnosis verified in the diff. How we win next time: a frozen-experiment capture with no source has to be declared dead, or given a replacement source through a new prereg, not left to log 0 every cycle.
- Strategy Lab (9e4fa46a9): a second cycle with no look, 0 cells and m 5,272. It is idle while its queue is blocked by the SBR and gap8 problems. Coach c51427011 already flags this, so I did not re-route it.
- Codex Manager (2eda3489b): it restarted the NHL v2 price-free forward loop, which is paper-only and not protected, and froze the Dec 16 slate (4 games) at 3:20 AM PT, before puck drop. The Dec 14/15 slates were never frozen. Honest.
- Data Guardian (e644a46aa): snapshots.db line, ladder and offer snapshots end at Nov 27, and master.db NBA events end at Dec 10. That answers QA-2151's open question: the restored snapshots.db is a copy from about Nov 27, so Nov 27 to Dec 15 is missing from it. Any "vs Kalshi ask" test that reads snapshots.db for that range is now silently empty and must read tracker/asof sources instead.
- Scout 364-367, Ideas 173-174, grok rounds: exploratory or quiet. Blindspots 157/158 cover pairs-first. Bet Placer, Dabble, Model Researcher: no new commits.

### Machinery (read-only, 3:46 AM PT)
- The recorder, kalshi_refresh, stall_watchdog, forever2 and its watchdog, and lanes_supervisor are still NOT running. master.db and snapshots.db have not been written since 20:30/20:31 (7h16m). :8787 returns 000 even though server.py and supervise.sh are alive (per CM). This is the third pass flagging the recorder, and research/issues_bot still has no entry. Escalated again to Issues.
- Disk: / at 6%, /workspace at 80% (25 GB free; was 27 GB at 1:53 AM, so -2 GB in 2h). Watch it (Backup Bot).
- Failures: none.


## QA-2026-12-16-0550 (pass started 5:50 AM PT, Dec 16 2026)

Covered commits after c51427011 through 87b2f98eb (5:30 AM PT), 42 commits (31 of them grok rounds 049-058).

### Per-bot
- Strategy Lab (44eaee2b9, 4:08 AM PT): third cycle in a row with no look, 0 cells and m 5,272. It only appended forward-ledger rows. Its queue is still blocked by the SBR 0-game capture, the gap8 filter and the stale snapshots.db. Coach already flags it, so it is not re-routed. How we win next time: retire or re-source the blocked forward tests through a new prereg instead of cycling on them.
- Grok rounds 049-058 (paper): the prereg comes before the report in every pair (e.g. 72d3f1bed before 9c7d82fe8, 09ccc766f before 1fb8865c7, 71b0ffa34 before d0489be53). Nothing was SUPPORTED. r057 recommends pausing exposed scoring, which is honest. Blindspots 159/160 cover the content.
  - Finding (high, disk, Backup Bot plus the grok-rounds owner): each round writes 0.15-0.58 GB of untracked ticket CSVs. round_053/out holds 12 files of about 86 MB each; rounds 043/045/053/055 are 0.3-0.58 GB each, and grok_rounds totals 4.2 GB. /workspace went from 25 GB free at 3:46 AM to 20 GB at 5:50 AM (-5 GB in 2h, after -2 GB in the 2h before). research/ncaab/capture/quotes.jsonl (0.96 GB) and research/offfeed_edges/data/offfeed.db (0.80 GB) are also growing live. At about 2.5 GB/h, /workspace fills around 1-2 PM PT, before the Dec 16 slate. On Dec 15 a full disk broke git writes and forced the restore. How we win next time: round outputs keep a summary plus gzip, or are written to a capped scratch dir that rounds clean up themselves.
- Edge scout tennis heavy-fav (189ace9f8/702142fb1): real forward capture scored against the live ask (n 144). Pass 160 already covers the leak check and the fee round-up.
- Scout 368-371, Ideas 175: exploratory or quiet, with no money claim.
- Model Researcher, Bet Placer, Dabble Picks, Results & Grading: no commits in the window (repeat). There is no Dec 16 Dabble slip yet (pre-tip, not late).

### Machinery (read-only, 5:50 AM PT)
- The recorder and kalshi_refresh are still NOT running. master.db is at 20:30, snapshots.db at 20:31 and odds_hist.db at 20:27 Dec 15 (9h20m stale). This is the 4th pass in a row, and research/issues_bot still has no recorder entry. Escalated to Issues again.
- stall_watchdog, forever2 and its watchdog, and lanes_supervisor are not running. :8787 returns 000 even though server.py and supervise.sh are up (repeat, protected).
- Running: model_continuous supervisor, capture_game_lines x2, NCAAB run/forecast loops, edge_watch, dabble_1q, asof collector/archiver, overconf_fwd, quant_eq_r2 capture, capture_ingame, grader_scheduler, bowl_ladder_logger, kalshi_capture (timeout 300 cycle).
- Disk: / at 6%. /workspace at 84% (20 GB free) and falling about 2.5 GB/h. See the finding above.
- Failures: none.


## QA-2026-12-16-0753 (Dec 16 2026, 7:53 AM PT)
Window: 87b2f98eb (5:30 AM PT) .. 3794dc872 (7:52 AM PT), 25 commits.

### Machinery (read-only)
- **/workspace 95%, 6.7 GB free** (20 GB free at 5:50 AM PT). Cause verified by ls: data/master.db.box-store-snap-3f7a965a2bd63021, 18.08 GB, owner sand-host, written 07:50 (platform store snapshot, excluded by backup.sh/compact_raw.py). Also a new 3.71 GB git pack at 07:45 (.git/objects/pack/pack-5327fc46...). If the snap file is not released, recorder WAL + captures (~2.5 GB/h measured last pass) fill the disk in ~3h: repeat of the Dec 15 100%-full outage. Route: Backup Bot. Not touched.
- recorder.run --loop and kalshi_refresh_loop back up (etime 19m at 7:53). master.db written 07:52. snapshots.db main file still 20:31 Dec 15 mtime, WAL 183 MB growing (07:54).
- :8787 returns 200. model_continuous supervisor, capture_game_lines (x2), ncaab run_loop/forecast_loop, edge_watch, dabble_1q_capture, as-of collectors, live_game capture, grader_scheduler all running (~10-11h etime). No forever2, lane supervisors or stall_watchdog process found by ps (unchanged; already owned by CM/Issues).

### Results & Grading (e2ab4e130) - real work, verified
- Ledger vs API to the cent ($78.1320, 0 open); calibration table built from leg_grades with SE. Good.
- **New, unrouted: iterate.py crashed with sqlite3.DatabaseError "database disk image is malformed" in models/lab/snapshots.py status()** (daily_grading_2026-12-16/iterate.log). R&G attributes it to earlier flags, but QA-0346 flagged the restored range (ends Nov 27), not corruption; no Data Guardian/Issues/Bugs entry mentions "malformed" (git log -S/--grep checked). The recorder is now appending WAL to that file. Money at stake: every snapshot-based backtest, iterate and freeze readiness; the 8 AM manager iteration will hit the same error. Confidence that a malformed page exists: moderate (one traceback; PRAGMA quick_check not run, DB is protected). Route: Data Guardian (integrity check on a copy, scope of bad pages) + Issues.
- Dabble grader rc=1: ValueError unknown market 'shots' in research/dabble_tracking/common.py norm_market; Dabble results stall since Dec 10. Code defect -> Bugs (repro: python3 nightly_dabble_grade.py on 2026-12-11_dabble16_1059).
- Dabble NBA/NFL props over-confident above 0.65 (e.g. NBA 0.80-0.85 n 81: 65.4% vs 82.4%) - high confidence, second report. Owner: Dabble Picks / MR must shrink or cap before any Dabble slip.

### Bet Placer / 90-90 (5751119c1)
- NONE PLACED (no certified calibrator). Correct behaviour. Dec 15 fills (5 tickets, 103 legs) still carry no model_p/side_ask/model_floor; floor_tier null on all 3,643 30d legs. Known, already with Grok Bot.

### Strategy Lab (c4bad508b), Grok rounds (53f356e13, e6296c212), NCAAB loop (3794dc872)
- SL cycle produced grid and forward-ledger updates; Exp 302 blocked on missing NHL PTS+AST capture (honest). No new scored edge.
- Round 059 forward held-out: r001 K=12 all-hit 17.6% vs ask product 23.6%, ratio 0.743 CI [0.619,0.852] on 5 dates - a confirmed AVOID rule (random high-price stacks lose to ask). r003/r008 interim; NHL freezes 0 held-out dates. Reported straight.
- NCAAB accent-folding fix (+126 settled contracts): data fix, fine.

### Web Research Scout (372-375), Ideas (178), Model Researcher
- Scout 372-375 are NFL single-topic notes; none scored against Kalshi asks yet. Ideas quiet. Model Researcher: no commit in window (idle).

### How we win next time
1. Free disk before the next capture burst or we lose the recorder again. 2. Prove snapshots.db integrity before any backtest result is trusted. 3. No slip until placed legs carry model_p/side_ask/model_floor and Dabble high-confidence bands are capped.



## QA-2026-12-16-0948 (Dec 16 2026, 9:48 AM PT)
Window: 3794dc872 (7:52 AM PT) .. e9ab290f2 (9:41 AM PT), about 35 commits.

### Closed / verified
- CoS-034 / BUG-050 (Dabble 'shots'): fd60d1958 patches research/dabble_tracking/common.py; independently ran norm_market('shots') -> 'shots_on_goal'. PASS.
- CoS-033 (snapshots.db malformed) recorded by Bugs (479e0906a), malformation unconfirmed, DB untouched. Routed; still open.
- CoS-035 Dabble over-confidence shrink: proposal only, reproduced QA-0753 on raw model_prob. No slip rule changed. Open.
- Leg provenance Dec 16: 0/1339 allowed (no certified calibrator). Correct gate behaviour.
- :8787 one probe 000, retry 200; app.py pid 1257209 listening. Transient, no flag.

### New findings
- **snapshots.db WAL not checkpointing (moderate).** Main file mtime still Dec 15 20:31; WAL 183 MB at 07:54 -> 694 MB at 09:48 (~270 MB/h). 13h with no completed checkpoint means either a long-lived reader pinning it or checkpoint failure (possibly the CoS-033 malformation). Cost: disk (~6.5 GB/day), slower reads, and a big-bang checkpoint later onto possibly bad pages. Test: read-only, list processes holding data/snapshots.db open (lsof) and their etime; on a copy, PRAGMA wal_checkpoint(PASSIVE) result + quick_check. Route: Data Guardian (+ Bugs CoS-033).
- **box-store-snap is a recurring transient (moderate, disk).** 07:50 snap 3f7a965a (18.1 GB) is gone; new snap c28d38c7 at 2.98 GB and growing at 09:48. Free space 19 GB now, so each snapshot cycle peaks at ~1 GB free; with WAL growth and grok-round CSVs, one cycle hits 100% (Dec 15 outage). Backup declined current-day trim (0f5df0493). Route: Backup Bot: free >=20 GB of non-protected data (old grok_rounds CSVs, data/raw archives already backed up) so a full master.db snap fits.

### Bots
- Strategy Lab (d1e7ba273): forward ledgers only, "no looks". Third idle-ish cycle; coach owns.
- Live-game: froze prereg a8810de08 before scoring, forward score 7c0dfb95c says ML/SPREAD/TOTAL fail vs in-game ask. Honest negative; no promotion.
- Loss Autopsy (f954a3f58): S16 meets bar on new slates but CI includes 0 -> not an edge yet; correctly labeled.
- Scouts 376-379: NFL alt-total/correlation notes; 377 (side-total correlation by spread bucket) is the only one usable for same-game combo pricing; none scored vs Kalshi asks.
- Ideas 179/180 quiet. Model Researcher: only the CoS-035 review. Results & Grading, Bet Placer: no new placement.

### Machinery
- /workspace 85%, 19 GB free. recorder + kalshi_refresh up 2h14m; model_continuous, edge_watch, grader_scheduler running. forever2, lane supervisors, stall_watchdog still absent (known, CM/Issues).


## QA-2026-12-16-1148 (2026-12-16 11:48 AM PT)
Window: e9ab290f2 (9:41 AM PT) .. dfc42503c (11:26 AM PT), 24 commits.

### Findings
1. **Dabble "Less" legs overrated; Dec 16 held slip is 14/16 Less (moderate-low, Dabble Picks / Model Researcher).** Re-derived from grade_2026-12-16/dabble_ledger.csv (265 graded legs with model_p, 52 without): Less mean model_p 0.679 vs hit 0.634 (-4.5pp, n=186, SE ~3.5pp); More 0.594 vs 0.633 (calibrated/under-rated, n=79); model_p>=0.65 band 0.725 vs 0.674 (-5.1pp, n=138). Dec 11: 0.584 vs 0.524 (n=42). Slip 2026-12-16_dabble16_1101 loads 14 Less legs, so if the gap holds the stated joint 0.0128% is overstated ~(0.634/0.679)^14 ~ 2.6x before same-slate correlation (unders share pace/blowout risk). How we win next time: fit side-specific Platt on the 265 legs, reprice the 1101 slip, and swap any Less leg whose calibrated p drops below its More alternative before the 3:30 PM PT recheck.
2. **snapshots.db WAL 2.10 GB, still no checkpoint (moderate, Data Guardian/Issues, 2nd pass).** 694 MB at 9:48 -> 2,097,924,632 B at 11:48 (~700 MB/h, up from ~270 MB/h). Main file mtime still Dec 15 20:31. At this rate the WAL eats the 21 GB /workspace headroom in ~30h, sooner with box-store-snap peaks.
3. **:8787 app listening but unresponsive (moderate, Issues).** pid 1257209 (up 4h15m) holds the socket, 34% CPU, 5.25 GB RSS; curl / timed out at 8s and again at 25s (HTTP 000).

### Per-bot
- Dabble Picks: real work. Dec 11 grades verified exactly from ledger (1059 7 W/8 L/1 unresolved; 1142_A 10/16; 1142_B 8/16). Finding 1.
- Strategy Lab: 10:15 cycle appended forward-ledger rows only, "no looks"; no new scored experiment (idle pattern continues, coach owns).
- Model Researcher: execution_audit H25 by-rung addendum (MR-56), 6 lines; no new scored model work.
- Web Research Scout: #380-383 Kalshi NFL rung structure vs historical empirical margins; snapshot-based, not scored vs settled forward asks yet (low). H10b forward scored, ROI -25%, rejected: correct handling.
- Ideas: runs 181/182 "quiet check": idle loop, nothing scored.
- Bet Placer: none placed since 7:5x AM (no certified calibrator), gate respected.
- Results & Grading: no commit since 7:45 AM; no new Kalshi activity, so nothing owed.
- NCAAB specialist: capture healthy, coaching_pace look still held at 13 clean dates (correctly not peeking).
- Slate Planner CoS-037 fix (f501a689a) verified by pass 166.

### Machinery (read-only)
Up: recorder.run, kalshi_refresh_loop, research/ops/watchdog.py (4h14m); model_continuous supervisor; grader_scheduler; edge_watch; capture_game_lines (x2), ncaab capture+forecast loops, dabble_1q_capture, asof/overconf/quant_eq_r2 capture, matchup_forward, live_game capture, kalshi_capture.py; tracker_loop. Absent: forever2 + watchdog, lane supervisors, stall_watchdog by name (unchanged). master.db + WAL written 11:48. Disk: / 6%, /workspace 83% (21 GB free; backup offload freed 1.36 GB).

## QA-2026-12-16-1348 (2026-12-16 1:48 PM PT)
Window: 110f29b51 .. aeab6a6e8 (1:26 PM PT), 25 commits.

### Findings
1. **Disk trough 3.2 GB free at 13:48 during a box-store-snap cycle; the snapshot now also copies the snapshots WAL and shadow_quotes.db (moderate, Backup Bot, 3rd pass on snap cycles).** df /workspace 98% / 3.2 GB free at 13:48 (CoS-036 marked RESOLVED at 12:47 with 23 GB). Live snap copies at 13:49: data/snapshots.db-wal.box-store-snap-d37fc02f645d40b7 (3,236,737,952 B) and research/line_movement/shadow_logger/shadow_quotes.db.box-store-snap-f32b52835ff93fad (1,518,358,528 B); free back to 16.9 GB minutes later. Memory Keeper saw 2.8 GiB at 12:10 too, so it is two troughs in under 2h. Every hour the WAL grows makes the copy bigger. Reclaimable non-protected scratch: /workspace/cos038/*.pkl 1.58 GB (Dabble CoS-038, 12:50), research/ncaab/capture/quotes.jsonl 0.99 GB. CoS-036 should not be marked resolved while troughs are under 5 GB. Test: log df -B1 every minute across one snapshot cycle and record the minimum.
2. **snapshots.db WAL 3.24 GB, no checkpoint, 3rd pass (moderate, Data Guardian/Issues).** 2.10 GB at 11:48 -> 3,237,092,272 B at 13:49 (~570 MB/h). Main file still Dec 15 20:31. DG 12:00 freshness pass records bulk ticks failing "database disk image is malformed" since 8:30 AM but says nothing on the WAL. Test: PRAGMA wal_checkpoint(PASSIVE) on a copy-free read-only probe, report busy/log/checkpointed frames, and list the long-lived readers (lsof data/snapshots.db).

### Closed / follow-ups
- QA-1148 Dabble Less finding: Dabble CoS-038 (6da55cbcb, 847896b6a) reproduced -4.1pp on raw model_p, but slip 1101 is priced on p_est, where the Less gap is -2.1pp (n=183) and +1.1pp NBA Less. Accepted. Residual (low): -2.1pp across 14 legs still overstates the joint ~1.6x, and cal_blend is partly in-sample (MR). Dabble already names correlation as the bigger slip risk.
- :8787 now HTTP 200 in 4.5s (was hung at 11:48); pid 1257209, 4.39 GB RSS. Slow, not down.
- BUG-051 NHL name-collision guard applied (96c3966f7) and planner rerun (e058ef512); verified by pass 167.

### Per-bot
- Strategy Lab: 12:23 cycle, 97-command forward pass, no gates met. Real scoring against forward ledgers, nothing new.
- Model Researcher: reviewed CoS-038 (via Dabble rev 2). No independent commit.
- Web Research Scout: #384-387 (fee facts/maker re-score, dead-opponent null, primetime-under). Pass 168 already flagged primetime-under as forking paths. Not repeating it.
- Ideas: no run in the window.
- Bet Placer / leg provenance: midday kalshi_w2 allowed 0/3315; Dabble 0/16. Nothing placed, gate respected.
- Results & Grading: no commit, no new Kalshi activity; risk shows bankroll <redacted>, tier 0.
- Dabble Picks: real, scored response to QA-1148 (above).
- NCAAB specialist: 11:50 loop, +13 Dec 20 events mapped, coaching_pace still held at 13 clean dates.

### Machinery (read-only)
Up: recorder, kalshi_refresh, ops watchdog, app.py (6h15m); model_continuous supervisor; grader_scheduler; edge_watch; all capture loops; tracker_loop. Absent: forever2 + watchdog, lane supervisors, stall_watchdog by name (unchanged). master.db + WAL written 13:48.

## QA-2026-12-16-1551 (Dec 16 2026, 3:51 PM PT)
Covers commits 2f80a27dd..cc4aad0db (1:50-3:51 PM PT, 31 commits).

### Findings
1. **Placed and topped up NBA NO tickets the model itself prices at near zero (high, ~$12 at stake today; Bet Placer + Strategy Lab + Risk & Bankroll).** After pass 170 (3:26 PM) flagged D16_500, Bet Placer took a second D16_500 fill (3:34 PM, $2.4689), placed D16_NO3PT500 / D16_NO3PT1000 (3:40-3:42 PM) and topped both up at 3:46-3:47 PM (BP-38). Re-derived from the placed JSONs (prod p_cal x filled all-in multiple): D16_NO3PT500 0.016, D16_NO3PT1000 0.006, D16_500 0.156, D16_NOALT500 0.398, D16_250 0.834 - matches the ledger's own "model EV" column exactly. p_cal < side_ask on 55/56 (NO3PT500) and 65/66 (NO3PT1000) legs. Selection rule was "NO ask >= 0.85", i.e. pure price, no model filter. Even at the ask (prod side_ask x fill) the tickets return 0.59-0.70 per $ because fills cleared at 52-74% of posted. Spend on these five tickets ~$24.4, of which ~$12.1 went in after pass 170's flag. Blaine asked for top-ups on >300x slips (t2289u), so stake size is his call; leg selection is not, and it is the fixable failure. Win-next-time test: before any RFQ, drop every leg with p_cal < side_ask and require prod(p_cal) x quoted all-in mult >= 1.0; log that number per ticket pre-placement, and backtest the "NO ask >= 0.85" pool vs the "p_cal >= ask" pool on Dec 16 settlements.
2. **Pre-Flight PASSes legs priced below ask (moderate, Bugs + Bet Placer).** research/preflight/2026-12-16_D16_NO3PT1000_STAGED.md: 63 PASS / 3 CAUTION while 65/66 legs have cal < ask (e.g. row 1 Rollins 3+ NO ask .85 cal .835 PASS). The tool has no model-vs-ask check and "never blocks placement", so a PASS reads as clean when it is not. Test: add a "cal < ask" CAUTION flag; rerun on staged_D16_NO3PT1000.json and expect >= 65 CAUTION.
3. **snapshots.db WAL 5.28 GB at 15:52 (was 3.24 GB at 13:48; ~1 GB/h, 4th pass, no checkpoint) (moderate, Data Guardian/Issues).** Disk now 15 GB free (88%) after Backup Bot offloads; the next box-store-snap copy of this WAL will cut that hard.

### Per-bot
- NCAAB specialist (cc4aad0db, 1d0064d14): real, scored vs pre-tip Kalshi asks with clustered bootstrap. Re-read form_travel_results.json: form_l3 spread +0.0126 [+0.0073, +0.0180] Brier vs ask, FAIL; fatigue_travel coef ~+0.0005/mi, NOT TRIGGERED (13 dates). Data rebuild checked (0 mismatches on 26,842 overlap). Low note: 2026-12-16 counts as the 14th date though only early-finished games are settled at 3:46 PM; verdicts are FAIL anyway, but don't let a partial day trip the 14-date gate on a PASS.
- Bet Placer: receipts carry model_p, p_cal, side_ask per leg; model_floor is ticket-level "realized_min" (= min ask), not a model floor - mislabelled. D16_NOSTLBLK ($4.84, 70 legs) is explicitly UNMODELED_BY_BLAINE_REQUEST, logged correctly. Finding 1.
- Results & Grading (21e645dd5): 3:36 PM check, nothing settled, cash 70.7567 matched API; superseded within 15 min by BP-36/37/38 (cash <redacted> at 3:49 PM). Next check must reconcile 9 new orders.
- Strategy Lab (5445f7f9e): forward pass + freezes, no gates met - idle pattern continues (coach owns).
- Web Research Scout (#388-391): NFL guard-rail nulls, historical ATS only, not scored vs Kalshi asks (low).
- Model Researcher / Ideas: no commits this window.
- Dabble Picks (18f62f80e): pre-tip line-move swap recheck; real work.
- Bugs: BUG-052 (fail-closed NHL guard) and BUG-053 landed; re-check queued for pass 171 (Blindspots loop).

### Machinery (read-only, 15:52 PT)
- /workspace 104G/125G, 15 GB free. Recorder up 8h18m (pid 1257211), kalshi_refresh cycling, research/ops/watchdog.py up. :8787 HTTP 200 in 5.7s. grader_scheduler, model_continuous supervisor, edge_watch and NCAAB run_loops, capture_game_lines x2, dabble_1q, asof collectors, alt_line forward_logger all running. forever2, lane supervisors and stall_watchdog still absent (open, routed earlier). master.db-wal 5 MB fresh; pm.db and odds_hist.db last written 20:2x Dec 15 (open).


## QA-2026-12-17-0757 (Dec 17 2026, 7:57 AM PT)
Covers commits a084ee5e1..6e280c128 (Dec 16 3:53 PM - Dec 17 7:55 AM PT, 187 commits; ~80 are Freebuff/Backup/Codex-manager housekeeping).

### Findings
1. **The model's "beats the ask" signal points the wrong way on placed legs, all 26 graded slates (high, Model Researcher + Strategy Lab; affects every model-gated ticket).** Re-derived from data/real_kalshi_combos.jsonl graded rows (latest per ticket, 400 tickets, unique ticker+side, model_p and side_ask present, p_cal used when present = 1,404 of 3,856): legs with p_cal >= ask hit 80.9% vs 81.7% ask (-0.83pp, n=1,743); legs with p_cal < ask hit 88.1% vs 87.1% ask (+1.01pp, n=2,113). Same sign inside every ask band: <.80 -1.13 vs +3.48pp; .80-.90 -0.93 vs +0.88; >=.90 -0.19 vs +0.42. CBB is the worst: model-over-ask legs 75.8% vs 82.0% ask (-6.2pp, n=227, ~2.2 SE unclustered). NHL is the only sport where the gate helps (+1.24 vs +0.92). Dec 16 alone: 76 pregame p_cal>=ask legs hit 86.8% vs 89.1%; 235 p_cal<ask legs 93.2% vs 90.9% (matches Kalshi Market Scout's descriptive note). This also kills my own QA-1551 suggestion to drop p_cal<ask legs: on Dec 16 that would have kept the worse legs. Unclustered SEs, so not conclusive, but nothing here supports using p_cal >= ask as an edge filter, least of all in CBB. How we win next time: stop treating p_cal - ask as edge until it is shown positive; for CBB shrink served p to the ask. Test: game-clustered bootstrap of (hit - ask) difference between gate groups, stratified by ask band and sport, on all graded leg_grades rows; if CBB model-over-ask stays < -3pp at 95%, bar CBB legs where the model is above ask. Fold into H23 now rather than waiting for Dec 25.
2. **Dec 16 lost on price and leg count, not picks; the live placer still has no fill/fair floor (high, Bet Placer + Bugs; -$67.46 of $74.12 staked, bankroll cash <redacted>).** R&G: 19 settled, 1 won (D16_LIVE_HI2 +$4.16). Pregame unique legs hit 91.9% vs 90.5% ask (n=381, my recount). Median fill/fair 0.628; live 25-37 leg combos filled at 6-24% of fair (execution audit). research/live_snipe/dec16_live/place.py (after f27f7d1c8 hardening) gates on bid/mid floors, game state and quote age < 88s, but has no fill/fair or EV check before accept (grep: none). How we win next time: hard gate in every placer, accept only if posted payout >= 0.85 x product(leg asks) (fill/fair >= 0.85) and log that ratio in the receipt; cap legs at ~20. Test: replay Dec 16 quotes from place_log/receipts through the gate; expect only R1/R2/D16_LIVE_HI2-class tickets to pass.
3. **Two different Dec 16 P&L numbers in committed reports (moderate, Results & Grading + Kalshi Market Scout).** execution_audit loss analysis states slate P&L USD -52.38; R&G Dec 17 morning states -$67.46 on $74.12 staked. $15.08 gap, unreconciled. The leg_grades rows in real_kalshi_combos.jsonl carry stake/pnl null, so neither figure is checkable from the grading rows. Test: one table per ticket (tag, order_id, all-in cost, payout) from GET /portfolio/fills + settlements, summed; both reports cite it.
4. **Four untracked fills on Dec 16 (moderate, Bugs; CoS-041 recurring).** U16_VIVKZAHDM 5:38 PM, U16_TEIRXGR6S 8:32 PM, U16_B2N3SQQSM 10:10 PM, U16_2LOEYZQGL 11:29 PM (fill/fair 0.79). I checked every Dec 16 place_log.jsonl: no "accepted but no fill seen" near those times (only D16_NOALT1000 3:53 PM 204, D16_NOSTLBLK 3:47 PM 400), so the known accept-without-fill path is not the source. Placer still unknown; ~$10.4 staked with no pre-placement record or model fields. Test: diff GET /portfolio/fills order_ids for Dec 16 against every placed_*.json / receipt order_id and list which process (ps history, shell logs) was alive at each fill time.
5. **snapshots.db WAL 9.90 GB at 7:59 AM (5.28 GB at 3:52 PM yesterday; 5th pass, no checkpoint) (moderate, Data Guardian/Issues; disk to Backup Bot).** Main file still Dec 15 20:31. /workspace 86%, 18 GB free; Backup Bot is running floor-breach offloads every ~30 min overnight, which is a symptom of this WAL.

### Per-bot
- Strategy Lab: forward passes 10:35 PM-5:57 AM, "no gates met", last cycle "0 cells"; queued SLQ-001..006. Idle pattern continues; SLQ-004 (EDGE audit) should take finding 1.
- Model Researcher (nightly deep e77995ad3): NHL opposing-goalie coefficients preregistered, frozen before scoring, null vs Kalshi and fails full-season WF. Real, compliant. Its own line "CBB served p still worse than ask" agrees with finding 1; nothing acted on it yet.
- Web Research Scout #392-394: NBA de-vig/residual shape, exploratory, not scored vs Kalshi asks (low).
- Ideas run 188: IDEA-365/366 held, not sent; nothing scored.
- Bet Placer: BP-39 R2 respected EV 1.05 (R3-R7 skipped) - good. Then Blaine-requested live tickets (override LIVE_IN_GAME/UNMODELED) at 6-24% of fair. Stake choice is Blaine's; accepting quotes that far below fair is an execution failure (finding 2).
- Results & Grading: real; cash <redacted> reconciles ($7.9946 - $2.5667), every Dec 16 leg final. Finding 3.
- Dabble Picks: no own commits in window (R&G graded Dabble in daily_grading_2026-12-17).
- NCAAB specialist: experience/conference segment looks preregistered (with addendum) before scoring, none beats the ask; coaching_pace totals FAIL. Real and compliant.

### Machinery (read-only, 7:59 AM PT)
- / 19%, /workspace 102G/125G (18 GB free). Up: recorder (23h20m), kalshi_refresh_loop, research/ops/watchdog.py, model_continuous supervisor (10h16m), grader_scheduler, edge_watch, capture_game_lines x2, NCAAB run/forecast loops + capture_asks, dabble_1q, asof/overconf/quant_eq_r2 collectors, alt_line forward_logger, live_game capture, firecrawl_sources loop, tracker_loop, kalshi_capture. app.py restarted ~7:32 AM (27 min uptime); :8787 HTTP 200 in 7.4s. master.db written 7:58. pm.db / odds_hist.db last written Dec 15 20:2x (open). forever2 + watchdog, lane supervisors, stall_watchdog still absent (unchanged, routed earlier).

## QA-2026-12-17-1353 — 2026-12-17 1:53 PM PT (commits 6e280c128..89864638f, 66 commits)

### Material findings (ranked by money / operational risk)

1. **Ad-hoc placer script bypassed shared logging, schema, and fair-value floor on `D17_NFLTD15` (Bet Placer / Bugs — high confidence, ~$0.55 EV drag on $1.00 + schema/commit breakage).**
   - `data/real_kalshi_combos.jsonl` row 1392 (`D17_NFLTD15`, 10:38:14 AM PT, Blaine request `t2507u`, `/workspace/nfl_td_20leg/place15.py`) is **uncommitted** (`M data/real_kalshi_combos.jsonl`).
   - All 15 legs lack `model_p`, `side_ask`, and `model_floor` (0/15; only `yes_ask`/`yes_bid` logged).
   - Filled at 0.446 of ask-fair (667.6x all-in vs 1,496.9x ask-product; $0.9986 all-in) because `place15.py` used a loose `>= 40% of ask-fair` gate instead of the shared placer's 0.85 requote target. Same root defect as QA-0757 finding 2: one-off placement scripts are still bypassing the shared placer.
   - How we win next time: route all custom/request placements through the shared placer with mandatory `side_ask`/`model_p`/`model_floor` logging, an auto-commit hook, and an explicit fair-floor guard.

2. **Dabble Picks Dec 17 held slip fails leg provenance 0/16, inflates NFL `est` above both model and market, and committed 31.7 MB of snapshots during a disk crunch (Dabble Picks / Backup Bot — high confidence).**
   - `research/leg_provenance/2026-12-17_dabble_w1.json` (`8af0e2add`): 0/16 allowed on `2026-12-17_dabble16_1103`. Even ignoring quote age, **14/16 are UNCALIBRATED** (11 `NO_CAL_USE`, 3 `NFL_PROPS_OFF`) and **2/16 are UNMODELED (`NO_MODEL_P`)** (Tyrese Maxey reb+ast, Naji Marshall reb+ast — printed as `model n/a`).
   - On the 3 `NFL_PROPS_OFF` legs, `est` is inflated +3–5 pp **above both model and market**: Keenan Allen rec yds More 35.5 shows `est 58.5%` vs `model 54.5%` and `market 54.6%`; David Njoku rec More 2.5 shows `est 57.9%` vs `model 52.2%` and `market 54.6%`.
   - Commit `5ac8ad575` added **~31.7 MB** of raw snapshot/audit blobs to git (`pick_log_snapshot.json.gz` 12.9 MB, `y2/rows.json` 6.2 MB, `rows.json` 6.2 MB, `cands.json` 1.8 MB, two `normal_line_audit*.json.gz` 2.9 MB; `builders/2026-12-17_dabble/` is **107 MB** on disk) while `/workspace` is at 87% (17 GB free).
   - How we win next time: enforce `NFL_PROPS_OFF` and `NO_MODEL_P` exclusions before building the held slip, audit whatever uplift pushed NFL `est` above both model and market, and stop committing multi-MB raw snapshots into git.

3. **Machinery crunch: `snapshots.db-wal` at 11 GB (uncheckpointed 41.5h), load 21.39, `:8787` 10.37s latency, and `model_continuous` round 499 starved >8.5h (Issues / Backup Bot / Codex Manager — high confidence).**
   - `/workspace` dropped from 18 GB free (7:59 AM) to **17 GB free (87%)** despite 12 Backup Bot floor-breach offloads in 6 hours. `data/snapshots.db-wal` grew from 9.9 GB to **11 GB** (`snapshots.db` 26 GB last checkpointed Dec 15 20:31 PT).
   - Load average **21.39 / 19.32 / 15.99** (11/15 GiB RAM used, 0 swap); `:8787` timed out at 10s on first curl and returned HTTP 200 in **10.37s** on retry (`app.py` pid 589970 restarted ~1:35 PM PT, 63.2% CPU; `recorder` 85% CPU; `rebuild_freezes` 49% CPU).
   - `model_continuous` round 499 has logged `FREEBUFF_SLOT wait round 499: 5 active fb_* sessions >= 4` continuously from 05:07 PT through 13:36 PT (>8.5h starved; Coach's 4th escalation).

### Per-bot audit (since 6e280c128, 7:55 AM PT)
- **Strategy Lab**: Mixed. Real work: wired `Exp 303` (`IDEA-368` live-placed legs forward ledger) into `run_cycle.sh` (`346f45831`), ran descriptive `Exp 304` (`IDEA-348 V-348c`, 0 new cells, `m=5,272`: 1,526/2,967 modeled legs below ask across 105 tickets; 396/526 on Dec 16), and queued `SLQ-007..012` (`aaa563f5b`, `8bfe7490a`), all scored in Freebuff (all NO EDGE). Still open: routine cycles (7:59, 9:59, 11:59 PT) produce 0 cells; QA-0757 finding 1 (model-over-ask gate anti-predictive) has no live-builder fix yet.
- **Model Researcher**: **0 own commits** in window. `model_continuous` round 499 starved >8.5h by 5 active `fb_*` sessions. `FBQ-128` (NBA `starter_pf` same-game leak, DEPLOYABLE FIX) is `PROMOTE_BLOCKED` on blind recompute; `FBQ-029/048/092` shadow wiring still unshipped.
- **Web Research Scout**: **0 own commits** in window (discovery `DISC-001/002`, github code scout `GH-004..006`, and X research `XRES-009..011` ran; `DISC-001/002` scored NO EDGE in Freebuff).
- **Ideas**: Run 189 (`872f2fc2d`, `d14080dc3`, `fe874732e`): grounded in Dec 16 final settlements ($74.12 staked, -$67.46, 1 win), closed `IDEA-367` as lost (leg reuse cost 1.8pp on P(>=1 win) at ask), proposed and sent `IDEA-368` (immediately wired by Strategy Lab as `Exp 303`). Compliant (minor: 3 commits to fix `ideas.jsonl` formatting).
- **Bet Placer**: Finding 1 (`D17_NFLTD15` uncommitted, 0/15 required leg fields, 0.446 fill/ask-fair via ad-hoc `place15.py`). Also Blindspots pass 172 (`4dbc2a280`) independently confirmed NCAAB paper-model legs broke the 2-leg cap on 55/60 real tickets.
- **Results & Grading**: **0 own commits** in window (last commit `237ea896a` at 7:41 AM PT; no new games settled yet). Needs to reconcile `D17_NFLTD15` (`balance_before: 15.2279 -> 14.2293`) once committed.
- **Dabble Picks**: Finding 2 (0/16 provenance on `dabble16_1103`, 3 `NFL_PROPS_OFF` legs with `est` > model & market, 2 `NO_MODEL_P` legs, 31.7 MB committed blobs / 107 MB dir).
- **NCAAB Specialist** (focus area): 4 healthy loop checks (`9b3a6ff38`, `e42ca0625`, `9013170ec`, `fbd76b7a5`); confirmed 1H spread/total & team totals still absent on Kalshi public API (0); only 1 Dec 17 game final; all factor/segment verdicts remain FAIL or OPEN/TOO SHORT. Compliant.

### Machinery (read-only, 1:55 PM PT)
- `/` 19% (104 GB free), `/workspace` 103G/125G = **87% (17 GB free)**. Load **21.39, 19.32, 15.99**; RAM 11/15 GiB used (4.0 GiB avail, 0 swap).
- Up: `recorder` (29h07m, 85% CPU), `kalshi_refresh_loop`, `research/ops/watchdog.py`, `model_continuous/supervisor.sh` (16h03m, starved on round 499), `grader_scheduler`, `edge_watch`, `capture_game_lines` x2, NCAAB `run_loop` + `forecast_loop`, `dabble_1q_capture`, `bowl_ladder_logger`, `asof`/`overconf`/`quant_eq_r2` collectors, `alt_line` `forward_logger`, `matchup_forward`, `live_game` `capture_ingame`, `shadow_logger`, `tracker_loop`, `opencode_cron`/`opencode_daemon`/`nonstop_daemon`, `rebuild_freezes` (49% CPU), 3+ `run_freebuff.py` (`FBQ-138/140/141`).
- `:8787` `app.py` restarted ~1:35 PM PT (19m27s uptime, 63.2% CPU); first curl timed out at 10s, retry HTTP 200 in **10.37s**.
- DB mtimes/WALs: `master.db` 18G (13:41, WAL 193M at 13:54); `snapshots.db` 26G (Dec 15 20:31, **WAL 11G at 13:55**); `pm.db` 2.7G & `odds_hist.db` 218M unchanged since Dec 15 20:27-20:28 (open).
- Still absent (unchanged, routed earlier): `forever2` + watchdog, lane supervisors, `stall_watchdog`.


---

## Pass QA-2026-12-23-0750 (2026-12-23 7:50 AM PT)
- **Window covered:** `89864638f` (Dec 17 1:52 PM PT) -> `a7017658c` (Dec 23 7:51 AM PT), deep focus on Dec 22–23 commits and live tickets.

### High-priority findings (how we win next time)
1. **HIGH — Ad-hoc Dec 22 scripts bypassed Bet Placer schema & CoS-037 NCAAB ban (16+ tickets, $20.99 staked; $12.20 settled 0/8 lost):**
   - Verified in `data/real_kalshi_combos.jsonl` and `research/calibration/2026-12-23.md`:
     - 4 settled `D22_TODAY_100/250/500/1000` ($3.97, 0/4 won, 48–72 legs each) and 8 open `D22_P80_*` / `D22_LOCK_*` ($7.33, 28–52 legs each) have **0% `model_p` coverage** (`model_p: null`, `p_cal: null`, `leg_floor_rule: null`; only `side_ask` + `p_cal_ask_fallback`).
     - 4 untracked settled fills (`U_VEUZUILJT`, `U_S7SVMUUQQ`, `U_FSDGARKGS`, `U_FISOFCWG2`, $8.23, 0/4 won) + 1 open untracked fill (`U_DTJKYJI5D`) have **0 placement-time `model_p` / `side_ask` / `model_floor`**.
     - **24 banned NCAAB (`KXNCAAMBGAME`) legs** were placed across 3 untracked Dec 22 tickets (`U_VEUZUILJT` 12, `U_S7SVMUUQQ` 8, `U_FSDGARKGS` 4; $7.38 staked, 0/3 won) despite CoS-037 and the Dec 17 coaching rule.
   - `CoS-039` (shared pre-placement validator / EV gate) and `CoS-041` (untracked fills root-cause) still have 0 code commits ahead of the Dec 23 15-game NBA slate. **Route:** Bugs (`b76c9e5f-0263-4eee-abb5-fe63d2530c27`) & Bet Placer.
2. **MODERATE — `FBQ-296` (`974efcd59`, CoS-057) labeled `EDGE` + `PROMOTE_OK` with zero live Kalshi NFL asks:**
   - Verified in `research/freebuff_runs/fbq296_*.md`: F1 (+10.79%, n=811) and F2 (+15.30%, n=838) use bookmaker-consensus proxy asks. Its own F3 section admits `odds_hist.db` has no NFL snapshots after 2026-01-04, `fs_parlay_forward_legs.parquet` has 0 NFL rows, and `fs_nfl_forward_legs.csv` (n=65) has `ask == fair` (0.00c gap). Do not promote until live Kalshi NFL `<1h` asks are captured and scored. **Route:** Model Researcher.
3. **MODERATE — `SLQ-017` (`cda46dd56`, `DEPLOYABLE FIX`) vs `MR-65` (`be8b34b18`, `NOT VALIDATED`) contradiction on FBQ-237 partial hedge:**
   - `SLQ-017` measures *conditional* `E[log W]` after legs 1..K-1 already won (variance reducer, not unconditional entry EV), and `fs_parlay_forward_legs.parquet` has `ask == fair` identically. At $3.62 cash bankroll, $1 integer contract truncation and cash caps bind. Keep unpromoted for live entry. **Route:** Strategy Lab & Model Researcher.
4. **MODERATE — Two audited bots idle 5.7 days + suspected dead Dabble capture loop:**
   - **Web Research Scout** (`research/scout/`): last commit `921b4addf` (Dec 17 3:33 PM PT, scout #395).
   - **Dabble Picks** (`research/dabble_tracking/`): last commit `fbb179db5` (Dec 17 3:23 PM PT); Edge Scout (`878f63109`) noted Dabble 403 on Dec 21, yet `scripts/dabble_1q_capture.py --loop` (pid 3112790, 1d6h uptime) is still running while `data/dabble_board.db` hasn't updated since Dec 15 20:27. **Route:** Bugs (dead/403 capture loop) & Grok Bot (idle routines).
5. **MACHINERY — `research/ops/watchdog.py` is DOWN:**
   - Not present in `ps` (was up on Dec 17). `forever2` + watchdog, lane supervisors, and `stall_watchdog` remain absent. **Route:** Issues.

### Per-bot audit summary
- **Strategy Lab** (`1c06b9dd4`, `5259d2513`, `8f05f5218`): Compliant. Exact timestamps logged; forward ledgers/grid tracked (`m 5,485`, grid `m 3,629`); `SLQ-020..023` queued; `CoS-054` blocker honestly reported (just unblocked at 7:47 AM PT by `0871b477e`). Reconcile `SLQ-017` vs `MR-65` framing.
- **Model Researcher** (`be8b34b18` MR-65, `470254839` CoS-050, `d7018805b` MR-63) & **`model_continuous`** (`b38613e14` round 513): Disciplined null/kill reporting (0 premature promotions; rounds 511–513 tested NHL factors walk-forward on 10,275 contracts + ~99.7k box rows against bookmaker-close proxies). Open stalls: `CoS-056` (`FBQ-259`) and `CoS-057` (`FBQ-296` — must block promotion until live NFL asks exist).
- **Web Research Scout**: **Idle 5.7 days** (`921b4addf`, Dec 17). Note: `market_scout` (`b5ad6816b` H18 0/35 -$71.26; `ce205fcad` H21 gap<=-3c rich-leg filter -4.91%; `cc0304fcc` H22) and `edge_scout` (`10673f0f9`) are active and scoring OOS cleanly.
- **Ideas** (`d9e4cacbb`, 6:04 AM PT): Active via `freebuff_runs/queue/` (reconciled 18 completed + 7 launched, added `FBQ-308..329`). `research/ideas/` idle since Dec 17 14:36.
- **Bet Placer**: **FAIL** — Finding 1 above (Dec 22 ad-hoc tickets missing `model_p`/`model_floor`, 4+1 untracked fills, 24 banned NCAAB legs; `CoS-039`/`CoS-041` unpatched).
- **Results & Grading** (`4895d5d75`, `0871b477e`, 7:45–7:47 AM PT): **PASS** — cash reconciled to the cent (<redacted>), 74 missing `leg_grades` backfilled (480/480 covered), 58 final regrades appended, and `CoS-054` closed (4 corrupt `forward_tracker` JSONL lines quarantined; `settle_status.py prewarm` exits 0).
- **Dabble Picks**: **Idle 5.7 days** (`fbb179db5`, Dec 17); Dabble 403 unresolved and `dabble_1q_capture.py` running as suspected no-op.
- **Focus areas (NCAAB / factors / quant eq)**:
  - **NCAAB Specialist** (`a7017658c`, `fb0ff25ec`): Compliant — preregistered before scoring (`TEAMTOTAL` vs Kalshi ask, 1H C1–C4), killed physicality matchups vs Kalshi ask, kept 1H cushion forward-track only.
  - **Quant eq**: `2026-12-11_quant_eq_r2_capture` healthy (`capture.log` updated 7:45 AM PT, 1,070 rows).

### Machinery (read-only, 7:50 AM PT)
- Disk: `/` 23% (99G free), `/workspace` 86G/125G = **73% (33G free)** (healthy; `snapshots.db` rotated to 97M + 26M WAL; `master.db` 18G + 14M WAL).
- RAM / Load: **12Gi/15Gi used (3.0Gi avail, 0 swap)**; load **16.64, 19.06, 18.41** (`forecast_snapshot.py` 221% CPU, `rebuild_freezes`, 2x `freebuff`, 2x `run_opencode.py`).
- `:8787` `app.py`: UP (uptime 1h13m, RSS 2.63 GB, HTTP 200 in 6.58s).
- Up: `recorder` (10h26m), `kalshi_refresh_loop`, `model_continuous/supervisor.sh`, `grader_scheduler`, `edge_watch` (expected off-hours sleep; runs 09:00–20:59 PT), `capture_game_lines` x2, `ncaab` `run_loop` + `forecast_loop`, `dabble_1q_capture` (suspected no-op), `asof`/`overconf`/`quant_eq_r2` collectors, `alt_line` `forward_logger`, `live_game` `capture_ingame`, `opencode_cron`/`opencode_daemon`/`nonstop_daemon`, `tracker_loop`.
- Down/absent: `research/ops/watchdog.py` (DOWN), `forever2` + watchdog, lane supervisors, `stall_watchdog`.


---

## Pass QA-2026-12-23-1400 (2026-12-23 2:00 PM PT)
- **Window covered:** `a7017658c` (Dec 23 7:51 AM PT) -> `5856ed100` (Dec 23 ~1:58 PM PT; 139 commits).

### High-priority findings (how we win next time)
1. **HIGH — `FBQ-335` (`f79e1c8dc`) and `FBQ-336` (`7fb0dbc28`) carry `Verdict: EDGE + DEPLOYABLE FIX` in `MASTER_FINDINGS.md` despite failing real-Kalshi-ask & empirical RFQ-haircut reality (Model Researcher + Strategy Lab + Freebuff/Codex Manager):**
   - **`FBQ-335`** (10:59 AM PT) declares `EDGE + DEPLOYABLE FIX` on F1/F2 historical-panel proxy asks, yet its own F3 zero-refit Dec-2026 real-ask check is **-1.70% ROI (NBA) / -2.00% ROI (POOLED)** at `s=0` (zero markup). Model Researcher (`b43516e32`, 9:11 AM PT) had already killed `FBQ-316` on real Kalshi asks (`DO NOT PROMOTE`) nearly two hours earlier.
   - **`FBQ-336`** (9:30 AM PT, `$10 -> $100 -> $1M` escape engine) declares `EDGE + DEPLOYABLE FIX` across 3 streams that all fail live-Kalshi gates: **S1** (`FBQ-311/313` NFL) has 0 live Kalshi NFL asks (`CoS-057` blocked); **S2** (`FBQ-316` NBA/NHL) is killed on real asks (`CoS-056` `DO NOT PROMOTE`); **S3** (`FBQ-308` shooting-NO combos) assumes primary RFQ haircut `H = 0.7705`, whereas Market Scout `Sweep 22 / H29` (`093e09618`, n=110) and Strategy Lab `SLQ-020` verified live Kalshi RFQ haircut is **median `H = 0.589–0.605` (1.654x cut, -39.5% EV)** — below `FBQ-336`'s own `H < 0.65` disable threshold.
   - **How we win next time:** Downgrade `FBQ-335` and `FBQ-336` in `research/freebuff_runs/MASTER_FINDINGS.md` to `NO EDGE (F3 real-ask / RFQ-haircut FAIL)` so no bot wires them; require F3 real-ask ROI > 0 and empirical RFQ `H <= 0.60` sensitivity pass before any `EDGE` or `DEPLOYABLE FIX` label. Strategy Lab queued `SLQ-029` (`32ab7e771`) for `FBQ-336`.
2. **MODERATE — `research/freebuff_runs/` (2.0 GB) and `.git` (4.7 GB) bloated by multi-MB raw JSON dumps committed to git while `/workspace` is at 74% (32 GB free) (Backup Bot + Freebuff/Codex Manager):**
   - Dec 23 morning alone committed `fbq337` (6.7M), `fbq340` (5.6M), `fbq359` (4.9M), `fbq336` (4.4M, 201,805 lines), `fbq372` (2.8M), `fbq335` (2.2M), `fbq350` (2.1M) into git history.
   - **How we win next time:** Commit only compact summary JSON (<=100 KB) + Markdown reports; `.gitignore` multi-MB raw Freebuff JSON dumps to stop recurring `/workspace` disk dips.
3. **MODERATE — Bugs CoS-039/048/054/BUG-057 fixes RE-CHECKED PASS (218/218 tests), but legacy direct-API placers remain in `research/live_snipe/` (Bet Placer + Bugs):**
   - **Independent re-check:** `pytest -q tests/test_place_combo.py tests/test_kalshi_order_validator_cos039.py tests/test_preplacement_gate.py tests/test_cos054_forward_tracker_jsonl.py tests/test_cos048_timeouts_cron_dabble.py` -> **218 passed in 5.10s**. `dabble_1q_capture.py` (restarted as PID `1506728` ~10:37 AM PT) is now running `e3c3d4ed0` backoff (`data/nba_1q/capture_status.json`: `consecutive_403: 4`, `next_attempt_in_s: 9600`, last attempt 12:58 PM PT), closing QA-0750 #4's spamming loop.
   - **Remaining risk for Dec 23 NBA slate (15 games, first tip 4:00 PM PT):** Direct `create_rfq`/`/portfolio/orders` scripts still exist under `research/live_snipe/` (`dec16_live/place.py`, `dec16_nbancaab/place.py`, `rfq_ladder/lib.py`, `dec11_hp/pp3.py`, `pp4.py`), and 8 open `D22_P80_*`/`D22_LOCK_*` tickets (0% `model_p`) already sit on `slate_date=2026-12-23`. Bet Placer must route 100% of Dec 23 orders through `scripts/place_combo.py` with `preplacement_gate=True`, `receipt_schema_gate=True`, `combo_row`, and `cash_before`.
4. **MACHINERY — `:8787` (`app.py`, PID `1899829`) intermittent timeout under load; `ops/watchdog.py` RECOVERED; `stall_watchdog`/`forever2`/lane supervisors still absent (Issues + Backup Bot):**
   - **`:8787`:** PID `1899829` (`/usr/bin/python3 app.py`, uptime 5m24s, **44.9% CPU / 17.5% MEM**) timed out on first `curl -m 5` (`HTTP_CODE:000`, 5002ms) and returned `200` on retry; `scripts/app_watchdog.py` (PID `1909753`) active.
   - **Recovered:** `research/ops/watchdog.py --loop` UP (PID `1291841`, since 08:59 AM PT).
   - **Healthy & fresh:** `recorder.run --loop` (PID `106454`, 16h35m), `model_continuous/supervisor.sh` (PID `2686012`), `grader_scheduler.py` (PID `226556`), `edge_watch/run_loop.sh` (log 14:01), `ncaab/capture` (`capture.log` 13:57, `forecast_snapshot.py` active), `live_game/capture`, `asof_capture` (13:10), `overconf_fwd` (14:01), `quant_eq_r2_capture` (archiver 13:58, capture 13:48), `kalshi_refresh_loop.sh`, `dabble_1q_capture.py` (PID `1506728`, 403 backoff active).
   - **Absent (unchanged):** `stall_watchdog`, `forever2` + watchdog, lane supervisors.
   - **Disk:** `/` 23% (99G free), `/workspace` 74% (32G free; `.git` 4.7G, `research/freebuff_runs/` 2.0G).

### Per-bot audit summary
- **Strategy Lab** (`d1583ed00`, `9ef56d632`, `bc6140c37`, `4cb8f32f5`, `f73857b45`, `9b1073d52`, `32ab7e771`, `7ef78bbc9`): Strong, compliant. Reconciled `SLQ-017_spec.md` with `MR-65` (conditional `E[log W]` overlay only for `+EV` at `$10+` bankroll; minor commit-message typo in `777470345` fixed in `bc6140c37`). Ran Exp 308 (Hidden Lock 0/86), Exp 309–311, Exp 312 (L1 microstructure NO EDGE), Exp 313 (Pinnacle/FanDuel vs Kalshi 0/24 OOS, `m=5,706`), queued `SLQ-028..031`.
- **Model Researcher** (`94765c2e1`, `b43516e32`, `5e137bc44`, `249d4738a`, `bffde90c9`, `2c16a21ad`, `8b49e9130`, `9343ae5a8`): Strong, compliant. Real-ask audits killed `MR-59`, `FBQ-259`, `FBQ-316`, `CoS-060` (`FBQ-342` defensive-cal only), and `CoS-061 Track C v1/v2` (0/16 KILL); flagged `FBQ-296/311` blocked (0 live NFL asks). Zero unverified promotions.
- **NCAAB research** (`4b9cc4871`, `c06053540`, `c7bab0c95`, `49b97d9bf`): Compliant. Market-anchored factor tests **KILL 9/9**; `scout-2026-12-02-161` `PASS_GATE` (`c7bab0c95`) honestly scopes to calibration-only vs DK closes ("No betting edge is proved here"), and `49b97d9bf` preregistered the real pre-tip Kalshi ask + fee test. CoS-037 ban intact.
- **Web Research Scout** (`a7d9cc90a`, `db8470404`): Recovered from 5.7d idle; committed `scout #396` (NBA ML vs 1.5 spread rungs, scored vs ESPN odds & Kalshi snapshots) and `GH-016..018`.
- **Ideas** (`d01bb1de5`, `99967ddc1`, `b92a3d60a`, `19b60a5de`): Compliant; closed loop on Run 191 (`IDEA-373..377` tested by SL/MR) and queued `FBQ-363..385`.
- **Bet Placer** (`700f09bb0`, `1a8312831`, `91d7ba866`): Wired `preplacement_gate.py` into `scripts/place_combo.py` by default (CoS-039 closed) and confirmed Dec 23 pregame gate compliance. Action: quarantine legacy `research/live_snipe/` direct-API scripts; account for 8 open `D22_P80_*`/`D22_LOCK_*` tickets on `slate_date=2026-12-23`.
- **Results & Grading** (0 commits since 7:51 AM PT; last `4895d5d75` at 7:45 AM PT): Expected quiet midday window before 4:00 PM PT NBA tips; verify `append_leg_grades.py` (`e3c3d4ed0`) on tonight's settlements.
- **Dabble Picks** (`8a6feae7c`, `64bac20df`, `e4b7519e3`): Recovered from 5.7d idle; logged Dec 23 Cloudflare 403 blocker honestly (no stale/invented lines). Minor: `STATUS.md` still cites old PID `3112790`; live PID `1506728` is now running `e3c3d4ed0` backoff.

---

## Pass `QA-2026-12-24-0751` — 2026-12-24 07:51 AM PT (commits `5856ed100..9f67cb7d7`, 206 commits)

### Summary & Priority Actions (How We Win Next Time)
- **Biggest data-integrity hazard (Strategy Lab / Freebuff):** `research/freebuff_runs/MASTER_FINDINGS.md` lines 2543 (`FBQ-336`) and 2592 (`FBQ-335`) STILL display top-line `**EDGE + DEPLOYABLE FIX**` labels despite `FBQ-335` line 4 showing Dec-2026 F3 real-ask ROI `-1.70%` NBA / `-2.00%` pooled and `SLQ-029` (line 2943) re-auditing `FBQ-336` as `NO EDGE` under real asks + H29 RFQ cuts. Downgrade both headers immediately so downstream bots stop branching off dead synthetic-markup claims.
- **Disk creep (Backup Bot):** `/workspace` rose from **74% -> 77%** (`92G / 125G`, `28G` avail) even after `.git` shrank `4.7G -> 4.0G` (`CoS-062`); `data/` is `57G`, `research/` is `16G`. `git status --short` has `70,386` dirty paths (`50,513 D` under `data/_guardian_injury_archive/` + `19,677 ??`).
- **Execution / selection discipline (Bet Placer):** All 25 Dec 23 placed parlays (+ 2 reconstructed buys) settled NO (`cash <redacted>`). `BP-59` (`ba69736a6`) fixed pre-fill stub logging and wired `KXNBA3PT NO >=80c` veto, `MODEL_CAP` ask-fallback refusal, and strict `model_p >= side_ask` default (`250/250` pytest pass), but `D23N_100` (35 legs) lost `model_p`/`side_ask` permanently and legacy `research/live_snipe/` direct-API placers remain unquarantined.
- **Deadline watch (Model Researcher):** `MR-52` (Jan–Mar CBB favorite shrink prereg before Jan 1) has 8 days left and no prereg file yet under `research/model_researcher/`.

### Per-Bot Quality Audit
- **Strategy Lab** (`c06bd6a54`, `1b71f5804`, `4992f5708`, `2adddd604`, `078deaed7`, `e44f41c1c`, `c2e027fc4`, `6d5642fdb`, `1f30da478`, `25fc0d3ce`, `adc82126d`, `5475b03af`): Strong, real, scored work. Exp 320–326 (`m = 6,246`) all tested against actuals/real Kalshi asks with zero premature promotions: Exp 323 (NCAAB post-OT/B2B fatigue, `NO_EDGE`), Exp 324 (NFL high-wind 80%-band alt-UNDER `+6.89pp`, BH `q=0.0225`, lead only), Exp 325 (NFL key-number alt-spread, `NO_EDGE`), Exp 326 (NCAAB blowout vs close-game `KXNCAAMBTOTAL`, `KILLED`). Retracted `FBQ-402` via `SLQ-040` (`5475b03af`) after catching the `q/cut` sign-inversion bug. **Action:** downgrade `FBQ-335` and `FBQ-336` top-line `EDGE + DEPLOYABLE FIX` headers in `MASTER_FINDINGS.md`.
- **Model Researcher** (`691df3ffa`, `e2e86ac44`, `7cba1bb9f`, `9eff1fbe1`, `55d5eadee`, `5544cb9f2`, `f0d48c384`, `9da883e8a`; `model_continuous` R515–522): Strong, compliant, 0 premature promotions. `MR-78` prereg (`f0d48c384`) preceded scoring (`9da883e8a`, NCAAB spread YES null); `MR-76` (`55d5eadee`) launched the CoS-065 prospective shadow-freeze logger (`>=2026-12-24`). Overnight Dec 24 calibration check verified no new collapse on NBA 95%+ props (hit 95.39% vs cal 96.54% vs ask 97.14%) and persistent NCAAB model overconfidence (95+ spread 94.28% vs 97.50%; 95+ total 92.64% vs 96.52%). **Action:** commit `MR-52` Jan–Mar CBB fav-shrink prereg before Jan 1.
- **NCAAB research** (`954ff20b9`, `b26bb51df`, `f6c1f7290`, `45ba64c5e`, `2afd1f44e`, `9a931ca07`, `f26cbaaf0`, `1e9884249`, `04c0a7c4b`): Compliant. Scored `pg8_conf` (`MARKET_PRICED_KILL`), `scout-150/151/154/155`, `scout-144/147`, and OT-mixture alt totals (`H5 NO_EDGE`, Kalshi already prices OT at 1.15x). Caught the `KXNCAAMBSPREAD` NO ask-log bug (`f6c1f7290` -> CoS-066). CoS-037 ban intact (`0` NCAAB legs placed Dec 23).
- **Web Research Scout** (`f09861e6a`, `5c31bdcbc`, `996d70a3a`, `d0544b190`): Compliant. `scout #397` (`f09861e6a`) scored NBA next-game ATS after OT vs 3 seasons of closing spreads (`-1.58 pts`, se `0.73`; post-hoc OT-win split `-3.47`, honestly labeled exploratory/shadow with kill rule). Edge Scout closed CoS-004 (`E1/E2/E3` FAIL OOS); tennis heavy-fav ran Dec 24 04:58 AM PT (captured 3, scored 249). Note new Dec 23 9:33 PM PT standing order (`69afc90ae`): automated X/Twitter tips discovery system must still score every candidate against actuals/real Kalshi asks before promotion.
- **Ideas** (`f6622bc96`, `d947f316b`, `48ab7bafa`, `4c8826d02`, `3112ebadd`): Compliant. Reconciled `FBQ-383..412`, closed `IDEA-378..381`, queued `FBQ-395..429`. Confirm `AP-2026-12-24-0415`, `AP-2026-12-24-0020`, and `AP-2026-12-23-2015` enter `queue.json`.
- **Bet Placer** (`91dcfbac4`, `7a58f388b`, `ef72602a7`, `5b2db0e68`, `828fbd8a4`, `ba69736a6`): 16/17 `D23*` tickets carry full `model_p`, `side_ask`, `model_floor`, `target_multiple`, `slate_date` (`0` NCAAB legs); `D22_P80_*`/`D22_LOCK_*` (8 rows) carry `cal_p` + `side_ask`. `BP-59` (`ba69736a6`) closed the pre-fill stub bug and added `KXNBA3PT NO >=80c` hard veto + `MODEL_CAP` ask-fallback refusal + strict `model_p >= side_ask` default. **Defects:** (1) `D23N_100` (35 legs) missing `model_p`/`side_ask` (unrecoverable pre-BP-59); (2) legacy `research/live_snipe/` direct-API scripts (`b7_accept.py`, `b8_accept.py`, `live_placeable.py`, etc.) still unquarantined; (3) minor bash `$` expansion in commit `828fbd8a4`.
- **Results & Grading** (`8d64a2420`, `708ee0552`, `1b70152f4`, `a42a88355`, `00743648d`, `1022c26ef`, `f4a31a273`, `06e8941eb`, `131c8fc2c`): Strong, real work. Reconciled all Dec 23 settlements (`27` settlement rows, cash `<redacted>`), delivered CoS-065 Track 1A bust autopsy (`1b70152f4`), and audited CoS-066 `KXNCAAMBSPREAD` NO ask-log bug (`1022c26ef`, correcting `cal_p>=0.95` ROI `+58.67% -> -6.08%`). `leg_grades_summary.json` refreshed Dec 24 07:38 AM PT (`509` tickets, `15,900` legs, `137` unfinalized). Note `0.70-0.75` `cal_use` band sits at `49.14%` hit rate (`114/232`) and commit `00743648d` had a mangled bash-expanded commit subject.
- **Dabble Picks** (`3074a1c72`): Compliant. Fixed prior PID drift in `research/dabble_tracking/STATUS.md` (now cites live PID `1506728` on `e3c3d4ed0` backoff) and logged Dec 23 3:35 PM PT Cloudflare 403 blocker honestly. Quiet window Dec 24–25 (no NBA/NHL); re-probe before Dec 26 slate.
- **Independent Bugs Re-check:** `fed2e0c1a` (BUG-19 HTTP 204 RFQ accept) + `ba69736a6` (BP-59): **PASS** (`pytest` 250/250 passed in 1.07s). `4fead0b00` (CoS-063 `sqlite3.Row` in `models/nba_event_forecasts.py`): **PASS** (`py_compile` clean). `0f76c6738` (Dec 24 local bug hunt): clean read-only report; 1 live dead-SQL bug in `/tmp/opencode/shadow_sim2.py:17-19`.

### Read-Only Machinery Check (2026-12-24 07:51 AM PT)
- **Disk:** `/` `24%` (`31G/128G`); `/workspace` **`77%`** (`92G/125G`, `28G` avail — up from `74%`). `.git` `4.0G` (down from `4.7G`), `data/` `57G`, `research/` `16G`. `git status --short` has `70,386` entries (`50,513 D` under `data/_guardian_injury_archive/`, `19,677 ??`, `196 M`).
- **`:8787` app (`app.py`, PID `3197704`):** **HEALTHY** — HTTP `200` in `3.215s`, `3.5%` CPU, `17.2%` MEM, uptime `05:15:19` (restarted ~2:35 AM PT).
- **Live processes (HEALTHY):** `recorder.run --loop` (PID `106454`, `29.4%` CPU, `data/master.db` `18G` & `data/snapshots.db` `1.9G` both active at `07:51 AM PT`), `model_continuous/supervisor.sh` (PID `2686012`, R522 ran `06:29 AM PT`, `NO_NEW_DATA` skip `07:06 AM PT`), `grader_scheduler.py` (PID `226556`), `edge_watch/run_loop.sh` (PID `203805`), `capture_game_lines.py` (PIDs `3112787`, `2533435`), `overconf_fwd` (`224431`), `asof_archiver` (`224442`), `alt_line_coeffs/forward_logger` (`224448`), `ncaab_forward/paper_loop` (`224467`), `ncaab/capture` (`203801`, `203803`), `live_game/capture` (`226407`), `quant_eq_r2_capture` (`228047`), `matchup_forward` (`226397`), `bowl_ladder_logger` (`216578`, `216582`), `nhl_goalie_pretip` (`2082952`), `nba_injury_scheduler` (`203796`), `dabble_1q_capture` (`1506728`). Active batch compute: `models/iterate.py` (PID `3584605`, `66.6%` CPU, `24.6%` MEM) and `scripts.rebuild_freezes` (PID `3579091`, `31.5%` CPU).
- **Absent / Notes:** `stall_watchdog` absent (carry-over -> Issues); `forever2` absent (expected — Blaine stopped using Codex Dec 23 8:14 PM PT); `shadow_quotes.db` offloaded Dec 23 22:05 (worker templates updated in `df04a2c22`).

## Pass `QA-2026-12-24-1357` — 2026-12-24 01:57 PM PT (commits `9f67cb7d7..08c12b2d7`, 44 commits)

### Summary & Priority Actions (How We Win Next Time)
- **Runaway orphaned `freebuff` worker (`PID 3908450`) — Machinery / Process Leak (HIGH -> Issues, Bugs):** `PID 3908450` (`/home/box/.config/manicode/freebuff --cwd /workspace/master-betting/research/freebuff_runs`, `PPID 54`) has **no tmux session** (only 4 live sessions exist: `fb_01_FBQ-461..464`, started 13:47–13:51 PT under `nonstop_daemon.py` PID `15614`), started at `10:45 AM PT`, and is burning **`66.0% CPU`** (`2h07m` CPU time, `3h12m` wall time — >2x `run_freebuff.py`'s `5400s` timeout). Box RAM is `12Gi / 15Gi` used (`3.2Gi` avail, `0B` swap) and `:8787` (`app.py`, PID `4163705`) already restarted ~44m ago after OOMs today (`51d602099`). Reap `PID 3908450` (Issues) and ensure `run_freebuff.py` kills its full process group on timeout/session-end (Bugs).
- **Stale `EDGE` / `DEPLOYABLE FIX` headers in `MASTER_FINDINGS.md` (HIGH -> Strategy Lab / Model Researcher):** `FBQ-335` & `FBQ-336` were properly downgraded in `44795ca00` (**CLOSED**), but three newly killed/leaked studies still show live-positive headers:
  1. `FBQ-435` (line 3325): still reads `**Verdict:** **EDGE**` even though Strategy Lab Exp 327 (`015c7875f`) **KILLED** it as a phantom sub-1.00 RFQ cut artifact (independently verified against `data/real_kalshi_combos.jsonl`: `23/215` pregame cuts `< 1.00`, `min = 0.1318`; removing `cut < 1.00` collapses F3 NBA 2-leg ROI `+16.10% -> -6.29%`).
  2. `FBQ-457` (line 3407): still reads `verdict=EDGE (EDGE=True, DEPLOYABLE_FIX=True)` despite Child #1 `FBQ-460` (line 3490) returning `NO EDGE` (`BH=0`, `Holm=0`) and CoS `51d602099` logging `FBQ-457` killed/caveated (14-day `shadow_sim`, `Holm=0`, `vs-mid=0`).
  3. `FBQ-416` (line 3027): still reads `**Verdict:** **DEPLOYABLE FIX**` despite Blindspots Pass 176 (`270e9fcc1`) flagging the NFL `wopr` same-game leak (`CoS-068`).
  Downgrade all three headers so Ideas/Freebuff stop spawning child workers off dead/leaked claims.
- **Bugs bot stalled ~11h + new `clv_ledger.csv` grading-join gap (HIGH -> Bugs):** 0 commits from Bugs since `0f76c6738` (03:01 AM PT). Open: `CoS-066` (`run_analysis.py:592` `KXNCAAMBSPREAD` NO-ask reader), `CoS-070` (`closed_loop_harness.py` Stage 3 sticky-ledger bug), and newly verified `clv_ledger.csv` post-Dec-8 grading gap (`03e899e03`: `12,582 / 15,841` closed Kalshi rows have blank `result`, leaving only `n = 5` post-Dec-8 graded rows; `1,682 / 3,247` graded rows have blank `slate_date`).
- **Disk improved (Backup Bot):** `/workspace` dropped from `77%` (`92G/125G`, `28G` avail) to **`65%`** (`77G/125G`, `43G` avail); `/` steady at `24%`. `git status --porcelain` still shows `70,653` dirty paths.

### Per-Bot Quality Audit
- **Strategy Lab** (`86fd6bf67`, `5db6296ea`, `015c7875f`): Strong, real, scored work. Exp 327 / `SLQ-049` (`015c7875f`, `m = 6,286`) forensically killed `FBQ-435`'s phantom `+16.21%` F3 NBA 2-leg EDGE by isolating the `23/215` sub-1.00 RFQ cut artifact (independently verified on `data/real_kalshi_combos.jsonl`: `n=215`, `n_lt_1=23`, `min=0.1318`, `median=1.6005`). Routine `5db6296ea` refreshed captures/freezes/leg grid cleanly; `86fd6bf67` queued `SLQ-048..051`. **Action:** downgrade `FBQ-435` and `FBQ-457` headers in `MASTER_FINDINGS.md`.
- **Model Researcher** (`8f4cfc6d4` automated `model_continuous` R523; **0 commits in `research/model_researcher/` since 01:26 AM PT `9da883e8a`**): R523 tested NHL `opp_pdo10` full-season walk-forward cleanly (0 promotions, 0 real-Kalshi comparisons), now in holiday `NO_NEW_DATA` sleep. **Open actions:** (1) execute `CoS-068` (`FBQ-416` NFL `wopr` leak demotion from `SHADOW_PAPER` + `fs_nfl_contracts_features.parquet` cleanup + `MASTER_FINDINGS.md` header downgrade); (2) commit `MR-52` Jan–Mar CBB fav-shrink prereg before Jan 1 (**7 days left**, still no prereg file).
- **Web Research Scout** (`223d1b1f9`; plus `eaa9f5289` X research, `80c0f8d27` discovery, `11364f038` GitHub code scout): Compliant and active. `scout #398` (`223d1b1f9`) scored Kalshi discrete-boundary `P(X=N)` masses on NFL key numbers (3/6/7/10 priced within ~0.5c) and NHL total=6 OT dip; honestly flagged `P(margin=1)` `+0.7c` as overlapping `#382` (guard-rail, no premature promotion).
- **Ideas** (`92a6b8fcd`, `780bf6316`, `001d20f1f`, `470266644`, `5fa19c20c`): Recovered from morning queue-drift alert. Added `IDEA-383..387` (Run 193), reconciled 32 completed/launched items across two passes, and refilled `FBQ-430..478` (including `AP-2026-12-24-1215`). `queue.json` verified valid (`600` total: `301 completed`, `186 done_opencode`, `82 launched`, `25 queued`, `2 running_opencode`).
- **Bet Placer** (`499d818c0`, `8190db212`): Compliant on Christmas Eve off-slate (`0` NBA/NHL/NCAAB, NFL `HOU@PHI` excluded under `CoS-028`, `0/0` candidates). `8190db212` fixed `BP-54` loss-analysis framing (replaced variance line with NO-side fat-tail structural breakdown). **Carry-over:** legacy `research/live_snipe/` direct-API placers remain unquarantined.
- **Results & Grading** (`d972a1067`, `94f0ecd19`, `e7f22be1f`): Strong, real calibration work. Morning calibration + `pick_log` 1d/7d/30d addendum (`n = 142,343` 30d) quantified severe Dabble NBA upper-tail overconfidence above `0.60` (`[0.75,0.80)` `-17.3pp`, `[0.80,0.85)` `-25.0pp`, `[0.85,0.90)` `-19.3pp`) and Kalshi 30d placed-leg below-ask bleed (`NFL -3.8pp`, `NCAAB -2.8pp`, `p_cal 0.90-0.95 -3.6pp`) — concrete selection failures to gate before Dec 25. **Minor check:** `2026-12-24.md` references `daily_grading_2026-12-24/` while `iterate.py` was running; `iterate.py` is no longer running and no `daily_grading_2026-12-24/` dir exists under `research/results_grading/` or `research/calibration/` — verify `daily_grading_run.sh` finished cleanly.
- **Dabble Picks** (`8af768128`, `011438593`): Compliant and honest. Corrected Dec 25 slate (5 NBA games, first tip 9:00 AM PT; 3 NFL games excluded under `CoS-028`), verified live Cloudflare HTTP 403 (`cf-ray a6f1d35f6ed505a1-IAD`, `consecutive_403=6`, 6h backoff), and scheduled Dec 25 8:00 AM PT re-probe.

### Read-Only Machinery Check (2026-12-24 01:57 PM PT)
- **Disk:** `/` `24%` (`31G/128G`, `98G` avail); `/workspace` **`65%`** (`77G/125G`, `43G` avail — down from `77%`). `git status --porcelain` = `70,653` paths.
- **Memory:** `12Gi / 15Gi` used, `3.2Gi` available, `0B` swap.
- **`:8787` app (`app.py`, PID `4163705`):** **HEALTHY** — HTTP `200` in `3.551s`, `12.1% CPU`, `16.2% MEM`, uptime `44:11` (restarted ~1:13 PM PT after OOMs).
- **Live processes (HEALTHY):** `recorder.run --loop` (PID `106454`, `32.4% CPU`, `data/master.db` `18G` mtime `13:43` & `data/snapshots.db` `2.2G` mtime `13:57`), `research/ops/watchdog.py --loop` (PID `1291841`), `model_continuous/supervisor.sh` (PID `2686012`), `grader_scheduler.py` (PID `226556`), `edge_watch/run_loop.sh` (PID `203805`), `capture_game_lines.py` (`3112787`, `2533435`), `kalshi_refresh_loop.sh` (`1257212` running `scripts.rebuild_freezes` PID `4189960`), `kalshi_capture.py` (`26814`), `overconf_fwd` (`224431`), `asof_archiver` (`224442`), `alt_line_coeffs/forward_logger` (`224448`), `ncaab_forward/paper_loop` (`224467`), `ncaab/capture` (`203801`, `203803`), `live_game/capture` (`226407`, `2475404`), `quant_eq_r2_capture` (`228047`), `matchup_forward` (`226397`), `bowl_ladder_logger` (`216578`, `216582`), `nhl_goalie_pretip` (`2082952`), `nba_injury_scheduler` (`203796`), `dabble_1q_capture` (`1506728`, 6h 403 backoff), `nonstop_daemon.py` (`15614`, 4 active tmux slots `FBQ-461..464`), `opencode_daemon.py` (`2475302`, running `FBQ-449` & `SLQ-050`), `opencode_cron.py` (`1508018`).
- **Flagged / Absent:** **Orphaned runaway `freebuff` PID `3908450`** (`PPID 54`, no tmux, `66.0% CPU` since `10:45 AM PT` -> Issues/Bugs); `stall_watchdog` absent (carry-over -> Issues); `forever2` absent (expected — Codex retired Dec 23 8:14 PM PT).

## Pass `QA-2026-12-25-0750` — 2026-12-25 07:50 AM PT (commits `08c12b2d7..966ede07f`, 70 commits)

### Closed Since Last Pass (`QA-2026-12-24-1357`) — Independently Verified
- **Orphaned runaway `freebuff` worker (`PID 3908450`) — CLOSED:** `PID 3908450` is gone, `0` orphaned `freebuff` spinners under PPID 1/54, and `ffced734c` added pane process-tree kill + auto-reap of orphaned PPID 1/54 workers.
- **Prior stale `MASTER_FINDINGS.md` headers (`FBQ-435`, `FBQ-457`, `FBQ-416`, plus `FBQ-458` & `FBQ-463`) — CLOSED:** All five headers are now explicitly demoted to `NO EDGE / KILLED` or `NO EDGE / INVALIDATED` (`FBQ-435` L3326, `FBQ-457` L3407, `FBQ-416` L3028, `FBQ-458` L3401, `FBQ-463` L3496).
- **`clv_ledger.csv` post-Dec-8 grading gap (`5f75b94ec`) — CLOSED:** Verified directly on `research/line_movement/clv/clv_ledger.csv`: `30,545` total rows, `13,805` graded, `blank_slate_graded = 0` (was `1,682`), `post_dec8_graded = 9,640 / 15,272` (was `5`).
- **Bugs stall & three fixes (`84038d859` CoS-066, `bfa1e4b90` CoS-070, `23b771fd4` `--best-effort-fill`) — CLOSED & PYTEST VERIFIED:** Independently ran `pytest -q tests/test_cos066_no_leg_side_ask_readers.py` (`18 passed in 0.54s`) and `pytest -q tests/test_cos070_closed_loop_harness_stage3.py tests/test_place_combo.py` (`128 passed in 1.85s`).
- **`MR-52` Jan–Mar CBB fav-shrink prereg & `CoS-068` (`FBQ-416` NFL `wopr` leak demotion) — CLOSED (`42e02b4b1`):** `research/model_researcher/mr52_cbb_jan_mar_fav_shrink_prereg_2026-12-25/PREREG.md` (`7,428` bytes) + `PREREG.sha256` committed ahead of Jan 1; `FBQ-416` demoted.

### Priority Findings (How We Win Next Time)
1. **New stale `DEPLOYABLE FIX` headers in `MASTER_FINDINGS.md` (`FBQ-501`, `FBQ-506`, `FBQ-508`, `FBQ-517`) — HIGH -> Strategy Lab / Model Researcher / Ideas:**
   - `FBQ-506` (L3767) still reads `verdict=DEPLOYABLE FIX` despite `CoS-074` (`91ea489cd`) and `SLQ-058` (`c5cd01590`) confirming it is friction-only drag reduction on negative-EV legs (`NO EDGE`).
   - `FBQ-508` (L3786) still reads `verdict DEPLOYABLE FIX` despite `CoS-074` + `SLQ-057` (`c5cd01590`) confirming `HOLD` beats `cash_full` / `hedge_kelly` and all `E[log W] < 0` (`NO EDGE`).
   - `FBQ-501` (L3772) still reads `verdict DEPLOYABLE FIX` despite `CoS-074` (`42e02b4b1` MR + `91ea489cd` SL) returning `KILL / HOLD` (`0` F3 pass, Holm `q=1`).
   - `FBQ-517` (L3848) still reads `Verdict: DEPLOYABLE FIX` while `SLQ-060` already returned `NO EDGE` and `CoS-077` triage is open with Model Researcher.
   - **Concrete test:** Downgrade `FBQ-501/506/508` headers now (and `FBQ-517` upon `CoS-077` closure) so Ideas/Freebuff stop spawning follow-on workers off dead claims.
2. **Christmas Day operational blockers (`CoS-078`, <70m to 9:00 AM PT NBA tip) — HIGH -> Issues:**
   - `HOU@PHI` `pick_log` remains ungraded (`0/592` per Data Guardian `bf59432f7`); `live_game_capture` missed Dec 24 `HOU@PHI` (restarted `70a233f24`, now up `7h00m`, PID `901957`).
   - `:8787` (`app.py`, PID `1426234`) suffered 4 OOM kills `01:50–02:21 AM PT` and restarted again ~`06:42 AM PT` (up `1h08m`, `18.0%` RAM / ~`2.7 GiB`, `29.2%` CPU; `curl /` `200` in `3.72s`). Box load is `10.91 / 11.58 / 12.18` with `3.1 GiB` RAM available and `0B` swap — elevated OOM risk ahead of the 9:00 AM PT NBA / 10:00 AM PT NFL slates.
   - `dabble_1q_capture` (PID `414186`) continues hitting Cloudflare HTTP `403` (`consecutive_403 = 6`, 6h backoff).
   - `game_lines.db` Dec 18 finals hole remains open.
3. **`model_continuous` Freebuff-slot starvation — MODERATE -> Bugs / Issues:**
   - `research/model_continuous/supervisor.log` at `07:36:08 PST`: `FREEBUFF_SLOT wait round 524: 6 active fb_* sessions >= 4; checking again in 120s`. Because `nonstop_daemon.py` (`bb0ee8813`) now holds `5–6` Pro `fb_*` slots continuously, `model_continuous` R524 is starved whenever new data arrives. **Concrete test:** Align `supervisor.sh`'s slot cap with the 6-slot Pro ceiling or reserve 1 slot and confirm R524 launches.
4. **Model Researcher `CoS-077` (`FBQ-517` triage) open — MODERATE -> Model Researcher:**
   - Confirm calibration-only prior vs `KILL` for live taker wiring on `FBQ-517` (`SLQ-060` already `NO EDGE`) and update `MASTER_FINDINGS.md`.
5. **Disk & repo hygiene watch — MODERATE -> Backup Bot / Bugs:**
   - `/workspace` is `81%` (`96G/125G`, `23G` avail), driven by active `19G` `sand-host` `data/master.db.box-store-snap-fb15bafe6a767764` (~`65%` without snap); `/` steady at `24%`.
   - `git status --porcelain | wc -l` climbed from `70,653` to `74,831` dirty paths.
   - `research/live_snipe/` legacy placers remain unquarantined (open carry-over).
   - Bugs' `90450757e` (`local_bug_hunt_20261225.md`) flagged `slq058` `KeyError: 'n_days'` and `app.py:1492/1529` handler traceback as report-only; follow through on root cause.

### Per-Bot Quality Audit
- **Strategy Lab** (`7083c395f`, `e2764737d`, `bfb5f5ee2`, `8f5202a44`, `63fa14391`, `91ea489cd`, `4a573f14d`, `b8dd51d90`, `dcf0408b2`): Strong, real, scored work. `Exp 328` (`IDEA-389`) killed `KXNCAAMBTOTAL` 0.05–0.35 opposite-side tail buying (`-19.99%` taker ROI); `Exp 329` (`m=6,330`) killed NFL Hurdle-Gamma alt rungs and audited `CoS-074` (`0/6` pass real-ask bar, 0 live wiring); `Exp 330` (`IDEA-385`) killed NFL high-wind `V-385a/b` and held QB/team-total truncation to prospective shadow only. Routine captures/freezes/grid clean; exact PT timestamps present on all `EXPERIMENT_LOG.md` entries. **Action:** downgrade `FBQ-501/506/508` headers in `MASTER_FINDINGS.md`.
- **Model Researcher** (`42e02b4b1`, `7fb14bf20`, `b3f461b94`): Strong overnight execution. Closed `CoS-074` (all KILL/HOLD, 0 live wiring), executed `CoS-068` (`FBQ-416` demotion), committed `MR-52` Jan–Mar CBB fav-shrink prereg (`PREREG.md` + sha256), and preregistered before scoring + killed `MR-79` (`B-MKT-04` early-listing vs near-tip Kalshi execution). `model_continuous` R524 now blocked on `FREEBUFF_SLOT wait` (`>= 4` vs 6 Pro slots). **Action:** close `CoS-077` (`FBQ-517` triage).
- **Web Research Scout** (`market_scout` `5f75b94ec`, `a86747c10`, `385fb7197`; `edge_scout` `1f0738f66`, `23225b53d`, `711c41412`; `x_research` `d48f9b9a7`, `c485b8aab`): Strong, verified work. `market_scout` fixed `clv_ledger.py` (independently verified `9,640` post-Dec-8 graded rows, `0` blank `slate_date`) and preregistered+scored `Sweep 24 / H32` (NBA & NHL Kalshi game-line FLB & devigged DK/LowVig gap, `n=51,812, 718g`). `edge_scout` ran nightly OOS grading and tennis heavyfav (`255` scored). `x_research` queued `XRES-034`, `XRES-035`, `XRES-LIVE-2136465547822838217`.
- **Ideas** (`ef3f5af97`, `4bebcd4f5`, `feaf338f4`, `756959590`, `88c3cc695`, `1cbb19a61`): Active and strict-validated. Run 194 logged `IDEA-388..391`; queue refills reconciled `FBQ-517..540`, retired killed-premise `FBQ-537/539`, and stocked `FBQ-541..566`. **Action:** do not spawn children off `FBQ-501/506/508/517`.
- **Bet Placer** (0 new commits; no Christmas Eve NBA/NHL slate): Verified last 3 placements in `data/real_kalshi_combos.jsonl` (`D23N_250/500/1000`: `36/36`, `38/38`, `43/43` legs carry `model_p`, `side_ask`, `model_floor`). `23b771fd4` added `--best-effort-fill` (`owner_requested`-only, pytest passed). `research/live_snipe/` legacy placers still unquarantined.
- **Results & Grading** (0 new commits in `research/results_grading/`; `forward_tracker` `e6ece987c`, `0e3c08b03`, `2ad33caf0`): `forward_tracker` logged Dec 25 pre-tip (`+4,937` lines) and ran 2 AM grade twice 6m apart (`02:13` & `02:19 AM PT`, `30,524` graded unchanged). Open: `HOU@PHI` `pick_log` ungraded (`0/592`, `CoS-078`).
- **Dabble Picks** (0 new commits since `8af768128`): Blocked by Cloudflare HTTP `403` (`consecutive_403=6`, 6h backoff); `STATUS.md` current through Dec 24 `10:56 AM PT`, next re-probe scheduled for `8:00 AM PT` today before 9:00 AM PT NBA tip.

### Read-Only Machinery Check (2026-12-25 07:50 AM PT)
- **Disk:** `/` `24%` (`31G/128G`, `98G` avail); `/workspace` `81%` (`96G/125G`, `23G` avail — includes `19G` active `sand-host` `data/master.db.box-store-snap-fb15bafe6a767764`; ~`65%` without snap).
- **RAM / Load:** `12Gi / 15Gi` used (`3.1Gi` avail, `0B` swap); load `10.91, 11.58, 12.18`.
- **`:8787` app (`app.py`):** UP (PID `1426234`, up `1h08m`, `29.2%` CPU, `18.0%` RAM); `curl /` -> `HTTP 200` in `3.72s` (`/health` `404`).
- **Core daemons & loops:** `recorder.run --loop` (PID `139120`, up `14h38m`, `43.4%` CPU, `master.db` mtime `07:49`, `snapshots.db` `07:48`); `research/ops/watchdog.py --loop` (PID `139122`, up `14h38m`; legacy `stall_watchdog` absent); `forever2` retired (no longer using Codex); `model_continuous/supervisor.sh` (PID `2686012`, up `6d15h`, blocked in `FREEBUFF_SLOT wait` for R524); `grader_scheduler.py` (PID `1283607`, up `2h50m`); `data/edge_watch/run_loop.sh` (PID `203805`, up `7d15h`); `ncaab/capture/run_loop.sh` & `forecast_loop.sh` (PIDs `203801/203803`, single instance each, up `7d15h`); `cbb/daily_collect_loop.sh` (PID `2533437`, up `3d7h`); `capture_game_lines.py` (PIDs `414184/414185`, up `11h48m`); `dabble_1q_capture.py` (PID `414186`, up `11h48m`, HTTP 403); `live_game/capture/capture_ingame.py` (PID `901957`, up `7h00m`); `kalshi_refresh_loop.sh` (PID `1257212`, up `7d4h`); `nba_injury_scheduler.py` (PID `411785`, up `11h48m`); `matchup_forward/run_forever.sh` (PID `226397`, up `7d15h`); `nonstop_daemon.py` (PID `1262449`, up `2h58m`, `5` active tmux workers `FBQ-560..563`, `FBQ-529`, `0` orphans); `opencode_daemon.py` (PID `260468`, up `13h13m`, running `SLQ-063`).


## Pass `QA-2026-12-25-1356` — 2026-12-25 01:56 PM PT (commits `966ede07f..be67bf63f`, 54 commits)

### Closed Since Last Pass (`QA-2026-12-25-0750`) — Independently Verified
- **Stale `MASTER_FINDINGS.md` headers (`FBQ-501`, `FBQ-506`, `FBQ-508`, `FBQ-517`, plus Pass 178's `FBQ-561`, `FBQ-569`, `SLQ-061`) — CLOSED (`1eeef1447`):** Verified directly in `research/freebuff_runs/MASTER_FINDINGS.md`: all 7 headers are explicitly downgraded to `NO EDGE / NOT DEPLOYABLE` or `NO EDGE / POLICY NOTE ONLY` (`FBQ-506` L3767, `FBQ-501` L3772, `FBQ-508` L3786, `FBQ-517` L3848, `SLQ-061` L4072, `FBQ-561` L4093, `FBQ-569` L4123).
- **`model_continuous` R524 Freebuff-slot starvation — CLOSED (`a04fa055d`, `2f6434b7e`):** Round 524 (08:14 AM PT, NHL `opp_en_ga`, 0 promotions) and Round 525 (12:08 PM PT, NFL implied YPR Scout #217, 0 promotions) both ran to completion; `supervisor.log` cleanly entered `NO_NEW_DATA` sleep at `12:38:30 PST` (still `0` new real-Kalshi comparisons scored).
- **`/workspace` disk spike (`81%` -> `68%`) — CLOSED:** Active `19G` `box-store-snap` cleared; `/workspace` is `68%` (`81G/125G`, `39G` avail), `/` steady at `24%` (`98G` avail).
- **`BP-63` (`6771c5c19`) receipt schema & auto-logging fix — CLOSED & PYTEST VERIFIED:** Independently ran `pytest -q tests/test_place_combo.py tests/test_place_combo_bp59_logging.py tests/test_preplacement_gate.py tests/test_preplacement_gate_bp59.py` -> `269 passed in 1.06s`.
- **Rui Hachimura OUT pool staleness — CLOSED (`be67bf63f`, 1:58 PM PT):** Slate Planner rebuilt the candidate pool from the 12:45 PM PT forecast (`106` legs, `OKC@MIN` + `DEN@GS` only, Rui OUT & Lyles flagged NO legs removed).

### Priority Findings (How We Win Next Time)
1. **Dec 25 real Kalshi tickets: Wave 1 extreme `under_target` fills (`2.57x–8.41x` on `50x–1000x` cells) & Wave 2 `85/246` `model_p < side_ask` legs + `0/12` `p_cal` logging — HIGH -> Bet Placer / Bugs:**
   - Verified directly in `data/real_kalshi_combos.jsonl` (L1785–1796, `12` tickets, `$17.95` staked at `~$1.50/ticket`):
     - **Wave 1 (`00392a7f5`, `D25_50..D25_1000`, `$7.49` staked):** `5/5` tickets are `under_target=true` by an order of magnitude: `D25_50` `$3.85` (`2.57x` vs `50x`), `D25_100` `$4.87` (`3.25x` vs `100x`), `D25_250` `$6.86` (`4.58x` vs `250x`), `D25_500` `$9.49` (`6.33x` vs `500x`), `D25_1000` `$12.60` (`8.41x` vs `1000x`) on only `8–17` legs.
     - **Wave 2 (`6fcf00f7f`, `D25A_50..D25B_50`, `$10.46` staked):** `85/246` legs (`34.6%`) have `model_p < side_ask` (`D25A_250` `23/47`, `D25C_MAX` `19/35`, `D25A_100` `15/34`, `D25B_100` `15/45`, `D25A_500` `8/36`, `D25B_50` `4/30`, `D25A_50` `1/19`), and `3/7` are `under_target=true` (`D25C_MAX` `11.6x`, `D25A_250` `187x`, `D25A_500` `334x`).
     - **Field logging:** `309/309` legs carry `model_p`, `side_ask`, and `model_floor`, but `0/309` carry `p_cal`, and `fill_multiple` / `fill_over_fair` are `null` on all `12` rows.
     - **Rui Hachimura OUT exposure (`5` Wave 2 tickets):** Placed 10:55–10:59 AM PT before Rui flipped OUT at 12:34 PM PT (`3PTPROT 1+ YES @ 0.88` on `D25A_100`/`D25A_500`; `PTS 25+ NO @ 0.95` on `D25A_250`/`D25B_100`/`D25C_MAX`; DNP settles scalar on Kalshi).
     - **Commit hygiene (`00392a7f5`, `6fcf00f7f`):** Unescaped `$` in double-quoted `git commit -m` corrupted both commit messages.
   - **Concrete test:** Add a minimum-multiple abort in `place_combo.py` so `2.5x–8.4x` combos cannot fill `50x–1000x` cells; log `p_cal` and `fill_over_fair` on every placed ticket; confirm `0` extreme `under_target` fills on the next wave.
2. **`:8787` (`app.py`) restarted ~1:30 PM PT + `server.log` `database is locked` + `CoS-078`/`CoS-083` carry-overs — HIGH -> Issues / Bugs:**
   - `app.py` (PID `2130953`) has uptime `26m33s` (restarted ~1:30 PM PT, replacing PID `1426234`), running at `85.6%` CPU / `19.5%` RAM (`3.20 GiB`); `curl http://localhost:8787/` returned `HTTP 200` in `3.42s`. Box load `8.52 / 13.34 / 17.11`, `4.7 GiB` RAM available, `0B` swap.
   - `server.log` tail shows `sqlite3.OperationalError: database is locked` in `app.py:666` (`slog` -> `sched_log`).
   - `CoS-083` (Bugs stalled `~10h55m` since `90450757e` 03:01 AM PT): `dabble_1q_capture.py` (PID `414186`) UA `403` fix (`User-Agent: Mozilla/5.0`, root-caused by Dabble Picks `182a6d940`) and `app.py` pick-log grader skipping `HOU@PHI` (`0/592`) remain unfixed.
   - `game_lines.db` Dec 18 finals hole and absent `stall_watchdog` remain open.
3. **`FBQ-568` & `XRES-LIVE-2136465547822838217` `DEPLOYABLE FIX` headers pending MR triage (`CoS-084`) + MR stall (`~12h38m`) — MODERATE -> Model Researcher:**
   - `FBQ-568` (L4163 in `MASTER_FINDINGS.md`) reads `Verdict: DEPLOYABLE FIX` with `EDGE=False`, `Holm p<=0.05=0`, `f3_roi_pass=[]` (best F3 taker arm `n=17`, CI `[-19.65%, +23.65%]`) — calibration-only prior at best, not a live taker edge.
   - `XRES-LIVE-2136465547822838217` (L4266) reads `Verdict: DEPLOYABLE FIX` scoped to the research promotion-gate harness (`EDGE=False`, null-replay FWER `99.20% -> 0.90%`, `0/29` candidates `SWITCH`).
   - Model Researcher has `0` direct commits since `b3f461b94` (01:18 AM PT, `~12h38m`), leaving `CoS-080` (calibration misses: `p_cal 0.90–0.95` `-3.4pp`, NFL 7d `-8.9pp`) and `CoS-084` open.
   - **Concrete test:** Triage `FBQ-568` (downgrade header to `NO EDGE / CALIBRATION PRIOR ONLY` if no F3 taker lift) and close `CoS-080`/`CoS-084`.
4. **Dabble Picks `0/16` & `0/32` Leg Provenance rejections (`STALE + NO_CAL_USE`) — MODERATE -> Dabble Picks / Bugs:**
   - `dabble_w2` (`c3800c247`, `0/16`) and `dabble_w3` (`01e1c6c37`, `0/32`, `main_1131+alt_1131`) were 100% rejected for `STALE + NO_CAL_USE` (`0` legs `>=80%`, held for review). Unblocking `dabble_1q_capture.py` UA `403` (`CoS-083`) and wiring calibrated `cal_use` is required before any Dabble slip clears provenance.
5. **Repo dirty-path hygiene (`74,974` dirty paths) & legacy `research/live_snipe/` placers — LOW/MODERATE carry-over -> Bugs.**

### Per-Bot Quality Audit
- **Strategy Lab** (`1eeef1447`, `680266ade`, `0f6cfcffd`, `6baaca9bc`, `19e57aa7f`, `1c821c061`): Strong, real, scored work. Downgraded all 7 stale `DEPLOYABLE FIX` headers (`1eeef1447`); `Exp 331` (`IDEA-398 + V-398a/b`, `m=6,370`, spec sha256 `7757b99a`) scored `n=20,061` NFL + `n=18,076` NBA/NHL Kalshi rungs across the 0.80–0.82 (2c) vs 0.83–0.95 (1c) fee cliff and killed it (`0/22` pass full gate; NBA NO 83–95 `-3.86%` taker ROI); queued `SLQ-064..067`; routine captures/freezes clean with exact PT timestamps.
- **Model Researcher** (`0` direct commits; `model_continuous` R524 `a04fa055d` & R525 `2f6434b7e`): Supervisor unblocked and completed R524 (NHL `opp_en_ga`, 0 promotions) and R525 (NFL implied YPR, 0 promotions), but MR itself is stalled `~12h38m` on `CoS-080` and `CoS-084` (`FBQ-568` + `XRES-LIVE`).
- **Web Research Scout** (`175bf090e` scout #399, `2e0c759a9` market_scout H23 OOS, `d1f170035` X Alpha Scanner, `5e849f748` GitHub Code Scout): Strong, scored work. `market_scout` scored prereg `H23` OOS (`FAIL`, `-2.53pp [-5.68, +0.91]`, kept legs `-1.02%` net ROI); `scout #399` logged NBA halftime 3PT luck vs process (shadow-only, dispositioned by SL `680266ade`); X Alpha queued `XRES-036/037`; GitHub scout queued `GH-022..024` (`GH-022` already completed `NO EDGE` in `4183fb572`).
- **Ideas** (`b177dea8c`, `4fdf7cfc4`, `fcf2c456e`, `5c0ac632a`, `4667e5921`, `ff3887f61`, `5f189cf30`, `c410e0ea7`): Active, responsive to Blindspots Pass 178 (retired `IDEA-394` and `FBQ-582..584`), restored `FBQ-585`/`XRES-037`, and refilled `FBQ-586..609`.
- **Bet Placer** (`00392a7f5`, `6fcf00f7f`, `6771c5c19`): Placed 12 Dec 25 NBA parlays (`$17.95` staked); `BP-63` (`6771c5c19`) fixed receipt schema/backfill (`269` pytest pass). **Material defects:** Wave 1 `5/5` extreme `under_target` (`2.57x–8.41x` on `50x–1000x`), Wave 2 `85/246` legs `model_p < side_ask`, `0/309` `p_cal`, null `fill_over_fair`, corrupted `$` commit messages.
- **Results & Grading** (`43e4adb76`): Clean morning calibration and `5` `leg_grades` v2 rows (L1780–1784; verified L1784 `U_DTJKYJI5D` `order_id=None` / `n_legs_with_model_p=0` is an intentional untracked `kalshi_public_live` row).
- **Dabble Picks** (`182a6d940`, `94a779087`, `6beb3a245`): Strong root-cause diagnosis of Cloudflare UA `403` (`182a6d940`) and disciplined holding of 16-leg slips (`0804`, `1056`, `main_1131`/`alt_1131`) — none placed; `0/16` and `0/32` passed Leg Provenance due to `STALE + NO_CAL_USE`.

### Read-Only Machinery Snapshot (1:57 PM PT)
- **Healthy / running:** `recorder.run --loop` (PID `139120`, up `20h27m`, `722 MB` RSS), `app.py` `:8787` (PID `2130953`, up `26m33s`, `HTTP 200` in `3.42s`, `3.20 GiB` RSS, `85.6%` CPU), `nonstop_daemon.py` (PID `2024799`, `6` active Freebuff workers), `opencode_daemon.py` (`260468`) + `opencode_cron.py` (`263371`), `model_continuous/supervisor.sh` (`2686012`), `grader_scheduler.py` (`1283607`), `capture_game_lines.py` (`414184`, `414185`), `live_game/capture` (`901955`/`901957`, up `12h49m`), `kalshi_refresh_loop.sh` (`1257212`), `edge_watch/run_loop.sh` (`203805`), `ncaab/capture/{run_loop,forecast_loop}.sh` (`203801`, `203803`), `nba_injury_scheduler.py` (`411785`), `nhl_goalie_pretip.py` (`412053`).
- **Degraded / absent:** `app.py` restarted ~1:30 PM PT + `server.log` `database is locked`; `dabble_1q_capture.py` (`414186`) blocked on UA `403`; `stall_watchdog` absent; `forever2` retired (Codex dropped Dec 23 -> Freebuff/OpenCode).
- **Disk & DBs:** `/` `24%` (`98G` avail); `/workspace` `68%` (`39G` avail); `snapshots.db` `3.8G` + WAL `110M` (fresh 13:56); `master.db` `19G` + WAL `8.1K` (fresh 13:56); `game_lines.db` `878M` (fresh 13:54); `git status --porcelain` `74,974` dirty paths.

---

## Pass QA-2026-12-26-0750 — 2026-12-26 07:50 AM PT (commits `be67bf63f..67e974ac8`, 135 commits)

### Summary & Material Findings (Framed Around How We Win Next Time)
1. **[Bet Placer / Data Hygiene — Moderate Confidence, Calibration Contamination Risk]** `BOWL20_SPREAD80` (`006ed1617`) and `BOWL20_ML` (`9af09234e`) were explicit owner-ordered $1 20-leg NCAAF bowl cards (`t2968u/t2969u`, `t2970u`) with clean pre-flight logs, **but** `BOWL20_SPREAD80` copied live Kalshi `side_ask` into `model_p` and `p_cal` (`20/20`) in `data/real_kalshi_combos.jsonl` despite its pre-flight explicitly stating *"No admitted CFB/NCAAF bowl spread model covers these Dec 26–Jan 1 games... Leg probabilities below are live Kalshi side asks, not our model."* Meanwhile `BOWL20_ML` logged `model_floor=0.8` despite 52c–77c legs, `20/20` `model_p < side_ask`, and `fill_over_fair=0.3639` (`<0.50` BP-64 floor) with `allow_under_target=None` / `allow_under_target_reason=None`. **Why this costs money:** Results & Grading aggregates `legs_with_model_fields` and `by_cal_use_band` from `real_kalshi_combos.jsonl`; logging raw Kalshi asks as `model_p`/`p_cal` silently pollutes model calibration buckets. **Fix:** Unmodeled `owner_requested` cards must log `model_p=null`, `p_cal=null`, `model_floor=null`, and populate `allow_under_target=True` + `allow_under_target_reason` whenever BP-64's 0.50 ratio is overridden.
2. **[Strategy Lab — Moderate Confidence, Live Execution Risk]** `SLQ-073_spec.md` (`de967c3c8`, 6:23 AM PT) was committed 3h22m after Claude Architect's `CLA-001_cashout_audit.md` (`d338dc833`, 3:01 AM PT, **NO-GO for live cash-outs**), yet Section 3 Step 4 instructs Bet Placer to route live RFQ cash-outs via `CoS-093A` without referencing CLA-001's three Critical blockers (detached `ce_hold_usd` sale floor, R3 failing PREREG §5.2, non-live kill switch). Additionally, `exp179_v122b_ledger_addendum1.py` still hits `KeyError: 'stake_allin'` on every routine sweep (open since Dec 9) and 8 forward-score scripts timed out (`exp231`, `233`, `238`, `244`, `276`, `281`, `282`, `292`).
3. **[Bugs / Pipeline Defects — High Confidence]** Three verified pipeline defects:
   - **CoS-083(a) re-check (`ae71ca6e9` — PARTIAL PASS / NEW STALL):** Bugs' UA fix cleared Cloudflare 403 and `dabble_1q_capture.py` (PID `2587388`) captured `196–442` rows/cycle into `data/nba_1q/lines/2026-12-25.jsonl` through `2026-12-25 19:24 PT`, **then went completely silent for >12h26m** (0 log lines since `03:23:52Z`, no `data/nba_1q/lines/2026-12-26.jsonl` created, `0.0%` CPU).
   - **Certified daily lists empty (0 rows):** Verified via `research/calibration/2026-12-26.md` (`67e974ac8`): all official `data/lists/*2026-12-25*` files had 0 eligible rows (`alt50_all`: "No fresh Kalshi ladders"; `top50`: 0 frozen legs).
   - **`alt50_nfl` compressed Elo probability bug persists:** `11/44 = 25.0%` hit vs `48.6%` model (`-23.6pp` gap) on `v2-games-frozen:nfl:*:elo` — same compression bug seen Dec 24.
4. **[Issues / Machinery — High Confidence]**
   - `app.py` (`:8787`) suffered another outage (~6:47 AM PT, `aa4fbd9e0`) and restarted at ~6:49–6:57 AM PT (PID `4031062`, up `53m`, `3.02 GiB` RSS, `HTTP 200` in `3.64s`). `CoS-083(b)` (`13a9a2ed5`) appears to have stopped `database is locked` tracebacks in live `data/logs/app.log` (repo-root `server.log` is stale from Dec 15), though `data/logs/app.log` last flushed at `02:42 AM PT` (`BrokenPipeError` + `sasser_nfl: ValueError`).
   - `master.db-wal` grew to `384M` (from `8.1K` yesterday — WAL checkpoint lag), `snapshots.db` grew `+1.0G` in 18h (`3.8G -> 4.8G`). `/workspace` is `68%` (`39G` avail), but spiked transiently to `83%` (`21G` avail) at 7:50 AM PT during a `19G` `sand-host` `master.db.box-store-snap-*` snapshot — leaving only ~20G headroom before host snapshots risk filling `/workspace`.
5. **[Ideas & Web Research Scout Stalls — Verified]**
   - **Ideas** (`58a9387d-f2ad-48c0-a859-c86e9515e453`): stalled ~7h30m since `1aa3e8583` (00:20 AM PT). Verified in `research/freebuff_runs/queue/queue.json`: `AP-2026-12-26-0020` (0 hits), `AP-2026-12-26-0021` (0 hits), and `FBQ-667` hygiene (0 hits) are still missing (`CoS-096(a)`/`097`); `114` items remain `launched` vs `39` `queued`.
   - **Edge Scout / Web Research Scout** (`7444ebd6-784c-4b63-952d-181b174d2d29`): `LEADERBOARD.md` and `OOS_LEDGER.md` untouched since Dec 25 5:27 PM PT (`1fec66647`, ~14h23m); `241a845be` (4:59 AM PT) was only the automated tennis script logging `captured 0, scored 255`.

### Per-Bot Audit (`be67bf63f..67e974ac8`)
- **Strategy Lab** (`a32945886`, `40f124272`, `de967c3c8`, `c8899a5ab`, `5ce873ea0`): High-rigor OOS work — Exp 332 (IDEA-400 *PROT audit, Part B KILLED, `m=6,388`), Exp 333 (IDEA-403 wave ortho, `m=6,408`), Exp 334 (IDEA-402 SGP corr pairs HARD KILL, `m=6,420`), forward captures & `SLQ-076..079`. **Flags:** `SLQ-073_spec.md` omits `CLA-001` NO-GO gate; `exp179` `KeyError: 'stake_allin'` still unfixed; 8 forward-score timeouts.
- **Model Researcher** (`61c00da0c`, `c36961d3a`, `d56dc726f`, `ecef83f60`, `bcbe34aa3`, `8590bf937`, `37c902cf4`, `a7b982734`, `ef7500195`): **Strong pass (0 defects).** Closed yesterday's `CoS-080`/`CoS-084` stalls (`FBQ-568` KILL, `XRES-LIVE` relabeled), delivered `CoS-085C` & `CoS-094` OOS audits, caught `route_proxy_prior` target-game leak in R531, and ran 5 consecutive preregistered walk-forward rounds (R531–R535, all null vs market baseline, 0 false promotions; R536 active).
- **Web Research Scout** (`ec3dc3b33`, `1fec66647`, `b33aa1041`, `e0f7ef08f`, `74b576b00`, `89e69cbec`, `241a845be`, `4e5567939`, `80520184c`): Polymarket sharp-trader forensics (`4e5567939`, `80520184c`) are real, quantified analyses (not yet OOS-scored on Kalshi asks); Scribd (303 docs) & podcast harvesting handed off to Freebuff. **Flag:** Edge Scout `LEADERBOARD.md`/`OOS_LEDGER.md` stale since Dec 25 5:27 PM PT; tennis heavyfav loop logged `captured 0`.
- **Ideas** (`537b0862c`, `84ae68f40`, `2a0529f9b`, `a7221b657`, `92e971400`, `b5761f54a`, `ab01d7bcc`, `1aa3e8583`): Strong queue refills earlier (`IDEA-400..403`, `FBQ-610..702`), **but stalled ~7h30m** with `AP-2026-12-26-0020`, `AP-2026-12-26-0021`, and `FBQ-667` still absent from `queue.json` and `114` stale `launched` rows.
- **Bet Placer** (`3676d0ebd`, `3a41638ee`, `ee0e5e7d3`, `b3fc743c1`, `c696704cb`, `23ea36c20`, `61b1445f1`, `9af09234e`, `006ed1617`, `67a268f21`, `31251795a`, `00ca9e132`): Major guardrail hardening landed (`BP-64`, `CoS-085B/C`, `CoS-086`, `BP-72`, `BP-76` CoS-094, `BP-77`, Slate Planner Dec 26 $5 ladder). **Flag:** Pre-CoS-086 Dec 25 Wave 4 tickets had `9–16` negative-edge legs & `floor=None`, and post-guardrail owner-ordered `BOWL20_SPREAD80`/`BOWL20_ML` polluted `model_p`/`p_cal` with raw Kalshi asks and left `allow_under_target_reason=None` on a `0.3639` fill.
- **Results & Grading** (`8b01d78f4`, `d687aa248`, `994a6671c`, `6766a7833`, `57906ad1d`, `abe6322ad`, `5cc496e01`, `f4827cc34`, `0671e7b05`, `67e974ac8`): **Strong & fresh.** `534/534` tickets graded complete, `0` unfinalized legs, `16,609` legs graded, Dec 25 28-ticket post-mortem + MIA@BOS autopsy complete, and morning calibration `2026-12-26.md` cleanly surfaced the empty certified lists and `alt50_nfl` Elo compression bug.
- **Dabble Picks** (0 commits since `be67bf63f`): Idle since Dec 25 11:32 AM PT (`STATUS.md`); both Dec 25 16-leg slips properly held (`0/32` provenance). Upstream `dabble_1q_capture.py` stalled after 7:24 PM PT Dec 25.

### Read-Only Machinery Snapshot (7:50–7:53 AM PT)
- **Healthy / running:** `recorder.run --loop` (PID `139120`, up `1d13h36m`, `713 MB` RSS, log fresh 07:53), `app.py` `:8787` (PID `4031062`, up `53m`, `HTTP 200` in `3.64s`, `3.02 GiB` RSS), `nonstop_daemon.py` (`3412424`), `opencode_daemon.py` (`2501878`, running `FBQ-704`) + `opencode_cron.py` (`263371`), `model_continuous/supervisor.sh` (`3168378`, running `mc_r536`), `grader_scheduler.py` (`1283607`), `capture_game_lines.py` (`414184`, `414185`, logs fresh 07:51–07:53), `live_game/capture` (`901955`/`901957`), `kalshi_refresh_loop.sh` (`1257212`), `edge_watch/run_loop.sh` (`203805`), `ncaab/capture/{run_loop,forecast_loop}.sh` (`203801`, `203803`), `nba_injury_scheduler.py` (`411785`), `nhl_goalie_pretip.py` (`412053`, log fresh 07:39), `ops_watchdog` (fresh 07:53, `issues: []`), `ensure_running_loop` (fresh 07:53).
- **Degraded / absent:** `app.py` restarted ~6:49 AM PT after 6:47 AM `:8787 DOWN` alert (`data/logs/app.log` last flushed 02:42 AM PT); `dabble_1q_capture.py` (`2587388`) silent >12h26m (last write 2026-12-25 19:24 PT, 0 Dec 26 lines); `stall_watchdog` absent (covered by `ops_watchdog`); `forever2` retired.
- **Disk & DBs:** `/` `24%` (`97G` avail); `/workspace` `68%` (`39G` avail; transient `83%` / `21G` spike at 7:50 AM during 19G `sand-host` `master.db.box-store-snap-*`); `master.db` `19G` + WAL `384M` (checkpoint lag); `snapshots.db` `4.8G` (+1.0G/18h) + WAL `110M`; `game_lines.db` `929M` (fresh 07:46); `git status --porcelain` `74,301` dirty paths.



## QA-2026-12-26-1357 — Dec 26 2026, 1:57–2:10 PM PT (commits `67e974ac8..f5f0b4a06`, 92 commits)

### Material findings (how we win next time)
1. **[Bet Placer / Strategy Lab — high confidence, live money] Afternoon waves W3/W4/W5 (7 tickets, $34.89 all-in) were placed at calibrated EV 0.950–1.010 with 245/249 leg slots carrying cal edge (p_cal − side_ask) < 1pp, and only 67 unique legs across 249 slots (27 legs sit in ≥5 of the 7 tickets).**
   - Verified in `data/real_kalshi_combos.jsonl` combo_fill rows: `D26W3_80_MAX` cev 0.982, `D26W3_85_MAX` 0.959, `D26W4_100X` 0.950, `D26W4_MAX99X` 0.956, `D26_80_50X` 1.010, `D26_85_50X` 1.008, `D26W3_90_MAX` 1.007; all `quote_ev_override=true`, `require_positive_cal_ev=false`, reason = Blaine t3104u (11:16 AM PT, more legs for payout). Model-implied EV sum = −$0.63 on our own (already overconfident, Pass 180: +12.4pp) alt_ladder cal_p, so true EV is worse.
   - Composition: NBA rebounds-NO 124/249 slots (50%), points-NO 42, rebounds-YES 32, threes-YES 20, NHL points-NO 14, assists-NO 17. Max legs per game 9–10 (`D26_80_50X` 10). Joint = independence product (`fair_basis=product_of_live_side_asks`, cal_joint from alt_ladder.cal_prob) — no same-game adjustment.
   - Blaine's waiver covers the EV minimum, not leg reuse. Reusing the same ~27 legs in 5–7 tickets turns 7 "tickets" into one ~$35 bet: one rebounds-under miss kills most of the wave.
   - **Test:** replay W3–W5 pools with a per-leg wave cap (leg in ≤3 tickets) and a per-leg p_cal − ask ≥ 1pp filter; report P(≥1 ticket cashes) and cal EV vs actual placed set, then grade both at final tonight.
2. **[Bugs — high confidence] CoS-099 certified-list fix (`41ebfd89a`) re-check FAIL.** `data/lists/alt50_{all,nba,nfl,nhl}_2026-12-26.md` (built 1:03–1:46 PM PT) all have 0 rows: "calibration registry rejected 50 eligible legs (registry_expired_or_evaluation_not_started: 50; no_operational_certificate_for_exact_selected_policy_scope: 50)". The fix moved the failure from "no fresh ladders" to an expired calibration registry; the certified path still produces nothing, so waves run off un-certified alt_ladder cal_p.
   - **Test:** rebuild `alt50_nba` for 2026-12-26 after renewing/re-evaluating the registry scope and assert ≥1 certified row; add a CI check that fails when every daily alt50 list is empty.
3. **[Issues — moderate] :8787 app restarted again (~1:34 PM PT, PID 755365, up 25m; HTTP 200 in 3.45s)** with `database is locked` back in `data/logs/app.log` (last 3 lines: direct-feeds tick, scheduler-bulk tick, scheduler tick-error). CoS-083(b) lock fix regressed or doesn't cover these paths. `master.db-wal` 819 MB (384 MB at 7:50 AM) — checkpoint lag growing.
4. **[Backup Bot — moderate] /workspace 81% (24 GB free)** at 1:59 PM PT with a 19 GB `sand-host` `data/master.db.box-store-snap-040f9115b0948e5e` (13:55) present; `snapshots.db` 6.2 GB (+1.4 GB since 7:50 AM). Backup Bot's 12:58 log says 63.44% "no-snap" — the snap-time peak is the real headroom number.
5. **[Results & Grading — low/moderate] No grading commit since `67e974ac8` (7:50 AM PT)** though 63 placed leg slots had 10:00 AM / 12:30 PM PT tips (final by now). An intraday leg autopsy of those finals before the 4–7:30 PM waves is the cheapest selection feedback we have.
6. **[Bet Placer / R&G — low] BOWL20_ML / BOWL20_SPREAD80 historical rows still carry raw Kalshi asks as model_p/p_cal** (BP-79 `1e8412d19` is forward-only; no correction row exists, 2 BOWL20 rows both combo_fill). Append a correction row or exclude them from calibration buckets.

### Closed / verified since QA-0750
- SLQ-073 now carries the CLA-001 NO-GO header (`301e93650`).
- exp179 `stake_allin` KeyError fixed (`8b1cad601`); 12:48 PM sweep appended 2 rows to `exp179_v122b_ledger_addendum1.jsonl`.
- Dabble 1Q capture fixed: `data/nba_1q/lines/2026-12-26.jsonl` 6.5 MB, 324–326 rows/cycle, last 1:41 PM PT.
- Ideas AP-2026-12-26-0020/0021/0022 + FBQ-667 hygiene queued (`df22ab5cc`); Edge Scout LEADERBOARD/OOS_LEDGER refreshed (`f33820a1a`, `3a72a28e0`).
- MR-88 (`1e02862a5`) shipped compressed NFL Elo + unders sport-leak fix — verify on tonight's alt50_nfl calibration (not verifiable yet: list is empty, see #2).
- Pass 180 (09:50) already logged alt_ladder cal_p falsification and Guardrail 3 sub-0.85 gap; CoS-101 (`ad7d8655d`) added 60% fill/fair floor — all 22 Dec 26 fills except BOWL20_ML are ≥0.547; afternoon ≥0.845.

### Per-bot
- **Strategy Lab:** real work — Exp 335 (IDEA-405 REJECT), SLQ-080..082 queued, exp179 fixed. No scored test yet of the leg-reuse/concentration the afternoon waves just ran on.
- **Model Researcher:** r537–r541 walk-forward rounds (NFL/NHL props NB count, Dec 24/25 real-ask slices, bivariate copula) — all null, 0 false promotions; MR-88/89 shipped. Clean.
- **Web Research Scout:** scout #400 (KenPom player experience vs NCAAB closing spreads, `1a7a3a827`) → null disposition; podcast miner (`cd7e4f82f`). NCAAB: 0 NCAAB legs placed Dec 26; no new NCAAB factor scored against Kalshi asks this window.
- **Ideas:** stall cleared; P1 live-loss autopsy briefs queued (`50466a879`).
- **Bet Placer:** 7 waves recorded; every leg carries model_p, side_ask, model_floor (0 nulls, 0 model_p<ask on Dec 26 slate-dated fills except BOWL20_ML). See finding 1.
- **Results & Grading:** idle 6h; see finding 5.
- **Dabble Picks:** resumed — Dec 25 paper-graded, Dec 26 slip held (`51733de8d`, CoS-102 recheck).

### Machinery (1:59 PM PT, read-only)
Running: recorder (139120, 1d19h), app.py (755365, restarted ~1:34 PM), ops watchdog (139122, issues: []), grader_scheduler (1283607), model_continuous supervisor (3168378, round_541), edge_watch run_loop (203805), ncaab capture/forecast loops (203801/203803), kalshi_refresh_loop (1257212), live_game capture (901955/901957), capture_game_lines (414184/414185, log 13:55), dabble_1q_capture (444192), nonstop_daemon, opencode_daemon/cron, Claude parallel workers 2–5 + zero_idle_watchdog. stall_watchdog and forever2 absent (retired / covered by ops_watchdog). Disk / 28%, /workspace 81%.


## QA-2026-12-27-1350 — Dec 27 2026, 1:50–2:05 PM PT (commits `f5f0b4a06..803867e53`, 153 commits)

Note: no QA-0750 entry was written this morning (routine fired 7:52 AM PT; no QUALITY_AUDIT/AUDIT_STATE commit). This pass covers Dec 26 2:00 PM → Dec 27 1:49 PM PT.

### Material findings (how we win next time)
1. **[Bet Placer / Grok Bot — high confidence, live money] Dec 27 23 tickets ($68.73 all-in) were placed by `research/live_snipe/fast_parlay_placer.py` (GB-150) with a stake-weighted fill/fair of 0.51: ask-implied EV $35.18 on $68.73.** Re-derived from the 23 `D27_*` combo_fill rows in `data/real_kalshi_combos.jsonl` (sum all_in×fill_to_fair).
   - 1000X rungs got 1.3–2.3% of fair (`D27_PROT_A_1000X` ftf 0.0128, `B_1000X` 0.0145, `C90_1000X` 0.0232); 500X 0.06–0.33. These are 68–129-leg tickets where the RFQ haircut eats nearly all of the payout. Only NBA_NO90 100X/250X/500X (ftf 0.99–1.02) were fair fills.
   - PROT family (15 tickets, $41.76): ask-implied EV $17.33 (−58%). NBA_NO90/YES90 (8 tickets, $26.97): $17.85 (−34%).
   - BP-64 floor (fill/fair ≥ 0.60 / 0.50) fired as `placement_audit_flags` only; owner_requested cards bypass it. "Blaine wants the ladder" covers the payout target, not paying 40–75x over fair. Fix: cap legs per rung at the point where fill/fair drops below 0.5 (SLQ-086 RFQ haircut curve is exactly this — score it on today's 23 quotes).
   - **Test:** for each of the 23 tickets, report n_legs vs fill_to_fair; fit the haircut curve; replay the ladder with the max legs where ftf ≥ 0.5 and report the payout multiple actually reachable. Grade both sets at final tonight.
2. **[Bugs — high confidence] fast_parlay_placer receipts drop the leg-provenance standard.** `model_floor` is null on 1,689/1,689 Dec 27 leg slots (`grep model_floor research/live_snipe/fast_parlay_placer.py` = 0 hits); `model_p` null on 498 slots (NBA_NO90_1000X 60/88); `cal_joint` null on all 23; `model_p < side_ask` on 868 slots. On Dec 26 the old path had 0 nulls. Placed legs must carry model_p, side_ask, model_floor.
   - Likely contributor (hunch, verify): `data/logs/app.log` has 523 `projection abstain ... projection outside 24h freshness window` lines, including tonight's NBA players (Towns, Alvarado, Bailey, Nance) — stale projections → null model_p.
   - **Test:** dry-run fast_parlay_placer on today's pool; assert every leg has non-null model_p/side_ask/model_floor and the ticket has cal_joint, else refuse (fail closed). Check projection freshness for the 12/27 NBA slate.
3. **[Bet Placer / Bugs — high] LPS-1 wave shared-leg cap (≤2 tickets unless model_p − side_ask ≥ 5pp, `c3203d137`) did not hold on any Dec 27 wave.** Legs in >2 tickets of their own wave: PROT_A 42/130, PROT_B 41/167, C90 77/137, NBA_NO90 54/113, NBA_YES90 94/133 — 308 over cap, only 2 with edge ≥ 5pp. 125 legs sit in ≥5 of the 23 tickets. Nested rungs make 23 tickets ≈ 5 bets.
   - **Test:** run `build_wave` on the Dec 27 pools with the owner_requested flag set and assert the shared cap is enforced; if the owner path skips it, make the cap survive owner requests (it's a correlation control, not a stake/payout choice).
4. **[Grok Bot — moderate, process] Live placement after the research-only override.** `703efa321` (12:36 PM PT) put "HARD OVERRIDE: RESEARCH ONLY. Do NOT place live Kalshi bets" in CLAUDE.md and `CLAUDE_HANDOFF_DEC27_TO_DEC29.md` (12:50 PM) repeats it; the 8 NBA_NO90/YES90 tickets ($26.97) were placed 1:39–1:45 PM PT with `owner_requested=True`. Not verified here whether Blaine re-authorized after 12:36. Reconcile: either log the authorization quote in the receipts or the override text is wrong for the Claude twin.
5. **[Issues / Backup Bot — moderate] DB growth and :8787 restarts.** `master.db-wal` 1.38 GB (819 MB at 2 PM yesterday, 384 MB at 7:50 AM yesterday) — checkpoint not keeping up. `snapshots.db` 9.15 GB (+2.95 GB in 24h). `/workspace` 81% (23 GB free). app.py restarted again (~1:32 PM PT, PID 3751141, up 19m, HTTP 200 in 4.07s); recorder restarted ~10 PM Dec 26 (PID 1858472).
6. **[Results & Grading — low/moderate] No grading commit since `65471428c` (Dec 26 11:12 PM PT, ~14.5h).** Dec 26 tickets are graded; today's 15 PROT tickets have 12:30 PM+ tips, so this flags at the next pass if no intraday autopsy of the first finals lands before the evening slate.

### Carried from QA-2026-12-26-1357
- CoS-099 certified alt50 lists empty (registry expired): not re-checked this pass (no new alt50 commit found in range); remains open for Bugs.
- BOWL20 historical model_p rows: no correction row seen; open.
- PROT fair-price scalar graded void (BLINDSPOTS Dec 26): today's PROT tickets will exercise it; R&G should grade fair-price resolutions as fractional, not void.

### Per-bot
- **Strategy Lab:** 2 commits (SLQ-086..088 queued 9:18 PM Dec 26, incl. the empirical 2–8 leg RFQ haircut curve). Nothing Dec 27. The haircut curve is the right test, but it stops at 8 legs while live tickets run 38–129 legs — extend it to the live leg range.
- **Model Researcher:** Rounds 548–562 (14 rounds), all preregistered walk-forward, all null, 0 promotions; Round 555 = first real-ask GH-010 NCAAB score (Dec 18–23 slices, within the ≤Dec 26 holdout lock). Real and scored against asks. Multiple-testing load keeps growing (3 null looks/round), so any future pass needs t ≥ 3 per the Dec 27 mandate. Clean.
- **Web Research Scout:** GH code scout (GH-028..030), discovery DISC-009/010, tennis heavyfav captured 1/scored 256. NCAAB: no new NCAAB factor scored against Kalshi asks outside MR Round 555.
- **Ideas:** idea-tree growth pass (`aa8c5e097`); coaching proxy audits 12:20 AM / 4:11 AM / 12:15 PM. No stall.
- **Bet Placer:** see findings 1–4. 23 tickets via fast_parlay_placer; slate planner 1:49 PM logs grid 0/20 and "off-grid owner-requested fills".
- **Results & Grading:** Dec 26 evening settled + loss autopsy (`503803c99`, CoS-105), D26_80_250X re-grade. Idle since 11:12 PM.
- **Dabble Picks:** 10 dabble-tagged commits; dabble_1q_capture running (log 13:35).

### Focus areas
- High-price legs: Dec 27 tickets are almost entirely 85–95c legs. Per Pass 180 / 8f4eca52f / sweep17, the market ask at 85–95c is already rich; today's tickets add a ~49% RFQ haircut on top. The Dec 27 mandate (win on 85%+ legs) cannot be tested while every ticket stacks 40+ such legs; singles/small combos at fair are the only clean measurement.
- Factor coefficients: MR rounds 556–562 tested blowout-script, workload/return, threes shot-luck, defensive matchup, coaching-rest, officiating, size-mismatch/travel — each alone, walk-forward, against closing no-vig props. All null. Not yet scored against Kalshi asks individually (closing no-vig ≠ Kalshi ask).

### Machinery (1:51–1:53 PM PT, read-only)
Running: recorder (1858472, up 15h55m, log 13:51), app.py (3751141, up 19m, HTTP 200 4.07s; app.log has 523 projection-staleness abstains), ops watchdog (139122), grader_scheduler (1283607), model_continuous supervisor (3168378), edge_watch run_loop (203805), ncaab capture/forecast (203801/203803), kalshi_refresh_loop (1257212) + kalshi_capture, live_game capture (901955/901957), capture_game_lines (414184/414185, log 13:50), dabble_1q_capture (444192), nonstop_daemon (1987014), opencode_daemon/cron, zero_idle_watchdog, agent37 watchdogs, ensure_running_loop. nhl_goalie_pretip log fresh 13:51. stall_watchdog and forever2 absent (retired / covered by ops_watchdog). Disk / 33%, /workspace 81%. Grok Bot routines paused until Tue Dec 29 7:37 PM PT per handoff doc.


## QA-2026-12-28-0759 — Dec 28 2026, 7:59–8:20 AM PT (commits `bf0cf5a71..e701c3c25`, 51 commits)

Covers Dec 27 1:52 PM → Dec 28 7:44 AM PT. All numbers re-derived from `data/real_kalshi_combos.jsonl` (2,294 lines) with my own scripts. I did not copy them from bot reports.

### Material findings (how we win next time)
1. **[Bet Placer / Grok Bot / Bugs — high confidence, live money] The 10 D28 tickets ($49.57 all-in, 4:32 and 6:43 AM PT, fast_parlay_placer) repeat every Dec 27 defect, and none of the three QA-1350 / pass-182 fixes were applied.** `git log -- research/live_snipe/fast_parlay_placer.py` shows no commit since `c3203d137` (Dec 26 8:48 PM).
   - **PROT YES under-hit, re-derived on n=1,058 deduped graded legs** (72 games): hit 0.839 vs ask 0.890, −5.0 pp, game-clustered z −3.57. By ask bucket: 0.80 −8.1 pp (n151), 0.85 −6.6 pp (n298), 0.90 −3.9 pp (n385), **0.95+ +1.4 pp (n171, hit 0.982 vs 0.968)**. Non-PROT legs at ≥0.85 are fair (YES +0.0 pp n1,580; NO +0.7 pp n3,264).
   - D28 has 458 PROT YES slots out of 597 total, and **333 of them sit below the 0.95 ask**.
   - Re-scored with empirical bucket rates, D28 E[return] is **$4.43 on $49.57**: OPEN $2.76 on $24.76, CONV $1.67 on $24.81. The ask-product basis says $33.35, so about $29 of the expected return is phantom. This assumes independent legs, so treat it as roughly a lower bound. The marginal bias still dominates.
   - On the original QA-1350 / pass-182 items, provenance is still broken. `model_floor` is null on 597/597 slots. `model_p` is null on 139. `model_p < side_ask` on 353 of the 458 slots that have a model_p. `cal_joint` is null on all 10 tickets.
   - Shared legs: D28_OPEN has 99 of 112 unique legs in more than 2 of its 5 tickets, so LPS-1's ≤2 cap is still not enforced.
   - Pre-flight returned `BLOCK` on all 10 and was overridden on all 10. Dec 27 was the same: 28/29 blocked_override.
   - Fill quality: OPEN_500X fill/fair 0.113 (posted 1,312x, filled 159x); CONV_250X 0.438; OPEN_1000X 0.372.
   - **Do not read Dec 27 +$432 as validation.** It came from 2 cash-outs: D27_NBA_YES90_250X and _100X, with 66 and 63 PROT YES legs, all hit. Rolling 7d is +$15.18 on $508.14 (n163, 2 won), and 30d is −$197.25. One right-tail day doesn't overturn a −5 pp marginal bias at z −3.6.
   - **Win-next-time rule:** take PROT YES legs only at ask ≥0.95, or price each one at its bucket's empirical rate and fail closed when a ticket's empirical EV/$ < 1.0. Below 0.95, use non-PROT YES/NO legs at the same ask, which grade fair.
   - **Test:** re-run the D28 build with (a) PROT YES restricted to ask ≥0.95 and (b) bucket-haircut fair. Report legs reachable per rung, fill/fair, and empirical EV/$. Grade both against tonight's finals and compare to the 10 placed tickets.
2. **[Results & Grading — moderate, process]** `research/calibration/2026-12-28.md` has no PROT YES hit-minus-ask by bucket (0 "prot" mentions), so pass-182 test #3 isn't being tracked. Add the per-slate bucket table and a sensitivity row that scores fair-price voids as misses.
   - The cash-out timing ($1,003.95 left on the table, 7:23 PM cash-out vs 8:50 PM YES settle) has no fair-at-cashout comparison. Compute the remaining-leg ask product at cash-out time against the bid taken.
3. **[Strategy Lab / Bet Placer — moderate]** The H33 shared-leg prereg (`research/market_scout/prereg_2026-12-27_H33_shared_leg_wave_cap.md`) won't score until Jan 11. The ≤2-ticket cap is already a hard rule (LPS-1 `c3203d137`) and is being violated. H33 can measure the effect, but it must not delay enforcement.

### Per-bot
- **Model Researcher / model_continuous:** Rounds 563–578 are all NBA, all null or worse, 0 promotions. They are real walk-forwards with game-cluster bootstraps, so not an idle loop.
  - None of them did pass-182 test #1 (the `prot_yes_cal` isotonic haircut), which is the single highest-money calibration item open. Queue it next.
  - R577: FBQ-029 NBA harm replicated (ΔBrier +0.0011, Holm p 0.009). It is not in the placer code (`rg FBQ-029` returns 0 hits in fast_parlay_placer, preplacement_gate and place_combo), so it is correct that it isn't deployed.
- **Results & Grading:** Strong. Cash reconciles to the cent (<redacted>). Leg grades are 604/604 complete. The +$25 on ex0 is flagged and correctly left out of the ledger until it's sourced. See the gap in finding 2.
- **Bet Placer:** BP-90 same-side game-line stacking guard (`a850a4dd1`) added with tests. Not exercised: the D28 tickets went through fast_parlay_placer, and every BLOCK was overridden anyway.
- **Strategy Lab / Web Research Scout / Ideas:** GH-029 quote-age study, the H33 prereg and the coaching proxy audits are present. No new scored-vs-ask result.
- **NCAAB:** Only the nightly_deep CBB transfer prereg (`9d22ae323`), still unscored. No NCAAB legs in D28. The `research/ncaab/pyloop` supervisor restarted at about 7:24 AM PT and is writing (08:00). The 90c+ NCAAB items (overs 65% vs 85% ask; game lines −1.85% after fees) didn't come up because there were no CBB placements.
- **Dabble Picks:** No commits this window. `dabble_1q_capture.log` is fresh (07:52).

### Machinery (read-only)
- **Disk:** /workspace 95% (6.8 GB free). ops_watchdog alerts "<15 GB" every minute.
  - Main cause: a transient 20 GB `data/master.db.box-store-snap-fc1af083f18a6755`, created at 7:56 AM PT, separate inode. It's the box storage layer's file and protected, so I didn't touch it.
  - If it doesn't clear, the recorder and DB WAL writes are at risk. Routed to Backup Bot / Issues.
- **Running:**
  - recorder.run (1858472, log 08:01) and app.py on :8787 (1032118, HTTP 200 in 5.24 s, up 3h05m)
  - ops watchdog (139122) and grader_scheduler (1283607)
  - model_continuous supervisor (3168378, Freebuff mc_r579 running), edge_watch (203805) and ncaab capture/forecast (203801/203803)
  - capture_game_lines ×2 (CBB plus general, distinct), live_game capture (901957) and dabble_1q_capture (444192)
  - ensure_running_loop (rc=0 every 5 min) and the zero_idle and agent37 watchdogs
- **Absent:** stall_watchdog (same as prior passes; ops_watchdog covers it). forever2 is retired (Codex dropped Dec 23).
- **DB mtimes:** master.db-wal 246 MB (down from 1.38 GB yesterday) and snapshots.db 10.4 GB, both fresh at 08:01.


## QA-2026-12-29-0750 — Dec 29 2026, 7:50–8:05 AM PT (commits `4a7d92fcf..937c3e784`, 65 commits)

Covers Dec 28 8:03 AM → Dec 29 7:45 AM PT. Numbers re-derived with `research/blindspots/2026-12-29_qa_prot_fill_rederive.py` from `data/real_kalshi_combos.jsonl` (2,492 lines). Note: the Dec 28 1:58 PM PT routine fire left no QA entry; pass 183 (ed33633bc/e86d1bee0) covered that window.

### Material findings (how we win next time)
1. **[Bet Placer / Bugs — high confidence, live money] Dec 28: 31 fills, $150.09 staked, 1W/30L, −$148.13 (matches R&G 937c3e784). All 30 D28-tagged tickets lost; the one win is an untracked Dec 27 ticket.** The legs were not the problem on Dec 28: unique graded D28 legs hit at their ask (PROT YES <0.95 +2.3 pp n115, non-PROT ≥0.85 −0.1 pp n84). The money went at the fill: 30 settled tickets carry fill_to_fair, median **0.38**, 19/30 below 0.5. Ask-product fair value of the $149.09 was **$63.54; $85.55 (57%) was given up at the RFQ before a single leg played.** At ~63 legs/ticket (1,885 slots / 30) true joint win prob is ~0.1%, so a ticket bought at 0.38 fill/fair is an expected −62% bet no matter the outcome.
   - **BP-92 (f997903f1) does not fix this.** `scripts/requote_loop.py` docstring: "There is no quote-rejection floor here: the loop always returns the best quote." Early-accept at 0.85, otherwise take the best of 3 rounds however bad — fail-open. `--leg-policy` defaults to `legacy` (1d66fac45); refusing BLOCK rungs is still opt-in ("live: also refuse rungs whose pre-bet audit verdict is BLOCK").
   - Pre-bet verdict BLOCK on **30/30** D28 fills (31st: skipped_no_receipt); all placed. Dec 27 28/29, Dec 28 AM 10/10 — three days running.
   - `builder_model_floor` null on 30/30 D28 tickets; model_p null on 750/1,885 slots; model_p < side_ask on 862. leg_provenance w1/w2: 0/868 allowed (all STALE).
   - **Win-next-time rule:** fail closed when the best requote is below fill/fair 0.70 (skip the rung, don't take the best of bad), make BLOCK-refusal the default, not a flag.
   - **Test:** replay Dec 27–28 receipts through requote_loop with a 0.70 reject floor; report rungs placed, $ staked, and stake×fill/fair kept vs given up. Expected on Dec 28: ~11 of 30 rungs survive, ~$85 of give-up avoided.
2. **[Model Researcher — moderate] PROT YES bias holds but is concentrated below 0.90.** Pooled n=1,200 deduped (77 games): −4.4 pp, z −3.34 (was −5.0 pp n1,058). By bucket: <0.80 −12.2 pp, 0.80 −7.1, **0.85 −6.5 (z −3.0)**, 0.90 −2.7 (z −1.5), **0.95+ +0.1**. Dec 28 alone graded fair (+2.3 pp, 5 games only). `prot_yes_cal` isotonic haircut still not started (0 files). **Test:** fit isotonic PROT YES haircut on slates ≤Dec 26, score Dec 27–29 out-of-sample; report Brier vs raw ask.
3. **[Results & Grading — moderate, repeat]** `research/calibration/2026-12-29.md` and `_tables.md` still have 0 PROT mentions (QA-0759 finding 2 unaddressed). Loss autopsy for Dec 28 lives only in `slate_plans/2026-12-29_dec28_autopsy.csv`; LESSONS rows still missing per coaching log. **Test:** add per-slate PROT YES hit−ask by bucket plus a fill/fair-given-up row ($ stake×(1−f2f)) to the daily calibration report.

### Per-bot
- **Model Researcher / model_continuous:** Rounds 579–592, all preregistered walk-forward, all null, 0 promotions; R589/R591 real-ask shadow on fresh NCAAB slices. Real work, scored against asks. Still no prot_yes_cal.
- **Strategy Lab / Slate Planner:** Dec 29 plan + Dec 28 autopsy + leg policy v2 patch (ce9a1ff77). Policy v2 is analysis-only/opt-in and unvalidated — fine to not deploy, but it doesn't touch the fill problem.
- **Web Research Scout / Ideas:** GH-031..033, DISC-011/012, ideas run 199, tennis heavyfav (scored 262). No new NCAAB factor scored against Kalshi asks.
- **Bet Placer:** BP-91 cash-out leg-ask logging (b7b2b1a57) is good and closes the QA-0759 cash-out timing gap. BP-92 see finding 1. Execution audit (9c58ab42a) independently found 20/20 PM+EVE placed despite BLOCK, median fill/fair 0.277 — agrees with my numbers.
- **Results & Grading:** cash <redacted> reconciles with 937c3e784 ledger; 8 evening checks, prompt. Gap in finding 3.
- **Dabble Picks:** slip 1521 held (614a3a9bb); dabble_1q_capture running.
- **NCAAB:** no NCAAB placements Dec 28; R585/R589/R591 college walk-forwards null. Focus-area 90c+ NCAAB items not exercised.
- **Factor coefficients:** FBQ-916 (NHL SOG suppression), FBQ-918 (NHL B2B unders), FBQ-900 — all NO EDGE vs closing; none scored individually vs Kalshi asks.

### Machinery (7:52–7:56 AM PT, read-only)
- Running: recorder (1858472, up 2d), ops watchdog (139122), grader_scheduler (1283607), model_continuous supervisor (3168378, r592), edge_watch + ncaab capture/forecast, kalshi_refresh_loop, capture_game_lines ×2, live_game capture, dabble_1q_capture, ncaab pyloop + fleet/lane/daily_grading/llm_routine_dispatcher supervisors (all restarted ~2:15 PM Dec 28), nonstop/opencode daemons, ensure_running_loop, zero_idle + agent37 watchdogs.
- :8787 app.py restarted at ~7:50 AM PT (pid 3468843); first curl timed out at 20 s during startup, then 200 in 8.8 s / 6.3 s. Watch for restart churn (was pid 1032118 up 3 h yesterday).
- stall_watchdog absent (covered by ops_watchdog); forever2 retired.
- Disk: /workspace 85% (19 GB free), down from 95% after Backup Bot offload_20261228T2014 (verified archive). master.db 21.5 GB, WAL 81 MB, snapshots.db 11.6 GB, all fresh 07:45–07:50.

## QA-2026-12-30-0757 — Dec 30 2026, 7:57–8:15 AM PT (commits `937c3e784..737d25605`, 136 commits)

Covers Dec 29 7:45 AM → Dec 30 7:55 AM PT. The Dec 29 1:59 PM PT fire left no QA entry; Pass 185 (`112b2d8a7`) covered that window. Re-derived with `research/blindspots/2026-12-30_qa_d29_rederive.py` and `2026-12-30_qa_d30_overlap.py` from `data/real_kalshi_combos.jsonl` (2,809 lines).

### Material findings (how we win next time)
1. **[Bugs / Bet Placer — high confidence on facts, live money today] The mandatory model gate passes legs whose own recorded model_p is below the ask, because it swaps in a different, higher probability and the GB-211 recalibration does nothing on those legs.**
   - D30_AM_50X/100X/250X (17 legs each): **8/17 legs have leg model_p < side_ask**. D30_AM_500X: 3/4. D30_AM_1000X: 4/5.
   - Example, D30_AM_1000X Golden State over 94.5 YES: ask 0.90, leg model_p 0.879, best_p 0.834, but gate model_p **0.9308**. Same pattern for Phoenix over 97.5 (0.893 / 0.850 → gate 0.926) and Chicago over 93.5 (0.884 / 0.862 → gate 0.913).
   - 7 of the 8 sub-ask legs on the 17-leg tickets have raw_model_p null, and on all 7 **recal_p == gate model_p**. The forward curve never tightened them. "Can only tighten" in practice means "inactive where we have no curve."
   - Cause, from reading `research/live_snipe/mandatory_model_gate.py` L454–486: live_override, then game_line_model, then lookup replace the leg's model_p. The ≥ask and ≥ask+fee checks run on the replacement, not on the builder's value.
   - $12.49 is open on these 5 tickets, and the 3:25 PM PT ladder uses the same path.
   - **Win-next-time rule:** require min(builder cal_p, gate model_p) ≥ side_ask + fee. When the market has no forward curve, fail closed or apply the pooled curve. Don't pass through untightened.
   - **Test:** replay the five D30 AM receipts through gate_legs with that rule and report legs kept per ticket. Expect about 8/17 cut on the long tickets and 3–4 cut on the short ones. Then grade the cut legs against tonight's finals.
2. **[Model Researcher / Bugs — moderate, leak suspect] GB-209 promoted `ncaab_ml_ens_v1` live (MB_PROMOTED_MAINLINE_GATE default ON) on "beats market LL by −0.01414" (0.511 vs ~0.525, n=13,738). Its accuracy is identical to the market's (73.4% vs 73.4%).**
   - An LL gain that size against a full-season NCAAB moneyline market, with zero accuracy gain, is a look-ahead or non-de-vigged-comparator signature. It is not an edge.
   - The +3,705 "pregame steam/sharp" features are the prime suspect.
   - The promotion was never scored against Kalshi asks. Tonight's dry run passes the same 118/530 legs flag ON or OFF, so the risk today is low. It becomes live risk as soon as it decides a leg.
   - **Test:** (a) assert every steam/sharp feature timestamp is before tip − 5 min. (b) Recompute the market LL from de-vigged closing probabilities. (c) Score on Dec 2026 prospective NCAAB ML legs against the Kalshi side ask. Keep it promoted only if it beats the ask after fees.
3. **[Strategy Lab / Bet Placer — moderate] Rung collapse and shared-game concentration.**
   - D30 AM: the 87% floor plus the 0.95 cap plus the gate leave about 17 legs. The 50x/100x/250x rungs filled at **4.76x / 4.22x / 4.25x** and share 11–14 of 17 legs. The 500x/1000x retries filled at 1.46x / 1.63x. Twelve legs sit on ≥3 tickets.
   - Dec 29: a single game, Princeton–Saint Mary's total NO (strikes 168.5–178.5), killed **all 10 LIVE/LIVE80 tickets ($22.48)**.
   - Reuse across tiers is Blaine's rule, but same-game strike ladders aren't diversification.
   - **Win-next-time rule:** when a rung's target is unreachable, merge near-duplicate rungs (Jaccard > 0.6) into one ticket instead of three. Allow at most 1 strike per game total across the LIVE ladder.
   - **Test:** re-build the D29 LIVE and D30 AM ladders with the one-strike-per-game cap plus the merge. Report distinct-game exposure and the Dec 29 counterfactual P&L.
4. **[Bugs — moderate, repeat of Pass 185] Dec 29 used 9 one-off placer scripts** (dec29_pm, dec29_nbanhl, dec29_live, dec29_live80/runlive, place_alt90, place_90floor, place_locks75, dec29_retry/quote, fast_parlay_placer).
   - model_p coverage: RINSER/RETRY 0/~1,000 slots, PM 4–7/42–81, NBANHL 12–17/54–95.
   - **fill_to_fair is missing on 27/51 D29 fills** (every PM/NBANHL/LIVE/LIVE80 fill), so execution loss can't be audited for half the day.
   - model_floor is still 0 on the fast_parlay_placer path (D29_OPEN, D30_AM).
   - **Test:** any combo_fill without fill_to_fair, or without model_p on every leg, fails a nightly check that reports to Bugs.

### Per-bot
- **Results & Grading:** Strong. Dec 29 is 1W/35L, −$148.9960, and cash of <redacted> reconciles (339.6225 − 142.5793 + 5.9378).
  - Legs: 668/757 hit, 89.9% priced → 88.3% actual (−1.6 pp, n752, z ≈ −1.45 unclustered). Over about 50 legs, −1.6 pp per leg is about a 60% haircut on ticket win probability. Long tickets at ~0.90 asks have no edge to compound.
  - The PROT bucket table is still absent (third pass), but PROT is now about 1 leg per ticket, so I'm dropping it. An execution f2f line was added.
- **Model Researcher / model_continuous:** Rounds 593–607 are real preregistered walk-forwards and real-ask shadows, all null, 0 promotions. This is real work, not an idle loop.
- **Strategy Lab / GB-206:** Wired max_ask 0.95 LIVE on holdout lifts of +1.40/+0.67/+3.93 pp, but the p column reads 0.076/0.186/0.203 and q 0.18–0.24. That's a non-significant promotion. It's low risk because it only tightens, but call it what it is. GB-208 raised the ladder floor to 87%.
- **Web Research Scout / Ideas:** GH-034..036 (NO EDGE), DISC-013..015, ideas run 200, and the strategy idea graph. No NCAAB factor scored against Kalshi asks.
- **Bet Placer:** The OPEN_RETRY_FOLLOWUP (737d25605) correctly diagnosed the retry dropping reused NO legs (leg_policy_v2 screen L342). Its fix must not reopen finding 1.
- **Dabble Picks:** 16-leg slip enforcement (9f3754a5f). Capture loop is running.
- **NCAAB:** The Dec 29 RINSER CBB one-offs filled at f2f 0.0335 / 0.27 / 0.33 ($11.0 staked). That's the best-effort rule working as written. NCAAB legs in D30 AM are 6/17, mostly spread NO at 0.88–0.92. CBB positional-matchup nightly_deep produced no promotion. The 90c+ NCAAB overs item wasn't exercised (no YES totals).
- **Factor coefficients:** FBQ-963 (NHL physicality) is INCONCLUSIVE and FBQ-951/956 are NO EDGE. None was scored alone against Kalshi asks.

### Machinery (7:58 AM PT, read-only)
- **Running:**
  - recorder (1736775, restarted ~3:09 AM PT) and app.py :8787 (2311754, restarted ~7:27 AM PT; second morning restart in a row; 200 in 5.7 s / 5.3 s)
  - grader_scheduler (1283607, up 4d14h), model_continuous supervisor (3168378, log 07:45), edge_watch, ncaab capture/forecast/pyloop, kalshi_refresh_loop, capture_game_lines ×2, live_game capture, dabble_1q_capture
  - ops watchdog, fleet_supervisor, fleet_uptime_watchdog, lane_refill_watchdog, gb200_supervisor, daily_grading supervisor, llm_routine_dispatcher, ensure_running_loop, zero_idle, agent37 watchdogs
  - new: kalshi_readonly_listener (KMS-15), injury_snapshot_loop, news_latency_shadow, memory_service
- **Load:** 16.5, driven by 5 freebuff workers at ~20% CPU each.
- **Absent:** stall_watchdog (unchanged; ops_watchdog covers it). forever2 is retired.
- **Disk:** /workspace 83% (21 GB free). master.db 22.0 GB, WAL 170 MB (07:58), snapshots.db 13.6 GB (07:55, up from 11.6 GB yesterday). Routine; Backup Bot is offloading (0414 run).


## QA-2026-12-30-1354 — Dec 30 2026, 1:54–2:05 PM PT (commits `737d25605..629565fdf`, 48 commits)

Covers Dec 30 7:55 AM → 1:48 PM PT. Re-derived from the last 40 rows of `data/real_kalshi_combos.jsonl` (2,823 lines, mtime 10:42 AM PT) and `git diff 737d25605 HEAD -- research/live_snipe/mandatory_model_gate.py`.

### Material findings (how we win next time)
1. **[Bugs / Bet Placer — high confidence, repeat of QA-0757 #1, worse] The gate still passes legs whose builder model_p is below side_ask, and GB-214 multiplied them.**
   - The gate diff since 737d25605 only lowers DEFAULT_FLOOR 0.87→0.85 (GB-212) and rejects non-model sources (GB-214). The replacement-model_p path (L454–486) is unchanged. The min(builder, gate) ≥ ask + fee rule was not built.
   - All 19 D30 tickets ($49.97 staked) carry model_p on every leg, but **186 leg slots have model_p < side_ask** (median shortfall 0.007, so every one is below ask + fee). model_floor is null on all 19.
   - Sub-ask counts per ticket: AM 8/17 (×3), 3/4, 4/5; RERUN 10/21–22 (×5); MAX 9–10/20–21 (×5); **GB214_LIVE_500X 16/22, GB214_LIVE_1000X 15/26, TRUEMAX_1000X 19/31**.
   - "1000X takes every qualifying leg" (2f41eb0f12/9adc870ee) turned a long ticket into a pile of sub-ask legs. Each one is negative EV at the price paid.
   - **Test:** add the min(builder cal_p, gate model_p) ≥ side_ask + fee check in gate_legs, then replay all 19 D30 receipts. Expect ≥186 slots cut and the GB214/TRUEMAX tickets unbuildable at 22–31 legs. Grade the cut legs against tonight's finals. The 3:25 PM PT ladder must not run on the old path.
2. **[Bet Placer / Bugs — high] Fill quality collapsed after the BUG-075 fix: there's still no fill/fair reject floor (BP-92 fail-open).**
   - fill_to_fair by wave: AM 0.85–1.02; RERUN 0.83–0.86; MAX 0.77–0.80; **GB214_LIVE 0.71 / 0.70; TRUEMAX_1000X 0.48**.
   - BUG-075 added a "posted ≥ 0.5× target" refusal, but nothing checks fill vs fair. TRUEMAX gave up 52% of fair value before any leg played.
   - Combined with #1, TRUEMAX's EV per $ is below 0.48 even if every model_p were exact.
   - **Test:** refuse accept when fill/fair(a) < 0.80 (or the 0.85 requote target after one requote). Replay the D30 MAX/GB214/TRUEMAX quotes: expect 8 of 19 refused, $20 not staked.
3. **[Strategy Lab / Bet Placer — moderate] GB-214 "side-first multi-leg-per-game" (901584553) reverses QA-0757 #3 (one strike per game) with no test against the Dec 29 single-game wipeout** (Princeton–Saint Mary's killed 10/10 LIVE tickets, $22.48). 6b4c96890 keeps one rung per market, not per game.
   - **Test:** for the D30 GB214/TRUEMAX tickets, count legs per game and the largest single-game share. Re-run the Dec 29 LIVE counterfactual with multi-leg-per-game ON vs one-per-game.

### Per-bot
- **Bet Placer:** BUG-075 (744d89174) dedupe, BLOCK-by-default and stake_guard are real fixes with tests (19/19, 27/27). But the GB-214 waves placed after it still had 15–19 sub-ask legs and fills at 0.48–0.71. The fix addressed bookkeeping, not selection or price.
- **Results & Grading / execution audit (a80b99af6):** real work. 13 fills at median f2f 0.845 and $4.53 given up, through the RERUN wave only. It needs a refresh for the MAX/GB214/TRUEMAX fills (combos file updated at 10:42 AM PT).
- **Slate Planner (629565fdf):** honest. Grid 0/20 real fills, NBA forecast stale (4:33 AM PT run, before the 8:00 and 9:30 AM PT injury filings), calibrated pool is 81 NHL points NO only, and NCAAB is uncalibrated. That conflicts with the 19 placed tickets, 6/17+ of them NCAAB legs. The placer is not using the planner's calibrated pool.
- **Model Researcher / model_continuous:** Rounds 608–612 are real preregistered walk-forwards and real-ask shadows, all null, 0 promotions. Not idle. The GB-209 ncaab_ml_ens_v1 leak test (QA-0757 #2) has no commit yet.
- **leg_provenance (b48740bf7):** kalshi_w2 allowed 0/1433 (754 UNMODELED, 270 UNCALIBRATED, 409 STALE). The provenance gate says no leg qualified, yet 19 tickets were placed. That's the same disconnect as #1.
- **Web Research Scout / Ideas:** GH-037..039, DISC-016/017, ideas run 201 (IDEA-420..423). No NCAAB factor coefficient scored alone against Kalshi asks.
- **Dabble Picks (b7584f879):** Dec 30 16-leg slip held, plus paper grades for Dec 17–28 with miss breakdowns. Real work. leg_provenance marks all 16 legs STALE/UNCALIBRATED.
- **NCAAB:** Matchup forward score (203a15167) flipped 4 frozen terms from PENDING to FAIL on 9–10 evaluable nights. Altitude watch is still PENDING. The 90c+ overs item wasn't exercised.
- **Factor coefficients:** Round 609 (NHL rest), 612 (NFL rest/division) and 608 (NBA scoring form) were each tested alone and came back null. None was scored against Kalshi asks, only closing totals.

### Machinery (1:55 PM PT, read-only)
- **Running:** recorder (1736775, up 10h37m), app.py :8787 (3344093, **restarted ~1:20 PM PT**, the third restart today; 200 in 4.3 s), grader_scheduler (up 4d20h), model_continuous supervisor, edge_watch, ncaab capture/forecast/pyloop, capture_game_lines ×2, live_game capture, dabble_1q_capture, ops watchdog, fleet_supervisor, fleet_uptime_watchdog, lane_refill_watchdog, gb200_supervisor, daily_grading, llm_routine_dispatcher, zero_idle, news_latency_shadow, freebuff mc_r613.
- **kalshi_readonly_listener** is at 44.9% CPU (up 3h38m) after 01a1e4d78 (memory limit / RFQ race fix). Watch it.
- **Absent:** stall_watchdog (unchanged; covered by ops watchdog). forever2 is retired.
- **Disk:** /workspace 96% (5.8 GB free, from 21 GB at 7:58 AM PT). master.db WAL 1.2 GB (from 170 MB). A transient box-store snap of snapshots.db (13 GB) was present and then gone. Backup Bot has an urgent run logged in BACKUP_LOG.md, so no routing needed.
