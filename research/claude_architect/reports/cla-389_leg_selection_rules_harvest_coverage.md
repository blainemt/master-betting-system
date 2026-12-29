# CLA-389 — Leg-selection rules: Harvest coverage

Claude Architect, worker 4. Written 2026-12-27, about 9:00–9:40 PM PT. This is research and spec only. No bets, RFQs, production edits, daemon restarts, commits or pushes were made, and no SQLite database or `-wal`/`-shm` file was opened. Every settled result comes from slates **up to Dec 25** (the Dec 27+ holdout stays sealed). The Dec 27–28 prewarm pool appears only as pre-bet quotes, with no results.

Programs, inputs and outputs are in `research/claude_architect/reports/CLA-389_scripts/` (see `README.md` there). Python was refused in this runner, so **every number comes from inline `jq`** (P1–P8). `cla389_coverage_rules.py` is a reference port that was **not executed**.

Tags: **[M]** measured in this run. **[R]** taken from an earlier report or its saved extract. **[D]** arithmetic on other numbers. **[H]** judgment.

---

## 1. Summary for Blaine

**What "harvest coverage" is.** It is the heading of a status table in `research/discovery/reddit_alpha/catalog.md:98`. The table has one row per subreddit: threads harvested, threads scoring 12 or more ("high-signal"), and threads with comments captured. There is no betting hypothesis in it. CLA-201 (validation) and CLA-291 (prototype) both showed that a sport's research coverage does not predict whether its legs hit. This brief tests coverage in the forms a leg-selection rule could take: a veto, an exposure cap, a probability offset and a Dabble slot limit. It then writes the leg rules that follow.

**Answer: coverage belongs in research planning and the post-mortem, never in leg selection.** In every form tested, the coverage rule either did nothing or did harm:

| Rule form tested | Panel | Result | Verdict |
|---|---|---|---|
| Probability offset for flagged sports | 4,661 placed legs at 85c+, walk-forward Nov 9–Dec 10 → Dec 11–25 | Brier on fold B: anchor 0.090566, flag offset 0.090732 (worse) | **Rejected** (4th time) |
| Veto legs in flagged sports | Same | Flagged legs beat their anchor by **+1.2 pp** (1,100 legs); unflagged by +0.7 (3,561). Difference +0.5, SE 1.2 | **Rejected.** Flagged legs are not worse |
| Same, live-compliant legs only | 1,091 legs | Flagged +2.5 (87 legs, SE 3.0), unflagged +1.6 (1,004, SE 1.0) | **Rejected** |
| Within one sport (NCAAB flagged on 16 of 32 run dates) | 437 NCAAB legs | Flagged dates −0.6 (357), unflagged dates −1.2 (80) | Null. Coverage has no effect even with sport held fixed |
| Dabble 16: veto flagged sports | 659 graded legs, 29 slates | A full 16-leg slip could be built on only 2 slates (16 without the rule). Hits on those 2 slates were identical | **Rejected.** Fills the slip only twice in 29 |
| Dabble 16: at most 8 flagged-sport legs | Same | 8 slates could be filled; 92 hits, the same as no rule on those 8 slates | **Rejected** |
| Kalshi capacity under an NHL veto | Dec 27 8:56 PM pool (Dec 28 slate), after the existing vetoes | 10 admitted legs, ln M 0.885 (2.4x). NHL supplies 0.752 of it. A veto leaves **1.14x** | **Rejected.** Ruins capacity |

**Three things to act on (all research-side, none live):**

1. **Do not add any coverage gate to the builder, the placer, the pre-bet audit or the Dabble picker.** Under-covered sports (NHL, NCAAB, NCAAF) are not mispriced against the Kalshi price. On Dec 28, NHL holds 85% of the multiple that survives the existing vetoes.
2. **The harvester still skips the sports it most needs.** The 7:55 PM pass added 893 threads: NBA +382, MLB about +274, NFL +232, and **zero** for NHL, NCAAB and NCAAF. It captured no comments. r/HockeyAnalytics and r/NFLstatheads returned HTTP 503 from pullpush. NHL, NCAAB and NCAAF hold 5 of 296 core high-signal threads. The fix is new sources and search queries for those sports (CLA-291 §4.6), not a leg rule.
3. **The one positive lead found in this panel runs across coverage tiers, so coverage is not the mechanism.** Tail-total NO legs beat their anchor by +7.7 pp in NBA (covered, 68 legs) and +6.3 pp in NHL (under-covered, 25 legs), and were positive in both folds in each. A coverage veto would delete the NHL half of the strongest shadow lead (CLA-298, CLA-364, CLA-381). This is not new evidence, since it is the same placed legs CLA-381 counted, and it is not promoted.

