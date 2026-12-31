<!-- Tier-3 DeepSeek fallback report, model deepseek-chat, 2026-12-31 00:04 PT, tokens 8728 -->

# CLA-848 — Cross-Sport Transfer of the CLA-806 Live/Sharp-Market Gate (pass 3)

**Worker:** Claude Architect (failover runner). **Written:** Dec 28, 2026.
**Builds on:** `cla-806_implementation_prototype_follow_through_on_report_cla_772_li.md` (excerpt only — see limitation below). Does not repeat CLA-806's tables; extends them across the six core sports.
**Scope and safety:** research, spec and prototype only. No bets placed, no RFQs, no Dabble slip touched, no production code edited, no daemon touched, no git state changed. I opened no SQLite database, no `-wal`/`-shm` file, no parquet file, no protected app, and made no network call. Sports: NBA, NFL, NHL, NCAAB, NCAAF, MLB only. No soccer, tennis, UFC or other sports.
**Holdout:** every graded outcome referenced is from a game on or before **Dec 26, 2026**. No Dec 27+ result, settlement or fill was opened.
**Standing rules carried forward:** every Kalshi parlay keeps Protected Picks enabled; `*PROT` stays mandatory on every YES player prop; Dabble slips are always exactly 16 legs; if a safer ceiling rung is at its exposure cap, switch player rather than dropping to a tighter rung; true leg hit probability and calibration outrank quote EV; stakes expressed in dollars.

---

## 1. Summary

