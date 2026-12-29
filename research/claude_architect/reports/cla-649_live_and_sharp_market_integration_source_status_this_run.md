# CLA-649: Live and sharp-market integration — "Source status this run"

*Claude Architect, Dec 28, 2026, 06:22–06:45 PT. Research and prototype only. No bets, RFQs, daemons, production edits or database reads. Holdout disclosure: §9.2.*

## Executive summary

1. **What the topic is.** "Source status this run" is a section heading in `research/discovery/2026-12-24_discovery.md:27-31`, the web scout's fetch log (Reddit placeholder, HN 0 hits, arXiv timeout). It has no betting content. I used the nearest reading that bears on legs: what each data source (Kalshi quote, game clock, Odds API sharp feed, availability label, model file) looks like at the moment a leg is chosen, and how that should gate legs or boost them.
2. **Accuracy.** Earlier walk-forward work holds. Freshness and staleness flags carry no hit-rate signal against the current mid (CLA-182/209/272/461/635). Three status inputs do change hit probability. **Game phase:** in-game legs run 4–9 pp under the ask (CLA-641/644). **Availability tier:** this predicts voids (CLA-300/370). **Quote shape:** width over 5¢ and one-sided books (CLA-461/637). No source-status signal earns a **boost**.
3. **New this run, the pool clock is wrong.** I ran a census of all 88 prewarm pools on disk (Dec 26 19:19 to Dec 28 04:31; 24,577 leg rows; 1,641 unique legs). When the Odds API event match fails, `prewarm_pool.py` falls back to the Kalshi occurrence time. That time was 168–180 min late on 169 of 169 rows, checked against Odds API and ESPN. Result: **70 unique legs (122 rows) were labelled `pregame` while their game was already in progress.** Read at pool time + 15 min (one loop interval, because the placer never recomputes phase), the figure is **480 unique legs (653 rows)**.
4. **New this run, three production gaps let in-game legs through.**
   - `preplacement_gate.leg_is_live` reads only `live`/`is_live` (`preplacement_gate.py:482-487`), but pools write `phase: "live"`. The gate's live rules never see pool live legs.
   - `fast_parlay_placer.standing_rule_problems` has no phase or start check (`fast_parlay_placer.py:342-382`), and `refresh_leg` does not recompute phase (`:315-339`).
   - The audit's "game already started" BLOCK only binds with `--enforce-audit-pass`, which is off by default (`:987-990`, `:1080-1081`).

   This is how the Dec 26 `D26LATE_PROT_*` tickets ($19.98, 4 tickets, 0 won) bought MEM@LAC legs 28–35 min after tip.
5. **New this run, the sharp feed is mostly derived or absent.** Freshly fetched game payloads are current: bookmaker `last_update` is within about 1 min of fetch (p90 1.1 min, all four sports). But all but 4 of about 3,900 spread legs get `sharp_p` from a moneyline normal-margin model, all team totals and game-total NO legs are normal shifts from the main line, and **0 of 14,695 `*PROT` prop rows on Dec 27–28 had any sharp price**. On Dec 26 evening, 185 prop rows carried one-sided prop caches 111–384 min old. On the 35 graded Dec 26 NBA `*PROT` legs, that stale sharp p scored worse than the ask (Brier 0.1575 vs 0.1558).
6. **New this run, availability labels in pools come from the model file**, not ESPN (`prewarm_pool.py:537,556`). Model files were 8–19 h old during the Dec 27 NHL slate and about 24–28 h old for NHL/NFL on Dec 26 evening. Pools have no NHL availability label at all. The pool injury gate drops only Out/IR/Suspended, not Doubtful (`:1177`).
7. **Deliverable.** A shadow per-leg status record (`cla649.source_status.v1`) with six gates (phase, availability, quote, sharp veto, drift since pool, Protected Picks). It runs over all 88 pools, and 14 unit tests pass (`CLA-649_scripts/`). Promotion criteria are in §8. The process fixes (phase recompute, key alias, binding phase BLOCK) need Blaine's sign-off but no t-stat. The accuracy gates and the sharp veto stay in shadow until forward t ≥ 3.0.

---

## 0. Scope and reading of the topic

The parallel brief generator turns every heading in the discovery scout files into a topic (see the source-status memory note: `auto_replenish.py` heading loop). Here is the literal "Source status this run" block (`research/discovery/2026-12-24_discovery.md:27-31`):

| Source | Status on Dec 24 | Betting relevance |
|---|---|---|
| Reddit r/Kalshi top.json | HTML placeholder, not JSON | none |
| Hacker News Algolia | 0 hits on two queries | none |
| arXiv export API | one timeout, one HTTP 4xx rate refusal; abs page used for 2607.14430 | the paper supports the parlay-markup and horizon-calibration gaps, already covered by CLA-187/577 |
| webfetch budget | 6 of 8 attempts used, 4 returned data | none |

