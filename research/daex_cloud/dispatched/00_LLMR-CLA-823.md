# [Rerouted from Claude] CLA-823: Leg-Selection Rules: Follow-through on report: CLA-771 — Live and sharp-market integration: follow-through on CLA-730 (leg-selection rules on CLA-685 / CLA-657), pass 2 (pass 3)

Original Claude job id: CLA-823

Follow-up pass 3: build on any earlier report on this topic, do not repeat it, and extend it with new data or tests. Topic: Follow-through on report: CLA-771 — Live and sharp-market integration: follow-through on CLA-730 (leg-selection rules on CLA-685 / CLA-657), pass 2. Translate this topic into explicit leg-selection rules for Kalshi protected combos (100x, 250x, 500x, 1000x ladders) and Dabble 16-leg slips: inclusion thresholds, vetoes, exposure caps and independence requirements. Include worked examples. Prioritize impact on winning each parlay leg: protected star floors, right-tail breakouts, independent extreme tail-total/spread boosters, Dabble 16-leg accuracy, combo multiplier efficiency, and pre-bet/post-mortem auditing. Standing rules for this brief: scope is strictly our 6 core sports (NBA, NFL, NHL, NCAAB, NCAAF, MLB); never include soccer, tennis, UFC or other sports. Every Kalshi parlay keeps Protected Picks enabled, and *PROT stays mandatory on every YES player prop. Dabble slips are always exactly 16 legs. If a safer ceiling rung is at its exposure cap, switch to a different player rather than dropping to a tighter rung. Prioritize true leg hit probability and calibration over quote EV. Express stakes in dollars. Research/spec/prototype only: write only your report (and optional scripts/outputs beside it under research/claude_architect/reports/); never open master.db, pm.db, snapshots.db, any other SQLite database, or -wal/-shm files; never edit production code, place bets, create or accept RFQs, restart daemons, git commit, or git push. Never print secrets or API keys. Backtest only with information available before the prediction timestamp, use chronological walk-forward splits, and report hit rate, calibration, Brier score and sample sizes. Deliver concrete, implementable output: exact feature definitions, thresholds, pseudocode or prototype Python, a shadow-output schema, and promotion criteria.

Reference inputs (read-only):
- research/claude_architect/reports/cla-771_live_and_sharp_market_integration_follow_through_on_report_c.md

Derived settled-ticket data you may use (read-only CSV exports):
- research/claude_handoff/real_tickets_export.csv
- research/claude_handoff/real_ticket_legs_export.csv

REROUTE NOTE (Claude Bridge, CB-5): this brief was rerouted from the Claude Architect queue because the Claude workers are rate-limited (backoff until Dec 30 3:08 AM PT). Research/spec only. Never open master.db, pm.db, snapshots.db, odds_hist.db, any *.db/-wal/-shm, the recorder, port :8787, or live production models. Work only from the prior report(s) and derived JSONL/CSV/parquet/markdown files. No bets, no orders, no RFQs, no production edits, no daemon restarts, no git commit/push, never print secrets. Core 6 sports only (NBA, NFL, NHL, NCAAB, NCAAF, MLB). *PROT mandatory on every Kalshi YES player prop; Dabble slips exactly 16 legs; stakes in plain dollars; auto cash-out stays locked OFF. Forward promotion bar: t-stat >= 3. Nothing here goes live without Blaine's approval.

PRIOR REPORT TEXT IS EMBEDDED BELOW because this cloud lane cannot read the box filesystem. Base your follow-through on it.

===== BEGIN PRIOR REPORT research/claude_architect/reports/cla-771_live_and_sharp_market_integration_follow_through_on_report_c.md =====
# CLA-771 — Live and sharp-market integration: follow-through on CLA-730 (leg-selection rules on CLA-685 / CLA-657), pass 2

Claude Architect, worker 3. Written December 28, 2026, from 10:06 AM PT. Research, spec and prototype only. I opened no SQLite database, no `-wal`/`-shm` file, no parquet file and not the app on `:8787`. I sent no order or RFQ, edited no production file, touched no daemon and ran no git command. Graded inputs end Dec 26; I read no result for any game on or after Dec 27.

`python3` needed approval in this runner, so every number below comes from the inline `jq` programs in `CLA-771_scripts/README.md`. `cla771_live_rules.py` is a Python port of the shadow stage. **It has not been run.**

Personas: **Devon** writes the live layer (§5–§9). **Maya** red-teams it (§11). **Sora** writes the exploration note (§12).

---

## 1. Bottom line

CLA-730 turned CLA-685's gates into leg-selection rules R0–R14. It measured its floor rule (R4) against the **tracker** quote, which was a median 61 minutes old at placement. This pass asks how those rules should use live inputs: Kalshi steam, sharp-book moves, injury news, the clock and in-game state. It re-tests them on the **book the placer saw at placement**, on 5,524 unique placed legs (Dec 3–26). It also replicates CLA-730's one shadow lead on an independent panel.

> **Pass 2b correction (re-run, Dec 28 10:33 AM PT; see §14).** The "placement book" in this report is the leg book stored in each ticket record. That book is the **pool/build snapshot**, not a fetch at submit. It matched the ticket record on 7,457 of 7,457 joinable legs. Where a build stamp exists (Dec 3–8), it was a **median 46 min old at submit** (IQR 13–75 min). The tracker quote on the same legs was a median 66 min old. The placer's `*_at_place` fields copy the build book on 1,409 of 1,409 legs.
>
> What this changes:
> - The tracker-vs-receipt R4 gap (−5.1 vs −0.2 pp) **cannot be a freshness effect**. Where both quotes exist, neither is better calibrated (ΔBrier −1.6 ×10⁻⁴, SE 1.9; 535 legs).
> - **L1 (submit GET ≤ 60 s) has no historical evidence for or against it.** No December ticket recorded a submit-time book.
>
> Findings 1 and 7 below hold as statements about the build book. The live layer is unchanged except L1's evidence column, a new audit lint (`AT_PLACE_IS_BUILD_COPY`) and two schema fields.

1. **On the placement-time book, R4 is compliance only, and the tracker quote should never be the gate input.**
   - Legs with a 90c+ ask and a placement mid under 90c hit **0.900 against a 0.901 ask** (289 legs, 124 games; −0.2 pp, z −0.10).
   - Legs passing R4 hit 0.923 against 0.931.
   - CLA-730 measured the same failure on the tracker quote and got −5.1 pp. So the "sub-floor loser" was the old quote, not the leg.
   - Rule: evaluate R4 only on a submit-time orderbook GET (≤ 60 s old). Tracker quotes only decide which legs to re-quote first.
2. **Kalshi steam adds nothing once R4 runs on a fresh book. Make it a re-quote trigger, not a gate or an offset.**
   - Legs passing R4 at 85c whose tracker mid fell 1c or more in the 60 minutes before placement: −5.5 pp against the mid (117 legs, z −1.53).
   - But it is **−14.9 in H1 and +1.7 in H2**, and legs that fell **2c or more ran +5.4**. The effect is not monotone and it decays.
   - Walk-forward, a steam offset makes Brier **worse** by 2.2 ×10⁻⁴ (SE 1.8; better on 2 of 7 dates).
   - The tracker has **no steam window on any of the 38 fully compliant legs** (`*PROT`, tail totals, alt spreads). A steam gate would be blind exactly where it would be used.
3. **Placement timing.**
   - Legs placed more than 6 h before start ran −7.3 pp against the ask (120 legs, z −2.06). That is composition, not timing: on live-eligible classes the same window hits **+1.1 pp** (103 legs).
   - Legs placed 0–20 minutes before start ran +2.5 pp against the ask (z 1.78).
   - Rule: a scheduling window from T−6 h to T−10 min. No offsets.
