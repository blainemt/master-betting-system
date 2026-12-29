# CLA-567: Cross-Sport Transfer of the "Niche open models / repos" recipes

**Run:** 2026-12-28, Claude Architect worker 5. **Status:** research, spec and shadow prototype only. 0 promotions.
**Reference input:** `research/discovery/external_models_gap_audit_2026-12-23.md`, lines 52–57.
**Lineage:** CLA-196 (walk-forward, REJECT), CLA-286 (shadow prototype), CLA-384 (leg rules), CLA-475 (post-mortem, REJECT). This brief asks one new question: does the verdict hold sport by sport, and does anything in the section transfer?
**Code and outputs:** `research/claude_architect/reports/CLA-567_scripts/`. The six `jq` programs are in its `README.md`, exactly as run, with outputs `t1_out.jsonl` … `t6_overclaim_out.jsonl`, plus `multiple_testing_ledger.jsonl`. `cla567_xsport_repo_audit.py` is an **unexecuted** Python port. Python needed approval in this runner and `jq -f` was refused, so every number below comes from inline `jq`.
**Safety:** I opened no SQLite database and made no network call. I sent no order or RFQ, edited no production file, restarted no daemon and ran no git command. Every input row is dated 2026-12-26 or earlier, so the December 27+ holdout stays sealed.

---

## Executive summary

1. **The section's idea does not transfer as an edge to any of the six sports. It fails the same way in every sport where it can be tested.** The section's recipes are:
   - calibrate an outside model and pick legs where it beats the ask (edge-nba / edge-models);
   - block categories with a bad record (ryanfrigo);
   - treat closing-line value (CLV) as proof of edge (SharpLab);
   - gate tickets on model EV with Kelly staking (OctagonAI);
   - shadow-fill replay (Homerun, ayan-goel).

   In NBA, NFL, NHL and NCAAB the Kalshi mid is the better leg probability, and NCAAF and MLB have no Kalshi model data to test. The model's Brier score is worse than the mid in all four testable sports: NBA +0.0010 (z 4.5, 13 dates), NFL +0.0021 (z 1.3), NHL +0.0013 (z 0.7), NCAAB +0.0046 (z 1.2).
2. **EV picks never beat their price, in any sport.**
   - Raw model 2c or more above the ask: NBA −2.28 pp against the ask (380 legs, SE 2.09); NCAAB −3.34 (177, SE 4.45); NHL +0.97 (210, SE 3.71), which is no information in either direction.
   - Walk-forward isotonic 2c or more above the ask: NBA −0.95 (262), NHL −2.71 (79), NCAAB −7.08 (117), NFL −16.1 (15 legs, 2 games).
   - The pooled isotonic map, moved onto each sport, makes every sport's EV set worse than its price.
3. **The ryanfrigo category auto-block is wrong-way in every sport with data.** Non-`*PROT` legs in walk-forward "blocked" cells ran:
   - NBA +2.08 pp against the ask (1,107 legs, SE 1.10), against +0.16 for kept cells;
   - NFL −0.27 (522), against −9.45 for kept cells (11 legs);
   - NHL +0.95 (252), against +0.48;
   - NCAAB −1.29 (443), against −10.33 (57).

   NCAAF has 55 placed legs, so the rule never activates.
4. **What transfers is the existing price rule, not a repo recipe.** The `*PROT` YES 96c floor holds in both sports that have a `*PROT` series:
   - at 96c+, 81 of 81 in NBA and 8 of 8 in NFL;
   - at 90–95c, NBA −6.65 pp (273 legs, SE 2.32) and NFL −14.2 (18);
   - below 90c, NBA −4.32 (352) and NFL −19.0 (58 legs, 7 games).

   NHL, NCAAB, NCAAF and MLB have no `*PROT` series (CLA-543 §5), so they supply no protected star floors.
5. **One audit field transfers and is sport-dependent: model overclaim.** The per-leg mean of log(model ÷ mid) is:
   - NBA 0.0162: 1.38× on a 20-leg ticket, about the same as the ask-over-mid spread cost of 1.35×;
   - NFL 0.0180: 1.43×;
   - NHL 0.0314: 1.87×, against a 1.22× spread cost;
   - NCAAB 0.0362: 2.06×.

   An NHL or NCAAB ticket built on model probabilities therefore overstates its win chance about twice as much as an NBA ticket. Use it as a pre-bet warning line, never as a selection input.
6. **Dabble: per-league isotonic is worse than the engine in both testable leagues.** NBA Brier +0.0053 (z 2.35, 354 legs, 26 dates); NHL +0.0177 (z 3.61, 388 legs, 28 dates). The engine is slightly under-confident in both (+2.6 and +2.7 pp, within 1 SE). Slips stay at exactly 16 legs, ranked by engine p.
7. **Tail boosters (CLA-196 §3.10, all six sports):** per-source isotonic is worse on 14 of 18 tail tables and never significantly better, including all four MLB tables (z 0.9–3.2 worse), NCAAF (z 2.7) and NFL. The current line-relative tables keep their probabilities in every sport.
8. **Verdict: REJECT in every sport, for every selection, probability and staking use. 0 promotions across 76 tested cells.** I keep three audit-only items and a lint:
   - `model_overclaim_x` per ticket, with per-sport baselines;
   - tracked-close CLV as a post-mortem column (NBA, NHL and NCAAB only; no NFL, NCAAF or MLB close is on disk);
   - the repo-recipe lint that blocks model-minus-ask, isotonic-EV, Kelly and record-based blocks from leg selection.