The leg-relevant reading, used for the rest of the report: **per-source health at the moment a leg is chosen**, combined with sharp-book steam and injury news from The Odds API (the 5M-credit plan, `research/FREE_ODDS_SOURCES.md:234`) and with live game state. For each source the report asks how its timing and staleness should gate or boost a leg before placement.

Scope is the six core sports only. NCAAB stays off live tickets: the placer excludes it (`fast_parlay_placer.py:353-354`).

---

## 1. Where each source enters the pipeline (verified from code, Dec 28 06:30 PT)

Line numbers refer to the files as read at 06:30 PT: `prewarm_pool.py` 1,290 lines, `fast_parlay_placer.py` 1,116, `preplacement_gate.py` 4,219, `prebet_audit.py` 1,567.

| Source | Where read | Freshness control in code | Gap |
|---|---|---|---|
| **Kalshi quote** (ask/bid/width/status) | pool build `prewarm_pool.py:255-269`; placer re-fetch `fast_parlay_placer.py:315-339` | placer refreshes every leg before the ticket (`fetch_ok`) | `--max-spread` default 0.08 lets 5–8¢ widths through; no one-sided-book check |
| **Game clock / phase** | `prewarm_pool.py:266` (Kalshi occurrence), then `:1143-1166` (Odds API `commence_time`) | phase set **once, at pool build** | Kalshi fallback is about 3 h late (§2.3); placer never recomputes phase; gate reads a different key (§2.4) |
| **Odds API game odds** (h2h, spreads, totals) | `load_sharp_payloads` `prewarm_pool.py:576-619` | refetch when cache > `--odds-max-age-min` (20) **and a key is present** | with no key or a failed fetch, the old cache is used at any age (`:589-598`). `sharp_age_min` is cache mtime, not book update (CLA-635) |
| **Odds API props** | same function, `:602-618`, globbing `/tmp/dab_v2_test/*/odds_cache` | `prop_max_age_min=720` | 12 h tolerance; mostly absent (§2.2) |
| **Sharp derivation** | `attach_sharp` `:727-860` | n/a | spreads mostly `ml_margin_model`, team totals `derived_team_total`, game totals `normal_shift_from_main` (§2.2) |
| **Availability label** | `model_p_for_leg` copies `injury_status` from the model file (`:537,556`) | none | label age = model-file age; no ESPN snapshot; pool gate drops Out/IR/Suspended only (`:1177`) |
| **Model forecast** | `model_files` per sport/date | none | model age can be 8–28 h (§2.1) |
| **Pre-bet audit** | `fast_parlay_placer.run_prebet_audit` `:709`; `prebet_audit.py:1203-1207` (started → BLOCK) | receipts written | only a `standing_rules` BLOCK refuses by default (`fast_parlay_placer.py:987-988`); a started-game BLOCK needs `--enforce-audit-pass` (`:1080-1081`, default False) |
| **Live-leg rules** | `preplacement_gate.leg_is_live` `:482-487`, `LIVE_MAX_LEGS = 10` `:117`, used `:2504-2510` | reads `live`/`is_live` | pool legs carry `phase` only (verified on `pool_20261227T1512.json`: 117 legs `phase: live`, all with `live`/`is_live` null) |

---

## 2. New measurements this run

All programs are in `research/claude_architect/reports/CLA-649_scripts/`. No outcome was read for any Dec 27+ game (but see §9.2).

### 2.1 Pool-run census (P1: `p1_pool_run_census.py` → `p1_runs.jsonl`, `p1_pool_legs.jsonl`)

There are 88 pool runs: Dec 26 19:19–23:53 (21 runs), Dec 27 08:05–23:50 (66), and Dec 28 04:31 (1). That is 24,577 leg rows and 1,641 unique ticker:side legs.

| Field | Dec 26 evening | Dec 27 slate day | Dec 28 04:31 |
|---|---|---|---|
| Odds API game fetch | every second run fetched (`fetched` 3–4); others reused a cache 0–19 min old | same pattern; max game-cache age 18.9 min | fetched |
| Odds API prop caches | NBA + NHL props from `/tmp/dab_v2_test`, **111 → 384 min old**, the same files reused all evening | **none** | none |
| Model-file age at pool time | NBA 65–338 min; **NHL Dec 26 file 1,427–1,700 min (24–28 h)**; NFL Dec 26 about 24 h | 08:05: all 8 h; during the NHL slate (12:00–20:00) **NHL Dec 27 file 11–19 h old**, refreshed only at about 20:29; NBA refreshed at 11:23 (0–7 h after) | 8 h |
| Live legs inside the pool | up to 34 per run, started up to 189 min earlier | up to 117 per run (15:12), started up to 201 min earlier | 0 |
| Kalshi-occurrence start fallback | up to 40 rows per run | 0–13 rows per run | 0 |
| Availability labels present | NBA "Not listed"; NFL "Active" | NBA Not listed / Day-To-Day / Questionable; NFL Active / Questionable; **NHL none** | NBA |

