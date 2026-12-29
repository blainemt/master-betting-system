# CLA-291: Implementation Prototype: Harvest coverage

**Author:** Claude Architect (Worker 2) · **Date:** 2026-12-27 (all times PT) · **Status:** research / spec / prototype only. No bets, RFQs, production edits, database access, daemon restarts, commits or web requests. $0 at risk.

## Verdict

**The harvest-coverage audit now exists as a working pipeline. It is a research-planning and post-mortem tool. It changes no leg probability, no ranking and no ticket, and the walk-forward replay of its own flag confirms it should not.**

1. **What the topic is.** "Harvest coverage" is the heading of a status table in `research/discovery/reddit_alpha/catalog.md`: one row per subreddit with thread count, threads scoring 12 or more ("high-signal"), and threads whose comments were captured. The validation brief on the same heading (CLA-201) rejected coverage as a leg feature and specified an audit. This brief builds that audit and tests what it emits.
2. **What ran.** Seven stages ran as single-line `jq` programs over the refreshed harvest (5,294 threads, generated 06:33 on Dec 27) and the settled-leg extracts. Their outputs are saved beside this report. A Python port and a unittest file are written to match them. **Python is refused in this runner, so the port and its tests have not been executed.** Section 8 says exactly which code ran.
3. **What it writes.** Three shadow files (per sport, per sport × leg class, and a ranked reading backlog) plus a leg-annotation contract for the parlay builder, the Dabble 16-leg builder and the pre-bet audit. Every row carries `p_shift_logodds = 0`, `rank_shift = 0`, `veto = false`.
4. **Walk-forward result for the emitted flag** (a sport is "flagged" on a date when the audit, using only earlier threads and earlier settled legs, marks it under-covered or uncovered):

| Panel (anchor) | Test legs · dates · games | Flagged: legs · hit · anchor · gap (SE by game) | Unflagged: legs · hit · anchor · gap (SE) | Flagged − unflagged (SE) | Brier: anchor → with flag offset (difference, SE by game) |
|---|---|---|---|---|---|
| Placed Kalshi legs, ask ≥ 0.90 | 2,773 · 30 · 432 | 600 · 92.17% · 92.49% · −0.32 (1.19) | 2,173 · 92.27% · 93.07% · −0.80 (0.66) | +0.48 (1.36) | 0.07109 → 0.07117 (+0.00008, 0.00009) |
| Tracked Kalshi legs, mid ≥ 0.90, Dec 8–25 | 6,131 · 15 · 600 | 3,685 · 94.44% · 94.17% · +0.27 (0.50) | 2,446 · 93.13% · 93.22% · −0.08 (0.53) | +0.35 (0.72) | 0.05653 → 0.05655 (+0.00002, 0.00003) |
| Dec 26 holdout, mid ≥ 0.90 | 330 · 1 · 19 | 77 · 98.70% · 92.97% | 253 · 93.28% · 93.14% | one date | 0.05166 → 0.05164 (−0.00002, 0.00002) |
| December ticket ledger, all asks | 4,626 contracts · 25 · 349 | 1,314 · 83.87% · 85.02% · −1.16 (1.23) | 3,312 · 87.17% · 87.57% · −0.40 (0.80) | −0.76 (1.47) | not fitted |

   Legs in flagged sports are not priced worse than legs in well-covered sports in any panel, and an offset fitted to the flag makes Brier worse or leaves it unchanged. This reproduces CLA-201 with the audit's own as-of logic in place of a fixed tier.
5. **Four things the prototype found that the validation brief could not:**
   - **The harvester is feeding the wrong sport.** The second harvest pass (Dec 27, 06:19–06:33) added 192 threads and 20 high-signal threads. All 192 went to r/Sabermetrics (MLB, out of season, no placed legs). NHL, NCAAB, NCAAF, NFL and NBA received none, and no comments were fetched.
   - **Reading cannot close the gap.** The unread high-signal backlog is 221 threads, but only 6 belong to the flagged sports (NCAAB 2, NHL 4, NCAAF 0). NHL, NCAAB and NCAAF hold 2.3% of core high-signal threads against 25.0% of placed 0.90+ misses and $99.45 of the $396.77 lost on December tickets. The remedy is new search queries and sources. CLA-201's stop rule ("300 further threads read in the under-covered sports") cannot be reached as the harvester is configured.
   - **The flag as specified flips on noise.** Over 32 run dates the NHL flag turned off for one day (Nov 21) because its ratio moved from 0.2478 to 0.2522 against a 0.25 threshold. A hysteresis band removes the flip (section 3.5).
   - **Where the money went, by cell.** NBA NO ceilings $108.39, NBA standard YES floors $79.18, NHL NO ceilings $52.42, NBA protected floors $45.75, NFL protected floors $33.91, NCAAB tail totals $25.94: 87.1% of the $396.77. Two cells sit about two standard errors under their ask: NBA protected floors (−5.3 points) and NCAAB tail totals (−7.4 points). Neither is a coverage effect (section 6).
6. **Recommendation.** Adopt the audit as research tooling once the Python self-test reproduces the jq outputs (section 9.1). Change the harvester's pull order and queries as listed in section 4.6. Keep coverage out of every leg decision. Nothing here goes near live tickets, Dabble slips or model code without Blaine's explicit yes.

---

## 0. Scope, rules, tags and limits

**Scope.** NBA, NFL, NHL, NCAAB, NCAAF and MLB only. The harvest also holds soccer, tennis and MMA threads; they are ignored by every stage and a leg from any other sport gets an `OUT_OF_SCOPE_SPORT` lint.

**Standing rules carried through.** Protected Picks stays enabled on every Kalshi parlay and `*PROT` stays mandatory on every YES player prop. Dabble slips are exactly 16 legs. If a safer ceiling rung is at its exposure cap, switch to a different player; never drop to a tighter rung. True hit probability and calibration rank above quote EV. Stakes are in dollars. The prototype touches none of these: it adds annotations and removes or reorders nothing. No result for a game on or after Dec 27 was opened.

**Tags.** [M] measured in this run from files on disk. [R] taken from an earlier report or its saved extract. [D] arithmetic on other numbers. [H] my judgment.

**Terms.**
- *High-signal thread*: `alpha_score` ≥ 12, the harvester's own cut (top 8% of threads).
- *Anchor*: the price a leg is scored against (Kalshi ask for placed legs, mid for tracked legs).
- *Gap*: hit rate minus mean anchor, in percentage points. Negative means the legs hit less often than priced.
- *Flagged sport*: `UNDER_COVERED` or `NO_COVERAGE` as of the leg's date (section 3.5).
- *Brier*: mean squared error of a probability against the 0/1 result; lower is better.

**Tools.** `python3 -c` is refused in this runner; DuckDB and `jq -f` have been refused all day. Every number below comes from single-line `jq` programs pasted inline. No SQLite database or parquet file was opened.

