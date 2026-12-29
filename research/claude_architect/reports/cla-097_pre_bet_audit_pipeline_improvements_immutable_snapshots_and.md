# CLA-097 — Pre-Bet Audit Pipeline Improvements: immutable snapshots and standing-rule, sharp-consensus, injury and microstructure gates

- **Author:** Claude Architect (Worker 4), Sat Dec 26 2026, 7:13–7:52 PM PT. Research, specification and prototype only.
- **Not touched:** no SQLite database, WAL or SHM file; no production code; no daemon; no order, RFQ or API call; no git state. Files written: this report and `research/claude_architect/reports/CLA-097_scripts/` (prototype, extracts, programs).
- **Scope:** the six core sports only (NBA, NFL, NHL, NCAAB, NCAAF, MLB). Stakes are in dollars.
- **Labels:** **[M]** measured in this run · **[V]** read from a repo file in this run · **[C]** arithmetic on [M]/[V] numbers · **[P]** taken from another report, not re-run · **[H]** design choice or hypothesis that must pass §11 before it is trusted.
- **How numbers were produced:** `python3` and DuckDB are refused in this runner, so every [M] number is a single-line `jq` aggregation over JSON/JSONL files (programs in `CLA-097_scripts/README.md`). **The Python prototype was written but not executed.**

## 0. Read this first

1. **The 6:08 PM `kalshi_w3` result (0 of 73 allowed) was a field-plumbing failure, not a modelling failure.** The candidate file carried no model probability, no start time, no quote time and no live flag on any of the 73 legs. The same information was on disk: 25 of the 34 pregame legs had a production model row under the non-protected twin ticker, and the state tape had a fresh in-game row for all 11 games behind the 38 live legs (§2.2).
2. **This is the normal state of the checker, not a one-off.** Across all 86 provenance outputs (28,933 candidate rows), 41 of the 80 non-empty files allowed zero legs and all 19 non-empty Dabble files allowed zero. 55.5% of rows had no start time and 53.7% took their quote time from a file modification time. Every one of the 6,544 allowlisted rows had no book line and no no-vig market probability (§2.1).
3. **The number to floor on is the fresh mid, capped by the model: `p_audit = min(model probability, Kalshi mid)`.** On 31,103 graded tracker legs (943 games, 21 days) the mid was calibrated at every floor (within about 0.3pp), while the ask and the production `cal_p` both overstated by 1.3–2.4pp. Legs selected at `p_audit ≥ 0.90` hit 93.98% against 92.81% for legs selected on the ask and 92.23% on `cal_p` (§3.1–3.2). The result holds in each of three 7-day blocks (§3.5). Almost half the panel is NCAAB, which is banned on Kalshi tickets, so the sport rows matter: for NBA the same floor gives 93.34% against 91.85% on the ask and 93.07% on `cal_p`; for NHL 92.13% against 89.43% and 90.97% (§3.2). In NBA and NHL nearly all of the gain is from using the mid in place of the ask.
4. **When the model is above the market, the market is right, in every sport.** Legs where `cal_p` exceeded the mid by more than 2pp hit below the model number by 5.7pp in NBA (SE 1.8), 3.0pp in NHL (SE 1.8) and 9.8pp in NCAAB (SE 1.0), and within 1pp of the mid in all three. The existing 7pp disagreement block is pointed at a real defect but is too loose and two-sided. Capping to the mid fixes the number without removing the leg (§3.3).
5. **Refitting the ask does not help.** A walk-forward Platt recalibration and a walk-forward cell correction, each fitted only on earlier dates (7,072 test contracts, 39 dates), were no better than the raw ask on Brier score. Production `p_cal` was worse than the ask on the 2,703 contracts that had it (§3.4).
6. **A wide spread is the clearest microstructure flag.** At a spread of 5c or more, legs hit 4.6pp below their ask (SE 1.3, 1,408 legs) and 1.2pp above their mid. In NBA alone the shortfall against the ask is 10.6pp (SE 2.7, 400 legs, 76 games). The audit has no spread, quote-age or steam check today (§4.1, §2.3).
7. **The existing 4-pillar audit is the right base and has five blind spots.** It accepts any `p_cal` field as calibrated, takes the live flag from the leg, checks no YES-leg exposure cap, has no ticket-level Protected Picks field, and its sharp pillar is unverified on every leg because the cache directory does not exist. No receipt has been written to the default receipts directory (§2.3).
8. **The design is one shared leg contract, one snapshot, five gates and a deadline.** Every candidate leg carries a `prob` block (model, market, sharp and live numbers with sources and timestamps, `p_audit`, tier). The snapshot `prebet_snapshot_v2` extends the existing hash-chained receipt. Gates return PASS, FLAG, BLOCK or UNVERIFIED plus a repair action, so a blocked leg comes back as "swap" or "switch player", not as a stall (§5–§8).
9. **Speed.** The audit does no network calls. It returns inside a 2,000 ms deadline per ladder; anything unfinished is recorded as UNVERIFIED with code `DEADLINE` and placement proceeds. Today's benchmark is 2.1 s of audit and receipts inside a 6.8 s four-rung dry run [V] (§8).
10. **Not shown.** No sharp-book test on props, no in-game probability, no NFL or MLB legs in the scored panel, no quote-age resolution below about 45 minutes, and no protected-market quotes. §13 lists each gap.

## 1. Data and limits

| Source | Use | Size |
|---|---|---|
| `research/leg_provenance/*.json`, `rules.json`, `README.md`, `STATUS.md` | Output review | 86 outputs, Dec 9–26 |
| `research/forward_tracker/log.jsonl` + `results.jsonl` | Last pre-tip quote per leg (ask, bid, production `cal_p`) joined to settlement | 31,103 graded legs, 943 games, Dec 3–25 |
| `CLA-057_scripts/dataset_a_dedup.jsonl` | Settled contracts from placed tickets, for the walk-forward refit | 7,676 with an ask; 7,072 in test folds |
| `research/loss_autopsy/legs_all.jsonl` | Placed ticket-legs: unmodelled legs, PROT share | 8,440 ticket-legs, Dec 1–25 |
| `research/live_game/capture/2026-12-26.jsonl` | Game state at the 6:08 PM audit | 11 live games |
| `research/preflight/prebet_audit.py`, `research/live_snipe/preplacement_gate.py`, `fast_parlay_placer.py`, `FAST_PARLAY_PLACER.md` | Existing audit, receipts, placer | read, not run |
| CLA-053, CLA-054, CLA-090 reports | Injury, exposure and steam evidence | cited as [P] |

Limits that apply to every number below:

