# CLA-638: Live and sharp-market integration, by series, Dec 26 (tight liquidity)

**Author:** Claude Architect, worker 6. **Written:** Dec 28, 2026, 06:02 to about 06:45 AM PT.
**Reference input:** `research/discovery/all_sport_booster_universe.md` (GB-145), §2 table "By series, Dec 26 (tight liquidity)".
**Earlier briefs on this topic:** CLA-174 (walk-forward), CLA-264 (prototype), CLA-359 (leg rules), CLA-453 (post-mortem), CLA-545 (cross-sport). This brief adds the live layer: sharp-book and Kalshi steam, injury news, quote staleness and in-game state.
**Scope:** NBA, NFL, NHL, NCAAB, NCAAF and MLB only. This is research only. I placed no bets, created no RFQs, edited no production code, restarted no daemons and made no commits. I opened no SQLite database, `-wal`/`-shm` file or parquet file.
**Holdout:** only legs on games that started on or before Dec 26, 2026 (filter `"2026-12-27" > tip[0:10]`). No Dec 27+ result was read.
**Tooling:** every number comes from inline `jq` over JSONL files. This runner refuses `python3`, so the Python in §8 and in `CLA-638_scripts/cla638_live_gate.py` **has not been executed**. Programs, outputs and check values are in `CLA-638_scripts/README.md`.

---

## 1. Summary for Blaine

The GB-145 table lists the market sides that were tight at 5:00 PM PT on Dec 26: ask 80–98c and bid-ask width 5c or less. The question here is how that tight-quote supply should interact with sharp-book steam, injury news and in-game state before a leg goes on a ticket. I tested this on four sets of data:

- 32,368 graded pre-game Kalshi legs from 22 slates (Dec 3–26), each with its full pre-tip quote path from the forward tracker (220,855 quotes);
- 12,653 of those legs joined to DraftKings opening and closing totals;
- 2,420 placed legs, with the placement quote compared against the last pre-tip quote;
- 9,241 in-game Kalshi spread and total quotes from 52 NBA and NHL games (Dec 9–14).

| # | Question | Answer | Key evidence |
|---|---|---|---|
| 1 | Does Kalshi steam carry information that a tight quote misses? | **No. The latest tight mid already holds it.** Re-quote; never fade or follow a move. | Tight legs whose mid fell 2c+ after T−3h: 1,029 legs hit 84.5%. Last mid 86.0 (−1.4 pts, z −1.1); the T−3h mid said 88.1 (−3.6, z −2.6). Rises mirror this: last mid −0.6, T−3h mid +1.8. A walk-forward offset by steam cell made Brier worse (+0.00002, t 0.3). |
| 2 | Does DraftKings game-line steam add anything once the Kalshi quote is tight? | **No.** Keep it as an audit field, not a gate. | NBA props, tight: total moved against the leg, 87.9% vs mid 87.7 (2,388 legs, 57 games); moved for the leg, 87.8 vs 87.7. NCAAB totals, tight: against, −0.9 (z −0.5); for, +0.2. |
| 3 | Is a stale quote (old snapshot) costly by itself? | **Only through steam you have not seen.** Aged tight quotes are calibrated on average, but the moved minority loses 3–4 pts at the old price. Re-quote at placement. | Tight, last quote 2–6 h before tip: 0.0 pts (3,065). Over 6 h: −0.6 (824). The last mid beats the T−3h mid on Brier on moved legs (−0.00085, t −1.3). |
| 4 | Does injury news break tight quotes? | **No measurable effect in this panel**, which is too thin. The timing rule from CLA-114 stands: Kalshi reprices teammates 10–20 min after the ESPN stamp. Wait out that window, then re-quote. | Injury label changed along the path: 145 tight legs (23 games), +1.5 pts vs mid. Projected minutes never changed after news on any leg, so the tracker model cannot react to news. |
| 5 | Did placing early cost us, given steam after placement? | **No.** 86% of placed legs drifted under 2c by the start. Placement mids are calibrated within noise. | 2,420 placed legs: drift-down legs hit 85.6% against a placement mid of 83.7; drift-up legs hit 84.8% against 80.5 (the later quote was closer, Brier 0.147 → 0.124). |
| 6 | Are in-game tight quotes honest? | **At the mid, yes. At the ask, they run about 1.7 pts rich.** The 90–95c band runs −1.9 pts against the mid. Stale tape states lose about 2 pts. | 8,966 tight in-game sides: 89.3% vs mid 90.4 (z −0.6), ask 91.0. Fresh tape −0.1; tape older than 120 s −2.3; score-mismatch flag −2.1. |
| 7 | Is there a live lead? | **One shadow lead each way in NHL, neither significant at the game level.** NHL 95c+ in the first 30 minutes: 7 of 26 games had a miss, against 1.1–4.2 expected. NHL 95c+ after 30 minutes: 0 of 24 games had a miss, against 1.1–5.1 expected. | First observation per rung and time bucket; one week of data. |
| 8 | What did Dec 26 look like through this lens? | **Tight supply was honest (88.7% vs mid 87.9). Moves under-reacted that day.** Pooled over 22 dates they did not, so treat Dec 26 as noise. | Dec 26 drift-down legs: 38 legs hit 76.3% vs last mid 85.1. Drift-up: 92 legs 94.6% vs 87.7. Only 25 of 839 in-band legs were wide. |

What this means for each leg type:

1. **Protected star floors (`*PROT` YES).** The tracker logs no `*PROT` quotes, so the steam layer cannot be tested on them directly. On the standard twins, the re-quoted mid is the probability. Keep the CLA-453 gate (Protected YES 96c+). Re-quote every Protected leg at placement. If the re-quoted mid falls below 96c, switch to another player rather than dropping to a tighter rung.
2. **Right-tail breakouts and NO ceilings.** Steam passes through on every NBA prop series (§3.2). A ceiling whose mid fell 2c+ is priced correctly at the new mid; its T−3h price was 3–5 pts too high. Never test the floor against an earlier pool price.
3. **Independent extreme tail-total and spread boosters.** DraftKings total steam adds nothing to a tight Kalshi total (NCAAB, §3.5). In-game NHL and NBA total and spread rungs are honest at the mid, but the ask overstates them by 1.7 pts (§3.8). Do not add an in-game booster without a fresh tape state, and treat every live leg as UNMODELED (`research/live_game/LIVE_LEG_STATUS.md`).
4. **Dabble 16-leg slips.** Use the latest Kalshi mid as the reference probability. One leg priced at a stale pre-move mid (−3.6 pts) cuts a 16 × 92% slip from 26.3% to 25.3%.
5. **Combo multiplier efficiency (hit rate ÷ ask, per leg).** Pre-game tight 0.989 (ten legs: 0.89 of fair). Pre-game wide 0.970 (ten legs: 0.74). In-game tight 0.981 (ten legs: 0.83). In-game NHL early 95c+ 0.965 (ten legs: 0.70). Tight pre-game legs, re-quoted just before submission, are still the most efficient multiplier source.
6. **Pre-bet and post-mortem auditing.** Log five fields per leg: the T−3h mid, the placement mid and its age, the steam class, and the last pre-tip mid. Their absence is why CLA-453 found 23% of Dec 26 placements unauditable. Shadow schema in §7.

Nothing here earns promotion. No rule reaches forward t ≥ 3.0. The gates in §6 are hygiene rules (re-quote, re-check the floor, wait out the news window). They change which quote is used, never the probability attached to it.

---

## 2. Data and method

### 2.1 Inputs (all read-only)

| Source | Use | Size | Limits |
|---|---|---|---|
| `research/forward_tracker/log.jsonl` | Every pre-tip quote (ask, bid, time, injury label, projected minutes) per leg | 220,855 quotes for starts Dec 3–26 | NBA points/rebounds/assists/threes, NHL points, NCAAB game/spread/total only. No `*PROT`, no NFL, NCAAF or MLB, no NBA or NHL totals or spreads. **No in-game rows:** all 6,154 Dec 26 rows are pre-game. |
| `CLA-264_scripts/panel_cls.jsonl` | Graded result `y`, series, side, quote class at the last pre-tip quote | 32,368 legs, 22 dates | Dec 26 graded from ESPN box scores (round 549), not Kalshi settlement |
| `CLA-113_scripts/games_nba.jsonl`, `games_ncaab.jsonl` | DraftKings opening and closing total per game (ESPN) | 344 NBA and 2,233 NCAAB games | The NBA table ends before mid-December, so only 88 NBA games join. No timestamp on the DK move. |
| `CLA-453_scripts/legs453.jsonl` | Placed legs with placement-time ask, bid and timestamp | 2,614 unique placed legs join to a tracker path | Only tracker-covered series, so no `*PROT` legs |
| `CLA-075_scripts/kq_join.jsonl` | In-game Kalshi spread/total ladder quotes joined to ESPN tape state and final result | 21,921 rung snapshots, 52 games (24 NBA, 28 NHL), Dec 9–14 | One week. No in-game prop quotes. Snapshots of one rung repeat, so first-observation views are reported too. |

**Odds API 5-minute feed.** The Odds API history on disk is zstd parquet, and this runner cannot decode it within the session. CLA-114 also found that the archive has featured lines every 30–60 minutes and props only at the close. Sharp-book steam is therefore measured here as the DraftKings open-to-close total move (ESPN) plus the Kalshi quote path itself. The spec in §6 says exactly how a 5-minute feed should plug in when the parquet reader is available.

### 2.2 Definitions

- **Quote class** (as in CLA-264 and CLA-453): NO_BID (no bid), OUT_OF_BAND (ask under 80c or over 98c), EMPTY_BOOK (bid under 30c), WIDE_BB (width 8c+), WIDE_5_7 (5–7c), TIGHT (4c or less). "In band" means TIGHT, WIDE_5_7 or WIDE_BB. "Wide" means either wide class.
- **Mid:** (ask + bid) / 2 on the leg's side.
- **T−3h quote:** the last tracker quote taken at least 180 minutes before the start. 27,844 of 32,368 legs have one.
- **Steam (Kalshi):** last pre-tip mid minus T−3h mid, in cents. UP2 is +2c or more, DN2 is −2c or less, FLAT is in between.
- **Quote age:** minutes from the last pre-tip quote to the start.
- **Flicker:** a tight quote (width under 5c) followed by a wide one at the next snapshot.
- **DraftKings move against the leg:** (close total − open total), positive when it hurts the leg. A NO Over or a points NO ceiling is hurt by the total going up; a YES side is hurt by it going down. AGAINST means 1.5 points or more against the leg, FOR means 1.5 or more in its favour.
- **gap:** hit rate minus price, in percentage points. **z:** game-clustered. **Brier:** mean squared error; walk-forward differences are date-clustered.

### 2.3 Testing discipline

The pre-game panel is chronological. The walk-forward (§3.9) fits on all dates before each test date, from the sixth date (Dec 8) on. Each brief looks at many cells: this one has about 250 (counted in §9). At that count a 5% family-wise bar is |z| ≥ 3.9. No pre-game cell gets near it.

---

## 3. Results

### 3.1 Kalshi steam by width class (pre-game, all series)

Legs in band at the last pre-tip quote. The "last mid" columns score the latest quote; "T−3h mid" scores the price from about three hours earlier.