---

## 1. Scope, standing rules and what is being transferred

| Standing rule | How this brief handles it |
|---|---|
| Core 6 only (NBA, NFL, NHL, NCAAB, NCAAF, MLB) | Every table is split by those six. The audit's leaderboard line (Polymarket wallets, mostly tennis and soccer) is out of scope and not analysed. The prototype flags any other sport `NON_CORE_SPORT`. |
| Protected Picks on every Kalshi parlay; `*PROT` mandatory on every YES player prop | Protected-floor evidence comes only from `*PROT` YES legs. The prototype lints any YES player prop without `*PROT` (`YES_PROP_WITHOUT_PROT`). |
| NCAAB off live tickets | NCAAB is reported for research and flagged `LIVE_EXCLUDED_SPORT`. Nothing here changes the exclusion. |
| Dabble exactly 16 legs | §4.6 changes only the ranking question, never the count. |
| Capped safer rung: switch player | No recipe here touches rung choice. CLA-196 §3.9 found NO ceilings calibrated at the ask, so there is no reason to step to a tighter rung. The prototype keeps the rule. |
| Hit probability and calibration over quote EV | Every test reports hit rate against price, calibration and Brier score. EV appears only as the thing being rejected. |
| Dollars | The ticket schema has `stake_usd`. CLA-196's half-Kelly loss ($1,137 on $65,450 staked) is quoted in dollars. |
| No look-ahead | The isotonic map was fitted on earlier dates only (CLA-475 §3). The T3 cell record uses strictly earlier dates. All rows are on or before Dec 26. |

The section's recipes, as CLA-196 converted them:

| ID | Recipe | Source | Transfer question |
|---|---|---|---|
| A | Calibrate a model and pick legs where p − ask ≥ τ | LeSingh1/edge-nba, edge-models | Does any sport have a model that is sharper than its Kalshi mid? |
| B | CLV as proof of edge | xpoes123/SharpLab | Does a tracked close exist per sport, and does CLV predict anything before the game? |
| C | Forward evidence gate and category auto-block | ryanfrigo/kalshi-ai-trading-bot | Do category records persist in any sport? |
| D | Edge gate plus half-Kelly | OctagonAI/kalshi-trading-bot-cli | Same as A, at ticket level |
| E | L2 recording and shadow-fill replay | Homerun, ayan-goel | Is a per-sport multiplier-efficiency test possible without sending RFQs? |

"Transfer" has two readings, and I test both:
- **(i)** The same recipe applied to each sport's Kalshi legs (§4.1–4.6).
- **(ii)** The same *kind* of niche open model built for each sport's own public data. Examples of the public ecosystems are nba_api and DARKO-style per-stat models, nflverse/nflfastR, MoneyPuck and Evolving-Hockey-style xG, KenPom/Torvik-style efficiency, cfbfastR/CFBD, and pybaseball/Statcast. Earlier briefs built as-of twins of most of these. §3 collects their verdicts.

I did not fetch any repository in this session. Repo descriptions come from the audit and the repo notes cited in CLA-196 §1.

---

## 2. Data and method

| Panel | File | Rows used | Dates | Sports |
|---|---|---:|---|---|
| Placed unique legs with ask, mid, model, isotonic, close | `CLA-475_scripts/rows475.jsonl` (`copy == 0`, ask in [0.50, 1)) | 4,159 with model (NBA 2,851; NHL 648; NCAAB 459; NFL 201) | Dec 3–26 | NBA, NFL, NHL, NCAAB (NCAAF 13 ticket-legs, no quote fields) |
| Placed legs with sport-class cell | `CLA-286_scripts/s2_wf_placed.jsonl` | 8,021 (NBA 5,056; NHL 1,370; NFL 860; NCAAB 680; NCAAF 55) | Oct 21–Dec 26 | five sports, no MLB |
| Graded Dabble legs | `CLA-196_scripts/wf_dabble_iso.jsonl` | 780 | Nov 1–Dec 25 | NBA 354; NHL 388; NFL 38 (1 date) |
| Research tail tables | CLA-196 §3.10 (cited, not recomputed) | 173,003 rows; 18 sources | 2010–2026 | all six, including MLB |

Definitions:
- `mdl` = max(model_p, cal_p), the production model's claimed probability.
- `iso` = the walk-forward pooled isotonic of `mdl`, fitted on placed legs of earlier dates (CLA-475 §3). It is pooled across sports, so applying it per sport is itself test (i).
- `clv` = tracked last pre-game mid − placement ask, available only where the tracker covered the leg (NBA, NHL, NCAAB props).

Statistics:
- Hit − price uses game-clustered SEs (G/(G−1) factor).
- Brier differences are paired and date-clustered.
- T3's auto-block RF1 works as follows. At date d, it blocks a `sport|class` cell that has 30 or more placed legs on strictly earlier dates and whose earlier mean (hit − ask) is below 0. "Thin" means fewer than 30 earlier legs in the cell (CLA-196 `NEW_CATEGORY`).

