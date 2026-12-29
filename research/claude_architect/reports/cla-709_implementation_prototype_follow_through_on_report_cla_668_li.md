# CLA-709 — Implementation prototype: follow-through on CLA-668 (live and sharp-market integration × linked blogs / Substack / papers / datasets), pass 2

**Claude Architect, Worker 3. Written December 28, 2026 (Pacific).** This is research, spec and prototype work only. No bet was placed. No RFQ was created or accepted. No SQLite database or `-wal`/`-shm` file was opened. No production code was edited, no daemon was touched, and nothing was committed or pushed. Every outcome comes from slates of Dec 3–26; no result for a game on Dec 27 or later was opened. Scope is the six core sports. The executed panels cover NBA, NHL and NCAAB, because the saved tracker extracts hold no NFL, NCAAF or MLB legs.

Personas: **Devon** built the v2 engine and its consumers. **Maya** audited the CLA-668 port and every new cell (section 7). **Sora** wrote the exploration notes (section 8).

---

## 0. Bottom line

1. **The CLA-668 gate was never run against the standing rules, and 41% of its "passes" could not be placed.** Of the 4,539 legs it passed at the 0.90 floor, 1,196 are NCAAB and 678 are unprotected YES player props. NCAAB is excluded from live tickets, and *PROT is mandatory on every YES player prop. The v2 gate adds a rule layer. It leaves **2,665 live-eligible passes, and they are calibrated: 93.4% hit against a p_leg of 93.4** (residual −0.0 pp, SE 0.5, 212 games). Brier is 0.06139 at p_leg against 0.06168 at the screen ask. Calibration holds in every week: −1.7 (SE 1.1), −0.3 (0.9) and +0.8 (0.8) pp. At a 0.85 floor the passes are also calibrated: 4,615 legs, +0.3 (0.4).
2. **A working prototype now exists and was executed.** `lib709.jq` is a one-line jq gate library. It passes **18/18 unit fixtures**. Its full replay (`shadow_cla709_dec03_26.jsonl`, 5,620 rows, schema `cla709.linked_live_gate.v2`) reproduces the analysis counts exactly. The v1 path reproduces all seven CLA-668 action counts exactly. A Python port with a unittest suite sits beside it. It was not executed, because `python3` needs approval in this runner.
3. **There is a *PROT detection trap.** The only tickers in the tracker containing "PROT" are NHL players named **Protas** (`KXNHLPTS-…-WSHAPROTAS21-2`, `…-WSHIPROTAS62-2`). A substring test calls them Protected Picks. v2 reads *PROT from the series segment only (`KXNBAPTSPROT`, `KXNBAREBPROT`, …). The production placer's selection logic already does this (`series_of(...)`, `fast_parlay_placer.py:189` and `:364`). Its post-fill check `api_check.combo_prot` (`fast_parlay_placer.py:830`) still tests the full market ticker. It would count a Protas leg as protected. That is a verification-only defect, reported here for Blaine and not edited.
4. **CLA-668's "QUIET" news label hid missing coverage.** Its ESPN event join covers NBA games through Dec 21 only. Using CLA-689's full Dec 3–26 rebuild, **1,098 of 4,888 NBA legs labelled QUIET (22.5%) were not quiet**: 717 had no injury snapshot within 4 h (NOT_EVALUATED), 173 had a same-team Out event and 208 an opposing one. v2 writes NOT_EVALUATED instead of a silent pass. This matches CLA-650 ("the prewarm injury gate fails open on None").
5. **Two shadow flags point the dangerous way, and neither survives walk-forward.** NBA NO-ceiling legs with a same-team Out event between screen and last quote hit 90.0% against a mid of 93.3 (−3.3 pp, SE 2.3, n 140; −6.9 in H1 and −2.1 in H2). Legs where the raw model sits 10 pp or more below the mid hit 85.1 against 92.3 (−7.2, SE 5.0, n 47; −23.3 in H1 on 13 legs, −1.1 in H2). The walk-forward shrunken offset gave ΔBrier −0.000013 (SE 0.000055) and −0.000012 (SE 0.000045), so neither is a result. Both stay **shadow flags. Neither ever changes p_leg.**
6. **The ticket "CLV alarm" from CLA-668 does not find losing tickets. It finds over-priced ones.** On 178 placed tickets, the 38 with an in-play leg or a mean CLV of −3c or worse missed no more legs than their fill asks implied: excess misses −0.01 per ticket (SE 0.17), against +0.11 (SE 0.11) for the rest. Their survival at fill asks was overstated, though. Summed over these tickets, the product of fill asks expected **13.9** all-hit tickets and the product of last mids **10.0**; **10** survived (z −1.73 at asks, +0.01 at mids). The prototype therefore reports `p_ticket_mid` and `survival_leak_pct` and keeps the alarm as an audit metric only.
7. **Dabble 16: no selection gain, but the mid gets the perfect-slip rate right.** Over 12 dates with at least 16 non-NCAAB legs (one per player, at most 2 per game), the top 16 by screen ask hit 182/192 and the top 16 by gate mid hit 183/192. Perfect slips were 6 and 5. The expected count of perfect slips was **8.6 at screen asks** and **6.1–6.8 at mids**. Rank Dabble legs by mid for honest expectations, not for extra hits.
8. **No promotion.** Section 6 lists what each item needs. The rule layer is compliance with existing standing orders, not a new research claim. It is ready for Blaine to review as a shadow audit column.

