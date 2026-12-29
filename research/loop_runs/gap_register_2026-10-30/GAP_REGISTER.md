# Comprehensive gap register — Wave R

Final review 2026-10-31T01:42:42.716236+00:00. **138 rows**, retaining all86 original input rows. First version18:11PT; K/H/I final summaries reviewed before finalization. R promoted no model or selector.

[Top20 summary](R_SUMMARY.md) · [Machine-readable rows](GAP_REGISTER.json) · [Sport/platform coverage](R_COVERAGE_MATRIX.md) · [Capture/routine health](R_OPS_HEALTH.md) · [Read-only DB evidence](R_DATA_HEALTH.json) · [Schemas](R_DB_SCHEMA.json) · [Raw inventory](R_RAW_INVENTORY.json) · [Source hashes/snippets](R_SOURCE_VERIFICATION.json) · [Preregistration](R_PREREG.md) · [Unapplied hook notes](R_SHARED_HOOK_NOTES.md).

P0 = ops/admission blocker or large evidenced defect; P1 = high-value capture/research; P2 = secondary increment/monitor; P3 = not applicable. Priority is volume × plausible error × feasibility judgment, not expected profit. “Closed” for inherited PRESENT rows means the named input exists; it does not claim calibrated incremental value. Prior fixes effectiveOct31 do not repair tonight’s frozen lists. “Capture started” never means predictive promotion.

strict earlier PT fit; preregister before test; current-live incumbent; >=5000 paired whole-game draws; positive95% CIs on BOTH Brier and LL; More/Less ECE+deciles; changed selector top-N clustered noninferiority; real lines preferred; future-only>=2026-10-31/defaultON kill switch/model_incumbent/tests if promoted.

Targets are planning minima, not power calculations, guarantees or waivers. Dates/rows/games must all be reported; opposite sides and repeated snapshots do not add independent games.

## Status and closure order

{'closed': 17, 'blocked': 84, 'not-applicable': 5, 'later': 17, 'capture started': 6, 'tested-failed': 9}

1. Fix capture, confirmation, identity, stale-slate monitoring and test artifact isolation; explicitly block unavailable sources.
2. Preserve exact current incumbent, eligible/rejected pool and raw quote/rules/as-of receipts.
3. Test preregistered changes on actual strikes with the same gates for every sport and More/Less.
4. Validate full entry payout and dependence before joint EV claims.
5. Promote only qualifying future changes with date boundary/default-ON switch/model_incumbent/tests/append-only log. Retain incumbent on failure.

## Final wave reconciliation

K: new capture workers running and useful receipts verified; public PP403, NHL full lines paywall, official NFL inactive/announced QB and supplemental Kalshi start joins remain blocked. H: future-build receipts on3routes; no calibration/selector promotion. I: exact paper payout API and prospective CFB grader implemented; NFL/CFB/joint diagnostics do not authorize model or selector promotion. Actual CFB real rushing sample165/32/3supersedes the older absolute absence claim. Missing native-ID/forecast joins remain explicit.

First suite1785passed; final after-owner-hooks suite4failed1795passed,1skipped,58subtests,182.97s. See R_REGRESSIONS.md. First protected-file check found0changes; later cumulative monitor found24existing list-file changes,0realbet changes; writer attribution unresolved. Generated model-calibration report was rewritten by required tests through the documented preexisting path bug; it remains a1-row test artifact,not authoritative reliability evidence. R applied no shared hook. Both original [R proposals](R_SHARED_HOOK_NOTES.md) are now superseded by concurrent M fixes; retained historical diff must not be reapplied.

Concurrent final recheck: M implemented Q1 event-date filtering/counters and calibration scratch-output routing, with regression tests. These two correctness gaps are now closed in source; current long-running research processes were not reloaded by R. A second full pytest run verifies the changed tree. R did not implement these changes. Existing polluted report still requires an authoritative refresh; fixes do not confer predictive calibration.


Final P0 additions: OPS-CONCURRENT-REGRESSIONS records4failed final tests; OPS-FROZEN-IMMUTABILITY records24observed existinglist hash changes. R intentionally writes docs only apart from required test-generated reports; writer attribution for list changes is unproven. No restore or protected process action taken.


## Full register

### CAL-COMMON — NBA NHL NFL CFB NBA 1Q / all [P0; tested-failed]

Layer: calibration. Owner: **H**. Status: tested-failed: H calibration loss gates; receipt metadata implemented on3future routes; no deployment reload

Route-specific raw/tail/cal_blend/book values share Model label; old holdout point-loss shipping check does not enforce current policy. H now adds named probability receipts to top_lists, ranked Less and Dabble Less future builds. picks.true_prob and daily-plan combos remain without shared receipt schema; live processes were not reloaded.

**Evidence:** `models/v2/runtime.py:shipped`; `models/registry.py`; `engine/tail_runtime.py`; `top_lists.py`; `research/loop_runs/form_audit_2026-10-30/GAP_AUDIT.md`; `research/loop_runs/gap_register_2026-10-30/H_SUMMARY.md`; `research/loop_runs/gap_register_2026-10-30/H_RELIABILITY.md`

**Close:** Use a per-sport/market/side admission certificate tied to current incumbent, exact transform/version and receipts; require >=5000 paired game draws for both losses, deciles More/Less and selector noninferiority.

**Testable now:** yes: audit/test available. **Data budget:** >=200 unique affected contracts, >=30 games, >=14 PT dates; extend until both loss CIs and selector gate pass

Attributed measurement: `{"n": 1234, "games": 17, "dates": 3, "brier_gain": 0.002106, "brier_ci": [-0.000767, 0.005027], "logloss_gain": 0.003494, "logloss_ci": [-0.002863, 0.009885], "ece_before": 0.0508, "ece_after": 0.0361, "source": "research/loop_runs/gap_register_2026-10-30/H_SUMMARY.md", "limitation": "H NBA Less pick_log only; saved-receipt comparator not certified current-live; other sports/routes reported separately"}`

### CFB-REAL-LINES — CFB / all venues More/Less [P0; tested-failed]

Layer: line capture/CLV. Owner: **K**. Status: tested-failed: I real-strike GLM joint-loss gate; prospective capture/grading started; no promotion

Prior no-historical-real-strikes gap partially closed by I free sample:165matchedrushingcontracts/32games/3PTdates. Model still fails both-loss gate vs baseline and is much less calibrated than real market; prospective K→ESPN exact-ID bridge and issued forecast archive remain open.

**Evidence:** `research/loop_runs/nflcfb_2026-10-30/C_SUMMARY.md`; `research/loop_runs/nflcfb_2026-10-30/S_SUMMARY.md`; `research/loop_runs/gap_register_2026-10-30/I_SUMMARY.md`; `research/loop_runs/gap_register_2026-10-30/I_CFB_POSTED_RESULTS.json`; `research/loop_runs/gap_register_2026-10-30/I_CFB_GRADING_PROTOCOL.md`; `models/v2/cfb/posted_line_grader.py`; `research/loop_runs/gap_register_2026-10-30/K_SUMMARY.md`

**Close:** K capture posted exact contracts; I join outcomes with stable IDs and pregame timestamps; establish serving baseline and apply same gate before eligibility.

**Testable now:** Historical165contract diagnostic completed; future prospective grader implemented; native-ID mapping and new outcomes needed. **Data budget:** >=8 Saturdays/>=100 independent games and>=200 unique contracts per family/side; extend until powered

Attributed measurement: `{"n": 165, "games": 32, "dates": 3, "brier_gain": 0.014368, "brier_ci": [-0.000364, 0.028318], "logloss_gain": 0.038971, "logloss_ci": [0.005613, 0.071868], "ece_before": 0.2007, "ece_after": 0.17906, "source": "research/loop_runs/gap_register_2026-10-30/I_SUMMARY.md", "limitation": "Retrospective real posted-strike rushing GLM vs prior baseline,NOT live incumbent. Against no-vig Briergain-.030060[-.066537,.007658],LLgain-.069178[-.150098,.014188];marketMoreECE.04572,Less.05344."}`

Additional attributed diagnostics: `[{"name": "Prior WaveC pseudo baseline comparison, not real-line certification", "n": 4820, "games": 566, "dates": 33, "brier_gain": 0.009214, "brier_ci": [0.006322, 0.012232], "logloss_gain": 0.019463, "logloss_ci": [0.013145, 0.026038], "ece_before": 0.051813, "ece_after": 0.032777, "source": "research/loop_runs/nflcfb_2026-10-30/C_SUMMARY.md", "limitation": "pseudo lines versus baseline; top20 safety failed; NOT promotion"}]`

### COMBO-CORRELATION — NBA NHL NFL CFB / Kalshi combos, Dabble, DK, PrizePicks [P0; tested-failed]

Layer: combo/parlay correlation. Owner: **I**. Status: tested-failed: I copula226pairs/3games/1date fails bothCIs; NHLpoints+total0cohort; existingcaps unchanged

Reported correlated same-game NHL legs and totals; same-player ladders deterministic nested; independent product overstates evidence. Research copula is not venue-specific executable validation. H NHL All100 diagnostic13games/47legs: observed all-hit23.08% vs independence44.58%,difference CI[-40.18,-1.13]pp. Marginal miscalibration and dependence confounded; not fitted joint pricing.

**Evidence:** `joint_dependence.py`; `engine/parlay_rules.py`; `parlay_lab/report.py`; `research/loop_runs/fix_2026-10-29/F4_SUMMARY.md`; `research/loop_runs/gap_register_2026-10-30/H_SUMMARY.md`; `research/loop_runs/gap_register_2026-10-30/I_SUMMARY.md`; `research/loop_runs/gap_register_2026-10-30/I_COMBO_RESULTS.json`

**Close:** I audit shared-game/team/player exposure; conservative one/game until joint calibrated; exact nested/contradiction handling, train-only dependence, actual quote/fee/payout receipts and joint outcome calibration.

**Testable now:** yes: audit/test available. **Data budget:** >=100 independent games per relation and>=30 fresh slate dates; rare16-leg hits need much larger samples; no fixed budget guarantees

Attributed measurement: `{"n": 226, "games": 3, "dates": 1, "brier_gain": -0.000754, "brier_ci": [-0.002625, 0.003657], "logloss_gain": -0.001562, "logloss_ci": [-0.005018, 0.007299], "ece_before": 0.0414, "ece_after": 0.05409, "source": "research/loop_runs/gap_register_2026-10-30/I_SUMMARY.md", "limitation": "JointNBAreboundsMore+threesMore,Oct29; counterfactualmarginals,not perleg/ticketcalibration or NHLtotal evidence"}`

### DABBLE-ADJUSTED — All sports / Dabble safer .9/.7/.6 and boosted1.1/1.2 [P0; blocked]

Layer: combo/parlay payout math. Owner: **I**. Status: blocked: I genericexactpaper math implemented; actual adjusted/promoentryterms incomplete; no eligibility wiring

Inferred American price bands are not actual decimal odds or confirmed multiplier; shield combinations nonmultiplicative; unknown payout must abstain.

**Evidence:** `dabble_payouts.py:leg_tier`; `dabble_payouts.py:entry_payout`; `data/dabble_board.db:board`; `research/loop_runs/gap_register_2026-10-30/I_SUMMARY.md`; `research/loop_runs/gap_register_2026-10-30/I_PAYOUT_MATH.md`

**Close:** Capture explicit multiplier/payout metadata from allowed public responses when exposed; retain unknown otherwise; exact entry payout per hit subset, no be/m shortcut for adjusted Hedge.

**Testable now:** yes: audit/test available. **Data budget:** 0 outcomes for math; enough verified payout examples per tier/entry size,>=1 each corner case; no inferred rule certification

### DABBLE-BE — All sports / Dabble More and Less [P0; blocked]

Layer: selection rules. Owner: **I**. Status: blocked: I exact paper API implemented/tested; legacy live callers not rewired; sharedoptionalhook unapplied

leg_break_even Hedge divides symmetric be/m approximately; leg_is_positive uses p*m>be, not exact heterogeneous entry EV. I adds separately named owner16schedule (equal-legbreakeven54.5722%) and exact unequal-probability EV/conditional roots. Legacy Hedge approximation remains; no claim of live payout eligibility correction.

**Evidence:** `dabble_payouts.py:leg_break_even`; `dabble_payouts.py:leg_is_positive`; `engine/dabble_less_slips.py`; `research/loop_runs/gap_register_2026-10-30/I_SUMMARY.md`; `parlay_lab/payout_math.py`; `dabble_payouts.py:exact_leg_qualification`; `research/loop_runs/gap_register_2026-10-30/I_PAYOUT_MATH.md`; `research/loop_runs/gap_register_2026-10-30/I_SHARED_HOOK.diff`

**Close:** I implement conditional entry EV difference with partner probabilities and exact payout distribution; label symmetric equivalent separately; no universal leg odds.

**Testable now:** yes: audit/test available. **Data budget:** 0 games, exact enumerated heterogeneous/void/unknown tests

### DABBLE-LADDER — All sports / Dabble16 Hedge [P0; blocked]

Layer: combo/parlay payout math. Owner: **I**. Status: blocked: I exact paper API implemented/tested; legacy live callers not rewired; sharedoptionalhook unapplied

User ladder hit counts10=.3x,11=.7x,12=2.1x,13=5.6x,14=14x,15=175x,16=7000x differs saved16 table (.5,1,3,8,20,250,10000). I adds separately named owner16schedule (equal-legbreakeven54.5722%) and exact unequal-probability EV/conditional roots. Legacy Hedge approximation remains; no claim of live payout eligibility correction.

**Evidence:** `data/dabble_payouts.json`; `dabble_payouts.py`; `research/loop_runs/gap_register_2026-10-30/I_SUMMARY.md`; `parlay_lab/payout_math.py`; `dabble_payouts.py:exact_leg_qualification`; `research/loop_runs/gap_register_2026-10-30/I_PAYOUT_MATH.md`; `research/loop_runs/gap_register_2026-10-30/I_SHARED_HOOK.diff`

**Close:** I add explicit versioned user entry table with hits-vs-misses normalization; compute Poisson-binomial full hit distribution and payout EV; retain source/validity and void rules, no global overwrite.

**Testable now:** yes: audit/test available. **Data budget:** 0 outcomes for exact arithmetic tests; verified entry payout receipt required

### FOOTBALL-ENFORCEMENT — NFL CFB / shared consumers [P0; blocked]

Layer: selection rules. Owner: **H**. Status: blocked: I no promotion; serving parity and shared gate hooks remain unresolved

NO GO metadata and zero-eligible weekend paper board do not enforce all shared live paths; N shared hook is only proposal.

**Evidence:** `research/loop_runs/nflcfb_2026-10-30/N_SHARED_HOOK.diff`; `research/loop_runs/nflcfb_2026-10-30/S_SUMMARY.md`; `models/registry.py`; `research/loop_runs/gap_register_2026-10-30/I_SUMMARY.md`

**Close:** H/I coordinate explicit family contract allowlist in all shared consumers; preserve model_incumbent; no automatic admission from research export.

**Testable now:** yes: audit/test available. **Data budget:** >=200 unique affected contracts, >=30 games, >=14 PT dates; extend until both loss CIs and selector gate pass

### GRADES-DEDUP — All sports / all venues [P0; blocked]

Layer: grading/receipts. Owner: **H**. Status: partial: H deduplicated historical panels; future receipt metadata added; full end-to-end canonical admission remains open; closure needs ownerimplementation or fresh certified outcome evidence.

Scorecard80300 rows/100games; repeated quote snapshots and venue sides are not independent;223tickets214graded profit-594.43 descriptive only.

**Evidence:** `data/iteration/pick_scorecard.md`; `models/pick_tracking.py`; `research/loop_runs/gap_register_2026-10-30/R_DB_SCHEMA.json`; `research/loop_runs/gap_register_2026-10-30/H_SUMMARY.md`

**Close:** Immutable issued forecasts, canonical event/player/market/strike/side keys, dedup unique decision legs; separate official tickets from paper; cluster game, retain version and unknown grades.

**Testable now:** yes: audit/test available. **Data budget:** >=200 unique affected contracts, >=30 games, >=14 PT dates; extend until both loss CIs and selector gate pass

Inventory counts: `{"scorecard_rows": 80300, "games": 100, "tickets": 223, "graded_tickets": 214, "descriptive_ticket_profit": -594.429184}`

### NBA-MIDTAIL — NBA / all venues [P0; tested-failed]

Layer: selection rules. Owner: **H**. Status: tested-failed: H band-exclusion top10 fails/shortfalls; no cutoff promoted Concurrent builder risk-floor guard now observed in picks.build_parlays and daily_plan.stack; this is a risk policy, not a validated accuracy promotion. Its floor does not certify85%+tail or bandexclusion.

Oct29 63–85% Model legs caused reported busts; 85%+ went50/52. Single-night outcome does not certify a new cutoff. H separate raw pick-log NBA Less85+ is93contracts/21games/4dates,mean92.73%,hit81.72%; NHL Less85+24/15/4,mean89.02%,hit62.50%. These are NOT the reported Oct29 list50/52.

**Evidence:** `research/loop_runs/fix_2026-10-29/DEEP_SUMMARY.md`; `data/iteration/pick_scorecard.md`; `user-provided Oct29 50/52 evidence`; `research/loop_runs/gap_register_2026-10-30/H_SUMMARY.md`; `tests/test_gap_m_hooks.py:test_builder_rejects_market_only_and_selects_available_favorite`; `research/loop_runs/gap_register_2026-10-30/L_SUMMARY.md`

**Close:** Freeze candidate cutoff before fresh outcomes; compare current top-N vs threshold using exact eligible pools, game bootstrap and coverage counts; avoid backfitting Oct29.

**Testable now:** yes: audit/test available. **Data budget:** New >=14 slate dates/>=100 games plus >=200 unique selections in each affected bin; power review then extend

Additional attributed diagnostics: `[{"name": "H pick_log NBA Less band exclusion top10", "hit_delta": -0.15, "hit_ci": [-0.282, -0.0025], "decision": "tested-failed"}, {"name": "H pick_log_raw NBA Less band exclusion top10", "hit_delta": -0.05, "hit_ci": [-0.1329, 0], "decision": "tested-failed"}]`

### NFL-MARKET — NFL props / all venues More/Less [P0; tested-failed]

Layer: calibration. Owner: **I**. Status: tested-failed: diagnostic anchors improve proxy losses but alltop-20 noninferiority lower bounds negative; currentlive parity unresolved

Incumbent loses actual2025 no-vig market: LL disadvantages .017534 receptions,.018142 receiving,.033092 rushing; v4 real-line joint gates fail.

**Evidence:** `research/loop_runs/nflcfb_2026-10-30/N_SUMMARY.md`; `research/loop_runs/nflcfb_2026-10-30/N_RESULTS.json`; `research/loop_runs/gap_register_2026-10-30/I_SUMMARY.md`; `research/loop_runs/gap_register_2026-10-30/I_NFL_RESULTS.json`

**Close:** I: preregister market anchor on earlier dates using same-strike paired quotes and availability; test against CURRENT serving recipe and no-vig; retain incumbent/no-go if gate fails.

**Testable now:** yes: audit/test available. **Data budget:** Existing2025 real lines testable; only2 games2026 available; >=8 fresh NFL weeks/>=100 games needed for prospective coverage

Attributed measurement: `{"n": 5658, "games": 195, "dates": 48, "brier_gain": 0.008251, "brier_ci": [0.002226, 0.014406], "logloss_gain": 0.018917, "logloss_ci": [0.005989, 0.032203], "ece_before": 0.06656, "ece_after": 0.02495, "ece_less_before": 0.06656, "ece_less_after": 0.02607, "source": "research/loop_runs/gap_register_2026-10-30/I_SUMMARY.md", "limitation": "2025receivingyards blend vs selected-recipe chronological counterfactual;NOT certified historical live. No2026paired real contracts; no selector pass."}`

Additional attributed diagnostics: `[{"name": "I receptions anchored vs no-vig", "n": 2049, "games": 195, "dates": 48, "brier_gain": 0.000739, "brier_ci": [0.000136, 0.001366], "logloss_gain": 0.00153, "logloss_ci": [0.000296, 0.002813], "ece_before": 0.03642, "ece_after": 0.03373, "decision": "DiagnosticlossCIs pass;parity/selection stillblock"}, {"name": "I rushing anchored vs selectedrecipe", "n": 2366, "games": 193, "dates": 48, "brier_gain": 0.013257, "brier_ci": [0.003551, 0.02311], "logloss_gain": 0.035471, "logloss_ci": [0.012261, 0.058833], "ece_before": 0.09842, "ece_after": 0.00977, "decision": "No promotion;selection/serving unresolved"}]`

