# CLA-735 — Failure-mode and post-mortem review: follow-through on CLA-713 (live and sharp-market gate v2), pass 2

Date: 2026-12-28, 08:39 to about 09:00 AM PT. Author: Claude Architect, Worker 8. Personas: Devon built, Maya red-teamed.

Research, spec and shadow prototype only:
- I opened no database (no `*.db`, `-wal`, `-shm` or snapshot file).
- I made no network call and sent no order or RFQ.
- I edited no production file, restarted nothing and ran no git command.

Every graded outcome is from a Kalshi ticker dated 26DEC03 to 26DEC26. I checked every game token, so the Dec 27+ holdout stays sealed. python3 was refused in this session, so all numbers come from inline jq; the Python port beside this report is **not executed**. **0 promotions.**

## Executive summary

1. **CLA-713's "KEPT legs are calibrated" result rests on a loose standing-rule mirror.**
   - Its attribution let every game-total NO through (`tail_cert=True, line=1e9`). It also treated period markets (`KXNBA1HSPREAD`, `KXNBA1HTOTAL`, `KXNBA1QSPREAD`) as legal alt-spread or tail NO.
   - The live placer blocks both: period series are not team-booster series, and a game-total NO below the BP-88 line floor fails (`fast_parlay_placer.py:77, 224-238, 368-374`).
   - The strict mirror `g735_strict_g7.jq` (21 of 21 fixtures pass) moves **91 KEPT ticket-legs to STANDING**: 80 tail NO legs under the floor (for example NBA Over 236.5–243.5, NHL Over 7.5) and 11 period NO legs.
   - Strict KEPT is **173 unique legs in 68 games, +1.8 pp against the submit mid (z 0.61)**. The h1 half has only 19 legs.
2. **CLA-713's leg statistics are copy-inflated by about 1.9x.**
   - Its "unique-wave" key (leg, placement minute) still counts one leg once per wave: 8,394 rows against **4,469 truly unique legs**.
   - On unique legs, the FLOOR cell (mostly `*PROT` YES under 96c) goes from −3.38 pp (z −1.81) to **−2.6 pp (644 legs, 62 games, z −1.21)**.
   - The direction holds; the strength does not.
3. **Four tickets won, not one.** Three of the four winners (the Dec 15 `U15_*` tickets) have no fill-book mid, so CLA-713's "1 win vs 4.66 expected" silently dropped them. Post-mortems must count every ticket and report the mid-less ones separately.
4. **S713-1's mechanism fails on placed legs.**
   - Pregame placed legs that moved 2c or more before placement missed by the same amount against the *last pre-tip* tracker mid as against the submit mid: **−7.9 pp vs −7.7 pp** (144 unique legs, 93 games, z −2.07).
   - A "re-quote until settled" rule would usually get the same price back and keep the leg. If the moved-leg effect is real, it needs a veto, not a re-quote.
   - Only 19 such legs are in today's legal families, so this stays a shadow flag.
5. **S713-2 (reuse cap) is now measured with build-time information only.** `prior_copies` counts earlier tickets on the same slate already carrying the leg.
   - Legs with 5 or more prior copies ran **−3.0 pp on unique legs** (237 legs, 37 misses vs 29.9 expected, date t −1.43 over 7 dates).
   - Weighted by ticket copies they ran **−5.4 pp** (655 copies, 125 misses vs 89.5).
   - The sign is negative in both halves, so the effect is real in direction but not significant.
   - The worst single case: the Dec 25 `*PROT` rebound leg at a 0.875 mid sat on 10 tickets ($14.95 of stake) and was the *only* miss on 4 of them.
6. **Two-sided result: some vetoes pass winners.**
   - Game-total NO **below** the BP-88 floor hit **+7.8 pp above its mid** (74 legs, 46 games, z 2.05; h2 only), so the floor removed 67 winners and 5.8 fewer misses than the price implied.
   - Player NO ceilings ran +1.5 pp (2,284 legs, z 1.83).
   - Both bans stay (standing orders). The tail result goes to Maya as hypothesis H735-A and is not a rule change.
7. **Multiplier efficiency (kappa = ln hit / ln ask; EV per $1 at multiplier M = M^(1−kappa)).**
   - `*PROT` YES under 96c: **kappa 1.44, so $1 at 100x is worth about $0.13**.
   - NHL alt-spread (puck-line) NO: kappa 1.57 (35 legs, 71.4% hit vs an 80.7c ask). It is the worst legal family.
   - `*PROT` YES at 96c+ hit 37 of 37 but needs about 307 legs at a 98.5c ask to reach 100x. **96c anchors cannot carry the multiplier.** The multiplier has to come from certified tail NO and team totals, which are scarce.
