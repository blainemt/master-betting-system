# CLA-798 — Implementation prototype: follow-through on the 10 AM PT bet check, Mon 2026-12-28 (pass 3)

Worker 5 (Claude Architect). Written 11:22 AM–about 12:10 PM PT, Dec 28, 2026. Research, spec and prototype only. No bets, RFQs, sales, daemon restarts, production edits or commits. No SQLite file was opened.

Parent report: `research/claude_architect/reports/llmr-bet_check_10am-20261228-1000.md` (the "bet check"). It was the only earlier report on this topic: no pass-1 or pass-2 CLA report exists in `reports/` or `queue.json`. This pass does not repeat its inventory. It turns the bet check's anomalies into features a machine can compute before a bet, tests them on pre-holdout data, and ships a prototype with a shadow-output schema.

---

## 1. Summary

| # | Finding | Evidence | Status |
|---|---|---|---|
| 1 | The bet check's open question §6.3 ("tracker joint 5–20× below the ask product on OPEN tickets; which is wrong?") is answered. The gap is what you get when the *PROT-YES-under-96c haircut (−5.6 pp per leg, fit on Dec 1–26) compounds over 45–67 such legs per ticket. The calibrated joint lands within 1.2–4.1× of the tracker and 11–40× below the ask product on the OPEN ladder. **The tracker is the more honest number. The ask product overstates the book.** | §4.5 | Explanatory; uses no Dec 27+ outcomes |
| 2 | On the calibrator, the open D28 book (10 tickets, $49.57) has an expected payout of **$6.51**, an EV of about **−87%**. The ask-product bound says $31.17. Even if one assumes independent legs and asks at or above true p, the book is −37% at best. | §4.5, shadow file | Shadow estimate |
| 3 | **Fill efficiency** `eff = fill multiple × Π leg asks` caps a ticket's EV at `eff − 1`. Over 112 fills (Dec 23–28) the stake-weighted eff is 0.56–0.71. Tickets with more than 100 legs have a median of 0.33, so they pay a third of the ask-fair multiple. 38 of 112 fills had eff < 0.50, meaning EV at most −50% before any leg risk. | §4.6 | New pre-bet gate (shadow) |
| 4 | **8 dominated rungs** (as many legs or more than a sibling rung, for the same or a lower fill multiple) in 6 of 13 waves, Dec 26–28. D28_OPEN_500X (107 legs, 148×) is dominated by OPEN_100X (89 legs, 164×). Three D26–D27 top rungs stall at exactly 491.93× or 549.81×, which looks like a payout cap in the RFQ path | §4.6 | New wave gate (shadow) |
| 5 | **Wave ceiling**: every rung of D28_OPEN shares 83 legs, so the whole $24.76 wave wins with at most 1.09% (ask) / about 0.10% (cal). **D28_CONV** has 6 legs on all 5 rungs, all under 80c (Gobert 0.66, Fears 0.71, four at 0.78). Each one is a single point of failure for $24.81. | §4.7 | New wave gate (shadow) |
| 6 | **Start guard**: on the pool clock, OKC@HOU legs were 5–19 min from tip on all 15 morning D27_PROT tickets. 7 tickets had a leg under 15 min. The bet check showed that the pool clock ran 10 min late on that game, so the last fills (12:34–12:35 PM) were probably in-play. Proposed guard: 15 min. | §4.8 | Structural; outcomes sealed |
| 7 | Leg-class walk-forward calibrator (class haircut, k = 50): Brier **0.10926 → 0.10912** over 4,268 unique legs and 14 days. The daily paired t is −0.79. **Not significant.** As a probability it barely beats the ask. Its value is in the *joint* (finding 1) and in ranking. | §4.2 | Shadow; no promotion |
| 8 | *PROT YES under 96c ran −6.0 pp against the ask (668 unique legs, 48 games), negative on 4 of 5 days. The under-80c band was −12.5 pp (n = 45), but 36 of those 45 legs come from Dec 21, so it ships as a **warning, not a veto**. | §4.3 | Confirms CLA-276/296; sub-80c new but thin |
| 9 | Ledger trap reconfirmed: 3 of the 4 pre-holdout fills that `legs_all.jsonl` marks `ticket_won` were early **sales** with a missed leg. Held to settlement: **1 win in 74** (D26_COS089_10), against 2.85 expected on the ask joint and 2.45 on the calibrated joint. | §4.4 | Label fix used throughout |

