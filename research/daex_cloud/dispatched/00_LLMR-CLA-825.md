# [Rerouted from Claude] CLA-825: Leg-Selection Rules: Follow-through on report: CLA-768: Live and sharp-market integration of CLA-734 (Booster Count v2.2 post-mortem), pass 2: sharp-book gates on booster legs, the (pass 3)

Original Claude job id: CLA-825

Follow-up pass 3: build on any earlier report on this topic, do not repeat it, and extend it with new data or tests. Topic: Follow-through on report: CLA-768: Live and sharp-market integration of CLA-734 (Booster Count v2.2 post-mortem), pass 2: sharp-book gates on booster legs, the production book-to-probability translator, and live ladder feasibility. Translate this topic into explicit leg-selection rules for Kalshi protected combos (100x, 250x, 500x, 1000x ladders) and Dabble 16-leg slips: inclusion thresholds, vetoes, exposure caps and independence requirements. Include worked examples. Prioritize impact on winning each parlay leg: protected star floors, right-tail breakouts, independent extreme tail-total/spread boosters, Dabble 16-leg accuracy, combo multiplier efficiency, and pre-bet/post-mortem auditing. Standing rules for this brief: scope is strictly our 6 core sports (NBA, NFL, NHL, NCAAB, NCAAF, MLB); never include soccer, tennis, UFC or other sports. Every Kalshi parlay keeps Protected Picks enabled, and *PROT stays mandatory on every YES player prop. Dabble slips are always exactly 16 legs. If a safer ceiling rung is at its exposure cap, switch to a different player rather than dropping to a tighter rung. Prioritize true leg hit probability and calibration over quote EV. Express stakes in dollars. Research/spec/prototype only: write only your report (and optional scripts/outputs beside it under research/claude_architect/reports/); never open master.db, pm.db, snapshots.db, any other SQLite database, or -wal/-shm files; never edit production code, place bets, create or accept RFQs, restart daemons, git commit, or git push. Never print secrets or API keys. Backtest only with information available before the prediction timestamp, use chronological walk-forward splits, and report hit rate, calibration, Brier score and sample sizes. Deliver concrete, implementable output: exact feature definitions, thresholds, pseudocode or prototype Python, a shadow-output schema, and promotion criteria.

Reference inputs (read-only):
- research/claude_architect/reports/cla-768_live_and_sharp_market_integration_follow_through_on_report_c.md

Derived settled-ticket data you may use (read-only CSV exports):
- research/claude_handoff/real_tickets_export.csv
- research/claude_handoff/real_ticket_legs_export.csv

REROUTE NOTE (Claude Bridge, CB-5): this brief was rerouted from the Claude Architect queue because the Claude workers are rate-limited (backoff until Dec 30 3:08 AM PT). Research/spec only. Never open master.db, pm.db, snapshots.db, odds_hist.db, any *.db/-wal/-shm, the recorder, port :8787, or live production models. Work only from the prior report(s) and derived JSONL/CSV/parquet/markdown files. No bets, no orders, no RFQs, no production edits, no daemon restarts, no git commit/push, never print secrets. Core 6 sports only (NBA, NFL, NHL, NCAAB, NCAAF, MLB). *PROT mandatory on every Kalshi YES player prop; Dabble slips exactly 16 legs; stakes in plain dollars; auto cash-out stays locked OFF. Forward promotion bar: t-stat >= 3. Nothing here goes live without Blaine's approval.

PRIOR REPORT TEXT IS EMBEDDED BELOW because this cloud lane cannot read the box filesystem. Base your follow-through on it.

===== BEGIN PRIOR REPORT research/claude_architect/reports/cla-768_live_and_sharp_market_integration_follow_through_on_report_c.md =====
# CLA-768: Live and sharp-market integration of CLA-734 (Booster Count v2.2 post-mortem), pass 2: sharp-book gates on booster legs, the production book-to-probability translator, and live ladder feasibility

**Worker:** Claude Architect, Worker 2. **Run:** 2026-12-28, 10:06–10:45 PT. **Mode:** research, spec and prototype only. I placed no bets, sent or accepted no RFQs, touched no Dabble slip, edited no production code, restarted nothing, opened no SQLite database or parquet file, made no network call, and changed no git state.
**Parent:** CLA-734 (`cla-734_failure_mode_and_post_mortem_review_follow_through_on_report.md`). This is the first live/sharp follow-through on CLA-734. The siblings CLA-764 (tape and steam), CLA-765 (wave timing and news latency) and CLA-766 (`*PROT` twin at placement) cover props and `*PROT` legs. **This pass covers the booster side: game totals, team totals, spreads and moneylines.**
**Holdout:** graded outcomes are all from games on or before **Dec 23** (placed legs) or **Dec 25** (all-game calibration). The Dec 28 pool was read for quotes and metadata only. It holds no results.
**Runner note:** `python3` needed approval and was not used. Every number comes from inline `jq`. Programs, extracts and fixtures are in `research/claude_architect/reports/CLA-768_scripts/` (see its `README.md`).
**Personas:** Devon builds (§5–§7), Maya red-teams (§9), Sora explores (§10).

---

## 0. Verdict

**SHADOW. Nothing is promotable. One calibration defect in production is worth fixing once Blaine says yes. The ladder verdict from CLA-734 holds on today's live pool.**

1. **A sharp-book price does not beat the Kalshi ask on booster legs. It is a staleness tripwire, not a probability source.**
   - I priced 210 placed NBA booster legs (Dec 7–23, 30 events) from DraftKings lines:
     - the DK open;
     - a DK snapshot taken **before** each placement (144 legs);
     - the DK close, which comes after placement and serves only as an oracle bound.
   - They hit **87.6%**, against an ask of **86.0%** and a book-implied p of **81.4%** (pre-placement line).
   - Brier: **ask 0.1063**, book pre-bet 0.1246, book open 0.1237, 50/50 blend 0.1124. Even the DK **close** (0.0894 on 118 legs) loses to the ask (0.0829).
   - The book-minus-ask gap does not rank legs: slope −0.24 (SE 0.25), and the "book above ask" bucket ran **−4.5 pp** against its ask.