### NFL-PARITY — NFL / all venues [P0; blocked]

Layer: grading/receipts. Owner: **I**. Status: blocked: I no promotion; serving parity and shared gate hooks remain unresolved

Archived serving replay852/1344 checks; Oct25 drift unresolved. Positive surrogate result cannot certify live model.

**Evidence:** `research/loop_runs/nflcfb_2026-10-30/N_SUMMARY.md`; `models/v2/nfl/predict_daily.py`; `research/loop_runs/gap_register_2026-10-30/I_SUMMARY.md`

**Close:** Resolve artifact/feature/transform hashes for every archived issuance; immutable daily sidecars and exact incumbent receipt; report failures explicitly.

**Testable now:** yes: audit/test available. **Data budget:** 0 new games for provenance audit; missing originals may be unrecoverable

### NHL-TOI — NHL / More and Less [P0; closed]

Layer: data ingestion. Owner: **H**. Status: closed-effective-2026-10-31

Missing split TOI was zero despite positive total TOI; fixed Wave E, effective Oct31.

**Evidence:** `research/loop_runs/form_audit_2026-10-30/MANTHA_CASE.md`; `research/loop_runs/form_audit_2026-10-30/E_SUMMARY.md`; `models/nhl_split_toi.py`; `models/v2/runtime.py`

**Close:** Verify Oct31 default-ON switch, incumbent retention and future-list receipts; never rewrite Oct30.

**Testable now:** yes: audit/test available. **Data budget:** >=200 unique affected contracts, >=30 games, >=14 PT dates; extend until both loss CIs and selector gate pass

Attributed measurement: `{"n": 1720, "games": 18, "dates": 3, "brier_gain": 0.01065251, "brier_ci": [0.00196675, 0.01917705], "logloss_gain": 0.03110836, "logloss_ci": [0.00905387, 0.05462389], "ece_before": 0.08146, "ece_after": 0.03701, "source": "research/loop_runs/form_audit_2026-10-30/E_SUMMARY.md"}`

### OPS-CAL-ARTIFACT — All sports / ranked lists [P0; closed]

Layer: grading/receipts. Owner: **H**. Status: Concurrent M fix now routes generated calibration output through MB_DATA_DIR. Regression test present; final recheck running. Existing overwritten1-row report remains untrusted until authoritative refresh.

Production-looking list calibration MD currently contains one nba-test row (80.5% claim); not authoritative evidence. Root cause verified: daily_top50.grade writes ROOT/data/iteration regardless of MB_DATA_DIR; temporary DB test invokes grade then emits nba-test production report.

**Evidence:** `data/iteration/list_model_calibration.md`; `research/loop_runs/nflcfb_2026-10-30/N_SUMMARY.md`; `daily_top50.py:grade`; `tests/test_top_lists.py:test_freeze_tags_changes_grading_and_page`; `research/loop_runs/gap_register_2026-10-30/R_SHARED_HOOK.diff`; `tests/test_gap_m_hooks.py:test_calibration_output_respects_scratch_root`

**Close:** Isolate tests in temporary paths; atomic report publishing and production model allowlist; operator regenerate report from immutable official grades only; preserve existing snapshots.

**Testable now:** yes: audit/test available. **Data budget:** 0 outcomes for isolation regression; replay authoritative grades

Inventory counts: `{"reported_model_only_rows": 1, "test_model_version": "nba-test:glm:2026-01-01T00:00"}`

### OPS-CONCURRENT-REGRESSIONS — All sports / shared ticket builder and lock UI [P0; blocked]

Layer: pipeline/ops. Owner: **LATER**. Status: 4final-suite failures after concurrent owner changes; do not claim green end verification. Unowned files left untouched.

R initial full suite passed1785tests. After concurrent risk-floor/owner hook wiring, final rerun has4failed1795passed. Existing rendering/selection/lock contracts changed; one lock explicitly raises Leg floor guard. Owners must reconcile intended risk policy with current callers/tests; R does not alter others files.

**Evidence:** `research/loop_runs/gap_register_2026-10-30/R_PYTEST_final_after_hooks.log`; `tests/test_performance.py:test_six_thousand_quotes_cold_picks`; `tests/test_picks_view.py:test_small_lock_ignores_edge_large_fallback_marks_below`; `tests/test_review_fixes.py:test_all_sizes_cap_growth_and_cache`; `tests/test_review_fixes.py:test_lock_preserves_stake_and_rejects_no_line_legs`; `app_picks.py:lock`; `tests/test_gap_m_hooks.py`

**Close:** Owner review risk-floor wiring, partner/payout inputs and empty-result behavior. Preserve injury gate and no-low-probability risk policy where authorized; update implementation/test expectations only with clear contract justification. Run failing tests then required full suite. No R source fix authorized by this docs wave.

**Testable now:** yes:4existing regressions reproducible in final full suite; no outcome data required. **Data budget:** 0 new games; reconcile code/test contract and get passing targeted/full receipts

### OPS-DK — All sports / DK Predictions and sportsbook feed [P0; blocked]

Layer: data ingestion. Owner: **K**. Status: blocked: recorder route policy failure persists; no verified DK Predictions contract feed

Recorder DraftKings source has 29 blocked-source errors today (16 NBA,13 NHL) and zero rows; other master quote route succeeds, so global success is misleading.

**Evidence:** `research/loop_runs/gap_register_2026-10-30/R_DATA_HEALTH.json`; `recorder/run.py`; `feeds/__init__.py`; `research/loop_runs/gap_register_2026-10-30/K_SUMMARY.md`

**Close:** Track route-specific last useful quote, error and event coverage; preserve block/robots policy; use allowed source or explicit manual receipt; do not equate sportsbook quotes with Predictions contracts.

**Testable now:** yes: audit/test available. **Data budget:** 0 outcomes for health fix; 14 days coverage audit

Inventory counts: `{"recorder_errors": 29, "nba_errors": 16, "nhl_errors": 13, "useful_recorder_dk_rows": 0}`

### OPS-FROZEN-IMMUTABILITY — All sports / existing list artifacts [P0; blocked]

Layer: pipeline/ops/routines. Owner: **LATER**. Status: 24existinglist-filehashchanges observed; no realbet changes. Writer attribution unknown; no protected-file restore/process action by R.

Read-only hash monitor found24existing data/lists files changed after initially133protectedfiles were unchanged. Changes include MD and rerenderJSON,all timestamped01:42–01:43Z. No real-bet changes. Exact writer attribution is unproven in a concurrent run; existing Kalshi loop invokes rebuild_freezes. Do not equate immutable DB snapshot with immutable on-disk render.

**Evidence:** `research/loop_runs/gap_register_2026-10-30/R_PROTECTED_INVENTORY_BEFORE.json`; `research/loop_runs/gap_register_2026-10-30/R_PROTECTED_INVENTORY_AFTER.json`; `scripts/kalshi_refresh_loop.sh`; `scripts/rebuild_freezes.py`; `list_guard.py`

**Close:** Operator/owner audit writer provenance and explicit frozen-versus-derived artifact contracts; all preexisting data/lists files are protected by this run. Future rendering should use NEW date/version/output paths and refuse replacement. Preserve current files and running protected processes; do not restore over concurrent work.

**Testable now:** yes: identify writer paths and deterministic immutable-output tests; exact attribution needs process/audit receipts. **Data budget:** 0newgames;writer provenance and immutable file contract tests

### OPS-GAME-LINE-LOOP — All sports / game lines and CLV [P0; capture started]

Layer: pipeline/ops. Owner: **K**. Status: capture started: K worker826404 in new isolatedDB; useful last rows01:27Z; durable reboot routine still unverified

capture_game_lines.py exists but no live process or continuous schedule verified; last cache16:02PT, before tonight later NBA tips. Recorder other source odds do not prove game_lines.db cadence.

**Evidence:** `scripts/capture_game_lines.py`; `research/loop_runs/gap_register_2026-10-30/R_OPS_HEALTH.md`; `research/loop_runs/gap_register_2026-10-30/K_SUMMARY.md`; `data/raw/gap_capture/HEALTH.json`; `research/loop_runs/gap_register_2026-10-30/R_K_PROCESS_REVIEW.txt`

**Close:** Operator-owned approved schedule/one-shot runner with expected-event manifests, latest useful row and pretip slots; no routine edits here.

**Testable now:** yes for code/receipt correctness; predictive certification requires sufficient fresh outcomes. **Data budget:** 0 games for deterministic ops tests;14days expected-event coverage

Inventory counts: `{"nba_pregame_quotes": 108, "nba_games": 6, "nhl_pregame_quotes": 180, "nhl_games": 10}`

### OPS-HEALTH-SEMANTICS — All sports / recorder [P0; capture started]

Layer: pipeline/ops. Owner: **K**. Status: capture started: K timestamped immutable normalized receipts/as-of loader; future outcomes/complete near-start coverage still needed

capture status ok means attempted every source, not useful rows or confirmed lineup; some source ok totals include metadata/raw only.

**Evidence:** `recorder/run.py:isolated`; `recorder/run.py:capture`; `research/loop_runs/gap_register_2026-10-30/R_DATA_HEALTH.json`; `research/loop_runs/gap_register_2026-10-30/K_SUMMARY.md`; `scripts/capture_gap_load.py`; `data/raw/gap_capture/HEALTH.json`

**Close:** Health must require usable rows per expected event, source-specific SLA and confirmation state; report partial sources and closed-market exclusions.

**Testable now:** yes: audit/test available. **Data budget:** 0 outcomes; fixture-based healthy/empty/blocked/metadata-only tests

### OPS-LINEUP — NHL / all venues [P0; capture started]

Layer: data ingestion. Owner: **K**. Status: capture started: K198projectedPP memberships+20goalies/10Oct31games; confirmed skater lines/Dpairs blocked

Today: 240 projected RW records,194 unknown roster records; zero confirmed skaters;18 unknown goalie records. Latest RW attempt had no matched pregame skaters. K now captures PP1/PP2 projection memberships and goalie labels for Oct31. Full forward/D pairs paywalled; projected PP and goalie confirmation never establish confirmed skaters.

**Evidence:** `research/loop_runs/gap_register_2026-10-30/R_DATA_HEALTH.json`; `recorder/sources.py`; `unders_list.py`; `research/loop_runs/gap_register_2026-10-30/K_SUMMARY.md`; `research/loop_runs/gap_register_2026-10-30/R_K_HEALTH_REVIEW.json`

**Close:** Capture permitted confirmed lineup/goalie sources with game IDs and issuance; missing confirmation must remain unknown; retain injury gate.

**Testable now:** capture/coverage audit now; predictive use needs accumulation. **Data budget:** >=200 unique affected contracts, >=30 games, >=14 PT dates; extend until both loss CIs and selector gate pass

Inventory counts: `{"projected_skater_records": 240, "unknown_roster_records": 194, "unknown_goalie_records": 18, "confirmed_records": 0}`

### OPS-WATCHDOG — NHL / Kalshi combos [P0; blocked]

Layer: pipeline/ops. Owner: **LATER**. Status: blocked: obsolete configuration; process preserved

PID158149 alive but default --date and tip hardcode Oct28; not a general current-slate monitor.

**Evidence:** `scripts/tip_window_watchdog.py`; `research/loop_runs/confident_picks_wave19_2026-10-28/watchdog_last.json`

**Close:** Operator-owned follow-up: derive PT slate/date/tip from captured future events, regression-test rollover/DST; configure a new approved routine without touching running process.

**Testable now:** yes: audit/test available. **Data budget:** 0 outcome games; deterministic date/health regression

### PP-CAPTURE — All sports / PrizePicks standard Goblins Demons Flex [P0; blocked]

Layer: data ingestion. Owner: **K**. Status: blocked: K publicHTTP403;6hourbackoff;0successfulrows; no bypass

No PrizePicks source rows in current snapshot line sources; isolated public samples/failed fetches are not continuous current inventory.

**Evidence:** `research/loop_runs/gap_register_2026-10-30/R_DATA_HEALTH.json`; `research/odds_samples/prizepicks.sample.txt`; `research/loop_runs/slips_2026-10-30/build_flex.py`; `research/loop_runs/gap_register_2026-10-30/K_SUMMARY.md`

**Close:** K inspect permitted public market-data GET already in repo respecting block/robots; cache explicit standard/Goblin/Demon, side constraints,line,IDs,time,payout; if unavailable mark blocked, no bypass.

**Testable now:** yes: audit/test available. **Data budget:** >=14 NBA/NHL days,>=8 football weeks,>=200 unique actual contracts/family/side

### Q1-GRADE — NBA 1Q / Dabble [P0; blocked]

Layer: grading/receipts. Owner: **LATER**. Status: open; closure needs ownerimplementation or fresh certified outcome evidence.

Ad-hoc names include players not matched to tonight fixtures; all18 listed grades pending/unmatched at18:09. Poller running with --commit-final conflicts with this wave no-commit policy; it is a protected external process.

**Evidence:** `research/nba_1q/GRADE_2026-10-30.md`; `data/nba_1q/grade.log`; `models/v2/nba_1q/grade.py`

**Close:** Operator reconcile original fixture/player IDs and final Q1 official stats; never turn unmatched into zero. Report protected poller commit configuration; this wave never invokes commit or alters it.

**Testable now:** yes: audit/test available. **Data budget:** 0 outcome games for identity regression; wait finals for matched rows

### Q1-LADDER — NBA 1Q / Dabble More/Less [P0; tested-failed]

Layer: calibration. Owner: **H**. Status: tested-failed

Research nearest line improves; ladder points LL .54754→.89842, rebounds .37345→.56366; extreme isotonic outputs. Bootstrap only1000 date draws, not standing5000 game gate.

**Evidence:** `research/nba_1q/REPORT.md`; `models/v2/nba_1q/train.py`

**Close:** Do not deploy; new preregistered ladder-aware calibrator on fresh fold, current-incumbent comparison and >=5000 paired game draws.

**Testable now:** yes: audit/test available. **Data budget:** >=200 unique affected contracts, >=30 games, >=14 PT dates; extend until both loss CIs and selector gate pass

Attributed measurement: `{"n": 103038, "games": 766, "dates": null, "brier_gain": -0.00161, "brier_ci": null, "logloss_gain": -0.35088, "logloss_ci": null, "ece_before": 0.02633, "ece_after": 0.05055, "source": "research/nba_1q/REPORT.md"}`

### Q1-SCALE — NBA 1Q / Dabble points and rebounds [P0; blocked]

Layer: calibration. Owner: **H**. Status: blocked: real-line calibration

LaMelo Less5.5 reported lost in Q1; scaled full-game model is not validated at actual 1Q strikes. Report grade is pending/unmatched, so reported bust is not an official joined grade.

**Evidence:** `research/nba_1q/REPORT.md`; `research/nba_1q/GRADE_2026-10-30.md`

**Close:** Keep research-only; collect posted lines/current starter rotation; build Q1 count distribution and ladder-aware earlier-date calibration; prospective official-grade panel.

**Testable now:** parser/grade audit now; model certification needs prospective strikes. **Data budget:** >=14 NBA slate dates,>=100 games,>=200 unique graded contracts per stat/side and role; keep collecting for tail-bin power

### Q1-SLATE-DATE — NBA 1Q / Dabble points and rebounds More/Less [P0; closed]

Layer: pipeline/ops. Owner: **LATER**. Status: Concurrent M implemented event-date filter and rejected-row counters. New tests cover Oct30/31, DST, bad/naive timestamps, both sides and empty slate. Does not repair unverified current roster or unite prior capture partitions.

Capture file named Oct30 is keyed by capture PT date, not event PT date: observed98 last-pregame rows include78 Oct30 and20 Oct31 rows across6fixtures. predict_1q(date) reads entire file and sets every feature target date to supplied date. This can mix tomorrow contracts into tonight research output.

**Evidence:** `scripts/dabble_1q_capture.py:capture`; `models/v2/nba_1q/predict.py:predict_1q`; `data/nba_1q/lines/2026-10-30_last_pregame.json`; `research/loop_runs/gap_register_2026-10-30/R_SHARED_HOOK.diff`; `research/loop_runs/gap_register_2026-10-30/R_SHARED_HOOK_NOTES.md`; `tests/test_gap_m_hooks.py:test_q1_inference_filters_capture_partition_by_event_date`; `tests/test_gap_m_hooks.py:test_q1_event_date`

**Close:** Filter target prediction rows by America/Los_Angeles event start date; preserve raw capture-day partition and explicit event_date_pt; deterministic cross-midnight/DST fixture tests. Capture raw stays immutable.

**Testable now:** yes: deterministic correctness test; no outcomes required. **Data budget:** 0 new games; existing Oct30/31 six-fixture sample plus timezone/DST tests

Inventory counts: `{"last_pregame_rows": 98, "oct30_pt_event_rows": 78, "oct31_pt_event_rows": 20, "fixtures": 6}`

### CAL-INTERVALS — All sports / official model calibration report [P1; blocked]

Layer: calibration. Owner: **H**. Status: open: report-method defect; no live statistical claim repaired; closure needs ownerimplementation or fresh certified outcome evidence.

top_lists.model_calibration uses Wald hit-rate interval hr±1.96sqrt(hr(1-hr)/n). At1win/1row it reports100%–100%, falsely precise; it is not a game-cluster bootstrap. It must not serve as promotion evidence.

**Evidence:** `top_lists.py:model_calibration`; `data/iteration/list_model_calibration.md`

**Close:** Owner H use an appropriately labelled descriptive binomial interval for sparse report bins and separate>=5000 paired whole-game promotion intervals; assert1/1 never100%–100%. Record independent game counts and both-tail reliability.

**Testable now:** yes: deterministic statistical-report correctness tests. **Data budget:** 0 new games for interval regression; independent-game sample still needed for calibration claims

### CFB-ROUTING — CFB / all venues [P1; later]

Layer: pipeline/ops. Owner: **LATER**. Status: blocked: model unapproved

Research export exists (47games3461 forecasts), but registry DIRS/MODEL_IDS and master events omit CFB; weekend board25games zero eligible.

**Evidence:** `research/loop_runs/nflcfb_2026-10-30/C_SUMMARY.md`; `research/loop_runs/nflcfb_2026-10-30/S_SUMMARY.md`; `models/registry.py`; `models/v2/runtime.py`; `research/loop_runs/gap_register_2026-10-30/R_DATA_HEALTH.json`

**Close:** After certification only: add explicit CFB route and exact semantics, same injury and pregame gates; no NFL surrogate or silent market-probability Model.

**Testable now:** yes: audit/test available. **Data budget:** >=200 unique affected contracts, >=30 games, >=14 PT dates; extend until both loss CIs and selector gate pass

### CLV-MISSING — All sports / all venues [P1; capture started]

Layer: line capture/CLV. Owner: **K**. Status: capture started: K timestamped immutable normalized receipts/as-of loader; future outcomes/complete near-start coverage still needed

Scorecard28958 no-close-captured and2236 unresolved; last captured pregame is not official close; observed CLV cannot certify those omitted.

**Evidence:** `data/iteration/pick_scorecard.md`; `models/pick_tracking.py`; `research/loop_runs/gap_register_2026-10-30/K_SUMMARY.md`; `scripts/capture_gap_load.py`; `data/raw/gap_capture/HEALTH.json`

**Close:** K capture pretip slots per event and source; quantify missingness and selection bias; use raw no-vig entry, same-strike last-pregame receipt; mark missing official close.

**Testable now:** yes: audit/test available. **Data budget:** >=14 days/>=100 games for coverage,>=8 football weeks; stratify every venue/sport

Inventory counts: `{"scorecard_no_close": 28958, "scorecard_unresolved": 2236}`

### DATA-REVISION-TIMING — All sports / all venues [P1; capture started]

Layer: data ingestion. Owner: **K**. Status: capture started: K timestamped immutable normalized receipts/as-of loader; future outcomes/complete near-start coverage still needed

Final box corrections/current rosters and historical close values do not reconstruct information actually issued at archived decisions; cached feature availability can overstate OOS validity.