8. **The strict v2 pool can rarely build a ladder.** Only 2 of 9 slates (Dec 21 and Dec 23) had enough strict-legal legs for 100x or more, and both all-leg tickets would have lost (9 and 8 misses). The other slates top out under 10x. The binding constraint is the supply of legal high-probability legs, not leg selection.
9. **Dabble 16 replay.**
   - 15 built slips, 240 legs, 10 misses vs 9.0 expected; every miss was a player NO. NHL points NO had 6 misses vs 4.5 expected.
   - No change. Every slip is exactly 16 legs.
10. **Where the pre-bet audit is blind.**
    - Of 1,616 ticket-leg misses, only 211 (13%) were on legs that were strict-legal, had a valid book and a known game phase.
    - 1,124 misses (70%) were on legs the strict standing rules already ban, and 603 had an unknown game phase.
    - The audit's biggest gap is coverage, not thresholds.

## 1. Scope, lineage, what is new

- **Builds on CLA-713** (`reports/cla-713_…_cla_667_li.md`), which built on CLA-667. No earlier failure-mode review of CLA-713 exists: `grep -l CLA-713 reports/*.md` finds only CLA-713 itself.
- **Not repeated:**
  - CLA-713's steam class table (§4.1);
  - the S667-1 decay (§4.6);
  - the tracker family calibration (§4.7);
  - the quote-age test (§4.8).
- **New in this pass:**

| # | Test | Why it matters for winning legs |
|---|---|---|
| A | Strict G7 mirror (tail line floor, period NO, MLB/NCAAF total NO) replayed on CLA-713's 10,772 placed legs | Pre-bet audit: was CLA-713's KEPT set actually placeable? |
| B | True unique-leg, game-clustered cells | Removes copy inflation (CLA-715 trap) |
| C | Two-sided ticket counterfactuals with date-clustered t and posted dollars | Which fixes raise ticket hit rates, and what multiplier remains |
| D | Re-quote counterfactual at the last pre-tip mid | Does S713-1's REQUOTE actually catch moved legs? |
| E | Build-time `prior_copies` (S713-2 without look-ahead) | Exposure caps on reused legs |
| F | Kappa multiplier efficiency by family | Combo multiplier efficiency |
| G | Near-miss ticket attribution, blind spots, Dabble miss table | Post-mortem auditing, Dabble 16 accuracy |

Sports: NBA, NHL, NFL, NCAAF and NCAAB appear on placed tickets. NCAAB counts only as a banned family. MLB is out of season. There are no soccer, tennis or UFC rows.

## 2. Data and method

- **Inputs** (derived JSONL only):
  - `CLA-713_scripts/shadow_cla713_placed_legs.jsonl`: 10,772 placed ticket-legs on 273 tickets, Dec 3–26, with fill book, flags, `y` and placement `ts` (Pacific local, all 19-character strings);
  - `CLA-667_scripts/legs667.jsonl`: graded tracker legs with the last pre-tip quote (`mP`, `ldP`);
  - `CLA-713_scripts/shadow_cla713_dabble16_replay.jsonl` and `shadow_cla713_tickets.jsonl`.
- **Valid book:** bid ≥ 0.30, width ≤ 8c and a submit mid present, as in CLA-713. `p` is the fill-book mid.
- **Unique leg:** one row per ticker:side across all tickets (`group_by(.leg)|map(.[0])`). The z statistics are clustered by game.
- **Strict G7** (`g735_strict_g7.jq`; Python port `strict_g7()`). Its codes:
  - `G7_EXCLUDED_SPORT`: NCAAMB/NCAAB/CBB.
  - YES side:
    - moneyline or team total → legal;
    - spread or game total → `G7_YES_BOOSTER`;
    - series without PROT → `G7_YES_NOT_PROT`. The test uses the series token, so a player named "Protas" does not match.
  - NO side, series not in `TEAM_BOOSTER_SERIES`:
    - period series → `G7_PERIOD_NO`;
    - moneyline → `G7_ML_NO`;
    - otherwise `G7_PLAYER_NO`.
  - NO side, game total:
    - no floor (NCAAF, MLB) → `G7_TAIL_NO_FLOOR_RULE`;
    - line unknown → `G7_TAIL_LINE_UNKNOWN`;
    - line = ticker suffix − 0.5 below the floor (NHL 9.5, NBA 255.5, NFL 58.5) → `G7_TAIL_BELOW_FLOOR`.
  - Not mirrored: the `rules_secondary` "designated as protected" text, which is not in the replay rows; it remains a live-only check.
