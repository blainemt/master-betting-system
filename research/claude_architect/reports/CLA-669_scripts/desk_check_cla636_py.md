# Desk check: `CLA-636_scripts/cla636_booster_live_gate.py` against CLA-636 §4.1–4.4 and §6

Checked by hand on 2026-12-28 by the CLA-669 fork. python3 is refused in this runner, so nothing was executed, and the CLA-636 file was not edited. Line numbers refer to the file as it stood at 06:17 PT Dec 28 (420 lines, 19,425 bytes).

## Summary

| Severity | Count | Of which fail open |
|---|---|---|
| Crash | 2 | 0 |
| Wrong decision | 16 | 10 |
| Cosmetic / audit | 7 | 0 |

**Selftest:** I traced all 32 `chk` calls by hand, including the float boundaries (0.90 − 0.92 = −0.0200…018 ≤ −0.02 is true, and 0.95 − 0.03 = 0.91999… sorts after the DUP leg at 0.92). All 32 should pass. Passing them proves little, because none of the fail-open paths below is tested, and one test (`prop_sharp_29min_ok`, L343) asserts KEEP on a leg the standing orders forbid: a player rebound NO.

## Standing rules: how far the code enforces them

| Rule | Status | Where |
|---|---|---|
| NCAAB excluded on Kalshi | **Partial.** Blocked only when `sport == "ncaab"` exactly. `cbb` (the label in the CLA-636 `e2` extract), `ncaam`, `ncaamb` and KXNCAAMB tickers all pass | L98 |
| *PROT mandatory on YES player props | **Partial.** Depends on `is_prop`, which matches only when `cls` starts with `prop`, and on an `is_prot` flag. The ticker series is never checked | L51–52, L101 |
| Switch player, never a tighter rung | **Caller-flag only.** Blocks only if `tighter_rung_same_player` is passed in; there is no exposure-cap or rung logic | L104 |
| Protected Picks on | **Not enforced** anywhere | none |
| No player NO ceiling traps (G0 in the spec) | **Not enforced**; the selftest KEEPs one | none / L343 |
| ≤ 1 booster per game; ML + spread is one unit | **Partial.** Dedup is on `game_unit`, so a total and a margin unit on the same game both pass, and a leg with no unit is never deduped | L198, L220–222 |
| Dabble exactly 16 | **Enforced**: returns 16 or raises | L243–261 |

## Defects

### Crashes

| # | Line | Defect | Fix |
|---|---|---|---|
| C1 | 279 | `float(leg["t_start"])` raises ValueError when `t_start` is an ISO string; pool rows carry ISO `start_utc` | Parse with `_epoch()` that accepts an int or ISO; None on failure |
| C2 | 171 | `int(leg.get("period") or 0)` raises on `"Q4"` / `"P1"` style periods | Extract digits: `int(re.sub(r"\D", "", str(p)) or 0)` |

### Wrong decisions (FO = fails open)