| Class at last quote | Steam | Legs | Games | Hit | Ask | Last mid | gap (z) | T−3h mid | gap (z) |
|---|---|---:|---:|---:|---:|---:|---|---:|---|
| Tight | DN2 | 1,029 | 449 | 84.5 | 87.0 | 86.0 | −1.4 (−1.07) | 88.1 | **−3.6 (−2.63)** |
| Tight | FLAT | 13,932 | 876 | 89.1 | 89.8 | 88.9 | +0.3 (0.90) | 88.8 | +0.3 |
| Tight | UP2 | 1,649 | 496 | 86.7 | 88.3 | 87.3 | −0.6 (−0.55) | 84.9 | +1.8 (1.68) |
| Tight | no T−3h quote | 2,645 | 205 | 88.9 | 89.1 | 88.2 | +0.8 (0.99) | | |
| Wide | DN2 | 94 | 69 | 87.2 | 88.5 | 83.2 | +4.1 (1.04) | 86.3 | +0.9 |
| Wide | FLAT | 1,132 | 340 | 89.3 | 91.5 | 87.3 | +2.0 (1.53) | 87.3 | +2.0 |
| Wide | UP2 | 211 | 96 | 82.5 | 91.2 | 86.3 | −3.8 (−1.28) | 81.3 | +1.1 |
| Wide | no T−3h quote | 316 | 131 | 88.6 | 91.6 | 86.6 | +2.0 (1.12) | | |

Moves of 5c or more on tight legs show the same pattern more sharply. UP5 (108 legs): hit 86.1%, last mid 87.5, T−3h mid 80.9. DN5 (31 legs): hit 83.9%, last mid 82.3, T−3h mid 88.4.

Reading:

- **Pass-through is complete on tight quotes.** After a move, the latest mid is calibrated (−1.4 and −0.6, both inside noise). The earlier price is wrong in the direction of the move. This matches CLA-113 (books), CLA-607 (NBA points/assists/threes) and CLA-629 (MLB strikeouts). The rule is to use the latest quote, not to model the move.
- **Wide legs land on the mid, not the ask**, at every steam level (as in CLA-453). Wide FLAT legs hit 89.3% against a 91.5c ask. One cell sits below the mid: wide legs whose price rose (−3.8 pts against the mid and −8.7 against the ask, 211 legs, z −1.3). That is a price that rose without the bid following. It is the one wide-leg cell worth a shadow flag (§6, `L3b`).

### 3.2 Steam by series (tight legs only)

"Moved" is the share of tight legs with |steam| ≥ 2c. Cells with fewer than 30 legs are omitted.

| Series:side | Tight legs | Moved | DN2: n, last-mid gap, T−3h gap | UP2: n, last-mid gap, T−3h gap |
|---|---:|---:|---|---|
| KXNBAPTS:no | 1,282 | 20.5% | 82, −2.7, −5.1 | 181, +1.7, +4.3 |
| KXNBAPTS:yes | 544 | 16.2% | 36, +4.4, +2.4 | 52, −2.9, +0.1 |
| KXNBAREB:no | 1,241 | 18.0% | 37, −1.2, −3.6 | 186, +0.5, +2.9 |
| KXNBAREB:yes | 871 | 13.2% | 52, −0.7, −2.7 | 63, **−6.9 (z −1.23)**, −4.1 |
| KXNBAAST:no | 991 | 16.4% | 47, −2.3, −5.3 | 116, +2.7, +5.3 (z 2.0) |
| KXNBAAST:yes | 505 | 13.7% | 35, −1.4, −3.4 | 34, +2.4, +5.9 |
| KXNBA3PT:no | 1,391 | 12.9% | 59, −1.2, −3.3 | 121, −1.0, +1.2 |
| KXNBA3PT:yes | 533 | 12.4% | n 18 | 48, +4.6, +6.5 |
| KXNHLPTS:no | 1,426 | 9.9% | 92, −0.8, −3.2 | 49, +5.5, +7.5 |
| KXNCAAMBSPREAD:no | 3,038 | 13.0% | 161, −3.0, −4.9 | 235, +0.3, +2.4 |
| KXNCAAMBSPREAD:yes | 463 | 15.6% | 43, +5.5, +3.7 | n 29 |
| KXNCAAMBTOTAL:no | 1,977 | 22.5% | 235, −0.4, −2.5 | 209, −2.5, −0.2 |
| KXNCAAMBTOTAL:yes | 2,151 | 20.9% | 129, −3.4, −5.5 | 321, −2.2, +0.3 |

In every series, the latest mid is within noise after a move (largest |z| 1.5). The T−3h price is stale in the direction of the move in 20 of 24 cells. The four exceptions, where the earlier price was no worse, are:

- points YES and NCAAB spread YES legs that fell;
- rebound YES floors and NCAAB total NO legs that rose. NHL points NO ceilings move least (9.9% of legs), so a NHL ceiling pool goes stale slowest. NCAAB totals move most (21–23%). NCAAB is research only for live tickets.

**By series, the live layer is the same in every series: re-quote and use the new mid.** No series earns its own steam adjustment. That repeats the CLA-174 finding that series is not a reliability unit.

### 3.3 Class changes along the path and legs that entered the band

| T−3h class → last class | Legs | Hit | Ask | Last mid | gap (z) |
|---|---:|---:|---:|---:|---|
| Tight → tight | 14,684 | 88.5 | 89.5 | 88.6 | 0.0 (−0.05) |
| Tight → wide (liquidity pulled) | 278 | 90.6 | 91.1 | 88.3 | +2.4 (1.23) |
| Wide → tight (re-tightened) | 1,376 | 89.7 | 90.3 | 88.9 | +0.7 (0.70) |
| Wide → wide | 1,069 | 88.8 | 91.5 | 86.8 | +1.9 (1.37) |
| Out of band, no bid or empty → tight | 550 | 88.0 | 87.7 | 86.7 | +1.3 (0.97) |
| Out of band, no bid or empty → wide | 90 | **73.3** | 88.9 | 83.0 | **−9.7 (−1.90)** |

