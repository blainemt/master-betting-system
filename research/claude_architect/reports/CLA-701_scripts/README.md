# CLA-701 scripts: implementation prototype, follow-through on CLA-676 (booster engine x live/sharp, pass 2)

All analysis is in read-only, one-line jq programs over JSON/JSONL files already on disk. There was no SQLite, no network, no orders and no RFQs, and no production file was edited. **Python was never executed**: `python3 -c "print(1)"` needed approval in this runner. `cla701_gate_v3.py` and `test_cla701_gate_v3.py` are desk-checked against the jq outputs only.

**Holdout.** Every graded row is from a game before Dec 27, 2026:
- The `st_a` and `st_c` selects use `d < "2026-12-27"`.
- `paths.jsonl` itself stops at Dec 26.
- The CLA-676 pool panel (Dec 26 to Dec 28 builds) was read for quotes only in `t4` and `t5`.

**Clock.** In `CLA-675_scripts/paths.jsonl`, `t` and `tip` are PT wall-clock parsed as UTC (true epoch minus 28,800 s; CLA-686). Leads are therefore correct, and the UTC hour of `t` is the Pacific hour, which `win` relies on.

Abbreviations: `R` = `/workspace/master-betting/research/claude_architect/reports`, `S` = `R/CLA-701_scripts`. All commands were run with full absolute paths.

## Inputs

| File | Use |
|---|---|
| `R/CLA-675_scripts/paths.jsonl` (32,356 legs, Dec 3–26, graded `y`) | anchor-window, hold→release, NCAAB G8 lab |
| `R/CLA-676_scripts/panel_v.jsonl` (24,577 pool rows, 88 builds, v1 verdicts) | switch anatomy, wave split exposure (quotes only) |
| `R/CLA-701_scripts/desk_check_cla676_port.md` | 22 defects in the CLA-676 port; v3 fixes them |

## Outputs

| File | Rows | What |
|---|---|---|
| `st_a_anchor_paths.jsonl` | 5,492 | NBA/NHL YES player-prop legs (anchor proxy; CLA-303 PROT mid = standard mid): first eligible window and mid, last quote, first ask ≥ 96¢ candidate, held/released, wait, 08:00 reconfirmation |
| `st_c_ncaab_no_cp.jsonl` | 3,272 | NCAAB total NO rungs: snapshots at T−360, T−180, T−60 min and last pre-tip (latest quote at or before each) |
| `st_c_g8_games.jsonl` | 612 | one row per NCAAB game with ≥ 1 eligible rung at last: picks under maxmid (`mx`), minmid (`mn`), ticker-first (`tf`), lock at T−3h (`lock`), 1¢ hysteresis (`hy`), plus non-chosen siblings |
| `t1_anchor_window.json`, `t1b_anchor_pre_post08.json` | — | G1b / F8 |
| `t2_hold_release.json`, `t2b_hold_width_halves.json` | — | F3 hold→release with outcomes |
| `t3_g8_rules_ncaab_lab.json`, `t3b_prod_maxask_rule.json` | — | G8 rule comparison (F7 lab) |
| `t4_panel_switch_anatomy.json`, `t5_wave_split_exposure.json` | — | pool switch anatomy and split exposure across three Dec 27 waves |
| `desk_check_cla676_port.md` | — | desk check of `CLA-676_scripts/cla676_gate_v2.py` (22 defects) |
| `cla701_gate_v3.py` | — | gate v3 prototype (unexecuted) |
| `test_cla701_gate_v3.py` | — | unittest file (unexecuted) |
| `fx_paths.jsonl` | 10 | synthetic CLA-675-style rows (see Fixtures) |
| `fx_st_a_expected.jsonl`, `fx_st_c_expected.jsonl`, `fx_g8_expected.jsonl` | 4, 5, 2 | jq stage outputs on the fixtures (parity targets) |

## Programs (bodies saved verbatim in the `.jq` files; paste inline, single-quoted)

`jq -f` is refused in this runner. Each `.jq` file holds exactly the program body that was run. It has no comments, because a comment line breaks an inline paste.

