# CLA-679: Follow-through on CLA-639 — Live RFQ multiplier experiments (GB-145 §3) × live sharp steam, injury news and in-game state

- **Author:** Claude Architect, Worker 3. Written 2026-12-28, 07:02–07:35 AM PT. Research, specification and shadow prototype only.
- **Scope:** NBA, NFL, NHL, NCAAB, NCAAF and MLB only. No soccer, tennis, UFC or other sport appears in any number. NCAAB stays off live Kalshi tickets and is allowed only on Dabble.
- **Follows:** CLA-639 (the report under review). It reconciles CLA-639 with sibling briefs that landed after it or alongside it: CLA-635, 637, 640, 641, 645, 648, 650, 652, 658, 670, 673 and 674. It also re-uses CLA-303's Protected-book structure, CLA-114's injury lag and CLA-182's tracker extract.
- **Labels:** **[M]** measured in this run. **[V]** read from a repo file or an earlier report. **[H]** a design choice of mine. **[U]** not verified.
- **What ran:** inline `jq` only. `python3` was refused in this runner (requires approval), so the v2 Python port and its tests are **unexecuted**. Everything that is a number here came from jq over JSONL/JSON extracts and the `data/real_bets/2026-12-2[678]_*.json` placement records. I read **placement-time fields only**: no settlement, P&L or result field on any Dec 27+ record was read. Dec 27+ outcomes stay sealed. No SQLite database or `-wal`/`-shm` file was opened. No production file was edited. No API, RFQ, order, daemon or git-write command was run. One read-only `git log` on the placer was refused and not retried.

## Executive summary

1. **Most of CLA-639's numbers hold, but its headline causal story needs correcting.** CLA-639 read D28_OPEN's $0.06-per-$1 value at the mid as a clock effect: placing early means wide books. Re-decomposed, **about 91% of the gap is leg count, not width** [M]. D28_OPEN_100X paid 89 legs × 2.64% hidden spread, so Σ ln(ask/anchor) = 2.35, and Π(anchor/ask) = 0.095. The new same-slate wave D28_CONV_100X (06:43 PT, 18 legs × 1.63%) paid 0.29, keeping 0.75. Of the 2.06 log-point difference, 1.87 comes from having 71 more legs and 0.18 from the wider books. Even at in-window widths, an 89-leg mostly-*PROT ticket would keep only about 0.25 of its value at the mid. **Leg count is the dominant multiplier-efficiency lever. Timing is second.**
2. **Width at RFQ time is a *PROT-book property** [M]. Standard legs at the RFQ were 0–1.6% wide (5c+) on all three days, with hidden spread 0.6–1.5% per leg. *PROT legs were 13% wide on Dec 27 (1.7–2.0% hidden) and 84.5% wide on D28_OPEN at T−12 h+ (3.1%). This matches CLA-303's structure: a Protected book is the standard mid ± about 1.1c [V]. Since *PROT is mandatory on every YES prop, the timing rule is effectively a Protected-book rule.
3. **The clock rule is revised from "T−4h to T−1h" to "T−8h to T−10 min, nothing over T−12h"** [M, walk-forward on width]. On 132,023 NBA/NHL tracker rows at 85–99c, hidden spread per leg is 1.21–1.23% anywhere from T−8h to T−1h (9 AM PT or later), 1.6% inside T−1h, 1.4–2.0% at T−8h to T−12h and 2.7–4.7% beyond T−12h. The 5c+ share at 12 h+ is 40–55% in both halves of December. **Hour of day** adds an effect at T−8h to T−12h: before 9 AM PT the 5c+ share is 20.2% then 11.9% (first and second half of December), against 7.1% then 4.4% from 9 AM. At T−1h to T−8h the hour effect does not persist out of sample. It stays as telemetry.
4. **Building early costs money, not accuracy** [M]. First-quote mids at 12 h+ hit −1.0 pp against the mid (n 2,298, 48 games, game-clustered SE 0.6). At T−8h to T−12h they hit +1.1 pp (n 2,520, SE 0.6). Inside 8 h they hit +0.5 pp (SE 0.6). Walk-forward offset recalibration loses or ties in every band: Brier +22e-5, −3e-5 and +46e-5. That agrees with CLA-648's finding that "90c+ mid calibrated at every horizon" [V]. **So the window is a cost rule, not a leg veto.**
5. **New clock-integrity failure, live on disk** [M]. Every one of D28_CONV's 107 ticket-legs carries `start_utc` from the Kalshi occurrence fallback, which runs **+2.83 to +3.00 h late**. NYG@DET is recorded as 04:15Z, but the true Monday-night kickoff is 01:15Z, as D28_OPEN records it. D28_CONV was really placed at **T−9.4 h**, not T−12.3 h. Any start-time gate (T−10 min, game started, window) would fail open for about 3 h after a real start. The Dec 27 and D28_OPEN records have correct clocks. Leg records do not carry `start_source`, so the placer cannot tell the two cases apart.
6. **The "sharp" prices at RFQ time are all derived, so steam is unmeasured on every placed leg** [M]. All 139 ticket-legs on Dec 28 that carry `sharp_p` are model derivations: team totals from the main total, and alt spreads from a moneyline margin model. None is a direct book quote for the Kalshi line. On D28_CONV the derived values sat 2.1–6.6 pp **above** the ask on all 23 such legs. On D28_OPEN, the NBA derived team totals sat 2.4–4.8 pp **below** the ask on 30. A level gap from a derivation is model error, not steam [V CLA-204/284/668]. Steam in v2 is measured as the **change** in the derived value since build, from book reads stamped by the book's own `last_update`. The level is logged only.
7. **Governance update for Blaine** [M]. There are 5 more live tickets after the 12:36 PM PT Dec 27 research-only override: D28_CONV, 06:43:45–06:43:48 PT, $24.81 staked and $1.61 in fees, all with `prebet_audit_verdict: BLOCK`. Every one of their 84 *PROT legs is under 96c, with a median ask of 78c. That makes **23 post-override tickets, $88.69**. I can't tell from disk who authorized them.
8. **Deliverable: shadow gate `cla679.rfq_live_gate.v2`.** It adds a NOT_EVALUATED state and splits the verdict into a **build layer** and a **live/RFQ layer**. The build layer carries the standing orders and the *PROT ≥96c evidence rule; the builder must fix any breach before an RFQ goes out. The live/RFQ layer carries clock trust, window, width, news, steam, the Kalshi path, the re-read, the hidden-spread budget and the quote checks. Replayed on 72 tickets (CLA-639's 67 plus D28_CONV's 5), **0 of 72 pass the build layer**: 24 breach a standing order and 48 have *PROT under 96c. On the live layer alone, the most common binding issues are the hidden-spread budget (30) and an unknown clock (20) [M]. The v1 gate refused all 67 without saying why. v2 tells the builder what to fix. Nothing is promoted.

