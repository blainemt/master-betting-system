# CLA-790 — Walk-forward validation of CLA-760 (cross-sport transfer of gate v2 → v2.1), pass 3

Claude Architect, Worker 8. Written 2026-12-28, 11:04 to about 11:35 AM PT. Research, spec and prototype only. I placed no bets, sent or accepted no RFQs, edited no production code, opened no SQLite database or `-wal`/`-shm` file, restarted no daemons and made no git commits.

**Holdout.** The newest graded games are on **December 26, 2026**. I kept only legs whose ticker game token is `26DEC26` or earlier, and I took their grades from `CLA-171_scripts/dec26_legs.jsonl`, which covers Dec 26 games only. The combined panel has **0 tickers with a Dec 27+ token**. Several Dec 26 tickets also carry sealed Dec 27+ legs. I did not read those legs' outcomes, so I report ticket results only as "had at least one Dec 26 miss".

Scope is the six core sports. NCAAB appears only as research rows; it stays off live tickets.

**Tools.** `python3` needs approval in this runner, so every number comes from single-line inline `jq`. The programs are in `CLA-790_scripts/README.md`, and the outputs are the `t1…t5`/`w1` JSON files beside it. The Python in §7 is a spec-level prototype and **was not executed**.

---

## 0. Bottom line

CLA-760 fitted its cross-sport claims on Dec 1–25 placed legs. This pass tests them three ways:
- **chronologically**, across Dec 1–12 (P1), Dec 13–25 (P2) and a **new out-of-sample forward day, Dec 26 (P3)**: 1,501 graded ticket-legs on 39 tickets, none of them in CLA-760;
- with an **expanding-window walk-forward**: a learned correction applied to each later date;
- with one **reconciliation check** against CLA-714's own shadow labels.

| CLA-760 claim | Walk-forward / forward result | Verdict |
|---|---|---|
| In-play legs lose ~3–5 points against their ask (BLOCK_PHASE) | Unique legs, in-play minus pregame: P1 **+0.8** (SE 4.1), P2 **−4.5** (2.2), **Dec 26 forward −0.4 (2.9)**. Only P2 shows the loss. A learned in-play haircut improves Brier by **−0.0007 per in-play leg** (4 of 8 test dates better) | **Reject as an alpha or probability claim.** Keep the block only as a **process control**: the standing order prefers pregame tickets |
| Floor on the mid (v2-F) saved NBA −10.5 points | The −10.5 is **entirely legs filled below 85¢ on the ask** (−18.2, SE 5.6, 270 ticket-legs). Legs that **pass on the ask but fail on the mid hit +6.3 above their ask** (SE 3.1, 123 ticket-legs, 47 games). Unique NBA: P1 +1.0, P2 +7.1 (3.2), Dec 26 −13.6 (7 legs) | **CLA-760's savings claim is retracted.** The mid floor stays only to comply with Blaine's requested floor, and it costs supply |
| `*PROT` YES needs ≥ 96¢ | ≥ 96¢: P2 **39/39**, Dec 26 **51/51**. 90–96¢: P2 −7.8 (3.3), **Dec 26 −5.2 (2.3)**. Inverse-variance pooled −6.1 (1.9), t −3.2. The Dec 26 day alone gives t −2.3 | **Confirmed forward.** The rule is already in v2; no change |
| Exposure cap of 3 tickets per leg | Legs on 4+ tickets: P1 −2.7 (2.8), P2 −3.5 (2.4), **Dec 26 −3.7 (1.8)**. Pooled −3.4 (1.3), t −2.7. On Dec 26, **75%** of miss-ticket-legs came from legs on 4+ tickets | **Confirmed in all three periods.** It is an exposure control and stays at 3 |
| NHL CLV inverts (`clv_direction_valid = false`) | NHL legs with CLV ≤ −2¢ beat their ask in every period: +13.8 (19 legs), +10.4 (8), +8.7 (Dec 26, 4) | **Holds.** NHL stays `false` |
| NHL in-play loss (−7.0) | The loss sits in **player NO ceilings** (−5 to −30 by depth). Non-ceiling NHL in-play legs run about −2.1 (97 ticket-legs) | Already covered by the standing ban on NO ceilings. **No NHL-specific rule** |

**New leads (shadow only):**
- **S790-1: in-play tail-total NO legs beat their ask in every period.** +6.7 (SE 3.4, 31 legs), +3.8 (5.9, 36), +6.8 (7.9, 8). Pooled +6.1 (SE 2.8, t 2.2, 75 legs, about 41 games). This is the mirror of the phase rule. It sits under the t ≥ 3 bar, and the standing order is pregame, so it stays research only.
- **S790-2: in NBA, in-play legs placed in the first 30 minutes after tip are the worst.** −5.9 (SE 1.4, ticket-weighted, 207 legs, 12 games). Legs placed after 75 minutes ran +0.7.