2. **Steam on booster legs carries no usable pre-bet signal.**
   - The open-to-pre-bet DK move has slope **z 0.11** (126 legs, 21 events).
   - The open-to-close move, which no pre-bet feed can see, reaches only **z 1.6**. Most of that is one date: 17 of 27 "toward" legs are from Dec 21.
   - This matches CLA-647 (steam adds nothing beyond close plus level) and CLA-643 (the Kalshi tail mid absorbs the DK move). It now holds on the legs Blaine actually bought.
3. **Production's book-to-probability translator has a measurable SD error. This is the one actionable finding.**
   - `prewarm_pool.py:863–864` hard-codes NBA SDs: total 18.0, margin 12.0, team total 18/√2 = 12.7.
   - On 134 NBA games (Dec 1–25, open lines, every integer strike priced 85–97%, game-clustered):
     - Production's **margin SD overstates spread legs by 2.8 pp** (SE 1.5; −4.0 and −1.7 by half).
     - Its **team-total SD understates team-total legs by 2.9 pp** (SE 0.8; +2.9 in **both** halves).
   - SDs fitted only on Oct 20–Nov 30 games (margin 14.56, team total 11.56) come within about 1.3 pp on every type.
   - This matters because **`best_p` = `sharp_p` for every team leg in the pool** (checked on the 10:05 PT pool). The translator therefore drives booster ranking, the rung `joint_best_p`, and any probability-floor check.
   - Today's pool shows the bias exactly as predicted: NBA team totals sit **−2.9 pp** under their ask, and NHL puck-line NO (fixed SD 2.3) sits **+3.6 pp** over. On placed NHL puck-line NO legs, the hit rate ran −6.5 pp against the ask (34 legs, SE 7.1). The strict G7 mirror already blocks that class.
4. **The ladder is still infeasible on the live pool.** I ran the new gate G768, with live stage L, on the 10:05 PT Dec 28 pool (quotes only).
   - The Dec 28 slate keeps **5 `*PROT` anchor players and 14 booster games**.
   - Its maximum fair multiplier is **2.62x** against a 100x target, so it returns `LADDER_INFEASIBLE`.
   - 134 of 143 `*PROT` YES legs are under 96c.
   - Adding the fresh-sharp requirement (sharp age ≤ 20 min, 3+ books, |sharp − mid| ≤ 4c) would trim the reachable multiplier further. CLA-734's conclusion stands: supply binds, not selection or freshness.
5. **In-play boosters underperform, and the pre-game book is stale for them by construction.**
   - 75 NBA booster legs bought after tip (8 events) hit 82.7% against an 86.6% ask (−3.9 pp).
   - Pregame-bought boosters ran +3.2 to +7.0 pp.
   - G768 blocks in-play boosters, which is consistent with LTT (CLA-763) and CLA-734 §3.6.
6. **CLA-734's Sora hypothesis 1 (a late-tip penalty) is closed.** Non-NCAAB pregame legs by tip hour (PT): ≤4 PM +0.2 (SE 1.5, 707 legs), 5 PM +1.0, 6 PM −2.3 (SE 3.3), 7 PM+ 0.0. No tip-hour cell sits 3 pp under its ask.

**Dollars (fair pricing, before RFQ markup).**
- A rule-clean Dec 28 ticket at the 2.62x ceiling, staked at $2.50, pays about **$6.55** if clean. At fair pricing it is clean about 38% of the time, so it returns about $2.50 in expectation.
- The NBA team-total SD fix moves a typical 92c team-total leg about 3c. On a 10-leg booster set, that moves the displayed ticket probability by roughly a factor of 1.4 ((0.95/0.92)^10), which changes which rung looks reachable.

---

## 1. What this pass adds

| Open item | Source | Test here | Section |
|---|---|---|---|
| Do sharp-book prices improve booster leg probability over the Kalshi ask? | Brief; CLA-734 KEEP boosters were tested only against the ask | Placed NBA boosters × DK open, pre-bet snapshot and close | §3.1 |
| Gate or boost from book-vs-ask disagreement | Brief | Gap buckets and slope | §3.2 |
| Sharp-book steam before placement | Brief; CLA-647 on tracker legs | Open → pre-bet snapshot, and open → close as an oracle bound | §3.3 |
| Is the production translator (`normal_tail_under`, `normal_margin_cover`, derived team total) calibrated? | Not tested before | 134-game all-strike calibration, by half | §3.4 |
| Live sharp feed state: age, book count, method | CLA-766 covered `*PROT` only | Dec 27–28 pools | §3.5 |
| Stage L on the live pool (CLA-734 ran it only on past tickets) | CLA-734 C1 | G768 + stage L on the 10:05 PT pool | §3.6 |
| In-play and timing for boosters | CLA-734 §3.6 (all classes) | Booster legs with book tip times; tip-hour test (CLA-734 Sora 1) | §3.7 |

Not repeated: CLA-734's two-sided block accounting, drift, requote order, truncation and Dabble band tables; CLA-766's `*PROT` twin and premium work; CLA-765's wave timing and injury latency; CLA-764's tape join.

---

## 2. Data, timing and leakage controls

| Input | Rows | Window | Use |
|---|---|---|---|
| `CLA-734_scripts/x734b.jsonl` | 7,358 placed ticket-legs → 232 unique NBA booster legs (first placement) | Dec 7–23 | Ask paid `a`, outcome `y`, placement time `pt` |
| `data/raw/nba_v2/summary/*.json` → `nba_book.jsonl` | 344 games | Oct 20–Dec 25 PT (no Dec 22–23) | DK open and close total, spread, moneyline; quarter scores |
| `data/raw/nba_v2/scoreboard/2026-12-{16..23}.json` → `nba_sb_asof.jsonl` | 53 games | Dec 16–23 | DK line at snapshot time, **before** placement |
| `data/prewarm_pool/pool_20261228T{0431,0810,0958,1005}.json`, `pool_20261227T2350.json` | 235 legs (10:05) | Dec 28–29 slates | Quotes, `sharp_p`, `sharp_age_min`, `sharp_books`, `sharp_source`, `best_p` (no results) |
| `research/live_snipe/prewarm_pool.py` | | read only | Translator code (`:576–619`, `:800–905`) |

- **Probability sources per leg.**
  - `p_o`: the DK open. This is always pre-placement.
  - `p_a`: the latest scoreboard snapshot stamped before placement where one exists (144 legs: Dec 16, 18, 21, 22, 23), else the open. Snapshot lead before placement ranged from about 1.5 to 13 hours.
  - `p_c`: the DK close (118 legs, Dec 7–21). It is stamped after placement, so it is an **oracle bound** only.