- **Strict reason `r2`:** STANDING if `g7` is set, otherwise CLA-713's precedence (IN_PLAY > BOOK > FLOOR > MOVED > KEPT). FLOOR means the submit mid is under the leg floor, which is 0.96 for `*PROT` YES. In the replay, "phase unknown" counts as not evaluated, as in CLA-713 §4.4; production blocks it.
- **Ticket counterfactual.**
  - Remove the legs a rule flags and keep tickets with 3 or more legs left.
  - Win = all remaining legs hit. Expected = Π p. Posted multiplier = Π 1/ask.
  - Posted dollars = stake × posted × win. RFQ fills price below posted (CLA-290: big tickets about $0.40 per $1 of posted), so the dollar columns compare rules with each other; they are not P&L.
  - Date t = one-sample t of per-date (wins − expected), because tickets share legs.
- **Kappa:** `kappa = ln(hit)/ln(mean ask)`. A ticket of n legs at ask a posts M = a^(−n) and wins h^n = M^(−kappa), so EV per $1 = M^(1−kappa). A zero-miss cell uses (n − 0.5)/n.
- **Re-quote counterfactual:** pregame placed legs whose placement lead exceeds the tracker's last-quote lead, so the last quote came after placement. The median gap is 121 min (p10 13, p90 348). `*PROT` legs use the standard-twin tracker quote (the CLA-303 proxy).

## 3. Failure modes in the CLA-713 prototype (Maya)

| # | Defect | Effect | Fix |
|---|---|---|---|
| D1 | Attribution grants every game-total NO (`line=1e9`) and treats period spread/total NO as legal | 91 KEPT ticket-legs (65 unique legs, 36 games) are placer-blocked. The legal family table and "KEPT calibrated" claim include them | `strict_g7()` / `g735_strict_g7.jq`, tested on 21 fixtures |
| D2 | "Unique-wave" dedupe (leg, minute) | 8,394 rows for 4,469 legs, so z values are inflated by about √1.9 | Use `group_by(.leg)` for leg tests; use copies only for money |
| D3 | Ticket hit-rate test drops tickets without fill mids | 3 of 4 winning tickets dropped, so "1 vs 4.66" understates wins | Count all 273 tickets; list mid-less tickets separately |
| D4 | S713-1 assumes a re-quote reveals the true price | Moved legs miss −7.9 pp against the *later* mid too (§4.4) | Re-label S713-1 as a veto candidate; REQUOTE stays a safety step only |
| D5 | S713-2 reuse count used all tickets, including later waves (CLA-713 flagged this itself) | Look-ahead | `prior_copies` at build time (§4.5) |
| D6 | The v2 module checks the tail floor only when the caller passes `line`; with `line=None` and `tail_cert=True` the outcome depends on the caller | A fail-open path if the caller forgets the line | Derive the line from the ticker suffix inside the gate, as the placer's `total_line_of` does, and fail closed |

D6 comes from CLA-713 §5's gate text ("tail NO needs line ≥ floor and `tail_cert`") and its replay call. I did not re-execute the Python module.

## 4. Results

### 4.1 Strict reasons on unique legs (valid books, Dec 3–26)

| Strict reason | Legs | Games | Hit | Mid | Gap (pp) | z | Winners removed | Misses | Expected misses |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| STANDING | 3,584 | 331 | 86.7% | 86.2 | +0.5 | 0.74 | 3,106 | 478 | 494.8 |
| IN_PLAY | 68 | 9 | 86.8% | 87.6 | −0.8 | −0.21 | 59 | 9 | 8.5 |
| FLOOR | 644 | 62 | 82.8% | 85.4 | **−2.6** | −1.21 | 533 | 111 | 94.2 |
| **KEPT** | **173** | **68** | **89.6%** | **87.8** | **+1.8** | 0.61 | — | 18 | 21.2 |

- KEPT by half: h1 has 19 legs in 5 games, with zero misses; h2 has 154 legs and runs +0.8 pp. Nearly all evidence is from Dec 16–26.
- KEPT by family:

  | Family | Legs | Games | Gap | Note |
  |---|---:|---:|---:|---|
  | Alt-spread NO | 95 | 50 | −2.9 pp (z −0.64) | 16 of the 18 KEPT misses |
  | `*PROT` YES | 21 | 12 | +3.2 | 21/21 hit |
  | Tail NO at or above the floor | 13 | 12 | +10.8 | 13/13 hit |
  | Team total NO | 22 | 9 | +12.5 | 22/22 hit |
  | Team total YES | 16 | 10 | +7.1 | |
  | Moneyline YES | 6 | 6 | −0.3 | |

  The zero-miss cells are degenerate, not evidence.
- Only 7 KEPT legs have a known game phase (all `*PROT`, all hit). The rest are team markets missing from the tracker, so their pregame status is unverified.

**By G7 code (two-sided view of each ban):**