**Limits that matter.**
- Thread dates are used as-of, but which threads exist in the file and their scores are as of the Dec 27 harvest. This is a small look-ahead in favour of the feature, and the feature still fails.
- 1,570 threads (29.7%) have no date. They count in snapshot totals and are excluded from every as-of count.
- The placed-leg extract ends Dec 25, so the "window" for the Dec 27 run is Oct 28–Dec 25 in practice. Dollar attribution covers Dec 1–25 only (the ticket ledger's range).
- The tracked panel has three sports (NBA, NCAAB, NHL) and the Dabble file two (NBA, NHL), so "flagged against unflagged" is always a comparison of specific sports. Coverage cannot be separated from sport with six sports.
- Thresholds in section 3.5 marked "new" were chosen after seeing the flag history. They are not pre-registered.

---

## 1. What was built

```
posts.jsonl ──► B thread tags ──┐
     │                          ├─► C shadow cells (sport × leg class) ──► annotate_leg / ticket / Dabble slip
     ├──► A sport audit ◄── placed legs (ask ≥ 0.90) + ticket ledger
     │         │
     │         ├─► E reading backlog (ranked)          state.json ──┘ (threads already attempted)
     │         └─► F snapshot diff (where the last pull went)
     └──► D as-of flag history ──► walk-forward flag replay (placed, tracked, Dec 26) ──► scorer
                                   G ticket-ledger replay
```

| Stage | Program | Inputs | Output (rows) | Ran |
|---|---|---|---|---|
| A | `stage_a_sport_audit.jq` | `posts.jsonl`, placed panel, ticket ledger | `stage_a_sport_20261227.json` (6 sports) | jq [M] |
| B | `stage_b_thread_tags.jq` | `posts.jsonl` | `stage_b_thread_tags.jsonl` (3,122 threads that map to a core sport; 2,520 dated) | jq [M] |
| C | `stage_c_shadow_cells.jq` | B, placed panel, ticket ledger | `shadow_cells_20261227.jsonl` (36 = 6 sports × 6 leg classes) | jq [M] |
| D | `stage_d_flag_history.jq`, `stage_d_wf_flag_placed.jq`, `stage_d_wf_flag_tracked.jq`, two scorers | `posts.jsonl`, placed and tracked panels, Dec 26 extract | `stage_d_flag_history.jsonl` (192 = 32 dates × 6), `stage_d_wf_plc.jsonl` (2,773), `stage_d_wf_trk.jsonl` (6,461) | jq [M] |
| E | `stage_e_read_next.jq` | B, placed panel, `state.json` | `read_next_20261227.jsonl` (221) | jq [M] |
| F | `stage_f_snapshot_diff.jq` | previous snapshot, `posts.jsonl` | printed; `prev_snapshot_20261226.json` holds the baseline | jq [M] |
| G | `stage_g_ledger_replay.jq` | `posts.jsonl`, placed panel, ticket ledger | `out_stage_g_ledger.jsonl` | jq [M] |
| Port | `cla291_harvest_coverage.py`, `test_cla291_harvest_coverage.py` | same files; `fixtures/` | same schemas | **not executed** |

All files are under `research/claude_architect/reports/CLA-291_scripts/`.

---

## 2. Data

| File | Rows | Use | Tag |
|---|---|---|---|
| `research/discovery/reddit_alpha/posts.jsonl` | 5,294 threads, 400 subreddits | Coverage counts, tags, backlog | [M] |
| `research/discovery/reddit_alpha/state.json` | 2 harvest runs, 40 threads with a comment fetch attempted | Backlog, pull history | [M] |
| `research/discovery/reddit_alpha/catalog.md` | 400-row "Harvest coverage" table | Parity target for the recount | [M] |
| `reports/CLA-103_scripts/panel_plc.jsonl` | 7,676 placed contracts, Oct 21–Dec 25 (2,998 asked ≥ 0.90) | Exposure, misses, walk-forward test | [R] extract, [M] tests |
| `reports/CLA-103_scripts/panel_trk.jsonl` | 25,712 tracked Kalshi legs, Dec 3–25 | Walk-forward test at the mid | [R] extract, [M] tests |
| `reports/CLA-173_scripts/dec26.jsonl` | 1,265 legs, Dec 26 | Single-date holdout | [R] extract, [M] test |
| `research/loss_autopsy/legs_all.jsonl` | 224 tickets, 8,440 ticket-legs (48 void), Dec 1–25 | Dollars, ticket replay | [M] |
| `reports/CLA-111_scripts/wf_legs.jsonl` | 487 graded Dabble legs with an engine probability | Dabble check | [R] extract, [M] test |
| CLA-201 report and scripts | | Baseline values, previous snapshot | [R] |

**Parity check of the recount [M].** Thread count, high-signal count and comment count recomputed per subreddit from `posts.jsonl` equal the catalog table on all 400 rows (sums 5,294 / 434 / 61).

---

## 3. Feature definitions

### 3.1 Sport tag with fixes

```
retag(thread) = "ncaaf"   if subreddit = CFBAnalysis
                "nhl"     if subreddit in {hockeygoalies, collegehockey}
                "mlb"     if subreddit = mlb
                "betting" if subreddit in {EVbetting, ParlayAPI}
                thread.sport otherwise                      # the harvester's own tag
```

These six subreddits are tagged `other` by the harvester (CLA-201, section 3.3 [R]). The fix is applied inside the prototype; the harvester is not edited. Effect: NHL 179 → 185 threads and 3 → 4 high-signal; NCAAF 78 → 80; MLB +5 threads [M].

### 3.2 Thread tags (stage B)

A thread whose `retag` is a core sport belongs to that sport. A thread the harvester tags soccer, tennis or mma maps to no sport, whatever its text says. Any other thread (generic betting, prediction-market, multi-sport subreddits) is assigned to every core sport its lower-cased title plus body mentions:

```
nba   \bnba\b                      nhl    \bnhl\b|hockey
nfl   \bnfl\b                      mlb    \bmlb\b|baseball
ncaab college basketball|ncaab|\bcbb\b|march madness|kenpom
ncaaf college football|\bcfb\b|ncaaf
```

Market-family groups, from the same text:

```
prop       rebound|assist|three-point|3-point|three point|threes|\b3pt|\b3pm|points prop|player points|
           player prop|\bprops?\b|\bppg\b|strikeout|shots on goal|\bsog\b|rushing yards|receiving yards|
           passing yards|points per game
total      over/under|over under|\bo/u\b|totals|game total|total points|total goals|total runs
spread     spread|\bats\b|point differential|margin of victory|handicap|puck line|run line
moneyline  moneyline|money line|win probability|win prob|\belo\b
```

Sport-level counts (3.4) use the subreddit tag only, so they reconcile with the catalog. Cell-level counts (3.6) use the keyword mapping, so a generic betting thread about college basketball totals counts for the NCAAB total cell.

### 3.3 Leg classes

One mapping per source, same six classes:

| Class | Placed panel (`fam`, `sd`, `prot`) | Kalshi series and side (ledger, live legs) | Thread family group |
|---|---|---|---|
| `tail_total` | `fam` contains TOTAL (game, team, half, quarter) | series contains TOTAL | total |
| `spread` | `fam` contains SPREAD | series contains SPREAD | spread |
| `moneyline` | `fam` is GAME or 1H | series ends GAME or ML | moneyline |
| `prot_floor` | YES and `prot` | YES and series ends PROT | prop |
| `std_floor` | YES, not `prot` | YES, any other prop series | prop |
| `no_ceiling` | NO on a prop | NO on a prop series | prop |

The tracked panel has no `*PROT` marker, so its YES props are reported as `yes_floor`. Sport comes from the series prefix: KXNBA, KXNFL, KXNHL, KXNCAAMB, KXNCAAF, KXMLB; anything else is out of scope.

### 3.4 Sport-level fields (stage A), run date T

```
threads          threads with retag = s
dated            of those, with a created_date
hi               threads with alpha_score >= 12
hi_asof          hi with created_date < T          (undated excluded)
hi_cm            hi with at least one captured comment
unread_hi        hi - hi_cm
primary          the sport's analytics subreddit: NBAanalytics, NFLstatheads, HockeyAnalytics,
                 CollegeBasketball, CFBAnalysis, Sabermetrics
latest_dated     max created_date < T in the primary subreddit
staleness_days   T - latest_dated                  (null if the primary has no dated thread)
in_season        month-day test: nba Oct 20-Jun 20, nhl Oct 5-Jun 25, nfl Sep 5-Feb 15,
                 ncaab Nov 1-Apr 8, ncaaf Aug 25-Jan 20, mlb Mar 25-Nov 2
window           [T - 60 days, T)
placed_90        placed contracts in window with 0.90 <= ask < 1
miss_90          of those, missed
hit_90, ask_90   hit rate and mean ask of those
usd_lost         over losing tickets in window with a missed leg:
                 |ticket_pnl| * (missed legs in s) / (missed legs in ticket)
cov_share        hi / sum of hi over the six sports
miss_share       miss_90 / sum of miss_90
cer              cov_share / miss_share            (coverage-to-exposure ratio; null if miss_share = 0)
```

Void legs are dropped. Tickets with a positive result are excluded from dollars because the ledger records cash-outs as wins [R].

### 3.5 Flags

| Flag | Rule | Source | Action it routes to |
|---|---|---|---|
| `UNDER_COVERED` | `miss_share >= 0.05` and `cer < 0.25` | CLA-201 | New search queries and sources for the sport |
| `NO_COVERAGE` | `hi = 0` and `placed_90 > 0` | CLA-201 | Same |
| `STALE` | in season and (`staleness_days > 60` or no dated thread in the primary subreddit) | CLA-201 | Re-pull the primary subreddit |
| `UNREAD` | `unread_hi >= 20` | CLA-201 | Fetch comments in backlog order |
| `IDLE` | `placed_90 = 0` and out of season | CLA-201 | Lowest pull priority |
| `MISALLOCATED_PULL` | an `IDLE` sport took at least half of the new core-sport threads since the previous snapshot while a flagged sport received none | new [H] | Reorder the harvester's subreddit list |
| `CELL_NO_THREADS` (cell level) | the cell has placed legs and no high-signal thread for its sport and family group | new [H] | Add queries for that market family |

**Hysteresis (new, proposed) [H].** The raw `UNDER_COVERED` rule is what the jq stages and the walk-forward replay use. For weekly use the port adds an option: once set, the flag stays while `miss_share >= 0.04` and `cer < 0.35`. Section 4.5 shows why.

### 3.6 Cell fields (stage C), cell = sport × leg class

```
fam_threads_asof   dated threads before T mapped to (sport, family group of the class)
fam_hi_asof        of those, alpha_score >= 12
fam_unread_hi      of those, no captured comment
placed_90, miss_90, games, hit_90, ask_90     as in 3.4, restricted to the class
gap_pp             100 * mean(hit - ask)
gap_se_game_pp     standard error of gap_pp clustered by game
usd_lost           dollar attribution restricted to the class
sp_* fields        the sport row repeated (threads, hi, unread_hi, staleness, shares, cer, flags)
cell_flags         CELL_NO_THREADS
p_shift_logodds    0      rank_shift 0      veto false      use "ANNOTATION_ONLY"
```

The three prop classes of a sport share one thread count, because a thread about player props does not say which side of which rung it concerns.

### 3.7 Reading backlog (stage E)

```
candidates   threads with a core-sport tag, alpha_score >= 12, no captured comment
w(s)         min(10, miss_share(s) / max(cov_share(s), 0.01))       # inverse of cer, capped
pri          alpha_score * w(s)
attempted    thread id is in state.json comments_done (a fetch was tried and returned nothing)
order        attempted last, then pri descending, alpha_score descending, id
```

An out-of-season sport with no placed legs has `w = 0` and sorts last.

### 3.8 Snapshot diff (stage F)

Per sport, threads, high-signal threads and comment-bearing threads now minus the same counts in the previous audit row (by the harvester's own tag). Feeds `MISALLOCATED_PULL`.

---

## 4. Prototype output on real data (run date 2026-12-27) [M]

### 4.1 Sport rows

| Sport | Threads | High-signal | With comments | Unread | Latest dated thread, primary subreddit | Days stale | Placed 0.90+ · misses | Hit / ask | $ lost | Coverage share | Miss share | Ratio | Flags |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| NBA | 938 | 81 | 12 | 69 | 2026-12-26, r/NBAanalytics | 1 | 2,050 · 156 | 92.39% / 93.02% | $241.75 | 31.5% | 68.4% | 0.46 | UNREAD |
| NFL | 304 | 22 | 1 | 21 | 2026-05-05, r/NFLstatheads | 236 | 228 · 15 | 93.42% / 93.84% | $55.57 | 8.6% | 6.6% | 1.30 | STALE, UNREAD |
| NHL | 185 | 4 | 0 | 4 | 2022-08-15, r/HockeyAnalytics | 1,595 | 399 · 27 | 93.23% / 92.60% | $62.39 | 1.6% | 11.8% | 0.13 | UNDER_COVERED, STALE |
| NCAAB | 107 | 2 | 0 | 2 | 2026-12-23, r/CollegeBasketball | 4 | 276 · 25 | 90.94% / 92.54% | $37.06 | 0.8% | 11.0% | 0.07 | UNDER_COVERED |
| NCAAF | 80 | 0 | 0 | 0 | none dated, r/CFBAnalysis | — | 30 · 5 | 83.33% / 91.67% | $0 | 0% | 2.2% | 0 | NO_COVERAGE, STALE |
| MLB | 1,204 | 148 | 23 | 125 | 2026-12-25, r/Sabermetrics | 2 | 0 · 0 | — | $0 | 57.6% | 0% | — | UNREAD, IDLE, MISALLOCATED_PULL |
| **Six sports** | **2,818** | **257** | **36** | **221** | | | **2,983 · 228** | | **$396.77** | | | | |

- The six sports are 53.2% of all threads and 59.2% of the 434 high-signal threads [D].
- MLB and NBA hold 229 of the 257 core high-signal threads (89.1%). NHL, NCAAB and NCAAF hold 6 (2.3%) against 57 of 228 misses (25.0%) and $99.45 of $396.77 (25.1%) [D].
- The dollar total reconciles to the cent with CLA-201 ($396.77) [R].
- `MISALLOCATED_PULL` comes from the stage F diff (4.4). The jq stage A prints the other flags; the port joins the two.

### 4.2 Cell rows (cells with at least 8 placed legs)

| Sport | Leg class | Threads · high-signal · unread (family) | Placed 0.90+ · misses · games | Hit | Ask | Gap (SE by game) | $ lost |
|---|---|---|---|---|---|---|---|
| NBA | `no_ceiling` | 179 · 61 · 49 | 1,064 · 73 · 123 | 93.14% | 93.14% | −0.01 (0.88) | $108.39 |
| NBA | `std_floor` | 179 · 61 · 49 | 625 · 47 · 162 | 92.48% | 92.83% | −0.35 (1.11) | $79.18 |
| NBA | `prot_floor` | 179 · 61 · 49 | 250 · 30 · 33 | 88.00% | 93.26% | **−5.26 (2.38)** | $45.75 |
| NBA | `tail_total` | 35 · 17 · 16 | 89 · 5 · 50 | 94.38% | 92.48% | +1.90 (2.80) | $3.05 |
| NBA | `spread` | 41 · 23 · 19 | 21 · 1 · 14 | 95.24% | 92.38% | +2.86 (5.03) | $3.98 |
| NFL | `no_ceiling` | 29 · 12 · 9 | 189 · 11 · 31 | 94.18% | 93.91% | +0.27 (1.81) | $17.89 |
| NFL | `prot_floor` | 29 · 12 · 9 | 14 · 3 · 4 | 78.57% | 93.07% | −14.50 (12.64) | $33.91 |
| NFL | `std_floor` | 29 · 12 · 9 | 15 · 1 · 9 | 93.33% | 94.00% | −0.67 (6.97) | $1.40 |
| NFL | `tail_total` | 9 · 8 · 6 | 8 · 0 · 7 | 100% | 94.25% | +5.75 (no misses) | $0 |
| NHL | `no_ceiling` | 12 · 7 · 6 | 354 · 24 · 60 | 93.22% | 92.54% | +0.68 (1.58) | $52.42 |
| NHL | `tail_total` | 3 · 2 · 2 | 27 · 2 · 27 | 92.59% | 92.74% | −0.15 (5.13) | $2.04 |
| NHL | `spread` | 6 · 3 · 3 | 13 · 1 · 13 | 92.31% | 92.85% | −0.54 (7.73) | $3.31 |
| NCAAB | `tail_total` | 5 · 3 · 3 | 133 · 20 · 98 | 84.96% | 92.39% | **−7.43 (3.45)** | $25.94 |
| NCAAB | `spread` | 3 · 2 · 2 | 120 · 4 · 101 | 96.67% | 92.70% | +3.97 (1.66) | $9.19 |
| NCAAB | `moneyline` | 0 · 0 · 0 | 23 · 1 · 23 | 95.65% | 92.52% | +3.13 (4.40) | $1.92 |
| NCAAF | `tail_total` | 3 · 2 · 2 | 22 · 2 · 15 | 90.91% | 92.09% | −1.18 (5.38) | $0 |
| NCAAF | `spread` | 7 · 3 · 3 | 8 · 3 · 8 | 62.50% | 90.50% | −28.00 (18.45) | $0 |

- 22 of the 36 cells have placed legs or attributed dollars. The file sums to 2,983 legs, 228 misses and $396.76 (one cent of rounding).
- The only cell with placed legs and no high-signal thread is NCAAB moneyline (`CELL_NO_THREADS`), and it hit above its ask.
- Cell counts for a thin sport can exceed its sport-level count (NCAAB total: 3 high-signal threads against 2 for the sport) because generic betting threads that mention the sport are mapped in (3.2).
- Read the gap column as a post-mortem record. A table of cells picked from back-test results has no forward value: CLA-200 found picked cells regress fully on later dates [R]. Three of about fifteen usable cells are near two standard errors (NBA protected floors z −2.2, NCAAB tail totals z −2.2, NCAAB spreads z +2.4) [D].

### 4.3 Reading backlog

| Sport | Unread high-signal | Already attempted | Weight `w` | Ranks |
|---|---|---|---|---|
| NCAAB | 2 | 0 | 10 (raw 14.1, capped) | 1–2 |
| NHL | 4 | 0 | 7.609 | 3–6 |
| NBA | 69 | 3 | 2.171 | 7–72, then 3 attempted |
| NFL | 21 | 0 | 0.769 | 73–93 |
| MLB | 125 | 7 | 0 | 94–211, then 7 attempted |
| NCAAF | 0 | — | — | nothing to read |
| **All** | **221** | **10** | | |

Top of the file: `at9z9r` and `1y1f1pb` (r/CollegeBasketball, scores 13.5 and 13.3), `kudv4b`, `1xhloz6`, `1w888xs` (r/fantasyhockey, 14.6–17.5), `1ytk271` (r/hockeygoalies, 16.6, dated Dec 25), then r/NBAanalytics from `1qibq6c` (21.1).

The backlog for the three flagged sports is six threads, none scoring above 17.5. In CLA-201, threads scoring 12 to 25 without comments were used by later work 6.1% of the time [R], so six such threads are expected to yield about 0.4 usable items [D]. Fetching their comments costs six calls and should be done; it will not change the picture.

### 4.4 Where the last harvest pass went

| Sport | New threads | New high-signal | New comment captures |
|---|---|---|---|
| MLB | 192 | 20 | 0 |
| NBA, NFL, NHL, NCAAB, NCAAF | 0 | 0 | 0 |

Baseline: the Dec 26 18:19 snapshot (5,102 threads, 414 high-signal) [R]. The Dec 27 pass made 13 archive calls; the log shows 2 throttled and 6 answered with a server error (three for r/Sabermetrics, one for r/BaseballAnalytics, two for r/fantasybaseball) before the source was paused (`harvest.log`, `state.json`) [M]. It added to r/Sabermetrics only (683 → 875 threads, 123 → 143 high-signal). The harvester walks its `SUBREDDITS` map in insertion order (`harvest_reddit_alpha.py:60-75`, `:711`), and the first three entries are the baseball subreddits, so a pass that is cut short spends everything on an idle sport. `MISALLOCATED_PULL` fires for MLB.

### 4.5 Flag history and stability

The audit was replayed as of each of 32 run dates (the 30 placed-panel dates from Nov 9, plus Dec 26 and Dec 27), each time using only threads dated earlier and placed legs settled earlier.

| Sport | Dates flagged (of 32) | State changes | High-signal as-of (range) | Misses in window (range) | Ratio `cer` (range) |
|---|---|---|---|---|---|
| NBA | 0 | 0 | 69–81 | 9–156 | 0.40–0.57 |
| NFL | 0 | 0 | 21–22 | 1–15 | 0.44–2.30 |
| MLB | 0 | 0 | 135–147 | 0 | — |
| NHL | 31 (`UNDER_COVERED`) | 2 | 3–4 | 2–27 | 0.08–0.25 |
| NCAAB | 16 (`UNDER_COVERED`, from Dec 3) | 1 | 1–2 | 0–25 | 0.04–0.51 |
| NCAAF | 32 (`NO_COVERAGE`) | 0 | 0 | 3–5 | 0 |

- NHL dropped out on Nov 21 only: ratio 0.2478 on Nov 20, 0.2522 on Nov 21, 0.1717 on Nov 22. Its own counts did not change between Nov 20 and 21 (3 threads, 2 misses of 44 legs); one more miss in another sport lowered its miss share from 2 of 38 to 2 of 39.
- NCAAB entered on Dec 3, when its misses in the window went from 1 of 22 legs to 4 of 62.
- With the hysteresis band of 3.5, NHL is flagged on all 32 dates and NCAAB is unchanged: one entry per sport and no exit.
- NBA never comes within 0.15 of the 0.25 threshold. A threshold of 0.5 would flag it on 19 of the 32 dates; the choice of 0.25 is what separates "NBA is half-covered" from "NHL and NCAAB are barely covered" [H].
- The snapshot row of 4.1 counts all high-signal threads (257) and the replay counts dated ones (256 on Dec 27), so the same ratio differs in the fourth decimal between the two (NHL 0.1314 and 0.1319).

### 4.6 What the audit says to do (research tooling only, proposed, not made)

1. **Reorder the pull.** Walk subreddits in descending `w` (flagged and in-season sports first) and skip `IDLE` sports when a pass has fewer than 20 calls left. Today that order is NCAAB, NHL, NCAAF, NBA, NFL, MLB.
2. **Search, do not just read.** For `UNDER_COVERED` and `NO_COVERAGE` sports the action is new queries: NHL goalie confirmation and backup starts, empty-net timing, power-play units; NCAAB totals, tempo and late-game fouling; NCAAF totals, weather and bowl opt-outs. Any new subreddit name must be checked to exist before it is added; none is asserted here.
3. **Fetch the six comments** for backlog ranks 1–6, then continue down the NBA and NFL ranks as allowance permits.
4. **Re-pull the stale primaries** (r/NFLstatheads, 236 days; r/HockeyAnalytics, 1,595 days) through the listing source that worked on Dec 26.
5. **Apply the six tag fixes** of 3.1 in the harvester's `SUBREDDITS` map.
6. **Stop generating briefs from status headings.** `auto_replenish.py:51-55` makes a validation brief and a prototype brief from every heading of `reddit_alpha/catalog.md` (line 118). The four list headings of this catalog have now produced eight briefs: CLA-201 to CLA-204 (completed) and CLA-291 to CLA-294 (running today) [M]. A skip list for table-only headings was proposed in CLA-201; this brief is the second spent on the same table.

---

## 5. Walk-forward replay of the emitted flag [M]

### 5.1 Design

For each test date t, using only information dated before t:

```
flag(s, t)   UNDER_COVERED(s, t) or NO_COVERAGE(s, t), raw rules of 3.5, with
             hi counted over dated threads before t and misses over placed 0.90+ legs in [t-60d, t)
x            the leg's anchor (ask or mid), clipped to [0.005, 0.995]
shift(G)     the one-parameter log-odds shift d that makes sum(sigmoid(logodds(x) + d)) equal the hits
             on training legs of group G (legs dated before t), 8 Newton steps
p_pool       sigmoid(logodds(x) + shift(all training legs))
p_flag       sigmoid(logodds(x) + shift(flagged sports))   for a leg in a flagged sport
             sigmoid(logodds(x) + shift(unflagged sports)) otherwise
             (a group with fewer than 50 training legs takes the pooled shift)
```

Hypothesis: thin coverage marks a market that is priced less well, so `p_flag` should beat the raw anchor and the pooled shift, and flagged legs should show a more negative gap. Test dates are the 11th placed-panel date onward (Nov 9–Dec 25) and the 6th tracked date onward (Dec 8–25). Standard errors are clustered by game, with the date-clustered value beside it where both exist.

This differs from CLA-201's test in two ways: the flag is recomputed for every date from that date's own exposure, and NFL (which CLA-201 fitted as its own tier) sits with NBA in the unflagged group.

### 5.2 Placed legs, ask as anchor (ask ≥ 0.90; 2,773 test legs, 30 dates, 432 games)

| Group | Legs · dates · games | Hit | Ask | Gap (SE by date · by game) | Brier: ask · pooled · flag | Flag − ask (SE by date · by game) |
|---|---|---|---|---|---|---|
| All | 2,773 · 30 · 432 | 92.25% | 92.95% | −0.70 (0.51 · 0.58) | 0.07109 · 0.07110 · 0.07117 | +0.00008 (0.00006 · 0.00009) |
| Flagged | 600 · 15 · 189 | 92.17% | 92.49% | −0.32 (1.01 · 1.19) | 0.07242 · 0.07247 · 0.07256 | +0.00014 (0.00013 · 0.00017) |
| Unflagged | 2,173 · 27 · 243 | 92.27% | 93.07% | −0.80 (0.53 · 0.66) | 0.07072 · 0.07072 · 0.07078 | +0.00007 (0.00008 · 0.00010) |

Flagged legs: NHL 369, NCAAB 214, NCAAF 17. The flag set was {NCAAF} on one date, {NHL, NCAAF} on 15 and {NHL, NCAAB, NCAAF} on 14.

By leg class:

| Class | Legs · games | Hit | Ask | Gap (SE by game) | Brier: ask → flag (difference, SE by game) |
|---|---|---|---|---|---|
| `prot_floor` (all unflagged) | 264 · 37 | 87.50% | 93.25% | −5.75 (2.33) | 0.11072 → 0.11062 (−0.00010, 0.00015) |
| `std_floor` | 521 · 136 | 92.32% | 92.75% | −0.43 (1.18) | 0.07033 → 0.07048 (+0.00014, 0.00021) |
| `no_ceiling`, flagged (NHL) | 332 · 51 | 93.37% | 92.49% | +0.88 (1.66) | 0.06237 → 0.06263 (+0.00026, 0.00024) |
| `no_ceiling`, unflagged | 1,257 · 157 | 93.24% | 93.23% | +0.01 (0.80) | 0.06254 → 0.06260 (+0.00006, 0.00012) |
| `tail_total`, flagged | 128 · 106 | 86.72% | 92.21% | −5.49 (3.36) | 0.11838 → 0.11885 (+0.00048, 0.00039) |
| `tail_total`, unflagged | 92 · 55 | 90.22% | 92.64% | −2.42 (3.35) | 0.08748 → 0.08840 (+0.00092, 0.00098) |
| `spread`, flagged | 125 · 106 | 94.40% | 92.54% | +1.86 (2.07) | 0.05340 → 0.05298 (−0.00042, 0.00034) |
| `spread`, unflagged | 34 · 27 | 97.06% | 92.37% | +4.69 (3.05) | 0.03204 → 0.03048 (−0.00156, 0.00025) |
| `moneyline` | 20 · 20 | 95.00% | 93.15% | +1.85 (5.03) | 0.04838 → 0.04712 (−0.00125, 0.00065) |

Reliability by ask band:

| Ask band | Flagged: legs · hit · ask · after offset | Unflagged: legs · hit · ask · after offset |
|---|---|---|
| 0.90–0.92 | 205 · 93.7% · 90.5% · 89.9% | 635 · 89.6% · 90.5% · 91.2% |
| 0.92–0.94 | 213 · 89.2% · 92.6% · 92.3% | 694 · 91.4% · 92.5% · 93.0% |
| 0.94–0.96 | 145 · 93.8% · 94.3% · 94.1% | 505 · 93.9% · 94.3% · 94.8% |
| 0.96–0.98 | 36 · 94.4% · 96.2% · 96.2% | 224 · 95.5% · 96.5% · 96.8% |
| 0.98+ | 1 leg | 115 · 99.1% · 98.4% · 98.4% |

- Flagged legs hit 0.32 points under their ask and unflagged legs 0.80 under. The difference is +0.48 with SE 1.36 [D]: no sign that flagged sports are priced worse.
- The offset moves probabilities the wrong way in the bands that hold most legs: it lowers the flagged 0.90–0.92 band, which hit above its ask, and raises the unflagged 0.90–0.92 band, which hit below it. Fitted shifts ranged from −0.27 to +0.09 log-odds for the flagged group and −0.10 to +0.36 for the unflagged group; the extremes are early folds with few training legs.
- Spreads are the one class the offset helps (all spreads −0.00067, SE 0.00027 by game, 0.00033 by date). They hit 2.5 points above the ask, so any upward shift helps. The tracked panel shows the opposite sign on 1,983 spread legs (5.3), so this is not a stable effect.
- Tail totals miss their ask by 4.2 points in both groups (flagged −5.49, unflagged −2.42; difference −3.07, SE 4.74 [D]). The flag does not separate them.

### 5.3 Tracked legs, mid as anchor (mid ≥ 0.90; 6,131 test legs, Dec 8–25, 15 dates, 600 games)

| Group | Legs · dates · games | Hit | Mid | Gap (SE by date · by game) | Brier: mid · pooled · flag | Flag − mid (SE by date · by game) |
|---|---|---|---|---|---|---|
| All | 6,131 · 15 · 600 | 93.92% | 93.79% | +0.13 (0.17 · 0.37) | 0.05653 · 0.05654 · 0.05655 | +0.00002 (0.00002 · 0.00003) |
| Flagged (NCAAB, NHL) | 3,685 · 14 · 514 | 94.44% | 94.17% | +0.27 (0.40 · 0.50) | 0.05176 · 0.05178 · 0.05178 | +0.00002 (0.00002 · 0.00004) |
| Unflagged (NBA) | 2,446 · 12 · 86 | 93.13% | 93.22% | −0.08 (0.48 · 0.53) | 0.06371 · 0.06370 · 0.06374 | +0.00003 (0.00003 · 0.00004) |

| Class | Legs · games | Hit | Mid | Gap (SE by game) | Flag − mid (SE by game) |
|---|---|---|---|---|---|
| `yes_floor`, unflagged (NBA) | 584 · 86 | 91.61% | 92.49% | −0.88 (1.23) | −0.00004 (0.00007) |
| `no_ceiling`, unflagged (NBA) | 1,862 · 86 | 93.61% | 93.44% | +0.17 (0.64) | +0.00005 (0.00005) |
| `no_ceiling`, flagged (NHL) | 234 · 56 | 93.16% | 92.14% | +1.02 (2.11) | −0.00004 (0.00022) |
| `tail_total`, flagged | 1,377 · 425 | 92.38% | 92.91% | −0.53 (1.00) | −0.00005 (0.00008) |
| `spread`, flagged | 1,983 · 443 | 95.87% | 95.22% | +0.64 (0.57) | +0.00007 (0.00003) |
| `moneyline`, flagged | 91 · 91 | 97.80% | 95.58% | +2.22 (1.54) | +0.00016 (0.00005) |

| Mid band | Flagged: legs · hit · mid | Unflagged: legs · hit · mid |
|---|---|---|
| 0.90–0.92 | 901 · 90.8% · 90.8% | 819 · 91.8% · 90.9% |
| 0.92–0.94 | 815 · 93.4% · 92.8% | 699 · 91.9% · 92.8% |
| 0.94–0.96 | 684 · 93.9% · 94.7% | 537 · 94.6% · 94.8% |
| 0.96–0.98 | 1,005 · 97.9% · 96.8% | 366 · 95.9% · 96.6% |
| 0.98+ | 280 · 98.2% · 98.2% | 25 · 100% · 98.1% |

- The flag set was {NHL, NCAAB, NCAAF} on every test date, so the flagged group is exactly CLA-201's thin tier. Leg count and all three Brier values equal CLA-201's (6,131; 0.05653, 0.05654, 0.05655) [R]: the prototype's as-of logic reproduces the validated result.
- Flagged minus unflagged gap: +0.35 points, SE 0.72 by game [D]. The market is calibrated in the thin sports.
- Flagged tail totals at the mid are 0.53 points under (SE 1.00) on 1,377 legs. The placed NCAAB tail totals in 4.2 are 7.4 under their ask on 133. The market's totals are fine; the ones we selected were not. That is a selection effect in our own picks, which the price anchor (`min(cal_p, mid)`) addresses [R], and the difference between the two figures is itself only about 1.6 standard errors [D].

### 5.4 Dec 26 holdout (one date; mid ≥ 0.90 and quote narrower than 5c; 330 legs, 19 games)

| Group | Legs · games | Hit | Mid | Brier: mid · pooled · flag | Flag − mid (SE by game) |
|---|---|---|---|---|---|
| All | 330 · 19 | 94.55% | 93.10% | 0.05166 · 0.05165 · 0.05164 | −0.00002 (0.00002) |
| Flagged (NHL NO ceilings) | 77 · 11 | 98.70% | 92.97% | 0.01605 · 0.01602 · 0.01596 | −0.00009 (0.00003) |
| Unflagged (NBA) | 253 · 8 | 93.28% | 93.14% | 0.06249 · 0.06249 · 0.06250 | 0.00000 (0.00002) |

The flagged NHL legs went 76 of 77. That is one slate; games on one date share a date-level shock that game clustering does not capture, and the same class was +1.0 (SE 2.1) over Dec 8–25. The shifts applied were +0.012 log-odds (flagged) and −0.008 (unflagged), under a tenth of a point of probability at 93%. Values equal CLA-201's holdout [R].

### 5.5 December ticket ledger (224 tickets, Dec 1–25, all asks)

Each ticket-leg was annotated with the flag as of its slate date ({NHL, NCAAF} on Dec 1–2, plus NCAAB from Dec 3).

| | Tickets | Ticket-legs | Missed ticket-legs |
|---|---|---|---|
| All | 224 | 8,392 | 1,203 |
| In a flagged sport | 128 tickets hold at least one | 2,897 (34.5%) | 435 (36.2%) |

Unique contracts with a stored ask (4,626 of 4,813), clustered by event:

| Group | Contracts · events | Hit | Ask | Gap (SE) | Brier of the ask |
|---|---|---|---|---|---|
| All | 4,626 · 349 | 86.23% | 86.85% | −0.62 (0.67) | 0.11270 |
| Unflagged | 3,312 · 128 | 87.17% | 87.57% | −0.40 (0.80) | 0.10687 |
| Flagged | 1,314 · 221 | 83.87% | 85.02% | −1.16 (1.23) | 0.12742 |
| Unflagged, ask ≥ 0.90 | 1,559 · 123 | 91.60% | 92.79% | −1.19 (0.81) | 0.07634 |
| Flagged, ask ≥ 0.90 | 484 · 149 | 91.74% | 92.57% | −0.83 (1.40) | 0.07618 |
| `prot_floor` (all unflagged) | 512 · 31 | 83.01% | 88.29% | −5.28 (2.47) | 0.13773 |
| `tail_total`, flagged | 317 · 172 | 81.39% | 84.93% | −3.54 (3.00) | 0.14493 |
| `tail_total`, unflagged | 206 · 57 | 87.86% | 87.36% | +0.50 (3.59) | 0.09949 |
| `spread`, flagged | 273 · 171 | 83.88% | 86.07% | −2.18 (2.25) | 0.12650 |
| `no_ceiling`, flagged | 649 · 49 | 85.67% | 85.88% | −0.21 (1.87) | 0.11564 |
| `no_ceiling`, unflagged | 1,695 · 95 | 89.62% | 88.80% | +0.82 (0.88) | 0.08970 |
| `std_floor`, unflagged | 759 · 93 | 84.85% | 85.14% | −0.29 (1.42) | 0.12183 |

- Flagged legs carry 34.5% of ticket-legs and 36.2% of misses. They miss more often (16.1% of unique contracts against 12.8%) because they are priced as riskier: their mean ask is 85.0% against 87.6% [D]. Against the ask the difference is −0.76 points, SE 1.47 [D].
- At ask ≥ 0.90 the two groups are within 0.4 points of each other.
- This ledger overlaps the placed panel of 5.2 (the same December contracts), so it is a second view, not independent evidence.

### 5.6 Dabble legs (graded engine legs, Nov 3–Dec 25)

NHL is flagged on 31 of the 32 replayed run dates and NBA on none, so the split below is by league.

| League | Legs · dates · events | Hit | Engine probability | Gap (SE by event) | Brier | Claimed ≥ 0.80: legs · hit · claimed · gap (SE) | Claimed ≥ 0.90: legs · hit · claimed |
|---|---|---|---|---|---|---|---|
| NBA (unflagged) | 215 · 18 · 90 | 68.37% | 65.78% | +2.59 (2.89) | 0.20403 | 46 · 91.30% · 88.26% · +3.05 (3.97) | 17 · 94.12% · 90.99% |
| NHL (flagged) | 272 · 22 · 122 | 72.06% | 72.18% | −0.12 (2.98) | 0.18652 | 53 · 90.57% · 87.75% · +2.82 (3.83) | 30 · 100% · 91.98% |

At a claimed 0.80 or more the two leagues differ by 0.2 points (SE 5.5) [D]. Dropping flagged-sport legs from a Dabble pool would remove NHL legs that hit as well as NBA legs and would force weaker legs in to reach 16. The Dabble builder must not filter on the flag.

### 5.7 What these tests could have detected

- Flagged against unflagged gap: SE 1.36 points on placed legs and 0.72 on tracked legs. A real difference of about 1.5 points at the mid, or 2.7 at the ask, would have shown at two standard errors. Observed: +0.35 and +0.48, both opposite to the hypothesis.
- Brier difference against the mid: SE 0.00003 by game, so a gain of 0.00006 (0.1% of the mid's Brier) would have shown.
- Scale: flagged-group shifts on tracked legs ranged from −0.08 to +0.03 log-odds across folds. A shift of 0.03 is 0.2 points at 93%. On paper that moves a 16-leg slip at 93% per leg from 31.3% to 32.4%; on this evidence it moves realised hits not at all [D].

### 5.8 Count for the multiple-testing ledger

One rule (the raw research-gap flag with a group offset) was scored on four leg sets (placed, tracked, Dec 26, ticket ledger) plus the Dabble split, with about 70 sub-cells inspected across the tables above. The hysteresis variant was replayed for flag stability only, not scored. Sub-cells beyond two standard errors, all reported above: protected floors under the ask (three overlapping views, z −2.1 to −2.5); NCAAB placed tail totals (z −2.2) and spreads (z +2.4); the spread Brier gain on placed legs (z −2.5) against a spread Brier loss on tracked legs (z +2.3); tracked moneylines worse under the offset (z +3.2 on 91 legs); and the Dec 26 NHL slate. None is a consistent effect of the flag.

---

## 6. Reading by leg class

| Priority in the brief | Evidence | What the prototype does |
|---|---|---|
| Protected star floors (`*PROT` YES) | 264 placed test legs hit 87.50% against a 93.25% ask (−5.75, SE 2.33); ledger 512 contracts −5.28 (2.47). Every one is in an unflagged sport (250 NBA, 14 NFL in the window) | No shift. The cell row records the shortfall for the post-mortem. `*PROT` stays mandatory on YES props; the price-floor remedy belongs to the protected-floor briefs (CLA-178, CLA-210) [R] |
| Right-tail breakouts (NO ceilings) | Flagged (NHL) +0.88 (1.66) placed and +1.02 (2.11) tracked; unflagged +0.01 (0.80) and +0.17 (0.64) | Nothing. No ceiling advice of any kind is emitted, so the rule "cap reached: switch player, never a tighter rung" is untouched |
| Tail-total and spread boosters | Placed tail totals −4.21 (2.40), same sign in flagged and unflagged; tracked flagged totals −0.53 (1.00); spreads above the ask in both panels | Nothing. NCAAB tail totals are the cell to read first in the post-mortem ($25.94, −7.4 points on 133 legs) |
| Dabble 16-leg accuracy | 5.6: flagged league hits as well as the unflagged one | 16 legs in, 16 out, asserted. No filter |
| Combo multiplier efficiency | A zero shift changes no leg, so no ticket price or multiplier changes | Not applicable |
| Pre-bet and post-mortem auditing | Sections 4 and 7 | This is the use: an annotation per leg and a dollar-weighted cell table |

---

## 7. Shadow-output schema and reader contract

### 7.1 Files (written by the port's CLI; the jq stages write the same fields)

All under `research/claude_architect/reports/CLA-291_scripts/` by default. The CLI refuses any output directory outside the research reports tree (or the system temp directory), so moving the files next to the harvester on adoption is a deliberate one-line change. Each run writes one block of rows per file.

**`harvest_coverage_sport.jsonl`** — one row per run × sport.

| Field | Type | Meaning |
|---|---|---|
| `run_date` | date | As-of date T |
| `ver` | string | `cla291-v1` |
| `sp` | string | nba, nfl, nhl, ncaab, ncaaf, mlb |
| `threads`, `dated`, `hi`, `hi_asof`, `hi_cm`, `unread_hi` | integer | Section 3.4 |
| `primary`, `latest_dated`, `staleness_days` | string, date or null, integer or null | Primary analytics subreddit and its recency |
| `in_season` | boolean | |
| `placed_90`, `miss_90` | integer | Placed contracts asked 0.90+ in the window, and misses |
| `hit_90`, `ask_90` | number or null | |
| `usd_lost` | number, dollars | Attributed loss on losing tickets |
| `cov_share`, `miss_share`, `cer` | number or null | |
| `d_threads`, `d_hi`, `d_cm` | integer or null | Change since the previous run (stage F). Null when no previous snapshot is supplied. Counted by the harvester's own `sport` tag, not the retag of 3.2, so a re-tagged subreddit's new threads appear under the harvester's label |
| `flags` | array of strings | Section 3.5 |

**`harvest_coverage_cells.jsonl`** — one row per run × sport × leg class (36 per run). Key: (`run_date`, `sp`, `leg_class`).

| Field | Type | Meaning |
|---|---|---|
| `run_date`, `ver`, `sp`, `leg_class`, `fam_group` | | Keys and the thread family group used |
| `sp_threads`, `sp_hi`, `sp_unread_hi`, `sp_latest_dated`, `sp_staleness_days`, `in_season` | | The sport row, repeated so a reader needs one file |
| `win_start`, `win_end`, `sp_placed_90`, `sp_miss_90`, `cov_share`, `miss_share`, `cer`, `sp_flags` | | |
| `fam_threads_asof`, `fam_hi_asof`, `fam_unread_hi` | integer | Section 3.6 |
| `placed_90`, `miss_90`, `games` | integer | Cell exposure |
| `hit_90`, `ask_90`, `gap_pp`, `gap_se_game_pp` | number or null | Post-mortem record; not a forecast |
| `usd_lost` | number, dollars | |
| `cell_flags` | array of strings | |
| `p_shift_logodds` | number, always 0 | The probability change a reader may apply: none |
| `rank_shift` | integer, always 0 | |
| `veto` | boolean, always false | |
| `use` | string, `ANNOTATION_ONLY` | |

**`harvest_read_next.jsonl`** — one row per unread high-signal core-sport thread: `rank`, `id`, `sp`, `sub`, `d`, `sc`, `w`, `attempted`, `pri`, `fg`.

### 7.2 Leg annotation

`annotate_leg(leg, cells)` looks up (`sp`, `leg_class`) for a leg given its Kalshi ticker and side (or a Dabble leg's league, market and direction) and returns the leg with `hc_`-prefixed copies of the cell fields, plus:

| Key | Value |
|---|---|
| `hc_p_shift_logodds` | 0.0 |
| `hc_rank_shift` | 0 |
| `hc_veto` | false |
| `hc_lints` | `YES_PROP_NOT_PROT` when a Kalshi YES player prop's series does not end in PROT; `OUT_OF_SCOPE_SPORT` when the series is not one of the six sports |

Example, an NCAAB total leg on the Dec 27 run:

```json
{"ticker": "KXNCAAMBTOTAL-…", "side": "no",
 "hc_sport": "ncaab", "hc_leg_class": "tail_total", "hc_sp_flags": ["UNDER_COVERED"], "hc_cell_flags": [],
 "hc_cov_share": 0.0078, "hc_miss_share": 0.1096, "hc_cer": 0.071, "hc_fam_hi_asof": 3,
 "hc_placed_90": 133, "hc_hit_90": 0.8496, "hc_ask_90": 0.9239, "hc_gap_pp": -7.43, "hc_gap_se_game_pp": 3.45,
 "hc_run_date": "2026-12-27", "hc_p_shift_logodds": 0.0, "hc_rank_shift": 0, "hc_veto": false,
 "hc_use": "ANNOTATION_ONLY", "hc_ver": "cla291-v1", "hc_lints": []}
```

The lints restate standing rules as warnings for the pre-bet audit. They block nothing and they are no substitute for the placer's own checks.

### 7.3 How each reader uses it

| Reader | Reads | May do | Must not do |
|---|---|---|---|
| Parlay builder | `annotate_ticket(legs, cells)` | Carry the `hc_` keys into the ticket record | Drop, reorder, re-price or re-rank a leg on any `hc_` key. Protected Picks and `*PROT` logic are not read from this file |
| Dabble 16-leg builder | `annotate_dabble_slip(legs, cells)` | Carry the keys | Change the slip. The helper raises unless exactly 16 legs go in and the same 16 come out |
| Pre-bet audit | cells + annotated legs | Print one line per flagged cell on the ticket, for example `NCAAB tail_total: research coverage thin (3 high-signal threads), 133 placed legs at 0.90+ hit 85.0% vs 92.4% ask, price anchor only`; print lints | Fail a ticket on a flag |
| Post-mortem | cells + sport rows + backlog | Attribute missed legs and dollars to cells; open research items from the backlog | Treat a cell's gap as a forecast |

### 7.4 Invariants (each has a unit test)

1. Every cell row has `p_shift_logodds = 0`, `rank_shift = 0`, `veto = false`.
2. `annotate_ticket` returns the same legs in the same order; any change raises.
3. `annotate_dabble_slip` raises on 15 or 17 legs and returns 16 on 16.
4. A leg outside the six sports gets `OUT_OF_SCOPE_SPORT` and no cell fields.
5. Flags on an unchanged input are identical on two runs.
6. No file is written outside a research directory.

---

## 8. Prototype code and tests

### 8.1 What ran and what did not

| Code | State |
|---|---|
| jq stages A–G on real data | **Ran.** Outputs saved; values in sections 4 and 5 |
| jq stages A, B, C, E on the synthetic fixtures (60 threads, 66 placed legs, 15 ticket-legs in 5 tickets) | **Ran**; outputs are the `fixtures/expected_*` files |
| `cla291_harvest_coverage.py` | **Written, never executed** (Python refused in this runner) |
| `test_cla291_harvest_coverage.py` | **Written, never executed** |

The port must be treated as unverified until `python3 -m unittest test_cla291_harvest_coverage -v` and `python3 cla291_harvest_coverage.py --selftest` pass. The tests assert equality with the jq outputs, so the jq run is the reference.

### 8.2 Core logic

```python
CORE = ("nba", "nfl", "nhl", "ncaab", "ncaaf", "mlb")

def sport_audit(threads, placed, ledger, T):
    W0 = T - 60 days
    win = [c for c in placed if 0.90 <= c.ask < 1 and W0 <= c.date < T]
    usd = attributed_loss(ledger, W0, T)              # losing tickets only, void legs dropped
    rows = {}
    for s in CORE:
        P = [t for t in threads if retag(t) == s]
        H = [t for t in P if t.alpha_score >= 12]
        L = [c for c in win if c.sport == s]
        ld = max((t.created_date for t in P
                  if t.subreddit == PRIMARY[s] and t.created_date and t.created_date < T), default=None)
        rows[s] = dict(threads=len(P), hi=len(H), hi_cm=sum(1 for t in H if t.top_comments),
                       unread_hi=sum(1 for t in H if not t.top_comments),
                       latest_dated=ld, staleness_days=None if ld is None else (T - ld).days,
                       in_season=in_season(s, T), placed_90=len(L),
                       miss_90=sum(1 for c in L if c.y == 0), usd_lost=round(usd.get(s, 0), 2))
    tot_hi = sum(r["hi"] for r in rows.values()); tot_miss = sum(r["miss_90"] for r in rows.values())
    for r in rows.values():
        r["cov_share"]  = r["hi"] / tot_hi if tot_hi else None
        r["miss_share"] = r["miss_90"] / tot_miss if tot_miss else None
        r["cer"]        = r["cov_share"] / r["miss_share"] if r["miss_share"] else None
    return rows

def flags(r, prev=None, hysteresis=False):
    out = []
    under = (r["miss_share"] or 0) >= 0.05 and r["cer"] is not None and r["cer"] < 0.25
    if hysteresis and prev and "UNDER_COVERED" in prev:
        under = under or ((r["miss_share"] or 0) >= 0.04 and r["cer"] is not None and r["cer"] < 0.35)
    if under:                                                   out.append("UNDER_COVERED")
    if r["hi"] == 0 and r["placed_90"] > 0:                     out.append("NO_COVERAGE")
    if r["in_season"] and (r["staleness_days"] is None or r["staleness_days"] > 60): out.append("STALE")
    if r["unread_hi"] >= 20:                                    out.append("UNREAD")
    if r["placed_90"] == 0 and not r["in_season"]:              out.append("IDLE")
    return out

def annotate_ticket(legs, cells):
    out = [annotate_leg(l, cells) for l in legs]
    if [key(l) for l in out] != [key(l) for l in legs]:         # same legs, same order
        raise AssertionError("annotation changed the ticket")
    return out

def annotate_dabble_slip(legs, cells):
    if len(legs) != 16: raise ValueError("Dabble slips are exactly 16 legs")
    out = annotate_ticket(legs, cells)
    assert len(out) == 16
    return out
```

### 8.3 Unit tests (`test_cla291_harvest_coverage.py`)

| Test group | Asserts |
|---|---|
| Fixture parity | Port output equals `fixtures/expected_stage_a.json`, `expected_stage_b.jsonl`, `expected_cells.jsonl`, `expected_read_next.jsonl` (all produced by the jq stages) |
| Retag and tagging | The six subreddit fixes; a core subreddit tag wins over keywords; a betting-subreddit thread that names two sports maps to both; soccer, tennis and MMA threads map to nothing even when they mention a core sport |
| Leg classes | `KXNBAREBPROT` YES → `prot_floor`; `KXNBAREB` YES → `std_floor` with the `YES_PROP_NOT_PROT` lint; `KXNHLPTS` NO → `no_ceiling`; `KXNCAAMBTOTAL` → `tail_total`; `KXNFLSPREAD` → `spread`; `KXNHLGAME` → `moneyline` |
| Flags | Raw rule drops `UNDER_COVERED` at ratio 0.2522 after 0.2478; the hysteresis variant keeps it. `NO_COVERAGE`, `STALE`, `UNREAD`, `IDLE` on constructed rows |
| Snapshot diff | 192 new threads, all MLB, MLB idle, NHL and NCAAB flagged → `MISALLOCATED_PULL` on MLB |
| Pull join | With a previous snapshot, the MLB sport row gains `d_threads`, `d_hi`, `d_cm` and `MISALLOCATED_PULL`; the other five rows gain the deltas and no flag; the stage A rows are left unmodified. Without a snapshot the three fields are null and flags are unchanged. The flag does not fire when the flagged sports also received threads |
| Invariants | Section 7.4, items 1 to 4 |
| Dollars | The void leg and the cashed-out ticket are excluded; attributed dollars sum to the losing-ticket total |
| Real data (skipped when files are missing) | 5,294 threads; 434 high-signal; six-sport rows of 4.1; $396.77; 36 cell rows; 221 backlog rows |

### 8.4 Golden values for the self-test

- Harvest: 5,294 threads; 434 high-signal; 61 with comments; 400 of 400 catalog rows equal.
- Stage B: 3,122 tagged core-sport threads, 2,520 of them dated.
- Sport rows (threads / high-signal / unread): nba 938/81/69, nfl 304/22/21, nhl 185/4/4, ncaab 107/2/2, ncaaf 80/0/0, mlb 1204/148/125.
- Window Oct 28–Dec 27: 2,983 placed legs at 0.90+, 228 misses, $396.77.
- Flags: nba [UNREAD]; nfl [STALE, UNREAD]; nhl [UNDER_COVERED, STALE]; ncaab [UNDER_COVERED]; ncaaf [NO_COVERAGE, STALE]; mlb [UNREAD, IDLE].
- Walk-forward: placed 2,773 legs, Brier 0.07109 / 0.07110 / 0.07117; tracked 6,131 legs, 0.05653 / 0.05654 / 0.05655; Dec 26 330 legs, 0.05166 / 0.05165 / 0.05164.
- Ledger: 224 tickets, 128 with a flagged leg, 8,392 ticket-legs, 2,897 flagged, 1,203 missed, 435 flagged and missed.

---

## 9. Promotion criteria

### 9.1 Adopt the audit as weekly research tooling when all hold

1. The unittest file and `--selftest` pass: the port equals the jq fixtures and the golden values of 8.4.
2. Two consecutive runs over an unchanged harvest give identical rows.
3. With hysteresis on, no sport changes flag state more than once in 30 run dates on the replay (today: NHL 0 changes after entry, NCAAB 1).
4. Nothing under `engine/`, `models/` or `research/live_snipe/` imports or reads the output. The annotation helpers are called only from the research-side audit until Blaine says otherwise.
5. The invariants of 7.4 pass.

Cost: one pass over a 6 MB file and three extracts, seconds of compute, $0 at risk.

### 9.2 Judge it after four weekly runs

| Measure | Pass | Today |
|---|---|---|
| New high-signal threads with comments in flagged sports (NHL, NCAAB, NCAAF) | At least 20 in total | 0 with comments; 6 threads exist |
| `MISALLOCATED_PULL` | Clear within two runs of the pull reorder | Set (MLB took 192 of 192) |
| `STALE` on NFL and NHL primaries | Clear | 236 and 1,595 days |
| Research items opened from the backlog | Counted, with their outcomes | 0 |

**Stop rule, re-based.** CLA-201's rule needed 300 further threads read in the under-covered sports; six exist. Replace it with a rule on effort: if 30 new search queries per flagged sport return fewer than 10 new high-signal threads for that sport, write `SOURCE_EXHAUSTED` on its row and stop spending harvest calls there [H].

### 9.3 Coverage as a leg feature stays rejected

Re-opening needs a new brief and all of the following, which combine CLA-201's bar with the standing research-promotion order:

- a forward panel of at least 10,000 test legs at mid ≥ 0.90 on at least 40 dates with at least four sports present;
- Brier better than the mid by 0.0003 or more, and better than a per-sport offset, with a forward t-statistic of 3.0 or more clustered by date and at least 2 by game;
- same sign in three of four chronological quarters;
- a paper test on single contracts first, every tested version counted in the multiple-testing ledger (5.8 lists this brief's), one untouched holdout;
- Blaine has seen it and said yes.

Today: +0.00002 against the mid (the wrong sign), +0.00008 against the ask. No condition is met.

### 9.4 What must never happen without a new brief

A reader using any `hc_` field to drop, add, reorder, re-price or veto a leg; a Dabble slip of other than 16 legs; a YES player prop without `*PROT`; a move to a tighter rung because a cell looks weak. The first is blocked by construction (zero shift, invariance tests); the others are standing rules the prototype does not touch.

---

## 10. Reproduction, checks and gaps

**Files** (all under `research/claude_architect/reports/CLA-291_scripts/`): the stage programs and outputs of section 1, `fixtures/`, the port, the tests and a `README.md` with the one-line command for every stage. A saved `.jq` file cannot be run with `jq -f` in this runner; paste its body inline.

**Checks made [M].**
- Per-subreddit recount equals the catalog table on 400 of 400 rows.
- Dollar attribution equals CLA-201's total to the cent ($396.77); the cell file sums to $396.76.
- The tracked replay and the Dec 26 holdout reproduce CLA-201's leg counts and Brier values exactly; the placed replay reproduces its leg count, raw and pooled Brier.
- Sport-level high-signal counts sum to 257 and unread counts to 221 in both stage A and the backlog file.
- The Python port and the tests were read line by line against the jq programs. Three defects were found that way and fixed in the jq and the port together: stage A divided already-rounded shares (NHL ratio 0.1318 against 0.1314 in stage C); stage B let three soccer, tennis and MMA threads that mention a core sport into the tag file (none high-signal, none with a market family, so no cell, flag or backlog row changed); and the port's CLI did not join the snapshot diff into the sport rows. The port's changed functions (`tag_thread`, `pull_flags`, `join_pull`, `run`) and the pull-join tests were read again after the fixes; that is still a reading, not a run.
- Elapsed time was read from `date`, not estimated.

**Not done.**
- The Python port and tests were not executed.
- Known gaps in the stage programs, found on the second read and left unfixed (none is reached by the Dec 27 inputs, so no number in this report depends on them):
  - Stage A stops with an error when the window holds no losing ticket, or a ticket row has no profit field; the port returns $0 instead.
  - Stage E divides by the total of misses and the total of high-signal threads without a zero guard.
  - On zero totals stage A writes null shares where stage C writes 0.
  - The jq leg-class function has no case for a bare first-half or first-quarter winner series; the port's `ticker_class` handles it. No such leg is in the placed panel.
  - Stage F and the `d_*` fields count by the harvester's own tag, not the retag.
  - One thread carrying the harvester's `health` tag still enters stage B by keyword. It is not high-signal and has no market family.
- The walk-forward replay used the raw flag rule. The hysteresis variant differs on one date (Nov 21, 9 NHL legs) and was not re-scored.
- No test on MLB legs: none has a stored ask this season.
- Thread scores and existence are as of the Dec 27 harvest (section 0).
- Standard errors on single-date rows (Dec 26) are by game only.
- The harvester and the brief generator were not edited; the changes in 4.6 are proposals.
- No result for any game on or after Dec 27 was read.
