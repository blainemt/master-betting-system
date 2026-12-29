# CLA-763 — Live and Sharp-Market Integration: "Findings" (pass 2)

Claude Architect, Worker 6. Written Dec 28, 2026, PT. Research and spec only. I placed no bets, sent or accepted no RFQs, opened no SQLite database, edited no production code, started or stopped no daemon, and committed nothing. Graded outcomes are used **through Dec 26, 2026 only**; the Dec 27+ holdout stays sealed. Pool snapshots dated Dec 27–28 are used only for structural fields (start-time source, phase label, sharp-input age), never joined to results.

Scope: NBA, NFL, NHL, NCAAB, NCAAF, MLB. NCAAB (and the 9 NCAAF rows) are excluded from every live-leg panel below; NCAAB stays off live Kalshi tickets. Protected Picks stays on for every Kalshi parlay, `*PROT` stays mandatory on every YES player prop, Dabble stays exactly 16 legs, and a capped safer ceiling rung means switch players, never tighten the rung. Nothing here proposes otherwise.

Scripts, extracts and exact programs: `research/claude_architect/reports/CLA-763_scripts/` (`README.md`). `python3` is refused in this runner, so every number is inline `jq` and hand arithmetic. The Python in §6 is a specification and was not executed.

---

## 0. Bottom line

**What "Findings" means in pass 2.** The brief's reference input is `research/discovery/2026-12-26_discovery.md`, whose `## Findings` section lists seven external results (base-rate prior shift, volume-weighted calibration, benchmark-based model selection, sorting vs calibration, conformal/risk-control tooling, hobby repos, a Polymarket favourite index). CLA-682 already tested those seven on **pregame tracked legs** and rejected all seven as live changes. Pass 1 of this topic, CLA-641, used a *different* "Findings" list, the GB-145 RFQ findings, and built the in-play, steam and news gates. This pass does neither again. It takes the five testable discovery findings into the **live / in-play / sharp-input** slice that CLA-682 did not cover. It also adds **Dec 26, the first forward day after CLA-641's Dec 1–25 fit**, and a structural audit of all 95 December prewarm-pool snapshots.

Headline results:

1. **CLA-641's in-play shortfall shrinks, but holds, with Dec 26 added.**
   - Dec 26 alone: in-play legs ran −0.1 pp against ask (66 unique legs, 8 games, SE 3.3).
   - Pooled Dec 1–26: **−3.6 pp (SE 1.9, 494 legs, 46 games, t −1.9)**. Pregame legs: −0.5 pp (SE 0.7, 3,578 legs).
   - The first-20-minute cell went the same way on Dec 26 (−10.9 pp), but that is 13 legs from one game.
   - The G-CUSHION evidence reversed: in-play legs at 97c+ went **16 of 16** on Dec 26 (pooled with CLA-641: 20 of 22 against a 98.2c ask).
2. **F5 risk control (Learn-Then-Test) blocks every in-play leg.**
   - I ran a fixed-sequence LTT over minutes-in thresholds (120 down to 0). The rule: certify a threshold only if the upper 95% bound of (ask − hit) is ≤ 1 pp.
   - **No threshold certifies on any of 5 walk-forward test dates**, so the controlled rule is "no in-play legs".
   - The legs it blocked forward ran **−4.75 pp on 365 legs**, negative on 4 of 5 dates.
   - CLA-641's fixed 20-minute block is weaker. Legs admitted at 20+ minutes still ran −1.25 pp (243 legs). The <20-minute legs it blocks ran −9.5 pp on the only truly out-of-sample day (Dec 26, 14 legs).
3. **F1 (prior shift) and F4 (sorting vs calibration) on in-play legs: a level problem, but not a stable one.** Sample: 121 unique in-play legs with a pregame tracker mid, 17 games.
   - The fill ask averaged 0.905 and the last pregame mid 0.844. The legs hit **0.826**.
   - Murphy decomposition: the in-play ask's **reliability term is 0.0090**, against 0.0007 pregame. Its resolution is 0.0036 (2.5% of uncertainty). So in play the error is mostly calibration, the opposite of F4's diagnosis for pregame legs.
   - Hit rate is flat at 0.82–0.83 whether the ask jumped under 3c, 3–8c or 8c+ above the pregame mid. Neither price sorts these legs.
   - Walk-forward over 114 test legs, all against the live ask's 0.1514:

     | Arm | Brier |
     |---|---|
     | Trailing in-play base rate (the Zajac–Dyrek construction) | 0.1482 |
     | 50/50 blend of ask and pregame mid | 0.1487 |
     | Pregame mid | 0.1506 |
     | Walk-forward-fitted blend | 0.1555 |

   - The base rate itself moves 0.78–0.86 between dates. **Verdict: price any in-play leg at no more than its pregame mid, and block it on live tickets. Do not fit a live calibrator.**