Known limits:
- NFL quote rows span only 8 games, so the SEs are large.
- NCAAF placed legs carry no model or quote fields.
- MLB has no Kalshi quotes and is off season until late March 2027.
- Placed legs are a selected sample (CLA-103 caution), so none of these fits is a deployable calibrator.

---

## 3. Per-sport transfer table (the core deliverable)

"Expected effect" means the effect on true leg hit probability or ticket survival, not on edge.

| Sport | Niche open-model analog | Data on disk | Measured here | Expected effect on leg hit probability | Test plan |
|---|---|---|---|---|---|
| **NBA** | edge-nba itself (NBA-native isotonic + EV). DARKO-style per-stat projections. nba_api box and lineup data | 2,851 placed unique legs with model, 5,056 placed legs, 12,886 tracked legs (CLA-196), 354 Dabble legs | Model Brier worse than mid by 0.0010 (z 4.5). +2c EV picks −2.28 pp vs ask, −1.41 vs mid. Isotonic picks −0.95. Auto-block wrong-way (+2.08). Dabble isotonic worse (z 2.35). `*PROT` 96c+ 81/81. Prior NBA twins null or already priced (CLA-117 garbage time, CLA-138…332 sub-index) | **0 to −1 pp** on any leg chosen by a repo recipe. **+0** from the audit fields, which change no leg | Forward shadow only (§7). After 20 slates, confirm `model_p_display` Brier ≥ mid. If it falls below the mid with a forward t ≥ 3.0, re-open recipe A for NBA alone |
| **NFL** | nflverse/nflfastR (EPA, CPOE, xYAC), open PFF-like charting | 860 placed legs (19 dates, 76 games); only 201 with model (8 games). Tails nfl_SD/SF/TC/TF 1999–2026 | The model is within 2c of the ask on 186 of 201 legs, so the NFL model is effectively the price. Brier +0.0021 vs mid (z 1.3). Isotonic picks −16.1 (15 legs, 2 games). Auto-block kept cells −9.45 (11 legs). `*PROT` <90c −19.0, 90–95c −14.2, 96c+ 8/8. NO ceilings −2.19 (504, SE 1.50). Tail isotonic no help (z −1.0 to +3.6). Prior: NFL micro-stat twins nearly all null; PFF snapshot leak inflates 4×+ (CLA-118); floors fail late season (CLA-105) | **0** from recipes A–D. The 96c `*PROT` floor is what separates protected legs: 96c+ ran +2.75 pp vs ask, sub-96c −14 to −19 pp vs ask (small n) | (a) `*PROT` floor by band on 15+ NFL dates (bar §8). (b) Maya hypothesis H-NFL1: NFL NO ceilings run about 2 pp below ask; test on 20+ dates with game-clustered SE before any action. (c) No recipe-A re-test until 1,000+ NFL legs with a model |
| **NHL** | MoneyPuck / Evolving-Hockey xG and GSAx; MoneyPuck starting-goalie model; hockey-scraper | 648 placed unique legs with model; 1,370 placed; 388 Dabble legs; tail table nhl_no_over | The model overclaims most here: log 0.0314 per leg, 1.87× per 20 legs. Yet its +2c picks hit +0.97 vs ask (210, SE 3.71), so the gap is noise. Isotonic picks −2.71. Brier +0.0013 vs mid. Auto-block +0.95 (null). Dabble isotonic much worse (z 3.61). Tail NO-over: raw q −1.10 pp, isotonic −0.85, both overstated above 0.97. Prior: CLA-120 xG twin fails on tail totals; CLA-110 goalie effect fading. **No `*PROT` series** | **0** from recipes. Pre-bet risk: model-priced NHL tickets overstate P(win) about 1.9× | (a) Log `model_overclaim_x` on every NHL-bearing ticket. (b) Re-test the NHL NO-over 0.97+ band, raw q against mid where a Kalshi quote exists, on 30+ dates. (c) A starting-goalie prior belongs to audit section A (EXT-002), not this section |
| **NCAAB** | KenPom/Torvik-style adjusted efficiency (CLA-119 twin matches vendor columns at 0.97–0.996), hoopR | 459 placed unique with model; 680 placed; 11,919 tracked (CLA-196); four tail tables | Everything is below price: sport-wide −2.73 pp (SE 1.88). Model Brier worst (+0.0046). Isotonic picks −7.08, isotonic −2c band −6.43. CLV ≤−2c −6.25. Auto-block both arms negative. Tail isotonic worse on all four (z 1.8–3.3). CLA-119: adjusted tempo and efficiency carry no tail signal | **Negative.** A repo model makes NCAAB legs worse. The live exclusion already removes them | Research only. Track NCAAB `model_overclaim` to see whether the model's NCAAB overclaim (2.06× per 20 legs) shrinks. No live test while the exclusion stands |
| **NCAAF** | cfbfastR / CollegeFootballData (CFBD) EPA and SP+-style ratings | 55 placed legs (5 dates, 23 games, no model or quote fields). Tail table ncaaf_no_ceiling (2,637 rows, 13 clusters) | Untestable on Kalshi legs: 54 of 55 legs sit in thin cells, and RF1 activates once. Tail table: raw q is under-confident (+1.18 pp, SE 0.30) and isotonic is worse (z 2.7) | **Unknown on Kalshi legs.** On tails, raw q is conservative, so leave it | Bowl season ends in January. Re-open in September 2027 with `NEW_CATEGORY` shadow from the first slate, and run T1–T4 after 500 legs with a model and quotes |
| **MLB** | pybaseball/Statcast, Retrosheet, Marcel/ZiPS-style projections | No Kalshi quotes; 9 unpriced placed moneylines (CLA-543). Tail tables mlb_A/D/F/R (70,876 test rows, 548 date clusters) | Tails: raw q is within 0.63 pp in every band, and isotonic is worse on all four sources (z 0.9–3.2). Prior MLB briefs (umpire, CSW, wind, quick hook, velocity, chase) are rejected or null against the mid. CLA-191: the MLB total behaves as a median | **0** on tail boosters (already calibrated). Unknown on Kalshi props | Opening Day (late March 2027) is the one true "new category" event: every MLB cell starts thin. Pre-register: (a) `NEW_CATEGORY` shadow on all MLB legs for the first 20 slates; (b) T1–T4 run once 500 MLB legs with quotes exist; (c) no MLB leg on a live ticket justified by any repo model |

