# CLA-708 — Implementation prototype: follow-through on CLA-674 (Live and Sharp-Market Integration, CLA-650 "Not found"), pass 2

Claude Architect, worker 2 · 2026-12-28, about 07:48–08:15 AM PT · research, spec and prototype only. No bets, no RFQs, no production edits, no daemon restarts, no commits. Research-only hold of Dec 27 applies.

**What this pass adds.** CLA-674 retired S650-1 and wrote the `cla674.found_live.v2` spec, but three of its pieces had no test behind them, and its prototype was unexecuted with three hand assertions. This pass:

- **backtests the G12 news re-quote rule on placed legs** for the first time, by joining 5,725 placed NBA prop legs to ESPN Out/Doubtful news times;
- **measures whether G12 can fire at all** with the news feed we actually archive;
- **runs the gate forward in shadow over all 88 saved prewarm pools** (Dec 26 19:19 → Dec 28 04:31 PT; 24,577 pool legs × 3 placement delays). These are decision-time metadata, and no Dec 27+ result was opened;
- ships **`cla708.found_live.v3`**. It has a jq stage that ran on real pools, a Python port, a 186-row parity fixture produced by the jq stage, 25 unit tests and consumer adapters for the parlay builder, the Dabble 16-leg builder and the pre-bet audit.

**Holdout.** Outcomes come only from `CLA-650_scripts/j650.jsonl` (placed legs, games Dec 3–26). Pools from Dec 27–28 were read for gate firing rates only: no `y`, no settlement and no fill rows.

**Method.** Every number comes from a one-line inline `jq` program; the bodies are in `CLA-708_scripts/README.md`. Residual = hit − price (`y − p2`, with `p2` = placer mid → ask → tracker mid). SEs are clustered by game. `python3` needed approval in this runner, so **the Python port and its tests were not executed**. The jq stage is the reference implementation, and the parity test checks the port against its output row for row.

---

## 1. Executive summary