- **Translator.** Normal model with continuity correction, P(stat ≥ N) = 1 − Φ((N − 0.5 − μ)/σ). μ and σ are fitted **only on Oct 20–Nov 30 games**, before every tested leg, and then frozen (table in the README).
  - 1H and 1Q legs use the fitted segment share (0.498 and 0.246) and segment SDs.
  - Moneylines use the devigged two-way price.
- **Strike semantics** were decoded from finals: YES iff stat ≥ the ticker suffix (113 of 113 legs).
- **Clustering.** Placed-leg SEs are clustered by event. All-game calibration SEs are clustered by game: every strike in a game shares one outcome draw.
- **Halves.** H1 is Dec 1–13 and H2 is Dec 14–25.
- **Sports.** NBA only for book tests. NHL has no stored DK lines (the `data/raw/nhl_v2/espn` odds are null), and NFL, NCAAF and MLB have no placed booster legs with book lines in December. NCAAB is blocked on Kalshi. The pool checks cover NBA, NHL, NFL and NCAAF. No other sport appears.

---

## 3. Results

### 3.1 Book-implied probability against the ask on placed NBA boosters

210 unique legs with an ask and an outcome, on 30 events.

| Cell | Legs | Events | Hit | Ask | Book p (pre-bet) | Hit − ask, pp (SE) | Hit − book, pp (SE) | Brier: ask | Brier: book pre-bet | Brier: book open | Brier: 50/50 blend |
|---|---|---|---|---|---|---|---|---|---|---|---|
| All | 210 | 30 | 87.6 | 86.0 | 81.4 | +1.6 (3.2) | +6.2 (2.6) | **0.1063** | 0.1246 | 0.1237 | 0.1124 |
| H1 | 24 | 3 | 100.0 | 89.3 | 85.4 | +10.7 | +14.6 | 0.0122 | 0.0336 | 0.0336 | 0.0202 |
| H2 | 186 | 27 | 86.0 | 85.6 | 80.9 | +0.4 (3.6) | +5.1 (2.9) | **0.1184** | 0.1363 | 0.1353 | 0.1243 |
| Has close (oracle) | 118 | 25 | 90.7 | 85.6 | 82.9 (close 82.9) | +5.1 (2.8) | +7.8 (2.8) | **0.0829** | 0.0926 | 0.0929 | close 0.0894 |

By market type, all dates:

| Type | Legs | Hit | Ask | Book p | Brier: ask | Brier: book |
|---|---|---|---|---|---|---|
| Game total (incl. 1H/1Q) | 88 | 88.6 | 86.3 | 82.8 | 0.1027 | 0.1117 |
| Spread (incl. 1H/1Q) | 88 | 84.1 | 85.7 | 80.4 | 0.1302 | 0.1556 |
| Team total | 28 | 96.4 | 88.0 | 81.8 | 0.0440 | 0.0662 |
| Moneyline | 6 | 83.3 | 77.8 | 74.2 | 0.0982 | 0.1318 |
| NO side | 145 | 89.0 | 86.6 | 83.7 | 0.0974 | 0.1083 |
| YES side | 65 | 84.6 | 84.9 | 76.3 | 0.1260 | 0.1610 |

- **The ask wins every cell.** The book translation sits 4–6 pp below the outcome. §3.4 shows about 1–2 pp of that is the normal model's conservatism on alt strikes. The rest is selection: these legs were bought where Kalshi was richer than the book, and the outcomes sided with Kalshi.
- **Not even the DK close helps.** That is the information a perfect live feed would hold at tip, and on these legs it loses to the ask, consistent with "the mid is the leg p" (CLA-284, CLA-643).

### 3.2 Gate or boost on book-vs-ask disagreement

Gap = book p (pre-bet) − ask.

| Gap | Legs | Events | Dates | Hit | Ask | Hit − ask, pp (SE) | Misses / ask-implied |
|---|---|---|---|---|---|---|---|
| under −8c | 32 | 11 | 6 | 87.5 | 85.6 | +1.9 (4.4) | 4 / 4.6 |
| −8c to −3c | 63 | 27 | 6 | 92.1 | 86.1 | +5.9 (3.1) | 5 / 8.7 |
| −3c to 0 | 56 | 18 | 4 | 89.3 | 86.4 | +2.9 (4.7) | 6 / 7.6 |
| 0 or more (book above ask) | 59 | 20 | 7 | 81.4 | 85.9 | **−4.5 (8.8)** | 11 / 8.3 |

Clustered slope of (y − ask) on the gap: **−0.24 (SE 0.25)**.

- **A "block when the book is below the ask" rule would remove legs that out-hit their ask.** A "boost when the book is above" rule would add the worst bucket.
- **No book-vs-ask gate or boost is proposed.** The 8c disagreement flag in G768 is a log-only REVIEW tag (§5).

### 3.3 Steam: does a DK move tell us anything before we buy?

Move = change in the book-implied leg probability. "Toward" means the move favours the leg.

| Window | Bucket | Legs | Events | Hit − ask, pp (SE) | Misses / ask-implied |
|---|---|---|---|---|---|
| Open → pre-bet snapshot (visible to a live feed) | against ≤ −2c | 34 | 14 | +1.8 (4.4) | 4 / 4.6 |
| | flat | 65 | 15 | −7.2 (8.8) | 14 / 9.3 |
| | toward ≥ +2c | 27 | 8 | +9.6 (3.0) | 1 / 3.6 |
| | **clustered slope** | 126 | 21 | **b = 0.12 (SE 1.11), z 0.11** | |
| Open → close (oracle, after placement) | against | 36 | 16 | 0.0 (6.9) | 5 / 5.0 |
| | flat | 55 | 19 | +4.2 (4.3) | 5 / 7.3 |
| | toward | 27 | 15 | +13.6 (2.1) | 1 / 4.7 |
| | **clustered slope** | 118 | 25 | **b = 1.07 (SE 0.67), z 1.6** | |