- The scored panel is the tracker's pool, not placed tickets. It holds standard markets only (no `*PROT` quotes), and NBA (14,341 legs, 109 games), NCAAB (14,626 legs, 735 games) and NHL (2,136 legs, 99 games) only. NCAAB is banned on Kalshi tickets, so pooled figures are context and the NBA and NHL rows are the ones that apply to Kalshi placement.
- CLA-090 found that the NBA `cal_p` sits close to the Kalshi price and looks anchored to it upstream [P]. Agreement between the NBA model and the market is therefore not independent confirmation of either.
- "Mid" and "ask" are the last tracker snapshot before the start time (median 54 minutes before). They stand in for placement-time quotes.
- Legs in one game are correlated. Standard errors are clustered by game (hit-rate gaps) or by date (Brier differences). Twenty-one December dates is a short window.
- Four probability sources were compared after looking at the data. The comparison has no fitted parameters, and §3.5 shows it by block, but it is exploratory until §11 is passed on fresh dates.
- The 6:08 PM candidate file is `/workspace/gb148_live_250/cands.json`, outside the repo. I read only what the provenance output recorded about it.

## 2. What the provenance outputs and the current audit show

### 2.1 All 86 outputs [M]

| | Files | Candidate rows | Allowed | Non-empty files with zero allowed |
|---|---:|---:|---:|---:|
| Kalshi | 63 | 28,301 | 6,544 (23.1%) | 22 |
| Dabble | 23 | 632 | 0 | 19 of 19 |
| All | 86 | 28,933 | 6,544 (22.6%) | 41 of 80 |

Rule incidences (a row can carry several): `QUOTE_OLD` 18,062 · `NO_CAL_USE` 12,087 · `RAW_P_CAL_NOT_CALIBRATED` 5,537 · `NO_MODEL_P` 2,709 · `GAME_STARTED_OR_IMMINENT` 2,124 · `NCAAB_GAME_OVER_HIGH_PRICE` 1,052 · `BOOK_LINE_OLD` 453 · `EXCLUDED_SERIES_COS037` 118 · `DABBLE_BLEND_CAL_NOT_LIVE` 112 · `NFL_PROPS_OFF` 20 · `NHL_NAME_COLLISION` 3.

Field coverage:

| Field | Missing or weak | Of |
|---|---:|---:|
| Start time (`NO_TIP_TS` warning) | 16,069 (55.5%) | 28,933 rows |
| Quote time taken from file mtime | 15,526 (53.7%) | 28,933 rows |
| Book-line timestamp on allowlisted rows | 6,544 (100%) | 6,544 |
| `market_novig_p` on allowlisted rows | 6,544 (100%) | 6,544 |
| `cal_source` on allowlisted rows | 4,495 (68.7%) | 6,544 |

Three readings:

- `STALE` sorts first as the primary code, and `QUOTE_OLD` is the largest count. Half the non-empty files are empty allowlists, so the output often says "requote" and nothing about leg quality.
- The checker passed legs that break a standing rule, because it does not test standing rules. In the six Dec 26 "selected" pools (9:15 AM–1:54 PM PT, 337 allowlisted rows), 79 were YES player props and none was a `*PROT` ticker. Those files do not record whether the placer swapped to the protected twin at placement.
- No sharp reference reaches the checker at all.

### 2.2 The 6:08 PM `kalshi_w3` file [M]

The output shows 73 candidates, 73 excluded as `UNMODELED / NO_MODEL_P`, 15 also `NFL_PROPS_OFF`, and both `NO_TIP_TS` and `QUOTE_TS_FROM_FILE_MTIME` on all 73. Series: 42 NBA protected props, 15 NFL protected props, 10 NHL totals, 4 NBA totals, 1 NFL total, 1 NCAAF total. Sides: 57 YES, 16 NO. Mean ask about 0.92.

I joined each leg to the forward tracker (after stripping `PROT` from the series) and to the state tape at 6:07–6:11 PM PT.

| Class at 6:08:55 PM PT | Legs | What was on disk | What the candidate file carried |
|---|---:|---|---|
| Pregame, model row found under the twin ticker (MEM @ LAC, start 7:30 PM) | 25 | `model_p` and `cal_p` (`alt_ladder_v1.leg_prob`, model `nba-p0-cv-selected`), mean `cal_p` 0.870 vs candidate ask 0.888 | nothing |
| Pregame, no model row (4 PRA props, 1 other prop, 1 NBA total, 3 NHL totals starting 7:00 PM) | 9 | Start time | nothing |
| Live: DET @ CHI (8), PHX @ DAL (6), TOR @ ORL (1), WSH @ MIN NFL (16), seven NHL games (7) | 38 | A state row for all 11 games inside 2 minutes of the audit: period, clock, score. For 9 of these legs, also a pregame model row (now void) | nothing, including no live flag |
| Start time not found in tracker or tape (NCAAF total) | 1 | – | nothing |

So 72 of 73 start times, 25 of 34 pregame model probabilities and 38 of 38 live states were recoverable from files the pipeline already writes.

Two details matter for the design:

- The 9 live legs with a pregame model row show why a pregame number must be voided in play. At 4:13 PM their `cal_p` averaged 0.79 (DET @ CHI) and 0.86 (PHX @ DAL) against tracker asks of 0.80 and 0.87. At 6:08 PM, in the second quarter, the candidate asks in those two games averaged 0.96 and 0.95 (all legs in each game).
- The tracker rows behind the 25 pregame matches were between 61 minutes and 8 hours 56 minutes old. The candidate ask (protected market) was 2c or more above the tracker's ask (standard twin) on 7 of the 25 and below it on none; part of that difference can be the price of protection. A twin lookup supplies the model number; it does not supply a fresh quote.

### 2.3 The existing 4-pillar audit [V]

`research/preflight/prebet_audit.py` (PFC-2, file time 5:47 PM PT Dec 26, `AUDIT_VERSION = pfc2_prebet_audit_v1`) is called through thin wrappers at `preplacement_gate.py:4045-4060` and from `fast_parlay_placer.py:449-475` with `sharp_mode="offline"`. It already has the right skeleton: four pillars, PASS/FLAG/BLOCK/UNVERIFIED, a content-addressed read-only snapshot and an append-only hash chain (`write_receipt`, lines 1452–1497).