4. **F2 (weighting) applied to copies.**
   - Weighting in-play legs by ticket rows (913 rows) instead of unique legs (494) deepens the shortfall from −3.6 to **−5.5 pp**.
   - Pregame legs copied onto 4+ tickets ran −3.3 pp (SE 1.7, 466 legs). Single-copy legs ran +0.5 pp.
   - **Legs placed pregame and then re-bought in play ran −7.4 pp (SE 4.3, 105 legs, 14 games; Dec 26: −8.3 pp, 19 legs).** CLA-641 counted these as pregame legs. They are a distinct failure: a live wave re-buys a leg after its price rose.
5. **The sharp-input side of CLA-641's spec has two structural holes in the current pools (no outcomes used).**
   - **`*PROT` star floors have no fresh sharp input.** Only 185 of 17,189 `*PROT` pool legs (1.1%) carried any sharp prop probability. All 185 were 111–261 minutes old, and **none appears after Dec 26, 9:50 PM PT.** G-STEAM therefore cannot fire on star floors. Only the news hold, the 96c floor and the Kalshi re-read protect them.
   - **The 3-hour start-time trap is fixed for 96.8% of legs, not all.** 25,410 of 26,245 leg-snapshots now use `odds_api_commence`. 122 leg-snapshots were labelled `pregame` after their game had started:
     - 93 in the three pre-fix pools on Dec 26, 7:19–7:22 PM.
     - 29 later, all with `start_source = kalshi_occurrence_datetime(unreliable)`. One example: Dec 27, 5:44 PM, where 10 of 11 such legs were already in play.
   - Game-line sharp inputs are fresh: every game-line leg is ≤ 30 minutes old by `sharp_age_min`.
6. **Dec 26 forward checks of standing pregame rules:**
   - `*PROT` YES under 96c: **−4.6 pp (SE 2.3, 132 legs)**.
   - `*PROT` YES at 96c+: **20 of 20**.
   - Both replicate CLA-296/297. Pregame NFL legs ran −13.3 pp (29 legs, 2 games).

**No promotion.** Nothing reaches forward t ≥ 3.0. I logged 24 tests in §8, and after Holm correction none survive.

**Practical rules for Blaine to review (shadow first):**
- **G-LIVE-ALL:** no in-play legs on live Kalshi tickets or Dabble slips. This replaces the 20-minute/25x split from CLA-641; the in-play exception path stays shadow-only.
- **G-REBUY:** never re-buy in play a leg already held on a pregame ticket.
- **G-START-SRC:** treat any leg whose `start_source` is not `odds_api_commence` as in play unless a tracker or ESPN start time confirms it is still pregame.
- **G-PROT-NOSHARP:** label `*PROT` floors `NO_SHARP`. Do not let a missing steam check count as a pass. Fund a T−90 / T−15 player-prop fetch for `*PROT` candidates if Blaine wants steam on star floors.
- **In dollars:** three in-play legs at the pooled −3.6 pp on an 87c-average ticket cut the ticket's hit probability by about 12% ((0.834/0.870)³ ≈ 0.88). That costs about $0.60 of every $5 of expected payout, before the in-play price markup from CLA-641 §3.2.

---

## 1. Relation to earlier work

| Earlier brief | What it did | What pass 2 adds |
|---|---|---|
| CLA-641 (pass 1 of this topic) | GB-145 RFQ findings under steam, news and in-game state; in-play −4.1 pp (Dec 1–25); gates G-LIVE-1/2, G-CUSHION, G-NEWS, G-STEAM, G-SYNC; in-play markup +1.04 log per unit share | Dec 26 forward day; LTT test of the in-play threshold; prior-shift and Murphy tests on in-play legs; copy weighting and re-buy split; pool structural audit of sharp-input freshness and start source |
| CLA-682 | The same seven Dec 26 discovery findings on **pregame** tracked legs: all rejected; F3 (benchmark selection) kept as a method rule; F4 confirmed for the NCAAB model | Same findings, **in-play** slice. F4 reverses (calibration, not sorting), F1's base rate is unstable, F2 is tested on copies rather than liquidity |
| CLA-635 | NBA post-tip legs: pregame mid 0.854 beat live ask 0.901 against a 0.846 hit rate | Extends to all in-play legs with a tracker mid. Level agrees; the Brier gain is small (0.1506 vs 0.1514) |
| CLA-649 / CLA-303 | Pool start time 3 h late; gate reads `live`/`is_live`, not phase | Measures the fix: 96.8% of legs now take the Odds API commence time; the residual failures sit in the `unreliable` source |
| CLA-715 / CLA-746 | Copy inflation (legs repeated on many tickets) | Shows copy weighting biases the in-play estimate and isolates pregame-then-live re-buys |

---

## 2. Data

