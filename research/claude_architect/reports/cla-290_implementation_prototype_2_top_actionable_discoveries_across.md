# CLA-290 — Implementation prototype: "2. Top actionable discoveries across the harvest"

Written 2026-12-27 by Claude Architect (Worker 8). Reference input: `research/discovery/reddit_alpha/catalog.md:56-96` (section 2 of the Reddit alpha catalog, a 35-row index). Validation predecessor: CLA-200 (`cla-200_walk_forward_validation_2_top_actionable_discoveries_across.md`). Prototype files: `research/claude_architect/reports/CLA-290_scripts/`. This is research and shadow only: no bets, no RFQs, no production edits, $0 at risk. No result for a game dated December 27, 2026 or later was opened. The leg panel ends December 26.

## 1. Summary

CLA-200 scored all 35 catalog rows and rejected every one as a leg selector. Three method rules survived: the market anchor is the leg probability, cells picked from a back-test must pass a forward selection audit, and the ask overstates true probability. This prototype turns those rules into code that the parlay builder, the Dabble 16-leg builder and the pre-bet audit can read. It then tests each rule walk-forward on real legs and real placed tickets.

What the prototype computes (`CLA-290_scripts/`, jq stages that ran plus a Python port that did not):

1. **Leg card (Stage A, schema `cla290.leg_shadow.v1`).** For each candidate leg: anchor (the mid when the quote is under 5c wide, otherwise ask − 1c), `p_rank`, `p_fair` (anchor minus a 6c haircut on a `*PROT` YES quote under 96c), the conservative `p_price = min(cal_p, anchor)`, leg class, the S3 flag, the `*PROT` placement series, and scope and live-eligibility flags.
2. **Walk-forward anchor scoring (Stage B).** An as-of ask-band haircut map, scored against the mid, ask − 1c, `cal_p` and `min(cal_p, mid)`.
3. **Selection-audit gate (Stage C).** Any cell, class or flag must pass this before promotion. It reproduces CLA-200's golden values exactly.
4. **Ticket audit (Stage D).** The fair ticket probability is Π `p_fair`. From that come expected misses, the break-even multiplier, value per dollar at the filled price, and `*PROT`, NCAAB and NO-ceiling compliance counts.
5. **16-leg ranker (Stage E).** Exactly 16 legs, at most one per player, at most three per game. A player whose safer rung is capped is skipped entirely, never dropped to a tighter rung.

What the tests found:

| # | Finding | Evidence | Consequence |
|---|---|---|---|
| F1 | **The mid is the leg probability. Nothing in the harvest beats it.** An as-of ask-band haircut map is worse than the mid. Ask − 1c ties the mid. | 7,652 forward legs at 90c+, Dec 10–26. Brier differences against the mid, ×10⁻⁴: as-of map +1.00 (SE 0.39), ask − 1c +0.25 (SE 0.28) | `p_rank` = mid. Where there is no bid, ask − 1c is a valid stand-in |
| F2 | **`min(cal_p, mid)` never beats the mid. In NCAAB it costs.** | On legs selected by ask: NBA −0.15 (0.34), NHL +0.40 (0.17), NCAAB +42.3 (4.4). On legs selected by model (`cal_p` ≥ 0.90): NBA −0.05 (0.17), NCAAB +3.43 (1.59) | Keep `min` only as a logged conservative floor (`p_price`). Use `p_fair` for ticket math |
| F3 | **`*PROT` YES quotes under 96c need the 6c haircut. At 96c+ they are clean.** | 512 unique placed `*PROT` YES legs: ask − 1c is off by −4.3 pp (SE 1.5) and `p_fair` by +1.4 (SE 1.2). 90–96c: 204 legs hit 84.8% against a 92.3c ask. 96c+: 43 of 43 hit | The haircut is built into `p_fair` |
| F4 | **CLA-200's S3 cell, split by protection.** The NBA points/assists YES 90–96c cell is worst on the protected contract | Placed, unique legs: `*PROT` 70 legs, 80.0% against 92.2 (−12.2, SE 2.8, 4 dates). Standard 102 legs, 86.3% against 91.6 (−5.3, SE 3.1) | Already covered by the F3 haircut. S3 stays a shadow flag |
| F5 | **Large tickets are badly priced. The pre-bet audit should show value per dollar.** | 79 December tickets with fill prices: $87.62 staked, fair value $42.44 at Π `p_fair`, $1.89 returned. Tickets of 8 legs or fewer filled at the product of asks (median ratio 0.999, value $0.92 per $1). Tickets of 21–50 legs filled at 1.58× the product of asks ($0.40 per $1) | A $0 shadow warning when value per $1 is below 0.85 (section 8) |
| F6 | **Ticket wins ran below even the fair probability.** | 215 graded tickets: 1 all-legs win against 5.47 expected at Π `p_fair` (5.91 at ask − 1c, 6.93 at the product of asks). Missed legs: 1,174 against 1,199 expected | Leg-level fair values are about right (misses match). The ticket shortfall is consistent with chance plus correlated legs, not with a leg-pricing error |
| F7 | **For a 16-leg slip, rank by the mid, never by edge.** | 15 slates, NBA and NHL Kalshi legs at 80c+ with tight quotes. By mid: 230 of 240 hit, 7 perfect slips. By `cal_p`: 229, 5 perfect. By `cal_p − mid`: 208, 1 perfect | Stage E sorts on `p_rank` |
| F8 | **The pre-bet audit must count unprotected YES props.** Before Dec 21 every placed YES player prop was unprotected. Dec 21–25 still had 245 of 1,476 ticket-leg rows unprotected | Placed ledger, Dec 1–25 | Stage D counts `prot_violations`. The standing order makes any nonzero count a hard audit failure |