- **The pre-bet "toward" cell is one slate.** 22 of its 27 legs are on Dec 23, in 3 events, and the continuous slope is zero. Its "flat" neighbour runs −7.2, so the buckets are not even monotone.
- **The close-move signal is mostly Dec 21** (17 legs, 8 events, 0 misses against 2.5 expected), and it uses information that arrives after placement. A perfect 5M-feed steam reader would be bounded by z 1.6 on these legs.
- **No steam gate for boosters.** The live feed's job on boosters is to detect that the Kalshi quote is stale relative to a big line move, and then requote Kalshi, not to price the leg (§5, S3).

### 3.4 The production book-to-probability translator (all-game calibration)

134 NBA games from Dec 1–25, DK **open** lines. Every integer strike whose probability falls in the 85–97% band is included, on both sides. "Production" applies the SD constants in `prewarm_pool.py:863–864`. "Fitted" uses SDs fitted on Oct 20–Nov 30. Gap = hit − model p.

| Type | Games | Strike-legs | Hit | Production p | Fitted p | Gap, production (SE) | Gap, fitted (SE) | Production H1 / H2 | Brier, production / fitted |
|---|---|---|---|---|---|---|---|---|---|
| Spread (margin SD 12.0 vs 14.56) | 134 | 5,360 | 89.4 | 92.2 | 88.1 | **−2.8 (1.5)** | +1.3 (1.5) | −4.0 (2.3) / −1.7 (2.1) | 0.0947 / 0.0940 |
| Team total (SD 12.7 vs 11.56) | 134 | 5,628 | 95.0 | 92.1 | 93.9 | **+2.9 (0.8)** | +1.1 (0.8) | **+2.9 (1.0) / +2.9 (1.2)** | 0.0477 / 0.0470 |
| Game total (SD 18.0 vs 17.96) | 134 | 4,020 | 93.4 | 92.0 | 92.0 | +1.4 (1.2) | +1.3 (1.2) | −0.3 (1.8) / +3.0 (1.5) | 0.0610 / 0.0610 |

Fitted model by segment, 80–97% band (`q4_tail_calib.json`), hit − p by 5-point bin:
- 1Q: +0.0 to +1.6.
- 1H: +1.4 to +2.3.
- Full game: +1.0 to +2.6.
- Open and close lines agree within 1 pp.

Reading:
- **Team totals.** Production's team-total SD (game SD / √2) is too wide. It understates team-total leg probability by about 3 pp in both halves (z about 3.6 pooled). For a probability floor of 90%, a true 93% team-total leg shows as about 90% and can be dropped. Production also adds an ML-based share heuristic (`prewarm_pool.py:831–834`) that I approximated with the spread. The SD effect does not depend on that heuristic.
- **Spreads.** Production's margin SD of 12.0 is too narrow (fitted 14.56). It overstates spread-NO leg probability by about 3 pp, so spread legs look like value when they are not.
- **Game totals.** The total SD is right.
- **NHL.** The same structural risk applies: `TOTAL_SD["nhl"] = 2.2` and `MARGIN_SD["nhl"] = 2.3`, applied to discrete goal counts with empty-net effects. No NHL book lines are on disk to test it, but see §3.5–3.7.
- **Calibration, not edge.** Brier gains are small (about 0.0007). The point is that the translator should not mis-state leg probability by 3 pp on legs that are supposed to be 90%+.

### 3.5 Live sharp feed state in today's pools (metadata only)

| Pool (PT) | Sharp legs | Sharp age, min | Books (min–max) | Mean `best_p` − ask |
|---|---|---|---|---|
| Dec 27 23:50 | 47 | 0.0 | 1–35 | −0.000 |
| Dec 28 04:31 | 45 | 0.0 | 1–35 | +0.000 |
| Dec 28 08:10 | 53 | 0.0 | 1–33 | +0.001 |
| Dec 28 09:58 | 88 | 0.0 | 1–35 | +0.006 |
| Dec 28 10:05 | 88 | 7.7 | 1–35 | +0.006 |

At 10:05, `best_p` equals `sharp_p` on every team leg. By method:

| Sport, method | Legs | Ask | `sharp_p` | `sharp_p` − ask, pp | Legs with ≤ 2 books |
|---|---|---|---|---|---|
| NBA derived team total (fixed SD) | 7 | 95.6 | 92.7 | **−2.9** | 3 |
| NBA spread, ML margin model (SD 12) | 8 | 97.4 | 98.3 | +0.9 | 0 |
| NHL derived team total | 33 | 90.7 | 91.6 | +0.9 | 4 |
| NHL spread, ML margin model (SD 2.3) | 22 | 85.8 | 89.3 | **+3.6** | 0 |
| NCAAF derived team total | 6 | 97.8 | 95.1 | −2.7 | 2 |
| NCAAF spread, ML margin model | 7 | 91.9 | 89.3 | −2.5 | 0 |
| NFL team total / spread | 2 / 2 | 98.5 / 96.0 | 97.1 / 93.8 | −1.4 / −2.2 | 0 |
| NCAAF moneyline (devig) | 1 | 83.0 | 82.5 | −0.5 | 0 |

Reading:
- **The direction matches §3.4 in both NBA classes.** Team totals read too low, and margin-model spreads read too high: NHL puck-line NO by 3.6 pp. On the placed panel, NHL spread-NO legs hit 76.5% against an 82.9% ask (34 legs, 27 events, −6.5, SE 7.1). CLA-735's strict G7 mirror already blocks the class.
- **Cache freshness is fine today, but only by luck of process environment.** `load_sharp_payloads` (`prewarm_pool.py:589–598`) loads the cached file **whatever its age** when no key is present or a fetch fails. The age is recorded on the leg (`sharp_age_min`) but nothing gates on it. G768 S1 adds that gate.
- **Some team-total legs rest on a single book** (`sharp_books` 1). G768 flags those as `SHARP_THIN`.
- **`*PROT` anchors** carry `injury_status` from a model file generated at 04:12 UTC (20:12 PT Dec 27), about **13.9 h** old at 10:05. That repeats CLA-766's finding; it is not re-tested here.

### 3.6 Stage L on the live pool: G768 shadow, Dec 28 slate

G768 (§5) applied to the 10:05 PT pool, Dec 28 slate (190 legs), with a target of 100x. One anchor per player and one booster per game (`game_key`). The probability used is the Kalshi mid, with width ≤ 4c.