Across all pools, `injury_status` appears as NBA: Not listed 11,190, Day-To-Day 259, Questionable 20; NFL: Active 2,695, Questionable 38. No NHL or NCAAF label occurs in any pool. "Doubtful" never appears, so the Out/IR/Suspended drop is the only availability filter.

### 2.2 Odds API feed: real book age vs cache age, and provenance (P2: `p2_odds_cache_book_age.py` → `p2_book_age.json`)

These are the current cache files, fetched Dec 28 04:31 PT, all events pregame.

| Sport | events | with Pinnacle | sharp books / event (median) | events with 0 sharp books | book lag at fetch p50 / p90 / max (min) |
|---|---|---|---|---|---|
| NBA | 4 | 4 | 4 | 0 | 0.6 / 1.1 / 3.3 |
| NHL | 7 | 6 | 4 | 0 | 0.6 / 1.0 / 7.1 |
| NFL | 17 | 14 | 4 | 2 | 0.6 / 1.0 / 3.3 |
| NCAAF | 27 | 19 | 4 | 8 | 0.5 / 0.9 / 4.1 |

What this means:
- A fresh fetch is fresh. Book age is about cache age + 1 min, so `sharp_age_min` is a good proxy for game lines **when the fetch succeeded**. The danger is the fallback path. With no key or a failed fetch, `load_sharp_payloads` uses the existing cache at any age (`:589-598`), and nothing downstream checks `sharp_age_min`.
- There is no book-level timestamp in the pool. The record should carry `book_last_update_max` from the payload; the spec in §4 adds it.

**Where the `sharp_p` on pool legs comes from** (P1 extract):

| Kind | rows with sharp_p | method |
|---|---|---|
| spread (NO legs) | 3,863 of 3,943 | `ml_margin_model` 3,873 vs `exact` 4 of the rows tagged with a source (about 99.9% derived from the moneyline with a fixed normal margin SD; 14 tagged rows carry a null `sharp_p`) |
| team_total | 3,784 of 3,928 | all `derived_team_total:main_X` (normal model off the main total) |
| game_total NO | 240 of 246 | all `normal_shift_from_main_X` (the request is `markets=h2h,spreads,totals`, `:591`, so no alternate totals are fetched despite the docstring at `:578`) |
| moneyline | 259 of 300 | direct h2h devig |
| `*PROT` props | **185 of 16,160** | all `one_sided_over_hold_adj`, all Dec 26 evening, cache 111–120 min old for graded legs and up to 384 min for others |

So for the extreme tail-total and spread boosters, `sharp_p` is a model of the sharp **main** line, not a sharp price of the rung being bought. For protected star floors it is effectively absent. Per CLA-085/198/281, the ask over the tail is already priced and a normal shift is not a sharp opinion of the tail. This field must be labelled DERIVED and must never act as a boost.

### 2.3 Kalshi occurrence fallback is about 3 h late (P1 join)

Each fallback row was joined to rows of the same game whose start came from the Odds API `commence_time`. All 169 fallback rows matched. The fallback minus the Odds API commence was 168–170 min on 168 rows and 179.6 min on 1 row.

ESPN's scheduled times (`data/raw/nba_v2/scoreboard/2026-12-26.json`) confirm it: DET@CHI is scheduled at 01:00Z and the Kalshi fallback says 04:00Z; MEM@LAC is 03:30Z vs 06:30Z. Odds API NBA `commence_time` equals ESPN scheduled + 10.0 min on 18 of 19 games (10.5 min on the 19th), so it tracks actual tip.

**Effect:** 29 fallback rows across 10 games were `pregame` in the pool while the game was in progress. Example: in the 19:45 PT run, DET@CHI props were "14 min to start" when the game had tipped at 17:00 PT. Memory note CLA-303 flagged a "+3 h start trap" in pools; this run measures it and shows where it enters (`prewarm_pool.py:266` with the `:1165-1166` fallback).

### 2.4 Pregame-labelled legs that were in progress (prototype over all pools)

The prototype computes a best start in this order: Odds API commence, then ESPN scheduled + 10 min (NBA), then Kalshi occurrence − 180 min. It then compares that with decision time.

| Decision time | rows labelled `pregame` but started | unique legs | where the start came from |
|---|---|---|---|
| pool `generated_pt` | 122 | 70 | ESPN+10 fallback 54 (NBA, from the 19:19–19:22 runs, which had no start source), Kalshi−180 68 (NHL 40, NFL 20, NCAAF 8) |
| pool + 15 min (placer reading a 15-min loop pool) | 653 | 480 | adds 290 NBA and 201 NFL rows whose Odds API start passed during the interval |

The +15-min row matters because `refresh_leg` (`fast_parlay_placer.py:315-339`) refreshes price and status but **not phase**. Kalshi props stay `active` in-play, so the status check does not catch them either.

### 2.5 The Dec 26 late tickets (verified mechanism)

