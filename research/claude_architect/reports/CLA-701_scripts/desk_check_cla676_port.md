# Desk check: `CLA-676_scripts/cla676_gate_v2.py` (unexecuted port)

CLA-701 fork, Dec 28 2026. Read only. Python needed approval in this runner, so nothing was executed. Line numbers refer to the 295-line file as of 07:08 PT Dec 28. I checked it against jq Stage V and P10d in `CLA-676_scripts/README.md`, and against §5 and §8 of the CLA-676 report.

## Spot checks run (inline jq on `panel_v.jsonl`)

- Stage V verdict totals: ANCHOR 968, BOOSTER 1,164, SHADOW 3,197, FILLER 1,668, BLOCK 15,757, HOLD 1,823 (= 643 + 570 + 460 + 150). **They match the README.**
- Pregame TAIL_TOTAL_NO rows by verdict: BOOSTER 1,164 and **HOLD 570**. No build has more than one tail/team-total row per game (0 build-game groups with more than one row). Rows with width = 0: 0. Rows with bid = 0: 0.
- Pool leg keys (`latest_pool.json`): `series`, `status`, `sharp_commence_utc` and `start_utc` (with a `+00:00` suffix) are present. Sport values are upper-case (`NBA`, `NCAAF`, `NFL`, `NHL`).

## Stage V parity (`verdict_v1`, L78–114)

The port matches the jq on every block and hold term: the `.w // 1` default, `0.96 > (.a // 0)`, `.bi == 0`, the `test("Out|Doubtful")` substring test, the 0.0401 width and the 0.85 booster ask. Only the divergences below remain.

## Defects

