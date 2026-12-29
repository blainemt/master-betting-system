# CLA-574: Cross-Sport Transfer of the "Linked GitHub repositories (ranked by best thread score)" ideas

**Run:** 2026-12-28, 02:33–03:15 AM PT, Claude Architect worker 8. **Status:** research, spec and shadow prototype only. **0 promotions.**
**Reference input:** `research/discovery/reddit_alpha/catalog.md:628–703`, which lists 74 repository and gist links, plus the integration notes at `catalog.md:56–96`.
**Lineage:** CLA-203 (walk-forward, every recipe REJECT), CLA-293 (selection-audit prototype), CLA-391 (leg rules: hot hand, L20 form and consensus selectors forbidden; wave overlap cap), CLA-482 (post-mortem: hindsight bins, meltdown clustering, consensus null, tail-total NO lead z 2.86). Sibling: CLA-567 (cross-sport transfer of the niche-repo section). This brief asks one new question: **does any repository idea work sport by sport, and does the one surviving lead (tail-total NO) hold in every sport or only some?**
**Code and outputs:** `research/claude_architect/reports/CLA-574_scripts/`:
- the six passes X1–X6 and their outputs;
- `multiple_testing_ledger.jsonl`;
- `README.md`;
- `cla574_xsport_repo_shadow.py`, an **unexecuted**, standard-library-only Python port of the shadow writer.

Every number below comes from inline `jq` (this runner refuses `jq -f`, and Python needs approval).
**Safety:** I opened no SQLite database and made no network call. I did not fetch any repository. I sent no order or RFQ, edited no production file, restarted no daemon and ran no git command. Every input row is dated Dec 26, 2026 or earlier, so the Dec 27+ holdout stays sealed.

---

## Executive summary

1. **No repository recipe transfers as a leg-selection edge to any of the six sports.** On 4,545 unique placed Kalshi legs (NBA 3,058, NHL 717, NCAAB 501, NFL 269; Dec 3–26), the Kalshi mid stays the leg probability in every sport that has data. NCAAF has 6 legs. MLB has no December legs and no Kalshi quotes.
2. **The sports-quant failure ("hindsight bin selection") gets worse when the selector is run per sport** (X1b). A walk-forward selector boosted a `sport|class` cell when its earlier z was 2 or more (with at least 30 earlier legs) and vetoed it when its earlier z was −2 or less.
   - It fired twice as a boost: NCAAB total floors on Dec 4 and NFL NO ceilings on Dec 24. The boosted legs then ran **−15.2 pp against the mid** (22 legs, z −1.21).
   - It fired once as a veto: NFL `*PROT` on Dec 26, 24 legs in 2 games, −1.7 pp.
   - Splitting by sport makes every cell thinner, so the selector fires on noise sooner. **Rule: never select or veto by a `sport|class` record.**
3. **"Bet only when the top 3 agree" cannot even be formed outside NBA** (X2). In NHL, NCAAB and NFL the engine `p_engine` sits within 2c of the mid on every leg that has a separate `cal_p`. Only one model source disagrees with the price, so there is no consensus to take.
   - In NBA, consensus is null: both sources above the mid +3.0 pp (26 legs, z 0.64), both below −2.7 (15), split −2.2 (158, z −0.68), flat +0.4 (1,459).
4. **Bernoulli's "Zen / Drama / Meltdown" uncertainty classes, transferred as model disagreement `|p_engine − cal_p|`, do not change leg calibration in any sport** (X3).
   - NBA bands ran +0.9 / −1.1 / +0.7 pp against the mid. NHL ran +3.1 / +2.6 / −1.4.
   - The only large cell is NCAAB "Meltdown" (6c or more): **−7.0 pp (120 legs, z −1.35)**, in the live-excluded sport.
   - Brier score rises with disagreement only because those legs have lower mids, and the mid stays calibrated within each band. Treat disagreement as a description of the leg, not a veto.
5. **The tail-total NO booster lead is sport-specific: it holds in NBA, NHL and NFL and reverses in NCAAB** (X5). This is the brief's one real cross-sport finding.

   | Sport | Legs | Games | Dates | Hit | Mid | Hit − mid | z (game) | z (date) |
   |---|---:|---:|---:|---:|---:|---:|---:|---:|
   | NBA | 80 | 32 | 6 | 92.5% | 85.0% | **+7.5 pp** | 2.48 | 3.21 |
   | NHL | 28 | 18 | 6 | 89.3% | 81.6% | **+7.7** | 1.63 | 3.07 |
   | NFL | 7 | 2 | 2 | 100% | 84.3% | +15.7 | (2 games) | — |
   | NCAAB | 65 | 46 | 4 | 76.9% | 86.2% | **−9.3** | −1.48 | −1.65 |
   | **NBA + NHL + NFL** | **115** | **52** | **8** | **92.2%** | **84.1%** | **+8.0** | **3.35** | **4.49** |

   - The pooled CLA-482 figure (+9.2 pp, z 2.86) mixed a sport where the lead works with one where it runs the other way.
   - The direction fits the catalog's Kalshi longshot item (`catalog.md:74`): a NO leg at 85c is a YES longshot at 15c, and longshots are overpriced.
   - **But this is in-sample.** It uses the same Dec 3–26 legs that raised the lead, and it is the fifth look at this class (CLA-298 z 1.9, CLA-410–458 post-mortems, CLA-482 z 2.86, now this one).
6. **The walk-forward version falls short of the bar** (X6). On each date I shifted the mid by δ, the mean (hit − mid) of earlier NBA/NHL/NFL tail-total NO legs.
   - Brier score was 0.0793 for the mid, 0.0760 for mid + δ/2 and 0.0747 for mid + δ (92 legs, 43 games, 6 scored dates).
   - Paired by date, the gains give **t −1.63** for the half shift and −1.17 for the full shift. That is well short of the promotion bar of 3.0.
   - **Verdict: shadow lead F574-1, pre-registered for the sealed holdout (§8). It does not change the ticket rule.** The standing order already allows vetted extreme tail-total boosters. What is new is the per-sport sign: NCAAB tail-total NO legs must never be read as supporting evidence, and they are live-excluded anyway.