The `D26LATE_PROT_{250X,500X,1000X}` fills were at 20:08:48 PT and `D26LATE_PROT_100X` at 20:15:06 PT. Stakes were $4.9954, $4.9988, $4.9916 and $4.9970, **$19.98 in total**. Each ticket held 8–17 MEM@LAC legs. MEM@LAC Odds API commence was 03:40:20Z, which is 19:40 PT, so the legs were bought 28–35 min after tip. Every pool from 19:45 on labelled those legs `phase: live`.

So whichever input fed the placer, there was no phase check, and the audit receipts' "game already started" BLOCK did not bind (CLA-209 found BLOCK on every leg 30–110 s before the fills). The NHL legs on the same tickets (UTA@LA, VAN@CGY, VGK@SJ) are probably in-play too; I did not check their start times. All four tickets lost.

### 2.6 Dec 26 forward slice (P3: `p3_dec26_pool_outcomes.py` → `p3_dec26_legs.jsonl`)

Dec 26 is the last slate not sealed. There are 147 unique Dec 26 pool legs. 65 could be graded: 56 from placed-ticket `leg_grades` and 9 from tracker market results with the `*PROT` ticker mapped to the standard series. There were 0 voids.

| Group (status at the last pregame pool view) | n | hit | mean ask | Brier (ask) | Brier (sharp_p) |
|---|---|---|---|---|---|
| NBA `*PROT` YES, pregame | 36 | 0.806 | 0.888 | 0.1515 | 0.1575 (n 35; ask on the same 35 is 0.1558) |
| NBA `*PROT` YES, live in pool | 4 | 1.00 | 0.962 | 0.0022 | 0.0498 |
| NHL spread / team total / ML, live | 9 | 0.889 | 0.94 | — | stale pregame sharp p worse than the live ask in 2 of 3 cells (better on the 2 ML legs) |
| NHL spread / team total, pregame | 8 | 0.875 | 0.93 | — | — |

The prototype's shadow actions on the same 65 legs, at first pool view:

| Shadow outcome | n | hit | mean ask |
|---|---|---|---|
| clean (no block or flag) | 3 | 3 | 0.960 |
| `*PROT` YES under 96¢ flag only | 25 | 20 (0.80) | 0.881 |
| width > 5¢ or one-sided, plus `*PROT` < 96¢ | 7 | 5 (0.71) | 0.871 |
| phase BLOCK (in-game) | 30 | 28 (0.93) | 0.950 |

These are descriptive only (one slate, n ≤ 36 per cell). The direction matches the larger evidence: `*PROT` under 96¢ fell 8.1 pp short of the ask (−8.2 pp on the 36-leg pregame group), and stale prop sharp p was worse than the ask. The 30 in-game legs here hit close to their ask, unlike the 155-leg CLA-644 sample, which is too small a difference to read anything into.

---

## 3. Evidence carried forward (not re-derived)

| Status input | Effect on leg hit vs current mid/ask | Source | Action class |
|---|---|---|---|
| Model age 6 h+, quote change-age 90 min+, width, any-flag | null on Brier, 13 of 13 flag-by-sport walk-forward rows; flagged 90%+ legs at or above mid | CLA-182, 209, 272 | telemetry |
| "Quote age" = time since last **change** (`ft_common.py:61-63`), not since looked | definition trap | CLA-209 | telemetry |
| Width 5¢+ | −7.0 pp (n 38), the only walk-forward Brier gain among status flags | CLA-461 | gate |
| One-sided book (bid < 0.30, anchor = ask) | 93–97¢ anchors hit 34% NBA, 46% NHL, 80% NCAAB | CLA-637 | gate |
| In-game legs on pregame tickets | −4.1 pp vs ask (first 20 min −10); 90–96¢ live legs 0.842 vs 0.931, z −2.98; in-play fill ask +5.6¢ over pregame | CLA-641, 644, 635 | gate |
| ESPN tier at tip − 60 with snapshot ≤ 180 min | Out/Doubtful 15/16 void, fresh Q 9/20, older Q 0/14, unlisted 10/1,432; void Brier walk-forward z −3.3 | CLA-300, 370 | swap / confirm |
| Kalshi drift (pre-tip steam) | absorbed by the current mid in NBA/NCAAB/NHL; walk-forward momentum null | CLA-635, 637, 113 | none |
| Unabsorbed steam ≥ 4¢ against since build | −8% EV | CLA-640 | gate (re-quote) |
| DK/sharp steam on props | passes through to the mid; book prop prices lose to the mid | CLA-284, 607, 608 | telemetry / veto only |
| Injury news latency | Kalshi lags ESPN by 10–20 min | CLA-114 | timing (re-check window) |
| Teammate floors after a late scratch | +7.2 pp vs mid post-news (SE 2.9); decision-time version +2.9 (SE 3.0) | CLA-398 (SCR-1) | shadow boost lead only |
| `*PROT` YES under 96¢ | 0.840 vs 0.892 (z −2.33); 96¢+ went 73/73 | CLA-635, 276, 296 | gate/flag |
| Booster count on stale p | stale counts overfill (NBA K = 8: 0.36 expected vs 0.53 misses); fresh-p count MLB t 2.6 | CLA-636 | count rule |
| Void in a combo | proportional removal (16 hits + 1 void paid 89.8%); wastes multiplier `v·ln(1/q)` | CLA-398 | swap |

