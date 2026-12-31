# DREAM JOURNAL — Nightly Dreaming Synthesizer

Append-only. One section per nightly dream pass. Zero-Grok local synthesis from research outputs.
Scope: read-only derived files; no SQLite; evaluation slate dates capped at 2026-12-26.

## Dream Pass 2026-12-27 (PT)

- Pass time: 2026-12-27T23:56:08-0800 | recent window: last 72h | cross-week horizon: 14 days | as_of 2026-12-27 (evaluation slate max_date <= 2026-12-26)
- Inputs scanned: 800 recent research files (800 in last 72h), 15 alpha-digest items, 23391 experiment-log rows (228 studies), 207 settled real tickets in window, 0 exploration-log lines, 5 loss-autopsy feature-queue rows.

### 1. What changed (last 24-72h)
- Recent files: 800. Verdict mix in cross-week outputs: NO EDGE=237, EDGE-or-other=46, OTHER=40, KILL=13
  - `research/freebuff_runs/00_FBQ-HIDDEN_SHARP_AND_TOOL_CRAWLER_summary.md` (2026-12-27 23:46 PT) — (no explicit verdict line)
  - `research/freebuff_runs/gc006_game_changing_ideas_v2_report.md` (2026-12-27 23:25 PT) — Final result:** **0 certified EDGE winners across E1–E6. Nothing staged to PAPER_TEST_READY.**
  - `research/freebuff_runs/gc006_f3_coverage_audit.json` (2026-12-27 23:23 PT) — (no explicit verdict line)
  - `research/freebuff_runs/gc006_e4_live_cashout_sim.json` (2026-12-27 23:22 PT) — (no explicit verdict line)
  - `research/freebuff_runs/gc006_e5_sharp_velocity_stale_sniper.json` (2026-12-27 23:22 PT) — (no explicit verdict line)
  - `research/freebuff_runs/gc006_e6_five_ticket_ladder_optimizer.json` (2026-12-27 23:22 PT) — (no explicit verdict line)
- Experiment log: 23391 rows / 228 studies since 2026-12-13; discard=11797, invalid_fee=1798, keep=1117, paper_candidate=7. Top logged families: GB-165=10459, FBQ=5836, FBQ-150=371, audit_dec16=348, XRES=317
- `EXPLORATION_LOG.md` is present but empty (no new entries).

### 2. Recurring failure modes (7-14 day cross-week)
| Failure mode | Cross-week hits | 24-72h hits | Example evidence |
|---|---:|---:|---|
| multiplicity_failure | 377 | 377 | `research/freebuff_runs/gc006_game_changing_ideas_v2_report.md`, `research/freebuff_runs/gc006_e4_live_cashout_sim.json` |
| fee_drag | 331 | 331 | `research/freebuff_runs/gc006_game_changing_ideas_v2_report.md`, `research/freebuff_runs/gc006_e4_live_cashout_sim.json` |
| maker_adverse_selection | 299 | 299 | `research/freebuff_runs/00_FBQ-HIDDEN_SHARP_AND_TOOL_CRAWLER_summary.md`, `research/freebuff_runs/gc006_game_changing_ideas_v2_report.md` |
| rfq_premium_haircut | 130 | 130 | `research/freebuff_runs/gc006_game_changing_ideas_v2_report.md`, `research/freebuff_runs/gc006_e6_five_ticket_ladder_optimizer.json` |
| historical_to_realized_decay | 93 | 93 | `research/freebuff_runs/gc006_game_changing_ideas_v2_report.md`, `research/freebuff_runs/ALL_TIME_IDEAS_INVENTORY.md` |
| coverage_join_gap | 46 | 46 | `research/freebuff_runs/gc006_game_changing_ideas_v2_report.md`, `research/freebuff_runs/gc006_e2_blowout_minute_tail.json` |
| leakage_finding | 36 | 36 | `research/freebuff_runs/fbq871_nhl_goalie_role_locked_tail_totals_report.md`, `research/freebuff_runs/fbqx871_nhl_goalie_role_locked_report.md` |
| low_power_small_n | 21 | 21 | `research/freebuff_runs/gc006_game_changing_ideas_v2_report.md`, `research/freebuff_runs/ma03_period_corr_stacks.json` |

### 3. Cross-sport blind spots
- Alpha concepts with no certified cross-sport family: `calibration`, `market microstructure`, `arbitrage`, `copula`, `joint distribution`, `player props`
- Sports mentioned in recent reports: NBA=486, NHL=373, NCAAB=327, NFL=310, NCAAF=69, MLB=50, WNBA=2
- Coverage/join gaps flagged in 46 recent files (examples: research/freebuff_runs/gc006_game_changing_ideas_v2_report.md, research/freebuff_runs/gc006_e2_blowout_minute_tail.json).
- Retired dead-end families (compute migrated away): 1q_1h_mispricing, calibration_probability_models, matchup_dominant_side, microstructure_rfq_timing.

### 4. Real-ticket post-mortems (read-only `data/real_kalshi_combos.jsonl`)
- Window 2026-12-13..2026-12-26: tickets=207, wins=9, losses=195, win_rate=4.3%, stake=$655.8359, net_pnl=$-5.3032, ROI=-0.81% (dates 2026-12-15..2026-12-26).
- Latest loss autopsy root causes (Kalshi missed occurrences): projection_error=0, injury=0, blowout_benching=0, ref_goalie_pace=5, model_market_disagreement=12, variance=28
- Top flagged slice: kalshi/PROT n=733 hit_rate=0.82264666 flags=['hit_rate_significantly_below_price', 'cumulative_surplus_leakage']

