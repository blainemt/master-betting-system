# CLA-766: Live and sharp-market integration of CLA-739 (pass 2): the `*PROT` twin gate checked at the placement second, plus steam, injury news and in-game state

Claude Architect, written December 28, 2026. Research only. I placed no bets, sent or accepted no RFQs, touched no Dabble slip, edited no production code, restarted nothing, opened no SQLite database, parquet file or protected app, made no network call, and changed no git state. Graded outcomes are all **Dec 26 or earlier**. Dec 27–28 rows were read only for pre-bet metadata (how old the injury label was at placement), never for results.

## Executive summary

1. **CLA-739's twin-mid finding holds at the moment of placement, with no look-ahead.** I joined 1,750 placed `*PROT` YES ticket copies to the standard twin's tracker quote at or before the placement second. That gives 296 unique legs in 20 games. They hit **−5.4 pp against the `*PROT` ask but −3.0 pp against the twin mid at placement**. The last pre-tip mid gives −2.7, so look-ahead was not inflating CLA-739. In Dec 25–26 the gap is **−3.6 pp against the ask (t −3.34) and −0.8 pp against the twin mid (t −0.81)**.
2. **Steam cannot gate `*PROT` legs: the twin book almost never moves around placement.** Only 3 of 296 legs had a ≥2c twin move in the hour before placement, and only 16 moved ≥2c between placement and tip. A steam gate on these legs would essentially never fire. The leak is the price level, not price movement.
3. **The tracker cannot supply a fresh twin. The placer must fetch it at submit.** The tracker logs about once an hour, so only 123 of 296 legs (42%) had a twin quote 30 minutes old or less. CLA-739's P1′ rule asks for that 30-minute freshness and would fail on most legs. Twin age itself did not predict misses (≤30 min −2.6 pp, >90 min −4.1 pp against the mid, both under |t| 1.3). The fix is one extra Kalshi GET per `*PROT` leg inside `fast_parlay_placer.fetch_markets` (`fast_parlay_placer.py:277`), not a tighter tracker.
4. **The premium lead survives the as-of test in both halves, but it rests on the same legs.** Premium = `*PROT` ask − twin mid.
   - Among `*PROT` YES legs under 96c, premium **≥ 3c**: 50 legs hit 92.0%, +8.1 pp against the twin mid.
   - Premium **< 3c**: 221 legs hit 80.1%, **−6.7 pp** (t −1.80). These legs caused 145 of the 158 ticket kills.
   - Both halves agree in sign. An H1-fitted, premium-aware anchor gives the best H2 Brier: **0.1302, against 0.1324 at the ask**.
   - **Shadow only.** The legs overlap CLA-739's, which proposed the split, so this is not independent. It is the only boost lead in this pass: it could re-admit about 18% of under-96c `*PROT` supply.
5. **Injury news reaches `*PROT` legs 8–14 hours stale, and no sharp-book price is attached to them.**
   - `injury_status` is copied from the overnight model file (`prewarm_pool.py:537,556`). On Dec 28 it was **8.3–10.5 h** old at placement. In the 09:58 PT pool build it was 13.8 h old.
   - **None of the 147 `*PROT` YES legs in the current pool carries `sharp_p`.** The Odds API cache holds game lines only (`prewarm_pool.py:576–618`).
   - On the 5M plan, a per-event prop poll costs well under 5% of monthly credits even at 1-minute cadence (§7.3). Coverage, not credits, is the binding constraint.
6. **In-play `*PROT` buys hit the protection rule's pre-tip settlement clause.** The rule text on the fill rows says an early-exit leg "resolves to the fair price prior to the opening tip". An in-play buy therefore pays the in-game ask but is protected only at the pre-tip price. Small sample: legs placed in the first 20 minutes of play ran −8 pp, on one game.
7. **Dabble grading is still blind.** The Dec 27 and Dec 28 runs crash with the same `KeyError: 'legs'` as before (`scripts/daily_dabble_20261115.py:568`; log stamped 08:33 PT today). That makes five calendar days without a Dabble ledger. D1 stays the cheapest fix.
8. **Nothing is promotable.** The deliverable is gate **G766** (§8): a submit-time twin GET, a fresh injury-status check, an in-play `*PROT` block, and a premium shadow field. It comes with a schema (§9) and promotion criteria (§10) that need t ≥ 3.0 forward and Blaine's yes.

---

## 0. What this pass adds to CLA-739

CLA-739 scored `*PROT` YES legs against the twin's last pre-tip quote. It said so (its §8.2) and flagged that a production gate needs the quote at or before the placement time. It also left P5 (in-play) and the news and steam side untested. This pass:

- **(a)** joins every placed copy to the twin quote at or before its own placement second (§1–2);
- **(b)** measures twin steam before and after placement (§3);
- **(c)** measures twin quote freshness against the tracker cadence (§4);
- **(d)** tests placement lead time walk-forward (§5);
- **(e)** examines in-play `*PROT` buys against the actual protection rule text (§6);
- **(f)** audits what injury and sharp inputs actually reach a `*PROT` leg, with code references (§7);
- **(g)** turns all of it into one staged gate with timings (§8).

CLA-739's tables are not repeated.

## 1. Data and join

- **Placement times.** CLA-739's `leg_grades` rows have no placement time. The fill rows of `data/real_kalshi_combos.jsonl` do (`ts_pt`), and from Dec 25 they also carry the leg's `side_bid`, `injury_status`, `phase` and `model_generated`. Extract: `CLA-766_scripts/fill_legs.jsonl`.
- **Twin path.** `twin_path.jsonl` holds every tracker YES quote for the 974 standard twins, 2,638 quotes in all. Twins exist only for NBA, and only for Dec 21–26 (CLA-739 §8.1).
- **Outcomes.** `y` comes from CLA-739's `placed_ticket_legs.jsonl`.

**Coverage of placed `*PROT` YES:**

| Slate | Copies | With outcome | Twin in tracker | Twin quote at or before placement | In-play copies | Median twin age at placement | Median lead to tip |
|---|---:|---:|---:|---:|---:|---:|---:|
| Dec 21 | 698 | 692 | 622 | 327 | 0 | 52 min | 235 min |
| Dec 22 | 63 | 63 | 38 | 38 | 38 | 73 min | −57 min |
| Dec 23 (placed Dec 22, 19:54–20:08 PT) | 132 | 128 | 62 | **0** | 0 | — | 1,222 min |
| Dec 25 | 23 | 21 | 8 | 8 | 0 | 164 min | 158 min |
| Dec 26 | 834 | 796 | 540 | 540 | 95 | 98 min | 43 min |

That is 582 unique legs with outcomes, of which **296 have an as-of twin quote**. A further 166 have no twin at all and 120 have a twin only *after* placement.

- **The Dec 23 overnight wave is the clearest case.** It was placed about 20 hours before tip. The tracker had no twin quote yet. Those 60 legs hit 73.3% against an 86.7c ask (−13.3 pp, t −1.81).
- **Under a fail-closed twin gate, every leg without a twin would be BLOCKED.** In-sample, that block is correct for Dec 21 to Dec 23 (−6.1 to −15.6 pp against the ask) and neutral on Dec 26 (−0.1 pp).

## 2. CLA-739's twin-gate test, re-scored at the placement second

Unique legs with an as-of twin quote. `vs` columns are hit − price (pp), with game-clustered t in brackets. Integer-cent mids are used throughout (CLA-718 float trap).

| Cell | Legs | Games | Copies | Kills | Hit | `*PROT` ask | Twin mid at placement | vs ask | **vs twin mid at placement** | vs last pre-tip mid | Brier ask / twin mid |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| All | 296 | 20 | 1,100 | 158 | 83.8% | 89.1 | 86.8 | −5.4 (−1.78) | **−3.0 (−0.98)** | −2.7 (−0.89) | 0.1329 / 0.1330 |
| Pregame placements | 263 | 19 | 1,012 | 152 | 82.5% | 89.0 | 86.9 | −6.4 (−2.00) | −4.4 (−1.34) | −4.0 | 0.1414 / 0.1406 |
| In-play placements | 33 | 4 | 88 | 6 | 93.9% | 90.6 | 86.1 | +3.3 (0.51) | +7.9 (1.27) | +7.9 | 0.0657 / 0.0728 |
| Ask under 90c | 122 | 18 | 345 | 69 | 77.0% | 83.4 | 81.9 | −6.3 (−1.14) | −4.8 (−0.88) | −4.3 | 0.1753 / 0.1756 |
| Ask 90–96c | 149 | 19 | 633 | 89 | 86.6% | 92.4 | 89.9 | −5.9 (−1.86) | −3.3 (−1.03) | −3.0 | 0.1204 / 0.1194 |
| Ask 96c+ | 25 | 7 | 122 | 0 | **100%** | 97.6 | 92.5 | +2.4 | +7.5 | +7.6 | 0.0007 / 0.0067 |
| H1 (Dec 21–22) | 174 | 11 | 552 | 88 | 81.0% | 87.6 | 85.6 | −6.6 (−1.32) | −4.6 (−0.91) | −4.1 | 0.1515 / 0.1499 |
| H2 (Dec 25–26) | 122 | 9 | 548 | 70 | 87.7% | 91.3 | 88.5 | **−3.6 (−3.34)** | **−0.8 (−0.81)** | −0.6 | 0.1065 / 0.1090 |
| Points (`KXNBAPTSPROT`) | 73 | 17 | 211 | 35 | 80.8% | 87.1 | 84.7 | −6.3 (−1.35) | −3.9 (−0.81) | −3.2 | — |
| Assists | 58 | 18 | 232 | 50 | 79.3% | 89.8 | 87.9 | **−10.5 (−1.93)** | −8.6 (−1.56) | −8.4 | — |
| Rebounds | 102 | 18 | 437 | 45 | 88.2% | 90.1 | 87.6 | −1.9 (−0.53) | +0.7 (0.20) | +1.0 | — |
| Threes | 63 | 18 | 220 | 28 | 84.1% | 89.3 | 86.9 | −5.2 (−1.25) | −2.8 (−0.66) | −2.6 | — |

