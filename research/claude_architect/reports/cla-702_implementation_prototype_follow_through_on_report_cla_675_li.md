# CLA-702 — Implementation prototype: follow-through on CLA-675 (Live and sharp-market integration × Gap context), pass 2

**Worker:** Claude Architect, Worker 7 · **Date:** 2026-12-28, 07:36 AM PT onward
**Builds on:** `cla-675_live_and_sharp_market_integration_follow_through_on_report_c.md` (pass 1: staleness curve, drop hazard, width-band placer gap, gate spec `cla675.gate_leg.v2`, unexecuted `gate675.py`). Also uses CLA-686 (the path-clock trap), CLA-688 (its gate walk-forward, which I do not repeat) and CLA-691 (NCAAB mid calibration).
**Scope:** NBA, NFL, NHL, NCAAB, NCAAF, MLB only. The inputs contain no soccer, tennis or UFC rows, and the gate blocks any non-core sport (`BLOCK_SPORT_NONCORE`).
**Compliance:** research, spec and prototype only. I placed no bets, sent no RFQs, opened no SQLite or `-wal`/`-shm` file, edited no production code, restarted nothing, and did not commit or push. I read no outcome for any game on or after 2026-12-27: `CLA-675_scripts/paths.jsonl` ends with Dec 26 tips, and `CLA-453_scripts/legs453.jsonl` covers Dec 3–26 slates.
**Method:** `python3` is refused in this runner, so every number here comes from inline `jq` that actually ran. The jq gate stage `programs/stage_b_gate_v3.jq` is the **working prototype**: it ran on 8,924 real replay rows. `gate702.py` and `test_gate702.py` are a Python port and tests checked against the jq outputs. **They were not executed** (§8).
**Personas:** Devon built the replays. **[Maya]** notes are the red-team audit.

---

## 0. Bottom line

CLA-675 said "rebuild the screen after 120 minutes, qualify on the mid in a 5c book" but never measured three things. What do the rebuilt legs hit? What does the gate do to tickets we actually placed? Does a runnable gate reproduce the spec? This pass answers all three. It adds a runnable v3 gate with a shadow schema that the parlay builder, the Dabble 16 builder and the pre-bet audit can all read.

1. **Rebuilding the pool is free on accuracy and multiplies supply 1.5–2.5×. A stale screen over-claims by 1–2 pp (T1, 8,924–15,000 leg-screens, 20 slates).** I screened every slate at 8 AM, 11 AM and 2 PM PT and placed at the last pre-tip quote.
   - **Placing at the stale screen ask:** hit − screen ask is negative in **6 of 6** hour × window cells: −1.8 to −1.9 pp at 8 AM and −0.2 to −1.7 pp at 11 AM, with z down to −4.0 in training.
   - **Re-quoting the screened legs:** the legs that still pass sit within ±1.0 pp of their placement mid.
   - **Rebuilding at placement:** the legs that were not in the morning screen are calibrated too, at +0.7 / +0.5 / +1.0 / −1.2 pp for 8 AM test/train, 11 AM test and 2 PM train, all within about 1 SE.
   - **Supply:** a rebuild gives 240–420 qualifying legs per slate, against 120–265 that survive a re-quote. That headroom is what lets the switch-player rule (never a tighter rung) and exactly-16 Dabble slips work.
2. **On the 232 real Kalshi tickets placed Dec 3–26, the v3 rules would have dropped 52% of legs, and those legs carried 59% of misses (T2, 9,481 graded ticket-legs).**
   - Legs that pass the gate hit **87.6% against a mean ask of 87.8** (−0.2 pp).
   - Wide-book legs (6c+ width) hit **81.2 against 89.3 (−8.2 pp; −4.2 against the mid, SE 2.2)**.
   - `*PROT` YES legs under 96c hit **83.2 against 89.3 (−6.1 pp; −4.3 against the mid, SE 1.8)**.
   - Of the 231 losing tickets, **60 lost only on legs the gate drops**, carrying $130.50 of the $446.11 staked. That is an upper bound on rescues, not a profit claim (§4.3).
   - `*PROT` YES at 96c+ that passed the gate: **130 of 130 hit** (mean ask 98.1). This overlaps the earlier CLA-184 and CLA-686 samples.
3. **The v3 gate, replayed on 8,924 legs, is calibrated where it admits and catches the placer's worst leakage (T6, T7).**
   - KEEP: +0.27 pp against `p_leg` (SE 0.49, 2,863 legs). ADD_LATE: +0.22 (SE 0.59, 2,239 legs).
   - Placer-today admission (ask ≥ 0.90, width ≤ 8c) over-claims by −0.6 pp in test and −1.0 in training. v3 admits a set that hits **+1.0 pp higher in test** (94.4% against 93.4%) and +0.35 higher in training.
   - That is **0.16 fewer expected misses per 16 legs in test** (0.06 in training). P(16/16) rises from 0.336 to 0.397 in test, assuming independent legs.
   - Books wider than 5c that the placer admits hit **−9.0 pp (test, n 87) and −4.0 pp (train, n 112) against their ask**.