### 5. High-conviction next hypotheses
1. **PROT-slice veto/reprice on Kalshi high-price legs (chronological walk-forward)** (score 3.70, source: loss_autopsy feature_improvement_queue)
   - Hypothesis: The PROT-protected leg slice is overpriced: over the last 7d n=733 legs hit 0.8226 vs ask-implied price ~0.881 while flags show hit_rate_significantly_below_price, cumulative_surplus_leakage. Hypothesis: a pre-registered veto or probability haircut on this slice improves fee-adjusted EV vs taking all legs, out-of-sample.
   - Evidence: research/loss_autopsy/feature_improvement_queue.jsonl slice kalshi/PROT (id 0731a3db8fef8315, severity high); research/loss_autopsy/postmortems/postmortem_latest.md; master audit: 0 certified forward real-fee winners.
2. **Copula joint-tail pricing for same-game pairs under the real RFQ envelope** (score 3.45, source: ALPHA_DIGEST + GC-006 E1)
   - Hypothesis: A frozen empirical copula (tail dependence) beats the product of marginals for same-game pair legs, and keeps positive net EV after exact Kalshi fee + empirical RFQ premium/haircut on Dec-2026 F3 real asks.
   - Evidence: ALPHA_DIGEST top item 'Modeling the Joint Distribution of Box Score Statistics: A Gaussian Copula Approach' (score 8.49, concepts: copula, joint distribution); GC-006 E1 historical same-player lifts 1.05-1.62 vs realized F3 1.017-1.106, product-of-asks +0.96% but RFQ/haircut -10.2% to -15.0%; ledger positive_correlation_stacks dead-end 0.97, best forward t=2.14.
3. **Late-scratch usage-redistribution lag on secondary starters** (score 2.50, source: hypothesis_families ledger gap + runpod batch19)
   - Hypothesis: When a >=25% usage starter is ruled OUT within 2 hours of tip-off, teammate alt-line unders/overs and 1H totals remain priced from pre-news quotes for a measurable lag window; a pre-registered post-news test captures positive fee-adjusted EV on real asks.
   - Evidence: ledger environment_injury_schedule: versions=542, dead-end=0.4354, seed untested=306; research/runpod_gpu/batch19_injury_latency_report.md; quote_time_log carries post-news snapshots.

### 6. Mandatory architectural questions (task tunnel-vision cure)
1. **Root-cause pattern (what one flaw explains 3+ dead ends/losses?):** cells are tested without a pre-registered budget, so the best-of-N fails BH. Window keyword hits: `multiplicity_failure`=377, `fee_drag`=331, `maker_adverse_selection`=299 (`multiplicity_failure` (377 files)); experiment-log invalid_fee rows=1798; repeated RFQ/fee-dead combo and period studies (GC-006 E1/E3/E6, MA-01/02/03, FBQ-870) die on the same class of cost/multiplicity gap.
2. **Symptom vs. architecture:** we keep adding thresholds/filters (blowout margins, spread gates, price bands) instead of one shared real-fill cost envelope + canonical ET-date quote panel + joint game-script simulator; see RFCs RFC-DREAM-20261227-01, RFC-DREAM-20261227-02.
3. **What haven't we built yet?:** (a) a fill-conditional maker digital twin wired into the evaluator; (b) a unified empirical-Bayes calibration layer with frozen walk-forward priors; (c) a lineup-graph / foul-trouble hazard simulator. The contrarian backlog below ranks the top 3 non-consensus inventions from adjacent fields.

### 7. Tonight's outputs
- RFC: `RFC-DREAM-20261227-01` — Unified Real-Fill Cost Envelope (exact fee + RFQ premium + maker adverse selection) in the shared evaluator (prototype spec auto-queued)
- RFC: `RFC-DREAM-20261227-02` — Single ET Slate-Date Quote Panel + Coverage Manifest + Pre-Registered Cell Budget (owners Devon + Maya; spec available for next pass)
- Contrarian rank 1 (Financial / options math, score 3.647): **RFQ market-maker inventory/skew exploitation** [FIN-03] — We currently model RFQ only as a fixed haircut on product-of-asks. The quote sequence itself carries a directional inventory signal that is ignored by every prior study.
- Contrarian rank 2 (Game theory & micro-incentives, score 2.938): **Contract and award milestone incentive drift** [GT-02] — Micro-incentives are invisible in box-score models and sportsbooks rarely reprice them near thresholds.
- Contrarian rank 3 (Survival & stochastic process modeling, score 2.774): **Blowout-benching survival model for starter props** [SUR-02] — GC-006 E2 showed blowout explains only ~9.2% of misses yet filters lose post-fee; the fix is a survival curve over margin paths, not a tighter threshold.
- Auto-queued spec: `research/freebuff_runs/queue/00_FBQ-DREAM-20261227-T1-prot-slice-veto-reprice.md`
- Auto-queued spec: `research/freebuff_runs/queue/00_FBQ-DREAM-20261227-T2-copula-joint-tail-pricing.md`
- Auto-queued spec: `research/freebuff_runs/queue/00_FBQ-DREAM-20261227-RFC1-execution-cost-envelope.md`
- Auto-queued spec: `research/freebuff_runs/queue/00_FBQ-DREAM-20261227-C1-rfq-inventory-skew.md`

---

## Dream Pass 2026-12-28 (PT)

