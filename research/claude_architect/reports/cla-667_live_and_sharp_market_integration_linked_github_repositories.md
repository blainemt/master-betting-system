# CLA-667 — Live and Sharp-Market Integration: Linked GitHub repositories (ranked by best thread score)

Date: 2026-12-28, about 06:46–07:30 AM PT. Author: Claude (Chief Quant & Pre-Live Auditor), serial architect runner. Research, spec and shadow prototype only. I opened no database (no `*.db`, `-wal`, `-shm` or snapshot file), made no network call, sent no order or RFQ, edited no production file, restarted nothing and ran no state-changing git command. Every graded outcome is from a start on or before **Dec 26, 2026**, so the Dec 27+ holdout stays sealed. **0 promotions.**

## Executive summary

1. **The topic is a link list.** Its three live/sharp-relevant entries are a "dropping odds" CLV test (`oddsquant-football-clv-sample`), a leak audit (`sports-quant`) and an odds screen that places bets itself (`manometer-agent`). None of them gives a leg probability. Moved into our live and sharp-book stack, each one becomes a **gate**: an as-of certificate, steam treated as a re-quote, and a stale-quote/phase block. None of them becomes a boost.
2. **The new test is the leak lesson applied to steam.** It covers 24,761 graded Kalshi tracker legs (NBA 11,165, NHL 2,067, NCAAB 11,529; Dec 3–26) with a tight screen quote 3 h before tip. Take legs whose price fell after the screen. Scored at the screen mid, as a look-ahead backtest would score them, they read **−4.83 pp (724 legs, z −3.12)**. Scored at the price actually available when the move is known, they read **−2.68 pp (z −1.72)**. The look-ahead backtest's "follow the steam" spread (UP minus DN) is **+5.5 pp**. The honest spread is **+1.4 pp**. About three quarters of the apparent steam edge is timing leakage.
3. **Honest steam, walk-forward, is null in every sport.** Steam was measured at the T−3h screen (T−6h → T−3h) and also at placement. Per-sport walk-forward offsets changed Brier by −0.00001 to +0.00017 per leg, with date t between −0.35 and +1.39 (9 cells). Nothing comes near t ≥ 3. **Steam is a re-quote trigger, never a boost.** This agrees with CLA-635, 638 and 645.
4. **The current tight-quote mid is the leg probability at every 85c+ band** (calibration table §4.6). For example, NBA 90–93c: hit 91.5% against a 91.5% mid (1,476 legs). NCAAB 96c+: 97.8% against 97.1%.
5. **The two-sharp-source consensus ("top-3 agree", moved onto Kalshi drift × DraftKings total move)** has one in-sample cell. NBA legs where both moved toward the leg ran **+3.84 pp (137 legs, 34 games, z 2.1)**. The DraftKings close is up to the quote lead time ahead of the decision, so this is shadow lead **S667-1** only. The same cell in NCAAB is −4.43 pp.
6. **Dabble 16, re-quote gate at placement vs a static T−3h screen:** 15.63 vs 15.37 hits per slate, and 13 vs 9 perfect slips over 19 slates. That is paired t 1.16, and most of those slates are NCAAB-heavy (research only). On the 4 slates that had 16 NBA/NHL games it was 15.25 vs 14.75. This is shadow **S667-2**, and every slip stays at exactly 16 legs.
7. **Deliverables:**
   - the gate spec G1–G7 (§5);
   - an executed prototype `cla667_repo_live_gate.py` with 10 passing tests and a Dec 26 replay of 1,193 rows;
   - a shadow schema;
   - a multiple-testing ledger (86 cells);
   - promotion criteria (§8).
8. **Standing rules are unchanged:**
   - Protected Picks stay on every Kalshi parlay, and `*PROT` stays on every YES prop, with a 96c+ floor on the submit mid.
   - NCAAB stays off live tickets.
   - At a ceiling-rung cap, switch player.
   - Dabble slips are exactly 16 legs.

---

## 1. Scope, lineage and what is new

