# CLA-354 scripts: leg-selection rules, velocity and spin decline (MLB-05)

Report: `../cla-354_leg_selection_rules_velocity_and_spin_decline.md`. Shadow and research only.

## What ran and what did not

- **Ran (2026-12-27, parallel runner):** seven inline `jq -s` passes. `python3` is refused in this runner. The program bodies are saved in `pass_programs.md` (copied from the executed commands, not re-run from that file); each pass is also described below.
- **Never executed:** the Python draft in section 7.2 of the report.
- No SQLite database was opened. No result for a game on or after 2026-12-27 was read.

## Inputs (read-only, under `research/claude_architect/reports/`)

| Short | Path |
|---|---|
| EV | `CLA-259_scripts/ev.jsonl` (19,174 starts 2023–2026; `d3`, `pkbf`, `pbf`, `pouts`, `k`, `bf`, `outs`, `runs`) |
| KL | `CLA-259_scripts/legs259.jsonl` (28,034 real 2026 Kalshi strikeout quotes; `rung`, `bid`, `ask`, `mid`, `y`, `d3`) |
| GF | `CLA-121_scripts/feat.jsonl` (6,352 games 2023–2025; `pk`, `hp`, `ap`, `hs`, `as`, `tot`, `tl`, `tp`, `mlc` = home closing win probability) |
| SS | `CLA-259_scripts/starts_slim.jsonl` (names) |

## Shared definitions

- Class from `d3`: null `MISS`; `<= -1` `DN10`; `<= -0.5` `DN05`; `< 0.5` `FLAT`; `< 1` `UP05`; else `UP10`. Test null first: in jq `null <= -1` is true.
- Poisson tail: `P(K >= r) = 1 - sum_{i<r} exp(-lam) lam^i / i!`, `lam = pkbf * pbf`.
- Pitcher-clustered SE of a mean: square root of the sum over pitchers of (sum of deviations) squared, divided by n.

## Passes and outputs

| Output | Input | What it computes |
|---|---|---|
| `res_p1_floor_bands.json` | EV | Stacked rungs 2..8 with baseline >= 0.85: hit, expected, residual, clustered SE by period (2023–2025, 2026) x band x class (`band`), by period x class (`all85`), by star tier (`pkbf >= 0.27`) x class (`star`); per-start outcomes by period x class (`starts`: strikeout, batters-faced and outs residuals, under 12 outs, 15+ and 18+ outs, 4+ and 5+ runs) |
| `res_p2_independence.json` | EV | Games with two starters: correlations of strikeout residuals, runs, outs; primary floor = highest rung with baseline >= 0.85; both-hit rate and correlation on pairs; per-date variance ratio of summed floor residuals against the binomial sum (all floors, and centred on starters with a reading) |
| `res_p3_game_legs.json` | EV + GF (joined on game and pitcher id) | Home win minus `mlc` by home/away class and slope on `d3` home minus away; over rate, mean total minus close, NO Over at `floor(tl + 3/4/5)`, YES Over floor at `floor(tl - 4)` by decliner and gainer counts; correlation of primary floor hit with team win and with the tail legs |
| `res_p4_real_quotes.json` | KL | YES floors (ask >= 0.85) by class and by band; right-tail YES (ask 0.02–0.25) by class and by half season; NO ceilings (1 - bid >= 0.85) by class; per-date pitcher supply; same-game pairs of tightest floors; tightest against next-safer rung for pitcher-games with two floor rungs |
| `res_p5_rule_forward.json` | KL | Eligible (`d3` present and above -0.5) against excluded: hit, ask, mid, Brier with mid and ask, difference in hit minus ask with clustered z, by month, eligible by band |
| `res_p6_star_quotes.json` | EV + KL (joined on game and pitcher id for `pkbf`) | YES floors (ask >= 0.85) by star tier x eligibility; star floors by rung; the decliner safer-rung cell with a clustered SE |
| `example_slate.jsonl` | SS + KL | First date from August 2026 with at least 3 decliners, 2 gainers, 1 no-read and 20 pitchers with a floor (2026-08-05); one row per pitcher with `[rung, bid, ask, result]` for rungs at ask >= 0.80 or <= 0.25 |

## Traps met

- `add / length` on an empty cell divides null by zero and aborts the whole pass; guard with `if length > 0`.
- CLA-259's on/off `flag` and this brief's class can disagree (the flag also uses the one-start change, and some null-`d3` rows carry flag `NONE`). The class here uses `d3` only.
- The quote extract has no ticker field, so `*PROT` status of the 2026 quotes cannot be checked from it.
- A compound shell command that includes `python3` is refused as a whole, including the parts before it.