---

## 4. Results

### 4.1 Recipe A (raw model) by sport: Brier score and model-gap bands (T1)

Placed unique legs, Dec 3–26, ask 50–99c.

| Sport | n | Dates | Games | Hit | Ask | Mid | Model | Brier ask | Brier mid | Brier model | Model − mid (SE), z |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|
| NBA | 2,851 | 13 | 94 | 87.27% | 88.55% | 87.25% | 88.64% | 0.1075 | 0.1068 | 0.1079 | +0.0010 (0.0002), 4.5 |
| NHL | 648 | 10 | 62 | 85.96% | 85.58% | 84.74% | 87.32% | 0.1133 | 0.1134 | 0.1147 | +0.0013 (0.0018), 0.7 |
| NCAAB | 459 | 8 | 150 | 81.48% | 84.80% | 83.80% | 86.78% | 0.1435 | 0.1435 | 0.1481 | +0.0046 (0.0040), 1.2 |
| NFL | 201 | 5 | 8 | 80.60% | 84.85% | 83.49% | 84.95% | 0.1522 | 0.1497 | 0.1518 | +0.0021 (0.0016), 1.3 |

| Sport | `mdl − ask` band | n | Games | Hit | Ask | Hit − ask pp (SE) | Hit − mid pp |
|---|---|---:|---:|---:|---:|---:|---:|
| NBA | ≤ −2c | 348 | 55 | 90.52 | 91.49 | −0.97 (1.87) | +0.61 |
| NBA | flat | 2,123 | 94 | 87.52 | 88.67 | −1.16 (0.84) | +0.18 |
| NBA | **≥ +2c (EV picks)** | 380 | 65 | 82.89 | 85.18 | **−2.28 (2.09)** | −1.41 |
| NHL | ≤ −2c | 11 | 11 | 90.91 | 84.73 | +6.18 (9.58) | +6.91 |
| NHL | flat | 427 | 56 | 88.06 | 88.12 | −0.06 (1.80) | +0.81 |
| NHL | **≥ +2c** | 210 | 44 | 81.43 | 80.46 | +0.97 (3.71) | +1.75 |
| NCAAB | ≤ −2c | 65 | 45 | 84.62 | 89.58 | −4.97 (5.41) | −3.97 |
| NCAAB | flat | 217 | 115 | 82.95 | 85.76 | −2.81 (3.09) | −1.85 |
| NCAAB | **≥ +2c** | 177 | 80 | 78.53 | 81.88 | −3.34 (4.45) | −2.30 |
| NFL | ≤ −2c | 6 | 2 | 83.33 | 90.50 | −7.17 (7.11) | −4.17 |
| NFL | flat | 186 | 8 | 80.11 | 85.29 | −5.18 (3.98) | −3.84 |
| NFL | ≥ +2c | 9 | 1 | 88.89 | 71.89 | +17.0 (one game) | +17.6 |

Reading:
- **The share of legs where the model disagrees is a sport property.** It is 4% of NFL legs, 13% of NBA, 32% of NHL and 39% of NCAAB. The more the model disagrees, the worse its Brier score relative to the mid, except in NHL, where the disagreement is pure noise: its +2c legs hit at their ask.
- No sport shows the recipe's premise, which is that the model's "edge" legs beat their price.
- The NFL +2c cell (9 legs, one game) is the only positive cell. It is a single-game cluster and is not evidence.

### 4.2 Recipe A (isotonic) and recipe B (CLV) by sport (T2)

| Sport | Isotonic − ask band | n | Games | Hit − ask pp (SE) |
|---|---|---:|---:|---:|
| NBA | ≤ −2c / flat / **≥ +2c** | 1,340 / 1,127 / 262 | 91 / 90 / 68 | −1.26 (1.10) / −1.12 (0.94) / **−0.95 (2.20)** |
| NHL | ≤ −2c / flat / **≥ +2c** | 186 / 239 / 79 | 38 / 43 / 26 | −1.26 (2.65) / +0.98 (2.22) / **−2.71 (4.21)** |
| NCAAB | ≤ −2c / flat / **≥ +2c** | 120 / 100 / 117 | 70 / 71 / 64 | −6.43 (4.02) / −2.96 (3.38) / **−7.08 (5.01)** |
| NFL | ≤ −2c / flat / **≥ +2c** | 118 / 68 / 15 | 8 / 7 / 2 | −4.27 (4.97) / −1.60 (4.24) / **−16.07 (10.04)** |