- **Topic source.** The heading is `research/discovery/reddit_alpha/catalog.md:628`. The links follow it; the ones that matter here are at lines 630 (sports-quant), 633 (oddsquant CLV), 637 (manometer-agent), 643 (prediction-terminal), 655 (hotstreakfront), 660 (fatigueDetector), 678 (oddscli) and 680 (pinnacle-odds-benchmark). The integration table rows are at `catalog.md:63` (sports-quant: "trace every feature to availability time") and `catalog.md:65` (oddsquant: "Steam / line-move signal test").
- **Rank is not evidence.** The harvest score adds 5 points per GitHub link (CLA-203 §1.2, citing `harvest_reddit_alpha.py:427`).
- **Lineage:**
  - CLA-203 tested every recipe walk-forward and rejected all of them.
  - CLA-293 built the four-part selection audit.
  - CLA-391 forbids hot-hand, L20 and consensus selectors.
  - CLA-482 is the post-mortem.
  - CLA-574 found the tail-total NO lead is sport-specific (NBA/NHL/NFL +8.0 pp in-sample; NCAAB −9.3), shadow F574-1.
- **New here.** This brief asks only how the repo ideas combine with sharp-book steam, injury news and in-game state. It adds three things:
  - a measured look-ahead inflation of steam signals;
  - a two-source consensus test;
  - a Dabble re-quote replay.

### 1.1 Which repo ideas reach the live/sharp layer

| Repo (catalog line) | Idea | Live/sharp translation | Tested here |
|---|---|---|---|
| sports-quant (630) | Leak audit: every feature traced to the time it was available; hindsight bins | As-of certificate on every steam, news and quote input; score at the price available when the signal is known | T2, T4 |
| oddsquant-football-clv-sample (633; soccer, so the method moves and the data does not) | "Do dropping odds beat the vig?" | Kalshi mid drift T−6h→T−3h and T−3h→last, vs mid and ask | T1, T4 |
| sports-quant "top-3 agree" | Consensus of independent models | Consensus of two sharp sources: Kalshi drift × DraftKings total move | T3 |
| manometer-agent (637), oddscli (678), prediction-terminal (643), pinnacle-odds-benchmark (680) | Odds screen, auto-placement | Stale-screen pick-off risk: quote age, one-sided books, in-play submit | Spec G3/G4, using CLA-637/641/651 evidence |
| hotstreakfront (655) | In-game heat check | Live hot hand: forbidden (CLA-391); live legs hit ~85% whatever the ask (CLA-644) | Not re-tested |
| fatigueDetector (660) | Live pitcher degradation | MLB live pull/bullpen gate | Untestable until Opening Day 2027 (no December MLB legs) |

Soccer, tennis and other out-of-scope repositories are excluded. The oddsquant *method* is transferred, and none of its data is used.

## 2. Data and method

- **Inputs** (derived JSONL only):
  - `CLA-638_scripts/q_slim.jsonl`: 220,855 pre-tip tracker quotes, starts through Dec 26.
  - `CLA-638_scripts/j638.jsonl`: 32,368 graded legs, `y` = leg hit.
  - `CLA-638_scripts/dk_join.jsonl`: 12,653 NBA prop and NCAAB total legs joined to the DraftKings open/close total.
  - The tracker has no NFL, NCAAF or MLB legs in this window.
- **Timing:**
  - Screen time D = tip − 180 min.
  - `mD` is the mid of the last quote at or before D. It must be tight: bid ≥ 0.30 and width ≤ 5c.
  - `mD6` is the last tight mid at or before tip − 360 min.
  - `mP` is the last pre-tip tight mid, the "placement" quote.
  - Honest screen steam is `s_h = mD − mD6`, known at D.
  - Post-screen steam is `s_L = mP − mD`, known only at P.
  - Classes: UP2 if the move is ≥ +2c, DN2 if ≤ −2c, else FLAT.
- **Panel.** 24,761 legs have a tight screen. 11,724 of them sit in the band 0.85 ≤ `mD` ≤ 0.97.
- **Statistics:**
  - hit rate, mean price, gap (hit − price, in pp);
  - game-clustered z;
  - Brier.
  - Walk-forward: from the 6th date on, the cell offset is Σ(y − p)/(n + 200) over earlier dates only. It is scored as the Brier change against the plain price, with t taken over date clusters.
- **Code.** `CLA-667_scripts/cla667_live_sharp_repo_tests.py`, executed with `python3 -I`; outputs are in `results667.json`.

## 3. Verified code facts that shape the gate