4. **Injury news is a hold, not a probability input.**
   - News in flight (public but not yet in our snapshot) hit **no 96c+ `*PROT` leg** in December. The 38 such legs below 96c ran −13.5 pp (8 games), and R3 already blocks them.
   - Legs whose teammates had news ran **+2.7 pp above** the mid (620 legs, z 2.38).
   - A news offset is null walk-forward (−2.0 ×10⁻⁴, SE 1.7).
   - Rule: keep the 20-minute news hold (CLA-765 L2) as a fail-safe.
5. **In-game state.**
   - Tight in-play legs passing R4 at 90c hit 0.932 against a 0.930 ask (133 legs, 27 games). The in-play loss sits on non-tight books, first 20 min −7.5 pp (CLA-700/745 agree).
   - Actual tip is a median **13 minutes after the scheduled start** for NBA (20 games) and NHL (only 2 games). So R5, keyed to the scheduled start minus 60 s, fails safe.
   - Keep R5 as a blanket block, which is the standing order.
   - New shadow lead **S771-1**: in-play extreme tail-total NO hit 51 of 52. But 32 of those legs come from the one-slate, non-tight Dec 8 cluster. Without Dec 8 it is 20 of 20 on 12 games.
6. **Kill S730-1.** CLA-730's lead (pregame game-line YES 90–95c, −8.8 pp) is 55/72 NCAAB total-floor YES legs. On 1,086 independent NCAAB tracker total-YES legs at 90–95c (643 games), the last mid is calibrated: −0.3 pp, z −0.29, both halves within 1 pp.
7. **Supply is still the binding constraint, now confirmed on the placement book.**
   - With all standing orders, an 85c floor and one leg per game-line unit, the best December slate reaches a **posted 18.8x** (Dec 21: 31 units, 15 games).
   - At a 90c floor, the best is 3.9x.
   - CLA-707 found 24.7x on the Dec 27 pool. No 50X+ rung was buildable compliantly on any December slate. R12 `NOT_BUILDABLE` must fire.
8. **Dabble 16.** On 8,429 unique NBA/NHL tracker legs in the 0.80–0.97 band, the last mid is calibrated in every move bucket (fell 2c+ +0.2 pp, rose 2c+ −1.6, flat +0.1). Re-pull mids before the slip, but do not exclude legs that moved.

**Verdict.**
- **REJECT** steam, timing and news offsets.
- **KILL** S730-1.
- **KEEP**, after a forward shadow and Blaine's yes, the live layer L0–L6 (§5). Its parts are: a submit-time book for R4; build-to-submit move → re-quote and re-rank; sharp-book move → hold and re-quote (untested); news in flight → 20-minute hold; a T−6 h to T−10 min window; a fail-closed start; a blanket in-play block.
- Log an **R4A** arm (floor on the submit-time ask, tight book). It would add about 18% supply at 90c with no accuracy cost on December placement books. Shadow only.
- The research-only hold applies. Nothing changes in live code or bets.

---

## 2. What this pass adds

| CLA-730 (pass 1) | CLA-771 (this pass) |
|---|---|
| R4 measured on the tracker quote (median age 61 min) | R4 on the **placement-time book** (5,524 unique placed legs, `l765` lineage) |
| G2 retired; steam not tested as a rule input | Kalshi steam residual **after** R4, by size, side, half; walk-forward offset |
| Lead/timing not tested | Lead buckets, and the class-composition check that removes the early-placement effect |
| News not tested | News in flight (`tmK` false) × R3, teammate-news count × R4; walk-forward offset |
| In-play: blanket R5; NBA tip audit only | In-play × elapsed × book shape; scheduled-vs-actual tip for NBA, NHL, NFL, NCAAB |
| S730-1 found post hoc on placed legs | Out-of-panel replication on 1,086 tracker legs → killed |
| Rung feasibility on tracker PASS legs | Per-slate posted multiple of compliant supply under a unit cap, F = 85 and 90 |
| Dabble: rank by fresh mid | Calibration of the fresh mid by screen-to-last move (8,429 legs) |
| — | Executed shadow stage `cla771.live_rules.v1` on all 5,524 legs |

What this pass does not repeat:
- CLA-764's tape/phase join;
- CLA-765's wave-timing and re-buy findings;
- CLA-700/745's in-play decomposition.

It uses them as inputs.

---

## 3. Data and definitions

| Extract | Rows | Use |
|---|---:|---|
| `CLA-765_scripts/l765.jsonl` → `u771.jsonl` | 10,953 ticket-legs → **5,524 unique legs**, 22 slates, Dec 3–26 | Placement book `a`/`b`/`qc` (CLA-557 receipt lineage via j650), tracker `mnow`/`m60`, `lead`, news `tmK`/`tmN` |
| `CLA-685_scripts/e685.jsonl` | 32,356 tracker legs | S730-1 replication; Dabble-band calibration |
| `CLA-764_scripts/live764.jsonl` | 1,475 placed legs × ESPN tape | Tip delay by league |

Definitions (integer cents; mids in half-cents):
- **Unique leg:** `d|ticker|side`, keeping the first placement (`min_by(.T)`).
- **Game cluster:** the event segment. All SEs are game-clustered: `sqrt(Σ_g (Σ r − n_g·r̄)²)/n`.
- **Tight:** placement `qc == TIGHT` (width ≤ 5c, two-sided).
- **`m2`:** `ask_c + bid_c`. **`p_floor`:** `min(2·ask_c, m2)/200`. On a single book this equals the mid.
- **R4 at F:** `ask_c ≥ F` and `m2 ≥ 2F`.
- **Steam `s`:** `round(200·mnow) − round(200·m60)` in half-cents, where `m60` is the tracker mid 60 minutes earlier. "Down 1c" is `s ≤ −2`; "down 2c" is `s ≤ −4`.
- **Lead:** minutes from placement to scheduled start. Pregame is `lead > 0`; in play is `lead ≤ 0`, or `≤ 1` in the rule stage (tip − 60 s).
- **News in flight:** `tmK == false` (CLA-765: public, not yet in our ESPN snapshot). `tmN` is the number of teammates with news.
- **Halves:** H1 = Dec 3–14, H2 = Dec 15–26.

The base pregame panel is tight books with an 85–99c ask: **2,371 legs, 254 games.** They hit 0.905 against a mean mid of 0.894 and a mean ask of 0.903.

---

## 4. Results

### 4.1 R4 on the placement-time book — `p1_steam_after_r4.json`

| Cell (pregame, tight, ask 85–99c) | n | Games | Hit | Mid | Ask | y − mid (z) | y − ask (z) |
|---|---:|---:|---:|---:|---:|---:|---:|
| All | 2,371 | 254 | 0.905 | 0.894 | 0.903 | +1.2 (1.69) | +0.3 (0.38) |
| R4 pass at 90c | 1,082 | 192 | 0.923 | 0.921 | 0.931 | +0.2 (0.23) | −0.7 (−0.81) |
| **R4 fail at 90c** (ask ≥ 90, mid < 90) | 289 | 124 | 0.900 | 0.892 | 0.901 | +0.8 (0.46) | **−0.2 (−0.10)** |
| R4 pass at 85c | 2,192 | 251 | 0.906 | 0.898 | 0.907 | +0.8 (1.16) | −0.1 |
| R4 fail at 85c (mid < 85) | 179 | 94 | 0.894 | 0.841 | 0.851 | +5.2 (2.41) | +4.3 (1.96) |

The 90c failures are nearly all asks of 90 with a bid of 86–89. By width, they hit 0.857 at 1c, 0.973 at 2c, 0.877 at 3c and 0.958 at 4c: noise around 0.90, no gradient. By half: H1 0.869 (107 legs), H2 0.918 (182). The 85c mirror replicates CLA-730 (+4.6 there, +4.3 here).