The pooled map does not transfer. In every sport its pick band is at or below the price. In NFL, the sport where the map has least training data, it is worst.

| Sport | CLV (close mid − ask) | n | Hit − ask pp (SE) |
|---|---|---:|---:|
| NBA | ≤ −2c / flat / ≥ +2c | 248 / 1,337 / 40 | +0.67 (1.97) / −0.60 (0.87) / +2.25 (5.32) |
| NHL | ≤ −2c / flat | 32 / 315 | **+12.53 (3.28)** / −0.33 (2.92) |
| NCAAB | ≤ −2c / flat / ≥ +2c | 75 / 373 / 9 | −6.25 (5.02) / −1.13 (2.30) / −9.78 (15.7) |
| NFL, NCAAF, MLB | — | 0 | no tracked close on disk |

CLV does not sort legs the way SharpLab assumes in any sport.
- In NBA and NHL, legs whose price fell after placement hit **above** their ask. The NHL figure (+12.5 pp, 32 legs) is the CLA-475 mean-reversion effect.
- In NCAAB, falling-price legs hit 6.3 pp below.

The sign differs by sport, and the field is known only after the game. So CLV stays a post-mortem column, labelled noisy, in the three sports that have a tracked close.

### 4.3 Recipe C: category auto-block and thin-cell flag by sport (T3)

Placed legs, Oct 21–Dec 26. Cells are `sport|class`. The walk-forward rule RF1 (≥ 30 earlier legs, earlier mean hit − ask < 0) is defined in §2.

| Sport | All legs, hit − ask (SE) | RF1 blocked, non-`*PROT` | RF1 kept, non-`*PROT` | Thin (<30 earlier), non-`*PROT` | Mature, non-`*PROT` |
|---|---|---|---|---|---|
| NBA | 5,056: −0.13 (0.59) | 1,107: **+2.08 (1.10)** | 2,927: +0.16 (0.74) | 316: −0.97 (2.45) | 4,034: +0.69 (0.60) |
| NHL | 1,370: +0.63 (1.14) | 252: +0.95 (2.08) | 969: +0.48 (1.44) | 149: +1.06 (3.42) | 1,221: +0.57 (1.20) |
| NFL | 860: −2.78 (1.78) | 522: −0.27 (1.78) | 11: −9.45 (19.7) | 243: −3.32 (2.46) | 533: −0.46 (1.79) |
| NCAAB | 680: −2.73 (1.88) | 443: −1.29 (2.12) | 57: −10.33 (7.05) | 180: −3.88 (4.21) | 500: −2.32 (2.03) |
| NCAAF | 55: −4.25 (6.30) | 1 leg | 0 | 54: −4.52 (6.40) | 1 leg |

- **RF1 is wrong-way or null in every sport.** In NBA, the largest sample, the cells it would have blocked beat their asks by 2.1 pp. This repeats CLA-196 §3.12's finding that category records do not persist, now sport by sport.
- **The thin-cell flag points the expected way in NBA, NFL and NCAAB but is significant in none.** NFL thin minus mature is −2.9 pp, with a combined SE of about 3.0. NHL thin cells ran *above* price. CLA-475 already showed that at ticket level the flag rescues no more tickets than random (43 against 44.67) and cuts winning boosters. It stays a shadow field. Its real use is season openings: NCAAF in September and all of MLB in late March.

### 4.4 Class and `*PROT` price band by sport (T4)

| Sport | Class | n | Dates | Hit | Ask | Hit − ask pp (SE) |
|---|---|---:|---:|---:|---:|---:|
| NBA | `*PROT` YES 96c+ | 81 | 5 | 100.0 | 97.51 | +2.49 (0.16) |
| NBA | `*PROT` YES 90–95c | 273 | 6 | 85.71 | 92.37 | **−6.65 (2.32)** |
| NBA | `*PROT` YES <90c | 352 | 7 | 79.55 | 83.87 | −4.32 (2.40) |
| NFL | `*PROT` YES 96c+ | 8 | 2 | 100.0 | 97.25 | +2.75 (0.74) |
| NFL | `*PROT` YES 90–95c | 18 | 3 | 77.78 | 92.00 | −14.22 (8.69) |
| NFL | `*PROT` YES <90c | 58 | 4 | 63.79 | 82.78 | **−18.99 (9.30)** |
| NBA | NO ceiling | 2,055 | 23 | 89.20 | 88.66 | +0.54 (0.82) |
| NHL | NO ceiling | 1,087 | 16 | 87.21 | 86.05 | +1.16 (1.33) |
| NFL | NO ceiling | 504 | 9 | 83.73 | 85.92 | −2.19 (1.50) |
| NBA | standard YES prop | 1,673 | 34 | 85.24 | 84.87 | +0.37 (1.01) |
| NFL | standard YES prop | 192 | 15 | 73.44 | 75.34 | −1.91 (3.54) |
| NHL | standard YES prop | 48 | 9 | 62.50 | 60.79 | +1.71 (6.10) |
| NBA | line YES / line NO | 341 / 281 | 21 / 15 | 82.70 / 85.41 | 80.93 / 84.94 | +1.77 (3.03) / +0.47 (2.65) |
| NHL | line YES / line NO | 79 / 156 | 11 / 15 | 82.28 / 79.49 | 81.63 / 82.92 | +0.65 (4.55) / −3.43 (3.42) |
| NFL | line YES / line NO | 61 / 19 | 10 / 5 | 77.05 / 84.21 | 70.28 / 84.00 | +6.77 (7.22) / +0.21 (8.18) |
| NCAAB | line YES / line NO | 345 / 330 | 13 / 10 | 79.42 / 85.76 | 83.13 / 87.66 | −3.71 (3.29) / −1.90 (2.10) |
| NCAAF | line YES / line NO | 41 / 14 | 5 / 2 | 85.37 / 78.57 | 87.22 / 89.86 | −1.85 (7.71) / −11.29 (11.4) |