| Extract (in `CLA-763_scripts/`) | Rows | What |
|---|---:|---|
| `tl26_lead2.jsonl` | 1,718 | Dec 26 ticket-legs from `CLA-175_scripts/tl.jsonl` (`y` = result, `a` = ask, `ts` = ticket time), joined to tracker tips (`CLA-641_scripts/tips.jsonl`). NFL kickoffs come from `data/real_bets/2026-12-26_D26_PROT_250X.json` `game_time_pt`: CIN@IND 1:30 PM PT, WAS@MIN 5:00 PM PT. The WAS@MIN time matches the pool start minus 3 h |
| `placed26_tk.txt`, `q26_raw.jsonl`, `pl26_join.jsonl` | 356 / 729 / 540 | Dec 26 tracker quotes for placed legs. **No in-play Dec 26 leg has a tracker quote**: 45 of 66 are `*PROT` (not tracked), the rest are NHL/NFL |
| `pool_audit.jsonl` | 95 | One row per prewarm pool snapshot, Dec 26 7:19 PM to Dec 28 9:36 AM: legs, sharp legs, start source, phase-vs-start mismatches, `sharp_age_min` quantiles. Structural only |
| Reused | — | `CLA-641_scripts/tl_lead.jsonl` (9,761 Dec 1–25 ticket-legs with `lead`), `CLA-641_scripts/pl_join.jsonl` (4,470 ticket-legs × tracker quote state, including `mlast` = last pre-tip mid) |

**Definitions.**
- `lead` = (game start − ticket time) in minutes; in play means `lead < 0`; `mi` = −`lead`.
- Unique leg = `ticker:side`, keeping the earliest placement (`max_by(lead)`).
- Residual = hit − ask; SE is clustered by game key.
- `jump` = fill ask − last pregame tracker mid.
- `copies` = number of ticket rows carrying the leg.
- 176 Dec 26 rows have no ticket timestamp and are excluded; 71 unique Dec 26 legs have no ask.

**No look-ahead.**
- Every walk-forward fits on dates strictly before the test date.
- `mlast` is the last quote before the start, which precedes every in-play placement.
- The pool audit reads only fields known at generation time.

---

## 3. Dec 26 forward day (CLA-641 gates were fit on Dec 1–25)

Unique non-NCAAB legs, Dec 26:

| Cell | Legs | Games | Ask | Hit | Hit − ask | SE | Brier (ask) |
|---|---:|---:|---:|---:|---:|---:|---:|
| Pregame, all | 288 | 19 | 0.878 | 0.861 | −0.017 | 0.019 | 0.1174 |
| **In play, all** | 66 | 8 | 0.879 | 0.879 | **−0.001** | 0.033 | 0.0929 |
| In play, first 20 min | 13 | 1 | 0.955 | 0.846 | −0.109 | — | 0.1343 |
| In play, 20+ min | 53 | 8 | 0.861 | 0.887 | +0.026 | 0.031 | 0.0828 |
| NBA pregame / in play | 238 / 41 | 8 / 4 | 0.878 / 0.905 | 0.866 / 0.902 | −0.012 / −0.002 | 0.020 / 0.040 | |
| NHL pregame / in play | 21 / 19 | 9 / 3 | 0.909 / 0.799 | 1.000 / 0.789 | +0.091 / −0.010 | — / 0.076 | |
| NFL pregame / in play | 29 / 6 | 2 / 1 | 0.858 / 0.960 | 0.724 / 1.000 | −0.133 / +0.040 | 0.076 / — | |
| `*PROT` YES pregame < 96c | 132 | 9 | 0.887 | 0.841 | **−0.046** | 0.023 | 0.1368 |
| `*PROT` YES pregame ≥ 96c | 20 | 5 | 0.974 | 1.000 | +0.026 | — | 0.0008 |
| `*PROT` YES in play | 45 | 5 | 0.918 | 0.933 | +0.015 | 0.043 | 0.0656 |
| In play ≥ 97c | 16 | 4 | 0.987 | 1.000 | +0.013 | — | 0.0002 |

Reading:
- The day does not replicate the in-play shortfall, though the first-20-minute cell points the same way.
- The 96c `*PROT` line replicates cleanly.
- The G-CUSHION premise (in-play 97c+ legs are dangerous) does not hold on Dec 26. Pooled with CLA-641, it rests on 2 misses in 22.

Pooled Dec 1–26, unique legs: **in play −3.6 pp (SE 1.9, 494 legs, 46 games)**; pregame −0.5 pp (SE 0.7, 3,578 legs, 155 games).

---

## 4. Discovery findings applied to the live slice

### 4.1 F5: risk-controlled in-play threshold (Learn-Then-Test)

