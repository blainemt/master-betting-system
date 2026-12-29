# Desk check: CLA-666 v1 prototype `CLA-666_scripts/cla666_thread_live_gate.py`

CLA-712, December 28, 2026. Read-only review; the v1 file was never executed and was not run here either (Python needs approval in this runner). Line numbers refer to the 306-line file as it was on disk at 06:50 PT on Dec 28. Each defect is fixed in `programs/stage_gate_v2b.jq` (executed) and `cla712_thread_live_gate_v2.py` (port, not executed) unless marked "not fixed".

## A. Probability and scope

| # | Lines | Defect | Effect | v2 fix |
|---|---|---|---|---|
| A1 | 164–167 | NCAAB `p_leg = min(cal_p_place, ask)`. CLA-691 found the NCAAB mid calibrated on real Kalshi legs, and CLA-702 found that a min(cal_p, mid) cap drops legs that hit 93%. | Drops good NCAAB legs, or understates p for them | `p_leg` = mid for every sport |
| A2 | 167 | `G7_NCAAB_CAP_APPLIED` is appended whenever `cal_p_place` exists, even when the cap does not bind | False audit trail | Removed |
| A3 | whole `gate_leg` | No NCAAB block. The standing order says no NCAAB on live tickets, but an NCAAB leg can reach KEEP | NCAAB can reach a live ticket | `G8_NCAAB_OFF_LIVE` BLOCK for kalshi and dabble; `G8_NCAAB_INFO` in research |
| A4 | whole `gate_leg` | No check that the sport is in the core 6 | Soccer, tennis or UFC legs pass | `G8_SPORT_OUT_OF_SCOPE` BLOCK in every product |
| A5 | 127 | *PROT is taken from the caller's `is_prot` flag. Nothing checks that a YES player prop is *PROT (a standing order) | Unprotected YES props reach KEEP | *PROT comes from the series (first ticker segment ends with `PROT`); kalshi `G9_YES_PROP_NOT_PROT` BLOCK |
| A6 | whole `gate_leg` | No block on player NO ceilings (standing order: no player NO ceiling traps) | NO ceilings reach KEEP | kalshi `G10_PLAYER_NO_CEILING` BLOCK (a policy switch; CLA-702 gated NO ceilings instead of banning them, so Blaine should confirm the default) |
| A7 | 211–212 | S666-1 NCAAB dissent flag | S666-1 is retired in CLA-712: game-level −1.7 pp (SE 2.0), concentrated in multi-rung totals ladders on 3 dates | Removed |

## B. Quote handling

| # | Lines | Defect | Effect | v2 fix |
|---|---|---|---|---|
| B1 | 142–174 | G1 sets REQUOTE when the quote is stale, but G2 and G3 still run on that stale quote and can DROP | A leg that has since recovered is dropped on old data | G2 and G3 run only on a fresh quote. A stale quote gives REQUOTE alone, with `p_leg` null |
| B2 | 151, 156 | `width = ask_p - bid_p` and `bid_p < MIN_BID` raise a TypeError when the orderbook has an ask but no bid (an empty bid side) | Crash on exactly the one-sided books G2 is meant to catch | Fresh requires both ask and bid; otherwise REQUOTE |
| B3 | 172 | `m_place < PROT_YES_MIN_MID` raises a TypeError when `m_place` is None but `p_leg` was set on the NCAAB path at line 166 (that path needs only the ask) | Crash | Mid computed only on a fresh two-sided quote |
| B4 | 72, 144 | A quote stamped after `now` (negative age) counts as fresh | Clock skew passes silently | In v2b and the port, fresh needs age ≥ 0 and < 121 s. v2 counted a negative age as fresh, which never happened in e645 |
| B5 | 206, 180, 211 (line 159 has a 1e-9 guard and is fine) | Float comparisons on prices. `width > 0.03` (WIDE_SCREEN) flags 12 of 17 exact 3c books with bids from 80c to 96c, because for example 0.93 − 0.90 = 0.030000000000000027. `drift <= -0.02` misses 4 of 16 exact −2c mid drops, for example (0.93+0.92)/2 − (0.95+0.94)/2 = −0.0199999… The S666-1 test at line 211 has the same flaw | Wrong flags and missed G4 logs | All widths, mids, drifts and floors use integer cents (`round(p*100)`) |

## C. Clock