4. **New finding: the NCAAB `min(cal_p, mid)` placement cap drops good legs (T7b).** NCAAB legs whose mid clears the floor but whose `cal_p` does not hit **93.3% (train, 566 legs, +0.8 against the mid) and 92.8% (test, 321 legs, +0.2)**. That agrees with CLA-691: the mid-versus-model veto is wrong. The v3 stage keeps the cap behind a row switch `ncaab_calp_cap` so it can be replayed, and **the recommended value is false**. NCAAB still never goes on a live Kalshi ticket.
5. **Nulls (no rule built).**
   - **Placement clock hour in PT:** 12 sport × hour cells, all |z| < 1.8 (T4).
   - **Dabble 16 policy on the top-mid ranking:** stale, re-quote and rebuild give 15.69, 15.50 and 15.63 hits per slip over 16 slates, a tie (T5). Staleness bites in the 90–95c band, not at the 98–99c legs a top-mid ranker picks.
   - **R1b, the mid-floor rule:** the legs it drops hit about 90–92%, roughly their mid plus 1 pp. R1b is a **floor-compliance rule** (Blaine's probability floor applies to the mid), not an accuracy gain. On placed legs its ask-band proxy is −6.3 pp in training and +0.1 in test, which is unstable.

**Promotions: 0.** The v3 process gates (rebuild, 5c book, mid floor, 96c `*PROT` band at placement, no NCAAB, no live legs, no player NO and no non-`*PROT` YES on Kalshi) need Blaine's sign-off. They are re-check and exclusion rules on the established mid anchor, not probability offsets. **Multiple-testing ledger: about 165 looks this pass** (§9).

---

## 1. Inputs, clock and leakage controls

| Input | Rows | Role |
|---|---:|---|
| `CLA-675_scripts/paths.jsonl` | 32,356 legs (NBA 15,312 / NCAAB 14,615 / NHL 2,429), Dec 3–26 | Every pre-tip tracker quote `[t, ask, bid, cal_p, injury, proj_min, model_generated]` + outcome `y` |
| `CLA-453_scripts/legs453.jsonl` | 10,953 ticket-legs; 9,481 with ask and outcome; 232 graded tickets | Real placed Kalshi legs at placement: ask, bid, width, class (`PROT_FLOOR_YES`, `PROP_CEILING_NO`, `TAIL_TOTAL_NO`, …), ticket, stake, outcome |
| `CLA-702_scripts/r702.jsonl` | one row per leg × screen hour | Built here (E1) |
| `CLA-702_scripts/stage_a_inputs.jsonl` | 8,924 | Gate input rows (`cla702.gate_input.v1`), 11 AM PT pool |
| `CLA-702_scripts/shadow_research_rebuilt.jsonl` | 8,924 | Gate output rows (`cla702.gate_leg.v3`) |

- **The clock trap (CLA-686).** The `t` and `tip` values in `paths.jsonl` are true epoch − 28,800 s: Pacific wall-clock time parsed as UTC. Lead times (tip − t) are unaffected. This pass uses the trap on purpose: `floor(tip/86400)*86400 + H*3600` is H:00 PT on the slate day, and `(t % 86400)/3600` is the PT hour.
- **Screen quote.** For screen hour H, the latest tracker quote in [H − 3 h, H]. A leg "passes" if its book is clean (width ≤ 5c, bid ≥ 0.30), its mid is ≥ 0.90 and its ask is ≤ 0.99.
- **Placement quote.** The last pre-tip tracker quote, required to be at least 60 minutes after the screen. In practice it is about 1–3 h before tip.
- **Walk-forward windows.** Train is Dec 3–16 and test is Dec 17–26. No threshold here was fitted: floors, widths and the 96c band all come from standing rules or CLA-645/675.
- **Statistics.** gap = mean(y − p). SEs are game-clustered: √Σ_g(Σ(y − p − μ))² / N.
- **[Maya]** The tracker only logs legs at model ≥ 0.70 that are not Out or Doubtful (CLA-637), and it re-quotes about hourly. "Placement" is a proxy for the real placer's GET. The tracker cannot see quotes inside T−60 min.

## 2. What pass 1 left open, and what pass 2 does

| CLA-675 item | Open question | Pass-2 test | Result |
|---|---|---|---|
| R9 "rebuild, not just re-quote" | Do legs that enter after the screen (ADD_LATE) hit their mid? How much supply does a rebuild add? | T1, T1b, T3 (by class) | Calibrated in every hour and window; supply ×1.5–2.5 |
| F2 width/mid gaps | Do they show on **real placed tickets**? | T2, T2b, T2c | Yes: wide −8.2 pp and `*PROT` < 96c −6.1 pp against the ask; 59% of misses |
| F4 timing | Is there a PT clock-hour effect beyond lead time? | T4 | Null |
| Dabble 16 validity window | Does a rebuild improve a 16-leg slip? | T5 | Tie under top-mid ranking |
| `gate675.py` unexecuted | A runnable gate and parity fixtures | stage_b (ran), T6, T7, port + tests, desk check | §5–§8 |
| NCAAB `min(cal_p, m)` re-cap (CLA-645 R2) | Does it help at placement? | T7b | No: drops 93%-hitting legs |

---

## 3. T1 — Rebuild against re-quote against stale screen

`t1_rebuild_vs_requote.json`. Cells give n, gap in pp, and (SE).

- **Stale:** a leg passed the screen, and the claimed probability is the screen ask.
- **KEEP:** a leg passed both the screen and the placement quote, priced at the placement mid.
- **DROP:** a leg passed the screen and failed at placement, measured against the screen ask.
- **ADD (moved in):** the leg was quoted at the screen but failed it, then passed at placement.
- **ADD (new):** no quote in the screen window.
- **Rebuild:** every leg that passes at placement.

| Screen (PT) | Window | Stale vs screen ask | KEEP vs mid | DROP vs screen ask | ADD moved-in vs mid | ADD new vs mid | Rebuild vs mid |
|---|---|---|---|---|---|---|---|
| 8 AM | train | 3,441 · **−1.82 (0.46)** | 3,173 · −0.10 (0.46) | 268 · −3.07 (1.89) | 1,000 · +0.32 (1.02) | 1,246 · +0.06 (0.74) | 5,419 · +0.02 (0.40) |
| 8 AM | test | 1,466 · **−1.93 (0.79)** | 1,368 · −0.31 (0.74) | 98 · **−8.55 (4.24)** | 239 · +1.34 (2.22) | 1,762 · +0.74 (0.63) | 3,369 · +0.36 (0.48) |
| 11 AM | train | 3,041 · **−1.65 (0.53)** | 2,798 · −0.36 (0.52) | 243 · −2.05 (2.01) | 553 · +0.51 (1.28) | 895 · +0.46 (0.75) | 4,246 · −0.07 (0.45) |
| 11 AM | test | 1,242 · −0.19 (0.80) | 1,174 · +1.02 (0.69) | 68 · −3.78 (5.81) | 109 · +0.65 (3.98) | 1,691 · +0.65 (0.64) | 2,974 · +0.79 (0.50) |
| 2 PM | train | 2,078 · −0.95 (0.57) | 1,942 · +0.25 (0.57) | 136 · −2.99 (2.78) | 282 · −0.96 (2.04) | 654 · −1.18 (1.20) | 2,878 · −0.19 (0.55) |
| 2 PM | test | 884 · −0.94 (0.84) | 831 · −0.11 (0.86) | 53 · +0.49 (3.53) | 82 · −4.55 (4.48) | 1,019 · +1.00 (0.82) | 1,932 · +0.29 (0.64) |

Supply per slate (`t1b`):

| Screen | Window | Slates | Pass at screen | Survive re-quote | Pass at placement (rebuild) | Rebuild ÷ re-quote |
|---|---|---:|---:|---:|---:|---:|
| 8 AM | train | 12 | 286.8 | 264.4 | 451.6 | 1.71 |
| 8 AM | test | 8 | 183.3 | 171.0 | 421.1 | 2.46 |
| 11 AM | train | 12 | 253.4 | 233.2 | 353.8 | 1.52 |
| 11 AM | test | 8 | 155.3 | 146.8 | 371.8 | 2.53 |
| 2 PM | train | 12 | 173.2 | 161.8 | 239.8 | 1.48 |
| 2 PM | test | 7 | 126.3 | 118.7 | 276.0 | 2.33 |

Reading:

- **Placing at the screen price is where the money leaks.**
  - Stale over-claim is negative in all 6 cells.
  - It shrinks as the screen gets closer to placement: about −1.9 pp at 8 AM and about −0.95 pp at 2 PM.
  - DROP legs, the ones that moved against us, hit 2–8.6 pp under their screen ask in 5 of 6 cells.
- **Every leg the gate admits is calibrated to its placement mid, whether it was screened or added late.**
  - 22 of 24 KEEP/ADD cells are within 1.3 pp.
  - The two exceptions are small ADD moved-in cells: 2 PM test −4.55 (n 82, SE 4.5) and 8 AM test +1.34 (n 239, SE 2.2). Both are inside 1.1 SE.
  - **So R9 is safe:** a rebuilt pool does not bring in worse legs.
- **Supply is the operational gain.** Test-window slates have 2.3–2.5× as many qualifying legs at placement as survive a morning re-quote.
- **[Maya]** "ADD new" is partly a tracker-coverage artifact: legs the tracker had not started logging by the screen hour. Kalshi also lists many props late in the day. Either way, the only way to reach those legs is a rebuild, and they are calibrated. The supply ratio overstates what a 15-minute prewarm loop adds over a 2-hour-old pool. Read it as "screen at 8–11 AM, then re-screen at placement".

### 3.1 T3 — Rebuild by leg class (11 AM screen shown; `t3_rebuild_by_class.json` has 8 AM and 2 PM too)

| Class | KEEP n · gap vs mid (SE) | ADD n · gap vs mid (SE) |
|---|---|---|
| NBA player YES (protected-floor twin) | 395 · −0.25 (1.30) | 359 · +1.07 (1.36) |
| NBA player NO | 1,376 · +0.63 (0.67) | 1,136 · −0.13 (0.84) |
| NHL player NO | 290 · +1.46 (1.58) | 145 · +2.15 (1.75) |
| NCAAB total NO (tail-total booster mechanism) | 382 · +0.20 (1.82) | 322 · +0.38 (2.09) |
| NCAAB total YES | 426 · −3.12 (1.87) | 414 · +1.43 (1.47) |
| NCAAB spread NO | 960 · −0.28 (0.85) | 744 · +0.32 (0.95) |
| NCAAB spread YES | 140 · +3.65 (1.41) | 107 · +3.27 (1.30) |

- No class has ADD_LATE legs worse than KEEP legs beyond noise. Across all 20 class × hour cells, ADD gaps run −3.3 to +3.4 pp, and every |z| is under 2.6.
- NCAAB spread YES runs +2.5 to +3.7 pp in all four reported cells (KEEP and ADD at 8 AM and 11 AM; the 2 PM cell has fewer than 150 legs). It is cheap at its mid, but it is NCAAB, so it stays off Kalshi. Logged as a research note only.
- **[Maya]** NCAAB total YES KEEP at 11 AM is −3.1 pp (z −1.7), and the 8 AM and 2 PM cells are −0.2 and −0.4. That is noise, not a rule.

---

## 4. T2 — The v3 gate applied to real placed Kalshi legs

Verdicts are computed from the placement quote stored on each ticket-leg in `legs453`. The first rule to fire wins:

1. NCAAB → `SPORT`
2. No bid, bid < 0.30, or width > 5c → `BOOK`
3. `PROT_FLOOR_YES` with ask < 0.96 → `PROT`
4. Mid below the ask's 5c floor band → `MID` (a proxy for "ask ≥ floor, mid < floor", because each ticket's requested floor is not stored)
5. Otherwise → `KEEP`