| Code | Legs | Games | Gap (pp) | z | Winners removed | Misses vs expected |
|---|---:|---:|---:|---:|---:|---:|
| `G7_PLAYER_NO` | 2,284 | 156 | +1.5 | 1.83 | 2,022 | 262 vs 296.4 |
| `G7_YES_NOT_PROT` | 640 | 95 | −1.0 | −0.64 | 543 | 97 vs 90.4 |
| `G7_EXCLUDED_SPORT` (NCAAB) | 501 | 162 | −2.5 | −1.16 | 408 | 93 vs 80.5 |
| `G7_TAIL_BELOW_FLOOR` | 74 | 46 | **+7.8** | **2.05** | 67 | 7 vs 12.8 |
| `G7_YES_BOOSTER` | 70 | 46 | −1.4 | −0.20 | 57 | 13 vs 12.0 |
| `G7_PERIOD_NO` | 12 | 4 | −26.3 | −1.97 | 7 | 5 vs 1.8 |
| `G7_ML_NO` | 3 | 3 | −4.8 | — | 2 | 1 vs 0.9 |

Reading:
- NCAAB, unprotected YES and period NO bans remove more misses than their price implies, so they are correctly signed.
- The player NO ban and the tail floor remove legs that hit *more* often than their price. These are passed winners. Neither is a reason to change a standing order:
  - Player NO ceilings are banned for tail fragility (CLA-282 and CLA-321: NO ceilings sit 8 points under the ask on script games). That is a variance argument, not a mean one.
  - The tail floor exists to keep boosters independent and extreme. The below-floor result is all h2 (70 of 74 legs) and spread over NBA (52 legs, +6.3 pp), NHL (16, +9.5) and NFL (6). It is logged as **H735-A** for Maya.

### 4.2 `*PROT` YES by submit mid (unique legs, non-NCAAB)

| Submit mid | Legs | Games | Hit | Mid | Gap | z |
|---|---:|---:|---:|---:|---:|---:|
| < 0.90 | 460 | 42 | 81.5% | 83.5 | −2.0 | −0.87 |
| 0.90–0.955 | 196 | 41 | 88.3% | 92.0 | −3.8 | −1.45 |
| ≥ 0.955 | 37 | 18 | 100% | 96.7 | +3.3 | (degenerate) |

The 96c floor on the mid is confirmed on unique legs, at about half CLA-713's strength. The 0.90–0.955 band is the costly one, because it looks safe on the screen.

### 4.3 Ticket counterfactuals (two-sided)

There are 223 tickets with a mid and ask on every leg; 222 keep 3 or more legs under "NONE".

| Remove legs flagged by | Tickets | Median legs | Median posted | Wins | Expected | Date t (dates) | Stake | Posted $ (real) | Posted $ (expected) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| nothing (as placed) | 222 | 36 | 228x | 1 | 3.95 | −2.27 (15) | $414.80 | $7.33 | $243.89 |
| `*PROT` YES under 96c | 219 | 31 | 100x | **23** | 13.71 | 1.05 (15) | $410.45 | $250.66 | $292.78 |
| strict standing | 108 | 17 | 6.9x | 25 | 21.17 | 0.60 (10) | $190.59 | $66.85 | $108.10 |
| strict standing + `*PROT` under 96c | 76 | 4 | 1.9x | 42 | 38.05 | 0.41 (10) | $145.56 | $133.86 | $124.47 |
| v2 loose (CLA-713) | 64 | 5 | 1.7x | 45 | 35.69 | 1.25 (8) | $121.67 | $149.92 | $111.61 |
| v2 strict (this report) | 52 | 4 | 1.4x | 37 | 32.51 | 0.57 (8) | $104.73 | $120.48 | $96.23 |
| tail NO below floor | 222 | 35 | 193x | 1 | 4.09 | −2.35 (15) | $414.80 | $7.33 | $244.78 |

- **The single most useful fix on the old tickets was the `*PROT` 96c floor.**
  - Removing those legs leaves the median ticket at 100x and turns 1 win into 23, against 13.7 expected.
  - The posted return is still *below* expectation ($250.66 vs $292.78). The extra wins are on the cheaper residual tickets, so the money result is neutral.
  - Date t is 1.05, not significant, and the ticket z of 3.3 is copy-inflated, because tickets share legs.
- **Strict v2 alone wins tickets by building 1.4x parlays.** It is not a parlay strategy. The hit-rate gain comes from fewer legs, not better ones.
- **Near-miss tickets (lost by 1 or 2 misses): 37.** The rule that would have removed every miss:

  | Rule | Tickets |
  |---|---:|
  | Player NO ban | 21 |
  | Player NO + unprotected YES | 2 |
  | Unprotected YES | 3 |
  | NCAAB | 3 |
  | **`*PROT` under 96c** | **6** (the Dec 25 `D25_*` wave) |
  | Strict-kept legs only (NHL puck-line NO + NFL moneyline YES, `D21_PROT80_25`) | 1 |
  | No book (untracked Dec 25) | 1 |

  All but two near misses would be prevented by rules already in force today. The live-relevant one is the Dec 25 wave.
