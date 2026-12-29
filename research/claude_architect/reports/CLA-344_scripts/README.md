# CLA-344 scripts: foul drawing vs opponent foul rate (catalog row NCAAB-01)

Built 2026-12-27 (PT). Research only. Every program ran as an inline one-line `jq` call; Python and `jq -f` are refused in this runner, so the `.jq` files hold the bodies to paste between single quotes (no apostrophes inside). No SQLite file was opened. `data/cbb/summaries` was not read (it holds Dec 27 games); every input is an extract saved by an earlier brief, and the newest outcome used is from 2026-12-23 (NCAAB) and 2026-12-25 (NBA).

`R` below is `research/claude_architect/reports`; `S` is this folder. Use absolute paths when running.

## Files

| File | Rows | Content |
|---|---:|---|
| `g344.jsonl` | 1,730 | One row per lined D1 game with as-of foul features and realised box |
| `pl344.jsonl` | 8,175 | One row per regular player-game (5+ earlier games, 24+ minutes and 8+ points on average) |
| `kal_ncaab_src.jsonl` | 11,919 | NCAAB rows of `R/CLA-090_scripts/legs_fl.jsonl` |
| `kl344.jsonl` | 11,839 | Those legs joined to `g344` (graded, game found) |
| `team_state_asof_2026-12-23.jsonl` | 376 | Shrunk team rates after the Dec 23 slate (365 named) |
| `nba344.jsonl` | 344 | NBA twin: per-game as-of whistle feature (null before 5 games per team) |
| `kal_nba_total_src.jsonl` | 0 | Empty: the tracked-leg table has no NBA total legs |
| `shadow_cla344_legrules_replay_2026-12-21_23.jsonl` | 132 | S1 output on the last three graded slates (a replay, with outcomes) |
| `fixtures_tickets_only.json`, `fixtures_tickets.json`, `fixtures_expected.jsonl` | 10 tickets, 8 games | Ticket-lint fixtures and their expected output (10 ticket rows and 1 wave row) |
| `out_a.json` … `out_n2.json` | 1 each | Saved outputs of the eight analysis passes |
| `fork_findings.md` | | Re-run comparison and stage defects |

## Row formats