Nothing here is promoted. No live behaviour changes until Blaine says yes.

---

## 2. Data and method

| Panel | Source (read-only extract) | Rows used | Dates |
|---|---|---|---|
| Placed Kalshi legs, ask 0.85–0.99 | `CLA-103_scripts/panel_plc.jsonl` [R] joined to the as-of flag | 4,661 contracts, 516 games, 30 dates | Nov 9–Dec 25 |
| As-of coverage flag history | `CLA-291_scripts/stage_d_flag_history.jsonl` [R] (32 run dates × 6 sports) | 192 | Nov 9–Dec 27 |
| Dabble graded legs with engine probability | `CLA-111_scripts/wf_legs.jsonl` [R] | 659 legs (NBA, NHL), 29 slates | Nov 10–Dec 17 |
| Harvest snapshot | `research/discovery/reddit_alpha/posts.jsonl`, `harvest.log` [M] | 6,187 threads | pass done 7:55 PM Dec 27 |
| Pre-bet pool (quotes only) | `data/prewarm_pool/latest_pool.json` (8:56 PM Dec 27), `pool_20261226T2150.json`, `pool_20261226T1928.json` [M] | 43 / 140 / 168 legs | slates Dec 27–28, Dec 26 |

**The flag, as of each date.** The flag is CLA-291's research-gap flag. A sport is `UNDER_COVERED` when it has at least 5% of the misses and a coverage-to-miss ratio below 0.25. It is `NO_COVERAGE` when it has no high-signal thread at all. Both use only threads dated before the run date and placed legs settled in the 60 days before it. Each leg takes the flag from the latest run date on or before its slate. Legs before Nov 9 have no flag and are dropped.

Flag frequency [M]: NCAAF 32 of 32 run dates, NHL 31 of 32, NCAAB 16 of 32, and NBA, NFL and MLB never. The flag is nearly the same thing as sport. NCAAB is the only sport where it varies, so NCAAB gives the one within-sport test (§3.3).

**Leg class** (from `fam`, `prot`, `sd`):
- `tail_total`: TOTAL, TEAMTOTAL, 1HTOTAL, 1QTOTAL
- `spread`: SPREAD, 1HSPREAD, 1QSPREAD
- `moneyline`: GAME, 1H
- `prot_floor`: `*PROT` YES
- `std_floor`: other player YES
- `no_ceiling`: player NO

**Live-compliant (`comp`)** means a leg passes the standing orders and the measured vetoes that can be checked from the extract:
- not NCAAB
- not a player NO ceiling
- `*PROT` YES only at 96c+
- standard YES props only before Dec 21, when `*PROT` became mandatory
- ask below 98c

Quote width is not in this extract.

**Anchor, metrics and splits.**
- Placed rows carry only the ask, so the anchor is ask − 1c, as in CLA-381.
- Δ is the hit rate minus the mean anchor, in percentage points.
- SE is clustered by game. Brier is scored at the anchor.
- Fold A runs Nov 9–Dec 10 (2,225 legs, 21 dates). Fold B runs Dec 11–25 (2,436 legs, 9 dates). Every rule was fixed by CLA-201 and CLA-291 before this run.
- Offsets are one-parameter logit shifts, fitted by Newton's method on fold A and scored on fold B.

---

## 3. Results

### 3.1 Flagged vs unflagged legs, placed at 85c+ (P2) [M]

| Cut | Flagged: n · hit · anchor · Δ (SE) | Unflagged: n · hit · anchor · Δ (SE) | Flagged − unflagged (SE) |
|---|---|---|---|
| All legs | 1,100 · 90.4 · 89.1 · **+1.2 (1.0)** | 3,561 · 90.5 · 89.8 · **+0.7 (0.6)** | +0.5 (1.2) [D] |
| Fold A | 665 · 90.5 · 88.9 · +1.6 (1.3) | 1,560 · 91.5 · 89.9 · +1.5 (0.7) | +0.1 (1.5) |
| Fold B | 435 · 90.1 · 89.5 · +0.7 (1.7) | 2,001 · 89.8 · 89.6 · +0.1 (0.8) | +0.6 (1.9) |
| Live-compliant | 87 · 92.0 · 89.5 · +2.5 (3.0) | 1,004 · 90.9 · 89.3 · +1.6 (1.0) | +0.9 (3.2) |
| Compliant, fold A / B | 61: +4.0 (3.1) / 26: −1.3 (6.8) | 587: +1.9 (1.1) / 417: +1.2 (1.9) | — |
| Compliant, ask 90c+ | 53 · 92.5 · 91.4 · +1.1 (3.5) | 570 · 92.8 · 91.7 · +1.1 (1.0) | 0.0 |
| Compliant, ask 85–89c | 34 · 91.2 · 86.6 · +4.6 (4.7) | 434 · 88.5 · 86.2 · +2.2 (1.7) | +2.4 (5.0) |