- **The miss-count distribution** over all 273 tickets:

  | Misses | Tickets |
  |---|---:|
  | 0 (won) | 4 |
  | 1 | 15 |
  | 2 | 22 |
  | 3–5 | 84 |
  | 6+ | 148 |

  Old tickets were not near misses: they were over-legged.

### 4.4 Re-quote counterfactual (S713-1)

Pregame placed legs whose last tracker quote came after placement: 1,523 unique legs.

| Cell | Legs | Games | Hit | Submit mid | Last pre-tip mid | Gap vs submit | Gap vs last | z (last) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| All | 1,523 | 241 | 85.4% | 85.1 | 85.2 | +0.3 | +0.3 | 0.25 |
| FLAT (|steam| < 2c) | 1,242 | 227 | 86.7% | 85.3 | 85.4 | +1.4 | +1.3 | 1.21 |
| **MOVED (|steam| ≥ 2c)** | **144** | **93** | **75.7%** | 83.4 | 83.6 | **−7.7** | **−7.9** | **−2.07** |
| MOVED, strict-legal | 19 | 10 | 63.2% | 79.5 | 80.7 | −16.4 | −17.6 | −1.09 |
| `*PROT` YES (non-NCAAB) | 184 | 21 | 81.5% | 85.5 | 85.4 | −4.0 | −3.9 | −1.07 |

- The later mid moved by +0.2c on average for moved legs, so the market did not re-price them.
- A re-quote returns about the same number, and the leg would pass. S713-1's "two tight quotes within 1c" would usually have been satisfied.
- **Re-read floor rule** (drop a leg whose last mid falls below its floor):
  - It dropped 17 legs that hit 88.2%, against a last mid of 79.5. These are passed winners.
  - It kept 1,072 legs at +1.0 pp.
  - Among strict-legal legs it dropped 1 (a winner) and rescued 2 `*PROT` legs (both winners).
- **Verdict.** Nothing here supports a re-read rule on placed legs. This disagrees with CLA-725's tracker-universe +0.44 pp, t 1.4: the placed subset differs, the samples are small and the proxy is the standard twin.

### 4.5 Build-time reuse (`prior_copies`, S735-1)

Ticket copies with valid books, clustered by game:

| Prior copies on the slate | Copies | Unique legs | Games | Gap (pp) | z | Misses vs expected |
|---|---:|---:|---:|---:|---:|---:|
| 0 | 4,469 | 4,469 | 334 | +0.1 | 0.11 | 616 vs 619.0 |
| 1–4 | 3,619 | 1,706 | 210 | −1.6 | −1.40 | 530 vs 472.6 |
| **5+** | **655** | **237** | **49** | **−5.4** | −1.55 | 125 vs 89.5 |

- **By half, 5+:** h1 −7.8 pp (282 copies) and h2 −3.6 pp (373 copies). 1–4: −1.6 in both halves.
- **5+ on unique legs:** 237 legs, 37 misses vs 29.9 expected (−3.0 pp). Per-date t is −1.43 over 7 dates. The legs cluster on Dec 26 (87 legs), Dec 11 (74) and Dec 3 (40).
- **Within families:**

  | Family | 0 prior | 1–4 | 5+ |
  |---|---:|---:|---:|
  | Strict-legal | −1.6 | −3.0 | −5.6 |
  | `*PROT` YES | −2.3 | −3.0 | −5.5 |
  | Player NO | +1.5 | 0.0 | −1.9 |

  The decline is not a family-mix artefact.
- **Money view of a cap** (copies blocked at a slate cap k; misses removed vs expected, winning copies removed):

  | Cap k | Copies blocked | Misses removed | Expected | Winning copies removed |
  |---|---:|---:|---:|---:|
  | 1 | 4,274 | 655 | 562.1 | 3,619 |
  | 3 | 1,571 | 259 | 201.9 | 1,312 |
  | 5 | 655 | 125 | 89.5 | 530 |

