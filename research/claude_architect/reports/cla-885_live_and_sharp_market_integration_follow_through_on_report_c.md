# CLA-885 — Live and sharp-market integration: follow-through on CLA-799 (V1 book-gap veto, L1–L6), pass 3

Claude Architect, worker 7. Written December 30, 2026, 2:30 AM to about 3:15 AM PT. Research, spec and prototype only.

- I placed no bets, sent or accepted no RFQs, and touched no Dabble slip.
- I edited no production code, restarted nothing, and ran no git command.
- I opened no SQLite database, `-wal`/`-shm` file, parquet file or protected app, and made no network call. I printed no secrets.
- **The Dec 27+ holdout stays sealed.** Every graded leg used here has a ticker date token from `26DEC16` to `26DEC26`.
- **Tooling.** `python3` needed approval in this runner again, so every number below comes from inline `jq`. No heavy compute was needed, so nothing was sent to Runpod or Agent37. The Python in this pass (a corrected copy of the CLA-799 module) is **unexecuted**.

Files are in `research/claude_architect/reports/CLA-885_scripts/`. `README.md` there lists the programs and check values.

---

## Executive summary

CLA-799 called the V1 book-gap veto (`pwf_open ≤ ask − 0.03` on 90–96c legs with 2+ books at the open) "the strongest pre-registered candidate in this chain", with a pooled z of −4.18. It also said its own limit plainly: the test legs shared the same 40 games and the same six days (Dec 21–26) as the legs where V1 was found.

This pass tests V1 on **three earlier slates that no V1 test has ever touched** (Dec 16, 17 and 18; 298 band legs with 2+ books, 20 games). The extract CLA-659 built already held them; every later brief used them only to fit parameters.

**V1 does not replicate there.**

1. **Early slates: the veto points the wrong way.**
   - Vetoed legs hit 24 of 25 (96.0%). Kept legs hit 248 of 273 (90.8%). Difference +5.2 pp, game-clustered z +1.18.
   - Strict walk-forward (Dec 17–18, parameters fit only on earlier slates): vetoed 12 of 12, kept 153 of 168.
   - If the early vetoed legs had hit at the Dec 21–26 rate (74.1%), 24 or more hits out of 25 would have a probability of about 0.005.
2. **It is not a parameter artefact.** With one fixed parameter set for all eight slates:
   - early: vetoed 26 of 28, kept 246 of 270 (+1.7 pp, z +0.34);
   - late: vetoed 71 of 89, kept 581 of 625 (−13.2 pp, z −2.99).
3. **By slate, the effect is 4 against 4.**

   | Slate | Vetoed | Kept | Diff (pp) |
   |---|---|---|---:|
   | Dec 16 | 12/13 | 95/105 | +1.8 |
   | Dec 17 | 3/3 | 44/46 | +4.3 |
   | Dec 18 | 9/9 | 109/122 | +10.7 |
   | Dec 21 | 17/25 | 140/147 | −27.2 |
   | Dec 22 | 5/5 | 57/60 | +5.0 |
   | Dec 23 | 18/24 | 194/213 | −16.1 |
   | Dec 25 | 7/9 | 86/90 | −17.8 |
   | Dec 26 | 13/18 | 115/123 | −21.3 |

   Slate-level mean −7.6 pp, SD 14.5, **t −1.48 on 8 slates**.
4. **Pooled over all eight slates** (1,012 legs, 61 games): vetoed 84 of 106 (79.2%), kept 840 of 906 (92.7%), −13.5 pp, **game-clustered z −2.98**. That is below the t ≥ 3.0 promotion bar and far below the Holm threshold. For YES legs alone, the side that live tickets and Dabble use: 49 of 60 against 327 of 356, −10.2 pp, z −1.59.
5. **The two eras differ from each other** by −24.6 pp (z −3.57). Open-capture age, book count and stat-family mix are the same in both eras, so none of the staleness measures explains the gap. Within Dec 21–26 the effect is broad: 21 vetoed misses across 17 players, and dropping any one slate leaves z between −2.73 and −3.82.
6. **A cause I can show:** the side-shift parameter that V1 depends on has not settled. The NO shift moved from +0.49 (fit on 931 legs) to +0.12 (5,665 legs). At a 92c leg that is about 2.7 pp, the same size as the 3c veto threshold.
7. **Dabble 16-leg check (new).** I built a 16-leg standard-prop slip per slate (top by mid, one leg per player, at most 3 per game) with and without the CLA-799 swap flag. Over 8 slates the base slips hit 105 of 111 (94.6%, mean mid 94.6). The swap flag removed 11 to 16 legs, and **every one of them hit**. The swap changed the total by 0 to −1 hits. The flag is demoted to log-only.
8. **Single-book rule L2.** Its statistical finding does not hold either: pooled single-book opens are vetoed 8 of 10 against kept 64 of 67. L2 stays only as a fail-closed evidence rule.
9. **Verdict.**
   - **R1 is unchanged**: the 96c `*PROT` floor, pregame-verified, is the only rule that admits a leg.
   - **V1 is downgraded** from "strongest candidate" to `ERA_UNSTABLE`: logged, never a gate, never a ranking input, never a Dabble swap.
   - CLA-799's statement that pooled V1 "clears Holm" should not be relied on.
   - The promotion bar gains three conditions: slate-level consistency, an era-stability check, and a parameter-stability check (§9).
   - Standing rules hold: Protected Picks on every Kalshi parlay, `*PROT` on every YES player prop, no NCAAB on live tickets, Dabble slips exactly 16 legs, switch players rather than take a tighter rung, stakes in dollars.