Brier at the anchor: flagged 0.08706, unflagged 0.08478. The difference reflects the price mix, not the residual: flagged legs sit 0.7c lower on average.

What the table says:
- **In no cut, fold or price band do flagged legs hit worse than their price.** The point estimate always favours the flagged side or ties it, and every difference is inside one SE.
- **A coverage veto would remove legs that hit at or above their price.** It would also remove them from the 85–89c band, which CLA-381 §3.7 shows is the cheapest source of multiple.

### 3.2 By leg class (P2) [M]

| Class | Flagged n · Δ (SE) | Unflagged n · Δ (SE) |
|---|---|---|
| Player NO ceiling (banned by standing order) | 655 · +2.1 (1.3) | 1,975 · +1.5 (0.7) |
| Tail total | 218 · +0.2 (2.8) | 202 · +0.5 (2.7) |
| Spread | 202 · −0.5 (2.3) | 95 · +2.3 (3.1) |
| Moneyline | 24 · +1.5 (5.8) | 10 · +11.7 (3.8) |
| `*PROT` YES floor | 0 | 416 · **−3.7 (2.1)** |
| Standard YES floor | 1 | 863 · +0.8 (1.0) |

The only class in the panel that is clearly worse than its price is `*PROT` YES, and all 416 of those legs are in unflagged sports, mostly NBA. The losses that matter sit in the best-covered sport. Like CLA-291, this points away from coverage. The existing rule (`*PROT` YES only at 96c+; CLA-296, CLA-359, CLA-381) already handles it. The 25 compliant `*PROT` legs at 96c+ hit 25 of 25 against a 95.4 anchor.

### 3.3 Coverage with sport held fixed (P2) [M]

| Sport | Flagged dates: n · Δ (SE) | Unflagged dates: n · Δ (SE) |
|---|---|---|
| NCAAB (flag on 16 of 32 run dates) | 357 · −0.6 (2.0) | 80 · −1.2 (4.3) |
| NHL (flag off only on Nov 21) | 711 · +2.2 (1.2) | 47 · +2.4 (3.9) |

When the flag switches on and off for the same sport, the residual does not move. This is the cleanest test of coverage in the series, because it does not compare different sports, and it is null.

### 3.4 Walk-forward probability offset (P4) [M]

| Set | Fit on fold A (n) | Score on fold B (n; flagged) | Brier, anchor | Pooled offset | Flag-group offsets |
|---|---|---|---|---|---|
| All 85c+ legs | 2,225 | 2,436; 435 | **0.090566** | 0.090729 (+0.000163) | 0.090732 (+0.000166) |
| Live-compliant | 648 | 443; 26 | **0.088633** | 0.088659 (+0.000027) | 0.088750 (+0.000117) |

The fitted shifts were b = +0.178 (flagged) and +0.184 (unflagged) on all legs, almost the same. On compliant legs they were +0.528 (flagged, 61 legs) and +0.220 (unflagged). Both offsets make fold B worse, and the flag version is worse than a single pooled shift.

One more point from this table: even the pooled "legs beat ask − 1c" shift learned on fold A fails on fold B. Fold A legs beat the anchor by 1.5 pp; fold B legs by only 0.2 to 0.7 pp. **Score legs at the mid. Do not add a learned credit.**

### 3.5 Dabble 16-leg replay (P5) [M]

The 659 legs have an engine probability `p` and a result. Each slate's pick takes legs in descending `p`, one leg per player and at most 3 legs per game. NHL is the flagged sport on 28 of the 29 slates.

| Variant | Slates where a full 16-leg slip could be built | Hits / legs on those slates | Expected (Σ p) | ≥ 15 of 16 | 16 of 16 |
|---|---|---|---|---|---|
| V0, no coverage rule | 16 of 29 | 184 / 256 (71.9%) | 180.6 | 1 | 0 |
| V2, at most 8 flagged-sport legs | 8 of 29 | 92 / 128 | 88.6 | 0 | 0 |
| V1, veto flagged sports | 2 of 29 | 28 / 32 | 27.5 | 0 | 0 |

