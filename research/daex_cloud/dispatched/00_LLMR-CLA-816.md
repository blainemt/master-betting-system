# [Rerouted from Claude] CLA-816: Leg-Selection Rules: Follow-through on report: CLA-779 — Live and Sharp-Market Integration: follow-through on CLA-727 (Leg-Selection Rules, pass 2 of CLA-697 / CLA-650 "Not found") (pass 3)

Original Claude job id: CLA-816

Follow-up pass 3: build on any earlier report on this topic, do not repeat it, and extend it with new data or tests. Topic: Follow-through on report: CLA-779 — Live and Sharp-Market Integration: follow-through on CLA-727 (Leg-Selection Rules, pass 2 of CLA-697 / CLA-650 "Not found"). Translate this topic into explicit leg-selection rules for Kalshi protected combos (100x, 250x, 500x, 1000x ladders) and Dabble 16-leg slips: inclusion thresholds, vetoes, exposure caps and independence requirements. Include worked examples. Prioritize impact on winning each parlay leg: protected star floors, right-tail breakouts, independent extreme tail-total/spread boosters, Dabble 16-leg accuracy, combo multiplier efficiency, and pre-bet/post-mortem auditing. Standing rules for this brief: scope is strictly our 6 core sports (NBA, NFL, NHL, NCAAB, NCAAF, MLB); never include soccer, tennis, UFC or other sports. Every Kalshi parlay keeps Protected Picks enabled, and *PROT stays mandatory on every YES player prop. Dabble slips are always exactly 16 legs. If a safer ceiling rung is at its exposure cap, switch to a different player rather than dropping to a tighter rung. Prioritize true leg hit probability and calibration over quote EV. Express stakes in dollars. Research/spec/prototype only: write only your report (and optional scripts/outputs beside it under research/claude_architect/reports/); never open master.db, pm.db, snapshots.db, any other SQLite database, or -wal/-shm files; never edit production code, place bets, create or accept RFQs, restart daemons, git commit, or git push. Never print secrets or API keys. Backtest only with information available before the prediction timestamp, use chronological walk-forward splits, and report hit rate, calibration, Brier score and sample sizes. Deliver concrete, implementable output: exact feature definitions, thresholds, pseudocode or prototype Python, a shadow-output schema, and promotion criteria.

Reference inputs (read-only):
- research/claude_architect/reports/cla-779_live_and_sharp_market_integration_follow_through_on_report_c.md

Derived settled-ticket data you may use (read-only CSV exports):
- research/claude_handoff/real_tickets_export.csv
- research/claude_handoff/real_ticket_legs_export.csv

REROUTE NOTE (Claude Bridge, CB-5): this brief was rerouted from the Claude Architect queue because the Claude workers are rate-limited (backoff until Dec 30 3:08 AM PT). Research/spec only. Never open master.db, pm.db, snapshots.db, odds_hist.db, any *.db/-wal/-shm, the recorder, port :8787, or live production models. Work only from the prior report(s) and derived JSONL/CSV/parquet/markdown files. No bets, no orders, no RFQs, no production edits, no daemon restarts, no git commit/push, never print secrets. Core 6 sports only (NBA, NFL, NHL, NCAAB, NCAAF, MLB). *PROT mandatory on every Kalshi YES player prop; Dabble slips exactly 16 legs; stakes in plain dollars; auto cash-out stays locked OFF. Forward promotion bar: t-stat >= 3. Nothing here goes live without Blaine's approval.

PRIOR REPORT TEXT IS EMBEDDED BELOW because this cloud lane cannot read the box filesystem. Base your follow-through on it.

===== BEGIN PRIOR REPORT research/claude_architect/reports/cla-779_live_and_sharp_market_integration_follow_through_on_report_c.md =====
# CLA-779 — Live and Sharp-Market Integration: follow-through on CLA-727 (Leg-Selection Rules, pass 2 of CLA-697 / CLA-650 "Not found")

Claude Architect, worker 7 · 2026-12-28, 10:34–10:48 AM PT · research, spec and prototype only. No bets, no RFQs, no dry-runs, no production edits, no daemons touched, no commit, no push.

**Starting point.** CLA-727 produced `cla727.leg_rules.v1`: two accuracy vetoes that hold out of sample (K1: YES props must be `*PROT`; K2: `*PROT` YES only at mid ≥ 0.96), plus independence and exposure rules (K3–K10, D1–D6). It did not say how those rules interact with the live layer. That layer is Kalshi steam, Odds API sharp lines, injury and goalie news, and in-game state. This pass answers that question on the same placed-leg panel, without re-running CLA-727's calibration bands, pair correlations or reuse tables:

1. Which K-compliant legs can the live layer see at all?
2. Among K-passing legs, do steam, news, timing or quote-age cells sit off price?
3. Ticket level: does adding a live gate on top of K1/K2/K10 raise expected wins? This uses CLA-727's counterfactual.
4. Does injury news or shared steam break the independence that K5/K7 assume?
5. In-game state: is K10 enough, or is a first-20-minutes block needed on top of it?
6. Can anything in the live layer *boost* a leg (add it or raise its p)?

**Holdout.** Every graded row is from a game dated Dec 26, 2026 or earlier. No Dec 27+ result was opened. No SQLite database was opened. `data/prewarm_pool/latest_pool.json` and its `odds_cache/*.json` were read only for quotes, timestamps and field coverage. The pool was first read at its 10:27:33 AM PT build (241 legs) and was rewritten at 10:38:15 AM PT (240 legs) during this run, the CLA-725 trap. §9 uses the 10:38:15 build, with lead computed from that build's `generated_pt`.

**Method.** `python3` cannot run in this runner. Every number comes from an inline, read-only `jq` program; the programs are in `CLA-779_scripts/README.md`. Panel `CLA-779_scripts/l779.jsonl` is CLA-765's `l765.jsonl`: 10,953 placed ticket-legs on 277 tickets, Dec 3–26. That file is j650 joined with the placement-time book, the tracker's 60-minute steam window, lead to start and CLA-708's news fields. Each leg is tagged with its first failing CLA-727 rule. Residual r = y − p in percentage points, where p is the placement price p2 used by CLA-650/697/727. SEs are game-clustered. Folds follow CLA-727: **dev** Dec 3–15 and **test** Dec 16–26. Steam is computed in integer half-cents (CLA-718 float trap). The prototype `CLA-779_scripts/cla779_live_layer_v1.py` has **not been executed**.