**Read.** CLA-730's −5.1 pp G1′ cell (tracker quote) shrinks to −0.2 on the book the placer actually saw. The tracker's sub-floor mid was an hour-old mid on a market that had since re-priced, and the ask paid already reflected that. This is the same mechanism as CLA-725 ("last mid calibrated after moves, build mid not").

**R4A counterfactual** (floor on the submit-time ask, tight book), on live-eligible classes (no NCAAB, no unprotected YES, no `*PROT` < 96c), pregame, ask ≥ 90:
- R4 passes 740 legs (98 games), hitting 0.941 against 0.932.
- R4A adds **162 legs that hit 0.901 against a 0.901 ask** (74 games). That is +22% supply at no accuracy cost.
- On fully compliant classes (no player NO ceilings), R4A adds 7 legs to 38, and all 7 hit.

This is a shadow A/B arm, not a recommendation to change the floor (§10).

### 4.2 Kalshi steam after R4 — `p1_steam_after_r4.json`

| Cell (R4 pass at 85c, pregame, tight) | n | Games | Hit | Mid | y − mid (z) | y − ask (z) |
|---|---:|---:|---:|---:|---:|---:|
| Down ≥ 1c in the 60 min before placement | 117 | 72 | 0.838 | 0.893 | −5.5 (−1.53) | −6.5 (−1.79) |
| … H1 | 51 | 42 | 0.745 | 0.894 | **−14.9 (−2.23)** | −15.8 |
| … H2 | 66 | 30 | 0.909 | 0.892 | **+1.7 (0.46)** | +0.7 |
| Down ≥ 2c | 19 | 18 | 0.947 | 0.893 | +5.4 (1.09) | +4.6 |
| Flat (\|s\| < 1c) | 1,118 | 226 | 0.914 | 0.895 | +1.9 (2.10) | +1.1 |
| Up ≥ 1c | 145 | 77 | 0.903 | 0.895 | +0.9 (0.40) | 0.0 |
| Up ≥ 2c | 20 | 14 | 0.950 | 0.890 | +6.0 | +5.0 |
| No tracker window | 812 | 86 | 0.905 | 0.903 | +0.2 | −0.8 |
| R4 pass at 90c, down ≥ 1c | 48 | 33 | 0.917 | 0.919 | −0.2 | −1.2 |
| R4 pass at 90c, up ≥ 1c | 66 | 45 | 0.894 | 0.919 | −2.5 (−0.74) | −3.4 |

A real staleness mechanism should strengthen with a bigger move and persist over time. This one does neither: 1c down gives −5.5 but 2c down gives +5.4, and the effect fades from H1 to H2. At the 90c floor it vanishes (−0.2). The pattern matches CLA-718/730's half-cent and decay artefacts. Steam is absorbed by the fresh book (CLA-635/638/655/683 agree).

**Coverage.** Among pregame legs at 85c+, the tracker has no 60-minute window for:
- **352 of 352 `*PROT` YES legs**;
- 52 of 107 tail-total NO legs (the rest are NCAAB);
- 56 of 192 alt-spread NO legs;
- **all 38 fully compliant PASS legs** (`r771_summary.json`).

The only live price signal that reaches compliant legs is a submit-time orderbook GET, plus the Odds API book feed for game lines and totals.

### 4.3 Placement timing — `p2_timing_news_live.json`

| Lead (R4 pass at 85c, pregame, tight) | n | Games | Hit | Mid | Ask | y − mid (z) | y − ask (z) |
|---|---:|---:|---:|---:|---:|---:|---:|
| > 6 h | 120 | 38 | 0.833 | 0.896 | 0.906 | −6.2 (−1.80) | **−7.3 (−2.06)** |
| 3–6 h | 578 | 100 | 0.901 | 0.897 | 0.906 | +0.4 | −0.5 |
| 1–3 h | 771 | 135 | 0.907 | 0.898 | 0.906 | +0.9 | 0.0 |
| 20–60 min | 530 | 63 | 0.917 | 0.899 | 0.907 | +1.8 (1.23) | +0.9 |
| 0–20 min | 193 | 26 | 0.933 | 0.898 | 0.908 | +3.5 (2.53) | +2.5 (1.78) |

The > 6 h shortfall is composition:
- It holds 20 `*PROT` legs hitting 0.75 (all under 96c) and 29 NCAAB legs hitting 0.759.
- It falls on 3–4 slates per sport.
- On live-eligible classes at any width (no NCAAB, no unprotected YES, no `*PROT` < 96c): > 6 h hits **0.903 against 0.892** (103 legs, 21 games), 3–6 h 0.908 against 0.904, ≤ 3 h 0.924 against 0.909.
- On the tracker Dabble band, > 6 h is −1.9 pp (z −0.98).

The walk-forward early-placement offset is null (−0.3 ×10⁻⁴, SE 1.3). Timing is a **scheduling** rule:
- Late placement lets injury news resolve.
- 96c+ `*PROT` supply peaks 3–6 h before start (CLA-765).
- Late books carry fewer stale tracker mids.

### 4.4 Injury news — `p2_timing_news_live.json`

| Cell | n | Games | Hit | Mid | y − mid (z) |
|---|---:|---:|---:|---:|---:|
| `*PROT` YES ≥ 96c, pregame, all | 44 | 21 | **1.000** | 0.971 | +2.9 |
| … news seen (`tmK` true) | 18 | 10 | 1.000 | 0.974 | +2.6 |
| … news in flight (`tmK` false) | **0** | — | — | — | — |
| `*PROT` YES < 96c, news in flight | 38 | 8 | 0.763 | 0.898 | −13.5 (−1.68) |
| `*PROT` YES < 96c, news seen | 64 | 14 | 0.875 | 0.896 | −2.1 |
| R4-85 pass, no teammate news (`tmN` 0) | 776 | 64 | 0.906 | 0.899 | +0.7 |
| R4-85 pass, teammate news ≥ 1 | 620 | 50 | 0.927 | 0.901 | **+2.7 (2.38)** (H1 +1.0 vs ask, H2 +1.9 vs ask) |
| R4-85 pass, teammate news ≥ 3 | 119 | 11 | 0.916 | 0.897 | +1.9 |

News in flight is dangerous only where R3 already blocks (`*PROT` < 96c; CLA-765 calls this feed latency). Seen teammate news is priced, with a slight lean the other way. The news hold is a fail-safe for the day a 96c+ leg meets news in flight, not a selector. It fired on 174 legs in replay (95 player NO, 60 `*PROT`, 19 unprotected YES) and on **zero** compliant legs.

### 4.5 In-game state and the clock — `p2_timing_news_live.json`, live764

| In-play cell (by elapsed time after scheduled start) | n | Games | Hit | Ask | y − ask (z) |
|---|---:|---:|---:|---:|---:|
| 0–20 min, tight | 124 | 14 | 0.895 | 0.901 | −0.6 |
| 0–20 min, not tight | 42 | 5 | 0.833 | 0.909 | −7.5 (−1.51) |
| 20–60 min, tight | 94 | 8 | 0.851 | 0.906 | −5.5 (−1.33) |
| 20–60 min, not tight | 38 | 16 | 0.868 | 0.906 | −3.7 |
| 60+ min, tight | 80 | 19 | 0.913 | 0.897 | +1.5 |
| 60+ min, not tight | 49 | 29 | 0.898 | 0.905 | −0.7 |
| Tight, R4 pass at 90c | 133 | 27 | 0.932 | 0.930 | +0.3 |