| Program | Command form | Input → output |
|---|---|---|
| `st_a_anchor_paths.jq` | `jq -c '<body>' R/CLA-675_scripts/paths.jsonl > S/st_a_anchor_paths.jsonl` | 32,356 → 5,492 |
| `t1_anchor_window.jq` | `jq -s -c '<body>' S/st_a_anchor_paths.jsonl > S/t1_anchor_window.json` | |
| `t1b_anchor_pre_post08.jq` | `jq -s -c '<body>' S/st_a_anchor_paths.jsonl > S/t1b_anchor_pre_post08.json` | |
| `t2_hold_release.jq` | `jq -s -c '<body>' S/st_a_anchor_paths.jsonl > S/t2_hold_release.json` | |
| `t2b_hold_width_halves.jq` | `jq -s -c '<body>' S/st_a_anchor_paths.jsonl > S/t2b_hold_width_halves.json` | |
| `st_c_ncaab_no_cp.jq` | `jq -c '<body>' R/CLA-675_scripts/paths.jsonl > S/st_c_ncaab_no_cp.jsonl` | → 3,272 |
| `st_c_g8_games.jq` | `jq -s -c '<body>' S/st_c_ncaab_no_cp.jsonl > S/st_c_g8_games.jsonl` | → 612 |
| `t3_g8_rules_ncaab_lab.jq` | `jq -s -c '<body>' S/st_c_g8_games.jsonl > S/t3_g8_rules_ncaab_lab.json` | |
| `t3b_prod_maxask_rule.jq` | `jq -s -c '<body>' S/st_c_ncaab_no_cp.jsonl > S/t3b_prod_maxask_rule.json` | |
| `t4_panel_switch_anatomy.jq` | `jq -s -c '<body>' R/CLA-676_scripts/panel_v.jsonl > S/t4_panel_switch_anatomy.json` | |
| `t5_wave_split_exposure.jq` | `jq -s -c '<body>' R/CLA-676_scripts/panel_v.jsonl > S/t5_wave_split_exposure.json` | |

The fixture outputs came from the same `st_a`, `st_c` and `st_c_g8` bodies, run on `S/fx_paths.jsonl` (and on `S/fx_st_c_expected.jsonl` for G8).

## Check values (as printed)

**t1 (anchor-eligible = ask ≥ 0.96, width ≤ 4¢; first eligible window):**
- Rows 5,492 (NBA 5,431, NHL 61). Ever eligible: NBA 189, NHL 0.
- By first window: prior 51 (hit 0.9608, mid 0.9513, +0.95 pp); game day before 08:00 49 (0.9184 vs 0.9545, −3.61 pp, SE 3.76); 08–12 48 (+0.60); 12–15 22 (1.000 vs 0.9589); 15+ 19 (−0.79).
- F8: 20 of 189 eligible legs (18 of 79 players) were eligible only before 08:00. They hit 0.85 against 0.9465 at first eligibility (−9.65 pp, SE 6.86) and against 0.9303 at the last quote.

**t1b:**
- First eligible before 08:00: 100 legs, −1.28 pp (SE 2.23). After 08:00: 89 legs, +1.17 (SE 1.91).
- Early and reconfirmed after 08:00: 80 legs, +0.63 at the 08:00+ mid.
- Eligible at the last quote: 111 legs, −0.49 (SE 1.92). Median lead at first eligibility 564 min; median last-quote lead 52 min.

**t2 (342 legs with an ask ≥ 0.96 candidate):**
- Tight at first: 121 legs, 0.9504 vs 0.9545.
- Held (wide at first): 221 legs. Hit 0.8507 against a held ask of 0.9704 (−11.97 pp, SE 2.96) and a held mid of 0.8023.
- Released: 68 legs, 0.9559 vs release mid 0.9522 (+0.37, SE 2.46).
- Never released: 153 legs, 0.8039 vs last mid 0.814 and held ask 0.9693.
- Wait: median 485 min, 75th percentile 662. Mean held width 0.3377. One-sided held: 1.

**t2b, held legs by width at first quote, hit vs held ask:**
- Over 20¢: 82 legs, 0.7073 vs 0.9734 (−26.61 pp, SE 7.32).
- 8–20¢: 90 legs, −4.63 pp (SE 3.65).
- 5–7¢: 48 legs, −0.98 pp (SE 2.87).
- Released legs, by width: over 20¢ +4.81 (n 13); 8–20¢ +1.40 (n 31); 5–7¢ −3.37 (n 24).
- By half: ask gap h1 −11.55 pp (157 legs), h2 −13.00 pp (64 legs).

**t3 (612 games, 524 with more than one eligible rung):**

| Rule | Hit | Mid | Hit − mid | Misses |
|---|---|---|---|---|
| maxmid | 0.9216 | 0.9215 | +0.01 pp | 48 |
| hyst1c | 0.9199 | | −0.14 | 49 |
| lock180 | 0.9183 | | +0.30 | 50 |
| ticker-first = minmid | 0.884 | 0.870 | | 71 |

- The incumbent was present in 489 games and still eligible in 456. lock ≠ max in 141 games, hy ≠ max in 26.
- Non-chosen siblings: 1,097 legs, +1.49 pp (see stage defect S1 for its SE).

**t3b:** production max-ask gives 0.9216 with 48 misses, the same as maxmid. The two rules differ in 41 games. Under max-ask, the pick changed between T−3h and last in 312 games and was kept in 300.

