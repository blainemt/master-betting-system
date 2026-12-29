# CLA-713 — Implementation prototype: follow-through on CLA-667 (Live and sharp-market integration: linked GitHub repositories), pass 2

Date: 2026-12-28, about 08:00–08:50 AM PT. Author: Claude (Chief Quant & Pre-Live Auditor). Research, spec and shadow prototype only. I opened no database (no `*.db`, `-wal`, `-shm` or snapshot file), made no network call, sent no order or RFQ, edited no production file, restarted nothing and ran no state-changing git command. Every graded outcome is from a start on or before **Dec 26, 2026**, so the Dec 27+ holdout stays sealed. **0 promotions.**

## Executive summary

1. **New data: CLA-667's gate replayed on the legs we actually placed.** That is 10,772 placed ticket-legs on 273 tickets (Dec 3–26), each with its real placement time and fill book. CLA-667 tested only the tracker universe and hypothetical submit times.
2. **Legs whose price moved 2c or more in the 90 minutes before placement hit 5.8 pp below their submit mid.** That is 80.1% against 85.9% (657 legs, 136 games, game-clustered z −2.33). The gap is negative in both chronological halves. Flat legs ran −0.6 pp. The direction does not matter: up-moves ran −4.5 pp and down-moves −6.1 to −15.8 pp.
   - So the submit mid is *not* calibrated right after a move, which sharpens CLA-667's "steam is a re-quote trigger".
   - Caveats: the walk-forward offset is t −1.35, and almost all of the effect sits in families that are already banned (player NO ceilings −5.3 pp, unprotected YES props −27 pp). Moved `*PROT` YES legs ran −0.3 pp.
   - Shadow **S713-1**: a moved leg is re-quoted until two tight quotes settle within 1c. It is never a boost.
3. **The PROT 96c floor on the mid holds on real fills.** `*PROT` YES legs with submit mid ≥ 0.955 hit 134 of 134. At 0.90–0.955 they ran −4.7 pp (643 legs), and below 0.90 −2.8 pp. Every legal pregame leg the v2 gate kept (23) hit.
4. **Ticket attribution.** Under v2 the legs the gate keeps are calibrated: 410 unique legs, +1.4 pp against the mid. Legs that fail the floor ran −3.4 pp (z −1.8). But the gate would have removed most historical legs, and only 64 of 273 tickets keep 3 or more legs. Old tickets were built mostly from now-banned families, so this cannot be called a "rescue" rate.
5. **Leg reuse.** A leg placed on 6–15 tickets ran −3.0 pp (z −1.1), against +0.7 pp for a leg used once. Weighted by tickets, that is 310 misses against 238 expected. This is shadow **S713-2**, an exposure cap. It is partly look-ahead.
6. **S667-1 (NBA Kalshi drift × DraftKings move) is weakened.** It ran +7.8 pp in the first half of the window and −1.8 pp in the second.
7. **The tight mid is the probability in every leg family.** Family walk-forward offsets are all null (|t| ≤ 1.86, 8 families). Tracker quote age does not degrade calibration either, even past 180 min, so G3's age rule is a safety re-quote, not an edge.
8. **Dabble 16 built by the module.** On 11 NBA+NHL slates with at most 2 legs per game, slips hit 15.45 against 15.48 expected. Every build is exactly 16 legs or `NOT_BUILDABLE`.
9. **Deliverables:**
   - the module `cla713_live_gate_v2.py` (leg, ticket and Dabble functions; 22 passing tests);
   - three shadow schemas;
   - replays;
   - a 221-cell ledger;
   - promotion criteria.
10. **Standing rules hold:**
    - Protected Picks on every ticket, with `*PROT` on every YES prop;
    - NCAAB blocked;
    - switch player at a cap;
    - Dabble slips of exactly 16 legs.

---

## 1. Scope, lineage, what is new

- **Builds on** CLA-667 (`reports/cla-667_live_and_sharp_market_integration_linked_github_repositories.md`):
  - gates G1–G7;
  - the steam leak measurement;
  - S667-1 (two-source consensus);
  - S667-2 (Dabble re-pick).

  No earlier follow-through on CLA-667 exists. `grep -l CLA-667 reports/*.md` finds only CLA-667 itself.
- **Not repeated:** the tracker look-ahead inflation (CLA-667 §4.2), the sport × band calibration (§4.6) and the per-sport steam walk-forward (§4.3).
- **New in this pass:**