| # | Line | Defect | Fix |
|---|---|---|---|
| W1 FO | 98 | NCAAB block keys on `sport == "ncaab"` only; `cbb`/`ncaam`/`ncaamb` or a `KXNCAAMB…` ticker reaches a Kalshi ticket | `is_ncaab = sport in {"ncaab","cbb","ncaam","ncaamb"} or ticker.startswith("KXNCAAMB")` |
| W2 FO | 51–52, 101 | `is_prop` needs `cls.startswith("prop")`; classes like `nba_prop_yes` / `nhl_prop_no` (the house labels) are not props, so an unprotected YES prop passes G0. `is_prot` is a flag, not read from the series | `"prop" in cls` or player-prop series list; `is_prot = flag or series.endswith("PROT")`; fail closed when unknown |
| W3 FO | G0 (none), 343 | Spec G0 "no player NO ceiling traps" is absent; the selftest asserts KEEP for a player rebound NO | Add `if is_prop and side == "no" and venue == "kalshi": BLOCK` (unless an explicit allow-list from Blaine); flip the test to BLOCK |
| W4 FO | 104 | Switch-player rule relies on a caller flag; nothing computes rung caps, so a missing flag passes | Take an exposure ledger; if a safer rung for the same player is at cap, BLOCK every tighter rung of that player |
| W5 | none | Protected Picks never checked | `count_boosters(..., ticket_meta)` raises unless `ticket_meta["protected_picks"] is True` |
| W6 FO | 130–135 | `news_flag` set with `news_age_min` None falls through as "post_freeze_requoted" | `if na is None or na < NEWS_FREEZE_MIN: FREEZE` |
| W7 FO | 122 | Consensus-age gate runs only for `cls == "tail_total_no"`; tail-total YES, `nhl_total_no`, and so on skip it | Trigger on an `is_tail_total` flag or `"total" in cls` for booster rows |
| W8 | 111–116, 209 | Missing sharp stamp means REFRESH forever: no refresh-cycle counter (spec: two cycles, then DROP), and `count_boosters` silently discards REFRESH/REQUOTE legs. CLA-643 found 171 of 171 pool legs had no book stamp, so today every non-PROT pregame booster would drop, against promotion guardrail 4 (G1 drops ≤ 15%). This also contradicts `p_fresh`'s fallback to `k_mid_now` | Add `refresh_cycles`; after two, DROP with reason `G1_no_sharp`, and report the G1 drop share per slate; reconcile the spec text with the p_fresh fallback |
| W9 | 151–152 | `d_sharp ≤ −0.02` with `lag_gap` None (no `k_mid_sel`) is labelled `keep_followed` although whether Kalshi followed is unknown | `lag_gap is None` → REQUOTE (then DROP) with `G3 = "not_evaluated"` |
| W10 | 141–154 | G3 uses `s_p_now` on *PROT and live legs whose sharp age G1 never checked (prop cache up to 720 min), so a stale number can DROP or BOOST | Compute d_sharp only when the sharp age is within 20/30 min; otherwise `G3 = "not_evaluated"` |
| W11 FO | 110, 161 | `live` comes from a flag only; spec §4.1 defines live = `t_place ≥ start`. CLA-650/651 found phase-key mismatches, so an in-play leg with a missing flag takes the pregame path | `live = flag or (t_place ≥ t_start)`; missing `t_start` → BLOCK |
| W12 FO | 197, 202–203 | An anchor with no price gets `_p = 0.0`, so `prod = 0` and the default `budget_clean = 0`; `prod*p < 0` is never true, so every gated booster is added | Raise (or return zero boosters) when any anchor lacks `p_fresh` |
| W13 FO | 212–214 | Missing `k_ask_now` makes e = 0.0, so the drag gate passes | Skip the leg when ask is missing (drag not computable) |
| W14 FO | 198, 220–222, 253–258 | Dedup is on `game_unit`; a leg without a unit is never deduped, and a total plus a margin unit on the same game both pass (spec: ≤ 1 booster per game; Dabble refill must come "from another game") | Dedup on the game code (ticker event segment); missing code → skip |
| W15 | 119 (venue dabble) | Dabble legs need a Kalshi quote age, so a leg with only a sharp mirror always REQUOTEs and `dabble_fill16` raises. Spec says "Kalshi or sharp mirror" | For venue dabble, accept a fresh sharp mirror in place of the Kalshi quote |
| W16 | 71–73 | With no Kalshi mid, `model_p` (capped) is returned before, and without, a fresh sharp number; the house rule is min(model, market) | `return min(mp, s_now, 0.97)` when both exist |

### Cosmetic / audit

| # | Line | Defect | Fix |
|---|---|---|---|
| A1 | 309 | `post_tag` NEWS ignores the spec's "within 60 min of the start" | Require `news_ts ≥ t_start − 3600` |
| A2 | 264–297, 414 | Shadow rows lack the spec §6 fields `count_rank`, `ticket_count_after`, `expected_misses_fresh` and `expected_misses_stale`; `main` never fills them; `requote_age_s` and refresh cycles are not logged; early returns leave later gate keys out | Emit every key; mark unrun gates `"not_run"` |
| A3 | 291 | `p_stale` = `k_mid_sel` first; the spec example gives `p_stale = s_p_sel` (.925 vs .915) | Pick one definition and document it (k_mid_sel matches §4.3's S arm) |
| A4 | 292, 146 | `e_drag` turns None into 0.0; G3 reports `"pass"` when `d_sharp` is None (CLA-650: NOT_EVALUATED ≠ PASS) | Keep None; label `not_evaluated` |
| A5 | 195–197 | Anchors are never gated (G0 not applied), so an unprotected YES or NCAAB anchor passes | Run G0 on anchors |
| A6 | 396–415 | `main --legs` gates single legs only; no count or Dabble fill path | Add `--count` / `--dabble16` modes |
| A7 | 130 | The news freeze is per leg; the spec freezes every booster on the game, which needs the caller to fan out | Build a game → news map inside `count_boosters` |

## Selftest coverage gaps

No test covers:
- NCAAB aliases; a non-`prop*` YES prop class; a player NO on Kalshi;
- news with unknown age; a missing consensus age; a stale `requote_age_s` alone;
- `tape_mm = True`; the NBA spread period-4 veto; a live mid under 0.90; live derived from `t_start`;
- `lag_gap` None; refresh cycles; BOOST ordering inside `count_boosters`; the drag skip; an anchor with no price; a missing `game_unit`; same-game total + spread;
- a Dabble leg with only a sharp mirror; ISO `t_start` in `shadow_row`;
- the `post_tag` STEAM_IGNORED, NEWS, LIVE_STATE and VARIANCE branches.
