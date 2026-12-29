# CLA-253 — possession length and transition frequency: prototype

Report: `../cla-253_implementation_prototype_possession_length_and_transition_fr.md`
Catalog row: NCAAB-05 (`research/discovery/niche_micro_stats_catalog.md`). Sports: NBA and NCAAB only.

**Status: shadow only.** Every output row carries `prob_adjustment: 0` and `shadow_only: true`. Nothing here changes a
leg probability, a stake (all stakes stay at $0 for this feed) or a builder decision. No lead was confirmed on the
Dec 26 forward day (report §7).

## What ran and what did not

| Item | State |
|---|---|
| The five jq stage programs, run as inline single-line `jq` text | **Ran.** All numbers in the report come from these runs. |
| The saved `stage_*.jq` files, run from disk | **Not run.** The runner refuses `jq -f` and refuses command substitution, so the files could not be re-executed after saving. They hold the program text as executed inline; re-check them against `tests/out_stage_*.jsonl` before relying on them (commands below). |
| `poss_transition.py`, `test_poss_transition.py` | **Never executed.** Python is refused in the runner. Treat as an unverified port until `python3 poss_transition.py --selftest tests` and the unit tests pass. |
| Fixture assertions (inline jq) | 32 of 32 passed: 13 on stage A, 19 on stages B to E. |

## Files

Programs
- `stage_a_possessions.jq` — one ESPN summary JSON → `tg` rows (team-game possessions) and, for NBA, `pg` rows (player-game shots and points, split by transition).
- `stage_b_asof.jq` — `jq -s` over stage A rows plus `target`/`ptarget` rows → the same rows with `L` (league as-of) and `a` (as-of features). State is updated only after a slate has been emitted, so every feature uses strictly earlier slates.
- `stage_c_shadow.jq` — `jq -s` over stage B rows → `cla253.poss.v1` rows (`game_side`, `player`) for scoreboard targets (`src: "sb"`) and forecast players (`src: "fc"`).
- `stage_d_leg_join.jq` — `jq -n`, stage B rows then graded legs → legs with a `p` block of pre-game features.
- `stage_d_postmortem.jq` — `jq -n`, stage A rows then joined legs → `cla253.poss.pm.v1` rows.
- `stage_e_leg_annotate.jq` — `jq -s` over shadow rows plus candidate legs → `cla253.poss.leg.v1` rows for the pre-bet audit.
- `poss_transition.py` — Python port of all stages (`stage_a`, `stage_b`, `stage_c`, `annotate_legs`, `postmortem`, `--selftest`).
- `test_poss_transition.py` — unittest cases (stage A hand values, as-of rule, flags, `*PROT` rule, Dabble 16-leg rule, post-mortem tags, comparison with the jq goldens).

Data built from disk
- `stage_a_nba.jsonl` (688 `tg` + 7,221 `pg`), `stage_a_ncaab.jsonl` (5,494 `tg`).
- `targets_nba.jsonl`, `targets_ncaab.jsonl` — upcoming games (scoreboards for Dec 26/27 NBA, Dec 27/28 NCAAB), replay targets, forecast players.
- `stage_b_nba.jsonl`, `stage_b_ncaab.jsonl`.
- `shadow_poss_nba_2026-12-27.jsonl` (24 `game_side` + 424 `player`), `shadow_poss_nba_2026-12-26.jsonl`, `shadow_poss_nba_all.jsonl`, `shadow_poss_ncaab_2026-12-27.jsonl` (8), `shadow_poss_ncaab_2026-12-28.jsonl` (72), `shadow_poss_ncaab_all.jsonl`.
- `legs253.jsonl` (13,174 NBA legs with pre-game features), `pm253.jsonl` (13,174 post-mortem rows), `leg_audit_nba_2026-12-26.jsonl` (265 annotated legs).

Tests (`tests/`)
- Inputs: `fixture_summary_nba.json`, `fixture_summary_ncaab.json`, `fixture_rows.jsonl`, `fixture_legs_prebet.jsonl`, `fixture_legs_graded.jsonl`.
- Expected outputs from the inline jq runs: `out_stage_a.jsonl`, `out_stage_b.jsonl`, `out_stage_c.jsonl` (`built_at_utc` removed), `out_stage_d1.jsonl`, `out_stage_d.jsonl`, `out_stage_e.jsonl`.