| # | Test | Data | Why it matters for winning legs |
|---|---|---|---|
| A | v2 gate on **placed** legs with real placement times | `CLA-453_scripts/legs453.jsonl` + tracker quotes | Pre-bet audit: did gate-flagged legs actually miss more than their submit price said? |
| A′ | Honest 90-min pre-placement steam | fill book vs tracker tight mid at placement − 90 min | Whether "re-check at the current mid" is enough |
| B | Ticket attribution and leg reuse | 273 tickets | Combo efficiency, exposure caps |
| C | S667-1 by quote lead and by chronological half | NBA legs × DraftKings move | Is the consensus lead look-ahead? |
| D | Calibration and walk-forward by **leg family** | 24,761 tracker legs | Which families the builders can price at mid |
| E | Quote age at a T−60 submit | tracker | The evidence for the G3 age threshold (CLA-667 could only unit-test it) |
| F | Dabble 16 with at most 2 legs per game | NBA+NHL tracker legs | More slates than CLA-667's 4; same-game pair misses |

Scope: NBA, NHL and NCAAB appear in the tracker. NBA, NHL, NFL, NCAAF and NCAAB appear on placed tickets. MLB is out of season. There are no soccer, tennis or UFC rows.

## 2. Data and method

- **Inputs** (derived JSONL only):
  - `CLA-638_scripts/q_slim.jsonl`: tracker quotes. Starts on or after Dec 27 are dropped on load.
  - `CLA-667_scripts/legs667.jsonl`: graded tracker legs.
  - `CLA-638_scripts/dk_join.jsonl`: the DraftKings open→close direction.
  - `CLA-453_scripts/legs453.jsonl`: placed ticket-legs with the fill-time ask/bid (`a`, `b`), class `cls`, ticket id, placement `ts` and result `y`.
- **Clock.** Tracker strings, and placement `ts` values ending `-08:00`, ` PT` or with no suffix, are all Pacific local time and parsed on one clock. 181 ticket-legs lack a usable `ts` and are dropped, leaving 10,772.
- **Tracker join for `*PROT`.** The tracker has no `*PROT` series. Following CLA-303 ("PROT mid = standard mid"), a `*PROT` ticker is mapped to its standard twin (`KXNBAREBPROT-…` → `KXNBAREB-…`) for steam, news and tip time, and the proxy is flagged `tracker_proxy`.
  - 4,030 ticket-legs have no tracker quote. These are NFL, NCAAF, NBA game/total/spread and NHL non-points markets.
  - With no tip time, their phase is `G4_PHASE_UNKNOWN`. Production blocks that; the research attribution in §4.4 also shows a variant that treats it as not evaluated.
- **Definitions** (exact; all are in `cla713_followthrough_tests.py`):
  - `mid_submit` (= `p_use`) is the fill-book mid `(a+b)/2`.
  - A **valid book** means bid ≥ 0.30 and width ≤ 8c. Mids from empty books are not probabilities: the "OVER_8_OR_EMPTY" cell shows a nonsense +23.7 pp gap.
  - `mid_screen` is the last tracker tight quote (bid ≥ 0.30, width ≤ 5c) at or before placement − 90 min.
  - `steam_c = round(100·(mid_submit − mid_screen))`. It is honest, because both numbers are known at submit. `steam_trk_c` is the tracker-only twin.
  - Classes: DN4 (≤ −4), DN2_3, FLAT (|c| < 2), UP2 (≥ +2), and MOVED for |c| ≥ 2.
  - `lead_min = tip − placement`; IN_PLAY when it is ≤ 0. News means the tracker injury label at the screen differs from the label at placement.
- **Unique-wave legs.** For leg-level statistics, one row is kept per (leg, placement minute): 8,799 legs, of which 8,394 have valid books. This stops the same leg on ten tickets of one wave counting ten times.
- **Statistics:**
  - hit rate, mean price and gap, in pp;
  - z clustered by game;
  - Brier;
  - chronological halves h1 (Dec 3–15) and h2 (Dec 16–26);
  - a walk-forward shrunk offset Σ(y − p)/(n + 200) from earlier dates only, scored as the Brier change with t over dates.

## 3. Verified code facts used by v2

Each fact was re-read at about 08:20 AM PT on Dec 28 (`fast_parlay_placer.py`, 1,116 lines).

