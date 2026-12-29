# CLA-402 scripts

Worker 3, 2026-12-27. Follow-through on CLA-365. `python3` was refused in this runner, so every number came from single-line inline `jq`; `cla402_rules.py` is an **unexecuted** spec. No database was opened. No result for a game dated 2026-12-27 or later was read (inputs end Dec 22 to Dec 26).

All paths below are relative to `research/claude_architect/reports/`.

## Inputs (all pre-existing extracts)

| File | Rows | Window | Used in |
|---|---|---|---|
| `CLA-365_scripts/uleg.jsonl` | 3,539 unique (day, leg) | Nov 30 – Dec 26 | Q1, Q2, Q9, Q10 |
| `CLA-361_scripts/tickets.jsonl` | 162 graded tickets | Nov 30 – Dec 26 | Q6, Q7, Q8 |
| `CLA-084_scripts/g_2026.jsonl`, `g_hist.jsonl` | 600 / 3,935 NHL games | 2026-27 to Dec 22; 2023-24 to 2025-26 | Q3 |
| `CLA-085_scripts/nba_wf_legs.jsonl` | 2,352 legs (147 games × 16) | Nov 16 – Dec 25 | Q4 |
| `CLA-088_scripts/legs_all.jsonl` | 1,040 graded 16-slip legs | Oct 21 – Dec 25 | Q5 |
| `CLA-103_scripts/panel_trk.jsonl` | 25,712 tracked legs | Dec 3 – Dec 25 | Q11 |

## Programs

Common clustered-SE helper (paste in front of each program that uses `cl`):

```
def cl: (length) as $n | (map(.y-.a)|add/$n) as $gap | (group_by(.g) | map({n:length, s:(map(.y-.a)|add)})) as $G | ($G|length) as $g | {n:$n, games:$g, hit:((map(.y)|add/$n*1000|round)/10), ask:((map(.a)|add/$n*1000|round)/10), gap:(($gap*1000|round)/10), se:(if $g>1 then ((($g/($g-1))*($G|map(pow(.s-.n*$gap;2))|add)|sqrt)/$n*1000|round/10) else null end)};
```

- **Q1 team tails by series.** `jq -s -c '<cl>; map(select(.sp!="cbb" and (.cls=="TAIL_NO" or .cls=="TOTAL_YES" or .cls=="TEAM_YES") and .a>=0.85 and .a<=0.955)) | map(. + {fam:(.k|split("-")[0]|sub("^KX(NBA|NFL|NHL)";"")), side:(.k|split(":")[1])}) | group_by([.sp,.fam,.side])[] | {key:"\(.[0].sp) \(.[0].fam) \(.[0].side)"} + cl' CLA-365_scripts/uleg.jsonl`
- **Q2 same, by fold** (F1 ≤ Dec 12), grouped SPREAD / GAME / TOTALS (TOTAL + TEAMTOTAL).
- **Q3 NHL tail rates.** Per month: `group_by(.d[0:7])`, counts of `tot >= 10, 11, 12`, filtered `d <= "2026-12-26"`; per season on `g_hist.jsonl`; per rung `k`: share of `tot < k`.
- **Q4 NBA line-relative tails.** `group_by([.fam,.k])` → n, hit, mean `p0`, Brier vs `p0`, per-fold hit.
- **Q5 Dabble walk-forward.** For each date from the 4th: offset per league × side = Σ(hit − pf)/(n + 50) over strictly earlier dates; arms raw `pf`, fixed (NBA less − 0.05), adaptive (`pf + offset`, clipped [0.01, 0.99]); Brier per cell.
- **Q6 fill ÷ posted by posted bucket.** posted = exp(Σ −ln ask); fill = 1/`P`; buckets < 25, 25–100, 100–300, 300–1,000, 1,000–3,000, 3,000+.
- **Q7 target attainment.** Counts of fill ≥ 100 / 250 / 500 / 1,000 per posted bucket.
- **Q8 grid check.** `P × 10000` within 0.01 of an integer → 161 / 162.
- **Q9 reuse.** `group_by(r bucket)` with `cl`; then class × day composition for r 3–4.
- **Q10 K1 evidence.** `TEAM_YES`, ask 0.80–0.955, ex-NCAAB.
- **Q11 tracked player YES floors vs mid.** `panel_trk.jsonl`, ex-NCAAB, `fam` starts with `player_`, `sd == "yes"`, ask 0.85–0.995; folds split Dec 15/16; bands 85–90 / 90–96 / 96–98 / 98+; gap vs `m`, game-clustered.

## Golden values

- Q1: team tails 144 legs, 50 games, 93.1% vs 89.5% (+3.6, SE 2.5): reproduces CLA-365. SPREAD 55 legs / 31 games −0.2 (4.9); TOTAL 67 / 43 +4.3 (3.0); TEAMTOTAL 19 / 7 +11.3; ex-SPREAD 89 / 46 +5.9 (2.3). NHL SPREAD NO 12 legs 75.0% vs 90.5%; NHL TOTAL NO 18 legs 94.4% vs 91.1%.
- Q2: TOTALS F1 +5.9 (4.2, 15 games), F2 +5.8 (3.0, 30 games). SPREAD F1 +10.5 (7 games), F2 −3.9 (6.3, 24 games).
- Q3: NHL 2026-27 NO Over 9.5 / 10.5 / 11.5 = 92.3 / 94.2 / 98.2 (600 games). December: 90.3 / 92.7 / 97.0 (165). Three-season prior: 92.6 / 95.3 / 98.6.
- Q4: NBA NO Over +25 95.2% (pred 92.4), +30 97.3%; YES Over −25 94.6% (Nov block 89.7%), −30 96.6%.
- Q5: test from Oct 31, 851 legs, 34 dates. Brier raw 0.2100, fixed 0.2099, adaptive 0.2120. NBA less test cell 309 legs 64.1% vs 66.7%.
- Q6: fill ÷ posted medians 1.00 / 0.73 / 0.68 / 0.62 / 0.48 / 0.13.
- Q7: fill ≥ 1,000 on 7 of 44 tickets posted ≥ 1,000 (3/23, 2/11, 2/10).
- Q9: reuse r1 +1.0 (0.8), r2 −0.3 (1.8), r3–4 −5.0 (1.8), r5+ +3.5 (3.0).
- Q11: 96–98c F1 37/37 (mid 95.6), F2 35/38 (mid 95.5, gap −3.4, SE 4.5).

## Multiple-testing ledger (this run)

163 cells read: Q1 22, Q2 6, Q3 21, Q4 64 (replication of CLA-085, not new selection), Q5 23, Q6 6, Q7 7, Q9 4 + 22 composition rows (descriptive), Q10 2, Q11 8. No variant was selected for promotion. Largest clustered |z|: ex-spread team tails +2.6; reuse r3–4 −2.8 (confounded with banned classes).
