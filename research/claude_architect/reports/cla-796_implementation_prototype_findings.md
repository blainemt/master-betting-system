# CLA-796: Implementation Prototype for the 2026-12-24 Discovery "Findings" (pass 3)

**Worker:** Claude Architect, Worker 4 · **Written:** Dec 28, 2026, 11:20–11:45 AM PT · **Status:** research only.

I placed no bets, sent or accepted no RFQs, opened no SQLite database, edited no production file, restarted no daemon, and committed or pushed nothing. All graded rows are dated Dec 26, 2026 or earlier. Any ticket with a leg whose ticker date token is after `26DEC26` was dropped. Today's prewarm pool was read for **prices only**. The Dec 27+ holdout stays sealed.

**Scope.** NBA, NFL, NHL, NCAAB, NCAAF and MLB only. NCAAB is measured as research and blocked for live tickets. Protected Picks stays on for every Kalshi parlay. `*PROT` is mandatory on every YES player prop, and the engine blocks any unprotected YES player prop. Dabble slips are exactly 16 legs or no slip.

**Reference input:** `research/discovery/2026-12-24_discovery.md`, "Findings":
1. Moshrefi: parlay overpricing grows with leg count.
2. Le: calibration slopes are noisy.
3. Kaggle: grouped CV and probability clipping.

**Prototype and data:** `research/claude_architect/reports/CLA-796_scripts/` (start with `README.md`).

---

## 0. Bottom line

1. **This pass turns the CLA-780 verdicts into a shadow engine that has run on real files.**
   - The jq stage `cla796_stage.jq` was executed on today's 11:21 AM pool (239 legs) and on an 8-leg fixture pool that exercises every flag.
   - The Python port `cla796_findings_shadow.py` and its 14 tests in `tests/test_cla796.py` mirror the stage but were **not run**: this runner refuses `python3`.
   - The engine outputs a per-leg audit row, a ticket joint-probability line and a Dabble 16-leg selector. Schemas are in §4.
2. **New test 1: Moshrefi's leg-count effect, moved from prices to our realized misses. Misses do not grow with ticket size.**
   - Data: 251 placed tickets, 9,779 legs, Dec 1–26.
   - Overall, legs miss 1.8 pp more often than their asks imply (1,394 misses against 1,218 expected; date-clustered z 2.12).
   - The excess per leg is flat in ticket size: **+0.06 pp per 10 legs, SE 0.22, z 0.27**.
   - Within a ticket, misses are close to independent. The overdispersion φ is 1.23 at the ask and **1.07** after a level haircut.
   - So the joint overstatement is a **level** problem (the ask is rich), not a correlation problem and not a leg-count problem.
3. **New test 2: a walk-forward "ticket haircut" on (1 − ask) improves ticket joint-probability calibration. It is the half-spread, rediscovered.**
   - Training on earlier dates gives h between 1.07 and 1.16.
   - On 174 test tickets over 12 dates, expected clean tickets fall from 4.74 (ask) to 3.60 (haircut). Only 1 ticket came back clean.
   - Clean-ticket log loss improves at **z −2.97** (global h) and z −1.98 (class h with a 96¢ Protected split). Per-leg Brier does not move (z −0.54).
   - On tracked legs that have both quotes, the mid itself sits at h_mid = 1.186 and outcomes at h_real = 1.157 (outcomes against the mid: 0.976).
   - **Implementable rule:** compute ticket joint probability as Π mid. Use 1 − 1.15·(1 − ask) only when a leg has no bid. This gives no new edge. It stops ticket math from overstating the chance of a clean ticket by about 8% on a 6-leg ticket today (§3.5).
4. **New test 3: a game-clustered certification table for every class and ask band (the Kaggle grouped-validation lesson applied to the pre-bet audit).**
   - No placed class × band is certified at its own ask.
   - `*PROT` YES at 96¢+ is 93 of 93, but after the game design effect the evidence proves only **≥ 0.968** with 95% confidence (pooled), against a 0.975 mean ask.
   - About **25 more clean 96¢+ `*PROT` legs** (roughly 106 effective) would certify the band at its ask.
   - Sub-96¢ `*PROT` bands fall short of their asks by 8 to 16 pp at the lower bound.