**Evidence:** `research/loop_runs/form_audit_2026-10-30/B_SUMMARY.md`; `research/loop_runs/gap_register_2026-10-30/K_SUMMARY.md`; `scripts/capture_gap_load.py`; `data/raw/gap_capture/HEALTH.json`

**Close:** Archive immutable as-of raw payload+hash+source publication and first-seen timestamps; label retrospective history and uncertified issuance; never reconstruct future injuries into past forecasts.

**Testable now:** yes for code/receipt correctness; predictive certification requires sufficient fresh outcomes. **Data budget:** Prospective>=14days NBA/NHL,>=8weeks NFL/CFB; historical missing receipts may be irrecoverable

### DEPENDENCE-SAMPLE — All sports / 8–16leg partial-hit tickets [P1; blocked]

Layer: combo/parlay correlation. Owner: **I**. Status: blocked: I actual3Dabble16slips incomplete/posttip/movedline; no timestamped completejoint validation

Even accurate marginal Brier does not certify joint tails, miss distribution or 7000x payout EV; rare all-hit event evidence very sparse and MonteCarlo zero estimates unstable.

**Evidence:** `parlay_lab/report.py`; `research/loop_runs/gap_register_2026-10-30/I_SUMMARY.md`

**Close:** Evaluate joint log score/calibration and full hit-count distribution with slate/game clusters, uncertainty and PSD diagnostics; use exact deterministic nesting, conservative unknown dependence; no routine-hit claim.

**Testable now:** yes for code/receipt correctness; predictive certification requires sufficient fresh outcomes. **Data budget:** >=30freshslates and>=100games per dependence relation initial budget; rare-event validation may need thousands of tickets/years

### DK-BOOST — NBA / DK Predictions20% boost [P1; blocked]

Layer: combo/parlay payout math. Owner: **I**. Status: blocked: I genericexactpaper math implemented; actual adjusted/promoentryterms incomplete; no eligibility wiring

20% NBA boost must be tied to actual promo eligibility, cap and profit-vs-gross basis; cannot assume ×1.2 gross.

**Evidence:** `picks.py`; `picks_view.py`; `research/loop_runs/gap_register_2026-10-30/I_SUMMARY.md`; `research/loop_runs/gap_register_2026-10-30/I_PAYOUT_MATH.md`

**Close:** I/H inspect actual receipt terms and use gross 1+1.2*(gross-1) only when profit boost verified; cap/eligible leg rules explicit; unknown terms => no EV.

**Testable now:** yes: audit/test available. **Data budget:** 0 games; receipt with full terms and edge-case arithmetic

### DK-CONTRACT — NBA NHL NFL CFB / DraftKings Predictions Yes-on-N+ max8 [P1; blocked]

Layer: selection rules. Owner: **H**. Status: open; closure needs ownerimplementation or fresh certified outcome evidence.

Sportsbook over/under quotes are not proof of Predictions YES inventory, max8 and exact N+ contract admission.

**Evidence:** `picks.py`; `picks_view.py`; `research/loop_runs/gap_register_2026-10-30/R_DATA_HEALTH.json`

**Close:** Separate venue identity; YES-only >=N mapping (Less unavailable on this contract), max8 assertion, immutable term/quote receipt and reject unknown/injury/posttip.

**Testable now:** yes: audit/test available. **Data budget:** 0 games for rule tests;>=200 unique actual DK Predictions contracts/>=30games for calibration

### GAME-MARKETS — NBA NHL NFL CFB / moneyline spread total team total [P1; blocked]

Layer: calibration. Owner: **I**. Status: open; closure needs ownerimplementation or fresh certified outcome evidence.

NBA/NHL SBR game artifacts retired; NFL game blends fail no-vig; CFB2026 spread/total worsen; team totals have0certified model rows. Game context cannot count as an approved game-leg model.

**Evidence:** `models/v2/runtime.py:RETIRED_GAME_LEAGUES`

**Close:** Separate market-derived pricing from independent Model; use permitted source-certified current-line history and pregame receipts; exact prior recipe/current incumbent and common gates for each family.

**Testable now:** yes for code/receipt correctness; predictive certification requires sufficient fresh outcomes. **Data budget:** Existing game panels testable with provenance limits;>=100freshgames/14slates NBA NHL,>=8weeks football

### INJURY-ROLE-MIXTURE — All sports / More and Less [P1; blocked]

Layer: features/table-stakes inputs. Owner: **H**. Status: open; closure needs ownerimplementation or fresh certified outcome evidence.

Pregame injury gate is necessary but does not model playing-time caps or teammate redistribution; played-only training ignores DNP/void selection.

**Evidence:** `engine/injury_gate.py`

**Close:** Keep gate ON; archive status/caps and separate participation/void from conditional performance; require prior-only rotation/role and platform void rules for outcome mixture.

**Testable now:** yes for code/receipt correctness; predictive certification requires sufficient fresh outcomes. **Data budget:** >=100affected return/role-change games with>=200contracts; weeks/months depending sport

### INPUT-CFB-01 — CFB / all supported venues [P1; blocked]

Layer: features/table-stakes inputs. Owner: **I**. Status: blocked: research export exists; real-line calibration and live routing unapproved

No active CFB prop model/list path. Outside-model CFB research is not live scoring. No same-standard calibration evidence or active CFB event rows in master.db. Superseding prior no-model statement: native research model/export now exists; it is not live/admitted. I real rushing sample is165/32/3 and fails certification.

**Evidence:** `models/v2/runtime.py:7`; `outside_models/espn.py:11`; `research/loop_runs/form_audit_2026-10-30/GAP_AUDIT.md`; `research/loop_runs/nflcfb_2026-10-30/C_SUMMARY.md`

**Close:** Separate per-minute/per-opportunity rate from exposure; retain known recent3/5/10 and season estimates; test a frozen residual correction rather than a hot-player blacklist. Apply the common promotion gate; retain incumbent on failure.

**Testable now:** inventory/code audit now; prospective validation needs data. **Data budget:** Planning target: >=200 unique graded contracts and >=30 games across >=14 PT slate dates per affected market/side; NFL/CFB >=8 game weeks and >=100 games. These are collection budgets, not sufficient power or promotion guarantees.

K begins actualDabble/ESPNfootball/status/QBdepthchart capture; I currenttarget context guard implemented but0certifiedhistoricalasofjoined rows. No football model promotion.

### INPUT-CFB-02 — CFB / all supported venues [P1; blocked]

Layer: features/table-stakes inputs. Owner: **I**. Status: blocked: research export exists; real-line calibration and live routing unapproved

No active CFB prop model/list path. Outside-model CFB research is not live scoring. No same-standard calibration evidence or active CFB event rows in master.db. Superseding prior no-model statement: native research model/export now exists; it is not live/admitted. I real rushing sample is165/32/3 and fails certification.

**Evidence:** `models/v2/runtime.py:7`; `outside_models/espn.py:11`; `research/loop_runs/form_audit_2026-10-30/GAP_AUDIT.md`; `research/loop_runs/nflcfb_2026-10-30/C_SUMMARY.md`

**Close:** Capture actual prior snaps/routes/targets with source coverage flags; never encode missing as zero; target-game snap projections must use earlier information. Apply the common promotion gate; retain incumbent on failure.

**Testable now:** inventory/code audit now; prospective validation needs data. **Data budget:** Planning target: >=200 unique graded contracts and >=30 games across >=14 PT slate dates per affected market/side; NFL/CFB >=8 game weeks and >=100 games. These are collection budgets, not sufficient power or promotion guarantees.

K begins actualDabble/ESPNfootball/status/QBdepthchart capture; I currenttarget context guard implemented but0certifiedhistoricalasofjoined rows. No football model promotion.

### INPUT-CFB-03 — CFB / all supported venues [P1; blocked]

Layer: features/table-stakes inputs. Owner: **I**. Status: blocked: research export exists; real-line calibration and live routing unapproved

No active CFB prop model/list path. Outside-model CFB research is not live scoring. No same-standard calibration evidence or active CFB event rows in master.db. Superseding prior no-model statement: native research model/export now exists; it is not live/admitted. I real rushing sample is165/32/3 and fails certification.

**Evidence:** `models/v2/runtime.py:7`; `outside_models/espn.py:11`; `research/loop_runs/form_audit_2026-10-30/GAP_AUDIT.md`; `research/loop_runs/nflcfb_2026-10-30/C_SUMMARY.md`

**Close:** Archive confirmed active roster plus teammate absences and prior usage; estimate redistribution on earlier dates, with explicit missing confirmation and unchanged injury gate. Apply the common promotion gate; retain incumbent on failure.

**Testable now:** inventory/code audit now; prospective validation needs data. **Data budget:** Planning target: >=200 unique graded contracts and >=30 games across >=14 PT slate dates per affected market/side; NFL/CFB >=8 game weeks and >=100 games. These are collection budgets, not sufficient power or promotion guarantees.

K begins actualDabble/ESPNfootball/status/QBdepthchart capture; I currenttarget context guard implemented but0certifiedhistoricalasofjoined rows. No football model promotion.

### INPUT-CFB-04 — CFB / all supported venues [P1; blocked]

Layer: features/table-stakes inputs. Owner: **I**. Status: blocked: research export exists; real-line calibration and live routing unapproved

No active CFB prop model/list path. Outside-model CFB research is not live scoring. No same-standard calibration evidence or active CFB event rows in master.db. Superseding prior no-model statement: native research model/export now exists; it is not live/admitted. I real rushing sample is165/32/3 and fails certification.

**Evidence:** `models/v2/runtime.py:7`; `outside_models/espn.py:11`; `research/loop_runs/form_audit_2026-10-30/GAP_AUDIT.md`; `research/loop_runs/nflcfb_2026-10-30/C_SUMMARY.md`

**Close:** Use shrinkage by stat/position/role and opponent strength from strictly prior games; separate actual line/coverage matchups from generic team rates. Apply the common promotion gate; retain incumbent on failure.

**Testable now:** inventory/code audit now; prospective validation needs data. **Data budget:** Planning target: >=200 unique graded contracts and >=30 games across >=14 PT slate dates per affected market/side; NFL/CFB >=8 game weeks and >=100 games. These are collection budgets, not sufficient power or promotion guarantees.

K begins actualDabble/ESPNfootball/status/QBdepthchart capture; I currenttarget context guard implemented but0certifiedhistoricalasofjoined rows. No football model promotion.

### INPUT-CFB-05 — CFB / all supported venues [P1; blocked]

Layer: features/table-stakes inputs. Owner: **I**. Status: blocked: research export exists; real-line calibration and live routing unapproved

No active CFB prop model/list path. Outside-model CFB research is not live scoring. No same-standard calibration evidence or active CFB event rows in master.db. Superseding prior no-model statement: native research model/export now exists; it is not live/admitted. I real rushing sample is165/32/3 and fails certification.

**Evidence:** `models/v2/runtime.py:7`; `outside_models/espn.py:11`; `research/loop_runs/form_audit_2026-10-30/GAP_AUDIT.md`; `research/loop_runs/nflcfb_2026-10-30/C_SUMMARY.md`

**Close:** Join issued current total and prior possession/play pace at forecast time; never replace independent Model with market probability; test incremental context. Apply the common promotion gate; retain incumbent on failure.

**Testable now:** inventory/code audit now; prospective validation needs data. **Data budget:** Planning target: >=200 unique graded contracts and >=30 games across >=14 PT slate dates per affected market/side; NFL/CFB >=8 game weeks and >=100 games. These are collection budgets, not sufficient power or promotion guarantees.

K begins actualDabble/ESPNfootball/status/QBdepthchart capture; I currenttarget context guard implemented but0certifiedhistoricalasofjoined rows. No football model promotion.

### INPUT-CFB-06 — CFB / all supported venues [P1; blocked]

Layer: features/table-stakes inputs. Owner: **I**. Status: blocked: research export exists; real-line calibration and live routing unapproved

No active CFB prop model/list path. Outside-model CFB research is not live scoring. No same-standard calibration evidence or active CFB event rows in master.db. Superseding prior no-model statement: native research model/export now exists; it is not live/admitted. I real rushing sample is165/32/3 and fails certification.

**Evidence:** `models/v2/runtime.py:7`; `outside_models/espn.py:11`; `research/loop_runs/form_audit_2026-10-30/GAP_AUDIT.md`; `research/loop_runs/nflcfb_2026-10-30/C_SUMMARY.md`

**Close:** Join both-sided timely market spread/total; derive team total with correct home sign; test exposure/script residual against current model, not prior failed generic blowout formula. Apply the common promotion gate; retain incumbent on failure.

**Testable now:** inventory/code audit now; prospective validation needs data. **Data budget:** Planning target: >=200 unique graded contracts and >=30 games across >=14 PT slate dates per affected market/side; NFL/CFB >=8 game weeks and >=100 games. These are collection budgets, not sufficient power or promotion guarantees.

K begins actualDabble/ESPNfootball/status/QBdepthchart capture; I currenttarget context guard implemented but0certifiedhistoricalasofjoined rows. No football model promotion.

### INPUT-CFB-07 — CFB / all supported venues [P1; blocked]

Layer: features/table-stakes inputs. Owner: **I**. Status: blocked: research export exists; real-line calibration and live routing unapproved

No active CFB prop model/list path. Outside-model CFB research is not live scoring. No same-standard calibration evidence or active CFB event rows in master.db. Superseding prior no-model statement: native research model/export now exists; it is not live/admitted. I real rushing sample is165/32/3 and fails certification.

**Evidence:** `models/v2/runtime.py:7`; `outside_models/espn.py:11`; `research/loop_runs/form_audit_2026-10-30/GAP_AUDIT.md`; `research/loop_runs/nflcfb_2026-10-30/C_SUMMARY.md`

**Close:** Use dated schedule/team city/arena and timezone-aware rest/travel; flag missing itineraries, do not call city distance actual travel. Apply the common promotion gate; retain incumbent on failure.

**Testable now:** inventory/code audit now; prospective validation needs data. **Data budget:** Planning target: >=200 unique graded contracts and >=30 games across >=14 PT slate dates per affected market/side; NFL/CFB >=8 game weeks and >=100 games. These are collection budgets, not sufficient power or promotion guarantees.

K begins actualDabble/ESPNfootball/status/QBdepthchart capture; I currenttarget context guard implemented but0certifiedhistoricalasofjoined rows. No football model promotion.

### INPUT-CFB-08 — CFB / all supported venues [P1; blocked]

Layer: features/table-stakes inputs. Owner: **I**. Status: blocked: research export exists; real-line calibration and live routing unapproved

No active CFB prop model/list path. Outside-model CFB research is not live scoring. No same-standard calibration evidence or active CFB event rows in master.db. Superseding prior no-model statement: native research model/export now exists; it is not live/admitted. I real rushing sample is165/32/3 and fails certification.

**Evidence:** `models/v2/runtime.py:7`; `outside_models/espn.py:11`; `research/loop_runs/form_audit_2026-10-30/GAP_AUDIT.md`; `research/loop_runs/nflcfb_2026-10-30/C_SUMMARY.md`

**Close:** Fit earlier-only pooled and shrunken player venue interaction; require incremental value over current global home indicator. Apply the common promotion gate; retain incumbent on failure.

**Testable now:** inventory/code audit now; prospective validation needs data. **Data budget:** Planning target: >=200 unique graded contracts and >=30 games across >=14 PT slate dates per affected market/side; NFL/CFB >=8 game weeks and >=100 games. These are collection budgets, not sufficient power or promotion guarantees.

K begins actualDabble/ESPNfootball/status/QBdepthchart capture; I currenttarget context guard implemented but0certifiedhistoricalasofjoined rows. No football model promotion.

### INPUT-CFB-10 — CFB / all supported venues [P1; blocked]

Layer: features/table-stakes inputs. Owner: **I**. Status: blocked: research export exists; real-line calibration and live routing unapproved

No active CFB prop model/list path. Outside-model CFB research is not live scoring. No same-standard calibration evidence or active CFB event rows in master.db. Superseding prior no-model statement: native research model/export now exists; it is not live/admitted. I real rushing sample is165/32/3 and fails certification.

**Evidence:** `models/v2/runtime.py:7`; `outside_models/espn.py:11`; `research/loop_runs/form_audit_2026-10-30/GAP_AUDIT.md`; `research/loop_runs/nflcfb_2026-10-30/C_SUMMARY.md`

**Close:** Capture stadium coordinates/roof plus issued hourly wind/gust/temp/precip before kickoff; outdoor-only adjustment; historical observed weather cannot stand in for issued forecast. Apply the common promotion gate; retain incumbent on failure.

**Testable now:** inventory/code audit now; prospective validation needs data. **Data budget:** Planning target: >=200 unique graded contracts and >=30 games across >=14 PT slate dates per affected market/side; NFL/CFB >=8 game weeks and >=100 games. These are collection budgets, not sufficient power or promotion guarantees.

K begins actualDabble/ESPNfootball/status/QBdepthchart capture; I currenttarget context guard implemented but0certifiedhistoricalasofjoined rows. No football model promotion.

### INPUT-CFB-11 — CFB / all supported venues [P1; blocked]

Layer: features/table-stakes inputs. Owner: **I**. Status: blocked: research export exists; real-line calibration and live routing unapproved

No active CFB prop model/list path. Outside-model CFB research is not live scoring. No same-standard calibration evidence or active CFB event rows in master.db. Superseding prior no-model statement: native research model/export now exists; it is not live/admitted. I real rushing sample is165/32/3 and fails certification.

**Evidence:** `models/v2/runtime.py:7`; `outside_models/espn.py:11`; `research/loop_runs/form_audit_2026-10-30/GAP_AUDIT.md`; `research/loop_runs/nflcfb_2026-10-30/C_SUMMARY.md`

**Close:** Capture exact-strike entry and pretip quote with receipt time; separate movement/CLV diagnostics from unvalidated projection input. Apply the common promotion gate; retain incumbent on failure.

**Testable now:** inventory/code audit now; prospective validation needs data. **Data budget:** Planning target: >=200 unique graded contracts and >=30 games across >=14 PT slate dates per affected market/side; NFL/CFB >=8 game weeks and >=100 games. These are collection budgets, not sufficient power or promotion guarantees.

K begins actualDabble/ESPNfootball/status/QBdepthchart capture; I currenttarget context guard implemented but0certifiedhistoricalasofjoined rows. No football model promotion.

### INPUT-CFB-12 — CFB / all supported venues [P1; blocked]

Layer: features/table-stakes inputs. Owner: **I**. Status: blocked: research export exists; real-line calibration and live routing unapproved

No active CFB prop model/list path. Outside-model CFB research is not live scoring. No same-standard calibration evidence or active CFB event rows in master.db. Superseding prior no-model statement: native research model/export now exists; it is not live/admitted. I real rushing sample is165/32/3 and fails certification.

**Evidence:** `models/v2/runtime.py:7`; `outside_models/espn.py:11`; `research/loop_runs/form_audit_2026-10-30/GAP_AUDIT.md`; `research/loop_runs/nflcfb_2026-10-30/C_SUMMARY.md`

**Close:** Retain hierarchical prior/shrinkage plus effective sample and predictive uncertainty; evaluate newcomers/role shifts separately without future survival filters. Apply the common promotion gate; retain incumbent on failure.

**Testable now:** inventory/code audit now; prospective validation needs data. **Data budget:** Planning target: >=200 unique graded contracts and >=30 games across >=14 PT slate dates per affected market/side; NFL/CFB >=8 game weeks and >=100 games. These are collection budgets, not sufficient power or promotion guarantees.

K begins actualDabble/ESPNfootball/status/QBdepthchart capture; I currenttarget context guard implemented but0certifiedhistoricalasofjoined rows. No football model promotion.

### INPUT-CFB-13 — CFB / all supported venues [P1; blocked]

Layer: features/table-stakes inputs. Owner: **I**. Status: blocked: research export exists; real-line calibration and live routing unapproved

No active CFB prop model/list path. Outside-model CFB research is not live scoring. No same-standard calibration evidence or active CFB event rows in master.db. Superseding prior no-model statement: native research model/export now exists; it is not live/admitted. I real rushing sample is165/32/3 and fails certification.

**Evidence:** `models/v2/runtime.py:7`; `outside_models/espn.py:11`; `research/loop_runs/form_audit_2026-10-30/GAP_AUDIT.md`; `research/loop_runs/nflcfb_2026-10-30/C_SUMMARY.md`

