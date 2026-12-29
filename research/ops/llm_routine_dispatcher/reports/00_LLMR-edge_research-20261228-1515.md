# Edge Research Cycle — 2026-12-28 1515 PT

**Lane:** Freebuff research routine (paused-routine offload)  
**Scope:** NBA, NFL, NHL, NCAAB, NCAAF, MLB; full game and 1Q/1H/1P period markets  
**Data cutoff:** all cited evaluation evidence is dated **on or before 2026-12-26**; Dec 27–28 results are marked **post-cutoff context** and are not used as evaluation data  
**Mode:** research and analysis only. No bets, no RFQs, no live-model edits, no recorder or process changes, no SQLite opened, no credentials read, no git commit or push.  
**Rules in play:** Protected Picks stay on for Kalshi parlays; Dabble slips are exactly 16 legs; stakes in dollars; nothing goes live without Blaine's explicit yes.  
**Companion ledger:** `research/freebuff_runs/00_LLMR_edge_research_20261228_1515_variant_ledger.csv` — **59 variant rows** including mirrors, 15 period 95–97c sensitivity cells, and the data-gate rows.

---

## 1. Bottom line

**No new candidate earns a promotion or an `EDGE=True` label from this cycle.**

- The evidence base still has **0 theories that passed OOS** (Edge Scout leaderboard, Dec 9 snapshot: 50 rows — 0 Passed OOS, 7 Promising-needs OOS, 15 In test, 9 Idea, 15 Failed, 4 Retired; Dec 26 refresh found no pass).
- The all-time audit (`PAPER_TEST_READY.md`, Dec 28 06:37 UTC) has **0 PAPER_TEST_READY** candidates: 2,546 deduplicated idea records, 1,733 tested dead ends, 813 untested/high-leverage, **0 certified winners**.
- The broad real-ask 85–95c safe-floor baseline is negative after fees: W6-D27 timing panel (Dec 3–26, 23 ET dates) all-sport 0–1h 85–90c n=6,285, hit 86.7% vs ask 87.1%, ROI **-1.61%** (date t=-2.82); 90–95c n=8,794, hit 91.1% vs ask 92.5%, ROI **-2.53%** (date t=-6.05, BH q<=0.05).
- As post-cutoff context only: the already-written Dec 27 nightly deep report has 33,880 legs / 980 games, model Brier 0.132278 vs ask 0.128553, ROI **-2.70%** all legs and **-3.02%** on model-edge legs.
- This cycle **nominates 3 research-only screens** (no bets), **watches 5** near-misses, **kills 10** apparent winners / existing structures as false positives or already-failed families, and records **1 data-gate umbrella** (4 sport rows).

### Verdict summary

| Verdict | Candidates |
|---|---|
| **NOMINATE: research-only screen / forward-shadow** | ER2-09 NBA raised-line / above-last-20 UNDER real-ask replication (T20/T21); ER2-11 NCAAB Kalshi vs sharp-book late divergence/steam; ER2-16 NBA near-miss line inversion |
| **WATCH (not ready, no new claim)** | ER2-06 NHL KXNHLPTS NO 80–85c; ER2-10 NBA YES90 ticket construction; ER2-14 NFL extreme alt totals/spreads + weather; ER2-17 NHL pre-confirmation backup predictor; ER2-18 in-game live trigger overlay |
| **KILL** | ER2-01 NBA 4Q SPREAD NO 85–90c; ER2-02 NBA 1H TOTAL NO 85–90c; ER2-03 NBA 3Q TOTAL YES 85–90c; ER2-04 NBA 2H TOTAL YES 90–95c; ER2-05 NHL 3P SPREAD NO 85–90c; ER2-07 period 95–97c sensitivity family; ER2-08 protected `*PROT` YES under 96c / `*PROT` NO; ER2-12 NBA favorite alt-spread cushion; ER2-13 NBA extreme alt totals UNDER/O; ER2-15 NCAAB alt-rung opposite tail 5–35c |
| **DATA GATE (no test possible today)** | ER2-19a NFL props/periods; ER2-19b NCAAF; ER2-19c MLB; ER2-19d NCAAB player props/periods |

**One-line mechanism read:** every new price-level pattern this cycle either flips negative in the chronological test half, is a single multiple-testing cell of 15, or is already tested negative on both tails. The remaining live questions are selection/measurement screens (raised-line unders, NCAAB late divergence, near-miss inversion), not certified per-leg edges. No safe floor, protected prop, winning-side alternate, or extreme tail total currently beats the executable Kalshi ask after the exact taker fee.

---

## 2. Evidence state used for this cycle

### 2.1 Leaderboard baseline

From `research/edge_scout/LEADERBOARD.md` (Dec 9 snapshot with later refresh notes):

- **Standard:** executable Kalshi side ask + exact taker fee `ceil(0.07*p*(1-p)*100)/100` (or Dabble 0.5345 per-leg break-even); fresh games after freeze; game-clustered CIs; one look unless preregistered; multiple-comparison count stated.
- **E1 Failed** (wide-book NBA legs): final OOS Dec 23, n=442 / 58 games, hit 0.7036 vs ask 0.7851, ROI **-11.67%** [-18.04%, -4.83%].
- **E2 Failed** (combo maker cut): OOS n=110 fills / 39 waves, median all-in maker cut **1.6539x** [1.4292, 1.9716]; realized Dec 9–22 settled 1 win in 102, **-$152.73 on $159.39 (-95.8% ROI)**.
- **E3 Failed** (late-news lag): 60s shadow retest OOS n=47 events, **-4.91c/contract**; 0/47 net positive.
- **E4 In test** (model+market blend): pooled n=135 / 45 games, hit-ask **-0.0743** [-0.1496, -0.0093], ROI -9.3%; true-blend n=42 CI includes 0.
- **E6 Failed** (NO props ask >=75c): OOS ROI **-2.49%** [-4.41, -0.62].
- **E10 Failed** (favorite-longshot): every Kalshi price bucket negative after fee; forward 0.95+ **-3.1%** ROI.
- **T19 Failed** (pooled model-vs-price): 7,134 live-only legs / 257 games, hit 83.39% vs ask 84.48%, ROI **-2.26%**.
- **Promising-needs OOS:** E7; T10; T18; T20/T21/T22 (Dabble feed HTTP 403 since Dec 18); T28.
- **T20/T21 exact status:** T20 (NBA UNDER when book line >=15% above prior last-20 average) n=262 / 47 games, hit **0.5687** vs 0.5345, Wilson [0.5082, 0.6273], one-sided p 0.147; screen n=11,006 hit 0.5764 ROI +7.8%; pseudo-OOS n=4,890 hit 0.5869 ROI +9.8%; direct Dabble lines 259 settled, rule UNDER n=67 hit 0.5522 (z +0.29, not significant). T21 (line raised >=15% from previous quoted game) n=177 / 37 games, hit **0.5311**, Wilson [0.4577, 0.6032], p 0.567. Kalshi proxy pricing for pooled UNDER EDGE-0496: screen ROI +0.9% p=.16; OOS +2.0% p=.069. **No real-Kalshi-ask test exists.**

### 2.2 Recent findings that change the prior