**Not done.** The in-game minutes mechanism test could not run (only 4 legs joined; §7). The early slates hold no `*PROT` legs, so the placed-`*PROT` version of V1 (51 of 72 against 136 of 151) still rests on Dec 21–26 alone. NBA only.

---

## 1. What is new in this pass

| Item | CLA-799 | CLA-885 |
|---|---|---|
| Test slates | Dec 21–26 (5 slates, 41 games) | Plus **Dec 16–18** (3 slates, 20 games with band legs at 2+ books) |
| Independence | Disjoint legs, same games | **Disjoint games and dates** |
| Parameters | Walk-forward from Dec 21 | Walk-forward from Dec 17; an equal-parameter cross-check on all 8 slates |
| Clustering | Game | Game, plus a slate-level t-test and a sequential monitor |
| L2 single-book | Replicated on late slates | Tested on early slates: reversed direction, small n |
| Dabble | Flag defined | **16-leg slip simulation, 8 slates** |
| Staleness | Open against close | Open-capture age at the last quote, by era |
| Prototype | Written, unexecuted | Desk-checked; corrected copy `cla885_live_sharp.py` (unexecuted); see §8 |

## 2. Data and as-of discipline

| Source | Use | As-of rule |
|---|---|---|
| `CLA-659_scripts/e1_legs_asof.jsonl` | Tracked legs Dec 16–26 with open main line, book count `onb`, open capture time `osnap`, quote time `qt` | CLA-659 dropped rows that were not as-of |
| `CLA-684_scripts/w1_pr.jsonl` | NB rung probability over the dispersion grid for all 8,307 rows | No fitted parameter inside |
| `CLA-684_scripts/w1_params.json` | Walk-forward rows for Dec 21–27 | Row D fit on `d < D` |
| `CLA-799_scripts/trk_base.jsonl` | Late tracked set (Dec 21–26), as CLA-799 used it | Unchanged |
| `CLA-885_scripts/a0_params_early.json` | **New** parameter rows for Dec 17 and Dec 18 (forward) and Dec 16 (reverse) | See below |

Early-slate parameters, fit with CLA-684's exact program:

| Slate | Mode | Training legs | r (points, rebounds, assists, threes) | Shift YES | Shift NO |
|---|---|---:|---|---:|---:|
| Dec 17 | forward (`d < D`) | 931 | 8, 512, 48, 512 | −0.2266 | +0.4920 |
| Dec 18 | forward | 1,168 | 8, 512, 48, 512 | −0.2634 | +0.3992 |
| Dec 16 | **reverse** (fit on Dec 21–26) | 3,693 | 8, 32, 512, 512 | −0.1426 | +0.0460 |
| Dec 21 (CLA-684) | forward | 1,972 | 8, 48, 256, 512 | −0.2472 | +0.2737 |
| Dec 27 (CLA-684) | forward | 5,665 | 8, 32, 512, 512 | −0.1755 | +0.1240 |

- Dec 16 is the first slate on disk, so it has no earlier data. Its parameters come from later slates (disjoint games, not chronological). I report it separately and label it "reverse".
- The strict chronological test is Dec 17–18.
- The V1 band (90–96c) and threshold (3c) were chosen in CLA-659 on Dec 21–25 placed legs, so nothing about V1 was tuned on Dec 16–18.

Test set, built the same way as CLA-799's tracked set: `src` trk, two-sided quote with width ≤ 5c, `ticker:side` never placed, `unique_by([t, sd])`.