**Close:** Archive roster effective date/team identity; test exposure and rate reset separately on movers with pretrade history; abstain when target team cannot be verified. Apply the common promotion gate; retain incumbent on failure.

**Testable now:** inventory/code audit now; prospective validation needs data. **Data budget:** Planning target: >=200 unique graded contracts and >=30 games across >=14 PT slate dates per affected market/side; NFL/CFB >=8 game weeks and >=100 games. These are collection budgets, not sufficient power or promotion guarantees.

K begins actualDabble/ESPNfootball/status/QBdepthchart capture; I currenttarget context guard implemented but0certifiedhistoricalasofjoined rows. No football model promotion.

### INPUT-CFB-14 — CFB / all supported venues [P1; blocked]

Layer: features/table-stakes inputs. Owner: **I**. Status: blocked: research export exists; real-line calibration and live routing unapproved

No active CFB prop model/list path. Outside-model CFB research is not live scoring. No same-standard calibration evidence or active CFB event rows in master.db. Superseding prior no-model statement: native research model/export now exists; it is not live/admitted. I real rushing sample is165/32/3 and fails certification.

**Evidence:** `models/v2/runtime.py:7`; `outside_models/espn.py:11`; `research/loop_runs/form_audit_2026-10-30/GAP_AUDIT.md`; `research/loop_runs/nflcfb_2026-10-30/C_SUMMARY.md`

**Close:** Retain prior exact-contract empirical history as diagnostic; broad W43 and current gate attempts failed, so preregister only a new hypothesis on fresh dates. Apply the common promotion gate; retain incumbent on failure.

**Testable now:** inventory/code audit now; prospective validation needs data. **Data budget:** Planning target: >=200 unique graded contracts and >=30 games across >=14 PT slate dates per affected market/side; NFL/CFB >=8 game weeks and >=100 games. These are collection budgets, not sufficient power or promotion guarantees.

K begins actualDabble/ESPNfootball/status/QBdepthchart capture; I currenttarget context guard implemented but0certifiedhistoricalasofjoined rows. No football model promotion.

### INPUT-CFB-15 — CFB / all supported venues [P1; blocked]

Layer: features/table-stakes inputs. Owner: **I**. Status: blocked: research export exists; real-line calibration and live routing unapproved

No active CFB prop model/list path. Outside-model CFB research is not live scoring. No same-standard calibration evidence or active CFB event rows in master.db. Superseding prior no-model statement: native research model/export now exists; it is not live/admitted. I real rushing sample is165/32/3 and fails certification.

**Evidence:** `models/v2/runtime.py:7`; `outside_models/espn.py:11`; `research/loop_runs/form_audit_2026-10-30/GAP_AUDIT.md`; `research/loop_runs/nflcfb_2026-10-30/C_SUMMARY.md`

**Close:** Archive same-PT-date issued status/participation and cap evidence; injury gate remains on; model DNP/void and conditional-on-playing separately. Apply the common promotion gate; retain incumbent on failure.

**Testable now:** inventory/code audit now; prospective validation needs data. **Data budget:** Planning target: >=200 unique graded contracts and >=30 games across >=14 PT slate dates per affected market/side; NFL/CFB >=8 game weeks and >=100 games. These are collection budgets, not sufficient power or promotion guarantees.

K begins actualDabble/ESPNfootball/status/QBdepthchart capture; I currenttarget context guard implemented but0certifiedhistoricalasofjoined rows. No football model promotion.

### INPUT-CFB-16 — CFB / all supported venues [P1; blocked]

Layer: features/table-stakes inputs. Owner: **I**. Status: blocked: research export exists; real-line calibration and live routing unapproved

No active CFB prop model/list path. Outside-model CFB research is not live scoring. No same-standard calibration evidence or active CFB event rows in master.db. Superseding prior no-model statement: native research model/export now exists; it is not live/admitted. I real rushing sample is165/32/3 and fails certification.

**Evidence:** `models/v2/runtime.py:7`; `outside_models/espn.py:11`; `research/loop_runs/form_audit_2026-10-30/GAP_AUDIT.md`; `research/loop_runs/nflcfb_2026-10-30/C_SUMMARY.md`

**Close:** Archive announced starter/OL injuries/red-zone deployment at decision; compare role/opportunity increment on earlier games; no actual target-game QB snaps. Apply the common promotion gate; retain incumbent on failure.

**Testable now:** inventory/code audit now; prospective validation needs data. **Data budget:** Planning target: >=200 unique graded contracts and >=30 games across >=14 PT slate dates per affected market/side; NFL/CFB >=8 game weeks and >=100 games. These are collection budgets, not sufficient power or promotion guarantees.

K begins actualDabble/ESPNfootball/status/QBdepthchart capture; I currenttarget context guard implemented but0certifiedhistoricalasofjoined rows. No football model promotion.

### INPUT-CFB-17 — CFB / all supported venues [P1; blocked]

Layer: features/table-stakes inputs. Owner: **I**. Status: blocked: research export exists; real-line calibration and live routing unapproved

No active CFB prop model/list path. Outside-model CFB research is not live scoring. No same-standard calibration evidence or active CFB event rows in master.db. Superseding prior no-model statement: native research model/export now exists; it is not live/admitted. I real rushing sample is165/32/3 and fails certification.

**Evidence:** `models/v2/runtime.py:7`; `outside_models/espn.py:11`; `research/loop_runs/form_audit_2026-10-30/GAP_AUDIT.md`; `research/loop_runs/nflcfb_2026-10-30/C_SUMMARY.md`

**Close:** Capture announced role/snap caps and participation; test earlier-only exposure mixture and explicit void treatment. Apply the common promotion gate; retain incumbent on failure.

**Testable now:** inventory/code audit now; prospective validation needs data. **Data budget:** Planning target: >=200 unique graded contracts and >=30 games across >=14 PT slate dates per affected market/side; NFL/CFB >=8 game weeks and >=100 games. These are collection budgets, not sufficient power or promotion guarantees.

K begins actualDabble/ESPNfootball/status/QBdepthchart capture; I currenttarget context guard implemented but0certifiedhistoricalasofjoined rows. No football model promotion.

### INPUT-NBA-03 — NBA / all supported venues [P1; blocked]

Layer: features/table-stakes inputs. Owner: **H**. Status: open; closure needs ownerimplementation or fresh certified outcome evidence.

Daily pipeline constructs explicit OUT features, but selected ordinary v3_glm uses the clean columns excluding sensitive availability features. No active kept vacated artifact exists (PRA artifact research-only). News opportunity scanner is a separate paper book-anchor strategy, not this daily mean.

**Evidence:** `models/v2/market/v3_runner.py:113`; `research/loop_runs/form_audit_2026-10-30/GAP_AUDIT.md`; `research/loop_runs/form_audit_2026-10-30/B_SUMMARY.md`

**Close:** Archive confirmed active roster plus teammate absences and prior usage; estimate redistribution on earlier dates, with explicit missing confirmation and unchanged injury gate. Apply the common promotion gate; retain incumbent on failure.

**Testable now:** inventory/code audit now; prospective validation needs data. **Data budget:** Planning target: >=200 unique graded contracts and >=30 games across >=14 PT slate dates per affected market/side; NFL/CFB >=8 game weeks and >=100 games. These are collection budgets, not sufficient power or promotion guarantees.

H: no predictive model/selector promoted. Missing fresh current-incumbent, as-of deployment or exposure receipts remain blockers; existing features stay live. K begins game/role/line captures; no new forecast calibration promotion.

### INPUT-NBA-05 — NBA / all supported venues [P1; blocked]

Layer: features/table-stakes inputs. Owner: **H**. Status: open; closure needs ownerimplementation or fresh certified outcome evidence.

Historical team/opponent possession pace features live; current sportsbook total not a mean feature.

**Evidence:** `models/v2/nba/features.py:90`; `research/loop_runs/form_audit_2026-10-30/GAP_AUDIT.md`; `research/loop_runs/form_audit_2026-10-30/B_SUMMARY.md`

**Close:** Join issued current total and prior possession/play pace at forecast time; never replace independent Model with market probability; test incremental context. Apply the common promotion gate; retain incumbent on failure.

**Testable now:** inventory/code audit now; prospective validation needs data. **Data budget:** Planning target: >=200 unique graded contracts and >=30 games across >=14 PT slate dates per affected market/side; NFL/CFB >=8 game weeks and >=100 games. These are collection budgets, not sufficient power or promotion guarantees.

H: no predictive model/selector promoted. Missing fresh current-incumbent, as-of deployment or exposure receipts remain blockers; existing features stay live. K begins game/role/line captures; no new forecast calibration promotion.

### INPUT-NBA-06 — NBA / all supported venues [P1; blocked]

Layer: features/table-stakes inputs. Owner: **H**. Status: open; closure needs ownerimplementation or fresh certified outcome evidence.

Current cached spread/total annotates and gates some lists/combos; numeric minutes adjustment disabled. No implied-total daily mean feature.

**Evidence:** `engine/blowout.py:11`; `research/loop_runs/form_audit_2026-10-30/GAP_AUDIT.md`; `research/loop_runs/form_audit_2026-10-30/B_SUMMARY.md`

**Close:** Join both-sided timely market spread/total; derive team total with correct home sign; test exposure/script residual against current model, not prior failed generic blowout formula. Apply the common promotion gate; retain incumbent on failure.

**Testable now:** inventory/code audit now; prospective validation needs data. **Data budget:** Planning target: >=200 unique graded contracts and >=30 games across >=14 PT slate dates per affected market/side; NFL/CFB >=8 game weeks and >=100 games. These are collection budgets, not sufficient power or promotion guarantees.

H: no predictive model/selector promoted. Missing fresh current-incumbent, as-of deployment or exposure receipts remain blockers; existing features stay live. K begins game/role/line captures; no new forecast calibration promotion.

### INPUT-NBA-08 — NBA / all supported venues [P1; blocked]

Layer: features/table-stakes inputs. Owner: **H**. Status: open; closure needs ownerimplementation or fresh certified outcome evidence.

Home indicator enters model; no player-specific shrunken home/road production split.

**Evidence:** `models/v2/nba/features.py:87`; `research/loop_runs/form_audit_2026-10-30/GAP_AUDIT.md`; `research/loop_runs/form_audit_2026-10-30/B_SUMMARY.md`

**Close:** Fit earlier-only pooled and shrunken player venue interaction; require incremental value over current global home indicator. Apply the common promotion gate; retain incumbent on failure.

**Testable now:** inventory/code audit now; prospective validation needs data. **Data budget:** Planning target: >=200 unique graded contracts and >=30 games across >=14 PT slate dates per affected market/side; NFL/CFB >=8 game weeks and >=100 games. These are collection budgets, not sufficient power or promotion guarantees.

H: no predictive model/selector promoted. Missing fresh current-incumbent, as-of deployment or exposure receipts remain blockers; existing features stay live. K begins game/role/line captures; no new forecast calibration promotion.

### INPUT-NBA-11 — NBA / all supported venues [P1; blocked]

Layer: features/table-stakes inputs. Owner: **H**. Status: open; closure needs ownerimplementation or fresh certified outcome evidence.

CLV tracked after decision; exact-strike PMF is used now. Movement is not a projection input.

**Evidence:** `models/pick_tracking.py:16`; `research/loop_runs/form_audit_2026-10-30/GAP_AUDIT.md`; `research/loop_runs/form_audit_2026-10-30/B_SUMMARY.md`

**Close:** Capture exact-strike entry and pretip quote with receipt time; separate movement/CLV diagnostics from unvalidated projection input. Apply the common promotion gate; retain incumbent on failure.

**Testable now:** inventory/code audit now; prospective validation needs data. **Data budget:** Planning target: >=200 unique graded contracts and >=30 games across >=14 PT slate dates per affected market/side; NFL/CFB >=8 game weeks and >=100 games. These are collection budgets, not sufficient power or promotion guarantees.

H: no predictive model/selector promoted. Missing fresh current-incumbent, as-of deployment or exposure receipts remain blockers; existing features stay live. K begins game/role/line captures; no new forecast calibration promotion.

### INPUT-NBA-13 — NBA / all supported venues [P1; blocked]

Layer: features/table-stakes inputs. Owner: **H**. Status: open; closure needs ownerimplementation or fresh certified outcome evidence.

History keyed by player, carries prior-team rate/minutes across trades. Current roster chooses team/opponent; no new-team reset or adaptation interaction.

**Evidence:** `models/v2/nba/features.py:80`; `research/loop_runs/form_audit_2026-10-30/GAP_AUDIT.md`; `research/loop_runs/form_audit_2026-10-30/B_SUMMARY.md`

**Close:** Archive roster effective date/team identity; test exposure and rate reset separately on movers with pretrade history; abstain when target team cannot be verified. Apply the common promotion gate; retain incumbent on failure.

**Testable now:** inventory/code audit now; prospective validation needs data. **Data budget:** Planning target: >=200 unique graded contracts and >=30 games across >=14 PT slate dates per affected market/side; NFL/CFB >=8 game weeks and >=100 games. These are collection budgets, not sufficient power or promotion guarantees.

H: no predictive model/selector promoted. Missing fresh current-incumbent, as-of deployment or exposure receipts remain blockers; existing features stay live. K begins game/role/line captures; no new forecast calibration promotion.

### INPUT-NBA-14 — NBA / all supported venues [P1; blocked]

Layer: features/table-stakes inputs. Owner: **H**. Status: open; closure needs ownerimplementation or fresh certified outcome evidence.

PMF answers exact line; no empirical last3/5/10 exact-line history term. W43 broad posterior rejected; not a reason to promote it.

**Evidence:** `models/v2/runtime.py:87`; `research/loop_runs/form_audit_2026-10-30/GAP_AUDIT.md`; `research/loop_runs/form_audit_2026-10-30/B_SUMMARY.md`

**Close:** Retain prior exact-contract empirical history as diagnostic; broad W43 and current gate attempts failed, so preregister only a new hypothesis on fresh dates. Apply the common promotion gate; retain incumbent on failure.

**Testable now:** inventory/code audit now; prospective validation needs data. **Data budget:** Planning target: >=200 unique graded contracts and >=30 games across >=14 PT slate dates per affected market/side; NFL/CFB >=8 game weeks and >=100 games. These are collection budgets, not sufficient power or promotion guarantees.

H: no predictive model/selector promoted. Missing fresh current-incumbent, as-of deployment or exposure receipts remain blockers; existing features stay live. K begins game/role/line captures; no new forecast calibration promotion.

### INPUT-NBA-15 — NBA / all supported venues [P1; blocked]

Layer: features/table-stakes inputs. Owner: **H**. Status: open; closure needs ownerimplementation or fresh certified outcome evidence.

ESPN status snapshot; OUT zeroed and gate blocks injury statuses. Questionable participation/minute risk not explicitly modelled in mean. Tail uses generic historical availability where available.

**Evidence:** `models/v2/nba/predict_daily.py:123`; `research/loop_runs/form_audit_2026-10-30/GAP_AUDIT.md`; `research/loop_runs/form_audit_2026-10-30/B_SUMMARY.md`

**Close:** Archive same-PT-date issued status/participation and cap evidence; injury gate remains on; model DNP/void and conditional-on-playing separately. Apply the common promotion gate; retain incumbent on failure.

**Testable now:** inventory/code audit now; prospective validation needs data. **Data budget:** Planning target: >=200 unique graded contracts and >=30 games across >=14 PT slate dates per affected market/side; NFL/CFB >=8 game weeks and >=100 games. These are collection budgets, not sufficient power or promotion guarantees.

H: no predictive model/selector promoted. Missing fresh current-incumbent, as-of deployment or exposure receipts remain blockers; existing features stay live. K begins game/role/line captures; no new forecast calibration promotion.

### INPUT-NBA-16 — NBA / all supported venues [P1; blocked]

Layer: features/table-stakes inputs. Owner: **H**. Status: open; closure needs ownerimplementation or fresh certified outcome evidence.

Historical rest and absence proxy, no explicit current restriction or return ramp.

**Evidence:** `models/v2/nba/features.py:92`; `research/loop_runs/form_audit_2026-10-30/GAP_AUDIT.md`; `research/loop_runs/form_audit_2026-10-30/B_SUMMARY.md`

**Close:** Capture current starter/rotation and announced caps with first-seen time; predict exposure distribution, not observed target minutes. Apply the common promotion gate; retain incumbent on failure.

**Testable now:** inventory/code audit now; prospective validation needs data. **Data budget:** Planning target: >=200 unique graded contracts and >=30 games across >=14 PT slate dates per affected market/side; NFL/CFB >=8 game weeks and >=100 games. These are collection budgets, not sufficient power or promotion guarantees.

H: no predictive model/selector promoted. Missing fresh current-incumbent, as-of deployment or exposure receipts remain blockers; existing features stay live. K begins game/role/line captures; no new forecast calibration promotion.

### INPUT-NBA-17 — NBA / all supported venues [P1; blocked]

Layer: features/table-stakes inputs. Owner: **H**. Status: open; closure needs ownerimplementation or fresh certified outcome evidence.

Unconditional residual distribution absorbs historical variation; no explicit foul-risk, overtime probability or coach rotation mixture.

**Evidence:** `models/v2/market/p0.py:108`; `research/loop_runs/form_audit_2026-10-30/GAP_AUDIT.md`; `research/loop_runs/form_audit_2026-10-30/B_SUMMARY.md`

**Close:** Model prespecified pregame exposure/count mixture with foul/rotation/OT histories; compare distribution losses at actual strikes; never use target fouls. Apply the common promotion gate; retain incumbent on failure.

**Testable now:** inventory/code audit now; prospective validation needs data. **Data budget:** Planning target: >=200 unique graded contracts and >=30 games across >=14 PT slate dates per affected market/side; NFL/CFB >=8 game weeks and >=100 games. These are collection budgets, not sufficient power or promotion guarantees.

H: no predictive model/selector promoted. Missing fresh current-incumbent, as-of deployment or exposure receipts remain blockers; existing features stay live. K begins game/role/line captures; no new forecast calibration promotion.

### INPUT-NFL-01 — NFL / all supported venues [P1; blocked]

Layer: features/table-stakes inputs. Owner: **I**. Status: open; closure needs ownerimplementation or fresh certified outcome evidence.

Selected means use last3/8 and EWMA shares, opportunity/rate chains. No literal L5/L10 season weighting for every stat; new-team spell bounded365d.

**Evidence:** `models/v2/nfl/core.py:53`; `research/loop_runs/form_audit_2026-10-30/GAP_AUDIT.md`; `research/loop_runs/nflcfb_2026-10-30/N_SUMMARY.md`

**Close:** Separate per-minute/per-opportunity rate from exposure; retain known recent3/5/10 and season estimates; test a frozen residual correction rather than a hot-player blacklist. Apply the common promotion gate; retain incumbent on failure.

**Testable now:** inventory/code audit now; prospective validation needs data. **Data budget:** Planning target: >=200 unique graded contracts and >=30 games across >=14 PT slate dates per affected market/side; NFL/CFB >=8 game weeks and >=100 games. These are collection budgets, not sufficient power or promotion guarantees.

K begins actualDabble/ESPNfootball/status/QBdepthchart capture; I currenttarget context guard implemented but0certifiedhistoricalasofjoined rows. No football model promotion.

### INPUT-NFL-02 — NFL / all supported venues [P1; blocked]

Layer: features/table-stakes inputs. Owner: **I**. Status: open; closure needs ownerimplementation or fresh certified outcome evidence.

Prior snap3/8 EWMA and route proxy=dropbacks×snap share; no actual routes. Missing snap stats filled0.

**Evidence:** `models/v2/nfl/core.py:31`; `research/loop_runs/form_audit_2026-10-30/GAP_AUDIT.md`; `research/loop_runs/nflcfb_2026-10-30/N_SUMMARY.md`

**Close:** Capture actual prior snaps/routes/targets with source coverage flags; never encode missing as zero; target-game snap projections must use earlier information. Apply the common promotion gate; retain incumbent on failure.

**Testable now:** inventory/code audit now; prospective validation needs data. **Data budget:** Planning target: >=200 unique graded contracts and >=30 games across >=14 PT slate dates per affected market/side; NFL/CFB >=8 game weeks and >=100 games. These are collection budgets, not sufficient power or promotion guarantees.

K begins actualDabble/ESPNfootball/status/QBdepthchart capture; I currenttarget context guard implemented but0certifiedhistoricalasofjoined rows. No football model promotion.