| Fact | Where | Used in v2 |
|---|---|---|
| Standing-rule function: YES must be moneyline/team total or `*PROT` with "designated as protected"; YES on spread or game-total is unsupported; non-team NO is blocked; game-total NO must pass `extreme_tail_problem` | `research/live_snipe/fast_parlay_placer.py:342-382` | `standing_flags()` mirrors it (G7) |
| Series sets, `PROTECTED_RULE_TEXT`, excluded sport tokens (NCAAB, soccer, tennis, UFC…) | `fast_parlay_placer.py:62-75` | `sport_of`, `leg_family` |
| Tail-total NO floors NHL 9.5, NBA 255.5, NFL 58.5; fails closed if the line is unknown | `fast_parlay_placer.py:77, 224-238` | `TAIL_TOTAL_MIN_LINE`, needs `tail_cert=True` |
| The price check is on the **ask** only (`min_price <= ask <= max_price`), plus width; no mid, no phase | `fast_parlay_placer.py:377-381` | v2 checks the floor on the submit mid and recomputes phase |
| `posted_multiplier` = Π 1/ask | `fast_parlay_placer.py:245-252` | `ticket_gate().posted_multiplier` |

## 4. Results

### 4.1 Pre-placement steam on placed legs (valid books, unique-wave)

`steam_c`: fill-book submit mid vs tracker screen mid 90 min earlier.

| Class | Legs | Games | Hit | Submit mid | Gap (pp) | z | h1 gap | h2 gap | Brier |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| UP2 | 401 | 97 | 83.3% | 87.8 | −4.49 | −1.35 | −5.5 | −4.1 | 0.134 |
| FLAT | 4,155 | 276 | 85.6% | 86.2 | −0.59 | −0.50 | −1.6 | +0.2 | 0.118 |
| DN2_3 | 207 | 73 | 77.3% | 83.4 | −6.11 | −1.39 | −6.7 | −5.8 | 0.163 |
| DN4 | 49 | 19 | 65.3% | 81.1 | −15.76 | −1.51 | −26.9 | −14.2 | 0.219 |
| No screen quote | 3,582 | 173 | 86.3% | 87.0 | −0.72 | −0.59 | −0.7 | −0.7 | 0.113 |
| **MOVED (|c| ≥ 2)** | **657** | **136** | **80.1%** | **85.9** | **−5.84** | **−2.33** | neg | neg | 0.150 |

- **Tracker-only twin** (`steam_trk_c`): UP2 −11.2 pp (168 legs, z −2.04), DN2_3 −2.1, DN4 −9.8 (10 legs), FLAT −0.9.
- **Walk-forward.** A shrunk MOVED offset learned from earlier dates and applied to the next date reduced Brier by 0.0035 per leg over 13 test dates, at t 1.35. That is right-signed and not significant.
- **"Crossing the floor" selection** (an up-move that lifted the leg from below 85c into the band) does not explain it. Crossers ran −2.0 pp (107 legs) and non-crossers −5.4 pp (294).
- **By family** (MOVED only):

  | Family | Gap | Legs |
  |---|---:|---:|
  | Unprotected YES props (banned) | −27.5 pp | 64 |
  | Player NO ceilings (banned) | −5.3 pp | 313 |
  | Alt-spread NO | −2.4 pp | 39 |
  | Tail-total NO | −37.8 pp | 12 (8 games) |
  | Total-floor YES | +2.2 pp | 52 |
  | **`*PROT` YES** | **−0.3 pp** | **168** |

- **By sport:** NBA −6.2 pp (518 legs, z −2.1), NCAAB −3.4 pp, NHL −8.6 pp (27 legs).

**Reading.** CLA-667 found that tracker legs that moved after the screen were about calibrated to the *current* mid (−2.7 pp, z −1.7). On the legs the placer actually chose, a move in the last 90 minutes leaves the submit mid about 6 pp too high, whichever way the price moved. A plausible mechanism (a hypothesis, not tested) is a book still finding its level: the placer buys the first print after news. That matches CLA-645 ("news = re-quote trigger") and CLA-640 ("unabsorbed steam ≥ 4c → block").

Today's legal families carry only a small part of this. On `*PROT` YES it is nil, so the **impact on live tickets is modest**. The rule is cheap: a moved leg waits for two tight quotes within 1c before it counts. This is **S713-1**.

### 4.2 `*PROT` YES by submit mid (valid books)

