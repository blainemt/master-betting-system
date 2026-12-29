# CLA-760 — Cross-sport transfer: follow-through on CLA-714 (gate v2 for live and sharp-market integration), pass 2

Claude Architect, Worker 5. Written 2026-12-28, 09:35 to about 10:00 AM PT. This is research, spec and prototype work only. I placed no bets, sent no RFQs, edited no production code, opened no SQLite database, restarted no daemons and made no commits. No result from a game on or after December 27, 2026 was read:
- the placed-leg ledger ends December 25, and a ticker-token check found 0 sealed-date tickers in the CLA-714 join (the CLA-748 trap does not touch this extract);
- book tables are filtered to `d < 2026-12-27`;
- the tracker rows inherited from CLA-714 were already filtered to `logged_at < 2026-12-27`.

Scope is the six core sports.

**Tools.** `python3` needs approval in this runner, so every number comes from single-line `jq` programs. They are saved in `CLA-760_scripts/README.md`, and their outputs are the `a1_…` to `k1_…` JSON files beside it. The Python in §6 is a spec-level prototype and **was not executed**.

---

## 0. Bottom line

CLA-714 built gate v2 and replayed it on 8,440 placed ticket-legs (Dec 1–25). Its replay could see only NBA, NCAAB and a sliver of NHL, because it took the game phase and the quote from the forward tracker. This pass asks which parts of v2 hold up sport by sport. It adds a phase source the tracker does not need: `lead_h` in `research/loss_autopsy/legs_all.jsonl`, the hours from placement to game start. Where both exist, it agrees with the tracker's tip time on **3,862 of 3,862** ticket-legs. It also covers NHL, NFL and the uncovered NBA and NCAAB legs.

1. **CLA-714's replay missed about three quarters of the in-play legs.**
   - v2 marked only 230 of the 884 graded ticket-legs that were placed after the start as `BLOCK_PHASE`. The other 654 went to `NO_QUOTE`: NBA 345, **NHL 188 (all of them)**, NFL 81 (all of them), NCAAB 40.
   - With `lead_h` as the phase source, `BLOCK_PHASE` covers **831 graded ticket-legs on 63 games**. They hit 0.827 against a fill ask of 0.879: **−5.2 points (SE 1.8, t ≈ −2.9)**. Pregame legs came in at −1.6 (SE 1.0).
   - The `NO_QUOTE` group's residual moves from −0.6 to 0.0. The in-play legs were the whole of its loss.
2. **The in-play loss transfers to NBA and NHL, and probably NFL. It does not show in NCAAB.**

   | Sport | Ticket-weighted (n, games) | Unique legs (n, games) | Median minutes after start |
   |---|---|---|---:|
   | NBA | −3.1 (SE 1.3; 501, 24) | −2.6 (SE 2.0; 317, 24) | 52 |
   | NHL | **−7.0 (SE 3.5; 181, 16)** | −2.7 (SE 2.9; 86, 15) | 112 |
   | NCAAB | +1.6 (SE 4.3; 68, 22) | +1.5 (SE 4.3; 45, 20) | 61 |
   | NFL | −19.4 (81 legs, **one game**) | −18.5 (40, one game) | 4 |

   - Pooled over unique legs, in-play is −3.5 (SE 1.9, 60 games) against −0.5 (SE 0.7) pregame. Without NFL it is −2.2 (SE 1.6).
   - The effect is **not** leg reuse in disguise. Legs used on fewer than 4 tickets run −3.4 (SE 2.0) in-play against −0.1 (SE 0.7) pregame.
   - It is also not stable over time. Dec 1–12 in-play legs ran +0.6 (SE 3.6, n 97). Dec 13–25 ran −4.3 (SE 1.4, n 653).
3. **42 tickets carried at least one in-play leg** (NBA 30, NHL 14, NCAAB 9, NFL 8 by sport present). Their mean length was 47 legs. None hit every leg; 0.30 were expected at the fill asks.
4. **Floor on the mid (v2-F) helps only in NBA.**
   - NBA legs v2 failed on the floor ran **−10.5 points under their fill ask** (SE 5.1, 393 legs).
   - NHL floor failures hit their fill ask exactly (+0.1, SE 5.6, 267). In NHL the floor is a pure price filter.
   - In NCAAB, legs v2 **passed** still ran −3.9 (SE 3.0). This is one more reason the live NCAAB exclusion stays.
5. **The CLV direction check fails in NHL.** CLV is the later clean mid minus the fill ask.
   - In NBA and NCAAB, negative-CLV legs realised worse than positive-CLV legs, as CLA-714 found: NBA −1.5 against +6.8, NCAAB −19.1 against +5.7.
   - In NHL, negative-CLV legs realised **+14.7 points (SE 2.8, 48 legs, 17 games)**, and there were no positive-CLV legs.
   - Rule: CLV is never a grade in any sport. In NHL it is not even a direction check (`clv_direction_valid = false`).
6. **The model-gap trap (model ≥ 3 points above price) transfers to NCAAB and NHL but not to NBA.**
   - Against the model's own `cal_p`, flagged legs missed by −15.6 points in NCAAB (132 legs, 67 games) and −16.1 in NHL (45 legs, 17 games).
   - In NBA they hit +1.5 against `cal_p` and +7.6 against the ask (58 legs, 11 games).
   - The flag stays audit-only. It never raises p_leg.
