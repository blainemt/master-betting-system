# CLA-580 scripts — follow-through on CLA-548 (GB-145 "Findings" cross-sport transfer)

Worker 3, 2026-12-28. All numbers come from inline `jq -s -c '<program>' <files>` runs from
`research/claude_architect/reports/`. In this runner `python3`, `jq -f`, `jq --arg` used inside the
program and `jq --slurpfile` all needed approval, so split dates are hard-coded and two-file joins
pass both files to one `jq -s` and separate the rows by field (`pk` = weather row).
No SQLite, no network, no RFQs, no orders. Every input row is dated 2026-12-26 or earlier.

| File | What |
|---|---|
| `f1_rung_sweep.jq` | F1 program as run (all tail × margin rung pairs, tiers 0.85/0.90/0.95, game-clustered z) |
| `results.json` | Every F1–F5 number quoted in the report |
| `cla580_count_coupling_lint.py` | Shadow lint: Poisson (NHL) / negative-binomial (MLB) joint for same-game tail × margin NO pairs, κ-shrunk; Protected P(≤1 miss) and P(all hit) deltas; schema `cla580.count_coupling.v1`. **Unexecuted**; `--selftest` asserts the golden values below |

Inputs: `CLA-543_scripts/legs_{mlb,nba,ncaab,ncaaf,nfl,nhl}.jsonl`, `CLA-086_scripts/mlb_wx_clean.jsonl`,
`CLA-264_scripts/panel_cls.jsonl`, `CLA-453_scripts/legs453.jsonl`.

Programs other than F1 (paste inline):

- F2 Poisson lift: `def pmf(l; n): [range(0; n)] | reduce .[] as $i ([]; . + [ (if $i == 0 then (0 - l | exp) else (.[-1] * l / $i) end) ]);` then
  sum the 30×30 grid of `ph[h]*pa[a]` with `t=h+a`, `d=h-a`; lift = P(t≥tmin ∧ d≥k) / (P(t≥tmin)·P(d≥k)).
- F2 NB: `def nb(mu; r; n): ... pow(r/(r+mu); r) ... .[-1]*($i-1+r)/$i*mu/(r+mu)`; r = 3, μ = 8.6 × (0.54, 0.46), TN k → tmin = 9 + k.
- F2 walk-forward κ: κ_train = (O − E_indep)/(E_model − E_indep) on the train half; scored on the test half.
- F3: weather buckets (roof → wind out ≥ 8 → wind in ≤ −8 → T < 70 → T > 78 → mild); cross-game ρ = Σ_d(S_d² − Σe²)/Σ_d(N_d² − N_d) ÷ mean p(1−p), z = Σc_d/√Σc_d².
- F4: `panel_cls` TIGHT, ask 0.95–0.999, halves Dec 3–14 / Dec 15–26, game-clustered z.
- F5: `legs453` TAIL_TOTAL_NO × ALT_SPREAD_NO (no TEAMTOTAL) grouped by ticket×game and by game (unique tickers; mid null or 0.5 dropped).

Golden values (a port must reproduce): NHL Poisson λ 3.2/2.9, T ≥ 10, home by 4+ lift 2.12 (away 2.04);
MLB NB T ≥ 15, fav by 7+ lift 3.22; six independent 0.92 legs P(≤1 miss) 0.92271; NHL TA9 0.925 + HN4 0.905
+ four 0.92 legs: independent 0.91988, full Poisson 0.91615, κ 0.56 ≈ 0.9178; bracket pair 0.92570.