| Pillar | Checks today | Gap |
|---|---|---|
| 1 Standing rules | Core six sports; no NCAAB on Kalshi; `*PROT` on YES player props; Dabble exactly 16 | No ticket-level Protected Picks field. No exposure caps. No safer-rung rule. No stake in dollars |
| 2 Probability and sharp | `calibrated_p` takes the first of `p_cal`, `cal_p`, `model_p_cal`, … as calibrated (lines 293–323); price-proxy detection; block when calibrated minus sharp exceeds 7pp | Accepts a raw `cal_p` that the provenance checker labels `RAW_P_CAL_NOT_CALIBRATED`. Floors on the wrong number (§3). Sharp is UNVERIFIED unless a cache or lookup is supplied: `research/preflight/sharp_cache/` does not exist |
| 3 Availability and context | Injury report age ≤ 90 min; own-player Out (BLOCK) or Questionable (FLAG); started or closed markets; NHL goalies | `live` comes from the leg's own flag (line 1187). No state freshness for live legs. No teammate cascade. No check that the model predates the injury report |
| 4 Microstructure and portfolio | Duplicate NO legs across tickets; cross-ticket contradictions; 99c/100c maker check; RFQ quote log | No quote age, spread or steam check. No YES-leg or family exposure |

`research/preflight/receipts/` did not exist at 7:21 PM PT, so no receipt has been written to the default location. The placer's dry runs write to a temporary directory [V].

## 3. Evidence for the probability design [M]

### 3.1 Which number is calibrated

31,103 graded legs with an ask, a bid and a production `cal_p` at the last pre-start snapshot. 943 games, 21 days (Dec 3–25). Gap is hit rate minus mean probability; SE is game-clustered.

| Source | Mean p | Hit | Gap | SE | Brier |
|---|---:|---:|---:|---:|---:|
| Ask | 0.8428 | 0.8329 | −0.99pp | 0.31 | 0.1282 |
| Mid | 0.8280 | 0.8329 | +0.49pp | 0.30 | 0.1269 |
| Production `cal_p` | 0.8433 | 0.8329 | −1.04pp | 0.31 | 0.1323 |
| `min(mid, cal_p)` | 0.8157 | 0.8329 | +1.73pp | 0.31 | 0.1282 |

Date-clustered Brier differences against the mid (21 dates): `cal_p` +0.00535 (SE 0.00065); ask +0.00129 (SE 0.00055); `min` +0.00130 (SE 0.00025). The mid is the best single number over the whole panel. The minimum is biased low by construction, which costs Brier overall and is what a floor wants.

### 3.2 What a floor selects

A floor selects legs, so the relevant question is the hit rate of the set each number admits.

| Floor | Selected on | Legs | Hit | Mean p of the selector | Gap | SE |
|---|---|---:|---:|---:|---:|---:|
| 0.85 | Ask | 17,570 | 90.75% | 0.9218 | −1.43pp | 0.30 |
| | Mid | 15,984 | 91.75% | 0.9144 | +0.31pp | 0.29 |
| | `cal_p` | 15,301 | 90.55% | 0.9211 | −1.56pp | 0.34 |
| | `min(mid, cal_p)` | 13,723 | **92.04%** | 0.9114 | +0.90pp | 0.29 |
| 0.90 | Ask | 12,162 | 92.81% | 0.9445 | −1.65pp | 0.32 |
| | Mid | 10,092 | 93.89% | 0.9379 | +0.10pp | 0.30 |
| | `cal_p` | 10,385 | 92.23% | 0.9420 | −1.97pp | 0.39 |
| | `min(mid, cal_p)` | 8,476 | **93.98%** | 0.9340 | +0.59pp | 0.32 |
| 0.93 | Ask | 8,380 | 94.03% | 0.9600 | −1.97pp | 0.36 |
| | Mid | 5,497 | 95.54% | 0.9570 | −0.15pp | 0.33 |
| | `cal_p` | 5,343 | 94.24% | 0.9659 | −2.35pp | 0.44 |
| | `min(mid, cal_p)` | 3,834 | **95.77%** | 0.9570 | +0.07pp | 0.36 |

- Flooring on the ask or on `cal_p` admits a set that hits 1.4–2.4pp below the number used.
- Flooring on the mid admits a calibrated set.
- Flooring on the minimum admits the highest-hitting set at every floor and never overstates. It keeps 70% of the ask-selected legs at 0.90 and 46% at 0.93. Most of the lift over the ask comes from the mid; the model cap adds 0.1–0.3pp.

By sport (legs, hit rate, gap to the selecting number with its SE):

| Sport, floor | Ask | Mid | `cal_p` | `min(mid, cal_p)` |
|---|---|---|---|---|
| NBA 0.85 | 7,177 · 89.75% · −1.23 (0.42) | 6,436 · 91.17% · +0.62 (0.37) | 6,647 · 90.58% · −0.33 (0.40) | 6,336 · 91.30% · +0.75 (0.37) |
| NBA 0.90 | 4,356 · 91.85% · −1.65 (0.56) | 3,494 · 93.30% · +0.11 (0.46) | 3,738 · 93.07% · −0.45 (0.46) | 3,439 · 93.34% · +0.15 (0.46) |
| NBA 0.93 | 2,549 · 92.78% · −2.52 (0.74) | 1,626 · 94.53% · −0.65 (0.59) | 2,025 · 94.47% · −0.79 (0.57) | 1,609 · 94.53% · −0.62 (0.60) |
| NHL 0.85 | 1,106 · 88.07% · −2.25 (1.19) | 968 · 89.67% · −0.11 (1.25) | 1,130 · 88.94% · −1.42 (1.17) | 962 · 89.60% · −0.18 (1.26) |
| NHL 0.90 | 634 · 89.43% · −3.31 (1.34) | 474 · 92.19% · +0.01 (1.39) | 631 · 90.97% · −1.61 (1.30) | 470 · 92.13% · −0.05 (1.40) |
| NHL 0.93 | 318 · 88.05% · −6.49 (1.90) | 122 · 94.26% · +0.03 (2.11) | 258 · 91.47% · −2.70 (1.81) | 121 · 94.21% · +0.01 (2.13) |
| NCAAB 0.85 | 9,287 · 91.85% · −1.49 (0.44) | 8,580 · 92.41% · +0.13 (0.43) | 7,524 · 90.76% · −2.67 (0.56) | 6,425 · 93.12% · +1.20 (0.48) |
| NCAAB 0.90 | 7,172 · 93.68% · −1.50 (0.42) | 6,124 · 94.35% · +0.10 (0.41) | 6,016 · 91.84% · −2.96 (0.58) | 4,567 · 94.66% · +0.98 (0.45) |
| NCAAB 0.93 | 5,513 · 94.96% · −1.45 (0.42) | 3,749 · 96.03% · +0.06 (0.41) | 3,060 · 94.31% · −3.35 (0.65) | 2,104 · 96.82% · +0.61 (0.45) |

