# CLA-870 scripts: live and sharp-market integration of the CLA-809 rho builder (pass 3)

Claude Architect worker 7, Dec 30, 2026, from 1:15 AM PT. Research only.

- Every number came from inline single-line `jq`. `cla870_live_rho_shadow.py` was **not executed**: `python3 -I … --selftest` returned "requires approval" in this runner. Its seven self-test assertions were checked by hand (see the report, section 6.3).
- I opened no SQLite database, no `-wal`/`-shm` file, no parquet file and no protected app. I made no network call, order or RFQ, edited no production file, touched no daemon and ran no git command.
- **Holdout:** every graded row has a game date of Dec 3–26 (`CLA-781` / `CLA-809` extracts, and `CLA-799_scripts/trk_base.jsonl` for Dec 21–26). For the Dec 29 23:53 PT prewarm pool and the `odds_cache` files I read only field counts and file times, never outcomes.

## Files

| File | Rows | What |
|---|---:|---|
| `p870.jsonl` | 32,100 | One row per settled tracker leg: `l, s, mk, side, thr, g, d, tip, y, cls, news, inj1, injf, mp1, ent`, plus quotes `eH = {t, a, b, m, w}` for H in 720, 360, 180, 90, 30 and 10 minutes before tip. Each `eH` is the last quote at or before tip − H. A quote with no bid is null |
| `s5_builder_timing.jsonl` | 88 | Per date × universe (`all`, `nonc` = no NCAAB) × rung (100, 1000) replay of four builders: R30, D6, SAFE and ADJ (defined below) |
| `multiple_testing_ledger.jsonl` | 10 families | 110 cells |
| `cla870_live_rho_shadow.py` | | Shadow layer `cla870.live_rho_shadow.v1` (not executed) |

## Programs (paths shortened; paste with absolute paths)

- **X1 `p870`:** `cat g781.jsonl lad_in.jsonl h809.jsonl | jq -n -c 'reduce inputs as $r ({G:{},E:{},H:[]}; if $r.cls != null then .G[$r.l]={cls,news,inj1,injf,mp1,nq} elif $r.ent != null then .E[$r.l]=$r.ent elif ($r.q30 or q360 or q10) then .H += [$r] else . end) | … def mq($q): null if no bid, else {t, a, b, m:(a+b)/2, w:round((a−b)·100)} …'`
- **Cell helper `cz(f)`:** mean(y − f) with a game-clustered SE: per game, sum the centred residuals, square, sum, take the root and divide by n. Brier = mean((f − y)²).
- **S1 steam buckets:** tight (width 1–5c) at e30, both e30 and e360 present. sp = m30 − m360 in cents, rounded to 0.5c. Buckets: ≤ −3, (−3, −1], (−1, 1), [1, 3) and ≥ 3. Band at m30: 70–90 or 90–99.
- **S1b slope and walk-forward:** small = |sp| < 2.75c. No-intercept OLS of (y − m30) on sp, with a game-clustered sandwich. Walk-forward: for each date from index 5 on, λ = −Σ(r·sp)/Σ sp² on strictly earlier small-move rows. Test p = clip(m30 − λ·sp, 0.01, 0.995) for small moves, and m30 otherwise. Per-date paired Brier difference, with a date-clustered t.
- **S1c move type:** da = round(100·(a30 − a360)) and db likewise for the bid, restricted to |da| ≤ 2 and |db| ≤ 3. Types: none, bid only, ask only, both moving the same way, or opposite. Direction is the sign of da + db.
- **S2 quote age:** age = (tip − 1800 − e30.t)/60. The re-quote subset has an e10 quote later than e30 that is also 1–5c wide. Compare the Brier of m30 and m10 on that subset.
- **S5 builder replay:** per date, the pool is legs with width 1–5c and mid in [0.70, 0.99] at the build horizon. Greedy fill in key order until Σ ln(1/a) ≥ ln M, with one leg per `ent` and at most 4 per game (same caps as CLA-809 T6).
  - R30: ρ = ln(1/a)/ln(1/m) at e30 (the CLA-809 B rule).
  - D6: ρ at e360 (the 6 h draft), evaluated at e30 quotes.
  - SAFE: as R30, but only the max-mid leg in each entity.
  - ADJ: ρ computed on p_adj = clip(m30 − λ_d·sp, 0.5, 0.989) for small moves. λ_d is the pooled small-move slope on strictly earlier dates (0 if fewer than 200 rows); scored from date index 5 on.
  - Each variant reports n, legs with no e30 quote, legs ineligible at e30, Σ ln(1/a30), reach at e30, Σ ln(m30/a30), expected misses Σ(1 − m30), realized misses and overlap with R30.
- **S7 width change and news:** dw = w30 − w360, in buckets of ≤ −2, −1 to 1, and ≥ 2. `news` is the g781 injury-label-change flag (NBA only; the tracker writes no NHL labels).
- **S8 sharp gap:** `CLA-799_scripts/trk_base.jsonl` (3,291 untraded tight NBA prop legs, Dec 21–26; `pwf` = the CLA-684 walk-forward no-vig price from the sharp-book opening line), joined to `p870` on `t:sd` for sp. gap = pwf − mid, with buckets of ≤ −3c, within 3c and ≥ +3c.

## Golden values

| Check | Value |
|---|---|
| S1 NCAAB 90–99, risen ≥ 3c | n 383, hit 0.958; vs 6 h mid +5.5 pp (z 4.59); vs late mid +1.0 (z 0.81) |
| S1b props 70–90, small-move slope | b −1.59, z −3.08 (n 7,549); walk-forward Brier −2.57e-4, t −0.66 |
| S2 re-quote 10 min, props 70–90, 15–60 min age | n 1,378; Brier 0.1467 → 0.1460 |
| S5 all, 100x | R30 21 dates, 14.5 legs, fair 0.885; D6 overlap 0.261, 9.7% ineligible, 14/20 still reach 100x |
| S5 ADJ vs R30, all, 100x | excess misses −1.21 (t −2.31, 15 dates); raw misses −0.80 (t −1.49) |
| S8 70–90, sharp below by 3c+ | n 366, hit 0.760 vs mid 0.789 (−3.0 pp, z −1.12) |