| Submit mid | Legs | Games | Hit | Mid | Gap | z |
|---|---:|---:|---:|---:|---:|---:|
| < 0.90 | 1,062 | 42 | 82.1% | 84.9 | −2.79 | −1.39 |
| 0.90–0.955 | 643 | 41 | 87.3% | 92.0 | −4.71 | −1.74 |
| **≥ 0.955** | **134** | **18** | **100%** | **96.6** | **+3.38** | (degenerate) |
| of which pregame | 26 | 9 | 100% | 96.4 | +3.6 | |

- The 96c floor on the **mid** is supported on real fills. This agrees with CLA-296 ("*PROT under 96c −6 pp") and CLA-701.
- All `*PROT` placements are in h2 (Dec 16–26), so there is no h1 replication.
- 108 of the 134 legs at ≥ 0.955 were placed in-play or with unknown phase. Pregame alone is only 26 legs.

### 4.3 Gate actions on today's legal families, pregame, non-NCAAB

The v2 gate was run with `floor=0.80` (raised to 0.96 for `*PROT`) and `apply_standing=False`, then filtered to `PROT_FLOOR_YES`, `MONEYLINE_YES`, `ALT_SPREAD_NO` and `TAIL_TOTAL_NO` with a known pregame lead.

| v2 action | Legs | Games | Hit | p_use | Gap |
|---|---:|---:|---:|---:|---:|
| OK | 16 | 6 | 100% | 96.6 | +3.4 |
| REQUOTE | 7 | 3 | 100% | 96.4 | +3.6 |
| SWAP (floor fail at mid) | 1,255 | 32 | 85.1% | 87.6 | −2.5 |
| BLOCK | 51 | 14 | 78.4% | 83.1 | −4.7 |

Only `*PROT` legs reach this filter: the other legal families have no tracker tip time, so their phase is unknown. Swapped legs missed more than their mid said, and kept legs hit. The sample is small, but it points the right way.

### 4.4 Ticket attribution (combo efficiency and the pre-bet audit)

- **Tickets.** 223 of the 273 tickets have a valid mid on every leg. They won **1**, against **4.66 expected** from the product of fill mids (z −1.97), with a mean of 40.5 legs per ticket. This agrees with CLA-295 ("tickets miss more than their asks imply").
- **By removal reason.** Unique-wave legs with valid books. Phase unknown is not evaluated here; production blocks it.

| First removal reason (v2) | Legs | Games | Hit | Mid | Gap | z |
|---|---:|---:|---:|---:|---:|---:|
| STANDING (banned family or NCAAB) | 6,131 | 330 | 85.6% | 86.2 | −0.59 | −0.58 |
| IN_PLAY at placement | 137 | 9 | 88.3% | 88.8 | −0.48 | −0.11 |
| FLOOR (submit mid < floor; mostly `*PROT` < 96c) | 1,716 | 63 | 83.6% | 87.0 | **−3.38** | −1.81 |
| **KEPT** | **410** | **73** | **90.2%** | **88.8** | **+1.41** | 0.56 |

- **Ticket-weighted counts** (duplicates included):
  - STANDING legs: 1,104 misses against 998 expected at the mid (+10.6%).
  - FLOOR: 293 against 233 (+26%).
  - KEPT: 42 against 47.

  On unique legs, STANDING is close to calibrated (−0.6 pp). The ticket-weighted excess therefore comes from heavily reused legs that missed; §4.5 follows this up.
- **Not a rescue rate.** 242 of 273 tickets had every miss on a leg that v2 removes. But v2 removes nearly every leg of those old tickets: the median is 0 kept legs, and only 64 tickets keep 3 or more. So 242 is not a rescue rate. The honest statement is narrower: **the legs v2 keeps are calibrated, and the legs it swaps for the floor are not.**
- **Combo multiplier efficiency.** `ticket_gate()` reports `p_honest` (Π submit mids), `p_screen` and `screen_overstatement`.
  - Across tickets, overstatement has a median of 1.00, a 90th percentile of 1.11 and a 99th of 3.28 (the 99th is driven by empty-book mids).
  - **Example.** A $2.50 ticket at 100x with an honest win chance of 1.0% returns $2.50 in expectation. Replace one 0.86 leg with a MOVED leg whose true chance is 0.80 (−5.8 pp, §4.1). The expectation drops to $2.50 × 0.80/0.86 ≈ **$2.33**, while the screen still shows $2.50.

### 4.5 Leg reuse across tickets (valid books, one row per unique leg)