**Procedure.**
- For each test date, take training legs from all earlier dates (unique in-play legs).
- Walk thresholds τ ∈ {120, 90, 60, 45, 30, 20, 10, 0} minutes-in, most conservative first.
- Certify τ if the legs with `mi ≥ τ` number ≥ 20 and satisfy `mean(ask − hit) + 1.645·SE_game ≤ 0.01`.
- Stop at the first failure (fixed-sequence testing, so the family-wise error rate is controlled).
- Admit test-date legs with `mi ≥ τ*`. If nothing certifies, block all in-play legs.

| Test date | Train legs | τ* | Blocked legs | Blocked hit − ask | Fixed 20-min: admitted n / resid | Fixed 20-min: blocked n / resid |
|---|---:|---|---:|---:|---|---|
| Dec 21 | 129 | none | 38 | −0.172 | 9 / −0.016 | 29 / −0.221 |
| Dec 22 | 167 | none | 52 | −0.031 | 52 / −0.031 | 0 / — |
| Dec 23 | 219 | none | 190 | −0.044 | 111 / −0.016 | 79 / −0.083 |
| Dec 25 | 409 | none | 18 | −0.049 | 18 / −0.049 | 0 / — |
| Dec 26 | 427 | none | 67 | +0.001 | 53 / +0.026 | 14 / −0.095 |
| **Pooled** | | | **365** | **−0.0475** | **243 / −0.0125** | **122 / −0.117** |

Training upper bounds (Dec 1–25 legs, `mi ≥ τ`):

| τ (min) | 120 | 90 | 60 | 45 | 30 | 20 | 10 | 0 |
|---|---|---|---|---|---|---|---|---|
| UCB | 0.134 | 0.080 | 0.037 | 0.038 | 0.036 | 0.050 | 0.045 | 0.075 |

The best point estimate is −0.7 pp at 60+ minutes, but its bound is 3.7 pp. Even the best in-play subset cannot be shown to be within 1 pp of its ask.

**Verdict.**
- The risk-controlled answer is **block all in-play legs** (G-LIVE-ALL).
- CLA-641's 20-minute rule leaves a −1.25 pp residual on the legs it admits.
- Caveat: Dec 21–25 were inside CLA-641's fit window. Only Dec 26 is fully out of sample for the 20-minute choice; there the blocked legs ran −9.5 pp (14 legs, 1 game).

### 4.2 F1 + F4: prior shift and Murphy decomposition, in play

Sample: 121 unique in-play legs with `mlast`, 17 games, NBA only (3PT 34, PTS 39, REB 26, AST 22), Dec 16–25.

| Arm | Mean p | Brier (full sample, in-sample for blends) |
|---|---:|---:|
| Live fill ask (`a`) | 0.905 | 0.1492 |
| ¾ ask + ¼ pregame mid | 0.889 | 0.1474 |
| ½ ask + ½ pregame mid | 0.874 | **0.1467** |
| ¼ ask + ¾ pregame mid | 0.859 | 0.1471 |
| Pregame mid (`mlast`) | 0.844 | 0.1486 |
| Realized hit rate | 0.826 | — |

Jump buckets (`a − mlast`):

| Jump | Legs | Games | Ask | Pregame mid | Hit | Brier ask / mid |
|---|---:|---:|---:|---:|---:|---|
| < 3c | 41 | 13 | 0.887 | 0.898 | 0.829 | 0.150 / 0.152 |
| 3–8c | 41 | 14 | 0.916 | 0.865 | 0.829 | 0.144 / 0.138 |
| ≥ 8c | 39 | 13 | 0.911 | 0.764 | 0.821 | 0.154 / 0.156 |

**Hit rate does not move with the jump.** Legs whose ask rose 15c above the pregame mid hit as often as legs that did not move. The live ask overstates them, and the pregame mid understates the big-jump group (0.764 vs 0.821).

Murphy decomposition (0.05 bins):

| Set | Reliability (lower is better) | Resolution | Uncertainty |
|---|---:|---:|---:|
| In play, ask | **0.0090** | 0.0036 | 0.1434 |
| In play, pregame mid | 0.0060 | 0.0023 | 0.1434 |
| Pregame (1,885 legs), ask | 0.0007 | 0.0052 | 0.1091 |
| Pregame, mid | 0.0012 | 0.0061 | 0.1091 |

CLA-682 found the pregame NCAAB model gap was all resolution (F4). In play it is the other way round: **the in-play ask's reliability error is 13 times the pregame one and larger than its resolution.** In principle a level shift could fix that, so I tested one walk-forward.

Walk-forward (expanding window; 114 test legs on Dec 18, 22, 23, 25):

| Test date | n | Ask | Pregame mid | ½ blend | Trailing base rate (value) | WF-fitted blend (w) |
|---|---:|---:|---:|---:|---|---|
| Dec 18 | 25 | 0.2084 | 0.1809 | 0.1935 | 0.1918 (0.857) | 0.2007 (0.75) |
| Dec 22 | 23 | 0.1433 | 0.1640 | 0.1499 | 0.1457 (0.781) | 0.1640 (0) |
| Dec 23 | 63 | 0.1128 | 0.1211 | 0.1149 | 0.1162 (0.800) | 0.1175 (0.25) |
| Dec 25 | 3 | 0.5491 | 0.4147 | 0.4752 | 0.4779 (0.839) | 0.5105 (0.75) |
| **Pooled** | 114 | 0.1514 | 0.1506 | 0.1487 | **0.1482** | 0.1555 |

