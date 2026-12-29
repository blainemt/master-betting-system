# CLA-697 — Walk-Forward Validation: follow-through on CLA-650 (Live and Sharp-Market Integration: "Not found"), pass 2

Claude Architect, worker 6 · 2026-12-28, 07:30–07:50 AM PT · research, spec and prototype only. No bets, no RFQs, no production edits, no daemons touched, no commit.

**What this pass adds.** CLA-650 tested missing-evidence flags as probability offsets and found nothing (10 walk-forward arms, all ΔBrier ≤ +0.0002). It then proposed a fail-closed gate, `cla650.found_live.v1`, with hard BLOCKs G3 (injury not found), G4 (in-play leg without a fresh ask) and G10 (model p missing), plus a shadow tag S650-1 (shallow quote history). It never tested the **gate itself as a filter**. This pass does, chronologically, by leg class and price band, at the ticket level, and against today's pool. It does not repeat CLA-650's phase × flag cells or its offset arms.

**Holdout.** Every graded row is from a game dated Dec 26, 2026 or earlier: the CLA-650 panel `CLA-650_scripts/j650.jsonl` (10,953 placed ticket-legs, 277 tickets, Dec 3–26). No Dec 27+ result was opened. `data/prewarm_pool/latest_pool.json` and `placer_compat_pool.json` (generated 04:31 AM PT Dec 28, unchanged since CLA-650) were read for fields only. Two production files were **read** for logic (`preplacement_gate.py:384,834,2276`, `fast_parlay_placer.py:709`). Nothing was edited.

**Method.** `python3` is not available to this runner. Every number is an inline, read-only `jq` program over the JSONL panel. Programs are in `CLA-697_scripts/README.md`. SEs are game-clustered. Residual r = y − p2, where p2 is the leg price (placer mid → placer ask → tracker mid fallback, as in CLA-557/650). Chronological folds: **dev** Dec 3–15, **test** Dec 16–26, plus an expanding by-date walk-forward over every test date.

---

## 1. Verdict and executive summary

**Verdict: REJECT as a probability or selection rule. Keep the evidence gate as an audit layer, with four amendments (v1.1).** Zero promotions. 195 tests are counted in this pass's ledger. Four dev-fold cells clear the Holm bar (|z| ≥ 3.65), and none of them repeats in the test fold.

1. **Run as a filter, the gate removes good legs, not bad ones.** The CLA-650 hard-block set (G4 ∪ G10) catches 989 priced legs. Those legs hit **85.6% against a mean price of 79.0% (r +6.7, SE 3.9)**. The legs it keeps hit 85.5% at 86.3% (r −0.8). In the expanding walk-forward (a rule blocks a cell only when its prior-date flagged-minus-unflagged gap has z ≤ −2 and n ≥ 30), **blk650, G4, G3, "live" and "not evaluated" never fire on any test date** in any of the 7 class groups. S650-1 fires on 3 days and blocks 87 legs, which hit 87.4% at 89.5% (r −2.1, SE 5.1). Kept-leg hit rate moves 88.0% → 88.1%.
2. **At the ticket level, blocking costs winners.** All 4 realized winning tickets (of 277) were made entirely of flagged legs: three Dec 15 manual NO-ceiling tickets (38, 22 and 28 legs, every leg with no ask and no model p) and one Dec 16 in-play ticket. Suppose each blocked leg is replaced by a same-price leg that hits with probability p2. Expected wins then fall from **4 to 1.94 under blk650, to 1.85 under G10 and to 1.65 under G3**. G4 alone is neutral (4.09). For comparison, two existing cuts are positive under the same counterfactual: *PROT under 96¢ gives 7.35, and unprotected YES props give 5.72.
3. **S650-1 decays out of sample.** Dev: −14.9 pp (n 75, 9 games). Test: −4.0 pp (n 94, 24 games, SE 5.0). 63 of its 169 legs come from one game (SAS–BOS, Dec 11, 18 misses). Without that game it is −4.7 (SE 4.8), and on unique contracts −4.7 (SE 3.6). It stays a tag only.
4. **The one new test-fold gap fails walk-forward.** Pregame 85–90¢ legs whose steam gate could not run ("not evaluated") are −2.5 pp, against +3.3 for legs with a quote path (test fold, SEs 1.5/1.7). Within date × sport × class strata the gap is −4.4 pp (SE 3.2, 10 strata). An expanding offset on those legs makes Brier worse (ΔBrier −0.00022, SE 0.00031). In the dev fold the same cell had the opposite sign (+4.4).
5. **The in-play 60-second ask rule (G4) cannot be validated from disk.** No in-play placed leg has a tracker quote less than 20 minutes old. In-play legs with an old quote are −1.9 (SE 2.1, n 393) and with no quote −1.5 (SE 3.3, n 515), the same within noise. G4 can only be checked with a fresh orderbook GET at placement.
6. **G10 as written would block every booster in today's pool.** Every spread and team-total leg in today's pool (45 of 171) is priced from `sharp_p` with `model_p = null`. `preplacement_gate.py:2276` already fails `missing_model_p` on those legs. CLA-650's G10 ("model_p NOT_FOUND → BLOCK") would make that permanent. In the panel, tail-total NO legs with missing evidence did *better* than found ones: 94.6% at 84.8¢ (n 37) and 100% at 91.5¢ (n 32).
7. **PROT floors are 100% blind.** None of the 2,026 priced *PROT floor legs at 80¢+ had a 60-minute tracker path. Every steam and re-quote gate is NOT_EVALUATED on the main anchor class. The PROT 80–90¢ legs that also carry a block flag are −9.6 pp below other PROT 80–90¢ legs (test, SE 3.5, 10 games). The existing 96¢ *PROT rule already removes them, so this adds no new cut.