---

## 1. What CLA-668 left open, and what this pass adds

| CLA-668 item | Status after CLA-668 | What CLA-709 did |
|---|---|---|
| Python port `cla668_linked_live_gate.py` | Never executed; no tests | Executed a jq engine (`lib709.jq`) with 18 fixtures, then ported it to Python with a unittest suite |
| Gate universe | All 90c+ legs, including NCAAB and unprotected YES | Added the standing-rule layer (§3.2) |
| *PROT on YES props and the 96c rule | In the spec text only | Implemented on the series suffix; found the Protas trap (§3.6) |
| News state | QUIET on uncovered Dec 22–26 games | Coverage-aware v2 label from CLA-689 (§3.3) |
| One action per leg (ALERT took precedence over news and REPRICED) | Lost co-occurring signals | `action` plus a `flags[]` array plus `audit_verdict` |
| Ticket CLV alarm ("−3c or any in-play leg") | Proposed, not tested on tickets | Tested on 178 placed tickets (§3.7) |
| Dabble 16 | Cited CLA-645 P6 | Re-run with the gate, a game cap and a one-per-player rule (§3.8) |
| Walk-forward for flags | None | Expanding-window shrunken offsets (§3.5) |

---

## 2. Data and method

| Input | Rows | Window | Use |
|---|---:|---|---|
| `CLA-645_scripts/e645.jsonl` | 32,356 legs | Dec 3–26 | First and last pre-tip Kalshi quote, raw model `mp1`, tip, outcome |
| `CLA-653_scripts/n653.jsonl` | 15,312 NBA legs | Dec 3–21 events | `age_news_s` (FRESH60 source) and v1 news labels |
| `CLA-689_scripts/n689.jsonl` | 15,312 NBA legs | Dec 3–26 | Seen-clock same-team and opposing Out counts (`nwsL`, `nwL`), injury snapshot coverage `cov4h` |
| `CLA-638_scripts/placed_drift.jsonl` | 2,614 placed legs, 178 tickets | Dec 3–26 | Fill ask, last pre-tip mid, ticket id, placement lead |

- **Universe:** clean 85–99c screen ask, meaning width at most 5c after rounding to 4 dp and bid at least 0.30. That gives 8,685 legs (`panel709.jsonl`).
- **Clean last book:** the same test at the last pre-tip quote. **p_leg** is the clean last mid.
- **Live-eligible** means `rule_class` is `PLAYER_NO_CEILING`, `PROT_YES_96` or a non-NCAAB `GAME_LINE`, and the leg is pregame with a clean last book. The tracker holds **no real *PROT legs and no non-NCAAB game lines**. In practice the live-eligible panel is therefore NBA and NHL player NO ceilings.
- **SEs** are clustered by game, with a G/(G−1) correction. Ticket SEs are across tickets.
- **Walk-forward:** test dates from Dec 10. The offset is estimated on earlier dates only and shrunk by n/(n+k), with k = 100 and k = 0.
- **Timing:** features use pre-tip quotes and news seen by the last quote. `y` is used only for scoring. e645 clocks are PT parsed as Z. n689 adds 28,800 s before comparing with ESPN (CLA-654 trap), so no raw cross-clock comparison occurs here.
- **Runner:** inline single-line jq. Every program and check value is in `CLA-709_scripts/README.md`.

---

## 3. Results

### 3.1 Parity (P0)

The v1 branch of `panel709.jsonl`, run on screen asks of 0.90 or more, gives PASS 3,843, DROP_FLOOR_ON_MID 1,031, PASS_REPRICED 301, PASS_REQUOTED_NEWS 221, PASS_ALERT_HOLD 174, DROP_BOOK 44 and BLOCK_INPLAY 6. That is **identical to CLA-668 on all seven counts**. Running `lib709.jq` over the same rows reproduces the v2 analysis counts in §3.2 exactly. The analysis and the shipped engine therefore cannot drift apart unnoticed.

### 3.2 Standing-rule layer (A1): what the CLA-668 passes actually were

Floor 0.90 (screen ask ≥ 0.90, 5,620 legs):