| Fact | Where | Consequence |
|---|---|---|
| The placer's price check is on the **ask** (`min_price <= ask <= max_price`) and width (`spread > max_spread`), with no mid and no start-time/phase check | `research/live_snipe/fast_parlay_placer.py:377-381` (function at 342-382) | The floor must be re-checked on the submit **mid**, and phase must be recomputed at submit (G2, G4) |
| `*PROT` is required on YES player props, along with the "designated as protected" rule text | `fast_parlay_placer.py:364-367` | G7: kept as is. The 96c floor is applied on the mid in the gate |
| Player NO is not allowed; game-total NO needs `extreme_tail_problem` | `fast_parlay_placer.py:368-374` | Boosters stay team/game-total only |
| NCAAB is excluded by default; `--include-ncaab` exists | `prewarm_pool.py:19, 286, 1265`; `fast_parlay_placer.py:353-354` | G7 NCAAB block |
| Pool `max_spread=0.08` default | `prewarm_pool.py:286, 344` | Wider than the 5c tight class used for calibration; the gate prices 5–8c legs at mid, never at the ask |
| `sharp_age_min` is the **cache file mtime age**, not the book's update time | `prewarm_pool.py:598, 606, 765` | G1: sharp age is `AGE_UNVERIFIED`; it can trigger a re-quote but never a boost or a PASS |
| Prop sharp caches may be up to 720 min old | `prewarm_pool.py:577` (`prop_max_age_min=720.0`) | G1 again; matches CLA-636 |

Line numbers refer to the files as read at about 07:15 AM PT on Dec 28.

## 4. Results

### 4.1 T1 — "Dropping odds", honest at the screen (signal T−6h→T−3h, priced at the T−3h mid)

Band 0.85 ≤ `mD` ≤ 0.97.

| Sport | Class | Legs | Games | Hit | Mid D | Gap vs mid | z | Gap vs ask | Brier |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|
| NBA | UP2 | 175 | 63 | 88.0% | 89.2 | −1.16 | −0.56 | −1.99 | 0.1055 |
| NBA | FLAT | 4,109 | 86 | 91.1% | 90.4 | +0.70 | 1.69 | −0.03 | 0.0802 |
| NBA | DN2 | 161 | 66 | 91.9% | 89.0 | +2.92 | 1.61 | +2.17 | 0.0753 |
| NHL | UP2 | 20 | 15 | 95.0% | 88.2 | +6.77 | 1.34 | +5.75 | 0.0544 |
| NHL | FLAT | 761 | 88 | 90.7% | 89.7 | +0.98 | 0.72 | +0.06 | 0.0845 |
| NHL | DN2 | 33 | 26 | 100% | 88.7 | +11.30 | (degenerate) | +10.55 | 0.0134 |
| NCAAB | UP2 | 204 | 150 | 84.3% | 90.3 | **−6.00** | −2.02 | −7.25 | 0.1324 |
| NCAAB | FLAT | 3,731 | 592 | 91.0% | 91.7 | −0.75 | −1.19 | −2.14 | 0.0801 |
| NCAAB | DN2 | 187 | 135 | 88.8% | 89.4 | −0.62 | −0.25 | −2.07 | 0.0968 |
| All | UP2 | 399 | 228 | 86.5% | 89.7 | −3.24 | −1.79 | −4.29 | 0.1167 |
| All | FLAT | 8,601 | 766 | 91.0% | 90.9 | +0.10 | 0.27 | −0.94 | 0.0806 |
| All | DN2 | 381 | 227 | 91.1% | 89.2 | +1.91 | 1.32 | +0.81 | 0.0805 |

- **Early moves do not continue; if anything they partly revert.** Following early up-steam ran −3.2 pp against the mid. NCAAB carried the largest cell (−6.0 pp, z −2.0), which is another reason NCAAB stays off live tickets.
- **NHL DN2 has no misses (33 of 33),** so its clustered z is undefined. As a binomial, P(33/33 | p = 0.887) = 0.887^33 ≈ 0.019. That is one of 18 cells here, so it is not significant after the ledger correction.
- **Buying at the ask after any early move does not beat the vig in aggregate:**
  - FLAT runs −0.94 pp against the ask (z −2.6);
  - UP2 runs −4.29 pp.

  The soccer repo's question, asked of our sports, gets a "no".

### 4.2 T2 — The leak lesson: post-screen steam priced at the screen mid vs at the placement mid