**t4 (pool, 77 switches):**
- Signed mean Δmid +0.2¢: 35 up, 33 down, 9 flat.
- 31 switches had |Δask| ≤ 1¢ and 19 had |Δmid| < 1¢. 12 were A→B→A flip-backs.

**t5 (wave builds Dec 27 09:05, 12:08 and 14:35):** 37 games, 22 present in two or more waves. 5 games had split exposure (NBA 4, NFL 1).

## Fixtures

`fx_paths.jsonl` (built with one `jq -n -c` generator; tip Dec 20, PT-as-UTC epochs):
1. P1: tight-at-first anchor, eligible at 10:00 and 18:00.
2. P2: held at 27¢ wide at 09:00, released at 13:00 (`width_class` gt20c).
3. P3: held at 38¢, never released (last 16¢ wide), y 0.
4. P4: eligible only before 08:00 (prior day 22:00 and game day 07:00), under 96¢ at 12:00, y 0.
5. A `:no` player row that `st_a` must drop.
6. NCAAB game G9 with four NO rungs (150, 155, 160, 165). 165 is above 98.5¢. The T−3h incumbent is 160 (mid 0.94). At last, 155 is exactly 1¢ above 160 (0.955 vs 0.945), so `hy` switches.
7. NCAAB game G10 with one rung and no T−3h quote (`has_inc` false).

## Python port: what v3 fixes from the desk check

| Defect | Fix in `cla701_gate_v3.py` |
|---|---|
| D1 | prices and width come only from the submit `Quote` |
| D2 | `choose_booster` takes the pre-dedupe sibling list |
| D3 | integer half-cent hysteresis |
| D4 | stake included in the unit cap |
| D5 | `H_NO_START` fail-closed, plus Kalshi status fallback and `sharp_commence_utc` |
| D6 | `H_NO_STATUS_SOURCE` for every family |
| D7 | family-specific G3 input |
| D8 | ML_YES treated as a team leg |
| D9, D10 | `HoldTracker` releases on ANCHOR/BOOSTER and opens only the first hold per key |
| D11 | documented in the module docstring |
| D12 | the replay is specified by `select_booster_game` (jq parity) instead |
| D13 | `jround` |
| D14 | `parse_utc` |
| D15 | None-safe ask |
| D16 | width 0 ranks tightest |
| D17, D18 | `incumbent` and forced-switch `switch_halfcents` recorded |
| D19 | full v3 schema plus `F_DEDUPE_SWITCH` |
| D20 | `WaveLock` |
| D21 | G1b evaluated at submit time, with `H_BAD_GAME_KEY` |
| D22 | `zoneinfo` |

New in v3:
- the `F_WIDE_ASK_TRAP` flag;
- `width_class`;
- `anchor_first_window` and `anchor_reconfirmed_08p` shadow fields;
- `dabble_leg_ok`: power devig, book stamp ≤ 15 min, NCAAB excluded;
- `dabble_slip_ok`: exactly 16 legs, no duplicates, waits for the NHL goalie report.

Parity targets for a first run: `replay_path_leg` against `fx_st_a_expected.jsonl`, `replay_cp` against `fx_st_c_expected.jsonl`, and `select_booster_game` against `fx_g8_expected.jsonl`. Full-data targets: 5,492 / 3,272 / 612 rows, and t3 maxmid with 48 misses.

## Stage defects found by the fork

- **S1 (changes a printed number).** In `t3`, the `non_chosen_siblings` cell uses a naive per-leg SE (0.009), but it has 1,097 legs from 524 games. The game-clustered SE is **0.0138**, so z falls from 1.66 to 1.08. The other t3 cells have one leg per game, so their SEs stand.
- **S2 (no number change).** `t3` splits halves at Dec 14 and `t2b` at Dec 15. This is inconsistent but harmless; pick one boundary in future passes.
- **S3 (negligible).** `st_a` sets mid = ask for a one-sided quote. That reaches `last_mid` for 1 of the 153 never-released held legs. The t2 `never_rel_at_last` mid can move by at most about 0.3 pp (one row of 153).
- **S4 (verified, no change).** Float width boundaries: 0 held legs with a 20¢ width parsed above 0.2, 0 with 7¢ above 0.0701, and 0 legs at 4¢ above 0.0401.
- **S5 (no change).** `ticker_first` and `minmid` print identical cells. Ticker sort matches numeric rung order (every NCAAB rung has 3 digits; checked 0 below 100). The picks differ in 9 games, but with the same outcomes, and the mids round to the same 4 decimals.
- **S6 (bound).** `t5` counts only BOOSTER-verdict rows, so a game whose kept booster is HOLD at a wave counts as absent. The 5 split-exposure games are a lower bound.
- **S7 (design note).** `st_c` checkpoint snapshots fall back to the latest earlier quote, with no age cap. A T−3h incumbent can rest on a quote several hours old. This does not change the printed numbers.
