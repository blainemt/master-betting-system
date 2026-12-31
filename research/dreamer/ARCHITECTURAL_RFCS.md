# ARCHITECTURAL RFCS — Spawn-Style Dreaming Pass

Append-only. Each pass produces 1-2 concrete Architectural Improvement RFCs with evidence, proposed clean architecture, expected impact, and an isolated benchmark test. No live production code is edited.

## RFC-DREAM-20261227-01 — Unified Real-Fill Cost Envelope (exact fee + RFQ premium + maker adverse selection) in the shared evaluator

- **Status:** PROPOSED (isolated prototype only; never edits live production code) | created 2026-12-27T23:56:08-0800 | trigger score 761.0
- **Owners:** Devon (Builder) + Maya (Red-Team Auditor)
- **Auto-queued prototype spec:** `research/freebuff_runs/queue/00_FBQ-DREAM-20261227-RFC1-execution-cost-envelope.md`

### Problem statement
Each study re-prices edges from product-of-leg-asks or zero-vig fair prices, so the same class of edge dies after the empirical RFQ premium and exact fee. Compute is spent re-discovering the same kill.

### Root cause (evidence from past runs)
Execution cost is modeled ad hoc per study (or not at all). Evidence in the last dream window: recent report failure tags: multiplicity_failure=377, fee_drag=331, maker_adverse_selection=299, rfq_premium_haircut=130; experiment_log last 14d rows=23391 invalid_fee=1798 discard=11797 keep=1117 paper_candidate=7; settled real tickets in window=207 win_rate=0.0435 net_pnl=-5.3032 roi=-0.008 Every marginal product-of-asks candidate flips negative once the RFQ/haircut and exact taker fee are applied (GC-006 E1: +0.96% product-of-asks vs -10.2% to -15.0% RFQ/haircut; MA-03: RFQ haircut makes -10.4%; FBQ-870 KILL).

### Proposed clean architecture
One pure-Python module `research/execution_cost_model.py` (read-only, never edits live code): `kalshi_taker_fee(p)` = ceil(0.07*C*p*(1-p)*100)/100 with C=1/p; `rfq_premium(n_legs, price_band, corr_class)` fit from FBQ-853 fills; `maker_adverse_selection(...)` wrapping `research/freebuff_runs/maker_fill_simulator.py` against `research/freebuff_runs/fbq404_work/shadow_sim.parquet` (fill-conditional E[y | ask_crosses_bid_pretip], strict min ask <= L at bid and bid+1c). `frozen_evaluator.py` reports gross EV, fee-only EV, and net-real-fill EV side by side; every queue brief declares its execution class up front.

### Expected impact
Kills the recurring false-positive class immediately (1,798 invalid_fee log rows and repeated RFQ-dead combo/period studies in the window); frees compute for families that can clear a real fill.

### Isolated benchmark test
Isolated prototype under `research/freebuff_runs/dream_rfc_exec_*` (Agent37 if heavy). Re-evaluate the 10 most recent candidate panels (GC-006 E1/E6, MA-02/03, FBQ-870) with the envelope on. PASS if every previously-failing panel shows net-real-fill EV <= 0 and at least one study demonstrates correct fee-only flagging; FAIL if any protected/live file changes or any ROI uses translated_main_fair.

### Guardrails
- Research only; prototype lives in `research/freebuff_runs/`; no edits to live models, recorders, or port 8787.
- Real-vig `consensus_main` or real Kalshi asks only; NEVER `translated_main_fair` (fair == ask) for ROI/EDGE.
- ET `slate_date` joins; full multi-date Dec-2026 F3 coverage (15+ dates, 23k+ legs); max slate date 2026-12-26.
- Any maker claim must use `maker_fill_simulator.py` against `fbq404_work/shadow_sim.parquet` with fill-conditional adverse selection (`E[y | ask_crosses_bid_pretip]`); raw `shadow_quotes.db` is offloaded.
- Heavy compute offloaded to Agent37 Tier 2; exact Kalshi fee; BH multiplicity control.


