# CLA-469: Failure-mode and post-mortem review, A. Modeling & Features

Claude Architect worker 5, December 27, 2026, 11:05 to about 11:35 PM PT. This is research only. No bets were placed, no RFQs were sent, no production code was edited, no daemon was touched, no SQLite database or `-wal`/`-shm` file was opened, and nothing was committed or pushed. No result from a game dated December 27, 2026 or later was read. Every placed leg used here carries a `26DEC26`-or-earlier ticker date token. The CLA-453 extract this builds on checked that, and the CLA-110 goalie table ends on December 22.

Scripts, extracts and outputs: `research/claude_architect/reports/CLA-469_scripts/`. The README lists every program exactly as it ran. `python3` needed approval in this session, so every number below comes from single-line `jq` programs. The Python prototype in section 9 has **not been executed**. The jq stages are the reference implementation.

Scope: the core 6 sports only. NBA and NHL dominate the placed legs, and the four modelling gaps in the reference audit are NBA and NHL features. No soccer, tennis or UFC rows exist in any input.

---

## 0. Bottom line

The reference audit (`research/discovery/external_models_gap_audit_2026-12-23.md`, section A) lists four modelling gaps: (1) DARKO-style per-stat decay half-lives, (2) an NHL starting-goalie probability model, (3) talent-adjusted xG, and (4) Dimers-style team-total anchoring with usage-surge recalibration. I tested gaps 1, 2 and 4 against the 277 graded placed Kalshi tickets (Dec 3–26; 10,953 ticket-legs, 5,524 unique legs, 1,648 missed placements, 4 clean tickets). I also checked each one on the passed-leg universe. Gap 3 could not be tested with the data on disk (section 5).