`t2_placed_leg_gate.json`:

| Verdict | Legs | Games | Hit | Mean ask | Gap vs ask | Gap vs mid (SE) |
|---|---:|---:|---:|---:|---:|---:|
| KEEP | 4,552 | 167 | 87.59 | 87.78 | **−0.19** | +0.63 (0.93) |
| BOOK, width > 5c | 663 | 61 | 81.15 | 89.34 | **−8.19** | −4.22 (2.21) |
| BOOK, no bid or bid < 0.30 | 495 | 29 | 87.68 | 89.79 | −2.11 | n/a (mid undefined) |
| PROT, `*PROT` YES < 96c | 1,359 | 42 | 83.22 | 89.32 | **−6.10** | −4.25 (1.84) |
| MID, mid below ask band | 1,328 | 154 | 83.58 | 86.08 | −2.50 | −1.53 (1.99) |
| SPORT, NCAAB | 1,084 | 162 | 83.67 | 86.39 | −2.72 | +1.25 (2.74) |

Walk-forward:

| Verdict | Train (Dec 3–16): n · gap vs ask · gap vs mid (SE) | Test (Dec 17–26): n · gap vs ask · gap vs mid (SE) |
|---|---|---|
| KEEP | 2,120 · −0.57 · +0.20 (1.58) | 2,432 · +0.14 · +1.00 (1.06) |
| BOOK wide | 36 · −23.25 · −18.62 (9.61) | 627 · **−7.33 · −3.40 (2.25)** |
| PROT < 96c | 0 (protected legs start Dec 17) | 1,359 · **−6.10 · −4.25 (1.84)** |
| MID | 540 · −6.26 · −5.47 (3.97) | 788 · +0.08 · +1.16 (1.76) |
| SPORT (NCAAB) | 971 · −2.44 · +1.88 (3.02) | 113 · −5.10 · −4.24 (3.93) |

