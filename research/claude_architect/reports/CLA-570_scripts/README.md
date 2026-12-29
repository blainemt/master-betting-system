# CLA-570 scripts: BUM cross-sport transfer as official *accuracy* graded on replay labels

Run 2026-12-28 by Claude Architect Worker 3. Only inline `jq` was available: `python3` needed approval and was not run. Every number in the report comes from the jq programs below. `cla570_crew_accuracy_shadow.py` is a Python port that has **never been executed**. The jq programs are the reference implementation.

Holdout: games are filtered to a Pacific date before 2026-12-27, where Pacific date = UTC start minus 8 hours. No result from Dec 27 or later was used.

## Files

| file | rows | content |
|---|---|---|
| `nba_ch570.jsonl` | 306 | first pass over `data/raw/grading/espn_nba_*.json` only (superseded) |
| `nba_ch570_all.jsonl` | 454 | NBA 2026-27 games, `grading/espn_nba_*` plus `nba_v2/summary/*`, deduplicated by gid. Fields: refs (lowercase letters only), `err` = challenges whose text says the team *retains* its timeout (call overturned, so the crew erred), `ok` = challenges where the team was *charged* a timeout (call stood), `ty` = number of ESPN challenge-outcome events |
| `ncaab_ch570.jsonl` | 2,761 | NCAAB 2026-27 (`data/cbb/summaries/*.json`), same fields |
| `nba_asof570.jsonl` | 447 | as-of crew accuracy: `acc = p_asof − crew_share`, where crew_share is the mean over referees of `(e + 30·p)/(n + 30)` using games strictly before the Pacific date. Positive means the crew was overturned less than the league |
| `join570.jsonl` | 2 rows | row `kind:game` holds 411 games with as-of centred z and `e` (points − ESPN close, from CLA-541 `nba_g541`). Row `kind:legs` holds 8,899 real Kalshi NBA legs, Dec 3–25 (CLA-541 `legs541_nba`), with `z`. **This leg array is the shadow leg table** (schema below) |
| `shadow_cla570_games.jsonl` | 411 | schema `cla570.crew_accuracy.game.v1` |
| `cla570_crew_accuracy_shadow.py` | — | Python port of stages A–D (never executed) |

## Label trap (important)

ESPN's play **type** ids for coach's challenges are **swapped in NCAAB**. Type 216 "Coach's Challenge (Stands)" carries the text "(Overturned) … retains its timeout", and type 215 "(Overturned)" carries "(Upheld) … charged with a timeout". In NBA the type ids and the text agree. Always label from the play text: `retain` means an overturn, `charged` means the call stood. NBA type 214 "Supported" and type 216 "Stands" both mean the call stood. Type 277 "replaycenter" and the bare type 213 "Challenge" carry no outcome.

## Programs (paste inline; jq -f is refused in the runner)

**A. NBA game table**
```
cat data/raw/grading/espn_nba_*.json data/raw/nba_v2/summary/*.json | jq -c '(.header.competitions[0]) as $c | [.plays[]? | select((.text // "") | test("(?i)challenge")) | (.text|ascii_downcase)] as $X | {gid: $c.id, dt: $c.date, refs: [.gameInfo.officials[]? | .displayName | ascii_downcase | gsub("[^a-z]"; "")], err: ($X | map(select(test("retain"))) | length), ok: ($X | map(select(test("charged"))) | length), ty: ([.plays[]? | select(.type.id == "215" or .type.id == "216" or .type.id == "214")] | length), h: ([$c.competitors[] | select(.homeAway == "home") | .team.abbreviation] | first), a: ([$c.competitors[] | select(.homeAway == "away") | .team.abbreviation] | first), done: $c.status.type.completed}' | jq -s -c 'group_by(.gid) | map(max_by(.ty)) | .[]' > nba_ch570_all.jsonl
```
NCAAB uses the same program over `data/cbb/summaries/*.json`, without h, a and ty, plus `np: (.plays|length)`.

**B. Dispersion with a permutation placebo.** Expand the games into one row per challenge `{refs, y}`, then compute chi² = Σ over referees with n ≥ 10 (NCAAB n ≥ 8) of (e − n·p)² / (n·p·(1−p)). The placebo shuffles y across challenges with an LCG key, `(i·1103515245 + k·12345 + 7) % 2147483648 · (k+3) % 1000003`, keeping every crew's assignment fixed. NBA uses 200 shuffles and NCAAB 100. See the report, section 4.1, for the full program.

**C. As-of index.** Group by Pacific date. Each crew is scored from the state *before* its date, then the state is updated. Shrinkage is K = 30 challenges toward the as-of league share.

**D. Joins and tests.** Centre and scale z with mean and SD over rated games on strictly earlier dates (at least 30 games). Join to `nba_g541.e` and to `legs541_nba`. Tests:
- slope of (hit − mid) on centred z, with game- and date-clustered SEs
- terciles at ±0.4307
- a cyclic shift of z over date-ordered games (72 shifts)
- walk-forward one-parameter logit shift c (8 Newton steps), fitted on dates before d and applied to d

## Shadow leg schema `cla570.crew_accuracy.leg.v1`

`{schema, gid, d, mk, side, thr, player, mid, ask, hit, acc_z, nmin, tier ∈ {LOW_ACC, MID_ACC, HIGH_ACC} at ±0.4307, shadow_logit_shift: 0, weight: 0, thin_prior: nmin < 10}`.

The runner refused every redirect of this projection, apparently on any `<` or `if` inside the program combined with `>`. Generate it from `join570.jsonl` `.L[]` with the Python port or an interactive session.

## Golden values (for parity tests)

- NBA, pre-Dec 27: 447 games, 726 labelled challenges, 474 overturned, p = 0.65289. 74 referees with n ≥ 10. chi² 81.068. Placebo mean 69.77, SD 13.63, share ≥ obs 0.23.
- LOO r: err count 0.1046, challenge count 0.0934, share 0.0804 (392 games).
- NCAAB: 2,699 games (973 with a challenge), 1,235 challenges, p = 0.60081. 176 refs with n ≥ 8. chi² 164.14. Placebo 174.68 ± 18.20, share ≥ 0.72.
- Legs at mid ≥ 0.85: n 4,008, 73 games, 15 dates. Slope +0.6276 pp/SD, game-clustered SE 0.3607, date-clustered SE 0.3525. Terciles +0.097 / +0.554 / +1.925 pp. Placebo SD 0.3948, share ≥ 0.0139.
- Walk-forward (10 days, 3,162 legs): Brier at mid 0.0757980, with shift 0.0757351. Better on 8 of 10 days. c from 0.040 to 0.078.
- Game level (308 games with e): r(z, e) 0.0235, r(z, |e|) 0.0271.
- NFL: 80 games, 20 referees, 119 labelled reviews, p 0.672. 16 refs with n ≥ 3, chi² 13.87.
- NCAAF: 314 games, 0 with officials, 0 "reversed" plays.