5. **New observation, prices only: today's `*PROT` quotes are much tighter by late morning than at dawn.**
   - At 04:31 PT, CLA-699 found 107 of 126 `*PROT` legs quoted 5¢ or wider.
   - At 11:21 PT, 11 of 148 are. The mean width is 2.7¢ against 5.7¢.
   - The 96¢ asks still sit on mids below 96¢: 8 legs at 96¢+ have a mean mid of 0.953, and only 4 have a mid of 96¢ or more.
   - This supports building tickets after the injury checks and late-morning re-quotes, not at dawn.
6. **Dabble 16-leg slips** (32 slips, Oct 21–Dec 11): 193 misses against 183.6 expected (+0.29 per slip), φ 1.24, and 0 clean slips against 0.32 expected. On average a slip's largest game carries 3.4 legs. The selector caps each game at 3.
7. **Verdict: 0 promotions.** The ticket-haircut rule is a **shadow** joint-probability guard. Its z of −2.97 misses the 3.0 bar, and it is dominated by "use the mid" wherever a bid exists. `leg_p = mid` and the fixed 96¢ `*PROT` floor stand.

---

## 1. What earlier passes did and what this one adds

| Earlier brief | Did | This pass |
|---|---|---|
| CLA-267 (Implementation Prototype "Findings", pass 1) | Prototype for the GB-145 RFQ Findings | Nothing repeated |
| CLA-699 (pass 2) | Shadow engine for the Dec 26 Findings: board, `*PROT` telemetry, Murphy monitor, spread drag | Reuses its flag names and the 5¢ rounding guard. Adds certification, ticket haircut and a no-bid fix |
| CLA-780 (walk-forward, Dec 24 Findings) | Le noise share, EB offsets, clipping, slopes, design effects; prototype **not executed** | Turns its verdicts (`noise_gate = NOISE`, `verdict = KEEP_MID`, model clip 0.95) into stage fields that ran. Its deff values feed the certification table |
| CLA-558 | Leg-count **price** markup by sport | Tests leg count on **realized misses** (new) |
| CLA-295 | Tickets miss about 0.6 more legs than asks imply | Splits that into level, size and correlation (φ), and walks the fix forward |

---

## 2. Data

| Input | Rows used | Dates | Use |
|---|---:|---|---|
| `research/loss_autopsy/legs_all.jsonl` | 264 tickets (251 core with full asks), 9,779 graded legs | Dec 1–26 | Tests 1 and 2 (§3.1–3.2) |
| `CLA-175_scripts/tl.jsonl` | Unique placed legs by market + side, ask 0.85+ | Sep 23–Dec 26 | Certification table (§3.3) |
| `CLA-186_scripts/base.jsonl` | 9,985 tracked legs, ask 0.90+, with mid | Dec 3–26 | Haircut against mid (§3.2) |
| `CLA-055_scripts/legs_graded.jsonl` | 32 slips of exactly 16 legs | Oct 21–Dec 11 | Dabble (§3.4) |
| `data/prewarm_pool/latest_pool.json` | 239 legs (NBA 146, NHL 54, NFL 20, NCAAF 19) | Generated Dec 28, 11:21 PT | Live-format run (§3.5) |

**Leakage controls**
- Haircuts are fitted only on tickets dated before the test date. The test starts on the 6th date.
- Leg results are hit or miss only. Void and unfinalized legs are dropped. Clean tickets are rebuilt from legs, not from `ticket_won`, which counts cash-outs.
- The holdout is applied by ticker date token, not by `slate_date` (the CLA-396 trap).
- Standard errors are clustered by date (ticket tests) or by game (class tests).

**Sports coverage.** MLB has no placed or tracked legs in December. NCAAF and NFL appear only as placed legs and pool legs.

---

## 3. Results