**Process finding (Dec 26):**
- **15 of 39 Dec 26 tickets carried in-play legs**, $83.90 of stake in all.
- Four `D26LATE_*` tickets were placed 20:08–20:15 PT with **every leg in play** (77 legs, 17 Dec 26 misses).
- The phase gate therefore did not stop live after-start tickets that day. Whether Blaine asked for them is not on disk.

**Nothing is promoted.** The deliverable is:
- a corrected v2.1 rationale table;
- a walk-forward monitor spec (`cla790.gate_wf.v1`) that re-scores every gate component on each new graded slate;
- promotion criteria (§8).

**In dollars:** CLA-760 valued blocking three in-play legs on a $5.00 Protected ticket at about **$0.84**. On the Dec 26 forward day the in-play differential is −0.4 points per leg, which is worth about **$0.07**. The P2 figure does not carry forward, so no dollar saving can be claimed for the block.

---

## 1. Inputs

| Source | Rows | Use |
|---|---:|---|
| `CLA-760_scripts/j760.jsonl` | 8,440 ticket-legs (8,194 graded with ask), 215 tickets, Dec 1–25 | Historical panel: fill ask, `y`, `lead_h`, tracker as-of and last quote, game key |
| `data/real_kalshi_combos.jsonl` `combo_fill` rows, slate date Dec 26 | 1,599 Dec 26 game legs on 40 tickets | **New forward day**: placement time `ts_pt`, side ask, series |
| `CLA-171_scripts/dec26_legs.jsonl` | Dec 26 graded legs | Outcome `y`, and the ask for the four untracked/manual tickets whose fill rows carry no leg asks (170 legs) |
| `CLA-781_scripts/g781.jsonl`, `rows781.jsonl` | 18 Dec 26 NBA/NHL tips; 147 Dec 26 legs with tracker quote paths | Start times; as-of and last pre-tip quotes for Dec 26 |
| `data/raw/nfl_games.csv`, `data/raw/cfb/games.jsonl` | 2 NFL and 5 NCAAF Dec 26 games | Kickoffs (§README) |
| `CLA-714_scripts/shadow_v2_placed_dec01_25.jsonl` | 8,392 v2 shadow rows | Reconciling FAIL_FLOOR (§2.4) |

**Combined panel `p790.jsonl`:** 9,695 graded ticket-legs on 254 tickets.
- `lead_h` is missing on 940 of them: NFL 216, NBA 659, NCAAB 52, NHL 13.
- Dec 26 coverage: NBA 1,357 legs (8 games), NFL 163 (2), NHL 66 (10), NCAAF 13 (5).

**Phase.** `lead_h < 0` means the leg was placed after the game started. Dec 26 placement times and tips are both in the Pacific wall clock, read as UTC.

**Statistics:**
- Residual is y − ask, in points.
- SEs are clustered by game.
- "Unique" means one row per date × leg × phase. That keeps a leg placed both before and after the start as two rows.
- Pooled figures are inverse-variance weighted across the three periods.

---

## 2. Walk-forward tests

### 2.1 Phase rule by period (`t5_phase_period.json`, unique)

| Period | Pregame n / g / res (SE) | In-play n / g / res (SE) | In-play − pregame (SE) | Brier pre / in-play |
|---|---|---|---|---|
| P1 Dec 1–12 | 1,832 / 197 / −0.8 (1.0) | 77 / 32 / 0.0 (4.0) | +0.8 (4.1) | 0.1234 / 0.0835 |
| P2 Dec 13–25 | 1,906 / 108 / −0.2 (1.0) | 501 / 31 / **−4.7 (1.9)** | **−4.5 (2.2)** | 0.0988 / 0.1414 |
| **P3 Dec 26 (forward)** | 306 / 24 / −2.0 (2.0) | 88 / 9 / −2.4 (2.1) | **−0.4 (2.9)** | 0.1234 / 0.1005 |

Subsets, in-play minus pregame:

| Subset | P1 | P2 | P3 forward |
|---|---|---|---|
| No NO ceilings, no NCAAB | +4.4 | −4.4 | **+1.7** |
| Ask ≥ 0.90 | +0.2 | −3.1 | −1.0 |
| Live-eligible (no NCAAB, no ceilings, no unprotected YES, `*PROT` only at ≥ 96¢) | −6.7 | −8.5 | −4.8 (SE 6.4; 52 vs 33 legs) |

On Dec 26 alone, ticket-weighted (`t1_dec26_phase.json`): in-play −4.6 (SE 1.7, 204 ticket-legs) against pregame −3.1 (SE 1.7, 1,297), a gap of −1.5. Per unique leg: +0.3 (SE 3.2, 68 legs, 9 games) against −2.0. By sport, unique in-play: NBA 0.0 (42 legs), NHL −1.0 (19), NFL +5.7 (7).

**Reading.** CLA-760's in-play loss is a Dec 13–25 effect. It is consistent with CLA-760's own split (Dec 1–12 +0.6). On the only data CLA-760 never saw, the gap is −0.4 ± 2.9. The live-eligible subset keeps a negative sign in every period, but its SEs are 5–6 points.