Calibration of all legs by flag: flagged (NHL) 250 hits against 241.7 expected over 353 legs, Brier 0.1951. Unflagged 205 against 195.0 over 306, Brier 0.2084.

Same-slate comparisons: on V2's 8 slates, V0 also scored 92 hits. On V1's 2 slates, V0 scored 14 and 14, the same as V1. **The coverage rules gained no hits on any slate, and they made the required 16 legs impossible on most slates.** V0 put 150 NHL legs into 256 slots, because NHL is where the engine's high-probability Dabble legs are.

### 3.6 Kalshi capacity: what a coverage veto would cost (P7, P8) [M]

ln M is the sum of ln(1/ask) over admitted legs. 100x needs ln M 4.61 and 1000x needs 6.91.

| Pool (quotes only) | Raw legs (NHL) | ln M, raw · NHL share | ln M after the CLA-381 vetoes and ≤ 2 game lines per game | Same, NHL vetoed |
|---|---|---|---|---|
| Dec 27 8:56 PM (Dec 28 slate) | 43 (21) | 3.538 (34.4x) · 2.339 (66%) | **0.885 (2.4x)**: 10 legs, NHL 7, w̄ 0.150 | **0.133 (1.14x)** |
| Dec 26 9:50 PM | 140 (23) | NBA 5.463, NFL 2.095, NHL 2.650. At ≤ 3 per game: 6.729 (836x) | — | ≤ 3 per game without NHL: 4.161 (64x). 100x no longer buildable |

The vetoes applied to the Dec 28 pool, in order, were:
- V4: `*PROT` YES under 96c (1 leg)
- V5: quote wider than 5c (8 legs)
- V6: 98c+ (6 legs)
- V6: mid under 85c (9 legs)
- V7: waste above cap (9 legs)

That leaves 10 legs.

**On the current pool, no ladder rung can be built with or without NHL** (CLA-360, CLA-374, CLA-375 and CLA-377 reached the same capacity finding). An NHL coverage veto would take what is left from 2.4x to 1.1x. On Dec 26 it would have dropped the ceiling below the 100x rung.

### 3.7 Game-line legs by sport, side and flag (P6) [M]

| Cell | n · games · dates | Δ (SE) | Fold A Δ · Fold B Δ |
|---|---|---|---|
| Tail total NO, NBA (unflagged) | 68 · 31 · 10 | **+7.7 (3.6)** | +5.9 · +8.4 |
| Tail total NO, NHL (flagged) | 25 · 24 · 8 | **+6.3 (4.3)** | +4.3 · +10.0 |
| Tail total NO, NFL | 5 · 2 · 2 | 5 of 5 | — · +13.0 |
| Tail total NO, NCAAB (flagged, not live) | 83 · 59 · 4 | +1.6 (4.0) | +11.7 · −3.6 |
| Tail total YES, NBA | 76 · 36 · 11 | −2.7 (5.2) | −4.1 · −1.4 |
| Tail total YES, NCAAB (flagged, not live) | 86 · 65 · 4 | −5.8 (5.9) | −9.0 · +12.6 |
| Spread NO, NBA | 66 · 28 · 10 | +1.6 (4.0) | +3.8 · +1.0 |
| Spread NO, NHL (flagged) | 20 · 19 · 8 | −4.7 (10.1) | +10.5 · −19.8 |
| Spread NO, NCAAF (flagged) | 13 · 13 · 1 | −11.8 (12.2) | one date |

The NO-side tail-total lead shows up in both a well-covered sport and an under-covered one, with the same sign and a similar size, so research coverage is not what drives it. This is the same placed-leg evidence behind CLA-381's `TAIL_NO_BOOST` (z 2.1 by date), not an independent confirmation. NHL spread NO flips sign between folds on 20 legs and earns nothing.

### 3.8 Harvest status at 7:55 PM Dec 27 (P1) [M]

Counts by the harvester's own sport tag, with CLA-291's 6:33 AM values [R]:

| Tag | Threads (6:33 AM → 7:55 PM) | High-signal (12+) | With comments | Latest dated thread |
|---|---|---|---|---|
| NBA | 938 → 1,320 | 97 | 13 | Dec 26 |
| NFL | 304 → 536 | 35 | 1 | Dec 26 |
| MLB | about 1,204 → 1,478 | 159 | 23 | Dec 25 |
| NHL | 179 → 179 | 3 | 0 | Dec 23 |
| NCAAB | 107 → 107 | 2 | 0 | Dec 23 |
| NCAAF | 78 → 78 | 0 | 0 | Dec 19 |

The last pass logged `new_pullpush 893, comments 0`. It also logged HTTP 503 for r/NFLstatheads and r/HockeyAnalytics and a pullpush pause after repeated back-off. The three sports that make up 25% of placed 90c+ misses (CLA-291 [R]) got no new threads.

---

## 4. The rules

The harvest-coverage topic adds **no inclusion credit, no veto and no cap**. The rule set below is what a leg must pass. Rules marked *carried* come from the cited briefs and are restated so this spec stands alone. The coverage-specific rules are C1–C5.

### 4.1 Feature definitions

| Field | Exact definition | Use |
|---|---|---|
| `p_card` | Kalshi mid `(bid + ask)/2`, both sides quoted, `ask − bid ≤ 0.03` (tier 1); 0.04–0.05 is tier 2 | The only leg probability (carried, CLA-274/381) |
| `width_c` | `round(100 × (ask − bid))` | Veto above 5 |
| `w` | `ln(ask / p_card) / ln(1 / ask)` | Price waste (CLA-374/381) |
| `cls` | `PROT_YES`, `STD_YES`, `NO_CEIL`, `GAME_YES`, `GAME_NO`. Test `*PROT` as a series suffix, never as a substring | Vetoes |
| `entity` | Player key. For game lines, the game key | Caps |
| `hc_flag` | CLA-291 as-of flag for the leg's sport: `UNDER_COVERED`, `NO_COVERAGE` or none. Use hysteresis: stay on while the ratio is under 0.35 and the miss share is at least 4% | **Annotation only (C1)** |
| `hc_ln_share` | For a ticket, the share of Σ ln(1/ask) from flagged-sport legs | Reporting only (C3) |
| `ev_n`, `ev_delta`, `ev_se` | Settled placed or tracked legs in the leg's cell (sport × `cls` × price band 85/90/93/96), all dated before the slate: count, mean (hit − anchor), SE clustered by game | Evidence coverage (C4) |
| `ev_tier` | `MEASURED_NEG` if `ev_n ≥ 50` and `ev_delta ≤ −2 × ev_se`; `MEASURED` if `ev_n ≥ 50`; `THIN` otherwise | Display; routes `THIN` cells to the research queue |

### 4.2 Coverage rules (new in this brief)

| Code | Rule | Evidence |
|---|---|---|
| **C1 NO_COVERAGE_CREDIT** | `hc_flag` never changes `p_card`, rank, admission or caps. `hc_p_shift_logodds = 0`, `hc_rank_shift = 0`, `hc_veto = false` on every leg | §3.1–3.4; CLA-201; CLA-291 |
| **C2 NO_COVERAGE_CAP** | No per-ticket, per-wave or per-slip limit on flagged-sport legs. Dabble keeps its usual per-player and per-game caps only | §3.5 (fills 2 or 8 of 29 slates, no hit gained); §3.6 (capacity) |
| **C3 CAPACITY_DISCLOSURE** | The ticket audit prints `hc_ln_share`. When it exceeds 0.50, the audit line names the sport ("NHL supplies 85% of ln M") so that one goalie or injury report is seen to move most of the ticket. This is a display line, not a block | §3.6 (Dec 28: 85%) |
| **C4 EVIDENCE_NOT_HARVEST** | When a cell needs a rule, use settled evidence (`ev_tier`), not thread counts. A `MEASURED_NEG` cell is a candidate veto, to go to Blaine. A `THIN` cell is admitted at the mid with no credit. It is listed for the research queue and paper single-contract tracking. A veto needs evidence across briefs: V4 rests on CLA-359's forward z −2.8 and CLA-296's −6.1 pp. This panel's 416 `*PROT` legs alone give −3.7 (SE 2.1, z −1.8), which is tier `MEASURED`, not `MEASURED_NEG` | §3.2; CLA-296; CLA-359 |
| **C5 HARVEST_TO_QUEUE** | Coverage gaps feed only the harvester and the reading backlog: pull NHL, NCAAB and NCAAF sources first, retry the 503 subreddits, fetch comments for the 221 unread high-signal threads in CLA-291's ranked order. No leg is ever held back while waiting for research | §3.8; CLA-291 §4.6 |