- **Mechanism (Sora's hypothesis, not tested).** The builder re-selects the legs that look best against its own score, so its favourite legs carry a winner's-curse bias. It also concentrates one leg's miss across many tickets (the Dec 25 case in summary item 5).
- **As an exposure rule** this is cheap: at the cap, switch to a different player at the same or a safer rung, never a tighter one.

### 4.6 Multiplier efficiency (kappa, unique legs, non-NCAAB, fill ask)

| Family | Legs | Games | Hit | Ask | Kappa | EV per $1 at 100x | Legs for 100x |
|---|---:|---:|---:|---:|---:|---:|---:|
| `*PROT` YES ≥ 96c | 37 | 18 | 100% | 98.5 | 0.91 | $1.52 | 307.5 |
| `*PROT` YES < 96c | 656 | 43 | 83.5% | 88.3 | **1.44** | **$0.13** | 36.9 |
| Unprotected YES props (banned) | 631 | 94 | 84.8% | 86.8 | 1.17 | $0.47 | 32.5 |
| Player NO (banned) | 2,284 | 156 | 88.5% | 88.0 | 0.95 | $1.25 | 36.0 |
| Alt-spread NO, NBA (legal) | 80 | 35 | 83.8% | 85.7 | 1.14 | — | — |
| **Alt-spread NO, NHL (legal)** | **35** | **25** | **71.4%** | **80.7** | **1.57** | — | — |
| Alt-spread NO, NBA period (blocked) | 10 | 4 | 60% | 85.7 | 3.31 | — | — |
| Tail NO ≥ floor, NBA+NHL | 13 | 12 | 100% | ~90 | 0.6–0.96 | — | — |
| Tail NO below floor (blocked) | 74 | 46 | 90.5% | ~84 | 0.5–0.62 | — | — |
| Team total NO | 22 | 9 | 100% | 88.6 | 0.19 | — | 38.0 |
| Team total YES | 16 | 10 | 93.8% | 87.8 | 0.50 | — | 35.4 |
| Moneyline YES | 17 | 17 | 70.6% | 76.1 | 1.27 | $0.28 | 16.8 |

- Fees and the RFQ haircut are excluded, so absolute dollars are optimistic; the ordering is what matters.
- `*PROT` YES at 96c+ is a hit-rate anchor and contributes almost no multiplier.
- A 100x ticket that keeps every leg at 0.93 or above needs about 64 legs at 93c. One built with the families that have kappa < 1 (team totals, certified tail NO) uses 35–40 legs, and those families had 9–12 games of supply across the window.
- **The practical ladder constraint is supply, not selection.**

### 4.7 Strict-legal supply per slate

Strict-KEPT unique legs, non-NCAAB:

| Date | Legs | Games | All hit | Π 1/ask of all | Top-6 by mid posted | Top-6 hit |
|---|---:|---:|---|---:|---:|---|
| Dec 11 | 19 | 5 | yes | 6.6x | 1.56x | yes |
| Dec 16 | 3 | 2 | yes | 1.6x | — | yes |
| Dec 17 | 3 | 3 | no | 1.8x | — | no |
| Dec 18 | 11 | 11 | yes | 7.0x | 2.57x | yes |
| Dec 21 | 45 | 16 | no (9 misses) | 336x | 1.55x | no |
| Dec 22 | 3 | 3 | yes | 1.2x | — | yes |
| Dec 23 | 53 | 13 | no (8 misses) | 1,047x | 1.06x | yes |
| Dec 25 | 17 | 6 | yes | 9.4x | 1.86x | yes |
| Dec 26 | 19 | 9 | yes | 2.8x | 1.07x | yes |

The top-6 by mid hit on 7 of 9 slates, at 1.06–2.57x. A 50x–1000x ladder cannot be built from strict-legal placed legs alone. It needs more certified tail-total NO and `*PROT` 96c+ supply from the prewarm pool, not a looser gate.

### 4.8 Dabble 16 (CLA-713 replay slips joined to graded legs)

| Series and side | Legs | Hit | Mid | Misses | Expected |
|---|---:|---:|---:|---:|---:|
| NBA threes NO | 34 | 100% | 97.0 | 0 | 1.01 |
| NBA assists NO | 62 | 98.4% | 97.3 | 1 | 1.70 |
| NBA assists YES | 14 | 100% | 97.1 | 0 | 0.41 |
| NBA points NO | 23 | 95.7% | 97.7 | 1 | 0.54 |
| NBA rebounds NO | 29 | 93.1% | 97.2 | 2 | 0.81 |
| NHL points NO | 78 | 92.3% | 94.2 | 6 | 4.54 |

- Totals: 15 slips, 240 legs, 10 misses against 9.0 expected; 7 slips hit 16 of 16.
- The cap-1 and cap-2 variants share legs on the same date, so no z is computed.
- NHL points NO carries 6 of the 10 misses at the lowest mids (0.915–0.945). One possible rule: when the slate allows, prefer NBA NO legs at 0.965+ over NHL points NO under 0.95. That would be a shadow tie-break (S735-3), not a filter.
- NHL slates still wait for the ~2:30 PM PT goalie and injury report. Every built slip is exactly 16 legs.

### 4.9 Where the pre-bet audit is blind (ticket-leg misses, n = 1,616)

| Miss on a leg that… | Count | Share |
|---|---:|---:|
| strict standing already bans | 1,124 | 70% |
| had game phase unknown | 603 | 37% |
| … of which strict-legal | 228 | 14% |
| had no steam measurement | 842 | 52% |
| had no fill-book mid | 287 | 18% |
| had an invalid book | 58 | 4% |
| **was strict-legal, valid book, phase known** | **211** | **13%** |

The categories overlap. For live tickets the gap that matters is the 228 strict-legal phase-unknown misses (team markets and NFL/NCAAF). The placer must take the start time from the Kalshi event or ESPN, not the tracker (CLA-649: Kalshi's fallback start is 3 h late).

## 5. Fixes, ranked by impact on winning legs

| # | Fix | Type | Evidence | Status |
|---|---|---|---|---|
| F1 | Replace CLA-713's G7 mirror with the strict mirror (tail line floor from the ticker, period NO, NCAAF/MLB total NO, fail closed on an unknown line) | Research-tool correctness (it mirrors existing placer code) | §3 D1/D6; 21 fixtures | Ready for research tooling; no live change needed (the placer already does this) |
| F2 | Keep the `*PROT` YES floor on the **submit mid ≥ 0.955**, and never swap to a tighter rung | Existing rule | §4.2, §4.3 (6 near misses, Dec 25 wave) | In force |
| F3 | **S735-1 prior-copy cap:** a leg with ≥ 5 prior copies on the slate → `S735_1_PRIOR_COPIES` flag, and the builder switches to a different player at the same or a safer rung | Exposure, shadow | §4.5 (−3.0 pp unique, −5.4 pp copies, date t −1.43) | Shadow only |
| F4 | Re-label S713-1: a moved leg is a **veto candidate judged against the last mid**. The REQUOTE remains a safety step and is not counted as a fix | Spec correction | §4.4 | Shadow only |
| F5 | **S735-2 NHL puck-line NO watch:** flag `KXNHLSPREAD` NO with submit mid < 0.85 | Shadow | §4.6 (kappa 1.57, 35 legs, 25 games, z −1.09) | Shadow only; needs the holdout |
| F6 | Post-mortem counts every ticket (4 winners, not 1) and reports unique-leg and copy-weighted numbers side by side | Audit hygiene | §3 D2/D3 | Ready for research tooling |
| F7 | Ticket audit prints kappa-implied EV and `legs_for_100x` per family, so a ladder that relies on 96c anchors for its multiplier is visible before RFQ | Pre-bet audit, shadow | §4.6, §4.7 | Shadow only |
| F8 | **H735-A** (to Maya): below-floor tail-total NO hit +7.8 pp above its mid. Test it as a separate booster class with its own certificate, not by lowering the BP-88 floor | Hypothesis | §4.1 | Not a rule; the standing order holds |
| F9 | S735-3 Dabble tie-break: prefer 0.965+ NBA NO legs over NHL points NO under 0.95 when the slate allows | Shadow | §4.8 | Shadow only |

## 6. Spec and pseudocode

```text
# pre-bet (dry-run shadow; selection_effect = "none")
rows = load candidate legs with submit book (bid, ask, mid) and pool build mid
for leg in rows:
    leg.g7 = strict_g7(leg.ticker + ":" + leg.side)          # BLOCK if set (mirror of placer)
    leg.prot_lt96 = (*PROT YES and leg.mid < 0.955)            # SWAP: different player, same-or-safer rung
    leg.prior_copies = count(tickets already placed this slate carrying leg)   # S735-1
    leg.moved = |round(100*(mid_submit - mid_pool_build))| >= 2               # S735 view of S713-1
    leg.nhl_pl_no = (series == KXNHLSPREAD and side == no and mid < 0.85)     # S735-2
ticket = ticket_audit(legs, stake_dollars=requested, protected_picks=True)
ticket.kappa, ticket.legs_for_100x  -> written to the immutable pre-bet snapshot (never --skip-audit)

# post-mortem (daily, research)
for every settled ticket (including no-fill-row tickets):
    join y per leg; dedupe legs; report hit - mid by g7, r2, prior bucket, moved flag (unique legs, game-clustered)
    report wins vs sum(prod mid) with date-clustered t; list near-miss tickets by fixing rule
```

## 7. Shadow-output schemas

**Leg row** (`cla735.postmortem_leg.v1`):

```json
{"schema":"cla735.postmortem_leg.v1","leg":"KXNBATOTAL-26DEC21SACORL-237:no","ticket":"…","tag":"D21_P87_500A",
 "d":"2026-12-21","ts":"2026-12-21T…","series":"KXNBATOTAL","side":"no","line":236.5,
 "g7":"G7_TAIL_BELOW_FLOOR","r_cla713":"KEPT","r2":"STANDING","p_submit":0.875,"ask":0.88,
 "valid_book":true,"phase_known":false,"steam_c":null,"prior_copies":1,
 "flags":["G7_TAIL_BELOW_FLOOR"],"shadow":{"S735_1":false,"S735_2":false,"moved":null},
 "y":null,"selection_effect":"none","promotion_status":"SHADOW_ONLY"}
```

`y` is filled only in the post-mortem pass.

**Ticket row** (`cla735.ticket_audit.v1`; emitted by `ticket_audit()`):
- `n_legs`, `protected_picks`, `g7{leg: code}`, `flags[]`;
- `p_honest`, `posted_multiplier`, `kappa`, `stake_dollars`, `expected_return_dollars_posted`;
- `action` (`OK` | `WARN` | `BLOCK`), `selection_effect`, `promotion_status`.

**Post-mortem day row** (`cla735.postmortem_day.v1`):
- `d`, `tickets_all`, `tickets_with_mids`, `wins`, `exp_wins`;
- `misses_by_r2{}`, `misses_by_g7{}`, `near_miss_by_rule{}`;
- `unique_legs`, `copies`, `prior5_misses`, `prior5_exp`.

## 8. Promotion criteria (pre-registered; the holdout stays sealed until Blaine signs off)

1. **F1/F6 (tooling correctness).** No promotion test is needed, because they mirror placer code and fix research accounting. They need Blaine's sign-off before any production gate imports them.
2. **S735-1 (prior-copy cap).**
   - Forward on the sealed holdout, legal families only, cap at 5: ≥ 200 unique legs above the cap, ≥ 40 games, ≥ 8 dates.
   - Unique-leg hit − mid ≤ −2 pp with game-clustered |t| ≥ 3.0, and a date-clustered t of the same sign ≥ 2.0.
   - Until then it is an exposure flag, and switching player at the cap costs nothing in probability.
3. **S713-1/S735 moved-leg veto.** Legal families, judged against the **last** mid:
   - ≥ 300 moved legs, ≥ 60 games;
   - gap ≤ −3 pp with |t| ≥ 3.0;
   - a walk-forward Brier gain with date t ≥ 3.0.
4. **S735-2 (NHL puck-line NO).** ≥ 150 legs, ≥ 60 games; hit − mid ≤ −4 pp with |t| ≥ 3.0. If it passes, the action is SWAP and never a tighter rung.
5. **H735-A.** Maya first writes a separate certificate. Then: ≥ 200 legs, ≥ 80 games, gap ≥ +3 pp with |t| ≥ 3.0, and no correlation with other ticket legs above 0.1. Any live use needs Blaine's explicit approval because it changes a standing booster rule.
6. **S735-3 (Dabble tie-break).** ≥ 20 NBA/NHL slates; realised − expected hits per slip improves by ≥ 0.2 with paired t ≥ 3.0. Never a slip with other than 16 legs.
7. **Ledger** (`CLA-735_scripts/multiple_testing_ledger.jsonl`): 99 cells in 17 families. Bonferroni at α 0.05 two-sided needs |z| ≈ 3.48.
   - The largest non-degenerate |z| is 2.07 (moved legs against the last mid).
   - The 3.3–3.7 cells are copy-inflated ticket z values or zero-miss cells.
   - **0 survivors, 0 promotions.**

## 9. What I could not verify

- **No execution of Python.** `cla735_postmortem_audit.py` and its 7 tests are desk-checked against the jq stage and fixtures, not run. The jq stage `g735_strict_g7.jq` is the executed reference (21/21).
- **Protected rule text.** `rules_secondary` "designated as protected" is not in the replay rows, so G7's text check is assumed to pass for every `*PROT` leg.
- **Tail certificate.** `tail_total_boosters.py` vetting (goalies, xG, referees) was not re-run. Strict KEPT tail NO legs passed only the line floor.
- **Dollar columns.** They use the posted product of asks. Real RFQ fills price lower, and fees are excluded.
- **Proxy quotes.** `*PROT` steam and last mid use the standard-twin tracker quote (CLA-303 proxy). Team markets and NFL/NCAAF lack tracker tip times, so their phase stays unknown.
- **Sample.** Strict-legal evidence is almost all Dec 16–26 (154 of 173 KEPT legs). There is no MLB, and NCAAF has 7 ticket-legs.
- **Code state.** Placer line numbers refer to `research/live_snipe/fast_parlay_placer.py` at 1,116 lines, read at about 08:42 AM PT on Dec 28.