| Tickets carrying the leg | Legs | Games | Gap vs mid | z | h1 / h2 gap | Ticket-legs | Misses (weighted) | Expected |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| 1 | 2,763 | 298 | +0.7 | 1.03 | −0.1 / +1.2 | 2,763 | 365 | 386 |
| 2–5 | 1,469 | 200 | −0.8 | −0.70 | −1.3 / −0.6 | 4,140 | 596 | 557 |
| 6–15 | 237 | 49 | **−3.0** | −1.13 | −2.5 / −3.5 | 1,840 | 310 | 238 |

The gap falls steadily with reuse, and the sign is the same in both halves. The reuse count was taken over all tickets, including later waves, so it is partly look-ahead. A per-wave count is known at build time and should replace it in the forward test. This is shadow **S713-2**: a reuse cap of at most 5 tickets per leg per slate. It agrees with CLA-293's "wave dup exposure" and is an exposure rule, not a probability.

### 4.6 S667-1 look-ahead decay (NBA, tight last mid 0.85–0.97)

`BOTH_FOR` means the Kalshi mid rose ≥ 2c from T−3h to the last quote **and** the DraftKings total moved toward the leg.

| Cell | Legs | Games | Hit | Mid | Gap | z |
|---|---:|---:|---:|---:|---:|---:|
| BOTH_FOR, all | 91 | 25 | 93.4% | 89.3 | +4.08 | 1.45 |
| BOTH_FOR, h1 (Dec 3–15) | 56 | 15 | 96.4% | 88.7 | +7.77 | 2.30 |
| BOTH_FOR, **h2 (Dec 16–26)** | 35 | 10 | 88.6% | 90.4 | **−1.83** | −0.37 |
| BOTH_FOR, last-quote lead ≤ 30 min | 59 | 9 | 96.6% | 90.1 | +6.47 | 2.32 |
| BOTH_FOR, lead 30–120 min | 32 | 18 | 87.5% | 87.8 | −0.33 | −0.06 |
| Everything else | 3,520 | 65 | 91.0% | 90.4 | +0.62 | 1.48 |

- The cell is smaller than CLA-667's 137 legs because here it uses the `legs667` drift `s_L` and the band on the last mid.
- The short-lead bucket, where the DraftKings-close look-ahead is smallest, holds the effect. But that bucket is only 9 games, and the second half reverses.
- **Verdict:** S667-1 is weakened. Keep only the pre-registered as-of version (CLA-667 §8), and close the family if the holdout looks like h2.

### 4.7 Leg-family calibration at the tight last mid (tracker, Dec 3–26)

Families with n ≥ 40 per band:

| Family | 85–90 gap | 90–93 | 93–96 | 96–99 | Walk-forward Brier change/leg (t) |
|---|---|---|---|---|---|
| NBA prop YES (standard twin of `*PROT`) | +1.5 (855) | −1.1 (452) | −1.1 (174) | +1.3 (49) | +0.00013 (0.45) |
| NBA prop NO | +1.1 (1,486) | +0.6 (1,024) | −0.1 (673) | −1.2 (377) | +0.000004 (−0.23) |
| NHL points NO | +0.8 (497) | +1.1 (337) | −0.3 (113) | — | +0.00026 (1.86) |
| NCAAB spread NO | −1.3 (602) | −0.5 (550) | −0.8 (624) | +1.1 (1,189) | +0.00002 (−0.41) |
| NCAAB total NO | +0.7 (593) | +0.2 (490) | +1.2 (183) | −4.3 (182, z −1.4) | +0.00021 (1.75) |
| NCAAB total YES | −2.5 (526) | 0.0 (579) | −2.1 (220) | +2.2 (107) | −0.00007 (0.32) |

- A positive Brier change means the offset made things *worse*, so no family offset helps. **The builders should price every family at the tight mid.**
- `NCAAB_GAME_YES` 96–99 (88 of 88 hit, z 8.9) is a degenerate cluster artefact: one leg per game and zero misses.
- NCAAB stays off live tickets in any case.

### 4.8 Quote age (G3 evidence)

Take the last tight tracker quote at or before a T−60-min submit, mid 0.85–0.99.

| Sport | Age ≤15 | 15–30 | 30–60 | 60–180 | >180 min |
|---|---|---|---|---|---|
| NBA+NHL gap (n) | +5.7 (33) | −0.2 (871) | +1.0 (2,008) | +0.4 (1,673) | +1.0 (1,480) |
| NCAAB gap (n) | +4.2 (16) | −2.1 (596) | −0.9 (2,372) | +0.8 (1,981) | +0.5 (1,487) |