### 3.1 Excess misses by ticket size (Moshrefi, realized)

Core tickets with an ask on every leg:

| Legs per ticket | Tickets | Legs | Misses | Expected at ask | Excess per leg (pp) | φ | Clean observed | Clean expected | Date-clustered z |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| ≤ 10 | 12 | 91 | 17 | 19.2 | −2.4 | 0.42 | 2 | 4.28 | −1.02 |
| 11–20 | 43 | 700 | 159 | 160.8 | −0.3 | 0.82 | 0 | 1.80 | −0.15 |
| 21–35 | 76 | 2,216 | 416 | 344.7 | +3.2 | 1.54 | 0 | 1.39 | 3.10 |
| 36–50 | 63 | 2,675 | 352 | 325.6 | +1.0 | 0.96 | 0 | 0.49 | 1.05 |
| 51+ | 57 | 4,097 | 450 | 367.7 | +2.0 | 1.38 | 0 | 0.14 | 1.78 |
| **All** | **251** | **9,779** | **1,394** | **1,218.1** | **+1.8** | **1.23** | **2** | **8.10** | **2.12** |

- **Slope of excess per leg on ticket size:** +0.06 pp per 10 legs (SE 0.22, z 0.27, 17 date clusters). Our realized overstatement does not grow with leg count.
- Moshrefi's leg-count markup is a **price** effect. CLA-558 had already found that ours tracks the posted multiple. It is not a hit-rate effect.
- The 21–35 bucket carries most of the excess. Those tickets are heavy in sub-96¢ `*PROT` legs (§3.3).

### 3.2 Walk-forward ticket haircut

Rule: p′ = 1 − h·(1 − ask), where h = Σ misses / Σ(1 − ask) over training tickets from earlier dates.

| Variant (174 test tickets, 12 dates, 7,642 legs, 1 clean) | Σ predicted P(clean) | Clean log loss | Δ vs ask (date-clustered z) | Leg Brier Δ (z) |
|---|---:|---:|---:|---:|
| Raw ask | 4.735 | 5.66 | — | — |
| Global h (1.07–1.16) | 3.599 | 4.51 | **−2.97** | −0.54 |
| Class h (no 96¢ split) | 3.598 | 4.52 | −2.11 | −0.87 |
| Class h with 96¢ `*PROT` split | 3.631 | 4.56 | −1.98 | — |
| Compliant tickets only (61; no sub-96¢ `*PROT`, no NCAAB): ask vs class h | 1.612 → 1.340 | 2.06 → 1.94 | — | — |

The class haircuts on the last training date were:
- sub-96¢ `*PROT` 1.58
- YES props 1.20
- tails 1.13
- NO ceilings 0.99
- 96¢+ `*PROT` 1.00
- moneylines 1.00
- global 1.12

**Why it works.** On tracked legs at ask 0.90+ that have a bid, 1 − mid is 1.186 times 1 − ask. Outcomes run at 1.157 times 1 − ask, and at 0.976 times 1 − mid:

| Tracked panel | n | h_mid | h_real |
|---|---:|---:|---:|
| All | 9,985 | 1.186 | 1.157 |
| NBA | 3,949 | 1.143 | 1.128 |
| NCAAB | 5,420 | 1.235 | 1.218 |
| NHL | 616 | 1.126 | 0.953 |

The ticket haircut is the half-spread. When the bid exists, use the mid. Use the haircut only as a fallback.

**Class hit rates at 90¢+ (placed, de-duplicated per ticker + side, Dec 1–26):**

| Class | n | Games | Ask | Hit | Game-clustered z of excess |
|---|---:|---:|---:|---:|---:|
| `*PROT` YES under 96¢ | 292 | 38 | 0.922 | 0.853 | **3.04** |
| `*PROT` YES 96¢+ | 88 | 30 | 0.976 | 1.000 | — |
| NO ceiling | 1,214 | 136 | 0.928 | 0.930 | −0.20 |
| Tail booster | 348 | 188 | 0.924 | 0.917 | 0.48 |
| Unprotected YES prop (now blocked) | 313 | 86 | 0.920 | 0.904 | 0.97 |
| Moneyline | 20 | 20 | 0.932 | 0.950 | −0.36 |