---

## RFC-DREAM-20261227-02 — Single ET Slate-Date Quote Panel + Coverage Manifest + Pre-Registered Cell Budget

- **Status:** PROPOSED (isolated prototype only; never edits live production code) | created 2026-12-27T23:56:08-0800 | trigger score 460.0
- **Owners:** Devon (Builder) + Maya (Red-Team Auditor)
- **Auto-queued prototype spec:** *(not queued this pass)*

### Problem statement
Studies rebuild joins independently, hit missing sport/date coverage mid-run, then sweep hundreds of unregistered cells that cannot clear multiplicity.

### Root cause (evidence from past runs)
No shared canonical panel/manifest and no pre-registered cell budget. Evidence: recent report failure tags: multiplicity_failure=377, fee_drag=331, maker_adverse_selection=299, rfq_premium_haircut=130; experiment_log last 14d rows=23391 invalid_fee=1798 discard=11797 keep=1117 paper_candidate=7; settled real tickets in window=207 win_rate=0.0435 net_pnl=-5.3032 roi=-0.008 GC-006 F3 audit shows 24 ET dates / 68,254 tickers available, yet repeated studies report NFL/MLB/NCAAB coverage missing or zero BH winners across 63+101+9 (MA-01/02/03) and 133 (E3) formal cells.

### Proposed clean architecture
`research/quote_panel/` with per-sport ET-date-partitioned parquet built once from `quote_time_log` + `results.jsonl` (Dec-2026 F3 gate: >= 15 ET dates, >= 23k legs; max slate_date 2026-12-26), a `manifest.json` (dates/tickers/settled counts, America/New_York slate_date, no UTC [:10] slicing), and `research/experiment_registry.jsonl` where each study registers formal cells and receives an alpha-spending cell budget; the evaluator writes results back automatically.

### Expected impact
Removes duplicate joins, surfaces coverage gaps before any compute, and makes multiplicity control structural instead of after-the-fact.

### Isolated benchmark test
Isolated build of manifest + registry under `research/freebuff_runs/dream_rfc_cov_*`. Re-run MA-01/02/03 cells from the registry. PASS if manifest coverage matches the GC-006 audit (24 ET dates, >= 23k settled tickers <= 2026-12-26) and registry reproduces published counts exactly with zero re-coded joins.

### Guardrails
- Research only; prototype lives in `research/freebuff_runs/`; no edits to live models, recorders, or port 8787.
- Real-vig `consensus_main` or real Kalshi asks only; NEVER `translated_main_fair` (fair == ask) for ROI/EDGE.
- ET `slate_date` joins; full multi-date Dec-2026 F3 coverage (15+ dates, 23k+ legs); max slate date 2026-12-26.
- Any maker claim must use `maker_fill_simulator.py` against `fbq404_work/shadow_sim.parquet` with fill-conditional adverse selection (`E[y | ask_crosses_bid_pretip]`); raw `shadow_quotes.db` is offloaded.
- Heavy compute offloaded to Agent37 Tier 2; exact Kalshi fee; BH multiplicity control.

---

## RFC-DREAM-20261228-01 — Maker-Fill Digital Twin: adverse-selection-priced shadow fills as first-class evaluator output

- **Status:** PROPOSED (isolated prototype only; never edits live production code) | created 2026-12-28T02:35:56-0800 | trigger score 438.0
- **Owners:** Devon (Builder) + Maya (Red-Team Auditor)
- **Auto-queued prototype spec:** `research/freebuff_runs/queue/00_FBQ-DREAM-20261228-RFC1-maker-fill-digital-twin.md`

### Problem statement
Maker studies quote ROI without fill probability or adverse selection, yet fills happen preferentially when informed flow crosses the bid.