- Pass time: 2026-12-28T02:35:56-0800 | recent window: last 72h | cross-week horizon: 14 days | as_of 2026-12-28 (evaluation slate max_date <= 2026-12-26)
- Inputs scanned: 800 recent research files (800 in last 72h), 15 alpha-digest items, 23395 experiment-log rows (229 studies), 207 settled real tickets in window, 0 exploration-log lines, 5 loss-autopsy feature-queue rows.

### 1. What changed (last 24-72h)
- Recent files: 800. Verdict mix in cross-week outputs: NO EDGE=233, EDGE-or-other=46, OTHER=39, KILL=14
  - `research/freebuff_runs/fbq_pe_target1_alt_extrapolation.md` (2026-12-28 02:34 PT) — (no explicit verdict line)
  - `research/freebuff_runs/fbq_pe_target1_alt_extrapolation.json` (2026-12-28 02:34 PT) — (no explicit verdict line)
  - `research/freebuff_runs/fbq_pe_target2_rfq_haircut.md` (2026-12-28 02:33 PT) — (no explicit verdict line)
  - `research/freebuff_runs/fbq_pe_target2_rfq_haircut.json` (2026-12-28 02:33 PT) — (no explicit verdict line)
  - `research/freebuff_runs/00_FBQ-VIDEO_PODCAST_LEARNING_PIPELINE_summary.md` (2026-12-28 02:23 PT) — (no explicit verdict line)
  - `research/freebuff_runs/MASTER_FINDINGS_fbq_ee2_early_resolution_yes_no_append.md` (2026-12-28 01:47 PT) — Verdict: NO EDGE / INCONCLUSIVE_DATA_GATE** (EDGE=False, DEPLOYABLE_FIX=False; certified t>=3.0 real-fee templates=0). Strongest c
- Experiment log: 23395 rows / 229 studies since 2026-12-14; discard=11801, invalid_fee=1798, keep=1117, paper_candidate=7. Top logged families: GB-165=10459, FBQ=5836, FBQ-150=371, audit_dec16=348, XRES=317
- `EXPLORATION_LOG.md` is present but empty (no new entries).

### 2. Recurring failure modes (7-14 day cross-week)
| Failure mode | Cross-week hits | 24-72h hits | Example evidence |
|---|---:|---:|---|
| multiplicity_failure | 377 | 377 | `research/freebuff_runs/MASTER_FINDINGS_fbq_ee2_early_resolution_yes_no_append.md`, `research/freebuff_runs/fbq_ee2_early_resolution_yes_no_floors_ceilings.md` |
| fee_drag | 333 | 333 | `research/freebuff_runs/MASTER_FINDINGS_fbq_ee2_early_resolution_yes_no_append.md`, `research/freebuff_runs/fbq_ee2_early_resolution_yes_no_floors_ceilings.md` |
| maker_adverse_selection | 298 | 298 | `research/freebuff_runs/dream_h1_prot_slice_veto_reprice_prereg.json`, `research/freebuff_runs/clone_prot-always-on-1000x-floor-engine.md` |
| rfq_premium_haircut | 139 | 139 | `research/freebuff_runs/fbq_pe_target2_rfq_haircut.md`, `research/freebuff_runs/fbq_pe_target2_rfq_haircut.json` |
| historical_to_realized_decay | 93 | 93 | `research/freebuff_runs/gc006_game_changing_ideas_v2_report.md`, `research/freebuff_runs/ALL_TIME_IDEAS_INVENTORY.md` |
| coverage_join_gap | 48 | 48 | `research/freebuff_runs/fbq_ee2_early_resolution_yes_no_floors_ceilings.md`, `research/freebuff_runs/dream_rfc_prototype_report.md` |
| leakage_finding | 36 | 36 | `research/freebuff_runs/fbq871_nhl_goalie_role_locked_tail_totals_report.md`, `research/freebuff_runs/fbqx871_nhl_goalie_role_locked_report.md` |
| low_power_small_n | 22 | 22 | `research/freebuff_runs/fbq_ee2_early_resolution_yes_no_floors_ceilings.md`, `research/freebuff_runs/gc006_game_changing_ideas_v2_report.md` |

### 3. Cross-sport blind spots
- Alpha concepts with no certified cross-sport family: `calibration`, `market microstructure`, `arbitrage`, `copula`, `joint distribution`, `player props`
- Sports mentioned in recent reports: NBA=481, NHL=367, NCAAB=317, NFL=303, NCAAF=71, MLB=52, WNBA=2
- Coverage/join gaps flagged in 48 recent files (examples: research/freebuff_runs/fbq_ee2_early_resolution_yes_no_floors_ceilings.md, research/freebuff_runs/dream_rfc_prototype_report.md).
- Retired dead-end families (compute migrated away): 1q_1h_mispricing, calibration_probability_models, matchup_dominant_side, microstructure_rfq_timing.

### 4. Real-ticket post-mortems (read-only `data/real_kalshi_combos.jsonl`)
- Window 2026-12-14..2026-12-26: tickets=207, wins=9, losses=195, win_rate=4.3%, stake=$655.8359, net_pnl=$-5.3032, ROI=-0.81% (dates 2026-12-15..2026-12-26).
- Latest loss autopsy root causes (Kalshi missed occurrences): projection_error=0, injury=0, blowout_benching=0, ref_goalie_pace=5, model_market_disagreement=12, variance=28
- Top flagged slice: kalshi/PROT n=733 hit_rate=0.82264666 flags=['hit_rate_significantly_below_price', 'cumulative_surplus_leakage']