### INPUT-NFL-03 — NFL / all supported venues [P1; blocked]

Layer: features/table-stakes inputs. Owner: **I**. Status: open; closure needs ownerimplementation or fresh certified outcome evidence.

ACT weekly roster does not establish game-day active. No kept NFL vacated artifact; current QB/OL/receiver absences not applied to other players means.

**Evidence:** `models/v2/nfl/predict_daily.py:55`; `research/loop_runs/form_audit_2026-10-30/GAP_AUDIT.md`; `research/loop_runs/nflcfb_2026-10-30/N_SUMMARY.md`

**Close:** Archive confirmed active roster plus teammate absences and prior usage; estimate redistribution on earlier dates, with explicit missing confirmation and unchanged injury gate. Apply the common promotion gate; retain incumbent on failure.

**Testable now:** inventory/code audit now; prospective validation needs data. **Data budget:** Planning target: >=200 unique graded contracts and >=30 games across >=14 PT slate dates per affected market/side; NFL/CFB >=8 game weeks and >=100 games. These are collection budgets, not sufficient power or promotion guarantees.

K begins actualDabble/ESPNfootball/status/QBdepthchart capture; I currenttarget context guard implemented but0certifiedhistoricalasofjoined rows. No football model promotion.

### INPUT-NFL-04 — NFL / all supported venues [P1; blocked]

Layer: features/table-stakes inputs. Owner: **I**. Status: open; closure needs ownerimplementation or fresh certified outcome evidence.

Selected *_no_dvp drops raw opponent target/yards and role DVP, but opponent_pass_epa remains. No current CB/coverage assignment.

**Evidence:** `models/v2/nfl/v3_features.py:35`; `research/loop_runs/form_audit_2026-10-30/GAP_AUDIT.md`; `research/loop_runs/nflcfb_2026-10-30/N_SUMMARY.md`

**Close:** Use shrinkage by stat/position/role and opponent strength from strictly prior games; separate actual line/coverage matchups from generic team rates. Apply the common promotion gate; retain incumbent on failure.

**Testable now:** inventory/code audit now; prospective validation needs data. **Data budget:** Planning target: >=200 unique graded contracts and >=30 games across >=14 PT slate dates per affected market/side; NFL/CFB >=8 game weeks and >=100 games. These are collection budgets, not sufficient power or promotion guarantees.

K begins actualDabble/ESPNfootball/status/QBdepthchart capture; I currenttarget context guard implemented but0certifiedhistoricalasofjoined rows. No football model promotion.

### INPUT-NFL-05 — NFL / all supported venues [P1; blocked]

Layer: features/table-stakes inputs. Owner: **I**. Status: open; closure needs ownerimplementation or fresh certified outcome evidence.

Historical attempts/passrate/dropbacks enter means. Selected no_dvp bundles omit total_line/implied_total as well as DVP fields; merely computing them in core does not make them live.

**Evidence:** `models/v2/nfl/core.py:58`; `research/loop_runs/form_audit_2026-10-30/GAP_AUDIT.md`; `research/loop_runs/nflcfb_2026-10-30/N_SUMMARY.md`

**Close:** Join issued current total and prior possession/play pace at forecast time; never replace independent Model with market probability; test incremental context. Apply the common promotion gate; retain incumbent on failure.

**Testable now:** inventory/code audit now; prospective validation needs data. **Data budget:** Planning target: >=200 unique graded contracts and >=30 games across >=14 PT slate dates per affected market/side; NFL/CFB >=8 game weeks and >=100 games. These are collection budgets, not sufficient power or promotion guarantees.

K begins actualDabble/ESPNfootball/status/QBdepthchart capture; I currenttarget context guard implemented but0certifiedhistoricalasofjoined rows. No football model promotion.

### INPUT-NFL-06 — NFL / all supported venues [P1; blocked]

Layer: features/table-stakes inputs. Owner: **I**. Status: open; closure needs ownerimplementation or fresh certified outcome evidence.

Core constructs imputed total44/spread0 and implied total, but selected artifact cols omit these. No live football blowout-risk adjustment.

**Evidence:** `models/v2/nfl/core.py:57`; `research/loop_runs/form_audit_2026-10-30/GAP_AUDIT.md`; `research/loop_runs/nflcfb_2026-10-30/N_SUMMARY.md`

**Close:** Join both-sided timely market spread/total; derive team total with correct home sign; test exposure/script residual against current model, not prior failed generic blowout formula. Apply the common promotion gate; retain incumbent on failure.

**Testable now:** inventory/code audit now; prospective validation needs data. **Data budget:** Planning target: >=200 unique graded contracts and >=30 games across >=14 PT slate dates per affected market/side; NFL/CFB >=8 game weeks and >=100 games. These are collection budgets, not sufficient power or promotion guarantees.

K begins actualDabble/ESPNfootball/status/QBdepthchart capture; I currenttarget context guard implemented but0certifiedhistoricalasofjoined rows. No football model promotion.

### INPUT-NFL-07 — NFL / all supported venues [P1; blocked]

Layer: features/table-stakes inputs. Owner: **I**. Status: open; closure needs ownerimplementation or fresh certified outcome evidence.

Rest days selected. No travel/time-zone/short-week interaction; B2B not a literal football schedule concept.

**Evidence:** `models/v2/nfl/core.py:55`; `research/loop_runs/form_audit_2026-10-30/GAP_AUDIT.md`; `research/loop_runs/nflcfb_2026-10-30/N_SUMMARY.md`

**Close:** Use dated schedule/team city/arena and timezone-aware rest/travel; flag missing itineraries, do not call city distance actual travel. Apply the common promotion gate; retain incumbent on failure.

**Testable now:** inventory/code audit now; prospective validation needs data. **Data budget:** Planning target: >=200 unique graded contracts and >=30 games across >=14 PT slate dates per affected market/side; NFL/CFB >=8 game weeks and >=100 games. These are collection budgets, not sufficient power or promotion guarantees.

K begins actualDabble/ESPNfootball/status/QBdepthchart capture; I currenttarget context guard implemented but0certifiedhistoricalasofjoined rows. No football model promotion.

### INPUT-NFL-08 — NFL / all supported venues [P1; blocked]

Layer: features/table-stakes inputs. Owner: **I**. Status: open; closure needs ownerimplementation or fresh certified outcome evidence.

Home indicator only, not player-specific shrinkage.

**Evidence:** `models/v2/nfl/core.py:50`; `research/loop_runs/form_audit_2026-10-30/GAP_AUDIT.md`; `research/loop_runs/nflcfb_2026-10-30/N_SUMMARY.md`

**Close:** Fit earlier-only pooled and shrunken player venue interaction; require incremental value over current global home indicator. Apply the common promotion gate; retain incumbent on failure.

**Testable now:** inventory/code audit now; prospective validation needs data. **Data budget:** Planning target: >=200 unique graded contracts and >=30 games across >=14 PT slate dates per affected market/side; NFL/CFB >=8 game weeks and >=100 games. These are collection budgets, not sufficient power or promotion guarantees.

K begins actualDabble/ESPNfootball/status/QBdepthchart capture; I currenttarget context guard implemented but0certifiedhistoricalasofjoined rows. No football model promotion.

### INPUT-NFL-10 — NFL / all supported venues [P1; blocked]

Layer: features/table-stakes inputs. Owner: **I**. Status: open; closure needs ownerimplementation or fresh certified outcome evidence.

Roof selected but wind/temp are averages of prior games, NOT the target stadium forecast. Wind may be relevant to both Less and More.

**Evidence:** `models/v2/nfl/core.py:67`; `research/loop_runs/form_audit_2026-10-30/GAP_AUDIT.md`; `research/loop_runs/nflcfb_2026-10-30/N_SUMMARY.md`

**Close:** Capture stadium coordinates/roof plus issued hourly wind/gust/temp/precip before kickoff; outdoor-only adjustment; historical observed weather cannot stand in for issued forecast. Apply the common promotion gate; retain incumbent on failure.

**Testable now:** inventory/code audit now; prospective validation needs data. **Data budget:** Planning target: >=200 unique graded contracts and >=30 games across >=14 PT slate dates per affected market/side; NFL/CFB >=8 game weeks and >=100 games. These are collection budgets, not sufficient power or promotion guarantees.

K begins actualDabble/ESPNfootball/status/QBdepthchart capture; I currenttarget context guard implemented but0certifiedhistoricalasofjoined rows. No football model promotion.

### INPUT-NFL-11 — NFL / all supported venues [P1; blocked]

Layer: features/table-stakes inputs. Owner: **I**. Status: open; closure needs ownerimplementation or fresh certified outcome evidence.

Tracked after event; not an independent prop mean feature. Future schedule lines can be missing and imputed before excluded by selected cols.

**Evidence:** `models/pick_tracking.py:16`; `research/loop_runs/form_audit_2026-10-30/GAP_AUDIT.md`; `research/loop_runs/nflcfb_2026-10-30/N_SUMMARY.md`

**Close:** Capture exact-strike entry and pretip quote with receipt time; separate movement/CLV diagnostics from unvalidated projection input. Apply the common promotion gate; retain incumbent on failure.

**Testable now:** inventory/code audit now; prospective validation needs data. **Data budget:** Planning target: >=200 unique graded contracts and >=30 games across >=14 PT slate dates per affected market/side; NFL/CFB >=8 game weeks and >=100 games. These are collection budgets, not sufficient power or promotion guarantees.

K begins actualDabble/ESPNfootball/status/QBdepthchart capture; I currenttarget context guard implemented but0certifiedhistoricalasofjoined rows. No football model promotion.

### INPUT-NFL-13 — NFL / all supported venues [P1; blocked]

Layer: features/table-stakes inputs. Owner: **I**. Status: open; closure needs ownerimplementation or fresh certified outcome evidence.

Contiguous same-team history resets on trade; no predictions until3 same-team games. QB fallback in v1 can carry cross-team attempt history.

**Evidence:** `models/v2/nfl/core.py:46`; `research/loop_runs/form_audit_2026-10-30/GAP_AUDIT.md`; `research/loop_runs/nflcfb_2026-10-30/N_SUMMARY.md`

**Close:** Archive roster effective date/team identity; test exposure and rate reset separately on movers with pretrade history; abstain when target team cannot be verified. Apply the common promotion gate; retain incumbent on failure.

**Testable now:** inventory/code audit now; prospective validation needs data. **Data budget:** Planning target: >=200 unique graded contracts and >=30 games across >=14 PT slate dates per affected market/side; NFL/CFB >=8 game weeks and >=100 games. These are collection budgets, not sufficient power or promotion guarantees.

K begins actualDabble/ESPNfootball/status/QBdepthchart capture; I currenttarget context guard implemented but0certifiedhistoricalasofjoined rows. No football model promotion.

### INPUT-NFL-14 — NFL / all supported venues [P1; blocked]

Layer: features/table-stakes inputs. Owner: **I**. Status: open; closure needs ownerimplementation or fresh certified outcome evidence.

No generic exact-line hit-rate input. v1 targets6 classifier counts prior>=6 only for that one market.

**Evidence:** `models/nfl.py:53`; `research/loop_runs/form_audit_2026-10-30/GAP_AUDIT.md`; `research/loop_runs/nflcfb_2026-10-30/N_SUMMARY.md`

**Close:** Retain prior exact-contract empirical history as diagnostic; broad W43 and current gate attempts failed, so preregister only a new hypothesis on fresh dates. Apply the common promotion gate; retain incumbent on failure.

**Testable now:** inventory/code audit now; prospective validation needs data. **Data budget:** Planning target: >=200 unique graded contracts and >=30 games across >=14 PT slate dates per affected market/side; NFL/CFB >=8 game weeks and >=100 games. These are collection budgets, not sufficient power or promotion guarantees.

K begins actualDabble/ESPNfootball/status/QBdepthchart capture; I currenttarget context guard implemented but0certifiedhistoricalasofjoined rows. No football model promotion.

### INPUT-NFL-15 — NFL / all supported venues [P1; blocked]

Layer: features/table-stakes inputs. Owner: **I**. Status: open; closure needs ownerimplementation or fresh certified outcome evidence.

Weekly ACT roster plus shared injury gate; NFL daily payload has no per-player current injury status. Missing feed can prevent strict soft admission.

**Evidence:** `models/v2/nfl/predict_daily.py:29`; `research/loop_runs/form_audit_2026-10-30/GAP_AUDIT.md`; `research/loop_runs/nflcfb_2026-10-30/N_SUMMARY.md`

**Close:** Archive same-PT-date issued status/participation and cap evidence; injury gate remains on; model DNP/void and conditional-on-playing separately. Apply the common promotion gate; retain incumbent on failure.

**Testable now:** inventory/code audit now; prospective validation needs data. **Data budget:** Planning target: >=200 unique graded contracts and >=30 games across >=14 PT slate dates per affected market/side; NFL/CFB >=8 game weeks and >=100 games. These are collection budgets, not sufficient power or promotion guarantees.

K begins actualDabble/ESPNfootball/status/QBdepthchart capture; I currenttarget context guard implemented but0certifiedhistoricalasofjoined rows. No football model promotion.

### INPUT-NFL-16 — NFL / all supported venues [P1; blocked]

Layer: features/table-stakes inputs. Owner: **I**. Status: open; closure needs ownerimplementation or fresh certified outcome evidence.

No explicit target-game starter-QB change, offensive line health, pass blocker matchup or TD/red-zone deployment term. Rich nfl_factors research is not selected daily prop scoring.

**Evidence:** `models/v2/nfl/v3_features.py:8`; `research/loop_runs/form_audit_2026-10-30/GAP_AUDIT.md`; `research/loop_runs/nflcfb_2026-10-30/N_SUMMARY.md`

**Close:** Archive announced starter/OL injuries/red-zone deployment at decision; compare role/opportunity increment on earlier games; no actual target-game QB snaps. Apply the common promotion gate; retain incumbent on failure.

**Testable now:** inventory/code audit now; prospective validation needs data. **Data budget:** Planning target: >=200 unique graded contracts and >=30 games across >=14 PT slate dates per affected market/side; NFL/CFB >=8 game weeks and >=100 games. These are collection budgets, not sufficient power or promotion guarantees.

K begins actualDabble/ESPNfootball/status/QBdepthchart capture; I currenttarget context guard implemented but0certifiedhistoricalasofjoined rows. No football model promotion.

### INPUT-NFL-17 — NFL / all supported venues [P1; blocked]

Layer: features/table-stakes inputs. Owner: **I**. Status: open; closure needs ownerimplementation or fresh certified outcome evidence.

No explicit cap or participation mixture; distributions reflect historical residuals.

**Evidence:** `models/v2/nfl/predict_daily.py:55`; `research/loop_runs/form_audit_2026-10-30/GAP_AUDIT.md`; `research/loop_runs/nflcfb_2026-10-30/N_SUMMARY.md`

**Close:** Capture announced role/snap caps and participation; test earlier-only exposure mixture and explicit void treatment. Apply the common promotion gate; retain incumbent on failure.

**Testable now:** inventory/code audit now; prospective validation needs data. **Data budget:** Planning target: >=200 unique graded contracts and >=30 games across >=14 PT slate dates per affected market/side; NFL/CFB >=8 game weeks and >=100 games. These are collection budgets, not sufficient power or promotion guarantees.

K begins actualDabble/ESPNfootball/status/QBdepthchart capture; I currenttarget context guard implemented but0certifiedhistoricalasofjoined rows. No football model promotion.

### INPUT-NHL-02 — NHL / all supported venues [P1; closed]

Layer: features/table-stakes inputs. Owner: **H**. Status: closed-partial: split missingness repaired from Oct31; current deployment still open

Split ES/PP/SH EWMA drives rate×TOI chain; missing complete_stats silently becomes zero for all three modes even with positive box total TOI. A6 isolates this defect.

**Evidence:** `models/v2/nhl/v3_features.py:40`; `research/loop_runs/form_audit_2026-10-30/GAP_AUDIT.md`; `models/nhl_split_toi.py`; `research/loop_runs/form_audit_2026-10-30/E_SUMMARY.md`; `research/loop_runs/form_audit_2026-10-30/MANTHA_CASE.md`

**Close:** Keep known-zero distinct from missing split TOI; retain total TOI and prior known ES/PP/SH shares; verify native-game identity and Oct31 repaired incumbent. Apply the common promotion gate; retain incumbent on failure.

**Testable now:** inventory/code audit now; prospective validation needs data. **Data budget:** Planning target: >=200 unique graded contracts and >=30 games across >=14 PT slate dates per affected market/side; NFL/CFB >=8 game weeks and >=100 games. These are collection budgets, not sufficient power or promotion guarantees.

H: no predictive model/selector promoted. Missing fresh current-incumbent, as-of deployment or exposure receipts remain blockers; existing features stay live. K begins game/role/line captures; no new forecast calibration promotion.

### INPUT-NHL-03 — NHL / all supported venues [P1; blocked]

Layer: features/table-stakes inputs. Owner: **H**. Status: open; closure needs ownerimplementation or fresh certified outcome evidence.

No kept NHL vacated artifact. Roster selection is conditional on participation, not confirmed active lines; injury gate may remove known OUTs, does not redistribute teammates usage.

**Evidence:** `models/v2/nhl/predict_daily.py:54`; `research/loop_runs/form_audit_2026-10-30/GAP_AUDIT.md`; `research/loop_runs/form_audit_2026-10-30/MANTHA_CASE.md`

**Close:** Archive confirmed active roster plus teammate absences and prior usage; estimate redistribution on earlier dates, with explicit missing confirmation and unchanged injury gate. Apply the common promotion gate; retain incumbent on failure.

**Testable now:** inventory/code audit now; prospective validation needs data. **Data budget:** Planning target: >=200 unique graded contracts and >=30 games across >=14 PT slate dates per affected market/side; NFL/CFB >=8 game weeks and >=100 games. These are collection budgets, not sufficient power or promotion guarantees.

H: no predictive model/selector promoted. Missing fresh current-incumbent, as-of deployment or exposure receipts remain blockers; existing features stay live. K begins game/role/line captures; no new forecast calibration promotion.

### INPUT-NHL-04 — NHL / all supported venues [P1; blocked]

Layer: features/table-stakes inputs. Owner: **H**. Status: open; closure needs ownerimplementation or fresh certified outcome evidence.

Opponent rolling shots/goals allowed and save rate are included; no opponent-vs-forward/defense scoring split, penalty-kill matchup or line matching.

**Evidence:** `models/v2/nhl/core.py:49`; `research/loop_runs/form_audit_2026-10-30/GAP_AUDIT.md`; `research/loop_runs/form_audit_2026-10-30/MANTHA_CASE.md`

**Close:** Use shrinkage by stat/position/role and opponent strength from strictly prior games; separate actual line/coverage matchups from generic team rates. Apply the common promotion gate; retain incumbent on failure.

**Testable now:** inventory/code audit now; prospective validation needs data. **Data budget:** Planning target: >=200 unique graded contracts and >=30 games across >=14 PT slate dates per affected market/side; NFL/CFB >=8 game weeks and >=100 games. These are collection budgets, not sufficient power or promotion guarantees.

H: no predictive model/selector promoted. Missing fresh current-incumbent, as-of deployment or exposure receipts remain blockers; existing features stay live. K begins game/role/line captures; no new forecast calibration promotion.

### INPUT-NHL-05 — NHL / all supported venues [P1; blocked]

Layer: features/table-stakes inputs. Owner: **H**. Status: open; closure needs ownerimplementation or fresh certified outcome evidence.

Rolling shots/goals proxy pace. No current game-total input in the selected model. nhl_situ/R2 has richer research-only context.

**Evidence:** `models/v2/nhl/core.py:53`; `research/loop_runs/form_audit_2026-10-30/GAP_AUDIT.md`; `research/loop_runs/form_audit_2026-10-30/MANTHA_CASE.md`

**Close:** Join issued current total and prior possession/play pace at forecast time; never replace independent Model with market probability; test incremental context. Apply the common promotion gate; retain incumbent on failure.

**Testable now:** inventory/code audit now; prospective validation needs data. **Data budget:** Planning target: >=200 unique graded contracts and >=30 games across >=14 PT slate dates per affected market/side; NFL/CFB >=8 game weeks and >=100 games. These are collection budgets, not sufficient power or promotion guarantees.

H: no predictive model/selector promoted. Missing fresh current-incumbent, as-of deployment or exposure receipts remain blockers; existing features stay live. K begins game/role/line captures; no new forecast calibration promotion.