**Protected star floors:**
- Across NBA and NFL, `*PROT` YES at 96c+ went 89 of 89, which matches CLA-286.
- Below 96c, both sports run well under their asks.
- Every 96c+ `*PROT` leg won without any model or calibrator, so no repo recipe can add hit probability to protected floors.
- The live NFL `*PROT` sample is 4 dates, so NFL's evidence is directional (CLA-543 §5).

**NO ceilings** are at or above their ask in NBA and NHL. NFL's −2.19 pp (z about −1.5, 9 dates) is the only weak spot. I log it as Maya hypothesis H-NFL1, not as a rule.

### 4.5 Model overclaim per sport (T6), the one transferable audit field

| Sport | n | Mean log(model ÷ mid) per leg | 20-leg ticket overclaim | Mean log(ask ÷ mid) per leg | 20-leg spread cost | log(hit rate ÷ mean mid) |
|---|---:|---:|---:|---:|---:|---:|
| NBA | 2,851 | 0.0162 | 1.38× | 0.0149 | 1.35× | +0.0002 |
| NFL | 201 | 0.0180 | 1.43× | 0.0162 | 1.38× | −0.0352 |
| NHL | 648 | 0.0314 | 1.87× | 0.0099 | 1.22× | +0.0143 |
| NCAAB | 459 | 0.0362 | 2.06× | 0.0121 | 1.27× | −0.0281 |

- **NBA:** the model sits about on the ask, and realized hits match the mid to within 0.02%.
- **NHL:** the model claims about 2% per leg more than the mid. Realized hits ran *above* the mid (+1.4%), so the NHL mid is, if anything, conservative.
- **NFL and NCAAB:** realized hits ran 2.8–3.5% below the mid per leg on these placed samples. NFL rests on 8 games.

The ticket audit line therefore needs per-sport baselines. A fixed threshold would fire on every NHL ticket and almost never on NBA tickets. Because CLA-475 measured 1.72× in aggregate, the prototype warns at 1.50×.

### 4.6 Dabble per league (T5)

| League | Legs | Dates | Hit | Engine p | Gap pp (SE) | Brier engine | Brier per-league isotonic | Isotonic − engine, z | Engine p ≥ 0.80: n, hit vs p |
|---|---:|---:|---:|---:|---:|---:|---:|---|---|
| NBA | 354 | 26 | 65.54% | 62.95% | +2.59 (3.11) | 0.2150 | 0.2204 | +0.0053, 2.35 | 46, 91.3% vs 88.3% |
| NHL | 388 | 28 | 70.88% | 68.21% | +2.66 (2.57) | 0.1948 | 0.2125 | +0.0177, 3.61 | 53, 92.5% vs 87.8% |
| NFL | 38 | 1 | 71.05% | 58.77% | — | 0.2149 | 0.2273 | one date | 0 |

The edge-nba isotonic step does not transfer to Dabble in either league with data, and it is worst in NHL. Slips stay at exactly 16 legs, ranked by engine p. CLA-088 found unmodeled legs were the best, so the lever is the leg pool.

### 4.7 Tail-total and spread boosters by sport (cited from CLA-196 §3.10)

| Sport | Sources | Raw q gap at q ≥ 0.90 | Isotonic vs raw Brier |
|---|---|---|---|
| MLB | A, D, F, R (70,876 rows) | −0.46 to +0.34 pp | worse on all 4 (z 0.9–3.2) |
| NFL | SD, SF, TC, TF (43,832) | −0.03 to +0.65 | worse or equal (z −1.0 to 3.6) |
| NCAAB | 4 sources (17,655) | −0.72 to +0.37 | worse on all 4 (z 1.8–3.3) |
| NCAAF | no_ceiling (2,637) | +1.18 (raw is conservative) | worse (z 2.7) |
| NBA | 4 sources (849) | +0.99 to +3.34 | mixed, none significant |
| NHL | no_over (2,646) | −1.10 (overstated above 0.97) | worse (z 1.0) |

Independent extreme tail-total and spread boosters keep their current line-relative tables in all six sports. The NHL NO-over 0.97+ overstatement is the one band to watch (test plan in §3). The fix there is a band cap, not a calibrator.

### 4.8 Recipe D (EV and Kelly gate) and recipe E (shadow fill)