- `g344.jsonl`: `id`, `day`, `dayn` (days since 1970-01-01), `ou`, `sp` (favourite's spread, positive), `p` (market win probability of the favourite, null on 129 rows), `fav` (`h` or `a`), `won`, `fm` (favourite margin), `mres`, `tot`, `tres` (total minus close), `ot`, `neutral`, `conf`, `Lp`, `Lf` (as-of league fouls per possession and FTA/FGA), `xh`, `xa` (expected fouls drawn per possession: own `dfr` + opponent `pfr` - `Lp`), `fh`, `fa` (same for FTA/FGA), `hf`, `af` (`g`, `dfr`, `pfr`, `fo`, `fd`), `rh`, `ra` (realised `n`, `pf`, `fta`, `fga`, `pts`), `ftpF`, `ftpD` (as-of FT% of favourite and underdog).
- `pl344.jsonl`: `id`, `dayn`, `aid`, `t`, `home`, `st`, realised `min`, `pts`, `reb`, `fta`, `pf`; as-of `n`, `mm`, `pm`, `fm` (FTA per game), `pf40`; opponent `opf` (fouls committed, centred), `odr` (fouls drawn, centred), `ofd`; `isfav`, `sp`, `ou`, `it` (implied team total), `tpm` (team scoring average), `ot`.
- `kl344.jsonl`: `m`, `sd`, `gid`, `d` (tip date PT), `thr`, `lm` (last mid), `la` (last ask), `hit`, `w`, `gt` (team minus opponent expected fouls drawn; null when the team name did not match), `tfav`, `ftpT`, `ou`, `sp`, `ot`.
- S1 row (`cla344.legrules.v1`): `sport`, `game_id`, `slate`, `home`, `away`, `live_eligible` (always false), `live_block`, `feat{w, w_class, x_home, x_away, gap_fav, fav, fav_ftp, p_fav, sp, ou, g_home, g_away}`, `tags{no_over_tail, yes_over_tail, fav_ml, side}`, `class_rate_no_over{k15, k20, k25}`, `p_book` ("mid"), `replay{…}` (outcomes; replay files only).
- S2 input: `{games:[S1 rows], tickets:[{ticket_id, mode, rung, stake, legs:[{sport, game_id, leg_type, thr, close, mid, ask, protected, player}]}]}`.
- S2 ticket row (`cla344.ticketlint.v1`): `ticket_id`, `mode`, `rung`, `stake`, `verdict` (BLOCK over WARN over PASS; INFO never changes it), `findings[{code, severity, leg_idx, game_id}]`, `p_book_product`, `n_tail_legs`. Wave row (`cla344.wavelint.v1`): `wave_dollars`, `n_tickets`, `cap_share`, `exposure[{game_id, dollars, share, tickets}]`, `over_cap`, `verdicts`.

## Programs and run commands

| Program | Command | Output |
|---|---|---|
| `g_build_g344.jq` | `cat R/CLA-069_scripts/game_feats_2027.jsonl R/CLA-061_scripts/feat.jsonl \| jq -c -n '<body>'` | `g344.jsonl` |
| `a_fidelity.jq` | `jq -s -c '<body>' S/g344.jsonl` | `out_a.json` |
| `b_totals_tercile.jq` | same input | `out_b.json` |
| `b2_walkforward.jq` | same input | `out_b2.json` |
| `c_winning_side.jq` | same input | `out_c.json` |
| `f_shocks_pairs.jq` | same input | `out_f.json` |
| `e1_build_players.jq` | `cat R/CLA-069_scripts/game_feats_2027.jsonl R/CLA-069_scripts/pbp_game_2027.jsonl S/g344.jsonl \| jq -c -n '<body>'` | `pl344.jsonl` |
| `e2_player_floors.jq` | `jq -s -c '<body>' S/pl344.jsonl` | `out_e2.json` |
| `d1_real_legs_join.jq` | `cat S/kal_ncaab_src.jsonl R/CLA-164_scripts/game_ptype_feats.jsonl S/g344.jsonl \| jq -c -n '<body>'` | `kl344.jsonl` |
| `d2_real_legs_tests.jq` | `jq -s -c '<body>' S/kl344.jsonl` | `out_d2.json` |
| `t_team_state.jq` | `cat R/CLA-069_scripts/game_feats_2027.jsonl R/CLA-164_scripts/game_ptype_feats.jsonl \| jq -c -n '<body>'` | `team_state_asof_2026-12-23.jsonl` |
| `n1_nba_twin_build.jq` | `cat R/CLA-067_scripts/pg.jsonl R/CLA-078_scripts/nba_2027_ou.jsonl \| jq -c -n '<body>'` | `nba344.jsonl` |
| `n2_nba_twin_box_tests.jq` | `jq -s -c '<body>' S/nba344.jsonl` | `out_n2.json` |
| `n3_nba_real_total_legs.jq` | `cat R/CLA-090_scripts/legs_fl.jsonl S/nba344.jsonl \| jq -c -n '<body>'` | printed only: 0 NBA total legs in the table |
| `s1_legrules.jq` | `cat R/CLA-164_scripts/game_ptype_feats.jsonl S/g344.jsonl \| jq -c -n '<body>'` | shadow replay file |
| `s2_ticketlint.jq` | `jq -c '<body>' S/fixtures_tickets.json` | `fixtures_expected.jsonl` |

`kal_ncaab_src.jsonl` is `grep -h` for the NCAAB sport tag over `R/CLA-090_scripts/legs_fl.jsonl`. `fixtures_tickets.json` is the eight fixture games from the replay file (with `replay` removed) plus the tickets of `fixtures_tickets_only.json`.

## What ran and what did not

- Ran: every program above, inline. Passes a, b, b2, c, f, e2, d2 and n2 were run twice (main thread, then this packaging pass) with identical output. S2 ran on the fixtures; all ten verdicts match the design.
- Did not run: any Python. No port and no parity test exist. `n3` returned an empty set. S1 has no pre-game adapter, so it has only been run as a replay over graded slates.
- Known defects and their size: `fork_findings.md` (quote-width float comparison, two empty-box games on Nov 27, FT% tercile drift, team-name join coverage, null FT% branch).

## Notes for reuse

- jq `//` treats `false` as missing; test booleans with `== true` or `!= true`.
- Keep the substrings `git` and `env` out of inline jq programs in this runner, and keep each call under about 10,000 characters.
- Day numbers: 20780 is 2026-11-23, 20788 is 2026-12-01, 20810 is 2026-12-23.