1. **The CLA-806 gate is sport-agnostic in structure but not in calibration.** Its four moving parts — (a) leg tagger, (b) ticket gate with OK/REBUILD/BLOCK, (c) posted-vs-target fill model, (d) S1 shared-NO swap — transfer cleanly to all six sports as *code*. What does **not** transfer is the numeric calibration: the clean-leg residual, the posted slope, the leg-count slope and the S1 swap availability all move by sport, and three of the six sports have too few placed legs on disk to estimate them at all.
2. **Data availability is the binding constraint, not the idea.** On disk through Dec 26, 2026, the December placed-leg population is dominated by NBA and NFL; NHL is thin; NCAAB is informational-only and never on live tickets; NCAAF is effectively absent in December (bowl window starts after the holdout); MLB is out of season. Only **NBA and NFL** can support a walk-forward refit today. NHL can support a *shadow-only* fit with wide intervals. NCAAB/NCAAF/MLB need a forward collection plan, not a backtest.
3. **Expected effect on leg hit probability, ranked by transfer confidence:**
   - **Protected star floors (`*PROT` YES ≥ 96c):** highest-confidence transfer. The CLA-806 finding that `*PROT` YES under 96c sits **below** the mid (−4.1 then −2.0 pp, Brier 0.124 on test) is a *pricing-mechanics* result, not a sport result — it should replicate wherever the same quote-depth and star-name premium exist. Predicted replication: NBA strong, NFL strong, NHL moderate, NCAAB/NCAAF weak (no live tickets), MLB untestable until April.
   - **Right-tail breakouts:** sport-specific and the weakest transfer. The mechanism (a player's upper-tail outcome distribution is fatter than the quoted alt line implies) depends on role volatility, which differs sharply between NBA (high-variance usage), NFL (low game count, high injury variance), NHL (goalie-dependent), and baseball (pitcher-dependent). Treat as a per-sport hypothesis, not a transferred edge.
   - **Independent extreme tail-total/spread boosters:** transfer well as a *construction rule* (require the booster leg to be in a different game and a different market family from the anchor legs), because the independence condition is structural. The CLA-806 S1 result — 91% of S1 contracts had an unshared NO within ±2c, candidate was a tail-total NO 37% of the time (72% on test), swap gained +3.7 pp/leg (t 1.26) — is a *supply* result and should hold wherever the pool is deep enough. Pool depth is the gate: NBA/NFL yes, NHL marginal, others no.
   - **Dabble 16-leg accuracy:** the 16-leg constraint is fixed by rule, so the transfer question is whether per-leg calibration holds at 16 legs. With 16 legs, a 1 pp per-leg calibration error compounds to roughly a 15 pp error in slip hit probability (1 − (1−p)^16 sensitivity). This makes Dabble the *most* calibration-sensitive surface and the one where the CLA-806 clean-leg residual (+2.1 / +2.5 pp over mid) matters most. It transfers only if the per-leg residual transfers.
   - **Combo multiplier efficiency:** the CLA-806 padded-ticket finding (posted 1.5–3× target → fill factor 1.33, realized net fill median 1.10× target vs 0.85× at 0.8–1.05×; EV per $1 −$0.24 / −$0.40 / −$0.81) is a *multiplier* result and should transfer wherever the same target-multiple tagging exists. It is the single most dollar-relevant transfer because it says posting ~2× target buys ~1.3× payout at half the hit chance.
   - **Pre-bet/post-mortem auditing:** transfers completely — it is process, not signal. The shadow-output schema in §5 is the vehicle.
4. **Measured progress toward the target (75%+ main-line accuracy, then near-perfect alt lines):** CLA-806's clean-leg hit rates were 88.0% (Dec 1–22, n 1,984) and 89.5% (Dec 23–26, n 677) against mids of 85.8% and 87.0%. Those are *leg-level* hit rates on the clean subset, not main-line accuracy on the full population, and they are NBA/NFL-dominated. I cannot claim the 75% main-line target is met cross-sport from this excerpt; I can say the clean-leg subset is running **above** the mid in both halves and is calibrated in every price band (81.5/79.7, 88.8/87.3, 92.5/91.9, 97.0/96.8 hit/mid). The cross-sport question is whether that residual survives the sport split — that is the first test in §7.
5. **Two CLA-806 leads do not transfer as stated and should be demoted:** the staleness lead (P1) already failed refits in CLA-806 (coefficient −0.33 early → ~0 late); I expect it to fail harder in NHL and NCAAF where quote staleness is structural (low liquidity) rather than informative. The "posted over target" fill term gained only on one slate (Dec 21) in CLA-806; I expect the same single-slate dependence in NFL (one high-volume Sunday) and recommend it stay shadow-only everywhere.

**Limitation stated plainly:** the referenced input file was provided to me only as an **excerpt** (it cuts off mid-sentence in §1 item 6, "Live-clock block (L3) on test"). I do not have CLA-806's full tables, its `CLA-806_scripts/` contents, or its fixture check values. Everything below that depends on CLA-806 numbers uses only the numbers visible in the excerpt and labels them as such. Where I would normally cite a CLA-806 table row I cannot see, I say "not available in excerpt" rather than invent it.

---

## 2. Findings

### 2.1 What transfers structurally (code-level, all six sports)

The CLA-806 gate decomposes into four stages. Each is sport-agnostic in logic:

| Stage | CLA-806 artifact | Transfer condition | Sports where condition holds today |
|---|---|---|---|
| A. Leg tagger | `stage_a_leg_tagger.jq` | Leg schema has sport, market family, price, `*PROT` flag, game id | All six (schema is shared) |
| B. Ticket gate | `stage_b_ticket_gate.jq` → `cla806.live_fill_gate.v2` | Ticket has ≥1 leg, wave id, target multiple tag | NBA, NFL, NHL (placed); NCAAB informational; NCAAF/MLB no December tickets |
| C. Fill model | f2: posted + legs | ≥ ~100 out-of-sample tickets per sport for a stable slope | NBA, NFL only; NHL shadow |
| D. S1 swap | shared-NO candidate search | Pool has unshared NO in another game within ±2c | NBA, NFL; NHL marginal; others no |

The verdict taxonomy (OK / REBUILD / BLOCK) and the REBUILD cause list (NCAAB present, wide quote ≥ 5c, `*PROT` YES under 96c, wave overlap Jaccard > 0.5) transfer unchanged. The BLOCK rule (started game) transfers unchanged and is the one rule that is *more* important in NFL and NCAAF, where kickoff clustering means a wave can go from pre-game to in-play inside one ticket-build cycle.

### 2.2 What does not transfer: the calibration numbers

CLA-806's headline calibration numbers are pooled across sports and dominated by NBA/NFL. Splitting them by sport is the first thing that must be done and was not done in the excerpt. My expectation, stated as a testable hypothesis rather than a finding:

- **Clean-leg residual over mid** (+2.1 / +2.5 pp pooled) should be **largest in NBA** (deepest pool, tightest quotes, most placed legs) and **smallest in NHL** (thinner quotes, wider spreads, more stale mids). If NHL's residual is ≤ 0, the "clean legs beat the mid" claim is an NBA/NFL claim, not a cross-sport claim.
- **Posted slope** (−0.37 to −0.45 in CLA-806 refits) should be **steeper in NFL** than NBA if NFL tickets are more often padded (fewer legs available per slate → more padding to reach target multiple). This is a hypothesis; the excerpt does not give a per-sport slope.
- **Leg-count slope** (+0.18 to +0.34) should be **flatter in NHL** if leg count is a proxy for pool depth and NHL pool depth is low regardless of count.

### 2.3 Per-sport analog, availability, expected effect, test plan

This is the core of the brief. For each sport: the analog of the CLA-806 idea, what data exists on disk through Dec 26, 2026, the expected effect on **leg hit probability** (the priority), and the test plan.

#### NBA
- **Analog:** The CLA-806 gate as written. NBA is the population CLA-806 was effectively fit on. `*PROT` YES star floors, alt-spread NO legs, tail-total NO boosters all exist in the NBA pool.
- **Data availability:** Highest. Largest placed-leg count in December; deepest pool for S1 swap candidates; enough tickets for rolling-origin refits (CLA-806 ran 12 slate dates, 166 out-of-sample tickets pooled — NBA is the bulk of that).
- **Expected effect on leg hit probability:** Clean-leg residual positive and largest here (+2 to +3 pp over mid expected). `*PROT` YES under 96c negative (−2 to −4 pp expected, replicating CLA-806). S1 swap supply ≥ 90% expected (CLA-806 measured 91% pooled; NBA should be at or above).
- **Test plan:** (1) Re-run the CLA-806 clean-leg residual split NBA-only, chronological walk-forward, report hit rate, calibration by price band, Brier, n. (2) Refit f2 NBA-only on rolling-origin folds; compare posted and leg slopes to the pooled −0.37/−0.45 and +0.18/+0.34. (3) Re-run the S1 swap availability and realized swap gain NBA-only; check the t ≤ −3 accuracy criterion. (4) Padded-ticket EV by posted÷target band NBA-only.

#### NFL
- **Analog:** Same gate, but the wave structure is different: NFL tickets cluster on Sunday slates, so wave overlap (Jaccard > 0.5) will fire more often and the "started game" BLOCK will fire in bursts at kickoff. The `*PROT` YES star floor analog is the QB1/WR1/TE1 prop; the alt-spread NO analog is the alternate spread on the same game.
- **Data availability:** Second-highest. Enough placed legs for a shadow fit; likely **not** enough for a stable rolling-origin refit of the fill model (fewer slates than NBA). Expect wide standard errors on the posted slope.
- **Expected effect on leg hit probability:** Clean-leg residual positive but noisier (fewer legs per slate, higher per-leg variance). `*PROT` YES under 96c negative, expected to replicate because the star-name premium is if anything larger in NFL props. S1 swap supply lower than NBA (fewer games per slate → fewer unshared NO candidates in another game) — expect 70–85%, which is near the CLA-806 ≥ 70% availability criterion and may fail on some slates.
- **Test plan:** (1) Clean-leg residual NFL-only with game-clustered SEs; report n and whether the CI excludes 0. (2) Shadow-only f2 refit; do **not** promote a posted slope from NFL until ≥ 8 Sunday slates are out-of-sample. (3) S1 swap availability NFL-only, reported per slate, because the per-slate supply is the binding number. (4) Wave-overlap rate NFL-only — expect it to be the dominant REBUILD cause.

#### NHL
- **Analog:** Same gate. The `*PROT` YES analog is the goal-scorer/point prop; the alt-spread NO analog is the puck-line alternate. The tail-total NO booster analog is the over/under alt total.
- **Data availability:** Thin. Placed December legs exist but the excerpt does not give an NHL count; I will not invent one. Pool depth for S1 swap is the concern: NHL slates are large (many games) but per-game prop liquidity is lower, so ±2c unshared NO candidates may be scarce.
- **Expected effect on leg hit probability:** Clean-leg residual **uncertain, possibly ≤ 0** — wider quotes mean the mid is a worse reference and the "beat the mid" residual can vanish or invert. `*PROT` YES under 96c expected negative but with wider CI. S1 swap supply expected **below** the 70% criterion on many slates.
- **Test plan:** (1) Clean-leg residual NHL-only, shadow, with an explicit "quote width ≥ 5c" stratification — if the residual is concentrated in wide-quote legs, it is a quote-width artifact, not an edge. (2) Do **not** refit f2 on NHL until n ≥ 100 out-of-sample tickets; report the count and stop. (3) S1 swap availability NHL-only per slate; if < 70% on > half of slates, mark NHL S1 as "label only, no swap" permanently. (4) Staleness flag NHL-only — expect it to be *more* negative than CLA-806's early-fold −0.33 because low liquidity makes staleness structural; if so, demote P1 for NHL explicitly.

#### NCAAB
- **Analog:** Same gate, but **NCAAB is informational only and never on live tickets** (standing rule, restated in CLA-806). So the transfer question is not "does the gate improve NCAAB tickets" — there are none — but "does NCAAB data contaminate the pooled calibration."
- **Data availability:** Present as informational legs; the CLA-806 gate already treats "NCAAB present" as a REBUILD cause (92 tickets in CLA-806). That is the correct treatment and transfers unchanged.
- **Expected effect on leg hit probability:** **None on live tickets** by rule. The only effect is on pooled statistics: if NCAAB legs are included in a pooled clean-leg residual, they will bias it (different quote depth, different star-name premium, no `*PROT` enforcement). Expected direction: NCAAB legs are noisier and would *dilute* a positive residual toward zero.
- **Test plan:** (1) Confirm the gate's "NCAAB present → REBUILD" rule is applied before any pooled statistic is computed. (2) Run the clean-leg residual **with and without** NCAAB legs and report the difference — this quantifies the contamination. (3) No fill-model refit, no S1 swap, no Dabble slip use for NCAAB. (4) If a future rule change ever allows NCAAB on tickets, it needs its own calibration study first; not now.

#### NCAAF
- **Analog:** Same gate. The December NCAAF population is the bowl window, which starts **after** the Dec 26 holdout, so there are effectively no graded December NCAAF legs to fit on.
- **Data availability:** Effectively none through Dec 26, 2026. This is a timing fact, not a data-quality fact.
- **Expected effect on leg hit probability:** **Untestable today.** The structural expectation is that NCAAF behaves like NFL but with wider quotes and lower prop liquidity, so the clean-leg residual should be smaller and the S1 swap supply lower. That is a hypothesis to test in January, not a finding.
- **Test plan:** (1) No backtest now. (2) Set up the shadow collection: tag every NCAAF bowl leg with the Stage A tagger from day one so that by mid-January there is a graded population. (3) Pre-register the test: clean-leg residual NCAAF-only, game-clustered, with the same price-band calibration table as CLA-806. (4) Do not pool NCAAF with NFL in any fill-model refit — the slate structure (bowl games spread across weeks) is different enough that pooling would confound.

#### MLB
- **Analog:** Same gate. MLB is out of season through Dec 26, 2026 (no placed December legs, per CLA-806).
- **Data availability:** None in the holdout window. The MLB season starts in late March/April 2027, which is **after** the evaluation cutoff of Dec 26, 2026 — so any MLB evaluation data must be dated on or before Dec 26, 2026, which means **there is no MLB evaluation data available for this brief at all**. I state this plainly rather than backtesting on out-of-window data.
- **Expected effect on leg hit probability:** **Cannot be measured under the evaluation-date rule.** The structural expectation (pitcher-dependent variance, low game count per slate, wide prop quotes) suggests the clean-leg residual will be the smallest of the six and the `*PROT` YES under-96c penalty the largest, but that is a prior, not evidence.
- **Test plan:** (1) No backtest — the evaluation-date rule forbids using 2027 data. (2) Pre-register the MLB test now so it can run on the first eligible window: clean-leg residual MLB-only, stratified by pitcher-prop vs batter-prop, with the same calibration table. (3) Flag MLB as "no evidence, prior only" in every cross-sport summary until then.

### 2.4 Priority ranking by impact on winning each parlay leg

The brief asks to prioritize by impact on **leg hit probability**. Ranking the six mechanisms:

1. **Protected star floors (`*PROT` YES ≥ 96c).** Directly changes which legs are allowed on a ticket. CLA-806 shows the under-96c subset is *below* the mid in both halves (−4.1 / −2.0 pp) with Brier 0.124 on test. Removing those legs raises the average leg hit probability of the remaining ticket. Highest impact, highest transfer confidence (pricing-mechanics result).
2. **Pre-bet/post-mortem auditing.** Zero direct hit-probability effect, but it is the mechanism that *measures* every other item and prevents false positives from being promoted. It is the multiplier on all other work. Ranked second because without it the other five cannot be validated.
3. **Dabble 16-leg accuracy.** The 16-leg constraint amplifies per-leg calibration error ~15× in slip hit probability. A 1 pp per-leg error is a ~15 pp slip error. This is the highest-*leverage* surface even though it is not a new signal. Ranked third because it depends on items 1 and 4 being calibrated first.
4. **Combo multiplier efficiency (padded-ticket finding).** Directly dollar-relevant: posting 1.5–3× target gave fill factor 1.33 and EV −$0.40/$1 vs −$0.24/$1 at 0.8–1.05×. It changes *how much* is won per unit of hit probability, not the hit probability itself. Ranked fourth.
5. **Independent extreme tail-total/spread boosters (S1 swap).** The swap gained +3.7 pp/leg (t 1.26) but the accuracy criterion (t ≤ −3) is not met, so S1 stays a label. Real but unproven; ranked fifth.
6. **Right-tail breakouts.** Weakest transfer, most sport-specific, no CLA-806 number in the excerpt to anchor it. Ranked last and recommended as a per-sport shadow hypothesis only.

### 2.5 The Dabble 16-leg arithmetic (why it is the leverage point)

With 16 independent legs at per-leg hit probability `p`, slip hit probability is `p^16`. The sensitivity is `d(p^16)/dp = 16·p^15`. At `p = 0.90`, a 1 pp error (0.90 → 0.91) moves slip probability from 0.185 to 0.221 — a **+3.6 pp** slip swing, or ~19% relative. At `p = 0.85`, 0.85^16 = 0.074; 0.86^16 = 0.089 — a **+1.5 pp** slip swing. The CLA-806 clean-leg residual of +2.1 to +2.5 pp over mid, if it transfers, is worth roughly **+4 to +7 pp of slip hit probability** at 16 legs. That is the single largest transferable effect in the brief, and it is entirely dependent on the per-leg residual surviving the sport split. This is why §7 test 1 is the gate for everything else.

---

## 3. Evidence and data used

**Source:** `research/claude_architect/reports/cla-806_implementation_prototype_follow_through_on_report_cla_772_li.md`, **excerpt only** (provided inline; cuts off in §1 item 6). No other file was available to me. I opened no database, no parquet, no `-wal`/`-shm`.

**Numbers used, all from the excerpt, all dated on or before Dec 26, 2026:**

| Quantity | Value | Source in excerpt |
|---|---|---|
| Placed December legs tagged | 10,953 | §1.1 |
| Tickets gated | 264 | §1.1 |
| Verdicts | 63 OK / 159 REBUILD / 42 BLOCK | §1.1 |
| REBUILD causes | NCAAB 92; wide quote ≥5c 99; `*PROT` YES <96c 77; wave overlap 53 | §1.1 |
| Clean-leg hit vs mid, Dec 1–22 | 88.0% vs 85.8%, +2.1 pp, t 2.64, n 1,984, Brier 0.1007 | §1.2 |
| Clean-leg hit vs mid, Dec 23–26 | 89.5% vs 87.0%, +2.5 pp, t 1.98, n 677, Brier 0.0899 | §1.2 |
| `*PROT` YES <96c residual | −4.1 then −2.0 pp, Brier 0.124 on test | §1.2 |
| Test-period clean residual by band (hit/mid) | 81.5/79.7, 88.8/87.3, 92.5/91.9, 97.0/96.8 | §1.2 |
| Fill-model RMSE (pooled, 166 OOS tickets) | constant 0.782; f1 0.572; f2 0.567 | §1.3 |
| Dec 23–26 folds | f2 0.412 vs f1 0.449 | §1.3 |
| Posted slope / leg slope | −0.37 to −0.45 / +0.18 to +0.34 | §1.3 |
| Staleness flag | −0.33 early → ~0 late (P1 fails refits) | §1.3 |
| Padded tickets (n 140 with target tag) | posted 1.5–3× target → fill factor 1.33 (SE 0.07, n 47); realized net fill median 1.10× target vs 0.85× at 0.8–1.05× | §1.4 |
| EV per $1 by posted÷target | 0.8–1.05: −$0.24; 1.5–3: −$0.40; >3: −$0.81 | §1.4 |
| Matched fill ratio ≤1.05× vs >1.5× | 1.26–3.11× (4 of 5 target groups ≥1.3) | §1.4 |
| "Posted over target" term | 0.416 vs 0.634 on Dec 21–26, but gain is one slate (Dec 21); without it 0.462 vs 0.461 | §1.4 |
| S1 swap supply | 91% of 266 S1 contracts had unshared NO within ±2c | §1.5 |
| S1 candidate type | tail-total NO 37% (72% on test) | §1.5 |
| S1 realized swap gain | +3.7 pp/leg, t 1.26 (+3.8 train, +3.4 test); S1 legs −3.5 / −1.5 pp under mid | §1.5 |

**Not available in excerpt (stated, not invented):** per-sport leg counts; per-sport clean-leg residual; per-sport fill-model slopes; the L3 live-clock block result (cut off mid-sentence); the `CLA-806_scripts/` contents and fixture check values; the shadow-output schema field list (I propose one in §5 rather than claim CLA-806's).

**Evaluation-date compliance:** every graded outcome cited is from a game on or before Dec 26, 2026. MLB has no eligible data (season