- **D:** Ticket-level evidence is cross-sport by construction, because tickets mix sports. CLA-475 found that a "model EV ≥ 1" gate passed 99 tickets ($188.97 staked) and won 0, against 3.52 expected at the mid. No placed ticket was +EV at the mid. §4.5 adds the per-sport reason: NHL and NCAAB legs inflate model EV about 1.6× more than NBA legs, so a Kelly gate would tilt stakes toward the sports with the worst overclaim. **REJECT in every sport.** Stakes stay flat dollar amounts set by Blaine.
- **E:** Shadow-fill replay is still not testable in any sport. Kalshi combos are priced by RFQ, research workers may not create or accept RFQs, and no per-sport L2 depth is on disk. The per-sport multiplier-efficiency question already has its own shadow line: CLA-384 R-EFF (rank by `ln(mid)/ln(ask)`) and CLA-290 ($0.40 per $1 on large tickets). Nothing here adds to them.

### 4.9 Right-tail breakouts

No recipe in this section models right tails, so the expected effect on breakout legs is zero in every sport. The per-stat decay idea (DARKO, audit section A item 1) and the median-to-mean inversion (Unabated, section B item 5) belong to other headings. CLA-082 found NBA right-tail panels null against asks.

---

## 5. Impact matrix (the brief's priority list × sport)

| Priority | NBA | NFL | NHL | NCAAB | NCAAF | MLB |
|---|---|---|---|---|---|---|
| Protected star floors | 0 from recipes; 96c floor holds (81/81) | 0 from recipes; 96c floor directional (8/8) | no `*PROT` series | no `*PROT` series | no `*PROT` series | no `*PROT` series |
| Right-tail breakouts | 0 | 0 | 0 | 0 | 0 | 0 |
| Tail-total / spread boosters | keep table | keep table | keep table; watch 0.97+ NO-over | research only | keep table (conservative) | keep table |
| Dabble 16-leg accuracy | engine > isotonic (z 2.35) | 1 date, untestable | engine > isotonic (z 3.61) | not on Dabble panel | none | none |
| Combo multiplier efficiency | not testable (RFQ) | same | same | same | same | same |
| Pre-bet audit | overclaim baseline 1.38×/20 legs | 1.43× | 1.87× | 2.06× (live-excluded) | no model data | no model data |
| Post-mortem audit | CLV column (noisy) | no close | CLV column (mean-reverting) | CLV column | no close | no close |

---

## 6. Verdict table

| Recipe | NBA | NFL | NHL | NCAAB | NCAAF | MLB |
|---|---|---|---|---|---|---|
| A. Isotonic/model + EV selection | REJECT (z 4.5) | REJECT (thin) | REJECT | REJECT | untestable → REJECT by default | untestable → REJECT by default |
| B. CLV as edge proof | post-mortem only | no data | post-mortem only | post-mortem only | no data | no data |
| C. Category auto-block | REJECT (wrong-way +2.08) | REJECT | REJECT | REJECT | never activates | n/a |
| C'. Thin-cell flag | shadow | shadow | shadow | shadow | shadow from Sep 2027 | shadow from Opening Day 2027 |
| D. EV/Kelly gate | REJECT | REJECT | REJECT | REJECT | REJECT | REJECT |
| E. Shadow-fill replay | not testable | not testable | not testable | not testable | not testable | not testable |

"REJECT by default" means that with no data, a repo model cannot meet the forward t ≥ 3.0 bar. It is not evidence that the model is wrong.

---

## 7. Implementable output

### 7.1 Feature definitions

| Field | Definition | Use |
|---|---|---|
| `leg_p` | tight-quote Kalshi mid (spread ≤ 5c), re-quoted just before placement | the leg probability in every sport |
| `model_p_display` | max(model_p, cal_p) | display only, never admission, ranking or stake |
| `model_gap_c` | (`model_p_display` − ask) × 100 | display only |
| `log_overclaim` | ln(`model_p_display` ÷ mid) | audit |
| `log_overclaim_vs_sport_base` | `log_overclaim` − baseline (NBA 0.0162, NFL 0.0180, NHL 0.0314, NCAAB 0.0362; NCAAF and MLB none) | audit; flags legs where the model is unusually far from its sport's norm |
| `model_overclaim_x` (ticket) | exp(Σ `log_overclaim`) | `MODEL_OVERCLAIM_WARN` at ≥ 1.50 |
| `prot_floor_ok` | `*PROT` YES and ask ≥ 0.96 | existing rule, carried |
| `clv_c_postmortem` | (tracked last pre-game mid − ask) × 100 | post-mortem only; status `NO_CLOSE_DATA` for NFL and NCAAF, `OFF_SEASON` for MLB |
| `NEW_CATEGORY` | fewer than 30 earlier placed legs in the `sport|class` cell, not `*PROT` | shadow only |

### 7.2 Lint (hard, pre-bet)

The lint fails a ticket if any of the following holds:

1. A selection reason contains model-minus-ask, isotonic EV, Kelly, category record or auto-block (`REPO_RECIPE_IN_SELECTION`).
2. Any leg is outside the core 6 (`NON_CORE_SPORT_LEG`).
3. A YES player prop is not `*PROT` (`YES_PROP_WITHOUT_PROT`).
4. A `*PROT` YES leg is under 96c (`PROT_YES_BELOW_96C`).
5. An NCAAB leg is on a live ticket (`NCAAB_LEG_ON_LIVE_TICKET`).

