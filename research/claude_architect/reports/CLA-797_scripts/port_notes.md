# CLA-797 port notes — Python NOT executed

`cla797_asof_live_v2.py` and `test_cla797_asof_live_v2.py` were **written and desk-checked but never run**. `python3` needed approval in the CLA-797 runner. The executed reference is the jq stage `asof_live_v2.jq` (fixtures: `test_result797.json`, 19/19 pass in jq). Before any use, run `python3 -m unittest test_cla797_asof_live_v2 -v` in this folder. The parity test compares every field of every row with `fixtures797_out.jsonl`.

## Port decisions that mirror jq on purpose

- **`//` semantics.** `alt()` skips only null and false, so a `side_bid` of 0 survives. It does not fall through to `bid`, and the leg becomes `NO_TWO_SIDED`, as in jq.
- **`protected_picks`.** It is read without `//`, so `false` survives and raises `PROTECTED_PICKS_OFF`. The jq v1 draft lost it: `false // null` is null.
- **Rounding.** `round` is half away from zero (C `round`). `r4n` is `round(x*10000)/10000`. The ticket product multiplies left to right from 1, the same order as the jq reduce.
- **Splitting.** `jq_split("")` returns `[]` (jq), not `[""]` (Python).
- **Errors propagate.** A malformed `...Z` timestamp raises ValueError, and so does a one-element `poll_epoch` (TypeError). jq aborts the whole run in both cases.
- **Input stream.** The CLI accepts JSONL, single JSON documents, or concatenated pretty-printed documents. These are the same inputs that `cat … | jq -n` reads.

## Defects or surprises in the jq stage (and so in the port)

1. **News gates are NBA-only and silent.** G3b and S767-1 run only when `sport == "nba"`. NFL, NHL, MLB and NCAAF player legs get `g3b = "NA"` and `s767_1 = false`. There is no `NOT_EVALUATED` marker, so an NHL goalie scratch or an NFL inactive looks like "no news". Add `g3b = "NOT_EVALUATED"` for non-NBA player legs.
2. **Name-code self-exclusion is fragile.** `code` is the first initial plus all remaining words joined. "De Aaron Fox" becomes `DAARONFOX`, and "Jaren Jackson Jr." becomes `JJACKSONJR`. Kalshi ticker player codes may differ (for example `DFOX`).
   - When the codes differ, a player's **own** Out event counts as teammate news on his own leg. That can HOLD his own NO ceiling (the leg would void anyway, but the row is wrong).
   - Two teammates with the same initial and surname would exclude each other's news.
   - Match on ESPN athlete id (`player_id`) when the receipt carries it.
3. **PROT is detected from the series suffix only** (`endswith("PROT")`). This avoids the Protas substring trap, but it ignores a leg's own `is_prot` / `protected` flags. A protected leg on a series without the suffix is treated as unprotected, and a YES leg there is blocked as `YES_PROP_WITHOUT_PROT`. This is fail-closed, but it may block legal legs.
4. **The player/series regexes are heuristic.**
   - The non-player regex `GAME$|SPREAD$|TOTAL$|1H|2H|1Q|WINNER` matches substrings. A player series containing `1H`, `2H` or `1Q` (for example a first-half points prop) is classed as non-player. It then escapes `YES_PROP_WITHOUT_PROT` and the news gates (fail-open).
   - The segment regex `^[A-Z]{2,4}[A-Z]+[0-9]+$` also matches team-total suffixes such as `VAN5`. Those rely on the series test (`TOTAL$`) to be excluded.
   - A ticker whose player segment contains a hyphen would split wrongly.
5. **Start is the minimum over sources, including the leg's own tip and `game_fill`.**
   - An erroneous **early** start on any leg of the game makes every leg of that game look later in the clock (in-play or first-20). This is fail-closed (over-blocks).
   - An erroneous **late** start only wins when it is the sole source. That is the CLA-704 fallback-start 3 h trap, and it is not detected here.
   - The `start_source` label is the first non-null source in priority order. It is not necessarily the source that supplied the minimum.
6. **The PT date token ignores daylight saving.** `tip - 28800` is right for PST (December). For MLB (2027) and the spring and early-autumn NBA and NHL months it is one hour off, which can shift late-night games to the wrong date token. This affects both the ESPN schedule key and the event `gk`.
7. **The event `gk` comes from the event's next-game `tip`.** Events with a null tip get `gk` from epoch 0 and never match (silently dropped). An event recorded against a stale "next game" only matches on team plus date token.
8. **Only `to == "Out"` counts.** Doubtful and Questionable transitions are dropped, as are Out events for players under 20 minutes (`max(fpm, pmn)`).
9. **G4 has no side sign.** `devig_p` must already be P(leg side). The CLA-767 sketch multiplied by ±1 by side, and this stage does not. Under the CLA-767 convention, a feed that supplies P(YES) for a NO leg inverts the gate. G4 never fires on real receipts: no `book_check` exists, so every real row is `NOT_EVALUATED`.
10. **G3 FRESH never occurs on real data.** No receipt carries `injury_check.fetched_utc`, so real legs are only `STATUS_NO_CLOCK` (passes) or `NO_RECORD` (REFETCH). A receipt whose `injury_status` is present but has no fetch time passes G3. Consider `STATUS_NO_CLOCK` → REFETCH once the receipt spec lands.
11. **The over-mid REQUOTE equals a width rule at submit.** With a submit quote, ask − mid = width/2. The 0.0299 threshold therefore fires only on 6–8c books (the 0.0801 cap turns anything wider into `NO_TWO_SIDED`).
12. **The ticket verdict saturates.** Any BLOCK leg makes the ticket BLOCK. Every real Dec 25–26 ticket is BLOCK, so the verdict carries no ranking information. Use `n_block / n_legs` or the per-class counts.
13. **Mode comes from `live == true` only.** A wave tagged as live but missing the flag is treated as pregame, so its in-play legs are blocked (fail-closed). A ticket flagged live passes in-play legs after minute 20, whatever its tag.
14. **`side` is case-sensitive.** A side of "No" or "YES" falls through. It gets no HOLD, no `INFO_YES` and no S767-1, but it is still checked by G0 only when it equals "yes" exactly. That is fail-open for capitalised YES props.
15. **The ticket clock priority uses `ts_pt` before `logged_at_pt`.** On Dec 25–26 data, `ts_pt` is −5 to +143 s from `order.created_time`. `logged_at_pt` can be about 11 min late (a log write). It is used last, but when it is the only source the lead is understated by that much.
16. **`ppf` accepts strings as null.** `protected_picks: "true"` (a string) gives null, so no flag is raised.