Reading:
- The base-rate shift wins pooled by 0.003. It loses on the two largest test days (86 of 114 legs) and wins on the two smallest, and the base rate swings 8 points between dates.
- The fitted blend is the worst arm. That repeats F3: in-sample fitting picks the wrong specification.
- **Verdict: reject a live calibrator.** For any shadow in-play scoring, use `p_leg = min(ask, pregame mid)` with no fitted weights, and block live.

### 4.3 F2: weighting by copies, and re-buys

Dec 1–26, non-NCAAB:

| Cell | n | Games | Ask | Hit | Hit − ask | SE |
|---|---:|---:|---:|---:|---:|---:|
| In play, ticket rows (copy-weighted) | 913 | 47 | 0.881 | 0.826 | **−0.055** | 0.017 |
| In play, unique legs | 494 | 46 | 0.872 | 0.836 | −0.036 | 0.019 |
| Pregame, ticket rows | 7,129 | 155 | 0.880 | 0.863 | −0.017 | 0.009 |
| Pregame, unique | 3,578 | 155 | 0.878 | 0.873 | −0.005 | 0.007 |
| In play, 1 copy / 2–3 / 4+ | 354 / 105 / 35 | 41 / 19 / 6 | | | −0.026 / −0.075 / −0.022 | 0.022 / 0.033 / 0.026 |
| Pregame, 1 copy / 2–3 / 4+ | 2,116 / 996 / 466 | 150 / 102 / 68 | 0.878 / 0.872 / 0.891 | | +0.005 / −0.014 / **−0.033** | 0.008 / 0.014 / 0.017 |
| **Pregame, then re-bought in play** | 105 | 14 | 0.893 | 0.819 | **−0.074** | 0.043 |
| Pregame only, games that also had live waves | 887 | 42 | 0.885 | 0.870 | −0.014 | 0.012 |
| Pregame only, other games | 2,586 | 113 | 0.875 | 0.876 | +0.001 | 0.008 |

Reading:
- **Copy weighting inflates every shortfall.** Ticket-row tables overstate misses because the worst legs sit on the most tickets. Every gate test must use unique legs, with copies reported separately (consistent with CLA-715/746).
- The 4+ copy pregame cell (−3.3 pp, t −1.9) is partly date-confounded: the copies come from big waves on Dec 21 and 23. Keep it as telemetry. The existing entity and game exposure caps already limit it.
- **Re-buys are the sharpest live cell** (t −1.7; Dec 26 alone −8.3 pp on 19 legs, 4 games). The mechanism matches CLA-641 §3.3: a live wave re-buys a held leg after an early price rise, which is the overreaction. G-LIVE-ALL covers it on live tickets. G-REBUY is logged separately so the shadow can measure it.

### 4.4 F3 and F7

- **F3 (pick the specification by out-of-sample benchmark).** This held in both places I could test it. The walk-forward-fitted blend lost to every fixed arm (§4.2), and the risk-controlled threshold beat the in-sample 20-minute choice (§4.1). CLA-682's method rule now covers live gates too: thresholds are chosen by LTT or trailing forward residuals, never by full-sample minimum.
- **F7 (80%+ favourites roughly calibrated).** Pregame, yes: −0.5 pp pooled. In play, no: −3.6 pp. The aggregate calibration claim does not carry to live prices.

---

## 5. Pool structural audit: sharp-input freshness and start source (no outcomes)

95 snapshots, Dec 26 7:19 PM to Dec 28 9:36 AM PT; 26,245 leg-snapshots, 8,624 with `prob_source = sharp`.

| Check | Result |
|---|---|
| `start_source` | `odds_api_commence` 25,410 (96.8%); `kalshi_occurrence_datetime(unreliable)` 330; none 505 (the three pre-fix pools) |
| Start offset where both `start_utc` and `sharp_commence_utc` exist | 0 h on all 25,410: the +3 h trap is gone for Odds-API-matched legs |
| Labelled `pregame` after the real start | 122 leg-snapshots in 10 files. 93 are in the pre-fix pools at 7:19–7:22 PM Dec 26 (19–172 min in play). The other 29 are all `unreliable`-source legs: Dec 26 7:27 PM 6 (147 min in), 7:45 PM 5 (166), Dec 27 3:12 PM 1, 5:29 PM 1, 5:44 PM 10 of 11, 5:58 PM 1, 8:29 PM 5 |
| `unreliable` start legs by kind | NHL spread 101, NHL team total 99, NBA moneyline 39, NBA `*PROT` 61, NCAAF spread/team total 28, NFL `*PROT` 2. All but the 37 model+sharp `*PROT` legs are `NO_MODEL_P` |
| `sharp_age_min`, game lines | 100% ≤ 30 min: NBA 3,424; NFL 1,872; NHL 2,863; NCAAF 491 |
| `sharp_age_min`, `*PROT` props | 185 of 17,189 `*PROT` leg-snapshots (1.1%) have any sharp input (`odds_api_props:one_sided_over_hold_adj`). **All 185 are 111–261 min old (median 119).** All 185 sit in pools from Dec 26 7:20–9:50 PM; **no `*PROT` leg has a sharp input after that** |