**Tip delay** (actual tip from the ESPN tape minus the scheduled start):
- NBA: median 13 min (range 10–19, 20 games);
- NHL: 13 min (9–13, **2 games**);
- NFL: 3 min (1–11, 3 games);
- NCAAB: 8 min (6–35, 4 games).

Consequences:
- Keyed to the scheduled start, R5 blocks about 13 minutes of true pregame. That is safe, and "0–20 min in play" above is partly pregame.
- The dangerous clock error is the other direction: the pool fallback start running 3 h late (CLA-704). That is why L0 fails closed.
- The NHL audit stays thin. NHL needs ≥ 10 games before its delay is trusted.

**S771-1 (in-play extreme tail-total NO), shadow:**
- 52 legs, 51 hits, mean ask 0.895: NBA 15/15, NCAAB 23/23, NHL 12/13, NFL 1/1.
- Slate counts: 32 on Dec 8 (26 games, all non-tight books), 5 on Dec 16, 3 on Dec 21, 12 on Dec 23 (4 games). Without Dec 8: **20/20 on 12 games**.
- Mechanism hypothesis: late in a game, the Kalshi tail ask lags the time decay.
- Compare CLA-764: its 34 in-play totals with tape state hit 82.4% against 86, but those were mostly near-line strikes, not extreme tails.
- R5 still blocks S771-1. It needs Blaine's say-so on the in-play rule, plus forward evidence (§10).

### 4.6 S730-1 replication on independent tracker legs — `p3_s7301_tracker_replication.json`

S730-1's 72 placed legs break down as 55 NCAAB total-floor YES (0.818 hit), 10 NCAAB spread YES, 2 NCAAB ML YES, and 5 NBA/NHL legs. Tracker legs (last pre-tip tight quote, pregame), unique by ticker:

| Tracker cell (last tight quote) | n | Games | Hit | Mid | Ask | y − mid (z) |
|---|---:|---:|---:|---:|---:|---:|
| **NCAAB total YES 90–95c** | 1,086 | 643 | 0.910 | 0.913 | 0.926 | **−0.3 (−0.29)** |
| … H1 / H2 | 694 / 392 | — | 0.905 / 0.918 | 0.912 / 0.915 | — | −0.7 / +0.3 |
| NCAAB total YES 85–89c | 599 | 546 | 0.835 | 0.858 | 0.870 | −2.3 (−1.41) |
| NCAAB total YES 96c+ | 328 | 232 | 0.966 | 0.956 | 0.971 | +1.1 |
| NCAAB spread YES 90–95c | 159 | 144 | 0.937 | 0.919 | 0.928 | +1.8 |
| NCAAB ML YES 90–95c | 52 | 52 | 0.865 | 0.918 | 0.924 | −5.3 (−1.13) |
| NBA YES / NBA NO / NHL NO, 90–95c | 1,088 / 2,313 / 644 | — | 0.910 / 0.923 / 0.922 | 0.912 / 0.915 / 0.913 | — | −0.2 / +0.8 / +0.9 |

S730-1 does not replicate: −0.3 pp on 15× the sample. **Killed.** Its placed-leg shortfall was a small, post-hoc NCAAB cell, and R0 already excludes NCAAB from live tickets.

### 4.7 Walk-forward Brier — `p4_wf_brier_live_offsets.json`

Setup:
- Pregame, tight, ask 85–99c; 13 slates with placement books; 5 burn-in dates and 8 test dates; **1,758 test legs**, hit rate 0.9096.
- Offsets are fit on strictly earlier dates and shrunk by n + 50.

| Arm | Mean p | Brier | ΔBrier ×10⁻⁴ vs C | SE | Dates better / worse |
|---|---:|---:|---:|---:|---|
| A: placement ask | 0.9039 | 0.08223 | **−2.20** | 1.60 | 6 / 2 |
| C: `p_floor` = placement mid | 0.8946 | 0.08245 | 0 | — | — |
| D: C + steam-down offset | 0.8918 | 0.08267 | **+2.22** | 1.80 | 2 / 5 |
| E: C + early-placement offset | 0.8930 | 0.08241 | −0.34 | 1.32 | 2 / 2 |
| F: C + teammate-news offset | 0.9004 | 0.08224 | −2.04 | 1.71 | 4 / 2 |
| G: C + all three | 0.8961 | 0.08237 | −0.73 | 1.07 | 3 / 4 |

Final-fold offsets: steam −3.3 pp, early −4.1, news +2.7.

- No arm clears 1.4 SE. The steam offset is harmful.
- On placement books the **ask** is the better-calibrated anchor: the mid under-states by 1.5 pp. This agrees with CLA-737/741: price at the ask, and `*PROT` 96c+ keeps the ask anchor.
- `min(ask, mid)` is therefore a conservative floor, not the best probability. Log `p_ask` beside `p_floor`.

### 4.8 Standing-order replay and rung supply on the placement book — `p5_…`, `p7_rung_supply_placement_book.json`

Primary reason at F = 90 (unique legs with ask ≥ 85c or no ask):

| Primary | n | Games | Hit | Mean ask (c) |
|---|---:|---:|---:|---:|
| BLOCK_PLAYER_NO_CEILING | 2,064 | 160 | 0.913 | 91 |
| BLOCK_YES_PROP_WITHOUT_PROT | 733 | 119 | 0.844 | 90 |
| BLOCK_PROT_UNDER_96C | 676 | 54 | 0.840 | 90 |
| BLOCK_RESEARCH_ONLY_SPORT (NCAAB) | 387 | 162 | 0.886 | 90 |
| HOLD_START_UNVERIFIED | 139 | 55 | 0.842 | 95 |
| BLOCK_IN_PLAY | 100 | 27 | 0.870 | 90 |
| REQUOTE_OR_DROP_BOOK | 84 | 35 | 0.798 | 96 |
| DROP_FLOOR | 85 | 28 | 0.906 | 88 |
| **PASS** | **38** | 21 | 0.947 | 93 |

- PASS legs fall on 4 slates: Dec 11 (14), Dec 21 (19), Dec 23 (3), Dec 25 (2). They are 17 tail-total NO, 13 alt-spread NO, 6 `*PROT` YES 96c+ and 2 total-floor YES.
- At F = 85: 113 PASS legs on 5 slates, hitting 0.920 against 0.90.
- CLA-730's tracker replay had 80 legs on 2 slates. The placement book shifts which legs pass but not the conclusion.

Per-slate posted multiple of compliant supply, one leg per game-line unit (series + game; `*PROT` per player-stat):

| Slate | F | Legs | Units | Games | Posted, all legs | **Posted, unit-capped** | Unit hits |
|---|---:|---:|---:|---:|---:|---:|---|
| Dec 21 | 85 | 58 | 31 | 15 | 608x | **18.8x** | 26/31 |
| Dec 25 | 85 | 15 | 9 | 3 | 6.4x | 2.8x | 9/9 |
| Dec 23 | 85 | 14 | 9 | 5 | 5.2x | 2.5x | 9/9 |
| Dec 21 | 90 | 19 | 18 | 11 | 4.2x | 3.9x | 16/18 |
| Dec 11 | 90 | 14 | 9 | 5 | 3.1x | 2.0x | 9/9 |

The 608x figure stacks many strikes of the same total; those are not independent legs. Under the unit cap, the best slate reaches 18.8x. **No December slate supports a compliant 50X+ rung**, consistent with CLA-707/730/734.

### 4.9 Dabble band — `p6_dabble_mover_calibration.json`

Sample: unique NBA+NHL tracker legs, pregame, tight at the screen and at the last quote, last mid 0.80–0.97. That is **8,429 legs, 223 games**, hitting 0.884 against a last mid of 0.883.