1. **None of the three modelling features would have rescued a placed ticket beyond what a random drop of the same legs would rescue.** The ticket rescues are 0, 0, 0, 2 and 0 for the five feature vetoes, against random-drop expectations of 0.35, 0.04, 0.18, 1.78 and 0.29. The only rule in this review that rescues tickets is the existing `*PROT` YES under-96c rule (C2): 26 rescued against 8.85 by random drop. Adding any modelling veto on top of C2 rescues no further tickets. Even so, most C2 rescues leave 1.0x–4x tickets (section 7).
2. **Gap 1 (per-stat half-lives).** The DARKO pattern replicates on 2026-27 NBA box scores. Minutes are best tracked with a **2-game half-life**. Per-minute points and rebound rates are best tracked with an **80-game half-life** (season to date), and assists with a 10–20-game one. On held-out December games the 2-game minutes estimate beats our equal-weight last-10 window (MSE 51.1 vs 56.4, paired z −4.9), and the long-window rates beat last-10 too (z −2.7 to −4.0). But the **production minutes forecast already beats the 2-game half-life** (MSE 32.2 vs 35.8, z −3.0, 1,058 player-games). At leg level, a walk-forward offset built from the half-life projection does not move Brier (0.12607 vs mid 0.12601 on 3,420 late-December legs). **Verdict: priced and already in production. Do not build.**
3. **The one live lead from gap 1 is a disagreement flag, and it is shadow only.** On YES legs, when the half-life projection and the production mean disagree by more than 0.25 SD *in either direction*, placed legs missed badly: 81 unique legs at 74.1% vs mid 85.7% (z −2.12), and 257 placements at 68.6% vs ask 84.9%. Passed (unplaced) legs with the same flag were on price: 666 legs at 79.3% vs 79.7%. The universe effect appears only in the late half (Dec 15–25: −5.6 pp, z −1.96; early half +0.5 pp), and a walk-forward offset learned on the early half does not improve late Brier. This is a post-hoc U-shape. It goes in the shadow log, not in a gate.
4. **Gap 2 (starting goalie).** A three-variable listing-time prior (opponent on the second night of a back-to-back × the No.1 goalie's share of the last 10 starts) is calibrated out of sample on 2026-27 (1,040 team-games, Brier 0.2182 vs 0.2481 base rate). But knowing who started, even with the realised starter used as an oracle, **does not hurt the legs we bet**. Placed NHL skater NO legs facing a backup goalie hit *better* than price (314 legs, 86.6% vs 82.8%, z +2.29). The universe is flat (963 legs, +1.3 pp, z 0.99). A backup-goalie veto would have removed 747 winning placements to catch 85 misses (excess miss −22.7). **Verdict: build the prior only as a simulation input. No veto.**
5. **Gap 4 (team-total anchoring).** Summing as-of player projections scaled to 240 minutes gives a team total with MAE 9.80 points, against 8.81 for the market team total. The market residual does not load on the player-sum gap (slope 0.061, 512 team-games). Points legs on teams where the market total exceeds the player sum by 5%+ show the expected direction (NO −2.7 pp, YES +4.2 pp), but both are near z ±1 and placed legs show nothing. The veto would remove 86 winners to catch 8 misses. **Verdict: null. Do not add a reconciliation constraint for Kalshi legs.**
6. **Dabble 16-leg accuracy.** Only 46 of the 362 graded Dabble NBA legs (Nov 28–Dec 11) join to box-score histories. They hit 56.5% vs model 59.9%. That is too few to test any feature. Dabble accuracy is limited by its ~0.60 per-leg probabilities (0.60^16 ≈ 0.03%), not by any feature tested here.

**What would have raised ticket hit rates:** nothing new from the modelling-features family. The findings stand as they were: keep C2 (no `*PROT` YES under 96c), keep NCAAB off live tickets, and cut leg reuse across tickets (CLA-450/452/455/457). The two outputs of this brief are a priced-and-closed verdict on gaps 1, 2 and 4 and one pre-registered shadow flag (`F_HLDIS_YES`).

---

## 1. Data and method

| Input | Rows | Role |
|---|---:|---|
| `CLA-453_scripts/legs453.jsonl` | 10,953 graded ticket-legs, 277 tickets, Dec 3–26 | Placed tickets with placement ask, bid, mid, `prot_below_96` |
| `CLA-058_scripts/box_full.jsonl` | 344 NBA games, Oct 20–Dec 25 PT | Box scores (minutes, points, rebounds, assists) for half-life features |
| `CLA-053_scripts/nba_panel_box.jsonl` | 13,215 tracked Kalshi NBA legs, Dec 3–25 | Universe of placed and passed NBA legs, with production `mean`, `sd`, `fpm`, `cp`, last pre-tip ask and bid, and result |
| `CLA-078_scripts/nba_2027_ou.jsonl` | 344 games | ESPN pick-centre total and home spread |
| `CLA-110_scripts/tg.jsonl` | 3 seasons of NHL team-games, through Dec 22, 2026 | Starter, No.1 identity, back-to-back flags |
| `CLA-264_scripts/panel_cls.jsonl` | 2,429 NHL tracked legs (points only) | NHL universe |
| `CLA-057_scripts/dataset_a_dedup.jsonl` | 1,847 NHL settled ledger contracts that join to the goalie table | A wider NHL contract set (ask only) |
| `CLA-055_scripts/legs_graded.jsonl` | 704 graded Dabble legs, 44 slips | Dabble check |

Rules followed:
- **As-of features only.** Every half-life feature for a game uses that player's earlier games this season and nothing from the game itself. The goalie prior uses the team's earlier starts and a cell table fitted on the 2024 and 2025 seasons only. The team-total anchor uses the closing total and spread plus as-of player projections.
- **One known look-ahead.** The team anchor sums over players who dressed. The inactive list is public about 30 minutes before tip, so this is near-pregame information, but it is not strictly listing-time. The anchor was null anyway.
- **Price reference.** Mid at placement for placed legs. The last pre-tip mid for universe legs. Ask only for the ledger contract set (`dsa`), which has no bid. Results are shown as hit − price in percentage points, with a z built from date-clustered residuals.
- **Walk-forward.** Half-life selection was trained on Oct 20–Nov 30 and tested on Dec 1–25. Leg offsets were trained on Dec 3–14 and tested on Dec 15–25. The goalie prior was trained on the 2024 and 2025 seasons and tested on 2026-27.
- **Ticket counterfactual.** A rule rescues a ticket when every missed leg on it is flagged. The random-drop control is the expected number of tickets rescued if the same number of legs were dropped at random from each ticket: Σ C(L−m, f−m)/C(L, f) for a ticket with L legs, m misses and f flagged legs.

---

## 2. Gap 1: per-stat decay half-lives (DARKO)

### 2.1 Feature definitions (exact)

For player *i* before game *t*, let the earlier dressed games this season be indexed j = 1…n, oldest first. Age is a_j = n − j, so the latest game has age 0.

- Minutes estimate: `m_hl(h) = Σ w_j·min_j / Σ w_j` with w_j = 0.5^(a_j / h), over all dressed games. A DNP-CD counts as 0 minutes. Games missed while not dressed are absent from the box and are skipped.
- Per-minute rate for stat s: `r_hl(s, h) = Σ w_j·s_j / Σ w_j·min_j`, over games with min > 0.
- Baseline: `m10` is the equal-weight mean of the last 10 dressed games, and `r10(s)` is the sum of s over the sum of minutes in the last 10 played games.
- Half-life grid: minutes h ∈ {2, 5, 10, 20, 40} games; rates h ∈ {5, 10, 20, 40, 80} games.
- Projection: `phl(s) = m_hl(2) × r_hl(s, h*_s)`, with h*_pts = 80, h*_reb = 80 and h*_ast = 10, all chosen on the training window.
- Disagreement with production: `E = (phl − mean_prod) / sd_prod`. Side-signed adversity is `adv = −E` for YES and `+E` for NO. The disagreement flag is `|E| > 0.25`.

### 2.2 Half-life selection, walk-forward (`p1_halflife_selection.json`, `p1b_halflife_paired.json`)

Rows: 9,545 player-game rows. Scored rows need at least 5 earlier games; rate rows also need 10+ minutes and 5+ earlier played games.

| Target | Train MSE by h (Oct 20–Nov 30) | Test MSE by h (Dec 1–25) | L10 test | Best h (train) | Test gain vs L10 (paired, date-clustered) |
|---|---|---|---:|---|---|
| Minutes (n 3,278 / 3,285) | 48.66, 50.03, 51.16, 51.87, 52.26 | **51.13**, 53.41, 56.13, 57.99, 59.04 | 56.35 | 2 | −5.22 (SE 1.07, z −4.9) |
| Points given minutes (2,294 / 2,400) | 30.92, 30.50, 30.35, 30.29, **30.27** | 28.08, 27.80, 27.78, 27.80, **27.82** | 28.66 | 80 | −0.84 (SE 0.23, z −3.6) |
| Rebounds given minutes | 5.502, 5.448, 5.432, 5.427, **5.425** | 5.094, 5.028, 5.016, 5.015, **5.016** | 5.144 | 80 | −0.127 (SE 0.048, z −2.7) |
| Assists given minutes | 3.281, 3.266, **3.266**, 3.267, 3.269 | 3.140, 3.089, **3.074**, 3.069, 3.068 | 3.193 | 10 (tie with 20) | −0.119 (SE 0.030, z −4.0) |

Minutes h grid: 2/5/10/20/40. Rate h grid: 5/10/20/40/80.

This replicates the DARKO claim: role (minutes) decays in about 2 games, and skill rates should be averaged over the whole season (the season is only about 30 games old, so h = 80 is close to an equal-weight season average). Our equal-weight last-10 window is the wrong shape for both parts: it is too slow for minutes and too fast for rates.

### 2.3 But production minutes already beat the 2-game half-life (`p8_minutes_forecast_mse.json`)

On 1,058 unique player-games that carry a tracked Kalshi leg and a production minutes forecast (`fpm`):

| Estimator | MSE vs realised minutes |
|---|---:|
| Production `fpm` | **32.24** |
| Blend (fpm + m_hl(2))/2 | 32.55 |
| m_hl(2) | 35.76 |
| L10 | 37.26 |
| Season mean (h = 40) | 40.77 |

fpm − m_hl(2) = −3.53 (date-clustered SE 1.17, z −3.0). The production minutes model already uses news and recency that a box-score half-life cannot see. Blending in the half-life makes it slightly worse.

### 2.4 Leg level: no information beyond mid (`p2_hl_disagreement.json`)

Universe: 7,735 tracked NBA points, rebounds and assists legs priced at mid ≥ 0.50, with features (Dec 3–25; threes excluded because box_full lacks threes). Overall: hit 82.9% vs mid 82.3% (z 1.03). The half-life projection sits close to the production mean (mean E −0.028, SD of E 0.239).

| Side | adv bin | n | Hit | Mid | Hit − mid | z |
|---|---|---:|---:|---:|---:|---:|
| NO | < −0.5 (HL favourable) | 156 | 85.3 | 83.2 | +2.1 | 0.62 |
| NO | −0.5 to −0.25 | 646 | 85.9 | 84.4 | +1.5 | 0.84 |
| NO | −0.25 to 0.25 | 3,562 | 83.8 | 83.0 | +0.8 | 1.70 |
| NO | 0.25 to 0.5 | 434 | 79.0 | 80.8 | −1.7 | −0.58 |
| NO | > 0.5 (HL adverse) | 55 | 85.5 | 78.7 | +6.7 | 1.28 |
| YES | < −0.5 (HL favourable) | 35 | 77.1 | 81.6 | −4.5 | −0.58 |
| YES | −0.5 to −0.25 | 284 | 80.6 | 82.9 | −2.3 | −0.85 |
| YES | −0.25 to 0.25 | 2,135 | 82.6 | 81.7 | +0.9 | 0.98 |
| YES | 0.25 to 0.5 | 329 | 77.2 | 78.5 | −1.3 | −0.64 |
| YES | > 0.5 (HL adverse) | 99 | 78.8 | 78.9 | −0.2 | −0.04 |

Walk-forward offset `logit(p) = logit(mid) + β·adv`: β fitted on Dec 3–14 = +0.096 (4,315 legs; the sign is *opposite* to the hypothesis). Late-half Brier (3,420 legs): mid 0.12601, offset 0.12607, production cp 0.12603. **Null.**

The minutes component alone (production fpm vs m_hl(2)) is also null. On YES legs where recent minutes run 4+ above the forecast, 41 legs hit 73.2% vs 80.9% (z −1.23). Where they run 8+ below it, 66 legs hit 77.3% vs 81.6% (z −0.71). On NO legs every minutes bin is within ±3 pp.

### 2.5 The disagreement lead (U-shape on YES legs) (`p11_placed_hl_pooled.json`, `p12_disagreement_wf.json`)

On placed YES legs (each `*PROT` ticker mapped to its standard twin for features; 561 unique legs), the gap opens on *both* sides of agreement:

| Placed YES, unique legs | n | Hit | Price | Hit − price | z | Brier (price) |
|---|---:|---:|---:|---:|---:|---:|
| adv < −0.25 (HL more bullish than production) | 59 | 78.0 | 86.8 | −8.9 | −1.65 | 0.175 |
| −0.25 to 0.25 (agree) | 443 | 84.4 | 86.2 | −1.7 | −1.11 | 0.128 |
| 0.25 to 0.5 (HL more bearish) | 52 | 71.2 | 84.0 | −12.8 | −1.89 | 0.212 |
| > 0.5 | 7 | 85.7 | 80.7 | +5.0 | 0.66 | 0.084 |

Placed NO legs show no such gap. NO legs with adv > 0.25 hit 90.9% vs 85.3% (77 legs, +5.6 pp).

Treating `|E| > 0.25` as an uncertainty flag on YES legs, walk-forward on the universe:

| YES legs | Early (Dec 3–14) | Late (Dec 15–25) |
|---|---|---|
| Disagree (`|E| > 0.25`) | 485 at 80.8 vs 80.3 (+0.5, z 0.33) | 262 at 74.8 vs 80.5 (**−5.6, z −1.96**) |
| Agree | 1,128 at 82.1 vs 81.5 (+0.6) | 1,007 at 83.2 vs 82.0 (+1.3) |

The early-half offset is β = +0.033. Late Brier is 0.14225 at mid and 0.14238 with the offset, so it does not help. By placement: placed disagree legs, 81 at 74.1% vs 85.7% (−11.6, z −2.12); passed disagree legs, 666 at 79.3% vs 79.7% (−0.5, z −0.32). On NO legs the flag flips sign between halves (early −1.7, late +5.0).

Reading: when the box-score view and the production model disagree on a YES floor, the placed copy of that leg missed about 11 pp more than its price. The same flag on legs we passed shows nothing. This is the placement-selection pattern seen in CLA-443 and CLA-460: legs that pass our selectors and also carry model disagreement are the ones where the model was wrong. But the flag was invisible in the first half of December and is a post-hoc U-shape. It meets none of the promotion bars. It goes in the shadow log as `F_HLDIS_YES` with the pre-registration in section 8.

### 2.6 Ticket counterfactuals for gap 1 (`p5_ticket_counterfactuals.json`, `p13_ticket_disagreement.json`)

| Rule | Tickets flagged | Placements flagged | Misses removed | Hits removed | Flagged hit vs ask | Excess misses | Tickets rescued | Random-drop expectation |
|---|---:|---:|---:|---:|---|---:|---:|---:|
| H1: adv > 0.25, both sides (standard tickers) | 96 | 233 | 52 | 181 | 78.1 vs 84.1 | +13.8 | 0 | 0.35 |
| H1Y: adv > 0.25, YES (standard tickers) | 48 | 107 | 41 | 66 | 61.3 vs 81.9 | +21.8 | 0 | 0.04 |
| H1YP: adv > 0.25, YES incl. `*PROT` twins | 75 | 152 | 49 | 103 | 66.7 vs 83.4 | +24.5 | 0 | 0.10 |
| H1D: \|E\| > 0.25, YES incl. `*PROT` twins | 88 | 257 | 77 | 180 | 68.6 vs 84.9 | +39.0 | 0 | 0.18 |
| C2: `*PROT` YES ask < 96c (existing rule) | 85 | 1,877 | 337 | 1,540 | 82.0 vs 89.0 | +129.7 | **26** | 8.85 |
| H1D ∪ C2 | 142 | 2,046 | 398 | 1,648 | 80.5 vs 88.5 | +163.4 | 26 | 9.03 |

H1D removes 39 excess misses at placement level, but those misses are spread over tickets that carry other misses too. It rescues no ticket, and it adds no rescue on top of C2. It would have left one more ticket with a single miss.

---

## 3. Gap 2: NHL starting-goalie probability (MoneyPuck)

### 3.1 Prior (exact definition; `p4_nhl_goalie.json`, `p10_goalie_prior_calibration.json`)

`n1` is the goalie with the most starts in the team's previous 10 games this season, with ties going to the most recent starter (CLA-110). `n1share` is his share of those 10 starts. `b2b2` means the team played yesterday. These are all known when the market lists. The prior is P(n1 starts | b2b2, n1share bucket), using buckets < 0.6, 0.6–0.8 and ≥ 0.8, fitted on the 2024 and 2025 seasons (team-games with at least 5 earlier games):

| b2b2 | n1share | Train n | P(No.1 starts) | 2026-27 observed |
|---|---|---:|---:|---|
| no | ≥ 0.8 | 933 | 0.713 | 0.692 (169) |
| no | 0.6–0.8 | 2,391 | 0.651 | 0.652 (534) |
| no | < 0.6 | 809 | 0.375 | 0.358 (193) |
| yes | 0.6–0.8 | 429 | 0.382 | 0.333 (75) |
| yes | ≥ 0.8 | 194 | 0.227 | 0.088 (34) |
| yes | < 0.6 | 172 | 0.198 | 0.171 (35) |

Out of sample on 2026-27 (1,040 team-games), Brier is 0.2182 vs 0.2481 for the training base rate (0.561), a 12% gain, and every cell is within 6 pp except the small b2b2 / ≥ 0.8 cell. When the prior is below 0.6, the No.1 starts 30.6% of the time (337 team-games); otherwise 66.1% (703). This is a working "who starts" prior at listing time.

### 3.2 Leg level: the starter does not decide our legs

Each Kalshi NHL ticker is mapped to its game and teams (Kalshi codes LA, NJ, SJ, TB = NHL LAK, NJD, SJS, TBL). Opponent goalie fields attach to each skater leg. Coverage: Oct 13–Dec 22. Dec 23–26 legs are not in the goalie table.

| Skater NO legs (points, goals, assists) | Opp. No.1 started | Opp. backup started (oracle) | Prior < 0.6 (listing time) | Prior ≥ 0.6 |
|---|---|---|---|---|
| Placed, unique (635) | 321 at 84.7 vs 82.9 (+1.8, z 0.59) | 314 at 86.6 vs 82.8 (**+3.8, z 2.29**) | 200 at +5.0 (z 1.60) | 435 at +1.8 |
| Universe points NO (2,079) | 1,116 at +0.2 (z 0.11) | 963 at +1.3 (z 0.99) | 627 at −1.6 (z −0.69) | 1,452 at +1.7 |
| Ledger contract set, ask as price (1,066) | 522 at −0.5 | 544 at +2.4 (z 1.48) | 413 at +3.8 | 653 at −0.7 |

The pre-registered direction was that a backup goalie means more goals, so skater NO legs miss. The data run the other way, or show nothing. Price barely moves with the starter (82.8 vs 82.9 placed). A plausible reading is that skater points depend on the shooter's own ice time and the team's shot volume more than on which goalie is in net. For game totals NO, the samples are 31 placed and 64 ledger legs, and every cell is inside noise (section 3 table in `p4_nhl_goalie.json`).

### 3.3 Ticket counterfactuals for gap 2

| Rule | Tickets flagged | Placements | Misses / hits removed | Flagged hit vs ask | Excess misses | Rescued | Random |
|---|---:|---:|---|---|---:|---:|---:|
| H2: skater NO vs backup goalie (oracle) | 109 | 832 | 85 / 747 | 89.5 vs 86.6 | −22.7 | 2 (kept 4.7x and 1.0x) | 1.78 |
| H2T: game total NO with ≥ 1 backup (oracle) | 31 | 54 | 4 / 50 | 91.8 vs 87.6 | −2.1 | 0 | 0.04 |

Even with perfect knowledge of the starter, the veto removes winners. **No goalie veto.** Use the prior only as an input to the NHL game-script simulators (FBQ-421 lane), where a probability-weighted goalie mix is more correct than a confirmed/backup switch.

---

## 4. Gap 4: team-total anchoring and usage surge (Dimers)

### 4.1 Feature (exact; `team_anchor.jsonl`)

For team T in game g: `TT = (ou − sp)/2` for the home team and `(ou + sp)/2` for the away team. The ESPN `sp` is the home line: its covariance with home margin is −50.9 over 344 games, so negative means the home side is favoured. `P = Σ m_hl(2)·r_hl(pts, 80)` over dressed players with at least one earlier game, scaled by 240/Σ m_hl(2). The anchor ratio is `q = TT / P`. When q > 1, the market expects more points than the player projections add up to.

512 team-games, Nov 1–Dec 25: q mean 1.007, SD 0.058; projected minutes sum 237.6. MAE vs actual team points: market TT 8.81, player sum 9.80, blend 8.95. The residual (actual − TT) on (P − TT) has slope 0.061 (`p9_team_total_resid.json`). Tail shares are flat by q bucket: actual − TT ≥ +10 occurs 24.1% / 20.4% / 18.1% of the time and ≤ −10 occurs 15.2% / 16.5% / 18.1%, for q < 0.95, middle and q > 1.05. The market team total carries all the information. The player sum adds noise.

### 4.2 Points legs (`p3_team_anchor_legs.json`)

3,445 universe points legs, 2,780 joined (81%; the rest are team-code mismatches or missing summaries).

| Side | q < 0.95 | 0.95–1.05 | q > 1.05 |
|---|---|---|---|
| NO (1,815) | 350 at 83.7 vs 83.5 (+0.2) | 1,180 at +1.0 (z 1.62) | 285 at 77.9 vs 80.6 (−2.7, z −1.02) |
| YES (965) | 181 at 80.7 vs 79.2 (+1.4) | 642 at −2.4 (z −1.53) | 142 at 83.8 vs 79.6 (+4.2, z 1.08) |
| Placed NO (270) | 50 at −0.4 | 179 at −0.6 | 41 at +4.9 |
| Placed YES (110) | 22 at −6.3 | 75 at −4.7 | 13 at −2.1 |

The q > 1.05 column has the expected sign (players under-projected relative to the market, so overs hit and unders miss), but both cells sit near z ±1. The q < 0.95 column, which a reconciliation fix would act on for YES floors, is flat. Ticket rule H4 (veto points YES when q < 0.95, points NO when q > 1.05) flags 49 tickets and 94 placements, removes 8 misses and 86 hits (93.7% vs 89.0% ask), and rescues 0 tickets against a random expectation of 0.29. **Null.** Usage-surge recalibration (creator out, so teammates gain usage) was already tested in CLA-330 (tier null; creator-out teammate leads logged) and CLA-058 (minutes-shock flags predicted shocks, yet flagged YES legs still beat their ask), so it is not re-run here.

---

## 5. Gap 3: shooting-talent-adjusted xG (not testable, dead end for now)

No file on disk carries shooter-level xG with finishing-talent adjustment for 2026-27, and about 84% of placed NHL placements are skater NO legs whose misses are not goalie- or xG-driven (section 3). The earlier work closes this gap's likely value: CLA-120's xG twin failed on tail totals, FBQ-207 found goalie features NO EDGE, and CLA-110 found the backup-goalie tail effect fading. Logged as a dead end. It reopens only if a MoneyPuck-style shot file lands under `data/` (the NHL play-by-play in `research/nhl/cos050_cos051_2026-12-22/phys/pbp` has shot coordinates but no shooter talent model).

---

## 6. Dabble 16-leg accuracy (`p7_dabble_hl.json`)

There are 704 graded Dabble legs (44 slips, Nov 28–Dec 11): NBA 362 (321 with a model p), NHL 302, NFL 40. Only 46 NBA legs are single points, rebounds or assists rows that join to a box-score history (the rest are combo stats such as PRA, threes, or players without 5 earlier games). Those 46 hit 56.5% vs model 59.9%. The less side was 41 legs at 53.7% vs 60.1%. The half-life cushion bins (n 24 / 15 / 7) carry no usable information. No Dabble change is supported. The binding constraint on Dabble remains per-leg probability: a 16-leg slip at about 0.60 per leg pays out about 0.03% of the time before correlation. CLA-393 found that Dabble legs at mid ≥ 0.965 hit about 95%, so leg selection by mid, not a feature model, is what moves Dabble accuracy.

---

## 7. Miss attribution and why nothing new rescues tickets

- Placed tickets average 40 legs, and 273 of the 277 had at least one miss. A rule rescues a ticket only if it catches every miss on it. The modelling flags each catch a scattered 2–5% of misses (H1D: 77 of 1,648 missed placements, 4.7%), so they almost never cover a whole ticket.
- On covered NBA YES legs, H1D flags 59 of 561 unique legs (10.5%) and 16 of 98 unique misses (16.3%), an enrichment of 1.55x. That is real at placement level but too thin to empty a ticket's miss set.
- C2 rescues 26 tickets because `*PROT` YES legs under 96c are 17% of all placements and carry 20% of the misses. But many of its rescued tickets keep only 1.0x–3.7x of multiplier once the flagged legs are gone. Of the 26 rescued tickets, only 4 keep 8x or more (46.7x, 20.5x, 12.7x and 8.6x). CLA-459 and CLA-455 already showed that "fixed" tickets shrink toward the safe-rung, short-ticket region.
- Combo multiplier efficiency is not improved by any modelling feature here. The improvements stay with ticket construction (fewer legs, less leg reuse, the safest rung, switching player rather than tightening the rung).

---

## 8. Shadow output and promotion criteria

### 8.1 Shadow flags (write-only, never gate)

| Flag | Definition | Applies to |
|---|---|---|
| `F_HLDIS_YES` | `|phl − mean_prod| / sd_prod > 0.25`, with `phl = m_hl(2) × r_hl(s, h*_s)`, h* = {pts 80, reb 80, ast 10} | NBA YES points, rebounds and assists legs (including `*PROT`, via the standard twin's production mean) |
| `F_HLADV` | `adv > 0.25` (side-signed) | All NBA points, rebounds and assists legs (monitoring only) |
| `F_GPRIOR_LOW` | Opponent P(No.1 starts) < 0.6 from the section 3.1 table | NHL skater and game-line legs (monitoring only; a sim input) |
| `F_TTANCHOR` | q < 0.95 or q > 1.05 | NBA points legs (monitoring only) |

### 8.2 Shadow schema (JSONL, one row per candidate leg per pool build)

```json
{"schema":"cla469_shadow_v1","built_at_pt":"2026-12-28T10:15:00-08:00","slate":"2026-12-28",
 "ticker":"KXNBAPTSPROT-26DEC28XXXYYY-YYYPLAYER12-20","std_twin":"KXNBAPTS-26DEC28XXXYYY-YYYPLAYER12-20",
 "side":"yes","sport":"nba","stat":"pts","rung":20,"ask":0.95,"bid":0.93,"mid":0.94,
 "prod_mean":24.1,"prod_sd":6.2,"prod_fpm":34.5,
 "m_hl2":33.0,"r_hl":0.712,"h_rate":80,"phl":23.5,"m10":34.2,"r10":0.69,
 "E":-0.097,"adv":0.097,"F_HLDIS_YES":false,"F_HLADV":false,
 "q_anchor":1.01,"F_TTANCHOR":false,
 "opp_goalie_prior":null,"F_GPRIOR_LOW":null,
 "n_prior_games":28,"feature_asof_last_game":"2026-12-26",
 "placed":false,"ticket_ids":[],"result":null}
```

`result` is filled by the grader after settlement. December 27 and later results stay sealed for research until Blaine lifts the hold, so the forward test starts on the first slate graded after that.

### 8.3 Pre-registered test and promotion bar for `F_HLDIS_YES`

- **Hypothesis H0:** on NBA YES legs, flagged legs hit at their mid. **H1:** flagged legs hit below mid.
- **Test:** unique legs (ticker + side) that pass the then-current live leg rules (C2, NCAAB excluded, `*PROT` on every YES player prop). Price = mid at pool build. Statistic = Σ(y − mid) over flagged legs, with a game-clustered SE. Split into placed and passed legs and report both.
- **Promotion requires all of:** forward t ≤ −3.0 on at least 300 flagged unique legs from at least 10 slates; the passed-leg cell negative too (so it is not a placement artefact); a walk-forward offset that lowers Brier versus mid on the later half; ticket-level rescues above 2x the random-drop control; and Blaine's sign-off.
- **Kill rule:** if after 300 flagged legs the gap is above −2 pp or the passed-leg cell is non-negative, retire the flag and log the family as dead in `hypothesis_families.jsonl`.
- **Multiple-testing ledger entry for this brief:** 11 leg- or ticket-level versions were tested (H1, H1Y, H1YP, H1D, the minutes-bin cut, the NO-side disagreement, H2, H2-prior, H2T, H4, and the Dabble cushion bins). The half-life grid search (5 × 4 cells) is model selection on box scores, not a leg hypothesis. It was chosen on Oct–Nov and scored once on December. No holdout was used: the Dec 27+ holdout stays untouched.

### 8.4 Goalie prior (non-gating build)

Promote `goalie_start_prior` into the NHL simulators as a probability-weighted goalie mix only if the prior keeps a Brier gain of at least 0.02 versus the base rate on the next 300 team-games and stays within ±8 pp per cell. It never vetoes a leg (section 3.3).

---

## 9. Prototype (Python, NOT executed; the jq stages in the README are the reference)

```python
"""CLA-469 shadow features. Research prototype; not executed in this session (python3 needed approval).
Parity reference: CLA-469_scripts/README.md stages S1 (hl_rows), N1/P10 (goalie prior), T1 (team anchor)."""
from __future__ import annotations
from dataclasses import dataclass
from typing import Iterable, Optional, Sequence

MIN_HL = 2.0
RATE_HL = {"pts": 80.0, "reb": 80.0, "ast": 10.0}
DIS_THRESHOLD = 0.25
PRIOR_TABLE = {  # (b2b2, share bucket) -> P(No.1 starts); fitted on NHL 2024+2025 (CLA-110 tg.jsonl)
    (False, "80up"): 0.713, (False, "60_80"): 0.651, (False, "lt60"): 0.375,
    (True, "80up"): 0.227, (True, "60_80"): 0.382, (True, "lt60"): 0.198,
}

@dataclass
class Game:
    date: str
    minutes: float
    pts: float
    reb: float
    ast: float

def _weights(n: int, h: float) -> list[float]:
    # oldest first; the latest game has age 0 and weight 1
    return [0.5 ** ((n - 1 - j) / h) for j in range(n)]

def ew_minutes(prior: Sequence[Game], h: float = MIN_HL) -> Optional[float]:
    if not prior:
        return None
    w = _weights(len(prior), h)
    return sum(wi * g.minutes for wi, g in zip(w, prior)) / sum(w)

def ew_rate(prior: Sequence[Game], stat: str, h: float) -> Optional[float]:
    played = [g for g in prior if g.minutes > 0]
    if not played:
        return None
    w = _weights(len(played), h)
    den = sum(wi * g.minutes for wi, g in zip(w, played))
    if den <= 0:
        return None
    return sum(wi * getattr(g, stat) for wi, g in zip(w, played)) / den

def hl_projection(prior: Sequence[Game], stat: str) -> Optional[float]:
    """phl = m_hl(2) * r_hl(stat, h*). Needs at least 5 dressed and 5 played earlier games (as in jq stage S3)."""
    if len(prior) < 5 or sum(1 for g in prior if g.minutes > 0) < 5:
        return None
    m = ew_minutes(prior)
    r = ew_rate(prior, stat, RATE_HL[stat])
    return None if m is None or r is None else m * r

def hl_disagreement(phl: Optional[float], prod_mean: Optional[float], prod_sd: Optional[float], side: str):
    if phl is None or prod_mean is None or not prod_sd or prod_sd <= 0:
        return {"E": None, "adv": None, "F_HLDIS_YES": None, "F_HLADV": None}
    e = (phl - prod_mean) / prod_sd
    adv = -e if side == "yes" else e
    return {"E": e, "adv": adv,
            "F_HLDIS_YES": (side == "yes" and abs(e) > DIS_THRESHOLD),
            "F_HLADV": adv > DIS_THRESHOLD}

def share_bucket(share: Optional[float]) -> Optional[str]:
    if share is None:
        return None
    return "lt60" if share < 0.6 else ("60_80" if share < 0.8 else "80up")

def goalie_start_prior(b2b2: bool, n1share: Optional[float], n_prior_games: int) -> Optional[float]:
    if n_prior_games < 5:
        return None
    b = share_bucket(n1share)
    return None if b is None else PRIOR_TABLE[(bool(b2b2), b)]

def team_anchor(ou: float, home_spread: float, is_home: bool,
                players: Iterable[tuple[Optional[float], Optional[float]]]) -> Optional[float]:
    """q = market team total / minutes-normalised player-sum. players = (m_hl2, r_hl_pts) for dressed players."""
    tt = (ou - home_spread) / 2 if is_home else (ou + home_spread) / 2
    rows = [(m, r or 0.0) for m, r in players if m is not None]
    msum = sum(m for m, _ in rows)
    psum = sum(m * r for m, r in rows)
    if msum <= 0 or psum <= 0:
        return None
    return tt / (psum * 240.0 / msum)

def shadow_row(leg: dict, prior_games: Sequence[Game], q: Optional[float], gprior: Optional[float]) -> dict:
    stat = leg.get("stat")
    phl = hl_projection(prior_games, stat) if stat in RATE_HL else None
    d = hl_disagreement(phl, leg.get("prod_mean"), leg.get("prod_sd"), leg["side"])
    return {**leg, "schema": "cla469_shadow_v1", "phl": phl, **d,
            "q_anchor": q, "F_TTANCHOR": (None if q is None else (q < 0.95 or q > 1.05)),
            "opp_goalie_prior": gprior, "F_GPRIOR_LOW": (None if gprior is None else gprior < 0.6),
            "n_prior_games": len(prior_games)}
```

Parity checks to run once Python is available: (1) `ew_minutes` and `ew_rate` against `hl_rows.jsonl` fields `m[0]` and `r[s][j]` for 100 random rows (tolerance 1e-9); (2) `goalie_start_prior` against the `p10` calibration cells; (3) `team_anchor` against `team_anchor.jsonl` `q`.

---

## 10. Recommendations (research only; nothing goes live without Blaine's yes)

1. **Close gap 1 as priced.** The production minutes forecast beats every box-score half-life, and the half-life projection adds nothing to mid at leg level. Optional, low-value modelling hygiene: if the production *rate* component uses an equal-weight last-10 window, replacing it with a season-long (h ≈ 80) rate cuts the points and rebounds MSE given minutes by 2.5–3% (z −2.7 to −3.6). That changes the model mean, not the leg probability we bet (mid stays the leg probability).
2. **Log `F_HLDIS_YES` in shadow** with the section 8.3 pre-registration. It is the only modelling flag with a placed-leg gap (−11.6 pp, z −2.1), but it fails the universe, walk-forward and ticket-rescue checks today.
3. **Close gap 2 as a veto. Keep the prior as a simulator input.** The listing-time starter prior is calibrated (Brier −12%), but backup starts do not hurt our skater NO legs.
4. **Close gap 4.** The market team total beats the player-sum reconciliation, and the anchor ratio has no leg-level signal.
5. **Keep gap 3 parked** until shooter-level xG data exist.
6. **Ticket hit rates are still governed by construction, not features:** C2, NCAAB off live tickets, the reuse cap, fewer legs, the safest rung, and switching player instead of tightening the rung.

---

## 11. Reproducibility

Every stage and pass is listed in `CLA-469_scripts/README.md`:

| File | Rows / contents |
|---|---|
| `hl_rows.jsonl` | 9,545 NBA player-game rows with as-of half-life features (plus `NEXT` rows) |
| `legs469_nba.jsonl` | 9,795 tracked NBA legs (points, rebounds, assists) with features; 1,243 placed |
| `team_anchor.jsonl` | Team-game anchor rows |
| `legs469_nhl.jsonl` | 5,899 NHL legs (placed, universe, ledger) joined to the goalie table |
| `p1_halflife_selection.json`, `p1b_halflife_paired.json` | Section 2.2 |
| `p2_hl_disagreement.json` | Section 2.4 |
| `p3_team_anchor_legs.json`, `p9_team_total_resid.json` | Section 4 |
| `p4_nhl_goalie.json`, `p10_goalie_prior_calibration.json` | Section 3 |
| `p5_ticket_counterfactuals.json`, `p13_ticket_disagreement.json` | Sections 2.6 and 3.3 |
| `p6_placed_yes_hl_cells.json`, `p11_placed_hl_pooled.json`, `p12_disagreement_wf.json` | Section 2.5 |
| `p7_dabble_hl.json` | Section 6 |
| `p8_minutes_forecast_mse.json` | Section 2.3 |

Caveats: universe NBA legs exclude threes (no threes in box_full); the team anchor uses who dressed (near-pregame); NHL goalie joins end Dec 22; the Dabble join covers 46 legs; `*PROT` features use the standard twin's production mean, consistent with CLA-303 (PROT mid = standard mid).
