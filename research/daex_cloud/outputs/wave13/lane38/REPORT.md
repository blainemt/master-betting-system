# Lane 38 — Independent audit of Lane 34 Kalshi combo eligibility gates (CLA-588)

**Research only. Synthetic data only. Never place bets.** No databases, no live feeds,
no port 8787, no databases (`master.db`, `pm.db`, `snapshots.db`, `odds_hist.db`, WAL/SHM),
no network, no secrets, no git switch/checkout/add/commit/push, no PRs. All numbers,
thresholds, prices, depth, volume, open interest, stakes and timestamps are **synthetic**.
No real out-of-sample edge is claimed.

## 1. Audit scope and deliverables

Audited **read-only** artifacts already under `outputs/lane34/`:

- `outputs/lane34/combo_eligibility.py`
- `outputs/lane34/test_combo_eligibility.py`
- `outputs/lane34/eligibility_examples.json`
- `outputs/lane34/REPORT.md`

Nothing under `outputs/lane34/` was modified; the audit pins SHA-256 hashes of all four
files in `audit_results.json` and tests verify the hashes remain unchanged before/after
running the audit and that no `__pycache__`/`.pyc` is created there. Lane 34's module is
loaded in memory by executing its source text (no import bytecode cache).

Written under `outputs/lane38/` only:

- `outputs/lane38/audit_lane34.py` — independent re-implementation of Lane 34 gates,
  example recomputation, 126-probe boundary battery and result builder.
- `outputs/lane38/test_audit_lane34.py` — deterministic unit tests.
- `outputs/lane38/audit_results.json` — full machine-readable audit evidence.
- `outputs/lane38/REPORT.md` — this report.

Verification command:

```
PYTHONDONTWRITEBYTECODE=1 python3 -m unittest discover -s outputs/lane38 -p 'test_*.py' -v
```

## 2. Method

1. Transcribed the per-sport thresholds and gate rules from `outputs/lane34/REPORT.md`
   into an **independent** auditor implementation (`audit_lane34.py`) without calling
   Lane 34's evaluation functions for the expected answer.
2. Verified Lane 34's reported `sport_profiles` in `eligibility_examples.json` and the
   `SPORT_PROFILES`/constants in `combo_eligibility.py` match the independently expected
   table.
3. Recomputed every example leg in `eligibility_examples.json` (51 legs) and every combo
   example (9 combos, 23 legs) from raw inputs; compared eligibility, decision and reason
   sets against both the recorded example output and the actual Lane 34 code output.
4. Ran an additional **126 synthetic probes** covering per-sport spread, depth,
   volume, open-interest, quote-age and legs-per-event boundaries, plus global gates
   (sport scope, timestamp/holdout, `*PROT`, Protected Picks, dollar-only stakes,
   quote validity, 25% stake-to-depth cap, duplicate/conflicting/overlapping combos).
5. Checked synthetic date compliance and produced `audit_results.json`.

## 3. Overall audit result

**Status: `ALL_REPRODUCED` — zero disputed gates, zero mismatches.**

| Audit item | Total | Reproduced | Disputed |
|---|---:|---:|---:|
| Per-sport eligible example legs | 6 | 6 | 0 |
| Per-sport boundary examples | 24 | 24 | 0 |
| Global gate examples | 21 | 21 | 0 |
| **Leg examples total** | **51** | **51** | **0** |
| Combo examples (23 legs) | 9 | 9 | 0 |
| Independent probe battery | 126 | 126 | 0 |

- Profile and constant checks: **all match** (`SPORT_PROFILES`, `CORE_6_SPORTS`,
  `HOLDOUT_START_UTC = 2026-12-28T00:00:00Z`, `MAX_STAKE_TO_DEPTH_FRACTION = 0.25`,
  `*PROT`, market types, sides).
- Every recorded example decision and reason set matches both the independent
  recomputation and Lane 34's actual code output.
- 126/126 probe decisions and reason sets match independent recomputation.
- Date compliance: all positive/eligible examples use only **2026-12-26**; the only
  non-2026-12-26 date observed in examples is **2026-12-28** in two negative cutoff
  boundary examples (`holdout_as_of_cutoff`, `event_start_in_holdout`); no dates in
  between or in the holdout window; `invalid_timestamp` is tracked separately.

## 4. Reproduced gates vs. hypothesized thresholds

### 4.1 Gates that reproduce (implementation matches documented spec)