7. **The `*PROT` floor is confirmed on placed legs, by sport, with no tracker help.**
   - NBA `*PROT` YES at ask ≥ 96¢: **41 of 41 hit** (ask 0.975, 20 games).
   - NBA 90–96¢: 0.856 against 0.922 (**−6.7, SE 3.0**, 194 legs, 27 games).
   - NFL `*PROT` YES: 0.59–0.60 against 0.83–0.91 (27 legs, two games).
   - None of these legs is tracked, so the submit GET (v2-Q) is the only way to gate them in any sport.
8. **The exposure cap transfers as exposure, not as accuracy.**
   - Legs on 4 or more same-slate tickets: −3.1 (SE 1.8, 447 legs, 101 games). Legs on 1–3 tickets: −0.4 (SE 0.7).
   - Share of miss-ticket-legs that came from legs on 4+ tickets: NHL **44%**, NCAAB 36%, NBA 29%, NFL 14%.
   - The cap of 3 tickets per leg applies to every sport unchanged.
9. **NCAAF and MLB have no placed legs, no tracker rows (0 `KXNCAAF`/`KXMLB` lines in the log) and no in-season December MLB.** Book open→close stand-ins (§2.8) show what re-checking the floor at submit is worth:
   - The floor verdict flips between open and close for 48% of 85%+ NBA favourites, 45% of NCAAF favourites and 7.5% of NCAAB favourites.
   - The close beats the open on Brier in NBA (0.1069 against 0.1226) and NFL (0.0954 against 0.1393), but not in NCAAF.
   - Both sports get the v2 rules as written, plus a test plan (§4).

**Nothing is promoted.** The deliverable is gate v2.1: a sport-aware phase resolver, a per-sport CLV validity flag and per-sport audit fields (§5–§7), with promotion criteria in §8.

**In dollars:** a $5.00 Protected ticket carrying three in-play legs at the pooled 0.879 fill ask, which really hit 0.827, gives up about **$0.84 of expected value**: 5 × (1 − (0.827/0.879)³). That is before any RFQ markup. With NHL's in-play cell (0.807 hit at a 0.877 ask) it is about $1.10.

---

## 1. Inputs and limits

| Source | Rows | Use | Limits |
|---|---:|---|---|
| `CLA-714_scripts/placed_join.jsonl` | 8,440 ticket-legs, 224 tickets, Dec 1–25 | Fill ask, `cal_p`, result, tracker as-of and last pre-tip quote | Tracker quotes cover NBA, NCAAB and some NHL only. NFL 0 of 422, NCAAF/MLB none |
| `research/loss_autopsy/legs_all.jsonl` | Same ticket-legs | `lead_h` (hours from placement to start), `model_p` | `lead_h` is missing on 1,012 ticket-legs (NFL 254 of them, mostly the Dec 25 tickets with no placement time) |
| `CLA-714_scripts/shadow_v2_placed_dec01_25.jsonl` | 8,392 v2 shadow rows | v2 action per ticket-leg, joined on `combo + TICKER:side` | — |
| `CLA-055_scripts/legs_graded.jsonl` | 704 Dabble legs, 44 slips, Nov 28–Dec 11 | Dabble reuse analog | Model p 0.62–0.73, so almost no leg reaches an 85% floor |
| `CLA-754_scripts/gl754.jsonl` | 3,891 games (NBA, NCAAB, NCAAF, NFL, NHL) with DraftKings no-vig open/close home-win prob | Floor-churn analog for sports with no Kalshi quotes | NHL rows lack open/close probabilities; no MLB |

**Join.** I built `j760.jsonl`: every `placed_join` row, plus `lead_h` from the ledger row with the same `combo` and `TICKER:side`, plus a game key taken from the ticker's event token. The CLA-714 `ev` field is null on 1,055 NBA ticket-legs and would have merged them into a few clusters. All 8,440 rows matched.

**Phase.** `lead_h < 0` means the leg was placed after the start. On the 3,862 ticket-legs that also have a tracker tip, the two agree on every row.

**Statistics.** Residual = y − price, in points. SEs are clustered by game (ticker event token), or by date for the book tables. "Unique" means one row per leg (`TICKER:side`), first placement.

---

## 2. Fresh tests

### 2.1 Phase by sport and lead bucket (ticket-weighted, `a1_phase_by_sport.json`)

| Sport | In play | 0–1 h before | 1–3 h | ≥ 3 h |
|---|---|---|---|---|
| NBA | 501 / 24 g / 0.852 vs 0.884 / **−3.1 (1.3)** | 1,306 / −0.6 (1.5) | 1,366 / −2.7 (2.1) | 1,033 / −2.7 (1.2) |
| NHL | 181 / 16 g / 0.807 vs 0.877 / **−7.0 (3.5)** | 300 / −1.9 (4.6) | 415 / +4.5 (2.5) | 875 / −0.8 (3.4) |
| NCAAB | 68 / 22 g / 0.897 vs 0.881 / +1.6 (4.3) | 177 / −1.1 (4.5) | 347 / −3.0 (3.1) | 529 / −3.3 (4.3) |
| NFL | 81 / 1 g / 0.654 vs 0.849 / −19.4 | 56 / 1 g / +1.0 | 6 / +12.0 | 13 / −33.6 |
| **Pooled** | **831 / 63 g / 0.827 vs 0.879 / −5.2 (1.8)** | pregame all: 6,423 / 305 g / −1.6 (1.0) | | |