### INPUT-NHL-06 — NHL / all supported venues [P1; blocked]

Layer: features/table-stakes inputs. Owner: **H**. Status: open; closure needs ownerimplementation or fresh certified outcome evidence.

No live team scoring total or moneyline strength context in the points projection. NBA-only blowout helper returns empty NHL risk.

**Evidence:** `engine/blowout.py:55`; `research/loop_runs/form_audit_2026-10-30/GAP_AUDIT.md`; `research/loop_runs/form_audit_2026-10-30/MANTHA_CASE.md`

**Close:** Join both-sided timely market spread/total; derive team total with correct home sign; test exposure/script residual against current model, not prior failed generic blowout formula. Apply the common promotion gate; retain incumbent on failure.

**Testable now:** inventory/code audit now; prospective validation needs data. **Data budget:** Planning target: >=200 unique graded contracts and >=30 games across >=14 PT slate dates per affected market/side; NFL/CFB >=8 game weeks and >=100 games. These are collection budgets, not sufficient power or promotion guarantees.

H: no predictive model/selector promoted. Missing fresh current-incumbent, as-of deployment or exposure receipts remain blockers; existing features stay live. K begins game/role/line captures; no new forecast calibration promotion.

### INPUT-NHL-08 — NHL / all supported venues [P1; blocked]

Layer: features/table-stakes inputs. Owner: **H**. Status: open; closure needs ownerimplementation or fresh certified outcome evidence.

Home indicator, no individual venue-specific scoring split. Rink bias lives in research-only nhl_situ/R2.

**Evidence:** `models/v2/nhl/core.py:36`; `research/loop_runs/form_audit_2026-10-30/GAP_AUDIT.md`; `research/loop_runs/form_audit_2026-10-30/MANTHA_CASE.md`

**Close:** Fit earlier-only pooled and shrunken player venue interaction; require incremental value over current global home indicator. Apply the common promotion gate; retain incumbent on failure.

**Testable now:** inventory/code audit now; prospective validation needs data. **Data budget:** Planning target: >=200 unique graded contracts and >=30 games across >=14 PT slate dates per affected market/side; NFL/CFB >=8 game weeks and >=100 games. These are collection budgets, not sufficient power or promotion guarantees.

H: no predictive model/selector promoted. Missing fresh current-incumbent, as-of deployment or exposure receipts remain blockers; existing features stay live. K begins game/role/line captures; no new forecast calibration promotion.

### INPUT-NHL-09 — NHL / all supported venues [P1; blocked]

Layer: features/table-stakes inputs. Owner: **H**. Status: open; closure needs ownerimplementation or fresh certified outcome evidence.

predict_daily calls state.make(goalie=None). Current artifact columns also exclude goalie_prior_sv/goalie_known. Team save rate is a proxy, not confirmation.

**Evidence:** `models/v2/nhl/predict_daily.py:49`; `research/loop_runs/form_audit_2026-10-30/GAP_AUDIT.md`; `research/loop_runs/form_audit_2026-10-30/MANTHA_CASE.md`

**Close:** Archive confirmed target-game starter and backup status; use goalie strength known before game; unknown stays unknown, no target save percentage. Apply the common promotion gate; retain incumbent on failure.

**Testable now:** inventory/code audit now; prospective validation needs data. **Data budget:** Planning target: >=200 unique graded contracts and >=30 games across >=14 PT slate dates per affected market/side; NFL/CFB >=8 game weeks and >=100 games. These are collection budgets, not sufficient power or promotion guarantees.

H: no predictive model/selector promoted. Missing fresh current-incumbent, as-of deployment or exposure receipts remain blockers; existing features stay live. K begins game/role/line captures; no new forecast calibration promotion.

### INPUT-NHL-10 — NHL / all supported venues [P1; blocked]

Layer: features/table-stakes inputs. Owner: **H**. Status: open; closure needs ownerimplementation or fresh certified outcome evidence.

PP role is prior-history inferred rank, not confirmed current unit. Absent PP TOI becomes0 and cannot prove no power-play role.

**Evidence:** `models/v2/nhl/v3_features.py:17`; `research/loop_runs/form_audit_2026-10-30/GAP_AUDIT.md`; `research/loop_runs/form_audit_2026-10-30/MANTHA_CASE.md`

**Close:** Archive current confirmed unit/linemates and actual historical PP time; distinguish inferred rank from confirmed assignment; test prior-only deployment residual. Apply the common promotion gate; retain incumbent on failure.

**Testable now:** inventory/code audit now; prospective validation needs data. **Data budget:** Planning target: >=200 unique graded contracts and >=30 games across >=14 PT slate dates per affected market/side; NFL/CFB >=8 game weeks and >=100 games. These are collection budgets, not sufficient power or promotion guarantees.

H: no predictive model/selector promoted. Missing fresh current-incumbent, as-of deployment or exposure receipts remain blockers; existing features stay live. K begins game/role/line captures; no new forecast calibration promotion.

### INPUT-NHL-12 — NHL / all supported venues [P1; blocked]

Layer: features/table-stakes inputs. Owner: **H**. Status: open; closure needs ownerimplementation or fresh certified outcome evidence.

Exact-line pricing/CLV captured, movement not a points mean feature. Dabble line_shift has LIVE_VALIDATED=False.

**Evidence:** `engine/line_shift.py:14`; `research/loop_runs/form_audit_2026-10-30/GAP_AUDIT.md`; `research/loop_runs/form_audit_2026-10-30/MANTHA_CASE.md`

**Close:** Capture exact-strike entry and pretip quote with receipt time; separate movement/CLV diagnostics from unvalidated projection input. Apply the common promotion gate; retain incumbent on failure.

**Testable now:** inventory/code audit now; prospective validation needs data. **Data budget:** Planning target: >=200 unique graded contracts and >=30 games across >=14 PT slate dates per affected market/side; NFL/CFB >=8 game weeks and >=100 games. These are collection budgets, not sufficient power or promotion guarantees.

H: no predictive model/selector promoted. Missing fresh current-incumbent, as-of deployment or exposure receipts remain blockers; existing features stay live. K begins game/role/line captures; no new forecast calibration promotion.

### INPUT-NHL-14 — NHL / all supported venues [P1; blocked]

Layer: features/table-stakes inputs. Owner: **H**. Status: open; closure needs ownerimplementation or fresh certified outcome evidence.

Player ID histories carry across teams/seasons. Season mean filters season, not team. PP peers use latest team, not actual current linemates. Mantha prior PIT production carries into NJD.

**Evidence:** `models/v2/nhl/core.py:35`; `research/loop_runs/form_audit_2026-10-30/GAP_AUDIT.md`; `research/loop_runs/form_audit_2026-10-30/MANTHA_CASE.md`

**Close:** Archive roster effective date/team identity; test exposure and rate reset separately on movers with pretrade history; abstain when target team cannot be verified. Apply the common promotion gate; retain incumbent on failure.

**Testable now:** inventory/code audit now; prospective validation needs data. **Data budget:** Planning target: >=200 unique graded contracts and >=30 games across >=14 PT slate dates per affected market/side; NFL/CFB >=8 game weeks and >=100 games. These are collection budgets, not sufficient power or promotion guarantees.

H: no predictive model/selector promoted. Missing fresh current-incumbent, as-of deployment or exposure receipts remain blockers; existing features stay live. K begins game/role/line captures; no new forecast calibration promotion.

### INPUT-NHL-15 — NHL / all supported venues [P1; blocked]

Layer: features/table-stakes inputs. Owner: **H**. Status: open; closure needs ownerimplementation or fresh certified outcome evidence.

No empirical zero-point frequency term/gate in live ranking. Existing recent points counts differ from games-with-any-point.

**Evidence:** `models/v2/nhl/core.py:46`; `research/loop_runs/form_audit_2026-10-30/GAP_AUDIT.md`; `research/loop_runs/form_audit_2026-10-30/MANTHA_CASE.md`

**Close:** Retain prior exact-contract empirical history as diagnostic; broad W43 and current gate attempts failed, so preregister only a new hypothesis on fresh dates. Apply the common promotion gate; retain incumbent on failure.

**Testable now:** inventory/code audit now; prospective validation needs data. **Data budget:** Planning target: >=200 unique graded contracts and >=30 games across >=14 PT slate dates per affected market/side; NFL/CFB >=8 game weeks and >=100 games. These are collection budgets, not sufficient power or promotion guarantees.

H: no predictive model/selector promoted. Missing fresh current-incumbent, as-of deployment or exposure receipts remain blockers; existing features stay live. K begins game/role/line captures; no new forecast calibration promotion.

### INPUT-NHL-16 — NHL / all supported venues [P1; blocked]

Layer: features/table-stakes inputs. Owner: **H**. Status: open; closure needs ownerimplementation or fresh certified outcome evidence.

Shared injury status and explicit confirmed lineup gate in strict combos; roster in daily prediction is not confirmed active participation. Ranked unders allow unknown lineup.

**Evidence:** `unders_list.py:127`; `research/loop_runs/form_audit_2026-10-30/GAP_AUDIT.md`; `research/loop_runs/form_audit_2026-10-30/MANTHA_CASE.md`

**Close:** Archive same-PT-date issued status/participation and cap evidence; injury gate remains on; model DNP/void and conditional-on-playing separately. Apply the common promotion gate; retain incumbent on failure.

**Testable now:** inventory/code audit now; prospective validation needs data. **Data budget:** Planning target: >=200 unique graded contracts and >=30 games across >=14 PT slate dates per affected market/side; NFL/CFB >=8 game weeks and >=100 games. These are collection budgets, not sufficient power or promotion guarantees.

H: no predictive model/selector promoted. Missing fresh current-incumbent, as-of deployment or exposure receipts remain blockers; existing features stay live. K begins game/role/line captures; no new forecast calibration promotion.

### INPUT-NHL-17 — NHL / all supported venues [P1; blocked]

Layer: features/table-stakes inputs. Owner: **H**. Status: open; closure needs ownerimplementation or fresh certified outcome evidence.

No confirmed linemate or on-ice scoring partnership feature. Historical PP peer rank is not a line-combination model.

**Evidence:** `models/v2/nhl/v3_features.py:16`; `research/loop_runs/form_audit_2026-10-30/GAP_AUDIT.md`; `research/loop_runs/form_audit_2026-10-30/MANTHA_CASE.md`

**Close:** Capture confirmed target lines/PP units and earlier on-ice pair exposure; test deployability and residual point/SOG value. Apply the common promotion gate; retain incumbent on failure.

**Testable now:** inventory/code audit now; prospective validation needs data. **Data budget:** Planning target: >=200 unique graded contracts and >=30 games across >=14 PT slate dates per affected market/side; NFL/CFB >=8 game weeks and >=100 games. These are collection budgets, not sufficient power or promotion guarantees.

H: no predictive model/selector promoted. Missing fresh current-incumbent, as-of deployment or exposure receipts remain blockers; existing features stay live. K begins game/role/line captures; no new forecast calibration promotion.

### INPUT-NHL-18 — NHL / all supported venues [P1; blocked]

Layer: features/table-stakes inputs. Owner: **H**. Status: open; closure needs ownerimplementation or fresh certified outcome evidence.

Historical outcomes absorb these events; no explicit live EN/OT or pull-risk term. nhl_situ team_features computes pull_secs/en_gf only in research.

**Evidence:** `models/nhl_situ/features.py:75`; `research/loop_runs/form_audit_2026-10-30/GAP_AUDIT.md`; `research/loop_runs/form_audit_2026-10-30/MANTHA_CASE.md`

**Close:** Separate regulation/OT/empty-net event histories and pregame state probabilities; validate low-count tails before any point adjustment. Apply the common promotion gate; retain incumbent on failure.

**Testable now:** inventory/code audit now; prospective validation needs data. **Data budget:** Planning target: >=200 unique graded contracts and >=30 games across >=14 PT slate dates per affected market/side; NFL/CFB >=8 game weeks and >=100 games. These are collection budgets, not sufficient power or promotion guarantees.

H: no predictive model/selector promoted. Missing fresh current-incumbent, as-of deployment or exposure receipts remain blockers; existing features stay live. K begins game/role/line captures; no new forecast calibration promotion.

### INPUT-Prop-More/Less-03 — Prop More/Less / all supported venues [P1; later]

Layer: features/table-stakes inputs. Owner: **LATER**. Status: open

Inherited daily distribution has history, but no universal recent-line-hit sanity check or missing-exposure fail-closed rule across More/Less routes.

**Evidence:** `top_lists.py:250`; `research/loop_runs/form_audit_2026-10-30/GAP_AUDIT.md`; `data/iteration/pick_scorecard.md`

**Close:** Separate per-minute/per-opportunity rate from exposure; retain known recent3/5/10 and season estimates; test a frozen residual correction rather than a hot-player blacklist. Apply the common promotion gate; retain incumbent on failure.

**Testable now:** inventory/code audit now; prospective validation needs data. **Data budget:** Planning target: >=200 unique graded contracts and >=30 games across >=14 PT slate dates per affected market/side; NFL/CFB >=8 game weeks and >=100 games. These are collection budgets, not sufficient power or promotion guarantees.

K begins game/role/line captures; no new forecast calibration promotion.

### INPUT-Prop-More/Less-04 — Prop More/Less / all supported venues [P1; later]

Layer: features/table-stakes inputs. Owner: **LATER**. Status: open

Injury gate blocks explicit statuses; strict combo participation gates differ from ranked unders (unknown allowed). Separate news_opp paper strategy cannot be credited as model-wide redistribution.

**Evidence:** `engine/news_opp.py:19`; `research/loop_runs/form_audit_2026-10-30/GAP_AUDIT.md`; `data/iteration/pick_scorecard.md`

**Close:** Archive confirmed active roster plus teammate absences and prior usage; estimate redistribution on earlier dates, with explicit missing confirmation and unchanged injury gate. Apply the common promotion gate; retain incumbent on failure.

**Testable now:** inventory/code audit now; prospective validation needs data. **Data budget:** Planning target: >=200 unique graded contracts and >=30 games across >=14 PT slate dates per affected market/side; NFL/CFB >=8 game weeks and >=100 games. These are collection budgets, not sufficient power or promotion guarantees.

K begins game/role/line captures; no new forecast calibration promotion.

### INPUT-Prop-More/Less-05 — Prop More/Less / all supported venues [P1; later]

Layer: features/table-stakes inputs. Owner: **LATER**. Status: open

Inherited only if selected artifact uses it; book comparison is not equivalent to independent model feature. NHL total/team total missing, NFL selected removes line fields.

**Evidence:** `top_lists.py:274`; `research/loop_runs/form_audit_2026-10-30/GAP_AUDIT.md`; `data/iteration/pick_scorecard.md`

**Close:** Archive issued-before-decision Opponent / pace / totals / implied scoring with source/time/identity; fit one prespecified residual increment on strictly earlier PT dates; run the common promotion gate, retaining incumbent on failure.

**Testable now:** inventory/code audit now; prospective validation needs data. **Data budget:** Planning target: >=200 unique graded contracts and >=30 games across >=14 PT slate dates per affected market/side; NFL/CFB >=8 game weeks and >=100 games. These are collection budgets, not sufficient power or promotion guarantees.

K begins game/role/line captures; no new forecast calibration promotion.

### INPUT-Prop-More/Less-06 — Prop More/Less / all supported venues [P1; later]

Layer: features/table-stakes inputs. Owner: **LATER**. Status: open

Daily mean inherits sport-specific coverage; blanket NBA B2B gates are selection policy. No uniform football/hockey fatigue model.

**Evidence:** `engine/parlay_rules.py:30`; `research/loop_runs/form_audit_2026-10-30/GAP_AUDIT.md`; `data/iteration/pick_scorecard.md`

**Close:** Use dated schedule/team city/arena and timezone-aware rest/travel; flag missing itineraries, do not call city distance actual travel. Apply the common promotion gate; retain incumbent on failure.

**Testable now:** inventory/code audit now; prospective validation needs data. **Data budget:** Planning target: >=200 unique graded contracts and >=30 games across >=14 PT slate dates per affected market/side; NFL/CFB >=8 game weeks and >=100 games. These are collection budgets, not sufficient power or promotion guarantees.

K begins game/role/line captures; no new forecast calibration promotion.

### INPUT-Prop-More/Less-07 — Prop More/Less / all supported venues [P1; later]

Layer: features/table-stakes inputs. Owner: **LATER**. Status: open

Confirmed IN participation distinct from goalie confirmation/PP unit. Neither current goalie nor actual PP1 is supplied to points scorer.

**Evidence:** `engine/parlay_rules.py:72`; `research/loop_runs/form_audit_2026-10-30/GAP_AUDIT.md`; `data/iteration/pick_scorecard.md`

**Close:** Archive issued-before-decision NHL goalie / PP evidence with source/time/identity; fit one prespecified residual increment on strictly earlier PT dates; run the common promotion gate, retaining incumbent on failure.

**Testable now:** inventory/code audit now; prospective validation needs data. **Data budget:** Planning target: >=200 unique graded contracts and >=30 games across >=14 PT slate dates per affected market/side; NFL/CFB >=8 game weeks and >=100 games. These are collection budgets, not sufficient power or promotion guarantees.

K begins game/role/line captures; no new forecast calibration promotion.

### INPUT-Prop-More/Less-08 — Prop More/Less / all supported venues [P1; later]

Layer: features/table-stakes inputs. Owner: **LATER**. Status: open

No target-game weather adjustment in generic More/Less pipeline. NFL past weather is not forecast.

**Evidence:** `models/v2/nfl/core.py:69`; `research/loop_runs/form_audit_2026-10-30/GAP_AUDIT.md`; `data/iteration/pick_scorecard.md`

**Close:** Capture stadium coordinates/roof plus issued hourly wind/gust/temp/precip before kickoff; outdoor-only adjustment; historical observed weather cannot stand in for issued forecast. Apply the common promotion gate; retain incumbent on failure.

**Testable now:** inventory/code audit now; prospective validation needs data. **Data budget:** Planning target: >=200 unique graded contracts and >=30 games across >=14 PT slate dates per affected market/side; NFL/CFB >=8 game weeks and >=100 games. These are collection budgets, not sufficient power or promotion guarantees.

K begins game/role/line captures; no new forecast calibration promotion.

### INPUT-Prop-More/Less-09 — Prop More/Less / all supported venues [P1; blocked]

Layer: features/table-stakes inputs. Owner: **H**. Status: open; closure needs ownerimplementation or fresh certified outcome evidence.

all100 uses tail maps; unders ranks cal_blend; picks uses registry market-safety blend. NHL points has no fitted tail map (proxy fallback), NFL no fitted league map falls raw. Historical studies use inconsistent 1000/2000/3000 resamples/date clusters; not evidence of this standing 5000 game-paired standard.

**Evidence:** `engine/tail_runtime.py:37`; `research/loop_runs/form_audit_2026-10-30/GAP_AUDIT.md`; `data/iteration/pick_scorecard.md`

**Close:** Archive issued-before-decision Calibration / equal sport standard with source/time/identity; fit one prespecified residual increment on strictly earlier PT dates; run the common promotion gate, retaining incumbent on failure.

**Testable now:** inventory/code audit now; prospective validation needs data. **Data budget:** Planning target: >=200 unique graded contracts and >=30 games across >=14 PT slate dates per affected market/side; NFL/CFB >=8 game weeks and >=100 games. These are collection budgets, not sufficient power or promotion guarantees.

K begins game/role/line captures; no new forecast calibration promotion.

### INPUT-Prop-More/Less-10 — Prop More/Less / all supported venues [P1; later]

Layer: features/table-stakes inputs. Owner: **LATER**. Status: open

Official Less board requires prior qualified market; current builder report() qualification reads full graded history, not an as-of-date training API. Paper slips have separate earlier-date qualification. Bespoke slip path in prohibited active directory uninspected.

**Evidence:** `unders_list.py:50`; `research/loop_runs/form_audit_2026-10-30/GAP_AUDIT.md`; `data/iteration/pick_scorecard.md`

**Close:** Archive issued-before-decision Selection qualification / Best-N with source/time/identity; fit one prespecified residual increment on strictly earlier PT dates; run the common promotion gate, retaining incumbent on failure.

**Testable now:** inventory/code audit now; prospective validation needs data. **Data budget:** Planning target: >=200 unique graded contracts and >=30 games across >=14 PT slate dates per affected market/side; NFL/CFB >=8 game weeks and >=100 games. These are collection budgets, not sufficient power or promotion guarantees.