### Root cause (evidence from past runs)
No shared fill simulator wired into the evaluator; raw shadow_quotes.db was offloaded, so studies must use shadow_sim.parquet or they skip the sim. Evidence: recent report failure tags: multiplicity_failure=377, fee_drag=333, maker_adverse_selection=298, rfq_premium_haircut=139; experiment_log last 14d rows=23395 invalid_fee=1798 discard=11801 keep=1117 paper_candidate=7; settled real tickets in window=207 win_rate=0.0435 net_pnl=-5.3032 roi=-0.008

### Proposed clean architecture
A reusable wrapper around `maker_fill_simulator.py` + `fbq404_work/shadow_sim.parquet` reporting fill-conditional E[y | ask_crosses_bid_pretip] (strict min ask <= L at bid and bid+1c) and fill rate; every maker hypothesis auto-reports adverse-selection-adjusted EV.

### Expected impact
Prices the -0.81pp to -2.19pp fill adverse selection into every maker claim and blocks unsupported maker ROI.

### Isolated benchmark test
Re-run FBQ-865 / GC-006 maker claims through the wrapper. PASS if fill-conditional EV reproduces the published -0.81pp..-2.19pp range within tolerance and every maker claim without the sim is flagged.

### Guardrails
- Research only; prototype lives in `research/freebuff_runs/`; no edits to live models, recorders, or port 8787.
- Real-vig `consensus_main` or real Kalshi asks only; NEVER `translated_main_fair` (fair == ask) for ROI/EDGE.
- ET `slate_date` joins; full multi-date Dec-2026 F3 coverage (15+ dates, 23k+ legs); max slate date 2026-12-26.
- Any maker claim must use `maker_fill_simulator.py` against `fbq404_work/shadow_sim.parquet` with fill-conditional adverse selection (`E[y | ask_crosses_bid_pretip]`); raw `shadow_quotes.db` is offloaded.
- Heavy compute offloaded to Agent37 Tier 2; exact Kalshi fee; BH multiplicity control.


---

## RFC-DREAM-20261228-02 — Unified Shrunk Calibration Layer (empirical-Bayes by sport x market x price band)

- **Status:** PROPOSED (isolated prototype only; never edits live production code) | created 2026-12-28T02:35:56-0800 | trigger score 130.0
- **Owners:** Devon (Builder) + Maya (Red-Team Auditor)
- **Auto-queued prototype spec:** *(not queued this pass)*

### Problem statement
Calibration is re-invented per study with different bins and shrinkage; gains do not compound and prior-fit improvements fail to replicate forward.

### Root cause (evidence from past runs)
No shared walk-forward calibration module. Evidence: recent report failure tags: multiplicity_failure=377, fee_drag=333, maker_adverse_selection=298, rfq_premium_haircut=139; experiment_log last 14d rows=23395 invalid_fee=1798 discard=11801 keep=1117 paper_candidate=7; settled real tickets in window=207 win_rate=0.0435 net_pnl=-5.3032 roi=-0.008

### Proposed clean architecture
One calibration module producing shrunk p by sport x market x price band with frozen walk-forward priors and coverage diagnostics; shared by prop/period studies without touching live models.

### Expected impact
Compounds calibration learning across studies and removes repeated prior-fit replication failures.

### Isolated benchmark test
Fit on 2023-26 outcomes, test on Dec-2026 F3 real asks <= 2026-12-26. PASS if Brier improves vs per-study calibration with date-cluster CI excluding 0.

### Guardrails
- Research only; prototype lives in `research/freebuff_runs/`; no edits to live models, recorders, or port 8787.
- Real-vig `consensus_main` or real Kalshi asks only; NEVER `translated_main_fair` (fair == ask) for ROI/EDGE.
- ET `slate_date` joins; full multi-date Dec-2026 F3 coverage (15+ dates, 23k+ legs); max slate date 2026-12-26.
- Any maker claim must use `maker_fill_simulator.py` against `fbq404_work/shadow_sim.parquet` with fill-conditional adverse selection (`E[y | ask_crosses_bid_pretip]`); raw `shadow_quotes.db` is offloaded.
- Heavy compute offloaded to Agent37 Tier 2; exact Kalshi fee; BH multiplicity control.