| Sport | Class | Legs | Hit | **Leak:** gap vs screen mid (z) | **Honest:** gap vs placement mid (z) |
|---|---|---:|---:|---:|---:|
| NBA | UP2 | 385 | 91.4% | +2.56 (1.93) | +0.42 (0.31) |
| NBA | DN2 | 274 | 84.3% | −5.11 (−2.23) | −2.76 (−1.18) |
| NHL | UP2 | 29 | 96.6% | +8.03 (2.22) | +6.26 (1.72) |
| NHL | DN2 | 56 | 83.9% | −5.22 (−0.99) | −3.27 (−0.62) |
| NCAAB | UP2 | 378 | 88.1% | −1.75 (−0.82) | −3.67 (−1.72) |
| NCAAB | DN2 | 394 | 85.3% | −4.57 (−2.04) | −2.54 (−1.13) |
| All | UP2 | 792 | 90.0% | +0.71 (0.58) | −1.32 (−1.07) |
| All | FLAT | 10,136 | 91.7% | +0.54 (1.70) | +0.49 (1.56) |
| All | DN2 | 724 | 84.8% | **−4.83 (−3.12)** | −2.68 (−1.72) |

- **Leak inflation, measured.** A backtest that labels legs with the final pre-tip move but prices them at the screen sees an UP-minus-DN spread of **+5.54 pp**. The same legs priced where the move was knowable show **+1.36 pp**. The only |z| > 3 cell in this brief is the leaked one. This is the sports-quant reviewer's same-day ranking leak, measured on our own Kalshi steam.
- **Honest residual after a drop.** Down-moved legs still ran −2.7 pp below the placement mid (z −1.7, not significant). That fits CLA-640's "unabsorbed steam ≥ 4c against → block" and CLA-645's "screened 90c legs that steam against are calibrated to the current mid". So the rule is: **re-check the floor at the current mid, and block a fresh drop of 4c+ that the tight book has not yet settled.** No offset is added.

### 4.3 T4 — Walk-forward offsets (sport × steam class), Brier change against the plain price

| Signal / price | Sport | Test legs | Dates | Brier change per leg | t (dates) |
|---|---|---:|---:|---:|---:|
| Honest at D / mid D | NBA | 3,465 | 9 | −0.00001 | −0.18 |
| | NHL | 531 | 7 | +0.00017 | 1.39 |
| | NCAAB | 3,083 | 14 | −0.00003 | −0.32 |
| **Leaked** / mid D | NBA | 3,912 | 12 | −0.00014 | −1.61 |
| | NHL | 620 | 9 | +0.00006 | 0.35 |
| | NCAAB | 4,047 | 15 | −0.00004 | −0.41 |
| Honest at P / mid P | NBA | 3,912 | 12 | −0.00001 | −0.27 |
| | NHL | 620 | 9 | +0.00005 | 0.30 |
| | NCAAB | 4,047 | 15 | −0.00002 | −0.35 |

Every honest cell is noise. The leaked NBA cell is the "best", the same signature CLA-293 found for the same-day bin leak (−1.00 pp became +2.89 pp).

### 4.4 T3 — Two-sharp-source consensus (Kalshi drift T−3h→last × DraftKings open→close total)

Tight last quotes, mid 0.85–0.97, scored at the last mid.

| Sport | Agreement | Legs | Games | Hit | Mid | Gap | z |
|---|---|---:|---:|---:|---:|---:|---:|
| NBA | BOTH_FOR | 137 | 34 | 93.4% | 89.6 | **+3.84** | 2.10 |
| NBA | BOTH_AGAINST | 41 | 23 | 82.9% | 88.0 | −5.04 | −0.79 |
| NBA | SPLIT | 187 | 33 | 90.9% | 89.4 | +1.47 | 0.66 |
| NBA | ONE_MOVED | 2,247 | 65 | 91.5% | 90.5 | +0.99 | 2.06 |
| NBA | BOTH_FLAT | 1,030 | 21 | 89.7% | 90.4 | −0.65 | −1.05 |
| NCAAB | BOTH_FOR | 151 | 98 | 85.4% | 89.9 | −4.43 | −1.13 |
| NCAAB | BOTH_AGAINST | 128 | 88 | 85.2% | 87.9 | −2.72 | −0.70 |
| All | BOTH_FOR | 288 | 132 | 89.2% | 89.7 | −0.50 | −0.21 |