- Flooring on the ask overstates in every sport, and most at the top: −2.5pp for NBA and −6.5pp for NHL at 0.93.
- The mid is within one standard error of calibrated in every row. NBA at 0.93 is the weakest (−0.65pp, SE 0.59).
- The model cap earns its place in NCAAB (+0.3 to +0.8pp of hit rate over the mid alone). In NBA and NHL it changes almost nothing, which is consistent with the NBA number being tied to the price. It is kept as a safeguard for the cases in §3.3, not as a source of lift.

Illustration [C]: 25 independent legs at the 0.90 floor survive with probability 0.9281²⁵ = 15.5% when selected on the ask and 0.9398²⁵ = 21.2% when selected on `p_audit`. Real tickets are correlated and the safer set pays a lower multiple, so this is a survival figure, not an expected-value claim.

### 3.3 Model against market

`d = cal_p − mid` at the last pre-start snapshot.

| Condition | Legs | Hit | Model says | Hit − model (SE) | Mid says | Hit − mid (SE) |
|---|---:|---:|---:|---:|---:|---:|
| Model above mid by > 2pp | 8,399 | 75.5% | 0.839 | −8.4pp (0.8) | 0.749 | +0.6pp (0.8) |
| by > 4pp | 5,303 | 72.0% | 0.842 | −12.2pp (1.1) | 0.716 | +0.4pp (1.1) |
| by > 7pp | 3,529 | 67.2% | 0.835 | −16.3pp (1.5) | 0.672 | 0.0pp (1.4) |
| Model below mid by > 2pp | 4,742 | 89.5% | 0.814 | +8.1pp (0.7) | 0.888 | +0.7pp (0.7) |
| by > 7pp | 2,025 | 90.0% | 0.779 | +12.1pp (0.9) | 0.898 | +0.3pp (0.9) |

In both directions the outcome follows the mid. The pooled rows are mostly NCAAB, so by sport:

| Sport, condition | Legs (games) | Hit | Hit − model (SE) | Hit − mid (SE) |
|---|---:|---:|---:|---:|
| NBA, model above mid by > 2pp | 1,342 (107) | 70.1% | −5.7pp (1.8) | +0.5pp (1.4) |
| NBA, by > 4pp | 379 (68) | 60.4% | −16.9pp (3.6) | −1.6pp (2.7) |
| NHL, by > 2pp | 911 (99) | 77.4% | −3.0pp (1.8) | +0.9pp (1.7) |
| NHL, by > 4pp | 203 (78) | 63.5% | −11.3pp (3.7) | −3.5pp (3.5) |
| NCAAB, by > 2pp | 6,146 (723) | 76.4% | −9.8pp (1.0) | +0.6pp (1.0) |
| NCAAB, by > 4pp | 4,721 (671) | 73.3% | −11.9pp (1.2) | +0.7pp (1.2) |

A model number above the market is the dangerous direction for a floor. How often it happens differs by sport: `|d| > 7pp` on 1.5% of NBA legs, 1.6% of NHL legs and 36.3% of NCAAB legs; `|d| > 2pp` on 10.0%, 43.9% and 73.7%. (CLA-090 counted no NBA leg beyond 7pp after dropping quotes with a spread over 5c; the 1.5% here includes them.)

### 3.4 Walk-forward refit of the ask

Settled contracts from placed tickets (`dataset_a_dedup.jsonl`). For each test date the fit used only earlier dates, with at least 500 training rows. Test set: 7,072 contracts, 39 dates, Nov 3–Dec 25.

| Probability | Mean p | Hit | Brier | Log loss | Brier − ask (date-clustered SE) |
|---|---:|---:|---:|---:|---:|
| Ask | 0.8572 | 0.8522 | 0.1179 | 0.3895 | – |
| Platt on the ask, `sigmoid(a + b·logit(ask))` | 0.8583 | 0.8522 | 0.1180 | 0.3897 | +0.00006 (0.00006) |
| Cell correction, ask + n/(n+100) × (cell hit − cell ask), cell = sport × PROT × side × band | 0.8592 | 0.8522 | 0.1183 | 0.3908 | +0.00036 (0.00017) |
| Production `p_cal` (2,703 contracts, 15 dates; ask Brier 0.1202 on the same rows) | 0.8513 | 0.8516 | 0.1226 | 0.4102 | +0.00241 (0.00137) |

The last Platt fit was `a = 0.037, b = 0.952`, close to the identity. Reliability of the ask by band: under 0.80, 69.8% vs 0.700 (n 1,233); 0.80–0.85, 79.6% vs 0.822 (n 1,092); 0.85–0.90, 87.9% vs 0.872 (n 1,915); 0.90–0.95, 91.1% vs 0.921 (n 2,256); 0.95 and over, 96.7% vs 0.964 (n 576). This file has no bid, so the mid could not be tested on placed contracts.

Conclusion: do not add a fitted calibrator to the audit. The fresh two-sided quote already is the calibrated source, and the model's role is a cap.

### 3.5 Stability by block

| Block | Days | Ask ≥ 0.90: hit, gap | Mid ≥ 0.90: hit, gap | `cal_p` ≥ 0.90: hit, gap | `p_audit` ≥ 0.90: legs, hit, gap | Model above mid > 7pp: hit − model |
|---|---:|---|---|---|---|---:|
| Dec 3–9 | 7 | 92.72%, −1.74pp | 93.48%, −0.19pp | 92.15%, −1.87pp | 2,565, 93.41%, +0.20pp | −17.4pp |
| Dec 10–16 | 7 | 92.80%, −1.59pp | 94.30%, +0.48pp | 92.11%, −2.14pp | 2,735, 94.55%, +1.11pp | −17.7pp |
| Dec 17–25 | 7 | 92.88%, −1.61pp | 93.87%, +0.02pp | 92.40%, −1.91pp | 3,176, 93.95%, +0.45pp | −14.1pp |

The ordering is the same in every block: `p_audit` at or above mid, both above ask, ask above `cal_p`.

### 3.6 Placed legs with no model

Unique placed legs with an ask (`legs_all.jsonl`, descriptive, no standard errors computed):

| Probability source on the ledger | Legs | Dates | Hit | Mean ask | Hit − ask |
|---|---:|---:|---:|---:|---:|
| Model | 2,901 | 12 | 86.3% | 0.866 | −0.3pp |
| No model, other | 1,457 | 6 | 85.1% | 0.865 | −1.4pp |
| `market_fallback` | 214 | 2 | 90.2% | 0.907 | −0.5pp |
| `live_ingame` | 54 | 1 | 94.4% | 0.908 | +3.7pp |

Unmodelled legs ran about 1pp further under their ask than modelled legs. That is the size of a half-spread, so it does not show that market-only legs are mispriced. It does not show they are safe either: one date of live legs is not evidence.