### 4.1 Misses and tickets (`t2b`, `t2c`)

- **Misses.** Of 1,374 missed legs, **809 (58.9%) are on legs the gate drops**. Those legs are 52.0% of all legs (4,929 of 9,481). The miss rate is 16.4% on dropped legs against 12.4% on KEEP legs.
- **Tickets.** 232 graded tickets; median 36 legs per ticket; 1 won.
  - 231 of the 232 had at least one leg the gate would drop. On average, 50.9% of a ticket's legs.
  - **60 tickets lost only on dropped legs.** By rule combination:

    | Rules on the missed legs | Tickets |
    |---|---:|
    | BOOK + MID + PROT | 26 |
    | SPORT | 8 |
    | BOOK | 6 |
    | BOOK + SPORT | 6 |
    | MID + SPORT | 6 |
    | MID + PROT | 5 |
    | BOOK + PROT | 2 |
    | BOOK + MID | 1 |

  - Those 60 tickets carried **$130.50** of the **$446.11** staked.
  - 171 tickets lost with at least one KEEP-leg miss.
- **`*PROT` YES legs that pass the 96c band.** 130 legs, 130 hit, mean ask 98.1.

### 4.2 What the current standing orders add

- KEEP above still contains 3,327 `PROP_CEILING_NO` legs (player NO ceilings) and 680 `STD_PROP_YES` legs (non-`*PROT` YES).
- The current standing orders ban both on Kalshi tickets. That is v3 rules R11b and R11a.
  - `STD_PROP_YES` KEEP legs hit **84.3 against an ask of 86.7**.
  - `PROP_CEILING_NO` KEEP legs hit 88.3 against 87.9.
- With R11 applied, a v3-compliant ticket on these slates is built from:
  - `*PROT` YES at 96c+ (130 of 130 hit)
  - tail-total NO boosters (KEEP: 140 legs, 92.9 against an ask of 87.2)
  - total-floor YES (76 legs, 89.5 against 85.6)
  - a few game legs
- That is a much shorter ticket, and the ticket rules already ask for one.

### 4.3 [Maya] What this does and does not show

- **"Lost only on dropped legs" does not mean "would have won".**
  - Dropping legs shrinks the multiple.
  - A replacement leg can miss. KEEP legs miss 12.4% of the time at these asks.
  - The 60 tickets and $130.50 are an upper bound on the lost money that is attributable to the gate.
- **Tickets carry the same leg many times,** so leg-level SEs cluster by game.
- **The PROT band result is all Dec 17–26 and spans 42 games.**
- **The MID proxy is unstable across windows,** so it is not evidence for R1b. R1b is justified by the probability-floor rule itself (§6, T7b).
- **The training-window wide-book cell is only 36 legs.** The test cell (627 legs, z −3.3 against the ask) carries the result.

---

## 5. The prototype: stage A → stage B (runs) → shadow rows

### 5.1 Stage A: gate input rows (`programs/stage_a_inputs.jq`, ran)

From `paths.jsonl`, each leg on its slate gets:

- an **11:00 AM PT pool** (`pool_t`);
- a screen quote, the latest quote in [8:00, 11:00] PT;
- a placement quote, the last pre-tip quote, at 12:00 PT or later;
- the previous quote, for the fresh-drop flag.

Kept: legs that passed the screen, or that have an ask ≥ 0.90 at placement (what a rebuilt pool built on the ask would contain). That gives 8,924 rows. The input schema is `cla702.gate_input.v1`:

| Field | Type | Meaning |
|---|---|---|
| `leg`, `sport`, `market`, `game`, `player`, `d` | str | `ticker:side`; core-6 sport; tracker market (`player_points`, `total`, `spread`, `moneyline`, …); ESPN game id; slate date (PT) |
| `tip`, `tip_source` | int, str | Authoritative start. The gate accepts only `espn` and `league`; `kalshi_fallback` and `pool_phase` give HOLD_TIP |
| `pool_t` | int | Pool build time (R9) |
| `t_screen`, `ask_screen`, `bid_screen` | int/num or null | Screen quote (null when the leg was not quoted at the screen) |
| `t_place`, `ask_place`, `bid_place`, `cal_p` | int/num | Placement re-quote (a GET-only read in production) |
| `t_prev`, `ask_prev`, `bid_prev` | int/num or null | Previous re-quote |
| `now` | int | Evaluation time |
| `floor` | num | Blaine's requested probability floor |
| `venue` | str | `kalshi` / `dabble` / `research` |
| `prot_twin`, `include_ncaab`, `ncaab_calp_cap` | bool | Replay switches. Production: `prot_twin` false, `include_ncaab` false, `ncaab_calp_cap` false (recommended) |
| `screened`, `seen_at_screen`, `book_holds` | bool, bool, int | Leg was in the pool; leg was quoted at the screen; number of HOLD_BOOK re-quotes already made |
| `news_age_min`, `sharp_move_pts`, `sharp_update_age_min` | num or null | For R6 and R7. Null on disk today |