---

## 1. Verdict and executive summary

**Verdict: adopt `cla779.live_layer.v1` (§8) as a shadow layer that sits after `cla727.leg_rules.v1`. Nothing is promoted. The research-only hold stands, and Blaine decides.** The live layer is a re-quote, hold and block layer only. It never changes a leg probability (p_used = submit-time mid) and never adds or boosts a leg. Its blocks are justified by standing orders and by trust in the clock and the book, not by accuracy. 78 tests are logged. Two level cells pass Holm, both in the dev fold only, both *above* price, and the one that could be walk-forward tested fails. **0 promotions.**

1. **The live layer is blind on almost every leg CLA-727 keeps, except NO ceilings.**
   - Of 3,466 K-passing placements, steam was observable on 1,558, all of them NO ceilings.
   - Kalshi steam windows: **0 of 116** `*PROT` 96¢+ placements, 0 of 167 boosters, 0 of 51 game lines.
   - News state was known for 13 of 116 `*PROT` 96¢+ placements and 0 boosters.
   - So for star floors and boosters, the only live inputs are a submit-time Kalshi GET, the Odds API game snapshot, and the ESPN injury or goalie state. Steam gates there are NOT_EVALUATED, never PASS. This agrees with CLA-765/770/773 and extends their finding to CLA-727's NO-ceiling-inclusive rule set.
2. **K-passing NO ceilings are at or above price in every live cell** (unique contracts, §4).
   - Overall: dev +1.3 (SE 1.4), test +1.8 (0.9).
   - Steam 2¢ against since selection: test 11/11 hit, because K3/K10 re-check the mid and the mid had already absorbed the move.
   - News in flight (public but not yet in our ESPN snapshot): test −1.4 (4.1, 56 contracts, 15 games), which is noise.
   - Lead > 6 h: dev −1.0 (4.9), test +3.7 (6.8).
   - In play past 20 minutes at ≥ 90¢: −0.0 (3.1, 40 contracts).
   - No cell supports a live accuracy veto on K-compliant NO ceilings.
3. **Ticket counterfactual: no live gate adds expected wins out of sample** (§5).
   - Baseline is K2+K1+K10 at 8.41 expected wins (realized 4).
   - Adding the steam-against-2¢ gate gives +0.81, all from a single 2-leg Dec 3 ticket. Test is +0.00.
   - The 1¢ version gives +1.41 overall, which is two dev tickets with lone misses; test is −0.15.
   - Every other gate removes winners: news-in-flight −1.55, quote age > 90 min −1.03, lead > 6 h −0.82, any in-play −0.12.
   - The fail-closed start check removes −2.45 in this panel, but only because historical rows lack a start time (§5.2). In live use it is a safety rule, not a selector.
   - **So steam is a REQUOTE trigger, not a veto. News and timing are HOLD triggers, not vetoes.**
4. **Injury news does not break leg independence** (§6).
   - Different-player same-game residual correlation is near zero in every news state:
     - same team, both legs with team news: r +0.034 (SE 0.019);
     - same team, no news: +0.025 (0.014);
     - opposite team: −0.001 to +0.001.
   - K5 (one leg per player) and K7 (game share) need no news-conditional tightening.
   - Pairs where both legs saw ≥ 1¢ adverse steam co-missed 7 times against 2.3 expected (r +0.185, SE 0.149, 118 pairs). That is too thin to act on and becomes shadow **S779-2**.
5. **In-game state: K-rules already absorb the early in-play loss** (§7).
   - The first-20-minutes shortfall found in CLA-745 sits on legs that K-rules veto anyway: K2 `*PROT` under 96¢ −11.3 (6.0), K4 alt-spread NO −15.5, total floor YES −15.0.
   - K-passing NO ceilings in their first 20 minutes run +2.4 (2.5, 70 contracts, 18 games).
   - L5 nonetheless keeps the first-20-minutes block on every class. That costs about nothing in expected wins (E20 +0.01) and protects against the in-play clock and book defects (CLA-649/700/745).
6. **No boost survives.**
   - Stale-quote NO ceilings (tracker quote age > 90 min) hit above price in both folds: +6.4 (1.7) dev, +4.9 (1.8) test; within date × series +5.2.
   - A walk-forward offset fails: ΔBrier +0.00067 (SE 0.00059, z 1.1), and the late half reverses (−0.00015).
   - Tracker cadence is 91–137 min (CLA-668), so "age" mostly measures the tracker's polling phase, not a quiet market.
   - Kept as shadow **S779-1**, ranking-only.
   - Steam-with legs (13/14) and risen mids are already priced (CLA-693).
7. **Today's pool (10:38 AM PT rebuild) under K + live tags** (§9).
   - 35 legs pass the K stage before assembly.
   - Every NBA and NFL leg, including all 5 `*PROT` ≥ 96¢ anchors, is **L4_EARLY** (> 6 h). Re-quote them in the T−6 h to T−3 h window.
   - Six NHL team-total NOs carry the **G6 goalie hold**.
   - The ARMY–VT legs must be submitted before 10:50 AM PT, or not at all.
   - Stage gap found: the ARIZ moneyline YES at 0.805 passes K, because CLA-727 has no game-line floor. Proposed fix: **K4b, game-line YES/NO at mid ≥ 0.85**.

---

## 2. Data

| Input | Rows | Use |
|---|---|---|
| `CLA-765_scripts/l765.jsonl` → `CLA-779_scripts/l779.jsonl` | 10,953 ticket-legs · 277 tickets · Dec 3–26 · 4,200 with a 60-min tracker steam window · 8,643 with lead · 2,139 with ≥ 1 team news item | P1–P6 |
| `data/prewarm_pool/latest_pool.json` | 10:27:33 AM PT build: 241 legs, all pregame (NBA 147, NHL 55, NFL 20, NCAAF 19). Rewritten 10:38:15 AM PT: 240 legs, 147 `*PROT` | P7 worked example on the 10:38 build, no results |
| `data/prewarm_pool/odds_cache/game_{nba,nhl,nfl,ncaaf}.json` | 510 / 1,590 / 1,908 / 1,800 bookmaker-market `last_update` stamps | Staleness check (§8.3) |