## 4. Evidence for the other gates

### 4.1 Spread [M]

Graded tracker legs with ask in [0.80, 0.97):

| Spread | Legs | Games | Hit | Mean ask | Hit − ask (SE) | Hit − mid (SE) |
|---|---:|---:|---:|---:|---:|---:|
| 1c | 7,241 | 806 | 87.38% | 0.8783 | −0.45pp (0.44) | +0.05pp (0.44) |
| 2c | 5,493 | 839 | 87.98% | 0.8896 | −0.97pp (0.49) | +0.03pp (0.49) |
| 3–4c | 3,901 | 762 | 88.05% | 0.8944 | −1.38pp (0.63) | +0.26pp (0.63) |
| 5c or more | 1,408 | 400 | 84.87% | 0.8946 | −4.59pp (1.30) | +1.18pp (1.15) |

The shortfall against the ask is about half the spread up to 4c. Using the mid removes it. At 5c or more the sports differ: NBA 400 legs (76 games) hit 77.5% against a 0.881 ask (−10.6pp, SE 2.7) and a 0.793 mid (−1.8pp, SE 1.8); NCAAB 986 legs hit 88.1% against 0.900 (−1.9pp, SE 1.4); NHL has only 22 such legs. NBA at 3–4c: −1.8pp against the ask (SE 1.1, 1,329 legs). A 5c spread marks a thin market where the ask is not a usable probability, so §7 returns BLOCK with a swap at 5c and FLAG at 3–4c. Existing limits are 0.04 in the gate's out-of-sample tier and 0.08 in the fast placer [V].

### 4.2 Quote age [M]

Change in the ask between a leg's last two pre-start tracker quotes, by the time between them (28,077 legs with two or more quotes):

| Gap between quotes | Legs | Mean absolute move | Moved ≥ 2c | Moved ≥ 5c | Fell ≥ 2c |
|---|---:|---:|---:|---:|---:|
| 21–45 min | 24 | 0.8c | 12.5% | 0.0% | 8.3% |
| 46–75 min | 16,561 | 1.1c | 18.7% | 2.0% | 10.5% |
| 76–150 min | 4,766 | 1.0c | 16.6% | 1.5% | 9.9% |
| 151–360 min | 4,767 | 1.0c | 15.4% | 1.3% | 7.7% |
| Over 360 min | 1,959 | 1.5c | 29.9% | 6.0% | 23.7% |

The tracker samples about hourly (median 65 minutes), so nothing here resolves a 30-minute limit. What it shows: an hour-old quote is off by 2c or more about one time in five and has fallen 2c or more one time in ten. Legs whose last quote was more than six hours before the start hit 3.5pp under that ask (SE 1.2; 1,137 legs with ask 0.80–0.97). Since a full concurrent refresh of 122 markets takes 4.6 s [V], the audit has no reason to accept a quote older than two minutes.

### 4.3 Steam [P, CLA-090]

Legs whose Kalshi mid fell 2c or more between first and last pregame quote hit 4.0pp below the first price (SE 1.5, 2,024 test legs); 4.9pp in the 0.80–0.95 band. For NBA the production model moves with the market, so a fresh number is fine and a frozen one is not. A one-step fall of 2c costs 1.4pp (SE 1.8) and needs confirmation. CLA-090 sets FLAG at 2pp against and BLOCK at 4pp (book consensus) or 5c (confirmed Kalshi mid). §7 adopts those values unchanged.

### 4.4 Sharp consensus

- State today [V][M]: the audit is called offline, the cache directory is absent, and 6,544 of 6,544 allowlisted provenance rows have no book line. The sharp check therefore returns UNVERIFIED on every leg.
- Stand-in evidence [M]: §3.3. With the Kalshi mid as the consensus, the 7pp cap is far too loose for a floor (legs 2pp over already hit 8.4pp under the model number) and it should be one-sided.
- External books [P, CLA-090]: multi-book moves passed through to MLB outcomes one for one (3.5pp, SE 0.8, 3,386 games). NCAAB legs with a DraftKings move of 2pp against hit 1.7pp below their first Kalshi mid (SE 1.5). No prop-level sharp test exists yet.

### 4.5 Injury cascade [P, CLA-053]

On 12,637 graded pregame NBA legs: one or more unresolved 20-minute players in the game changed the mean by −0.6pp (SE 1.2) on NO legs and +0.2pp (SE 1.5) on YES legs, but per-game excess miss rate had an SD of 5.6pp against 4.1pp. NO legs on players with a last-10 minutes SD of 5.7 or more hit 3.5pp under their ask (SE 1.0, 985 legs). Of 153 YES misses at ask 0.85–0.97, 15 (9.8%) came with under half the projected minutes, which is the share Protected Picks can void. So the cascade gate is a variance and staleness rule: it records who is unresolved, checks the model was generated after the report it should reflect, and caps exposure to unresolved games on long tickets.

### 4.6 Standing-rule compliance in the record [M]

- **`*PROT` on YES player props.** Placed ticket-legs: 0 of 1,353 on Dec 1–18; 698 of 775 (90.1%) on Dec 21; 63 of 85 on Dec 22; 221 of 382 (57.9%) on Dec 25. The Dec 25 count is not split around the 4:50 PM directive. Dec 26 pools: §2.1.
- **Dabble exactly 16.** Of 52 December slip files with legs, 51 have 16 legs and one has 8 (`2026-12-17_dabble_nbaalt_1419`, an alternate file with no `size`). No quote timestamp on any leg of the 39 files before Dec 25; present on all 13 from Dec 25.
- **Core sports.** Placed ledger: NBA, NHL, NCAAB, NFL only. Dabble slips: NBA, NHL, NFL only.
- **Exposure [P, CLA-054].** 134 missed legs that sat on three or more tickets produced 586 of 1,174 ticket-leg misses. In 83 families placed at two or more rungs, 18 of the 21 tighter-rung misses happened while the safest rung of the same family won.

## 5. The leg probability contract

Every candidate leg, at pool build time and again at audit time, carries one `prob` block. One shared function builds it for the provenance checker, the audit and the placer [H].