### 5. High-conviction next hypotheses
1. **PROT-slice veto/reprice on Kalshi high-price legs (chronological walk-forward)** (score 3.70, source: loss_autopsy feature_improvement_queue)
   - Hypothesis: The PROT-protected leg slice is overpriced: over the last 7d n=733 legs hit 0.8226 vs ask-implied price ~0.881 while flags show hit_rate_significantly_below_price, cumulative_surplus_leakage. Hypothesis: a pre-registered veto or probability haircut on this slice improves fee-adjusted EV vs taking all legs, out-of-sample.
   - Evidence: research/loss_autopsy/feature_improvement_queue.jsonl slice kalshi/PROT (id 0731a3db8fef8315, severity high); research/loss_autopsy/postmortems/postmortem_latest.md; master audit: 0 certified forward real-fee winners.
2. **Copula joint-tail pricing for same-game pairs under the real RFQ envelope** (score 3.45, source: ALPHA_DIGEST + GC-006 E1)
   - Hypothesis: A frozen empirical copula (tail dependence) beats the product of marginals for same-game pair legs, and keeps positive net EV after exact Kalshi fee + empirical RFQ premium/haircut on Dec-2026 F3 real asks.
   - Evidence: ALPHA_DIGEST top item 'Modeling the Joint Distribution of Box Score Statistics: A Gaussian Copula Approach' (score 8.49, concepts: copula, joint distribution); GC-006 E1 historical same-player lifts 1.05-1.62 vs realized F3 1.017-1.106, product-of-asks +0.96% but RFQ/haircut -10.2% to -15.0%; ledger positive_correlation_stacks dead-end 0.97, best forward t=2.14.
3. **Late-scratch usage-redistribution lag on secondary starters** (score 2.50, source: hypothesis_families ledger gap + runpod batch19)
   - Hypothesis: When a >=25% usage starter is ruled OUT within 2 hours of tip-off, teammate alt-line unders/overs and 1H totals remain priced from pre-news quotes for a measurable lag window; a pre-registered post-news test captures positive fee-adjusted EV on real asks.
   - Evidence: ledger environment_injury_schedule: versions=616, dead-end=0.4675, seed untested=306; research/runpod_gpu/batch19_injury_latency_report.md; quote_time_log carries post-news snapshots.

### 6. Mandatory architectural questions (task tunnel-vision cure)
1. **Root-cause pattern (what one flaw explains 3+ dead ends/losses?):** cells are tested without a pre-registered budget, so the best-of-N fails BH. Window keyword hits: `multiplicity_failure`=377, `fee_drag`=333, `maker_adverse_selection`=298 (`multiplicity_failure` (377 files)); experiment-log invalid_fee rows=1798; repeated RFQ/fee-dead combo and period studies (GC-006 E1/E3/E6, MA-01/02/03, FBQ-870) die on the same class of cost/multiplicity gap.
2. **Symptom vs. architecture:** we keep adding thresholds/filters (blowout margins, spread gates, price bands) instead of one shared real-fill cost envelope + canonical ET-date quote panel + joint game-script simulator; see RFCs RFC-DREAM-20261228-01, RFC-DREAM-20261228-02.
3. **What haven't we built yet?:** (a) a fill-conditional maker digital twin wired into the evaluator; (b) a unified empirical-Bayes calibration layer with frozen walk-forward priors; (c) a lineup-graph / foul-trouble hazard simulator. The contrarian backlog below ranks the top 3 non-consensus inventions from adjacent fields.

### 7. Tonight's outputs
- RFC: `RFC-DREAM-20261228-01` — Maker-Fill Digital Twin: adverse-selection-priced shadow fills as first-class evaluator output (prototype spec auto-queued)
- RFC: `RFC-DREAM-20261228-02` — Unified Shrunk Calibration Layer (empirical-Bayes by sport x market x price band) (owners Devon + Maya; spec available for next pass)
- Contrarian rank 1 (Financial / options math, score 3.596): **Empirical copula tail-dependence pricing for same-game pairs** [FIN-01] — Books and our prior stacks price pairs as independent legs although realized same-player lifts are 1.02-1.12 in Dec-2026 F3 (and 1.05-1.62 historically). The mispricing lives in the tails, not the mean.
- Contrarian rank 2 (Survival & stochastic process modeling, score 2.867): **Goalie workload / rebound fatigue after 40+ save starts** [SUR-04] — NHL totals price only confirmed starter status; heavy-workload rebound fatigue after 40+ save nights is not priced.
- Contrarian rank 3 (Game theory & micro-incentives, score 2.752): **Back-to-back + altitude + timezone circadian decay** [GT-04] — Rest effects are treated as a flat B2B dummy; the circadian x altitude interaction is a structural spot the market underweights.
- Auto-queued spec: `research/freebuff_runs/queue/00_FBQ-DREAM-20261228-T1-prot-slice-veto-reprice.md`
- Auto-queued spec: `research/freebuff_runs/queue/00_FBQ-DREAM-20261228-T2-copula-joint-tail-pricing.md`
- Auto-queued spec: `research/freebuff_runs/queue/00_FBQ-DREAM-20261228-RFC1-maker-fill-digital-twin.md`
- Auto-queued spec: `research/freebuff_runs/queue/00_FBQ-DREAM-20261228-C1-copula-tail-dependence.md`

---

## Dream Pass 2026-12-29 (PT)

- Pass time: 2026-12-29T07:44:50-0800 | recent window: last 72h | cross-week horizon: 14 days | as_of 2026-12-29 (evaluation slate max_date <= 2026-12-26)
- Inputs scanned: 800 recent research files (740 in last 72h), 107 alpha-digest items, 23749 experiment-log rows (248 studies), 207 settled real tickets in window, 0 exploration-log lines, 5 loss-autopsy feature-queue rows.