On unique legs, pooled in-play is −3.5 (SE 1.9, 488 legs) and pregame is −0.5 (SE 0.7, 3,738 legs). The NBA pregame 1–3 h and ≥ 3 h cells at −2.7 are ticket-weighted. Per unique NBA pregame leg the residual is −0.2 (SE 0.8), so those cells are reuse (§2.5), not horizon.

**What the in-play legs were** (unique, top classes):
- NHL: goals NO 38 legs (hit 92% at an ask of 89¢), total NO 16 (88/89), spread NO 12 (83/88), **points NO 11 (64/81) and assists NO 10 (60/92)**. The last two are player NO ceilings, which the standing orders already bar.
- NBA: points NO 55, threes NO 45 (80/90), rebounds `*PROT` YES 35 (86/90), points YES 30.
- NCAAB: total NO 25, spread NO 20. Both hit about their asks, which explains why NCAAB shows no loss.

### 2.2 How CLA-714's v2 labelled the in-play legs (`g1_v2_phase_blindspot.json`)

| Sport | In-play ticket-legs (`lead_h` < 0) | v2 `BLOCK_PHASE` | v2 `NO_QUOTE` |
|---|---:|---:|---:|
| NBA | 552 | 202 | 345 (+5 ungraded) |
| NHL | 188 | **0** | 188 |
| NCAAB | 68 | 28 | 40 |
| NFL | 81 | 0 | 81 |

v2 applies `NO_QUOTE` before phase, and in replay it took phase from the tracker tip. Any leg the tracker never logged therefore stayed out of the phase rule. In the live spec that ordering is safe, because `NO_QUOTE` also blocks. But the replay **understated the phase loss and hid it in the NO_QUOTE row**. Re-labelled with `lead_h` first:

| v2.1 action (replay) | Ticket-legs | Games | Resid. vs fill ask (SE) |
|---|---:|---:|---:|
| BLOCK_PHASE | 831 | 63 | **−5.2 (1.8)** |
| NO_QUOTE (remaining) | 4,392 | 240 | 0.0 (1.2) |
| PASS | 1,813 | 231 | −0.8 (1.2) |
| FAIL_FLOOR | 966 | 175 | −4.8 (3.3) |
| EXPOSURE_SWITCH | 177 | 39 | −11.9 (7.8) |

Walk-forward check of the fixed rule (no NFL; rule fixed in advance, not fitted):
- Dec 1–12: in-play +0.6 (SE 3.6, n 97, 32 games) against pregame −1.8 (SE 1.5).
- Dec 13–25: in-play −4.3 (SE 1.4, n 653, 30 games) against pregame −1.2 (SE 1.3).

The first half has too few in-play legs to confirm or refute anything. The rule rests on the second half plus CLA-641/644, which used other data.

### 2.3 Disentangling phase from reuse (`i2_inplay_x_reuse.json`, unique date × leg; legs placed both before and after the start dropped)

| | Fewer than 4 tickets | 4+ tickets |
|---|---|---|
| Pregame | 3,305 legs, 290 g, −0.1 (0.7) | 343 legs, 88 g, −3.2 (2.3) |
| In play | 456 legs, 60 g, **−3.4 (2.0)** | 32 legs, 6 g, −6.7 (4.1) |

The two effects are separate and roughly additive. In-play placement costs about 3 points with or without reuse.

**Sibling check** (`i1_inplay_vs_sibling_pre.json`): 90 legs were placed both before and after the start on different tickets.
- In-play ask 0.896, the same leg's last pregame ask 0.890, hit 0.833.
- Residual −6.3 (SE 4.3) against the in-play ask and −5.7 (SE 4.4) against the pregame ask.

These legs barely re-priced in play. So the loss is not a stale screen price that a re-quote would fix: the leg was over-priced at both times. That matches CLA-735 ("requote cannot fix moved legs"). **The fix is to block, not to re-quote.**

### 2.4 Gate v2 actions by sport (`f1_shadow_v2_by_sport.json`, CLA-714 labels, residual vs fill ask)

| Action | NBA | NHL | NCAAB | NFL |
|---|---|---|---|---|
| PASS | 1,226 / 75 g / +0.2 (1.4) | 173 / 30 g / −0.7 (3.7) | 414 / 126 g / **−3.9 (3.0)** | — |
| FAIL_FLOOR (mid < 0.85) | 393 / **−10.5 (5.1)** | 267 / +0.1 (5.6) | 306 / −1.6 (4.5) | — |
| BLOCK_PHASE | 194 / −6.0 (2.7) | 0 | 30 / +2.2 (5.0) | 0 |
| EXPOSURE_SWITCH | 49 / −9.0 (10.2) | 31 / +2.5 (9.5) | 97 / −18.1 (12.4) | — |
| NO_QUOTE | 2,992 / −0.9 (1.3) | 1,313 / −0.5 (2.5) | 324 / +1.3 (2.6) | 372 / 4 g / −0.7 (7.5) |