- Pooled, consensus does nothing (−0.5 pp). NBA "both for" is +3.8 pp in-sample on 34 games.
- **Caveats:**
  - The DraftKings close is the closing number at tip, while the last Kalshi quote can be up to `ld` minutes earlier. That is a look-ahead of the same kind as T2.
  - The NBA game table ends before mid-December (CLA-638 note).
  - The cell is one of 15.
  - CLA-658's similar NBA "book ≥ mid + 3 pp" lead failed walk-forward (z −2.6).
- **Verdict:** shadow **S667-1**, pre-registered for the sealed holdout with an *as-of* DraftKings quote (the Odds API snapshot at or before submit). It is never a boost.

### 4.5 T5 — Dabble 16: re-quote gate at placement vs static T−3h screen

- **Construction.** Per date, take the best leg per game in mid 0.80–0.97, then the top 16 by mid.
- **Static** uses the T−3h screen.
- **Gate** re-picks at placement. It drops legs whose post-screen move is ≤ −1.5c or whose last book is not tight, and ranks by the placement mid.

| Universe | Slates | Static hits / exp | Gate hits / exp | Paired t | Perfect 16/16 (static → gate) | Legs swapped / slate |
|---|---:|---:|---:|---:|---:|---:|
| NBA + NHL | 4 | 14.75 / 15.36 | 15.25 / 15.36 | 0.77 | 1 → 2 | 7.0 |
| NBA + NHL + NCAAB (research) | 19 | 15.37 / 15.49 | 15.63 / 15.48 | 1.16 | 9 → 13 | 8.4 |

- The direction favours re-quoting at placement, by +0.26 hits per slate.
- It is far short of significance, and the gain partly comes from later information that is honestly available at placement.
- NHL slates should still wait for the ~2:30 PM PT goalie and injury reports before the re-pick.
- **Verdict:** shadow **S667-2**, and the slip stays at exactly 16 legs.

### 4.6 Calibration at 85c+ (tight quotes)

The mid stays calibrated at every band, both at the screen and at the last quote.

| Sport | Band | Legs (last mid) | Hit | Mid | Gap | Brier |
|---|---|---:|---:|---:|---:|---:|
| NBA | 0.85–0.90 | 2,341 | 88.7% | 87.4 | +1.26 (z 2.2) | 0.1003 |
| NBA | 0.90–0.93 | 1,476 | 91.5% | 91.5 | +0.04 | 0.0776 |
| NBA | 0.93–0.96 | 847 | 94.1% | 94.4 | −0.30 | 0.0555 |
| NBA | 0.96–0.99 | 426 | 95.8% | 96.7 | −0.88 | 0.0406 |
| NHL | 0.85–0.90 | 498 | 88.4% | 87.5 | +0.86 | 0.1028 |
| NHL | 0.90–0.93 | 337 | 92.6% | 91.5 | +1.11 | 0.0693 |
| NHL | 0.93–0.96 | 113 | 93.8% | 94.1 | −0.26 | 0.0582 |
| NHL | 0.96–0.99 | 10 | 100% | 96.2 | (n 10) | 0.0015 |
| NCAAB | 0.85–0.90 | 1,841 | 86.6% | 87.3 | −0.74 | 0.1157 |
| NCAAB | 0.90–0.93 | 1,733 | 91.6% | 91.5 | +0.05 | 0.0769 |
| NCAAB | 0.93–0.96 | 1,132 | 94.1% | 94.5 | −0.42 | 0.0554 |
| NCAAB | 0.96–0.99 | 1,726 | 97.8% | 97.1 | +0.66 | 0.0216 |

- Screen-mid calibration (`CAL_midD` in `results667.json`) is within 1.6 pp in every cell with n ≥ 100.
- The NBA 85–90c cell's +1.3 pp (z 2.2) is the only cell near significance. It is not a probability input, and it is consistent with CLA-103/648 (mid calibrated, ask about 1 pp high).

### 4.7 News

In band, 58 non-NCAAB legs changed injury label between screen and last quote, and they hit 55 of 58. The 4,918 NBA legs without a change hit 90.9%. This is too few legs to test. It is consistent with CLA-654: teammate-out news is priced at every timing. News is a **re-quote trigger**.

