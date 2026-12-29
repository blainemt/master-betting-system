# CLA-573: Cross-sport transfer of "Top 120 scored threads"

Claude Architect, Worker 2. Written 2026-12-28. Research, specification and prototype only. No bets, no RFQs, no production edits, no SQLite database opened, no daemons touched, nothing committed. Every number marked [M] came from inline `jq` in this session (python3 needs approval in the parallel runner). The shadow script was never executed. All rows are dated before 2026-12-27; the Dec 27+ holdout stays sealed.

Inputs: `research/discovery/reddit_alpha/catalog.md:503-626` (the top-120 table), the CLA-202 ledger (`reports/CLA-202_scripts/labels.jsonl`), and earlier jq extracts listed in `reports/CLA-573_scripts/README.md`.

---

## 0. Summary

**Verdict: 0 promotions. Nothing transfers to leg hit probability in any of the 6 core sports.** The ideas the top-120 threads push hardest all reduce, in each sport, to "the closing mid or close is the leg probability."

The top-120 table is a list of Reddit threads, not a mechanism. So this brief takes the **three testable ideas the highest-scored threads argue for** and tests each in every core sport where data exists:

| Idea (thread ranks) | Six-sport analog | Result [M] |
|---|---|---|
| **A. Agreement gate**: bet only when independent models agree (#1, #81) | Kalshi: model `cal_p` and mid both ≥ T (NBA, NCAAB, NHL). Books: close ML and open ML both ≥ T (MLB, NCAAB, NCAAF); NFL: ML and spread-implied both ≥ T. Dabble: anchor and model both ≥ 0.70 (NBA, NHL) | **Null everywhere.** Agree cells hit at the mid/close. Removing the gate drops legs that also hit at the mid (NCAAB: 1,311 legs at 93.3% vs a 93.0 mid). A 50/50 blend never beats the close on Brier by more than 0.0008. Signs flip across thresholds within a sport |
| **B. Record vs CLV, and bootstrap confidence** (#5, #14, #76, #103, #111, #117) | Per sport: noise in the record (hit − entry price) vs noise in closing-line value; whether a cell's or team's record persists | **The record is 3–16x noisier than CLV in every sport with data** (standard-error ratio: NBA 3.4, NCAAB 5.1–6.4, NCAAF 5.6, NHL 10, MLB 16). Team-half records do not persist (MLB r −0.10, 119 team-seasons). CLV persists (r 0.25) but does not predict the later record (r −0.06) |
| **C. "How much does one game tell us" / momentum, slumps, heat checks** (#66, #93, #70, #60) | Team residual vs closing line, game k → game k+1 (NBA, NCAAB, NCAAF, NFL, MLB). Kalshi entity prior-day miss → next 85c+ leg (NBA, NCAAB, NHL) | **Null.** Lag-1 r within ±0.075 in all 5 lined sports (NFL n 14,119, MLB n 20,757). 85c+ legs after a prior-day miss hit at the mid: NBA −0.1 (SE 1.1), NCAAB 0.0 (1.1), NHL +0.8 (3.2) |

**What this means for live work (no change proposed):**
- **Protected star floors.** Do not bench a star's `*PROT YES` floor because they missed yesterday: NBA YES props after a miss went +0.9 vs mid (SE 2.1, n 207). The existing rules still hold: `*PROT YES` needs 96c+ and the mid is the leg probability.
- **Right-tail breakouts / NO ceilings.** A player who beat his ceiling yesterday is not "hot" against the next mid. NBA prop NO after a prior-day miss: −0.4 (SE 1.1) vs +0.8 (SE 0.7) after a hit. The difference is −1.2 (SE 1.3), noise.
- **Extreme tail-total boosters.** A team's last-game total residual carries no usable signal. The upper 95% bound on its effect on a tail NO leg is about 1 pp in NCAAB and under 0.4 pp in NFL and MLB. NBA is too thin (344 games) to bound tightly. Do not filter boosters on "both teams went over last game."
- **Dabble 16-leg accuracy.** The agreement gate adds nothing. Model-only legs (model ≥ 0.70, anchor < 0.70) hit 56% vs a 65% anchor (n 32), so keep anchoring on the no-vig price.
- **Combo multiplier efficiency.** An agreement gate only shrinks the pool. It would cut 27% of NCAAB 90c+ legs (NCAAB is excluded from live tickets anyway) and 1.6% of NBA ones, with no accuracy gain.
- **Pre-bet / post-mortem audit.** Adopt, as a shadow monitor only, a **record-minus-CLV gap in dollars with its noise SD**. On 458 legs at 90c and $10 each, a gap under about **$164 (2 SD)** is noise. That is the answer to thread #103.

---

## 1. What "the idea behind this topic" is

`catalog.md:503-626` ranks 120 Reddit threads by a triage score. CLA-202 already labelled every row (scope, type, outcome). This brief re-tags the rows by sport [M]:

| Sport | Threads tagged | Outcomes (CLA-202 labels) |
|---|---|---|
| MLB | 46 | 23 no leg mapping, 8 null, 7 need data not on disk, 3 new, 2 rule, 2 excluded, 1 lead |
| NBA | 32 | 21 no leg mapping, 4 null, 3 no data, 3 excluded, 1 new |
| NFL | 9 | 3 no leg mapping, 3 excluded, 2 rule, 1 null |
| NCAAB | 3 | 2 no data, 1 no leg mapping |
| NCAAF | 1 | 1 null |
| NHL | **0** | — |
| Untagged (general betting, prediction markets, other) | 36 | — |

(6 threads carry two tags. Tags are keyword plus subreddit judgment; file `top120_sport_tags.jsonl`.)

The table is lopsided: 0 NHL threads, 4 college threads, and MLB-heavy. Ranking threads by community score is not a way to find edges in NHL or college, and score does not map to leg usefulness (CLA-202: the leg-mappable share falls from 80% at ranks 1–10 to 25% at ranks 61–120). So the transferable content is the **methodological claims** the high-ranked threads share, A, B and C above, not any single thread's metric. Single-thread metrics (BUM, BBI, Statcast items, combine metrics) were already tested and closed by CLA-096/200/202/289/093.

---

## 2. Data and method

| Source (jq extract) | Sports | Dates | Use |
|---|---|---|---|
| `CLA-103_scripts/panel_trk.jsonl` | NBA 11,914; NCAAB 11,919; NHL 1,879 legs | Dec 3 – Dec 25 2026 | Kalshi model `c`, mid `m`, result `y`, game `g` (test A) |
| `CLA-090_scripts/legs_fl.jsonl` | NBA, NCAAB, NHL (25,712 legs) | Dec 3 – Dec 25 | First/last pre-game mid, ticker entity, result (test C, leg level) |
| `CLA-085` → `tg_nba` | NBA 344 games | Oct 20 – Dec 25 2026 | Closing spread/total, scores |
| `CLA-044` → `tg_ncaab` | NCAAB 2,233 games | Nov 1 – Dec 23 2026 | DraftKings close |
| `CLA-062` → `tg_ncaaf` | NCAAF 311 games | Oct 27 – Dec 26 2026 | Close + open ML |
| `data/raw/nfl_games.csv` → `tg_nfl` | NFL 7,506 games | 1999 – Dec 26 2026 | Closing spread, total, ML (no open) |
| `CLA-558` → `tg_mlb`, `oc_mlb` | MLB 10,453 games | 2021 – Aug 2025 | Open/close no-vig ML, close total |
| `CLA-111_scripts/wf_legs.jsonl` | Dabble NBA 227 / NHL 224 legs with anchor | Nov 3 – Dec 25 | Anchor `a`, model `pm` |

Rules: information as of the prediction time only (lags use earlier games; the Kalshi prior status uses the previous slate date's settled legs). Chronological splits are W1 ≤ Dec 14 and W2 > Dec 14 for Kalshi, H1 Apr–Jun and H2 Jul+ for MLB team-seasons. Standard errors are cluster-robust by game (Kalshi, Dabble) or by date (book lines, one row per game). Game-level residual correlations use SE = 1/√(n/2), because both teams of a game share the total residual and their margin residuals are exact negatives.

---

## 3. Per-sport transfer table (the brief's required deliverable)

| Sport | Analog of A (agreement) | Analog of B (record vs CLV) | Analog of C (one-game signal) | Data on disk | Expected effect on leg hit probability | Test status / plan |
|---|---|---|---|---|---|---|
| **NBA** | Kalshi `cal_p` ≥ T and mid ≥ T; Dabble anchor + model | Kalshi first ask → last mid (CLA-202) | Team total/ATS residual k → k+1; player prior-day miss | Kalshi panel 23 days; book 344 games | 0 ± 0.5 pp (agree cell −0.0, SE 0.5) | Tested here: null. Forward: log `T573_AGREE` and `T573_PREV` only |
| **NFL** | ML no-vig vs spread-implied Φ(spread/13.45) | **No open line on disk** → CLV untestable | Team residual k → k+1 within season | 7,506 games, close only; no Kalshi NFL leg panel | 0 (lag-1 r −0.006 ATS, −0.004 total) | Tested: null. Gap: capture NFL open lines (schedule-time snapshot) before any CLV work |
| **NHL** | Kalshi `cal_p` + mid (player points); Dabble | Kalshi (CLA-202) | Leg level only (no usable NHL line extract) | 1,879 Kalshi legs; Dabble 224 | 0 ± 1.5 pp | Tested: null. NHL game-line extract still missing (139 ESPN totals, 5.5/6.5 only) |
| **NCAAB** | Kalshi `cal_p` + mid; book open + close | Book open → close; Kalshi | Team residual; Kalshi team-line prior miss | Large (2,233 games, 11,919 legs) | 0 (agree −0.0 vs mid-only +0.3) | Tested: null. **Live-ticket excluded**: research only |
| **NCAAF** | Book open + close ML | Book open → close (36 dates) | Team residual | 311 games | Agreement 0; favourites beat the close +4.7 pp (SE 1.8) = the **existing** S566-1 NCAAF open-favourite shadow lead on the same file, not new evidence | Tested: null for A and C; B replicates S566-1 |
| **MLB** | Book open + close ML | Book open → close (834 dates) | Team residual (20,757 pairs) | 10,453 games 2021–25; no Kalshi MLB leg panel | 0 (lag-1 r 0.002 total, 0.000 win) | Tested: null; tightest bounds of any sport |

---

## 4. Results

### 4.1 Test C: one-game signal and momentum (game level) [M]

Residual = actual − closing line (total) and team margin + team closing spread (ATS; MLB uses win − close no-vig probability). Same team, same season, consecutive games. File `t1_momentum_by_sport.jsonl`.

| Sport | Pairs | Lag-1 total r | Lag-1 ATS r | Last-3 mean total r | Last-3 mean ATS r | SE (lag-1) |
|---|---|---|---|---|---|---|
| NBA | 658 | +0.075 | +0.045 | +0.028 | +0.022 | 0.055 |
| NCAAB | 4,101 | +0.012 | +0.003 | +0.007 | −0.005 | 0.022 |
| NCAAF | 479 | +0.007 | −0.043 | +0.130 (n 203, SE 0.099) | +0.027 | 0.065 |
| NFL | 14,119 | −0.004 | −0.006 | −0.012 | −0.005 | 0.012 |
| MLB | 20,757 | +0.002 | 0.000 | +0.006 | +0.001 | 0.010 |

No coefficient reaches |z| 1.4. Thread #66 ("How much does one NFL game really tell us?") gets a clean answer against the market: **about nothing, in all five sports.** The mirror (mean reversion, negative r) is also absent. The books already price recent form.

Effect bound on an extreme tail-total NO booster. With the tail line about 1.2 SD above the close (NO ≈ 88.5%), a team coming off a +1 SD over shifts the next total by r SD, so Δp ≈ φ(1.2)·r = 0.194·r. Upper 95% bounds on r give 0.20·(0.075+0.108) ≈ **3.5 pp NBA** (thin sample), **1.1 pp NCAAB**, **0.4 pp NFL**, **0.4 pp MLB**, and that is only for the rare ±1 SD game. Not a filter.

### 4.2 Test C at leg level: prior-day miss (Kalshi) [M]

Entity = series + ticker entity code + side (for example `KXNHLPTS|WSHAOVECHKIN8|no`). "prevmiss" means any 70c+ leg on the entity's previous slate date missed. Scored legs are 85c+ by last pre-game mid. Gap = hit − last mid, clustered by game. Files `t2_*`.

| Sport / class | After prior hit: n, gap (SE) | After prior miss: n, gap (SE) | Difference (SE) |
|---|---|---|---|
| NBA all | 3,541, +0.4 (0.5) | 777, −0.1 (1.1) | −0.5 (1.2) |
| NBA prop YES | 1,100, −0.4 (1.0) | 207, +0.9 (2.1) | +1.3 (2.3) |
| NBA prop NO | 2,441, +0.8 (0.7) | 570, −0.4 (1.1) | −1.2 (1.3) |
| NCAAB all | 2,184, −0.8 (0.9) | 1,374, 0.0 (1.1) | +0.8 (1.4) |
| NCAAB line YES | 894, −3.1 (1.5) | 685, +0.2 (1.4) | +3.3 (2.1) |
| NCAAB line NO | 1,290, +0.7 (1.2) | 689, −0.1 (1.7) | −0.8 (2.1) |
| NHL points NO | 558, +0.6 (1.6) | 75, +0.8 (3.2) | +0.2 (3.6) |

Largest contrast z = 1.6 (NCAAB YES game lines, live-excluded). There are no hot or cold streaks against the mid. This also covers thread #70 (HotStreak heat-check) and #60 (luck detection, buy-low/sell-high).

### 4.3 Test A: agreement gate, Kalshi (NBA, NCAAB, NHL) [M]

Within mid ≥ T. "agree" = model `cal_p` ≥ T too; "mid_only" = model < T. Gap = hit − mid, clustered by game. File `t4_agree_kalshi.jsonl`.

| Sport | T | Agree n, hit, gap (SE), Brier | Mid-only n, hit, gap (SE) | Agree − mid-only |
|---|---|---|---|---|
| NBA | 0.85 | 5,430, 91.2, +0.6 (0.4), 0.0797 | 84, 81.0, −4.6 (4.2) | +5.2 (4.2) |
| NBA | 0.90 | 2,944, 93.2, −0.0 (0.5), 0.0631 | 48, 89.6, −0.8 (4.4) | +0.8 (4.4) |
| NCAAB | 0.85 | 5,014, 92.8, −0.1 (0.5), 0.0647 | 1,802, 90.1, −0.1 (0.9) | 0.0 (1.0) |
| NCAAB | 0.90 | 3,510, 94.6, −0.0 (0.5), 0.0500 | 1,311, 93.3, +0.3 (0.9) | −0.3 (1.0) |
| NHL | 0.85 | 851, 89.7, −0.0 (1.3), 0.0922 | 5 legs | — |
| NHL | 0.90 | 398, 92.2, +0.1 (1.5), 0.0721 | 3 legs | — |

By half (W1 / W2), the agree gap is NBA 90c+ −0.6 / +0.5, NCAAB 90c+ +0.1 / −0.4 (85c+ +0.3 / −0.8), and NHL 85c+ −0.7 / +3.8 (W2 has only 17 games). It does not hold its sign. NCAAB mid-only legs, where the model is about 10 pp below the mid, still hit at the mid in both halves (93.2 / 93.4 vs 92.9 / 93.1). **The mid wins the disagreement.** This replicates CLA-202 and CLA-555 and holds in each half separately.

### 4.4 Test A: agreement gate, book lines (MLB, NCAAB, NCAAF, NFL) [M]

Favourite by source A (close ML no-vig). Source B = open ML (MLB, NCAAB, NCAAF) or the spread-implied probability (NFL, σ 13.45). Gap = hit − A, clustered by date. Files `t3_agree_book.jsonl` and the Brier pass.

| Sport | T | Agree n, gap (SE) | A-only n, gap (SE) | Agree − A-only (SE) | Brier A / B / 50-50 blend (agree cell) |
|---|---|---|---|---|---|
| MLB | 0.70 | 253, −1.4 (2.8) | 176, +0.5 (3.4) | −1.9 (4.4) | 0.2038 / 0.2041 / 0.2039 |
| NCAAB | 0.70 | 1,104, −0.7 (0.9) | 93, −2.2 (3.9) | +1.5 (4.0) | 0.0909 / 0.0917 / 0.0910 |
| NCAAB | 0.80 | 794, −0.4 (0.8) | 102, −6.7 (3.6) | +6.3 (3.7) | — |
| NCAAB | 0.90 | 491, +0.4 (0.5) | 113, +1.6 (2.4) | −1.2 (2.5) | — |
| NCAAF | 0.70 | 127, +1.3 (2.2) | 24, +5.6 (7.5) | −4.3 (7.8) | 0.1385 / 0.1400 / 0.1388 |
| NCAAF | 0.80 | 62, −3.5 (3.4) | 18, −0.2 (8.2) | −3.3 (8.9) | — |
| NFL | 0.70 | 1,320, +0.9 (1.0) | 707, +1.0 (1.7) | −0.1 (2.0) | 0.1472 / 0.1480 / 0.1473 |
| NFL | 0.80 | 379, +2.6 (1.5) | 252, −1.1 (2.5) | +3.7 (2.9) | — |
| NFL | 0.90 | 16, +1.0 (6.2) | 36, +6.2 (2.8) | −5.2 (6.8) | — |

Within NCAAB and NFL the sign changes from one threshold to the next (+1.5, +6.3, −1.2 and −0.1, +3.7, −5.2), which is what noise looks like. On Brier the close alone is best or tied in every cell. The thread-#1 claim (+40u from "only bet when the top 3 agree") is a selection-on-confidence effect that the price already contains.

Dabble (anchor `a` vs model `pm`, cells at 0.70, clustered by event) [M]: NBA both 36 legs, 91.7 vs 88.1 anchor (+3.6, SE 4.3); NHL both 53, 77.4 vs 76.4 (+1.0, SE 6.7); model-only NBA 7 legs 57.1 vs 65.6 and NHL 25 legs 56.0 vs 65.1. Brier anchor / model / blend: NBA 0.2097 / 0.2116 / 0.2099, NHL 0.2215 / 0.2299 / 0.2246. **The anchor alone is best.** No NFL Dabble legs carry an anchor.

### 4.5 Test B: record vs closing-line value [M]

Book lines, side chosen **by the open** (file `t5_record_vs_clv_book.jsonl`). Record = y − open; CLV = close − open; vs close = y − close. Date-clustered SE, in pp.

| Sport | Band | n (dates) | Record mean (SE) | CLV mean (SE) | vs close (SE) | SE ratio record/CLV |
|---|---|---|---|---|---|---|
| MLB | all favs | 10,453 (834) | −0.08 (0.48) | +0.11 (0.03) | −0.18 (0.48) | 16 |
| MLB | 70c+ | 296 (243) | −1.28 (2.57) | +0.13 (0.10) | −1.41 (2.57) | 26 |
| NCAAB | all | 2,065 (53) | −0.56 (0.90) | +1.34 (0.14)† | −1.90 (0.86) | 6.4 |
| NCAAB | 70c+ | 1,148 (53) | +1.29 (0.78) | +2.11 (0.16)† | −0.82 (0.81) | 4.9 |
| NCAAF | all | 307 (36) | +4.52 (1.85) | −0.14 (0.33) | +4.66 (1.78) | 5.6 |
| NCAAF | 70c+ | 142 (27) | +1.42 (1.59) | −0.52 (0.51) | +1.94 (1.60) | 3.1 |
| NBA / NCAAB / NHL Kalshi 90c+ (CLA-202) | first ask → last mid | 10,052 | SE 0.44 / 0.41 / 1.2 | SE 0.13 / 0.08 / 0.12 | — | 3.4 / 5.1 / 10 |
| NFL | — | — | no open line on disk | — | — | — |

† The NCAAB close is power-devigged and the open may be proportional, so part of the +1.3 pp CLV may come from the devig method rather than real line movement (see Maya, §8).

Persistence, MLB team-seasons (119 cells, 40+ games per half, `t6_mlb_team_half_persistence.json`): record H1→H2 r **−0.10**; CLV H1→H2 r **+0.25**; result vs close H1→H2 r −0.12; **CLV H1 → record H2 r −0.06**. The H2 record SD across teams is 6.7 pp against a CLV SD of 0.4 pp. This matches the Kalshi cell result in CLA-202 (record r 0.33, CLV r 0.87; the cell's own record predicts worse than one pooled constant).

**Thread #5 (bootstrap 88% confidence after 421 picks)**: a zero-edge strategy shows ≥ 88% one-sided bootstrap confidence with probability 12%. Across 10 tested variants, the chance that at least one does is 1 − 0.88¹⁰ = **72%**; across this brief's 51 looks it is 99.8%. The thread's 88% is not evidence.

**Thread #103 (up 31u on 458 picks, CLV says +9u)**: at −110 odds the SD of the record over 458 picks is about 0.95·√458 ≈ 20u, so the 22u gap is 1.1 SD, which is noise. On our legs (90c, $10 per leg, game-clustering design effect 1.32), SD(record − CLV-implied) = $10 × 0.3/0.9 × √(458 × 1.32) ≈ **$82**. A gap under **$164** is noise.

**Legs needed for forward t ≥ 3 on outcomes** (n = 1.32 × 9 × p(1−p)/δ²):

| Leg price p | True edge δ = 1 pp | 2 pp | 3 pp |
|---|---|---|---|
| 0.85 | 15,150 | 3,790 | 1,680 |
| 0.90 | 10,690 | 2,670 | 1,190 |
| 0.95 | 5,640 | 1,410 | 630 |

At tracked 90c+ volume (NBA about 130 legs a day, NHL about 21, NCAAB about 230 but live-excluded), a 2 pp edge at 90c takes about **21 slate days in NBA and about 127 in NHL**. CLV resolves a 1 pp shift with (SE ratio)² = 10–250 times fewer legs. That makes CLV a fast **kill screen** for a research variant, never a promotion test, because the CLV-follow rule itself is null against the mid (CLA-565/567).

---

## 5. Impact by leg class

| Leg class | Thread idea | Finding | Rule implication |
|---|---|---|---|
| Protected star floors (`*PROT YES`) | Slumps / "buy low" | NBA YES props after a miss +0.9 (SE 2.1) vs mid | No streak filter. Keep `*PROT` mandatory, 96c+, and switch player rather than tighten the rung |
| Right-tail breakouts / NO ceilings | Heat check (#70) | NBA NO after the player beat the line yesterday −0.4 (SE 1.1) | No heat veto. No player NO ceiling traps (standing rule) |
| Independent extreme tail-total / spread boosters | One game tells you little (#66), momentum (#93) | Lag-1 r ≤ 0.075 in all 5 lined sports; bound ≤ 1.1 pp outside NBA | Do not filter boosters on recent overs/unders. Keep goalie / xG / referee screens for NHL NO Over 9.5 |
| Dabble 16-leg | Ensemble agreement (#1) | Anchor best on Brier; model-only legs 56% vs 65% anchor (n 32) | Keep the anchor; every slip stays exactly 16 legs |
| Combo multiplier efficiency | Agreement gate | Gate drops 1.6% of NBA and 27% of NCAAB 90c+ legs, which hit at the mid | The gate costs pool depth; do not add it |
| Pre-bet / post-mortem audit | Record vs CLV (#103, #117) | Record 3–16x noisier than CLV; records do not persist | Add the `cla573.monitor.v1` dollar gap with its 2-SD band (shadow) |

---

## 6. Shadow specification (log-only; nothing feeds live)

### 6.1 Exact feature definitions

- `T573_PREV ∈ {none, prevhit, prevmiss}`: entity key = `ticker.split("-")[0] | ticker.split("-")[2] | side`. Look at the entity's most recent slate date strictly before `as_of` that has ≥ 1 settled leg with mid ≥ 0.70: `prevmiss` if any such leg settled 0, else `prevhit`; `none` if there is no such date.
- `T573_AGREE ∈ {agree, mid_only, model_only, neither}`: floor F = 0.90 if leg mid ≥ 0.90, else 0.85. Leg mid = (bid + ask)/2 when the width is ≤ 5c (CLA-125/545). Model = the pool's `cal_p`/`model_p`.
- `T573_GMOM`: for a game-line or booster leg, the team's last game before `as_of`: `rt_last` = total − closing total, `ra_last` = margin + closing spread, `rt_last_z = rt_last / SD_sport` (NBA 17.4, NCAAB 16.8, NCAAF 14.7, NFL 13.4, MLB 4.4 runs; measured [M]).
- `cla573.monitor.v1` (per rolling window of settled legs at entry price p, stake $S, last pre-game mid c): `record_usd = Σ [y·S(1−p)/p − (1−y)·S]`; `clv_implied_usd = Σ S(c − p)/p`; `gap_sd_usd = √(1.32 · Σ S²·c(1−c)/p²)`; `verdict = investigate` only if |gap| ≥ 2·SD.

### 6.2 Pseudocode

```
for leg in pool:                       # never filters, never reprices
    tag PREV, AGREE, GMOM as above
    write cla573.shadow.v1 row with action="log_only"
nightly (after settlement):
    join shadow rows to results (forward only; Dec 27+ results stay sealed for research
    until the holdout is opened by Blaine)
    per sport × class × tag: n, hit, mid, gap, game-clustered SE, Brier(mid)
    monitor: record_usd, clv_implied_usd, gap_usd, gap_sd_usd per label/wave
```

Prototype: `reports/CLA-573_scripts/cla573_thread_transfer_shadow.py` (argparse; `--pool --as-of --history --team-history --out`; never executed).

### 6.3 Shadow output schema

```json
{"schema":"cla573.shadow.v1","as_of":"YYYY-MM-DD","ticker":"KX...","side":"yes|no",
 "sport":"nba|nfl|nhl|ncaab|ncaaf|mlb","leg_p_mid":0.0,"model_p":0.0,"protected":true,
 "T573_PREV":"none|prevhit|prevmiss","T573_AGREE":"agree|mid_only|model_only|neither",
 "agree_floor":0.85,"T573_GMOM":{"rt_last":0.0,"ra_last":0.0,"rt_last_z":0.0},
 "action":"log_only"}
{"schema":"cla573.monitor.v1","n":0,"record_usd":0.0,"clv_implied_usd":0.0,"gap_usd":0.0,
 "gap_sd_usd":0.0,"gap_z":0.0,"verdict":"noise|investigate"}
```

---

## 7. Promotion and kill criteria

These were written after the in-sample tables, so they bind only forward data.

A `T573_*` tag may be proposed to Blaine as a leg-selection rule only if **all** of these hold:
1. Forward data (dates after the sealed holdout is released), ≥ 2,670 unique 90c+ legs in the sport × class cell, or ≥ 1,190 if the claimed edge is ≥ 3 pp.
2. Game-clustered forward t ≥ 3.0 on hit − mid (not hit − ask), same sign in both forward halves.
3. Walk-forward Brier improvement over the mid of at least 0.001, with paired game-clustered SE.
4. It survives a placebo: the same tag shifted by one slate date gives |t| < 1.
5. The tag is counted in the multiple-testing ledger (51 looks from this brief) and one untouched holdout is left.
6. Paper test on single contracts first; Protected Picks / `*PROT YES` rules unchanged.

Kill: any tag whose forward |gap| stays under 1 SE after 1,000 legs is closed and its family marked dead in `hypothesis_families.jsonl` (by the owner of that file; this brief does not write it).

**Current status: `T573_PREV`, `T573_AGREE` and `T573_GMOM` fail criterion 2 in-sample in every sport. They are log-only. The monitor is an audit aid, not a selection rule.**

---

## 8. Red team (Maya) and open questions

- **Multiple testing:** 51 looks (T1 20, T2 8, T3 9, T4 5, T5 6, T6 1, Dabble 2). The expected maximum |z| under the null is about 2.4. The observed maxima are 2.6 (NCAAF favourites vs close, which **is the known S566-1 lead on the same `gx.jsonl` file**, so it is not an independent replication), 2.2 (NFL A-only at 0.90, n 36), and 1.7 (NCAAB book agree − A-only at 0.80). Nothing clears t 3.
- **Shared-residual dependence:** both teams of a game share `rt`, so the game-level SE uses n/2. Using n would understate the SE by √2 and is not done.
- **NCAAB CLV artifact:** the close is power-devigged and the open probably is not, which may inflate CLV by about 1 pp; the record-vs-close column is unaffected.
- **NFL spread-implied σ:** 13.45 is a fixed constant; at extreme favourites a normal spread map understates the probability. That could explain the NFL A-only 0.90 +6.2, which is noise-sized anyway.
- **Coverage gaps:** no NFL open lines, no Kalshi NFL/NCAAF/MLB leg panel, no usable NHL game-line extract, and only 344 NBA book games. These limit the NBA momentum bound (3.5 pp) and leave NFL CLV untested.
- **Sora note (exploration):** the one structural fact the top-120 table shows is its **sport skew** (0 NHL, 4 college threads). Community score is a poor scout for NHL or college edges, so those lanes should keep sourcing from data anomalies rather than Reddit rank. There is no testable hypothesis here, so this is a dead-end note.

---

## 9. Files and reproducibility

All under `research/claude_architect/reports/CLA-573_scripts/` (see its `README.md` for row counts, programs, golden values and traps): `tg_{nba,ncaab,ncaaf,nfl,mlb,all}.jsonl`, `t1_momentum_by_sport.jsonl`, `t2_leg_prev_status.jsonl`, `t2b_leg_prev_status_by_class.jsonl`, `nfl_ml_spread.jsonl`, `agree_book_rows.jsonl`, `t3_agree_book.jsonl`, `t4_agree_kalshi.jsonl` (the NHL mid-only W1 row appears twice because the "all" and "W1" groups coincide), `clv_book_rows.jsonl`, `t5_record_vs_clv_book.jsonl`, `t6_mlb_team_half_persistence.json`, `top120_sport_tags.jsonl`, `cla573_thread_transfer_shadow.py` (never executed).

Prior work this extends: CLA-202 (top-120 ledger and the agreement / track-record / CLV tests, pooled), CLA-200, CLA-096, CLA-555 (the mid transfers), CLA-558 (open/close extracts), CLA-565/567 (CLV-follow null), CLA-566 (S566-1 NCAAF open-favourite lead).