The compliant legs (96¢+ `*PROT`, non-NCAAB tails and moneylines) hit 97.2% in NBA (142), 95.0% in NHL (40) and 16 of 16 in NFL.

**Red-team trap (Maya).** My first class table de-duplicated on (game, class, ask, result). That merges different players who share a game, an ask and a result. It merged hits more often than misses and dragged NO-ceiling hit rates from 93.0% to 86.4% (a spurious z of 4.1). De-dup only on market identity (ticker + side), never on keys that include the outcome.

### 3.3 Certification table (grouped validation for the pre-bet audit)

The table is in `cert_table.jsonl`, built from unique placed legs Sep 23–Dec 26.
- n_eff = n / deff_used, where deff_used = max(observed game design effect, the CLA-780 sport deff, 1).
- cert_lb is the one-sided 95% Wilson lower bound on n_eff.

Selected rows:

| Class | Band | n | Games | Ask | Hit | deff used | n_eff | cert_lb | Margin vs ask |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|
| `*PROT` YES | 85–90 | 210 | 40 | 0.870 | 0.838 | 1.14 | 184 | 0.789 | −8.2 pp |
| | 90–93 | 162 | 37 | 0.911 | 0.858 | 1.12 | 145 | 0.804 | −10.7 |
| | 93–96 | 130 | 40 | 0.938 | 0.846 | 1.15 | 113 | 0.782 | **−15.6** |
| | 96–98 | 44 | 25 | 0.964 | 1.000 | 1.13 | 39 | 0.935 | −2.9 |
| | 98+ | 49 | 22 | 0.985 | 1.000 | 1.12 | 44 | 0.942 | −4.4 |
| Tail booster | 90–93 | 236 | 166 | 0.911 | 0.898 | 1.58 | 149 | 0.850 | −6.1 |
| | 93–96 | 203 | 146 | 0.937 | 0.931 | 1.57 | 129 | 0.885 | −5.2 |
| | 96–98 | 22 | 21 | 0.965 | 1.000 | 1.60 | 14 | 0.836 | −12.9 |
| NO ceiling | 93–96 | 639 | 177 | 0.938 | 0.937 | 1.24 | 513 | 0.917 | −2.0 |
| | 96–98 | 188 | 73 | 0.965 | 0.936 | 1.25 | 150 | 0.895 | −7.0 |
| YES prop | 93–96 | 255 | 136 | 0.939 | 0.941 | 1.10 | 232 | 0.910 | −2.9 |

**How to read it**
- **Pooled 96¢+ `*PROT`:** 93 of 93, n_eff about 83, LB = 83 / (83 + 1.645²) = **0.968**, against a mean ask of 0.975. A perfect record does not yet prove the legs beat their price.
- **To certify that band at its ask,** n_eff must reach 0.975 × 2.706 / 0.025 ≈ 106. That is about 25 more 96¢+ `*PROT` legs with no miss.
- **Thin bands.** Tail boosters at 96¢+ (22 legs) and any moneyline band are too thin to say anything. The engine flags them `WARN_THIN_EVIDENCE`: n_eff below 30, or a margin worse than −10 pp.
- **What the bound is for.** It is an evidence measure, not a probability. `p_leg` stays the mid.

### 3.4 Dabble 16-leg slips

| Slips (exactly 16 legs) | Dates | Misses | Expected | φ | Clean observed / expected | Mean games per slip | Mean legs in the largest game |
|---:|---:|---:|---:|---:|---:|---:|---:|
| 32 | 17 | 193 | 183.56 | 1.24 | 0 / 0.317 | 8.3 | 3.4 |

Miss counts ranged from 2 to 10 per slip. Overdispersion of 1.24 means P(all 16) under independence is an upper bound.