| id | severity | lines | defect | fix |
|---|---|---|---|---|
| D1 | **wrong-verdict** | 146–221 | `gate_leg_v2` takes every price threshold (`B_PROT_LT96`, width, booster ask 0.85, `F_MAKER_RISK_99C`) from the **pool build's** `side_ask/side_bid/spread`. `Feeds` carries only `quote_ts`, never the submit-time ask/bid. A `*PROT` leg whose live ask fell from 0.97 to 0.94 after the build passes if `quote_ts` is fresh. §5 G1 says to re-run the whole gate on the submit-time quote (1–4% of verdicts flip per 15 min). | Add `q_ask, q_bid` to `Feeds`. Overwrite ask, bid and width with them before calling `verdict_v1`, and HOLD if they are missing. |
| D2 | **wrong-verdict (design)** | 230–252 | G8(a), "highest mid among same-game siblings", cannot work downstream of the pool. `prewarm_pool.py` already keeps only one total or team-total per game (verified: 0 build-game groups with more than one tail row), so `choose_booster_per_game` always sees one candidate per game. Hysteresis then reduces to "keep the incumbent if it is still in the pool". | Run G8 on the pre-dedupe sibling list, or have the pool export its dropped siblings (`dropped_detail` tickers plus quotes). |
| D3 | **wrong-verdict** | 244 | Float boundary in the hysteresis test. `best < inc + 0.01` with half-cent mids (for example 0.935 + 0.01 = 0.9450000000000001) keeps the incumbent when the challenger is exactly 1¢ better, but the spec switches at ≥ 1¢. | Compare in integer tenths of a cent: `round((best - inc) * 1000) >= round(h * 1000)`. |
| D4 | wrong-verdict | 166–167 | The unit cap is tested before the stake is added (`unit_dollars >= 10.00`). A leg at $9.00 with a $2.50 ticket reaches $11.50. | Add a `stake_dollars` argument and block when `unit_dollars + stake_dollars > 10.00`. |
| D5 | wrong-verdict (fail-open) | 152–158, 93 | If `start_source == "odds_api_commence"` but `commence_ts` is None and `start_utc` is missing or unparseable, then lead is None, nothing blocks and nothing holds, and the leg can pass on the pool's `phase` alone. The spec's fallback (Kalshi market status not open) is not implemented, although the pool carries `status` and `sharp_commence_utc`. | HOLD `H_NO_RELIABLE_START` whenever `commence_ts` is None and lead is None. Block when `leg["status"]` is not `"active"`/open. |
| D6 | wrong-verdict (fail-open) | 195–204 | G4 with no ESPN source holds only `*PROT` legs. Boosters (tail/team-total NO) pass G4 with only a flag when the event stream is down, so a 20+ min Out in the last 20 min goes unseen. | Also HOLD `H_NO_STATUS_SOURCE` for TAIL_TOTAL_NO and TOTAL_YES_FLOOR when `status_source != "espn_event"`. |
| D7 | wrong-verdict (minor) | 189–193 | G3 compares the game **consensus total** move for every team-leg family. For ALT_SPREAD_NO the right input is the spread move. For a team-total leg it is the team total, or at least the total scaled by about ½. | Make the G3 input family-specific (spread, team total, game total). ALT_SPREAD_NO is shadow-only, so its impact is small. |
| D8 | wrong-verdict (minor) | 174 | ML_YES is a team-market leg but skips G2 and G3. | Include ML_YES in `team_leg`, or document the exemption. |
| D9 | parity | 263–269 | `HoldTracker` opens on `startswith("HOLD")` and releases on `startswith("ELIGIBLE")`. Fed v1 verdicts (`ANCHOR`/`BOOSTER`), it **never releases**, so parity with P9 (which uses v1 verdicts) is impossible as written. Fed v2 verdicts, it releases on ELIGIBLE_FILLER, which P9 excludes. | Release only on `{"ANCHOR","BOOSTER","ELIGIBLE_ANCHOR","ELIGIBLE_BOOSTER"}`. |
| D10 | parity | 264–266 | After a release, a later HOLD on the same leg opens a second pair. P9 counts only the **first** hold per leg (108 / 35 holds). | Keep a `seen` set and open at most one pair per key, or report both counts. |
| D11 | parity / ops | 178–179, 197–198 | With today's feeds (no `book_last_update` anywhere, no ESPN stream), every team leg is HOLD (`H_NO_BOOK_STAMP`) and every `*PROT` leg is HOLD (`H_NO_STATUS_SOURCE`). v2 therefore emits zero ELIGIBLE rows, and F3 hold/release pairs under v2 are always empty. This is fail-closed and correct, but the README's v2 parity targets do not exist. | State this in the docstring. Run F3 on v1 verdicts until the G2 and G4 feeds exist. |
| D12 | parity (doc) | 10–11 | The docstring claims that hysteresis 0 reproduces P10d's 77 switches "when fed the pool's kept legs". P10d counts changes in the per-build ticker set over **all** pregame tail rows, including the 570 HOLD rows. Feeding only eligible rows (per the function doc, L232) drops HOLD builds and gives a different count. Incumbents also carry over across builds where the game is absent only if the caller does it. | Specify the replay: every pregame TAIL_TOTAL_NO row in build order, incumbents updated every build including absences. |
| D13 | parity | 75 | Python `round()` is banker's rounding; jq rounds half away from zero (already noted in the README). It affects B_STARTED only at lead = −0.5 min. | Use `math.floor(x + 0.5)` for positive values and mirror it for negative ones, or compare unrounded seconds. |
| D14 | crash | 62–68 | `_parse_utc` catches only ValueError. A non-string `start_utc` (number, dict) raises TypeError from slicing or from `fromisoformat`. jq's `fromdateiso8601?` swallows every error. | `except (ValueError, TypeError): return None`, and check `isinstance(s, str)`. |
| D15 | crash | 108 | `ask >= BOOSTER_MIN_ASK` is safe only because a None ask always adds H_NO_TWO_SIDED first. If anyone reorders the hold terms, it becomes a TypeError. | Use `(ask or 0) >= ...`, as in L216. |
| D16 | rank | 227 | `_rank_key` uses `c.get("width") or 1.0`, so width 0 (a locked market) is treated as the widest. | Use `c.get("width") if c.get("width") is not None else 1.0`. |
| D17 | schema | 287 | `booster_incumbent` reads `g8.get("incumbent")`, but `choose_booster_per_game` never returns an `incumbent` key, so the field is always None. | Return `"incumbent": inc_id` in both branches (L245, L251). |
| D18 | schema | 249–251 | When the incumbent fails a gate (it is not among the candidates), `switch` is True but `switch_dmid` is None, so F7 loses the Δmid of every forced switch. | Pass the incumbent's last known mid (or the full row) in `incumbents`, and compute dmid from it. |
| D19 | schema | 272–294 | §8 fields missing: `live_started_submit`, `news_open`, `news_stamp`, `hold_start_ts`, `release_ts`, `hold_wait_min`, `release_dmid`, `verdict_flip_15m`, and the v1 fields `injury_status`, `phase`, `protected`, `sharp_books`, `build_pt`. `F_DEDUPE_SWITCH` is listed in §8 but is never set anywhere. | Add the fields. Set `F_DEDUPE_SWITCH` when `g8["switch"]` is True. |
| D20 | schema | 290 | `wave_locked = wave_id is not None` records only that an id exists, not the lock state. §5 G8(c) wave lock and per-game exposure counting are not implemented anywhere. | Add a `WaveLock` (game_key → ticker:side fixed at wave start, plus per-game exposure dollars) and read `wave_locked` from it. |
| D21 | cosmetic | 126–129, 172 | `anchor_window_open` takes the **build** time, while the gate runs at `now_ts` (submit). A 07:55 build submitted at 08:05 holds. An unparseable `game_key` also returns H_TOO_EARLY_FOR_ANCHOR instead of a key error. | Evaluate at `now_ts`. Emit `H_BAD_GAME_KEY` when `game_day_pt` is None. |
| D22 | cosmetic | 20 | PT is fixed at UTC−8, which is right for December only. | Use `zoneinfo("America/Los_Angeles")`. |

## Live, started, NCAAB and `*PROT` below 96¢: can they pass?

- **NCAAB:** blocked by `B_NCAAB`, and a non-core or None sport is caught by `B_NON_CORE`. No path lets it through.
- **`*PROT` under 96¢:** blocked on the **pool** ask only. It can pass when the submit-time ask is lower (D1).
- **Live or started:** blocked by pool `phase != "pregame"`, by a negative pool lead, or by `commence_ts`. It fails open only in D5's corner case: a reliable label, no commence time and no `start_utc`.
- **NO on a YES-only series:** this works, because the pool carries `series`. `YES_ONLY_SERIES` is an exact-match set, so new YES-only series need adding by hand.

**Totals:** 22 defects. Crash 2 (D14, D15). Wrong-verdict 8 (D1–D8, of which 3 are minor). Parity/ops 5 (D9–D13). Schema 4 (D17–D20). Rank 1 (D16). Cosmetic 2 (D21, D22).