An old tracker mid is still calibrated, because an old quote usually means nothing traded. G3's 30-min rule stays as a cheap **REQUOTE** (fetch the book again), not a block, and it carries no probability adjustment. Tracker age is not market staleness, so the production `quote_age_min` must come from the submit-time orderbook fetch.

### 4.9 Dabble 16 (NBA+NHL only)

| Build | Slates | Static (T−3h) hits | Gate (placement) hits | Expected (gate) | Paired t | Perfect 16/16 (static → gate) |
|---|---:|---:|---:|---:|---:|---:|
| 1 leg per game | 4 | 14.75 | 15.50 | 15.36 | 1.57 | 1 → 3 |
| ≤ 2 legs per game, distinct players | 11 | 15.00 | 15.27 | 15.32 | 0.90 | 4 → 3 |
| **v2 module `dabble16()`**, ≤ 2/game | 11 | — | **15.45** | 15.48 | — | 6 of 11 |
| v2 module, 1/game | 4 | — | 15.00 | 15.43 | — | 1 of 4 |

- The 2-per-game slips had 73 same-game pairs: 0 with both legs missing and 7 with one missing. Under independence about 0.2 double misses would be expected, so there is no sign of clustering, and also no power to detect it.
- Allowing 2 legs per game nearly triples the number of buildable NBA+NHL slates (4 → 11), and those slips are calibrated.
- This is shadow **S713-3**: cap 2 per game with distinct players. CLA-642's team clustering still argues for cap 1 when the slate allows it.
- NHL slates wait for the ~2:30 PM PT goalie and injury reports. Every built slip has exactly 16 legs (`shadow_cla713_dabble16_replay.jsonl` has only 0- or 16-leg rows).

## 5. Gate v2 spec (changes from CLA-667 v1)

Evaluation is per leg at `t_submit`. `p_use` is the tight submit mid; nothing raises it. Action precedence: BLOCK > SWAP > REQUOTE > OK. A NOT_EVALUATED gate is listed in `flags` and never counts as a pass.

| Gate | v1 (CLA-667) | **v2 (CLA-713)** | Evidence |
|---|---|---|---|
| G2 steam | flag at ≥ 2c; flag only at ≤ −4c | `|steam_c| ≥ 2` → re-check the floor at the submit mid. `steam_c ≤ −4` and not settled → **REQUOTE**. **S713-1 shadow:** any `|steam_c| ≥ 2` within 90 min → `S713_1_moved` (would-be REQUOTE until settled) | §4.1 |
| G3 book | stale > 30 min → REQUOTE | Unchanged, plus: no two-sided book, bid < 0.30, or width > 8c → BLOCK. Mid ≥ 0.955 and width > 4c → REQUOTE (CLA-701). Width 5–8c → price at mid. Age `None` → `G3_QUOTE_AGE_NOT_EVALUATED` | §4.8, CLA-701 |
| Floor | p < floor → SWAP | Unchanged; the floor is checked on the **submit mid**. `*PROT` YES floor is 0.96. SWAP means another player or leg, never a tighter rung | §4.2, §4.3 |
| G5 news | label change → REQUOTE | Unchanged, plus the leg's own player Out/Doubtful/Suspended/Inactive → BLOCK | CLA-654 |
| G7 standing | `*PROT`, NCAAB | Full mirror of `standing_rule_problems`: YES props non-`*PROT` → BLOCK; not designated protected → BLOCK; player/ML NO → BLOCK; YES spread/game-total → BLOCK; tail NO needs line ≥ floor and `tail_cert` → else BLOCK; excluded/unknown sport → BLOCK | §3 |
| Ticket | — | Protected Picks off → BLOCK; duplicate leg → BLOCK; same player twice → SWAP (CLA-282 −3.8 pp); per-game cap → SWAP; `p_honest`, `screen_overstatement`, `expected_return_dollars` | §4.4 |
| Exposure | — | **S713-2 shadow:** per-slate reuse count per leg; > 5 tickets → `S713_2_reuse_cap` flag | §4.5 |
| Dabble | re-pick at placement | `dabble16()`: OK legs only, rank by `p_use`, one leg per player, ≤ `max_per_game`, exactly 16 or `NOT_BUILDABLE` | §4.9 |