7. **MLB, where 7 of the top-25 repositories live, is untestable until Opening Day 2027.** The repositories are Bernoulli's-on-the-Mound, Pitcher-Deception-Score, fatigueDetector, the two playerElo repos, mlb-elo-demo and statcast-lab. December has no MLB legs. CLA-196 found the MLB tail tables already calibrated. The MLB plan is a pre-registered shadow, not a model (§3, §8).
8. **Dollars.** A tail-total NO leg priced at mid 0.841 that truly hits at 0.922 (in-sample) would raise a ticket's win chance by 0.922 ÷ 0.841 = 1.096×. Take a $2.50, 100x ticket with a true win chance of 0.006, so $1.50 expected back:
   - at the in-sample rate, one such leg lifts it to about $1.64;
   - at half the in-sample gap (0.8815 ÷ 0.841 = 1.048×), about $1.57.

   These are expected values on one ticket, not a forecast. Stakes stay Blaine's flat dollar amounts.

**Verdict: REJECT every repository recipe as a selector, probability or sizing input in all six sports. Keep shadow lead F574-1 (NBA/NHL/NFL tail-total NO, mid 0.80–0.97). Add three lint and audit fields.** There are 55 tested cells in 6 families, and 0 promotions.

---

## 1. Scope, standing rules and what is being transferred

### 1.1 Standing rules

| Standing rule | How this brief handles it |
|---|---|
| Core 6 only | Every table is split by NBA, NFL, NHL, NCAAB, NCAAF and MLB. The soccer repos (football-market-residual-quant, oddsquant-football-clv-sample, statsbomb/open-data) and the tennis repo (tennis_atp) are excluded. They appear only as pattern sources: the soccer residual pattern is "the market is the baseline", which this brief uses throughout. No soccer or tennis data was read. |
| Protected Picks on every parlay; `*PROT` on every YES player prop | Protected-floor evidence uses only `*PROT` YES legs. The prototype lints any YES player prop without `*PROT` (`YES_PROP_WITHOUT_PROT`). |
| NCAAB off live tickets | NCAAB is reported for research only and flagged `LIVE_EXCLUDED_SPORT`. X5 adds `TT_NO_NCAAB_OPPOSITE_SIGN`. |
| Dabble exactly 16 legs | Nothing here changes the count. The Dabble verdicts are cited (§4.7). |
| Capped safer rung: switch player | No recipe here touches rung choice, and the rule is carried unchanged. |
| Hit probability and calibration over quote EV | Every test reports hit, mid, hit − mid with clustered SE, Brier score and n. EV appears only in the dollar illustration. |
| Dollars, not units | Throughout. |
| No look-ahead | X1b and X6 use strictly earlier dates. X1, X2, X3 and X5 are descriptive and labelled in-sample. |

### 1.2 The repository ideas, grouped into transferable families

| Family | Repos (best thread score) | Native sport | The transferable idea | Tested here as |
|---|---|---|---|---|
| R1 Walk-forward ensemble, consensus and the leakage failure | thadhutch/sports-quant (57.38), nfl-data-pipeline (18.29) | NFL | (a) bet only when the top 3 of 50 models agree; (b) the reviewer found ranking leakage and hindsight bin selection | X1, X1b (per-sport hindsight), X2 (consensus per sport) |
| R2 Market baseline plus residual | enzo111-qcoder/football-market-residual-quant (53.87) | soccer (excluded) | Treat the market as the prior and model only the residual | the mid is `leg_p` in every test |
| R3 Uncertainty classes | Murray2061/Bernoullis-on-the-Mound (45.25) | MLB | Combinatorial entropy splits outcomes into Zen, Drama and Meltdown | X3 (model-disagreement bands); same-player co-miss cited from CLA-482 |
| R4 Dropping odds / CLV | celal-ay/oddsquant-football-clv-sample (39.37), oddssea/pinnacle-odds-benchmark (15.97) | soccer (excluded), multi | Does steam predict outcomes beyond the vig? | cited (CLA-113, CLA-473, CLA-567); not recomputed (§4.6) |
| R5 Elo, form, hot streak | mingksong/mlb-elo-demo-2025, jacobrichey/playerElo(_2019) (34.48), JCL80/hotstreakfront (23.43) | MLB, NBA | Rating or recent-form drift | cited (CLA-391: null against the mid, and a same-day leak fakes +5.6 pp) |
| R6 Prop models | parlayparlor/nba-prop-prediction-model (32.21), mattabets/NBA-Prop-Model (19.55), idontcare189/TVRPlus (21.71) | NBA | A per-player model's p against the price | cited (CLA-473, CLA-567: model-edge null; model Brier worse than the mid in all 4 testable sports) |
| R7 Fatigue and deception | isaac-ciravolo/fatigueDetector (20.97), pancaketoes/Pitcher-Deception-Score (32.02) | MLB | In-game degradation, delivery deception | spec only; no December MLB data (§3) |
| R8 Data tooling | nba_api, nba-sql, NBAdbToolbox, NBA-PBP-Scrape, basketball_reference_scraper, nflfastpy, nflscraPy, python-mlb-statsapi, chadwick, baseballquery, CollegeBaseballStatsPackage, statcast-lab, ninelens, BaseballCV | all | Data access | data-availability column of §3; not a leg rule |
| R9 Execution and screening tooling | Manometer-bet/manometer-agent (33.32, an extension that places bets), prediction-terminal, oddscli, pmxt, OpenPoly, polymarket-wallet-auditor, arbitrage-scanner, kaarme-bet-scraper, SBRscraper | multi | Automated placement, odds screens | **out of scope.** Research workers may not place bets. CLA-293/391 cover wave duplicates |

Not leg-relevant: quant-job-market, vlm-cookbook, mcp_auto_register, analytics-handbook, learn_data_science_through_sports, the dbt challenge, nba-rewind, the lineup optimiser, and the personal portfolio repos.

---

## 2. Data and method