K begins game/role/line captures; no new forecast calibration promotion.

### INPUT-Prop-More/Less-11 — Prop More/Less / all supported venues [P1; later]

Layer: features/table-stakes inputs. Owner: **LATER**. Status: open

CLV tracking live; line_shift repricer report-only with LIVE_VALIDATED=False. Exact strike mismatch handling is not independent movement signal.

**Evidence:** `engine/line_shift.py:14`; `research/loop_runs/form_audit_2026-10-30/GAP_AUDIT.md`; `data/iteration/pick_scorecard.md`

**Close:** Capture exact-strike entry and pretip quote with receipt time; separate movement/CLV diagnostics from unvalidated projection input. Apply the common promotion gate; retain incumbent on failure.

**Testable now:** inventory/code audit now; prospective validation needs data. **Data budget:** Planning target: >=200 unique graded contracts and >=30 games across >=14 PT slate dates per affected market/side; NFL/CFB >=8 game weeks and >=100 games. These are collection budgets, not sufficient power or promotion guarantees.

K begins game/role/line captures; no new forecast calibration promotion.

### INPUT-Prop-More/Less-12 — Prop More/Less / all supported venues [P1; later]

Layer: features/table-stakes inputs. Owner: **LATER**. Status: open

NBA observed history metadata implemented; other leagues unknown. Player-name roster matching/date fallback can carry yesterday distribution without exact event/team freshness assertion.

**Evidence:** `models/history_metadata.py:36`; `research/loop_runs/form_audit_2026-10-30/GAP_AUDIT.md`; `data/iteration/pick_scorecard.md`

**Close:** Retain hierarchical prior/shrinkage plus effective sample and predictive uncertainty; evaluate newcomers/role shifts separately without future survival filters. Apply the common promotion gate; retain incumbent on failure.

**Testable now:** inventory/code audit now; prospective validation needs data. **Data budget:** Planning target: >=200 unique graded contracts and >=30 games across >=14 PT slate dates per affected market/side; NFL/CFB >=8 game weeks and >=100 games. These are collection budgets, not sufficient power or promotion guarantees.

K begins game/role/line captures; no new forecast calibration promotion.

### INPUT-Prop-More/Less-13 — Prop More/Less / all supported venues [P1; later]

Layer: features/table-stakes inputs. Owner: **LATER**. Status: open

No universal empirical line hit-rate or frequency-vs-model check; W43 rejected broad posterior, so missing is an unvalidated hypothesis rather than instruction to hard-code form.

**Evidence:** `top_lists.py:250`; `research/loop_runs/form_audit_2026-10-30/GAP_AUDIT.md`; `data/iteration/pick_scorecard.md`

**Close:** Retain prior exact-contract empirical history as diagnostic; broad W43 and current gate attempts failed, so preregister only a new hypothesis on fresh dates. Apply the common promotion gate; retain incumbent on failure.

**Testable now:** inventory/code audit now; prospective validation needs data. **Data budget:** Planning target: >=200 unique graded contracts and >=30 games across >=14 PT slate dates per affected market/side; NFL/CFB >=8 game weeks and >=100 games. These are collection budgets, not sufficient power or promotion guarantees.

K begins game/role/line captures; no new forecast calibration promotion.

### INPUT-Prop-More/Less-14 — Prop More/Less / all supported venues [P1; later]

Layer: features/table-stakes inputs. Owner: **LATER**. Status: open

OUT filtered; strict soft gate needs fresh same-PT-date feed. Generic DNP multiplier differs from conditional-on-participation PMF and is not a current minute cap.

**Evidence:** `engine/injury_gate.py:68`; `research/loop_runs/form_audit_2026-10-30/GAP_AUDIT.md`; `data/iteration/pick_scorecard.md`

**Close:** Archive same-PT-date issued status/participation and cap evidence; injury gate remains on; model DNP/void and conditional-on-playing separately. Apply the common promotion gate; retain incumbent on failure.

**Testable now:** inventory/code audit now; prospective validation needs data. **Data budget:** Planning target: >=200 unique graded contracts and >=30 games across >=14 PT slate dates per affected market/side; NFL/CFB >=8 game weeks and >=100 games. These are collection budgets, not sufficient power or promotion guarantees.

K begins game/role/line captures; no new forecast calibration promotion.

### INPUT-Prop-More/Less-15 — Prop More/Less / all supported venues [P1; later]

Layer: features/table-stakes inputs. Owner: **LATER**. Status: open

Venue exact pricing and payout table exist; paper ticket standard payout verification and one-game cap matter. Marginal calibration cannot validate a joint ticket.

**Evidence:** `engine/dabble_less_slips.py:104`; `research/loop_runs/form_audit_2026-10-30/GAP_AUDIT.md`; `data/iteration/pick_scorecard.md`

**Close:** Archive issued-before-decision Venue payout / strike / dependency with source/time/identity; fit one prespecified residual increment on strictly earlier PT dates; run the common promotion gate, retaining incumbent on failure.

**Testable now:** inventory/code audit now; prospective validation needs data. **Data budget:** Planning target: >=200 unique graded contracts and >=30 games across >=14 PT slate dates per affected market/side; NFL/CFB >=8 game weeks and >=100 games. These are collection budgets, not sufficient power or promotion guarantees.

K begins game/role/line captures; no new forecast calibration promotion.

### INPUT-Prop-More/Less-16 — Prop More/Less / all supported venues [P1; later]

Layer: features/table-stakes inputs. Owner: **LATER**. Status: open

No universal causal model for these risks; distributional historical variation is not explicit situational evidence.

**Evidence:** `models/v2/market/p0.py:7`; `research/loop_runs/form_audit_2026-10-30/GAP_AUDIT.md`; `data/iteration/pick_scorecard.md`

**Close:** Archive issued-before-decision Starting lineups / foul trouble / EN / OT with source/time/identity; fit one prespecified residual increment on strictly earlier PT dates; run the common promotion gate, retaining incumbent on failure.

**Testable now:** inventory/code audit now; prospective validation needs data. **Data budget:** Planning target: >=200 unique graded contracts and >=30 games across >=14 PT slate dates per affected market/side; NFL/CFB >=8 game weeks and >=100 games. These are collection budgets, not sufficient power or promotion guarantees.

K begins game/role/line captures; no new forecast calibration promotion.

### INPUT-Prop-More/Less-17 — Prop More/Less / all supported venues [P1; later]

Layer: features/table-stakes inputs. Owner: **LATER**. Status: open

model_prob tries slate date then previous date without bounding generated age or requiring player team/event match to target row. Tail probability transformations cannot repair stale deployment.

**Evidence:** `top_lists.py:256`; `research/loop_runs/form_audit_2026-10-30/GAP_AUDIT.md`; `data/iteration/pick_scorecard.md`

**Close:** Archive issued-before-decision Stale daily projection / team-event consistency with source/time/identity; fit one prespecified residual increment on strictly earlier PT dates; run the common promotion gate, retaining incumbent on failure.

**Testable now:** inventory/code audit now; prospective validation needs data. **Data budget:** Planning target: >=200 unique graded contracts and >=30 games across >=14 PT slate dates per affected market/side; NFL/CFB >=8 game weeks and >=100 games. These are collection budgets, not sufficient power or promotion guarantees.

K begins game/role/line captures; no new forecast calibration promotion.

### KALSHI-COMBO-QUOTE — All sports / Kalshi combos [P1; blocked]

Layer: combo/parlay payout math. Owner: **I**. Status: blocked: actual combo receipt unavailable under allowed capture

Individual leg asks do not establish actual combo executable price or joint edge; no RFQ authorized.

**Evidence:** `engine/parlay_rules.py`; `research/loop_runs/fix_2026-10-29/DEEP_SUMMARY.md`

**Close:** Keep hypothetical pricing explicit; require actual operator-provided historical combo receipt for EV grading; never manufacture execution from independent asks.

**Testable now:** yes: audit/test available. **Data budget:** >=200 unique affected contracts, >=30 games, >=14 PT dates; extend until both loss CIs and selector gate pass

### KALSHI-PRICE — All sports / Kalshi props [P1; capture started]

Layer: line capture/CLV. Owner: **K**. Status: capture started: K10601supplementalrawfootballmarkets; eventstartjoins unverified and rejected by loader Concurrent M adds join_kalshi_events with unique sport/team/date identity and cutoff tests; actual matched coverage remains subject to its final summary.

Quote probability is not independent Model; stale ask, spread, depth, threshold N+ vs over N, fee and mapping affect net edge.

**Evidence:** `recorder/kalshi_alt.py`; `engine/book_floor.py`; `engine/parlay_rules.py`; `research/loop_runs/gap_register_2026-10-30/K_SUMMARY.md`; `scripts/capture_gap_load.py:join_kalshi_events`; `tests/test_gap_m_hooks.py:test_kalshi_schedule_identity_and_cutoff`

**Close:** Retain exact YES/NO bid/ask/time/depth/rules, map N+ to>=N, reject stale/post-start/unsupported; compare against fee-inclusive executable asks without RFQs.

**Testable now:** yes: audit/test available. **Data budget:** >=14 days/>=100 events matched snapshots/outcomes;0 games semantics tests

### NBA-DJJ — NBA threes / More and Less [P1; blocked]

Layer: calibration. Owner: **H**. Status: open; closure needs ownerimplementation or fresh certified outcome evidence.

DJJ Less1.5 had Model63.7%, actual3 on3/5 shooting,28 minutes; weak low-count tail can lose early.

**Evidence:** `research/loop_runs/postmortem_wave27_2026-10-28/POSTMORTEM.md`; `research/loop_runs/wave29_2026-10-29/W38_SUMMARY.md`

**Close:** Stratify attempt volume/zero mass/role and threes tails; test distribution increment vs current model; do not fit a player blacklist from bust.

**Testable now:** yes: audit/test available. **Data budget:** >=200 unique affected contracts, >=30 games, >=14 PT dates; extend until both loss CIs and selector gate pass

### NBA-FEATURE-FAILED — NBA / points rebounds assists threes PRA [P1; tested-failed]

Layer: features/table-stakes inputs. Owner: **H**. Status: tested-failed

Nine feature groups and combined tested; no promotion; game-lines subset also failed ranking safety.

**Evidence:** `research/loop_runs/form_audit_2026-10-30/B_SUMMARY.md`; `research/loop_runs/form_audit_2026-10-30/B_results.json`

**Close:** Retain incumbent; capture missing current role/minute caps and real issued lines; reserve fresh dates before another hypothesis.

**Testable now:** yes: audit/test available. **Data budget:** >=200 unique affected contracts, >=30 games, >=14 PT dates; extend until both loss CIs and selector gate pass

Attributed measurement: `{"n": 3298, "games": 28, "dates": 4, "brier_gain": 0.000867, "brier_ci": [-0.001178, 0.00291], "logloss_gain": 0.001286, "logloss_ci": [-0.003431, 0.005954], "ece_before": 0.031342, "ece_after": 0.029551, "source": "research/loop_runs/form_audit_2026-10-30/B_SUMMARY.md"}`

### NHL-FEATURE-FAILED — NHL / points and SOG More/Less [P1; tested-failed]

Layer: features/table-stakes inputs. Owner: **H**. Status: tested-failed

Form/TOI/PP/opponent/trade/shrink/spread increments fail; comparator was Honest replay, not exact current raw.

**Evidence:** `research/loop_runs/form_audit_2026-10-30/C_SUMMARY.md`

**Close:** Do not rerun exposed recipes as new evidence; capture current deployment and archive exact served estimator; new holdout needed.

**Testable now:** yes: audit/test available. **Data budget:** >=200 unique affected contracts, >=30 games, >=14 PT dates; extend until both loss CIs and selector gate pass

### NHL-FORM-GATE — NHL points Less0.5 [P1; tested-failed]

Layer: selection rules. Owner: **H**. Status: tested-failed: H E-reconstructed top10 falls1.96pp CI[-8.79,0]pp; shortfall1date

Mantha recent form was already present. >=3 positive games/L5 catches case, but gate70/hot-form selectors failed promotion.

**Evidence:** `research/loop_runs/form_audit_2026-10-30/MANTHA_CASE.md`; `research/loop_runs/form_audit_2026-10-30/A_SUMMARY.md`; `research/loop_runs/form_audit_2026-10-30/E_SUMMARY.md`; `research/loop_runs/gap_register_2026-10-30/H_SUMMARY.md`

**Close:** Retain incumbent after TOI fix; test only preregistered selector against fresh eligible top-N and repaired incumbent.

**Testable now:** yes: audit/test available. **Data budget:** >=200 unique affected contracts, >=30 games, >=14 PT dates; extend until both loss CIs and selector gate pass

### OBSERVABILITY-REJECTIONS — All sports / all venues [P1; blocked]

Layer: selection rules. Owner: **H**. Status: open; closure needs ownerimplementation or fresh certified outcome evidence.

Denominator of rejected/unsupported/stale/injured legs is needed to distinguish zero eligible from missing feed and to evaluate selection changes; frozen selected rows alone cannot reconstruct opportunity pool.

**Evidence:** `engine/parlay_rules.py:admission_reasons`

**Close:** Immutable decision receipt with eligible pool, every gate/rejection reason, selected rank and model_incumbent; replay exact top-N without mutating old snapshots.

**Testable now:** yes for code/receipt correctness; predictive certification requires sufficient fresh outcomes. **Data budget:** >=14freshslates/>=100games; selection bootstrap requires opportunity pools both arms

### OPS-DATE-IDENTITY — All sports / all venues [P1; blocked]

Layer: pipeline/ops. Owner: **H**. Status: open; closure needs ownerimplementation or fresh certified outcome evidence.

Registry derives ET/UTC dates while promotion/training policy is PT; no current mismatch demonstrated, but DST/near-midnight mapping and event/team trades require explicit invariants.

**Evidence:** `models/registry.py:_dates`; `research/loop_runs/gap_register_2026-10-30/R_OPS_HEALTH.md`

**Close:** Record canonical event_id,start_utc,event_date_pt,player/team and serving payload date; test PST/PDT/ET midnight and Nov1 fallback; no fixed -7 offset in generic new paths.

**Testable now:** yes for code/receipt correctness; predictive certification requires sufficient fresh outcomes. **Data budget:** 0games deterministic tests

### OPS-EMPTY-FREEZE — All sports / frozen lists [P1; blocked]

Layer: pipeline/ops. Owner: **H**. Status: open; closure needs ownerimplementation or fresh certified outcome evidence.

Kalshi loop invokes rebuild_freezes and logs empty Oct31 snapshots while tonight still running; future zero snapshots need explicit eligibility/refresh semantics; not established corruption.

**Evidence:** `data/kalshi_refresh_loop.log`; `scripts/kalshi_refresh_loop.sh`; `scripts/rebuild_freezes.py`

**Close:** Audit immutable version policy and empty-result explanations; alert when expected eligible events yield no legs; never rewrite existing frozen lists to fix.

**Testable now:** yes: audit/test available. **Data budget:** >=200 unique affected contracts, >=30 games, >=14 PT dates; extend until both loss CIs and selector gate pass

### OPS-ROUTINES — All sports / all venues [P1; later]

Layer: pipeline/ops/routines. Owner: **LATER**. Status: later: K2newworkers running; external routine/reboot scheduling still unverified

Live process list is not durable reboot scheduling or proof every expected sport/date capture ran; no routines directory in repo.

**Evidence:** `research/loop_runs/gap_register_2026-10-30/R_DATA_HEALTH.json`; `scripts/kalshi_refresh_loop.sh`; `recorder/schedule.py`; `research/loop_runs/nflcfb_2026-10-30/S_SUMMARY.md`; `research/loop_runs/gap_register_2026-10-30/K_SUMMARY.md`

**Close:** Document existing cadence, last useful rows, expected-event coverage and empty reasons; operator installs reviewed schedule after deterministic dry-run, no routine/cron edits this wave.

**Testable now:** yes: audit/test available. **Data budget:** 0 games for deterministic ops checks;14days end-to-end monitoring

### PAYOUT-EXACT-API — Dabble DK PrizePicks / paper explicitentryschedules [P1; closed]

Layer: combo/parlay payout math. Owner: **I**. Status: closed: standalonepaperexactmath only; no live builder rewired

Earlier arbitrary/marginal approximations now have a separate exactpaperAPI; broader live callers and unknown schedules remain separate gaps.

**Evidence:** `research/loop_runs/gap_register_2026-10-30/I_SUMMARY.md`; `parlay_lab/payout_math.py`; `dabble_payouts.py:exact_leg_qualification`; `research/loop_runs/gap_register_2026-10-30/I_PAYOUT_RESULTS.json`

**Close:** Completed explicit fullhitcountschedule Poisson-binomial EV, conditionalA+Bp roots, swapEVroot, unattainable=None, owner16table, DKYes/max8, boostbasis and explicitFlex math. Keep inputs/independence assumption visible; do not promote ranking from arithmetic.

**Testable now:** I standalone math/adapter tests passed; R finalfullsuite1785passed. No statistical promotion implied.. **Data budget:** 0 outcome games for exact arithmetic; actual schedule and dependence evidence still required for realentryEV

### PLATFORM-TRANSFER — All sports / Dabble DK PrizePicks Kalshi [P1; blocked]

Layer: calibration. Owner: **H**. Status: open; closure needs ownerimplementation or fresh certified outcome evidence.

Dabble strike/side/model panel and Kalshi floor calibrated tails cannot be transferred to Goblins/Demons, DK N+, or unobserved alternate strikes without validation.

**Evidence:** `research/loop_runs/slips_2026-10-30/build_slips.py`

**Close:** Report per-venue/contract/strike/role out-of-sample calibration and matched exact strike market comparator; prohibit proxy quote/line from carrying real-venue eligibility.

**Testable now:** yes for code/receipt correctness; predictive certification requires sufficient fresh outcomes. **Data budget:** >=200unique actual contracts per venue/family/side;>=30games/14dates then extend for tail power

### PP-PAYOUT — All sports / PrizePicks Goblins Demons Flex [P1; blocked]

Layer: combo/parlay payout math. Owner: **I**. Status: blocked: I genericexactpaper math implemented; actual adjusted/promoentryterms incomplete; no eligibility wiring

Special picks alter payout/side eligibility; Flex partial-hit/void/reboot and same-game rules require full entry schedule, not product of odds.

**Evidence:** `research/loop_runs/slips_2026-10-30/build_flex.py`; `picks.py`; `picks_view.py`; `research/loop_runs/gap_register_2026-10-30/I_SUMMARY.md`; `research/loop_runs/gap_register_2026-10-30/I_PAYOUT_MATH.md`

**Close:** Version actual entry payout tables by leg types/count; exact outcome/push/void enumeration; unknown combinations abstain; do not infer Demon odds from difficulty.

**Testable now:** yes: audit/test available. **Data budget:** 0 games for math; verified public/operator receipt for every supported payout family

### PROJECTION-GUARD — NBA NHL NFL / all venues [P1; closed]

Layer: pipeline/ops. Owner: **H**. Status: closed-effective-2026-10-31

Wave F has age/team/event and integer Under correctness guards scheduled Oct31; historical affected graded rows0, no accuracy gain claim.

**Evidence:** `research/loop_runs/form_audit_2026-10-30/F_SUMMARY.md`; `engine/projection_guard.py`; `models/registry.py`; `research/loop_runs/gap_register_2026-10-30/H_SUMMARY.md`

**Close:** Verify default-ON switches and Oct31 boundary on future receipts; preserve incumbent and fail closed on stale/mismatch; no historical predictive promotion claim.

**Testable now:** yes: audit/test available. **Data budget:** 0 games for deterministic boundary regression; prospective missingness/grade monitoring

### SEMANTICS-PUSH — All sports / integer strikes all venues [P1; blocked]

Layer: grading/receipts. Owner: **H**. Status: open; closure needs ownerimplementation or fresh certified outcome evidence.

More>k, Less<k, YES>=N and push/void/reduced-entry outcomes differ. Integer Under guard repaired Oct31 but each platform contract still needs coherent masses.

**Evidence:** `models/registry.py:prop_side_prob`

**Close:** Use explicit win/loss/push probabilities and platform settlement rules; no universal p_less=1-p_more on integer strikes; deterministic PMF/quantile and refund tests.