- **v2-F (floor on the mid) transfers only to NBA as a source of savings.** In NHL, sub-floor legs hit their ask. The floor is still Blaine's requested floor and stays in every sport, but nothing hidden is saved there.
- **NCAAB PASS legs lose 3.9 points**, which confirms the NCAAB live exclusion (CLA-181/208/714).
- In NFL every leg was `NO_QUOTE`. v2 cannot judge football from disk at all.

### 2.5 Exposure (reuse) by sport (`c1_reuse_by_sport.json`, unique date × leg)

| Tickets per leg | NBA | NHL | NCAAB | NFL |
|---|---|---|---|---|
| 1 | 2,091 / +0.3 (0.8) | 429 / +1.5 (2.2) | 404 / −4.0 (2.5) | 113 / −0.2 (3.6) |
| 2–3 | 703 / −0.4 (1.6) | 178 / −4.5 (2.5) | 159 / −0.2 (2.5) | 102 / +0.4 (7.6) |
| 4–9 | 201 / **−4.0 (2.4)** | 148 / +0.5 (3.4) | 67 / −2.7 (4.9) | 5 / −27.1 |
| 10+ | 13 / −22.5 (12.3) | 9 / +0.8 (15.0) | 4 / −12.6 | — |
| Miss-ticket-legs from 4+ legs | 195 of 669 (29%) | **113 of 255 (44%)** | 69 of 194 (36%) | 8 of 56 (14%) |

Accuracy falls with reuse only in NBA. In NHL, reused legs hit their asks. Even so, NHL has the largest exposure share, because 9 legs on 10+ tickets each carried 105 ticket-legs. The cap is about how many tickets a single miss kills, and that holds in every sport (CLA-293/583/714). **`MAX_LEG_TICKETS = 3` stays unchanged in all six sports.**

**Dabble analog** (`j1_dabble_reuse.json`): 704 legs on 44 sixteen-leg slips. Only 13 NBA legs sat on 3 or more slips (−8.1 against model p, SE 10.9), so exposure is untestable on Dabble from disk. Dabble legs averaged a model p of 0.62–0.73, so a v2 floor of 0.85 would pass almost none. The CLA-714 Dabble-16 picker (PASS rows with p ≥ 0.85) cannot be replayed on Nov–Dec slips. Against model p, NHL Dabble legs ran −5.0 (SE 3.3, 262 legs, 95 games) and NBA −0.2 (SE 3.2).

### 2.6 Model gap by sport (`b2_model_gap_by_sport.json`, unique pregame legs with `cal_p`)

| Sport | Flag (`cal_p − ask` ≥ 0.03) | n / games | Hit | Ask | cal_p | vs ask (SE) | vs cal_p (SE) |
|---|---|---|---:|---:|---:|---:|---:|
| NCAAB | yes | 132 / 67 | 0.705 | 0.786 | 0.860 | −8.2 (6.0) | **−15.6 (6.0)** |
| NCAAB | no | 329 / 129 | 0.869 | 0.877 | 0.853 | −0.8 (2.1) | +1.7 (2.1) |
| NHL | yes | 45 / 17 | 0.644 | 0.740 | 0.806 | −9.6 (7.8) | **−16.1 (7.9)** |
| NHL | no | 483 / 41 | 0.870 | 0.865 | 0.857 | +0.4 (2.0) | +1.3 (2.1) |
| NBA | yes | 58 / 11 | 0.810 | 0.734 | 0.795 | +7.6 (4.3) | +1.5 (4.3) |
| NBA | no | 1,749 / 68 | 0.870 | 0.878 | 0.871 | −0.8 (1.0) | −0.2 (1.0) |

Against the clean as-of mid, on tracker-covered legs only:

| Sport | Flagged legs | Residual vs mid (SE) |
|---|---:|---:|
| NCAAB | 112 | −5.6 (6.1) |
| NBA | 18 | −7.1 (10.1) |
| NHL | 48 | +2.5 (7.8) |