**Verdict tags** (`kv`, the first rule that fails, in this order):
- K8: NCAAB.
- K0: no price.
- K1: STD_PROP_YES.
- K2: PROT_FLOOR_YES under 0.96.
- K10: in-play NO ceiling under 0.90.
- K3: NO ceiling under 0.85.
- K4: booster (tail-total NO, alt-spread NO, total floor YES) under 0.90.
- PASS: everything else.

K4's width and sharp-agreement checks cannot be applied to the historical panel because it has no per-leg sharp p.

| kv | Placements | Tickets | Hit % | Mean p % | Steam window % | Lead known % | In play % |
|---|---|---|---|---|---|---|---|
| PASS | 3,466 | 189 | **91.0** | 90.1 | 45.0 | 85.2 | 5.7 |
| K2 | 2,080 | 85 | 83.8 | 87.5 | 0 | 59.2 | 6.1 |
| K1 | 1,093 | 122 | 81.5 | 84.9 | 69.0 | 86.4 | 18.3 |
| K3 | 1,236 | 156 | 81.0 | 76.1 | 62.2 | 86.8 | 0 |
| K8 | 1,162 | 104 | 84.3 | 82.5 | 86.7 | 99.7 | 8.8 |
| K4 | 480 | 78 | 82.7 | 80.2 | 0 | 85.6 | 22.9 |
| K10 | 272 | 41 | 76.5 | 81.1 | 41.2 | 100 | 100 |
| K0 | 1,164 | 45 | 80.2 | — | 0 | 51.5 | 11.2 |

---

## 3. P0 — What the live layer can see on K-compliant legs

K-passing placements by class:

| Class (PASS only) | Placements | Unique | Steam window | Lead known | In play | News state known | News in flight |
|---|---|---|---|---|---|---|---|
| PROP_CEILING_NO | 3,132 | 1,633 | **1,558** | 2,783 | 162 | 917 | 132 |
| PROT_FLOOR_YES (≥ 96¢) | 116 | 38 | **0** | 23 | 0 | 13 | 0 |
| TAIL_TOTAL_NO (≥ 90¢) | 83 | 32 | 0 | 55 | 5 | 0 | 0 |
| ALT_SPREAD_NO (≥ 90¢) | 51 | 22 | 0 | 36 | 5 | 0 | 0 |
| TOTAL_FLOOR_YES (≥ 90¢) | 33 | 17 | 0 | 13 | 11 | 0 | 0 |
| Game lines (ML/spread YES/NO) | 51 | 37 | 0 | 44 | 16 | 0 | 0 |

**Read.**
- **Protected star floors and boosters are steam-blind.** The tracker never recorded a 60-minute window for a `*PROT` or a non-NCAAB booster contract (CLA-765). The only live check that can run on them is a **submit-time Kalshi orderbook GET** compared with the quote they were selected on. In the prototype, that comparison is the steam check (L2).
- **News coverage is player-only.** Boosters get news effects only through the book. For NHL that means the goalie confirmation (G6). For other sports, the Odds API line move is the channel, and CLA-643 showed that the tail-total mid absorbs the DK move.
- **Lead is missing on 80% of `*PROT` 96¢+ placements.** These are the Dec 25–26 receipt lineage, where `placed_at` was missing (CLA-767). In live use, lead must be computed at submit from a trusted start, which is L0.

---

## 4. P1 — K-passing NO ceilings by live cell (unique contracts, residual vs placement price)

| Cell | Dev n/g · hit · p · r (SE) | Test n/g · hit · p · r (SE) · Brier |
|---|---|---|
| All K-pass NO ceilings | 495/53 · 90.7 · 89.4 · +1.3 (1.4) | 1,138/90 · 92.4 · 90.6 · **+1.8 (0.9)** · 0.070 |
| Steam blind | 110/16 · 87.3 · 90.2 · −2.9 (3.8) | 609/76 · 92.9 · 91.2 · +1.8 (1.0) · 0.064 |
| Steam ≥ 2¢ against | n 2 | 11/10 · **100** · 89.2 · all hit |
| Steam flat (< 2¢) | 377/48 · 91.8 · 89.1 · +2.7 (1.5) | 504/56 · 91.3 · 89.9 · +1.3 (1.6) · 0.080 |
| Steam ≥ 2¢ with | 6/5 · 83.3 · 88.9 · −5.6 (15.0) | 14/9 · 100 · 88.6 · all hit |
| News in flight (`tmK` false) | 5/2 · all hit | 56/15 · 89.3 · 90.6 · −1.4 (4.1) · 0.094 |
| News seen (`tmK` true) | 73/9 · 94.5 · 90.2 · +4.3 (1.7) | 399/40 · 92.5 · 90.4 · +2.1 (1.4) · 0.069 |
| Any team news (`tmN` ≥ 1) | 78/10 · 94.9 · 90.0 · +4.8 (1.7) | 455/44 · 92.1 · 90.4 · +1.7 (1.4) · 0.072 |
| Lead > 6 h | 51/11 · 88.2 · 89.2 · −1.0 (4.9) | 14/6 · 92.9 · 89.1 · +3.7 (6.8) |
| Lead 1–6 h | 333/37 · 88.9 · 89.2 · −0.3 (1.8) | 560/42 · 93.0 · 90.8 · +2.2 (1.5) · 0.064 |
| Lead 0–1 h | 94/14 · 96.8 · 89.6 · **+7.2 (1.7)** | 395/41 · 91.9 · 90.2 · +1.7 (1.4) · 0.074 |
| In play 0–20 min (≥ 90¢) | 17/4 · all hit | 31/10 · 90.3 · 92.0 · −1.7 (4.5) |
| In play > 20 min (≥ 90¢) | 0 | 40/13 · 92.5 · 92.5 · −0.0 (3.1) |
| Lead unknown | 0 | 98/20 · 90.8 · 89.8 · +1.1 (2.2) |
| Quote age > 90 min | 154/45 · 95.5 · 89.1 · **+6.4 (1.7)** | 189/41 · 94.7 · 89.9 · **+4.9 (1.8)** · 0.054 |
| Quote age ≤ 90 min | 241/48 · 88.8 · 89.2 · −0.4 (2.1) | 421/63 · 89.8 · 89.9 · −0.1 (1.7) · 0.091 |