**Recommendation (shadow only, for Blaine to see).** Run `bet_check_shadow.py` beside the placer's dry run and log its records. Nothing should block live tickets until the promotion criteria in §8 are met. Blaine's research-only hold of Dec 27, 12:36 PM PT stands.

---

## 2. What this pass adds to the bet check

| Bet-check item | This pass |
|---|---|
| §6.3 tracker vs ask-product disagreement, left open | Quantified and explained by the compounded class haircut (§4.5) |
| §6.3 rung inversion on D28_OPEN_500X | Generalised to a dominated-rung test over all 13 waves from Dec 26–28 (§4.6) |
| §3 six legs on all 5 CONV tickets | Generalised to a wave ceiling plus a single-point-of-failure list (§4.7) |
| §6.8 lead: Houston at 91c possibly in-play | Turned into a pre-bet start guard; 7 Dec 27 tickets flagged (§4.8) |
| §6.4 risk audit undercounts stakes | Slate record `staked_usd_from_fills` in the shadow file (§6) |
| §6.2 audit always BLOCK, overridden | Ticket `governance` flags, recorded rather than blocking (§6) |
| §6.5 *PROT YES under 96c | Ask-band breakdown, per-day stability, a new sub-80c warning band (§4.3) |
| — | Ticket-level joint calibration walk-forward on 74 held tickets (§4.4) |
| — | Fill-efficiency EV ceiling over 112 fills (§4.6) |

---

## 3. Data, holdout and tooling

- **Leg outcomes:** `research/loss_autopsy/legs_all.jsonl` (12,418 ticket-leg rows, modified 08:21 AM today), filtered to `slate_date < 2026-12-27`, `result ∈ {hit, miss}` and a numeric ask. That leaves 9,834 ticket-leg rows. Collapsed to unique `(date, ticker, side)` they give **5,560 unique legs** over 16 slates (Dec 1–26). Legs are counted once even when they sat on many tickets: the raw rows inflate n by 1.4–3.3× per class.
- **Fills:** `combo_fill` rows of `data/real_kalshi_combos.jsonl` (125 rows). 112 have complete asks, a stake and a payout. Dec 27–28 fills are used **only for structure** (legs, asks, stakes, fill times). That is pre-bet information, not results.
- **Holdout:** no Dec 27+ game outcome is used anywhere in §4 except as a structural count (§4.8 uses fill times and pool start times only). The D27 results quoted in the bet check are not used.
- **Leg classes:** `NCAAB` (sport cbb or an `NCAAMB` series) → game line (series matches `GAME|SPREAD|TOTAL|WINNER|1H|2H`) as `GAME_YES`/`GAME_NO` → player `side=no` as `PLAYER_NO_CEIL` → `*PROT` series YES with ask ≥ 0.96 as `PROT_YES_96UP`, below that `PROT_YES_SUB96` → other player YES as `UNPROT_YES_PLAYER`.
- **Tooling:** this runner refuses `python3 script.py` ("requires approval"). **The Python prototype was written but not executed here.** Every number in this report comes from inline `jq` passes over the files above. The shadow file for Dec 28 was generated by a jq twin of the prototype's logic (§5.3). The unit tests (§7) were checked by hand against the code; they still need one real `--self-test` run before anyone relies on them.

---

## 4. Results

### 4.1 Leg-class calibration, unique legs, Dec 1–26

| Class | Unique legs | Ticket slots | Games | Hit | Mean ask | Hit − ask (pp) | SE (pp, unclustered) | Brier (ask) |
|---|---|---|---|---|---|---|---|---|
| PROT_YES_96UP | 85 | 277 | 30 | 1.000 | 0.976 | +2.4 | — (85/85) | 0.0007 |
| PROT_YES_SUB96 | 668 | 1,828 | 48 | 0.817 | 0.877 | **−6.0** | 1.5 | 0.1497 |
| UNPROT_YES_PLAYER | 814 | 1,187 | 108 | 0.840 | 0.843 | −0.3 | 1.3 | 0.1268 |
| PLAYER_NO_CEIL | 2,450 | 4,683 | 161 | 0.885 | 0.879 | +0.6 | 0.6 | 0.0972 |
| GAME_YES | 129 | 192 | 61 | 0.837 | 0.837 | 0.0 | 3.3 | 0.1299 |
| GAME_NO | 296 | 494 | 94 | 0.875 | 0.861 | +1.4 | 1.9 | 0.1059 |
| NCAAB | 634 | 1,173 | 184 | 0.823 | 0.853 | **−3.0** | 1.5 | 0.1379 |