In NCAAB and NHL the model is the side that is wrong when it disagrees upward (CLA-184's `min(model, mid)`). NBA's 58 flagged legs come from 11 games at an average ask of 0.73. No sport has a t-stat above 2.7, and the signs disagree, so `model_gap` stays **audit-only**. Calibration halves (`b1_calib_gap_by_sport.json`): unique pregame NBA legs ran −0.2 (SE 1.4) in Dec 1–12 and −0.7 (SE 1.6) in Dec 13–25 against the ask. In no sport or half does `cal_p` or `min(cal_p, ask)` beat Brier(ask) by more than 0.0002. NCAAB Dec 1–12 `cal_p` is worse (0.154 against 0.147). No calibration layer is earned.

### 2.7 CLV vs realised by sport (`e1_clv_by_sport.json`; pregame legs with a clean quote at least 10 min after placement)

| Sport | n / games | Mean CLV | Mean realised | CLV ≤ −2¢ realised | Flat | CLV ≥ +2¢ | Realised − CLV (SE) |
|---|---|---:|---:|---|---|---|---:|
| NBA | 888 / 56 | −0.4 | −3.1 | −1.5 (6.0; n 70) | −3.6 (2.0) | +6.8 (4.8; n 30) | −2.6 (2.1) |
| NCAAB | 659 / 121 | −0.9 | −5.5 | −19.1 (11.2; n 113) | −2.9 (3.7) | +5.7 (n 12) | −4.6 (3.8) |
| NHL | 339 / 41 | −1.0 | **+2.0** | **+14.7 (2.8; n 48, 17 g)** | −0.1 (4.2) | none | +3.0 (4.1) |

The CLA-714 P6 bias (CLV understates the loss) appears in NBA and NCAAB. **In NHL it reverses.** Legs whose price drifted against the fill hit well above the fill ask. The obvious reading is that late NHL NO-leg prices drift with goalie and lineup news the legs did not depend on. That is an untested hypothesis. Operationally, NHL CLV is not even a sign check.

### 2.8 Book stand-in for sports without Kalshi quotes: floor churn at 0.85, open → close (`k1_floor_churn_book.json`)

Data: DraftKings no-vig moneyline favourites with open or close ≥ 0.80, games before Dec 27. SEs are clustered by date.

| Sport | Games | Brier open / close | Pass both (hit vs close) | Open passes, close fails | Open fails, close passes | Floor verdict flips |
|---|---:|---|---|---|---|---:|
| NBA | 63 | 0.1226 / **0.1069** | 14: 0.929 vs 0.882 | 4: all hit | 9: all hit | 13 of 27 (48%) |
| NCAAB | 841 | 0.0612 / 0.0607 | 656: 0.956 vs 0.934, **+2.2 (0.6)** | 18: all hit | 35: 0.886 vs 0.867 | 53 of 709 (7.5%) |
| NCAAF | 75 | 0.1298 / 0.1301 | 26: 0.808 vs 0.906, −9.8 (4.9) | 5: 0.800 | 16: 0.937 vs 0.871 | 21 of 47 (45%) |
| NFL | 82 | 0.1393 / **0.0954** | 1 | 1 | 40: 0.975 vs 0.878 (open 0.704) | 41 of 42 |

- NFL "opens" sit far from the close: 40 games opened at 0.70 and closed at 0.88. They look like an early-week line, so the NFL open is not a usable screen price, and the close is the price to gate on.
- NCAAB 85%+ favourites are underconfident at both open and close (+2.2). This is S558-1 again, and it is irrelevant live because NCAAB is excluded.
- NCAAF 85%+ favourites lost 9.8 points against the close on 26 games. That is too few to act on, and it runs the opposite way to S566-1, which concerns 60–85¢ favourites.

The decision-relevant point is the flip rate. In NBA and NCAAF almost half the 85%+ candidates change floor verdict between first sighting and close. A floor checked on the screen price is wrong about half the time there, so the v2 rule of re-quoting every leg at submit transfers with more force to these sports than to NCAAB.

---

## 3. Transfer verdict per v2 component

| v2 component | NBA | NHL | NCAAB | NFL | NCAAF | MLB |
|---|---|---|---|---|---|---|
| Clean mid = p_leg | Holds (−0.2, SE 0.8) | Holds (+0.2, SE 1.8) | Holds on mid; legs lose vs ask | Untestable (no quotes); book close calibrated (CLA-565) | Untestable; book close (CLA-566/575) | Untestable; tight mid calibrated in CLA-545 |
| BLOCK_PHASE | **Holds −3.1** | **Holds −7.0 (newly visible)** | No loss (+1.6) | −19.4, one game | No data | No data; logic identical |
| Floor on mid | **Holds (−10.5 saved)** | Price filter only (+0.1) | Excluded live | No quotes | Book flips 45% | — |
| Re-quote every leg | Holds (CLA-714 P4) | Holds | Holds | Mandatory (0% tracker) | Mandatory (flip 45%) | Mandatory |
| `*PROT` YES ≥ 96¢ | **41/41 hit**; 90–96¢ −6.7 | No `*PROT` series | No `*PROT` series | **−24 to −31 (27 legs, 2 games)** | No `*PROT` series | No `*PROT` series |
| Exposure cap 3 | Holds (accuracy and exposure) | Holds (exposure 44%) | Holds | Holds | Same rule | Same rule |
| CLV direction | Valid | **Invalid (inverts)** | Valid | Untested | Untested | Untested |
| Model gap audit | No effect | −16.1 vs cal_p | −15.6 vs cal_p | — | — | — |

---

## 4. Per-sport analog, data availability, expected effect and test plan

**NBA.**
- *Analog:* v2 as written.
- *Data:* tracker covers 37% of ticket-legs; `*PROT` is untracked; `lead_h` covers 86%.
- *Expected effect:* blocking in-play legs adds about 2.6 points per affected unique leg. The mid floor removes legs running 10.5 points under their ask. The `*PROT` ≥ 96¢ floor keeps the only cell that hit every leg.
- *Test plan:* on the forward window, v2.1 shadow rows per considered leg, with BLOCK_PHASE counted by `phase_src`. Pass bar in §8.

**NHL.**
- *Analog:* the same gate.
- *Data:* tracker coverage 26%; no tracker tip for in-play legs; `lead_h` 99%.
- *Expected effect:* the largest per-leg in-play loss (−7.0 ticket-weighted, placed a median 112 minutes after the start, in the third period). It is concentrated in player NO ceilings, which are already barred, and in goals/total/spread NO legs.
- *Test plan:* (a) phase from the NHL schedule start; (b) report NHL CLV only next to realised, never as a flag; (c) split in-play NHL legs into ceilings and game-line NO to see whether the loss survives after the ceiling ban.

**NCAAB.**
- *Analog:* gate as written, but not live-eligible.
- *Data:* tracker 72%, `lead_h` 96%.
- *Expected effect:* none in play. PASS legs still lose (−3.9), which keeps the exclusion.
- *Test plan:* research-only replay. The exclusion is re-checked at placement (CLA-645).

**NFL.**
- *Analog:* gate as written, with every quote taken from the submit GET.
- *Data:* 0% tracker, `lead_h` on 168 of 422 legs, `*PROT` legs on two slates.
- *Expected effect:* in-play placement on one game cost 19 points, and `*PROT` YES under 96¢ missed 24–31 points (CLA-559/748 agree). Both rules are binding.
- *Test plan:* log a v2.1 row for every NFL leg considered. Promotion needs at least 4 NFL slates with the phase from the nflverse/ESPN schedule (CLA-556 reached 91% coverage by schedule join).

**NCAAF.**
- *Analog:* game-line legs (spread/total NO boosters, favourite YES). There is no `*PROT` series.
- *Data:* no Kalshi placed or tracker rows. ESPN bowl summaries and `CLA-062 lp.jsonl` hold daily Kalshi bowl mids (40 bowls).
- *Expected effect:* floor churn of 45% means the submit GET matters most here. Bowl opt-outs make news timing the main risk (CLA-531/062).
- *Test plan:* before any NCAAF leg goes on a live ticket, shadow-log a v2.1 row per bowl leg considered. Grade hit against the submit mid on at least 20 bowl legs. Results from Dec 27 onward stay sealed until Blaine opens them.

**MLB.**
- *Analog:* K floors, outs floors and tail-total NO boosters. There is no `*PROT` series.
- *Data:* off-season. The specialist backtests (`research/mlb_specialist/backtests/`) hold Kalshi edge and maker tests. There is no December quote tape.
- *Expected effect:* the phase rule matters most for first-inning placement on starter K floors, because a starter's early pitch count changes the floor quickly.
- *Test plan:* at opening week, run the v2.1 shadow with `start_ts` from the Stats API schedule. Add a `lineup_confirmed` news state, because MLB lineups post 1–4 hours before first pitch. The pass bar is the same as NBA.

---

## 5. Gate v2.1: changes to CLA-714 v2 (spec)

Only the items below change. Everything else in CLA-714 §3 stands.

### 5.1 New and changed fields

| Field | Definition |
|---|---|
| `start_ts`, `start_src` | Authoritative start. Priority: `espn_summary` → `league_schedule` (NBA/NHL API, nflverse, Stats API, ESPN CFB) → `ledger_lead` (replay only: `placed + lead_h·3600`) → `tracker_tip` (replay only). The pool `start_utc` fallback is never used (3 h late; CLA-649) |
| `lead_min` | (start_ts − t_submit)/60. Negative means in play |
| `phase_at_submit` | `IN_PLAY` if lead_min < 0; `UNKNOWN` if there is no start from the first two sources live; else `PREGAME` |
| `clv_direction_valid` | `true` for NBA and NCAAB, `false` for NHL (§2.7), `null` (untested) for NFL, NCAAF and MLB |
| `model_gap_flag` | `cal_p − mid ≥ 0.03`, audit only, in all sports. The row also carries `model_gap_evidence`: `"NCAAB/NHL −16 vs cal_p; NBA null"` |
| `leg_ticket_share` | open_tickets_with_leg / open tickets on the slate. Audit field for the 44% NHL exposure share |

### 5.2 Decision order

The order changes in one place: phase is evaluated **before** `NO_QUOTE`. A leg that is in play must be reported as `BLOCK_PHASE` even when it has no quote, so post-mortems attribute the loss correctly. Both block either way.

```
if phase == IN_PLAY:                               BLOCK_PHASE
elif phase == UNKNOWN:                             HOLD_REQUOTE   (fetch start)
elif no bid/ask or no quote time:                  NO_QUOTE
elif quote_age_s > 60:                             HOLD_REQUOTE
elif book != CLEAN:                                BLOCK_BOOK
elif news == FRESH_NEWS or (cls == prot_yes and news == NOT_EVALUATED):  HOLD_REQUOTE
elif sport == MLB and lineup_confirmed is false:   HOLD_REQUOTE   (spec only; not testable now)
elif sharp == STALE_KALSHI:                        HOLD_REQUOTE (polls < 2) else FAIL_STALE
elif mid < effective floor:                        FAIL_FLOOR     (prot_yes: max(floor, 0.96))
elif ask >= 0.985:                                 FAIL_CAP98
elif open_tickets_with_leg >= 3:                   EXPOSURE_SWITCH (switch player; never a tighter rung)
else:                                              PASS
```

Ticket rules are unchanged:
- Protected Picks on, and every YES player prop is `*PROT`.
- No player NO ceilings.
- No NCAAB on live tickets.
- If a safer rung of a player is capped, switch player.
- The ticket verdict is `BLOCK` if any leg is `BLOCK_PHASE`.

### 5.3 Thresholds

All are carried over from CLA-714 and none was fitted here: `MIN_BID 0.30`, `MAX_WIDTH 0.05`, `QUOTE_MAX_AGE_S 60`, `PROT_FLOOR 0.96`, `CAP_ASK 0.985`, `MAX_LEG_TICKETS 3`, `MODEL_GAP_FLAG 0.03`. The `clv_direction_valid` map is a reporting switch, not a gate threshold.

---

## 6. Prototype (Python, not executed)

```python
SPORT_CLV_VALID = {"nba": True, "cbb": True, "nhl": False,
                   "nfl": None, "ncaaf": None, "mlb": None}
LIVE_START_SOURCES = ("espn_summary", "league_schedule")
REPLAY_START_SOURCES = LIVE_START_SOURCES + ("ledger_lead", "tracker_tip")

def resolve_start(leg, sources, replay=False):
    """Return (start_ts, start_src). Never use the pool start_utc fallback."""
    order = REPLAY_START_SOURCES if replay else LIVE_START_SOURCES
    for src in order:
        ts = sources.get(src)
        if ts is not None:
            return int(ts), src
    return None, None

def phase_at(t_submit, start_ts):
    if start_ts is None:
        return "UNKNOWN", None
    lead_min = (start_ts - t_submit) / 60.0
    return ("IN_PLAY" if lead_min < 0 else "PREGAME"), round(lead_min, 1)

def gate_leg_v21(leg, q, ctx):
    """leg: sport, cls, ticker_side; q: bid, ask, quote_ts (or None);
    ctx: t_submit, start sources, floor, news, sharp, open_tickets_with_leg,
    sharp_polls, lineup_confirmed, replay."""
    start_ts, start_src = resolve_start(leg, ctx["starts"], ctx.get("replay", False))
    phase, lead_min = phase_at(ctx["t_submit"], start_ts)
    row = {"start_ts": start_ts, "start_src": start_src, "lead_min": lead_min,
           "phase_at_submit": phase,
           "clv_direction_valid": SPORT_CLV_VALID.get(leg["sport"])}
    if phase == "IN_PLAY":
        return {**row, "action": "BLOCK_PHASE"}
    if phase == "UNKNOWN":
        return {**row, "action": "HOLD_REQUOTE"}
    if q is None or q.get("bid") is None or q.get("ask") is None or q.get("quote_ts") is None:
        return {**row, "action": "NO_QUOTE"}
    bid, ask = q["bid"], q["ask"]
    age = ctx["t_submit"] - q["quote_ts"]
    mid = (bid + ask) / 2.0
    row.update(bid_submit=bid, ask_submit=ask, mid_submit=mid, p_leg=mid,
               quote_age_s=age)
    if age > 60:
        return {**row, "action": "HOLD_REQUOTE"}
    if bid < 0.30 or (ask - bid) > 0.05 + 1e-9:
        return {**row, "action": "BLOCK_BOOK"}
    if ctx["news"] == "FRESH_NEWS" or (leg["cls"] == "prot_yes" and ctx["news"] == "NOT_EVALUATED"):
        return {**row, "action": "HOLD_REQUOTE"}
    if leg["sport"] == "mlb" and ctx.get("lineup_confirmed") is False:
        return {**row, "action": "HOLD_REQUOTE"}
    if ctx["sharp"] == "STALE_KALSHI":
        return {**row, "action": "HOLD_REQUOTE" if ctx.get("sharp_polls", 0) < 2 else "FAIL_STALE"}
    floor = max(ctx["floor"], 0.96) if leg["cls"] == "prot_yes" else ctx["floor"]
    if mid < floor - 1e-9:
        return {**row, "action": "FAIL_FLOOR"}
    if ask >= 0.985:
        return {**row, "action": "FAIL_CAP98"}
    if ctx["open_tickets_with_leg"] >= 3:
        return {**row, "action": "EXPOSURE_SWITCH"}
    return {**row, "action": "PASS"}
```

Replay parity: the jq relabel in `g1_v2_phase_blindspot.json` (`act2`) is the replay of the first two branches. It reproduces §2.2: BLOCK_PHASE 831 graded ticket-legs, NO_QUOTE 4,392. The Python above needs a parity run against `g1` before any use.

---

## 7. Shadow-output schema

`cla760.gate_leg.v21` is `cla714.gate_leg.v2` (CLA-714 §5) plus these fields:

| Field | Type | Notes |
|---|---|---|
| `schema` | str | `cla760.gate_leg.v21` |
| `start_src` | str | espn_summary / league_schedule / ledger_lead / tracker_tip |
| `lead_min` | num or null | Negative = in play |
| `clv_direction_valid` | bool or null | Per-sport map in §6 |
| `model_gap_evidence` | str | Fixed text, so the reader does not over-read the flag |
| `leg_ticket_share` | num | Share of the slate's open tickets carrying this leg |
| `lineup_confirmed` | bool or null | MLB only; null elsewhere |

`cla760.wave_grade.v21` is `cla714.wave_grade.v2` plus `by_sport: [{sport, n, mean_clv, mean_realised, clv_direction_valid}]`. A wave's CLV sign is reported only for sports where `clv_direction_valid` is true.

---

## 8. Promotion criteria (Blaine decides; nothing is promoted)

| Component | Forward test (sealed window, once Blaine opens it) | Pass bar |
|---|---|---|
| v2.1 phase resolver (schedule start, phase before NO_QUOTE) | Every considered leg in all live sports | `start_src` ∈ {espn_summary, league_schedule} on ≥ 99% of rows; zero in-play legs on pregame tickets. The pooled replay effect is −5.2 (SE 1.8, t ≈ −2.9), just under the 3.0 bar, so it promotes as a **process control** (the leg is blocked, not re-priced), not as an alpha claim |
| NHL in-play block | ≥ 15 NHL slates | Report only. In-play NHL legs that would have passed ≥ 3 points under their ask, with t ≥ 3.0, before any claim of savings |
| v2-F floor on mid, NBA | ≥ 600 NBA placeable legs, ≥ 10 slates | Ask-pass/mid-fail legs ≥ 2 points under their ask with t ≥ 3.0 |
| `clv_direction_valid` map | 2 weeks of wave post-mortems | For each sport, sign agreement between CLV bucket and realised ≥ 60% of waves to keep `true`. NHL stays `false` unless it reaches that bar |
| NFL `*PROT` under 96¢ | Already blocked by the 0.96 floor | No change; keep counting |
| NCAAF / MLB | First 20 shadow legs each | Shadow rows complete (start, quote ≤ 60 s, floor on mid) before any live use |

- **Multiple-testing ledger:** this brief tested **16 versions**: a1 ticket-weighted, a1 unique, b1 halves, b2 vs ask, b2 vs mid, c1, d1, e1, f1, g1 relabel, g1 halves, h1, i1, i2, j1, k1. With CLA-664's 13 and CLA-714's 13, the family has **42**.
- **Holdout:** every third forward slate date stays out of every tuning step.
- Backtest 05 stays first. Dec 27+ results stay sealed.

---

## 9. Red team (Maya)

1. **`lead_h` is a ledger field, not a submit-time stamp.** It agrees with the tracker on every one of the 3,862 rows where both exist, but its own source (the start time the ledger used) is not audited here. A wrong start in NHL would mislabel legs. The live rule uses the schedule start, not `lead_h`.
2. **NFL in-play is one game.** The 81 ticket-legs cannot carry an SE. The NFL row is an example, not evidence.
3. **The pooled in-play t ≈ −2.9 is ticket-weighted.** On unique legs it is −3.5 (SE 1.9, t ≈ −1.8). Both measure the same direction, but only the ticket-weighted number is near the bar, and ticket weighting counts reused legs more than once.
4. **The in-play effect is a late-December effect** (Dec 1–12 +0.6 on 97 legs). With so few early legs this proves nothing either way, but the evidence is one fortnight.
5. **The NHL CLV inversion rests on 48 legs in 17 games.** It may be one or two slates' goalie news. I report it as "not valid as a direction check", not as "fade CLV".
6. **The model-gap cells disagree in sign across sports** (NBA +1.5 vs cal_p). That is why the flag is audit-only. Fishing a per-sport flag out of this table would be the multiple-testing trap.
7. **The book stand-ins (§2.8) are moneyline favourites, not Kalshi legs.** The NFL open looks contaminated (an early-week line), and NCAAF has 75 games. They show floor churn, not leg accuracy.
8. **No Dabble or MLB evidence.** Dabble legs on disk sit well under 85%, and MLB is out of season.
9. **Leakage:** every input predates its game. All outcomes come from games before Dec 27, 2026.

---

## 10. Exploration note (Sora, 15% slot)

This brief writes only under `reports/`, so this section stands in for the `EXPLORATION_LOG.md` entry.

- **Hypothesis for Maya:** NHL in-play losses come from late-game state (an empty net and a trailing team pressing) on goals/total/spread NO legs placed in the third period. Test: on the forward window, split NHL in-play legs by minutes after the start (< 60 / 60–120 / > 120) and by score state at placement.
- **Hypothesis:** the NHL CLV inversion comes from goalie-confirmation drift on legs that do not depend on the goalie (skater goals NO). Test: tag each NHL leg with goalie-confirmed-at-placement and repeat §2.7.
- **Dead end:** re-quoting a leg that is already in play. Sibling legs barely re-priced (0.896 vs 0.890) and still missed by about 6 points, so the only fix is the block.
- **Data gap to fix first** (spec, not code): log `start_ts` and `start_src` in the placer's pre-bet row for every sport. Today only `legs_all.jsonl` carries a usable lead time, and it is written after the fact.

---

## 11. Reproduction

All programs are single-line jq and are listed in `CLA-760_scripts/README.md`:
- Extract: `j760.jsonl` (8,440 rows: CLA-714 `placed_join` + ledger `lead_h`, `model_p` + ticker game key).
- Result files: `a1_phase_by_sport.json`, `b1_calib_gap_by_sport.json`, `b2_model_gap_by_sport.json`, `c1_reuse_by_sport.json`, `d1_prot_by_sport.json`, `e1_clv_by_sport.json`, `f1_shadow_v2_by_sport.json`, `g1_v2_phase_blindspot.json`, `h1_ticket_inplay.json`, `i1_inplay_vs_sibling_pre.json`, `i2_inplay_x_reuse.json`, `j1_dabble_reuse.json`, `k1_floor_churn_book.json`.
- Inputs: `research/loss_autopsy/legs_all.jsonl`, `CLA-714_scripts/placed_join.jsonl` and `shadow_v2_placed_dec01_25.jsonl`, `CLA-055_scripts/legs_graded.jsonl`, `CLA-754_scripts/gl754.jsonl`.

No production file was read for editing or edited.