**Read.**
- **Steam.** Once K3/K10 are applied to the mid that already reflects the move, adverse steam does not predict misses. The 11 steam-against contracts that still cleared 85¢ all hit. CLA-769 found the moved-leg loss on steam-against legs *below* the floor; K3 removes those. **Steam's job at submit is to force a re-quote and a re-check of the K threshold on the new mid.** This replicates CLA-771 R4 on CLA-727's rule set.
- **News.** News-in-flight NO ceilings run −1.4 (SE 4.1). CLA-765's S738-1 shortfall (−29.9) was on `*PROT` AST/PTS legs under 96¢, which K2 vetoes. On the K-passing set, news is a HOLD trigger for feed latency, not a veto.
- **Timing.** No lead band runs below price in the test fold. The dev 0–1 h cell (+7.2) passes Holm but falls to +1.7 in test. It is a level effect in a small number of games and not a selector.
- **Quote age** is tested in §7.

---

## 5. P2 — Ticket counterfactual: live gates stacked on CLA-727's accuracy vetoes

Method from CLA-727 N2: each flagged leg is replaced by a leg at the same price that hits with probability p. Expected wins = Σ over tickets Π(unflagged y) × Π(flagged p). Realized wins: 4 (dev 3, test 1).

| Gate stack | Legs replaced | Expected wins | Dev | Test | Δ vs K2+K1+K10 |
|---|---|---|---|---|---|
| none | 0 | 4.00 | 3.00 | 1.00 | — |
| K2 | 2,080 | 7.35 | 3.00 | 4.35 | — |
| K2+K1 | 3,173 | 8.85 | 3.31 | 5.54 | — |
| **K2+K1+K10 (baseline)** | 3,445 | **8.41** | 3.31 | 5.10 | 0 |
| + steam ≥ 2¢ against (SA2) | 3,487 | 9.22 | 4.12 | 5.10 | +0.81 (dev only, one ticket) |
| + steam ≥ 1¢ against (SA1) | — | 9.82 | 4.86 | 4.96 | +1.41 (dev +1.55, **test −0.15**) |
| + steam ≥ 2¢ with (SW2) | 3,500 | 8.41 | 3.31 | 5.10 | 0.00 |
| + news in flight (NIF) | 3,670 | 6.86 | 3.31 | 3.54 | **−1.55** |
| + in play 0–20 min (E20) | 3,638 | 8.42 | 3.31 | 5.11 | +0.01 |
| + any in play (IP) | 3,986 | 8.29 | 3.31 | 4.98 | −0.12 |
| + quote age > 90 min | 4,856 | 7.38 | 3.35 | 4.03 | −1.03 |
| + lead > 6 h | 4,129 | 7.59 | 3.35 | 4.24 | −0.82 |
| + lead unknown (fail-closed start) | 4,757 | 5.96 | 0.96 | 5.00 | −2.45 |
| + SA2 + NIF + E20 | 3,901 | 7.67 | 4.12 | 3.55 | −0.74 |
| K2+K1+K8+K10+E20 | 4,776 | 9.65 | 4.69 | 4.97 | +1.24 (NCAAB, dev) |

K2+K1 is 8.85 here against CLA-727's 9.22. The difference is that CLA-727's K1 also covered NCAAB unprotected YES legs and used a `pr` price fallback; here K8 is applied first.

### 5.1 Attribution of the steam gains (`p2b_steam_gate_attribution.json`)

- **SA2 (+0.81).** One ticket: `QDa`, Dec 3, 2 legs. The one steam-against leg was the ticket's lone miss. No test-fold ticket changes.
- **SA1 (+1.41).** That same ticket, plus a Dec 9 7-leg ticket (`DEC09A`) whose steam-flagged legs held its one miss. In test, the gate removes legs that hit on four tickets: D25_500 −0.076, D25A_50 −0.041, DEC10B −0.051 (dev), D25B_50 −0.010.
- Counting tickets rescued this way is selection on the outcome. The expected-wins table is the honest measure, and in the test fold it says **no steam veto**.

### 5.2 The fail-closed start check

It looks costly (−2.45) only because 2,310 historical placements have no lead. Dec 3–15 placements without a start are mostly early waves that hit. In production, the start is computed at submit from a trusted source (Odds API commence, or ESPN), so L0 HOLD fires only when the source is `kalshi_occurrence_datetime(unreliable)` or missing. In today's pool that is 4 legs of 240, all OKST–CLEM on Dec 29. L0 stays a **safety rule**: CLA-704/745 showed a 3-hour fallback clock defect that mislabels in-play legs as pregame.

**Read.** Under CLA-727's vetoes the live layer has nothing left to veto for accuracy. Its value is in keeping the probability honest: re-quote when the book moved, hold when the news feed or goalie state is not current, and block when the clock or book cannot be trusted.

---

## 6. P3 — Does injury news or shared steam break leg independence (K5/K7)?

Different-player pairs in the same game, unique contracts. Player props only (`*PROT` floors, standard YES, NO ceilings), non-NCAAB. e = y − p; r = Σ e_i e_j / Σ (e_i² + e_j²)/2; game-linearized SE.

| Pair state | Pairs / games | r (SE) | Co-misses vs expected at p |
|---|---|---|---|
| Same team, team news on both legs | 8,371 / 58 | +0.034 (0.019) | 149 vs 177.9 |
| Same team, news on one leg | 2,560 / 21 | +0.048 (0.048) | 64 vs 40.8 |
| Same team, no news | 18,101 / 135 | +0.025 (0.014) | 381 vs 371.2 |
| Opposite team, news both | 5,009 / 27 | −0.000 (0.013) | 82 vs 75.5 |
| Opposite team, news one | 12,426 / 43 | −0.001 (0.013) | 220 vs 248.0 |
| Opposite team, no news | 20,617 / 109 | +0.001 (0.008) | 516 vs 486.6 |
| Both legs ≥ 1¢ adverse steam | 118 / 40 | **+0.185 (0.149)** | **7 vs 2.3** |
| One leg adverse steam | 4,071 / 70 | −0.020 (0.026) | 105 vs 80.4 |
| Neither | 62,895 / 158 | +0.015 (0.008) | 1,300 vs 1,317.3 |