### 2.2 Learned in-play haircut, expanding window (`w1_wf_phase_haircut.json`)

**Method.** For each test date d ≥ Dec 8, the train set is every unique leg with date < d.
- Arm 1: p = ask + h, where h is the shrunk mean residual of the leg's phase in train (shrinkage n/(n+200)).
- Arm 2: a per-sport in-play h, shrunk n/(n+100).
- Each arm is scored on the date-d legs against Brier(ask).

| Test date | Train in-play n | h_in-play (pts) | Test in-play n | Test in-play res | Test pregame res | ΔBrier in-play (Arm 1, sum) |
|---|---:|---:|---:|---:|---:|---:|
| Dec 8 | 9 | +0.2 | 68 | −0.5 | −4.9 | +0.002 |
| Dec 16 | 77 | 0.0 | 74 | −3.2 | +1.0 | +0.001 |
| Dec 17 | 151 | −0.7 | 12 | +25.2 | +2.6 | +0.040 |
| Dec 18 | 163 | +0.2 | 25 | −13.7 | +1.3 | +0.013 |
| Dec 21 | 188 | −0.7 | 64 | −16.7 | −1.8 | −0.146 |
| Dec 22 | 252 | −3.0 | 82 | −1.5 | 0.0 | −0.001 |
| Dec 23 | 334 | −2.7 | 244 | −3.6 | −0.5 | −0.304 |
| **Dec 26** | 578 | −3.0 | 88 | −2.4 | −2.0 | −0.048 |

Totals over 3,855 test legs, 657 of them in play:
- Arm 1: ΔBrier **−0.00007 per leg overall** and −0.00067 per in-play leg (in-play Brier(ask) 0.1296).
- Arm 2: −0.00005 per in-play leg.
- 4 of 8 test dates improved.

A correction that makes no measurable calibration gain is not earned, so **reject**.

### 2.3 Bucket tables: 90%+ legs, protected floors, NO ceilings, tail-total boosters (`t2_buckets.json`, unique)

**Price band × phase (all periods), reliability:**

| Ask band | Pregame n / hit / ask / res (SE) / Brier | In-play n / hit / ask / res (SE) / Brier |
|---|---|---|
| < 0.80 | 529 / 0.709 / 0.713 / −0.4 (2.0) / 0.2033 | 82 / 0.695 / 0.742 / −4.7 (6.0) / 0.2142 |
| 0.80–0.85 | 503 / 0.809 / 0.823 / −1.4 (1.9) / 0.1541 | 86 / 0.767 / 0.826 / −5.8 (3.2) / 0.1808 |
| 0.85–0.90 | 1,181 / 0.870 / 0.872 / −0.2 (0.9) / 0.1123 | 195 / 0.831 / 0.871 / −4.1 (3.4) / 0.1421 |
| 0.90–0.96 | 1,642 / 0.912 / 0.922 / −0.9 (0.8) / 0.0801 | 232 / 0.897 / 0.926 / −2.9 (2.0) / 0.0926 |
| ≥ 0.96 | 189 / 0.984 / 0.975 / +0.9 (0.8) / 0.0156 | 71 / 0.944 / 0.971 / −2.8 (3.2) / 0.0534 |

Pooled, pregame legs are calibrated to the ask within 1.4 points in every band. In-play legs sit 2.8–5.8 points under in every band, but that pooled table is weighted toward P2 (501 of 746 in-play legs).

**90%+ legs by sport:**

| Sport | Pregame | In-play |
|---|---|---|
| NBA | 1,310 / 91 g / −0.7 (0.9) | 208 / 23 g / **−5.4 (2.3)** |
| NHL | 252 / 31 g / +0.6 (2.0) | 50 / 16 g / −0.3 (4.3) |
| NCAAB (research) | 226 / −2.3 (2.1) | 24 / +6.3 (0.4) |
| NFL | 43 / 2 g / −1.9 | 21 / 2 g / +5.4 |

**`*PROT` YES by band and period.** There are no `*PROT` legs before Dec 13.

| Band | P2 Dec 13–25 | **P3 Dec 26 (forward)** |
|---|---|---|
| ≥ 96¢ | **39/39 hit**, ask 0.975, 17 g | **51/51 hit**, ask 0.980, 8 g |
| 90–96¢ | 192 / 0.844 vs 0.922 / **−7.8 (3.3)** | 78 / 0.872 vs 0.924 / **−5.2 (2.3)** |
| 85–90¢ | 130 / −6.3 (4.1) | 57 / −4.7 (5.1) |
| 80–85¢ | 76 / −0.8 (4.6) | 27 / −15.5 (8.0) |

By class × phase × period:

| Class | Phase | P1 | P2 | P3 forward |
|---|---|---|---|---|
| Player NO ceiling (barred live) | pre | −0.2 (958) | +1.3 (1,048) | +2.0 (106) |
| Player NO ceiling | in-play | −18.9 (14) | −2.5 (237) | — |
| **Tail-total NO** | pre | −0.5 (48) | +0.1 (68) | +9.0 (3) |
| **Tail-total NO** | **in-play** | **+6.7 (3.4; 31)** | **+3.8 (5.9; 36)** | **+6.8 (7.9; 8)** |
| Other game lines | in-play | +0.2 (28) | −10.9 (8.0; 79) | −9.6 (6.0; 13) |
| Unprotected YES props | pre | +0.1 (408) | −0.3 (216) | −4.6 (30) |
| `*PROT` YES | pre | — | −5.3 (2.7; 394) | −4.9 (2.1; 157) |
| `*PROT` YES | in-play | — | −12.2 (7.2; 79) | −2.1 (2.1; 67) |

- **`*PROT` YES under 96¢ fails again on the forward day.** Every `*PROT` deficit comes from the under-96¢ bands, in both P2 and P3.
- **Tail-total NO in play is the one class that beats its ask in all three periods (S790-1).** A plausible mechanism: an extreme total is placed when the game state already makes the tail remote, and the market prices it with a fixed premium. It is untested, and the sample is 75 legs.
- **Player NO ceilings** are calibrated pregame (P2 +1.3, P3 +2.0). The standing ban stays, because it is a ticket-construction rule (CLA-305/306/321), not an accuracy finding.

### 2.4 Floor on the mid: the CLA-760 claim does not survive reconciliation (`t3_floor_clv.json` + inline T3b)

CLA-760 §2.4 reported that NBA legs v2 failed on the floor ran **−10.5 under their fill ask** (393 legs), and called that the floor's saving. Splitting CLA-714's own FAIL_FLOOR rows by fill ask:

| Sport | FAIL_FLOOR, fill ask < 0.85 | FAIL_FLOOR, fill ask ≥ 0.85 (the floor's marginal effect) |
|---|---|---|
| NBA | 270 / 42 g / hit 0.607 vs 0.789 / **−18.2 (5.6)** | 123 / 47 g / 0.919 vs 0.855 / **+6.3 (3.1)** |
| NCAAB | 278 / −2.6 (4.9) | 28 / +7.6 (5.2) |
| NHL | 239 / +0.5 (5.9) | 28 / −2.9 (9.0) |

So 69% of NBA FAIL_FLOOR rows are legs the placer filled **below** 85¢, on tickets with lower requested floors such as the `*_80_*` waves. A mid floor adds nothing to those legs that an ask floor would not already do. The legs the mid floor *alone* removes hit **above** their ask.

Unique pregame NBA legs with a clean as-of mid (bid ≥ 0.30, width ≤ 5¢; quote age ≤ 180 s through Dec 25 and ≤ 900 s on Dec 26):

| Period | Mid < 0.85 (ask ≥ 0.85) | Mid ≥ 0.85 |
|---|---|---|
| P1 | 29 legs, +1.0 (6.3) | 391, +0.9 (1.3) |
| P2 | 55 legs, **+7.1 (3.2)** | 522, +0.5 (1.7) |
| P3 forward | 7 legs, −13.6 (18.9) | 26, −5.6 (7.0) |

On the same legs, mid and ask have the same Brier score to within 0.0003 in every sport and period. For example, NBA P2 is 0.0855 for the ask and 0.0858 for the mid; Dec 26 is 0.1511 and 0.1509. On placed legs the mid is no better a probability than the ask. That matches CLA-781: the mid matters for *selection* across the whole tracked universe, not for re-pricing legs already chosen.

**Consequence.** The mid floor stays because Blaine's probability floor applies to the leg probability, and the mid is that probability (CLA-545/781). The record should say it is a **compliance rule that costs supply**, not a source of savings. CLA-760 §0 item 4 and §3 "Floor on mid: Holds (−10.5 saved)" are **retracted**.

### 2.5 CLV validity by sport, including the forward day (`t3_floor_clv.json`)

Unique pregame legs with a clean quote at least 10 minutes after placement:

| Sport | Period | CLV ≤ −2¢ | Flat | CLV ≥ +2¢ |
|---|---|---|---|---|
| NHL | P1 | **+13.8 (5.4; 19)** | −3.1 (162) | — |
| NHL | P2 | **+10.4 (0.5; 8, 3 g)** | −6.8 (24) | — |
| NHL | P3 fwd | **+8.7 (4 legs, 4 g)** | +9.2 (13) | — |
| NBA | P1 | −1.0 (22) | −2.1 (296) | −4.2 (5) |
| NBA | P2 | +1.1 (31) | +1.6 (241) | +3.3 (21) |
| NBA | P3 fwd | −1.1 (11) | +1.5 (74) | **+20.9 (7)** |
| NCAAB | P1 / P2 | −4.7 (52) / −15.2 (11) | −1.9 / +8.9 | −1.6 (8) / — |

- NHL keeps its inversion in every period, on small cells: 31 negative-CLV legs in all.
- NBA's direction is weak in P1 and P2. Dec 26 has the expected sign on 7 positive-CLV legs.
- **Keep the CLA-760 map** (`nba: true`, `cbb: true`, `nhl: false`). Add the caveat that NBA "valid" rests on P2–P3 only.
- CLV remains a report next to realised results, never a grade.

### 2.6 Exposure: the most stable component (`t4_reuse_depth.json`, unique date × leg)

| Period | Legs on 1–3 tickets | Legs on 4+ tickets | Miss-ticket-legs from 4+ legs |
|---|---|---|---|
| P1 | 1,712 / −0.3 (1.0) | 232 / 54 g / −2.7 (2.8) | 233 of 559 (42%) |
| P2 | 2,467 / −0.4 (0.9) | 215 / 47 g / −3.5 (2.4) | 152 of 615 (25%) |
| **P3 fwd** | 224 / −0.3 (2.0) | 150 / 9 g / **−3.7 (1.8)** | **157 of 210 (75%)** |

The sign holds in every period, and pooled 4+ legs run −3.4 (SE 1.3, t −2.7).

One caveat: `nt` is the end-of-day ticket count, not the count known at submit. That is fine for an exposure audit. It is not usable as a pre-bet probability feature, which is why no haircut is fitted.

On Dec 26, three quarters of the ticket-leg losses came from reused legs. `MAX_LEG_TICKETS = 3` is the rule that would have bitten hardest that day.

### 2.7 In-play depth (`t4_reuse_depth.json`, ticket-weighted, all periods)

| | < 60 min (NHL) / < 30 min (NBA) | 60–120 / 30–75 | > 120 / > 75 |
|---|---|---|---|
| NHL NO ceilings | 15 / −20.3 (6.3) | 90 / 4 g / −5.3 (3.5) | 11 / −29.8 (11.3) |
| NHL other legs | 2 / — | 69 / 13 g / −2.3 (3.9) | 26 / +0.5 (3.9) |
| NBA all | **207 / 12 g / −5.9 (1.4)** | 358 / 10 g / −3.5 (1.4) | 84 / 12 g / +0.7 (4.1) |

- **NHL.** Remove the barred ceilings and the NHL in-play loss is about −2.1 (97 ticket-legs, within one SE of zero). This answers CLA-760 §4 test (c): no NHL-specific block is needed beyond the ceiling ban.
- **NBA (S790-2).** The first 30 minutes after tip are the worst window, but these are ticket-weighted cells from 10–12 games each.

### 2.8 Dec 26 tickets

| Group | Tickets | With a Dec 26 miss | Expected all-hit at asks (Dec 26 legs only) | Stake |
|---|---:|---:|---:|---:|
| Carrying ≥ 1 in-play leg | 15 | 15 | 0.47 | $83.90 |
| — of which every leg in play (`D26LATE_PROT_100X/250X/500X/1000X`) | 4 | 4 (17 misses on 77 legs) | — | $19.99 |
| Pregame only | 24 | 23 | 1.56 | — |

- Tickets with in-play legs averaged 61 graded Dec 26 legs, and only 4 of the 15 lost solely on in-play legs.
- **For multiplier efficiency** the issue on Dec 26 was ticket length and reuse, not phase. 39 tickets were expected to produce about 2.0 all-hit Dec 26 subsets at the asks, and at most one did.

### 2.9 Dabble 16-leg

There are no Dabble slips on disk after Dec 11 (CLA-055 extract; `data/dabble_board` ends Nov 14). The Nov–Dec legs average a model p of 0.62–0.73, so none of the v2.1 components can be walked forward on Dabble. **Untested.**

---

## 3. Corrected v2.1 component table

This replaces CLA-760 §3 where marked.

| Component | NBA | NHL | NCAAB (research) | NFL | NCAAF | MLB | Status after pass 3 |
|---|---|---|---|---|---|---|---|
| Clean mid = p_leg | Brier = ask (±0.0003) | Same | Same | Untestable | Untestable | Untestable | Holds as a definition; no re-pricing gain on placed legs |
| BLOCK_PHASE | P2 −3.1…−5.4; **fwd 0.0 unique** | Loss is ceilings | No loss | Fwd +5.7 (7 legs) | No in-play legs | — | **Process control only** (changed) |
| Floor on mid | **Marginal legs +6.3 (changed)** | −2.9 (28) | +7.6 (28) | No quotes | — | — | Compliance, not savings (changed) |
| `*PROT` ≥ 96¢ | 90/90 hit P2+P3; 90–96¢ −6.1 pooled | No series | No series | 2 games | No series | No series | Confirmed forward |
| Exposure cap 3 | −3.4 pooled; 75% of Dec 26 kills | Same rule | Same rule | Same rule | Same rule | Same rule | Confirmed in all 3 periods |
| CLV direction | Valid (weak P1) | **Invalid in all 3 periods** | Valid | Untested | Untested | Untested | Unchanged |
| Learned in-play haircut | ΔBrier ≈ 0 | ≈ 0 | — | — | — | — | Rejected (new) |
| Tail-total NO in play | — | — | — | — | — | — | Shadow lead S790-1 (new) |

---

## 4. Per-sport notes

- **NBA.** This is the only sport where the in-play cells keep a negative sign at 90%+ (−5.4). The forward day is flat (0.0 on 42 unique legs).
  - The 30-minute window (S790-2) is the place to look next.
  - Before any claim, record a v2.1 shadow row with `phase_src` for every NBA leg.
- **NHL.**
  - The ceiling ban already removes the NHL in-play loss.
  - CLV stays invalid.
  - Dec 26 pregame NHL legs went **24/24** (+9.1). That is a small forward cell, not a lead.
- **NFL.** Dec 26 had two games:
  - pregame unique legs −13.3 (SE 7.6, 29 legs);
  - in-play legs +5.7 (7 legs);
  - `*PROT` legs on both games.

  With two games no NFL cell can carry a verdict. The CLA-760 NFL test plan (at least 4 slates, schedule-joined phase) stands.
- **NCAAF.** Dec 26 had 13 bowl legs on 5 games, and 10 of them had an ask (+6.6, SE 18.6). The two `BOWL20_*` tickets were placed at 22:45 PT on Dec 25, before every kickoff. The two untracked 18:36–18:43 PT tickets carried bowl legs after the 16:30 PT last kickoff, so those legs were in play.
  - The v2.1 resolver needs `league_schedule` for NCAAF: ESPN `games.jsonl` `kickoff` resolves all 5 Dec 26 games.
- **MLB.** Off-season; no change to CLA-760 §4.
- **NCAAB.** Research only. Pregame 90%+ legs ran −2.3 (2.1); the exclusion stays.

---

## 5. Exact feature definitions and thresholds (unchanged from CLA-760 unless marked)

| Feature | Definition |
|---|---|
| `lead_min` | (start_ts − t_submit)/60, with `start_ts` from `espn_summary` → `league_schedule` (NBA/NHL API, nflverse `gametime` ET, ESPN CFB `kickoff`, Stats API) |
| `phase_at_submit` | `IN_PLAY` if lead_min < 0, `UNKNOWN` if there is no start from those two sources, else `PREGAME` |
| `inplay_depth_min` (**new, audit**) | max(0, −lead_min); buckets NBA < 30 / 30–75 / > 75, NHL < 60 / 60–120 / > 120 |
| `floor_basis` (**new, audit**) | `ASK_FAIL` if ask < floor; `MID_ONLY_FAIL` if ask ≥ floor and mid < floor; `PASS` otherwise. Post-mortems must separate `MID_ONLY_FAIL`, because those legs historically hit above the ask |
| `prot_band` | ≥ 0.96 / 0.90–0.96 / < 0.90 on the submit mid. Only ≥ 0.96 is eligible (unchanged) |
| `leg_ticket_count_submit` | Open tickets already holding the leg at submit. Switch player at 3 (unchanged; never a tighter rung) |
| `clv_direction_valid` | `{nba: true, cbb: true, nhl: false, nfl: null, ncaaf: null, mlb: null}` (unchanged) |
| `s790_tail_no_inplay` (**new, shadow**) | `cls == tail_total_no and phase == IN_PLAY`. Logged only; tickets stay pregame |

Thresholds carried over, none fitted here: `MIN_BID 0.30`, `MAX_WIDTH 0.05`, `QUOTE_MAX_AGE_S 60`, `PROT_FLOOR 0.96`, `CAP_ASK 0.985`, `MAX_LEG_TICKETS 3`, `MODEL_GAP_FLAG 0.03`.

---

## 6. Shadow-output schema: `cla790.gate_wf.v1` (one row per component × sport × graded slate)

| Field | Type | Notes |
|---|---|---|
| `schema` | str | `cla790.gate_wf.v1` |
| `slate_date` | str | Graded slate. Only dates Blaine has unsealed |
| `component` | str | `phase_block`, `floor_mid_only`, `prot_band`, `exposure_4plus`, `clv_neg_nhl`, `tail_no_inplay`, … |
| `sport` | str | One of the six core sports |
| `n_flag`, `g_flag` | int | Unique legs and games in the flagged group |
| `res_flag`, `se_flag` | num | Mean y − ask (points) and game-clustered SE |
| `res_ref`, `se_ref` | num | Same, for the complementary group |
| `diff`, `diff_se` | num | res_flag − res_ref |
| `brier_ask_flag` | num | Brier of the ask on the flagged legs |
| `cum_n`, `cum_diff`, `cum_se`, `cum_t` | num | Inverse-variance cumulative over **forward dates only** (Dec 26 onward) |
| `holdout` | bool | True for every third forward date. Excluded from `cum_*` and from all tuning |
| `verdict` | str | `KEEP_PROCESS`, `LEAD`, `NULL`, `REVERSED`: from fixed rules, never fitted |

---

## 7. Prototype (Python, not executed)

```python
"""cla790 walk-forward gate monitor (spec prototype; NOT executed in this runner)."""
import math
from collections import defaultdict

def game_clustered(rows):
    """rows: dicts with y, a, g. Returns (n, games, mean_resid_pts, se_pts)."""
    n = len(rows)
    if n == 0:
        return 0, 0, None, None
    m = sum(r["y"] - r["a"] for r in rows) / n
    by_g = defaultdict(float)
    for r in rows:
        by_g[r["g"]] += r["y"] - r["a"] - m
    se = math.sqrt(sum(v * v for v in by_g.values())) / n
    return n, len(by_g), 100 * m, 100 * se

COMPONENTS = {
    "phase_block":    lambda r: r["lead_min"] is not None and r["lead_min"] < 0,
    "floor_mid_only": lambda r: r["ask"] >= r["floor"] and r.get("mid") is not None and r["mid"] < r["floor"],
    "prot_lt96":      lambda r: r["cls"] == "prot_yes" and r["ask"] < 0.96,
    "exposure_4plus": lambda r: r["n_tickets_day"] >= 4,
    "clv_neg_nhl":    lambda r: r["sport"] == "nhl" and r.get("clv") is not None and r["clv"] <= -0.02,
    "tail_no_inplay": lambda r: r["cls"] == "tail_total_no" and r["lead_min"] is not None and r["lead_min"] < 0,
}

def unique_legs(rows):
    seen, out = set(), []
    for r in sorted(rows, key=lambda r: r["t_submit"]):
        key = (r["slate_date"], r["leg"], r["lead_min"] is not None and r["lead_min"] < 0)
        if key not in seen:
            seen.add(key)
            out.append({**r, "a": r["ask"]})
    return out

def score_slate(rows, slate_date, holdout):
    U = unique_legs(rows)
    out = []
    for comp, flag in COMPONENTS.items():
        for sport in sorted({r["sport"] for r in U}):
            S = [r for r in U if r["sport"] == sport]
            F = [r for r in S if flag(r)]
            R = [r for r in S if not flag(r)]
            nf, gf, rf, sf = game_clustered(F)
            nr, gr, rr, sr = game_clustered(R)
            diff = None if rf is None or rr is None else rf - rr
            dse = None if sf is None or sr is None else math.hypot(sf, sr)
            out.append({"schema": "cla790.gate_wf.v1", "slate_date": slate_date,
                        "component": comp, "sport": sport, "n_flag": nf, "g_flag": gf,
                        "res_flag": rf, "se_flag": sf, "res_ref": rr, "se_ref": sr,
                        "diff": diff, "diff_se": dse,
                        "brier_ask_flag": (sum((r["a"] - r["y"]) ** 2 for r in F) / nf) if nf else None,
                        "holdout": holdout})
    return out

def cumulate(history):
    """Inverse-variance pooling of non-holdout forward rows per (component, sport)."""
    acc = defaultdict(lambda: [0.0, 0.0, 0])
    for h in history:
        if h["holdout"] or h["diff"] is None or not h["diff_se"]:
            continue
        w = 1.0 / h["diff_se"] ** 2
        a = acc[(h["component"], h["sport"])]
        a[0] += w * h["diff"]; a[1] += w; a[2] += h["n_flag"]
    res = {}
    for k, (sw, w, n) in acc.items():
        d, se = sw / w, 1 / math.sqrt(w)
        t = d / se
        verdict = ("REVERSED" if t >= 2 and k[0] in ("phase_block", "prot_lt96", "exposure_4plus")
                   else "LEAD" if abs(t) >= 3.0 and n >= 300
                   else "NULL" if abs(t) < 1.0 else "KEEP_PROCESS")
        res[k] = {"cum_diff": d, "cum_se": se, "cum_t": t, "cum_n": n, "verdict": verdict}
    return res
```

Replay parity: on the Dec 26 slate, `score_slate` should reproduce `t1_dec26_phase.json` unique cells (NBA in-play 0.0, SE 3.7, 42 legs) and `t2_buckets.json` P3 cells. That parity run has not been done.

---

## 8. Promotion criteria (Blaine decides; nothing is promoted)

| Component | Forward requirement (Dec 26 onward, holdout dates excluded) | Current forward evidence |
|---|---|---|
| BLOCK_PHASE as a probability haircut | Cumulative forward in-play − pregame ≤ −3 points with t ≥ 3.0 on ≥ 300 unique in-play legs, **and** a walk-forward ΔBrier < −0.002 per in-play leg | −0.4 (2.9) on 88 legs; ΔBrier −0.0007. **Fails** |
| BLOCK_PHASE as process control | `start_src` from espn_summary/league_schedule on ≥ 99% of considered legs; 0 in-play legs on pregame-requested tickets | Dec 26: 15 tickets carried in-play legs. **Not met operationally** |
| Floor on mid (beyond the ask floor) | `MID_ONLY_FAIL` legs ≤ −2 points vs ask with t ≥ 3.0 | NBA +6.3 (3.1). **Fails.** Kept only for floor compliance |
| `*PROT` ≥ 96¢ | Forward 90–96¢ deficit with t ≥ 3.0 | Dec 26 alone −5.2 (2.3), t −2.3; P2+P3 −6.1 (1.9). Already live as a rule; keep counting |
| Exposure cap 3 | Forward 4+ deficit, t ≥ 3.0 | Dec 26 −3.7 (1.8), t −2.1; all periods t −2.7. Already a standing rule |
| `clv_direction_valid` NHL false | NHL negative-CLV legs must not underperform flat legs over 2 forward weeks | Dec 26: +8.7 on 4 legs. Stays false |
| S790-1 tail-total NO in play | t ≥ 3.0 on ≥ 150 forward legs **and** Blaine lifts the pregame preference | +6.1 (2.8) on 75 legs, in-sample periods. Shadow only |
| S790-2 NBA first-30-min window | Unique-leg t ≥ 3.0 on ≥ 15 forward games | Ticket-weighted only. Shadow only |

**Multiple-testing ledger.** This brief tested **14 versions**, listed in `CLA-790_scripts/multiple_testing_ledger.jsonl`. With CLA-664's 13, CLA-714's 13 and CLA-760's 16, the family has **56**. At that count a t of 3.0 is about the Bonferroni 0.15 level, so even a pass would need replication.

**Holdout.** Every third forward slate date is excluded from `cum_*` and from all tuning. Backtest 05 stays first. Results from Dec 27 onward stay sealed until Blaine opens them.

---

## 9. Red team (Maya)

1. **One forward day.** Dec 26 has 88 unique in-play legs on 9 games. "No replication" means the CLA-760 effect is not confirmed. It does not mean the effect has been disproved. The P2 effect (−4.5, SE 2.2) and the Dec 26 null (−0.4, SE 2.9) are statistically compatible.
2. **Dec 26 start times.**
   - NBA/NHL tips come from the tracker's scheduled tip, not the actual puck drop or tip-off.
   - Football starts come from schedule files.
   - A leg placed in the first minutes after a late tip could be mislabelled pregame. That biases toward finding *no* in-play effect, which is the direction of the result, so S790-2 and the forward null both carry this risk.
3. **Dec 26 asks.** 170 legs on four untracked or manual tickets have no fill ask. I filled them from the CLA-171 grade table (`asrc = cla171`), which is a nearby ask, not the fill.
4. **Quote age.** The Dec 26 as-of mid allows 900 s against 180 s through Dec 25, because the tracker is sparse that day. Only 33 NBA Dec 26 legs enter §2.4, so the forward floor cell carries no weight.
5. **Floor reconciliation.** The −18.2 cell mixes requested floors of 0.80 with legs below 0.80. The point stands without it: the *marginal* mid-only cell is positive in P1, P2 and pooled ticket-weighted.
6. **Exposure count** uses end-of-day ticket counts (§2.6), so it is an audit, not a pre-bet feature.
7. **S790-1 was found by scanning classes** (the class × phase × period table). It is the best cell among about 15, and its t of 2.2 is inside the range that chance alone produces across 15 cells.
8. **The `D26LATE_*` operational finding** relies on tracker tips (19:00–19:30 PT) and fill timestamps (20:08–20:15 PT). Those tickets may have been deliberate live tickets requested by Blaine; the ledger does not say.
9. **Leakage.** All outcomes are from games on Dec 26 or earlier, and no Dec 27+ leg outcome was read.

---

## 10. Exploration note (Sora, 15% slot)

This brief writes only under `reports/`, so this section stands in for the `EXPLORATION_LOG.md` entry.

- **Hypothesis for Maya (S790-1 mechanism).** In-play extreme-total NO legs win because the game state at placement already puts the total far from the line while the quote keeps a fixed tail premium. Test: join each in-play tail-total NO leg to the live score at placement (CLA-075 `kq_join`, CLA-124 cushion tables). Regress hit − ask on the required scoring rate compared with the pace so far.
- **Hypothesis (S790-2).** The first 30 minutes after NBA tip are when early foul trouble and rotation surprises show up while prop quotes still carry pregame minutes. Test: split in-play NBA prop legs by whether the player had 2 or more fouls or fewer than 6 minutes at placement (CLA-033 per-quarter extracts).
- **Dead end.** Re-pricing placed legs on the mid: Brier(mid) equals Brier(ask) to 0.0003 in every sport and period. The mid's value is in selection (CLA-781), not in correcting chosen legs.
- **Data gap.** Fills on four Dec 26 tickets carry no leg asks or sides beyond the ticker. The placer receipt should always write `side_ask`, `side_bid` and `start_ts` per leg. That is a spec note, not code.

---

## 11. Reproduction

See `CLA-790_scripts/README.md` (programs X1–X6, W1, T2–T6). Files:
- extracts: `fills2526.jsonl`, `f26*.jsonl`, `q26.jsonl`, `p790.jsonl`;
- results: `t1_dec26_phase.json`, `w1_wf_phase_haircut.json`, `t2_buckets.json`, `t3_floor_clv.json`, `t4_reuse_depth.json`, `t5_phase_period.json`, `multiple_testing_ledger.jsonl`.

No production file was edited.