### 1. What changed (last 24-72h)
- Recent files: 740. Verdict mix in cross-week outputs: NO EDGE=221, EDGE-or-other=54, OTHER=48, KILL=14
  - `research/freebuff_runs/FBQ-FS-20261228-2351-0050_goalie_fatigue_b2b_unders.md` (2026-12-29 07:42 PT) — Verdict: NO EDGE / NOT DEPLOYABLE (research only, fail-closed on strict dual baseline).**
  - `research/freebuff_runs/FBQ-FS-20261228-2351-0050_goalie_fatigue_b2b_unders.json` (2026-12-29 07:42 PT) — (no explicit verdict line)
  - `research/freebuff_runs/fbq924_corr_teammate_negative_dependence_pricing.md` (2026-12-29 07:42 PT) — Verdict **NO EDGE.** EDGE=False; DEPLOYABLE_FIX=False; calibration_win=False. Confidence: moderate.
  - `research/freebuff_runs/fbq924_corr_teammate_negative_dependence_pricing.json` (2026-12-29 07:42 PT) — (no explicit verdict line)
  - `research/freebuff_runs/FBQ-FS-20261228-2351-0049_same_player_points_threes_joint_overs.md` (2026-12-29 06:26 PT) — Verdict: POSITIVE DEPENDENCE CONFIRMED (research only; NO TRADEABLE EDGE CLAIM).**
  - `research/freebuff_runs/FBQ-FS-20261229-0500-0045_ml_feature_models.md` (2026-12-29 06:09 PT) — Verdict: NO EDGE (EDGE=False; no calibration survivor beats base_fit/market_raw and no ROI cell survives BH+Holm under gates)**
- Experiment log: 23749 rows / 248 studies since 2026-12-15; discard=12152, invalid_fee=1798, keep=1119, paper_candidate=7. Top logged families: GB-165=10459, FBQ=5836, FBQ-150=371, audit_dec16=348, XRES=317
- `EXPLORATION_LOG.md` is present but empty (no new entries).

### 2. Recurring failure modes (7-14 day cross-week)
| Failure mode | Cross-week hits | 24-72h hits | Example evidence |
|---|---:|---:|---|
| multiplicity_failure | 390 | 363 | `research/freebuff_runs/FBQ-FS-20261228-2351-0050_goalie_fatigue_b2b_unders.md`, `research/freebuff_runs/fbq924_corr_teammate_negative_dependence_pricing.md` |
| fee_drag | 375 | 354 | `research/freebuff_runs/FBQ-FS-20261228-2351-0050_goalie_fatigue_b2b_unders.md`, `research/freebuff_runs/fbq924_corr_teammate_negative_dependence_pricing.md` |
| maker_adverse_selection | 253 | 220 | `research/freebuff_runs/FBQ-FS-20261228-2351-0050_goalie_fatigue_b2b_unders.md`, `research/freebuff_runs/FBQ-FS-20261228-2351-0050_goalie_fatigue_b2b_unders.json` |
| rfq_premium_haircut | 140 | 127 | `research/freebuff_runs/fbq924_corr_teammate_negative_dependence_pricing.json`, `research/freebuff_runs/FBQ-FS-20261228-1901-0035_positive_corr_stacks_v3.md` |
| historical_to_realized_decay | 90 | 76 | `research/freebuff_runs/FBQ-FS-20261228-2351-0049_same_player_points_threes_joint_overs.md`, `research/freebuff_runs/FBQ-FS-20261229-0500-0045_ml_feature_models.md` |
| coverage_join_gap | 68 | 66 | `research/freebuff_runs/FBQ-FS-20261229-0500-0045_ml_feature_models.md`, `research/freebuff_runs/fbq939_env_early_listing_wide_spread_maker_fill_sim.md` |
| low_power_small_n | 37 | 37 | `research/freebuff_runs/FBQ-FS-20261228-2322-0043_game_lines_spread_total_v8_walkforward.md`, `research/freebuff_runs/clone_ee2-5-axis-extrapolation-sweep.json` |
| leakage_finding | 35 | 31 | `research/freebuff_runs/FBQ-FS-20261228-0809-0007_v3.md`, `research/freebuff_runs/FBQ-FS-20261228-0809-0007_v2.md` |

### 3. Cross-sport blind spots
- Alpha concepts with no certified cross-sport family: `calibration`, `market microstructure`, `arbitrage`, `copula`, `joint distribution`, `player props`
- Sports mentioned in recent reports: NBA=464, NHL=392, NCAAB=312, NFL=267, NCAAF=82, MLB=58, WNBA=4
- Coverage/join gaps flagged in 68 recent files (examples: research/freebuff_runs/FBQ-FS-20261229-0500-0045_ml_feature_models.md, research/freebuff_runs/fbq939_env_early_listing_wide_spread_maker_fill_sim.md).
- Retired dead-end families (compute migrated away): 1q_1h_mispricing, calibration_probability_models, matchup_dominant_side, microstructure_rfq_timing.

### 4. Real-ticket post-mortems (read-only `data/real_kalshi_combos.jsonl`)
- Window 2026-12-15..2026-12-26: tickets=207, wins=9, losses=195, win_rate=4.3%, stake=$655.8359, net_pnl=$-5.3032, ROI=-0.81% (dates 2026-12-15..2026-12-26).
- Latest loss autopsy root causes (Kalshi missed occurrences): projection_error=0, injury=0, blowout_benching=0, ref_goalie_pace=5, model_market_disagreement=12, variance=28
- Top flagged slice: kalshi/PROT n=733 hit_rate=0.82264666 flags=['hit_rate_significantly_below_price', 'cumulative_surplus_leakage']