### 4.3 Hard vetoes for Kalshi legs (carried; pre-bet audit BLOCK, in order)

| Code | Condition | Source |
|---|---|---|
| V0 | Sport outside NBA, NFL, NHL, NCAAB, NCAAF, MLB | Standing order |
| V1 | Player prop on the NO side (no player NO ceilings) | Standing order |
| V2 | NCAAB leg on a live ticket | Standing order |
| V3 | YES player prop not on its `*PROT` twin. Re-route; BLOCK if no twin exists | Standing order |
| V4 | `*PROT` YES with `p_card < 0.96` | §3.2 (−3.7, 416 legs); CLA-296; CLA-359 (z −2.8) |
| V5 | `width_c > 5`, or no bid | CLA-125, CLA-363, CLA-381 |
| V6 | `p_card < 0.85` for props, `< 0.80` for game lines, or `≥ 0.98` | CLA-374, CLA-381 |
| V7 | `w > 0.20` (0.35 for `*PROT` YES at 96c+ and for tail-total NO) | CLA-381 §3.7 |
| V8 | Game started, or quote older than the audit snapshot | CLA-073, CLA-375 |
| V9 | NHL leg before confirmed goalies (about 2:30 PM PT) | Standing order |

### 4.4 Ranking, caps and independence (carried)

- **Rank** by `w` ascending, then by higher `p_card`. Never rank by coverage, light, grade or model edge.
- **Per ticket:**
  - 1 leg per player (one stat, one rung)
  - ≤ 3 legs per game
  - ≤ 2 game-line legs per game, never two rungs of one line
  - ≤ 4 tail-total NO legs, each from a different game
- **Across tickets:**
  - The same player and rung on at most 2 tickets per wave
  - The same player on at most 3 tickets per slate
- **Safer rung capped:** switch to a different player. Never drop to the tighter rung of the same player.
- **Capacity gate:** do not build a rung the admitted, capped pool cannot reach (ln M below 4.61, 5.52, 6.21 or 6.91). Report the shortfall to Blaine instead.

Sources: CLA-087, CLA-282, CLA-293, CLA-306, CLA-357, CLA-362, CLA-374, CLA-381.

### 4.5 Ladder recipes (100x / 250x / 500x / 1000x)

Every rung uses the same leg rules. Coverage has no effect on any rung.

| Rung | ln M needed | Legs at 88c asks / 92c | Max mean waste w̄ | Expected dollars back on a $5 ticket at w̄ 0.09 / 0.20 (CLA-381) |
|---|---|---|---|---|
| 100x | 4.61 | 37 / 56 | 0.15 | $3.30 / $1.99 |
| 250x | 5.52 | 44 / 67 | 0.13 | $3.04 / $1.66 |
| 500x | 6.21 | 49 / 75 | 0.12 | $2.86 / $1.44 |
| 1000x | 6.91 | 55 / 83 | 0.10 | $2.69 / $1.26 |

These are all-hit figures. Protected Picks payout terms are not on disk, so the audit also prints P(at most one miss).

### 4.6 Dabble 16

1. Exactly 16 legs, core sports only. NHL legs only after goalie reports (about 2:30 PM PT).
2. Rank by builder or engine probability. No coverage gate and no flagged-sport cap (C2).
3. One leg per player and at most 3 per game.
4. If two rungs of one player compete, keep the safer rung. If that player is capped, switch players.
5. The slip card shows P(16 of 16) = Π p and P(≥ 15 of 16). Blaine places the slip himself.

---

## 5. Worked examples (Dec 28 slate, pre-bet quotes from the 8:56 PM pool; no results)

**A. NHL team-total NO, admitted, and coverage changes nothing.** `KXNHLTEAMTOTAL-26DEC28VGKMIN-VGK6` NO, bid 0.91, ask 0.93.
- Width is 2c, so the quote is tier 1. p_card = 0.92.
- w = ln(0.93/0.92) / ln(1/0.93) = **0.149**. That is under the 0.35 cap for tail-total NO.
- NHL is `UNDER_COVERED` (cer about 0.13). C1 sets shift 0, rank 0 and veto false.
- The leg stays, ranked by its waste. V9 still applies: hold it until Minnesota and Vegas goalies are confirmed.