**Bottom line:** source status works as a set of process gates (is the input usable, is the game pregame, is the player available). It is not a probability adjustment. The current mid stays the leg probability.

---

## 4. Specification: `cla649.source_status.v1`

### 4.1 Timing (when each source is read, relative to the ticket)

```
T_build   prewarm pool run (loop every 15 min)
T_refresh placer refreshes Kalshi quotes (seconds before the order)
T_order   order sent
start     best start: Odds API commence > ESPN scheduled + 10 min (NBA) > Kalshi occurrence - 180 min
```

| Source | Read at | Max age at T_order | If stale or missing |
|---|---|---|---|
| Kalshi ask/bid | T_refresh | ≤ 15 s (placer `--quote-wait-s` 12) | refetch, else drop the leg (`fetch_ok` already) |
| Game clock | **T_refresh** (recompute; do not trust pool phase) | n/a | no start known → UNVERIFIED (pregame tickets: drop) |
| Odds API game lines | T_build | 20 min **by book `last_update`** | TELEMETRY only (no veto) |
| Odds API props | T_build | 20 min by book `last_update` (not the 720-min cache window) | absent → TELEMETRY |
| ESPN availability snapshot | ≤ 180 min before T_order; re-read within 20 min of T_order for CONFIRM legs (Kalshi lags ESPN 10–20 min) | 180 min | label only from the model file → UNVERIFIED_AVAIL → run the existing ESPN check before including |
| Model file | T_build | n/a (ranking only) | telemetry; never moves leg p |
| NHL goalies | after the ~2:30 PM PT reports (standing order) | — | NHL team legs and Dabble NHL legs wait |

### 4.2 Record schema (one row per leg per decision)

```json
{
  "schema": "cla649.source_status.v1",
  "ticker": "...", "side": "yes|no", "sport": "NBA", "kind": "prot_prop|spread|game_total|team_total|moneyline",
  "player": "...", "game_key": "26DEC26MEMLAC",
  "decision_utc": "...", "pool_generated": "...", "pool_age_min": 0.0,
  "kalshi":  {"ask": 0.97, "bid": 0.96, "width": 0.01, "drift_since_pool": -0.01},
  "clock":   {"start_utc": "...", "start_source": "odds_api_commence|espn_scheduled_plus_10|kalshi_occurrence_minus_180|none",
              "min_to_start": 42.0, "pool_phase": "pregame|live", "pool_phase_disagrees": false},
  "odds_api":{"sharp_p": 0.95, "provenance": "DIRECT|DERIVED|NONE", "source": "odds_api_h2h",
              "cache_age_min": 4.2, "book_last_update_age_min": null, "books": 35, "tier": "sharp"},
  "availability": {"label": "Questionable", "label_source": "model_file|espn_snapshot", "label_age_min": 640.0},
  "model":   {"model_p": 0.93, "best_p": 0.94, "prob_source": "model+sharp"},
  "checks":  [{"gate": "G1_phase", "action": "BLOCK", "why": "..."}],
  "action":  "PASS|TELEMETRY|UNVERIFIED|UNVERIFIED_AVAIL|CONFIRM|FLAG|FLAG_REQUOTE|BLOCK_SWAP|BLOCK",
  "blocks":  false,
  "leg_p_for_ranking": 0.97
}
```

`leg_p_for_ranking` is the ask (the mid where the book is two-sided and ≤ 5¢ wide). It is never the model and never the sharp p, and it is null when blocked.

### 4.3 Gates (exact thresholds)

| Gate | Feature definition | Threshold | Action | Evidence |
|---|---|---|---|---|
| **G1 phase** | `min_to_start = (best_start − decision_utc)/60`, recomputed at T_refresh | `≤ 2` | BLOCK from pregame tickets | CLA-641/644; §2.3–2.5 |
| | start only from Kalshi occurrence | always | FLAG and shift −180 min | §2.3 (169/169 rows) |
| **G2 availability** (props) | ESPN tier, snapshot ≤ 180 min | Out / Doubtful / IR / Suspended | BLOCK_SWAP (same stat, different player, ask within 0.5¢) | CLA-300/370 |
| | | Questionable / Day-To-Day, note < 24 h | CONFIRM: re-read ESPN within 20 min of order; still listed → swap | CLA-300/577 |
| | label only from model file, or age > 180 min | — | UNVERIFIED_AVAIL → run the ESPN check | §2.1 |
| **G3 quote** | `width = ask − bid`; `bid` | `width > 0.05` or `bid < 0.30` | BLOCK | CLA-461/637 |
| **G4 sharp** | provenance DIRECT, `book_last_update_age_min ≤ 20` (until stored, cache age ≤ 20) | `sharp_p < ask − 0.07` | FLAG_REQUOTE (re-pull quote and news; include only if the ask also falls or news clears) | `prebet_audit.py:18-19` gap; CLA-635 |
| | DERIVED / NONE / stale | — | TELEMETRY; **never a boost, never in `best_p`** | §2.2, CLA-284 |
| **G5 drift** | `refreshed_ask − pool_ask` | `≤ −0.04` | BLOCK (re-check news; steam not yet absorbed) | CLA-640 |
| **G6 Protected Picks** | YES player prop | series lacks PROT | BLOCK (standing order) | `fast_parlay_placer.py:364-365` |
| | `*PROT` YES | ask < 0.96 | FLAG; switch players before using it (`*PROT` mandatory either way) | CLA-635/276/296 |