| Panel | File | Rows | Dates | Sports |
|---|---|---:|---|---|
| Placed ticket-legs with placement quote, `p_engine`, `cal_p`, `cpt`, class and result | `CLA-473_scripts/pl473.jsonl` | 9,481 ticket-legs → **4,545 unique legs** | Dec 3–26 | NBA 3,058; NHL 717; NCAAB 501; NFL 269 (NCAAF 6 ticket-legs drop at the bid filter; no MLB) |

- **Unique leg:** the first placement of each `ticker|side` with a mid present and a bid of 30c or more. Without the bid filter, empty books give meaningless mids (CLA-473 trap).
- **`cpt`:** `cal_p` only when it differs from the ask. The builder copies the ask into `cal_p` on 39% of legs (CLA-463).
- **Statistic:** gap = mean(hit − mid). The SE is clustered by game. X5 also clusters by date, because tail-total legs from one slate share a scoring environment. z = gap ÷ SE. Brier is mean (hit − p)².
- **Classes** come from the placer's `cls` field: `TAIL_TOTAL_NO`, `PROP_CEILING_NO`, `PROT_FLOOR_YES`, `STD_PROP_YES`, `ALT_SPREAD_NO`, `TOTAL_FLOOR_YES`, `SPREAD_YES`, `MONEYLINE_YES/NO`.
- **In-sample warning:** placed legs are a selected sample. The tail-total NO class was flagged as a lead on these same dates (CLA-482), so X5 measures sport heterogeneity, not new out-of-sample evidence. Only X1b and X6 are walk-forward.

---

## 3. Per-sport transfer table (the core deliverable)

"Expected effect" means the effect on true leg hit probability or ticket survival, measured against the Kalshi mid.