| Era | Slates | Tight legs | Band legs (90–96c) | Band, 2+ books | Games (band, 2+ books) |
|---|---|---:|---:|---:|---:|
| Early | Dec 16, 17, 18 | 1,674 | 328 | 298 | 20 |
| Late | Dec 21, 22, 23, 25, 26 | 3,291 | 761 | 714 | 41 |
| All | 8 | 4,965 | 1,089 | 1,012 | 61 |

Unified panel: `CLA-885_scripts/p885.jsonl` (4,965 rows). The late rows reproduce CLA-799 exactly: vetoed 60 of 81, kept 592 of 633, −19.4 pp, z −3.65.

## 3. T1: V1 on the early slates

Band `0.90 ≤ ask < 0.96`; V1 fires when `pwf_open ≤ ask − 0.03`. z is game-clustered (CLA-731's `cz`). A z is not meaningful when one cell has no misses, so those rows show counts only.

| Subset | Vetoed hit/n | Kept hit/n | Diff (pp) | z |
|---|---|---|---:|---:|
| Early, 2+ books (298 legs, 20 games) | 24/25 | 248/273 | **+5.2** | +1.18 |
| Strict forward, Dec 17–18 | 12/12 | 153/168 | +8.9 | — |
| Reverse-fit, Dec 16 | 12/13 | 95/105 | +1.8 | +0.23 |
| Standard YES | 15/15 | 83/93 | +10.8 | — |
| NO ceilings | 9/10 | 165/180 | −1.7 | −0.17 |
| Early, 1 book | 3/5 | 24/25 | −36.0 | −1.62 |

Residual against the ask (hit − ask), early, 2+ books:

| Tier | Legs | Hit | Ask | Hit − ask (pp) | z |
|---|---:|---:|---:|---:|---:|
| Vetoed | 25 | 24 | 92.1 | +3.9 | +0.95 |
| Kept | 273 | 248 | 92.4 | −1.5 | −0.92 |

Brier, band legs with 2+ books:

| Era | Legs | Ask | Twin mid | `pwf` open |
|---|---:|---:|---:|---:|
| Early | 298 | 0.07912 | **0.07907** | 0.08042 |
| Late | 714 | 0.07906 | 0.07874 | **0.07752** |

Reading:
- On the early slates the vetoed legs hit above their price and the kept legs slightly below it. The sign is the opposite of CLA-799's.
- `pwf` beat the mid as a probability on the late slates and lost to it on the early ones. CLA-799's 0.0013 Brier gain does not carry over. **The mid stays the leg p of record.**

## 4. T2: is it the parameters, the mix, or the era?

### 4.1 Same parameters on both eras

The early parameter rows rest on one or two slates, so I re-ran V1 with one fixed set on all eight slates. These sets are in-sample for some slates, so they serve only to compare eras on equal terms.

| Parameter set | Early vetoed / kept | Diff | z | Late vetoed / kept | Diff | z |
|---|---|---:|---:|---|---:|---:|
| Walk-forward (primary) | 24/25, 248/273 | +5.2 | +1.18 | 60/81, 592/633 | −19.4 | −3.65 |
| Dec 27 row, fixed | 26/28, 246/270 | +1.7 | +0.34 | 71/89, 581/625 | −13.2 | −2.99 |
| CLA-659 frozen | 25/26, 247/272 | +5.3 | +1.29 | 58/76, 594/638 | −16.8 | −3.24 |

The early result is flat or positive under every set. The late result is negative under every set, but **its size moves from −19.4 to −13.2 pp with the parameters alone**.

### 4.2 Stat family

| Era | Side | Family | Vetoed hit/n | Kept hit/n |
|---|---|---|---|---|
| Early | YES | points | 10/10 | 9/11 |
| Early | NO | points | 6/7 | 38/43 |
| Early | YES | assists, threes | 5/5 | 45/49 |
| Early | NO | assists, rebounds | 3/3 | 81/87 |
| Late | YES | points | 19/25 | 29/32 |
| Late | NO | points | 25/31 | 78/84 |
| Late | YES | rebounds | 8/11 | 111/114 |
| Late | YES | assists | 5/7 | 54/59 |
| Late | NO | rebounds | 0/4 | 82/87 |

- Points legs are 68% of vetoes early (17 of 25) and 69% late (56 of 81), because points uses dispersion r = 8. The mix is the same in both eras.
- Vetoed points legs: 16 of 17 early, 44 of 56 late. The era gap sits inside the same family.

### 4.3 Gap size (dose response)

| Gap = ask − `pwf` | Early hit/n | Early % | Late hit/n | Late % |
|---|---|---:|---|---:|
| ≥ 5c | 8/9 | 88.9 | 27/35 | 77.1 |
| 3–5c | 16/16 | 100.0 | 33/46 | 71.7 |
| 1–3c | 37/41 | 90.2 | 116/128 | 90.6 |
| within 1c | 73/81 | 90.1 | 269/286 | 94.1 |
| `pwf` above ask by > 1c | 138/151 | 91.4 | 207/219 | 94.5 |

Late slates show a step at 3c. Early slates are flat across every bin.

### 4.4 Open-capture age and book count (staleness)

Age = the tracker's last quote time minus the open capture time. Dec 26 rows carry no quote time.

| Slate | Band legs | Median age (h) | Range (h) | Median books | Veto share |
|---|---:|---:|---|---:|---:|
| Dec 16 | 118 | 11.1 | 3.1–23.1 | 6 | 11.0% |
| Dec 17 | 49 | 11.0 | 2.1–11.0 | 6 | 6.1% |
| Dec 18 | 131 | 11.1 | 10.1–23.6 | 6 | 6.9% |
| Dec 21 | 172 | 11.1 | 6.5–11.6 | 7 | 14.5% |
| Dec 22 | 65 | 11.1 | 10.1–11.5 | 7 | 7.7% |
| Dec 23 | 237 | 11.4 | 0.0–23.6 | 6 | 10.1% |
| Dec 25 | 99 | 23.0 | 4.7–23.8 | 7 | 9.1% |
| Dec 26 | 141 | — | — | 6 | 12.8% |

V1 by age (late slates): 6–12 h, 38/49 against 324/345 (−16.4 pp, z −2.25); 12–24 h, 9/14 against 146/158 (−28.1 pp, z −2.62). Under 6 h there were no vetoed legs.

Early slates by book count: 2–3 books 5/5 against 46/50; 4–6 books 6/7 against 97/111; 7+ books 13/13 against 105/112.

Reading: the open is about 11 hours old at the last quote in both eras, and book counts match. **No timing or staleness field on disk separates the eras.**

### 4.5 The parameter that has not settled

| Fit date | Training legs | Shift NO (log-odds) | Shift YES |
|---|---:|---:|---:|
| Dec 17 | 931 | +0.492 | −0.227 |
| Dec 18 | 1,168 | +0.399 | −0.263 |
| Dec 21 | 1,972 | +0.274 | −0.247 |
| Dec 23 | 3,143 | +0.151 | −0.174 |
| Dec 26 | 4,904 | +0.117 | −0.203 |
| Dec 27 | 5,665 | +0.124 | −0.176 |

- At a 92c leg, one unit of log-odds is about 7.4 pp. The NO shift fell by 0.37, which is about **2.7 pp**. The YES shift moved by about 0.09, or 0.6 pp.
- The V1 threshold is 3c. So which NO legs are vetoed depends on a nuisance parameter that drifted by nearly the whole threshold during the test window.
- This does not prove the late effect is noise. It shows V1 is not yet a stable rule: its membership changes with the fit date.

### 4.6 Era contrast and slate-level tests

| Test | Result |
|---|---|
| Late − early difference in the veto effect | −24.6 pp, SE 6.9, **z −3.57** |
| Pooled 8 slates, game-clustered (61 games) | 84/106 against 840/906, −13.5 pp, **z −2.98** |
| Pooled YES only | 49/60 against 327/356, −10.2 pp, z −1.59 |
| Pooled NO only | 35/46 against 513/550, −17.2 pp, z −2.72 |
| Slate-level t (8 slate differences) | mean −7.6 pp, SD 14.5, **t −1.48** |
| Slates with a negative difference | 4 of 8 |
| Pooled vetoed residual against the ask | −12.5 pp, z −2.86 |
| Pooled kept residual against the ask | +0.3 pp, z +0.26 |
| Late, leave one slate out | z from −2.73 (drop Dec 21) to −3.82 (drop Dec 22) |
| Late vetoed misses | 21 misses, 17 players, at most 3 in one game |

**Sequential monitor.** Had V1 been registered before Dec 16 and scored slate by slate, the cumulative game-clustered z would have run +0.23, +0.26, +1.18, −1.52, −1.42, −2.13, −2.45, −2.98. It never reaches −3.0.

Reading:
- The late-era effect is real within its era: it is broad across players and survives dropping any slate.
- The early-era null is also real: 25 vetoed legs with one miss is very unlikely under the late rate.
- Eight slates cannot say which era is the exception. Three unregistered explanations remain, and only forward slates can separate them:
  - **H885-1**: a regime change in Kalshi quoting around Dec 21 (the first slate with `*PROT` legs in this extract);
  - **H885-2**: a holiday-week effect (rest, travel, lineup churn);
  - **H885-3**: chance, amplified by the unsettled shift.

## 5. T3: Dabble 16-leg simulation

Dabble player legs are standard props, so tracked standard YES legs are the proxy (as in CLA-799 §9). Per slate:
- candidates: every tight tracked YES leg;
- order: highest twin mid first;
- limits: one leg per player, at most 3 per game, stop at 16;
- "swap" variant: skip any band leg flagged `SWAP_V1` or `SWAP_L2_UNEVALUATED` and take the next leg.

Three slates had too few eligible players to reach 16 from the NBA alone (Dec 17: 7 legs; Dec 22: 9; Dec 25: 15). A real slip is always exactly 16 legs and would fill from other sports, which this panel cannot price.

| Candidate set | Base hit/legs | Swap hit/legs | Flagged legs in base | Flagged that hit |
|---|---|---|---:|---:|
| All tight YES | 105/111 (94.6%) | 104/111 | 11 | 11 |
| Ask under 96c | 106/111 (95.5%) | 106/111 | 16 | 16 |
| Band only (90–96c) | 105/109 (96.3%) | 105/109 | 16 | 16 |

By slate (all tight YES, base): 15/16, 6/7, 15/16, 16/16, 9/9, 14/16, 14/15, 16/16. Mean mid per slip: 94.1 to 95.6.

Reading:
- A top-by-mid standard-prop slip hit 94.6% at a mean mid of about 94.6%: **the mid is calibrated for Dabble-style selection**. CLA-799's "treat a 96c standard leg as about 94%" agrees with this.
- The swap flag removed 11 to 16 legs and all of them hit. Replacing them gained nothing and cost one hit in the widest set.
- Decision: **`dabble_flag` becomes log-only.** The 16-leg builder ranks by mid and keeps its existing rules (exactly 16 legs, own-status swap, NHL slips wait for the 2:30 PM PT goalie and injury reports).

## 6. T4: single-book opens (L2)

| Era | Vetoed | Kept | Diff (pp) | z |
|---|---|---|---:|---:|
| Early, 1 book | 3/5 | 24/25 | −36.0 | −1.62 |
| Late, 1 book (CLA-799) | 5/5 | 40/42 | +4.8 | +1.33 |
| Pooled, 1 book | 8/10 | 64/67 | −15.5 | −1.20 |

CLA-799 read the late row as "one book is a quote, not a market". On the early slates the single-book vetoes were the ones that missed. With 10 vetoed legs in total, neither reading is supported.

Decision: L2 stays as a **fail-closed evidence rule** (a leg with fewer than 2 open books is `NOT_EVALUATED`, and missing evidence never admits). Its statistical claim is withdrawn.

## 7. Live in-game state: what was and was not tested

- **Attempted:** a mechanism check on whether vetoed misses were minutes shortfalls (visible in-game) or efficiency misses (not visible). The join to CLA-869's halves extract matched only 4 band legs, because that extract covers a different leg set and has no Dec 22, 23 or 26 rows. **Not tested.**
- **Input lost mid-run:** `CLA-058_scripts/box_full.jsonl` was listed and readable at 2:39 AM PT and absent at 2:51 AM PT. This session ran no delete or move on it. The cause is unknown. Other CLA-058 extracts named in earlier notes are also absent. Any saved program that reads that folder will now fail.
- **Carried forward unchanged from sibling briefs** (not re-measured here):
  - legs placed in the first 20–25% of a game hit 8 to 10 pp below their ask (CLA-745, CLA-868, CLA-873), so the early in-play block stands;
  - a tight in-game mid is calibrated to expiry (CLA-651, CLA-700);
  - V1 is a pregame object. In play it is `NOT_APPLICABLE_INPLAY` and is never evaluated.

## 8. Integration spec after this pass

### 8.1 Gate order (live behaviour unchanged)

| Step | Check | Source and freshness | On failure |
|---|---|---|---|
| 1 | Core sport (NBA, NFL, NHL, NCAAB, NCAAF, MLB); no NCAAB on live tickets | Ticker series | BLOCK |
| 2 | YES player prop must be `*PROT` (test the series suffix, never a ticker substring); no player NO ceiling | Ticker series | BLOCK |
| 3 | Own injury status clear | ESPN poll ≤ 15 min old inside 2 h of tip | BLOCK; unknown status is not clear |
| 4 | **R1**: `*PROT` ask ≥ 96c | Ask ≤ 60 s old at submit | BLOCK |
| 5 | Pregame verified: placement before trusted tip − 5 min | Trusted tip = min(ESPN, Odds API); a missing tip fails | `V3_TIMING_UNVERIFIED` |
| 6 | L4 re-lint: any status change or list removal on either team since lint | Injury feed | REBUILD |
| 7 | Staleness: ask ≤ 60 s, twin ≤ 15 min | Quote stamps | RETRY_QUOTE |
| — | V1, L1, L2, L5 | Odds API 5M open capture | **Logged only** |

Substitution when a leg drops: a different player's R1 leg, preferably from another game. Never a tighter rung on the same player; if the safer rung is at its exposure cap, switch players.

### 8.2 What changes for the 5M sharp feed

| Rule | CLA-799 | CLA-885 |
|---|---|---|
| V1 book-gap veto | Shadow veto; strongest candidate | Shadow log; `v1_evidence = ERA_UNSTABLE_CLA885`; not a gate, rank input, tie-break or Dabble swap |
| L1 freeze at the open | Confirmed on late slates | Kept as the logging convention; no close file exists for Dec 16–18, so it could not be re-tested |
| L2 two or more books | Statistical finding | Fail-closed evidence rule only |
| L5 steam rescue | Killed | Still killed |
| New L7 parameter sufficiency | — | V1 is `NOT_EVALUATED` unless the parameter row has ≥ 3 training slates and ≥ 1,900 training legs; log `params_D`, `params_ntrain` |
| New slate monitor | — | One row per slate (§8.4); the promotion and kill rules read it |

### 8.3 Combo multiplier

A ticket's expected payout factor is the product of hit ÷ ask over its legs.

| Leg type | Early | Late | Pooled | $5.00 ticket, one such leg (pooled) |
|---|---:|---:|---:|---:|
| Vetoed | 1.042 | 0.808 | 0.863 | about $4.32 |
| Kept | 0.983 | 1.011 | 1.003 | about $5.02 |

CLA-799's single figure of 0.79 for a vetoed leg is the late-era number. The range by era is 0.81 to 1.04, so it should not be used to size or price a ticket.

### 8.4 Shadow schema `cla885.live_sharp_leg.v3`

It extends `cla799.live_sharp_leg.v2`; every v2 field keeps its meaning.

| New field | Type | Definition | Reader |
|---|---|---|---|
| `schema` | str | `cla885.live_sharp_leg.v3` | all |
| `v1_evidence` | str | `ERA_UNSTABLE_CLA885` | builder, audit |
| `v1_gap_hc` | int/null | ask − `pwf_open` in half-cents, rounded (avoids float comparisons at exactly 3c) | audit |
| `params_D`, `params_ntrain`, `params_slates` | str/int/int | The parameter row used and its support | audit |
| `v1_state` | enum | adds `NOT_EVALUATED_PARAMS` (L7) and `NOT_APPLICABLE_INPLAY` | builder |
| `open_age_h` | num/null | Hours from the open capture to this evaluation | audit |
| `dabble_flag_action` | str | `LOG_ONLY` | Dabble builder |

Slate monitor row, `cla885.v1_slate_monitor.v1`, one per settled and unsealed slate:

| Field | Definition |
|---|---|
| `slate`, `n_games` | Slate date and games with a band leg at 2+ books |
| `n_vet`, `h_vet`, `n_kept`, `h_kept` | Counts and hits |
| `diff_pp` | Vetoed hit rate − kept hit rate |
| `cum_z_game` | Cumulative game-clustered z since registration |
| `cum_slate_t`, `cum_slates_neg`, `cum_slates` | Slate-level t and sign count |
| `params_D`, `params_ntrain` | Parameter row in force |
| `status` | `MONITOR`, `PASS_BAR`, `KILL` (§9) |

### 8.5 Prototype

`CLA-885_scripts/cla885_live_sharp.py` is a corrected copy of the CLA-799 module, produced by a desk-check of the unexecuted original. **It has not been run.** The defect list is in `CLA-885_scripts/port_desk_check_cla799.md`; §8.6 summarises it.

Slate monitor, to add beside it (unexecuted; same arithmetic as the jq that produced §4.6):

```python
import math

def _clustered_mean(rows):
    """rows: dicts with y (0/1) and g (game key). Returns (n, mean, se)."""
    n = len(rows)
    if n == 0:
        return 0, None, None
    m = sum(r["y"] for r in rows) / n
    by_game = {}
    for r in rows:
        by_game[r["g"]] = by_game.get(r["g"], 0.0) + (r["y"] - m)
    return n, m, math.sqrt(sum(s * s for s in by_game.values())) / n

def slate_monitor(rows):
    """rows: settled band legs with 2+ books; keys slate, g, y, v (True = vetoed).
    Returns one dict per slate, cumulative from the first slate."""
    out, seen, diffs = [], [], []
    for slate in sorted({r["slate"] for r in rows}):
        day = [r for r in rows if r["slate"] == slate]
        seen += day
        vet = [r for r in day if r["v"]]
        kept = [r for r in day if not r["v"]]
        diff = None
        if vet and kept:
            diff = sum(r["y"] for r in vet) / len(vet) - sum(r["y"] for r in kept) / len(kept)
            diffs.append(diff)
        nv, mv, sv = _clustered_mean([r for r in seen if r["v"]])
        nk, mk, sk = _clustered_mean([r for r in seen if not r["v"]])
        z = None
        if nv and nk and (sv * sv + sk * sk) > 0:
            z = (mv - mk) / math.sqrt(sv * sv + sk * sk)
        t = None
        if len(diffs) >= 2:
            mean = sum(diffs) / len(diffs)
            var = sum((d - mean) ** 2 for d in diffs) / (len(diffs) - 1)
            if var > 0:
                t = mean / math.sqrt(var / len(diffs))
        out.append({
            "schema": "cla885.v1_slate_monitor.v1", "slate": slate,
            "n_vet": len(vet), "h_vet": sum(r["y"] for r in vet),
            "n_kept": len(kept), "h_kept": sum(r["y"] for r in kept),
            "diff_pp": None if diff is None else round(100 * diff, 1),
            "cum_z_game": None if z is None else round(z, 2),
            "cum_slate_t": None if t is None else round(t, 2),
            "cum_slates_neg": sum(1 for d in diffs if d < 0), "cum_slates": len(diffs),
        })
    return out
```

Expected values for a first run on `p885.jsonl` (band, 2+ books, `v = pwf ≤ a − 0.03`): last row `cum_z_game` −2.98, `cum_slate_t` −1.48, `cum_slates_neg` 4 of 8.

### 8.6 Desk-check of the CLA-799 module

A fork read `cla799_live_sharp.py` and its tests line by line against the jq stage descriptions. Nothing was executed, so these are reading findings, and the corrected copy is as unrun as the original.

**32 defects: 6 high, 15 medium, 11 low.** The six high ones (line numbers refer to the CLA-799 file):

| Id | Lines | What happens | Fix in the corrected copy |
|---|---|---|---|
| D1 | 299–304 | A list removal first seen in the newest snapshot is emitted as a confirmed return | Emit `PENDING`; confirm only after 2 later snapshots |
| D2 | 304 | A confirmed return is stamped one snapshot before it could be known. The CLA-799 jq stage uses the same stamp, so **its return windows carry one snapshot of look-ahead** | Stamp at the confirming snapshot |
| D3 | 379 | Own injury status of `None` passes, and nothing ever fills it (`last_status` has no caller) | Unknown status fails closed |
| D4 | 350–358 | `needs_relint` skips teams it cannot map, so a non-NBA game or a missing feed never returns REBUILD | Unmapped team or missing feed forces REBUILD |
| D5 | 400–403 | A missing twin stamp passes the staleness check; so does a missing injury poll more than 2 h before tip | Missing stamp is stale |
| D6 | 188, 371, 489 | Sport defaults to "NBA", so a row with no sport passes the core-sport check | No default; missing sport blocks |

What this does and does not change:
- **CLA-799's reported gate counts do not change.** On `x799_legs.jsonl` there are no null asks, no off-cent asks, no exact 3c ties and no band rows without a book line.
- **CLA-799 §6 (injury returns) is not strictly as-of** because of D1 and D2. Those splits were null and I did not recompute them; treat them as unverified rather than as a clean null.
- **If the original module were wired to anything live, D3–D6 would change admit or fill decisions.** All four are missing evidence passing as healthy.
- D3 also means the 24 `R1_PASS` rows in CLA-799's replay were never status-checked by the code path.

Open items on the corrected copy:
- the 17 existing tests need the edits listed in the desk-check file before they match it;
- its series-to-sport prefix table is a guess and has not been checked against `research/discovery/gb145_rfq_experiments/series_table.json`;
- it has not been run, so "corrected" means "fixed on paper".

## 9. Promotion criteria (replaces CLA-799 §10 item 1)

Forward slates only (Dec 27 onward), scored only after Blaine unseals them.

**V1 as a live block on the R2 carve-out** needs all of:
1. at least 10 forward slates, 60 games and **100 vetoed legs** with 2+ books (CLA-799's 150 band legs would hold only about 17 vetoed legs);
2. game-clustered t ≤ −3.0 on vetoed − kept, and vetoed hit − ask ≤ −8 pp, and kept hit − ask ≥ −1 pp;
3. **slate consistency**: slate-level t ≤ −2.5, and at least 70% of slates with 5 or more vetoed legs negative;
4. **era stability**: no run of 3 consecutive slates with a pooled difference ≥ 0 on 20 or more vetoed legs (Dec 16–18 would fail this);
5. **parameter stability**: conditions 2 and 3 hold under both the walk-forward rows and the fixed Dec 27 row;
6. Holm across the cumulative ledger (§10);
7. Blaine's explicit yes.

**Kill rule.** After 10 forward slates, retire V1 (keep only `v1_gap_hc` in the log) if the cumulative game-clustered z is above −1.5 or the slate-level mean difference is above −5 pp.

Other items:
- **L2**: no statistical bar; it is an evidence rule.
- **L5 rescue**: stays killed.
- **Dabble swap flag**: log-only. Reconsider only if 40 or more flagged legs that made a top-16-by-mid slip hit at least 5 pp below their mid.
- **Prototype**: run `python3 -m unittest` and `--replay` parity before any shadow wiring (CLA-799 §10 item 6 still open).

## 10. Multiple-testing ledger (proposed; not appended to any shared ledger)

| Test group | Looks |
|---|---:|
| Early V1 cells, residuals, Brier | 22 |
| By slate, clustered variants, slate t, sequential monitor | 27 |
| Equal-parameter and frozen-parameter contrasts | 11 |
| Family cells and gap bins | 26 |
| Open age, book count, single-book | 13 |
| Leave-one-slate-out, pooled residuals | 15 |
| Dabble slip variants | 6 |
| **Total** | **120** |

Cumulative count: 199 + 120 = **319**. Holm first step: p ≤ 0.00016, |z| ≥ 3.78. **Nothing in this pass clears it**, including the era contrast (z −3.57). The pass's main result is a failed replication, which does not need a significance bar: the pre-stated expectation (vetoed legs about 19 pp under their ask) was not met on new slates.

## 11. Effects by lane

| Lane | Effect of this pass | Measured? |
|---|---|---|
| Protected star floors (`*PROT` YES) | R1 unchanged. The R2 carve-out loses its strongest supporting filter: V1 is `ERA_UNSTABLE`. Kept legs still hit at their price (+0.3 pp pooled) | Standard-market proxy only; no `*PROT` legs exist before Dec 21 |
| Right-tail breakouts | No change | No |
| Independent extreme tail-total and spread boosters | No change | No |
| Dabble 16-leg | Rank by mid (94.6% at 94.6 mid). Swap flag log-only | Yes, NBA proxy, 8 slates |
| Combo multiplier | Vetoed-leg payout factor is 0.81 to 1.04 by era; not usable for sizing | Arithmetic on measured hits |
| Pre-bet and post-mortem audit | Slate monitor row; `v1_evidence`; L7 parameter sufficiency | Schema and unexecuted code |

## 12. Traps found

1. **CLA-659's frozen parameters were fit on exactly the Dec 16–18 legs** (1,972 training legs = 529 + 572 + 378 + 493). Those slates are in-sample for the frozen `pinv`, so they need a refit before any test.
2. **A z with a zero-miss cell is meaningless.** A cell of 12 of 12 has zero clustered SE; my first pass printed z +3.87 for a row that is just "12/12 against 153/168".
3. **`CLA-058_scripts/box_full.jsonl` disappeared during this run** (§7).
4. **`legs869.jsonl` is not a minutes source for this panel**: 4 of 1,012 band legs joined.
5. **Dec 26 tracked rows have no quote time**, so open age covers 7 slates.
6. A jq "INVALID_CHARACTER" compile error was an unbalanced parenthesis in a z expression; binding the SE to a variable first fixed it.

## 13. Limits

- NBA only, 8 slates, 61 games. The other five core sports have no jq-readable book-open two-way prop lines on disk.
- The early slates are three days. They are enough to show V1 is unstable, not enough to say it is false.
- Dec 16 uses reverse-fit parameters. The strict forward early test is Dec 17–18 (12 vetoed legs).
- No `*PROT` legs exist before Dec 21, so the placed-`*PROT` V1 result is untested outside its discovery era.
- L1 (freeze against close) could not be re-tested: the close file covers Dec 21–26 only.
- The in-game mechanism test did not run.
- The Dabble simulation is NBA standard props at Kalshi mids, not Dabble's own prices, and three slates could not fill 16 legs from the NBA alone.
- All Python in this pass is unexecuted.
- No change to `prewarm_pool.py`, `fast_parlay_placer.py` or `preplacement_gate.py`; I did not re-read them this pass.