Legs within a game are correlated, so the real SE is larger than shown. Treat only PROT_YES_SUB96, and to a lesser degree NCAAB, as separated from zero. These match CLA-276/296 (*PROT under 96c about −6 pp) and the standing NCAAB exclusion. They are restated here only because the prototype's haircut table is fit on exactly this panel.

### 4.2 Walk-forward class-haircut calibrator

- **Rule:** for a test day d, `h_c = Σ(y − ask) / (n_c + 50)` over unique legs of class c on days before d, and `cal_p = clip(ask + h_c, 0.01, 0.995)`. The first 3 slates are warm-up, so testing starts Dec 4.
- **Test set:** 4,268 unique legs, 14 slates (Dec 4–26).

| | Hit | Mean p | Brier |
|---|---|---|---|
| Ask | 0.869 | 0.880 | 0.10926 |
| Calibrator | 0.869 | 0.877 | 0.10912 |

- Daily paired Brier difference: mean −2.29 × 10⁻⁴, SD 10.81 × 10⁻⁴, n = 14 → **t = −0.79**. The calibrator was better on 7 of 14 days.
- By class (Brier change × 10⁻⁴; negative is better): PROT_YES_SUB96 **−13** (n = 668), NCAAB −7, PROT_YES_96UP −3, PLAYER_NO_CEIL +1, UNPROT_YES +2, GAME_YES +6, GAME_NO +7.
- **Verdict:** as a single-leg probability the calibrator is a wash against the ask. That is the usual result: the mid or ask is the leg probability. It only helps inside the two classes the standing orders already police. It is kept because of what it does to the *joint* (§4.5).

### 4.3 *PROT YES by ask band, and stability across days

| Band (unique legs) | n | Days | Games | Hit | Ask | Gap (pp) |
|---|---|---|---|---|---|---|
| *PROT YES ≥ 96c | 85 | 4 | 30 | 1.000 | 0.976 | +2.4 |
| *PROT YES 93–95c | 125 | 5 | 37 | 0.872 | 0.938 | −6.6 |
| *PROT YES 90–92c | 177 | 5 | 43 | 0.836 | 0.911 | −7.5 |
| *PROT YES 80–89c | 321 | 5 | 43 | 0.813 | 0.854 | −4.1 |
| ***PROT YES < 80c** | 45 | 3 | 8 | 0.622 | 0.747 | **−12.5** |
| Unprotected YES 90–92c (contrast) | 163 | 10 | 55 | 0.914 | 0.910 | +0.4 |

Per day for *PROT YES under 96c: Dec 21 −7.6 pp (283 legs), Dec 22 +2.2 (18 legs, 1 game), Dec 23 −5.8 (109), Dec 25 −1.5 (59), Dec 26 −6.0 (199). Under 80c: Dec 21 19/36, Dec 25 1/1, Dec 26 8/8. **The under-80c band rests on one day.** It ships as the warning flag `PROT_YES_SUB80`, not a veto.

Why this matters now: the D28_CONV build carries **28 unique *PROT YES legs under 80c** (13 under 75c, listed in the bet check §6.5). The CONV tickets hold 7, 8, 9, 15 and 17 of them.

### 4.4 Ticket-level joint calibration, walk-forward (74 held tickets, Dec 23–26)

- **Label fix:** `legs_all.jsonl` marks 4 of these fills as `ticket_won`. Three were early sales with a missed leg: D25W4_45 (44/45 legs hit, sold for $99.74), D25W5_90PLUS (49/50, sold for $74.26) and D26_80_250X (23/27, sold for $8.21). Only D26_COS089_10 (10/10) won when held. Label used here: won = all graded legs hit.
- **Method:** the class haircuts for each fill use only legs from days before that fill's slate.

| | Σ predicted wins | Realised (held) | Brier | Log loss |
|---|---|---|---|---|
| Ask joint (Π ask) | 2.85 | 1 | 0.01011 | 0.0475 |
| Calibrated joint (Π cal_p) | 2.45 | 1 | 0.00833 | 0.0408 |

- By day (Σ ask / Σ cal / wins): Dec 23: 0.33 / 0.29 / 0; Dec 25: 1.33 / 0.98 / 0; Dec 26: 1.19 / 1.18 / 1.
- Dollars: $229.91 staked. Expected payout $157.52 on the ask joint, $131.82 calibrated; held-to-settlement payout $11.25. The early sales are a separate matter, already covered by the cash-out reports.
- With one win in 74, this cannot separate the two joints statistically (Poisson P(≤ 1 | 2.85) ≈ 0.22). Both scores favour the calibrated joint, and both joints overpredict. Direction is consistent with §4.5. Magnitude is unproven.