Lint items 3–5 restate existing standing rules. Only item 1 is new.

### 7.3 Prototype

The prototype is `CLA-567_scripts/cla567_xsport_repo_audit.py`. It is unexecuted, uses only the standard library, and has a `--selftest`. Pseudocode:

```
for leg in pool:
    row.leg_p          = leg.mid
    row.model_display  = max(leg.model_p, leg.cal_p)
    row.log_overclaim  = ln(row.model_display / leg.mid)
    row.flags         += NON_CORE_SPORT if sport not in CORE6
                       + LIVE_EXCLUDED_SPORT if sport == ncaab
                       + NEEDS_PROT_TWIN if YES player prop and not *PROT
                       + PROT_BELOW_96C if *PROT YES and ask < 0.96
ticket.model_overclaim_x = exp(sum(row.log_overclaim))
ticket.warn  = MODEL_OVERCLAIM_WARN if overclaim >= 1.50
ticket.lint  = repo-recipe reasons + flags above
ticket.p_win_mid = prod(row.mid)        # the number shown to Blaine
```

Usage, after review: `python3 -I cla567_xsport_repo_audit.py --selftest`, then `--legs pool.json --slate 2026-12-28 --label D28 --stake-usd 2.50 --reason rank_by_mid --out shadow.jsonl`.

### 7.4 Shadow-output schemas

`cla567_xsport_repo_audit.v1` (one per leg): `slate_date, ticker, side, sport, game, ask, mid, leg_p, model_p_display, model_gap_c, log_overclaim, log_overclaim_vs_sport_base, prot, prot_floor_ok, clv_c_postmortem, clv_status, flags[]`.

`cla567_xsport_repo_ticket.v1` (one per ticket): `slate_date, label, stake_usd, n_legs, sports[], p_win_mid, ask_product, model_overclaim_x, lint[], warn[], lint_pass`.

Results are joined only in the nightly post-mortem, and never for dates under the holdout lock.

---

## 8. Promotion criteria

No item here is proposed for live use. These are the bars for any later attempt.

| Item | Bar to promote | Kill rule |
|---|---|---|
| Recipe A in any single sport | Forward walk-forward on ≥ 20 slates and ≥ 1,000 legs in that sport. `model_p` Brier below the mid with paired date-clustered t ≥ 3.0, beating the mid on ≥ 70% of slates. Counted in the ledger, one untouched holdout, then Blaine's yes | Brier ≥ mid on the first 10 forward slates |
| Thin-cell flag as a veto | Forward ticket-level rescue ratio ≥ 1.5 against the exact random-drop null, with t ≥ 3.0 on leg hit − mid, at season openings (MLB 2027, NCAAF 2027) | rescue ratio < 1.0 after 10 slates |
| `MODEL_OVERCLAIM_WARN` as a display line | Already audit-only. Needs Blaine's yes to appear in the pre-bet summary. No selection effect | — |
| H-NFL1 (NFL NO ceilings below ask) | ≥ 20 NFL dates, game-clustered t ≤ −3.0 against the mid, holding in both halves of the sample | |t| < 1.5 after 20 dates |
| NHL NO-over 0.97+ band cap | ≥ 30 dates with a Kalshi quote; hit − mid t ≤ −3.0 | gap within 1 SE |

---

## 9. Multiple-testing ledger

There are 76 cells in 9 families, listed in `CLA-567_scripts/multiple_testing_ledger.jsonl`:

- T1 Brier: 4 cells.
- T1 gap bands: 12.
- T2 isotonic bands: 12.
- T2 CLV bands: 8.
- T3 auto-block: 5.
- T3 thin-cell: 5.
- T4 class × sport: 23 (descriptive).
- T5 Dabble: 3.
- T6 overclaim: 4 (descriptive).

The best "positive" cells are both explained: NFL +2c (+17 pp) is one game, and NHL CLV ≤ −2c (+12.5 pp, 32 legs) is post-game mean reversion. The family total for this section is now 87 (CLA-475) + 76 = 163 cells, with 0 promotions.

---

## 10. Verified, hypothesised, and not verified

- **Verified (computed here):** every number in §4.1–4.6, from the files in §2.
- **Cited, not recomputed:** §4.7 tail tables (CLA-196 §3.10), the ticket EV gate (CLA-475), the `*PROT` series coverage by sport (CLA-543), and the per-sport twin verdicts (CLA-117, 118, 119, 120, 105, 110, 191).
- **Hypotheses for Maya:** H-NFL1 (NFL NO ceilings about 2 pp under ask); NHL mid conservative (+1.4% hit over mid per leg, 62 games).
- **Not verified:**
  - No repository was fetched.
  - The NCAAF and MLB Kalshi-leg behaviour is unknown: no model or quote data.
  - The NFL quote rows span 8 games.
  - The pooled isotonic is CLA-475's fit. I did not refit per sport, because no sport except NBA has the ≥ 200 earlier legs the fit needs.

---

## 11. Reproduction

From `research/claude_architect/reports/`, run the six inline `jq` commands in `CLA-567_scripts/README.md`. Each writes its `t*_out.jsonl` file in under a few seconds. No other input is needed.