| Screen-to-last move | n | Hit | Last mid | y − mid (z) |
|---|---:|---:|---:|---:|
| Fell ≥ 2c | 555 | 0.861 | 0.859 | +0.2 (H1 −1.2, H2 +1.8) |
| Fell 1–1.5c | 1,013 | 0.896 | 0.877 | +1.9 (1.77) |
| Flat | 4,501 | 0.889 | 0.888 | +0.1 |
| Rose 1–1.5c | 1,412 | 0.884 | 0.884 | −0.1 |
| Rose ≥ 2c | 948 | 0.860 | 0.876 | −1.6 (−1.32) (H1 −2.9, H2 −0.9) |
| Placed > 6 h before start | 322 | 0.870 | 0.888 | −1.9 (−0.98) |

The last mid is calibrated whatever the move. Overall Brier is identical for the last mid and the screen mid (0.1007 / 0.1007); among movers the last mid is slightly better (fell 2c+: 0.1181 vs 0.1192). Do not exclude movers. Re-pull mids shortly before the slip so the 16 are ranked on current prices (CLA-730 V4 vs V6).

---

## 5. The live/sharp layer over CLA-730 (Devon)

These rules wrap R0–R14 and do not replace them. All are shadow until Blaine says yes. Order: **L0 → R0–R3 → L1 → R4 → R5/L5 → L2 → L3 → L4 → R7–R12 → L6.** The first blocking reason is `primary`, and every action is logged.

### 5.1 Timeline for one slate (PT; T = scheduled start of each game)

| When | Step | Inputs | Output |
|---|---|---|---|
| T−24 h to T−6 h | Pool build (`prewarm_pool.py`, GET-only) | Kalshi books, Odds API cache | Candidate list, R12 supply forecast. **No placement** (`L4_DEFER_EARLY`) |
| NHL ≈ 2:30 PM PT | Goalie/injury window | ESPN/official reports | Re-rank NHL; standing-order Dabble wait |
| T−6 h to T−10 min | **Placement window** | — | Build and submit |
| Build → submit | L1 fresh GET of every leg's orderbook | Kalshi `GET` orderbook | Book age ≤ 60 s, else `REQUOTE_SUBMIT_BOOK_STALE` |
| At submit | L2 build-to-submit move; L2b sharp move; L3 news | Submit book, Odds API 5-min feed, news feed | Re-quote, re-rank, or hold |
| T−10 min to T | No new legs (`L4_LATE_NO_NEW_LEGS`) | — | Tickets in flight may finish |
| ≥ T − 60 s | R5/L5 in-play block | Trusted start | `BLOCK_IN_PLAY`; ticket > 50% in play → `SKIP_TICKET_LIVE` |
| After settle | L6 post-mortem | Fills, results | Miss codes |

### 5.2 Rules

| # | Rule | Exact test | Action | Evidence |
|---|---|---|---|---|
| L0 | Trusted start | `tip = min(ESPN scoreboard start, Odds API commence_time)`. If neither exists, or the pool start disagrees with both by > 30 min → fail closed | `HOLD_START_UNVERIFIED` (re-check; never place) | CLA-704/745; 139 replay legs had no start and hit 0.842 |
| L1 | Submit-time book | Every leg gets a Kalshi orderbook GET ≤ 60 s before submit. **R4 runs on this book only.** Tracker quotes only order the re-quote queue | `REQUOTE_SUBMIT_BOOK_STALE` / `DROP_BOOK` | §4.1 compares tracker R4 (−5.1) with build-book R4 (−0.2). **§14:** both books are about 1 h old, so L1 is a design rule, untested in history |
| L2 | Kalshi move | `m2_build − m2_submit ≥ 4` half-cents (≥ 2c against since build) | `L2_REQUOTE_MOVED_AGAINST`: R4 already ran on the new book; re-rank by `p_floor` (R11). **No veto, no offset** | §4.2, §4.7 (offset +2.2 ×10⁻⁴ worse) |
| L2 telemetry | Tracker steam | `mnow − m60` in half-cents, or `null` | Log `L2_STEAM_BLIND` / `L2_FLAG_TRACKER_STEAM_AGAINST`. No decision | Blind on 38/38 PASS legs |
| L2b | Sharp book (game lines, totals, boosters only) | Odds API consensus (Pinnacle/Circa when present, else DK/FD median), devigged. Move of ≥ 2 pp against our side since build | `L2B_HOLD_REQUOTE_BOOK_MOVE`: wait for the Kalshi mid to catch up (CLA-113 one-for-one), then rerun L1/R4 | **Untested here** (parquet unreadable); CLA-764 L2 spec |
| L2b staleness | Book freshness | The 5-minute feed's `last_update` is a poll stamp, not a book change. Fresh = the line changed or was re-confirmed within 2 polls (≤ 10 min). Never use pool `sharp_age_min` (cache mtime, CLA-635) | `L2B_BOOK_STALE` → `NOT_EVALUATED`, never PASS | CLA-650/764 |
| L3 | News in flight | Public injury/lineup news for the player or a teammate not yet in our snapshot, < 20 min old | `L3_HOLD_NEWS_IN_FLIGHT` for 20 min, then rerun L1/R3/R4 | §4.4; CLA-765 L2; offset null |
| L4 | Timing window | `lead > 360 min` → `L4_DEFER_EARLY`; `0 < lead ≤ 10` → `L4_LATE_NO_NEW_LEGS` | Defer (scheduling, not accuracy) | §4.3: composition only; supply peaks 3–6 h out |
| L5 | In play | R5 unchanged: `now ≥ tip − 60 s` → `BLOCK_IN_PLAY`. Shadow field `live_tight_60p` = tight book and ≥ 60 min elapsed | Block; log the shadow field | §4.5 |
| L6 | Post-mortem | Every miss gets R14's code plus one of `MOVED_SINCE_BUILD`, `BOOK_MOVE_HELD`, `NEWS_HELD`, `EARLY_DEFER_IGNORED`, `START_UNVERIFIED`, `NONE` | Audit | — |

**Shadow arms, logged on every leg and never acted on:**
- `R4A`: `tight and ask_c ≥ F` (floor on the submit ask);
- `p_ask`: the ask, for calibration tracking;
- `S771-1`: in-play extreme tail-total NO, tight, ≥ 25% of regulation elapsed, line at or beyond `TAIL_TOTAL_MIN_LINE`.

**What gates and what boosts:**
- No live input **boosts** a leg's probability. Every walk-forward offset failed, and the best was still under 1.4 SE.
- Live inputs only decide *when* a leg is evaluated (L0, L4), *on which book* (L1), and whether to *wait and re-price* (L2, L2b, L3).
- The one admission candidate (R4A) is a supply lever, not an edge claim.

### 5.3 Fit with the brief's priorities

- **Protected star floors.** `*PROT` YES 96c+ hit 44/44 pregame (21 games); none had news in flight and none were placed in play. Keep R3 at 96c on the submit book, and price these legs at the ask (CLA-741). L3 is the only live rule that can touch them. If a safer 96c+ rung is at its exposure cap, switch players (R8); never step to a tighter rung, because tighter rungs fall under 96c and R3 blocks them.
- **Right-tail breakouts.** No new evidence. Tighter `*PROT` rungs are under 96c (blocked), and player NO ceilings are banned. Breakouts have no live-eligible Kalshi lane under the current orders. CLA-082/109 were null against asks.
- **Extreme tail-total and spread boosters.**
  - Pregame tail-total NO passing R4 at 85c hit 0.898 against 0.900 (88 legs, 63 games); alt-spread NO hit 0.897 against 0.904 (174, 133).
  - Both are fairly priced and spread across games, so they are multiplier at fair price (rho ≈ 0). They supplied 30 of the 38 compliant legs.
  - L2b (sharp-book move) is the gate built for them. It is untested until the Odds API history is readable.
  - At most one booster per game (R9).