- A tight quote that goes wide is not a warning sign. Liquidity pulled before tip did not mark bad legs (+2.4).
- The weak cell is a leg that **arrived in band already wide**: 90 legs at 73.3% against an 88.9c ask. It overlaps the "wide and rising" cell in §3.1. Both describe an ask pushed up without a bid behind it.
- **Band entry by steam.** 1,160 in-band legs had a T−3h mid under 80c. They hit 79.2% against a last mid of 79.2: calibrated, but **below an 80% floor**. Their asks were 80c+. A floor applied to the ask admits them; a floor applied to the mid does not. Tight rose-in legs: 930 at 78.8% (mid 79.9). This is the CLA-453 F2 point, seen through steam: test the floor on the mid.
- **Flicker.** Tight legs whose quote went wide at least once along the way (2,705 legs, 641 games) hit 87.3% against an 88.0 mid (−0.7, z −1.0). Legs with no flicker were +0.3. A flicker does not justify a veto.

### 3.4 Quote age by width class

| Class | Last quote before start | Legs | Games | Hit | Last mid | gap (z) |
|---|---|---:|---:|---:|---:|---|
| Tight | 30 min or less | 3,268 | 158 | 87.6 | 88.2 | −0.6 (−0.91) |
| Tight | 30–120 min | 12,098 | 850 | 88.8 | 88.4 | +0.5 (1.38) |
| Tight | 2–6 h | 3,065 | 649 | 89.0 | 88.9 | 0.0 (0.07) |
| Tight | over 6 h | 824 | 340 | 89.0 | 89.6 | −0.6 (−0.57) |
| Wide | 30 min or less | 282 | 56 | 84.8 | 86.4 | −1.6 (−0.65) |
| Wide | 30–120 min | 811 | 303 | 90.3 | 87.5 | +2.7 (1.97) |
| Wide | 2–6 h | 105 | 74 | 88.6 | 88.2 | +0.4 |
| Wide | over 6 h | 555 | 93 | 87.0 | 85.8 | +1.2 |

On average, an old tight quote is not a worse forecast. CLA-607 found −2 to −3.5 pts on stale NBA points quotes, a narrower slice. Here the average hides the moved minority: the 15% of legs that move lose 3–4 pts at their old price. A pool snapshot is fine for ranking legs, but the floor test and the ticket probability must come from the quote read at submission. The sign of the staleness effect differs across briefs: NBA negative here and in CLA-607, MLB K legs positive in CLA-629. That is a reason to treat age as a re-quote trigger and never as a probability shift.

### 3.5 DraftKings game-line steam

DraftKings total move against the leg (close minus open, ±1.5 pts), scored at the last Kalshi mid:

| Sport | Class | DK move | Legs | Games | Hit | Last mid | gap (z) |
|---|---|---|---:|---:|---:|---:|---|
| NBA props | Tight | AGAINST | 2,388 | 57 | 87.9 | 87.7 | +0.2 (0.31) |
| NBA props | Tight | FLAT | 2,572 | 31 | 87.8 | 87.8 | +0.1 |
| NBA props | Tight | FOR | 2,336 | 57 | 87.8 | 87.7 | 0.0 |
| NBA props | Wide | AGAINST | 97 | 29 | 88.7 | 82.6 | +6.0 (1.57) |
| NBA props | Wide | FOR | 105 | 30 | 86.7 | 83.8 | +2.9 |
| NCAAB totals (KXNCAAMBTOTAL) | Tight | AGAINST | 1,200 | 336 | 86.9 | 87.8 | −0.9 (−0.50) |
| NCAAB | Tight | FLAT | 1,952 | 310 | 89.1 | 88.5 | +0.6 |
| NCAAB | Tight | FOR | 1,134 | 337 | 88.9 | 88.7 | +0.2 |
| NCAAB | Wide | AGAINST | 271 | 143 | 86.7 | 87.9 | −1.2 |
| NCAAB | Wide | FOR | 196 | 94 | 91.3 | 87.4 | +3.9 (1.25) |

The last Kalshi mid absorbs the sharp-book total move in both sports and both classes. For NBA props this repeats CLA-113, where a game-line move did not predict prop legs. For NCAAB totals it shows the Kalshi ladder follows DraftKings into the start. CLA-623 found that NCAAB totals absorb about 24% of the whistle signal. **No DK-steam gate.** Log the DK move as an audit field. If the Kalshi quote was taken before a DK move of 1.5+ points against the leg, that is a re-quote trigger (§6, `L2b`), not a veto.

### 3.6 Injury news and minutes re-projection

- On the path, the tracker's injury label changed on 157 in-band non-NCAAB legs. Tight: 145 legs from 23 games, 89.0% against an 87.5 mid (+1.5, z 0.7). Wide: 12 legs. The sample is too thin to say anything.
- **Projected minutes never changed along any path** (`proj_min` first equals last on every in-band NBA and NHL leg). The production model does not re-project minutes after news. CLA-114 found the same. A floor whose model probability was fixed before an Out stamp is stale even when the Kalshi quote has moved.
- Timing evidence carried forward from CLA-114 (NBA, Dec 3–26):
  - After a 20+ minute player goes Out, teammates' Kalshi mids are flat for 0–10 minutes after the ESPN stamp and fully moved by 10–20 minutes.
  - Our archive sees the item a median of 21 minutes after the stamp (p90 55).
  - The pre-news mid and the post-news mid score the same on teammate legs once re-quoted.

  The live gate (§6, `L4`) therefore holds legs on the affected team for 20 minutes after an Out or Doubtful stamp, then re-quotes them. It never shifts their probability.

### 3.7 Placed legs: drift after placement

2,420 unique placed legs from Dec 3–26 that were placed before the start and are on a tracker path. 194 legs placed after the start are excluded.