---

## RFC-DREAM-20261229-01 — Joint Game-Script Simulation Layer (minutes x pace x blowout hazard x foul trouble)

- **Status:** PROPOSED (isolated prototype only; never edits live production code) | created 2026-12-29T07:44:50-0800 | trigger score 133.0
- **Owners:** Devon (Builder) + Maya (Red-Team Auditor)
- **Auto-queued prototype spec:** `research/freebuff_runs/queue/00_FBQ-DREAM-20261229-RFC1-joint-gamescript-sim.md`

### Problem statement
Repeated threshold tweaks (blowout filters, margin cutoffs, spread gates) each patch one piece of the same game-script process; small marginal gains fail OOS.

### Root cause (evidence from past runs)
No shared joint simulator: prop models take point estimates of minutes/pace and ignore their dependence. Evidence: recent report failure tags: multiplicity_failure=390, fee_drag=375, maker_adverse_selection=253, rfq_premium_haircut=140; experiment_log last 14d rows=23749 invalid_fee=1798 discard=12152 keep=1119 paper_candidate=7; settled real tickets in window=207 win_rate=0.0435 net_pnl=-5.3032 roi=-0.008 GC-006 E2: blowout raises miss rate (11.22% vs 8.57%) but explains only ~9.2% of misses, while all spread/minute filters lose post-fee (-1.3% to -2.1%).

### Proposed clean architecture
One isolated simulator under `research/game_sim/` that generates joint distributions of minutes, pace, margin path, foul trouble and player stats from historical box/pbp parquet; the evaluator consumes its outputs. Filters become parameters of one model, not separate ad-hoc rules.

### Expected impact
One mechanism explains blowout benching, foul trouble, garbage time and pace interactions, reducing dead-end sweeps and improving joint prop calibration.

### Isolated benchmark test
Prototype on NBA Dec-2026 real-ask F3 panel (`_fbq711_work/f3_panel.parquet`) via Agent37. PASS if OOS Brier improves >= 0.002 with date-cluster CI excluding 0 at the fee-neutral gate on 2026-12-03..2026-12-26.

### Guardrails
- Research only; prototype lives in `research/freebuff_runs/`; no edits to live models, recorders, or port 8787.
- Real-vig `consensus_main` or real Kalshi asks only; NEVER `translated_main_fair` (fair == ask) for ROI/EDGE.
- ET `slate_date` joins; full multi-date Dec-2026 F3 coverage (15+ dates, 23k+ legs); max slate date 2026-12-26.
- Any maker claim must use `maker_fill_simulator.py` against `fbq404_work/shadow_sim.parquet` with fill-conditional adverse selection (`E[y | ask_crosses_bid_pretip]`); raw `shadow_quotes.db` is offloaded.
- Heavy compute offloaded to Agent37 Tier 2; exact Kalshi fee; BH multiplicity control.


---

## RFC-DREAM-20261229-02 — Closed Loss-Autopsy -> Feature-Queue -> Dreamer Loop

- **Status:** PROPOSED (isolated prototype only; never edits live production code) | created 2026-12-29T07:44:50-0800 | trigger score 69.0
- **Owners:** Devon (Builder) + Maya (Red-Team Auditor)
- **Auto-queued prototype spec:** *(not queued this pass)*

### Problem statement
Real-ticket post-mortems and research hypotheses live in separate files; failing ticket patterns do not reliably become pre-registered tests.

### Root cause (evidence from past runs)
No mechanical link from `research/loss_autopsy/feature_improvement_queue.jsonl` into the dreamer/ledger loop. Evidence: recent report failure tags: multiplicity_failure=390, fee_drag=375, maker_adverse_selection=253, rfq_premium_haircut=140; experiment_log last 14d rows=23749 invalid_fee=1798 discard=12152 keep=1119 paper_candidate=7; settled real tickets in window=207 win_rate=0.0435 net_pnl=-5.3032 roi=-0.008