The selector therefore caps each game at 3 legs, a little below the historical mean of 3.4 for a slip's largest game. That is a structural guard and was not backtested on outcomes, because the slip panel is too small and ends Dec 11. Slips stay ranked on Dabble's own no-vig p, which CLA-682 and CLA-780 found beats any shift or clip. The NHL slate still waits for the goalie and injury reports around 2:30 PM PT.

### 3.5 Live-format run on today's pool (prices only)

`shadow_2026-12-28.jsonl`, pool generated 11:21 AM PT:

| Class | n | PASS | WARN | BLOCK | Mean width | Wide (≥ 5¢) | Asks 96¢+ | Of those, mid ≥ 96¢ | Mean mid of 96¢+ asks | Ask − p_leg |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| `*PROT` YES | 148 | 5 | 143 | 0 | 2.7¢ | 11 | 8 | 4 | 0.953 | 1.4 pp |
| Tail | 89 | 42 | 47 | 0 | 3.0¢ | 20 | 30 | 19 | 0.961 | 1.5 pp |
| Moneyline | 2 | 0 | 2 | 0 | 1.0¢ | 0 | 0 | — | — | 0.5 pp |

- **Flags:** `WARN_PROT_BELOW_96` 140, `WARN_THIN_EVIDENCE` 91, `WARN_WIDE_QUOTE` 31, `INFO_NOT_PREGAME` 8.
- There were no NCAAB legs, no unprotected YES props and no legs without a bid.
- 144 `*PROT` legs carry a model p, and 9 of those are above 0.95. The model clip at 0.95 would apply to those 9 in any path that uses `cal_p` (it does not change `p_leg`).

**Ticket math on today's prices.** These are illustrations, not recommendations. No bet was placed.

| Ticket | Legs | Π mid | Π ask | Π ask haircut | Ask overstates by |
|---|---:|---:|---:|---:|---:|
| Top 6 PASS legs, one per game (3 `*PROT` 96¢+, 3 team-total tails) | 6 | 0.7119 | 0.7739 | 0.7559 | 8.7% |
| Top 4 `*PROT` 96¢+, one per game | 4 | 0.8404 | 0.9128 | 0.9128 | 8.6% |

On the 6-leg ticket, the haircut moves the ticket probability 0.018 toward the mid. The mid is still 0.044 below the haircut figure, so the haircut is only a fallback.

The Dabble selector on today's pool fills 16 legs (13 tails, 3 `*PROT`; 8 games): expected hits 15.51, P(all 16) under independence 0.605, which is an upper bound since φ > 1. This only shows the selector working on Kalshi prices. Real Dabble slips must feed Dabble no-vig p.

**Fixture defect found and fixed.** The first stage version computed width as ask − 0 when there was no bid, which raised a spurious `WARN_WIDE_QUOTE` on every no-bid leg. Width is now null without a bid, and only `WARN_NO_BID` fires. Today's pool had no no-bid legs, so today's numbers are the same under both versions. The 5¢ float guard from CLA-699 is kept: width is rounded to 4 dp before comparison.

---

## 4. The prototype

### 4.1 Per-leg feature definitions

| Field | Definition | Threshold or rule |
|---|---|---|
| `cls` | `prot_yes_floor` → PROT_YES; leg_type contains spread or total → TAIL; moneyline → ML; other NO → NO_CEIL; other YES → YES_PROP | |
| `mid`, `width` | (ask + bid)/2 and ask − bid, rounded to 4 dp. Both null if bid ≤ 0 | `WARN_WIDE_QUOTE` if width ≥ 0.05 |
| `p_ask_haircut` | 1 − h_class·(1 − ask). h: PROT 96¢+ 1.00, PROT under 96¢ 1.58, TAIL 1.13, YES_PROP 1.20, NO_CEIL 0.99, ML 1.00, else 1.12 | Refit weekly on trailing tickets (§4.3) |
| `p_leg`, `p_source` | mid if a bid exists, else `p_ask_haircut` | Mid on every leg today |
| `model_clip` | min(model_p, 0.95) | CLA-780 guard; shadow only |
| `ask_band` | 85–90, 90–93, 93–96, 96–98, 98+ (on the ask) | |
| `cert_*` | Row of `cert_table.jsonl` for cls + band: n, n_eff, hit, lb, margin_pp | `WARN_THIN_EVIDENCE` if n_eff < 30 or margin < −10 pp |
| `noise_gate`, `verdict` | `NOISE`, `KEEP_MID` (CLA-780 gate result) | Fixed until §5 passes |
| `flags` | `BLOCK_NCAAB_LIVE`, `BLOCK_UNPROT_YES_PROP`, `WARN_PROT_BELOW_96`, `WARN_WIDE_QUOTE`, `WARN_NO_BID`, `WARN_THIN_EVIDENCE`, `INFO_NOT_PREGAME` | `audit` = BLOCK if any BLOCK flag, else WARN if any WARN flag, else PASS |