**Read.**
- A teammate injury changes the *level* of affected legs, and the mid prices that. It does not make different players' outcomes co-move. K5 and K7 need no news-conditional tightening. This agrees with CLA-727 §5.1, CLA-087 and CLA-348.
- **Both-legs-steamed pairs** co-miss about three times as often as calibrated legs would. That is 118 pairs and 7 events, z ≈ 1.2.
- Mechanism hypothesis: a game-script or lineup shock that the market caught on both legs but not fully on either.
- Shadow **S779-2**: on a ticket, if two different-player legs in one game both show ≥ 1¢ adverse movement since selection, keep at most one. This is a tie-break only, and it is never applied to `*PROT` 96¢+ anchors, which are steam-blind anyway.

---

## 7. P4–P6 — In-game state, and the quote-age "boost" candidate

### 7.1 In-play legs by K verdict × minutes into play (unique contracts, non-NCAAB)

| Verdict · class | 0–20 min n/g · hit · p · r (SE) | 20–60 min | 60+ min |
|---|---|---|---|
| **PASS · NO ceiling (≥ 90¢)** | 70/18 · 94.3 · 91.9 · **+2.4 (2.5)** | 32/6 · 90.6 · 92.5 · −1.8 (3.6) | 12/7 · 91.7 · 92.1 · −0.5 (8.5) |
| K10 · NO ceiling < 90¢ | 104/16 · 81.7 · 81.6 · +0.2 (3.6) | 39/9 · 74.4 · 82.1 · −7.7 (4.7) | 52/8 · 84.6 · 79.7 · +4.9 (4.9) |
| K2 · `*PROT` < 96¢ | 57/6 · 75.4 · 86.8 · **−11.3 (6.0)** | 22/2 · 77.3 · 85.8 · −8.6 (13.6) | — |
| K4 · alt-spread NO < 90¢ | 13/2 · 69.2 · 84.7 · −15.5 (8.5) | 9/4 · −7.9 | 9/8 · +13.3 |
| K4 · total floor YES < 90¢ | 10/2 · 70.0 · 84.9 · −15.0 (19.3) | 10/2 · +3.2 | — |
| K4 · tail-total NO < 90¢ | 9/3 · all hit | 6/4 · +4.8 | 22/15 · 90.9 · 66.3 · +24.6 (7.7) |
| K1 · standard YES prop | 81/12 · 90.1 · 87.1 · +3.0 (2.0) | 31/3 · −3.1 | 54/15 · −0.9 |

**Read.** The early in-play loss in CLA-641/745 (−9.9 pp in the first 20 minutes) is concentrated in `*PROT` under 96¢ and K4-vetoed boosters, which CLA-727 already removes. K-passing NO ceilings at ≥ 90¢ are at or above price in the first 20 minutes. **K10 as written is sufficient for accuracy.** L5 still blocks the first 20 minutes on every class. The expected-wins cost is +0.01 (§5), so the block is free. It guards against the in-play clock defects (CLA-649/704) and against non-tight in-play books (CLA-700: −8.8 vs ask), which the panel's mid cannot see. In-play legs of any other class stay blocked.

### 7.2 Quote age > 90 min on NO ceilings (stratified and walk-forward)

- **Stratified within date × series** (35 strata, 339 vs 582 contracts): +5.2 pp (binomial SE 2.0). Dev +6.4 (2.9), test +4.2 (2.7). The series mix is similar in both arms (NBA PTS/REB/3PT/AST, NHL PTS).
- **Walk-forward.** An expanding window over dates, with a per-arm shrunk offset Σ(y−p)/(n+50), tested on Dec 16–26 (617 legs, 7 dates):
  - ΔBrier vs price is **+0.00067 (SE 0.00059, z 1.1)**;
  - the early half is +0.00154 and the late half −0.00015;
  - the last fitted offsets were +4.6 pp (stale) and −0.4 pp (fresh).
- **Why not a boost.**
  - The WF z is far below 3.0, and the late half reverses.
  - "Age" is the time since the forward tracker last logged a quote, and the tracker polls every 91–137 min (CLA-668). The flag mostly records where in the tracker cycle the wave was placed, not market quietness.
  - CLA-642 found the quiet-quote WF null, and CLA-637 found age null on tight books.
- Shadow **S779-1** is ranking-only. Among otherwise equal K3-compliant NO ceilings, prefer the one whose submit-time book has not moved since selection. No probability change.

---

## 8. Specification — `cla779.live_layer.v1` (runs after `cla727.leg_rules.v1`)

### 8.1 Principles

1. **p_used = submit-time two-sided mid**, in integer half-cents. The live layer never adjusts p and never adds a leg.
2. Outputs are **PASS / REQUOTE / HOLD / BLOCK**. On REQUOTE, re-GET the book, recompute the mid, re-run `leg_vetoes` (K2/K3/K4/K10 thresholds on the new mid), and keep the leg only if it passes. On HOLD, retry at the next scheduled build. If the hold is still unresolved at T−10 min, the leg is dropped.
3. A live check that cannot run is **NOT_EVALUATED**, never PASS (CLA-697). Steam on `*PROT` floors and boosters is always NOT_EVALUATED from the tracker. The submit-time book versus the selection quote is the only steam measure for them.
4. **Switch-player rule unchanged.** If a leg on player X is held, blocked or capped, take the next compliant leg on a different player. Never take a tighter rung on X.

### 8.2 Rules

