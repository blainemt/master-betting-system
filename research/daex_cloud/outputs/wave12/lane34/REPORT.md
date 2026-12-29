# Lane 34 — What can enter a Kalshi combo, Core 6 (CLA-588)

**Research only. Synthetic data only. Never place bets.** No databases, no network
calls, no secrets, no git push/PR. Every number, price, depth, volume, open-interest,
stake, timestamp and outcome in this lane is **synthetic**. Eligibility thresholds are
hypothesized policy rules for a deterministic checker; they are **not** fitted
real-world estimates and do **not** claim a real out-of-sample edge.

## 1. Deliverables

- `outputs/lane34/combo_eligibility.py` — stdlib Python eligibility checker for one leg
  and for combos, per-sport profiles, synthetic examples builder.
- `outputs/lane34/test_combo_eligibility.py` — deterministic unit tests.
- `outputs/lane34/eligibility_examples.json` — synthetic eligible/ineligible examples,
  per-sport boundary examples and combo examples.
- `outputs/lane34/REPORT.md` — this report.

Verification command:

```
PYTHONDONTWRITEBYTECODE=1 python3 -m unittest discover -s outputs/lane34 -p 'test_*.py' -v
```

## 2. What the checker evaluates

### 2.1 Leg-level gate sequence

1. **Core-6 sport only** — `NBA`, `NFL`, `NHL`, `NCAAB`, `NCAAF`, `MLB`. Anything else
   (soccer, tennis, UFC, etc.) is rejected immediately with `REJECT_NON_CORE_SPORT`.
2. **Point-in-time timestamp strictly before the holdout** — every timestamp must be
   timezone-aware ISO-8601; `as_of_ts` must be strictly before
   `2026-12-28T00:00:00Z` (`REJECT_HOLDOUT_TIMESTAMP`). Under that condition:
   - `event_start_ts > as_of_ts` (else `REJECT_EVENT_ALREADY_STARTED`);
   - `event_start_ts < 2026-12-28T00:00:00Z` (else `REJECT_EVENT_HOLDOUT`);
   - `quote_ts <= as_of_ts` (else `REJECT_QUOTE_AFTER_AS_OF`);
   - `as_of_ts - quote_ts <= sport max_quote_age_seconds` (else `REJECT_STALE_QUOTE`).
   - Naive/missing/malformed timestamps -> `REJECT_INVALID_TIMESTAMP`.
3. **Protected Picks enabled** — `protected_picks_enabled` must be literally `True` on
   every leg (else `REJECT_PROTECTED_PICKS_DISABLED`).
4. **`*PROT` on every YES player prop** — when `market_type == "player_prop"` and
   `side == "YES"`, `product_code` must end exactly with `*PROT`
   (`REJECT_MISSING_PROT_SUFFIX`). NO-side player props and non-player markets (team or
   game markets) do not require the suffix; tests and examples cover both.
5. **Dollar-only stakes** — `stake` must be a mapping with `currency == "USD"` and a
   finite positive numeric `amount`; units/shares/other currencies are
   `REJECT_NOT_DOLLAR_STAKE`, bad amounts are `REJECT_INVALID_STAKE_AMOUNT`.
6. **Quote / spread / freshness** — `0 < bid_cents <= ask_cents < 100` (else
   `REJECT_INVALID_QUOTE`); `spread_cents = ask - bid <= sport max_spread_cents`
   (else `REJECT_SPREAD_TOO_WIDE`). Spread is in Kalshi cents.
7. **Liquidity / top-of-book / stake fit** — `top_depth_usd`,
   `volume_24h_usd`, `open_interest_usd` must be finite non-negative numbers (else
   `REJECT_INVALID_LIQUIDITY`) and each at or above the sport minimum
   (`REJECT_THIN_TOP_OF_BOOK`, `REJECT_LOW_VOLUME`, `REJECT_LOW_OPEN_INTEREST`).
   Stake must fit at most **25%** of top-of-book depth (`MAX_STAKE_TO_DEPTH_FRACTION =
   0.25`; else `REJECT_STAKE_EXCEEDS_DEPTH`).