---

## 1. What this follow-through checked

| Question left open by CLA-639 | Done here | Section |
|---|---|---|
| Are the headline numbers right? | Re-derived with jq; an independent desk-check of the v1 port found 26 defects (`CLA-679_scripts/desk_check_cla639.md`) | §2 |
| Is the D28_OPEN loss a timing effect? | Same-slate comparison with the new D28_CONV wave; log decomposition | §3.1–3.2 |
| Width by horizon for *PROT specifically (CLA-639 §11) | Placement-time *PROT vs standard width, within waves, by true horizon | §3.1 |
| Horizon or hour of day? | Tracker panel split by both, first vs second half of December | §3.3 |
| Does an early build hurt leg accuracy? | First-quote mid vs outcome, game-clustered, walk-forward recalibration | §3.4 |
| Can start-time gates be trusted? | Recorded vs true start per game across Dec 27–28 records | §3.5 |
| What does the "sharp" feed carry at RFQ time? | Sharp source census on the D28 records | §3.6 |
| A gate that discriminates | Layered v2 spec, jq replay on 72 tickets, unexecuted Python port | §4–§8 |

### Data

| Source | Rows | Use |
|---|---:|---|
| `CLA-639_scripts/rfq_input_age_d26_28.jsonl` | 4,214 ticket-legs (67 tickets) | Placement-time ask, bid, spread and start, by ticket [V build, M analysis] |
| `CLA-639_scripts/mid_eff_d26_28.jsonl`, `shadow_replay_d26_28.jsonl` | 67 / 134 | CLA-639's ticket EV and v1 replay rows, re-checked |
| `data/real_bets/2026-12-28_D28_{OPEN,CONV}_*.json` | 10 records, 597 ticket-legs | Placement fields only → `CLA-679_scripts/d28_legs.jsonl` with recorded and true clocks [M] |
| `data/real_bets/2026-12-27_*.json` | NFL/NHL legs | Start-time correctness check only [M] |
| `CLA-182_scripts/q.jsonl` | 220,855 tracker rows, Dec 3–25 | → `q_w.jsonl` (132,023 NBA/NHL/NCAAB rows at 85–99c, pre-tip) for width by horizon × PT hour [M] |
| `CLA-648_scripts/hz648.jsonl` | 81,641 graded quote-horizon rows, Dec 3–25 | Joined to tracker tip times → `hz679.jsonl` (39,713 rows at mid 0.85–0.99) for accuracy by horizon and hour [M] |

**Leakage control.** Accuracy tests use only Dec 3–25 graded legs. The walk-forward offset for test date D is fitted on dates strictly before D, within the same horizon cell. The width split is first vs second half of December (cut at 2026-12-14 08:00 UTC). Dec 27–28 records are used for prices, widths, timestamps and fees only. This is the third look at the Dec 27 pricing rows (CLA-485, then CLA-639), and the ledger says so.

---

## 2. Corrections to CLA-639