| ID | Kind | Rule | Evidence |
|---|---|---|---|
| L0 | Safety | Start must come from Odds API `commence_time` or ESPN; the trusted clock is min(ESPN, Odds API) (CLA-700). `kalshi_occurrence_datetime(unreliable)` or missing → **HOLD**. Recompute lead at submit, never from the pool build | CLA-649/704/745; 4 of 240 pool legs today |
| L1 | Staleness | Submit-time Kalshi orderbook GET ≤ **60 s** old and two-sided, otherwise **BLOCK** (GET failed) or **REQUOTE** (stale). Pool quote > **120 min** old → REQUOTE (CLA-675). Price everything on this book (CLA-771: the tracker quote is the trap) | CLA-771 R4 null on the placement book |
| L2a | Steam | \|mid_submit − mid_selected\| ≥ **2¢** → **REQUOTE**, whichever direction. Never veto on direction, never boost on steam-with | §4: K-passing steam-against 11/11; §5 SA2/SA1 test +0.00/−0.15 |
| L2b | Sharp | Boosters: Odds API snapshot fetch ≤ **15 min**, otherwise refetch. `last_update` equals the poll stamp: all 5,808 bookmaker-market stamps fall 18:23:55–18:27:38Z on a fetch at 18:27Z. Book staleness therefore cannot be read from `last_update`; fetch time is the only clock. K4's \|sharp_p − mid\| ≤ 3 pp is checked on the refetched p | odds_cache stamps; CLA-182 |
| L3a | News feed | Player legs: ESPN injury snapshot ≤ **10 min** old, otherwise **HOLD** (detection lag median 128 min, CLA-708) | CLA-708/765 |
| L3b | News hold | Any new team news item within 20 min → **HOLD 20 min**, then REQUOTE | CLA-765 L2; §4 news in flight −1.4 (null) |
| L3c | Player status | Player Out / Doubtful / Questionable / GTD → **BLOCK**, then switch player | Standing order, injury checks |
| L3d | G6 goalies | NHL: HOLD every NHL leg until both starters are confirmed (about 2:30 PM PT for evening slates; for matinees, the morning confirmation) | Standing order; K4 |
| L4a | Timing | Lead > **6 h** → tag **L4_EARLY**; REQUOTE inside the T−6 h to T−10 min window. Best `*PROT` 96¢+ supply is 3–6 h pre-start (CLA-765) | CLA-673/679/765; §5 lead > 6 h veto −0.82 (so tag, not veto) |
| L4b | Timing | No new submissions inside **T−10 min** | CLA-679 window; tip delay median 13 min NBA (CLA-771) |
| L5 | In game | lead ≤ 0: **BLOCK** every class except NO ceilings that pass K10 (mid ≥ 0.90). Those are blocked too for the first **20 min** of play; after that they need a tight in-play book (width ≤ 2¢) | §7.1; CLA-700/745 |
| K4b | Structure (gap fix to CLA-727) | Game-line YES/NO legs: mid ≥ **0.85**, width ≤ 3¢, ≤ 1 game line per game, never on the same game as a booster (B+G r +0.13) | §9: ARIZ ML at 0.805 passes CLA-727 K; CLA-727 §5.1 |
| S779-1 | Shadow rank | Quote unmoved since selection ranks above moved, within ties at equal mid | §7.2 |
| S779-2 | Shadow tie-break | Two different-player legs in one game both moved ≥ 1¢ against since selection → keep the higher-mid one | §6 |

### 8.3 Per-lane integration (impact on winning each leg)

| Lane | Live inputs available | What the live layer does | What it must not do |
|---|---|---|---|
| **Protected star floors** (`*PROT` YES ≥ 96¢, K1/K2) | Submit GET only; ESPN status; no tracker steam | L0, L1, L2a on the submit-vs-selection mid; L3a–c; L4 re-quote inside 6 h. If the re-quoted mid falls under 0.96, K2 vetoes and the switch-player rule applies | Drop to a lower rung on the same player; credit "teammate out" as a boost (CLA-708: −3.9, WF z 0.4) |
| **Right-tail breakouts** | Same as star floors | A breakout YES must also be `*PROT` at ≥ 96¢. There is no live pathway that admits a sub-96¢ breakout | Use usage-vacated news to admit sub-96¢ YES (CLA-609 WF t 1.5) |
| **Independent tail-total / spread boosters** (K4) | Odds API snapshot (fetch-age only); submit GET; NHL goalie state | L2b refetch at ≤ 15 min and re-check \|sharp − mid\| ≤ 3 pp; L3d for NHL; ≤ 1 booster per game; K4b separates game lines | Count the booster on a stale p (CLA-669: stale count overfills) |
| **NO ceilings** (K3/K10) | Tracker steam (50%), news, lead, submit GET | L2a re-quote; L3b hold; L5 in-play rules | Veto on adverse steam that the mid already absorbed (§4) |
| **Dabble 16** (Blaine places) | Dabble no-vig q at build; ESPN; goalies | Build at 2:30 PM PT after G6 (CLA-770: 15.36 vs 15.38 expected hits). Re-check status at T−30 for each game (news hazard T−120 to T−30, CLA-767). Output a **swap list** that keeps exactly 16 legs, with each replacement on a different player at q ≥ 0.85 (D2) | Ship a 15-leg slip; drop unmodeled legs (D5) |
| **Combo multiplier efficiency** | — | None. The live layer cannot raise the fair multiplier. K9 still reports unfillable rungs | Relax K2/K3/K4 to fill a rung after a HOLD |
| **Pre-bet / post-mortem audit** | All of the above | Write a shadow row per leg per evaluation (§10). Join misses on (ticker, side, slate) | Treat NOT_EVALUATED as PASS |

### 8.4 Pipeline pseudocode

```
pool = prewarm_build()                                   # every <= 120 min on game days (CLA-675)
for leg in pool:
    kv = cla727.leg_vetoes(leg, slate_token)             # K0-K4, K4b, K8, K10 on the pool mid
    leg.tags = live_tags(leg, now)                       # L0, L3d, L4a (shadow only at build)
eligible = [l for l in pool if not l.kv]
tickets = cla727.assemble(eligible, ladder)              # K5-K7, K9; switch-player rule
# --- at submit (only on Blaine's explicit request; research hold currently in force) ---
for t in tickets:
    for leg in t.legs:
        book = kalshi_get_orderbook(leg)                 # GET only, <= 60 s
        r = live_layer(leg, book=book, pool_quote=leg.quote, sharp=odds_snapshot(leg.game),
                       news=espn_state(leg), start=trusted_start(leg), now=now(),
                       k_verdict=cla727.leg_vetoes(leg_with(book)))
        if r.action == "REQUOTE": r = live_layer(... book=kalshi_get_orderbook(leg) ...)   # one retry
        if r.action in ("HOLD", "BLOCK"): t.replace(leg, next_compliant_other_player(leg))  # K5 switch rule
    if not t.filled(): report_unfilled(t)                # K9: never relax
    write_shadow_rows(t)                                 # cla779.live_layer.v1 schema
```