Structural identity fields (`leg_id`, `sport`, `event_id`, `market_key`, `market_type`,
`market_family`, `subject_id`, `side`) must be non-empty strings; a missing one is
`REJECT_MISSING_FIELD`. Unknown `market_type`/`side` are `REJECT_INVALID_MARKET_TYPE` /
`REJECT_INVALID_SIDE`; non-numeric line is `REJECT_INVALID_FIELD`.

### 2.2 Per-sport gate differences (synthetic / hypothesized thresholds)

| Sport | Max spread (cents) | Min top depth (USD) | Min 24h volume (USD) | Min open interest (USD) | Max quote age (s) | Max legs per event |
|---|---:|---:|---:|---:|---:|---:|
| **NBA** | 2.0 | 500.0 | 5,000.0 | 2,000.0 | 90 | 2 |
| **NFL** | 3.0 | 400.0 | 4,000.0 | 1,500.0 | 120 | 2 |
| **NHL** | 4.0 | 300.0 | 2,500.0 | 1,000.0 | 150 | 2 |
| **NCAAB** | 4.0 | 250.0 | 2,000.0 | 800.0 | 180 | 1 |
| **NCAAF** | 5.0 | 200.0 | 1,500.0 | 600.0 | 180 | 1 |
| **MLB** | 3.0 | 350.0 | 3,000.0 | 1,200.0 | 120 | 2 |

Interpretation of the differences (all hypothesized, not empirical):

- **NBA** is the tightest market: 2c spread, fastest staleness cutoff (90s), deepest
  book requirement ($500) and highest volume / open-interest floors.
- **NFL** is next tightest: 3c spread, 120s quote max, $400 depth; allows up to 2 legs
  per event.
- **NHL** and **MLB** sit in the middle: NHL tolerates wider 4c spreads and 150s quotes
  with slightly lower liquidity floors than MLB ($300/$2,500/$1,000 vs $350/$3,000/$1,200).
  MLB uses a tighter 3c spread and 120s quote max.
- **NCAAB** and **NCAAF** have the loosest spread/staleness/liquidity tolerances
  (NCAAB 4c/180s/$250/$2,000/$800; NCAAF 5c/180s/$200/$1,500/$600) and the strictest
  event concentration cap: **at most 1 leg per event** (pro sports allow 2).
- All sports share the same `*PROT` YES-player-prop rule, Protected Picks flag,
  USD-only stake rule and 25% stake-to-depth cap.

### 2.3 Combo-level rules

`check_combo(legs)` evaluates every leg and adds:

| Combo gate | Rule | Reject code |
|---|---|---|
| Empty combo | at least one leg | `REJECT_EMPTY_COMBO` |
| Leg eligibility | every leg must be `ELIGIBLE` | `REJECT_LEG_INELIGIBLE` |
| Duplicate `leg_id` | same `leg_id` repeated | `REJECT_DUPLICATE_LEG` |
| Same market, same side | same `sport` + `event_id` + `market_key` + same `side` | `REJECT_DUPLICATE_LEG` |
| Same market, opposite side | same market key, YES vs NO | `REJECT_CONFLICTING_LEG` |
| Moneyline conflict | two moneyline legs in same sport+event (different keys/teams) | `REJECT_CONFLICTING_LEG` |
| Same subject/family, opposite sides | e.g. YES vs NO across different lines/market keys | `REJECT_CONFLICTING_LEG` |
| Same subject/family/side, same line | canonical duplicate even with different market key/leg id | `REJECT_DUPLICATE_LEG` |
| Same subject/family/side, different line | nested/overlapping market (e.g. 25.5 YES + 30.5 YES) | `REJECT_OVERLAPPING_MARKET` |
| Per-event concentration | leg count per `(sport, event_id)` > sport `max_legs_per_event` | `REJECT_MAX_LEGS_PER_EVENT` |