**Amendments for `cla697.found_live.v1.1` (§10):** (A1) G10 accepts a FOUND_FRESH sharp probability as the leg probability for team-line and tail-total legs. (A2) G4 becomes NOT_EVALUATED → fresh-GET-required, not BLOCK. (A3) G3 and G10 are audit-record requirements and never selection signals: a manual ticket must *record* a probability, and the gate must not be read as "these legs lose". (A4) Add an `evidence_class_blind` field so post-mortems can separate the classes where the gate never runs (PROT floors).

---

## 2. Data

| Input | Rows | Fields used |
|---|---|---|
| `CLA-650_scripts/j650.jsonl` | 10,953 placed ticket-legs, 277 tickets, 9 classes, Dec 3–26 | `y`, `p2`, `cls`, `sport`, `game`, `d`, `lead` (minutes to start; ≤ 0 = in play), `fA` no ask, `fM` no model p, `fI` NBA no injury label, `nq`/`m60`/`age` pre-placement tracker quote count / mid 60 min earlier / quote age |
| `data/prewarm_pool/latest_pool.json`, `placer_compat_pool.json` | 171 legs, Dec 28 04:31 PT | `leg_type`, `model_p`, `sharp_p`, `prob_source`, `injury_status`, `side_bid/ask`, `phase`, `start_source` (fields only) |

Priced legs: 9,764. Priced and at least 80¢: 7,935 (dev 2,187, test 5,748). Class counts: PROP_CEILING_NO 4,922 · PROT_FLOOR_YES 2,626 · STD_PROP_YES 1,318 · ALT_SPREAD_NO 684 · TAIL_TOTAL_NO 561 · TOTAL_FLOOR_YES 505 · MONEYLINE_YES 202 · SPREAD_YES 79 · MONEYLINE_NO 56. Tickets: median 35 legs. 4 won, 16 missed by exactly one leg, 22 by two.

**Gate-rule proxies on the panel (exact definitions)**