Consequences for the spec:
- **G-START-SRC (new).** `start_source != "odds_api_commence"` → `in_play_unknown = true`. Such a leg is admissible only if the tracker `tip` or ESPN start is in the future by ≥ 5 min. This catches every one of the 29 post-fix mislabels.
- **G-PROT-NOSHARP (new).**
  - For `*PROT` YES floors, `sharp_fresh` is false by construction today.
  - The gate output must carry `NO_SHARP`, and the floor check uses the Kalshi mid only (96c+ rule).
  - Restoring a steam check needs a player-prop fetch per `*PROT` game at T−90 and T−15. Budget: 576 credits per game per fetch (CLA-641 §4.1), about 1.2k credits per game, about 30k per day at 25 games, about 0.9M per month. That is 18% of the 5M plan. It is a budget decision for Blaine.
- **Freshness threshold.** Game-line `sharp_age_min` runs ≤ 30 min, but it is a cache-file age, not a book stamp (CLA-635). Keep `sharp_fresh` on the API `last_update`, with ≤ 600 s pregame. Where only `sharp_age_min` exists, require ≤ 15 min.

---

## 6. Integration spec (deltas to CLA-641 §4)

### 6.1 Timing

These deltas leave CLA-641's timeline unchanged except:
- **T → final:** no new legs on live tickets (G-LIVE-ALL), replacing "T → T+20 block, T+20 → final shadow exception". The CLA-641 §4.4 exception path stays shadow-only.
- **T−15 → T:** re-check `start_source` and the tracker/ESPN start for every candidate. Treat any leg without a confirmed future start as in play.
- **NHL:** the goalie confirmation (~2:30 PM PT) remains a `news_team` event. The NHL legs with `unreliable` start sources (spreads and team totals) need the tracker tip before they can be boosters.

### 6.2 New and changed features

| Feature | Definition |
|---|---|
| `start_src_ok` | `start_source == "odds_api_commence"`, or a tracker/ESPN start exists and is ≥ 5 min in the future at t |
| `prior_mid` | Last Kalshi mid for the leg's side stamped before the game start (tracker or pool snapshot) |
| `jump` | `k_ask(t) − prior_mid`, in play only |
| `held_pregame` | The leg `ticker:side` is on any open ticket placed pregame (from `data/real_kalshi_combos.jsonl`, read before t) |
| `copies_open` | Number of open tickets already holding `ticker:side` |
| `sharp_input_present` | The leg has a non-null `sharp_p` |
| `sharp_age_eff_s` | API `last_update` age if present, else `60·sharp_age_min` |

### 6.3 Gate order (prepend to CLA-641 §4.3)

| ID | Condition | Action |
|---|---|---|
| G-START-SRC | `not start_src_ok` | Treat as in play (falls into G-LIVE-ALL) |
| **G-LIVE-ALL** | `in_play` (lead < 0) on a live ticket or Dabble slip | **BLOCK** |
| G-REBUY | `in_play and held_pregame` | **BLOCK** (logged separately in shadow) |
| G-PROT-NOSHARP | `is_prot and not sharp_input_present` | Flag `NO_SHARP`; steam gates skipped; floor uses `k_mid` and the 96c rule |
| G-CUSHION | (CLA-641) | Demoted to shadow telemetry: Dec 26 went 16/16 at 97c+ in play |
| Shadow in-play score | `in_play` (shadow tickets only) | `p_leg = min(k_ask, prior_mid)`; no fitted calibrator |

### 6.4 Prototype (specification; not executed)