## 5. The gate spec: how the repo ideas combine with steam, news and in-game state

Order of evaluation at **submit time** (t_submit), per leg. Every check returns PASS, a FLAG or `NOT_EVALUATED`; `NOT_EVALUATED` never counts as PASS (CLA-650). **p_use is always the current tight mid; no gate raises it.**

| Gate | Source idea | Feature (exact) | Threshold | Action |
|---|---|---|---|---|
| **G1 as-of certificate** | sports-quant leak audit | For each input (Kalshi quote, Odds API price, injury label, model snapshot): `src_ts` = the provider's update time, with `src_ts ≤ t_submit`. Pool `sharp_age_min` is mtime-based (`prewarm_pool.py:598`), so it is `AGE_UNVERIFIED` | any input with `src_ts > t_submit`, or with no `src_ts` | Exclude the input. If it is a sharp input, flag `G1_SHARP_AGE_UNVERIFIED`; it cannot boost or PASS |
| **G2 steam re-check** | oddsquant dropping odds; T1/T2 | `steam_c = round(100·(mid_submit − mid_screen))`, both tight | `|steam_c| ≥ 2` → re-check the floor at `mid_submit`; `steam_c ≤ −4` → flag `G2_STEAM_AGAINST_4C` | Floor fails at `mid_submit` → SWAP (different player or leg, never a tighter rung) |
| **G3 stale/one-sided quote** | manometer odds screen | `quote_age_min = (t_submit − last_quote_ts)/60`; `bid`; `width` | age > 30 → REQUOTE; bid < 0.30 or no two-sided book → BLOCK; width 5–8c → price at mid | per action |
| **G4 phase** | odds screens placing in-play | `now_minus_tip_min` from the authoritative start (ESPN/Kalshi event), **never** pool `start_utc` (+3 h trap, CLA-649) | ≥ 0 or unknown | BLOCK on pregame tickets (in-play legs −4.1 to −10 pp vs ask, CLA-641/644) |
| **G5 news** | hotstreak/heat check → news, not form | injury label at screen vs submit; star-out flag for the leg's own player | any change | REQUOTE. If the leg's own player is out or doubtful, BLOCK |
| **G6 two-source consensus** | sports-quant top-3 agree | `steam_c ≥ 2` and an as-of DraftKings total move toward the leg ≥ 1.5 | — | Shadow field `S667_1_both_for` only |
| **G7 standing rules** | — | `*PROT` YES floor 96c on `mid_submit`; no player NO; NCAAB blocked; tail-total NO via `extreme_tail_problem` | — | As in the placer |

### 5.1 Leg-type application

- **Protected star floors (`*PROT` YES).** A leg passes only if the submit mid is ≥ 0.96 after G2/G5. If the star's own status changes, BLOCK and swap to another player's floor; never step down a rung. Placed `*PROT` YES under 96c ran −3.7 pp (CLA-293), so the floor is on the mid, not the ask.
- **Right-tail breakouts.** These are player YES rungs, so they also need `*PROT`. Steam and news give no breakout edge (§4.1–4.3; CLA-602/608). Treat them as "price at mid" legs, and keep them only when their mid clears the requested probability floor.
- **Independent extreme tail-total/spread boosters (NO).**
  - Keep F574-1 (NBA/NHL/NFL tail-total NO +8.0 pp in-sample, walk-forward t −1.6) as a shadow.
  - G2 applies: CLA-643 found the tail-total mid absorbs the DraftKings move, so a tail NO that steamed against by 4c+ is blocked.
  - NHL tail legs wait for confirmed goalies.
- **Dabble 16.** Re-pick at placement with G2–G5 (S667-2), keep exactly 16 legs, and keep one leg per game, because errors cluster by team (CLA-642).
- **Combo multiplier efficiency.** A post-screen DN2 leg priced at its screen mid overstates its probability: the honest hit is 0.848 against a screen mid of 0.896, a factor of 0.946. Take a $2.50 ticket at 100x whose true win chance is 0.6%, an expected $1.50 back. One such stale leg cuts that to about $1.42 while the screen still shows $1.50. Re-pricing at the submit mid (0.875, factor 0.969) leaves about 3% that the mid has not yet absorbed. Hence the 4c block.
- **Pre-bet audit.** Write the shadow row (§6) for every leg into the immutable pre-bet snapshot, with no `--skip-audit`. **Post-mortem.** Join each graded leg's shadow row to its result. Report hit minus `p_use` by gate flag, game-clustered.