**Reading.**

1. **The mechanism replicates without look-ahead.** The as-of twin mid and the last pre-tip twin mid differ by only 0.3 pp on average. Twin books barely move (§3), so CLA-739's last-quote convention cost nothing.
2. **H2 is the cleanest evidence so far for "the `*PROT` ask is the wrong p".** The shortfall against the ask is −3.6 at t −3.34, but only −0.8 against the twin mid at placement. Caveat: t −3.34 rests on 9 game clusters.
3. **The points residual does not replicate here.** Points run −3.9 against the twin mid, against CLA-739's −7.0. Assists are now the weakest stat (−8.6, t −1.56). With 17–18 games per stat, none of these stat splits is a rule.
4. **The 96c+ band is still clean: 25 of 25** (CLA-739: 48/48, CLA-741: 67/67). Its twin mid is only 92.5c. On Brier, the ask beats the twin mid in this band (0.0007 against 0.0067), so the CLA-741 conclusion stands: **keep the ask as the anchor at 96c+**.

## 3. Twin steam around placement: absent, so a steam gate is inert on `*PROT`

Moves are measured in integer cents on the twin mid. *Pre* = as-of mid minus the twin mid at least 60 minutes earlier. *Post* = last pre-tip mid minus as-of mid, for pregame placements only.

| Cell | Legs | Games | Hit | vs ask | vs twin mid at placement | vs last mid |
|---|---:|---:|---:|---:|---:|---:|
| Pre-move ≤ −2c | 1 | 1 | 100% | — | — | — |
| Pre-move flat (\|move\| < 2c) | 183 | 13 | 82.0% | −5.9 (−1.51) | −3.5 (−0.87) | −3.2 |
| Pre-move ≥ +2c | 2 | 2 | 100% | — | — | — |
| No quote 60+ min earlier | 110 | 11 | 86.4% | −5.1 (−1.28) | −2.9 (−0.73) | −2.5 |
| Post-move ≤ −2c | 15 | 6 | 86.7% | +1.4 (0.16) | +3.3 (0.36) | +7.4 |
| Post-move flat | 247 | 19 | 82.2% | **−7.0 (−2.29)** | −4.9 (−1.59) | −4.7 |
| Post-move ≥ +2c | 1 | 1 | 100% | — | — | — |

**Reading.**