| Drift from placement to last pre-tip quote | Legs | Games | Hit | Placement mid | gap | Last mid | gap | Brier place → last |
|---|---:|---:|---:|---:|---|---:|---|---|
| DN2 | 111 | 68 | 85.6 | 83.7 | +1.9 | 81.2 | +4.4 | 0.1270 → 0.1288 |
| FLAT | 2,085 | 290 | 86.8 | 86.2 | +0.6 | 86.2 | +0.5 | 0.1098 → 0.1097 |
| UP2 | 224 | 95 | 84.8 | 80.5 | +4.3 | 86.6 | −1.8 | 0.1469 → 0.1236 |

| Placement lead time | Legs | Mean abs drift (c) | Moved 2c+ | Hit | Placement mid | gap (z) |
|---|---:|---:|---:|---:|---:|---|
| Over 6 h | 274 | 1.3 | 73 | 85.0 | 81.9 | +3.1 (1.26) |
| 2–6 h | 1,021 | 0.8 | 163 | 83.9 | 85.2 | −1.2 (−0.97) |
| 30–120 min | 860 | 0.9 | 63 | 89.2 | 87.0 | +2.1 (1.60) |
| Under 30 min | 265 | 2.8 | 36 | 89.4 | 86.0 | +3.4 (1.09) |

- **Early placement did not lose to later steam.** 86% of placed legs moved under 2c before the start. In both directions the placed legs hit at or above their placement mid. This supports the standing preference for early pre-game tickets placed after the injury check.
- Where the price rose after placement, the later quote was the better forecast (Brier 0.147 → 0.124). Those legs had been bought cheap: hit 84.8% against an 80.5 placement mid.
- On tight placed legs the move after placement is small and harmless: DN2 76 legs, placement mid 87.1, hit 85.5. The non-tight placed legs carry the large errors. Flat non-tight legs (269) hit 71.4% against a 74.4 mid, which is the CLA-453 out-of-band and wide problem, not a steam effect.

### 3.8 In-game state (NBA and NHL spread and total ladders, Dec 9–14)

All 9,241 in-game sides with ask 80–98c:

| Class | Sides | Games | Hit | Ask | Mid | gap vs mid (z) | Brier |
|---|---:|---:|---:|---:|---:|---|---:|
| Tight | 8,966 | 52 | 89.3 | 91.0 | 90.4 | −1.1 (−0.61) | 0.0921 |
| Wide 5–7c | 168 | 36 | 92.3 | 90.9 | 88.0 | +4.2 (1.33) | 0.0714 |
| Wide 8c+ | 105 | 29 | 87.6 | 91.1 | 83.5 | +4.1 (1.17) | 0.1058 |
| Tight, first observation per rung side | 1,674 | 52 | 87.2 | 88.5 | 87.8 | −0.5 (−0.40) | 0.1089 |

Tight sides by series, band and tape state:

| Cut | Sides | Games | Hit | Mid | gap (z) |
|---|---:|---:|---:|---:|---|
| NBA spread | 3,513 | 24 | 88.6 | 90.3 | −1.7 (−0.58) |
| NBA total | 3,360 | 24 | 89.3 | 90.3 | −0.9 (−0.32) |
| NHL spread | 994 | 28 | 91.2 | 90.5 | +0.7 (0.26) |
| NHL total | 1,099 | 28 | 89.4 | 90.8 | −1.4 (−0.46) |
| Mid 80–90 | 3,786 | 52 | 83.1 | 84.8 | −1.6 (−0.69) |
| Mid 90–95 | 2,670 | 52 | 90.7 | 92.6 | −1.9 (−0.88) |
| Mid 95+ | 2,510 | 52 | 97.0 | 96.5 | +0.5 (0.53) |
| Tape fresh (last play under 120 s, no mismatch) | 4,647 | 52 | 90.3 | 90.4 | −0.1 (−0.06) |
| Tape last play over 120 s old | 2,479 | 47 | 88.1 | 90.4 | −2.3 (−0.90) |
| Tape score-mismatch flag | 1,840 | 23 | 88.2 | 90.3 | −2.1 (−0.95) |

95c+ tight legs, first observation per rung side and time bucket, at the game level:

| League, game phase | Legs | Games | Missed legs | Expected (independent) | Games with a miss | Expected games with a miss (nested to independent) |
|---|---:|---:|---:|---:|---:|---|
| NBA, first half | 423 | 24 | 13 | 16.2 | 5 | 1.2 to 11.7 |
| NBA, second half | 529 | 19 | 15 | 19.0 | 5 | 1.0 to 11.7 |
| NHL, first 30 min | 129 | 26 | 8 | 4.6 | **7** | 1.1 to 4.2 |
| NHL, last 30 min | 167 | 24 | 0 | 5.8 | **0** | 1.1 to 5.1 |

Reading:

- **In-game, the width rule reverses.** Pre-game wide legs are overpriced at the ask. In-game wide legs hit above their mid and close to their ask (92.3% against 90.9c). Makers widen in-game because the state is moving, not because the side is weak. In-game, width is not a veto. The cost of an in-game leg is the ask premium on tight quotes: about 1.7 pts, roughly a 0.981 multiplier efficiency per leg.
- **Tape staleness matters more than quote width.** With a fresh tape row, the tight mid is exact (−0.1). With a last play over 2 minutes old, or the score-mismatch flag set, it runs −2.1 to −2.3. That is the CLA-124 stale-score trap seen in prices: a quote built on a state the feed has not caught up with. This is the one in-game gate that is clearly supportable (§6, `L5`). The z is only −0.9, so it is a hygiene rule, not an edge.
- **NHL by game phase (shadow only).**
  - Extreme rungs in the first 30 minutes ran rich: 7 of 26 games had a miss, against an expected 1.1 to 4.2.
  - Extreme rungs after 30 minutes ran safe: no misses in 24 games.

  Rung outcomes are nested within a game, and the "expected games with a miss" range spans full nesting to independence. Neither cell is decisive: P(0 games | 1.06) = 0.35, and P(7 or more | 4.2) ≈ 0.13. This is one week of data. It agrees with CLA-124, where NHL "largest blown lead" fails about 1 in 40 and the tables call for late-game slack. It is a forward-test candidate, not a rule.