| CLA-639 claim | Status | Corrected value | Evidence |
|---|---|---|---|
| EV at the mid $0.56 (Dec 26) → $0.24 (Dec 27) → $0.06 (Dec 28) shows a timing cost | **Numbers hold, reading withdrawn** | Dec 26 on the 25 tickets with every bid recorded: **$0.58** (9 tickets had no bids, so "at the mid" was really at the ask). Dec 26 records carry **no start times** (1,451 legs), so the day sequence isn't a clock series. The Dec 28 gap is 91% leg count (§3.2) | [M] here; desk-check #1 |
| "D28_OPEN went out 6.6 h before the first start" | **Misleading** | 6.6 h is the single VGK@MIN matinee. **90–93% of D28_OPEN legs were 12 h+ out** (true clock) | [M] `d28_legs.jsonl` |
| Width by horizon from the tracker → build T−4h to T−1h | **Revised** | Hidden spread is flat at 1.21–1.23% per leg from T−8h to T−1h; window is T−8h to T−10 min, with 12 h+ deferred (§3.3) | [M] |
| "Books too wide" on 17 tickets, 5 real (D28_OPEN) | **Count wrong** | 8 real: 3 D26LATE (9.2%, 2.8%, 2.1% hidden) plus 5 D28_OPEN; 9 are missing-bid artefacts | desk-check #3 |
| DOMINATED_RUNG on 5 tickets | **Count wrong** | 4 tickets (D28_OPEN_500X counted twice). The 250X sibling quote was created 17 ms *after* the 500X quote; 500X stays dominated through the 100X rung (175.4x > 158.7x) | desk-check #18–19 |
| Player NO ticket-legs 596 | **Count wrong** | 614: `KXNBA2DPROT`/`KXNBA3DPROT` double-double NO legs were missed by the dash-count player test | desk-check #11 |
| Steam ≥ 4 pp against → SWAP | **Superseded** | Book moves pass through to the Kalshi mid within 10–20 min. CLA-670 found the real-leg DK steam block null walk-forward, so → REQUOTE. CLA-640 found that *unabsorbed* steam of 4c+ against costs about 8% EV. v2: REQUOTE, wait 20 min, then SWAP only if the move is still unabsorbed | [V CLA-114/640/670] |
| Booster legs need a sharp read ≤ 20 min | **Holds, but unmeetable today** | `sharp_age_min` is cache age, not the book update [V CLA-635]. Every Dec 28 sharp leg is derived (§3.6) | [M] |
| Gate refuses all 67 tickets | **Holds, uninformative** | v1 had no NOT_EVALUATED state: missing data silently passed or hard-blocked (desk-check #5–7, #12–16). v2 separates the layers (§8) | desk-check |
| Timing is null in the maker's markup; makers price the displayed ask | **Holds** | Re-confirmed by CLA-648 ("pregame timing no markup effect") and CLA-670 (markup multiplicative in posted/anchor) | [V] |
| Post-placement Kalshi moves are not a leg veto | **Holds** | CLA-638, 645, 655 and 662 agree: the current mid absorbs steam, and Kalshi's weight on its own move is 1.0 | [V] |

Arithmetic note: CLA-639 reported "EV at the mid before fees". The fee is 6.4–6.5% of the all-in stake on every D28 ticket, and `fill_multiple` is quoted on the cost excluding the fee (505.05 contracts ÷ $4.646 = 108.7x on D28_CONV_100X). **EV per $1 all-in = fill_multiple × Π anchor × (1 − fee/stake).**

---

## 3. Findings

### 3.1 Width at the RFQ is a *PROT-book property [M]

Placement-time legs that have a bid (`rfq_input_age_d26_28.jsonl` plus `d28_legs.jsonl`). The hidden-spread column is mean ln(ask ÷ mid).

| Day / wave | Class | Ticket-legs | 5c+ wide | Mean half-spread ÷ ask |
|---|---|---:|---:|---:|
| Dec 26 (bids recorded) | Standard | 629 | 1.6% | 0.98% |
| Dec 26 (bids recorded) | *PROT | 72 | 50.0% | 6.10% |
| Dec 27 | Standard | 509 | 0.0% | 0.72% |
| Dec 27 | *PROT | 1,576 | 13.0% | 1.81% |
| D28_OPEN (04:32 PT) | Standard | 116 | 0.0% | 1.24% |
| D28_OPEN (04:32 PT) | *PROT | 374 | 84.5% | 3.07% |
| D28_CONV (06:43 PT) | *PROT | 84 | 16.7% | 2.0–2.5% |

Within waves, by true minutes to the leg's own start (ln-ask-over-mid in %):

| Wave | Class | Band | Legs (unique) | 5c+ wide | Hidden % | Median width |
|---|---|---|---:|---:|---:|---:|
| Dec 27 | Standard | 10–60 / 60–180 / 180–360 min | 56 / 253 / 197 | 0 / 0 / 0% | 0.59 / 0.71 / 0.79 | — |
| Dec 27 | *PROT | 10–60 / 60–180 / 180–360 min | 242 (82) / 804 (190) / 517 (138) | 21.9 / 9.5 / 14.7% | 2.00 / 1.71 / 1.95 | — |
| D28_CONV | *PROT | 8–10 h / 10–12 h / 12 h+ | 32 (10) / 41 (19) / 11 (4) | 15.6 / 22.0 / 0% | 2.50 / 2.26 / 1.84 | 4c / 4c / 2c |
| D28_OPEN | *PROT | 12 h+ | 374 (85) | 84.5% | 3.12 | 6c |

Reading:

- **Standard legs are tight at every horizon observed.** That includes D28_OPEN's standard legs at 12 h+ (0% wide).
- **Inside T−6h on Dec 27, *PROT legs cost 1.7–2.0% per leg with no horizon slope.** That's CLA-303's structural Protected premium, about 1.8c on the ask over the twin mid [V].
- **D28_OPEN's *PROT books at 4:32 AM PT and 12 h+ cost 3.1% per leg and were 84.5% wide.** Two hours later, D28_CONV's *PROT books at 8–12 h were 16–22% wide at 2.3–2.5%. D28_CONV's legs sit at a much lower price (median ask 78c against 94c), so this isn't a clean like-for-like comparison. It does show that the D28_OPEN width was not a fixed property of the slate.

### 3.2 Leg count, not the clock, drove D28_OPEN's loss at the mid [M]

For each ticket, Σ ln(ask/anchor) = H, so EV at the mid = (fill ÷ posted) × e^(−H). Anchor = mid when bid ≥ 30c (all D28 bids are recorded and ≥ 30c).

| Ticket | Legs | *PROT | Posted | Fill | Fill ÷ posted | H | e^(−H) | EV/$1 at mid, before fee | EV/$1 at mid, all-in |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| D28_OPEN_50X | 83 | 63 | 91.5x | 101.0x | 1.10 | 2.20 | 0.111 | $0.12 | $0.12 |
| D28_OPEN_100X | 89 | 68 | 168.4x | 175.4x | 1.04 | 2.35 | 0.095 | $0.10 | $0.09 |
| D28_OPEN_250X | 99 | 75 | 493.8x | 400.0x | 0.81 | 2.63 | 0.072 | $0.06 | $0.05 |
| D28_OPEN_500X | 107 | 83 | 1,312x | 158.7x | 0.12 | 2.91 | 0.054 | $0.01 | $0.01 |
| D28_OPEN_1000X | 112 | 85 | 2,515x | 1,000x | 0.40 | 3.01 | 0.049 | $0.02 | $0.02 |
| D28_CONV_50X | 16 | 9 | 71.7x | 62.5x | 0.87 | 0.28 | 0.757 | $0.66 | $0.62 |
| D28_CONV_100X | 18 | 11 | 169.4x | 108.7x | 0.64 | 0.29 | 0.746 | $0.48 | $0.45 |
| D28_CONV_250X | 20 | 11 | 374.1x | 175.4x | 0.47 | 0.32 | 0.723 | $0.34 | $0.32 |
| D28_CONV_500X | 26 | 26 | 659.0x | 454.6x | 0.69 | 0.61 | 0.545 | $0.38 | $0.35 |
| D28_CONV_1000X | 27 | 27 | 1,352x | 769.2x | 0.57 | 0.63 | 0.533 | $0.30 | $0.28 |

Stake-weighted EV per $1 all-in: **D28_OPEN $0.058; D28_CONV $0.404** (at the ask: $0.65 and $0.61).

**Decomposition** for the two 100X rungs:

| | ln-points |
|---|---:|
| ΔH | 2.352 − 0.293 = 2.06 |
| From count: (89 − 18) × 2.64% | 1.87 (91%) |
| From width: 18 × (2.64% − 1.63%) | 0.18 (9%) |

**Counterfactuals for D28_OPEN_100X:**

- **Same 89 legs at Dec 27 in-window widths** (68 *PROT at about 1.85%, 21 standard at about 0.7%): H ≈ 1.41, e^(−H) ≈ 0.25, EV ≈ $0.25 before fee.
- **Same widths, 18 legs:** e^(−H) ≈ 0.62.

**The fix that matters is a hidden-spread budget per ticket.** That means fewer, cleaner legs, or two half tickets (CLA-670: two half tickets +67% EV over one long [V]). The clock comes after that.

Budget arithmetic: keeping Π(anchor/ask) ≥ 0.70 means H ≤ 0.357. Maximum legs by hidden spread per leg:

| Hidden spread per leg | Max legs |
|---|---:|
| 0.7% (standard) | 51 |
| 1.2% | 30 |
| 1.85% (*PROT, in window) | 19 |
| 2.64% | 13 |
| 3.1% | 11 |

### 3.3 Horizon vs hour of day [M]

NBA/NHL tracker rows at ask 85–99c, pre-tip (`q_w.jsonl`). Cells show 5c+ wide share; rows are minutes before start, columns are Pacific hour of the quote. The tracker logs nothing before 6 AM PT, so D28_OPEN's 4:32 AM placement falls outside every cell here.

| Horizon | Before 7 AM | 7–9 AM | 9 AM–noon | Noon+ |
|---|---|---|---|---|
| < 1 h | — | 0% (42) | 10.5% (220) | 6.9% (5,583) |
| 1–4 h | 19.4% (124) | 2.9% (207) | 1.3% (912) | 3.4% (10,037) |
| 4–8 h | 12.8% (452) | 7.8% (2,154) | 3.8% (7,945) | 4.2% (3,555) |
| 8–12 h | 24.2% (2,773) | 14.5% (6,190) | 6.4% (1,657) | — |
| 12–24 h | 21.8% (735) | 21.0% (186) | 0% (119) | 37.3% (5,028) |
| 24 h+ | 48.4% (258) | 59.0% (407) | 50.5% (275) | 85.8% (2,051) |

Split sample (first half / second half of December), with hidden spread = mean ln(ask ÷ mid):

| Horizon | Hour | Rows | Hidden % | 5c+ first half | 5c+ second half |
|---|---|---:|---:|---:|---:|
| < 1 h | 9 AM+ | 5,803 | 1.60 | 4.8% | 8.9% |
| 1–4 h | 9 AM+ | 10,949 | 1.21 | 1.9% | 4.6% |
| 1–4 h | before 9 | 331 | 1.68 | 22.3% | 0.5% |
| 4–8 h | 9 AM+ | 11,500 | 1.23 | 3.6% | 4.4% |
| 4–8 h | before 9 | 2,606 | 1.71 | 11.8% | 3.6% |
| 8–12 h | 9 AM+ | 1,693 | 1.41 | 7.1% | 4.4% |
| 8–12 h | before 9 | 8,963 | 1.96 | 20.2% | 11.9% |
| 12 h+ | 9 AM+ | 7,473 | 4.68 | 54.6% | 40.0% |
| 12 h+ | before 9 | 1,586 | 2.73 | 24.7% | 43.8% |

Reading:

- **12 h+ is consistently expensive** (2.7–4.7% hidden; 25–55% wide in both halves). DEFER.
- **8–12 h costs 1.4–2.0% per leg.** The before-9 AM effect there holds in both halves (20.2 → 11.9% against 7.1 → 4.4%). WARN, and let the ticket budget decide.
- **T−8h to T−1h is flat at 1.21–1.23% from 9 AM on**, the cheapest region on the board. The before-9 AM penalty at 1–8 h does not persist into the second half. It's logged as telemetry, not a rule.
- **Inside T−1h** costs 1.60% and was getting wider in the second half (8.9%). Allowed down to T−10 min, with the budget applied.
- NCAAB (Dabble only) is 8–94% wide in every cell, and 41% wide before 7 AM even at 1–4 h.

### 3.4 Building early costs money, not accuracy [M]

First tracker quote (`h = F`) per leg, mid 0.85–0.99, excluding NCAAB, graded Dec 3–25 (`hz679.jsonl`). The SE is clustered by game. The walk-forward offset for each date is the mean (y − mid) of the same cell on earlier dates, clipped to [0.5, 0.995].

| First quote at | Legs | Games | Hit − mid | SE | WF test legs (days) | WF Brier change | Days better |
|---|---:|---:|---:|---:|---:|---:|---:|
| 12 h+ | 2,298 | 48 | −1.0 pp | 0.6 | 2,253 (11) | +22e-5 (worse) | 7 of 11 |
| 8–12 h | 2,520 | 148 | +1.1 pp | 0.6 | 2,272 (13) | −3e-5 (null) | 6 of 13 |
| inside 8 h | 3,048 | 186 | +0.5 pp | 0.6 | 3,022 (17) | +46e-5 (worse) | 7 of 17 |

The same legs were also scored against their last pre-tip mid. The first-quote mid's Brier matched the last mid's in every band:

| Horizon, hour | First-quote mid Brier | Last mid Brier |
|---|---:|---:|
| 12 h+, 9 AM+ | 0.0963 | 0.0956 |
| 8–12 h, before 9 AM | 0.0766 | 0.0770 |
| 4–8 h, 9 AM+ | 0.0801 | 0.0798 |

Hit rate by cell sits 89.1–91.6% against mids of 90.1–90.7%. **No timing cell earns a veto or a boost at t ≥ 3, and walk-forward recalibration never beats the raw mid.** The window rule is therefore a pure cost rule, promoted on pricing evidence (E1), not hit-rate evidence. This replicates CLA-648 on a different cut [V].

What this panel cannot see: late scratches. The tracker stops quoting a player within about 15 minutes of an Out stamp [V CLA-114]. An early build's main accuracy risk is news after build, which is why v2 re-checks injury tier and teammate news at the re-read, not just at build.

### 3.5 Clock integrity: D28_CONV carries the +3 h Kalshi fallback [M]

| Game | D28_OPEN `start_utc` | D28_CONV `start_utc` | Shift |
|---|---|---|---:|
| NYG@DET (NFL MNF) | 01:15Z | 04:15Z | +3.00 h |
| CLE@BOS (NBA) | 01:10Z | 04:00Z | +2.83 h |
| NOP@TOR (NBA) | 00:40Z | 03:30Z | +2.83 h |
| NHL 7 PM ET games | 00:10Z | 03:00Z | +2.83 h |

- **All 107 D28_CONV ticket-legs are shifted** (`shift_h ∈ {2.83, 3.00}`). The true first start was 566 min after placement (T−9.4 h); the recorded one was 736 min.
- **The Dec 27 records are correct.** SNF JAC@DAL 01:20Z, SF@KC 21:25Z, TEN@LV 21:05Z; NHL within 10 min of the Odds API time. D28_OPEN is correct.
- **The code** [V, as of 07:10 PT Dec 28]:
  - `prewarm_pool.py:253` reads Kalshi `occurrence_datetime`.
  - `:1160–1166` overrides it with the Odds API commence time when one matches. Otherwise it sets `start_source = "kalshi_occurrence_datetime(unreliable)"`.
  - **The placement records drop `start_source`.** It's absent from every D28 leg record.
  - The placer is unchanged since Dec 26 20:45 (1,116 lines). It never recomputes phase from the clock: `count_live_games` reads the pool's `phase` (`fast_parlay_placer.py:514–526`).
- **The builder that made D28_CONV is unidentified** [U]. `data/prewarm_pool/latest_pool.json` was last written at 04:31, and D28_CONV's legs carry fresh derived sharp values (age 0.7 min). Either way, the override didn't happen.
- **Consequence.** With a fallback clock, the "starts within 10 min" and "game started" checks fail open for about 3 h after a real start, which is exactly the in-play leak CLA-641 measured (−4.1 pp vs ask, −10 pp in the first 20 minutes [V]). CLA-673 reports 58 in-game legs leaking via the pool clock [V]. The window rule fails the other way (it thinks the ticket is 3 h earlier than it is), which is safe but wrong.

**v2 rule.** A start is trusted only when its source is the Odds API commence time, the tracker tip or ESPN. A Kalshi-occurrence start is replaced by a trusted start for the same `game_key` from any cached source. If none exists, the leg's clock is NOT_EVALUATED and the ticket DEFERs: fail closed.

### 3.6 The sharp feed at RFQ time is derived only [M]

All Dec 28 ticket-legs with a non-null `sharp_p`:

| Wave | Sharp source | Ticket-legs (unique) | sharp − ask, median (range) | `sharp_age_min` max |
|---|---|---:|---|---:|
| D28_CONV | `odds_api_spreads:ml_margin_model` | 14 (8) | +5.6 pp (+3.2 to +6.6) | 0.7 |
| D28_CONV | `odds_api_derived_team_total:main_6.0 / 6.5` | 9 (6) | +4.2 / +4.8 pp (+2.1 to +4.9) | 0.7 |
| D28_OPEN | `odds_api_spreads:ml_margin_model` | 34 (9) | +1.0 pp (−1.4 to +4.0) | 0.0 |
| D28_OPEN | `odds_api_derived_team_total` (NHL 6.0/6.5) | 42 (10) | +1.3 to +2.1 pp | 0.0 |
| D28_OPEN | `odds_api_derived_team_total` (NBA 219–230, NFL 50.5) | 40 (8) | −0.5 to −4.8 pp | 0.0 |

- **No placed leg had a direct book price for its own Kalshi line.** None of the *PROT player floors had any sharp price.
- **D28_CONV's team legs were all priced 2–7 pp under the derived value.** This is selection on a derived "edge", which CLA-204/284/668 say loses to the mid [V]. v2 logs it as `DERIVED_LEVEL_GAP` and never boosts on it.
- **D28_OPEN's NBA derived team totals sat 2.4–4.8 pp under the ask on 30 ticket-legs.** Under CLA-639 v1's rule (sharp_now − sharp_at_quote ≤ −4 pp → SWAP), whether they tripped would depend on what the caller passed as "at quote". A level gap is not steam.
- **`sharp_age_min` of 0.0–0.7 is cache age** [V CLA-635], not the book's update time.

**v2 steam definition.**

```
steam_pp       = sharp_now − sharp_at_build        same derivation; both reads from the book's own last_update
kalshi_move_pp = mid_now − mid_at_build
unabsorbed_pp  = steam_pp − kalshi_move_pp
```

- Movement of the underlying main line counts. The level of a derived price does not.
- Missing or stale reads → NOT_EVALUATED, never PASS.

---

## 4. Integration specification v2 (`cla679.rfq_live_gate.v2`)

### 4.1 Timeline per wave [H, thresholds from §3 and the cited briefs]

| Clock (true start of each leg) | Step | Inputs | Staleness / integrity check | Action |
|---|---|---|---|---|
| Pool build, any time | **Clock resolve** | Odds API commence, tracker tip, ESPN scoreboard | `start_source` must be trusted; Kalshi occurrence is replaced or the leg is NOT_EVALUATED | Write `start_source`, `shift_min` on every leg and keep them through to the placement record |
| > T−12 h | Opener log only | Odds API h2h/spreads/totals (us + eu), 5M plan | Book `last_update` per book, 3+ books | Store main-line references per game. **No RFQ** (hidden spread 2.7–4.7%) |
| T−12 h to T−8 h | Optional build | As below | Same | WARN; RFQ only if the ticket passes the hidden-spread budget (1.4–2.0% per leg here) |
| **T−8 h to T−1 h** | **Preferred build + RFQ** | Pool ≤ 15 min old, Kalshi side ask/bid, ESPN injury snapshot ≤ 180 min, derived sharp from fresh main lines | Missing bid → NOT_EVALUATED; *PROT anchor = own mid, or the standard twin mid when its quote is fresh [V CLA-303] | Rank by kappa with the mid as p [V CLA-360]; fill to target under the hidden-spread budget; split into two tickets if needed |
| Every 5 min from T−8 h | Steam / news tracker | Odds API main lines every 5 min; player props per event for candidate players; ESPN snapshots | Book `last_update` ≤ 20 min (game), ≤ 60 min (prop) | unabsorbed ≤ −4 pp → REQUOTE, wait 20 min (Kalshi lags 10–20 min [V CLA-114]), re-read; still ≤ −4 → SWAP the player or game, never a tighter rung. ≤ −2 → FLAG. Favourable → log only |
| Before RFQ | News | ESPN tier, official reports | Snapshot ≤ 180 min, else NOT_EVALUATED (fail closed on *PROT floors → REQUOTE) [V CLA-650 fail-open defect] | Out/Doubtful at any age → SWAP; Questionable → REQUOTE (confirm); teammate Out since build → REQUOTE at the new mid (teammate floors move [V CLA-114, SCR-1]) |
| RFQ (≤ 90 s) | Quote | Makers | — | REFUSE if quote < 0.5 × target, < 0.5 × plateau-capped curve, or dominated (a lower-target sibling quoted *before* this one filled at ≥ this quote) |
| Accept − 15 s | **Re-read** | GET every leg's market; recompute in-play from the trusted clock; re-check injury tier | Re-read covers **every** leg and is ≤ 15 s old | Any ask moved ≥ 2c, any leg started, any new Out → DEFER, rebuild, re-RFQ |
| T−10 min to start | No placement | — | — | BLOCK legs inside 10 min (trusted clock only) |
| In play | Research only | Score feed ≤ 60 s, Kalshi ladder | Stale-score trap [V CLA-124] | Live legs UNMODELED; a pregame ticket holding a started leg → REFUSE |
| Post-fill | Audit | Fill, chosen quote, receipts | — | Shadow row (§7); post-mortem tags (§5) |
| Dabble | 16-leg slip | Kalshi mids as leg probability | Same news and steam layers; NHL slates finalize after ~2:30 PM PT goalie reports | Exactly 16 legs or REFUSE |

### 4.2 Gate logic (pseudocode)

```
LEG (venue kalshi unless noted):
  B: sport not core-6 -> BLOCK; NCAAB and venue == kalshi -> BLOCK
     player YES prop without *PROT -> BLOCK; player NO (incl. 2D/3D PROT series) -> BLOCK
     *PROT YES and ask < 0.96 - EPS -> SWAP ("switch player, never a tighter rung")
  C: start = trusted_start(leg, lookup)          # odds_api_commence | tracker_tip | espn
     start is None -> NOT_EVALUATED
     m = (start - now) in minutes (unrounded)
     m <= 0 and pregame ticket -> BLOCK; m < 10 + EPS -> BLOCK
  W: bid missing -> NOT_EVALUATED; bid > ask -> BLOCK (crossed)
     spread_c = round(100 * spread, 6); spread_c >= 5 -> BLOCK
     anchor = mid if bid >= 0.30 else ask (flag EMPTY_BOOK)
     hidden = ln(ask / anchor)
  N (player legs): snapshot missing or > 180 min -> NOT_EVALUATED (*PROT YES -> REQUOTE)
     tier Out/Doubtful -> SWAP; Questionable -> REQUOTE; teammate_out_since_build -> REQUOTE
  S: reads missing or stale -> NOT_EVALUATED (booster legs -> REQUOTE)
     u = (sharp_now - sharp_at_build) - (mid_now - mid_at_build)        # pp
     u <= -4 + EPS -> REQUOTE if waited < 20 min else SWAP
     u <= -2 + EPS -> FLAG; u > 0 -> log only
     derived level gap -> log DERIVED_LEVEL_GAP (never used)
  K: mid_at_build - mid_now >= 0.05 - EPS -> REQUOTE

TICKET:
  build_verdict = REBUILD if any B-layer SWAP/BLOCK else BUILD_OK
  live_verdict  = first match of:
    REFUSE  : any leg started on a pregame ticket; quote < 0.5 x target; quote < 0.5 x curve; dominated rung
    DEFER   : any clock NOT_EVALUATED; any leg with m > 720; earliest m < 10; any REQUOTE leg;
              re-read missing, older than 15 s, not covering every leg, or any ask moved >= 2c;
              Dabble NHL slate before 14:30 PT
    TRIM    : H = sum(hidden) > -ln(0.70) = 0.357; posted > 3,000x
    WARN    : earliest m > 480; EV/$1 at mid all-in < 0.30; any FLAG; any non-booster NOT_EVALUATED
    ACCEPT_OK
  verdict = REBUILD if build_verdict == REBUILD else live_verdict
  Dabble: exactly 16 legs else REFUSE; no RFQ / budget / quote checks

TRIM PLAN: drop legs in descending ln(ask/anchor) / (-ln ask) while posted >= target;
           if H still > budget, split into two tickets (CLA-670).
EV/$1 all-in = quote_mult x prod(anchor) x (1 - fee / stake)
```

### 4.3 What boosts and what never boosts (unchanged in spirit from CLA-639)

- **Never boost on:**
  - steam toward the leg, which passes through at weight 1.0 [V CLA-655];
  - a derived sharp level above the ask (§3.6);
  - "fill beat posted", which signals a wide book;
  - an early build.
- **Positive selection stays as it was:**
  - kappa rank with the mid as p;
  - *PROT YES at 96c+ (CLA-648: 47 of 47 at any timing [V]);
  - independent tail-total NO boosters at 85–90c+ outside NCAAB;
  - SCR-1 teammate floors after a scratch, as a shadow lead only.

---

## 5. Impact on each priority

| Area | What this follow-through finds | v2 rule (shadow) |
|---|---|---|
| **Protected star floors (*PROT YES)** | The width problem is a *PROT problem (§3.1). D28_CONV placed 84 *PROT legs, all under 96c (median 78c). The 96c+ class is 47/47 at any timing [V CLA-648] | Keep *PROT mandatory; SWAP under 96c to another player; anchor on own mid or the fresh standard twin mid; fail closed on a missing injury snapshot (REQUOTE) |
| **Right-tail breakouts** | No new evidence; not a live class under the standing orders | Log only |
| **Independent extreme tail-total / spread boosters** | The only legs with a "sharp" price, and it is always derived (§3.6) | Steam = change in the derived value from fresh main lines; level gap never used; missing reads → REQUOTE; NCAAB stays off Kalshi |
| **Dabble 16-leg accuracy** | Early mids are as accurate as late mids (§3.4), so a Dabble slip can be drafted early. NCAAB width doesn't matter on Dabble (no RFQ), but NCAAB mids from wide books are noisier [V CLA-637 one-sided trap] | Exactly 16; same N/S/K layers; one-sided books (bid < 30c) anchor on the ask and rank last; NHL finalize after ~2:30 PM PT |
| **Combo multiplier efficiency** | Leg count × hidden spread is the main lever (§3.2); window T−8 h to T−10 min, 12 h+ deferred (§3.3); a 4 AM build is outside any measured cell | Hidden-spread budget H ≤ 0.357; trim by hidden cost per log-multiple; split into two tickets; KNEE trim; DOMINATED_RUNG on quote-time order |
| **Pre-bet / post-mortem audit** | Placement records drop `start_source` and keep cache-age sharp stamps; every Dec 27–28 record shows audit BLOCK yet was placed | Write the v2 shadow row beside every receipt. Post-mortem tags: `CLOCK_UNTRUSTED`, `BUILD_DEFECT_PROT96`, `BUILD_DEFECT_SO`, `HIDDEN_BUDGET_EXCEEDED`, `EARLY_12H`, `DERIVED_EDGE_SELECTED`, `STEAM_UNABSORBED`, `NEWS_AFTER_BUILD`, `IN_PLAY_ON_PREGAME`, `DOMINATED_RUNG`, `OTHER` |

---

## 6. Thresholds v2 (changes from CLA-639 v1 in bold)

| Constant | v1 | v2 | Evidence |
|---|---|---|---|
| Spread BLOCK | 0.045 float | **5c on `round(100×spread, 6)`** | desk-check #8; 5c+ legs −7 pp vs ask [V CLA-461] |
| Missing bid | BLOCK | **NOT_EVALUATED (never "wide", never "tight"); hidden budget on known legs; ticket WARN** (the port's choice, `PORT_NOTES.md`; live placer reads always carry bids, so this affects replays) | desk-check #5 |
| Missing start | FLAG | **NOT_EVALUATED → DEFER**; Kalshi occurrence untrusted | §3.5 |
| Build window | T−4 h to T−1 h | **T−8 h to T−10 min preferred; 8–12 h WARN; > 12 h DEFER (any leg)** | §3.3 (1.21–1.23% flat from T−8 h to T−1 h) |
| Wide book DEFER | 2.0% per leg or 25% wide | **Ticket budget H ≤ −ln 0.70 = 0.357** | §3.2; v1 rule was dead logic (desk-check #17) |
| Steam ≥ 4 pp against | SWAP | **REQUOTE, wait 20 min, then SWAP if still unabsorbed** | CLA-114/640/670 [V] |
| Steam input | `sharp_p` with cache age | **Change in the same derivation, book `last_update` ≤ 20/60 min** | §3.6; CLA-635 [V] |
| Injury snapshot missing | silent pass | **NOT_EVALUATED; *PROT YES → REQUOTE** | desk-check #12; CLA-650 [V] |
| Out/Doubtful stale snapshot | pass with flag | **SWAP at any age** | desk-check #12 |
| Re-read | 15 s, 2c | 15 s, 2c, **must cover every leg; recompute in-play; re-check injury tier** | desk-check #15 |
| Dominated rung | sibling within +5 s | **Sibling quote created before this quote** | desk-check #18 |
| EV warn | $0.30 before fees | **$0.30 all-in** (fee 6.4–6.5%) | §2 |
| PROT_MIN_ASK, EMPTY_BID, MIN_START, KNEE, Kalshi drop | 0.96, 0.30, 10 min, 3,000x, 5c | unchanged, with EPS on every comparison | [V] |

---

## 7. Shadow-output schema (`cla679.rfq_live_gate.v2`)

One JSON line per candidate ticket, beside the pre-bet receipt. It never gates until promoted. The ticket-level values are the real D28_CONV_100X placement fields: H, Π, quote, posted, fee, all-in EV, true first start and share over 12 h, with the clock resolved from D28_OPEN's Odds API starts. The `counts`, the reason wording, `shift_min` (170 or 180 by game) and the single leg row are illustrative. Per-leg rows are abbreviated.

```json
{
  "schema": "cla679.rfq_live_gate.v2", "mode": "shadow", "promotes": false,
  "as_of_utc": "2026-12-28T14:43:34Z", "slate_date": "2026-12-28", "wave": "D28_CONV",
  "ticket_id": "D28_CONV_100X", "venue": "kalshi",
  "verdict": "REBUILD", "build_verdict": "REBUILD", "live_verdict": "DEFER",
  "reasons": [
    {"layer": "B", "state": "SWAP", "text": "11 *PROT YES legs under 96c (switch player, never a tighter rung)"},
    {"layer": "C", "state": "NOT_EVALUATED", "text": "recorded start_utc is Kalshi occurrence (+2.83..3.00 h); trusted start resolved from odds_api_commence"},
    {"layer": "C", "state": "DEFER", "text": "1 leg more than 12 h from its start (MIN@DEN)"},
    {"layer": "S", "state": "FLAG", "text": "DERIVED_LEVEL_GAP on 7 team legs (+2.1..+6.6 pp vs ask); not a steam read"},
    {"layer": "R", "state": "DEFER", "text": "no re-read within 15 s of accept"}
  ],
  "counts": {"PASS": 0, "FLAG": 7, "NOT_EVALUATED": 18, "REQUOTE": 0, "SWAP": 11, "BLOCK": 0},
  "clock": {"start_source": "kalshi_occurrence_datetime(unreliable)", "trusted": false, "resolved_from": "odds_api_commence", "shift_min": 170},
  "window": {"m_first_true": 566, "share_over_12h": 0.06, "hour_pt": 6.7},
  "hidden": {"H": 0.293, "budget": 0.357, "pi_anchor_over_ask": 0.746},
  "quote": {"target": 100, "quote_mult": 108.7, "curve_mult": null, "posted": 169.35},
  "fee_over_stake": 0.0649, "ev_per_dollar_mid_allin": 0.448,
  "legs": [{"ticker": "...", "side": "yes", "layer_states": {"B": "SWAP", "C": "PASS", "W": "PASS", "N": "PASS", "S": "NOT_EVALUATED", "K": "NOT_EVALUATED"},
            "anchor": 0.785, "hidden": 0.0191, "m_true": 596, "steam_pp": null, "unabsorbed_pp": null, "swap_constraint": "different player, same stat, mid >= original - 0.5c"}]
}
```

Required leg inputs, all decision-time:

- `ticker, series, side, sport, venue, side_ask, side_bid`
- `start_utc, start_source, game_key`
- `injury_tier, injury_snapshot_age_min, teammate_out_since_build`
- `sharp_kind (direct|derived|none), sharp_now, sharp_at_build, sharp_book_last_update_min`
- `mid_at_build, mid_now, waited_min`

Required ticket inputs: `stake, fee, target_multiple, quote_mult, quote_created_ts, posted, siblings[{target, quote_mult, quote_created_ts}], reread{age_s, asks{ticker: ask}}, live_ticket`.

---

## 8. Replay of v2 on 72 tickets (no outcomes read) [M]

The jq replay of the ticket layer (`v2_replay_67.json` for CLA-639's 67, plus the 5 D28_CONV rows computed in §3.2 and §3.5) splits the verdict into two layers.

**Build layer:**

| Build verdict | Tickets | What it means |
|---|---:|---|
| REBUILD_SO (standing order: player NO or YES prop without *PROT) | 24 | All Dec 26 non-*PROT waves and the D27_NBA_NO90 tickets |
| REBUILD_PROT96 (*PROT YES under 96c) | 48 | 43 of CLA-639's tickets plus all 5 D28_CONV |
| BUILD_OK | **0** | — |

**Live layer** (evaluated on every ticket, as if the build were fixed; worst reason shown):

| Live verdict | Tickets | Notes |
|---|---:|---|
| REFUSE_QUOTE | 9 | Quote under 0.5 × target (6) or dominated (4 tickets; desk-check #19) |
| REFUSE_INPLAY | 1 | D26LATE_BIG_PROT_5 |
| DEFER (tipping or clock) | 2 + 20 | 20 tickets have no start time (Dec 26) |
| WIDTH_NOT_EVALUATED | 7 | Dec 26 tickets with no bids |
| TRIM_HIDDEN_BUDGET | 28 + 2 | H > 0.357; includes 4 D28_OPEN tickets (Π anchor/ask 0.05–0.11; D28_OPEN_500X is REFUSE_QUOTE first) and D28_CONV_500X/1000X (0.54, 0.53). Under the per-leg "any leg > 12 h" rule, all 5 D28_OPEN tickets would DEFER first (90–93% of legs beyond 12 h) |
| WARN only (8–12 h) | 3 | D28_CONV_50X/100X/250X with the resolved clock. With the recorded clock they show DEFER_EARLY; with the "any leg > 12 h" rule (6–15% of legs) they DEFER until about 7:40 AM PT |
| ACCEPT_OK | 0 | — |

**The bottleneck is the builder, not the RFQ.** If the builder honoured the standing orders and the *PROT ≥96c rule, the live layer's main job would be the hidden-spread budget. That is a leg-count rule.

Caveats on the replay:

- The 67-ticket window flag uses the earliest leg only. The Python spec uses the share of legs beyond 12 h, which is stricter.
- No steam, news or re-read inputs exist on disk for these tickets, so those layers are NOT_EVALUATED throughout. That's honest, but it means the replay tests only the build, clock, width, budget and quote layers.

---

## 9. Prototype and tests

All files are in `research/claude_architect/reports/CLA-679_scripts/`:

- **`desk_check_cla639.md`** — 26 findings on the v1 port, with file:line, severity and fix. Read-only; produced by a separate reviewer agent.
- **`cla679_rfq_live_gate_v2.py`** (stdlib, pure functions) and **`test_cla679_rfq_live_gate_v2.py`** (unittest), written to the §4.2 spec. **Unexecuted:** python is refused in this runner. Run them with `python3 -m unittest test_cla679_rfq_live_gate_v2` from that folder before any use. `PORT_NOTES.md` records the spec ambiguities the port resolved.
- **`README.md`** — every jq program body used in this report (21 programs), with input, output and check values. It also flags that the `ev_mid_net` column printed during analysis used a wrong fee formula. The report's tables use the corrected all-in formula (D28_CONV_100X $0.448, not $0.414).
- **Sizes and test count:** the port is 499 lines and the test file 338 lines, with 54 tests traced by hand at every threshold boundary but not run.

The port's review of my jq replay raised six points:

| Point | Status |
|---|---|
| The window flag uses only the earliest leg | Already in the §8 caveat. The port uses the per-leg rule |
| The replay uses the recorded clock | Correct only because the 67 tickets' clocks are true (§3.5). D28_CONV is handled with the resolved clock |
| No news, steam or re-read layer | A faithful replay would DEFER every ticket not already REBUILD or REFUSE |
| REFUSE_QUOTE merges floor and dominated | Yes; the dominated rung covers 4 tickets |
| REBUILD_SO could hide *PROT-under-96c tickets | Not on this data: 0 tickets have both. 43 tickets have *PROT YES under 96c, 24 have a standing-order breach, and the two sets don't overlap |
| Missing-bid precedence | Aligned in §6 |

---

## 10. Experiments for an order-authorized session (pre-registered; not run)

Each RFQ is an outward action. Run these only after Blaine approves them: $5 target-cost RFQs, deleted without accept, every result logged in `multiple_testing_ledger.jsonl`. E1–E5 carry over from CLA-639; E1 is amended.

| ID | Design | Primary metric | Decision |
|---|---|---|---|
| E1′ timing × hour ladder | One fixed 8-leg *PROT YES ≥96c + independent booster ticket, quoted at 6 AM, 9 AM, noon and T−1 h for an evening slate, on 5+ slates | ln(quote ÷ Π anchor) and Σ ln(ask ÷ anchor) by cell, slate-clustered | Keep "> 12 h DEFER, 8–12 h WARN" if 12 h+ costs ≥ 1% per leg more than T−8 h to T−1 h with t ≥ 3 |
| E6 clock audit (no RFQ needed) | Every pool build and placement record writes `start_source` and `shift_min` | Share of legs with an untrusted clock | Target 0; any non-zero share on a placed ticket is a defect |
| E7 direct prop steam | Odds API player props per event every 5 min for candidate *PROT players; Kalshi side mid logged every minute after any book move ≥ 2 pp | Catch-up time; forward hit − mid for unabsorbed vs absorbed legs | Promote REQUOTE → SWAP only if unabsorbed legs under-hit the mid by ≥ 3 pp, forward t ≥ 3 |
| E8 leg-count split | The same candidate list built as one ticket at target T and as two tickets at √T each | EV at the mid all-in per $1 | Promote the split if two tickets beat one by ≥ 20% with t ≥ 3 across 20+ pairs |

---

## 11. Promotion criteria

A rule moves from shadow to binding only when all of these hold:

1. Blaine has seen it and said yes. No live code changes before that.
2. **Leg-level rules** (news SWAP, steam REQUOTE/SWAP, width BLOCK): forward t ≥ 3.0 on post-registration data, paper-tested on single contracts first, with no lower hit-vs-mid on any core-6 sport with n ≥ 100.
3. **Cost rules** (window, hidden-spread budget, split, trim, dominated rung, re-read): E1′/E8/E5/E2 evidence on ln(quote ÷ Π anchor) at t ≥ 3. Hit-rate evidence is not required, because §3.4 shows the rules don't change accuracy.
4. **Integrity rules** (trusted clock, NOT_EVALUATED fail-closed, `start_source` carried to the record): these only refuse on unknowns and never select legs, so they need Blaine's yes but no t-stat.
5. Every tested variant is counted: 7 new entries in `CLA-679_scripts/multiple_testing_ledger.jsonl`. Dec 27+ results stay sealed until Backtest 05 permits, and one untouched holdout is kept.
6. No rule may force a tighter rung, drop *PROT, turn off Protected Picks, or change Dabble's 16-leg count.

---

## 12. Not verified

- Which builder produced D28_CONV, and why its clock wasn't overridden while its derived sharp values were fresh.
- Who authorized the 23 post-override tickets (18 per CLA-639, plus D28_CONV's 5).
- Width before 6 AM PT. The tracker logs nothing then, so D28_OPEN's 4:32 AM books have no panel comparison.
- *PROT width by horizon on more than three slates. The *PROT-specific rows here are Dec 26–28 placement legs only, plus CLA-673's NBA 96c panel [V].
- Direct book prop prices for any placed leg. None exist on disk.
- Whether makers use any external feed. GB-145 is still the only RFQ log.
- MLB and NCAAF: no placed or tracker legs in these panels.

## 13. Files

All in `research/claude_architect/reports/CLA-679_scripts/`:

- **Extracts:**
  - `v1_ticket_cov.json` (per-ticket coverage)
  - `d28_legs.jsonl` (597 D28 ticket-legs with recorded and true clocks; placement fields only)
  - `d28_ticket_pi.json`
  - `q_w.jsonl` (132,023 tracker width rows)
  - `hz679.jsonl` (39,713 graded horizon rows with PT hour; pre-Dec 27)
  - `v2_ticket_inputs.jsonl`, `v2_replay_67.json`
- **Review and ledger:** `desk_check_cla639.md`, `multiple_testing_ledger.jsonl`.
- **Prototype (unexecuted):** `cla679_rfq_live_gate_v2.py`, `test_cla679_rfq_live_gate_v2.py`, `PORT_NOTES.md`, `README.md` (jq programs).
