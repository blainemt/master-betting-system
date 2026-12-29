# CLA-586: Follow-through on CLA-555, cross-sport transfer of "Current gaps (from MASTERFINDINGS.md and queue.json)"

**Claude Architect, worker 2. Written Dec 28, 2026, about 3:53 to 4:35 AM PT. Research only.**

- I placed no bets, created or accepted no RFQs, edited no production code, restarted nothing, and committed or pushed nothing.
- I opened no SQLite database and no `-wal`/`-shm` file.
- Every input row is dated **Dec 26, 2026 or earlier**. The Dec 27+ holdout is untouched.
- `python3` needed approval in this runner, so every number comes from inline `jq` over sibling extracts. The programs, extracts and golden values are in `CLA-586_scripts/README.md`.
- Scope is the six core sports: NBA, NFL, NHL, NCAAB, NCAAF and MLB.

---

## 0. Bottom line

CLA-555 tested four "Current gaps" claims (G1–G4) sport by sport. It closed G4, kept "the mid is the leg probability", and left two shadow leads (S555-1, S555-2) plus a shadow stage. This follow-through re-tested the part of CLA-555 that its NBA and NHL conclusions depend on, and audited the stage it proposed.

1. **CLA-555's NBA and NHL "model vs mid" tests did not test a model.** The tracker's calibrated probability `c` is tied to the ask:
   - **NBA:** 89.4% of legs have |c − ask| ≤ 1.5¢. On tight quotes the median c − ask is −0.4¢.
   - **NHL:** 64.3% of legs are within 1.5¢. The median c − ask is +0.5¢.
   - **NCAAB** is the only sport where `c` is an independent model (5% of legs within 0.5¢ of the ask).

   So CLA-555's "NBA model ≈ mid, blend weight 0.5" result was really a comparison of ask against mid.
2. **I re-ran G2 with independent production forecasts.** For NBA I used the raw forecast mean and SD (normal approximation, 11,119 legs matched). For NHL I used the v3 points pmf (2,429 of 2,429 legs matched). **"The mid is the leg probability" now holds in all three sports that have model data.**
   - **NBA raw model:** worse than the mid on Brier, +0.00224 (z 3.72), on 6,791 legs and 86 games. At raw p ≥ 0.90 it is calibrated (10-leg overstatement 1.00x and 1.01x). The model-overconfidence half of G2 therefore **does not transfer to NBA**.
   - **NBA walk-forward blend:** weight 0.17 → 0.22, ΔBrier −0.00017 (z −1.10). A per-series × side blend is worse than the pooled one (−0.00004).
   - **NHL raw model:** ties the mid (ΔBrier −0.00015, z −0.19, 1,511 legs, 110 games). At raw p ≥ 0.90 the overstatement swings from 1.33x (Dec 3–16) to 0.76x (Dec 17–26).
   - **NHL walk-forward blend:** weight 0.21 → 0.47, ΔBrier −0.00040 (z −1.33). With a shrunk intercept added, −0.00055 (z −1.45).
   - **NCAAB:** blend weight 0 on every date (CLA-555).
   - Pooling NBA and NHL gives a blend gain of about −0.00022 (z ≈ −1.6). The independent models carry a little information, but nowhere near t 3.
3. **S555-1 and S555-2 are retired.**
   - **S555-1, NBA half:** 82 of its 85 NBA legs are on wide quotes, where `c` ≈ ask lies well above the mid. It is the wide-quote anchor question again (CLA-453/470): flagged legs ran −0.7 pp against the ask.
   - **S555-1, NHL half:** 117 tight legs, +7.4 pp vs mid (z 2.62). Rebuilt on the independent model and measured within date × rung, it shrinks to +2.4 pp (SE 2.3).
   - **S555-2:** its strength sits on 36 wide-quote legs that S555-1 also flags. On tight quotes it is +2.0 pp over the matched 85–90¢ band baseline.
   - Both are replaced by one shadow lead, **S586-1**: the independent model is ≥ 3¢ above the mid on a tight NBA or NHL quote. In sample it is NBA +1.7 pp (z 1.24, 551 legs) and NHL +3.2 pp (z 1.96, 601 legs). On Dec 26 it was negative in both sports (NBA −3.2 pp on 58 legs, NHL −0.8 pp on 46).
4. **The CLA-555 stage broke two standing rules.** Its `kalshi_leg_ok` passed:
   - **unprotected YES player props**, although the standing order says every YES player prop must be `*PROT`;
   - **NBA rebounds and points NO legs that BP-87 blocks** (rebounds NO only at 16+, points NO only at 35+, ask and model_p ≥ 0.92; `preplacement_gate.py:3720-3722`).

   On Dec 26 it marked 432 NBA legs OK, and **287 of them (66%) are not placeable**: 133 unprotected YES and 154 BP-87-blocked NO. Over Dec 3–26 the NBA OK count falls from 6,522 to 2,252 under the corrected stage v2.

   The blocked groups are not less accurate in the universe:
   - unprotected YES: +1.1 pp vs mid (z 1.54);
   - BP-87-blocked NO: 0.0 pp;
   - allowed NO: +0.8 pp.

   So the rules cost nothing in universe accuracy. They exist because of selection on placed legs (CLA-474).