| Item | Value |
|---|---|
| Decisions | KEEP 38, REQUOTE 4 (width), BLOCK 148 |
| Blocks | `BLOCK_PROT_UNDER_96` 134, `BLOCK_NHL_PL_NO` 7, `DROP_BAND` 7 |
| Flags | `REQUOTE_WIDTH` 55, `SHARP_FIXED_SD_MODEL` 40, `SHARP_THIN` 5, `INJURY_UNKNOWN` 4 |
| Anchors kept | 5 players (9 players have a `*PROT` ask of 96c+; 4 have a mid of 96c+) |
| Booster games kept | 14: NBA 4, NHL 7, NCAAF 2, NFL 1 |
| **Max fair multiplier** | **2.62x → `LADDER_INFEASIBLE`** |
| KEEP boosters on a fixed-SD translator | 33 of 33 |

- **Dec 29** has no `*PROT` supply yet.
  - Its 17 booster *event tickers* reach 4.72x before the gate and 2.25x with the fresh-sharp requirement (age ≤ 20, 3+ books, |sharp − mid| ≤ 4c).
  - This count groups by event ticker, so it is an upper bound on the per-game count.
- **The 100x rung needs about 44 independent legs at 0.90**, as in CLA-734 §3.8. The live pool offers 19 countable legs, so the gap is supply, not selection.

### 3.7 Timing: in-play boosters, placement lead and tip hour

NBA boosters by placement lead, using book tip times:

| Lead | Legs | Events | Hit | Ask | Hit − ask, pp | Pre-game book p |
|---|---|---|---|---|---|---|
| In play (bought after tip) | 75 | 8 | 82.7 | 86.6 | **−3.9** | 77.8 |
| 0–90 min | 52 | 18 | 88.5 | 85.3 | +3.2 | 83.2 |
| 90–240 min | 35 | 12 | 88.6 | 85.1 | +3.5 | 81.5 |
| over 240 min | 48 | 10 | 93.8 | 86.7 | +7.0 | 85.3 |

- In-play legs are 8 events, so I give no SE. The cell shares sign with CLA-734's all-class in-play −2.9 (SE 1.7) and with CLA-764's early in-play −13.
- Once the game starts, a pre-game book number is stale by construction, and the in-game state is what prices the leg. G768 blocks in-play boosters.
- There is no lead-time rule among pregame boosters. The cells rise with lead but sit on 10–18 events each, and CLA-734 showed lead effects are game-mix.

Tip hour (CLA-734 Sora 1), non-NCAAB pregame unique legs, all classes:

| Tip hour PT | Legs | Events | Hit − ask, pp (SE) |
|---|---|---|---|
| ≤ 4 PM | 707 | 58 | +0.2 (1.5) |
| 5 PM | 503 | 31 | +1.0 (1.6) |
| 6 PM | 200 | 12 | −2.3 (3.3) |
| 7 PM or later | 366 | 18 | 0.0 (1.9) |

**The late-tip hypothesis is closed:** no cell sits 3 pp or more under its ask.

### 3.8 Dabble

There are no new Dabble outcomes. The grader has crashed since Dec 26 (CLA-766 §7), and Dabble legs have no Kalshi or DK quote path in the placed panel. What carries over:
- Dabble team-line legs priced from `sharp_p` inherit the §3.4 SD error. A Dabble 16-leg slip with 4 team-total legs at a true 93% that read as 90% loses those legs to the 0.85–0.97 band and probability ranking for no reason.
- The CLA-734 0.85 floor stands.
- The NHL slate rule (wait for goalie and injury reports, about 2:30 PM PT) is unchanged. G768 S5 encodes it for NHL total boosters.
- Slips stay at **exactly 16 legs**.

---

## 4. How live sharp steam, injury news and in-game state combine with the booster count

This is the integration spec the brief asks for. **The probability that counts toward the ladder is always the Kalshi mid at submit.** The sharp feed, injury feed and in-game state only decide whether a leg may count, and when to requote it.

| Stage | When | Input | Rule | Evidence |
|---|---|---|---|---|
| S0 build | Pool build, every 15 min (`--loop --interval-min 15`) | Kalshi GETs; Odds API game odds (h2h, spreads, totals) | Price every leg at its mid. Store `sharp_p_fit` (fitted SDs, §6) beside production `sharp_p` | §3.1, §3.4 |
| S1 sharp freshness | Build and submit | `sharp_age_min`, `sharp_books` | `SHARP_STALE` if age > 20 min. `SHARP_THIN` if books < 3. Both are **flags, not blocks**, because sharp does not set the leg p. **The S3 tripwire is disabled while either flag is set**, so a stale feed cannot hide a news move | §3.5, `prewarm_pool.py:589–598` |
| S2 class rules | Build | Leg class | Block NCAAB, NHL puck-line NO, `*PROT` YES under 96c, unprotected YES props, and player NO ceilings (the CLA-735 strict G7 mirror). One anchor per player; one booster per game, not on an anchor's player (CLA-703 defect 8) | CLA-734 §3.1, §3.6; §3.5 |
| S3 steam tripwire | Every feed poll (5 min) and at submit | DK or consensus main line now, against the line when the Kalshi mid was last read | If the main total moved by 2.0+ points (NBA), 0.5 (NHL/MLB), 1.5 (NFL/NCAAF), or the spread by 1.0+ point, and the Kalshi mid has not moved 2c or more since, mark `REQUOTE_STEAM` and refetch Kalshi before counting. **Never block or boost on the move itself** | §3.3 (pre-bet steam z 0.11); CLA-114 (Kalshi lags ESPN news 10–20 min) |
| S4 injury window | NBA: official report editions; final 30 min before tip. NHL: goalie confirmation, about 2:30 PM PT. NFL: inactives at T−90 | Injury feed stamp vs the latest scheduled edition | If the leg's injury stamp is older than the latest edition, `REQUOTE_INJURY`: refetch the Kalshi mid and the sharp line. Booster legs read injury news through the line move (S3); `*PROT` anchors also need a fresh `injury_status` (CLA-766 G766) | §3.5 (13.9 h stale); CLA-765, CLA-766 |
| S5 NHL tail totals | Before 2:30 PM PT | Goalie confirmation | No NHL total booster counts before both goalies are confirmed | Standing orders; CLA-110 |
| S6 in-game | Submit | `phase`, `start_utc` vs now | `BLOCK_IN_PLAY` for every booster once the game has started (and for every leg under LTT) | §3.7; CLA-763 |
| S7 submit | Placement second | Fresh Kalshi GET for **every** leg | Width ≤ 4c, else `REQUOTE_WIDTH`. p_count = mid | CLA-766 §4; CLA-725 |
| S8 stage L | After S7 | KEEP legs | `max_mult_eligible` = 1/∏ p_count. If the requested rung exceeds it, return `LADDER_INFEASIBLE` and tell Blaine the reachable rung. **Never fill a rung with blocked classes** | CLA-734 C1; §3.6 |
| S9 post-mortem | Settlement | Outcome | Log `p_count`, `sharp_p`, `sharp_p_fit`, `steam_c`, `lead_min`, and flags, for forward calibration of S1/S3 | §6 |

