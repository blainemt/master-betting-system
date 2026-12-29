# CLA-809 scripts: leg-selection rules from the Dec 24 discovery Findings (pass 3)

Claude Architect worker 4, Dec 28, 2026, 11:59 AM to about 12:25 PM PT. Research only.

- Every number came from inline single-line `jq`. `cla809_rho_builder_shadow.py` was **not executed**: the parallel runner refuses `python3`. Its two doctests were checked by hand with jq (rho 0.9727 and 0.7980).
- No SQLite database, `-wal`/`-shm` file, parquet file or protected app was opened. No network call, order or RFQ. No production file was edited, no daemon was touched, and no git command was run.
- **Holdout:** every graded row comes from `CLA-781_scripts/legs781.jsonl` and `rows781.jsonl`, whose game dates are Dec 3–26, or from the CLA-796 and CLA-055 extracts, which end on Dec 26. The Dec 28 pool and the CLA-798 fills dated Dec 27–28 were read for **prices only** (posted payout per stake). No outcomes were read.

## Files

| File | Rows | What |
|---|---:|---|
| `h809.jsonl` | 32,100 | One row per settled tracker leg: `s, mk, side, thr, g, d, tip, y`, plus quotes `qH = [logged_at, ask, bid]`. Each `qH` is the last quote at or before tip − H minutes, for H in 720, 360, 180, 90, 30 and 10 |
| `lad_in.jsonl` | 32,097 | Decision quote (q30) with entity key `ent` (player ladder, game total or team spread), mid `m`, width `w` (cents) and over-probability `ov` |
| `lad_pav.jsonl` | 21,077 | Same-snapshot ladder members with `nr` (rungs in the entity) and `pj` (isotonic projection of the mid) |
| `lam_by_cent.json` | 50 keys | Mean ln(ask/mid) by ask cent, 50–99c. This is the per-leg half-spread tax |
| `t6_builder_replay.jsonl` | 221 | Per date × rule × rung tickets built from tracker legs: n, lnM, Σln mid, expected and realized misses, all-hit flag |
| `multiple_testing_ledger.jsonl` | 12 families | 108 cells |
| `cla809_rho_builder_shadow.py` | | Shadow builder, schema `cla809.rho_builder_shadow.v1` (not executed) |

## Programs (paths shortened; paste with absolute paths)

- **X1 `h809`:** `cat legs781.jsonl rows781.jsonl | jq -n -c 'reduce inputs as $r ({Y:{},P:{}}; if ($r|type)=="object" then .Y[$r.l]={s,mk,side,thr,g,d,tip,y} else .P[$r[0]] += [[$r[6],$r[7],$r[8]]] end) | … def q($h): ($p|map(select(.[0] <= ($v.tip - $h*60)))|.[-1]); $v + {l, q720:q(720), …, q10:q(10)}'`
- **T1 selection at horizon:** select if mid = (ask+bid)/2 is in [0.90, 0.99] and width ≤ 5c at quote qH. `cz(f)` = mean(y − f) with a game-clustered SE (sum of centred residuals per game, root of the sum of squares, divided by n).
- **T1b paired panel:** legs with both q360 and q30. Faders were selected at 6 h but not at 30 min; joiners the reverse. Each set is scored against both mids.
- **T2 ladder PAV:** entity = ticker minus its threshold segment (spreads: team letters with the digits stripped). Keep members at the entity's latest q30 timestamp, convert to P(over) (YES: mid; NO: 1 − mid), and apply pool-adjacent-violators to make it non-increasing in the threshold. A leg counts as moved if |pj − m| ≥ 0.005.
- **T3 spread tax:** κ = Σ ln(a/m) / Σ ln(1/a) over tight legs (width 1–5c), by band and by class.
- **T4 placed tickets:** CLA-796 `s1b_ticket_legs.jsonl` (core, complete asks): tax = Σ λ(ask cent) from `lam_by_cent.json`, with buckets on ln(1/Π ask).
- **T6 builder replay:** per date, legs with width 1–5c and mid in [0.70, 0.99] (or the rule's floor), sorted by the rule key. Greedy add until Σ ln(1/a) ≥ ln(rung), with one leg per entity and at most 4 legs per game. Fair share = exp(Σ ln m + ln M) = Π(m/a). The realized-miss z is date-clustered.
- **T7 RFQ efficiency:** `CLA-798_scripts/fill_eff.jsonl`, OLS ln eff ~ 1 + ln pm + n with a date-cluster sandwich (3×3 inverse by cofactors, inline).
- **T8 pool replay:** `data/prewarm_pool/latest_pool.json` (generated 12:08:31 PT). Eligibility: not NCAAB, a bid present, width ≤ 4c, and `*PROT` YES at ask 96c or more. One leg per `event_ticker|player`, at most 3 per game.

## Golden values

| Check | Value |
|---|---|
| T1 props at q30 | n 4,161, hit 0.934 vs mid 0.931, z 0.87 |
| T1b NCAAB joiners | n 1,672, hit 0.943 vs late mid 0.936 (z 0.96) and early mid 0.920 (z 3.15) |
| T2 ladders | 15,682 legs in ladders of 2+ rungs; 0 moved |
| T3 κ, 96–98c / 98–99c | 0.346 / 0.895 (mid basis) |
| T4 placed 1000x+ tickets | 63 tickets, 51.3 legs, tax 0.808, keep 44.6% |
| T6 B (ρ) at 1000x | 19 dates, 21.4 legs, fair share 0.861, misses 6.26 vs 6.18 |
| T7 b_n | +0.0036 (SE 0.0027) per leg at fixed ln M; b_lnM −0.339 (SE 0.107) |
| T8 pool, ρ order at 100x | 42 legs, 100.1x, P(win) at mid 0.681%, fair share 0.682 |