The **switch-player rule** applies to every BLOCK_SWAP and FLAG. If the safer rung on a player is at its exposure cap, take the next unblocked player at the same rung. Never move to a tighter rung on the same player (CLA-306).

### 4.4 Boosts

No source-status input is promoted as a boost. Two shadow leads should be logged with the record:

- **SCR-1 (post-news teammate floor):** when ESPN moves a starter to Out after the last Kalshi re-price, mark teammates' `*PROT` YES floors `boost_lead=SCR1`. They are eligible only inside the 10–20 min window before Kalshi re-prices (CLA-114), at 96¢+ ask, and never as a probability bump. Evidence: +7.2 pp post-news, but +2.9 (SE 3.0) at decision time. Shadow only.
- **Fresh-p booster count (CLA-636):** count extreme tail-total and spread boosters on the refreshed mid, not the pool mid. MLB t 2.6, others directional. This is a counting rule, not a boost to any single leg.

### 4.5 How the record serves each product

- **Protected star floors (`*PROT` YES).** These use G1, G2, G3 and G6. Today the binding risks are in-game inclusion and stale availability labels. Sharp props are absent (§2.2), so G4 is idle for floors.
- **Right-tail breakouts.** Same gates. SCR-1 is the only status-linked lead. NO player ceilings stay off tickets (`fast_parlay_placer.py:369-370`).
- **Independent extreme tail-total / spread boosters.** These use G1, G3 and G5, plus the BP-88 vet, which already fails closed on an unmatched consensus total (`prewarm_pool.py:1014-1016`). `sharp_p` here is DERIVED, so treat it as telemetry. The booster consensus total should carry its own snapshot age (CLA-636 found `load_consensus_totals` never checks it).
- **Dabble 16-leg slips.** There is no Kalshi quote, so G3 and G5 are replaced by "Dabble line still posted at slip build". G1 uses the Dabble/ESPN start. G2 is binding (a void wastes a slot). For NHL, finalise after the goalie reports. Each blocked leg is replaced by the next-best leg on a different player so the slip stays at exactly 16.
- **Combo multiplier efficiency.** In-game legs add about +5.6¢ to fill asks (CLA-641) and voids waste `v·ln(1/q)` of multiplier (CLA-398). G1 and G2 together recover both without changing any leg's probability.
- **Pre-bet audit and post-mortem.** Write the record into the receipt (`research/preflight/receipts/<slate>/`) beside the existing pillars. Post-mortems attribute each miss to `action` and `start_source`. The audit's started-game check gets the same best-start order, so it cannot disagree with the placer.

---

## 5. Prototype

`CLA-649_scripts/cla649_source_status.py` (about 260 lines; executed) implements §4.2–4.3 against any pool file:

```
python3 research/claude_architect/reports/CLA-649_scripts/cla649_source_status.py \
  --pool data/prewarm_pool/pool_2026*.json --lag-min 15 \
  --espn-glob "data/raw/nba_v2/scoreboard/2026-12-2[678].json" \
  --out research/claude_architect/reports/CLA-649_scripts/shadow_lag15.jsonl
# optional: --refreshed <placer-refreshed legs JSON> to evaluate G5 drift
```

Core pseudocode:

```
for leg in pool.legs:
    start, src = odds_commence(leg) or espn_sched(leg)+10min or kalshi_occ(leg)-180min
    mts = (start - now)/60                       # now = T_refresh, never pool time
    if mts <= 2:                 BLOCK  "started"
    elif src == kalshi_occ:      FLAG   "unreliable clock"
    if prop and tier in OUT/DOUBTFUL/IR/SUSP:  BLOCK_SWAP
    elif prop and tier in Q/DTD:               CONFIRM (re-read ESPN <=20 min before order)
    if prop and label_age > 180 or label_source == model_file:  UNVERIFIED_AVAIL
    if width > 0.05 or bid < 0.30:             BLOCK
    if sharp DIRECT and book_age <= 20 and sharp_p < ask - 0.07:  FLAG_REQUOTE
    elif sharp present:                        TELEMETRY
    if refreshed and refreshed_ask - ask <= -0.04:  BLOCK
    if YES prop and not PROT:                  BLOCK
    elif YES PROT and ask < 0.96:              FLAG
    leg_p_for_ranking = ask unless blocked
```