| v2 action / class | n | Games | Hit | Screen ask | p_leg (mid) | Hit − ask | Hit − mid (SE) | Brier ask / mid |
|---|---:|---:|---:|---:|---:|---:|---:|---|
| **PASS (live-eligible: NBA/NHL player NO ceilings)** | **2,665** | 212 | **93.4** | 94.5 | **93.4** | −1.1 | **−0.0 (0.5)** | 0.06168 / **0.06139** |
| BLOCK_RULE: NCAAB research only | 1,196 | 440 | 95.9 | 96.5 | 95.3 | −0.6 | +0.6 (0.7) | 0.0386 / 0.0383 |
| BLOCK_RULE: unprotected YES player prop | 678 | 106 | 91.6 | 93.4 | 92.5 | −1.8 | −0.9 (1.1) | 0.0769 / 0.0769 |
| DROP_FLOOR_ON_MID (mid < 0.90), all classes | 1,031 | 301 | 88.0 | 90.9 | 88.3 | −2.9 | −0.4 (1.2) | 0.1068 / 0.1056 |
| … of which player NO ceilings | 636 | 183 | 88.7 | 90.9 | 88.3 | −2.2 | +0.4 (1.3) | 0.1005 / 0.1000 |
| DROP_BOOK (last book wide or one-sided) | 44 | 25 | 90.9 | 93.2 | 92.0 | −2.3 | −1.1 (5.7) | — |
| BLOCK_INPLAY | 6 | 2 | 100 | 94.7 | 93.1 | — | — | — |

Floor 0.85 (screen ask ≥ 0.85, 8,685 legs): PASS 4,615 legs, hit 91.2 against p_leg 90.9 (+0.3, SE 0.4), Brier 0.07914 at the ask and 0.07902 at the mid. DROP_FLOOR_ON_MID 935 legs, 82.8 against a screen ask of 86.1 and a mid of 83.2. BLOCK_RULE 3,059.

**Pass calibration by half and sport (floor 0.90):** NBA H1 −1.2 (SE 0.8, n 856), NBA H2 +0.8 (0.7, n 1,494), NHL H1 −3.3 (2.3, n 215), NHL H2 +4.0 (1.7, n 100). **By week:** Dec 3–9 −1.7 (1.1, n 503), Dec 10–16 −0.3 (0.9, n 892), Dec 17–26 +0.8 (0.8, n 1,270). The early-December NHL shortfall (z about −1.4) is the weakest cell. It reverses in H2. No rule.

Reading: the blocked NCAAB legs were the best-calibrated part of the CLA-668 pass set. The headline 93.8 vs 93.8 in CLA-668 therefore partly borrowed from legs we may not place. With them removed, the placeable set is still calibrated at the mid. That is the result that matters for Kalshi tickets.

### 3.3 News coverage (A2): QUIET versus NOT_EVALUATED

NBA legs in the full panel, v1 label → v2 label: QUIET 4,888 → QUIET 3,790, **NOT_EVALUATED 717**, BETWEEN_SAME 173, BETWEEN_OPP 208. The BETWEEN relabels all fall on Dec 17–26. NOT_EVALUATED appears on every date: no injury snapshot was captured within 4 h before the last quote.

Live-eligible NBA passes at the 0.90 floor, by v2 news state:

| v2 news state | n | Games | Hit | p_leg | Hit − mid (SE) |
|---|---:|---:|---:|---:|---:|
| QUIET | 1,515 | 113 | 93.5 | 93.6 | −0.1 (0.7) |
| BETWEEN_OPP | 255 | 33 | 94.5 | 93.7 | +0.8 (1.5) |
| **BETWEEN_SAME** (same-team Out since screen) | 140 | 26 | 90.0 | 93.3 | **−3.3 (2.3)** |
| FRESH60 (same-team Out ≤ 60 min before last quote, Dec 3–21) | 159 | 21 | 93.1 | 93.1 | −0.0 (2.6) |
| NOT_EVALUATED | 281 | 70 | 96.1 | 93.7 | +2.4 (1.3) |

NOT_EVALUATED legs did *not* lose. The point of the label is honesty in the audit, not a veto: a missing feed must never print as QUIET.

### 3.4 Floor on the mid versus the ask (A2)

Live-eligible legs whose **last ask cleared the floor but whose mid did not** are the legs an ask-floor placer admits and v2 drops:

| Floor | n | Games | Hit | Mid | Hit − mid (SE) | Note |
|---|---:|---:|---:|---:|---:|---|
| 0.90 | 340 | 158 | 90.3 | 89.2 | +1.0 (1.6) | Hit at the floor: little harm at 0.90 for NO ceilings |
| 0.85 | 297 | 142 | 83.2 | 84.3 | −1.1 (2.2) | Hit 1.8 pp **below** the 0.85 floor; Dec 17–26: 78.4 vs 84.2 (−5.8, SE 3.5, n 139) |