| Sport | Best analog of the section's ideas | Data on disk (no SQLite) | Measured here | Expected effect on leg hit probability | Test plan |
|---|---|---|---|---|---|
| **NBA** | R6 prop models (parlayparlor, mattabets, TVRPlus); R5 hot streak; R1 consensus (`p_engine` against `cal_p`); R3 disagreement bands | 3,058 unique placed legs; ESPN summaries `data/raw/nba_v2/summary/*.json`; CLA-053 panel extracts; nba_api is the R8 tooling | Consensus null (BOTH_UP +3.0, z 0.64; SPLIT −2.2, z −0.68). Disagreement bands +0.9 / −1.1 / +0.7, all within 1 SE. No class cell discoverable walk-forward. **Tail-total NO +7.5 pp, 80 legs, z 2.48 (game) / 3.21 (date)**. NO ceilings +1.7 (1,553, z 1.79). `*PROT` YES −1.6 (661, all Dec 21+; the 96c rule is carried from CLA-567: 81 of 81 at 96c+) | **0** from R1, R3, R5 and R6. **+0 to +4 pp** per tail-total NO booster if F574-1 survives the holdout (half the in-sample gap as the prior) | F574-1 forward shadow on the sealed holdout (§8). No consensus or disagreement test until a third, independent model source exists |
| **NFL** | R1 is NFL-native (sports-quant O/U ensemble); nflfastpy / nfl-data-pipeline EPA features | 269 unique legs on few games (6–13 per class); `nfl_week_*.csv` box rows (CLA-050); NFL tail tables SD/SF/TC/TF (CLA-196) | The selector's one boost (NFL NO ceilings, Dec 24) scored 2 legs. `p_engine` is the price (all FLAT). `*PROT` YES −14.9 pp (67 legs, 7 games, z −1.69; mostly under 96c). Tail-total NO 7 of 7 on 2 games | **0** from R1: an O/U ensemble is a game-total model, and NFL game totals are calibrated (CLA-196 tail tables). Tail-total NO is consistent with NBA/NHL but is 2 games | (a) F574-1 includes NFL legs, and they are reported separately. (b) H-NFL1 from CLA-567 (NO ceilings about 2 pp under the ask) stays open. (c) The NFL regular season ends in January, so reopen in September 2027 with a NEW_CATEGORY shadow |
| **NHL** | R3 meltdown as goalie-pull and blowout clustering; R7 fatigue as goalie back-to-back; R4 steam (MoneyPuck-style) | 717 unique legs; `data/raw/nhl_box`; goalie configuration table (CLA-110); tail table `nhl_no_over` | `p_engine` is the price (all FLAT). Disagreement bands +3.1 / +2.6 / −1.4, null. NO ceilings +1.4 (625, z 0.75). **Tail-total NO +7.7 pp, 28 legs, z 1.63 (game) / 3.07 (date)**; 24 of the 28 are `KXNHLTOTAL` at +9.1. Same-player co-miss only 1.17× (CLA-482) | **0** from R3 and R7 as selectors. The CLA-110 goalie effect is fading. **+0 to +4 pp** per tail-total NO booster if F574-1 holds. Watch the CLA-567 caution that the research table overstates the NHL NO-over band at 0.97+ | F574-1 covers NHL. Cap NHL tail-total NO at mid ≤ 0.97 (CLA-567's overstated band). Log goalie confirmation time on every NHL tail leg (2:30 PM PT reports) |
| **NCAAB** | R1 per-sport class records; R3 meltdown; KenPom-style efficiency (CLA-119); hoopR | 501 unique legs; `data/cbb/summaries/*.json` (DraftKings open/close); `CLA-044_scripts/analysis_2027.jsonl` | **Everything runs the wrong way.** The selector's NCAAB total-floor boost (Dec 4) lost 18.9 pp on the next 20 legs. Meltdown band −7.0 (z −1.35). **Tail-total NO −9.3 pp (65 legs, 46 games, z −1.48 / −1.65)**, with legs under mid 0.80 at −48.4 (9 legs). Same-player co-miss 4.89× (CLA-482) | **Negative.** The live exclusion already removes NCAAB. Tail-total NO evidence from NCAAB must not be pooled into the NBA/NHL lead | Research only: track NCAAB tail-total NO separately as the mirror test of F574-1. If NCAAB stays negative while NBA/NHL stay positive, the effect is market-specific (NBA/NHL totals books), not a general longshot bias |
| **NCAAF** | R1 ensemble applied to CFB totals; cfbfastR / CFBD | 6 placed ticket-legs (dropped at the bid filter); tail table `ncaaf_no_ceiling` (2,637 rows; raw q conservative by +1.18 pp, CLA-196) | Untestable on Kalshi legs | **Unknown.** On the research tail table, raw q is conservative, so leave it alone | Bowl season ends in January. Reopen in September 2027 with every NCAAF cell flagged NEW_CATEGORY. Include NCAAF tail-total NO in F574-1 from the first slate, reported separately |
| **MLB** | R3 Bernoulli entropy (pitcher Zen/Meltdown); R7 fatigueDetector and Pitcher-Deception-Score; R5 playerElo; statcast-lab, python-mlb-statsapi and chadwick as R8 data tooling | No Kalshi quotes. MLB tail tables mlb_A/D/F/R (70,876 test rows, 548 date clusters, CLA-196). Prior MLB briefs (sub-index CLA-046–444) were rejected or null. CLA-191: the MLB total behaves as a median | Untestable on legs in December | **0 on tail boosters** (the tables are already calibrated, within 0.63 pp in every band). For pitcher K and hits-allowed floors the expected effect is unknown. The analog is a "meltdown-prone starter" veto, mechanically similar to the CLA-517 short-start extracts | Pre-register for Opening Day 2027 (late March): (a) a Bernoulli meltdown-class label from the pitcher's prior-season per-start outcome entropy, as a shadow only; (b) test hit − mid on K-floor YES `*PROT` legs (if a protected series exists) after 20 slates; (c) MLB tail-total NO joins F574-1 as its own row |

---

## 4. Results

### 4.1 X1: class × sport calibration, full sample and halves (descriptive, in-sample)

Unique placed legs, cells with n ≥ 20. "Early" means Dec 3–18 and "late" Dec 19–26. Each half is given as (n, gap pp, z).

| Cell | n | Games | Hit | Mid | Hit − mid pp (SE) | z | Brier (mid) | Early | Late |
|---|---:|---:|---:|---:|---:|---:|---:|---|---|
| nba TAIL_TOTAL_NO | 80 | 32 | 92.5 | 85.0 | **+7.5 (3.0)** | 2.48 | 0.0734 | 19, +3.9, 0.48 | 61, +8.6, 2.74 |
| nba PROP_CEILING_NO | 1,553 | 93 | 89.7 | 88.0 | +1.7 (0.9) | 1.79 | 0.0901 | 867, +0.9 | 686, +2.7, 1.89 |
| nba PROT_FLOOR_YES | 661 | 37 | 85.0 | 86.6 | −1.6 (1.7) | −0.93 | 0.1229 | 0 | 661, −1.6 |
| nba STD_PROP_YES | 598 | 81 | 85.1 | 86.6 | −1.5 (1.6) | −0.94 | 0.1219 | 437, +0.2 | 161, −6.1, −1.84 |
| nba ALT_SPREAD_NO | 90 | 36 | 81.1 | 85.0 | −3.9 (4.9) | −0.79 | 0.1487 | 15, +14.5 | 75, −7.5, −1.32 |
| nba TOTAL_FLOOR_YES | 57 | 23 | 82.5 | 85.2 | −2.8 (8.1) | −0.34 | 0.1427 | 4 | 53, −4.5 |
| nhl PROP_CEILING_NO | 625 | 57 | 86.1 | 84.7 | +1.4 (1.8) | 0.75 | 0.1121 | 453, +0.9 | 172, +2.6 |
| nhl TAIL_TOTAL_NO | 28 | 18 | 89.3 | 81.6 | **+7.7 (4.7)** | 1.63 | 0.0842 | 15, +3.6 | 13, +12.4 |
| nhl ALT_SPREAD_NO | 35 | 25 | 71.4 | 80.2 | −8.8 (7.4) | −1.18 | 0.2101 | 19, +7.3, 1.18 | 16, **−27.9**, −2.36 |
| nfl PROP_CEILING_NO | 133 | 6 | 85.7 | 84.8 | +1.0 (1.0) | 0.96 | 0.1140 | 6 | 127, +0.7 |
| nfl PROT_FLOOR_YES | 67 | 7 | 70.1 | 85.0 | −14.9 (8.8) | −1.69 | 0.2123 | 0 | 67, −14.9 |
| nfl STD_PROP_YES | 42 | 13 | 73.8 | 73.3 | +0.5 (9.3) | 0.05 | 0.1700 | 3 | 39, +1.0 |
| ncaab ALT_SPREAD_NO | 197 | 134 | 85.3 | 85.7 | −0.5 (2.6) | −0.17 | 0.1165 | 165, −0.4 | 32, −1.0 |
| ncaab TOTAL_FLOOR_YES | 179 | 97 | 78.2 | 82.0 | −3.8 (4.7) | −0.82 | 0.1728 | 166, −5.1 | 13 |
| ncaab TAIL_TOTAL_NO | 65 | 46 | 76.9 | 86.2 | **−9.3 (6.3)** | −1.48 | 0.1614 | 42, −16.1, −1.81 | 23, +3.2 |
| ncaab MONEYLINE_YES / SPREAD_YES | 27 / 27 | 27 / 22 | 81.5 / 81.5 | 78.1 / 81.7 | +3.4 / −0.2 | 0.45 / −0.03 | — | — | — |

Reading:
- **ALT_SPREAD_NO flips sign in both NBA and NHL**, from positive early to strongly negative late. This is CLA-482's sports-quant reproduction, now visible in each sport separately. A class adopted on early data would have lost in both.
- **Tail-total NO is the only class positive in both halves in two sports** (NBA and NHL). In NCAAB it ran −16.1 early and +3.2 late, so it is unstable there too.
- NO ceilings sit at or slightly above the mid in NBA, NHL and NFL, matching CLA-567 and CLA-391. They support no new rule.

### 4.2 X1b: per-sport walk-forward class selector (the sports-quant failure, per sport)

| Arm | Events (date, cell, earlier n, earlier z, legs scored) | Legs scored | Games | Hit − mid pp (SE), z |
|---|---|---:|---:|---|
| BOOST (earlier z ≥ 2) | Dec 4 ncaab TOTAL_FLOOR_YES (65, 2.82, 20); Dec 24 nfl PROP_CEILING_NO (82, 2.13, 2) | 22 | 16 | **−15.2 (12.6), −1.21** |
| VETO (earlier z ≤ −2) | Dec 26 nfl PROT_FLOOR_YES (43, −2.04, 24) | 24 | 2 | −1.7 (3.8), −0.46 (vetoing would have dropped legs that ran at the mid) |
| NONE | all other cell-days | 3,308 | 259 | +0.2 (0.6), 0.29 |

- A per-sport selector never adopted NBA or NHL tail-total NO. Those cells did not reach 30 earlier legs with z ≥ 2 inside the window. The only cells it did adopt lost.
- This is the strongest form of the repo's own lesson: **an earlier-record selector is wrong-way in our data at both the pooled level (CLA-482, CLA-567 RF1) and the per-sport level.** The ban on record-based selection (CLA-391) holds in every sport.

### 4.3 X2: "only bet when the top 3 agree" per sport

Legs with `cpt` present: NBA 1,658, NHL 327, NCAAB 351, NFL 19.

| Sport | BOTH_UP (≥ +2c, both) | BOTH_DN (≤ −2c, both) | SPLIT | FLAT | All |
|---|---|---|---|---|---|
| NBA | 26 legs, +3.0 (4.7), z 0.64 | 15, −2.7 (7.7) | 158, −2.2 (3.2), z −0.68 | 1,459, +0.4 (1.0) | +0.2 (1.0); Brier mid 0.10821 against `p_engine` 0.10856 |
| NHL | 0 | 0 | 0 | 327, +2.5 (2.8) | Brier mid 0.12245 against `p_engine` 0.12267 |
| NCAAB | 0 | 0 | 0 | 351, −1.7 (2.6) | Brier mid 0.14057 against 0.14060 |
| NFL | 0 | 0 | 0 | 19 (one game) | — |

- Outside NBA, `p_engine` never moves 2c off the mid together with `cal_p`. In those sports the engine *is* the price. A consensus rule therefore has one independent voice in NHL, NCAAB and NFL. The sports-quant idea cannot transfer there until a genuinely independent model exists.
- In NBA, agreement adds nothing (BOTH_UP and SPLIT differ by 5.2 pp, with a combined SE of about 5.7). This repeats CLA-482 §3.5 sport by sport.

### 4.4 X3: entropy-style uncertainty classes (Bernoulli's Zen / Drama / Meltdown) per sport

Band = `|p_engine − cpt|`: ZEN under 2c, DRAMA 2–6c, MELTDOWN 6c or more.

| Sport | Band | n | Games | Hit | Mid | Hit − mid pp (SE), z | Brier mid | Brier `p_engine` |
|---|---|---:|---:|---:|---:|---|---:|---:|
| NBA | ZEN | 811 | 65 | 89.1 | 88.2 | +0.9 (1.3), 0.72 | 0.0948 | 0.0953 |
| NBA | DRAMA | 629 | 69 | 85.1 | 86.1 | −1.1 (1.7), −0.64 | 0.1225 | 0.1226 |
| NBA | MELTDOWN | 218 | 50 | 86.2 | 85.6 | +0.7 (2.4), 0.28 | 0.1171 | 0.1174 |
| NHL | ZEN | 143 | 36 | 87.4 | 84.3 | +3.1 (3.2), 0.96 | 0.1018 | 0.1018 |
| NHL | DRAMA | 156 | 42 | 84.6 | 82.0 | +2.6 (3.4), 0.77 | 0.1219 | 0.1221 |
| NHL | MELTDOWN | 28 | 18 | 67.9 | 69.2 | −1.4 (9.4), −0.15 | 0.2312 | 0.2323 |
| NCAAB | ZEN | 94 | 60 | 86.2 | 84.8 | +1.4 (4.0), 0.34 | 0.1235 | 0.1238 |
| NCAAB | DRAMA | 137 | 81 | 85.4 | 84.4 | +1.0 (3.1), 0.32 | 0.1113 | 0.1114 |
| NCAAB | MELTDOWN | 120 | 68 | 75.8 | 82.9 | **−7.0 (5.2), −1.35** | 0.1873 | 0.1871 |
| NFL | all three | 6 / 5 / 8 | 1 game | — | — | one game; no inference | — | — |

- **The mid is calibrated in every band in NBA and NHL.** Disagreement between our two internal models carries no information about whether the price is wrong.
- **The NCAAB Meltdown cell is the one lead.** It is −7.0 pp, z −1.35, on 120 legs, in a live-excluded sport. It is consistent with CLA-475's finding that the NCAAB overclaim is the largest (2.06× per 20 legs, CLA-567 §4.5). It is logged as Maya hypothesis H-574-B. It is not a rule.
- The section's own meltdown concept, applied to co-misses, was settled in CLA-482. Same-player misses cluster at 2.13× pooled (NBA 1.83, NCAAB 4.89, NFL 2.63, NHL 1.17), but a one-leg-per-player cap rescued 0 tickets. The fix is the wave exposure ledger (player = one exposure key), which is already specified.

### 4.5 X5: tail-total NO booster by sport, mid band and series

Unique placed `TAIL_TOTAL_NO` legs. SEs are clustered by game (zg) and by date (zd).

| Sport | Mid band | n | Hit − mid pp | z (game) | Notes |
|---|---|---:|---:|---:|---|
| NBA | ≥ 0.90 | 14 | +8.7 | (few misses) | 14 of 14 |
| NBA | 0.80–0.90 | 54 | +5.9 | 1.46 | |
| NBA | < 0.80 | 12 | +13.3 | 1.63 | |
| NHL | ≥ 0.90 | 8 | +8.0 | (few misses) | 8 of 8 |
| NHL | 0.80–0.90 | 11 | +8.5 | 1.05 | |
| NHL | < 0.80 | 9 | +6.4 | 0.62 | |
| NCAAB | ≥ 0.90 | 19 | −7.1 | −0.88 | |
| NCAAB | 0.80–0.90 | 37 | −0.9 | −0.14 | |
| NCAAB | < 0.80 | 9 | **−48.4** | −3.49 | 9 legs; these drive the NCAAB sign |
| NFL | all | 7 | +15.7 | 2 games | |

By series: `KXNBATOTAL` 58 legs +7.1; `KXNBATEAMTOTAL` 20 legs +12.8; `KXNHLTOTAL` 24 legs +9.1; `KXNHLTEAMTOTAL` 4 legs −0.8; `KXNFLTOTAL` 6 legs +16.4; `KXNCAAMBTOTAL` 65 legs −9.3.

By date, NBA (legs, hits, expected misses at the mid): Dec 11 (10, 10, 1.1), Dec 16 (3, 3, 0.6), Dec 18 (6, 4, 1.0), Dec 21 (20, 19, 2.7), Dec 23 (31, 28, 4.9), Dec 25 (10, 10, 1.6). That is 6 misses against 11.9 expected.

NHL: 3 misses against 5.2 expected over 6 dates.

Pooled NBA + NHL + NFL: **115 legs, 52 games, 8 dates, hit 92.2% against mid 84.1% (ask 85.3%). Hit − mid +8.0 pp, game-clustered z 3.35, date-clustered z 4.49. Hit − ask +6.9 pp. 9 misses against 18.3 expected. Brier score at the mid is 0.0732.**

Reading:
- In NBA and NHL the gap is positive in every mid band and no date ran clearly negative: NBA beat expectation on 5 of 6 dates, NHL on 5 of 6 with the sixth exactly at expectation. It is not one slate.
- NCAAB's negative sign is concentrated in 9 legs under mid 0.80. NCAAB 0.80–0.90 is flat (−0.9). So the honest cross-sport statement is: **NBA/NHL/NFL tail-total NO legs ran well above the mid. NCAAB legs at mid 0.80 and above ran at the mid, and NCAAB legs under 0.80 failed.**
- The date-clustered z exceeds 3, but that is **not a promotion**. It is in-sample on the data that raised the lead, the class has been looked at five times, and placed legs were chosen by a builder that already preferred extreme lines. The promotion bar is forward t ≥ 3.0 on untouched data.

### 4.6 R4 dropping odds and steam, per sport (cited, not recomputed)

- `pl473.jsonl` has a tracker first mid `fm` but no timestamp for it, so a pre-placement move (mid − `fm`) cannot be shown to be pre-bet. I did not compute it: using a post-placement first quote would leak.
- What is settled:
  - CLA-113: steam passes through to the leg one for one, so it is priced.
  - CLA-473: post-placement falls of 3c or more rescue 0 tickets (null 0.20).
  - CLA-567 §4.2: CLV sign differs by sport (NHL mean-reverts +12.5 pp on 32 legs; NCAAB −6.3), and CLV is known only after the game.
- **Transfer verdict: post-mortem column only, in NBA, NHL and NCAAB (the sports with a tracked close). NFL, NCAAF and MLB have no close on disk.**

### 4.7 Dabble 16-leg accuracy (cited)

- CLA-482 §3.6: 844 graded legs on 67 slips hit 66.6% against a model 67.1%. Same-game co-miss was 1.22× (z 0.65) and slip dispersion 1.05. There is no meltdown structure to engineer around.
- CLA-567 §4.6: per-league isotonic is worse than the engine in NBA (z 2.35) and NHL (z 3.61).
- Nothing in this section changes Dabble. Slips stay at exactly 16 legs, ranked by engine p. Tail-total NO is a Kalshi leg class; whether Dabble offers an equivalent was not tested.

### 4.8 Protected star floors and right-tail breakouts

- **Protected floors:**
  - No repository recipe touches `*PROT`. The 96c floor from CLA-567 (89 of 89 at 96c+ across NBA and NFL) is carried unchanged.
  - X1 shows NFL `*PROT` at −14.9 pp (67 legs, 7 games), mostly under 96c, which is consistent with the floor.
  - NHL, NCAAB, NCAAF and MLB have no `*PROT` series (CLA-543).
- **Right-tail breakouts:** no repository here models right tails (TVRPlus is a usage metric; Elo and hot streak were null in CLA-391). The expected effect is 0 in every sport.

---

## 5. Impact matrix (brief priorities × sport)

| Priority | NBA | NFL | NHL | NCAAB | NCAAF | MLB |
|---|---|---|---|---|---|---|
| Protected star floors | 0 from repos; 96c floor holds | 0; floor consistent (−14.9 under 96c-heavy sample) | no `*PROT` series | no `*PROT` series | none | none |
| Right-tail breakouts | 0 | 0 | 0 | 0 | 0 | 0 |
| Extreme tail-total / spread boosters | **TT-NO +7.5 pp (shadow F574-1)**; ALT_SPREAD_NO flips, so no spread booster | TT-NO 7/7 (2 games) | **TT-NO +7.7 (F574-1)**; cap at 0.97; ALT_SPREAD_NO −27.9 late | **TT-NO −9.3 (mirror, research only)** | table conservative; F574-1 from Sep 2027 | tables calibrated; F574-1 from Opening Day |
| Dabble 16-leg accuracy | engine stays | 1 date | engine stays | — | — | — |
| Combo multiplier efficiency | not testable without RFQs; R9 tools out of scope | same | same | same | same | same |
| Pre-bet audit | lint: no record, consensus, form or repo-score selection | same | same | same + `TT_NO_NCAAB_OPPOSITE_SIGN` | NEW_CATEGORY | NEW_CATEGORY |
| Post-mortem audit | CLV column; rescue claims report distinct miss sets and date-clustered t (CLA-482 F1) | no close | CLV column (mean-reverting) | CLV column | no close | no close |

---

## 6. Verdict table

| Family | NBA | NFL | NHL | NCAAB | NCAAF | MLB |
|---|---|---|---|---|---|---|
| R1a Consensus (top-3 agree) | REJECT (null) | not formable | not formable | not formable | no data | no data |
| R1b Walk-forward class selector | REJECT | REJECT (boost scored 2 legs) | REJECT | REJECT (boost −18.9) | REJECT by default | REJECT by default |
| R2 Market baseline | ADOPTED already (mid = `leg_p`) | same | same | same | same | same |
| R3 Uncertainty bands | REJECT as a selector | one game | REJECT | H-574-B (Meltdown −7.0) for Maya | no data | pre-register for Opening Day |
| R4 Steam / CLV | post-mortem only | no close | post-mortem only | post-mortem only | no close | no close |
| R5 Elo / form / hot streak | REJECT (CLA-391) | REJECT by default | REJECT by default | REJECT by default | REJECT by default | REJECT by default |
| R6 Prop model edge | REJECT (CLA-567) | REJECT | REJECT | REJECT | untestable | untestable |
| R7 Fatigue / deception | — | — | goalie back-to-back cited (CLA-110 fading) | — | — | pre-register for Opening Day |
| F574-1 Tail-total NO booster | **shadow lead** | shadow (thin) | **shadow lead** | mirror (negative) | shadow from Sep 2027 | shadow from Opening Day |

"REJECT by default" means no data exists to meet the forward t ≥ 3.0 bar. It is not evidence that the idea is wrong.

---

## 7. Implementable output

### 7.1 Feature definitions

| Field | Definition | Use |
|---|---|---|
| `leg_p` | tight-quote Kalshi mid (width ≤ 5c, bid ≥ 30c), re-quoted just before placement | the leg probability in every sport |
| `tt_no_lead_f574_1` | `cls == TAIL_TOTAL_NO` and sport ∈ {nba, nhl, nfl} and 0.80 ≤ mid ≤ 0.97 and width ≤ 5c | shadow flag only |
| `tt_no_shift_display` | min(0.99, mid + δ/2), where δ = mean(hit − mid) over graded, un-sealed F574-1 legs on earlier dates (δ = +0.080 at Dec 26; set to 0 below 20 legs) | display only; never admission, rank or stake |
| `TT_NO_NCAAB_OPPOSITE_SIGN` | `cls == TAIL_TOTAL_NO` and sport == ncaab | research flag; NCAAB is live-excluded anyway |
| `model_disagree_c` | abs(`p_engine` − `cpt`) × 100, where `cpt` = `cal_p` only when it differs from the ask | descriptive |
| `model_disagree_band` | ZEN under 2, DRAMA 2–6, MELTDOWN 6 or more | descriptive; H-574-B tracking in NCAAB |
| `consensus_formable` | true only if two or more model sources each differ from the mid by ≥ 2c on the leg's sport panel | currently true in NBA only |
| `max_legs_same_market_stem` | the largest number of legs on one ticker stem (player or game market) within a ticket | exposure audit (CLA-482 F4) |

### 7.2 Lint (hard, pre-bet; restates existing rules plus one new item)

A ticket fails the lint if any of the following holds:
1. A selection reason cites an earlier-record cell, consensus/top-3, Elo/form/hot streak, model-minus-ask, isotonic EV, Kelly or dropping odds (`REPO_RECIPE_IN_SELECTION`). Items 1–3 of that list are new here; the rest restate CLA-391 and CLA-567.
2. A leg is outside the core 6.
3. A YES player prop is not `*PROT`.
4. A `*PROT` YES leg is under 96c.
5. An NCAAB leg is on a live ticket.

### 7.3 Prototype

`CLA-574_scripts/cla574_xsport_repo_shadow.py` is unexecuted, stdlib only, and has a `--selftest`. Pseudocode:

```
for leg in pool:
    mid = leg.mid or (leg.ask + leg.bid)/2
    row.leg_p = mid
    row.tt_no_lead_f574_1 = cls == TAIL_TOTAL_NO and sport in {nba,nhl,nfl}
                            and 0.80 <= mid <= 0.97 and width_c <= 5
    row.tt_no_shift_display = min(0.99, mid + delta/2) if lead else null
    cpt = cal_p if cal_p != ask else null
    row.model_disagree_c = |p_engine - cpt|*100 ; band ZEN/DRAMA/MELTDOWN
    flags += NON_CORE_SPORT | LIVE_EXCLUDED_SPORT | YES_PROP_WITHOUT_PROT
           | PROT_YES_BELOW_96C | WIDE_QUOTE | TT_NO_NCAAB_OPPOSITE_SIGN
ticket.p_win_mid = prod(mid)              # the number shown to Blaine
ticket.n_tt_no_lead = count(lead legs)
ticket.lint = banned selection reasons + hard flags
```

Usage, after review: `python3 -I cla574_xsport_repo_shadow.py --selftest`, then `--legs data/prewarm_pool/placer_compat_pool.json --slate 2026-12-29 --label D29 --stake-usd 2.50 --reason rank_by_mid --out /tmp/cla574_shadow.jsonl`. The pool needs `sport`, `cls`, `ask` and `bid` per leg. If the placer pool lacks `cls`, derive it with the CLA-453 classifier.

### 7.4 Shadow-output schemas

`cla574_xsport_repo_leg.v1` (one row per leg): `slate_date, ticker, side, sport, cls, series, game, ask, bid, mid, width_c, leg_p, tt_no_lead_f574_1, tt_no_shift_display, model_disagree_c, model_disagree_band, flags[]`.

`cla574_xsport_repo_ticket.v1` (one row per ticket): `label, stake_usd, n_legs, sports[], p_win_mid, n_tt_no_lead, max_legs_same_market_stem, lint[], lint_pass`.

The nightly post-mortem joins results only for dates Blaine has unsealed. Grading appends `y` and `graded_at`, and never rewrites the pre-bet row.

---

## 8. Promotion criteria (pre-registered)

| Item | Bar to promote | Kill rule |
|---|---|---|
| **F574-1** (NBA/NHL/NFL tail-total NO as a preferred booster class, with mid + δ/2 as its leg probability) | On forward, untouched slates only (the sealed Dec 27+ holdout, graded only once Blaine unseals it, then later slates): ≥ 15 dates, ≥ 150 legs, ≥ 60 games. Hit − mid > 0 with **date-clustered t ≥ 3.0**. Positive in both NBA and NHL separately. Positive in both halves of the forward window. Paired-by-date Brier of mid + δ/2 below the mid with t ≥ 2.0. Counted in the ledger, then Blaine's yes | Forward hit − mid ≤ 0 after 10 dates, or NBA and NHL forward signs disagree |
| H-574-B (NCAAB Meltdown band below the mid) | Research only while NCAAB is live-excluded. ≥ 300 forward legs, t ≤ −3.0 | |t| < 1.5 after 300 legs |
| NCAAB tail-total NO mirror | Descriptive. If forward NCAAB stays ≤ 0 while F574-1 passes, record "venue-specific, not a general longshot bias" | — |
| Consensus (R1a) in any sport | First requires a third model source that differs from the mid by ≥ 2c on at least 20% of that sport's legs. Then the same bar as recipe A in CLA-567 (≥ 1,000 legs, Brier below the mid, t ≥ 3.0) | — |
| MLB meltdown-class shadow | Opening Day 2027 + 20 slates. Hit − mid on labelled legs, t ≤ −3.0 for a veto | |t| < 1.5 after 20 slates |

---

## 9. Multiple-testing ledger (this brief)

There are 55 cells in 6 families, listed in `CLA-574_scripts/multiple_testing_ledger.jsonl`:
- X1: 16 descriptive cells;
- X1b: 3 arms;
- X2: 4;
- X3: 12;
- X5: 18 (sport × band, pooled, series);
- X6: 2.

The section's running total is 74 links tested across CLA-203, 293, 391, 482, 567 and now 574, with 0 promotions. The tail-total NO class has been examined five times (CLA-298, the CLA-410–458 post-mortems, CLA-482, CLA-567 by reference, CLA-574). Any forward test must be evaluated at the pre-registered bar above, not at a z already seen.

The best cells are explained:
- NBA/NHL/NFL tail-total NO is the shadow lead.
- NCAAB tail-total NO under mid 0.80 (−48.4 pp) is 9 legs.
- The NFL tail-total NO cells and the NFL disagreement cells are 1–2 games each.

---

## 10. Verified, hypothesised, and not verified

- **Verified (computed here, from `pl473.jsonl`):** every number in §4.1–4.5 and the X6 walk-forward Brier score.
- **Cited, not recomputed:**
  - CLA-482: co-miss clustering, Dabble dispersion, consensus pooled, and the tail-total NO z of 2.86;
  - CLA-391: hot hand, form and the overlap cap;
  - CLA-567: the `*PROT` 96c bands, model Brier by sport, the CLV sign by sport and the NHL 0.97+ overstatement;
  - CLA-196: tail tables for NFL, NCAAF and MLB;
  - CLA-113 (steam), CLA-110 (goalies), CLA-543 (`*PROT` coverage), CLA-191 (MLB median).
- **Hypotheses for Maya:**
  - F574-1: NBA/NHL/NFL tail-total NO is underpriced at the mid, in-sample +8.0 pp.
  - H-574-B: NCAAB legs with model disagreement of 6c or more run under the mid.
  - Mechanism check for F574-1: is the effect the Kalshi longshot bias (`catalog.md:74`)? If so it should appear on *any* NO leg whose YES side is priced 3–20c. CLA-567 found NO ceilings at only +0.5 to +1.2 pp, so if it is the longshot bias, it is far stronger on totals than on props. Test this before believing either explanation.
- **Not verified:**
  - No repository was fetched. Repository descriptions come from `catalog.md` and the earlier briefs.
  - The pre-placement move (mid − `fm`) was not computed, because `fm` has no timestamp.
  - NCAAF and MLB leg behaviour is unknown.
  - The NFL rows span few games (6–13 per class; 2 for tail-total NO).
  - Placed legs are a builder-selected sample.

---

## 11. Reproduction (programs exactly as run, from `research/claude_architect/reports/`)

`P` = `CLA-473_scripts/pl473.jsonl`. Every program starts with the unique-leg prefix and the `st` helper (README).

- **X1:** `… | group_by(.sport+"|"+.cls) | map(select(length >= 20)) | map({cell, full:st, early:(map(select(.d <= "2026-12-18"))|st), late:(map(select(.d > "2026-12-18"))|st)}) | .[]` > `CLA-574_scripts/x1_cell_halves.jsonl`
- **X1b:** `… as $U | ($U|map(.d)|unique) as $D | ($U|map(.sport+"|"+.cls)|unique) as $C | [ $D[] as $d | $C[] as $c | prior = cell legs with .d < $d (n ≥ 30) | act = BOOST if prior z ≥ 2, VETO if ≤ −2, else NONE | T = cell legs on $d ] | st over T by act and by sport` > `x1b_wf_selector_by_sport.json`
- **X2/X3:** `… | map(select(.cpt != null)) | cons = BOTH_UP/BOTH_DN/SPLIT/FLAT at ±2c of mid for pe and cpt | ent = abs(pe − cpt) bands 2c / 6c | st by sport × band, with Brier for mid and pe` > `x2_x3_consensus_entropy.json`
- **X5:** `… | map(select(.cls == "TAIL_TOTAL_NO")) | st (game- and date-clustered) by sport, by mid band, by date, by series; pooled NBA+NHL and non-NCAAB` > `x5_tail_total_no_by_sport.json`
- **X6:** `… TAIL_TOTAL_NO, sport != ncaab | for each date d: δ = mean(y − mid) on earlier legs (n ≥ 20) | p_half = min(0.99, mid + δ/2), p_full = min(0.99, mid + δ) | Brier by date, paired t` > `x6_tt_no_wf_shift_brier.json`

Each pass runs in a few seconds and needs no input other than `P`.