The S713-1 and S713-2 fields are listed in the schema (§6) but are not computed inside `leg_gate()` (they need the 90-min window and a slate-level counter). The caller writes them into `shadow`; the replay computed them in `cla713_pass3.py` and the §4.5 jq pass.

### 5.1 Pseudocode for the three consumers

```text
# Parlay builder (fast_parlay_placer, dry-run shadow only)
for leg in candidates:
    row = leg_gate(leg_book_at_submit, floor=requested_floor, now_minus_tip_min=from ESPN/Kalshi event start,
                   quote_age_min=age of the orderbook fetch, mid_screen=pool build mid,
                   inj_screen/inj_submit, own_status, tail_cert=(extreme_tail_problem(leg) is None), line,
                   protected_rule_text=("designated as protected" in rules_secondary))
    row.shadow.S713_1_moved = abs(row.steam_c) >= 2 and screen within 90 min
    if row.action == "SWAP": pick a different player/leg at a rung that is not at its cap (never a tighter rung)
    if row.action == "REQUOTE": refetch after >= 10 min; re-run leg_gate with steam_settled=(2 tight quotes within 1c)
ticket = ticket_gate(rows, stake_dollars=requested_stake, protected_picks=True, max_legs_per_game=cap)
write rows + ticket into the immutable pre-bet snapshot (never --skip-audit); shadow only, no selection change

# Dabble 16 builder
rows = [leg_gate(..., apply_standing=False) for each Dabble candidate]   # Kalshi placer rules do not apply
slip = dabble16(rows, max_per_game=1, min_p=requested_floor) ; if NOT_BUILDABLE: retry max_per_game=2 (S713-3 shadow)
never emit a slip whose n_legs != 16; on NHL slates run after the ~2:30 PM PT goalie report

# Pre-bet audit / post-mortem
audit: BLOCK on any leg action BLOCK or ticket action BLOCK; WARN on SWAP/REQUOTE left unresolved
post-mortem: join graded y to each leg row; report hit - p_use by action and flag, game-clustered; ticket wins vs sum p_honest
```

## 6. Shadow-output schemas

**Leg row** (`cla713.live_gate_leg.v2`; every key is emitted by `leg_gate()`):

```json
{"schema":"cla713.live_gate_leg.v2","leg":"KXNBAREBPROT-26DEC21CHIMIA-MIAGANTETOKOUNMPO7-8:yes",
 "ticker":"…","side":"yes","sport":"nba","series":"KXNBAREBPROT","family":"PROT_FLOOR_YES",
 "game":"26DEC21CHIMIA","entity":"MIAGANTETOKOUNMPO7","rung":"8","floor_used":0.96,
 "ask":0.98,"bid":0.96,"width":0.02,"mid_screen":0.97,"mid_submit":0.97,"p_use":0.97,"steam_c":0,
 "quote_age_min":3,"now_minus_tip_min":-120,
 "flags":["G1_SHARP_AGE_UNVERIFIED"],"gates_evaluated":["G7","G4","G3","G2","G5"],
 "action":"OK|REQUOTE|SWAP|BLOCK",
 "shadow":{"S667_1_both_for":false,"S667_1_input_asof":false,"S713_1_moved":false,"S713_2_reuse_count":1},
 "selection_effect":"none","promotion_status":"SHADOW_ONLY"}
```

**Ticket row** (`cla713.live_gate_ticket.v2`):
- `label`, `n_legs`, `protected_picks`, `legs[]`;
- `leg_actions{OK,REQUOTE,SWAP,BLOCK}`;
- `p_honest`, `p_screen`, `screen_overstatement`;
- `posted_multiplier`, `multiplier_used`, `stake_dollars`, `expected_return_dollars`;
- `flags[]`, `action`, `selection_effect`, `promotion_status`.

**Dabble row** (`cla713.dabble16.v2`):
- `status` (`BUILT`|`NOT_BUILDABLE`), `n_legs` (16 or 0), `legs[]`, `max_per_game`;
- `expected_hits`, `p_all16_indep`, `note`, `promotion_status`.

**Replay rows** add `y`, `d`, `ticket`, `tag`, `cls`, `lead_min`, `tracker_proxy`, `steam_trk_c` and `trk_age_min` (in `shadow_cla713_placed_legs.jsonl`).

## 7. Prototype files and tests

All files are in `research/claude_architect/reports/CLA-713_scripts/`; see the README. Everything was executed with `python3 -I`.