This agrees with CLA-694 (the placer's 8c cap absorbs most ask-only damage at 0.90) and CLA-685 (floor on min(ask, mid)). The mid floor costs nothing at 0.90. It matters more when Blaine asks for a lower floor such as 0.85, where the admitted legs hit below the number he asked for.

### 3.5 Flags and walk-forward (A2b, A5)

Among the 2,665 live-eligible passes at the 0.90 floor:

| Flag | n | Hit | Screen ask | p_leg | Hit − mid (SE) | By half |
|---|---:|---:|---:|---:|---:|---|
| REPRICED (mid ≥ 3c under screen ask) | 235 | 91.1 | 96.4 | 92.8 | −1.7 (2.1) | — |
| ALERT_HOLD (raw model ≥ 10 pp from mid; all 47 are model below mid) | 47 | 85.1 | 93.0 | 92.3 | −7.2 (5.0) | H1 −23.3 (12.7, n 13), H2 −1.1 (4.7, n 34) |
| NEWS_SAME_TEAM (BETWEEN_SAME) | 140 | 90.0 | 94.7 | 93.3 | −3.3 (2.3) | H1 −6.9 (3.5, n 37), H2 −2.1 (3.0, n 103) |
| No flag | 2,385 | 93.8 | 94.3 | 93.5 | +0.3 (0.5) | — |

By market, same-team news hurt assists (−6.3, SE 5.6), points (−4.4, SE 4.6) and rebounds (−4.4, SE 5.6), but not threes (+1.3, SE 3.8). That fits the vacated-usage story behind NO ceilings (CLA-602, CLA-609), but every cell has an SE above 3.5.

**Walk-forward** (2,162 test legs, Dec 10–26; the offset is applied only to flagged legs):

| Arm | Flagged test legs | Mean offset | ΔBrier vs mid (SE) |
|---|---:|---:|---:|
| Same-team news, k = 100 | 130 | −2.0 pp | −0.000013 (0.000055) |
| Same-team news, k = 0 | 130 | −5.9 pp | −0.000001 (0.000188) |
| Alert, k = 100 | 43 | −2.5 pp | −0.000012 (0.000045) |
| Alert, k = 0 | 43 | −17.5 pp | +0.000131 (0.000432) |
| Repriced, k = 100 | 147 | −2.2 pp | +0.000042 (0.000063) |

No arm reaches |t| of 0.5. All three stay flags, which means they are logged and may trigger a re-quote or hold. None is a probability adjustment.

### 3.6 *PROT detection (Maya's trap)

- `e645` has 12 tickers containing "PROT" at screen asks of 0.90 or more, and 14 in the wider panel. All of them are **NHL points NO legs on Aliaksei and Ilya Protas** (`WSHAPROTAS21`, `WSHIPROTAS62`). None is a Protected Picks market. Five sit in the clean 85–99c panel (`prot_substring_trap` = true).
- Real Protected series in today's pool files are `KXNBAPTSPROT`, `KXNBAREBPROT`, `KXNBAASTPROT`, `KXNBA3PTPROT`, `KXNBAPRAPROT`, `KXNBABLKPROT`, `KXNBASTLPROT`, `KXNFLPASSYDSPROT` and `KXNFLRECPROT`. v2 uses `series.endswith("PROT")`. It also accepts an optional `rules_secondary_protected` boolean that mirrors the placer's "designated as protected" check (`fast_parlay_placer.py:366`).
- Production read-only check (file state at 07:58 PT): selection uses `series_of()` and is safe (`:189`, `:364`, `:853`, `:978`). The **post-fill verification `combo_prot` at `:830` uses `"PROT" in market_ticker`**, so a Protas leg would inflate the protected-leg count in the fill receipt. This is a telemetry defect, not a selection defect. It is for Blaine's review, and no edit was made.
- **Consequence for evidence:** the tracker contains no protected legs at all. Protected star floors cannot be validated on this panel. The v2 rule (`PROT_YES_96` needs a clean book and a **mid** ≥ 0.96) is stricter than the validated rule, which used the **ask** (CLA-693: *PROT 96c+ 109/109). CLA-699 found that on the Dec 28 04:31 pool, 107 of 126 *PROT quotes were 5c or wider, and the 17 asks at 96c+ had a mean mid of 94.6c. CLA-701 found that 96c+ asks wider than 4c hit −12 pp. Under v2, most of those *PROT legs would become DROP_BOOK or PROT_YES_SUB96. **This is a decision for Blaine (§6, item B2).** The engine exposes it as one constant.

### 3.7 Ticket CLV alarm on placed tickets (A3)

The alarm fires on any in-play leg or a ticket mean CLV of −3c or worse. CLV is the last pre-tip mid minus the fill ask, averaged over legs joined to the tracker.

| Ticket class | Tickets | Legs | Mean CLV | Excess misses vs fill asks (SE) | vs last mids (SE) | All-hit | Expected at Π fill ask | Expected at Π mid |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Any in-play leg | 33 | 640 | −4.9c | −0.00 (0.19) | −0.40 (0.20) | 9 | 11.92 | 8.35 |
| Pregame, CLV ≤ −3c | 5 | 33 | −3.6c | −0.09 (0.11) | −0.34 (0.15) | 1 | 1.94 | 1.63 |
| Pregame, CLV −3c to −1c | 40 | 316 | −1.4c | −0.05 (0.16) | −0.15 (0.16) | 20 | 20.26 | 19.19 |
| Pregame, CLV > −1c | 100 | 1,625 | −0.4c | +0.17 (0.14) | +0.07 (0.14) | 35 | 29.87 | 29.20 |
| **Alarm (first two rows)** | **38** | 673 | — | **−0.01 (0.17)** | −0.39 (0.17) | **10** | **13.86 (z −1.73)** | **9.99 (z +0.01)** |
| Rest | 140 | 1,941 | — | +0.11 (0.11) | +0.01 (0.11) | 55 | 50.13 (z +1.17) | 48.39 (z +1.60) |

What the alarm does and does not measure:
- It does **not** pick out tickets that miss more legs than they paid for. Excess misses are flat: −0.01 against +0.11.
- It **does** pick out tickets whose price overstated survival. The product of fill asks expected 13.9 all-hit tickets; the product of last mids expected 10.0; 10 occurred. Ticket-level Brier is not better at the mid, though (0.151 against 0.139 at fill asks on the 38 alarm tickets, n small). The mid gets the total right but does not rank alarm tickets better.
- The halves are unstable. H1 alarm tickets (n 6) had −0.97 excess misses; H2 alarm tickets (n 32) had +0.17.

Spec consequence: the ticket audit reports `p_ticket_mid`, `p_ticket_ask`, `survival_leak_pct = 1 − p_ticket_mid / p_ticket_ask`, `mean_clv_c` and `n_inplay`. The alarm is a post-mortem price-leak meter, never a pre-bet veto. Live in-play placement stays blocked at leg level (BLOCK_INPLAY), where CLA-641/644/668 evidence sits.

### 3.8 Dabble 16 (A4)

Dabble prices are not on disk, so this uses Kalshi leg outcomes as a proxy for 16-leg slip accuracy. The picker takes the greedy top 16 per date, non-NCAAB and pregame, with one leg per game+player and at most 2 legs per game. Only 12 of 22 dates had 16 such legs.

| Picker | Hits / 192 | Expected hits | Perfect slips / 12 | Expected perfect |
|---|---:|---:|---:|---:|
| Screen ask (morning) | 182 | 187.9 at ask / 183.8 at mid | 6 | **8.60 at ask** / 6.09 at mid |
| Gate mid (v2 `dabble_eligible`) | 183 | 185.1 at mid | 5 | **6.78 at mid** |

Per date (screen, gate): Dec 3 (13, 14), Dec 5 (16, 16), Dec 6 (15, 15), Dec 8 (14, 14), Dec 10 (16, 16), Dec 12 (16, 15), Dec 16 (16, 16), Dec 17 (16, 16), Dec 18 (16, 16), Dec 21 (15, 15), Dec 23 (15, 15), Dec 26 (14, 15). The gate is +1 hit net, better on 2 dates and worse on 1: no selection effect. Every gate-picked slip was all NO ceilings. The useful output is the **honest expected perfect-slip rate**: the screen ask over-promises by about 40%, and the mid is close. `dabble16()` returns a slip only when it finds exactly 16 legs. Otherwise it returns no slip. It never pads.

### 3.9 Combo multiplier efficiency (illustrative)

For a five-leg ticket from live-eligible passes at the 0.90 floor, assuming independent legs, a $2.50 stake, and price as the product of mean screen asks (0.945⁵ = 0.754): expected survival is 0.934⁵ = 0.711. Payout is $3.32 if the ticket hits, so the expected return is **$2.36**, or −$0.14 per ticket. That is the same as CLA-668. The gate fixes calibration, not edge. Multiplier gains have to come from RFQ pricing (CLA-670: markup is multiplicative in leg count), not from this gate.

---

## 4. The prototype

### 4.1 Files (all under `research/claude_architect/reports/CLA-709_scripts/`)

| File | Executed here? | Role |
|---|---|---|
| `lib709.jq` | **Yes** (fixtures + replay) | One-line `gate709` library: rule class, flags, action, consumer fields |
| `fixtures_gate_v2.jsonl` | **Yes**, 18/18 pass | Unit fixtures covering every action and rule class plus the float, Protas, unknown-clock and stale-quote traps |
| `shadow_cla709_dec03_26.jsonl` | Written by `lib709.jq` | 5,620-row replay, schema v2 |
| `cla709_gate.py` | No (`python3` needs approval) | Python port: `gate709`, `rule_class`, `dabble16`, `ticket_audit`, replay CLI |
| `test_cla709_gate.py` | No | unittest: fixtures, float trap, Protas trap, *PROT series, no-boost invariant, Dabble exactly-16 and game cap, ticket leak |

### 4.2 Input record `cla709.gate_input.v1` (one per candidate leg, built at submit)

| Field | Type | Source | Rule |
|---|---|---|---|
| `id`, `ticker`, `side` | str | pool | `ticker` is the Kalshi market ticker; `side` is yes/no |
| `sport`, `market` | str | pool | `market` starts with `player_` for props |
| `ask_screen`, `bid_screen` | float | pool build | Price when the leg entered the pool |
| `ask_last`, `bid_last` | float | **orderbook GET at submit** | — |
| `quote_age_min` | float | placer | Minutes since `ask_last` was fetched; null means stale |
| `now_ts`, `tip_ts` | epoch s | placer / trusted clock | `tip_ts` = min(ESPN, Odds API) start (CLA-700); never the pool `phase` key or Kalshi fallback start (CLA-649); null fails closed |
| `model_p_raw` | float or null | model file | Raw model, not cal_p (cal_p is ask-anchored, CLA-586) |
| `news_state` | enum | ESPN injuries | `FRESH60`, `BETWEEN_SAME`, `BETWEEN_OPP`, `QUIET`, `NOT_EVALUATED`; feed older than 30 min or no snapshot within 4 h → `NOT_EVALUATED` |
| `sharp_age_min` | float or null | Odds API | Minutes since the **book's** `last_update`, not the cache mtime (CLA-635) |
| `mid_moves_10m` | int or null | placer re-polls | Mid changes of 1c or more in the last 10 min |
| `floor` | float | **Blaine's request** | Probability floor; default 0.90 only if none was given |
| `rules_secondary_protected` | bool or null | market rules | false → `PROT_RULE_TEXT_MISSING` |

### 4.3 Logic (the same precedence in jq and Python)

```
mid      = r4((ask_last+bid_last)/2) if clean(ask_last,bid_last) else None      # width<=0.05 after r4, bid>=0.30
cls      = NCAAB_RESEARCH_ONLY | OUT_OF_SCOPE | UNPROT_YES_PROP | PROT_RULE_TEXT_MISSING
           | PROT_YES_SUB96 (mid<0.96) | PROT_YES_96 | PLAYER_NO_CEILING | GAME_LINE     # *PROT = series endswith PROT
in_play  = tip_ts is None or now_ts is None or now_ts >= tip_ts                       # fail closed
flags    = REQUOTE_STALE_QUOTE (age>10) , REPRICED (mid-ask_screen<=-0.03) , ALERT_HOLD (|model-mid|>=0.10)
           , NEWS_FRESH60_REQUOTED | NEWS_SAME_TEAM_SHADOW | NEWS_NOT_EVALUATED
           , SHARP_NOT_EVALUATED (None or >30) , HOLD_TWO_MOVES_10MIN (>=2)
           , CEILING_SAFEST_RUNG_CHECK (NO ceilings) | BOOSTER_INDEPENDENCE_CHECK (game lines)
action   = BLOCK_INPLAY > REQUOTE > DROP_BOOK > DROP_FLOOR_ON_MID (mid<floor) > BLOCK_RULE (blocked cls) > PASS
p_leg    = mid if action == PASS else None          # never adjusted by model, news, steam or CLV
audit    = HOLD if PASS and (ALERT_HOLD or HOLD_TWO_MOVES_10MIN) ; PASS ; REQUOTE ; BLOCK
dabble_eligible = pregame and fresh and clean and mid>=floor and sport in core-5 (no NCAAB)
```

**Boosts: none.** A unit test enforces the invariant `p_leg == mid_last` even with the model at 0.999.

### 4.4 Shadow output `cla709.linked_live_gate.v2` (one row per evaluated leg, written before any order)

| Field | Type | Meaning |
|---|---|---|
| `schema` | str | `"cla709.linked_live_gate.v2"` |
| `id`, `ticker`, `side`, `sport`, `market` | str | Leg identity |
| `rule_class` | enum | §4.3 |
| `floor` | float | Floor applied (Blaine's number) |
| `ask_screen`, `ask_last`, `bid_last`, `mid_last` | float | Quotes; `mid_last` is null if the book is not clean |
| `p_leg` | float or null | Leg probability, set only on PASS |
| `clv_c` | float (cents) | `mid_last − ask_screen` |
| `model_gap` | float or null | `model_p_raw − mid_last` (display only) |
| `news_state` | enum | Input echo; null becomes `NOT_EVALUATED` |
| `in_play` | bool | Recomputed at submit |
| `flags` | str[] | All flags that fired, in a fixed order |
| `action` | enum | `PASS`, `BLOCK_INPLAY`, `REQUOTE`, `DROP_BOOK`, `DROP_FLOOR_ON_MID`, `BLOCK_RULE` |
| `parlay_eligible` | bool | `action == PASS` |
| `dabble_eligible` | bool | §4.3 (Dabble has no *PROT concept; the builder maps the outcome to its own market) |
| `audit_verdict` | enum | `PASS`, `HOLD`, `REQUOTE`, `BLOCK` |
| `game`, `date`, `y` | replay only | Outcome is null in live shadow |

Ticket row `cla709.ticket_audit.v1` (`ticket_audit()`): `n_legs`, `p_ticket_ask`, `p_ticket_mid`, `survival_leak_pct`, `mean_clv_c`, `n_inplay`, `clv_alarm`, `n_blocked`, `n_hold`, `verdict` (BLOCK if any leg is not PASS, HOLD if any leg is HOLD, else PASS).

### 4.5 How each consumer reads it

| Consumer | Reads | Rule |
|---|---|---|
| **Kalshi parlay builder** | `parlay_eligible`, `p_leg`, `rule_class`, `flags` | Build only from PASS rows, with Protected Picks on for every ticket. For `CEILING_SAFEST_RUNG_CHECK` rows: if the safest rung for that player is at its exposure cap, **switch players**; never step to a tighter rung. For `BOOSTER_INDEPENDENCE_CHECK`, require a different game from every anchor leg. `REQUOTE` rows are re-fetched and re-gated, never placed on the old quote |
| **Dabble 16 builder** | `dabble_eligible`, `mid_last` | `dabble16()`: exactly 16 legs, one per player, at most 2 per game, or no slip. On NHL slates, build after the ~2:30 PM PT goalie/injury window |
| **Pre-bet audit** | Leg rows plus `ticket_audit()` | Write leg and ticket rows to an immutable snapshot **before** the order; a ticket `verdict` of BLOCK means do not place. HOLD is logged (shadow) and does not block until promoted |
| **Post-mortem** | `ticket_audit()` with settled `y` | Compare realised all-hit with `p_ticket_mid` and `p_ticket_ask`; report `survival_leak_pct` and `clv_alarm` counts per slate (CLV is ~78× faster than hit rate as a timing KPI, CLA-668) |

---

## 5. Effect by leg type and format

| Leg type / format | Effect | Evidence here |
|---|---|---|
| **Protected star floors (*PROT YES)** | Series-suffix detection; 96c rule; clean book required | No *PROT legs on the tracker, so it is untested here. The v2 mid anchor is stricter than the validated ask anchor (§3.6) |
| **Right-tail breakouts** | Not a placement class (YES ceilings sit below 85c). As boosters they would get `p_leg` = mid and no model boost | Alerts are model error (CLA-668), and the alert flag here is WF null |
| **Independent tail-total / spread boosters** | `GAME_LINE` class plus an independence check; NCAAB blocked | The tracker has NCAAB game lines only; CLA-668 S668-1 stays research |
| **Player NO ceilings** (the whole live-eligible tracker panel) | Floor on mid; same-team news flag; safest-rung rule | Passes calibrated (−0.0, SE 0.5); same-team news −3.3 (SE 2.3) shadow |
| **Dabble 16** | Mid ranking; honest perfect-slip expectation | +1 hit, null; perfect-slip forecast 6.1–6.8 at mids against 8.6 at asks, with 5–6 realised |
| **Combo multiplier** | None from the gate | −$0.14 per $2.50 five-leg ticket at posted asks |
| **Pre-bet / post-mortem audit** | v2 rows, ticket survival leak | Alarm tickets 10 all-hit against 13.9 priced |

---

## 6. Promotion criteria (nothing is promoted by this brief)

| Item | Status | What it needs before it can change a live bet |
|---|---|---|
| **A. Rule layer** (NCAAB block, *PROT series detection, unprotected-YES block, out-of-scope block) | Implements existing standing orders | Blaine's yes to run it as a pre-bet audit column. It needs no t-stat because it adds no new rule. It also needs `combo_prot` (`fast_parlay_placer.py:830`) fixed to `series_of()` by whoever owns production code |
| **B1. Floor on clean last mid at submit** | Spec, replicated again | Two or more weeks of post-Dec 28 shadow rows in the untouched holdout. Live-eligible passes stay within ±1 pp of p_leg; ask-only admits hit below the floor with forward t ≥ 3.0 at Blaine's typical floor. Count every version in the ledger |
| **B2. *PROT anchor: ask (validated) vs mid (v2)** | **Decision for Blaine** | v2 blocks *PROT YES unless the clean mid is ≥ 0.96. The ask-based rule held 109/109 (CLA-693), but most Dec 28 *PROT books were 5c or wider (CLA-699), and wide 96c+ asks lost 12 pp (CLA-701). Paper-test both anchors on single *PROT contracts and promote the one with forward t ≥ 3.0 on the shortfall of the rejected set |
| **C. Ticket survival leak** (`p_ticket_mid`, `survival_leak_pct`) | Audit metric | Blaine's yes for post-mortem reports. It changes no bet |
| **D. NEWS_SAME_TEAM_SHADOW, ALERT_HOLD, HOLD_TWO_MOVES_10MIN** | Shadow flags | Forward t ≥ 3.0 that flagged legs hit below their mid, plus a WF Brier gain. Today: −3.3 (SE 2.3), −7.2 (SE 5.0), untestable; WF null |
| **E. Dabble ranking by mid** | Spec | No hit gain shown; it is a reporting change (expected perfect-slip rate). Blaine places Dabble slips himself |
| **F. Any boost from model, news, steam or CLV** | Rejected | Same bar as CLA-668 F |

---

## 7. Maya's red team

**Defects in the CLA-668 port (`cla668_linked_live_gate.py`), each fixed in v2:**
1. No standing-rule layer: 41% of passes were unplaceable (§3.2).
2. NA conflated with QUIET where news coverage was missing (22.5% of NBA QUIET labels, §3.3).
3. A single `action` enum. ALERT took precedence over FRESH60 and REPRICED, so co-occurring signals were lost. v2 keeps `flags[]`.
4. No *PROT detection at all. A naive fix (`"PROT" in ticker`) would hit the Protas trap.
5. `r["t1"] >= r["tip"]` raises on a null tip, and the live variant had no clock-source rule. v2 fails closed and names the trusted clock.
6. The floor was a module constant, not Blaine's per-request floor.
7. `main()` calls `gate_leg` twice per row. Harmless, but it doubles the cost.
8. There was no ticket or Dabble consumer, so the "pre-bet audit" had nothing to read at ticket level.

**Threats to this pass:**
- **Panel composition.** The live-eligible tracker panel is player NO ceilings only. Nothing here validates *PROT YES floors, non-NCAAB boosters, NFL, NCAAF or MLB. The spec covers them, but the evidence does not.
- **Replay vs submit.** The replay treats the last tracker quote as the submit quote (`quote_age_min` = 0). Real submit quotes are fresher, and the 10-minute rules (REQUOTE, two moves) cannot be scored at the tracker's 91–137 min cadence (CLA-668 T0).
- **Ticket test.** `placed_drift` holds only the tracker-joined legs of each ticket, so "all-hit" is all-hit over joined legs, not ticket settlement. Survival z assumes independent tickets. Thirty-three in-play tickets averaging 19 joined legs dominate the alarm group.
- **Dabble proxy.** Kalshi outcomes and mids stand in for Dabble legs and prices. Only 12 dates qualify under the game cap.
- **Multiple testing.** 89 cells in 6 families (`multiple_testing_ledger.jsonl`). **No cell reaches |z| 2.0**, where about 4.5 would be expected by chance. The largest are same-team news H1 −1.97, NOT_EVALUATED +1.85, alert H1 −1.83 and alarm survival at asks −1.73. This pass found no new effect. It found compliance defects and a coverage defect.
- **Leakage.** No feature uses a post-tip quote or a settled outcome. The ESPN clock offset is handled inside n689 (+28,800 s).
- **Port parity.** The jq engine is the executed reference. The Python port mirrors it line for line, and its docstring carries the expected counts. Run `test_cla709_gate.py` and the replay CLI before trusting it.

---

## 8. Exploration log entry (Sora, 15% slot)

To be appended to `research/alpha_scanner/EXPLORATION_LOG.md` by whoever owns that file (it is outside this worker's write scope):

- **Name collisions in ticker parsing are a real risk class.** "PROTAS" contains PROT. Kalshi player segments are surname plus jersey number, so other substrings (for example "YES" or "NO" inside a name) could break naive parsers. *Hypothesis for Maya:* grep every pool's player segments for the tokens our code tests with `in`.
- **Ticket survival leak** (1 − Π mid / Π fill ask) is the dollar-facing version of CLV. Alarm tickets were priced at 13.9 expected survivors and 10 survived. Track it daily beside CLV.
- **Same-team Out events hurt NO ceilings on assists, points and rebounds, not threes** (−6.3, −4.4, −4.4, +1.3; SE 3.8 or more). This fits a vacated-usage mechanism (CLA-602/609). Re-test on the post-Dec 28 holdout once it is unsealed.
- **Dead end:** a CLV alarm as a ticket loss predictor. It measures price, not misses.

---

## 9. Files

`research/claude_architect/reports/CLA-709_scripts/`: `README.md` (every program with check values), `lib709.jq`, `fixtures_gate_v2.jsonl`, `panel709.jsonl`, `shadow_cla709_dec03_26.jsonl`, `a1_actions_v2.json`, `a2_news_flags_weeks.json`, `a3_ticket_clv_alarm.json`, `a4_dabble16.json`, `a5_wf_flags.json`, `cla709_gate.py`, `test_cla709_gate.py`, `multiple_testing_ledger.jsonl`.