Different players on the same event are allowed only up to the sport cap (2 for NBA,
NFL, NHL, MLB; 1 for NCAAB, NCAAF). Mixing Core 6 sports in one combo is permitted as
long as every leg independently passes its own sport's profile.

## 3. Decision payloads (synthetic shadow records)

`evaluate_leg` returns a JSON-ready dict with:
`leg_id, sport, event_id, market_key, market_type, market_family, subject_id, line,
side, product_code, stake_usd, decision (ELIGIBLE/INELIGIBLE), eligible, reason_codes,
raw_features`.

`raw_features` records the normalized UTC timestamps, `quote_age_seconds`,
`bid_cents`, `ask_cents`, `spread_cents`, `top_depth_usd`, `volume_24h_usd`,
`open_interest_usd`, `stake_to_depth_ratio`, `max_stake_to_depth_fraction` and the
applied per-sport `thresholds`.

`check_combo` returns `eligible`, `decision`, `reason_codes` (combo-level),
`leg_count`, `sports`, `total_stake_usd`, and full `leg_results`.

## 4. Worked examples summary (`eligibility_examples.json`)

Generated deterministically by `build_eligibility_examples()` and checked
byte-for-byte against the JSON in tests.

Quantitative synthetic summary:

- **6 per-sport eligible default legs** — one each for NBA, NFL, NHL, NCAAB, NCAAF,
  MLB; all `ELIGIBLE` with zero reasons; each carries $25 USD stake and `*PROT`.
- **24 per-sport boundary examples** (4 per sport): spread at limit passes, spread one
  cent over limit rejects `REJECT_SPREAD_TOO_WIDE`; quote age at limit passes, one
  second over rejects `REJECT_STALE_QUOTE`. Boundary limits: NBA 2c/90s, NFL 3c/120s,
  NHL 4c/150s, NCAAB 4c/180s, NCAAF 5c/180s, MLB 3c/120s.
- **21 global gate examples** — 19 rejected and 2 allowed:
  - rejections cover non-Core-6 soccer; `as_of` cutoff 2026-12-28; event start in
    holdout; missing `*PROT`; Protected Picks disabled; 91s stale NBA quote; quote after
    as-of; event already started; units stake; zero stake; 3c NBA spread; thin $100 NBA
    depth; $1,000 NBA volume; $500 NBA open interest; $150 stake vs $125 depth cap;
    crossed quote; invalid timestamp; invalid market type; invalid side.
  - allowed cases confirm `*PROT` is **not** required for NO-side player props or YES
    non-player game markets.
- **9 combo examples** (23 legs total):
  - 2 eligible: valid two-leg NBA same-event combo ($50 stake) and valid mixed Core 6
    six-leg combo ($150 stake, all six sports sorted).
  - 7 rejected: duplicate same market/side/line; conflicting YES/NO; overlapping
    25.5/30.5 same-side lines; conflicting two-team moneyline; NBA 3 legs same event;
    NCAAB 2 legs same event; combo containing one wide-spread ineligible leg.

Other locked synthetic boundary numbers verified by tests:

- NBA stake-to-depth boundary: $125 on $500 depth = exactly 25% passes; $125.01 fails
  with ratio > 0.25.
- Same synthetic metrics (spread 3c, depth $300, 24h volume $2,500, open interest
  $1,000, quote age 120s) are eligible for **NHL, NCAAB, NCAAF**, but ineligible for
  **NBA** (stale + wide + thin + low volume + low OI), **NFL** (thin + low volume + low
  OI) and **MLB** (thin + low volume + low OI), demonstrating the per-sport gate
  differences.
- NBA 2 legs same event allowed, 3 rejected; NCAAB/NCAAF 1 leg allowed, 2 rejected.

## 5. Verified vs hypothesized

**Verified (deterministic, unit-tested in this lane):**