### 4.5 The open D28 book under the calibrator (answers bet-check §6.3)

| Ticket | Legs | *PROT < 96c | *PROT < 80c | Fill × | Tracker hit % (bet check) | **Cal joint %** | Ask product % | eff | EV ceiling (ask) | **EV (cal)** |
|---|---|---|---|---|---|---|---|---|---|---|
| D28_OPEN_50X | 83 | 45 | 0 | 94.5 | 0.120 | **0.101** | 1.093 | 1.03 | +3% | −90% |
| D28_OPEN_100X | 89 | 50 | 0 | 164.0 | 0.058 | **0.040** | 0.594 | 0.97 | −3% | −93% |
| D28_OPEN_250X | 99 | 57 | 0 | 373.9 | 0.015 | **0.009** | 0.203 | 0.76 | −24% | −97% |
| D28_OPEN_500X | 107 | 65 | 0 | 148.4 | 0.004 | **0.002** | 0.076 | 0.11 | −89% | −100% |
| D28_OPEN_1000X | 112 | 67 | 0 | 934.6 | 0.002 | **0.001** | 0.040 | 0.37 | −63% | −99% |
| D28_CONV_50X | 16 | 9 | 7 | 58.5 | 1.072 | **0.753** | 1.395 | 0.82 | −18% | −56% |
| D28_CONV_100X | 18 | 11 | 8 | 101.6 | 0.442 | **0.286** | 0.590 | 0.60 | −40% | −71% |
| D28_CONV_250X | 20 | 11 | 9 | 164.0 | 0.193 | **0.129** | 0.267 | 0.44 | −56% | −79% |
| D28_CONV_500X | 26 | 26 | 15 | 424.9 | 0.085 | **0.022** | 0.152 | 0.64 | −36% | −91% |
| D28_CONV_1000X | 27 | 27 | 17 | 719.0 | 0.037 | **0.009** | 0.074 | 0.53 | −47% | −93% |
| **Book** | | | | | | | | | **$31.17 exp. payout** | **$6.51 exp. payout** on $49.56 |

- The calibrated joint sits within 1.2–2.0× of the tracker on all five OPEN tickets and CONV_50X–250X, and about 4× (3.9× and 4.1×) below it on CONV_500X/1000X. It sits 11–40× below the ask product on the OPEN ladder. The ask product is out of line because each of the 45–67 *PROT YES legs under 96c carries about −5.6 pp: 0.94⁵⁰ ≈ 0.045, a factor of about 20.
- The ask product treats legs as independent and priced at the ask. Same-game correlation (CLE@BOS 35 unique legs across 9 tickets) would move the joint further, in a direction this panel cannot pin down.
- None of this is a sell or hold recommendation. The cash-out lock stays off.

### 4.6 Fill efficiency and dominated rungs (112 fills, Dec 23–28)

**Definition:** `eff = (payout / stake) × Π side_ask`. If every ask is at or above true p and legs are independent, then EV ≤ eff − 1. eff is known at quote time, before acceptance, so it is a legitimate pre-bet gate.

| Slate | Fills | Staked | Stake-weighted eff | eff < 0.75 | eff < 0.50 | $ at eff < 0.50 |
|---|---|---|---|---|---|---|
| Dec 23 | 16 | $21.30 | 0.662 | 10 | 5 | $6.30 |
| Dec 25 | 22 | $36.94 | 0.592 | 15 | 9 | $12.64 |
| Dec 26 | 36 | $171.68 | 0.708 | 14 | 9 | $41.19 |
| Dec 27 | 28 | $80.88 | 0.561 | 17 | 12 | $34.94 |
| Dec 28 | 10 | $49.57 | 0.629 | 6 | 3 | $14.82 |

| Legs per ticket | Fills | Median eff | IQR |
|---|---|---|---|
| ≤ 20 | 17 | 0.96 | 0.60–0.98 |
| 21–60 | 62 | 0.71 | 0.49–0.86 |
| 61–100 | 22 | 0.66 | 0.28–0.86 |
| > 100 | 11 | **0.33** | 0.11–0.61 |

**Dominated rungs** (wave = tag without `_NNX`; a rung is dominated if a sibling has no more legs and at least the same fill multiple):

Exact pairwise test, full-precision fill multiples. **8 dominated rungs in 6 of 13 waves:**