### 5. High-conviction next hypotheses
1. **PROT-slice veto/reprice on Kalshi high-price legs (chronological walk-forward)** (score 3.70, source: loss_autopsy feature_improvement_queue)
   - Hypothesis: The PROT-protected leg slice is overpriced: over the last 7d n=733 legs hit 0.8226 vs ask-implied price ~0.881 while flags show hit_rate_significantly_below_price, cumulative_surplus_leakage. Hypothesis: a pre-registered veto or probability haircut on this slice improves fee-adjusted EV vs taking all legs, out-of-sample.
   - Evidence: research/loss_autopsy/feature_improvement_queue.jsonl slice kalshi/PROT (id 0731a3db8fef8315, severity high); research/loss_autopsy/postmortems/postmortem_latest.md; master audit: 0 certified forward real-fee winners.
2. **Copula joint-tail pricing for same-game pairs under the real RFQ envelope** (score 3.45, source: ALPHA_DIGEST + GC-006 E1)
   - Hypothesis: A frozen empirical copula (tail dependence) beats the product of marginals for same-game pair legs, and keeps positive net EV after exact Kalshi fee + empirical RFQ premium/haircut on Dec-2026 F3 real asks.
   - Evidence: ALPHA_DIGEST top item 'Modeling the Joint Distribution of Box Score Statistics: A Gaussian Copula Approach' (score 8.49, concepts: copula, joint distribution); GC-006 E1 historical same-player lifts 1.05-1.62 vs realized F3 1.017-1.106, product-of-asks +0.96% but RFQ/haircut -10.2% to -15.0%; ledger positive_correlation_stacks dead-end 0.97, best forward t=2.14.
3. **Late-scratch usage-redistribution lag on secondary starters** (score 2.50, source: hypothesis_families ledger gap + runpod batch19)
   - Hypothesis: When a >=25% usage starter is ruled OUT within 2 hours of tip-off, teammate alt-line unders/overs and 1H totals remain priced from pre-news quotes for a measurable lag window; a pre-registered post-news test captures positive fee-adjusted EV on real asks.
   - Evidence: ledger environment_injury_schedule: versions=621, dead-end=0.4718, seed untested=306; research/runpod_gpu/batch19_injury_latency_report.md; quote_time_log carries post-news snapshots.

### 6. Mandatory architectural questions (task tunnel-vision cure)
1. **Root-cause pattern (what one flaw explains 3+ dead ends/losses?):** cells are tested without a pre-registered budget, so the best-of-N fails BH. Window keyword hits: `multiplicity_failure`=390, `fee_drag`=375, `maker_adverse_selection`=253 (`multiplicity_failure` (390 files)); experiment-log invalid_fee rows=1798; repeated RFQ/fee-dead combo and period studies (GC-006 E1/E3/E6, MA-01/02/03, FBQ-870) die on the same class of cost/multiplicity gap.
2. **Symptom vs. architecture:** we keep adding thresholds/filters (blowout margins, spread gates, price bands) instead of one shared real-fill cost envelope + canonical ET-date quote panel + joint game-script simulator; see RFCs RFC-DREAM-20261229-01, RFC-DREAM-20261229-02.
3. **What haven't we built yet?:** (a) a fill-conditional maker digital twin wired into the evaluator; (b) a unified empirical-Bayes calibration layer with frozen walk-forward priors; (c) a lineup-graph / foul-trouble hazard simulator. The contrarian backlog below ranks the top 3 non-consensus inventions from adjacent fields.

### 7. Tonight's outputs
- RFC: `RFC-DREAM-20261229-01` — Joint Game-Script Simulation Layer (minutes x pace x blowout hazard x foul trouble) (prototype spec auto-queued)
- RFC: `RFC-DREAM-20261229-02` — Closed Loss-Autopsy -> Feature-Queue -> Dreamer Loop (owners Devon + Maya; spec available for next pass)
- Contrarian rank 1 (Financial / options math, score 2.873): **Volatility-of-volatility on player minutes** [FIN-02] — The market prices alt lines off a point minutes projection; when minutes variance is high, deep-alt tails are systematically under/over-priced like options on a volatile underlying.
- Contrarian rank 2 (Game theory & micro-incentives, score 2.765): **Lineup-graph synergy when a specific secondary starter is OUT** [GT-05] — Prior injury studies only looked at stars; the beneficiary map when a secondary starter is OUT is an unexploited graph signal.
- Contrarian rank 3 (Survival & stochastic process modeling, score 2.685): **Pitcher pitch-count / times-through-order decay curve** [SUR-03] — MLB player prop models we tested use season averages; the market underprices the deterministic 3rd-time-through drop.
- Auto-queued spec: `research/freebuff_runs/queue/00_FBQ-DREAM-20261229-T1-prot-slice-veto-reprice.md`
- Auto-queued spec: `research/freebuff_runs/queue/00_FBQ-DREAM-20261229-T2-copula-joint-tail-pricing.md`
- Auto-queued spec: `research/freebuff_runs/queue/00_FBQ-DREAM-20261229-RFC1-joint-gamescript-sim.md`
- Auto-queued spec: `research/freebuff_runs/queue/00_FBQ-DREAM-20261229-C1-minutes-vol-of-vol.md`