5. **Football.** NFL placed unique legs, tight, mid 85¢+, non-`*PROT`: +2.4 pp vs mid on 99 legs, but only 5 games (z 1.53). NFL `*PROT` YES on the same cut: −13.0 pp on 29 legs (6 games). NCAAF has 13 legs. **MLB** has no new data (offseason).

**Promotions: 0. Rule changes: 0.** Recommended (research-side only, needs Blaine's sign-off before any production use):

- Use stage v2 in place of v1 for any shadow audit.
- Drop S555-1 and S555-2 from the forward-test queue.
- Pre-register S586-1 as the only remaining "model disagreement" lead.

---

## 1. Hypotheses and KPIs

| ID | Falsifiable claim | KPI |
|---|---|---|
| F1 | The tracker's `c` is an independent model in NBA and NHL | Share of legs with \|c − ask\| ≤ 1.5¢; c − ask and c − mid quantiles by quote class |
| F2 | With an independent production forecast, a walk-forward blend beats the mid in NBA and NHL (G2 transfer) | Walk-forward ΔBrier vs mid, game-clustered z ≤ −3 |
| F3 | The production model is overconfident at 90%+ in NBA and NHL, as in NCAAB | Hit − model at raw p ≥ 0.90; 10-leg overstatement j10 by period |
| F4 | S555-1 survives the quote-class split and a within-date control | Hit − mid by tight/wide; within date × rung contrast with jackknife |
| F5 | S555-2 survives the tight-quote split and a matched price band | Hit − mid vs the tight 85–90¢ band |
| F6 | The CLA-555 stage's `kalshi_leg_ok` complies with the standing orders and BP-87 | Count of OK legs that break a rule; universe hit − mid of each blocked group |
| F7 | Football placed legs follow the same mid rule | Hit − mid and hit − ask on unique placed legs by `*PROT` YES vs other |

---

## 2. Results

### 2.1 F1: the tracker's `c` follows the ask in NBA and NHL

In-band legs with mid ≥ 0.80. Quantiles are 5 / 25 / 50 / 75 / 95%.

| Sport | Quote class | n | c − ask | c − mid | Share with \|c − ask\| ≤ 0.5¢ |
|---|---|---|---|---|---|
| NBA | TIGHT | 9,032 | −1.5 / −0.8 / −0.4 / −0.1 / +0.5¢ | −0.8 / 0.0 / +0.4 / +0.8 / +1.6¢ | 53.7% |
| NBA | WIDE_5_7C | 276 | −1.8 / −1.0 / −0.7 / −0.3 / +0.2¢ | +1.0 / +1.7 / +2.1 / +2.5 / +3.3¢ | 32.6% |
| NBA | WIDE_BID_BACKED | 68 | −3.0 / −1.2 / −0.8 / −0.5 / −0.2¢ | +2.0 / +3.2 / +3.9 / +5.6 / +7.8¢ | 25.0% |
| NHL | TIGHT | 1,502 | −1.1 / −0.1 / +0.5 / +1.3 / +2.3¢ | −0.2 / +0.7 / +1.4 / +2.1 / +3.2¢ | 35.1% |
| NCAAB | TIGHT | 7,821 | −15.1 / −7.0 / −2.0 / +1.5 / +7.0¢ | −14.1 / −5.5 / −0.5 / +2.5 / +8.0¢ | 5.1% |

Over all legs that have `c`, the share within 1.5¢ of the ask is **NBA 89.4%** and **NHL 64.3%** (`p10_stage_v2_summary.json`).

What this means:

- In NBA, `c` is the ask shaded down by about half a cent.
- "Model 3¢+ above the mid" can only happen when ask − mid is 3¢+, which is a wide quote. That is why 82 of S555-1's 85 NBA legs are wide (§2.4).
- CLA-555's NBA blend weight of about 0.5 just splits the difference between the ask and the mid.
- NCAAB is the only sport where CLA-555 tested a real model, and that model has zero weight.
- This matches the "cal_p anchor trap" in earlier notes (CLA-090, CLA-460).

### 2.2 F2 and F3: independent production models against the mid

**Sources** (all as-of; details in the README):

- **NHL:** production v3 points pmf (`CLA-068_scripts/prod.jsonl`). I use only rows whose input data date (`asof`) is before the game date. The NO-side probability of rung k is the sum of pmf[0..k−1].
- **NBA:** production forecast mean and SD per stat (`CLA-053_scripts/fc_rows.jsonl`), latest fetch before 9 AM PT on game day. P(stat ≥ k) = 1 − Φ((k − 0.5 − mean)/SD).
- The NBA normal approximation is crude for threes and assists. It is a test of the forecast's information, not of production's own leg probability.

**Whole-sample comparison.** In-band, mid 80¢+, ask under 99¢. ΔBrier is anchor minus mid; negative is better than the mid.

| Sport | n (games) | Hit | Mid | Raw model | Hit − raw (z) | Raw ΔBrier vs mid (z) | Tracker `c` ΔBrier vs mid (z) |
|---|---|---|---|---|---|---|---|
| NBA | 6,791 (86) | 88.03 | 88.21 | 84.82 | **+3.21 (7.60)** | **+0.00224 (3.72)** | −0.00011 (−1.22) |
| NHL (NO) | 1,511 (110) | 89.54 | 87.85 | 90.30 | −0.76 (−0.76) | −0.00015 (−0.19) | −0.00034 (−0.94) |

**Raw p ≥ 0.90.** This is the G2 "overconfident at 90%+" claim.

| Sport | Period | n (games) | Hit | Raw | Hit − raw (z) | Hit − mid (z) | 10-leg overstatement: raw | 10-leg overstatement: mid |
|---|---|---|---|---|---|---|---|---|
| NBA | A (≤ Dec 16) | 1,054 (55) | 93.26 | 93.28 | −0.01 (−0.02) | +0.43 (0.49) | 1.00x | 0.96x |
| NBA | B | 630 (31) | 93.17 | 93.24 | −0.06 (−0.05) | +0.71 (0.61) | 1.01x | 0.93x |
| NHL | A | 679 (83) | 90.28 | 92.88 | −2.60 (−1.90) | +0.49 (0.35) | 1.33x | 0.95x |
| NHL | B | 224 (27) | 95.54 | 92.94 | +2.59 (1.68) | +4.61 (3.00) | 0.76x | 0.61x |

- NBA raw p ≥ 0.90 with mid under 90¢: 302 legs, hit 90.07% against raw 92.41% (−2.34 pp, z −1.41) and mid 87.12% (+2.95 pp, z 1.78).
- NHL period B is the known NHL points NO "mid runs low" cell (S544-2, 27 games). It favours any anchor above the mid.

**Walk-forward blends.** Expanding window; each test date is fitted only on earlier dates; the first test date is the sixth slate. The blend is p = mid + w·(raw − mid), with w = Σ(y − mid)(raw − mid) ÷ (Σ(raw − mid)² + 0.5), clipped to [0, 1].

| Sport | Test legs (dates) | Fitted w (first → last) | Blend ΔBrier (z) | Variant (z) | Raw alone (z) | Ask (z) |
|---|---|---|---|---|---|---|
| NBA | 5,336 (9) | 0.17 → 0.22 | −0.00017 (−1.10) | per series × side w: −0.00004 (−0.27) | +0.00219 (3.20) | +0.00017 (1.49) |
| NHL (NO) | 990 (10) | 0.21 → 0.47 | −0.00040 (−1.33) | + shrunk intercept: −0.00055 (−1.45); intercept only −0.00026 (−1.28) | −0.00047 (−0.51) | −0.00013 (−0.40) |
| NCAAB (CLA-555) | 6,519 (15) | 0 → 0 | 0 | — | +0.00551 (6.46) | +0.00019 (0.85) |

The last NBA per-series × side weights are: threes NO 0.22, threes YES 0, assists NO 0.33, assists YES 0.10, points NO 0.16, points YES 0.16, rebounds NO 0.30, rebounds YES 0. The finer split overfits: it gains less than the pooled weight.

**Disagreement bands** (raw − mid), hit − mid in pp (z):

| Sport | Below −6¢ | −6 to −3¢ | Within 3¢ | +3 to +6¢ | Above +6¢ |
|---|---|---|---|---|---|
| NBA | −1.43 (−1.55), n 1,735 | −1.28 (−1.57), n 1,626 | +0.81 (1.28), n 2,852 | +1.60 (1.00), n 431 | +2.19 (0.83), n 147 |
| NHL (NO) | — | −1.08 (−0.22), n 38 (≤ −3¢) | +0.72 (0.59), n 871 | +2.75 (1.55), n 426 | +4.53 (1.71), n 176 |

**NHL within-date control** (`p6`; tight NO legs, raw − mid ≥ 3¢ against the other legs of the same date and rung):

- Contrast +2.42 pp (SE 2.27), 22 of 30 cells positive.
- Rung 2 only: +1.79 pp (SE 2.50).
- Leave-one-date-out range: +1.46 to +4.43 pp.

Read:

- **F3 fails outside NCAAB.** The NBA raw model is calibrated at 90%+, and NHL flips sign between periods. The model-overconfidence half of G2 is an NCAAB property (CLA-555) and does not transfer.
- **F2 fails everywhere.** No independent model beats the mid walk-forward at z ≤ −3. Both independent models do show a monotone disagreement gradient of about 3–5 pp from the low band to the high band, and blend weights of about 0.2. That is real but small information, already mostly in the price.
- **Selection trap.** Conditioning on mid ≥ 0.80 makes any second predictor look underconfident: the NBA raw mean is 84.8 against a hit rate of 88.0. Conditioning on model ≥ 0.90 makes it look overconfident. This is the CLA-460 "selection on a noisy model" effect. Only the walk-forward Brier comparison is free of it, so do not read the +3.21 pp (z 7.6) as a usable edge.

### 2.3 F4: S555-1 decomposed

S555-1 is model − mid ≥ 3¢ with mid ≥ 80¢, in NBA and NHL (`p2`). Hit − mid in pp (z), and against the ask:

| Sport | Quote | Flag | n (games) | Hit − mid | Hit − ask | Ask ΔBrier vs mid (z) |
|---|---|---|---|---|---|---|
| NBA | tight | no | 9,029 (117) | +0.06 (0.16) | −0.78 (−2.07) | +0.00007 (0.91) |
| NBA | tight | yes | 3 | — | — | — |
| NBA | wide | no | 262 (66) | +0.01 (0.01) | −2.82 (−1.41) | +0.00056 (0.50) |
| NBA | wide | yes | 82 (36) | +4.22 (1.27) | −0.71 (−0.21) | −0.00261 (−0.96) |
| NHL | tight | no | 1,385 (110) | +1.40 (1.33) | +0.55 (0.53) | −0.00012 (−0.68) |
| NHL | tight | yes | 117 (73) | **+7.38 (2.62)** | +6.37 (2.26) | −0.00120 (−1.85) |

Read:

- **The NBA half of S555-1 is a quote-width cell.** Flagged wide legs hit near their ask (−0.7 pp), not above it. The question it raises is whether the ask is the better anchor on wide quotes. That question already has an owner: CLA-470 anchors on the mid when the bid is 30¢+ and on the ask otherwise (z −3.08), and CLA-453 found that wide standard legs miss against the ask while the mid is right. **Retire it.**
- **The NHL half** is +7.4 pp on the tracker `c`. Using the independent NHL model with a same-date, same-rung control, it drops to +2.4 pp (SE 2.3). Most of the raw cell is the S544-2 points NO period-B lift. **Retire it in favour of S586-1** (§4).

### 2.4 F5: S555-2 decomposed

S555-2 is NBA, model ≥ 0.90 and mid < 0.90.

| Cell | n (games) | Hit − mid (z) | Hit − ask (z) |
|---|---|---|---|
| Tight, not S555-2 | 8,813 (117) | −0.02 (−0.04) | −0.85 (−2.21) |
| Tight, S555-2 | 219 (101) | +2.97 (1.71) | +1.89 (1.09) |
| Wide, S555-2 | 74 (37) | +2.39 (0.75) | −1.91 (−0.60) |
| S555-2 that is also S555-1 (wide) | 36 | **+9.76 (3.73)** | — |
| S555-2 that is not S555-1 | 257 | +1.85 (1.03) | — |
| Matched band: tight, mid 85–90¢, not S555-2 | 2,791 (117) | +1.01 (1.70) | — |
| Matched band: tight, mid 85–90¢, S555-2: A / B | 123 / 96 | +4.23 (1.88) / +1.35 (0.50) | — |

On tight quotes S555-2 means "ask ≥ about 0.905 and mid < 0.90", a quote that straddles 90¢. It is +2.0 pp over its own price band, and that difference fades from period A to period B. The z 3.73 cell is 36 wide-quote legs: one cell out of about 145 comparisons, and it is S555-1 again. **Retire it.**

### 2.5 F6: the CLA-555 stage against the standing orders

The universe is NBA and NHL tight, in-band legs with mid ≥ 85¢, which is where v1 `kalshi_leg_ok` was true (`p1`).

| Sport | Group | Live status | n (games) Dec 3–26 | Hit − mid (z) | Hit − ask (z) | Dec 26 n | Dec 26 hit − mid (z) |
|---|---|---|---|---|---|---|---|
| NBA | YES player prop, not `*PROT` | **Blocked** ("YES player props must be `*PROT`") | 1,960 (117) | +1.10 (1.54) | +0.27 (0.37) | 133 | −1.82 (−1.75) |
| NBA | Rebounds NO < 16 or points NO < 35, or ask/model < 0.92 | **Blocked** (BP-87 rule 3) | 2,310 (117) | 0.00 (0.00) | −0.84 (−1.57) | 154 | −2.61 (−1.13) |
| NBA | Threes NO, assists NO, BP-87-compliant points NO | Allowed (rule 2: one ticket per NO leg per slate) | 2,252 (117) | +0.80 (1.35) | −0.07 (−0.12) | 145 | +4.96 (3.98) |
| NHL | Points NO | Allowed (BP-87 does not cover NHL) | 1,085 (110) | +0.39 (0.34) | −0.47 (−0.41) | 134 | +4.17 (2.59) |

Read:

- **v1 marked 287 of 432 Dec 26 NBA legs (66%) as Kalshi-ready although live rules block them.** Over Dec 3–26 the NBA OK count falls from 6,522 to 2,252.
- **No rebounds NO leg in the tracker reaches BP-87's 16+ rung, and only 5 points NO legs reach 35+.** So the allowed NBA NO pool is threes and assists.
- The tracker panel holds **no `*PROT` series**. The only YES player props that may go live cannot be studied in this panel. `*PROT` evidence must come from placed legs (§2.6).
- **Universe accuracy does not justify relaxing either rule.** Blocked groups run within ±1.1 pp of the mid, and the placed-leg failures of unprotected YES are a selection effect (CLA-474).
- The Dec 26 "allowed" cells (+5.0 pp NBA, z 3.98; +4.2 pp NHL) are a single slate of 8 and 11 games, inside the sample. They are not an edge.

### 2.6 F7: placed legs by sport (football included)

Unique placed legs (ticker + side), dated Dec 26 or earlier, from CLA-453 placement quotes (`p9`). Cells with fewer than 10 legs are omitted.

| Sport | `*PROT` YES | Tight | Mid 85¢+ | n (games) | Hit − mid (z) | Hit − ask (z) |
|---|---|---|---|---|---|---|
| NBA | no | yes | yes | 1,635 (92) | +1.49 (1.92) | +0.65 (0.84) |
| NBA | yes | yes | yes | 207 (34) | −2.25 (−1.11) | −3.87 (−1.92) |
| NBA | yes | no | yes | 219 (35) | −2.12 (−1.07) | −5.05 (−2.55) |
| NFL | no | yes | yes | 99 (5) | +2.36 (1.53) | +1.68 (1.07) |
| NFL | yes | yes | yes | 29 (6) | −13.03 (−1.69) | −14.62 (−1.90) |
| NFL | yes | no | no | 19 (5) | −33.92 (−2.16) | — |
| NHL | no | yes | yes | 397 (49) | +1.12 (0.63) | +0.27 (0.16) |
| NHL | no | yes | no | 152 (52) | +6.59 (2.51) | +5.86 (2.23) |

Placed `*PROT` YES legs priced 85¢+ under-hit in NBA and NFL. Nearly all of them are under 96¢, which is why the 96¢+ rule stands (CLA-545 P4, CLA-452). Non-`*PROT` legs hit at or above the mid in every sport. NCAAF has 13 placed legs; MLB has none.

---

## 3. Per-sport transfer cards

**NBA**
- **Analog:** G2 born here, but CLA-555 tested the ask-tied `c`.
- **Data:** 15,313 tracker legs. 11,119 carry an independent raw probability; 6,791 are in band at 80¢+.
- **Effect on leg hit probability:**
  - The raw model is calibrated at 90%+ (j10 1.00x/1.01x), so G2's overconfidence does not transfer.
  - Walk-forward blend w ≈ 0.2, gain −0.00017 (z −1.1).
  - Wide-quote S555-1 is an anchor question, not a model signal.
- **Leg priorities:**
  - Protected floors: placed `*PROT` YES 85¢+ ran −2.2 pp vs mid. Keep 96¢+.
  - NO ceilings: threes and assists NO hit at the mid. BP-87 blocks rebounds and points NO below 16+/35+.
- **Test plan:** S586-1 forward (§4). A proper count-distribution version of the raw model (negative binomial for threes and assists) before any second look.

**NHL**
- **Analog:** G2 via the v3 points pmf. G4 was closed by CLA-555.
- **Data:** 2,429 tracker legs, all points (2,368 NO), every one matched to the pmf.
- **Effect:**
  - Raw model ties the mid (z −0.19). Blend w 0.21 → 0.47, gain −0.00040 (z −1.33).
  - Disagreement gradient +2.7/+4.5 pp in the +3¢/+6¢ bands. Within-date contrast +2.4 pp (SE 2.3).
- **Leg priorities:** points NO 85¢+ is allowed. S544-2 (points NO 2+) is unchanged and is graded jointly with S586-1 so the two are not counted twice.
- **Test plan:** S586-1 forward on NHL points NO, rung 2+, reported with and without the S544-2 cell.

**NCAAB**
- **Analog:** the only sport where `c` is an independent model.
- **Effect:** w = 0 on every date (CLA-555). The model overstates 90%+ legs (1.28x/1.50x). Mid-anchored legs are calibrated.
- **Use:** stays off live tickets. Dabble ranking by mid only.
- **Test plan:** none. Stage v2 keeps the `ncaab_excluded_live` block.

**NFL**
- **Data:** no tracker legs (`research/forward_tracker/log.jsonl` has 0 `KXNFL` rows). 384 combo legs (CLA-555) and 99 tight 85¢+ non-`*PROT` placed legs over 5 games.
- **Effect:** non-`*PROT` placed legs +2.4 pp vs mid (z 1.5). `*PROT` YES −13.0 pp (29 legs).
- **Test plan:** add NFL to the tracker logger (ask, bid, mid, raw model) before any 2027 model work. Count games, not legs.

**NCAAF**
- **Data:** 13 placed legs and 45 combo legs. Too thin for any G2 test.
- **Test plan:** grade bowl and playoff slates once the holdout policy releases them. Keep the CLA-555 verdict (G1 at worst).

**MLB**
- **Data:** offseason. No Kalshi legs since Sept 23 (CLA-478).
- **Test plan:** in 2027, run stage v2 on K/outs ladders with the specialist's raw model as `pr`. The prediction is the same as NBA and NHL: blend w ≤ 0.3 and no z ≤ −3 gain. CLA-555 already reports that the MLB market beats the specialist model on Brier.

---

## 4. Shadow lead S586-1 (replaces S555-1 and S555-2)

- **Definition:** NBA or NHL, quote TIGHT (≤ 4¢ with a bid), in band, mid ≥ 0.80, and raw independent model p − mid ≥ 0.03. The NBA raw p is the normal approximation from the production mean and SD at the latest fetch before 9 AM PT. The NHL raw p is the v3 pmf with `asof` before the game date.
- **In-sample, Dec 3–26** (defined after seeing §2.2, so this is a lead, not a test):
  - NBA: 551 legs (86 games), +1.68 pp vs mid (z 1.24).
  - NHL: 601 legs (107 games), +3.24 pp (z 1.96).
- **Dec 26 alone:** NBA 58 legs −3.16 pp; NHL 46 legs −0.84 pp.
- **Pre-registered forward test.** Run only on slates the holdout policy releases.
  - H0: hit = mid.
  - Promote to a paper single-contract test only if all of these hold on at least 300 fresh legs and 60 games per sport:
    - game-clustered t ≥ 3.0;
    - within date × rung contrast ≥ +2 pp;
    - walk-forward blend ΔBrier ≤ −0.0002 with z ≤ −2.
  - Kill it if the gap is ≤ 0 after 300 legs.
  - NHL is reported with and without the S544-2 cell.
- **Never live:** it does not change `p_anchor`, leg selection or ticket construction without Blaine's sign-off.

---

## 5. Impact on each leg priority

| Priority | What this brief changes |
|---|---|
| **Protected star floors** | Unchanged. Placed `*PROT` YES 85¢+ under-hits in NBA (−2.2 pp, 207 legs) and NFL (−13.0 pp, 29 legs). Keep 96¢+. When the safer rung is at its exposure cap, switch to another player rather than drop to a tighter rung. |
| **Right-tail breakouts** | The independent NBA model's +3/+6¢ bands are +1.6/+2.2 pp vs mid (z ≤ 1). Not enough to select right-tail YES legs, which in any case must be `*PROT` to go live. |
| **Independent extreme tail-total/spread boosters** | Not tested here; the tracker has no NBA, NHL or football game lines. Tail-total NO 85¢+ (S544-1) stays the lead. NCAAB boosters stay out. |
| **Dabble 16-leg accuracy** | Rank by mid in every sport. Blending in the raw model gains less than 0.0005 Brier per leg, about 0.008 summed over 16 legs: invisible in slip outcomes. Slips stay at exactly 16 legs. |
| **Combo multiplier efficiency** | Unchanged from CLA-555/582: at most 6 legs per game; independent legs are credited at the product of asks. |
| **Pre-bet audit** | Replace v1 with stage v2. It adds `unprotected_yes_prop` and `bp87_no_rung_or_price` blocks, `cal_p_ask_anchored`, `model_raw_p` and `raw_minus_mid`. An audit that accepts v1 `kalshi_leg_ok` would pass about two-thirds of non-placeable NBA legs. |
| **Post-mortem** | Do not attribute misses to "model disagreed with the mid" using tracker `c` in NBA/NHL. It mostly measures quote width. Use `raw_minus_mid`. |

---

## 6. Prototype: stage v2 and shadow schema

`CLA-586_scripts/stage_gap_xsport_v2.jq` is a one-line, apostrophe-free jq stage. It was run on 17,742 NBA and NHL legs (Dec 3–26) and the output is in `shadow_gap_xsport_v2_dec03_26_graded.jsonl`. Input fields: `l, se, sd, sp, d, g, a, b, mid, c, qc, y`, optional `k` (rung) and `pr` (raw model side probability).

| Field | Definition |
|---|---|
| `schema`, `rule_version` | `cla586.gap_xsport.v2`, `cla586-v2` |
| `leg`, `sport`, `series`, `side`, `slate`, `game`, `rung` | Pass-through. `rung` is the last ticker field if `k` is missing |
| `ask`, `bid`, `mid`, `quote_class` | Pass-through |
| `model_cal_p` | Tracker `c` (informational only) |
| `model_raw_p` | Independent production probability for the side, or null |
| `leg_type` | `game_line` (series contains GAME, SPREAD or TOTAL), `prot_prop`, or `std_prop` |
| `p_anchor`, `p_source` | The mid when in band, else null / `none` |
| `raw_minus_mid` | `model_raw_p − mid` |
| `cal_minus_ask`, `cal_p_ask_anchored` | `c − ask`; true when \|c − ask\| ≤ 0.015 |
| `shadow_s586_raw_up3` | §4 definition |
| `blocks` | Any of `quote_not_in_band`, `quote_wide`, `ncaab_excluded_live`, `mid_under_85c`, `unprotected_yes_prop`, `prot_yes_under_96c`, `bp87_no_rung_or_price` |
| `kalshi_leg_ok` | `blocks` is empty |
| `dabble_rank_key` | `p_anchor` |

**Golden values:**

- NBA: 2,252 OK of 15,313, hit 91.70% against mid 90.90%. The block counts overlap: unprotected YES 5,432, BP-87 5,198, not in band 5,228, under 85¢ 3,312, wide 521.
- NHL: 1,085 OK of 2,429, hit 90.23% against 89.84%.
- Dec 26: NBA 145 OK (threes NO 88, assists NO 57), NHL 134.

**Ticket-level rules the stage cannot see.** These must be enforced downstream:

- BP-87 rule 2: one ticket per NO leg per slate.
- At most 6 legs per game.
- One entity per ladder per ticket.
- Switch players rather than drop to a tighter rung when the safer rung is capped.
- No duplicate tickets across waves.

Pseudocode for a later production port (not written; production code is off limits):

```
for leg in pool:
    row = stage_v2(leg)
    audit.append(row)                         # immutable pre-bet snapshot
    if not row.kalshi_leg_ok: drop from Kalshi candidates (keep for research)
    p_leg = row.p_anchor                      # mid only; never c, raw, ask, min(model, mid) or 0.945
ticket = select(candidates, rank=p_leg,
                max_legs_per_game=6, max_tickets_per_no_leg=1,
                one_entity_per_ladder=True, capped_rung -> switch player)
shadow_log(row.shadow_s586_raw_up3, row.raw_minus_mid)   # never alters p_leg or selection
```

---

## 7. Multiple-testing ledger

| Pass | Comparisons |
|---|---|
| P1 compliance groups (5 groups × all/A/B + 4 Dec 26) | 19 |
| P2 S555 decomposition | 20 |
| P4 NHL raw model | 31 |
| P5 NHL walk-forward | 10 |
| P6 NHL within-date | 2 |
| P7 NBA raw model | 36 |
| P8 NBA walk-forward | 5 |
| P9 placed legs | 16 |
| P10 stage v2 cells | 6 |
| **Total** | **about 145** (about 243 with CLA-555's 98) |

A Bonferroni bar of 0.05 over 145 tests is |z| ≥ 3.6; over the cumulative 243 it is about 3.8. Cells over 3.6:

- **NBA raw model worse than the mid** (z 3.72), and its +3.2 pp hit gap (z 7.6). These confirm "never price off the model" and the selection trap.
- **Dec 26 v2-allowed NBA NO** (z 3.98). One in-sample slate of 8 games.
- **The 36-leg S555-2 ∩ S555-1 wide cell** (z 3.73). A quote-width artifact.

None is a new edge.

---

## 8. Limitations and traps

- **NBA raw probabilities use a normal approximation with a half-unit continuity correction.** Threes and assists are discrete and skewed, so tail rungs are approximate. A better distribution could raise the blend weight, but CLA-555's NCAAB and the MLB specialist show the price winning against fuller models too.
- **NBA join coverage.** 11,119 of 15,313 legs carry a raw p. Misses are name/team-key mismatches and fetch gaps (14 slates matched). Matched legs may not be a random subset.
- **NHL pmf timing.** Some `gen` timestamps fall after puck drop (for example 03:17 UTC for a Dec 3 slate). I used only rows whose input data date `asof` is before the game date, so no in-game information enters. The pmf may still differ from the version live at the tracker's quote time.
- **NHL tracker legs are points only, almost all NO.** Nothing here covers SOG, goals or game lines.
- **The NHL period-B "mid runs low" cell (27 games)** dominates every NHL comparison after Dec 16.
- **Football placed legs** are selected by the placer and reused across tickets. Unique-leg dedup removes the reuse, not the selection. 5 NFL games is a very small sample.
- **Stage v2 encodes BP-87 constants as read from `preplacement_gate.py:3720-3722` on Dec 28.** Re-grep `BP87_` before reusing the stage.
- **S586-1 was defined after seeing the disagreement bands.** It is a lead, not a test.

---

## 9. Reproduction

Run from the repo root and paste each program inline. Inputs are only the sibling extracts in the README. The README lists every pass, its output file and the golden values. The walk-forward program is printed there in full. The stage body is `stage_gap_xsport_v2.jq`.

---

## 10. Re-dispatch verification (Dec 28, 2026, worker 2)

The queue sent CLA-586 out a second time. I checked this report rather than rewrite it. There are no new inputs: the holdout still seals Dec 27+.

- **BP-87 constants are unchanged.** `preplacement_gate.py:3720-3722` still reads rebounds NO 16+, points NO 35+, ask ≥ 0.92 and model_p ≥ 0.92. Stage v2 is still valid.
- **The golden values reproduce exactly** from `shadow_gap_xsport_v2_dec03_26_graded.jsonl`, whose latest slate is Dec 26:
  - NBA: 2,252 OK of 15,313; hit 91.70% against mid 90.90%; Dec 26: 145.
  - NHL: 1,085 OK of 2,429; hit 90.23% against mid 89.84%; Dec 26: 134.
  - S586-1: NBA 551 legs, +1.68 pp; NHL 601 legs, +3.24 pp.
- **New calibration cut on the stage-v2 OK legs.** The table gives hit against mean mid in percent, and Brier for the mid and for the raw model. The Brier pair uses only legs that have a raw probability.

| Sport | Mid band | n (games) | Hit | Mid | Brier mid (all) | n with raw | Brier raw | Brier mid (same legs) |
|---|---|---|---|---|---|---|---|---|
| NBA | 85–88¢ | 540 (116) | 88.33 | 86.38 | 0.10335 | 408 | 0.10621 | 0.10032 |
| NBA | 88–91¢ | 577 (116) | 89.77 | 89.32 | 0.09172 | 386 | 0.08975 | 0.09486 |
| NBA | 91–94¢ | 585 (116) | 93.33 | 92.30 | 0.06230 | 433 | 0.06646 | 0.06457 |
| NBA | 94¢+ | 550 (116) | 95.27 | 95.50 | 0.04492 | 394 | 0.04568 | 0.04573 |
| NHL | 85–88¢ | 314 (106) | 87.26 | 86.43 | 0.11123 | 314 | 0.11307 | 0.11123 |
| NHL | 88–91¢ | 351 (102) | 90.88 | 89.38 | 0.08225 | 351 | 0.08234 | 0.08225 |
| NHL | 91–94¢ | 322 (98) | 90.68 | 92.19 | 0.08455 | 322 | 0.08526 | 0.08455 |
| NHL | 94¢+ | 98 (55) | 95.92 | 94.65 | 0.03924 | 98 | 0.03965 | 0.03924 |

- In each band the mid is within about 2 pp of the hit rate. The largest gaps are NBA 85–88¢ at +1.95 pp and NHL 91–94¢ at −1.51 pp.
- The raw model has a worse Brier than the mid in 7 of the 8 bands. The exception is NBA 88–91¢, at −0.0051 on 386 legs.
- This is consistent with §2.2: the mid stays the leg probability.
- I added 8 comparisons, bringing the ledger to about 153.

**Verdict unchanged.** Promotions 0, rule changes 0. Stage v2 replaces v1, S555-1 and S555-2 stay retired, and S586-1 is the only pre-registered lead.

---

## 11. Third dispatch (Dec 28, 2026, about 4:40 AM PT, worker 2)

**Why it re-ran.** The runner's outcome regex (`run_claude_parallel.py:17`) contains `\b429\b`. Both earlier closing messages quoted the NHL leg count with a thousands separator. The comma counts as a word boundary, so the count's last three digits matched, and both finished runs were filed as provider lockouts. The report itself was not at fault. This run's closing message gives no counts with that digit string.

**Checks this run** (no new data; the holdout still seals Dec 27+):

- Stage v2 output still reproduces. NBA: 2,252 OK, hit 91.70%. NHL: 1,085 OK, hit 90.23%. Latest slate in the file: Dec 26.
- `preplacement_gate.py:3720-3722` still reads rebounds NO 16+, points NO 35+, ask ≥ 0.92 and model_p ≥ 0.92, and `git diff --stat` shows no local edits to that file. Stage v2 is still valid.
- No new comparisons this run. The ledger stays at about 153.

**Verdict unchanged.**