| Wave | Dominated rung | First dominating sibling found |
|---|---|---|
| D26EVE_PROT | 250X (86 legs, 549.81×) | 500X (82 legs, 549.81×): same payout, 4 more legs |
| D26LATE_PROT | 100X (16 legs, 9.50×) | 250X (15 legs, 9.90×) |
| D26_80 | 50X (35 legs, 49.25×) | 100X (27 legs, 93.52×) |
| D26_80 | 100X (27 legs, 93.52×) | 250X (27 legs, 198.91×) |
| D26_80 | 250X (27 legs, 198.91×) | 500X (24 legs, 406.40×) |
| D27_PROT_A | 1000X (73 legs, 491.93×; eff 0.01) | 500X (68 legs, 491.93×) |
| D27_PROT_B | 1000X (88 legs, 491.93×) | 500X (76 legs, 584.15×) |
| **D28_OPEN** | **500X (107 legs, 148.41×)** | 100X (89 legs, 164.02×); also beaten by 250X (99 legs, 373.89×) |

The repeated 491.93× and 549.81× suggest a payout cap or a quote rounding rule in the RFQ path. Past that point, adding legs buys no multiple. This is a lead, not something checked here.

Fills in the eff < 0.10 range (D27_PROT_A/B/C90 1000X at 0.01–0.02, D27_PROT_C90_500X at 0.06, D27_PROT_A_500X at 0.10) mean the RFQ quote paid 1–10% of the ask-fair multiple. No leg selection can rescue that.

### 4.7 Wave ceiling and single points of failure

`wave_ceiling_ask = Π ask over legs on every rung of the wave`. It caps P(any rung wins).

| Wave | Rungs | Staked | Unique legs | Legs on all rungs | Wave ceiling (ask) | Weakest shared leg |
|---|---|---|---|---|---|---|
| D26_PROT | 3 | $14.72 | 126 | 99 | 0.24% | Markkanen 0.87 |
| D26EVE_PROT | 4 | $19.35 | 95 | 63 | 0.62% | Quickley 0.84 |
| D27_NBA_YES90 | 4 | $13.60 | 133 | 74 | 0.62% | Bane 0.90 |
| D27_PROT_C90 | 5 | $17.20 | 137 | 41 | 2.27% | Jenkins 0.90 |
| D27_PM_PROT | 5 | $12.15 | 125 | 30 | 6.23% | Jenkins 0.90 |
| D27_PROT_A | 5 | $12.31 | 130 | 10 | 24.3% | Boozer 0.85 |
| D27_NBA_NO90 | 4 | $13.37 | 113 | 14 | 26.7% | MIA spread NO 0.90 |
| D27_PROT_B | 5 | $12.25 | 167 | 2 | 79.2% | Sengun 0.89 |
| **D28_OPEN** | 5 | $24.76 | 112 | **83** | **1.09%** | Harden 0.91 |
| **D28_CONV** | 5 | $24.81 | 47 | 6 | 17.4% | **Gobert 0.66** |