- Core 6 acceptance and non-Core-6 rejection; all six sport profiles are distinct and
  applied per leg.
- Point-in-time cutoff strictly before `2026-12-28T00:00:00Z`; event/quote ordering;
  per-sport staleness boundaries; invalid timestamp handling.
- `*PROT` suffix required only on YES player props; Protected Picks flag required on
  every leg; USD-only stake validation.
- Quote validity, spread limits, depth/volume/open-interest minimums and 25%
  stake-to-depth cap per sport.
- Duplicate, conflicting (including moneyline) and overlapping leg checks; per-sport
  max legs per event; combo containing an ineligible leg; empty combo.
- Example JSON round-trip, LF-only line endings, deterministic output.

**Hypothesized / illustrative (NOT empirically validated):**

- All numeric thresholds in the sport profile table (2c-5c spreads, $200-$500 depth,
  $1,500-$5,000 volume, $600-$2,000 open interest, 90-180s staleness, 1 or 2 legs per
  event, 25% stake-to-depth cap). They are transparent synthetic policy assumptions.
- The claim that these thresholds separate usable from unusable combo legs; no real
  historical Kalshi data, fills, or outcomes were accessed and **no real out-of-sample
  edge is claimed**.

## 6. Preregistered audit plan (strictly out-of-sample)

All audit metrics are to be labeled **synthetic/shadow** until an approved real-data
protocol exists; this lane does not access any database, live feed, port or secret.

1. **Freeze before data:** lock `RULESET_VERSION` and the exact profile table in
   section 2.2 before collecting any audit sample. Any change creates a new version
   and is evaluated only on subsequent untouched chronological blocks.
2. **Point-in-time snapshots:** for each candidate leg capture `as_of_ts` (snapshot
   decision time), `quote_ts`, `event_start_ts`, product code, Protected Picks flag,
   stake currency, bid/ask, top-of-book depth, 24h volume and open interest exactly as
   observable at `as_of_ts`. Reject any snapshot not strictly before the holdout cutoff;
   keep the 2026-12-28..2027-02-25 window untouched and evaluate it at most once at the
   end.
3. **Chronological audit blocks:** sort candidate legs by `as_of_ts`; audit in fixed
   chronological blocks (e.g. weekly). No future block may influence thresholds or
   exclusions. Report results per block and cumulatively with sample sizes.
4. **Metrics to report (with sample sizes):**
   - Leg eligibility rate overall and by sport (eligible / evaluated), with Wilson 95%
     intervals.
   - Rejection reason distribution overall and by sport (counts and percentages), plus
     near-boundary counts (e.g. spread equal to limit, quote age within 5s of limit,
     stake at 20-25% of depth).
   - Combo eligibility rate, average/median leg count and total USD stake; duplicate,
     conflict, overlap and per-event-cap rejection rates.
   - **Outcome audit (only if settled outcomes are later approved):** completion/hit
     rate of eligible vs ineligible legs and combos, by sport and reason code,
     calibration/Brier/ECE for any probability attached to legs, and fill/liquidity
     behavior vs quoted depth. Keep these clearly labeled synthetic or shadow until
     real out-of-sample validation is approved.
   - **Stability audit:** month-over-month rank stability of per-sport rejection
     reasons and near-boundary rates.
5. **Preregistered success/failure criteria for the gate policy (hypothesis test):**
   - At least 200 evaluated legs per sport block (otherwise report exploratory only).
   - Eligible legs should show no material adverse selection vs ineligible legs on
     completion/hit rate; any gap must be reported, not tuned away.
   - If a sport's binding constraint is one reason in >50% of rejections, note it as a
     threshold-calibration candidate for the *next* ruleset version, evaluated on new
     untouched data.
6. **No leakage / no claims:** never use the holdout window for threshold selection, never
   access `master.db`, `pm.db`, `snapshots.db`, `odds_hist.db`, WAL/SHM, port 8787 or any
   live database, never place bets, and never claim real out-of-sample edge from these
   synthetic examples.