### 5.2 Stage B: the v3 leg gate (`programs/stage_b_gate_v3.jq`, ran)

All prices are integer cents (`ac = round(ask·100)`, `bc`, `wc = ac − bc`, `m2 = ac + bc` = twice the mid). This removes the float-width trap that `gate675.py` patched with `1e-9`. Rules are evaluated in order, and the first that fires sets `action` and `rule`:

| Rule | Condition | Action |
|---|---|---|
| R0c | sport not in the core 6 | BLOCK_SPORT_NONCORE |
| R0a | tip null, or `tip_source` ∉ {espn, league} | HOLD_TIP |
| R0 | `now ≥ tip` | BLOCK_LIVE |
| R0n | NCAAB and (venue kalshi, or venue dabble without `include_ncaab`) | BLOCK_SPORT |
| R11a | venue kalshi and class `player_yes_std` (YES player prop not `*PROT`) | DROP_NOT_PROT |
| R11b | venue kalshi and class `player_no` / `prot_no` (player NO ceiling) | DROP_PLAYER_NO |
| R10 | placement quote > 5 min old | HOLD_REQUOTE |
| R9 | screened and pool > 120 min old | HOLD_RESCREEN (rebuild, then re-gate) |
| R1a | width > 5c or bid < 30c | HOLD_BOOK on the first pass; DROP_BOOK once `book_holds ≥ 1` |
| R6 | `news_age_min ≤ 20` and the Kalshi mid is quiet (|Δ| < 2c against the previous quote) | HOLD_NEWS |
| R7 | book move ≥ 4 pts, book `last_update` ≤ 10 min old, Kalshi mid quiet | HOLD_SHARP |
| R5 | class `prot_yes_floor` and ask < 96c | DROP_PROT_BAND (switch player; never a tighter rung) |
| R12 | ask > 98c | DROP_ASK_GT98 |
| R1b | qualifier < floor; qualifier = mid, or `min(cal_p, mid)` for NCAAB when `ncaab_calp_cap` | DROP_REQUOTE |
| OK | otherwise | KEEP if screened, else ADD_LATE |

- **Leg class** is derived from the ticker and market, not passed in by the caller (a gate675 defect). The classes are `prot_yes_floor`, `prot_no`, `player_yes_std`, `player_no`, `total_yes`, `total_no`, `spread_yes`, `spread_no`, `ml_yes` and `ml_no`.
- **`p_leg = mid_place`.** No steam, path, model, freshness or blend offset (CLA-645, 675, 687, 688). `edge_exempt` is always false.
- **Shadow flags never change the action:**
  - `STEAM_AGAINST` and `S645_1_UPSTEAM` (±2c against the screen mid)
  - `S675_1_FRESH_DROP` (≥ 2c drop within 75 minutes)
  - `S675_2_OVERNIGHT` (placement 12–24 h before tip)
  - `MODEL_MINUS_MID_GT5C`
  - **new:** `S702_MOVED_IN` (quoted at the screen but failed it, then passed later), `PLACER_WIDE_ADMIT` (6–8c book the current placer accepts) and `PLACER_ASK_ONLY_ADMIT` (ask ≥ floor, mid < floor)

### 5.3 Pseudocode (placer and Dabble builder integration; spec only)

```
pool = prewarm_pool(--loop --interval-min 15)          # pool_t never > 120 min at placement (R9)
for leg in candidate legs (pool ∪ fresh rebuild):
    q = GET orderbook(leg)                               # read-only re-quote, <= 5 min before submit (R10)
    tip = espn_or_league_schedule(leg.game)              # never pool phase / Kalshi fallback (R0a)
    row = gate_leg(input_row(leg, q, tip, now, floor=Blaine_floor, venue))
    shadow_append(row)                                   # cla702.gate_leg.v3
if HOLD_BOOK rows: re-quote once with book_holds=1        # then DROP_BOOK
ticket = assemble_kalshi_ticket(placeable rows, exposure, cap_per_entity, n_legs, stake_usd=Blaine_stake)
    # safest rung per (game, player); if that entity is at cap -> skip the entity, never a tighter rung
    # Protected Picks on; no NCAAB; any intended HOLD/BLOCK -> placeable = False
dabble = dabble_finalize(rows with venue=dabble, n=16)   # exactly 16 or raise; never pad
```

---

## 6. T6/T7 — The v3 gate replayed (rebuilt-pool mode, `venue=research`, `prot_twin=true`)

The wrapper `(. + {pool_t:(.now − 600)})` treats the pool as rebuilt 10 minutes before placement, so R9 does not fire and every leg reaches a terminal verdict. `venue=research` turns off the venue bans (NCAAB, R11) so that all classes can be measured. `t6_gate_v3_replay.json`:

| Action | n | Games | Hit | `p_leg` | Gap vs `p_leg` (SE) | Mean ask | Gap vs placement ask | Gap vs screen ask |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| KEEP | 2,863 | 574 | 93.89 | 93.61 | +0.27 (0.49) | 94.62 | −0.73 | −0.89 |
| ADD_LATE | 2,239 | 558 | 93.57 | 93.35 | +0.22 (0.59) | 94.46 | −0.89 | −1.55 |
| DROP_REQUOTE (R1b) | 1,975 | 672 | 91.44 | 90.56 | +0.88 (0.73) | 91.72 | −0.28 | −0.63 |
| DROP_PROT_BAND (R5, standard twins) | 917 | 113 | 91.17 | 91.07 | +0.09 (1.07) | 91.96 | −0.79 | −0.87 |
| DROP_ASK_GT98 (R12) | 563 | 360 | 97.51 | 97.58 | −0.07 (0.74) | 99.00 | −1.49 | −1.88 |
| HOLD_BOOK (R1a) | 338 | 148 | 84.62 | 84.68 | −0.06 (2.09) | 95.56 | **−10.94** | −12.74 |
| BLOCK_LIVE | 29 | 5 | 93.1 | 88.9 | — | — | — | — |

- By window, KEEP is −0.37 (SE 0.61) in train and +1.79 (0.79) in test. ADD_LATE is +0.44 (0.87) and +0.03 (0.81).
- HOLD_BOOK against the placement ask is −10.1 in train and −12.1 in test.
- Flag counts: `PLACER_ASK_ONLY_ADMIT` 1,460, `S702_MOVED_IN` 1,419, `MODEL_MINUS_MID_GT5C` 420, `STEAM_AGAINST` 218, `PLACER_WIDE_ADMIT` 200, `S645_1_UPSTEAM` 147, `S675_1_FRESH_DROP` 77.
- **[Maya]** R5 on *standard twins* is calibrated at the mid (+0.1). On real *`*PROT`* legs under 96c it is −4.3 against the mid (§4). The 96c band is a property of the protected book's placed history (CLA-184/296), not of the standard book. It stays a placement-ask rule on `*PROT` tickers. Twins cannot test it, which CLA-675 §3.7 also found.

**Placer today against v3, on the same rows** (`t7_placer_vs_v3.json`). Placer today = ask ≥ 0.90, ask ≤ 0.99, width ≤ 8c, not live, claimed p = ask.

| Window | Policy | n | Hit | Claimed | Gap (SE) | Expected misses per 16 | P(16/16), independent |
|---|---|---:|---:|---:|---:|---:|---:|
| Test | Placer today | 3,567 | 93.41 | 94.01 | −0.60 (0.55) | 1.054 | 0.336 |
| Test | **v3** | 2,085 | **94.39** | 93.64 | +0.75 (0.59) | **0.898** | **0.397** |
| Test | Placer admits, v3 rejects | 1,482 | 92.04 | 93.15 | −1.11 (0.94) | — | — |
| Train | Placer today | 5,117 | 92.95 | 93.97 | −1.02 (0.44) | 1.128 | 0.310 |
| Train | **v3** | 3,017 | **93.30** | 93.41 | −0.10 (0.54) | **1.072** | **0.330** |
| Train | Placer admits, v3 rejects | 2,100 | 92.43 | 93.21 | −0.78 (0.68) | — | — |

Rejected by rule, gap against the ask, test / train:

| Rule | Test | Train |
|---|---|---|
| R1a (6–8c books) | −9.01 (n 87, SE 4.27) | −4.04 (n 112, SE 3.05) |
| R12 (99c asks) | −1.29 | −1.61 |
| R1b | −0.87 | +0.05 |
| R5 twins | +0.05 | −1.61 |

- **v3 keeps 58–59% of what the placer admits on the re-quoted set.** A rebuild (T1b) more than restores the count.

### 6.1 T7b — Splitting R1b: the NCAAB cal_p cap is wrong

Legs dropped by R1b with ask ≥ 0.90 and width ≤ 8c (`t7b_r1b_split.json`):

| Cell | Window | n | Hit | Mid | Gap vs mid (SE) |
|---|---|---:|---:|---:|---:|
| NCAAB, mid ≥ 0.90 but `cal_p` < 0.90 (cap only) | train | 566 | **93.29** | 92.45 | +0.84 (1.20) |
| NCAAB, cap only | test | 321 | **92.83** | 92.63 | +0.20 (1.74) |
| Mid < 0.90, NBA | train / test | 228 / 204 | 89.91 / 91.67 | 89.2 / 89.1 | +0.74 (2.0) / +2.58 (2.0) |
| Mid < 0.90, NCAAB | train / test | 319 / 145 | 91.22 / 86.90 | 88.9 / 89.1 | +2.29 (1.7) / −2.22 (3.0) |
| Mid < 0.90, NHL | train / test | 91 / 34 | 91.21 / 85.29 | 89.3 / 89.2 | +1.94 (3.2) / −3.91 (5.7) |

- **The cap drops legs that hit 93% and are calibrated to the mid, in both windows.** Recommend `ncaab_calp_cap = false`.
  - This matters for research and any future NCAAB use.
  - It does not affect live Kalshi, where NCAAB is blocked.
  - It reverses CLA-645 rule R2 at placement. CLA-645's 83.6% cell was legs whose *ask* failed the cap between first and last quote, which is the stale-screen effect, not a model signal.
- **Legs whose mid is under the floor hit about 90% pooled.** R1b is right because Blaine's probability floor applies to the leg probability, which is the mid. It is not an accuracy filter.

---

## 7. T4/T5 — Clock hour and the Dabble 16

**T4, placement mid calibration by PT hour** (`t4_place_clock_pt.json`; last clean 90–99c quote):

| Sport | < 10 AM | 10 AM–1 PM | 1–4 PM | 4 PM+ |
|---|---|---|---|---|
| NBA | 210 · −1.93 (2.38) | 478 · +0.82 (1.09) | 1,710 · +1.18 (0.67) | 2,067 · −0.41 (0.68) |
| NCAAB | 1,239 · +0.18 (0.87) | 1,665 · +0.42 (0.69) | 1,986 · +0.32 (0.71) | 1,370 · −0.11 (0.85) |
| NHL | 66 · −2.25 (4.23) | 119 · −0.71 (2.63) | 343 · +2.47 (1.43) | 171 · −0.35 (2.29) |