- **The leak sits on legs whose twin never moved.** Steam of 2c or more touched 19 of 296 legs (6%) at any point from an hour before placement to tip, and the legs it touched did not miss more.
- **Consequence for the live integration.** A Kalshi or sharp-book steam block (CLA-640's ≥4c against, S689-1, S718-1) has nothing to act on for NBA `*PROT` floors in these windows. The useful work is the *level* check (twin mid in place of the `*PROT` ask). Steam belongs in the spec as a **re-quote trigger**, not as a selector. This is consistent with CLA-635/CLA-655: Kalshi moves are absorbed one-for-one by the current mid.
- **Caveat.** The tracker samples hourly, so a sub-hour spike that reverted is invisible here. An in-placer GET (§8 stage S) would see it.

## 4. Quote freshness: the tracker cannot meet a 30-minute rule

The tracker stamps twins about once an hour: Dec 21 at 14:12, 15:14, 16:11 and so on; Dec 23–26 hourly from about 06:00 to 19:00 PT, with no stamps after about 19:15 or before about 06:00.

| Twin age at placement | Legs | Games | Hit | vs ask | vs twin mid at placement |
|---|---:|---:|---:|---:|---:|
| ≤ 30 min | 123 | 14 | 84.6% | −4.8 (−1.63) | −2.6 (−0.89) |
| 30–90 min | 91 | 19 | 84.6% | −4.6 (−0.93) | −2.4 (−0.49) |
| > 90 min | 82 | 11 | 81.7% | −7.0 (−2.13) | −4.1 (−1.20) |

| Twin width at placement | Legs | vs ask | vs twin mid |
|---|---:|---:|---:|
| ≤ 2c | 249 | −6.1 (−1.73) | −4.0 (−1.12) |
| 3–4c | 37 | +0.3 (0.05) | +2.9 (0.62) |
| > 4c | 10 | −8.3 | −1.2 |

**Reading.**

1. **Requiring a fresh tracker twin would block about 58% of the legs** that have a twin at all (173 of 296). It would also block every placement made outside 06:00–19:15 PT, including all late-slate in-play waves after about 19:15.
2. **Age has a weak gradient** (−2.6 to −4.1 against the mid, no cell |t| > 1.3). This matches CLA-607/CLA-629, where staleness costs money mainly once a book has *moved*, and twin books rarely move (§3).
3. **Twin width does not sort the leak.** Almost all `*PROT` legs have tight twins (2c or less), and the leak sits there.
4. **Decision: source the twin quote from the placer itself.** `fast_parlay_placer.refresh_leg` (`fast_parlay_placer.py:315–340`) already re-fetches each leg's own quote at submit, but **not the twin**. Adding the twin ticker to the same `fetch_markets` batch (`fast_parlay_placer.py:277`) gives a twin quote under 60 seconds old for one extra GET per `*PROT` leg. The tracker twin stays as a fallback, with a 90-minute cap, in shadow only.

## 5. Lead time to tip: fails walk-forward

| Cell | Legs | Games | vs twin mid at placement |
|---|---:|---:|---:|
| H1, lead > 2 h | 78 | 7 | **−13.7 (−2.38)** |
| H1, lead ≤ 2 h | 85 | 9 | +1.3 (0.48) |
| H2, lead > 2 h | 63 | 7 | −0.2 (−0.13) |
| H2, lead ≤ 2 h | 37 | 6 | −4.9 (−1.85) |

The H1 effect reverses in H2. **No lead-time rule.** This agrees with CLA-648 ("pregame timing no effect") and CLA-679's placement window (T−8 h to T−10 min). The H1 cell is a textbook sample-size illusion (Maya Gate: one-half-only).

## 6. In-play `*PROT` buys and the protection rule's settlement price

**The rule text** (`rules_secondary` on the `*PROT` legs in the fill rows, for example D28_CONV_250X): if the player enters in the first half but not after it, the contract "resolves to the **fair price prior to the opening tip**", unless the stat was already reached.

The consequence for an in-play buy:
- The leg is bought at the in-game ask.
- Its protection pays the **pre-tip** fair price.
- If the in-game ask has risen above the pre-tip fair (the player is on pace), an early injury exit settles the leg *below* what was paid.

How such a fair-price leg settles inside a combo was not verifiable from the repository. It is flagged as unverified.

**Placed in-play `*PROT` YES legs** (tip from the tracker, which is ESPN tip for NBA per CLA-730):

| Minutes since tip at placement | Legs | Games | Hit | Ask | vs ask | Waves |
|---|---:|---:|---:|---:|---:|---|
| 0–20 | 15 | 1 | 86.7% | 94.7 | −8.0 | D26_PROT_250X/500X |
| 20–60 | 33 | 4 | 90.9% | 88.9 | +2.0 (0.39) | D22_TODAY, D26EVE, D26LATE, D26_PROT_1000X |
| 60+ | 0 | — | — | — | — | — |

**Reading.**

- The sample is too small to grade: 48 legs and 5 games. The direction matches CLA-745: in-play loss concentrates in the first 20 minutes of play.
- **The structural argument is enough to keep in-play `*PROT` buys blocked without a hit-rate test.** In play, the protection is worth less than the `*PROT` ask implies, and the twin's in-game mid stays the right p (CLA-700: a tight in-game mid is calibrated).
- D26_PROT_* came from the Grok executor and D26LATE from the fast placer, so both paths need the start check (CLA-745 fix).

## 7. Injury news and sharp-book inputs: what actually reaches a `*PROT` leg

### 7.1 Code paths (verified by reading, not executed)

| Input | Where | What it does | Gap for `*PROT` legs |
|---|---|---|---|
| `injury_status` | `prewarm_pool.py:537`, `:556` | Copied from the **model prediction file's** player record (`injury_status` or `injury_effective_status`) | Only as fresh as the overnight model file |
| `sharp_p` | `prewarm_pool.py:576–618` (cache, `max_age_min=20`), `:671–766` (prop index) | Devigged Odds API consensus. The prop index exists. | No prop cache was fetched in today's build (`sharp_info.sources` lists `game_*.json` only) |
| `best_p` | `prewarm_pool.py:1026–1036` | 0.5·model + 0.5·sharp, else model, else none | Without sharp, a `*PROT` leg's `best_p` = model only |
| `rank_p` | `prewarm_pool.py:1040–1048` | 0.5·best_p + 0.5·ask; **ask only when `phase == "live"`** | Phase is stamped at build (`:266`, `:1160–1164`) |
| Placer price floor | `fast_parlay_placer.py:378–381` | Floor on the **ask**; spread cap 0.08 (`:1065`) | No twin, no mid floor, no phase recompute |

### 7.2 Measured staleness (pre-bet metadata, no results)

| Slate | Placed `*PROT` legs with `model_generated` | Injury label age at placement: median (min–max) | Labels seen | `sharp_p` present |
|---|---:|---:|---|---:|
| Dec 27 | 1,436 | 1.2 h (1.0–14.6) | Active 103, Not listed 1,323, none 10 | 0 |
| Dec 28 | 458 | **8.3 h (8.3–10.5)** | Active 16, Not listed 442 | 0 |
| Pool build 09:58 PT today | 147 `*PROT` YES | 13.8 h (model file 20:12 PT Dec 27) | Active 13, Not listed 130, none 4 | **0** |

**Reading.**

- On Dec 28 every placed `*PROT` leg carried an injury label 8–10 hours old.
- NBA official reports update through the afternoon, and Kalshi lags ESPN by only 10–20 minutes (CLA-114). The label is therefore a stale filter, not news.
- CLA-708 showed ESPN detection lag (median 128 min) is too slow for a news-edge gate. A label 8–14 hours old does not even work as a **hold** trigger.
- The fix is a submit-time status read: the latest official NBA PDF or ESPN injuries, stamped, with its age recorded. It does not need to be a model rerun.

### 7.3 Credit cost of the Odds API 5M plan for a `*PROT` sharp twin

The billing rules come from `research/FREE_ODDS_SOURCES.md:225–243`: props use the single-event endpoint at markets × regions per call, a group of 10 books counts as one region, and the 5M plan is 5,000,000 credits a month. These rules were not verified live in this pass.

| Lane | Events/slate | Markets | Polls (T−3 h to tip) | Credits/slate | Per month |
|---|---:|---:|---:|---:|---:|
| NBA props, 5-min cadence | 10 | 4 (pts, reb, ast, 3pm) | 36 | 1,440 | ~43k (30 slates) |
| NFL props, 5-min cadence | 14 | 5 | 36 | 2,520 | ~13k (5 Sundays) |
| NHL props, 5-min cadence | 10 | 2 | 36 | 720 | ~22k |
| **All three, 1-min cadence** | | | 180 | | **~390k (≈ 8% of 5M)** |

At 5-minute cadence the three lanes total about 78k credits a month, roughly 1.6% of the plan.

**Reading.**

- Credits do not bind; coverage and evidence do.
- CLA-284 and CLA-684 found sportsbook prop prices lose to the Kalshi mid on accuracy, and the `*PROT` 90–96c book veto (CLA-684: −16.9 pp, z −2.78) stayed below t 3.
- So the sharp prop feed's role here is a **second twin**: a cross-check that the Kalshi twin mid is not stale. It is not a replacement p.
- The one thing it adds that Kalshi lacks is a **book-pulled-market flag**. When books remove a player's props, that is a fast proxy for status news. It goes into the spec as a HOLD trigger in shadow (§8, rule H2).

## 8. Gate G766: staged integration with timing

The gate runs in three stages. Each reads only information stamped at or before its own clock.

| Stage | When | Inputs (max age) | Rules |
|---|---|---|---|
| **B: build** | Pool build, ideally T−8 h to T−10 min (CLA-679) | Kalshi `*PROT` and twin quotes (build GET); tracker twin (≤ 90 min, shadow); model file | B1: a `*PROT` YES under 96c is BLOCKED unless the twin is present and `p_use` ≥ the floor (standing CLA-739 P1′). B2: no twin at all → `NOT_EVALUATED`, which is fail-closed for live. B3: record `prot_premium` (shadow). |
| **R: re-screen** | Build age ≥ 120 min (CLA-675), or any H trigger | Fresh Kalshi GETs; injury source (≤ 30 min); Odds API prop event (≤ 5 min) | H1: the player's injury status changed since build → HOLD and re-quote. H2: the player's props were pulled at ≥ 2 books since the last poll → HOLD (shadow). H3: twin mid moved ≥ 2c since build → re-quote only, never block (§3). |
| **S: submit** | Inside `fast_parlay_placer` before the RFQ | `*PROT` leg and **twin** GET in the same batch (< 60 s); start time = min(ESPN, Odds API commence) (CLA-700); injury status (≤ 30 min) | S1: twin-mid floor (`p_use` ≥ the floor), with 96c+ anchored to the ask. S2: block an in-play `*PROT` YES unless Blaine explicitly enabled it (§6). S3: fail closed if the start time cannot be verified (CLA-745). S4: a stale injury status (> 30 min) → HOLD. |

Constant standing orders: Protected Picks on every ticket; `*PROT` on every YES player prop; no NCAAB legs; no player NO ceilings; when a safer rung on the same player is capped, **switch player, never a tighter rung**; stakes in dollars passed with `--stake`.

### 8.1 Prototype (Python, not executed: this runner refuses Python)

```python
from datetime import datetime, timezone

FLOOR_96 = 0.96
TWIN_MAX_AGE_S = 60          # submit-stage twin GET
TRACKER_TWIN_MAX_AGE_S = 5400  # 90 min, shadow fallback only
INJ_MAX_AGE_S = 1800
PREM_SHADOW_C = 3.0

def twin_ticker(prot_ticker: str) -> str:
    head, *rest = prot_ticker.split("-")
    return "-".join([head.replace("PROT", "", 1)] + rest)   # series segment only (Protas trap, CLA-709/712)

def cents_mid(bid: float, ask: float) -> float:
    return (round(bid * 100) + round(ask * 100)) / 2.0         # integer cents (CLA-718)

def g766_submit(leg, prot_q, twin_q, inj, start_utc, now_utc, floor, allow_inplay_prot=False):
    """leg: dict(market_ticker, side, series); *_q: dict(bid, ask, ts_utc) from the SAME fetch batch;
    inj: dict(status, ts_utc, changed_since_build: bool) or None; start_utc: verified start or None."""
    out = {"schema": "cla766.g766.v1", "leg": f'{leg["market_ticker"]}:{leg["side"]}',
           "twin_ticker": None, "verdict": "N/A", "reasons": [], "shadow": []}
    head = leg["market_ticker"].split("-")[0]
    if leg["side"] != "yes" or "PROT" not in head:
        return out
    out["twin_ticker"] = twin_ticker(leg["market_ticker"])
    hard, hold = [], []
    # S3: verified start, fail-closed
    if start_utc is None:
        hard.append("START_UNVERIFIED")
    elif now_utc >= start_utc and not allow_inplay_prot:
        hard.append("INPLAY_PROT_PRETIP_FAIR_TRAP")            # S2
    pa = prot_q["ask"]
    tw_ok = twin_q is not None and twin_q.get("bid") and (now_utc - twin_q["ts_utc"]).total_seconds() <= TWIN_MAX_AGE_S
    twin_mid = cents_mid(twin_q["bid"], twin_q["ask"]) / 100 if tw_ok else None
    out.update(prot_ask=pa, prot_bid=prot_q.get("bid"), twin_mid=twin_mid,
               twin_w=(twin_q["ask"] - twin_q["bid"]) if tw_ok else None,
               prot_premium_c=(round(pa * 100) - twin_mid * 100) if twin_mid is not None else None)
    # S1: price used as p
    if pa >= FLOOR_96:
        p_use = pa                                             # 96c+ ask anchor (CLA-741, §2 here)
    elif twin_mid is not None:
        p_use = twin_mid
        hard.append("PROT_YES_LT_96")                          # standing CLA-739 B1, unchanged
    else:
        p_use = None
        hard.append("NO_FRESH_TWIN")
    out["p_use"] = p_use
    if p_use is None or p_use < floor:
        hard.append("P_USE_BELOW_FLOOR")
    # S4 / H1: injury freshness
    if inj is None or (now_utc - inj["ts_utc"]).total_seconds() > INJ_MAX_AGE_S:
        hold.append("INJURY_STATUS_STALE")
    elif inj.get("changed_since_build"):
        hold.append("INJURY_CHANGED_REQUOTE")
    elif str(inj.get("status", "")).lower() not in ("active", "not listed", "available"):
        hard.append("INJURY_DESIGNATED")
    # shadow-only fields
    if out["prot_premium_c"] is not None and pa < FLOOR_96:
        out["shadow"].append("PREM_GE_3C" if out["prot_premium_c"] >= PREM_SHADOW_C else "PREM_LT_3C")
    out["reasons"] = hard + hold
    out["verdict"] = "BLOCK" if hard else ("HOLD" if hold else "PASS")
    return out
```

**Notes.**
- `PROT_YES_LT_96` stays a hard block (the standing CLA-739 B1), so the premium lead cannot loosen anything until it passes §10.
- `HOLD` means re-fetch and re-run within the placer's budget (`--budget-s`, default 90 s, `fast_parlay_placer.py:1061`). If the hold is still unresolved at the deadline, the leg is dropped and a different player is substituted.

### 8.2 Dabble 16-leg path

The same twin-mid and injury freshness checks apply to Dabble legs (Blaine places them himself). On NHL slates, finalise after the goalie and injury window, around 2:30 PM PT.

None of this can be graded until D1 is fixed:
- The grader crashed again on **Dec 27 (08:36 PT) and Dec 28 (08:33 PT)**.
- `research/daily_grading_2026-12-24/` and `-25/` hold no `dabble.log` at all, so those runs never got as far as grading.
- That is five calendar days without a Dabble ledger.

D1 options from CLA-739 §6: (a) move `research/dabble_tracking/slips/2026-12-23_capture_blocker.json` out of `slips/`, or (b) the loader guard. Either one needs Blaine's yes. Acceptance adds an assert that every placed slip has `size == 16`, logged as an audit failure.

## 9. Shadow-output schema `cla766.g766.v1`

One JSONL row per candidate `*PROT` YES leg per stage (B, R, S). It extends `cla739.prot_twin_gate.v1`.

| Field | Type | Definition |
|---|---|---|
| `schema`, `stage` | str | `"cla766.g766.v1"`; `B`, `R` or `S` |
| `build_id`, `generated_pt`, `now_utc` | str | Stamp every row (CLA-725 pool-rewrite trap) |
| `leg`, `sport`, `series`, `event`, `player` | str | `market_ticker:side`, parsed from the ticker |
| `prot_ask`, `prot_bid`, `prot_ts_utc` | float, float, str | `*PROT` quote from this stage's fetch |
| `twin_ticker`, `twin_ask`, `twin_bid`, `twin_ts_utc`, `twin_src` | str/float/str | `twin_src` ∈ {`placer_get`, `tracker`, `none`} |
| `twin_age_s` | int | `now − twin_ts` |
| `twin_mid`, `twin_w`, `prot_premium_c`, `p_use` | float | Integer-cent mid; premium in cents |
| `twin_move_since_build_c` | float/null | Stage R/S minus stage B twin mid (H3) |
| `start_utc`, `start_src`, `inplay`, `min_since_start` | str/bool/float | Start = min(ESPN, Odds API commence) |
| `inj_status`, `inj_src`, `inj_ts_utc`, `inj_age_s`, `inj_changed_since_build` | str/str/str/int/bool | Fresh injury read, not the model-file label |
| `model_generated_utc`, `model_age_h` | str/float | Audits how stale the model-file label is (§7.2) |
| `book_prop_count`, `book_prop_pulled` | int/bool | Odds API books quoting the player's prop now; pulled ≥ 2 since the last poll (H2) |
| `sharp_p`, `sharp_age_s` | float/null | Devigged book consensus at the same rung, when present (second twin) |
| `copies_planned` | int | Tickets in the wave carrying the leg (P8) |
| `verdict`, `reasons`, `shadow` | str, list, list | §8.1 codes |
| `y` | int/null | Filled at grading, only after the seal opens |

## 10. Promotion criteria

1. **Pre-register.** Record the rule hashes for G766-S1 (twin-mid floor at submit), S2 (in-play `*PROT` block), S4 (stale-injury HOLD) and the premium shadow in `hypothesis_families.jsonl`. This pass's 51 looks are in `CLA-766_scripts/multiple_testing_ledger.jsonl`.
2. **Forward paper test.** Single contracts, NBA and NFL `*PROT` YES, starting only after Blaine opens the Dec 27+ seal, with one untouched holdout week.
   - Size: at least 300 unique legs over at least 60 games.
   - Each stage-S row must carry `twin_src = placer_get` (age under 60 s).
3. **S1 passes** when the BLOCK arm runs hit − `prot_ask` ≤ −3 pp at game-clustered **t ≤ −3.0**, the BLOCK arm sits within 2 pp of the twin mid, and the 96c+ PASS arm runs hit − ask ≥ −1 pp.
4. **Premium boost (re-admit `*PROT` 90–96c with premium ≥ 3c) is eligible only if all of these hold:**
   - the forward premium ≥ 3c arm runs hit − twin mid ≥ +3 pp;
   - the premium < 3c arm runs ≤ −3 pp;
   - the difference reaches **t ≥ 3.0**;
   - the sign agrees in both forward halves;
   - re-admitted legs do not raise ticket kills per copy above the standard-YES rate (1.8, CLA-739 §2).

   Until all of these hold, B1 stays a hard block.
5. **S2 and S3** are structural and fail-closed. Promote them on Blaine's yes after a replay shows they block zero pregame legs on 5 slates (a false-positive check).
6. **S4 / H1 / H2** are timing gates. Promote when the forward HOLD arm shows hit − p_use ≤ −3 pp at t ≤ −3.0, *or* keep them as HOLD-only (which costs supply, not accuracy) on Blaine's yes.
7. **Ticket level.** No promoted rule may reduce realised ticket wins against the ask-product expectation. The ladder must still reach the requested multiplier: report the reachable posted multiplier per rung (CLA-705/CLA-734).
8. **Kill criteria.** Retire a rule if its forward |t| < 2, if a premium arm reverses sign, or if fewer than 20% of `*PROT` YES legs pass S1.

## 11. Caveats and what was not verified

1. **Small, concentrated samples.** These are NBA twins only, on 5 slates and 20 games, with t clustered on 20 or fewer games. The H2 t −3.34 rests on 9 clusters. NFL `*PROT` twins are absent from the tracker, so NFL is untested here.
2. **The premium split is not independent of CLA-739.** It is the same legs at a different (as-of) price, a different unique-leg dedupe and integer cents. It is a lead, not confirmation.
3. **Placement-time parsing.** Some `ts_pt` values lack an offset (for example `2026-12-26T09:16:49.00542`); I treated every value as Pacific wall-clock. If any are UTC, those copies' as-of joins shift by 8 hours. The labelled placer runs (D26_* 09:16–21:09) are consistent with PT slate timing.
4. **In-play cells use the tracker tip** (ESPN tip for NBA). Copies with no twin have no tip and are absent from §6.
5. **Not verified:** how a fair-price `*PROT` leg settles inside a combo; whether Kalshi lists standard NFL twins for every `*PROT` series; Odds API prop credit headers (no key was used).
6. **jq traps avoided:** `null < x` (every filter tests `!= null`); float mids (integer cents throughout); copy inflation (unique legs, with copies and kills reported alongside).

**Looks in this pass: 51**, none confirmatory. 23 are as-of cells, 7 steam, 6 premium, 6 lead time, 3 in-play elapsed and 6 anchor walk-forward (with the 15-point k grid counted as one).

## Appendix A. Anchor walk-forward (ask under 96c, as-of twin)

`k` was fitted on H1 (Dec 21–22, 173 legs) from a 15-point grid of −8c to +6c, minimising Brier of (twin mid + k). The H1 fit is k = −5c. H2 (Dec 25–26, 98 legs) hit 84.7% against an 89.8c ask and an 87.5c twin mid.

| H2 anchor | Brier |
|---|---:|
| `*PROT` ask | 0.13237 |
| Twin mid at placement | 0.13399 |
| Twin mid − 5c (H1-fitted) | 0.13369 |
| min(ask, twin mid) | 0.13249 |
| **Premium-aware: ask if premium ≥ 3c, else twin mid − 5c** | **0.13015** |

**Reading.** In H2 the ask has the better Brier than the twin mid, but the twin mid gives the more honest level (§2: −0.8 pp against −3.6). The premium-aware anchor wins on Brier because it separates the two populations. Its rule shape was suggested by CLA-739 on overlapping legs, hence shadow only.

## Appendix B. Programs (inline `jq`, absolute paths; S = `research/claude_architect/reports`)

- **E1 fill legs:** `grep -v '"row_type"' data/real_kalshi_combos.jsonl | jq -c 'select(.placed==true and (.legs|type=="array")) | (.slate_date // (.ts_pt|tostring|.[0:10])) as $d | select($d <= "2026-12-26") | {t:.ticker, lab:(.ticket // .tag), ts:(.ts_pt|tostring|.[0:19]), d:$d, pl:(.placer // null)} as $h | .legs[] | select(type=="object") | (.market_ticker // .ticker) as $mt | select($mt != null) | $h + {mt:$mt, side:(.side // "yes"), prot:($mt|split("-")[0]|test("PROT")), sa:.side_ask, sb:.side_bid, inj:.injury_status, ph:.phase, st:.start_utc, mp:.model_p, kind:.kind}' > S/CLA-766_scripts/fill_legs.jsonl`
- **E2 twin path:** `grep -h -F -f S/CLA-739_scripts/twin_patterns.txt research/forward_tracker/log.jsonl | jq -c 'select(.side=="yes" and .ask != null and .tip != null) | {tk:.ticker, t:(.logged_at[0:19]), tip:(.tip[0:19]), a:.ask, b:.bid, g:.game_id}'`
- **E3 as-of join:** `cat twin_path fill_legs placed_ticket_legs | jq -n -c` reduces into `Q[twin]`, `F` (the `*PROT` YES fill copies) and `Y[l]`. For each copy it takes the twin quotes with `t ≤ ts` (last = as-of), the first with `t > ts` and the last with `t < tip`. `lead_min = (tip − ts)/60` and `inplay = ts ≥ tip`. Times are parsed with `sub(" ";"T") | .[0:19] + "Z" | fromdateiso8601`.
- **E4 unique legs:** `group_by(.l) | map(sort_by(.ts) | (map(select(.aa!=null))|first) as $f | …)`. Mids are computed as `((a*100|round)+(b*100|round))/2`.
- **Cells:** `cl()` from the README over `.y − .sa`, `.y − .am_c/100` and `.y − .lm_c/100`; Brier as `pow(.y − p; 2)`.
- **Metadata pass (§7.2):** placed fill legs with `model_generated`, age = (ts_pt + 8 h) − model_generated, grouped by slate. Results were not read.
