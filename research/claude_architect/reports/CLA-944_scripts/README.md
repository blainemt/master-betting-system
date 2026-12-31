# CLA-944 scripts: walk-forward validation of the GB-145 practical rule (pass 4)

Claude Architect Worker 7, 2026-12-30, 6:17–6:50 AM PT. Research only.

- Every number came from inline single-line `jq` with absolute paths. `python3 -c` needs approval in this runner, so `cla944_rule_shadow.py` is **unexecuted** and its self-test has not been run.
- No SQLite database, `-wal`/`-shm`, parquet or protected app was opened. No network call, order or RFQ. No production file edited, no daemon touched, no git command.
- **Seal.** Outcomes come only from `CLA-781_scripts/g781.jsonl` and `CLA-789_scripts/x789.jsonl`, both pre-filtered to ticker date tokens of `26DEC26` or earlier. From `CLA-884_scripts/fx.jsonl` only pre-game fields were used for Dec 27–29 (ask, bid, game, player, class, phase, stake, potential payout). One exploratory count read `fx.y`, which is populated only for tokens up to `26DEC26`; no table uses it.

Paths below: `G` = `CLA-781_scripts/g781.jsonl`, `X` = `CLA-789_scripts/x789.jsonl`, `FX` = `CLA-884_scripts/fx.jsonl`, `S` = this directory, all under `research/claude_architect/reports/`.

## Files

| File | Rows | Built from | What |
|---|---:|---|---|
| `u944.jsonl` | 4,061 | G | Mid 0.85–0.97, width ≤ 5c; one leg per (group, date, game, entity), lowest hash. Fields: l, d, g, s, cls, m, a, y, grp, ent, hk |
| `tix944.jsonl` | 3,962 | u944 | Synthetic tickets: grp, d, type (IND / SG), K, ms, as, ys, cl |
| `t1_ticket_survival.jsonl` | 16 | tix944 | Wins, expected at mids, bias-adjusted expected, ratio, date-clustered SE, four folds |
| `t2_ticket_wf.jsonl` | 16 | tix944 | Walk-forward Brier: ask product, survival factor, leg offset, each minus mid product |
| `t3_leg_buckets.jsonl` | 36 | u944 | Class × mid band; mid 90%+ by fold |
| `t4_placed_buckets.jsonl` | 20 | X | Bucket × frozen rule status; 90%+ admitted vs dropped by period |
| `t5_cross_sport_16.jsonl` | 6 | u944 | Cross-sport one-per-game tickets, K 16 and 8, three pick rules |
| `t6_paired_ind_vs_sg.jsonl` | 5 | tix944 | Per-date IND minus SG survival residual |
| `fk944.jsonl` | 167 | FX | Per fill: n, G, X, L (in-play legs), class counts, posted, eff, lmk, lmm |
| `fk944b.jsonl` | 167 | FX | Per fill: n, G, SGD, SE, NEST, XSTAT, LNEST, L, posted, eff, lmk |
| `a1_eff_by_structure.jsonl` | 22 | fk944 | eff by period, phase, structure (stacked = half or more extras) and protected share |
| `a4_eff_posted_structure.jsonl` | 12 | fk944 | eff by period, posted band, structure (one-per-game = extras under 20%) |
| `a2_maker_price_wf.jsonl` | 8 | fk944 | Walk-forward error of M0–M6; coefficients |
| `a3_maker_price_entity_wf.jsonl` | 7 | fk944b | Walk-forward error of A–E and two knots; coefficients; feature means |
| `a5_leave_one_slate_out.jsonl` | 6 | fk944b | Model C coefficients with each slate left out |
| `a6_interaction_wf.jsonl` | 7 | fk944b | Models F–I: ln(posted) × ln(legs per game), the form from sibling pass CLA-943; walk-forward error, coefficients, leave-one-slate-out (ridge 0.01 here, 0.5 elsewhere) |
| `cla944_rule_shadow.py` | — | — | Shadow layer `cla944.rule_wf_shadow.v1`, unexecuted |
| `multiple_testing_ledger.jsonl` | 11 | — | About 195 looks in 11 families, none promoted |

## Core recipes

Hash (no price, no outcome): `def h: reduce explode[] as $c (7; (. * 31 + $c) % 1000003);` applied to `.l + "x944"`.

**u944**
```
jq -c -n 'def h: …; [inputs | select(.m != null and .w != null and .w <= 5 and .m >= 0.85 and .m <= 0.97)
 | (.l|split(":")[0]|split("-")) as $p
 | {l, d, g, s, cls, m, a: .a1, y,
    grp: (if .s=="nba" then "nba_prop" elif .s=="nhl" then "nhl_prop" else "ncaab_line" end),
    ent: (if .prop then $p[2] else .mk end), hk: ((.l + "x944")|h)}]
 | group_by([.grp, .d, .g, .ent]) | map(sort_by(.hk)|.[0]) | .[]' G > S/u944.jsonl
```

**tix944** (per group and date; `$G` = legs per game sorted by hash)
```
IND, size k: for rank r: [$G[] | .[r] | select(. != null)] | sort_by(.hk) | chunks(k)
SG,  size k: $G[] | chunks(k)
chunks(k): consecutive full blocks of k; the remainder is dropped
```

**Adjusted expectation (t1):** `d = mean(y) − mean(m)` over the legs of the ticket set; expected = Σ over tickets of Π min(0.995, m + d). SE = sqrt(Σ over dates of (wins − expected)²) ÷ expected.

**Walk-forward (t2):** test dates are the cell's dates from the fifth on. Factor = (earlier wins + 20) ÷ (earlier Σ Π m + 20). Offset = earlier Σ(y − m) ÷ (earlier legs + 200). t = mean × n ÷ sqrt(Σ over dates of (Σ diff)²).

**Fill table (fk944, fk944b)**
```
group fx by [tag, tse]; keep tickets with every ask present, stake > 0, payout > 0, tag without "TOPUP"
ap = Π a;  fm = payout / stake;  p = (1.07 − sqrt(1.1449 − 0.28/fm)) / 0.14
eff = fm × ap;  lmk = ln(ap / p);  posted = 1 / ap
G = distinct g;  E = distinct [g, (pl // series)];  SGD = E − G;  SE = n − E
L = slots with ph == "live" or lead < 0
```

**Least squares (a2, a3, a5):** normal equations with 0.5 added to the diagonal, solved by Gauss-Jordan with partial pivoting in jq (`def gj`). No intercept. Pregame tickets only (`L == 0`). Folds: train on slates strictly before the test slate; the first two slates are burn-in.

## Traps met

- `{pf, pl}` in jq builds an object from fields named pf and pl, not from `$pf` and `$pl`. The first walk-forward run failed on it.
- `from_entries` with `k`/`v` keys errored here; count the miss distribution with explicit selects.
- Fill legs can have a null ask; the ask product must skip those tickets (6 of 185 fills, and 12 top-ups removed separately).
- The mid-based maker ratio (`lmm`) is unreliable where the bid is missing, because the mid falls back to the ask. It is in `fk944.jsonl` but not used in the report.
- "Stacked" has two definitions in the outputs (half or more extras in `a1`, 20% or more in `a4`). The report says which one each table uses.
- One-leg-per-game fills exist almost only on Dec 29 and are mostly NCAAB legs. Any structure coefficient is that slate.