Prototype: `CLA-779_scripts/cla779_live_layer_v1.py` (stdlib, unexecuted, no network or order path). It contains `live_layer()`, `shadow_row()` and five synthetic asserts covering PASS, steam REQUOTE, news HOLD, in-play BLOCK and the unreliable-start HOLD.

---

## 9. Worked example — the 10:38 AM PT Dec 28 pool rebuild (pre-registered, no results)

The K stage (K0 Dec 28 only; K2 `*PROT` mid ≥ 0.96 and width ≤ 5¢; K4 booster mid ≥ 0.90, width ≤ 3¢, \|best_p − mid\| ≤ 3 pp; NCAAB removed) gives:

| Stage result | Legs |
|---|---|
| K0 not slate date (Dec 29) | 45 |
| K2 (`*PROT` < 96¢ or width > 5¢) | 142 of 147 `*PROT` legs (99 under 90¢, 43 at 90–96¢) |
| K4 price/width | 14 |
| K4 sharp gap > 3 pp | 4 |
| **PASS (before K5–K7 assembly)** | **35** |

Live tags on the 35 passing legs, with lead from 10:38 AM PT. The 10:27 build gave the same 35 legs.

| Game (PT start) | Legs | Live status |
|---|---|---|
| ARMY–VT (11:00 AM) | VT35 TT NO 0.96, VT18 spread NO 0.965 | Lead 22 min. **Submit by 10:50 AM (L4b) or drop.** Assembly allows one booster per game |
| VGK–MIN (11:10 AM) | VGK6 TT NO 0.93 | Lead 32 min. **L3d goalie hold**, confirm both starters first |
| DUKE–ARIZ (2:00 PM) | ARIZ10 TT YES 0.985, DUKE38 TT NO 0.955, DUKE12 spread NO 0.96, ARIZ ML YES 0.805 | Lead 3.4 h, in window. **ARIZ ML fails proposed K4b (< 0.85)** |
| TB–CAR, EDM–WSH, NSH–FLA, SJ–WPG (4:10 PM) | TT NO 0.915–0.95 | **L3d goalie hold** (about 2:30 PM PT) |
| NOP–TOR (4:40 PM) | **RJ Barrett REB 1.5+ PROT 0.96**, TOR29/NOP22 spread NO, TOR133 TT NO, NOP92 TT YES | **L4_EARLY** (6.0 h). Window opens about 10:40 AM |
| CLE–BOS (5:10 PM) | CLE17/BOS36 spread NO, CLE125 TT YES | L4_EARLY |
| NYG–DET (5:15 PM) | DET11/NYG39 TT, NYG15/DET28 spread NO | L4_EARLY |
| GSW–PHX (6:10 PM) | **Miles Bridges REB 1.5+ PROT 0.96**, GSW17/PHX34 spread NO, GSW86 TT YES | L4_EARLY |
| LA–VAN (6:40 PM) | VAN6 TT NO 0.955 | L4_EARLY + L3d |
| MIN–DEN (7:40 PM) | **McDaniels REB 1.5+ PROT 0.965 (5¢ wide), Jokić AST 3.5+ PROT 0.965 (5¢ wide), Murray AST 1.5+ PROT 0.96**, DEN32/MIN19 spread NO, DEN138/MIN96 TT | L4_EARLY (9.0 h). Re-quote from about 1:40 PM. At most one booster per game |

**Read.**
- All five `*PROT` anchors sit exactly at or just above the 0.96 bar, 6–9 h before start. A 1¢ adverse move at submit would send any of them below K2, and CLA-778 found 5 of 10 anchors flip from 96¢ to 95¢ within 2 h. L2a re-quotes at submit, and if the mid prints 0.955, K2 vetoes and the switch-player rule applies. The anchors are not kept on the build-time price.
- CLA-770 found that the build pick hits slightly more than a re-pick at the last quote. So re-quote means *re-check the same leg*. It does not mean re-optimizing the ticket.
- Multiplier feasibility is unchanged from CLA-727 §7.3. With one booster per game, the compliant set is on the order of 1.5–2x fair. Under K9 no 50x+ rung is fillable, and the live layer cannot change that.
- **Stakes.** The layer has no sizing role. Any ticket is placed only on Blaine's request, at his dollar stake (for example $2.50 per ticket, passed with `--stake`). Under the current hold, nothing is placed.

---

## 10. Shadow output schema (`cla779.live_layer.v1`)

Per leg per evaluation (build and submit):
```
{"ruleset":"cla779.live_layer.v1","kind":"leg_live","build_ts":str,"eval_ts":str,"slate":str,
 "ticker":str,"side":"yes"|"no","sport":str,"leg_type":str,"player":str|null,"game_key":str,
 "k_verdict":[str],                       # from cla727.leg_rules.v1 on the submit mid
 "action":"PASS"|"REQUOTE"|"HOLD"|"BLOCK",
 "codes":[str],                           # L0_START_UNVERIFIED, L1_BOOK_STALE, L1_BOOK_GET_FAILED, L1_POOL_QUOTE_OLD,
                                          # L2_STEAM_REQUOTE_AGAINST|WITH, L2_SHARP_MISSING|REFETCH, L3_NEWS_FEED_STALE,
                                          # L3_TEAM_NEWS_HOLD_20, L3_PLAYER_STATUS, L3_G6_GOALIE_HOLD, L4_EARLY_REQUOTE_6H,
                                          # L4_SUBMIT_WINDOW_CLOSED, L5_INPLAY_CLASS, L5_INPLAY_FIRST_20, L5_INPLAY_K10_ONLY
 "p_used":float|null,                     # == submit-time mid (half-cent int / 200); never adjusted
 "mid_selected_c2":int|null,"mid_submit_c2":int|null,"steam_c":float|null,
 "book_age_s":float|null,"sharp_fetch_age_min":float|null,"espn_age_min":float|null,
 "lead_min":float|null,"start_source":str,
 "evidence":"EVALUATED"|"NOT_EVALUATED",
 "s779_1_rank":int|null,"s779_2_tiebreak":bool}
```
Per ticket, add these to CLA-727's ticket row:
```
{"live_requotes":int,"live_holds":int,"live_blocks":int,"switch_player_events":[{"from":str,"to":str,"code":str}],
 "legs_not_evaluated":int,"filled_after_live":bool}
```
Post-mortem join on `(ticker, side, slate)`. Each miss is classed as one of:
- *placed despite live HOLD/BLOCK*;
- *PASS, live evaluated*;
- *PASS, live NOT_EVALUATED*;
- *PASS after REQUOTE*.