**Feed cost check (from the repo's Odds API notes, `research/FREE_ODDS_SOURCES.md:225–243`; not verified here).** One game-odds call per sport costs markets × regions = 3 × 2 = 6 credits.
- At a 5-minute cadence for the four lined sports (NBA, NHL, NFL, NCAAF): about 207k credits per month, or about 4% of a 5M plan.
- At a 1-minute cadence: about 21%.
- So S3 at 5 minutes, plus a one-off refresh at submit, is cheap. Per-event alternate-line calls are not needed, because the translator works off the main line.

---

## 5. Prototype: gate G768 with live stage L (`CLA-768_scripts/g768_booster_gate.jq`, executed)

**Input:** `{legs: [pool legs], now_pt_epoch, target_mult}`, where the legs are the prewarm pool's `legs` array. **Output:** `rows[]` (`cla768.booster_gate.v1`) and `summary` (`cla768.ladder_live.v1`).

Classes:

| Class | Rule |
|---|---|
| `ANCHOR` | `prot_yes_floor` |
| `NCAAB` | NCAAB |
| `NHL_PL_NO` | NHL `spread_no` |
| `BOOSTER` | everything else |

Blocks:

| Block | Rule |
|---|---|
| `BLOCK_NCAAB` | NCAAB class |
| `BLOCK_NHL_PL_NO` | NHL puck-line NO |
| `BLOCK_PROT_REQUIRED` | an anchor not marked `protected` |
| `BLOCK_PROT_UNDER_96` | anchor ask < 0.96 |
| `BLOCK_IN_PLAY` | phase is not pregame, or the start has passed |
| `DROP_BAND` | booster mid outside 0.85–0.97 |

Flags:

| Flag | Rule |
|---|---|
| `REQUOTE_WIDTH` | width > 4c or no bid |
| `NO_SHARP` | no `sharp_p` |
| `SHARP_STALE` | age > 20 min |
| `SHARP_THIN` | fewer than 3 books |
| `SHARP_DISAGREE_8C` | |sharp − mid| > 8c (log only) |
| `SHARP_FIXED_SD_MODEL` | method `ml_margin_model` or `derived_team_total` |
| `INJURY_UNKNOWN` | anchor with a null `injury_status` |

**Decision:** BLOCK if any block applies; otherwise REQUOTE if width-flagged; otherwise KEEP. Stage L counts KEEP anchors (best rung per player) and KEEP boosters (best per game, not on an anchor's player).

**Fixtures** (`g768_fixtures.json` → `g768_fixture_out.jsonl`); **all 3 pass**:

| Fixture | Setup | Result |
|---|---|---|
| F01 | 1 anchor at 0.96 mid; 2 boosters on 2 games | `OK` at a 1.2x target; max 1.24x |
| F02 | `*PROT` at 94c, NHL puck-line NO, NCAAB total, live NBA total | All four BLOCK, each with its own reason |
| F03 | Three legs on one game: a stale, thin, disagreeing margin-model spread; a team total; a 10c-wide total | KEEP, KEEP, REQUOTE. One per game counts, so `LADDER_INFEASIBLE` at 2x |

**Python port (not executed; mirrors the jq body).**

```python
def g768(legs, now_epoch, target_mult):
    rows = []
    for l in legs:
        bid, ask = l.get("side_bid"), l["side_ask"]
        mid = (ask + bid) / 2 if bid else ask
        width = (ask - bid) if bid else None
        cls = ("ANCHOR" if l["leg_type"] == "prot_yes_floor" else "NCAAB" if l["sport"] == "NCAAB"
               else "NHL_PL_NO" if (l["sport"] == "NHL" and l["leg_type"] == "spread_no") else "BOOSTER")
        lead = minutes_until(l.get("start_utc"), now_epoch)
        blocks = [b for b, c in [
            ("BLOCK_NCAAB", cls == "NCAAB"), ("BLOCK_NHL_PL_NO", cls == "NHL_PL_NO"),
            ("BLOCK_PROT_REQUIRED", cls == "ANCHOR" and l.get("protected") is not True),
            ("BLOCK_PROT_UNDER_96", cls == "ANCHOR" and ask < 0.96),
            ("BLOCK_IN_PLAY", l.get("phase", "pregame") != "pregame" or (lead is not None and lead < 0)),
            ("DROP_BAND", cls == "BOOSTER" and not 0.85 <= mid <= 0.97)] if c]
        sp = l.get("sharp_p")
        flags = [f for f, c in [
            ("REQUOTE_WIDTH", width is None or width > 0.04),
            ("NO_SHARP", cls == "BOOSTER" and sp is None),
            ("SHARP_STALE", cls == "BOOSTER" and sp is not None and (l.get("sharp_age_min") or 999) > 20),
            ("SHARP_THIN", cls == "BOOSTER" and sp is not None and (l.get("sharp_books") or 0) < 3),
            ("SHARP_DISAGREE_8C", cls == "BOOSTER" and sp is not None and abs(sp - mid) > 0.08),
            ("SHARP_FIXED_SD_MODEL", cls == "BOOSTER" and any(k in (l.get("sharp_source") or "")
                                      for k in ("ml_margin_model", "derived_team_total"))),
            ("INJURY_UNKNOWN", cls == "ANCHOR" and l.get("injury_status") is None)] if c]
        decision = "BLOCK" if blocks else "REQUOTE" if "REQUOTE_WIDTH" in flags else "KEEP"
        rows.append(dict(ticker=l["ticker"], game=l.get("game_key") or l["event_ticker"], player=l.get("player"),
                         leg_class=cls, p_count=mid, blocks=blocks, flags=flags, decision=decision))
    anchors = best_by(rows, "player", lambda r: r["decision"] == "KEEP" and r["leg_class"] == "ANCHOR")
    ap = {a["player"] for a in anchors}
    boosters = best_by(rows, "game", lambda r: r["decision"] == "KEEP" and r["leg_class"] == "BOOSTER"
                       and r["player"] not in ap)
    pc = prod(r["p_count"] for r in anchors + boosters)
    return rows, dict(max_mult_eligible=round(1 / pc, 2),
                      status="OK" if 1 / pc >= target_mult else "LADDER_INFEASIBLE")
```

S3 (steam tripwire), S4 (injury window) and S5 (goalies) need feed timestamps that the pool does not carry yet (CLA-643: there is no book stamp per leg). They are spec only, with the fields defined in §7.

---

## 6. Translator fix (proposal for Blaine; production untouched)

| Constant | Production (`prewarm_pool.py:863–864`, `:836`) | Proposed NBA (fitted Oct 20–Nov 30, frozen) | Effect at an 85–97% leg |
|---|---|---|---|
| Margin SD, full game | 12.0 | **14.56** | Removes about 3 pp of overstatement on spread NO |
| Team-total SD | game SD / √2 = 12.7 | **11.56** | Removes about 3 pp of understatement |
| Total SD | 18.0 | 17.96 | none |
| 1H / 1Q (if period series are added) | none | share 0.498 / 0.246; SDs 11.64 / 7.83 (total), 11.56 / 9.04 (margin), 8.20 / 5.98 (team) | Calibrated within 2.3 pp (fitted) |

Other sports: refit the same way, walk-forward, from the repo's game files before changing anything. NFL: `data/raw/nfl_games.csv`. NCAAF: `data/raw/cfb/games.jsonl`. NHL: a game file joined to stored book lines, which do not exist on disk yet. **For NHL, replace the normal with a Poisson or Skellam model fitted to the devigged main total and moneyline.**

**Shadow first.** Write `sharp_p_fit` beside `sharp_p` for 10 slates. Compare both against outcomes at settlement, and switch only on Blaine's yes.

---

## 7. Shadow output schema

**`cla768.booster_gate.v1`**, one row per pool leg per build:

```json
{"schema": "cla768.booster_gate.v1", "ticker": "KXNBATEAMTOTAL-26DEC28GSWPHX-GSW86", "side": "yes", "sport": "NBA",
 "event": "KXNBATEAMTOTAL-26DEC28GSWPHX", "game": "26DEC28GSWPHX", "slate": "26DEC28", "player": null,
 "leg_class": "BOOSTER", "p_count": 0.96, "width": 0.02, "lead_min": 512,
 "sharp_p": 0.945, "sharp_minus_mid": -0.015, "sharp_age_min": 7.7, "sharp_books": 1,
 "sharp_source": "odds_api_derived_team_total:main_229.5",
 "blocks": [], "flags": ["SHARP_THIN", "SHARP_FIXED_SD_MODEL"], "decision": "KEEP"}
```

**Fields to add at build (not yet in the pool):**
- `sharp_p_fit`;
- `book_main_line_now` and `book_main_line_t`;
- `kalshi_mid_t` (time of the Kalshi read);
- `steam_c` (main-line move since the Kalshi read);
- `injury_stamp_t` and `injury_edition_due_t`;
- `goalies_confirmed` (NHL);
- `requote_reason` (`STEAM`, `INJURY` or `WIDTH`).

**`cla768.ladder_live.v1`**, one per ticket attempt:

```json
{"schema": "cla768.ladder_live.v1", "now_pt_epoch": 1798481157, "target_mult": 100, "n_in": 190,
 "n_anchor_players": 5, "n_booster_events": 14, "max_mult_eligible": 2.62, "status": "LADDER_INFEASIBLE",
 "decisions": {"BLOCK": 148, "KEEP": 38, "REQUOTE": 4},
 "flag_counts": {"INJURY_UNKNOWN": 4, "REQUOTE_WIDTH": 55, "SHARP_FIXED_SD_MODEL": 40, "SHARP_THIN": 5},
 "block_counts": {"BLOCK_NHL_PL_NO": 7, "BLOCK_PROT_UNDER_96": 134, "DROP_BAND": 7}}
```

**Post-mortem fields** (appended at settlement): `outcome`, `p_count`, `sharp_p`, `sharp_p_fit`, `steam_c`, `lead_min`, `in_play_at_buy`, `first_block_reason`, `flags`.

---

## 8. Promotion criteria and multiple testing

Nothing goes live without Blaine's explicit yes.

1. **The translator SD fix (§6)** is a calibration repair, not an edge.
   - Shadow `sharp_p_fit` for 10 or more slates.
   - Promote when both hold:
     - on 300 or more settled booster legs, |mean(y − `sharp_p_fit`)| ≤ 1.5 pp by type and by half;
     - `sharp_p_fit` has a better Brier than `sharp_p`.
   - The historical team-total gap (+2.9, SE 0.8) gives z about 3.6, above the 3.0 bar, but it comes from one season's December. Forward confirmation is required.
2. **G768 blocks** add nothing new except `BLOCK_IN_PLAY` for boosters (already LTT) and `BLOCK_NHL_PL_NO` (already strict G7). They need no t-stat. They need Blaine's yes to wire them.
3. **The S1/S3 flags are log-only.** Promote S3 from requote to anything stronger only if, over 30 or more forward slates, legs flagged `REQUOTE_STEAM` that were **not** requoted miss their mid at t ≥ 3.0.
4. **Stage L** carries the CLA-734 criteria: shadow it for 10 slates, and report the share of infeasible requested rungs and the reachable rung per slate.
5. **Rejected here, and they stay rejected without a new logged hypothesis:**
   - a book-vs-ask gate or boost (slope −0.24, SE 0.25);
   - a pre-bet steam gate (z 0.11);
   - a pregame lead-time rule for boosters;
   - a tip-hour ranking feature.
6. **Ledger** (`CLA-768_scripts/multiple_testing_ledger.jsonl`): about 81 looks across 3 families, so the Bonferroni bar is about |z| ≥ 3.4. Only the team-total SD cell clears it (z about 3.6), and it is a calibration repair. Nothing is promoted.

---

## 9. Maya (red-team) review

1. **The placed panel is 30 events.** Every §3.1–3.3 cell sits on 3 to 27 events, and H1 is 3 events. The negative findings (the book does not beat the ask; steam is null) are robust in direction but cannot exclude a modest effect.
2. **The pre-bet snapshot is coarse.** It was taken 1.5 to 13 hours before placement, not at the placement second. A true 5-minute feed would sit closer to the close. The close is the oracle bound, and it also loses to the ask, so the conclusion survives.
3. **The book translation uses my own fitted normal model.** It is not production's code path. Production would use the exact alternate line where the Odds API returns one (`odds_api_spreads:exact`, `odds_api_totals:exact_line`). Exact alternates were not available historically. On the live pool, 0 of 33 KEEP boosters used an exact line, so the model path is the one that matters.
4. **The all-strike calibration counts every strike in a game.** Strikes share one outcome draw, so the SEs are game-clustered (134 clusters). Strike-legs over-represent games with wide ranges. The effect is a level shift by type, seen in both halves.
5. **My production replica is approximate.** It uses the spread as the margin mean. Production uses the devigged moneyline through Φ⁻¹ with SD 12, and for team totals a share heuristic from the moneyline. Both share the SD constants under test. The live pool's −2.9 / +3.6 gaps by method are an independent check, and they agree in sign.
6. **NHL is untested on outcomes for the translator.** The +3.6 overstatement is a gap to the ask on one pool. The placed puck-line −6.5 (SE 7.1) agrees in sign, but the class is blocked anyway.
7. **In-play is 8 events.** It is consistent with three earlier briefs, but not independent evidence of size.
8. **Live stage L used one pool snapshot.** Supply changes during the day as `*PROT` markets list, but even 3x the booster supply stays well below 50x.
9. **Selection.** These are legs the bot chose, and it chose where Kalshi was richer than the book (gap −4.6 pp on average). That selection is why "book p" looks low on them. It does not license using the book as a veto.

---

## 10. Sora (open exploration): three contrarian hypotheses

These are for `research/dreamer/CONTRARIAN_BACKLOG.md`. This worker writes only its report.

1. **Ask-over-book as an information signal on Kalshi.** On legs where Kalshi was richer than DK, the outcomes sided with Kalshi (§3.1, §9.9).
   - Test, forward on unselected legs: for every booster in each pool build, log (mid − `sharp_p_fit`). Score both against outcomes by gap tercile with game-clustered SEs.
   - If Kalshi beats a well-calibrated book when it disagrees by 3c or more, the book is not even a useful veto, and `SHARP_DISAGREE` should be dropped.
2. **Strike-distance hazard across sports (survival framing).** The translator's error depends on how far the strike sits from the main line, in SD units. The NBA team-total SD is too wide, and the NBA margin SD too narrow.
   - Test: fit P(stat ≥ N) by a discrete hazard on (N − μ)/σ per sport, using `nfl_games.csv` for NFL and `cfb/games.jsonl` for NCAAF.
   - Check whether one shape parameter per sport removes the 85–97% band bias in both halves. That would give a single translator for Dabble team legs and Kalshi boosters.
3. **Cross-slate rollover against same-slate ladders.** Today's pool reaches 2.6x per slate.
   - Test: in a block bootstrap by date on the CLA-734 rule-clean tickets, compare P(three consecutive clean 2.6x slates, about 18x) with P(one same-slate 18x ticket built from blocked classes).
   - If the rollover's realised clean rate beats the same-slate ticket's by a wide margin, it is the only path to Blaine's multipliers that the standing rules allow. That is Blaine's trade, not a worker's.

---

## 11. Devon: build list (proposals for Blaine; nothing is wired)

| # | Item | Where (proposal) | Size |
|---|---|---|---|
| D1 | Write `sharp_p_fit` (fitted SDs, §6) beside `sharp_p`; shadow 10 slates | `prewarm_pool.py` translator | small |
| D2 | Make the sharp cache fail visible: set `sharp_status = STALE` when `age_min` > 20 instead of silently reusing the file | `load_sharp_payloads` (`:589–598`) | small |
| D3 | G768 shadow rows at every pool build; stage L summary in the placer dry-run | prewarm output, placer summary | small |
| D4 | Per-leg book stamps (`book_main_line_now`, `book_main_line_t`, `kalshi_mid_t`) so the S3 tripwire can run | prewarm `attach_sharp` | small |
| D5 | NHL translator as Poisson/Skellam from the devigged total and moneyline; start storing NHL book lines daily | research first | medium |
| D6 | Carried: the Dabble grader `KeyError` (CLA-766 D1), and a fresh `injury_status` for `*PROT` anchors (CLA-766 G766) | Dabble script, prewarm | small |

---

## Appendix: answers to the brief's priority list

| Priority | Finding |
|---|---|
| Protected star floors | Live pool: 134 of 143 `*PROT` YES legs are under 96c; 5 anchor players survive G768. `injury_status` is about 13.9 h old at 10:05 PT (CLA-766 repeated) |
| Right-tail breakouts | Not tested: no booster book data bears on them, and no right-tail YES legs are rule-clean |
| Independent extreme tail-total and spread boosters | Kalshi ask beats DK-implied p (Brier 0.106 vs 0.125); steam null pre-bet; production translator mis-states team totals by +2.9 and spreads by −2.8 pp; NHL puck-line NO overstated (+3.6 vs ask) and blocked; in-play boosters −3.9 |
| Dabble 16-leg accuracy | No new outcomes (grader down). Dabble team legs priced from `sharp_p` inherit the SD error; fix D1 |
| Combo multiplier efficiency | Dec 28 live ceiling 2.62x against a 100x target: `LADDER_INFEASIBLE`. A $2.50 clean ticket pays about $6.55 at about 38% |
| Pre-bet and post-mortem auditing | G768 rows plus the stage L summary (§7); post-mortem fields for forward calibration of S1/S3 and the SD fix |

===== END PRIOR REPORT research/claude_architect/reports/cla-768_live_and_sharp_market_integration_follow_through_on_report_c.md =====

Deliverable: write the full report as report.md inside your outputs/<task>/ folder (plus any analyze.py / variant ledger you produce).

PERSONALITY: The Architect/Professor — methodical, deep, evidence-first; designs and verifies the research that improves the model.
MINDSET: WE hit the targets — 75%+ main-line accuracy, then near-perfect alt lines.
No "nobody can" talk; report measured progress toward the target plainly. All existing hard rules still apply.