| Code | Definition on j650 row | CLA-650 rule |
|---|---|---|
| `g4` | `lead ≤ 0 and fA` | G4: in play without a fresh ask (proxy: no ask recorded at all) |
| `g10` | `fM` | G10: model p missing |
| `g3m` | class ∈ {PROT_FLOOR_YES, STD_PROP_YES, PROP_CEILING_NO}, pregame, `fM` | G3: player not found in the model/injury file (today's G3 cases are exactly the `NO_MODEL_P` props) |
| `g3i` | same classes, pregame, NBA, `fI` | G3 alternative: no tracker injury label |
| `blk650` | `g4 or g10` | the CLA-650 hard-block set |
| `ne` | `nq` null/0 or `m60` null | G8: steam NOT_EVALUATED |
| `s1` | pregame, `nq > 0`, `m60` null | S650-1 shallow history |
| `live` | `lead ≤ 0` | in-play placement |
| `g2` | class STD_PROP_YES | G2: YES prop without *PROT (standing order; control) |
| `prot96` | PROT_FLOOR_YES and `p2 < 0.96` | existing 96¢ *PROT rule (control) |

---

## 3. T1 — each rule as a filter, all priced legs

| Rule | Flagged n / games | Hit | Mean p2 | r (SE) | Brier | Kept n | Kept hit | Kept r (SE) | Kept Brier |
|---|---|---|---|---|---|---|---|---|---|
| g2 (control) | 1,093 / 98 | 81.5 | 84.9 | **−3.4 (2.7)** | 0.139 | 8,671 | 86.0 | +0.4 (1.0) | 0.121 |
| g3m | 422 / 39 | 84.1 | 78.7 | +5.4 (7.4) | 0.154 | 9,342 | 85.6 | −0.3 (0.9) | 0.121 |
| g3i | 2,397 / 75 | 86.5 | 88.0 | −1.4 (1.4) | 0.113 | 7,367 | 85.2 | +0.4 (1.1) | 0.126 |
| g4 | 162 / 30 | 88.9 | 87.1 | +1.8 (2.5) | 0.099 | 9,602 | 85.5 | −0.1 (0.9) | 0.123 |
| g10 | 827 / 82 | 85.0 | 77.4 | +7.6 (4.6) | 0.151 | 8,937 | 85.6 | −0.7 (0.9) | 0.120 |
| blk650 | 989 / 107 | 85.6 | 79.0 | +6.7 (3.9) | 0.143 | 8,775 | 85.5 | −0.8 (0.9) | 0.121 |
| s1 | 169 / 33 | 79.3 | 88.1 | **−8.8 (4.0)** | 0.168 | 9,595 | 85.6 | +0.1 (0.9) | 0.122 |
| ne | 5,564 / 186 | 85.7 | 85.9 | −0.2 (1.2) | 0.123 | 4,200 | 85.3 | +0.2 (1.3) | 0.123 |

Read: removing blk650, G10 or G3m legs **lowers** the kept set's residual (−0.8, −0.7, −0.3), because the removed legs beat their price. Flagged Brier is higher only because flagged legs are cheaper (77–79¢); Brier tracks the price level, so the residual is the fair comparison. Only the controls g2 and s1 remove legs that miss more often than their price says.

---

## 4. T2 — class × price band × rule (legs at 80¢+, all dates)

Flagged versus unflagged, residual vs price in pp (game-clustered SE). Cells with fewer than 20 flagged legs are omitted.

| Class | Band | Rule | Flagged n/g · hit · p · r (SE) | Unflagged n/g · hit · p · r (SE) |
|---|---|---|---|---|
| PROT_FLOOR_YES | 80–90 | blk650 | 110/10 · 73.6 · 85.1 · **−11.5 (2.9)** | 1,025/42 · 84.3 · 86.1 · −1.9 (2.0) |
| PROT_FLOOR_YES | 90+ | blk650 | 71/10 · 95.8 · 93.8 · +2.0 (1.4) | 820/42 · 89.6 · 92.7 · −3.1 (2.1) |
| PROT_FLOOR_YES | 80–90 | ne | 1,135/42 · 83.3 · 86.0 · −2.8 (1.9) | **0** |
| PROT_FLOOR_YES | 90+ | ne | 891/42 · 90.1 · 92.8 · −2.7 (1.9) | **0** |
| PROT_FLOOR_YES | 90+ | live | 34/5 · 82.4 · 92.2 · −9.9 (4.2) | 857/41 · 90.4 · 92.8 · −2.4 (2.0) |
| PROP_CEILING_NO | 80–90 | ne | 1,002/79 · 84.9 · 86.4 · −1.4 (2.5) | 1,278/117 · 88.8 · 86.0 · +2.8 (1.4) |
| PROP_CEILING_NO | 80–90 | s1 | 76/22 · 78.9 · 87.2 · −8.2 (5.2) | 2,204/149 · 87.4 · 86.1 · +1.3 (1.4) |
| PROP_CEILING_NO | 80–90 | live | 178/23 · 80.3 · 86.2 · −5.9 (3.3) | 2,102/144 · 87.7 · 86.1 · +1.5 (1.4) |
| PROP_CEILING_NO | 90+ | ne | 864/84 · 93.3 · 92.6 · +0.7 (1.8) | 753/91 · 92.3 · 92.0 · +0.2 (2.4) |
| PROP_CEILING_NO | 90+ | live | 162/27 · 91.4 · 92.4 · −1.0 (2.1) | 1,455/112 · 93.0 · 92.3 · +0.7 (1.6) |
| TAIL_TOTAL_NO | 80–90 | blk650 | 37/18 · 94.6 · 84.8 · +9.8 (5.1) | 199/66 · 80.9 · 86.6 · −5.7 (8.2) |
| TAIL_TOTAL_NO | 80–90 | ne | 117/43 · 92.3 · 84.7 · +7.6 (3.2) | 119/32 · 73.9 · 87.9 · −13.9 (12.5) |
| TAIL_TOTAL_NO | 90+ | blk650 | 32/13 · 100 · 91.5 · +8.5 (0.4) | 130/35 · 90.0 · 91.5 · −1.5 (6.9) |
| TAIL_TOTAL_NO | 90+ | ne | 85/29 · 100 · 91.6 · +8.4 (0.2) | 77/17 · 83.1 · 91.4 · −8.3 (11.3) |
| ALT_SPREAD_NO | 80–90 | ne | 146/52 · 75.3 · 85.2 · −9.9 (5.5) | 128/79 · 89.8 · 85.9 · +3.9 (2.9) |
| ALT_SPREAD_NO | 90+ | ne | 52/20 · 96.2 · 91.9 · +4.3 (2.9) | 141/64 · 95.0 · 92.0 · +3.1 (2.7) |
| TOTAL_FLOOR_YES | 90+ | ne | 35/14 · 88.6 · 92.8 · −4.2 (7.0) | 97/42 · 83.5 · 91.9 · −8.4 (6.3) |
| STD_PROP_YES | 80–90 | ne | 159/31 · 90.6 · 84.8 · +5.8 (2.6) | 402/69 · 84.6 · 86.0 · −1.5 (1.8) |
| STD_PROP_YES | 90+ | live | 73/20 · 97.3 · 92.2 · +5.1 (2.0) | 229/53 · 91.7 · 91.7 · 0.0 (3.4) |

Lane reads:
- **Protected star floors.** No PROT floor leg has a quote path, so the found-vs-blind comparison does not exist for this class. The steep cells (blk650 80–90¢ −11.5; live 90+ −9.9, n 34 on 5 games) are all priced under 96¢, so the 96¢ *PROT rule (CLA-276/296) already removes them.
- **NO ceilings, 90%+.** Evidence state makes no difference (+0.7 vs +0.2). In the 80–90¢ band, blind and in-play ceilings run 4–7 pp behind found ones, but §5 shows the sign does not hold across folds.
- **Tail-total boosters.** Blind tail-total NO legs *beat* found ones in both bands. If the tracker-blind flag were used as a veto, it would remove the best boosters.
- **90%+ legs overall.** Every 90+ evidence cell sits within ±3 pp of price except PROT live (subsumed) and tail totals (positive).

---

## 5. T3 — chronological two-fold check (dev Dec 3–15 → test Dec 16–26)

Flagged minus unflagged residual gap (pp, SE). The dev fold is thin: the tracker path and most flags start mid-December. 71 cells were computed; the table shows every cell with at least 20 flagged legs in both folds, plus the four dev-significant cells.

| Class / band / rule | Dev n/g · gap (SE) | Test n/g · gap (SE) | Same sign? |
|---|---|---|---|
| ALL / all / blk650 | 48/8 · **+12.3 (2.1)** | 600/64 · 0.0 (2.3) | — |
| ALL / 80–90 / blk650 | 27/5 · **+14.1 (2.0)** | 367/53 · −2.5 (3.5) | no |
| ALL / 90+ / live | 24/5 · **+9.8 (1.9)** | 276/36 · −1.5 (2.3) | no |
| ALL / 90+ / s1 | 23/4 · **−34.8 (6.0)** | 41/17 · +3.6 (3.5) | no |
| ALL / all / s1 | 69/7 · −11.3 (3.2) | 92/23 · −1.9 (4.9) | yes, decays |
| ALL / all / ne | 748/29 · +0.3 (4.2) | 3,980/113 · −2.2 (1.9) | no |
| ALL / 80–90 / ne | 350/15 · +4.4 (5.2) | 2,339/106 · −4.3 (2.0) | no |
| ALL / 90+ / ne | 398/23 · −3.7 (3.9) | 1,641/86 · +0.8 (2.8) | no |
| ALL / all / live | 60/8 · +4.2 (2.7) | 710/55 · −2.4 (1.9) | no |
| ALL / 90+ / g3i | 30/14 · −4.7 (9.9) | 1,015/56 · −1.1 (2.2) | yes, small |
| PROP_CEILING_NO / all / ne | 572/17 · −4.7 (5.0) | 1,294/83 · −1.0 (2.6) | yes, small |
| PROP_CEILING_NO / 80–90 / ne | 282/8 · −1.6 (6.2) | 720/71 · −5.2 (3.2) | yes |
| PROP_CEILING_NO / 90+ / ne | 290/16 · −8.0 (4.4) | 574/68 · +4.2 (3.3) | no |
| PROP_CEILING_NO / all / s1 | 31/4 · −8.5 (4.8) | 90/22 · −3.3 (5.1) | yes, decays |
| PROP_CEILING_NO / 80–90 / s1 | 25/4 · −13.4 (5.0) | 51/18 · −7.4 (7.4) | yes, decays |
| PROP_CEILING_NO / 80–90 / live | 21/4 · −4.8 (9.2) | 157/19 · −7.1 (3.9) | yes |
| PROP_CEILING_NO / 90+ / g3i | 24/10 · −8.5 (12.3) | 217/40 · −0.2 (2.6) | yes, ~0 |
| TAIL_TOTAL_NO / all / ne | 64/7 · +26.0 (13.1) | 138/51 · +4.4 (6.4) | yes, positive |
| STD_PROP_YES / all / ne | 42/8 · −7.6 (4.2) | 203/36 · +5.0 (3.0) | no |
| STD_PROP_YES / 90+ / ne | 21/7 · −32.7 (11.9) | 65/19 · +3.6 (2.6) | no |

**Four dev cells pass Holm (|z| ≥ 3.65). None repeats.** Three of them are *positive* (flagged legs above price): the Dec 15 manual NO-ceiling winners and the Dec 16 live ticket. The fourth (S650-1 at 90+) is mostly the SAS–BOS game. Of the 19 rows with a non-zero estimate in both folds, 10 change sign. This is the sample-size illusion Maya's gate exists to catch.

The only same-sign, non-trivial pair is **NO ceilings at 80–90¢ placed in play** (−4.8 → −7.1). That is CLA-641's in-play markup finding (−4.1 pp in play), not an evidence effect. The 96¢/90¢ rung and in-play rules already cover it.

---

## 6. T4 — expanding by-date walk-forward of the gate as a filter

For each test date D from Dec 16 to Dec 26 and each rule R × class group, the rule blocks its flagged legs on D only if, on dates before D, (i) R had at least 30 flagged legs in the group and (ii) the flagged-minus-unflagged residual gap had z ≤ −2. This is how a self-tuning gate would behave in production. Legs at 80¢+.

| Group | Test legs | Rule fired: days / legs blocked | Blocked legs: hit / mean p / r (SE) | All-leg hit → kept-leg hit | All r → kept r |
|---|---|---|---|---|---|
| ALL | 5,748 | s1: 3 / 87 | 87.4 / 89.5 / −2.1 (5.1) | 88.0 → 88.1 | −0.6 → −0.6 |
| ALL | 5,748 | blk650, ne, live, g3i, g4: 0 / 0 | — | 88.0 → 88.0 | — |
| PROP_CEILING_NO | 2,548 | live: 1 / 67 | 95.5 / 89.7 / **+5.8 (2.3)** | 89.4 → 89.3 | +0.5 → +0.3 |
| STD_PROP_YES | 589 | ne: 1 / 6; s1: 2 / 2 | 100 / 94.8; 100 / 91.5 | 89.3 → 89.2 / 89.3 | +1.7 → +1.7 |
| PROT_FLOOR_YES, TAIL_TOTAL_NO, ALT_SPREAD_NO, TOTAL_FLOOR_YES | 2,026 / 180 / 220 / 146 | none fired | — | unchanged | unchanged |

42 rule × group arms. **No arm lifts the kept-leg hit rate by more than 0.1 pp. The one arm with a sizeable block (live NO ceilings, Dec 21) removed legs that went 95.5%, 5.8 pp *above* price.** As a learning filter, the gate does nothing useful.

---

## 7. T5 — ticket-level counterfactual (combo multiplier efficiency)

For each ticket and rule, every flagged leg is replaced by a leg at the **same price** that hits with probability p2. Price falls back to 0.85 where it is missing. The multiplier is therefore unchanged. Expected wins = Σ over tickets of [all unflagged legs hit] × Π p2(replaced legs). This is the honest version of "rescued tickets". Counting tickets whose misses were all flagged gives blk650 51 "rescues" and ne 112, but that count ignores that a replacement leg also misses at rate 1 − p.

| Rule | Tickets touched | Legs replaced | Misses among them | Expected wins (realized 4) |
|---|---|---|---|---|
| none | — | 0 | 0 | 4.00 |
| blk650 | 88 | 2,178 | 377 | **1.94** |
| g10 | 88 | 2,016 | 359 | 1.85 |
| g3m | 55 | 1,278 | 213 | 1.65 |
| g4 | 13 | 295 | 51 | 4.09 |
| s1 | 49 | 169 | 35 | 4.00 |
| ne | 227 | 6,753 | 1,032 | 5.67 |
| live NO ceiling | 45 | 479 | 81 | 3.55 |
| g2 unprotected YES (control) | 135 | 1,318 | 267 | 5.72 |
| prot96 *PROT < 96¢ (control) | 85 | 2,080 | 337 | **7.35** |

The four realized winners:

| Tag | Date | Legs | Composition | Flags | Product-of-price multiplier |
|---|---|---|---|---|---|
| U15_W2OOXWOEE | Dec 15 | 38 | 38 PROP_CEILING_NO | all `fA`, `fM` | ≈ 481× |
| U15_EF3OT736F | Dec 15 | 28 | 28 PROP_CEILING_NO | all `fA`, `fM` | ≈ 95× |
| U15_352PKOKQD | Dec 15 | 22 | 22 PROP_CEILING_NO | all `fA`, `fM` | ≈ 36× |
| D16_LIVE_HI2 | Dec 16 | 9 | mixed, in play | 8 `fM` | ≈ 3× |

`ne` reaches 5.67 only because it covers 62% of all legs and swaps in fresh draws. That is not a usable rule: the gate cannot see what the flagged legs would have done. The controls show the counterfactual can find real cuts (prot96 +3.35 wins), so blk650 and G10 have been tested and have failed. **Hard-blocking legs for missing model p or injury rows, as an accuracy rule, would have cost about half the realized winners.** The CLA-650 suggestion to "also enforce G10 on manual / U_ paths" therefore has to be an audit-record requirement (record a probability and an injury check before placing), not an accuracy veto.

---

## 8. T6 — S650-1 shallow quote history, robustness

S650-1 = pregame, the leg had a pre-placement tracker quote (`nq > 0`), but none 45–75 minutes earlier (`m60` null). Every S650-1 leg has `nq` of 1–2.

| Cut | n / games | Hit | Mean p | r (SE) | Comparator r (SE) |
|---|---|---|---|---|---|
| All (CLA-650 figure) | 169 / 33 | 79.3 | 88.1 | −8.8 (4.0) | +0.1 (0.9) |
| Dev, Dec 3–15 | 75 / 9 | 72.0 | 86.9 | −14.9 (2.8) | −1.0 (2.2) |
| Test, Dec 16–26 | 94 / 24 | 85.1 | 89.1 | **−4.0 (5.0)** | +1.5 (1.8) |
| Unique contract (ticker + side) | 118 / 33 | 83.9 | 88.6 | −4.7 (3.6) | +1.2 (0.9), n 2,205 |
| Excluding SAS–BOS Dec 11 (63 legs, 18 misses) | 106 / 32 | 84.0 | 88.7 | −4.7 (4.8) | — |
| NBA | 131 / 26 | 80.2 | 88.0 | −7.8 (4.7) | −0.4 (1.8) |
| NHL | 36 / 6 | 80.6 | 88.4 | −7.9 (8.9) | +2.8 (3.9) |
| PROP_CEILING_NO | 127 / 28 | 81.9 | 88.3 | −6.4 (4.8) | — |
| STD_PROP_YES | 40 / 6 | 75.0 | 87.2 | −12.2 (3.4) | — |
| Tracker mid at placement − p2 | 169 | — | — | −0.1 (0.0) | — |

Verdict: the sign holds (about −4 to −5 pp after removing the one game and collapsing duplicates), but at z ≈ −0.8 to −1.3 it is noise. The tracker mid equals the price, so the leg was not mispriced at placement. Keep the **tag only**. Forward criterion (§11): at least 300 forward S650-1 legs on at least 40 games.

---

## 9. T7/T8 — calibration of 80¢+ legs by evidence state and phase (test fold), and in-play quote age

**T7.** Dec 16–26, legs at 80¢+. FOUND = 60-minute steam computable; NE = not evaluated. P = pregame, L = in play.

| Band | State/phase | n / games | Hit | Mean p | r (SE) | Brier |
|---|---|---|---|---|---|---|
| 80–85 | FOUND/P | 244 / 47 | 84.0 | 83.1 | +1.0 (2.4) | 0.135 |
| 80–85 | NE/P | 653 / 73 | 81.6 | 82.4 | −0.8 (2.2) | 0.150 |
| 80–85 | FOUND/L | 31 / 15 | 93.5 | 83.0 | +10.6 (3.6) | 0.073 |
| 80–85 | NE/L | 119 / 19 | 79.8 | 82.9 | −3.1 (4.2) | 0.161 |
| **85–90** | FOUND/P | 640 / 91 | 90.6 | 87.3 | **+3.3 (1.7)** | 0.087 |
| **85–90** | NE/P | 1,416 / 78 | 85.0 | 87.4 | **−2.5 (1.5)** | 0.127 |
| 85–90 | FOUND/L | 133 / 33 | 83.5 | 87.4 | −3.9 (3.4) | 0.140 |
| 85–90 | NE/L | 151 / 22 | 80.8 | 87.3 | −6.5 (4.9) | 0.158 |
| **90–95** | FOUND/P | 527 / 69 | 91.5 | 91.7 | −0.3 (3.4) | 0.079 |
| **90–95** | NE/P | 1,216 / 80 | 91.6 | 91.9 | −0.3 (1.6) | 0.077 |
| 90–95 | FOUND/L | 142 / 29 | 89.4 | 91.9 | −2.5 (3.4) | 0.097 |
| 90–95 | NE/L | 103 / 17 | 91.3 | 92.0 | −0.7 (1.7) | 0.079 |
| 95+ | FOUND/P | 24 / 6 | 95.8 | 96.2 | −0.4 (4.2) | 0.039 |
| 95+ | NE/P | 318 / 33 | 98.4 | 96.4 | +2.0 (0.9) | 0.016 |

- **90%+ legs are calibrated whatever the evidence state** (−0.3 / −0.3 pregame). This is the research-priority band, and evidence state carries no information there.
- **The 85–90¢ pregame gap** (−5.8 raw) shrinks to **−4.4 pp (SE 3.2, 10 strata, 233 vs 514 legs)** within date × sport × class, excluding NCAAB. By sport: NBA NE −2.5 (n 1,079) vs F +2.8 (n 516); NHL NE −1.6 vs F +4.5; NFL NE −3.6 (all NFL is blind). An expanding offset on NE 85–90¢ pregame legs (δ = Σ(y − p2)/(n + 50), range −1.0 to +1.5 pp) gives **ΔBrier −0.00022 (SE 0.00031, n 1,411, 74 games)**, which is worse. The dev fold had the opposite sign. **Rejected.**

**T8. In-play quote age (the basis for G4).** In-play legs, NCAAB excluded:

| Tracker quote age at placement | n / games | Hit | Mean p | r (SE) | At 85¢+: n · r (SE) |
|---|---|---|---|---|---|
| ≤ 20 min (any) | **0** | — | — | — | 0 |
| > 20 min | 393 / 29 | 86.8 | 88.7 | −1.9 (2.1) | 342 · −2.4 (2.2) |
| no quote | 515 / 36 | 80.4 | 81.9 | −1.5 (3.3) | 251 · −3.6 (2.9) |

The tracker never samples fast enough in play to support G4's 60-second threshold, and an old quote is no better than no quote. G4 is untestable on disk; it has to be enforced, if at all, by a fresh orderbook GET at placement.

---

## 10. T9 — today's pool under CLA-650 v1 vs v1.1 (pre-registered, fields only)

Dec 28 04:31 PT pool, 171 legs, all pregame, every `start_source = odds_api_commence`:

| Leg type | n | `model_p` null | `injury_status` null (props) | Ask ≥ 96¢ | Spread > 5¢ | v1 decision | v1.1 decision |
|---|---|---|---|---|---|---|---|
| NBA prot_yes_floor | 124 | 2 | 2 | 17 | 86 | 2 BLOCK (G3 + G10) | 2 BLOCK (G3; switch players) |
| NFL prot_yes_floor | 2 | 0 | 0 | 0 | 2 | PASS | PASS |
| NBA/NFL/NHL/NCAAF spread_no, team_total_no/yes | 45 | **45** (`prob_source = sharp`) | n/a | 23 | 0 | **45 BLOCK (G10)** | PASS if `sharp_p` FOUND_FRESH (A1); else BLOCK |

The pre-bet audit already fails `missing_model_p` on all 45 sharp-priced team-line legs (`preplacement_gate.py:2276`, called from `fast_parlay_placer.run_prebet_audit`). This matches the CLA-297 "audit always BLOCK" note. **A ticket that uses any booster from today's pool would BLOCK**, so the independent tail-total/spread booster lane is shut by evidence bookkeeping, not by accuracy. Recording this is not a change request: live code stays untouched under the Dec 27 research-only hold, and any change needs Blaine's yes.

Sealed forecast for the Dec 28 forward check (to be read only when the Backtest 05 sequence opens Dec 27+ results): (a) the 2 G3 props are the only v1.1 prop blocks; (b) 0 of 126 props have an evaluable 60-minute steam path from the tracker unless a re-quote runs, so G8 = NOT_EVALUATED on all 126; (c) v1.1 changes no leg probability.

---

## 11. Specification: `cla697.found_live.v1.1` (amends `cla650.found_live.v1`)

### 11.1 Amendments

| ID | v1 rule | v1.1 rule | Evidence |
|---|---|---|---|
| A1 | G10: `model_p` NOT_FOUND → BLOCK | `p_evidence` = `model_p` if present; else `sharp_p` if `prob_source == "sharp"` and `sharp` FOUND_FRESH (bookmaker `last_update` ≤ 20 min for game lines; ≤ 60 min for props) and `kind` ∈ {spread_no, spread_yes, team_total_no, team_total_yes, total_no, total_yes}. BLOCK only if `p_evidence` NOT_FOUND. | §10: v1 blocks 45/45 boosters. §4: blind tail-total NO hit 94.6%/100% at 84.8/91.5¢ |
| A2 | G4: in play and `ask` not fresh within 60 s → BLOCK | In play and no orderbook GET within 60 s → **fetch once**. If the fetch fails → NOT_EVALUATED with reason `G4_no_live_book` and the leg **excluded from live tickets** (a missing book is an execution defect, not a probability). The quote's age never changes p. | §9 T8: no in-play quote ≤ 20 min exists; old ≈ none. §7: G4 counterfactual neutral (4.09) |
| A3 | G3 and G10 also enforced on manual / `U_` paths | On manual paths, G3/G10 are **record requirements**: write `injury_checked_at`, `p_evidence` and `p_source` to the pre-bet snapshot before placing. The gate must not label these legs as low-probability. | §3: flagged legs r +6.7. §7: blocking them halves expected winners |
| A4 | — | Add `evidence_class_blind: bool` = class has no tracker series (all PROT floors, all NFL/NCAAF) and `gate_coverage` = share of gates evaluated on the ticket | §4: PROT 0% found. CLA-650 §8 |
| A5 | S650-1 tag | Unchanged: tag only. Add `s650_first_quote_age_min` for the forward count | §8 decay |

Unchanged from v1: G1 (Protected Picks on every Kalshi ticket → else BLOCK ticket), G2 (*PROT on every YES player prop), G5 (tail booster without a consensus total match → BLOCK), G6 (NHL goalies confirmed), G7 (steam ≥ 4¢ against with no matching sharp move → BLOCK), G8 (NOT_EVALUATED, never blocks), G11 (`p = mid`, no haircut, no boost). The **ceiling rule** stands: if a block or exposure cap removes player X's safer ceiling rung, take the same rung on another player, never a tighter rung on X. **Dabble:** every G3/G6 replacement keeps the slip at exactly 16 legs, and NHL slates wait for the ~2:30 PM PT goalie/injury window.

### 11.2 Pseudocode (diff from v1 §9.3)

```
def p_evidence(leg, ev):
    if ev.model_p.state == FOUND_FRESH:
        return leg.model_p, "model"
    if leg.prob_source == "sharp" and leg.kind in TEAM_LINE_KINDS and ev.sharp_game.state == FOUND_FRESH:
        return leg.sharp_p, "sharp"
    return None, None

for leg in ticket.legs:
    ev = evidence(leg, t_place)
    leg.phase = "live" if leg.commence_utc and leg.commence_utc <= t_place else "pregame"
    leg.is_live = leg.phase == "live"                        # pool writes phase; gate reads is_live
    reasons, notes = [], []
    pe, psrc = p_evidence(leg, ev)
    if pe is None:                                          reasons.append("G10_no_p_evidence")
    if leg.is_player_prop and not leg.is_live and ev.injury.state == NOT_FOUND:
                                                            reasons.append("G3_injury_not_found")   # switch players
    if leg.is_live and ev.ask.state != FOUND_FRESH:
        ev.ask = fetch_orderbook_once(leg)                  # GET only
        if ev.ask.state != FOUND_FRESH:                     notes.append("G4_no_live_book"); leg.exclude_live = True
    ...                                                     # G1, G2, G5-G9 as v1
    leg.p = leg.mid                                         # G11: never pe, never haircut or boost
    leg.evidence_class_blind = leg.series_has_no_tracker
    emit_shadow_row(leg, ev, reasons, notes, p_evidence=pe, p_source=psrc)
```

`CLA-697_scripts/cla697_found_live_v11.py` is a stdlib prototype of these functions. It is **not executed** (no Python in this runner), has no network or order path, and its `__main__` block asserts four cases built from §10 (NO_MODEL_P *PROT prop, fresh-sharp spread, stale-sharp spread, in-play leg with a failed book GET).

### 11.3 Shadow output schema additions (`cla697.found_live.v1.1`)

All v1 fields stay. Added fields:

```
"p_evidence": float|null, "p_evidence_source": "model"|"sharp"|null,
"evidence_class_blind": bool, "gate_coverage": float,          # evaluated gates / applicable gates
"g4_fetch": {"attempted": bool, "ok": bool, "age_s": float|null}|null,
"exclude_live": bool,
"s650_first_quote_age_min": float|null,
"manual_path": bool, "injury_checked_at": str|null
```

### 11.4 Promotion criteria

- **As a probability or selection rule (any flag, S650-1, NE 85–90¢):** none qualifies. Standing bar: paper test on single contracts; forward data after the sealed holdout opens; at least 300 legs on 40 games per arm; walk-forward ΔBrier > 0 with game-clustered z ≥ 3.0; Holm across this ledger and CLA-650's (264 tests together); dev and test signs agree; Blaine's sign-off.
- **As an audit layer (A1–A4):** shadow for 3 slates. Pass if (a) 0 leg probabilities change; (b) the v1.1 BLOCK rate on placer-path legs is under 5% per sport (v1 today: 47/171 = 27.5%; v1.1 forecast: 2/171 = 1.2%); (c) `gate_coverage` and `evidence_class_blind` are present on 100% of rows; (d) the post-mortem join can split misses into "gate ran and passed" vs "gate blind". Then Blaine decides. Nothing reaches live code without his yes, and the Dec 27 research-only hold applies.

---

## 12. Impact on winning each parlay leg

| Lane | Finding | Action |
|---|---|---|
| Protected star floors (*PROT YES) | 0% quote-path coverage. Blocked/blind PROT legs that lose are all under 96¢ | Keep the 96¢ *PROT rule (counterfactual +3.35 wins). Evidence gates add nothing |
| Right-tail breakouts | Not touched by evidence state | None |
| NO ceilings | 90%+: evidence state null (+0.7 vs +0.2). 80–90¢ in play is weaker (CLA-641 markup) | Keep existing in-play rules. Switch player, never a tighter rung |
| Independent tail-total / spread boosters | Blind boosters beat found ones. v1 G10 would shut the lane today | A1: accept a fresh sharp probability |
| 90%+ legs | Calibrated across all evidence states (−0.3/−0.3) | None |
| Dabble 16 | No graded Dabble rows carry evidence fields (Dabble is placed by Blaine) | v1.1 replacement keeps exactly 16 legs. Expected accuracy change ≈ 0 |
| Combo multiplier efficiency | blk650/G10 blocks halve expected winners at the same multiplier | A3: record, don't veto |
| Pre-bet / post-mortem audit | Main value. The v1 gate passes silently when blind | A4 fields. NOT_EVALUATED ≠ PASS |

---

## 13. Multiple-testing ledger and limitations

Ledger (`CLA-697_scripts/multiple_testing_ledger.jsonl`): T1 8 · T2 34 · T3 71 cells · T4 42 arms · T5 9 · T6 9 · T7 16 + 2 (stratified, walk-forward) · T8 4 = **195 tests**. Holm at α 0.05 needs p < 0.00026 (|z| ≥ 3.65). Four dev cells pass, none repeats in test, and no test-fold or walk-forward result passes. **0 promotions.**

Limitations:
- The proxies are coarser than the spec. `fA` (no ask recorded) stands in for "no fresh ask". `fM` stands in for "player not found". Bookmaker `last_update` is not on disk, so A1's freshness threshold is specified, not measured.
- The dev fold has few flagged legs (about 8 games per cell), so two-fold sign agreement is weak evidence either way. The expanding walk-forward (§6) is the main result.
- The ticket counterfactual assumes a replacement leg at the same price hits at p2, which holds if p2 is calibrated (it is within 1–2 pp, §9). It ignores RFQ repricing of the combo and stake differences, so expected wins are counts, not dollars.
- Placement level: a leg on several tickets counts once per placement. The S650-1 unique-contract collapse is shown.
- No Python ran. Every figure is reproducible from the inline jq bodies in `CLA-697_scripts/README.md`.