| Field | Definition | Source |
|---|---|---|
| `tip_ts`, `tip_source` | Scheduled start, UTC. Source is one of `market`, `scoreboard`, `tracker`, `slip` | Market GET the placer already does; ESPN scoreboard; never a file mtime |
| `quote_ts`, `quote_source`, `quote_age_s` | Time the bid and ask were read. Source `leg` only | Market GET |
| `ask`, `bid`, `mid`, `spread` | Side prices in dollars per contract; `mid = (ask + bid)/2` | Market GET. Dabble: no-vig of the two prices, `spread` = overround |
| `live_ingame` | **Derived**: `tip_ts ≤ now` or scoreboard status `in`. A leg-supplied flag can only set it true | State tape |
| `live_state` | `{status, period, sec_remaining, home_score, away_score, state_ts, last_play_age_s}` | `research/live_game/capture/<date>.jsonl` |
| `p_model_raw`, `p_model_cal`, `cal_source`, `model_version`, `model_generated_ts`, `model_via_twin` | Model numbers with the named calibrator. For a `*PROT` leg with none on the leg, look up the base-series twin | Forecast files, tracker |
| `cal_certified` | True only if the segment is in `rules.json → calibrated_segments` and `cal_source` is not `raw`. Empty list today | `rules.json` |
| `p_sharp_novig`, `sharp_books`, `sharp_ts` | Median no-vig probability at the leg's rung from the sharp cache | CLA-090 scanner output |
| `p_live`, `live_rule_id` | Only from a rule cleared under `LIVE_LEG_STATUS.md`. None today | `research/live_game/live_p/` |
| `model_minus_mid` | `p_model − mid` | computed |
| `p_audit`, `p_audit_source`, `p_tier` | See below | computed |

**The `p_audit` rule.**

```
pregame, model present:   p_audit = min(p_model_cal or p_model_raw, mid)      tier A if cal_certified else B
pregame, no model:        p_audit = mid                                       tier C  (source "market_mid")
live, cleared live rule:  p_audit = min(p_live, mid)                          tier L1
live, no cleared rule:    p_audit = mid                                       tier L0 (source "live_market_mid")
no fresh two-sided quote: p_audit = null                                      tier U
```

- Floors, ranking and the joint probability read `p_audit` and nothing else. The ask is a price, and it is recorded as one.
- A pregame model number is void once `live_ingame` is true. It stays in the record as `p_model_raw` for the audit trail.
- Tier C and L0 numbers are market numbers and are labelled as such. They never count as a model, so the `UNMODELED` label and both standing policies (`LIVE_LEG_STATUS.md`, the `calibrated_segments` admission rule) are unchanged. What changes is that the record now holds a number that §3 shows is calibrated, instead of nothing.
- Whether tier B, C or L0 legs may be placed is an owner decision (§13). The evidence in §3 supports ranking and flooring them on `p_audit` if they are placed.

## 6. Immutable snapshot `prebet_snapshot_v2`

It extends `prebet_audit_receipt_v1` and keeps its write path: canonical JSON, SHA-256 content address, mode 0444, append-only hash chain. New or changed fields only (values are examples):

```json
{
  "schema": "prebet_snapshot_v2",
  "stage": "pre_bet | pre_fill | shadow",
  "ticket_id": "D27_250X", "venue": "kalshi", "slate_date": "2026-12-27",
  "audited_at_utc": "…", "deadline_ms": 2000, "legs_timed_out": 0,
  "stake_usd": 1.00, "max_loss_usd": 1.00, "posted_multiple": 250.0,
  "protected_picks_enabled": true, "protected_picks_evidence": "rules_secondary: designated as protected",
  "floor": 0.90, "joint_p_audit_independent": 0.0041, "fair_multiple_ask": 243.9,
  "exposure_after_usd": {"slate": 14.00, "max_leg": 2.00, "max_family": 2.00, "max_game": 6.00},
  "verdict": "PLACE | PLACE_WITH_FLAGS | PLACE_AFTER_SWAPS | REPAIR_STANDING_RULE",
  "ticket_checks": [{"gate": "G1", "code": "…", "status": "…", "detail": "…", "repair": "…"}],
  "legs": [{
    "leg_index": 0, "status": "FLAG", "action": "KEEP | swap | swap_to_prot_twin | switch_player | requote | drop",
    "prob": { "…the §5 block, complete…" },
    "exposure": {"tickets_on_leg_wave": 1, "tickets_on_family_slate": 1, "usd_on_leg_slate": 1.00,
                 "safer_rung_at_cap": false},
    "injury": {"status": null, "report_ts": "…", "report_source": "…", "report_sha256": "…",
               "unresolved_20min_in_game": 1, "team_status_changed_since_model": false},
    "checks": [{"gate": "G5", "code": "SPREAD_GE_3C", "status": "FLAG", "detail": "0.03", "repair": null}]
  }],
  "inputs": {"rules_version": "2026-12-09.2", "thresholds": {"…": "…"},
             "sources": [{"name": "state_tape", "path": "…", "sha256": "…", "as_of": "…"}]},
  "content_sha256": "…", "prev_receipt_sha256": "…", "chain_sha256": "…"
}
```

Rules for immutability:

1. The hash is computed before any write call to the venue and is copied onto the fill row as `prebet_snapshot_sha256`. The file write may complete in a background thread; the hash on the fill row proves the order.
2. A requote or repair makes a new snapshot with `supersedes: <content_sha256>`. Nothing is edited in place.
3. Every input file that fed a check is listed with its own SHA-256 and as-of time, so a later grader can prove what was knowable.
4. `elapsed_ms` stays outside the hash, as `elapsed_s` does in v1.

## 7. Gates

Status values and the "audit never delays placement" rule are unchanged. Each BLOCK carries a repair action.

**G1 Standing rules** (deterministic; the only gate whose BLOCK refuses a rung, as today)

| Code | Rule | Repair |
|---|---|---|
| `NON_CORE_SPORT` | Sport not in the six. Soccer, tennis, UFC and anything else is dropped | drop |
| `PROTECTED_PICKS_OFF` | Kalshi ticket must record `protected_picks_enabled = true` with evidence | enable |
| `YES_PROP_NOT_PROT` | Every YES player prop is a `*PROT` market | swap to the PROT twin; if none is listed, switch player |
| `DABBLE_NOT_16` | Dabble slip has exactly 16 legs | replace from the pool; never drop; no slip if the pool cannot reach 16 |
| `LEG_AT_EXPOSURE_CAP` | Existing gate limits [V]: 1 ticket per leg by default, 2 for a lock leg (model p ≥ 0.95, Dec 22), hard cap 2 per wave; a NO leg on at most 1 ticket per slate (BP-87). At $1.00 per ticket that is $1.00–$2.00 per leg [C]. Proposed: the lock test reads `p_audit` [H]. The prototype applies only the hard cap | switch player |
| `SAFER_RUNG_AT_CAP_TIGHTER_RUNG_USED` | A safer rung of the same family (player, base series, side) is at its cap and this ticket holds a tighter rung. Safer means lower N for YES on N+, higher N for NO | switch player; never the tighter rung |
| `STAKE_OVER_CAP` | `stake_usd` above the ticket cap (`DEFAULT_MAX_STAKE = $1.00` unless the owner set another) | reduce stake |