Nothing here selects new legs. The prototype prices, ranks and audits legs with the market anchor, and blocks promotions that fail the selection audit. Every item stays at a $0 shadow until Blaine reviews it (section 9).

## 2. Scope, data and tooling

**Sports.** NBA, NHL and NCAAB carry the real-leg tests: those are the only sports with thousands of priced, settled 90c+ legs on disk (CLA-103, CLA-200 §8). NFL and MLB legs appear in the placed ledger (for example 108 `KXNFLRECYDS` ticket-leg rows) and go through the Stage D audit. NCAAF has almost none. NCAAB legs are scored for research but flagged `live_ok = false` (no CBB legs on live tickets). Soccer, tennis, UFC and the catalog's Bitcoin row are out of scope. Stage A sets `scope_ok = false` for any sport outside the six.

**Inputs (all read-only, none of them a database).**

| Input | Rows | Dates | Used for |
|---|---|---|---|
| `CLA-188_scripts/dv_rows.jsonl` | 22,573 graded Kalshi legs asked at 80c+ | Dec 3–26 (22 dates) | Stages A, B, C, E. Fields: last pre-game ask, bid, mid, width, production `cal_p`, result |
| `research/loss_autopsy/legs_all.jsonl` | 8,440 ticket-leg rows, 224 placed tickets (4,626 unique settled legs with an ask) | Dec 1–25 | Stage D |
| `data/real_kalshi_combos.jsonl` (fill rows) | 79 December tickets with `fill_yes_price`, `contracts`, `stake_allin` that join to the ledger | Dec 1–25 | Stage D value per dollar |

**Walk-forward rules.** Stage B learns its haircut from dates before the test date only (burn-in of 7 dates, then 15 test dates, Dec 10–26). Stages A, D and E fit nothing: they apply fixed rules (mid, ask − 1c, the 6c `*PROT` haircut fixed by CLA-269 and CLA-283 before these data were read here), so every row they score is out of sample for those rules. Standard errors are clustered by slate date. "Tight" means a quote under 5c wide (CLA-125).

**Tooling.** This runner refused `python3`, so every number in this report comes from single-line `jq` programs. Each program is saved as a `.jq` file in `CLA-290_scripts/`. The Python port, `cla290_harvest_rules.py`, and its unit tests were written against the jq outputs and fixtures and **have not been executed**. The first thing to run once Python is allowed is in section 7.3.

## 3. Prototype design

### 3.1 Stage A — leg card (`stage_a_leg_shadow.jq`, `leg_shadow()` in Python)

One output row per candidate leg. Exact definitions:

```
tight          = width_c < 5 and bid != null
anchor         = mid               if tight
               = ask − 0.01        if not tight and ask != null      # anchor_src "ask_minus_1c"
               = null              otherwise                          # anchor_src "none"
prop           = series does not contain TOTAL, SPREAD or GAME
prot           = series contains PROT
leg_class      = prot_floor  (prop and yes)
               | no_ceiling  (prop and no)
               | tail_total  (series contains TOTAL)
               | alt_spread  (series contains SPREAD)
               | game_line   (otherwise)
prot_hc        = 0.06 if prot and side == yes and anchor < 0.96 else 0
p_rank         = anchor                                               # ranking key
p_fair         = anchor − prot_hc                                     # leg probability for ticket math
p_price        = min(cal_p or anchor, anchor) − prot_hc               # conservative floor, logged only (F2)
ask_haircut_pp = round((ask − mid) × 1000) / 10                       # tight quotes only
band           = "80"|"85"|"90"|"92"|"94"|"96"|"98" on round(ask × 100)
s3_cell        = nba and yes and series in {PTS, AST, PTSPROT, ASTPROT} and 0.90 ≤ ask < 0.96 and tight
placement_series = series + "PROT" for a standard YES player prop, else series
scope_ok       = sport in {nba, nfl, nhl, ncaab, ncaaf, mlb}
live_ok        = sport in {nba, nfl, nhl, ncaaf, mlb} and not (prop and side == no)
stake_usd      = 0, acted_on = false
```

