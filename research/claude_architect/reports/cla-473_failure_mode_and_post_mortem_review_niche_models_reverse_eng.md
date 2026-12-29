# CLA-473 — Failure-mode and post-mortem review: niche models and reverse-engineered sharp accounts

Claude Architect, worker 7. Written Dec 27, 2026, 11:08 PM to about 11:45 PM PT. Research only: no bets, no RFQs, no production edits, no daemons touched, no SQLite database opened. Every input row is dated Dec 26, 2026 or earlier, so the Dec 27+ holdout stays sealed.

Builds on CLA-189, 194, 195, 196 (walk-forward verdicts), CLA-284, 285, 286 (prototypes and shadow fields), CLA-382 (leg-selection rules for this topic), and the post-mortem extracts of CLA-453, 456 and 463. Reference input: `research/discovery/external_models_gap_audit_2026-12-23.md`, section "Niche Models & Reverse-Engineered Sharp Accounts".

---

## 1. Verdict card

**No mechanism from this topic would have won a ticket we lost beyond what dropping the same number of random legs does.** The tickets that died, died on legs the standing rules already cut: `*PROT` YES under 96c, unprotected YES player props, and NCAAB. A smaller share died on one leg copied across several tickets. The topic's ideas fall into three groups:

- **Model-edge selection** (Swisstony's "book or model beats the price by 3 pp", edge-nba isotonic EV) is **harmful**.
- **Price-band and spread-width filters** (the "88M" wallet's entry band) and **conviction sizing** are **null**.
- **CLV** (SharpLab) is **useful only as a post-mortem grade**.

| # | Failure mode tested on placed tickets (Dec 3–26) | Leg-level result vs placement mid | Ticket counterfactual (rescued vs random-drop null) | Verdict |
|---|---|---|---|---|
| F1 | **Model-edge legs**: `cal_p` or `model_p` ≥ mid + 3 pp (Swisstony / edge-nba) | 865 unique legs −1.3 to −1.6 pp (z −0.6); 1,963 placements −2.1 pp (z −1.0) | After the standing cuts: **16 rescued vs 20.9 null**. Replay gross falls from $310 to $234 on about $400 staked; expected gross is flat ($260 to $269) | **Reject** as a selector. Keep the standing V4 rule: never up-rank a leg for edge |
| F2 | Edge-heavy tickets (≥30% model-edge legs) | 93 tickets, **0 won vs 3.28 expected at the mid** (P = 0.015) | 6 of the 8 best of these tickets were killed by standing-rule legs, 4 of them by **one** reused `*PROT` 90c leg | The failure is the standing rules plus reuse, not the edge flag |
| F3 | "Engine disagrees with price" (`p_engine` ≤ ask − 2c) | 640 legs −3.9 pp (z −1.85) | — | **This is the `*PROT` <96c haircut, not a model signal**: every flagged leg is `PROT_FLOOR_YES` with `p_engine` = ask − 6c exactly |
| F4 | Model disagree (`cal_p` ≤ ask − 2c, CLA-382 S1) | Placed 600 legs −0.3 pp; tracker universe, passed: 105 legs **−7.2 pp** (z −1.7) | 12 rescued vs 10.0 null | The builder already passes these legs (3 placed of 108). Stays **shadow** |
| F5 | "88M" band: ask < 85c / mid < 85c | 1,211 legs −1.6 pp (z −1.1) | 22–25 rescued vs 16.5 null; 20 of the 25 rescues pay 1–2x | Blaine's floor already covers this. Applying the floor to the ask is safe (ask ≥ 85c with mid < 85c: +1.8 pp, 322 legs) |
| F6 | Ask ≥ 98c (V1) | **121 unique placed legs, 268 placements, every one hit** | 0 rescued; 268 winners passed | V1 holds on multiplier efficiency (κ 0.33). The 2.1-pp accuracy gap is in the tracker universe only |
| F7 | κ ranking (R1) and κ < 0.85 | κ < 0.85 −2.1 pp (z −1.6); ≥0.95 −0.1 | After the standing cuts: 3 rescued vs 4.1 null. κ rebuild vs mid rebuild at 10x: 8 vs 12 clean (11.6 vs 10.5 expected) | R1 stays **proposed**. The post-mortem neither confirms nor refutes it |
| F8 | Wide quote ≥ 5c (88M "cheap spread") | Walk-forward offset ΔBrier −0.00043 (z −0.45) | 2 rescued vs 2.1 null | Null for tickets. The quote-width trap stays a leg-pricing fact (CLA-125/453) |
| F9 | Conviction stakes (88M "top 5% = 51.5% of capital") | Top 5% of tickets hold 14.4% of stake | Stake quintiles: 0, 0, 0, 0, 1 wins vs 0.34–1.22 expected | Null. Flat dollar stakes (C4) stand |
| F10 | CLV, post-mortem only: mid fell 3c+ after placement | 176 placements, **43 misses vs 21.1 expected** at the placement mid | 0 rescued (not observable before the bet) | Keep as a **post-mortem grade** (P1). Not a pre-bet rule |
| F11 | Dabble: model ≥ implied + 3 pp | 244 slip legs hit 62.7% against a model 67.4% and implied 60.6% | — | Model overstates by 4.7 pp. Rank Dabble legs by no-vig implied probability (D1 stands) |

**What would have raised ticket hit rates**, in order of measured impact. None of these is new to this brief.
1. Drop `*PROT` YES under 96c. This is the only cut that rescues several times its null: 23 vs 5.8.
2. Swap unprotected YES props to their `*PROT` twins.
3. Keep NCAAB off Kalshi tickets.
4. Cap copies of one leg across tickets in a wave. The Dec 25 ladder lost 4 tickets to one 90c `*PROT` rebound leg.

Together, cuts 1–3 turn 1 clean ticket of 223 into 32 clean of 214 in replay. The replay's gross is $310 against $406 staked, versus $6.66 realized on $416 (§4.10). That replay is in-sample, and the rules were already in force for Dec 27.

**Nothing here is promoted.** Protected Picks stays on for every Kalshi parlay. `*PROT` stays mandatory on every YES player prop. Dabble slips stay at exactly 16 legs. A capped safer ceiling rung is replaced by a different player, never by a tighter rung. Stakes are stated in dollars.

---

## 2. Scope, data and method

### 2.1 What the topic claims, mapped to testable leg flags

| External source (gap audit) | Claimed mechanic | Flag tested here | Observable before the bet? |
|---|---|---|---|
| Swisstony (Polymarket sports) | Devigged book − market > 3 pp; hold; fractional Kelly | F1 `E3`, F4 `D2`, F9 stake | Yes (model); book only if stamped before the decision (CLA-285 V6) |
| LeSingh1 edge-nba / edge-models | Isotonic calibration + EV selection | F1 `E3` (production `cal_p` is the isotonic output) | Yes |
| "88M" wallet (tennis/soccer; out of scope; mechanics only) | Entry band 50–70c, nothing under 30c, cheap spread, conviction sizing, probe then maker cascade | F5 band, F6 98c+, F8 width, F7 κ, F9 stake | Yes, except the maker cascade (combos are RFQ-priced; research workers may not send RFQs) |
| Becker / CEPR Kalshi flow | Makers beat takers by about 2.2 pp; NO makers best | Ticket credit share (Π ask ÷ fill price) | Post-trade |
| SharpLab | CLV tracking | F10 `FALL3` / `RISE12` | No (needs the later quote) |
| ryanfrigo bot | Category auto-block on record | Carried from CLA-382 §3.5 (cells blocked on record ran −0.67 pp, SE 1.15) | Yes |
| OctagonAI | Edge gate + half-Kelly | F1 + F9; half-Kelly replay −$1,137 carried from CLA-196 | Yes |

Only the core 6 sports appear. The placed panel holds NBA (6,003 placements), NHL (1,838), NCAAB (1,084), NFL (550) and NCAAF (6). There are no soccer, tennis or UFC rows, and no MLB rows in December.

### 2.2 Panels

| Panel | File | Rows | Use |
|---|---|---:|---|
| Placed ticket-legs with placement ask, bid, mid, `p_engine`, `cal_p`, `model_p`, result | `CLA-473_scripts/pl473.jsonl`, built from `CLA-453_scripts/legs453.jsonl` + `CLA-286_scripts/s4_trk_flags.jsonl` | 9,481 placements, 4,751 unique legs, 232 tickets (223 with a mid on every leg) | F1–F10, ticket counterfactuals |
| Tracked Kalshi legs, last pre-game quote, tight | `CLA-286_scripts/s4_trk_flags.jsonl` | 13,193 at 85–97c | Passed-winner / passed-loser check (F1, F4) |
| Ticket fill price and settlement revenue | `CLA-456_scripts/tk.jsonl`, `settle.jsonl` | 561 tickets; 32 of the 223 have a recorded fill price | Dollars, credit share |
| Dabble 16-leg slip legs with Dabble decimal, model p, book p | `CLA-088_scripts/legs_u.jsonl` | 629 graded in-slip legs with a decimal, 30 dates (Oct 21–Dec 25) | F11 |

Definitions (frozen for this report):

- `mid = (bid + ask)/2` at placement.
- Leg statistics use only two-sided quotes with bid ≥ 30c. Below that the mid is not a price. The first pass, run without this filter, showed +43 pp "edge" gaps on empty books; those were artifacts.
- `cpt` = `cal_p` when it differs from the ask. On 39% of legs the builder copies the ask into `cal_p` (CLA-463).
- `E3` = `cpt − mid ≥ 0.03` or `model_p − mid ≥ 0.03`.
- `D2` = `cpt ≤ ask − 0.02`.
- `κ = ln(ask)/ln(mid)`.
- `S3` (standing cuts) = (`PROT_FLOOR_YES` and ask < 0.96) or `STD_PROP_YES` or NCAAB.
- Unique legs are `ticker|side`, keeping the first placement. Standard errors are clustered by game.

### 2.3 Two-sided counterfactual and the random-drop null

For every rule and every ticket the replay counts the following:

- legs dropped
- dropped misses
- dropped hits (**passed winners**)
- expected misses at the mid
- **rescued** tickets: some dropped leg missed and every kept leg hit
- **expected rescued**: Π_keep mid − Π_all mid

The null for "rescued" is exact rather than simulated. A rule that drops k of a ticket's n legs at random rescues a ticket with M misses with probability C(n−M, k−M)/C(n, k) = Π_{i<M} (k−i)/(n−i). Summing that over tickets gives the number of rescues any k-leg trim would produce. A rule earns credit only if it rescues clearly more than its null.

Walk-forward (F1, F4, F7, F8):

- For each slate date D, a flag's offset is learned on flagged legs dated before D: Σ(y − mid)/(n + 200), with at least 100 training legs.
- The offset is applied to the flagged legs on D.
- The result is scored by paired Brier against the mid, date-clustered.

No step uses information from after the placement time except the CLV grade (F10), which is labelled post-mortem.

Python is refused in this runner. Every number comes from single-line `jq` programs saved in `CLA-473_scripts/README.md`.

---

## 3. Leg-level results

### 3.1 Flag calibration on placed legs (pass p1)

Unique placed legs with a two-sided quote (bid ≥ 30c), Dec 3–26. "Early" means Dec 3–15 and "late" means Dec 16–26.

| Flag | Legs | Games | Hit % | Mid % | Ask % | Hit − mid (SE) | z | Brier (mid) | Early gap (n) | Late gap (n) |
|---|---:|---:|---:|---:|---:|---|---:|---:|---|---|
| All | 4,545 | 334 | 86.0 | 86.1 | 87.3 | −0.1 (0.6) | −0.1 | 0.11426 | −0.6 (1,395) | +0.2 (3,150) |
| E3 `cal_p` true | 378 | 154 | 77.5 | 79.1 | 80.4 | −1.6 (2.6) | −0.6 | 0.16987 | −3.6 (194) | +0.5 (184) |
| E3 `model_p` | 756 | 182 | 81.3 | 82.6 | 83.6 | −1.3 (1.9) | −0.7 | 0.14383 | −1.7 (436) | −0.7 (320) |
| D2 `p_engine` | 640 | 43 | 81.4 | 85.3 | 87.6 | −3.9 (2.1) | −1.85 | 0.14882 | — (0) | −3.9 (640) |
| D2 `cal_p` true | 600 | 127 | 88.0 | 88.3 | 89.3 | −0.3 (1.5) | −0.2 | 0.10341 | −0.2 (332) | −0.3 (268) |
| Ask ≥ 98c | 121 | 27 | **100.0** | 96.7 | 98.5 | +3.3 (0.1) | — | 0.00126 | — | +3.3 (121) |
| Ask < 85c | 1,211 | 230 | 75.6 | 77.2 | 78.3 | −1.6 (1.5) | −1.1 | 0.18006 | −2.6 (417) | −1.1 (794) |
| κ ≥ 0.95 | 1,371 | 265 | 80.8 | 80.9 | 81.5 | −0.1 (1.2) | −0.1 | 0.14752 | −0.6 | +0.3 |
| κ < 0.85 | 1,014 | 143 | 87.1 | 89.2 | 91.7 | −2.1 (1.3) | −1.6 | 0.10660 | −2.9 (80) | −2.0 (934) |
| Mid rose 1–2c after placement (post) | 649 | 215 | 86.7 | 85.6 | 86.6 | +1.1 (1.4) | +0.8 | 0.10964 | −1.0 | +3.4 |
| Mid fell 3c+ after placement (post) | 89 | 35 | 84.3 | 87.4 | 88.8 | −3.2 (3.8) | −0.8 | 0.13444 | −23.8 (12) | +0.1 (77) |

Reading:

- **The placement mid is calibrated on placed legs** (−0.1 pp, z −0.1). The ask overstates by 1.3 pp. This matches CLA-382 A1 and CLA-463.
- **Model-edge legs (E3) run 1.3–1.6 pp under the mid.** The model claims 3+ pp over it. So the model overstates these legs by about 4.5–5 pp, and the legs themselves are slightly worse than the price. Neither split is significant, but the sign is the opposite of what an edge selector needs.
- **Model-edge legs are low-priced legs** (mid 79–83% against 86% overall). The edge flag mostly picks legs below Blaine's 85% floor.

### 3.2 The "engine disagrees" flag is the `*PROT` haircut (pass p1 decomposition)

The 640 `D2 p_engine` legs are all `PROT_FLOOR_YES` with `prot_below_96 = true`. For every one, `p_engine − ask` is exactly −0.06 (minimum, median and maximum all −0.06). All 640 fall on Dec 21–26, after the protected haircut entered the engine.

| Slice (late window, two-sided) | Legs | Hit % | Mid % | Hit − mid | z |
|---|---:|---:|---:|---:|---:|
| `PROT_FLOOR_YES`, flagged (sub-96c) | 640 | 81.4 | 85.3 | −3.9 | −1.85 |
| `PROT_FLOOR_YES`, not flagged (96c+) | 88 | 100.0 | 95.0 | +5.0 | — |
| NFL, flagged | 58 | 65.5 | 83.5 | −18.0 | −2.04 |
| NBA, flagged | 582 | 83.0 | 85.5 | −2.5 | −1.27 |

So the "engine disagrees" signal on placed tickets is not a model insight. It is the standing V2 rule (`*PROT` YES needs 96c+) seen through `p_engine`. Any post-mortem that counts `p_engine < ask` as "model disagreement" double-counts V2.

### 3.3 Passed winners and passed losers in the tracked universe (pass p11)

Tracked Kalshi legs, last pre-game quote, tight, ask 85–97c, Dec 3–26. "Placed" means the leg appears on any graded ticket.

| Sport group | Flag | Placed? | Legs | Hit % | Last mid % | Hit − mid (SE) |
|---|---|---|---:|---:|---:|---|
| Core (non-NCAAB) | E3 off | passed | 5,857 | 89.9 | 89.8 | +0.1 (0.4) |
| Core | E3 off | placed | 1,436 | 90.3 | 89.1 | +1.2 (0.9) |
| Core | E3 on | passed | 36 | 91.7 | 85.5 | +6.2 (4.7) |
| Core | E3 on | placed | 13 | 92.3 | 85.3 | +7.0 (7.5) |
| Core | D2 on | passed | **105** | 80.0 | 87.2 | **−7.2 (4.2)** |
| Core | D2 on | placed | 3 | 66.7 | 85.5 | −18.8 (27.6) |
| NCAAB | E3 on | passed | 1,285 | 89.8 | 89.3 | +0.5 (1.1) |

- At the last pre-game quote, the production `cal_p` almost never sits 3c over the mid on core-sport legs (49 of 7,342). So the placed-leg E3 count (865) comes from `model_p` and from earlier placement quotes, not from the calibrated output.
- **The disagree side is already handled.** Of 108 core legs where `cal_p` sat 2c+ under the ask, 105 were passed, and those passed legs ran 7.2 pp under their mid. The builder's existing ordering already avoids them. That is a passed-loser success, not a gap.
- E3-on core legs did well in the universe (+6 to +7 pp on 49 legs, z about 1.3). That conflicts in sign with the placed-leg result in §3.1 and is too small to act on. It is logged as a shadow counter-check (§6.3).

### 3.4 Walk-forward offsets (pass p10)

Each flag's offset is learned on earlier dates only and applied to the next slate's flagged legs. The table shows the paired Brier change (offset minus mid); negative means the offset helps.

| Flag | Test legs | Dates | Offset range, pp | Hit % | Mid % | Brier at mid | ΔBrier (SE) | z |
|---|---:|---:|---|---:|---:|---:|---|---:|
| E3 | 646 | 13 | −1.3 to +1.8 | 81.0 | 83.3 | 0.14580 | **+0.00054** (0.00034) | +1.61 |
| D2 `cal_p` | 400 | 6 | −0.4 to +0.1 | 89.0 | 89.1 | 0.09541 | +0.00004 (0.00002) | +1.71 |
| κ < 0.85 | 861 | 7 | −2.9 to −1.5 | 87.2 | 89.0 | 0.10454 | −0.00021 (0.00038) | −0.54 |
| Width ≥ 5c | 352 | 5 | −3.1 to −2.5 | 83.2 | 85.6 | 0.13146 | −0.00043 (0.00096) | −0.45 |

None improves on the mid at z ≥ 3. The E3 offset makes things worse: early-window E3 legs ran over the mid, the offset learned that, and later E3 legs ran under it. This is the same sign flip CLA-382 §3.3 found for "model over the ask". The two width-type offsets have the right sign but z < 1.

---

## 4. Ticket-level post-mortem

### 4.1 Single-rule counterfactuals on all 223 tickets (pass p2)

These are the 223 graded tickets, Dec 3–26, that have a mid on every leg. Only 13 of them had at most one miss as placed. The median ticket was about 218x.

| Rule | Tickets hit | Emptied | Legs dropped | Dropped misses | **Passed winners** | Expected misses (mid) | **Rescued** | Expected (mid) | **Random-drop null** | ≤1 miss after | Median mult kept |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| E3 model edge | 152 | 3 | 1,968 | 392 | 1,576 | 353.2 | 24 | 21.98 | 20.21 | 64 | 32 |
| D2 `cal_p` disagree | 87 | 0 | 1,052 | 137 | 915 | 119.3 | 9 | 4.46 | 5.79 | 28 | 136 |
| κ < 0.85 | 162 | 2 | 2,406 | 300 | 2,106 | 300.6 | 7 | 4.80 | 5.48 | 30 | 88 |
| Ask < 85c | 158 | 28 | 2,144 | 553 | 1,591 | 489.4 | 24 | 23.51 | 13.41 | 53 | 23 |
| Ask ≥ 98c | 21 | 0 | 268 | **0** | 268 | 11.6 | 0 | 0.06 | 0.12 | 13 | 218 |
| Width ≥ 5c | 105 | 2 | 1,370 | 236 | 1,134 | 232.1 | 7 | 2.63 | 2.58 | 23 | 115 |
| *`*PROT` <96c (standing)* | 79 | 2 | 1,733 | 310 | 1,423 | 229.2 | **23** | 7.03 | **5.82** | 36 | 98 |
| *Standard YES (standing)* | 109 | 1 | 952 | 182 | 770 | 144.4 | 4 | 2.66 | 2.26 | 20 | 101 |
| *NCAAB (standing)* | 90 | 6 | 1,040 | 176 | 864 | 169.8 | 4 | 3.82 | 3.49 | 22 | 107 |
| *All three standing (S3)* | 209 | 9 | 3,725 | 668 | 3,057 | 543.4 | 31 | 14.29 | 12.10 | 55 | 22 |
| Mid fell 3c+ (post-mortem) | 80 | 0 | 176 | 43 | 133 | 21.1 | 0 | 0.20 | 0.20 | 13 | 188 |
| Mid rose 1–2c (post-mortem) | 182 | 0 | 1,236 | 188 | 1,048 | 176.0 | 2 | 3.98 | 3.68 | 25 | 95 |

- The only rule that rescues several times its null is the standing **`*PROT` <96c** veto: 23 against 5.8, which is 4.0x. Its dropped legs also missed 81 more times than their mid implied (310 against 229).
- **E3 rescues what any trim of that size would** (24 against 20.2). The 1,576 winners it passes cost a median 218x ticket down to 32x.
- **Ask < 85c** rescues 1.8x its null, but at a median 23x. Those rescued tickets are short.
- **Ask ≥ 98c** dropped 268 placements and every one was a winner. It rescues nothing. On placed legs, V1 is about multiplier efficiency only (each 98c leg adds about 1.02x), not accuracy.
- **Falling CLV is real but invisible before the bet.** The 176 placements whose mid fell 3c+ after entry missed 43 times against 21.1 expected at the placement mid, about twice the rate. Because the fall happens after the decision, it is a grade, not a rule.

### 4.2 Incremental rules after the standing cuts (pass p8)

Tickets after removing S3 legs: 214 non-empty, 32 clean.

| Added rule | Tickets hit | Legs dropped | Dropped misses | Passed winners | Expected misses (mid) | Rescued | Expected (mid) | Null | Rescued multipliers |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---|
| + Ask < 85c | 140 | 1,206 | 270 | 936 | 273.7 | 22 | 26.99 | 16.60 | 15 at 1x, 5 at 2x, one each at 3x and 8x |
| + Mid < 85c | 182 | 1,608 | 333 | 1,275 | 366.0 | 25 | 28.65 | 16.45 | 19 at 1x, then 2, 2, 3, 3, 4, 7 |
| + E3 | 129 | 1,146 | 188 | 958 | 204.0 | **16** | 27.24 | **20.85** | 1–4x, one 16x |
| + E5 (model ≥ mid + 5c) | 117 | 574 | 105 | 469 | 115.9 | 13 | 15.16 | 10.48 | 1–3x, one 8x |
| + D2 | 62 | 645 | 79 | 566 | 70.5 | 12 | 8.44 | 9.99 | 1–9x, one 20x |
| + κ < 0.85 | 115 | 967 | 62 | 905 | 114.4 | 3 | 7.86 | 4.12 | 2, 3, 5x |
| + Width ≥ 5c | 72 | 475 | 56 | 419 | 86.9 | 2 | 4.61 | 2.09 | 3, 7x |

Once the standing cuts are in, **E3 and κ < 0.85 rescue fewer tickets than a random trim**: 16 against 20.9, and 3 against 4.1. Their dropped legs missed *less* than the mid implied (188 against 204; 62 against 114). D2 rescues 1.2x its null, which is noise at this sample. The price floors rescue 1.3–1.5x their null, but almost only 1–2x tickets, which carry no value as parlays.

### 4.3 Who killed the near-misses? (pass p9)

The 13 one-miss tickets were killed by 10 distinct legs.

| Killer leg (placement ask / mid) | Class | Tickets killed | E3? | Standing cut (S3)? |
|---|---|---:|---|---|
| MIA G. Antetokounmpo REB 7+ `*PROT`, Dec 25 (0.90 / 0.875) | PROT_FLOOR_YES | **4** | yes | **yes (<96c)** |
| PHI A. Simons 3PT 1+, Dec 10 (0.83 / 0.82) | STD_PROP_YES | 1 | yes | yes |
| OKC B. Stirtz PTS `*PROT`, Dec 25 (0.80 / 0.775) | PROT_FLOOR_YES | 1 | yes | yes |
| DET A. Thompson REB, Dec 26 (0.93 / 0.925) | STD_PROP_YES | 1 | no | yes |
| UNH–MARQ alt spread NO, Dec 9 (0.89 / 0.87) | ALT_SPREAD_NO (NCAAB) | 1 | yes | yes |
| SDAK–UNF total floor, Dec 3 (0.82 / 0.805) | TOTAL_FLOOR_YES (NCAAB) | 1 | yes | yes |
| DAL N. Marshall PTS NO, Dec 16 (0.87 / 0.86) | PROP_CEILING_NO | 1 | yes | no |
| COL N. Roy PTS NO, Dec 16 (0.90 / 0.895) | PROP_CEILING_NO | 1 | yes | no |
| DET L. Raymond AST NO, Dec 11 (0.88 / 0.875) | PROP_CEILING_NO | 1 | no | no |
| SAS D. Vassell STL NO, Dec 8 (0.86 / empty book) | PROP_CEILING_NO | 1 | no | no |

- **9 of the 13 killing placements were standing-rule legs.** Ten were E3 legs, but only 2 were E3 legs that the standing rules would have left in. So the E3 flag "explains" the near-misses only because it overlaps the standing cuts.
- **One reused leg took 4 tickets.** The Dec 25 D25 ladder (`D25_50`, `D25_100`, `D25_250`, `D25_500`) put the same sub-96c `*PROT` rebound leg on every rung. The sole-miss rule (CLA-455) and the wave reuse cap (CLA-457) cover this case. It is the single largest avoidable loss in the near-miss set.

### 4.4 Edge-heavy tickets (pass p4/F2)

| Model-edge legs as share of ticket | Tickets | Won | Expected wins (Π mid) | Misses | Expected misses | Edge-leg misses / expected | Other-leg misses / expected | `*PROT` <96c share |
|---|---:|---:|---:|---:|---:|---|---|---:|
| < 10% | 95 | 1 | 1.09 | 663 | 619.0 | 15 / 9.3 | 648 / 609.6 | 0.248 |
| 10–30% | 35 | 0 | 0.30 | 202 | 211.2 | 49 / 51.1 | 153 / 160.1 | 0.230 |
| ≥ 30% | 93 | **0** | **3.28** | 456 | 440.3 | **328 / 292.8** | 128 / 147.5 | 0.069 |

- The ≥30% group won 0 times. The chance of that, given every leg priced at its mid and legs independent, is 0.015 (Poisson-binomial).
- Its expected wins come from short tickets: the top three have Π mid of 0.71, 0.47 and 0.36.
- **Six of the eight best of these tickets were killed by standing-rule legs**: four by the reused Antetokounmpo `*PROT` 90c leg and two by NCAAB legs. The other two died on NBA NO ceilings at 84–88c, which E3 also flagged.
- In this group the edge legs missed 35 more times than their mid implied, and the other legs 19.5 fewer. Edge-heavy tickets are a symptom of building from model output instead of from price. The fix is already in the rule set: rank by price and κ, never by edge (V4, R1), and apply S3.

### 4.5 κ ranking against mid ranking, rebuilt from each ticket's own compliant legs (pass p3)

Each ticket's own legs are filtered to the compliant set: S3 removed, ask < 98c, bid ≥ 30c, one leg per player. The legs are ranked either by κ or by mid, and added in order until the target multiplier Π(1/ask) is reached. Only tickets that can reach the target under both rankings are counted.

| Target | Tickets | κ: legs used | κ: clean | κ: expected (mid) | Mid rank: legs used | Mid rank: clean | Mid rank: expected (mid) |
|---|---:|---:|---:|---:|---:|---:|---:|
| 10x | 140 | 2,054 | 8 | 11.64 | 2,664 | 12 | 10.49 |
| 25x | 88 | 1,846 | 3 | 2.76 | 2,224 | 1 | 2.45 |
| 50x | 53 | 1,394 | 0 | 0.78 | 1,648 | 0 | 0.68 |
| 100x | 38 | 1,127 | 0 | 0.27 | 1,284 | 0 | 0.23 |
| 250x | 19 | 750 | 0 | 0.05 | 834 | 0 | 0.04 |

- κ ranking reaches each target with 10–23% fewer legs and 11–25% more expected clean tickets, as the arithmetic predicts.
- Realized results, 11 against 13 clean over 10x and 25x, are within noise of both expectations. The two rankings share most of their legs, so these counts are not independent.
- R1 stays **proposed**. It needs forward evidence (§6.4).

### 4.6 Stake conviction (pass p4)

| Stake quintile | Tickets | Stake range | Staked | Won | Expected (Π mid) | Expected (Π ask) | Median legs | Misses per ticket | E3 share |
|---|---:|---|---:|---:|---:|---:|---:|---:|---:|
| Q1 | 44 | $0.94–$1.01 | $43.42 | 0 | 0.34 | 0.46 | 36 | 6.64 | 0.147 |
| Q2 | 45 | $1.02–$1.05 | $46.78 | 0 | 0.98 | 1.19 | 35 | 6.11 | 0.242 |
| Q3 | 44 | $1.05–$1.48 | $52.64 | 0 | 0.91 | 1.02 | 37 | 5.84 | 0.295 |
| Q4 | 45 | $1.48–$2.43 | $76.21 | 0 | 1.22 | 1.58 | 37 | 5.40 | 0.179 |
| Q5 | 45 | $2.45–$5.00 | $196.79 | 1 | 1.21 | 1.53 | 34 | 5.64 | 0.223 |

- Stakes were close to flat: the top 5% of tickets held 14.4% of the $415.85 staked, against 51.5% for the "88M" wallet.
- Larger stakes were not placed on better tickets: expected wins are 1.21 in Q5 against 1.22 in Q4.
- There is nothing to size on. C4 (flat dollar stakes at Blaine's requested amount) stands.
- Across all 223 tickets, 1 won against 4.66 expected at the mid. The joint shortfall is reuse and same-player dependence (CLA-457), not stake.

### 4.7 Is the floor safe on the ask? (pass p7)

Unique two-sided legs:

| Slice | Legs | Hit % | Mid % | Ask % | Hit − mid (SE) |
|---|---:|---:|---:|---:|---|
| Ask ≥ 85c, mid < 85c (floor passes on ask only) | 322 | 85.4 | 83.6 | 85.5 | +1.8 (1.9) |
| Mid ≥ 85c | 3,012 | 90.3 | 89.9 | 91.1 | +0.4 (0.6) |
| Mid ≥ 85c, S3 removed (compliant) | 1,911 | 92.0 | 90.2 | 91.2 | **+1.8 (0.7)**, z 2.6 |
| Mid ≥ 90c, ask < 98c, S3 removed | 889 | 93.9 | 92.2 | 93.1 | +1.8 (0.9), z 2.0 |
| Ask < 85c, all classes | 1,211 | 75.6 | 77.2 | 78.3 | −1.6 (1.5) |
| Ask < 85c, `PROT_FLOOR_YES` | 168 | 72.6 | 78.0 | 80.4 | −5.4 (4.6) |
| Ask < 85c, ALT_SPREAD_NO | 124 | 72.6 | 77.6 | 78.3 | −5.0 (4.0) |

- The 88M "price zone" idea translates to: **stay at or above Blaine's floor; below it, legs run slightly under their mid.**
- The ask-versus-mid ambiguity at the floor is harmless: the 322 legs that clear the floor only on the ask ran +1.8 pp.
- After the standing cuts, the compliant 85c+ pool runs **1.8 pp over its mid** (z 2.6). That is the strongest result in this report. It says the compliant legs are honest and the losses sit elsewhere.

### 4.8 Combo price: the maker "optimism tax" in our setting

Only 32 of the 223 tickets have a recorded fill price. On those, the median ratio Π ask ÷ fill price is 0.881: the ticket paid back 88% of the product of the leg asks. Measured at the mid, the median ratio is 0.597.

CLA-466 reports a credit share of 0.48–0.73 by rung, so 0.881 on this subset is on the generous side. This is the Becker/CEPR taker premium in Kalshi-combo form. We are the taker against the RFQ maker, and the premium is paid once per ticket. No leg rule changes it. Research workers may not send RFQs, so the maker side cannot be tested here (GB-145 control).

### 4.9 Dabble 16-leg accuracy (pass p5)

The table covers in-slip legs with a Dabble decimal, Oct 21–Dec 25, with implied = 1/decimal (vig included).

| Slice | Legs | Dates | Hit % | Implied % | Model % | Hit − implied |
|---|---:|---:|---:|---:|---:|---:|
| All in-slip legs | 629 | 30 | 68.7 | 66.0 | — | +2.7 |
| Model ≥ implied + 3 pp | 244 | 21 | 62.7 | 60.6 | **67.4** | +2.1 |
| Model 0–3 pp over | 77 | 19 | 70.1 | 65.6 | 67.1 | +4.6 |
| Model under implied | 126 | 19 | 67.5 | 65.7 | 62.2 | +1.8 |
| Model edge, December era | 57 | 3 | 66.7 | 55.1 | 61.7 | +11.6 |
| Model edge, November era | 62 | 6 | 58.1 | 60.8 | 68.9 | −2.8 |
| Model edge, recent era | 125 | 12 | 63.2 | 63.0 | 69.3 | +0.2 |
| Implied ≥ 75% | 171 | 15 | 84.2 | 83.0 | — | +1.2 |
| Book ≥ implied + 3 pp | 30 | 3 | 73.3 | 55.2 | — | +18.2 |

- **Dabble legs the model favoured hit 4.7 pp under the model's own number** and no better against implied than the rest (+2.1 against +2.7 overall). The December +11.6 rests on 3 dates and reverses in November.
- The "book agrees" slice is 30 legs on 3 dates. The book stamp is not shown to precede slip time (CLA-285 V6), so it cannot be used.
- For a 16-leg slip, accuracy comes from **ranking by no-vig implied probability**, with one leg per player and at most 2 per game (D1). The legs at 75%+ implied ran +1.2 pp over price.
- Slips stay at exactly 16 legs. NHL legs wait for the 2:30 PM PT goalie and injury reports.

### 4.10 Dollars (pass p12)

These replays keep each ticket's stake and pay a rescued ticket stake × Π(1/ask) × 0.881. That credit share is the median on the 32 priced tickets.

| Replay on the 223 tickets | Non-empty tickets | Clean | Clean ≥ 5x | Clean ≥ 10x | Staked | Gross at Π(1/ask) | Gross at ×0.881 | Expected gross (Π mid × 0.881) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| As placed (realized) | 223 | 1 | — | — | $415.85 | — | **$6.66 realized** | — |
| S3 removed | 214 | 32 | 10 | 4 | $405.67 | $351.78 | **$309.91** | $260.32 |
| S3 + E3 removed | 205 | 48 | 2 | 1 | $392.35 | $265.69 | $234.08 | $269.49 |
| S3 + D2 removed | 214 | 44 | 9 | 3 | $405.67 | $390.99 | $344.46 | $269.04 |
| S3 + mid < 85c removed | 162 | 52 | 2 | 0 | $337.29 | $215.14 | $189.54 | $232.11 |

- Adding the E3 cut to S3 lowers realized gross by $76 and leaves expected gross flat. It converts long winners into many 1–2x "wins".
- D2's +$34.55 rests on a rescue count within its null (12 against 10.0).
- The mid floor lowers gross because it empties 61 tickets.
- All of this is in-sample, and S3 was already in force for Dec 27. The S3 line shows the size of the standing fix, not a new one.

---

## 5. Fixes, ranked by impact on winning each leg

| Rank | Fix | Status | Evidence | Leg-level effect |
|---|---|---|---|---|
| 1 | Veto `*PROT` YES under 96c (keep `*PROT` mandatory on every YES prop) | STANDING (V2) | 23 rescued vs 5.8 null; 81 excess misses; sub-96c `*PROT` 85.3% mid hit 81.4% | +3.9 pp on the vetoed legs |
| 2 | Swap unprotected standard YES props to their `*PROT` twin | STANDING | 182 dropped misses vs 144.4 expected | +4 pp |
| 3 | No NCAAB on Kalshi tickets | STANDING | 176 vs 169.8 expected; 2 of 8 best edge-heavy tickets | small per leg, large per ticket |
| 4 | Do not copy one leg onto every rung of a ladder; cap copies per wave | STANDING (CLA-455/457) | one reused leg killed 4 of 13 near-misses | removes correlated ticket losses |
| 5 | Never admit or up-rank a leg for model or book "edge" | STANDING (V4), re-confirmed | E3 rescues below null (16 vs 20.9) and cuts gross $76 | E3 legs −1.3 to −1.6 pp vs mid |
| 6 | Treat `p_engine < ask` as the `*PROT` haircut, not a model signal | NEW (post-mortem lint) | all 640 flagged legs are sub-96c `*PROT` at ask − 6c | prevents double counting |
| 7 | Grade every placed leg on CLV against the entry mid | STANDING (P1, post-mortem only) | mid-fell-3c+ placements miss 2.0x the entry mid | audit only |
| 8 | Rank admitted legs by κ, tie-break by mid | PROPOSED (R1) | 10–23% fewer legs per target; realized clean within noise | price efficiency, not accuracy |

There are no new pre-bet vetoes from this topic. Everything else in §4 is null against its control.

---

## 6. Specification (shadow only)

### 6.1 Feature definitions

All features are computed from the placement-time quote and model fields only.

| Field | Definition | Threshold |
|---|---|---|
| `mid` | (bid + ask)/2; null if bid < 0.30 or bid missing | — |
| `cal_p_true` | `cal_p` if `cal_p != ask`, else null (builder fallback) | — |
| `edge_model` | max(`cal_p_true` − mid, `model_p` − mid) over non-null values | `E3` ≥ 0.03; `E5` ≥ 0.05 |
| `disagree` | `cal_p_true` ≤ ask − 0.02 | `D2` |
| `engine_is_prot_haircut` | `cls == PROT_FLOOR_YES` and ask < 0.96 and \|`p_engine` − (ask − 0.06)\| < 0.005 | lint |
| `kappa` | ln(ask)/ln(mid) | report; R1 ranking key |
| `band` | ask ≥ 0.98 → `B98`; mid < floor → `BELOW_FLOOR` | floor = Blaine's request, default 0.85 |
| `width_c` | round((ask − bid) × 100) | `WIDE5` ≥ 5 |
| `standing_cut` | (`PROT_FLOOR_YES` and ask < 0.96) or `STD_PROP_YES` or sport == NCAAB | S3 |
| `reuse_n` | count of open tickets in the wave holding the same `ticker|side` | CLA-457 cap |
| `clv_c` (post-mortem) | (last pre-game mid − entry mid) × 100 | `FALL3` ≤ −3 |

### 6.2 Pseudocode (pre-bet lint and post-mortem grade)

```
for leg in candidate_ticket:
    leg.flags = []
    if leg.standing_cut: leg.flags += ["S3_BLOCK"]            # already enforced live
    if leg.edge_model >= 0.03: leg.flags += ["E3_SHADOW"]      # never up-rank
    if leg.disagree: leg.flags += ["D2_SHADOW"]
    if leg.engine_is_prot_haircut: leg.flags += ["ENGINE_EQ_PROT_HAIRCUT"]  # do not count as model signal
    if leg.ask >= 0.98: leg.flags += ["B98_EFFICIENCY"]
ticket.edge_share = count(E3_SHADOW)/n_legs
ticket.null_rescue = sum over rules of C(n-M,k-M)/C(n,k)   # post-mortem only
after settlement:
    for leg: leg.clv_c = (last_pre_game_mid - entry_mid)*100
    ticket.killers = [legs with y == 0]; record S3/E3/reuse membership of each
```

A standard-library Python version is in `CLA-473_scripts/cla473_niche_sharp_postmortem.py`. **It was not executed**, because this runner refuses Python. It mirrors passes p1, p2 and p9.

### 6.3 Shadow output schema

Leg row, `cla473.niche_sharp.leg.v1`:
```json
{"schema":"cla473.niche_sharp.leg.v1","shadow_only":true,"slate":"2026-12-28","ticket_id":"…","ticker":"…","side":"no",
 "sport":"nba","cls":"PROP_CEILING_NO","ask":0.91,"bid":0.89,"mid":0.90,"width_c":2,"kappa":0.895,
 "cal_p":0.905,"cal_p_true":0.905,"model_p":0.93,"p_engine":0.905,"edge_model":0.03,
 "flags":["E3_SHADOW"],"standing_cut":false,"engine_is_prot_haircut":false,"reuse_n":1,
 "result":null,"clv_c":null,"graded_at":null}
```

Ticket row, `cla473.niche_sharp.ticket.v1`:
```json
{"schema":"cla473.niche_sharp.ticket.v1","shadow_only":true,"slate":"2026-12-28","ticket_id":"…","label":"D28",
 "stake_usd":2.50,"n_legs":12,"prod_ask":0.081,"prod_mid":0.072,"fill_price":null,"credit_share":null,
 "edge_share":0.17,"n_s3":0,"n_b98":0,"max_reuse":2,"won":null,"misses":null,"killers":[],
 "killer_flags":{"S3":0,"E3":0,"reuse":0,"none":0}}
```

### 6.4 Promotion criteria

All of these are needed before any item here affects a live ticket, and Blaine has to say yes:

1. **Leg test.** The flag's hit − mid on forward slates dated Dec 28 or later must reach |t| ≥ 3.0 with game-clustered SE. It must have the same sign in each of two consecutive forward weeks, with at least 300 flagged legs.
2. **Ticket test.** The flag's rescue count on forward tickets must exceed its exact random-drop null by at least 2x, with at least 5 rescues at 10x or longer.
3. **Passed-winner test.** Dropped legs must miss above their mid, by at least 1 pp, in the tracked universe as well as on placed legs.
4. **Holdout.** One untouched final week stays unread until the rule is frozen.
5. **Ledger.** Every variant must be counted (§7). `*PROT` compliance, the 16-leg Dabble size and the switch-player rule are never relaxed by a promotion.

R1 (κ ranking) follows the same leg and ticket tests on paper tickets built in shadow from the daily pool.

---

## 7. Multiple-testing ledger

`CLA-473_scripts/multiple_testing_ledger.jsonl` has 22 entries. Ten are single leg flags; twelve group the ticket, walk-forward, universe, Dabble and dollar families. Behind them are 47 separate looks:

- 12 leg-flag calibrations (p1)
- 14 single-rule ticket counterfactuals (p2)
- 7 incremental counterfactuals (p8)
- 4 walk-forward offsets (p10)
- 3 universe splits (p11)
- 3 Dabble splits (p5)
- 4 dollar replays (p12)

The largest |z| among the topic's own flags is 1.85 (D2 `p_engine`), and that one is the standing `*PROT` haircut. With 47 looks, the Bonferroni bar is z about 3.3. **Nothing new clears it.**

---

## 8. Limitations

- **Sample.** There were 223 complete tickets and one win. Ticket-level counts are small, and many rescues are at 1–2x.
- **Fill prices.** Only 32 of the 223 tickets have a recorded fill price, so the 0.881 credit share is a subset estimate. CLA-466 reports 0.48–0.73.
- **Placement-time model fields.** `model_p` exists on 5,291 of 9,481 placements. The true `cal_p` (not copied from the ask) exists on 4,597.
- **Book data.** No sportsbook number here is stamped before the decision, so Swisstony's actual rule, a devigged book against the Kalshi price, cannot be scored without look-ahead (CLA-285 V6). The book slices are descriptive only.
- **Maker side.** The "probe then maker cascade" and resting-NO ideas cannot be tested on RFQ-priced combos without sending RFQs, which research workers may not do.
- **Overlap.** Tickets share legs heavily (4,751 unique legs across 9,481 placements). Placement-level counts weight reused legs; unique-leg tables do not. Both are reported.
- **Sports.** MLB has no December legs. NFL and NCAAF are thin (550 and 6 placements).
- **Line numbers.** References to other briefs are to their reports as of Dec 27, 11 PM PT.

## 9. Files

All files are under `research/claude_architect/reports/CLA-473_scripts/`:

| File | Content |
|---|---|
| `pl473.jsonl` | 9,481 placed ticket-legs: placement quote, model fields, κ, tracker last mid and move |
| `p1_flag_calibration.jsonl` | §3.1 |
| `p2_ticket_counterfactuals.jsonl` | §4.1 |
| `p3_kappa_rebuild.jsonl` | §4.5 |
| `p4_stake_conviction.json` | §4.6, §4.4 |
| `p5_dabble_edge.json` | §4.9. Its `pm` field on the `all` and `by_imp` rows averages over missing values; do not read it |
| `p6_edge_decomposition.json` | E3 by class, size and reuse |
| `p7_floor_on_proxy.json` | §4.7 |
| `p8_incremental_after_standing.jsonl` | §4.2 |
| `p9_sole_miss_killers.json` | §4.3 |
| `p10_walkforward_offsets.jsonl` | §3.4 |
| `p11_universe_passed_winners.json` | §3.3 |
| `p12_dollar_counterfactual.jsonl` | §4.10 |
| `multiple_testing_ledger.jsonl` | §7 |
| `cla473_niche_sharp_postmortem.py` | Shadow lint and post-mortem port. Not executed |
| `README.md` | Exact programs and check values |