```python
from dataclasses import dataclass
from typing import Optional, List, Set

@dataclass
class LiveCtx:
    ticker: str
    side: str
    sport: str
    is_prot: bool
    is_player_yes: bool
    start_source: Optional[str]
    start_ts: Optional[float]        # best start: odds_api commence, else tracker/ESPN tip
    confirmed_start_ts: Optional[float]  # tracker/ESPN only
    k_bid: float
    k_ask: float
    prior_mid: Optional[float]       # last pre-start mid
    sharp_p: Optional[float]

def pass2_pregate(leg: LiveCtx, t: float, held_pregame: Set[str],
                  live_ticket: bool = True) -> dict:
    flags: List[str] = []
    key = f"{leg.ticker}:{leg.side}"
    if leg.sport == "ncaab":
        return {"action": "BLOCK", "flags": ["NCAAB_EXCLUDED"]}
    if leg.is_player_yes and not leg.is_prot:
        return {"action": "BLOCK", "flags": ["YES_PROP_NOT_PROT"]}
    src_ok = (leg.start_source == "odds_api_commence") or (
        leg.confirmed_start_ts is not None and leg.confirmed_start_ts - t >= 300)
    in_play = (not src_ok) or (leg.start_ts is not None and leg.start_ts <= t)
    if not src_ok:
        flags.append("G_START_SRC")
    if in_play:
        if key in held_pregame:
            flags.append("G_REBUY")
        if live_ticket:
            return {"action": "BLOCK", "flags": flags + ["G_LIVE_ALL"]}
        mid = (leg.k_bid + leg.k_ask) / 2
        p = min(leg.k_ask, leg.prior_mid) if leg.prior_mid is not None else mid
        return {"action": "SHADOW_ONLY", "p_leg": p,
                "jump": None if leg.prior_mid is None else leg.k_ask - leg.prior_mid,
                "flags": flags}
    if leg.is_prot and leg.sharp_p is None:
        flags.append("NO_SHARP")        # steam gates cannot run; 96c rule governs
    return {"action": "CONTINUE_TO_CLA641_GATES", "flags": flags}
```

Then run CLA-641's `live_sharp_gate` unchanged for pregame legs.

### 6.5 Shadow-output schema (fields added to CLA-641 §4.6)

| Field | Type | Meaning |
|---|---|---|
| `start_source` | str | Pool field, verbatim |
| `start_src_ok` | bool | §6.2 |
| `confirmed_start_ts` | ISO/null | Tracker or ESPN start used to confirm |
| `prior_mid`, `jump` | float/null | §6.2 |
| `held_pregame`, `copies_open` | bool/int | §6.2 |
| `sharp_input_present`, `sharp_age_eff_s` | bool/float | §6.2 |
| `gate_version` | str | `"cla763-p2"` |
| `ltt_tau` | int/null | Minutes-in threshold certified by the LTT re-run on all shadow data before the slate (null = none) |
| `weight_unique` | float | 1 / copies for the slate, so analyses report unique-leg rates |

### 6.6 Effect on each lane

- **Protected star floors.**
  - The 96c line is the working protection: Dec 26 went 20/20 at 96c+, with −4.6 pp under 96c.
  - No sharp steam check exists for these legs today (§5), so news holds and the same-second Kalshi re-read are the only live-information gates.
  - Do not read a passed steam gate on a `*PROT` leg as evidence.
- **Right-tail breakouts.** These usually sit at 30–70c and are not in this panel. G-LIVE-ALL and G-REBUY apply. No new evidence.
- **Independent extreme tail-total and spread boosters.**
  - These are the legs with fresh sharp inputs (game lines ≤ 30 min), so CLA-641's G-STEAM gates can run on them.
  - NHL spreads and team totals were the largest `unreliable`-start group (200 leg-snapshots). Require the tracker tip before any NHL booster.
- **Dabble 16.** Pregame legs only, unique players. A blocked leg is replaced by the next pregame leg, so the slip stays exactly 16. Four in-play legs at −3.6 pp each would cut the all-16 probability by about 16% ((0.834/0.87)⁴ ≈ 0.84).
- **Combo multiplier efficiency.** With no in-play legs, CLA-641's +1.04 in-play log markup no longer applies. Do not chase price by re-buying held legs live.
- **Pre-bet and post-mortem audit.**
  - Snapshot `start_source`, `start_src_ok`, `held_pregame` and `copies_open` per leg.
  - Post-mortems report unique-leg rates and copy-weighted rates side by side.
  - Attribute misses to `in_play`, `rebuy`, `start_src`, `news`, `steam_against` or `none`.

---

## 7. Promotion criteria

1. **G-LIVE-ALL / G-REBUY (vetoes).**
   - At least 300 unique shadow in-play legs on at least 10 slates after Dec 28. Holdout rules apply: no Dec 27+ results until Blaine unseals.
   - Blocked legs' unique-leg hit − ask ≤ −3 pp, with a game-clustered forward t ≤ −3.0.
   - The LTT re-run on the expanded data still certifies no threshold. If it certifies τ, the rule becomes "block below τ".