`live_ok` is false for NCAAB (the live exclusion) and for player NO legs (the runbook's "no player NO ceiling traps"). Stage A still computes their features, because the post-mortem and the 16-leg research replay read them.

Golden counts on `dv_rows.jsonl`: 22,573 rows, 20,226 tight. Classes: alt_spread 4,962, game_line 240, no_ceiling 8,483, prot_floor 3,375, tail_total 5,513. S3 cell: 431 (403 to Dec 25 plus 28 on Dec 26, matching CLA-200). Mean `ask_haircut_pp` at 90c+: 1.037 on 10,869 legs (CLA-200: 1.04).

### 3.2 Stage B — walk-forward anchor scoring (`stage_b_wf_haircut.jq`, `stage_b2_score_anchors.jq`, `stage_b3_cal_selected.jq`)

```
for each test date t (8th tracked date onward):
    E      = tight legs dated before t
    h[b]   = mean(ask − y) over E in ask band b        # used when n[b] ≥ 100
    h0     = mean(ask − y) over E                      # fallback
    for each tight leg on t:  p_wf = ask − h[band] (or ask − h0)
score p ∈ {ask, ask − 0.01, p_wf, mid, cal_p, min(cal_p, mid)}: n, hit, mean p, bias (hit − p), Brier
paired: Brier(p) − Brier(mid) per leg, mean ×10⁻⁴, SE clustered by date
```

### 3.3 Stage C — selection-audit gate (`stage_c_selection_audit.jq`, `selection_audit()`)

This is CLA-200 §6.2, executable. Cells are series × side × ask band (80/85/90/95). For each test date, cells with 100+ earlier legs are ranked by earlier hit − ask. The best three and worst three are then scored on the test date. A proposal passes only if its picked legs beat all legs by at least 1.5 points forward, with z ≥ 2, and are positive on at least 60% of dates.

### 3.4 Stage D — ticket audit (`stage_d_ticket_audit.jq`, `stage_d2_ticket_value.jq`, `ticket_audit()`)

```
p_ticket_asks      = Π ask
p_ticket_fair      = Π p_fair                     # independence assumed; see 4.6
breakeven_mult     = 1 / p_ticket_fair
value_per_usd      = p_ticket_fair × contracts / stake_allin     # $ of fair value per $1 paid, fee included
price_over_asks    = fill_yes_price / p_ticket_asks
expected_misses    = Σ (1 − p_fair)
prot_violations    = YES player-prop legs whose series lacks PROT
ncaab_legs, no_ceiling_legs, out_of_scope_legs = counts
```

### 3.5 Stage E — 16-leg ranker (`stage_e_dabble16.jq`, `dabble16()`)

```
candidates = live-sport props with tight quotes, anchor ≥ 0.80
sort by p_rank descending
greedy: skip a player already used; skip a player whose safer rung is at its exposure cap
        (the whole player, never a tighter rung); skip a game with 3 legs already
stop at 16; if fewer than 16 → no slip (raise), never 15 or 17
```

The replay in 4.7 uses Kalshi legs, because no Dabble board after Nov 14 is on disk with Dabble lines. The ranker is line-agnostic: it needs `p_rank`, a player key and a game key.

## 4. Results

### 4.1 F1: the anchor is the mid (Stage B)

Forward legs, Dec 10–26, tight quotes, asked at 90c+ (7,652 legs):

| Probability used | Mean p | Hit − p (pp) | Brier | Brier − mid (×10⁻⁴, SE) |
|---|---|---|---|---|
| Ask | 94.2 | −0.6 | 0.0596 | — |
| Ask − 1c | 93.2 | +0.4 | 0.0596 | +0.25 (0.28) |
| As-of band haircut (`p_wf`) | 93.1 | +0.4 | 0.0597 | +1.00 (0.39) |
| **Mid** | **93.2** | **+0.4** | **0.0596** | 0 |
| `cal_p` | 92.3 | +1.3 | 0.0618 | — |
| `min(cal_p, mid)` | 91.4 | +2.1 | 0.0616 | +20.21 (4.49) |

Hit rate 93.6%. All forward legs at 80c+ (14,299) give the same ordering: map +0.74 (0.28), ask − 1c +0.10 (0.24), min +14.56 (4.35).

By subset at 90c+ (Brier − mid, ×10⁻⁴):

| Subset | Legs | Hit | Mid | As-of map | Ask − 1c | min(cal, mid) |
|---|---|---|---|---|---|---|
| NBA | 3,600 | 92.8 | 92.5 | −0.21 (0.78) | +0.02 (0.46) | −0.15 (0.34) |
| NHL | 388 | 94.6 | 91.7 | +2.58 (2.66) | +0.71 (0.84) | +0.40 (0.17) |
| NCAAB | 3,664 | 94.2 | 94.0 | +2.03 (0.57) | +0.42 (0.46) | +42.31 (4.43) |
| Player YES floors | 1,003 | 91.6 | 91.6 | −1.85 (2.11) | −0.90 (1.06) | +0.34 (0.51) |
| Player NO ceilings | 2,985 | 93.4 | 92.7 | +0.70 (1.23) | +0.42 (0.46) | −0.24 (0.32) |
| Game lines (all NCAAB, so identical to the NCAAB row) | 3,664 | 94.2 | 94.0 | +2.03 (0.57) | +0.42 (0.46) | +42.31 (4.43) |
| Dec 26 only (holdout date) | 398 | 94.5 | 92.4 | −1.48 | −0.76 | +0.25 |

What this means:

- Learning an ask-to-truth map from our own history does worse than the mid. It is z 2.6 worse overall at 90c+ and z 3.6 worse on NCAAB. The mid already contains the information, and the map adds estimation noise. Rejected.
- Ask − 1c is statistically the same as the mid everywhere (largest gap +0.71, SE 0.84). It is the right anchor for placed-ledger rows and RFQ legs that carry an ask but no bid, which confirms CLA-283's convention on a walk-forward panel.
- NHL legs at 90c+ hit 2.9 points above the mid (388 legs). One date (Dec 26: 93 of 94 hit, CLA-200 §4.6) carries much of that. It is shown, not acted on.

### 4.2 F2: `min(cal_p, mid)` on legs the model selects

The builder can select by model rather than by ask, so Stage B was re-run on legs with `cal_p` ≥ 0.90 (6,589 forward legs):

| Sport | Legs | Hit | Mid | `cal_p` | min | Brier: min − mid (×10⁻⁴) |
|---|---|---|---|---|---|---|
| All | 6,589 | 93.4 | 93.0 | 94.2 | 92.6 | +1.59 (0.79) |
| NBA | 3,117 | 93.3 | 93.0 | 93.5 | 93.0 | −0.05 (0.17) |
| NCAAB | 3,067 | 93.4 | 93.1 | 95.1 | 92.3 | +3.43 (1.59) |
| NHL | 405 | 94.1 | 91.5 | 92.7 | 91.5 | +0.23 (0.09) |
| `cal_p` − mid > 5 pp | 724 | 86.9 | 87.3 | 95.7 | 87.3 | 0.00 |

The min rule protects against the model's NCAAB over-statement: where the model sits more than 5 points above the mid, it claims 95.7% and the legs hit 86.9%. But it does that no better than the mid alone, which already says 87.3%. In NBA the two tie. Selected by ask, NCAAB `cal_p` runs 2.6 points *below* the hit rate, so the min puts those legs 3.8 points under their hit rate, against 0.2 for the mid. **The min rule never beats the mid and sometimes costs. The prototype uses `p_fair` (anchor-based) for ticket math and logs `p_price` (the min form) only as a conservative floor.** This agrees with CLA-261 and CLA-265 and corrects CLA-200's "price at min(model, mid)" wording. CLA-200's own table shows min and mid within 0.0002 Brier, so that wording rested on a tie.

### 4.3 Selection-audit gate parity (Stage C)

The gate reproduces CLA-200's golden values exactly. There were 15 folds. The best three cells were +4.4 before selection and −0.8 forward (SE 1.9, 669 legs). The worst three were −5.5 before and +0.9 forward (SE 0.8, 788 legs). All legs ran −0.8 (SE 0.2, 14,299 legs). A three-cell rule therefore fails the gate (difference 0.0 against a +1.5 bar). The gate is the promotion check for every item in section 9.

### 4.4 F3: placed-leg calibration by class (Stage D, unique legs)

The placed ledger repeats a leg once per ticket. These figures count each settled leg once (4,626 unique legs, Dec 1–25):

| Class | Legs | Dates | Hit | Ask | Hit − (ask − 1c) | Hit − `p_fair` | Brier at ask − 1c | Brier at `p_fair` |
|---|---|---|---|---|---|---|---|---|
| `*PROT` YES | 512 | 4 | 83.0 | 88.3 | −4.3 (1.5) | **+1.4 (1.2)** | 0.1368 | **0.1348** |
| Standard YES prop | 808 | 15 | 84.2 | 84.2 | +1.0 (1.0) | +1.0 (1.0) | 0.1262 | 0.1262 |
| Player NO ceiling | 2,344 | 14 | 88.5 | 88.0 | +1.5 (0.6) | +1.5 (0.6) | 0.0971 | 0.0971 |
| Game YES | 398 | 12 | 80.4 | 83.7 | −2.3 (4.0) | −2.3 (4.0) | 0.1522 | 0.1522 |
| Game NO | 564 | 12 | 86.7 | 86.9 | +0.8 (1.5) | +0.8 (1.5) | 0.1084 | 0.1084 |

`*PROT` YES by ask band (unique legs; hit − ask, SE by date): 90–96c 204 legs, 84.8% against 92.3 (−7.5, SE 0.4); 96c+ 43 legs, 100% against 97.4 (+2.6); under 90c 265 legs, 78.9% against 83.7 (−4.9, SE 2.5).

- The 6c haircut turns a −4.3 point overstatement into +1.4. It is the one correction in this report that changes a leg probability, and it was fixed by earlier briefs, not fitted here. Protected quotes come from 4 slate dates (Dec 21–25), so the SE by date understates the uncertainty. CLA-277 noted the same limit.
- `*PROT` at 96c+ is clean (43 of 43). That supports CLA-210's and CLA-283's 96c line for protected floors.
- Standard contracts need no haircut: the YES props and NO ceilings sit within 1.5 points of ask − 1c.

### 4.5 F4: CLA-200's S3 cell by protection

CLA-200 owed this split: the panel it used had no `*PROT` flag. Placed unique legs, NBA points and assists YES, asked 0.90–0.96:

| Contract | Legs | Dates | Hit | Ask | Hit − ask (SE by date) |
|---|---|---|---|---|---|
| `*PROT` (`KXNBAPTSPROT`, `KXNBAASTPROT`) | 70 | 4 | 80.0 | 92.2 | −12.2 (2.8) |
| Standard (`KXNBAPTS`, `KXNBAAST`) | 102 | 11 | 86.3 | 91.6 | −5.3 (3.1) |
| Tracked panel, standard, Dec 3–26 (CLA-200) | 431 | 22 | — | — | −3.1 to Dec 25; +0.4 on Dec 26 (28 legs) |

The two contracts have the same sign. Within `*PROT` YES 90–96c, points and assists are about 5 points worse than the class (−12.2 against −7.5), on 70 legs. The 6c haircut prices the class. A points/assists-specific extra cut would be cell picking, the thing Stage C rejects, so S3 stays a $0 flag under CLA-096's 600-leg forward rule. The forward count starts Dec 27 and was not read.

### 4.6 F5 and F6: ticket-level audit and multiplier efficiency (Stage D)

**Expected against observed, 215 graded tickets** (all legs settled hit or miss with an ask; void legs dropped):

| Legs per ticket | Tickets | All-legs wins | Expected at Π ask | At Π (ask − 1c) | At Π `p_fair` | Missed legs | Expected misses at `p_fair` |
|---|---|---|---|---|---|---|---|
| 8 or fewer | 7 | 1 | 3.51 | 3.30 | 3.23 | 7 | 7.3 |
| 9–20 | 43 | 0 | 1.87 | 1.57 | 1.36 | 156 | 170.7 |
| 21–50 | 119 | 0 | 1.46 | 0.99 | 0.85 | 671 | 663.0 |
| Over 50 | 46 | 0 | 0.10 | 0.05 | 0.04 | 340 | 358.1 |
| **All** | **215** | **1** | **6.93** | **5.91** | **5.47** | **1,174** | **1,199.0** |

- Missed legs match `p_fair` to within 2% (1,174 against 1,199), and ask − 1c alone (1,133) is too optimistic. The leg probabilities are right on average.
- One win against 5.47 expected has a Poisson chance of about 2.7% (0.8% at the product of asks). Tickets share legs and same-game legs are correlated, which widens the true spread. So this is a warning, not a rejection of the leg prices. Most of the expected wins sit in the seven small tickets (3.23 of 5.47).
- The ledger's `ticket_won` flag is true on 4 tickets, 3 of which have a missed leg (cash-outs or protection payouts; see the CLA-098 ledger trap). Stage D grades a win as all legs hit.

**Value per dollar at the filled price.** 79 of these tickets join to a December fill row with `fill_yes_price`, `contracts` and `stake_allin`:

| Legs per ticket | Tickets | Staked | Fair value (Π `p_fair` × contracts) | Value at product of asks | Returned | Median all-in multiplier | Median fill price ÷ product of asks | Median value per $1 |
|---|---|---|---|---|---|---|---|---|
| 8 or fewer | 6 | $6.19 | $5.43 | $5.82 | $1.89 | 1.9× | 0.999 | $0.92 |
| 9–20 | 23 | $24.25 | $14.88 | $18.29 | $0.00 | 100.6× | 1.398 | $0.56 |
| 21–50 | 45 | $50.73 | $20.63 | $30.36 | $0.00 | 106.3× | 1.580 | $0.40 |
| Over 50 | 5 | $6.46 | $1.51 | $3.03 | $0.00 | 333.8× | 2.083 | $0.25 |
| **All** | **79** | **$87.62** | **$42.44** | **$57.49** | **$1.89** | 100.6× | 1.503 | $0.45 |

- Small tickets fill at the product of asks. Above about 8 legs the RFQ price is 1.4× to 2.1× the product of asks, so even with fair legs a $1 ticket carries only $0.25 to $0.56 of fair value. CLA-311 found the same break (under 25× multipliers fill at the product of asks).
- On these 79 tickets the pricing gap ($57.49 at asks against $42.44 fair) is $15.05, or 17% of stake. That comes from the ask spread plus the `*PROT` haircut. The RFQ markup on top costs $87.62 − $57.49 = $30.13, or 34% of stake. Leg selection cannot recover either.
- In dollars: a $1 ticket of 21–50 legs at the median fill is worth $0.40. Six $1 tickets of 8 legs or fewer are worth about $0.92 each.

The prototype therefore puts `value_per_usd` and `breakeven_mult` on every ticket in the pre-bet audit and flags a ticket below $0.85 per $1 (section 8). That is a $0 shadow warning. It does not block anything and does not change how legs are chosen.

### 4.7 F7: 16-leg ranking key (Stage E)

The replay uses 15 slates where all three keys could fill 16 legs: NBA and NHL props with tight quotes, ask 80c+, one leg per player, at most three per game. The key is fixed in advance and nothing is fitted.

| Ranking key | Legs | Hits | Expected at mid | Slips 16 of 16 | Slips 15+ | Brier at mid |
|---|---|---|---|---|---|---|
| **Mid (`p_rank`)** | 240 | **230** | 231.8 | **7** | 13 | 0.0401 |
| `cal_p` | 240 | 229 | 231.5 | 5 | 14 | 0.0437 |
| Edge (`cal_p` − mid) | 240 | 208 | 198.8 | 1 | 6 | 0.1163 |

Ranking by the mid is at least as good as ranking by the model, and ranking by edge loses 22 legs per 240 (about 1.5 legs per slip). That agrees with CLA-204 ("rank by mid, not edge") and CLA-283 (211 of 219 by card probability). For Dabble, where the line can differ from Kalshi's, the ranker needs a Kalshi twin's mid for each Dabble leg; legs without a twin rank below all twinned legs. Slips stay exactly 16 legs, and on NHL slates the slip is finalized after the 2:30 PM PT goalie and injury reports.

### 4.8 F8: `*PROT` compliance on placed tickets

Placed YES player-prop ticket-leg rows by ten-day block:

| Block | YES player-prop rows | Without `*PROT` |
|---|---|---|
| Dec 1–10 | 528 | 528 |
| Dec 11–20 | 356 | 356 |
| Dec 21–25 | 1,476 | 245 |

The first `*PROT` leg in the ledger is on Dec 21. The order that every YES player prop be `*PROT` postdates most of these tickets, so this is not a finding against past placement. It shows the audit needs the check: Stage D's `prot_violations` must be 0 for a ticket to pass, and Stage A writes the correct `placement_series` for every standard YES prop.

## 5. What this means for each priority

| Priority | Prototype field or rule | Evidence | Status |
|---|---|---|---|
| Protected star floors (`*PROT` YES) | `p_fair` with the 6c haircut under 96c; `placement_series`; `prot_violations` | F3: −4.3 → +1.4 with the haircut; 96c+ 43 of 43 | Shadow. Protected Picks on every ticket and `*PROT` on every YES player prop are unchanged |
| Right-tail breakouts / NO ceilings | `leg_class = no_ceiling`, `live_ok = false` | F1: NO ceilings sit at the mid (+0.42 for ask − 1c, SE 0.46). Placed NO ceilings +1.5 (0.6) | No change. When a safer rung is capped, Stage E skips the player |
| Extreme tail-total and spread boosters | `leg_class = tail_total / alt_spread`, scored by the same anchor | Game legs at 90c+ (NCAAB) sit at the mid; CLA-200: crew-chief signal null over four seasons | No selector. The NBA crew-pace veto (`tail_total_boosters.py:52`, applied at `:1021`; 1,281 lines as read at 1:52 PM PT) stays an owner review item, as in CLA-200 |
| Dabble 16-leg accuracy | `dabble16()` ranks by `p_rank`, exactly 16, one per player, three per game | F7: 230 of 240 by mid against 208 by edge | Shadow ranker |
| Combo multiplier efficiency | `value_per_usd`, `breakeven_mult`, `price_over_asks` | F5: $0.92 per $1 at 8 legs or fewer; $0.40 at 21–50 legs | Shadow warning at under $0.85 |
| Pre-bet and post-mortem auditing | Stage C gate; Stage D expected misses and compliance counts | F6: misses match fair values; F8: compliance counter; Stage C parity | Gate required for every promotion |

## 6. Shadow-output schemas

All rows are JSON Lines and carry `stake_usd: 0.0` and `acted_on: false`. Proposed paths (nothing writes them today): `research/claude_architect/reports/CLA-290_scripts/shadow/legs_YYYY-MM-DD.jsonl`, `tickets_YYYY-MM-DD.jsonl`, `slips_YYYY-MM-DD.jsonl`.

### 6.1 `cla290.leg_shadow.v1` (Stage A; one row per candidate leg per pre-bet pass)

| Field | Type | Meaning |
|---|---|---|
| `schema` | string | `cla290.leg_shadow.v1` |
| `leg` | string | `TICKER:side` |
| `date`, `sport`, `series`, `side`, `game` | string | Identity. `game` is the Kalshi game segment |
| `ask`, `bid`, `mid`, `width_c` | number | Last pre-game quote. `width_c` is in cents |
| `cal_p` | number or null | Production calibrated probability |
| `y` | 0/1 or null | Result. Null until the post-mortem pass fills it |
| `tight` | bool | Width under 5c with a bid |
| `prop`, `prot` | bool | Player prop; series contains PROT |
| `leg_class` | string | `prot_floor`, `no_ceiling`, `tail_total`, `alt_spread`, `game_line` |
| `anchor`, `anchor_src` | number, string | Mid, or ask − 1c, or null; `mid` / `ask_minus_1c` / `none` |
| `p_rank` | number | Ranking key (= anchor) |
| `p_price` | number | Conservative `min(cal_p, anchor)` minus the `*PROT` haircut. Logged only |
| `p_fair` | number | Anchor minus the `*PROT` haircut. Leg probability for ticket math |
| `ask_haircut_pp` | number or null | `ask − mid` in points (tight only) |
| `band` | string | Ask band |
| `s3_cell` | bool | CLA-096 S3 flag |
| `placement_series` | string | Series to place on (`…PROT` for standard YES props) |
| `scope_ok`, `live_ok` | bool | Core six sports; eligible for a live ticket (not NCAAB, not a player NO) |
| `stake_usd`, `acted_on` | number, bool | 0.0, false |

### 6.2 `cla290.ticket_audit.v1` (Stage D; one row per built or placed ticket)

| Field | Type | Meaning |
|---|---|---|
| `schema`, `ticket_id`, `slate_date`, `label` | string | Identity |
| `n_legs`, `n_graded` | int | Legs; legs settled hit or miss |
| `p_ticket_asks`, `p_ticket_fair` | number | Π ask; Π `p_fair` |
| `breakeven_mult` | number | 1 / `p_ticket_fair` |
| `posted_mult`, `allin_mult` | number or null | From the quote or fill |
| `fill_yes_price`, `contracts`, `stake_usd_real` | number or null | From the fill row |
| `price_over_asks` | number or null | `fill_yes_price / p_ticket_asks` |
| `value_per_usd` | number or null | `p_ticket_fair × contracts / stake` |
| `expected_misses` | number | Σ (1 − `p_fair`) |
| `prot_violations` | int | YES player props without PROT. Must be 0 |
| `ncaab_legs`, `no_ceiling_legs`, `out_of_scope_legs` | int | Must be 0 on a live ticket |
| `warn_value` | bool | `value_per_usd` < 0.85 |
| `audit_pass` | bool | All counts 0 (a value warning does not fail the audit) |
| `n_missed`, `won_all_legs` | int, bool | Post-mortem fill |
| `stake_usd`, `acted_on` | number, bool | 0.0, false |

### 6.3 `cla290.slip16.v1` (Stage E; one row per slip)

| Field | Type | Meaning |
|---|---|---|
| `schema`, `slate_date`, `key` | string | `key` = `p_rank` |
| `legs` | array of 16 `leg` ids | Exactly 16. A slate with fewer candidates writes no slip and logs `short_pool` |
| `players`, `games` | arrays | One per player; at most three per game |
| `skipped_capped_players` | array | Players skipped because their safer rung was at cap |
| `expected_hits` | number | Σ `p_rank` |
| `p_all16` | number | Π `p_rank` (independence) |
| `nhl_wait_ok` | bool | False before 2:30 PM PT on a slate with NHL legs |
| `stake_usd`, `acted_on` | number, bool | 0.0, false. Blaine places Dabble slips himself |

## 7. Prototype code and tests

### 7.1 Files

The prototype is `CLA-290_scripts/cla290_harvest_rules.py`, standard library only. Its functions mirror the jq stages:

```python
leg_shadow(row) -> dict                      # Stage A; same fields and rounding as stage_a_leg_shadow.jq
asof_haircut_map(rows, burn_in=7, min_n=100) # Stage B; yields rows with p_wf from earlier dates only
score(rows, pcol) / paired_brier_diff(rows, p, q)   # Stage B scoring, date-clustered SE
selection_audit(rows, top_k=3, min_n=100, burn_in=7) # Stage C gate
ticket_audit(legs, fill=None) -> dict        # Stage D, schema cla290.ticket_audit.v1
dabble16(cands, key="p_rank", per_game=3, caps=None) -> list   # Stage E; exactly 16 or ValueError
shadow_record(...)                           # writes stake_usd 0.0, acted_on False
```

CLI: `python3 cla290_harvest_rules.py --legs in.jsonl --out out.jsonl` and `--selftest`.

### 7.2 Unit-test examples (`test_cla290_harvest_rules.py`)

| Test | Input | Expected |
|---|---|---|
| Stage A parity | `fixtures_in.jsonl` (real `dv_rows` rows covering every series and side, plus synthetic rows) | Equal to `fixtures_expected.jsonl`, which was produced by running `stage_a_leg_shadow.jq` (1e-9 on numbers) |
| `*PROT` haircut applies | `KXNBAPTSPROT` yes, bid 0.92, ask 0.93, width 1 | anchor 0.925, `p_fair` 0.865 |
| `*PROT` at 96c+ | `KXNBAREBPROT` yes at 0.97 | no haircut |
| Ask only | bid null, ask 0.91 | anchor 0.90, `anchor_src` `ask_minus_1c` |
| Out of scope | sport `soccer` | `scope_ok` false, `live_ok` false |
| Live exclusions | NCAAB spread; NBA points NO | `live_ok` false |
| Placement series | `KXNBAREB` yes | `KXNBAREBPROT` |
| Selection gate | Synthetic cells with a known forward answer | Gate returns the hand-computed pooled values |
| Ticket audit | 3 ask-only legs: `*PROT` yes 0.93, standard yes 0.95, NO ceiling 0.90, with a fill | Π `p_fair` = 0.86 × 0.94 × 0.89 = 0.719476; `breakeven_mult` 1.38990; `value_per_usd` 0.97888; `prot_violations` 1 (the standard YES prop); `no_ceiling_legs` 1; `audit_pass` false. `ticket_audit` must not read `p_price` |
| 16-leg ranker | 21 candidates: one player on two rungs, one game with 4 | The 16 picks in `fixtures_dabble.json`: one per player, at most three per game |
| Capped player | Safer rung capped | Player skipped entirely, no tighter rung |
| Short pool | 15 candidates | `ValueError` |

### 7.3 First run once Python is allowed

From `CLA-290_scripts/`:

```
python3 -m unittest test_cla290_harvest_rules -v
python3 cla290_harvest_rules.py --selftest
python3 cla290_harvest_rules.py --legs ../CLA-188_scripts/dv_rows.jsonl --out /tmp/cla290_legs.jsonl
```

The last command must reproduce the Stage A golden counts in 3.1. The README in the folder lists every stage's golden values.

## 8. Thresholds (fixed now)

| Item | Threshold | Basis |
|---|---|---|
| Tight quote | width < 5c with a bid | CLA-125 |
| Ask-only anchor | ask − 0.01 | F1: ties the mid (+0.25 ×10⁻⁴, SE 0.28) |
| `*PROT` haircut | 6c when a `*PROT` YES anchor is under 0.96 | CLA-269/CLA-283; F3 |
| Protected floor for slot use | `*PROT` YES anchor ≥ 0.96, or `p_fair` ≥ Blaine's floor after the haircut | F3: 43 of 43 at 96c+ |
| Value warning | `value_per_usd` < 0.85 | F5: 8 legs or fewer sit at 0.92; every larger size class is at or below 0.56 |
| 16-leg slip | exactly 16, one per player, ≤ 3 per game, rank by `p_rank` | F7 |
| Promotion gate | Stage C: +1.5 pp, z ≥ 2, positive on ≥ 60% of dates | CLA-200 §6.2 |

## 9. Promotion criteria

Nothing here goes into live parlays, Dabble slips or live model code until Blaine has seen it and said yes. Every version tested is to be counted in the multiple-testing ledger; this brief tested 6 anchor variants (Stage B), 1 gate replay (Stage C), 3 ticket pricings (Stage D) and 3 ranking keys (Stage E). The holdout is every slate from Dec 27 on, which no stage has read.

| Item | Shadow evidence required | Pass | Otherwise |
|---|---|---|---|
| `p_fair` as the leg probability in ticket math | 1,000 forward `*PROT` YES legs and 3,000 other legs from Dec 27, 20+ dates | Hit − `p_fair` within ±1.5 pp per class (`*PROT` YES, standard YES, NO, game), date-clustered; Brier no worse than the mid by more than 0.5 ×10⁻⁴; forward t-stat ≥ 3.0 on the `*PROT` haircut (hit − (ask − 1c) negative) | Re-fit the haircut on the forward window only, then re-test |
| `*PROT` 96c slot line | 200 forward `*PROT` YES legs at 96c+ | Hit ≥ 96% and not below the ask by more than 1 pp | Raise the line to 97c |
| Value-per-dollar warning in the pre-bet audit | 60 forward tickets with fills | Warned tickets return less per $1 than unwarned ones, and the fair-value estimate is within 20% of realized value on 8-leg-or-smaller tickets | Keep as a display field only |
| Expected-miss audit | 100 forward tickets | Observed misses within ±5% of Σ (1 − `p_fair`) | Investigate leg pricing by class |
| `dabble16` ranker | 20 forward slates with a Kalshi twin on every leg | Mean hits by `p_rank` ≥ by the current builder; paired t-stat ≥ 3.0 for any claimed gain | Keep the current builder |
| Any cell, class, flag or threshold proposed from a back-test | Stage C gate | +1.5 pp, z ≥ 2, ≥ 60% of dates, then forward t ≥ 3.0 | Not promoted |

A promoted item starts as a $0 shadow for two weeks. After Blaine approves it, it carries at most $1 of exposure per ticket for two more weeks, and it is demoted if its 14-day hit − `p_fair` falls below −2 pp with z ≤ −2.

## 10. Standing rules

- **Six core sports only.** Soccer, tennis, UFC and Bitcoin rows from the catalog are not used. Stage A marks anything else `scope_ok = false`.
- **Protected Picks and `*PROT`.** Every Kalshi parlay keeps Protected Picks enabled. Every YES player prop is placed on its `*PROT` series (`placement_series`), and Stage D fails any ticket with a nonzero `prot_violations`.
- **No CBB legs on live tickets.** NCAAB is scored for research and has `live_ok = false`.
- **No player NO ceiling traps.** Player NO legs are scored and have `live_ok = false`. If a safer ceiling rung is at its exposure cap, the ranker moves to a different player rather than a tighter rung.
- **Dabble.** Exactly 16 legs. Blaine places slips himself. NHL slates wait for the 2:30 PM PT goalie and injury reports.
- **Hit probability first.** Every verdict above is on hit rate, calibration and Brier. Value per dollar is an audit display, not a leg selector.
- **Dollars.** All stakes are in dollars, and all shadow stakes are $0.

## 11. Limits and items not verified

- **Python did not run.** `cla290_harvest_rules.py` and its tests are unexecuted. The jq stages produced every number. Parity is designed in (the fixtures come from the jq), but it has not been checked by execution.
- **Sports coverage.** Real-leg tests cover NBA, NHL and NCAAB, Dec 3–26. NFL and MLB appear only in the ticket audit, and NCAAF has almost no legs. NHL rests on 388 to 405 legs at 90c+.
- **`*PROT` evidence covers four slates** (Dec 21–25). Date-clustered SEs on four clusters are optimistic.
- **Ticket independence.** Π `p_fair` assumes independent legs. Same-game legs are positively correlated, which raises the true joint probability on a ticket and widens the spread of wins. The 2.7% figure for one win against 5.47 expected is a Poisson approximation that ignores both effects and the legs shared across tickets.
- **Fill join.** Only 79 of 224 tickets join to a December fill row with price fields (key `mve`). Value per dollar rests on those 79, and the "8 or fewer" class is 6 tickets.
- **Fee.** `stake_allin` includes Kalshi's fee as recorded. No fee formula was assumed.
- **Dabble replay uses Kalshi legs and lines.** The ranker's gain on real Dabble lines is not measured (no Dabble board after Nov 14 on disk).
- **The placed ledger's ask is the leg's ask at placement**, not a pre-game close. For `*PROT` legs it is the protected contract's own ask.
- **Live code** line numbers in section 5 were read at 1:52 PM PT on Dec 27. Other agents edit those files.
- **`p_fair` equals the mid on the tracked panel.** `dv_rows.jsonl` has no `*PROT` series, so the haircut never fires there: mean `p_fair` on tight 90c+ rows is 0.93138 (mid 0.93138, hit 0.93367, `p_price` 0.91284). The haircut is exercised only by the placed ledger (4.4) and the fixtures.
- **Three Stage A defects to fix before promotion.** The fork that wrote the port found these by desk-check. None changes a number in this report.
  1. In jq, `null < 5` is true, so a quote with a bid and no width counts as tight. No `dv_rows` row has a null width. The port copies this for parity; a production version must require a width.
  2. Wide quotes (5c or more) get anchor ask − 1c. That anchor was validated on tight quotes only (4.1), and CLA-125 says wide quotes overstate hit rates. The promoted version should set `anchor = null` for wide quotes, which also removes them from ranking.
  3. The jq sport check (`[.sp] | inside([...])`) is a substring test. A code such as `nb` would pass. The port uses exact membership, so the two differ only on non-standard sport codes.

## 12. Files and reproduction

All in `research/claude_architect/reports/CLA-290_scripts/`. Run the jq stages from the repo root by pasting each `.jq` body inline (the runner refuses `jq -f`).

| File | Contents |
|---|---|
| `stage_a_leg_shadow.jq` | Stage A leg card |
| `stage_b_wf_haircut.jq`, `stage_b2_score_anchors.jq`, `stage_b3_cal_selected.jq` | Stage B walk-forward map and scoring |
| `stage_c_selection_audit.jq` | Stage C gate (CLA-200 P5) |
| `stage_d0_combo_px.jq`, `stage_d_ticket_audit.jq`, `stage_d2_ticket_value.jq`, `stage_d3_dedup_class.jq`, `stage_d4_s3_prot.jq` | Stage D ticket audit, fill join, unique-leg calibration, S3 split |
| `stage_e_dabble16.jq` | Stage E 16-leg replay |
| `legs_shadow.jsonl` | Stage A output on `dv_rows.jsonl` (22,573 rows) |
| `wf_rows.jsonl` | Stage B forward rows (14,299) |
| `combo_px.jsonl` | 79 December fill rows (ticket, price, contracts, all-in stake) |
| `out_stage_b.json`, `out_stage_d.json`, `out_stage_d2.json`, `out_stage_d_dedup.jsonl`, `out_stage_e_dabble.json` | Stage outputs behind sections 4.1–4.7 |
| `fixtures_in.jsonl`, `fixtures_expected.jsonl`, `fixtures_ticket.json`, `fixtures_dabble.json` | Test fixtures, expected values from jq |
| `cla290_harvest_rules.py`, `test_cla290_harvest_rules.py` | Python port and unittest (not executed) |
| `README.md` | Run commands and golden values |