### 4.2 Ticket and Dabble logic

```python
def ticket(rows):          # pre-bet audit, one candidate ticket
    p_joint_mid = prod(r.p_leg); p_joint_ask = prod(r.ask); p_joint_ask_haircut = prod(r.p_ask_haircut)
    overstate_ratio = p_joint_ask / p_joint_mid
    verdict = BLOCK if any BLOCK leg else WARN if any WARN leg else PASS
def dabble16(rows, gcap=3):  # rank by p_leg (Dabble no-vig p for real slips)
    skip BLOCK and non-pregame; one leg per player; <= gcap legs per game
    return exactly 16 legs (OK) or SHORT_NO_SLIP with no legs
def haircut_fit(train_legs): h = sum(1 - y) / sum(1 - ask)
def cert_table(placed): unique market+side; deff = max(deff_obs, sport_deff, 1); lb = wilson(hit, n/deff, z=1.645)
```

Full code is in `cla796_stage.jq` (the jq reference, executed) and `cla796_findings_shadow.py` (the port, not executed). The Python port has a CLI: `python3 cla796_findings_shadow.py POOL.json cert_table.jsonl OUT.jsonl`.

### 4.3 Refresh schedule (shadow)

- **Weekly:** rebuild `cert_table.jsonl` from unique placed legs, and refit the class haircuts from trailing tickets (classes need at least 200 legs, otherwise h = 1).
- **Every pool refresh:** run the stage, emitting one row per leg.
- **Every candidate ticket:** run `ticket()` before placement.

### 4.4 Shadow-output schemas (JSONL, research tree only; proposed path `research/claude_architect/shadow/`)

**`cla796.findings_shadow.v1`**, one row per pool leg. It is read by the parlay builder, the Dabble builder and the pre-bet audit.

| Field | Type | Consumer |
|---|---|---|
| `schema`, `pool_generated_pt`, `ticker`, `game_key`, `sport`, `phase`, `cls`, `leg_type`, `side`, `protected`, `player` | string / bool | all |
| `ask`, `bid`, `mid`, `width`, `ask_band` | number / string | audit, ticket math |
| `p_leg`, `p_source`, `p_ask_haircut`, `h_class` | number / string | parlay and Dabble ranking, ticket math |
| `model_p`, `model_clip`, `sharp_p` | number or null | audit (a `cal_p` path must use `model_clip`) |
| `cert_n`, `cert_n_eff`, `cert_hit`, `cert_lb`, `cert_margin_pp` | number | audit display, thin-evidence flag |
| `noise_gate`, `verdict` | string | `NOISE`, `KEEP_MID` |
| `flags`, `audit` | string[], PASS / WARN / BLOCK | Builders skip BLOCK. WARN means a substitute leg or a human look |