**B. Same game, three game lines, and the cap fires (not coverage).** LA–VAN has `…-VAN6` NO (0.92/0.98), `KXNHLSPREAD-…-VAN3` NO (0.88/0.89) and `…-LA2` YES (0.86/0.90).
- VAN6 fails V5: width 6c, and the ask is 98c.
- LA2 fails V7: width 4c, mid 0.88, w = 0.213, over the 0.20 cap for a YES game line.
- VAN3 passes, with w = ln(0.89/0.885)/ln(1/0.89) = **0.048**.
- Only one LA–VAN line survives, so the ≤ 2 lines per game cap is not reached.
- Coverage played no part in any of these decisions.

**C. Capacity disclosure (C3).** After the vetoes, the admitted Dec 28 set is 10 legs: NHL 7, NFL 2, NCAAF 1.
- ln M = 0.885, which is 2.4x. NHL legs supply 0.752 of it, so `hc_ln_share` = 0.85.
- The audit line reads: *"CAPACITY_FAIL for 100x (needs ln 4.61, have 0.885). NHL supplies 85% of ln M. Goalie confirmations pending."*
- A coverage veto would leave 1.14x. The correct output is a capacity report to Blaine, not a ticket.

**D. `*PROT` YES under 96c: an evidence rule, not coverage.** `KXNFLRECYDSPROT-26DEC28NYGDET-NYGMNABERS1-40` YES, bid 0.75, ask 0.81.
- V4 blocks it, because p_card 0.78 is under 0.96. V5 also blocks it (6c wide).
- Its pool `best_p` is 0.73, under the ask.
- Its own cell (`nfl|PROT_YES|lt85`) is `THIN`: NFL `*PROT` legs are few.
- The pooled `*PROT` YES evidence here is −3.7 pp (416 legs, SE 2.1), tier `MEASURED`. V4 itself rests on the cross-brief evidence (CLA-359 forward z −2.8).
- NFL is not coverage-flagged. The veto comes from settled evidence, which is what C4 requires.
- Per the standing order, the fix is a different player's `*PROT` floor at 96c+. Never take a tighter rung on Nabers.

**E. NFL tail-total NO, a booster in a covered sport.** `KXNFLTOTAL-26DEC28NYGDET-71` NO, 0.92/0.93.
- p_card = 0.925 and w = **0.074**. It is admitted.
- `TAIL_NO_BOOST` is a shadow flag with no credit.
- It is independent of example D (same game, different market family). The ≤ 3 per game and ≤ 2 lines per game caps both hold.

**F. Dabble 16 on an NHL-heavy night.** Take a slate like Dec 2 (V0: 16 legs, 12 hits).
- The engine ranks NHL skater legs among the top 16 because their probabilities are highest.
- Under C2 they stay. Vetoing them (V1) leaves too few legs to make a legal 16-leg slip, and the standing order forbids a 15-leg slip.
- Capping them at 8 (V2) gave the same hit count on every slate where it could build a slip.
- So the Dabble pick is the 16 highest engine probabilities that pass the per-player and per-game caps, nothing more.

---

## 6. Shadow output schema

Per leg, appended to CLA-291's annotation contract. The keys are the same as there plus the `ev_` fields:

```json
{"schema":"cla389.leg_coverage.v1","shadow_only":true,"asof_utc":"2026-12-28T22:05:00Z","slate":"2026-12-28",
 "venue":"kalshi","sport":"nhl","game":"26DEC28VGKMIN","ticker":"KXNHLTEAMTOTAL-26DEC28VGKMIN-VGK6","side":"no",
 "cls":"GAME_NO","bid":0.91,"ask":0.93,"width_c":2,"p_card":0.92,"w":0.149,
 "hc_flag":"UNDER_COVERED","hc_cer":0.13,"hc_p_shift_logodds":0,"hc_rank_shift":0,"hc_veto":false,
 "ev_cell":"nhl|GAME_NO|90","ev_n":25,"ev_delta_pp":6.3,"ev_se_pp":4.3,"ev_tier":"THIN",
 "vetoes":[],"flags":["TAIL_NO_BOOST","AWAIT_GOALIE"],"admit":true,"result":null}
```

Per ticket:

```json
{"schema":"cla389.ticket_coverage.v1","shadow_only":true,"label":"D28-W1","rung":100,"legs":10,
 "ln_m":0.885,"ln_m_needed":4.61,"hc_ln_share":{"nhl":0.85,"nfl":0.11,"ncaaf":0.04},
 "hc_veto_counterfactual_ln_m":0.133,"verdict":"CAPACITY_FAIL","coverage_effect":"NONE"}
```

Per Dabble slip: `cla389.dabble_coverage.v1` with the 16 leg ids, `p_all16`, `p_ge15`, legs per sport, flagged-sport count (display only) and the cap check.