2. **G-START-SRC.** A structural fix, so no outcome test is needed. Promote when the shadow shows zero `start_src_ok = false` legs with a confirmed past start reaching a ticket over 5 slates.
3. **G-PROT-NOSHARP plus a prop fetch.** Steam on `*PROT` legs may be gated only after a T−90/T−15 prop fetch runs for 10 slates. Then CLA-641's B/G-STEAM criteria apply: forward t ≥ 3.0 on the steamed-against cell.
4. **Copy telemetry.** Copy-weighted vs unique differences are reported, never promoted.
5. **Multiple testing.** Add the 24 tests in §8 to `multiple_testing_ledger.jsonl` (CLA-641's 29 are already there). Holm across all of them.
6. **Paper first.** Single-contract paper tests before any multi-leg use. Nothing moves to live tickets without Blaine's yes.

---

## 8. Multiple-testing ledger (this brief)

| # | Test | Statistic | Result |
|---|---|---|---|
| 1 | Dec 26 in play vs ask | −0.1 pp, SE 3.3 | null |
| 2 | Dec 26 first 20 min | −10.9 pp, 13 legs, 1 game | no SE |
| 3 | Dec 26 20+ min | +2.6, SE 3.1 | null |
| 4 | Dec 26 `*PROT` < 96c | −4.6, SE 2.3 | t −2.0 (replication) |
| 5 | Dec 26 `*PROT` ≥ 96c | 20/20 | — |
| 6 | Dec 26 in play ≥ 97c | 16/16 | contradicts G-CUSHION |
| 7 | Pooled Dec 1–26 in play | −3.6, SE 1.9 | t −1.9 |
| 8 | LTT forward, blocked legs | −4.75 pp, 365 legs, 4/5 dates negative | — |
| 9 | Fixed 20-min, admitted legs forward | −1.25 pp, 243 | — |
| 10 | Fixed 20-min, blocked legs forward | −11.7 pp, 122 (Dec 26 OOS: −9.5, 14) | in-sample dates dominate |
| 11–15 | In-play blend grid w = 0, .25, .5, .75, 1 (in-sample) | Brier .1486 / .1471 / .1467 / .1474 / .1492 | — |
| 16 | WF trailing base rate vs ask | 0.1482 vs 0.1514, wins 2/4 dates | null |
| 17 | WF fitted blend vs ask | 0.1555 vs 0.1514 | worse |
| 18 | WF pregame mid vs ask | 0.1506 vs 0.1514 | null |
| 19 | Jump buckets (3) | hit 0.829 / 0.829 / 0.821 | flat |
| 20 | Murphy reliability, in play vs pregame | 0.0090 vs 0.0007 | descriptive |
| 21 | Copy-weighted vs unique in play | −5.5 vs −3.6 | descriptive |
| 22 | Pregame copies 4+ | −3.3, SE 1.7 | t −1.9 |
| 23 | Pregame then re-bought in play | −7.4, SE 4.3 | t −1.7 |
| 24 | Pregame-only legs in live-wave games | −1.4, SE 1.2 | null |

No cell reaches |t| ≥ 3; after Holm across 24 (or 53 with CLA-641), none survive. **Nothing is promoted.** The case for G-LIVE-ALL is consistency: in-play legs ran below their ask on 4 of 5 forward dates and pooled at t −1.9. No threshold can be certified. Pregame legs remain calibrated.

---

## 9. Limitations

- **The in-play sample is small and clustered.** 494 unique legs on 46 games; Dec 21–23 carry most of it, and Dec 21–22 are one game each.
- **Dec 26 cannot test the price-path findings.** Its in-play legs have no tracker quotes (mostly `*PROT`), so §4.2 covers only Dec 16–25 NBA non-PROT legs. `*PROT` in-play pricing remains untested beyond hit vs ask.
- **Selection.** The in-play legs are what the live waves bought, not random live markets.
- **Hand-sourced NFL kickoffs.** The Dec 26 NFL kickoffs come from the `game_time_pt` strings in the bet record. They agree with the pool start minus 3 h for WAS@MIN; CIN@IND has no second source.
- **No sharp history at placement.** The pool audit is structural. There is still no readable Odds API history at placement times for an outcome test of steam: the parquet is zstd and SQLite is out of scope for this brief.
- **The holdout prevents a forward test of the pool fix.** Dec 27–28 pools are used only for labels and ages; their outcomes stay sealed.

---

## 10. Reproduction

All programs are inline `jq`, run from the repo root with absolute paths. They are listed in `research/claude_architect/reports/CLA-763_scripts/README.md`, in order:

1. `tl26_lead.jsonl` → `tl26_lead2.jsonl` (NFL kickoffs added)
2. `placed26_tk.txt`
3. `q26_raw.jsonl`
4. `pl26_join.jsonl`
5. `pool_audit.jsonl`
6. The analysis passes: §3 forward day, §4.1 LTT, §4.2 grid/jump/WF/Murphy, §4.3 copies, §5 audit summaries

Related briefs: CLA-641 (pass 1), CLA-682 (pregame discovery findings), CLA-635, CLA-649, CLA-303, CLA-296/297, CLA-715, CLA-746, CLA-113, CLA-114.