### Proposed clean architecture
A small mapper that turns each missed-leg root-cause slice (e.g., PROT slice overpricing) into one ledger family entry plus one pre-registered queue test spec, with dedupe by slice key.

### Expected impact
Every real losing pattern becomes a tracked hypothesis family and a testable spec, closing the loop.

### Isolated benchmark test
Replay the 2026-12-26 postmortem through the loop. PASS if every root-cause slice yields one registry entry and zero manual steps.

### Guardrails
- Research only; prototype lives in `research/freebuff_runs/`; no edits to live models, recorders, or port 8787.
- Real-vig `consensus_main` or real Kalshi asks only; NEVER `translated_main_fair` (fair == ask) for ROI/EDGE.
- ET `slate_date` joins; full multi-date Dec-2026 F3 coverage (15+ dates, 23k+ legs); max slate date 2026-12-26.
- Any maker claim must use `maker_fill_simulator.py` against `fbq404_work/shadow_sim.parquet` with fill-conditional adverse selection (`E[y | ask_crosses_bid_pretip]`); raw `shadow_quotes.db` is offloaded.
- Heavy compute offloaded to Agent37 Tier 2; exact Kalshi fee; BH multiplicity control.

---

## RFC-DREAM-20261230-01 — Unified Real-Fill Cost Envelope (exact fee + RFQ premium + maker adverse selection) in the shared evaluator

- **Status:** PROPOSED (isolated prototype only; never edits live production code) | created 2026-12-30T02:49:56-0800 | trigger score 803.0
- **Owners:** Devon (Builder) + Maya (Red-Team Auditor)
- **Auto-queued prototype spec:** `research/freebuff_runs/queue/00_FBQ-DREAM-20261230-RFC1-execution-cost-envelope.md`

### Problem statement
Each study re-prices edges from product-of-leg-asks or zero-vig fair prices, so the same class of edge dies after the empirical RFQ premium and exact fee. Compute is spent re-discovering the same kill.

### Root cause (evidence from past runs)
Execution cost is modeled ad hoc per study (or not at all). Evidence in the last dream window: recent report failure tags: fee_drag=433, multiplicity_failure=432, maker_adverse_selection=250, rfq_premium_haircut=119; experiment_log last 14d rows=24518 invalid_fee=1798 discard=12917 keep=1123 paper_candidate=7; settled real tickets in window=192 win_rate=0.0312 net_pnl=-55.3371 roi=-0.088 Every marginal product-of-asks candidate flips negative once the RFQ/haircut and exact taker fee are applied (GC-006 E1: +0.96% product-of-asks vs -10.2% to -15.0% RFQ/haircut; MA-03: RFQ haircut makes -10.4%; FBQ-870 KILL).

### Proposed clean architecture
One pure-Python module `research/execution_cost_model.py` (read-only, never edits live code): `kalshi_taker_fee(p)` = ceil(0.07*C*p*(1-p)*100)/100 with C=1/p; `rfq_premium(n_legs, price_band, corr_class)` fit from FBQ-853 fills; `maker_adverse_selection(...)` wrapping `research/freebuff_runs/maker_fill_simulator.py` against `research/freebuff_runs/fbq404_work/shadow_sim.parquet` (fill-conditional E[y | ask_crosses_bid_pretip], strict min ask <= L at bid and bid+1c). `frozen_evaluator.py` reports gross EV, fee-only EV, and net-real-fill EV side by side; every queue brief declares its execution class up front.

### Expected impact
Kills the recurring false-positive class immediately (1,798 invalid_fee log rows and repeated RFQ-dead combo/period studies in the window); frees compute for families that can clear a real fill.

### Isolated benchmark test
Isolated prototype under `research/freebuff_runs/dream_rfc_exec_*` (Agent37 if heavy). Re-evaluate the 10 most recent candidate panels (GC-006 E1/E6, MA-02/03, FBQ-870) with the envelope on. PASS if every previously-failing panel shows net-real-fill EV <= 0 and at least one study demonstrates correct fee-only flagging; FAIL if any protected/live file changes or any ROI uses translated_main_fair.