- Null: every |z| is under 1.8.
- NHL 1–4 PM (+2.5, z 1.7) points the same way as the standing "after goalies, about 2:30 PM" rule but does not prove it.
- No clock-hour rule beyond the existing injury and goalie timing.

**T5, Dabble 16 policy replay** (`t5_dabble16_policy_replay.json`). 11 AM screen, top-16 legs by mid, one per game, on slates with 16 or more games under all three policies:

| Policy | Slates | Mean hits / 16 | Mean claimed | 16/16 slips |
|---|---:|---:|---:|---:|
| Stale screen (11 AM, ranked by screen mid) | 16 | 15.69 | 15.76 | 11 |
| Re-quote, keep survivors | 16 | 15.50 | 15.58 | 10 |
| Rebuild at placement | 16 | 15.63 | 15.62 | 10 |

- Rebuild − stale, per slate: +1 on 2, −1 on 3, 0 on 11. A tie.
- A top-mid ranker picks 98–99c legs, which rarely move, so staleness does not bite.
- With NCAAB excluded, only 4 slates have 16 games (rebuild 15.25, stale 15.00).
- **Dabble rule unchanged from CLA-675 §5.3:**
  - exactly 16 legs;
  - finalize after the news windows;
  - regenerate after the 120-minute validity window;
  - `dabble_finalize` raises rather than pads.
- The rebuild contributes 5.4 legs per slip that the morning screen did not have. That matters when a 16-game slate is thin.

---

## 8. Prototype files, parity and port status

Every file is in `research/claude_architect/reports/CLA-702_scripts/`. See its `README.md` for row counts and re-run commands.

| File | Status |
|---|---|
| `programs/*.jq` (E1, T1–T7b, stage A, stage B) | **Ran** inline. Bodies saved verbatim |
| `stage_a_inputs.jsonl`, `shadow_research_rebuilt.jsonl` | Outputs of the stages that ran |
| `fixtures/gate_inputs.jsonl`, `fixtures/gate_expected.jsonl` | Real and synthetic edge rows. Expected outputs come from the jq stage |
| `gate702.py` | Python port of stage B, plus `derive_leg_class`, `assemble_kalshi_ticket` (safest rung per entity; a capped entity is skipped, never a tighter rung; Protected Picks on; stake in dollars, required) and `dabble_finalize` (exactly 16 or raise). **Not executed** |
| `test_gate702.py` | unittest parity against the jq fixtures, edge tests, assembler and Dabble tests. **Not executed** |
| `desk_check_gate675.md` | Defects in CLA-675's `gate675.py`, and the remaining port-vs-jq divergences |

Port notes:

- jq `round` rounds halves away from zero, and Python `round` does not. The port uses a `jround` helper.
- The stage's `ncaab_calp_cap` switch defaults to on (absent or null keeps the cap) for replay parity with v2. Production should set it to false (§6.1).
  - It is written as `($x.ncaab_calp_cap != false)`, not `// true`, because jq's `//` treats `false` as missing.
  - After the switch was added, the stage was re-run over all 8,924 rows, and `cmp` shows output identical to the original replay.
- **Known fail-open, kept on purpose for replay parity (desk check D15):** R6 and R7 need a previous quote to judge "Kalshi quiet". With no previous quote they do not hold. Production should hold on fresh news or a sharp move whenever `t_prev` is null.
- **Data note:** two NCAAB moneyline legs have a last tracker quote after their recorded tip, because the path takes the tip from each leg's first log row. v3 blocks them as BLOCK_LIVE. Together with quotes inside the final minute (`now` = placement + 60 s), that accounts for the 29 BLOCK_LIVE replay rows.
- `desk_check_gate675.md` lists 15 defects in CLA-675's `gate675.py` (D1–D15). They include HOLD_BOOK never turning into DROP_BOOK, a caller-supplied leg class, no `*PROT` or player-NO bans, no 98c veto, float price traps, NCAAB allowed on Dabble, R9 confusing screen time with pool time, and a ticket function with no safest-rung or exposure-cap logic. Reading the port line by line against the jq stage found no divergence in the gate.
- Fixtures: 39 rows (17 real, 22 synthetic) cover all 17 actions, including the exact 5c width edge, the exact 0.90 floor edge, a `*PROT` ticker at 95c (DROP_PROT_BAND) and at 97/95 (KEEP), and the NCAAB cap on and off.
- **Before the shadow logger runs:**
  1. Run `test_gate702.py` once in an approved Python session.
  2. `cmp` its output on `fixtures/gate_inputs.jsonl` against `gate_expected.jsonl`.

### 8.1 Shadow output schema `cla702.gate_leg.v3` (one JSON line per candidate leg per placement re-quote)

Proposed path: `research/live_tracker/shadow/cla702_gate_<slate_date>.jsonl`. This brief wrote nothing there.

| Field | Type | Consumer |
|---|---|---|
| `schema`, `leg`, `sport`, `market`, `game`, `player`, `leg_class`, `venue` | str | all |
| `tip_ts`, `tip_source`, `lead_min_place` | int, str, int | parlay builder (live block), audit |
| `pool_t`, `t_screen`, `t_place`, `now`, `pool_age_min`, `quote_age_min` | int/num | audit (stale-screen attribution) |
| `ask_screen`, `bid_screen`, `mid_screen`, `ask_place`, `bid_place`, `mid_place`, `width_c`, `drift_c` | num | audit, post-mortem |
| `qual_place`, `floor`, `p_leg` | num | parlay builder and Dabble ranking (`p_leg` = mid) |
| `edge_exempt` | bool | parlay builder (always false) |
| `news_age_min`, `sharp_move_pts`, `sharp_update_age_min` | num or null | R6/R7 validation (still null on disk) |
| `action`, `rule`, `flags`, `placeable_leg` | str, str, [str], bool | all |
| `d`, `y` | str, 0/1/null | `y` is filled at grading only |