Post-mortem, after a holdout is released: add `result` and keep a CUSUM of Δ by `hc_flag` state (alarm at −2 SE). This is the only route by which coverage could ever earn a rule. Until then it stays C1.

---

## 7. Pseudocode (reference port `CLA-389_scripts/cla389_coverage_rules.py`, not executed)

```
annotate(leg, flag_hist, ev_cells, slate):
    f = latest(flag_hist, d <= slate)[leg.sport]           # CLA-291 as-of flag with hysteresis
    leg.hc_flag = f; leg.hc_p_shift_logodds = 0; leg.hc_rank_shift = 0; leg.hc_veto = False   # C1
    c = ev_cells.get((leg.sport, leg.cls, band(leg.p_card)), settled_before=slate)
    leg.ev_tier = "MEASURED_NEG" if c.n >= 50 and c.delta <= -2*c.se else ("MEASURED" if c.n >= 50 else "THIN")
    return leg                                              # admission is decided by V0..V9 only

audit_ticket(legs, rung):
    lnm = sum(ln(1/l.ask) for l in legs)
    share = {s: sum(ln(1/l.ask) for l in legs if l.sport == s)/lnm for s in sports(legs)}
    flags = ["CAPACITY_FAIL"] if lnm < LN[rung] else []
    if max(share.values()) > 0.5: flags.append("CONCENTRATED:" + argmax(share))  # C3, display only
    return {ln_m: lnm, hc_ln_share: share, flags: flags, coverage_effect: "NONE"}

dabble16(cands):                                             # C2: no flagged-sport cap
    pick = []
    for c in sorted(cands, key=-p):
        if same_player(pick, c) or games(pick)[c.game] >= 3: continue
        pick.append(c)
        if len(pick) == 16: return pick
    return INSUFFICIENT   # never ship fewer than 16
```

---

## 8. Promotion criteria and multiple-testing ledger

**Versions tested in this brief (count all): 11.**
1. Flag residual, all legs
2. Flag residual by fold
3. Compliant subset
4. Compliant by price band
5. Within-NCAAB
6. Within-NHL
7. Offset walk-forward, all legs
8. Offset walk-forward, compliant
9. Dabble veto
10. Dabble cap of 8
11. Class × flag table

The capacity calculation and the game-line table are descriptive and are not counted. Across CLA-201, CLA-291 and this brief, coverage has now been tested in **at least 20 versions, with no positive result**.

| Item | Status | Bar |
|---|---|---|
| C1 no credit, C2 no cap | Recommended as standing spec | Blaine's yes. These preserve current behaviour |
| C3 capacity disclosure | Display-only audit line | Blaine's yes |
| C4 evidence tiers | Display and research routing | Blaine's yes; tiers never add credit |
| C5 harvester priorities | Research ops | No promotion needed; it does not touch live code |
| Any coverage-based veto, cap or offset | **Rejected.** Do not re-test without a new mechanism | Would need forward date-clustered t ≥ 3.0 on unopened slates, both halves the same sign, ≥ 150 flagged legs, and Blaine's yes |
| `TAIL_NO_BOOST` | Shadow lead, owned by CLA-381/364. Not new evidence here | Forward t ≥ 3.0, ≥ 150 legs, Blaine's yes |

Holdout: Dec 27 and later stays sealed. The untouched holdout is the first forward window Blaine releases.

---

## 9. Limitations

- The flag is almost the same as sport (NHL 31 of 32 dates, NCAAF 32 of 32, NBA/NFL/MLB never). Only the NCAAB within-sport test separates the two, and that test has just 80 unflagged legs.
- Placed anchors are ask − 1c, because no bids are logged. That puts every Δ about 0.5c low against a true mid. It shifts levels, not the flagged-against-unflagged comparisons.
- `panel_plc` has no quote width, so the "compliant" set cannot apply V5 or V7. The pool examples apply all vetoes.
- The Dabble file covers NBA and NHL only and ends Dec 17. Its engine probabilities come from CLA-111's walk-forward.
- Thread scores and existence are as of today's harvest: a small look-ahead in the flag's favour, and the flag still fails.
- The pool capacity figures are one snapshot, before goalie confirmations. Quotes will move.

## 10. What changes nothing today

No code, model, pool, ticket, slip or daemon was touched. The rules above are a spec for the pre-bet audit, the Dabble picker and the research queue. Blaine reviews them before anything changes.