| Gate category | What reproduced | Evidence |
|---|---|---|
| Core-6 sport scope | NBA/NFL/NHL/NCAAB/NCAAF/MLB accepted; Soccer/Tennis/UFC rejected `REJECT_NON_CORE_SPORT` | examples + 3 probes |
| Point-in-time cutoff | `as_of_ts` strictly before `2026-12-28T00:00:00Z`; exact cutoff rejected `REJECT_HOLDOUT_TIMESTAMP`; late `2026-12-26T23:59:59Z` accepted | examples + timestamp probes |
| Event timing | event start must be after as-of and before cutoff (`REJECT_EVENT_ALREADY_STARTED`, `REJECT_EVENT_HOLDOUT`) | examples + probes |
| Quote freshness | `quote_ts <= as_of_ts` (`REJECT_QUOTE_AFTER_AS_OF`); age <= per-sport limit (`REJECT_STALE_QUOTE`); invalid/naive timestamps rejected | examples + 12 quote-age probes |
| `*PROT` rule | mandatory on YES player props (`REJECT_MISSING_PROT_SUFFIX`); allowed without suffix on NO player props and YES game markets | examples + 4 probes |
| Protected Picks | `protected_picks_enabled is True` required (`REJECT_PROTECTED_PICKS_DISABLED`) | examples + probe |
| Dollar-only stakes | `currency == "USD"`, finite positive numeric amount (`REJECT_NOT_DOLLAR_STAKE`, `REJECT_INVALID_STAKE_AMOUNT`) | examples + 5 probes |
| Quote validity / spread | `0 < bid <= ask < 100` (`REJECT_INVALID_QUOTE`); spread `ask-bid <=` per-sport max (`REJECT_SPREAD_TOO_WIDE`) | examples + 12 spread probes + quote probes |
| Top-of-book depth | `top_depth_usd >=` per-sport minimum (`REJECT_THIN_TOP_OF_BOOK`) | examples + 12 depth probes |
| 24h volume | `volume_24h_usd >=` per-sport minimum (`REJECT_LOW_VOLUME`) | examples + 12 volume probes |
| Open interest | `open_interest_usd >=` per-sport minimum (`REJECT_LOW_OPEN_INTEREST`) | examples + 12 OI probes |
| Stake <= 25% of top depth | equality passes; `0.01` over fails (`REJECT_STAKE_EXCEEDS_DEPTH`) | example + 12 stake-depth probes |
| Legs per event | pro sports (NBA/NFL/NHL/MLB) allow 2 legs/event, 3 rejected; college (NCAAB/NCAAF) allow 1, 2 rejected (`REJECT_MAX_LEGS_PER_EVENT`) | examples + 12 legs-per-event probes |
| Duplicate / conflict / overlap | duplicate same market/side/line; YES/NO conflict; moneyline conflict; same-side overlapping lines; combo with ineligible leg; empty combo | 9 combo examples + 7 combo-integrity probes |

### 4.2 Per-sport thresholds reproduced (all are **hypothesized synthetic thresholds**)

| Sport | Max spread (c) | Min top depth ($) | Min 24h volume ($) | Min OI ($) | Max quote age (s) | Max legs/event |
|---|---:|---:|---:|---:|---:|---:|
| NBA | 2.0 | 500.0 | 5,000.0 | 2,000.0 | 90 | 2 |
| NFL | 3.0 | 400.0 | 4,000.0 | 1,500.0 | 120 | 2 |
| NHL | 4.0 | 300.0 | 2,500.0 | 1,000.0 | 150 | 2 |
| NCAAB | 4.0 | 250.0 | 2,000.0 | 800.0 | 180 | 1 |
| NCAAF | 5.0 | 200.0 | 1,500.0 | 600.0 | 180 | 1 |
| MLB | 3.0 | 350.0 | 3,000.0 | 1,200.0 | 120 | 2 |

Boundary recomputation for every sport reproduced: spread at `max` passes and
`max + 1c` fails; quote age at `max` passes and `max + 1s` fails. Exact depth/volume/OI
minimums pass and `0.01` below fails. Stake equal to 25% of the sport's minimum top
depth passes; `+$0.01` fails. Cross-profile claim reproduced with identical synthetic
metrics (3c spread, $300 depth, $2,500 volume, $1,000 OI, 120s quote age): **eligible**
for NHL, NCAAB, NCAAF; **ineligible** for NBA (stale + wide + thin + low volume + low
OI), NFL (thin + low volume + low OI), MLB (thin + low volume + low OI).

### 4.3 Disputed gates

**None.** No implementation/example discrepancy was found across 51 leg examples,
9 combo examples, or 126 probes.

### 4.4 Hypothesized thresholds (not validated as optimal)

Reproduction verifies deterministic implementation consistency only. The numeric values
above, the 25% stake-to-depth cap, 0.01 dollar/cent boundary tolerances, staleness
windows, and per-event caps are **hypothesized synthetic policy assumptions**. This audit
does not establish that they select better legs or produce positive expected value in
real markets; no real data was accessed and no real out-of-sample edge is claimed.
Lane 34's own report states the same.

## 5. Quantitative audit findings (all synthetic)

- **Leg examples:** 51/51 reproduced; 6/6 per-sport baseline eligible; 24/24 per-sport
  boundary examples reproduced (12 at-limit passes, 12 over-limit rejections); 21/21
  global gate examples reproduced (2 allowed: NO-side prop without `*PROT`, YES game
  market without `*PROT`; 19 rejected covering all documented rejection reasons).