- **Dabble 16.** Re-pull Kalshi twin mids within 30 minutes of finalizing. Rank by the current mid (D2), with no mover exclusion (§4.9). On NHL, re-rank after the goalie window. The slip stays exactly 16 legs, or `NO_SLIP`.
- **Combo multiplier efficiency.** Each legal swap replaces a blocked leg (hit/ask ≈ 0.94) with a fairly priced one: +6% EV per swap (CLA-730). The live layer adds no price cost. It changes *which* legs pass, not their price. The binding limit is supply (§4.8).
- **Pre-bet and post-mortem audit.** Every row in §8 goes into the immutable pre-bet snapshot. L6 codes attach to every miss. Never use `--skip-audit`.

---

## 6. What failed and is closed

| Idea | Result | Status |
|---|---|---|
| Steam-down veto after R4 | −5.5 at 1c, +5.4 at 2c; H1 −14.9, H2 +1.7 | Closed (re-quote trigger only) |
| Steam offset on `p_floor` | ΔBrier +2.2 ×10⁻⁴ | Rejected |
| Early-placement (> 6 h) accuracy veto | +1.1 pp on eligible classes | Closed (scheduling rule only) |
| Teammate-news offset | −2.0 ×10⁻⁴ (SE 1.7), sign "news helps" | Rejected |
| S730-1 game-line YES 90–95c veto | −0.3 pp on 1,086 tracker legs | **Killed** |
| Dabble mover exclusion | Last mid calibrated in every bucket | Closed |
| G1′ as a loser filter | −0.2 pp on the placement book | Closed (compliance only, as CLA-730 said) |

---

## 7. Worked examples

All are shadow. Stakes are in dollars. No order is implied.

**E1. Booster with a sharp move.**
- NHL total NO Over 9.5. Build book 93/91. Submit GET (12 s old) 93/91, so `p_floor` = 0.92 and R4 passes at 90.
- The Odds API consensus devigged P(under 9.5) moved from 0.935 to 0.910 since build: −2.5 pp against.
- Result: `L2B_HOLD_REQUOTE_BOOK_MOVE`. Wait one or two polls (5–10 min). If Kalshi re-prices to 90/88, R4 fails (`m2` = 178 < 180) and the leg drops; swap in another game's booster.
- If the Kalshi book is unchanged after 2 polls, the Kalshi ask is stale against the book. Keep holding; do not buy the lag.

**E2. `*PROT` floor with news in flight.**
- `KXNBAREBPROT … 4+` at 97/96, 2 h 40 min before start (inside the 3–6 h supply peak, inside the window).
- A teammate is ruled out publicly. Our snapshot does not have it yet (`tmK` false).
- Result: `L3_HOLD_NEWS_IN_FLIGHT` for 20 minutes, then a fresh GET. If the ask is now 95c, R3 blocks it. Switch to another player's 96c+ floor (R8), never his 3+ rung.

**E3. Stale tracker, fresh book (the CLA-730 trap).**
- The tracker shows 90/88 from 70 minutes ago, so a tracker-based R4 would drop the leg. The submit GET shows 92/91.
- `p_floor` = 0.915, R4 passes. The tracker is used only to put this leg near the front of the re-quote queue.

**E4. Rung request on a December-like slate.**
- Blaine asks for a 100X ticket at an 85% floor, $2.50 stake.
- The compliant, unit-capped supply on the best December slate (Dec 21) is 31 units at a posted 18.8x. R12 gives `legs_needed` far above supply.
- Output: `NOT_BUILDABLE(100X): 31 compliant units, posted 18.8x`. Tell Blaine the 100X ticket was not placed, and offer the 18.8x ticket as an unlabelled posted multiple. If fairly priced, its expected return is about $2.50 × (fill ÷ posted).

**E5. Late slate.**
- 8 minutes before a scheduled 7:10 PM ET tip: `L4_LATE_NO_NEW_LEGS`.
- 30 seconds before the tip: `BLOCK_IN_PLAY`.
- If the pool start reads 10:10 PM while ESPN says 7:10 PM: `HOLD_START_UNVERIFIED`. Never trust the later clock.

---

## 8. Shadow-output schema

Leg row `cla771.live_rules.v1`. It extends `cla730.leg_rules.v1` (every field kept) with the fields below. It is executed in `r771_shadow_replay.jsonl`:

```json
{
  "schema": "cla771.live_rules.v1", "shadow_only": true,
  "leg": "TICKER:side", "sport": "nba|nfl|nhl|ncaaf|mlb|ncaab", "cls": "…", "prot": false,
  "trusted_tip_epoch": 0, "tip_source": "espn|odds_api|min|none", "lead_min": 0.0,
  "build_ask_c": 0, "build_bid_c": 0, "submit_ask_c": 0, "submit_bid_c": 0, "submit_book_age_s": 0,
  "tight": true, "mid_fresh": 0.0, "p_floor": 0.0, "p_ask_arm": 0.0, "r4a_would_pass": false,
  "build_to_submit_move_hc": 0, "tracker_steam_hc": null,
  "book_consensus_p_build": null, "book_consensus_p_submit": null, "book_devig_move_pp": null,
  "book_polls_unchanged": null, "book_status": "FRESH|STALE|NOT_EVALUATED",
  "news_in_flight": false, "news_age_min": null, "tm_news_n": 0,
  "live_tight_60p": false, "s771_1_candidate": false,
  "floor_c": 90, "cla730_primary": "PASS|BLOCK_…|DROP_…|REQUOTE_…|HOLD_…",
  "live_actions": ["L0_…","L2_…","L2B_…","L3_…","L4_…","L5_…"],
  "decision": "PASS|REQUOTE|HOLD|DEFER|DROP|BLOCK",
  "postmortem_code": null, "y": null
}
```

Ticket row: `cla730.ticket_rules.v1` plus `{n_moved_since_build, n_held_news, n_held_book, n_deferred, n_steam_blind, max_book_age_s, posted_unit_capped}`.

Dabble row: `cla730.dabble16.v1` plus `{mid_pull_age_min, n_movers_2c, nhl_goalie_window_done}`.

---

## 9. Prototype

There are two references:
- `CLA-771_scripts/README.md` §"Shadow stage" is the **executed** jq stage. Over 5,524 unique legs it gives BLOCK 5,039, DROP 179, REQUOTE 268, PASS 38. Live actions: steam blind 3,104, moved against 201, news hold 174, early 497, late window 199, in-play 675, live tight 60+ 95 (84 hits).
- `cla771_live_rules.py` is the **unexecuted** port. It contains `cla730_primary()` (R0–R5 on the submit book), `live_actions()` (L2, L2b, L3, L4), `evaluate_leg()`, and nine `__main__` self-checks taken from §7.

Deliberate differences between the two:
- The jq stage measures steam on the tracker, which is all history offers. The port measures L2 build-to-submit on books.
- The port acts on `L4_DEFER_EARLY`; the jq stage only flagged it, on 6 PASS legs.

Core logic:

```python
b = leg.submit_book                                   # L1: GET <= 60 s old, else REQUOTE
if min(2 * b.ask_c, b.ask_c + b.bid_c) < 2 * floor_c:  # R4 on the submit book, integer half-cents
    return "DROP_FLOOR_MID"
if build_m2 - submit_m2 >= 4: acts.append("L2_REQUOTE_MOVED_AGAINST")   # re-rank, no veto
if book_devig_move_pp >= 2.0: acts.append("L2B_HOLD_REQUOTE_BOOK_MOVE")  # lines/totals only
if news_in_flight and news_age_min < 20: acts.append("L3_HOLD_NEWS_IN_FLIGHT")
if lead_min > 360: acts.append("L4_DEFER_EARLY")
```

---