1. **G12's "news not absorbed → REPLACE" premise is not supported.** On placed NBA prop legs (85–97¢), some legs' last tracker quote came *before* the teammate news. Those legs hit at or above price: YES −0.9 pp (n 26, 14 games), NO +2.5 pp (n 75, 17 games). The legs with an absorbed quote were −0.5. v3 keeps G12 as a **REQUOTE** trigger (fetch the orderbook again and price at the new mid) and **drops the REPLACE branch**. The only REPLACE left is the void-insurance case where the leg's own player is listed Out.
2. **G12 cannot fire with our archived news feed.** ESPN label snapshots are a median **119 min** apart, and we see a news item a median **128 min** after ESPN's note time. Only 28 of 309 notes (9%) were seen within 20 minutes. Across the 83 pools that had news coverage, **0** NBA prop legs had news under 20 minutes old. Kalshi absorbs news in 10–20 min (CLA-114), so we see news after the market has already priced it, and `p_leg = mid` is the right default. G12 only becomes live if a news feed polled every ≤ 5 min is wired in. That is a data-engineering task, not an alpha task.
3. **New lead, S708-1, ranking only: \*PROT floors placed while a teammate is on a fresh Out run.**
   - Placement level: hit 82.2% at a mean price of 90.0¢, **−7.8 pp** (SE 3.5, n 371, 24 games). The same placed floors with no teammate news are −0.2 (n 1,055).
   - The effect is much smaller once each contract is counted once: **−3.9 pp** (SE 2.7, n 135, z −1.4), against −1.2 with no news.
   - A contract-level walk-forward offset gives **ΔBrier +0.0006, z 0.4** (n 86, 16 games). That is no probability signal.
   - STD (non-PROT) YES props with news are +0.9, and NO ceilings with news are +0.1.
   - At 96¢+, the price where \*PROT floors should live, news legs went **8 for 8**.
   - Read: this is a selection effect, from picking the "next man up" floor (consistent with CLA-672's low-creator −8.0), not a mispriced market. v3 tags these legs `S708_1…rank_last`. The tag breaks ties toward other players and **never changes p**.
4. **Real pools contain legs that are well into play but labelled `pregame`.** In 7 of 88 pools, **29 \*PROT floors** had only Kalshi's `occurrence_datetime` as their start time. After the −3 h correction (CLA-649), they had started **147–179 minutes before** the pool was built, yet the pool said `pregame`. 25 of them were priced 85–97¢. Under today's code, the placer and `preplacement_gate` would treat them as pregame (CLA-674 §3). Another **93 rows** in three Dec 26 builds had a null `start_source` and a start within 3 h; those can carry the same 3-hour-late fallback. v3 does three things:
   - fixes the start-time precedence (Odds API commence > pool `start_utc` > Kalshi occurrence − 3 h);
   - recomputes phase at placement time;
   - **fails closed (`GSU`)** when a start not from the Odds API falls within 3 h of placement. That blocks **122 rows at build time**, exactly the 122 false-pregame rows that sibling CLA-704 found independently on the same 88 pools.
5. **Phase flips scale with placement delay.** If a leg is placed 15 minutes after the pool build, **568 of 24,577** pool legs (2.3%) change from pregame to live. NFL accounts for 202 of them, and those become hard blocks under G4n. At 30 minutes, 1,135 legs flip (4.6%). With `--loop --interval-min 15`, the placer must recompute phase. The pool's stored phase is not enough.
6. **Shadow action rates, in band (85–97¢, NCAAB excluded, placement at build time; n 16,734):**
   - BLOCK + REPLACE **8.1%**. REPLACE is 4.6%, NFL in-play G4n blocks are 3.0% (100% of NFL live legs), and other blocks are 0.5%, mostly GSU.
   - Excluding the intended NFL in-play block, the action rate is **5.1%**, at CLA-674's ≤ 5% target.
   - By segment: NBA pregame REPLACE 3.8%; NFL pregame 11.7% (\*PROT floors on players with no model row); NHL pregame BLOCK 1.8% (GSU) and REPLACE 0%.
7. **Prototype defect fixed.** In CLA-674's v2, a REPLACE could override a hard block, so an NFL in-play prop with no model row was "replaced" instead of blocked. v3 uses the precedence **BLOCK > REPLACE > REQUOTE > PASS**. Freshness problems (stale ask, stale booster payload, news) are now REQUOTE actions rather than blocks.
8. **Promotion: none.** Ledger: 52 tests in this brief, 174 cumulative with CLA-650 and CLA-674. The smallest clustered p is about 0.025, against a Holm threshold of about 0.00096. The audit changes in v3 are correctness fixes and need 3 shadow slates plus Blaine's yes.

---

## 2. Inputs

| Input | Rows | Use |
|---|---:|---|
| `CLA-650_scripts/j650.jsonl` | 10,953 placed legs (Dec 3–26) | outcomes, `p2`, placement `ts`, `lead`, tracker `age`/`nq` |
| `CLA-646_scripts/nba_out_events.jsonl` | 420 ESPN Out/Doubtful run starts (Dec 1 → Dec 27 19:16 UTC) | news time `e` (ESPN note time when available), our snapshot time `snap`, `run_end` |
| `data/prewarm_pool/pool_2026*.json` | 88 snapshots, 24,577 legs | decision-time evidence fields only |

Derived files are listed in `CLA-708_scripts/README.md`. The main ones are `j708n.jsonl` (5,725 placed NBA prop legs with news fields), `pools_news.jsonl`, `shadow_v3_pools.jsonl` (73,731 shadow rows) and the fixtures.

Sports: placed-leg tests are NBA only, because the ESPN news extract is NBA only. The pool shadow covers NBA, NFL, NHL and NCAAF; the saved pools contain no MLB and no NCAAB.

---

## 3. G12 backtest on placed legs

### 3.1 Join

For each placed NBA prop leg at placement time T, the join finds:
- the newest **teammate** Out/Doubtful run start with `e ≤ T`, `e ≥ T − 24 h` and the run still active at T − 6 h (the CLA-646 definition);
- whether the leg's **last tracker quote** (`T − age`) came after the news (absorbed), before it (unabsorbed), or did not exist (blind);
- whether the leg's **own player** was on such a run before or after placement.

### 3.2 Coverage

| Quantity | Value |
|---|---:|
| Placed NBA prop legs with price and placement time | 5,725 (93 games) |
| … with teammate news in the previous 24 h | 2,139 (82% of them already visible in our snapshot at T) |
| … news ≤ 20 min old at placement | **38 legs, 6 games** (11 visible in our snapshot) |
| Own player Out/Doubtful **before** placement | **0** |
| Own player listed **after** placement, before tip | **0** |
| Own player listed 2–12 h after placement (after tip where tip is known: in-game injuries or next-game listings) | 17 placements, 7 players, 4 misses |

The pool's injury filter already keeps out players listed Out. No own-player event fell between placement and a known tip, so none of these is a pregame-gate problem. The 4 misses are 3 Dec 18 PHX legs on one player who was hurt in the game, plus one Dec 12 ORL rebound leg.

### 3.3 News recency, 85–97¢

| Teammate news age at placement | n | Games | Hit % | Mean price % | Residual pp (SE) |
|---|---:|---:|---:|---:|---:|
| ≤ 20 min | 29 | 5 | 86.2 | 88.9 | −2.7 (6.9) |
| 20–60 min | 114 | 12 | 86.8 | 90.1 | −3.3 (6.7) |
| 60–240 min | 339 | 23 | 87.0 | 89.8 | −2.8 (2.9) |
| > 240 min | 1,069 | 47 | 88.8 | 89.9 | −1.1 (1.8) |
| none | 2,587 | 78 | 90.3 | 90.0 | +0.3 (1.0) |

The cost does not concentrate in the 20-minute window that G12 targets. It is spread across the whole post-news day. By side, NO is flat (+0.1 with news, n 944, against +0.6 without). YES with news is the negative cell (§4).

### 3.4 Absorption (news ≤ 240 min, 85–97¢)

| Quote state at placement | All: n / residual (SE) | YES | NO |
|---|---|---|---|
| Absorbed (quote at or after the news) | 230 / −0.5 (3.7) | 180 / +1.1 (2.7)\* | 655 / +0.4 (2.9)\* |
| **Unabsorbed (quote before the news)** | 93 / **+0.8 (4.8)** | 26 / −0.9 (6.7)\* | 75 / +2.5 (4.3)\* |
| Blind (no tracker quote before placement) | 159 / −8.6 (5.1) | 401 / −7.1 (3.4)\* | 214 / −1.6 (3.3)\* |

\* Side columns use the full 24-hour news window.

**Read.** An unabsorbed quote is not a loss signal. The negative cell is **blind**: legs the tracker never quoted, which are mostly \*PROT floors (the tracker does not log most PROT series). So G12's REPLACE-if-unabsorbed rule would act on the wrong legs. **v3 drops it.**

---

## 4. S708-1: \*PROT floor with a teammate on a fresh Out run

### 4.1 Cells (85–97¢)

| Cut | n | Games | Hit % | Mean price % | Residual pp (SE) |
|---|---:|---:|---:|---:|---:|
| PROT floor, no teammate news | 1,055 | 32 | 90.1 | 90.3 | −0.2 (1.6) |
| **PROT floor, teammate news** | **371** | **24** | 82.2 | 90.0 | **−7.8 (3.5)** |
| STD YES prop, no news / news | 402 / 236 | 61 / 46 | 90.0 / 90.3 | 89.5 / 89.3 | +0.5 / +0.9 |
| NO ceiling, no news / news | 1,130 / 944 | 74 / 54 | 90.5 / 90.0 | 89.9 / 89.9 | +0.6 / +0.1 |
| PROT news, price < 96¢ | 363 | 24 | 81.8 | 89.9 | −8.1 (3.6) |
| PROT news, price ≥ 96¢ | 8 | 4 | 100 | 96.8 | +3.2 |
| PROT no news, price ≥ 96¢ | 60 | 10 | 100 | 96.4 | +3.6 |
| **PROT news, contract level** | **135** | 24 | 85.9 | 89.9 | **−3.9 (2.7)** |
| PROT no news, contract level | 313 | 32 | 88.8 | 90.0 | −1.2 (1.6) |
| PROT news, one teammate event / two or more | 240 / 131 | 17 / 10 | 85.8 / 75.6 | 90.2 / 89.8 | −4.3 (4.3) / −14.2 (6.9) |
| Leave-one-game-out range (placement level) | | | | | −8.9 to −5.8 |

By news age: ≤ 60 min −9.0 (n 15), 60–240 −10.6 (n 100), 4–12 h −5.3 (n 110), 12–24 h −7.7 (n 146).

By date: Dec 21 −13.0 (n 160), Dec 22 +8.9 (16), Dec 23 −2.3 (120), Dec 25 +8.9 (9), Dec 26 −11.6 (66).

### 4.2 Why the placement-level number overstates it

Many tickets reuse the same contract. In the top game (Dec 26 MEM–LAC), 63 placements come from only 12 contracts, so 14 placement misses are just **2 contract misses**. Dec 21 PHX–MIN: 13 placement misses, 3 contract misses. Dec 21 DEN–LAC: 12 and 4. Counting each contract once brings the effect down to −3.9 against −1.2, a difference of about −2.7 pp with SE ≈ 3.1.

### 4.3 Walk-forward (contract level, prior dates only)

| n test | Games | Brier p2 | Brier p2 + δ | ΔBrier (p − q) | z | δ range |
|---:|---:|---:|---:|---:|---:|---|
| 86 | 16 | 0.1089 | 0.1083 | +0.00058 | **0.4** | −0.033 to −0.022 |

The offset is pointed the right way but adds no measurable skill. **Decision:** S708-1 is a **ranking-only tie-break**. When two candidates for a slot have equal mid, the leg whose teammate is newly out goes last. It is never a haircut and never a boost. It complements CLA-672's `S2_LOW_CREATOR_NO_INHERIT` ("do not pick a low-creation teammate as the next-man-up YES leg") and gives the pre-bet audit a field to count. Re-test it at the contract level after the Backtest 05 sequence opens the Dec 27+ holdout.

---

## 5. Forward shadow over 88 pools (decision metadata, no outcomes)

### 5.1 Decisions by placement delay

| Delay after build | BLOCK | REPLACE | REQUOTE | PASS | Phase flips (NBA / NFL / NHL / NCAAF) | Live legs |
|---|---:|---:|---:|---:|---|---:|
| 0 min | 1,040 | 1,500 | 134 | 21,903 | 29 (28 / 1 / 0 / 0) | 2,493 |
| 15 min | 1,381 | 1,471 | 21,725 | 0 | 568 (351 / 202 / 7 / 8) | 3,032 |
| 30 min | 1,535 | 1,451 | 21,591 | 0 | 1,135 (743 / 356 / 28 / 8) | 3,599 |

GSU blocks: 122 at delay 0 (29 Kalshi-occurrence, 93 null-source); 262 at 15 and 30 min.

At 15+ minutes, every surviving leg is REQUOTE by design. A pool ask older than 300 s pregame or 60 s in play must be fetched again before placement. That is CLA-674's "the orderbook GET is mandatory", now made explicit.

### 5.2 Rule firing at delay 0 (24,577 legs)

| Rule | Type | Count | Note |
|---|---|---:|---|
| G8 steam not evaluated | note | 24,577 | pools carry no steam; tracker join needed at placement |
| R96 \*PROT under 96¢ | note | 15,311 | 62% of all pool legs; supply limit (CLA-672) |
| G10s non-prop missing model p | note | 8,417 | p = mid |
| S708-1 PROT after teammate Out | rank note | 3,280 | 26.6% of NBA \*PROT rows; 247 of 764 at ≥ 96¢ |
| G6x NHL goalie input missing | note | 2,387 | pools have no goalie field; BP-85 gate must supply it |
| G10 prop missing model p | REPLACE | 1,634 | |
| G3 injury not found | REPLACE | 1,482 | model-file source (CLA-674) |
| G4n NFL in play | BLOCK | 919 | |
| GSU start not from the Odds API and within 3 h | BLOCK | 122 | 29 Kalshi-occurrence + 93 null-source; matches CLA-704's 122 |
| ST start source missing (start_utc used) | note | 505 | three Dec 26 builds (19:19–19:22 PT) with a null `start_source` field |
| ST Kalshi occurrence (−3 h applied) | note | 169 | 29 of them flip to live (§5.4) |
| G5 booster payload not found | REQUOTE | 141 | boosters with null `sharp_age_min` |
| PH phase flip since build | note | 29 | all Kalshi-occurrence starts |
| G12 news < 20 min / GO own player out | REQUOTE / REPLACE | **0 / 0** | §6 |

### 5.3 In-band action rates (delay 0, mid 85–97¢, NCAAB excluded)

| Sport \| phase | n | BLOCK % | REPLACE % |
|---|---:|---:|---:|
| NBA \| pregame | 10,038 | 0.1 | 3.8 |
| NBA \| live | 770 | 3.2 | 2.9 |
| NFL \| pregame | 3,162 | 0.2 | 11.7 |
| NFL \| live | 508 | **100** | 0 |
| NHL \| pregame | 1,731 | 1.8 | 0 |
| NHL \| live | 246 | 0 | 0 |
| NCAAF \| pregame | 279 | 1.4 | 0 |
| **All** | 16,734 | 3.5 | 4.6 |

Overall BLOCK + REPLACE is 8.1%. Without the intentional NFL in-play block it is 5.1%, at CLA-674's ≤ 5% target. The non-NFL blocks are almost all GSU. NBA live BLOCK (3.2%) is the mis-phased late-game floors. NFL pregame REPLACE (11.7%) is \*PROT floors on players with no model-file row. Those REPLACEs cost NFL floor supply. CLA-105 and CLA-691 already show NFL floors underperforming late in the season, so the supply loss is acceptable.

### 5.4 The mis-phased legs

| Pools | Games | Legs | Corrected minutes to start | Mid range | In band |
|---|---|---:|---|---|---:|
| Dec 26 19:27, 19:45; Dec 27 15:12, 17:29, 17:44, 17:58, 20:29 | 26DEC26 DETCHI, PHXDAL, WASMIN (NFL); 26DEC27 BKNNYK, MEMLAL, MILORL, OKCHOU, PHILAC, UTASAC, WASCLE | 29 \*PROT floors | −179 to −147 | 0.935–0.985 | 25 |

These legs were deep into the second half while labelled `pregame`. Under today's code, the pregame-only rules would run on them and the live rules would not. In v3 all 29 are **BLOCK** (GSU). Without GSU, only the −3 h shift would apply: 12 would PASS as live legs with a fresh ask, 16 would be REPLACE (no model p) and 1 BLOCK (NFL). The 93 null-source rows within 3 h of start get no shift, so only GSU catches them. That is why v3 fails closed, as CLA-704 recommends, instead of trusting the shift alone. CLA-704 also proposes an as-of, cross-build per-game commence cache. That cache would let most GSU legs become verifiable instead of blocked, and it should feed `start_of()`. Note that v3 does not yet apply CLA-700's in-play width rule (tight in-game mid calibrated, non-tight −8.8 pp). If CLA-700 is approved, it should compose here as one more hard rule on `phase_place == "live"`.

---

## 6. Why G12 does not fire: feed cadence

| Quantity | Value |
|---|---|
| ESPN label snapshots (Dec 1–27) | 88 |
| Gap between snapshots: median / p10 / p90 | **119 / 30 / 1,369 min** |
| Detection lag (`snap − e`, 309 events with a note time): median / p10 / p90 | **128 / 21 / 977 min** |
| Events seen ≤ 20 min after the ESPN note | 28 (9%) |
| Pool NBA prop rows with news < 20 min at build | **0** of 12,352 |

Kalshi lags ESPN by 10–20 min (CLA-114). We lag ESPN by about 2 hours. So by the time we see a news item, the mid has already moved, and the post-news mid is the right price (CLA-645, CLA-672). G12 adds value only if `research/live_snipe` gets an injury poller at ≤ 5 min cadence that writes `(team, player, tier, e, seen_utc)`. Until then G12 stays in the spec as a REQUOTE hook and is expected to fire 0 times.

---

## 7. Specification: `cla708.found_live.v3`

### 7.1 Decision precedence

**BLOCK > REPLACE > REQUOTE > PASS.** `p_leg` is always the mid: the pool mid in shadow, the post-requote mid in production. No evidence state raises p, the rung or the stake.

### 7.2 Rules

| Rule | Condition | Action | Change vs v2 |
|---|---|---|---|
| G0 | sport ∉ {NBA, NFL, NHL, NCAAB, NCAAF, MLB} | BLOCK | — |
| G0n | NCAAB leg | BLOCK (no NCAAB on live tickets) | **new** (v2 let NCAAB pass) |
| G1 | ticket request payload `protected_picks` is not `true` | BLOCK ticket | — (`ticket_check`) |
| G2 | YES player prop whose series does not end in `PROT` | BLOCK | — |
| G2p | YES player prop with `protected != true` | BLOCK | **new** (flag and series checked separately, CLA-672 D2) |
| G4n | NFL and `phase_place == live` | BLOCK | now dominates REPLACE |
| G6 | NHL pregame, `goalie_state` given and not FOUND_FRESH | BLOCK; missing input → note G6x | split: offline pools carry no goalie field |
| G7 | `steam60 < −0.0399` and sharp not the same way | BLOCK | — |
| GA | no ask | BLOCK | **new** |
| GS | no start time from any source | BLOCK (phase cannot be computed) | **new** |
| GSU | start not from the Odds API and raw start − t_place < 3 h | BLOCK (fail closed, CLA-704 START_UNVERIFIED) | **new** |
| G3 | prop, pregame, `model_p` null **and** `injury_status` null | REPLACE (switch player) | — |
| G10 | prop with `model_p` null | REPLACE | — |
| GO | own player on a fresh ESPN Out/Doubtful run | REPLACE | **new** (void insurance) |
| G12o | own-player news < 20 min | REPLACE | kept |
| G4 | live and ask age > 60 s | REQUOTE | was BLOCK |
| GQ | pregame and ask age > 300 s | REQUOTE | **new**, explicit |
| G5 | booster and Odds API payload age > 30 min (or missing) | REQUOTE (one re-fetch; still stale → BLOCK) | was BLOCK |
| G12 | any news < 20 min | REQUOTE; price at post-news mid | the "not absorbed → REPLACE" branch is **removed** (§3.4) |
| R96 | \*PROT YES mid < 0.96 | note | unchanged research rule |
| G10s | non-prop, `model_p` null | note; p = mid | — |
| G8 | `steam60` missing | note | — |
| PH | `phase_build ≠ phase_place` | note | — |
| ST | start source ≠ Odds API commence | note; Kalshi occurrence shifted −3 h | **new** precedence |
| S708-1 | \*PROT floor, teammate news ≤ 24 h | ranking note: last among equal-p candidates | **new**, never a p change |

**Start-time precedence.** Use `start_utc` when `start_source == "odds_api_commence"`; otherwise `sharp_commence_utc`; otherwise `start_utc`. If the source is `kalshi_occurrence_datetime(unreliable)`, subtract 3 h. Phase at placement is `live` iff `t_place ≥ start`.

**Ceiling and replacement rule.** `replacement_candidates()` returns only legs with the same class, same sport and **same rung**, a **different player**, and decision PASS. It never returns a tighter rung on the same player (CLA-306). If the safer rung is at its exposure cap, the builder takes the next player from this list.

### 7.3 Reference implementation

- `CLA-708_scripts/stage_v3.jq` is a one-line jq program that reads one pool object per input and emits one row per leg × delay (0, 15, 30). It ran on the 88 saved pools (`shadow_v3_pools.jsonl`).
- `CLA-708_scripts/cla708_found_live_v3.py` is a stdlib port with the same output: `evaluate_leg`, `evaluate_pool` and `enrich_pool_with_news`. Its CLI is `python3 cla708_found_live_v3.py --pool data/prewarm_pool/latest_pool.json --events …/nba_out_events.jsonl --delays 0,15 --out shadow.jsonl`. It makes no network calls and has no order path.

Pseudocode for the production hook (shadow first):

```
rows = evaluate_pool(enrich_pool_with_news(pool, news_events), delays=[minutes_since_build(pool, t_place)])
for r in rows:
    if r.decision == "REQUOTE": r = re-run evaluate_leg on a fresh orderbook GET / Odds API fetch (delay 0)
    if r.decision == "REPLACE": r = replacement_candidates(rows, r)[0]            # same rung, other player
    if r.decision == "BLOCK":   drop the leg; rebuild the rung from parlay_builder_view(rows)
audit = ticket_check(order_request, final_rows)                                  # G1 from the REQUEST payload
write final_rows + audit to the immutable pre-bet snapshot
```

### 7.4 Shadow output schema (one JSONL row per candidate leg × placement time)

```
{
  "schema": "cla708.found_live.v3",
  "pool_generated_pt": str, "delay_min": int, "t_place_utc": str,
  "ticker": str, "side": "yes"|"no", "sport": "nba"|"nfl"|"nhl"|"ncaab"|"ncaaf"|"mlb",
  "cls": "PROT_FLOOR_YES"|"STD_PROP_YES"|"PROP_CEILING_NO"|"ALT_SPREAD_NO"|"TAIL_TOTAL_NO"|"TEAM_TOTAL_NO"|
         "TOTAL_FLOOR_YES"|"SPREAD_YES"|"MONEYLINE_YES"|str,
  "game_key": str|null, "player": str|null, "series": str|null, "rung": num|null,
  "phase_build": "pregame"|"live"|null, "phase_place": "pregame"|"live",
  "start_source": "odds_api_commence"|"odds_api_commence_sharp"|"kalshi_occurrence_minus3h"|"none"|str,
  "minutes_to_start": float|null,
  "ask": float|null, "bid": float|null, "mid": float|null, "model_p": float|null, "injury_status": str|null,
  "evidence": {
    "ask":        {"state": "FOUND_FRESH"|"FOUND_STALE"|"NOT_FOUND", "age_s": int, "source": "pool"|"orderbook_get"},
    "bid":        {"state": ...},
    "injury":     {"state": ...|"NA", "source": "model_file"|"report"|null},
    "model_p":    {"state": ...},
    "sharp_game": {"state": ...|"NA", "age_min": float|null},
    "news":       {"teammate_age_min": int|null, "any_age_min": int|null, "own_listed_out": bool|null, "source": str|null}
  },
  "blocks": [str], "replace_reasons": [str], "requote_reasons": [str], "notes": [str],
  "decision": "BLOCK"|"REPLACE"|"REQUOTE"|"PASS",
  "p_leg": float|null, "p_source": "mid"|"mid_post_requote",
  "graded": null            // post-mortem join fills {"y": 0|1, "graded_at": str}
}
```

Ticket-level audit row (`ticket_check`), schema `cla708.found_live.v3.ticket`: `label`, `n_legs`, `decisions`, `blocks` (G1 / LEG_BLOCK / G0n), `needs_requote`, `needs_replace`, `phase_flips`, `start_source_notes`, `ok_to_place`, `p_ticket_mid`.

### 7.5 Consumers

| Consumer | Reads | Rule |
|---|---|---|
| Parlay builder | `parlay_builder_view(rows)` | Takes PASS and REQUOTE legs (`needs_requote` true means fetch again before use), never BLOCK or REPLACE, never NCAAB. Ordered by `rank_key` (p desc, S708-1 last on ties). |
| Dabble 16 | `dabble16(rows)` | Exactly 16 PASS legs, one per player or ticker, core sports, no NCAAB. Raises if fewer than 16 qualify, so a short slip is never silently shipped. NHL slates: run after the ~2:30 PM PT goalie report, with `goalie_state` filled in. |
| Pre-bet audit | `ticket_check(order_request, rows)` + rows | G1 from the order request payload (the fill rows lack `pp` on 162 of 232 historical tickets, CLA-674 §7). Logs phase flips and start-source notes. |
| Post-mortem | rows + `graded` | Join on `ticker`, `side`, `t_place_utc`. Re-test S708-1 at the contract level on the forward slates. |

### 7.6 Tests

`test_cla708_found_live_v3.py` holds 25 tests:
- **Parity:** all 186 fixture rows must equal the jq output. The fixture is 62 real pool legs, one per decision signature, × 3 delays. It covers 15 distinct rule codes and splits BLOCK 76 / REPLACE 22 / REQUOTE 57 / PASS 31.
- **GSU cases:** the Kalshi-occurrence leg 90 min before its raw start → BLOCK; a null-source start 60 min out → BLOCK; the same leg 7 h out → PASS with an ST note.
- **Hand cases:** jq-compatible rounding and timestamp offsets; the one-sided mid; the NFL in-play no-model prop → BLOCK (the v2 defect); the Kalshi-occurrence −3 h flip (minutes to start −90.0); a phase flip at +15 min → REQUOTE; G3 + G10 → REPLACE; non-prop no model → PASS with G10s; booster stale payload → G5 REQUOTE; non-PROT YES → G2 BLOCK; NCAAB → G0n; out-of-scope sport → G0; steam against ± sharp confirmation; news < 20 min → REQUOTE + S708-1; own player Out → REPLACE; no start → GS BLOCK.
- **Consumers:** Dabble exactly 16; Dabble raises at 15; replacement on the same rung with another player; S708-1 tie order; G1 from the request payload; the parlay view excludes BLOCK and REPLACE.

**Status: not executed in this session.** Run `python3 -m unittest test_cla708_found_live_v3 -v` from `CLA-708_scripts/` before any use.

---

## 8. Promotion criteria and multiple testing

**Ledger** (`CLA-708_scripts/multiple_testing_ledger.jsonl`): 52 tests in 6 families, 174 cumulative with CLA-650 (69) and CLA-674 (53).
- The smallest clustered p in this brief is about 0.025 (the PROT news drill cells).
- Holm needs p < 0.05/52 ≈ 0.00096.
- The binomial stratified estimate for YES news (−5.6, SE 1.6) is not game-clustered. It shrinks to −3.9 (SE 2.7) at contract level.
- **0 promotions.**

**S708-1 as a probability offset** (not proposed). If it is ever proposed, the standing bar applies: paper test on single contracts; a forward walk-forward at contract level after the Backtest 05 sequence opens Dec 27+, with ΔBrier > 0 and game-clustered z ≥ 3.0; ≥ 300 forward contracts and 40 games; Holm across the cumulative ledger; Blaine's sign-off. As a ranking tie-break it changes no probability, but it still needs Blaine's yes before it touches a live builder.

**v3 audit changes** (precedence fix, G0n, G2p, GA, GS, start precedence and phase recompute, REQUOTE semantics, G12 REPLACE removed, GO). Shadow on 3 live slates, then report:
- (a) BLOCK + REPLACE per sport × phase. Target ≤ 5% in band outside NFL in-play; the pool shadow gives 5.1% (4.6% REPLACE + 0.5% blocks, mostly GSU). A commence cache (CLA-704) should take the GSU part toward 0.
- (b) The hit residual of REPLACE'd legs against their replacements. Expect about 0; drop the rule if replacements are worse by more than 2 pp at n ≥ 300.
- (c) The phase-flip count by delay, and the count of Kalshi-occurrence legs placed.
- (d) Zero `p_leg` changes except post-requote mids.
- (e) The Dabble builder never ships ≠ 16 legs.

Then Blaine decides. Today `fast_parlay_placer` and `preplacement_gate` trust the pool phase. Changing that is a production edit and needs his explicit yes.

---

## 9. Impact on winning each parlay leg

| Lane | Effect |
|---|---|
| Protected star floors (\*PROT YES) | Most direct effect: the 29 mis-phased late-game floors, and the 93 rows with a null start source near tip, are now blocked (GSU) instead of being placed as pregame. S708-1 orders "next man up" floors last on ties. At 96¢+ the news cell went 8/8, so the 96¢ rule remains the main accuracy lever and S708-1 should not cut supply there. |
| Right-tail breakouts | No change. Teammate absence is priced on NO ceilings (+0.1) and STD YES (+0.9). Use the post-news mid. |
| Tail-total / spread boosters | G5 becomes REQUOTE: refetch the Odds API payload, then decide. 141 pool boosters lacked any sharp age. Boosters are never blocked only for missing model p (G10s). |
| Dabble 16 | Exactly-16 enforcement in code. GO and G3 REPLACE use the same-rung, other-player list. Expected accuracy change about 0; fewer scratch voids. |
| Combo multiplier efficiency | The v3 in-band action rate of 5.1% (outside NFL in-play) preserves rung structure. Freshness problems re-quote instead of dropping legs, so a stale pool no longer costs legs. |
| Pre-bet / post-mortem audit | Main gain. Every row records start source, phase at build and at placement, which evidence was found, fresh or stale, and why it was blocked, replaced or re-quoted. G1 reads the request payload. |

---

## 10. Limitations

- News times come from ESPN label snapshots. Their ~2 h detection lag is the main reason G12 cannot be tested at the 20-minute scale; only 38 placed legs (6 games) fall in that window.
- The placed-leg panel reuses contracts across many tickets. Every S708-1 conclusion rests on the contract-level cells (§4.2–4.3), not the placement-level −7.8.
- Pool shadow decisions use pool fields as evidence: ask age = delay, no orderbook GET, no tracker steam, no goalie input. G6, G7 and G8 are therefore notes in the shadow. Rates are per pool row, and the 88 snapshots overlap heavily, so they are not 24,577 independent legs.
- The −3 h Kalshi-occurrence correction rests on CLA-649. Only one pool (Dec 26 19:27 PT) also had Odds API-sourced legs for the same games (DET–CHI, PHX–DAL, WAS–MIN). There, the corrected start came 10–11 min *earlier* than the Odds API commence time: −147 min against −137. So the correction slightly over-shifts, but either source puts those games more than two hours into play. The correction has not been checked against an official schedule. It is a fallback only; Odds API commence always takes precedence.
- No Python ran. The jq stage is the reference, and the port's agreement with it is asserted by tests that have not yet been run.