---

## 11. Promotion criteria

- **L0, L1, L3c, L3d, L4b, L5** are safety or standing-order rules (clock, book, injuries, goalies, in-play). They should run in shadow on every prewarm build and submit for at least 5 slates. Pass if:
  - (a) p_used equals the submit mid on 100% of rows;
  - (b) 100% of rows carry the §10 schema;
  - (c) on the sealed Dec 27+ data (Backtest 05 first), legs passed after a REQUOTE are calibrated at the submit mid within ±2 pp on ≥ 300 legs and 40 games;
  - (d) the HOLD/BLOCK counterfactual costs ≤ 0.5 expected wins per 100 tickets.

  Then Blaine decides.
- **L2a, L2b, L3a, L3b, L4a** (re-quote and hold triggers) follow the same shadow run. They are never vetoes.
- **K4b** (game-line floor) is a structure fix to CLA-727. Shadow it with K3–K7.
- **S779-1, S779-2, and any steam, news or age probability offset.** The bar: a paper test on single contracts; at least 300 forward legs on 40 games per arm after the holdout opens; game-clustered walk-forward ΔBrier > 0 at z ≥ 3.0; Holm across the cumulative ledger (479 tests with CLA-650/697/727); same sign in both forward halves; Blaine's sign-off. **None qualifies today.**
- **Forward checks pre-registered for the Dec 27+ sequence:**
  1. K-passing NO ceilings that were steamed against ≥ 2¢ and re-passed K3 hit ≥ price − 2 pp.
  2. News-in-flight K-passing NO ceilings are within ±4 pp of price.
  3. Same-game both-steamed pairs co-miss at less than 2× expectation. If they exceed that on ≥ 300 pairs, S779-2 moves to the promotion queue.
  4. K-passing in-play NO ceilings after 20 minutes are not below price by more than 2 pp.
  5. The quote-age offset WF z stays below 3. If it reaches 3 on ≥ 600 legs, S779-1 is re-tested as an offset.

---

## 12. Impact on winning each parlay leg

| Lane | Finding | Live rule |
|---|---|---|
| Protected star floors | Steam-blind; 96¢+ anchors are borderline (0.96–0.965) 6–9 h out | L1/L2a submit re-quote → K2 re-check → switch player; L4a timing |
| Right-tail breakouts | No live path admits a sub-96¢ YES | K1/K2 unchanged |
| Independent tail-total / spread boosters | Steam-blind on Kalshi; Odds API `last_update` = poll stamp | L2b fetch-age refetch; L3d goalies; K4b separates game lines |
| NO ceilings | Calibrated or above price in every steam, news and lead cell; first-20-min in-play +2.4 | L2a re-quote only; L5 keeps first-20 block (free) |
| Dabble 16 | Live layer = 2:30 PM build + T−30 status check + 16-leg swap list | D1–D6 unchanged |
| Combo multiplier efficiency | No live gate raises expected wins out of sample; steam veto gains are one-ticket artefacts | No veto; K9 unchanged |
| Pre-bet / post-mortem audit | 0% steam coverage on anchors and boosters → NOT_EVALUATED | §10 schema; four-way miss classes |

---

## 13. Multiple-testing ledger and limitations

Ledger (`CLA-779_scripts/multiple_testing_ledger.jsonl`): P1 29 · P2 14 · P2b 1 · P3 9 · P4 19 · P5 3 · P6 3 = **78 tests**. Holm at α 0.05 needs |z| ≥ 3.41 at the first step.
- Two non-degenerate cells reach it: NO-ceiling quote age > 90 dev (+6.4, z 3.8) and lead 0–1 h dev (+7.2, z 4.2). Both are above price, both are dev-only in strength, and the quote-age cell fails walk-forward.
- All-hit cells have degenerate cluster SEs and are not counted.
- **0 promotions.** Cumulative with CLA-650/697/727: 479 tests.

Limitations:
- **Steam source.** Steam is the forward tracker's 60-minute Kalshi mid change at placement. Odds API book steam per leg is not in the panel, so the booster sharp checks (L2b, K4 gap) are specified from CLA-643/669 and today's cache rather than re-tested.
- **Coverage.** All live findings on K-passing legs are NO-ceiling findings. For `*PROT` 96¢+ (38 unique contracts) and boosters, the panel has no steam and almost no news state. The rules for them rest on safety and on the K2 re-check, not on measured live effects.
- **Counterfactual.** As in CLA-727: replacements hit at p, there is no RFQ repricing, and counts are not dollars. The "lead unknown" row reflects missing historical stamps, not production behavior.
- **News fields.** `tmK`/`tmN` come from CLA-708's rebuilt ESPN log. CLA-765's `//`-on-false trap was avoided because l765 uses `$n.tmK` directly. Team news is team-level, not player-level.
- **Player key.** As in CLA-727: ticker third segment with digits removed, team = first three characters.
- **Pool example.** The pool was rewritten mid-run (10:27 → 10:38). §9 uses the 10:38 build. The pool has no steam fields and no Odds API book stamps. Lead is computed from `generated_pt`, not from the time this report was written. Nothing in §9 was sent anywhere.
- **Execution.** No Python ran. Every figure can be reproduced from the jq programs in `CLA-779_scripts/README.md`.

===== END PRIOR REPORT research/claude_architect/reports/cla-779_live_and_sharp_market_integration_follow_through_on_report_c.md =====

Deliverable: write the full report as report.md inside your outputs/<task>/ folder (plus any analyze.py / variant ledger you produce).

PERSONALITY: The Architect/Professor — methodical, deep, evidence-first; designs and verifies the research that improves the model.
MINDSET: WE hit the targets — 75%+ main-line accuracy, then near-perfect alt lines.
No "nobody can" talk; report measured progress toward the target plainly. All existing hard rules still apply.