## 10. Promotion criteria and multiple testing

**Ledger** (`multiple_testing_ledger.jsonl`): 9 families, 77 cells.
- The best |z| is 4.17 (S771-1). Its clusters are degenerate, since nearly every leg hit, and 32/52 legs are one slate.
- Next is 2.53 (lead 0–20 min vs mid).
- Holm at 9 families needs |z| ≥ 2.77. Only S771-1 clears it, and its SE is unreliable.
- Nothing approaches forward t ≥ 3.0. No edge is claimed.

| Item | Forward shadow | Promote-eligible when (and Blaine says yes) |
|---|---|---|
| L1 submit-book R4 | 14 slates, every pool leg at build and submit | PASS legs within ±1.5 pp of `p_floor` pooled and per half; submit GET age ≤ 60 s on 100% of legs |
| L2 move → re-rank | 14 slates | Moved-against legs that pass R4 on the new book hit within ±2 pp of their new mid (n ≥ 100) |
| L2b book hold | From the first readable Odds API history | Held-then-re-quoted boosters at or above their re-quote mid; held legs that never re-priced logged as `BOOK_LAG`. A veto needs t ≥ 3.0 |
| L3 news hold | Ongoing | Zero 96c+ `*PROT` misses with news in flight unheld; hold cost ≤ 5% of PASS supply |
| L4 window | 14 slates | Deferred legs re-evaluated inside the window lose ≤ 10% of supply |
| L0 start | Every build | 0 legs placed with an unverified start; NHL tip delay audited on ≥ 10 games |
| R4A arm | 14 slates | R4A-only legs hit ≥ their ask − 1 pp on ≥ 150 unique legs, both halves. Then Blaine decides whether "probability floor" means the ask or the mid |
| S771-1 | 60 forward unique legs, not Dec 8 | Shadow until forward t ≥ 3.0 **and** Blaine changes the in-play rule. Kill if hit − ask ≤ +2 pp |
| S730-1 | — | Killed |

The holdout is untouched: no result for games on or after Dec 27 was opened.

---

## 11. Maya's red-team

- **Placement-book provenance.**
  - `a`/`b`/`qc` come from the CLA-557 → j650 → l765 lineage (receipt books). I did not re-derive them from `real_kalshi_combos.jsonl`.
  - If some "placement" books were captured seconds after the fill, they would favour R4-fail legs that had just re-priced.
  - `*PROT` legs have `TIGHT` books here although the tracker never quotes them. That is consistent with a receipt source, but it is not proven.
  - **Partly resolved in §14:** the book is the ticket record's build snapshot. On Dec 3–8 its build stamp comes before submit (median 46 min), so the feared after-the-fill bias is absent there. Dec 11–26 records carry no build stamp, so their capture time is unknown. They hold the legs the placer selected, which points to capture before the fill, but that is not proven.