## Run order (normal shell)

```
S=research/claude_architect/reports/CLA-253_scripts
jq -c -f $S/stage_a_possessions.jq data/raw/nba_v2/summary/*.json > $S/stage_a_nba.jsonl
jq -c -f $S/stage_a_possessions.jq data/cbb/summaries/*.json      > $S/stage_a_ncaab.jsonl
cat $S/stage_a_nba.jsonl $S/targets_nba.jsonl | jq -c -s -f $S/stage_b_asof.jq > $S/stage_b_nba.jsonl
jq -c -s -f $S/stage_c_shadow.jq $S/stage_b_nba.jsonl > $S/shadow_poss_nba_all.jsonl
cat $S/shadow_poss_nba_2026-12-27.jsonl legs.jsonl | jq -c -s -f $S/stage_e_leg_annotate.jq
cat $S/stage_b_nba.jsonl graded_legs.jsonl | jq -c -n -f $S/stage_d_leg_join.jq > $S/legs253.jsonl
cat $S/stage_a_nba.jsonl $S/legs253.jsonl  | jq -c -n -f $S/stage_d_postmortem.jq > $S/pm253.jsonl
```

Re-check the saved files against the goldens (each should print nothing):

```
T=$S/tests
jq -c -f $S/stage_a_possessions.jq $T/fixture_summary_nba.json $T/fixture_summary_ncaab.json | diff - $T/out_stage_a.jsonl
jq -c -s -f $S/stage_b_asof.jq $T/fixture_rows.jsonl | diff - $T/out_stage_b.jsonl
jq -c -s -f $S/stage_c_shadow.jq $T/out_stage_b.jsonl | jq -c 'del(.built_at_utc)' | diff - $T/out_stage_c.jsonl
cat $T/out_stage_c.jsonl $T/fixture_legs_prebet.jsonl | jq -c -s -f $S/stage_e_leg_annotate.jq | diff - $T/out_stage_e.jsonl
python3 $S/poss_transition.py --selftest $T
cd $S && python3 -m unittest test_poss_transition -v
```

The input order for the two stage D goldens was not recorded; if the D commands above do not reproduce
`out_stage_d1.jsonl` / `out_stage_d.jsonl`, treat the inputs as the open question, not the program.

Target rows (inputs to stage B) have this shape:
`{"r":"target","src":"sb","sport":"NBA","g":"<espn id>","dt":"<tip ISO>","slate":"YYYY-MM-DD","t":"HOU","tid":"10","opp":"CLE","otid":"5","ha":"home","ou":null,"spr":null}`
`{"r":"ptarget","src":"fc","sport":"NBA","g":"<espn id>","slate":"…","id":"<athlete id>","nm":"…","t":"HOU","tid":"10","opp":"CLE","otid":"5","ha":"home","dt":"…","inj":null,"pm":34.1,"asof":"…"}`

## Checks that were run (inline jq)

- Stage A NBA vs CLA-163 `nba_tg.jsonl`: 688 of 688 team rows equal on possessions, transition counts and possession seconds; reconstructed points equal the final score on 688 of 688.
- Stage A NCAAB vs CLA-069 `pbp_game_2027.jsonl`: 5,493 of 5,493 shared rows equal; points equal the score on 5,488 of 5,494.
- Stage B vs CLA-163 leg features: 13,174 of 13,174 legs joined, largest gap 1.1e-14.
- Leak check on shadow rows: 0 rows with a source game at or after tip.
- Results of the walk-forward tests are in report §6 and §7.

## Traps

- `poss_exp` runs low against regulation possessions (NBA about 2.0, NCAAB about 1.4). Use it to rank games, not as a level.
- The NBA rank flags need all 30 teams ranked (`n_ranked == 30`); early-season rows carry no rank flag.
- The NCAAB flag fires on about 46% of lined games and its contrast vanishes at one leg per game (z 0.05). It is not a filter.
- NBA summaries stop at Dec 25 (none for Dec 22 to 24 or Dec 26), so most Dec 27 rows are `OK_STALE`.
- Python port: rank ties are broken by first-seen order, which may differ from jq `to_entries` order. `r4` rounds half away from zero to match jq `round`.
- Stage E checks standing rules only for the leg it is given: `*PROT` on every Kalshi YES player prop, and exactly 16 legs on a Dabble slip. It does not pick replacements.
