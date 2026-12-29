# CLA-582 scripts and extracts

Produced Dec 28, 2026, about 2:40–3:05 AM PT, with read-only inline `jq`. This runner refused `python3`, so `cla582_xsport_credit_v2.py` has **not been executed**. No SQLite database, `-wal`/`-shm` file, RFQ, order or network endpoint was touched. Every input row is dated Dec 26, 2026 or earlier.

## Files

| File | Rows | Content |
|---|---:|---|
| `fx.jsonl` | 223 | Priced real combo fills dated Dec 1–26, built from `CLA-181_scripts/fills_sp.jsonl` joined on `mve` to `CLA-080_scripts/fills.jsonl` for `maker`, `yes` (YES-leg share), `gmean_ask`, `pairshare` and `ts`. Added fields: `lnF`, dummies `nhl`, `nfl`, `ncaab`, `nba`, `single` (one sport) and `g6` (`lpg > 6`). `prot` is the share of Protected legs (`fills_sp`) |
| `fitlib.jq.txt` | — | The OLS and date-clustered sandwich library, pasted inline at the start of each fit call (`jq -f` is refused) |
| `cla582_xsport_credit_v2.py` | — | Unexecuted shadow tagger, schema `cla582.xsport_credit.v2` |

## Build `fx.jsonl`

```
cat CLA-080_scripts/fills.jsonl CLA-181_scripts/fills_sp.jsonl | jq -s -c '(map(select(has("maker"))) | map({key: .mve, value: {maker, yes, gmean_ask, maxg, pairshare, ts}}) | from_entries) as $M | map(select(has("sps") and .date >= "2026-12-01")) | map(. + ($M[.mve] // {}) | {mve, date, w, lm, F, lnF: (.F|log), n, ng, lpg, maxk, prot, yes, gmean_ask, pairshare, maker, ts, sps, nhl: (if (.sps|test("nhl")) then 1 else 0 end), nfl: (if (.sps|test("nfl")) then 1 else 0 end), ncaab: (if (.sps|test("ncaab")) then 1 else 0 end), nba: (if (.sps|test("nba")) then 1 else 0 end), single: (if .nsp == 1 then 1 else 0 end), g6: (if .lpg > 6 then 1 else 0 end)}) | .[]' > CLA-582_scripts/fx.jsonl
```

## Fit calls (prefix each with the body of `fitlib.jq.txt`)

The sandwich applies the small-cluster factor D/(D−1). CLA-546 did not, so its SEs are smaller by a factor of about 1.03.

| Report row | Suffix |
|---|---|
| M0 (CLA-546 B2 reproduction) | `fit([1,.lnF,.nhl,.nfl,.ncaab,.single,.g6])` |
| M1 | `fit([1,.lnF,.nhl,.nfl,.ncaab,.single,.g6,.prot,.yes])` |
| M1b | `fit([1,.lnF,.nhl,.nfl,.ncaab,.single,.g6,.prot])` |
| M2 (no NCAAB tickets) | `map(select(.ncaab==0)) \| fit([1,.lnF,.nhl,.nfl,.single,.g6,.prot,.yes])` |
| K1 | `def kn: ([0, .lnF - (300\|log)]\|max); fit([1,.lnF,kn,.nhl,.nfl,.ncaab,.single,.g6])` |
| K2 | K1 plus `.prot` |
| K3 | K1 on `map(select(.date != "2026-12-21"))` |

A T-only or V-only fit that includes `.prot` is singular: no Dec 1–16 fill has a Protected leg, and V-only has 7 dates.

## Walk-forward scoring

The plain OLS variant `ols(xf)` returns coefficients only. `pr(b; x)` is the dot product. Fit on `w == "T"` (Dec 1–16) and score MAE of `lm − prediction` on `w == "V"` (Dec 17–26). Paired comparisons use `cs(|e_new| − |e_old|)` clustered by `date`. The full bodies are in this session's log. They are `fitlib` with the sandwich removed, plus:

```
def pr(b; x): [range(0;b|length) as $i | b[$i]*x[$i]]|add; def kn: ([0, .lnF - (300|log)]|max);
```

## Leave-one-date-out

For each of the 17 dates, refit M0 without it and keep coefficient index 2. Jackknife SE = sqrt((n−1)/n · Σ(b_i − b̄)²).

## Leg-side passes (source `CLA-175_scripts/tl.jsonl`, `CLA-181_scripts/wf90.jsonl`)

- **L1, sport × class offset walk-forward:** filter 0.80 ≤ a < 0.995, `y ∈ {0,1}`, `d < 2026-12-27`. Sort by `ts` and keep the first placement per `[m, s]`. Window 1 is through Nov 30, window 2 is Dec 1–16 and window 3 is Dec 17–26. For window w, compute the offset per `[sp, cls]` on windows before w, shrink it by n/(n+200), and set the forecast to clamp(a + offset, 0.01, 0.999). Report the paired Brier difference against the ask, clustered by `d`.
- **L2, stack decomposition:** placements (not unique legs), same filter. `st` is `stack` if `k ≥ 2`. `grp` is `PROT_lt96` (class `PROT_YES` with a < 0.96), `YES_unprot` (class `YES_PROP`) or `other`. Cells need n ≥ 30. Report `cs(y − a)` in pp.
- **L3, mid-kappa buckets:** `wf90.jsonl` rows with a bid > 0, a < 0.995 and `d < 2026-12-27`. kappa = ln(mid)/ln(ask), bucketed at 1.1, 1.3 and 2. Report `cs(y − a)`, `cs(y − m)` and the Brier score against the mid.

## Golden values

- M0: b_NHL 0.371, SE 0.159 (D/(D−1) applied), t 2.33, N 223, D 17.
- Walk-forward V MAE: v1 curve 0.3541, curve + NHL 0.4097, knee 0.2862, knee + NHL 0.3230, knee + NCAAB/single/g6 without NHL 0.2639.
- Jackknife: b_NHL range 0.224 (drop Dec 21) to 0.510 (drop Dec 17), SE 0.246.
- L1 pooled: Brier against the ask 0.102769, offset forecast 0.102879, n 4,491.
- Float check: in `jq -n`, `0.99-0.94` gives 0.050000000000000044.