## 6. Shadow-output schema `cla667.repo_live_gate.v1`

```json
{"schema":"cla667.repo_live_gate.v1","leg":"KX…:yes","sport":"nba","series":"KXNBAPTSPROT","side":"yes",
 "floor_used":0.96,"mid_screen":0.965,"mid_submit":0.97,"p_use":0.97,"steam_c":1,
 "flags":["G1_SHARP_AGE_UNVERIFIED"],"action":"OK|REQUOTE|SWAP|BLOCK",
 "shadow":{"S667_1_both_for":false},"selection_effect":"none","promotion_status":"SHADOW_ONLY"}
```

Production use would add `t_submit`, `src_ts` per input, `quote_age_min`, `now_minus_tip_min`, `inj_screen`, `inj_submit`, `ticket_label`. The replay rows add `y`.

## 7. Prototype and replay

- `CLA-667_scripts/cla667_repo_live_gate.py` contains `gate()` (pure, stdlib only).
- `test_cla667_gate.py` has 10 tests, all passing: the PROT 96c floor, in-play block, unknown phase block, NCAAB block, steam-down swap at the submit mid, stale re-quote, news re-quote, no-boost under consensus, and no quote.
- **Dec 26 graded replay** (1,193 rows; screen mid 0.90–0.99 shown). `quote_age_min` is absent from the tracker, so G3 never fires here.

| Sport | Action | Legs | Hit | Mean p_use |
|---|---|---:|---:|---:|
| NBA | OK | 218 | 92.7% | 0.934 |
| NBA | SWAP (submit mid < floor) | 11 | 90.9% | 0.889 |
| NBA | REQUOTE (news) / BLOCK | 1 / 1 | 1/1, 1/1 | — |
| NHL | OK | 74 | 98.6% | 0.930 |
| NHL | SWAP | 7 | 7/7 | 0.891 |

Swaps are legs whose price slid under the floor after the screen. On Dec 26 they hit about their submit mid. That is the point of the gate: price them correctly, then drop them for the floor reason, not because they are expected to miss.

## 8. Promotion criteria (pre-registered)

The holdout is sealed; nothing is opened before Blaine signs off.

1. **S667-1 (NBA two-source consensus):**
   - Rebuild with an as-of Odds API DraftKings total at or before submit; no close.
   - Forward on the sealed Dec 27+ holdout: ≥ 300 legs, ≥ 40 games, ≥ 8 dates.
   - Hit − mid > 0 with game-clustered t ≥ 3.0, and the walk-forward Brier gain must be > 0 with date t ≥ 3.0.
   - Even then it may only rank among legs that already pass, never raise p.
2. **S667-2 (Dabble re-pick):** ≥ 20 NBA/NHL-only slates, paired hit gain t ≥ 3.0, and no slip ever away from 16 legs.
3. **G1–G5 are safety gates, not edges.** Adopting them needs only Blaine's approval and a dry-run audit showing zero false BLOCKs on a fixture set. It does not need t ≥ 3.
4. Every look goes into `multiple_testing_ledger.jsonl`. This brief has 86 cells in 6 families. The only |z| ≥ 3 cell is the deliberately leaked one, so Bonferroni (|z| ≈ 3.4 at α 0.05) leaves **0 survivors**.

## 9. What I could not verify

- **Odds API.** The Odds API 5-minute feed itself (book `last_update` per outcome) is not in these extracts. All "sharp" evidence here is Kalshi drift plus the DraftKings open/close from ESPN summaries. Per earlier notes, the Odds API `last_update` is a poll stamp, so a true book timestamp may not exist; G1 is written for that case.
- **Sports covered.** There are no NFL, NCAAF or MLB tracker legs in this window. Those sports rely on the CLA-594 (NFL steam null), CLA-643 and CLA-574 evidence, and MLB is untestable until 2027.
- **Repositories.** No repository was fetched (no network); their content is taken from the catalog and saved READMEs per CLA-203.
- **Quote age.** The Dec 26 replay lacks submit-time quote age, so G3 is tested only by the unit tests.