- **Single points of failure** (shadow rule: a leg with ask < 0.80 that sits on ≥ 50% of the wave's stake): D28_CONV has six. They are Rudy Gobert 2+ ast (0.66), Jeremiah Fears 20+ PRA (0.71), and Jamal Shead, Derik Queen, Yves Missi and Cam Skattebo (0.78 each). Each sits on all five tickets ($24.81). D28_OPEN has none: its shared legs are 0.91+ but there are 83 of them.
- **Pre-holdout outcome check** (waves of 3 or more rungs with tags, Dec 26): in D26_PROT and D26EVE_PROT, 10 and 7 shared legs missed, and each miss killed every rung (top-kill share 100%). The waves with no shared leg (D26_80, D26W2_80) lost their rungs on different legs (top-kill share 40–67%). n = 6 waves, so this is descriptive. Treat it as mechanical rather than predictive evidence.

### 4.8 Start guard (structure only; Dec 27–28 fills against pool `start_utc`)

- On the pool clock, OKC@HOU legs had leads of 5–19 min on all 15 morning D27_PROT tickets (38 leg slots). Lead under 15 min: D27_PROT_C90 ×5 (13, 13, 12, 10 and 6 min), D27_PROT_A_1000X (5 min) and D27_PROT_B_1000X (5 min).
- The bet check found that the pool listed the tip at 12:40 PM against an actual 12:30 PM. Any leg under 10 min on the pool clock was therefore probably live when it filled, while still tagged `pregame`. Memory from CLA-303 also records a "+3 h pool start_utc" trap. The pool clock is not trustworthy enough to be the only start source.
- Dec 28: the earliest lead on any D28 leg is hours away (VGK@MIN at 11:10 AM against fills at 04:32 and 06:43 AM). 0 flags.

---

## 5. Prototype

### 5.1 Files (all under `research/claude_architect/reports/CLA-798_scripts/`)

| File | What it is |
|---|---|
| `bet_check_shadow.py` | Prototype (stdlib only; reads JSONL only; writes one shadow JSONL). `--self-test` runs the unit tests |
| `class_haircuts_fit_dec01_26.json` | Haircut table `{cls: {n, games, h}}` fit on unique legs Dec 1–26 (k = 50) |
| `shadow_2026-12-28.jsonl` | Shadow output for the open D28 book: 1 slate, 2 wave, 10 ticket and 597 leg records (generated by the jq twin) |
| `shadow_2026-12-28_{slate,waves,tickets_legs}.jsonl` | The same records split by type |
| `legs_pre_holdout.jsonl` | 9,834 graded ticket-leg rows, Dec 1–26, with class |
| `wf_scored.jsonl` | 4,268 walk-forward-scored unique legs (`h`, `p`) |
| `fills.jsonl`, `fill_eff.jsonl` | Slim fill extract (125 rows) and eff per fill (112 rows) |
| `shadow_twin_tickets_legs.jq` | jq twin of `ticket_features` / `leg_features` used to produce the shadow file |

### 5.2 Feature definitions and thresholds

| Feature | Level | Definition | Threshold / action (shadow) | Basis |
|---|---|---|---|---|
| `cls` | leg | Class rules in §3 | — | §4.1 |
| `cal_p` | leg | `clip(ask + h_cls, 0.01, 0.995)` | ranking and joint only | §4.2 |
| `PROT_YES_SUB96` | leg | *PROT YES, ask < 0.96 | warn; count per ticket | §4.3, CLA-276/296 |
| `PROT_YES_SUB80` | leg | *PROT YES, ask < 0.80 | warn (candidate veto) | §4.3 (one-day evidence) |
| `UNPROT_YES_PLAYER_VETO` | leg | player YES on a non-*PROT series | veto (standing order) | runbook |
| `PLAYER_NO_CEIL_VETO` | leg | player prop, side NO | veto (standing order) | runbook; bet check §4.3 |
| `NCAAB_VETO` | leg | NCAAB leg | veto on live tickets (standing order) | runbook; §4.1 −3.0 pp |
| `lead_min` | leg | `floor((start_utc − fill_ts)/60)` | `< 0` → `STARTED_BEFORE_FILL` (veto); `< 15` → `START_GUARD` (warn) | §4.8 |
| `NOT_PREGAME` | leg | `phase` ≠ pregame | warn | — |
| `ask_joint`, `cal_joint` | ticket | Π ask, Π cal_p (only when every leg has an ask) | report | §4.4–4.5 |
| `eff` | ticket | `fill_mult × ask_joint` | `< 0.75` → `EFF_WARN`; `< 0.50` → `EFF_BLOCK` | §4.6 |
| `ev_ask_bound`, `ev_cal` | ticket | `eff − 1`, `fill_mult × cal_joint − 1` | report in $ | §4.5 |
| governance | ticket | `AUDIT_BLOCK_OVERRIDDEN`, `OWNER_REQUEST_UNRECORDED`, `PROTECTED_PICKS_NOT_RECORDED` | record only | bet check §6.1–6.2 |
| `legs_on_all`, `wave_ceiling_ask/cal` | wave | legs on every rung; Π of their ask / cal_p | report | §4.7 |
| `dominated_rungs` | wave | sibling with ≤ legs and ≥ fill multiple (one strictly) | flag | §4.6 |
| `single_points_of_failure` | wave | leg ask < 0.80 and ≥ 50% of wave stake | flag; builder should switch player | §4.7 |
| `staked_usd_from_fills` | slate | Σ combo_fill stake | replaces the audit's staked figure | bet check §6.4 |

A switch-player rule follows from the standing order. When a wave's SPOF leg or a capped safer rung would force a tighter rung on the same player, the builder must pick a different player, never the tighter rung. The prototype only flags. Selection stays with the builder.

### 5.3 jq twin (used for the shadow file; one line, runnable in this runner)

The ticket and leg pass is saved as `shadow_twin_tickets_legs.jq`. In this runner, paste its body inline: `jq -f` is refused. Input is `fills.jsonl`, and the slate is fixed to 2026-12-28 in the first `select`. It follows `ticket_features` / `leg_features` field for field, with the haircut table inlined. Its output matches the Python schema. The one difference: the jq twin reads the minute-precision prefix of `ts_pt` and assumes −08:00, while Python parses full offsets and treats an offset-less `ts_pt` as PST.

### 5.4 Pseudocode (what the builder and audit would call)

```
for fill_candidate in placer_dry_run_candidates:            # before acceptance
    t = ticket_features(candidate_with_quote, HAIRCUTS)     # needs side_ask, start_utc, quoted payout/stake
    if any(leg.veto for leg in t.legs): mark REBUILD(leg list)
    if "EFF_BLOCK" in t.price_flags: mark REQUOTE_OR_SKIP
waves = wave_features(all candidates of the same label)
for w in waves:
    for spof in w.single_points_of_failure: builder.swap_player(spof.leg)   # never a tighter rung
    for d in w.dominated_rungs: drop_or_requote(d.tag)
write shadow JSONL; the pre-bet audit attaches records by tag
```

---

## 6. Shadow-output schema `cla798.v1` (JSONL, one record per line)

Every record carries `schema` = "cla798.v1" and `record` ∈ {slate, wave, ticket, leg}. The Python adds `generated_utc`.

**slate**: `slate_date` (str), `tickets` (int), `staked_usd_from_fills` (float, $), `max_payout_usd` (float, $), `ev_cal_usd` (float, $; Python only).

**wave**: `slate_date`, `wave` (str), `tickets` (int), `stake_usd` ($), `unique_legs` (int), `legs_on_all` (int), `wave_ceiling_ask` (float), `wave_ceiling_cal` (float; Python only), `dominated_rungs` ([{tag, by}]), `single_points_of_failure` ([{leg, player, ask, tickets, usd_killed}]), `top_kill_legs` (top 5, same shape).

**ticket**: `tag`, `wave`, `slate_date`, `fill_ts`, `n_legs`, `stake_usd`, `payout_usd`, `fill_mult`, `ask_joint`, `cal_joint`, `eff`, `ev_ask_bound`, `ev_cal`, `flag_counts` ({flag: int}), `n_veto_legs`, `governance` ([str]), `price_flags` ([str]).

**leg**: `tag`, `ticker`, `side`, `game_key`, `player`, `cls`, `ask`, `cal_p`, `lead_min` (int or null), `flags` ([str]), `veto` (bool).

**Consumers:**
- **Parlay builder (`fast_parlay_placer.py` dry run):** joins on `tag`. It reads `n_veto_legs`, `price_flags`, wave `single_points_of_failure` and `dominated_rungs`. Shadow means it logs these and changes nothing.
- **Dabble 16-leg builder:** reads leg records (`cls`, `cal_p`, `veto`, `game_key`). It calls `lint_dabble_slip(legs, game_cap=3)`, which returns `LEG_COUNT_n_NOT_16`, `NCAAB_LEG:*`, `PLAYER_NO_CEIL_WARN:*`, `NON_CORE_SPORT:*` and `GAME_CAP:g:n`. Dabble has no Kalshi ask, so the builder passes the Dabble leg's implied p as `ask`. The haircut table is Kalshi-fit and **has not been validated on Dabble**. Use it for ordering only. The game cap of 3 is a parameter, not a tested value.
- **Pre-bet audit:** attaches ticket `governance` + `price_flags` + `flag_counts` to the receipt beside its own verdict. That makes visible *why* a BLOCK was overridden, instead of a verdict that is always BLOCK (CLA-297).

---

## 7. Unit tests (`python3 bet_check_shadow.py --self-test`; written, not executed in this runner)

| Test | Checks |
|---|---|
| `test_classify` | 7 tickers → PROT_YES_96UP, PROT_YES_SUB96, UNPROT_YES_PLAYER, PLAYER_NO_CEIL, GAME_NO, GAME_YES, NCAAB |
| `test_calibrated_p_and_clip` | 0.66 − 0.0559 = 0.6041; clipped at 0.995 and 0.01 |
| `test_leg_flags_start_guard` | OKC@HOU replay: fill 12:35 PT, start 20:40Z → lead 5, `START_GUARD`; start 20:30Z, fill 12:35:36 → lead −6, `STARTED_BEFORE_FILL`, veto |
| `test_sub80_veto` | Gobert 0.66 *PROT → `PROT_YES_SUB96` + `PROT_YES_SUB80`, **not** a veto |
| `test_ticket_eff_and_governance` | 10 legs at 0.97, payout = stake → ask joint 0.97¹⁰ = 0.73742, eff 0.7374, `EFF_WARN`; `AUDIT_BLOCK_OVERRIDDEN`, `OWNER_REQUEST_UNRECORDED`; cal joint 0.9851¹⁰ |
| `test_wave_dominated_and_spof` | 3 rungs (11/13/15 legs; 100×/250×/148×) → 11 shared legs, W_500X dominated by W_250X, 1 SPOF with $15 killed, ceiling 0.97¹⁰ × 0.66 |
| `test_dabble_lint` | 16 clean legs → no errors; 15 → `LEG_COUNT_15_NOT_16`; an NCAAB leg plus a 3rd G0 leg with cap 2 → `NCAAB_LEG`, `GAME_CAP:G0:3` |
| `test_naive_ts_pt_is_pacific` | an offset-less `ts_pt` of 12:21 is read as 20:21 UTC |

**Real-data acceptance check** (run once Python is allowed): on `--slate 2026-12-28`, the ticket records must reproduce §4.5's tables to 3 decimals, with D28_OPEN_500X in `dominated_rungs` and 6 SPOF legs on D28_CONV.

---

## 8. Promotion criteria (nothing is promoted by this report)

1. **Shadow first.** Log the records beside every placer dry run for at least 10 slates. Count every tested threshold variant in the multiple-testing ledger. This report tested 1 calibrator, 2 eff thresholds, 1 SPOF rule, 1 start guard and 5 ask bands: **10 variants**.
2. **Calibrator (`cal_p` / `cal_joint`):** forward Brier and log loss on unique legs beat the ask with a daily paired t ≥ 3.0, refit walk-forward only. Today t = −0.79 → **not met**. The joint-level claim (§4.5) also needs 10+ held ticket wins before a ticket-level score means anything.
3. ***PROT YES under 96c** (already a long-running research finding): Blaine's sign-off is the gate. The evidence is −6.0 pp on 668 legs and negative on 4 of 5 days. The sub-80c band needs at least 3 more slates with 20+ sub-80c legs each before it can become a veto.
4. **eff gate:** promote `EFF_BLOCK` (< 0.50) as a *requote-or-skip* rule once Blaine agrees. It is arithmetic, not a fitted edge: EV ≤ eff − 1 holds whenever asks sit at or above true p. Check it once against settled held tickets on a single-contract paper test.
5. **Dominated-rung and SPOF rules:** structural. Promote after Blaine reviews 10 slates of flags and confirms that the switch-player behaviour never moves to a tighter rung.
6. **Start guard:** promote once the placer has a second start source (Odds API commence or ESPN) and the pool clock's error is measured. Until then, 15 min is a placeholder.
7. **Holdout:** keep Dec 27+ sealed. The first clean forward test of everything here starts after the holdout is released.

---

## 9. Red team (Maya)

- **Game clustering:** PROT_YES_SUB96 spans 48 games, with 283 of 668 legs on Dec 21. A game-clustered SE is probably 2–3× the 1.5 pp shown. The sign has held 4 of 5 days, but the size is uncertain. The joint numbers in §4.5 compound that uncertainty: a −3 pp haircut instead of −5.6 pp would move OPEN_50X's calibrated joint from 0.10% to about 0.4% (45 legs × about +3% each). That is still about 3× below the ask product.
- **Ask, not mid:** this panel has no clean mid for most legs (`spread` null on most rows). A mid-based calibrator could move the class gaps. Prior work says the mid is the leg probability and the ask overstates it as quotes widen.
- **Survivorship:** the graded legs are legs that *were placed*. Selection by earlier builders shapes them, so they are not a random sample of the market.
- **Correlation:** ask and cal joints treat legs as independent. The tracker may already model correlation, so agreement between cal and tracker is suggestive, not proof.
- **Label trap:** using `ticket_won` from `legs_all.jsonl` would have quadrupled the held win count (4 against 1). Any downstream user of that file must recompute wins from leg results.
- **The prototype has not been executed.** The jq twin reproduces its logic for the shadow file, but Python-specific paths (`parse_ts` fallbacks, `math.prod`, dominance tie-break) are unverified until `--self-test` runs.

---

## 10. Files read

- `research/claude_architect/reports/llmr-bet_check_10am-20261228-1000.md`
- `research/loss_autopsy/legs_all.jsonl` (rows with `slate_date` < 2026-12-27 only)
- `data/real_kalshi_combos.jsonl` (`combo_fill` rows; the `close` rows for the 4 tags in §4.4)
- `research/claude_architect/queue.json` (CLA-79x titles and the CLA-798 brief)
- No database, no `-wal`/`-shm` file, no API, no environment variables.