Tests: `test_cla649_source_status.py`, 14 tests, all pass (06:41 PT). They cover the started-game block against a stale pool phase, the Kalshi −180 shift, the ESPN + 10 fallback, Doubtful → swap, Questionable → confirm, an old label, width and one-sided blocks, direct-vs-derived sharp, stale direct sharp, drift block, the PROT rules, blocked legs getting no ranking p, and the Kalshi code builder (`NO→NOP`, `GS→GSW`).

### 5.1 Shadow output over all 88 pools

| | at pool time | at pool + 15 min |
|---|---|---|
| rows | 24,577 | 24,577 |
| G1 phase BLOCK (includes pool-labelled live legs) | 2,672 | 3,271 |
| … of which pool said `pregame` | 122 (70 legs) | 653 (480 legs) |
| G1 FLAG (Kalshi clock only) | 227 | 227 |
| G2 CONFIRM (Q/DTD) | 317 | 317 |
| G2 UNVERIFIED_AVAIL (label from a model file > 180 min, or none) | 8,943 | 9,018 |
| G3 quote BLOCK (width > 5¢ or bid < 0.30) | 3,668 | 3,668 |
| G4 FLAG_REQUOTE (direct sharp ≥ 7¢ under ask) | 36 | 36 |
| G4 TELEMETRY (derived or stale sharp) | 8,068 | 8,068 |
| G6 `*PROT` < 96¢ FLAG | 14,029 | 14,029 |
| G5 drift | UNVERIFIED on all rows (no refreshed file in shadow) | same |

The large G6 and G2 counts say the pools are mostly `*PROT` YES legs under 96¢ with stale availability labels. That supply problem, not a pricing problem, is the main reason a source-status gate cuts deep.

---

## 6. Production defects found (read-only; ranked by impact on winning legs)

| # | Defect | Location | Effect | Proposed fix (needs Blaine's yes) |
|---|---|---|---|---|
| D1 | Placer has no phase/start check and does not recompute phase on refresh | `fast_parlay_placer.py:315-339, 342-382` | in-game legs on pregame tickets (−4 to −9 pp; D26LATE $19.98) | in `refresh_leg`, recompute `min_to_start` from the best start; add `"game started"` to `standing_rule_problems` when `min_to_start ≤ 2` |
| D2 | Audit started-game BLOCK not binding by default | `fast_parlay_placer.py:987-990, 1080-1081` | receipts say BLOCK, order goes anyway (CLA-209) | make the `zero_closed_settled_started` BLOCK refuse even without `--enforce-audit-pass` |
| D3 | Gate reads `live`/`is_live`; pools write `phase` | `preplacement_gate.py:482-487` vs `prewarm_pool.py:266,1164` | `LIVE_MAX_LEGS` and the live ask-echo rule never fire on pool legs | treat `phase == "live"` as live in `leg_is_live` |
| D4 | Kalshi occurrence fallback about 3 h late | `prewarm_pool.py:266, 1165-1166` | 70 legs labelled pregame while live at build time | subtract 180 min or use the ESPN scoreboard; flag the leg |
| D5 | Stale game cache used at any age when no key or fetch fails | `prewarm_pool.py:589-598` | sharp telemetry can be hours old with no flag | carry `book_last_update`; drop sharp fields over 20 min |
| D6 | Prop caches allowed to 720 min, globbed from `/tmp/dab_v2_test` | `:583, 603-615` | 111–384 min old prop sharp on Dec 26, Brier worse than the ask | 20-min window by book stamp |
| D7 | Availability label comes from the model file; no NHL/NCAAF label; Doubtful not dropped | `:537, 556, 1177` | voids and wasted multiplier on Out/Doubtful players | attach the ESPN tier (CLA-300 join key) at build; drop Doubtful; CONFIRM Q at T_refresh |
| D8 | `best_p` blends DERIVED sharp 50/50 with model (`:1026-1037`); `rank_p` blends `best_p` with ask (`:1041-1050`) | ranking only | ranks by model/derived numbers that lose to the mid | rank by ask/mid (CLA-204/274); keep sharp as a veto field |

D1–D4 are process fixes for a known accuracy loss. D5–D8 are input-hygiene fixes. None changes how a leg's probability is computed; they only decide which legs are eligible.

---

## 7. Validation design (when outcomes exist)

These tests use only information available before the decision time and chronological splits.