**Testable now:** yes for code/receipt correctness; predictive certification requires sufficient fresh outcomes. **Data budget:** 0 games for semantics tests;>=200 actual integer contracts to assess calibrated conditional win rates

### SHARED-PREREG — All sports / all venues [P1; later]

Layer: calibration. Owner: **LATER**. Status: open

Repeated exposed holdouts/multiple candidate screens are not fresh evidence; old CONTRACT1000/date-bootstrap recipes weaker than current5000/game standard.

**Evidence:** `models/v2/CONTRACT.md`; `research/NEGATIVE_RESULTS.md`; `research/loop_runs/form_audit_2026-10-30/B_SUMMARY.md`

**Close:** Use R_PREREG.md before any new outcome inspection; lock candidates/cutoffs/fit dates/test cohort and current-incumbent hashes; disclose historical exposure and do not rerun dead ends as discovery.

**Testable now:** yes: audit/test available. **Data budget:** >=200 unique affected contracts, >=30 games, >=14 PT dates; extend until both loss CIs and selector gate pass

### TAIL-UNCERTAINTY — All sports / all venues More/Less [P1; blocked]

Layer: calibration. Owner: **H**. Status: open; closure needs ownerimplementation or fresh certified outcome evidence.

85%+ and97% claims need bin-specific uncertainty; broad hit/ECE or pseudo-line gains do not certify individual tails.

**Evidence:** `data/iteration/pick_scorecard.md`; `top_lists.py`; `research/loop_runs/fix_2026-10-29/DEEP_SUMMARY.md`

**Close:** Report bin n/games/dates, mean claim/actual and game-cluster intervals; abstain unproven cells; log denied opportunities and reliability by side/market/role.

**Testable now:** yes: audit/test available. **Data budget:** >=200 unique affected contracts, >=30 games, >=14 PT dates; extend until both loss CIs and selector gate pass

### INPUT-NBA-01 — NBA / all supported venues [P2; closed]

Layer: features/table-stakes inputs. Owner: **H**. Status: Existing input is implemented; incremental predictive value unvalidated,not a new promotion.

Selected v3 GLMs receive prior10, per-minute last5/25, EWMA half-lives3/7/14; PRA selects last5 minutes × all-history rate with150 pseudo-minutes (the p0 docstring says same-season, but implementation uses all h). Weights were selected historically, not tailored to tonight.

**Evidence:** `models/v2/nba/v3_features.py:24`; `research/loop_runs/form_audit_2026-10-30/GAP_AUDIT.md`; `research/loop_runs/form_audit_2026-10-30/B_SUMMARY.md`

**Close:** Separate per-minute/per-opportunity rate from exposure; retain known recent3/5/10 and season estimates; test a frozen residual correction rather than a hot-player blacklist. Apply the common promotion gate; retain incumbent on failure.

**Testable now:** yes: existing-path verification; prospective drift monitoring. **Data budget:** Planning target: >=200 unique graded contracts and >=30 games across >=14 PT slate dates per affected market/side; NFL/CFB >=8 game weeks and >=100 games. These are collection budgets, not sufficient power or promotion guarantees.

H: no predictive model/selector promoted. Missing fresh current-incumbent, as-of deployment or exposure receipts remain blockers; existing features stay live. K begins game/role/line captures; no new forecast calibration promotion.

### INPUT-NBA-02 — NBA / all supported venues [P2; closed]

Layer: features/table-stakes inputs. Owner: **H**. Status: Existing input is implemented; incremental predictive value unvalidated,not a new promotion.

Last3/5/10/25 minutes, min_std10, starter rate and shrinkage; no current coach-reported minute cap.

**Evidence:** `models/v2/nba/features.py:93`; `research/loop_runs/form_audit_2026-10-30/GAP_AUDIT.md`; `research/loop_runs/form_audit_2026-10-30/B_SUMMARY.md`

**Close:** Capture current starter/rotation and announced caps with first-seen time; predict exposure distribution, not observed target minutes. Apply the common promotion gate; retain incumbent on failure.

**Testable now:** yes: existing-path verification; prospective drift monitoring. **Data budget:** Planning target: >=200 unique graded contracts and >=30 games across >=14 PT slate dates per affected market/side; NFL/CFB >=8 game weeks and >=100 games. These are collection budgets, not sufficient power or promotion guarantees.

H: no predictive model/selector promoted. Missing fresh current-incumbent, as-of deployment or exposure receipts remain blockers; existing features stay live. K begins game/role/line captures; no new forecast calibration promotion.

### INPUT-NBA-04 — NBA / all supported venues [P2; closed]

Layer: features/table-stakes inputs. Owner: **H**. Status: Existing input is implemented; incremental predictive value unvalidated,not a new promotion.

Prior25 position G/F/C allowed per possession shrunk with500 possessions. Crude positions and no individual matchup assignment.

**Evidence:** `models/v2/nba/features.py:106`; `research/loop_runs/form_audit_2026-10-30/GAP_AUDIT.md`; `research/loop_runs/form_audit_2026-10-30/B_SUMMARY.md`

**Close:** Use shrinkage by stat/position/role and opponent strength from strictly prior games; separate actual line/coverage matchups from generic team rates. Apply the common promotion gate; retain incumbent on failure.

**Testable now:** yes: existing-path verification; prospective drift monitoring. **Data budget:** Planning target: >=200 unique graded contracts and >=30 games across >=14 PT slate dates per affected market/side; NFL/CFB >=8 game weeks and >=100 games. These are collection budgets, not sufficient power or promotion guarantees.

H: no predictive model/selector promoted. Missing fresh current-incumbent, as-of deployment or exposure receipts remain blockers; existing features stay live. K begins game/role/line captures; no new forecast calibration promotion.

### INPUT-NBA-07 — NBA / all supported venues [P2; closed]

Layer: features/table-stakes inputs. Owner: **H**. Status: Existing input is implemented; incremental predictive value unvalidated,not a new promotion.

Rest/B2B plus travel_km/east_zones/three_in_four in selected feature set; city defaults and missing codes remain. nba_situ notes are context-only.

**Evidence:** `models/v2/nba/v3_features.py:15`; `research/loop_runs/form_audit_2026-10-30/GAP_AUDIT.md`; `research/loop_runs/form_audit_2026-10-30/B_SUMMARY.md`

**Close:** Use dated schedule/team city/arena and timezone-aware rest/travel; flag missing itineraries, do not call city distance actual travel. Apply the common promotion gate; retain incumbent on failure.

**Testable now:** yes: existing-path verification; prospective drift monitoring. **Data budget:** Planning target: >=200 unique graded contracts and >=30 games across >=14 PT slate dates per affected market/side; NFL/CFB >=8 game weeks and >=100 games. These are collection budgets, not sufficient power or promotion guarantees.

H: no predictive model/selector promoted. Missing fresh current-incumbent, as-of deployment or exposure receipts remain blockers; existing features stay live. K begins game/role/line captures; no new forecast calibration promotion.

### INPUT-NBA-12 — NBA / all supported venues [P2; closed]

Layer: features/table-stakes inputs. Owner: **H**. Status: Existing input is implemented; incremental predictive value unvalidated,not a new promotion.

Per-minute150/100 pseudo-minutes, pooled position-role priors, cold-start roster flag and list abstention. Predictive uncertainty explicitly unvalidated.

**Evidence:** `models/v2/nba/v3_features.py:27`; `research/loop_runs/form_audit_2026-10-30/GAP_AUDIT.md`; `research/loop_runs/form_audit_2026-10-30/B_SUMMARY.md`

**Close:** Retain hierarchical prior/shrinkage plus effective sample and predictive uncertainty; evaluate newcomers/role shifts separately without future survival filters. Apply the common promotion gate; retain incumbent on failure.

**Testable now:** yes: existing-path verification; prospective drift monitoring. **Data budget:** Planning target: >=200 unique graded contracts and >=30 games across >=14 PT slate dates per affected market/side; NFL/CFB >=8 game weeks and >=100 games. These are collection budgets, not sufficient power or promotion guarantees.

H: no predictive model/selector promoted. Missing fresh current-incumbent, as-of deployment or exposure receipts remain blockers; existing features stay live. K begins game/role/line captures; no new forecast calibration promotion.

### INPUT-NFL-12 — NFL / all supported venues [P2; closed]

Layer: features/table-stakes inputs. Owner: **I**. Status: Existing input is implemented; incremental predictive value unvalidated,not a new promotion.

Same-team minimum3 games, target/catch/yards shrinkage. Excludes new-team first3 rather than reliably projecting them.

**Evidence:** `models/v2/nfl/core.py:49`; `research/loop_runs/form_audit_2026-10-30/GAP_AUDIT.md`; `research/loop_runs/nflcfb_2026-10-30/N_SUMMARY.md`

**Close:** Retain hierarchical prior/shrinkage plus effective sample and predictive uncertainty; evaluate newcomers/role shifts separately without future survival filters. Apply the common promotion gate; retain incumbent on failure.

**Testable now:** yes: existing-path verification; prospective drift monitoring. **Data budget:** Planning target: >=200 unique graded contracts and >=30 games across >=14 PT slate dates per affected market/side; NFL/CFB >=8 game weeks and >=100 games. These are collection budgets, not sufficient power or promotion guarantees.

K begins actualDabble/ESPNfootball/status/QBdepthchart capture; I currenttarget context guard implemented but0certifiedhistoricalasofjoined rows. No football model promotion.

### INPUT-NHL-01 — NHL / all supported venues [P2; closed]

Layer: features/table-stakes inputs. Owner: **H**. Status: Existing input is implemented; incremental predictive value unvalidated,not a new promotion.

All last3/5/10/20 stat and TOI averages, EWMs, season means, and shrunk rate×TOI h3/7/14 enter current selected v3_glm. Mantha last5 scoring is not absent.

**Evidence:** `models/v2/nhl/core.py:38`; `research/loop_runs/form_audit_2026-10-30/GAP_AUDIT.md`; `research/loop_runs/form_audit_2026-10-30/MANTHA_CASE.md`

**Close:** Separate per-minute/per-opportunity rate from exposure; retain known recent3/5/10 and season estimates; test a frozen residual correction rather than a hot-player blacklist. Apply the common promotion gate; retain incumbent on failure.

**Testable now:** yes: existing-path verification; prospective drift monitoring. **Data budget:** Planning target: >=200 unique graded contracts and >=30 games across >=14 PT slate dates per affected market/side; NFL/CFB >=8 game weeks and >=100 games. These are collection budgets, not sufficient power or promotion guarantees.

H: no predictive model/selector promoted. Missing fresh current-incumbent, as-of deployment or exposure receipts remain blockers; existing features stay live. K begins game/role/line captures; no new forecast calibration promotion.

### INPUT-NHL-07 — NHL / all supported venues [P2; closed]

Layer: features/table-stakes inputs. Owner: **H**. Status: Existing input is implemented; incremental predictive value unvalidated,not a new promotion.

Team and opponent rest/B2B plus arena distance/east zones live; not a validated fatigue adjustment per player.

**Evidence:** `models/v2/nhl/v3_features.py:29`; `research/loop_runs/form_audit_2026-10-30/GAP_AUDIT.md`; `research/loop_runs/form_audit_2026-10-30/MANTHA_CASE.md`

**Close:** Use dated schedule/team city/arena and timezone-aware rest/travel; flag missing itineraries, do not call city distance actual travel. Apply the common promotion gate; retain incumbent on failure.

**Testable now:** yes: existing-path verification; prospective drift monitoring. **Data budget:** Planning target: >=200 unique graded contracts and >=30 games across >=14 PT slate dates per affected market/side; NFL/CFB >=8 game weeks and >=100 games. These are collection budgets, not sufficient power or promotion guarantees.

H: no predictive model/selector promoted. Missing fresh current-incumbent, as-of deployment or exposure receipts remain blockers; existing features stay live. K begins game/role/line captures; no new forecast calibration promotion.

### INPUT-NHL-13 — NHL / all supported venues [P2; closed]

Layer: features/table-stakes inputs. Owner: **H**. Status: Existing input is implemented; incremental predictive value unvalidated,not a new promotion.

100 pseudo-minutes position pooling and same-season shrunk10 counts. No validated predictive uncertainty; cold-start handling weaker than NBA.

**Evidence:** `models/v2/nhl/v3_features.py:23`; `research/loop_runs/form_audit_2026-10-30/GAP_AUDIT.md`; `research/loop_runs/form_audit_2026-10-30/MANTHA_CASE.md`

**Close:** Retain hierarchical prior/shrinkage plus effective sample and predictive uncertainty; evaluate newcomers/role shifts separately without future survival filters. Apply the common promotion gate; retain incumbent on failure.

**Testable now:** yes: existing-path verification; prospective drift monitoring. **Data budget:** Planning target: >=200 unique graded contracts and >=30 games across >=14 PT slate dates per affected market/side; NFL/CFB >=8 game weeks and >=100 games. These are collection budgets, not sufficient power or promotion guarantees.

H: no predictive model/selector promoted. Missing fresh current-incumbent, as-of deployment or exposure receipts remain blockers; existing features stay live. K begins game/role/line captures; no new forecast calibration promotion.

### INPUT-Prop-More/Less-01 — Prop More/Less / all supported venues [P2; closed]

Layer: features/table-stakes inputs. Owner: **LATER**. Status: Existing input is implemented; incremental predictive value unvalidated,not a new promotion.

Saved PMF/quantiles evaluated at exact strike; integer pushes separate in top_lists. Registry UI fallback uses 1-P(over), which includes integer push in Under: semantic divergence. Half .5 has no push.

**Evidence:** `models/v2/runtime.py:87`; `research/loop_runs/form_audit_2026-10-30/GAP_AUDIT.md`; `data/iteration/pick_scorecard.md`

**Close:** Retain existing implementation; audit as-of availability and incremental current-incumbent value on real strikes.

**Testable now:** yes: existing-path verification; prospective drift monitoring. **Data budget:** Planning target: >=200 unique graded contracts and >=30 games across >=14 PT slate dates per affected market/side; NFL/CFB >=8 game weeks and >=100 games. These are collection budgets, not sufficient power or promotion guarantees.

K begins game/role/line captures; no new forecast calibration promotion.

### INPUT-Prop-More/Less-02 — Prop More/Less / all supported venues [P2; closed]

Layer: features/table-stakes inputs. Owner: **LATER**. Status: Existing input is implemented; incremental predictive value unvalidated,not a new promotion.

daily_top50.per_sport -> top_lists.build -> model_prob -> v2 daily PMF -> tail_runtime.adjust -> rank hit_prob; all100 includes games, props50 Dabble. Original v1 files are fallback/UI/forecast capture, not authoritative all100 props.

**Evidence:** `top_lists.py:407`; `research/loop_runs/form_audit_2026-10-30/GAP_AUDIT.md`; `data/iteration/pick_scorecard.md`

**Close:** Retain existing implementation; audit as-of availability and incremental current-incumbent value on real strikes.

**Testable now:** yes: existing-path verification; prospective drift monitoring. **Data budget:** Planning target: >=200 unique graded contracts and >=30 games across >=14 PT slate dates per affected market/side; NFL/CFB >=8 game weeks and >=100 games. These are collection budgets, not sufficient power or promotion guarantees.

K begins game/role/line captures; no new forecast calibration promotion.

### PROMO-VALUATION — All sports / boosted or protected platform entries [P2; blocked]

Layer: combo/parlay payout math. Owner: **I**. Status: blocked: I genericexactpaper math implemented; actual adjusted/promoentryterms incomplete; no eligibility wiring

Promo protection/noncash bonus is not cash; opt-in/caps/expiry, boost-profit vs gross, same-game reduction and max legs require actual terms; user budget is not evidence of EV.

**Evidence:** `research/loop_runs/slips_2026-10-30/build_flex.py`; `research/loop_runs/gap_register_2026-10-30/I_SUMMARY.md`; `research/loop_runs/gap_register_2026-10-30/I_PAYOUT_MATH.md`

**Close:** Keep no-promo baseline separate; receipt-version eligible entry rules and payout subset schedule; value noncash separately with explicit conversion; unknown terms produce unknown EV.

**Testable now:** yes for code/receipt correctness; predictive certification requires sufficient fresh outcomes. **Data budget:** 0outcome games for exact contract arithmetic; verified terms per supported promo

### INPUT-CFB-09 — CFB / all supported venues [P3; not-applicable]

Layer: features/table-stakes inputs. Owner: **I**. Status: not-applicable

No active CFB prop model/list path. Outside-model CFB research is not live scoring. No same-standard calibration evidence or active CFB event rows in master.db.

**Evidence:** `models/v2/runtime.py:7`; `outside_models/espn.py:11`; `research/loop_runs/form_audit_2026-10-30/GAP_AUDIT.md`

**Close:** Archive issued-before-decision NHL goalie / PP units with source/time/identity; fit one prespecified residual increment on strictly earlier PT dates; run the common promotion gate, retaining incumbent on failure.

**Testable now:** inventory/code audit now; prospective validation needs data. **Data budget:** Planning target: >=200 unique graded contracts and >=30 games across >=14 PT slate dates per affected market/side; NFL/CFB >=8 game weeks and >=100 games. These are collection budgets, not sufficient power or promotion guarantees.

### INPUT-NBA-09 — NBA / all supported venues [P3; not-applicable]

Layer: features/table-stakes inputs. Owner: **H**. Status: not-applicable

Not applicable to NBA; no hockey feature is represented by a basketball analogue.

**Evidence:** `models/v2/nba/features.py:12`; `research/loop_runs/form_audit_2026-10-30/GAP_AUDIT.md`

**Close:** Archive issued-before-decision NHL goalie / PP units with source/time/identity; fit one prespecified residual increment on strictly earlier PT dates; run the common promotion gate, retaining incumbent on failure.

**Testable now:** inventory/code audit now; prospective validation needs data. **Data budget:** Planning target: >=200 unique graded contracts and >=30 games across >=14 PT slate dates per affected market/side; NFL/CFB >=8 game weeks and >=100 games. These are collection budgets, not sufficient power or promotion guarantees.

### INPUT-NBA-10 — NBA / all supported venues [P3; not-applicable]

Layer: features/table-stakes inputs. Owner: **H**. Status: not-applicable

No weather input; indoor sport normally not material.

**Evidence:** `models/v2/nba/features.py:75`; `research/loop_runs/form_audit_2026-10-30/GAP_AUDIT.md`

**Close:** Archive issued-before-decision Weather with source/time/identity; fit one prespecified residual increment on strictly earlier PT dates; run the common promotion gate, retaining incumbent on failure.

**Testable now:** inventory/code audit now; prospective validation needs data. **Data budget:** Planning target: >=200 unique graded contracts and >=30 games across >=14 PT slate dates per affected market/side; NFL/CFB >=8 game weeks and >=100 games. These are collection budgets, not sufficient power or promotion guarantees.

### INPUT-NFL-09 — NFL / all supported venues [P3; not-applicable]

Layer: features/table-stakes inputs. Owner: **I**. Status: not-applicable

Not applicable.

**Evidence:** `models/v2/nfl/core.py:19`; `research/loop_runs/form_audit_2026-10-30/GAP_AUDIT.md`

**Close:** Archive issued-before-decision NHL goalie / PP units with source/time/identity; fit one prespecified residual increment on strictly earlier PT dates; run the common promotion gate, retaining incumbent on failure.

**Testable now:** inventory/code audit now; prospective validation needs data. **Data budget:** Planning target: >=200 unique graded contracts and >=30 games across >=14 PT slate dates per affected market/side; NFL/CFB >=8 game weeks and >=100 games. These are collection budgets, not sufficient power or promotion guarantees.

### INPUT-NHL-11 — NHL / all supported venues [P3; not-applicable]

Layer: features/table-stakes inputs. Owner: **H**. Status: not-applicable

Not applicable indoors.

**Evidence:** `models/v2/nhl/core.py:34`; `research/loop_runs/form_audit_2026-10-30/GAP_AUDIT.md`

**Close:** Archive issued-before-decision Weather with source/time/identity; fit one prespecified residual increment on strictly earlier PT dates; run the common promotion gate, retaining incumbent on failure.

**Testable now:** inventory/code audit now; prospective validation needs data. **Data budget:** Planning target: >=200 unique graded contracts and >=30 games across >=14 PT slate dates per affected market/side; NFL/CFB >=8 game weeks and >=100 games. These are collection budgets, not sufficient power or promotion guarantees.