The safer-rung rule is taken from this brief; a search of `BLAINE_STANDING_ORDERS.md` and the gate did not find it written down [V].

**G2 Probability**

| Code | Threshold | Status |
|---|---|---|
| `NO_P_AUDIT` | No fresh two-sided quote | BLOCK, requote or swap |
| `BELOW_FLOOR` | `p_audit < floor` (the ticket's existing floor, applied to `p_audit`) | BLOCK, swap |
| `MODEL_OVER_MARKET` | `model_minus_mid > 0.02` | FLAG |
| `MODEL_OVER_MARKET_CAPPED` | `model_minus_mid > 0.07` | FLAG; `p_audit` is already the mid |
| `NO_MODEL_MARKET_ONLY` | Tier C or L0 | FLAG; label `UNMODELED` kept |

**G3 Sharp consensus** (one-sided: only a sharp number below ours matters)

| Code | Threshold | Status |
|---|---|---|
| `SHARP_UNAVAILABLE` | No `p_sharp_novig` on the leg | UNVERIFIED |
| `SHARP_AGAINST_2PP` | `p_audit − p_sharp_novig > 0.02` | FLAG |
| `SHARP_AGAINST_4PP` | `> 0.04`, sharp quote ≤ 30 min old, at least 3 book families | BLOCK, swap |

**G4 Injury cascade**

| Code | Rule | Status |
|---|---|---|
| `PLAYER_OUT` / `PLAYER_UNRESOLVED` | Own status (existing) | BLOCK / FLAG |
| `INJURY_REPORT_STALE`, `INJURY_TS_MISSING` | Report older than 90 min; no timestamp | FLAG / UNVERIFIED |
| `MODEL_PREDATES_TEAM_NEWS` | A 20-minute teammate or opponent changed status after `model_generated_ts` | FLAG; rerun the model or let the mid stand as `p_audit` |
| `UNRESOLVED_GAME_CONCENTRATION` | More than 25% of a ticket's legs sit in games with one or more unresolved 20-minute players, on tickets of 10 legs or more | FLAG [H] |
| `NO_LEG_MINUTES_VOLATILE` | NO leg, last-10 minutes SD ≥ 5.7 | FLAG; BLOCK only after §11 |

**G5 Microstructure**

| Code | Threshold | Status |
|---|---|---|
| `QUOTE_TS_MISSING` | Quote time absent or from a file time | UNVERIFIED, requote |
| `QUOTE_STALE` / `QUOTE_STALE_HARD` | Quote older than 120 s / 1,800 s | FLAG / BLOCK, requote |
| `SPREAD_GE_3C` / `SPREAD_GE_5C` | Spread ≥ 0.03 / ≥ 0.05 | FLAG / BLOCK, swap |
| `STEAM_AGAINST_2C` / `STEAM_AGAINST_5C` | Mid fell ≥ 0.02 since the leg was selected / ≥ 0.05 and seen on two snapshots | FLAG / BLOCK, swap |
| `TIP_TS_MISSING`, `TIP_IMMINENT` | No start time; start inside 8 minutes on a pregame leg | UNVERIFIED / FLAG |
| `LIVE_STATE_STALE` | Live leg with no game state inside 90 s | BLOCK, requote state |
| `MAKER_SCARE_OFF_99C_100C` | Existing check | unchanged |

## 8. Verdict protocol: a filter and a record, never a stall

| Step | Budget | What happens |
|---|---:|---|
| 0. Warm context once per wave | off the clock | Twin model lookup, injury index, state-tape tail and wave exposure index held in memory. Rebuilt on a timer, not on the placement path |
| 1. Concurrent refresh | 4.6 s for 122 markets today [V] | The placer's existing fetch. Supplies `ask`, `bid`, `quote_ts`, market status and `tip_ts` |
| 2. Build `prob` blocks, run G1–G5 | target 150 ms per ticket [H]; deadline 2,000 ms per ladder | No network, no disk beyond the warm context |
| 3. Apply repairs in memory | at most 2 passes | Swap to PROT twin, switch player, replace to 16. Same pattern as the `duplicated_legs` retry |
| 4. Hash, hand the verdict to the placer, write the file behind | under 10 ms for the hash | Placement starts immediately |

- At the deadline the audit returns what it has. Unfinished legs get `DEADLINE` (UNVERIFIED) and the snapshot records `legs_timed_out`. Placement is not held.
- Only G1 BLOCKs refuse a rung, which is the current behaviour of the placer [V]. After two repair passes the placer places the largest ticket that passes G1 (Kalshi) or no slip (Dabble below 16), and says so in the summary.
- G2–G5 BLOCKs are advisory in shadow and warn modes. In enforce mode they trigger a swap, never a wait.
- Reference point [V]: the Dec 26 6:50 PM dry run spent 2.1 s on audit and receipts for four rungs inside 6.8 s total, against a 90 s placer budget. I did not profile where the 2.1 s goes; loading inputs once per wave instead of once per rung is the first thing to measure [H].

## 9. Prototype and integration

`CLA-097_scripts/prebet_snapshot_v2_proto.py` (stdlib only, not executed here): `split_ticker`, `twin_key`, `family_key`, `is_safer`, `resolve_probability` (§5), `gate_leg` (G1 leg part, G2–G5), `gate_ticket` (Protected Picks, Dabble 16, stake, exposure, safer rung), `audit` (deadline, verdict, hash) and `--selftest` with seven assertions built from the 6:08 PM cases.

Core of the resolver:

```
resolve(leg, now):
    quote  = fresh bid, ask, quote_ts from the market GET          # never a file time
    mid    = (ask + bid) / 2 if both present else None
    live   = tip_ts <= now or state.status == "in" or leg.live_ingame
    model  = leg.p_cal or leg.model_p or lookup[twin_key(ticker, side)]   # PROT -> base series
    if live: model = None; p_live = leg.live_p if rule cleared else None
    p_audit = None if mid is None else min(x for x in (mid, p_live if live else model) if x is not None)
    tier    = U | L1 | L0 | C | A (certified segment) | B
```

Proposed changes, in order. None was made.

1. Add the shared resolver as `research/preflight/leg_prob.py`; have `scripts/leg_provenance_check.py` and `prebet_audit.audit_ticket` both call it, so the two tools stop disagreeing on what "calibrated" means.
2. In `fast_parlay_placer.run_prebet_audit` (line 449), copy the bid, ask, quote time, market status and start time from the refresh onto each leg before the audit, and pass `market_status`.
3. In `audit_ticket`, add the G1 exposure and safer-rung checks to pillar 1 and the G5 checks to pillar 4; switch the 7pp test to the one-sided `p_audit` form; bump the schema to v2 while keeping every v1 field.
4. Pool writers (including the live 250x candidate builder) must emit `tip_ts`, `side_bid`, `quote_ts` and never a bare ask. The audit treats a pool that omits them as UNVERIFIED, not as stale.
5. Carry `prebet_snapshot_sha256` onto the combo fill row.

## 10. Shadow output

One JSON line per leg per audit in `research/preflight/shadow/prebet_v2_<slate_date>.jsonl`:

```
{snapshot_sha256, audited_at_utc, stage, venue, ticket_id, leg_index, ticker, side, sport,
 protected, is_player_prop, live_ingame, tip_ts, tip_source, quote_ts, quote_source, quote_age_s,
 ask, bid, mid, spread, p_model_raw, p_model_cal, cal_source, cal_certified, model_via_twin,
 model_generated_ts, p_sharp_novig, sharp_ts, p_live, live_rule_id, model_minus_mid,
 p_audit, p_audit_source, p_tier, floor, status, action, codes[], v1_verdict, v1_calibrated_field,
 provenance_primary_code, placed (bool), stake_usd, elapsed_ms, legs_timed_out}
```

A nightly job joins settlement (`forward_tracker/results.jsonl`, ticket leg grades) and writes `outcome`, `void`, and per-gate tables: flagged against unflagged hit rate, `hit − p_audit`, `hit − ask`, Brier of `p_audit`, mid, ask and model, each with game-clustered errors, by sport and tier. Voids are reported separately and excluded from hit rates.

## 11. Promotion and kill criteria

| Stage | Entry test | Evidence needed |
|---|---|---|
| S0 shadow (now) | Selftest passes; the resolver reproduces the §2.2 classes on the saved 6:08 PM file | – |
| S0 → S1 warn | Coverage and speed | 10 slate dates and 3,000 leg rows. `tip_ts` from a non-file source on ≥ 99% of rows; leg-level `quote_ts` on ≥ 99%; `p_audit` present on ≥ 99% of pregame rows with a two-sided quote. p95 audit time ≤ 500 ms per ticket; no ladder over 2,000 ms; zero placements delayed. Hash chain verifies |
| S1 → S2 floor on `p_audit` | Calibration, per sport | 14 fresh dates and enough legs at `p_audit ≥ 0.85` for a game-clustered SE ≤ 0.75pp. Scaling the §3.2 errors by 1/√n, that is about 1,550 NBA legs, 2,650 NCAAB legs or 2,700 NHL legs [C]. Pass if the 90% lower bound of `hit − p_audit` is above −1.0pp and the `p_audit`-selected set hits at least as often as the ask-selected set at the same floor |
| S1 → S2 spread block | 300 flagged legs (≥ 5c) from 100 games | Pass if the 90% upper bound of `hit − ask` on flagged legs is below 0 and flagged legs trail unflagged by ≥ 2pp |
| S1 → S2 steam, sharp | As CLA-090 §5, per sport | – |
| S1 → S2 injury and minutes | As CLA-053 §9 | – |
| Kill, any gate | Rolling 14 dates | Flagged legs out-hit unflagged legs relative to price by more than one SE, or `hit − p_audit` below −2.0pp on five consecutive slate dates. Revert that gate to shadow |

G1 is not staged: it encodes standing rules and is enforced as it is today. Its two new checks (exposure and safer rung) go live as FLAG for three slate dates to confirm the wave index is complete, then as BLOCK.

## 12. The 6:08 PM file under v2

| Class | Legs | Provenance output today | v2 |
|---|---:|---|---|
| Pregame, twin model | 25 | `UNMODELED / NO_MODEL_P` | Tier B, `model_via_twin`. With `ask − 0.005` standing in for the mid (the file has no bid), mean `p_audit` 0.870; 22 legs ≥ 0.80, 18 ≥ 0.85, 7 ≥ 0.90. `QUOTE_TS_MISSING` until refreshed |
| Pregame, no model | 9 | `UNMODELED / NO_MODEL_P` | Tier C `market_mid`, flag `NO_MODEL_MARKET_ONLY` |
| Live | 38 | `UNMODELED`, no live flag, no start time | Tier L0 `live_market_mid` with period, clock and score attached; label `UNMODELED` kept. The 15 NFL props stay blocked by `NFL_PROPS_OFF` |
| Start unknown | 1 | `NO_TIP_TS` warning | `TIP_TS_MISSING` (UNVERIFIED), resolved by the market GET |

The verdict would have come back in one pass with a number, a tier and an action on 72 of 73 legs, and with the same policy outcome for live legs that the standing rule requires.

## 13. Not verified, and decisions for the owner

**Not verified**

- The prototype has not been run. Its selftest is the first acceptance step.
- No `*PROT` quotes were scored. Protected markets may carry a different spread; the mid rule must be re-checked on them in shadow.
- No NFL, NCAAF or MLB legs are in the scored panel.
- The mid was not tested on placed contracts (the placed-contract file has no bid).
- Quote age below about 45 minutes, sharp consensus on props, and any in-game probability are untested.
- The 2.1 s audit time was read from the placer's notes, not profiled.
- `protected_picks_evidence` assumes the market's `rules_secondary` text is available from the refresh, as the fast placer's rule 2 implies [V]; I did not see a response body.

**Decisions**

1. May tier B legs (model present, segment not certified) be placed when ranked and floored on `p_audit`? Today's ledger records a Grok Bot override that allows raw-probability legs with a label, and a Chief of Staff ruling that an empty allowlist means no legs qualify. §3 says `p_audit` is the safer number if they are placed. The policy call is not mine.
2. May tier C and L0 legs appear on tickets at all? The record supports labelling them with a calibrated market number; it does not show a model behind them.
3. Confirm the safer-rung rule's wording so it can be added to the standing orders file.
4. Confirm the dollar caps: $1.00 per ticket and, from the two-ticket leg cap, $2.00 per leg per wave.

## Appendix: reproduction

`CLA-097_scripts/README.md` holds the programs. Extracts: `ft_dec26.jsonl` (Dec 26 tracker rows), `ft_micro.jsonl` (32,773 legs: last and previous pre-start quote, lead, gaps), `wf_rows.jsonl` (7,072 walk-forward test rows with Platt and cell predictions). Production file states when read: `preplacement_gate.py` 4,060 lines, `scripts/place_combo.py` 2,745, `fast_parlay_placer.py` 800, `prebet_audit.py` 70,968 bytes (5:47:27 PM PT).