- **`cla713_live_gate_v2.py`** is the module.
- **`test_cla713_gate_v2.py`** has 22 tests, all passing:
  - the `*PROT` floor is checked on the mid, not the ask;
  - non-`*PROT` YES props, player NO and "not designated protected" are blocked;
  - NCAAB is blocked;
  - tail NO needs both the certificate and the floor line;
  - in-play and unknown phase are blocked;
  - steam against an unsettled price gives REQUOTE, and OK once settled;
  - a wide 96c+ book gives REQUOTE;
  - a book wider than 8c and an empty book are blocked;
  - stale quotes are re-quoted, and a missing age is flagged as not evaluated;
  - news gives REQUOTE, and own-player Out gives BLOCK;
  - consensus stays shadow-only;
  - families and excluded sports are classified correctly;
  - tickets enforce Protected Picks, swap a same-player stack, return honest p and dollars, and report screen overstatement;
  - Dabble builds exactly 16, never 15, keeps one leg per game and excludes NCAAB.
- **Replays:**
  - `shadow_cla713_placed_legs.jsonl` (10,772 rows);
  - `shadow_cla713_tickets.jsonl` (273);
  - `shadow_cla713_dabble16_replay.jsonl` (36 build attempts, 15 built).

## 8. Promotion criteria (pre-registered; the holdout stays sealed until Blaine signs off)

1. **S713-1 (moved-leg REQUOTE-until-settled):**
   - *As a safety re-quote* (which only delays a leg), it needs Blaine's approval and a dry-run fixture audit with zero false BLOCKs. It does not need t ≥ 3, the same rule CLA-667 §8.3 applies to G1–G5.
   - *As a hard veto*, on the sealed holdout restricted to legal live families (`*PROT` YES ≥ 96c, moneyline YES, alt-spread NO, certified tail NO; no NCAAB), it needs:
     - ≥ 300 moved legs, ≥ 60 games, ≥ 8 dates;
     - hit − submit mid ≤ −3 pp with game-clustered |t| ≥ 3.0;
     - a walk-forward Brier gain with date t ≥ 3.0.
2. **S713-2 (reuse cap):** recompute reuse **per wave at build time**. Forward, legs above the cap must run ≥ 2 pp below the mid with t ≥ 3.0 on ≥ 200 unique legs. Until then it is an exposure flag only (like CLA-701's G8).
3. **S713-3 (Dabble cap 2 per game):** ≥ 20 NBA/NHL slates. Expected minus realised hits must be within ±0.3 per slate. The same-game double-miss rate must be ≤ 2× its independence value. No slip may ever be away from 16 legs.
4. **S667-1:** as in CLA-667 §8.1, with an as-of DraftKings input. Because the h2 cell was negative, a forward gap below 0 on the first 150 legs closes the family.
5. **Ledger** (`multiple_testing_ledger.jsonl`): 221 cells in 9 families. Bonferroni at α 0.05 needs |z| ≈ 3.7.
   - The largest non-degenerate |z| is 3.66, `ALT_SPREAD_NO` h1. It reverses to −5.0 pp in h2.
   - The degenerate zero-miss cells (`*PROT` ≥ 0.955 and `NCAAB_GAME_YES` 96–99) are not evidence.
   - **0 survivors, 0 promotions.**

## 9. What I could not verify

- **No true sharp-book timestamps.** The DraftKings direction is open→close from ESPN summaries (look-ahead). The Odds API 5-minute feed is not in these extracts, so G1 stays `AGE_UNVERIFIED`.
- **No tip time for 4,030 placed ticket-legs** (NFL, NCAAF, team markets and NHL non-points markets are absent from the tracker), so their phase and steam are not evaluated. The legal-family tables are therefore mostly `*PROT` YES.
- **`*PROT` steam and news use the standard twin's tracker quotes** (CLA-303 proxy). The fill-book mid is the real `*PROT` book.
- **Tail certificate.** The tail-total certificate (`tail_total_boosters.py`) was not re-run. The attribution grants it to every old tail NO, which favours old tickets.
- **Execution.** Placement `ts` is the ticket log time, not the exchange fill time. Fill books are from `fill_legs`, but 1,347 ticket-legs had no fill row (`NO_FILL_ROW`) and were excluded wherever a mid was needed.
- **Sports covered.** There are no MLB rows (off-season), and NFL/NCAAF appear only on placed tickets, without tracker quotes.
- **Tooling.** `sed -i` was refused in this session, so edits used the editor tool. Nothing outside `CLA-713_scripts/` and this report was written.