- **Combo examples:** 9/9 reproduced: 2 eligible (two-leg NBA same event, $50 total;
  mixed Core 6 six-leg, $150 total) and 7 rejected (duplicate, conflicting YES/NO,
  overlapping 25.5/30.5, moneyline conflict, NBA 3-leg event cap, NCAAB 2-leg event cap,
  combo with ineligible leg). Combo rejection reason counts: `REJECT_CONFLICTING_LEG=2`,
  `REJECT_MAX_LEGS_PER_EVENT=2`, `REJECT_DUPLICATE_LEG=1`, `REJECT_OVERLAPPING_MARKET=1`,
  `REJECT_LEG_INELIGIBLE=1`.
- **Probe battery (126 total, 126 reproduced):** baseline 6; spread 12; depth 12;
  volume 12; open_interest 12; quote_age 12; stake_depth 12; legs_per_event 12;
  cross_profile 6; sport_scope 3; timestamp 7; prot 4; protected_picks 1; dollar_stake 5;
  quote_validity 3; combo_integrity 7.
- **Date compliance:** observed example date prefixes `2026-12-26` (positive/eligible
  only) and `2026-12-28` (negative cutoff boundary only); no `2026-12-27` or holdout-window
  dates in examples or probes; one invalid-timestamp example is non-date by design.
- **Files audited (SHA-256 pinned in `audit_results.json`):** `combo_eligibility.py`,
  `test_combo_eligibility.py`, `eligibility_examples.json`, `REPORT.md`.

## 6. Verified vs hypothesized

**Verified by this audit:**

- Independent re-implementation of the documented Lane 34 gates reproduces every
  recorded decision and reason set for all 51 leg examples and all 9 combo examples.
- Actual Lane 34 code output matches the independent recomputation on all examples and
  all 126 additional boundary/global probes.
- Per-sport profile thresholds and global constants in Lane 34 match the values reported
  in Lane 34's report.
- Positive examples use only synthetic date `2026-12-26`; cutoff boundary `2026-12-28`
  appears only in negative examples.
- Audit is read-only with respect to `outputs/lane34/`.

**Hypothesized / not validated:**

- All numeric thresholds (spread, depth, volume, open interest, quote age, legs per
  event, 25% stake-to-depth cap) are synthetic/hypothesized policy values.
- Any claim that these gates improve real-world selection, fill quality, hit rate or EV.
- Real-data or real out-of-sample performance; none was accessed or claimed.

## 7. Preregistered out-of-sample scoring plan

1. **Freeze the ruleset and audit hash:** before any new data snapshot, record the
   audited Lane 34 SHA-256 hashes and Lane 38 audit ruleset version. Any threshold change
   is a new version and is evaluated only on subsequent untouched chronological data.
2. **Strict chronological evaluation:** order candidate legs/combos by `as_of_ts`; use
   fixed chronological blocks (e.g. weekly). Fit/calibrate any future threshold variants
   only on blocks strictly earlier than the evaluation block. Keep the
   `2026-12-28..2027-02-25` holdout window untouched and score it at most once at the end.
3. **Point-in-time snapshots only:** capture `as_of_ts`, `quote_ts`, `event_start_ts`,
   product code, Protected Picks flag, stake currency, bid/ask, top-of-book depth, 24h
   volume and open interest exactly as observable at `as_of_ts`. Reject snapshots not
   strictly before `2026-12-28T00:00:00Z`.
4. **Metrics and sample sizes (all labeled synthetic/shadow until real data approval):**
   - **Gate reproduction rate:** fraction of audited decisions where an independent
     re-implementation matches Lane 34 eligibility and reason sets (target 100%; any
     mismatch is a blocking defect).
   - **Eligibility rate** overall and per sport with `n` and Wilson 95% intervals.
   - **Rejection reason distribution** overall/per sport (counts, percentages, near-boundary
     counts: spread equal/within 1c of max, quote age within 5s of max, depth/volume/OI
     within 5% of min, stake within 20-25% of depth).
   - **Legs-per-event and combo integrity rates:** average/median legs per event, max
     observed, duplicate/conflict/overlap rejection counts, combo eligibility rate and
     total USD stake.
   - **Outcome audit if settled outcomes are later approved:** completion/hit rate of
     eligible vs ineligible legs by sport and reason code, combo survival/hit rate,
     calibration/Brier/ECE if probabilities accompany legs, and fill/liquidity realization
     vs quoted depth. Otherwise report only synthetic/shadow structural metrics.
5. **Preregistered pass/fail criteria:** zero disputed gates on audit replay; every sport
   block needs at least 200 evaluated legs to make inferential claims (smaller `n` is
   exploratory only); any eligible-vs-ineligible outcome gap or binding reason >50% of
   rejections is reported without post-hoc threshold tuning; threshold revisits require
   a new ruleset version and untouched future data.
6. **No leakage / no claims:** never use holdout-window snapshots for threshold selection,
   never access prohibited databases/ports/secrets, never place bets, and label every
   reported metric synthetic/shadow until a separately approved real OOS evaluation exists.