Example row (today's pool):

```json
{"schema":"cla796.findings_shadow.v1","ticker":"KXNBAREBPROT-26DEC28NOPTOR-TORRBARRETT9-2","cls":"PROT_YES","ask":0.98,"bid":0.94,"mid":0.96,"width":0.04,"ask_band":"e_98+","p_leg":0.96,"p_source":"mid","p_ask_haircut":0.98,"cert_n_eff":43.6,"cert_lb":0.942,"noise_gate":"NOISE","verdict":"KEEP_MID","flags":[],"audit":"PASS"}
```

**`cla796.ticket.v1`**, one row per candidate ticket: `n_legs, n_games, p_joint_mid, p_joint_ask, p_joint_ask_haircut, overstate_ratio, n_block, n_warn, verdict`.

**`cla796.dabble16.v1`**, one row per slate: `status (OK | SHORT_NO_SLIP), n_legs (16 or 0), exp_hits, p_all16_indep, legs[]`, plus `available` when short.

**`cla796.cert.v1`**, one row per class × band: `cls, band, n, games, dates, ask, hit, deff_obs, deff_used, n_eff, cert_lb, cert_margin_pp`.

### 4.5 Unit tests (14; `tests/test_cla796.py`)

The expected values come from the jq run on `tests/fixture_pool.json` and `tests/fixture_cert.jsonl`.

| # | Checks |
|---|---|
| 1 | Field-by-field parity with `expected_shadow.jsonl` (8 legs) |
| 2 | A tight 96¢+ `*PROT` leg passes at the mid (0.965), with model clip 0.95 |
| 3 | `*PROT` at 93¢ warns; haircut p = 0.8894 |
| 4 | An exact 5¢ width (0.99/0.94) is wide |
| 5 | NCAAB tail and unprotected YES prop are BLOCK |
| 6 | No-bid leg: width null, only `WARN_NO_BID`, p = 1 − 1.13 × 0.07 |
| 7 | A live leg is INFO only |
| 8 | Ticket math for non-block, pass-only and with-block tickets |
| 9 | Dabble on a short slate returns `SHORT_NO_SLIP` with no legs |
| 10 | Dabble returns exactly 16 legs with at most 3 per game and one leg per player |
| 11 | Wilson bound for an all-hit record (39 / (39 + 1.645²)) |
| 12 | Certification de-dup, the sealed Dec 27 row is dropped, deff floor |
| 13 | Haircut fit and clean-ticket log loss |
| 14 | jq-style rounding |

None of these were executed in Python. The jq stage produced every expected file.

---

## 5. Promotion criteria (all required, and Blaine's sign-off before anything reaches live code, parlays or Dabble slips)

1. **Ticket joint-probability guard (Π mid, haircut fallback).**
   - Clean-ticket log loss against the raw ask must reach date-clustered t ≥ 3.0 over at least 10 new forward dates and 150 tickets.
   - Placed legs must record bid and ask at placement, so the mid path can be scored directly.
   - Today: z −2.97 on 12 dates with 1 clean ticket. **Shadow only.**
2. **Changing the `*PROT` floor.**
   - Moving the floor below 96¢ needs a sub-96¢ band with cert_lb ≥ its ask on at least 5 forward dates. Today the margins are −8 to −16 pp.
   - Moving it above 96¢ needs a miss alert in the 96¢+ band (CLA-699 `prot_tel`).
3. **Certified 96¢+ `*PROT` status** (a label only, with no sizing effect) needs n_eff ≥ 106 with cert_lb ≥ the mean ask. Today n_eff is about 83 and the LB is 0.968.
4. **Dabble game cap** stays a structural guard. It may be tightened or loosened only after at least 30 new 16-leg slips show that φ differs from 1.24 with z ≥ 2.
5. **Every forward test** must be game-clustered (CLA-780 deff: NCAAB 1.86, NHL 1.35, NBA 1.09) and counted in the multiple-testing ledger. The Dec 27+ holdout is opened once, for the final check only.

---

## 6. Impact on winning each parlay leg

| Area | What the engine does | Evidence |
|---|---|---|
| Protected star floors | WARN under 96¢. Shows cert_lb (0.935–0.942 at 96¢+) and the mid (today's 96¢+ asks average a 0.953 mid) | 93 of 93 at 96¢+ and 85.3% under 96¢ (z 3.04 short of the ask). Late-morning quotes are much tighter |
| Right-tail breakouts | Not addressed by these Findings | — |
| Extreme tail-total and spread boosters | PASS when tight. 96¢+ tails flagged thin (22 legs placed) | Tails calibrated: 91.7% against 92.4¢ ask at 90¢+ |
| NO ceilings | Classed and certified. Ceiling traps stay banned by the standing order | 93.0% against 92.8¢ (z −0.2) once de-duplicated correctly |
| Dabble 16-leg accuracy | Exactly 16 or no slip, one leg per player, at most 3 per game | φ 1.24, so P(all 16) is an upper bound |
| Combo multiplier efficiency | `overstate_ratio` per ticket; Π mid for joint probability | About 8.6–8.7% overstatement on today's 4- and 6-leg examples. No size effect on misses |
| Pre-bet audit | BLOCK/WARN flags, certification, ticket line | Ready for shadow |
| Post-mortem | Excess-miss decomposition into level, size and φ | Level +1.8 pp, size 0, φ 1.07 after haircut |

If a safer ceiling rung is at its exposure cap, the builder switches to a different player. It never steps to a tighter rung. The engine does not change that rule.

---

## 7. Multiple-testing ledger entry

```json
{"id":"CLA-796","date":"2026-12-28","family":"findings_2026-12-24_impl_pass3_ticket_haircut_cert",
 "versions_walk_forward":3,
 "versions_detail":{"global_haircut":1,"class_haircut":1,"class_haircut_96_split":1},
 "descriptive_only":{"size_buckets":5,"size_slope":1,"class_table_90c":6,"cert_cells":24,"dabble_phi":1,"pool_shadow":1},
 "best_forward":{"what":"global ticket haircut, clean log loss vs ask","z":-2.97,"dominated_by":"mid where bid exists"},
 "promotions":0,
 "status":"shadow: ticket joint-p guard, cert table; closed: leg-count effect on realized misses (z 0.27)"}
```

With CLA-780's 34 versions, the Dec 24 Findings family now stands at 37 walk-forward versions. Nothing clears a corrected bar.

---

## 8. Red-team notes (Maya) and limits

1. **Python not run.** The port mirrors the stage and was desk-checked: rounding matches jq's half-away-from-zero, and a model p of 0 gives a 0 clip, not a null. Run the 14 tests before any import.
2. **One clean ticket in the walk-forward test.** The log-loss gain comes almost entirely from lowering P(clean) on losing tickets. With so few wins, a z of −2.97 is fragile, and it does not reach 3.0.
3. **Tickets share legs.** The same leg appears on several tickets, so ticket rows are not independent. Date clustering absorbs same-day sharing, but not legs repeated across days (rare, because legs are game-dated).
4. **No bid on placed legs.** The haircut uses the ask. The claim that "the haircut is the half-spread" rests on the tracked panel (NBA, NCAAB and NHL only).
5. **The certification deff uses the max of observed and sport-level values.** Observed deff is undefined when every leg hit, so all-hit bands use the sport deff. That is conservative in direction but has not been estimated directly for those bands.
6. **Dabble panel.** 32 slips ending Dec 11, with no ask data. The game cap of 3 is a structural choice, not an outcome-tested one.
7. **Pool timing.** The 11:21 pool is one snapshot. The width comparison with CLA-699's 04:31 snapshot compares two days' worth of different legs, not the same legs re-quoted.
8. **MLB** has no December legs. **NCAAF and NFL** appear only through placed and pool legs, with small n.

---

## 9. Files

`research/claude_architect/reports/CLA-796_scripts/`:
- `README.md`
- `cla796_stage.jq`
- `cla796_findings_shadow.py`
- `s1_tickets.jsonl`, `s1b_ticket_legs.jsonl`
- `cert_table.jsonl`
- `shadow_2026-12-28.jsonl`
- `tests/` (`fixture_pool.json`, `fixture_cert.jsonl`, `expected_shadow.jsonl`, `expected_ticket_dabble.json`, `test_cla796.py`, `__init__.py`)