### 3.9 Walk-forward

17 test dates (Dec 8–26), 13,511 in-band legs with a T−3h quote. Cells are sport × T/W × steam class, shrunk with n/(n + 200).

| Comparison | Mean Brier change | Date-clustered t | Verdict |
|---|---:|---:|---|
| Steam-cell offset vs plain last mid | +0.00002 | 0.30 | **Reject** (no shift rule) |
| Last mid vs T−3h mid, all legs | −0.00015 | −1.36 | Re-quote helps; small |
| Last mid vs T−3h mid, moved legs only (2,092) | −0.00085 | −1.32 | Re-quote helps on moved legs |

Final shrunk cell offsets run from −1.6 to +2.1 pts and have no consistent sign by steam direction. Examples: NBA tight DN2 −1.2, NCAAB tight UP2 −1.6, NHL tight FLAT +2.1 on 1,288 legs. There is no momentum or reversal to trade.

### 3.10 The Dec 26 slate

Tracker slate: 1,265 legs from 19 games (8 NBA, 11 NHL), 839 of them in band. Shadow rows are in `shadow_cla638_dec26.jsonl`.

| Cut | Legs | Games | Hit | Ask | Last mid | gap (z) |
|---|---:|---:|---:|---:|---:|---|
| All in band | 839 | 19 | 88.7 | 88.9 | 87.9 | +0.8 (0.72) |
| Steam DN2 | 38 | 10 | 76.3 | 85.9 | 85.1 | −8.7 (−1.16); T−3h mid 87.4 |
| Steam FLAT | 675 | 19 | 88.3 | 88.9 | 88.0 | +0.3 |
| Steam UP2 | 92 | 10 | 94.6 | 88.9 | 87.7 | +6.9 (2.33); T−3h mid 85.4 |
| No T−3h quote | 34 | 8 | 94.1 | 90.5 | 88.3 | +5.8 |
| Last quote 30 min or less before start | 119 | 2 | 84.0 | 88.2 | 87.2 | −3.1 |
| Last quote over 30 min (median 53 min) | 720 | 19 | 89.4 | 89.0 | 88.0 | +1.4 |
| Wide | 25 | | | | | 25 of 839 in band; 6 carry action PRICE_AT_MID (4 hit), the other 19 rank under REQUOTE |

By series on Dec 26, every series was at least 92% tight among in-band legs. KXNHLPTS:no was 179 of 180. The by-series gaps run from −2.9 (KXNBAPTS:no, 110 legs) to +4.4 (KXNBA3PT:no, 129 legs), all with |z| under 1.7. On Dec 26 the moves under-reacted in both directions. Across the 21 earlier slates they did not (§3.1, §3.9), so a one-slate momentum rule would be fitting noise. Placed legs on Dec 26 show the same tilt: drift-down 8 legs at 75.0%, drift-up 25 legs at 92.0%. CLA-453 established that Dec 26's ticket losses came from ticket length and Protected YES under 96c, not from liquidity. This brief adds that they did not come from steam either.

---

## 4. Impact by leg type

| Leg type | What the live layer should do | Evidence | Status |
|---|---|---|---|
| Protected star floors (`*PROT` YES) | Re-quote at submission. Gate on the re-quoted mid ≥ 96c (CLA-453 F4). If it fails and the safer rung of that player is capped, **switch player**. | Standard twins pass steam through fully (§3.2). `*PROT` mid equals standard mid (CLA-303). No `*PROT` quote path is on disk. | Gate exists; the re-quote step is new hygiene |
| Right-tail breakouts / NO ceilings | Use the latest mid. After a 20+ minute teammate Out, hold 20 minutes, then re-quote (`L4`). | DN2 ceilings' T−3h price 3–5 pts rich; latest mid calibrated (§3.2). | Hygiene |
| Independent tail-total / spread boosters | Pre-game: tight Kalshi quote, latest mid; DK move is audit-only. In-game: only with a fresh tape state; price at mid, not ask. | §3.5 null; §3.8 stale tape −2.2 pts, ask +1.7 pts rich | Hygiene; live legs stay UNMODELED |
| Dabble 16 legs | Reference probability = latest Kalshi mid for the same market; exactly 16 legs. For NHL, finalize after goalie confirmation around 2:30 PM PT, then re-read mids. | One stale DN2 leg: 26.3% → 25.3% slip probability at 16 × 92% | Hygiene |
| Combo multiplier efficiency | Prefer pre-game tight legs re-quoted within 2 minutes of submission. Avoid in-game boosters (efficiency 0.981 per leg tight; NHL early 95c+ 0.965). | §1 point 5 | Advice |
| Pre-bet / post-mortem audit | Log the T−3h mid, the placement mid and its age, steam class, DK move, the last pre-tip mid, and the tape age for any live leg. | CLA-453 found 23% of Dec 26 placements unauditable | Spec (§7) |

---

## 5. Timing: what happens when

All times relative to the scheduled start (T), Pacific Time.