`cla702.gate_ticket.v3`, written by `assemble_kalshi_ticket`:

| Field | Meaning |
|---|---|
| `ticket_tag`, `venue`, `n_legs`, `sports`, `games` | Ticket identity and spread |
| `protected_picks` | Always true |
| `exp_miss` | Σ(1 − p_leg) |
| `p_all` | Π p_leg |
| `ask_product` | Product of leg asks |
| `stake_usd` | Stake in dollars |
| `skipped_capped_entities` | Entities passed over at their cap |
| `any_hold`, `any_block`, `placeable` | Ticket status |

A post-mortem joins on `leg` and sorts each loss into one of five classes:

1. a miss at a calibrated price (KEEP or ADD_LATE)
2. a stale screen (R9 or `STEAM_AGAINST`)
3. a wide book (R1a)
4. the protected band (R5)
5. a ban breach (R0n, R11)

On the Dec 3–26 placed tickets, classes 3 to 5 cover 59% of misses (§4.1).

---

## 9. Promotion criteria and multiple-testing ledger

**Ledger (this pass, about 165 looks):**

| Test | Looks |
|---|---:|
| T1 | 36 |
| T1b | 6 |
| T2 | 17 |
| T2b / T2c | 7 |
| T3 | 40 |
| T4 | 12 |
| T5 | 6 |
| T6 | 21 |
| T7 | 14 |
| T7b | 8 |

Running total for the CLA-645 → 675 → 702 thread: about 400 looks. **0 promotions; no probability offset proposed.**

**Process gates** (R0a, R0, R0n, R11a/b, R1a with one re-quote, R1b on the mid, R5 at the placement ask on `*PROT` tickers, R9 rebuild, R10, R12, and `ncaab_calp_cap = false`):

- These need Blaine's sign-off, not a t ≥ 3 alpha test.
- Before any live wiring, run a 7-slate shadow on the Dec 27+ window once grading is unsealed, and confirm all of the following:
  1. KEEP and ADD_LATE hit within ±1.5 pp of `p_leg`, with a game-clustered SE ≤ 1.0, separately.
  2. DROP_BOOK legs hit at least 3 pp below their placement ask. DROP_PROT_BAND (`*PROT` tickers) hit at least 3 pp below their ask.
  3. Rebuilt supply is at least 1.3× the re-quote survivors on at least 5 of 7 slates.
  4. `tip_source ∈ {espn, league}` on at least 99% of rows, and no placed ticket carries BLOCK_LIVE, BLOCK_SPORT or R11 legs.
  5. Shadow rows cover placements inside T−60 min, which the tracker cannot see.
  6. `test_gate702.py` passes and the port's output on the fixtures is byte-identical to `gate_expected.jsonl`.

**Shadow flags** (`S702_MOVED_IN`, `S675_1`, `S675_2`, `S645_1`, `MODEL_MINUS_MID_GT5C`): promotion needs all of the following:

- an offset pre-registered on dates before the forward window;
- forward t ≥ 3.0 on at least 400 legs over at least 10 dates;
- a Brier gain on at least 70% of days;
- an untouched holdout;
- single-contract paper tests first.

None is close.

## 10. Impact on each priority

- **Protected star floors.**
  - Placed `*PROT` YES at 96c+ hit 130 of 130. Under 96c, 1,359 legs hit −6.1 pp against the ask.
  - Enforce R5 on the placement ask, per `*PROT` ticker, not through a global `--min-price`.
  - If the safest rung is capped or under 96c, switch player (`assemble_kalshi_ticket` skips the entity).
- **Right-tail breakouts.** No signal. Up-steam (S645-1) stays a shadow flag, and ADD_LATE legs are priced at their mid, not boosted.
- **Independent extreme tail-total and spread boosters.**
  - Placed `TAIL_TOTAL_NO` legs that pass the gate hit 92.9% against an ask of 87.2 (140 legs).
  - NCAAB total NO ADD_LATE legs are calibrated (§3.1).
  - Qualify boosters on the mid in a 5c book. Wide-book NO boosters are where the 6–8c leakage lives.
- **Dabble 16-leg accuracy.**
  - Rebuild-versus-stale is a tie for top-mid slips.
  - Keep the 120-minute validity window and exactly-16 finalization.
  - The rebuild supplies about 5 fresh legs per slip on thin slates.
  - NCAAB is excluded by default (`include_ncaab` false). Blaine can override this for Dabble only.
- **Combo multiplier efficiency.**
  - Dropping wide-book and sub-96c `*PROT` legs removes the legs whose ask most overstates their probability, so the posted multiple tracks the real probability.
  - The v3 set hits +1.0 pp higher per leg in test: 0.16 fewer expected misses per 16 legs.
- **Pre-bet and post-mortem audit.**
  - The shadow row carries both quotes, pool age, tip source, rule and flags, so every loss can be put into one of the five classes in §8.1.
  - Never use `--skip-audit` on live tickets.

## 11. Limits and traps

- **Tracker cadence is about hourly.** "Placement" is the last tracker quote, not a live GET. Nothing inside T−60 min is observed.
- **The `paths` clock is PT wall time stored as UTC** (CLA-686). It is correct for leads and PT hours, wrong for absolute UTC.
- **`legs453` does not record each ticket's requested floor.** The MID verdict is a 5c ask-band proxy and unstable across windows. The PROT verdict uses `cls == PROT_FLOOR_YES`.
- **The ticket "rescue" counts are upper bounds** (§4.3).
- **The Python port and tests were not executed.** Only the jq stages ran.
- **I did not re-read `fast_parlay_placer.py` this pass.** Placer line references are CLA-675's, as read on 2026-12-28.