| # | Lines | Defect | Effect | v2 fix |
|---|---|---|---|---|
| C1 | 126, 136 | `tip_ts` is trusted as given. The Kalshi fallback start in the pool is 3 h late (CLA-649/704: 122 false-pregame pool rows on Dec 26–27) | G0 misses in-play legs | `start_verified == false` gives `G0_START_UNVERIFIED` BLOCK; a null tip gives a G0 BLOCK (v2 would have crashed on a null tip; e645 has none) |

## D. News and book gates (G5/G6)

| # | Lines | Defect | Effect | v2 fix (port only; the jq stage evaluates neither gate) |
|---|---|---|---|---|
| D1 | 50, 113 | `ACTIVE_STATUSES` is lower case (`active`, `available`, `probable`), but the tracker writes `Not listed`, `Day-To-Day` and `Questionable`. Any event whose from-status and to-status are not both in the set counts as news, including Not listed → Not listed | Over-holds | Statuses compared case-insensitively. Only a move to Doubtful or Out, or a move from Out, counts |
| D2 | 117–120 | An event with no `team` falls through to "opponent" whenever the game matches. A teammate is not required to share the game | Wrong relation labels | Teammate = same team and same game. Opponent = same game and a known different team |
| D3 | 100 | `before = [...] or rows[:1]`: when no poll exists at or before `since`, the first poll after `since` becomes the baseline | Measures the move over the wrong interval | No poll at or before `since` gives `G6_NOT_EVALUATED` |
| D4 | 103 | `book_change_age_s` is computed but never used, and `changed` defaults to the first poll | Telemetry only | Dropped. Polls need at least 3 books |
| D5 | 197 | `G6_NOT_EVALUATED` is correct when the book is absent, but G5 never says NOT_EVALUATED when the news input is missing | Missing input looks like a passed check (the CLA-650 fail-open) | Both gates emit `*_NOT_EVALUATED` when their input is absent. G6 also does so on an empty book list (v2b fix; v2 jq emitted nothing for `book: []`) |

## E. Ticket summary

| # | Lines | Defect | Effect | v2 fix |
|---|---|---|---|---|
| E1 | 254–271 | No fee, although the report's formula is `M_min = (1/Π p)(1+fee)` | Break-even overstated as achievable | `break_even_multiplier = (1/p)(1+fee)` |
| E2 | 254–271 | No duplicate-leg check, no check for two rungs of the same player and market (the rule is to switch player), no Protected Picks check, no Dabble 16-leg check | Invalid tickets pass | All four checks added; errors are listed and `ok` is false when any fails |

## F. Production finding (not edited; for Blaine)

- `research/live_snipe/preplacement_gate.py:943`: `leg_is_prot()` returns `PROT` when `"PROT" in tk` (the full ticker), not only when the series ends with PROT. So standard Aliaksei Protas tickers (`KXNHLPTS-…-WSHAPROTAS21-2`, `…-WSHIPROTAS62-2`, and the `KXNHLAST`/`KXNHLGOAL` twins) are labelled PROT. The label is used in four places:
  - lines 1219–1220: calibration key. A Protas NO leg is keyed into the PROT cell, while YES is remapped to STD.
  - line 1297: `is_prot` in the leg evaluation.
  - line 1432: OOS hard checks run with a 0.0 tier for "PROT YES".
  - line 4137: `strategy_leg_class` gives a standard Protas YES leg class 0 ("prot_yes", ranked first for the Protected star-floor strategy).
- `research/live_snipe/fast_parlay_placer.py:830`: the receipt field `combo_prot` counts `"PROT" in market_ticker`, which overcounts Protas legs. This is telemetry only.
- `fast_parlay_placer.py:189` `leg_kind` uses `series_of()` (the first segment) and is correct. So the placer's own *PROT-on-YES check (line 364) still blocks an unprotected Protas YES leg.
- `data/real_kalshi_combos.jsonl` has 27 lines mentioning PROTAS. The tickers include `KXNHLPTS-26DEC03WSHEDM-WSHIPROTAS62-2` (17 occurrences) and `KXNHLAST-26DEC15WSHDAL-…` (13). Ticker strings only; no Dec 27+ result was read.
- Suggested fix (needs Blaine's yes): `s.endswith("PROT")` only, or `split("-")[0].endswith("PROT")` on the ticker.