| Window | Action | Staleness checks |
|---|---|---|
| T−6h to T−3h | Pool build (`prewarm_pool.py --loop --interval-min 15`). Record each candidate's mid as `mid_t3h`. | Pool row older than 30 min → re-read before ranking |
| T−3h to T−90m | Injury checks. For any Out/Doubtful stamp on a 20+ minute player, mark that team's legs `NEWS_HOLD` until stamp + 20 min. | ESPN stamp vs our archive time (median lag 21 min). Use the earlier stamp. |
| T−90m to T−10m | **Placement window.** Re-read the order book for every leg within 2 minutes of submission. Recompute `steam_c = mid_now − mid_t3h`. Test the probability floor on `p_leg = min(model_p, mid_now)`. | Quote age at submission ≤ 2 min. DK total moved 1.5+ against the leg since the pool quote → re-read (already done). |
| T−10m to T | Place only legs already approved. Do not chase new supply: tracker quotes within 30 minutes of the start were not better (§3.4). | |
| In play | No live legs unless Blaine asks. If he does: tight or wide in-game quote, priced at mid; tape row fresh (last play under 120 s, no mismatch flag); no NHL extreme rung in the first 30 minutes (shadow). | Tape age, mismatch flag, and agreement between the Kalshi ladder and the tape score (CLA-124 trap) |

The Odds API 5-minute feed, once readable, slots into the T−90m to T−10m window as one input: for each game in a ticket, the latest sharp-book total and spread with `book_last_update`. Its only job in this design is the `L2b` re-quote trigger. Section 3.5 shows the Kalshi tight mid already contains the closing DraftKings move, so the feed should never shift a probability.

---

## 6. Gate specification (shadow)

### 6.1 Feature definitions

| Feature | Definition |
|---|---|
| `mid_now` | (ask + bid)/2 on the leg's side from the order-book read at submission; equals ask if no bid |
| `width_c` | round((ask − bid) × 100) at submission |
| `quote_class` | CLA-264 classifier (§2.2) on the submission quote |
| `quote_age_s` | seconds between the order-book read and the order submission |
| `mid_t3h` | the last pool mid at least 180 minutes before the start; null if none |
| `steam_c` | round((mid_now − mid_t3h) × 100); class UP2 (≥ 2), DN2 (≤ −2), FLAT |
| `band_entry` | ROSE_IN if mid_t3h < 0.80, FELL_IN if mid_t3h > 0.98, else WAS_IN |
| `arrived_wide` | T−3h class not in band and submission class wide |
| `dk_move_against` | (latest sharp total − total at pool time) × (+1 for NO-over and points NO ceilings, −1 for YES-over and YES floors) |
| `news_hold_until` | latest Out/Doubtful stamp on the leg's team (20+ min player) plus 20 minutes |
| `tape_age_s`, `tape_mismatch` | live legs only: last-play age and the score-mismatch flag from the ESPN state row |
| `live_phase` | live legs only: NHL first 30 minutes = EARLY; else LATER |

### 6.2 Rules (version `cla638-v1`, shadow only)

| ID | Condition | Action | Basis |
|---|---|---|---|
| L0 | quote_class in NO_BID, EMPTY_BOOK, OUT_OF_BAND; or sport NCAAB on a live ticket | BLOCK | CLA-453 F1; standing order |
| L1 | quote_age_s > 120 | REQUOTE, then re-evaluate | §3.4, §3.9 |
| L2 | steam_c is UP2 or DN2 | RECHECK_FLOOR on `min(model_p, mid_now)`; no probability shift | §3.1, §3.9 (offset t 0.3) |
| L2b | abs(dk_move_against) ≥ 1.5 since pool time | REQUOTE | §3.5 |
| L3 | quote_class wide, pre-game | PRICE_AT_MID (p_leg uses mid_now) | §3.1; CLA-453 |
| L3b | pre-game wide and (steam UP2 or arrived_wide) | SHADOW_WARN (log; candidate veto) | §3.1 (−3.8, z −1.3); §3.3 (−9.7, z −1.9) |
| L4 | now < news_hold_until | HOLD, then REQUOTE | CLA-114 |
| L5 | live leg and (tape_age_s > 120 or tape_mismatch) | BLOCK | §3.8 (−2.2 pts) |
| L5b | live leg, NHL, live_phase EARLY, mid_now ≥ 0.95 | SHADOW_WARN | §3.8 (7 of 26 games) |
| L6 | `*PROT` YES and mid_now < 0.96 | BLOCK → switch player (never a tighter rung) | CLA-453 F4; standing order |

The ticket probability is the product of `p_leg = min(model_p, mid_now)` over legs. With Protected Picks this means the exact one-miss Poisson-binomial over the same `p_leg`.

### 6.3 Pseudocode

```python
def live_sharp_gate(leg, book, pool, news, tape, now, model_p):
    q = book.read(leg.ticker, leg.side)                 # fresh read
    if now - q.ts > 120:
        q = book.read(leg.ticker, leg.side)             # L1
    cls = classify(q.ask, q.bid)                        # CLA-264 classifier
    if cls in ("NO_BID", "EMPTY_BOOK", "OUT_OF_BAND") or leg.sport == "ncaab":
        return BLOCK("L0")
    if news.hold_until(leg.team) > now:
        return HOLD("L4", until=news.hold_until(leg.team))
    mid = (q.ask + q.bid) / 2
    p_leg = min(model_p, mid) if model_p is not None else mid
    flags = []
    m3 = pool.mid_t3h(leg)
    steam = None if m3 is None else round((mid - m3) * 100)
    if steam is not None and abs(steam) >= 2:
        flags.append("L2_RECHECK_FLOOR")
    if pool.dk_move_against(leg, now) is not None and abs(pool.dk_move_against(leg, now)) >= 1.5:
        flags.append("L2b_REQUOTED")
    wide = cls in ("WIDE_5_7", "WIDE_BB")
    if wide and not leg.live:
        flags.append("L3_PRICE_AT_MID")
        if (steam is not None and steam >= 2) or pool.class_t3h(leg) not in BAND:
            flags.append("L3b_SHADOW_WARN")
    if leg.live:
        if tape.age_s(leg.game) > 120 or tape.mismatch(leg.game):
            return BLOCK("L5")
        if leg.sport == "nhl" and tape.nhl_elapsed_s(leg.game) < 1800 and mid >= 0.95:
            flags.append("L5b_SHADOW_WARN")
    if leg.is_prot_yes and mid < 0.96:
        return BLOCK("L6_SWITCH_PLAYER")
    return PASS(p_leg=p_leg, flags=flags, quote=q, steam=steam, cls=cls)
```