- **Unit:** unique ticker:side legs at their first pool appearance (decision-time view), and placed ticket-legs from `leg_grades` with the fill time.
- **Splits:** walk-forward by slate date (expanding window; one slate per test fold). Dec 27+ outcomes stay sealed until the holdout lock is lifted.
- **Metrics per gate cell:** n, hit rate, mean ask, hit − ask with SE clustered by game, Brier of the ask, Brier of the ask after removing blocked legs, reliability by 2¢ ask bins at 0.85–0.99, ticket-level expected vs realised misses, and void rate.
- **Comparison:** gated policy vs ungated, at equal ticket count (replace each blocked leg with the next-ranked unblocked leg on a different player), on realised ticket hit rate and log multiplier per dollar.

---

## 8. Promotion criteria

| Item | Class | Criterion |
|---|---|---|
| D1–D4 (phase recompute, binding started BLOCK, `phase` alias, clock shift) | process / compliance | Blaine's sign-off, plus a dry-run replay over at least 20 pool files showing (a) zero BLOCKs on legs ≥ 15 min before the Odds API commence and (b) every leg with `min_to_start ≤ 2` blocked. No t-stat needed: it enforces the pregame standing order against a measured −4 to −9 pp loss. |
| G2 Out/Doubtful swap, Q confirm | accuracy (void) | already shadow-validated (void Brier walk-forward z −3.3); promote with Blaine's yes after one forward slate with ≥ 1 flagged void and 0 swapped-leg voids |
| G3 width > 5¢ / bid < 0.30 | accuracy | forward hit − ask on blocked vs passed legs, t ≥ 3.0, ≥ 300 blocked legs, untouched holdout |
| G4 direct sharp veto | accuracy | needs a stored `book_last_update`; ≥ 300 vetoed legs; forward t ≥ 3.0 on (hit − ask) passed minus vetoed; counted in the multiple-testing ledger |
| G5 drift block | accuracy | CLA-640 evidence plus forward t ≥ 3.0 on refreshed-vs-pool drift legs |
| SCR-1 boost lead | boost | forward t ≥ 3.0 at decision time (not post-news), ≥ 30 team-games, 96¢+ `*PROT` only, holdout untouched |

Every tested version (the three start-source orders, the ESPN offset, the four width/bid thresholds) goes into the multiple-testing ledger. Two variants were tried this run: start order with ESPN first, which was rejected because ESPN is 10 min early versus tip, and Odds API first, which was kept.

---

## 9. Limitations and integrity notes

### 9.1 Limits
- The outcome evidence this run is one slate (Dec 26, 65 graded pool legs), so every new accuracy number in §2.6 is descriptive. The census and code findings (§2.1–2.5, §6) do not depend on outcomes.
- The tracker results grade `*PROT` legs through the standard series, so protected exits count as the standard outcome. That affects 3 legs here.
- I did not check start times for the Dec 26 NHL late games on the D26LATE tickets.
- Odds API book age was measured on one fetch (Dec 28 04:31 PT). Earlier fetches are overwritten, so the book-age gap when fetches failed is inferred from code, not measured.
- No web access. The Odds API plan facts come from `research/FREE_ODDS_SOURCES.md:225-243`.

### 9.2 Holdout disclosure
While checking the D26LATE tickets (§2.5) I ran a `grep` on the tag `D26LATE` in `data/real_kalshi_combos.jsonl`. It also printed the `leg_grades` row for `D26LATE_BIG_PROT_5`, a ticket placed Dec 26 at 21:09 PT whose legs are mostly on **Dec 27 games**. That output showed per-game hit/miss counts for Dec 27 legs. I did not use them in any analysis, table, threshold or test in this report, and nothing here depends on them. Future runs should pipe tag greps through a select on `event == "combo_fill"` and a ticker-date filter before printing (the memory notes record the same trap from CLA-396).

### 9.3 Commands refused by the session
- A `cd … && jq …` compound with a write was refused as cd-plus-write. I re-ran it with absolute paths.
- A multi-command call that included `git -C … log` was refused. I needed it only for last-commit dates on the reference files, and the line numbers above are pinned to the 06:30 PT line counts instead.
- The architect write guard (`research/claude_architect/write_guard_hook.py`) blocked a memory-note write outside `reports/`. An earlier `echo >>` had already appended an index line to the user memory `MEMORY.md`, and removing that line was refused. The line now points to a missing file. The note's content is saved as `CLA-649_scripts/MEMORY_NOTE_cla649.md`; either move it to the indexed path or delete the last `MEMORY.md` line.

---

## 10. Files

`research/claude_architect/reports/CLA-649_scripts/`:
- `p1_pool_run_census.py` → `p1_runs.jsonl` (88 runs), `p1_pool_legs.jsonl` (24,577 rows)
- `p2_odds_cache_book_age.py` → `p2_book_age.json`
- `p3_dec26_pool_outcomes.py` → `p3_dec26_legs.jsonl` (147 legs, 65 graded)
- `cla649_source_status.py` (prototype, executed) → `shadow_lag0.jsonl`, `shadow_lag15.jsonl`
- `test_cla649_source_status.py` (14 tests, pass)

All scripts are read-only on repository inputs and write only into this folder.