- **Panels overlap.** `u771` and CLA-730's `placed_asof` are both December placements. The R4 comparison is the same legs measured two ways (tracker vs placement book), which is the point, but it is not an independent sample. The S730-1 kill uses truly independent tracker legs.
- **`p_floor` equals the mid** on a single book, so arms B and C are identical. The R4 "min" only matters when the floor quote differs from the paid ask (CLA-730's setting).
- **Walk-forward is thin.** 8 test dates; placement books exist on only 13 slates. ΔBrier SEs (1.1–1.8 ×10⁻⁴) are larger than every effect.
- **Steam window.** `m60` is the tracker mid 60 minutes before placement, at tracker cadence (91–137 min, CLA-668). A 1c "move" may straddle one quote. That is a reason the 1c/2c cells disagree.
- **Cluster counts are small** in the in-play cells (5–29 games) and the news cells (8–14 games).
- **S771-1** comes from post-hoc scanning. The Dec 8 cluster was non-tight and probably bought on a single live wave. Ex-Dec 8 it is 20 legs on 12 games.
- **NHL tip audit** is 2 games.
- **Odds API** history was not readable (zstd parquet), so L2b is spec only. Its 2 pp threshold is inherited from CLA-764, not fitted.
- **Supply table.** The unit key for `*PROT` strips trailing digits from the player segment. Player codes that end in digits are handled, but I did not audit every series. The unit cap is approximate.
- **Multiple testing.** 77 cells. Treat every |z| under 2.8 as a hypothesis.

---

## 12. Sora: exploration note

Proposed for `research/alpha_scanner/EXPLORATION_LOG.md`. Not written there, because this brief writes only its report folder.

- **The tracker is a scheduler, not a sensor.** Every "stale quote loses" cell in CLA-685/730 shrinks to zero on the book the placer actually saw. Testable: re-run CLA-692/694's floor cells on receipt books. Prediction: all within ±1.5 pp.
- **The in-play extreme tail-total NO lag (S771-1)** is the only live cell that is large and points the right way. Hypothesis for Maya: once fewer than X possessions or minutes remain, the Kalshi tail-NO ask lags the Poisson/normal survival probability. Test it on the ESPN tape against a hazard model, with no Kalshi results needed, on Dec 9–26 tape only.
- **Sharp-book lag on boosters is the untested gate.** The first job once the Odds API parquet is readable: for each pregame tail-total NO, compute minutes from a ≥ 2 pp consensus move to the Kalshi mid's catch-up. If the median is under one poll, L2b is redundant with L1.
- **Dead end:** live-input offsets as probability boosts. Steam, news and timing are all priced at placement on every panel tried (CLA-635 to 771).

---

## 13. Files

Pass 2b added `p8_placement_book_provenance.json` and the `x771b_*.jsonl` extracts (§14). It also added README §"Pass 2b" and ledger family F10.

All files are under `research/claude_architect/reports/CLA-771_scripts/`:
- `README.md`: inputs and programs, verbatim;
- `u771.jsonl`: unique placed-leg panel;
- `p1_steam_after_r4.json`, `p2_timing_news_live.json`, `p3_s7301_tracker_replication.json`, `p4_wf_brier_live_offsets.json`, `p5_rule_replay_placement_book.json`, `p6_dabble_mover_calibration.json`, `p7_rung_supply_placement_book.json`: result tables;
- `r771_shadow_replay.jsonl`, `r771_summary.json`: executed shadow stage;
- `multiple_testing_ledger.jsonl`: 10 families (F10 added in pass 2b);
- `cla771_live_rules.py`: Python port, unexecuted.

---

## 14. Pass 2b: where the "placement book" comes from, and the freshest-quote test

Re-run, December 28, 10:33 AM PT, worker 3. The first run's report (§1–§13) was complete. The runner had filed it as a lockout because of a number in its closing message. This pass checks §11's open provenance item instead of repeating §1–§13. Every number comes from inline `jq` (README §"Pass 2b").

I read `data/real_kalshi_combos.jsonl`, which is a JSONL file, not a database. I used only placed, non-paper rows with slate dates Dec 3–26. I extracted leg books and timestamps only: no `leg_grades`, and no record dated Dec 27 or later. 21 rows with a null slate date were excluded unread. Outcomes come from `u771`/`l765`, which end Dec 26.

### 14.1 Provenance — `p8_placement_book_provenance.json`

| Check | Result |
|---|---|
| Do `u771`/`l765` books `a`/`b` equal the ticket record's leg book? | Ask equal on **7,457 / 7,457** joinable legs, ask and bid on 6,663 (89%). Unmatched: 2,024 legs with a book but no ticket-record match (Dec 6–10, 14–15, 19–20, part of Dec 23–26) |
| Do the placer's `*_at_place` fields hold a fresh book? | 47 tickets, 1,409 legs (Dec 3–8): **identical to the build book on 1,409 / 1,409.** No ask moved, even 158 min after the build |
| Build-to-submit lag (`ts_pt − pool_built`), where stamped | 1,405 ticket-legs: p10 2.4 min, **median 46 min**, IQR 13–75, p90 95, max 158 |
| Tracker quote age on the same legs | Median **66 min** |
| `live_ask`/`live_bid` | Differ from the build book on 178 ticket-legs (110 unique), 143 of them within 1c. No timestamp. Mean mid shifts 0.08 pp |
| Dec 11–26 (4,364 of 5,524 `u771` legs) | No `pool_built` and no per-leg timestamp. With the unstamped Dec 6–10 slates, **book age is unknowable for 4,672 legs (85%)** |

**Read.**
- §4's "placement book" is the **build/selection book**: the quote on which `prewarm_pool.py`/the placer picked the leg. It is usually tens of minutes old at submit.
- The tracker is not an older quote than this book. They are two quotes of similar age.
- So CLA-730's −5.1 pp (R4 fail on the tracker quote) versus −0.2 pp (R4 fail on the build book) is a **definition difference**, not staleness.
  - On the build book, the placer only admitted legs with ask ≥ floor. There, "R4 fail" means ask at the floor with the bid 1–4c under (a width cell; §4.1 shows no width gradient).
  - On the tracker, "R4 fail" also catches legs whose second reading sits lower. That cell was a placed-leg post-hoc result (CLA-730) and is not re-testable here without more stamped slates.

### 14.2 Freshest-quote test (Dec 3–8, the only stamped slates)

Unique legs, pregame, build ask 80–99c, both quotes present: **535 legs, 110 games**, hitting 0.862. Mean build mid 0.869, tracker mid 0.868, ask 0.877. ΔBrier is the tracker mid minus the build mid, ×10⁻⁴, with game-clustered SE.

| Cell | n | Games | Hit | y − build mid (z) | ΔBrier (SE) |
|---|---:|---:|---:|---:|---:|
| All | 535 | 110 | 0.862 | −0.7 | −1.6 (1.9) |
| Build book age 0–15 min | 245 | 71 | 0.865 | +0.1 (0.06) | +0.3 (1.5) |
| 15–45 min | 138 | 77 | 0.862 | −1.1 (−0.33) | — |
| 45–90 min | 114 | 53 | 0.860 | −0.9 (−0.24) | — |
| 90+ min | 38 | 27 | 0.842 | −3.8 (−0.74) | — |
| Tracker fresher than build book | 109 | 60 | 0.789 | **−8.9 (−2.07)** | −6.5 (7.7) |
| … ex-NCAAB | 48 | 18 | 0.813 | −5.5 (−0.94) | — |
| Build book fresher | 426 | 110 | 0.880 | +1.4 (0.89) | −0.4 (1.3) |
| Quotes disagree by ≥ 1c | 68 | 52 | 0.824 | — | −12.8 (13.1) |

Brier scores: build mid 0.11732, tracker mid 0.11716, ask 0.11765.

**Read.**
- The two quotes agree on 467 of 535 legs, and the fresher one is not measurably better calibrated.
- Book age shows a weak, non-significant slope (+0.1 → −3.8 pp from under 15 min to over 90 min).
- The one |z| > 2 cell is 56% NCAAB, which R0 already excludes. Without NCAAB it is z −0.94.
- Ledger F10 has 13 cells, best |z| 2.07, under the Holm bar of about 2.8 for 10 families. **No gate.**
- On Dec 3–8, staleness up to about 90 minutes costs at most a few points and is not detectable at n ≈ 500.

### 14.3 What changes in the spec (Devon), and audits (Maya)

1. **L1 stays, re-labelled as a design rule.** Fetch a fresh orderbook GET ≤ 60 s before submit, and run R4/R3 on it. The rationale is now purely mechanical: price what you buy at the moment you buy it, and catch the 96c → 95c `*PROT` slip that R3 must see.
   - Historical evidence for any accuracy gain is **absent**, not "confirmed".
   - Promotion criterion unchanged (§10). Add: the forward shadow must log `book_fetched_at` per leg; without it, no L1 evidence counts.
2. **New pre-bet audit lint `AT_PLACE_IS_BUILD_COPY`.** It fires when a ticket's `*_at_place` books equal the build books on every leg and `ts_pt − pool_built > 120 s`. That is 47 / 47 stamped tickets in December.
   - Severity: audit WARN in shadow. The immutable snapshot is mislabelled: it claims an at-place book it did not fetch.
   - Proposal for Blaine (no code change made): the placer records `book_source ∈ {BUILD, SUBMIT_GET}` and `book_age_s` per leg.
3. **Schema additions** to `cla771.live_rules.v1`: `book_source`, `book_fetched_at`, `build_book_age_s_at_submit`. Ticket row: `max_build_book_age_s`, `n_legs_at_place_copied`.
4. **Post-mortem (L6).** A miss on a leg with `build_book_age_s_at_submit > 3600` and no submit GET gets the code `STALE_BUILD_BOOK`. It is an attribution tag only, not evidence (§14.2 is null).
5. **Interaction with steam, sharp books and news.**
   - The Odds API 5-minute feed and the news hold (L2b, L3) must be evaluated against the **submit** book, not the build book. Otherwise a 46-minute-old build book can "pass" R4 after a move that L2b would have held.
   - Order at submit: L1 GET → L2 (build vs submit move, now measured on two real books) → L2b → L3 → R4/R3 on the submit book.
   - Historical replays of L2 are impossible: build and "at-place" are the same book on every stamped leg.

Brief priorities:
- **Protected star floors:** the 44/44 96c+ `*PROT` record (§4.4) was measured on build books, so its true ask at submit is unknown. Hence L1 + R3 at submit.
- **Boosters:** this is where L2b gating against the submit book matters most.
- **Dabble 16:** unaffected; it already re-pulls mids (§4.9).
- **Combo multiplier:** unchanged.
- **Audit:** the new lint and fields above.

### 14.4 Sora note (proposed for `EXPLORATION_LOG.md`, not written there)

- **"Placement book" in several December reports is a build book.** Any CLA-557/650/765/771-lineage result labelled "at placement" should be read as "at build". Testable: re-check CLA-715/746 "as-of placement" joins against `pool_built` where stamped.
- **Book-age slope.** −3.8 pp at 90+ min (38 legs) is the right sign for staleness, but far too small a sample. Forward logging of `book_fetched_at` makes it testable within about 10 slates.
- **Dead end:** "freshest quote wins" as a selector. The two December quote sources are the same age class and agree on 87% of legs.

### 14.5 Maya: limits of this pass

- Three stamped slates (Dec 3, 4, 8), dominated by NBA/NHL player NO legs and NCAAB lines. Those are classes the standing orders mostly block, so §14.2 says little about compliant legs.
- The bid mismatch on 794 matched legs (11%) is unexplained. It may come from a `side_bid` vs `bid` convention on some NO legs. It does not touch the ask identity.
- `pool_built` is shared across waves, so `lag` is the build-to-submit time of the pool, not a per-leg re-fetch time. A leg could have been re-quoted between build and submit without a stamp. The `*_at_place` copies argue against that on the 47 tickets that have them.
- No holdout data were opened. No order, RFQ, production edit, daemon action or git command was made.

===== END PRIOR REPORT research/claude_architect/reports/cla-771_live_and_sharp_market_integration_follow_through_on_report_c.md =====

Deliverable: write the full report as report.md inside your outputs/<task>/ folder (plus any analyze.py / variant ledger you produce).

PERSONALITY: The Architect/Professor — methodical, deep, evidence-first; designs and verifies the research that improves the model.
MINDSET: WE hit the targets — 75%+ main-line accuracy, then near-perfect alt lines.
No "nobody can" talk; report measured progress toward the target plainly. All existing hard rules still apply.