---

## Dream Pass 2026-12-30 (PT)

- Pass time: 2026-12-30T02:49:56-0800 | recent window: last 72h | cross-week horizon: 14 days | as_of 2026-12-30 (evaluation slate max_date <= 2026-12-26)
- Inputs scanned: 800 recent research files (664 in last 72h), 107 alpha-digest items, 24518 experiment-log rows (284 studies), 192 settled real tickets in window, 0 exploration-log lines, 5 loss-autopsy feature-queue rows.

### 1. What changed (last 24-72h)
- Recent files: 664. Verdict mix in cross-week outputs: NO EDGE=220, EDGE-or-other=72, OTHER=49, KILL=14
  - `research/runpod_gpu/runpod_budget_state.json` (2026-12-30 02:45 PT) — (no explicit verdict line)
  - `research/freebuff_runs/MASTER_FINDINGS.md` (2026-12-30 00:52 PT) — Verdict: **NO EDGE**; historical asks are proxies and no deployable real-ask compounding frontier was verified.
  - `research/freebuff_runs/GB200-005_prev_copy.md` (2026-12-29 23:59 PT) — Verdict |
  - `research/freebuff_runs/00_FBQ-GB200-005_prev_copy.md` (2026-12-29 23:59 PT) — Verdict rule (frozen):** CONFIRMED iff discovery hit >=97%, holdout n >=10 and holdout hit >=97%; NOT CONFIRMED iff discovery hit 
  - `research/runpod_gpu/batch22_nba_prop_model_report.md` (2026-12-29 23:50 PT) — Verdict - **Success Bar (`>= +3.0 pp` vs market favorite at 10–35% coverage in at least 2 test seasons):** **NOT MET** (0 cells me
  - `research/runpod_gpu/batch22_nba_prop_model_report.json` (2026-12-29 23:50 PT) — (no explicit verdict line)
- Experiment log: 24518 rows / 284 studies since 2026-12-16; discard=12917, invalid_fee=1798, keep=1123, paper_candidate=7. Top logged families: GB-165=10459, FBQ=5836, FBQ-150=371, audit_dec16=348, XRES=317
- `EXPLORATION_LOG.md` is present but empty (no new entries).

### 2. Recurring failure modes (7-14 day cross-week)
| Failure mode | Cross-week hits | 24-72h hits | Example evidence |
|---|---:|---:|---|
| fee_drag | 433 | 377 | `research/freebuff_runs/MASTER_FINDINGS.md`, `research/freebuff_runs/fbq969_strat_reserve_sleeve_counterfactual_on_real_ticket_path.md` |
| multiplicity_failure | 432 | 365 | `research/freebuff_runs/MASTER_FINDINGS.md`, `research/freebuff_runs/GB200-005_prev_copy.md` |
| maker_adverse_selection | 250 | 212 | `research/freebuff_runs/fbqfs2026122918560149_umpire_zone_and_totals_report.md`, `research/freebuff_runs/FBQ-FS-20261229-1856-0149_umpire_zone_and_totals.md` |
| rfq_premium_haircut | 119 | 111 | `research/freebuff_runs/fbq970_strat_staged_waves_vs_mega_combo_real_fill_curve.json`, `research/freebuff_runs/fbq970_preregistration.json` |
| historical_to_realized_decay | 90 | 71 | `research/freebuff_runs/fbqfs2026122918560149_umpire_zone_and_totals_report.md`, `research/freebuff_runs/FBQ-FS-20261229-1856-0149_umpire_zone_and_totals.md` |
| coverage_join_gap | 84 | 79 | `research/freebuff_runs/fbq968_corr_nhl_goalie_saves_vs_opponent_skater_sog_stack.md`, `research/freebuff_runs/fbq968_corr_nhl_goalie_saves_vs_opponent_skater_sog_stack.json` |
| low_power_small_n | 43 | 38 | `research/freebuff_runs/GB200-005_prev_copy.md`, `research/freebuff_runs/FBQ-FS-20261229-1856-0147_large_spread_favorite_alt_spread_cushions.md` |
| leakage_finding | 38 | 29 | `research/freebuff_runs/FBQ-FS-20261229-1856-0147_large_spread_favorite_alt_spread_cushions.md`, `research/freebuff_runs/FBQ-FS-20261229-1856-0147_results.json` |

### 3. Cross-sport blind spots
- Alpha concepts with no certified cross-sport family: `calibration`, `market microstructure`, `arbitrage`, `copula`, `joint distribution`, `player props`
- Sports mentioned in recent reports: NBA=456, NHL=398, NCAAB=287, NFL=241, NCAAF=67, MLB=57, WNBA=5
- Coverage/join gaps flagged in 84 recent files (examples: research/freebuff_runs/fbq968_corr_nhl_goalie_saves_vs_opponent_skater_sog_stack.md, research/freebuff_runs/fbq968_corr_nhl_goalie_saves_vs_opponent_skater_sog_stack.json).
- Retired dead-end families (compute migrated away): 1q_1h_mispricing, calibration_probability_models, matchup_dominant_side, microstructure_rfq_timing.

### 4. Real-ticket post-mortems (read-only `data/real_kalshi_combos.jsonl`)
- Window 2026-12-16..2026-12-26: tickets=192, wins=6, losses=186, win_rate=3.1%, stake=$630.3702, net_pnl=$-55.3371, ROI=-8.78% (dates 2026-12-16..2026-12-26).
- Latest loss autopsy root causes (Kalshi missed occurrences): projection_error=0, injury=0, blowout_benching=0, ref_goalie_pace=5, model_market_disagreement=12, variance=28
- Top flagged slice: kalshi/PROT n=733 hit_rate=0.82264666 flags=['hit_rate_significantly_below_price', 'cumulative_surplus_leakage']

### 5. High-conviction next hypotheses
1. **PROT-slice veto/reprice on Kalshi high-price legs (chronological walk-forward)** (score 3.70, source: loss_autopsy feature_improvement_queue)
   - Hypothesis: The PROT-protected leg slice is overpriced: over the last 7d n=733 legs hit 0.8226 vs ask-implied price ~0.881 while flags show hit_rate_significantly_below_price, cumulative_surplus_leakage. Hypothesis: a pre-registered veto or probability haircut on this slice improves fee-adjusted EV vs taking all legs, out-of-sample.
   - Evidence: research/loss_autopsy/feature_improvement_queue.jsonl slice kalshi/PROT (id 0731a3db8fef8315, severity high); research/loss_autopsy/postmortems/postmortem_latest.md; master audit: 0 certified forward real-fee winners.
2. **Copula joint-tail pricing for same-game pairs under the real RFQ envelope** (score 3.45, source: ALPHA_DIGEST + GC-006 E1)
   - Hypothesis: A frozen empirical copula (tail dependence) beats the product of marginals for same-game pair legs, and keeps positive net EV after exact Kalshi fee + empirical RFQ premium/haircut on Dec-2026 F3 real asks.
   - Evidence: ALPHA_DIGEST top item 'Modeling the Joint Distribution of Box Score Statistics: A Gaussian Copula Approach' (score 8.49, concepts: copula, joint distribution); GC-006 E1 historical same-player lifts 1.05-1.62 vs realized F3 1.017-1.106, product-of-asks +0.96% but RFQ/haircut -10.2% to -15.0%; ledger positive_correlation_stacks dead-end 0.97, best forward t=2.14.
3. **Late-scratch usage-redistribution lag on secondary starters** (score 2.50, source: hypothesis_families ledger gap + runpod batch19)
   - Hypothesis: When a >=25% usage starter is ruled OUT within 2 hours of tip-off, teammate alt-line unders/overs and 1H totals remain priced from pre-news quotes for a measurable lag window; a pre-registered post-news test captures positive fee-adjusted EV on real asks.
   - Evidence: ledger environment_injury_schedule: versions=631, dead-end=0.4802, seed untested=306; research/runpod_gpu/batch19_injury_latency_report.md; quote_time_log carries post-news snapshots.

### 6. Mandatory architectural questions (task tunnel-vision cure)
1. **Root-cause pattern (what one flaw explains 3+ dead ends/losses?):** exact taker fee and liquidity cost are missing or inconsistent across studies. Window keyword hits: `fee_drag`=433, `multiplicity_failure`=432, `maker_adverse_selection`=250 (`fee_drag` (433 files)); experiment-log invalid_fee rows=1798; repeated RFQ/fee-dead combo and period studies (GC-006 E1/E3/E6, MA-01/02/03, FBQ-870) die on the same class of cost/multiplicity gap.
2. **Symptom vs. architecture:** we keep adding thresholds/filters (blowout margins, spread gates, price bands) instead of one shared real-fill cost envelope + canonical ET-date quote panel + joint game-script simulator; see RFCs RFC-DREAM-20261230-01, RFC-DREAM-20261230-02.
3. **What haven't we built yet?:** (a) a fill-conditional maker digital twin wired into the evaluator; (b) a unified empirical-Bayes calibration layer with frozen walk-forward priors; (c) a lineup-graph / foul-trouble hazard simulator. The contrarian backlog below ranks the top 3 non-consensus inventions from adjacent fields.

### 7. Tonight's outputs
- RFC: `RFC-DREAM-20261230-01` — Unified Real-Fill Cost Envelope (exact fee + RFQ premium + maker adverse selection) in the shared evaluator (prototype spec auto-queued)
- RFC: `RFC-DREAM-20261230-02` — Single ET Slate-Date Quote Panel + Coverage Manifest + Pre-Registered Cell Budget (owners Devon + Maya; spec available for next pass)
- Contrarian rank 1 (Financial / options math, score 2.745): **Second-scale stale-quote latency on alt thresholds** [FIN-04] — Prior velocity studies binned by 30 minutes and found ~0%. The residual may be a seconds-scale stale quote on the alt threshold, not the slow main-line drift.
- Contrarian rank 2 (Survival & stochastic process modeling, score 2.737): **Return-from-injury minutes ramp curve** [SUR-05] — Markets and our models treat a returning starter as binary active/inactive rather than a ramp distribution.
- Contrarian rank 3 (Game theory & micro-incentives, score 1.907): **Referee/umpire crew bias interacting with pace and fouls** [GT-03] — Referee effects are usually tested as main effects; the interaction with pace/foul-prone stars is the actual signal and is unpriced.
- Auto-queued spec: `research/freebuff_runs/queue/00_FBQ-DREAM-20261230-T1-prot-slice-veto-reprice.md`
- Auto-queued spec: `research/freebuff_runs/queue/00_FBQ-DREAM-20261230-T2-copula-joint-tail-pricing.md`
- Auto-queued spec: `research/freebuff_runs/queue/00_FBQ-DREAM-20261230-RFC1-execution-cost-envelope.md`
- Auto-queued spec: `research/freebuff_runs/queue/00_FBQ-DREAM-20261230-C1-stale-quote-latency.md`