### Guardrails
- Research only; prototype lives in `research/freebuff_runs/`; no edits to live models, recorders, or port 8787.
- Real-vig `consensus_main` or real Kalshi asks only; NEVER `translated_main_fair` (fair == ask) for ROI/EDGE.
- ET `slate_date` joins; full multi-date Dec-2026 F3 coverage (15+ dates, 23k+ legs); max slate date 2026-12-26.
- Any maker claim must use `maker_fill_simulator.py` against `fbq404_work/shadow_sim.parquet` with fill-conditional adverse selection (`E[y | ask_crosses_bid_pretip]`); raw `shadow_quotes.db` is offloaded.
- Heavy compute offloaded to Agent37 Tier 2; exact Kalshi fee; BH multiplicity control.


---

## RFC-DREAM-20261230-02 — Single ET Slate-Date Quote Panel + Coverage Manifest + Pre-Registered Cell Budget

- **Status:** PROPOSED (isolated prototype only; never edits live production code) | created 2026-12-30T02:49:56-0800 | trigger score 555.0
- **Owners:** Devon (Builder) + Maya (Red-Team Auditor)
- **Auto-queued prototype spec:** *(not queued this pass)*

### Problem statement
Studies rebuild joins independently, hit missing sport/date coverage mid-run, then sweep hundreds of unregistered cells that cannot clear multiplicity.

### Root cause (evidence from past runs)
No shared canonical panel/manifest and no pre-registered cell budget. Evidence: recent report failure tags: fee_drag=433, multiplicity_failure=432, maker_adverse_selection=250, rfq_premium_haircut=119; experiment_log last 14d rows=24518 invalid_fee=1798 discard=12917 keep=1123 paper_candidate=7; settled real tickets in window=192 win_rate=0.0312 net_pnl=-55.3371 roi=-0.088 GC-006 F3 audit shows 24 ET dates / 68,254 tickers available, yet repeated studies report NFL/MLB/NCAAB coverage missing or zero BH winners across 63+101+9 (MA-01/02/03) and 133 (E3) formal cells.

### Proposed clean architecture
`research/quote_panel/` with per-sport ET-date-partitioned parquet built once from `quote_time_log` + `results.jsonl` (Dec-2026 F3 gate: >= 15 ET dates, >= 23k legs; max slate_date 2026-12-26), a `manifest.json` (dates/tickers/settled counts, America/New_York slate_date, no UTC [:10] slicing), and `research/experiment_registry.jsonl` where each study registers formal cells and receives an alpha-spending cell budget; the evaluator writes results back automatically.

### Expected impact
Removes duplicate joins, surfaces coverage gaps before any compute, and makes multiplicity control structural instead of after-the-fact.

### Isolated benchmark test
Isolated build of manifest + registry under `research/freebuff_runs/dream_rfc_cov_*`. Re-run MA-01/02/03 cells from the registry. PASS if manifest coverage matches the GC-006 audit (24 ET dates, >= 23k settled tickers <= 2026-12-26) and registry reproduces published counts exactly with zero re-coded joins.

### Guardrails
- Research only; prototype lives in `research/freebuff_runs/`; no edits to live models, recorders, or port 8787.
- Real-vig `consensus_main` or real Kalshi asks only; NEVER `translated_main_fair` (fair == ask) for ROI/EDGE.
- ET `slate_date` joins; full multi-date Dec-2026 F3 coverage (15+ dates, 23k+ legs); max slate date 2026-12-26.
- Any maker claim must use `maker_fill_simulator.py` against `fbq404_work/shadow_sim.parquet` with fill-conditional adverse selection (`E[y | ask_crosses_bid_pretip]`); raw `shadow_quotes.db` is offloaded.
- Heavy compute offloaded to Agent37 Tier 2; exact Kalshi fee; BH multiplicity control.