The unexecuted port, with these functions and a JSONL shadow writer, is `CLA-638_scripts/cla638_live_gate.py`.

---

## 7. Shadow-output schema (`cla638.series_live_sharp.v1`)

One JSON row per candidate leg per evaluation. Written by the shadow writer only, never read by the placer.

| Field | Type | Meaning |
|---|---|---|
| `schema` | string | `cla638.series_live_sharp.v1` |
| `slate_date` | date | Pacific date of the start |
| `leg` | string | `TICKER:side` |
| `series`, `side`, `sport`, `game`, `espn_game` | string | identifiers |
| `ask`, `bid`, `mid` | number | submission (or snapshot) quote |
| `width_c` | int | cents |
| `quote_class` | enum | NO_BID, EMPTY_BOOK, OUT_OF_BAND, WIDE_BB, WIDE_5_7, TIGHT |
| `quote_age_min` | number | minutes from the quote to the start (backtest); seconds to submission in live use (`quote_age_s`) |
| `mid_t3h`, `quote_age_t3h_min` | number or null | pool reference quote |
| `steam_c`, `steam_class` | int, enum | UP2, DN2, FLAT, NO_T3H_QUOTE |
| `band_entry` | enum | ROSE_IN, FELL_IN, WAS_IN, UNKNOWN |
| `width_flickers` | int | tight-to-wide transitions on the path |
| `injury_first`, `injury_last` | string | tracker injury labels |
| `dk_move_against` | number or null | live use only |
| `tape_age_s`, `tape_mismatch`, `live_phase` | live legs only | |
| `flags` | array | F1_NO_TWO_SIDED, OUT_OF_BAND, L1_REQUOTE_AGE, L2_STEAM_RECHECK_FLOOR, L3_WIDE_PRICE_AT_MID, L4_NEWS_RECHECK, NCAAB_RESEARCH_ONLY, and the live flags |
| `p_use` | number | probability the ticket math should use |
| `action` | enum | OK, REQUOTE, PRICE_AT_MID, HOLD, BLOCK |
| `y` | 0/1 | backtest files only; filled by the grader after settlement |

The Dec 26 file has 1,265 rows. In the backtest file, `L1_REQUOTE_AGE` fires on any tracker quote older than 30 minutes (720 of 839 in-band legs). That reflects the tracker's cadence and does not count against the leg. In live use the threshold is 120 seconds at submission.

---

## 8. Promotion criteria

Every rule is shadow-only until Blaine sees it and says yes. Hygiene rules (L0, L1, L2, L2b, L4, L6) change which quote is read, not any probability. They can be proposed directly for Blaine's review. Rules that would veto or shift legs need forward evidence:

| Rule | Promotion test (forward, new slates only) | Kill test |
|---|---|---|
| L3b (wide and rising or arrived wide, pre-game) | ≥ 150 flagged legs on ≥ 8 new slates; flagged legs hit below their mid with game-clustered t ≤ −3.0; removing them raises ticket P(clean) at equal multiple on a replay | Flagged legs within 1 pt of mid after 150 legs |
| L5 (stale tape, live) | ≥ 30 new games and ≥ 150 first-observation live legs; stale-tape legs below mid with t ≤ −3.0 | Stale and fresh within 1 pt |
| L5b (NHL early 95c+, live) | ≥ 30 new games; games with a miss above the nested-to-independent expected range with p < 0.01 | Games with a miss inside the expected range after 30 games |
| NHL late 95c+ live lead (would add boosters) | ≥ 30 new games and ≥ 150 first-observation legs; Brier beats mid with t ≥ 3.0; at most 1 game with a miss per 30; Blaine sign-off and a registered rule in `LIVE_LEG_STATUS.md` | Any 2 games with a miss in the first 30 |
| Any steam-cell offset | Forward Brier vs latest mid t ≥ 3.0 on ≥ 3,000 legs and ≥ 10 slates | Already failed walk-forward (t 0.3); do not re-open without a new mechanism |

Each forward test is logged in the multiple-testing ledger, and one untouched holdout slate is kept back before any promotion.

---

## 9. Multiple-testing count, limits and what is untested

**Looks.** About 250 cells across p1–p10: about 26 in-game width cells, 60 pre-game steam, age and news cells, 45 series cells, 24 DraftKings cells, 3 walk-forward comparisons, 32 in-game time or band cells, 20 Dec 26 cells and 30 placed-drift cells. Add this to the live/sharp family in the ledger. No pre-game cell passes |z| ≥ 3.9. The in-game NHL 95c+ late cell has a leg-clustered z of 4.5, but it fails the game-level test (§3.8).

**Limits.**

1. The tracker covers NBA props, NHL points and NCAAB only. NFL, NCAAF and MLB legs, NBA and NHL totals and spreads, and every `*PROT` series have no quote path on disk. The rules for them rest on pass-through found elsewhere: CLA-113 for book totals and CLA-629 for MLB strikeouts.
2. Kalshi steam is measured from tracker snapshots (cadence about 30–60 minutes). Moves between snapshots are invisible. A 5-minute book feed was not readable (zstd parquet).
3. The DraftKings move has no timestamp, so "move after our quote" cannot be separated from "move before it".
4. The in-game file is one week (Dec 9–14) and has no prop quotes.
5. Dec 26 is graded from ESPN box scores, not Kalshi settlement. Displayed size is not recorded anywhere, so the GB-145 "5 contracts" part of the tight rule is still untested.
6. Placed legs are a selected sample (the engine chose them).

**Reproduction.** `CLA-638_scripts/README.md` lists every program on one line, with its input and output files.