- **Dec 28 period scan (MA-01, real Kalshi period snapshots, 79,340 tickers / 49 ET dates 2026-11-06..2026-12-26):** 63 formal variants, **0 BH-certified winners**; 4 cells have positive train and test, all NBA 1H TEAMTOTAL YES 85–90c and 90–95c (the prior cycle's ER-01/ER-22). The new period cells this cycle (4Q SPREAD NO, 1H TOTAL NO, 3Q TOTAL YES, 2H TOTAL YES, NHL 3P SPREAD NO) have positive full-sample ROI but negative test-half ROI.
- **Dec 28 protected-prop follow-throughs (CLA-808 / CLA-811, data <= Dec 26):** `*PROT` YES at 85–96c runs **-4.34pp vs ask** (377 legs, 33 games, z -2.13) and -1.86pp vs the standard-series mid; the 93–96c band is the trap (88 legs, hit .864 vs ask .939). Only the 96c+ all-hit anchors look positive (42/42 with standard mid, ask .974, Wilson LB .916; overlapping 84/84 and 93/93 samples), and they are small/overlapping. `*PROT` NO is strictly dominated by standard NO.
- **Dec 28 leg-selection findings (CLA-809, data Dec 3–26):** 15 tight 70–90c cells / 17,089 legs; one lead: **NHL points NO 80–85c** n=385 / 106 games, hit **.875** vs mid .814, **+6.2pp** (z 3.04; +5.3pp vs ask; ~0.035 after Bonferroni). One cell of 15; player NO legs are barred live. NCAAB late joiners beat their 6h mid by +2.3pp (z 3.15; descriptive steam, not a selector). Kalshi ladders are already monotone at the mid (0/15,682 legs moved by isotonic).
- **Dec 28 studies already on disk (all NO EDGE):** FBQ-887 NHL goalie confirmation drift (28 test cells 0 pass; test only 12 ET dates); FBQ-888 meta-label mid-error (selected ROI -2.76%); FBQ-889 conformal abstention; FBQ-890 coherent ladder quantile net; FBQ-891 NHL pull hazard (F3 INCONCLUSIVE); FBQ-892 Dirichlet team-share coherence; FBQ-893 winner's-curse shrinkage; FBQ-894 Q1 two-foul bench (855 tests, 0 BH/Holm); FBQ-895 backup-C rim drop-off (774 tests, 0); FBQ-896 teammate rebound cannibalization; FBQ-AC1228-2R opponent-big-OUT REB rigor (fee sign bug corrected; NO EDGE); FBQ-AC1228-5 NFL locked-seed rest (NO EDGE); DISC-011 TTE-bucket calibration (NO EDGE).
- **Alpha digest (Dec 27–28 cycles):** all items are PENDING AUDIT, not evidence. Relevant stubs: Gaussian copula joint box-score distribution; domain-specific prediction-market calibration; same-game parlay odds underpay article; base-rate prior shift; time-to-expiry calibration (already tested NO EDGE in DISC-011); cross-book lead-lag. No new certified leg edge.
- **Data facts confirmed read-only for this cycle:** `quote_time_log` (Dec 3–28, 587 snapshots, 3.1M rows) covers series NBA 3PT/AST/PTS/REB/GAME/SPREAD/TOTAL, NCAAB GAME/SPREAD/TOTAL, NFL GAME/SPREAD/TOTAL, NHL PTS/GAME/SPREAD/TOTAL; **no NCAAB/NFL player props, no period series, no PROT tickers**. `results.jsonl` has 34,399 lines / 31,540 tickers; series counts include KXNCAAMBTOTAL 7,637, KXNCAAMBSPREAD 6,624, KXNBAREB 4,847, KXNBAPTS 4,474, KXNBA3PT 4,442, KXNBAAST 3,324, KXNHLPTS 2,611, KXNCAAMBGAME 440; only 14 ticker strings contain PROT. `fs_parlay_legs.parquet` (949,971 rows, 2023-26) has NBA consensus_main 147,886 rows, NBA translated_main_fair 631,421 (synthetic; calibration only), NCAAB book_game_contract 68,286, NFL book_contract 82,076, NHL book_contract 20,302. `fs_parlay_forward_legs.parquet` has 59,814 real `kalshi_ask` legs (NCAAB 51,051 / 43 dates, NBA 7,280 / 15 dates, NHL 1,483 / 35 dates; 2026-10-13..2026-12-16).

### 2.3 Data census for candidate designs

| Input | Coverage | Guardrail |
|---|---|---|
| MA-01 period panel | `research/strategy_lab/leg_selection_grid_data/periods/snapshots.json` + `mk_*.json`; 79,340 tickers, 49 ET dates, 9,204 events; T-2h top-of-book, no sizes | real asks only; spread <=0.05; exact fee; single 2026-27 season |
| Kalshi pregame snapshots | `research/model_continuous/quote_time_log/log/*.parquet`; 587 snapshots Dec 3–28 (pre-Dec-27 for evaluation); 3.1M rows | use only dates <= 2026-12-26 for evaluation; ET slate dates |
| Settled results | `research/forward_tracker/results.jsonl`; 31,540 tickers; NBA props / NHL PTS / NCAAB totals-spreads-game | settle from batch19 score files for NBA/NFL/NHL game markets; do not slice raw UTC |
| Historical real-vig legs | `fs_parlay_legs.parquet`; NBA consensus_main 147,886; book_contract NFL 82,076 / NHL 20,302; NCAAB book_game_contract 68,286 | `translated_main_fair` never used for ROI (ask == fair) |
| Forward real-ask legs | `fs_parlay_forward_legs.parquet`; 59,814 kalshi_ask legs | real asks; dates 2026-10-13..2026-12-16 |
| Sharp book snapshots | `research/runpod_gpu/batch19_build/data/book_game_snapshots_dec.parquet`; 1.5M rows, 33 books | real-vig consensus baseline; not a Kalshi ask |
| Player box scores | `nba_box_player_games.parquet` (6,579 player-games, 2026-11-18..2026-12-26); ESPN raw box files | 2023-25 player box scores not on disk (feature gap) |
| Protected props | local placed *PROT legs 506 pairs / 4 ET dates Dec 21–25; 722 unique *PROT YES Dec 21–26 | 15+ ET-date gate not met; scalar settlements 11 legs on 5 player-games |

---

## 3. Candidate assessments

Each candidate lists mechanism, existing evidence / near-miss line, inverse mirror, false-positive risk, data needed, leak-free walk-forward design, and verdict. New primary ids use the prefix `ER2-`; all variants and mirrors are in the companion ledger.

### Safe floors

#### ER2-01 — NBA 4Q SPREAD NO, ask 85–90c

- **Mechanism:** 4Q spreads are priced off the full-game spread and 4Q scoring variance; the high-probability spread side may not fully reflect late-game fouling, garbage time and pace.
- **Existing evidence:** MA-01 real Kalshi pregame quotes, n=295 / 46 dates / 196 games, mean ask **.8723**, hit **.8949**, hit-ask **+2.26pp**, post-fee ROI **+1.46%**, date-cluster t **1.90**, one-sided p .032, **BH q=1.0**; train ROI +6.99% (n=72) vs **test ROI -0.33%** (n=223). One of 63 formal period variants; 0 BH winners.
- **Near-miss line:** full-sample +2.26pp and t=1.90 look close; the chronological test half is negative.
- **Inverse mirror:** 4Q SPREAD YES complement (~10.5% hit); priced as a longshot (~13–16c), fee-heavy; not separately tested. **Kill as mirror.**
- **False-positive risk:** very high (63-cell family selection; test-half flip; single season; T-2h quotes with no depth).
- **Data needed:** existing period panel; forward 15+ ET dates after freeze.
- **Walk-forward design:** freeze `NBA 4Q SPREAD NO, ask 0.85–0.90, spread<=0.05`; score on new ET dates at last pre-tip ask + exact fee; date- and game-clustered bootstrap; BH over the full period-floor family (m>=63, not just this cell); require test ROI > 0 and CI lower > 0; report paired YES mirror.
- **Verdict:** **KILL — false positive.** Record the near-miss only.

#### ER2-02 — NBA 1H TOTAL NO, ask 85–90c

- **Mechanism:** 1H totals are noisier and open wider; public over-bias or stale full-game totals could leave the under side at 85–90c underpriced.
- **Existing evidence:** MA-01 n=368 / 47 dates / 297 games, mean ask **.8709**, hit **.8886**, hit-ask **+1.77pp**, ROI **+0.85%**, date t **0.75**, **BH q=1.0**; train +1.81% vs **test -0.13%**.
- **Inverse mirror:** 1H TOTAL YES (~11.1% hit) at longshot price; fee drag. **Kill as mirror.**
- **False-positive risk:** high (weak t, test negative, multiple-testing family).
- **Data needed / design:** same period panel; freeze band; new ET dates; exact fee; BH family; require test ROI > 0 and CI lower > 0.
- **Verdict:** **KILL.**

#### ER2-03 — NBA 3Q TOTAL YES, ask 85–90c

- **Mechanism:** third-quarter totals can revert after halftime; the high-probability over side at 85–90c may be mispriced if the market anchors on full-game pace.
- **Existing evidence:** MA-01 n=187 / 46 dates / 186 games, mean ask **.8668**, hit **.8824**, hit-ask **+1.55pp**, ROI **+0.72%**, date t **-0.30**, **BH q=1.0**; train +2.81% vs **test -0.53%**.
- **Inverse mirror:** 3Q TOTAL NO (~11.8% hit) longshot; kill as mirror.
- **False-positive risk:** high.
- **Verdict:** **KILL.**

#### ER2-04 — NBA 2H TOTAL YES, ask 90–95c

- **Mechanism:** 2H totals at high price may be safer than 4Q; halftime adjustments and pace could leave a small gap.
- **Existing evidence:** MA-01 n=187 / 29 dates / 116 games, mean ask **.9216**, hit **.9305**, hit-ask **+0.89pp**, ROI **-0.10%**, date t **0.02**, **BH q=1.0**; train +7.04% on n=9 vs **test -0.46%**.
- **Inverse mirror:** 2H TOTAL NO (~7.0% hit) longshot; kill as mirror.
- **False-positive risk:** very high (train n=9; full ROI negative).
- **Verdict:** **KILL.**

#### ER2-05 — NHL 3P SPREAD NO, ask 85–90c

- **Mechanism:** NHL 3P spreads (empty net, late pulling) may have systematic bias on the high-prob side.
- **Existing evidence:** MA-01 n=291 / 47 dates / 202 games, mean ask **.8695**, hit **.8694**, hit-ask **-0.003pp**, ROI **-1.13%**, date t **-0.92**, **BH q=1.0**; train -2.12% vs test +0.17%.
- **Inverse mirror:** NHL 3P SPREAD YES (~13.1% hit) longshot; kill as mirror.
- **False-positive risk:** high; zero hit-price gap.
- **Verdict:** **KILL.**

#### ER2-06 — NHL KXNHLPTS NO, ask 80–85c (near-miss lead)

- **Mechanism:** player points NO at 80–85c may be systematically underpriced because the market overweights star ceiling outcomes; this is the same family as ER-08 (NHL points NO line 1.5 80–85c).
- **Existing evidence:** CLA-809 T5 (Dec 3–26 tracker, tight 30-min quotes): n=385 / 106 games, hit **.875** vs mid **.814**, **+6.2pp** vs mid (z=3.04), **+5.3pp** vs ask; one cell of 15, ~0.035 after Bonferroni. ER-08 on real Kalshi asks: n=416, ROI **+3.8%**, **BH q=.348**. Leaderboard: Promising? No — ER-08 is still WATCH, not nominated.
- **Near-miss:** +6.2pp is the only |z|>=3 selector cell in CLA-809's 108-cell ledger, but it is 1 of 15 in T5 and the earlier real-ask test has q=.348.
- **Inverse mirror:** NHL points YES 80–85c complement (~12.5% hit) is rare/longshot; **KILL as mirror.**
- **False-positive risk:** high-moderate: one cell of 15, multiple-testing borderline, player NO legs are barred live by standing order, and quotes are at 30-min snapshot.
- **Data needed:** real-ask KXNHLPTS NO legs with exact fee; historical real-vig NHL book_contract (20,302 rows); forward shadow quotes.
- **Walk-forward design:** freeze `NHL KXNHLPTS NO, ask 0.80–0.85, spread<=0.05` before new dates; score every settled leg on 15+ new ET dates at last pre-tip ask + exact fee; require n>=300 legs, date- and game-clustered CI lower > 0, BH q<=0.05 over the NHL props family and over the original 15-cell T5 family; report YES mirror and the standing-order block.
- **Verdict:** **WATCH — forward-shadow only, no promotion.** Do not override the live NO-ceiling standing order.

#### ER2-07 — NBA period 95–97c sensitivity family

- **Mechanism:** high-price period legs at 95–97c might be "safe floors" if calibration error exceeds the extra fee.
- **Existing evidence:** MA-01 sensitivity (outside primary BH family): 15 cells, n=58–554; best 1Q TOTAL NO n=115, hit .9652 vs ask .9534, hit-ask +1.18pp, ROI **+0.19%**, t=-0.32; 2Q TOTAL NO +0.05%; all other cells negative down to -3.37%. No cell exceeds fee/noise; 0 certified.
- **Inverse mirror:** complements ~3–7% hit at 3–5c; fee-dominated; **KILL as mirror.**
- **False-positive risk:** very high (cheap cell, near-zero ROI, no BH).
- **Verdict:** **KILL — noise.** All 15 cells logged in the companion ledger (`ER2-07a..o`).

### Protected props

#### ER2-08 — Protected `*PROT` YES early-exit scalar vs standard

- **Mechanism:** Kalshi `*PROT` props settle to scalar `p0` when a player exits in 1H and misses the line; if the market underprices that protection (especially for injury-prone players), `*PROT` YES could beat standard YES.
- **Existing evidence:** FBQ-742: local paired `*PROT` vs STD quotes n=506 / 4 ET dates; observed ask basis **1.70c**, fee diff -0.08c, net surcharge **1.63c**; expected 1H protection value ~**1.06c** at p0=.90; `*PROT` only helps YES, and PROT NO is strictly dominated. CLA-808/CLA-811: `*PROT` YES 85–96c n=377, hit **.859** vs ask **.903** (**-4.34pp vs ask**, z -2.13; -1.86pp vs standard mid); the 93–96c near-miss band n=88 hit .864 vs ask .939; NFL `*PROT` YES under 96c **-18.0pp** (76 legs, 7 games, t -2.28); 96c+ all-hit small samples (42/42 vs ask .974, Wilson LB .916; 93/93 non-scalar; overlapping prior 84/84).
- **Near-miss line:** 96c+ `*PROT` anchors are the only positive cell, but 1 miss erases the edge; Wilson lower bound .916 is below the ~.974 ask; 4–31 dates/games only.
- **Inverse mirror:** `*PROT` NO vs STD NO — dominated by rule (1H exit + missed line turns winning NO into p0_NO, and PROT spread is wider). **KILL.**
- **False-positive risk:** high for 96c+ (small all-hit, overlapping subsets); under-96c is reliably negative.
- **Data needed:** `*PROT` quote history for 15+ ET dates; PBP 1H exit labels; scalar settlement values; standard-series mids for twins.
- **Walk-forward design:** freeze `*PROT` YES only; pair each `*PROT` leg to the standard twin at the same snapshot; predict E[scalar payout] from causal prior 1H-exit rate; trade only if ask premium < expected protection value + fee; 15+ ET dates; game/date clustered CI; BH over markets × ask bands; report `*PROT` NO mirror and the 93–96c trap.
- **Verdict:** **KILL for `*PROT` YES under 96c and `*PROT` NO; WATCH 96c+ forward-shadow only (no promotion).**

#### ER2-09 — NBA raised-line / above-last-20 UNDER on real Kalshi asks (T20/T21 replication)

- **Mechanism:** when a player prop line is raised sharply above the player's prior last-20 average (T20) or raised >=15% from the previous quoted game (T21), the market overreacts to recent form; the UNDER side then hits above the executable ask. Public over-betting on overs and star players is the proposed source.
- **Existing evidence:** T20 Dabble actual lines: n=262 / 47 games, hit **.5687** vs .5345, Wilson [.5082, .6273], p .147; screen n=11,006 hit .5764 ROI +7.8%; pseudo-OOS n=4,890 hit .5869 ROI +9.8%; direct Dabble lines 259 settled, rule UNDER n=67 hit .5522 (z +0.29, NS). T21 n=177 / 37 games, hit .5311, p .567. Kalshi proxy pricing EDGE-0496: screen ROI +0.9% p=.16; OOS +2.0% p=.069. **No real Kalshi ask test.**
- **Near-miss line:** T20 56.87% vs 53.45% break-even is the best new lead, but p=.147 and only 9 dates; T21 is below break-even.
- **Inverse mirror:** raised-line OVER is the public side; test paired over/under on the same line and popularity tier, plus T21 line-lowered OVER. Both are logged as mirrors; no separate claim.
- **False-positive risk:** high (post-hoc line-raise thresholds; public-bias confound; small n; proxy pricing; player box scores for prior-20 average only exist from Nov 18, 2026 in `nba_box_player_games.parquet`).
- **Data needed:** `quote_time_log` NBA props (KXNBAPTS/REB/AST/3PT, 19 ET dates Dec 3–26, 28,233 settled close legs / 14,126 tickers / 17 ET dates / 109 games per FBQ-742), `results.jsonl`, `nba_box_player_games.parquet`, historical real-vig NBA `consensus_main` (147,886 rows, no synthetic). For T21 use the modal line per player-game across snapshots; for T20 use prior last-20 average from strictly earlier games (note missing Oct 20–Nov 17 box scores locally).
- **Walk-forward design:** pre-register two rules (T20 and T21) on main-line Kalshi player props; fixed chronological split (train Dec 3–10, test Dec 11–26) + forward shadow; real side ask only, spread<=0.05, exact fee; date- and game-clustered bootstrap; BH over 4 stats × 2 rules × 2 sides = 16 cells (plus the T21 mirror); require n>=300 legs / 15+ ET dates, test ROI > 0, both clustered CI lower > 0, BH q<=0.05; report paired O/U mirrors and price-matched placebo.
- **Verdict:** **NOMINATE — low-cost real-ask replication screen.** No promotion; expect null; false-positive flag high.

### Winning-side alternates

#### ER2-10 — NBA "YES90" winning-ticket construction replication

- **Mechanism:** tickets built from >=90c legs with role certainty and a market-type whitelist may cover more often than the joint ask product implies; cash-out vs hold-to-settle EV is the second question.
- **Existing evidence:** Dec 27 D27_NBA_YES90_250X and 100X won (cashed 7:23 PM PT for +$516.42; holding would have paid $1,527.26), from `research/calibration/2026-12-28.md` — **post-cutoff context only, not evaluation**. Queued `FBQ-AC1228-6` win autopsy/replication/cash-out EV; no certified rule. A single slate's two winners are not evidence.
- **Inverse mirror:** fade YES90 (NO side of 90c+ legs) and the hold-vs-cash-out counterfactual; no evidence; test paired.
- **False-positive risk:** very high (two winning tickets from one slate; selection; cash-out path; many losers).
- **Data needed:** `real_kalshi_combos.jsonl` read-only (Dec 27+ outside evaluation; only context), graded leg history since Nov 10, multi-season walk-forward, real asks; no synthetic fair.
- **Walk-forward design:** write the YES90 rule (price band, market whitelist, max legs/game, role gate) before new tickets; walk-forward across NBA seasons; joint hit vs correlation-adjusted market product; fee-adjusted ROI on real asks; game/date clustered CI; BH; dual baseline; hold vs cash-out using recorded bids; forward shadow only.
- **Verdict:** **WATCH (queued; no edge claim).** Do not promote from two winners.

#### ER2-11 — NCAAB Kalshi vs sharp-book late divergence / steam

- **Mechanism:** thin NCAAB markets; a large Kalshi vs sharp-book gap at a fixed minutes-to-tip, or late NCAAB steam (joiners), may identify the winning side; any edge must beat the 1–2c taker fee.
- **Existing evidence:** FBQ-885 found game-winner price-path momentum uninformative; queued `FBQ-909` tests NCAAB book-vs-Kalshi late divergence. CLA-809 T1b: NCAAB late joiners n=1,672, hit .943 vs 6h mid **+2.3pp** (z=3.15); faders -3.5pp (z=-1.21); "descriptive steam, not a selector"; NCAAB 30-min snapshot admits 47% more qualifying lines. No real-ask ROI test yet.
- **Near-miss line:** joiners +2.3pp (z 3.15) is descriptive market movement, not a priced leg edge.
- **Inverse mirror:** fade the divergence / NCAAB faders; test paired; no separate claim.
- **False-positive risk:** high (many thresholds; post-hoc gap; book close baseline; steam is descriptive).
- **Data needed:** `quote_time_log` NCAAB (1.2M rows / 24,659 legs / 21 dates per FBQ-831), `book_game_snapshots_dec.parquet` (1.5M rows / 33 books), outcomes.
- **Walk-forward design:** fix minutes-to-tip (e.g., 60/30 min); pre-register gap threshold vs de-vig consensus; walk-forward train Dec 3–10, test Dec 11–26 + forward; real asks, spread<=0.05, exact fee; BH over sports × markets × sides × thresholds; date/game clustered; require CI lower > 0 and test ROI > 0; report paired fade.
- **Verdict:** **NOMINATE — research-only screen (queued FBQ-909).** Expect null; no promotion.

#### ER2-12 — NBA favorite alt-spread cushion, ask 85–90c

- **Mechanism:** a cushioned favorite alternate spread (+1.5 / -1.5 / -2.5) at 85–90c may be safer than the moneyline and mispriced.
- **Existing evidence:** W1-D27 real Kalshi NBA conservative favorite alt spread 85–90c n=11, hit .909, ask .869, ROI +3.4%, test n=9 +1.1%, **BH q=1.0**; 90–95c n=2; FBQ-242: no historical alt-spread prices exist locally; only NHL fav +1.5 tested (not replicate). Underdog cushion 85–90c n=186, hit .866, ROI **-1.8%**; 90–95c n=261, hit .877 vs ask .923, ROI **-5.9%**.
- **Inverse mirror:** underdog cushion (negative large-n); **KILL.**
- **False-positive risk:** very high (n=11; no F1/F2 history; BH q=1).
- **Data needed:** multi-season alt-spread asks; current Dec-2026 panels only (18 dates NBA spreads).
- **Verdict:** **KILL — small-n, no historical replication.**

### Extreme tail totals

#### ER2-13 — NBA extreme alt totals UNDER (high line), ask 85–95c

- **Mechanism:** extreme alt overs are public longshots; the high-line UNDER side at 85–95c could be a safe floor, or the whole extreme tail could be overpriced.
- **Existing evidence:** FBQ-798 NO EDGE: historical F1/F2 real-vig alt ladder total_high_under 85–90c ROI **-3.84% / -5.56%**; 90–95c **-4.75% / -5.69%**; F3 hit .908 vs ask .923, ROI **-2.65%**; no cell passes BH/Holm; no clustered CI lower > 0. Blowup vetoes no pass.
- **Inverse mirror:** extreme low-total OVER (`total_low_over`): F1/F2 85–90c ROI **-2.72% / -1.52%**; 90–95c **-2.76% / -2.01%**. Both tails negative; **KILL.**
- **False-positive risk:** low (negative evidence already); any post-hoc cell is selection.
- **Verdict:** **KILL (existing negative evidence; both tails).**

#### ER2-14 — NFL extreme alt totals/spreads + weather veto

- **Mechanism:** extreme alt totals/spreads with weather, key-number and blowup vetoes could leave a cushion; NFL totals in wind/cold may be mispriced.
- **Existing evidence:** FBQ-799 **INCONCLUSIVE**: historical real-vig F1/F2; one near-miss cell F1 spread_cushion +7.5 85–90c n=55 / 33 dates, hit .9636 vs ask .8723, ROI **+9.22%** CI [+2.97,+13.54]; most cells negative; no cell passes BH/Holm; precipitation and PBP absent; F3 has zero alt quotes; 2023-24 alt ladder absent.
- **Near-miss line:** the +7.5 cushion cell is one of many; do not cherry-pick it.
- **Inverse mirror:** opposite side / weather fade; no separate positive evidence; paired only.
- **False-positive risk:** very high (many cells; n=55; key-number lumps; weather already in close).
- **Data needed:** precipitation, PBP, multi-season close_alts (starts 2024-09), NFL period/alt quotes/outcomes.
- **Walk-forward design:** if revisited, pre-register one weather/veto rule and one side; F1/F2 season folds; exact fee; game/date clustered; BH over the full grid; require CI lower > 0; no post-hoc +7.5 selection; period markets only if data arrive.
- **Verdict:** **WATCH / DATA GATE.** No forward test today.

#### ER2-15 — NCAAB alt-rung opposite tail 5–35c

- **Mechanism:** NCAAB totals have fat tails; far-over YES / far-under NO at 5–35c may be mispriced vs a Student-t/PBP model.
- **Existing evidence:** FBQ-498 **NO EDGE**: 1,830 tests; BH<=0.05 = 0; Holm<=0.05 = 0; F3 mapped 6,356 NCAAB total legs / 609 games / 17 dates, outcome agreement .998; no ROI pass; maker sim ran (rows 9,989, NCAAB mapped 1,676, 10 dates).
- **Inverse mirror:** both tails were inside the tested family; none passed; **KILL.**
- **False-positive risk:** low (extensive negative test).
- **Verdict:** **KILL.**

### Near-miss / inversion

#### ER2-16 — Near-miss line inversion (NBA)

- **Mechanism:** when a leg barely misses (e.g., player under by 1 point, or over line -0.5), the next-game market/line may overcorrect; evaluate the inverse side pregame, or test reversal/continuation of the prior near-miss (E9 recency). A line that barely hit means the opposite side would have easily hit, so both "near-miss inverse" and "near-hit fade" are tested.
- **Existing evidence:** queued `FBQ-FS-20261228-0809-0009` — untested. Related negative: 0/38 NBA situational factors survive closing lines; E9 recency untested (nominated in 0615); T23 bounce/letdown failed (adjusted gap +0.98pp; bar 2.5pp). `fs_parlay_legs.parquet` has `f_prior_miss` on 629,322 NBA rows but **only `translated_main_fair` (synthetic; no ROI)**; real-vig NBA `consensus_main` 147,886 rows have `f_mean` / `f_pct_min20` but no `f_prior_miss`; forward real-ask legs 59,814 (NCAAB/NBA/NHL) lack prior-miss features. NBA 2026-27 box scores start 2026-11-18 (6,579 player-games).
- **Near-miss line:** no direct near-miss metric yet; must be built causally from prior game actual vs line.
- **Inverse mirror:** near-hit continuation (bet same side next game) vs near-miss inversion; paired test; a reversal edge and a momentum edge cannot both hold.
- **False-positive risk:** very high (post-hoc near-miss definition; small margins; many thresholds; synthetic historical features; short 2026-27 box window).
- **Data needed:** real Kalshi NBA props + results + box scores for 2026-27; multi-season real-vig NBA consensus_main for feature construction (hit/actual available); `fs_parlay_forward_legs` for real-ask leg coverage; do not use synthetic rows for ROI.
- **Walk-forward design:** build `prior_near_miss` strictly from games before each date (distance = |actual - line| <= 1.0 or line - actual within 0.5); chronological train on 2023–25 real-vig NBA consensus_main (n=147,886), holdout on 2026-27 Dec-2026 real Kalshi asks (fresh dates); pre-register thresholds and inverse rule; paired near-miss vs near-hit; BH over sports × markets × thresholds × sides; exact fee; date/game clustered CI; require n>=300 legs / 15+ ET dates and CI lower > 0; report complement (the opposite side of the barely-hit line) explicitly.
- **Verdict:** **NOMINATE — low-cost screen (queued); expect null.** No promotion.

### Environment / live / data gates

#### ER2-17 — NHL pre-confirmation backup-starter predictor

- **Mechanism:** the market may not fully price backup-starter probability before the 10:00 ET confirmation; a pre-10am predictor (schedule, rest, prior-start share) could select totals/spreads.
- **Existing evidence:** FBQ-887 **NO EDGE** on pre-confirmation→close drift: all +0.11c (t=0.55, p=.58); clean +0.07c vs >=1 backup +0.48c; difference +0.12c (t=0.22, p=.82); tail NO asks tighten -0.48c identically in clean and backup; 28 test cells 0 pass; only 13 test ET dates (12 with pre-confirmation main quote). Status labels thin: 51 CONFIRMED / 19 LIKELY / 6 UNCONFIRMED on 5 dates.
- **Inverse mirror:** clean-starter fade; paired only; no evidence.
- **False-positive risk:** high (thin labels; small sample; goalie info already in overnight price).
- **Data needed:** goalie status history ≥15 ET dates; pre-10am predictor; real Kalshi NHL totals/spreads; sharp closing baseline.
- **Walk-forward design:** pre-register predictor and side; chronological folds (historical goalie_games 2024-26; forward 2026-27); exact fee; game/date clustered; BH; require ≥15 dates and ≥50 bets/cell; report totals and spreads and both sides.
- **Verdict:** **WATCH / DATA GATE.** Low prior; no new claim.

#### ER2-18 — In-game live trigger overlay (NBA Q1 second-foul bench; backup-C fouls)

- **Mechanism:** pregame signals were null because foul trouble is unpredictable (FBQ-894/895); conditional on the event happening live, the prop market may lag, allowing live entry.
- **Existing evidence:** FBQ-894 855 tests, 0 BH/Holm; FBQ-895 774 tests, 0; both **NO EDGE** pregame. Next branch is live-only and needs live snapshots plus fill-conditional maker simulation.
- **Inverse mirror:** live opposite side; paired only; no evidence.
- **False-positive risk:** high; requires live quote timing; maker claims require `maker_fill_simulator.py` on `fbq404_work/shadow_sim.parquet` (not available for live rows locally).
- **Data needed:** live PBP trigger timestamps + live Kalshi prop quotes; maker sim; **data gate today**.
- **Walk-forward design:** pre-register trigger (2nd foul time, score margin, player foul rate) and side; live quote at trigger + exact ask/fee; compare to pregame; game/date clustered; BH; no maker claim without fill-conditional adverse-selection sim.
- **Verdict:** **DATA GATE / WATCH** (not a pregame parlay leg; no test today).

#### ER2-19 — Multi-sport data gates

- **ER2-19a NFL:** `quote_time_log` NFL has only KXNFLGAME/SPREAD/TOTAL (no player props); 0 NFL results rows in `results.jsonl`; no period series; Dec-2026 Odds API alternate ladders are Over-only; no 2025/26 Kalshi prop asks. **DATA GATE.**
- **ER2-19b NCAAF:** 0 CFB rows in `quote_time_log`, `results.jsonl`, `fs_parlay_legs`; 336 games in 2026, no multi-season; **DATA GATE.**
- **ER2-19c MLB:** off-season; no local MLB period/F5 outcomes or prices; **DATA GATE.**
- **ER2-19d NCAAB:** 0 NCAAB player props in `quote_time_log`; `results.jsonl` has NCAAB totals/spreads/game only; no NCAAB period markets in MA-01; 9 dates of Dec-2026 book-close props only. **DATA GATE.**
- **Mirror:** none tradable until prices and outcomes exist. **Verdict: DATA GATE.**

---

## 4. Near-miss lines and inverse/mirror registry

A line that barely hit means the opposite side would have easily hit; because asks sum above 1 and fees apply to both sides, the complement is usually a fee-heavy longshot. Each mirror below was checked, not assumed.

| Primary line / cell | Primary hit vs ask (real) | Near-miss size | Inverse side (mirror) | Mirror read | Mirror verdict |
|---|---|---|---|---|---|
| NBA 4Q SPREAD NO 85–90c (ER2-01) | 89.49% vs 87.23c; ROI +1.46%; test -0.33% | +2.26pp full; test flips | 4Q SPREAD YES | ~10.5% hit; longshot ~13–16c | **KILL** |
| NBA 1H TOTAL NO 85–90c (ER2-02) | 88.86% vs 87.09c; ROI +0.85%; test -0.13% | +1.77pp full | 1H TOTAL YES | ~11.1% hit; longshot | **KILL** |
| NBA 3Q TOTAL YES 85–90c (ER2-03) | 88.24% vs 86.68c; ROI +0.72%; test -0.53% | +1.55pp full | 3Q TOTAL NO | ~11.8% hit; longshot | **KILL** |
| NBA 2H TOTAL YES 90–95c (ER2-04) | 93.05% vs 92.16c; ROI -0.10% | +0.89pp; full ROI negative | 2H TOTAL NO | ~7.0% hit; longshot | **KILL** |
| NHL 3P SPREAD NO 85–90c (ER2-05) | 86.94% vs 86.95c; ROI -1.13% | -0.003pp | NHL 3P SPREAD YES | ~13.1% hit; longshot | **KILL** |
| NHL KXNHLPTS NO 80–85c (ER2-06) | 87.5% vs 81.4 mid; +5.3pp vs ask; one of 15 | +6.2pp vs mid (z 3.04) | NHL points YES 80–85c | ~12.5% hit; rare | **KILL as mirror** |
| NBA period 95–97c family (ER2-07) | best 1Q TOTAL NO 96.52% vs 95.34c; ROI +0.19% | +1.18pp | complement 3–7% | longshot at 3–5c | **KILL** |
| `*PROT` YES 93–96c (ER2-08) | 86.4% vs 93.9c; -6.6pp | trap band | `*PROT` NO / STD NO | dominated by rule | **KILL** |
| `*PROT` YES 96c+ (ER2-08a) | 42/42 hit vs .974 ask; Wilson LB .916 | all-hit small | `*PROT` NO | dominated; one miss wipes | **KILL** |
| NBA T20 raised-line UNDER (ER2-09) | Dabble 56.87% vs 53.45% break-even; p .147 | +3.4pp vs break-even | raised-line OVER | ~43.1% hit; not tested real ask | **Test paired** |
| NBA T21 line-raised UNDER (ER2-09b) | 53.11% vs 53.45% break-even; p .567 | -0.34pp | line-lowered OVER | not tested | **Test paired** |
| NBA YES90 winning ticket (ER2-10) | two Dec 27 winners (post-cutoff context) | cash-out +$516 vs hold $1,527 | fade YES90 / NO | no evidence | **WATCH** |
| NBA favorite alt-spread cushion 85–90c (ER2-12) | 90.9% vs 86.9c; n=11; q=1 | +4.0pp, tiny n | underdog cushion | n=186 ROI -1.8%; 90–95 n=261 -5.9% | **KILL** |
| NBA extreme alt total UNDER 85–95c (ER2-13) | F3 90.8% vs 92.3c; ROI -2.65% | negative | extreme low-total OVER | F1/F2 ROI -2.7%/-2.0% | **KILL** |
| NFL spread cushion +7.5 85–90c (ER2-14) | 96.36% vs 87.23c; n=55; CI +2.97..+13.54 | +9.13pp, small n | opposite side | no separate positive | **WATCH/DATA** |
| NCAAB alt opposite tail 5–35c (ER2-15) | 0 BH/Holm of 1,830 tests | none | opposite tail | no pass | **KILL** |
| NBA KXNBAREB YES 3.5–4.5 85–90c (carry-over ER-03) | 95.8% vs 88.4c; n=96; prior-season 87.45% vs ~89.2% break-even | +7.4pp | NO under 4 rebounds | ~4.2% hit; fee-heavy | **KILL as mirror** |
| NBA 1H TEAMTOTAL YES 85–90c (carry-over ER-01) | 90.49% vs 87.06c; ROI +2.81%; q=1 | +3.44pp | 1H TEAMTOTAL NO | ~9.5% hit; price reflects | **KILL as mirror** |
| NBA 1Q TOTAL NO 80–85c (carry-over ER-02) | 86.4% vs 82.3c; ROI +3.11%; q=.659 | +4.1pp | 1Q TOTAL YES | ~13.6% hit | **KILL as mirror** |
| NCAAB extreme alt spread YES 90–96c (carry-over ER-07) | 100% (58/58) vs 94.9c; n=58 | all-hit | NO 4–10c | one miss erases ~18 wins | **KILL** |
| NBA raised-line/expectation near-miss | no certified line | — | see ER2-09 / ER2-16 | — | screen |

**"Barely hit" warning:** the strongest-looking hit rates in this cycle are exactly the shape of a selection false positive: MA-01 4Q SPREAD NO 89.49% nearly clears 87.23c in the full sample but is -0.33% in the test half; NHL points NO 80–85c is one of 15 cells; `*PROT` 96c+ is 42/42 but Wilson LB .916 is below the .974 ask; NCAAB 58/58 is zero-variance. None of the complements is a free win: the opposite side sits at a longshot ask and pays the same exact fee.

---

## 5. Carry-over status from the 0615 cycle

No new evidence in this cycle changes these statuses; the companion ledger records the new variants only.

| 0615 id | Candidate | Status after 1515 cycle |
|---|---|---|
| ER-01 | NBA 1H TEAMTOTAL YES 85–90c | NOMINATE forward-shadow only; MA-01 unchanged (+2.81% ROI, t=1.10, q=1) |
| ER-02 | NBA 1Q TOTAL NO 80–85c | WATCH with false-positive flag; train/test sign flip unchanged |
| ER-03 | NBA KXNBAREB YES 3.5–4.5 85–90c | WATCH forward-shadow only; W2-D27 confirms RFQ tickets k=3–12 negative |
| ER-04 | Period corr stack 1H NO + 1Q NO | KILL as ticket (RFQ haircut) |
| ER-05 | Period total basis 1H vs Q1+Q2 | KILL false positive |
| ER-06 | NBA 2H total 17.5 overlay | KILL false positive |
| ER-07 | NCAAB extreme alt 90–96c | KILL false positive |
| ER-08 | NHL KXNHLPTS NO 1.5 80–85c | WATCH; CLA-809 T5 NHL points NO 80–85c adds a near-miss (+6.2pp z=3.04) but no promotion (now ER2-06) |
| ER-09 | NBA KXNBA3PT YES 0.5 85–90c | WATCH; no replication |
| ER-10 | NBA KXNBAAST YES 3.5–4.5 | KILL small n |
| ER-11 | E8 public over/star bias | NOMINATE screen (unchanged) |
| ER-12 | E9 recency overreaction | NOMINATE screen (unchanged); folded into ER2-16 design |
| ER-13 | E11 national TV | WATCH data needed |
| ER-14 | T24 NFL first game back | DATA GATE |
| ER-15 | T18 sharp consensus holdout | NOMINATE data holdout (unchanged) |
| ER-16 | Copula joint pricing | WATCH pricing model only |
| ER-17 | Domain calibration vs TTE | WATCH; DISC-011 tested NO EDGE |
| ER-18 | E20 stacked signals | WATCH queued |
| ER-19 | Period vs sharp fair | DATA GATE |
| ER-20 | NBA 1Q TOTAL NO 80–95 pooled | KILL |
| ER-21 | NHL 1P TOTAL YES 80–85c | KILL |
| ER-22 | NBA 1H TEAMTOTAL YES 90–95c | KILL |
| ER-23 | NBA period totals high-price arm | WATCH diagnostic; leave-one-date-out fragile |
| ER-24 | MLB period | DATA GATE |
| ER-25 | NCAAF period | DATA GATE |

---

## 6. Multiple-testing ledger

- **Companion CSV:** `research/freebuff_runs/00_LLMR_edge_research_20261228_1515_variant_ledger.csv` — **59 data rows**.
- **Columns:** `variant_id, parent_id, archetype, sport, period_market, side_or_rule, evidence_source, evidence_status, verdict, notes`.
- **Breakdown by verdict:** KILL_NOISE 16 (15 period 95–97 cells + family), KILL_AS_MIRROR 6, KILL_FALSE_POSITIVE 5, KILL 5, WATCH_DATA_GATE 4, DATA_GATE 4, NOMINATE_PAIRED_MIRROR 3, WATCH 3, NOMINATE_SCREEN 2, DATA_GATE_LIVE 2, and 1 each of WATCH_FORWARD_SHADOW, WATCH_FORWARD_SHADOW_ONLY, WATCH_QUEUED_NO_EDGE_CLAIM, WATCH_NOT_PROMOTED, WATCH_DESCRIPTIVE, KILL_UNDER_96_WATCH_96PLUS, KILL_DOMINATED, KILL_SMALL_N_NO_HISTORY, NOMINATE_REAL_ASK_SCREEN.
- **Families for the next formal tests (pre-register before outcomes):**
  - Period floor family: MA-01 already fixed 63 formal variants; do not re-test its cells as new looks; future period cells use BH across the full sport × period × market × band × side grid (m>=63).
  - Raised-line under family (ER2-09): 4 stats × 2 rules (T20/T21) × 2 sides = **16 cells**; plus price-matched placebo.
  - Near-miss inversion family (ER2-16): thresholds (e.g., 0.5 / 1.0 / 1.5) × sports × markets × sides; pre-register and BH across all.
  - NCAAB divergence (ER2-11): markets (spread/total/game) × sides × gap thresholds × minutes-to-tip; BH across all.
  - Protected props (ER2-08): markets × ask bands (80–85/85–90/90–93/93–96/96+) × YES/NO; BH; `*PROT` NO is a rule-level kill, not a test.
  - Extreme tails (ER2-13/14/15): keep both tail sides in the same family; do not report one tail alone.
- **No synthetic-ask ROI claims:** `translated_main_fair` rows are excluded from every ROI; historical real-vig (`consensus_main` / `book_contract` / `book_game_contract`) and real Kalshi asks only. No maker-priced ROI/EDGE claim is made; if a later study makes one, it must run `research/freebuff_runs/maker_fill_simulator.py` on `research/freebuff_runs/fbq404_work/shadow_sim.parquet` (fill-conditional adverse selection).

---

## 7. False-positive flags (explicit)

1. **Period near-misses are train/test flips:** the four new MA-01 cells have positive full-sample ROI but negative test-half ROI, BH q=1.0, and come from a 63-cell single-season scan. Do not quote the full-sample numbers without the test half.
2. **NHL points NO 80–85c is one cell of 15:** z=3.04 is borderline after Bonferroni (~0.035), player NO legs are barred live, and the earlier real-ask test has BH q=.348. Treat as a forward-shadow lead only.
3. **95–97c period cells are noise:** all 15 sensitivity cells sit between -3.37% and +0.19% ROI; the best cells have |t|<0.6.
4. **`*PROT` 96c+ is an all-hit small sample:** 42/42 (or 93/93 in an overlapping sample); Wilson LB .916 is below the .974 ask; one miss erases the edge. `*PROT` 93–96c is a trap (-6.6pp vs ask).
5. **T20/T21 raised-line unders are not yet real-ask evidence:** the Dabble numbers are p=.147 / p=.567; the Kalshi proxy result is p=.069-.16; the 2026-27 box-score window starts Nov 18 (prior-20 average is short before Dec 3).
6. **NBA YES90 tickets are one slate:** two winners on Dec 27 (post-cutoff context) amid many losers; not evidence without walk-forward replication and cash-out EV.
7. **NFL +7.5 spread-cushion cell is one of many:** n=55, 33 dates; no precipitation/PBP; F3 zero; do not cherry-pick.
8. **NCAAB joiner +2.3pp is descriptive steam:** not a selector and not a priced leg edge until tested on real asks with BH.
9. **Near-miss inversion is a post-hoc screen:** the historical `f_prior_miss` feature exists only on synthetic `translated_main_fair` rows (no ROI); real-ask forward features must be built from box scores and results.
10. **E8/E9/T18 carry-overs remain unproven:** screened positive in descriptive data, no frozen forward pass; do not treat as edges.

---

## 8. Recommended next steps (research only)

1. **Run the three nominated screens first — they are cheap and use derived files only:**
   - ER2-09 real-ask T20/T21 replication on `quote_time_log` NBA props + `results.jsonl` + `nba_box_player_games.parquet`; chronological Dec 3–10 train / Dec 11–26 test + forward; BH over 16 cells.
   - ER2-16 near-miss inversion screen using 2023–25 real-vig NBA `consensus_main` for feature/chronological checks and Dec-2026 real asks for the priced holdout; include near-hit continuation and the complement side.
   - ER2-11 NCAAB Kalshi vs sharp-book divergence using `book_game_snapshots_dec.parquet` + `quote_time_log`; include late-joiner as a pre-specified secondary arm.
2. **Freeze forward-shadow specs** for ER2-06 (NHL points NO 80–85c) and ER2-10 (NBA YES90 construction) in the Edge Scout ledger before any new outcome; no stakes.
3. **Do not promote any near-miss:** any promotion needs 15+ ET dates, n>=300 (or prereg bar), chronological test ROI > 0, date- and game-clustered CI lower > 0, BH q<=0.05 across the full family, blind recompute, and Blaine's explicit yes.
4. **Close the data gaps before testing the remaining archetypes:** NFL player props/periods, NCAAF, MLB, NCAAB player props/periods; `*PROT` quote history to 15+ ET dates; goalie status labels to 15+ dates; live triggers need live quote capture and maker simulation.
5. **Keep compute light / offload heavy work:** the screens above fit local lightweight Python; any large join/sweep/Monte Carlo must go to Agent37 per CoS-108. This cycle ran no heavy compute and made no maker claim.

---

## 9. Compliance statement

- No SQLite database was opened; only markdown, JSON, CSV, JSONL and parquet derived files were read (metadata/small reads only for schema/coverage checks).
- No `data/master.db`, `data/pm.db`, `data/snapshots.db`, `-wal`, or `-shm` file was opened.
- No credentials, environment secrets, live models, recorders, scripts, ports, or processes were touched.
- No bets, orders, RFQs, or Dabble slips were created or modified; no external messages were sent.
- No git commit or push was made.
- All new files are in the allowed research paths: this report and the companion CSV in `research/freebuff_runs/`.
- Evidence is dated on or before 2026-12-26. Dec 27–28 numbers (nightly deep tracker, D27_NBA_YES90 tickets, Dec 28 calibration) are labeled post-cutoff context and come only from already-written reports.
- No synthetic-ask (`translated_main_fair`) ROI claim; no maker-ROI claim (so no maker simulation was required).

## Appendix A — Inputs read

- `research/edge_scout/LEADERBOARD.md` (Dec 9 snapshot + Dec 26 refresh)
- `research/alpha_scanner/ALPHA_DIGEST.md` (Dec 27–28 cycles)
- `research/freebuff_runs/MASTER_FINDINGS.md` (recent verified summaries, Dec 27–28 entries)
- `research/freebuff_runs/PAPER_TEST_READY.md`, `research/freebuff_runs/ALL_TIME_IDEAS_INVENTORY.md`
- `research/freebuff_runs/ma01_period_high_price_scan.{md,json}` and `period_loader.py`
- `research/freebuff_runs/fbq742_podcast_alpha_4_early_injury_exits_protected_vs_standard_settlement.md`
- `research/claude_architect/reports/cla-808_...md`, `cla-809_leg_selection_rules_findings.md`, `cla-811_...md`
- `research/freebuff_runs/fbq798_ee_t1_nba_extreme_alt_total_spread_blowup_veto.md`, `fbq799_ee_t1_nfl_extreme_alt_total_spread_keynumber_weather_veto.md`, `fbq498_ncaab_alt_rung_opposite_tail_5_35c_underdispersion.md`
- `research/freebuff_runs/w1_d27_dominant_report.md`, `w2_d27_floors_report.md`, `w4_d27_tickets_report.md`, `w6_d27_timing_report.md`
- `research/freebuff_runs/fbq887_env_nhl_goalie_confirmation_ask_drift.md`, `fbq885_env_price_path_momentum_rerun_extended_window.md`, `fbq894_...md`, `fbq895_...md`, `fbq890`/`fbq891`/`fbq892`/`fbq893`/`fbq896`/`fbq898` (context)
- `research/freebuff_runs/disc011_tte_bucket_real_ask_calibration_multisea.md`, `disc012_base_rate_prior_shift_90pct_legs_multise.md`
- `research/freebuff_runs/queue/FBQ-901..917*.txt`, `FBQ-FS-20261228-0809-0009_near_miss_line_inversion.txt`
- Coverage/schema checks only: `research/model_continuous/quote_time_log/log/*.parquet` (selected snapshots), `research/forward_tracker/results.jsonl`, `research/runpod_gpu/batch08_build/data/freebuff_runs/fs_parlay_legs.parquet`, `fs_parlay_forward_legs.parquet`, `research/runpod_gpu/batch19_build/data/nba_box_player_games.parquet`, `research/runpod_gpu/batch19_build/data/book_game_snapshots_dec.parquet`
